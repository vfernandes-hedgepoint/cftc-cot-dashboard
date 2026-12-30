# Notícias (demanda 4)

Aba "Cotton news": títulos, datas e links dos sites monitorados, filtrados por palavras-chave em inglês e em
chinês. Só título, data, site e link; nunca o texto da notícia (direitos autorais, BACKLOG).

## Como funciona
1. **Cadastrar um site** (um feed RSS ou Atom), depois de ler os termos dele:
   ```
   python -m cotton_news.atualizar_noticias --adicionar "ICAC" https://icac.org/feed en https://icac.org/terms-and-conditions
   ```
   O comando confere o robots.txt e se o feed é lido antes de gravar a linha em `data/processed/cotton_news/sites_noticias.csv`.
   Recusa endereço que não é https, endereço já cadastrado e feed que redireciona (pede o endereço final, porque o
   robots.txt conferido é o do endereço cadastrado).
2. **Buscar**: `python -m cotton_news.atualizar_noticias --gravar` lê cada feed cadastrado e junta as notícias a
   `data/processed/cotton_news/noticias_sites_feeds.csv`. Leva ~10 s para o primeiro site e ~20 s para cada um dos seguintes:
   pelo menos 10 s entre pedidos, ou o Crawl-delay do site, se for maior (o do ICAC é 10). Sem `--gravar`, só
   mostra o resumo.
3. **Filtrar e mostrar**: a tela filtra pelos títulos (palavras-chave da lista padrão mais as digitadas) e mostra
   título com link, data, site e os termos encontrados.

Peças:
- `cotton_news/leitor_feeds_noticias.py`: RSS 2.0 e Atom, só biblioteca padrão. Feeds em gb2312, gbk ou big5
  são decodificados pelo Python antes do parser (o Expat não lê encoding de vários bytes). Limites: 5 MB e 90 s
  por download.
- `china_cotton_common/robots_txt_sites.py`, pela RFC 9309: o grupo `algodao-vitrine`, se houver, senão o `*`; a regra
  mais longa; sem percent-encoding; o Crawl-delay. Um robots.txt com 404 ou 410 libera; outros erros (403, 5xx)
  contam como "não respondeu", mais conservador que a RFC.
- Também: `cotton_news/atualizar_noticias.py` (cadastro, busca e trava), `cotton_news/arquivo_noticias.py`
  (contrato), `palavras_chave_noticias.py` (filtro puro) e `pagina.py`.

## Sites cadastrados
| Site | Feed | Termos | Observação |
|---|---|---|---|
| ICAC (International Cotton Advisory Committee) | https://icac.org/feed (RSS 2.0; Atom em /feed/atom/) | https://icac.org/terms-and-conditions | robots.txt libera tudo, Crawl-delay 10. Termos: "personal use", proíbem "republish"; o feed é feito para distribuição e só mostramos título e link (ver decisão 4). ~1 notícia por mês. |

## Arquivos
- `sites_noticias.csv`: `nome_site`, `url_feed`, `idioma` (en/zh), `url_termos`, `data_cadastro`.
- `noticias_sites_feeds.csv`: `site`, `titulo`, `data_publicacao`, `link`, `idioma`, `url_feed`, `data_coleta`.
  - `data_publicacao`: a do feed (`pubDate` no RSS, `published` no Atom; `updated` só se faltar `published`),
    convertida para UTC, até o minuto. Feed sem data ou sem fuso: vazia, e a tela mostra "data not available".
  - `data_coleta`: UTC, a da primeira vez que a notícia foi vista.
  - Uma linha por link. O arquivo acumula: o feed só traz as últimas notícias (10 no ICAC), e uma notícia que sai do
    feed continua no arquivo.
- Trava: nunca grava se uma notícia do arquivo atual sumiria, se um link se repetir ou se não houver notícia. Se um
  site falhar, grava as notícias dos que responderam e sai com código 1 (o robô fica vermelho).

## Decisões (propostas pelo Claude em 07/12/2026; aceitas pelo Rocco em 08/12/2026)
1. **Exemplo: ICAC, não a China Cotton Association.** Aceita pelo Rocco (08/12/2026). O BACKLOG pedia a CCA, mas ela não tem RSS e a lista vem de
   uma API com assinatura gerada pelo JavaScript (contornar seria burlar bloqueio; ver DESCARTADOS). Opções:
   (a) ICAC, com RSS e robots.txt claro; (b) Cotton Grower, com RSS, mas os termos proíbem robôs; (c) Cotton
   Incorporated, com RSS, mas os termos não foram lidos. Escolhi (a), a única com acesso e termos compatíveis.
   Falta um site chinês: nenhum testado tem RSS com termos que permitam (chinanews proíbe até o link).
