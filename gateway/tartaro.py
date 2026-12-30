"""🌋 Tártaro — Abismo completo de Erros, Motivos, Agentes, Modelos LLM Banidos e Contexto Vivo.

Substitui a antiga 'quarentena' por um sistema completo de inteligência de falhas:
  1. Guarda TODO erro real (ai_queue, Panteão, Atlas, Semideuses, WhatsApp, Webhooks, Enxoval) com o motivo
     completo, quem gerou (agente/origem), qual modelo (LLM), qual app, contexto de RAM/swap/SSD/num_ctx/prompt.
  2. Mantém `tartaro_modelos` (modelos banidos/em observação no Tártaro por timeouts ou baixa taxa de acerto).
  3. Constrói o Dossiê Vivo das LLMs e o que elas erram (`dossie_llms()`), injetado automaticamente
     no contexto de cada agente antes de chamar a LLM (`contexto_llms_para_agente()`).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Any

from . import db

ROOT_GW = Path(__file__).resolve().parent.parent
DOC_TARTARO_LLMS = ROOT_GW / "docs" / "TARTARO_LLMS.md"

FECHADOS = ("resolvido", "ignorado")   # ignorado: fila parada dada como morta (ver dar_baixa)

CATEGORIAS_ERRO: tuple[str, ...] = (
    "timeout",
    "ram_oom",
    "ssd_disco",
    "modelo_incompativel_400",
    "download_modelo",
    "loop_repeticao",
    "contexto_estouro",
    "json_invalido",
    "gateway_reinicio",
    "rede_http",
    "auth_permissao",
    "git_worktree",
    "codigo_teste",
    "escalonamento_bloqueado",
    "desconhecido",
)

_SSD_CACHE: dict[str, Any] = {"ts": 0.0, "gb": None}

_RECOMENDACOES_CAT: dict[str, str] = {
    "timeout": "Reduza num_ctx (<=4096 em 14B) ou troque para arma 7B/3B; evite rodar sob swap.",
    "ram_oom": "Ejete modelos ociosos e prefira 3B–7B quando RAM livre < 4.5 GB ou houver reserva.",
    "ssd_disco": "Não dispare download de modelo novo sem >= 15 GB livres; use armas já instaladas.",
    "modelo_incompativel_400": "Modelo não suporta chat/API (ex.: TTS/áudio/embed); nunca roteie como chat.",
    "download_modelo": "Download/manifest falhou no Ollama; escolha alternativa já instalada no Mac.",
    "loop_repeticao": "Modelo entrou em loop de repetição (token repeat limit); reduza temperature/prompt e troque arma.",
    "contexto_estouro": "Prompt excedeu o teto de GPU; resuma entrada e limite num_ctx ao teto seguro.",
    "json_invalido": "Exija JSON estrito curto sem markdown e valide chaves antes de agir.",
    "gateway_reinicio": "Tarefa interrompida por reinício do Gateway; reavalie antes de escalar ao N2.",
    "rede_http": "Falha transitória de rede/HTTP; tente em N1 antes de delegar.",
    "auth_permissao": "Erro de autenticação/permissão (401/403); verifique token ou regra de acesso.",
    "git_worktree": "Conflito/worktree sujo no git; respeite trabalho de outras sessões antes de editar.",
    "codigo_teste": "Falha de código/teste (pytest/lint); gere card cirúrgico: 1 arquivo principal + o teste dele.",
    "escalonamento_bloqueado": "N1 não pode chamar N3 (claude-code); delegue primeiro para o N2 (agy).",
    "desconhecido": "Inspecione erro_bruto completo no Tártaro antes de repetir a chamada.",
}


def _ram_snapshot() -> tuple[float | None, float | None]:
    try:
        from . import macmem
        e = macmem.estado(max_age_s=15.0)
        return float(e.get("livre_gb")), float(e.get("swap_gb"))
    except Exception:
        return None, None


def _ssd_snapshot_gb() -> float | None:
    now = time.time()
    if _SSD_CACHE["gb"] is not None and (now - float(_SSD_CACHE["ts"])) < 60.0:
        return _SSD_CACHE["gb"]
    try:
        st = os.statvfs(str(ROOT_GW))
        livre = round((st.f_bavail * st.f_frsize) / (1024 ** 3), 2)
        _SSD_CACHE.update(ts=now, gb=livre)
        return livre
    except Exception:
        return None


def classificar_erro(erro_bruto: str | None, origem: str = "", acao: str = "") -> tuple[str, str, str]:
    """Classifica determinísticamente um erro em `(categoria_erro, severidade, motivo_curto)`."""
    txt = " ".join(str(erro_bruto or "").split())
    low = txt.lower().split(" | causa=")[0]  # a causa é palpite da IA: citar "memória" não faz o erro ser de RAM
    org = (origem or "").lower()

    if not txt:
        return "desconhecido", "baixa", "Erro sem mensagem detalhada registrada"

    if "somente o n2" in low or "claude-code" in low or "escalonamento_n3_bloqueado" in (acao or "").lower():
        return "escalonamento_bloqueado", "alta", f"Tentativa bloqueada de acesso direto ao N3 (claude-code): {txt[:180]}"

    # mensagens comuns do próprio Gateway que caíam em "desconhecido" (24/12/2026)
    if "openmetadata indisponível" in low or "openmetadata desligado" in low:
        return "rede_http", "media", f"Catálogo (OpenMetadata) fora do ar: {txt[:180]}"
    if "não está no ssd" in low and "prioridade do zeus" in low:
        return "download_modelo", "baixa", f"Modelo fora do SSD e o download não foi liberado: {txt[:180]}"
    if low.startswith("app_down") or "bootstrap failed" in low:    # serviço de app, não reinício do Gateway
        return "rede_http", "media", f"Serviço caiu ou não subiu: {txt[:180]}"
    if "encheu o contexto" in low:
        return "contexto_estouro", "media", f"Tamanho do prompt/contexto excedeu o limite da GPU: {txt[:180]}"
    if "is not defined" in low or "not supported between instances" in low or "no module named" in low:
        return "codigo_teste", "media", f"Erro de código ou dependência: {txt[:180]}"
    if "model '" in low and "not found" in low:
        return "download_modelo", "media", f"Modelo pedido não está no Ollama: {txt[:180]}"
    if "respondeu vazio" in low:
        return "json_invalido", "media", f"Modelo respondeu vazio: {txt[:180]}"
    if "passos sem terminar" in low:
        return "timeout", "media", f"Modelo não terminou no limite de passos: {txt[:180]}"
    if "whatsapp não conectado" in low:
        return "rede_http", "baixa", f"WhatsApp desconectado: {txt[:180]}"

    if "does not support chat" in low or "does not support" in low or "ollama 400" in low or "pull model manifest: 412" in low:
        return "modelo_incompativel_400", "alta", f"Modelo incompatível com a chamada (HTTP 400/412): {txt[:180]}"

    if "token repeat limit" in low or "prediction aborted" in low or "loop" in low:
        return "loop_repeticao", "alta", f"Modelo entrou em loop de repetição de tokens: {txt[:180]}"

    if ("ssd com" in low or "faxina do ssd" in low or "espaço em disco" in low or "volume externo" in low
            or "no space left" in low or "remove /users/" in low
            or "espaco_para_arma" in (acao or "").lower()
            or "auto_equipar" in (acao or "").lower()
            or "pedido do cérbero: precisa" in low or "ssd em " in low):
        return "ssd_disco", "critica", f"Bloqueio/falha de espaço em disco ou volume de modelos: {txt[:180]}"

    if "não instalado e o download falhou" in low or "pull model manifest" in low or "download falhou" in low:
        return "download_modelo", "alta", f"Falha ao baixar modelo no Ollama: {txt[:180]}"

    if "model_deleted" in low or "ollama recusou" in low:
        # apagar modelo é rotina do Gateway (faxina do SSD, ciclo de vida da fila); o Ollama que recusa é falha pontual
        # de gestão de modelos, não erro desconhecido (família que mais pesava no Tártaro: cerbero/ai)
        return "download_modelo", "baixa", f"Gestão de modelos no Ollama falhou (delete/recusa): {txt[:180]}"

    if "waiting_memory" in low or "memória" in low or "out of memory" in low or "oom" in low:
        return "ram_oom", "critica", f"Pressão de memória RAM nos 16 GB impediu execução: {txt[:180]}"

    if "não cabe em" in low or "num_ctx" in low or "context length" in low or "pedido de ~" in low:
        return "contexto_estouro", "media", f"Tamanho do prompt/contexto excedeu o limite da GPU: {txt[:180]}"

    if "tarefa interna órfã limpa" in low:
        # faxina de reinício da fila: tarefa interna (atlas/sdlc/...) que não volta sozinha; é limpeza de rotina,
        # não falha — não conta como erro no Tártaro (mesma decisão do Cérbero: zumbi interno não é erro)
        return "gateway_reinicio", "ignorar", f"Tarefa interna órfã limpa no reinício do Gateway (limpeza de rotina): {txt[:180]}"

    if "tarefa zumbi" in low or "tarefa interna expirada" in low:
        # autocura do Cérbero: tarefa ficou >30 min na fila e foi cancelada; é timeout de fila, não "desconhecido"
        return "timeout", "media", f"Tarefa ficou mais de 30 min na fila e o Cérbero a cancelou: {txt[:180]}"

    if "session_lost" in low:
        # WhatsApp (Baileys) cai e reconecta sozinho com frequência; "session_lost: timed out" é oscilação
        # transitória de rede do socket, não timeout de LLM: não inflar a família timeout com falso alarme
        return "rede_http", "baixa", f"Queda transitória da sessão WhatsApp (reconecta sozinha): {txt[:180]}"

    if re.search(r"weekly limit|usage limit|quota reached|sem cota|resets in|upgrade your subscription", low):
        # cota/limite de serviço externo (agy, claude) esgotado: é falta de cota/assinatura, não timeout de LLM nem
        # bug de código; a cadeia de motores do Iolau falha por isso e não pode inflar a família timeout (26/12/2026)
        return "auth_permissao", "baixa", f"Cota/limite de serviço externo esgotado (agy/claude): {txt[:180]}"

    if "timed out" in low or "timeout" in low or "llama-server" in low or "sem progresso" in low or "não respondeu em" in low or "sem resposta" in low:
        return "timeout", "alta", f"Timeout na geração ou subida do llama-server nos 16 GB: {txt[:180]}"

    if ("gateway reiniciado" in low or "gateway fora do ar" in low or "sem fila para chegar ao modelo" in low
            or "tarefa interrompida" in low or "cancelada" in low):
        return "gateway_reinicio", "baixa", f"Execução interrompida por reinício/cancelamento: {txt[:180]}"

    if org in ("sdlc", "atlas") and "error collecting" in low:
        return "codigo_teste", "media", f"Falha de código, teste ou gate na esteira: {txt[:180]}"

    if "json" in low or "resposta vazia" in low or "formato inválido" in low:
        return "json_invalido", "media", f"Modelo retornou JSON inválido ou resposta vazia: {txt[:180]}"

    if re.search(r"(?<!\d)(?:401|403)(?!\d)", low) or "unauthorized" in low or "denied" in low or "permiss" in low:
        return "auth_permissao", "alta", f"Erro de autenticação ou permissão: {txt[:180]}"

    if "worktree" in low or "merge" in low or "rebase" in low or "git " in low or "'git'" in low:
        return "git_worktree", "media", f"Falha de git/worktree na esteira: {txt[:180]}"

    if "pytest" in low or "traceback" in low or "assertionerror" in low or "syntaxerror" in low or "importerror" in low or "bandit" in low or org in ("sdlc", "atlas"):
        return "codigo_teste", "media", f"Falha de código, teste ou gate na esteira: {txt[:180]}"

    if ("connection" in low or "server disconnected" in low or "http " in low or "eof" in low
            or "broken pipe" in low or re.search(r"(?<!\d)(?:500|502|503)(?!\d)", low)):
        return "rede_http", "media", f"Falha de comunicação HTTP/rede: {txt[:180]}"

    return "desconhecido", "media", txt[:200]


def _deduzir_agente(origem: str, agente: str | None, category: str | None = None, app: str | None = None, acao: str | None = None) -> str:
    ag = (agente or "").strip().lower()
    if ag:
        return ag[:40]
    cat = (category or "").strip().lower()
    if cat and cat not in ("general", "videos", "sdlc", "copa_redatores", "ficha_tecnica"):
        return cat[:40]
    if cat == "sdlc":
        return "atlas"
    if cat == "ficha_tecnica":
        return "prometeu"
    if app == "falador":
        return "orfeu"
    if app == "investigador":
        return "perseu"
    if app == "pilulas":
        return "pegaso"
    if app == "obsidian-graph":
        return "dedalo"
    if app == "mac-mini":
        return "talos"
    if acao and ":" in acao:
        return acao.split(":", 1)[0].strip().lower()[:40]
    return (origem or "gateway").strip().lower()[:40]


def _app_valida_fk(app: str | None) -> str | None:
    if not app:
        return None
    row = db.one("SELECT name FROM apps WHERE name=?", (app,))
    return row["name"] if row else None


def _task_valido_fk(task_id: str | None) -> str | None:
    if not task_id:
        return None
    row = db.one("SELECT task_id FROM ai_tasks WHERE task_id=?", (task_id,))
    return row["task_id"] if row else None


def _deleg_valida_fk(delegacao_id: str | None) -> str | None:
    if not delegacao_id:
        return None
    row = db.one("SELECT delegacao_id FROM atlas_delegacoes WHERE delegacao_id=?", (delegacao_id,))
    return row["delegacao_id"] if row else None


# Numa prova, o modelo que entra em repetição ou não monta os amostradores reprovou: é o resultado da prova
# (o placar guarda), não um incidente do Gateway. Falha de infraestrutura na prova (memória, disco) continua erro.
_PROVAS = ("prometeu_arena:", "prova_codigo:")
_FALHA_DO_MODELO = re.compile(r"token repeat limit|failed to initialize samplers", re.I)


def _identidade(org: str, ag: str, app: str | None, modelo: str | None, cat: str, bruto: str,
                slot: int) -> tuple[str, str]:
    """(fingerprint, erro_id) do registro: o mesmo erro na mesma hora soma, não vira linha nova."""
    fp_base = f"{org}|{ag}|{app or ''}|{modelo or ''}|{cat}|{bruto[:160]}"
    fp = hashlib.sha256(fp_base.encode("utf-8", errors="ignore")).hexdigest()[:20]
    return fp, hashlib.sha256(f"{fp}|{slot}".encode("utf-8")).hexdigest()[:16]


# A fila recusa cada pedido pela mesma falta de espaço com um texto diferente (GB livres do momento; "cooldown" nas
# repetições): sem isto cada recusa vira uma linha crítica nova (25/12/2026, família ssd_disco de ai_queue).
_SEM_ESPACO = re.compile(r"(o download falhou: faxina do SSD) .*", re.I)


def reclassificar_desconhecidos() -> int:
    """Passa as regras de hoje em quem ficou "desconhecido". Só muda categoria, severidade e motivo."""
    mudou = 0
    for r in db.query("SELECT erro_id, origem, acao_origem, erro_bruto FROM tartaro_erros "
                      "WHERE categoria_erro='desconhecido'"):
        cat, sev, mot = classificar_erro(r["erro_bruto"], r["origem"], r["acao_origem"] or "")
        if cat != "desconhecido" and sev != "ignorar":
            db.execute("UPDATE tartaro_erros SET categoria_erro=?, severidade=?, motivo=? WHERE erro_id=?",
                       (cat, sev, mot[:400], r["erro_id"]))
            mudou += 1
    return mudou


def registrar_erro(
    *,
    origem: str,
    erro_bruto: str | None,
    agente: str | None = None,
    app: str | None = None,
    modelo: str | None = None,
    task_id: str | None = None,
    delegacao_id: str | None = None,
    acao_origem: str | None = None,
    motivo: str | None = None,
    categoria_erro: str | None = None,
    severidade: str | None = None,
    prompt_chars: int | None = None,
    num_ctx: int | None = None,
    duracao_s: float | None = None,
    playbook_versao: str | None = None,
    contexto: dict[str, Any] | None = None,
    criado_em: float | None = None,
    capturar_infra: bool = True,
    ocorrencias_alvo: int | None = None,
    _batch_counts: dict[str, int] | None = None,
    solicitante: str | None = None,
) -> dict[str, Any]:
    """Registra um erro completo no 🌋 Tártaro com motivo, agente, modelo, app e telemetria."""
    now = time.time() if criado_em is None else float(criado_em)
    org = (origem or "gateway").strip().lower()[:40]
    ag = _deduzir_agente(org, agente, acao=acao_origem, app=app)
    bruto = " ".join(str(erro_bruto or motivo or "").split())[:2000]
    cat_auto, sev_auto, mot_auto = classificar_erro(bruto, org, acao_origem or "")
    cat = categoria_erro if categoria_erro in CATEGORIAS_ERRO else cat_auto
    if str(acao_origem or "").startswith(_PROVAS) and _FALHA_DO_MODELO.search(bruto):
        return {"ok": True, "ignorado": True, "categoria_erro": cat_auto, "motivo": "modelo reprovado na prova"}
    if cat_auto == "gateway_reinicio" and sev_auto == "ignorar":
        return {"ok": True, "ignorado": True, "categoria_erro": cat_auto, "motivo": mot_auto}   # limpeza de rotina: não é erro
    sev = severidade if severidade in ("critica", "alta", "media", "baixa") else sev_auto
    mot = (motivo or mot_auto or bruto or "Erro registrado no Tártaro")[:400]

    mod_clean = str(modelo).strip() if modelo else None
    if mod_clean:
        db.garantir_modelo(mod_clean)
    app_fk = _app_valida_fk(app)
    task_fk = _task_valido_fk(task_id)
    deleg_fk = _deleg_valida_fk(delegacao_id)

    ram_gb, swap_gb = _ram_snapshot() if capturar_infra else (None, None)
    ssd_gb = _ssd_snapshot_gb() if capturar_infra else None

    slot = int(now // 3600)
    chave = _SEM_ESPACO.sub(r"\1", bruto)
    fp, eid = _identidade(org, ag, app_fk, mod_clean, cat, chave, slot)
    if chave != bruto:
        # registro feito com o texto inteiro continua sendo ele: a sincronização relê o histórico e não pode duplicar
        fp_exato, eid_exato = _identidade(org, ag, app_fk, mod_clean, cat, bruto, slot)
        if db.one("SELECT 1 AS n FROM tartaro_erros WHERE erro_id=?", (eid_exato,)):
            fp, eid = fp_exato, eid_exato
    if _batch_counts is not None:
        _batch_counts[eid] = _batch_counts.get(eid, 0) + 1
        if ocorrencias_alvo is None:
            ocorrencias_alvo = _batch_counts[eid]

    # ⛵ todo erro atravessa com o Caronte: quem pediu e a explicação (as duas moedas)
    from . import caronte   # tardio: o Caronte é um agente do Panteão, que importa este módulo
    quem, explicacao = caronte.cobrar(origem=org, agente=ag, app=app_fk or app, acao=acao_origem, task_id=task_fk,
                                      delegacao_id=deleg_fk, motivo=mot, solicitante=solicitante)

    ctx_dict = dict(contexto or {})
    if app and not app_fk:
        ctx_dict.setdefault("app_original", app)
    ctx_str = json.dumps(ctx_dict, ensure_ascii=False)[:2000] if ctx_dict else None

    existente = db.one("SELECT erro_id, ocorrencias, status, resolvido_em FROM tartaro_erros WHERE erro_id=?", (eid,))
    if not existente and cat != "desconhecido":
        # a categoria faz parte da identidade: o erro gravado antes da regra nova é este mesmo, não outro
        fp_antigo, eid_antigo = _identidade(org, ag, app_fk, mod_clean, "desconhecido", bruto, slot)
        antigo = db.one("SELECT erro_id, ocorrencias, status, resolvido_em FROM tartaro_erros WHERE erro_id=?",
                        (eid_antigo,))
        if antigo:
            existente, fp, eid = antigo, fp_antigo, eid_antigo
    if existente and existente.get("status") in FECHADOS and now <= float(existente.get("resolvido_em") or 0):
        # a sincronização relê o histórico: registro de antes do fechamento não é erro que voltou, segue fechado
        return {"ok": True, "erro_id": eid, "fingerprint": fp, "status": existente["status"], "categoria_erro": cat,
                "severidade": sev, "ocorrencias": int(existente.get("ocorrencias") or 1)}
    if existente:
        if ocorrencias_alvo is not None:
            ocorr = max(int(existente.get("ocorrencias") or 1), int(ocorrencias_alvo))
        else:
            ocorr = int(existente.get("ocorrencias") or 1) + 1
        # erro fechado (resolvido ou dado como morto) que volta a acontecer reabre: senão o Tártaro "zera"
        # escondendo erro (18/12/2026)
        db.execute(
            "UPDATE tartaro_erros SET ocorrencias=?, atualizado_em=?, motivo=?, erro_bruto=?, "
            "delegacao_id=COALESCE(?, delegacao_id), ram_livre_gb=COALESCE(?, ram_livre_gb), "
            "swap_gb=COALESCE(?, swap_gb), ssd_livre_gb=COALESCE(?, ssd_livre_gb), "
            "status=CASE WHEN status IN ('resolvido','ignorado') THEN 'aberto' ELSE status END, "
            "resolvido_em=CASE WHEN status IN ('resolvido','ignorado') THEN NULL ELSE resolvido_em END, "
            "solicitante=COALESCE(?, solicitante), explicacao=COALESCE(?, explicacao), "
            "categoria_erro=CASE WHEN categoria_erro='desconhecido' THEN ? ELSE categoria_erro END, "
            "severidade=CASE WHEN categoria_erro='desconhecido' THEN ? ELSE severidade END "
            "WHERE erro_id=?",
            (ocorr, now, mot, bruto, deleg_fk, ram_gb, swap_gb, ssd_gb, quem, explicacao, cat, sev, eid),
        )
    else:
        ocorr = max(1, int(ocorrencias_alvo)) if ocorrencias_alvo is not None else 1
        db.execute(
            "INSERT OR REPLACE INTO tartaro_erros("
            "erro_id, fingerprint, origem, agente, app, modelo, task_id, delegacao_id, "
            "categoria_erro, severidade, motivo, erro_bruto, acao_origem, "
            "prompt_chars, num_ctx, duracao_s, ram_livre_gb, swap_gb, ssd_livre_gb, "
            "playbook_versao, contexto_json, ocorrencias, status, nivel_atual, criado_em, atualizado_em, resolvido_em, "
            "solicitante, explicacao) "
            "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'aberto', 'N1', ?, ?, NULL, ?, ?)",
            (
                eid,
                fp,
                org,
                ag,
                app_fk,
                mod_clean,
                task_fk,
                deleg_fk,
                cat,
                sev,
                mot,
                bruto,
                (acao_origem or "")[:120] or None,
                prompt_chars,
                num_ctx,
                duracao_s,
                ram_gb,
                swap_gb,
                ssd_gb,
                (playbook_versao or "")[:32] or None,
                ctx_str,
                ocorr,
                now,
                now,
                quem,
                explicacao,
            ),
        )

    return {
        "ok": True,
        "erro_id": eid,
        "fingerprint": fp,
        "origem": org,
        "agente": ag,
        "app": app_fk,
        "modelo": mod_clean,
        "categoria_erro": cat,
        "severidade": sev,
        "motivo": mot,
        "ocorrencias": ocorr,
        "status": "aberto",
    }


# Regra dos 2 erros (Felipe, 29/12/2026): modelo local que não conseguiu criar 2 cards vai para o Tártaro e não volta só.
REGRA_2 = "Regra dos 2 erros"
KV_2 = "tartaro_2erros_desde"
_NAO_E_DO_MODELO = re.compile(r"ACEITE INV|file or directory not found|no tests ran|sem cota|fila local|queued"
                              r"|Aceite já passa|Ambiente quebrado|ERROR: not found|nenhum modelo", re.I)
_CATEGORIAS_DA_CASA = ("gateway_reinicio", "git_worktree", "ssd_disco")


def preso_pela_regra(model: str) -> bool:
    row = db.one("SELECT status, motivo FROM tartaro_modelos WHERE model=?", ((model or "").strip(),))
    return bool(row and row.get("status") == "banido" and str(row.get("motivo") or "").startswith(REGRA_2))


def julgar_modelo(model: str | None, quando: float) -> bool:
    """Conta os cards que o modelo não criou desde que a regra foi ligada; no segundo, bane. True se baniu agora."""
    mod = (model or "").strip()
    if ":" not in mod or mod.startswith("nvidia/"):          # só modelo local (Ollama)
        return False
    desde = db.kv_get(KV_2)
    if desde is None:
        desde = float(quando)
        db.kv_set(KV_2, desde)
    if preso_pela_regra(mod):
        return False
    linhas = db.query("SELECT acao_origem, erro_bruto, categoria_erro FROM tartaro_erros "
                      "WHERE origem='sdlc' AND modelo=? AND criado_em>=?", (mod, float(desde)))
    cards = sorted({str(r["acao_origem"]).split(":")[0] for r in linhas
                    if r["categoria_erro"] not in _CATEGORIAS_DA_CASA
                    and not _NAO_E_DO_MODELO.search(str(r["erro_bruto"] or ""))})
    if len(cards) < 2:
        return False
    banir_modelo(mod, motivo=f"{REGRA_2}: não criou {', '.join(cards)}", categoria_principal="codigo_teste",
                 agente_afetado="atlas", falhas_24h=len(cards))
    return True


def banir_modelo(
    model: str,
    *,
    motivo: str,
    categoria_principal: str | None = None,
    agente_afetado: str | None = None,
    falhas_24h: int = 0,
    timeouts_24h: int = 0,
    taxa_ok_7d: float = 0.0,
    erros_comuns: list[str] | None = None,
    status: str = "banido",
) -> dict[str, Any]:
    """Coloca ou atualiza um modelo LLM no 🌋 Tártaro (ex-quarentena) com dossiê de falhas."""
    mod = (model or "").strip()
    if not mod:
        raise ValueError("model obrigatório")
    if preso_pela_regra(mod):          # ninguém solta nem reescreve: só tirando a linha à mão
        return {"ok": False, "model": mod, "status": "banido", "error": f"preso pela {REGRA_2}"}
    db.garantir_modelo(mod)
    now = time.time()
    st = status if status in ("banido", "observacao", "reabilitado") else "banido"
    ant = db.one("SELECT banido_em FROM tartaro_modelos WHERE model=?", (mod,))
    ban_em = float(ant["banido_em"]) if ant and ant.get("banido_em") else now
    reab_em = now if st == "reabilitado" else None
    db.execute(
        "INSERT OR REPLACE INTO tartaro_modelos("
        "model, status, motivo, categoria_principal, agente_afetado, falhas_24h, timeouts_24h, taxa_ok_7d, "
        "erros_comuns_json, banido_em, atualizado_em, reabilitado_em) "
        "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            mod,
            st,
            motivo[:400],
            (categoria_principal or "")[:60] or None,
            (agente_afetado or "")[:40] or None,
            int(falhas_24h),
            int(timeouts_24h),
            float(taxa_ok_7d),
            json.dumps(list(erros_comuns or [])[:8], ensure_ascii=False),
            ban_em,
            now,
            reab_em,
        ),
    )
    return {"ok": True, "model": mod, "status": st, "motivo": motivo}


def reabilitar_modelo(model: str, motivo: str = "Modelo recuperado na Arena e sem timeouts recentes") -> dict[str, Any]:
    mod = (model or "").strip()
    row = db.one("SELECT * FROM tartaro_modelos WHERE model=?", (mod,))
    if not row:
        return {"ok": False, "error": "modelo não está registrado no Tártaro"}
    if mod.startswith("nvidia/") and "16 GB" in str(motivo or ""):
        from . import forja_nvidia
        if forja_nvidia.esta_falhando_recente(mod):
            return {"ok": False, "error": f"{mod} continua falhando na Forja NVIDIA; aguardar recuperação lá"}
    return banir_modelo(
        mod,
        motivo=motivo,
        categoria_principal=row.get("categoria_principal"),
        agente_afetado=row.get("agente_afetado"),
        falhas_24h=0,
        timeouts_24h=0,
        taxa_ok_7d=float(row.get("taxa_ok_7d") or 100.0),
        status="reabilitado",
    )


def modelos_no_tartaro(*, apenas_banidos: bool = True) -> list[dict[str, Any]]:
    if apenas_banidos:
        rows = db.query("SELECT * FROM tartaro_modelos WHERE status='banido' ORDER BY atualizado_em DESC")
    else:
        rows = db.query("SELECT * FROM tartaro_modelos ORDER BY atualizado_em DESC")
    for r in rows:
        try:
            r["erros_comuns"] = json.loads(r.get("erros_comuns_json") or "[]")
        except Exception:
            r["erros_comuns"] = []
    return rows


def sincronizar_historico(*, limite: int = 1200) -> dict[str, Any]:
    """Ingere falhas reais de `ai_tasks`, `atlas_ocorrencias`, `panteao_acoes`, `wa_outbox` e `webhook_queue`."""
    inseridos = 0
    batch_counts: dict[str, int] = {}

    # 1. Falhas da Fila de IA (`ai_tasks`)
    tasks = db.query(
        "SELECT t.task_id, t.app, t.category, t.title, t.model, t.error, t.created_at, t.duration_s, t.prompt_chars, "
        "io.meta AS io_meta "
        "FROM ai_tasks t LEFT JOIN ai_task_io io ON io.task_id = t.task_id "
        "WHERE t.status = 'failed' ORDER BY t.created_at DESC LIMIT ?",
        (int(limite),),
    )
    for r in tasks:
        num_ctx = None
        caller = None
        try:
            meta_d = json.loads(r.get("io_meta") or "{}") if r.get("io_meta") else {}
            if isinstance(meta_d, dict):
                num_ctx = meta_d.get("num_ctx")
                caller = meta_d.get("caller")
        except Exception:
            pass
        ag = _deduzir_agente("ai_queue", caller, category=r.get("category"), app=r.get("app"))
        registrar_erro(
            origem="ai_queue",
            agente=ag,
            app=r.get("app"),
            modelo=r.get("model"),
            task_id=r.get("task_id"),
            acao_origem=f"{r.get('category') or 'general'}:{r.get('title') or ''}",
            erro_bruto=r.get("error") or "ai_task failed sem error",
            prompt_chars=r.get("prompt_chars"),
            num_ctx=num_ctx,
            duracao_s=r.get("duration_s"),
            criado_em=float(r.get("created_at") or time.time()),
            capturar_infra=False,
            _batch_counts=batch_counts,
        )
        inseridos += 1

    # 2. Ocorrências do Atlas (`atlas_ocorrencias`)
    ocorr = db.query(
        "SELECT erro_id, tipo, app, alvo, severidade, resumo, causa_raiz, modelo, task_id, atualizado_em "
        "FROM atlas_ocorrencias ORDER BY atualizado_em DESC LIMIT 200"
    )
    for o in ocorr:
        registrar_erro(
            origem="atlas",
            agente="atlas",
            app=o.get("app"),
            modelo=o.get("modelo"),
            task_id=o.get("task_id"),
            acao_origem=f"{o.get('tipo')}:{o.get('alvo')}",
            erro_bruto=f"{o.get('resumo') or ''} | causa={o.get('causa_raiz') or '-'}",
            severidade=o.get("severidade"),
            criado_em=float(o.get("atualizado_em") or time.time()),
            capturar_infra=False,
            _batch_counts=batch_counts,
        )
        inseridos += 1

    # 3. Erros do Panteão (`panteao_acoes`)
    p_erros = db.query(
        "SELECT agente, tipo, app, alvo, severidade, detalhe, modelo, task_id, delegacao_id, atualizado_em "
        "FROM panteao_acoes WHERE status='erro' ORDER BY atualizado_em DESC LIMIT 200"
    )
    for p in p_erros:
        registrar_erro(
            origem="panteao",
            agente=p.get("agente"),
            app=p.get("app"),
            modelo=p.get("modelo"),
            task_id=p.get("task_id"),
            delegacao_id=p.get("delegacao_id"),
            acao_origem=f"{p.get('tipo')}:{p.get('alvo')}",
            erro_bruto=p.get("detalhe") or "erro em ação do Panteão",
            severidade=p.get("severidade"),
            criado_em=float(p.get("atualizado_em") or time.time()),
            capturar_infra=False,
            _batch_counts=batch_counts,
        )
        inseridos += 1

    # 4. Mensagens mortas WhatsApp & Webhooks
    wa_mortos = db.query(
        "SELECT envio_id, app, kind, last_error, updated_at FROM wa_outbox WHERE status='morto' ORDER BY updated_at DESC LIMIT 100"
    )
    for w in wa_mortos:
        registrar_erro(
            origem="wa_outbox",
            agente="hermes",
            app=w.get("app"),
            acao_origem=f"wa_outbox:{w.get('kind')}",
            erro_bruto=w.get("last_error") or "mensagem WhatsApp morta após tentativas",
            criado_em=float(w.get("updated_at") or time.time()),
            capturar_infra=False,
            _batch_counts=batch_counts,
        )
        inseridos += 1

    wh_mortos = db.query(
        "SELECT event_id, app, last_error, updated_at FROM webhook_queue WHERE status='dead' ORDER BY updated_at DESC LIMIT 100"
    )
    for wh in wh_mortos:
        registrar_erro(
            origem="webhook",
            agente="hermes",
            app=wh.get("app"),
            acao_origem="webhook_dead",
            erro_bruto=wh.get("last_error") or "webhook morto",
            criado_em=float(wh.get("updated_at") or time.time()),
            capturar_infra=False,
            _batch_counts=batch_counts,
        )
        inseridos += 1

    return {"ok": True, "fontes_lidas": inseridos}


def dossie_llms(*, dias: int = 30) -> dict[str, Any]:
    """Constrói o Dossiê Vivo das LLMs: o que cada modelo erra, em qual agente, taxa real e mitigação."""
    agora = time.time()
    desde = agora - max(1, int(dias)) * 86400

    stats_tasks = db.query(
        "SELECT model, COUNT(*) AS total, "
        "SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) AS ok, "
        "SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) AS falhas, "
        "AVG(CASE WHEN status='failed' THEN duration_s END) AS dur_falha_s "
        "FROM ai_tasks WHERE created_at >= ? AND COALESCE(model, '') != '' "
        "GROUP BY model ORDER BY falhas DESC, total DESC LIMIT 40",
        (desde,),
    )
    task_map = {str(r["model"]): r for r in stats_tasks}

    erros_mod = db.query(
        "SELECT modelo, categoria_erro, agente, SUM(ocorrencias) AS qtd, MAX(motivo) AS exemplo_motivo "
        "FROM tartaro_erros WHERE atualizado_em >= ? AND COALESCE(modelo, '') != '' "
        "GROUP BY modelo, categoria_erro, agente ORDER BY qtd DESC",
        (desde,),
    )

    por_modelo: dict[str, dict[str, Any]] = {}
    for mod, st in task_map.items():
        ok = int(st.get("ok") or 0)
        fal = int(st.get("falhas") or 0)
        den = ok + fal
        taxa_ok = round((ok / den) * 100.0, 1) if den else 100.0
        por_modelo[mod] = {
            "model": mod,
            "total_chamadas": int(st.get("total") or 0),
            "ok": ok,
            "falhas_fila": fal,
            "taxa_ok_pct": taxa_ok,
            "duracao_media_falha_s": round(float(st.get("dur_falha_s") or 0.0), 1),
            "erros_tartaro": 0,
            "principais_categorias": [],
            "agentes_afetados": [],
            "recomendacao": "",
            "no_tartaro": False,
        }

    cats_por_mod: dict[str, dict[str, int]] = {}
    ags_por_mod: dict[str, dict[str, int]] = {}
    ex_por_mod: dict[str, str] = {}
    for r in erros_mod:
        mod = str(r.get("modelo") or "").strip()
        if not mod:
            continue
        qtd = int(r.get("qtd") or 0)
        cat = str(r.get("categoria_erro") or "desconhecido")
        ag = str(r.get("agente") or "desconhecido")
        if mod not in por_modelo:
            por_modelo[mod] = {
                "model": mod,
                "total_chamadas": 0,
                "ok": 0,
                "falhas_fila": 0,
                "taxa_ok_pct": 0.0,
                "duracao_media_falha_s": 0.0,
                "erros_tartaro": 0,
                "principais_categorias": [],
                "agentes_afetados": [],
                "recomendacao": "",
                "no_tartaro": False,
            }
        por_modelo[mod]["erros_tartaro"] += qtd
        cats_por_mod.setdefault(mod, {})[cat] = cats_por_mod.get(mod, {}).get(cat, 0) + qtd
        ags_por_mod.setdefault(mod, {})[ag] = ags_por_mod.get(mod, {}).get(ag, 0) + qtd
        if mod not in ex_por_mod and r.get("exemplo_motivo"):
            ex_por_mod[mod] = str(r["exemplo_motivo"])

    banidos = {b["model"]: b for b in modelos_no_tartaro(apenas_banidos=True)}
    fichas: list[dict[str, Any]] = []
    for mod, info in por_modelo.items():
        cats = sorted((cats_por_mod.get(mod) or {}).items(), key=lambda x: -x[1])
        ags = sorted((ags_por_mod.get(mod) or {}).items(), key=lambda x: -x[1])
        info["principais_categorias"] = [{"categoria": c, "qtd": q} for c, q in cats[:4]]
        info["agentes_afetados"] = [{"agente": a, "qtd": q} for a, q in ags[:4]]
        top_cat = cats[0][0] if cats else None
        info["recomendacao"] = _RECOMENDACOES_CAT.get(top_cat or "", "Monitorar latência e formato JSON.")
        info["exemplo_motivo"] = ex_por_mod.get(mod, "")
        info["no_tartaro"] = mod in banidos
        if info["erros_tartaro"] > 0 or info["falhas_fila"] > 0 or info["no_tartaro"]:
            fichas.append(info)

    fichas.sort(key=lambda x: (-int(x["no_tartaro"]), -(x["erros_tartaro"] + x["falhas_fila"]), x["taxa_ok_pct"]))
    return {
        "gerado_em": agora,
        "janela_dias": dias,
        "modelos_banidos": list(banidos.values()),
        "total_modelos_com_erro": len(fichas),
        "modelos": fichas[:25],
    }


def contexto_llms_para_agente(
    agente: str,
    *,
    modelo_atual: str | None = None,
    max_chars: int = 900,
) -> str:
    """Resumo enxuto de LLMs e erros conhecidos do 🌋 Tártaro para injeção automática no prompt do agente."""
    ag = (agente or "").strip().lower()
    banidos = modelos_no_tartaro(apenas_banidos=True)
    dossie = dossie_llms(dias=30)

    erros_ag = db.query(
        "SELECT categoria_erro, modelo, SUM(ocorrencias) AS qtd, MAX(motivo) AS mot "
        "FROM tartaro_erros WHERE agente=? GROUP BY categoria_erro, modelo ORDER BY qtd DESC LIMIT 4",
        (ag,),
    )

    linhas: list[str] = [
        f"[DOSSIÊ DO 🌋 TÁRTARO — LLMs & ERROS CONHECIDOS (agente: {ag})]",
        "Cadeia obrigatória: N1 (você, Fila IA) -> N2 (agy) -> N3 (claude-code, exclusivo do N2 agy).",
    ]
    if banidos:
        b_txt = ", ".join(f"{b['model']} ({b.get('categoria_principal') or 'instavel'})" for b in banidos[:4])
        linhas.append(f"- Modelos banidos no Tártaro (não sugerir): {b_txt}.")

    if modelo_atual:
        f_mod = next((m for m in dossie["modelos"] if m["model"] == modelo_atual), None)
        if f_mod:
            cats = ", ".join(f"{c['categoria']}({c['qtd']})" for c in f_mod["principais_categorias"][:2])
            linhas.append(
                f"- Sua arma atual `{modelo_atual}` (ok={f_mod['taxa_ok_pct']}%): erros={cats or 'nenhum'}. Dica: {f_mod['recomendacao']}"
            )

    if erros_ag:
        ag_txt = "; ".join(
            f"{e['categoria_erro']} em {e.get('modelo') or 'n/a'} ({e['qtd']}x)"
            for e in erros_ag[:3]
        )
        linhas.append(f"- Histórico de falhas deste agente ({ag}): {ag_txt}.")
    elif dossie["modelos"]:
        top_glob = "; ".join(
            f"{m['model']}->{m['principais_categorias'][0]['categoria'] if m['principais_categorias'] else 'falha'}"
            for m in dossie["modelos"][:3]
        )
        linhas.append(f"- Principais armadilhas recentes das LLMs: {top_glob}.")

    linhas.append("[FIM DO DOSSIÊ DO TÁRTARO]")
    bloco = "\n".join(linhas)
    if len(bloco) <= max_chars:
        return bloco
    corte = max(120, max_chars - 30)
    return bloco[:corte].rstrip() + "\n[FIM DO DOSSIÊ DO TÁRTARO]"


def gerar_documento_tartaro_llms() -> dict[str, Any]:
    """Grava `docs/TARTARO_LLMS.md` com o mapa completo das LLMs e o que elas erram."""
    d = dossie_llms(dias=30)
    res = resumo_tartaro()
    linhas = [
        "# 🌋 Tártaro — Dossiê Completo de Erros e Comportamento das LLMs",
        "",
        "> Atualizado automaticamente a partir de `tartaro_erros`, `tartaro_modelos` e `ai_tasks`.",
        "",
        f"- **Erros catalogados no Tártaro:** {res['total_erros_unicos']} registros ({res['total_ocorrencias']} ocorrências totais)",
        f"- **Modelos banidos no Tártaro:** {len(d['modelos_banidos'])}",
        "",
        "## Modelos Banidos (ex-Quarentena)",
    ]
    if d["modelos_banidos"]:
        for b in d["modelos_banidos"]:
            linhas.append(f"- **`{b['model']}`** — motivo: {b['motivo']} (falhas 24h={b['falhas_24h']}, timeouts 24h={b['timeouts_24h']}, ok 7d={b['taxa_ok_7d']}%)")
    else:
        linhas.append("- Nenhum modelo banido no momento.")

    linhas.extend(["", "## Mapa das LLMs e O Que Elas Erram (30d)", "", "| Modelo | Chamadas | Acerto | Erros Tártaro | Principais Falhas | Recomendação |", "|---|---|---|---|---|---|"])
    for m in d["modelos"][:20]:
        cats = ", ".join(f"{c['categoria']} ({c['qtd']})" for c in m["principais_categorias"][:3]) or "-"
        linhas.append(f"| `{m['model']}` | {m['total_chamadas']} | {m['taxa_ok_pct']}% | {m['erros_tartaro']} | {cats} | {m['recomendacao']} |")

    linhas.extend(["", "## Cadeia Oficial de Escalonamento", "- **N1 (Local / Fila IA)** -> **N2 (`agy`)** -> **N3 (`claude-code`, exclusivo do N2 `agy`)**."])
    DOC_TARTARO_LLMS.parent.mkdir(parents=True, exist_ok=True)
    DOC_TARTARO_LLMS.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return {"ok": True, "arquivo": str(DOC_TARTARO_LLMS), "modelos": len(d["modelos"])}


def resolver_erro(erro_id: str, resolucao: str = "") -> dict[str, Any]:
    """Marca um erro do 🌋 Tártaro como resolvido e opcionalmente registra a resolução no contexto."""
    row = db.one("SELECT erro_id, contexto_json FROM tartaro_erros WHERE erro_id=?", (erro_id,))
    if not row:
        return {"ok": False, "error": "erro não encontrado no Tártaro"}
    now = time.time()
    ctx_str = None
    res_txt = (resolucao or "").strip()[:400]
    if res_txt:
        try:
            ctx = json.loads(row.get("contexto_json") or "{}")
            if not isinstance(ctx, dict):
                ctx = {}
        except Exception:
            ctx = {}
        ctx["resolucao"] = res_txt
        ctx_str = json.dumps(ctx, ensure_ascii=False)[:2000]
    db.execute(
        "UPDATE tartaro_erros SET status='resolvido', resolvido_em=?, "
        "contexto_json=COALESCE(?, contexto_json) WHERE erro_id=?",
        (now, ctx_str, erro_id),
    )
    return {"ok": True, "erro_id": erro_id, "status": "resolvido"}


def listar_erros(
    *,
    categoria: str | None = None,
    modelo: str | None = None,
    agente: str | None = None,
    app: str | None = None,
    status: str | None = None,
    severidade: str | None = None,
    origem: str | None = None,
    q: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    clausulas, params = [], []
    if categoria:
        clausulas.append("categoria_erro = ?")
        params.append(categoria)
    if modelo:
        clausulas.append("modelo = ?")
        params.append(modelo)
    if agente:
        clausulas.append("agente = ?")
        params.append(agente)
    if app:
        clausulas.append("app = ?")
        params.append(app)
    if status:
        clausulas.append("status = ?")
        params.append(status)
    if severidade:
        clausulas.append("severidade = ?")
        params.append(severidade)
    if origem:
        clausulas.append("origem = ?")
        params.append(origem)
    q_txt = (q or "").strip().lower()
    if q_txt:
        like = f"%{q_txt}%"
        clausulas.append(
            "(LOWER(COALESCE(motivo,'')) LIKE ? OR LOWER(COALESCE(erro_bruto,'')) LIKE ? "
            "OR LOWER(COALESCE(modelo,'')) LIKE ? OR LOWER(COALESCE(agente,'')) LIKE ? "
            "OR LOWER(COALESCE(app,'')) LIKE ? OR LOWER(COALESCE(acao_origem,'')) LIKE ?)"
        )
        params.extend([like, like, like, like, like, like])
    where = (" WHERE " + " AND ".join(clausulas)) if clausulas else ""
    params.append(int(limit))
    return db.query(f"SELECT * FROM tartaro_erros{where} ORDER BY atualizado_em DESC LIMIT ?", tuple(params))


def obter_erro(erro_id: str) -> dict[str, Any] | None:
    row = db.one("SELECT * FROM tartaro_erros WHERE erro_id=?", (erro_id,))
    if row and row.get("contexto_json"):
        try:
            row["contexto"] = json.loads(row["contexto_json"])
        except Exception:
            row["contexto"] = {}
    return row


def dar_baixa(horas: float = 24.0) -> list[str]:
    """Dá como mortos (`ignorado`, nada é apagado) os erros abertos sem repetir há mais de `horas`.
    Quem voltar a acontecer reabre sozinho. Devolve os `erro_id`, para `desfazer_baixa`."""
    corte = time.time() - horas * 3600
    ids = [r["erro_id"] for r in db.query(
        "SELECT erro_id FROM tartaro_erros WHERE status='aberto' AND atualizado_em<=?", (corte,))]
    agora = time.time()
    for i in range(0, len(ids), 500):
        lote = ids[i:i + 500]
        db.execute(f"UPDATE tartaro_erros SET status='ignorado', resolvido_em=? WHERE status='aberto' "
                   f"AND erro_id IN ({','.join('?' * len(lote))})", (agora, *lote))
    return ids


def desfazer_baixa(ids: list[str]) -> None:
    for i in range(0, len(ids), 500):
        lote = ids[i:i + 500]
        db.execute(f"UPDATE tartaro_erros SET status='aberto', resolvido_em=NULL WHERE status='ignorado' "
                   f"AND erro_id IN ({','.join('?' * len(lote))})", tuple(lote))


def resumo_tartaro() -> dict[str, Any]:
    tot = db.one("SELECT COUNT(*) AS unicos, COALESCE(SUM(ocorrencias), 0) AS ocorr FROM tartaro_erros") or {}
    abertos = db.one("SELECT COUNT(*) AS n FROM tartaro_erros WHERE status NOT IN ('resolvido','ignorado')") or {}
    por_cat = db.query(
        "SELECT categoria_erro, COUNT(*) AS unicos, COALESCE(SUM(ocorrencias), 0) AS ocorr "
        "FROM tartaro_erros GROUP BY categoria_erro ORDER BY ocorr DESC LIMIT 20"
    )
    por_sev = db.query(
        "SELECT COALESCE(severidade, 'media') AS severidade, COUNT(*) AS unicos, COALESCE(SUM(ocorrencias), 0) AS ocorr "
        "FROM tartaro_erros GROUP BY severidade ORDER BY ocorr DESC"
    )
    por_mod = db.query(
        "SELECT COALESCE(modelo, 'sem_modelo') AS modelo, COUNT(*) AS unicos, COALESCE(SUM(ocorrencias), 0) AS ocorr "
        "FROM tartaro_erros GROUP BY modelo ORDER BY ocorr DESC LIMIT 15"
    )
    por_ag = db.query(
        "SELECT COALESCE(agente, 'desconhecido') AS agente, COUNT(*) AS unicos, COALESCE(SUM(ocorrencias), 0) AS ocorr "
        "FROM tartaro_erros GROUP BY agente ORDER BY ocorr DESC LIMIT 15"
    )
    por_app = db.query(
        "SELECT COALESCE(app, 'sem_app') AS app, COUNT(*) AS unicos, COALESCE(SUM(ocorrencias), 0) AS ocorr "
        "FROM tartaro_erros GROUP BY app ORDER BY ocorr DESC LIMIT 15"
    )
    recentes = listar_erros(limit=20)
    banidos = modelos_no_tartaro(apenas_banidos=True)
    todos_mods = modelos_no_tartaro(apenas_banidos=False)
    return {
        "nome": "🌋 Tártaro",
        "total_erros_unicos": int(tot.get("unicos") or 0),
        "total_ocorrencias": int(tot.get("ocorr") or 0),
        "erros_abertos": int(abertos.get("n") or 0),
        "modelos_banidos": len(banidos),
        "modelos_tartaro": banidos,
        "modelos_todos": todos_mods,
        "por_categoria": por_cat,
        "por_severidade": por_sev,
        "por_modelo": por_mod,
        "por_agente": por_ag,
        "por_app": por_app,
        "recentes": recentes,
    }
