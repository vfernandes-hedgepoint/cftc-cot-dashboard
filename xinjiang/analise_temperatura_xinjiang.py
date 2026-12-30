"""Contas do índice de temperatura de Xinjiang (Step 1): GDD, dias de geada e dias de calor na safra.

Funções puras: recebem o DataFrame do arquivo (`arquivo_temperatura_xinjiang`) e não sabem de onde ele veio.
Limites e fontes de cada número: xinjiang/README.md, seção "Índice".
"""

from datetime import date

import pandas as pd

# Safra de 1/abr a 31/out (USDA IPAD; Lin et al. 2023). Sem fevereiro na janela, o dia da safra cai sempre
# na mesma data do calendário, em ano bissexto ou não.
INICIO_SAFRA = (4, 1)
FIM_SAFRA = (10, 31)
BASE_GDD_C = 10.0  # Lin et al. 2023: "lower temperature limit" do algodão

# (coluna, comparação, limite °C, início, fim). Contam dias com o limite incluído (≤ e ≥).
CONTAGENS_SAFRA = {
    # QX/T 88-2008, tabela 2, algodão, plântula: geada leve começa em Tmin 2,0 °C.
    "dias_geada_primavera": ("tmin_c", "<=", 2.0, (4, 1), (5, 31)),
    # Mesma tabela, 乳熟期 (maturação): geada leve começa em Tmin 0,0 °C.
    "dias_geada_outono": ("tmin_c", "<=", 0.0, (9, 1), (10, 31)),
    # Definição geral de dia quente da CMA (高温日), não específica do algodão (decisão do Rocco, 25/11/2026).
    "dias_calor": ("tmax_c", ">=", 35.0, (7, 1), (8, 31)),
}
COLUNAS_INDICADORES = ["tmin_c", "tmax_c", "gdd_acumulado", *CONTAGENS_SAFRA]
COLUNAS_PONTO = ["regiao", "prefeitura", "cidade"]


def gdd_diario(tmin: pd.Series, tmax: pd.Series, base: float = BASE_GDD_C) -> pd.Series:
    """Método da média, sem teto: max(0, (Tmax+Tmin)/2 − base). Dia sem valor continua vazio."""
    return ((tmax + tmin) / 2 - base).clip(lower=0)


def datas_da_safra(ano: int) -> pd.DatetimeIndex:
    return pd.date_range(date(ano, *INICIO_SAFRA), date(ano, *FIM_SAFRA), freq="D", name="data")


def indicadores_safra_por_ponto(temperatura: pd.DataFrame, ano: int) -> pd.DataFrame:
    """Uma linha por ponto e dia da safra de `ano`, com os valores acumulados desde 1/abr.

    Dia sem valor (no meio da série ou depois do último dia publicado) deixa o acumulado vazio dali em
    diante: nunca interpola. Nas contagens, só um dia vazio dentro da janela da contagem a interrompe.
    """
    datas = datas_da_safra(ano)
    partes = []
    for (regiao, prefeitura, cidade), ponto in temperatura.groupby(COLUNAS_PONTO, sort=True):
        dias = ponto.set_index("data")[["tmin_c", "tmax_c"]].reindex(datas)
        saida = dias.copy()
        saida["gdd_acumulado"] = gdd_diario(dias["tmin_c"], dias["tmax_c"]).cumsum(skipna=False)
        for nome, (coluna, comparacao, limite, inicio, fim) in CONTAGENS_SAFRA.items():
            na_janela = (datas >= pd.Timestamp(date(ano, *inicio))) & (datas <= pd.Timestamp(date(ano, *fim)))
            valor = dias[coluna]
            passou = valor <= limite if comparacao == "<=" else valor >= limite
            conta = passou.astype(float).where(valor.notna())  # dia vazio na janela: vazio, não "0"
            conta = conta.where(na_janela, 0.0)
            saida[nome] = conta.cumsum(skipna=False)
        saida = saida.reset_index()
        saida.insert(1, "dia_safra", range(1, len(datas) + 1))
        saida.insert(2, "ano", ano)
        saida.insert(3, "regiao", regiao)
        saida.insert(4, "prefeitura", prefeitura)
        saida.insert(5, "cidade", cidade)
        partes.append(saida)
    return pd.concat(partes, ignore_index=True)


def indicadores_safra_varios_anos(temperatura: pd.DataFrame, anos: list[int]) -> pd.DataFrame:
    return pd.concat([indicadores_safra_por_ponto(temperatura, ano) for ano in anos], ignore_index=True)


