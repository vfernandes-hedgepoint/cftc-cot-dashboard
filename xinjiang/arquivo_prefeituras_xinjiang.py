"""Arquivo dos limites das prefeituras de Xinjiang (OCHA COD-AB China, nível 2): o contrato entre o script de
atualização (que grava) e a tela (que só lê). GeoJSON FeatureCollection, uma Feature por prefeitura; fonte,
licença e datas vão em `metadados`, no nível da coleção."""

import json
from pathlib import Path

from xinjiang.arquivo_contorno_xinjiang import TIPOS_DE_GEOMETRIA_ACEITOS, ponto_dentro_do_contorno

CAMINHO_PREFEITURAS_XINJIANG = (Path(__file__).resolve().parents[1] / "data" / "processed" / "xinjiang"
                                / "prefeituras_xinjiang_ocha.geojson")
PROPRIEDADES_PREFEITURA = ["prefeitura", "prefeitura_zh", "pcode"]
METADADOS_PREFEITURAS = ["fonte", "licenca", "data_publicacao", "url_fonte", "data_coleta"]


def validar_prefeituras_xinjiang(colecao: dict) -> None:
    """Erro claro se o arquivo não tiver o formato que a tela espera."""
    if colecao.get("type") != "FeatureCollection" or not colecao.get("features"):
        raise ValueError("prefeituras de Xinjiang: esperava FeatureCollection com pelo menos uma Feature")
    faltando = set(METADADOS_PREFEITURAS) - set(colecao.get("metadados", {}))
    if faltando:
        raise ValueError(f"prefeituras de Xinjiang sem os metadados {sorted(faltando)}")
    for feature in colecao["features"]:
        tipo = feature.get("geometry", {}).get("type")
        if tipo not in TIPOS_DE_GEOMETRIA_ACEITOS:
            raise ValueError(f"prefeitura com geometria {tipo!r}")
        faltando = set(PROPRIEDADES_PREFEITURA) - set(feature.get("properties", {}))
        if faltando:
            raise ValueError(f"prefeitura sem as propriedades {sorted(faltando)}")


def prefeitura_do_ponto(longitude: float, latitude: float, colecao: dict) -> str | None:
    for feature in colecao["features"]:
        if ponto_dentro_do_contorno(longitude, latitude, feature["geometry"]):
            return feature["properties"]["prefeitura"]
    return None


def ler_prefeituras_xinjiang(caminho: Path | None = None) -> dict | None:
    """A coleção das prefeituras; None se o arquivo ainda não existir (o mapa sai só com o contorno)."""
    caminho = caminho or CAMINHO_PREFEITURAS_XINJIANG
    if not caminho.exists():
        return None
    colecao = json.loads(caminho.read_text(encoding="utf-8"))
    validar_prefeituras_xinjiang(colecao)
    return colecao


def gravar_prefeituras_xinjiang(colecao: dict, caminho: Path | None = None) -> None:
    validar_prefeituras_xinjiang(colecao)
    caminho = caminho or CAMINHO_PREFEITURAS_XINJIANG
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(colecao, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
