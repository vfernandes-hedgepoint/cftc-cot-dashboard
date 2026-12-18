"""Gráfico dos dias de geada e de calor por safra (módulo Xinjiang). Recebe DataFrame e não sabe de onde veio
o dado. Sem cor fixa: a página lê as cores do tema (china_cotton_common/cores_tema.py) e passa para cá."""

import altair as alt
import pandas as pd

from xinjiang.analise_temperatura_xinjiang import SITUACAO_COMPLETA, SITUACAO_EM_ANDAMENTO
from xinjiang.camadas_safra_xinjiang import ALTURA_GRAFICO_SAFRA, LEGENDA_EMBAIXO, cor_por_ano, eixo_y

OPACIDADE_EM_ANDAMENTO = 0.45  # janela ainda aberta: a barra vai crescer, não é total da safra
ESPESSURA_TRACO_MEDIA = 2
CANTO_BARRA = 4
TAMANHO_ROTULO_VALOR = 11
DESLOCAMENTO_ROTULO_VALOR_PX = -4
SIMBOLO_TRACO_MEDIA = "M-1,-0.08L1,-0.08L1,0.08L-1,0.08Z"  # barra horizontal fina, como o traço da média


def grafico_geada_calor_anos(totais: pd.DataFrame, referencia: pd.DataFrame | None,
                             nomes_indicadores: dict[str, str], anos_na_ordem_das_cores: list[int],
                             anos_mostrados: list[int], cores: list[str], cor_texto: str,
                             dominio_y: tuple[float, float], titulo: str) -> alt.LayerChart:
    """Uma região: um grupo por contagem (`nomes_indicadores`, na ordem do eixo), uma barra por ano mostrado,
    na cor fixa do ano (a mesma dos outros gráficos). Traço na cor do texto = média de referência. Janela em
    andamento sai apagada; sem dado ou não começada sai sem barra, com "n/a" na base."""
    ordem = list(nomes_indicadores.values())
    dados = totais[totais["ano"].isin(anos_mostrados)].assign(
        nome=lambda d: d["indicador"].map(nomes_indicadores),
        situacao_texto=lambda d: d.apply(_situacao_em_texto, axis=1))
    if referencia is not None:
        dados = dados.merge(referencia[["indicador", "dias_media"]], on="indicador", how="left")
        # Só janela fechada: contagem parcial contra a média da safra inteira pareceria sempre abaixo da média.
        dados["dif"] = (dados["dias"] - dados["dias_media"]).where(dados["situacao"] == SITUACAO_COMPLETA)
    ordem_anos = [a for a in anos_na_ordem_das_cores if a in anos_mostrados]
    x = alt.X("nome:N", title=None, sort=ordem, axis=alt.Axis(labelAngle=0, labelFontSize=12))
    x_offset = alt.XOffset("ano:N", sort=ordem_anos, scale=alt.Scale(domain=ordem_anos))
    y, escala_y = eixo_y("dias", "Days (avg per point)", dominio_y)
    dica = [alt.Tooltip("ano:N", title="Season"), alt.Tooltip("nome:N", title="Indicator"),
            alt.Tooltip("dias:Q", title="Days (avg per point)", format=".1f"),
            alt.Tooltip("situacao_texto:N", title="Status"), alt.Tooltip("por_cidade:N", title="Days by point")]
    if referencia is not None:
        dica += [alt.Tooltip("dias_media:Q", title=f"Avg {_periodo(referencia)}", format=".1f"),
                 alt.Tooltip("dif:Q", title="vs avg", format="+.1f")]

    com_valor = dados[dados["dias"].notna()]
    base = alt.Chart(com_valor).encode(x=x, xOffset=x_offset)
    camadas = [
        base.mark_bar(cornerRadiusTopLeft=CANTO_BARRA, cornerRadiusTopRight=CANTO_BARRA).encode(
            y=y, color=cor_por_ano(anos_na_ordem_das_cores, anos_mostrados, cores),
            opacity=alt.condition(alt.datum.situacao == SITUACAO_EM_ANDAMENTO, alt.value(OPACIDADE_EM_ANDAMENTO),
                                  alt.value(1)),
            tooltip=dica),
    ]
    if referencia is not None and referencia["dias_media"].notna().any():
        media = referencia[referencia["dias_media"].notna()].assign(
            nome=lambda d: d["indicador"].map(nomes_indicadores))
        # Traço largo sobre o grupo todo (sem xOffset): a média vale para todos os anos do grupo. Fica entre as
        # barras e os rótulos: por cima das barras para não sumir, por baixo dos números para não cortá-los
        # (screenshot de 25/11/2026).
        # Legenda própria do traço ("Avg 2021–2025"), ao lado da dos anos, para não depender do rodapé (pedido
        # do Rocco, 27/11/2026). O canal opacity (fixo em 1) só serve para criar a legenda. Com strokeDash, o
        # mark_tick ganhava o texto da legenda, mas sem símbolo (screenshot de 27/11/2026). O símbolo é uma
        # barra fina preenchida, como o traço.
        rotulo_media = f"Avg {_periodo(referencia)}"
        # Com título: sem ele (ou com " ", que o tema do Streamlit não desenha), a entrada subia para a linha
        # do "Year (color)" (screenshot de 27/11/2026).
        legenda_media = alt.Opacity("rotulo_media:N", title="Reference", legend=alt.Legend(
            **LEGENDA_EMBAIXO, symbolType=SIMBOLO_TRACO_MEDIA, symbolSize=600, symbolFillColor=cor_texto,
            symbolStrokeWidth=0, symbolOpacity=1), scale=alt.Scale(domain=[rotulo_media], range=[1]))
        camadas.append(alt.Chart(media.assign(rotulo_media=rotulo_media)).mark_tick(
            color=cor_texto, thickness=ESPESSURA_TRACO_MEDIA).encode(
            x=x, y=alt.Y("dias_media:Q", scale=escala_y), opacity=legenda_media,
            tooltip=[alt.Tooltip("nome:N", title="Indicator"),
                     alt.Tooltip("dias_media:Q", title=f"Avg {_periodo(referencia)}", format=".1f")]))
    camadas.append(base.mark_text(dy=DESLOCAMENTO_ROTULO_VALOR_PX, baseline="bottom", color=cor_texto,
                                  fontSize=TAMANHO_ROTULO_VALOR).encode(
        y=y, text=alt.Text("dias:Q", format=".1f"), tooltip=dica))
    sem_valor = dados[dados["dias"].isna()]
    if not sem_valor.empty:
        camadas.append(alt.Chart(sem_valor.assign(zero=0.0, rotulo="n/a")).mark_text(
            baseline="bottom", dy=DESLOCAMENTO_ROTULO_VALOR_PX, color=cor_texto).encode(
            x=x, xOffset=x_offset, y=alt.Y("zero:Q", scale=escala_y), text="rotulo:N",
            tooltip=dica[:2] + dica[3:4]))
    return alt.layer(*camadas).properties(height=ALTURA_GRAFICO_SAFRA, title=alt.Title(titulo, anchor="start"))


def _periodo(referencia: pd.DataFrame) -> str:
    return referencia["anos_referencia"].iloc[0].replace("-", "–")


def _situacao_em_texto(linha: pd.Series) -> str:
    if linha["situacao"] == SITUACAO_EM_ANDAMENTO:
        return f"to date (through {linha['ate']:%b %d})"
    return linha["situacao"]
