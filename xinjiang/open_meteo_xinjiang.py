"""Open-Meteo (Historical Weather API): Tmin e Tmax diárias por ponto, no dia local de Xinjiang.

Usado pelo teste de acesso (`testar_acesso_open_meteo`) e pelo script de atualização
(`atualizar_open_meteo_xinjiang`). Sem chave: a API gratuita é só para uso não comercial; aqui é uso de
estudo, com acesso só do Rocco e do sales (decisão de 25/11/2026, ver xinjiang/README.md).
"""

import time
from datetime import date

import requests

URL_ARQUIVO_OPEN_METEO = "https://archive-api.open-meteo.com/v1/archive"
# Nomes conferidos em 24/11/2026: a API aceita "era5" e "era5_land" e devolve HTTP 400 para nome inválido.
MODELOS_OPEN_METEO = ["era5", "era5_land"]
MODELO_TEMPERATURA_XINJIANG = "era5_land"  # grade de 0,1°: separa o oásis irrigado do deserto em volta
FONTE_TEMPERATURA_XINJIANG = "Open-Meteo ERA5-Land"
# Dia local de Xinjiang (UTC+6), não o de Pequim (UTC+8): a mínima acontece perto do nascer do sol, e o
# corte do dia em outro fuso poderia jogar a mínima para o dia errado.
FUSO_XINJIANG = "Asia/Urumqi"
ESPERA_LIMITE_OPEN_METEO_S = 65  # o limite é por minuto: 65 s garante que o minuto virou
TENTATIVAS_LIMITE_OPEN_METEO = 3
# Metade da grade de 0,1° do ERA5-Land: mais longe que isso, a resposta é de outra célula.
DISTANCIA_MAXIMA_CENTRO_CELULA_GRAUS = 0.05


class OpenMeteoNaoRespondeu(Exception):
    pass


class OpenMeteoFormatoInesperado(Exception):
    pass


def baixar_tmin_tmax_open_meteo(latitude: float, longitude: float, modelo: str, inicio: date,
                                fim: date, timeout_s: float = 60, fuso: str = FUSO_XINJIANG) -> tuple[dict, float]:
    # `fuso` muda só na conferência contra a NOAA GSOD, cujo dia vai de 0 a 24 h UTC: os dois lados têm de
    # cortar o dia no mesmo lugar. O arquivo do app usa sempre o dia local.
    parametros = {
        "latitude": latitude, "longitude": longitude,
        "start_date": inicio.isoformat(), "end_date": fim.isoformat(),
        "daily": "temperature_2m_max,temperature_2m_min",
        "timezone": fuso, "models": modelo,
    }
    comeco = time.monotonic()
    corpo = pedir_open_meteo(parametros, timeout_s)
    segundos = time.monotonic() - comeco
    if not isinstance(corpo, dict):
        raise OpenMeteoFormatoInesperado(f"esperava um objeto JSON, veio {type(corpo).__name__}")
    conferir_formato_open_meteo(corpo)
    return corpo, segundos


def baixar_tmin_tmax_celulas_open_meteo(celulas: list[tuple[float, float]], modelo: str, inicio: date, fim: date,
                                        timeout_s: float = 60) -> list[dict]:
    """Um pedido para várias células (centros da grade, `(latitude, longitude)`), no dia local. Uma resposta por
    célula, na ordem pedida. Erro se alguma resposta vier de outra célula (a API devolve a célula mais perto da
    coordenada pedida: se duas caíssem na mesma, a média contaria a mesma célula duas vezes)."""
    parametros = {
        "latitude": ",".join(str(lat) for lat, _ in celulas), "longitude": ",".join(str(lon) for _, lon in celulas),
        "start_date": inicio.isoformat(), "end_date": fim.isoformat(),
        "daily": "temperature_2m_max,temperature_2m_min", "timezone": FUSO_XINJIANG, "models": modelo,
    }
    corpo = pedir_open_meteo(parametros, timeout_s)
    # Com um local só a API devolve um objeto; com vários, uma lista (teste de 01/12/2026).
    corpos = [corpo] if isinstance(corpo, dict) else corpo
    if not isinstance(corpos, list) or len(corpos) != len(celulas):
        raise OpenMeteoFormatoInesperado(f"esperava {len(celulas)} respostas, veio {type(corpo).__name__}")
    for (latitude, longitude), resposta in zip(celulas, corpos):
        conferir_formato_open_meteo(resposta)
        if (abs(resposta.get("latitude", 999) - latitude) > DISTANCIA_MAXIMA_CENTRO_CELULA_GRAUS
                or abs(resposta.get("longitude", 999) - longitude) > DISTANCIA_MAXIMA_CENTRO_CELULA_GRAUS):
            raise OpenMeteoFormatoInesperado(f"pedi a célula ({latitude}, {longitude}) e veio "
                                             f"({resposta.get('latitude')}, {resposta.get('longitude')})")
    return corpos


