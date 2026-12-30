"""Atualiza data/processed/china_reserve/: os resultados diários de venda da reserva chinesa de algodão e os anúncios dos
programas, do CNCE (www.cnce.cn). Roda sem interação. Não precisa de chave.

Os resultados são artigos soltos, sem lista: o script varre os IDs de artigo (news_show.php?articleid=N), um a um,
com pausa entre pedidos. Sem --de/--ate, varre só a janela do programa mais recente segundo os anúncios (ver
`janela_do_programa`), a partir do último ID varrido (data/processed/china_reserve/varredura_cnce_ultimo_articleid.csv).

Da raiz do projeto:
    python -m china_reserve.atualizar_cnce_reserva_algodao                         # só baixa e mostra
    python -m china_reserve.atualizar_cnce_reserva_algodao --gravar                # grava, se passar pela trava
    python -m china_reserve.atualizar_cnce_reserva_algodao --de 317424 --ate 320500 --gravar   # varredura histórica

Código 1 se o site falhar, o robots.txt proibir, um artigo não for lido ou a trava recusar. Falha no meio da
varredura: grava o que já foi lido (se passar pela trava) e o último ID lido, para a rodada seguinte continuar dali
em vez de jogar fora horas de leitura.
"""

import argparse
import sys
import time
from datetime import date

import pandas as pd

from china_reserve.cnce_reserva_algodao import (FONTE_ANUNCIOS_CNCE, FONTE_RESERVA_CNCE, URL_ARTIGO_CNCE, URL_HOME_CNCE,
                                              URL_LISTA_ANUNCIOS_CNCE, CnceFormatoInesperado, CnceNaoRespondeu,
                                              baixar_pagina_cnce, conferir_robots_cnce, e_resultado_de_venda,
                                              ler_anuncios_reserva, ler_artigo_cnce, ler_resultado_venda_reserva,
                                              maior_articleid)
from china_reserve.arquivo_reserva_algodao import (COLUNAS_ANUNCIOS_RESERVA, COLUNAS_VENDAS_RESERVA,
                                                     gravar_anuncios_reserva, gravar_ultimo_articleid_varrido,
                                                     gravar_vendas_reserva, ler_anuncios_reserva_arquivo,
                                                     ler_ultimo_articleid_varrido, ler_vendas_reserva,
                                                     padronizar_anuncios_reserva, padronizar_vendas_reserva)

PAUSA_MINIMA_ENTRE_PEDIDOS_S = 1.0
PAGINAS_LISTA_ANUNCIOS = 8  # 20 por página: volta até jan/2024
# Em 2026, o último pregão (29/09) saiu 103 IDs depois do anúncio de parada (25/09): 1000 dá folga de semanas.
MARGEM_DEPOIS_DA_PARADA = 1000
MAXIMO_IDS_POR_EXECUCAO = 5000
# Os IDs não saem em ordem de publicação (320253 em 25/09, 320238 em 27/09) e um artigo pode estar em branco na
# hora da varredura e ser preenchido depois: cada rodada volta esta janela antes do último ID varrido.
JANELA_PARA_TRAS = 300
# A taxa do dia vem arredondada no texto ("成交率99.25%", às vezes sem casas): folga de meio ponto.
TOLERANCIA_TAXA_PCT = 0.5


def baixar_com_nova_tentativa(url: str, pausa_s: float = PAUSA_MINIMA_ENTRE_PEDIDOS_S) -> str:
    time.sleep(pausa_s)
    try:
        return baixar_pagina_cnce(url)[0]
    except CnceNaoRespondeu:
        time.sleep(10 * pausa_s)  # uma nova tentativa: um ID em milhares não derruba a varredura
        return baixar_pagina_cnce(url)[0]


def baixar_anuncios(data_coleta: date, baixar=baixar_com_nova_tentativa) -> pd.DataFrame:
    anuncios = []
    for pagina in range(PAGINAS_LISTA_ANUNCIOS):
        url = (URL_LISTA_ANUNCIOS_CNCE if pagina == 0
               else f"http://www.cnce.cn/news_more.php?offset={20 * pagina}&newskey=gg")
        anuncios += ler_anuncios_reserva(baixar(url))
    tabela = pd.DataFrame(anuncios, columns=["data", "tipo", "titulo", "link"])
    return padronizar_anuncios_reserva(tabela.assign(fonte=FONTE_ANUNCIOS_CNCE, data_coleta=pd.Timestamp(data_coleta)))


