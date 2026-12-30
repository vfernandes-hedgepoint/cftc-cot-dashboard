"""Contas do leilão da reserva contra o mercado, do estoque estimado e da taxa de venda (funções puras: recebem e
devolvem DataFrame, sem arquivo nem tela). Decisões do Rocco de 12/12 e 15/12/2026 (README da reserva)."""

import pandas as pd

LIBRAS_POR_TONELADA = 2204.62262
# IVA embutido no preço do leilão (regras de 2026, articleid 317422, 第十条: "元/吨（含增值税）") e no da CZCE; o
# 9% é o da fórmula do preço mínimo (articleid 317424). O ICE não tem IVA.
ALIQUOTA_IVA_ALGODAO_CHINA = 0.09
KG_POR_FARDO_480LB = 217.7243376
# USDA, Outlook Forum de 19/02/2026 (antes das vendas) e Cotton: World Markets and Trade de nov/2026 (depois).
ESTOQUE_INICIAL_USDA_MILHOES_FARDOS = 15.0
ESTOQUE_CONFERENCIA_USDA_MILHOES_FARDOS = 13.0


def centavos_por_libra_sem_iva(yuan_por_tonelada: pd.Series, yuan_por_dolar: pd.Series) -> pd.Series:
    """Yuan/t com IVA → centavos de dólar por libra-peso sem IVA. Câmbio vazio (feriado nos EUA) dá vazio."""
    return yuan_por_tonelada / (1 + ALIQUOTA_IVA_ALGODAO_CHINA) / yuan_por_dolar / LIBRAS_POR_TONELADA * 100


def contrato_principal_czce(futuros: pd.DataFrame) -> pd.DataFrame:
    """Por dia, o contrato CF de maior posição em aberto (o "principal", 主力, como o mercado chama) e se ele mudou
    em relação ao dia anterior com dado. A troca faz a linha dar um degrau: a tela marca o dia."""
    ordenado = futuros.sort_values(["data_pregao", "posicao_aberta_lotes", "contrato"], ascending=[True, False, True])
    principal = ordenado.groupby("data_pregao", as_index=False).first()
    anterior = principal["contrato"].shift()
    principal["troca_contrato"] = anterior.notna() & (principal["contrato"] != anterior)
    principal["contrato_anterior"] = anterior.where(principal["troca_contrato"])
    return principal[["data_pregao", "contrato", "ajuste_yuan_t", "posicao_aberta_lotes", "troca_contrato",
                      "contrato_anterior"]].reset_index(drop=True)


def leilao_contra_mercado(vendas: pd.DataFrame, principal: pd.DataFrame | None,
                          cambio: pd.DataFrame | None) -> pd.DataFrame:
    """Um pregão da reserva por linha: preço 3128 do leilão e ajuste do contrato principal da CZCE, em yuan/t (com
    IVA) e em c/lb (sem IVA). Dia sem pregão na bolsa ou sem câmbio fica vazio, nunca preenchido."""
    base = vendas[["data_pregao", "preco_3128_yuan_t"]].sort_values("data_pregao").reset_index(drop=True)
    if principal is None:
        principal = pd.DataFrame(columns=["data_pregao", "contrato", "ajuste_yuan_t", "troca_contrato"])
    base = base.merge(principal[["data_pregao", "contrato", "ajuste_yuan_t", "troca_contrato"]], on="data_pregao",
                      how="left")
    cotacoes = (pd.DataFrame(columns=["data", "cny_por_usd"]) if cambio is None else cambio[["data", "cny_por_usd"]])
    base = base.merge(cotacoes.rename(columns={"data": "data_pregao"}), on="data_pregao", how="left")
    base["troca_contrato"] = base["troca_contrato"].astype("boolean").fillna(False).astype(bool)
    for coluna in ["ajuste_yuan_t", "cny_por_usd"]:
        base[coluna] = pd.to_numeric(base[coluna]).astype(float)
    base["leilao_c_lb"] = centavos_por_libra_sem_iva(base["preco_3128_yuan_t"], base["cny_por_usd"])
    base["czce_c_lb"] = centavos_por_libra_sem_iva(base["ajuste_yuan_t"], base["cny_por_usd"])
    base["diferenca_yuan_t"] = base["preco_3128_yuan_t"] - base["ajuste_yuan_t"]
    return base


def estoque_estimado_reserva(vendas: pd.DataFrame,
                             inicial_milhoes_fardos: float = ESTOQUE_INICIAL_USDA_MILHOES_FARDOS) -> pd.DataFrame:
    """Estimativa (decisão de 12/12/2026): o estoque do USDA de fev/2026 menos o vendido acumulado, em milhões de
    fardos de 480 lb. Não conhece compras nem perdas: é uma conta nossa sobre um número do USDA."""
    saida = vendas[["data_pregao", "vendido_t"]].sort_values("data_pregao").reset_index(drop=True)
    saida["vendido_acumulado_t"] = saida["vendido_t"].cumsum()
    vendido_milhoes_fardos = saida["vendido_acumulado_t"] * 1000 / KG_POR_FARDO_480LB / 1e6
    saida["estoque_milhoes_fardos"] = inicial_milhoes_fardos - vendido_milhoes_fardos
    return saida


def taxas_de_venda(vendas: pd.DataFrame) -> pd.DataFrame:
    """Taxa do dia (a do artigo do CNCE) e acumulada (soma do vendido ÷ soma do ofertado até o dia)."""
    saida = vendas[["data_pregao", "ofertado_t", "vendido_t", "taxa_venda_pct"]].sort_values("data_pregao")
    saida = saida.reset_index(drop=True)
    saida["taxa_acumulada_pct"] = 100 * saida["vendido_t"].cumsum() / saida["ofertado_t"].cumsum()
    return saida


def programa_mais_recente(vendas: pd.DataFrame) -> pd.DataFrame:
    """Os pregões do programa com o pregão mais novo: os três gráficos olham um programa só."""
    ultimo = vendas.sort_values("data_pregao")["programa"].iloc[-1]
    return vendas[vendas["programa"] == ultimo].reset_index(drop=True)
