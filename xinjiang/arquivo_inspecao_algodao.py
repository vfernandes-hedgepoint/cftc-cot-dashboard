"""Arquivo do volume de algodão inspecionado (公证检验量, 公检) na China, total nacional, lido da manchete do
cottonchina: o contrato entre o script de atualização (que grava, pelo robô .github/workflows/capture-china-inspection.yml)
e a tela (xinjiang/secao_inspecao_algodao.py; ver xinjiang/PRODUCAO.md). Uma linha por data de corte; a série cresce a
cada manchete capturada, sem histórico anterior.

O número é o volume inspecionado acumulado na safra, NÃO a produção: serve de termômetro da produção (decisão do
Rocco, 08/12/2026). O rótulo abaixo vai no arquivo e na tela.

Só números, datas e links: o título da notícia (texto do site) não é gravado (pedido do Rocco, 08/12/2026). A coluna
`fonte` é um nome fixo nosso, não texto do site.
"""

from pathlib import Path

import pandas as pd

# O robô grava só nesta pasta (exceção ao "nunca no main" registrada no CLAUDE.md).
CAMINHO_INSPECAO_ALGODAO = (Path(__file__).resolve().parents[1] / "data" / "processed" / "china_production"
                            / "inspecao_algodao_china_cottonchina.csv")
ROTULO_INSPECAO_ALGODAO = "China cotton inspection volume (cumulative, season to date)"
COLUNAS_INSPECAO_ALGODAO = [
    "ano_algodao", "data_corte", "mil_toneladas_china", "indicador", "link_noticia", "data_publicacao",
    "vista_em_utc", "fonte", "url_fonte", "data_coleta",
]
# `vista_em_utc` ("AAAA-MM-DD HH:MM", UTC): a rodada do robô que viu a manchete pela primeira vez. Junto com a
# `data_publicacao` (hora de Pequim, do site), serve para estreitar com dado a janela do robô (pedido do Rocco).
COLUNAS_TEXTO = ["indicador", "link_noticia", "data_publicacao", "vista_em_utc", "fonte", "url_fonte"]


def padronizar_inspecao_algodao(df: pd.DataFrame) -> pd.DataFrame:
    """Mesmos tipos na gravação e na leitura. `data_publicacao` fica texto ("AAAA-MM-DD HH:MM" ou vazio)."""
    saida = df[COLUNAS_INSPECAO_ALGODAO].copy()
    saida["ano_algodao"] = pd.to_numeric(saida["ano_algodao"]).astype(int)
    saida["mil_toneladas_china"] = pd.to_numeric(saida["mil_toneladas_china"]).astype(float)
    for coluna in ["data_corte", "data_coleta"]:
        # Resolução fixa: no pandas 3, data vinda de texto e de `date` saíam com resoluções diferentes (us × s).
        saida[coluna] = pd.to_datetime(saida[coluna]).astype("datetime64[ns]")
    for coluna in COLUNAS_TEXTO:
        saida[coluna] = saida[coluna].fillna("").astype(str)
    return saida.sort_values(["ano_algodao", "data_corte"]).reset_index(drop=True)


def ler_inspecao_algodao(caminho: Path | None = None) -> pd.DataFrame | None:
    """O arquivo já tipado; None se ainda não existir (a tela mostraria "data not available")."""
    caminho = caminho or CAMINHO_INSPECAO_ALGODAO
    if not caminho.exists():
        return None
    df = pd.read_csv(caminho, sep=";", encoding="utf-8-sig", keep_default_na=False, na_values=[""],
                     dtype={"data_publicacao": str, "vista_em_utc": str})
    faltando = set(COLUNAS_INSPECAO_ALGODAO) - set(df.columns)
    if faltando:
        raise ValueError(f"{caminho.name} sem as colunas {sorted(faltando)}")
    return padronizar_inspecao_algodao(df)


def gravar_inspecao_algodao(df: pd.DataFrame, caminho: Path | None = None) -> None:
    # `;` e utf-8-sig: o arquivo abre direto no Excel em português. "\n" fixo: no Windows o pandas gravaria "\r\n" e o
    # mesmo dado daria um arquivo diferente do gravado pelo robô (Linux), um commit sem mudança de dado.
    caminho = caminho or CAMINHO_INSPECAO_ALGODAO
    caminho.parent.mkdir(parents=True, exist_ok=True)
    saida = padronizar_inspecao_algodao(df)
    for coluna in ["data_corte", "data_coleta"]:
        saida[coluna] = saida[coluna].dt.strftime("%Y-%m-%d")
    saida.to_csv(caminho, sep=";", encoding="utf-8-sig", index=False, lineterminator="\n")