def pedir_open_meteo(parametros: dict, timeout_s: float) -> dict | list:
    """Pedido ao arquivo histórico, com espera no limite por minuto. Usado pela temperatura e pela neve."""
    # HTTP 429 = limite por minuto da API gratuita (cada local conta, e série longa conta como vários pedidos).
    # Espera o minuto virar e tenta de novo; depois de TENTATIVAS_LIMITE_OPEN_METEO, desiste com erro.
    for tentativa in range(TENTATIVAS_LIMITE_OPEN_METEO + 1):
        try:
            resposta = requests.get(URL_ARQUIVO_OPEN_METEO, params=parametros, timeout=timeout_s)
        except requests.RequestException as erro:
            raise OpenMeteoNaoRespondeu(f"{type(erro).__name__}: {erro}") from erro
        if resposta.status_code != 429 or tentativa == TENTATIVAS_LIMITE_OPEN_METEO:
            break
        print(f"  Open-Meteo: limite por minuto (HTTP 429), esperando {ESPERA_LIMITE_OPEN_METEO_S} s...", flush=True)
        time.sleep(ESPERA_LIMITE_OPEN_METEO_S)
    if resposta.status_code != 200:
        raise OpenMeteoNaoRespondeu(f"HTTP {resposta.status_code}: {resposta.text[:200]}")
    try:
        return resposta.json()
    except ValueError as erro:
        raise OpenMeteoFormatoInesperado(f"resposta não é JSON: {erro}") from erro


def conferir_formato_open_meteo(corpo: dict) -> None:
    try:
        diario = corpo["daily"]
        dias, tmax, tmin = diario["time"], diario["temperature_2m_max"], diario["temperature_2m_min"]
        unidades = corpo["daily_units"]
    except (KeyError, TypeError) as erro:
        raise OpenMeteoFormatoInesperado(f"resposta sem daily/time/max/min: {erro}") from erro
    if not (len(dias) == len(tmax) == len(tmin)):
        raise OpenMeteoFormatoInesperado("listas de dia, máxima e mínima com tamanhos diferentes")
    # Se a API um dia mudar a unidade padrão, as contas (base 10 °C, geada, calor) ficariam erradas em silêncio.
    for variavel in ("temperature_2m_max", "temperature_2m_min"):
        if unidades.get(variavel) != "°C":
            raise OpenMeteoFormatoInesperado(f"{variavel} em {unidades.get(variavel)!r}, esperado °C")


def ultimo_dia_com_valor(corpo: dict) -> tuple[str, float, float] | None:
    diario = corpo["daily"]
    for dia, tmax, tmin in reversed(list(zip(diario["time"], diario["temperature_2m_max"],
                                             diario["temperature_2m_min"]))):
        if tmax is not None and tmin is not None:
            return dia, tmax, tmin
    return None


def extrair_dias_open_meteo(corpo: dict) -> list[dict]:
    """Uma linha por dia, até o último dia com Tmin e Tmax. Os dias finais ainda sem valor (o ERA5-Land sai
    com ~6 dias de atraso) ficam de fora; um dia sem valor no meio da série fica, vazio, para não sumir."""
    conferir_formato_open_meteo(corpo)
    diario = corpo["daily"]
    linhas = [{"data": dia, "tmin_c": tmin, "tmax_c": tmax}
              for dia, tmin, tmax in zip(diario["time"], diario["temperature_2m_min"],
                                         diario["temperature_2m_max"])]
    while linhas and (linhas[-1]["tmin_c"] is None or linhas[-1]["tmax_c"] is None):
        linhas.pop()
    return linhas
