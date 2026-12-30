"""Espessura dos rios no mapa (agrupamento nosso, decisão de 15/12/2026), com o arquivo real dos 20 rios do OSM
(coleta de 07/12/2026, copiado de data/processed/xinjiang em tests/fixtures/xinjiang/) e o dicionário de nomes do script."""

import json
from pathlib import Path

from shapely.geometry import shape

from xinjiang.atualizar_osm_rios_xinjiang import RIOS_OSM_XINJIANG
from xinjiang.espessura_rios_xinjiang import (GRUPO_CABECEIRA, GRUPO_PRINCIPAL, GRUPO_RIO_XINJIANG,
                                                      GRUPO_SEM_CLASSIFICACAO, LARGURA_POR_GRUPO, rios_com_espessura)

RIOS = json.loads((Path(__file__).parent / "fixtures" / "xinjiang" / "rios_xinjiang_osm_20_rios_2026_12_07.geojson").read_text(
    encoding="utf-8"))


def test_todo_rio_que_o_script_baixa_tem_grupo():
    # Rio novo no script sem grupo na tabela sairia com a largura do meio, sem ninguém notar.
    assert set(GRUPO_RIO_XINJIANG) == set(RIOS_OSM_XINJIANG.values())


def test_grupo_e_largura_vao_para_cada_rio_sem_mexer_no_original():
    com_espessura = rios_com_espessura(RIOS)
    por_nome = {f["properties"]["nome"]: f["properties"] for f in com_espessura["features"]}
    assert por_nome["Tarim"]["grupo"] == GRUPO_PRINCIPAL
    assert por_nome["Tarim"]["largura"] > por_nome["Aksu"]["largura"] > por_nome["Toxkan"]["largura"]
    assert "largura" not in RIOS["features"][0]["properties"]
    assert all(p["grupo"] != GRUPO_SEM_CLASSIFICACAO for p in por_nome.values())


def test_rio_fora_da_tabela_fica_marcado_sem_grupo():
    copia = json.loads(json.dumps(RIOS))
    copia["features"] = copia["features"][:1]
    copia["features"][0]["properties"]["nome"] = "Rio que não está na tabela"
    propriedades = rios_com_espessura(copia)["features"][0]["properties"]
    assert propriedades["grupo"] == GRUPO_SEM_CLASSIFICACAO
    assert propriedades["largura"] == LARGURA_POR_GRUPO["large tributary or river"]


def test_cada_cabeceira_encosta_no_rio_que_ela_forma():
    # A base do grupo "cabeceira": no próprio OSM, a linha encosta na do rio de destino.
    linhas = {f["properties"]["nome"]: shape(f["geometry"]) for f in RIOS["features"]}
    destinos = {"Kumarak (Sary-Jaz)": "Aksu", "Toxkan": "Aksu", "Yurungkax": "Hotan", "Karakax": "Hotan",
                "Taxkorgan": "Yarkant", "Kyzyl-Suu": "Kaxgar"}
    for rio, destino in destinos.items():
        assert GRUPO_RIO_XINJIANG[rio] == GRUPO_CABECEIRA
        assert linhas[rio].distance(linhas[destino]) < 0.01, rio  # graus; ~1 km