2. **Cadastro por comando, não "colar o endereço na tela".** Aceita pelo Rocco (08/12/2026). O BACKLOG cita colar o endereço na tela como ideal.
   Opções: (a) colar na tela e o app buscar ao vivo; (b) comando `--adicionar` e commit do cadastro. Escolhi (b):
   o site de destino (Streamlit Cloud) não guarda arquivo gravado pela tela (some ao reiniciar), o CLAUDE.md manda
   ler os termos de cada fonte antes de usar, e a tela teria de baixar e ler XML de qualquer endereço digitado.
   Do jeito escolhido, o XML (que vem de fora a cada coleta, mesmo de site cadastrado) só é lido pelo robô,
   nunca pela tela. O que protege: o limite de 5 MB e 90 s, só https e a proteção do Expat contra expansão de
   entidades. No Python 3.11 do robô, o Expat 2.6.0 está abaixo do 2.7.2 que a documentação pede para XML não
   confiável: o pior caso é o robô gastar memória e sair sem gravar. Reabrir se o Rocco quiser a prévia ao vivo.
3. **Lista padrão de palavras-chave** (aceita pelo Rocco, 08/12/2026) (o BACKLOG pede a do Rocco e do sales). Inglês: cotton, Xinjiang, state
   reserve, ginning, yarn, textile, Cotlook, import quota, CZCE, ICE. Chinês: 棉花, 新疆棉, 储备棉, 轮出, 轮入, 抛储,
   公检, 皮棉, 籽棉, 棉纱, 纺织, 郑棉, 配额, 滑准税, 目标价格, 棉花价格指数. Termos do mercado, não só "algodão",
   porque manchete chinesa costuma citar 储备棉 ou 郑棉 sem escrever 棉花. A tela deixa tirar termos e digitar outros.
   Regras de casamento: chinês em qualquer ponto; sigla em maiúscula só como palavra inteira ("ICE" não casa
   "ICAC" nem "prices"); demais termos no começo de palavra, sem caixa ("$550" e "(USDA)" também casam).
4. **Mostrar títulos do ICAC num site privado.** Aceita pelo Rocco (08/12/2026). Opções: (a) mostrar título e link, como um leitor de RSS;
   (b) pedir autorização por escrito antes. Escolhi (a) para o mecanismo funcionar, porque o feed é feito para
   distribuição e não copiamos texto; o Rocco decide se pede autorização antes de levar ao site do sales.
   **Decisão do Rocco (12/12/2026): ICAC autorizado, sem pedir autorização formal.**
5. **Um site falhar não trava os outros** (aceita pelo Rocco, 08/12/2026): grava o que respondeu e sai com código 1. Vale também para erro
   inesperado de um site. A alternativa (nada gravado se um falhar) deixaria todos os sites parados por causa de
   um. **Requisito para o robô da demanda 5:** o passo do commit precisa de `if: always()`, senão o que foi
   gravado se perde quando o script sai com 1.

6. **Tradução dos termos chineses no mouse** (pedido do Rocco, 15/12/2026, com a tabela dele): logo abaixo do filtro
   "Keywords", a linha "Chinese keywords (hover for English)" mostra os termos chineses escolhidos; passar o mouse
   num termo mostra a tradução (ex.: 储备棉 → state reserve cotton). Fica numa linha à parte porque o
   `st.multiselect` não aceita dica por opção (a dica de cada etiqueta do filtro é o próprio termo, do Streamlit).
   Tabela em `TRADUCOES_TERMOS_CHINESES` (`palavras_chave_noticias.py`); o teste exige tradução para todo termo
   chinês da lista padrão. Termo digitado em "More keywords" não tem tradução.

## Testes de acesso
| Script | Resultado (07/12/2026) |
|---|---|
| `ferramentas/testar_acesso_rss_icac.py` | 0: RSS e Atom lidos, 10 notícias |
| `ferramentas/testar_acesso_china_cotton_noticias.py` | 2: só a casca de um app JavaScript (ver DESCARTADOS) |

## Conferido
- Os 10 títulos do arquivo coletado em 07/12/2026 iguais aos do feed (https://icac.org/feed), com as mesmas datas
  (02/12/2026 16:04 UTC a mais nova).
- Testes com recortes reais em `tests/fixtures/cotton_news/`:
  - feed RSS do ICAC (10 itens) e Atom (4 itens), sem o texto das notícias;
  - sitemap e robots.txt do ICAC, e robots.txt do cottonchina;
  - a lista da home do cottonchina de 13/01/2026, para os títulos em chinês.
- Três testes partem de dado real alterado, porque falta o caso real:
  - o feed do ICAC recodificado em gb2312;
  - o robots.txt do ICAC com um grupo para o nosso robô;
  - um caminho com percent-encoding.
- Não testado com dado: o título Atom `type="xhtml"`. O leitor lê o texto de dentro, mas não achamos feed real
  com ele.
