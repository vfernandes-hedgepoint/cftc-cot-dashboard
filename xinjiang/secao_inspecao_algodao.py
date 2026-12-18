"""Seção do volume inspecionado (公检, total nacional) da página de Xinjiang, depois do NDVI (decisão do Rocco,
15/12/2026): último valor, data de corte e link; o acumulado por safra no eixo de dias desde 1º de setembro; o ritmo
entre capturas; o % da estimativa do USDA. Segue o seletor de anos do topo: o ano algodoeiro N é a colheita da
safra N. Lê só os arquivos de data/processed/china_production/ (robô do cottonchina, Internet Archive e USDA)."""

import pandas as pd
import streamlit as st

from china_cotton_common.avisos_tela import AVISO_LEGAL, SEM_DADO
from xinjiang.analise_inspecao_algodao import (JANELA_DIAS_RITMO_COMPARAVEL, LIMIAR_ALERTA_RITMO_PCT,
                                                       MAXIMO_DIAS_ENTRE_CORTES_RITMO, ORIGEM_ARCHIVE,
                                                       alerta_ritmo_inspecao, percentual_da_estimativa_usda,
                                                       pontos_inspecao, ritmo_com_comparacao)
from xinjiang.arquivo_inspecao_algodao import (CAMINHO_INSPECAO_ALGODAO, ROTULO_INSPECAO_ALGODAO,
                                                       ler_inspecao_algodao)
from xinjiang.arquivo_inspecao_algodao_archive import (CAMINHO_INSPECAO_ALGODAO_ARCHIVE,
                                                               ler_inspecao_algodao_archive)
from xinjiang.arquivo_producao_usda_china import CAMINHO_PRODUCAO_USDA_CHINA, ler_producao_usda_china
from xinjiang.graficos_inspecao_algodao import grafico_inspecao_safras

# Nota curta pedida pelo Rocco em 08/12/2026 (PRODUCAO.md): nunca "production".
NOTA_TERMOMETRO_TELA = ("A gauge of how the crop is coming in, not production itself: it counts cotton officially "
                        "inspected so far this season.")


@st.cache_data(show_spinner=False)
def _ler_em_cache(_caminho, nome: str, modificado_em: float, _leitor):
    # Nome e `modificado_em` são a chave do cache: arquivo regravado (pelo robô ou pelos scripts) é relido. O leitor
    # fica fora da chave (o Streamlit não sabe guardar função nela); cada arquivo tem um leitor só.
    return _leitor(_caminho)


def _ler(caminho, leitor):
    return _ler_em_cache(caminho, caminho.name, caminho.stat().st_mtime, leitor) if caminho.exists() else None


def secao_inspecao(anos_com_cor: list[int], mostrados: list[int], categoricas: list[str], cor_fundo: str,
                   cor_texto: str) -> None:
    st.subheader(ROTULO_INSPECAO_ALGODAO)
    st.caption(NOTA_TERMOMETRO_TELA)
    robo = _ler(CAMINHO_INSPECAO_ALGODAO, ler_inspecao_algodao)
    archive = _ler(CAMINHO_INSPECAO_ALGODAO_ARCHIVE, ler_inspecao_algodao_archive)
    usda = _ler(CAMINHO_PRODUCAO_USDA_CHINA, ler_producao_usda_china)
    if robo is None or robo.empty:
        st.info(f"China cotton inspection volume: {SEM_DADO}.")
        return
    pontos = pontos_inspecao(robo, archive)
    ultimo = robo.sort_values("data_corte").iloc[-1]
    ano = int(ultimo["ano_algodao"])
    estimativa = percentual_da_estimativa_usda(float(ultimo["mil_toneladas_china"]), usda, ano)

    coluna_valor, coluna_usda = st.columns(2)
    coluna_valor.metric(f"China, {ano}/{(ano + 1) % 100:02d} cotton year, to {ultimo['data_corte']:%b %d, %Y}",
                        f"{ultimo['mil_toneladas_china']:,.1f} thousand t")
    coluna_valor.caption(f"Cut-off {ultimo['data_corte']:%Y-%m-%d}; published {ultimo['data_publicacao']} (Beijing "
                         f"time). [Source headline]({ultimo['link_noticia']}). Xinjiang alone and bales: {SEM_DADO}.")
    if estimativa is None:
        coluna_usda.metric("Share of the USDA production estimate", SEM_DADO)
    else:
        pct, linha = estimativa
        coluna_usda.metric(f"Share of the USDA production estimate for {ano}/{(ano + 1) % 100:02d} (estimate)",
                           f"{pct:.0f}%")
        coluna_usda.caption(f"Inspected so far ÷ USDA estimate of China's production, {linha['mil_toneladas']:,.1f} "
                            f"thousand t ({linha['mil_fardos_480lb']:,.0f} thousand 480-lb bales, PSD update "
                            f"{linha['atualizacao_psd']}). An estimate, not Chinese official data; the share is ours.")

    rotulo_usda = None if estimativa is None else (float(estimativa[1]["mil_toneladas"]),
                                                   f"USDA estimate {ano}/{(ano + 1) % 100:02d} (estimate)")
    # width="stretch" explícito, como nos outros gráficos da página.
    st.altair_chart(grafico_inspecao_safras(pontos, anos_com_cor, mostrados, categoricas, cor_fundo, cor_texto,
                                            rotulo_usda, "Cumulative inspection volume by cotton year"),
                    width="stretch")
    anos_archive = sorted(set(pontos.loc[pontos["origem"] == ORIGEM_ARCHIVE, "ano_algodao"]))
    st.caption(
        f"Cotton year N = September of N to August of N+1, the harvest of the season N shown above (same color). "
        f"The {ano}/{(ano + 1) % 100:02d} line joins the robot's daily captures. Earlier years "
        f"({', '.join(map(str, anos_archive)) or SEM_DADO}) are loose points: the only headlines found in the "
        "Internet Archive's copies of the home page, never joined by a line. Years not selected above: gray points. "
        "Dashed line: USDA production estimate for the current year (an estimate). Hover for each point.")
    _tabela_ritmo(pontos, ano)
    st.caption(_rodape_inspecao(robo, archive, usda))


