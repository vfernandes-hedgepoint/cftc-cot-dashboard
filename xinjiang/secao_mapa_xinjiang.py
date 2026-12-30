"""Seção do mapa no topo da página de Xinjiang: contorno (Natural Earth), limites das prefeituras (OCHA), a área
disputada de Aksai Chin (Natural Earth), os rios (OpenStreetMap, ODbL), os pontos de temperatura e os pontos de neve nas
cabeceiras. Lê só os arquivos gerados pelos scripts de atualização."""

import pandas as pd
import streamlit as st

from china_cotton_common.avisos_tela import AVISO_LEGAL, SEM_DADO
from china_cotton_common.cores_tema import cor_do_tema
from xinjiang.arquivo_aksai_chin_xinjiang import CAMINHO_AKSAI_CHIN_XINJIANG, ler_aksai_chin
from xinjiang.arquivo_contorno_xinjiang import CAMINHO_CONTORNO_XINJIANG, ler_contorno_xinjiang
from xinjiang.arquivo_neve_xinjiang import CAMINHO_NEVE_XINJIANG, ler_neve_xinjiang
from xinjiang.arquivo_prefeituras_xinjiang import (CAMINHO_PREFEITURAS_XINJIANG,
                                                           ler_prefeituras_xinjiang)
from xinjiang.arquivo_rios_xinjiang import CAMINHO_RIOS_XINJIANG, ler_rios_xinjiang
from xinjiang.mapa_xinjiang import grafico_mapa_xinjiang
from xinjiang.textos_tela_xinjiang import METODO_PONTO_TELA, REGIOES_NA_TELA, pontos_em_texto

# Cores das regiões no mapa: as duas últimas da paleta, que são as dos anos mais antigos do seletor (raramente
# na tela junto com o mapa). As 8 cores do tema já são dos anos, e o tema não tem outra paleta categórica.
INDICES_CORES_REGIOES = (6, 7)
FONTE_PONTOS_TELA = "Points: prefecture seats, coordinates from GeoNames (via Open-Meteo geocoding)"
COLUNAS_PONTO_NEVE = ["rio", "local", "prefeituras", "altitude_celula_m", "latitude", "longitude"]


@st.cache_data(show_spinner=False)
def _ler_contorno_em_cache(_caminho, modificado_em: float) -> dict | None:
    return ler_contorno_xinjiang(_caminho)


@st.cache_data(show_spinner=False)
def _ler_aksai_chin_em_cache(_caminho, modificado_em: float) -> dict | None:
    return ler_aksai_chin(_caminho)


@st.cache_data(show_spinner=False)
def _ler_prefeituras_em_cache(_caminho, modificado_em: float) -> dict | None:
    return ler_prefeituras_xinjiang(_caminho)


@st.cache_data(show_spinner=False)
def _ler_rios_em_cache(_caminho, modificado_em: float) -> dict | None:
    return ler_rios_xinjiang(_caminho)


@st.cache_data(show_spinner=False)
def _ler_pontos_neve_em_cache(_caminho, modificado_em: float) -> pd.DataFrame | None:
    # Os pontos vêm do arquivo da neve: o mapa mostra exatamente os pontos do gráfico da neve.
    neve = ler_neve_xinjiang(_caminho)
    return None if neve is None else neve[COLUNAS_PONTO_NEVE].drop_duplicates("rio").reset_index(drop=True)


