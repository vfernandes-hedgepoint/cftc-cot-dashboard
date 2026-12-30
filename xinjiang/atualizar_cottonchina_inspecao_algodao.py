"""Atualiza data/processed/china_production/inspecao_algodao_china_cottonchina.csv: acrescenta a manchete de 公检 da home do
cottonchina (volume NACIONAL inspecionado acumulado no ano algodoeiro, em mil t, e a data de corte), se for nova.
Roda sem interação. Não precisa de chave. ~2 s. O número é o 公证检验量: termômetro da produção, não a produção.

A manchete fica poucas horas na home: o robô .github/workflows/capture-china-inspection.yml roda este script a cada 20
minutos entre 01:00 e 06:59 UTC (teste desde 15/12/2026) e faz commit no main só se o arquivo mudou (decisão em xinjiang/PRODUCAO.md).

Da raiz do projeto:
    python -m xinjiang.atualizar_cottonchina_inspecao_algodao            # só baixa e mostra
    python -m xinjiang.atualizar_cottonchina_inspecao_algodao --gravar   # acrescenta ao arquivo

Estados da rodada e código de saída (o robô mostra o estado e o Crawl-delay no resumo do GitHub):
- capturou (0, verde): data de corte nova, acrescentada ao arquivo.
- sem manchete agora (0, verde): a home abriu com a lista de notícias de sempre, mas sem 【棉花公检】 (fora da
  safra, ou a manchete já saiu da home). É o estado normal em ~21 horas do dia.
- sem mudança (0, verde): a manchete está na home, mas a data de corte já está no arquivo.
- sem corte novo (4, vermelho): verde pelos estados acima, mas a última data de corte nova foi vista há mais de
  DIAS_SEM_CORTE_NOVO_ALARME dias. Vermelho só na primeira rodada de cada dia UTC, uma por dia; nas outras, a
  rodada fica verde e o aviso vai só para o resumo. Só vale depois da primeira captura (sem arquivo, não há de
  onde contar).
- bloqueado (3, vermelho): o robots.txt passou a proibir a home, ou o caminho para onde ela redireciona. Nada lido
  além do robots.txt; alguém decide se desliga o robô.
- erro (1, vermelho, nada gravado): a fonte falhou, a home cita 【棉花公检】 fora do padrão, a lista de notícias da
  home sumiu ou mudou de formato, o arquivo atual está quebrado, ou a trava recusou (`motivo_para_nao_gravar`).
"""

import argparse
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from xinjiang.cottonchina_inspecao_algodao import (FONTE_INSPECAO_ALGODAO, URL_HOME_COTTONCHINA,
                                                      CottonchinaFormatoInesperado, CottonchinaNaoRespondeu,
                                                      CottonchinaProibidoNoRobots, CottonchinaSemMancheteAgora,
                                                      baixar_manchetes_inspecao, baixar_robots_cottonchina)
from xinjiang.primeira_rodada_do_dia_github import primeira_rodada_do_dia_no_github
from china_cotton_common.robots_txt_sites import crawl_delay_no_robots
from xinjiang.arquivo_inspecao_algodao import (CAMINHO_INSPECAO_ALGODAO, ROTULO_INSPECAO_ALGODAO,
                                                       gravar_inspecao_algodao, ler_inspecao_algodao,
                                                       padronizar_inspecao_algodao)

CHAVE_INSPECAO = ["ano_algodao", "data_corte"]
CAPTUROU, SEM_MANCHETE, SEM_MUDANCA = "capturou", "sem manchete agora", "sem mudança"
SEM_CORTE_NOVO, BLOQUEADO, ERRO = "sem corte novo", "bloqueado", "erro"
CODIGO_SAIDA_POR_ESTADO = {CAPTUROU: 0, SEM_MANCHETE: 0, SEM_MUDANCA: 0, SEM_CORTE_NOVO: 4, BLOQUEADO: 3, ERRO: 1}
# Proposta de 08/12/2026, a calibrar com a primeira safra de dados: nas duas manchetes que temos (13/01/2026 e
# 07/12/2026), o corte era o dia anterior, inclusive um domingo; com 2 a 3 tentativas por manchete, perder 3 dias
# seguidos por azar do cron é improvável. Não sabemos o que acontece no Ano-Novo chinês nem fora da safra.
DIAS_SEM_CORTE_NOVO_ALARME = 3
# Só uma rodada por dia fica vermelha pelo alarme: na entressafra e no Ano-Novo chinês, vermelho em toda rodada
# seriam dezenas de e-mails por dia (pedido do Rocco, 08/12/2026). Até 15/12/2026 era a rodada das 01 h UTC; o cron
# do GitHub pulou essa hora em 13 e 15/12, e o Rocco trocou para a primeira rodada do dia UTC
# (`xinjiang/primeira_rodada_do_dia_github.py`; quem decide é o robô e passa para `rodar_captura`).


