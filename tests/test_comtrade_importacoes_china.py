"""Comtrade nos buracos da GACC, com respostas reais salvas em tests/fixtures/china_imports/."""

import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from china_imports import comtrade_importacoes_china as comtrade
from china_imports.atualizar_china import conferir_comtrade_contra_acumulado_gacc
from china_imports.arquivo_importacoes_china import ler_importacoes_china

PASTA_RECORTES = Path(__file__).parent / "fixtures" / "china_imports"


def ler_json(nome: str) -> dict:
    return json.loads((PASTA_RECORTES / nome).read_text(encoding="utf-8"))


def serie_com_comtrade_2020() -> pd.DataFrame:
    # o recorte do CSV é anterior ao Comtrade: jan-fev/2020 e set-out/2024 vazios
    return comtrade.aplicar_meses_comtrade(
        ler_importacoes_china(PASTA_RECORTES / "importacoes_china_recorte.csv"),
        comtrade.extrair_meses_comtrade(ler_json("comtrade_china_hs5201_2020_01_02.json")),
        comtrade.extrair_datas_publicacao_comtrade(ler_json("comtrade_disponibilidade_china.json")),
        date(2026, 11, 24))


def test_kg_vira_tonelada_e_dolar_vira_mil_dolares():
    meses = comtrade.extrair_meses_comtrade(ler_json("comtrade_china_hs5201_2020_01_02.json"))
    assert meses[pd.Timestamp("2020-01-01")]["volume_toneladas"] == 148_660  # 148.659.742 kg
    assert meses[pd.Timestamp("2020-01-01")]["valor_mil_usd"] == pytest.approx(264_511.915)
    assert meses[pd.Timestamp("2020-02-01")]["volume_toneladas"] == 263_885  # 263.884.640 kg


def test_recusa_duas_linhas_agregadas_no_mesmo_mes():
    corpo = ler_json("comtrade_china_hs5201_2020_01_02.json")
    corpo["data"].append(dict(corpo["data"][0]))
    with pytest.raises(comtrade.ComtradeFalhou, match="mais de uma linha"):
        comtrade.extrair_meses_comtrade(corpo)


def test_data_de_publicacao_e_a_ultima_divulgacao_do_mes():
    datas = comtrade.extrair_datas_publicacao_comtrade(ler_json("comtrade_disponibilidade_china.json"))
    assert datas[pd.Timestamp("2020-01-01")] == date(2022, 5, 22)
    assert datas[pd.Timestamp("2024-09-01")] == date(2025, 7, 6)


def test_preenche_so_os_buracos_que_o_comtrade_tem_e_marca_a_fonte():
    serie = serie_com_comtrade_2020().set_index("mes")
    fev = serie.loc["2020-02-01"]
    assert (fev["volume_toneladas"], fev["fonte"]) == (263_885, "UN Comtrade")
    assert fev["acumulado_ano_toneladas"] == 410_000  # acumulado continua o da GACC
    assert fev["data_publicacao"] == pd.Timestamp("2022-06-08")
    assert serie.loc["2020-03-01", "fonte"] == "GACC"  # mês da GACC não é tocado
    assert pd.isna(serie.loc["2024-09-01", "volume_toneladas"])  # sem dado do Comtrade: continua vazio


def test_conferencia_contra_acumulado_da_gacc():
    assert conferir_comtrade_contra_acumulado_gacc(serie_com_comtrade_2020()) == [
        "01/2020-02/2020: UN Comtrade 412,545 t; GACC pelo acumulado 410,000 t "
        "(diferença +2,545 t; a GACC arredonda a 10 mil t)"]


@pytest.mark.parametrize("url", ["http://comtradeapi.un.org/data/v1/get/C/M/HS",
                                 "https://comtradeapi.un.org.exemplo.com/data/v1/get/C/M/HS"])
def test_recusa_link_fora_do_comtrade_sem_ir_a_rede(url):
    with pytest.raises(comtrade.ComtradeFalhou, match="fora do Comtrade"):
        comtrade.pedir_comtrade(url, {}, "chave-de-teste")


def test_chave_recusada_para_e_nao_mostra_a_chave(monkeypatch):
    class RespostaRecusada:
        status_code = 401

    monkeypatch.setattr(comtrade.requests, "get", lambda *a, **k: RespostaRecusada())
    with pytest.raises(comtrade.ComtradeChaveRecusada) as erro:
        comtrade.pedir_comtrade(comtrade.URL_COMTRADE_MENSAL, {}, "chave-de-teste")
    assert "chave-de-teste" not in str(erro.value)
