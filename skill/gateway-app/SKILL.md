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
3. **Não travar o Mac nem encher o SSD** — trabalho pesado fora da fila (torch/MPS, lip-sync, render, Chrome headless) roda dentro de `with gw.reserva_memoria(gb, "label"):`; mídia pesada fora do git mora no Google Drive (`Meu Drive/<App>-dados`), nunca bancos. Detalhes na skill `projeto-novo`, "Recursos do Mac".
4. **Dados no PostgreSQL do Mac** — banco próprio `<app>_db` em `localhost:5432` (crie com `~/Gateway/scripts/gw db-create <app>`, `DATABASE_URL` no `.env`, `"database": {"name": "<app>_db"}` no manifesto). Pool com teto de 5 conexões (o PostgreSQL tem 100 para todas as apps). Nada de SQLite ou JSON de estado. Detalhes na skill `projeto-novo`, passo 2.5. Toda tabela com chave primária e FOREIGN KEY para o pai (lista de ligações da app, ex. `app/ligacoes.py`); o agente de banco do Gateway audita todo dia e ensaia mudança numa cópia: `~/Gateway/scripts/gw db-auditar <app>_db`, `db-ensaio`, `db-diagrama`.
4. **Comunicar por um grupo do WhatsApp** — o grupo da app vai no manifesto; só problemas que pedem ação humana vão para o grupo admin com `gw.admin_notice()` (nada de "iniciou", "terminou" ou relatório: isso vai no grupo da app).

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
   - `database` (`{"name": "<app>_db"}`, ou `false` se não guarda dados), `catalog.pipelines` (o que a app faz, em etapas) e `catalog.tables` (as tabelas do banco).
3. **Registre**: `~/Gateway/scripts/gw register <caminho>/gateway.app.json`. O token aparece **uma vez**: grave em `<app>/.env` como `GATEWAY_TOKEN=...` (e `GATEWAY_URL=http://127.0.0.1:3050`). Garanta `.env` no `.gitignore`. Nunca escreva o token em código, README ou mensagem.
4. **Cliente**: copie `~/Gateway/clients/python/gateway_client.py` para a app (Python). Para outras linguagens, a API está em `~/Gateway/GATEWAY.md` e em `http://127.0.0.1:3050/docs`.
5. **Webhook** (se recebe mensagens): parta de `templates/webhook_fastapi.py`. Sempre valide `X-Gateway-Signature` e deduplique por `X-Gateway-Event-Id`. Responda 2xx rápido e processe em segundo plano (5xx/timeout faz o Gateway reenviar; 4xx descarta).
6. **Processo**: crie o plist a partir de `templates/launchd.plist` em `~/Library/LaunchAgents/com.flose.<app>.plist` e use o mesmo label no manifesto. Não crie supervisores próprios que matam/religam outros processos.
7. **Verifique** (o trabalho só termina aqui):
   - `~/Gateway/scripts/gw status` mostra a app, rodando e com catálogo ok;
   - uma chamada real `gw.generate(...)` (ou `embed`) volta com sucesso;
   - `gw.send_text("✅ <app> no ar")` chega no grupo da app;
   - se tem webhook: mande uma mensagem no grupo e confira o log da app.

## Jira pelo Gateway

App que registra coisas no Jira **não** guarda credencial: declara no manifesto
`"jira": {"project": "KAN", "parents": ["KAN-24"], "create_epics": true, "max_cards": 40}` e chama
`gw.jira_create(cards, client_ref=...)`. Card: `{"ref": "E1"|None, "tipo": "Epic"|"Tarefa"|"Bug", "summary",
"description", "parent": "KAN-24"|"{E1}"|None, "labels"}` — `{E1}` vira a chave do card de ref E1 criado antes.
O Gateway cria via Claude Code + conector Atlassian (assinatura claude.ai, `GATEWAY_JIRA_VIA=claude`) ou token,
audita (`module=jira`) e devolve `{"chaves": [...]}`. 503 = Jira desligado no Gateway: guarde e reenvie depois.

## Regras do código da app

- IA: `Gateway().generate / chat / embed`. Nunca `ollama.Client`, `requests.post("http://localhost:11434…")`, `langchain_ollama` direto. Para LangChain/Chroma, escreva um adaptador fino que chama `gw.embed`.
- Prompts e respostas não vão para logs de auditoria do Gateway (ele só guarda metadados); a app também não deve logar conteúdo sensível.
- Use `client_ref` (id seu, estável) em envios e chamadas que não podem duplicar: repetir em 24 h devolve o resultado anterior.
- Trabalho pesado fora da fila sempre em `gw.reserva_memoria(...)`; antes de gravar/baixar muito, `gw.garantir_disco(gb)`. Arquivos pesados soltos: regra `disk.archive` no manifesto (nunca uma pasta que já é link para o Drive).
- Antes de apagar arquivo depois de copiar: compare `realpath` da origem e do destino, não só o tamanho.
- Se o Gateway responder 403 "bloqueada", a app foi bloqueada no painel: pare de tentar e registre no log.
- **Modelo novo nunca entra por fora** (lição de 01/12/2026: baixei `qwen2.5-coder` com `ollama pull` direto). O caminho:
  1. **Necessidade da app**: o cargo (ex.: "escrever experimento"), o tipo (texto/código/visão), a RAM que cabe e o que
     precisa (JSON, contexto);
  2. **Candidatos compatíveis** = fichas técnicas **liberadas** do Gateway (`GET /v1/ai/fichas?aptidao=liberado&tipo=…
     &max_ram_gb=…`). Modelo sem ficha → o Gateway mede (`POST /v1/ai/fichas/medir`, admin) antes de qualquer app usar;
  3. **Prova de cargo da app** (a "Copa" dela) com gabarito, nada de modelo corrigindo modelo (ex.: Falador `core/copa.py`,
     Investigador `scripts/copa_experimento.py`);
  3b. Para **código**, o Gateway já mede cada modelo por qualidade (`/v1/ai/provas-codigo`): a app pode montar uma
     **esteira** chamando, em cada etapa, o melhor naquela qualidade (`/melhor?qualidade=…&entre=<seus ai.models>`);
  4. Vencedor: declarado em `ai.models` do manifesto + `gw register` + **pin** (`POST /v1/ai/pins`). Sem pin, a limpeza
     do Gateway pode apagar o modelo.
