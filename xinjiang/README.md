# Módulo Xinjiang — monitor do algodão de Xinjiang

**Etapa atual (25/11/2026): Step 1 pronto (temperatura diária em `data/processed/xinjiang/` e contas de GDD, geada e
calor); tela com o mapa do topo e os gráficos 1 (Tmin/Tmax diárias da safra), 2 (GDD acumulado) e 3 (dias de
geada e de calor por safra).** A proposta do índice foi aprovada pelo Rocco em
25/11/2026, com os ajustes registrados abaixo.
**Step 2 (01/12/2026): NDVI da GLAM na máscara de algodão GDA 2025, Xinjiang inteiro**, em
`data/processed/xinjiang/ndvi_xinjiang_glam_8dias.csv`; gráfico 4 na tela. Ver "NDVI: GLAM" e "Arquivo do NDVI".
**Step 3 (07/12/2026): neve nas cabeceiras de 9 rios (ERA5-Land) e rios no mapa (OpenStreetMap, ODbL)**, com as
decisões aceitas pelo Rocco em 08/12/2026 (a dos rios trocada por ele para o OSM). Fontes, regras, arquivos e decisões em [AGUA.md](AGUA.md) (fora deste
README, que já passa de 300 linhas).

**Volume de inspeção do algodão, 公检 (demanda 2): "China cotton inspection volume (cumulative, season to date)",
total nacional; termômetro da produção, não a produção (decisões do Rocco, 08/12/2026)**. Robô da captura de hora
em hora (`.github/workflows/capturar_producao.yml`, grava em `data/processed/china_production/`); falta a tela; ver
[PRODUCAO.md](PRODUCAO.md).

## Testes de acesso (da raiz, no `.venv`)
| Fonte | Script | Resultado em 24/11/2026 |
|---|---|---|
| Open-Meteo (ERA5 e ERA5-Land) | `python -m ferramentas.testar_acesso_open_meteo` | respondeu; 12 pedidos, ~11 s; último dia 18/11 (6 dias de atraso) |
| NASA POWER (MERRA-2) | `python -m ferramentas.testar_acesso_nasa_power` | respondeu; 6 pedidos, ~4 s; último dia 21/11 (3 dias de atraso) |
| NASA/USDA GLAM (NDVI) | `python -m ferramentas.testar_acesso_glam` | respondeu; ~0,6 s; última composição 09-16/11 (de novo em 01/12: 0,8 s, 17-24/11, NRT) |
| cottonchina, manchete do 公检 (demanda 2) | `python -m ferramentas.testar_acesso_cottonchina` | 07/12/2026: respondeu de manhã em Pequim (520,61 万吨, corte 06/12, ~4 s); à tarde, código 2 (sem manchete na home) |
| CFQMC, estatística do 公检 (demanda 2) | `python -m ferramentas.testar_acesso_cfqmc_ccqsc` | 07/12/2026: código 1 (o host não aceitou conexão em 15 s) |

Todos só leem e saem com 0 (respondeu), 1 (não respondeu) ou 2 (respondeu, mas o formato não bateu).
Pontos de teste: sede de 6 prefeituras, coordenadas do geocoding do Open-Meteo/GeoNames, em
`xinjiang/pontos_algodao_xinjiang.py`. Servem só para testar o acesso; os pontos finais dependem dos pesos (abaixo).

## Pontos = média das células de planície (decisão do Rocco, 01/12/2026)
- Regra: em cada cidade, as células ERA5-Land (grade de 0,1°) com centro a até **15 km** e altitude média da célula
  a até **±100 m** da altitude da cidade (GeoNames). A série do ponto é a média diária dessas células. O dia só tem
  valor se todas as células tiverem (média de parte delas seria outro ponto).
- Por quê: a célula da coordenada de Wusu tem altitude média de 611 m contra 474 m da cidade (pega o sopé do
  Tianshan) e saía ~3 °C mais fria em jul-ago que Karamay e Jinghe. Ver "ERA5-Land x estações NOAA GSOD".
- Células fixas em `xinjiang/pontos_algodao_xinjiang.py` (`CELULAS_ERA5_LAND_ATE_15_KM`, com a altitude média de
  cada uma, consultada com `elevation=nan`); `celulas_planicie(cidade)` aplica a regra. Entram: Aksu 8 de 8,
  Kashgar 6 de 7, Korla 5 de 8, Shihezi 6 de 8, Wusu 3 de 8 (só as do norte, 443-448 m), Bole 4 de 9.
- Cada célula é pedida no centro, com a correção de relevo padrão do Open-Meteo (`elevation` = terreno de 90 m no
  centro da célula). O script confere que cada resposta veio da célula pedida (±0,05°).
- ±150 m foi testado e descartado: deixava entrar o sopé em Wusu (7 de 8 células) e quase não mudava nada.
- Latitude e longitude no arquivo continuam as da cidade: é o ponto que o mapa mostra.

## Atualização da temperatura (Step 1)
- Da raiz: `python -m xinjiang.atualizar_open_meteo_xinjiang` só mostra; com `--gravar`, grava
  `data/processed/xinjiang/temperatura_xinjiang_diaria.csv`. Seis pedidos (um por cidade, com 3 a 8 células cada, de
  01/01/2018 até hoje), sem chave. Leva ~6 min: espera 61 s entre cidades, porque a API gratuita conta cada célula
  e série longa conta como vários pedidos (duas cidades no mesmo minuto davam HTTP 429). Se ainda vier 429, espera
  65 s e tenta de novo, até 3 vezes; depois sai com erro.
- Rebaixa a série inteira a cada execução: o ERA5T dos meses recentes é revisado.
- Qualquer ponto que falhe, mude de formato ou venha em unidade diferente de °C: sai com erro e não grava. Nunca
  grava arquivo com ponto a menos, com menos dias com valor ou que termine antes do atual.
- Os dias finais ainda sem valor (atraso de ~6 dias) ficam fora do arquivo. Um dia vazio no meio da série fica,
  vazio.

## Contorno de Xinjiang (mapa do topo)
- Da raiz: `python -m xinjiang.atualizar_natural_earth_xinjiang` só mostra; com `--gravar`, grava
  `data/processed/xinjiang/contorno_xinjiang_natural_earth.geojson`. Um pedido de ~2,3 MB, sem chave.
- Fonte: Natural Earth, Admin 1 – States, Provinces, 1:50m, domínio público, **versão fixa v5.1.2** (release de
  13/05/2022 no GitHub nvkelso/natural-earth-vector). A feature é a de `iso_3166_2 = CN-XJ`: Polygon com 620
  vértices. O arquivo de 1:10m também tem Xinjiang (1.835 vértices), mas pesa ~40 MB para um mapa pequeno.
