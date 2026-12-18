"""中国棉花信息网 (cottonchina.org.cn, do 全国棉花交易市场): manchete diária de 公检 (inspeção oficial do algodão)
na página inicial. Usado pelo teste de acesso (`testar_acesso_cottonchina`) e pelo script de atualização
(`atualizar_cottonchina_inspecao_algodao`).

A manchete "【棉花公检】AAAA年度全国棉花公证检验量N万吨（截至AAAA.M.D）" traz só o total NACIONAL em 万吨 e a data
de corte. O texto completo (Xinjiang, empresas, fardos) fica nas páginas .php, que o robots.txt do site proíbe a
robôs: não lemos. Só a home "/" é permitida, e o script confere isso no robots.txt antes de cada leitura.
A manchete fica poucas horas na home (vista às ~11:30 de Pequim em 07/12/2026 e já fora ~3 horas depois): quem
quiser a série tem de ler a home várias vezes por dia; o robô .github/workflows/capture-china-inspection.yml lê de hora em
hora (decisão em xinjiang/PRODUCAO.md).
O número é o 公证检验量 (volume inspecionado acumulado na safra): termômetro da produção, não a produção.
"""

import re
import time
from urllib.parse import parse_qs, urljoin, urlparse

import requests

# A regra do robots.txt é a mesma de todos os scripts que leem sites (RFC 9309, grupo do nosso robô ou "*",
# percent-encoding, Crawl-delay). Até 07/12/2026 este módulo tinha a própria cópia, só com o grupo "*".
from china_cotton_common.robots_txt_sites import caminho_permitido_no_robots, crawl_delay_no_robots

HOST_COTTONCHINA = "www.cottonchina.org.cn"
URL_HOME_COTTONCHINA = f"https://{HOST_COTTONCHINA}/"
URL_ROBOTS_COTTONCHINA = f"https://{HOST_COTTONCHINA}/robots.txt"
FONTE_INSPECAO_ALGODAO = "China Cotton Information Network (cottonchina.org.cn), home page headline"
TIMEOUT_COTTONCHINA_S = 30
# Identificação honesta: o script não finge ser navegador.
CABECALHOS_COTTONCHINA = {"User-Agent": "algodao-vitrine/0.1 (somente leitura)"}
# A home declara gb2312; gb18030 é o superconjunto e não quebra em caractere raro.
CODIFICACAO_COTTONCHINA = "gb18030"
MIL_TONELADAS_POR_WANDUN = 10  # 1 万吨 = 10 mil t
# Item da lista da home (copiado de 13/01/2026): <a href='...news_showa.php?articleid=310959&newstime=2026-01-13'
# ... title='【棉花公检】2025年度全国棉花公证检验量681.92万吨（截至2026.1.12）'>...</a><span>01/13 09:17</span>
PADRAO_MANCHETE_INSPECAO = re.compile(
    r"<a[^>]*href='(?P<link>[^']+)'[^>]*title='(?P<titulo>【棉花公检】\s*(?P<ano>\d{4})\s*年度全国棉花公证检验量"
    r"\s*(?P<wandun>[\d.]+)\s*万吨\s*[（(]\s*截至\s*(?P<a>\d{4})\.(?P<m>\d{1,2})\.(?P<d>\d{1,2})\s*[）)])'[^>]*>"
    r"[^<]*</a>\s*(?:<span>\s*(?P<mes>\d{2})/(?P<dia>\d{2})\s+(?P<hora>\d{2}:\d{2})\s*</span>)?")
# Qualquer item da lista de notícias com hora (link news_showa.php, título e "MM/DD HH:MM"), seja de 公检 ou não. É a
# prova de que a página lida é a home de sempre: sem nenhum deles, "sem manchete" não se distingue de layout mudado.
PADRAO_ITEM_LISTA_HOME = re.compile(
    r"<a[^>]*href='[^']*news_showa\.php\?articleid=\d+&newstime=\d{4}-\d{2}-\d{2}'[^>]*title='[^']+'[^>]*>"
    r"[^<]*</a>\s*<span>\s*\d{2}/\d{2}\s+\d{2}:\d{2}\s*</span>")
# Cópias da home no Internet Archive: 14 itens assim em 13/01/2026 e 15 em 10/08/2026. Abaixo de 8, a lista
# encolheu ou mudou de formato: alguém olha.
MINIMO_ITENS_LISTA_HOME = 8


class CottonchinaNaoRespondeu(Exception):
    pass


class CottonchinaProibidoNoRobots(CottonchinaNaoRespondeu):
    """O robots.txt passou a proibir a home (ou o caminho para onde ela redireciona). Filha de NaoRespondeu para
    quem já tratava os dois juntos (teste de acesso); o robô da captura separa: vira "bloqueado" e para."""


class CottonchinaFormatoInesperado(Exception):
    pass


class CottonchinaSemMancheteAgora(Exception):
    """A home não cita 【棉花公检】 agora (fora da safra ou manchete já fora da home): não é falha da fonte."""


def _url_e_do_cottonchina(url: str) -> bool:
    partes = urlparse(url)
    return partes.scheme == "https" and partes.hostname == HOST_COTTONCHINA


