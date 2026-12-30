"""Gráficos do leilão contra o mercado, do estoque estimado e da taxa de venda (Altair). Recebem DataFrame e cores;
não sabem de onde vêm os dados."""

import altair as alt
import pandas as pd

TRACO_REFERENCIA = [5, 4]
ALTURA_GRAFICO = 320
SERIES_PRECO = {"leilao": "Reserve auction, grade 3128", "czce": "CZCE futures, most-traded contract (settlement)"}
UNIDADES_PRECO = {
    "yuan": {"leilao": "preco_3128_yuan_t", "czce": "ajuste_yuan_t", "titulo": "Yuan per tonne (incl. 9% VAT)",
             "formato": ",.0f"},
    "c_lb": {"leilao": "leilao_c_lb", "czce": "czce_c_lb", "titulo": "US cents per pound (excl. VAT)",
             "formato": ",.1f"},
}
SERIES_TAXA = {"taxa_venda_pct": "Daily sale rate", "taxa_acumulada_pct": "Cumulative sale rate"}

EIXO_X_PREGAO = alt.X("yearmonthdate(data_pregao):T", title=None, axis=alt.Axis(format="%d %b"))
DICA_PREGAO = alt.Tooltip("yearmonthdate(data_pregao):T", title="Session", format="%d %b %Y")


def _marcas_troca_contrato(trocas: pd.DataFrame, cor_cinza: str, cor_texto: str) -> list[alt.Chart]:
    """Linha vertical tracejada no dia em que o contrato principal muda, com o nome do novo contrato no topo."""
    if trocas.empty:
        return []
    base = alt.Chart(trocas.assign(rotulo="→ " + trocas["contrato"]))
    return [base.mark_rule(color=cor_cinza, strokeDash=TRACO_REFERENCIA).encode(x=EIXO_X_PREGAO),
            base.mark_text(align="left", baseline="top", dx=3, color=cor_texto).encode(
                x=EIXO_X_PREGAO, y=alt.value(2), text="rotulo:N")]


def grafico_leilao_contra_mercado(precos: pd.DataFrame, unidade: str, cores: list[str], cor_cinza: str,
                                  cor_texto: str) -> alt.LayerChart:
    """Preço 3128 do leilão e ajuste do contrato principal da CZCE, por pregão. Sem dado no dia (bolsa fechada ou
    câmbio "ND"), o ponto falta e a linha quebra: nunca liga dois dias por cima do vazio."""
    escolha = UNIDADES_PRECO[unidade]
    longo = pd.concat([
        precos.assign(serie=SERIES_PRECO[chave], valor=precos[escolha[chave]])
        for chave in SERIES_PRECO], ignore_index=True)
    linhas = alt.Chart(longo).mark_line(point=True, invalid="break-paths-show-domains").encode(
        x=EIXO_X_PREGAO,
        y=alt.Y("valor:Q", title=escolha["titulo"], scale=alt.Scale(zero=False)),
        color=alt.Color("serie:N", title=None, legend=alt.Legend(orient="top", labelLimit=400),
                        scale=alt.Scale(domain=list(SERIES_PRECO.values()), range=cores[:len(SERIES_PRECO)])),
        tooltip=[DICA_PREGAO, alt.Tooltip("serie:N", title="Price"),
                 alt.Tooltip("valor:Q", title=escolha["titulo"], format=escolha["formato"]),
                 alt.Tooltip("contrato:N", title="CZCE contract"),
                 alt.Tooltip("cny_por_usd:Q", title="Yuan per US$ (Fed H.10)", format=".4f")])
    trocas = precos[precos["troca_contrato"]]
    return alt.layer(linhas, *_marcas_troca_contrato(trocas, cor_cinza, cor_texto)).properties(height=ALTURA_GRAFICO)


def grafico_estoque_estimado(estoque: pd.DataFrame, inicial: float, conferencia: float, cor_linha: str,
                             cor_cinza: str, cor_texto: str) -> alt.LayerChart:
    """Estoque estimado por pregão, com as duas referências do USDA em linhas horizontais rotuladas."""
    referencias = pd.DataFrame({"milhoes": [inicial, conferencia], "rotulo": [
        f"USDA, Feb 2026: {inicial:.1f} M bales (starting point)",
        f"USDA, Nov 2026: {conferencia:.1f} M bales (check)"]})
    escala_y = alt.Scale(domain=[min(conferencia, estoque["estoque_milhoes_fardos"].min()) - 0.3, inicial + 0.3])
    regras = alt.Chart(referencias).mark_rule(color=cor_cinza, strokeDash=TRACO_REFERENCIA).encode(
        y=alt.Y("milhoes:Q", scale=escala_y))
    # O de fev à direita e o de nov à esquerda: a linha começa em 15,0 e termina perto de 13,0, e cada rótulo fica
    # na ponta onde a linha está longe dele.
    rotulos = [alt.Chart(referencias.iloc[[i]]).mark_text(align=lado, baseline="bottom", dy=-3, color=cor_texto).encode(
        y=alt.Y("milhoes:Q", scale=escala_y), x=alt.value(x), text="rotulo:N")
        for i, lado, x in ((0, "right", "width"), (1, "left", 0))]
    linha = alt.Chart(estoque).mark_line(point=True, color=cor_linha).encode(
        x=EIXO_X_PREGAO,
        y=alt.Y("estoque_milhoes_fardos:Q", title="Million 480-lb bales (estimate)", scale=escala_y),
        tooltip=[DICA_PREGAO, alt.Tooltip("estoque_milhoes_fardos:Q", title="Estimated stock (M bales)", format=".2f"),
                 alt.Tooltip("vendido_acumulado_t:Q", title="Sold so far (t)", format=",.0f")])
    return alt.layer(regras, *rotulos, linha).properties(height=ALTURA_GRAFICO)


def grafico_taxa_de_venda(taxas: pd.DataFrame, cores: list[str]) -> alt.Chart:
    """Taxa do dia e acumulada no mesmo eixo, em %."""
    longo = taxas.melt(id_vars=["data_pregao", "ofertado_t", "vendido_t"], value_vars=list(SERIES_TAXA),
                       var_name="medida", value_name="pct")
    longo["medida"] = longo["medida"].map(SERIES_TAXA)
    piso = min(longo["pct"].min(), 100) - 2
    return alt.Chart(longo).mark_line(point=True).encode(
        x=EIXO_X_PREGAO,
        y=alt.Y("pct:Q", title="Sold ÷ offered (%)", scale=alt.Scale(domain=[piso, 101])),
        color=alt.Color("medida:N", title=None, legend=alt.Legend(orient="top"),
                        scale=alt.Scale(domain=list(SERIES_TAXA.values()), range=cores[:len(SERIES_TAXA)])),
        tooltip=[DICA_PREGAO, alt.Tooltip("medida:N", title="Rate"), alt.Tooltip("pct:Q", title="%", format=".2f"),
                 alt.Tooltip("ofertado_t:Q", title="Offered that day (t)", format=",.1f"),
                 alt.Tooltip("vendido_t:Q", title="Sold that day (t)", format=",.1f")],
    ).properties(height=ALTURA_GRAFICO)
