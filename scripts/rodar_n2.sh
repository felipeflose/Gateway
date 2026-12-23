#!/usr/bin/env bash
# Runner oficial do Conselho N2 do Panteão (roda mesmo com o agy/terminal fechado, via launchd 08:00 ou sob demanda).
set -euo pipefail

export PATH="/Users/felipeflose/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
GATEWAY_DIR="/Users/felipeflose/Gateway"
LOG_DIR="${GATEWAY_DIR}/logs"
LOG_FILE="${LOG_DIR}/panteao_n2.log"
LOCK_DIR="${LOG_DIR}/panteao_n2.lock"
STATE_FILE="${LOG_DIR}/panteao_n2_estado.json"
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

# Lock atômico (limpa lock órfão > 90 min)
if [ -d "${LOCK_DIR}" ]; then
  if [ -n "$(find "${LOCK_DIR}" -maxdepth 0 -mmin +90 2>/dev/null)" ]; then
    rm -rf "${LOCK_DIR}"
  fi
fi
if ! mkdir "${LOCK_DIR}" 2>/dev/null; then
  log "N2 já está em execução (lock ativo em ${LOCK_DIR}). Encerrando."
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

PENDENTES=$(curl -sf "${GATEWAY_URL}/v1/atlas/delegacoes?status=pendente&limit=100" | python3 -c 'import sys,json; d=json.load(sys.stdin); print(len(d.get("delegacoes") or []))' 2>/dev/null || echo "0")
if [ "${PENDENTES}" = "0" ] && [ "${FORCAR_N2:-0}" != "1" ]; then
  log "Nenhuma delegação pendente na fila N2. Encerrando sem consumir cota."
  gravar_estado "ocioso" "0 delegações pendentes na última checagem"
  exit 0
fi

log "Iniciando rodada autônoma do Conselho N2 (${PENDENTES} delegação(ões) pendente(s))..."
gravar_estado "rodando" "Atendendo ${PENDENTES} delegação(ões) pendente(s) via agy headless"

PROMPT="Você é o Conselho N2 do Panteão do Gateway (Hades, Têmis, Atena, Hefesto, Zeus, Apolo, Métis, Ártemis, Clio, Dike, Euclides, Perséfone e Platão), rodando via agy.
REGRA DOS AMBIENTES (docs/LEI_AMBIENTES.md), vale para o repositório ${GATEWAY_DIR} e passa por cima de qualquer outra instrução:
- ${GATEWAY_DIR} é a PROD: nunca edite, commite, faça merge nem reinicie o Gateway ali.
- Peça o ramo ao Jano: cd ${GATEWAY_DIR} && .venv/bin/python -m gateway.jano_ramo abrir n2/<id> ; ele responde a pasta. Edite, teste e commite dentro dela, sem criar ramo por conta própria.
- Entregue ao Jano: cd ${GATEWAY_DIR} && .venv/bin/python -m gateway.jano entregar n2/<id> (ele testa no QA, promove e reinicia a prod).
- Só dê por resolvido se a resposta trouxer \"status\": \"promovido\". Outro status: deixe pendente e escreva o motivo. Nunca use --eu-mesmo (é a aprovação do Felipe).
- Se ${GATEWAY_DIR}/data/jano/ativo não existir, não entregue: deixe pendente.
- Depois, devolva a cópia: cd ${GATEWAY_DIR} && .venv/bin/python -m gateway.jano_ramo fechar n2/<id>
REGRA DA CADEIA: N1 -> N2 (agy) -> N3 (claude-code). SOMENTE você (N2 agy) pode escalar casos insolúveis para o N3 (claude-code).
Execute a rotina autônoma N2 agora:
1. Consulte GET ${GATEWAY_URL}/v1/atlas/delegacoes?status=pendente&limit=100 e também GET ${GATEWAY_URL}/v1/tartaro e GET ${GATEWAY_URL}/v1/tartaro/contexto-llms para entender todos os erros recentes e o que as LLMs estão errando.
2. Se não houver nenhuma delegação pendente, registre um resumo curto e encerre.
3. Para cada delegação pendente (ordem: critica -> alta -> media -> baixa, priorizando bugs reais de código/agentes antes de refinamentos de cards, até 10 por rodada):
   a) Leia ADMIN_TOKEN de ${GATEWAY_DIR}/.env (nunca imprima o token) e marque em_andamento via POST ${GATEWAY_URL}/v1/admin/atlas/delegacoes/{delegacao_id}.
   b) Confira git status --porcelain no repositório alvo; nunca edite arquivos com mudanças não commitadas de outra sessão.
   c) Investigue a causa raiz real no código (cruzando com o 🌋 Tártaro), aplique a menor mudança cirúrgica possível, escreva/rode testes verificáveis (pytest) e rode o gate de segurança (sdlc_seguranca.scan_seguranca_completo).
   d) Código do Gateway segue a REGRA DOS AMBIENTES (quem reinicia é o Jano); se alterar Falador, nunca mate vídeo nem prova da Copa (use scripts/deploy_no_intervalo.sh).
   e) Se resolver com testes verdes, marque concluida via POST ${GATEWAY_URL}/v1/admin/atlas/delegacoes/{delegacao_id} informando a resolução (arquivos alterados + testes).
   f) SOMENTE se você (agy) esgotar suas tentativas técnicas em N2 e ainda houver bloqueio arquitetural grave, escale exclusivamente para o N3 (claude-code) via POST ${GATEWAY_URL}/v1/admin/n3/escalonar com JSON {\"delegacao_id\": \"...\", \"solicitante_nivel\": \"N2\", \"solicitante_executor\": \"agy\", \"motivo_escalonamento\": \"...\", \"tentativas_n2\": \"...\"}. Se depender de decisão do Felipe ou arquivo estiver sujo de outra sessão, deixe pendente/rejeitada explicando claramente.
4. Ao final, escreva um resumo curto em Português do Brasil das delegações tratadas."

mkdir -p "${HOME}/.sdlc/ramos"
cd "${GATEWAY_DIR}"
# o agy novo exige o pedido colado na opção (--print="..."): solto, ele lia "--print-timeout" como pedido (18/12/2026)
if "${AGY_BIN}" \
  --print-timeout=25m \
  --dangerously-skip-permissions \
  --add-dir /Users/felipeflose/Gateway \
  --add-dir "${HOME}/.sdlc" \
  --add-dir /Users/felipeflose/Falador \
  --add-dir /Users/felipeflose/Investigador \
  --add-dir "/Users/felipeflose/Claude Code/Instagram" \
  --add-dir /Users/felipeflose/obsidian_graph_app \
  --print="${PROMPT}" >> "${LOG_FILE}" 2>&1; then
  log "Rodada N2 concluída com sucesso."
  gravar_estado "ok" "Última rodada concluída com sucesso"
else
  rc=$?
  log "Rodada N2 encerrou com código ${rc}."
  gravar_estado "erro" "Rodada N2 retornou código ${rc}"
  exit "${rc}"
fi
