"""Reserva chinesa de algodão (CNCE): leitura dos artigos e anúncios, robots, contrato, trava, janela de varredura e
contas, com recortes reais de 07/12/2026 em tests/fixtures/china_reserve/ (bytes originais em gb2312, como o site serve):
- cnce_artigo_320356_*: resultado de 29/09/2026 (último pregão de 2026, com acumulado, só preço de importado);
- cnce_artigo_317648_*: resultado de 20/07/2026 (primeiro pregão, sem acumulado, com Xinjiang e importado);
- cnce_artigo_317625_*: anúncio de oferta de 21/07 (artigo que não é resultado);
- cnce_artigo_317601: ID em branco (página com título e data vazios);
- listas de anúncios (páginas 1 e 2), a home e o robots.txt (vazio).
Os artigos e a home foram reduzidos ao que o código lê (título, data, corpo até a imagem; os links da home), para
não versionar o texto integral do CottonChina; os bytes continuam os originais em gb2312.
"""

from datetime import date, datetime
from pathlib import Path

import pandas as pd
import pytest

from china_reserve import cnce_reserva_algodao
from china_reserve.atualizar_cnce_reserva_algodao import (MARGEM_DEPOIS_DA_PARADA, janela_do_programa, juntar_vendas,
                                                        linha_de_pregao, motivo_para_nao_gravar_reserva,
                                                        varrer_resultados)
from china_reserve.cnce_reserva_algodao import (CnceFormatoInesperado, CnceNaoRespondeu, baixar_pagina_cnce,
                                              conferir_robots_cnce, e_resultado_de_venda, ler_anuncios_reserva,
                                              ler_artigo_cnce, ler_resultado_venda_reserva, maior_articleid)
from china_cotton_common.robots_txt_sites import caminho_permitido_no_robots
from china_reserve.analise_reserva_algodao import conferencia_acumulado, pregoes_numerados, resumo_programas
from china_reserve.arquivo_reserva_algodao import (COLUNAS_VENDAS_RESERVA, gravar_anuncios_reserva,
                                                     gravar_ultimo_articleid_varrido, gravar_vendas_reserva,
                                                     ler_anuncios_reserva_arquivo, ler_ultimo_articleid_varrido,
                                                     ler_vendas_reserva, padronizar_anuncios_reserva,
                                                     padronizar_vendas_reserva)

PASTA = Path(__file__).parent / "fixtures" / "china_reserve"


def _html(nome: str) -> str:
    return (PASTA / nome).read_bytes().decode("gb18030")


def _linha(nome: str, articleid: int) -> dict:
    return linha_de_pregao(ler_resultado_venda_reserva(ler_artigo_cnce(_html(nome))), articleid, date(2026, 12, 7))


def _vendas() -> pd.DataFrame:
    linhas = [_linha("cnce_artigo_317648_resultado_2026_07_20.html", 317648),
              _linha("cnce_artigo_320356_resultado_2026_09_29.html", 320356)]
    return padronizar_vendas_reserva(pd.DataFrame(linhas, columns=COLUNAS_VENDAS_RESERVA))


def _anuncios() -> pd.DataFrame:
    anuncios = (ler_anuncios_reserva(_html("cnce_lista_anuncios_gg_2026_12_07.html"))
                + ler_anuncios_reserva(_html("cnce_lista_anuncios_gg_pagina2_2026_12_07.html")))
    return padronizar_anuncios_reserva(pd.DataFrame(anuncios).assign(fonte=cnce_reserva_algodao.FONTE_RESERVA_CNCE,
                                                                     data_coleta=pd.Timestamp("2026-12-07")))


def test_resultado_do_ultimo_pregao_com_acumulado():
    r = ler_resultado_venda_reserva(ler_artigo_cnce(_html("cnce_artigo_320356_resultado_2026_09_29.html")))
    assert r["data_pregao"] == datetime(2026, 9, 29)
    assert (r["ofertado_t"], r["vendido_t"], r["taxa_venda_pct"]) == (2456.21, 2456.21, 100.0)
    assert (r["preco_medio_yuan_t"], r["preco_3128_yuan_t"]) == (17636.0, 18328.0)
    # Só importado vendido no dia: Xinjiang e local ficam vazios, nunca copiados.
    assert r["preco_importado_yuan_t"] == 17636.0 and r["preco_xinjiang_yuan_t"] is None
    assert (r["inicio_acumulado"], r["acumulado_informado_t"]) == (datetime(2026, 7, 20), 409041.7651)
    assert r["data_publicacao"] == datetime(2026, 9, 29, 16, 22)


