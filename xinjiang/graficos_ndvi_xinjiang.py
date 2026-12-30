"""Gráfico do NDVI da safra nas áreas de algodão de Xinjiang (módulo Xinjiang). Recebe DataFrame e não sabe de
onde veio o dado. Sem cor fixa: a página lê as cores do tema (china_cotton_common/cores_tema.py) e passa para cá."""

import altair as alt
import pandas as pd

from xinjiang.camadas_safra_xinjiang import (LARGURA_LINHA_DESTACADA, TEXTO_NA_DICA, camada_fundo,
                                                     camadas_hover, camadas_media_referencia, cor_por_ano,
                                                     eixo_x_safra, eixo_y, finalizar_grafico_safra)

TAMANHO_PONTO_COMPOSICAO = 28  # um ponto por composição: deixa ver o passo de 8 dias
AVISO_NRT_NA_DICA = " (NRT, provisional)"


def grafico_ndvi_anos(ndvi: pd.DataFrame, referencia: pd.DataFrame | None, anos_na_ordem_das_cores: list[int],
                      anos_mostrados: list[int], cores: list[str], cor_fundo: str, cor_texto: str,
                      dominio_y: tuple[float, float], dominio_x: tuple[pd.Timestamp, pd.Timestamp],
                      titulo: str) -> alt.LayerChart:
    """NDVI de cada composição de 8 dias da safra, por ano mostrado, na cor fixa do ano (a mesma dos gráficos
    de temperatura), com um ponto por composição; os anos não mostrados, finos em `cor_fundo`, atrás; e a média
    de referência tracejada na cor do texto. `referencia` None = média indisponível: o gráfico sai sem ela e a
    página avisa. `ndvi` vem de `ndvi_safra_sazonal` (com `data_no_eixo`)."""
    x = eixo_x_safra(dominio_x)
    y, escala_y = eixo_y("ndvi", "NDVI", dominio_y)
    mostrados = ndvi["ano"].isin(anos_mostrados)
    camadas = camada_fundo(ndvi[~mostrados], "ndvi", ["ano:N"], x, y, cor_fundo)

    camadas_media, rotulo_media = camadas_media_referencia(referencia, "ndvi_media", x, escala_y, cor_texto)
    camadas += camadas_media

    cor = cor_por_ano(anos_na_ordem_das_cores, anos_mostrados, cores)
    linhas = alt.Chart(ndvi[mostrados & ndvi["ndvi"].notna()]).encode(x=x, y=y, color=cor, detail="ano:N")
    camadas.append(linhas.mark_line(strokeWidth=LARGURA_LINHA_DESTACADA, invalid="break-paths-filter-domains"))
    camadas.append(linhas.mark_point(filled=True, size=TAMANHO_PONTO_COMPOSICAO, opacity=1))

    camadas += camadas_hover(*_tabela_da_dica(ndvi[mostrados], referencia, anos_na_ordem_das_cores, rotulo_media),
                             x, escala_y, ".3f", cor_fundo)
    return finalizar_grafico_safra(camadas, titulo)


def _tabela_da_dica(mostrados: pd.DataFrame, referencia: pd.DataFrame | None, anos_na_ordem_das_cores: list[int],
                    rotulo_media: str | None) -> tuple[pd.DataFrame, list[tuple]]:
    """Uma linha por composição: NDVI de cada ano mostrado (mais novo primeiro), a média, a diferença de cada ano
    contra ela e o período real de cada ano (em ano bissexto começa um dia antes), marcando a composição NRT."""
    periodo = (mostrados["data_inicio"].dt.strftime("%b %d") + "–" + mostrados["data_fim"].dt.strftime("%b %d")
               + mostrados["origem_glam"].eq("NRT").map({True: AVISO_NRT_NA_DICA, False: ""}))
    com_periodo = mostrados.assign(periodo=periodo, sufixo=mostrados["ano"].astype(str))
    largo = com_periodo.pivot_table(index="data_no_eixo", columns="sufixo", values="ndvi").add_prefix("ndvi_")
    periodos = com_periodo.pivot(index="data_no_eixo", columns="sufixo", values="periodo").add_prefix("periodo_")
    largo = largo.join(periodos, how="outer").reset_index()
    anos = [a for a in anos_na_ordem_das_cores if f"ndvi_{a}" in largo.columns]
    colunas_y = [(f"ndvi_{a}", f"{a} NDVI") for a in anos]
    if rotulo_media:
        largo = largo.merge(referencia[["data_no_eixo", "ndvi_media"]], on="data_no_eixo", how="left")
        colunas_y.append(("ndvi_media", rotulo_media))
        for ano in anos:
            largo[f"dif_{ano}"] = largo[f"ndvi_{ano}"] - largo["ndvi_media"]
            colunas_y.append((f"dif_{ano}", f"{ano} vs avg", "+.3f"))
    colunas_y += [(f"periodo_{a}", f"{a} composite", TEXTO_NA_DICA) for a in anos]
    return largo, colunas_y
