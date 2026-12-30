# Módulo China — importações de algodão

## Escopo inicial
- Série mensal e acumulado no ano.
- A tabela "Ver dados" fica para depois da validação com o sales.

## Fontes e regras só deste módulo
- Fonte principal: GACC, tabela 14, linha Cotton, mensal desde jan/2018. Ela só responde em http, e isso está autorizado.
- A rede corporativa bloqueia `*.customs.gov.cn`. Rode `atualizar_china` de outra rede (o robô do GitHub roda fora dela).
  Acesso testado de casa em 24/11/2026 (respondeu, ~3 s); na rede corporativa ainda não foi testado.
- Buracos da GACC (jan-fev/2020, set-out/2024): use o UN Comtrade (importações da China, HS 5201), mostrado em
  outra cor e com a fonte citada. O script precisa de `COMTRADE_API_KEY`, lida de `os.environ` e enviada só para
  `comtradeapi.un.org`, por https. O app não precisa de chave.
  - No site do Vitor a chave é lida pela `get_api_key` do monitor da Austrália (`australia/exports_comtrade.py`):
    ambiente (Secret `COMTRADE_API_KEY` no GitHub) e, fora dele, o `.streamlit/secrets.toml` local. A mesma chave serve
    aos dois. Chave ausente ou recusada (HTTP 401/403): sai com erro e não grava nada.
  - Só a linha agregada de cada mês: parceiro 0 (World), partner2 0, customs `C00`, mot 0 (conferido em 24/11/2026:
    uma linha por mês). `netWgt` em kg → t; `primaryValue` em US$ → US$ mil.
  - Data de publicação: `lastReleased` da rota pública de disponibilidade (`/public/v1/getDa`, sem chave).
  - Conferência a cada atualização, contra o acumulado da GACC: jan-fev/2020 Comtrade 412.545 t vs. 410.000 t;
    set-out/2024 222.976 t vs. 220.000 t (24/11/2026). A diferença cabe no arredondamento da GACC.
- A GACC publica a quantidade em inteiros de 10 mil t.
- Data de publicação: a da própria página (`atcl-date`), em dois formatos: `2026/10/27` e, nas páginas até meados
  de 2020, `08/15/2018` (mês/dia/ano). Nas de 2018-2019 é a data em que a página em inglês saiu, posterior à
  divulgação do dado. Mês sem página fica sem data.

## Atualização
- Da raiz: `python -m china_imports.atualizar_china` só mostra; com `--gravar`, grava
  `data/processed/china_imports/importacoes_china_algodao.csv`. ~105 páginas com pausa de 1 s (~3 min).
- Qualquer página que falhe ou mude de formato: sai com erro e não grava. Nunca grava arquivo com menos meses com
  valor, nem que termine antes do atual.
- Teste rápido de acesso: `ferramentas/testar_acesso_gacc.py`, que ficou só na vitrine de origem (não veio para o site).

## Arquivo `data/processed/china_imports/importacoes_china_algodao.csv`
- `;`, utf-8 com BOM (abre no Excel). Um mês por linha desde jan/2018; quantidade em t (inteiro de 10 mil t × 10 000).
- `fonte` diz de onde vieram a quantidade e o valor **do mês**. Acumulado no ano civil e variação a/a são sempre da
  GACC e ficam vazios quando ela não publicou (ex.: fev/2020 tem só o acumulado jan-fev).
- Mês sem `fonte` = ninguém publicou; a tela mostra "data not available".
- Conferido em 24/11/2026 contra o CSV do projeto antigo (2018-2025, 96 meses): os 576 valores iguais, inclusive os
  4 meses do Comtrade.

## Tela
- Importações mensais: barras em mil t; abre nos últimos 36 meses, com seletor de período até jan/2018; arrastar e
  rolar dão zoom no eixo do tempo. GACC na 1ª cor da paleta; UN Comtrade em azul claro (neutro: mesma família, sem
  sugerir alta nem queda).
- Acumulado no ano, com seletor e a convenção ativa escrita na tela:
  - **Ano comercial ago-jul (padrão, como USDA/WASDE):** soma dos meses (GACC + Comtrade nos buracos). A tela avisa
    que é soma de meses arredondados a 10 mil t e pode diferir do acumulado oficial da GACC. A soma para no 1º mês
    vazio; 2017/18 fica de fora (sem ago-dez/2017).
  - **Ano civil jan-dez:** o acumulado oficial da GACC, que bate com a página dela. Onde ela não publicou
    (jan/2020, set-out/2024), o ponto é o último acumulado oficial + o(s) mês(es) do Comtrade, com **marcador vazado**
    e explicado na nota (pedido do Rocco, 24/11/2026). É conta sobre dado publicado, não estimativa; sem o mês do
    Comtrade não há como encadear e a linha quebra.
  - Seletor de anos com os 5 mais recentes marcados, no máximo 8 (um por cor da paleta). Cada ano mantém sempre a
    mesma cor; o atual vai em linha mais grossa; a legenda mostra só os selecionados.
  - "All years": os anos fora da seleção (inclusive 2018) aparecem em cinza fino, ao fundo.
- Barras mensais com `stack=None`: barra empilhada + canto arredondado + zoom ligado à escala deixava o gráfico em
  branco no navegador, com o AppTest passando (24/11/2026). Gráfico só está pronto depois de visto desenhando dados
  (screenshot com o Edge headless).
- Cores: o site não tem `.streamlit/config.toml`; `china_cotton_common/cores_tema.py` usa a opção do tema se alguém
  a declarar e, se não, a paleta da vitrine (texto e cinza pelo modo claro/escuro do navegador).

## Testado e descartado
- Espelho pelas exportações dos parceiros (AUS + BRA + EUA para a China, Comtrade): em 2025, o erro mês a mês contra a
  GACC ficou entre 36% e 144% (tempo de navio, outros fornecedores). Não serve para tapar mês.
