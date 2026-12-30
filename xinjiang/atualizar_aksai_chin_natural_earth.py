"""Atualiza data/processed/xinjiang/aksai_chin_natural_earth.geojson: a área disputada de Aksai Chin (Natural Earth,
Admin 0 – Breakaway, disputed areas, 1:50m, domínio público), para preencher o vazio do mapa do topo da página.
Roda sem interação. Não precisa de chave.

Da raiz do projeto, depois do contorno (atualizar_natural_earth_xinjiang) e das prefeituras
(atualizar_ocha_prefeituras_xinjiang), porque o recorte usa os dois arquivos:
    python -m xinjiang.atualizar_aksai_chin_natural_earth            # só baixa e mostra
    python -m xinjiang.atualizar_aksai_chin_natural_earth --gravar   # grava, se não ficar pior que o atual

Recorte: o polígono do Natural Earth ∩ o contorno de Xinjiang − as prefeituras do OCHA. Sem o recorte, ~14% do
polígono passava da borda de Xinjiang (o Natural Earth põe o sul dele no Tibete) e ~5% cobria Hotan (achados de
01/12/2026). O resultado é só o vazio, sem sobrepor nem juntar com prefeitura nenhuma.

Sai com código 1 (sem gravar nada) se o download falhar, a área não vier no arquivo, faltar o contorno ou as
prefeituras, o recorte sair vazio, algum dos 6 pontos cair dentro dele, ou a área ficar menor que a do atual.
"""

import argparse
import sys
from datetime import date

import requests
from shapely.geometry import mapping, shape  # shapely: só o script usa, a tela lê o GeoJSON
from shapely.ops import unary_union

from xinjiang.atualizar_natural_earth_xinjiang import (DATA_PUBLICACAO_NATURAL_EARTH, TIMEOUT_NATURAL_EARTH_S,
                                                          VERSAO_NATURAL_EARTH)
from xinjiang.pontos_algodao_xinjiang import PONTOS_ALGODAO_XINJIANG
from xinjiang.arquivo_aksai_chin_xinjiang import (CAMINHO_AKSAI_CHIN_XINJIANG, gravar_aksai_chin,
                                                          ler_aksai_chin)
from xinjiang.arquivo_contorno_xinjiang import ler_contorno_xinjiang
from xinjiang.arquivo_prefeituras_xinjiang import ler_prefeituras_xinjiang

URL_DISPUTADAS_NATURAL_EARTH = ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
                                f"{VERSAO_NATURAL_EARTH}/geojson/ne_50m_admin_0_breakaway_disputed_areas.geojson")
FONTE_AKSAI_CHIN = "Natural Earth, Admin 0 – Breakaway, disputed areas, 1:50m (public domain)"
NOME_AKSAI_CHIN = "Aksai Chin"  # campo BRK_NAME do Natural Earth
RECORTE_AKSAI_CHIN = "clipped to the Natural Earth outline of Xinjiang, minus the OCHA prefectures"
CASAS_DECIMAIS_COORDENADAS = 5  # as mesmas das prefeituras do OCHA
# Tolerância da comparação de área com o arquivo atual: arredondar as coordenadas muda a área no 6º dígito.
FOLGA_AREA = 0.999


class NaturalEarthDisputadasFormatoInesperado(Exception):
    pass


def baixar_disputadas_natural_earth() -> dict:
    resposta = requests.get(URL_DISPUTADAS_NATURAL_EARTH, timeout=TIMEOUT_NATURAL_EARTH_S)
    resposta.raise_for_status()
    return resposta.json()


