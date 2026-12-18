"""Atualiza data/processed/china_production/producao_algodao_china_usda_psd.csv: a estimativa de produção de algodão da China do USDA
(FAS, PSD Online, arquivo público "psd_cotton_csv.zip"), de 2018 em diante, em mil fardos de 480 lb e em mil t.

Roda sem interação e sem chave (~2 s, um pedido de ~0,5 MB). Acesso testado em 15/12/2026: apps.fas.usda.gov sem
robots.txt (404 = tudo permitido); arquivo de 10/12/2026 (Last-Modified), com a revisão de dez/2026. Dado do
governo dos EUA, de domínio público.

Da raiz do projeto:
    python -m xinjiang.atualizar_usda_psd_algodao_china            # só baixa e mostra
    python -m xinjiang.atualizar_usda_psd_algodao_china --gravar   # grava, se não ficar pior que o atual

Sai com código 1, sem gravar: download falhou, formato mudou, a China sem "Production", ou menos anos que o atual.
"""

import argparse
import io
import sys
import zipfile
from datetime import date
from email.utils import parsedate_to_datetime

import pandas as pd
import requests

from xinjiang.arquivo_producao_usda_china import (CAMINHO_PRODUCAO_USDA_CHINA, gravar_producao_usda_china,
                                                          ler_producao_usda_china, padronizar_producao_usda_china)

URL_PSD_ALGODAO = "https://apps.fas.usda.gov/psdonline/downloads/psd_cotton_csv.zip"
FONTE_USDA_PSD = "USDA Foreign Agricultural Service, PSD Online (Production, Supply and Distribution)"
CABECALHOS_USDA = {"User-Agent": "algodao-vitrine/0.1 (somente leitura)"}
TIMEOUT_USDA_S = 60
PRIMEIRO_ANO_COMERCIAL = 2018
UNIDADE_ESPERADA = "1000 480 lb. Bales"
KG_POR_FARDO_480LB = 480 * 0.45359237  # 217,72 kg: a libra internacional exata


class UsdaFormatoInesperado(Exception):
    pass


def producao_china_do_psd(psd: pd.DataFrame) -> pd.DataFrame:
    """A linha "Production" da China por ano comercial, já em mil t. A unidade tem de ser a esperada: se o PSD trocar
    de unidade, a conversão estaria errada sem ninguém perceber."""
    china = psd[(psd["Country_Name"] == "China") & (psd["Attribute_Description"] == "Production")
                & (psd["Market_Year"] >= PRIMEIRO_ANO_COMERCIAL)]
    if china.empty:
        raise UsdaFormatoInesperado("sem a linha Production da China no PSD")
    unidades = set(china["Unit_Description"].str.strip())
    if unidades != {UNIDADE_ESPERADA}:
        raise UsdaFormatoInesperado(f"unidade inesperada: {sorted(unidades)}")
    if china["Market_Year"].duplicated().any():
        raise UsdaFormatoInesperado("ano comercial repetido na linha Production da China")
    return pd.DataFrame({
        "ano_comercial": china["Market_Year"].astype(int),
        "mil_fardos_480lb": china["Value"].astype(float),
        "mil_toneladas": (china["Value"].astype(float) * KG_POR_FARDO_480LB / 1000).round(1),
        "atualizacao_psd": [f"{a:04d}-{m:02d}" for a, m in zip(china["Calendar_Year"], china["Month"])],
    })


def baixar_psd_algodao() -> tuple[pd.DataFrame, date]:
    try:
        resposta = requests.get(URL_PSD_ALGODAO, headers=CABECALHOS_USDA, timeout=TIMEOUT_USDA_S)
    except requests.RequestException as erro:
        raise UsdaFormatoInesperado(f"{type(erro).__name__}: {erro}") from None
    if resposta.status_code != 200:
        raise UsdaFormatoInesperado(f"HTTP {resposta.status_code} em {URL_PSD_ALGODAO}")
    publicado = parsedate_to_datetime(resposta.headers["Last-Modified"]).date() if "Last-Modified" in resposta.headers \
        else None
    with zipfile.ZipFile(io.BytesIO(resposta.content)) as pacote:
        nomes = [n for n in pacote.namelist() if n.lower().endswith(".csv")]
        if len(nomes) != 1:
            raise UsdaFormatoInesperado(f"o zip devia ter 1 CSV, tem {nomes}")
        psd = pd.read_csv(pacote.open(nomes[0]))
    return psd, publicado


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gravar", action="store_true", help=f"grava {CAMINHO_PRODUCAO_USDA_CHINA}")
    argumentos = parser.parse_args()
    try:
        psd, publicado = baixar_psd_algodao()
        producao = producao_china_do_psd(psd)
    except (UsdaFormatoInesperado, KeyError, ValueError, zipfile.BadZipFile) as erro:
        print(f"Nada gravado: {erro}", file=sys.stderr)
        return 1
    producao = producao.assign(data_publicacao=publicado, fonte=FONTE_USDA_PSD, url_fonte=URL_PSD_ALGODAO,
                               data_coleta=date.today())
    producao = padronizar_producao_usda_china(producao)
    for linha in producao.itertuples():
        print(f"  {linha.ano_comercial}/{linha.ano_comercial + 1 - 2000:02d}: {linha.mil_fardos_480lb:,.0f} mil fardos "
              f"= {linha.mil_toneladas:,.1f} mil t (revisão {linha.atualizacao_psd})")
    atual = ler_producao_usda_china()
    if atual is not None and len(producao) < len(atual):
        print(f"Nada gravado: {len(producao)} anos, menos que os {len(atual)} do arquivo atual.", file=sys.stderr)
        return 1
    if argumentos.gravar:
        gravar_producao_usda_china(producao)
        print(f"Gravado: {CAMINHO_PRODUCAO_USDA_CHINA}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
