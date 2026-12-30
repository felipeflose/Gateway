# Gateway — regras para quem mexe no código

O Gateway é o hub do Mac do Felipe: fila de IA (Ollama), WhatsApp, catálogo (OpenMetadata), Jira, processos,
memória e disco. Todas as apps dependem dele. Arquitetura e decisões: `GATEWAY.md`.

## Ambientes: dev → QA → prod (Felipe, 23/12/2026)

Regra em `docs/LEI_AMBIENTES.md`. Dev é onde se testa (worktrees); QA (`~/Gateway-qa`, branch `qa`, porta 3060, banco
`gateway_qa_db`) é idêntico à prod; prod é `~/Gateway`, branch `main`, porta 3050. Caminho: branch do card → `qa` →
`main`, feito pelo Jano (`gateway/jano.py`): `python -m gateway.jano pedir <ramo>` (fila) ou `entregar <ramo>` (agora).
Com o arquivo `data/jano/ativo`, a esteira e o Hércules entregam por ele. Não aplique nem reinicie a prod por fora.

## Como trabalhar (KAN-213/215: princípios do CLAUDE.md do Karpathy)

1. **Pense antes.** Leia o código que já existe e procure antes de criar: adotar, estender ou só então construir.
2. **Simples.** A menor mudança que resolve. Nada de camada nova "para o futuro".
3. **Mudança cirúrgica.** Toque só no que o pedido precisa. Não reformate nem renomeie o que está em volta.
4. **Critério verificável.** Diga como saber que deu certo, escreva o teste que falha sem a mudança e rode.

## Código nasce na esteira SDLC (Felipe, 10/12/2026; fluxo atualizado em 30/12/2026)

Em qualquer projeto ligado ao Gateway (Gateway, Falador, Investigador, obsidian-graph e os que nascerem), o Claude não
escreve código de produção, **nem spec, nem card**. Código novo nasce dos modelos locais, pela esteira:

1. **Quem pede o card é quem o escreve**, com o modelo local que o Prometeu indicar. Quando o pedido passa pelo Claude:
   `~/Gateway/.venv/bin/python ~/Gateway/scripts/card_local.py <app> "<pedido>" --arquivos <arquivo> <teste>`
   (com `--ver` só mostra). O pedido vai nas palavras de quem pediu.
2. O **Odisseu** recebe o card, confere o molde, separa por modelo (linha `Modelo:`) e marca `formato-novo`.
3. O **Atlas** (worker da esteira) só pega card com `formato-novo`; os modelos locais escrevem pela fila, rodam os
   testes e o tech lead revisa.
4. Falhou: melhore o pedido e mande de novo; não escreva o código à mão.
5. A app precisa do campo `sdlc` no manifesto (`"sdlc": {"pasta": "~/App", "testes": "<comando da suíte>"}`).

Modelo de nuvem é o `agy` (o N2 de todos); nada chama o Claude.

## Leis do Gateway (não negociar)

O hook `gateway/hook_leis.py` (em `.claude/settings.json`) recusa parte destas leis; bloqueio dele não se contorna.

- **A fila nunca para** (Felipe, 02/12/2026): ela tem que estar sempre disponível para pegar o modelo e entregar a
  quem chamou, e a ideia é ter muita gente chamando. Saúde da fila vem antes de qualquer outra coisa; nada de regra que
  segure pedido esperando "quietude". Trabalho de fundo entra com prioridade baixa e roda nas brechas.
- **Prioridade na fila se pede ao Zeus** (Felipe, 22/12/2026): o agy escolhe, com as medidas na mão. Como pedir: `docs/ZEUS_PEDIDO.md`.
- **O Zeus autoriza tudo** (Felipe, 24/12/2026): todo agente e toda app pergunta ao Zeus antes de agir; sem autorização,
  não age. Se o Zeus não souber decidir, o Hermes avisa o Felipe no grupo do Gateway. Código novo já nasce perguntando
  (`gateway/zeus_ordem.py`, specs `zeus-ordem-*`; enquanto o arquivo não existir, a lei ainda não é cobrada).
- **Tudo que mexe com modelo passa pela fila**: gerar, baixar, apagar, ejetar. Nada de `ollama` ou `:11434` direto
  fora de `gateway/ai_queue.py`. Sem fallback "direto" quando a fila falha: falhou, tenta depois.
