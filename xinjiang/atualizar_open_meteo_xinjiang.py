"""Atualiza data/processed/xinjiang/temperatura_xinjiang_diaria.csv: Tmin e Tmax diárias (Open-Meteo, ERA5-Land) nos
6 pontos algodoeiros de Xinjiang, desde 01/01/2018, no dia local (Asia/Urumqi). Cada ponto é a média das
células de planície em volta da cidade (regra em xinjiang/pontos_algodao_xinjiang.py).
Roda sem interação (GitHub Actions). Não precisa de chave. Leva uns 6 minutos: espera 1 minuto entre cidades.

Da raiz do projeto:
    python -m xinjiang.atualizar_open_meteo_xinjiang            # só baixa e mostra
    python -m xinjiang.atualizar_open_meteo_xinjiang --gravar   # grava, se não ficar pior que o atual

Sai com código 1 (sem gravar nada) se qualquer ponto falhar, mudar de formato ou vier sem dia com valor.
"""

import argparse
import sys
import time
from datetime import date

import pandas as pd

from xinjiang.open_meteo_xinjiang import (FONTE_TEMPERATURA_XINJIANG, MODELO_TEMPERATURA_XINJIANG,
                                             URL_ARQUIVO_OPEN_METEO, OpenMeteoFormatoInesperado,
                                             OpenMeteoNaoRespondeu, baixar_tmin_tmax_celulas_open_meteo,
                                             extrair_dias_open_meteo)
from xinjiang.pontos_algodao_xinjiang import PONTOS_ALGODAO_XINJIANG, celulas_planicie
from xinjiang.analise_temperatura_xinjiang import (anos_referencia_padrao, indicadores_por_regiao,
                                                           indicadores_safra_varios_anos, media_referencia)
from xinjiang.arquivo_temperatura_xinjiang import (CAMINHO_TEMPERATURA_XINJIANG,
                                                           contar_dias_com_valor_por_ponto,
                                                           gravar_temperatura_xinjiang, ler_temperatura_xinjiang,
                                                           padronizar_temperatura_xinjiang,
                                                           ultimo_dia_com_valor_por_ponto)

INICIO_SERIE_XINJIANG = date(2018, 1, 1)  # cobre a opção de referência 2018-2025 (mesmo período da GLAM)
# Um pedido por cidade, com 3 a 8 células de ~3.200 dias cada. A API gratuita conta cada célula, e série longa
# conta como vários pedidos: duas cidades no mesmo minuto batiam no limite (HTTP 429, 01/12/2026).
PAUSA_ENTRE_PEDIDOS_OPEN_METEO_S = 61.0
TIMEOUT_PEDIDO_LONGO_S = 180
CASAS_DECIMAIS_MEDIA = 2


def coletar_temperatura_xinjiang(fim: date, data_coleta: date,
                                 pausa_s: float = PAUSA_ENTRE_PEDIDOS_OPEN_METEO_S) -> pd.DataFrame:
    """Rebaixa a série inteira de cada ponto: o ERA5T dos meses recentes é revisado, e o arquivo deve
    trazer a versão atual, não a primeira que vimos."""
    partes = []
    for numero, (regiao, prefeitura, cidade, latitude, longitude, _) in enumerate(PONTOS_ALGODAO_XINJIANG):
        if numero:
            time.sleep(pausa_s)
        celulas = celulas_planicie(cidade)
        comeco = time.monotonic()
        corpos = baixar_tmin_tmax_celulas_open_meteo(celulas, MODELO_TEMPERATURA_XINJIANG, INICIO_SERIE_XINJIANG,
                                                     fim, TIMEOUT_PEDIDO_LONGO_S)
        segundos = time.monotonic() - comeco
        ponto = media_das_celulas([pd.DataFrame(extrair_dias_open_meteo(corpo)) for corpo in corpos])
        if ponto.empty:
            raise OpenMeteoFormatoInesperado(f"{cidade}: nenhum dia com valor")
        # latitude/longitude continuam as da cidade: é o ponto que o mapa mostra; as células ficam no código.
        ponto["regiao"], ponto["prefeitura"], ponto["cidade"] = regiao, prefeitura, cidade
        ponto["latitude"], ponto["longitude"] = latitude, longitude
        ponto["fonte"], ponto["modelo"] = FONTE_TEMPERATURA_XINJIANG, MODELO_TEMPERATURA_XINJIANG
        ponto["url_fonte"], ponto["data_coleta"] = URL_ARQUIVO_OPEN_METEO, pd.Timestamp(data_coleta)
        partes.append(ponto)
        print(f"  {cidade}: {len(celulas)} células, {len(ponto)} dias, até {ponto['data'].iloc[-1]} "
              f"({segundos:.1f} s)", flush=True)
    return padronizar_temperatura_xinjiang(pd.concat(partes, ignore_index=True))


