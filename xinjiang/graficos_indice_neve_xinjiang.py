"""Gráfico do índice da neve de uma região de Xinjiang (% da média de 5 invernos, média dos rios). Recebe DataFrame
e não sabe de onde veio o dado. Sem cor fixa: a página lê as cores do tema e passa para cá."""

import altair as alt
import pandas as pd

from xinjiang.camadas_safra_xinjiang import (LARGURA_LINHA_DESTACADA, LARGURA_LINHA_REFERENCIA,
                                                     TRACO_REFERENCIA, camada_fundo, camadas_hover, cor_por_ano,
                                                     eixo_x_safra, eixo_y, finalizar_grafico_safra)
from xinjiang.graficos_neve_xinjiang import (LARGURA_LINHA_EM_ANDAMENTO, ROTULO_EM_ANDAMENTO,
                                                     TITULO_LEGENDA_NEVE)

NORMAL_PCT = 100.0


def grafico_indice_neve_anos(por_regiao: pd.DataFrame, anos_na_ordem_das_cores: list[int], anos_mostrados: list[int],
                             ano_em_andamento: int | None, cores: list[str], cor_fundo: str, cor_texto: str,
                             dominio_y: tuple[float, float], dominio_x: tuple[pd.Timestamp, pd.Timestamp],
                             titulo: str, rotulo_media: str) -> alt.LayerChart:
    """Índice diário de uma região, por inverno: os mostrados na cor fixa do ano, o em andamento em linha cheia
    na cor do texto, os outros finos em `cor_fundo`, atrás. A linha tracejada dos 100% é a média de referência.
    Dia sem índice (média abaixo do piso em algum rio) quebra a linha: nunca liga os vizinhos."""
    x = eixo_x_safra(dominio_x)
    y, escala_y = eixo_y("pct_do_normal", "% of normal", dominio_y)
    com_linha = anos_mostrados + ([ano_em_andamento] if ano_em_andamento else [])
    camadas = camada_fundo(por_regiao[~por_regiao["ano"].isin(com_linha)], "pct_do_normal", ["ano:N"], x, y,
                           cor_fundo)
    normal = pd.DataFrame({"pct": [NORMAL_PCT], "rotulo": [f"100% = {rotulo_media}"]})
    camadas.append(alt.Chart(normal).mark_rule(color=cor_texto, strokeWidth=LARGURA_LINHA_REFERENCIA,
                                               strokeDash=TRACO_REFERENCIA).encode(y=alt.Y("pct:Q", scale=escala_y)))
    camadas.append(alt.Chart(normal).mark_text(align="right", baseline="bottom", dy=-3, color=cor_texto).encode(
        # No canto direito, em cima da linha: não disputa espaço com o começo do inverno, à esquerda.
        y=alt.Y("pct:Q", scale=escala_y), x=alt.value("width"), text="rotulo:N"))
    if ano_em_andamento:
        camadas += _camadas_em_andamento(por_regiao[por_regiao["ano"] == ano_em_andamento], ano_em_andamento, x, y,
                                         cor_texto)
    cor = cor_por_ano(anos_na_ordem_das_cores, anos_mostrados, cores, TITULO_LEGENDA_NEVE)
    camadas.append(alt.Chart(por_regiao[por_regiao["ano"].isin(anos_mostrados)]).mark_line(
        strokeWidth=LARGURA_LINHA_DESTACADA, invalid="break-paths-filter-domains").encode(
        x=x, y=y, color=cor, detail="ano:N"))
    largo = por_regiao[por_regiao["ano"].isin(com_linha)].pivot_table(
        index="data_no_eixo", columns="ano", values="pct_do_normal", dropna=False)
    ordem = [a for a in sorted(com_linha, reverse=True) if a in largo.columns]
    largo = largo[ordem]
    largo.columns = [f"pct_{a}" for a in ordem]
    colunas_y = [(f"pct_{a}", f"{a} season, % of normal") for a in ordem]
    camadas += camadas_hover(largo.reset_index(), colunas_y, x, escala_y, ".0f", cor_fundo)
    return finalizar_grafico_safra(camadas, titulo)


def _camadas_em_andamento(do_ano: pd.DataFrame, ano: int, x: alt.X, y: alt.Y, cor_texto: str) -> list[alt.Chart]:
    com_valor = do_ano[do_ano["pct_do_normal"].notna()]
    if com_valor.empty:
        return []
    ultimo = com_valor.sort_values("data_no_eixo").tail(1).assign(rotulo=ROTULO_EM_ANDAMENTO.format(ano=ano))
    return [
        alt.Chart(do_ano).mark_line(color=cor_texto, strokeWidth=LARGURA_LINHA_EM_ANDAMENTO,
                                    invalid="break-paths-filter-domains").encode(x=x, y=y),
        alt.Chart(ultimo).mark_text(align="left", dx=6, color=cor_texto, fontWeight="bold").encode(
            x=x, y=y, text="rotulo:N"),
    ]