def test_resultado_do_primeiro_pregao_sem_acumulado_e_com_duas_origens():
    r = ler_resultado_venda_reserva(ler_artigo_cnce(_html("cnce_artigo_317648_resultado_2026_07_20.html")))
    assert (r["data_pregao"], r["vendido_t"], r["preco_3128_yuan_t"]) == (datetime(2026, 7, 20), 8006.078, 18084.0)
    assert (r["preco_xinjiang_yuan_t"], r["preco_importado_yuan_t"]) == (17129.0, 17514.0)
    assert r["acumulado_informado_t"] is None


def test_resultado_com_virgula_depois_da_taxa():
    # Bug da varredura de 07/12/2026: em 20/09 veio "成交率99.51%，平均成交价格" (vírgula, não "。").
    r = ler_resultado_venda_reserva(ler_artigo_cnce(_html("cnce_artigo_320046_resultado_2026_09_20.html")))
    assert (r["data_pregao"], r["ofertado_t"], r["vendido_t"]) == (datetime(2026, 9, 20), 8210.772, 8170.765)
    assert (r["taxa_venda_pct"], r["preco_medio_yuan_t"], r["preco_3128_yuan_t"]) == (99.51, 16457.0, 17176.0)
    assert r["acumulado_informado_t"] == 366369.9986


def test_artigo_que_nao_e_resultado_e_id_em_branco():
    oferta = ler_artigo_cnce(_html("cnce_artigo_317625_oferta_2026_07_21.html"))
    assert oferta["titulo"].startswith("关于发布7月21日中央储备棉销售挂牌") and not e_resultado_de_venda(oferta)
    assert ler_artigo_cnce(_html("cnce_artigo_317601.html")) is None


def test_resultado_sem_a_frase_esperada_e_erro():
    artigo = ler_artigo_cnce(_html("cnce_artigo_320356_resultado_2026_09_29.html"))
    with pytest.raises(CnceFormatoInesperado):
        ler_resultado_venda_reserva({**artigo, "corpo": artigo["corpo"].replace("实际成交", "成交")})


def test_anuncios_inicio_regras_e_parada_com_data_aa_mm_dd():
    anuncios = _anuncios().set_index("link")["tipo"].to_dict()
    assert anuncios["http://www.cnce.cn/news_show.php?articleid=317424&newstime=2026-07-14"] == "venda"
    assert anuncios["http://www.cnce.cn/news_show.php?articleid=317425&newstime=2026-07-14"] == "regras"
    parada = _anuncios().query("tipo == 'parada_venda'").iloc[0]
    assert parada["data"] == pd.Timestamp("2026-09-25")  # "26/09/25" é aa/mm/dd


def test_regras_de_inspecao_na_saida_sao_regras_e_nao_outro():
    # "2026年中央储备棉出库公证检验实施细则" (articleid 317430, página 2 da lista), que a primeira versão marcava
    # como "outro".
    tipos = {a["link"]: a["tipo"] for a in ler_anuncios_reserva(_html("cnce_lista_anuncios_gg_pagina2_2026_12_07.html"))}
    assert tipos["http://www.cnce.cn/news_show.php?articleid=317430&newstime=2026-07-14"] == "regras"


def test_home_e_robots():
    assert maior_articleid(_html("cnce_home_2026_12_07.html")) == 322787
    robots = (PASTA / "cnce_robots_2026_12_07.txt").read_text(encoding="utf-8")
    assert caminho_permitido_no_robots(robots, "/news_show.php?articleid=320356")


