# Gateway WhatsApp — um número, vários projetos, 100% auditado

> Spec para o Claude Code implementar num projeto novo. Execute fase por fase e **pare no fim de cada fase** para eu validar antes de seguir.
> Objetivo: tirar a ponte do WhatsApp de dentro do Falador e transformá-la num serviço próprio, padrão, que o Falador, o Investigador e qualquer projeto futuro usam do mesmo jeito.

---

## 1. Por que separar

Hoje a ponte vive em `Falador/backend/whatsapp_bridge.mjs` (Node + Baileys, porta 3051):

- só **envia** (vídeo, texto, documento); o Investigador precisa **receber** mensagens do grupo;
- o WhatsApp aceita **um socket por aparelho vinculado**: duas pontes com a mesma sessão se derrubam (erro "conexão substituída"). Então ou é uma ponte só, ou cada projeto escaneia um QR novo;
- não existe controle de quem manda o quê para onde, nem registro do que entrou e saiu.

Com o gateway:

- **um processo**, **uma sessão**, o mesmo número que o Falador já usa (a autorização atual é reaproveitada);
- cada projeto é um **cliente** com token próprio e permissões declaradas (de quais grupos recebe, para quais pode enviar);
- **todo evento** (recebido, repassado, enviado, negado, falhou) vai para uma trilha de auditoria;
- o Falador não muda nada além de, no máximo, uma linha do `.env`.

---

## 2. Arquitetura

```
                       ┌─────────────────────────────── Gateway WhatsApp (porta 3051) ─┐
[WhatsApp] <─socket─>  │ Baileys ── roteador ── ACL por cliente ── auditoria (SQLite)  │
                       │              │                                               │
                       │              ├── webhook assinado ──> Investigador :8000    │
                       │              └── webhook assinado ──> (futuros clientes)    │
                       │  API HTTP (Bearer token) <── Falador / Investigador          │
                       │  Painel: QR, grupos, clientes, auditoria                      │
                       └───────────────────────────────────────────────────────────────┘
```

| Peça | Tecnologia | Observação |
|---|---|---|
| Socket WhatsApp | Node 22 + `@whiskeysockets/baileys` (mesma versão do Falador: `7.0.0-rc14`) | Não trocar de biblioteca na migração; atualizar depois, separado |
| API | `node:http` (como hoje) ou Fastify | Escutar só em `127.0.0.1` |
| Config de clientes | `config/clients.json` (fora do git: tokens) + `config/clients.example.json` | Recarregar sem reiniciar (SIGHUP ou `POST /admin/reload`) |
| Auditoria + fila de webhooks | SQLite (`better-sqlite3`) em `data/gateway.db` | WAL ligado |
| Supervisão | `launchd` (`com.flose.gateway-whatsapp.plist`) | **Único** dono do processo (ver Fase 4) |

---

## 3. Decisões

- **Porta 3051 e endpoints atuais mantidos.** `/status`, `/groups`, `/send-text`, `/send-video`, `/send-document` aceitam exatamente o mesmo JSON de hoje. Assim os supervisores do Falador que checam `http://127.0.0.1:3051/status` continuam vendo "ok" e o `backend/whatsapp_client.py` funciona sem mudança.
- **Número**: o mesmo do Falador (pessoal). Consequência: as mensagens que **você** manda chegam com `fromMe=true`. O gateway **não** pode filtrar por `fromMe`; ele ignora só as mensagens que ele mesmo enviou (guarda os ids enviados).
- **Sessão**: na virada (Fase 4) a pasta `Falador/data/whatsapp_auth/` é **copiada** para o gateway com a ponte antiga parada. Plano B se der problema: escanear um QR novo (vira outro aparelho vinculado, sem afetar nada).
- **Sem conteúdo na auditoria.** Registra metadados (quem, qual chat, id, tipo, tamanho, resultado), nunca o texto ou a mídia.
- **Arquivos locais**: `/send-video` e `/send-document` recebem um caminho no disco. Cada cliente tem `file_roots` permitidos; caminho fora deles → 403. Sem isso, qualquer cliente poderia mandar qualquer arquivo do Mac para o WhatsApp.

---

## 4. Estrutura de pastas