def _safra(ano: int) -> str:
    return f"{ano}/{(ano + 1) % 100:02d}"


def frase_alerta_ritmo(alerta: dict, ano: int) -> str:
    """O texto do aviso. Diz contra o quê comparou (pedido do Rocco, 15/12/2026): com uma safra só, qual e "only
    comparable point"; com mais, a média e quantas."""
    linha = alerta["linha"]
    atual = (f"{_safra(ano)}, {linha['inicio']:%b %d} → {linha['fim']:%b %d}: {linha['mil_t_por_dia']:.1f} "
             "thousand t/day")
    if alerta["tipo"] == "sem_historico":
        return (f"Ginning pace: not enough history to compare ({atual}; no earlier season has two archived "
                "headlines close enough to this date).")
    referencia = alerta["referencia"]
    cada = "; ".join(f"{_safra(int(r.ano_algodao))}, {r.inicio:%b %d} → {r.fim:%b %d}: {r.mil_t_por_dia:.1f}"
                     for r in referencia.itertuples())
    sentido = "slower" if alerta["tipo"] == "lento" else "faster"
    contra = (f"{_safra(int(referencia['ano_algodao'].iloc[0]))} at this date (only comparable point)"
              if len(referencia) == 1 else
              f"the average of {len(referencia)} earlier seasons at this date "
              f"({alerta['media_referencia']:.1f} thousand t/day)")
    return (f"Ginning pace {abs(alerta['diferenca_pct']):.0f}% {sentido} than {contra}. {atual}; {cada}. Shown when "
            f"the gap is more than {LIMIAR_ALERTA_RITMO_PCT:.0f}%; measured by officially inspected cotton, a proxy "
            "for ginning.")


def _alerta_ritmo(pontos: pd.DataFrame, ano: int) -> None:
    """Aviso automático (pedido de 15/12/2026) sobre o ritmo mais recente, antes da tabela."""
    alerta = alerta_ritmo_inspecao(pontos, ano)
    if alerta is None:
        return
    (st.info if alerta["tipo"] == "sem_historico" else st.warning)(frase_alerta_ritmo(alerta, ano))

def _tabela_ritmo(pontos: pd.DataFrame, ano: int) -> None:
    ritmo = ritmo_com_comparacao(pontos, ano)
    st.markdown("**Pace between captures** (thousand t per day = change ÷ days between cut-off dates)")
    if ritmo.empty:
        st.info(f"Pace: {SEM_DADO} (needs two captures).")
        return
    _alerta_ritmo(pontos, ano)
    tabela = pd.DataFrame({
        "Period": [f"{a:%b %d} → {b:%b %d}" for a, b in zip(ritmo["inicio"], ritmo["fim"])],
        "Days": ritmo["dias"],
        f"{ano}/{(ano + 1) % 100:02d}, thousand t/day": ritmo["mil_t_por_dia"].round(1),
        "Earlier year, same time": [
            SEM_DADO if pd.isna(r.ano_anterior) else f"{r.ano_anterior}/{(r.ano_anterior + 1) % 100:02d}, "
            f"{r.inicio_anterior:%b %d} → {r.fim_anterior:%b %d}: {r.mil_t_por_dia_anterior:.1f}"
            for r in ritmo.itertuples()],
    }).iloc[::-1]
    st.dataframe(tabela, hide_index=True, width="stretch")
    st.caption(f"Earlier year: the closest interval of at most {MAXIMO_DIAS_ENTRE_CORTES_RITMO} days between two "
               f"archived headlines whose midpoint is within {JANELA_DIAS_RITMO_COMPARAVEL} days (counted from Sep 1) "
               "of this one; if none, data not available.")


def _rodape_inspecao(robo: pd.DataFrame, archive: pd.DataFrame | None, usda: pd.DataFrame | None) -> str:
    coleta_robo = robo["data_coleta"].max()
    linhas = [f"Source: China Cotton Information Network (cottonchina.org.cn), daily home-page headline on the "
              f"national notarized inspection volume (公证检验量), captured by our robot; latest collected "
              f"{coleta_robo:%Y-%m-%d}. A missing cut-off date is one the robot never saw a headline for (whether one "
              f"was published: {SEM_DADO})."]
    if archive is not None and not archive.empty:
        linhas.append(f"Earlier years: the same headlines in the Internet Archive's copies of that home page "
                      f"(web.archive.org; {len(archive)} points, collected {archive['data_coleta'].max():%Y-%m-%d}).")
    else:
        linhas.append(f"Earlier years: {SEM_DADO}.")
    if usda is not None and not usda.empty:
        linhas.append(f"USDA: Foreign Agricultural Service, PSD Online, cotton (file published "
                      f"{usda['data_publicacao'].max():%Y-%m-%d}; collected {usda['data_coleta'].max():%Y-%m-%d}). "
                      "USDA marketing year Aug–Jul, matched to the Sep–Aug cotton year.")
    else:
        linhas.append(f"USDA production estimate: {SEM_DADO}.")
    linhas.append(AVISO_LEGAL)
    return "  \n".join(linhas)
