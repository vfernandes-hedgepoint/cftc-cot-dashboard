"""Peças comuns aos gráficos da safra de Xinjiang (Tmin/Tmax e GDD): eixo do calendário da safra, anos em
cinza ao fundo, régua do mouse e cor fixa por ano. Recebem DataFrame e cores; não sabem de onde veio o dado."""

import altair as alt
import pandas as pd

LARGURA_LINHA_DESTACADA = 2
LARGURA_LINHA_FUNDO = 1
OPACIDADE_LINHA_FUNDO = 0.45
ALTURA_GRAFICO_SAFRA = 320
DESLOCAMENTO_TITULO_EIXO_Y = -36  # px à esquerda do eixo: começa sobre os números ("2,500"), não depois deles


# Legendas embaixo, na horizontal, nos três gráficos (pedido do Rocco, 01/12/2026): em cima, a legenda dividia
# o espaço com o título do eixo y e o "Days (avg per point)" saía embolado com ela. O título do eixo fica sozinho
# em cima.
LEGENDA_EMBAIXO = {"orient": "bottom", "direction": "horizontal", "titleOrient": "left", "titleAnchor": "middle"}


TRACO_REFERENCIA = [4, 3]
LARGURA_LINHA_REFERENCIA = 1.5
TEXTO_NA_DICA = "texto"  # formato em `colunas_y` de `camadas_hover` para coluna de texto (ex.: período)


def eixo_x_safra(dominio: tuple[pd.Timestamp, pd.Timestamp] | None = None) -> alt.X:
    # Todos os anos já vêm levados para o mesmo calendário (`data_no_eixo`): o eixo mostra só os meses.
    # `dominio` fixa o eixo em 1/abr-31/out quando os dados não cobrem a safra inteira (NDVI: composições de
    # 7/abr a 24/out), para os meses ficarem alinhados com os gráficos de temperatura.
    escala = alt.Undefined if dominio is None else alt.Scale(domain=[_data_altair(d) for d in dominio])
    return alt.X("data_no_eixo:T", title=None, scale=escala,
                 axis=alt.Axis(format="%b", tickCount="month", grid=False))


def _data_altair(data: pd.Timestamp) -> alt.DateTime:
    return alt.DateTime(year=data.year, month=data.month, date=data.day)


def eixo_y(coluna: str, titulo: str, dominio_y: tuple[float, float]) -> tuple[alt.Y, alt.Scale]:
    """`dominio_y` vem de fora para Sul e Norte usarem a mesma escala, lado a lado."""
    escala_y = alt.Scale(domain=list(dominio_y), nice=False)
    # Título na horizontal, acima dos números e alinhado à esquerda: alinhado à direita, um título comprido
    # ("GDD (°C·days)") empurrava a área do gráfico para a direita (screenshot de 25/11/2026).
    y = alt.Y(f"{coluna}:Q", title=titulo, scale=escala_y,
              axis=alt.Axis(titleAngle=0, titleAlign="left", titleX=DESLOCAMENTO_TITULO_EIXO_Y, titleY=-12))
    return y, escala_y


def cor_por_ano(anos_na_ordem_das_cores: list[int], anos_mostrados: list[int], cores: list[str],
                titulo: str = "Year (color)") -> alt.Color:
    """Cor fixa por ano (mais novo primeiro, na ordem da paleta): tirar um ano da seleção não repinta os
    outros, e o ano tem a mesma cor em todos os gráficos e nos dois modos. A legenda só lista os mostrados."""
    return alt.Color("ano:N", title=titulo, legend=alt.Legend(
        **LEGENDA_EMBAIXO, values=[a for a in anos_na_ordem_das_cores if a in anos_mostrados]),
        scale=alt.Scale(domain=anos_na_ordem_das_cores, range=cores[:len(anos_na_ordem_das_cores)]))


