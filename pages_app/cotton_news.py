"""Página "Cotton news": títulos, datas e links dos sites monitorados, filtrados por palavras-chave."""

import html
import re

import pandas as pd
import streamlit as st

from china_cotton_common.avisos_tela import AVISO_LEGAL, SEM_DADO
from cotton_news.arquivo_noticias import (CAMINHO_NOTICIAS, CAMINHO_SITES_NOTICIAS, ler_noticias,
                                               ler_sites_noticias)
from cotton_news.palavras_chave_noticias import (PALAVRAS_CHAVE_PADRAO_NOTICIAS, TRADUCOES_TERMOS_CHINESES,
                                                      filtrar_noticias_por_palavras_chave, ler_termos_digitados)

MAXIMO_NOTICIAS_NA_TELA = 200
# Caracteres que o markdown do Streamlit interpretaria num título vindo de fora (link, negrito, LaTeX com $).
ESPECIAIS_MARKDOWN = re.compile(r"([\\`*_{}\[\]()#+\-.!|~$<>])")


def _texto_markdown(texto: str) -> str:
    return ESPECIAIS_MARKDOWN.sub(r"\\\1", texto)


def _mtime(caminho) -> float:
    return caminho.stat().st_mtime if caminho.exists() else 0.0


@st.cache_data
def _noticias_e_sites(mtime_noticias: float, mtime_sites: float):
    # O mtime entra na chave do cache: arquivo novo do robô, leitura nova.
    return ler_noticias(), ler_sites_noticias()


def _linha_da_noticia(noticia: pd.Series) -> str:
    data = SEM_DADO if pd.isna(noticia["data_publicacao"]) else noticia["data_publicacao"].strftime("%Y-%m-%d")
    # O link já foi conferido (http/https) ao ler o feed; parênteses quebrariam o markdown do link.
    link = noticia["link"].replace("(", "%28").replace(")", "%29")
    termos = noticia.get("termos_encontrados", "")
    detalhe = f"{data} · {_texto_markdown(noticia['site'])}" + (f" · matched: {_texto_markdown(termos)}" if termos else "")
    return f"**[{_texto_markdown(noticia['titulo'])}]({link})**  \n{detalhe}"


def _termos_chineses_com_traducao(termos: list[str]) -> str:
    """Os termos chineses escolhidos no filtro, cada um com a tradução no mouse (atributo title do HTML). O
    st.multiselect não aceita dica por opção, por isso a linha fica logo abaixo dele. Só entra texto da nossa tabela,
    e escapado: nada vindo de fora vai para o HTML."""
    com_traducao = [t for t in termos if t in TRADUCOES_TERMOS_CHINESES]
    if not com_traducao:
        return ""
    itens = " · ".join(f'<span title="{html.escape(TRADUCOES_TERMOS_CHINESES[t], quote=True)}" '
                       f'style="text-decoration: underline dotted; cursor: help">{html.escape(t)}</span>'
                       for t in com_traducao)
    return f"<small>Chinese keywords (hover for English): {itens}</small>"


def render_cotton_news() -> None:
    st.title("Cotton news")
    st.caption("Headlines from the monitored sites, filtered by keywords (English and Chinese). "
               "Titles and links only: read the full story on the source site.")
    noticias, sites = _noticias_e_sites(_mtime(CAMINHO_NOTICIAS), _mtime(CAMINHO_SITES_NOTICIAS))
    if noticias is None or sites is None:
        st.info(f"News: {SEM_DADO}.")
        return

    coluna_termos, coluna_sites = st.columns([3, 2])
    with coluna_termos:
        padrao = [termo for termo, _ in PALAVRAS_CHAVE_PADRAO_NOTICIAS]
        termos = st.multiselect("Keywords", padrao, default=padrao)
        traducoes = _termos_chineses_com_traducao(termos)
        if traducoes:
            st.markdown(traducoes, unsafe_allow_html=True)
        termos += ler_termos_digitados(st.text_input("More keywords (comma-separated)", placeholder="e.g. Brazil, 巴西"))
    with coluna_sites:
        nomes_sites = sorted(noticias["site"].unique())
        escolhidos = st.multiselect("Sites", nomes_sites, default=nomes_sites)
        mostrar_todas = st.toggle("Show all news (ignore keywords)", value=False)

    dos_sites = noticias[noticias["site"].isin(escolhidos)]
    mostradas = dos_sites if mostrar_todas else filtrar_noticias_por_palavras_chave(dos_sites, termos)
    st.write(f"{len(mostradas)} of {len(dos_sites)} headlines"
             + (f" (showing the latest {MAXIMO_NOTICIAS_NA_TELA})" if len(mostradas) > MAXIMO_NOTICIAS_NA_TELA else ""))
    if mostradas.empty:
        st.info("No headline matches these keywords.")
    for _, noticia in mostradas.head(MAXIMO_NOTICIAS_NA_TELA).iterrows():
        st.markdown(_linha_da_noticia(noticia))

    fontes = "; ".join(f"{linha.nome_site} ({linha.url_feed}, terms: {linha.url_termos})"
                       for linha in sites.itertuples())
    st.caption(f"Source: RSS/Atom feeds of {fontes}. Publication dates in UTC, as given by each feed. "
               f"Last collected: {noticias['data_coleta'].max():%Y-%m-%d %H:%M} UTC. "
               f"Headlines belong to their publishers. {AVISO_LEGAL}")
