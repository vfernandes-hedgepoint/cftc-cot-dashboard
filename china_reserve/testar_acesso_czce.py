"""Teste mínimo de acesso à Bolsa de Mercadorias de Zhengzhou (CZCE, www.czce.com.cn): ajuste diário do algodão.

Por que esta fonte: é o preço de mercado chinês do algodão (contrato CF, 3128B) público e diário, para comparar
com o preço do leilão da reserva (aba "China reserve").

1. Confere o robots.txt (em 15/12/2026 dava 404, o que libera tudo pela RFC 9309, seção 2.3.1.3).
2. Lê o arquivo diário de futuros (FutureDataDaily.txt) do último pregão: começa no dia de hoje em Pequim e volta
   um dia por vez (fim de semana e feriado dão 404 "当日无数据").
3. Lê o arquivo de 20/07/2026 (primeiro pregão do leilão da reserva de 2026), para saber se o histórico cobre o
   programa.

O caminho do arquivo não veio de uma página da CZCE: a página de índice (/cn/jysj/mrhq/...) responde 412 com um
desafio JavaScript para robôs, que não contornamos. O caminho foi conferido com respostas reais (200) em
15/12/2026. Se a CZCE passar a pôr o mesmo desafio no arquivo, o teste diz "NÃO respondeu" e a fonte cai.

Só lê; não grava nada. Rode da raiz do projeto com:
    python -m china_reserve.testar_acesso_czce

Código de saída: 0 = respondeu e a tabela do algodão foi lida; 1 = não respondeu (rede, desafio JavaScript,
robots.txt proibindo ou nenhum pregão nos últimos dias); 2 = respondeu, mas o formato não bateu.
"""

import re
import sys
import time
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit

import requests

from china_cotton_common.robots_txt_sites import caminho_permitido_no_robots, crawl_delay_no_robots

HOST_CZCE = "www.czce.com.cn"
URL_ROBOTS_CZCE = f"https://{HOST_CZCE}/robots.txt"
URL_FUTUROS_DIARIO_CZCE = "https://www.czce.com.cn/cn/DFSStaticFiles/Future/{dia:%Y}/{dia:%Y%m%d}/FutureDataDaily.txt"
CABECALHOS_CZCE = {"User-Agent": "algodao-vitrine/0.1 (somente leitura)"}
# Primeiro pregão do leilão da reserva de 2026 (anúncio CNCE 317424): o histórico precisa chegar até aqui.
DIA_REFERENCIA_CZCE = date(2026, 7, 20)
# O feriado mais longo da China (Ano Novo) fecha a bolsa ~9 dias seguidos; 12 cobre com folga sem pedir demais.
DIAS_PARA_TRAS_CZCE = 12
PAUSA_ENTRE_PEDIDOS_CZCE_S = 2.0
FUSO_PEQUIM = timezone(timedelta(hours=8))
# Contrato de algodão nº 1: "CF" + ano (1 dígito) + mês (2 dígitos), ex. CF701 = jan/2027.
PADRAO_CONTRATO_ALGODAO_CZCE = re.compile(r"^CF\d{3}$")
PADRAO_TITULO_CZCE = re.compile(r"郑州商品交易所期货每日行情表\((\d{4}-\d{2}-\d{2})\)")
COLUNAS_OBRIGATORIAS_CZCE = ("合约代码", "昨结算", "今收盘", "今结算", "成交量(手)", "持仓量")


class CzceNaoRespondeu(Exception):
    pass


class CzceFormatoInesperado(Exception):
    pass