- O GeoJSON gravado tem uma Feature, com fonte, versão, data de publicação e data de coleta nas propriedades.
- Trava: não grava se algum dos 6 pontos cair fora do contorno, se o contorno novo tiver menos vértices que o atual
  ou se o arquivo atual estiver fora do contrato.
- O Natural Earth desenha as fronteiras de fato; o rodapé diz "Borders are approximate".

## Limites das prefeituras (mapa do topo)
- Da raiz: `python -m xinjiang.atualizar_ocha_prefeituras_xinjiang` só mostra; com `--gravar`, grava
  `data/processed/xinjiang/prefeituras_xinjiang_ocha.geojson`. Lê o pacote `cod-ab-chn` pela API do HDX
  (`package_show`), baixa o zip do shapefile (~3,6 MB) e lê o nível 2 com `pyshp` (só o script usa; a tela lê o
  GeoJSON). Sem chave.
- Fonte: **OCHA, China – Subnational Administrative Boundaries (COD-AB)**, nível 2 = prefeitura, licença
  **CC BY-IGO**, publicado em 10/09/2020 (`dataset_date`), revisto pela OCHA em out/2024. Xinjiang = `ADM1_PCODE
  CN065`: 15 unidades (14 de nível de prefeitura e Shihezi), 6.691 vértices.
- A própria OCHA avisa: "These boundaries were not derived from an official government source"; o rodapé diz
  "unofficial source, per OCHA".
- Trava: não grava se faltar prefeitura em relação ao arquivo atual, se algum dos 6 pontos não cair numa
  prefeitura ou se dois pontos caírem na mesma (cada ponto é a sede de uma prefeitura diferente).
- Bug achado no teste (25/11/2026): Shihezi é um buraco no polígono de Changji. A conta de ponto dentro do polígono
  olhava só o anel de fora e punha Shihezi em Changji. Agora os buracos contam (`ponto_dentro_do_contorno`).
- No mapa, as prefeituras ficam preenchidas em cinza claro e com linha fina, e o mouse mostra o nome em inglês e em
  chinês. O contorno do Natural Earth vai por cima, só a borda. **Sem pintar pela área de algodão** (ver
  [DESCARTADOS.md](DESCARTADOS.md)).
- **Vazio no sudoeste (conferido em 01/12/2026): Aksai Chin**, ~25.000 km² entre 78-81°E e 34-36°N, dentro do
  contorno do Natural Earth e fora de toda prefeitura do OCHA. É área administrada pela China (Hotan) e reivindicada
  pela Índia. O Natural Earth desenha a fronteira de fato e a põe em Xinjiang; o OCHA, como os mapas da ONU, deixa a
  área disputada fora das prefeituras. Fora isso, só tiras finas na borda (escalas diferentes das duas fontes).
  - Fonte escolhida: Natural Earth 1:50m, "Admin 0 – Breakaway, disputed areas", v5.1.2, domínio público (mesma
    fonte e versão do contorno), feição `BRK_NAME = "Aksai Chin"` ("Admin. by China; Claimed by India"). Cobre
    1.000 das 1.377 células de 0,05° sem prefeitura; o resto são as tiras finas.

## Aksai Chin, área disputada (mapa do topo, 01/12/2026)
- Pedido do Rocco: completar o vazio só para o visual, desenhado como área disputada, **sem juntar com Hotan**.
- Da raiz, depois do contorno e das prefeituras (o recorte usa os dois arquivos):
  `python -m xinjiang.atualizar_aksai_chin_natural_earth` só mostra; com `--gravar`, grava
  `data/processed/xinjiang/aksai_chin_natural_earth.geojson`. Um pedido de ~150 KB, sem chave.
- Recorte com `shapely` (só o script usa, como o `pyshp`; a tela lê o GeoJSON): polígono do Natural Earth ∩
  contorno de Xinjiang − prefeituras do OCHA. Sem ele, ~14% do polígono passava da borda (o Natural Earth põe o
  sul no Tibete) e ~5% cobria Hotan. Resultado: um Polygon de 2,49 graus² (~81% do original), rótulo no
  `representative_point` (79,08°E; 35,19°N), gravado nas propriedades porque a tela não tem shapely.
- Trava: não grava se faltar o contorno ou as prefeituras, se o recorte sair vazio, se algum dos 6 pontos cair
  dentro dele ou se a área ficar menor que a do arquivo atual.
- No mapa: o cinza do tema (`grayColor`) com opacidade 0,55, mais escuro que as prefeituras (0,18), e borda
  tracejada, a convenção de fronteira disputada. Rótulo "Aksai Chin (disputed)" em duas linhas, porque numa só
  passava das bordas. Mouse: "Admin. by China; Claimed by India". O rodapé do mapa cita a fonte, a versão, as
  datas e o recorte. Sem o arquivo, o mapa sai com o vazio e o rodapé diz "data not available".

## Arquivo `data/processed/xinjiang/temperatura_xinjiang_diaria.csv`
- `;`, utf-8 com BOM. Uma linha por ponto e dia desde 01/01/2018. Colunas: `data, regiao, prefeitura, cidade,
  latitude, longitude, tmin_c, tmax_c, fonte, modelo, url_fonte, data_coleta`.
- **Sem data de publicação:** o Open-Meteo não informa quando cada dia do ERA5-Land saiu. A tela mostra o último dia
  disponível e a data de coleta (exceção à regra geral, aprovada no plano de 25/11/2026).
- Primeira gravação em 25/11/2026: 6 pontos × 3.245 dias (01/01/2018 a 19/11/2026), sem dia vazio. Conferido à mão
  com o mesmo CSV: Aksu, safra de 2025, GDD 2.291,7, 5 dias de geada de primavera e 5 de calor, iguais à função.
- Regravado em 01/12/2026 com as células de planície: 6 pontos × 3.251 dias (até 25/11/2026), sem dia vazio, sem
  nenhum HTTP 429. Médias com 2 casas decimais.
- Contas em `analise_temperatura_xinjiang.py`. Dia vazio deixa o acumulado vazio dali em diante. Na região, se um
  ponto estiver vazio, a região fica vazia. A média de referência exige todos os anos pedidos.

