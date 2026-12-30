# Integração da vitrine do algodão (China e Xinjiang) no site

Para o Vitor. Escrito em 18/12/2026 pelo Claude, a pedido do Rocco. Tudo foi feito em dois branches locais, sem
push: `integracao-algodao` (as páginas novas, os dados e os robôs) e `correcoes-site` (os dois consertos que você
liberou). Os dois saem do seu `main` no commit `94cd1f6`.

## 1. O que entrou e onde (branch `integracao-algodao`)

Quatro páginas novas no menu, no seu formato (uma `render_*()` por página em `pages_app/`, opção no
`st.sidebar.radio`, rota no `if/elif` e uma linha na lista da Home). Ordem alfabética, como a sua:

| Menu | Página | Pacote com a lógica | Dados (`data/processed/`) |
|---|---|---|---|
| China imports (depois de Australia) | `pages_app/china_imports.py` → `render_china_imports()` | `china_imports/` | `china_imports/` |
| China reserve (depois de China imports) | `pages_app/china_reserve.py` → `render_china_reserve()` | `china_reserve/` | `china_reserve/` |
| Cotton news (depois de CONAB) | `pages_app/cotton_news.py` → `render_cotton_news()` | `cotton_news/` | `cotton_news/` |
| Xinjiang (depois de Weather; aba própria, separada do seu NDVI index) | `pages_app/xinjiang.py` → `render_xinjiang()` | `xinjiang/` | `xinjiang/` e `china_production/` |

- `china_cotton_common/`: peças usadas por mais de uma página (avisos da tela, leitura do robots.txt, cores).
- Cada pacote tem um `README.md` com as fontes, as decisões e o que foi descartado (em português).
- As páginas só leem arquivos salvos; nenhuma faz chamada de rede.
- Dados com todo o histórico que já tínhamos: importações jan/2018 a set/2026; temperatura, neve e NDVI de
  Xinjiang desde 2018; 公检 (volume de inspeção) até o corte de 17/12/2026; programa de venda da reserva de 2026
  (52 pregões), CZCE e câmbio do Fed nesses dias; notícias do ICAC.
- Testes: `tests/test_*.py` novos, com recortes reais das fontes em `tests/fixtures/<pasta>/`.
- Mudanças em arquivos seus neste branch: só `CoT_streamlit.py` (menu) e `requirements.txt`.

Commits, um por módulo: China imports (`0e01dfe`), Xinjiang (`d1c3324`), China reserve (`20fdd1b`), Cotton news
(`92c4257`), robôs (`6ab7b62`), ajustes da revisão (`b21e8e5`: os dois robôs do Open-Meteo só pelo botão; nome
certo do workflow do 公检 nos comentários), este arquivo e o horário dos robôs do Open-Meteo ligado depois da
sua liberação (seção 6).

### Como rodar

```powershell
python -m pip install -r requirements.txt     # Python 3.11, como os robôs
python -m pytest tests                         # roda os seus testes (unittest) e os novos (pytest)
streamlit run CoT_streamlit.py
```

Use `pytest`: `python -m unittest discover -s tests` continua passando (60 testes), mas só roda os seus: os novos são no estilo do
pytest. Por isso o `pytest` entrou no `requirements.txt` (sem ele, o `unittest discover` daria erro ao importar os
arquivos novos).

### Funções suas reaproveitadas

- `get_api_key()` de `australia/exports_comtrade.py`: lê a `COMTRADE_API_KEY` (ambiente, depois o
  `.streamlit/secrets.toml` local). A mesma chave serve à Austrália e à China; saiu o nosso `.env` com `python-dotenv`.
- `fetch_glam_ndvi()` de `cotton_weather/glam_ndvi.py`: baixa o NDVI de Xinjiang. Conferido em 18/12/2026: 2020 e
  2025 vieram com as 46 composições iguais às do nosso pedido antigo. A conferência dos metadados continua nossa.
- O seu conector do Comtrade (`exports_comtrade.py`) é fixo na Austrália (reporter 36, exportações); usar para a
  China exigiria mudar o seu código, então a China tem o conector dela.

