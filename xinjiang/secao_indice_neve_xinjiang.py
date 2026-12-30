"""Bloco do índice da neve por região (visão principal da seção da neve, pedido do Rocco em 15/12/2026): o número
de cada região no último dia do inverno mais novo e o gráfico do índice, Sul e Norte lado a lado. Os gráficos rio a
rio, em cm, seguem abaixo como detalhe (`secao_neve_xinjiang`)."""

import pandas as pd
import streamlit as st

from china_cotton_common.avisos_tela import SEM_DADO
from xinjiang.analise_indice_neve_xinjiang import (PISO_FRACAO_DO_PICO, dominio_y_indice,
                                                           indice_neve_por_regiao, indice_neve_por_rio,
                                                           ultimo_dia_do_inverno)
from xinjiang.analise_neve_xinjiang import dominio_x_inverno
from xinjiang.graficos_indice_neve_xinjiang import grafico_indice_neve_anos
from xinjiang.textos_tela_xinjiang import REGIOES_NA_TELA

SEM_COMPARACAO_TELA = "too little snow in the 5-year average to compare; see each river below"


def bloco_indice_neve(sazonal: pd.DataFrame, referencia: pd.DataFrame | None, anos_ref: list[int],
                      anos_com_cor: list[int], mostrados: list[int], em_andamento: int | None, mais_novo: int,
                      categoricas: list[str], cor_fundo: str, cor_texto: str) -> None:
    periodo = f"{anos_ref[0]}–{anos_ref[-1]}"
    if referencia is None:
        st.info(f"Snow index (% of the winters before the {periodo} seasons): {SEM_DADO}.")
        return
    por_rio = indice_neve_por_rio(sazonal, referencia)
    por_regiao = indice_neve_por_regiao(por_rio)
    dominio_y = dominio_y_indice(por_regiao)
    rotulo_media = f"avg {periodo}"
    for coluna, regiao in zip(st.columns(len(REGIOES_NA_TELA)), REGIOES_NA_TELA):
        da_regiao = por_regiao[por_regiao["regiao"] == regiao]
        valor, quando = _numero_da_regiao(por_regiao, por_rio, regiao, mais_novo)
        # Só label e valor no st.metric (sem delta): o Streamlit do site de destino ainda não foi confirmado.
        coluna.metric(f"{regiao}, winter feeding the {mais_novo} season", valor)
        if quando:
            coluna.caption(quando)
        com_linha = mostrados + ([em_andamento] if em_andamento else [])
        if dominio_y is None or da_regiao[da_regiao["ano"].isin(com_linha)]["pct_do_normal"].notna().sum() == 0:
            coluna.info(f"{regiao}, {', '.join(map(str, com_linha))}: {SEM_DADO}.")
            continue
        quantos = por_rio.loc[por_rio["regiao"] == regiao, "rio"].nunique()
        # width="stretch" explícito: sem ele, o gráfico em camadas dentro de st.columns ficava com ~300 px.
        coluna.altair_chart(grafico_indice_neve_anos(
            da_regiao, anos_com_cor, mostrados, em_andamento, categoricas, cor_fundo, cor_texto, dominio_y,
            dominio_x_inverno(), f"{regiao}, average of {quantos} rivers", rotulo_media), width="stretch")
    st.caption(
        f"Snow index: each river's snow depth as % of its own average for that day over the winters before the "
        f"{periodo} seasons (the 5 before {mais_novo}), then the simple average of the region's rivers, so a shallow "
        f"river (Manas, ~10 cm) weighs as much as a deep one (Sary-Jaz, over 1 m). A river's % is shown only on "
        f"days when its average is at least {PISO_FRACAO_DO_PICO:.0%} of the peak of its own average winter; the "
        "region's % only when every one of its rivers has one (early October and June are usually blank: there "
        "is too little snow in the average to compare). No cap. Dashed line: 100% = the average. Hover for each "
        f"season's %. Rivers: {_rios_em_texto(por_rio)}.")


def _numero_da_regiao(por_regiao: pd.DataFrame, por_rio: pd.DataFrame, regiao: str, ano: int) -> tuple[str, str]:
    ultimo = ultimo_dia_do_inverno(por_regiao, por_rio, regiao, ano)
    if ultimo is None:
        return SEM_DADO, ""
    dia, pct = ultimo
    if pd.isna(pct):
        return "n/a", f"{dia:%b %d, %Y}: {SEM_COMPARACAO_TELA}."
    return f"{pct:.0f}% of normal snow", f"On {dia:%b %d, %Y}, the latest day with every river in the file."


def _rios_em_texto(por_rio: pd.DataFrame) -> str:
    # A lista no rodapé, não no título: no título do Sul (5 rios) o nome cortava no meio (screenshot de 15/12/2026).
    return "; ".join(f"{regiao}: {', '.join(sorted(set(por_rio.loc[por_rio['regiao'] == regiao, 'rio'])))}"
                     for regiao in REGIOES_NA_TELA)
