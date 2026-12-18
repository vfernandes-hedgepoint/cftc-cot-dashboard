"""Seção do NDVI (gráfico 4) da página de Xinjiang. Lê só o CSV gerado por
xinjiang/atualizar_glam_ndvi_xinjiang.py. Usa o seletor de anos do topo da página (mesmos anos e cores)."""

from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from china_cotton_common.avisos_tela import AVISO_LEGAL, SEM_DADO
from xinjiang.analise_ndvi_xinjiang import dominio_y_ndvi, ndvi_safra_sazonal, referencia_ndvi_sazonal
from xinjiang.analise_temperatura_xinjiang import FIM_SAFRA, INICIO_SAFRA, anos_referencia_padrao
from xinjiang.arquivo_ndvi_xinjiang import CAMINHO_NDVI_XINJIANG, ler_ndvi_xinjiang
from xinjiang.graficos_ndvi_xinjiang import grafico_ndvi_anos
from xinjiang.textos_tela_xinjiang import outros_anos_em_texto

NOMES_SATELITE_TELA = {"VJ1": "NOAA-20 VIIRS NDVI, 8-day composites, 500 m"}
FONTE_NDVI_TELA = "NASA/GSFC/GIMMS, USDA/FAS/IPAD, [GLAM](https://glam1.gsfc.nasa.gov/)"
# Limitação pedida pelo Rocco no rodapé (01/12/2026): a máscara é de 2025 e a GLAM a aplica a todos os anos.
MASCARA_TELA = ("Crop mask: GDA Central Asia 2025 Cotton (GDA Corp for USDA FAS, harvest year 2025), applied to "
                "every year, {anos}. Fields that were not cotton in earlier years are still counted, and cotton "
                "fields outside the 2025 mask are not.")
TITULO_GRAFICO_NDVI = "Xinjiang, all cotton area in the mask"


@st.cache_data(show_spinner=False)
def _ler_ndvi_em_cache(_caminho: Path, modificado_em: float) -> pd.DataFrame | None:
    # `modificado_em` entra na chave do cache: arquivo regravado pelo script é relido.
    return ler_ndvi_xinjiang(_caminho)


def secao_ndvi(anos_com_cor: list[int], mostrados: list[int], categoricas: list[str], cor_fundo: str,
               cor_texto: str) -> None:
    st.subheader("NDVI over Xinjiang cotton fields, 8-day composites (Apr–Oct)")
    caminho = CAMINHO_NDVI_XINJIANG
    ndvi = _ler_ndvi_em_cache(caminho, caminho.stat().st_mtime) if caminho.exists() else None
    dominio_y = None if ndvi is None else dominio_y_ndvi(ndvi)
    if ndvi is None or dominio_y is None:
        st.info(f"Xinjiang NDVI: {SEM_DADO}.")
        return
    ano_mais_novo = mostrados[0]
    safra = ndvi_safra_sazonal(ndvi, ano_mais_novo)
    com_valor = sorted(set(safra.loc[safra["ndvi"].notna(), "ano"]), reverse=True)
    sem_valor = [a for a in mostrados if a not in com_valor]
    if len(sem_valor) == len(mostrados):
        st.info(f"Xinjiang NDVI, {', '.join(map(str, mostrados))}: {SEM_DADO}.")
        return
    # Uma média só, a dos 5 anos antes do ano mais novo mostrado, como no GDD (decisão de 25/11/2026).
    anos_ref = anos_referencia_padrao(ano_mais_novo)
    referencia = referencia_ndvi_sazonal(ndvi, anos_ref, ano_mais_novo)
    dominio_x = (pd.Timestamp(date(ano_mais_novo, *INICIO_SAFRA)), pd.Timestamp(date(ano_mais_novo, *FIM_SAFRA)))
    st.altair_chart(grafico_ndvi_anos(safra, referencia, anos_com_cor, mostrados, categoricas, cor_fundo, cor_texto,
                                      dominio_y, dominio_x, TITULO_GRAFICO_NDVI), width="stretch")

    periodo = f"{anos_ref[0]}–{anos_ref[-1]}"
    tem_media = referencia is not None and referencia["ndvi_media"].notna().any()
    media = (f"Dashed line: average of {periodo}, the 5 seasons before {ano_mais_novo}." if tem_media
             else f"Average of {periodo} (the 5 seasons before {ano_mais_novo}): {SEM_DADO}.")
    faltando = f" {', '.join(map(str, sem_valor))}: {SEM_DADO}." if sem_valor else ""
    dica = "Hover for each composite's values" + (" and the difference from the average." if tem_media else ".")
    st.caption(f"Each point is an 8-day composite, plotted at its start date. Color = year. {media}{faltando}"
               f"{outros_anos_em_texto(com_valor, mostrados)} {dica}")
    st.caption(rodape_ndvi(ndvi))


def rodape_ndvi(ndvi: pd.DataFrame) -> str:
    ultima = ndvi[ndvi["ndvi"].notna()].sort_values("data_inicio").iloc[-1]
    provisoria = " (near-real-time, provisional: may be revised)" if ultima["origem_glam"] == "NRT" else ""
    satelites = "; ".join(NOMES_SATELITE_TELA.get(s, s) for s in sorted(ndvi["satelite"].unique()))
    bancos = ", ".join(sorted(ndvi["versao_banco"].unique()))
    ids = ", ".join(map(str, sorted(ndvi["id_glam"].unique())))
    anos = f"{ndvi['ano'].min()}–{ndvi['ano'].max()}"
    coleta = f"{ndvi['data_coleta'].max():%Y-%m-%d}" if ndvi["data_coleta"].notna().any() else SEM_DADO
    return "  \n".join([
        f"Source: {FONTE_NDVI_TELA}; {satelites}; database {bancos}. Data provided \"as is\".",
        f"Value: mean NDVI of the crop-mask pixels in Xinjiang (Admin Level 1, GLAM ID {ids}), one value for the "
        "whole region (not split into South and North).",
        MASCARA_TELA.format(anos=anos),
        "The GLAM site's own chart uses a 2018–2025 average; this chart uses the 5 seasons before the newest year "
        "shown.",
        f"Latest composite: {ultima['data_inicio']:%Y-%m-%d} to {ultima['data_fim']:%Y-%m-%d}{provisoria}. "
        f"Collected: {coleta}. The source gives no publication date per composite.",
        AVISO_LEGAL,
    ])