## Tela
- **Mapa no topo (25/11/2026)**, pedido do Rocco: contorno de Xinjiang, os 6 pontos coloridos por região, com o
  nome da cidade, e os rótulos "South (Tarim)" e "North (Junggar)". Limites das prefeituras (OCHA) acrescentados
  no mesmo dia, sem pintar. Os pontos
  vêm do arquivo de temperatura, que são os que entram nas médias. O mouse sobre o ponto mostra cidade, prefeitura,
  região e coordenadas.
  - Cores das regiões: as duas últimas da paleta (as dos anos mais antigos do seletor, raramente na tela junto com
    o mapa). As 8 cores do tema já são dos anos e o tema não tem outra paleta categórica.
  - Nome da região no centro dos seus pontos: o Sul abaixo, o Norte acima. Nome da cidade acima do ponto; quando há
    outro ponto perto a oeste, abaixo. Wusu e Shihezi se sobrepunham ("WusShihezi") no primeiro screenshot.
  - A borda em cinza sumia no fundo escuro; agora usa a cor do texto, meio transparente.
- **Gráfico 1 (25/11/2026): Tmin e Tmax diárias da safra (1/abr a 31/out)**, "South (Tarim)" e "North (Junggar)"
  lado a lado, mesma escala. Valor da região = média simples dos pontos. Os anos não mostrados aparecem finos, em
  cinza, atrás, levados para as mesmas datas do calendário. Seletor "Mode" (pedido do Rocco, 25/11/2026):
  - **Mesma regra nos dois modos** (pedido do Rocco, 25/11/2026): cor = ano, máxima em linha cheia, mínima
    tracejada. Duas legendas: "Year (color)" e "Line". O mouse mostra a data e os valores de cada ano mostrado.
  - A cor de cada ano é fixa, pela ordem da paleta, do mais novo ao mais antigo, e é a mesma nos dois modos.
    Tirar um ano da seleção não repinta os outros. Por isso os dois seletores oferecem só os 8 anos mais
    recentes (8 cores na paleta); hoje 2018 aparece só no fundo cinza.
  - **Single year (padrão):** um ano (padrão: o mais novo), as duas linhas na cor dele, com rótulo direto
    "Maximum"/"Minimum" no fim de cada linha.
  - **Compare years:** até 4 anos (abre com os 2 mais novos), com "Show: Both / Maximum / Minimum" (padrão Both).
    Sem rótulo direto, porque seriam até 8 linhas.
- **Seletor único no topo** (decisão do Rocco, 25/11/2026): "Mode" e "Year(s)" valem para todos os gráficos
  da página, com as mesmas cores. O "Show: Both / Maximum / Minimum" fica só no gráfico 1, no Compare years.
- **Gráfico 2 (25/11/2026): GDD acumulado desde 1/abr**, Sul e Norte lado a lado, mesma escala (0 até o maior
  valor do arquivo).
  - Cada ano mostrado na sua cor fixa, a mesma do gráfico 1. Os outros anos ficam em cinza ao fundo.
  - A **média de referência** é uma só: os 5 anos antes do ano mais novo mostrado (decisão do Rocco,
    25/11/2026; ex.: 2026 → 2021-2025). Vai tracejada, na cor do texto, com rótulo direto "Avg 2021–2025".
  - Ano mais novo ≤ 2022: os 5 anos anteriores não estão todos no arquivo (começa em 2018). A média não é
    desenhada e o texto diz "data not available"; nunca média parcial.
  - O mouse mostra o GDD de cada ano, a média e a diferença de cada ano contra a média (com sinal).
  - O rodapé cita a base de 10 °C (Lin et al. 2023).
- **Gráfico 3 (25/11/2026): dias de geada (primavera e outono) e de calor por safra**, Sul e Norte lado a lado,
  mesma escala, mesmo seletor e mesmas cores por ano.
  - Barras agrupadas: um grupo por contagem (Spring frost, Autumn frost, Heat), uma barra por ano mostrado, com o
    valor em cima (1 casa). As três contagens estão em dias, então cabem no mesmo eixo. Sem os anos em cinza ao
    fundo: em barras seria ruído, e a média já dá o contexto.
  - Valor = total da janela da contagem (ver "Índice"), média simples dos pontos: "average days per point".
  - Média de referência: a mesma do gráfico 2 (5 anos antes do ano mais novo mostrado), como um traço horizontal
    na cor do texto sobre o grupo. Só com todos os 5 anos de janela fechada; senão "data not available".
  - Legenda "Reference" com o traço e "Avg 2021–2025", ao lado da "Year (color)" (pedido do Rocco,
    27/11/2026), para não depender do rodapé. Vista no screenshot.
  - O rodapé diz que, contra estações NOAA GSOD próximas, a mínima do ERA5-Land sai mais quente em umas e mais
    fria em outras, e a geada pode errar para os dois lados (01/12/2026, ver "ERA5-Land x estações").
  - Janela ainda aberta (safra em andamento): barra apagada, conta até o último dia em que todos os pontos têm
    dado, e a dica diz "to date (through …)". Janela que não começou ou com dia vazio de algum ponto: sem barra,
    "n/a" na base, e o texto embaixo diz qual dos dois. Nunca vira 0.
  - O mouse mostra os dias de cada ponto (ex.: "Bole 13, Shihezi 25, Wusu 6"), a média e a diferença contra ela
    (só em janela fechada: contagem parcial contra a safra inteira enganaria).
  - O rodapé cita a QX/T 88-2008 para a geada (乳熟期 lido como abertura dos capulhos: interpretação nossa) e diz
    que o calor é a definição geral de dia quente da CMA, não específica do algodão.
  - Screenshot: o traço da média, desenhado por último, cortava os números; agora fica entre as barras e os
    rótulos. Com a opacidade padrão do `mark_tick` o traço saía cinza; agora é opaco.
- **Legendas embaixo, na horizontal, nos três gráficos** (pedido do Rocco, 01/12/2026), com o título de cada
  legenda à esquerda dela. Em cima, a legenda dividia o espaço com o título do eixo y ("Days (avg per point)"
  embolado). O título do eixo fica sozinho em cima. Visto no screenshot, também em Compare years com 4 anos.
- Rodapé: fonte (ERA5-Land / C3S-ECMWF via Open-Meteo), o link "Weather data by Open-Meteo.com" exigido pela licença,
  os pontos de cada região, o último dia disponível, a data de coleta e o aviso legal.
