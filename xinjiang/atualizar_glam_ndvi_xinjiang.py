"""Atualiza data/processed/xinjiang/ndvi_xinjiang_glam_8dias.csv: NDVI de 8 dias (NOAA-20 VIIRS) de Xinjiang na máscara de
algodão "GDA Central Asia 2025 Cotton", pela NASA/USDA GLAM, desde 2018.
Roda sem interação (GitHub Actions). Não precisa de chave. Um pedido por ano (~1 s cada).

Da raiz do projeto:
    python -m xinjiang.atualizar_glam_ndvi_xinjiang            # só baixa e mostra
    python -m xinjiang.atualizar_glam_ndvi_xinjiang --gravar   # grava, se não ficar pior que o atual

Sai com código 1 (sem gravar nada) se qualquer ano falhar ou mudar de formato.
"""

import argparse
import sys
from datetime import date

import pandas as pd

from xinjiang.glam_ndvi_xinjiang import (FONTE_NDVI_GLAM, ID_XINJIANG_GLAM, MASCARA_ALGODAO_GLAM,
                                            PRIMEIRO_ANO_NDVI_GLAM, SATELITE_GLAM, URL_SITE_GLAM,
                                            VERSAO_BANCO_GLAM, GlamFormatoInesperado, GlamNaoRespondeu,
                                            baixar_tabela_ndvi_glam, composicoes_ndvi_glam)
from xinjiang.analise_ndvi_xinjiang import ndvi_safra_sazonal, referencia_ndvi_sazonal
from xinjiang.analise_temperatura_xinjiang import anos_referencia_padrao
from xinjiang.arquivo_ndvi_xinjiang import (CAMINHO_NDVI_XINJIANG, gravar_ndvi_xinjiang,
                                                    ler_ndvi_xinjiang, padronizar_ndvi_xinjiang)

AREA_XINJIANG = "Xinjiang"
COLUNAS_IDENTIDADE_SERIE = ["mascara", "id_glam", "versao_banco", "satelite"]


def coletar_ndvi_xinjiang(hoje: date) -> pd.DataFrame:
    """Rebaixa a série inteira: as composições NRT (provisórias) são revistas, e o arquivo deve trazer a versão
    atual, não a primeira que vimos."""
    partes = []
    for ano in range(PRIMEIRO_ANO_NDVI_GLAM, hoje.year + 1):
        texto, segundos = baixar_tabela_ndvi_glam(ano)
        composicoes = composicoes_ndvi_glam(texto, ano)
        if composicoes.empty:
            if ano == hoje.year:
                # Começo de janeiro: o ano corrente ainda não tem composição. Não é erro.
                print(f"  {ano}: nenhuma composição ainda ({segundos:.1f} s)", flush=True)
                continue
            raise GlamFormatoInesperado(f"{ano}: nenhuma composição")
        partes.append(composicoes)
        print(f"  {ano}: {len(composicoes)} composições, até {composicoes['data_fim'].iloc[-1]} "
              f"({segundos:.1f} s)", flush=True)
    ndvi = pd.concat(partes, ignore_index=True)
    ndvi["area"], ndvi["id_glam"], ndvi["mascara"] = AREA_XINJIANG, ID_XINJIANG_GLAM, MASCARA_ALGODAO_GLAM
    ndvi["satelite"], ndvi["versao_banco"] = SATELITE_GLAM, VERSAO_BANCO_GLAM
    ndvi["fonte"], ndvi["url_fonte"], ndvi["data_coleta"] = FONTE_NDVI_GLAM, URL_SITE_GLAM, pd.Timestamp(hoje)
    return padronizar_ndvi_xinjiang(ndvi)


