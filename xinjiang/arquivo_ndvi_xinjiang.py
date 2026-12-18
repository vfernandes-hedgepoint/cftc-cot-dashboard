"""Arquivo do NDVI de Xinjiang (GLAM, máscara de algodão GDA 2025): o contrato entre o script de atualização
(que grava) e a tela (que só lê). Uma linha por composição de 8 dias, desde 2018."""

from pathlib import Path

import pandas as pd

CAMINHO_NDVI_XINJIANG = (Path(__file__).resolve().parents[1] / "data" / "processed" / "xinjiang"
                         / "ndvi_xinjiang_glam_8dias.csv")

# Não há data de publicação por composição: a GLAM só informa quando a tabela foi gerada (a hora do pedido).
# Ficam a data de cada composição e a data de coleta (mesma exceção do Open-Meteo, registrada no README).
# `composicao` = dia do ano do início da composição (097 = 7/abr, ou 6/abr em ano bissexto): é por ele que a
# GLAM casa os anos na média, e por ele que a tela põe todos os anos no mesmo eixo.
COLUNAS_NDVI_XINJIANG = [
    "ano", "composicao", "data_inicio", "data_fim", "origem_glam", "ndvi", "pixels_com_valor", "pixels_da_mascara",
    "area", "id_glam", "mascara", "satelite", "versao_banco", "fonte", "url_fonte", "data_coleta",
]
COLUNAS_INTEIRAS = ["ano", "composicao", "pixels_com_valor", "pixels_da_mascara", "id_glam"]
COLUNAS_DATAS = ["data_inicio", "data_fim", "data_coleta"]
COLUNAS_TEXTO = ["origem_glam", "area", "mascara", "satelite", "versao_banco", "fonte", "url_fonte"]


def padronizar_ndvi_xinjiang(df: pd.DataFrame) -> pd.DataFrame:
    """Mesmos tipos na gravação e na leitura: inteiros, NDVI decimal (vazio = NaN), datas, texto."""
    saida = df[COLUNAS_NDVI_XINJIANG].copy()
    for coluna in COLUNAS_INTEIRAS:
        saida[coluna] = pd.to_numeric(saida[coluna]).astype(int)
    saida["ndvi"] = pd.to_numeric(saida["ndvi"]).astype(float)
    for coluna in COLUNAS_DATAS:
        saida[coluna] = pd.to_datetime(saida[coluna])
    for coluna in COLUNAS_TEXTO:
        saida[coluna] = saida[coluna].fillna("").astype(str)
    return saida.sort_values(["area", "ano", "composicao"]).reset_index(drop=True)


def ler_ndvi_xinjiang(caminho: Path | None = None) -> pd.DataFrame | None:
    """O arquivo já tipado; None se ainda não existir (a tela mostra "data not available")."""
    caminho = caminho or CAMINHO_NDVI_XINJIANG
    if not caminho.exists():
        return None
    df = pd.read_csv(caminho, sep=";", encoding="utf-8-sig", keep_default_na=False, na_values=[""])
    faltando = set(COLUNAS_NDVI_XINJIANG) - set(df.columns)
    if faltando:
        raise ValueError(f"{caminho.name} sem as colunas {sorted(faltando)}")
    return padronizar_ndvi_xinjiang(df)


def gravar_ndvi_xinjiang(df: pd.DataFrame, caminho: Path | None = None) -> None:
    # `;` e utf-8-sig: o arquivo abre direto no Excel em português.
    caminho = caminho or CAMINHO_NDVI_XINJIANG
    caminho.parent.mkdir(parents=True, exist_ok=True)
    saida = padronizar_ndvi_xinjiang(df)
    for coluna in COLUNAS_DATAS:
        saida[coluna] = saida[coluna].dt.strftime("%Y-%m-%d")
    saida.to_csv(caminho, sep=";", encoding="utf-8-sig", index=False)
