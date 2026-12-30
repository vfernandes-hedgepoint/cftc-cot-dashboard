# Xinjiang — disponibilidade de água (Step 3, demanda 1 do BACKLOG)

Neve nas cabeceiras dos rios que irrigam o algodão e rios no mapa do topo. Feito em 07/12/2026 numa execução
autônoma do Claude (o Rocco autorizou que o Claude aprovasse o próprio plano depois do revisor). As escolhas
abaixo foram propostas pelo Claude e **aceitas pelo Rocco em 08/12/2026**, menos a 4 (rios), que o Rocco trocou
para o OpenStreetMap.

## Fontes
| Fonte | O que dá | Licença / termos | Teste de acesso (07/12/2026) |
|---|---|---|---|
| Open-Meteo, Historical Weather API, `models=era5_land` | `snow_depth` horário (m), desde 1950, ~6 dias de atraso | API gratuita só não comercial; dados CC BY 4.0 (open-meteo.com/en/terms). Uso de estudo, como a temperatura | `python -m ferramentas.testar_acesso_open_meteo_neve`: respondeu, 2 pedidos de 9 pontos, ~2 s; último dia 01/12/2026 |
| OpenStreetMap, pela Overpass API (`https://overpass-api.de/api/interpreter`), `way[waterway=river]` pelo nome em chinês | linhas dos rios, com `name` (chinês) e `name:en` | ODbL 1.0 (https://www.openstreetmap.org/copyright); Overpass pública só para consulta pontual | `python -m ferramentas.testar_acesso_overpass_rios` (07/12/2026, noite): Kaidu 35 trechos, Manas 24; a consulta completa levou ~51 s e ~4,7 MB. A Overpass deu 502 algumas vezes na mesma noite: repetir mais tarde |

Achados do Open-Meteo (pedidos reais de 07/12/2026, ponto 42,9 N / 84,2 E):
- ERA5-Land: `snow_depth` horário com valor. Os nomes diários `snow_depth_max/mean/min` também respondem, mas **não
  estão na documentação**: usamos o horário documentado e fazemos a média do dia aqui.
- ERA5-Land: `precipitation_sum`, `snowfall_sum`, `rain_sum` aceitos, mas só null (a documentação marca "-*1":
  o ERA5-Land usa a precipitação do ERA5 como forçante). `snow_depth_water_equivalent`: só null ("only CERRA").
- ERA5 (0,25°): precipitação e neve caída com valor; profundidade de neve só null.
- A documentação avisa: "Snow depth in ERA5-Land tends to be overestimated" e "please use it with care". Não diz
  se o `snow_depth` é a profundidade física ou o equivalente em água; a tela chama de "snow depth" e diz que
  profundidade não é água.
- Nenhuma das 9 células é de geleira: o mínimo de agosto foi 0,00 m em todas, 2018-2025.

## Decisões (aceitas pelo Rocco em 08/12/2026; a 4 trocada por ele)
1. **Indicador: profundidade de neve diária (ERA5-Land).** Aceita pelo Rocco (08/12/2026). Opções: (A) profundidade de neve ERA5-Land, 0,1°;
   (B) neve caída ou precipitação acumulada desde 1/out (ERA5, 0,25°; em mm de água, soma fácil); (C) as duas.
   Escolha A: responde direto "há neve para derreter?", a grade de 0,1° separa vale e pico, e o gráfico segue o
   molde dos outros. Contra: superestima (aviso da documentação), é uma célula, não a bacia, e não é água. B fica
   como próximo passo possível (o cliente já está testado em `testar_acesso_open_meteo_neve`).
2. **Pontos: 9 cabeceiras, um por rio** (aceita pelo Rocco, 08/12/2026), mostrados um por vez (seletor de rio em cada região). Opções: os 9; só os
   3 do BACKLOG (Sary-Jaz, Kaidu, Manas); média por região. Escolha: os 9, porque a neve varia muito de um rio para
   outro (em mar/2025, Kuytun 0,51 m e Ak-Say 0,19 m) e a média esconderia isso; e um seletor por região mantém a
   tela no formato Sul | Norte. Rio que abre: Aksu (Sary-Jaz) no Sul (o Aksu traz ~75% da água do Tarim, Bolch et
   al. 2022) e Manas no Norte.
3. **Inverno de 1/out a 30/jun, rotulado pela safra que alimenta** (aceita pelo Rocco, 08/12/2026), no seletor de anos do topo (decisão do Rocco de
   25/11/2026: um seletor só): a safra N mostra o inverno out/N-1 a jun/N, na mesma cor do ano. O inverno em
   andamento (que alimenta a safra seguinte, ainda fora do seletor, porque a safra não começou) entra sozinho
   quando a safra mais nova está marcada: linha cheia e grossa na cor do texto, com rótulo "2027 season (in
   progress)". A média de referência é a dos 5 invernos antes do mais novo desenhado (com o inverno em andamento,
   2022-2026), simples e só com os 5 anos no dia, como no GDD e no NDVI. Primeira versão tinha um seletor próprio
   de invernos; o revisor apontou que contrariava a decisão do seletor único e que o mesmo ano ficaria com duas
   cores. Trocado.
