# Reserva: fontes e abordagens testadas e descartadas

Pesquisa de 07/12/2026, feita pelo subagente pesquisador:
- com o requests (User-Agent honesto) na rede do Rocco;
- com o WebFetch (servidor nos EUA, só https).

Nada foi testado ainda pelo GitHub Actions (o CNCE entrou no robô `testar-acesso-fontes`).

| Fonte | Motivo |
|---|---|
| CottonChina em chinês (www.cottonchina.org.cn), inclusive o painel "2026储备棉销售实时行情" (`/special/lunchu26/`) | O robots.txt proíbe robôs em `/*.php`, `/*/*.php` e `/s*/`. É a origem dos artigos que o CNCE também publica (ver a decisão 1 do README). |
| CottonChina em inglês (`/english/policy.php`) | A lista é pública, mas cada "State Reserve Transaction Result" redireciona para `check.php` (login). Serviria no máximo como calendário. |
| 中国棉花网 (www.cncotton.com), do CNCRC | Timeout nas portas 80 e 443 a partir da rede do Rocco; "ECONNREFUSED" pelo WebFetch. |
| www.cncrc.com.cn e cncrc.com.cn | O domínio não existe (NXDOMAIN). |
| Centro Internacional de Algodão de Xangai (www.cottonsh.com), "抛储日报" | SPA em JavaScript sem API documentada; republica o 中国棉花网 (fonte secundária). |
| SunSirs, cnfin (新华财经), Sina, 163.com, Mysteel, relatórios de corretoras | Cópias secundárias, não a fonte oficial. |
| China Cotton Association (www.china-cotton.org) | SPA com API assinada pelo JavaScript; não publica os resultados. |
| Resultados de 2023 no cnce.cn | Os IDs de ago a nov/2023 voltam em branco (mais de 150 testados). Só existem em cópias secundárias. |
| Busca do site do CNCE (POST `wordkey`) | Devolve "没有相关信息" até para "储备棉". |
| Outras categorias de lista do CNCE (zx, rb, st, zy, yj, dt, mt) | Os resultados diários não aparecem nelas (as 39 páginas de zx foram varridas). |
| Quantidade vendida por origem | Só aparece na imagem PNG da tabela de cada artigo. OCR seria frágil; não feito. |

## Preço de mercado para comparar com o leilão (pesquisa de 15/12/2026)
Feita pelo subagente pesquisador e conferida à mão (requests com User-Agent honesto, rede do Rocco).

| Fonte | Motivo |
|---|---|
| CC Index 3128B (中国棉花价格指数) pelo cnce.cn | O artigo existe, mas o corpo vem vazio (articleid 320338 e 310967): só o título. |
| CC Index no CottonChina | Mesmo robots.txt da linha do CottonChina acima. |
| CC Index na China Cotton Association | API assinada pelo JavaScript (ver acima). |
| CC Index no cnyes.com | Cópia secundária. |
| "棉市早知道" no cnce.cn (articleid 320326) | Não traz o valor do CC Index. |
| Páginas HTML de cotações da CZCE (`/cn/jysj/mrhq/...`) | HTTP 412 com desafio JavaScript contra robôs; não contornamos. O arquivo diário `FutureDataDaily.txt` responde 200 (ver `china_reserve/testar_acesso_czce.py`). |

## Câmbio CNY por USD (pesquisa de 15/12/2026)
| Fonte | Motivo |
|---|---|
| FRED DEXCHUS (`fredgraph.csv`) | Timeout de 60 s e ConnectionError com o User-Agent honesto. Os termos (lidos pelo WebFetch) proíbem "scraping or extraction"; a API pede chave. |
| CFETS / chinamoney.com.cn (taxa central do PBOC) | Os termos exigem autorização por escrito para "electronic capture" de dados de mercado. |
| BCE (EUR/CNY ÷ EUR/USD) | Funciona e bate com o Fed (29/09: 6,7035 contra 6,7030), mas é dado cruzado (o BCE pede que a modificação seja declarada) e o robots.txt bloqueia nominalmente `python-requests`. Fica como reserva. |
