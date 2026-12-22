# Olimpo Vivo, Fase 6: verificação

Feita em 22/12/2026 num servidor isolado, com banco de teste. Não foi medida no Mac Mini.

## Números contra os endpoints

Os números abaixo bateram com a resposta do endpoint. No Ômega, "Veracidade (Nêmesis)" não foi comparada:

| Tela | Endpoint | Conferido |
|---|---|---|
| Ômega | `/v1/admin/omega` | nota, nível, métricas na meta, pior pilar, 30 de 30 agentes na cena |
| Olimpo | `/v1/admin/olimpo` | metas, arquitetura, guardiões ativos, fila de IA, espera do N2 |
| Tártaro | `/v1/admin/tartaro`, `/v1/tartaro/erros`, `/v1/tartaro/metricas` | erros em 24 h, abertos, histórico, soma dos vilões |
| Panteão | `/v1/admin/panteao`, `/v1/admin/panteao/maturidade` | ativos, metas, maturidade, arquitetura, N2 |

## Estados vazios

Com endpoints respondendo erro 500, nenhuma tela mostrou `undefined`, `NaN` ou número inventado: aparece "sem dados ainda" ou o aviso do erro.

## Legibilidade

Contraste calculado nos textos das cinco telas, fora os escritos sobre foto ou vídeo: mínimo de 4,5 (3 em texto grande). Os níveis de maturidade no Panteão estavam abaixo e foram escurecidos. Sem rolagem lateral em 390, 768, 1024 e 1440 px.

## Peso (Chromium sem placa de vídeo, 4 s por tela)

| Tela | Baixado de `/static/olimpo` | CPU da thread principal |
|---|---|---|
| Ômega | 286 KB | 1,3% |
| Olimpo | 1.401 KB | 0,5% |
| Tártaro | 1.842 KB | 6,8% |
| Panteão | 112 KB | 2,7% |
| Conversar | 142 KB | 0,1% |

Não inclui decodificar vídeo nem compor a tela.

## Divergências do protótipo

- O protótipo do Stitch não foi aberto neste ambiente. A referência foi o pacote.
- O vídeo do conselho mostra deuses que não são os agentes: só a faixa de colunas e luz é usada, como textura.
- Sem uso na tela, mantidos no projeto: `cena/*.jpg`, `conselho/agentes-v2.jpg`, `conselho/agentes-v3.jpg`, `fundo/atlas-esfera.mp4`, `fundo/marmore-creme.jpg`, `fundo/templo.jpg`.

## Dados e imagens que faltam

- Os 13 guardiões não têm canal de conversa direta; a tela diz isso e oferece o Olimpo.
- Tártaro, Hércules, Zeus, Asclépio, Conselho N2, Talos autônomo, Iolau e Oráculo N3 não têm estado ao vivo nos endpoints usados: "sem dados ainda".
- Sem retrato: 13 dos 15 vilões e os 11 autônomos e camadas (aparecem com ícone).
- Quíron aparece "sem dados ainda" no ambiente de teste, onde a app `gateway` não está cadastrada.
