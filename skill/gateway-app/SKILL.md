---
name: gateway-app
description: Use ao criar QUALQUER aplicação/projeto novo no Mac do Felipe, ou ao ligar um projeto existente ao Gateway (o hub em ~/Gateway). Garante que a app nasce catalogada (OpenMetadata), usa IA só pela fila do Gateway e se comunica por um grupo do WhatsApp. Também cobre: "registrar app no gateway", "usar a fila de IA", "mandar mensagem no WhatsApp", "receber mensagens do grupo", "webhook do gateway".
---

# App nova nasce ligada ao Gateway

O Gateway (`~/Gateway`, núcleo em `http://127.0.0.1:3050`, painel no mesmo endereço) é o coração dos projetos.
Toda app **precisa**:

1. **Ser catalogada** — ter `gateway.app.json` e estar registrada (`~/Gateway/scripts/gw register`). Sem registro não há token.
2. **Usar IA só pela fila** — Ollama nunca é chamado direto (`localhost:11434` é proibido no código da app).
   Provedor externo (Gemini, Claude, OpenAI…) só com licença: `gw.external(provider, model)` antes de chamar e `report()` depois.
3. **Comunicar por um grupo do WhatsApp** — o grupo da app vai no manifesto; avisos que pedem atenção humana vão para o grupo admin com `gw.admin_notice()`.

Se algum desses pontos não se aplica, pergunte ao Felipe antes de abrir exceção — não pule em silêncio.

## Passo a passo

1. **Confira o Gateway**: `curl -s http://127.0.0.1:3050/health`. Se não responder, avise (o launchd `com.flose.gateway` deveria mantê-lo de pé) e não continue até ele estar no ar.
2. **Manifesto**: copie `templates/gateway.app.json` para a raiz da app e preencha:
   - `name` (minúsculas, `a-z0-9_-`), `description` (vira a descrição no catálogo), `owner`, `repo_path`.
   - `processes`: o `label` do launchd da app (use `templates/launchd.plist`) e a porta. É isso que permite ligar/desligar a app pelo painel.
   - `ai.providers` e `ai.models`: só o que a app realmente usa. `ai.priority` 0 (crítico) a 5 (fundo); apps novas começam em 4.
   - `whatsapp.group`: JID do grupo. Para descobrir pelo link de convite: `~/Gateway/scripts/gw invite-info <link>`.
     Se a app precisa **receber** mensagens, preencha `whatsapp.webhook` (`http://127.0.0.1:<porta>/webhook/gateway`).
     `file_roots`: só as pastas de onde a app envia arquivos.
   - `catalog.pipelines` (o que a app faz, em etapas) e `catalog.tables` se tiver banco.
3. **Registre**: `~/Gateway/scripts/gw register <caminho>/gateway.app.json`. O token aparece **uma vez**: grave em `<app>/.env` como `GATEWAY_TOKEN=...` (e `GATEWAY_URL=http://127.0.0.1:3050`). Garanta `.env` no `.gitignore`. Nunca escreva o token em código, README ou mensagem.
4. **Cliente**: copie `~/Gateway/clients/python/gateway_client.py` para a app (Python). Para outras linguagens, a API está em `~/Gateway/GATEWAY.md` e em `http://127.0.0.1:3050/docs`.
5. **Webhook** (se recebe mensagens): parta de `templates/webhook_fastapi.py`. Sempre valide `X-Gateway-Signature` e deduplique por `X-Gateway-Event-Id`. Responda 2xx rápido e processe em segundo plano (5xx/timeout faz o Gateway reenviar; 4xx descarta).
6. **Processo**: crie o plist a partir de `templates/launchd.plist` em `~/Library/LaunchAgents/com.flose.<app>.plist` e use o mesmo label no manifesto. Não crie supervisores próprios que matam/religam outros processos.
7. **Verifique** (o trabalho só termina aqui):
   - `~/Gateway/scripts/gw status` mostra a app, rodando e com catálogo ok;
   - uma chamada real `gw.generate(...)` (ou `embed`) volta com sucesso;
   - `gw.send_text("✅ <app> no ar")` chega no grupo da app;
   - se tem webhook: mande uma mensagem no grupo e confira o log da app.

## Regras do código da app

- IA: `Gateway().generate / chat / embed`. Nunca `ollama.Client`, `requests.post("http://localhost:11434…")`, `langchain_ollama` direto. Para LangChain/Chroma, escreva um adaptador fino que chama `gw.embed`.
- Prompts e respostas não vão para logs de auditoria do Gateway (ele só guarda metadados); a app também não deve logar conteúdo sensível.
- Use `client_ref` (id seu, estável) em envios e chamadas que não podem duplicar: repetir em 24 h devolve o resultado anterior.
- Se o Gateway responder 403 "bloqueada", a app foi bloqueada no painel: pare de tentar e registre no log.
- Mudou o que a app usa (novo modelo, novo grupo, novo processo)? Atualize o `gateway.app.json` e rode `gw register` de novo (o token continua o mesmo).

## Referência rápida da API (Bearer GATEWAY_TOKEN)

| O quê | Rota |
|---|---|
| Gerar / chat / embeddings | `POST /v1/ai/generate` · `/v1/ai/chat` · `/v1/ai/embed` (`wait:false` devolve `task_id`; consulte `GET /v1/ai/tasks/{id}`) |
| IA externa | `POST /v1/ai/permit` → `POST /v1/ai/usage` |
| Proteger modelo contra exclusão | `POST /v1/ai/pins {model, reason}` |
| WhatsApp | `POST /v1/whatsapp/send-text` · `send-video` · `send-document` · `media/download` · `admin-notice` |
| Catálogo | `POST /v1/catalog/tables` · `/v1/catalog/lineage` · `GET /v1/catalog/search` · proxy `/v1/catalog/om/...` |
| Eu mesmo | `GET /v1/me` · `GET /v1/audit` (só os eventos da app) |