4. **Rios no mapa: OpenStreetMap (ODbL), baixado uma vez e salvo no projeto. Decisão do Rocco (08/12/2026)**, no
   lugar da proposta do Claude (Natural Earth 10m), para ter os traçados de Kaidu e Manas.
   - 20 rios pelo nome em chinês do OSM (`waterway=river`; tabela `RIOS_OSM_XINJIANG` no script), entre eles os 9
     dos pontos de neve: Kaidu, Kumarak (o Sary-Jaz do lado chinês), Toxkan, Kyzyl-Suu, Taxkorgan, Manas, Kuytun,
     Bortala e Jing. Nome na tela pela tabela, porque o `name:en` do OSM muda de um trecho para outro.
   - Trechos juntados por rio, recortados ao contorno de Xinjiang (o que fica no Quirguistão e no Cazaquistão sai)
     e simplificados a ~500 m (no mapa do topo, um pixel vale ~4 km).
   - Licença: ODbL 1.0. O GeoJSON em `dados/` é um banco derivado: leva fonte, licença e o link
     https://www.openstreetmap.org/copyright em `metadados`, e o rodapé do mapa mostra "© OpenStreetMap
     contributors" e a licença com o link. Num uso público, o banco derivado teria de ser oferecido sob ODbL.
   - Política da Overpass (wiki do OSM, lida em 07/12/2026): "You may use it for one-off manual queries"; uso por
     site ou app "is strongly discouraged". Por isso o script roda à mão, uma vez, e não ganha robô; a tela só lê o
     arquivo.
   - Antes (proposta de 07/12/2026, recusada): (a) Natural Earth 10m, sem Kaidu, Manas, Kaxgar, Kuytun, Bortala e
     Jing (ver DESCARTADOS); (b) OSM; (c) os dois.
5. **Ressalva das geleiras** (só artigos revisados; aceita pelo Rocco, 08/12/2026): Aksu 30–37% de geleira (Bolch et al. 2022,
   doi:10.1080/13504509.2021.1943723); Yarkant ~52%, 1961–2011 (Yin et al. 2017, doi:10.3390/w9030159; só o resumo
   lido, a MDPI devolveu 403); bacia do Tarim 41,5%, 1961–2006 (Gao et al. 2010, doi:10.1007/s11430-010-0073-4);
   Manas: chuva 42%, neve 37%, geleira 21%, 1982–2015 (Yang & Bai 2024, doi:10.1016/j.accre.2024.01.005). Quanto a
   neve explica nos outros rios, e qualquer parte para o Kaidu: "data not available" (o único número do Kaidu era
   de um artigo retratado). Hotan saiu da ressalva: não tem ponto. Cuidado: os artigos definem "geleira" de jeitos
   diferentes (Luo et al. 2018, doi:10.1038/s41598-018-34829-2), os números não se comparam direto.
6. **29/fev fora** do gráfico e da média (aceita pelo Rocco, 08/12/2026): o eixo usa um calendário fixo de 365 dias (out/2001 a jun/2002), para
   todos os invernos caírem nas mesmas datas. A tela avisa.

