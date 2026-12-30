"""Acesso à NASA/USDA GLAM (endpoint gettbl): série NDVI de 8 dias de Xinjiang na máscara de algodão GDA 2025.
Usado pelo teste de acesso (testar_acesso_glam) e pelo script de atualização (atualizar_glam_ndvi_xinjiang).
Achados do teste de acesso: xinjiang/README.md, seção "NDVI: GLAM"."""

import csv
import io
import time

import pandas as pd

from cotton_weather.glam_ndvi import GlamNdviError, fetch_glam_ndvi

URL_TABELA_GLAM = "https://glam1.gsfc.nasa.gov/api/gettbl/v4"
URL_SITE_GLAM = "https://glam1.gsfc.nasa.gov/"
# Parâmetros copiados do que o próprio app da GLAM monta (glam.min.js, app 9.2.0, lido em 24/11/2026):
# "version" vem de gg.rc.db.version (VJ1: v17.1); quando a GLAM subir a versão, o pedido pode ser recusado.
VERSAO_BANCO_GLAM = "v17.1"
SATELITE_GLAM = "VJ1"  # NOAA-20 VIIRS, NDVI de 8 dias, 500 m
PRODUTO_GLAM = "VIIRS NDVI 8-day"
MASCARA_ALGODAO_GLAM = "GDA-CropID-CentralAsia_2025_Cotton"
# ID achado na tile vetorial /wmvt/shape/VIIRS/ADM/L1/<máscara>/4/11/5.pbf (LABEL "Xinjiang, China").
ID_XINJIANG_GLAM = 3879
CABECALHO_TABELA_GLAM = "ORDINAL DATE,START DATE,END DATE,SOURCE,SAMPLE VALUE,SAMPLE COUNT,MEAN VALUE"
FONTE_NDVI_GLAM = "NASA/GSFC/GIMMS, USDA/FAS/IPAD (GLAM)"
# O histórico do VJ1 na GLAM começa em 2018: years=2017 volta com a tabela vazia (teste de 01/12/2026).
PRIMEIRO_ANO_NDVI_GLAM = 2018
ORIGENS_GLAM = {"STD", "NRT"}  # NRT = composição provisória (near real time), revista depois


class GlamNaoRespondeu(Exception):
    pass


class GlamFormatoInesperado(Exception):
    pass


def baixar_tabela_ndvi_glam(ano: int, id_glam: int = ID_XINJIANG_GLAM) -> tuple[str, float]:
    """Tabela de um ano pela fetch_glam_ndvi do site (cotton_weather/glam_ndvi.py, a do NDVI index), que pede ao
    mesmo endpoint gettbl v4. Conferido em 18/12/2026: 2020 e 2025 vieram com as 46 composições iguais às do pedido
    antigo da vitrine (que mandava também mcv=0, stats=Mean e attachment=0). A conferência dos metadados continua
    aqui (conferir_metadados_glam): a GLAM devolve 200 com outra máscara se o pedido mudar em silêncio."""
    # Um ano por pedido: no app da GLAM, "years" e "ids" são listas, e o formato de lista de ids não foi confirmado
    # (ids=126462,126464 -> HTTP 400 "Invalid val", 01/12/2026).
    comeco = time.monotonic()
    try:
        texto = fetch_glam_ndvi(mask_id=MASCARA_ALGODAO_GLAM, region_id=str(id_glam), years=[ano],
                                satellite=SATELITE_GLAM, version=VERSAO_BANCO_GLAM)
    except GlamNdviError as erro:
        # A função do site não separa "fora do ar" de "pedido recusado" (HTTP 400): os dois viram GlamNaoRespondeu.
        raise GlamNaoRespondeu(str(erro)) from erro
    return texto, time.monotonic() - comeco


def ler_tabela_ndvi_glam(texto: str) -> tuple[dict, list[dict]]:
    """Separa o cabeçalho "CHAVE,valor" das linhas de dados (uma por composição de 8 dias)."""
    linhas = texto.splitlines()
    try:
        inicio_dados = next(i for i, linha in enumerate(linhas) if linha.startswith(CABECALHO_TABELA_GLAM))
    except StopIteration as erro:
        raise GlamFormatoInesperado("cabeçalho das colunas não encontrado") from erro
    metadados = {}
    for linha in linhas[:inicio_dados]:
        if "," in linha:
            chave, valor = linha.split(",", 1)
            metadados[chave.strip()] = valor.strip()
    composicoes = list(csv.DictReader(io.StringIO("\n".join(linhas[inicio_dados:]))))
    return metadados, composicoes


def conferir_metadados_glam(metadados: dict, id_glam: int = ID_XINJIANG_GLAM) -> None:
    """A GLAM devolve 200 com outra máscara ou outro banco se o pedido mudar em silêncio: confere o que veio."""
    esperado = {"MASK": MASCARA_ALGODAO_GLAM, "ID(s)": str(id_glam), "DB VERSION": VERSAO_BANCO_GLAM,
                "PRODUCT": PRODUTO_GLAM}
    diferentes = {chave: metadados.get(chave) for chave, valor in esperado.items() if metadados.get(chave) != valor}
    if diferentes:
        raise GlamFormatoInesperado(f"metadados diferentes do pedido: {diferentes}")


def composicoes_ndvi_glam(texto: str, ano: int, id_glam: int = ID_XINJIANG_GLAM) -> pd.DataFrame:
    """Uma linha por composição de 8 dias do `ano`: número (dia do ano do início), datas, origem (STD/NRT), NDVI
    médio da máscara e pixels com valor. Pode sair vazio (ano sem composição ainda)."""
    metadados, linhas = ler_tabela_ndvi_glam(texto)
    conferir_metadados_glam(metadados, id_glam)
    try:
        pixels_da_mascara = int(metadados["MAX SAMPLE COUNT"])
    except (KeyError, ValueError) as erro:
        raise GlamFormatoInesperado(f"MAX SAMPLE COUNT ausente ou inválido: {metadados.get('MAX SAMPLE COUNT')}") from erro
    registros = []
    for linha in linhas:
        ordinal = linha["ORDINAL DATE"]  # "2026-193"
        ano_linha, _, numero = ordinal.partition("-")
        if ano_linha != str(ano) or not numero.isdigit():
            raise GlamFormatoInesperado(f"composição {ordinal!r} fora do ano pedido ({ano})")
        if linha["SOURCE"] not in ORIGENS_GLAM:
            raise GlamFormatoInesperado(f"{ordinal}: origem {linha['SOURCE']!r} desconhecida")
        # Vazio fica vazio (NaN); nunca vira 0.
        ndvi = float(linha["SAMPLE VALUE"]) if linha["SAMPLE VALUE"].strip() else float("nan")
        if not (pd.isna(ndvi) or -1.0 <= ndvi <= 1.0):
            raise GlamFormatoInesperado(f"{ordinal}: NDVI {ndvi} fora de [-1, 1]")
        registros.append({
            "ano": ano, "composicao": int(numero), "data_inicio": linha["START DATE"],
            "data_fim": linha["END DATE"], "origem_glam": linha["SOURCE"], "ndvi": ndvi,
            "pixels_com_valor": int(linha["SAMPLE COUNT"]) if linha["SAMPLE COUNT"].strip() else 0,
            "pixels_da_mascara": pixels_da_mascara,
        })
    return pd.DataFrame(registros, columns=["ano", "composicao", "data_inicio", "data_fim", "origem_glam", "ndvi",
                                            "pixels_com_valor", "pixels_da_mascara"])
