"""Só o que já quebrou, ou quebraria, sem ninguém perceber no gráfico de Tmin/Tmax (o layout não é testado)."""

from pathlib import Path

from xinjiang.analise_temperatura_xinjiang import (indicadores_por_regiao, indicadores_safra_varios_anos,
                                                           tmin_tmax_sazonal)
from xinjiang.arquivo_temperatura_xinjiang import ler_temperatura_xinjiang
from xinjiang.graficos_temperatura_xinjiang import grafico_tmin_tmax_anos

RECORTE_TEMPERATURA = Path(__file__).parent / "fixtures" / "xinjiang" / "temperatura_xinjiang_recorte.csv"
NORTE = "North (Junggar)"
CORES_TESTE = ["#000001", "#000002", "#000003", "#000004", "#000005", "#000006", "#000007", "#000008"]
COR_FUNDO, COR_TEXTO = "#00000f", "#00000e"
AMBAS = ["Maximum", "Minimum"]


def sazonal_do_norte(anos: list[int], ano_do_calendario: int):
    regiao = indicadores_por_regiao(indicadores_safra_varios_anos(ler_temperatura_xinjiang(RECORTE_TEMPERATURA),
                                                                  anos))
    sazonal = tmin_tmax_sazonal(regiao, ano_do_calendario)
    return sazonal[sazonal["regiao"] == NORTE]


def spec(anos_com_cor: list[int], mostrados: list[int], variaveis=AMBAS, rotulos_diretos=False) -> dict:
    return grafico_tmin_tmax_anos(sazonal_do_norte(anos_com_cor, mostrados[0]), anos_com_cor, mostrados, variaveis,
                                  CORES_TESTE, COR_FUNDO, COR_TEXTO, (-5.0, 45.0), NORTE,
                                  rotulos_diretos=rotulos_diretos).to_dict()


def camada_das_linhas_coloridas(spec_grafico: dict) -> dict:
    return next(camada for camada in spec_grafico["layer"]
                if camada.get("mark", {}).get("type") == "line" and "color" in camada.get("encoding", {}))


def test_sem_padding_explicito_para_ocupar_a_coluna():
    # Bug (25/11/2026): com `padding` explícito o gráfico parava em ~300 px dentro de st.columns.
    assert "padding" not in spec([2025, 2024], [2025], rotulos_diretos=True)


def test_rotulo_direto_usa_a_cor_de_texto_recebida():
    # Bug (25/11/2026): sem cor, o rótulo "Maximum"/"Minimum" saía preto no fundo escuro.
    textos = [camada for camada in spec([2025, 2024], [2025], rotulos_diretos=True)["layer"]
              if isinstance(camada.get("mark"), dict) and camada["mark"].get("type") == "text"]
    assert textos and all(camada["mark"]["color"] == COR_TEXTO for camada in textos)


def test_cor_segue_o_ano_e_nao_a_selecao_nem_o_modo():
    # A cor é do ano: tirar 2025 da seleção não repinta 2023, e 2023 sozinho ("Single year") tem a mesma cor.
    anos_com_cor = [2025, 2024, 2023, 2022, 2021]
    for mostrados, rotulos in (([2025, 2023], False), ([2023], False), ([2023], True)):
        escala = camada_das_linhas_coloridas(spec(anos_com_cor, mostrados, rotulos_diretos=rotulos))
        escala = escala["encoding"]["color"]["scale"]
        assert escala["domain"] == anos_com_cor
        assert escala["range"][anos_com_cor.index(2023)] == "#000003"


def test_maxima_cheia_e_minima_tracejada():
    escala = camada_das_linhas_coloridas(spec([2025, 2024], [2025, 2024]))["encoding"]["strokeDash"]["scale"]
    tracos = dict(zip(escala["domain"], escala["range"]))
    assert tracos["Maximum"] == [1, 0] and tracos["Minimum"] != [1, 0]


def test_legenda_do_traco_visivel_e_so_com_o_que_aparece():
    # Bug (25/11/2026): símbolo curto e cinza (cheio x tracejado indistinguível) e "Minimum" na legenda com
    # "Show: Maximum".
    legenda = camada_das_linhas_coloridas(spec([2025, 2024], [2025], ["Maximum"]))["encoding"]["strokeDash"]["legend"]
    assert legenda["values"] == ["Maximum"]
    assert legenda["symbolStrokeColor"] == COR_TEXTO and legenda["symbolType"] == "stroke"


def test_texto_dos_outros_anos_nao_vira_intervalo_com_buraco():
    # Bug (25/11/2026): com 2021 e 2023 selecionados, o texto dizia "the other years (2018–2024)".
    from xinjiang.textos_tela_xinjiang import outros_anos_em_texto
    anos = list(range(2026, 2017, -1))
    assert "(2018, 2019, 2020, 2022, 2024)" in outros_anos_em_texto(anos, [2026, 2025, 2023, 2021])
    assert "(2018–2025)" in outros_anos_em_texto(anos, [2026])


def test_titulo_do_eixo_y_alinhado_a_esquerda():
    # Bug (25/11/2026): título comprido alinhado à direita ("GDD (°C·days)") empurrava a área do gráfico.
    from xinjiang.camadas_safra_xinjiang import eixo_y
    eixo = eixo_y("gdd_acumulado", "GDD (°C·days)", (0.0, 3000.0))[0].to_dict()["axis"]
    assert eixo["titleAlign"] == "left" and eixo["titleAngle"] == 0


def test_legendas_embaixo_para_nao_embolar_com_o_titulo_do_eixo():
    # Bug (01/12/2026): com a legenda em cima, "Days (avg per point)" saía embolado com ela. As legendas dos
    # três gráficos usam a mesma regra (cor por ano e traço aqui; a da média no gráfico 3).
    camada = camada_das_linhas_coloridas(spec([2025, 2024], [2025]))["encoding"]
    for canal in ("color", "strokeDash"):
        assert camada[canal]["legend"]["orient"] == "bottom"
        assert camada[canal]["legend"]["direction"] == "horizontal"