- Problemas achados no screenshot (Edge headless) e corrigidos, com teste:
  - Com `padding` explícito, o gráfico em camadas parava em ~300 px dentro de `st.columns`. Agora não há
    `padding`, e a página passa `width="stretch"`.
  - O tema do Streamlit não pinta `mark_text`, e o rótulo direto saía preto. A cor de texto do tema foi
    declarada em `.streamlit/config.toml` (`textColor`, mesmo valor padrão) e é passada ao gráfico.
  - Na legenda "Line", o símbolo padrão (curto e cinza) não deixava ver cheio x tracejado. Agora é comprido e
    na cor do texto, e lista só as variáveis mostradas.
  - O texto dos anos em cinza dizia "2018–2024" com 2021 e 2023 selecionados. Agora lista os anos quando há
    buraco.
  - Título do eixo y alinhado à direita: o comprido do GDD empurrava a área do gráfico. Agora fica à esquerda,
    acima dos números, nos dois gráficos.
- **Gráfico 4 (01/12/2026): NDVI das áreas de algodão de Xinjiang, composições de 8 dias, abr-out.** Um gráfico só,
  na largura da página: a máscara não separa Sul e Norte (separar foi descartado: [DESCARTADOS.md](DESCARTADOS.md)).
  - Mesmo seletor do topo e mesmas cores por ano; linha com um ponto por composição, no início dela; outros anos
    finos em cinza; média dos 5 anos antes do ano mais novo mostrado, tracejada, com rótulo direto (a mesma camada
    do GDD, em `camadas_safra_xinjiang.py`). Eixo x fixo em 1/abr-31/out, alinhado com os gráficos 1 e 2.
  - **Eixo y sem o zero** (pedido do Rocco, 01/12/2026): do menor ao maior NDVI da safra no arquivo inteiro, com
    0,02 de margem, o mesmo nos dois modos. A diferença entre anos é de centésimos e sumia com o eixo a partir de 0.
  - Dica do mouse: NDVI de cada ano, média, diferença com sinal e o período real de cada ano, com "(NRT,
    provisional)" na composição provisória. Vista pelo texto do elemento da dica (Compare years, 4/7): 2026 0,761
    (igual à tabela da GLAM), média 0,725, 2024 com período 3-10/07 (bissexto).
  - Rodapé: fonte (NASA/GSFC/GIMMS, USDA/FAS/IPAD, GLAM), satélite e banco lidos do arquivo, "as is", o que é o
    valor, a limitação da máscara de 2025 aplicada a 2018-2026, a diferença para a média 2018-2025 do site da
    GLAM, a última composição (e se é NRT), a coleta e o aviso legal.
  - Seção em `secao_ndvi_xinjiang.py` (lê o arquivo com `st.cache_data`, chave = data de modificação); gráfico em
    `graficos_ndvi_xinjiang.py`. Sem o arquivo: "data not available". Ano mostrado sem NDVI: dito no texto.
  - Screenshot (Edge headless pelo protocolo de depuração, esperando os gráficos desenharem): os dois modos vistos
    desenhando dados em 01/12/2026. O `--screenshot` direto do Edge saía em branco (fotografava antes do
    Streamlit carregar).
- Peças comuns aos gráficos (eixo da safra, fundo cinza, régua do mouse, cor por ano, média tracejada) em
  `camadas_safra_xinjiang.py`. Seção do mapa em `secao_mapa_xinjiang.py`; regiões, fonte e rodapé da temperatura, usados pelo
  mapa e pelos gráficos, em `textos_tela_xinjiang.py` (separados em 25/11/2026 para `pagina.py` ficar < 300 linhas).
- Estados com clique (Compare years, Show) conferidos num app descartável que abre a página no estado pedido.
- A régua e a dica do mouse não foram vistas no screenshot, que não passa o mouse.

## Temperatura: comparação de fontes
| | Open-Meteo ERA5-Land | Open-Meteo ERA5 | NASA POWER | Copernicus CDS (ERA5-Land direto) |
|---|---|---|---|---|
| Grade | 0,1° (~11 km) [1] | 0,25° (~25 km) [1] | 0,5° x 0,625° (MERRA-2) | 0,1° |
| Atraso (medido) | 6 dias | 6 dias | 3 dias | não testado |
| Chave | não | não | não | sim (conta gratuita) |
| Dia | fuso que pedirmos (`Asia/Urumqi`) [1] | idem | hora solar local (LST, no cabeçalho) | horário UTC, agregar nós mesmos |
| Uso | **API gratuita só não comercial** [2] | idem | termos não lidos | licença não lida |
| Testado | sim | sim | sim | não |

- Diferença real entre fontes no mesmo ponto: Aksu, 01/07/2025, Tmax 31,9 °C (ERA5-Land) x 30,3 °C (ERA5) x
  34,4 °C (POWER). A célula grossa mistura oásis irrigado e deserto, e o limite de 35 °C fica sensível à fonte.
- **Altitude dos pontos (conferida em 25/11/2026, pedido do Rocco)**, porque Shihezi teve 25 dias de calor em 2025
  e Wusu, vizinha, 6:

  | Ponto | Altitude real (GeoNames) | `elevation` devolvida | Média da célula (`elevation=nan`) | Dias ≥ 35 °C jul-ago 2025 (atual / `nan`) |
  |---|---|---|---|---|
  | Aksu | 1119 m | 1122 m | 1107 m | 5 / 6 |
  | Kashgar | 1284 m | 1293 m | 1320 m | 28 / 26 |
  | Korla | 945 m | 943 m | 1064 m | 21 / 18 |
  | Shihezi | 467 m | 469 m | 488 m | 25 / 25 |
  | Wusu | 474 m | 475 m | 611 m | 6 / 3 |
  | Bole | 509 m | 516 m | 487 m | 13 / 13 |

  - A `elevation` que o Open-Meteo devolve é a do ponto pedido (modelo de terreno de 90 m), não a da célula, e a
    temperatura já vem corrigida para ela. Bate com o GeoNames em menos de 10 m nos 6 pontos.
  - Com `elevation=nan` a API devolve a altura média da célula, sem a correção. As células de Wusu (+137 m) e
    Korla (+119 m) parecem encostar no sopé do Tianshan; a correção muda ~1 °C (coerente com 6,5 °C/km).
  - `cell_selection=nearest` dá a mesma célula nos 6 pontos.
  - Conclusão: nenhum ponto cai em área alta. A diferença Shihezi x Wusu não é altitude: mesma altitude, média
    das máximas jul-ago 2025 de 34,1 x 30,5 °C. A causa não foi verificada (talvez uso do solo na célula).
    Conferido contra a NOAA GSOD em 27/11/2026 (abaixo).
