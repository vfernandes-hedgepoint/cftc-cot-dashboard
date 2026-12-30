"""Open-Meteo (Historical Weather API): profundidade de neve horária do ERA5-Land nas cabeceiras dos rios de
Xinjiang, e a média do dia local.

Usado pelo script de atualização (`atualizar_open_meteo_neve_xinjiang`). Sem chave: API gratuita, uso de estudo
(mesma decisão da temperatura, xinjiang/README.md).

`snow_depth` horário é a variável documentada do ERA5-Land (open-meteo.com/en/docs/historical-weather-api). Os
nomes diários `snow_depth_max/mean/min` também respondem (teste de 07/12/2026), mas não estão na documentação:
por isso pedimos o horário e fazemos a média aqui.
"""

import time
from datetime import date

import pandas as pd

from xinjiang.open_meteo_xinjiang import (DISTANCIA_MAXIMA_CENTRO_CELULA_GRAUS, FUSO_XINJIANG,
                                             OpenMeteoFormatoInesperado, pedir_open_meteo)

MODELO_NEVE_XINJIANG = "era5_land"  # o ERA5 (0,25°) não traz profundidade de neve no Open-Meteo (só null)
FONTE_NEVE_XINJIANG = "Open-Meteo ERA5-Land"
VARIAVEL_NEVE_HORARIA = "snow_depth"
UNIDADE_NEVE_HORARIA = "m"
HORAS_POR_DIA = 24  # Asia/Urumqi não tem horário de verão: todo dia local tem 24 horas
CENTIMETROS_POR_METRO = 100
CASAS_DECIMAIS_NEVE_CM = 1  # a fonte dá metros com 2 casas: 1 casa em cm guarda a precisão da média de 24 h


def baixar_neve_open_meteo(pontos: list[tuple[float, float]], inicio: date, fim: date,
                           timeout_s: float = 180) -> tuple[list[dict], float]:
    """Um pedido para vários pontos (`(latitude, longitude)` do centro da célula). Uma resposta por ponto, na
    ordem pedida. Erro se alguma resposta vier de outra célula ou com outra unidade."""
    parametros = {
        "latitude": ",".join(str(lat) for lat, _ in pontos), "longitude": ",".join(str(lon) for _, lon in pontos),
        # Sem correção de relevo: `elevation` volta a altitude média da célula, a que vale para a neve da célula.
        "elevation": ",".join(["nan"] * len(pontos)),
        "start_date": inicio.isoformat(), "end_date": fim.isoformat(),
        "hourly": VARIAVEL_NEVE_HORARIA, "timezone": FUSO_XINJIANG, "models": MODELO_NEVE_XINJIANG,
    }
    comeco = time.monotonic()
    corpo = pedir_open_meteo(parametros, timeout_s)
    segundos = time.monotonic() - comeco
    # Com um local só a API devolve um objeto; com vários, uma lista (teste de 01/12/2026).
    corpos = [corpo] if isinstance(corpo, dict) else corpo
    if not isinstance(corpos, list) or len(corpos) != len(pontos):
        raise OpenMeteoFormatoInesperado(f"esperava {len(pontos)} respostas, veio {type(corpo).__name__}")
    for (latitude, longitude), resposta in zip(pontos, corpos):
        conferir_formato_neve(resposta)
        if (abs(resposta.get("latitude", 999) - latitude) > DISTANCIA_MAXIMA_CENTRO_CELULA_GRAUS
                or abs(resposta.get("longitude", 999) - longitude) > DISTANCIA_MAXIMA_CENTRO_CELULA_GRAUS):
            raise OpenMeteoFormatoInesperado(f"pedi a célula ({latitude}, {longitude}) e veio "
                                             f"({resposta.get('latitude')}, {resposta.get('longitude')})")
    return corpos, segundos


def conferir_formato_neve(corpo: dict) -> None:
    try:
        horas, valores = corpo["hourly"]["time"], corpo["hourly"][VARIAVEL_NEVE_HORARIA]
        unidade = corpo["hourly_units"][VARIAVEL_NEVE_HORARIA]
    except (KeyError, TypeError) as erro:
        raise OpenMeteoFormatoInesperado(f"resposta sem hourly/time/{VARIAVEL_NEVE_HORARIA}: {erro}") from erro
    if len(horas) != len(valores):
        raise OpenMeteoFormatoInesperado("listas de hora e de neve com tamanhos diferentes")
    # Se a API um dia mudar a unidade, a conversão para cm ficaria errada em silêncio.
    if unidade != UNIDADE_NEVE_HORARIA:
        raise OpenMeteoFormatoInesperado(f"{VARIAVEL_NEVE_HORARIA} em {unidade!r}, esperado {UNIDADE_NEVE_HORARIA!r}")


def extrair_neve_diaria(corpo: dict) -> pd.DataFrame:
    """Uma linha por dia local: média das 24 horas, em cm. Dia com alguma hora vazia fica vazio (a média de
    menos horas seria outro número). Os dias finais vazios (o ERA5-Land sai com ~6 dias de atraso) saem; um dia
    vazio no meio da série fica, para não sumir."""
    conferir_formato_neve(corpo)
    horas = pd.DataFrame({"hora": pd.to_datetime(corpo["hourly"]["time"]),
                          "neve_m": pd.to_numeric(pd.Series(corpo["hourly"][VARIAVEL_NEVE_HORARIA]),
                                                  errors="coerce").astype(float)})
    por_dia = horas.groupby(horas["hora"].dt.normalize())["neve_m"]
    media = por_dia.mean().where((por_dia.count() == HORAS_POR_DIA) & (por_dia.size() == HORAS_POR_DIA))
    diaria = (media * CENTIMETROS_POR_METRO).round(CASAS_DECIMAIS_NEVE_CM).rename("neve_cm").rename_axis("data")
    diaria = diaria.reset_index()
    com_valor = diaria["neve_cm"].notna()
    if not com_valor.any():
        return diaria.iloc[0:0]
    return diaria.loc[:com_valor[com_valor].index[-1]].reset_index(drop=True)
