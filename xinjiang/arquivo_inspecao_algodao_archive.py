"""Arquivo do histórico do volume inspecionado (公检, total nacional) das safras anteriores, lido das manchetes nas
cópias da home do cottonchina guardadas pelo Internet Archive: o contrato entre o script
`xinjiang/atualizar_archive_inspecao_algodao.py` (que grava) e a tela (que lê). Uma linha por data de corte.

Pontos soltos, não série: o Archive guardou a home só de vez em quando, e a manchete fica poucas horas nela (22
pontos de 2021 a 2025 em 15/12/2026; decisão do Rocco de 15/12/2026: usar como pontos soltos, nunca ligados). Só
números, datas e links, como no arquivo do robô; o título da notícia não é gravado.
"""

from pathlib import Path

import pandas as pd

CAMINHO_INSPECAO_ALGODAO_ARCHIVE = (Path(__file__).resolve().parents[1] / "data" / "processed" / "china_production"
                                    / "inspecao_algodao_china_internet_archive.csv")
COLUNAS_INSPECAO_ALGODAO_ARCHIVE = [
    "ano_algodao", "data_corte", "mil_toneladas_china", "indicador", "url_copia", "copia_em_utc",
    "data_publicacao", "fonte", "url_fonte", "data_coleta",
]
# `url_copia`: a cópia do Archive onde o número foi lido (o link que a tela mostra); `copia_em_utc`: quando o Archive
# guardou a home ("AAAA-MM-DD HH:MM"); `data_publicacao`: hora de Pequim da notícia, do site, se a lista a trazia.
COLUNAS_TEXTO_ARCHIVE = ["indicador", "url_copia", "copia_em_utc", "data_publicacao", "fonte", "url_fonte"]


def padronizar_inspecao_algodao_archive(df: pd.DataFrame) -> pd.DataFrame:
    saida = df[COLUNAS_INSPECAO_ALGODAO_ARCHIVE].copy()
    saida["ano_algodao"] = pd.to_numeric(saida["ano_algodao"]).astype(int)
    saida["mil_toneladas_china"] = pd.to_numeric(saida["mil_toneladas_china"]).astype(float)
    for coluna in ["data_corte", "data_coleta"]:
        saida[coluna] = pd.to_datetime(saida[coluna]).astype("datetime64[ns]")
    for coluna in COLUNAS_TEXTO_ARCHIVE:
        saida[coluna] = saida[coluna].fillna("").astype(str)
    return saida.sort_values(["ano_algodao", "data_corte"]).reset_index(drop=True)


def ler_inspecao_algodao_archive(caminho: Path | None = None) -> pd.DataFrame | None:
    """O arquivo já tipado; None se não existir (a tela diz "data not available" para as safras anteriores)."""
    caminho = caminho or CAMINHO_INSPECAO_ALGODAO_ARCHIVE
    if not caminho.exists():
        return None
    df = pd.read_csv(caminho, sep=";", encoding="utf-8-sig", keep_default_na=False, na_values=[""],
                     dtype={"data_publicacao": str, "copia_em_utc": str})
    faltando = set(COLUNAS_INSPECAO_ALGODAO_ARCHIVE) - set(df.columns)
    if faltando:
        raise ValueError(f"{caminho.name} sem as colunas {sorted(faltando)}")
    return padronizar_inspecao_algodao_archive(df)


def gravar_inspecao_algodao_archive(df: pd.DataFrame, caminho: Path | None = None) -> None:
    # Mesmo formato do arquivo do robô: `;`, utf-8-sig (abre no Excel) e "\n" fixo.
    caminho = caminho or CAMINHO_INSPECAO_ALGODAO_ARCHIVE
    caminho.parent.mkdir(parents=True, exist_ok=True)
    saida = padronizar_inspecao_algodao_archive(df)
    for coluna in ["data_corte", "data_coleta"]:
        saida[coluna] = saida[coluna].dt.strftime("%Y-%m-%d")
    saida.to_csv(caminho, sep=";", encoding="utf-8-sig", index=False, lineterminator="\n")
