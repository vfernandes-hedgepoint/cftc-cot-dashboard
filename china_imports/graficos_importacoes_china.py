"""Gráficos do módulo China. Recebem DataFrame e não sabem de onde veio o dado. Sem cor fixa: a página
lê as cores do tema (.streamlit/config.toml) e passa para cá."""

import altair as alt
import pandas as pd

# Domínio fixo: cada fonte mantém a mesma cor mesmo num recorte sem mês do Comtrade.
FONTES_NA_ORDEM_DAS_CORES = ["GACC", "UN Comtrade"]
LARGURA_LINHA_ANO_ATUAL = 3.5
LARGURA_LINHA_OUTROS_ANOS = 1.5
LARGURA_LINHA_FUNDO = 1
BASE_PONTO_CALCULADO = "GACC last official cumulative + UN Comtrade month(s)"


def grafico_importacoes_mensais(df: pd.DataFrame, cor_gacc: str, cor_comtrade: str) -> alt.Chart:
    """Barras mensais em mil t, coloridas pela fonte do mês. Arrastar e rolar dão zoom no tempo."""
    dados = df[df["volume_toneladas"].notna()].assign(
        mil_toneladas=lambda d: d["volume_toneladas"].astype(float) / 1000,
        publicado=lambda d: d["data_publicacao"].dt.strftime("%Y-%m-%d").fillna("data not available"),
    )
    zoom_no_tempo = alt.selection_interval(bind="scales", encodings=["x"])
    return alt.Chart(dados).mark_bar(cornerRadiusTopLeft=2, cornerRadiusTopRight=2).encode(
        x=alt.X("yearmonth(mes):T", title=None),
        # stack=None: cada mês tem uma fonte só. Barra empilhada (o padrão com cor) + canto arredondado +
        # zoom ligado à escala não desenhava nenhuma barra no navegador (bug achado em 24/11/2026).
        y=alt.Y("mil_toneladas:Q", title="Thousand tonnes", stack=None),
        color=alt.Color("fonte:N", title="Source", legend=alt.Legend(orient="top"),
                        scale=alt.Scale(domain=FONTES_NA_ORDEM_DAS_CORES, range=[cor_gacc, cor_comtrade])),
        tooltip=[
            alt.Tooltip("yearmonth(mes):T", title="Month", format="%b %Y"),
            alt.Tooltip("volume_toneladas:Q", title="Quantity (t)", format=",.0f"),
            alt.Tooltip("valor_mil_usd:Q", title="Value (US$ thousand)", format=",.0f"),
            alt.Tooltip("fonte:N", title="Source"),
            alt.Tooltip("publicado:N", title="Published"),
        ],
    ).add_params(zoom_no_tempo).properties(height=360)


def grafico_acumulado_no_ano(acumulado: pd.DataFrame, anos_na_ordem_das_cores: list[str],
                             anos_mostrados: list[str], ordem_meses: list[str], cores: list[str],
                             cor_fundo: str | None = None) -> alt.LayerChart:
    """Uma linha por ano, em mil t.

    `anos_na_ordem_das_cores` é fixo (mais novo primeiro), então cada ano mantém a cor quando outros saem
    da seleção; o mais novo é o ano atual e vai mais grosso. Com `cor_fundo`, os anos fora da seleção
    aparecem finos, nessa cor, atrás. Ponto cheio = acumulado oficial (ou soma, no ano comercial); ponto
    vazado = acumulado calculado (último oficial da GACC + Comtrade).
    """
    ano_atual = anos_na_ordem_das_cores[0]
    dados = acumulado.assign(mil_toneladas=acumulado["acumulado_toneladas"] / 1000,
                             ano_atual=acumulado["ano"] == ano_atual)
    x = alt.X("mes_rotulo:O", title=None, sort=ordem_meses, scale=alt.Scale(domain=ordem_meses),
              axis=alt.Axis(labelAngle=0))
    y = alt.Y("mil_toneladas:Q", title="Thousand tonnes, cumulative")
    ordem = alt.Order("posicao_no_ano:Q")
    tooltip = [alt.Tooltip("ano:N", title="Year"),
               alt.Tooltip("yearmonth(mes):T", title="Through", format="%b %Y"),
               alt.Tooltip("acumulado_toneladas:Q", title="Cumulative (t)", format=",.0f")]
    # A legenda mostra só os anos selecionados, na ordem das cores.
    cor = alt.Color("ano:N", title="Year", legend=alt.Legend(
        orient="top", values=[a for a in anos_na_ordem_das_cores if a in anos_mostrados]),
        scale=alt.Scale(domain=anos_na_ordem_das_cores, range=cores[:len(anos_na_ordem_das_cores)]))

    selecionados = dados[dados["ano"].isin(anos_mostrados)]
    camadas = []
    fundo = dados[~dados["ano"].isin(anos_mostrados)]
    if cor_fundo and not fundo.empty:
        camadas.append(alt.Chart(fundo).mark_line(
            color=cor_fundo, strokeWidth=LARGURA_LINHA_FUNDO, invalid="break-paths-filter-domains",
        ).encode(x=x, y=y, detail="ano:N", order=ordem, tooltip=tooltip))
    camadas.append(alt.Chart(selecionados).mark_line(invalid="break-paths-filter-domains").encode(
        x=x, y=y, color=cor, order=ordem,
        strokeWidth=alt.condition("datum.ano_atual", alt.value(LARGURA_LINHA_ANO_ATUAL),
                                  alt.value(LARGURA_LINHA_OUTROS_ANOS))))
    oficiais = selecionados[~selecionados["acumulado_calculado"] & selecionados["acumulado_toneladas"].notna()]
    camadas.append(alt.Chart(oficiais).mark_point(filled=True, size=50, opacity=1).encode(
        x=x, y=y, color=cor, tooltip=tooltip))
    calculados = selecionados[selecionados["acumulado_calculado"]].assign(base=BASE_PONTO_CALCULADO)
    if not calculados.empty:
        camadas.append(alt.Chart(calculados).mark_point(filled=False, size=90, strokeWidth=2, opacity=1).encode(
            x=x, y=y, color=cor, tooltip=[*tooltip, alt.Tooltip("base:N", title="Basis")]))
    return alt.layer(*camadas).properties(height=360)
