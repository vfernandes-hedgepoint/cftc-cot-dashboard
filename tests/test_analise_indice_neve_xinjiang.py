"""Índice da neve por região (% da média de 5 invernos, piso de 10% do pico, todos os rios ou nenhum), com um recorte
real do arquivo gravado em 15/12/2026: os 9 rios em 2/out, 15/nov e 1/dez de 2021 a 2026 (invernos 2022 a 2027),
em tests/fixtures/xinjiang/. No recorte, o "pico" da curva média é o maior dos 3 dias, não o do inverno inteiro."""

from pathlib import Path

import pandas as pd
import pytest

from xinjiang.analise_indice_neve_xinjiang import (dominio_y_indice, indice_neve_por_regiao,
                                                           indice_neve_por_rio, ultimo_dia_do_inverno)
from xinjiang.analise_neve_xinjiang import neve_inverno_sazonal, referencia_neve_sazonal
from xinjiang.arquivo_neve_xinjiang import ler_neve_xinjiang

RECORTE_9_RIOS = Path(__file__).parent / "fixtures" / "xinjiang" / "neve_cabeceiras_9_rios_3_dias_2021_2026_recorte.csv"
NORTE, SUL = "North (Junggar)", "South (Tarim)"
PRIMEIRO_DEZ, DOIS_OUT = pd.Timestamp("2001-12-01"), pd.Timestamp("2001-10-02")


def indices() -> tuple[pd.DataFrame, pd.DataFrame]:
    sazonal = neve_inverno_sazonal(ler_neve_xinjiang(RECORTE_9_RIOS))
    referencia = referencia_neve_sazonal(sazonal, [2022, 2023, 2024, 2025, 2026])
    por_rio = indice_neve_por_rio(sazonal, referencia)
    return por_rio, indice_neve_por_regiao(por_rio)


def valor(tabela: pd.DataFrame, coluna: str, **filtro) -> float:
    linha = tabela
    for nome, v in filtro.items():
        linha = linha[linha[nome] == v]
    assert len(linha) == 1
    return linha[coluna].iloc[0]


def test_pct_do_manas_em_1_de_dezembro_conferido_a_mao():
    # Manas, 1/dez de 2021 a 2025: 5,0; 19,1; 6,0; 27,0; 15,0 → média 14,42 cm. Em 2026: 17,5 cm → 121,4%.
    por_rio, _ = indices()
    assert valor(por_rio, "neve_cm_media", rio="Manas", ano=2027, data_no_eixo=PRIMEIRO_DEZ) == pytest.approx(14.42)
    assert valor(por_rio, "pct_do_normal", rio="Manas", ano=2027, data_no_eixo=PRIMEIRO_DEZ) == pytest.approx(
        100 * 17.5 / 14.42)


def test_regiao_e_a_media_simples_dos_pct_dos_rios():
    # Norte, 1/dez/2026: Bortala 74,0%, Jing 103,5%, Kuytun 203,6%, Manas 121,4% → 125,6%. O Manas (~15 cm) pesa
    # o mesmo que o Jing (~65 cm): é o que a média em cm não faria.
    por_rio, por_regiao = indices()
    do_norte = por_rio[(por_rio["regiao"] == NORTE) & (por_rio["ano"] == 2027)
                       & (por_rio["data_no_eixo"] == PRIMEIRO_DEZ)]
    assert valor(por_regiao, "pct_do_normal", regiao=NORTE, ano=2027, data_no_eixo=PRIMEIRO_DEZ) == pytest.approx(
        do_norte["pct_do_normal"].mean())
    assert valor(por_regiao, "pct_do_normal", regiao=NORTE, ano=2027, data_no_eixo=PRIMEIRO_DEZ) == pytest.approx(
        125.63, abs=0.01)


def test_media_abaixo_do_piso_deixa_o_rio_sem_pct():
    # Yarkant, 2/out: média 0,40 cm, abaixo de 10% do pico do recorte (7,54 cm em 1/dez → piso 0,754 cm).
    por_rio, _ = indices()
    assert valor(por_rio, "neve_cm_media", rio="Yarkant (Taxkorgan)", ano=2027,
                 data_no_eixo=DOIS_OUT) == pytest.approx(0.40)
    assert pd.isna(valor(por_rio, "pct_do_normal", rio="Yarkant (Taxkorgan)", ano=2027, data_no_eixo=DOIS_OUT))


def test_regiao_com_um_rio_sem_pct_fica_vazia_nunca_media_parcial():
    # Sul, 2/out/2026: 4 dos 5 rios têm % (falta o Yarkant): a região fica vazia, não a média dos 4.
    _, por_regiao = indices()
    linha = por_regiao[(por_regiao["regiao"] == SUL) & (por_regiao["ano"] == 2027)
                       & (por_regiao["data_no_eixo"] == DOIS_OUT)]
    assert linha["rios_com_pct"].iloc[0] == 4 and linha["rios_na_regiao"].iloc[0] == 5
    assert pd.isna(linha["pct_do_normal"].iloc[0])


def test_zero_cm_com_media_acima_do_piso_e_zero_por_cento_nao_vazio():
    # Kaidu, 2/out/2026: 0,0 cm contra média de 3,02 cm (acima do piso): é 0% de verdade, não falta de dado.
    por_rio, _ = indices()
    assert valor(por_rio, "pct_do_normal", rio="Kaidu", ano=2027, data_no_eixo=DOIS_OUT) == 0.0


def test_pct_sem_teto():
    # Kaidu, 15/nov/2026: 31,0 cm contra média de 11,54 cm → 268,6%, mostrado como está.
    por_rio, _ = indices()
    assert valor(por_rio, "pct_do_normal", rio="Kaidu", ano=2027,
                 data_no_eixo=pd.Timestamp("2001-11-15")) == pytest.approx(268.63, abs=0.01)


def test_numero_do_topo_e_o_ultimo_dia_com_todos_os_rios():
    por_rio, por_regiao = indices()
    dia, pct = ultimo_dia_do_inverno(por_regiao, por_rio, SUL, 2027)
    assert dia == pd.Timestamp("2026-12-01")
    assert pct == pytest.approx(76.11, abs=0.01)


def test_eixo_y_nunca_abaixo_de_150_por_cento():
    _, por_regiao = indices()
    baixo, alto = dominio_y_indice(por_regiao)
    assert baixo == 0.0 and alto >= 150.0
