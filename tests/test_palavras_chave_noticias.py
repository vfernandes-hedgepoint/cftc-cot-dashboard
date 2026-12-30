"""Filtro por palavras-chave, só com títulos reais tirados dos recortes em tests/fixtures/cotton_news/:
- inglês: o feed RSS do ICAC de 07/12/2026 (os 10 itens);
- chinês: a lista da home do cottonchina de 13/01/2026 (cópia do Internet Archive; o mesmo recorte do branch da
  demanda 2), com os títulos como aparecem lá, inclusive cortados pelo próprio site. Cópia de 13/01/2026 03:33:36
  UTC: https://web.archive.org/web/20260113033336/https://cottonchina.org.cn/ (conferida em 08/12/2026; detalhes
  em tests/test_cottonchina_inspecao_algodao.py).
"""

import re
from pathlib import Path

import pandas as pd

from cotton_news.leitor_feeds_noticias import ler_feed
from cotton_news.palavras_chave_noticias import (PALAVRAS_CHAVE_PADRAO_NOTICIAS, TRADUCOES_TERMOS_CHINESES,
                                                      filtrar_noticias_por_palavras_chave, ler_termos_digitados,
                                                      termos_no_titulo)

PASTA = Path(__file__).parent / "fixtures" / "cotton_news"
TITULOS_ICAC = [n["titulo"] for n in ler_feed((PASTA / "icac_feed_rss_2026_12_07_recorte.xml").read_bytes())[1]]
HTML_COTTONCHINA = (PASTA / "cottonchina_home_lista_2026_01_13_recorte.html").read_text(encoding="utf-8")
TITULOS_COTTONCHINA = [m.strip() for m in re.findall(r">([^<>]{6,})</a>", HTML_COTTONCHINA)]


def _titulo(titulos: list[str], comeco: str) -> str:
    (achado,) = [titulo for titulo in titulos if titulo.startswith(comeco)]
    return achado


TITULO_ICAC_SEMINARIO = _titulo(TITULOS_ICAC, "ICAC International Seminar in Taipei")
TITULO_ICAC_PLENARIA = _titulo(TITULOS_ICAC, "Registration Now Open")
TITULO_ICAC_VESTUARIO = _titulo(TITULOS_ICAC, "Global Garment Trade Nears $550 Billion")
TITULO_COTTONCHINA_INSPECAO = _titulo(TITULOS_COTTONCHINA, "【棉花公检】")
TITULO_COTTONCHINA_CCINDEX = _titulo(TITULOS_COTTONCHINA, "【CCIndex日评】")
TITULO_COTTONCHINA_FIOS = _titulo(TITULOS_COTTONCHINA, "新疆棉纱价格指数")
TITULO_COTTONCHINA_SEM_TERMO = _titulo(TITULOS_COTTONCHINA, "1月12日协商交易日报")
TERMOS_PADRAO = [termo for termo, _ in PALAVRAS_CHAVE_PADRAO_NOTICIAS]


def test_titulos_reais_do_icac():
    assert TITULOS_ICAC[0] == "ICAC Reports Record Cotton Production Under Identity Programs"
    assert termos_no_titulo(TITULOS_ICAC[0], TERMOS_PADRAO) == ["cotton"]
    assert termos_no_titulo(TITULO_ICAC_PLENARIA, TERMOS_PADRAO) == []


def test_sigla_so_casa_palavra_inteira_em_maiuscula():
    # "ICE" (bolsa) não pode casar "ICAC" nem "International"; a sigla "ICAC" casa a palavra inteira.
    assert termos_no_titulo(TITULO_ICAC_SEMINARIO, ["ICE", "ICAC"]) == ["ICAC"]


def test_termo_que_comeca_com_sinal_casa():
    # Bug da revisão: com \b, termo digitado que começa com sinal ("$550", "(USDA)") nunca casava.
    assert termos_no_titulo(TITULO_ICAC_VESTUARIO, ["$550"]) == ["$550"]


def test_termo_comum_casa_sem_caixa():
    assert termos_no_titulo(TITULO_ICAC_SEMINARIO, TERMOS_PADRAO) == ["textile"]


def test_termos_chineses_casam_dentro_da_frase():
    assert termos_no_titulo(TITULO_COTTONCHINA_INSPECAO, TERMOS_PADRAO) == ["棉花", "公检"]
    assert termos_no_titulo(TITULO_COTTONCHINA_CCINDEX, TERMOS_PADRAO) == ["郑棉"]
    assert termos_no_titulo(TITULO_COTTONCHINA_FIOS, TERMOS_PADRAO) == ["新疆棉", "棉纱"]
    assert termos_no_titulo(TITULO_COTTONCHINA_SEM_TERMO, TERMOS_PADRAO) == []


def test_filtro_mantem_so_titulos_com_termo_e_mostra_quais():
    noticias = pd.DataFrame({"titulo": TITULOS_ICAC + [TITULO_COTTONCHINA_SEM_TERMO, TITULO_COTTONCHINA_FIOS]})
    filtradas = filtrar_noticias_por_palavras_chave(noticias, TERMOS_PADRAO)
    assert TITULO_COTTONCHINA_SEM_TERMO not in set(filtradas["titulo"])
    assert filtradas.set_index("titulo").loc[TITULO_COTTONCHINA_FIOS, "termos_encontrados"] == "新疆棉, 棉纱"
    assert filtrar_noticias_por_palavras_chave(noticias, []).empty


def test_termos_digitados_aceitam_virgula_chinesa_e_tiram_repetidos():
    assert ler_termos_digitados("Brazil, 巴西，Brazil、 进口\n") == ["Brazil", "巴西", "进口"]
    assert ler_termos_digitados("") == []


def test_todo_termo_chines_da_lista_padrao_tem_traducao():
    # Sem tradução, o termo some da linha "hover for English" sem ninguém perceber.
    chineses = {termo for termo, idioma in PALAVRAS_CHAVE_PADRAO_NOTICIAS if idioma == "zh"}
    assert chineses == set(TRADUCOES_TERMOS_CHINESES)
    assert TRADUCOES_TERMOS_CHINESES["储备棉"] == "state reserve cotton"