@dataclass
class RodadaCaptura:
    estado: str
    detalhe: str
    cortes_novos: pd.DataFrame | None = None  # só as linhas acrescentadas nesta rodada
    arquivo: pd.DataFrame | None = None  # o arquivo como ficou (ou como estava, se nada mudou)
    crawl_delay: str = "robots.txt não lido"  # o que o robots.txt pediu nesta rodada, para o resumo
    aviso: str | None = None  # alarme ativo numa rodada que fica verde (não é a primeira do dia): só no resumo


def manchetes_em_tabela(manchetes: list[dict], vista_em_utc: datetime) -> pd.DataFrame:
    """Uma linha por manchete lida. A mesma manchete pode aparecer duas vezes na home (destaque e lista): a cópia
    igual sai em `motivo_para_nao_gravar`/`juntar_ao_arquivo`, não aqui, para a trava ver as diferentes.
    O título lido do site fica de fora (só números, datas e links)."""
    vista_em_utc = vista_em_utc.astimezone(timezone.utc)
    tabela = pd.DataFrame(manchetes).assign(
        indicador=ROTULO_INSPECAO_ALGODAO, fonte=FONTE_INSPECAO_ALGODAO, url_fonte=URL_HOME_COTTONCHINA,
        vista_em_utc=f"{vista_em_utc:%Y-%m-%d %H:%M}", data_coleta=pd.Timestamp(vista_em_utc.date()))
    return padronizar_inspecao_algodao(tabela)


def _sem_copias_iguais(novas: pd.DataFrame) -> pd.DataFrame:
    return novas.drop_duplicates(CHAVE_INSPECAO + ["mil_toneladas_china"]).reset_index(drop=True)


def juntar_ao_arquivo(novas: pd.DataFrame, atual: pd.DataFrame | None) -> pd.DataFrame:
    """O arquivo atual mais as datas de corte novas. Data já no arquivo fica como está (a primeira coleta e a primeira
    hora em que foi vista)."""
    novas = _sem_copias_iguais(novas)
    if atual is None or atual.empty:
        return novas
    ja_tem = novas.set_index(CHAVE_INSPECAO).index.isin(atual.set_index(CHAVE_INSPECAO).index)
    return padronizar_inspecao_algodao(pd.concat([atual, novas[~ja_tem]], ignore_index=True))


def motivo_para_nao_gravar(novas: pd.DataFrame, atual: pd.DataFrame | None) -> str | None:
    """Nunca grava arquivo pior nem contraditório (alguém olha):
    - a mesma data de corte com dois números na mesma leitura, ou com outro número que o do arquivo;
    - o acumulado do ano algodoeiro caindo de uma data de corte para a seguinte (sinal de leitura errada, ex.:
      "52.61" lido no lugar de "520.61")."""
    novas = _sem_copias_iguais(novas)
    repetidas = novas[novas.duplicated(CHAVE_INSPECAO, keep=False)]
    if not repetidas.empty:
        linha = repetidas.iloc[0]
        return (f"ano {linha['ano_algodao']}, corte {linha['data_corte']:%d/%m/%Y}: a home traz números diferentes "
                f"({', '.join(str(v) for v in repetidas['mil_toneladas_china'])} mil t)")
    if atual is not None and not atual.empty:
        lado_a_lado = novas.merge(atual, on=CHAVE_INSPECAO, suffixes=("_nova", "_atual"))
        diferentes = lado_a_lado[lado_a_lado["mil_toneladas_china_nova"] != lado_a_lado["mil_toneladas_china_atual"]]
        if not diferentes.empty:
            linha = diferentes.iloc[0]
            return (f"ano {linha['ano_algodao']}, corte {linha['data_corte']:%d/%m/%Y}: a home diz "
                    f"{linha['mil_toneladas_china_nova']} mil t e o arquivo {linha['mil_toneladas_china_atual']}")
    juntas = juntar_ao_arquivo(novas, atual)
    for ano, do_ano in juntas.sort_values("data_corte").groupby("ano_algodao"):
        queda = do_ano["mil_toneladas_china"].diff() < 0
        if queda.any():
            linha = do_ano[queda].iloc[0]
            return (f"ano {ano}: o acumulado cai para {linha['mil_toneladas_china']} mil t no corte "
                    f"{linha['data_corte']:%d/%m/%Y}; o 公检 acumulado só cresce")
    return None