- **ERA5-Land x estações NOAA GSOD (27/11/2026, pedido do Rocco; só investigação, nada mudou nos pontos nem nas
  contas).** Tmax/Tmin diárias, 1/jul-31/ago de 2023 e 2024 e 1/jul-24/ago de 2025. A GSOD (ncei.noaa.gov,
  `global-summary-of-the-day/access/<ano>/<id>.csv`, sem chave) **para em 24/08/2025 em todas as estações 51xxxx**,
  e a lista `isd-history.csv` também não passa dessa data. Dia da GSOD = 00-24 UTC (readme da NCEI); comparado
  também com o ERA5-Land em dia UTC. Na Tmax, trocar o dia local pelo UTC não muda nada; na Tmin, muda 0,4-0,8 °C.

  | Ponto | Estação GSOD (dist.) | Tmax ERA5-Land − estação, no ponto / na coordenada da estação | Dias ≥ 35 °C 2023/2024/2025: ponto do app · ERA5-Land na estação · estação |
  |---|---|---|---|
  | Kashgar | Kashi 51709 (9 km) | +1,0 / +0,5 °C | 23/12/25 · 16/9/21 · 15/8/17 |
  | Korla | Korla 51656 (28 km) | −1,1 / 0,0 °C | 21/16/21 · 30/26/24 · 31/24/22 |
  | Bole | Jinghe 51334 (69 km) | −1,9 / −2,0 °C | 22/18/13 · 20/18/11 · 30/24/18 |
  | Aksu | Alar 51730 (100 km) | −2,5 / +0,8 °C | 9/5/5 · 33/27/29 · 30/25/20 |
  | Shihezi | Urumqi-Diwopu 514635 (123 km) | +1,9 / −0,2 °C | 32/29/24 · 24/18/12 · 26/21/13 |
  | Shihezi | Karamay 51243 (173 km) | +0,2 / −0,8 °C | 32/29/24 · 24/24/17 · 29/30/21 |
  | Wusu | Karamay 51243 (133 km) | −3,1 / −0,8 °C | 13/15/6 · 24/24/17 · 29/30/21 |
  | Wusu | Jinghe 51334 (148 km) | −3,2 / −2,0 °C | 13/15/6 · 20/18/11 · 30/24/18 |

  - Na coordenada da própria estação, o ERA5-Land acerta a Tmax de perto (−2,0 a +0,8 °C em média; Kashi e Korla
    com os dias de calor a ±4). A diferença entre o ponto do app e a estação vem mais do **lugar** do que da
    reanálise (ex.: Alar fica mais dentro do deserto que Aksu).
  - Na Tmin de jul-ago o ERA5-Land fica mais quente que a estação em 4 das 6 estações (+0,9 a +3,4 °C).
  - **Janelas da geada (conferência de 01/12/2026, ERA5-Land na coordenada da estação):** o viés da mínima muda de
    sinal conforme a estação. Abr-mai: Alar +1,2 a +1,4 °C e Korla +0,6 a +1,1 °C, mas Diwopu −4,0 a −4,8 °C,
    Kashi −0,9 a −1,5 °C, Jinghe ~−0,9 °C e Karamay −0,5 a −1,3 °C (em Diwopu o ERA5-Land conta 17/11/5 dias de
    geada de primavera contra 5/1/0 da estação). Set-out (2023-2024): Korla +3,2 a +4,2 °C (0 contra 5 dias em
    2024), Alar +2,5 a +4,5 °C e Jinghe +3,4 a +3,5 °C, mas Diwopu −3,0 a −3,2 °C e Karamay −1,4 a −1,7 °C. A
    geada pode sair subcontada em uns pontos e sobrecontada em outros. O rodapé do gráfico 3 diz isso (o pedido
    era "1-3 °C mais quente, geada subcontada", que só vale para parte das estações).
  - **Shihezi e Wusu não têm estação GSOD com dado recente a menos de 100 km.** Shihezi (51356), Kuytun (51346) e
    Wen-su/Aksu (51628, o ID que "voltou vazio") param em 1997 na GSOD. As vizinhas ficam a 123-173 km, longe demais
    para conferir um ponto.
  - Indício, não prova: **Wusu é o que destoa.** A Tmax do ponto fica 3,1-3,2 °C abaixo de Karamay e de Jinghe, que
    ficam mais baixas (428 e 330 m contra 475 m), e dá metade dos dias de calor delas. Shihezi fica perto de Karamay (+0,2 °C)
    e +1,9 °C acima de Diwopu, que está 180 m mais alta (~1,2 °C pelo gradiente de 6,5 °C/km).
  - Grade 3x3 do ERA5-Land em volta (0,1°): o ponto de Wusu fica num degrau norte-sul. Uma célula ao norte (373 m)
    tem Tmax média jul-ago 2,3 °C mais alta e 24/24/13 dias de calor; uma ao sul (752 m), 6/2/1. Shihezi tem o mesmo
    degrau, mas a sua fileira é mais quente (32/29/24; ao norte 36/33/29). A contagem de Wusu depende muito de onde
    o ponto cai.
  - Diwopu é aeroporto: a Tmax de todos os dias foi derivada das observações horárias (marca `*`), que podem
    perder o pico. Kashi tem a marca em 95 de 179 dias.
  - Para repetir: `python -m ferramentas.conferir_gsod_xinjiang` (da raiz; só lê e mostra, ~30 pedidos, sem chave).
    Compara as três contagens do índice, ano a ano, no ponto do app e na coordenada da estação (dia UTC).
  - **Depois das células de planície (rodado de novo em 01/12/2026).** Ponto do app contra a estação; 2025 vai só
    até 24/08 (fim da GSOD). A linha "ERA5-Land na estação" não muda, e o rodapé do gráfico 3 continua valendo.

    | Ponto | Estação (dist.) | Tmax − estação, jul-ago, antes → depois | Dias ≥ 35 °C 2023/24/25, antes → depois · estação |
    |---|---|---|---|
    | Kashgar | Kashi (9 km) | +1,1 → +1,1 °C | 23/12/25 → 24/12/24 · 15/8/17 |
    | Korla | Korla (28 km) | −1,1 → −0,6 °C | 21/16/21 → 26/19/21 · 31/24/22 |
    | Bole | Jinghe (69 km) | −1,9 → −1,8 °C | 22/18/13 → 22/17/13 · 30/24/18 |
    | Aksu | Alar (100 km) | −2,5 → −2,8 °C | 9/5/5 → 9/5/1 · 30/25/20 |
    | Shihezi | Diwopu (123 km) | +1,9 → +2,2 °C | 32/29/24 → 33/32/27 · 26/21/13 |
    | Shihezi | Karamay (173 km) | +0,2 → +0,5 °C | 32/29/24 → 33/32/27 · 29/30/21 |
    | Wusu | Karamay (133 km) | −3,2 → −1,0 °C | 13/15/6 → 22/23/11 · 29/30/21 |
    | Wusu | Jinghe (148 km) | −3,2 → −1,1 °C | 13/15/6 → 22/23/11 · 30/24/18 |

    - Wusu deixa de destoar: a Tmax fica ~1 °C abaixo das duas estações (antes, ~3 °C), coerente com elas estarem
      mais baixas. Korla chega mais perto da sua estação. Kashgar e Bole quase não mudam.
    - Aksu e Shihezi se afastam um pouco (−0,3 °C), dentro do que já se esperava: as estações ficam a 100-173 km,
      e a média das células suaviza os extremos (Aksu 2025: de 5 para 1 dia de calor).
    - Geada de primavera, Tmin − estação: Wusu −1,4 → −0,8/−0,9 °C; Aksu −1,8 → −1,5 °C; Shihezi −3,2 → −2,9 °C
      (Diwopu); os outros mudam menos de 0,3 °C. Geada de outono: mudanças de até 0,4 °C, mesmas contagens.
