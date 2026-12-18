"""Atualiza data/processed/xinjiang/rios_xinjiang_osm.geojson: os principais rios de Xinjiang no OpenStreetMap (ODbL 1.0),
baixados pela Overpass API, juntados por rio, recortados ao contorno de Xinjiang e simplificados, para o mapa do
topo da página. Roda sem interação. Não precisa de chave.

Da raiz do projeto, depois do contorno (atualizar_natural_earth_xinjiang), porque o recorte usa o arquivo dele:
    python -m xinjiang.atualizar_osm_rios_xinjiang            # só baixa e mostra
    python -m xinjiang.atualizar_osm_rios_xinjiang --gravar   # grava, se não ficar pior que o atual

Por que OSM e não o Natural Earth 10m: o Natural Earth não tem Kaidu, Manas, Kaxgar, Kuytun, Bortala nem Jing, e o
Rocco quis os traçados (decisão de 08/12/2026; ver xinjiang/DESCARTADOS.md).

Por que rodar à mão, uma vez: a política da instância pública da Overpass (wiki do OSM, lida em 07/12/2026) aceita
"one-off manual queries" e desencoraja site ou app que consulte a Overpass. O mapa lê o arquivo gravado; não há robô
para este script. Um pedido só, de ~50 s e ~5 MB.

Licença: os dados do OSM são ODbL 1.0. O arquivo gravado é um banco derivado: leva a licença e a fonte em
`metadados`, e a tela mostra "© OpenStreetMap contributors" com a licença e o link de openstreetmap.org/copyright.

Sai com código 1 (sem gravar nada) se o download falhar, a Overpass avisar resposta incompleta (`remark`), faltar o
contorno, faltar um dos rios da lista ou o arquivo novo tiver menos rios que o atual.
"""

import argparse
import sys
from collections import defaultdict
from datetime import date, datetime, timezone

import requests
from shapely.geometry import LineString, MultiLineString, mapping, shape  # shapely: só o script usa
from shapely.ops import linemerge

from xinjiang.arquivo_contorno_xinjiang import ler_contorno_xinjiang
from xinjiang.arquivo_rios_xinjiang import (CAMINHO_RIOS_XINJIANG, gravar_rios_xinjiang, ler_rios_xinjiang,
                                                    nomes_dos_rios)

URL_OVERPASS = "https://overpass-api.de/api/interpreter"  # instância principal (wiki do OSM, 07/12/2026)
CABECALHOS_OVERPASS = {"User-Agent": "algodao-vitrine/0.1 (somente leitura)"}
TIMEOUT_OVERPASS_S = 360
# Retângulo de Xinjiang com folga (sul, oeste, norte, leste): o recorte fino é pelo contorno.
RETANGULO_XINJIANG = (34, 73, 50, 97)

# Nome no OSM (`name`, em chinês, conferido em 07/12/2026) → nome na tela. O `name:en` do OSM varia de um trecho
# para outro ("Kyzylsu", "Kashgar River", "Kirzlesu River"), por isso a tela usa esta tabela, com os nomes que os
# gráficos da neve já usam. Os 9 rios dos pontos de neve estão todos aqui (no lado chinês: 库玛拉克河 é o Sary-Jaz,
# 克孜勒苏河 é o Kyzyl-Suu, 塔什库尔干河 é o Taxkorgan).
RIOS_OSM_XINJIANG = {
    "塔里木河": "Tarim", "阿克苏河": "Aksu", "库玛拉克河": "Kumarak (Sary-Jaz)", "托什干河": "Toxkan",
    "叶尔羌河": "Yarkant", "塔什库尔干河": "Taxkorgan", "喀什噶尔河": "Kaxgar", "克孜勒苏河": "Kyzyl-Suu",
    "和田河": "Hotan", "玉龙喀什河": "Yurungkax", "喀拉喀什河": "Karakax", "车尔臣河": "Qarqan",
    "开都河": "Kaidu", "孔雀河": "Konqi", "玛纳斯河": "Manas", "奎屯河": "Kuytun", "博尔塔拉河": "Bortala",
    "精河": "Jing", "伊犁河": "Ili", "额尔齐斯河": "Irtysh",
}
# ~500 m: no mapa do topo (~600 px para 23° de longitude) um pixel vale ~4 km; mais detalhe só pesa o arquivo.
TOLERANCIA_SIMPLIFICACAO_GRAUS = 0.005
CASAS_DECIMAIS_COORDENADAS = 4
FONTE_RIOS_OSM = "© OpenStreetMap contributors, via the Overpass API"
LICENCA_RIOS_OSM = "Open Database License (ODbL) 1.0"
URL_LICENCA_RIOS_OSM = "https://www.openstreetmap.org/copyright"
RECORTE_RIOS_OSM = "clipped to the Natural Earth outline of Xinjiang and simplified to about 500 m"


class OverpassRiosFormatoInesperado(Exception):
    pass


def consulta_overpass_rios() -> str:
    nomes = "|".join(RIOS_OSM_XINJIANG)
    sul, oeste, norte, leste = RETANGULO_XINJIANG
    return (f'[out:json][timeout:300];\n(way["waterway"="river"]["name"~"^({nomes})$"]'
            f"({sul},{oeste},{norte},{leste}););\nout geom;")


def baixar_rios_overpass() -> dict:
    resposta = requests.post(URL_OVERPASS, data={"data": consulta_overpass_rios()}, headers=CABECALHOS_OVERPASS,
                             timeout=TIMEOUT_OVERPASS_S)
    resposta.raise_for_status()
    return resposta.json()


