"""Atualiza data/processed/cotton_news/noticias_sites_feeds.csv: título, data, site e link das notícias de cada site cadastrado
em data/processed/cotton_news/sites_noticias.csv (feeds RSS/Atom). Nunca o texto da notícia (direitos autorais).
Roda sem interação (GitHub Actions). Não precisa de chave. Dois pedidos por site (robots.txt e feed), com pelo
menos 10 s entre pedidos, ou o Crawl-delay do site se for maior: ~10 s para o primeiro site e ~20 s para cada
um dos seguintes.

Da raiz do projeto:
    python -m cotton_news.atualizar_noticias            # só baixa e mostra
    python -m cotton_news.atualizar_noticias --gravar   # junta ao arquivo e grava
    python -m cotton_news.atualizar_noticias --adicionar "ICAC" https://icac.org/feed en https://icac.org/terms-and-conditions

`--adicionar` testa o robots.txt e o feed antes de cadastrar; leia os termos do site antes (CLAUDE.md).
Se um site falhar, grava as notícias dos que responderam (juntar nunca perde notícia) e sai com código 1, para o
robô ficar vermelho; o motivo vai para o stderr. O robô (demanda 5) precisa então de `if: always()` no passo do
commit, senão o que foi gravado se perde.
"""

import argparse
import sys
import time
from datetime import datetime

import pandas as pd

from cotton_news.leitor_feeds_noticias import (FeedFormatoInesperado, FeedNaoRespondeu, FeedProibidoNoRobots,
                                               baixar_feed, conferir_robots, ler_feed)
from cotton_news.arquivo_noticias import (COLUNAS_NOTICIAS, COLUNAS_SITES_NOTICIAS, gravar_noticias,
                                               gravar_sites_noticias, ler_noticias, ler_sites_noticias,
                                               padronizar_noticias)

INTERVALO_MINIMO_ENTRE_PEDIDOS_S = 10
ERROS_DE_FEED = (FeedNaoRespondeu, FeedFormatoInesperado, FeedProibidoNoRobots)


def _esperar_crawl_delay(crawl_delay: float | None) -> None:
    time.sleep(max(INTERVALO_MINIMO_ENTRE_PEDIDOS_S, crawl_delay or 0))


def noticias_em_tabela(site: pd.Series, noticias: list[dict], data_coleta: datetime) -> pd.DataFrame:
    linhas = [{"site": site["nome_site"], "titulo": n["titulo"], "link": n["link"], "idioma": site["idioma"],
               "url_feed": site["url_feed"], "data_coleta": data_coleta,
               # UTC sem fuso no arquivo (o README diz que é UTC).
               "data_publicacao": None if n["data_publicacao"] is None else n["data_publicacao"].replace(tzinfo=None)}
              for n in noticias]
    return padronizar_noticias(pd.DataFrame(linhas, columns=COLUNAS_NOTICIAS))


def juntar_noticias(atual: pd.DataFrame | None, novas: pd.DataFrame) -> pd.DataFrame:
    """O feed só traz as últimas notícias: o arquivo acumula. O mesmo link fica uma vez só, com o registro mais
    antigo (a data de coleta é a da primeira vez que foi visto)."""
    if atual is None or atual.empty:
        return padronizar_noticias(novas.drop_duplicates("link"))
    junto = pd.concat([atual, novas], ignore_index=True).drop_duplicates("link", keep="first")
    return padronizar_noticias(junto)


def motivo_para_nao_gravar_noticias(atual: pd.DataFrame | None, nova: pd.DataFrame) -> str | None:
    """Nunca grava arquivo pior que o atual: nenhuma notícia que já estava pode sumir."""
    if nova.empty:
        return "nenhuma notícia para gravar"
    if nova["link"].duplicated().any():
        return "o mesmo link aparece mais de uma vez"
    if atual is not None:
        sumiram = set(atual["link"]) - set(nova["link"])
        if sumiram:
            return f"{len(sumiram)} notícia(s) do arquivo atual sumiriam (ex.: {sorted(sumiram)[0]})"
    return None


