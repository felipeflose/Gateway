# Olimpo Vivo, Fase 9: o Tártaro é um jogo, e os semideuses têm casa

Contrato. Substitui o Tártaro das Fases 7 e 8 e a composição do Olimpo. Só front-end; nenhum endpoint muda.
Regra acima de todas: **quem joga é o log**. Sem evento no log não há dano, combo nem vitória. Debater-se na corrente é vida do personagem, não evento.

## 1. Tártaro

**Processo antes de mitologia** (Felipe, 23/12/2026): o erro nasce quando um semideus ou app tenta fazer algo e falha. A tela mostra quem causou, o que está solto e o que Hércules está fazendo. Os personagens só dão rosto a isso. Esta seção substitui a arena de plataformas: vilão não passeia, está preso.

### Fontes

`GET /v1/tartaro/erros` (a cada 1 s, sem cache, os 60 últimos, a cada 10 s os 500), `GET /v1/admin/tartaro`, `GET /v1/tartaro/metricas` (taxa) e `GET /v1/admin/hercules` (a cada 1 s, com a sessão do painel). Nenhum campo novo. Com mais de 500 erros, os abertos são completados por categoria uma vez por minuto. Campo que não veio não anima.

### O que cada dado vira

| No log | Na tela |
|---|---|
| `categoria_erro` | Um nicho e um vilão fixos: 15 ao todo. Cronos é um só. |
| Soma das `ocorrencias` abertas da categoria | **Barra de liberdade**, em escala log. Muitos erros: barra cheia, vilão grande, corrente fina e em brasa. Poucos: barra curta e verde, vilão encolhido, corrente grossa e com muitas voltas. |
| Zero erros abertos | Nicho vazio, "zero erros", e o vilão em pedra na fileira, com nome e data. |
| `agente`, `app` | Origem no nicho: medalhão de quem mais causou, percentual e app. No clique, todos os causadores com percentual e a cadeia de cada causa: tentou, fazendo (`acao_origem`), passou por (guardião e `modelo`), nasceu, motivo. Elo sem dado: "não registrado no log". |
| Erro novo | Queda do alto em brasa, impacto no nicho, tremor de 3 px. |
| `ocorrencias` sobe | `+N`, o vilão cresce e se enfurece. |
| `status` resolvido | `-N`, faísca de ouro, combo. Sem mais nenhum aberto: vira pedra. |
| `severidade` | Cor da chama do nicho e do contorno de quem está solto. |
| Idade | Escurece o corpo. |
| Taxa em 24 h contra a meta | Brilho da lava, bolhas e brasas. |
| Causa aberta (`fingerprint`) | Uma sombra na arquibancada, até 26. Reage aos golpes. |

### Hércules e o vilão solto

| No log do Hércules | Na arena |
|---|---|
| `andamento` | O vilão de `familia.categoria` arrebenta a corrente, salta para o centro e luta enquanto durar. |
| `etapa` nova | Golpe forte e letreiro. |
| `vencido` | Vira pedra. Com erro ainda aberto na categoria, volta ao nicho com corrente nova; sem nenhum, vai para a fileira. |
| `aplicado`, `parcial` | Cai, ou recua, e volta acorrentado. |
| `reprovado`, `erro`, `sem_mudanca`, `sem_efeito`, `revertido` | Hércules erra o golpe e recua; o vilão ri, fica solto mais 4,5 s e volta furioso. |
| `ocorr_depois` menor que `ocorr_antes` | `-N` dourado. Sem queda no log, golpe sem número. |
| Sem `andamento` | Revê, uma por vez, as lutas do histórico: golpes conforme `tentativas`, desfecho gravado, e sempre com o selo REPLAY e a data; trabalho de verdade tira o replay de cena na hora. Entre elas, guarda. |
| Últimos 12 `trabalhos` | Doze selos: ouro venceu, bronze aplicado ou parcial, vermelho falhou, branco em curso, vazio não houve. |

A cada golpe a barra do topo cede e volta: o valor parado é sempre o do log. Só a queda real de ocorrências a esvazia de vez.

### Medidas (referência 1440x900, tudo proporcional)

