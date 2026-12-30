# Módulo Xinjiang — testado e descartado

Fontes e abordagens testadas e descartadas, com o motivo. Saiu do [README](README.md) em 27/11/2026 (pedido do Rocco).

- **geoBoundaries para as prefeituras** (25/11/2026). Na API (`gbOpen/CHN/ADM2`), o nível 2 da China é de
  **condado** (2.391 unidades, "County Level"), e as feições só têm o nome em pinyin, sem o código da prefeitura
  para agrupar. A licença declarada (PDDL) vem de um blog que redistribui o shapefile oficial chinês. Trocado pelo
  OCHA COD-AB. GADM ficou de fora por licença (pedido do Rocco).
- **Pintar as prefeituras pela contagem de pixels de algodão da GLAM** (pedido do Rocco, 25/11/2026; ele mandou não
  pintar se a contagem não fosse confiável). Não é confiável ainda:
  - O significado de `CROP_COUNT` não está documentado. Não se sabe se conta pixels na resolução da máscara ou no
    zoom da tile lida.
  - Por essa conta, o Norte teria ~59% dos pixels. Isso não foi conferido contra a área ou a produção oficial por
    prefeitura (Anuário de Xinjiang, ainda não lido).
  - A máscara é só de 2025, e 1,4% dos pixels caem numa unidade "Name Unknown".
  - O mapa saiu só com os limites. Reabrir quando a contagem for conferida contra o Anuário (ver "Pesos por
    prefeitura").
- **Linhas das fases do algodão no gráfico de GDD** (emergência, botão floral, floração, abertura dos capulhos).
  **Não fazer: decisão do Rocco em 07/12/2026** (saiu das pendências do BACKLOG). O histórico abaixo fica como
  registro da busca.
  Pedido do Rocco, 25/11/2026: só com fonte para Xinjiang, em temperatura acumulada **efetiva** base 10 °C (有效积温),
  sem temperatura acumulada ativa (活动积温) nem °F. Nenhuma fonte lida dá esses números; as linhas não foram
  desenhadas. O que se achou na busca de 25/11/2026:
  - Qian, Chen, Wang 2007, 应用气象学报 18(4): 539-547 (全国棉花发育期业务预报方法研究): soma efetiva por intervalo,
    contada desde o plantio, com estações de Xinjiang (ex.: Wusu), 1992-2004. **Base 12 °C**, e os números estão em
    tabelas-imagem não lidas.
  - Pan et al. 2011, 中国农学通报 27(5): 274-280, doi:10.11924/j.issn.1000-6850.2011-0196: plantio escalonado na
    bacia do Manas (Norte); conclui que cada fase pede soma efetiva fixa. Só o resumo foi lido; base e valores
    desconhecidos.
  - Estudo de emergência no Norte (中国农学通报, casb18090126): plantio → emergência ≥ 55 °C·d, **base 12 °C**.
  - Estudo de Kashgar (中国生态农业学报, cjea.141452): o site pediu captcha; não lido.
  - Matérias de divulgação (Sohu, Sina, NetEase): somas ativas ou bases 12/19/20 °C, sem região nem origem. Não
    citáveis. DD60 dos EUA (Cotton Foundation): em °F, excluído pelo Rocco.
  - Converter de 12 °C para 10 °C seria estimar; não se faz.
  - Reabrir se os PDFs de Pan et al. 2011 ou de Kashgar (o Rocco vai tentar salvar em `referencia_artigos/`) trouxerem
    soma efetiva base 10 °C por fase, dizendo se conta do plantio ou da emergência. (Sem efeito desde a decisão de
    07/12/2026.)
- **Temperatura base do GDD por fase da planta** (pedido do Rocco, 25/11/2026). **Não fazer: decisão do Rocco em
  07/12/2026**, pelo mesmo motivo: depende das linhas de fase, também descartadas. Saiu do README
  ("Refinamentos futuros"), onde estava assim. Hoje a base é 10 °C o ano todo. Parte da
  literatura chinesa usa base diferente por fase. Um estudo de aprendizado de máquina sobre Xinjiang (ScienceDirect,
  S0926669025001694; só o resumo da busca) usa 10 °C do plantio à emergência, 15 °C na plântula, 19 °C no botão,
  15 °C na floração/capulho e 16 °C na abertura. Qian et al. 2007 (ver acima) usam 12 °C em todas as fases. Para
  trocar, é preciso uma fonte lida com a base de cada fase e a data de cada fase, ano a ano. Sem isso, a fase do dia
  não é conhecida.
- **NASA POWER para temperatura recente.** No projeto antigo, o dado provisório dos dias recentes vinha com máximas
  3 a 5 °C acima (informação do Rocco). O cabeçalho `sources` da resposta mostra a troca de origem: dias recentes vêm
  do GEOS-IT (provisório, depois substituído) e os antigos do MERRA-2 (conferido em 25/11/2026). Mesmo no dado final
  a diferença existe: Aksu, 01/07/2025, Tmax 34,4 °C (POWER, MERRA-2) contra 31,9 °C (ERA5-Land). Fica só o teste de
  acesso, como referência; não entra no índice.
- **Uma célula ERA5-Land por ponto, na coordenada da cidade** (usado de 25/11 a 01/12/2026). A célula de Wusu tem
  altitude média de 611 m contra 474 m da cidade (sopé do Tianshan) e dava Tmax de jul-ago ~3 °C abaixo de Karamay
  e Jinghe, com metade dos dias de calor. Trocado pela média das células de planície (README, "Pontos = média das
  células de planície"); o arquivo foi regravado em 01/12/2026.
- **Média de referência do NDVI pesada pelos pixels de cada ano** (01/12/2026). É como a GLAM faz a média
  2018-2025 (conferido: no inverno só a média pesada bate com a dela). Ficou a média simples, em que cada safra pesa
  igual, como no GDD: na safra (abr-out) os pixels válidos ficam perto do máximo todo ano, e as duas contas diferem
  menos que o arredondamento de 3 casas da GLAM (até 0,0006). Reabrir se a tela passar a mostrar meses de inverno.
- **Tolerância de ±150 m na regra das células** (proposta de 01/12/2026). Em Wusu entravam 7 de 8 células, quase
  todas do sopé, e o ponto ficava quase igual à célula única (16/15/7 dias de calor em 2023-2025, contra 23/23/11
  com ±100 m). Em Bole entravam as células de 613-655 m, contra 509 m da cidade.
- **NDVI separado em Sul e Norte e mapa da anomalia do NDVI por prefeitura.** Não fazer: decisão do Rocco em
  07/12/2026 (saiu das pendências do BACKLOG). Não chegou a ser testado. O NDVI segue com uma linha para Xinjiang
  inteiro. Saiu do README ("Refinamentos futuros"; lá, "fica para depois, decisão do Rocco, 01/12/2026"), onde o
  caminho estudado estava assim: a máscara existe no nível de prefeitura, um ID por pedido (~15 pedidos por ano).
  A região sairia da média das prefeituras pesada pelos pixels com valor de cada composição. Antes de usar:
  conferir que a soma pesada de todas as prefeituras reproduz o valor de Xinjiang (3879); decidir onde ficam Hami
  e Turpan (Leste, nem Sul nem Norte) e a unidade "Name Unknown" (126516, 1,4% dos pixels). Por pixels da máscara
  o Norte teria ~59%, ainda não conferido contra o Anuário.
- **Cobertura de neve MODIS da NSIDC (MOD10A1/MYD10A1 v61)** (07/12/2026, demanda 1). "A free NASA Earthdata Login
  account is required to access these data" (nsidc.org/data/mod10a1/versions/61). Exige login: fora pela regra do
  projeto.
- **API de recortes MODIS do ORNL DAAC** (modis.ornl.gov/rst/api/v1, sem login, 07/12/2026). Os 46 produtos não
  incluem MOD10/MYD10: não tem neve.
- **NASA GIBS (WMTS) para neve** (07/12/2026). Responde sem login e tem camadas de neve MODIS/VIIRS, mas são
  imagens para visualização; a série sairia de decodificar a paleta das cores. Não testado além das capacidades.
- **Precipitação e neve caída do ERA5-Land no Open-Meteo** (07/12/2026). `precipitation_sum`, `snowfall_sum` e
  `rain_sum` com `models=era5_land` são aceitos, mas voltam só null (a documentação marca "-*1": o ERA5-Land usa a
  do ERA5). Para precipitação, só o ERA5 (0,25°).
- **Equivalente em água da neve no chão** (`snow_depth_water_equivalent`, 07/12/2026). Aceito, mas só null; a
  documentação diz "only CERRA" (só Europa).
- **Profundidade de neve do ERA5 no Open-Meteo** (07/12/2026): só null. Fica o ERA5-Land.
- **Natural Earth 1:50m para os rios** (07/12/2026): só 4 rios em Xinjiang (Ertix, Konqi, Tarim, Yarkant).
- **Natural Earth 1:10m para os rios** (07/12/2026; trocado pelo OpenStreetMap por decisão do Rocco em
  08/12/2026): domínio público e mesma fonte do contorno, mas sem Kaidu, Manas, Kaxgar, Kuytun, Bortala nem Jing, e
  o "Aksu" só vai da cidade ao Tarim. O teste `python -m ferramentas.testar_acesso_natural_earth_rios` mostra o que
  falta. O script, o arquivo e o teste do recorte saíram do projeto.
- **Wang et al. 2023, Front. Earth Sci. 17:361-377, doi:10.1007/s11707-022-0995-0** (07/12/2026): dava a parte de
  geleira, neve e chuva de Hotan, Yarkant e Kaidu-Kongque, mas o artigo foi retratado (página do periódico). Não
  citar.
- **Sary-Tash como ponto do Kaxgar** (07/12/2026): fica no divisor do vale do Alay, não no rio que desce para
  Kashgar. Trocado por Irkeshtam, no Kyzyl-Suu.

- **CFQMC, sistema de estatística do 公检 (`ccqsc.cfqmc.cn`)** (07/12/2026, demanda 2). Origem oficial dos números
  de fardos inspecionados (Xinjiang, empresas, fardos, toneladas). O host não aceitou conexão da rede do Rocco
  (15 s, código 1 em `testar_acesso_cfqmc_ccqsc`, por http, o link da home oficial). Num servidor nos EUA (o
  WebFetch do pesquisador), o https foi recusado; o http não foi testado de lá. Reabrir se responder do GitHub
  Actions (o teste está no robô `testar-acesso-fontes`, ainda não rodado) ou com autorização (ver PRODUCAO.md).
- Como os descartes abaixo foram testados (07/12/2026): pedidos únicos pelo subagente pesquisador, com o requests
  (User-Agent honesto) na rede do Rocco e com o WebFetch (servidor nos EUA, só https); não há script no repositório,
  exceto onde indicado.
- **Seção inglesa do cottonchina (`/english/`)** (07/12/2026): os títulos "Aggregate of Cotton Classed by Region"
  aparecem, mas abrir a notícia leva a `english/check.php` ("Login to Cottonchina"). Exige login.
- **Páginas .php do cottonchina (texto completo do 公检, com Xinjiang e fardos)** (07/12/2026): o robots.txt
  proíbe `/*.php` a robôs. Não lidas.
- **China Cotton Association (china-cotton.org) para o 公检** (07/12/2026): app JavaScript, a página chega vazia;
  os dados vêm de uma API com cabeçalhos de assinatura gerados pelo JavaScript (antirrobô). Não reproduzir.
- **中国棉花网 (cncotton.com)** (07/12/2026): não respondeu (conexão expirou daqui, nas portas 80 e 443, e recusada
  nos EUA).
- **全国棉花交易市场 (cnce.cn) para o 公检** (07/12/2026): o https expirou daqui. Por http o site responde (a pesquisa
  da demanda 3 leu a lista de anúncios e os resultados da reserva, `testar_acesso_cnce_reserva`), mas lá não
  procuramos o 公检: fica para reabrir.
- **纺织网 (texnet.com.cn)** (07/12/2026): página de verificação antirrobô em JavaScript.
- **NDRC, 主要商品情况** (07/12/2026): robots.txt com HTTP 403 (WAF); a lista para em 24/05/2024 e o 公检 aparece
  só de vez em quando.
- **Histórico do 公检 pelas cópias da home do cottonchina no Internet Archive** (07/12/2026): ~50 cópias desde
  2024, mas só 1 de 11 lidas tinha a manchete (13/01/2026; ficou como recorte de teste); depois o Archive passou a
  recusar a conexão (excesso de pedidos). Esparso demais para série. **Reaberto em 15/12/2026:** com 10 s entre pedidos, as 101 cópias fora de
  agosto vieram sem recusa e deram 25 pontos de 2021 a 2025; o Rocco aprovou usá-los como pontos soltos
  (PRODUCAO.md, "Tela").

