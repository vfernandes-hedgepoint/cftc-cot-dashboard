"""Leitor genérico de feeds de notícias (RSS 2.0 e Atom) para o monitor de notícias (demanda 4).

Usado pelo script de atualização (`atualizar_noticias`), que lê os sites cadastrados em
data/processed/cotton_news/sites_noticias.csv. Guarda só título, data, link e site, nunca o texto da notícia (direitos
autorais, BACKLOG). Só biblioteca padrão (xml.etree). O XML vem de fora a cada coleta; o que protege: o limite de
tamanho (5 MB), a proteção do Expat (desde a 2.4) contra expansão de entidades, e a tela nunca ler XML (só o
CSV). No Python 3.11 do robô (Expat 2.6.0, abaixo do 2.7.2 que a documentação pede), o pior caso é o robô gastar
memória e sair sem gravar.
"""

import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

import requests

from china_cotton_common.robots_txt_sites import caminho_permitido_no_robots, crawl_delay_no_robots

# Identificação honesta: o script não finge ser navegador.
CABECALHOS_FEED = {"User-Agent": "algodao-vitrine/0.1 (somente leitura)"}
TIMEOUT_FEED_S = 30  # por leitura (conectar, cada pedaço)
TEMPO_MAXIMO_DOWNLOAD_S = 90  # o download inteiro: um servidor que manda devagar não segura o robô
# Feed de verdade tem dezenas a centenas de KB (Cotton Incorporated: 552 KB, o maior visto em 07/12/2026). Acima
# disto, não é feed: corta antes de passar ao parser.
TAMANHO_MAXIMO_FEED_BYTES = 5_000_000
NS_ATOM = "{http://www.w3.org/2005/Atom}"
# O Expat só aceita encodings de um byte e UTF: feed chinês em gb2312/gbk/big5 é decodificado pelo Python antes.
ENCODINGS_QUE_O_EXPAT_LE = {"utf-8", "utf8", "us-ascii", "ascii", "iso-8859-1", "latin-1", "latin1", "utf-16"}
# gb18030 é o superconjunto de gb2312 e gbk: não quebra em caractere raro.
ENCODING_NO_LUGAR = {"gb2312": "gb18030", "gbk": "gb18030"}
PADRAO_DECLARACAO_XML = re.compile(rb"""^(\s*<\?xml[^>]*?encoding\s*=\s*["'])([^"']+)(["'])""")


class FeedNaoRespondeu(Exception):
    pass


class FeedFormatoInesperado(Exception):
    pass


class FeedProibidoNoRobots(Exception):
    pass


def _pedir(url: str, seguir_redirecionamento: bool) -> tuple[int, bytes, str]:
    """(código HTTP, corpo, url final). Só https, antes e depois de redirecionar."""
    if urlparse(url).scheme != "https":
        raise FeedNaoRespondeu(f"{url}: só https")
    comeco = time.monotonic()
    pedacos, tamanho = [], 0
    try:
        with requests.get(url, headers=CABECALHOS_FEED, timeout=TIMEOUT_FEED_S, stream=True,
                          allow_redirects=seguir_redirecionamento) as resposta:
            # iter_content converte os erros do urllib3 no meio da leitura em exceções do requests.
            for pedaco in resposta.iter_content(64 * 1024):
                pedacos.append(pedaco)
                tamanho += len(pedaco)
                if tamanho > TAMANHO_MAXIMO_FEED_BYTES:
                    raise FeedFormatoInesperado(f"{url}: mais de {TAMANHO_MAXIMO_FEED_BYTES:,} bytes, não parece feed")
                if time.monotonic() - comeco > TEMPO_MAXIMO_DOWNLOAD_S:
                    raise FeedNaoRespondeu(f"{url}: download passou de {TEMPO_MAXIMO_DOWNLOAD_S} s")
            codigo, url_final, destino = resposta.status_code, resposta.url, resposta.headers.get("Location", "")
    except requests.RequestException as erro:
        raise FeedNaoRespondeu(f"{url}: {type(erro).__name__}: {erro}") from erro
    if urlparse(url_final).scheme != "https":
        raise FeedNaoRespondeu(f"{url}: redirecionou para {url_final}, que não é https")
    if 300 <= codigo < 400:
        raise FeedNaoRespondeu(f"{url}: HTTP {codigo} para {destino}; cadastre o endereço final")
    return codigo, b"".join(pedacos), url_final


