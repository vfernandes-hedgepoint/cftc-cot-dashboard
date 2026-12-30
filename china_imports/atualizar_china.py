"""Atualiza data/processed/china_imports/importacoes_china_algodao.csv: importações mensais de algodão da China pela GACC
(tabela 14, linha Cotton), desde jan/2018, com o UN Comtrade nos meses que a GACC não publicou.
Roda sem interação (GitHub Actions). Precisa de COMTRADE_API_KEY no ambiente ou no .streamlit/secrets.toml local
(lida pela get_api_key do monitor da Austrália: a mesma chave serve aos dois).

Da raiz do projeto:
    python -m china_imports.atualizar_china            # só baixa e mostra
    python -m china_imports.atualizar_china --gravar   # grava, se não ficar pior que o arquivo atual

Sai com código 1 (sem gravar nada) se qualquer página falhar ou mudar de formato, ou se a chave do
Comtrade faltar ou for recusada.
"""

import argparse
import sys
import time
from datetime import date

import pandas as pd

from australia.exports_comtrade import get_api_key
from china_imports.comtrade_importacoes_china import (FONTE_COMTRADE, ComtradeChaveRecusada, ComtradeFalhou,
                                                    preencher_buracos_com_comtrade)
from china_imports.gacc_tabela_14 import (COLUNAS_COTTON_GACC, URL_INDICE_ANO, URL_INDICE_ANO_CORRENTE,
                                        GaccFormatoInesperado, GaccNaoRespondeu,
                                        achar_links_tabela_14_por_mes, baixar_pagina_gacc,
                                        extrair_linha_cotton)
from china_imports.arquivo_importacoes_china import (CAMINHO_IMPORTACOES_CHINA, contar_meses_com_valor,
                                                     gravar_importacoes_china, ler_importacoes_china,
                                                     padronizar_importacoes_china)

ANO_INICIAL_GACC = 2018  # 1º ano com índice no site (monthly2017.html e antes: HTTP 404, 21/10/2026)
PAUSA_ENTRE_PEDIDOS_GACC_S = 1.0  # ~105 páginas: sem pausa seriam rajadas num site de governo
FONTE_GACC = "GACC"
NOME_CHAVE_COMTRADE = "COMTRADE_API_KEY"


def coletar_linhas_cotton_gacc(ano_final: int, pausa_s: float = PAUSA_ENTRE_PEDIDOS_GACC_S) -> list[dict]:
    """Linha Cotton de cada tabela (14) publicada, de ANO_INICIAL_GACC até `ano_final`."""
    linhas = []
    for ano in range(ANO_INICIAL_GACC, ano_final + 1):
        # O ano corrente só existe em monthly.html; os fechados, em monthly{ano}.html.
        url_indice = URL_INDICE_ANO_CORRENTE if ano == ano_final else URL_INDICE_ANO.format(ano=ano)
        indice, _ = baixar_pagina_gacc(url_indice)
        time.sleep(pausa_s)
        links = achar_links_tabela_14_por_mes(indice, url_indice)
        if not links and ano < ano_final:
            raise GaccFormatoInesperado(f"índice de {ano} (ano fechado) sem nenhum mês publicado")
        for mes in sorted(links):
            pagina, _ = baixar_pagina_gacc(links[mes])
            time.sleep(pausa_s)
            linha = extrair_linha_cotton(pagina)
            if linha["ano"] != ano:
                continue  # em janeiro, monthly.html ainda pode ser o índice do ano anterior
            if linha["mes_numero"] != mes:
                raise GaccFormatoInesperado(
                    f"link de {mes}/{ano} abriu a tabela de {linha['mes_numero']}/{linha['ano']}")
            linha["url_fonte"] = links[mes]
            linhas.append(linha)
        print(f"  {ano}: {sum(1 for l in linhas if l['ano'] == ano)} tabelas", flush=True)
    return linhas


def montar_serie_mensal_china(linhas_cotton: list[dict], data_coleta: date) -> pd.DataFrame:
    """Um mês por linha, de jan/ANO_INICIAL_GACC ao último publicado. Mês sem tabela (set-out/2024) ou
    sem valor do mês (jan-fev/2020) fica vazio e sem fonte: nunca é estimado."""
    publicadas = pd.DataFrame(linhas_cotton)
    publicadas["mes"] = pd.to_datetime({"year": publicadas["ano"], "month": publicadas["mes_numero"], "day": 1})
    publicadas = publicadas.drop_duplicates("mes", keep="last").set_index("mes")
    grade = pd.date_range(f"{ANO_INICIAL_GACC}-01-01", publicadas.index.max(), freq="MS", name="mes")
    serie = publicadas.reindex(grade).reset_index()
    serie["fonte"] = [FONTE_GACC if pd.notna(v) else "" for v in serie["volume_toneladas"]]
    serie["url_fonte"] = serie["url_fonte"].fillna("")
    serie["data_coleta"] = pd.Timestamp(data_coleta)
    for coluna in COLUNAS_COTTON_GACC:
        serie[coluna] = pd.to_numeric(serie[coluna])
    return padronizar_importacoes_china(serie)


def motivo_para_nao_gravar(nova: pd.DataFrame, atual: pd.DataFrame | None) -> str | None:
    """Nunca grava arquivo pior que o atual: menos meses com valor ou último mês mais antigo."""
    if atual is None or atual.empty:
        return None
    meses_nova, meses_atual = contar_meses_com_valor(nova), contar_meses_com_valor(atual)
    if meses_nova < meses_atual:
        return f"a série nova tem {meses_nova} meses com valor e o arquivo atual tem {meses_atual}"
    if nova["mes"].max() < atual["mes"].max():
        return (f"a série nova termina em {nova['mes'].max():%m/%Y} e o arquivo atual em "
                f"{atual['mes'].max():%m/%Y}")
    return None


