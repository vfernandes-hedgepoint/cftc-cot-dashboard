"""Gráfico da neve do inverno na cabeceira de um rio de Xinjiang (módulo Xinjiang). Recebe DataFrame e não sabe de
onde veio o dado. Sem cor fixa: a página lê as cores do tema (china_cotton_common/cores_tema.py) e passa para cá."""

import altair as alt
import pandas as pd

from xinjiang.camadas_safra_xinjiang import (LARGURA_LINHA_DESTACADA, camada_fundo, camadas_hover,
                                                     camadas_media_referencia, cor_por_ano, eixo_x_safra, eixo_y,
                                                     finalizar_grafico_safra)

LARGURA_LINHA_EM_ANDAMENTO = 2.5
ROTULO_EM_ANDAMENTO = "{ano} season (in progress)"
TITULO_LEGENDA_NEVE = "Season fed (color)"


def grafico_neve_anos(sazonal: pd.DataFrame, referencia: pd.DataFrame | None, anos_na_ordem_das_cores: list[int],
                      anos_mostrados: list[int], ano_em_andamento: int | None, cores: list[str], cor_fundo: str,
                      cor_texto: str, dominio_y: tuple[float, float],
                      dominio_x: tuple[pd.Timestamp, pd.Timestamp], titulo: str) -> alt.LayerChart:
    """Neve diária do inverno de um rio, por safra mostrada, na cor fixa do ano (a mesma dos outros gráficos); o
    inverno em andamento (a safra seguinte, ainda fora do seletor) em linha cheia na cor do texto, com rótulo
    direto; os outros invernos finos em `cor_fundo`, atrás; e a média de referência tracejada. `sazonal` vem de
    `neve_inverno_sazonal`, já só do rio; `referencia` None = média indisponível (a página avisa)."""
    x = eixo_x_safra(dominio_x)
    y, escala_y = eixo_y("neve_cm", "Snow depth (cm)", dominio_y)
    com_linha = anos_mostrados + ([ano_em_andamento] if ano_em_andamento else [])
    mostrados = sazonal["ano"].isin(anos_mostrados)
    camadas = camada_fundo(sazonal[~sazonal["ano"].isin(com_linha)], "neve_cm", ["ano:N"], x, y, cor_fundo)

    camadas_media, rotulo_media = camadas_media_referencia(referencia, "neve_cm_media", x, escala_y, cor_texto)
    camadas += camadas_media

    if ano_em_andamento:
        camadas += _camadas_em_andamento(sazonal[sazonal["ano"] == ano_em_andamento], ano_em_andamento, x, y,
                                         cor_texto)
    cor = cor_por_ano(anos_na_ordem_das_cores, anos_mostrados, cores, TITULO_LEGENDA_NEVE)
    # Sem filtrar os vazios: dia sem valor no meio quebra a linha (filtrar ligaria os vizinhos, uma interpolação).
    camadas.append(alt.Chart(sazonal[mostrados]).mark_line(
        strokeWidth=LARGURA_LINHA_DESTACADA, invalid="break-paths-filter-domains").encode(
        x=x, y=y, color=cor, detail="ano:N"))

    largo, colunas_y = _tabela_da_dica(sazonal[sazonal["ano"].isin(com_linha)], referencia, com_linha,
                                       rotulo_media)
    camadas += camadas_hover(largo, colunas_y, x, escala_y, ".1f", cor_fundo)
    return finalizar_grafico_safra(camadas, titulo)


def _camadas_em_andamento(do_ano: pd.DataFrame, ano: int, x: alt.X, y: alt.Y, cor_texto: str) -> list[alt.Chart]:
    com_valor = do_ano[do_ano["neve_cm"].notna()]
    if com_valor.empty:
        return []
    rotulo = ROTULO_EM_ANDAMENTO.format(ano=ano)
    ultimo = com_valor.sort_values("data_no_eixo").tail(1).assign(rotulo=rotulo)
    return [
        alt.Chart(do_ano).mark_line(color=cor_texto, strokeWidth=LARGURA_LINHA_EM_ANDAMENTO,
                                       invalid="break-paths-filter-domains").encode(x=x, y=y),
        # Rótulo direto no último dia: identifica a linha sem legenda (a cor do texto não está na legenda).
        alt.Chart(ultimo).mark_text(align="left", dx=6, color=cor_texto, fontWeight="bold").encode(
            x=x, y=y, text="rotulo:N"),
    ]


def _tabela_da_dica(com_linha: pd.DataFrame, referencia: pd.DataFrame | None, anos: list[int],
                    rotulo_media: str | None) -> tuple[pd.DataFrame, list[tuple]]:
    """Uma linha por dia do eixo: a neve de cada inverno com linha (mais novo primeiro), a média e a diferença de
    cada inverno contra ela."""
    largo = com_linha.pivot_table(index="data_no_eixo", columns="ano", values="neve_cm", dropna=False)
    largo.columns = [f"neve_{a}" for a in largo.columns]
    largo = largo.reset_index()
    ordem = [a for a in sorted(anos, reverse=True) if f"neve_{a}" in largo.columns]
    colunas_y = [(f"neve_{a}", f"{a} season, cm") for a in ordem]
    if rotulo_media:
        largo = largo.merge(referencia[["data_no_eixo", "neve_cm_media"]], on="data_no_eixo", how="left")
        colunas_y.append(("neve_cm_media", f"{rotulo_media}, cm"))
        for ano in ordem:
            largo[f"dif_{ano}"] = largo[f"neve_{ano}"] - largo["neve_cm_media"]
            colunas_y.append((f"dif_{ano}", f"{ano} vs avg, cm", "+.1f"))
    return largo, colunas_y
