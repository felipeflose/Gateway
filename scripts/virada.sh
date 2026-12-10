#!/bin/bash
# Virada do Falador para o Gateway — por etapa, sempre no intervalo entre vídeos, com volta.
#
#   scripts/virada.sh ia            fila de IA + catálogo passam pelo Gateway
#   scripts/virada.sh whatsapp      o Gateway assume a sessão e a porta 3051 (a ponte antiga é desligada)
#   scripts/virada.sh voltar-ia     desfaz a etapa "ia"
#   scripts/virada.sh voltar-whatsapp   desfaz a etapa "whatsapp" (devolve a sessão à ponte antiga)
#   scripts/virada.sh status
#
# Cada etapa: pausa a esteira do Falador, espera o vídeo em curso e a prova da Copa acabarem,
# muda o .env, reinicia pelo launchd, confere e retoma a esteira. Se a conferência falhar, volta sozinha.
set -u
GW=/Users/felipeflose/Gateway
FAL=/Users/felipeflose/Falador
P="$FAL/venv312/bin/python"
API=http://127.0.0.1:8051
UID_=$(id -u)
OLD_PLIST="$HOME/Library/LaunchAgents/com.flose.falador-whatsapp.plist"
log() { echo "$(date '+%H:%M:%S') $*"; }

set_env() {  # set_env arquivo CHAVE valor   (valor vazio = remove a linha)
  local f="$1" k="$2" v="$3"
  touch "$f"
  /usr/bin/sed -i '' "/^${k}=/d" "$f"
  [ -n "$v" ] && printf '%s=%s\n' "$k" "$v" >> "$f"
}
admin() { set -a; . "$GW/.env"; set +a; curl -s -m 30 -H "Authorization: Bearer $ADMIN_TOKEN" -H 'Content-Type: application/json' "$@"; }

pausar_e_esperar() {
  curl -s -m 10 -X POST "$API/api/pipeline/pause" >/dev/null
  log "esteira pausada; esperando o intervalo livre (vídeo em curso e prova da Copa terminam normalmente)…"
  until "$P" - <<'PY' 2>/dev/null
import json, sys, urllib.request
d = json.load(urllib.request.urlopen("http://127.0.0.1:8051/api/pipeline/status", timeout=5))
if d.get("busy"):
    sys.exit(1)
sys.path.insert(0, "/Users/felipeflose/Falador")
from core import store
live = store.kv_get("copa_exam_live", {}) or {}
sys.exit(1 if isinstance(live, dict) and live.get("phase") == "rodando" else 0)
PY
  do sleep 15; done
  log "intervalo livre"
}
retomar() { curl -s -m 10 -X POST "$API/api/pipeline/resume" >/dev/null; log "esteira retomada"; }
reiniciar_falador() {
  launchctl kickstart -k "gui/$UID_/com.flose.falador"
  for _ in $(seq 1 60); do
    sleep 2
    [ "$(curl -s -m 3 -o /dev/null -w '%{http_code}' "$API/api/pipeline/status")" = 200 ] && return 0
  done
  return 1
}

etapa_ia() {
  pausar_e_esperar
  set_env "$FAL/.env" GATEWAY_URL "http://127.0.0.1:3050"
  set_env "$FAL/.env" GATEWAY_AI_QUEUE 1
  set_env "$FAL/.env" GATEWAY_CATALOG 1
  admin -X POST localhost:3050/v1/ai/admin/exclusive-ollama -d '{"enabled":true}' >/dev/null
  if reiniciar_falador; then   # /api/pipeline/status não tem o campo "gateway" (a rota antiga saiu no KAN-266)
    log "✅ Falador usando a fila e o catálogo do Gateway"
    retomar
  else
    log "❌ conferência falhou; voltando"
    voltar_ia_sem_pausa
  fi
}
voltar_ia_sem_pausa() {
  set_env "$FAL/.env" GATEWAY_AI_QUEUE ""
  set_env "$FAL/.env" GATEWAY_CATALOG ""
  admin -X POST localhost:3050/v1/ai/admin/exclusive-ollama -d '{"enabled":false}' >/dev/null
  reiniciar_falador; retomar
}

