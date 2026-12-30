"""Contas do NDVI de Xinjiang (Step 2): recorte da safra abr-out e média de referência por composição.

Funções puras: recebem o DataFrame do arquivo (`arquivo_ndvi_xinjiang`) e não sabem de onde ele veio.
Achados da GLAM que justificam as regras: xinjiang/README.md, seção "NDVI: GLAM".
"""

from datetime import date

import pandas as pd

from xinjiang.analise_temperatura_xinjiang import FIM_SAFRA, INICIO_SAFRA

# A safra é a mesma dos gráficos de temperatura (1/abr a 31/out). Entram as composições que COMEÇAM nela,
# contadas pelo número (dia do ano do início) num ano não bissexto: 097 (7/abr) a 297 (24/out), 26 por ano.
# A 089 (30/mar-6/abr) fica fora: começa em março.
_ANO_NAO_BISSEXTO = 2001
PRIMEIRO_DIA_DO_ANO_SAFRA = date(_ANO_NAO_BISSEXTO, *INICIO_SAFRA).timetuple().tm_yday  # 91
ULTIMO_DIA_DO_ANO_SAFRA = date(_ANO_NAO_BISSEXTO, *FIM_SAFRA).timetuple().tm_yday  # 304
MARGEM_EIXO_NDVI = 0.02  # pedido do Rocco (01/12/2026): eixo sem o zero, do menor ao maior valor com folga


def data_da_composicao(composicao: pd.Series, ano_do_calendario: int) -> pd.Series:
    """Composição N = dia N do `ano_do_calendario`. É o número que casa os anos (a GLAM faz a média assim): em
    ano bissexto a composição 193 começa em 11/07, nos outros em 12/07, e as duas caem no mesmo ponto do eixo."""
    return pd.Timestamp(date(ano_do_calendario, 1, 1)) + pd.to_timedelta(composicao - 1, unit="D")


def ndvi_safra_sazonal(ndvi: pd.DataFrame, ano_do_calendario: int) -> pd.DataFrame:
    """As composições da safra de todos os anos, levadas ao calendário do `ano_do_calendario` (`data_no_eixo`)."""
    na_safra = ndvi["composicao"].between(PRIMEIRO_DIA_DO_ANO_SAFRA, ULTIMO_DIA_DO_ANO_SAFRA)
    saida = ndvi[na_safra].copy()
    saida["data_no_eixo"] = data_da_composicao(saida["composicao"], ano_do_calendario)
    return saida.sort_values(["ano", "composicao"]).reset_index(drop=True)


def referencia_ndvi_sazonal(ndvi: pd.DataFrame, anos: list[int], ano_do_calendario: int) -> pd.DataFrame | None:
    """Média simples do NDVI dos `anos`, por composição da safra: cada safra pesa igual, como no GDD. A média
    2018-2025 da GLAM é dos pixels (pesa o ano pelos pixels válidos); na safra os pixels ficam perto do máximo e
    as duas diferem menos que o arredondamento de 3 casas (conferido em 01/12/2026, teste com a resposta real).
    None se algum ano pedido não estiver no arquivo (a tela mostra "data not available"). Composição sem valor
    em algum dos anos fica vazia: nunca média parcial."""
    if set(anos) - set(ndvi["ano"]):
        return None
    safra = ndvi_safra_sazonal(ndvi[ndvi["ano"].isin(anos)], ano_do_calendario)
    agrupado = safra.groupby("composicao", sort=True)["ndvi"]
    media = agrupado.mean().where(agrupado.count() == len(anos)).rename("ndvi_media").reset_index()
    media["anos_referencia"] = f"{min(anos)}-{max(anos)}"
    media["data_no_eixo"] = data_da_composicao(media["composicao"], ano_do_calendario)
    return media


def dominio_y_ndvi(ndvi: pd.DataFrame) -> tuple[float, float] | None:
    """Do menor ao maior NDVI da safra no arquivo inteiro, com margem: o mesmo eixo nos dois modos e para
    qualquer ano escolhido. Sem o zero, porque a diferença entre anos é de centésimos (pedido do Rocco)."""
    valores = ndvi_safra_sazonal(ndvi, _ANO_NAO_BISSEXTO)["ndvi"].dropna()
    if valores.empty:
        return None
    return float(valores.min()) - MARGEM_EIXO_NDVI, float(valores.max()) + MARGEM_EIXO_NDVI
