"""Gráfico do volume inspecionado acumulado (公检, China) por safra, no eixo de dias desde 1º de setembro. Recebe
DataFrame e não sabe de onde veio o dado. Sem cor fixa: a página lê as cores do tema e passa para cá."""

import altair as alt
import pandas as pd

from xinjiang.analise_inspecao_algodao import ORIGEM_ROBO
from xinjiang.camadas_safra_xinjiang import (LARGURA_LINHA_DESTACADA, LARGURA_LINHA_REFERENCIA, LEGENDA_EMBAIXO,
                                                     TRACO_REFERENCIA, eixo_y, finalizar_grafico_safra)

TAMANHO_PONTO_INSPECAO = 60
TAMANHO_PONTO_FUNDO = 30
DIAS_NO_ANO_ALGODOEIRO = 365


def grafico_inspecao_safras(pontos: pd.DataFrame, anos_na_ordem_das_cores: list[int], anos_mostrados: list[int],
                            cores: list[str], cor_fundo: str, cor_texto: str,
                            estimativa: tuple[float, str] | None, titulo: str) -> alt.LayerChart:
    """As capturas do robô ligadas por linha (a safra em andamento); os pontos do Internet Archive soltos, nunca
    ligados (ligar seria inventar o caminho entre eles). Safras mostradas no seletor na cor fixa do ano; as outras em
    `cor_fundo`. `estimativa` = (mil t, rótulo): linha tracejada da estimativa do USDA da safra em andamento."""
    maior = float(pontos["mil_toneladas_china"].max()) if not pontos.empty else 1.0
    if estimativa:
        maior = max(maior, estimativa[0])
    y, escala_y = eixo_y("mil_toneladas_china", "Thousand tonnes", (0.0, maior * 1.08))
    x = alt.X("dias_desde_1_set:Q", title="Days since September 1 (start of the cotton year)",
              scale=alt.Scale(domain=[0, DIAS_NO_ANO_ALGODOEIRO], nice=False),
              axis=alt.Axis(grid=False, values=list(range(0, DIAS_NO_ANO_ALGODOEIRO + 1, 30))))
    dica = [alt.Tooltip("ano_algodao:N", title="Cotton year"), alt.Tooltip("data_corte:T", title="Cut-off",
                                                                           format="%b %d, %Y"),
            alt.Tooltip("mil_toneladas_china:Q", title="Thousand tonnes", format=",.1f"),
            alt.Tooltip("dias_desde_1_set:Q", title="Days since Sep 1"), alt.Tooltip("origem:N", title="Source")]
    mostrados = pontos["ano_algodao"].isin(anos_mostrados)
    cor = alt.Color("ano_algodao:N", title="Cotton year (color)", legend=alt.Legend(
        **LEGENDA_EMBAIXO, values=[a for a in anos_na_ordem_das_cores if a in set(pontos.loc[mostrados, "ano_algodao"])]),
        scale=alt.Scale(domain=anos_na_ordem_das_cores, range=cores[:len(anos_na_ordem_das_cores)]))
    camadas = []
    if (~mostrados).any():
        camadas.append(alt.Chart(pontos[~mostrados]).mark_point(
            filled=True, size=TAMANHO_PONTO_FUNDO, color=cor_fundo, opacity=0.8).encode(x=x, y=y, tooltip=dica))
    if estimativa:
        linha = pd.DataFrame({"mil_toneladas_china": [estimativa[0]], "rotulo": [estimativa[1]]})
        y_ref = alt.Y("mil_toneladas_china:Q", scale=escala_y)
        camadas += [
            alt.Chart(linha).mark_rule(color=cor_texto, strokeWidth=LARGURA_LINHA_REFERENCIA,
                                       strokeDash=TRACO_REFERENCIA).encode(y=y_ref),
            alt.Chart(linha).mark_text(align="right", baseline="bottom", dy=-3, color=cor_texto).encode(
                y=y_ref, x=alt.value("width"), text="rotulo:N")]
    robo = pontos[mostrados & (pontos["origem"] == ORIGEM_ROBO)]
    if not robo.empty:
        camadas.append(alt.Chart(robo).mark_line(strokeWidth=LARGURA_LINHA_DESTACADA).encode(
            x=x, y=y, color=cor, detail="ano_algodao:N"))
    if mostrados.any():
        camadas.append(alt.Chart(pontos[mostrados]).mark_point(
            filled=True, size=TAMANHO_PONTO_INSPECAO, opacity=1).encode(x=x, y=y, color=cor, tooltip=dica))
    return finalizar_grafico_safra(camadas, titulo)
