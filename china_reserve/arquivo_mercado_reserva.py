"""Arquivos de mercado ao lado da reserva: o contrato entre os scripts de atualização (que gravam) e a tela (que lê).

- futuros_algodao_czce_diario.csv: todos os contratos de algodão (CF) da CZCE nos dias de pregão da reserva.
- cambio_cny_usd_fed_h10_diario.csv: yuan por dólar do Fed (H.10), vazio nos feriados dos EUA ("ND").
- programas_venda_reserva_usda.csv: totais dos programas de venda anteriores, transcritos à mão dos relatórios do
  USDA (PDF), um número por linha e por relatório, para as divergências entre relatórios ficarem à vista.
"""

from pathlib import Path

import pandas as pd

from china_reserve.arquivo_reserva_algodao import PASTA_RESERVA, _datas_reserva, _gravar_csv_reserva, _ler_csv_reserva

CAMINHO_FUTUROS_CZCE = PASTA_RESERVA / "futuros_algodao_czce_diario.csv"
CAMINHO_CAMBIO_FED_H10 = PASTA_RESERVA / "cambio_cny_usd_fed_h10_diario.csv"
CAMINHO_PROGRAMAS_USDA = PASTA_RESERVA / "programas_venda_reserva_usda.csv"

# Yuan por tonelada, como no arquivo da CZCE (ajuste = 今结算; posição em aberto = 持仓量, em lotes).
COLUNAS_FUTUROS_CZCE = ["data_pregao", "contrato", "ajuste_yuan_t", "fechamento_yuan_t", "volume_lotes",
                        "posicao_aberta_lotes", "link", "fonte", "data_coleta"]
NUMERICAS_FUTUROS_CZCE = ["ajuste_yuan_t", "fechamento_yuan_t", "volume_lotes", "posicao_aberta_lotes"]
COLUNAS_CAMBIO_FED = ["data", "cny_por_usd", "serie", "link", "fonte", "data_coleta"]
# Ofertado e vendido em toneladas métricas, como texto: os relatórios dizem "more than 1 MMT", "about 1.1 MMT" ou
# "target", e virar número perderia isso. Vazio = o relatório não diz. `trecho` é a frase do relatório, para
# conferir sem abrir o PDF.
COLUNAS_PROGRAMAS_USDA = ["programa", "periodo", "ofertado_t", "vendido_t", "relatorio", "data_relatorio", "link",
                          "trecho", "data_coleta"]


def padronizar_futuros_czce(df: pd.DataFrame) -> pd.DataFrame:
    saida = df[COLUNAS_FUTUROS_CZCE].copy()
    for coluna in NUMERICAS_FUTUROS_CZCE:
        saida[coluna] = pd.to_numeric(saida[coluna].replace("", None)).astype(float)
    for coluna in ["contrato", "link", "fonte"]:
        saida[coluna] = saida[coluna].fillna("").astype(str)
    saida = _datas_reserva(saida, ["data_pregao", "data_coleta"])
    return saida.sort_values(["data_pregao", "contrato"]).reset_index(drop=True)


def padronizar_cambio_fed(df: pd.DataFrame) -> pd.DataFrame:
    saida = df[COLUNAS_CAMBIO_FED].copy()
    # Vazio = "ND" do Fed (feriado nos EUA): fica NaN, nunca o dia anterior.
    saida["cny_por_usd"] = pd.to_numeric(saida["cny_por_usd"].replace("", None)).astype(float)
    for coluna in ["serie", "link", "fonte"]:
        saida[coluna] = saida[coluna].fillna("").astype(str)
    saida = _datas_reserva(saida, ["data", "data_coleta"])
    return saida.sort_values("data").reset_index(drop=True)


def padronizar_programas_usda(df: pd.DataFrame) -> pd.DataFrame:
    saida = df[COLUNAS_PROGRAMAS_USDA].copy()
    for coluna in ["programa", "periodo", "ofertado_t", "vendido_t", "relatorio", "link", "trecho"]:
        saida[coluna] = saida[coluna].fillna("").astype(str)
    saida = _datas_reserva(saida, ["data_relatorio", "data_coleta"])
    return saida.reset_index(drop=True)  # a ordem do arquivo é a da tabela na tela


def ler_futuros_czce(caminho: Path | None = None) -> pd.DataFrame | None:
    return _ler_csv_reserva(caminho or CAMINHO_FUTUROS_CZCE, COLUNAS_FUTUROS_CZCE, padronizar_futuros_czce)


def gravar_futuros_czce(df: pd.DataFrame, caminho: Path | None = None) -> None:
    _gravar_csv_reserva(padronizar_futuros_czce(df), caminho or CAMINHO_FUTUROS_CZCE)


def ler_cambio_fed(caminho: Path | None = None) -> pd.DataFrame | None:
    return _ler_csv_reserva(caminho or CAMINHO_CAMBIO_FED_H10, COLUNAS_CAMBIO_FED, padronizar_cambio_fed)


def gravar_cambio_fed(df: pd.DataFrame, caminho: Path | None = None) -> None:
    _gravar_csv_reserva(padronizar_cambio_fed(df), caminho or CAMINHO_CAMBIO_FED_H10)


def ler_programas_usda(caminho: Path | None = None) -> pd.DataFrame | None:
    return _ler_csv_reserva(caminho or CAMINHO_PROGRAMAS_USDA, COLUNAS_PROGRAMAS_USDA, padronizar_programas_usda)
