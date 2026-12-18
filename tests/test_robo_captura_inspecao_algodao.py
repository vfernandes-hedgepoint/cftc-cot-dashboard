"""Rodada do robô da captura (.github/workflows/capture-china-inspection.yml): estados (verde e vermelho), a regra "só
commita se mudou" (o arquivo só é tocado quando há data de corte nova, e o mesmo dado grava os mesmos bytes), o
alarme de "sem corte novo", o Crawl-delay e o que vai para o GitHub.

Recortes reais em tests/fixtures/xinjiang/ (a home chega em GB, como no site):
- cottonchina_home_lista_2026_01_13_recorte.html: a lista de notícias (o <ul> com os 15 itens com hora) da home
  arquivada no Internet Archive em 13/01/2026 03:33:36 UTC (11:33 de Pequim), COM a manchete de 公检.
  Cópia: https://web.archive.org/web/20260113033336/https://cottonchina.org.cn/ (endereço original sem "www").
  Recortada em 07/12/2026, salva em utf-8; em 08/12/2026 conferimos, na cópia crua (modo "id_" do Archive, em
  GB2312), que o recorte está nela letra por letra (15 de 15 articleid). Era a única cópia da home naquele dia.
- cottonchina_home_lista_2026_08_10_recorte.html: o mesmo <ul> (15 itens com hora) da home arquivada em
  10/08/2026 13:52:39 UTC, SEM manchete de 公检: o caso real de "sem manchete agora". Cópia:
  https://web.archive.org/web/20260810135239/https://cottonchina.org.cn/ ; recortada da cópia crua ("id_") em
  08/12/2026 e salva em utf-8. Tem caractere fora do GB2312 (—): por isso vai em gb18030, como o cliente decodifica.
- cottonchina_robots_2026_12_07.txt: https://www.cottonchina.org.cn/robots.txt, baixado em 07/12/2026.
"""

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from xinjiang import cottonchina_inspecao_algodao
from xinjiang.atualizar_cottonchina_inspecao_algodao import (BLOQUEADO, CAPTUROU, CODIGO_SAIDA_POR_ESTADO, ERRO,
                                                                SEM_CORTE_NOVO, SEM_MANCHETE, SEM_MUDANCA,
                                                                _escrever_no_github, mensagem_de_commit,
                                                                rodar_captura)
from xinjiang.arquivo_inspecao_algodao import (CAMINHO_INSPECAO_ALGODAO, ROTULO_INSPECAO_ALGODAO,
                                                       gravar_inspecao_algodao, ler_inspecao_algodao)

PASTA = Path(__file__).parent / "fixtures" / "xinjiang"
HTML_HOME = (PASTA / "cottonchina_home_lista_2026_01_13_recorte.html").read_text(encoding="utf-8")
HTML_HOME_SEM_MANCHETE = (PASTA / "cottonchina_home_lista_2026_08_10_recorte.html").read_text(encoding="utf-8")
ROBOTS = (PASTA / "cottonchina_robots_2026_12_07.txt").read_bytes()
TITULO_REAL = "【棉花公检】2025年度全国棉花公证检验量681.92万吨（截至2026.1.12）"
# Rodadas do robô no minuto 17 (UTC). A manchete foi publicada às 09:17 de Pequim = 01:17 UTC.
RODADA_02H17 = datetime(2026, 1, 13, 2, 17, tzinfo=timezone.utc)
RODADA_03H17 = datetime(2026, 1, 13, 3, 17, tzinfo=timezone.utc)


def _servir(monkeypatch, html: str = HTML_HOME, robots: bytes = ROBOTS):
    respostas = {"https://www.cottonchina.org.cn/robots.txt": robots,
                 "https://www.cottonchina.org.cn/": html.encode("gb18030")}
    monkeypatch.setattr(cottonchina_inspecao_algodao, "baixar_cottonchina",
                        lambda url: (respostas[url], 0.1, url))