| Peça | Medida |
|---|---|
| Menu | 56 px, pedra escura translúcida, desfoque 12 px, Cinzel 13 px, espaço 2 px (menor abaixo de 1420 px de largura, para caber ao lado dos números) |
| Números | 4, Cinzel 28 px, rótulo 10 px, sem caixa |
| Barra do topo | 46vw por 14 px, 10 gomos, moldura de bronze 2 px, nome Cinzel 18 px; esvazia da direita para a esquerda |
| Nichos | 9vw por 22vh, em duas fileiras: 9 em cima, 3 e 3 embaixo, para o centro ficar livre. Vilão: 8vh + 14vh × log10(1+ocorrências) / log10(1+maior). Nome 12 px, categoria em Cinzel 10 px, porcentagem ao lado da barra, barra 6 px, medalhão 24 px |
| Luta | Vilão 34vh, Hércules 30vh, 10vw entre eles, recuo de 18 px, arco de 120 graus, sombra elíptica, contorno de 2 px |
| Lava | 18vh, `#3a0d02` a `#ff6a00`, onda de 6 px a cada 4 s, 120 brasas |
| Petrificados | 12vh, `#8a8a8a`, nas laterais do piso, nome e data |
| Preso | Balanço de 3 px a 0,8 Hz; puxão a cada 2,5 a 4 s: 14 px em 180 ms, faísca na argola, tremor de 2 px, volta em 300 ms |
| Golpe | 120 graus em 220 ms, 24 faíscas, tremor de 4 px por 120 ms; número Cinzel 24 px sobe 40 px em 900 ms |
| Pedra | 800 ms, rachaduras, ouro subindo; corrente nova se fecha em brasa |
| Combo | Cinzel 32 px, canto inferior direito, pulsa 1,2, some em 10 s |
| Câmera | Segue a luta em até 10 px; fundo 0,2x, nichos 0,5x, arena 1x |
| Cores | Pedra `#1a1210`, bronze `#b08d57`, lava `#ff6a00`, ouro `#ffd98a`, liberdade `#e33`, contido `#3fa66a` |

Celular (menos de 900 px): luta em cima, petrificados, nichos em três colunas (só os com erro aberto), lava no fim.

### Desempenho

Um canvas 2D, sem biblioteca. Alvo de 9 ms por quadro; acima disso cai o número de brasas e a resolução. 60 quadros por segundo na luta, 30 fora dela ou se a máquina não acompanhar. Partículas em reserva reutilizável. Pausa fora da tela e com a aba escondida. Movimento reduzido: um quadro parado. Medir com `custoAnimacao()`.

## 2. Menu
Ômega, Olimpo, Semideuses, Tártaro, Panteão, Fila e Esteira, Apps e Dados, e Conversar com os agentes em destaque. Toda aba antiga continua em uma área.

## 3. Olimpo é dos deuses
Selfie como imagem principal; no arco, só os 13 guardiões. Nenhum semideus nos medalhões. O Panteão também fica só com os guardiões e as camadas autônomas.

## 4. Casa dos semideuses
Tela própria em tela cheia: seis painéis altos entre colunas (Orfeu, Perseu, Dédalo, Pégaso, Quíron, Talos), figura grande, estado vivo e resultado: maturidade, métricas na meta, erros ativos, entregas na esteira. Tocar abre o painel com o que falta para subir de nível, conversar e ver tudo. Valor nulo vira "sem dados ainda".

## 5. Aceite
- Testes: contrato dos eventos (nasce, repete, resolve, some, vida, combo), lugares dentro da arena em 5 larguras, um corpo por categoria, 13 deuses no Olimpo, 6 na casa deles, menu.
- Vídeo do jogo com os três eventos e capturas de cada tela.
- O servidor não tem SSE: a leitura é de 1 em 1 s. `latenciaTartaro()` no console mostra o tempo do log até a tela (de 0,2 a 1,0 s no ambiente de teste).
- Medida no Mac Mini, pela Íris; não trava a entrega.
- Comparação lado a lado com o Stitch. O projeto exige conta Google: sem os exports das telas, este item fica aberto e ninguém declara 99%.
