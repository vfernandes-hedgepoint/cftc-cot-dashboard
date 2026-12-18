"""Atualiza data/processed/china_reserve/futuros_algodao_czce_diario.csv: os contratos de algodão (CF) da Bolsa de Mercadorias de
Zhengzhou (CZCE) em cada dia de pregão da reserva, para comparar o preço do leilão com o mercado. Roda sem
interação. Não precisa de chave.

Lê só o arquivo diário estático (FutureDataDaily.txt), um pedido por dia, com pausa: as páginas HTML da CZCE têm
desafio contra robôs, que não contornamos (ver `china_reserve/testar_acesso_czce.py`). Os dias vêm do arquivo de
vendas da reserva; só pede os que ainda faltam no arquivo.

Da raiz do projeto:
    python -m china_reserve.atualizar_czce_algodao            # só baixa e mostra
    python -m china_reserve.atualizar_czce_algodao --gravar   # grava, se passar pela trava

Código 1 se a CZCE não responder, o robots.txt proibir, o formato mudar ou a trava recusar.
"""

import argparse
import sys
import time
from datetime import date

import pandas as pd

from china_reserve.testar_acesso_czce import (PAUSA_ENTRE_PEDIDOS_CZCE_S, URL_FUTUROS_DIARIO_CZCE, CzceFormatoInesperado,
                                            CzceNaoRespondeu, baixar_futuros_diario_czce, conferir_robots_czce,
                                            ler_algodao_futuros_czce)
from china_reserve.arquivo_mercado_reserva import (COLUNAS_FUTUROS_CZCE, gravar_futuros_czce, ler_futuros_czce,
                                                     padronizar_futuros_czce)
from china_reserve.arquivo_reserva_algodao import ler_vendas_reserva

FONTE_CZCE = "Zhengzhou Commodity Exchange (郑州商品交易所, czce.com.cn), daily futures data (FutureDataDaily.txt)"


def dias_que_faltam(dias_pregao: list[date], futuros: pd.DataFrame | None) -> list[date]:
    ja_lidos = set() if futuros is None else set(futuros["data_pregao"].dt.date)
    return sorted(set(dias_pregao) - ja_lidos)


def linhas_czce_do_dia(texto: str, dia: date, data_coleta: date) -> list[dict]:
    return [{"data_pregao": pd.Timestamp(dia), "contrato": c["contrato"], "ajuste_yuan_t": c["ajuste_yuan_t"],
             "fechamento_yuan_t": c["fechamento_yuan_t"], "volume_lotes": c["volume_lotes"],
             "posicao_aberta_lotes": c["posicao_aberta_lotes"], "link": URL_FUTUROS_DIARIO_CZCE.format(dia=dia),
             "fonte": FONTE_CZCE, "data_coleta": pd.Timestamp(data_coleta)}
            for c in ler_algodao_futuros_czce(texto, dia)]


def juntar_futuros_czce(atual: pd.DataFrame | None, novas: list[dict]) -> pd.DataFrame:
    """O novo nunca apaga o que já existe: um dia já lido fica como está (o ajuste de um pregão fechado não muda)."""
    novo = pd.DataFrame(novas, columns=COLUNAS_FUTUROS_CZCE)
    if atual is None or atual.empty:
        return padronizar_futuros_czce(novo)
    if novo.empty:
        return atual
    novo = novo[~novo["data_pregao"].isin(atual["data_pregao"])]
    return padronizar_futuros_czce(pd.concat([atual, novo], ignore_index=True))


def trava_futuros_czce(atual: pd.DataFrame | None, juntado: pd.DataFrame) -> str | None:
    """Motivo para não gravar, ou None. Nunca grava arquivo com menos linhas ou com contrato repetido no dia."""
    if atual is not None and len(juntado) < len(atual):
        return f"o arquivo novo tem {len(juntado)} linhas, menos que as {len(atual)} atuais"
    if juntado.duplicated(["data_pregao", "contrato"]).any():
        return "contrato repetido no mesmo dia"
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gravar", action="store_true", help="grava o arquivo (sem isto, só mostra)")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # console do Windows em cp1252 não imprime chinês

    vendas = ler_vendas_reserva()
    if vendas is None or vendas.empty:
        print("Sem arquivo de vendas da reserva: não há dias para pedir.")
        return 1
    atual = ler_futuros_czce()
    faltam = dias_que_faltam(sorted(set(vendas["data_pregao"].dt.date)), atual)
    print(f"{len(faltam)} dias de pregão da reserva sem dado da CZCE")
    hoje = date.today()
    novas, sem_pregao = [], []
    try:
        crawl_delay, _ = conferir_robots_czce()
        pausa = max(PAUSA_ENTRE_PEDIDOS_CZCE_S, crawl_delay or 0.0)
        for dia in faltam:
            time.sleep(pausa)
            texto, _ = baixar_futuros_diario_czce(dia)
            if texto is None:
                # Dia de pregão da reserva sem pregão na bolsa (ex.: domingo de 调休): fica sem dado, nunca estimado.
                sem_pregao.append(dia)
                continue
            novas.extend(linhas_czce_do_dia(texto, dia, hoje))
    except (CzceNaoRespondeu, CzceFormatoInesperado) as motivo:
        print(f"CZCE falhou: {motivo}")
        return 1

    if sem_pregao:
        print(f"Sem pregão na CZCE (404) em: {', '.join(f'{d:%d/%m/%Y}' for d in sem_pregao)}")
    juntado = juntar_futuros_czce(atual, novas)
    motivo = trava_futuros_czce(atual, juntado)
    if motivo:
        print(f"Não gravado: {motivo}")
        return 1
    print(f"{len(novas)} linhas novas; arquivo com {len(juntado)} linhas, "
          f"{juntado['data_pregao'].nunique()} dias")
    if args.gravar and novas:
        gravar_futuros_czce(juntado)
        print("Gravado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
