"""Seção da neve nas cabeceiras dos rios (Step 3) da página de Xinjiang. Lê só o CSV gerado por
xinjiang/atualizar_open_meteo_neve_xinjiang.py. Usa o seletor de anos do topo da página: a safra N mostra o
inverno que a alimenta (out/N-1 a jun/N), na mesma cor."""

from pathlib import Path

import pandas as pd
import streamlit as st

from china_cotton_common.avisos_tela import AVISO_LEGAL, SEM_DADO
from xinjiang.analise_neve_xinjiang import (dominio_x_inverno, dominio_y_neve, inverno_em_andamento,
                                                    neve_inverno_sazonal, referencia_neve_sazonal)
from xinjiang.analise_temperatura_xinjiang import anos_referencia_padrao
from xinjiang.arquivo_neve_xinjiang import CAMINHO_NEVE_XINJIANG, ler_neve_xinjiang
from xinjiang.graficos_neve_xinjiang import grafico_neve_anos
from xinjiang.secao_indice_neve_xinjiang import bloco_indice_neve
from xinjiang.textos_tela_xinjiang import ATRIBUICAO_OPEN_METEO, REGIOES_NA_TELA, outros_anos_em_texto

# Rio que abre em cada região: o Aksu traz ~75% da água do Tarim (Bolch et al. 2022); o Manas irriga Shihezi.
RIO_PADRAO_POR_REGIAO = {"South (Tarim)": "Aksu (Sary-Jaz)", "North (Junggar)": "Manas"}
FONTE_NEVE_TELA = ("ERA5-Land reanalysis (Copernicus Climate Change Service / ECMWF), hourly snow depth averaged "
                   "over the local day (UTC+6), via Open-Meteo")
# Aviso da própria documentação do Open-Meteo (open-meteo.com/en/docs/historical-weather-api).
AVISO_NEVE_TELA = ("Open-Meteo's documentation warns that ERA5-Land snow depth tends to be overestimated. Snow depth "
                   "is not water: it says whether there is snow to melt, not how much water it holds.")
# Ressalva pedida no BACKLOG. Só números de artigos revisados lidos; Kaidu sem número: "data not available".
GELEIRAS_TELA = (
    "Glaciers: much of the river water comes from glacier melt, which depends on summer heat, not on winter snow. "
    "Glacier melt is ~30–37% of the Aksu's flow (Bolch et al. 2022, doi:10.1080/13504509.2021.1943723), ~52% of the "
    "Yarkant's (Yin et al. 2017, doi:10.3390/w9030159, 1961–2011) and ~41.5% of the Tarim basin's (Gao et al. "
    "2010, doi:10.1007/s11430-010-0073-4). For the Manas: rain 42%, snow 37%, glacier 21% (Yang & Bai 2024, "
    "doi:10.1016/j.accre.2024.01.005). Snow's share for the other rivers, and any share for the Kaidu: "
    f"{SEM_DADO}.")


# Ligações rio → prefeitura sem fonte lida (só pela geografia): decisão provisória 7 do AGUA.md. A tela avisa.
RIOS_LIGACAO_SEM_FONTE = {"Kaxgar (Kyzyl-Suu)", "Yarkant (Taxkorgan)"}


@st.cache_data(show_spinner=False)
def _ler_neve_em_cache(_caminho: Path, modificado_em: float) -> tuple[pd.DataFrame, pd.Timestamp] | None:
    # `modificado_em` entra na chave do cache: arquivo regravado pelo script é relido e recalculado. O último dia
    # vem do arquivo inteiro: o recorte do inverno não tem jul-set, e o rodapé mostraria 30/jun nesses meses.
    neve = ler_neve_xinjiang(_caminho)
    if neve is None or neve["neve_cm"].notna().sum() == 0:
        return None
    return neve_inverno_sazonal(neve), neve.loc[neve["neve_cm"].notna(), "data"].max()


