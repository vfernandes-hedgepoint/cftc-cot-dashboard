"""Arquivo dos rios de Xinjiang (OpenStreetMap, ODbL 1.0, recortados ao contorno): o contrato entre o script de
atualização (que grava) e a tela (que só lê). GeoJSON FeatureCollection, uma Feature (linha) por rio; fonte,
licença e datas vão em `metadados`, no nível da coleção. O arquivo é um banco derivado do OSM: a licença e o link
da página de direitos do OSM têm de ir junto (por isso são obrigatórios aqui)."""

import json
from pathlib import Path

CAMINHO_RIOS_XINJIANG = Path(__file__).resolve().parents[1] / "data" / "processed" / "xinjiang" / "rios_xinjiang_osm.geojson"
PROPRIEDADES_RIO = ["nome", "nome_zh"]
METADADOS_RIOS = ["fonte", "licenca", "url_licenca", "data_publicacao", "url_fonte", "data_coleta", "recorte"]
TIPOS_DE_LINHA_ACEITOS = ("LineString", "MultiLineString")


def validar_rios_xinjiang(colecao: dict) -> None:
    """Erro claro se o arquivo não tiver o formato que a tela espera."""
    if colecao.get("type") != "FeatureCollection" or not colecao.get("features"):
        raise ValueError("rios de Xinjiang: esperava FeatureCollection com pelo menos uma Feature")
    faltando = set(METADADOS_RIOS) - set(colecao.get("metadados", {}))
    if faltando:
        raise ValueError(f"rios de Xinjiang sem os metadados {sorted(faltando)}")
    for feature in colecao["features"]:
        tipo = feature.get("geometry", {}).get("type")
        if tipo not in TIPOS_DE_LINHA_ACEITOS:
            raise ValueError(f"rio com geometria {tipo!r}")
        faltando = set(PROPRIEDADES_RIO) - set(feature.get("properties", {}))
        if faltando:
            raise ValueError(f"rio sem as propriedades {sorted(faltando)}")


def nomes_dos_rios(colecao: dict) -> set[str]:
    return {f["properties"]["nome"] for f in colecao["features"] if f["properties"]["nome"]}


def ler_rios_xinjiang(caminho: Path | None = None) -> dict | None:
    """A coleção dos rios; None se o arquivo ainda não existir (o mapa sai sem rios e o rodapé avisa)."""
    caminho = caminho or CAMINHO_RIOS_XINJIANG
    if not caminho.exists():
        return None
    colecao = json.loads(caminho.read_text(encoding="utf-8"))
    validar_rios_xinjiang(colecao)
    return colecao


def gravar_rios_xinjiang(colecao: dict, caminho: Path | None = None) -> None:
    validar_rios_xinjiang(colecao)
    caminho = caminho or CAMINHO_RIOS_XINJIANG
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(colecao, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
