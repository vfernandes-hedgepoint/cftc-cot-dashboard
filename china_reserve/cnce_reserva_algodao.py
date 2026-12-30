"""Mercado Nacional de Algodão (全国棉花交易市场, CNCE, www.cnce.cn): resultados diários e anúncios dos programas
da reserva estatal de algodão (中央储备棉). Usado pelo teste de acesso (`testar_acesso_cnce_reserva`) e pelo script
de atualização (`atualizar_cnce_reserva_algodao`).

Os resultados diários de venda ("【销售结果】储备棉销售成交率…（m.d）") são artigos soltos
news_show.php?articleid=N: nenhuma lista pública os reúne, então o script varre IDs (README do módulo). Guardamos
só os números de cada pregão, com o link do artigo; nunca o texto.
"""

import re
import time
from datetime import datetime
from urllib.parse import urljoin, urlparse

import requests

from china_cotton_common.robots_txt_sites import caminho_permitido_no_robots, crawl_delay_no_robots

# Só http: em 07/12/2026 o https de www.cnce.cn não respondeu (timeout de conexão) e o http respondeu.
# Nenhuma chave é enviada; o SSL nunca é desligado.
HOST_CNCE = "www.cnce.cn"
URL_HOME_CNCE = f"http://{HOST_CNCE}/"
URL_ROBOTS_CNCE = f"http://{HOST_CNCE}/robots.txt"
URL_LISTA_ANUNCIOS_CNCE = f"http://{HOST_CNCE}/news_more.php?newskey=gg"
URL_ARTIGO_CNCE = f"http://{HOST_CNCE}/news_show.php?articleid={{articleid}}"
FONTE_RESERVA_CNCE = "China National Cotton Exchange (全国棉花交易市场, cnce.cn), daily sale results"
FONTE_ANUNCIOS_CNCE = "China National Cotton Exchange (全国棉花交易市场, cnce.cn), announcements list"
TIMEOUT_CNCE_S = 30
# Identificação honesta: o script não finge ser navegador.
CABECALHOS_CNCE = {"User-Agent": "algodao-vitrine/0.1 (somente leitura)"}
# O site declara gb2312; gb18030 é o superconjunto e não quebra em caractere raro.
CODIFICACAO_CNCE = "gb18030"
# Se o site trocar de charset, a decodificação daria títulos ilegíveis e a varredura leria 0 pregões em silêncio.
PADRAO_CHARSET_GB = re.compile(r'charset=(?:gb2312|gbk|gb18030)', re.I)
MAXIMO_REDIRECIONAMENTOS_CNCE = 3

PADRAO_TITULO_ARTIGO = re.compile(r'<div class="l2_news_t">(.*?)</div>', re.S)
PADRAO_DATA_ARTIGO = re.compile(r'<div class="l2_news_time_c">\s*(20\d\d)年(\d\d)月(\d\d)日\s+(\d\d:\d\d)')
PADRAO_CORPO_ARTIGO = re.compile(r'<div class="l2_news_c">(.*?)</div>', re.S)
PADRAO_ITEM_LISTA_CNCE = re.compile(r"<li><a href='([^']+)'[^>]*>(.*?)</a><span>(\d\d)/(\d\d)/(\d\d)</span>", re.S)
PADRAO_LINK_ARTIGO = re.compile(r"articleid=(\d+)")
# Ex.: "9月29日储备棉销售资源2456.2100吨，实际成交2456.2100吨，成交率100%。平均成交价格17636元/吨"; em 20/09/2026
# (320046) veio "成交率99.51%，平均成交价格": depois da taxa, "。" ou "，".
PADRAO_RESULTADO_DIA = re.compile(
    r"(\d{1,2})月(\d{1,2})日储备棉销售资源([\d.]+)吨[，,]\s*实际成交([\d.]+)吨[，,]\s*成交率([\d.]+)%[。.，,]?\s*"
    r"平均成交价格(\d+)元/吨")
# O "折3128价格" que vem logo depois do preço médio geral (os por origem vêm com o nome da origem antes).
PADRAO_PRECO_3128 = re.compile(r"平均成交价格\d+元/吨[^。]*?折3128价格(\d+)元/吨")
PADRAO_PRECO_ORIGEM = re.compile(r"(新疆棉|地产棉|进口棉)成交均价(\d+)元/吨")
PADRAO_ACUMULADO = re.compile(
    r"(\d{1,2})月(\d{1,2})日至(\d{1,2})月(\d{1,2})日累计成交总量([\d.]+)吨[，,]\s*成交率([\d.]+)%")
COLUNA_PRECO_ORIGEM = {"新疆棉": "preco_xinjiang_yuan_t", "进口棉": "preco_importado_yuan_t",
                       "地产棉": "preco_local_yuan_t"}
