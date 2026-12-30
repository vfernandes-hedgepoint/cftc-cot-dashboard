"""Contas da tela do 公检: dias desde 1º de setembro, ritmo entre capturas e comparação com safras anteriores, e o %
da estimativa do USDA. Com os arquivos reais de 15/12/2026 copiados em tests/fixtures/xinjiang/ (robô do cottonchina,
Internet Archive e USDA PSD)."""

from pathlib import Path

import pandas as pd
import pytest

from xinjiang.analise_inspecao_algodao import (LIMIAR_ALERTA_RITMO_PCT, ORIGEM_ARCHIVE, ORIGEM_ROBO,
                                                       alerta_ritmo_inspecao, dias_desde_1_set,
                                                       referencia_ritmo_safras_anteriores,
                                                       percentual_da_estimativa_usda, pontos_inspecao,
                                                       ritmo_com_comparacao, ritmos_entre_cortes)
from xinjiang.arquivo_inspecao_algodao import ler_inspecao_algodao
from xinjiang.arquivo_inspecao_algodao_archive import ler_inspecao_algodao_archive
from xinjiang.arquivo_producao_usda_china import ler_producao_usda_china
from xinjiang.secao_inspecao_algodao import frase_alerta_ritmo

PASTA = Path(__file__).parent / "fixtures" / "xinjiang"
ROBO = PASTA / "inspecao_algodao_china_cottonchina_2026_12_15.csv"
ARCHIVE = PASTA / "inspecao_algodao_china_internet_archive_2026_12_15.csv"
USDA = PASTA / "producao_algodao_china_usda_psd_2026_12_15.csv"


def pontos() -> pd.DataFrame:
    return pontos_inspecao(ler_inspecao_algodao(ROBO), ler_inspecao_algodao_archive(ARCHIVE))


def test_dias_desde_1_set_conferidos_a_mao():
    # 14/12/2026 no ano 2026: set 30 + out 31 + nov 30 + 13 = 104. 12/01/2026 no ano 2025: 30+31+30+31+11 = 133.
    dias = dias_desde_1_set(pd.Series(pd.to_datetime(["2026-12-14", "2026-01-12"])), pd.Series([2026, 2025]))
    assert dias.tolist() == [104, 133]


def test_as_duas_origens_numa_tabela():
    p = pontos()
    assert set(p.loc[p["ano_algodao"] == 2026, "origem"]) == {ORIGEM_ROBO}
    assert set(p.loc[p["ano_algodao"] < 2026, "origem"]) == {ORIGEM_ARCHIVE}
    assert len(p) == 4 + 25


def test_ritmo_e_a_diferenca_dividida_pelos_dias_entre_os_cortes():
    # 10/12 → 13/12: (5.673,9 − 5.487,0) / 3 = 62,3 mil t/dia; 13 → 14/12: 5.732,2 − 5.673,9 = 58,3.
    ritmo = ritmos_entre_cortes(pontos()[pontos()["ano_algodao"] == 2026])
    assert ritmo["dias"].tolist() == [1, 3, 1]
    assert ritmo["mil_t_por_dia"].tolist() == pytest.approx([64.9, 62.3, 58.3], abs=0.05)


def test_comparacao_com_o_ponto_anterior_perto_da_mesma_data():
    # 21 → 22/12/2021 (dias 111 e 112 desde 1º/set): (4.226,5 − 4.153,6) / 1 = 72,9 mil t/dia; meio a 8 dias do
    # de 13 → 14/12/2026 (103,5). É o único intervalo curto (até 14 dias) de safra anterior a até 14 dias.
    comparado = ritmo_com_comparacao(pontos(), 2026)
    ultimo = comparado.iloc[-1]
    assert ultimo["ano_anterior"] == 2021
    assert ultimo["mil_t_por_dia_anterior"] == pytest.approx(72.9, abs=0.05)


def test_intervalo_longo_de_safra_anterior_nao_entra_no_ritmo():
    # 2025: 11/12/2025 → 12/01/2026 são 32 dias: fora (com 14 dias no máximo).
    anteriores = ritmos_entre_cortes(pontos()[pontos()["ano_algodao"] == 2025], maximo_dias=14)
    assert pd.Timestamp("2025-12-11") not in anteriores["inicio"].tolist()


