"""Leitura da manchete de 公检 do cottonchina, regra do robots.txt, contrato do arquivo e trava do script, com
recortes reais em tests/fixtures/xinjiang/: a lista da home de 13/01/2026 (cópia do Internet Archive, a única com a
manchete que achamos) e o robots.txt de 07/12/2026.

Origem dos recortes:
- cottonchina_home_lista_2026_01_13_recorte.html: o <ul> da lista de notícias (15 itens com hora) da home
  arquivada em 13/01/2026 03:33:36 UTC (11:33 de Pequim):
  https://web.archive.org/web/20260113033336/https://cottonchina.org.cn/ (endereço original sem "www").
  Recortado em 07/12/2026 e salvo em utf-8; em 08/12/2026 conferido letra por letra contra a cópia crua (modo
  "id_" do Archive, em GB2312): 15 de 15 articleid. Era a única cópia da home naquele dia.
- cottonchina_robots_2026_12_07.txt: https://www.cottonchina.org.cn/robots.txt, baixado em 07/12/2026.
"""

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from xinjiang.atualizar_cottonchina_inspecao_algodao import (juntar_ao_arquivo, manchetes_em_tabela,
                                                                motivo_para_nao_gravar)
import pytest

from xinjiang import cottonchina_inspecao_algodao
from xinjiang.cottonchina_inspecao_algodao import (CottonchinaFormatoInesperado, CottonchinaNaoRespondeu,
                                                      CottonchinaSemMancheteAgora, baixar_manchetes_inspecao,
                                                      decodificar_home_cottonchina, ler_manchetes_inspecao)
from china_cotton_common.robots_txt_sites import caminho_permitido_no_robots
from xinjiang.arquivo_inspecao_algodao import gravar_inspecao_algodao, ler_inspecao_algodao

PASTA = Path(__file__).parent / "fixtures" / "xinjiang"
LISTA_HOME = PASTA / "cottonchina_home_lista_2026_01_13_recorte.html"
ROBOTS = PASTA / "cottonchina_robots_2026_12_07.txt"
# Horas das rodadas do robô (UTC). A manchete de 13/01 foi publicada às 09:17 de Pequim = 01:17 UTC.
VISTA_13_01 = datetime(2026, 1, 13, 2, 17, tzinfo=timezone.utc)
VISTA_14_01 = datetime(2026, 1, 14, 2, 17, tzinfo=timezone.utc)


def manchetes() -> list[dict]:
    return ler_manchetes_inspecao(LISTA_HOME.read_text(encoding="utf-8"))


def tabela() -> pd.DataFrame:
    return manchetes_em_tabela(manchetes(), VISTA_13_01)


def test_le_a_manchete_e_converte_wandun_em_mil_toneladas():
    (manchete,) = manchetes()  # as outras 14 notícias da lista não são de 公检
    assert manchete["ano_algodao"] == 2025
    assert manchete["data_corte"] == "2026-01-12"
    assert manchete["mil_toneladas_china"] == 6819.2  # 681,92 万吨 × 10
    assert manchete["data_publicacao"] == "2026-01-13 09:17"
    assert "articleid=310959" in manchete["link_noticia"]


def test_robots_permite_a_home_e_proibe_as_paginas_php():
    robots = ROBOTS.read_text(encoding="utf-8")
    assert caminho_permitido_no_robots(robots, "/")
    assert not caminho_permitido_no_robots(robots, "/news/news_showa.php")
    assert caminho_permitido_no_robots(robots, "/english/")
    assert not caminho_permitido_no_robots(robots, "/stat/index.php")


def test_gravar_e_ler_devolve_o_mesmo(tmp_path):
    caminho = tmp_path / "inspecao.csv"
    gravar_inspecao_algodao(tabela(), caminho)
    pd.testing.assert_frame_equal(ler_inspecao_algodao(caminho), tabela())


def test_juntar_acrescenta_so_data_de_corte_nova_e_guarda_a_primeira_coleta():
    atual = tabela()
    mesma_de_novo = manchetes_em_tabela(manchetes(), VISTA_14_01)
    juntas = juntar_ao_arquivo(mesma_de_novo, atual)
    assert len(juntas) == 1 and juntas["data_coleta"].iloc[0] == pd.Timestamp("2026-01-13")
    assert juntar_ao_arquivo(tabela(), None).equals(tabela())


def test_trava_recusa_numero_diferente_para_a_mesma_data_de_corte():
    assert motivo_para_nao_gravar(tabela(), None) is None
    assert motivo_para_nao_gravar(tabela(), tabela()) is None
    outro_numero = tabela().assign(mil_toneladas_china=6000.0)
    assert "a home diz" in motivo_para_nao_gravar(tabela(), outro_numero)


def test_le_a_home_pelo_mesmo_caminho_de_decodificacao_do_cliente():
    # O recorte foi salvo em utf-8 (cópia do Internet Archive, sem os bytes originais); a home real vem em gb2312.
    # Recodificado em gb2312, passa pela mesma decodificação do cliente e dá a mesma manchete.
    html_gb2312 = LISTA_HOME.read_text(encoding="utf-8").encode("gb2312")
    assert ler_manchetes_inspecao(decodificar_home_cottonchina(html_gb2312)) == manchetes()


