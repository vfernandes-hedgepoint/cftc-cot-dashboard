"""UN Comtrade tapando os meses que a GACC não publicou (jan-fev/2020, set-out/2024).

Importações da China (reporter 156), HS 5201 (algodão não cardado nem penteado), todos os parceiros.
Conferido em 24/11/2026: uma linha agregada por mês (partner 0, partner2 0, customs C00, mot 0).
"""

import time
from datetime import date

import pandas as pd
import requests

# A chave vai só no cabeçalho (nunca na URL), só por https, só para este host, sem seguir
# redirecionamento: um redirecionamento levaria o cabeçalho para outro lugar.
HOST_COMTRADE = "comtradeapi.un.org"
URL_COMTRADE_MENSAL = f"https://{HOST_COMTRADE}/data/v1/get/C/M/HS"
URL_COMTRADE_DISPONIBILIDADE = f"https://{HOST_COMTRADE}/public/v1/getDa/C/M/HS"  # pública, sem chave
URL_PUBLICA_COMTRADE = "https://comtradeplus.un.org/"
CODIGO_CHINA_COMTRADE = 156
HS_ALGODAO_BRUTO = "5201"
TIMEOUT_COMTRADE_S = 60  # a rota com chave é lenta (15 s e às vezes 30 s davam timeout)
PAUSA_ENTRE_PEDIDOS_COMTRADE_S = 2.0
FONTE_COMTRADE = "UN Comtrade"
CABECALHO_CHAVE_COMTRADE = "Ocp-Apim-Subscription-Key"
USER_AGENT_COMTRADE = "algodao-vitrine/0.1 (somente leitura)"


class ComtradeChaveRecusada(Exception):
    pass


class ComtradeFalhou(Exception):
    pass


def pedir_comtrade(url: str, parametros: dict, chave: str | None) -> dict:
    """GET no Comtrade. As mensagens de erro nunca levam a chave (ela só está no cabeçalho)."""
    if not url.startswith(f"https://{HOST_COMTRADE}/"):
        raise ComtradeFalhou(f"link fora do Comtrade recusado ({url})")
    cabecalhos = {"User-Agent": USER_AGENT_COMTRADE}
    if chave:
        cabecalhos[CABECALHO_CHAVE_COMTRADE] = chave
    try:
        resposta = requests.get(url, params=parametros, headers=cabecalhos, timeout=TIMEOUT_COMTRADE_S,
                                allow_redirects=False)
    except requests.RequestException as erro:
        raise ComtradeFalhou(f"sem resposta de {url}: {type(erro).__name__}") from None
    if chave and resposta.status_code in (401, 403):
        raise ComtradeChaveRecusada(f"chave Comtrade recusada (HTTP {resposta.status_code})")
    if resposta.status_code != 200:
        raise ComtradeFalhou(f"HTTP {resposta.status_code} em {url}")
    corpo = resposta.json()
    if not isinstance(corpo, dict) or not isinstance(corpo.get("data"), list):
        raise ComtradeFalhou(f"resposta de {url} sem lista 'data' (formato mudou?)")
    return corpo


def extrair_meses_comtrade(corpo: dict) -> dict[pd.Timestamp, dict]:
    """Mês -> quantidade (t) e valor (US$ mil), só da linha agregada de cada mês."""
    meses = {}
    for linha in corpo["data"]:
        agregada = (linha.get("reporterCode") == CODIGO_CHINA_COMTRADE and linha.get("flowCode") == "M"
                    and str(linha.get("cmdCode")) == HS_ALGODAO_BRUTO and linha.get("partnerCode") == 0
                    and linha.get("partner2Code") == 0 and linha.get("customsCode") == "C00"
                    and linha.get("motCode") == 0)
        if not agregada or linha.get("netWgt") in (None, 0):
            continue  # sem peso declarado não entra (nunca vira zero)
        mes = pd.Timestamp(f"{str(linha['period'])[:4]}-{str(linha['period'])[4:]}-01")
        if mes in meses:
            raise ComtradeFalhou(f"mais de uma linha agregada para {mes:%m/%Y}")
        valor = linha.get("primaryValue")
        meses[mes] = {"volume_toneladas": round(linha["netWgt"] / 1000),  # netWgt vem em kg
                      "valor_mil_usd": None if valor is None else valor / 1000}
    return meses


def extrair_datas_publicacao_comtrade(corpo: dict) -> dict[pd.Timestamp, date]:
    """Mês -> última publicação do mês pela China no Comtrade (`lastReleased`)."""
    datas = {}
    for linha in corpo["data"]:
        periodo, publicado = str(linha.get("period", "")), linha.get("lastReleased")
        if len(periodo) == 6 and publicado:
            datas[pd.Timestamp(f"{periodo[:4]}-{periodo[4:]}-01")] = date.fromisoformat(publicado[:10])
    return datas


def aplicar_meses_comtrade(serie: pd.DataFrame, meses_comtrade: dict, datas_publicacao: dict,
                           data_coleta: date) -> pd.DataFrame:
    """Preenche só os meses vazios da GACC que o Comtrade tem. Acumulado e variação a/a não mudam: são
    da GACC (fev/2020 continua com o acumulado jan-fev publicado por ela)."""
    serie = serie.copy()
    for i in serie.index[serie["volume_toneladas"].isna()]:
        mes = serie.at[i, "mes"]
        if mes not in meses_comtrade:
            continue
        serie.at[i, "volume_toneladas"] = meses_comtrade[mes]["volume_toneladas"]
        serie.at[i, "valor_mil_usd"] = meses_comtrade[mes]["valor_mil_usd"]
        serie.at[i, "fonte"] = FONTE_COMTRADE
        serie.at[i, "url_fonte"] = URL_PUBLICA_COMTRADE
        serie.at[i, "data_publicacao"] = pd.Timestamp(datas_publicacao[mes]) if mes in datas_publicacao else pd.NaT
        serie.at[i, "data_coleta"] = pd.Timestamp(data_coleta)
    return serie


def preencher_buracos_com_comtrade(serie: pd.DataFrame, chave: str, data_coleta: date,
                                   pausa_s: float = PAUSA_ENTRE_PEDIDOS_COMTRADE_S) -> pd.DataFrame:
    """Um pedido público (datas) + um pedido com chave por ano que tenha buraco."""
    buracos = serie.loc[serie["volume_toneladas"].isna(), "mes"]
    if buracos.empty:
        return serie
    periodos = ",".join(f"{m:%Y%m}" for m in buracos)
    datas = extrair_datas_publicacao_comtrade(pedir_comtrade(
        URL_COMTRADE_DISPONIBILIDADE, {"reporterCode": CODIGO_CHINA_COMTRADE, "period": periodos}, None))
    meses = {}
    for ano in sorted(buracos.dt.year.unique()):
        time.sleep(pausa_s)
        parametros = {"reporterCode": CODIGO_CHINA_COMTRADE, "partnerCode": 0, "cmdCode": HS_ALGODAO_BRUTO,
                      "flowCode": "M", "period": ",".join(f"{m:%Y%m}" for m in buracos[buracos.dt.year == ano])}
        meses |= extrair_meses_comtrade(pedir_comtrade(URL_COMTRADE_MENSAL, parametros, chave))
    return aplicar_meses_comtrade(serie, meses, datas, data_coleta)
