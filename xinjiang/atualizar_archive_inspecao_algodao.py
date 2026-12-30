"""Atualiza data/processed/china_production/inspecao_algodao_china_internet_archive.csv: as manchetes de 公检 (volume NACIONAL
inspecionado, acumulado no ano algodoeiro) achadas nas cópias da home do cottonchina guardadas pelo Internet Archive.
É o histórico das safras anteriores: pontos soltos, só onde o Archive guardou a home com a manchete.

Roda sem interação e sem chave. Pede o índice (CDX) das cópias da home e baixa a cópia crua ("id_") de cada uma fora
de agosto (entressafra), uma a cada PAUSA_ENTRE_COPIAS_S, ~17 min para ~100 cópias. `--pasta-copias` guarda as cópias
e reaproveita as já baixadas (não pede de novo ao Archive).

Da raiz do projeto:
    python -m xinjiang.atualizar_archive_inspecao_algodao --pasta-copias <pasta>            # só mostra
    python -m xinjiang.atualizar_archive_inspecao_algodao --pasta-copias <pasta> --gravar   # grava

Regras de acesso (15/12/2026): o robots.txt do cottonchina permite a home ("/"), a única página lida aqui; o
web.archive.org não tem robots.txt (404 = tudo permitido, RFC 9309), e o script confere isso a cada rodada.
Sai com código 1, sem gravar: Archive fora do ar ou recusando (para no primeiro erro, não insiste), robots.txt do
Archive proibindo, a mesma data de corte com dois números, ou menos pontos que o arquivo atual.
"""

import argparse
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

from xinjiang.cottonchina_inspecao_algodao import ler_manchetes_inspecao
from china_cotton_common.robots_txt_sites import caminho_permitido_no_robots
from xinjiang.arquivo_inspecao_algodao import ROTULO_INSPECAO_ALGODAO
from xinjiang.arquivo_inspecao_algodao_archive import (CAMINHO_INSPECAO_ALGODAO_ARCHIVE,
                                                               gravar_inspecao_algodao_archive,
                                                               ler_inspecao_algodao_archive,
                                                               padronizar_inspecao_algodao_archive)

URL_ROBOTS_ARCHIVE = "https://web.archive.org/robots.txt"
URL_CDX_ARCHIVE = "https://web.archive.org/cdx/search/cdx"
# O índice junta "cottonchina.org.cn/" e "www.cottonchina.org.cn/" (com e sem :80): todas são a home.
URL_HOME_NO_INDICE = "cottonchina.org.cn/"
ANO_INICIO_INDICE = "2019"
FONTE_ARCHIVE = ("China Cotton Information Network (cottonchina.org.cn), home page headline, "
                 "as saved by the Internet Archive (web.archive.org)")
CABECALHOS_ARCHIVE = {"User-Agent": "algodao-vitrine/0.1 (somente leitura)"}
TIMEOUT_ARCHIVE_S = 60
# 10 s entre pedidos: na pesquisa de 07/12/2026, pedidos seguidos fizeram o Archive recusar a conexão depois de ~11;
# em 15/12/2026, com 10 s, as 100 cópias vieram sem recusa.
PAUSA_ENTRE_COPIAS_S = 10.0
MES_ENTRESSAFRA = 8  # agosto: o 公检 do ano algodoeiro acabou e o novo ainda não começou


class ArchiveNaoRespondeu(Exception):
    pass


def _pedir(endereco: str, params: dict | None = None) -> requests.Response:
    try:
        resposta = requests.get(endereco, params=params, headers=CABECALHOS_ARCHIVE, timeout=TIMEOUT_ARCHIVE_S)
    except requests.RequestException as erro:
        raise ArchiveNaoRespondeu(f"{type(erro).__name__} em {endereco}: {erro}") from None
    return resposta


def conferir_robots_archive() -> None:
    resposta = _pedir(URL_ROBOTS_ARCHIVE)
    if resposta.status_code == 404:
        return  # sem robots.txt: tudo permitido
    if resposta.status_code != 200:
        raise ArchiveNaoRespondeu(f"robots.txt do Archive: HTTP {resposta.status_code}")
    for caminho in ("/cdx/search/cdx", "/web/"):
        if not caminho_permitido_no_robots(resposta.text, caminho):
            raise ArchiveNaoRespondeu(f"o robots.txt do Archive passou a proibir {caminho}")


def copias_da_home(linhas_cdx: list[list[str]]) -> list[tuple[str, str]]:
    """(carimbo, endereço original) das cópias com HTTP 200, fora de agosto, sem repetir carimbo."""
    vistas, saida = set(), []
    for carimbo, original, status in (linha[:3] for linha in linhas_cdx[1:]):
        if status != "200" or int(carimbo[4:6]) == MES_ENTRESSAFRA or carimbo in vistas:
            continue
        vistas.add(carimbo)
        saida.append((carimbo, original))
    return saida