# Títulos dos anúncios que interessam: início e fim de programa de venda ou de compra da reserva, e as regras
# (办法, 细则) publicadas junto. Em 2026: "关于2026年中央储备棉销售的公告" (início), "关于停止2026年中央储备棉销售
# 的公告" (parada) e "关于发布《2026年中央储备棉销售实施细则》的公告" (regras).
TIPOS_ANUNCIO_RESERVA = [("parada_venda", re.compile(r"^关于停止20\d\d年中央储备棉(?:销售|轮出)的公告")),
                         ("venda", re.compile(r"^关于20\d\d年中央储备棉(?:销售|轮出)的公告")),
                         ("parada_compra", re.compile(r"^关于停止20\d\d年中央储备棉(?:收储|轮入|进口棉轮入)的公告")),
                         ("compra", re.compile(r"^关于20\d\d年中央储备棉(?:收储|轮入|进口棉轮入)的公告")),
                         # Também regras de inspeção e de saída ("2026年中央储备棉出库公证检验实施细则", visto em 07/12).
                         ("regras", re.compile(r"20\d\d年中央储备棉.*(?:办法|细则)"))]


class CnceNaoRespondeu(Exception):
    pass


class CnceFormatoInesperado(Exception):
    pass


def _url_e_do_cnce(url: str) -> bool:
    partes = urlparse(url)
    return partes.scheme == "http" and partes.hostname == HOST_CNCE


def _pedir_cnce(url: str) -> requests.Response:
    """Segue redirecionamento à mão, e só dentro de http://www.cnce.cn: o pedido nunca chega a outro host (o
    cottonchina, por exemplo, cujo robots.txt proíbe robôs)."""
    for _ in range(MAXIMO_REDIRECIONAMENTOS_CNCE + 1):
        if not _url_e_do_cnce(url):
            raise CnceNaoRespondeu(f"link ou redirecionamento fora do CNCE recusado ({url})")
        try:
            resposta = requests.get(url, headers=CABECALHOS_CNCE, timeout=TIMEOUT_CNCE_S, allow_redirects=False)
        except requests.RequestException as erro:
            raise CnceNaoRespondeu(f"{type(erro).__name__} em {url}: {erro}") from None
        if not resposta.is_redirect:
            return resposta
        url = urljoin(url, resposta.headers.get("Location", ""))
    raise CnceNaoRespondeu(f"mais de {MAXIMO_REDIRECIONAMENTOS_CNCE} redirecionamentos")


def baixar_pagina_cnce(url: str, aceitar_404: bool = False) -> tuple[str | None, float]:
    """(texto, segundos). Só http no host do CNCE. Com aceitar_404, devolve (None, s) para HTTP 404."""
    inicio = time.perf_counter()
    resposta = _pedir_cnce(url)
    segundos = time.perf_counter() - inicio
    if aceitar_404 and resposta.status_code == 404:
        return None, segundos
    if resposta.status_code != 200:
        raise CnceNaoRespondeu(f"HTTP {resposta.status_code} em {url}")
    return resposta.content.decode(CODIFICACAO_CNCE, "replace"), segundos


def conferir_robots_cnce() -> float | None:
    """Erro se o robots.txt passar a proibir a lista ou os artigos; devolve o Crawl-delay pedido (ou None). Em
    07/12/2026 ele é vazio (tudo permitido). Sem robots.txt (404), tudo permitido (RFC 9309)."""
    robots, _ = baixar_pagina_cnce(URL_ROBOTS_CNCE, aceitar_404=True)
    if robots is None:
        return None
    for caminho in ("/", "/news_more.php?newskey=gg", "/news_show.php?articleid=1"):
        if not caminho_permitido_no_robots(robots, caminho):
            raise CnceNaoRespondeu(f"o robots.txt do CNCE passou a proibir {caminho}")
    return crawl_delay_no_robots(robots)