def test_a_mesma_manchete_duas_vezes_na_home_vira_uma_linha():
    # Bug apontado na revisão: destaque e lista com a mesma manchete gravariam duas linhas.
    duas_vezes = manchetes_em_tabela(manchetes() * 2, VISTA_13_01)
    assert motivo_para_nao_gravar(duas_vezes, None) is None
    assert len(juntar_ao_arquivo(duas_vezes, None)) == 1


def test_trava_recusa_dois_numeros_para_a_mesma_data_de_corte_na_mesma_leitura():
    # A manchete real e uma cópia com o número lido errado (sem um dígito), como se a home trouxesse as duas.
    lida_errada = dict(manchetes()[0], mil_toneladas_china=681.92)
    duas = manchetes_em_tabela(manchetes() + [lida_errada], VISTA_13_01)
    assert "números diferentes" in motivo_para_nao_gravar(duas, None)


def test_trava_recusa_acumulado_que_cai_no_mesmo_ano_algodoeiro():
    # Bug apontado na revisão: a manchete real no arquivo; no dia seguinte, a mesma lida com um dígito a menos.
    seguinte_lida_errada = dict(manchetes()[0], data_corte="2026-01-13", mil_toneladas_china=681.92)
    nova = manchetes_em_tabela([seguinte_lida_errada], VISTA_14_01)
    assert "o acumulado cai" in motivo_para_nao_gravar(nova, tabela())


def _servir_cottonchina(monkeypatch, home: bytes, url_final_home: str = "https://www.cottonchina.org.cn/",
                        robots: bytes | None = None):
    robots = ROBOTS.read_bytes() if robots is None else robots
    respostas = {"https://www.cottonchina.org.cn/robots.txt": (robots, 0.1, "https://www.cottonchina.org.cn/robots.txt"),
                 "https://www.cottonchina.org.cn/": (home, 0.1, url_final_home)}
    monkeypatch.setattr(cottonchina_inspecao_algodao, "baixar_cottonchina", lambda url: respostas[url])


def test_home_redirecionada_para_caminho_proibido_nao_e_lida(monkeypatch):
    # Bug apontado na revisão: só o host do redirecionamento era conferido, não o caminho no robots.txt.
    _servir_cottonchina(monkeypatch, LISTA_HOME.read_bytes(), "https://www.cottonchina.org.cn/index.php")
    with pytest.raises(CottonchinaNaoRespondeu, match="index.php"):
        baixar_manchetes_inspecao()


def test_home_sem_manchete_e_aviso_e_manchete_fora_do_padrao_e_erro(monkeypatch):
    # Bug apontado na revisão: "sem manchete agora" saía como falha, igual a layout mudado.
    html = LISTA_HOME.read_text(encoding="utf-8")
    (manchete,) = manchetes()
    sem_manchete = html.replace(manchete["titulo"], "")
    sem_manchete = sem_manchete.replace("【棉花公检】", "")
    _servir_cottonchina(monkeypatch, sem_manchete.encode("gb2312"))
    with pytest.raises(CottonchinaSemMancheteAgora):
        baixar_manchetes_inspecao()
    fora_do_padrao = html.replace("全国棉花公证检验量", "全国棉花检验量")
    _servir_cottonchina(monkeypatch, fora_do_padrao.encode("gb2312"))
    with pytest.raises(CottonchinaFormatoInesperado, match="fora do padrão"):
        baixar_manchetes_inspecao()
    _servir_cottonchina(monkeypatch, html.encode("gb2312"))
    assert baixar_manchetes_inspecao() == manchetes()


def test_grupo_do_nosso_robo_no_robots_vale_para_o_cottonchina(monkeypatch):
    # Bug da cópia antiga da regra (só lia o grupo "*"): um grupo "algodao-vitrine" que proibisse tudo era
    # ignorado. Dado real alterado: o robots.txt de 07/12/2026 com um grupo para o nosso robô no fim.
    robots = ROBOTS.read_bytes() + b"\nUser-agent: algodao-vitrine\nDisallow: /\n"
    _servir_cottonchina(monkeypatch, LISTA_HOME.read_bytes(), robots=robots)
    with pytest.raises(CottonchinaNaoRespondeu, match="proibir a home"):
        baixar_manchetes_inspecao()


def test_crawl_delay_do_robots_e_respeitado_antes_da_home(monkeypatch):
    # Dado real alterado: o robots.txt de 07/12/2026 não pede Crawl-delay; aqui pede 5 s no grupo "*".
    robots = ROBOTS.read_bytes().replace(b"User-agent: *", b"User-agent: *\nCrawl-delay: 5", 1)
    assert robots != ROBOTS.read_bytes()
    pausas = []
    monkeypatch.setattr(cottonchina_inspecao_algodao.time, "sleep", pausas.append)
    # A home chega em GB, como no site; o recorte está salvo em utf-8.
    _servir_cottonchina(monkeypatch, LISTA_HOME.read_text(encoding="utf-8").encode("gb2312"), robots=robots)
    assert baixar_manchetes_inspecao() == manchetes()
    assert pausas == [5.0]
