"""Atualiza data/processed/xinjiang/prefeituras_xinjiang_ocha.geojson: os limites das prefeituras de Xinjiang (nível 2 do
OCHA COD-AB China, CC BY-IGO, via HDX), para o mapa do topo da página.
Roda sem interação. Não precisa de chave.

Da raiz do projeto:
    python -m xinjiang.atualizar_ocha_prefeituras_xinjiang            # só baixa e mostra
    python -m xinjiang.atualizar_ocha_prefeituras_xinjiang --gravar   # grava, se não ficar pior que o atual

Sai com código 1 (sem gravar nada) se o download falhar, o formato mudar, Xinjiang vier sem prefeituras ou algum
dos 6 pontos não cair numa prefeitura diferente dos outros.

Por que OCHA e não geoBoundaries: no geoBoundaries o nível 2 da China é de condado (2.391 unidades), sem código
da prefeitura para agrupar (conferido em 25/11/2026). GADM fica de fora por licença (pedido do Rocco).
"""

import argparse
import io
import sys
import zipfile
from datetime import date

import requests
import shapefile  # pyshp: lê o shapefile do OCHA; só o script usa, a tela lê o GeoJSON

from xinjiang.pontos_algodao_xinjiang import PONTOS_ALGODAO_XINJIANG
from xinjiang.arquivo_prefeituras_xinjiang import (CAMINHO_PREFEITURAS_XINJIANG,
                                                           gravar_prefeituras_xinjiang, ler_prefeituras_xinjiang,
                                                           prefeitura_do_ponto)

URL_PACOTE_HDX_CHINA = "https://data.humdata.org/api/3/action/package_show?id=cod-ab-chn"
URL_PAGINA_HDX_CHINA = "https://data.humdata.org/dataset/cod-ab-chn"
BASE_ADM2_OCHA_CHINA = "chn_admbnda_adm2_ocha_2020"
CODIGO_OCHA_XINJIANG = "CN065"
FONTE_PREFEITURAS_XINJIANG = "OCHA, China – Subnational Administrative Boundaries (COD-AB), admin level 2, via HDX"
LICENCA_PREFEITURAS_XINJIANG = "CC BY-IGO"
CASAS_DECIMAIS_COORDENADAS = 5  # ~1 m: muito abaixo do que o mapa mostra, e o arquivo fica menor
TIMEOUT_HDX_S = 300  # zip de ~3,6 MB


class OchaFormatoInesperado(Exception):
    pass


def arquivo_shp_do_pacote(pacote: dict) -> tuple[str, str]:
    """URL do zip do shapefile e data de publicação (início de `dataset_date`, ex. "[2020-09-10T00:00:00 TO ...]")."""
    resultado = pacote.get("result", {})
    zips = [r for r in resultado.get("resources", []) if r.get("format") == "SHP"]
    if len(zips) != 1:
        raise OchaFormatoInesperado(f"esperava 1 recurso SHP no pacote do HDX, vieram {len(zips)}")
    data_publicacao = resultado.get("dataset_date", "").lstrip("[")[:10]
    if len(data_publicacao) != 10:
        raise OchaFormatoInesperado(f"dataset_date inesperado: {resultado.get('dataset_date')!r}")
    return zips[0]["url"], data_publicacao


def leitor_adm2_do_zip(conteudo_zip: bytes) -> shapefile.Reader:
    arquivo = zipfile.ZipFile(io.BytesIO(conteudo_zip))
    partes = {ext: io.BytesIO(arquivo.read(f"{BASE_ADM2_OCHA_CHINA}.{ext}")) for ext in ("shp", "dbf", "shx")}
    return shapefile.Reader(**partes, encoding="utf-8")


def _so_longitude_latitude(coordenadas):
    # Alguns registros vêm com mais de 2 valores por vértice (Z/M); o mapa só usa longitude e latitude.
    if coordenadas and isinstance(coordenadas[0], (int, float)):
        return [round(coordenadas[0], CASAS_DECIMAIS_COORDENADAS), round(coordenadas[1], CASAS_DECIMAIS_COORDENADAS)]
    return [_so_longitude_latitude(c) for c in coordenadas]


