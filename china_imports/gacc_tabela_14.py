"""Peças da GACC usadas pelo teste de acesso e pela atualização do módulo China.

Fonte: boletim mensal em inglês da Alfândega da China (GACC), tabela (14) "Major Import Commodities in
Quantity and Value", linha "Cotton". Sem chave.
"""

import re
import time
from datetime import date
from urllib.parse import urljoin, urlparse

import requests

# Só http: o https do english.customs.gov.cn tem certificado autoassinado na cadeia. Ler por http foi
# autorizado (dado público, nenhuma chave enviada); o SSL nunca é desligado.
HOST_GACC = "english.customs.gov.cn"
URL_INDICE_ANO_CORRENTE = f"http://{HOST_GACC}/statics/report/monthly.html"
URL_INDICE_ANO = f"http://{HOST_GACC}/statics/report/monthly{{ano}}.html"
TITULO_TABELA_14 = "Major Import Commodities in Quantity and Value"
UNIDADE_COTTON = "10000T"
# A GACC publica a quantidade em INTEIROS de 10 mil t ("8" = entre 75 e 85 mil t); o valor vem exato.
TONELADAS_POR_UNIDADE_GACC = 10_000
TIMEOUT_GACC_S = 30
# Identificação honesta: o script não finge ser navegador.
CABECALHOS_GACC = {"User-Agent": "algodao-vitrine/0.1 (somente leitura)"}
MESES_GACC = {nome: i for i, nome in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], start=1)}
# Linha Cotton = mês (quantidade, valor), acumulado no ano civil (quantidade, valor) e variação % contra
# o mesmo mês do ano anterior (quantidade, valor). O % a GACC calcula com a tonelada exata.
COLUNAS_COTTON_GACC = ["volume_toneladas", "valor_mil_usd", "acumulado_ano_toneladas",
                       "acumulado_ano_valor_mil_usd", "variacao_aa_quantidade_pct", "variacao_aa_valor_pct"]


class GaccNaoRespondeu(Exception):
    pass


class GaccFormatoInesperado(Exception):
    pass


def _url_e_da_gacc(url: str) -> bool:
    partes = urlparse(url)
    return partes.scheme == "http" and partes.hostname == HOST_GACC


def baixar_pagina_gacc(url: str) -> tuple[str, float]:
    """Devolve (html, segundos). Só aceita http no host da GACC, antes e depois de redirecionar."""
    if not _url_e_da_gacc(url):
        raise GaccNaoRespondeu(f"link fora da GACC recusado ({url})")
    inicio = time.perf_counter()
    try:
        resposta = requests.get(url, headers=CABECALHOS_GACC, timeout=TIMEOUT_GACC_S)
    except requests.Timeout:
        raise GaccNaoRespondeu(f"sem resposta em {TIMEOUT_GACC_S} s ({url})") from None
    except requests.ConnectionError as erro:
        raise GaccNaoRespondeu(
            f"falha de conexão/DNS ({url}): {erro}. A rede corporativa bloqueia *.customs.gov.cn; "
            "tente de outra rede.") from None
    except requests.RequestException as erro:
        raise GaccNaoRespondeu(f"erro de requisição ({url}): {erro}") from None
    segundos = time.perf_counter() - inicio
    # Trava de host: um redirecionamento para fora da GACC pode ser página de bloqueio do proxy.
    if not _url_e_da_gacc(resposta.url):
        raise GaccNaoRespondeu(f"redirecionada para fora da GACC ({resposta.url})")
    if resposta.status_code != 200:
        raise GaccNaoRespondeu(f"HTTP {resposta.status_code} em {url}")
    return resposta.content.decode("utf-8", "replace"), segundos


