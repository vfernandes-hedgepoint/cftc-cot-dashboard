"""Contas da neve nas cabeceiras dos rios de Xinjiang (Step 3): recorte do inverno, calendário do eixo e média
de referência.

Funções puras: recebem o DataFrame do arquivo (`arquivo_neve_xinjiang`) e não sabem de onde ele veio.
Regras e decisões provisórias: xinjiang/AGUA.md, "Decisões provisórias do Claude (revisar)".
"""

from datetime import date

import pandas as pd

# Inverno de 1/out a 30/jun: a neve que cai de outubro em diante derrete na primavera e no começo do verão, quando
# a safra é irrigada. O inverno leva o número da safra que alimenta: "2027" = out/2026 a jun/2027.
INICIO_INVERNO = (10, 1)
FIM_INVERNO = (6, 30)
# O eixo usa um calendário fixo sem 29/fev (out/2001 a jun/2002): todos os invernos caem nas mesmas datas. O
# 29/fev sai do gráfico e da média (registrado no README).
ANO_EIXO_OUTONO, ANO_EIXO_PRIMAVERA = 2001, 2002
FOLGA_EIXO_NEVE = 1.08


def ano_da_safra(datas: pd.Series) -> pd.Series:
    """Safra que o inverno da data alimenta: out-dez contam para o ano seguinte; jan-jun, para o próprio ano."""
    return datas.dt.year + (datas.dt.month >= INICIO_INVERNO[0]).astype(int)


def no_inverno(datas: pd.Series) -> pd.Series:
    mes = datas.dt.month
    return (mes >= INICIO_INVERNO[0]) | (mes <= FIM_INVERNO[0])


def data_no_eixo_do_inverno(datas: pd.Series) -> pd.Series:
    """A mesma data no calendário fixo do eixo (out-dez em 2001, jan-jun em 2002). Não aceita 29/fev."""
    ano = datas.dt.month.ge(INICIO_INVERNO[0]).map({True: ANO_EIXO_OUTONO, False: ANO_EIXO_PRIMAVERA})
    return pd.to_datetime({"year": ano, "month": datas.dt.month, "day": datas.dt.day})


def neve_inverno_sazonal(neve: pd.DataFrame) -> pd.DataFrame:
    """Os dias de inverno de todos os anos, com `ano` (a safra alimentada) e `data_no_eixo`. Sem o 29/fev."""
    datas = neve["data"]
    fica = no_inverno(datas) & ~((datas.dt.month == 2) & (datas.dt.day == 29))
    saida = neve[fica].copy()
    saida["ano"] = ano_da_safra(saida["data"])
    saida["data_no_eixo"] = data_no_eixo_do_inverno(saida["data"])
    return saida.sort_values(["regiao", "rio", "ano", "data"]).reset_index(drop=True)


def invernos_no_arquivo(sazonal: pd.DataFrame) -> list[int]:
    """Invernos com algum dia com valor, do mais novo ao mais antigo."""
    return sorted(sazonal.loc[sazonal["neve_cm"].notna(), "ano"].unique().tolist(), reverse=True)


def inverno_em_andamento(sazonal: pd.DataFrame, anos_com_cor: list[int], mostrados: list[int]) -> int | None:
    """O inverno que alimenta a safra seguinte à mais nova do seletor (ainda sem safra, por isso fora do
    seletor). Entra no gráfico quando a safra mais nova está marcada; None se não houver ou ela não estiver."""
    invernos = invernos_no_arquivo(sazonal)
    if not invernos or not anos_com_cor or anos_com_cor[0] not in mostrados or invernos[0] <= anos_com_cor[0]:
        return None
    return invernos[0]


def referencia_neve_sazonal(sazonal: pd.DataFrame, anos: list[int]) -> pd.DataFrame | None:
    """Média simples da neve dos `anos`, por rio e dia do eixo: cada inverno pesa igual, como no GDD e no NDVI.
    None se algum inverno pedido não tiver nenhum dia no arquivo (a tela mostra "data not available"). Dia sem
    valor em algum dos anos fica vazio: nunca média parcial."""
    if set(anos) - set(invernos_no_arquivo(sazonal)):
        return None
    dos_anos = sazonal[sazonal["ano"].isin(anos)]
    agrupado = dos_anos.groupby(["regiao", "rio", "data_no_eixo"], sort=True)["neve_cm"]
    media = agrupado.mean().where(agrupado.count() == len(anos)).rename("neve_cm_media").reset_index()
    media["anos_referencia"] = f"{min(anos)}-{max(anos)}"
    return media


def dominio_y_neve(sazonal_do_rio: pd.DataFrame) -> tuple[float, float] | None:
    """De 0 ao maior valor do rio em todos os invernos do arquivo: o mesmo eixo para qualquer ano escolhido. Cada
    rio tem o seu: a neve vai de ~10 cm (Manas) a mais de 1 m (Sary-Jaz)."""
    valores = sazonal_do_rio["neve_cm"].dropna()
    if valores.empty:
        return None
    return 0.0, max(float(valores.max()), 1.0) * FOLGA_EIXO_NEVE


def dominio_x_inverno() -> tuple[pd.Timestamp, pd.Timestamp]:
    return (pd.Timestamp(date(ANO_EIXO_OUTONO, *INICIO_INVERNO)),
            pd.Timestamp(date(ANO_EIXO_PRIMAVERA, *FIM_INVERNO)))
