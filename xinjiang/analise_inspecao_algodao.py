"""Contas da tela do volume inspecionado (公检, total nacional): eixo em dias desde 1º de setembro, ritmo entre duas
capturas e comparação com as safras anteriores, e o % já inspecionado da estimativa do USDA.

Funções puras: recebem os DataFrames dos arquivos (`arquivo_inspecao_algodao`, `arquivo_inspecao_algodao_archive`,
`arquivo_producao_usda_china`) e não sabem de onde vieram. Pedidos do Rocco de 15/12/2026 (PRODUCAO.md).
"""

import pandas as pd

ORIGEM_ROBO, ORIGEM_ARCHIVE = "robot", "Internet Archive"
# Ritmo de safras anteriores só entre dois pontos a até 14 dias um do outro: num intervalo de meses, a média
# esconde o pico da colheita e não se compara com o ritmo de um dia.
MAXIMO_DIAS_ENTRE_CORTES_RITMO = 14
# "Ponto próximo da mesma data": o meio do intervalo anterior a até 14 dias (no eixo desde 1º/set) do atual.
JANELA_DIAS_RITMO_COMPARAVEL = 14
# Pedido do Rocco (15/12/2026): aviso na tela quando o ritmo mais recente fica mais de 15% acima ou abaixo da
# referência das safras anteriores. Para mudar o limiar, mude só aqui.
LIMIAR_ALERTA_RITMO_PCT = 15.0


def dias_desde_1_set(datas: pd.Series, anos_algodao: pd.Series) -> pd.Series:
    """Dias desde 1º de setembro do ano algodoeiro (set/N a ago/N+1): todas as safras na mesma régua."""
    inicio = pd.to_datetime({"year": anos_algodao, "month": 9, "day": 1})
    return (pd.to_datetime(datas) - inicio).dt.days


def pontos_inspecao(robo: pd.DataFrame | None, archive: pd.DataFrame | None) -> pd.DataFrame:
    """Os pontos das duas origens numa tabela só, com `origem`, `link` e `dias_desde_1_set`. A mesma data de corte
    nas duas fica com a do robô (a captura direta)."""
    partes = []
    if robo is not None and not robo.empty:
        partes.append(robo.assign(origem=ORIGEM_ROBO, link=robo["link_noticia"]))
    if archive is not None and not archive.empty:
        partes.append(archive.assign(origem=ORIGEM_ARCHIVE, link=archive["url_copia"]))
    if not partes:
        return pd.DataFrame(columns=["ano_algodao", "data_corte", "mil_toneladas_china", "origem", "link",
                                     "dias_desde_1_set"])
    todos = pd.concat([p[["ano_algodao", "data_corte", "mil_toneladas_china", "origem", "link"]] for p in partes],
                      ignore_index=True)
    todos["prioridade"] = (todos["origem"] != ORIGEM_ROBO).astype(int)
    todos = todos.sort_values(["ano_algodao", "data_corte", "prioridade"]).drop_duplicates(
        ["ano_algodao", "data_corte"]).drop(columns="prioridade")
    todos["dias_desde_1_set"] = dias_desde_1_set(todos["data_corte"], todos["ano_algodao"])
    return todos.reset_index(drop=True)


def ritmos_entre_cortes(pontos: pd.DataFrame, maximo_dias: int | None = None) -> pd.DataFrame:
    """Mil t por dia entre dois cortes seguidos da mesma safra: diferença dividida pelos dias entre as datas de
    corte. `maximo_dias` deixa de fora os intervalos mais longos que isso."""
    linhas = []
    for ano, do_ano in pontos.sort_values("data_corte").groupby("ano_algodao"):
        for antes, depois in zip(do_ano.iloc[:-1].itertuples(), do_ano.iloc[1:].itertuples()):
            dias = (depois.data_corte - antes.data_corte).days
            if dias <= 0 or (maximo_dias is not None and dias > maximo_dias):
                continue
            linhas.append({"ano_algodao": ano, "inicio": antes.data_corte, "fim": depois.data_corte, "dias": dias,
                           "mil_t_por_dia": (depois.mil_toneladas_china - antes.mil_toneladas_china) / dias,
                           "meio_dias_desde_1_set": (antes.dias_desde_1_set + depois.dias_desde_1_set) / 2})
    return pd.DataFrame(linhas, columns=["ano_algodao", "inicio", "fim", "dias", "mil_t_por_dia",
                                         "meio_dias_desde_1_set"])


