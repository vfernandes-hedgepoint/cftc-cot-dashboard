"""Diz se a rodada do robô é a primeira do dia UTC, a partir da lista das rodadas recentes do mesmo workflow que o
passo anterior do yml grava com `gh run list --json databaseId,createdAt,event`.

Por quê (pedido do Rocco, 15/12/2026): o alarme "sem corte novo" ficava vermelho só na rodada que rodasse entre
01:00 e 01:59 UTC, e o cron do GitHub, que atrasa e pula, deixou dias sem nenhuma rodada nessa hora (13 e 15/12).
Agora o vermelho vai para a primeira rodada de cada dia UTC, seja qual for a hora.
"""

import json
from datetime import datetime
from pathlib import Path


def _instante(texto: str) -> datetime:
    return datetime.fromisoformat(texto.replace("Z", "+00:00"))


def e_primeira_rodada_do_dia(rodadas: list[dict], id_desta_rodada: int) -> bool | None:
    """True se nenhuma outra rodada da lista foi criada no mesmo dia UTC antes desta; None se esta rodada não está
    na lista (lista velha ou cortada: não dá para saber). Conta as rodadas de qualquer evento (agenda ou botão)."""
    desta = [r for r in rodadas if int(r["databaseId"]) == int(id_desta_rodada)]
    if not desta:
        return None
    criada = _instante(desta[0]["createdAt"])
    return not any(
        int(r["databaseId"]) != int(id_desta_rodada) and _instante(r["createdAt"]).date() == criada.date()
        and _instante(r["createdAt"]) < criada
        for r in rodadas)


def primeira_rodada_do_dia_no_github(caminho_lista: str | None, id_desta_rodada: str | None) -> tuple[bool, str]:
    """(é a primeira?, por quê) para o robô. Sem lista legível ou sem esta rodada nela, trata como a primeira: um
    vermelho a mais é melhor que um alarme calado (e o motivo vai para o resumo)."""
    if not caminho_lista or not id_desta_rodada or not Path(caminho_lista).exists():
        return True, "lista das rodadas do dia indisponível (a API do GitHub falhou?): tratada como a primeira"
    try:
        rodadas = json.loads(Path(caminho_lista).read_text(encoding="utf-8"))
        primeira = e_primeira_rodada_do_dia(rodadas, int(id_desta_rodada))
    except (ValueError, KeyError, TypeError) as erro:
        return True, f"lista das rodadas do dia ilegível ({erro}): tratada como a primeira"
    if primeira is None:
        return True, "esta rodada não está na lista das rodadas do dia: tratada como a primeira"
    return primeira, "primeira rodada do dia UTC" if primeira else "não é a primeira rodada do dia UTC"