def secao_neve(anos_com_cor: list[int], mostrados: list[int], categoricas: list[str], cor_fundo: str,
               cor_texto: str) -> None:
    st.subheader("Mountain snow at the rivers' headwaters, winter before each season (Oct–Jun)")
    caminho = CAMINHO_NEVE_XINJIANG
    lido = _ler_neve_em_cache(caminho, caminho.stat().st_mtime) if caminho.exists() else None
    if lido is None:
        st.info(f"Xinjiang mountain snow: {SEM_DADO}.")
        return
    sazonal, ultimo_dia = lido
    em_andamento = inverno_em_andamento(sazonal, anos_com_cor, mostrados)
    mais_novo = em_andamento or mostrados[0]
    # Uma média só, a dos 5 invernos antes do mais novo desenhado (como no GDD e no NDVI).
    anos_ref = anos_referencia_padrao(mais_novo)
    referencia = referencia_neve_sazonal(sazonal, anos_ref)
    # Visão principal: o índice por região (pedido do Rocco, 15/12/2026). Os rios em cm vêm abaixo, como detalhe.
    bloco_indice_neve(sazonal, referencia, anos_ref, anos_com_cor, mostrados, em_andamento, mais_novo, categoricas,
                      cor_fundo, cor_texto)
    st.markdown("**By river (detail): snow depth in cm**")
    escolhidos = []
    for coluna, regiao in zip(st.columns(len(REGIOES_NA_TELA)), REGIOES_NA_TELA):
        da_regiao = sazonal[sazonal["regiao"] == regiao]
        rios = list(dict.fromkeys(da_regiao["rio"]))
        if not rios:
            coluna.info(f"{regiao}: {SEM_DADO}.")
            continue
        padrao = RIO_PADRAO_POR_REGIAO.get(regiao)
        rio = coluna.selectbox(f"River, {regiao}", options=rios, index=rios.index(padrao) if padrao in rios else 0,
                               key=f"xinjiang_rio_neve_{regiao}")
        do_rio = da_regiao[da_regiao["rio"] == rio]
        escolhidos.append(do_rio)
        dominio_y = dominio_y_neve(do_rio)
        com_linha = mostrados + ([em_andamento] if em_andamento else [])
        if dominio_y is None or do_rio[do_rio["ano"].isin(com_linha)]["neve_cm"].notna().sum() == 0:
            coluna.info(f"{rio}, {', '.join(map(str, com_linha))}: {SEM_DADO}.")
            continue
        ref_rio = None if referencia is None else referencia[referencia["rio"] == rio]
        titulo = f"{rio} → {do_rio['prefeituras'].iloc[0]}"
        # width="stretch" explícito: sem ele, o gráfico em camadas dentro de st.columns ficava com ~300 px.
        coluna.altair_chart(grafico_neve_anos(do_rio, ref_rio, anos_com_cor, mostrados, em_andamento, categoricas,
                                              cor_fundo, cor_texto, dominio_y, dominio_x_inverno(), titulo),
                            width="stretch")

    periodo = f"{anos_ref[0]}–{anos_ref[-1]}"
    media = (f"Dashed line: average of the winters before the {periodo} seasons (the 5 before {mais_novo})."
             if referencia is not None else f"Average of the winters before the {periodo} seasons: {SEM_DADO}.")
    andamento = (f" Thick line in the text color: the winter feeding the {em_andamento} season, still in progress."
                 if em_andamento else "")
    outros = outros_anos_em_texto(sorted(set(sazonal["ano"]), reverse=True),
                                  mostrados + ([em_andamento] if em_andamento else []))
    st.caption(f"Each season's color is the winter before it (Oct of the year before to Jun). {media}{andamento}"
               f"{outros} Each river has its own scale. Hover for the daily values and the difference from the "
               "average.")
    if escolhidos:
        st.caption(rodape_neve(sazonal, pd.concat(escolhidos), ultimo_dia))


def rodape_neve(sazonal: pd.DataFrame, escolhidos: pd.DataFrame, ultimo_dia: pd.Timestamp) -> str:
    ultimo = f"{ultimo_dia:%Y-%m-%d}"
    coleta = f"{sazonal['data_coleta'].max():%Y-%m-%d}" if sazonal["data_coleta"].notna().any() else SEM_DADO
    celulas = "; ".join(
        f"{linha.rio}: {linha.local}, cell {linha.latitude:.1f}°N {linha.longitude:.1f}°E, mean altitude "
        f"{linha.altitude_celula_m:,.0f} m"
        for linha in escolhidos.drop_duplicates("rio").itertuples())
    return "  \n".join([
        f"Source: {FONTE_NEVE_TELA}. {ATRIBUICAO_OPEN_METEO}. One ERA5-Land grid cell (0.1°) per river, in its upper "
        f"course, not the whole basin ({celulas}).",
        AVISO_NEVE_TELA,
        *_aviso_ligacao_sem_fonte(escolhidos),
        GELEIRAS_TELA,
        "Feb 29 is not drawn: the axis uses a 365-day calendar so every winter falls on the same dates.",
        f"Latest day available: {ultimo}. Collected: {coleta}. The source gives no publication date per day.",
        AVISO_LEGAL,
    ])


def _aviso_ligacao_sem_fonte(escolhidos: pd.DataFrame) -> list[str]:
    sem_fonte = sorted(set(escolhidos["rio"]) & RIOS_LIGACAO_SEM_FONTE)
    if not sem_fonte:
        return []
    return [f"Which prefecture {' and '.join(sem_fonte)} irrigate{'s' if len(sem_fonte) == 1 else ''} is our reading "
            "of the map, not taken from a source."]
