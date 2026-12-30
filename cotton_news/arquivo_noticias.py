"""Arquivos do monitor de notícias: o contrato entre o script de atualização (que grava) e a tela (que só lê).

Dois arquivos em data/processed/cotton_news/:
- sites_noticias.csv: os sites monitorados (um feed RSS/Atom por linha), cadastrados com
  `python -m cotton_news.atualizar_noticias --adicionar ...`;
- noticias_sites_feeds.csv: uma linha por notícia (só título, data, site e link; nunca o texto, por direitos
  autorais), acumulada a cada coleta.
"""

from pathlib import Path

import pandas as pd

PASTA_NOTICIAS = Path(__file__).resolve().parents[1] / "data" / "processed" / "cotton_news"
CAMINHO_SITES_NOTICIAS = PASTA_NOTICIAS / "sites_noticias.csv"
CAMINHO_NOTICIAS = PASTA_NOTICIAS / "noticias_sites_feeds.csv"

# `url_termos`: a página de termos lida antes de cadastrar (CLAUDE.md: toda fonte com termos lidos).
COLUNAS_SITES_NOTICIAS = ["nome_site", "url_feed", "idioma", "url_termos", "data_cadastro"]
# `data_publicacao` em UTC (o fuso do feed é convertido; sem fuso no feed, fica vazia: não supomos um).
# `data_coleta` é a da primeira vez que a notícia foi vista; coletas seguintes não a mudam.
COLUNAS_NOTICIAS = ["site", "titulo", "data_publicacao", "link", "idioma", "url_feed", "data_coleta"]
FORMATO_DATA_HORA = "%Y-%m-%d %H:%M"


def _ler_csv(caminho: Path, colunas: list[str]) -> pd.DataFrame | None:
    if not caminho.exists():
        return None
    df = pd.read_csv(caminho, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    faltando = set(colunas) - set(df.columns)
    if faltando:
        raise ValueError(f"{caminho.name} sem as colunas {sorted(faltando)}")
    return df


def _gravar_csv(df: pd.DataFrame, caminho: Path, formato_por_coluna_data: dict[str, str]) -> None:
    # `;` e utf-8-sig: o arquivo abre direto no Excel em português (e com os títulos em chinês).
    caminho.parent.mkdir(parents=True, exist_ok=True)
    saida = df.copy()
    for coluna, formato in formato_por_coluna_data.items():
        saida[coluna] = saida[coluna].dt.strftime(formato).fillna("")
    saida.to_csv(caminho, sep=";", encoding="utf-8-sig", index=False)


def padronizar_sites_noticias(df: pd.DataFrame) -> pd.DataFrame:
    saida = df[COLUNAS_SITES_NOTICIAS].copy()
    for coluna in ["nome_site", "url_feed", "idioma", "url_termos"]:
        saida[coluna] = saida[coluna].fillna("").astype(str).str.strip()
    saida["data_cadastro"] = pd.to_datetime(saida["data_cadastro"]).astype("datetime64[ns]")
    return saida.reset_index(drop=True)


def ler_sites_noticias(caminho: Path | None = None) -> pd.DataFrame | None:
    df = _ler_csv(caminho or CAMINHO_SITES_NOTICIAS, COLUNAS_SITES_NOTICIAS)
    return None if df is None else padronizar_sites_noticias(df)


def gravar_sites_noticias(df: pd.DataFrame, caminho: Path | None = None) -> None:
    _gravar_csv(padronizar_sites_noticias(df), caminho or CAMINHO_SITES_NOTICIAS, {"data_cadastro": "%Y-%m-%d"})


def padronizar_noticias(df: pd.DataFrame) -> pd.DataFrame:
    """Mesmos tipos na gravação e na leitura; mais nova primeiro (sem data no fim)."""
    saida = df[COLUNAS_NOTICIAS].copy()
    for coluna in ["site", "titulo", "link", "idioma", "url_feed"]:
        saida[coluna] = saida[coluna].fillna("").astype(str)
    # `.astype("datetime64[ns]")`: o pandas 3 lê em outra resolução que o 2; assim o gravar → ler devolve igual.
    for coluna in ["data_publicacao", "data_coleta"]:
        saida[coluna] = pd.to_datetime(saida[coluna].replace("", None)).astype("datetime64[ns]")
    saida = saida.sort_values(["data_publicacao", "link"], ascending=[False, True], na_position="last")
    return saida.reset_index(drop=True)


def ler_noticias(caminho: Path | None = None) -> pd.DataFrame | None:
    """As notícias já tipadas; None se o arquivo ainda não existir (a tela mostra "data not available")."""
    df = _ler_csv(caminho or CAMINHO_NOTICIAS, COLUNAS_NOTICIAS)
    return None if df is None else padronizar_noticias(df)


def gravar_noticias(df: pd.DataFrame, caminho: Path | None = None) -> None:
    _gravar_csv(padronizar_noticias(df), caminho or CAMINHO_NOTICIAS,
                {"data_publicacao": FORMATO_DATA_HORA, "data_coleta": FORMATO_DATA_HORA})
