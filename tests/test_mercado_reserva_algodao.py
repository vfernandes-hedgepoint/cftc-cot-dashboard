"""Leilão da reserva contra o mercado (CZCE), câmbio do Fed, estoque estimado, taxa de venda e programas anteriores,
com recortes reais em tests/fixtures/china_reserve/:
- vendas_reserva_programa_2026_52_pregoes.csv: o programa de 2026 inteiro (cópia de data/processed/china_reserve, 07/12/2026);
- czce_futuros_diario_2026_08_10.txt e _11.txt: arquivos diários da CZCE, bytes originais (o principal troca de
  CF609 para CF701 no dia 11);
- fed_h10_pacote_diario_lastobs121_2026_12_15.csv: pacote H.10 do Fed (26/06 a 11/12/2026, com "ND" em 07/09);
- programas_venda_reserva_usda_2026_12_15.csv: a tabela transcrita dos relatórios do USDA.
"""

from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from china_reserve.atualizar_czce_algodao import dias_que_faltam, juntar_futuros_czce, linhas_czce_do_dia, trava_futuros_czce
from china_reserve.atualizar_fed_h10_cambio import (juntar_cambio, observacoes_para_cobrir, primeiro_dia_sem_cambio,
                                                  tabela_cambio, trava_cambio)
from china_reserve.testar_acesso_fed_h10 import ler_cny_do_pacote_h10
from china_reserve.analise_mercado_reserva import (centavos_por_libra_sem_iva, contrato_principal_czce,
                                                     estoque_estimado_reserva, leilao_contra_mercado, taxas_de_venda)
from china_reserve.arquivo_mercado_reserva import (gravar_cambio_fed, gravar_futuros_czce, ler_cambio_fed,
                                                     ler_futuros_czce, ler_programas_usda, padronizar_futuros_czce)
from china_reserve.arquivo_reserva_algodao import ler_vendas_reserva

PASTA = Path(__file__).parent / "fixtures" / "china_reserve"
COLETA = date(2026, 12, 15)


@pytest.fixture
def vendas():
    return ler_vendas_reserva(PASTA / "vendas_reserva_programa_2026_52_pregoes.csv")


@pytest.fixture
def futuros():
    linhas = []
    for dia in (date(2026, 8, 10), date(2026, 8, 11)):
        texto = (PASTA / f"czce_futuros_diario_{dia:%Y_%m_%d}.txt").read_bytes().decode("utf-8-sig")
        linhas += linhas_czce_do_dia(texto, dia, COLETA)
    return padronizar_futuros_czce(pd.DataFrame(linhas))


@pytest.fixture
def texto_fed():
    return (PASTA / "fed_h10_pacote_diario_lastobs121_2026_12_15.csv").read_text(encoding="utf-8")


@pytest.fixture
def cambio(texto_fed):
    return tabela_cambio(ler_cny_do_pacote_h10(texto_fed), COLETA)


def test_le_o_arquivo_da_czce_com_ajuste_e_posicao(futuros):
    dia = futuros[futuros["data_pregao"] == "2026-08-10"].set_index("contrato")
    assert list(dia.index) == ["CF609", "CF611", "CF701", "CF703", "CF705", "CF707"]
    assert dia.loc["CF609", "ajuste_yuan_t"] == 16250.0
    assert dia.loc["CF609", "posicao_aberta_lotes"] == 329388.0


def test_principal_e_o_de_maior_posicao_e_a_troca_fica_marcada(futuros):
    principal = contrato_principal_czce(futuros).set_index("data_pregao")
    # 10/08: CF609 329.388 lotes contra CF701 328.525 (quase empate); 11/08: CF701 351.851 contra CF609 306.459.
    assert principal.loc["2026-08-10", "contrato"] == "CF609"
    assert not principal.loc["2026-08-10", "troca_contrato"]
    assert principal.loc["2026-08-11", "contrato"] == "CF701"
    assert principal.loc["2026-08-11", "troca_contrato"]
    assert principal.loc["2026-08-11", "contrato_anterior"] == "CF609"
    assert principal.loc["2026-08-11", "ajuste_yuan_t"] == 16700.0


def test_centavos_por_libra_tira_o_iva_e_usa_o_cambio_do_dia():
    # 20/07/2026: leilão 3128 de 18.084 yuan/t, Fed 6,7668 yuan por dólar.
    valor = centavos_por_libra_sem_iva(pd.Series([18084.0]), pd.Series([6.7668])).iloc[0]
    assert valor == pytest.approx(111.2117, abs=1e-3)


def test_leilao_contra_mercado_deixa_vazio_o_dia_sem_cambio_e_sem_bolsa(vendas, futuros, cambio):
    precos = leilao_contra_mercado(vendas, contrato_principal_czce(futuros), cambio).set_index("data_pregao")
    assert precos.loc["2026-07-20", "leilao_c_lb"] == pytest.approx(111.2117, abs=1e-3)
    assert pd.isna(precos.loc["2026-09-07", "cny_por_usd"])  # "ND" do Fed (Labor Day)
    assert pd.isna(precos.loc["2026-09-07", "leilao_c_lb"])  # nunca o câmbio do dia anterior
    assert pd.isna(precos.loc["2026-07-20", "ajuste_yuan_t"])  # sem linha da CZCE no recorte: vazio, não estimado
    assert precos.loc["2026-08-11", "diferenca_yuan_t"] == 17756.0 - 16700.0  # leilão 3128 menos o CF701
    assert precos["troca_contrato"].sum() == 1