- O Open-Meteo recusa nome de modelo inválido (HTTP 400): `era5` e `era5_land` são nomes válidos.
- Daily min/max do Open-Meteo: "simple 24 hour aggregation from hourly values", com o corte do dia no fuso pedido [1].
- Atribuição exigida pelo Open-Meteo: link "Weather data by Open-Meteo.com" junto do dado, CC BY 4.0 [2].

**Decisão (Rocco, 25/11/2026): Open-Meteo, modelo ERA5-Land**, pela grade de 0,1°, que separa melhor os oásis
algodoeiros do deserto em volta. É a mesma reanálise que a literatura usa (Lin et al. 2023 usaram ERA5 [3]).
- **Uso de estudo:** protótipo com acesso só do Rocco e do sales. A API gratuita do Open-Meteo é "only for
  non-commercial purposes" [2].
- **Se o uso crescer além disso, reavaliar:** plano pago do Open-Meteo ou ERA5-Land direto do Copernicus CDS
  (precisa de chave em `os.environ`; ler a licença e testar o acesso antes).
- O NASA POWER foi descartado para temperatura recente (ver [DESCARTADOS.md](DESCARTADOS.md)).

## NDVI: GLAM (glam1.gsfc.nasa.gov)
- Endpoint `GET /api/gettbl/v4`. Parâmetros copiados do app da própria GLAM (`/app/9.2.0/js/glam.min.js`), não
  inventados: `version=v17.1&sat=VJ1&shape=ADM&layer=NDVI&mask=…&ids=…&years=…&start_month=1&num_months=12&mcv=0&
  stats=Mean&ts_type=seasonal&format=csv&attachment=0`. GET e POST devolvem o mesmo CSV.
- **Xinjiang = ID 3879** (ADM nível 1). A rota de identificação do app (`/api/idshp_2.0`) dá 404; o ID veio da tile
  vetorial `/wmvt/shape/VIIRS/ADM/L1/GDA-CropID-CentralAsia_2025_Cotton/4/11/5.pbf` (`LABEL: "Xinjiang, China"`).
  Confirmado em 25/11/2026 pelo contorno do próprio app: `/kml/ADM/L2/3879.kml` → "3879, China, Xinjiang" (na rota de
  KML, `L2` é o nome antigo do nível 1).
- **ID 927: não existe hoje na GLAM** (testado em 25/11/2026). `gettbl` com `ids=927` → HTTP 400 "Table not found",
  com a máscara de algodão e sem máscara; `/kml/ADM/L2/927.kml` → 404. Provavelmente é de um conjunto de contornos
  antigo da GLAM; não confirmado. Sem máscara, o 3879 responde (máscara padrão `MOD44W_2009_land`).
- **A máscara existe:** "GDA Central Asia 2025 Cotton" = `GDA-CropID-CentralAsia_2025_Cotton`. Metadados
  (`/api/doc/cropmask/v1/<máscara>`): GDA Corp para o USDA FAS, 250 m (classificada em 10 m com Sentinel-2 e
  Landsat 8/9), ano de colheita 2025, lançada em 01/11/2025, cobre Xinjiang inteiro. Licença: a GDA autoriza o USDA
  FAS a compartilhar "derivative … analytical products … with … the public". A série NDVI publicada pela GLAM é um
  derivado desses. Máscara com nome errado → HTTP 400 "Invalid mask".
- Outras máscaras de algodão na GLAM, nenhuma específica de Xinjiang: `IFPRI-SPAM_2010-v1.0_cotton` (global, 2010)
  e as GDA de Austrália, Brasil, América do Sul, Turquia e Zâmbia.
- Satélites oferecidos hoje: NOAA-20 VIIRS 8 dias 500 m (`VJ1`), Sentinel-3 OLCI (`OS3`, `VO3`). **Não há mais
  MODIS.** O CSV traz NDVI do ano, média de referência **2018-2025**, anomalia, mín. e máx., e contagem de pixels.
  Fonte para citar: "NASA/GSFC/GIMMS, USDA/FAS/IPAD" (cabeçalho do CSV). Aviso da GLAM: dados "as is".
- Cuidado: a máscara é de **2025** e a GLAM a aplica a todos os anos, inclusive à média 2018-2025. O rodapé do
  gráfico 4 diz isso (pedido do Rocco, 01/12/2026).
