"""Contas do módulo China, sem Streamlit: funções puras sobre o DataFrame do arquivo."""

import numpy as np
import pandas as pd

ANO_COMERCIAL = "comercial"  # ago-jul, como USDA/WASDE
ANO_CIVIL = "civil"          # jan-dez, como a GACC publica
MESES_EM_INGLES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MES_INICIAL_ANO_COMERCIAL = 8


def ordem_dos_meses(tipo_ano: str) -> list[str]:
    """Rótulos dos meses na ordem do ano escolhido (eixo x do acumulado)."""
    if tipo_ano == ANO_CIVIL:
        return MESES_EM_INGLES
    inicio = MES_INICIAL_ANO_COMERCIAL - 1
    return MESES_EM_INGLES[inicio:] + MESES_EM_INGLES[:inicio]


def _toneladas_em_float(serie: pd.Series) -> pd.Series:
    # Int64 com vazio vira float com NaN: o Altair e as somas tratam NaN, não o pd.NA.
    return pd.Series(serie.to_numpy(dtype=float, na_value=np.nan), index=serie.index)


def rotulo_ano_comercial(mes: pd.Timestamp) -> str:
    inicio = mes.year if mes.month >= MES_INICIAL_ANO_COMERCIAL else mes.year - 1
    return f"{inicio}/{(inicio + 1) % 100:02d}"


def _acumulado_civil_com_comtrade(base: pd.DataFrame) -> tuple[list[float], list[bool]]:
    """Acumulado oficial da GACC; no mês em que ela não publicou, o último acumulado oficial + os meses
    seguintes (Comtrade), marcado como calculado. Sem como encadear (mês vazio no meio), fica vazio."""
    valores, calculados = [], []
    corrente, ano_corrente = None, None
    for mes, oficial, volume in zip(base["mes"], base["acumulado_ano_toneladas"], base["volume_toneladas"]):
        if mes.year != ano_corrente:
            # o ano civil parte do zero em janeiro; série que começa no meio do ano não tem de onde partir
            ano_corrente, corrente = mes.year, (0.0 if mes.month == 1 else None)
        if pd.notna(oficial):
            corrente = float(oficial)
            valores.append(corrente)
            calculados.append(False)
        elif corrente is not None and pd.notna(volume):
            corrente += float(volume)
            valores.append(corrente)
            calculados.append(True)
        else:
            corrente = None
            valores.append(np.nan)
            calculados.append(False)
    return valores, calculados


def acumulado_por_ano(df: pd.DataFrame, tipo_ano: str) -> pd.DataFrame:
    """Uma linha por mês com o acumulado do ano até ele: colunas mes, ano, mes_rotulo, posicao_no_ano,
    acumulado_toneladas, acumulado_calculado. Mês sem acumulado fica com valor vazio: o gráfico quebra a
    linha ali em vez de ligar os vizinhos como se houvesse dado.

    - ano civil: o acumulado publicado pela GACC (bate com a página dela). Onde ela não publicou
      (jan/2020, set-out/2024), último acumulado oficial + meses do Comtrade, com acumulado_calculado=True
      (pedido do Rocco, 24/11/2026: a tela marca esses pontos de outro jeito);
    - ano comercial: soma dos meses (GACC arredondada a 10 mil t + Comtrade nos buracos). A soma para no
      1º mês vazio, e o ano que começa antes da série (2017/18) fica de fora. A tela já avisa que é soma,
      então acumulado_calculado fica False.
    """
    base = df[["mes", "volume_toneladas", "acumulado_ano_toneladas"]].sort_values("mes").copy()
    base["mes_rotulo"] = [MESES_EM_INGLES[m.month - 1] for m in base["mes"]]
    base["posicao_no_ano"] = [ordem_dos_meses(tipo_ano).index(r) + 1 for r in base["mes_rotulo"]]
    if tipo_ano == ANO_CIVIL:
        base["ano"] = base["mes"].dt.year.astype(str)
        base["acumulado_toneladas"], base["acumulado_calculado"] = _acumulado_civil_com_comtrade(base)
    elif tipo_ano == ANO_COMERCIAL:
        base["ano"] = [rotulo_ano_comercial(m) for m in base["mes"]]
        anos_completos_no_inicio = set(base.loc[base["posicao_no_ano"] == 1, "ano"])
        base = base[base["ano"].isin(anos_completos_no_inicio)].copy()
        volume = _toneladas_em_float(base["volume_toneladas"])
        # depois do 1º mês vazio, o acumulado do ano não existe mais
        ainda_completo = volume.notna().astype(int).groupby(base["ano"]).cummin().astype(bool)
        base["acumulado_toneladas"] = volume.fillna(0).groupby(base["ano"]).cumsum().where(ainda_completo)
        base["acumulado_calculado"] = False
    else:
        raise ValueError(f"tipo de ano desconhecido: {tipo_ano}")
    colunas = ["mes", "ano", "mes_rotulo", "posicao_no_ano", "acumulado_toneladas", "acumulado_calculado"]
    return base[colunas].reset_index(drop=True)


def anos_mais_recentes(acumulado: pd.DataFrame, quantos: int) -> list[str]:
    """Os `quantos` anos mais recentes com algum acumulado, do mais novo para o mais antigo."""
    com_dado = acumulado.loc[acumulado["acumulado_toneladas"].notna(), "ano"].unique()
    return sorted(com_dado, reverse=True)[:quantos]
