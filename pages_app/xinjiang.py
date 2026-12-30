"""Página do módulo Xinjiang: monitor do algodão. Lê só os arquivos gerados pelos scripts do pacote xinjiang/
(temperatura: atualizar_open_meteo_xinjiang; NDVI: atualizar_glam_ndvi_xinjiang, na seção do NDVI; 公检: o robô
do cottonchina, atualizar_archive_inspecao_algodao e atualizar_usda_psd_algodao_china, na seção do 公检; neve:
atualizar_open_meteo_neve_xinjiang, na seção da neve)."""

from dataclasses import dataclass

import pandas as pd
import streamlit as st

from china_cotton_common.cores_tema import cor_do_tema
from china_cotton_common.avisos_tela import SEM_DADO
from xinjiang.analise_temperatura_xinjiang import (CONTAGENS_SAFRA, SITUACAO_EM_ANDAMENTO,
                                                           SITUACAO_NAO_COMECOU, SITUACAO_SEM_DADO, anos_com_safra,
                                                           anos_referencia_padrao, gdd_sazonal,
                                                           indicadores_por_regiao, indicadores_safra_varios_anos,
                                                           referencia_gdd_sazonal, referencia_geada_calor,
                                                           tmin_tmax_sazonal, totais_geada_calor,
                                                           ultimo_dia_de_todos_os_pontos)
from xinjiang.arquivo_temperatura_xinjiang import (CAMINHO_TEMPERATURA_XINJIANG,
                                                           ler_temperatura_xinjiang)
from xinjiang.graficos_gdd_xinjiang import grafico_gdd_anos
from xinjiang.graficos_geada_calor_xinjiang import grafico_geada_calor_anos
from xinjiang.graficos_temperatura_xinjiang import grafico_tmin_tmax_anos
from xinjiang.secao_inspecao_algodao import secao_inspecao
from xinjiang.secao_mapa_xinjiang import secao_mapa
from xinjiang.secao_ndvi_xinjiang import secao_ndvi
from xinjiang.secao_neve_xinjiang import secao_neve
from xinjiang.textos_tela_xinjiang import REGIOES_NA_TELA, outros_anos_em_texto, rodape_temperatura

FONTE_BASE_GDD_TELA = "Base 10 °C: Lin et al. (2023), Scientific Reports 13, doi:10.1038/s41598-023-34552-7"
MARGEM_EIXO_Y_C = 2.0
FOLGA_EIXO_GDD = 1.05
MODO_UM_ANO, MODO_COMPARAR = "Single year", "Compare years"
ANOS_MARCADOS_NA_COMPARACAO = 2
MAXIMO_ANOS_NA_COMPARACAO = 4  # pedido do Rocco (25/11/2026): mais que isso embola as linhas
# Cada ano precisa de uma cor própria e fixa: no máximo tantos anos quanto cores na paleta (8).
ANOS_NO_SELETOR = 8
MOSTRAR_VARIAVEIS = {"Both": ["Maximum", "Minimum"], "Maximum": ["Maximum"], "Minimum": ["Minimum"]}
NOMES_GEADA_CALOR = {"dias_geada_primavera": "Spring frost", "dias_geada_outono": "Autumn frost",
                     "dias_calor": "Heat"}
FOLGA_EIXO_DIAS = 1.15  # espaço para o rótulo do valor em cima da barra mais alta
# Fonte de cada limite (detalhes no README, seção "Índice"). Ler 乳熟期 como abertura dos capulhos é nosso.
FONTES_GEADA_CALOR_TELA = [
    "Frost thresholds: CMA standard QX/T 88-2008 (Grade of crop frost damage), table 2, cotton: light frost "
    "starts at Tmin 2.0 °C at the seedling stage and 0.0 °C at the milk-ripe stage (read as boll opening: our "
    "interpretation).",
    "Heat threshold: general hot-day definition (CMA), not cotton-specific.",
    # Conferência de 01/12/2026 (ferramentas/conferir_gsod_xinjiang.py da vitrine de origem, não trazido para o site; ERA5-Land na coordenada de cada
    # estação): o viés da mínima muda de sinal conforme a estação, então a geada pode errar para os dois lados.
    "Checked against nearby NOAA GSOD stations (2023–2025): ERA5-Land's daily minimum ran 2–4 °C warmer than "
    "some stations in autumn (Korla, Alar, Jinghe) and 1–5 °C colder than others (Urumqi, Karamay), so frost "
    "days may be undercounted at some points and overcounted at others.",
]


