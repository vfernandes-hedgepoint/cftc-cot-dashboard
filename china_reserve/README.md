# Reserva chinesa de algodão (demanda 3)

Aba "China reserve". Mostra:
- o texto do mecanismo e os anúncios dos programas;
- o resumo de cada programa, com a conferência do acumulado contra o que o CNCE informa;
- os últimos pregões, cada um com o link do artigo;
- preço do leilão (3128) contra o futuro da CZCE, em yuan/t com IVA ou em c/lb sem IVA (decisão de 15/12/2026);
- estoque estimado (15,0 M fardos do USDA menos as vendas, decisão de 12/12/2026);
- taxa de venda diária e acumulada;
- preços por pregão (médio, 3128 e por origem);
- programas de venda anteriores, com os totais dos relatórios do USDA e as divergências à mostra.

Compras aparecem como "data not available" (ver abaixo).

## Fonte
| Fonte | O que dá | Acesso | Termos |
|---|---|---|---|
| CNCE, 全国棉花交易市场 (http://www.cnce.cn) | Artigos "【销售结果】储备棉销售成交率…（m.d）" com ofertado, vendido, taxa de venda, preço médio, preço na base 3128, preço por origem e acumulado do programa; lista de anúncios (`news_more.php?newskey=gg`). | Só http: o https deu timeout em 07/12/2026 (o SSL não foi desligado). robots.txt em branco (libera tudo). Sem login. | Nenhum termo de uso encontrado no cnce.cn (07/12/2026). Guardamos só números, data e link, nunca o texto. Ver a decisão 1. |

- **Sem lista dos resultados:** os resultados diários não aparecem em nenhuma lista pública (nem na busca do
  site). Por isso o script varre os IDs `news_show.php?articleid=N`, um a um, com pelo menos 1 s entre pedidos
  (ou o Crawl-delay do robots.txt, se houver).
- **Pregão do dia:** sai por volta das 16h30 de Pequim.
- **Programa de venda de 2026:**
  - anúncio de 14/07/2026 (articleid 317424), pregões de 20/07 a 29/09/2026;
  - a parada foi anunciada em 25/09 (320253), mas houve pregão até 29/09 (320356). O fim do programa vem do
    último pregão lido, não do anúncio.
- **Programa sem volume total:** o anúncio diz só que a quantidade será arranjada "根据市场形势等安排" (conforme o
  mercado).

## Arquivos (`data/processed/china_reserve/`, `;`, utf-8-sig)
- `vendas_reserva_algodao_cnce_diario.csv`: um pregão por linha.
  - Colunas: programa, data_pregao, ofertado_t, vendido_t, taxa_venda_pct, preco_medio_yuan_t,
    preco_3128_yuan_t, preco_xinjiang_yuan_t, preco_importado_yuan_t, preco_local_yuan_t, inicio_acumulado,
    acumulado_informado_t, taxa_acumulada_informada_pct, titulo, articleid, link, data_publicacao (hora de
    Pequim), fonte, data_coleta.
  - Toneladas métricas e yuan/t, como no artigo.
  - Preço por origem vazio: a origem não foi vendida no dia.
  - Acumulado informado vazio: o artigo não o traz (o primeiro dia nunca traz).
- `anuncios_reserva_algodao_cnce.csv`: data, tipo (venda, parada_venda, compra, parada_compra, regras ou outro),
  titulo, link, fonte, data_coleta.
  - "outro" é um título com "年中央储备棉" que não casa com nenhum tipo. O script avisa, porque pode ser um programa
    novo escrito de outro jeito; aí é preciso ajustar `TIPOS_ANUNCIO_RESERVA`.
- `varredura_cnce_ultimo_articleid.csv`: o cursor da varredura (maior articleid já varrido, com a data).
  - A data da lista vem como "aa/mm/dd" ("26/09/25" = 25/09/2026).

- `futuros_algodao_czce_diario.csv` (`china_reserve/atualizar_czce_algodao.py`): todos os contratos CF da CZCE em
  cada dia de pregão da reserva. Colunas: data_pregao, contrato, ajuste_yuan_t (今结算), fechamento_yuan_t,
  volume_lotes, posicao_aberta_lotes, link, fonte, data_coleta. Dia de pregão da reserva sem pregão na bolsa
  (20/09/2026, domingo de trabalho na China) fica sem linha.
- `cambio_cny_usd_fed_h10_diario.csv` (`china_reserve/atualizar_fed_h10_cambio.py`): yuan por dólar do Fed H.10.
  Colunas: data, cny_por_usd (vazio = "ND", feriado nos EUA), serie, link, fonte, data_coleta.
- `programas_venda_reserva_usda.csv`: **transcrito à mão** dos PDFs do USDA em 15/12/2026, sem script. Os programas
  são fechados (não mudam), e ler PDF pediria uma biblioteca nova no requirements. Um número por relatório, com a
  frase do relatório (`trecho`) e o link, para qualquer um conferir. Ofertado e vendido ficam como texto ("more
  than 1,000,000", "(target)").

## Atualização
```
python -m china_reserve.atualizar_czce_algodao --gravar     # CZCE: só os dias de pregão que faltam (pausa de 2 s)
python -m china_reserve.atualizar_fed_h10_cambio --gravar   # Fed H.10: do pregão mais antigo sem câmbio até hoje
```
Os dois recusam gravar arquivo com menos linhas. Rodam à mão por enquanto: o programa de 2026 acabou em 29/09, e
nenhum robô do GitHub Actions os chama ainda (entram no robô da reserva quando houver programa novo).

```
python -m china_reserve.atualizar_cnce_reserva_algodao                                     # só mostra
python -m china_reserve.atualizar_cnce_reserva_algodao --gravar                            # rodada normal
python -m china_reserve.atualizar_cnce_reserva_algodao --de 317424 --ate 320500 --gravar   # varredura histórica
```
- **Rodada normal:** confere o robots.txt, lê 8 páginas da lista de anúncios e acha a janela do programa mais
  recente.
  - Janela: do anúncio de início (ou de 300 IDs antes do cursor) até o maior ID da home, e no máximo até 1.000
    IDs depois do anúncio de parada.
  - Por que voltar 300 IDs: os IDs não saem em ordem de publicação, e um artigo pode estar em branco na hora e
    ser preenchido depois.
  - Programa encerrado e varrido até a margem: não varre nada (~10 pedidos, ~35 a 50 s).
  - Programa ativo: ~35 a 60 IDs novos por dia.
- **Varredura histórica de 2026:** ~3.000 IDs. Em 07/12/2026 o site respondeu entre ~1,8 e ~3,5 s por ID (com a
  pausa), ou seja, 1h30 a 3 h.
- **Erro no meio** (rede ou artigo que não é lido): grava os pregões já lidos, se passarem pela trava, e o cursor
  até o ID anterior; sai com código 1. A rodada seguinte continua dali.
- **Redirecionamento:** seguido à mão, e só dentro de http://www.cnce.cn. O pedido nunca chega a outro host.
- **Trava** (código 1, nada gravado):
  - o mesmo pregão com dois números de vendido;
  - vendido maior que o ofertado, ou taxa do dia que não bate com vendido/ofertado (folga de 0,5 ponto);
  - origem (新疆棉, 进口棉, 地产棉) ou "折3128价格" citada no texto sem o preço lido;
  - página sem a div do título, sem charset GB, ou lista de anúncios sem itens (layout mudou);
  - o acumulado informado caindo dentro do programa;
  - artigo "【销售结果】" que o parser não lê.
- **Pregão que nunca some:** juntar mantém os pregões do arquivo.
- **Se o CNCE corrigir um número publicado,** a trava para tudo. Para resolver:
  1. conferir o artigo;
  2. apagar a linha do pregão no CSV;
  3. rodar com `--de/--ate` cobrindo o articleid.
- **Completude:** a tela compara a soma dos pregões lidos com o acumulado que o CNCE escreve no último artigo
  ("7月20日至9月29日累计成交总量409041.7651吨"). Se não bater, diz que falta pregão (decisão 7).

## Decisões (propostas pelo Claude em 07/12/2026; aceitas pelo Rocco em 08/12/2026)
1. **Usar os números do CNCE (cnce.cn) para estudo, com fonte e link por pregão.** Aceita pelo Rocco
   (08/12/2026).
   - O problema: os artigos são "中国棉花信息网专讯", conteúdo do CottonChina, do mesmo dono (全国棉花交易市场).
     - O robots.txt do cottonchina.org.cn (https://www.cottonchina.org.cn/robots.txt) proíbe robôs em `/*.php` e
       `/s*/`, inclusive o painel `/special/lunchu26/`.
     - Não conferido: o contrato de assinante do CottonChina (3.6) proibiria reproduzir sem autorização escrita.
       Citado pelo pesquisador em 07/12/2026; a URL não foi registrada, e uma busca em 07/12/2026 (noite) não achou o
       texto.
   - Por que usar: o robots.txt vale por host (RFC 9309), e o do cnce.cn, a bolsa que roda os leilões, libera
     tudo (ver "Conferência do cnce.cn" abaixo).
   - Saíram por decisão do Rocco (08/12/2026), porque não foram reproduzidas e a URL de onde vieram não foi registrada: o rodapé
     "版权所有：全国棉花交易市场", o art. 18 do regulamento do leilão ("接受公众监督") e o item 2.3 do contrato do
     CottonChina ("public information").
   - **Conferência do cnce.cn (07/12/2026, ~21h30 de Brasília, pelo Claude):**
     - http://www.cnce.cn/robots.txt responde 200 com 20 bytes, só linhas em branco (`\r\n` × 10): nenhuma
       regra, então tudo liberado (RFC 9309);
     - nenhum termo de uso encontrado: nada de 声明, 免责, 条款, 协议, 隐私, 转载 nem 版权 na home, no artigo
       320356 e nos scripts `js/top.js`, `js/menu.js` e `js/lv2.js`.
   - O que guardamos e o que nunca fazemos:
     - guardamos só números, data e link; nunca o texto;
     - exceção: os recortes de teste em `tests/fixtures/china_reserve/` guardam o título e as frases com os números dos
       artigos, cortados antes da imagem (o parágrafo promocional ficou fora), porque o teste precisa ler o
       texto real;
     - o cliente só aceita o host www.cnce.cn e nunca segue o link para o cottonchina.
   - Opções:
     - (a) usar (escolhida, para o monitor funcionar);
     - (b) pedir autorização por escrito ao CNCE/CottonChina antes;
     - (c) digitar à mão os 52 dias;
     - (d) mostrar só os totais do USDA.
   - Antes: "O Rocco decide antes de levar ao site do sales. Se a resposta for não, apagar `data/processed/china_reserve/` e a
     aba." Decidido: (a), aceita pelo Rocco em 08/12/2026.
2. **Varrer IDs.** Aceita pelo Rocco (08/12/2026). Não há lista dos resultados, e a varredura é a única forma de achar os pregões.
   - Custo: ~1 h uma vez, e depois só a janela do programa ativo.
   - Alternativa descartada: o painel 实时行情 do cottonchina, proibido no robots.
3. **Histórico só de 2026.** Aceita pelo Rocco (08/12/2026).
   - 2023: os IDs de ago a nov/2023 voltam em branco no cnce.cn (o pesquisador testou mais de 150 IDs).
   - 2024 e 2025: não houve programa de venda (USDA FAS, Cotton: World Markets and Trade, nov/2026: "the
     first state reserve sales program for cotton since 2023").
   - Na tela, os programas anteriores aparecem como "data not available", com o motivo.
4. **No lugar do "Path to WASDE":** Aceita pelo Rocco (08/12/2026). O programa de 2026 não anunciou volume. A tela diz "data not available" para
   "quanto falta" e mostra o acumulado pelo número do pregão (dá para comparar programas de anos diferentes
   quando houver mais de um).
5. **Quantidade por origem:** Aceita pelo Rocco (08/12/2026). Só existe na imagem da tabela. Mostramos o preço por origem (texto), e a quantidade
   fica como "data not available". Ler a imagem (OCR) seria um leitor frágil; não fizemos.
6. **Compras (轮入/收储):** Aceita pelo Rocco (08/12/2026). O último programa foi em 2022, e não achamos artigo público de resultado. Não
   inventamos o formato: a tela mostra só os anúncios de compra, se houver, e o resultado diário de compra como
   "data not available".
7. **Completude como conferência na tela, não como trava.** Aceita pelo Rocco (08/12/2026). Uma trava deixaria o arquivo parado até alguém olhar.
   Na tela, a diferença aparece logo abaixo do resumo.
8. **Anúncios:** Aceita pelo Rocco (08/12/2026). Só os da reserva (início, parada e regras). Os outros da lista (leilões comerciais, armazéns)
   ficam fora.
9. **Rótulo do programa = ano do pregão** ("2026 sale"). Aceita pelo Rocco (08/12/2026). Um programa que atravesse o ano seria partido em dois. O
   ano do pregão já é corrigido (o pregão de 31/12 publicado em 01/01 fica no ano anterior), mas o rótulo não.
   Até hoje nenhum programa atravessou o ano. Se acontecer, rotular pelo anúncio de início.

## Estoque — decidido pelo Rocco em 12/12/2026
**Decisão:** base no USDA. Ponto de partida de **15,0 milhões de fardos** (Outlook Forum de fev/2026), menos as
vendas lidas no CNCE, rotulado como estimativa. O **13,0 milhões de nov/2026** entra como conferência:
15,0 − 1,88 (409.041,8 t vendidas em 2026 ÷ 217,72 kg por fardo de 480 lb) ≈ 13,1. Implementado em 15/12/2026 (gráfico "Reserve stock:
estimate"), com a troca dos gráficos (abaixo).

Texto de antes da decisão (08/12/2026):

**(a) Fonte mais aceita para o ponto de partida:** o USDA (FAS).
- Cotton: World Markets and Trade, nov/2026
  (https://apps.fas.usda.gov/psdonline/circulars/2026/11/cotton.pdf): "State reserve stocks and purchases are
  not publicly shared but USDA estimates that the reserve currently holds approximately 13.0 million bales"
  (~2,83 milhões t), depois das vendas de jul-set/2026.
- Outlook Forum de 19/02/2026 (https://www.usda.gov/sites/default/files/documents/2026AOF-cotton-outlook.pdf):
  tabela "State Reserve" com 15,0 milhões de fardos para 2024/25 a 2026/27, antes das vendas.
- Procuradas e sem número aberto:
  - StoneX (30/10/2026): "does not disclose its current stock levels", sem número;
  - relatório GAIN anual da China (fas.usda.gov devolve 403 ao requests e ao WebFetch);
  - CCFGroup, Mysteel e ICAC.

| Opção | Prós | Contras |
|---|---|---|
| USDA de fev/2026 (15,0 M fardos) como ponto de partida, menos as vendas lidas no CNCE | Ponto antes do programa; as vendas são dado oficial | Estimativa do USDA, sem método publicado; não conhece compras (5,5 M fardos importados em 2023/24, segundo o USDA, sem dado oficial) |
| USDA de nov/2026 (13,0 M fardos) como ponto, e o de fev como conferência | O mais recente | Já inclui as vendas: somar e subtrair de novo seria contar duas vezes |
| Mostrar só os números do USDA, com data, sem conta nossa | Nada estimado por nós | Não acompanha o estoque pregão a pregão |
| Não mostrar estoque | Seguro | Perde a "direção do estoque" do BACKLOG |

**(b) Dado público do próprio estoque:** não achamos nenhum.
- O governo e o CNCRC não publicam (o USDA diz o mesmo: "not publicly shared").
- O site da Administração Nacional de Grãos e Reservas (lswz.gov.cn) deu timeout daqui.

**"Direção do estoque" (compras − vendas):** só as vendas existem como dado oficial. O vendido acumulado é fato,
mas mostrá-lo como "direção do estoque" também é decisão do Rocco.

## Troca dos dois gráficos: decidida pelo Rocco em 15/12/2026 e feita no mesmo dia
- Preço de mercado: opção (a), CZCE, contrato principal, com marca no dia em que o contrato troca (CF609 → CF701
  em 11/08/2026). "Principal" = o de maior posição em aberto (主力, como o mercado chama), não o de maior volume:
  em 11/08 o CF609 ainda teve mais volume (178.033 lotes contra 141.546), mas o CF701 já tinha mais posição.
- Nota na tela: o leilão é físico no armazém (3128B) e o futuro é papel; a diferença sozinha não mede se a reserva
  vendeu caro ou barato.
- c/lb sem IVA (÷ 1,09), com a nota das diferenças para o ICE. Câmbio de 07/09: "data not available".
- Programas anteriores: opção (a), tabela com as divergências à mostra e o relatório de cada número.
- **Próximo passo:** o índice de Xinjiang (opção (c)) como segunda linha de mercado, físico. Precisa varrer IDs no
  cnce.cn, como os resultados (`ferramentas/testar_acesso_cnce_indice_xinjiang.py` já lê um artigo).
- Um bug achado no caminho: o leitor do H.10 não achava o rótulo "Unique Identifier: " (com espaço no fim, como
  veio com lastobs=121); corrigido em `china_reserve/testar_acesso_fed_h10.py`, com teste.

Texto da PARADA (15/12/2026):
Saem "Offered and sold per session" e "Cumulative sales by session number". Pouco informam: a oferta foi fixa
(~8.000 t por pregão) e o vendido ficou quase igual a ela. Entram três gráficos, todos com o eixo x em datas
de pregão (20/07 a 29/09/2026, 52 pregões).

**1. Preço do leilão contra um preço de mercado chinês.** Do lado do leilão usamos o preço "折3128" (equivalente
3128B), não o preço médio, porque o preço médio mistura classes. Do lado do mercado:

| Opção | Prós | Contras |
|---|---|---|
| (a) Futuro CZCE (algodão CF), contrato principal (o de maior posição em aberto) | Oficial e diário, num arquivo texto (`FutureDataDaily.txt`); robots.txt dá 404 (libera tudo, RFC 9309); o histórico cobre 20/07/2026 | É futuro, não físico; o principal muda (CF609 → CF701) e a linha dá um degrau; as páginas HTML da CZCE têm desafio contra robôs (412), só o arquivo estático responde; termos de uso não achados |
| (b) Futuro CZCE, um contrato fixo (ex.: CF701) | Sem degrau | O contrato escolhido nem sempre é o mais negociado |
| (c) 新疆棉花价格指数 3128B (índice de Xinjiang) em artigos do cnce.cn | Físico, mesma base 3128B do leilão | Achado só varrendo `articleid`, como os resultados; é conteúdo do 中国棉花信息网 (mesma ressalva da decisão 1); método e IVA não publicados |
| (d) (a) e (c) juntos | Futuro e físico lado a lado | Dois robôs a manter |

Conferido em 15/12/2026 (`china_reserve/testar_acesso_czce.py` e `ferramentas/testar_acesso_cnce_indice_xinjiang.py`):
- 20/07/2026: leilão com preço médio 17.488 e 3128 de 18.084 yuan/t; CZCE CF609 com ajuste de 15.965 yuan/t;
- 28/09/2026: leilão com preço médio 17.319 e 3128 de 17.984 yuan/t; índice de Xinjiang 3128B de 17.131 yuan/t.
- O CC Index 3128B (o índice nacional) não serve: ver `DESCARTADOS.md`.

**2. Estoque estimado caindo.** A conta decidida em 12/12/2026: 15,0 milhões de fardos menos o vendido acumulado
(t ÷ 217,72 kg). Termina em 13,12 milhões em 29/09/2026. O 13,0 do USDA de nov/2026 entra como ponto de
conferência, e o gráfico leva "Estimate" no título.

**3. Taxa de venda ao longo do programa:** a diária e a acumulada, ambas já no arquivo. A diária ficou em 100%
até 10/09 e caiu entre 11 e 20/09 (mínimo de 80,90% em 17/09), quando o preço médio caiu até 16.457 yuan/t. A
acumulada termina em 99,25%.

**Preço em c/lb.** A conta: yuan/t ÷ (CNY por USD do dia) ÷ 2.204,62 lb × 100.
- Fonte do câmbio: Fed H.10 (Federal Reserve, "Foreign Exchange Rates"), série
  `H10/H10/RXI_N.B.CH` ("Chinese Yuan", yuan por dólar), pelo pacote CSV do Data Download Program, sem chave.
  - Domínio público ("Please cite to the Board as the source", https://www.federalreserve.gov/disclaimer.htm).
  - robots.txt dá 404. Teste: `china_reserve/testar_acesso_fed_h10.py` (rodado em 15/12/2026: 11/12/2026 = 6,6808).
  - Cobre jul-set/2026 (20/07 = 6,7668; 29/09 = 6,7030). Falta nos feriados dos EUA ("ND"): no programa, só 07/09.
  - Proposta: no dia ND, "data not available" (pegar o dia anterior seria estimar).
  - O dia do câmbio é o dia do pregão em Pequim; o H.10 é a cotação do mesmo dia nos EUA.
  - FRED, BCE cruzado e CFETS: ver `DESCARTADOS.md`.
- **Imposto embutido: sim.** As regras de 2026 (articleid 317422, 第十条) dizem "计价单位为“元/吨”（含增值税）".
  O 第三十七条 manda emitir 增值税专用发票. A alíquota é 9%: a fórmula do preço mínimo (317424) é
  índice A × câmbio × (1 + 1% de tarifa) × (1 + 9% de IVA).
- O preço da CZCE também tem IVA (regras de entrega, art. 18). O ICE não tem.
- Proposta: mostrar o c/lb **sem o IVA** (÷ 1,09), com nota. Sobram diferenças que não corrigimos e que a nota
  lista:
  - local de entrega (armazém da reserva; o comprador paga 出库费 45 e 倒垛费 40 yuan/t, articleid 317425);
  - qualidade (3128B contra o SLM 1-1/16" do ICE);
  - tarifa de importação (1% na cota; fora dela, a tarifa deslizante ou 40%, de fonte secundária);
  - físico contra futuro.

**Programas de venda anteriores (2023 ou antes):** há, mas só totais em toneladas, sem preço médio, e só
  em relatórios do USDA (GAIN de Pequim, em `apps.fas.usda.gov/newgainapi`, robots.txt 404). Nada oficial chinês:
  os IDs de 2023 no cnce.cn voltam em branco (`DESCARTADOS.md`), e o lswz.gov.cn deu timeout.

| Programa | Ofertado | Vendido | Fonte |
|---|---|---|---|
| 2015 (10/07 a ago) | "more than 1 MMT" | 63.400 t | GAIN 4-5-2016 |
| 2016 (até 30/09) | não há | 2,66 Mt | GAIN 12-5-2016 |
| 2017 (mar a set) | não há | não há total ("more than 10 million bales" até agosto) | ERS Cotton and Wool Outlook, ago/2017 |
| 2018 (mar a 30/09) | 4,3 Mt | 2,51 Mt, **ou** 3,22 Mt na Tabela 7 do GAIN CH2023-0047 | GAIN 4-11-2019 |
| 2019 (05/05 a 30/09) | ~1,1 Mt | 998.000 t | GAIN 04-01-2020 |
| 2020 (01/07 a 30/09) | 504.000 t | 503.000 t, **ou** 500.000/500.000 na Tabela 7 do CH2026-0054 | GAIN 11-30-2020 |
| 2021, fase 1 (05/07 a 29/09) | 600.000 t (meta) | 630.400 t | GAIN CH2026-0054, Tabela 7 |
| 2021, fase 2 (08/10 a 30/11) | 912.000 t | 572.365 t | idem |
| 2022 | só compra: meta 500.000 t, comprado 85.500 t | — | idem |
| 2023 (13/07 a 14/11) | 1,19 Mt | 884.700 t, **ou** 880.000 t no CH2024-0053 | idem |
| 2014 | não há | não há | — |

  Frases conferidas nos textos dos PDFs. Opções: (a) tabela com esses totais, com fonte e os conflitos à vista;
  (b) só os anos em que duas fontes do USDA batem (2019, 2021 e 2023 com a diferença de 4.700 t); (c) não
  mostrar. Ao lado, o CH2026-0054 (22/04/2026) cita "an industry source" com o estoque da reserva em ~3 MMT
  (~13,8 M fardos): fonte anônima, só como nota, se tanto.

## Outras commodities — aguardando decisão do Rocco
Candidato mais parecido: o Centro Nacional de Comércio de Grãos (国家粮食交易中心, www.grainmarket.com.cn).
Respondeu 200 por https e tem uma lista "交易结果" (`/info/list/5?subType=10`). Não testado a fundo.
A Sinograin (中储粮) redireciona por JavaScript, e os resultados de trigo ficam num portal de assinante.

## Conferido
- Testes com recortes reais em `tests/fixtures/china_reserve/`:
  - artigos 320356 e 317648, a oferta 317625 e o ID em branco 317601;
  - a lista de anúncios (páginas 1 e 2), a home e o robots.txt.
- Preço médio ponderado de dois pregões conferido à mão.
- Dois testes partem de dado real alterado, porque falta o caso real: o número lido errado e o acumulado com um
  dígito a menos.
