"""Contrato do arquivo da neve (gravar → ler devolve o mesmo) e trava do script de atualização, com o recorte real
do arquivo gravado em 07/12/2026 (Manas) em tests/fixtures/xinjiang/."""

from pathlib import Path

import pandas as pd
import pytest

from xinjiang.atualizar_open_meteo_neve_xinjiang import motivo_para_nao_gravar
from xinjiang.arquivo_neve_xinjiang import (COLUNAS_NEVE_XINJIANG, gravar_neve_xinjiang,
                                                    ler_neve_xinjiang)

RECORTE_CSV_MANAS = Path(__file__).parent / "fixtures" / "xinjiang" / "neve_cabeceiras_manas_recorte.csv"


def recorte() -> pd.DataFrame:
    return ler_neve_xinjiang(RECORTE_CSV_MANAS)


def test_gravar_e_ler_devolve_o_mesmo(tmp_path):
    caminho = tmp_path / "neve.csv"
    gravar_neve_xinjiang(recorte(), caminho)
    pd.testing.assert_frame_equal(ler_neve_xinjiang(caminho), recorte())


def test_arquivo_que_nao_existe_devolve_none(tmp_path):
    assert ler_neve_xinjiang(tmp_path / "nao_existe.csv") is None


def test_arquivo_sem_coluna_e_erro(tmp_path):
    caminho = tmp_path / "neve.csv"
    recorte().drop(columns=["neve_cm"]).to_csv(caminho, sep=";", encoding="utf-8-sig", index=False)
    with pytest.raises(ValueError):
        ler_neve_xinjiang(caminho)


def test_arquivo_tem_fonte_e_data_de_coleta():
    lido = recorte()
    assert set(COLUNAS_NEVE_XINJIANG) <= set(lido.columns)
    assert (lido["fonte"] == "Open-Meteo ERA5-Land").all()
    assert lido["data_coleta"].max() == pd.Timestamp("2026-12-07")


def test_trava_aceita_arquivo_novo_igual_ou_sem_arquivo_atual():
    assert motivo_para_nao_gravar(recorte(), None) is None
    assert motivo_para_nao_gravar(recorte(), recorte()) is None


def test_trava_recusa_rio_a_menos():
    atual = pd.concat([recorte(), recorte().assign(rio="Kuytun")])
    assert "sumiu" in motivo_para_nao_gravar(recorte(), atual)


def test_trava_recusa_menos_dias_com_valor():
    nova = recorte()
    nova.loc[nova.index[5], "neve_cm"] = float("nan")
    assert "dias com valor" in motivo_para_nao_gravar(nova, recorte())


def test_trava_recusa_serie_que_termina_antes():
    # Mesmo número de dias com valor, mas o último dia some e entra um dia antigo: termina antes do atual.
    atual = recorte()
    nova = atual[atual["data"] < atual["data"].max()]
    antigo = atual.iloc[[0]].assign(data=pd.Timestamp("2017-09-30"))
    nova = pd.concat([antigo, nova], ignore_index=True)
    assert "termina em" in motivo_para_nao_gravar(nova, atual)
