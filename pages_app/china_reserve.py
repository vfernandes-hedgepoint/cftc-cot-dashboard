"""Página "China reserve": programas de venda (e compra) da reserva estatal de algodão, pregão a pregão, do CNCE."""

import pandas as pd
import streamlit as st

from china_cotton_common.avisos_tela import AVISO_LEGAL, SEM_DADO
from china_cotton_common.cores_tema import cor_do_tema
from china_reserve.analise_reserva_algodao import (conferencia_acumulado, pregoes_numerados, resumo_programas,
                                                     ultimos_pregoes)
from china_reserve.arquivo_reserva_algodao import (CAMINHO_ANUNCIOS_RESERVA, CAMINHO_VENDAS_RESERVA,
                                                     ler_anuncios_reserva_arquivo, ler_vendas_reserva)
from china_reserve.graficos_reserva_algodao import grafico_precos_por_pregao
from china_reserve.secao_mercado_reserva import secao_mercado_reserva, secao_programas_anteriores

URL_LISTA_CNCE = "http://www.cnce.cn/news_more.php?newskey=gg"
TIPOS_ANUNCIO_EM_INGLES = {"venda": "Sale programme starts", "parada_venda": "Sale programme stops",
                           "compra": "Purchase programme starts", "parada_compra": "Purchase programme stops",
                           "regras": "Programme rules", "outro": "Other reserve announcement"}
TEXTO_MECANISMO = """
China keeps a **central state cotton reserve** (中央储备棉), managed by China National Cotton Reserves Corporation
(CNCRC), to smooth domestic prices and secure supply for its spinning industry. When domestic prices are high or
supply is tight, the government **sells** (轮出) reserve cotton; when prices are low or imports need absorbing, it
**buys** (收储 / 轮入).

Sales are run as daily **auctions** on the China National Cotton Exchange (CNCE): every official working day the
reserve lists lots (the *offered* quantity); mills bid, and the *sold* quantity and the *sale rate* (sold / offered)
show how strong demand is. A floor price is reset weekly from domestic and international cotton indices. The
*average price* is what buyers paid; the price *converted to grade 3128* puts lots of different quality on one
basis, so days can be compared.
"""


def _mtime(caminho) -> float:
    return caminho.stat().st_mtime if caminho.exists() else 0.0


@st.cache_data
def _vendas_e_anuncios(mtime_vendas: float, mtime_anuncios: float):
    # O mtime entra na chave do cache: arquivo novo do robô, leitura nova.
    return ler_vendas_reserva(), ler_anuncios_reserva_arquivo()


def _rodape(vendas: pd.DataFrame, extra: str = "") -> None:
    st.caption(f"Source: China National Cotton Exchange (全国棉花交易市场, cnce.cn), daily sale result articles "
               f"(【销售结果】); the link to every session's article is in the 'Sessions' table above. Latest article published "
               f"{vendas['data_publicacao'].max():%Y-%m-%d %H:%M} (Beijing time); collected "
               f"{vendas['data_coleta'].max():%Y-%m-%d}. {extra}{AVISO_LEGAL}")


def _secao_anuncios(anuncios: pd.DataFrame | None) -> None:
    st.subheader("Programme announcements")
    if anuncios is None or anuncios.empty:
        st.write(f"Announcements: {SEM_DADO}.")
        return
    tabela = anuncios.sort_values("data", ascending=False).assign(
        tipo=lambda df: df["tipo"].map(TIPOS_ANUNCIO_EM_INGLES))[["data", "tipo", "titulo", "link"]]
    st.dataframe(tabela, hide_index=True, width="stretch", column_config={
        "data": st.column_config.DateColumn("Date", format="YYYY-MM-DD"),
        "tipo": "Announcement", "titulo": "Title (Chinese)",
        "link": st.column_config.LinkColumn("Link", display_text="open")})
    st.caption(f"Source: CNCE announcements list ({URL_LISTA_CNCE}), titles only. Collected "
               f"{anuncios['data_coleta'].max():%Y-%m-%d}. {AVISO_LEGAL}")