def test_janela_da_varredura():
    anuncios = _anuncios()
    fim = 320253 + MARGEM_DEPOIS_DA_PARADA
    # Nunca varrido: do anúncio de início até a margem depois da parada (a home já passou dela).
    assert janela_do_programa(anuncios, None, 322787) == (317424, fim)
    # Bug da revisão: ter pregão no arquivo não basta; a varredura histórica parou em 320500, antes da margem, e a
    # rodada seguinte completa até ela (voltando 300 IDs).
    assert janela_do_programa(anuncios, 320500, 322787) == (320200, fim)
    # Varrido até a margem: programa encerrado, nada a varrer (não revarre ~1.000 IDs a cada rodada).
    assert janela_do_programa(anuncios, fim, 322787) is None


def test_varredura_le_resultados_e_para_no_erro_devolvendo_o_que_leu():
    paginas = {317601: _html("cnce_artigo_317601.html"), 317625: _html("cnce_artigo_317625_oferta_2026_07_21.html"),
               317648: _html("cnce_artigo_317648_resultado_2026_07_20.html")}

    def baixar(url):
        articleid = int(url.split("articleid=")[1])
        if articleid not in paginas:
            raise CnceNaoRespondeu(f"HTTP 503 em {url}")
        return paginas[articleid]

    novas, ultimo_lido, erro = varrer_resultados(317601, 317601, date(2026, 12, 7), baixar)
    assert novas.empty and ultimo_lido == 317601 and erro is None
    lidas = [varrer_resultados(i, i, date(2026, 12, 7), baixar) for i in (317625, 317648)]
    assert lidas[0][0].empty and len(lidas[1][0]) == 1
    assert lidas[1][0].loc[0, "link"] == "http://www.cnce.cn/news_show.php?articleid=317648"
    # Bug da revisão: um erro jogava fora a varredura inteira. Agora devolve o lido até o ID anterior.
    novas, ultimo_lido, erro = varrer_resultados(317648, 317649, date(2026, 12, 7), baixar)
    assert len(novas) == 1 and ultimo_lido == 317648 and "HTTP 503" in erro


def test_layout_ou_charset_mudado_e_erro_e_nao_id_em_branco():
    # Bug da revisão: sem a div do título, todo ID virava "em branco" e a varredura lia 0 pregões com código 0.
    resultado = _html("cnce_artigo_320356_resultado_2026_09_29.html")
    with pytest.raises(CnceFormatoInesperado, match="layout mudou"):
        ler_artigo_cnce(resultado.replace("l2_news_t", "news_title"))
    with pytest.raises(CnceFormatoInesperado, match="charset"):
        ler_artigo_cnce(resultado.replace("charset=gb2312", "charset=utf-8"))
    with pytest.raises(CnceFormatoInesperado, match="nenhum item"):
        ler_anuncios_reserva(_html("cnce_artigo_317601.html"))


def test_origem_citada_sem_preco_lido_e_erro():
    artigo = ler_artigo_cnce(_html("cnce_artigo_317648_resultado_2026_07_20.html"))
    mudado = {**artigo, "corpo": artigo["corpo"].replace("新疆棉成交均价", "新疆棉平均成交价格")}
    with pytest.raises(CnceFormatoInesperado, match="新疆棉"):
        ler_resultado_venda_reserva(mudado)


def test_pregao_de_dezembro_publicado_em_janeiro_fica_no_ano_anterior():
    artigo = ler_artigo_cnce(_html("cnce_artigo_320356_resultado_2026_09_29.html"))
    publicado_no_ano_seguinte = {**artigo, "data_publicacao": datetime(2027, 1, 2, 16, 22)}
    assert ler_resultado_venda_reserva(publicado_no_ano_seguinte)["data_pregao"] == datetime(2026, 9, 29)


class _RespostaCnce:
    def __init__(self, codigo, location="", conteudo=b""):
        self.status_code, self.headers, self.content = codigo, {"Location": location}, conteudo
        self.is_redirect = 300 <= codigo < 400


