# Xinjiang — volume de inspeção do algodão (公检), termômetro da produção; demanda 2 do BACKLOG

Situação em 09/12/2026: **robô da captura no main** (ver "Robô da captura"); a primeira rodada no GitHub
(48294558236) ficou vermelha no passo do commit, corrigido no branch `demanda-2-robo-correcao`. Tela ainda não feita.

**Rótulo (correção do Rocco, 08/12/2026):** o número é o 公证检验量 (volume inspecionado), **não a produção**. No
arquivo e na tela ele se chama **"China cotton inspection volume (cumulative, season to date)"**, com a nota curta
(texto da tela, em inglês): *"A gauge of how the crop is coming in, not production itself: it counts cotton
officially inspected so far this season."*

Situação em 08/12/2026 (manhã): **decisão do Rocco tomada: total nacional, rotulado como China** (ver abaixo).

Situação em 07/12/2026 (execução autônoma do Claude): travada em parte, esperando decisão do Rocco. Nenhuma
fonte pública que respeite as regras do projeto dá Xinjiang separado, fardos ou histórico. Ficou pronto o caminho
para acumular o total nacional da manchete diária do cottonchina (cliente, script com trava, arquivo, testes); a
seção da tela não foi feita, porque hoje não há nenhum ponto para mostrar nem para conferir no screenshot.

## O que o sales viu
"Official inspections under the regulatory framework in Xinjiang: 1,000 processing enterprises, with 21,292,144
bales inspected, weighing 4.809 million tonnes" é a tradução de "新疆监管类公证检验" do boletim diário do China Fibre
Quality Monitoring Center (中国纤维质量监测中心, CFQMC). Exemplo do texto completo (repostagem no Sina, 26/03/2026,
"来源：西域棉花网"): "截止到2026年3月25日24点 … 新疆监管类公证检验：1019家加工企业，检验数量33221144包，检验重量
749.9806万吨".

## Fontes
| Fonte | O que dá | Acesso (07/12/2026) | Situação |
|---|---|---|---|
| CFQMC, `ccqsc.cfqmc.cn` (sistema de estatística do 公检) | origem oficial: Xinjiang, empresas, fardos, toneladas, qualquer data de corte, desde 2015 | não aceita conexão da rede do Rocco por http (`testar_acesso_cfqmc_ccqsc`, código 1); https recusado num servidor nos EUA, http não testado de lá | descartada por ora (DESCARTADOS) |
| 中国棉花信息网 (cottonchina.org.cn), home | manchete "【棉花公检】AAAA年度全国棉花公证检验量N万吨（截至…）": total **nacional** em 万吨 e data de corte | robots.txt permite só a home "/" (as páginas .php, com o texto completo, são proibidas); a manchete fica poucas horas na home | usada (decisão provisória abaixo) |
| cottonchina, seção /english/ | títulos "Aggregate of Cotton Classed by Region (as of …)" | o conteúdo pede login | descartada |

Termos do cottonchina: rodapé "Copyright © 1999 by cottonchina All Rights Reserved"; sem página de termos de uso.
Mostrar um número de manchete com fonte e link, para estudo, parece caber; não copiamos texto de notícia.

## Decisão (proposta pelo Claude em 07/12/2026; decidida pelo Rocco em 08/12/2026)
**Decisão do Rocco (08/12/2026): aceitar o total nacional, rotulado como China.** Xinjiang, fardos e safras
anteriores ficam "data not available" na tela.

Proposta original: **acumular o total nacional da manchete da home do cottonchina, de agora em diante**, rotulado como China (não
Xinjiang), com a data de corte, a de publicação (o `newstime` do link e a hora ao lado) e o link da notícia.
Opções consideradas (pesquisa de 07/12/2026, resumida aqui e no DESCARTADOS):
1. CFQMC (`ccqsc`) de outra rede (GitHub Actions): dado oficial completo e com histórico. Contra: não respondeu de
   fora da China; endpoint AJAX sem documentação; um resumo de busca atribui ao art. 26 do 《棉花质量公证检验实施暂行
   办法》 a regra "其他单位和个人未经同意不得擅自使用" (não conferido no PDF).