def _arredondar(coordenadas):
    if isinstance(coordenadas[0], (int, float)):
        return [round(c, CASAS_DECIMAIS_COORDENADAS) for c in coordenadas[:2]]
    return [_arredondar(c) for c in coordenadas]


def _so_linhas(geometria) -> list[LineString]:
    # O recorte pode devolver pontos soltos (linha que só toca a borda): ficam só as linhas.
    partes = getattr(geometria, "geoms", [geometria])
    return [p for p in partes if p.geom_type == "LineString" and not p.is_empty]


def montar_rios_xinjiang(resposta: dict, contorno: dict, data_coleta: date) -> dict:
    """Uma Feature por rio da lista: os trechos (ways) juntados, recortados ao contorno e simplificados."""
    # A Overpass responde 200 com o que conseguiu e um `remark` quando estoura tempo ou memória: seria um arquivo
    # com rio pela metade.
    if resposta.get("remark"):
        raise OverpassRiosFormatoInesperado(f"Overpass avisou resposta incompleta: {resposta['remark']}")
    elementos = resposta.get("elements")
    if not isinstance(elementos, list) or not elementos:
        raise OverpassRiosFormatoInesperado("resposta sem elements")
    trechos = defaultdict(list)
    for elemento in elementos:
        nome_zh = elemento.get("tags", {}).get("name")
        pontos = elemento.get("geometry")
        if nome_zh not in RIOS_OSM_XINJIANG or not isinstance(pontos, list):
            raise OverpassRiosFormatoInesperado(f"elemento fora do esperado: {elemento.get('type')} "
                                                f"{elemento.get('id')} {nome_zh!r}")
        if len(pontos) >= 2:
            trechos[nome_zh].append(LineString([(p["lon"], p["lat"]) for p in pontos]))
    xinjiang = shape(contorno["geometry"])
    feicoes = []
    for nome_zh, linhas in trechos.items():
        dentro = linemerge(MultiLineString(linhas)).intersection(xinjiang)
        partes = _so_linhas(dentro.simplify(TOLERANCIA_SIMPLIFICACAO_GRAUS)) if not dentro.is_empty else []
        if not partes:
            continue  # rio todo fora de Xinjiang (o retângulo pega um pouco do Cazaquistão e do Quirguistão)
        geometria = mapping(partes[0]) if len(partes) == 1 else {
            "type": "MultiLineString", "coordinates": [mapping(p)["coordinates"] for p in partes]}
        feicoes.append({"type": "Feature", "properties": {"nome": RIOS_OSM_XINJIANG[nome_zh], "nome_zh": nome_zh},
                        "geometry": {"type": geometria["type"], "coordinates": _arredondar(geometria["coordinates"])}})
    feicoes.sort(key=lambda f: f["properties"]["nome"])
    # A data dos dados é a da base do OSM que a Overpass informa (`timestamp_osm_base`), não a da coleta.
    base_osm = str(resposta.get("osm3s", {}).get("timestamp_osm_base", ""))[:10]
    if not base_osm:
        raise OverpassRiosFormatoInesperado("resposta sem osm3s.timestamp_osm_base")
    return {"type": "FeatureCollection", "features": feicoes, "metadados": {
        "fonte": FONTE_RIOS_OSM, "licenca": LICENCA_RIOS_OSM, "url_licenca": URL_LICENCA_RIOS_OSM,
        "data_publicacao": base_osm, "url_fonte": URL_OVERPASS, "consulta": consulta_overpass_rios(),
        "data_coleta": f"{data_coleta:%Y-%m-%d}", "recorte": RECORTE_RIOS_OSM}}


def motivo_para_nao_gravar(novo: dict, atual: dict | None) -> str | None:
    """Nunca grava arquivo pior: rio da lista faltando ou menos rios que o atual."""
    faltando = set(RIOS_OSM_XINJIANG.values()) - nomes_dos_rios(novo)
    if faltando:
        return f"faltam os rios {sorted(faltando)}"
    if atual is not None and len(nomes_dos_rios(novo)) < len(nomes_dos_rios(atual)):
        return f"o arquivo novo tem {len(nomes_dos_rios(novo))} rios e o atual {len(nomes_dos_rios(atual))}"
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gravar", action="store_true", help=f"grava em {CAMINHO_RIOS_XINJIANG}")
    argumentos = parser.parse_args()

    contorno = ler_contorno_xinjiang()
    if contorno is None:
        print("ERRO, nada gravado: falta o contorno (rode antes atualizar_natural_earth_xinjiang).", file=sys.stderr)
        return 1
    print("OpenStreetMap pela Overpass API (um pedido, ~1 min)...", flush=True)
    try:
        # Coleta em UTC, como a base do OSM: na data local (Brasília) a coleta da noite sairia antes da base.
        rios = montar_rios_xinjiang(baixar_rios_overpass(), contorno, datetime.now(timezone.utc).date())
        atual = ler_rios_xinjiang()
    except (requests.RequestException, ValueError, OverpassRiosFormatoInesperado) as erro:
        print(f"ERRO, nada gravado: {erro}", file=sys.stderr)
        return 1
    print(f"  base do OSM de {rios['metadados']['data_publicacao']}; {len(rios['features'])} rios: "
          f"{', '.join(sorted(nomes_dos_rios(rios)))}")
    motivo = motivo_para_nao_gravar(rios, atual)
    if motivo:
        print(f"ERRO, nada gravado: {motivo}.", file=sys.stderr)
        return 1
    if not argumentos.gravar:
        print("\nSem --gravar: nada foi gravado.")
        return 0
    gravar_rios_xinjiang(rios)
    print(f"\nGravado: {CAMINHO_RIOS_XINJIANG}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
