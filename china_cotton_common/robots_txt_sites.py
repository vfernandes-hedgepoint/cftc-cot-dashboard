"""Regra do robots.txt (RFC 9309) para os scripts que leem sites: só lemos o caminho que o site permite a robôs.

Usado por todos os clientes que leem sites (CNCE, cottonchina, CFQMC, feeds de notícias). O cottonchina tinha uma
cópia própria, só com o grupo "*", escrita em paralelo no branch da demanda 2; passou a usar este módulo depois
que os branches entraram no main (pedido do Rocco).
"""

import re
from urllib.parse import unquote

# O "product token" do nosso User-Agent ("algodao-vitrine/0.1 (somente leitura)"): um grupo com este nome vale no
# lugar do grupo "*" (RFC 9309, seção 2.2.1).
TOKEN_ROBO = "algodao-vitrine"


def _regra_robots_casa(padrao: str, caminho: str) -> bool:
    # "*" casa qualquer sequência e "$" no fim ancora; sem "$", a regra é prefixo.
    ancorado = padrao.endswith("$")
    corpo = padrao[:-1] if ancorado else padrao
    regex = "".join(".*" if c == "*" else re.escape(c) for c in corpo)
    return re.match(regex + ("$" if ancorado else ""), caminho) is not None


def _grupo_que_vale(robots: str) -> dict:
    """Regras e Crawl-delay do grupo do nosso robô ou, se não houver, do "*". Vários User-agent seguidos formam um
    grupo só, e grupos com o mesmo agente se somam (o ICAC tem dois grupos "*")."""
    grupos, agentes_do_grupo, lendo_agentes = {}, [], False
    for linha in robots.splitlines():
        linha = linha.split("#", 1)[0].strip()
        if ":" not in linha:
            continue
        campo, valor = (parte.strip() for parte in linha.split(":", 1))
        campo = campo.lower()
        if campo == "user-agent":
            agentes_do_grupo = (agentes_do_grupo if lendo_agentes else []) + [valor.lower()]
            lendo_agentes = True
            for agente in agentes_do_grupo:
                grupos.setdefault(agente, {"regras": [], "crawl_delay": None})
            continue
        lendo_agentes = False
        for agente in agentes_do_grupo:
            grupo = grupos[agente]
            if campo in ("allow", "disallow") and valor:
                grupo["regras"].append((campo, unquote(valor)))
            elif campo == "crawl-delay":
                try:
                    grupo["crawl_delay"] = max(grupo["crawl_delay"] or 0.0, float(valor))
                except ValueError:
                    pass
    return grupos.get(TOKEN_ROBO) or grupos.get("*") or {"regras": [], "crawl_delay": None}


def caminho_permitido_no_robots(robots: str, caminho: str) -> bool:
    """Regra mais longa do grupo que vale (empate = Allow); sem regra, permitido. Padrão e caminho são comparados
    sem o percent-encoding (%7E = ~)."""
    caminho = unquote(caminho)
    casadas = [(len(valor), campo == "allow") for campo, valor in _grupo_que_vale(robots)["regras"]
               if _regra_robots_casa(valor, caminho)]
    return True if not casadas else max(casadas)[1]


def crawl_delay_no_robots(robots: str) -> float | None:
    """O Crawl-delay do grupo que vale, em segundos. Não é da RFC, mas o ICAC pede (10 s): respeitamos."""
    return _grupo_que_vale(robots)["crawl_delay"]
