"""Extração do contorno de Xinjiang, arquivo e trava de gravação, com um recorte real do Natural Earth v5.1.2
(admin-1 1:50m, só Xinjiang e Gansu, baixado em 25/11/2026) em tests/fixtures/xinjiang/."""

import json
from datetime import date
from pathlib import Path

import pytest

from xinjiang.atualizar_natural_earth_xinjiang import (NaturalEarthFormatoInesperado, extrair_contorno_xinjiang,
                                                          motivo_para_nao_gravar)
from xinjiang.pontos_algodao_xinjiang import PONTOS_ALGODAO_XINJIANG
from xinjiang.arquivo_contorno_xinjiang import (gravar_contorno_xinjiang, ler_contorno_xinjiang,
                                                        ponto_dentro_do_contorno)

RECORTE_ADMIN1 = Path(__file__).parent / "fixtures" / "xinjiang" / "natural_earth_admin1_50m_xinjiang_gansu_recorte.geojson"
COLETA = date(2026, 11, 25)


def admin1() -> dict:
    return json.loads(RECORTE_ADMIN1.read_text(encoding="utf-8"))


def contorno() -> dict:
    return extrair_contorno_xinjiang(admin1(), COLETA)


def gansu() -> dict:
    feature = next(f for f in admin1()["features"] if f["properties"]["iso_3166_2"] == "CN-GS")
    return {**contorno(), "geometry": feature["geometry"]}


def test_extrai_xinjiang_e_nao_a_vizinha():
    extraido = contorno()
    assert extraido["properties"]["name"] == "Xinjiang"
    assert extraido["properties"]["data_coleta"] == "2026-11-25"
    assert extraido["properties"]["versao"] == "v5.1.2"
    assert extraido["properties"]["data_publicacao"] == "2022-05-13"


def test_erro_se_xinjiang_nao_vier_no_arquivo():
    sem_xinjiang = {"features": [f for f in admin1()["features"] if f["properties"]["iso_3166_2"] != "CN-XJ"]}
    with pytest.raises(NaturalEarthFormatoInesperado):
        extrair_contorno_xinjiang(sem_xinjiang, COLETA)


def test_os_6_pontos_ficam_dentro_de_xinjiang_e_fora_de_gansu():
    for _, _, cidade, latitude, longitude, _ in PONTOS_ALGODAO_XINJIANG:
        assert ponto_dentro_do_contorno(longitude, latitude, contorno()["geometry"]), cidade
        assert not ponto_dentro_do_contorno(longitude, latitude, gansu()["geometry"]), cidade


def test_trava_recusa_contorno_sem_os_pontos_ou_com_menos_vertices():
    assert motivo_para_nao_gravar(contorno(), None) is None
    assert motivo_para_nao_gravar(contorno(), contorno()) is None
    assert "fora do contorno" in motivo_para_nao_gravar(gansu(), None)
    simplificado = contorno()
    simplificado["geometry"] = {"type": "Polygon", "coordinates": [simplificado["geometry"]["coordinates"][0][::2]]}
    assert "vértices" in motivo_para_nao_gravar(simplificado, contorno())


def test_gravar_e_ler_devolve_o_mesmo_contorno(tmp_path):
    caminho = tmp_path / "contorno.geojson"
    gravar_contorno_xinjiang(contorno(), caminho)
    assert ler_contorno_xinjiang(caminho) == contorno()
    assert ler_contorno_xinjiang(tmp_path / "nao_existe.geojson") is None


def test_arquivo_atual_fora_do_contrato_sai_com_erro_sem_traceback(tmp_path, monkeypatch, capsys):
    # Bug (25/11/2026): com o arquivo atual sem `data_publicacao` (formato anterior), o script quebrava com
    # traceback em vez de sair com código 1 e mensagem.
    import xinjiang.atualizar_natural_earth_xinjiang as script
    import xinjiang.arquivo_contorno_xinjiang as arquivo
    antigo = contorno()
    del antigo["properties"]["data_publicacao"]
    caminho = tmp_path / "contorno.geojson"
    caminho.write_text(json.dumps({"type": "FeatureCollection", "features": [antigo]}), encoding="utf-8")
    monkeypatch.setattr(arquivo, "CAMINHO_CONTORNO_XINJIANG", caminho)
    monkeypatch.setattr(script, "baixar_admin1_natural_earth", admin1)
    monkeypatch.setattr("sys.argv", ["atualizar_natural_earth_xinjiang", "--gravar"])
    assert script.main() == 1
    assert "arquivo atual ilegível" in capsys.readouterr().err
    assert "data_publicacao" not in caminho.read_text(encoding="utf-8")  # nada foi gravado por cima