def _secao_pregoes(vendas: pd.DataFrame) -> None:
    pregoes = pregoes_numerados(vendas)
    resumo = resumo_programas(vendas)
    st.subheader("Sale programmes")
    st.dataframe(resumo, hide_index=True, width="stretch", column_config={
        "programa": "Programme", "primeiro_pregao": st.column_config.DateColumn("First session"),
        "ultimo_pregao": st.column_config.DateColumn("Last session read"), "pregoes": "Sessions",
        "ofertado_t": st.column_config.NumberColumn("Offered (t)", format="%.1f"),
        "vendido_t": st.column_config.NumberColumn("Sold (t)", format="%.1f"),
        "taxa_venda_pct": st.column_config.NumberColumn("Sale rate (%)", format="%.2f"),
        "preco_medio_ponderado_yuan_t": st.column_config.NumberColumn("Avg price, weighted (yuan/t)", format="%.0f")})
    conferencia = conferencia_acumulado(vendas)
    if conferencia:
        situacao = "matches" if conferencia["confere"] else "does NOT match (a session may be missing)"
        st.caption(f"Check: CNCE reports {conferencia['informado_t']:,.4f} t sold from {conferencia['inicio']:%d %b} to "
                   f"{conferencia['ate']:%d %b %Y}; the sum of the {conferencia['pregoes']} sessions read is "
                   f"{conferencia['calculado_t']:,.4f} t: {situacao}.")
    st.write(f"**Announced programme volume / remaining per day:** {SEM_DADO}. The 2026 announcement did not state a "
             "total quantity (\"根据市场形势等安排\", arranged according to market conditions), so there is no "
             "target to measure progress against.")

    st.subheader("Sessions (latest first)")
    st.dataframe(ultimos_pregoes(pregoes, quantos=len(pregoes))[["data_pregao", "ofertado_t", "vendido_t", "taxa_venda_pct",
                                           "preco_medio_yuan_t", "preco_3128_yuan_t", "link"]],
                 hide_index=True, width="stretch", height=280, column_config={
                     "data_pregao": st.column_config.DateColumn("Session"),
                     "ofertado_t": st.column_config.NumberColumn("Offered (t)", format="%.1f"),
                     "vendido_t": st.column_config.NumberColumn("Sold (t)", format="%.1f"),
                     "taxa_venda_pct": st.column_config.NumberColumn("Sale rate (%)", format="%.2f"),
                     "preco_medio_yuan_t": st.column_config.NumberColumn("Avg price (yuan/t)", format="%.0f"),
                     "preco_3128_yuan_t": st.column_config.NumberColumn("Grade 3128 (yuan/t)", format="%.0f"),
                     "link": st.column_config.LinkColumn("Article", display_text="open")})

    # Decisão de 15/12/2026: saíram "Offered and sold per session" e "Cumulative sales by session number" (a oferta
    # era fixa e quase tudo vendia; diziam pouco). Entraram leilão × CZCE, estoque estimado e taxa de venda.
    secao_mercado_reserva(vendas)

    categoricas = cor_do_tema("chartCategoricalColors")
    st.subheader("Prices per session")
    st.altair_chart(grafico_precos_por_pregao(pregoes, categoricas), width="stretch")
    _rodape(vendas, "A price by origin is missing on days that origin was not sold. Quantity by origin (Xinjiang / "
                    "imported) is published only as an image: data not available. ")


def render_china_reserve() -> None:
    st.title("China state cotton reserve")
    st.markdown(TEXTO_MECANISMO)
    vendas, anuncios = _vendas_e_anuncios(_mtime(CAMINHO_VENDAS_RESERVA), _mtime(CAMINHO_ANUNCIOS_RESERVA))
    _secao_anuncios(anuncios)
    if vendas is None or vendas.empty:
        st.info(f"Daily sale results: {SEM_DADO}.")
    else:
        _secao_pregoes(vendas)
    secao_programas_anteriores()
    st.subheader("Purchases")
    st.write(f"Daily purchase results: {SEM_DADO}. The last purchase programme was in 2022 and no public result "
             "article from it was found; purchase announcements, if any, appear in the table above.")