2. Pedir autorização ou acesso ao CFQMC ou ao 全国棉花交易市场 (login da seção inglesa): uso limpo, mas lento.
3. **Total nacional do cottonchina, daqui para frente** (escolhida): funciona e respeita o robots.txt. Contra: sem
   Xinjiang (em 25/03/2026 Xinjiang foi 749,98 de 760,37 万吨, ~98,6%, mas mostrar o nacional como Xinjiang seria
   estimar), sem fardos, sem safras anteriores, e a manchete só fica algumas horas na home: o script precisa rodar
   várias vezes por dia na safra (robô do GitHub Actions, que é da demanda 5).
4. Lançar à mão números de repostagens (Sina etc.): tem Xinjiang e fardos, mas é manual, esparso e de terceiros, e o
   projeto pede um script por fonte.
5. API do app da China Cotton Association: sem documentação, com assinatura antirrobô no JavaScript; descartada.

**O que o Rocco precisava decidir (07/12/2026):** (a) se vale criar já o robô que roda a captura a cada 1-2 horas
(adianta uma parte da demanda 5); (b) se pede acesso ao CFQMC; (c) se aceita mostrar o total nacional no lugar de
Xinjiang.
- (c) decidida em 08/12/2026: sim, rotulado como China.
- (a) decidida em 08/12/2026: sim; robô de hora em hora, no minuto 17 (ver "Robô da captura").
- (b) sem decisão registrada.

## Arquivo e atualização
- `data/processed/china_production/inspecao_algodao_china_cottonchina.csv` (`;`, utf-8-sig, fim de linha `\n`), ainda não existe:
  ano_algodao, data_corte, mil_toneladas_china (万吨 × 10), indicador (o rótulo acima), link_noticia,
  data_publicacao (hora de Pequim, do site), vista_em_utc (a rodada do robô que viu a manchete pela primeira vez),
  fonte, url_fonte, data_coleta (dia UTC da rodada). Uma linha por data de corte.
- **Só números, datas e links** (pedido do Rocco, 08/12/2026): o título da notícia não é gravado. `indicador` e
  `fonte` são nomes fixos nossos, não texto do site. Até 08/12/2026 o arquivo previsto ficava em `data/processed/xinjiang/`,
  com a coluna `titulo`; mudou antes de existir, sem nada a migrar.
- `python -m xinjiang.atualizar_cottonchina_inspecao_algodao --gravar` (~2 s): confere o robots.txt, lê a home e
  acrescenta a data de corte nova. Trava (código 1, nada gravado): a mesma data de corte com dois números (na
  mesma leitura ou contra o arquivo); o acumulado do ano algodoeiro caindo de um corte para o seguinte; a home, ou o
  caminho para onde ela redireciona, proibida no robots.txt (código 3, "bloqueado"). A mesma manchete duas vezes na
  home vira uma linha.
  - Sem 【棉花公检】 na home agora (fora da safra, ou a manchete já saiu): estado "sem manchete agora", **código 0
    (verde)**, o normal em ~21 horas do dia. Só vale se a home tiver a lista de notícias de sempre (ao menos 8 itens
    com link `news_showa.php`, título e hora "MM/DD HH:MM"; eram 14 em 13/01/2026 e 15 em 10/08/2026, cópias do
    Internet Archive). Sem ela: código 1 (layout mudou, ou a página não é a home).
  - 【棉花公检】 na home, mas fora do padrão da regex: código 1 (layout ou título mudou; alguém olha).
  - **Limite (08/12/2026):** se o site trocar só a etiqueta (ex.: 【公检】 no lugar de 【棉花公检】) e mantiver a lista,
    a home não distingue isso de "sem manchete": a rodada fica verde. Quem pega esse caso é o alarme abaixo.
  - Alarme "sem corte novo" (código 4, vermelho): rodada verde sem dado novo, mas a última data de corte nova foi
    vista (`vista_em_utc`) há mais de **3 dias**. **Vermelho só na primeira rodada de cada dia UTC** (pedido do
    Rocco, 15/12/2026; até então era a rodada das 01 h UTC, que o cron do GitHub pulou em 13 e 15/12); nas outras,
    a rodada fica verde e o aviso vai só para o resumo (pedido do Rocco, 08/12/2026: na entressafra e no Ano-Novo
    chinês, vermelho em toda rodada seriam dezenas de e-mails por dia). Quem diz se é a primeira: o passo "Listar as
    rodadas recentes" grava `gh run list` (permissão `actions: read`) e `xinjiang/primeira_rodada_do_dia_github.py`
    olha se outra rodada do workflow foi criada antes no mesmo dia UTC. Se a lista falhar, a rodada é tratada como a
    primeira (um vermelho a mais, nunca um alarme calado); o resumo diz o motivo. Proposta, a calibrar: nas duas manchetes que temos (13/01/2026 e
    07/12/2026) o corte era o dia anterior, inclusive um domingo; não sabemos o intervalo no Ano-Novo chinês nem
    fora da safra (a cópia de 10/08/2026 não tinha manchete, mas uma cópia não diz se elas pararam). Sem arquivo
    (antes da primeira captura), não há alarme.
  - Em 07/12/2026, rodado à tarde de Pequim: sem manchete (ela foi vista às ~11:30 e saiu em ~3 horas).