7. **Ligações rio → prefeitura sem fonte lida, mostradas assim mesmo.** Aceita pelo Rocco (08/12/2026). Kyzyl-Suu → Kashgar e Yarkant → condados
   de Kashgar (Yarkant, Makit, Bachu) vêm só da geografia. Opções: tirar os dois pontos (o Sul ficaria sem o oeste,
   onde Kashgar planta algodão); mostrar sem a ligação; mostrar com a ligação e um aviso. Escolha: mostrar, com o
   aviso no rodapé quando um deles está selecionado ("our reading of the map, not taken from a source").
   Pendência: achar fonte (anuário de Kashgar ou artigo de irrigação).

Ligações rio → prefeitura com fonte lida: Aksu (Wikipedia, Bolch et al. 2022), Kaidu → Bosten → Konqi/Korla
(Wikipedia; NASA Earth Observatory), Manas → Shihezi (Yang et al. 2017, doi:10.1038/s41598-017-18030-5), Kuytun e
Bortala/Jing (Bao et al. 2022, doi:10.1371/journal.pone.0272576; Zhang et al. 2020,
doi:10.1038/s41598-020-57898-8). **Sem fonte lida** (só geografia): Yarkant → condados de Kashgar (Yarkant, Makit,
Bachu) e Kyzyl-Suu → Kashgar. Fora por falta de fonte: Weigan/Muzat (Kuqa, Xayar, Toksu) e Jingou (Shawan).

## Pontos (`xinjiang/pontos_neve_xinjiang.py`)
| Rio | Região / irriga | Célula (lat, lon) | Alt. média da célula | Local |
|---|---|---|---|---|
| Kaidu | Sul / Bayingolin (Korla, via Bosten) | 43,0; 84,1 | 2.601 m | Bayanbulak |
| Aksu (Sary-Jaz) | Sul / Aksu | 42,2; 79,1 | 3.277 m | vale do Sary-Jaz, Quirguistão |
| Aksu (Toxkan) | Sul / Aksu | 40,9; 76,4 | 3.188 m | vale do Ak-Say, Quirguistão |
| Kaxgar (Kyzyl-Suu) | Sul / Kashgar | 39,7; 73,9 | 3.190 m | Irkeshtam, Quirguistão |
| Yarkant (Taxkorgan) | Sul / Kashgar | 37,8; 75,2 | 3.679 m | Tashkurgan |
| Manas | Norte / Shihezi | 43,5; 85,6 | 3.217 m | alto Manas |
| Kuytun | Norte / Tacheng (Wusu) | 43,8; 84,7 | 3.342 m | alto Kuytun |
| Bortala | Norte / Bortala (Bole) | 44,9; 80,1 | 3.228 m | alto Bortala |
| Jing | Norte / Bortala (Jinghe) | 44,1; 83,3 | 3.385 m | alto Jing |

Curso do rio: OpenStreetMap (Overpass, 07/12/2026, consulta feita pelo pesquisador só para achar o vale; a
política da Overpass foi lida depois, à noite, e aceita consulta pontual); lugares: GeoNames.
Cada ponto é pedido no centro da célula, sem correção de relevo (`elevation=nan`).

## Arquivos e atualização
- `data/processed/xinjiang/neve_cabeceiras_xinjiang_diaria.csv` (`;`, utf-8-sig): data, regiao, rio, prefeituras, local,
  latitude, longitude, altitude_celula_m, neve_cm, fonte, modelo, url_fonte, data_coleta. Uma linha por rio e dia,
  desde 01/10/2017 (inverno que alimenta a safra de 2018). `neve_cm` = média das 24 horas do dia local (UTC+6) do
  `snow_depth` em m × 100, 1 casa; dia com hora faltando = vazio; os dias finais sem as 24 horas saem. Sem data
  de publicação (a mesma exceção da temperatura): fica a data de coleta.
  `python -m xinjiang.atualizar_open_meteo_neve_xinjiang --gravar` (3 lotes de 3 pontos, 1 minuto entre lotes;
  ~2 min 15 s em 07/12/2026). Rebaixa a série inteira (o ERA5T recente é revisado). Trava: rio a menos, menos dias
  com valor ou último dia mais antigo → "ERRO, nada gravado" e código 1.