@dataclass
class DadosTemperatura:
    """O arquivo e tudo o que sai dele, calculado uma vez por versão do arquivo (cache)."""
    temperatura: pd.DataFrame | None
    regioes: pd.DataFrame | None = None
    anos: list[int] | None = None
    totais_geada_calor: pd.DataFrame | None = None  # por região, ano e contagem; ver `totais_geada_calor`


@dataclass
class EscolhaDeAnos:
    """O que o seletor do topo decidiu; vale para todos os gráficos da página (decisão de 25/11/2026)."""
    modo: str
    anos_com_cor: list[int]  # mais novo primeiro: a ordem fixa das cores
    mostrados: list[int]  # na mesma ordem


@st.cache_data(show_spinner=False)
def _ler_temperatura_e_regioes_em_cache(_caminho, modificado_em: float) -> DadosTemperatura:
    # `modificado_em` entra na chave do cache: arquivo regravado pelo script é relido e recalculado.
    temperatura = ler_temperatura_xinjiang(_caminho)
    if temperatura is None:
        return DadosTemperatura(None)
    anos = anos_com_safra(temperatura)
    if not anos:
        return DadosTemperatura(temperatura, anos=[])
    pontos = indicadores_safra_varios_anos(temperatura, anos)
    regioes = indicadores_por_regiao(pontos)
    # Os indicadores por ponto entram nos totais: a dica do mouse do gráfico 3 mostra o valor de cada cidade.
    totais = totais_geada_calor(regioes, pontos, ultimo_dia_de_todos_os_pontos(temperatura))
    return DadosTemperatura(temperatura, regioes, anos, totais)



def _desenhar_por_regiao(dados: pd.DataFrame, coluna_valor: str, anos_com_linha: list[int], desenhar) -> None:
    """Sul e Norte lado a lado; `desenhar(da_regiao, regiao)` devolve o gráfico de uma região."""
    for coluna, regiao in zip(st.columns(len(REGIOES_NA_TELA)), REGIOES_NA_TELA):
        da_regiao = dados[dados["regiao"] == regiao]
        if da_regiao[da_regiao["ano"].isin(anos_com_linha)][coluna_valor].notna().sum() == 0:
            coluna.info(f"{regiao}, {', '.join(map(str, anos_com_linha))}: {SEM_DADO}.")
            continue
        # width="stretch" explícito: sem ele, o gráfico em camadas dentro de st.columns ficava com ~300 px.
        coluna.altair_chart(desenhar(da_regiao, regiao), width="stretch")


def _legenda_dos_tracos(variaveis: list[str]) -> str:
    tracos = {"Maximum": "solid line = maximum", "Minimum": "dashed line = minimum"}
    return "; ".join(tracos[v] for v in tracos if v in variaveis)


def _seletor_de_anos(anos: list[int]) -> EscolhaDeAnos | None:
    """Um seletor só, no topo, para todos os gráficos. None = nenhum ano escolhido."""
    anos_com_cor = anos[:ANOS_NO_SELETOR]  # mesma lista e mesmas cores nos dois modos
    coluna_modo, coluna_anos = st.columns([2, 3], vertical_alignment="bottom")
    modo = coluna_modo.radio("Mode", options=[MODO_UM_ANO, MODO_COMPARAR], horizontal=True, key="xinjiang_modo")
    if modo == MODO_UM_ANO:
        return EscolhaDeAnos(modo, anos_com_cor, [coluna_anos.selectbox(
            "Year", options=anos_com_cor, index=0, key="xinjiang_ano")])
    escolhidos = coluna_anos.multiselect(
        "Years", options=anos_com_cor, default=anos_com_cor[:ANOS_MARCADOS_NA_COMPARACAO],
        max_selections=MAXIMO_ANOS_NA_COMPARACAO, key="xinjiang_anos",
        help=f"Up to {MAXIMO_ANOS_NA_COMPARACAO} years. Each year keeps its own color in every chart.")
    if not escolhidos:
        st.info("Select at least one year.")
        return None
    return EscolhaDeAnos(modo, anos_com_cor, [a for a in anos_com_cor if a in escolhidos])