def _articleid_do_link(link: str) -> int:
    return int(link.split("articleid=")[1].split("&")[0])


def janela_do_programa(anuncios: pd.DataFrame, ultimo_varrido: int | None, maior_id_home: int) -> tuple[int, int] | None:
    """(de, até) dos IDs a varrer, ou None fora de programa. Só programas de venda: de compra não há resultado
    diário público para ler (README). Programa com parada conta como lido só quando a varredura passou de
    parada + MARGEM_DEPOIS_DA_PARADA (não basta ter algum pregão no arquivo)."""
    inicios = anuncios[anuncios["tipo"] == "venda"]
    if inicios.empty:
        return None
    id_inicio = _articleid_do_link(inicios.iloc[-1]["link"])
    paradas = anuncios[(anuncios["tipo"] == "parada_venda") & (anuncios["data"] >= inicios.iloc[-1]["data"])]
    ate = maior_id_home
    if not paradas.empty:
        id_fim = _articleid_do_link(paradas.iloc[-1]["link"]) + MARGEM_DEPOIS_DA_PARADA
        if ultimo_varrido is not None and ultimo_varrido >= id_fim:
            return None
        ate = min(ate, id_fim)
    de = id_inicio if ultimo_varrido is None or ultimo_varrido < id_inicio else max(id_inicio, ultimo_varrido - JANELA_PARA_TRAS)
    return (de, ate) if de <= ate else None


def linha_de_pregao(resultado: dict, articleid: int, data_coleta: date) -> dict:
    return {**resultado, "programa": f"{resultado['data_pregao']:%Y} sale", "articleid": articleid,
            "link": URL_ARTIGO_CNCE.format(articleid=articleid), "fonte": FONTE_RESERVA_CNCE,
            "data_coleta": pd.Timestamp(data_coleta)}


def varrer_resultados(de: int, ate: int, data_coleta: date,
                      baixar=baixar_com_nova_tentativa) -> tuple[pd.DataFrame, int | None, str | None]:
    """(pregões lidos, último ID lido, erro ou None). Para no primeiro erro e devolve o que já leu."""
    linhas, ultimo_lido = [], None
    for articleid in range(de, ate + 1):
        try:
            artigo = ler_artigo_cnce(baixar(URL_ARTIGO_CNCE.format(articleid=articleid)))
            if artigo and e_resultado_de_venda(artigo):
                resultado = ler_resultado_venda_reserva(artigo)
                print(f"  {articleid}: {resultado['data_pregao']:%d/%m/%Y} vendido {resultado['vendido_t']:,.1f} t",
                      flush=True)
                linhas.append(linha_de_pregao(resultado, articleid, data_coleta))
        except (CnceNaoRespondeu, CnceFormatoInesperado) as erro:
            return (padronizar_vendas_reserva(pd.DataFrame(linhas, columns=COLUNAS_VENDAS_RESERVA)), ultimo_lido,
                    f"ID {articleid}: {erro}")
        ultimo_lido = articleid
        if (articleid - de) % 250 == 249:
            print(f"  ... ID {articleid} de {ate}", flush=True)
    return padronizar_vendas_reserva(pd.DataFrame(linhas, columns=COLUNAS_VENDAS_RESERVA)), ultimo_lido, None


def juntar_vendas(atual: pd.DataFrame | None, novas: pd.DataFrame) -> pd.DataFrame:
    """O pregão já no arquivo fica como está (a primeira coleta); pregão repetido na varredura, uma vez só."""
    partes = [novas] if atual is None else [atual, novas]
    return padronizar_vendas_reserva(pd.concat(partes, ignore_index=True).drop_duplicates("data_pregao"))


