"""Leitura de feeds RSS/Atom, pedidos HTTP e regra do robots.txt, com recortes reais de 07/12/2026
(tests/fixtures/cotton_news/).

- icac_feed_rss_*: os 10 itens do feed RSS real, sem o texto das notícias (content/description), que o monitor
  nunca guarda; icac_feed_atom_*: os 4 primeiros itens do Atom, também sem o texto.
- icac_sitemap_index_*: o sitemap citado no robots.txt do ICAC (XML que não é feed).
- Os pedidos HTTP são servidos por um `requests.get` falso que devolve esses recortes, como o servidor devolveria.
"""

from datetime import datetime, timezone
from pathlib import Path

import pytest
import requests

from cotton_news import leitor_feeds_noticias
from cotton_news.leitor_feeds_noticias import (FeedFormatoInesperado, FeedNaoRespondeu, FeedProibidoNoRobots,
                                               baixar_feed, conferir_robots, ler_feed)
from china_cotton_common.robots_txt_sites import caminho_permitido_no_robots, crawl_delay_no_robots

PASTA = Path(__file__).parent / "fixtures" / "cotton_news"
RSS_ICAC = (PASTA / "icac_feed_rss_2026_12_07_recorte.xml").read_bytes()
ATOM_ICAC = (PASTA / "icac_feed_atom_2026_12_07_recorte.xml").read_bytes()
ROBOTS_ICAC = (PASTA / "icac_robots_2026_12_07.txt").read_text(encoding="utf-8")
ROBOTS_COTTONCHINA = (PASTA / "cottonchina_robots_2026_12_07.txt").read_text(encoding="utf-8")


def test_rss_do_icac_le_titulo_link_e_data_em_utc():
    formato, noticias = ler_feed(RSS_ICAC)
    assert formato == "RSS 2.0"
    assert len(noticias) == 10
    assert noticias[0] == {
        "titulo": "ICAC Reports Record Cotton Production Under Identity Programs",
        "link": "https://icac.org/icac-reports-record-cotton-production-under-identity-programs",
        "data_publicacao": datetime(2026, 12, 2, 16, 4, 21, tzinfo=timezone.utc),
    }


def test_atom_do_icac_usa_published_e_nao_updated():
    # No Atom do ICAC, `updated` (04/12) muda quando a página é editada; a publicação é o `published` (02/12),
    # a mesma data do pubDate do RSS.
    formato, noticias = ler_feed(ATOM_ICAC)
    assert formato == "Atom"
    assert len(noticias) == 4
    assert noticias[0]["titulo"] == "ICAC Reports Record Cotton Production Under Identity Programs"
    assert noticias[0]["data_publicacao"] == datetime(2026, 12, 2, 16, 4, 21, tzinfo=timezone.utc)


def test_rss_e_atom_do_mesmo_site_dao_as_mesmas_noticias():
    assert [n["link"] for n in ler_feed(RSS_ICAC)[1][:4]] == [n["link"] for n in ler_feed(ATOM_ICAC)[1]]


def test_feed_em_gb2312_e_lido():
    # Bug da revisão: o Expat não aceita encoding de vários bytes (ValueError fora do except) e derrubava a coleta
    # de todos os sites. Sem recorte real de feed chinês com termos que permitam guardá-lo, o feed real do ICAC é
    # recodificado em gb2312 com a declaração trocada, como um site chinês serviria.
    em_gb2312 = RSS_ICAC.decode("utf-8").replace('encoding="UTF-8"', 'encoding="gb2312"', 1).encode("gb18030")
    assert ler_feed(em_gb2312) == ler_feed(RSS_ICAC)


def test_encoding_declarado_desconhecido_e_formato_inesperado():
    desconhecido = RSS_ICAC.replace(b'encoding="UTF-8"', b'encoding="nao-existe"', 1)
    with pytest.raises(FeedFormatoInesperado, match="não decodifica"):
        ler_feed(desconhecido)


