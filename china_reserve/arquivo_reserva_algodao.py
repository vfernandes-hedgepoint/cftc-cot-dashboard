"""Arquivos da reserva chinesa de algodão (CNCE): o contrato entre o script de atualização (que grava) e a tela
(que só lê).

- vendas_reserva_algodao_cnce_diario.csv: um pregão de venda por linha (números do artigo "【销售结果】").
- anuncios_reserva_algodao_cnce.csv: anúncios de início e de parada dos programas (venda e compra).
- varredura_cnce_ultimo_articleid.csv: até onde a varredura de IDs já leu.
"""

from pathlib import Path

import pandas as pd

PASTA_RESERVA = Path(__file__).resolve().parents[1] / "data" / "processed" / "china_reserve"
CAMINHO_VENDAS_RESERVA = PASTA_RESERVA / "vendas_reserva_algodao_cnce_diario.csv"
CAMINHO_ANUNCIOS_RESERVA = PASTA_RESERVA / "anuncios_reserva_algodao_cnce.csv"
# Cursor da varredura: o maior articleid já varrido. Sem ele, entre programas a rodada não saberia até onde já leu
# (o maior ID com pregão para de andar) e revarreria milhares de IDs a cada vez.
CAMINHO_VARREDURA_RESERVA = PASTA_RESERVA / "varredura_cnce_ultimo_articleid.csv"

# Toneladas métricas e yuan por tonelada, como no artigo. `acumulado_informado_t` é o que o CNCE escreve (vazio no
# primeiro dia do programa); o acumulado calculado sai da análise. Preço por origem vazio = origem não vendida no dia.
COLUNAS_VENDAS_RESERVA = [
    "programa", "data_pregao", "ofertado_t", "vendido_t", "taxa_venda_pct", "preco_medio_yuan_t",
    "preco_3128_yuan_t", "preco_xinjiang_yuan_t", "preco_importado_yuan_t", "preco_local_yuan_t",
    "inicio_acumulado", "acumulado_informado_t", "taxa_acumulada_informada_pct", "titulo", "articleid", "link",
    "data_publicacao", "fonte", "data_coleta",
]
COLUNAS_NUMERICAS_VENDAS = ["ofertado_t", "vendido_t", "taxa_venda_pct", "preco_medio_yuan_t", "preco_3128_yuan_t",
                            "preco_xinjiang_yuan_t", "preco_importado_yuan_t", "preco_local_yuan_t",
                            "acumulado_informado_t", "taxa_acumulada_informada_pct"]
COLUNAS_ANUNCIOS_RESERVA = ["data", "tipo", "titulo", "link", "fonte", "data_coleta"]
FORMATOS_DATAS = {"data_pregao": "%Y-%m-%d", "inicio_acumulado": "%Y-%m-%d", "data_publicacao": "%Y-%m-%d %H:%M",
                  "data_coleta": "%Y-%m-%d", "data": "%Y-%m-%d"}


def _datas_reserva(df: pd.DataFrame, colunas: list[str]) -> pd.DataFrame:
    # `.astype("datetime64[ns]")`: o pandas 3 lê em outra resolução que o 2; assim o gravar → ler devolve igual.
    for coluna in colunas:
        df[coluna] = pd.to_datetime(df[coluna].replace("", None)).astype("datetime64[ns]")
    return df


def padronizar_vendas_reserva(df: pd.DataFrame) -> pd.DataFrame:
    saida = df[COLUNAS_VENDAS_RESERVA].copy()
    for coluna in COLUNAS_NUMERICAS_VENDAS:
        saida[coluna] = pd.to_numeric(saida[coluna].replace("", None)).astype(float)
    saida["articleid"] = pd.to_numeric(saida["articleid"]).astype(int)
    for coluna in ["programa", "titulo", "link", "fonte"]:
        saida[coluna] = saida[coluna].fillna("").astype(str)
    saida = _datas_reserva(saida, ["data_pregao", "inicio_acumulado", "data_publicacao", "data_coleta"])
    return saida.sort_values("data_pregao").reset_index(drop=True)


def padronizar_anuncios_reserva(df: pd.DataFrame) -> pd.DataFrame:
    saida = df[COLUNAS_ANUNCIOS_RESERVA].copy()
    for coluna in ["tipo", "titulo", "link", "fonte"]:
        saida[coluna] = saida[coluna].fillna("").astype(str)
    saida = _datas_reserva(saida, ["data", "data_coleta"])
    return saida.sort_values(["data", "link"]).reset_index(drop=True)


def _ler_csv_reserva(caminho: Path, colunas: list[str], padronizar) -> pd.DataFrame | None:
    """O arquivo já tipado; None se ainda não existir (a tela mostra "data not available")."""
    if not caminho.exists():
        return None
    df = pd.read_csv(caminho, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    faltando = set(colunas) - set(df.columns)
    if faltando:
        raise ValueError(f"{caminho.name} sem as colunas {sorted(faltando)}")
    return padronizar(df)


def _gravar_csv_reserva(df: pd.DataFrame, caminho: Path) -> None:
    # `;` e utf-8-sig: o arquivo abre direto no Excel em português (e com os títulos em chinês).
    caminho.parent.mkdir(parents=True, exist_ok=True)
    saida = df.copy()
    for coluna, formato in FORMATOS_DATAS.items():
        if coluna in saida:
            saida[coluna] = saida[coluna].dt.strftime(formato).fillna("")
    saida.to_csv(caminho, sep=";", encoding="utf-8-sig", index=False)


def ler_vendas_reserva(caminho: Path | None = None) -> pd.DataFrame | None:
    return _ler_csv_reserva(caminho or CAMINHO_VENDAS_RESERVA, COLUNAS_VENDAS_RESERVA, padronizar_vendas_reserva)


def gravar_vendas_reserva(df: pd.DataFrame, caminho: Path | None = None) -> None:
    _gravar_csv_reserva(padronizar_vendas_reserva(df), caminho or CAMINHO_VENDAS_RESERVA)


def ler_anuncios_reserva_arquivo(caminho: Path | None = None) -> pd.DataFrame | None:
    return _ler_csv_reserva(caminho or CAMINHO_ANUNCIOS_RESERVA, COLUNAS_ANUNCIOS_RESERVA, padronizar_anuncios_reserva)


def gravar_anuncios_reserva(df: pd.DataFrame, caminho: Path | None = None) -> None:
    _gravar_csv_reserva(padronizar_anuncios_reserva(df), caminho or CAMINHO_ANUNCIOS_RESERVA)


def ler_ultimo_articleid_varrido(caminho: Path | None = None) -> int | None:
    caminho = caminho or CAMINHO_VARREDURA_RESERVA
    if not caminho.exists():
        return None
    df = pd.read_csv(caminho, sep=";", encoding="utf-8-sig", dtype=str)
    return int(df.loc[0, "ultimo_articleid_varrido"])


def gravar_ultimo_articleid_varrido(articleid: int, data_coleta, caminho: Path | None = None) -> None:
    caminho = caminho or CAMINHO_VARREDURA_RESERVA
    caminho.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([{"ultimo_articleid_varrido": int(articleid), "data_coleta": f"{data_coleta:%Y-%m-%d}"}]).to_csv(
        caminho, sep=";", encoding="utf-8-sig", index=False)
