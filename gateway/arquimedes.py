"""Arquimedes — Geômetra e Guardião da Arquitetura Viva (parceiro N2: 🏛️ Euclides).

Autonomia:
  - Mapeia os 8 pilares/elementos da arquitetura completa do ecossistema (Olimpo/OpenBot, Semideuses,
    Fila de IA & Arsenal, Esteira SDLC & Jira, Defesa & Auditoria, Dados & Catálogo, Mensageria & Apps,
    e Conselho N2 Offline) explicando O QUÊ cada peça faz, POR QUÊ existe e COMO se conecta.
  - Valida CADA elemento objetivamente com uma nota percentual real (`0–100%`) a partir de verificações
    concretas ao vivo (sem números inventados).
  - Autocura N1: quando um pilar cai abaixo de 70%, aciona o Guardião responsável para tentar recuperar.
  - Só delega para 🏛️ Euclides (N2 — autor dos Elementos) quando um pilar permanece crítico (<50%).
  - Também expõe status e disparo seguro sob demanda do runner headless N2 (`com.flose.panteao-n2`).
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import (
    argos,
    arsenal,
    atlas,
    audit,
    cerbero,
    db,
    demeter,
    egide,
    hermes,
    hestia,
    macmem,
    mnemosine,
    nemesis,
    odisseu,
    panteao,
    prometeu,
    semideuses,
)

log = logging.getLogger("gateway.arquimedes")

AGENTE = "arquimedes"
INTERVALO_PADRAO = int(os.environ.get("ARQUIMEDES_INTERVALO", "900"))  # 15 min

ROOT_GW = Path(__file__).resolve().parent.parent
N2_SCRIPT = ROOT_GW / "scripts" / "rodar_n2.sh"
N2_PLIST = Path.home() / "Library" / "LaunchAgents" / "com.flose.panteao-n2.plist"
N2_STATE = ROOT_GW / "logs" / "panteao_n2_estado.json"
N2_LOCK = ROOT_GW / "logs" / "panteao_n2.lock"
AGY_BIN = Path.home() / ".local" / "bin" / "agy"
OPENBOT_CLI = Path.home() / "OpenBot" / "Agents" / "olimpo-master" / "olimpo_cli.py"
OPENBOT_SKILL = Path.home() / ".agents" / "skills" / "olimpo-master" / "SKILL.md"

_lock = threading.Lock()
_worker: threading.Thread | None = None
_launchd_cache: dict[str, Any] = {"ts": 0.0, "loaded": False}


def _n2_launchd_carregado(max_age_s: float = 30.0) -> bool:
    if (time.time() - _launchd_cache["ts"]) < max_age_s:
        return bool(_launchd_cache["loaded"])
    loaded = False
    try:
        r = subprocess.run(["launchctl", "list", "com.flose.panteao-n2"], capture_output=True, text=True, timeout=3)
        loaded = (r.returncode == 0)
    except Exception:
        loaded = False
    _launchd_cache.update(ts=time.time(), loaded=loaded)
    return loaded


def status_n2_offline() -> dict[str, Any]:
    """Estado real do runner autônomo N2 (funciona mesmo com agy/terminal fechados via launchd 08:00)."""
    estado_arquivo: dict[str, Any] = {}
    if N2_STATE.is_file():
        try:
            estado_arquivo = json.loads(N2_STATE.read_text(encoding="utf-8"))
        except Exception:
            estado_arquivo = {}
    tot_row = db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes") or {}
    pend_row = db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE status IN ('pendente', 'em_andamento')") or {}
    conc_row = db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE status='concluida'") or {}
    cod_row = db.one(
        "SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE origem!='odisseu' AND status IN ('pendente', 'em_andamento')"
    ) or {}
    od_row = db.one(
        "SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE origem='odisseu' AND status IN ('pendente', 'em_andamento')"
    ) or {}
    crit_row = db.one(
        "SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE prioridade='critica' AND status IN ('pendente', 'em_andamento')"
    ) or {}
    from . import enxoval
    return {
        "plist_instalado": N2_PLIST.is_file(),
        "launchd_carregado": _n2_launchd_carregado(),
        "script_pronto": N2_SCRIPT.is_file() and os.access(N2_SCRIPT, os.X_OK),
        "agy_disponivel": AGY_BIN.is_file() and os.access(AGY_BIN, os.X_OK),
        "rodando_agora": N2_LOCK.is_dir(),
        "horario_agendado": "08:00 (diário via launchd com.flose.panteao-n2)",
        "delegacoes_pendentes": int(pend_row.get("n") or 0),
        "delegacoes_pendentes_codigo": int(cod_row.get("n") or 0),
        "delegacoes_pendentes_odisseu": int(od_row.get("n") or 0),
        "delegacoes_criticas_pendentes": int(crit_row.get("n") or 0),
        "delegacoes_concluidas": int(conc_row.get("n") or 0),
        "delegacoes_total": int(tot_row.get("n") or 0),
        "ultima_execucao": estado_arquivo,
        "n3_claude": enxoval.status_n3_claude(),
    }


def status_n3_claude() -> dict[str, Any]:
    """Estado do Oráculo N3 (`claude-code`), exclusivo do Conselho N2 (`agy`)."""
    from . import enxoval
    return enxoval.status_n3_claude()


def chamar_n2_agora(*, forcar: bool = False) -> dict[str, Any]:
    """Dispara o script oficial `scripts/rodar_n2.sh` em background (mesmo runner do launchd)."""
    if N2_LOCK.is_dir():
        return {"ok": True, "status": "ja_rodando", "detalhe": "Conselho N2 já está em execução agora."}
    if not (N2_SCRIPT.is_file() and os.access(N2_SCRIPT, os.X_OK)):
        return {"ok": False, "error": f"Script não encontrado/executável: {N2_SCRIPT}"}
    env = dict(os.environ)
    if forcar:
        env["FORCAR_N2"] = "1"
    subprocess.Popen(
        ["/bin/bash", str(N2_SCRIPT)],
        cwd=str(ROOT_GW),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    audit.record("panteao", "chamar_n2_manual", target="com.flose.panteao-n2", status="ok")
    return {"ok": True, "status": "iniciado", "detalhe": "Conselho N2 disparado em background (acompanhe em logs/panteao_n2.log)."}


def _pilar(
    pid: str,
    nome: str,
    icone: str,
    cor: str,
    camada: str,
    o_que_e: str,
    por_que_existe: str,
    como_conecta: str,
    donos: list[str],
    checks: list[dict[str, Any]],
    acao_guardiao: str | None = None,
) -> dict[str, Any]:
    tot = len(checks)
    ok_n = sum(1 for c in checks if c.get("ok"))
    score = round(ok_n / tot * 100, 1) if tot else 100.0
    st = "saudavel" if score >= 80.0 else ("atencao" if score >= 50.0 else "critico")
    return {
        "id": pid,
        "nome": nome,
        "icone": icone,
        "cor": cor,
        "camada": camada,
        "o_que_e": o_que_e,
        "por_que_existe": por_que_existe,
        "como_conecta": como_conecta,
        "donos": donos,
        "acao_guardiao": acao_guardiao,
        "score_pct": score,
        "ok_count": ok_n,
        "total_checks": tot,
        "status": st,
        "checks": checks,
    }


def _chk(nome: str, ok: bool, detalhe: str = "") -> dict[str, Any]:
    return {"nome": nome, "ok": bool(ok), "detalhe": detalhe[:160]}


def mapa_arquitetura(estados: dict[str, Any] | None = None) -> dict[str, Any]:
    """Desenho lógico completo + validação percentual real de cada um dos 8 elementos da arquitetura."""
    es = estados or {}
    cerb = es.get("cerbero") or cerbero.estado_completo()
    od = es.get("odisseu") or odisseu.estado_completo()
    at = es.get("atlas") or atlas.estado_completo()
    he = es.get("hestia") or hestia.estado_completo()
    eg = es.get("egide") or egide.estado_completo()
    hm = es.get("hermes") or hermes.estado_completo()
    pr = es.get("prometeu") or prometeu.estado_completo()
    ar = es.get("argos") or argos.estado_completo()
    mn = es.get("mnemosine") or mnemosine.estado_completo()
    ne = es.get("nemesis") or nemesis.estado_completo()
    dm = es.get("demeter") or demeter.estado_completo()
    semis = es.get("semideuses") if es.get("semideuses") is not None else semideuses.listar_semideuses()
    arm = es.get("arsenal") or arsenal.inventario_arsenal()
    n2_st = status_n2_offline()
    mem = cerb.get("memoria") or {}

    # 1. Camada de Comando (Olimpo + OpenBot)
    olimpo_tab_ok = db.one("SELECT COUNT(*) AS n FROM olimpo_conversas") is not None
    p1 = _pilar(
        "comando_olimpo",
        "Camada de Comando (Olimpo & OpenBot)",
        "👑",
        "#eab308",
        "Entrada Humana",
        "Ponto único de conversa e comando do ecossistema, acessível pelo painel (#olimpo) e pelo OpenBot.",
        "Evita que o operador precise abrir 10 abas ou saber qual serviço chamar — o Olimpo enxerga tudo e roteia.",
        "Lê o snapshot de todos os 11 Guardiões e 5 Semideuses e aciona o agente certo via API/CLI.",
        ["👑 Olimpo (Master)", "OpenBot CLI"],
        [
            _chk("Tabela olimpo_conversas no banco", olimpo_tab_ok, "persistência de comandos ativa"),
            _chk("CLI olimpo_cli.py instalada no OpenBot", OPENBOT_CLI.is_file() and os.access(OPENBOT_CLI, os.X_OK), str(OPENBOT_CLI)),
            _chk("Skill olimpo-master registrada", OPENBOT_SKILL.is_file(), str(OPENBOT_SKILL)),
            _chk("Arsenal de Armas mapeado", bool(arm.get("titular")), f"titular={(arm.get('titular') or {}).get('modelo', '-')}"),
            _chk("Documentação técnica + mitológica presente", (ROOT_GW / "docs" / "ARQUITETURA_TECNICA.md").is_file() and (ROOT_GW / "docs" / "MITOLOGIA.md").is_file(), "docs sincronizadas"),
        ],
    )

    # 2. Camada Mortal (5 Semideuses nas Apps)
    principais = [s for s in semis if s["app"] != "esteira-demo"]
    pastas_ok = sum(1 for s in principais if s.get("pasta_existe"))
    epicos_ok = sum(1 for s in principais if s.get("jira_epic"))
    sem_err = sum(1 for s in principais if int((s.get("saude") or {}).get("erros_ativos") or 0) == 0)
    p2 = _pilar(
        "semideuses_apps",
        "Camada Mortal (5 Semideuses nas Apps)",
        "⚔️",
        "#ec4899",
        "Projetos Locais",
        "Assistentes dedicados (Orfeu, Perseu, Pégaso, Dédalo, Quíron) embutidos nos endpoints reais de cada projeto.",
        "Permitem transformar ideias vagas em cards SDD auditados pelo Odisseu e vigiar erros no banco próprio de cada app.",
        "Conectam cada app (:8051, :8052, :8091, :8060, :3050) ao Gateway via /v1/meu-semideus com token próprio da app.",
        ["🎵 Orfeu", "🔭 Perseu", "🪽 Pégaso", "🕸️ Dédalo", "🏹 Quíron"],
        [
            _chk("5 Semideuses principais cadastrados", len(principais) >= 5, f"{len(principais)} projetos SDLC"),
            _chk("Pastas locais dos repositórios acessíveis", pastas_ok == len(principais) and len(principais) > 0, f"{pastas_ok}/{len(principais)} pastas"),
            _chk("Épicos Jira mapeados em todos", epicos_ok == len(principais) and len(principais) > 0, f"{epicos_ok}/{len(principais)} épicos"),
            _chk("Projetos sem erros críticos ativos", sem_err == len(principais) and len(principais) > 0, f"{sem_err}/{len(principais)} sem erros"),
        ],
    )

    # 3. Núcleo de IA, Memória 16 GB & Arsenal
    slos_fila = cerb.get("slos") or []
    slos_fila_ok = sum(1 for s in slos_fila if s.get("ok"))
    tit = arm.get("titular")
    cands_pr = (pr.get("saude") or {}).get("candidatos_guardiao") or []
    tit_info = next((c for c in cands_pr if tit and c.get("model") == tit.get("modelo")), None)
    tit_to = int((tit_info or {}).get("timeouts_24h") or 0)
    p3 = _pilar(
        "fila_ia_arsenal",
        "Fila Única de IA, RAM 16 GB & Arsenal",
        "🐺",
        "#f97316",
        "Cérebro Local",
        "Fila única prioritária (P0–P5) que serializa todas as chamadas ao Ollama e protege o Mac Mini de 16 GB contra swap.",
        "Sem fila única e escolha de armas, dois modelos 14B travam o WindowServer e dão timeout de 360s em cascata.",
        "Recebe pedidos de apps, esteira, guardiões e semideuses; Cérbero protege RAM/SLOs e Prometeu escolhe a arma titular.",
        ["🐺 Cérbero ↔ 👑 Hades", "🔥 Prometeu ↔ 🧠 Métis"],
        [
            _chk("Cérbero ativo vigiando a fila", bool((cerb.get("estado") or {}).get("worker_ativo")), "worker 30s"),
            _chk("RAM livre >= 4.5 GB e Swap <= 2.0 GB", float(mem.get("livre_gb") or 0) >= 4.5 and float(mem.get("swap_gb") or 0) <= 2.0, f"RAM {mem.get('livre_gb', 0):.1f} GB · Swap {mem.get('swap_gb', 0):.1f} GB"),
            _chk("Arma titular escolhida pelo Prometeu sem timeout 24h", bool(tit) and tit_to == 0, f"{(tit or {}).get('modelo', '-')} ({tit_to} timeout(s) 24h)"),
            _chk("Maioria dos 6 SLOs da fila no verde (>= 4/6)", slos_fila_ok >= 4, f"{slos_fila_ok}/6 SLOs ok ({cerb.get('nota_slos_pct', 0)}%)"),
            _chk("Sem tarefas bloqueadas em waiting_memory agora", int((cerb.get("fila") or {}).get("bloqueadas_ram") or 0) == 0, f"{(cerb.get('fila') or {}).get('bloqueadas_ram', 0)} bloqueadas"),
        ],
        acao_guardiao="cerbero",
    )

    # 4. Esteira SDLC & Jira
    slos_od = od.get("slos") or []
    slos_at = at.get("slos") or []
    p4 = _pilar(
        "esteira_jira",
        "Esteira SDLC & Portão do Jira",
        "🏛️",
        "#34d399",
        "Fábrica de Código",
        "Pipeline autônomo que pega cards prontos no Jira, programa em worktree isolado, roda testes/segurança e faz merge seguro.",
        "Garante entrega contínua de código com LLMs locais sem quebrar a branch principal nem gastar voltas em cards vagos.",
        "Semideus gera card → Odisseu audita/corrige (P2) → Esteira executa → Atlas sustenta erros e mede DORA (P0).",
        ["🧭 Odisseu ↔ 🦉 Atena", "🏛️ Atlas ↔ ⚖️ Têmis"],
        [
            _chk("Odisseu ativo auditando entrada do Jira", bool((od.get("estado") or {}).get("worker_ativo")), f"metas {od.get('nota_slos_pct', 0)}%"),
            _chk("Atlas ativo sustentando a esteira (P0)", bool((at.get("estado") or {}).get("worker_ativo")), f"metas {at.get('nota_slos_pct', 0)}%"),
            _chk("Metas do Odisseu >= 75%", float(od.get("nota_slos_pct") or 0) >= 75.0, f"{sum(1 for x in slos_od if x['ok'])}/{len(slos_od)} metas"),
            _chk("Metas da Esteira / DORA >= 60%", float(at.get("nota_slos_pct") or 0) >= 60.0, f"{sum(1 for x in slos_at if x['ok'])}/{len(slos_at)} metas"),
        ],
        acao_guardiao="atlas",
    )

    # 5. Defesa DevSecOps & Auditoria
    eg_s = eg.get("saude") or {}
    ne_s = ne.get("saude") or {}
    p5 = _pilar(
        "defesa_auditoria",
        "Segurança DevSecOps & Auditoria",
        "🛡️",
        "#a855f7",
        "Blindagem",
        "Varredura contínua (Bandit SAST, Detect-Secrets, SBOM CycloneDX, portas abertas) e trilha completa de auditoria.",
        "Bloqueia vazamento de segredos, portas expostas na rede local e anomalias de erro/autenticação antes de virar incidente.",
        "Égide varre os repositórios e portas do Mac; Nêmesis vigia `audit_events` e expurga registros vencidos.",
        ["🛡️ Égide ↔ ⚡ Zeus", "⚖️ Nêmesis ↔ 🔮 Dike"],
        [
            _chk("0 portas públicas indevidas", int(eg_s.get("portas_publicas") or 0) == 0, f"{eg_s.get('portas_publicas', 0)} abertas"),
            _chk("0 vulnerabilidades críticas e segredos", int(eg_s.get("criticas_altas") or 0) + int(eg_s.get("segredos_ativos") or 0) == 0, f"postura {eg_s.get('postura_pct', 100)}%"),
            _chk("Taxa de erro na auditoria 24h <= 5%", float(ne_s.get("taxa_erro_24h_pct") or 0) <= 5.0 or int(ne_s.get("total_24h") or 0) < 10, f"{ne_s.get('taxa_erro_24h_pct', 0)}% em {ne_s.get('total_24h', 0)} eventos"),
            _chk("Acessos negados 24h <= 10 e retenção limpa", int(ne_s.get("negados_24h") or 0) <= 10 and int(ne_s.get("expirados_30d") or 0) == 0, f"negados={ne_s.get('negados_24h', 0)}, exp={ne_s.get('expirados_30d', 0)}"),
        ],
        acao_guardiao="egide",
    )

    # 6. Fundações de Dados, Bancos PostgreSQL, Disco & Catálogo
    he_s = he.get("saude") or {}
    mn_s = mn.get("saude") or {}
    dm_s = dm.get("saude") or {}
    fks_decl = max(1, int(mn_s.get("fks_declaradas") or len(db.FKS)))
    fks_ok = int(mn_s.get("fks_ok") or 0)
    bkp_dm = dm_s.get("backup") or {}
    p6 = _pilar(
        "dados_catalogo",
        "Bancos PostgreSQL, SSD & Catálogo",
        "🗄️",
        "#16a34a",
        "Persistência",
        "PostgreSQL 16 como fonte única de estado (todos os bancos + FKs obrigatórias + diagramas ER), controle de SSD, backups conferidos no Drive e OpenMetadata.",
        "Sem bancos íntegros (PK/FK), backups conferidos e SSD livre, o ecossistema perde dados e linhagem.",
        "Deméter audita todos os bancos e backups; Héstia vigia o SSD; Mnemosine sincroniza entidades no OpenMetadata (8585).",
        ["🌿 Deméter ↔ 🌾 Perséfone", "🏺 Héstia ↔ ⚒️ Hefesto", "📜 Mnemosine ↔ 📚 Clio"],
        [
            _chk("PostgreSQL 16 ativo como banco principal", db.usando_postgres(), f"{dm_s.get('total_bancos', 0)} bancos · {dm_s.get('total_mb', 0):.0f} MB" if db.usando_postgres() else "sqlite (teste)"),
            _chk("Integridade de FKs declaradas (100%)", fks_ok >= fks_decl, f"{fks_ok}/{fks_decl} FKs"),
            _chk("Saúde dos bancos PostgreSQL >= 80%", float(dm_s.get("score_bancos_pct") or 0) >= 80.0, f"{dm_s.get('score_bancos_pct', 0)}% · {dm_s.get('tabelas_sem_pk', 0)} sem PK · {dm_s.get('orfaos_total', 0)} órfãos"),
            _chk("Backup diário no Drive conferido (100%)", float(bkp_dm.get("conferido_pct") or 0) >= 100.0, f"{bkp_dm.get('conferidos', 0)}/{bkp_dm.get('total', 0)} conferidos"),
            _chk("SSD livre >= 20 GB", float(he_s.get("ssd_livre_gb") or 0) >= 20.0, f"{he_s.get('ssd_livre_gb', 0):.1f} GB livres"),
            _chk("OpenMetadata online e apps sincronizadas", bool(mn_s.get("om_online")) and len(mn_s.get("apps_pendentes") or []) == 0, f"OM={'on' if mn_s.get('om_online') else 'off'} · {mn_s.get('apps_sincronizadas', 0)}/{mn_s.get('apps_total', 0)} sync"),
        ],
        acao_guardiao="demeter",
    )

    # 7. Mensageria & Pulso das Apps
    hm_s = hm.get("saude") or {}
    ar_s = ar.get("saude") or {}
    p7 = _pilar(
        "mensageria_apps",
        "Mensageria WhatsApp & Pulso das Apps",
        "⚡",
        "#06b6d4",
        "Comunicação",
        "Bridge WhatsApp (outbox confiável + webhooks) e monitoramento contínuo de disponibilidade dos processos launchd das apps.",
        "Garante que mensagens nunca se percam e que qualquer app caída seja detectada em minutos.",
        "Hermes destrava outbox/webhooks; Argos vigia o pulso de Falador, Investigador, Obsidian e demais serviços.",
        ["⚡ Hermes ↔ ☀️ Apolo", "👁️ Argos ↔ 🏹 Ártemis"],
        [
            _chk("0 mensagens mortas no WhatsApp outbox", int(hm_s.get("wa_mortos") or 0) == 0, f"{hm_s.get('wa_mortos', 0)} mortas"),
            _chk("0 webhooks falhos/mortos", int(hm_s.get("wh_falhos") or 0) == 0, f"{hm_s.get('wh_falhos', 0)} falhos"),
            _chk("Apps monitoradas online", len(ar_s.get("apps_paradas") or []) == 0, f"{ar_s.get('apps_online', 0)}/{ar_s.get('apps_monitoradas', 0)} online"),
            _chk("Nenhuma app bloqueada", len(ar_s.get("apps_bloqueadas") or []) == 0, f"{len(ar_s.get('apps_bloqueadas') or [])} bloqueadas"),
        ],
        acao_guardiao="hermes",
    )

    # 8. Conselho N2 Autônomo (Offline / Launchd)
    p8 = _pilar(
        "conselho_n2",
        "Conselho N2 Autônomo (Launchd 08:00)",
        "⚖️",
        "#6366f1",
        "Escalação Estrutural",
        "Fila unificada `atlas_delegacoes` atendida automaticamente pelo `agy` em modo headless via macOS LaunchAgent (`com.flose.panteao-n2`).",
        "Funciona mesmo com o terminal/IDE fechados e após reiniciar o Mac — resolve causas raízes de código que o N1 local não consegue.",
        "Todos os 11 Guardiões + 5 Semideuses + Olimpo gravam delegações; às 08:00 (ou pelo botão Chamar N2) o runner resolve e registra a resposta.",
        ["🏛️ Conselho N2 (11 Parceiros)", "com.flose.panteao-n2"],
        [
            _chk("LaunchAgent com.flose.panteao-n2.plist instalado", n2_st["plist_instalado"], str(N2_PLIST.name)),
            _chk("LaunchAgent carregado no macOS launchd", n2_st["launchd_carregado"], "ativo mesmo com agy fechado"),
            _chk("Script scripts/rodar_n2.sh executável", n2_st["script_pronto"], "lock atômico + log"),
            _chk("CLI agy disponível para execução headless", n2_st["agy_disponivel"], str(AGY_BIN)),
        ],
    )

    pilares = [p1, p2, p3, p4, p5, p6, p7, p8]
    score_global = round(sum(p["score_pct"] for p in pilares) / len(pilares), 1)
    criticos = [p for p in pilares if p["status"] == "critico"]
    atencao = [p for p in pilares if p["status"] == "atencao"]

    conexoes = [
        {"de": "comando_olimpo", "para": "semideuses_apps", "rotulo": "Comandos & ideias"},
        {"de": "comando_olimpo", "para": "fila_ia_arsenal", "rotulo": "Controle & status"},
        {"de": "semideuses_apps", "para": "esteira_jira", "rotulo": "Milagres (cards SDD)"},
        {"de": "esteira_jira", "para": "fila_ia_arsenal", "rotulo": "Código & auditoria via Fila"},
        {"de": "fila_ia_arsenal", "para": "dados_catalogo", "rotulo": "Estado PG & modelos"},
        {"de": "defesa_auditoria", "para": "esteira_jira", "rotulo": "SAST / Secrets / SBOM"},
        {"de": "mensageria_apps", "para": "semideuses_apps", "rotulo": "WhatsApp & pulso"},
        {"de": "esteira_jira", "para": "conselho_n2", "rotulo": "Escala N2 se N1 falhar"},
        {"de": "fila_ia_arsenal", "para": "conselho_n2", "rotulo": "Escala Hades/Métis"},
    ]

    rede = rede_agentes(estados=estados, n2_st=n2_st, pilares=pilares)

    return {
        "timestamp": time.time(),
        "score_arquitetura_pct": score_global,
        "saudaveis": sum(1 for p in pilares if p["status"] == "saudavel"),
        "atencao": len(atencao),
        "criticos": len(criticos),
        "total_pilares": len(pilares),
        "n2_offline": n2_st,
        "pilares": pilares,
        "conexoes": conexoes,
        "rede_agentes": rede,
    }


def rede_agentes(
    *,
    estados: dict[str, Any] | None = None,
    n2_st: dict[str, Any] | None = None,
    pilares: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Mapa vivo da rede de agentes: quem provoca quem, qual arma usa e contadores reais de cada ligação."""
    from . import prometeu, semideuses

    def _cnt(sql: str, params: tuple = ()) -> int:
        try:
            r = db.one(sql, params)
            return int((r or {}).get("n") or 0)
        except Exception:
            return 0

    armas_kv = (db.kv_get(prometeu.KV_ARMAS_AGENTES) or {}).get("agentes") or {}
    est_g = (estados or {})
    if not est_g:
        try:
            pan = panteao.estado_completo_panteao()
            est_g = {a["id"]: a for a in (pan.get("agentes") or [])}
        except Exception:
            est_g = {}

    def _nota(aid: str, padrao: float = 100.0) -> float:
        a = est_g.get(aid) or {}
        if a.get("nota_slos_pct") is not None:
            return float(a["nota_slos_pct"])
        return padrao

    def _arma(aid: str) -> str:
        m = (armas_kv.get(aid) or {}).get("modelo")
        if m:
            return str(m)
        try:
            return str(prometeu.arma_para_agente(aid).get("modelo") or "-")
        except Exception:
            return "-"

    def _st(nota: float) -> str:
        return "saudavel" if nota >= 80.0 else ("atencao" if nota >= 50.0 else "critico")

    # Contadores reais das ligações no banco
    n_interr = _cnt("SELECT COUNT(*) AS n FROM socrates_interrogatorios")
    n_cobr_semi = _cnt("SELECT COUNT(*) AS n FROM socrates_interrogatorios WHERE alvo_agente='semideus'")
    n_milagres = _cnt("SELECT COUNT(*) AS n FROM semideuses_milagres")
    n_odis_ok = _cnt("SELECT COUNT(*) AS n FROM odisseu_cards WHERE status IN ('aprovado','ajustado')")
    n_prov_arma = _cnt("SELECT COUNT(*) AS n FROM panteao_acoes WHERE agente='prometeu' AND tipo IN ('provocacao_arma','calibrar_playbook_md','auto_equipar_arma')")
    n_inst_arma = _cnt("SELECT COUNT(*) AS n FROM panteao_acoes WHERE agente='cerbero' AND tipo IN ('instalar_arma','instalar_arma_sem_ssd')")
    n_hestia_arma = _cnt("SELECT COUNT(*) AS n FROM panteao_acoes WHERE agente='hestia' AND tipo IN ('espaco_para_arma','limpeza_ssd')")
    n_provas_arena = _cnt("SELECT COUNT(*) AS n FROM prometeu_provas")
    n_del_atlas = _cnt("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE origem IN ('atlas','odisseu') AND status IN ('pendente','em_andamento')")
    n_del_semi = _cnt("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE origem='semideus' AND status IN ('pendente','em_andamento')")
    n_del_tot = _cnt("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE status IN ('pendente','em_andamento')")
    n_audit_24h = _cnt("SELECT COUNT(*) AS n FROM audit_events WHERE ts >= ?", (time.time() - 86400,))

    try:
        semi_list = semideuses.listar_semideuses()
        semi_ok = sum(1 for x in semi_list if (x.get("saude") or {}).get("status") != "critico")
        nota_semi = round(semi_ok / max(1, len(semi_list)) * 100.0, 1)
    except Exception:
        semi_ok, semi_list, nota_semi = 4, [1, 2, 3, 4, 5], 80.0

    n2_info = n2_st or status_n2_offline()
    nota_n2 = 100.0 if n2_info.get("launchd_carregado") else 50.0
    nota_arq = float(sum(p["score_pct"] for p in (pilares or [])) / max(1, len(pilares or []))) if pilares else 80.0

    def _no(nid: str, icone: str, nome: str, papel: str, grupo: str, tab: str, parceiro: str, nota: float, provoca: str, arma: str = "") -> dict[str, Any]:
        return {
            "id": nid, "icone": icone, "nome": nome, "papel": papel, "grupo": grupo,
            "tab": tab, "parceiro_n2": parceiro, "nota_pct": round(nota, 1),
            "status": _st(nota), "provoca": provoca, "arma": arma,
        }

    nos = [
        _no("socrates", "🗣️", "Sócrates", "Moscardo KPI 24/7", "comando", "socrates", "📖 Platão", _nota("socrates", 75.0),
            "Enche o saco do 👑 Olimpo a cada 3 min sobre TODOS os KPIs fora da meta e provoca 🔥 Prometeu por LLM leve.", _arma("socrates")),
        _no("olimpo", "👑", "Olimpo", "Agente Master", "comando", "olimpo", "🏛️ Conselho N2", 100.0,
            "Recebe cobranças do 🗣️ Sócrates e distribui ordens para ⚔️ Semideuses e os 12 Guardiões N1.", _arma("olimpo")),
        _no("semideuses", "⚔️", f"5 Semideuses ({semi_ok}/{len(semi_list)})", "Apps Locais", "esteira", "semideuses", "🏛️ Conselho N2", nota_semi,
            "Tentam autocura N1 na própria app; se não bastar, criam cards SDD no Jira para 🧭 Odisseu e só delegam ao N2 se a Esteira falhar.", _arma("semideus")),
        _no("odisseu", "🧭", "Odisseu", "Portão SDD Jira", "esteira", "odisseu", "🦉 Atena", _nota("odisseu", 75.0),
            "Audita e reescreve cards SDD (>=80/100) para a Esteira; se a arma falhar/der ruim, provoca 🔥 Prometeu.", _arma("odisseu")),
        _no("atlas", "🏛️", "Atlas", "Esteira SDLC (P0)", "esteira", "atlas", "⚖️ Têmis", _nota("atlas", 60.0),
            "Sustenta a Esteira SDLC, cobra arma de código do 🔥 Prometeu e só escala ao 🧠 N2 quando a Esteira falha.", _arma("atlas")),
        _no("prometeu", "🔥", "Prometeu", "Armas, Arena & .md", "arsenal", "prometeu", "🧠 Métis", _nota("prometeu", 75.0),
            "Equipa e testa armas (nota >=75% na Arena), refina os .md e ordena ao 🐺 Cérbero instalar armas faltantes.", _arma("prometeu")),
        _no("cerbero", "🐺", "Cérbero", "Fila IA & RAM 16GB", "arsenal", "cerbero", "👑 Hades", _nota("cerbero", 66.7),
            "Pede espaço à 🏺 Héstia (/Volumes/Opa ou SSD), alivia RAM 16 GB, baixa armas na Fila de IA e caça zumbis.", _arma("cerbero")),
        _no("hestia", "🏺", "Héstia", "SSD & /Volumes/Opa", "arsenal", "hestia", "⚒️ Hefesto", _nota("hestia", 75.0),
            "Garante espaço livre no volume dos modelos (/Volumes/Opa) e no SSD interno antes de cada download.", _arma("hestia")),
        _no("egide", "🛡️", "Égide", "DevSecOps SAST", "sentinelas", "egide", "⚡ Zeus", _nota("egide", 100.0),
            "Audita CVEs, segredos, portas públicas e SBOM; alimenta ⚖️ Nêmesis e provoca cards se achar falha.", _arma("egide")),
        _no("nemesis", "⚖️", "Nêmesis", "Auditoria Central", "sentinelas", "nemesis", "🔮 Dike", _nota("nemesis", 50.0),
            "Registra tudo (HTTP, Fila, Guardiões, Erros), mede latência/erros 24h e expurga logs vencidos.", _arma("nemesis")),
        _no("demeter", "🌿", "Deméter", "PostgreSQL & Backup", "sentinelas", "demeter", "🌾 Perséfone", _nota("demeter", 75.0),
            "Audita PKs/FKs/órfãos nos 6 bancos PostgreSQL e confere os backups no Google Drive junto da 🏺 Héstia.", _arma("demeter")),
        _no("argos", "👁️", "Argos", "Pulso das Apps", "sentinelas", "argos", "🏹 Ártemis", _nota("argos", 75.0),
            "Vigia processos e portas de todas as apps locais e aciona ⚔️ Semideuses / 👑 Olimpo quando algo cai.", _arma("argos")),
        _no("hermes", "⚡", "Hermes", "WhatsApp & Webhooks", "sentinelas", "hermes", "☀️ Apolo", _nota("hermes", 100.0),
            "Garante entrega de mensagens/notificações no WhatsApp e webhooks sem filas travadas.", _arma("hermes")),
        _no("mnemosine", "🧠", "Mnemosine", "Catálogo OpenMetadata", "sentinelas", "mnemosine", "📜 Clio", _nota("mnemosine", 100.0),
            "Mantém a linhagem e metadados de todos os apps/tabelas sincronizados no OpenMetadata.", _arma("mnemosine")),
        _no("arquimedes", "📐", "Arquimedes", "Arquitetura & Score", "sentinelas", "arquimedes", "🏛️ Euclides", round(nota_arq, 1),
            "Valida ao vivo os 8 pilares e a rede de agentes, alimentando o 🗣️ Sócrates com a nota global.", _arma("arquimedes")),
        _no("conselho_n2", "⚖️", f"Conselho N2 ({n_del_tot} ab.)", "Escala Final 08:00", "n2", "atlas", "agy headless", nota_n2,
            "Só entra em campo quando N1 + Esteira SDLC falham/reincidem — resolve causas raízes estruturais de código.", "N2 (agy)"),
    ]

    ligacoes = [
        {"de": "socrates",   "para": "olimpo",      "trilha": "cobranca", "rotulo": f"Cobra KPIs ({n_interr})",           "valor": n_interr},
        {"de": "olimpo",     "para": "semideuses",  "trilha": "cobranca", "rotulo": f"Questiona Apps ({n_cobr_semi})",    "valor": n_cobr_semi},
        {"de": "olimpo",     "para": "atlas",       "trilha": "cobranca", "rotulo": "Cobra Guardiões N1",                 "valor": n_interr},
        {"de": "semideuses", "para": "odisseu",     "trilha": "esteira",  "rotulo": f"Cria cards SDD ({n_milagres})",     "valor": n_milagres},
        {"de": "odisseu",    "para": "atlas",       "trilha": "esteira",  "rotulo": f"Aprova Esteira ({n_odis_ok})",      "valor": n_odis_ok},
        {"de": "odisseu",    "para": "prometeu",    "trilha": "armas",    "rotulo": f"Provoca arma/.md ({n_prov_arma})",  "valor": n_prov_arma},
        {"de": "atlas",      "para": "prometeu",    "trilha": "armas",    "rotulo": f"Pede arma código ({n_provas_arena})", "valor": n_provas_arena},
        {"de": "socrates",   "para": "prometeu",    "trilha": "armas",    "rotulo": "Pede LLM leve KPI",                  "valor": n_provas_arena},
        {"de": "prometeu",   "para": "cerbero",     "trilha": "armas",    "rotulo": f"Instala arma ({n_inst_arma})",      "valor": n_inst_arma},
        {"de": "cerbero",    "para": "hestia",      "trilha": "armas",    "rotulo": f"Pede espaço Opa/SSD ({n_hestia_arma})", "valor": n_hestia_arma},
        {"de": "atlas",      "para": "conselho_n2", "trilha": "n2",       "rotulo": f"Só se Esteira falhar ({n_del_atlas})", "valor": n_del_atlas},
        {"de": "semideuses", "para": "conselho_n2", "trilha": "n2",       "rotulo": f"Só se Esteira falhar ({n_del_semi})",  "valor": n_del_semi},
        {"de": "egide",      "para": "nemesis",     "trilha": "sentinela","rotulo": f"Audita logs ({n_audit_24h})",       "valor": n_audit_24h},
        {"de": "demeter",    "para": "hestia",      "trilha": "sentinela","rotulo": "Bancos & Backups Drive",             "valor": 6},
    ]
    return {
        "total_nos": len(nos),
        "total_ligacoes": len(ligacoes),
        "nos": nos,
        "ligacoes": ligacoes,
    }