```
gateway-whatsapp/
├── package.json
├── .env.example
├── .gitignore                  # .env, data/, config/clients.json, logs/, node_modules/
├── README.md
├── config/
│   ├── clients.example.json
│   └── clients.json            # NÃO versionar (tem tokens)
├── data/
│   ├── whatsapp_auth/          # sessão Baileys (NÃO versionar)
│   ├── media/                  # mídia recebida baixada (plano B do Investigador)
│   └── gateway.db              # auditoria + fila de webhooks
├── launchd/
│   └── com.flose.gateway-whatsapp.plist
├── scripts/
│   ├── start.sh / stop.sh
│   ├── list_groups.sh
│   ├── group_from_invite.sh    # link chat.whatsapp.com -> JID
│   ├── new_client_token.sh
│   └── backup_session.sh
├── src/
│   ├── main.mjs                # sobe HTTP + socket
│   ├── config.mjs              # .env + clients.json
│   ├── whatsapp.mjs            # socket, reconexão, envio, download de mídia
│   ├── router.mjs              # mensagem recebida -> quais clientes recebem
│   ├── webhooks.mjs            # entrega assinada com retry e fila persistente
│   ├── auth.mjs                # Bearer token -> cliente; ACL de chats e de arquivos
│   ├── audit.mjs               # grava e consulta eventos
│   ├── http/                   # rotas (compat + v1 + admin + painel)
│   └── panel.html
└── test/
    ├── auth.test.mjs
    ├── router.test.mjs
    ├── webhooks.test.mjs
    └── fixtures/               # mensagens Baileys de exemplo (anonimizadas)
```

---

## 5. Configuração

### `.env.example`

```env
GATEWAY_HOST=127.0.0.1
GATEWAY_PORT=3051
DATA_DIR=./data
ADMIN_TOKEN=troque-por-um-token-forte      # painel e rotas /admin
LEGACY_CLIENT=falador                      # pedidos SEM token viram este cliente (só durante a transição)
AUDIT_RETENTION_DAYS=90
WEBHOOK_MAX_ATTEMPTS=8                     # backoff exponencial: 2s, 4s, 8s... até ~8 min
MEDIA_MAX_MB=200
LOG_LEVEL=info
```

### `config/clients.example.json`

```json
{
  "falador": {
    "token": "gerado-por-new_client_token.sh",
    "send_to": ["self", "120363416864373834@g.us"],
    "receive_from": [],
    "file_roots": ["/Users/felipeflose/Falador/data"],
    "webhook": null,
    "rate_limit_per_min": 30
  },
  "investigador": {
    "token": "gerado-por-new_client_token.sh",
    "send_to": ["<JID do grupo do Investigador>@g.us"],
    "receive_from": ["<JID do grupo do Investigador>@g.us"],
    "file_roots": ["/Users/felipeflose/Investigador/data"],
    "webhook": {
      "url": "http://127.0.0.1:8000/webhook/inbound",
      "secret": "segredo-para-assinar-o-corpo"
    },
    "rate_limit_per_min": 20
  }
}
```

- `"self"` = o próprio número conectado (a conversa "Você").
- Um chat pode estar no `receive_from` de mais de um cliente: cada um recebe sua cópia.
- Para descobrir o JID do grupo do Investigador: `scripts/group_from_invite.sh https://chat.whatsapp.com/EEEVLIaxPHUBODwKJff3qE`.

---

## 6. API

### Autenticação

`Authorization: Bearer <token do cliente>`. Sem token → só aceito se `LEGACY_CLIENT` estiver definido (transição do Falador); depois da Fase 5 vira 401.

### Rotas compatíveis (mesmo contrato da ponte atual)

| Método | Rota | Corpo | Observação |
|---|---|---|---|
| GET | `/status` | — | Mesmo JSON de hoje (`connected`, `status`, `self_jid`, `user_name`, `default_target`, `qr_available`, `qr_data_url`, `last_error`). Sem token também, porque os supervisores do Falador chamam sem token |
| GET | `/groups` | — | Só grupos onde o cliente tem `send_to` ou `receive_from` (admin vê todos) |
| POST | `/send-text` | `{to?, text, quoted_id?}` | `to` vazio = destino padrão do cliente. **Novo:** `quoted_id` cita uma mensagem recebida |
| POST | `/send-video` | `{video_path, caption?, to?, width?, height?, as_document?}` | Mesma regra de >62 MB virar documento |
| POST | `/send-document` | `{file_path, caption?, filename?, mimetype?, to?}` | |
| POST | `/set-target` | `{jid, name}` | Mantida para o painel do Falador; grava o destino padrão **do cliente** em `clients.json`, não mais no `.env` do Falador |

