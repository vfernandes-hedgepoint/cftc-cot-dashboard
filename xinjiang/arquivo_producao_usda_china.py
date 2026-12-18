"""Arquivo da estimativa de produção de algodão da China do USDA (FAS, PSD Online): o contrato entre o script
`xinjiang/atualizar_usda_psd_algodao_china.py` (que grava) e a tela do 公检 (que mostra o % já inspecionado
dela, rotulado como estimativa; pedido do Rocco, 15/12/2026). Uma linha por ano comercial do USDA.

O ano comercial N do USDA para o algodão (ago/N a jul/N+1) casa com o ano algodoeiro N do 公检 (set/N a ago/N+1):
o mesmo algodão colhido no outono de N. A diferença de um mês nas bordas não muda a colheita.
"""

from pathlib import Path

import pandas as pd

CAMINHO_PRODUCAO_USDA_CHINA = (Path(__file__).resolve().parents[1] / "data" / "processed" / "china_production"
                               / "producao_algodao_china_usda_psd.csv")
COLUNAS_PRODUCAO_USDA_CHINA = [
    "ano_comercial", "mil_fardos_480lb", "mil_toneladas", "atualizacao_psd", "data_publicacao", "fonte", "url_fonte",
    "data_coleta",
]
# `atualizacao_psd` ("AAAA-MM"): o mês da última revisão daquele ano no PSD (a do WASDE do mês); `data_publicacao`:
# o Last-Modified do arquivo do PSD na coleta.
COLUNAS_TEXTO_USDA = ["atualizacao_psd", "fonte", "url_fonte"]


def padronizar_producao_usda_china(df: pd.DataFrame) -> pd.DataFrame:
    saida = df[COLUNAS_PRODUCAO_USDA_CHINA].copy()
    saida["ano_comercial"] = pd.to_numeric(saida["ano_comercial"]).astype(int)
    for coluna in ["mil_fardos_480lb", "mil_toneladas"]:
        saida[coluna] = pd.to_numeric(saida[coluna]).astype(float)
    for coluna in ["data_publicacao", "data_coleta"]:
        saida[coluna] = pd.to_datetime(saida[coluna]).astype("datetime64[ns]")
    for coluna in COLUNAS_TEXTO_USDA:
        saida[coluna] = saida[coluna].fillna("").astype(str)
    return saida.sort_values("ano_comercial").reset_index(drop=True)


def ler_producao_usda_china(caminho: Path | None = None) -> pd.DataFrame | None:
    caminho = caminho or CAMINHO_PRODUCAO_USDA_CHINA
    if not caminho.exists():
        return None
    df = pd.read_csv(caminho, sep=";", encoding="utf-8-sig", dtype={"atualizacao_psd": str})
    faltando = set(COLUNAS_PRODUCAO_USDA_CHINA) - set(df.columns)
    if faltando:
        raise ValueError(f"{caminho.name} sem as colunas {sorted(faltando)}")
    return padronizar_producao_usda_china(df)


def gravar_producao_usda_china(df: pd.DataFrame, caminho: Path | None = None) -> None:
    caminho = caminho or CAMINHO_PRODUCAO_USDA_CHINA
    caminho.parent.mkdir(parents=True, exist_ok=True)
    saida = padronizar_producao_usda_china(df)
    for coluna in ["data_publicacao", "data_coleta"]:
        saida[coluna] = saida[coluna].dt.strftime("%Y-%m-%d")
    saida.to_csv(caminho, sep=";", encoding="utf-8-sig", index=False, lineterminator="\n")