- Teste de acesso: `python -m ferramentas.testar_acesso_cottonchina` (07/12/2026, manhã de Pequim: respondeu,
  "2026年度全国棉花公证检验量520.61万吨（截至2026.12.06）", ~4 s; à tarde: código 2, sem manchete).

## Robô da captura (`.github/workflows/capturar_producao.yml`)
- **Desde 15/12/2026 (pedido do Rocco), EM TESTE: cron `*/20 1-6 * * *` (UTC)**, a cada 20 minutos entre 01:00 e
  06:59 UTC (09:00-14:59 de Pequim), a janela da manchete (publicada às ~11:00-12:00 de Pequim e vista entre 03:53
  e 06:03 UTC de 09 a 15/12), e nada fora dela. **Conferir em uma semana (por volta de 22/12/2026)** com
  `gh run list --workflow capturar_producao.yml`: se o GitHub respeitou a frequência (até 18 rodadas por dia, todas
  entre 01:00 e 06:59 UTC) e se as manchetes pararam de escapar (um corte por dia útil no arquivo, sem buracos
  como os de 11 e 12/12). Até 15/12/2026 era `17 * * * *`; o que se viu com ele está abaixo.
- `workflow_dispatch`; Python 3.11; `pandas>=2.1,<3` e `requests`.
- **Na prática, o cron do GitHub está rodando a cada ~2 horas, não de hora em hora** (contagem de 15/12/2026 com
  `gh run list --workflow capturar_producao.yml`, rodadas por dia em UTC):

  | Dia (UTC) | Agendadas | Manuais |
  |---|---|---|
  | 09/12 (a 1ª agendada às 13:55) | 6 | 1 (11:45, a 48294558236, vermelha) |
  | 10/12 | 12 | 0 |
  | 11/12 | 12 | 0 |
  | 12/12 | 12 | 0 |
  | 13/12 | 13 | 0 |
  | 14/12 | 12 | 0 |
  | 15/12 (até 14:59 UTC) | 8 | 0 |

  75 agendadas, intervalo médio de 118 min (de 67 a 160), em minutos variados (não no 17). Todas verdes; só a
  manual de 09/12 ficou vermelha. Efeito no alarme "sem corte novo": ele só fica vermelho numa rodada que roda
  de fato entre 01:00 e 01:59 UTC, e em 13/12 e 15/12 não houve nenhuma nessa hora (00:18 e 02:58; 00:23 e 02:56).
  Cortes capturados até aqui: 09, 10, 13 e 14/12 (vistos entre 03:53 e 06:03 UTC). Os cortes de 11 e 12/12 não
  estão no arquivo: não sei se não houve manchete nesses dias (seriam publicadas no sábado e no domingo) ou se ela
  saiu da home entre duas rodadas.
- Por que de hora em hora (até 15/12/2026): a manchete fica ~3 horas na home (vista às ~11:30 de Pequim em 07/12/2026 e fora ~3 horas
  depois); de 2 em 2 horas sobraria uma tentativa, e o cron do GitHub atrasa e às vezes pula rodadas. Minuto 17:
  fora da hora cheia, quando o cron mais atrasa. Com `vista_em_utc` e `data_publicacao` acumuladas, dá para
  estreitar a janela com dado (pedido do Rocco).
- Cada rodada confere o robots.txt (via `china_cotton_common/robots_txt_sites.py`, com Crawl-delay) antes de ler a home;
  se ele passar a proibir, a rodada sai "bloqueado" (vermelha) sem ler a home.