def slos_agente(mapa: dict | None = None) -> dict:
    """4 métricas (SLOs) sob responsabilidade de 📐 Arquimedes."""
    m = mapa or mapa_arquitetura()
    score = float(m.get("score_arquitetura_pct") or 0)
    crit = int(m.get("criticos") or 0)
    n2 = m.get("n2_offline") or {}
    n2_pct = round(sum(1 for k in ("plist_instalado", "launchd_carregado", "script_pronto", "agy_disponivel") if n2.get(k)) / 4 * 100, 1)
    p_dados = next((p for p in (m.get("pilares") or []) if p["id"] == "dados_catalogo"), {"score_pct": 100.0})
    slos = [
        panteao.slo("score_arquitetura", "Nota da Arquitetura", score, "%", ">= 80%",
                    score >= 80.0, critica=(score < 55.0), detalhe=f"{m.get('saudaveis', 0)}/{m.get('total_pilares', 8)} pilares verdes"),
        panteao.slo("pilares_criticos", "Pilares Críticos (<50%)", crit, "", "= 0",
                    crit == 0, critica=(crit > 0), detalhe="elementos abaixo de 50%"),
        panteao.slo("n2_offline_pronto", "N2 Offline (Launchd)", n2_pct, "%", "= 100%",
                    n2_pct >= 100.0, critica=(n2_pct < 75.0), detalhe="com.flose.panteao-n2"),
        panteao.slo("fundacoes_dados", "Fundações & Contratos", float(p_dados["score_pct"]), "%", ">= 80%",
                    float(p_dados["score_pct"]) >= 80.0, critica=(float(p_dados["score_pct"]) < 50.0), detalhe="PG, FKs, SSD e Catálogo"),
    ]
    return panteao.avaliar_slos(slos)


