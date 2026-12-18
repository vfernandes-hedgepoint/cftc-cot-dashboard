"""Contas dos pregões de venda da reserva (funções puras: recebem e devolvem DataFrame, sem arquivo nem tela)."""

import pandas as pd

# Diferença tolerada entre o acumulado calculado e o informado: os números vêm com 4 casas (toneladas).
TOLERANCIA_ACUMULADO_T = 0.01


def pregoes_numerados(vendas: pd.DataFrame) -> pd.DataFrame:
    """Número do pregão dentro do programa (1, 2, ...) e acumulados calculados (soma dos dias)."""
    saida = vendas.sort_values(["programa", "data_pregao"]).copy()
    por_programa = saida.groupby("programa")
    saida["numero_pregao"] = por_programa.cumcount() + 1
    saida["acumulado_vendido_t"] = por_programa["vendido_t"].cumsum()
    saida["acumulado_ofertado_t"] = por_programa["ofertado_t"].cumsum()
    return saida.reset_index(drop=True)


def resumo_programas(vendas: pd.DataFrame) -> pd.DataFrame:
    """Um programa por linha: primeiro e último pregão, pregões, ofertado, vendido, taxa e preço médio ponderado
    pelo vendido. O fim do programa é o último pregão lido, não a data do anúncio de parada (em 2026, a parada saiu
    em 25/09 e houve pregão até 29/09)."""
    linhas = []
    for programa, do_programa in vendas.groupby("programa"):
        vendido = do_programa["vendido_t"].sum()
        linhas.append({
            "programa": programa, "primeiro_pregao": do_programa["data_pregao"].min(),
            "ultimo_pregao": do_programa["data_pregao"].max(), "pregoes": len(do_programa),
            "ofertado_t": do_programa["ofertado_t"].sum(), "vendido_t": vendido,
            "taxa_venda_pct": 100 * vendido / do_programa["ofertado_t"].sum(),
            "preco_medio_ponderado_yuan_t": (do_programa["preco_medio_yuan_t"] * do_programa["vendido_t"]).sum() / vendido,
        })
    return pd.DataFrame(linhas)


def conferencia_acumulado(vendas: pd.DataFrame) -> dict | None:
    """Confere o acumulado que o CNCE escreveu no pregão mais recente que o traz ("7月20日至9月29日累计成交总量…")
    contra a soma dos pregões lidos no mesmo intervalo. Diferença = pregão faltando no arquivo (ou lido errado).
    None se nenhum pregão traz o acumulado."""
    com_acumulado = vendas.dropna(subset=["acumulado_informado_t"]).sort_values("data_pregao")
    if com_acumulado.empty:
        return None
    ultimo = com_acumulado.iloc[-1]
    no_intervalo = vendas[(vendas["programa"] == ultimo["programa"])
                          & (vendas["data_pregao"] >= ultimo["inicio_acumulado"])
                          & (vendas["data_pregao"] <= ultimo["data_pregao"])]
    calculado = no_intervalo["vendido_t"].sum()
    return {"inicio": ultimo["inicio_acumulado"], "ate": ultimo["data_pregao"], "pregoes": len(no_intervalo),
            "informado_t": ultimo["acumulado_informado_t"], "calculado_t": calculado,
            "confere": abs(calculado - ultimo["acumulado_informado_t"]) <= TOLERANCIA_ACUMULADO_T}


def ultimos_pregoes(vendas: pd.DataFrame, quantos: int = 10) -> pd.DataFrame:
    return vendas.sort_values("data_pregao", ascending=False).head(quantos).reset_index(drop=True)
