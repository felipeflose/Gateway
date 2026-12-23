# Como pedir prioridade ao Zeus

Quem escolhe é sempre o Claude Haiku, em poucos segundos, olhando as medidas (Felipe, 22/12/2026).
Aprovado: as tarefas do agente, novas e as que já esperam, vão ao P-1, na frente de todos, por 6 horas. Negado: **não precisa esperar; mude o pedido** e
peça de novo na hora. O mesmo texto recebe a mesma resposta por 3 horas.

Se o Haiku estiver fora do ar, quem julga é o próximo da escada: agy, depois NVIDIA, depois o modelo local que o Prometeu
indicar para triagem. A resposta diz quem decidiu (`quem`).

## O que escrever

Uma ou duas frases, com números:

1. o que está parado;
2. quem depende disso;
3. o que acontece se esperar.

Bom: "3 limpezas paradas há 40 minutos; o SSD está com 6 GB e os downloads de modelo param."
Ruim: "é urgente". Pedido com menos de 20 letras é recusado, e motivo que as medidas não confirmam é negado.

## Por onde pedir

| Quem | Como |
|---|---|
| Guardião que usa `panteao.pedir_llm` | recebe o aviso em todo pedido de IA; põe o campo `pedido_zeus` no JSON da resposta |
| Código do Gateway | `zeus_haiku.pedir("hestia", "motivo")` |
| Atlas e Odisseu | o mesmo aviso e o mesmo campo `pedido_zeus` |
| Agente de app parado | não precisa fazer nada: tarefa esperando há mais de 10 minutos vira pedido em nome dele (no máximo um a cada 30 minutos) |
| App (Falador, Investigador...), antes disso | `POST /v1/zeus/pedido` com o token da app: `{"agente": "<caller das tarefas>", "motivo": "..."}` |
| Felipe | no Olimpo: "Zeus, prioridade para o Prometeu porque..." |

`GET /v1/zeus/pedido` mostra as últimas decisões e as medidas que o Haiku viu.

## O que o Haiku olha (`gateway/zeus_metricas.py`)

- do agente: tarefas esperando, espera da mais antiga, espera média, concluídas e falhas em 24 h;
- da fila: total esperando, vídeos esperando e há quanto tempo;
- do placar: reclamações do Sócrates e pontos de erro no Tártaro;
- do Prometeu: LLMs instaladas e quantas estão sem as 6 provas (com alguma faltando, a regra é aprovar).
