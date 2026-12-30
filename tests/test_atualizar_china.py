"""Série mensal, arquivo e trava de gravação do módulo China, com recortes reais em tests/fixtures/china_imports/."""

from datetime import date
from pathlib import Path

import pandas as pd

from china_imports.atualizar_china import montar_serie_mensal_china, motivo_para_nao_gravar
from china_imports.gacc_tabela_14 import extrair_linha_cotton
from china_imports.arquivo_importacoes_china import gravar_importacoes_china, ler_importacoes_china

PASTA_RECORTES = Path(__file__).parent / "fixtures" / "china_imports"
RECORTE_CSV = PASTA_RECORTES / "importacoes_china_recorte.csv"


def linhas_dos_recortes_html() -> list[dict]:
    linhas = []
    for caminho in sorted(PASTA_RECORTES.glob("gacc_tabela14_*.html")):
        linha = extrair_linha_cotton(caminho.read_text(encoding="utf-8"))
        linha["url_fonte"] = f"recorte:{caminho.name}"
        linhas.append(linha)
    return linhas


def test_grade_mensal_completa_sem_estimar_mes_que_falta():
    serie = montar_serie_mensal_china(linhas_dos_recortes_html(), date(2026, 11, 24)).set_index("mes")
    assert len(serie) == 105  # jan/2018 a set/2026, um mês por linha
    assert serie.loc["2018-01-01", "fonte"] == "GACC"
    # mês sem tabela: vazio e sem fonte
    assert pd.isna(serie.loc["2024-09-01", "volume_toneladas"]) and serie.loc["2024-09-01", "fonte"] == ""
    # fev/2020: só o acumulado; o mês continua vazio e sem fonte
    assert pd.isna(serie.loc["2020-02-01", "volume_toneladas"]) and serie.loc["2020-02-01", "fonte"] == ""
    assert serie.loc["2020-02-01", "acumulado_ano_toneladas"] == 410_000


def test_le_o_arquivo_com_tipos_e_vazios_certos():
    serie = ler_importacoes_china(RECORTE_CSV).set_index("mes")
    assert str(serie["volume_toneladas"].dtype) == "Int64"
    assert serie.loc["2024-11-01", "volume_toneladas"] == 110_000
    assert serie.loc["2024-11-01", "data_publicacao"] == pd.Timestamp("2024-12-23")
    assert pd.isna(serie.loc["2024-10-01", "volume_toneladas"]) and serie.loc["2024-10-01", "fonte"] == ""


def test_gravar_e_ler_devolve_o_mesmo(tmp_path):
    original = ler_importacoes_china(RECORTE_CSV)
    gravar_importacoes_china(original, tmp_path / "china.csv")
    pd.testing.assert_frame_equal(ler_importacoes_china(tmp_path / "china.csv"), original)


def test_ler_sem_arquivo_devolve_none(tmp_path):
    assert ler_importacoes_china(tmp_path / "nao_existe.csv") is None


def test_trava_recusa_arquivo_com_menos_meses_com_valor():
    atual = ler_importacoes_china(RECORTE_CSV)
    nova = atual.copy()
    nova.loc[nova["mes"] == "2024-12-01", "volume_toneladas"] = pd.NA
    assert "meses com valor" in motivo_para_nao_gravar(nova, atual)


def test_trava_recusa_serie_que_termina_antes():
    atual = ler_importacoes_china(RECORTE_CSV)
    nova = atual[atual["mes"] < "2024-12-01"]
    assert motivo_para_nao_gravar(nova, atual) is not None


def test_trava_aceita_igual_ou_sem_arquivo_atual():
    atual = ler_importacoes_china(RECORTE_CSV)
    assert motivo_para_nao_gravar(atual.copy(), atual) is None
    assert motivo_para_nao_gravar(atual, None) is None