Toda rota de envio: confere `to` contra `send_to`, confere o caminho contra `file_roots`, aplica o limite por minuto, grava na auditoria e devolve `{ok, message_id, to}`.

### Rotas novas

| Método | Rota | Para quê |
|---|---|---|
| POST | `/v1/media/download` | `{message_id}` → baixa a mídia de uma mensagem recebida que o cliente tem direito de ver; salva em `data/media/<cliente>/` e devolve `{path, mimetype, size_mb}` |
| GET | `/v1/invite-info?invite=<código ou link>` | JID e nome de um grupo pelo convite, sem entrar (admin) |
| POST | `/v1/join-group` | `{invite}` entra no grupo (admin) |
| GET | `/v1/audit?client=&chat=&since=&limit=` | Consulta a trilha (admin vê tudo; cliente vê só a própria) |
| POST | `/admin/reload` | Relê `clients.json` |
| GET | `/` | Painel (pede `ADMIN_TOKEN`): QR, status, grupos com quem recebe/envia, clientes, últimos 100 eventos, fila de webhooks pendentes |

### Webhook de saída (mensagem recebida → cliente)

`POST <webhook.url>` com:

```json
{
  "event_id": "uuid",
  "event": "message.received",
  "client": "investigador",
  "received_at": "2026-11-24T21:00:00Z",
  "data": {
    "key": { "id": "...", "remoteJid": "...@g.us", "fromMe": true, "participant": "...", "participantAlt": "..." },
    "pushName": "...",
    "messageTimestamp": 1764000000,
    "message": { "...objeto Baileys como veio..." }
  }
}
```

- Cabeçalho `X-Gateway-Signature: sha256=<HMAC do corpo com webhook.secret>` e `X-Gateway-Event-Id`. O cliente valida a assinatura e usa o `event_id` para não processar duas vezes.
- Resposta 2xx = entregue. 4xx (exceto 429) = descartado e auditado. 5xx/429/timeout = volta para a fila com backoff até `WEBHOOK_MAX_ATTEMPTS`; depois disso fica como `dead` e aparece no painel com botão de reenviar.
- A fila fica no SQLite: se o gateway ou o cliente reiniciar, nada se perde.
- Mensagens de `ephemeralMessage` / `viewOnceMessageV2` / `documentWithCaptionMessage` são desembrulhadas antes de repassar.

---

## 7. Auditoria (governança)

Tabela `audit_events`:

| Coluna | Exemplo |
|---|---|
| `ts` | 2026-11-24T21:00:00.123Z |
| `direction` | `in` / `out` / `admin` |
| `client` | `investigador` |
| `action` | `received`, `forwarded`, `webhook_failed`, `webhook_dead`, `sent`, `denied_chat`, `denied_file`, `rate_limited`, `media_downloaded`, `joined_group`, `session_connected`, `session_lost` |
| `chat_jid` | `1203...@g.us` |
| `message_id` | id do WhatsApp |
| `msg_type` | `text`, `video`, `document`, ... |
| `bytes` | tamanho da mídia, se houver |
| `status` / `error` | `ok` / mensagem de erro curta |
| `latency_ms` | |

Regras:
- **Nunca** gravar texto, legenda, mídia, tokens ou segredos.
- Mensagens de chats que **nenhum** cliente recebe não são repassadas nem gravadas individualmente; só um contador diário por chat (para eu saber que existem, sem guardar nada delas).
- Limpeza automática após `AUDIT_RETENTION_DAYS`.
- Log do processo em JSON, uma linha por evento, com o mesmo `event_id`.

---

## 8. Fases de implementação

### Fase 0 — Inventário e backup (sem mexer em nada que roda)

1. Listar no Falador tudo que **liga ou mata** a ponte atual (vai ser desligado na Fase 4):
   - `backend/main.py` → `bg_whatsapp_supervisor()` (sobe `backend/whatsapp_bridge.mjs` se a 3051 não responder);
   - `scripts/auto_heal_sentinel.py` → `fix_whatsapp_bridge()` (faz `pkill` e sobe de novo);
   - `scripts/com.flose.falador-whatsapp.plist` (launchd, `KeepAlive`);
   - `start_jarvis.sh` (linhas 41–43).