def _pedir_czce(url: str) -> tuple[requests.Response, float]:
    if urlsplit(url).hostname != HOST_CZCE:
        raise CzceNaoRespondeu(f"pedido fora do host {HOST_CZCE}: {url}")
    inicio = time.perf_counter()
    try:
        # Sem seguir redirecionamento: o pedido nunca sai do host da CZCE.
        resposta = requests.get(url, headers=CABECALHOS_CZCE, timeout=30, allow_redirects=False)
    except requests.RequestException as erro:
        raise CzceNaoRespondeu(f"{type(erro).__name__}: {erro}") from erro
    segundos = time.perf_counter() - inicio
    if resposta.status_code == 412 or ("<meta id=" in resposta.text[:2000] and ".js" in resposta.text[:3000]):
        # 412 com <meta id=...> e um .js é o desafio anti-robô; resolvê-lo seria contornar bloqueio.
        raise CzceNaoRespondeu(f"HTTP {resposta.status_code} com desafio JavaScript para robôs em {url}")
    if 300 <= resposta.status_code < 400:
        raise CzceNaoRespondeu(f"redirecionamento inesperado ({resposta.status_code}) para "
                               f"{resposta.headers.get('location')}")
    return resposta, segundos


def conferir_robots_czce() -> tuple[float | None, float]:
    """(Crawl-delay, segundos). 404/410 libera tudo; outro erro, ou caminho proibido, para o teste."""
    resposta, segundos = _pedir_czce(URL_ROBOTS_CZCE)
    if resposta.status_code in (404, 410):
        return None, segundos
    if resposta.status_code != 200:
        raise CzceNaoRespondeu(f"robots.txt respondeu HTTP {resposta.status_code}")
    caminho = urlsplit(URL_FUTUROS_DIARIO_CZCE.format(dia=DIA_REFERENCIA_CZCE)).path
    if not caminho_permitido_no_robots(resposta.text, caminho):
        raise CzceNaoRespondeu(f"o robots.txt passou a proibir {caminho}")
    return crawl_delay_no_robots(resposta.text), segundos


def baixar_futuros_diario_czce(dia: date) -> tuple[str | None, float]:
    """(texto, segundos); texto None quando a CZCE diz que não houve pregão no dia (404)."""
    resposta, segundos = _pedir_czce(URL_FUTUROS_DIARIO_CZCE.format(dia=dia))
    if resposta.status_code == 404:
        return None, segundos
    if resposta.status_code != 200:
        raise CzceNaoRespondeu(f"HTTP {resposta.status_code} no arquivo de {dia:%d/%m/%Y}")
    if not resposta.headers.get("content-type", "").startswith("text/plain"):
        raise CzceFormatoInesperado(f"arquivo de {dia:%d/%m/%Y} veio como {resposta.headers.get('content-type')}")
    return resposta.content.decode("utf-8-sig"), segundos


def _numero_czce(texto: str) -> float | None:
    texto = texto.strip().replace(",", "")
    return float(texto) if texto else None


def ler_algodao_futuros_czce(texto: str, dia: date) -> list[dict]:
    """Linhas dos contratos CF do arquivo diário, com as colunas pelo nome do cabeçalho."""
    titulo = PADRAO_TITULO_CZCE.search(texto)
    if not titulo:
        raise CzceFormatoInesperado("arquivo sem o título '郑州商品交易所期货每日行情表(aaaa-mm-dd)'")
    if titulo.group(1) != f"{dia:%Y-%m-%d}":
        raise CzceFormatoInesperado(f"pedi {dia:%Y-%m-%d} e o título diz {titulo.group(1)}")
    linhas = [linha for linha in texto.splitlines() if "|" in linha]
    cabecalho = next((linha for linha in linhas if linha.strip().startswith("合约代码")), None)
    if cabecalho is None:
        raise CzceFormatoInesperado("arquivo sem a linha de cabeçalho '合约代码|...'")
    colunas = [coluna.strip() for coluna in cabecalho.split("|")]
    faltando = [coluna for coluna in COLUNAS_OBRIGATORIAS_CZCE if coluna not in colunas]
    if faltando:
        raise CzceFormatoInesperado(f"cabeçalho sem as colunas {faltando}: {colunas}")
    contratos = []
    for linha in linhas:
        campos = [campo.strip() for campo in linha.split("|")]
        if not PADRAO_CONTRATO_ALGODAO_CZCE.match(campos[0]):
            continue
        registro = dict(zip(colunas, campos))
        try:
            contratos.append({"contrato": registro["合约代码"], "ajuste_yuan_t": _numero_czce(registro["今结算"]),
                              "fechamento_yuan_t": _numero_czce(registro["今收盘"]),
                              "volume_lotes": _numero_czce(registro["成交量(手)"]),
                              "posicao_aberta_lotes": _numero_czce(registro["持仓量"])})
        except (KeyError, ValueError) as erro:
            raise CzceFormatoInesperado(f"linha do {campos[0]} não lida: {linha!r} ({erro})") from erro
    if not contratos or any(c["ajuste_yuan_t"] is None for c in contratos):
        raise CzceFormatoInesperado(f"nenhum contrato CF com ajuste em {dia:%d/%m/%Y}")
    return contratos


