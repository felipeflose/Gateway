# Fase 7: animações de verdade

> O Tártaro desta fase foi substituído pela [Fase 9](FASE_9.md).

Só front-end. Tudo o que se move sai de dado lido dos endpoints que já existiam; sem dado, a cena fica parada ou diz "sem dados ainda".

| Tela | O que o dado move | Fonte |
|---|---|---|
| Tártaro | erro novo cai com brasas; repetição engrossa a corrente e faz crescer; idade afunda; resolução quebra a corrente e a alma sobe em ouro; taxa de erros = altura da lava, brasas e tremor; gravidade = altura e cor da chama | `/v1/tartaro/erros`, `/v1/tartaro/metricas` (10 s) |
| Ômega | delegação aberta = pulso do N1 ao N2; tarefa na fila = luz em órbita; quem usa a IA = aura e feixe; erro novo = o responsável treme e uma brasa vai ao Tártaro | `/v1/admin/panteao` (2 min), `/v1/ai/status` (5 s), `/v1/tartaro/erros` (10 s) |
| Olimpo | fogo de Prometeu e Héstia cresce quando trabalham; alerta pulsa em volta do rosto; erro novo treme | os mesmos |
| Panteão e Conversar | marca viva por agente e estado; medalhões entram em cascata; troca de tela com transição | os mesmos |

Motor: `gateway/static/olimpo/palco_vivo.js` (um canvas 2D por tela, sem biblioteca). Para com a aba escondida ou a cena fora da tela,
baixa a resolução sozinho se o quadro passar de 9 ms, e com `prefers-reduced-motion` desenha um quadro parado.

## Custo medido (Chrome sem GPU, 1440x1000, tela 2x)

| Tela | ms de script por quadro | quadros/s | CPU em script | thread da página, com pintura por software | imagens e scripts baixados |
|---|---|---|---|---|---|
| Tártaro (15 vilões) | 1,7 | 24 | 4,2% | 99% | 1,8 MB |
| Ômega | 0,8 | 29 | 2,5% | 35% | 0,3 MB |
| Olimpo | 1,0 | 29 | 2,7% | 74% | 1,4 MB |
| Panteão | 0,9 | 30 | 2,9% | 50% | 0,1 MB |
| Conversar | 0,1 | 20 | 0,4% | 2% | 0,1 MB |

Aba escondida: menos de 1%. A coluna de pintura é alta porque a máquina do teste não tem GPU. **O Mac Mini não foi medido.** Lá, abra a tela
e rode `custoAnimacao()` no console, e veja o processo do navegador no Monitor de Atividade.

## Divergências da spec

- 13 dos 15 vilões não têm retrato realista no pacote: usam o desenho cerâmico do elenco que já existia no `painel-anim`, em quadro parado.
- A imagem do conselho tem uma tocha (Prometeu) e um braseiro (Héstia): só essas chamas foram acesas. A foto não foi editada.
- O servidor não avisa eventos: a reação chega em até 10 s, no próximo polling.
- As delegações chegam junto do `/v1/admin/panteao`, que é pesado: o pulso N1→N2 aparece em até 2 min.