- `data/processed/xinjiang/rios_xinjiang_osm.geojson` (ODbL 1.0): uma linha por rio (20), recortada ao contorno e
  simplificada (shapely, só no script), com `nome` (da tabela) e `nome_zh` (do OSM); fonte, licença, link da
  licença, base do OSM (`data_publicacao`, a `timestamp_osm_base` da Overpass), consulta e coleta (as duas em UTC)
  em `metadados`. ~60 KB.
  O arquivo de hoje veio da rodada de 07/12/2026 às 22h14 de Brasília (01h14 UTC de 08/12), quando a coleta ainda
  saía na data local: por isso `data_coleta` 2026-12-07 e base do OSM 2026-12-08. As rodadas seguintes, para
  passar a coleta a UTC, deram 502 na Overpass e não gravaram nada (a trava funcionou). **Pendência:** rodar o
  script de novo quando a Overpass voltar; até lá, o rodapé mostra "OSM data as of 2026-12-08; collected
  2026-12-07" (base em UTC, coleta na data local).
  `python -m xinjiang.atualizar_osm_rios_xinjiang --gravar` (depois do contorno; um pedido de ~1 min). Rodar só
  à mão, quando preciso (política da Overpass). Trava: faltar um dos 20 rios, resposta com `remark` (a Overpass
  responde 200 pela metade quando estoura o tempo) ou menos rios que o atual.

## Tela
- Mapa do topo: os 20 rios do OSM em linha fina na cor do texto (nome no mouse) e os 9 pontos de neve em triângulo vazado (rio,
  local, o que irriga e altitude no mouse). Sem nome ao lado do triângulo: no mapa pequeno os nomes caíam sobre
  os das cidades (screenshot de 07/12/2026).
- Seção "Mountain snow at the rivers' headwaters" depois do NDVI: Sul e Norte lado a lado, cada um com o seletor de
  rio; cada rio com a sua escala (de ~10 cm no Manas a mais de 1 m no Sary-Jaz). Rodapé: fonte e atribuição do
  Open-Meteo, célula e altitude de cada rio mostrado, o aviso de superestimativa, a ressalva das geleiras, o 29/fev,
  último dia, coleta e o aviso legal. Sem o arquivo: "data not available". A seção fica dentro do fluxo da página:
  sem o arquivo de temperatura ou sem ano marcado no seletor, a página inteira já para antes (como o NDVI).

## Índice por região (pedido do Rocco, 15/12/2026): regra aprovada pelo Rocco em 15/12/2026 e feita
Aprovado: piso de 10% do pico, todos os rios ou nenhum, % sem teto. Feito em
`xinjiang/analise_indice_neve_xinjiang.py` (contas), `graficos_indice_neve_xinjiang.py` e
`secao_indice_neve_xinjiang.py`: no topo da seção da neve, o número de cada região no último dia do inverno mais
novo com todos os rios no arquivo, e o gráfico do índice (Sul e Norte lado a lado, mesmo seletor e cores, 100% =
média tracejada). Os gráficos em cm, rio a rio, seguem abaixo ("By river (detail)"). Arquivo da neve atualizado
antes (até 09/12/2026): South 87%, North 145% nesse dia. Testes com recorte real dos 9 rios
(`tests/test_analise_indice_neve_xinjiang.py`). Mapa: rios em azul, cor "água" do tema (`blueColor` no
`.streamlit/config.toml`), e a caixa "Show rivers".

Texto da PARADA, como foi proposto:
Visão principal nova: cada rio em % da sua própria média dos 5 invernos para aquele dia, e a média desses % entre
os rios da região ("South: 76% of normal snow"). Motivo do Rocco: as escalas vão de ~10 cm (Manas) a mais de 1 m
(Sary-Jaz), e uma média simples em cm seria dominada pelos rios fundos. O gráfico rio a rio continua, como detalhe
abaixo.