def test_primeira_rodada_captura_numeros_datas_e_link_sem_o_texto_da_noticia(monkeypatch, tmp_path):
    _servir(monkeypatch)
    caminho = tmp_path / "inspecao.csv"
    rodada = rodar_captura(RODADA_02H17, gravar=True, caminho=caminho)
    assert rodada.estado == CAPTUROU and CODIGO_SAIDA_POR_ESTADO[rodada.estado] == 0
    (linha,) = ler_inspecao_algodao(caminho).to_dict("records")
    assert linha["mil_toneladas_china"] == 6819.2 and linha["data_corte"] == pd.Timestamp("2026-01-12")
    assert linha["indicador"] == ROTULO_INSPECAO_ALGODAO
    assert linha["vista_em_utc"] == "2026-01-13 02:17" and linha["data_publicacao"] == "2026-01-13 09:17"
    assert linha["data_coleta"] == pd.Timestamp("2026-01-13")
    assert "articleid=310959" in linha["link_noticia"]
    texto_arquivo = caminho.read_text(encoding="utf-8-sig")
    assert "titulo" not in texto_arquivo.splitlines()[0] and TITULO_REAL not in texto_arquivo
    assert "棉花" not in texto_arquivo  # nenhum texto do site, nem pedaço do título


def test_mesma_manchete_na_rodada_seguinte_nao_toca_o_arquivo(monkeypatch, tmp_path):
    # A regra "só commita se mudou": a manchete fica horas na home e o robô a vê de novo a cada hora.
    _servir(monkeypatch)
    caminho = tmp_path / "inspecao.csv"
    rodar_captura(RODADA_02H17, gravar=True, caminho=caminho)
    antes = (caminho.read_bytes(), caminho.stat().st_mtime_ns)
    rodada = rodar_captura(RODADA_03H17, gravar=True, caminho=caminho)
    assert rodada.estado == SEM_MUDANCA and "já está no arquivo" in rodada.detalhe
    assert (caminho.read_bytes(), caminho.stat().st_mtime_ns) == antes
    assert ler_inspecao_algodao(caminho)["vista_em_utc"].tolist() == ["2026-01-13 02:17"]  # fica a primeira vez


def test_o_mesmo_dado_regravado_da_os_mesmos_bytes(monkeypatch, tmp_path):
    # Se ler e gravar de novo mudasse um byte (fim de linha do Windows, casas decimais), o git veria mudança sem
    # dado novo e o robô faria commit à toa.
    _servir(monkeypatch)
    caminho, copia = tmp_path / "inspecao.csv", tmp_path / "copia.csv"
    rodar_captura(RODADA_02H17, gravar=True, caminho=caminho)
    gravar_inspecao_algodao(ler_inspecao_algodao(caminho), copia)
    assert copia.read_bytes() == caminho.read_bytes() and b"\r\n" not in caminho.read_bytes()


def test_home_real_sem_manchete_e_verde_e_nao_cria_arquivo(monkeypatch, tmp_path):
    # A home de 10/08/2026: abriu normal, com a lista de notícias, mas sem 【棉花公检】. Estado de ~21 horas do dia.
    _servir(monkeypatch, html=HTML_HOME_SEM_MANCHETE)
    caminho = tmp_path / "inspecao.csv"
    rodada = rodar_captura(RODADA_02H17, gravar=True, caminho=caminho)
    assert rodada.estado == SEM_MANCHETE and CODIGO_SAIDA_POR_ESTADO[rodada.estado] == 0
    assert "15 notícias na lista" in rodada.detalhe
    assert not caminho.exists()


def test_home_sem_a_lista_de_noticias_de_sempre_e_erro_e_nao_sem_manchete(monkeypatch, tmp_path):
    # Dado real alterado: a home de 10/08/2026 com a hora tirada de cada item (o formato da lista mudou). Sem a lista
    # de sempre, "sem manchete" não é confiável: vermelho, para alguém olhar.
    sem_hora = HTML_HOME_SEM_MANCHETE.replace("<span>", "<em>").replace("</span>", "</em>")
    _servir(monkeypatch, html=sem_hora)
    rodada = rodar_captura(RODADA_02H17, gravar=True, caminho=tmp_path / "inspecao.csv")
    assert rodada.estado == ERRO and CODIGO_SAIDA_POR_ESTADO[rodada.estado] == 1
    assert "0 item(ns) de notícia" in rodada.detalhe


