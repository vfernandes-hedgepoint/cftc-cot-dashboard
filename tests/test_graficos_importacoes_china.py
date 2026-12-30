"""Só o que já quebrou sem ninguém perceber nos gráficos (o layout não é testado)."""

from pathlib import Path

from china_imports.arquivo_importacoes_china import ler_importacoes_china
from china_imports.graficos_importacoes_china import grafico_importacoes_mensais

RECORTE = Path(__file__).parent / "fixtures" / "china_imports" / "importacoes_china_recorte_2024_2025.csv"


def test_barras_mensais_nao_empilham():
    # Bug (24/11/2026): barra empilhada + canto arredondado + zoom ligado à escala deixava o gráfico em
    # branco no navegador, com o AppTest passando. Cada mês tem uma fonte só: não há o que empilhar.
    spec = grafico_importacoes_mensais(ler_importacoes_china(RECORTE), "#000001", "#000002").to_dict()
    assert spec["encoding"]["y"]["stack"] is None
