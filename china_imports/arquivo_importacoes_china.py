"""Arquivo das importações mensais de algodão da China: o contrato entre o script de atualização
(que grava) e a tela (que só lê). Um mês por linha, desde jan/2018."""

from pathlib import Path

import pandas as pd

CAMINHO_IMPORTACOES_CHINA = (Path(__file__).resolve().parents[1] / "data" / "processed" / "china_imports"
                             / "importacoes_china_algodao.csv")

# `fonte` diz de onde vieram os valores DO MÊS (quantidade e valor). Acumulado e variação a/a são
# sempre da GACC e ficam vazios quando ela não publicou. Mês sem fonte = ninguém publicou.
COLUNAS_IMPORTACOES_CHINA = [
    "mes", "volume_toneladas", "valor_mil_usd", "acumulado_ano_toneladas", "acumulado_ano_valor_mil_usd",
    "variacao_aa_quantidade_pct", "variacao_aa_valor_pct", "fonte", "url_fonte", "data_publicacao",
    "data_coleta",
]
COLUNAS_TONELADAS = ["volume_toneladas", "acumulado_ano_toneladas"]
COLUNAS_DECIMAIS = ["valor_mil_usd", "acumulado_ano_valor_mil_usd", "variacao_aa_quantidade_pct",
                    "variacao_aa_valor_pct"]
COLUNAS_DATAS = ["mes", "data_publicacao", "data_coleta"]
COLUNAS_TEXTO = ["fonte", "url_fonte"]


def padronizar_importacoes_china(df: pd.DataFrame) -> pd.DataFrame:
    """Mesmos tipos na gravação e na leitura: t em inteiro com vazio (Int64), datas, texto."""
    saida = df[COLUNAS_IMPORTACOES_CHINA].copy()
    for coluna in COLUNAS_TONELADAS:
        saida[coluna] = pd.array(pd.to_numeric(saida[coluna]).round(), dtype="Int64")
    for coluna in COLUNAS_DECIMAIS:
        saida[coluna] = pd.to_numeric(saida[coluna]).astype(float)
    for coluna in COLUNAS_DATAS:
        saida[coluna] = pd.to_datetime(saida[coluna])
    for coluna in COLUNAS_TEXTO:
        saida[coluna] = saida[coluna].fillna("").astype(str)
    return saida.sort_values("mes").reset_index(drop=True)


def ler_importacoes_china(caminho: Path | None = None) -> pd.DataFrame | None:
    """O arquivo já tipado; None se ainda não existir (a tela mostra "data not available")."""
    caminho = caminho or CAMINHO_IMPORTACOES_CHINA
    if not caminho.exists():
        return None
    df = pd.read_csv(caminho, sep=";", encoding="utf-8-sig", keep_default_na=False, na_values=[""])
    faltando = set(COLUNAS_IMPORTACOES_CHINA) - set(df.columns)
    if faltando:
        raise ValueError(f"{caminho.name} sem as colunas {sorted(faltando)}")
    return padronizar_importacoes_china(df)


def gravar_importacoes_china(df: pd.DataFrame, caminho: Path | None = None) -> None:
    # `;` e utf-8-sig: o arquivo abre direto no Excel em português.
    saida = padronizar_importacoes_china(df)
    for coluna in COLUNAS_DATAS:
        saida[coluna] = saida[coluna].dt.strftime("%Y-%m-%d")
    saida.to_csv(caminho or CAMINHO_IMPORTACOES_CHINA, sep=";", encoding="utf-8-sig", index=False)


def contar_meses_com_valor(df: pd.DataFrame) -> int:
    return int(df["volume_toneladas"].notna().sum())
