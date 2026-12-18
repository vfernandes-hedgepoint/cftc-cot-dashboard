"""Primeira rodada do dia UTC (alarme "sem corte novo" do robô do 公检), com a lista real das rodadas do workflow
salva em 15/12/2026 com `gh run list --workflow capturar_producao.yml --limit 30 --json databaseId,createdAt,event`
(tests/fixtures/xinjiang/). Origem: em 13 e 15/12/2026 o cron não rodou nenhuma vez entre 01:00 e 01:59 UTC, e o alarme
amarrado a essa hora ficaria calado o dia inteiro."""

import json
from pathlib import Path

from xinjiang.primeira_rodada_do_dia_github import e_primeira_rodada_do_dia, primeira_rodada_do_dia_no_github

LISTA_REAL = Path(__file__).parent / "fixtures" / "xinjiang" / "gh_run_list_capturar_producao_2026_12_15_recorte.json"
RODADA_00H23_DE_15_12 = 49428583469  # a primeira de 15/12 (a seguinte foi às 02:56: nenhuma na hora 01)
RODADA_02H56_DE_15_12 = 49450920374
RODADA_00H11_DE_14_12 = 49183385749


def rodadas() -> list[dict]:
    return json.loads(LISTA_REAL.read_text(encoding="utf-8"))


def test_a_rodada_das_00h23_de_15_12_e_a_primeira_do_dia_mesmo_fora_da_hora_01():
    assert e_primeira_rodada_do_dia(rodadas(), RODADA_00H23_DE_15_12) is True


def test_a_rodada_seguinte_do_mesmo_dia_nao_e_a_primeira():
    assert e_primeira_rodada_do_dia(rodadas(), RODADA_02H56_DE_15_12) is False


def test_rodada_do_dia_anterior_nao_conta_contra_a_primeira_de_hoje():
    # A das 22:23 de 13/12 é anterior, mas de outro dia UTC.
    assert e_primeira_rodada_do_dia(rodadas(), RODADA_00H11_DE_14_12) is True


def test_rodada_fora_da_lista_e_desconhecida():
    assert e_primeira_rodada_do_dia(rodadas(), 1) is None


def test_no_robo_sem_lista_ou_sem_a_rodada_trata_como_primeira(tmp_path):
    # Um vermelho a mais é melhor que um alarme calado.
    assert primeira_rodada_do_dia_no_github(str(tmp_path / "nao_existe.json"), "49450920374")[0] is True
    assert primeira_rodada_do_dia_no_github(str(LISTA_REAL), "1")[0] is True
    quebrada = tmp_path / "quebrada.json"
    quebrada.write_text("{não é json", encoding="utf-8")
    assert primeira_rodada_do_dia_no_github(str(quebrada), "49450920374")[0] is True


def test_no_robo_com_a_lista_real_decide_pela_lista():
    assert primeira_rodada_do_dia_no_github(str(LISTA_REAL), str(RODADA_02H56_DE_15_12)) == (
        False, "não é a primeira rodada do dia UTC")