- Resumo no GITHUB_STEP_SUMMARY: estado, detalhe, Crawl-delay lido do robots.txt nesta rodada, último valor do
  arquivo e o commit. Verdes: capturou, sem manchete agora, sem mudança. Vermelhos: erro (1), bloqueado (3), sem
  corte novo (4).
- Commit **direto no main, só em `data/processed/china_production/`, só se o arquivo mudou**, mensagem `dados(producao): ...`
  (exceção autorizada pelo Rocco em 08/12/2026, registrada no CLAUDE.md). Mudança fora da pasta: erro, nada
  commitado. Rodada fora do main (teste): nunca commita. Se o main andar no meio, `pull --rebase` e nova tentativa
  (até 3).
- Primeira rodada no GitHub (09/12/2026, 11:45 UTC, rodada `48294558236`, pelo botão): a captura deu "sem manchete
  agora" (certo), mas o passo do commit saiu com código 128: antes da primeira captura `data/processed/china_production/` não existe
  e `git add -- data/processed/china_production/` morre com "pathspec did not match any files". Corrigido: o passo olha antes o
  `git status` da pasta e, sem nada a listar, sai verde sem commit ("nada mudou em data/processed/china_production/"). O passo
  "Resumo de falha" passou a dizer qual passo falhou, não só o estado da captura. Os dois blocos em bash são
  testados direto do yml, num repositório descartável com remoto bare
  (`tests/test_passo_commit_robo_producao.py`: pasta inexistente, pasta vazia, primeira captura, dado igual,
  mudança fora da pasta, rodada fora do main, main que andou no meio, resumo de falha).
- Actions em Node 24 (09/12/2026, conferido no GitHub): `actions/checkout@v7` (v7.0.1) e `actions/setup-python@v7`
  (v7.1.0), ambas com `using: node24` no action.yml; as v4/v5 de antes eram Node 20. Desde a v6 a checkout guarda a
  credencial num arquivo à parte; o push do robô com ela só fica provado na primeira captura de verdade.
- Acesso a partir do GitHub (08/12/2026, 13:43 UTC, rodada `48073033521` do "Testar acesso às fontes"): o
  cottonchina respondeu (robots.txt lido, home permitida e lida em 2,4 s), sem manchete naquela hora (21:43 de
  Pequim). O CFQMC de novo não aceitou conexão. Da rede do Rocco, no mesmo dia, o cottonchina não abriu conexão
  (timeout de 30 s, duas vezes).
