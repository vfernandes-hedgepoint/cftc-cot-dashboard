"""Atualiza data/processed/china_reserve/cambio_cny_usd_fed_h10_diario.csv: yuan por dólar do Federal Reserve (H.10, série
H10/H10/RXI_N.B.CH), para converter o preço da reserva em centavos de dólar por libra-peso. Roda sem interação. Não
precisa de chave (os dados do Fed são de domínio público, citando o Board como fonte).

Pede o pacote CSV do Data Download Program com as últimas N observações (`lastobs`, o mesmo parâmetro do formulário
da página Choose.aspx?rel=H10). N cobre do pregão da reserva mais antigo ainda sem câmbio no arquivo até hoje, com
folga; depois da primeira carga, só as semanas novas.

Da raiz do projeto:
    python -m china_reserve.atualizar_fed_h10_cambio            # só baixa e mostra
    python -m china_reserve.atualizar_fed_h10_cambio --gravar   # grava, se passar pela trava

Código 1 se o Fed não responder, o robots.txt proibir, o formato mudar ou a trava recusar.
"""

import argparse
import sys
import time
from datetime import date

import numpy as np
import pandas as pd

from china_reserve.testar_acesso_fed_h10 import (HOST_FED, IDENTIFICADOR_CNY_H10, FedFormatoInesperado, FedNaoRespondeu,
                                               baixar_texto_fed, conferir_robots_fed, ler_cny_do_pacote_h10)
from china_reserve.arquivo_mercado_reserva import (COLUNAS_CAMBIO_FED, gravar_cambio_fed, ler_cambio_fed,
                                                     padronizar_cambio_fed)
from china_reserve.arquivo_reserva_algodao import ler_vendas_reserva

# O endereço do formulário do Fed (15/12/2026), só com o `lastobs` variável. lastobs=130 testado em 15/12/2026.
URL_PACOTE_H10_ULTIMAS = (f"https://{HOST_FED}/datadownload/Output.aspx?rel=H10&series=60f32914ab61dfab590e0e470153e3ae"
                          "&lastobs={lastobs}&from=&to=&filetype=csv&label=include&layout=seriescolumn&type=package")
FOLGA_OBSERVACOES = 15  # dias úteis a mais: feriados dos EUA e atraso de publicação do H.10
MINIMO_OBSERVACOES = 30
PAUSA_ANTES_DE_REPETIR_S = 10
FONTE_FED_H10 = "Board of Governors of the Federal Reserve System, H.10 Foreign Exchange Rates (Data Download Program)"
LINK_FED_H10 = "https://www.federalreserve.gov/releases/h10/"


def observacoes_para_cobrir(desde: date, hoje: date) -> int:
    return max(MINIMO_OBSERVACOES, int(np.busday_count(desde, hoje)) + FOLGA_OBSERVACOES)


def primeiro_dia_sem_cambio(dias_pregao: list[date], cambio: pd.DataFrame | None) -> date | None:
    """O pregão mais antigo sem linha no arquivo de câmbio (dia "ND" conta como lido: o Fed não vai preencher)."""
    lidos = set() if cambio is None else set(cambio["data"].dt.date)
    faltam = [dia for dia in dias_pregao if dia not in lidos]
    return min(faltam) if faltam else None


def tabela_cambio(serie: list[tuple[date, float | None]], data_coleta: date) -> pd.DataFrame:
    return padronizar_cambio_fed(pd.DataFrame(
        [{"data": pd.Timestamp(dia), "cny_por_usd": "" if valor is None else valor, "serie": IDENTIFICADOR_CNY_H10,
          "link": LINK_FED_H10, "fonte": FONTE_FED_H10, "data_coleta": pd.Timestamp(data_coleta)}
         for dia, valor in serie], columns=COLUNAS_CAMBIO_FED))


def juntar_cambio(atual: pd.DataFrame | None, novo: pd.DataFrame) -> pd.DataFrame:
    """Dia já no arquivo fica como está, salvo se lá era "ND" e o Fed agora tem valor; dia novo entra."""
    if atual is None or atual.empty:
        return novo
    com_valor_novo = novo.dropna(subset=["cny_por_usd"])
    preencher = atual["cny_por_usd"].isna() & atual["data"].isin(com_valor_novo["data"])
    mantido = atual[~preencher]
    entra = novo[~novo["data"].isin(mantido["data"])]
    return padronizar_cambio_fed(pd.concat([mantido, entra], ignore_index=True))


def trava_cambio(atual: pd.DataFrame | None, juntado: pd.DataFrame) -> str | None:
    if atual is not None and len(juntado) < len(atual):
        return f"o arquivo novo tem {len(juntado)} linhas, menos que as {len(atual)} atuais"
    if atual is not None and juntado["cny_por_usd"].notna().sum() < atual["cny_por_usd"].notna().sum():
        return "o arquivo novo tem menos dias com câmbio que o atual"
    if juntado["data"].duplicated().any():
        return "dia repetido"
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gravar", action="store_true", help="grava o arquivo (sem isto, só mostra)")
    args = parser.parse_args()

    vendas = ler_vendas_reserva()
    if vendas is None or vendas.empty:
        print("Sem arquivo de vendas da reserva: não há dias para cobrir.")
        return 1
    atual = ler_cambio_fed()
    hoje = date.today()
    desde = primeiro_dia_sem_cambio(sorted(set(vendas["data_pregao"].dt.date)), atual)
    if desde is None and atual is not None:
        desde = atual["data"].max().date()  # só as semanas novas
    lastobs = observacoes_para_cobrir(desde or hoje, hoje)
    try:
        conferir_robots_fed()
        resposta, _ = baixar_texto_fed(URL_PACOTE_H10_ULTIMAS.format(lastobs=lastobs))
        if resposta.status_code == 200 and not resposta.text:
            # Em 15/12/2026 o mesmo pedido voltou uma vez vazio (text/html, 0 bytes) e, segundos depois, com o CSV.
            time.sleep(PAUSA_ANTES_DE_REPETIR_S)
            resposta, _ = baixar_texto_fed(URL_PACOTE_H10_ULTIMAS.format(lastobs=lastobs))
        if resposta.status_code != 200:
            raise FedNaoRespondeu(f"HTTP {resposta.status_code} no pacote H.10")
        if "csv" not in resposta.headers.get("content-type", ""):
            raise FedFormatoInesperado(f"esperava CSV, veio {resposta.headers.get('content-type')}")
        novo = tabela_cambio(ler_cny_do_pacote_h10(resposta.text), hoje)
    except (FedNaoRespondeu, FedFormatoInesperado) as motivo:
        print(f"Fed H.10 falhou: {motivo}")
        return 1

    juntado = juntar_cambio(atual, novo)
    motivo = trava_cambio(atual, juntado)
    if motivo:
        print(f"Não gravado: {motivo}")
        return 1
    nd = juntado.loc[juntado["cny_por_usd"].isna(), "data"].dt.strftime("%d/%m/%Y").tolist()
    print(f"lastobs={lastobs}: {len(novo)} dias de {novo['data'].min():%d/%m/%Y} a {novo['data'].max():%d/%m/%Y}; "
          f"arquivo com {len(juntado)} dias; sem cotação (ND): {', '.join(nd) or 'nenhum'}")
    if args.gravar:
        gravar_cambio_fed(juntado)
        print("Gravado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