def indicadores_por_regiao(indicadores_ponto: pd.DataFrame) -> pd.DataFrame:
    """Sul e Norte separados, sem pesos: média simples dos pontos da região, dia a dia. Se algum ponto da
    região estiver vazio no dia, a região fica vazia (média de menos pontos mudaria a conta em silêncio).
    Contagens de dias saem fracionárias: "average days per point"."""
    chaves = ["regiao", "ano", "dia_safra", "data"]
    agrupado = indicadores_ponto.groupby(chaves, sort=True)
    media = agrupado[COLUNAS_INDICADORES].mean()
    com_valor = agrupado[COLUNAS_INDICADORES].count()
    pontos = agrupado["cidade"].nunique()
    pontos_regiao = indicadores_ponto.groupby("regiao")["cidade"].nunique()
    esperado = pontos_regiao.reindex(media.index.get_level_values("regiao")).to_numpy()
    media = media.where(com_valor.eq(esperado, axis=0))
    media.insert(0, "pontos", pontos)
    return media.reset_index()


def anos_com_safra(temperatura: pd.DataFrame) -> list[int]:
    """Anos cuja safra já começou no arquivo (há dia com valor em 1/abr ou depois), do mais novo ao mais antigo."""
    com_valor = temperatura[temperatura["tmin_c"].notna() & temperatura["tmax_c"].notna()]
    no_periodo = com_valor[com_valor["data"].dt.month >= INICIO_SAFRA[0]]
    return sorted(no_periodo["data"].dt.year.unique().tolist(), reverse=True)


def tmin_tmax_sazonal(indicadores_regiao: pd.DataFrame, ano_destacado: int) -> pd.DataFrame:
    """Tmin e Tmax diárias da região em formato longo (uma linha por região, dia e variável), com todos os
    anos levados para o calendário do `ano_destacado` (`data_no_eixo`), para comparar a mesma data da safra.
    Sem fevereiro na safra, trocar o ano nunca cai num dia que não existe."""
    longo = indicadores_regiao.melt(id_vars=["regiao", "ano", "data"], value_vars=["tmin_c", "tmax_c"],
                                    var_name="variavel", value_name="valor_c")
    longo["variavel"] = longo["variavel"].map({"tmin_c": "Minimum", "tmax_c": "Maximum"})
    longo["data_no_eixo"] = pd.to_datetime({"year": ano_destacado, "month": longo["data"].dt.month,
                                            "day": longo["data"].dt.day})
    longo["destacado"] = longo["ano"] == ano_destacado
    return longo.sort_values(["regiao", "ano", "variavel", "data"]).reset_index(drop=True)


def data_do_dia_safra(dia_safra: pd.Series, ano_do_calendario: int) -> pd.Series:
    """Dia 1 da safra = 1/abr do `ano_do_calendario`; sem fevereiro na safra, o dia N cai na mesma data em
    qualquer ano."""
    return pd.Timestamp(date(ano_do_calendario, *INICIO_SAFRA)) + pd.to_timedelta(dia_safra - 1, unit="D")


def gdd_sazonal(indicadores_regiao: pd.DataFrame, ano_do_calendario: int) -> pd.DataFrame:
    """GDD acumulado da região, uma linha por região, ano e dia da safra, com todos os anos no calendário do
    `ano_do_calendario` (`data_no_eixo`)."""
    colunas = ["regiao", "ano", "dia_safra", "data", "gdd_acumulado"]
    saida = indicadores_regiao[colunas].copy()
    saida["data_no_eixo"] = data_do_dia_safra(saida["dia_safra"], ano_do_calendario)
    return saida.sort_values(["regiao", "ano", "dia_safra"]).reset_index(drop=True)


def referencia_gdd_sazonal(indicadores_regiao: pd.DataFrame, anos: list[int],
                           ano_do_calendario: int) -> pd.DataFrame | None:
    """Média do GDD acumulado dos `anos`, por região e dia da safra, no calendário do `ano_do_calendario`.
    None se algum ano pedido não estiver no arquivo (a tela mostra "data not available"; nunca média parcial)."""
    if set(anos) - set(indicadores_regiao["ano"]):
        return None
    media = media_referencia(indicadores_regiao, anos)[["regiao", "dia_safra", "anos_referencia", "gdd_acumulado"]]
    media = media.rename(columns={"gdd_acumulado": "gdd_media"})
    media["data_no_eixo"] = data_do_dia_safra(media["dia_safra"], ano_do_calendario)
    return media


def anos_referencia_padrao(ano_comparado: int) -> list[int]:
    """Os 5 anos fechados antes do ano comparado (pedido do sales): para 2026, 2021 a 2025."""
    return list(range(ano_comparado - 5, ano_comparado))


