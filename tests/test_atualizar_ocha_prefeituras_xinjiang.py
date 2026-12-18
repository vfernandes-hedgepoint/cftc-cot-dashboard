"""Prefeituras de Xinjiang (OCHA COD-AB China, nível 2): leitura do pacote do HDX, extração do shapefile, arquivo
e trava de gravação. Recortes reais em tests/fixtures/xinjiang/, baixados em 25/11/2026: as 15 prefeituras de Xinjiang
mais Jiuquan (Gansu), e os metadados do pacote do HDX."""

import json
from datetime import date
from pathlib import Path

import pytest
import shapefile

from xinjiang.atualizar_ocha_prefeituras_xinjiang import (OchaFormatoInesperado, arquivo_shp_do_pacote,
                                                             extrair_prefeituras_xinjiang, motivo_para_nao_gravar)
from xinjiang.pontos_algodao_xinjiang import PONTOS_ALGODAO_XINJIANG
from xinjiang.arquivo_prefeituras_xinjiang import (gravar_prefeituras_xinjiang, ler_prefeituras_xinjiang,
                                                           prefeitura_do_ponto)

PASTA_RECORTES = Path(__file__).parent / "fixtures" / "xinjiang"
RECORTE_SHP = PASTA_RECORTES / "ocha_adm2_xinjiang_mais_jiuquan_recorte"
RECORTE_PACOTE_HDX = PASTA_RECORTES / "hdx_cod_ab_chn_pacote_recorte.json"


def prefeituras() -> dict:
    with shapefile.Reader(str(RECORTE_SHP), encoding="utf-8") as leitor:
        return extrair_prefeituras_xinjiang(leitor, "2020-09-10", "https://data.humdata.org/dataset/cod-ab-chn",
                                            date(2026, 11, 25))


def test_pacote_do_hdx_da_o_zip_e_a_data_de_publicacao():
    url, data_publicacao = arquivo_shp_do_pacote(json.loads(RECORTE_PACOTE_HDX.read_text(encoding="utf-8")))
    assert url.endswith("chn_adm_ocha_2020_shp.zip")
    assert data_publicacao == "2020-09-10"


def test_pacote_sem_shapefile_da_erro():
    pacote = json.loads(RECORTE_PACOTE_HDX.read_text(encoding="utf-8"))
    pacote["result"]["resources"] = [r for r in pacote["result"]["resources"] if r["format"] != "SHP"]
    with pytest.raises(OchaFormatoInesperado):
        arquivo_shp_do_pacote(pacote)


def test_extrai_so_as_15_prefeituras_de_xinjiang():
    nomes = [f["properties"]["prefeitura"] for f in prefeituras()["features"]]
    assert len(nomes) == 15 and "Jiuquan" not in nomes
    assert {"Aksu Prefecture", "Kashi Prefecture", "Shihezi", "Tarbaĝatay Prefecture"} <= set(nomes)


def test_vertices_so_com_longitude_e_latitude():
    # Alguns registros do shapefile trazem mais de 2 valores por vértice; o GeoJSON fica só com 2.
    def vertices(coordenadas):
        if isinstance(coordenadas[0], (int, float)):
            yield coordenadas
        else:
            for c in coordenadas:
                yield from vertices(c)
    assert all(len(v) == 2 for f in prefeituras()["features"] for v in vertices(f["geometry"]["coordinates"]))


def test_cada_ponto_cai_na_sua_prefeitura():
    # Bug (25/11/2026): sem olhar os buracos dos polígonos, Shihezi (buraco de Changji no OCHA) caía em Changji.
    esperadas = {"Aksu": "Aksu Prefecture", "Kashgar": "Kashi Prefecture",
                 "Korla": "Bayingolin Mongolia Autonomous Prefecture", "Shihezi": "Shihezi",
                 "Wusu": "Tarbaĝatay Prefecture", "Bole": "Bortala Mongol Autonomous Prefecture"}
    for _, _, cidade, latitude, longitude, _ in PONTOS_ALGODAO_XINJIANG:
        assert prefeitura_do_ponto(longitude, latitude, prefeituras()) == esperadas[cidade]


def test_trava_recusa_prefeitura_a_menos_ou_ponto_sem_prefeitura():
    completa = prefeituras()
    assert motivo_para_nao_gravar(completa, None) is None
    assert motivo_para_nao_gravar(completa, completa) is None
    sem_aksu = {**completa, "features": [f for f in completa["features"]
                                         if f["properties"]["prefeitura"] != "Aksu Prefecture"]}
    assert "Aksu" in motivo_para_nao_gravar(sem_aksu, None)


def test_gravar_e_ler_devolve_as_mesmas_prefeituras(tmp_path):
    caminho = tmp_path / "prefeituras.geojson"
    gravar_prefeituras_xinjiang(prefeituras(), caminho)
    assert ler_prefeituras_xinjiang(caminho) == prefeituras()
    assert ler_prefeituras_xinjiang(tmp_path / "nao_existe.geojson") is None
