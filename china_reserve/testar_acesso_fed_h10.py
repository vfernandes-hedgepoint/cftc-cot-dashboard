"""Teste mínimo de acesso ao câmbio diário CNY por USD do Federal Reserve (release H.10, "Foreign Exchange Rates").

Para que serve: converter o preço da reserva chinesa (yuan/t, CNCE) em centavos de dólar por libra-peso.

Pede o pacote "H.10 Statistical Release - Daily rates" do Data Download Program do Fed, exatamente como a
página https://www.federalreserve.gov/datadownload/Choose.aspx?rel=H10 o oferece (botão "Format package":
CSV, últimas 10 observações). O código da série do pacote (60f32914...) e os parâmetros vêm dessa página;
nada foi inventado. Da tabela, lê só a coluna "Chinese Yuan" (identificador H10/H10/RXI_N.B.CH, a mesma série
da página https://www.federalreserve.gov/releases/h10/hist/dat00_ch.htm, "Rates in Chinese yuan per U.S. dollar").

Antes, confere o robots.txt do host (em 15/12/2026: HTTP 404, ou seja, sem regras, tudo permitido).
Dia sem cotação (feriado nos EUA) vem como "ND": o teste conta, não preenche.

Só lê; não grava nada. Rode da raiz do projeto com:
    python -m china_reserve.testar_acesso_fed_h10

Código de saída: 0 = respondeu e o CSV tem a coluna do yuan no formato esperado; 1 = não respondeu (ou o
robots.txt passou a proibir); 2 = respondeu, mas o formato não bateu.
"""

import csv
import io
import sys
import time
from datetime import date
from urllib.parse import urlparse

import requests

from china_cotton_common.robots_txt_sites import caminho_permitido_no_robots

HOST_FED = "www.federalreserve.gov"
# Endereço do pacote "Daily rates" copiado do formulário da página Choose.aspx?rel=H10 (15/12/2026).
URL_PACOTE_DIARIO_H10 = (f"https://{HOST_FED}/datadownload/Output.aspx?rel=H10&series=60f32914ab61dfab590e0e470153e3ae"
                         "&lastobs=10&from=&to=&filetype=csv&label=include&layout=seriescolumn&type=package")
IDENTIFICADOR_CNY_H10 = "H10/H10/RXI_N.B.CH"
TIMEOUT_FED_S = (15, 45)
# Identificação honesta: o script não finge ser navegador.
CABECALHOS_FED = {"User-Agent": "algodao-vitrine/0.1 (somente leitura)"}


class FedNaoRespondeu(Exception):
    pass


class FedFormatoInesperado(Exception):
    pass


def baixar_texto_fed(url: str) -> tuple[requests.Response, float]:
    """Devolve (resposta, segundos). Só aceita https no host do Fed, antes e depois de redirecionar."""
    inicio = time.perf_counter()
    try:
        resposta = requests.get(url, headers=CABECALHOS_FED, timeout=TIMEOUT_FED_S)
    except requests.Timeout:
        raise FedNaoRespondeu(f"sem resposta em {TIMEOUT_FED_S} s ({url})") from None
    except requests.RequestException as erro:
        raise FedNaoRespondeu(f"falha de conexão ({url}): {erro}") from None
    segundos = time.perf_counter() - inicio
    # Redirecionar para fora do host pode ser página de bloqueio (o site fica atrás do Cloudflare).
    partes = urlparse(resposta.url)
    if partes.scheme != "https" or partes.hostname != HOST_FED:
        raise FedNaoRespondeu(f"redirecionado para fora do {HOST_FED} ({resposta.url})")
    return resposta, segundos


def conferir_robots_fed() -> None:
    """Erro se o robots.txt proibir o caminho do pacote. 404 (sem robots.txt): permitido (RFC 9309)."""
    resposta, _ = baixar_texto_fed(f"https://{HOST_FED}/robots.txt")
    if resposta.status_code == 404:
        return
    if resposta.status_code != 200:
        raise FedNaoRespondeu(f"HTTP {resposta.status_code} no robots.txt")
    partes = urlparse(URL_PACOTE_DIARIO_H10)
    if not caminho_permitido_no_robots(resposta.text, f"{partes.path}?{partes.query}"):
        raise FedNaoRespondeu(f"o robots.txt de {HOST_FED} proíbe {partes.path}")