def baixar_indice_cdx() -> list[list[str]]:
    resposta = _pedir(URL_CDX_ARCHIVE, {"url": URL_HOME_NO_INDICE, "matchType": "exact", "output": "json",
                                        "fl": "timestamp,original,statuscode", "from": ANO_INICIO_INDICE})
    if resposta.status_code != 200:
        raise ArchiveNaoRespondeu(f"índice CDX: HTTP {resposta.status_code}")
    return resposta.json()


def decodificar_copia(conteudo: bytes) -> str:
    # A cópia crua traz os bytes do site (gb2312); se vier em utf-8, o utf-8 estrito passa e o gb18030 nem é tentado.
    try:
        return conteudo.decode("utf-8")
    except UnicodeDecodeError:
        return conteudo.decode("gb18030", "replace")


def pontos_da_copia(html: str, carimbo: str, original: str, data_coleta: date) -> pd.DataFrame:
    """As manchetes de 公检 da cópia, no formato do arquivo (pode não haver nenhuma)."""
    linhas = [{
        "ano_algodao": m["ano_algodao"], "data_corte": m["data_corte"], "mil_toneladas_china": m["mil_toneladas_china"],
        "indicador": ROTULO_INSPECAO_ALGODAO, "url_copia": f"https://web.archive.org/web/{carimbo}/{original}",
        "copia_em_utc": f"{carimbo[:4]}-{carimbo[4:6]}-{carimbo[6:8]} {carimbo[8:10]}:{carimbo[10:12]}",
        "data_publicacao": m["data_publicacao"], "fonte": FONTE_ARCHIVE, "url_fonte": "https://web.archive.org/",
        "data_coleta": data_coleta,
    } for m in ler_manchetes_inspecao(html)]
    return pd.DataFrame(linhas)


def juntar_pontos(partes: list[pd.DataFrame]) -> pd.DataFrame:
    """Uma linha por data de corte, da cópia mais antiga que a mostrou. A mesma data de corte com dois números é
    erro (ValueError): não escolhemos um."""
    partes = [p for p in partes if not p.empty]
    if not partes:
        raise ValueError("nenhuma manchete de 公检 nas cópias")
    todos = pd.concat(partes, ignore_index=True)
    numeros = todos.groupby(["ano_algodao", "data_corte"])["mil_toneladas_china"].nunique()
    if (numeros > 1).any():
        raise ValueError(f"data de corte com dois números: {numeros[numeros > 1].index.tolist()}")
    todos = todos.sort_values("copia_em_utc").drop_duplicates(["ano_algodao", "data_corte"])
    return padronizar_inspecao_algodao_archive(todos)


def _copia(carimbo: str, original: str, pasta: Path | None) -> bytes:
    arquivo = pasta / f"{carimbo}.html" if pasta else None
    if arquivo and arquivo.exists():
        return arquivo.read_bytes()
    resposta = _pedir(f"https://web.archive.org/web/{carimbo}id_/{original}")
    if resposta.status_code != 200:
        raise ArchiveNaoRespondeu(f"cópia {carimbo}: HTTP {resposta.status_code}")
    if arquivo:
        arquivo.write_bytes(resposta.content)
    return resposta.content


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gravar", action="store_true", help=f"grava {CAMINHO_INSPECAO_ALGODAO_ARCHIVE}")
    parser.add_argument("--pasta-copias", type=Path, help="guarda as cópias e reaproveita as já baixadas")
    argumentos = parser.parse_args()
    if argumentos.pasta_copias:
        argumentos.pasta_copias.mkdir(parents=True, exist_ok=True)
    hoje = date.today()
    try:
        conferir_robots_archive()
        copias = copias_da_home(baixar_indice_cdx())
        print(f"{len(copias)} cópias da home fora de agosto", flush=True)
        partes = []
        for i, (carimbo, original) in enumerate(copias):
            ja_tinha = argumentos.pasta_copias and (argumentos.pasta_copias / f"{carimbo}.html").exists()
            if i and not ja_tinha:
                time.sleep(PAUSA_ENTRE_COPIAS_S)
            html = decodificar_copia(_copia(carimbo, original, argumentos.pasta_copias))
            partes.append(pontos_da_copia(html, carimbo, original, hoje))
        pontos = juntar_pontos(partes)
    except (ArchiveNaoRespondeu, ValueError) as erro:
        print(f"Nada gravado: {erro}", file=sys.stderr)
        return 1
    for ano, do_ano in pontos.groupby("ano_algodao"):
        cortes = ", ".join(f"{d:%Y-%m-%d} {v:,.1f}" for d, v in zip(do_ano["data_corte"], do_ano["mil_toneladas_china"]))
        print(f"  {ano}年度: {len(do_ano)} ponto(s), mil t: {cortes}")
    atual = ler_inspecao_algodao_archive()
    if atual is not None and len(pontos) < len(atual):
        print(f"Nada gravado: {len(pontos)} pontos, menos que os {len(atual)} do arquivo atual.", file=sys.stderr)
        return 1
    if argumentos.gravar:
        gravar_inspecao_algodao_archive(pontos)
        print(f"Gravado: {CAMINHO_INSPECAO_ALGODAO_ARCHIVE} ({len(pontos)} pontos)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
