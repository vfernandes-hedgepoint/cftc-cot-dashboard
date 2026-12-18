"""Leitura das páginas da GACC, com recortes reais em tests/fixtures/china_imports/ (valores conferidos na página)."""

from datetime import date
from pathlib import Path

import pytest

from china_imports.gacc_tabela_14 import (URL_INDICE_ANO_CORRENTE, GaccNaoRespondeu,
                                        achar_links_tabela_14_por_mes, baixar_pagina_gacc,
                                        extrair_linha_cotton)

PASTA_RECORTES = Path(__file__).parent / "fixtures" / "china_imports"


def ler_recorte(nome: str) -> str:
    return (PASTA_RECORTES / nome).read_text(encoding="utf-8")


def test_indice_traz_um_link_por_mes_publicado_e_ignora_mes_sem_link():
    links = achar_links_tabela_14_por_mes(ler_recorte("gacc_indice_2026.html"), URL_INDICE_ANO_CORRENTE)
    assert sorted(links) == list(range(1, 10))  # out-dez/2026 aparecem sem link
    assert links[9] == "http://english.customs.gov.cn/Statics/34406857-c7a7-478a-bf26-8f7f4b64c635.html"


@pytest.mark.parametrize("recorte, esperado", [
    # formato normal: mês, acumulado e variação a/a
    ("gacc_tabela14_2026_09.html", dict(
        ano=2026, mes_numero=9, data_publicacao=date(2026, 10, 27),
        volume_toneladas=50_000, valor_mil_usd=103_756, acumulado_ano_toneladas=1_160_000,
        acumulado_ano_valor_mil_usd=2_002_692, variacao_aa_quantidade_pct=-42.6, variacao_aa_valor_pct=-39.0)),
    # janeiro sem coluna de acumulado: o acumulado é o próprio mês
    ("gacc_tabela14_2026_01.html", dict(
        ano=2026, mes_numero=1, data_publicacao=date(2026, 2, 6),
        volume_toneladas=210_000, valor_mil_usd=347_022, acumulado_ano_toneladas=210_000,
        acumulado_ano_valor_mil_usd=347_022, variacao_aa_quantidade_pct=38.5, variacao_aa_valor_pct=24.2)),
    # jan+fev/2020 publicados juntos: só o acumulado; o mês e o % (que é do acumulado) ficam vazios
    ("gacc_tabela14_2020_02.html", dict(
        ano=2020, mes_numero=2, data_publicacao=date(2020, 3, 24),
        volume_toneladas=None, valor_mil_usd=None, acumulado_ano_toneladas=410_000,
        acumulado_ano_valor_mil_usd=718_748, variacao_aa_quantidade_pct=None, variacao_aa_valor_pct=None)),
    # fev/2022: a linha Cotton começa com uma célula vazia
    ("gacc_tabela14_2022_02.html", dict(
        ano=2022, mes_numero=2, data_publicacao=date(2022, 3, 18),
        volume_toneladas=190_000, valor_mil_usd=455_924, acumulado_ano_toneladas=410_000,
        acumulado_ano_valor_mil_usd=1_018_836, variacao_aa_quantidade_pct=-36.1, variacao_aa_valor_pct=-10.2)),
])
def test_linha_cotton_nos_formatos_da_gacc(recorte, esperado):
    linha = extrair_linha_cotton(ler_recorte(recorte))
    assert {chave: linha[chave] for chave in esperado} == esperado


def test_data_no_formato_antigo_mes_dia_ano():
    # Bug: páginas de 2018 a meados de 2020 trazem "08/15/2018" e a data saía vazia.
    linha = extrair_linha_cotton(ler_recorte("gacc_tabela14_2018_01.html"))
    assert linha["data_publicacao"] == date(2018, 8, 15)
    assert (linha["ano"], linha["mes_numero"], linha["volume_toneladas"]) == (2018, 1, 130_000)


@pytest.mark.parametrize("url", ["https://english.customs.gov.cn/statics/report/monthly.html",
                                 "http://exemplo.com/statics/report/monthly.html"])
def test_recusa_link_fora_da_gacc_sem_ir_a_rede(url):
    with pytest.raises(GaccNaoRespondeu, match="fora da GACC"):
        baixar_pagina_gacc(url)
