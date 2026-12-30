"""Filtro das notícias por palavras-chave (em inglês e em chinês). Funções puras: recebem e devolvem DataFrame.

A lista padrão é decisão provisória do Claude (README do módulo): o BACKLOG pede a lista do Rocco e do sales.
"""

import re

import pandas as pd

# (termo, idioma). Chinês: termos do mercado (reserva, inspeção, quotas, preços), não só "棉花", porque manchete
# chinesa costuma citar 储备棉 ou 郑棉 sem escrever 棉花.
PALAVRAS_CHAVE_PADRAO_NOTICIAS = [
    ("cotton", "en"), ("Xinjiang", "en"), ("state reserve", "en"), ("ginning", "en"), ("yarn", "en"),
    ("textile", "en"), ("Cotlook", "en"), ("import quota", "en"), ("CZCE", "en"), ("ICE", "en"),
    ("棉花", "zh"), ("新疆棉", "zh"), ("储备棉", "zh"), ("轮出", "zh"), ("轮入", "zh"), ("抛储", "zh"),
    ("公检", "zh"), ("皮棉", "zh"), ("籽棉", "zh"), ("棉纱", "zh"), ("纺织", "zh"), ("郑棉", "zh"),
    ("配额", "zh"), ("滑准税", "zh"), ("目标价格", "zh"), ("棉花价格指数", "zh"),
]
# Tradução em inglês de cada termo chinês da lista padrão, mostrada ao passar o mouse (tabela do Rocco,
# 15/12/2026). Termo chinês novo na lista padrão precisa entrar aqui também (o teste confere).
TRADUCOES_TERMOS_CHINESES = {
    "棉花": "cotton", "新疆棉": "Xinjiang cotton", "储备棉": "state reserve cotton", "轮出": "reserve sales",
    "抛储": "reserve sales (release)", "轮入": "reserve purchases", "公检": "official fibre inspection",
    "皮棉": "lint cotton", "籽棉": "seed cotton", "棉纱": "cotton yarn", "纺织": "textile",
    "郑棉": "Zhengzhou cotton futures", "配额": "import quota", "滑准税": "sliding-scale import duty",
    "目标价格": "target price (subsidy)", "棉花价格指数": "cotton price index",
}
SEPARADORES_TERMOS_DIGITADOS = re.compile(r"[,，、;；\n]+")


def _padrao_do_termo(termo: str) -> re.Pattern:
    """Chinês não separa palavras: casa em qualquer ponto. Sigla toda em maiúscula (ICE, CZCE): palavra inteira e
    maiúscula, senão "ICE" casaria "price" e "ICAC". Demais termos: começo de palavra, sem caixa ("cotton" casa
    "Cottonseed", não "accotton"). Limite de palavra = "sem letra ou número ao lado", e não \b, para termo que
    começa ou termina com sinal ("$550", "(USDA)") também casar."""
    if re.search(r"[一-鿿]", termo):
        return re.compile(re.escape(termo))
    if termo.isupper() and len(termo) <= 5:
        return re.compile(rf"(?<!\w){re.escape(termo)}(?!\w)")
    return re.compile(rf"(?<!\w){re.escape(termo)}", re.IGNORECASE)


def termos_no_titulo(titulo: str, termos: list[str]) -> list[str]:
    return [termo for termo in termos if _padrao_do_termo(termo).search(titulo)]


def ler_termos_digitados(texto: str) -> list[str]:
    """Termos colados na tela, separados por vírgula, ponto e vírgula, 、 ou linha (vírgula chinesa também)."""
    termos = (parte.strip() for parte in SEPARADORES_TERMOS_DIGITADOS.split(texto or ""))
    return list(dict.fromkeys(termo for termo in termos if termo))


def filtrar_noticias_por_palavras_chave(noticias: pd.DataFrame, termos: list[str]) -> pd.DataFrame:
    """Só as notícias cujo título tem algum dos termos, com a coluna `termos_encontrados`. Sem termo, nenhuma."""
    encontrados = noticias["titulo"].map(lambda titulo: termos_no_titulo(titulo, termos))
    saida = noticias.assign(termos_encontrados=encontrados.map(", ".join))
    return saida[encontrados.map(bool)].reset_index(drop=True)
