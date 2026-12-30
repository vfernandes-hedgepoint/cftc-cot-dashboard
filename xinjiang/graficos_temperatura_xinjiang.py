"""Gráfico de Tmin/Tmax diárias da safra (módulo Xinjiang). Recebe DataFrame e não sabe de onde veio o dado.
Sem cor fixa: a página lê as cores do tema (china_cotton_common/cores_tema.py) e passa para cá."""

import altair as alt
import pandas as pd

from xinjiang.camadas_safra_xinjiang import (LARGURA_LINHA_DESTACADA, LEGENDA_EMBAIXO, camada_fundo,
                                                     camadas_hover, cor_por_ano, eixo_x_safra, eixo_y,
                                                     finalizar_grafico_safra)

# Mesma regra nos dois modos (pedido do Rocco, 25/11/2026): cor = ano; tipo de linha = variável (máxima
# cheia, mínima tracejada). No "Single year" as duas linhas ficam na cor do ano escolhido.
VARIAVEIS_NA_ORDEM_DOS_TRACOS = ["Maximum", "Minimum"]
TRACO_CHEIO, TRACO_TRACEJADO = [1, 0], [6, 4]
ROTULO_CURTO = {"Maximum": "max", "Minimum": "min"}


def grafico_tmin_tmax_anos(sazonal: pd.DataFrame, anos_na_ordem_das_cores: list[int], anos_mostrados: list[int],
                           variaveis: list[str], cores: list[str], cor_fundo: str, cor_texto: str,
                           dominio_y: tuple[float, float], titulo: str,
                           rotulos_diretos: bool = False) -> alt.LayerChart:
    """Uma região: cada ano mostrado com a sua cor e cada variável com o seu traço (máxima cheia, mínima
    tracejada); os anos não mostrados, finos em `cor_fundo`, atrás, no mesmo calendário (`data_no_eixo`).
    Serve aos dois modos: "Single year" é um ano só em `anos_mostrados`, com `rotulos_diretos`.

    `anos_na_ordem_das_cores` é fixo (mais novo primeiro): cada ano mantém a cor quando outros entram ou
    saem da seleção, e é a mesma cor nos dois modos. `variaveis` escolhe entre "Maximum", "Minimum" ou as
    duas. `dominio_y` vem de fora para Sul e Norte usarem a mesma escala, lado a lado.
    """
    x = eixo_x_safra()
    y, escala_y = eixo_y("valor_c", "°C", dominio_y)
    das_variaveis = sazonal[sazonal["variavel"].isin(variaveis)]
    mostrados = das_variaveis["ano"].isin(anos_mostrados)
    camadas = camada_fundo(das_variaveis[~mostrados], "valor_c", ["ano:N", "variavel:N"], x, y, cor_fundo)

    cor = cor_por_ano(anos_na_ordem_das_cores, anos_mostrados, cores)
    # Legenda do traço: símbolo comprido e na cor do texto. No padrão (curto e cinza) não dava para ver a
    # diferença entre cheio e tracejado (screenshot de 25/11/2026). Só lista as variáveis mostradas.
    traco = alt.StrokeDash("variavel:N", title="Line", legend=alt.Legend(
        **LEGENDA_EMBAIXO, values=[v for v in VARIAVEIS_NA_ORDEM_DOS_TRACOS if v in variaveis], symbolType="stroke",
        symbolSize=900, symbolStrokeWidth=2, symbolStrokeColor=cor_texto),
        scale=alt.Scale(domain=VARIAVEIS_NA_ORDEM_DOS_TRACOS, range=[TRACO_CHEIO, TRACO_TRACEJADO]))
    camadas.append(alt.Chart(das_variaveis[mostrados]).mark_line(
        strokeWidth=LARGURA_LINHA_DESTACADA, invalid="break-paths-filter-domains",
    ).encode(x=x, y=y, color=cor, strokeDash=traco, detail=["ano:N", "variavel:N"]))

    if rotulos_diretos:
        # Rótulo direto no fim de cada linha (último dia com valor), além da legenda. Só com um ano: com
        # até 4 anos seriam 8 rótulos amontoados no fim de outubro.
        ultimos = (das_variaveis[mostrados & das_variaveis["valor_c"].notna()].sort_values("data")
                   .groupby(["ano", "variavel"], as_index=False).tail(1))
        camadas.append(alt.Chart(ultimos).mark_text(align="left", dx=6, color=cor_texto).encode(
            x=x, y=y, text="variavel:N"))

    # Hover: uma coluna por ano e variável, do ano mais novo para o mais antigo, máxima antes da mínima.
    selecionados = das_variaveis[mostrados].assign(
        coluna=lambda d: d["variavel"].map(ROTULO_CURTO) + "_" + d["ano"].astype(str))
    largo = selecionados.pivot_table(index="data_no_eixo", columns="coluna", values="valor_c").reset_index()
    colunas_y = [(f"{ROTULO_CURTO[v]}_{ano}", f"{ano} {ROTULO_CURTO[v]} (°C)")
                 for ano in anos_na_ordem_das_cores if ano in anos_mostrados
                 for v in VARIAVEIS_NA_ORDEM_DOS_TRACOS if f"{ROTULO_CURTO[v]}_{ano}" in largo.columns]
    camadas += camadas_hover(largo, colunas_y, x, escala_y, ".1f", cor_fundo)
    return finalizar_grafico_safra(camadas, titulo)
