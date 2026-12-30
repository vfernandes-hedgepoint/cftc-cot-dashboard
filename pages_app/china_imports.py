"""Página do módulo China: importações de algodão. Lê só o CSV gerado por china_imports/atualizar_china.py."""

import pandas as pd
import streamlit as st

from china_imports.analise_importacoes_china import (ANO_CIVIL, ANO_COMERCIAL, acumulado_por_ano,
                                                     anos_mais_recentes, ordem_dos_meses)
from china_imports.arquivo_importacoes_china import CAMINHO_IMPORTACOES_CHINA, ler_importacoes_china
from china_imports.graficos_importacoes_china import grafico_acumulado_no_ano, grafico_importacoes_mensais
from china_cotton_common.avisos_tela import AVISO_LEGAL, SEM_DADO
from china_cotton_common.cores_tema import cor_do_tema

FONTE_GACC_TELA = ("GACC (General Administration of Customs of China), Monthly Bulletin, table (14) "
                   "Major Import Commodities in Quantity and Value, line Cotton")
FONTE_COMTRADE_TELA = "UN Comtrade, China imports, HS 5201, all partners"
NOTA_DEZ_MIL_T = "GACC reports quantity in whole units of 10,000 t (rounded by GACC)."
AVISO_SOMA_ANO_COMERCIAL = ("Marketing-year totals are sums of monthly figures that GACC rounds to 10,000 t, "
                            "so they may differ from GACC's official cumulative figures.")
MESES_ABERTOS_NO_MENSAL = 36
ANOS_MARCADOS_NO_ACUMULADO = 5
# Cada ano precisa de uma cor própria e fixa: no máximo tantos anos quanto cores na paleta (8).
ANOS_NO_SELETOR_DO_ACUMULADO = 8
INDICE_AZUL_CLARO_NA_RAMPA = 3  # ver RAMPA_AZUL em china_cotton_common/cores_tema.py
TIPOS_DE_ANO = {ANO_COMERCIAL: "Marketing year (Aug–Jul)", ANO_CIVIL: "Calendar year (Jan–Dec)"}


@st.cache_data(show_spinner=False)
def _ler_importacoes_em_cache(_caminho, modificado_em: float) -> pd.DataFrame | None:
    # `modificado_em` entra na chave do cache: arquivo regravado pelo script é relido.
    return ler_importacoes_china(_caminho)


def _data_ou_sem_dado(serie_datas: pd.Series) -> str:
    return f"{serie_datas.max():%Y-%m-%d}" if serie_datas.notna().any() else SEM_DADO


def _meses_em_texto(df: pd.DataFrame, filtro: pd.Series) -> str:
    return ", ".join(df.loc[filtro, "mes"].dt.strftime("%b %Y"))


def _rodape(df: pd.DataFrame, linhas_de_fonte: list[str]) -> str:
    """Fontes, datas, nota das 10 mil t e aviso: sempre abaixo do gráfico."""
    datas = (f"Latest publication: {_data_ou_sem_dado(df['data_publicacao'])}. "
             f"Collected: {_data_ou_sem_dado(df['data_coleta'])}.")
    return "  \n".join([*linhas_de_fonte, datas, NOTA_DEZ_MIL_T, AVISO_LEGAL])


def _linhas_de_fonte_mensal(df: pd.DataFrame) -> list[str]:
    linhas = [f"Source: {FONTE_GACC_TELA}."]
    do_comtrade = _meses_em_texto(df, df["fonte"] == "UN Comtrade")
    if do_comtrade:
        linhas.append(f"{FONTE_COMTRADE_TELA}, for months GACC did not publish: {do_comtrade}.")
    sem_dado = _meses_em_texto(df, df["volume_toneladas"].isna())
    if sem_dado:
        linhas.append(f"No data from any source ({SEM_DADO}): {sem_dado}.")
    return linhas


