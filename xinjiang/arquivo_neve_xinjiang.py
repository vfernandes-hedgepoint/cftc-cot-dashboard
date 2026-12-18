"""Arquivo da neve diária nas cabeceiras dos rios de Xinjiang: o contrato entre o script de atualização (que
grava) e a tela (que só lê). Uma linha por ponto (rio) e dia, desde 01/10/2017."""

from pathlib import Path

import pandas as pd

CAMINHO_NEVE_XINJIANG = (Path(__file__).resolve().parents[1] / "data" / "processed" / "xinjiang"
                         / "neve_cabeceiras_xinjiang_diaria.csv")

# Sem data de publicação: o Open-Meteo não informa quando cada dia do ERA5-Land saiu (a mesma exceção da
# temperatura, registrada no README do módulo). Fica a data de coleta.
COLUNAS_NEVE_XINJIANG = [
    "data", "regiao", "rio", "prefeituras", "local", "latitude", "longitude", "altitude_celula_m", "neve_cm",
    "fonte", "modelo", "url_fonte", "data_coleta",
]
COLUNAS_DECIMAIS = ["latitude", "longitude", "altitude_celula_m", "neve_cm"]
COLUNAS_DATAS = ["data", "data_coleta"]
COLUNAS_TEXTO = ["regiao", "rio", "prefeituras", "local", "fonte", "modelo", "url_fonte"]


def padronizar_neve_xinjiang(df: pd.DataFrame) -> pd.DataFrame:
    """Mesmos tipos na gravação e na leitura: decimais (vazio = NaN), datas, texto."""
    saida = df[COLUNAS_NEVE_XINJIANG].copy()
    for coluna in COLUNAS_DECIMAIS:
        saida[coluna] = pd.to_numeric(saida[coluna]).astype(float)
    for coluna in COLUNAS_DATAS:
        saida[coluna] = pd.to_datetime(saida[coluna])
    for coluna in COLUNAS_TEXTO:
        saida[coluna] = saida[coluna].fillna("").astype(str)
    return saida.sort_values(["regiao", "rio", "data"]).reset_index(drop=True)


def ler_neve_xinjiang(caminho: Path | None = None) -> pd.DataFrame | None:
    """O arquivo já tipado; None se ainda não existir (a tela mostra "data not available")."""
    caminho = caminho or CAMINHO_NEVE_XINJIANG
    if not caminho.exists():
        return None
    df = pd.read_csv(caminho, sep=";", encoding="utf-8-sig", keep_default_na=False, na_values=[""])
    faltando = set(COLUNAS_NEVE_XINJIANG) - set(df.columns)
    if faltando:
        raise ValueError(f"{caminho.name} sem as colunas {sorted(faltando)}")
    return padronizar_neve_xinjiang(df)


def gravar_neve_xinjiang(df: pd.DataFrame, caminho: Path | None = None) -> None:
    # `;` e utf-8-sig: o arquivo abre direto no Excel em português.
    caminho = caminho or CAMINHO_NEVE_XINJIANG
    caminho.parent.mkdir(parents=True, exist_ok=True)
    saida = padronizar_neve_xinjiang(df)
    for coluna in COLUNAS_DATAS:
        saida[coluna] = saida[coluna].dt.strftime("%Y-%m-%d")
    saida.to_csv(caminho, sep=";", encoding="utf-8-sig", index=False)


def contar_dias_com_valor_por_rio(df: pd.DataFrame) -> pd.Series:
    return df["neve_cm"].notna().groupby(df["rio"]).sum().astype(int)


def ultimo_dia_com_valor_por_rio(df: pd.DataFrame) -> pd.Series:
    return df[df["neve_cm"].notna()].groupby("rio")["data"].max()