def recortar_aksai_chin(disputadas: dict, contorno: dict, prefeituras: dict, data_coleta: date) -> dict:
    """A Feature de Aksai Chin recortada (ver docstring do módulo), só com as propriedades que usamos."""
    achados = [f for f in disputadas.get("features", []) if f.get("properties", {}).get("BRK_NAME") == NOME_AKSAI_CHIN]
    if len(achados) != 1:
        raise NaturalEarthDisputadasFormatoInesperado(f"esperava 1 feature {NOME_AKSAI_CHIN}, vieram {len(achados)}")
    original = achados[0]
    ocupado = unary_union([shape(f["geometry"]) for f in prefeituras["features"]])
    recortado = shape(original["geometry"]).intersection(shape(contorno["geometry"])).difference(ocupado)
    if recortado.is_empty or recortado.geom_type not in ("Polygon", "MultiPolygon"):
        raise NaturalEarthDisputadasFormatoInesperado(f"recorte saiu {recortado.geom_type}, vazio={recortado.is_empty}")
    # Ponto do rótulo calculado aqui: a tela não tem shapely, e o centróide pode cair fora de polígono torto.
    rotulo = recortado.representative_point()
    return {"type": "Feature", "geometry": _arredondar(mapping(recortado)), "properties": {
        "nome": NOME_AKSAI_CHIN, "situacao": original["properties"].get("NOTE_BRK", ""),
        "longitude_rotulo": round(rotulo.x, 3), "latitude_rotulo": round(rotulo.y, 3),
        "fonte": FONTE_AKSAI_CHIN, "versao": VERSAO_NATURAL_EARTH, "data_publicacao": DATA_PUBLICACAO_NATURAL_EARTH,
        "url_fonte": URL_DISPUTADAS_NATURAL_EARTH, "data_coleta": f"{data_coleta:%Y-%m-%d}",
        "recorte": RECORTE_AKSAI_CHIN}}


def _arredondar(geometria: dict) -> dict:
    def coordenadas(c):
        if c and isinstance(c[0], (int, float)):
            return [round(c[0], CASAS_DECIMAIS_COORDENADAS), round(c[1], CASAS_DECIMAIS_COORDENADAS)]
        return [coordenadas(parte) for parte in c]
    return {"type": geometria["type"], "coordinates": coordenadas(geometria["coordinates"])}


def area_graus2(feature: dict) -> float:
    return shape(feature["geometry"]).area


def motivo_para_nao_gravar(nova: dict, atual: dict | None) -> str | None:
    """Nunca grava arquivo pior: ponto do índice dentro da área disputada (o recorte teria engolido uma
    prefeitura) ou área menor que a do arquivo atual."""
    area = shape(nova["geometry"])
    for _, _, cidade, latitude, longitude, _ in PONTOS_ALGODAO_XINJIANG:
        if area.contains(shape({"type": "Point", "coordinates": [longitude, latitude]})):
            return f"{cidade} caiu dentro de {NOME_AKSAI_CHIN}"
    if atual is not None and area_graus2(nova) < area_graus2(atual) * FOLGA_AREA:
        return f"a área nova tem {area_graus2(nova):.3f} graus² e a atual {area_graus2(atual):.3f}"
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gravar", action="store_true", help=f"grava em {CAMINHO_AKSAI_CHIN_XINJIANG}")
    argumentos = parser.parse_args()

    try:
        contorno, prefeituras, atual = ler_contorno_xinjiang(), ler_prefeituras_xinjiang(), ler_aksai_chin()
    except (ValueError, KeyError) as erro:
        print(f"ERRO, nada gravado: arquivo local ilegível ({erro}).", file=sys.stderr)
        return 1
    if contorno is None or prefeituras is None:
        print("ERRO, nada gravado: rode antes os scripts do contorno e das prefeituras.", file=sys.stderr)
        return 1
    print(f"Natural Earth {VERSAO_NATURAL_EARTH}, áreas disputadas 1:50m...", flush=True)
    try:
        aksai_chin = recortar_aksai_chin(baixar_disputadas_natural_earth(), contorno, prefeituras, date.today())
    except (requests.RequestException, ValueError, NaturalEarthDisputadasFormatoInesperado) as erro:
        print(f"ERRO, nada gravado: {erro}", file=sys.stderr)
        return 1
    propriedades = aksai_chin["properties"]
    print(f"  {propriedades['nome']} ({propriedades['situacao']}): {aksai_chin['geometry']['type']}, "
          f"{area_graus2(aksai_chin):.3f} graus², rótulo em ({propriedades['longitude_rotulo']}, "
          f"{propriedades['latitude_rotulo']})")

    motivo = motivo_para_nao_gravar(aksai_chin, atual)
    if motivo:
        print(f"ERRO, nada gravado: {motivo}.", file=sys.stderr)
        return 1
    if not argumentos.gravar:
        print("\nSem --gravar: nada foi gravado.")
        return 0
    gravar_aksai_chin(aksai_chin)
    print(f"\nGravado: {CAMINHO_AKSAI_CHIN_XINJIANG}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