## 2. Fontes: licença e limite de uso

| Fonte | Usada em | Licença / termos | Limite e cuidado |
|---|---|---|---|
| GACC, boletim mensal, tabela (14) | China imports | Termos de uso: **não sei** (não foram lidos). | ~105 páginas com 1 s de pausa. A rede corporativa bloqueia `*.customs.gov.cn`; do GitHub responde (testado na vitrine em 08/12/2026, rodada 48073033521 do "Testar acesso às fontes"). |
| UN Comtrade (HS 5201, só os 4 meses sem GACC) | China imports | Ver a seção 3. Citar "Source: UN Comtrade". | Chave grátis: 500 chamadas/dia, 1 por segundo, até 100 mil registros por chamada. |
| Open-Meteo (ERA5-Land) | Xinjiang: temperatura, GDD, geada, calor, neve | API grátis **só para uso não comercial**; dados CC BY 4.0 (https://open-meteo.com/en/terms). **Só para estudo.** | 600/min, 5.000/h, 10.000/dia; o script espera 61 s entre pedidos. **Liberado por você para este site em 18/12/2026**, apesar da recusa na Austrália registrada no seu `CLAUDE.md`; os dois robôs rodam todo dia. |
| NASA/USDA GLAM (NDVI) | Xinjiang | Termos: **não sei** (não foram lidos; você já usa a mesma fonte no NDVI index). | ~9 pedidos por rodada, sem chave. |
| OpenStreetMap via Overpass (rios) | Xinjiang, mapa | ODbL 1.0; atribuição "© OpenStreetMap contributors" com link (https://www.openstreetmap.org/copyright). O GeoJSON salvo é um banco derivado: num uso público, tem de ser oferecido sob ODbL. | Overpass pública é só para consulta pontual: baixado uma vez, **sem robô**. |
| Natural Earth (contorno, Aksai Chin) | Xinjiang, mapa | Domínio público. | Baixado uma vez, sem robô. |
| OCHA COD-AB (prefeituras) | Xinjiang, mapa | CC BY-IGO (fonte não oficial, segundo a própria OCHA). | Baixado uma vez, sem robô. |
| cottonchina.org.cn, home (公检) | Xinjiang | Sem página de termos ("Copyright © 1999 by cottonchina All Rights Reserved"). Guardamos só número, data de corte e link. | O robots.txt só libera a home; é lido a cada rodada (Crawl-delay respeitado). |
| Internet Archive (histórico do 公检) | Xinjiang | Termos: **não sei** (não registrados). | Baixado à mão, sem robô. |
| USDA PSD (produção da China) | Xinjiang | Domínio público. | Atualizado à mão, sem robô. |
| cnce.cn (reserva estatal) | China reserve | Nenhum termo encontrado. Guardamos e mostramos **números, data, link e o título** de cada anúncio/artigo (a tela mostra os títulos dos anúncios em chinês); **nunca o texto** dos artigos. | Só http (o https não respondeu; a verificação de SSL não foi desligada). robots.txt em branco; pausa de 1 s ou o Crawl-delay, se houver. |
| CZCE (futuros de algodão) | China reserve | Termos não encontrados. | Só o arquivo estático diário; as páginas HTML têm desafio contra robôs, que não contornamos. |
| Federal Reserve H.10 (CNY/USD) | China reserve | Domínio público; citar o Board como fonte. | Um pacote CSV por rodada. |
| ICAC (feed RSS) | Cotton news | Termos: "personal use", proíbem republicar. Mostramos só título, data e link. | 10 s entre pedidos (Crawl-delay do ICAC). |

Toda tela mostra a fonte, a data de publicação, a data de coleta e "Not investment advice. May contain
inaccuracies.". Onde falta dado aparece "data not available"; nada é estimado.

Um ponto que muda a leitura das licenças: o `README.md` do site aponta um "Live Demo" público
(cftc-cot-dashboard.streamlit.app). As conclusões acima valem para um site privado de estudo; num site público
ou de uso comercial, Open-Meteo, ODbL e Comtrade pedem outra leitura.

## 3. UN Comtrade: o uso no site é permitido?

Lido em 18/12/2026:
- https://uncomtrade.org/docs/re-dissemination-of-data/ diz que **não precisa de permissão** para a "Publication of
  limited amounts of UN Comtrade data in a few tables, graphs, visualization in printed or digital platform,
  regardless for profit or not-for-profit purposes" e que "Free visualization and analytics applications are
  exempt". Atribuição: "Source: UN Comtrade".
- https://uncomtrade.org/docs/policy-on-comtrade-data-use/ diz que os dados são "for internal use only" (uso
  pelos funcionários da própria instituição) e não podem ser redistribuídos sem permissão da UNSD.
- A licença (https://comtrade.un.org/en/license-agreement) é a mesma para acesso grátis e pago.
- Não consegui ler os termos gerais da ONU (https://www.un.org/en/about-us/terms-of-use, HTTP 403).

**Conclusão:** num site privado de estudo, usado pela equipe, o uso é permitido (uso interno). Mesmo aberto, 4
meses num gráfico com a fonte citada cabem na exceção "limited amounts... in a few graphs". Por isso a página da
China ficou com GACC + Comtrade. Não ofereça download dos dados do Comtrade. O texto de "uso interno" e o da
exceção apontam para lados diferentes; para ter certeza, só uma confirmação por escrito (comtrade@un.org).

## 4. Robôs (`.github/workflows/`), no molde do `update-brazil-exports.yml`

Todos: Python 3.11, `pandas>=2.1,<3`, botão "Run workflow", `git add` só dos arquivos da própria fonte, `git pull
--rebase` e push no branch padrão. O script nunca grava arquivo pior que o atual (menos linhas, data final
anterior); se a fonte falhar, a rodada fica vermelha e nada é commitado. Sem dado novo: verde, sem commit.

| Workflow | Horário (UTC) | O que grava em `data/processed/` | Secret |
|---|---|---|---|
| `update-china-imports.yml` | segunda 03:17 | `china_imports/importacoes_china_algodao.csv` | `COMTRADE_API_KEY` |
| `update-xinjiang-temperature.yml` | todo dia 06:41 | `xinjiang/temperatura_xinjiang_diaria.csv` | — |
| `update-xinjiang-snow.yml` | todo dia 07:11 | `xinjiang/neve_cabeceiras_xinjiang_diaria.csv` | — |
| `update-xinjiang-ndvi.yml` | terça e sexta 05:23 | `xinjiang/ndvi_xinjiang_glam_8dias.csv` | — |
| `update-china-reserve.yml` | dias úteis 13:37 | `china_reserve/` vendas, anúncios e o último artigo lido do CNCE | — |
| `update-czce-futures.yml` | dias úteis 14:07 (depois do CNCE: pede os dias dos pregões) | `china_reserve/futuros_algodao_czce_diario.csv` | — |
| `update-fed-fx.yml` | terça 14:29 (o Fed publica o H.10 às segundas) | `china_reserve/cambio_cny_usd_fed_h10_diario.csv` | — |
| `update-cotton-news.yml` | todo dia 08:53 | `cotton_news/noticias_sites_feeds.csv` | — |
| `capture-china-inspection.yml` | a cada 20 min, 01:00–06:59 | `china_production/inspecao_algodao_china_cottonchina.csv` | — (usa o `github.token` automático) |

O robô do 公检 tem as regras que valem hoje na vitrine: roda a cada 20 minutos na janela em que a manchete aparece
(09:00–14:59 de Pequim); o alarme de "sem data de corte nova há mais de 3 dias" fica vermelho só na primeira rodada
do dia UTC (nas outras é só aviso no resumo); commit só em `data/processed/china_production/` e só se o dado mudou;
qualquer mudança fora dessa pasta é erro e nada é commitado; rodada fora do `main` não faz commit. A mensagem do
commit começa por `dados(producao):`. Na entressafra, desative este workflow em Actions.

Hoje o mesmo robô roda no repositório da vitrine (`capturar_producao.yml`). Com os dois ligados, a home do
cottonchina recebe o dobro de acessos e os dois arquivos se separam. Quando o deste site estiver verde, o Rocco
desliga o da vitrine (pendência na seção 8).

Sem robô (baixados uma vez ou à mão): rios (política da Overpass), contorno e Aksai Chin (Natural Earth),
prefeituras (OCHA), histórico do 公检 (Internet Archive), produção da China (USDA PSD).

### Secrets que você precisa criar

- `COMTRADE_API_KEY` (Settings > Secrets and variables > Actions). O seu `update-australia.yml` usa o mesmo nome;
  se ele já existe, não precisa criar outro. Se já existe: **não sei** (não tenho acesso às configurações).
- Nenhum outro. Como nos seus robôs, o `GITHUB_TOKEN` precisa poder fazer push no branch padrão.

## 5. Dependências novas (`requirements.txt`)

| Pacote | Faixa | Versão testada | Por quê |
|---|---|---|---|
| `altair` | `>=6.3,<7` | 6.4.0 | Gráficos das páginas novas (já vinha instalado com o streamlit). |
| `pytest` | `>=9.2,<10` | 9.2.0 | Testes novos. |
| `shapely` | `>=2.2,<3` | 2.2.0 | Scripts do mapa de Xinjiang (rios, Aksai Chin) e três testes. A tela não usa. |
| `truststore` | `>=0.10,<1` | 0.10.5 | Só no branch `correcoes-site` (conserto a). |

Os dois branches acrescentam linhas no fim do `requirements.txt`: ao juntar o segundo, o Git vai acusar conflito
nessas linhas; a solução é manter as linhas dos dois.

## 6. Decisões técnicas (reversíveis)

- **Gráficos em Altair, não Plotly.** Reescrever ~20 gráficos em Plotly seria outra demanda; o Altair já vem com o
  streamlit. Se você quiser tudo em Plotly, dá para trocar gráfico por gráfico (cada um recebe um DataFrame).
- **Código e comentários em português**, como na vitrine; textos da tela em inglês, como no site.
- **Cores:** o site não tem `.streamlit/config.toml` (o tema segue o navegador). `china_cotton_common/cores_tema.py`
  usa a opção do tema se você declarar uma; se não, a paleta da vitrine, com texto e cinza conforme o modo
  claro/escuro. Nada força tema.
- **Robôs com `actions/checkout@v4` e `setup-python@v5`**, como o seu molde. Na vitrine eram v7 (Node 24): se o
  GitHub avisar do fim do Node 20, todos os robôs (os seus e os novos) precisam da mesma troca.
- **User-Agent honesto** `algodao-vitrine/0.1 (somente leitura)` em todos os pedidos; o robots.txt é lido para esse
  nome.
- **Ordem dos merges: primeiro o `correcoes-site`, depois o `integracao-algodao`.** O robô do NDVI usa a sua
  `fetch_glam_ndvi`, que no `main` de hoje ainda tenta de novo com `verify=False`; com o conserto (a) antes, o robô
  novo nunca roda com o SSL desligado. Ele já instala o `truststore`.
- Os scripts do CZCE e do Fed importam funções de `china_reserve/testar_acesso_czce.py` e `testar_acesso_fed_h10.py`:
  apesar do nome, são código de produção (o teste de acesso virou a base do script). Nome mantido para não divergir
  da vitrine.
- Ficaram só na vitrine de origem: os testes de acesso (`testar_acesso_*`, menos os do CZCE e do Fed, que os scripts
  usam) e a conferência contra estações GSOD.

### Decisão sobre o Open-Meteo (18/12/2026)

Você liberou o uso do Open-Meteo (temperatura e neve de Xinjiang) neste site, comunicado pelo Rocco em 18/12/2026.
Os robôs `update-xinjiang-temperature.yml` e `update-xinjiang-snow.yml` passaram a rodar no horário diário. A
API grátis continua sendo só para uso não comercial (https://open-meteo.com/en/terms): se o uso do site mudar,
a decisão precisa ser revista (plano pago ou desligar o horário de novo, comentando as linhas do `schedule:`).

## 7. O que mudou no seu código e por quê (branch `correcoes-site`)

Um commit para cada conserto que você liberou:

- **(a) `f08a087` – TLS.** `_request_text` do `comexstat_cotton_exports_updater.py` e do `cotton_weather/glam_ndvi.py`
  tentavam de novo com `verify=False` depois de um erro de SSL; isso desliga a verificação do certificado. Agora as
  duas usam `tls_system_certificates.system_trust_session()`, que verifica sempre, com o repositório de certificados
  do sistema (biblioteca `truststore`). Numa rede que inspeciona TLS com o certificado raiz da empresa, o Windows já
  confia nele e o pedido passa sem desligar nada. Teste: `tests/test_tls_system_certificates.py` (no código
  antigo, o ComexStat faz 2 pedidos e o GLAM 12, com `verify=False`; no novo, 1 e 6, nenhum sem verificação). O seu
  `update-brazil-exports.yml` passa a instalar o `truststore`, porque o robô importa o updater (sem isso, a rodada
  de sexta ficaria vermelha). Ao vivo: ComexStat e GLAM responderam. O teste ao vivo contra certificado inválido
  (badssl.com) não rodou: o site não respondeu desta rede.
- **(b) `f2af416` – linha do ano atual no modo escuro.** A linha do ano atual era preta fixa (`black`, `#111111`,
  `#0f172a`) e sumia no fundo escuro. Agora usa a cor de texto do tema (`pages_app/theme_colors.py`): escura no
  claro, clara no escuro. Em: Open Interest (3 gráficos), On-Call (2), NDVI index (a cor entra por parâmetro em
  `build_ndvi_seasonal_chart`, para o módulo não depender do Streamlit) e Weather (precipitação acumulada). Teste:
  `tests/test_theme_colors.py`.

Fora do pedido, e por isso sem mudança: os outros `verify=False` (`_request_comexstat`,
`fetch_comexstat_latest_update`, `cotton_weather/prism.py`, `pages_app/mato_grosso.py`,
`usda_cotton_end_stocks_updater.py`) e outros pretos fixos que também somem no escuro (linha vertical da semana em
CONAB e Crop Progress, média de 5 anos em Position, reta ajustada em Stocks & Use, marcador em Weather).

## 8. Pendências

- Criar o Secret `COMTRADE_API_KEY`, se ainda não existe.
- Termos de uso da GACC, da GLAM e do Internet Archive: não lidos.
- No primeiro carregamento de uma sessão, o Streamlit pode ainda não saber se o tema é claro ou escuro; nesse caso
  as cores saem as do modo claro até a próxima interação (limitação do `st.context.theme`).
- No Open Interest escuro, os anos antigos em azul muito claro ficam parecidos com a linha do ano atual; só a
  espessura distingue (paleta sua, não mexida).
- Os outros `verify=False` e pretos fixos listados na seção 7, se você quiser. O mais importante: o próprio robô
  do Brasil ainda pode desligar o SSL em `_request_comexstat` e `fetch_comexstat_latest_update`.
- Depois dos dois merges, a escolha da cor de texto pelo modo fica em dois lugares (`pages_app/theme_colors.py` e
  `china_cotton_common/cores_tema.py`). Dá para o segundo usar o primeiro; não foi feito agora porque cada branch
  tem de funcionar sozinho.
- No índice da neve (South) e no gráfico do Manas, o rótulo "2027 season (in progress)" fica em cima da própria
  linha, e a legenda não mostra 2027. Pequeno, de leitura.
- Os dados entram com a data da última coleta na vitrine (China imports 24/11/2026; temperatura e NDVI 01/12/2026;
  notícias e CNCE 07/12/2026): ficam em dia na primeira rodada de cada robô.
- Mato Grosso e Crop Progress & Condition não puderam ser conferidas por conteúdo nesta máquina (pedem secrets);
  o erro antes e depois é o mesmo.