def media_das_celulas(celulas: list[pd.DataFrame]) -> pd.DataFrame:
    """Média diária das células (cada uma com data, tmin_c, tmax_c). O dia só tem valor se todas as células
    tiverem: a média de parte delas seria outro ponto, e o dia não seria comparável com os outros. Os dias finais
    ainda sem valor saem, como em `extrair_dias_open_meteo`."""
    vazio = pd.DataFrame(columns=["data", "tmin_c", "tmax_c"])
    if not celulas or any(c.empty for c in celulas):
        return vazio
    juntas = pd.concat([c[["data", "tmin_c", "tmax_c"]] for c in celulas], ignore_index=True)
    juntas[["tmin_c", "tmax_c"]] = juntas[["tmin_c", "tmax_c"]].astype(float)
    por_dia = juntas.groupby("data")[["tmin_c", "tmax_c"]]
    media = por_dia.mean().round(CASAS_DECIMAIS_MEDIA).where(por_dia.count() == len(celulas))
    media = media.sort_index().reset_index()
    com_valor = media["tmin_c"].notna() & media["tmax_c"].notna()
    if not com_valor.any():
        return vazio
    return media.loc[:com_valor[com_valor].index[-1]].reset_index(drop=True)


def motivo_para_nao_gravar(nova: pd.DataFrame, atual: pd.DataFrame | None) -> str | None:
    """Nunca grava arquivo pior que o atual: ponto a menos, menos dias com valor ou último dia mais antigo."""
    if atual is None or atual.empty:
        return None
    dias_nova, dias_atual = contar_dias_com_valor_por_ponto(nova), contar_dias_com_valor_por_ponto(atual)
    ultimo_nova, ultimo_atual = ultimo_dia_com_valor_por_ponto(nova), ultimo_dia_com_valor_por_ponto(atual)
    for cidade in dias_atual.index:
        if cidade not in dias_nova.index:
            return f"o ponto {cidade} sumiu da série nova"
        if dias_nova[cidade] < dias_atual[cidade]:
            return f"{cidade}: a série nova tem {dias_nova[cidade]} dias com valor e o arquivo atual tem {dias_atual[cidade]}"
        if ultimo_nova[cidade] < ultimo_atual[cidade]:
            return (f"{cidade}: a série nova termina em {ultimo_nova[cidade]:%d/%m/%Y} e o arquivo atual em "
                    f"{ultimo_atual[cidade]:%d/%m/%Y}")
    return None


def imprimir_resumo_xinjiang(temperatura: pd.DataFrame, hoje: date) -> None:
    dias = contar_dias_com_valor_por_ponto(temperatura)
    ultimo = ultimo_dia_com_valor_por_ponto(temperatura)
    print(f"\n{len(temperatura)} linhas; por ponto: dias com valor e último dia")
    for cidade in dias.index:
        print(f"  {cidade:8} {dias[cidade]:5} dias, até {ultimo[cidade]:%d/%m/%Y}")

    # Ano comparado: o da última safra que já começou; referência padrão: os 5 anos antes dele.
    ano = hoje.year if hoje >= date(hoje.year, 4, 1) else hoje.year - 1
    anos_ref = anos_referencia_padrao(ano)
    regiao = indicadores_por_regiao(indicadores_safra_varios_anos(temperatura, [*anos_ref, ano]))
    referencia = media_referencia(regiao, anos_ref).set_index(["regiao", "dia_safra"])
    atual = regiao[(regiao["ano"] == ano) & regiao["gdd_acumulado"].notna()]
    colunas = ["gdd_acumulado", "dias_geada_primavera", "dias_geada_outono", "dias_calor"]
    print(f"\nSafra {ano} no último dia com valor, contra a média {anos_ref[0]}-{anos_ref[-1]} "
          f"(dias = média de dias por ponto)")
    for nome_regiao, linhas in atual.groupby("regiao"):
        linha = linhas.iloc[-1]
        ref = referencia.loc[(nome_regiao, linha["dia_safra"])]
        valores = " | ".join(f"{c} {linha[c]:.1f} (média {ref[c]:.1f})" for c in colunas)
        print(f"  {nome_regiao:13} {linha['data']:%d/%m}: {valores}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gravar", action="store_true", help=f"grava em {CAMINHO_TEMPERATURA_XINJIANG}")
    argumentos = parser.parse_args()

    hoje = date.today()
    print(f"Open-Meteo ({MODELO_TEMPERATURA_XINJIANG}): {len(PONTOS_ALGODAO_XINJIANG)} pontos, "
          f"{INICIO_SERIE_XINJIANG:%d/%m/%Y} a {hoje:%d/%m/%Y}...", flush=True)
    try:
        temperatura = coletar_temperatura_xinjiang(hoje, hoje)
    except (OpenMeteoNaoRespondeu, OpenMeteoFormatoInesperado) as erro:
        print(f"ERRO, nada gravado: {erro}", file=sys.stderr)
        return 1
    imprimir_resumo_xinjiang(temperatura, hoje)

    if not argumentos.gravar:
        print("\nSem --gravar: nada foi gravado.")
        return 0
    motivo = motivo_para_nao_gravar(temperatura, ler_temperatura_xinjiang())
    if motivo:
        print(f"ERRO, nada gravado: {motivo}.", file=sys.stderr)
        return 1
    gravar_temperatura_xinjiang(temperatura)
    print(f"\nGravado: {CAMINHO_TEMPERATURA_XINJIANG}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