def test_redirecionamento_para_fora_do_cnce_nao_e_seguido(monkeypatch):
    # Bug da revisão: o requests seguia o redirecionamento antes da trava de host (o pedido já chegava ao outro host).
    pedidos = []
    respostas = {"http://www.cnce.cn/news_show.php?articleid=1":
                 _RespostaCnce(302, "https://www.cottonchina.org.cn/news/news_showa.php?articleid=1")}
    monkeypatch.setattr(cnce_reserva_algodao.requests, "get",
                        lambda url, **opcoes: pedidos.append((url, opcoes)) or respostas[url])
    with pytest.raises(CnceNaoRespondeu, match="fora do CNCE"):
        baixar_pagina_cnce("http://www.cnce.cn/news_show.php?articleid=1")
    assert len(pedidos) == 1 and pedidos[0][1]["allow_redirects"] is False


def test_robots_404_libera_e_robots_real_vazio_sem_crawl_delay(monkeypatch):
    robots = (PASTA / "cnce_robots_2026_12_07.txt").read_bytes()
    monkeypatch.setattr(cnce_reserva_algodao.requests, "get", lambda url, **_: _RespostaCnce(200, conteudo=robots))
    assert conferir_robots_cnce() is None
    monkeypatch.setattr(cnce_reserva_algodao.requests, "get", lambda url, **_: _RespostaCnce(404))
    assert conferir_robots_cnce() is None


def test_cursor_da_varredura_gravar_e_ler(tmp_path):
    assert ler_ultimo_articleid_varrido(tmp_path / "cursor.csv") is None
    gravar_ultimo_articleid_varrido(320500, date(2026, 12, 7), tmp_path / "cursor.csv")
    assert ler_ultimo_articleid_varrido(tmp_path / "cursor.csv") == 320500


def test_contratos_gravar_e_ler_devolvem_o_mesmo(tmp_path):
    gravar_vendas_reserva(_vendas(), tmp_path / "vendas.csv")
    pd.testing.assert_frame_equal(ler_vendas_reserva(tmp_path / "vendas.csv"), _vendas())
    gravar_anuncios_reserva(_anuncios(), tmp_path / "anuncios.csv")
    pd.testing.assert_frame_equal(ler_anuncios_reserva_arquivo(tmp_path / "anuncios.csv"), _anuncios())
    assert ler_vendas_reserva(tmp_path / "nao_existe.csv") is None


def test_trava():
    vendas = _vendas()
    assert motivo_para_nao_gravar_reserva(None, vendas) is None
    assert len(juntar_vendas(vendas, vendas.head(1))) == 2  # o mesmo pregão de novo não duplica
    outro_numero = vendas.head(1).assign(vendido_t=8000.0)
    assert "dois números" in motivo_para_nao_gravar_reserva(vendas, outro_numero)
    # O acumulado de 29/09 lido com um dígito a menos, como se fosse outro pregão do mesmo programa depois dele.
    lido_errado = vendas.tail(1).assign(data_pregao=pd.Timestamp("2026-09-30"), acumulado_informado_t=40904.17651)
    assert "acumulado informado cai" in motivo_para_nao_gravar_reserva(vendas, lido_errado)
    # O vendido de 29/09 lido com um dígito a mais que o ofertado (leitura errada da regex).
    vendido_errado = vendas.tail(1).assign(data_pregao=pd.Timestamp("2026-09-30"), vendido_t=24562.1)
    assert "não batem" in motivo_para_nao_gravar_reserva(vendas, vendido_errado)


def test_resumo_conferido_a_mao_e_conferencia_do_acumulado():
    resumo = resumo_programas(_vendas()).iloc[0]
    assert resumo["vendido_t"] == pytest.approx(8006.078 + 2456.21)
    # (17488 × 8006,078 + 17636 × 2456,21) / 10462,288 = 183.328.011,62 / 10462,288 ≈ 17522,75 (feito à mão)
    assert resumo["preco_medio_ponderado_yuan_t"] == pytest.approx(17522.75, abs=0.01)
    assert pregoes_numerados(_vendas())["numero_pregao"].tolist() == [1, 2]
    # Só 2 dos 52 pregões: a soma não bate com os 409.041,7651 t informados, e a conferência mostra isso.
    conferencia = conferencia_acumulado(_vendas())
    assert conferencia["informado_t"] == 409041.7651 and not conferencia["confere"]
