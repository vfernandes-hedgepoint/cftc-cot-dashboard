"""Atualiza data/processed/xinjiang/contorno_xinjiang_natural_earth.geojson: o contorno de Xinjiang do Natural Earth
(admin-1, escala 1:50m, domínio público), para o mapa do topo da página.
Roda sem interação. Não precisa de chave.

Da raiz do projeto:
    python -m xinjiang.atualizar_natural_earth_xinjiang            # só baixa e mostra
    python -m xinjiang.atualizar_natural_earth_xinjiang --gravar   # grava, se não ficar pior que o atual

Sai com código 1 (sem gravar nada) se o download falhar, Xinjiang não vier no arquivo ou algum dos 6 pontos
cair fora do contorno.
"""

import argparse
import sys
from datetime import date

import requests

from xinjiang.pontos_algodao_xinjiang import PONTOS_ALGODAO_XINJIANG
from xinjiang.arquivo_contorno_xinjiang import (CAMINHO_CONTORNO_XINJIANG, contar_vertices,
                                                        gravar_contorno_xinjiang, ler_contorno_xinjiang,
                                                        ponto_dentro_do_contorno)

# Versão fixa: o contorno só muda quando a gente decidir trocar de versão, não a cada execução.
VERSAO_NATURAL_EARTH = "v5.1.2"
# Data do release no GitHub (api.github.com/repos/nvkelso/natural-earth-vector/releases/tags/v5.1.2, conferida
# em 25/11/2026). Fixa como a versão: trocar as duas juntas.
DATA_PUBLICACAO_NATURAL_EARTH = "2022-05-13"
URL_ADMIN1_NATURAL_EARTH = ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
                            f"{VERSAO_NATURAL_EARTH}/geojson/ne_50m_admin_1_states_provinces.geojson")
FONTE_CONTORNO_XINJIANG = "Natural Earth, Admin 1 – States, Provinces, 1:50m (public domain)"
CODIGO_ISO_XINJIANG = "CN-XJ"
TIMEOUT_NATURAL_EARTH_S = 120  # ~2,3 MB


class NaturalEarthFormatoInesperado(Exception):
    pass


def baixar_admin1_natural_earth() -> dict:
    resposta = requests.get(URL_ADMIN1_NATURAL_EARTH, timeout=TIMEOUT_NATURAL_EARTH_S)
    resposta.raise_for_status()
    return resposta.json()


def extrair_contorno_xinjiang(admin1: dict, data_coleta: date) -> dict:
    """A Feature de Xinjiang, só com as propriedades que usamos (o original traz ~120 colunas)."""
    achados = [f for f in admin1.get("features", [])
               if f.get("properties", {}).get("iso_3166_2") == CODIGO_ISO_XINJIANG]
    if len(achados) != 1:
        raise NaturalEarthFormatoInesperado(f"esperava 1 feature {CODIGO_ISO_XINJIANG}, vieram {len(achados)}")
    original = achados[0]
    return {"type": "Feature", "geometry": original["geometry"], "properties": {
        "name": original["properties"].get("name"), "iso_3166_2": CODIGO_ISO_XINJIANG,
        "fonte": FONTE_CONTORNO_XINJIANG, "versao": VERSAO_NATURAL_EARTH,
        "data_publicacao": DATA_PUBLICACAO_NATURAL_EARTH, "url_fonte": URL_ADMIN1_NATURAL_EARTH,
        "data_coleta": f"{data_coleta:%Y-%m-%d}"}}


def motivo_para_nao_gravar(novo: dict, atual: dict | None) -> str | None:
    """Nunca grava contorno pior: ponto do índice fora dele ou menos vértices que o arquivo atual."""
    for _, _, cidade, latitude, longitude, _ in PONTOS_ALGODAO_XINJIANG:
        if not ponto_dentro_do_contorno(longitude, latitude, novo["geometry"]):
            return f"{cidade} ficou fora do contorno novo"
    if atual is not None and contar_vertices(novo["geometry"]) < contar_vertices(atual["geometry"]):
        return (f"o contorno novo tem {contar_vertices(novo['geometry'])} vértices e o atual "
                f"{contar_vertices(atual['geometry'])}")
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gravar", action="store_true", help=f"grava em {CAMINHO_CONTORNO_XINJIANG}")
    argumentos = parser.parse_args()

    print(f"Natural Earth {VERSAO_NATURAL_EARTH}, admin-1 1:50m...", flush=True)
    try:
        contorno = extrair_contorno_xinjiang(baixar_admin1_natural_earth(), date.today())
    except (requests.RequestException, ValueError, NaturalEarthFormatoInesperado) as erro:
        print(f"ERRO, nada gravado: {erro}", file=sys.stderr)
        return 1
    print(f"  {contorno['properties']['name']}: {contorno['geometry']['type']}, "
          f"{contar_vertices(contorno['geometry'])} vértices")

    try:
        atual = ler_contorno_xinjiang()
    except (ValueError, KeyError) as erro:
        # Arquivo atual fora do contrato: não decide sozinho se o novo é melhor; alguém olha.
        print(f"ERRO, nada gravado: arquivo atual ilegível ({erro}).", file=sys.stderr)
        return 1
    motivo = motivo_para_nao_gravar(contorno, atual)
    if motivo:
        print(f"ERRO, nada gravado: {motivo}.", file=sys.stderr)
        return 1
    print(f"  os {len(PONTOS_ALGODAO_XINJIANG)} pontos ficam dentro do contorno")
    if not argumentos.gravar:
        print("\nSem --gravar: nada foi gravado.")
        return 0
    gravar_contorno_xinjiang(contorno)
    print(f"\nGravado: {CAMINHO_CONTORNO_XINJIANG}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