def motivo_para_nao_gravar_reserva(atual: pd.DataFrame | None, novas: pd.DataFrame) -> str | None:
    """Nunca grava arquivo pior nem contraditório (o juntar nunca perde pregão):
    - mesmo pregão com outro número de vendido;
    - vendido maior que o ofertado, ou taxa do dia que não bate com vendido/ofertado (leitura errada);
    - acumulado informado caindo dentro do programa."""
    incoerentes = novas[(novas["vendido_t"] > novas["ofertado_t"] + 1e-6)
                        | ((100 * novas["vendido_t"] / novas["ofertado_t"] - novas["taxa_venda_pct"]).abs()
                           > TOLERANCIA_TAXA_PCT)]
    if not incoerentes.empty:
        return f"pregão de {incoerentes.iloc[0]['data_pregao']:%d/%m/%Y}: vendido, ofertado e taxa não batem"
    todas = novas if atual is None else pd.concat([atual, novas], ignore_index=True)
    por_dia = todas.groupby("data_pregao")["vendido_t"].nunique()
    if (por_dia > 1).any():
        return f"o pregão de {por_dia[por_dia > 1].index[0]:%d/%m/%Y} aparece com dois números de vendido"
    for programa, do_programa in juntar_vendas(atual, novas).groupby("programa"):
        if (do_programa["acumulado_informado_t"].dropna().diff() < 0).any():
            return f"programa {programa}: o acumulado informado cai de um pregão para o seguinte"
    return None


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # títulos em chinês no console cp1252
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gravar", action="store_true")
    parser.add_argument("--de", type=int)
    parser.add_argument("--ate", type=int)
    argumentos = parser.parse_args()
    if (argumentos.de is None) != (argumentos.ate is None):
        parser.error("--de e --ate vão juntos")
    hoje = date.today()
    try:
        pausa = max(PAUSA_MINIMA_ENTRE_PEDIDOS_S, conferir_robots_cnce() or 0)
        def baixar(url):
            return baixar_com_nova_tentativa(url, pausa)
        anuncios = baixar_anuncios(hoje, baixar)
        atual, ultimo_varrido = ler_vendas_reserva(), ler_ultimo_articleid_varrido()
        janela = ((argumentos.de, argumentos.ate) if argumentos.de is not None
                  else janela_do_programa(anuncios, ultimo_varrido, maior_articleid(baixar(URL_HOME_CNCE))))
    except (CnceNaoRespondeu, CnceFormatoInesperado) as erro:
        print(f"ERRO, nada gravado: {erro}", file=sys.stderr)
        return 1
    outros = anuncios[anuncios["tipo"] == "outro"]
    for titulo in outros["titulo"]:
        print(f"AVISO: anúncio da reserva sem tipo conhecido (programa novo escrito de outro jeito?): {titulo}")
    print(f"{len(anuncios)} anúncios da reserva na lista; janela de IDs: {janela or 'nenhuma (sem programa ativo)'}")
    novas, ultimo_lido, erro = pd.DataFrame(columns=COLUNAS_VENDAS_RESERVA), None, None
    if janela:
        de, ate = janela[0], min(janela[1], janela[0] + MAXIMO_IDS_POR_EXECUCAO - 1)
        novas, ultimo_lido, erro = varrer_resultados(de, ate, hoje, baixar)
    print(f"{len(novas)} pregões lidos.")
    motivo = motivo_para_nao_gravar_reserva(atual, padronizar_vendas_reserva(novas))
    if motivo:
        print(f"ERRO, nada gravado: {motivo}", file=sys.stderr)
        return 1
    if argumentos.gravar:
        anuncios_atuais = ler_anuncios_reserva_arquivo()
        if anuncios_atuais is not None:
            anuncios = padronizar_anuncios_reserva(pd.concat([anuncios_atuais, anuncios]).drop_duplicates(
                "link", keep="last"))
        gravar_anuncios_reserva(anuncios[COLUNAS_ANUNCIOS_RESERVA])
        if not novas.empty:
            gravar_vendas_reserva(juntar_vendas(atual, padronizar_vendas_reserva(novas)))
        if ultimo_lido is not None and argumentos.de is None:
            gravar_ultimo_articleid_varrido(max(ultimo_lido, ultimo_varrido or 0), hoje)
        elif ultimo_lido is not None:
            # Varredura manual: só avança o cursor se ela cobrir o ponto onde ele está.
            if ultimo_varrido is None or argumentos.de <= ultimo_varrido + 1:
                gravar_ultimo_articleid_varrido(max(ultimo_lido, ultimo_varrido or 0), hoje)
        print("Gravado." + (" (parcial)" if erro else ""))
    else:
        print("Sem --gravar: nada foi gravado.")
    if erro:
        print(f"ERRO no meio da varredura: {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