def secao_mapa(temperatura: pd.DataFrame, categoricas: list[str], cinza: str, cor_texto: str) -> None:
    caminho = CAMINHO_CONTORNO_XINJIANG
    contorno = _ler_contorno_em_cache(caminho, caminho.stat().st_mtime) if caminho.exists() else None
    if contorno is None:
        st.info(f"Map of Xinjiang: {SEM_DADO}.")
        return
    # Os pontos vêm do arquivo de temperatura: o mapa mostra exatamente os pontos que entram nas médias.
    pontos = temperatura[["regiao", "prefeitura", "cidade", "latitude", "longitude"]].drop_duplicates()
    caminho = CAMINHO_PREFEITURAS_XINJIANG
    # Sem o arquivo das prefeituras o mapa sai só com o contorno, e o rodapé diz que faltam os limites.
    prefeituras = _ler_prefeituras_em_cache(caminho, caminho.stat().st_mtime) if caminho.exists() else None
    caminho = CAMINHO_AKSAI_CHIN_XINJIANG
    # Sem o arquivo o mapa sai com o vazio no sudoeste, e o rodapé diz que falta a área.
    aksai_chin = _ler_aksai_chin_em_cache(caminho, caminho.stat().st_mtime) if caminho.exists() else None
    caminho = CAMINHO_RIOS_XINJIANG
    rios = _ler_rios_em_cache(caminho, caminho.stat().st_mtime) if caminho.exists() else None
    caminho = CAMINHO_NEVE_XINJIANG
    pontos_neve = _ler_pontos_neve_em_cache(caminho, caminho.stat().st_mtime) if caminho.exists() else None
    cores = [categoricas[i] for i in INDICES_CORES_REGIOES]
    # Cor "água" do tema (blueColor; no site do Vitor, o padrão de china_cotton_common/cores_tema.py).
    cor_rios = cor_do_tema("blueColor")
    coluna_mapa, coluna_texto = st.columns([3, 2])
    # Caixa só quando há rios no arquivo (pedido do Rocco, 15/12/2026: ligada por padrão). Escondidos, o mapa e o
    # texto seguem como se não houvesse rios, mas sem o "data not available": é escolha, não falta de dado.
    mostrar_rios = rios is not None and coluna_texto.checkbox("Show rivers", value=True, key="xinjiang_mostrar_rios")
    coluna_mapa.altair_chart(grafico_mapa_xinjiang(contorno, prefeituras, aksai_chin, pontos, REGIOES_NA_TELA, cores,
                                                   cinza, cor_texto, rios if mostrar_rios else None, pontos_neve,
                                                   cor_rios), width="stretch")
    por_regiao = "; ".join(f"{regiao}: {pontos_em_texto(temperatura, regiao)}" for regiao in REGIOES_NA_TELA)
    coluna_texto.markdown(f"**Temperature points.** Each region in the charts below is the simple average of its "
                          f"points, no weights ({por_regiao}). Thin lines: prefecture boundaries (hover for the name)."
                          f"{_texto_rios_e_neve(rios if mostrar_rios else None, pontos_neve)}")
    propriedades = contorno["properties"]
    coluna_texto.caption("  \n".join([
        f"Outline: {propriedades['fonte']}, version {propriedades['versao']} (published "
        f"{propriedades['data_publicacao']}; collected {propriedades['data_coleta']}). Borders are approximate.",
        _fonte_prefeituras_em_texto(prefeituras),
        _fonte_aksai_chin_em_texto(aksai_chin),
        *([] if rios is not None and not mostrar_rios else [_fonte_rios_em_texto(rios)]),
        f"{FONTE_PONTOS_TELA}. {METODO_PONTO_TELA}.",
        AVISO_LEGAL,
    ]))


def _texto_rios_e_neve(rios: dict | None, pontos_neve: pd.DataFrame | None) -> str:
    textos = []
    if rios is not None:
        textos.append(f"Blue lines: the {len(rios['features'])} main rivers, from OpenStreetMap (hover for the name). "
                      "Line width is our grouping by each river's role (main river of its basin, large tributary or "
                      "river, headwater branch or smaller river), not measured flow.")
    if pontos_neve is not None and not pontos_neve.empty:
        textos.append(f"Hollow triangles: snow points at the rivers' headwaters ({len(pontos_neve)}, some in "
                      "Kyrgyzstan, where the water starts; hover for the river).")
    return "".join(f" {texto}" for texto in textos)


def _fonte_rios_em_texto(rios: dict | None) -> str:
    if rios is None:
        return f"Rivers: {SEM_DADO}."
    meta = rios["metadados"]
    # ODbL: crédito ao OSM, a licença e o link da página de direitos (openstreetmap.org/copyright).
    return (f"Rivers: {meta['fonte']} (OSM data as of {meta['data_publicacao']}; collected {meta['data_coleta']}), "
            f"{meta['recorte']}. Data available under the {meta['licenca']}: {meta['url_licenca']}.")


def _fonte_prefeituras_em_texto(prefeituras: dict | None) -> str:
    if prefeituras is None:
        return f"Prefecture boundaries: {SEM_DADO}."
    meta = prefeituras["metadados"]
    # A própria OCHA avisa que a fonte não é oficial; o aviso vai junto.
    return (f"Prefecture boundaries: {meta['fonte']}, {meta['licenca']} (published {meta['data_publicacao']}; "
            f"collected {meta['data_coleta']}); unofficial source, per OCHA.")


def _fonte_aksai_chin_em_texto(aksai_chin: dict | None) -> str:
    if aksai_chin is None:
        return f"Aksai Chin (disputed area): {SEM_DADO}."
    p = aksai_chin["properties"]
    # "Administered by China, claimed by India": o NOTE_BRK do Natural Earth, por extenso.
    return (f"Gray area: Aksai Chin, administered by China and claimed by India; left out of the OCHA prefectures. "
            f"Shape: {p['fonte']}, version {p['versao']} (published {p['data_publicacao']}; collected "
            f"{p['data_coleta']}), {p['recorte']}.")