def _secao_tmin_tmax(temperatura: pd.DataFrame, regioes: pd.DataFrame, anos: list[int], escolha: EscolhaDeAnos,
                     categoricas: list[str], cor_fundo: str, cor_texto: str) -> None:
    st.subheader("Daily minimum and maximum temperature, growing season (Apr–Oct)")
    valores = pd.concat([regioes["tmin_c"], regioes["tmax_c"]]).dropna()
    dominio_y = (valores.min() - MARGEM_EIXO_Y_C, valores.max() + MARGEM_EIXO_Y_C)
    um_ano = escolha.modo == MODO_UM_ANO
    # "Show" só na comparação: num ano só, máxima e mínima sempre juntas.
    variaveis = MOSTRAR_VARIAVEIS["Both"] if um_ano else MOSTRAR_VARIAVEIS[st.radio(
        "Show", options=list(MOSTRAR_VARIAVEIS), horizontal=True, key="xinjiang_mostrar_tmin_tmax")]
    # Calendário do ano mais novo mostrado: todos os anos caem nas mesmas datas da safra.
    sazonal = tmin_tmax_sazonal(regioes, escolha.mostrados[0])
    _desenhar_por_regiao(sazonal, "valor_c", escolha.mostrados, lambda d, regiao: grafico_tmin_tmax_anos(
        d, escolha.anos_com_cor, escolha.mostrados, variaveis, categoricas, cor_fundo, cor_texto, dominio_y,
        regiao, rotulos_diretos=um_ano))
    rotulo_ano = f" ({escolha.mostrados[0]})" if um_ano else ""
    st.caption(f"Color = year{rotulo_ano}; {_legenda_dos_tracos(variaveis)}."
               f"{outros_anos_em_texto(anos, escolha.mostrados)} Hover for the daily values.")
    st.caption(rodape_temperatura(temperatura))


def _secao_gdd(temperatura: pd.DataFrame, regioes: pd.DataFrame, anos: list[int], escolha: EscolhaDeAnos,
               categoricas: list[str], cor_fundo: str, cor_texto: str) -> None:
    st.subheader("Growing degree days (GDD), accumulated from April 1")
    ano_mais_novo = escolha.mostrados[0]
    # Uma média só, a dos 5 anos antes do ano mais novo mostrado (decisão de 25/11/2026).
    anos_ref = anos_referencia_padrao(ano_mais_novo)
    gdd = gdd_sazonal(regioes, ano_mais_novo)
    referencia = referencia_gdd_sazonal(regioes, anos_ref, ano_mais_novo)
    dominio_y = (0.0, float(gdd["gdd_acumulado"].max()) * FOLGA_EIXO_GDD)
    _desenhar_por_regiao(gdd, "gdd_acumulado", escolha.mostrados, lambda d, regiao: grafico_gdd_anos(
        d, None if referencia is None else referencia[referencia["regiao"] == regiao], escolha.anos_com_cor,
        escolha.mostrados, categoricas, cor_fundo, cor_texto, dominio_y, regiao))
    periodo = f"{anos_ref[0]}–{anos_ref[-1]}"
    media = (f"Dashed line: average of {periodo}, the 5 seasons before {ano_mais_novo}." if referencia is not None
             else f"Average of {periodo} (the 5 seasons before {ano_mais_novo}): {SEM_DADO}.")
    dica = "Hover for the daily values" + (" and the difference from the average." if referencia is not None
                                           else ".")
    st.caption(f"Each day adds max(0, (Tmax + Tmin) / 2 − 10 °C). Color = year. {media}"
               f"{outros_anos_em_texto(anos, escolha.mostrados)} {dica}")
    st.caption(rodape_temperatura(temperatura, [f"{FONTE_BASE_GDD_TELA}."]))