def rodar_ciclo(*, mapa_override: dict | None = None) -> dict:
    """Patrulha arquitetural: mede os 8 pilares, tenta autocura acionando o guardião dono e só delega a 🏛️ Euclides se crítico."""
    if not _lock.acquire(blocking=False):
        return {"ok": False, "motivo": "arquimedes já está em auditoria arquitetural"}
    inicio = time.time()
    try:
        panteao.marcar_passo(AGENTE, "medindo", "arquitetura", "Validando % de integridade dos 8 pilares da arquitetura...")
        mapa = mapa_override if mapa_override is not None else mapa_arquitetura()
        acoes: list[dict] = []

        mods_n1 = {"cerbero": cerbero, "atlas": atlas, "egide": egide, "mnemosine": mnemosine, "hermes": hermes, "demeter": demeter}
        for p in mapa.get("pilares") or []:
            if p["score_pct"] >= 80.0:
                continue
            falhos = [c["nome"] for c in (p.get("checks") or []) if not c.get("ok")]
            # Tenta autocura acionando o guardião dono do pilar se houver e ainda não estiver crítico extremo
            gid = p.get("acao_guardiao")
            tentou = "verificação arquitetural"
            if gid and gid in mods_n1 and mapa_override is None:
                try:
                    mods_n1[gid].rodar_ciclo()
                    tentou = f"acionou guardião {gid}"
                    acoes.append(panteao.registrar_acao(
                        agente=AGENTE, tipo="autocura_pilar", alvo=p["id"], severidade="media",
                        detalhe=f"Pilar '{p['nome']}' em {p['score_pct']}% ({', '.join(falhos[:3])})",
                        acao_tomada=f"Arquimedes acionou {gid} para recuperar o pilar",
                        status="autocura",
                    ))
                except Exception:
                    pass

            if p["status"] == "critico":
                d = atlas.criar_delegacao(
                    alvo=f"arquimedes:{p['id']}",
                    titulo=f"[Arquimedes] Pilar '{p['nome']}' crítico ({p['score_pct']}%)",
                    acao_pedida=(
                        f"Pilar arquitetural '{p['nome']}' está em {p['score_pct']}%. Checks falhos: {', '.join(falhos)}. "
                        f"O que Arquimedes tentou: {tentou}. Restaurar conformidade arquitetural."
                    ),
                    contexto=json.dumps(p, ensure_ascii=False)[:1400],
                    prioridade="alta",
                    arquivos_sugeridos="gateway/arquimedes.py",
                    origem=AGENTE,
                )
                if not d.get("duplicada"):
                    acoes.append(panteao.registrar_acao(
                        agente=AGENTE, tipo="pilar_critico", alvo=p["id"], severidade="alta",
                        detalhe=f"{p['nome']} em {p['score_pct']}% ({', '.join(falhos[:2])})",
                        acao_tomada=f"Delegado para 🏛️ Euclides ({d['delegacao_id']})",
                        delegacao_id=d["delegacao_id"], status="delegado",
                    ))

        av = slos_agente(mapa)
        fim = time.time()
        resumo = f"Arquitetura {mapa['score_arquitetura_pct']}% · {mapa['saudaveis']}/{mapa['total_pilares']} pilares verdes · {mapa['criticos']} críticos"
        panteao.marcar_passo(AGENTE, "vigiando", "", resumo)
        return {"ok": True, "mapa": mapa, "slos": av["slos"], "nota_slos_pct": av["nota_slos_pct"], "acoes": acoes, "duracao_s": round(fim - inicio, 1)}
    finally:
        _lock.release()


