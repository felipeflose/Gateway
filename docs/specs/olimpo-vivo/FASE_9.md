# Olimpo Vivo, Fase 9: o Tártaro é um jogo, e os semideuses têm casa

Contrato. Substitui o Tártaro das Fases 7 e 8 e a composição do Olimpo. Só front-end; nenhum endpoint muda.
Regra acima de todas: **quem joga é o log**. Sem evento no log não há golpe, dano, combo nem vitória. Andar, pular e puxar corrente são vida do personagem, não evento.

## 1. Tártaro, a arena

Fonte: `GET /v1/tartaro/erros` (`{total, erros[]}`; campos usados: `erro_id`, `fingerprint`, `agente`, `app`, `categoria_erro`, `severidade`, `ocorrencias`, `status`, `nivel_atual`, `criado_em`, `atualizado_em`) e a taxa de `GET /v1/tartaro/metricas`. O diff entre leituras, por `erro_id` e `fingerprint`, gera os eventos. Campo que não veio não anima.

| No log | No jogo |
|---|---|
| Causa aberta (`fingerprint`) | Um vilão. Mesma causa em outra hora é o mesmo vilão. |
| `categoria_erro` | Espécie: um dos 15 do elenco (Sísifo, Quimera, Cronos, Tifão...), corpo articulado e rosto próprios. Nenhum é imagem parada. |
| Causa nova | Alarme, queda do céu com rastro de brasas, impacto com faísca e tremor; levanta e já puxa a corrente. |
| `ocorrencias` sobe ou a causa reaparece | O mesmo vilão cresce, a barra enche, a corrente engrossa, `+N` sobe, a fúria aumenta. `N` = ocorrências novas. |
| `severidade` | Cor e altura da chama, altura do pulo, velocidade. |
| `status` vira resolvido, ou a causa some de uma leitura que trouxe o log inteiro | Lança de ouro, `-N`, barra cai; acabou a causa, a corrente arrebenta e a alma sobe em ouro. Sumir de lista cortada pelo limite **não** é vitória. |
| Outra causa resolvida em até 10 s | Combo +1, com o tempo restante no HUD. |
| Idade do erro aberto (escala log até 14 dias) | O vilão afunda e escurece, e continua se debatendo. |
| Taxa em 24 h contra a meta | Altura da lava, brasas e agitação. Acima de 10 vezes a meta, ferve. |
| `agente` | O medalhão dele treme e acende na cor dele quando o vilão nasce ou repete. |
| `nivel_atual` | N1 no chão, N2 no andar do meio, N3 no alto, perto da saída; corrente mais longa a cada nível. |
| Causa com mais ocorrências | Chefão: no centro, maior que todos, com barra no topo. |
| Causas que não cabem | Multidão ao fundo, uma sombra por causa (até 40), com o total escrito. Clique abre a lista. |
| Nenhum erro aberto | Arena vazia, luz de vitória. |

Barra de vida: ocorrências abertas da causa contra a maior causa do log lido, em escala log (o número exato fica na barra). Repetir enche, resolver esvazia.
Teto de vilões: 17 em tela larga, 10 no celular. Quem acabou de mudar no log tem vez. Cada um fica no lugar dele: um que sai não desloca os outros.

Física: gravidade, pulo com impulso, queda, poeira, três andares, paredes de pedra. Cada vilão decide sozinho, com ritmo próprio, entre andar, pular, escalar, puxar a corrente e rugir. Isso é vida do personagem, não evento.
Corrente: corda simulada (Verlet) da cintura à âncora na pedra. Frouxa, cai no chão; no limite, estica, vibra, solta faísca e derruba quem tentou fugir.
HUD: abertos, graves, taxa em 24 h contra a meta, histórico, chefão, combo. Números esculpidos.
Clique no vilão abre o erro real.

### Tempo de reação
Leitura a cada 2 s (`limit=60`) com a aba à vista e a completa a cada 10 s. Os eventos de uma leitura entram em fila e são jogados um a um. Entre leituras só se interpola movimento: nunca se adianta evento.

### Custo
Canvas 2D, peças pintadas uma vez, no máximo 1,6 milhão de pixels, qualidade cai antes da fluidez, zero com a aba escondida, pose fixa com movimento reduzido.
Meta no Mac Mini: até 9 ms por quadro e 28 quadros por segundo em `custoAnimacao()`. Quem mede é a Íris, no Mac; número daqui é de Chrome sem placa de vídeo.

## 2. Menu
Ômega, Olimpo, Semideuses, Tártaro, Panteão, Fila e Esteira, Apps e Dados, e Conversar com os agentes em destaque. Toda aba antiga continua em uma área.

## 3. Olimpo é dos deuses
Selfie como imagem principal; no arco, só os 13 guardiões. Nenhum semideus nos medalhões. O Panteão também fica só com os guardiões e as camadas autônomas.

## 4. Casa dos semideuses
Tela própria em tela cheia: seis painéis altos entre colunas (Orfeu, Perseu, Dédalo, Pégaso, Quíron, Talos), figura grande, estado vivo e resultado: maturidade, métricas na meta, erros ativos, entregas na esteira. Tocar abre o painel com o que falta para subir de nível, conversar e ver tudo. Valor nulo vira "sem dados ainda".

## 5. Aceite
- Testes: contrato dos eventos (nasce, repete, resolve, some, vida, combo), lugares dentro da arena em 5 larguras, um corpo por categoria, 13 deuses no Olimpo, 6 na casa deles, menu.
- Vídeo do jogo com os três eventos e capturas de cada tela.
- Medida no Mac Mini, pela Íris; não trava a entrega.
- Comparação lado a lado com o Stitch. O projeto exige conta Google: sem os exports das telas, este item fica aberto e ninguém declara 99%.
