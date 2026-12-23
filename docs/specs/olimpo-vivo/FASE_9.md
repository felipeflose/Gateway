# Olimpo Vivo, Fase 9: o Tártaro é um jogo, e os semideuses têm casa

Contrato. Substitui o Tártaro das Fases 7 e 8 e a composição do Olimpo. Só front-end; nenhum endpoint muda.
Regra acima de todas: **quem joga é o log**. Sem evento no log não há golpe, dano, combo nem vitória. Andar, pular e puxar corrente são vida do personagem, não evento.

## 1. Tártaro, a arena

| No log | No jogo |
|---|---|
| Categoria com erro aberto | Um vilão. São 15, com corpo articulado (cabeça, tronco, braços, pernas, arma). Nenhum é imagem parada. |
| Mais ocorrências abertas | Chefe: o maior, no centro, com barra de chefão dividida pelas causas abertas (até 12 gomos). |
| Ocorrências abertas / (abertas + resolvidas) da categoria, na leitura do log | Barra de vida. Cai quando resolve, sobe quando repete. O comprimento da barra cresce com as ocorrências. |
| Causa nova | Alarme, queda do alto, impacto com faísca, onda e tremor; anúncio com nome e agente. |
| Causa repete | Brasa do medalhão do agente, `+N` subindo, vilão enche, cresce e enfurece. `N` = ocorrências novas. |
| Causa resolvida | Lança de ouro, `-N` em ouro, barra cai, alma sobe em luz. |
| Última causa da categoria resolvida | Corrente arrebenta elo por elo e o vilão sobe livre. |
| 2 ou mais causas resolvidas com até 30 s entre elas | Contador `COMBO xN` com o tempo restante. |
| Taxa de erros em 24 h contra a meta (escala log) | Altura da lava, brasas e agitação. Cheia, cobre os pés de quem está no chão. |
| Gravidade | Cor e altura do fogo do vilão. |
| Nenhum erro aberto | Arena vazia, luz de vitória. |

Física: gravidade, pulo com impulso, queda, aterrissagem com poeira, plataformas. Cada vilão decide entre andar, pular, escalar a corrente pendurada, puxar a corrente presa e rugir; a fúria (repetição, gravidade, taxa) muda a frequência e a força.
Corrente: corda simulada (Verlet) entre a cintura e a âncora na pedra. Frouxa, cai no chão; no limite, estica, vibra, solta faísca e derruba quem tentou fugir.
HUD: erros abertos, graves, taxa em 24 h com a meta, histórico, barra do chefe, combo. Números esculpidos.
Clique no vilão, no chefe ou no agente abre o erro real.

### Tempo de reação
O log é lido a cada 2 s (`/v1/tartaro/erros?limit=60`, 3 ms no servidor) com a aba à vista; a leitura completa continua a cada 10 s. Os eventos de uma leitura entram em fila, na ordem do log, e são jogados um a um. Entre leituras só se interpola movimento: nunca se adianta evento.

### Custo
Canvas 2D, peças pintadas uma vez, no máximo 1,6 milhão de pixels, qualidade cai antes da fluidez, zero com a aba escondida, pose fixa com movimento reduzido.
Meta no Mac Mini: até 9 ms por quadro e 28 quadros por segundo em `custoAnimacao()`. **Só vale medido no Mac**; número daqui é de Chrome sem placa de vídeo.

## 2. Menu
Ômega, Olimpo, Semideuses, Tártaro, Panteão, Fila e Esteira, Apps e Dados, e Conversar com os agentes em destaque. Toda aba antiga continua em uma área.

## 3. Olimpo é dos deuses
Selfie como imagem principal; no arco, só os 13 guardiões. Nenhum semideus nos medalhões. O Panteão também fica só com os guardiões e as camadas autônomas.

## 4. Casa dos semideuses
Tela própria em tela cheia: seis painéis altos entre colunas (Orfeu, Perseu, Dédalo, Pégaso, Quíron, Talos), figura grande, estado vivo e resultado: maturidade, métricas na meta, erros ativos, entregas na esteira. Tocar abre o painel com o que falta para subir de nível, conversar e ver tudo. Valor nulo vira "sem dados ainda".

## 5. Aceite
- Testes: contrato dos eventos (vida, combo, fila, junção), lugares dentro da arena em 5 larguras, um corpo por categoria, 13 deuses no Olimpo, 6 na casa deles, menu.
- Vídeo do jogo com os três eventos e capturas de cada tela.
- Medida no Mac Mini.
- Comparação lado a lado com o Stitch. O projeto exige conta Google: sem os exports das telas, este item fica aberto e ninguém declara 99%.
