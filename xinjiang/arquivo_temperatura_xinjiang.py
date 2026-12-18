"""Arquivo da temperatura diária de Xinjiang: o contrato entre o script de atualização (que grava) e a
tela (que só lê). Uma linha por ponto e dia, desde 01/01/2018."""

from pathlib import Path

import pandas as pd

CAMINHO_TEMPERATURA_XINJIANG = (Path(__file__).resolve().parents[1] / "data" / "processed" / "xinjiang"
                                / "temperatura_xinjiang_diaria.csv")

# Não há data de publicação: o Open-Meteo não informa quando cada dia do ERA5-Land saiu. Fica a data de
# coleta, e a tela mostra "último dia disponível" e "coletado em" (exceção registrada no README do módulo).
COLUNAS_TEMPERATURA_XINJIANG = [
    "data", "regiao", "prefeitura", "cidade", "latitude", "longitude", "tmin_c", "tmax_c", "fonte",
    "modelo", "url_fonte", "data_coleta",
]
COLUNAS_DECIMAIS = ["latitude", "longitude", "tmin_c", "tmax_c"]
COLUNAS_DATAS = ["data", "data_coleta"]
COLUNAS_TEXTO = ["regiao", "prefeitura", "cidade", "fonte", "modelo", "url_fonte"]


def padronizar_temperatura_xinjiang(df: pd.DataFrame) -> pd.DataFrame:
    """Mesmos tipos na gravação e na leitura: decimais (vazio = NaN), datas, texto."""
    saida = df[COLUNAS_TEMPERATURA_XINJIANG].copy()
    for coluna in COLUNAS_DECIMAIS:
        saida[coluna] = pd.to_numeric(saida[coluna]).astype(float)
    for coluna in COLUNAS_DATAS:
        saida[coluna] = pd.to_datetime(saida[coluna])
    for coluna in COLUNAS_TEXTO:
        saida[coluna] = saida[coluna].fillna("").astype(str)
    return saida.sort_values(["regiao", "cidade", "data"]).reset_index(drop=True)


def ler_temperatura_xinjiang(caminho: Path | None = None) -> pd.DataFrame | None:
    """O arquivo já tipado; None se ainda não existir (a tela mostra "data not available")."""
    caminho = caminho or CAMINHO_TEMPERATURA_XINJIANG
    if not caminho.exists():
        return None
    df = pd.read_csv(caminho, sep=";", encoding="utf-8-sig", keep_default_na=False, na_values=[""])
    faltando = set(COLUNAS_TEMPERATURA_XINJIANG) - set(df.columns)
    if faltando:
        raise ValueError(f"{caminho.name} sem as colunas {sorted(faltando)}")
    return padronizar_temperatura_xinjiang(df)


def gravar_temperatura_xinjiang(df: pd.DataFrame, caminho: Path | None = None) -> None:
    # `;` e utf-8-sig: o arquivo abre direto no Excel em português.
    caminho = caminho or CAMINHO_TEMPERATURA_XINJIANG
    caminho.parent.mkdir(parents=True, exist_ok=True)
    saida = padronizar_temperatura_xinjiang(df)
    for coluna in COLUNAS_DATAS:
        saida[coluna] = saida[coluna].dt.strftime("%Y-%m-%d")
    saida.to_csv(caminho, sep=";", encoding="utf-8-sig", index=False)


def contar_dias_com_valor_por_ponto(df: pd.DataFrame) -> pd.Series:
    """Dias com Tmin e Tmax, por cidade (cada ponto é uma cidade)."""
    com_valor = df["tmin_c"].notna() & df["tmax_c"].notna()
    return com_valor.groupby(df["cidade"]).sum().astype(int)


def ultimo_dia_com_valor_por_ponto(df: pd.DataFrame) -> pd.Series:
    com_valor = df[df["tmin_c"].notna() & df["tmax_c"].notna()]
    return com_valor.groupby("cidade")["data"].max()
