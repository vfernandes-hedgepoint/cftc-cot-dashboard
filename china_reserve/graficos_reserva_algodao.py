"""Gráficos dos pregões de venda da reserva (Altair). Recebem DataFrame e cores; não sabem de onde vêm os dados."""

import altair as alt
import pandas as pd

ROTULOS_PRECO = {"preco_medio_yuan_t": "Average price", "preco_3128_yuan_t": "Converted to grade 3128",
                 "preco_xinjiang_yuan_t": "Xinjiang cotton", "preco_importado_yuan_t": "Imported cotton"}


def grafico_precos_por_pregao(pregoes: pd.DataFrame, cores: list[str]) -> alt.Chart:
    """Preço médio, preço na base 3128 e preço por origem, por pregão. Sem preço no dia (origem não vendida), o
    ponto falta e a linha quebra: nunca liga dois dias por cima do vazio."""
    longo = pregoes.melt(id_vars=["data_pregao"], value_vars=list(ROTULOS_PRECO), var_name="medida",
                         value_name="yuan_t")
    longo["medida"] = longo["medida"].map(ROTULOS_PRECO)
    return alt.Chart(longo).mark_line(point=True, invalid="break-paths-show-domains").encode(
        x=alt.X("yearmonthdate(data_pregao):T", title=None),
        y=alt.Y("yuan_t:Q", title="Yuan per tonne", scale=alt.Scale(zero=False)),
        color=alt.Color("medida:N", title=None, legend=alt.Legend(orient="top"),
                        scale=alt.Scale(domain=list(ROTULOS_PRECO.values()), range=cores[:len(ROTULOS_PRECO)])),
        tooltip=[alt.Tooltip("yearmonthdate(data_pregao):T", title="Session", format="%d %b %Y"),
                 alt.Tooltip("medida:N", title="Price"),
                 alt.Tooltip("yuan_t:Q", title="Yuan/t", format=",.0f")],
    ).properties(height=320)