def baixar_cottonchina(url: str) -> tuple[bytes, float, str]:
    """Devolve (bytes, segundos, url final). Só aceita https no host do 中国棉花信息网, antes e depois de
    redirecionar (quem chama confere o caminho final no robots.txt)."""
    if not _url_e_do_cottonchina(url):
        raise CottonchinaNaoRespondeu(f"link fora do cottonchina recusado ({url})")
    inicio = time.perf_counter()
    try:
        resposta = requests.get(url, headers=CABECALHOS_COTTONCHINA, timeout=TIMEOUT_COTTONCHINA_S)
    except requests.RequestException as erro:
        raise CottonchinaNaoRespondeu(f"{type(erro).__name__} em {url}: {erro}") from None
    segundos = time.perf_counter() - inicio
    if not _url_e_do_cottonchina(resposta.url):
        raise CottonchinaNaoRespondeu(f"redirecionada para fora do cottonchina ({resposta.url})")
    if resposta.status_code != 200:
        raise CottonchinaNaoRespondeu(f"HTTP {resposta.status_code} em {url}")
    return resposta.content, segundos, resposta.url


def decodificar_home_cottonchina(conteudo: bytes) -> str:
    return conteudo.decode(CODIFICACAO_COTTONCHINA, "replace")


def ler_manchetes_inspecao(html: str) -> list[dict]:
    """Todas as manchetes de 公检 da home (pode haver mais de uma), da data de corte mais antiga à mais nova.
    `data_publicacao` vem do `newstime` do link e da hora ao lado; sem eles, fica vazia (nunca inventada)."""
    achadas = []
    for casamento in PADRAO_MANCHETE_INSPECAO.finditer(html):
        link = urljoin(URL_HOME_COTTONCHINA, casamento["link"])
        dia_publicado = parse_qs(urlparse(link).query).get("newstime", [""])[0]
        publicacao = f"{dia_publicado} {casamento['hora']}" if dia_publicado and casamento["hora"] else dia_publicado
        achadas.append({
            "ano_algodao": int(casamento["ano"]),
            "data_corte": f"{casamento['a']}-{int(casamento['m']):02d}-{int(casamento['d']):02d}",
            "mil_toneladas_china": round(float(casamento["wandun"]) * MIL_TONELADAS_POR_WANDUN, 2),
            "titulo": casamento["titulo"], "link_noticia": link, "data_publicacao": publicacao})
    return sorted(achadas, key=lambda manchete: manchete["data_corte"])


def baixar_robots_cottonchina() -> str:
    """O robots.txt do site, em texto. Separado da leitura da home para o robô mostrar o Crawl-delay a cada rodada,
    até nas que não acham manchete."""
    robots_bytes, _, _ = baixar_cottonchina(URL_ROBOTS_COTTONCHINA)
    return robots_bytes.decode("utf-8", "replace")


def baixar_manchetes_inspecao(robots: str | None = None) -> list[dict]:
    """Confere o robots.txt (o dado, ou baixa), lê a home e devolve as manchetes.
    - A home com a lista de notícias de sempre, mas sem 【棉花公检】: CottonchinaSemMancheteAgora (fora da safra ou
      manchete já saiu; não é falha).
    - 【棉花公检】 na home, mas fora do padrão, ou a lista de notícias sumida ou com menos de MINIMO_ITENS_LISTA_HOME
      itens: CottonchinaFormatoInesperado (layout ou título mudou, ou a página não é a home: alguém olha).
    - robots.txt proibindo a home, ou o caminho para onde ela redirecionou: CottonchinaProibidoNoRobots."""
    robots = baixar_robots_cottonchina() if robots is None else robots
    if not caminho_permitido_no_robots(robots, "/"):
        raise CottonchinaProibidoNoRobots("o robots.txt passou a proibir a home '/'; a fonte sai do ar para nós")
    pausa = crawl_delay_no_robots(robots)  # em 07/12/2026 o cottonchina não pede; se passar a pedir, respeitamos
    if pausa:
        time.sleep(pausa)
    home, _, url_final = baixar_cottonchina(URL_HOME_COTTONCHINA)
    caminho_final = urlparse(url_final).path or "/"
    if not caminho_permitido_no_robots(robots, caminho_final):
        raise CottonchinaProibidoNoRobots(f"a home redirecionou para {caminho_final}, que o robots.txt proíbe")
    html = decodificar_home_cottonchina(home)
    manchetes = ler_manchetes_inspecao(html)
    if not manchetes:
        if "【棉花公检】" in html:
            raise CottonchinaFormatoInesperado("a home cita 【棉花公检】, mas fora do padrão "
                                               "...全国棉花公证检验量N万吨（截至...）: layout ou título mudou")
        itens_lista = len(PADRAO_ITEM_LISTA_HOME.findall(html))
        if itens_lista < MINIMO_ITENS_LISTA_HOME:
            raise CottonchinaFormatoInesperado(
                f"a home tem {itens_lista} item(ns) de notícia no formato de sempre (mínimo {MINIMO_ITENS_LISTA_HOME}): "
                "layout mudou ou a página não é a home; sem isso, 'sem manchete' não é confiável")
        raise CottonchinaSemMancheteAgora(f"nenhuma manchete 【棉花公检】 na home agora ({itens_lista} notícias na lista)")
    return manchetes
