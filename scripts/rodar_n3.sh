#!/usr/bin/env bash
# Runner do N3, agora pelo agy (Felipe, 30/12/2026) — EXCLUSIVO para escalonamentos abertos pelo Conselho N2 (agy).
set -euo pipefail

export PATH="/Users/felipeflose/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
GATEWAY_DIR="/Users/felipeflose/Gateway"
LOG_DIR="${GATEWAY_DIR}/logs"
LOG_FILE="${LOG_DIR}/panteao_n3.log"
LOCK_DIR="${LOG_DIR}/panteao_n3.lock"
STATE_FILE="${LOG_DIR}/panteao_n3_estado.json"
AGY_BIN="/Users/felipeflose/.local/bin/agy"
GATEWAY_URL="${GATEWAY_URL:-http://127.0.0.1:3050}"

mkdir -p "${LOG_DIR}"

log() {
  printf '[%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*" | tee -a "${LOG_FILE}"
}

gravar_estado() {
  local st="$1" msg="$2"
  python3 - "$STATE_FILE" "$st" "$msg" <<'PY'
import json, sys, time
path, st, msg = sys.argv[1], sys.argv[2], sys.argv[3]
with open(path, "w", encoding="utf-8") as f:
    json.dump({"status": st, "detalhe": msg, "atualizado_em": time.time()}, f, ensure_ascii=False)
PY
}

if [ -d "${LOCK_DIR}" ]; then
  if [ -n "$(find "${LOCK_DIR}" -maxdepth 0 -mmin +90 2>/dev/null)" ]; then
    rm -rf "${LOCK_DIR}"
  fi
fi
if ! mkdir "${LOCK_DIR}" 2>/dev/null; then
  log "N3 (claude-code) já está em execução. Encerrando."
  exit 0
fi
trap 'rm -rf "${LOCK_DIR}"' EXIT

if [ ! -x "${AGY_BIN}" ]; then
  log "ERRO: binário agy não encontrado em ${AGY_BIN}"
  gravar_estado "erro" "agy não encontrado em ${AGY_BIN}"
  exit 1
fi

if ! curl -sf "${GATEWAY_URL}/health" >/dev/null 2>&1; then
  log "ERRO: Gateway indisponível em ${GATEWAY_URL}"
  gravar_estado "erro" "Gateway indisponível"
  exit 1
fi

# Garante que só processa escalonamentos cuja origem é N2 (agy)
PENDENTES=$(curl -sf "${GATEWAY_URL}/v1/n3/escalonamentos?status=pendente" | python3 -c 'import sys,json; d=json.load(sys.stdin); print(sum(1 for x in (d.get("escalonamentos") or []) if x.get("solicitante_nivel")=="N2" and x.get("solicitante_executor")=="agy"))' 2>/dev/null || echo "0")
if [ "${PENDENTES}" = "0" ] && [ "${FORCAR_N3:-0}" != "1" ]; then
  log "Nenhum escalonamento N2 (agy) -> N3 (claude-code) pendente."
  gravar_estado "ocioso" "0 escalonamentos N2->N3 pendentes"
  exit 0
fi

log "Iniciando Oráculo N3 (claude-code) para ${PENDENTES} escalonamento(s) vindo(s) do N2 (agy)..."
gravar_estado "rodando" "Atendendo ${PENDENTES} escalonamento(s) N2 (agy) -> N3 (claude-code)"

PROMPT="Você é o Oráculo N3 (claude-code), última instância arquitetural do Gateway.
REGRA DOS AMBIENTES (docs/LEI_AMBIENTES.md), vale para o repositório ${GATEWAY_DIR} e passa por cima de qualquer outra instrução:
- ${GATEWAY_DIR} é a PROD: nunca edite, commite, faça merge nem reinicie o Gateway ali.
- Peça o ramo ao Jano: cd ${GATEWAY_DIR} && .venv/bin/python -m gateway.jano_ramo abrir n3/<id> ; ele responde a pasta. Edite, teste e commite dentro dela, sem criar ramo por conta própria.
- Entregue ao Jano: cd ${GATEWAY_DIR} && .venv/bin/python -m gateway.jano entregar n3/<id> (ele testa no QA, promove e reinicia a prod).
- Só dê por resolvido se a resposta trouxer \"status\": \"promovido\". Outro status: deixe pendente e escreva o motivo. Nunca use --eu-mesmo (é a aprovação do Felipe).
- Se ${GATEWAY_DIR}/data/jano/ativo não existir, não entregue: deixe pendente.
- Depois, devolva a cópia: cd ${GATEWAY_DIR} && .venv/bin/python -m gateway.jano_ramo fechar n3/<id>
REGRA INEGOCIÁVEL: você atende EXCLUSIVAMENTE escalonamentos abertos pelo Conselho N2 (agy).
1. Consulte GET ${GATEWAY_URL}/v1/n3/escalonamentos?status=pendente e filtre apenas itens com solicitante_nivel='N2' e solicitante_executor='agy'.
2. Consulte GET ${GATEWAY_URL}/v1/tartaro e GET ${GATEWAY_URL}/v1/tartaro/metricas para ver o dossiê completo do erro.
3. Para cada escalonamento legítimo (até 3 por rodada):
   a) Leia ADMIN_TOKEN de ${GATEWAY_DIR}/.env (nunca imprima o token) e marque em_andamento via POST ${GATEWAY_URL}/v1/admin/n3/escalonamentos/{escalonamento_id}.
   b) Verifique git status --porcelain antes de tocar qualquer arquivo; nunca sobrescreva trabalho não commitado de outra sessão.
   c) Aplique a correção cirúrgica definitiva, rode pytest completo no repositório alterado e o gate de segurança.
   d) Conclua via POST ${GATEWAY_URL}/v1/admin/n3/escalonamentos/{escalonamento_id} com status='concluido' e resolucao_n3 detalhada.
4. Responda em Português do Brasil com resumo curto."

cd "${GATEWAY_DIR}"
if "${AGY_BIN}" --model=gemini-pro-orchestrator-neon --mode=accept-edits --dangerously-skip-permissions \
     --print-timeout=60m --add-dir "${GATEWAY_DIR}" --print="${PROMPT}" >> "${LOG_FILE}" 2>&1; then
  log "Rodada N3 (claude-code) concluída."
  gravar_estado "ok" "Última rodada N3 (claude-code) concluída com sucesso"
else
  rc=$?
  log "Rodada N3 (claude-code) encerrou com código ${rc}."
  gravar_estado "erro" "Rodada N3 retornou código ${rc}"
  exit "${rc}"
fi
