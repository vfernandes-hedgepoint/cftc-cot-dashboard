"""Contas do NDVI de Xinjiang (janela da safra, eixo e média de referência), com o recorte real do arquivo
gravado em 01/12/2026 e a resposta real da GLAM de 2026, que traz a média 2018-2025 da própria GLAM."""

from pathlib import Path

import pandas as pd
import pytest

from xinjiang.glam_ndvi_xinjiang import ler_tabela_ndvi_glam
from xinjiang.analise_ndvi_xinjiang import (MARGEM_EIXO_NDVI, dominio_y_ndvi, ndvi_safra_sazonal,
                                                    referencia_ndvi_sazonal)
from xinjiang.arquivo_ndvi_xinjiang import ler_ndvi_xinjiang

PASTA_RECORTES = Path(__file__).parent / "fixtures" / "xinjiang"
RECORTE_NDVI = PASTA_RECORTES / "ndvi_xinjiang_recorte_safras_2018_2026.csv"
RESPOSTA_GLAM_2026 = PASTA_RECORTES / "glam_ndvi_xinjiang_2026_coletado_2026_12_01.csv"


@pytest.fixture
def ndvi() -> pd.DataFrame:
    return ler_ndvi_xinjiang(RECORTE_NDVI)


def test_safra_tem_as_26_composicoes_de_097_a_297(ndvi):
    safra = ndvi_safra_sazonal(ndvi, 2026)
    assert (safra.groupby("ano").size() == 26).all()
    assert safra["composicao"].min() == 97 and safra["composicao"].max() == 297


def test_ano_bissexto_cai_no_mesmo_ponto_do_eixo(ndvi):
    safra = ndvi_safra_sazonal(ndvi, 2026).set_index(["ano", "composicao"])
    assert safra.loc[(2020, 193), "data_inicio"] == pd.Timestamp("2020-07-11")
    assert safra.loc[(2020, 193), "data_no_eixo"] == safra.loc[(2025, 193), "data_no_eixo"] == pd.Timestamp("2026-07-12")


def test_media_2018_2025_igual_a_da_glam(ndvi):
    """A coluna MEAN VALUE da GLAM é a média 2018-2025 dos pixels (conferido em 01/12/2026: no inverno, com poucos
    pixels válidos, só a média pesada pelos pixels bate com ela). Na safra os pixels ficam perto do máximo e a
    média simples dos anos, casados pelo número da composição, dá o mesmo a menos do arredondamento: cada valor
    do arquivo tem 3 casas (±0,0005) e a média da GLAM também (±0,0005), daí a tolerância de 0,001."""
    _, linhas = ler_tabela_ndvi_glam(RESPOSTA_GLAM_2026.read_text(encoding="utf-8"))
    da_glam = {int(linha["ORDINAL DATE"][5:]): float(linha["MEAN VALUE"]) for linha in linhas}
    nossa = referencia_ndvi_sazonal(ndvi, list(range(2018, 2026)), 2026)
    assert len(nossa) == 26
    for linha in nossa.itertuples():
        assert linha.ndvi_media == pytest.approx(da_glam[linha.composicao], abs=0.001 + 1e-9), linha.composicao


def test_referencia_padrao_e_os_5_anos_antes(ndvi):
    referencia = referencia_ndvi_sazonal(ndvi, [2021, 2022, 2023, 2024, 2025], 2026)
    julho = referencia.set_index("composicao").loc[193]
    valores = ndvi[(ndvi["composicao"] == 193) & ndvi["ano"].between(2021, 2025)]["ndvi"]
    assert julho["ndvi_media"] == pytest.approx(valores.mean())
    assert julho["anos_referencia"] == "2021-2025"


def test_referencia_sem_um_dos_anos_e_none(ndvi):
    # 2022 pediria 2017-2021; o arquivo começa em 2018.
    assert referencia_ndvi_sazonal(ndvi, [2017, 2018, 2019, 2020, 2021], 2022) is None


def test_composicao_vazia_num_ano_deixa_a_media_vazia(ndvi):
    com_buraco = ndvi.copy()
    com_buraco.loc[(com_buraco["ano"] == 2023) & (com_buraco["composicao"] == 201), "ndvi"] = float("nan")
    referencia = referencia_ndvi_sazonal(com_buraco, [2021, 2022, 2023, 2024, 2025], 2026).set_index("composicao")
    assert pd.isna(referencia.loc[201, "ndvi_media"])
    assert referencia["ndvi_media"].drop(201).notna().all()


def test_eixo_y_vai_do_menor_ao_maior_com_margem(ndvi):
    menor, maior = dominio_y_ndvi(ndvi)
    assert menor == pytest.approx(ndvi["ndvi"].min() - MARGEM_EIXO_NDVI)
    assert maior == pytest.approx(ndvi["ndvi"].max() + MARGEM_EIXO_NDVI)
    assert menor > 0
