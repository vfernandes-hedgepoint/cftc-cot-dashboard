"""Arquivo do contorno de Xinjiang (Natural Earth): o contrato entre o script de atualização (que grava) e a
tela (que só lê). GeoJSON com uma única Feature; fonte, versão e data de coleta vão nas propriedades."""

import json
from pathlib import Path

CAMINHO_CONTORNO_XINJIANG = (Path(__file__).resolve().parents[1] / "data" / "processed" / "xinjiang"
                             / "contorno_xinjiang_natural_earth.geojson")
PROPRIEDADES_CONTORNO_XINJIANG = ["name", "iso_3166_2", "fonte", "versao", "data_publicacao", "url_fonte",
                                  "data_coleta"]
TIPOS_DE_GEOMETRIA_ACEITOS = ("Polygon", "MultiPolygon")


def poligonos(geometria: dict) -> list[list[list[list[float]]]]:
    """Cada polígono como lista de anéis: o primeiro é o de fora, os outros são buracos."""
    return [geometria["coordinates"]] if geometria["type"] == "Polygon" else geometria["coordinates"]


def aneis_externos(geometria: dict) -> list[list[list[float]]]:
    """Só o anel de fora de cada polígono: Xinjiang não tem buraco que mude se um ponto está dentro. Serve para
    contar vértices; para saber se um ponto está dentro, os buracos contam (ver `ponto_dentro_do_contorno`)."""
    return [poligono[0] for poligono in poligonos(geometria)]


def contar_vertices(geometria: dict) -> int:
    return sum(len(anel) for anel in aneis_externos(geometria))


def ponto_dentro_do_anel(longitude: float, latitude: float, anel: list[list[float]]) -> bool:
    # Raio para leste contando cruzamentos (par = fora). Em graus mesmo: numa região deste tamanho, longe dos
    # polos e da linha de data, não muda o resultado para pontos que não estão em cima da borda.
    dentro = False
    for (x1, y1), (x2, y2) in zip(anel, anel[1:] + anel[:1]):
        if (y1 > latitude) != (y2 > latitude):
            x_no_cruzamento = x1 + (latitude - y1) * (x2 - x1) / (y2 - y1)
            if longitude < x_no_cruzamento:
                dentro = not dentro
    return dentro


def ponto_dentro_do_contorno(longitude: float, latitude: float, geometria: dict) -> bool:
    # Dentro do anel de fora e fora dos buracos. Bug (25/11/2026): só com o anel de fora, o ponto de Shihezi caía
    # em Changji, que no OCHA tem Shihezi como buraco.
    return any(ponto_dentro_do_anel(longitude, latitude, poligono[0])
               and not any(ponto_dentro_do_anel(longitude, latitude, buraco) for buraco in poligono[1:])
               for poligono in poligonos(geometria))


def validar_contorno_xinjiang(feature: dict) -> None:
    """Erro claro se o arquivo não tiver o formato que a tela espera."""
    tipo = feature.get("geometry", {}).get("type")
    if feature.get("type") != "Feature" or tipo not in TIPOS_DE_GEOMETRIA_ACEITOS:
        raise ValueError(f"contorno de Xinjiang: esperava Feature com Polygon/MultiPolygon, veio {tipo!r}")
    faltando = set(PROPRIEDADES_CONTORNO_XINJIANG) - set(feature.get("properties", {}))
    if faltando:
        raise ValueError(f"contorno de Xinjiang sem as propriedades {sorted(faltando)}")


def ler_contorno_xinjiang(caminho: Path | None = None) -> dict | None:
    """A Feature do contorno; None se o arquivo ainda não existir (a tela mostra "data not available")."""
    caminho = caminho or CAMINHO_CONTORNO_XINJIANG
    if not caminho.exists():
        return None
    colecao = json.loads(caminho.read_text(encoding="utf-8"))
    if colecao.get("type") != "FeatureCollection" or len(colecao.get("features", [])) != 1:
        raise ValueError(f"{caminho.name}: esperava FeatureCollection com uma Feature")
    feature = colecao["features"][0]
    validar_contorno_xinjiang(feature)
    return feature


def gravar_contorno_xinjiang(feature: dict, caminho: Path | None = None) -> None:
    validar_contorno_xinjiang(feature)
    caminho = caminho or CAMINHO_CONTORNO_XINJIANG
    caminho.parent.mkdir(parents=True, exist_ok=True)
    # FeatureCollection: é o que o Altair/Vega lê direto com `format.property="features"`.
    colecao = {"type": "FeatureCollection", "features": [feature]}
    caminho.write_text(json.dumps(colecao, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
