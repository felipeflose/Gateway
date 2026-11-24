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
│ registro de apps · tokens · ACL · auditoria única (SQLite gateway.db)              │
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

`gw register <manifesto>` → valida, grava no registro, cria no OpenMetadata o *PipelineService* `gw_<app>` com os pipelines declarados, emite o token (mostrado uma vez; só o hash fica no banco) e avisa no grupo admin.

## 4. Decisões que corrigem a spec anterior

- **Conteúdo**: a auditoria nunca guarda texto/mídia/token. A fila de webhooks guarda o corpo **só até entregar** (ou 7 dias depois de `dead`); depois apaga. O cache de mídia recebida (chaves para baixar) dura 24 h.
- **Reconexão**: o sidecar só repassa `messages.upsert` do tipo `notify` e deduplica por `message_id` (persistido).
- **Ids enviados** pelo próprio gateway ficam no SQLite (não só em memória) para ignorar o eco.
- **LID x número**: `self` casa com o JID de telefone e com o LID da conta.
- **Destino padrão** do cliente fica no banco, não em arquivo de config.
- **Limite global** de envio no WhatsApp (além do limite por app), contra ban.
- **QR** só aparece com token admin; `/status` sem token devolve o resto do JSON de hoje.
- `file_roots` checado com `realpath`; tokens comparados em tempo constante (hash SHA-256).
- **Idempotência**: `client_ref` em envios e em chamadas de IA; repetir em 24 h devolve o resultado anterior.
- **Rollback da sessão**: depois que o gateway usou a sessão, o rollback copia de volta a pasta **do gateway** (as chaves mudam).

## 5. Fila de IA

- Um worker, heap por `(prioridade, sequência)`. Prioridade = a do manifesto, ajustada por categoria (o mapa do Falador vira configuração: `copa_juizes` 0, `videos` 1 … `general` 5).
- Mantém do Falador: teto de 12 GB / lista de modelos pesados bloqueados, ajuste de `num_ctx` por degraus, pausa (com fechar Ollama), congelar VRAM, ejetar modelo, cancelar, mudar prioridade, histórico e métricas por modelo, embeddings em lote.
- **Pins**: uma app pode marcar modelos como protegidos (ex.: júri residente do Falador) — `POST /v1/ai/pins`. Substitui os `import` diretos do Falador dentro da fila.
- **Provedor externo**: `/v1/ai/permit` aplica limite por app e devolve `permit_id`; `/v1/ai/usage` registra tokens/custo. A chamada ao Gemini continua na app (a chave é dela).
- A fila só executa modelos que estão no `ai.models` da app (ou `*`).

## 6. Catálogo (OpenMetadata)

- Endpoints de alto nível: registrar app, tabelas, pipelines, linhagem; buscar; consultar linhagem.
- **Proxy controlado** `/v1/catalog/om/{path}` para quem já fala a API do OpenMetadata (o Falador): GET livre; escrita só em entidades cujo nome/FQN começa por um `om_prefixes` da app. Toda escrita é auditada. As credenciais do OpenMetadata saem do Falador.

## 7. Processos e painel

- Lista: jobs do launchd (`com.flose.*`, Ollama, OpenMetadata), processos com porta aberta, CPU/RAM, e a qual app pertencem.
- Ações por app: **desligar** (bootout do launchd + encerra processos), **ligar**, **reiniciar**, **bloquear** (revoga o token: a app continua rodando mas não usa IA nem WhatsApp).
- Botão geral **"Parar tudo"** (menos o próprio gateway, Postgres e OpenMetadata).
- Painel: um HTML, sem build, abas Apps · Processos · Fila · WhatsApp · Catálogo · Auditoria. Pede o `ADMIN_TOKEN` uma vez (guarda no navegador).

## 8. Grupo admin

`whatsapp.admin_group` na config. O núcleo manda para lá: app registrada/bloqueada/desligada, sessão do WhatsApp perdida/voltou, webhook morto, fila parada há mais de 10 min, processo de app caiu. Criação: `POST /v1/whatsapp/admin-group` (cria o grupo só com você, grava o JID). Exige sessão conectada.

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
