"""Rios do OpenStreetMap: junção por rio, recorte ao contorno de Xinjiang, arquivo e trava de gravação, com recortes
reais em tests/fixtures/xinjiang/: a resposta da Overpass de 07/12/2026 (22h de Brasília) só com os trechos do Manas, Aksu, Toxkan e um do
Ili (base do OSM de 2026-12-08), e o admin-1 1:50m do Natural Earth (Xinjiang e Gansu, 25/11/2026)."""

import json
from datetime import date
from pathlib import Path

import pytest

from xinjiang.atualizar_natural_earth_xinjiang import extrair_contorno_xinjiang
from xinjiang.atualizar_osm_rios_xinjiang import (RIOS_OSM_XINJIANG, OverpassRiosFormatoInesperado,
                                                     consulta_overpass_rios, montar_rios_xinjiang,
                                                     motivo_para_nao_gravar)
from xinjiang.arquivo_contorno_xinjiang import ponto_dentro_do_contorno
from xinjiang.arquivo_rios_xinjiang import gravar_rios_xinjiang, ler_rios_xinjiang, nomes_dos_rios

PASTA = Path(__file__).parent / "fixtures" / "xinjiang"
RECORTE_OVERPASS = PASTA / "overpass_rios_manas_aksu_toxkan_ili_recorte.json"
RECORTE_ADMIN1 = PASTA / "natural_earth_admin1_50m_xinjiang_gansu_recorte.geojson"
COLETA = date(2026, 12, 8)


def resposta() -> dict:
    return json.loads(RECORTE_OVERPASS.read_text(encoding="utf-8"))


def contorno() -> dict:
    return extrair_contorno_xinjiang(json.loads(RECORTE_ADMIN1.read_text(encoding="utf-8")), date(2026, 11, 25))


def rios() -> dict:
    return montar_rios_xinjiang(resposta(), contorno(), COLETA)


def vertices(geometria: dict) -> list:
    linhas = [geometria["coordinates"]] if geometria["type"] == "LineString" else geometria["coordinates"]
    return [v for linha in linhas for v in linha]


def test_uma_feicao_por_rio_com_o_nome_da_tabela():
    colecao = rios()
    assert nomes_dos_rios(colecao) == {"Manas", "Aksu", "Toxkan", "Ili"}
    assert len(colecao["features"]) == 4  # os 34 trechos viram 4 rios
    manas = next(f for f in colecao["features"] if f["properties"]["nome"] == "Manas")
    assert manas["properties"]["nome_zh"] == "玛纳斯河"


def test_todo_vertice_recortado_fica_dentro_do_contorno_ou_na_borda():
    geometria = contorno()["geometry"]
    for feature in rios()["features"]:
        pontos = vertices(feature["geometry"])
        dentro = sum(ponto_dentro_do_contorno(lon, lat, geometria) for lon, lat in pontos)
        # Os vértices do corte caem em cima da borda; o arredondamento de 4 casas pode jogá-los para fora.
        assert dentro >= len(pontos) - 4, feature["properties"]["nome"]


def test_simplificacao_reduz_os_vertices():
    originais = sum(len(e["geometry"]) for e in resposta()["elements"])
    simplificados = sum(len(vertices(f["geometry"])) for f in rios()["features"])
    assert simplificados < originais / 3


def test_metadados_trazem_licenca_fonte_e_datas():
    meta = rios()["metadados"]
    assert meta["licenca"] == "Open Database License (ODbL) 1.0"
    assert meta["url_licenca"] == "https://www.openstreetmap.org/copyright"
    assert "OpenStreetMap contributors" in meta["fonte"]
    assert meta["data_publicacao"] == "2026-12-08"  # timestamp_osm_base da resposta real
    assert meta["data_coleta"] == "2026-12-08" and meta["consulta"] == consulta_overpass_rios()


def test_consulta_pede_todos_os_rios_da_tabela():
    consulta = consulta_overpass_rios()
    assert all(nome_zh in consulta for nome_zh in RIOS_OSM_XINJIANG)
    assert "开都河" in consulta and "玛纳斯河" in consulta  # Kaidu e Manas: o motivo da troca para o OSM


def test_resposta_incompleta_da_overpass_e_erro():
    # Dado real alterado: o `remark` é o que a Overpass manda com status 200 quando estoura o tempo (documentação).
    incompleta = {**resposta(), "remark": "runtime error: Query timed out in \"query\" at line 2 after 301 seconds."}
    with pytest.raises(OverpassRiosFormatoInesperado, match="incompleta"):
        montar_rios_xinjiang(incompleta, contorno(), COLETA)


def test_elemento_de_rio_fora_da_lista_e_erro():
    estranha = resposta()
    estranha["elements"][0] = {**estranha["elements"][0], "tags": {"name": "某河", "waterway": "river"}}
    with pytest.raises(OverpassRiosFormatoInesperado, match="fora do esperado"):
        montar_rios_xinjiang(estranha, contorno(), COLETA)


def test_gravar_e_ler_devolve_o_mesmo(tmp_path):
    caminho = tmp_path / "rios.geojson"
    gravar_rios_xinjiang(rios(), caminho)
    assert ler_rios_xinjiang(caminho) == rios()


def test_trava_recusa_rio_da_lista_faltando_ou_menos_rios():
    # O recorte só tem 4 dos 20 rios: a trava aponta os que faltam (Kaidu entre eles).
    assert "Kaidu" in motivo_para_nao_gravar(rios(), None)
    completo = {**rios(), "features": [
        {"type": "Feature", "geometry": rios()["features"][0]["geometry"], "properties": {"nome": nome, "nome_zh": zh}}
        for zh, nome in RIOS_OSM_XINJIANG.items()]}
    assert motivo_para_nao_gravar(completo, None) is None
    assert motivo_para_nao_gravar(completo, completo) is None
    com_mais = {**completo, "features": completo["features"] + [
        {**completo["features"][0], "properties": {"nome": "Weigan", "nome_zh": "渭干河"}}]}
    assert "rios" in motivo_para_nao_gravar(completo, com_mais)