def conferir_robots(url_feed: str) -> float | None:
    """Erro se o robots.txt do site proibir o caminho do feed; devolve o Crawl-delay pedido (ou None).
    Sem robots.txt (404 ou 410), permitido. Outros erros (403, 5xx): o site não responde para nós, mais
    conservador que a RFC 9309 (que deixa ler com 4xx)."""
    partes = urlparse(url_feed)
    codigo, corpo, _ = _pedir(f"https://{partes.netloc}/robots.txt", seguir_redirecionamento=True)
    if codigo in (404, 410):
        return None
    if codigo != 200:
        raise FeedNaoRespondeu(f"robots.txt de {partes.netloc}: HTTP {codigo}")
    robots = corpo.decode("utf-8", "replace")
    caminho = (partes.path or "/") + (f"?{partes.query}" if partes.query else "")
    if not caminho_permitido_no_robots(robots, caminho):
        raise FeedProibidoNoRobots(f"o robots.txt de {partes.netloc} proíbe {caminho}")
    return crawl_delay_no_robots(robots)


def baixar_feed(url_feed: str) -> tuple[bytes, float]:
    """(corpo, segundos). Não segue redirecionamento: o feed redirecionado iria para um caminho (ou host) cujo
    robots.txt não foi conferido; o erro pede o cadastro do endereço final."""
    comeco = time.monotonic()
    codigo, corpo, _ = _pedir(url_feed, seguir_redirecionamento=False)
    if codigo != 200:
        raise FeedNaoRespondeu(f"{url_feed}: HTTP {codigo}")
    return corpo, time.monotonic() - comeco


def _em_utf8_se_preciso(conteudo: bytes) -> bytes:
    declaracao = PADRAO_DECLARACAO_XML.match(conteudo)
    if not declaracao or declaracao.group(2).decode("ascii", "replace").lower() in ENCODINGS_QUE_O_EXPAT_LE:
        return conteudo
    declarado = declaracao.group(2).decode("ascii", "replace").lower()
    try:
        texto = conteudo.decode(ENCODING_NO_LUGAR.get(declarado, declarado))
    except (LookupError, UnicodeDecodeError) as erro:
        raise FeedFormatoInesperado(f"encoding declarado {declarado!r} não decodifica ({erro})") from erro
    return PADRAO_DECLARACAO_XML.sub(rb"\1utf-8\3", texto.encode("utf-8"), count=1)


def _data_utc(texto: str, rss: bool) -> datetime | None:
    """RSS usa a data do e-mail (RFC 822); Atom, ISO 8601. Sem fuso (ou "-0000", fuso desconhecido), fica sem data:
    não supomos um fuso."""
    texto = texto.strip()
    if not texto:
        return None
    try:
        data = parsedate_to_datetime(texto) if rss else datetime.fromisoformat(texto.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return None if data.tzinfo is None else data.astimezone(timezone.utc)


def _texto(elemento: ET.Element | None) -> str:
    # itertext: o título Atom type="xhtml" vem dentro de um <div>, e findtext devolveria vazio.
    return "" if elemento is None else " ".join("".join(elemento.itertext()).split())


def ler_feed(conteudo: bytes) -> tuple[str, list[dict]]:
    """(formato, notícias com titulo, link e data_publicacao em UTC ou None)."""
    try:
        raiz = ET.fromstring(_em_utf8_se_preciso(conteudo))
    except (ET.ParseError, ValueError) as erro:
        raise FeedFormatoInesperado(f"não é XML ({erro}); começo: {conteudo[:80]!r}") from erro
    noticias = []
    if raiz.tag == "rss":
        formato = f"RSS {raiz.get('version')}"
        for item in raiz.iterfind("./channel/item"):
            noticias.append({"titulo": _texto(item.find("title")), "link": _texto(item.find("link")),
                             "data_publicacao": _data_utc(item.findtext("pubDate") or "", rss=True)})
    elif raiz.tag == f"{NS_ATOM}feed":
        formato = "Atom"
        for entrada in raiz.iterfind(f"{NS_ATOM}entry"):
            # `published` antes de `updated`: no ICAC, o `updated` muda quando a página é editada (07/12/2026).
            data = entrada.findtext(f"{NS_ATOM}published") or entrada.findtext(f"{NS_ATOM}updated") or ""
            link = next((l.get("href") for l in entrada.iterfind(f"{NS_ATOM}link")
                         if l.get("rel", "alternate") == "alternate"), "")
            noticias.append({"titulo": _texto(entrada.find(f"{NS_ATOM}title")), "link": (link or "").strip(),
                             "data_publicacao": _data_utc(data, rss=False)})
    else:
        raise FeedFormatoInesperado(f"raiz <{raiz.tag}> não é RSS nem Atom")
    noticias = [n for n in noticias if n["titulo"] and n["link"].startswith(("https://", "http://"))]
    if not noticias:
        raise FeedFormatoInesperado(f"{formato} sem nenhuma notícia com título e link")
    return formato, noticias
