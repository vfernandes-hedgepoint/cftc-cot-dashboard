"""Atualiza data/processed/xinjiang/neve_cabeceiras_xinjiang_diaria.csv: profundidade de neve diária (Open-Meteo,
ERA5-Land, média das 24 horas do dia local) nas cabeceiras de 9 rios que irrigam o algodão de Xinjiang, desde
01/10/2017 (o inverno que alimenta a safra de 2018). Pontos em xinjiang/pontos_neve_xinjiang.py.
Roda sem interação (GitHub Actions). Não precisa de chave. Leva uns 2 a 3 minutos: espera 1 minuto entre lotes (2 min 15 s em 07/12/2026).

Da raiz do projeto:
    python -m xinjiang.atualizar_open_meteo_neve_xinjiang            # só baixa e mostra
    python -m xinjiang.atualizar_open_meteo_neve_xinjiang --gravar   # grava, se não ficar pior que o atual

Sai com código 1 (sem gravar nada) se qualquer ponto falhar, mudar de formato ou vier sem dia com valor.
"""

import argparse
import sys
import time
from datetime import date

import pandas as pd

from xinjiang.open_meteo_neve_xinjiang import (FONTE_NEVE_XINJIANG, MODELO_NEVE_XINJIANG,
                                                  baixar_neve_open_meteo, extrair_neve_diaria)
from xinjiang.open_meteo_xinjiang import (URL_ARQUIVO_OPEN_METEO, OpenMeteoFormatoInesperado,
                                             OpenMeteoNaoRespondeu)
from xinjiang.pontos_neve_xinjiang import PONTOS_NEVE_XINJIANG
from xinjiang.arquivo_neve_xinjiang import (CAMINHO_NEVE_XINJIANG, contar_dias_com_valor_por_rio,
                                                    gravar_neve_xinjiang, ler_neve_xinjiang,
                                                    padronizar_neve_xinjiang, ultimo_dia_com_valor_por_rio)

INICIO_SERIE_NEVE = date(2017, 10, 1)  # inverno 2017/18: com ele, a média de 5 invernos cobre a safra de 2023
# Série horária longa conta como vários pedidos na API gratuita: 3 pontos por lote e 1 minuto entre lotes, como
# na temperatura (lá, duas cidades no mesmo minuto bateram no limite, HTTP 429, 01/12/2026).
PONTOS_POR_LOTE = 3
PAUSA_ENTRE_LOTES_S = 61.0


def coletar_neve_xinjiang(fim: date, data_coleta: date, pausa_s: float = PAUSA_ENTRE_LOTES_S) -> pd.DataFrame:
    """Rebaixa a série inteira de cada ponto: o ERA5T dos meses recentes é revisado, e o arquivo deve trazer a
    versão atual, não a primeira que vimos."""
    partes = []
    lotes = [PONTOS_NEVE_XINJIANG[i:i + PONTOS_POR_LOTE] for i in range(0, len(PONTOS_NEVE_XINJIANG), PONTOS_POR_LOTE)]
    for numero, lote in enumerate(lotes):
        if numero:
            time.sleep(pausa_s)
        corpos, segundos = baixar_neve_open_meteo([(p[4], p[5]) for p in lote], INICIO_SERIE_NEVE, fim)
        for (regiao, rio, prefeituras, local, latitude, longitude, _), corpo in zip(lote, corpos):
            ponto = extrair_neve_diaria(corpo)
            if ponto["neve_cm"].notna().sum() == 0:
                raise OpenMeteoFormatoInesperado(f"{rio}: nenhum dia com valor")
            ponto["regiao"], ponto["rio"], ponto["prefeituras"], ponto["local"] = regiao, rio, prefeituras, local
            ponto["latitude"], ponto["longitude"] = latitude, longitude
            ponto["altitude_celula_m"] = corpo.get("elevation")
            ponto["fonte"], ponto["modelo"] = FONTE_NEVE_XINJIANG, MODELO_NEVE_XINJIANG
            ponto["url_fonte"], ponto["data_coleta"] = URL_ARQUIVO_OPEN_METEO, pd.Timestamp(data_coleta)
            partes.append(ponto)
            print(f"  {rio}: {len(ponto)} dias, até {ponto['data'].iloc[-1]:%Y-%m-%d}", flush=True)
        print(f"  (lote {numero + 1}/{len(lotes)}: {segundos:.1f} s)", flush=True)
    return padronizar_neve_xinjiang(pd.concat(partes, ignore_index=True))


def motivo_para_nao_gravar(nova: pd.DataFrame, atual: pd.DataFrame | None) -> str | None:
    """Nunca grava arquivo pior que o atual: rio a menos, menos dias com valor ou último dia mais antigo."""
    if atual is None or atual.empty:
        return None
    dias_nova, dias_atual = contar_dias_com_valor_por_rio(nova), contar_dias_com_valor_por_rio(atual)
    ultimo_nova, ultimo_atual = ultimo_dia_com_valor_por_rio(nova), ultimo_dia_com_valor_por_rio(atual)
    for rio in dias_atual.index:
        if rio not in dias_nova.index:
            return f"o rio {rio} sumiu da série nova"
        if dias_nova[rio] < dias_atual[rio]:
            return f"{rio}: a série nova tem {dias_nova[rio]} dias com valor e o arquivo atual tem {dias_atual[rio]}"
        if ultimo_nova[rio] < ultimo_atual[rio]:
            return (f"{rio}: a série nova termina em {ultimo_nova[rio]:%d/%m/%Y} e o arquivo atual em "
                    f"{ultimo_atual[rio]:%d/%m/%Y}")
    return None


def imprimir_resumo_neve(neve: pd.DataFrame) -> None:
    dias, ultimo = contar_dias_com_valor_por_rio(neve), ultimo_dia_com_valor_por_rio(neve)
    print(f"\n{len(neve)} linhas; por rio: dias com valor, último dia e a neve nele (cm)")
    for rio in dias.index:
        do_rio = neve[(neve["rio"] == rio) & (neve["data"] == ultimo[rio])]
        print(f"  {rio:20} {dias[rio]:5} dias, até {ultimo[rio]:%d/%m/%Y}: {do_rio['neve_cm'].iloc[0]:.1f} cm")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gravar", action="store_true", help=f"grava em {CAMINHO_NEVE_XINJIANG}")
    argumentos = parser.parse_args()

    hoje = date.today()
    print(f"Open-Meteo ({MODELO_NEVE_XINJIANG}): {len(PONTOS_NEVE_XINJIANG)} pontos de neve, "
          f"{INICIO_SERIE_NEVE:%d/%m/%Y} a {hoje:%d/%m/%Y}...", flush=True)
    try:
        neve = coletar_neve_xinjiang(hoje, hoje)
    except (OpenMeteoNaoRespondeu, OpenMeteoFormatoInesperado) as erro:
        print(f"ERRO, nada gravado: {erro}", file=sys.stderr)
        return 1
    imprimir_resumo_neve(neve)

    if not argumentos.gravar:
        print("\nSem --gravar: nada foi gravado.")
        return 0
    motivo = motivo_para_nao_gravar(neve, ler_neve_xinjiang())
    if motivo:
        print(f"ERRO, nada gravado: {motivo}.", file=sys.stderr)
        return 1
    gravar_neve_xinjiang(neve)
    print(f"\nGravado: {CAMINHO_NEVE_XINJIANG}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
