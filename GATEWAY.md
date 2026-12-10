# Gateway — o coração dos projetos do Mac

> Substitui `GATEWAY_WHATSAPP.md` (que vira o módulo WhatsApp daqui).
> Toda aplicação nova **nasce** registrada aqui. Sem registro não há token; sem token não há IA nem WhatsApp.

## 1. Regras para toda aplicação

1. **Catalogada**: tem um `gateway.app.json` e foi registrada (`gw register`). O registro cria a entrada no catálogo (OpenMetadata) e emite o token.
2. **IA só pela fila**: Ollama passa por `/v1/ai/generate` e `/v1/ai/embed`; provedor externo (Gemini etc.) pede licença em `/v1/ai/permit` antes de chamar e reporta o uso depois.
3. **Comunicação por WhatsApp**: cada app declara o grupo dela; avisos de sistema vão para o **grupo admin**.

## 2. Arquitetura

```
 apps (Falador, Investigador, novas)
      │ Bearer token
      ▼
┌───────────────────────── Núcleo (FastAPI, 127.0.0.1:3050) ─────────────────────────┐
│ registro de apps · tokens · ACL · auditoria única (PostgreSQL gateway_db)         │
│ ├─ Fila de IA     → Ollama :11434 (um worker, prioridade, pausa, VRAM, pins)       │
│ ├─ Catálogo       → OpenMetadata :8585 (credenciais só aqui; escrita por prefixo)  │
│ ├─ WhatsApp       → sidecar Node :3051 (Baileys; roteamento e webhooks no núcleo)  │
│ ├─ Processos      → launchd + ps + portas (ligar/desligar qualquer app)            │
│ └─ Painel         → GET /  (HTML único, sem build)                                 │
└────────────────────────────────────────────────────────────────────────────────────┘
```

- **Núcleo em Python** (reaproveita a lógica da fila e do OpenMetadata do Falador).
- **Sidecar WhatsApp em Node** (Baileys exige). É fino: socket, envio, download de mídia. Permissões, auditoria e webhooks ficam no núcleo; o sidecar consulta a ACL e reporta eventos.
- O sidecar mantém **os endpoints e a porta 3051 da ponte atual**, então o Falador não muda de URL.
- Processos separados no launchd: `com.flose.gateway` (núcleo) e `com.flose.gateway-whatsapp` (sidecar). Um cair não derruba o outro.
- Tudo escuta só em `127.0.0.1`.

## 2.1 Banco de dados

- **PostgreSQL 16 do Mac** (`brew services`, `localhost:5432`, usuário `felipeflose`, sem senha só para conexões locais).
  Banco do Gateway: `gateway_db` (`GATEWAY_DB_URL` no `.env`). Migrado do SQLite em 29/11/2026
  (`scripts/migrar_para_postgres.py`); o `data/gateway.db` antigo ficou como cópia e não é mais escrito.
- Cada app tem o **seu banco** no mesmo PostgreSQL: `<app>_db` (ex.: `falador_db`). O OpenMetadata usa `openmetadata_db`.
- O SQL do Gateway é escrito num dialeto só e traduzido em `gateway/db.py`. Testes: SQLite temporário; para rodar
  contra o PostgreSQL, `GATEWAY_TEST_PG_URL=postgresql://felipeflose@localhost:5432/gateway_test`.
- O PostgreSQL é processo protegido: "Parar tudo" não desliga. Se ele cair, o Gateway reconecta sozinho.
- **Ligações (FOREIGN KEY), 02/12/2026.** Todas as tabelas têm chave primária; as ligações ficam na lista `FKS` de
  `gateway/db.py` (banco novo nasce com elas; o que já existe migra ao ligar, completando os pais que faltam). Mapa:
  - `apps.name` ← `audit_events.app`, `idempotency.app`, `wa_default_target.app`, `webhook_queue.app`,
    `wa_outbox.app`, `ai_usage.app`, `ai_tasks.app`, `ai_pins.app`;
  - `modelos.nome` ← `ai_tasks.model`, `ai_pins.model`, `garimpo.model`, `model_cards.model`, `provas_codigo.model`;
  - `ai_tasks.task_id` ← `ai_task_io.task_id` (apaga junto);
  - `claude_sessoes.sessao` ← `claude_conversas.sessao`.
  - Sem ligação de propósito: `audit_events.ref`/`target` (apontam para coisas diferentes conforme a ação), ids do
    WhatsApp (vêm de fora), `kv`.
  App removida vira `status='removida'` (sem token); `gateway` e `admin` são `sistema`. Auditoria com nome que não é
  app grava sem a ligação e guarda o nome em `error`.
