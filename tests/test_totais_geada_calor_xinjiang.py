"""Totais de geada e calor por safra (gráfico 3 do Xinjiang), com o recorte real em tests/fixtures/xinjiang/: ERA5-Land
via Open-Meteo, Aksu e Kashgar (Sul) e Wusu (Norte), abr-out de 2021 a 2025, coletado em 25/11/2026."""

from pathlib import Path

import pandas as pd
import pytest

from xinjiang.analise_temperatura_xinjiang import (SITUACAO_COMPLETA, SITUACAO_EM_ANDAMENTO,
                                                           SITUACAO_NAO_COMECOU, SITUACAO_SEM_DADO,
                                                           indicadores_por_regiao, indicadores_safra_varios_anos,
                                                           referencia_geada_calor, totais_geada_calor,
                                                           ultimo_dia_de_todos_os_pontos)
from xinjiang.arquivo_temperatura_xinjiang import ler_temperatura_xinjiang

RECORTE_TEMPERATURA = Path(__file__).parent / "fixtures" / "xinjiang" / "temperatura_xinjiang_recorte.csv"
ANOS_DO_RECORTE = [2025, 2024, 2023, 2022, 2021]
SUL, NORTE = "South (Tarim)", "North (Junggar)"


@pytest.fixture(scope="module")
def temperatura():
    return ler_temperatura_xinjiang(RECORTE_TEMPERATURA)


def totais(temperatura: pd.DataFrame, anos=ANOS_DO_RECORTE) -> pd.DataFrame:
    pontos = indicadores_safra_varios_anos(temperatura, anos)
    return totais_geada_calor(indicadores_por_regiao(pontos), pontos, ultimo_dia_de_todos_os_pontos(temperatura))


def linha(tabela: pd.DataFrame, regiao: str, ano: int, indicador: str) -> pd.Series:
    achadas = tabela[(tabela["regiao"] == regiao) & (tabela["ano"] == ano) & (tabela["indicador"] == indicador)]
    assert len(achadas) == 1
    return achadas.iloc[0]


def contar_na_mao(temperatura, cidade, coluna, passou, inicio, fim) -> int:
    dias = temperatura[(temperatura["cidade"] == cidade) & temperatura["data"].between(inicio, fim)]
    return int(passou(dias[coluna]).sum())


def test_total_da_safra_fechada_e_a_contagem_da_janela(temperatura):
    tabela = totais(temperatura)
    # Contado direto do CSV: Aksu 2025 tem 5 dias de geada na primavera e 5 de calor (conferido também à mão
    # numa planilha, ver README).
    aksu_geada = contar_na_mao(temperatura, "Aksu", "tmin_c", lambda v: v <= 2.0, "2025-04-01", "2025-05-31")
    kashgar_geada = contar_na_mao(temperatura, "Kashgar", "tmin_c", lambda v: v <= 2.0, "2025-04-01", "2025-05-31")
    assert aksu_geada == 5
    geada = linha(tabela, SUL, 2025, "dias_geada_primavera")
    assert geada["situacao"] == SITUACAO_COMPLETA
    assert geada["dias"] == pytest.approx((aksu_geada + kashgar_geada) / 2)
    assert f"Aksu {aksu_geada}" in geada["por_cidade"] and f"Kashgar {kashgar_geada}" in geada["por_cidade"]
    calor_wusu = contar_na_mao(temperatura, "Wusu", "tmax_c", lambda v: v >= 35.0, "2025-07-01", "2025-08-31")
    assert linha(tabela, NORTE, 2025, "dias_calor")["dias"] == pytest.approx(calor_wusu)
    assert linha(tabela, SUL, 2025, "dias_calor")["ate"] == pd.Timestamp("2025-08-31")


def test_safra_em_andamento_conta_ate_o_ultimo_dia_e_janela_futura_fica_vazia(temperatura):
    cortada = temperatura[temperatura["data"] <= "2025-07-15"]
    tabela = totais(cortada)
    calor = linha(tabela, NORTE, 2025, "dias_calor")
    assert calor["situacao"] == SITUACAO_EM_ANDAMENTO and calor["ate"] == pd.Timestamp("2025-07-15")
    esperado = contar_na_mao(cortada, "Wusu", "tmax_c", lambda v: v >= 35.0, "2025-07-01", "2025-07-15")
    assert calor["dias"] == pytest.approx(esperado)
    outono = linha(tabela, NORTE, 2025, "dias_geada_outono")
    assert outono["situacao"] == SITUACAO_NAO_COMECOU and pd.isna(outono["dias"])
    assert linha(tabela, NORTE, 2025, "dias_geada_primavera")["situacao"] == SITUACAO_COMPLETA


def test_dia_vazio_na_janela_deixa_o_total_sem_dado_e_nunca_zero(temperatura):
    com_buraco = temperatura.copy()
    buraco = (com_buraco["cidade"] == "Wusu") & (com_buraco["data"] == "2025-09-15")
    com_buraco.loc[buraco, "tmin_c"] = float("nan")
    tabela = totais(com_buraco)
    outono = linha(tabela, NORTE, 2025, "dias_geada_outono")
    assert outono["situacao"] == SITUACAO_SEM_DADO and pd.isna(outono["dias"])
    # O buraco de setembro não mexe nas janelas que não o contêm.
    assert linha(tabela, NORTE, 2025, "dias_calor")["situacao"] == SITUACAO_COMPLETA


def test_ultimo_dia_e_o_do_ponto_mais_atrasado(temperatura):
    atrasado = temperatura[~((temperatura["cidade"] == "Kashgar") & (temperatura["data"] > "2025-08-10"))]
    assert ultimo_dia_de_todos_os_pontos(atrasado) == pd.Timestamp("2025-08-10")
    tabela = totais(atrasado)
    assert linha(tabela, SUL, 2025, "dias_calor")["situacao"] == SITUACAO_EM_ANDAMENTO


def test_media_de_referencia_so_com_todos_os_anos_fechados(temperatura):
    tabela = totais(temperatura)
    anos = [2021, 2022, 2023, 2024, 2025]
    referencia = referencia_geada_calor(tabela, anos)
    calor_sul = referencia[(referencia["regiao"] == SUL) & (referencia["indicador"] == "dias_calor")]
    esperado = sum(linha(tabela, SUL, ano, "dias_calor")["dias"] for ano in anos) / len(anos)
    assert calor_sul["dias_media"].iloc[0] == pytest.approx(esperado)
    assert calor_sul["anos_referencia"].iloc[0] == "2021-2025"
    # Ano que falta no arquivo (2020) ou janela em andamento: média vazia, nunca média dos anos que sobram.
    assert referencia_geada_calor(tabela, [2020, 2021, 2022, 2023, 2024])["dias_media"].isna().all()
    em_andamento = totais(temperatura[temperatura["data"] <= "2025-07-15"])
    calor = referencia_geada_calor(em_andamento, anos)
    assert calor.loc[calor["indicador"] == "dias_calor", "dias_media"].isna().all()
    assert calor.loc[calor["indicador"] == "dias_geada_primavera", "dias_media"].notna().all()
