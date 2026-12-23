"""Enxoval Oficial dos Agentes & Cadeia Estrita de Escalonamento: N1 -> N2 (agy) -> N3 (claude-code).

Regras inegociáveis:
1. Todo agente N1 (Olimpo, 14 Guardiões e 5 Semideuses) executa localmente via Fila de IA (Ollama) com
   seu Manual `.md` e o Dossiê Vivo do Tártaro (LLMs e o que elas erram).
2. Quando um agente N1 esgota suas tentativas de autocura, ele delega EXCLUSIVAMENTE para o seu parceiro N2
   na fila `atlas_delegacoes`, executada pelo `agy` (`scripts/rodar_n2.sh`).
3. O N3 (`claude-code`, via `scripts/rodar_n3.sh`) é EXCLUSIVO do N2 (`agy`): nenhum agente N1 pode pular
   para o N3 diretamente. Qualquer tentativa fora do N2 (`agy`) é bloqueada e registrada no Tártaro.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any

from . import audit, db

ROOT_GW = Path(__file__).resolve().parent.parent
N2_SCRIPT = ROOT_GW / "scripts" / "rodar_n2.sh"
N3_SCRIPT = ROOT_GW / "scripts" / "rodar_n3.sh"
N3_STATE = ROOT_GW / "logs" / "panteao_n3_estado.json"
N3_LOCK = ROOT_GW / "logs" / "panteao_n3.lock"
AGY_BIN = Path.home() / ".local" / "bin" / "agy"
CLAUDE_BIN = Path.home() / ".local" / "bin" / "claude"

CAMADAS_ESCALONAMENTO: dict[str, dict[str, Any]] = {
    "N1": {
        "nivel": "N1",
        "nome": "Guardiões, Olimpo & Semideuses",
        "executor": "ollama_fila",
        "descricao": "Agentes locais 24/7 operando exclusivamente pela Fila de IA do Gateway.",
        "pode_delegar_para": ["N2"],
        "pode_escalar_n3": False,
    },
    "N2": {
        "nivel": "N2",
        "nome": "Conselho N2 (agy)",
        "executor": "agy",
        "binario": str(AGY_BIN),
        "script": "scripts/rodar_n2.sh",
        "descricao": "Única camada autorizada a receber delegações N1 e acionar o N3 (claude-code) quando esgotar as soluções.",
        "recebe_de": ["N1"],
        "pode_delegar_para": ["N3"],
        "pode_escalar_n3": True,
    },
    "N3": {
        "nivel": "N3",
        "nome": "Oráculo N3 (claude-code)",
        "executor": "claude-code",
        "binario": str(CLAUDE_BIN),
        "script": "scripts/rodar_n3.sh",
        "descricao": "Última instância arquitetural exclusiva do N2 (agy). Bloqueada para chamadas diretas de N1.",
        "recebe_exclusivamente_de": "N2 (agy)",
        "aceita_n1_direto": False,
        "pode_escalar_n3": False,
    },
}

_SEMIDEUS_META: tuple[dict[str, Any], ...] = (
    {
        "id": "orfeu",
        "app": "falador",
        "nome": "Orfeu",
        "icone": "🎵",
        "papel": "Semideus do Falador (Roteiros, Voz Neural, Lip-Sync, Copa e Remotion)",
        "parceiro_n2_id": "conselho_n2",
        "parceiro_n2_nome": "Conselho N2 (agy)",
        "parceiro_n2_icone": "⚡",
        "arma_funcao": "sdd_spec",
        "faixa_ideal": "7B–14B",
    },
    {
        "id": "perseu",
        "app": "investigador",
        "nome": "Perseu",
        "icone": "🔭",
        "papel": "Semideus do Investigador (Fontes, Cruzamento e Síntese)",
        "parceiro_n2_id": "conselho_n2",
        "parceiro_n2_nome": "Conselho N2 (agy)",
        "parceiro_n2_icone": "⚡",
        "arma_funcao": "sdd_spec",
        "faixa_ideal": "7B–14B",
    },
    {
        "id": "pegaso",
        "app": "pilulas",
        "nome": "Pégaso",
        "icone": "🪽",
        "papel": "Semideus de Pílulas / Instagram (Conteúdo Curto e Publicação)",
        "parceiro_n2_id": "conselho_n2",
        "parceiro_n2_nome": "Conselho N2 (agy)",
        "parceiro_n2_icone": "⚡",
        "arma_funcao": "sdd_spec",
        "faixa_ideal": "7B–14B",
    },
    {
        "id": "dedalo",
        "app": "obsidian-graph",
        "nome": "Dédalo",
        "icone": "🕸️",
        "papel": "Semideus do Obsidian Graph (Grafo de Conhecimento e Busca Semântica)",
        "parceiro_n2_id": "conselho_n2",
        "parceiro_n2_nome": "Conselho N2 (agy)",
        "parceiro_n2_icone": "⚡",
        "arma_funcao": "sdd_spec",
        "faixa_ideal": "7B–14B",
    },
    {
        "id": "quiron",
        "app": "gateway",
        "nome": "Quíron",
        "icone": "🏹",
        "papel": "Semideus do Gateway (Hub Central, APIs e Orquestração)",
        "parceiro_n2_id": "conselho_n2",
        "parceiro_n2_nome": "Conselho N2 (agy)",
        "parceiro_n2_icone": "⚡",
        "arma_funcao": "sdd_spec",
        "faixa_ideal": "7B–14B",
    },
    {
        "id": "talos",
        "app": "mac-mini",
        "nome": "Talos",
        "icone": "🗿",
        "papel": "Semideus do Mac mini (Memória, Swap, Disco, Energia e Freio da Fila)",
        "parceiro_n2_id": "conselho_n2",
        "parceiro_n2_nome": "Conselho N2 (agy)",
        "parceiro_n2_icone": "⚡",
        "arma_funcao": "sdd_spec",
        "faixa_ideal": "7B–14B",
    },
)


def _construir_enxoval() -> list[dict[str, Any]]:
    from . import panteao, prometeu

    fichas: list[dict[str, Any]] = []

    # 1. Master Orquestrador (N1)
    p_olimpo = prometeu.PERFIS_ARMAS_AGENTE.get("olimpo", {})
    fichas.append({
        "id": "olimpo",
        "nome": "Olimpo",
        "icone": "👑",
        "categoria": "master",
        "app": "gateway",
        "nivel": "N1",
        "executor": "ollama_fila",
        "papel": "Agente Master Orquestrador (OpenBot, Painel e Roteamento do Panteão)",
        "delegacao_destino": "N2",
        "executor_n2": "agy",
        "parceiro_n2_id": "conselho_n2",
        "parceiro_n2_nome": "Conselho N2",
        "parceiro_n2_icone": "⚖️",
        "pode_escalar_n3": False,
        "acesso_n3": "bloqueado (exclusivo do N2 agy)",
        "playbook": "docs/playbooks/olimpo.md",
        "arma_funcao": p_olimpo.get("funcao", "triagem_json"),
        "faixa_ideal": p_olimpo.get("faixa_ideal", "3B–7B"),
        "contexto_tartaro_ativo": True,
    })

    # 2. Os 14 Guardiões (N1 -> Parceiro N2 via agy)
    for ag_id in panteao.ORDEM_PANTEAO:
        meta = panteao.PANTEAO[ag_id]
        perf = prometeu.PERFIS_ARMAS_AGENTE.get(ag_id, {})
        fichas.append({
            "id": ag_id,
            "nome": meta["nome"],
            "icone": meta["icone"],
            "categoria": "guardiao",
            "app": "gateway",
            "nivel": "N1",
            "executor": "ollama_fila",
            "papel": f"{meta['epiteto']} — {meta['dominio']}",
            "delegacao_destino": "N2",
            "executor_n2": "agy",
            "parceiro_n2_id": meta["n2_id"],
            "parceiro_n2_nome": meta["n2_nome"],
            "parceiro_n2_icone": meta["n2_icone"],
            "pode_escalar_n3": False,
            "acesso_n3": f"bloqueado (delega para {meta['n2_nome']} no agy)",
            "playbook": f"docs/playbooks/{ag_id}.md",
            "arma_funcao": perf.get("funcao", "triagem_json"),
            "faixa_ideal": perf.get("faixa_ideal", "3B–7B"),
            "contexto_tartaro_ativo": True,
        })

    # 3. Os 5 Semideuses (N1 -> Conselho N2 via agy)
    for sm in _SEMIDEUS_META:
        fichas.append({
            "id": sm["id"],
            "nome": sm["nome"],
            "icone": sm["icone"],
            "categoria": "semideus",
            "app": sm["app"],
            "nivel": "N1",
            "executor": "ollama_fila",
            "papel": sm["papel"],
            "delegacao_destino": "N2",
            "executor_n2": "agy",
            "parceiro_n2_id": sm["parceiro_n2_id"],
            "parceiro_n2_nome": sm["parceiro_n2_nome"],
            "parceiro_n2_icone": sm["parceiro_n2_icone"],
            "pode_escalar_n3": False,
            "acesso_n3": "bloqueado (delega para Conselho N2 no agy)",
            "playbook": "docs/playbooks/semideus.md",
            "arma_funcao": sm["arma_funcao"],
            "faixa_ideal": sm["faixa_ideal"],
            "contexto_tartaro_ativo": True,
        })

    # 4. Camada N2 (agy — único autorizado a acionar N3)
    fichas.append({
        "id": "conselho_n2",
        "nome": "Conselho N2",
        "icone": "⚡",
        "categoria": "camada_n2",
        "app": "gateway",
        "nivel": "N2",
        "executor": "agy",
        "papel": "Engenharia Autônoma N2 (14 Parceiros Mitológicos via agy headless)",
        "delegacao_destino": "N3",
        "executor_n2": "agy",
        "parceiro_n2_id": "oraculo_n3",
        "parceiro_n2_nome": "Oráculo N3 (claude-code)",
        "parceiro_n2_icone": "🏛️",
        "pode_escalar_n3": True,
        "acesso_n3": "exclusivo (único autorizado a escalar para claude-code)",
        "playbook": "scripts/rodar_n2.sh",
        "arma_funcao": "codigo_patch",
        "faixa_ideal": "agy",
        "contexto_tartaro_ativo": True,
    })

    # 5. Camada N3 (claude-code — exclusivo do N2 agy)
    fichas.append({
        "id": "oraculo_n3",
        "nome": "Oráculo N3",
        "icone": "🏛️",
        "categoria": "camada_n3",
        "app": "gateway",
        "nivel": "N3",
        "executor": "claude-code",
        "papel": "Última Instância Arquitetural (exclusiva do N2 agy via claude-code)",
        "delegacao_destino": None,
        "executor_n2": "agy",
        "parceiro_n2_id": None,
        "parceiro_n2_nome": None,
        "parceiro_n2_icone": None,
        "pode_escalar_n3": False,
        "acesso_n3": "destino_final (recebe apenas do N2 agy)",
        "playbook": "scripts/rodar_n3.sh",
        "arma_funcao": "arquitetura_n3",
        "faixa_ideal": "claude-code",
        "contexto_tartaro_ativo": True,
    })

    return fichas


def listar_enxoval() -> list[dict[str, Any]]:
    return _construir_enxoval()


def ficha_agente(agente_id: str) -> dict[str, Any] | None:
    chave = (agente_id or "").strip().lower()
    for f in _construir_enxoval():
        if f["id"] == chave or f.get("app") == chave and f["categoria"] == "semideus":
            return f
    return None


def regra_cadeia_markdown(agente_id: str) -> str:
    """Bloco oficial do Enxoval para embutir em todo playbook `.md`."""
    ag = (agente_id or "").strip().lower()
    f = ficha_agente(ag)
    if not f:
        n2_txt = "Conselho N2 (`agy`)"
        nome_txt = ag
    else:
        nome_txt = f"{f['icone']} {f['nome']}"
        n2_txt = f"{f['parceiro_n2_icone']} {f['parceiro_n2_nome']} (`agy`)" if f.get("parceiro_n2_nome") else "Conselho N2 (`agy`)"
    return (
        "## Enxoval & Cadeia N1 -> N2 (agy) -> N3 (claude-code)\n"
        f"- **Identidade:** {nome_txt} · Nível `{f['nivel'] if f else 'N1'}` · Executor local via Fila de IA.\n"
        f"- **Delegação N2 obrigatória:** se a autocura N1 falhar, delegue exclusivamente para {n2_txt}.\n"
        "- **Bloqueio estrito N3:** nenhum agente N1 chama o N3 (`claude-code`). Somente o N2 (`agy`) pode escalar para `claude-code`.\n"
        "- **Contexto do 🌋 Tártaro:** consulte o dossiê de erros de LLMs injetado no prompt antes de escolher retry, contexto ou delegação.\n"
    )


def validar_escalonamento_n3(
    solicitante_nivel: str,
    solicitante_executor: str,
    delegacao_id: str | None,
) -> dict[str, Any]:
    """Garante que SOMENTE o N2 (`agy`) pode escalar para o N3 (`claude-code`)."""
    nivel = (solicitante_nivel or "").strip().upper()
    executor = (solicitante_executor or "").strip().lower()
    did = (delegacao_id or "").strip()

    if nivel != "N2" or executor != "agy" or not did:
        motivo = (
            f"Acesso N3 (claude-code) bloqueado: solicitante_nivel={nivel or '?'} "
            f"solicitante_executor={executor or '?'} delegacao_id={did or '-'}. "
            "Somente o N2 (agy) com delegação válida pode escalar para o N3."
        )
        audit.record("enxoval", "escalonamento_n3_bloqueado", target=did or nivel, kind=executor or "desconhecido", status="denied", error=motivo)
        try:
            from . import tartaro
            tartaro.registrar_erro(
                origem="enxoval",
                agente=executor or nivel.lower() or "desconhecido",
                delegacao_id=did or None,
                categoria_erro="escalonamento_bloqueado",
                severidade="alta",
                motivo=motivo,
                erro_bruto=motivo,
                acao_origem="validar_escalonamento_n3",
            )
        except Exception:
            pass
        raise PermissionError(motivo)

    deleg = db.one("SELECT * FROM atlas_delegacoes WHERE delegacao_id=?", (did,))
    if not deleg:
        motivo = f"Delegação N2 '{did}' não encontrada; N3 exige delegação N2 ativa."
        audit.record("enxoval", "escalonamento_n3_bloqueado", target=did, kind="agy", status="denied", error=motivo)
        raise PermissionError(motivo)
    if deleg.get("status") in ("concluida", "rejeitada"):
        raise ValueError(f"Delegação N2 '{did}' já encerrada ({deleg.get('status')}).")
    return deleg


def _n2_parceiro_de(origem: str) -> str:
    from . import panteao
    org = (origem or "").strip().lower()
    if org in panteao.PANTEAO:
        m = panteao.PANTEAO[org]
        return f"{m['n2_icone']} {m['n2_nome']}"
    return "⚡ Conselho N2"


def escalar_para_n3(
    *,
    delegacao_id: str,
    solicitante_nivel: str,
    solicitante_executor: str,
    motivo_escalonamento: str,
    tentativas_n2: str,
    titulo: str | None = None,
    erro_id: str | None = None,
    dossie_erro: str = "",
) -> dict[str, Any]:
    """Cria escalonamento oficial N2 (agy) -> N3 (claude-code), idempotente por `delegacao_id`."""
    deleg = validar_escalonamento_n3(solicitante_nivel, solicitante_executor, delegacao_id)
    mot = (motivo_escalonamento or "").strip()
    tent = (tentativas_n2 or "").strip()
    if len(mot) < 8:
        raise ValueError("motivo_escalonamento obrigatório (mínimo 8 caracteres)")
    if len(tent) < 8:
        raise ValueError("tentativas_n2 obrigatório (descreva o que o agy tentou em N2)")

    agora = time.time()
    existente = db.one(
        "SELECT * FROM n3_escalonamentos WHERE delegacao_id=? AND status IN ('pendente', 'em_andamento') ORDER BY atualizado_em DESC LIMIT 1",
        (delegacao_id,),
    )
    if existente:
        db.execute(
            "UPDATE n3_escalonamentos SET motivo_escalonamento=?, tentativas_n2=?, dossie_erro=COALESCE(NULLIF(?, ''), dossie_erro), atualizado_em=? WHERE escalonamento_id=?",
            (mot[:1500], tent[:1500], (dossie_erro or "")[:3000], agora, existente["escalonamento_id"]),
        )
        return {"ok": True, "duplicado": True, **existente, "motivo_escalonamento": mot[:1500], "tentativas_n2": tent[:1500]}

    eid = hashlib.sha256(f"n3|{delegacao_id}|{int(agora // 3600)}".encode("utf-8")).hexdigest()[:16]
    origem = str(deleg.get("origem") or "atlas")
    parceiro = _n2_parceiro_de(origem)
    app_nome = deleg.get("app")
    tit = (titulo or deleg.get("titulo") or f"Escalonamento N2->{delegacao_id}")[:180]
    err_fk = None
    if erro_id and db.one("SELECT erro_id FROM tartaro_erros WHERE erro_id=?", (erro_id,)):
        err_fk = erro_id
    elif deleg.get("erro_id") and db.one("SELECT erro_id FROM tartaro_erros WHERE erro_id=?", (deleg["erro_id"],)):
        err_fk = deleg["erro_id"]

    db.execute(
        "INSERT OR REPLACE INTO n3_escalonamentos("
        "escalonamento_id, delegacao_id, erro_id, solicitante_nivel, solicitante_executor, destino_executor, "
        "agente_origem, n2_parceiro, app, titulo, motivo_escalonamento, tentativas_n2, dossie_erro, "
        "status, resolucao_n3, criado_em, atualizado_em, concluido_em) "
        "VALUES(?, ?, ?, 'N2', 'agy', 'claude-code', ?, ?, ?, ?, ?, ?, ?, 'pendente', NULL, ?, ?, NULL)",
        (
            eid,
            delegacao_id,
            err_fk,
            origem,
            parceiro,
            app_nome,
            tit,
            mot[:1500],
            tent[:1500],
            (dossie_erro or "")[:3000] or None,
            agora,
            agora,
        ),
    )
    if err_fk:
        db.execute(
            "UPDATE tartaro_erros SET nivel_atual='N3', status='escalado_n3', atualizado_em=? WHERE erro_id=?",
            (agora, err_fk),
        )
    audit.record("enxoval", "escalado_n3", app=app_nome, target=delegacao_id, ref=eid, kind="agy->claude-code", status="ok")
    return {
        "ok": True,
        "duplicado": False,
        "escalonamento_id": eid,
        "delegacao_id": delegacao_id,
        "erro_id": err_fk,
        "solicitante_nivel": "N2",
        "solicitante_executor": "agy",
        "destino_executor": "claude-code",
        "agente_origem": origem,
        "n2_parceiro": parceiro,
        "app": app_nome,
        "titulo": tit,
        "status": "pendente",
        "criado_em": agora,
    }


def listar_escalonamentos_n3(status: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
    if status:
        return db.query(
            "SELECT * FROM n3_escalonamentos WHERE status=? ORDER BY atualizado_em DESC LIMIT ?",
            (status, limit),
        )
    return db.query("SELECT * FROM n3_escalonamentos ORDER BY atualizado_em DESC LIMIT ?", (limit,))


def atualizar_escalonamento_n3(escalonamento_id: str, status: str, resolucao_n3: str = "") -> dict[str, Any]:
    if status not in ("pendente", "em_andamento", "concluido", "rejeitado"):
        return {"ok": False, "error": "status inválido para N3"}
    row = db.one("SELECT * FROM n3_escalonamentos WHERE escalonamento_id=?", (escalonamento_id,))
    if not row:
        return {"ok": False, "error": "escalonamento N3 não encontrado"}
    agora = time.time()
    conc = agora if status in ("concluido", "rejeitado") else None
    res_txt = (resolucao_n3 or "")[:2000] or None
    db.execute(
        "UPDATE n3_escalonamentos SET status=?, resolucao_n3=?, atualizado_em=?, concluido_em=? WHERE escalonamento_id=?",
        (status, res_txt, agora, conc, escalonamento_id),
    )
    if status == "concluido":
        from . import atlas
        atlas.atualizar_delegacao(row["delegacao_id"], "concluida", f"[N3 claude-code] {resolucao_n3[:1200]}")
        if row.get("erro_id"):
            db.execute(
                "UPDATE tartaro_erros SET status='resolvido', resolvido_em=?, atualizado_em=? WHERE erro_id=?",
                (agora, agora, row["erro_id"]),
            )
    audit.record("enxoval", f"n3_{status}", app=row.get("app"), target=escalonamento_id, ref=row["delegacao_id"], status="ok")
    return {"ok": True, "escalonamento_id": escalonamento_id, "status": status}


def status_n3_claude() -> dict[str, Any]:
    estado_arquivo: dict[str, Any] = {}
    if N3_STATE.is_file():
        try:
            estado_arquivo = json.loads(N3_STATE.read_text(encoding="utf-8"))
        except Exception:
            estado_arquivo = {}
    todos = listar_escalonamentos_n3(limit=100)
    pend = sum(1 for x in todos if x.get("status") in ("pendente", "em_andamento"))
    conc = sum(1 for x in todos if x.get("status") == "concluido")
    return {
        "executor": "claude-code",
        "exclusivo_de": "N2 (agy)",
        "aceita_n1_direto": False,
        "claude_disponivel": CLAUDE_BIN.is_file() and os.access(CLAUDE_BIN, os.X_OK),
        "script_pronto": N3_SCRIPT.is_file() and os.access(N3_SCRIPT, os.X_OK),
        "rodando_agora": N3_LOCK.is_dir(),
        "pendentes": pend,
        "concluidos": conc,
        "total": len(todos),
        "ultima_execucao": estado_arquivo,
    }


def chamar_n3_agora(*, forcar: bool = False) -> dict[str, Any]:
    if N3_LOCK.is_dir():
        return {"ok": True, "status": "ja_rodando", "detalhe": "Oráculo N3 (claude-code) já está em execução."}
    if not (N3_SCRIPT.is_file() and os.access(N3_SCRIPT, os.X_OK)):
        return {"ok": False, "error": f"Script N3 não encontrado/executável: {N3_SCRIPT}"}
    pend = listar_escalonamentos_n3(status="pendente", limit=5)
    if not pend and not forcar:
        return {"ok": True, "status": "ocioso", "detalhe": "Nenhum escalonamento vindo do N2 (agy) pendente."}
    env = dict(os.environ)
    if forcar:
        env["FORCAR_N3"] = "1"
    subprocess.Popen(
        ["/bin/bash", str(N3_SCRIPT)],
        cwd=str(ROOT_GW),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    audit.record("enxoval", "chamar_n3_claude", target="claude-code", kind="agy->n3", status="ok")
    return {"ok": True, "status": "iniciado", "detalhe": "Oráculo N3 (claude-code) disparado para itens do N2 (agy)."}


def resumo_enxoval() -> dict[str, Any]:
    agentes = _construir_enxoval()
    por_cat: dict[str, int] = {}
    for a in agentes:
        c = a["categoria"]
        por_cat[c] = por_cat.get(c, 0) + 1
    return {
        "cadeia": "N1 (Local / Fila IA) -> N2 (agy) -> N3 (claude-code, exclusivo do N2 agy)",
        "regra_n3": "Somente o N2 (agy) pode escalar para o N3 (claude-code); agentes N1 delegam apenas para o N2.",
        "camadas": CAMADAS_ESCALONAMENTO,
        "total_agentes": len(agentes),
        "por_categoria": por_cat,
        "n2_agy_disponivel": AGY_BIN.is_file() and os.access(AGY_BIN, os.X_OK),
        "n3_claude": status_n3_claude(),
        "agentes": agentes,
    }