def texto_da_celula(html: str) -> str:
    return re.sub(r"(&nbsp;|\s)+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def achar_links_tabela_14_por_mes(indice: str, url_indice: str) -> dict[int, str]:
    """Mês -> link da tabela (14) num índice anual. {} se a linha existe mas ainda não tem mês
    publicado (começo do ano); erro se a linha da tabela (14) sumiu do índice."""
    linhas = re.findall(r"<tr[^>]*>\s*<td[^>]*>(.*?)</td>\s*<td[^>]*>(.*?)</td>", indice, re.S)
    for titulo, celula_meses in linhas:
        if TITULO_TABELA_14 in texto_da_celula(titulo):
            # Mês ainda não publicado aparece como <span>Oct.</span>, sem link.
            return {MESES_GACC[mes]: urljoin(url_indice, href) for href, mes in
                    re.findall(r"href=[\"']?([^\"'\s>]+)[\"']?[^>]*>\s*(\w{3})\.", celula_meses)
                    if mes in MESES_GACC}
    raise GaccFormatoInesperado(f"tabela (14) não encontrada no índice {url_indice} (formato mudou?)")


def _numero_gacc(texto: str) -> float | None:
    try:
        return float(texto.replace(",", "").strip())
    except ValueError:
        return None  # "-" ou vazio: sem dado, nunca vira zero


def _formato_do_cabecalho(linhas_texto: list[str]) -> str:
    """"mes_e_acumulado" ("Unit 9 1to9"), "so_acumulado" ("Unit 1 to 2", fev/2020: jan+fev juntos) ou
    "so_janeiro" ("Unit 1 Percentage": em janeiro não há coluna de acumulado, que é o próprio mês)."""
    cabecalho = next((t for t in linhas_texto if t.startswith("Commodity")), "")
    if re.search(r"Unit\s+\d{1,2}\s+1\s*to\s*\d{1,2}\b", cabecalho):
        return "mes_e_acumulado"
    if re.search(r"Unit\s+1\s*to\s*\d{1,2}\b", cabecalho):
        return "so_acumulado"
    if re.search(r"Unit\s+1\s+Percentage", cabecalho):
        return "so_janeiro"
    raise GaccFormatoInesperado(f"cabeçalho da tabela (14) fora do formato esperado ({cabecalho[:60]})")


def _data_publicacao_gacc(pagina: str) -> date | None:
    """Data da página, logo abaixo do título; sem ela, fica vazia. Dois formatos no site:
    "2026/10/27" (páginas desde meados de 2020) e "08/15/2018" (mês/dia/ano, as mais antigas).
    Nas de 2018-2019 é a data em que a página em inglês saiu, posterior à divulgação do dado."""
    achado = re.search(r'class="atcl-date"[^>]*>\s*([\d/]+)\s*<', pagina)
    if not achado:
        return None
    if re.fullmatch(r"\d{4}/\d{1,2}/\d{1,2}", achado.group(1)):
        ano, mes, dia = achado.group(1).split("/")
    elif re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", achado.group(1)):
        mes, dia, ano = achado.group(1).split("/")
    else:
        raise GaccFormatoInesperado(f"data da página fora do formato esperado ({achado.group(1)})")
    return date(int(ano), int(mes), int(dia))


def extrair_linha_cotton(pagina: str) -> dict:
    """Ano, mês, data de publicação, células cruas e as COLUNAS_COTTON_GACC (quantidade já em t)."""
    # O título varia: "…Value,9.2026", "…Value, 4. 2019", "…Value,1-2. 2020" (jan+fev juntos: fica o 2).
    titulo = re.search(re.escape(TITULO_TABELA_14) + r"\s*,\s*(?:1-)?(\d{1,2})\.\s*(\d{4})",
                       texto_da_celula(pagina))
    if not titulo:
        raise GaccFormatoInesperado("título da tabela (14) sem mês/ano (formato mudou?)")
    mes_numero, ano = int(titulo.group(1)), int(titulo.group(2))
    linhas = re.findall(r"<tr.*?</tr>", pagina, re.S)
    formato = _formato_do_cabecalho([texto_da_celula(linha) for linha in linhas])
    for linha in linhas:
        celulas = [texto_da_celula(c) for c in re.findall(r"<td.*?</td>", linha, re.S)]
        while celulas and not celulas[0]:  # fev/2022: a linha começa com uma célula vazia
            celulas.pop(0)
        if not celulas or celulas[0] != "Cotton":
            continue
        numeros = [_numero_gacc(c) for c in celulas[2:]]
        if celulas[1] != UNIDADE_COTTON or len(numeros) != (6 if formato == "mes_e_acumulado" else 4):
            raise GaccFormatoInesperado(f"linha Cotton fora do formato esperado ({celulas[:4]})")
        if formato == "so_acumulado":  # o % é do acumulado, não do mês: não entra como % do mês
            numeros = [None, None, numeros[0], numeros[1], None, None]
        elif formato == "so_janeiro":
            numeros = [numeros[0], numeros[1], numeros[0], numeros[1], numeros[2], numeros[3]]
        valores = dict(zip(COLUNAS_COTTON_GACC, numeros))
        for coluna in ("volume_toneladas", "acumulado_ano_toneladas"):
            if valores[coluna] is not None:
                valores[coluna] = round(valores[coluna] * TONELADAS_POR_UNIDADE_GACC)
        return {"ano": ano, "mes_numero": mes_numero, "data_publicacao": _data_publicacao_gacc(pagina),
                "celulas": celulas, **valores}
    # nunca vira "mês sem dado" em silêncio: tabela publicada sem a linha é formato novo
    raise GaccFormatoInesperado(f"tabela (14) de {mes_numero}/{ano} sem a linha Cotton")