**Problema:** no começo de outubro e em junho a média de 5 anos de vários rios é zero ou quase, e o % explode.
Simulado com o arquivo de 07/12/2026 (cada inverno de 2023 a 2027 contra os 5 anteriores): sem regra, um rio chega
a 15.000% (Kaxgar, inverno de 2023), a média do Sul a 3.508% e o salto de um dia para o outro a 2.945 pontos. A
média de 5 anos fica abaixo de 1 cm em 10 dias no Sary-Jaz e em 54 no Kaxgar.

**Proposta do Claude:** o % de um rio só existe no dia em que a média de 5 anos dele for **pelo menos 10% do pico
da própria média** (o maior valor da curva média daquele rio no inverno). O % da região só existe no dia em que
**todos** os rios dela têm %; nos outros dias, a linha da região quebra e o número do topo diz "too little snow in
the 5-year average to compare; see each river below". O % não tem teto.

Por quê:
- Relativo ao próprio rio, como o índice: 1 cm é 4% do pico do Manas e 1% do do Sary-Jaz; um piso fixo em cm
  cortaria rios rasos demais e fundos de menos.
- Todos os rios ou nada: média com um rio a menos muda a composição da região de um dia para o outro e cria salto
  que não é neve (a mesma regra de "nunca média parcial" da média de referência).
- 10% e não 20%: com 10%, nenhuma região passou de 405% e o pior salto diário caiu para ~150 pontos; o índice cobre
  de ~fim de outubro/começo de novembro a ~fim de abril (Sul) e ~fim de maio (Norte). Com 20%, os saltos ficam
  abaixo de 50 pontos, mas o índice só começa em meados de novembro e acaba no começo de abril no Sul: perde a
  chegada da neve e o derretimento, justo o que o sales olha. Com 5%, ainda há rio a 1.900%.
- Sem teto: cortar em 300% seria esconder um número real; os rios acima disso aparecem na dica do mouse.

No último dia do arquivo (01/12/2026, inverno da safra de 2027, contra 2022–2026), com essa regra: North 126%,
South 76% (Kaxgar 7%, Toxkan 11%, Sary-Jaz 64%, Yarkant 86%, Kaidu 213%). Os 9 rios passam no piso nesse dia.

## Espessura dos rios no mapa: decidida pelo Rocco em 15/12/2026 (opção B) e feita no mesmo dia
- Três larguras (3,2 / 1,8 / 1,0 px) pelo papel do rio, em `xinjiang/espessura_rios_xinjiang.py`; a tela
  diz que é um agrupamento nosso, não vazão medida, e o grupo aparece no mouse.
- A base das cabeceiras está no próprio OSM: a linha de cada uma encosta na do rio que ela forma (teste em
  `tests/test_espessura_rios_xinjiang.py`). Kuytun, Bortala e Jing finos por serem menores: julgamento nosso.
- Rio novo no script sem grupo na tabela: sai com a largura do meio e "not grouped yet" no mouse; um teste exige
  que a tabela cubra todos os rios do script.
- **Próximo passo (opção A), só se o Rocco ler a licença:** HydroRIVERS, com a largura pela vazão média estimada.
  O Rocco lê a licença no PDF da documentação técnica e baixa o arquivo da Ásia à mão (o host proíbe robôs); um
  script nosso recorta Xinjiang e casa cada trecho com o nome do OSM.

Texto da PARADA (15/12/2026):
Pedido: o Tarim grosso, os afluentes finos. Pergunta: a licença do HydroRIVERS (HydroSHEDS) permite o nosso uso,
com atribuição?

