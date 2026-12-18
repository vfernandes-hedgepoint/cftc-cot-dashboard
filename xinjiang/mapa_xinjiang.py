"""Mapa simples do topo da página: contorno de Xinjiang, limites das prefeituras, a área disputada de Aksai
Chin, os rios, os pontos de temperatura, por região, e os pontos de neve nas cabeceiras. Recebe o contorno
(GeoJSON Feature), as prefeituras (FeatureCollection ou None), Aksai Chin (Feature ou None), os rios
(FeatureCollection ou None), os pontos (DataFrames) e as cores; não sabe de onde veio o dado."""

import altair as alt
import pandas as pd

from xinjiang.arquivo_contorno_xinjiang import aneis_externos
from xinjiang.espessura_rios_xinjiang import rios_com_espessura

ALTURA_MAPA_XINJIANG = 460
OPACIDADE_PREENCHIMENTO_XINJIANG = 0.18
OPACIDADE_BORDA_XINJIANG = 0.55  # borda na cor de texto: em cinza, sumia no fundo escuro (screenshot 25/11/2026)
# Limites das prefeituras mais apagados que o contorno: são referência, não o assunto do mapa.
OPACIDADE_BORDA_PREFEITURA, LARGURA_BORDA_PREFEITURA = 0.3, 0.7
TAMANHO_PONTO_MAPA = 90
DESLOCAMENTO_ROTULO_CIDADE_PX = 12  # acima do ponto (abaixo, quando há vizinho perto a oeste)
# Vizinho a oeste mais perto que isto (graus): o rótulo desce. Wusu e Shihezi ficam a 1,4° e os nomes se
# sobrepunham ("WusShihezi", screenshot 25/11/2026).
VIZINHO_PERTO_LONGITUDE_GRAUS, VIZINHO_PERTO_LATITUDE_GRAUS = 2.0, 1.0
# Rótulo da região a esta distância do centro dos seus pontos: o Sul abaixo (bacia do Tarim fica ao sul da
# linha Kashgar-Aksu-Korla), o Norte acima (bacia do Junggar fica ao norte de Bole-Wusu-Shihezi).
DESLOCAMENTO_ROTULO_REGIAO_PX = {"South (Tarim)": 34, "North (Junggar)": -52}  # -34 encostava em "Bole"
TAMANHO_ROTULO_REGIAO = 14
# Área disputada: o mesmo cinza neutro do tema, mais opaco que as prefeituras para não parecer mais uma delas, e
# borda tracejada, a convenção de fronteira disputada (pedido do Rocco, 01/12/2026: sem juntar com Hotan).
OPACIDADE_AREA_DISPUTADA, TRACEJADO_AREA_DISPUTADA = 0.55, [3, 2]
TAMANHO_ROTULO_AREA_DISPUTADA = 10
DESLOCAMENTO_ROTULO_AREA_DISPUTADA_PX = 4  # abaixo da ponta sul da área
ROTULO_AREA_DISPUTADA = "{nome} (disputed)"
# Rios: linha fina na cor "água" do tema (azul, pedido do Rocco em 15/12/2026; antes, a cor do texto), abaixo
# dos pontos. Pontos de neve: triângulo vazado, para não confundir com
# os pontos de temperatura (círculos cheios na cor da região).
# Mais forte que as divisas das prefeituras (0,3 e 0,7): na conferência de 07/12/2026, com 0,6 e 1,1, os rios
# se confundiam com elas.
# A largura de cada rio sai de espessura_rios_xinjiang.py (três grupos, decisão de 15/12/2026).
OPACIDADE_RIO = 0.9
# Sem nome ao lado do triângulo: no mapa pequeno, "Kaxgar" caía sobre "Kashgar" e "Manas" sobre "Shihezi", e
# o nome do Kuytun sumia (screenshot de 07/12/2026). O rio fica no mouse.
TAMANHO_PONTO_NEVE = 70


def centro_dos_pontos_por_regiao(pontos: pd.DataFrame) -> pd.DataFrame:
    """Média simples de latitude e longitude dos pontos de cada região: onde vai o nome da região."""
    return pontos.groupby("regiao", as_index=False)[["latitude", "longitude"]].mean()