def alarme_sem_corte_novo(atual: pd.DataFrame | None, agora_utc: datetime) -> str | None:
    """Motivo do alarme se a última data de corte nova foi vista há mais de DIAS_SEM_CORTE_NOVO_ALARME dias. Conta
    da `vista_em_utc` (quando o robô viu o corte aparecer), não da data de corte, que já nasce com um dia de atraso.
    Sem arquivo, None: ainda não há de onde contar."""
    if atual is None or atual.empty:
        return None
    ultima_vista = pd.to_datetime(atual["vista_em_utc"], errors="coerce").max()
    if pd.isna(ultima_vista):
        return None
    parado = agora_utc.astimezone(timezone.utc).replace(tzinfo=None) - ultima_vista.to_pydatetime()
    if parado <= timedelta(days=DIAS_SEM_CORTE_NOVO_ALARME):
        return None
    return (f"nenhuma data de corte nova há {parado.days} dia(s) e {parado.seconds // 3600} h (última vista "
            f"{ultima_vista:%Y-%m-%d %H:%M} UTC; alarme acima de {DIAS_SEM_CORTE_NOVO_ALARME} dias)")


def rodar_captura(vista_em_utc: datetime, gravar: bool, caminho: Path | None = None,
                  primeira_rodada_do_dia: bool = False) -> RodadaCaptura:
    """Uma rodada do robô: o robots.txt (e o Crawl-delay dele, para o resumo), a home e o arquivo; depois, o alarme
    de "sem corte novo" sobre as rodadas verdes sem dado novo, vermelho só se `primeira_rodada_do_dia`."""
    try:
        atual = ler_inspecao_algodao(caminho)
    except (ValueError, KeyError) as erro:
        return RodadaCaptura(ERRO, f"arquivo atual ilegível, nada lido nem gravado: {erro}")
    try:
        robots = baixar_robots_cottonchina()
    except CottonchinaNaoRespondeu as erro:
        return RodadaCaptura(ERRO, str(erro), arquivo=atual)
    pausa = crawl_delay_no_robots(robots)
    rodada = _ler_home_e_juntar(robots, atual, vista_em_utc, gravar, caminho)
    rodada.crawl_delay = "nenhum" if pausa is None else f"{pausa:g} s"
    alarme = alarme_sem_corte_novo(atual, vista_em_utc) if rodada.estado in (SEM_MANCHETE, SEM_MUDANCA) else None
    if alarme and primeira_rodada_do_dia:
        rodada.estado, rodada.detalhe = SEM_CORTE_NOVO, f"{alarme}; esta rodada: {rodada.estado}, {rodada.detalhe}"
    elif alarme:
        rodada.aviso = f"{alarme}. Rodada verde: o vermelho fica só para a primeira rodada do dia UTC."
    return rodada


def _ler_home_e_juntar(robots: str, atual: pd.DataFrame | None, vista_em_utc: datetime, gravar: bool,
                       caminho: Path | None) -> RodadaCaptura:
    """Só toca o arquivo quando há data de corte nova: com o arquivo igual, o git não vê mudança e o robô não faz
    commit (regra "só commita se mudou")."""
    try:
        novas = manchetes_em_tabela(baixar_manchetes_inspecao(robots), vista_em_utc)
    except CottonchinaSemMancheteAgora as aviso:
        return RodadaCaptura(SEM_MANCHETE, f"{aviso} (fora da safra, ou a manchete já saiu da home)", arquivo=atual)
    except CottonchinaProibidoNoRobots as motivo:
        return RodadaCaptura(BLOQUEADO, str(motivo), arquivo=atual)
    except (CottonchinaNaoRespondeu, CottonchinaFormatoInesperado) as erro:
        return RodadaCaptura(ERRO, str(erro), arquivo=atual)
    motivo = motivo_para_nao_gravar(novas, atual)
    if motivo:
        return RodadaCaptura(ERRO, f"trava: {motivo}; nada gravado", arquivo=atual)
    juntas = juntar_ao_arquivo(novas, atual)
    if atual is None or atual.empty:
        cortes_novos = juntas
    else:
        cortes_novos = juntas[~juntas.set_index(CHAVE_INSPECAO).index.isin(atual.set_index(CHAVE_INSPECAO).index)]
    if cortes_novos.empty:
        return RodadaCaptura(SEM_MUDANCA, "a data de corte da home já está no arquivo", arquivo=atual)
    if not gravar:
        return RodadaCaptura(CAPTUROU, "sem --gravar: nada gravado", cortes_novos, atual)
    gravar_inspecao_algodao(juntas, caminho)
    return RodadaCaptura(CAPTUROU, f"+{len(cortes_novos)} data(s) de corte", cortes_novos, juntas)


