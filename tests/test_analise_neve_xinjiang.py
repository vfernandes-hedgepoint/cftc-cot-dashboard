"""Contas da neve nas cabeceiras: inverno de cada data, 29/02 fora do eixo, média de referência e inverno em
andamento, com o recorte real do arquivo gravado em 07/12/2026 (Manas) em tests/fixtures/xinjiang/."""

from pathlib import Path

import pandas as pd
import pytest

from xinjiang.analise_neve_xinjiang import (ano_da_safra, dominio_y_neve, inverno_em_andamento,
                                                    invernos_no_arquivo, neve_inverno_sazonal,
                                                    referencia_neve_sazonal)
from xinjiang.arquivo_neve_xinjiang import ler_neve_xinjiang

RECORTE_CSV_MANAS = Path(__file__).parent / "fixtures" / "xinjiang" / "neve_cabeceiras_manas_recorte.csv"


def sazonal() -> pd.DataFrame:
    return neve_inverno_sazonal(ler_neve_xinjiang(RECORTE_CSV_MANAS))


def test_outubro_conta_para_a_safra_seguinte_e_marco_para_a_do_ano():
    datas = pd.Series(pd.to_datetime(["2025-10-01", "2025-12-31", "2026-03-01", "2026-06-30"]))
    assert ano_da_safra(datas).tolist() == [2026, 2026, 2026, 2026]


def test_julho_e_29_de_fevereiro_ficam_fora_do_inverno():
    s = sazonal()
    assert not (s["data"].dt.month == 7).any()
    assert not ((s["data"].dt.month == 2) & (s["data"].dt.day == 29)).any()
    # Todos os invernos caem nas mesmas datas do eixo: 1/mar de 2020 (bissexto) e de 2021 no mesmo ponto.
    primeiro_de_marco = s[(s["data"].dt.month == 3) & (s["data"].dt.day == 1)]
    assert primeiro_de_marco["data_no_eixo"].nunique() == 1


def test_media_dos_5_invernos_antes_de_2026_conferida_a_mao():
    # 1/mar no Manas: 2021 16,0; 2022 3,0; 2023 32,0; 2024 6,5; 2025 37,8 → média 19,06 cm.
    referencia = referencia_neve_sazonal(sazonal(), [2021, 2022, 2023, 2024, 2025])
    primeiro_de_marco = referencia[referencia["data_no_eixo"] == pd.Timestamp("2002-03-01")]
    assert primeiro_de_marco["neve_cm_media"].iloc[0] == pytest.approx(19.06)
    assert primeiro_de_marco["anos_referencia"].iloc[0] == "2021-2025"


def test_media_sem_um_dos_invernos_no_arquivo_e_none():
    # O arquivo começa em out/2017 (inverno 2018): a média de 2013-2017 não existe.
    assert referencia_neve_sazonal(sazonal(), [2013, 2014, 2015, 2016, 2017]) is None


def test_dia_que_falta_num_dos_invernos_fica_vazio_na_media():
    # O recorte do inverno 2027 só vai até 01/12/2026: em 1/mar a média com 2027 seria parcial e fica vazia.
    referencia = referencia_neve_sazonal(sazonal(), [2023, 2024, 2025, 2026, 2027])
    assert referencia[referencia["data_no_eixo"] == pd.Timestamp("2002-03-01")]["neve_cm_media"].isna().all()


def test_inverno_em_andamento_entra_so_com_a_safra_mais_nova_marcada():
    s = sazonal()
    assert invernos_no_arquivo(s)[0] == 2027
    anos_com_cor = [2026, 2025, 2024, 2023, 2022, 2021, 2020, 2019]
    assert inverno_em_andamento(s, anos_com_cor, [2026]) == 2027
    assert inverno_em_andamento(s, anos_com_cor, [2026, 2024]) == 2027
    assert inverno_em_andamento(s, anos_com_cor, [2025]) is None
    # Se o seletor já tiver o inverno mais novo (a safra dele começou), não há inverno a mais.
    assert inverno_em_andamento(s, [2027, 2026], [2027]) is None


def test_eixo_y_vai_de_zero_ao_maior_valor_do_rio_com_folga():
    s = sazonal()
    baixo, alto = dominio_y_neve(s)
    assert baixo == 0.0 and alto == pytest.approx(s["neve_cm"].max() * 1.08)