def rotulo_abaixo_do_ponto(pontos: pd.DataFrame) -> pd.Series:
    """True para o ponto que tem outro ponto perto, logo a oeste: o nome dele vai abaixo, o do vizinho acima."""
    def tem_vizinho_a_oeste(ponto) -> bool:
        a_oeste = pontos["longitude"] < ponto["longitude"]
        perto = ((ponto["longitude"] - pontos["longitude"] < VIZINHO_PERTO_LONGITUDE_GRAUS)
                 & ((pontos["latitude"] - ponto["latitude"]).abs() < VIZINHO_PERTO_LATITUDE_GRAUS))
        return bool((a_oeste & perto).any())
    return pontos.apply(tem_vizinho_a_oeste, axis=1)


def camadas_fundo_do_mapa(contorno: dict, prefeituras: dict | None, area_disputada: dict | None,
                          cor_contorno: str, cor_texto: str) -> list[alt.Chart]:
    """Prefeituras (se houver) preenchidas e com o nome no mouse; Aksai Chin (se houver) à parte, em cinza; o
    contorno por cima, só a borda. Sem prefeituras, o contorno leva o preenchimento."""
    camadas = []
    if prefeituras is not None:
        camadas.append(alt.Chart(alt.Data(values=prefeituras["features"])).mark_geoshape(
            fill=cor_contorno, fillOpacity=OPACIDADE_PREENCHIMENTO_XINJIANG, stroke=cor_texto,
            strokeOpacity=OPACIDADE_BORDA_PREFEITURA, strokeWidth=LARGURA_BORDA_PREFEITURA).encode(tooltip=[
                alt.Tooltip("properties.prefeitura:N", title="Prefecture"),
                alt.Tooltip("properties.prefeitura_zh:N", title="Chinese name")]))
    if area_disputada is not None:
        camadas += camadas_area_disputada(area_disputada, cor_contorno, cor_texto)
    camadas.append(alt.Chart(alt.Data(values=[contorno])).mark_geoshape(
        fill=cor_contorno if prefeituras is None else None, fillOpacity=OPACIDADE_PREENCHIMENTO_XINJIANG,
        stroke=cor_texto, strokeOpacity=OPACIDADE_BORDA_XINJIANG, strokeWidth=1.2))
    return camadas


def camadas_area_disputada(area: dict, cor_contorno: str, cor_texto: str) -> list[alt.Chart]:
    propriedades = area["properties"]
    rotulo = ROTULO_AREA_DISPUTADA.format(nome=propriedades["nome"])
    dica = [alt.Tooltip("rotulo:N", title="Area"), alt.Tooltip("situacao:N", title="Status")]
    feature = {**area, "rotulo": rotulo, "situacao": propriedades["situacao"]}
    preenchimento = alt.Chart(alt.Data(values=[feature])).mark_geoshape(
        fill=cor_contorno, fillOpacity=OPACIDADE_AREA_DISPUTADA, stroke=cor_texto,
        strokeOpacity=OPACIDADE_BORDA_PREFEITURA, strokeWidth=LARGURA_BORDA_PREFEITURA,
        strokeDash=TRACEJADO_AREA_DISPUTADA).encode(tooltip=dica)
    # Rótulo logo abaixo da ponta sul, fora do mapa, numa linha: dentro da área (~2,5° de largura), mesmo em duas
    # linhas, o nome passava por cima das bordas do contorno e de Hotan (screenshot de 01/12/2026).
    ponta_sul = min(latitude for anel in aneis_externos(area["geometry"]) for _, latitude in anel)
    nome = alt.Chart(pd.DataFrame([{"longitude": propriedades["longitude_rotulo"], "latitude": ponta_sul,
                                    "rotulo": rotulo, "situacao": propriedades["situacao"]}])).mark_text(
        color=cor_texto, fontSize=TAMANHO_ROTULO_AREA_DISPUTADA, baseline="top",
        dy=DESLOCAMENTO_ROTULO_AREA_DISPUTADA_PX).encode(
        longitude="longitude:Q", latitude="latitude:Q", text="rotulo:N", tooltip=dica)
    return [preenchimento, nome]