def ler_cny_do_pacote_h10(texto_csv: str) -> list[tuple[date, float | None]]:
    """Lê a coluna do yuan do CSV do pacote H.10: [(data, yuan por dólar ou None se "ND")]."""
    linhas = list(csv.reader(io.StringIO(texto_csv)))
    # strip(): com lastobs=121 (15/12/2026) o rótulo veio "Unique Identifier: ", com espaço no fim; com 10, sem.
    rotulos = {linha[0].strip(): linha for linha in linhas if linha}
    for rotulo in ("Series Description", "Unit:", "Multiplier:", "Unique Identifier:", "Time Period"):
        if rotulo not in rotulos:
            raise FedFormatoInesperado(f"linha de cabeçalho '{rotulo}' ausente")
    if IDENTIFICADOR_CNY_H10 not in rotulos["Unique Identifier:"]:
        raise FedFormatoInesperado(f"coluna {IDENTIFICADOR_CNY_H10} ausente")
    coluna = rotulos["Unique Identifier:"].index(IDENTIFICADOR_CNY_H10)
    if rotulos["Series Description"][coluna] != "Chinese Yuan" or rotulos["Multiplier:"][coluna] != "1":
        raise FedFormatoInesperado(f"coluna do yuan com descrição/multiplicador inesperados: "
                                   f"{rotulos['Series Description'][coluna]!r}, {rotulos['Multiplier:'][coluna]!r}")
    inicio_dados = linhas.index(rotulos["Time Period"]) + 1
    serie = []
    for linha in linhas[inicio_dados:]:
        if not linha:
            continue
        try:
            dia = date.fromisoformat(linha[0])
            valor = None if linha[coluna] == "ND" else float(linha[coluna])
        except (ValueError, IndexError):
            raise FedFormatoInesperado(f"linha de dado ilegível: {linha[:1] + linha[coluna:coluna + 1]}") from None
        serie.append((dia, valor))
    if not serie:
        raise FedFormatoInesperado("nenhuma linha de dado")
    return serie


def main() -> int:
    try:
        conferir_robots_fed()
        resposta, segundos = baixar_texto_fed(URL_PACOTE_DIARIO_H10)
        if resposta.status_code != 200:
            raise FedNaoRespondeu(f"HTTP {resposta.status_code} no pacote H.10")
        if "csv" not in resposta.headers.get("content-type", ""):
            # Página HTML no lugar do CSV: desafio do Cloudflare ou mudança no Data Download Program.
            raise FedFormatoInesperado(f"esperava CSV, veio {resposta.headers.get('content-type')}")
        serie = ler_cny_do_pacote_h10(resposta.text)
        com_valor = [(dia, valor) for dia, valor in serie if valor is not None]
        if not com_valor:
            raise FedFormatoInesperado("todas as linhas vieram 'ND'")
    except FedNaoRespondeu as motivo:
        print(f"Fed H.10 NÃO respondeu: {motivo}")
        return 1
    except FedFormatoInesperado as motivo:
        print(f"Fed H.10 respondeu, mas o formato não bateu: {motivo}")
        return 2

    ultimo_dia, ultimo_valor = com_valor[-1]
    sem_cotacao = [dia.isoformat() for dia, valor in serie if valor is None]
    print(f"Fed H.10 respondeu (robots.txt e 1 CSV; CSV em {segundos:.1f} s)")
    print(f"Série {IDENTIFICADOR_CNY_H10} (yuan por dólar): {len(serie)} dias, "
          f"de {serie[0][0]:%d/%m/%Y} a {serie[-1][0]:%d/%m/%Y}")
    print(f"Último valor: {ultimo_dia:%d/%m/%Y} = {ultimo_valor:.4f} CNY/USD")
    print(f"Dias 'ND' (sem cotação): {', '.join(sem_cotacao) if sem_cotacao else 'nenhum'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