def _arquivo_com_o_corte_de_12_01(monkeypatch, tmp_path) -> Path:
    _servir(monkeypatch)
    caminho = tmp_path / "inspecao.csv"
    rodar_captura(RODADA_02H17, gravar=True, caminho=caminho)  # corte de 12/01, visto em 13/01 02:17 UTC
    return caminho


def test_alarme_so_passa_a_valer_depois_de_3_dias_sem_corte_novo(monkeypatch, tmp_path):
    caminho = _arquivo_com_o_corte_de_12_01(monkeypatch, tmp_path)
    antes = caminho.read_bytes()
    _servir(monkeypatch, html=HTML_HOME_SEM_MANCHETE)
    tres_dias = rodar_captura(datetime(2026, 1, 16, 2, 17, tzinfo=timezone.utc), gravar=True, caminho=caminho)
    assert tres_dias.estado == SEM_MANCHETE and tres_dias.aviso is None  # exatamente 3 dias: sem alarme
    passou = rodar_captura(datetime(2026, 1, 16, 3, 17, tzinfo=timezone.utc), gravar=True, caminho=caminho)
    assert passou.estado == SEM_MANCHETE and "3 dia(s) e 1 h" in passou.aviso
    _servir(monkeypatch)  # a mesma manchete velha de volta na home também não é corte novo
    velha = rodar_captura(datetime(2026, 1, 16, 3, 17, tzinfo=timezone.utc), gravar=True, caminho=caminho)
    assert velha.estado == SEM_MUDANCA and velha.aviso
    assert caminho.read_bytes() == antes


def test_alarme_deixa_vermelha_so_a_primeira_rodada_do_dia_utc(monkeypatch, tmp_path):
    # Pedido do Rocco: na entressafra e no Ano-Novo chinês, vermelho em toda rodada seriam dezenas de e-mails por
    # dia. Desde 15/12/2026, o vermelho é da primeira rodada do dia UTC, seja qual for a hora (antes, só às 01 h,
    # que o cron do GitHub pulou em 13 e 15/12): aqui, a primeira de 17/01 cai às 00:23.
    caminho = _arquivo_com_o_corte_de_12_01(monkeypatch, tmp_path)
    _servir(monkeypatch, html=HTML_HOME_SEM_MANCHETE)
    resumo = tmp_path / "resumo.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(resumo))
    a_primeira = rodar_captura(datetime(2026, 1, 17, 0, 23, tzinfo=timezone.utc), gravar=True, caminho=caminho,
                               primeira_rodada_do_dia=True)
    assert a_primeira.estado == SEM_CORTE_NOVO and CODIGO_SAIDA_POR_ESTADO[a_primeira.estado] == 4
    assert "sem manchete agora" in a_primeira.detalhe
    a_02h17 = rodar_captura(datetime(2026, 1, 17, 2, 17, tzinfo=timezone.utc), gravar=True, caminho=caminho,
                            primeira_rodada_do_dia=False)
    assert CODIGO_SAIDA_POR_ESTADO[a_02h17.estado] == 0 and a_02h17.estado == SEM_MANCHETE
    _escrever_no_github(a_02h17)
    texto = resumo.read_text(encoding="utf-8")
    assert "| **sem manchete agora** |" in texto
    assert "**Aviso (sem corte novo):** nenhuma data de corte nova há 4 dia(s) e 0 h" in texto


def test_sem_arquivo_nao_ha_alarme(monkeypatch, tmp_path):
    # Antes da primeira captura não há de onde contar os dias: fica verde.
    _servir(monkeypatch, html=HTML_HOME_SEM_MANCHETE)
    rodada = rodar_captura(datetime(2026, 8, 10, 13, 17, tzinfo=timezone.utc), gravar=True,
                           caminho=tmp_path / "inspecao.csv")
    assert rodada.estado == SEM_MANCHETE