- **Nunca mostrar token** (ADMIN_TOKEN, INTERNAL_TOKEN, token de app). Ler com `config.env(...)` dentro do script e
  nunca imprimir. Token de app fica só como hash. Nada de e-mail ou dado pessoal em pedido para fora.
- **Apagar com cuidado**: comparar `realpath` antes de apagar, não seguir link para o Drive. Confirmar com o Felipe
  antes de apagar dado. **Modelo é exceção** (Felipe, 02/12/2026: "espaço em disco SEMPRE… vamos sempre deletar e
  fazer o download"): a faxina do disco pode apagar qualquer modelo, até com pin ou de manifesto, e o Gateway baixa de
  novo sob demanda. Nunca apaga: o carregado, o com tarefa na fila, o core, nem o usado nas últimas 2 h.
- **Nenhum modelo fica na memória depois de usado** (Felipe, 03/12/2026), nem o de embedding: a fila ejeta ao fim
  da tarefa (só mantém se a próxima tarefa é do mesmo modelo) e o Gateway ejeta tudo ao ligar.
- **Tudo escuta só em 127.0.0.1.** Escrita no catálogo só no prefixo da app. Toda ação vai para a auditoria.
- **Grupo admin do WhatsApp só para problema que pede ação** (nunca confirmação do que o Felipe fez).
- **Proteger o Mac**: respeitar o guardião de memória, as reservas (`/v1/mem/lease`) e o faxineiro do SSD.

## Banco

- Tudo que o Gateway guarda fica no **PostgreSQL**, banco `gateway_db` (`localhost:5432`, `GATEWAY_DB_URL` no `.env`).
  Consultar: `psql -d gateway_db`. Escrever sempre por `gateway/db.py` (`db.execute/query/one/kv_get/kv_set`).
- Tabela nova: acrescente em `SCHEMA` de `gateway/db.py` (cria nos dois bancos) e, se usar `INSERT OR REPLACE`,
  a chave em `PKS`. Nada de arquivo JSON de estado.
- **Toda tabela tem chave primária e se liga às outras** (Felipe, 02/12/2026): coluna que cita app, modelo, tarefa ou
  sessão ganha FOREIGN KEY na lista `FKS` de `gateway/db.py` (o banco novo nasce com ela; o PostgreSQL que já existe
  ganha na migração ao ligar). Grave o pai antes do filho: app pelo registro, modelo por `db.garantir_modelo()`.
  App não se apaga: vira `removida` (o histórico continua ligado). `gateway` e `admin` são linhas `sistema` em `apps`.
- **Mudança de esquema em banco que já existe passa pelo agente de banco** (`gateway/dba.py`): ensaie na cópia
  (`scripts/gw db-ensaio <banco> <arquivo.sql>`), aplique, rode `scripts/gw db-auditar <banco>` e `db-diagrama`.
- Rode os testes também contra o PostgreSQL:
  `GATEWAY_TEST_PG_URL=postgresql://felipeflose@localhost:5432/gateway_test .venv/bin/python -m pytest -q tests`.

## Reiniciar

**Reiniciar a prod:** quem reinicia é o Jano, depois de promover (ele espera a fila ficar ociosa). Só reinicie por fora
se a prod estiver caída ou se o Felipe mandar; registre o motivo. Reinício por fora:
`launchctl kickstart -k gui/$UID/com.flose.gateway`, e confira `/health` e a rota que mudou. (Felipe, 24/12/2026.)

## Testes

`.venv/bin/python -m pytest -q tests` — tem que passar inteiro antes de reiniciar. Os testes usam banco temporário e
Ollama falso; nunca apontar para o Ollama ou o Jira de verdade.

## Outras sessões

Arquivo com mudança não commitada pode ser de outra sessão do Claude. Antes de editar, veja `git status` e, se
não for seu, combine antes. Registre o trabalho no Jira (épico KAN-1 do Gateway). Ao terminar mudanças testadas
(suíte passando), sempre faça o commit usando `git commit --only -m "..." -- <seus arquivos>` para não puxar
mudanças ou arquivos staged de outras sessões. Só faça `git push` se pedido.
