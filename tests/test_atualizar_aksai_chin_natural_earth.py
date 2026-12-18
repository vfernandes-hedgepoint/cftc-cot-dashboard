"""Recorte de Aksai Chin, arquivo e trava de gravação. Recortes reais em tests/fixtures/xinjiang/: as áreas disputadas
Aksai Chin e Shaksam Valley do Natural Earth v5.1.2 (1:50m, baixadas em 01/12/2026), o admin-1 do Natural Earth
e as prefeituras do OCHA (os mesmos dos testes do contorno e das prefeituras)."""

import json
from datetime import date
from pathlib import Path

import pytest
from shapely.geometry import shape

from xinjiang.atualizar_aksai_chin_natural_earth import (NaturalEarthDisputadasFormatoInesperado,
                                                            motivo_para_nao_gravar, recortar_aksai_chin)
from xinjiang.arquivo_aksai_chin_xinjiang import gravar_aksai_chin, ler_aksai_chin
from tests.test_atualizar_natural_earth_xinjiang import contorno
from tests.test_atualizar_ocha_prefeituras_xinjiang import prefeituras

RECORTE_DISPUTADAS = (Path(__file__).parent / "fixtures" / "xinjiang"
                      / "natural_earth_disputadas_50m_aksai_chin_shaksam_recorte.geojson")
COLETA = date(2026, 12, 1)


def disputadas() -> dict:
    return json.loads(RECORTE_DISPUTADAS.read_text(encoding="utf-8"))


def aksai_chin() -> dict:
    return recortar_aksai_chin(disputadas(), contorno(), prefeituras(), COLETA)


def test_recorte_fica_dentro_de_xinjiang_e_fora_das_prefeituras():
    # Sem o recorte, ~14% do polígono passava da borda e ~5% cobria Hotan.
    area = shape(aksai_chin()["geometry"])
    original = shape(next(f for f in disputadas()["features"]
                          if f["properties"]["BRK_NAME"] == "Aksai Chin")["geometry"])
    # Folga de 0,001% da área: arredondar as coordenadas (5 casas, ~1 m) deixa tiras de centésimos de km² na borda.
    folga = 1e-5 * area.area
    assert area.difference(shape(contorno()["geometry"])).area < folga
    for prefeitura in prefeituras()["features"]:
        assert area.intersection(shape(prefeitura["geometry"])).area < folga, prefeitura["properties"]["prefeitura"]
    assert 0.7 * original.area < area.area < 0.9 * original.area


def test_leva_fonte_situacao_e_rotulo_dentro_da_area():
    feature = aksai_chin()
    propriedades = feature["properties"]
    assert propriedades["situacao"] == "Admin. by China; Claimed by India"
    assert propriedades["versao"] == "v5.1.2" and propriedades["data_coleta"] == "2026-12-01"
    rotulo = {"type": "Point", "coordinates": [propriedades["longitude_rotulo"], propriedades["latitude_rotulo"]]}
    assert shape(feature["geometry"]).contains(shape(rotulo))


def test_erro_se_aksai_chin_nao_vier_no_arquivo():
    sem = {"features": [f for f in disputadas()["features"] if f["properties"]["BRK_NAME"] != "Aksai Chin"]}
    with pytest.raises(NaturalEarthDisputadasFormatoInesperado):
        recortar_aksai_chin(sem, contorno(), prefeituras(), COLETA)


def test_trava_recusa_area_menor_que_a_atual():
    assert motivo_para_nao_gravar(aksai_chin(), None) is None
    assert motivo_para_nao_gravar(aksai_chin(), aksai_chin()) is None
    maior = aksai_chin()
    menor = recortar_aksai_chin(disputadas(), {**contorno(), "geometry": {"type": "Polygon", "coordinates": [
        [[78.0, 34.0], [79.0, 34.0], [79.0, 36.5], [78.0, 36.5], [78.0, 34.0]]]}}, prefeituras(), COLETA)
    assert "área" in motivo_para_nao_gravar(menor, maior)


def test_gravar_e_ler_devolve_o_mesmo(tmp_path):
    caminho = tmp_path / "aksai_chin.geojson"
    gravar_aksai_chin(aksai_chin(), caminho)
    assert ler_aksai_chin(caminho) == aksai_chin()
    assert ler_aksai_chin(tmp_path / "nao_existe.geojson") is None
