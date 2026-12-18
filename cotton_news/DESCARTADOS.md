# Notícias: fontes e abordagens testadas e descartadas

Pesquisa de 07/12/2026 (Windows do Rocco; nada foi testado pelo GitHub Actions).

| Fonte | Motivo | Como foi testado |
|---|---|---|
| China Cotton Association (https://www.china-cotton.org/) | Sem RSS, sem robots.txt e sem sitemap (qualquer endereço devolve a mesma casca HTML de um app Vue). A lista de notícias vem de `POST /api/index/get_news_list`, que exige os cabeçalhos `sign` e `signcode` gerados por uma função ofuscada do JavaScript: reproduzir seria burlar bloqueio. Links de "版权声明" apontam para "#": sem termos publicados. | `ferramentas/testar_acesso_china_cotton_noticias.py` (código 2) |
| cottonchina.org (sem ".cn") | Domínio estacionado ("coming soon"); https com timeout. | navegação manual pelo pesquisador |
| Cotton Grower (https://www.cottongrower.com/feed/) | RSS funciona, mas os termos da Meister Media proíbem "any robot, spider or other automated device to monitor or copy the web pages" sem permissão escrita. | feed lido pelo pesquisador; termos em https://www.meistermedia.com/policies/terms-of-use-2/ |
| Chinanews (https://www.chinanews.com.cn/rss/finance.xml) | RSS chinês funciona, mas os termos proíbem "转载、链接、转贴" (até o link) sem autorização escrita. Serviu só como prova de que o leitor lê títulos em chinês (esse feed vem em UTF-8; o gb2312 é testado com o feed do ICAC recodificado). | termos em https://www.chinanews.com.cn/common/footer/law.shtml |
| USDA (latest-releases.xml), AgWeb (agfax.rss), The Packer (cotton.rss) | HTTP 403 ao requests sem User-Agent de navegador. Não fingimos ser navegador. | pedido único pelo pesquisador |
| Grain News (tag cotton) | 403 com página de desafio "Just a moment...": bloqueio contra robôs. | pedido único pelo pesquisador |
| feedparser (biblioteca) | Não descartado de vez: não está nos venvs e o leitor da biblioteca padrão bastou para RSS 2.0 e Atom. Reabrir se aparecer feed RSS 1.0 ou mal formado. | — |
| Colar o endereço do site na tela | Decisão provisória 2 do README: o Streamlit Cloud não guarda o cadastro feito pela tela, e o feed colado iria sem revisão para o leitor de XML. | — |

Não descartado, só não testado: Cotton Incorporated (https://www.cottoninc.com/feed/, RSS lido, 99 itens), porque
os termos não foram lidos.