def _valor_em_texto(linha: pd.Series) -> str:
    return (f"{linha['mil_toneladas_china']:,.1f} mil t, corte {linha['data_corte']:%Y-%m-%d} "
            f"(publicada {linha['data_publicacao'] or 'sem data'} Pequim; vista {linha['vista_em_utc']} UTC)")


def mensagem_de_commit(rodada: RodadaCaptura) -> str:
    """Começa com "dados(producao):", como o Rocco pediu, para os commits do robô serem achados e filtrados."""
    ultimo = rodada.cortes_novos.sort_values("data_corte").iloc[-1]
    mais = f" (+{len(rodada.cortes_novos) - 1} corte(s) anterior(es))" if len(rodada.cortes_novos) > 1 else ""
    return (f"dados(producao): volume inspecionado (公检) China, corte {ultimo['data_corte']:%Y-%m-%d} = "
            f"{ultimo['mil_toneladas_china']:.1f} mil t{mais}")


def _escrever_no_github(rodada: RodadaCaptura) -> None:
    """Resumo da rodada no GITHUB_STEP_SUMMARY e estado/mensagem no GITHUB_OUTPUT. Fora do Actions, não faz nada."""
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        ultimo = "data not available"
        if rodada.arquivo is not None and not rodada.arquivo.empty:
            ultimo = _valor_em_texto(rodada.arquivo.sort_values("data_corte").iloc[-1])
        detalhe = rodada.detalhe.replace("|", "\\|").replace("\n", " ")
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as resumo:
            resumo.write(f"## {ROTULO_INSPECAO_ALGODAO}\n\n"
                         "| Estado | Detalhe | Crawl-delay (robots.txt) | Último valor no arquivo |\n|---|---|---|---|\n"
                         f"| **{rodada.estado}** | {detalhe} | {rodada.crawl_delay} | {ultimo} |\n\n")
            if rodada.aviso:
                resumo.write(f"> **Aviso (sem corte novo):** {rodada.aviso}\n\n")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as saida:
            saida.write(f"estado={rodada.estado}\n")
            if rodada.estado == CAPTUROU:
                saida.write(f"mensagem_commit={mensagem_de_commit(rodada)}\n")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gravar", action="store_true", help=f"acrescenta em {CAMINHO_INSPECAO_ALGODAO}")
    argumentos = parser.parse_args()

    print("cottonchina: robots.txt e home...", flush=True)
    # No GitHub, o passo anterior grava a lista das rodadas recentes; fora dele (rodada à mão), nunca é a primeira
    # do dia: o alarme vira só aviso.
    primeira, motivo_primeira = False, "rodada fora do GitHub Actions"
    if os.environ.get("GITHUB_ACTIONS") == "true":
        primeira, motivo_primeira = primeira_rodada_do_dia_no_github(os.environ.get("CAMINHO_RODADAS_RECENTES"),
                                                                     os.environ.get("GITHUB_RUN_ID"))
    print(f"Primeira rodada do dia UTC: {'sim' if primeira else 'não'} ({motivo_primeira})")
    rodada = rodar_captura(datetime.now(timezone.utc), argumentos.gravar, primeira_rodada_do_dia=primeira)
    vermelho = CODIGO_SAIDA_POR_ESTADO[rodada.estado] != 0
    print(f"Crawl-delay do robots.txt: {rodada.crawl_delay}")
    print(f"Estado: {rodada.estado} — {rodada.detalhe}", file=sys.stderr if vermelho else sys.stdout)
    if rodada.aviso:
        print(f"Aviso (sem corte novo): {rodada.aviso}")
    if rodada.cortes_novos is not None:
        for _, linha in rodada.cortes_novos.iterrows():
            print(f"  {_valor_em_texto(linha)}")
    _escrever_no_github(rodada)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as resumo:
            resumo.write(f"Primeira rodada do dia UTC: {'sim' if primeira else 'não'} ({motivo_primeira}).\n\n")
    return CODIGO_SAIDA_POR_ESTADO[rodada.estado]


if __name__ == "__main__":
    sys.exit(main())
