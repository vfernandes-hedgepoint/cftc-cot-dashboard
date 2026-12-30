"""Textos da tela de Xinjiang usados por mais de uma seção (mapa e gráficos): regiões, fonte da temperatura,
anos em cinza e rodapé dos gráficos. Em inglês, como o site de destino."""

import pandas as pd

from china_cotton_common.avisos_tela import AVISO_LEGAL, SEM_DADO

REGIOES_NA_TELA = ["South (Tarim)", "North (Junggar)"]
FONTE_TEMPERATURA_TELA = ("ERA5-Land reanalysis (Copernicus Climate Change Service / ECMWF), daily 2 m "
                          "temperature, local day (UTC+6), via Open-Meteo")
ATRIBUICAO_OPEN_METEO = "[Weather data by Open-Meteo.com](https://open-meteo.com/)"  # exigida pela licença
# Regra das células de planície (01/12/2026). Os números repetem RAIO_CELULAS_KM e TOLERANCIA_ALTITUDE_M de
# xinjiang/pontos_algodao_xinjiang.py: a tela não importa do script; mudar lá, mudar aqui.
METODO_PONTO_TELA = ("Each point = average of the ERA5-Land grid cells (0.1°) within 15 km of the city whose mean "
                     "altitude is within 100 m of the city's, so foothill cells stay out")


def pontos_em_texto(temperatura: pd.DataFrame, regiao: str) -> str:
    # Os pontos vêm do próprio arquivo: a tela não depende da lista do script de atualização.
    return ", ".join(sorted(temperatura.loc[temperatura["regiao"] == regiao, "cidade"].unique()))


def outros_anos_em_texto(anos: list[int], com_linha: list[int]) -> str:
    outros = sorted(a for a in anos if a not in com_linha)
    if not outros:
        return ""
    # Intervalo só quando não há buraco; com anos do meio selecionados, "2018–2024" mentiria.
    seguidos = outros == list(range(outros[0], outros[-1] + 1))
    texto = f"{outros[0]}–{outros[-1]}" if seguidos and len(outros) > 2 else ", ".join(map(str, outros))
    return f" Thin gray lines: the other years ({texto})."


def rodape_temperatura(temperatura: pd.DataFrame, fontes_extras: list[str] | None = None) -> str:
    com_valor = temperatura[temperatura["tmin_c"].notna() & temperatura["tmax_c"].notna()]
    ultimo = f"{com_valor['data'].max():%Y-%m-%d}" if not com_valor.empty else SEM_DADO
    coleta = f"{temperatura['data_coleta'].max():%Y-%m-%d}" if temperatura["data_coleta"].notna().any() else SEM_DADO
    pontos = "; ".join(f"{regiao}: {pontos_em_texto(temperatura, regiao)}" for regiao in REGIOES_NA_TELA)
    return "  \n".join([
        f"Source: {FONTE_TEMPERATURA_TELA}. {ATRIBUICAO_OPEN_METEO}. {METODO_PONTO_TELA}.",
        *(fontes_extras or []),
        f"Regional value: simple average of the points, no weights ({pontos}). "
        f"A day with any point missing is left blank.",
        f"Latest day available: {ultimo}. Collected: {coleta}. The source gives no publication date per day.",
        AVISO_LEGAL,
    ])
