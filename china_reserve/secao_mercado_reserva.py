"""Seções da aba "China reserve" decididas em 15/12/2026: leilão contra o mercado (CZCE), estoque estimado, taxa de
venda e os programas anteriores segundo o USDA. No lugar de "Offered and sold per session" e "Cumulative sales by
session number"."""

import pandas as pd
import streamlit as st

from china_cotton_common.avisos_tela import AVISO_LEGAL, SEM_DADO
from china_cotton_common.cores_tema import cor_do_tema
from china_reserve.analise_mercado_reserva import (ESTOQUE_CONFERENCIA_USDA_MILHOES_FARDOS,
                                                     ESTOQUE_INICIAL_USDA_MILHOES_FARDOS, KG_POR_FARDO_480LB,
                                                     contrato_principal_czce, estoque_estimado_reserva,
                                                     leilao_contra_mercado, programa_mais_recente, taxas_de_venda)
from china_reserve.arquivo_mercado_reserva import (CAMINHO_CAMBIO_FED_H10, CAMINHO_FUTUROS_CZCE,
                                                     CAMINHO_PROGRAMAS_USDA, ler_cambio_fed, ler_futuros_czce,
                                                     ler_programas_usda)
from china_reserve.graficos_mercado_reserva import (grafico_estoque_estimado, grafico_leilao_contra_mercado,
                                                      grafico_taxa_de_venda)

# Altura de uma linha do st.dataframe (px): a tabela mostra todos os programas sem rolar.
ALTURA_LINHA_TABELA = 35
UNIDADES_NA_TELA = {"Yuan per tonne (incl. VAT)": "yuan", "US cents per pound (excl. VAT)": "c_lb"}
FONTE_CNCE = "China National Cotton Exchange (cnce.cn), daily sale result articles"
NOTA_FISICO_CONTRA_PAPEL = (
    "The auction sells physical cotton in the reserve's warehouses (priced on a grade 3128B basis); the futures price "
    "is a paper contract. The gap between them alone does not show whether the reserve sold dear or cheap.")
NOTA_CONTRA_ICE = (
    "US cents per pound: price ÷ 1.09 (removes China's 9% VAT, included in both prices) ÷ yuan per US dollar on the "
    "session day (Fed H.10) ÷ 2,204.62 lb per tonne. Still not one-to-one with ICE cotton: delivery at the reserve "
    "warehouse (the buyer also pays 45 + 40 yuan/t out-loading and re-stacking fees), grade 3128B against ICE's "
    "Strict Low Middling 1-1/16\", China's import duty (1% within quota; a sliding duty or 40% outside it), and "
    "physical against futures.")


def _mtime(caminho) -> float:
    return caminho.stat().st_mtime if caminho.exists() else 0.0


@st.cache_data(show_spinner=False)
def _arquivos_mercado(mtime_futuros: float, mtime_cambio: float, mtime_programas: float):
    # Os mtimes entram na chave do cache: arquivo regravado pelo script, leitura nova.
    return ler_futuros_czce(), ler_cambio_fed(), ler_programas_usda()


def _dias(datas: pd.Series) -> str:
    return ", ".join(f"{d:%d %b %Y}" for d in sorted(datas))


def _frase(partes: list[str]) -> str:
    # Só a primeira letra em maiúscula: str.capitalize() baixava o resto (CZCE, Fed, Sep viravam czce, fed, sep).
    texto = "; ".join(partes)
    return f"{texto[:1].upper()}{texto[1:]}." if texto else ""


def _secao_preco(programa: pd.DataFrame, futuros, cambio, cores, cinza, texto) -> None:
    st.subheader("Auction price against the Chinese futures market")
    if futuros is None or futuros.empty:
        st.info(f"CZCE cotton futures: {SEM_DADO}.")
        return
    escolha = st.radio("Units", list(UNIDADES_NA_TELA), horizontal=True, key="reserva_unidade_preco")
    precos = leilao_contra_mercado(programa, contrato_principal_czce(futuros), cambio)
    st.altair_chart(grafico_leilao_contra_mercado(precos, UNIDADES_NA_TELA[escolha], cores, cinza, texto),
                    width="stretch")
    sem_bolsa = precos.loc[precos["ajuste_yuan_t"].isna(), "data_pregao"]
    sem_cambio = precos.loc[precos["cny_por_usd"].isna(), "data_pregao"]
    faltas = []
    if not sem_bolsa.empty:
        faltas.append(f"no CZCE trading on a reserve session day ({_dias(sem_bolsa)}): futures {SEM_DADO}")
    if not sem_cambio.empty:
        faltas.append(f"no Fed H.10 rate ({_dias(sem_cambio)}, US holiday or weekend): US cents per pound {SEM_DADO}")
    st.caption(
        f"{NOTA_FISICO_CONTRA_PAPEL} Most-traded contract = the cotton (CF) contract with the largest open interest "
        "that day; the dashed vertical line marks the day it changes to the next contract (the line may jump there). "
        f"{NOTA_CONTRA_ICE} {_frase(faltas)}")
    rodape = [f"Sources: {FONTE_CNCE} (price converted to grade 3128); Zhengzhou Commodity Exchange (czce.com.cn), "
              f"daily futures data, settlement price, published each trading day, collected "
              f"{futuros['data_coleta'].max():%Y-%m-%d}"]
    if cambio is not None and not cambio.empty:
        rodape.append(f"Exchange rate: Board of Governors of the Federal Reserve System, H.10 Foreign Exchange Rates, "
                      f"Chinese yuan per US dollar (series H10/H10/RXI_N.B.CH), latest day "
                      f"{cambio['data'].max():%Y-%m-%d}, collected {cambio['data_coleta'].max():%Y-%m-%d}")
    st.caption(". ".join(rodape) + f". {AVISO_LEGAL}")


