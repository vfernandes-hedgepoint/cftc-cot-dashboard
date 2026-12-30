"""Script de atualização das notícias (juntar sem perder notícia, trava) e contrato dos arquivos, com o recorte
real do feed RSS do ICAC de 07/12/2026."""

from datetime import datetime
from pathlib import Path

import pandas as pd

from cotton_news.atualizar_noticias import juntar_noticias, motivo_para_nao_gravar_noticias, noticias_em_tabela
from cotton_news.leitor_feeds_noticias import ler_feed
from cotton_news.arquivo_noticias import (gravar_noticias, gravar_sites_noticias, ler_noticias,
                                               ler_sites_noticias)

PASTA = Path(__file__).parent / "fixtures" / "cotton_news"
SITE_ICAC = pd.Series({"nome_site": "ICAC", "url_feed": "https://icac.org/feed", "idioma": "en"})
COLETA_1 = datetime(2026, 12, 7, 12, 39)
COLETA_2 = datetime(2026, 12, 8, 6, 0)


def _tabela_icac(data_coleta: datetime, quantas: int = 4) -> pd.DataFrame:
    _, noticias = ler_feed((PASTA / "icac_feed_rss_2026_12_07_recorte.xml").read_bytes())
    return noticias_em_tabela(SITE_ICAC, noticias[:quantas], data_coleta)


def test_tabela_guarda_a_data_em_utc_sem_fuso_e_a_mais_nova_primeiro():
    tabela = _tabela_icac(COLETA_1)
    assert tabela.loc[0, "data_publicacao"] == pd.Timestamp("2026-12-02 16:04:21")
    assert tabela["data_publicacao"].is_monotonic_decreasing


def test_juntar_acumula_e_mantem_a_primeira_coleta_de_cada_link():
    # O feed só traz as últimas: a coleta de amanhã (aqui, os 2 primeiros itens) não apaga as outras.
    junto = juntar_noticias(_tabela_icac(COLETA_1), _tabela_icac(COLETA_2, quantas=2))
    assert len(junto) == 4
    assert (junto["data_coleta"] == pd.Timestamp(COLETA_1)).all()
    assert motivo_para_nao_gravar_noticias(_tabela_icac(COLETA_1), junto) is None


def test_trava_recusa_arquivo_que_perde_noticia():
    motivo = motivo_para_nao_gravar_noticias(_tabela_icac(COLETA_1), _tabela_icac(COLETA_2, quantas=2))
    assert "2 notícia(s) do arquivo atual sumiriam" in motivo


def test_trava_recusa_link_repetido_e_arquivo_vazio():
    tabela = _tabela_icac(COLETA_1)
    assert motivo_para_nao_gravar_noticias(None, pd.concat([tabela, tabela.head(1)])) == "o mesmo link aparece mais de uma vez"
    assert motivo_para_nao_gravar_noticias(None, tabela.head(0)) == "nenhuma notícia para gravar"


def test_noticias_gravar_e_ler_devolve_o_mesmo(tmp_path):
    tabela = _tabela_icac(COLETA_1)
    # Notícia sem data no feed: grava vazio e volta vazia (nunca uma data suposta).
    tabela.loc[3, "data_publicacao"] = pd.NaT
    gravar_noticias(tabela, tmp_path / "noticias.csv")
    lido = ler_noticias(tmp_path / "noticias.csv")
    # Sem segundos no arquivo (data e hora até o minuto).
    esperado = tabela.assign(data_publicacao=tabela["data_publicacao"].dt.floor("min"))
    pd.testing.assert_frame_equal(lido, esperado.sort_values("data_publicacao", ascending=False,
                                                             na_position="last").reset_index(drop=True))
    assert pd.isna(lido.iloc[-1]["data_publicacao"])


def test_sites_gravar_e_ler_devolve_o_mesmo(tmp_path):
    sites = pd.DataFrame([{"nome_site": "ICAC", "url_feed": "https://icac.org/feed", "idioma": "en",
                           "url_termos": "https://icac.org/terms-and-conditions", "data_cadastro": "2026-12-07"}])
    gravar_sites_noticias(sites, tmp_path / "sites.csv")
    lido = ler_sites_noticias(tmp_path / "sites.csv")
    assert lido.loc[0, "url_feed"] == "https://icac.org/feed"
    assert lido.loc[0, "data_cadastro"] == pd.Timestamp("2026-12-07")


def test_arquivo_que_nao_existe_devolve_none(tmp_path):
    assert ler_noticias(tmp_path / "nao_existe.csv") is None
    assert ler_sites_noticias(tmp_path / "nao_existe.csv") is None


def test_um_site_com_erro_nao_derruba_os_outros(monkeypatch):
    # Decisão provisória 5: o site que responde é gravado; o que falhou vai para a lista de erros (código 1).
    # Inclui erro inesperado (não previsto no leitor), como o ValueError do encoding chinês que a revisão achou.
    import cotton_news.atualizar_noticias as atualizar

    rss = (PASTA / "icac_feed_rss_2026_12_07_recorte.xml").read_bytes()

    def baixar(url):
        if url == "https://icac.org/feed":
            return rss, 0.1
        raise ValueError("multi-byte encodings are not supported")

    monkeypatch.setattr(atualizar, "conferir_robots", lambda url: None)
    monkeypatch.setattr(atualizar, "baixar_feed", baixar)
    monkeypatch.setattr(atualizar.time, "sleep", lambda segundos: None)
    sites = pd.DataFrame([{"nome_site": "Quebrado", "url_feed": "https://quebrado.example/feed", "idioma": "zh"},
                          {"nome_site": "ICAC", "url_feed": "https://icac.org/feed", "idioma": "en"}])
    tabelas, erros = atualizar.buscar_noticias_de_todos(sites, COLETA_1)
    assert len(tabelas) == 1 and len(tabelas[0]) == 10
    assert erros == ["Quebrado: erro inesperado ValueError: multi-byte encodings are not supported"]