- **Diagramas** dos bancos, gerados das ligações reais: `.venv/bin/python scripts/diagrama_bancos.py gateway_db
  falador_db` → `docs/diagramas/<banco>.png` e `.svg`. O `falador_db` ganhou as ligações em 02/12/2026
  (`~/Falador/core/ligacoes.py`: 51 FOREIGN KEY, pais `itens`, `modelos` e `llm_agents`).
  O `investigador_db` ganhou em 03/12/2026 (`~/Investigador/app/ligacoes.py`: 7 FOREIGN KEY, tudo aponta para `jobs`).
- **Agente de banco** (`gateway/dba.py`, 03/12/2026): cuida de todos os bancos do PostgreSQL do Mac.
  - `auditar`: tabela sem chave primária e coluna que aponta para outra tabela sem FOREIGN KEY, com os órfãos de hoje
    (mesmo nome da chave de outra tabela, ou conceito: `model` → `modelos`, `app` → `apps`). Sem ligação de propósito
    vai em `IGNORAR`; `openmetadata_db` é de terceiro e não se audita.
  - `ensaiar`: aplica um `.sql` (ou uma função) numa CÓPIA do banco, compara linhas antes/depois e apaga a cópia.
    Toda ligação nova passa por aqui antes de ir ao vivo.
  - `diagrama`: redesenha `docs/diagramas/<banco>.png`.
  - Rotina: audita tudo 1 vez por dia; avisa o grupo admin só de problema NOVO. Retrato em kv `dba_auditoria`.
  - Rotas: `GET /v1/admin/bancos`, `POST /v1/admin/bancos/{banco}/auditar`, `POST /v1/admin/bancos/{banco}/diagrama`.
  - CLI: `scripts/gw db-auditar [banco]`, `scripts/gw db-ensaio <banco> <arquivo.sql>`, `scripts/gw db-diagrama <banco>`.
  - Ele não muda banco de verdade: a ligação fica na lista do dono (`FKS`, `core/ligacoes.py`, `app/ligacoes.py`).

## 3. Manifesto da app (`gateway.app.json`)

```json
{
  "name": "investigador",
  "description": "Lê links de vídeo do grupo e responde com análise",
  "owner": "felipe",
  "repo_path": "/Users/felipeflose/Investigador",
  "processes": [{"label": "com.flose.investigador", "port": 8010}],
  "ai": {"providers": ["ollama", "gemini"], "models": ["qwen2.5:7b", "gemini-2.5-flash"],
         "category": "investigador", "priority": 3, "max_calls_per_min": 20},
  "whatsapp": {"group": "120363...@g.us", "send_to": ["group"], "receive_from": ["group"],
               "webhook": "http://127.0.0.1:8010/webhook/inbound", "file_roots": ["/Users/felipeflose/Investigador/data"]},
  "catalog": {"tables": [], "pipelines": [{"name": "leitor_videos", "description": "link → download → Gemini → resposta"}],
              "om_prefixes": ["investigador"]}
}
```

`gw register <manifesto>` → valida, grava no registro, cria no OpenMetadata o *PipelineService* `gw_<app>` com os pipelines declarados, emite o token (mostrado uma vez; só o hash fica no banco) .

## 4. Decisões que corrigem a spec anterior