def texto_sem_html(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>|&nbsp;", " ", html)).strip()


def ler_artigo_cnce(html: str) -> dict | None:
    """{titulo, data_publicacao (None se faltar), corpo (texto)}; None se o ID estiver em branco (artigo de outra
    seção ou de assinante: o site devolve a página com a div do título presente e vazia, como no 317601).
    Sem a div do título ou sem charset GB: o layout mudou, e é erro (senão todo ID viraria "em branco")."""
    if not PADRAO_CHARSET_GB.search(html[:2000]):
        raise CnceFormatoInesperado("a página não declara mais charset gb2312/gbk/gb18030")
    titulo, data, corpo = (PADRAO_TITULO_ARTIGO.search(html), PADRAO_DATA_ARTIGO.search(html),
                           PADRAO_CORPO_ARTIGO.search(html))
    if not titulo:
        raise CnceFormatoInesperado("página de artigo sem a div l2_news_t: o layout mudou")
    if not texto_sem_html(titulo.group(1)):
        return None
    # Sem data, só é erro se for resultado de venda (ler_resultado_venda_reserva): um artigo esquisito de outro
    # assunto não derruba a varredura.
    publicacao = datetime.strptime("{}-{}-{} {}".format(*data.groups()), "%Y-%m-%d %H:%M") if data else None
    return {"titulo": texto_sem_html(titulo.group(1)), "data_publicacao": publicacao,
            "corpo": texto_sem_html(corpo.group(1)) if corpo else ""}


def e_resultado_de_venda(artigo: dict) -> bool:
    return artigo["titulo"].startswith("【销售结果】") and "储备棉" in artigo["titulo"]


def ler_resultado_venda_reserva(artigo: dict) -> dict:
    """Os números de um pregão de venda. O ano do pregão vem da data de publicação (o texto só diz "9月29日")."""
    texto = artigo["corpo"]
    dia = PADRAO_RESULTADO_DIA.search(texto)
    if not dia:
        raise CnceFormatoInesperado(f"'{artigo['titulo']}' sem a frase '储备棉销售资源…实际成交…成交率…平均成交价格'")
    publicacao = artigo["data_publicacao"]
    if publicacao is None:
        raise CnceFormatoInesperado(f"'{artigo['titulo']}' sem data de publicação")
    data_pregao = datetime(publicacao.year, int(dia.group(1)), int(dia.group(2)))
    if data_pregao > publicacao:  # pregão de 31/12 publicado em 01/01: o ano é o anterior
        data_pregao = data_pregao.replace(year=publicacao.year - 1)
    preco_3128 = PADRAO_PRECO_3128.search(texto)
    acumulado = PADRAO_ACUMULADO.search(texto)
    resultado = {
        "data_pregao": data_pregao, "ofertado_t": float(dia.group(3)), "vendido_t": float(dia.group(4)),
        "taxa_venda_pct": float(dia.group(5)), "preco_medio_yuan_t": float(dia.group(6)),
        "preco_3128_yuan_t": float(preco_3128.group(1)) if preco_3128 else None,
        "preco_xinjiang_yuan_t": None, "preco_importado_yuan_t": None, "preco_local_yuan_t": None,
        # O acumulado não vem no primeiro dia do programa (o próprio dia é o acumulado): fica vazio, não copiado.
        "inicio_acumulado": None, "acumulado_informado_t": None, "taxa_acumulada_informada_pct": None,
        "titulo": artigo["titulo"], "data_publicacao": publicacao,
    }
    for origem, preco in PADRAO_PRECO_ORIGEM.findall(texto):
        resultado[COLUNA_PRECO_ORIGEM[origem]] = float(preco)
    for origem, coluna in COLUNA_PRECO_ORIGEM.items():
        # Origem citada sem preço lido = a redação mudou; a tela diria "origem não vendida", o que seria falso.
        if origem in texto and resultado[coluna] is None:
            raise CnceFormatoInesperado(f"'{artigo['titulo']}' cita {origem} sem '{origem}成交均价N元/吨'")
    if preco_3128 is None and "折3128价格" in texto:
        raise CnceFormatoInesperado(f"'{artigo['titulo']}' cita 折3128价格 fora do padrão")
    if acumulado:
        m1, d1, _, _, total, taxa = acumulado.groups()
        resultado.update(inicio_acumulado=datetime(publicacao.year, int(m1), int(d1)),
                         acumulado_informado_t=float(total), taxa_acumulada_informada_pct=float(taxa))
    return resultado


def ler_anuncios_reserva(html_lista: str) -> list[dict]:
    """Anúncios da lista "CNCE公告" sobre programas da reserva: {data, tipo, titulo, link}. Erro se a página não
    tiver nenhum item (layout mudou). Título com "年中央储备棉" que não casa com nenhum tipo sai como tipo "outro"
    (a tela mostra; um programa novo escrito de outro jeito não some em silêncio)."""
    itens = PADRAO_ITEM_LISTA_CNCE.findall(html_lista)
    if not itens:
        raise CnceFormatoInesperado("página da lista de anúncios sem nenhum item <li><a ...><span>aa/mm/dd</span>")
    anuncios = []
    for link, titulo_html, aa, mm, dd in itens:
        titulo = texto_sem_html(titulo_html)
        tipo = next((nome for nome, padrao in TIPOS_ANUNCIO_RESERVA if padrao.search(titulo)), None)
        if tipo is None and re.search(r"20\d\d年(?:度)?中央储备棉", titulo) and "挂牌" not in titulo:
            tipo = "outro"
        if tipo:
            anuncios.append({"data": datetime(2000 + int(aa), int(mm), int(dd)), "tipo": tipo, "titulo": titulo,
                             "link": urljoin(URL_LISTA_ANUNCIOS_CNCE, link)})
    return anuncios


def maior_articleid(html: str) -> int:
    ids = [int(numero) for numero in PADRAO_LINK_ARTIGO.findall(html)]
    if not ids:
        raise CnceFormatoInesperado("página sem nenhum link news_show.php?articleid=N")
    return max(ids)