def test_sem_ponto_anterior_perto_a_comparacao_fica_vazia():
    so_robo = pontos_inspecao(ler_inspecao_algodao(ROBO), None)
    comparado = ritmo_com_comparacao(so_robo, 2026)
    assert comparado["mil_t_por_dia_anterior"].isna().all()


def test_percentual_da_estimativa_do_usda():
    # 5.732,2 / 7.402,6 (34.000 mil fardos de 480 lb, revisão de dez/2026) = 77,4%.
    pct, linha = percentual_da_estimativa_usda(5732.2, ler_producao_usda_china(USDA), 2026)
    assert pct == pytest.approx(77.43, abs=0.01)
    assert linha["atualizacao_psd"] == "2026-12"
    assert percentual_da_estimativa_usda(5732.2, ler_producao_usda_china(USDA), 2030) is None



def test_alerta_ritmo_mais_lento_que_a_unica_safra_comparavel():
    # 13/12 → 14/12/2026: 58,3 mil t/dia contra 72,9 em 2021/22 (21/12 → 22/12), a única perto: 20% mais lento.
    alerta = alerta_ritmo_inspecao(pontos(), 2026)
    assert alerta["tipo"] == "lento"
    assert alerta["diferenca_pct"] == pytest.approx(-20.0, abs=0.1)
    assert alerta["referencia"]["ano_algodao"].tolist() == [2021]
    assert LIMIAR_ALERTA_RITMO_PCT == 15.0
    frase = frase_alerta_ritmo(alerta, 2026)
    assert frase.startswith("Ginning pace 20% slower than 2021/22 at this date (only comparable point).")
    assert "previous seasons" not in frase


def test_referencia_com_duas_safras_usa_uma_por_safra_e_a_media():
    # Dia 227 desde 1º/set: 2025 (14 → 15/04/2026, 0,0 mil t/dia) e 2023 (11 → 22/04/2024, 0,33) estão perto.
    referencia = referencia_ritmo_safras_anteriores(pontos(), 2026, 227)
    assert referencia["ano_algodao"].tolist() == [2025, 2023]
    # Dia 187: 2025 tem dois intervalos perto (185,5 e 188,5); entra só o mais perto, para não pesar dobrado.
    so_2025 = referencia_ritmo_safras_anteriores(pontos(), 2026, 187)
    assert so_2025["ano_algodao"].tolist() == [2025]
    assert so_2025["mil_t_por_dia"].item() == pytest.approx(1.56)  # 03 → 08/03/2026, meio em 185,5
    alerta = {"tipo": "rapido", "diferenca_pct": 50.0, "linha": alerta_ritmo_inspecao(pontos(), 2026)["linha"],
              "referencia": referencia, "media_referencia": referencia["mil_t_por_dia"].mean()}
    frase = frase_alerta_ritmo(alerta, 2026)
    assert "than the average of 2 earlier seasons at this date (0.2 thousand t/day)" in frase
    assert "2025/26, Apr 14 → Apr 15: 0.0; 2023/24, Apr 11 → Apr 22: 0.3" in frase


def test_alerta_ritmo_dentro_do_limiar_nao_avisa():
    # Com limiar de 25%, os 20% de 13 → 14/12 não avisam; com 15%, avisam (teste acima).
    assert alerta_ritmo_inspecao(pontos(), 2026, limiar_pct=25.0) is None


def test_alerta_ritmo_sem_historico_perto():
    so_robo = pontos_inspecao(ler_inspecao_algodao(ROBO), None)
    alerta = alerta_ritmo_inspecao(so_robo, 2026)
    assert alerta["tipo"] == "sem_historico"
    assert frase_alerta_ritmo(alerta, 2026).startswith("Ginning pace: not enough history to compare")
    assert alerta_ritmo_inspecao(so_robo, 2030) is None  # safra sem captura: sem ritmo, sem aviso
