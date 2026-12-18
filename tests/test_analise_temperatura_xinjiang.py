"""Contas do índice de temperatura de Xinjiang (GDD, geada, calor), com o recorte real em tests/fixtures/xinjiang/:
ERA5-Land via Open-Meteo, Aksu e Kashgar (Sul) e Wusu (Norte), abr-out de 2021 a 2025, coletado em 25/11/2026."""

from pathlib import Path

import pandas as pd
import pytest

from xinjiang.analise_temperatura_xinjiang import (anos_com_safra, anos_referencia_padrao, gdd_sazonal,
                                                           indicadores_por_regiao, indicadores_safra_por_ponto,
                                                           indicadores_safra_varios_anos, media_referencia,
                                                           referencia_gdd_sazonal, tmin_tmax_sazonal)
from xinjiang.arquivo_temperatura_xinjiang import ler_temperatura_xinjiang

RECORTE_TEMPERATURA = Path(__file__).parent / "fixtures" / "xinjiang" / "temperatura_xinjiang_recorte.csv"


@pytest.fixture(scope="module")
def temperatura():
    return ler_temperatura_xinjiang(RECORTE_TEMPERATURA)


def valor_no_dia(indicadores: pd.DataFrame, cidade: str, dia: str, coluna: str):
    linha = indicadores[(indicadores["cidade"] == cidade) & (indicadores["data"] == dia)]
    assert len(linha) == 1
    return linha.iloc[0][coluna]


def test_gdd_base_10_conferido_a_mao(temperatura):
    ind = indicadores_safra_por_ponto(temperatura, 2025)
    # Aksu: 01/04 (−1,1; 15,5) → 0; 02/04 (1,7; 18,4) → 0,05; 03/04 (0,5; 19,8) → 0,15; 04/04 (1,5; 19,6) → 0,55
    assert valor_no_dia(ind, "Aksu", "2025-04-01", "gdd_acumulado") == pytest.approx(0.0)
    assert valor_no_dia(ind, "Aksu", "2025-04-04", "gdd_acumulado") == pytest.approx(0.75)
    # Wusu: 01/04 (1,6; 13,9) → 0; 02/04 (4,9; 14,1) → 0; 03/04 (6,1; 15,1) → 0,6
    assert valor_no_dia(ind, "Wusu", "2025-04-03", "gdd_acumulado") == pytest.approx(0.6)


def test_safra_vai_de_1_abr_a_31_out_em_todo_ano(temperatura):
    ind = indicadores_safra_varios_anos(temperatura, [2024, 2025])  # 2024 é bissexto
    for ano in (2024, 2025):
        aksu = ind[(ind["cidade"] == "Aksu") & (ind["ano"] == ano)]
        assert len(aksu) == 214
        assert aksu["data"].min() == pd.Timestamp(f"{ano}-04-01")
        assert aksu["data"].max() == pd.Timestamp(f"{ano}-10-31")


def test_limites_de_geada_e_calor_contam_o_proprio_limite(temperatura):
    ind = indicadores_safra_por_ponto(temperatura, 2025)
    # Kashgar: Tmin 0,4 (01/04), 2,0 (02/04, conta: ≤ 2,0), 3,4 (03/04, não conta)
    assert valor_no_dia(ind, "Kashgar", "2025-04-02", "dias_geada_primavera") == 2
    assert valor_no_dia(ind, "Kashgar", "2025-04-03", "dias_geada_primavera") == 2
    # Aksu: Tmax 34,9 em 29/07 não conta; 35,0 em 30/07 conta (≥ 35,0)
    antes = valor_no_dia(ind, "Aksu", "2025-07-28", "dias_calor")
    assert valor_no_dia(ind, "Aksu", "2025-07-29", "dias_calor") == antes
    assert valor_no_dia(ind, "Aksu", "2025-07-30", "dias_calor") == antes + 1


def test_contagem_fica_parada_fora_da_janela(temperatura):
    ind = indicadores_safra_por_ponto(temperatura, 2025)
    aksu = ind[ind["cidade"] == "Aksu"].set_index("data")
    # geada de primavera só em abr-mai; calor só em jul-ago; geada de outono começa em 1/set
    assert aksu.loc["2025-10-31", "dias_geada_primavera"] == aksu.loc["2025-05-31", "dias_geada_primavera"]
    assert aksu.loc["2025-06-30", "dias_calor"] == 0
    assert aksu.loc["2025-10-31", "dias_calor"] == aksu.loc["2025-08-31", "dias_calor"]
    assert aksu.loc["2025-08-31", "dias_geada_outono"] == 0


def test_dia_faltando_deixa_o_acumulado_vazio_sem_interpolar(temperatura):
    sem_um_dia = temperatura.drop(temperatura.index[(temperatura["cidade"] == "Aksu")
                                                    & (temperatura["data"] == "2025-04-02")])
    ind = indicadores_safra_por_ponto(sem_um_dia, 2025)
    assert valor_no_dia(ind, "Aksu", "2025-04-01", "gdd_acumulado") == pytest.approx(0.0)
    assert pd.isna(valor_no_dia(ind, "Aksu", "2025-04-02", "gdd_acumulado"))
    assert pd.isna(valor_no_dia(ind, "Aksu", "2025-10-31", "gdd_acumulado"))
    assert pd.isna(valor_no_dia(ind, "Aksu", "2025-05-31", "dias_geada_primavera"))
    # o dia faltando é em abril: a contagem de calor (jul-ago) não é afetada
    assert pd.notna(valor_no_dia(ind, "Aksu", "2025-08-31", "dias_calor"))
    # e a região fica vazia (não vira a média só de Kashgar)
    regiao = indicadores_por_regiao(ind).set_index(["regiao", "data"])
    assert pd.isna(regiao.loc[("South (Tarim)", "2025-04-02"), "gdd_acumulado"])
    assert pd.notna(regiao.loc[("North (Junggar)", "2025-04-02"), "gdd_acumulado"])