def _secao_geada_calor(temperatura: pd.DataFrame, totais: pd.DataFrame, escolha: EscolhaDeAnos,
                       categoricas: list[str], cor_texto: str) -> None:
    st.subheader("Frost and heat days per season")
    ano_mais_novo = escolha.mostrados[0]
    # Mesma média do gráfico de GDD: os 5 anos antes do ano mais novo mostrado.
    anos_ref = anos_referencia_padrao(ano_mais_novo)
    referencia = referencia_geada_calor(totais, anos_ref)
    mostrados = totais[totais["ano"].isin(escolha.mostrados)]
    maior = pd.concat([mostrados["dias"], referencia["dias_media"]]).max()
    dominio_y = (0.0, max(float(maior), 1.0) * FOLGA_EIXO_DIAS if pd.notna(maior) else 1.0)
    _desenhar_por_regiao(totais, "dias", escolha.mostrados, lambda d, regiao: grafico_geada_calor_anos(
        d, referencia[referencia["regiao"] == regiao], NOMES_GEADA_CALOR, escolha.anos_com_cor,
        escolha.mostrados, categoricas, cor_texto, dominio_y, regiao))
    periodo = f"{anos_ref[0]}–{anos_ref[-1]}"
    media = (f"Horizontal tick across each group: average of {periodo}, the 5 seasons before {ano_mais_novo}."
             if referencia["dias_media"].notna().any()
             else f"Average of {periodo} (the 5 seasons before {ano_mais_novo}): {SEM_DADO}.")
    st.caption(f"{_definicoes_geada_calor()} Days are averaged over the region's points, so they can be "
               f"fractional. Color = year. {media}{_situacoes_em_texto(mostrados)} Hover for each point's days.")
    st.caption(rodape_temperatura(temperatura, FONTES_GEADA_CALOR_TELA))


def _definicoes_geada_calor() -> str:
    # Texto montado das próprias contas: mudar um limite em CONTAGENS_SAFRA muda a tela junto.
    partes = []
    for indicador, (coluna, comparacao, limite, inicio, fim) in CONTAGENS_SAFRA.items():
        variavel = "Tmin" if coluna == "tmin_c" else "Tmax"
        sinal = "≤" if comparacao == "<=" else "≥"
        janela = f"{pd.Timestamp(2000, *inicio):%b} {inicio[1]}–{pd.Timestamp(2000, *fim):%b} {fim[1]}"
        partes.append(f"{NOMES_GEADA_CALOR[indicador]}: days with {variavel} {sinal} {limite:.1f} °C, {janela}")
    return "; ".join(partes) + "."


def _situacoes_em_texto(mostrados: pd.DataFrame) -> str:
    textos = {SITUACAO_EM_ANDAMENTO: "faded bar = window still open, count to date",
              SITUACAO_NAO_COMECOU: "n/a = window not started yet",
              SITUACAO_SEM_DADO: f"n/a = {SEM_DADO} (a point is missing a day in the window)"}
    avisos = []
    for situacao, texto in textos.items():
        casos = mostrados[mostrados["situacao"] == situacao].drop_duplicates(["ano", "indicador"])
        if not casos.empty:
            quais = ", ".join(f"{linha.ano} {NOMES_GEADA_CALOR[linha.indicador]}" for linha in casos.itertuples())
            avisos.append(f"{texto} ({quais})")
    return "".join(f" {aviso[0].upper()}{aviso[1:]}." for aviso in avisos)


def render_xinjiang() -> None:
    st.title("Xinjiang cotton monitor")
    caminho = CAMINHO_TEMPERATURA_XINJIANG
    if not caminho.exists():
        st.info(f"Xinjiang temperature: {SEM_DADO}.")
        return
    dados = _ler_temperatura_e_regioes_em_cache(caminho, caminho.stat().st_mtime)
    temperatura, regioes, anos = dados.temperatura, dados.regioes, dados.anos
    if temperatura is None or not anos:
        st.info(f"Xinjiang temperature: {SEM_DADO}.")
        return
    categoricas = cor_do_tema("chartCategoricalColors")
    cinza = cor_do_tema("grayColor")
    texto = cor_do_tema("textColor")
    if len(categoricas) < ANOS_NO_SELETOR:
        st.error("Not enough chart colors for the year selector.")
        return

    secao_mapa(temperatura, categoricas, cinza, texto)
    escolha = _seletor_de_anos(anos)
    if escolha is None:
        return
    _secao_tmin_tmax(temperatura, regioes, anos, escolha, categoricas, cinza, texto)
    _secao_gdd(temperatura, regioes, anos, escolha, categoricas, cinza, texto)
    _secao_geada_calor(temperatura, dados.totais_geada_calor, escolha, categoricas, texto)
    secao_ndvi(escolha.anos_com_cor, escolha.mostrados, categoricas, cinza, texto)
    # Depois do NDVI (decisão do Rocco, 15/12/2026): a colheita da safra descrita acima, antes da neve da seguinte.
    secao_inspecao(escolha.anos_com_cor, escolha.mostrados, categoricas, cinza, texto)
    secao_neve(escolha.anos_com_cor, escolha.mostrados, categoricas, cinza, texto)
