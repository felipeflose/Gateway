# Métricas de resultado

Medem o que cada semideus entrega, quanto custa e o que acontece quando sai da meta. São separadas das 100 métricas de
maturidade, que medem como o sistema está. Código: `gateway/resultado_coleta.py` (coleta), `gateway/resultado.py`
(contas e consequências), `gateway/resultado_painel.py` (rotas). Tela: aba Ômega, seção "Métricas de resultado".

## Regras

- **Sem dado, sem número.** A métrica fica em "sem dados ainda" e diz o motivo.
- **Semáforo.** Verde: na meta. Amarelo: até 1,5 vez fora. Vermelho: além disso. Meta zero vai direto ao vermelho.
- **Tendência.** A mesma conta, uma janela atrás.
- **Consequência.** Sai uma vez quando a métrica deixa a meta e outra vez se piorar de amarelo para vermelho. Quando volta
  à meta, o alerta e a delegação pendente se fecham sozinhos.
- **Custo.** Tokens pagos e minutos de GPU têm metas separadas e a cor é a do pior. Não há câmbio entre os dois.
  Tokens pagos = entrada + gravação de cache + saída do Claude, pela pasta onde ele rodou, mais `ai_usage`.
- **Bloqueio.** Só para o que é opcional (arma nova do Cérbero e garimpo). O download que uma tarefa da fila precisa
  continua livre. Se a medição parar por 2 horas, o bloqueio cai.
- As metas são o campo `meta` em `METRICAS`, no `resultado.py`.

## Rotas

- `GET /v1/resultados`: todas, agrupadas por semideus (a Íris lê daqui). `GET /v1/admin/resultados` é a mesma leitura com token.
- `GET /v1/resultados/{app}`: só as de um semideus.
- `POST /v1/admin/resultados/recalcular`: coleta, mede e aplica as consequências agora. O Gateway faz isso a cada 15 minutos.

Ler nunca dispara consequência. Cada métrica traz `valor`, `texto`, `janela`, `meta`, `semaforo`, `tendencia`, `consequencia`,
`guardiao`, `motivo` (quando falta dado) e `episodio` (consequência em aberto).

## Catálogo

### Orfeu (`falador`)

| Métrica | Conta | Janela | Meta | Fora da meta |
|---|---|---|---|---|
| Custo por vídeo aprovado | tokens pagos ÷ entregas e minutos de GPU local ÷ entregas | 7d | até 50.000 tokens | delega para semideus |
| Tempo PDF → vídeo aprovado | mediana entre a chegada do documento e o fim da esteira | 30d | até 24 h | alerta no Tártaro |
| Taxa de retrabalho | roteiros e takes rejeitados ÷ total gerado | 7d | até 30 % | delega para semideus |
| Idade da fila de render | idade do documento mais velho esperando vídeo | 24h | até 48 h | alerta no Tártaro |
| Projeção de disco dos renders | espaço livre ÷ crescimento da pasta em 7 dias | 7d | no mínimo 30 dias | delega para hestia |

### Perseu (`investigador`)

| Métrica | Conta | Janela | Meta | Fora da meta |
|---|---|---|---|---|
| Custo por achado aproveitado | tokens pagos ÷ entregas e minutos de GPU local ÷ entregas | 7d | até 20.000 tokens | delega para semideus |
| Idade do card mais velho sem ação | idade do card pendente mais antigo do épico | 24h | até 7 dias | delega para odisseu |
| Taxa de link morto ou duplicado | links sem download ou repetidos ÷ recebidos | 7d | até 10 % | alerta no Tártaro |
| Erros repetidos sem dono | causas com 2 ou mais ocorrências, sem correção nem delegação | 7d | até 0 causas | delega para semideus |

### Dédalo (`obsidian-graph`)

| Métrica | Conta | Janela | Meta | Fora da meta |
|---|---|---|---|---|
| Notas órfãs novas | notas criadas no período sem link de entrada nem saída | 7d | até 2 notas | delega para semideus |
| Links quebrados e idade deles | idade do link quebrado mais velho | 24h | até 14 dias | alerta no Tártaro |
| Cobertura de fonte | notas com fonte registrada ÷ total | 24h | no mínimo 80 % | delega para semideus |
| Duplicatas detectadas | pares de notas com 80% ou mais do texto igual | 24h | até 3 pares | delega para semideus |

### Pégaso (`pilulas`)

| Métrica | Conta | Janela | Meta | Fora da meta |
|---|---|---|---|---|
| Custo por pílula publicada | tokens pagos ÷ entregas e minutos de GPU local ÷ entregas | 30d | até 20.000 tokens | delega para semideus |
| Tempo pauta → publicação | mediana entre a pauta aprovada e o post no ar | 30d | até 72 h | alerta no Tártaro |
| Taxa de reprovação no QA/compliance | reprovadas ÷ avaliadas, por motivo | 30d | até 20 % | delega para semideus |
| Idade da fila de aprovação | idade da pílula mais velha esperando você | 24h | até 24 h | alerta no Tártaro |

### Quíron (`gateway`)

| Métrica | Conta | Janela | Meta | Fora da meta |
|---|---|---|---|---|
| Custo por card aprovado na esteira | tokens pagos ÷ entregas e minutos de GPU local ÷ entregas | 7d | até 10.000 tokens | delega para atlas |
| Idade das delegações N2 | idade mediana e máxima das pendentes, por guardião | 24h | até 48 h | alerta no Tártaro |
| Erros únicos vs repetidos no Tártaro | ocorrências além da primeira, sem correção ÷ total | 24h | até 50 % | delega para nemesis |
| Tempo até recuperar | mediana entre a falha e a volta ao normal sem você | 7d | até 60 min | delega para argos |
| Taxa de alerta acionável | alertas que geraram ação ÷ total | 7d | no mínimo 50 % | alerta no Tártaro |

### Talos (`mac-mini`)

| Métrica | Conta | Janela | Meta | Fora da meta |
|---|---|---|---|---|
| Dias até o SSD lotar | reta do espaço livre em 7 dias até zero | 7d | no mínimo 14 dias | bloqueia download opcional de modelo |
| Pressão de memória sustentada | tempo com swap acima de 4 GB | 24h | até 20 % | delega para cerbero |
| Crashes e reinícios não planejados | relatórios de pânico e travamento do macOS | 30d | até 0 quedas | delega para semideus |
| Idade do último backup íntegro | tempo desde o último backup conferido | 24h | até 30 h | delega para demeter |