def _resumo_contratos(contratos: list[dict]) -> str:
    # O contrato com mais posições em aberto é o que o mercado chama de "principal" (主力).
    principal = max(contratos, key=lambda c: c["posicao_aberta_lotes"] or 0)
    return (f"{len(contratos)} contratos CF; principal {principal['contrato']} "
            f"(posição {principal['posicao_aberta_lotes']:,.0f} lotes): ajuste {principal['ajuste_yuan_t']:,.0f} "
            f"yuan/t, fechamento {principal['fechamento_yuan_t']:,.0f} yuan/t")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # console do Windows em cp1252 não imprime chinês
    tempos = []
    try:
        crawl_delay, segundos = conferir_robots_czce()
        tempos.append(segundos)
        pausa = max(PAUSA_ENTRE_PEDIDOS_CZCE_S, crawl_delay or 0.0)
        hoje_pequim = datetime.now(FUSO_PEQUIM).date()
        ultimo_dia, ultimo_texto = None, None
        for dias_atras in range(DIAS_PARA_TRAS_CZCE + 1):
            time.sleep(pausa)
            dia = hoje_pequim - timedelta(days=dias_atras)
            texto, segundos = baixar_futuros_diario_czce(dia)
            tempos.append(segundos)
            if texto is not None:
                ultimo_dia, ultimo_texto = dia, texto
                break
        if ultimo_texto is None:
            raise CzceNaoRespondeu(f"nenhum pregão nos últimos {DIAS_PARA_TRAS_CZCE} dias (só 404)")
        contratos_ultimo = ler_algodao_futuros_czce(ultimo_texto, ultimo_dia)
        time.sleep(pausa)
        texto_referencia, segundos = baixar_futuros_diario_czce(DIA_REFERENCIA_CZCE)
        tempos.append(segundos)
        if texto_referencia is None:
            raise CzceFormatoInesperado(f"o arquivo de referência {DIA_REFERENCIA_CZCE:%d/%m/%Y} sumiu (404)")
        contratos_referencia = ler_algodao_futuros_czce(texto_referencia, DIA_REFERENCIA_CZCE)
    except CzceNaoRespondeu as motivo:
        print(f"CZCE NÃO respondeu: {motivo}")
        return 1
    except CzceFormatoInesperado as motivo:
        print(f"CZCE respondeu, mas o formato não bateu: {motivo}")
        return 2

    print(f"CZCE respondeu ({len(tempos)} pedidos, robots.txt incluído: {'; '.join(f'{s:.1f} s' for s in tempos)})")
    print(f"Último pregão {ultimo_dia:%d/%m/%Y}: {_resumo_contratos(contratos_ultimo)}")
    print(f"  {URL_FUTUROS_DIARIO_CZCE.format(dia=ultimo_dia)}")
    print(f"Referência {DIA_REFERENCIA_CZCE:%d/%m/%Y} (1º pregão da reserva 2026): "
          f"{_resumo_contratos(contratos_referencia)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
