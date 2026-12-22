# Gateway

O coração dos projetos do Mac. Toda app passa por aqui para:

- **ser catalogada** (registro + OpenMetadata),
- **usar IA** (fila única do Ollama + licença para provedores externos),
- **falar no WhatsApp** (um número, um socket, cada app com suas permissões),

com **uma trilha de auditoria** (só metadados) e **um painel** para ver e desligar qualquer coisa que roda no Mac.

Design e decisões: [GATEWAY.md](GATEWAY.md). Inventário do que veio do Falador: [docs/INVENTARIO_FALADOR.md](docs/INVENTARIO_FALADOR.md).

## No ar

| Peça | Onde | Dono do processo |
|---|---|---|
| Núcleo + painel | http://127.0.0.1:3050 (API em `/docs`) | launchd `com.flose.gateway` |
| Sidecar WhatsApp | 127.0.0.1:3061 (teste) → 3051 depois da virada | launchd `com.flose.gateway-whatsapp` |

O painel pede o `ADMIN_TOKEN` (está no `.env`, permissão 600).

## Comandos

```bash
scripts/gw status                      # apps, fila, WhatsApp, catálogo, alertas
scripts/gw register caminho/gateway.app.json   # registra/atualiza uma app (token aparece uma vez)
scripts/gw rotate <app>                # token novo
scripts/gw invite-info <link do grupo> # JID do grupo
scripts/gw admin-group [jid]           # cria (sem jid) ou define o grupo admin
scripts/virada.sh status|ia|whatsapp|voltar-ia|voltar-whatsapp   # migração do Falador, com volta
.venv/bin/python -m pytest -q          # testes
```

Logs: `logs/gateway.log`, `logs/whatsapp.log`. Banco: `data/gateway.db` (SQLite, WAL).

## Esteira SDLC

O motor da esteira mora no repo próprio **[sdlc](https://github.com/felipeflose/sdlc)** (`~/sdlc`), instalado no venv
daqui pelo `requirements.txt`. O Gateway roda a esteira (fila, banco, Jira, aba Esteira SDLC); `gateway/sdlc*.py` são
só apelidos para o pacote. Mudança no motor vai para o repo sdlc; depois, reinicie o Gateway. Detalhes:
`docs/ESTEIRA_SDLC.md`.

## App nova

Use a skill **gateway-app** (instalada em `~/.claude/skills/gateway-app`, fonte em `skill/`). Resumo:
1. `gateway.app.json` na raiz da app (modelo em `skill/gateway-app/templates/`);
2. `scripts/gw register …` e o token em `<app>/.env` como `GATEWAY_TOKEN`;
3. cliente `clients/python/gateway_client.py`;
4. processo no launchd com o mesmo label do manifesto.

## Webhook (mensagens recebidas)

`POST <webhook>` com `X-Gateway-Event-Id` e `X-Gateway-Signature: sha256=<HMAC-SHA256 do corpo>`, chave = `sha256(GATEWAY_TOKEN)` em hex.
2xx = entregue · 4xx (menos 429) = descartado · 5xx/429/timeout = reenvia com espera crescente (até 8 vezes; depois "morto", reenviável pelo painel).
Exemplo pronto: `skill/gateway-app/templates/webhook_fastapi.py`.

## Sessão do WhatsApp

- Backup: `scripts/virada.sh whatsapp` faz um `.tar.gz` em `data/backups/` antes de mexer.
- Trocar de número / sessão perdida: apague `data/whatsapp_auth/`, reinicie o sidecar e leia o QR no painel (aba WhatsApp).
- Restaurar: pare o sidecar, extraia o backup em `data/whatsapp_auth/`, ligue de novo.