def ritmo_com_comparacao(pontos: pd.DataFrame, ano_atual: int) -> pd.DataFrame:
    """Cada ritmo da safra `ano_atual` (só capturas do robô) e, ao lado, o ritmo de safra anterior mais perto da
    mesma data (meio do intervalo a até JANELA_DIAS_RITMO_COMPARAVEL dias; intervalos de até
    MAXIMO_DIAS_ENTRE_CORTES_RITMO dias). Sem nenhum perto: colunas de comparação vazias."""
    atuais = ritmos_entre_cortes(pontos[(pontos["ano_algodao"] == ano_atual) & (pontos["origem"] == ORIGEM_ROBO)])
    anteriores = ritmos_entre_cortes(pontos[pontos["ano_algodao"] < ano_atual], MAXIMO_DIAS_ENTRE_CORTES_RITMO)
    comparacoes = []
    for linha in atuais.itertuples():
        distancia = (anteriores["meio_dias_desde_1_set"] - linha.meio_dias_desde_1_set).abs()
        perto = anteriores[distancia <= JANELA_DIAS_RITMO_COMPARAVEL].assign(distancia=distancia)
        if perto.empty:
            comparacoes.append({"ano_anterior": pd.NA, "inicio_anterior": pd.NaT, "fim_anterior": pd.NaT,
                                "mil_t_por_dia_anterior": float("nan")})
            continue
        melhor = perto.sort_values(["distancia", "ano_algodao"], ascending=[True, False]).iloc[0]
        comparacoes.append({"ano_anterior": int(melhor["ano_algodao"]), "inicio_anterior": melhor["inicio"],
                            "fim_anterior": melhor["fim"], "mil_t_por_dia_anterior": melhor["mil_t_por_dia"]})
    return pd.concat([atuais.reset_index(drop=True), pd.DataFrame(comparacoes, index=range(len(atuais)))], axis=1)



def referencia_ritmo_safras_anteriores(pontos: pd.DataFrame, ano_atual: int, meio_dias_desde_1_set: float) -> pd.DataFrame:
    """A referência do alerta (pedido do Rocco, 15/12/2026): de cada safra anterior, o intervalo de até
    MAXIMO_DIAS_ENTRE_CORTES_RITMO dias mais perto da data (meio a até JANELA_DIAS_RITMO_COMPARAVEL dias). Um por
    safra, para uma safra com dois intervalos perto não pesar dobrado na média. Mais nova primeiro."""
    anteriores = ritmos_entre_cortes(pontos[pontos["ano_algodao"] < ano_atual], MAXIMO_DIAS_ENTRE_CORTES_RITMO)
    distancia = (anteriores["meio_dias_desde_1_set"] - meio_dias_desde_1_set).abs()
    perto = anteriores[distancia <= JANELA_DIAS_RITMO_COMPARAVEL].assign(distancia=distancia)
    melhor_por_safra = perto.sort_values(["ano_algodao", "distancia"]).groupby("ano_algodao", as_index=False).first()
    return melhor_por_safra.sort_values("ano_algodao", ascending=False).reset_index(drop=True)


def alerta_ritmo_inspecao(pontos: pd.DataFrame, ano_atual: int,
                          limiar_pct: float = LIMIAR_ALERTA_RITMO_PCT) -> dict | None:
    """O aviso do ritmo mais recente da safra `ano_atual` (capturas do robô) contra a média das safras anteriores
    perto da mesma data (uma ou mais; ver `referencia_ritmo_safras_anteriores`).
    {"tipo": "sem_historico" | "lento" | "rapido", "diferenca_pct", "linha", "referencia", "media_referencia"};
    None sem ritmo nenhum ou com a diferença dentro do limiar ("mais de 15%": exatamente 15% não avisa). A conta usa
    o valor sem arredondar."""
    atuais = ritmos_entre_cortes(pontos[(pontos["ano_algodao"] == ano_atual) & (pontos["origem"] == ORIGEM_ROBO)])
    if atuais.empty:
        return None
    ultimo = atuais.sort_values("fim").iloc[-1]
    referencia = referencia_ritmo_safras_anteriores(pontos, ano_atual, ultimo["meio_dias_desde_1_set"])
    media = referencia["mil_t_por_dia"].mean() if not referencia.empty else float("nan")
    alerta = {"linha": ultimo, "referencia": referencia, "media_referencia": media, "diferenca_pct": None}
    if pd.isna(media) or not media > 0:
        return {**alerta, "tipo": "sem_historico"}
    diferenca = 100 * (ultimo["mil_t_por_dia"] / media - 1)
    if abs(diferenca) <= limiar_pct:
        return None
    return {**alerta, "tipo": "lento" if diferenca < 0 else "rapido", "diferenca_pct": diferenca}

def percentual_da_estimativa_usda(mil_t_inspecionadas: float, usda: pd.DataFrame | None,
                                  ano_algodao: int) -> tuple[float, pd.Series] | None:
    """(% inspecionado da estimativa do USDA para o ano comercial = ano algodoeiro, linha do USDA). None sem a
    estimativa daquele ano."""
    if usda is None:
        return None
    linha = usda[usda["ano_comercial"] == ano_algodao]
    if linha.empty or not linha["mil_toneladas"].iloc[0] > 0:
        return None
    return 100 * mil_t_inspecionadas / float(linha["mil_toneladas"].iloc[0]), linha.iloc[0]
