"""Arquivo da área disputada de Aksai Chin (Natural Earth, recortada): o contrato entre o script de atualização
(que grava) e a tela (que só lê). GeoJSON com uma única Feature; fonte, versão, datas e o ponto do rótulo vão
nas propriedades.

Por que existe: o OCHA, como os mapas da ONU, deixa a área disputada fora das prefeituras, e o mapa ficava com um
vazio no sudoeste de Xinjiang (pedido do Rocco, 01/12/2026: completar o vazio, desenhado como área disputada,
sem juntar com Hotan)."""

import json
from pathlib import Path

from xinjiang.arquivo_contorno_xinjiang import TIPOS_DE_GEOMETRIA_ACEITOS

CAMINHO_AKSAI_CHIN_XINJIANG = (Path(__file__).resolve().parents[1] / "data" / "processed" / "xinjiang"
                               / "aksai_chin_natural_earth.geojson")
PROPRIEDADES_AKSAI_CHIN = ["nome", "situacao", "longitude_rotulo", "latitude_rotulo", "fonte", "versao",
                           "data_publicacao", "url_fonte", "data_coleta", "recorte"]


def validar_aksai_chin(feature: dict) -> None:
    """Erro claro se o arquivo não tiver o formato que a tela espera."""
    tipo = feature.get("geometry", {}).get("type")
    if feature.get("type") != "Feature" or tipo not in TIPOS_DE_GEOMETRIA_ACEITOS:
        raise ValueError(f"Aksai Chin: esperava Feature com Polygon/MultiPolygon, veio {tipo!r}")
    faltando = set(PROPRIEDADES_AKSAI_CHIN) - set(feature.get("properties", {}))
    if faltando:
        raise ValueError(f"Aksai Chin sem as propriedades {sorted(faltando)}")


def ler_aksai_chin(caminho: Path | None = None) -> dict | None:
    """A Feature recortada; None se o arquivo ainda não existir (o mapa sai sem ela, com o vazio)."""
    caminho = caminho or CAMINHO_AKSAI_CHIN_XINJIANG
    if not caminho.exists():
        return None
    colecao = json.loads(caminho.read_text(encoding="utf-8"))
    if colecao.get("type") != "FeatureCollection" or len(colecao.get("features", [])) != 1:
        raise ValueError(f"{caminho.name}: esperava FeatureCollection com uma Feature")
    feature = colecao["features"][0]
    validar_aksai_chin(feature)
    return feature


def gravar_aksai_chin(feature: dict, caminho: Path | None = None) -> None:
    validar_aksai_chin(feature)
    caminho = caminho or CAMINHO_AKSAI_CHIN_XINJIANG
    caminho.parent.mkdir(parents=True, exist_ok=True)
    colecao = {"type": "FeatureCollection", "features": [feature]}
    caminho.write_text(json.dumps(colecao, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