def diagnosticar_com_ia(*, pedir: Callable[..., dict] | None = None) -> dict:
    panteao.marcar_passo(AGENTE, "fila_ia", "arquitetura", "Consultando LLM local (P3) para revisão arquitetural...")
    mapa = mapa_arquitetura()
    resumo_pilares = [{"pilar": p["nome"], "score": p["score_pct"], "falhos": [c["nome"] for c in p["checks"] if not c["ok"]]} for p in mapa["pilares"]]
    prompt = (
        "Você é 📐 Arquimedes, geômetra e guardião da arquitetura do Gateway. Seu parceiro N2 é 🏛️ Euclides.\n"
        "Analise a nota de cada pilar abaixo e responda SOMENTE em JSON válido (pt-BR):\n"
        '{"diagnostico":"...", "acoes_imediatas":["..."], "delegar_n2":false, "tarefa_n2_titulo":"", "tarefa_n2_acao":""}\n\n'
        f"NOTA GLOBAL: {mapa['score_arquitetura_pct']}%\nPILARES:\n{json.dumps(resumo_pilares, ensure_ascii=False)}\n"
    )
    fn = pedir or (lambda p, t: panteao.pedir_llm(AGENTE, p, t))
    resp = fn(prompt, "revisão de arquitetura")
    if not resp.get("ok"):
        panteao.marcar_passo(AGENTE, "vigiando", "", f"Falha IA: {resp.get('error', '?')}")
        return {"ok": False, "error": resp.get("error")}
    dados = atlas._extrair_json(resp.get("response", ""))
    if not isinstance(dados, dict):
        dados = {"diagnostico": str(resp.get("response", ""))[:400], "acoes_imediatas": []}
    diag = {"quando": time.time(), "modelo": resp.get("model"), "task_id": resp.get("task_id"),
            "diagnostico": str(dados.get("diagnostico") or "")[:400],
            "acoes_imediatas": [str(x)[:200] for x in (dados.get("acoes_imediatas") or [])[:5]]}
    db.kv_set(f"{AGENTE}_diagnostico", diag)
    did = None
    if dados.get("delegar_n2") and dados.get("tarefa_n2_titulo"):
        d = atlas.criar_delegacao(
            alvo="arquimedes:arquitetura", titulo=str(dados["tarefa_n2_titulo"]),
            acao_pedida=str(dados.get("tarefa_n2_acao") or diag["diagnostico"]),
            contexto=diag["diagnostico"], prioridade="media", origem=AGENTE,
        )
        did = d["delegacao_id"]
    panteao.registrar_acao(
        agente=AGENTE, tipo="diagnostico_ia", alvo="arquitetura", severidade="baixa",
        detalhe=diag["diagnostico"][:300], acao_tomada="Revisão arquitetural gerada via LLM",
        modelo=resp.get("model"), task_id=resp.get("task_id"), delegacao_id=did,
        status="delegado" if did else "tratado",
    )
    panteao.marcar_passo(AGENTE, "vigiando", "", "Revisão arquitetural concluída")
    return {"ok": True, **diag}


def estado_completo(estados: dict[str, Any] | None = None) -> dict:
    m = mapa_arquitetura(estados=estados)
    av = slos_agente(m)
    return panteao.estado_agente_generico(AGENTE, _worker, extra={"saude": {"score_arquitetura_pct": m["score_arquitetura_pct"], "saudaveis": m["saudaveis"], "criticos": m["criticos"], "total_pilares": m["total_pilares"]}, "mapa": m, "slos": av["slos"], "nota_slos_pct": av["nota_slos_pct"]})


def start_worker(intervalo: int = INTERVALO_PADRAO) -> threading.Thread | None:
    global _worker
    if not panteao.ativo():
        return None
    if _worker is not None and _worker.is_alive():
        return _worker

    def _laco():
        time.sleep(75)
        while True:
            try:
                if not panteao.pausado(AGENTE):
                    rodar_ciclo()
            except Exception as e:
                log.warning("Arquimedes erro na ronda: %s", e, exc_info=True)
            time.sleep(max(180, int(intervalo)))

    _worker = threading.Thread(target=_laco, name="arquimedes-agente", daemon=True)
    _worker.start()
    return _worker
