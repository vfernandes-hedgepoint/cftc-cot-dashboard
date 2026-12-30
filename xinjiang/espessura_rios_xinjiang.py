"""Espessura de cada rio no mapa do topo: um agrupamento nosso pelo papel do rio na bacia, não vazão medida
(decisão do Rocco em 15/12/2026, opção B da PARADA em AGUA.md). Função pura: recebe a coleção dos rios e devolve
uma cópia com o grupo e a largura em cada Feature."""

import copy

GRUPO_PRINCIPAL = "main river of its basin"
GRUPO_GRANDE = "large tributary or river"
GRUPO_CABECEIRA = "headwater branch or smaller river"

# Nome na tela (o de RIOS_OSM_XINJIANG em xinjiang/atualizar_osm_rios_xinjiang.py) → grupo.
# - Principal: o rio que recebe os outros da bacia (Tarim) e os dois grandes que saem de Xinjiang (Ili, Irtysh).
# - Cabeceira: os seis que formam ou alimentam outro rio da lista. Conferido no próprio arquivo do OSM em
#   15/12/2026: a linha de cada um encosta na do rio de destino (distância 0,0 km): Kumarak e Toxkan → Aksu;
#   Yurungkax e Karakax → Hotan; Taxkorgan → Yarkant; Kyzyl-Suu → Kaxgar.
# - Kuytun, Bortala e Jing (norte, terminam em lagos) ficam finos por serem menores: julgamento nosso.
GRUPO_RIO_XINJIANG = {
    "Tarim": GRUPO_PRINCIPAL, "Ili": GRUPO_PRINCIPAL, "Irtysh": GRUPO_PRINCIPAL,
    "Aksu": GRUPO_GRANDE, "Yarkant": GRUPO_GRANDE, "Hotan": GRUPO_GRANDE, "Kaidu": GRUPO_GRANDE,
    "Konqi": GRUPO_GRANDE, "Qarqan": GRUPO_GRANDE, "Kaxgar": GRUPO_GRANDE, "Manas": GRUPO_GRANDE,
    "Kumarak (Sary-Jaz)": GRUPO_CABECEIRA, "Toxkan": GRUPO_CABECEIRA, "Yurungkax": GRUPO_CABECEIRA,
    "Karakax": GRUPO_CABECEIRA, "Taxkorgan": GRUPO_CABECEIRA, "Kyzyl-Suu": GRUPO_CABECEIRA,
    "Kuytun": GRUPO_CABECEIRA, "Bortala": GRUPO_CABECEIRA, "Jing": GRUPO_CABECEIRA,
}
# Pixels. O 1,8 é a largura única de antes (conferida em 07/12/2026 contra as divisas das prefeituras, 0,7); o
# fino fica acima delas para não se confundir; o grosso salta à vista sem tapar os pontos de temperatura.
LARGURA_POR_GRUPO = {GRUPO_PRINCIPAL: 3.2, GRUPO_GRANDE: 1.8, GRUPO_CABECEIRA: 1.0}
# Rio novo no arquivo ainda sem grupo na tabela: largura do meio, e o grupo diz que falta classificar.
GRUPO_SEM_CLASSIFICACAO = "not grouped yet"
LARGURA_SEM_CLASSIFICACAO = LARGURA_POR_GRUPO[GRUPO_GRANDE]


def rios_com_espessura(rios: dict) -> dict:
    """Cópia da coleção com `grupo` e `largura` em `properties` de cada rio (o original não muda: vem do cache)."""
    saida = copy.deepcopy(rios)
    for feature in saida["features"]:
        grupo = GRUPO_RIO_XINJIANG.get(feature["properties"]["nome"], GRUPO_SEM_CLASSIFICACAO)
        feature["properties"]["grupo"] = grupo
        feature["properties"]["largura"] = LARGURA_POR_GRUPO.get(grupo, LARGURA_SEM_CLASSIFICACAO)
    return saida