def camadas_rios_e_neve(rios: dict | None, pontos_neve: pd.DataFrame | None, cor_texto: str,
                        cor_rios: str) -> list[alt.Chart]:
    """Rios (se houver), na `cor_rios`, e pontos de neve (se houver), com o nome no mouse."""
    camadas = []
    if rios is not None:
        # scale=None: o valor do campo já é a largura em pixels.
        camadas.append(alt.Chart(alt.Data(values=rios_com_espessura(rios)["features"])).mark_geoshape(
            filled=False, stroke=cor_rios, strokeOpacity=OPACIDADE_RIO).encode(
            strokeWidth=alt.StrokeWidth("properties.largura:Q", scale=None, legend=None), tooltip=[
                alt.Tooltip("properties.nome:N", title="River"), alt.Tooltip("properties.nome_zh:N", title="Chinese name"),
                alt.Tooltip("properties.grupo:N", title="Line width (our grouping)")]))
    if pontos_neve is not None and not pontos_neve.empty:
        base = alt.Chart(pontos_neve).encode(longitude="longitude:Q", latitude="latitude:Q")
        camadas.append(base.mark_point(shape="triangle-up", size=TAMANHO_PONTO_NEVE, color=cor_texto, filled=False,
                                       strokeWidth=1.5, opacity=1).encode(tooltip=[
            alt.Tooltip("rio:N", title="Snow point, river"), alt.Tooltip("local:N", title="Place"),
            alt.Tooltip("prefeituras:N", title="Irrigates"), alt.Tooltip("altitude_celula_m:Q", title="Cell altitude (m)",
                                                                       format=",.0f")]))
    return camadas


def grafico_mapa_xinjiang(contorno: dict, prefeituras: dict | None, area_disputada: dict | None,
                          pontos: pd.DataFrame, regioes: list[str], cores_regioes: list[str], cor_contorno: str,
                          cor_texto: str, rios: dict | None = None,
                          pontos_neve: pd.DataFrame | None = None, cor_rios: str | None = None) -> alt.LayerChart:
    """`pontos`: uma linha por ponto, com regiao, prefeitura, cidade, latitude e longitude. `pontos_neve`: uma
    linha por rio, com rio, local, prefeituras, altitude_celula_m, latitude e longitude."""
    cor = alt.Color("regiao:N", title="Region", scale=alt.Scale(domain=regioes, range=cores_regioes),
                    legend=alt.Legend(orient="top"))
    pontos = pontos.assign(rotulo_abaixo=rotulo_abaixo_do_ponto(pontos))
    base = alt.Chart(pontos).encode(longitude="longitude:Q", latitude="latitude:Q")
    pontos_coloridos = base.mark_circle(size=TAMANHO_PONTO_MAPA, opacity=1).encode(color=cor, tooltip=[
        alt.Tooltip("cidade:N", title="City"), alt.Tooltip("prefeitura:N", title="Prefecture"),
        alt.Tooltip("regiao:N", title="Region"), alt.Tooltip("latitude:Q", title="Latitude", format=".2f"),
        alt.Tooltip("longitude:Q", title="Longitude", format=".2f")])
    # Texto na cor de texto, não na da série: a cor fica no ponto, o nome fica legível no fundo escuro.
    nomes_cidades = [
        base.transform_filter(alt.datum.rotulo_abaixo == abaixo).mark_text(
            dy=DESLOCAMENTO_ROTULO_CIDADE_PX * (1 if abaixo else -1), color=cor_texto, fontSize=11).encode(
            text="cidade:N")
        for abaixo in (False, True)]
    centros = centro_dos_pontos_por_regiao(pontos)
    nomes_regioes = [
        alt.Chart(centros[centros["regiao"] == regiao]).mark_text(
            dy=DESLOCAMENTO_ROTULO_REGIAO_PX.get(regiao, 0), color=cor_texto, fontSize=TAMANHO_ROTULO_REGIAO,
            fontWeight="bold").encode(longitude="longitude:Q", latitude="latitude:Q", text="regiao:N")
        for regiao in regioes if regiao in set(centros["regiao"])]
    fundo = camadas_fundo_do_mapa(contorno, prefeituras, area_disputada, cor_contorno, cor_texto)
    rios_e_neve = camadas_rios_e_neve(rios, pontos_neve, cor_texto, cor_rios or cor_texto)
    return alt.layer(*fundo, *rios_e_neve, pontos_coloridos, *nomes_cidades, *nomes_regioes).project(type="mercator").properties(
        height=ALTURA_MAPA_XINJIANG)