def camada_fundo(fundo: pd.DataFrame, coluna: str, detalhe: list[str], x: alt.X, y: alt.Y,
                 cor_fundo: str) -> list[alt.Chart]:
    """Os anos não mostrados, finos e em cinza, atrás."""
    fundo = fundo[fundo[coluna].notna()]
    if fundo.empty:
        return []
    return [alt.Chart(fundo).mark_line(
        color=cor_fundo, strokeWidth=LARGURA_LINHA_FUNDO, opacity=OPACIDADE_LINHA_FUNDO,
    ).encode(x=x, y=y, detail=detalhe)]


def camadas_media_referencia(referencia: pd.DataFrame | None, coluna: str, x: alt.X, escala_y: alt.Scale,
                             cor_texto: str) -> tuple[list[alt.Chart], str | None]:
    """A média de referência tracejada na cor do texto, com rótulo direto no fim ("Avg 2021–2025"). Devolve as
    camadas e o rótulo; sem média (None ou toda vazia), nenhuma camada e rótulo None."""
    if referencia is None or not referencia[coluna].notna().any():
        return [], None
    rotulo_media = f"Avg {referencia['anos_referencia'].iloc[0].replace('-', '–')}"
    y_media = alt.Y(f"{coluna}:Q", scale=escala_y)
    camadas = [alt.Chart(referencia).mark_line(
        color=cor_texto, strokeWidth=LARGURA_LINHA_REFERENCIA, strokeDash=TRACO_REFERENCIA,
        invalid="break-paths-filter-domains").encode(x=x, y=y_media)]
    # Rótulo direto no fim da média: identifica a linha sem depender da cor.
    ultimo = referencia[referencia[coluna].notna()].sort_values("data_no_eixo").tail(1)
    camadas.append(alt.Chart(ultimo.assign(rotulo=rotulo_media)).mark_text(
        align="left", dx=6, color=cor_texto).encode(x=x, y=y_media, text="rotulo:N"))
    return camadas, rotulo_media


def camadas_hover(largo: pd.DataFrame, colunas_y: list[tuple], x: alt.X, escala_y: alt.Scale,
                  formato_numero: str, cor_regua: str) -> list[alt.Chart]:
    """Alvo invisível e régua vertical no dia mais perto do ponteiro. `colunas_y` = [(coluna, título)] ou
    [(coluna, título, formato)] quando a coluna pede outro formato (ex.: diferença com sinal; `TEXTO_NA_DICA`
    para coluna de texto). A primeira coluna tem de ser numérica: é a altura do alvo invisível."""
    if largo.empty or not colunas_y:
        return []
    # encodings=["x"]: o dia mais perto na horizontal, não importa a altura do ponteiro.
    perto = alt.selection_point(nearest=True, on="pointerover", encodings=["x"], empty=False, clear="pointerout")
    dica = [alt.Tooltip("data_no_eixo:T", title="Date", format="%b %d"),
            *[alt.Tooltip(f"{coluna}:N", title=titulo) if formato == [TEXTO_NA_DICA]
              else alt.Tooltip(f"{coluna}:Q", title=titulo, format=(formato[0] if formato else formato_numero))
              for coluna, titulo, *formato in colunas_y]]
    base = alt.Chart(largo).encode(x=x)
    return [
        base.mark_point(opacity=0, size=200).encode(
            y=alt.Y(f"{colunas_y[0][0]}:Q", scale=escala_y), tooltip=dica).add_params(perto),
        base.mark_rule(color=cor_regua, strokeWidth=1).encode(
            opacity=alt.condition(perto, alt.value(1), alt.value(0)), tooltip=dica),
    ]


def finalizar_grafico_safra(camadas: list, titulo: str) -> alt.LayerChart:
    # Sem `padding` explícito: com ele, o gráfico parava em ~300 px em vez de ocupar a coluna (screenshot de
    # 25/11/2026), mesmo com width="container".
    return alt.layer(*camadas).properties(height=ALTURA_GRAFICO_SAFRA, title=alt.Title(titulo, anchor="start"))