def buscar_noticias_de_todos(sites: pd.DataFrame, data_coleta: datetime) -> tuple[list[pd.DataFrame], list[str]]:
    tabelas, erros = [], []
    for posicao, (_, site) in enumerate(sites.iterrows()):
        if posicao:
            _esperar_crawl_delay(None)
        try:
            _esperar_crawl_delay(conferir_robots(site["url_feed"]))
            conteudo, segundos = baixar_feed(site["url_feed"])
            formato, noticias = ler_feed(conteudo)
        except ERROS_DE_FEED as motivo:
            erros.append(f"{site['nome_site']}: {motivo}")
            continue
        except Exception as erro:  # noqa: BLE001 - um site com erro inesperado não derruba os outros
            erros.append(f"{site['nome_site']}: erro inesperado {type(erro).__name__}: {erro}")
            continue
        print(f"{site['nome_site']}: {formato}, {len(noticias)} notícias ({segundos:.1f} s)")
        tabelas.append(noticias_em_tabela(site, noticias, data_coleta))
    return tabelas, erros


def adicionar_site(nome: str, url_feed: str, idioma: str, url_termos: str) -> int:
    sites = ler_sites_noticias()
    if sites is not None and url_feed in set(sites["url_feed"]):
        print(f"ERRO, nada gravado: {url_feed} já está cadastrado", file=sys.stderr)
        return 1
    try:
        _esperar_crawl_delay(conferir_robots(url_feed))
        formato, noticias = ler_feed(baixar_feed(url_feed)[0])
    except ERROS_DE_FEED as motivo:
        print(f"ERRO, nada gravado: {motivo}", file=sys.stderr)
        return 1
    hoje_utc = pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    novo = pd.DataFrame([{"nome_site": nome, "url_feed": url_feed, "idioma": idioma, "url_termos": url_termos,
                          "data_cadastro": hoje_utc}], columns=COLUNAS_SITES_NOTICIAS)
    gravar_sites_noticias(novo if sites is None else pd.concat([sites, novo], ignore_index=True))
    print(f"Cadastrado: {nome} ({formato}, {len(noticias)} notícias agora). Rode o script com --gravar para coletar.")
    return 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # títulos em chinês quebram o console cp1252 num pipe
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--gravar", action="store_true")
    parser.add_argument("--adicionar", nargs=4, metavar=("NOME", "URL_FEED", "IDIOMA", "URL_TERMOS"))
    argumentos = parser.parse_args()
    if argumentos.adicionar:
        return adicionar_site(*argumentos.adicionar)

    sites = ler_sites_noticias()
    if sites is None or sites.empty:
        print("ERRO, nada gravado: nenhum site cadastrado (use --adicionar)", file=sys.stderr)
        return 1
    # Coleta em UTC, como a publicação: o robô (UTC) e o Windows do Rocco (Brasília) gravam no mesmo fuso.
    data_coleta = pd.Timestamp.now(tz="UTC").tz_localize(None).floor("min").to_pydatetime()
    tabelas, erros = buscar_noticias_de_todos(sites, data_coleta)
    for erro in erros:
        print(f"ERRO em {erro}", file=sys.stderr)
    if not tabelas:
        print("ERRO, nada gravado: nenhum site respondeu", file=sys.stderr)
        return 1
    atual = ler_noticias()
    nova = juntar_noticias(atual, pd.concat(tabelas, ignore_index=True))
    antes = 0 if atual is None else len(atual)
    print(f"{len(nova)} notícias no total ({len(nova) - antes} novas)")
    if argumentos.gravar:
        motivo = motivo_para_nao_gravar_noticias(atual, nova)
        if motivo:
            print(f"ERRO, nada gravado: {motivo}", file=sys.stderr)
            return 1
        gravar_noticias(nova)
        print("Gravado.")
    return 1 if erros else 0


if __name__ == "__main__":
    raise SystemExit(main())
