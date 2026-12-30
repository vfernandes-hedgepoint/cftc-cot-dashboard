"""Cores dos gráficos das páginas da China e de Xinjiang no site do Vitor.

Na vitrine de origem, as cores ficavam só no .streamlit/config.toml (tema escuro) e o código as lia com
st.get_option. O site do Vitor não tem config.toml: o tema segue o claro/escuro do navegador, e st.get_option devolve
None para essas opções. Aqui: a opção do tema quando alguém a declarar; se não, a paleta da vitrine (skill dataviz,
ordem fixa para manter cores vizinhas distinguíveis para daltônicos), com texto e cinza pelo modo que o navegador
está usando (st.context.theme.type).
"""

import streamlit as st

PALETA_CATEGORICA = ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#0ca30c", "#9085e9", "#e66767"]
RAMPA_AZUL = ["#cde2fb", "#b7d3f6", "#9ec5f4", "#86b6ef", "#6da7ec", "#5598e7", "#3987e5", "#2a78d6", "#256abf",
              "#1c5cab"]
# Rios do mapa de Xinjiang: passo 450 da rampa, claro o bastante para a linha fina aparecer no fundo do mapa.
AZUL_AGUA = "#6da7ec"
# Texto e cinza padrão do Streamlit em cada modo: o tema do Streamlit não pinta o mark_text do Altair, e um rótulo
# com a cor do outro modo some no fundo (o mesmo defeito da linha preta do ano atual no modo escuro).
TEXTO_POR_MODO = {"dark": "#fafafa", "light": "#31333f"}
CINZA_POR_MODO = {"dark": "#555867", "light": "#bfc5d3"}

_PADRAO_SEM_MODO = {"chartCategoricalColors": PALETA_CATEGORICA, "chartSequentialColors": RAMPA_AZUL,
                    "blueColor": AZUL_AGUA}


def modo_do_tema() -> str:
    """"light" ou "dark". O Streamlit avisa que o tipo pode faltar na primeira carga da sessão: aí, "light", o
    padrão do navegador sem preferência."""
    tipo = getattr(getattr(st.context, "theme", None), "type", None)
    return tipo if tipo in TEXTO_POR_MODO else "light"


def cor_do_tema(opcao: str):
    """Valor de theme.<opcao> se declarado; senão, o padrão da vitrine (lista para as paletas, texto para o resto)."""
    valor = st.get_option(f"theme.{opcao}")
    if valor:
        return valor
    if opcao == "textColor":
        return TEXTO_POR_MODO[modo_do_tema()]
    if opcao == "grayColor":
        return CINZA_POR_MODO[modo_do_tema()]
    return _PADRAO_SEM_MODO[opcao]
