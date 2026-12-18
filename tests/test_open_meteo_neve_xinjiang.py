"""Leitura da neve horária do Open-Meteo (ERA5-Land) e média do dia local, com respostas reais salvas em
tests/fixtures/xinjiang/ (Manas e Sary-Jaz, coletadas em 07/12/2026): fim de fev/2024 (com o 29/02) e o fim da série,
em que o último dia publicado vem pela metade."""

import json
from pathlib import Path

import pandas as pd
import pytest

from xinjiang.open_meteo_neve_xinjiang import conferir_formato_neve, extrair_neve_diaria
from xinjiang.open_meteo_xinjiang import OpenMeteoFormatoInesperado
from xinjiang.arquivo_neve_xinjiang import ler_neve_xinjiang

PASTA = Path(__file__).parent / "fixtures" / "xinjiang"
FEVEREIRO_2024 = PASTA / "open_meteo_neve_manas_sary_jaz_2024_02_28_a_03_01.json"
FIM_DA_SERIE = PASTA / "open_meteo_neve_manas_sary_jaz_2026_11_29_a_12_07.json"
RECORTE_CSV_MANAS = PASTA / "neve_cabeceiras_manas_recorte.csv"


def respostas(caminho: Path) -> list[dict]:
    return json.loads(caminho.read_text(encoding="utf-8"))


def test_media_do_dia_bate_com_o_arquivo_gravado_inclusive_no_29_de_fevereiro():
    manas = extrair_neve_diaria(respostas(FEVEREIRO_2024)[0])
    assert manas["data"].dt.strftime("%Y-%m-%d").tolist() == ["2024-02-28", "2024-02-29", "2024-03-01"]
    arquivo = ler_neve_xinjiang(RECORTE_CSV_MANAS).set_index("data")["neve_cm"]
    for linha in manas.itertuples():
        assert linha.neve_cm == arquivo[linha.data]


def test_media_das_24_horas_conferida_a_mao():
    corpo = respostas(FEVEREIRO_2024)[0]
    horas_do_dia = corpo["hourly"]["snow_depth"][:24]  # 28/02/2024, dia local
    esperado = round(sum(horas_do_dia) / 24 * 100, 1)
    assert extrair_neve_diaria(corpo)["neve_cm"].iloc[0] == esperado


def test_dia_final_pela_metade_sai_e_a_serie_termina_no_ultimo_dia_completo():
    # Na resposta real, 02/12/2026 tem só as 6 primeiras horas: a média delas seria outro número.
    for corpo in respostas(FIM_DA_SERIE):
        diaria = extrair_neve_diaria(corpo)
        assert diaria["data"].max() == pd.Timestamp("2026-12-01")
        assert diaria["neve_cm"].notna().all()
    assert extrair_neve_diaria(respostas(FIM_DA_SERIE)[0])["neve_cm"].iloc[-1] == 17.5  # o mesmo do arquivo


def test_dia_com_hora_faltando_no_meio_fica_vazio_e_nao_some():
    # Sem caso real de hora faltando no meio da série: a resposta real de fev/2024 com o 29/02 só nas 6 primeiras
    # horas (como veio o 02/12/2026 no fim da série) reproduz a situação sem inventar valor.
    corpo = respostas(FEVEREIRO_2024)[0]
    manter = list(range(0, 24)) + list(range(24, 30)) + list(range(48, 72))
    corpo["hourly"] = {chave: [lista[i] for i in manter] for chave, lista in corpo["hourly"].items()}
    diaria = extrair_neve_diaria(corpo)
    assert diaria["data"].dt.strftime("%Y-%m-%d").tolist() == ["2024-02-28", "2024-02-29", "2024-03-01"]
    assert diaria["neve_cm"].isna().tolist() == [False, True, False]


def test_unidade_diferente_de_metro_e_erro():
    corpo = respostas(FEVEREIRO_2024)[0]
    corpo["hourly_units"]["snow_depth"] = "cm"
    with pytest.raises(OpenMeteoFormatoInesperado):
        conferir_formato_neve(corpo)


def test_resposta_sem_a_variavel_e_erro():
    corpo = respostas(FEVEREIRO_2024)[0]
    del corpo["hourly"]["snow_depth"]
    with pytest.raises(OpenMeteoFormatoInesperado):
        extrair_neve_diaria(corpo)


def test_pedido_confere_uma_resposta_por_ponto_e_a_celula_de_cada_uma(monkeypatch):
    # A resposta real de 2 pontos (Manas, Sary-Jaz) no lugar do pedido: a ordem trocada ou um ponto a menos é erro,
    # senão a neve de um rio seria gravada no outro sem ninguém perceber.
    import xinjiang.open_meteo_neve_xinjiang as cliente
    from datetime import date
    monkeypatch.setattr(cliente, "pedir_open_meteo", lambda parametros, timeout_s: respostas(FEVEREIRO_2024))
    inicio, fim = date(2024, 2, 28), date(2024, 3, 1)
    corpos, _ = cliente.baixar_neve_open_meteo([(43.5, 85.6), (42.2, 79.1)], inicio, fim)
    assert len(corpos) == 2
    with pytest.raises(OpenMeteoFormatoInesperado, match="pedi a célula"):
        cliente.baixar_neve_open_meteo([(42.2, 79.1), (43.5, 85.6)], inicio, fim)
    with pytest.raises(OpenMeteoFormatoInesperado, match="respostas"):
        cliente.baixar_neve_open_meteo([(43.5, 85.6), (42.2, 79.1), (43.0, 84.1)], inicio, fim)