2. Listar quem **chama** a ponte: `backend/whatsapp_client.py`, `config.py`, `backend/main.py` (`/api/whatsapp/status` e redirect `/whatsapp`), `core/staff_agents.py`, `core/openmetadata_governance.py` (descrição da linhagem).
3. `scripts/backup_session.sh`: copia `Falador/data/whatsapp_auth/` para um `.tar.gz` com data. Rodar uma vez agora.

**Checkpoint 0**: lista revisada por mim + backup gerado. Pare aqui.

### Fase 1 — Gateway só de envio, compatível, em porta de teste

1. Implementar `whatsapp.mjs`, rotas compatíveis, `auth.mjs` (tokens + `LEGACY_CLIENT`), ACL de chats e de arquivos, limite por minuto.
2. Rodar em **porta de teste (3061)** com **sessão nova** (QR novo no meu número = outro aparelho vinculado; não conflita com o Falador).
3. Testes: ACL (chat negado, arquivo fora de `file_roots`, token inválido, legado sem token), `/status` igual ao de hoje.

**Checkpoint 1**: envio texto e vídeo pelo gateway de teste com o token do Falador; envio para chat fora do `send_to` dá 403. Pare aqui.

### Fase 2 — Recebimento + webhooks

1. `router.mjs`: mensagem nova → clientes cujo `receive_from` contém o chat; ignorar ids enviados pelo próprio gateway; desembrulhar tipos de mensagem.
2. `webhooks.mjs`: assinatura HMAC, fila persistente, backoff, `dead`.
3. `/v1/media/download`, `quoted_id` no `/send-text`, `/v1/invite-info`, `/v1/join-group`.
4. Descobrir o JID do grupo do Investigador pelo link e preencher `clients.json`.
5. Testes: roteamento para 0/1/2 clientes, mensagem própria ignorada, webhook 500 → retry, 400 → descarta, assinatura correta.

**Checkpoint 2**: mando uma mensagem no grupo do Investigador e um receptor de teste (`scripts/fake_client.mjs` que só loga) recebe o webhook assinado. Derrubo o receptor, mando de novo, subo ele: a mensagem chega. Pare aqui.

### Fase 3 — Auditoria e painel

1. `audit.mjs` + tabela + retenção + contador diário dos chats não roteados.
2. Painel com `ADMIN_TOKEN`: QR, status, grupos (quem recebe/envia), clientes, últimos eventos, fila de webhooks com reenviar.
3. `/v1/audit`.

**Checkpoint 3**: vejo no painel cada envio e recebimento das fases anteriores, sem nenhum texto de mensagem gravado (conferir com `sqlite3 data/gateway.db "select * from audit_events"`). Pare aqui.

### Fase 4 — Virada do Falador (janela curta, entre vídeos)

Pré-requisito: nenhum vídeo sendo entregue (usar a mesma janela do script de deploy do Falador).

1. No Falador, em commit separado:
   - remover `bg_whatsapp_supervisor()` do `backend/main.py` (ou trocar por só checar `/status` e logar, sem subir processo);
   - em `auto_heal_sentinel.py`, `fix_whatsapp_bridge()` passa a só reportar (ou chamar `launchctl kickstart` do gateway), nunca subir a ponte antiga;
   - descarregar e remover o plist `com.flose.falador-whatsapp`;
   - tirar as linhas da ponte do `start_jarvis.sh`;
   - `/api/whatsapp/status` e o redirect `/whatsapp` continuam apontando para 3051 (agora o gateway);
   - `.env` do Falador: `WHATSAPP_BRIDGE_TOKEN=<token do falador>` e o `whatsapp_client.py` passa a mandar o header (opcional nesta fase por causa do `LEGACY_CLIENT`).
2. Parar a ponte antiga e confirmar que ninguém a sobe de novo (esperar 60 s e checar `pgrep -f backend/whatsapp_bridge.mjs`).
3. Parar o gateway de teste, apagar a sessão de teste, **copiar** `Falador/data/whatsapp_auth/` para `gateway-whatsapp/data/whatsapp_auth/`, mudar a porta para **3051**, carregar o plist do gateway.
4. Verificar: `/status` conectado sem pedir QR; Falador envia um texto de teste para o grupo dele; mensagem no grupo do Investigador chega no receptor de teste.
5. **Rollback** (se o passo 4 falhar em até 5 min): descarregar o plist do gateway, recarregar o plist antigo do Falador (a pasta de sessão original não foi tocada), reverter o commit.
6. Remover a sessão de teste do celular (WhatsApp → Aparelhos conectados) para não deixar aparelho sobrando.