def _linhas_de_fonte_acumulado(df: pd.DataFrame, tipo_ano: str) -> list[str]:
    if tipo_ano == ANO_COMERCIAL:
        return [f"Sum of monthly figures. {linha}" if i == 0 else linha
                for i, linha in enumerate(_linhas_de_fonte_mensal(df))]
    linhas = [f"Source: {FONTE_GACC_TELA}, official calendar-year cumulative."]
    sem_oficial = df["acumulado_ano_toneladas"].isna()
    calculados = _meses_em_texto(df, sem_oficial & df["volume_toneladas"].notna())
    if calculados:
        linhas.append(f"Hollow points ({calculados}): GACC did not publish a cumulative; shown as GACC's last "
                      f"official cumulative plus the missing month(s) from UN Comtrade (China imports, HS 5201).")
    sem_dado = _meses_em_texto(df, sem_oficial & df["volume_toneladas"].isna())
    if sem_dado:
        linhas.append(f"No data from any source ({SEM_DADO}): {sem_dado}.")
    return linhas


def _secao_mensal(df: pd.DataFrame, cor_gacc: str, cor_comtrade: str) -> None:
    st.subheader("Monthly imports")
    meses = list(df["mes"])
    inicio, fim = st.select_slider(
        "Period", options=meses, value=(meses[-min(MESES_ABERTOS_NO_MENSAL, len(meses))], meses[-1]),
        format_func=lambda mes: f"{mes:%b %Y}", key="china_periodo_mensal")
    no_periodo = df[df["mes"].between(inicio, fim)]
    st.altair_chart(grafico_importacoes_mensais(no_periodo, cor_gacc, cor_comtrade))
    st.caption("Drag to pan and scroll to zoom the time axis; double-click to reset.")
    st.caption(_rodape(df, _linhas_de_fonte_mensal(df)))


def _secao_acumulado(df: pd.DataFrame, cores: list[str], cor_fundo: str) -> None:
    st.subheader("Cumulative imports")
    tipo_ano = st.radio("Year", options=list(TIPOS_DE_ANO), format_func=TIPOS_DE_ANO.get, horizontal=True,
                        key="china_tipo_ano")
    st.markdown(f"**Showing: {TIPOS_DE_ANO[tipo_ano]}**")
    if tipo_ano == ANO_COMERCIAL:
        st.info(AVISO_SOMA_ANO_COMERCIAL)
    acumulado = acumulado_por_ano(df, tipo_ano)
    anos = anos_mais_recentes(acumulado, ANOS_NO_SELETOR_DO_ACUMULADO)
    # A chave muda com o tipo de ano: os rótulos ("2025" x "2025/26") não se misturam.
    coluna_anos, coluna_todos = st.columns([5, 1], vertical_alignment="bottom")
    escolhidos = coluna_anos.multiselect("Years", options=anos, default=anos[:ANOS_MARCADOS_NO_ACUMULADO],
                                         key=f"china_anos_{tipo_ano}")
    todos_os_anos = coluna_todos.toggle("All years", key="china_todos_os_anos",
                                        help="Show the other years as thin gray lines in the background.")
    if not escolhidos:
        st.info("Select at least one year.")
        return
    st.altair_chart(grafico_acumulado_no_ano(acumulado, anos, escolhidos, ordem_dos_meses(tipo_ano), cores,
                                             cor_fundo if todos_os_anos else None))
    notas = [f"Thicker line: {anos[0]}, the current year."]
    if todos_os_anos:
        notas.append("Thin gray lines: the other years.")
    st.caption(" ".join(notas))
    st.caption(_rodape(df, _linhas_de_fonte_acumulado(df, tipo_ano)))


def render_china_imports() -> None:
    st.title("China cotton imports")
    caminho = CAMINHO_IMPORTACOES_CHINA
    df = _ler_importacoes_em_cache(caminho, caminho.stat().st_mtime) if caminho.exists() else None
    if df is None or df["volume_toneladas"].notna().sum() == 0:
        st.info(f"China cotton imports: {SEM_DADO}.")
        return
    categoricas = cor_do_tema("chartCategoricalColors")
    rampa_azul = cor_do_tema("chartSequentialColors")
    cinza = cor_do_tema("grayColor")

    _secao_mensal(df, categoricas[0], rampa_azul[INDICE_AZUL_CLARO_NA_RAMPA])
    _secao_acumulado(df, categoricas, cinza)