- **Conteúdo**: a auditoria nunca guarda texto/mídia/token. A fila de webhooks guarda o corpo **só até entregar** (ou 7 dias depois de `dead`); depois apaga. O cache de mídia recebida (chaves para baixar) dura 24 h.
- **Reconexão**: o sidecar só repassa `messages.upsert` do tipo `notify` e deduplica por `message_id` (persistido).
- **Ids enviados** pelo próprio gateway ficam no banco (não só em memória) para ignorar o eco.
- **LID x número**: `self` casa com o JID de telefone e com o LID da conta.
- **Destino padrão** do cliente fica no banco, não em arquivo de config.
- **Limite global** de envio no WhatsApp (além do limite por app), contra ban.
- **QR** só aparece com token admin; `/status` sem token devolve o resto do JSON de hoje.
- `file_roots` checado com `realpath`; tokens comparados em tempo constante (hash SHA-256).
- **Idempotência**: `client_ref` em envios e em chamadas de IA; repetir em 24 h devolve o resultado anterior.
- **Rollback da sessão**: depois que o gateway usou a sessão, o rollback copia de volta a pasta **do gateway** (as chaves mudam).

## 5. Fila de IA

- Um worker, heap por `(prioridade, sequência)`. Prioridade = a do manifesto, ajustada por categoria (o mapa do Falador vira configuração: `copa_juizes` 0, `videos` 1 … `general` 5).
- **A fila mora no banco** (02/12/2026, Felipe: "qualquer coisa tem que ser registrada no banco"; "a fila não para"):
  cada pedido grava em `ai_tasks` (status) e `ai_task_io` (pedido inteiro, meta e resultado) **antes** de entrar na
  fila da memória. Ao ligar, o Gateway retoma do banco o que estava na fila ou rodando (`meta.retomada`), na mesma
  ordem. `GET /v1/ai/tasks/{id}` lê da memória ou do banco, com o resultado, a qualquer tempo. O cliente Python
  (`clients/python/gateway_client.py`) pede com `wait:false` e acompanha pelo id: reiniciar o Gateway não derruba
  pedido. O mesmo `client_ref` devolve a mesma tarefa, mesmo ainda na fila.