def extrair_prefeituras_xinjiang(leitor: shapefile.Reader, data_publicacao: str, url_fonte: str,
                                 data_coleta: date) -> dict:
    features = []
    for item in leitor.iterShapeRecords():
        if item.record["ADM1_PCODE"] != CODIGO_OCHA_XINJIANG:
            continue
        geometria = item.shape.__geo_interface__
        features.append({"type": "Feature",
                         "geometry": {"type": geometria["type"],
                                      "coordinates": _so_longitude_latitude(geometria["coordinates"])},
                         "properties": {"prefeitura": item.record["ADM2_EN"], "prefeitura_zh": item.record["ADM2_ZH"],
                                        "pcode": item.record["ADM2_PCODE"]}})
    if not features:
        raise OchaFormatoInesperado(f"nenhuma prefeitura com ADM1_PCODE {CODIGO_OCHA_XINJIANG}")
    return {"type": "FeatureCollection", "features": features, "metadados": {
        "fonte": FONTE_PREFEITURAS_XINJIANG, "licenca": LICENCA_PREFEITURAS_XINJIANG,
        "data_publicacao": data_publicacao, "url_fonte": url_fonte, "data_coleta": f"{data_coleta:%Y-%m-%d}"}}


def motivo_para_nao_gravar(nova: dict, atual: dict | None) -> str | None:
    """Nunca grava arquivo pior: prefeitura a menos, ou ponto do índice fora de prefeitura ou dividindo
    prefeitura com outro ponto (cada ponto é a sede de uma prefeitura diferente)."""
    achadas = {}
    for _, _, cidade, latitude, longitude, _ in PONTOS_ALGODAO_XINJIANG:
        prefeitura = prefeitura_do_ponto(longitude, latitude, nova)
        if prefeitura is None:
            return f"{cidade} não cai em nenhuma prefeitura"
        if prefeitura in achadas:
            return f"{cidade} e {achadas[prefeitura]} caem na mesma prefeitura ({prefeitura})"
        achadas[prefeitura] = cidade
    if atual is not None and len(nova["features"]) < len(atual["features"]):
        return f"o arquivo novo tem {len(nova['features'])} prefeituras e o atual {len(atual['features'])}"
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gravar", action="store_true", help=f"grava em {CAMINHO_PREFEITURAS_XINJIANG}")
    argumentos = parser.parse_args()

    print("HDX, OCHA COD-AB China, nível 2...", flush=True)
    try:
        resposta = requests.get(URL_PACOTE_HDX_CHINA, timeout=TIMEOUT_HDX_S)
        resposta.raise_for_status()
        url_zip, data_publicacao = arquivo_shp_do_pacote(resposta.json())
        conteudo = requests.get(url_zip, timeout=TIMEOUT_HDX_S)
        conteudo.raise_for_status()
        prefeituras = extrair_prefeituras_xinjiang(leitor_adm2_do_zip(conteudo.content), data_publicacao,
                                                   URL_PAGINA_HDX_CHINA, date.today())
    except (requests.RequestException, ValueError, KeyError, zipfile.BadZipFile, shapefile.ShapefileException,
            OchaFormatoInesperado) as erro:
        print(f"ERRO, nada gravado: {erro}", file=sys.stderr)
        return 1
    for feature in prefeituras["features"]:
        print(f"  {feature['properties']['pcode']} {feature['properties']['prefeitura']}")
    print(f"  {len(prefeituras['features'])} prefeituras; publicado em {data_publicacao}")

    try:
        atual = ler_prefeituras_xinjiang()
    except (ValueError, KeyError) as erro:
        # Arquivo atual fora do contrato: não decide sozinho se o novo é melhor; alguém olha.
        print(f"ERRO, nada gravado: arquivo atual ilegível ({erro}).", file=sys.stderr)
        return 1
    motivo = motivo_para_nao_gravar(prefeituras, atual)
    if motivo:
        print(f"ERRO, nada gravado: {motivo}.", file=sys.stderr)
        return 1
    print(f"  os {len(PONTOS_ALGODAO_XINJIANG)} pontos caem em {len(PONTOS_ALGODAO_XINJIANG)} prefeituras diferentes")
    if not argumentos.gravar:
        print("\nSem --gravar: nada foi gravado.")
        return 0
    gravar_prefeituras_xinjiang(prefeituras)
    print(f"\nGravado: {CAMINHO_PREFEITURAS_XINJIANG}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
