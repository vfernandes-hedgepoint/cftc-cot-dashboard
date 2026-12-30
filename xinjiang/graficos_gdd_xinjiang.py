"""Gráfico do GDD acumulado da safra (módulo Xinjiang). Recebe DataFrame e não sabe de onde veio o dado.
Sem cor fixa: a página lê as cores do tema (china_cotton_common/cores_tema.py) e passa para cá."""

import altair as alt
import pandas as pd

from xinjiang.camadas_safra_xinjiang import (LARGURA_LINHA_DESTACADA, camada_fundo, camadas_hover,
                                                     camadas_media_referencia, cor_por_ano, eixo_x_safra, eixo_y,
                                                     finalizar_grafico_safra)


def grafico_gdd_anos(gdd: pd.DataFrame, referencia: pd.DataFrame | None, anos_na_ordem_das_cores: list[int],
                     anos_mostrados: list[int], cores: list[str], cor_fundo: str, cor_texto: str,
                     dominio_y: tuple[float, float], titulo: str) -> alt.LayerChart:
    """Uma região: GDD acumulado desde 1/abr de cada ano mostrado, na cor fixa do ano (a mesma do gráfico de
    Tmin/Tmax); os anos não mostrados, finos em `cor_fundo`, atrás; e a média de referência tracejada na cor
    do texto, com rótulo direto. `referencia` None = média indisponível: o gráfico sai sem ela e a página avisa.
    """
    x = eixo_x_safra()
    y, escala_y = eixo_y("gdd_acumulado", "GDD (°C·days)", dominio_y)
    mostrados = gdd["ano"].isin(anos_mostrados)
    camadas = camada_fundo(gdd[~mostrados], "gdd_acumulado", ["ano:N"], x, y, cor_fundo)

    # Média tracejada com rótulo direto (camada comum com o gráfico de NDVI).
    camadas_media, rotulo_media = camadas_media_referencia(referencia, "gdd_media", x, escala_y, cor_texto)
    camadas += camadas_media

    camadas.append(alt.Chart(gdd[mostrados]).mark_line(
        strokeWidth=LARGURA_LINHA_DESTACADA, invalid="break-paths-filter-domains",
    ).encode(x=x, y=y, color=cor_por_ano(anos_na_ordem_das_cores, anos_mostrados, cores), detail="ano:N"))

    # Hover: GDD de cada ano mostrado (mais novo primeiro), a média e a diferença de cada ano contra ela.
    largo = (gdd[mostrados].assign(coluna=lambda d: "gdd_" + d["ano"].astype(str))
             .pivot_table(index="data_no_eixo", columns="coluna", values="gdd_acumulado").reset_index())
    anos_em_ordem = [a for a in anos_na_ordem_das_cores if a in anos_mostrados and f"gdd_{a}" in largo.columns]
    colunas_y = [(f"gdd_{a}", f"{a} GDD") for a in anos_em_ordem]
    if rotulo_media:
        largo = largo.merge(referencia[["data_no_eixo", "gdd_media"]], on="data_no_eixo", how="left")
        colunas_y.append(("gdd_media", rotulo_media))
        for ano in anos_em_ordem:
            largo[f"dif_{ano}"] = largo[f"gdd_{ano}"] - largo["gdd_media"]
            colunas_y.append((f"dif_{ano}", f"{ano} vs avg", "+,.0f"))
    camadas += camadas_hover(largo, colunas_y, x, escala_y, ",.0f", cor_fundo)
    return finalizar_grafico_safra(camadas, titulo)