**Checkpoint 4**: Falador entrega o próximo vídeo pelo gateway e a entrega aparece na auditoria. Pare aqui.

### Fase 5 — Limpeza e padrão para novos clientes

1. Falador mandando token → desligar `LEGACY_CLIENT` (pedido sem token vira 401).
2. Apagar `backend/whatsapp_bridge.mjs` e a pasta `data/whatsapp_auth/` do Falador (depois de 7 dias funcionando; o backup da Fase 0 fica).
3. README com: como cadastrar um cliente novo (`new_client_token.sh` + bloco no `clients.json` + `/admin/reload`), como validar a assinatura do webhook (exemplo em Python para FastAPI), como trocar o número, como restaurar a sessão do backup.
4. Cliente Python mínimo (`clients/python/gateway_client.py`, ~80 linhas) para o Falador e o Investigador usarem o mesmo código.
5. `backup_session.sh` diário via launchd.

**Checkpoint 5**: cadastro o Investigador seguindo só o README. Pare aqui.

---

## 9. Requisitos não funcionais

- **Um só dono do processo**: só o launchd do gateway sobe o gateway. Nenhum outro projeto inicia, mata ou reinicia a ponte.
- **Só local**: escuta em `127.0.0.1`. Nada de expor a porta.
- **Idempotência**: envio com `client_ref` opcional (id do cliente); repetir o mesmo `client_ref` em 24 h devolve o resultado anterior sem reenviar (protege o caso "timeout mas foi entregue" que o Falador já trata com `WhatsAppDeliveryUncertain`).
- **Reconexão**: mesma lógica de hoje (reconectar em 4 s; `loggedOut` → limpar sessão e mostrar QR), mais um evento `session_lost` na auditoria e um aviso no painel.
- **Testes**: `node --test` para auth, router, webhooks e compatibilidade das rotas antigas.

---

## 10. Riscos

- **Ban do número**: Baileys é não oficial e o número é o pessoal. Manter volume baixo; nunca mandar para quem não está nos grupos configurados.
- **Duas pontes com a mesma sessão** derrubam uma à outra: por isso a Fase 4 desliga **todos** os que sobem a ponte antiga antes de copiar a sessão.
- **Sessão corrompida na cópia**: copiar com a ponte antiga parada; manter o original intacto até a Fase 5; plano B é QR novo.
- **Atualização do Baileys** quebra com frequência: fixar versão; atualizar em mudança separada, testando na porta de teste com sessão de teste.

---

## 11. Depois do gateway: os próximos serviços compartilhados

O mesmo padrão (processo próprio, API local com token por cliente, auditoria) serve para as outras duas peças que hoje estão dentro do Falador. Fazer **uma de cada vez**, cada uma no seu projeto, só depois do gateway estável.

| Peça | Hoje no Falador | Acoplamento medido | Como separar |
|---|---|---|---|
| **Governança / OpenMetadata** | `core/openmetadata_governance.py` (~1.600 linhas) | 10 arquivos importam direto | Serviço que guarda catálogo, linhagem e pendências; os projetos registram suas tabelas e pipelines por API. Começar só com leitura (o Falador continua dono das tabelas dele) |
| **Fila de IA (Ollama)** | `backend/ollama_queue.py` (~2.000 linhas) | 59 arquivos importam direto, incluindo os embeddings do RAG | Maior risco: mexe na geração de vídeos e na Copa. Primeiro criar a API HTTP da fila **dentro** do Falador e migrar os chamadores aos poucos; só depois mover o processo. O Investigador usa Gemini, então não depende dela agora |

Com os três separados, cada projeto (Falador, Investigador, próximos) só fala com serviços padrão por HTTP, e cada serviço tem sua própria trilha de auditoria.

---

## 12. Definição de pronto

- [ ] Um só processo dono da sessão do WhatsApp, supervisionado pelo launchd.
- [ ] Falador envia vídeo, texto e documento pelo gateway sem mudança de comportamento.
- [ ] Investigador recebe as mensagens do grupo dele por webhook assinado e responde citando a mensagem.
- [ ] Envio para chat fora da permissão ou arquivo fora de `file_roots` é negado e auditado.
- [ ] Toda entrada e saída aparece na auditoria, sem conteúdo de mensagem.
- [ ] Webhook que falha é reentregue sozinho quando o cliente volta.
- [ ] Cliente novo cadastrado seguindo só o README.
- [ ] Testes passando.
