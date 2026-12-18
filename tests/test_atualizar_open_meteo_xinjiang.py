"""Leitura da resposta do Open-Meteo, arquivo da temperatura de Xinjiang e trava de gravação, com recortes
reais em tests/fixtures/xinjiang/ (coletados em 25/11/2026)."""

import json
from pathlib import Path

import pandas as pd
import pytest

from xinjiang.atualizar_open_meteo_xinjiang import motivo_para_nao_gravar
from xinjiang.open_meteo_xinjiang import OpenMeteoFormatoInesperado, extrair_dias_open_meteo
from xinjiang.arquivo_temperatura_xinjiang import (gravar_temperatura_xinjiang,
                                                           ler_temperatura_xinjiang)

PASTA_RECORTES = Path(__file__).parent / "fixtures" / "xinjiang"
RECORTE_TEMPERATURA = PASTA_RECORTES / "temperatura_xinjiang_recorte.csv"
# Aksu, ERA5-Land, 10 a 25/11/2026: os 6 últimos dias ainda vêm null (atraso do ERA5-Land)
RECORTE_JSON_AKSU = PASTA_RECORTES / "open_meteo_aksu_era5_land_2026_11_10_a_25.json"


def corpo_aksu() -> dict:
    return json.loads(RECORTE_JSON_AKSU.read_text(encoding="utf-8"))


def test_extrai_dias_e_corta_os_finais_ainda_sem_valor():
    dias = extrair_dias_open_meteo(corpo_aksu())
    assert dias[0] == {"data": "2026-11-10", "tmin_c": dias[0]["tmin_c"], "tmax_c": dias[0]["tmax_c"]}
    assert dias[-1]["data"] == "2026-11-19"
    assert dias[-1]["tmin_c"] == -2.2 and dias[-1]["tmax_c"] == 7.1
    assert len(dias) == 10


def test_recusa_unidade_que_nao_seja_celsius():
    corpo = corpo_aksu()
    corpo["daily_units"]["temperature_2m_min"] = "°F"
    with pytest.raises(OpenMeteoFormatoInesperado, match="°F"):
        extrair_dias_open_meteo(corpo)


def test_le_o_arquivo_com_tipos_certos():
    temperatura = ler_temperatura_xinjiang(RECORTE_TEMPERATURA)
    assert sorted(temperatura["cidade"].unique()) == ["Aksu", "Kashgar", "Wusu"]
    assert temperatura["tmin_c"].dtype == float
    linha = temperatura[(temperatura["cidade"] == "Kashgar") & (temperatura["data"] == "2025-04-02")].iloc[0]
    assert linha["tmin_c"] == 2.0 and linha["tmax_c"] == 22.8
    assert linha["fonte"] == "Open-Meteo ERA5-Land" and linha["data_coleta"] == pd.Timestamp("2026-11-25")


def test_gravar_e_ler_devolve_o_mesmo(tmp_path):
    original = ler_temperatura_xinjiang(RECORTE_TEMPERATURA)
    gravar_temperatura_xinjiang(original, tmp_path / "sub" / "xinjiang.csv")
    pd.testing.assert_frame_equal(ler_temperatura_xinjiang(tmp_path / "sub" / "xinjiang.csv"), original)


def test_ler_sem_arquivo_devolve_none(tmp_path):
    assert ler_temperatura_xinjiang(tmp_path / "nao_existe.csv") is None


def test_trava_recusa_ponto_com_menos_dias():
    atual = ler_temperatura_xinjiang(RECORTE_TEMPERATURA)
    nova = atual.copy()
    nova.loc[(nova["cidade"] == "Wusu") & (nova["data"] == "2024-07-01"), "tmax_c"] = float("nan")
    assert "Wusu" in motivo_para_nao_gravar(nova, atual)


def test_trava_recusa_serie_que_termina_antes():
    atual = ler_temperatura_xinjiang(RECORTE_TEMPERATURA)
    nova = pd.concat([atual[atual["cidade"] != "Aksu"],
                      atual[(atual["cidade"] == "Aksu") & (atual["data"] < "2025-10-31")]])
    # Aksu fica com 1 dia a menos: a trava pega pela contagem ou pelo último dia
    assert "Aksu" in motivo_para_nao_gravar(nova, atual)


def test_trava_recusa_ponto_que_sumiu():
    atual = ler_temperatura_xinjiang(RECORTE_TEMPERATURA)
    assert "sumiu" in motivo_para_nao_gravar(atual[atual["cidade"] != "Kashgar"], atual)


def test_trava_aceita_igual_ou_sem_arquivo_atual():
    atual = ler_temperatura_xinjiang(RECORTE_TEMPERATURA)
    assert motivo_para_nao_gravar(atual.copy(), atual) is None
    assert motivo_para_nao_gravar(atual, None) is None