- **Conversas do Claude Code no banco** (`gateway/conversas.py`, 02/12/2026, Felipe: "tem que ter o laço completo de
  tudo"): a cada 5 min o Gateway lê o que foi acrescentado em `~/.claude/projects/*/*.jsonl` e grava cada linha em
  `claude_conversas` (linha inteira em `bruto`, texto extraído em `texto`: pedido, resposta, ferramenta e resultado).
  Sem duplicar (chave sessão:uuid). Status: `GET /v1/admin/conversas`; desligar: `GATEWAY_CONVERSAS=0`.
- Mantém do Falador: teto de 12 GB / lista de modelos pesados bloqueados, ajuste de `num_ctx` por degraus, pausa (com fechar Ollama), congelar VRAM, ejetar modelo, cancelar, mudar prioridade, histórico e métricas por modelo, embeddings em lote.
- **Pins**: uma app pode marcar modelos como protegidos (ex.: júri residente do Falador) — `POST /v1/ai/pins`. Substitui os `import` diretos do Falador dentro da fila.
- **Provedor externo**: `/v1/ai/permit` aplica limite por app e devolve `permit_id`; `/v1/ai/usage` registra tokens/custo. A chamada ao Gemini continua na app (a chave é dela).
- A fila só executa modelos que estão no `ai.models` da app (ou `*`).
- **Ação** de cada chamada (`acao`: julgar, escrever, vetorizar, diagnosticar, narrar, resumir, fazer_prova, jogar, dirigir,
  conversar, traduzir, classificar, analisar, pensar): enviada pela app, ou `ai.acoes` do manifesto, ou deduzida de
  categoria/título. Vai na tarefa e na auditoria (`kind = categoria:acao`) e dirige a animação do Agente da Fila no painel.
- **Guardião de memória** (`gateway/macmem.py`): antes de carregar modelo, olha a pressão do macOS e a memória livre
  de verdade; com pressão normal só carrega com pelo menos metade do modelo livre. Pressão crítica: ejeta modelos e
  avisa o grupo admin.
- **Reserva de memória** (`POST /v1/mem/lease {gb, label, ttl_s}` → `DELETE /v1/mem/lease/{id}`; no cliente
  `with gw.reserva_memoria(gb, label):`): trabalho pesado fora da fila (lip-sync, render). A fila termina a tarefa
  atual, não começa outra, ejeta os modelos e só carrega o que cabe até a reserva acabar (expira pelo ttl). Nasceu do
  travamento de 26/11/2026 (Wav2Lip 11 GB + phi4 9 GB).
- **Faxineiro do SSD** (`gateway/disco.py`, `POST /v1/disk/ensure {gb}`, `GET /v1/disk`): mantém 25 GB livres e abre
  espaço antes de downloads — caches, arquivo no Google Drive pelas regras `disk.archive` do manifesto, modelos parados
  há 14 dias e, como último recurso, **qualquer modelo** (Felipe, 02/12/2026: "espaço em disco SEMPRE… vamos sempre
  deletar e fazer o download"): do menos usado para o mais usado, os sem pin antes e os com pin por último; o Gateway
  baixa de novo sob demanda quando uma app pede. Nunca apaga: o carregado, o com tarefa na fila, o core, nem o usado
  nas últimas 2 h (`GATEWAY_DISK_RECENTE_H`). O vigia (5 min) pode apagar modelo sempre que estiver abaixo do alvo.
  Não arquiva pasta que já é link para o Drive. O download em andamento aparece em `GET /v1/ai/status` (`baixando`:
  modelo, %, GB) e no painel como o modelo **caindo de paraquedas** até a fila.

- **Reiniciar só ocioso**: `GET /v1/admin/ocioso` (admin) diz se há tarefa de IA, reserva de memória ou pedido de
  cards no Jira em andamento. Reiniciar no meio de um pedido de cards deixava só parte criada (KAN-220).
- **Jira sem duplicar**: antes de criar cada card, procura um igual (mesmo summary e parent, últimos 7 dias) e reusa a
  chave. Reenviar um pedido que caiu no meio é seguro.

## 6. Catálogo (OpenMetadata)

- Endpoints de alto nível: registrar app, tabelas, pipelines, linhagem; buscar; consultar linhagem.
- **Proxy controlado** `/v1/catalog/om/{path}` para quem já fala a API do OpenMetadata (o Falador): GET livre; escrita só em entidades cujo nome/FQN começa por um `om_prefixes` da app. Toda escrita é auditada. As credenciais do OpenMetadata saem do Falador.

## 7. Processos e painel

- Lista: jobs do launchd (`com.flose.*`, Ollama, OpenMetadata), processos com porta aberta, CPU/RAM, e a qual app pertencem.
- Ações por app: **desligar** (bootout do launchd + encerra processos), **ligar**, **reiniciar**, **bloquear** (revoga o token: a app continua rodando mas não usa IA nem WhatsApp).
- Botão geral **"Parar tudo"** (menos o próprio gateway, Postgres e OpenMetadata).
- Painel: um HTML, sem build, abas Apps · Processos · Fila · WhatsApp · Catálogo · Auditoria. Pede o `ADMIN_TOKEN` uma vez (guarda no navegador).

### 7.1 Ferramentas de operação (02/12/2026)

O Gateway faz sozinho o que antes era feito na mão:

- **Fila de saída do WhatsApp** (`gateway/whatsapp.py`, tabela `wa_outbox`): envio com `"fila": true` que não sai
  (WhatsApp fora, ou a ponte falhou de forma certa) volta `202 {"ok": true, "enfileirado": true, "envio_id"}` e o
  Gateway manda sozinho quando o WhatsApp volta (a cada 30 s). Mesmo `client_ref` não duplica. Timeout no envio
  vira `incerto` e nunca é repetido. Depois de 48 h sem sair vira `morto` com aviso no grupo admin. Antes de
  mandar arquivo, o Gateway lê o arquivo inteiro (arquivo só na nuvem do Drive fazia a ponte falhar com erro -11).
  Ver: `GET /v1/whatsapp/outbox` (admin).
- **Reinício ocioso** (`gateway/reinicio.py`): bloco `reinicio` no manifesto (label do launchd, URL que diz se está
  ociosa, pausar/retomar, saúde, prazo; só endereços locais). `POST /v1/apps/{app}/restart-idle` (admin) pausa,
  espera ociosa, faz `kickstart -k`, confere a saúde e retoma (sempre). Andamento: `GET /v1/apps/{app}/reinicio`.
  O próprio Gateway: `scripts/reiniciar_ocioso.py`.
- **Backup diário dos bancos** (`gateway/backup.py`): 03:30, `pg_dump -Fc` de cada banco (menos `*_test`) para
  `Meu Drive/Gateway-backups/postgres/AAAA-MM-DD/`, conferido com `pg_restore --list`; guarda 7 dias + 4 domingos.
  `GET /v1/admin/backup` (último resultado) · `POST /v1/admin/backup` (agora). Restaurar:
  `createdb novo && pg_restore -d novo <arquivo>.dump`. Desliga com `GATEWAY_BACKUP=0`.

## 8. Grupo admin

`whatsapp.admin_group` (kv). **Só problemas que pedem ação**, nunca confirmação do que você fez pelo painel:
app que caiu sozinha (parada pelo painel/CLI não conta), WhatsApp fora do ar por mais de 10 min (um aviso, na volta),
webhook que desistiu depois de todas as tentativas, fila de IA sem progresso há mais de 10 min, e alertas que as
próprias apps mandam com `admin-notice`. Avisos iguais: no máximo 1 a cada 10 min.

## 9. Migração do Falador (sem quebrar nada)

Tudo atrás de variável de ambiente no Falador — sem ela, comportamento atual.

| Peça | No Falador | Com `GATEWAY_URL` definido |
|---|---|---|
| Fila | `backend/ollama_queue.py` | `ollama_queue_manager` vira um proxy HTTP com a **mesma interface** (os 71 imports não mudam) |
| OpenMetadata | `OpenMetadataClient` fala com :8585 | fala com o proxy do gateway, com token |
| WhatsApp | ponte própria :3051 | o sidecar do gateway assume a :3051 (virada da sessão, ver §10) |

## 10. Fases

0. ✅ Inventário (feito: ver `docs/INVENTARIO_FALADOR.md`).
1. Núcleo + registro + auditoria + processos + painel. Testes.
2. Fila de IA no gateway; shim no Falador desligado por padrão; teste com uma chamada real ao Ollama.
3. Catálogo no gateway; shim do `OpenMetadataClient`.
4. Sidecar WhatsApp em porta de teste 3061 com sessão nova (QR); recebimento, webhooks, grupo admin.
5. Virada: Falador com `GATEWAY_URL`; sessão copiada; sidecar na 3051; supervisores antigos desligados. Rollback documentado.
6. Skill `gateway-app` para apps novas + Investigador cadastrado só com ela.


## Prova de código por qualidade (02/12/2026)

`gateway/provas_codigo.py`. Mede, pela fila (categoria `prova_codigo`, prioridade 5), o que cada modelo instalado de
código/texto com ficha liberada faz bem, em 6 qualidades com gabarito: `funcao`, `ler_saida`, `subprocess`,
`preparar`, `corrigir` e `json_plano`. O código gerado roda numa sandbox do macOS (`gateway/sandbox_prova.sb`: sem rede,
sem ler a pasta do usuário). Resultado na tabela `provas_codigo`. As apps montam esteiras com
`GET /v1/ai/provas-codigo/melhor?qualidade=x&entre=<modelos do manifesto>`. Rodar de novo:
`POST /v1/ai/provas-codigo/rodar {"todos": true}` (admin). Nunca baixa modelo; modelo novo segue o fluxo
ficha → prova → pin.