- Custo: o repositório é privado; ~1 min por rodada, ~720 min/mês de Actions.
- **Entressafra (decisão do Rocco, 08/12/2026): o Rocco desativa o workflow em Actions** ("Capturar volume de
  inspeção (公检)" > "..." > Disable workflow) **e o reativa quando a safra voltar** (Enable workflow). Desativado,
  não roda nem gasta minutos; o arquivo fica como está. Ao reativar, a primeira rodada sem corte novo dá o alarme
  (a última data vista é da safra anterior) até aparecer a primeira manchete.

## Tela (feita em 15/12/2026, branch `demanda-2-tela`)
Decisões do Rocco de 15/12/2026: seção depois do NDVI; os pontos do Internet Archive como pontos soltos; o CNCE
para o histórico fica para depois (não varrer IDs agora); eixo x em dias desde 1º de setembro; ritmo entre duas
capturas comparado com safras anteriores quando houver ponto perto; % já inspecionado da estimativa do USDA,
rotulado como estimativa.

Feito (`xinjiang/secao_inspecao_algodao.py`, contas em `analise_inspecao_algodao.py`, gráfico em
`graficos_inspecao_algodao.py`):
- Último valor (5.732,2 mil t, corte 14/12/2026), publicação e link da manchete; "Xinjiang alone and bales: data not
  available".
- % da estimativa do USDA: 77% (5.732,2 ÷ 7.402,6 mil t = 34.000 mil fardos de 480 lb, PSD de dez/2026), rotulado
  "estimate". Fonte: `xinjiang/atualizar_usda_psd_algodao_china.py` → `data/processed/china_production/producao_algodao_china_usda_psd.csv`
  (apps.fas.usda.gov sem robots.txt, 404; arquivo público "psd_cotton_csv.zip", domínio público). O ano comercial
  N do USDA (ago-jul) casa com o ano algodoeiro N (set-ago). Atualização à mão (sem robô), uma vez por mês, depois
  do WASDE.
- Gráfico: eixo x em dias desde 1º/set; a safra em andamento em linha com as capturas do robô; as anteriores em
  pontos soltos do Internet Archive; safras marcadas no seletor na cor do ano, as outras em cinza; linha tracejada
  da estimativa do USDA.
- Ritmo: mil t/dia = diferença ÷ dias entre as datas de corte, para cada par de capturas seguidas do robô. Ao lado,
  o ritmo de safra anterior mais perto da mesma data: intervalo de até 14 dias entre dois pontos do Archive, com o
  meio a até 14 dias do meio do atual (regra do Claude, a revisar). Em 15/12/2026: 13→14/12 = 58,3 mil t/dia
  contra 72,9 em 21→22/12/2021.
- Histórico: `xinjiang/atualizar_archive_inspecao_algodao.py` → `data/processed/china_production/inspecao_algodao_china_internet_archive.csv`.
  **25 pontos, não 22**: três cópias tinham duas manchetes na lista (01 e 02/10/2024; 08 e 09/03/2026; 14 e
  15/04/2026), e a contagem da PARADA pegava uma por cópia. Por ano: 2021: 4, 2022: 3, 2023: 3, 2024: 8, 2025: 7.

**Alerta do ritmo (pedido do Rocco em 15/12/2026, branch `demanda-2-alerta-ritmo`):** acima da tabela do ritmo, um
aviso automático sobre o intervalo mais recente.
- Referência (ajuste do Rocco, 15/12/2026): de cada safra anterior, o intervalo de até 14 dias mais perto da data
  (meio a até 14 dias), um por safra; com uma safra só, o ritmo dela; com mais, a média delas. A tabela continua
  mostrando só o mais perto.
- Mais de 15% abaixo ou acima, o texto diz contra o quê comparou: "Ginning pace 20% slower than 2021/22 at this
  date (only comparable point)", ou "... than the average of N earlier seasons at this date (X thousand t/day)",
  seguido dos ritmos de cada um. Nunca "previous seasons" com um ponto só.
- Sem referência perto: "Ginning pace: not enough history to compare".
- Dentro de ±15%: nenhum aviso (o pedido fala só de acima ou abaixo).
- O limiar é `LIMIAR_ALERTA_RITMO_PCT` em `analise_inspecao_algodao.py`; a conta usa o valor sem arredondar.
- O texto é o do pedido ("ginning"); a nota diz que é medido pelo algodão inspecionado, um termômetro do
  descaroçamento, não o descaroçamento em si.
- Em 15/12/2026: 13 → 14/12, 58,3 mil t/dia contra 72,9 em 2021/22 (21 → 22/12), a única safra perto: "20% slower than 2021/22 at this date (only comparable point)".

Texto de antes da tela: "China cotton inspection volume (cumulative, season to date)" com a nota curta acima; nunca
"production". Quando houver pontos: o ano algodoeiro N (set/N a ago/N+1) casa com a safra N do seletor do topo;
total nacional acumulado por data de corte; "Xinjiang: data not available"; safras anteriores "data not
available"; fonte, data de corte, publicação, coleta e o aviso legal no rodapé.

### PARADA 1 da tela (15/12/2026), decidida pelo Rocco no mesmo dia (acima)
**Onde (proposta do Claude):** seção própria na aba Xinjiang, **depois do NDVI e antes da neve**, seguindo o
seletor de anos do topo. No começo da seção vêm o último valor, a data de corte e o link; embaixo, o gráfico do
acumulado. Por quê:
- O ano algodoeiro N (set/N a ago/N+1) é a colheita da safra N que a temperatura e o NDVI acima descrevem. A ordem
  da página fica sendo a do ciclo: safra, colheita, neve da safra seguinte. A safra marcada no seletor sai na
  mesma cor aqui.
- No topo da página, acima do seletor, o número seria o primeiro da aba, mas ficaria fora do seletor (a regra é
  um seletor só para tudo o que está abaixo dele). Ali, um número nacional também seria a primeira coisa que se lê
  numa aba chamada Xinjiang.

**Histórico das safras anteriores: há fonte pública.**
1. **Cópias da home do cottonchina no Internet Archive.** O robots.txt do cottonchina permite a home; o
   web.archive.org não tem robots.txt (404 em 15/12/2026). O índice (CDX) tem 113 cópias da home desde 2019.
   Baixei as 100 de setembro a julho, uma a cada 10 s, sem bloqueio, mais a de 13/01/2026 que já estava salva.
   Pontos no formato de hoje ("AAAA年度全国棉花公证检验量"):

   | Ano algodoeiro | Pontos | Datas de corte |
   |---|---|---|
   | 2021 | 4 | 01/11/2021, 21/12, 22/12, 06/03/2022 |
   | 2022 | 3 | 06/10/2022, 02/02/2023, 08/03/2023 |
   | 2023 | 3 | 01/10/2023, 11/04/2024, 22/04/2024 |
   | 2024 | 7 | 02/10/2024, 13/10, 04/11, 09/02/2025, 24/04, 18/05, 16/06 |
   | 2025 | 5 | 11/12/2025, 12/01/2026, 03/03, 09/03, 15/04 |

   São **22 pontos em 5 safras**, esparsos: na tela, pontos soltos, nunca ligados por linha (ligar seria
   interpolar). Em 2019 há mais 4 manchetes em outro formato ("新体制棉花公证检验", só o "novo sistema"): não
   entram, porque não é o mesmo indicador. 2020: nenhum ponto. Exemplo de comparação: 516,83万吨 em 11/12/2025
   contra 542,21 em 09/12/2026.
2. **Artigos do CNCE (cnce.cn, `news_show.php?articleid=N`), achados pelo pesquisador em 15/12/2026.** Os mesmos
   artigos do cottonchina, com o mesmo articleid, no texto inteiro: nacional com fardos e, em alguns dias, Xinjiang.
   Ele leu artigos das safras 2023 a 2026. Pelo que viu, deve haver um por dia de publicação, mas **não sei
   quantos pontos há**, porque ninguém varreu os IDs. Contras:
   - não há lista: só se acha varrendo IDs (~36 por dia, horas por safra);
   - o robots.txt do cottonchina proíbe essas páginas `.php` no host dele, e o do cnce.cn está em branco (o mesmo
     caso da decisão 1 da reserva, aceita para a reserva, não para o 公检);
   - Xinjiang às vezes só vem em imagem.

   Teste de acesso: `ferramentas/testar_acesso_cnce_inspecao.py`. O pesquisador rodou com código 0; quando eu rodei
   de novo, o cnce.cn cortou a conexão (ConnectionResetError).

**Proposta:** usar já os 22 pontos do Archive (fonte limpa, baixada uma vez, com o link de cada cópia). O CNCE fica
para depois, se o Rocco aceitar o mesmo argumento da reserva.

## Conferido
- Leitura da manchete com a lista real da home de 13/01/2026 (cópia do Internet Archive): 681,92 万吨 = 6.819,2 mil t,
  corte 12/01/2026, publicada 13/01/2026 09:17 (`tests/test_cottonchina_inspecao_algodao.py`).
- Origem das fixtures (registrada nos testes, 08/12/2026): a de 13/01 é o `<ul>` da lista da cópia
  https://web.archive.org/web/20260113033336/https://cottonchina.org.cn/ (03:33 UTC, a única daquele dia),
  conferida letra por letra contra a cópia crua; a de 10/08 (sem manchete) vem de
  https://web.archive.org/web/20260810135239/https://cottonchina.org.cn/, a cópia mais recente da home no Archive
  (nenhuma desde 01/10/2026).
- Regra do robots.txt com o arquivo real de 07/12/2026: home permitida, `.php` proibido.
- Rodada do robô com os mesmos recortes (`tests/test_robo_captura_inspecao_algodao.py`): capturou, depois "sem
  mudança" sem tocar o arquivo; o mesmo dado regravado dá os mesmos bytes; robots.txt proibindo = bloqueado;
  layout mudado = erro; nenhum texto do site no arquivo.
- Passo de commit do yml rodado no Git Bash contra um repositório descartável (08/12/2026): sem mudança = sem
  commit; mudança fora da pasta = erro; ramo de teste = sem commit; main andou no meio = rebase e push.