def motivo_para_nao_gravar_ndvi(nova: pd.DataFrame, atual: pd.DataFrame | None) -> str | None:
    """Nunca grava arquivo pior que o atual: outra série (máscara, área, banco), ano a menos, menos composições
    com valor num ano ou última composição mais antiga. NRT virando STD é melhora e passa."""
    if atual is None or atual.empty:
        return None
    for coluna in COLUNAS_IDENTIDADE_SERIE:
        if set(nova[coluna].astype(str)) != set(atual[coluna].astype(str)):
            # Misturar séries de máscaras ou bancos diferentes no mesmo gráfico enganaria; trocar é decisão humana.
            return (f"{coluna} mudou: arquivo atual {sorted(set(atual[coluna].astype(str)))}, série nova "
                    f"{sorted(set(nova[coluna].astype(str)))}")
    com_valor_nova = nova[nova["ndvi"].notna()].groupby("ano").size()
    com_valor_atual = atual[atual["ndvi"].notna()].groupby("ano").size()
    for ano, quantas in com_valor_atual.items():
        if ano not in com_valor_nova.index:
            return f"o ano {ano} sumiu da série nova"
        if com_valor_nova[ano] < quantas:
            return f"{ano}: a série nova tem {com_valor_nova[ano]} composições com valor e o arquivo atual tem {quantas}"
    ultima_nova, ultima_atual = nova["data_inicio"].max(), atual["data_inicio"].max()
    if ultima_nova < ultima_atual:
        return (f"a série nova termina na composição de {ultima_nova:%d/%m/%Y} e o arquivo atual na de "
                f"{ultima_atual:%d/%m/%Y}")
    return None


def imprimir_resumo_ndvi(ndvi: pd.DataFrame) -> None:
    ultima = ndvi.sort_values("data_inicio").iloc[-1]
    provisorias = ndvi[ndvi["origem_glam"] == "NRT"]
    print(f"\n{len(ndvi)} composições, {ndvi['ano'].min()}-{ndvi['ano'].max()}; última: "
          f"{ultima['data_inicio']:%d/%m/%Y}-{ultima['data_fim']:%d/%m/%Y}, NDVI {ultima['ndvi']:.3f} "
          f"({ultima['origem_glam']}, {ultima['pixels_com_valor']} de {ultima['pixels_da_mascara']} pixels)")
    if not provisorias.empty:
        print(f"Provisórias (NRT): {', '.join(f'{d:%d/%m/%Y}' for d in provisorias['data_inicio'])}")

    # Safra abr-out do ano mais novo contra a média dos 5 anos antes dele, na última composição com valor.
    ano = int(ndvi["ano"].max())
    safra = ndvi_safra_sazonal(ndvi, ano)
    do_ano = safra[(safra["ano"] == ano) & safra["ndvi"].notna()]
    if do_ano.empty:
        print(f"Safra {ano}: nenhuma composição abr-out ainda.")
        return
    anos_ref = anos_referencia_padrao(ano)
    referencia = referencia_ndvi_sazonal(ndvi, anos_ref, ano)
    linha = do_ano.iloc[-1]
    if referencia is None:
        media = "média: data not available"
    else:
        valor = referencia.set_index("composicao").loc[linha["composicao"], "ndvi_media"]
        media = f"média {anos_ref[0]}-{anos_ref[-1]} {valor:.3f}"
    print(f"Safra {ano}, composição de {linha['data_inicio']:%d/%m}: NDVI {linha['ndvi']:.3f} | {media}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gravar", action="store_true", help=f"grava em {CAMINHO_NDVI_XINJIANG}")
    argumentos = parser.parse_args()

    hoje = date.today()
    print(f"GLAM ({SATELITE_GLAM}, {VERSAO_BANCO_GLAM}, {MASCARA_ALGODAO_GLAM}, ID {ID_XINJIANG_GLAM}): "
          f"{PRIMEIRO_ANO_NDVI_GLAM} a {hoje.year}...", flush=True)
    try:
        ndvi = coletar_ndvi_xinjiang(hoje)
    except (GlamNaoRespondeu, GlamFormatoInesperado) as erro:
        print(f"ERRO, nada gravado: {erro}", file=sys.stderr)
        return 1
    imprimir_resumo_ndvi(ndvi)

    if not argumentos.gravar:
        print("\nSem --gravar: nada foi gravado.")
        return 0
    motivo = motivo_para_nao_gravar_ndvi(ndvi, ler_ndvi_xinjiang())
    if motivo:
        print(f"ERRO, nada gravado: {motivo}.", file=sys.stderr)
        return 1
    gravar_ndvi_xinjiang(ndvi)
    print(f"\nGravado: {CAMINHO_NDVI_XINJIANG}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