**O que foi lido (15/12/2026, requests com User-Agent honesto, só páginas que o robots.txt libera):**
- Página do produto (https://www.hydrosheds.org/products/hydrorivers): "The HydroRIVERS database is freely available
  for scientific, educational and commercial use. The data are distributed under the same license agreement as the
  HydroSHEDS core products, which is included in the HydroSHEDS Technical Documentation."
- A página também diz que cada trecho traz ordem do rio e "an estimate of long-term average discharge" (vazão média
  estimada por modelo, não medida). Arquivo da Ásia: 103 MB (geodatabase).
- O texto da licença (atribuição exigida, redistribuição de derivados) fica só no PDF
  `data.hydrosheds.org/file/technical-documentation/HydroSHEDS_TechDoc_v1_4.pdf`. **Não li:** o robots.txt de
  `data.hydrosheds.org` é `User-agent: * / Disallow: /`. Os dados para baixar ficam no mesmo host.
- O robots.txt de `www.hydrosheds.org` só traz o sitemap (libera). Os termos do site
  (https://www.hydrosheds.org/terms-of-use) mandam para a licença de cada produto.

**Resposta:** pela página do produto, o uso (inclusive comercial) é permitido; a atribuição exata e se podemos
versionar um recorte no Git: **não sei** (estão no PDF que não li). Dois obstáculos à parte:
1. Baixar: o host dos arquivos proíbe robôs. Um script nosso não pode baixar; só o Rocco, à mão, no navegador.
2. O HydroRIVERS não tem nome de rio (só geometria e atributos numéricos, segundo a página). Para manter o nome no
   mouse, cada trecho teria de ser casado com a linha do OSM por proximidade.

| Opção | Prós | Contras |
|---|---|---|
| (A) HydroRIVERS: o Rocco lê a licença no PDF (navegador) e baixa o arquivo da Ásia à mão; um script nosso recorta Xinjiang e dá a espessura pela vazão média estimada | Espessura vem de um dado, não de escolha nossa; vale para qualquer rio | Licença exata ainda não lida; sem script de download (robots); vazão de modelo; casar com os nomes do OSM; não sei se o norte (Irtysh) está no arquivo da Ásia ou no da Sibéria |
| (B) Tabela nossa, sobre as linhas do OSM que já temos | Sem fonte nova nem licença nova; os nomes continuam | A espessura é classificação nossa, não medida; a tela tem de dizer isso |

**Proposta para (B):** três espessuras, pelo papel do rio na bacia (geografia conhecida, a escrever na tabela com
a fonte de cada ligação):
- grossa: Tarim, Ili, Irtysh (o rio principal de cada bacia);
- média: Aksu, Yarkant, Hotan (os três que ainda chegam ao Tarim), Kaidu, Konqi, Qarqan, Kaxgar, Manas;
- fina: Kumarak (Sary-Jaz) e Toxkan (formam o Aksu), Taxkorgan (do Yarkant), Kyzyl-Suu (do Kaxgar), Yurungkax e
  Karakax (formam o Hotan), Kuytun, Bortala, Jing.
- Na tela: "Line width: our grouping by each river's role (main river, large tributary, headwater branch), not
  measured flow."

**Recomendação do Claude:** (B) agora. Se o Rocco ler a licença no PDF e quiser a vazão, (A) depois, como troca da
tabela pela vazão.

## Conferido
- Média do dia: a média das 24 horas da resposta real (Manas, 28/02/2024) bate com o arquivo (7,2 cm); teste
  `test_media_das_24_horas_conferida_a_mao`.
- Média de referência à mão: Manas, 1/mar, invernos 2021–2025: (16,0 + 3,0 + 32,0 + 6,5 + 37,8) / 5 = 19,06 cm
  (`test_media_dos_5_invernos_antes_de_2026_conferida_a_mao`).
- Screenshot (Edge headless, 07/12/2026): os dois gráficos da neve desenham as linhas de 2026, a do inverno de 2027
  em andamento e a média 2022–2026; o mapa mostra os rios e os triângulos.

## Pendências
- Robô do GitHub Actions para `atualizar_open_meteo_neve_xinjiang` (junto com os da temperatura e do NDVI).
- Indicador B (neve caída / precipitação de inverno acumulada, ERA5) se o Rocco quiser a parte "água".
- Fonte para Kyzyl-Suu e Yarkant → Kashgar (decisão 7).
- No gráfico do Manas, o rótulo "2027 season (in progress)" fica sob as linhas de dezembro (conferência de
  07/12/2026); legível no Sary-Jaz. Ajuste de layout, sem efeito nos números.