def _secao_estoque(programa: pd.DataFrame, cores, cinza, texto) -> None:
    st.subheader("Reserve stock: estimate")
    estoque = estoque_estimado_reserva(programa)
    st.altair_chart(grafico_estoque_estimado(estoque, ESTOQUE_INICIAL_USDA_MILHOES_FARDOS,
                                             ESTOQUE_CONFERENCIA_USDA_MILHOES_FARDOS, cores[0], cinza, texto),
                    width="stretch")
    ultimo = estoque.iloc[-1]
    st.caption(
        f"Estimate, not official data: China does not publish the reserve's stock. USDA's {ESTOQUE_INICIAL_USDA_MILHOES_FARDOS:.1f} "
        f"million bales before the sales (Agricultural Outlook Forum, Feb 19, 2026) minus the tonnes sold at each "
        f"session (1 bale = 480 lb = {KG_POR_FARDO_480LB:.2f} kg): {ultimo['estoque_milhoes_fardos']:.2f} million "
        f"bales after {ultimo['data_pregao']:%d %b %Y}. Check: USDA's own estimate after the sales, "
        f"{ESTOQUE_CONFERENCIA_USDA_MILHOES_FARDOS:.1f} million bales (Cotton: World Markets and Trade, Nov 2026). "
        "Purchases, losses and other movements are not known and not counted.")
    st.caption(f"Sources: USDA (Outlook Forum, Feb 2026; Cotton: World Markets and Trade, Nov 2026); {FONTE_CNCE}, "
               f"collected {programa['data_coleta'].max():%Y-%m-%d}. {AVISO_LEGAL}")


def _secao_taxa(programa: pd.DataFrame, cores) -> None:
    st.subheader("Sale rate over the programme")
    taxas = taxas_de_venda(programa)
    st.altair_chart(grafico_taxa_de_venda(taxas, cores), width="stretch")
    st.caption(f"Daily: sold ÷ offered as published in each session's article. Cumulative: our sum of sold ÷ sum of "
               f"offered since the first session ({taxas['taxa_acumulada_pct'].iloc[-1]:.2f}% at the end). "
               f"Source: {FONTE_CNCE}, collected {programa['data_coleta'].max():%Y-%m-%d}. {AVISO_LEGAL}")


def secao_mercado_reserva(vendas: pd.DataFrame) -> None:
    """Os três gráficos do programa mais recente."""
    futuros, cambio, _ = _arquivos_mercado(_mtime(CAMINHO_FUTUROS_CZCE), _mtime(CAMINHO_CAMBIO_FED_H10),
                                           _mtime(CAMINHO_PROGRAMAS_USDA))
    programa = programa_mais_recente(vendas)
    cores = cor_do_tema("chartCategoricalColors")
    cinza, texto = cor_do_tema("grayColor"), cor_do_tema("textColor")
    _secao_preco(programa, futuros, cambio, cores, cinza, texto)
    _secao_estoque(programa, cores, cinza, texto)
    _secao_taxa(programa, cores)


def secao_programas_anteriores() -> None:
    st.subheader("Earlier sale programmes (USDA reports)")
    _, _, programas = _arquivos_mercado(_mtime(CAMINHO_FUTUROS_CZCE), _mtime(CAMINHO_CAMBIO_FED_H10),
                                        _mtime(CAMINHO_PROGRAMAS_USDA))
    if programas is None or programas.empty:
        st.info(f"Earlier programmes: {SEM_DADO}.")
        return
    st.dataframe(programas.replace({"ofertado_t": {"": SEM_DADO}, "vendido_t": {"": SEM_DADO}}).drop(
        columns="data_coleta"), hide_index=True, width="stretch", height=ALTURA_LINHA_TABELA * (len(programas) + 1) + 3,
        column_config={
        "programa": st.column_config.TextColumn("Programme"),
        "periodo": st.column_config.TextColumn("Period"),
        "ofertado_t": st.column_config.TextColumn("Offered (t)"),
        "vendido_t": st.column_config.TextColumn("Sold (t)"),
        "relatorio": st.column_config.TextColumn("USDA report", width="medium"),
        "data_relatorio": st.column_config.DateColumn("Report date", format="YYYY-MM-DD", width="small"),
        "link": st.column_config.LinkColumn("Link", display_text="open PDF", width="small"),
        "trecho": st.column_config.TextColumn("Quote from the report", width="large")})
    st.caption(
        "Totals only, in tonnes, as each USDA report gives them; no report gives an average price. Where two reports "
        "disagree (2018, 2020, 2023), both are shown, each with its report. 'Target' = the report's target volume, "
        f"not the quantity actually offered. 2014: {SEM_DADO}. 2022: purchase only (target 500,000 t, bought 85,500 t; "
        "GAIN CH2026-0054). No sale programme in 2024 or 2025 (USDA, Cotton: World Markets and Trade, Nov 2026). "
        f"Chinese official results for 2023 and before: {SEM_DADO} (the CNCE articles are no longer served).")
    st.caption(f"Sources: USDA Foreign Agricultural Service, GAIN reports from Beijing, and USDA Economic Research "
               f"Service (2017), transcribed from the PDFs; collected {programas['data_coleta'].max():%Y-%m-%d}. "
               f"{AVISO_LEGAL}")