- **Teste de acesso de 01/12/2026 (Step 2), só com os parâmetros do app:**
  - Histórico do VJ1 começa em **2018**: `years=2017` → HTTP 200 com a tabela vazia.
  - Uma composição a cada 8 dias, numerada pelo dia do ano do início (001, 009, …, 361; a última passa para o ano
    seguinte). Em ano bissexto a mesma composição começa um dia antes (2020-193 = 11/07; nos outros, 12/07). A
    GLAM casa os anos pelo número.
  - Coluna `SOURCE`: `STD` (definitiva) ou `NRT` (provisória, near real time). Em 01/12/2026 só a última
    composição (17-24/11) era NRT.
  - **A média da GLAM (`MEAN VALUE`) é a média dos pixels, não a média simples dos anos.** No inverno, com poucos
    pixels válidos, só a média dos anos pesada pelos pixels bate com ela (ex.: composição 321: simples +0,0028,
    pesada −0,0001). Na safra (abr-out) os pixels ficam perto do máximo e as duas ficam a até 0,0006 da GLAM, o
    arredondamento de 3 casas. A tela usa a média simples (cada safra pesa igual, como no GDD; ver
    [DESCARTADOS.md](DESCARTADOS.md)); o teste confere a média 2018-2025 contra a da GLAM nas 26 composições da
    safra, com tolerância de 0,001.
  - No app, `years` e `ids` são listas; `ids=126462,126464` → HTTP 400 "Invalid val". O formato de lista não foi
    confirmado: o script faz **um pedido por ano**.
  - **Nível de prefeitura com a mesma máscara funciona**, um ID por pedido: Aksu (126462) máx. 7.856 pixels,
    Kashgar (126464) 3.235, Tacheng (126467) 6.975 — os mesmos números do `CROP_COUNT` das tiles (ver "Pesos por
    prefeitura").
- **Conferência com o gráfico do próprio site (01/12/2026):** `/api/getplt/v5` (o gráfico que o app gera; parâmetros
  do `glam.min.js`, `format=svg`) para Xinjiang, máscara de algodão, 2025. Lidas as coordenadas dos 46 pontos de
  2025 no SVG e convertidas pela escala do eixo (0,2 em y=619,8; 0,8 em y=44,9): **todos iguais ao CSV, diferença
  máxima 0,0001** (o limite de leitura). Ex.: 12-19/07/2025, site 0,7939, CSV 0,794.

## Arquivo do NDVI e atualização (Step 2)
- Da raiz: `python -m xinjiang.atualizar_glam_ndvi_xinjiang` só mostra; com `--gravar`, grava
  `data/processed/xinjiang/ndvi_xinjiang_glam_8dias.csv`. Nove pedidos (2018 até o ano corrente), ~1 s cada, sem chave.
  Ano corrente sem composição (começo de janeiro) é pulado; qualquer outro ano vazio é erro.
- Rebaixa a série inteira a cada execução: a composição NRT é revista.
- Pedido, leitura e conferência da resposta em `xinjiang/glam_ndvi_xinjiang.py` (o `testar_acesso_glam` usa as
  mesmas funções). Sai com erro e não grava se a GLAM recusar o pedido ou devolver outra máscara, outro ID, outra
  versão do banco ou outro produto, composição de outro ano, origem desconhecida ou NDVI fora de [-1, 1].
- Trava: não grava se, contra o arquivo atual, sumir um ano, um ano tiver menos composições com valor, a última
  composição for mais antiga ou mudar máscara, ID, versão do banco ou satélite (misturaria séries; trocar é decisão
  humana). NRT virando STD passa.
- `;`, utf-8 com BOM, uma linha por composição desde 2018-001. Colunas: `ano, composicao (dia do ano do início),
  data_inicio, data_fim, origem_glam (STD/NRT), ndvi, pixels_com_valor, pixels_da_mascara, area, id_glam, mascara,
  satelite, versao_banco, fonte, url_fonte, data_coleta`. Média, anomalia, mín. e máx. da GLAM não são guardados.
- **Sem data de publicação por composição** (a GLAM só dá "Created on" da tabela, a hora do pedido): mesma exceção do
  Open-Meteo, aprovada no plano de 01/12/2026. A tela mostra a última composição, se é NRT, e a data de coleta.
- Primeira gravação em 01/12/2026: 409 composições, 2018-001 a 2026-321 (17-24/11/2026, NRT).
- Contas em `analise_ndvi_xinjiang.py`: safra = composições que **começam** entre 1/abr e 31/out, pelo número
  (097 a 297, 26 por ano; a 089, 30/mar-6/abr, fica fora). Todos os anos vão para o calendário do ano mais novo
  mostrado pelo número. Média de referência casada pelo número; ano ausente do arquivo → "data not available";
  composição sem valor em algum dos anos → vazia.

## Índice (aprovado pelo Rocco em 25/11/2026)
| Item | Proposta | Fonte | Lida? |
|---|---|---|---|
| Janela da safra | 1/abr a 31/out | "China's cotton growing season is April through October. In Xinjiang … planting occurs in April" [4]; semeadura de meados de abr a meados de mai, colheita do fim de set ao fim de out [3] | [3] sim (texto completo, Europe PMC); [4] só o resumo da busca |
| Base do GDD | **10 °C** | "For cotton, the upper and lower temperature limits are 40 ℃ and 10 ℃" [3] | sim |
| GDD dos EUA | 15,6 °C (60 °F), só como alternativa | DD60: média de Tmax e Tmin menos 60 °F [5] | só o resumo da busca |
| Conta do GDD | `max(0, (Tmax+Tmin)/2 − 10)` por dia, somado desde 1/abr | método da média [5]; teto de 40 °C [3] fica para decidir | — |
| Geada na primavera | dias com **Tmin ≤ 2,0 °C**, de 1/abr a 31/mai | QX/T 88-2008, tabela 2, algodão, 苗期 (plântula): leve 2,0~1,0; moderada 1,0~0,0; severa 0,0~−1,0 °C [6] | sim (PDF da CMA) |
| Geada no outono | dias com **Tmin ≤ 0,0 °C**, de 1/set a 31/out | mesma tabela, 乳熟期 (maturação): leve 0,0~−1,0; moderada −1,0~−2,0; severa −2,0~−3,5 °C [6] | sim; ler 乳熟期 como abertura de capulho é interpretação nossa |
| Calor | dias com **Tmax ≥ 35 °C**, de 1/jul a 31/ago. **Definição geral de dia quente (CMA), não específica do algodão** | dia de calor (高温日) da CMA, Tmax ≥ 35 °C (QX/T 228-2014) [7]; o serviço meteorológico de Xinjiang emite alerta de calor no 花铃期 (floração/capulho) em julho [8] | [7] título conferido; [8] reportagem vista na busca |
| Comparação | cada ano contra a **média dos últimos 5 anos fechados (2021-2025)**, pedido do sales; 2018-2025 como opção | o período é parâmetro da conta. O padrão difere da média do NDVI na GLAM (2018-2025) | — |
| Regiões | Sul (Tarim) e Norte, separados | — | — |
| Pesos | **sem pesos no Step 1**: cada indicador é calculado em cada ponto e a região é a média simples dos seus 3 pontos; dias de geada/calor saem como "average days per point", com 1 casa | decisão do Rocco, 25/11/2026 | — |

Observações:
- A QX/T 88 mede a Tmin no abrigo meteorológico (百叶箱). A reanálise suaviza extremos, então o limite em grade pode
  contar menos dias que a estação.
- O limite de 35 °C entra como definição geral de dia quente da CMA (decisão do Rocco, 25/11/2026). Se aparecer
  uma fonte com limite específico para o algodão, troca-se o número e a mudança fica registrada aqui.
- Busca de 25/11/2026 por um limite específico do algodão. Nada trocado:
  - O texto da QX/T 228-2014 não está aberto; só o título e as citações foram conferidos.
  - Sun et al. 2024 (棉花学报 36(2), doi:10.11963/cs20240001) chamam ≥38,0 °C de "extreme high temperature".
    Isso não é o limite de dano.
  - Os graus de dano do índice de 花铃期 não aparecem nos resumos.
  - Os resumos confirmam a janela de julho-agosto: Zhao et al. 2024 (中国农业大学学报 29(3),
    doi:10.11841/j.issn.1007-4333.2024.03.01) falam em "July 1st pentad to September 3rd pentad", com pico de jul a
    início de ago; Huo et al. 2026 (中国农业气象 47(3), doi:10.3969/j.issn.1000-6362.2026.03.007) usam "July to
    August".
  - O texto completo desses artigos não foi lido.
- Pontos do Step 1: os 6 de `xinjiang/pontos_algodao_xinjiang.py` (Sul: Aksu, Kashgar, Korla; Norte: Shihezi,
  Wusu, Bole). Limitação: Changji (14% dos pixels da máscara) não tem ponto próprio; Shihezi fica ao lado.

### Pesos por prefeitura: em aberto
Pixels de algodão da máscara GDA 2025 por prefeitura (ADM nível 2, campo `CROP_COUNT` das tiles vetoriais da GLAM,
lido em 24/11/2026). A soma bate com Xinjiang (36.522):

| Prefeitura (ID GLAM) | Pixels | % | | Prefeitura (ID GLAM) | Pixels | % |
|---|---|---|---|---|---|---|
| Aksu (126462) | 7.856 | 21,5 | | Bayingolin (126461) | 2.905 | 8,0 |
| Tacheng (126467) | 6.975 | 19,1 | | Altay (126468) | 1.301 | 3,6 |
| Changji (126459) | 5.222 | 14,3 | | Karamay (126456) | 695 | 1,9 |
| Bortala (126460) | 3.882 | 10,6 | | "Name Unknown" (126516) | 499 | 1,4 |
| Ili (126466) | 3.269 | 9,0 | | Hami, Khotan, Kizilsu, Turfan, Shihezi, Urumqi | 683 | 1,9 |
| Kashgar (126464) | 3.235 | 8,9 | | | | |

Em 01/12/2026, o `gettbl` por prefeitura com a máscara de algodão deu `MAX SAMPLE COUNT` igual ao `CROP_COUNT` em
Aksu, Kashgar e Tacheng, e Xinjiang dá 36.522: o número é a contagem de pixels da máscara na grade de 500 m do
VIIRS, como a GLAM os conta. Isso diz o que o número é, não que represente bem a área plantada.
**Não usar ainda como peso.** O significado de `CROP_COUNT` não está documentado; por essa conta o Norte teria
~59% dos pixels (Tacheng, Changji, Bortala, Ili, Altay, Karamay, Shihezi, Urumqi). Proposta: pesar pela **produção oficial por prefeitura** do Anuário Estatístico de Xinjiang
(tjj.xinjiang.gov.cn; a lista de anuários carrega por JS e ainda não foi lida), com XPCC/兵团 junto da prefeitura
onde fica. Depois, comparar com a tabela acima. Os IDs de nível 2 também servem para NDVI por prefeitura.

## Refinamentos futuros
- **Pontos no centro das áreas de algodão, não na sede da prefeitura** (pedido do Rocco, 01/12/2026). Ex.: Alar e
  Awat para Aksu. O motivo: mesmo com as células de planície, Aksu segue bem abaixo da estação de Alar
  (Tmax jul-ago −2,8 °C; dias ≥ 35 °C em 2023/24/25: 9/5/1 no ponto contra 30/25/20 na estação; ver
  "Temperatura: comparação de fontes"). Alar fica mais dentro do deserto que a cidade de Aksu.
  Para fazer: escolher os pontos por uma fonte pública lida (mapa de área plantada ou anuário por condado), não
  a olho; aplicar a mesma regra de células (15 km, ±100 m); regravar o histórico e rodar de novo o
  `conferir_gsod_xinjiang`.
- NDVI separado em Sul e Norte e base do GDD por fase saíram daqui: não fazer, decisão do Rocco em 07/12/2026
  (ver [DESCARTADOS.md](DESCARTADOS.md)).

## Testado e descartado
Em [DESCARTADOS.md](DESCARTADOS.md): geoBoundaries, pintar as prefeituras pela contagem da GLAM, linhas das fases
no gráfico de GDD, base do GDD por fase, NASA POWER para temperatura recente, média do NDVI pesada pelos pixels
e NDVI separado em Sul e Norte. Da água (Step 3): MODIS da NSIDC, recortes MODIS do ORNL, imagens da NASA GIBS,
precipitação do ERA5-Land no Open-Meteo, equivalente em água da neve, Natural Earth 1:50m e um artigo retratado.

## Testado e não concluído
- Relatório ERS ERR-307 (USDA, 2022): o PDF baixou, mas não deu para extrair o texto aqui.
- Artigo "The impact of temperature on cotton yield and production in Xinjiang" (npj, 2024): exige login.

## Fontes
1. Open-Meteo, Historical Weather API — https://open-meteo.com/en/docs/historical-weather-api (lido em 24/11/2026)
2. Open-Meteo, Terms e Licence — https://open-meteo.com/en/terms , https://open-meteo.com/en/licence (24/11/2026)
3. Lin S. et al. 2023, "A new regional cotton growth model based on reference crop evapotranspiration…", Scientific
   Reports 13, doi:10.1038/s41598-023-34552-7 (texto completo via Europe PMC, PMC10163061)
4. USDA FAS/IPAD, China commodity highlight, mai/2020 — https://ipad.fas.usda.gov/highlights/2020/05/China/index.pdf
5. Oklahoma State Extension, "Utilizing heat units in Oklahoma cotton production" —
   https://extension.okstate.edu/fact-sheets/utilizing-heat-units-in-oklahoma-cotton-production.html ; Mississippi
   State, Bulletin 1061 — https://www.mafes.msstate.edu/publications/bulletins/b1061.pdf
6. CMA, QX/T 88-2008 作物霜冻害等级 (Grade of crop frost damage), tabela 2 —
   https://www.cma.gov.cn/zfxxgk/gknr/flfgbz/bz/202209/t20220921_5097823.html
7. CMA, QX/T 228-2014 区域性高温天气过程等级划分 — texto não lido
8. Previsão de risco de calor do algodão em Xinjiang, jul/2024 (mysteel) —
   https://m.mysteel.com/a/24070816/BECAAEFF6B949381_abc.html — não lida
