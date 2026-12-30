"""Pontos como média das células ERA5-Land de planície (regra de 01/12/2026): escolha das células, média diária e
pedido de várias células ao Open-Meteo. Recorte real em tests/fixtures/xinjiang/: as 3 células de Wusu, 15 a 28/11/2026,
baixadas em 01/12/2026 (os 3 últimos dias ainda vêm null, atraso do ERA5-Land)."""

import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

import xinjiang.open_meteo_xinjiang as open_meteo
from xinjiang.atualizar_open_meteo_xinjiang import media_das_celulas
from xinjiang.open_meteo_xinjiang import (OpenMeteoFormatoInesperado, OpenMeteoNaoRespondeu,
                                             baixar_tmin_tmax_celulas_open_meteo, extrair_dias_open_meteo)
from xinjiang.pontos_algodao_xinjiang import PONTOS_ALGODAO_XINJIANG, celulas_planicie

RECORTE_WUSU = Path(__file__).parent / "fixtures" / "xinjiang" / "open_meteo_wusu_3_celulas_era5_land_2026_11_15_a_28.json"
CELULAS_WUSU = [(44.5, 84.6), (44.5, 84.7), (44.5, 84.8)]


def corpos_wusu() -> list[dict]:
    return json.loads(RECORTE_WUSU.read_text(encoding="utf-8"))


def celulas_wusu() -> list[pd.DataFrame]:
    return [pd.DataFrame(extrair_dias_open_meteo(corpo)) for corpo in corpos_wusu()]


def test_wusu_fica_so_com_as_celulas_de_planicie_ao_norte():
    # A célula da própria cidade (611 m) e as do sul (586 a 782 m) são sopé do Tianshan; a cidade fica a 474 m.
    assert celulas_planicie("Wusu") == CELULAS_WUSU


def test_todo_ponto_tem_celula_e_nenhuma_repetida():
    for _, _, cidade, *_ in PONTOS_ALGODAO_XINJIANG:
        celulas = celulas_planicie(cidade)
        assert celulas, cidade
        assert len(set(celulas)) == len(celulas), cidade


def test_media_do_dia_e_das_tres_celulas_e_corta_os_dias_finais_sem_valor():
    media = media_das_celulas(celulas_wusu())
    assert media["data"].iloc[-1] == "2026-11-25"
    dia = media[media["data"] == "2026-11-15"].iloc[0]
    assert dia["tmax_c"] == pytest.approx((4.0 + 4.7 + 5.5) / 3, abs=0.005)


def test_dia_sem_valor_em_uma_celula_fica_vazio_e_nao_vira_media_das_outras():
    celulas = celulas_wusu()
    celulas[1].loc[celulas[1]["data"] == "2026-11-18", "tmin_c"] = None
    media = media_das_celulas(celulas).set_index("data")
    assert pd.isna(media.loc["2026-11-18", "tmin_c"])
    assert media.loc["2026-11-18", "tmax_c"] == pytest.approx((1.3 + 1.6 + 1.9) / 3, abs=0.005)
    assert media.index[-1] == "2026-11-25"  # o buraco no meio não corta a série


class RespostaFalsa:
    def __init__(self, status_code: int, corpo=None):
        self.status_code, self._corpo, self.text = status_code, corpo, ""

    def json(self):
        return self._corpo


def test_recusa_resposta_de_outra_celula(monkeypatch):
    # Se a API mudasse de grade, duas coordenadas pedidas poderiam cair na mesma célula e a média a contaria duas vezes.
    monkeypatch.setattr(open_meteo.requests, "get", lambda *a, **k: RespostaFalsa(200, corpos_wusu()))
    with pytest.raises(OpenMeteoFormatoInesperado, match="44.4"):
        baixar_tmin_tmax_celulas_open_meteo([(44.4, 84.6), *CELULAS_WUSU[1:]], "era5_land", date(2026, 11, 15),
                                            date(2026, 11, 28))


def test_espera_o_limite_por_minuto_e_tenta_de_novo(monkeypatch):
    respostas = [RespostaFalsa(429), RespostaFalsa(200, corpos_wusu())]
    esperas = []
    monkeypatch.setattr(open_meteo.requests, "get", lambda *a, **k: respostas.pop(0))
    monkeypatch.setattr(open_meteo.time, "sleep", esperas.append)
    corpos = baixar_tmin_tmax_celulas_open_meteo(CELULAS_WUSU, "era5_land", date(2026, 11, 15), date(2026, 11, 28))
    assert len(corpos) == 3 and esperas == [open_meteo.ESPERA_LIMITE_OPEN_METEO_S]


def test_desiste_com_erro_se_o_limite_nao_passar(monkeypatch):
    monkeypatch.setattr(open_meteo.requests, "get", lambda *a, **k: RespostaFalsa(429))
    monkeypatch.setattr(open_meteo.time, "sleep", lambda s: None)
    with pytest.raises(OpenMeteoNaoRespondeu, match="429"):
        baixar_tmin_tmax_celulas_open_meteo(CELULAS_WUSU, "era5_land", date(2026, 11, 15), date(2026, 11, 28))