def test_crawl_delay_lido_vai_para_o_resumo_a_cada_rodada(monkeypatch, tmp_path):
    resumo = tmp_path / "resumo.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(resumo))
    _servir(monkeypatch, html=HTML_HOME_SEM_MANCHETE)
    sem_pedido = rodar_captura(RODADA_02H17, gravar=True, caminho=tmp_path / "inspecao.csv")
    assert sem_pedido.crawl_delay == "nenhum"  # o robots.txt real de 07/12/2026 não pede
    # Dado real alterado: o mesmo robots.txt pedindo 5 s no grupo "*"; o cliente espera (sleep trocado aqui).
    pausas = []
    monkeypatch.setattr(cottonchina_inspecao_algodao.time, "sleep", pausas.append)
    _servir(monkeypatch, html=HTML_HOME_SEM_MANCHETE,
            robots=ROBOTS.replace(b"User-agent: *", b"User-agent: *\nCrawl-delay: 5", 1))
    com_pedido = rodar_captura(RODADA_03H17, gravar=True, caminho=tmp_path / "inspecao.csv")
    assert com_pedido.crawl_delay == "5 s" and pausas == [5.0]
    _escrever_no_github(sem_pedido)
    _escrever_no_github(com_pedido)
    texto = resumo.read_text(encoding="utf-8")
    assert "| Crawl-delay (robots.txt) |" in texto
    assert "| nenhum |" in texto and "| 5 s |" in texto


def test_robots_que_passa_a_proibir_a_home_bloqueia_e_nao_grava(monkeypatch, tmp_path):
    # Dado real alterado: o robots.txt de 07/12/2026 com a home proibida para todos.
    _servir(monkeypatch)
    caminho = tmp_path / "inspecao.csv"
    rodar_captura(RODADA_02H17, gravar=True, caminho=caminho)
    antes = caminho.read_bytes()
    _servir(monkeypatch, robots=ROBOTS.replace(b"User-agent: *", b"User-agent: *\nDisallow: /", 1))
    rodada = rodar_captura(RODADA_03H17, gravar=True, caminho=caminho)
    assert rodada.estado == BLOQUEADO and CODIGO_SAIDA_POR_ESTADO[rodada.estado] == 3
    assert caminho.read_bytes() == antes


def test_manchete_fora_do_padrao_e_erro_e_nao_grava(monkeypatch, tmp_path):
    _servir(monkeypatch, html=HTML_HOME.replace("全国棉花公证检验量", "全国棉花检验量"))
    caminho = tmp_path / "inspecao.csv"
    rodada = rodar_captura(RODADA_02H17, gravar=True, caminho=caminho)
    assert rodada.estado == ERRO and CODIGO_SAIDA_POR_ESTADO[rodada.estado] == 1
    assert not caminho.exists()


def test_github_recebe_estado_mensagem_de_commit_e_resumo(monkeypatch, tmp_path):
    _servir(monkeypatch)
    rodada = rodar_captura(RODADA_02H17, gravar=True, caminho=tmp_path / "inspecao.csv")
    assert mensagem_de_commit(rodada) == ("dados(producao): volume inspecionado (公检) China, corte 2026-01-12 = "
                                          "6819.2 mil t")
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "saida.txt"))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "resumo.md"))
    _escrever_no_github(rodada)
    saida = (tmp_path / "saida.txt").read_text(encoding="utf-8").splitlines()
    assert saida == ["estado=capturou", f"mensagem_commit={mensagem_de_commit(rodada)}"]
    assert "| **capturou** |" in (tmp_path / "resumo.md").read_text(encoding="utf-8")


def test_o_robo_grava_so_em_dados_producao():
    # O workflow só faz commit nesta pasta (exceção do CLAUDE.md); se o caminho mudar, o workflow muda junto.
    raiz = Path(__file__).resolve().parents[1]
    assert CAMINHO_INSPECAO_ALGODAO.parent == raiz / "data" / "processed" / "china_production"