def conferir_comtrade_contra_acumulado_gacc(serie: pd.DataFrame) -> list[str]:
    """Para cada sequência de meses do Comtrade, a soma deles contra o que o acumulado da GACC implica
    (fev/2020: acumulado jan-fev; set-out/2024: acumulado nov - acumulado ago - nov). Só conferência:
    nenhum número da série vem daqui."""
    s = serie.set_index("mes")
    grupos: list[list[pd.Timestamp]] = []
    for mes in s.index[s["fonte"] == FONTE_COMTRADE]:
        if grupos and grupos[-1][-1] + pd.DateOffset(months=1) == mes and grupos[-1][-1].year == mes.year:
            grupos[-1].append(mes)
        else:
            grupos.append([mes])
    linhas = []
    for grupo in grupos:
        primeiro, ultimo = grupo[0], grupo[-1]
        rotulo = f"{primeiro:%m/%Y}-{ultimo:%m/%Y}"
        if pd.notna(s.at[ultimo, "acumulado_ano_toneladas"]):  # acumulado publicado no próprio mês
            fim, mes_seguinte = ultimo, 0
        else:
            fim = ultimo + pd.DateOffset(months=1)
            if fim not in s.index or fim.year != ultimo.year or pd.isna(s.at[fim, "acumulado_ano_toneladas"]):
                linhas.append(f"{rotulo}: sem acumulado da GACC para conferir")
                continue
            mes_seguinte = s.at[fim, "volume_toneladas"]
        antes = primeiro - pd.DateOffset(months=1)
        acumulado_antes = 0 if primeiro.month == 1 else s.at[antes, "acumulado_ano_toneladas"]
        if pd.isna(acumulado_antes) or pd.isna(mes_seguinte):
            linhas.append(f"{rotulo}: sem acumulado da GACC para conferir")
            continue
        gacc = int(s.at[fim, "acumulado_ano_toneladas"] - acumulado_antes - mes_seguinte)
        comtrade = int(s.loc[grupo, "volume_toneladas"].sum())
        linhas.append(f"{rotulo}: UN Comtrade {comtrade:,} t; GACC pelo acumulado {gacc:,} t "
                      f"(diferença {comtrade - gacc:+,} t; a GACC arredonda a 10 mil t)")
    return linhas


def imprimir_resumo_china(serie: pd.DataFrame) -> None:
    vazios = serie.loc[serie["volume_toneladas"].isna(), "mes"].dt.strftime("%m/%Y").tolist()
    do_comtrade = serie.loc[serie["fonte"] == FONTE_COMTRADE, "mes"].dt.strftime("%m/%Y").tolist()
    print(f"\n{len(serie)} meses de {serie['mes'].min():%m/%Y} a {serie['mes'].max():%m/%Y}; "
          f"{contar_meses_com_valor(serie)} com valor do mês.")
    print(f"Meses do UN Comtrade: {', '.join(do_comtrade) or 'nenhum'}")
    for linha in conferir_comtrade_contra_acumulado_gacc(serie):
        print(f"  conferência {linha}")
    print(f"Meses sem valor do mês: {', '.join(vazios) or 'nenhum'}")
    colunas = ["mes", "volume_toneladas", "valor_mil_usd", "acumulado_ano_toneladas", "data_publicacao"]
    print(serie[colunas].tail(6).to_string(index=False))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gravar", action="store_true", help=f"grava em {CAMINHO_IMPORTACOES_CHINA}")
    argumentos = parser.parse_args()

    # Mesma leitura do conector da Austrália (função do Vitor, reaproveitada): ambiente (Secret no GitHub) e,
    # fora dele, o .streamlit/secrets.toml local. Antes era o .env com python-dotenv. O valor nunca vai para log.
    chave_comtrade = get_api_key()
    if not chave_comtrade:  # checa antes da GACC para não gastar 3 min à toa
        print(f"ERRO, nada gravado: {NOME_CHAVE_COMTRADE} ausente (ambiente ou .streamlit/secrets.toml).", file=sys.stderr)
        return 1

    hoje = date.today()
    print(f"GACC: lendo tabelas (14) de {ANO_INICIAL_GACC} a {hoje.year}...", flush=True)
    try:
        serie = montar_serie_mensal_china(coletar_linhas_cotton_gacc(hoje.year), hoje)
        print("UN Comtrade: meses que a GACC não publicou...", flush=True)
        serie = preencher_buracos_com_comtrade(serie, chave_comtrade, hoje)
    except ComtradeChaveRecusada as erro:
        print(f"ERRO, nada gravado: {erro}. Verifique a {NOME_CHAVE_COMTRADE}.", file=sys.stderr)
        return 1
    except (GaccNaoRespondeu, GaccFormatoInesperado, ComtradeFalhou) as erro:
        print(f"ERRO, nada gravado: {erro}", file=sys.stderr)
        return 1
    imprimir_resumo_china(serie)

    if not argumentos.gravar:
        print("\nSem --gravar: nada foi gravado.")
        return 0
    motivo = motivo_para_nao_gravar(serie, ler_importacoes_china())
    if motivo:
        print(f"ERRO, nada gravado: {motivo}.", file=sys.stderr)
        return 1
    gravar_importacoes_china(serie)
    print(f"\nGravado: {CAMINHO_IMPORTACOES_CHINA}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
