"""Acumulado no ano (comercial e civil), com recortes reais do CSV em tests/fixtures/china_imports/."""

from pathlib import Path

import pandas as pd

from china_imports.analise_importacoes_china import (ANO_CIVIL, ANO_COMERCIAL, acumulado_por_ano,
                                                     anos_mais_recentes, ordem_dos_meses)
from china_imports.arquivo_importacoes_china import ler_importacoes_china

PASTA_RECORTES = Path(__file__).parent / "fixtures" / "china_imports"
# jan/2024 a jul/2025, já com o Comtrade em set-out/2024
COM_COMTRADE = ler_importacoes_china(PASTA_RECORTES / "importacoes_china_recorte_2024_2025.csv")
# só GACC: set-out/2024 vazios
SO_GACC = ler_importacoes_china(PASTA_RECORTES / "importacoes_china_recorte.csv")


def acumulado_em(acumulado: pd.DataFrame, ano: str, mes: str) -> float:
    return acumulado.loc[(acumulado["ano"] == ano) & (acumulado["mes"] == mes), "acumulado_toneladas"].item()


def test_ano_comercial_soma_os_meses_de_agosto_a_julho():
    acumulado = acumulado_por_ano(COM_COMTRADE, ANO_COMERCIAL)
    assert acumulado_em(acumulado, "2024/25", "2024-08-01") == 150_000
    assert acumulado_em(acumulado, "2024/25", "2024-09-01") == 150_000 + 117_256  # set/2024 do Comtrade
    assert acumulado_em(acumulado, "2024/25", "2025-07-01") == 1_142_976


def test_ano_comercial_que_comeca_antes_da_serie_fica_de_fora():
    # o recorte começa em jan/2024: o 2023/24 não tem ago-dez/2023
    assert set(acumulado_por_ano(COM_COMTRADE, ANO_COMERCIAL)["ano"]) == {"2024/25"}


def test_ano_comercial_para_no_primeiro_mes_vazio():
    acumulado = acumulado_por_ano(SO_GACC, ANO_COMERCIAL)
    assert acumulado_em(acumulado, "2024/25", "2024-08-01") == 150_000
    # set/2024 vazio: dali em diante o acumulado do ano não existe, mesmo com nov e dez publicados
    depois = acumulado[(acumulado["ano"] == "2024/25") & (acumulado["mes"] >= "2024-09-01")]
    assert len(depois) == 4 and depois["acumulado_toneladas"].isna().all()


def calculado_em(acumulado: pd.DataFrame, mes: str) -> bool:
    return bool(acumulado.loc[acumulado["mes"] == mes, "acumulado_calculado"].item())


def test_ano_civil_usa_o_oficial_e_completa_com_ultimo_oficial_mais_comtrade():
    acumulado = acumulado_por_ano(COM_COMTRADE, ANO_CIVIL)
    assert acumulado_em(acumulado, "2024", "2024-08-01") == 2_150_000  # oficial da GACC
    # set-out/2024: GACC não publicou; acumulado oficial de ago + meses do Comtrade, marcado
    assert acumulado_em(acumulado, "2024", "2024-09-01") == 2_150_000 + 117_256
    assert acumulado_em(acumulado, "2024", "2024-10-01") == 2_150_000 + 117_256 + 105_720
    assert calculado_em(acumulado, "2024-09-01") and calculado_em(acumulado, "2024-10-01")
    # nov volta ao oficial
    assert acumulado_em(acumulado, "2024", "2024-11-01") == 2_480_000 and not calculado_em(acumulado, "2024-11-01")


def test_ano_civil_sem_comtrade_deixa_o_buraco_vazio():
    acumulado = acumulado_por_ano(SO_GACC, ANO_CIVIL)
    # sem o mês do Comtrade não há como encadear: a linha existe vazia para o gráfico quebrar ali
    assert pd.isna(acumulado_em(acumulado, "2024", "2024-09-01"))
    assert pd.isna(acumulado_em(acumulado, "2024", "2024-10-01"))
    assert pd.isna(acumulado_em(acumulado, "2020", "2020-01-01"))
    assert acumulado_em(acumulado, "2020", "2020-02-01") == 410_000  # acumulado jan-fev oficial


def test_ordem_dos_meses_e_anos_mais_recentes():
    assert ordem_dos_meses(ANO_COMERCIAL)[0] == "Aug" and ordem_dos_meses(ANO_COMERCIAL)[-1] == "Jul"
    assert ordem_dos_meses(ANO_CIVIL)[0] == "Jan"
    acumulado = acumulado_por_ano(COM_COMTRADE, ANO_CIVIL)
    assert acumulado.loc[acumulado["mes"] == "2024-08-01", "posicao_no_ano"].item() == 8
    assert anos_mais_recentes(acumulado, 5) == ["2025", "2024"]
    assert anos_mais_recentes(acumulado, 1) == ["2025"]