etapa_whatsapp() {
  [ -d "$FAL/data/whatsapp_auth" ] || { log "sessão do Falador não encontrada"; exit 1; }
  pausar_e_esperar
  local ts; ts=$(date +%Y%m%d_%H%M%S)
  mkdir -p "$GW/data/backups"
  tar -czf "$GW/data/backups/falador_whatsapp_auth_$ts.tar.gz" -C "$FAL/data" whatsapp_auth
  log "backup da sessão: data/backups/falador_whatsapp_auth_$ts.tar.gz"

  # 1. ninguém do Falador sobe mais a ponte antiga
  set_env "$FAL/.env" GATEWAY_WHATSAPP 1
  launchctl bootout "gui/$UID_/com.flose.falador-whatsapp" 2>/dev/null
  [ -f "$OLD_PLIST" ] && mv "$OLD_PLIST" "$OLD_PLIST.disabled"
  # o auto-heal é um processo longo: só lê o código novo (que respeita GATEWAY_WHATSAPP) depois de reiniciar
  launchctl kickstart -k "gui/$UID_/com.flose.falador-autoheal"
  pkill -f "backend/whatsapp_bridge.mjs"
  reiniciar_falador
  sleep 60
  if pgrep -f "backend/whatsapp_bridge.mjs" >/dev/null; then
    log "❌ alguém religou a ponte antiga; voltando"; voltar_whatsapp_sem_pausa; exit 1
  fi
  log "ponte antiga parada e ninguém a religou em 60 s"

  # 2. sidecar do Gateway assume a sessão do Falador na 3051
  launchctl bootout "gui/$UID_/com.flose.gateway-whatsapp" 2>/dev/null; sleep 2
  [ -d "$GW/data/whatsapp_auth" ] && mv "$GW/data/whatsapp_auth" "$GW/data/whatsapp_auth.teste_$ts"
  cp -R "$FAL/data/whatsapp_auth" "$GW/data/whatsapp_auth"
  set_env "$GW/.env" WA_PORT 3051
  set_env "$GW/.env" WHATSAPP_SIDECAR_URL "http://127.0.0.1:3051"
  launchctl kickstart -k "gui/$UID_/com.flose.gateway"
  launchctl bootstrap "gui/$UID_" "$HOME/Library/LaunchAgents/com.flose.gateway-whatsapp.plist"
  for _ in $(seq 1 45); do
    sleep 2
    curl -s -m 3 localhost:3051/status | grep -q '"connected": *true' && break
  done
  if ! curl -s -m 3 localhost:3051/status | grep -q '"connected": *true'; then
    log "❌ Gateway não conectou com a sessão copiada; voltando"; voltar_whatsapp_sem_pausa; exit 1
  fi
  # 3. teste real: o Falador manda um texto pelo caminho de sempre (token → "Você")
  if (cd "$FAL" && "$P" -c "import config; from backend.whatsapp_client import send_whatsapp_text as s; import sys; sys.exit(0 if s('🛰️ Teste: Falador agora entrega pelo Gateway.', to='self') else 1)"); then
    log "✅ WhatsApp do Falador passando pelo Gateway (3051)"
    retomar
    log "Pendências manuais: remover do celular o aparelho de teste (WhatsApp → Aparelhos conectados)."
  else
    log "❌ envio de teste falhou; voltando"; voltar_whatsapp_sem_pausa; exit 1
  fi
}
voltar_whatsapp_sem_pausa() {
  launchctl bootout "gui/$UID_/com.flose.gateway-whatsapp" 2>/dev/null; sleep 2
  # depois que o Gateway usou a sessão, as chaves mudaram: devolve a cópia do Gateway
  if [ -d "$GW/data/whatsapp_auth" ] && [ "$(ls -A "$GW/data/whatsapp_auth" 2>/dev/null)" ] && grep -q '^WA_PORT=3051' "$GW/.env"; then
    rm -rf "$FAL/data/whatsapp_auth.antes_volta"; mv "$FAL/data/whatsapp_auth" "$FAL/data/whatsapp_auth.antes_volta"
    cp -R "$GW/data/whatsapp_auth" "$FAL/data/whatsapp_auth"
  fi
  set_env "$GW/.env" WA_PORT 3061
  set_env "$GW/.env" WHATSAPP_SIDECAR_URL "http://127.0.0.1:3061"
  set_env "$FAL/.env" GATEWAY_WHATSAPP ""
  launchctl kickstart -k "gui/$UID_/com.flose.falador-autoheal"
  [ -f "$OLD_PLIST.disabled" ] && mv "$OLD_PLIST.disabled" "$OLD_PLIST"
  launchctl bootstrap "gui/$UID_" "$OLD_PLIST" 2>/dev/null
  launchctl kickstart -k "gui/$UID_/com.flose.gateway"
  reiniciar_falador
  retomar
  log "ponte antiga de volta na 3051 (o sidecar do Gateway fica desligado até nova tentativa)"
}

status() {
  echo "Falador .env:"; grep -E '^GATEWAY_(AI_QUEUE|CATALOG|WHATSAPP|URL)=' "$FAL/.env" || echo "  (nenhuma etapa ativa)"
  echo "Gateway WA_PORT: $(grep '^WA_PORT=' "$GW/.env" | cut -d= -f2)"
  launchctl list | grep -E 'com.flose.(gateway|falador)'
  echo "ponte antiga rodando: $(pgrep -f backend/whatsapp_bridge.mjs >/dev/null && echo sim || echo não)"
}

case "${1:-status}" in
  ia) etapa_ia ;;
  whatsapp) etapa_whatsapp ;;
  voltar-ia) pausar_e_esperar; voltar_ia_sem_pausa ;;
  voltar-whatsapp) pausar_e_esperar; voltar_whatsapp_sem_pausa ;;
  status) status ;;
  *) sed -n '2,12p' "$0"; exit 2 ;;
esac
