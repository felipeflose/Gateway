# Fase 14: a etapa manda na pose, o Ômega não espera

Correções pedidas pelo Felipe depois de julgar a fase 13 em produção. Só front-end.

## 1. Faixa do submenu
- A faixa é desenhada pelo próprio cabeçalho (`#app>header::after` em `tokens.css`): 40 px, fundo e linhas próprios, com ou sem submenu. Não depende de `:has()` nem do que está dentro.
- Os arquivos do Olimpo passam a ter versão no endereço (`?v=14` no `panel.html` e no `@import` de `olimpo_vivo.css`). O servidor não manda `Cache-Control` nos estáticos, então o navegador podia usar folha antiga com página nova. **Mudou um arquivo, suba o número nos dois lugares**; o teste confere que é um só.

## 2. Ômega
- `VIEW_OMEGA` desenha a cena antes do primeiro `await`: última leitura, se houver, ou `omegaSemGrafo()` (guardiões, semideuses, Íris e Tártaro, em mármore, sem nota, peso ou ligação).
- As leituras de 1 s começam junto com a cena, não depois do grafo. Cada resposta pinta a parte dela: estado, N2, grafo e nota, veracidade, registros.
- Grafo com erro: a cena fica, a placa diz "sem dados ainda" e há nova tentativa em 10 s.
- Semideuses em ordem fixa: ninguém troca de lugar quando o grafo chega.

## 3. Hércules
| etapa em `andamento` | ação |
|---|---|
| `trabalhando` até 60 min, `aplicando` até 15 min | luta, vilão solto |
| `testando_antes`, `testando`, `reiniciando`, em qualquer idade | lê o pergaminho, clava encostada, vilão preso |
| `trabalhando` ou `aplicando` além do prazo, etapa desconhecida | de guarda, rótulo "sem avanço há X" |
| sem andamento | de guarda, "nenhum trabalho agora" |

- Os prazos vêm do `hercules.py` (50 min por motor), com folga. A regra é `acaoDe()` em `tartaro_vivo.js`.
- O rótulo traz etapa, idade e hora de início. Em `reiniciando` diz também o que se espera: o conserto já foi aplicado e a fila precisa parar (até 2 h).
- `reiniciando` há mais de 2 h pode ser etapa presa no backend (o processo morre no reinício e o andamento só vence em 4 h). A tela mostra a idade; o conserto disso é no backend, fora deste pedido.