def media_referencia(indicadores_regiao: pd.DataFrame, anos: list[int]) -> pd.DataFrame:
    """Média, por região e dia da safra, dos anos pedidos (padrão: `anos_referencia_padrao`; 2018-2025, o
    período da média da GLAM, é opção). Ano pedido sem dado no dia deixa a média vazia: nunca média parcial."""
    faltando = set(anos) - set(indicadores_regiao["ano"])
    if faltando:
        raise ValueError(f"anos da referência sem dado: {sorted(faltando)}")
    recorte = indicadores_regiao[indicadores_regiao["ano"].isin(anos)]
    agrupado = recorte.groupby(["regiao", "dia_safra"], sort=True)
    media = agrupado[COLUNAS_INDICADORES].mean()
    media = media.where(agrupado[COLUNAS_INDICADORES].count().eq(len(anos)))
    media.insert(0, "anos_referencia", f"{min(anos)}-{max(anos)}")
    return media.reset_index()


SITUACAO_COMPLETA, SITUACAO_EM_ANDAMENTO = "complete", "in progress"
SITUACAO_NAO_COMECOU, SITUACAO_SEM_DADO = "not started", "not available"


def ultimo_dia_de_todos_os_pontos(temperatura: pd.DataFrame) -> pd.Timestamp:
    """Último dia em que todos os pontos têm Tmin e Tmax: se um ponto atrasar, a região para nele (média de
    menos pontos mudaria a conta em silêncio)."""
    com_valor = temperatura[temperatura["tmin_c"].notna() & temperatura["tmax_c"].notna()]
    return com_valor.groupby("cidade")["data"].max().min()


def totais_geada_calor(indicadores_regiao: pd.DataFrame, indicadores_ponto: pd.DataFrame,
                       ultimo_dia: pd.Timestamp) -> pd.DataFrame:
    """Uma linha por região, ano e contagem (`CONTAGENS_SAFRA`): dias na janela da safra, média por ponto.

    `situacao`: "complete" (janela fechada), "in progress" (conta até `ultimo_dia`, em `ate`), "not started"
    (janela começa depois do último dia) ou "not available" (algum ponto com dia vazio na janela). Nos dois
    últimos, `dias` fica vazio: nunca vira 0. `por_cidade` leva o valor de cada ponto, para a dica do mouse.
    """
    linhas = []
    for (regiao, ano), da_regiao in indicadores_regiao.groupby(["regiao", "ano"], sort=True):
        da_regiao = da_regiao.set_index("data")
        pontos = indicadores_ponto[(indicadores_ponto["regiao"] == regiao) & (indicadores_ponto["ano"] == ano)]
        for indicador, (_, _, _, inicio, fim) in CONTAGENS_SAFRA.items():
            inicio, fim = pd.Timestamp(date(ano, *inicio)), pd.Timestamp(date(ano, *fim))
            ate = min(fim, ultimo_dia)
            # O acumulado é zero antes da janela, então o valor no dia `ate` é a contagem da janela até ali.
            dias = da_regiao[indicador].get(ate, float("nan")) if ultimo_dia >= inicio else float("nan")
            if ultimo_dia < inicio:
                situacao = SITUACAO_NAO_COMECOU
            elif pd.isna(dias):
                situacao = SITUACAO_SEM_DADO
            else:
                situacao = SITUACAO_COMPLETA if ate == fim else SITUACAO_EM_ANDAMENTO
            no_dia = pontos[pontos["data"] == ate].sort_values("cidade")
            por_cidade = ", ".join(f"{c} {v:.0f}" for c, v in zip(no_dia["cidade"], no_dia[indicador])
                                   if pd.notna(v))
            linhas.append({"regiao": regiao, "ano": ano, "indicador": indicador, "dias": dias,
                           "situacao": situacao, "ate": ate if ultimo_dia >= inicio else pd.NaT,
                           "por_cidade": por_cidade if situacao != SITUACAO_NAO_COMECOU else ""})
    return pd.DataFrame(linhas)


def referencia_geada_calor(totais: pd.DataFrame, anos: list[int]) -> pd.DataFrame:
    """Média dos `anos` por região e contagem. Só com todos os anos de janela fechada; senão `dias_media`
    vazio (a tela mostra "data not available"): nunca média parcial."""
    recorte = totais[totais["ano"].isin(anos)]
    fechados = recorte[recorte["situacao"] == SITUACAO_COMPLETA]
    media = fechados.groupby(["regiao", "indicador"])["dias"].agg(["mean", "count"])
    chaves = totais[["regiao", "indicador"]].drop_duplicates()
    saida = chaves.merge(media.reset_index(), on=["regiao", "indicador"], how="left")
    saida["dias_media"] = saida["mean"].where(saida["count"] == len(anos))
    saida["anos_referencia"] = f"{min(anos)}-{max(anos)}"
    return saida[["regiao", "indicador", "anos_referencia", "dias_media"]].reset_index(drop=True)
