"""Histórico do 公检 pelas cópias da home do cottonchina no Internet Archive, com recortes reais salvos em 15/12/2026
em tests/fixtures/xinjiang/:
- o índice CDX da home de jul a set/2025 (`archive_cdx_home_cottonchina_2025_07_a_09_recorte.json`, do pedido
  https://web.archive.org/cdx/search/cdx?url=cottonchina.org.cn/&matchType=exact&from=2019&output=json);
- a lista "bk3_news" da cópia https://web.archive.org/web/20260310095909/https://www.cottonchina.org.cn/, com DUAS
  manchetes de 公检 (cortes de 08 e 09/03/2026), salva em utf-8 a partir da cópia crua (gb2312);
- o arquivo gravado (`inspecao_algodao_china_internet_archive_2026_12_15.csv`).
"""

import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from xinjiang.atualizar_archive_inspecao_algodao import copias_da_home, juntar_pontos, pontos_da_copia
from xinjiang.arquivo_inspecao_algodao_archive import ler_inspecao_algodao_archive

PASTA = Path(__file__).parent / "fixtures" / "xinjiang"
CDX = PASTA / "archive_cdx_home_cottonchina_2025_07_a_09_recorte.json"
LISTA_2026_03_10 = PASTA / "cottonchina_home_lista_2026_03_10_archive_recorte.html"
ARQUIVO_GRAVADO = PASTA / "inspecao_algodao_china_internet_archive_2026_12_15.csv"
CARIMBO, ORIGINAL = "20260310095909", "https://www.cottonchina.org.cn/"


def pontos_2026_03_10() -> pd.DataFrame:
    return pontos_da_copia(LISTA_2026_03_10.read_text(encoding="utf-8"), CARIMBO, ORIGINAL, date(2026, 12, 15))


def test_agosto_fica_fora_do_indice():
    # Em agosto o 公检 do ano algodoeiro acabou: as duas cópias de ago/2025 não são baixadas.
    copias = copias_da_home(json.loads(CDX.read_text(encoding="utf-8")))
    assert [c for c, _ in copias] == ["20250720005507", "20250720115559", "20250906131642", "20250915035927"]


def test_copia_com_duas_manchetes_da_dois_pontos():
    # 749,21 e 749,83 万吨 = 7.492,1 e 7.498,3 mil t (o recorte de 15/12 achou 25 pontos, não 22, por casos assim).
    pontos = pontos_2026_03_10()
    assert pontos["data_corte"].tolist() == ["2026-03-08", "2026-03-09"]
    assert pontos["mil_toneladas_china"].tolist() == [7492.1, 7498.3]
    assert (pontos["url_copia"] == f"https://web.archive.org/web/{CARIMBO}/{ORIGINAL}").all()
    assert (pontos["copia_em_utc"] == "2026-03-10 09:59").all()


def test_mesmo_corte_em_duas_copias_fica_com_a_mais_antiga():
    mais_nova = pontos_2026_03_10().assign(url_copia="outra", copia_em_utc="2026-03-11 00:00")
    juntos = juntar_pontos([mais_nova, pontos_2026_03_10()])
    assert len(juntos) == 2 and (juntos["copia_em_utc"] == "2026-03-10 09:59").all()


def test_mesmo_corte_com_dois_numeros_e_erro():
    errado = pontos_2026_03_10().assign(mil_toneladas_china=[7492.1, 7500.0], copia_em_utc="2026-03-11 00:00")
    with pytest.raises(ValueError, match="dois números"):
        juntar_pontos([pontos_2026_03_10(), errado])


def test_arquivo_gravado_tem_25_pontos_de_5_anos_algodoeiros():
    arquivo = ler_inspecao_algodao_archive(ARQUIVO_GRAVADO)
    assert len(arquivo) == 25
    assert arquivo.groupby("ano_algodao").size().to_dict() == {2021: 4, 2022: 3, 2023: 3, 2024: 8, 2025: 7}
    # O ponto que já tínhamos (cópia de 13/01/2026): 681,92 万吨, corte de 12/01/2026.
    ponto = arquivo[arquivo["data_corte"] == pd.Timestamp("2026-01-12")]
    assert ponto["mil_toneladas_china"].iloc[0] == 6819.2