def test_estoque_estimado_parte_de_15_e_termina_perto_dos_13_do_usda(vendas):
    estoque = estoque_estimado_reserva(vendas)
    assert estoque["estoque_milhoes_fardos"].iloc[0] == pytest.approx(14.96323, abs=1e-5)  # 8.006,078 t vendidas
    assert estoque["vendido_acumulado_t"].iloc[-1] == pytest.approx(409041.7651, abs=1e-3)
    assert estoque["estoque_milhoes_fardos"].iloc[-1] == pytest.approx(13.121, abs=1e-3)


def test_taxa_acumulada_bate_com_a_que_o_cnce_escreve(vendas):
    taxas = taxas_de_venda(vendas).set_index("data_pregao")
    assert taxas.loc["2026-09-17", "taxa_venda_pct"] == 80.9
    informada = vendas.set_index("data_pregao")["taxa_acumulada_informada_pct"]
    # O CNCE arredonda para 2 casas.
    assert taxas.loc["2026-09-29", "taxa_acumulada_pct"] == pytest.approx(informada.loc["2026-09-29"], abs=0.006)
    assert taxas.loc["2026-09-17", "taxa_acumulada_pct"] == pytest.approx(informada.loc["2026-09-17"], abs=0.006)


def test_fed_le_o_rotulo_com_espaco_no_fim(texto_fed):
    # Bug de 15/12/2026: com lastobs=121 o rótulo veio "Unique Identifier: " e o leitor dizia "ausente".
    assert '"Unique Identifier: "' in texto_fed
    serie = dict(ler_cny_do_pacote_h10(texto_fed))
    assert serie[date(2026, 7, 20)] == 6.7668
    assert serie[date(2026, 9, 29)] == 6.703
    assert serie[date(2026, 9, 7)] is None


def test_cambio_nd_e_preenchido_quando_o_fed_publica_e_valor_antigo_fica(cambio):
    antigo = cambio[cambio["data"] <= "2026-09-30"]
    novo = cambio[cambio["data"] >= "2026-09-01"].copy()
    novo.loc[novo["data"] == "2026-09-07", "cny_por_usd"] = 7.0  # caso hipotético: o Fed preencheu o ND
    novo.loc[novo["data"] == "2026-09-29", "cny_por_usd"] = 9.9  # um valor já gravado não é trocado
    juntado = juntar_cambio(antigo, novo).set_index("data")
    assert juntado.loc["2026-09-07", "cny_por_usd"] == 7.0
    assert juntado.loc["2026-09-29", "cny_por_usd"] == 6.703
    assert len(juntado) == len(cambio)
    assert trava_cambio(cambio, cambio.iloc[:-1]) is not None


def test_cambio_pede_observacoes_desde_o_pregao_sem_cambio(vendas, cambio):
    dias = sorted(set(vendas["data_pregao"].dt.date))
    assert primeiro_dia_sem_cambio(dias, None) == date(2026, 7, 20)
    # 20/09/2026 (domingo de pregão na China) não tem linha no Fed.
    assert primeiro_dia_sem_cambio(dias, cambio) == date(2026, 9, 20)
    assert observacoes_para_cobrir(date(2026, 7, 20), date(2026, 12, 15)) == 121
    assert observacoes_para_cobrir(date(2026, 12, 14), date(2026, 12, 15)) == 30


def test_czce_juntar_nao_troca_dia_lido_e_trava_arquivo_menor(futuros):
    dia_10 = futuros[futuros["data_pregao"] == "2026-08-10"]
    alterado = futuros.copy()
    alterado["ajuste_yuan_t"] = 1.0
    juntado = juntar_futuros_czce(dia_10, alterado.to_dict("records"))
    assert juntado.loc[juntado["contrato"] == "CF609", "ajuste_yuan_t"].tolist() == [16250.0, 1.0]
    assert trava_futuros_czce(futuros, dia_10) is not None
    assert dias_que_faltam([date(2026, 8, 10), date(2026, 8, 12)], futuros) == [date(2026, 8, 12)]


def test_futuros_e_cambio_voltam_iguais_do_arquivo(tmp_path, futuros, cambio):
    gravar_futuros_czce(futuros, tmp_path / "f.csv")
    gravar_cambio_fed(cambio, tmp_path / "c.csv")
    pd.testing.assert_frame_equal(ler_futuros_czce(tmp_path / "f.csv"), futuros)
    pd.testing.assert_frame_equal(ler_cambio_fed(tmp_path / "c.csv"), cambio)


def test_programas_usda_guardam_as_divergencias_e_o_texto():
    programas = ler_programas_usda(PASTA / "programas_venda_reserva_usda_2026_12_15.csv")
    por_ano = programas.groupby("programa")["vendido_t"].apply(list)
    assert por_ano["2018"] == ["2,510,000", "3,220,000"]
    assert por_ano["2023"] == ["884,700", "880,000"]
    assert programas.loc[programas["programa"] == "2015", "ofertado_t"].item() == "more than 1,000,000"
    assert programas.loc[programas["programa"] == "2016", "ofertado_t"].item() == ""
    assert programas["link"].str.startswith("https://").all()
    assert (programas["trecho"] != "").all()