def test_feed_cortado_no_meio_nao_e_lido():
    with pytest.raises(FeedFormatoInesperado, match="não é XML"):
        ler_feed(RSS_ICAC[: len(RSS_ICAC) // 2])


def test_xml_que_nao_e_feed_nao_e_lido():
    with pytest.raises(FeedFormatoInesperado, match="não é RSS nem Atom"):
        ler_feed((PASTA / "icac_sitemap_index_2026_12_07.xml").read_bytes())


def test_robots_do_icac_permite_o_feed_e_junta_os_dois_grupos_gerais():
    assert caminho_permitido_no_robots(ROBOTS_ICAC, "/feed")
    assert caminho_permitido_no_robots(ROBOTS_ICAC, "/feed/atom/")
    # A regra do primeiro grupo "User-agent: *" vale mesmo com o segundo grupo (Yoast) vazio depois.
    assert not caminho_permitido_no_robots(ROBOTS_ICAC, "/wp-admin/options.php")
    assert caminho_permitido_no_robots(ROBOTS_ICAC, "/wp-admin/admin-ajax.php")  # Allow mais longo ganha
    assert crawl_delay_no_robots(ROBOTS_ICAC) == 10.0


def test_robots_do_cottonchina_proibe_php_e_libera_english():
    assert not caminho_permitido_no_robots(ROBOTS_COTTONCHINA, "/index.php")
    assert not caminho_permitido_no_robots(ROBOTS_COTTONCHINA, "/special/lunchu26/")  # /s*/
    assert caminho_permitido_no_robots(ROBOTS_COTTONCHINA, "/")
    assert caminho_permitido_no_robots(ROBOTS_COTTONCHINA, "/english/")
    # "/*/*.php" e "/english/" têm o mesmo tamanho (9): no empate vale o Allow (RFC 9309, seção 2.2.2).
    assert caminho_permitido_no_robots(ROBOTS_COTTONCHINA, "/english/policy.php")
    assert crawl_delay_no_robots(ROBOTS_COTTONCHINA) is None


def test_robots_compara_sem_percent_encoding():
    # Bug da revisão: "/%73pecial/" (s codificado) passava pelo "Disallow: /s*/".
    assert not caminho_permitido_no_robots(ROBOTS_COTTONCHINA, "/%73pecial/lunchu26/")


def test_grupo_com_o_nome_do_nosso_robo_vale_no_lugar_do_geral():
    # Bug da revisão: só o grupo "*" era lido. O robots.txt real do ICAC com um grupo para o nosso robô no fim.
    com_nosso_grupo = ROBOTS_ICAC + "\nUser-agent: algodao-vitrine\nDisallow: /\n"
    assert not caminho_permitido_no_robots(com_nosso_grupo, "/feed")
    assert crawl_delay_no_robots(com_nosso_grupo) is None  # o Crawl-delay do "*" não vale para o nosso grupo


class _RespostaFalsa:
    """O que o requests devolve com stream=True: só o que `_pedir` usa."""

    def __init__(self, url, codigo=200, corpo=b"", location="", erro_no_meio=None, repeticoes=1):
        self.url, self.status_code, self.headers = url, codigo, {"Location": location}
        self._corpo, self._erro, self._repeticoes = corpo, erro_no_meio, repeticoes

    def __enter__(self):
        return self

    def __exit__(self, *excecao):
        return False

    def iter_content(self, tamanho):
        for _ in range(self._repeticoes):
            yield self._corpo
        if self._erro:
            raise self._erro


def _servir(monkeypatch, respostas: dict):
    monkeypatch.setattr(leitor_feeds_noticias.requests, "get", lambda url, **_: respostas[url])


def test_baixar_feed_e_conferir_robots_com_as_respostas_reais(monkeypatch):
    _servir(monkeypatch, {
        "https://icac.org/robots.txt": _RespostaFalsa("https://icac.org/robots.txt", corpo=ROBOTS_ICAC.encode()),
        "https://icac.org/feed": _RespostaFalsa("https://icac.org/feed", corpo=RSS_ICAC)})
    assert conferir_robots("https://icac.org/feed") == 10.0
    assert baixar_feed("https://icac.org/feed")[0] == RSS_ICAC


def test_robots_404_libera_403_e_erro_e_disallow_proibe(monkeypatch):
    url = "https://www.cottonchina.org.cn/robots.txt"
    _servir(monkeypatch, {url: _RespostaFalsa(url, codigo=404)})
    assert conferir_robots("https://www.cottonchina.org.cn/feed") is None
    _servir(monkeypatch, {url: _RespostaFalsa(url, codigo=403)})
    with pytest.raises(FeedNaoRespondeu, match="HTTP 403"):
        conferir_robots("https://www.cottonchina.org.cn/feed")
    _servir(monkeypatch, {url: _RespostaFalsa(url, corpo=ROBOTS_COTTONCHINA.encode())})
    with pytest.raises(FeedProibidoNoRobots):
        conferir_robots("https://www.cottonchina.org.cn/index.php")


def test_so_https_e_feed_redirecionado_nao_e_seguido(monkeypatch):
    with pytest.raises(FeedNaoRespondeu, match="só https"):
        baixar_feed("http://icac.org/feed")
    # Bug da revisão: o feed redirecionado iria a um caminho (ou host) cujo robots.txt não foi conferido.
    _servir(monkeypatch, {"https://icac.org/feed": _RespostaFalsa("https://icac.org/feed", codigo=301,
                                                                  location="https://outro.example/feed")})
    with pytest.raises(FeedNaoRespondeu, match="cadastre o endereço final"):
        baixar_feed("https://icac.org/feed")


def test_erro_de_rede_no_meio_do_download_vira_feed_nao_respondeu(monkeypatch):
    # Bug da revisão: com raw.read, o erro do urllib3 no meio da leitura escapava do except e derrubava todos os
    # sites. iter_content o converte em ChunkedEncodingError (do requests).
    erro = requests.exceptions.ChunkedEncodingError("conexão caiu")
    _servir(monkeypatch, {"https://icac.org/feed": _RespostaFalsa("https://icac.org/feed", corpo=RSS_ICAC[:500],
                                                                  erro_no_meio=erro)})
    with pytest.raises(FeedNaoRespondeu, match="ChunkedEncodingError"):
        baixar_feed("https://icac.org/feed")


def test_resposta_grande_demais_nao_e_feed(monkeypatch):
    repeticoes = leitor_feeds_noticias.TAMANHO_MAXIMO_FEED_BYTES // len(RSS_ICAC) + 2
    _servir(monkeypatch, {"https://icac.org/feed": _RespostaFalsa("https://icac.org/feed", corpo=RSS_ICAC,
                                                                  repeticoes=repeticoes)})
    with pytest.raises(FeedFormatoInesperado, match="não parece feed"):
        baixar_feed("https://icac.org/feed")