- Mudou o que a app usa (novo modelo, novo grupo, novo processo)? Atualize o `gateway.app.json` e rode `gw register` de novo (o token continua o mesmo).

## Código nasce na esteira SDLC (Felipe, 10/12/2026: "manda todo mundo usar a esteira")

Em qualquer projeto ligado ao Gateway (Gateway, Falador, Investigador, obsidian-graph e os que nascerem), o Claude não
escreve código de produção. Código novo nasce dos modelos locais, pela esteira:

1. O Claude escreve a spec e os testes com a skill `spec-sdlc` (molde único do card). O que dá para testar do
   NÃO FAÇA vai no Aceite: o teste é o portão, o tech lead (modelo) não pega tudo.
2. Card no Jira, filho do épico da app, com as labels `sdlc`, `<app>` e `pronto-para-ia`. O worker do Gateway pega,
   os modelos locais escrevem pela fila, rodam os testes, o tech lead revisa e o Felipe aplica na aba Esteira SDLC.
3. Falhou: o defeito é da spec. Conserte a spec ou o teste e mande de novo; não escreva o código à mão.
4. A app precisa do campo `sdlc` no manifesto (`"sdlc": {"pasta": "~/App", "testes": "<comando da suíte>"}`).

## Referência rápida da API (Bearer GATEWAY_TOKEN)

| O quê | Rota |
|---|---|
| Ação da chamada (animação da fila) | campo `acao` em generate/chat (`julgar`, `escrever`, `resumir`…) + `title` curto; ou `ai.acoes` no manifesto |
| Gerar / chat / embeddings | `POST /v1/ai/generate` · `/v1/ai/chat` · `/v1/ai/embed` (`wait:false` devolve `task_id`; consulte `GET /v1/ai/tasks/{id}`: a fila mora no banco, então o pedido sobrevive a reinício do Gateway. O `gateway_client.py` já faz assim) |
| IA externa | `POST /v1/ai/permit` → `POST /v1/ai/usage` |
| Ficha técnica dos modelos (candidatos compatíveis) | `GET /v1/ai/fichas?aptidao=liberado&tipo=codigo&max_ram_gb=6` · `GET /v1/ai/fichas/{model}` |
| Prova de código por qualidade (esteira: o melhor modelo para cada etapa) | `GET /v1/ai/provas-codigo` (placar) · `GET /v1/ai/provas-codigo/melhor?qualidade=funcao\|ler_saida\|subprocess\|preparar\|corrigir\|json_plano&max_ram_gb=&entre=` · `POST /v1/ai/provas-codigo/rodar {"todos": true}` (admin) |
| Proteger modelo contra exclusão | `POST /v1/ai/pins {model, reason}` |
| WhatsApp | `POST /v1/whatsapp/send-text` · `send-video` · `send-document` · `media/download` · `admin-notice`. Mande `"fila": true` + `client_ref`: com o WhatsApp fora volta `202 {"enfileirado": true}` e o Gateway envia quando ele voltar (sem duplicar). Não faça fila de reenvio na app |
| Reinício ocioso | bloco `"reinicio": {label, ocioso:{url,campo,valor}, pausar, retomar, saude, prazo_min}` no manifesto (só 127.0.0.1); o admin pede `POST /v1/apps/{app}/restart-idle` |
| Jira (cards) | `POST /v1/jira/issues {cards, client_ref}` → `gw.jira_create(cards)`; exige `"jira": {"project", "parents", "create_epics"}` no manifesto |
| Reserva de memória (trabalho pesado fora da fila) | `POST /v1/mem/lease {gb, label, ttl_s}` → `DELETE /v1/mem/lease/{id}` · `with gw.reserva_memoria(gb, label):` |
| SSD | `POST /v1/disk/ensure {gb, motivo}` → `gw.garantir_disco(gb)` · `GET /v1/disk` · regra `disk.archive` no manifesto |
| Catálogo | `POST /v1/catalog/tables` · `/v1/catalog/lineage` · `GET /v1/catalog/search` · proxy `/v1/catalog/om/...` |
| Eu mesmo | `GET /v1/me` · `GET /v1/audit` (só os eventos da app) |
