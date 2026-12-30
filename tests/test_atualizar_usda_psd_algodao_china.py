"""Estimativa de produção de algodão da China do USDA (PSD), com um recorte real do psd_cotton.csv baixado em
15/12/2026 de https://apps.fas.usda.gov/psdonline/downloads/psd_cotton_csv.zip (Last-Modified 10/12/2026): China e
Índia, anos comerciais 2024 a 2026, linhas Production e Imports (tests/fixtures/xinjiang/)."""

from pathlib import Path

import pandas as pd
import pytest

from xinjiang.atualizar_usda_psd_algodao_china import UsdaFormatoInesperado, producao_china_do_psd

RECORTE_PSD = Path(__file__).parent / "fixtures" / "xinjiang" / "usda_psd_cotton_china_india_2024_2026_recorte.csv"


def psd() -> pd.DataFrame:
    return pd.read_csv(RECORTE_PSD)


def test_so_a_producao_da_china_em_mil_toneladas():
    # 34.000 mil fardos × 217,72 kg (480 lb) = 7.402,6 mil t (2026/27, revisão de dez/2026).
    producao = producao_china_do_psd(psd())
    assert producao["ano_comercial"].tolist() == [2024, 2025, 2026]
    linha = producao[producao["ano_comercial"] == 2026].iloc[0]
    assert linha["mil_fardos_480lb"] == 34000.0
    assert linha["mil_toneladas"] == pytest.approx(7402.6)
    assert linha["atualizacao_psd"] == "2026-12"


def test_unidade_diferente_e_erro():
    # Se o PSD trocar de unidade, a conversão daria número errado sem ninguém perceber.
    mudado = psd().assign(Unit_Description="(1000 MT)")
    with pytest.raises(UsdaFormatoInesperado, match="unidade"):
        producao_china_do_psd(mudado)


def test_sem_a_china_e_erro():
    with pytest.raises(UsdaFormatoInesperado):
        producao_china_do_psd(psd()[psd()["Country_Name"] != "China"])
