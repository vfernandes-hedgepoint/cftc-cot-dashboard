"""Índice da neve por região (pedido do Rocco, 15/12/2026): cada rio em % da sua própria média dos 5 invernos
para aquele dia, e a média desses % entre os rios da região ("South: 76% of normal snow").

Por que %: as escalas vão de ~10 cm (Manas) a mais de 1 m (Sary-Jaz); uma média simples em cm seria dominada
pelos rios fundos. Regra da média perto de zero (aprovada pelo Rocco em 15/12/2026, AGUA.md): o % do rio só
existe no dia em que a média dele for pelo menos 10% do pico da própria curva média; o % da região só existe
quando todos os rios dela têm %; o % não tem teto.

Funções puras: recebem os DataFrames de `analise_neve_xinjiang` e não sabem de onde vieram.
"""

import pandas as pd

# 10% e não 5% nem 20% (simulação de 15/12/2026, AGUA.md): com 5% ainda há rio a 1.900%; com 20% o índice perde a
# chegada da neve e o derretimento.
PISO_FRACAO_DO_PICO = 0.10


def indice_neve_por_rio(sazonal: pd.DataFrame, referencia: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por rio, inverno e dia do eixo, com `pct_do_normal` = 100 × neve / média do dia. Vazio (NaN)
    quando falta a neve ou a média, ou quando a média do dia fica abaixo do piso do rio (`PISO_FRACAO_DO_PICO` ×
    o maior valor da curva média daquele rio)."""
    media = referencia[["regiao", "rio", "data_no_eixo", "neve_cm_media"]].copy()
    media["piso_cm"] = media.groupby("rio")["neve_cm_media"].transform("max") * PISO_FRACAO_DO_PICO
    saida = sazonal.merge(media, on=["regiao", "rio", "data_no_eixo"], how="left")
    # Média zero com pico zero (rio sem neve nenhuma na referência) também fica de fora: não há o que comparar.
    valido = (saida["neve_cm_media"] >= saida["piso_cm"]) & (saida["neve_cm_media"] > 0)
    saida["pct_do_normal"] = (100 * saida["neve_cm"] / saida["neve_cm_media"]).where(valido)
    return saida


def indice_neve_por_regiao(por_rio: pd.DataFrame) -> pd.DataFrame:
    """Média simples dos % dos rios da região, por inverno e dia do eixo. Só quando todos os rios da região têm
    %: com um a menos, a composição mudaria de um dia para o outro e criaria salto que não é neve (a mesma regra
    de "nunca média parcial" da média de referência)."""
    rios_na_regiao = por_rio.groupby("regiao")["rio"].nunique().rename("rios_na_regiao")
    agrupado = por_rio.groupby(["regiao", "ano", "data_no_eixo"], sort=True)["pct_do_normal"]
    saida = pd.DataFrame({"pct_do_normal": agrupado.mean(), "rios_com_pct": agrupado.count()}).reset_index()
    saida = saida.merge(rios_na_regiao, on="regiao")
    saida["pct_do_normal"] = saida["pct_do_normal"].where(saida["rios_com_pct"] == saida["rios_na_regiao"])
    return saida


def ultimo_dia_do_inverno(por_regiao: pd.DataFrame, por_rio: pd.DataFrame, regiao: str,
                          ano: int) -> tuple[pd.Timestamp, float] | None:
    """O último dia do inverno `ano` em que todos os rios da região têm neve no arquivo, e o índice desse dia
    (NaN se a média de algum rio estiver abaixo do piso). None se o inverno não tiver dia completo."""
    do_inverno = por_rio[(por_rio["regiao"] == regiao) & (por_rio["ano"] == ano)]
    completos = do_inverno.groupby("data_no_eixo")["neve_cm"].apply(lambda s: s.notna().all())
    completos = completos[completos]
    if completos.empty:
        return None
    dia = completos.index.max()
    linha = por_regiao[(por_regiao["regiao"] == regiao) & (por_regiao["ano"] == ano)
                       & (por_regiao["data_no_eixo"] == dia)]
    data_real = do_inverno.loc[do_inverno["data_no_eixo"] == dia, "data"].iloc[0]
    return data_real, float(linha["pct_do_normal"].iloc[0]) if not linha.empty else float("nan")


def dominio_y_indice(por_regiao: pd.DataFrame) -> tuple[float, float] | None:
    """De 0 ao maior % de todas as regiões e invernos do arquivo, com folga e nunca abaixo de 150% (para a linha
    dos 100% não ficar no topo): Sul e Norte lado a lado na mesma escala, qualquer que seja o ano escolhido."""
    valores = por_regiao["pct_do_normal"].dropna()
    if valores.empty:
        return None
    return 0.0, max(float(valores.max()) * 1.08, 150.0)
