"""Leitura da resposta da GLAM, arquivo do NDVI de Xinjiang e trava de gravação, com respostas reais da GLAM
salvas em tests/fixtures/xinjiang/ (coletadas em 01/12/2026)."""

from pathlib import Path

import pandas as pd
import pytest

from xinjiang.atualizar_glam_ndvi_xinjiang import motivo_para_nao_gravar_ndvi
from xinjiang.glam_ndvi_xinjiang import GlamFormatoInesperado, composicoes_ndvi_glam
from xinjiang.arquivo_ndvi_xinjiang import gravar_ndvi_xinjiang, ler_ndvi_xinjiang

PASTA_RECORTES = Path(__file__).parent / "fixtures" / "xinjiang"
# Xinjiang (ID 3879), máscara GDA 2025 Cotton, VJ1, banco v17.1. 2026 termina numa composição NRT.
RESPOSTA_GLAM_2026 = PASTA_RECORTES / "glam_ndvi_xinjiang_2026_coletado_2026_12_01.csv"
RESPOSTA_GLAM_2020 = PASTA_RECORTES / "glam_ndvi_xinjiang_2020_coletado_2026_12_01.csv"  # ano bissexto
# Composições 097-297 de 2018 a 2026, do arquivo gravado pelo script em 01/12/2026.
RECORTE_NDVI = PASTA_RECORTES / "ndvi_xinjiang_recorte_safras_2018_2026.csv"


def texto(caminho: Path) -> str:
    return caminho.read_text(encoding="utf-8")


def test_le_a_resposta_de_2026_com_a_composicao_provisoria():
    composicoes = composicoes_ndvi_glam(texto(RESPOSTA_GLAM_2026), 2026)
    assert len(composicoes) == 41
    ultima = composicoes.iloc[-1]
    assert (ultima["composicao"], ultima["data_inicio"], ultima["origem_glam"]) == (321, "2026-11-17", "NRT")
    assert set(composicoes["origem_glam"].iloc[:-1]) == {"STD"}
    julho = composicoes.set_index("composicao").loc[193]
    assert julho["ndvi"] == 0.778 and julho["pixels_com_valor"] == 36322 and julho["pixels_da_mascara"] == 36522


def test_ano_bissexto_comeca_a_composicao_um_dia_antes():
    composicoes = composicoes_ndvi_glam(texto(RESPOSTA_GLAM_2020), 2020).set_index("composicao")
    assert composicoes.loc[193, "data_inicio"] == "2020-07-11"


@pytest.mark.parametrize("de, para", [("MASK,GDA-CropID-CentralAsia_2025_Cotton", "MASK,MOD44W_2009_land"),
                                      ("ID(s),3879", "ID(s),126462"),
                                      ("DB VERSION,v17.1", "DB VERSION,v18.0")])
def test_recusa_resposta_de_outra_serie(de, para):
    alterado = texto(RESPOSTA_GLAM_2026).replace(de, para)
    with pytest.raises(GlamFormatoInesperado, match="metadados"):
        composicoes_ndvi_glam(alterado, 2026)


def test_recusa_composicao_de_outro_ano():
    with pytest.raises(GlamFormatoInesperado, match="fora do ano"):
        composicoes_ndvi_glam(texto(RESPOSTA_GLAM_2026), 2025)


def test_arquivo_ida_e_volta_com_tipos_certos(tmp_path):
    recorte = ler_ndvi_xinjiang(RECORTE_NDVI)
    caminho = tmp_path / "ndvi.csv"
    gravar_ndvi_xinjiang(recorte, caminho)
    relido = ler_ndvi_xinjiang(caminho)
    pd.testing.assert_frame_equal(relido, recorte)
    assert relido["data_inicio"].dtype.kind == "M" and relido["composicao"].dtype.kind == "i"
    assert len(relido) == 9 * 26


def test_ler_arquivo_que_nao_existe_devolve_none(tmp_path):
    assert ler_ndvi_xinjiang(tmp_path / "nao_existe.csv") is None


@pytest.fixture
def atual() -> pd.DataFrame:
    return ler_ndvi_xinjiang(RECORTE_NDVI)


def test_trava_deixa_gravar_serie_igual_e_nrt_virando_std(atual):
    assert motivo_para_nao_gravar_ndvi(atual, None) is None
    assert motivo_para_nao_gravar_ndvi(atual.copy(), atual) is None
    revista = atual.copy()
    revista["origem_glam"] = "STD"
    assert motivo_para_nao_gravar_ndvi(revista, atual) is None


def test_trava_recusa_ano_a_menos(atual):
    assert "2019 sumiu" in motivo_para_nao_gravar_ndvi(atual[atual["ano"] != 2019], atual)


def test_trava_recusa_composicao_a_menos(atual):
    nova = atual.copy()
    nova.loc[(nova["ano"] == 2021) & (nova["composicao"] == 193), "ndvi"] = float("nan")
    assert "2021: a série nova tem 25" in motivo_para_nao_gravar_ndvi(nova, atual)


def test_trava_recusa_serie_que_termina_antes(atual):
    # Sem a última composição de 2026 a série termina antes; o ano de 2026 também perde uma composição.
    ultima = atual["data_inicio"].max()
    motivo = motivo_para_nao_gravar_ndvi(atual[atual["data_inicio"] < ultima], atual)
    assert motivo is not None and "2026" in motivo


def test_trava_recusa_outra_mascara(atual):
    nova = atual.assign(mascara="IFPRI-SPAM_2010-v1.0_cotton")
    assert "mascara mudou" in motivo_para_nao_gravar_ndvi(nova, atual)