def test_regiao_e_media_simples_dos_pontos(temperatura):
    regiao = indicadores_por_regiao(indicadores_safra_por_ponto(temperatura, 2025)).set_index(["regiao", "data"])
    sul = regiao.loc[("South (Tarim)", "2025-04-03")]
    # geada de primavera até 03/04: Aksu 3 dias, Kashgar 2 → 2,5 "average days per point"
    assert sul["dias_geada_primavera"] == pytest.approx(2.5)
    assert sul["pontos"] == 2
    # Tmin/Tmax diárias da região (gráfico sazonal): Aksu (0,5; 19,8) e Kashgar (3,4; 22,8) em 03/04
    assert sul["tmin_c"] == pytest.approx(1.95)
    assert sul["tmax_c"] == pytest.approx(21.3)
    assert regiao.loc[("North (Junggar)", "2025-04-03"), "pontos"] == 1


def test_sazonal_leva_outros_anos_para_o_calendario_do_destacado(temperatura):
    regiao = indicadores_por_regiao(indicadores_safra_varios_anos(temperatura, [2024, 2025]))
    sazonal = tmin_tmax_sazonal(regiao, 2025)
    # 2024 é bissexto, mas a safra não tem fevereiro: 15/07/2024 vai para 15/07/2025, com o valor de 2024
    linha = sazonal[(sazonal["regiao"] == "North (Junggar)") & (sazonal["data"] == "2024-07-15")
                    & (sazonal["variavel"] == "Maximum")].iloc[0]
    assert linha["data_no_eixo"] == pd.Timestamp("2025-07-15") and not linha["destacado"]
    original = regiao[(regiao["regiao"] == "North (Junggar)") & (regiao["data"] == "2024-07-15")].iloc[0]
    assert linha["valor_c"] == original["tmax_c"]
    assert sazonal[sazonal["destacado"]]["ano"].unique().tolist() == [2025]


def test_anos_com_safra_do_mais_novo_ao_mais_antigo(temperatura):
    assert anos_com_safra(temperatura) == [2025, 2024, 2023, 2022, 2021]


def test_referencia_padrao_sao_os_5_anos_antes():
    assert anos_referencia_padrao(2026) == [2021, 2022, 2023, 2024, 2025]


def test_media_de_referencia_no_periodo_pedido(temperatura):
    regiao = indicadores_por_regiao(indicadores_safra_varios_anos(temperatura, list(range(2021, 2026))))
    referencia = media_referencia(regiao, anos_referencia_padrao(2026)).set_index(["regiao", "dia_safra"])
    no_fim = regiao[(regiao["regiao"] == "North (Junggar)") & (regiao["dia_safra"] == 214)]
    assert referencia.loc[("North (Junggar)", 214), "gdd_acumulado"] == pytest.approx(no_fim["gdd_acumulado"].mean())
    assert referencia.loc[("North (Junggar)", 214), "anos_referencia"] == "2021-2025"
    # outro período é só outro parâmetro
    dois_anos = media_referencia(regiao, [2024, 2025]).set_index(["regiao", "dia_safra"])
    esperado = no_fim[no_fim["ano"].isin([2024, 2025])]["gdd_acumulado"].mean()
    assert dois_anos.loc[("North (Junggar)", 214), "gdd_acumulado"] == pytest.approx(esperado)


def test_media_de_referencia_recusa_ano_sem_dado(temperatura):
    regiao = indicadores_por_regiao(indicadores_safra_varios_anos(temperatura, [2024, 2025]))
    with pytest.raises(ValueError, match="2018"):
        media_referencia(regiao, list(range(2018, 2026)))  # opção 2018-2025: o recorte não tem 2018-2023


def test_gdd_sazonal_e_media_no_mesmo_dia_do_calendario(temperatura):
    regiao = indicadores_por_regiao(indicadores_safra_varios_anos(temperatura, list(range(2021, 2026))))
    gdd = gdd_sazonal(regiao, 2026)
    # 31/10/2024 (dia 214 da safra) vai para 31/10/2026, com o valor de 2024
    linha = gdd[(gdd["regiao"] == "South (Tarim)") & (gdd["data"] == "2024-10-31")].iloc[0]
    assert linha["data_no_eixo"] == pd.Timestamp("2026-10-31") and linha["dia_safra"] == 214
    referencia = referencia_gdd_sazonal(regiao, anos_referencia_padrao(2026), 2026)
    fim = referencia[(referencia["regiao"] == "South (Tarim)") & (referencia["dia_safra"] == 214)].iloc[0]
    assert fim["data_no_eixo"] == pd.Timestamp("2026-10-31")
    no_fim = regiao[(regiao["regiao"] == "South (Tarim)") & (regiao["dia_safra"] == 214)]
    assert fim["gdd_media"] == pytest.approx(no_fim["gdd_acumulado"].mean())
    assert referencia["data_no_eixo"].min() == pd.Timestamp("2026-04-01")


def test_referencia_gdd_indisponivel_sem_todos_os_anos(temperatura):
    # 2023 pede 2018-2022, e o recorte começa em 2021: sem média (nunca média parcial)
    regiao = indicadores_por_regiao(indicadores_safra_varios_anos(temperatura, list(range(2021, 2026))))
    assert referencia_gdd_sazonal(regiao, anos_referencia_padrao(2023), 2023) is None
