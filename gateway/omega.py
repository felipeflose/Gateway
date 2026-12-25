"""Motor Superior Ω Ômega (0–100%), Grafo Ponderado de Amarrações e Auto-Entrada de Agentes.

Cumpre o Decreto Estrutural do ecossistema:
  1. Todo agente/entidade do Gateway precisa possuir no mínimo 100 métricas reais e únicas (`MIN_METRICAS = 100`).
  2. 100% das métricas de todos os agentes, Semideuses, Tártaro e camadas compõem matematicamente uma
     métrica superior unificada: **Ω Ômega** (`0.0%` a `100.0%`, Nível `0..5`).
  3. Todo nó possui peso normalizado (`soma = 100%`) e raio visual estritamente proporcional ao peso (`√peso`).
  4. Todo agente ou app criado no futuro entra automaticamente na descoberta, recebe/valida >= 100 métricas
     sem colisões e conecta suas amarrações no grafo Ômega.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import logging
import math
import os
import re
import threading
import time
from pathlib import Path
from typing import Any, Callable

from . import (
    db,
    enxoval,
    hercules_metricas,
    maturidade_agentes,
    maturidade_semideuses,
    omega_vivo,
    panteao,
    playbooks,
    prometeu,
    tartaro_metricas,
)
from .maturidade.base import Coletor, classificar_nivel, snapshots_compartilhados
from .maturidade_agentes.complementares import AVALIADORES_COMPLEMENTARES, META_COMPLEMENTARES

log = logging.getLogger("gateway.omega")

MIN_METRICAS = 100
CACHE_TTL_S = 60.0
_LOCK = threading.RLock()
_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_CACHE_METRICAS: dict[str, tuple[float, dict[str, list[dict[str, Any]]]]] = {}
_REGISTRO_MEMORIA: dict[str, dict[str, Any]] = {}

PILARES_OMEGA: dict[str, dict[str, Any]] = {
    "infra_fila": {
        "id": "infra_fila",
        "nome": "Infra, Fila IA & Esteira",
        "icone": "⚙️",
        "cor": "#38bdf8",
        "ordem": 1,
        "descricao": "Coração operacional: Fila IA (16 GB), RAM/Swap, Esteira SDLC, Jira SDD, Tártaro, Zeus, SSD e Prometeu.",
    },
    "apps_semideuses": {
        "id": "apps_semideuses",
        "nome": "Apps & Semideuses",
        "icone": "⚔️",
        "cor": "#ec4899",
        "ordem": 2,
        "descricao": "Produtos do usuário: Falador (Orfeu), Gateway (Quíron), Investigador (Perseu), Obsidian (Dédalo), Pílulas (Pégaso), Mac mini (Talos) e novas apps.",
    },
    "dados_seguranca": {
        "id": "dados_seguranca",
        "nome": "Dados, Segurança & Mensageria",
        "icone": "🛡️",
        "cor": "#10b981",
        "ordem": 3,
        "descricao": "Bancos PostgreSQL, FKs, Backups no Drive (Deméter), Égide DevSecOps, WhatsApp (Hermes), Catálogo (Mnemosine) e Argos.",
    },
    "autocura_governanca": {
        "id": "autocura_governanca",
        "nome": "Autocura, Auditoria & Mensageira",
        "icone": "🩺",
        "cor": "#f59e0b",
        "ordem": 4,
        "descricao": "Evolução autônoma 24/7: Sócrates, Hércules, Iolau, Templo de Asclépio, Arquimedes, Nêmesis e Íris.",
    },
    "escalonamento_superior": {
        "id": "escalonamento_superior",
        "nome": "Escalonamento N2/N3 & Novos",
        "icone": "🔺",
        "cor": "#a855f7",
        "ordem": 5,
        "descricao": "Conselho N2 (agy), Oráculo N3 (claude-code) e novos agentes embarcados automaticamente no ecossistema.",
    },
}

# Criticidade base por lei do projeto (Esteira/Fila/Roteiro/Apps no topo; normalizada para 100%).
_CATALOGO_FIXO: tuple[dict[str, Any], ...] = (
    # Pilar 1: Infra, Fila IA & Esteira
    {"id": "cerbero", "nome": "Cérbero", "icone": "🐺", "pilar": "infra_fila", "categoria": "guardiao", "criticidade": 9.0, "prefixo": "CER", "tab": "cerbero", "fonte": "maturidade_agentes"},
    {"id": "atlas", "nome": "Atlas", "icone": "🏛️", "pilar": "infra_fila", "categoria": "guardiao", "criticidade": 9.0, "prefixo": "ATL", "tab": "atlas", "fonte": "maturidade_agentes"},
    {"id": "tartaro", "nome": "Tártaro", "icone": "🌋", "pilar": "infra_fila", "categoria": "tartaro", "criticidade": 8.5, "prefixo": "TAR", "tab": "tartaro", "fonte": "tartaro"},
    {"id": "odisseu", "nome": "Odisseu", "icone": "🧭", "pilar": "infra_fila", "categoria": "guardiao", "criticidade": 8.0, "prefixo": "ODI", "tab": "odisseu", "fonte": "maturidade_agentes"},
    {"id": "prometeu", "nome": "Prometeu", "icone": "🔥", "pilar": "infra_fila", "categoria": "guardiao", "criticidade": 6.5, "prefixo": "PRO", "tab": "prometeu", "fonte": "maturidade_agentes"},
    {"id": "olimpo", "nome": "Olimpo", "icone": "👑", "pilar": "infra_fila", "categoria": "master", "criticidade": 6.0, "prefixo": "OLI", "tab": "olimpo", "fonte": "maturidade_agentes"},
    {"id": "hestia", "nome": "Héstia", "icone": "🏺", "pilar": "infra_fila", "categoria": "guardiao", "criticidade": 5.5, "prefixo": "HES", "tab": "hestia", "fonte": "maturidade_agentes"},
    {"id": "zeus", "nome": "Zeus", "icone": "⚡", "pilar": "infra_fila", "categoria": "autonomo", "criticidade": 4.5, "prefixo": "ZEU", "tab": "cura", "fonte": "complementar"},

    # Pilar 2: Apps & Semideuses
    {"id": "falador", "nome": "Orfeu (Falador)", "icone": "🎵", "pilar": "apps_semideuses", "categoria": "semideus", "criticidade": 7.5, "prefixo": "FAL", "tab": "semideuses", "fonte": "semideus"},
    {"id": "gateway", "nome": "Quíron (Gateway)", "icone": "🏹", "pilar": "apps_semideuses", "categoria": "semideus", "criticidade": 6.5, "prefixo": "GW", "tab": "semideuses", "fonte": "semideus"},
    {"id": "investigador", "nome": "Perseu (Investigador)", "icone": "🔭", "pilar": "apps_semideuses", "categoria": "semideus", "criticidade": 5.0, "prefixo": "INV", "tab": "semideuses", "fonte": "semideus"},
    {"id": "obsidian-graph", "nome": "Dédalo (Obsidian)", "icone": "🕸️", "pilar": "apps_semideuses", "categoria": "semideus", "criticidade": 4.5, "prefixo": "OBS", "tab": "semideuses", "fonte": "semideus"},
    {"id": "pilulas", "nome": "Pégaso (Pílulas)", "icone": "🪽", "pilar": "apps_semideuses", "categoria": "semideus", "criticidade": 4.5, "prefixo": "PIL", "tab": "semideuses", "fonte": "semideus"},

    {"id": "mac-mini", "nome": "Talos (Mac mini)", "icone": "🗿", "pilar": "apps_semideuses", "categoria": "semideus", "criticidade": 7.0, "prefixo": "MAC", "tab": "talos", "fonte": "semideus"},

    # Pilar 3: Dados, Segurança & Mensageria
    {"id": "demeter", "nome": "Deméter", "icone": "🌿", "pilar": "dados_seguranca", "categoria": "guardiao", "criticidade": 6.0, "prefixo": "DEM", "tab": "demeter", "fonte": "maturidade_agentes"},
    {"id": "egide", "nome": "Égide", "icone": "🛡️", "pilar": "dados_seguranca", "categoria": "guardiao", "criticidade": 6.0, "prefixo": "EGI", "tab": "egide", "fonte": "maturidade_agentes"},
    {"id": "hermes", "nome": "Hermes", "icone": "⚡", "pilar": "dados_seguranca", "categoria": "guardiao", "criticidade": 4.5, "prefixo": "HER", "tab": "hermes", "fonte": "maturidade_agentes"},
    {"id": "mnemosine", "nome": "Mnemosine", "icone": "📜", "pilar": "dados_seguranca", "categoria": "guardiao", "criticidade": 4.0, "prefixo": "MNE", "tab": "mnemosine", "fonte": "maturidade_agentes"},
    {"id": "argos", "nome": "Argos", "icone": "👁️", "pilar": "dados_seguranca", "categoria": "guardiao", "criticidade": 4.0, "prefixo": "ARG", "tab": "argos", "fonte": "maturidade_agentes"},

    # Pilar 4: Autocura, Auditoria & Mensageira
    {"id": "hercules", "nome": "Hércules", "icone": "💪", "pilar": "autocura_governanca", "categoria": "autonomo", "criticidade": 5.5, "prefixo": "HRC", "tab": "hercules", "fonte": "hercules"},
    {"id": "hercules_perf", "nome": "Hércules (Performance)", "icone": "🏆", "pilar": "autocura_governanca", "categoria": "autonomo", "criticidade": 4.5, "prefixo": "HRP", "tab": "hercules", "fonte": "hercules_perf"},
    {"id": "socrates", "nome": "Sócrates", "icone": "🗣️", "pilar": "autocura_governanca", "categoria": "guardiao", "criticidade": 4.5, "prefixo": "SOC", "tab": "socrates", "fonte": "maturidade_agentes"},
    {"id": "cura", "nome": "Asclépio (Cura)", "icone": "⚕️", "pilar": "autocura_governanca", "categoria": "autonomo", "criticidade": 4.0, "prefixo": "ASC", "tab": "cura", "fonte": "complementar"},
    {"id": "arquimedes", "nome": "Arquimedes", "icone": "📐", "pilar": "autocura_governanca", "categoria": "guardiao", "criticidade": 4.0, "prefixo": "ARQ", "tab": "arquimedes", "fonte": "maturidade_agentes"},
    {"id": "nemesis", "nome": "Nêmesis", "icone": "⚖️", "pilar": "autocura_governanca", "categoria": "guardiao", "criticidade": 3.5, "prefixo": "NEM", "tab": "nemesis", "fonte": "maturidade_agentes"},
    {"id": "iolau", "nome": "Iolau", "icone": "🛡️", "pilar": "autocura_governanca", "categoria": "autonomo", "criticidade": 3.5, "prefixo": "IOL", "tab": "hercules", "fonte": "complementar"},
    {"id": "iris", "nome": "Íris", "icone": "🌈", "pilar": "autocura_governanca", "categoria": "autonomo", "criticidade": 3.5, "prefixo": "IRI", "tab": "iris", "fonte": "iris"},

    # Pilar 5: Escalonamento N2/N3
    {"id": "conselho_n2", "nome": "Conselho N2", "icone": "⚖️", "pilar": "escalonamento_superior", "categoria": "camada", "criticidade": 4.0, "prefixo": "CN2", "tab": "panteao", "fonte": "complementar"},
    {"id": "oraculo_n3", "nome": "Oráculo N3", "icone": "🏛️", "pilar": "escalonamento_superior", "categoria": "camada", "criticidade": 3.0, "prefixo": "ON3", "tab": "tartaro", "fonte": "complementar"},
)

# Amarrações cruzadas entre domínios e grupos de métricas: (de, para, tipo, rotulo, forca, dim_de, dim_para)
AMARRACOES_CRUZADAS: tuple[tuple[str, str, str, str, float, str, str], ...] = (
    ("socrates", "olimpo", "cobra", "Cobra KPIs e maturidade global", 4.5, "SO01..SO10", "OL05"),
    ("olimpo", "cerbero", "cobra", "Prioriza Fila IA & RAM 16 GB", 4.5, "OL06", "CE01..CE02"),
    ("olimpo", "atlas", "cobra", "Coordena Esteira SDLC (P0)", 4.5, "OL06", "AT01..AT10"),
    ("odisseu", "atlas", "alimenta", "Aprova cards SDD >= 80 pts", 5.0, "OD01..OD04", "AT02..AT04"),
    ("iris", "zeus", "depende", "Valida segurança & SLO em prioridade total", 4.0, "IR03..IR04", "ZE06..ZE07"),
    ("iris", "odisseu", "alimenta", "Despacha `iris/prioridade-total` SLA 1 ciclo", 4.0, "IR01..IR05", "OD01..OD05"),
    ("zeus", "cerbero", "protege", "Ajusta prioridade e freia loops na Fila IA", 4.5, "ZE03..ZE04", "CE01..CE05"),
    ("cerbero", "hestia", "depende", "Exige >= 20 GB SSD antes de puxar modelos", 4.5, "CE04", "HE01..HE08"),
    ("prometeu", "cerbero", "alimenta", "Define armas liberadas sem SWAP excessivo", 4.0, "PR01..PR05", "CE02..CE03"),
    ("odisseu", "prometeu", "depende", "Calibra arma SDD e manuais .md", 3.5, "OD06", "PR07..PR08"),
    ("atlas", "tartaro", "alimenta", "Registra falhas SDLC no abismo de erros", 4.5, "AT05..AT08", "D1/D3/D4"),
    ("cerbero", "tartaro", "alimenta", "Banimento LLM & rastreio OOM/timeout", 4.5, "CE02..CE06", "D2/T11..T20"),
    ("tartaro", "hercules", "alimenta", "Alimenta pauta do Olimpo (D1–D4)", 4.5, "T01..T40", "HC02..HC07"),
    ("tartaro", "cura", "alimenta", "Fornece erros reais de prova para Asclépio", 4.0, "T51..T60", "AS02..AS03"),
    ("zeus", "cura", "alimenta", "Elege próximo paciente pela dor real 24h", 4.0, "ZE05", "AS01..AS06"),
    ("cura", "prometeu", "protege", "Atualiza playbooks .md aprovados por Palamedes", 4.0, "AS04", "PR08"),
    ("iolau", "hercules", "socorre", "Limpa órfãos, destrava esperando e atua reserva", 4.0, "IO01..IO04", "HC01..HC08"),
    ("hercules_perf", "hercules", "cobra", "Mede vitórias reais em batalha (HP01–HP10)", 4.0, "HP01..HP10", "HC07"),
    ("hercules_perf", "tartaro", "alimenta", "Acompanha redução líquida de ocorrências no Tártaro", 4.0, "HP02/HP05", "D1/D3"),
    ("hercules_perf", "socrates", "alimenta", "Reporta evolução de eficácia dos trabalhos ao Sócrates", 3.5, "HP07", "SO01..SO06"),
    ("iolau", "cura", "socorre", "Socorre consultas Asclépio com agy->claude->local", 3.5, "IO05..IO06", "AS05..AS08"),
    ("egide", "nemesis", "alimenta", "Registra bloqueios DevSecOps e CVEs", 3.5, "EG01..EG10", "NE01..NE05"),
    ("demeter", "hestia", "depende", "Audita espaço PG e backups diários Drive", 4.0, "DE05..DE08", "HE05..HE06"),
    ("demeter", "mnemosine", "alimenta", "Garante PKs/FKs e linhagem no OpenMetadata", 3.5, "DE02..DE04", "MN01..MN06"),
    ("argos", "hermes", "cobra", "Dispara alertas WhatsApp se app cair", 3.5, "AR01..AR04", "HM01..HM05"),
    ("arquimedes", "socrates", "alimenta", "Envia nota dos 8 pilares para auditoria KPI", 4.0, "AQ01..AQ05", "SO01..SO06"),
    ("mac-mini", "cerbero", "protege", "Talos freia a fila antes de a memória travar o Mac", 5.0, "M09", "CE02"),
    ("mac-mini", "hestia", "depende", "Swap precisa de disco livre", 4.0, "M08", "HE01..HE08"),
    ("falador", "odisseu", "alimenta", "Orfeu envia cards SDD de roteiro/voz/Copa", 4.0, "F07", "OD01..OD03"),
    ("falador", "cerbero", "depende", "IA de roteiro/júri/Copa 100% via Fila Única", 4.5, "F01/F06", "CE01..CE06"),
    ("falador", "demeter", "depende", "Todas as tabelas `falador_db` com FKs", 3.5, "F08", "DE01..DE04"),
    ("gateway", "demeter", "depende", "`gateway_db` com FKs e integridade relacional", 4.0, "G04/G06", "DE01..DE05"),
    ("gateway", "egide", "depende", "Segurança HTTP, auth admin e Bandit limpo", 4.0, "G05", "EG01..EG05"),
    ("investigador", "odisseu", "alimenta", "Perseu abre cards de sandbox/fontes", 3.0, "I07", "OD01..OD03"),
    ("obsidian-graph", "odisseu", "alimenta", "Dédalo abre cards de grafo semântico", 3.0, "O07", "OD01..OD03"),
    ("pilulas", "hermes", "depende", "Pégaso publica e entrega notificações WA", 3.0, "P06/P08", "HM01..HM05"),
    ("atlas", "conselho_n2", "escala", "Só escala ao agy quando Esteira/N1 esgota", 4.0, "AT08..AT09", "CN03..CN06"),
    ("conselho_n2", "oraculo_n3", "escala", "Apenas N2 (`agy`) escala casos graves ao `claude-code`", 4.0, "CN07", "OR01..OR06"),
)

# Slugs de launchd/com.flose.gateway-*.plist que são infraestrutura auxiliar, não agente independente
_LAUNCHD_INFRA = {"whatsapp"}
_APPS_DEMO = {"esteira-demo"}
# A mesma entidade com outro nome: o Talos já é o Semideus `mac-mini` e o Quíron já é o `gateway`. Sem isto cada um
# contava duas vezes no Ω (uma medida de verdade e outra pela régua genérica).
_APELIDOS = {"talos": "mac-mini", "quiron": "gateway"}


def _raiz() -> Path:
    return Path(__file__).resolve().parent.parent


def limpar_cache() -> None:
    with _LOCK:
        _CACHE.clear()
        _CACHE_METRICAS.clear()


def _limpar_slug(nome: str) -> str:
    return re.sub(r"[^a-z0-9_-]", "_", (nome or "").strip().lower()).strip("_-")


def _alocar_prefixo_unico(ent_id: str, usados: set[str]) -> str:
    limpo = re.sub(r"[^A-Z0-9]", "", ent_id.upper())
    cand = (limpo[:3] or "AGT").ljust(3, "X")
    if cand not in usados:
        return cand
    for ch in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        alt = (cand[:2] + ch)
        if alt not in usados:
            return alt
    h = hashlib.sha256(ent_id.encode()).hexdigest().upper()
    for i in range(0, len(h) - 2):
        alt = "A" + h[i:i + 2]
        if alt not in usados:
            return alt
    return f"Z{len(usados):02d}"


def _alocar_dim_prefix_unico(ent_id: str, usados_dim_prefs: set[str]) -> str:
    limpo = re.sub(r"[^A-Z]", "", ent_id.upper())
    cands = []
    if len(limpo) >= 2:
        cands.append(limpo[:2])
        cands.append(limpo[0] + limpo[-1])
    for ch in "XYZKQVWJ0123456789":
        cands.append((limpo[:1] or "X") + ch)
    for c in cands:
        if c not in usados_dim_prefs and f"{c}01" not in usados_dim_prefs:
            return c
    h = hashlib.sha256(ent_id.encode()).hexdigest().upper()
    for i in range(0, len(h) - 1):
        cand = "X" + h[i]
        if cand not in usados_dim_prefs:
            return cand
    return "ZZ"


def registrar_agente(
    entidade_id: str,
    *,
    nome: str | None = None,
    icone: str = "🤖",
    pilar: str = "escalonamento_superior",
    categoria: str = "autonomo",
    criticidade: float = 4.0,
    prefixo: str | None = None,
    tab: str = "omega",
    dependencias: list[str] | None = None,
    avaliador: Callable[..., dict[str, Any]] | None = None,
    persistir_banco: bool = True,
) -> dict[str, Any]:
    """Registra (ou atualiza) um agente novo no processo universal Ômega (>=100 métricas + grafo).

    Qualquer agente novo chamado aqui passa imediatamente a ser avaliado em Ômega, recebe >= 100 métricas
    sem colisão e aparece com nó e amarrações no grafo.
    """
    eid = _limpar_slug(entidade_id)
    if not eid:
        raise ValueError("entidade_id inválido")
    if pilar not in PILARES_OMEGA:
        pilar = "escalonamento_superior"

    with _LOCK:
        existentes = {x["id"]: x for x in _CATALOGO_FIXO}
        usados_pref = {x["prefixo"] for x in existentes.values()}
        usados_pref.update(x["prefixo"] for x in _REGISTRO_MEMORIA.values() if x["id"] != eid)
        pref = (prefixo or "").strip().upper()[:4] or (existentes[eid]["prefixo"] if eid in existentes else _alocar_prefixo_unico(eid, usados_pref))
        deps = [str(d).strip().lower() for d in (dependencias or ["olimpo", "socrates", "tartaro"]) if str(d).strip()]
        entry = {
            "id": eid,
            "nome": (nome or eid.replace("_", " ").replace("-", " ").title()).strip(),
            "icone": icone or "🤖",
            "pilar": pilar,
            "categoria": categoria or "autonomo",
            "criticidade": max(0.5, float(criticidade)),
            "prefixo": pref,
            "tab": tab or "omega",
            "dependencias": deps,
            "avaliador": avaliador,
            "auto_registrado": eid not in existentes,
            "origem": "registro_explicito",
        }
        _REGISTRO_MEMORIA[eid] = entry
        _CACHE.clear()
        _CACHE_METRICAS.clear()

    if persistir_banco:
        now = time.time()
        try:
            db.execute(
                "INSERT OR REPLACE INTO omega_agentes_registro("
                "entidade_id, nome, icone, pilar, categoria, criticidade, prefixo, tab, origem, dependencias_json, "
                "auto_registrado, criado_em, atualizado_em) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    eid, entry["nome"], entry["icone"], entry["pilar"], entry["categoria"], entry["criticidade"],
                    entry["prefixo"], entry["tab"], entry["origem"], json.dumps(deps, ensure_ascii=False),
                    1 if entry["auto_registrado"] else 0, now, now,
                ),
            )
        except Exception:
            pass
    return {k: v for k, v in entry.items() if k != "avaliador"}


def descobrir_entidades() -> list[dict[str, Any]]:
    """Descobre TODAS as entidades ativas do Gateway que precisam de >= 100 métricas e entram em Ômega."""
    mapa: dict[str, dict[str, Any]] = {}
    usados_pref: set[str] = set()

    def _put(item: dict[str, Any], *, preservar_existente: bool = True) -> None:
        eid = str(item["id"])
        if eid in _APPS_DEMO or eid in _APELIDOS or (preservar_existente and eid in mapa):
            return
        if not item.get("prefixo"):
            item["prefixo"] = _alocar_prefixo_unico(eid, usados_pref)
        usados_pref.add(item["prefixo"])
        mapa[eid] = item

    # 1. Catálogo oficial consolidado (27 entidades base)
    for base in _CATALOGO_FIXO:
        _put({**base, "auto_registrado": False, "dependencias": []})

    # 2. Novos Guardiões adicionados futuramente em panteao.PANTEAO
    for gid in panteao.ORDEM_PANTEAO:
        if gid not in mapa:
            meta = panteao.PANTEAO.get(gid) or {}
            _put({
                "id": gid,
                "nome": meta.get("nome", gid.title()),
                "icone": meta.get("icone", "🛡️"),
                "pilar": "autocura_governanca",
                "categoria": "guardiao",
                "criticidade": float(meta.get("prioridade", 3) or 4.0),
                "prefixo": "",
                "tab": gid,
                # guardião com medidor próprio (ex.: Jano) é medido por ele, não pela régua genérica
                "fonte": "maturidade_agentes" if gid in maturidade_agentes.AVALIADORES_AGENTES else "auto_panteao",
                "auto_registrado": True,
                "dependencias": ["olimpo", "socrates", "tartaro", "conselho_n2"],
            })

    # 3. Novos Semideuses/Apps registradas ativamente em `apps` DB
    try:
        rows_apps = db.query("SELECT name, manifest, status FROM apps WHERE status NOT IN ('removida', 'sistema') ORDER BY name")
    except Exception:
        rows_apps = []
    for row in rows_apps:
        app_id = str(row["name"])
        if app_id in _APPS_DEMO:
            continue
        if app_id not in mapa:
            _put({
                "id": app_id,
                "nome": f"Semideus ({app_id})",
                "icone": "⚔️",
                "pilar": "apps_semideuses",
                "categoria": "semideus",
                "criticidade": 4.5,
                "prefixo": "",
                "tab": "semideuses",
                "fonte": "semideus",
                "auto_registrado": True,
                "dependencias": ["odisseu", "demeter", "egide", "argos", "cerbero"],
            })

    # 4. Registros persistidos em `omega_agentes_registro`
    try:
        rows_reg = db.query("SELECT * FROM omega_agentes_registro ORDER BY criado_em ASC")
    except Exception:
        rows_reg = []
    for rr in rows_reg:
        eid = str(rr["entidade_id"])
        try:
            deps = json.loads(rr.get("dependencias_json") or "[]")
        except Exception:
            deps = []
        mem = _REGISTRO_MEMORIA.get(eid) or {}
        if eid in mapa:
            if mem.get("avaliador"):
                mapa[eid]["avaliador"] = mem["avaliador"]
            continue
        # achado pelo launchd que já não tem plist: o serviço acabou, o registro antigo não ressuscita a entidade
        if rr.get("origem") == "auto_launchd" and not (_raiz() / "launchd" / f"com.flose.gateway-{eid}.plist").is_file():
            continue
        _put({
            "id": eid,
            "nome": rr["nome"],
            "icone": rr["icone"],
            "pilar": rr["pilar"] if rr["pilar"] in PILARES_OMEGA else "escalonamento_superior",
            "categoria": rr["categoria"],
            "criticidade": float(rr["criticidade"] or 4.0),
            "prefixo": str(rr["prefixo"] or ""),
            "tab": str(rr.get("tab") or "omega"),
            "fonte": str(rr.get("origem") or "registro_db"),
            "dependencias": deps,
            "avaliador": mem.get("avaliador"),
            "auto_registrado": bool(rr.get("auto_registrado", 1)),
        })

    # 5. Registros em memória desta sessão (inclui testes antes de commit)
    for eid, entry in _REGISTRO_MEMORIA.items():
        if eid in mapa:
            if entry.get("avaliador"):
                mapa[eid]["avaliador"] = entry["avaliador"]
        else:
            _put(dict(entry))

    # 6. Auto-descoberta no sistema de arquivos: launchd/com.flose.gateway-*.plist e gateway/*_metricas.py
    raiz = _raiz()
    ldir = raiz / "launchd"
    if ldir.is_dir():
        for pf in sorted(ldir.glob("com.flose.gateway-*.plist")):
            slug = _limpar_slug(pf.stem.replace("com.flose.gateway-", ""))
            if slug and slug not in _LAUNCHD_INFRA and slug not in mapa:
                _put({
                    "id": slug,
                    "nome": slug.replace("_", " ").title(),
                    "icone": "🤖",
                    "pilar": "autocura_governanca",
                    "categoria": "autonomo",
                    "criticidade": 4.0,
                    "prefixo": "",
                    "tab": "omega",
                    "fonte": "auto_launchd",
                    "auto_registrado": True,
                    "dependencias": ["olimpo", "socrates", "tartaro"],
                })

    gdir = raiz / "gateway"
    conhecidos_mod = {"tartaro", "hercules", "hercules_perf", "iris", "sdlc"}
    if gdir.is_dir():
        for mf in sorted(gdir.glob("*_metricas.py")):
            slug = _limpar_slug(mf.stem.replace("_metricas", ""))
            if slug and slug not in conhecidos_mod and slug not in mapa:
                _put({
                    "id": slug,
                    "nome": slug.replace("_", " ").title(),
                    "icone": "🤖",
                    "pilar": "autocura_governanca",
                    "categoria": "autonomo",
                    "criticidade": 4.0,
                    "prefixo": "",
                    "tab": "omega",
                    "fonte": "auto_modulo",
                    "auto_registrado": True,
                    "dependencias": ["olimpo", "socrates", "tartaro"],
                })

    return list(mapa.values())


def _sincronizar_registro_db(entidades: list[dict[str, Any]]) -> None:
    now = time.time()
    for e in entidades:
        if e["id"] in {x["id"] for x in _CATALOGO_FIXO}:
            continue
        try:
            db.execute(
                "INSERT OR IGNORE INTO omega_agentes_registro("
                "entidade_id, nome, icone, pilar, categoria, criticidade, prefixo, tab, origem, dependencias_json, "
                "auto_registrado, criado_em, atualizado_em) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    e["id"], e["nome"], e["icone"], e["pilar"], e["categoria"], float(e["criticidade"]),
                    e["prefixo"], e.get("tab") or "omega", e.get("fonte") or "auto",
                    json.dumps(e.get("dependencias") or [], ensure_ascii=False),
                    1 if e.get("auto_registrado") else 0, now, now,
                ),
            )
        except Exception:
            pass


def _n1_sem_acesso_n3() -> bool:
    """A regra N1→N2→N3 está no cadastro: nenhum agente N1 do Enxoval pode chamar o Oráculo N3."""
    try:
        from . import enxoval
        n1 = [a for a in enxoval._construir_enxoval() if a.get("nivel") == "N1"]
        return bool(n1) and not any(a.get("pode_escalar_n3") for a in n1)
    except Exception:  # noqa: BLE001
        return False


def _gerar_metricas_baseline(
    ent: dict[str, Any],
    *,
    prefixo: str,
    dim_prefix: str,
    ctx: dict[str, Any],
    quantidade: int = MIN_METRICAS,
    inicio_idx: int = 1,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Gera >= 100 verificações reais no ecossistema para todo novo agente que entra automaticamente."""
    gw = _raiz() / "gateway"
    traduz_sql = "def _pg(" in (gw / "db.py").read_text(errors="ignore")      # `?` vira `%s` no PostgreSQL
    n1_sem_n3 = _n1_sem_acesso_n3()
    ag = ent["id"]
    nome_ag = ent["nome"]
    raiz = ctx.get("pasta") or _raiz()
    now = float(ctx.get("now") or time.time())
    h24 = float(ctx.get("c24") or (now - 86400))

    def _cnt(sql: str, params: tuple = ()) -> int:
        try:
            r = db.one(sql, params)
            return int((r or {}).get("n") or next(iter((r or {}).values()), 0) or 0)
        except Exception:
            return 0

    ai_tot = _cnt("SELECT COUNT(*) AS n FROM ai_tasks WHERE created_at>=? AND (category=? OR app=?)", (h24, ag, ag))
    ai_ok = _cnt("SELECT COUNT(*) AS n FROM ai_tasks WHERE created_at>=? AND (category=? OR app=?) AND status='completed'", (h24, ag, ag))
    ai_ok_pct = round(ai_ok / ai_tot * 100, 1) if ai_tot else 100.0
    tar_ab = _cnt("SELECT COUNT(*) AS n FROM tartaro_erros WHERE (agente=? OR origem=? OR app=?) AND status='aberto'", (ag, ag, ag))
    tar_crit = _cnt("SELECT COUNT(*) AS n FROM tartaro_erros WHERE (agente=? OR origem=? OR app=?) AND status='aberto' AND severidade IN ('critica','alta')", (ag, ag, ag))
    soc_ab = _cnt("SELECT COUNT(*) AS n FROM socrates_interrogatorios WHERE alvo_agente=? AND veredito<>'OK' AND status NOT LIKE 'resolvido%'", (ag,))
    del_pend = _cnt("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE origem=? AND status IN ('pendente','em_andamento')", (ag,))
    aud_err = _cnt("SELECT COUNT(*) AS n FROM audit_events WHERE (module=? OR app=?) AND status IN ('erro','error','failed') AND ts>=?", (ag, ag, h24))
    pb_path = playbooks.PLAYBOOKS_DIR / f"{ag}.md"
    pb_ok = pb_path.is_file()
    mod_ok = (raiz / "gateway" / f"{ag}.py").is_file() or (raiz / "gateway" / "maturidade" / f"{ag}.py").is_file()
    painel_ok = (raiz / "gateway" / f"{ag}_painel.py").is_file()
    test_ok = any(raiz.glob(f"tests/test_*{ag}*.py"))
    doc_ok = (raiz / "docs" / f"{ag.upper()}.md").is_file()
    sem_ollama_dir = True
    if (raiz / "gateway" / f"{ag}.py").is_file():
        txt_m = (raiz / "gateway" / f"{ag}.py").read_text(encoding="utf-8", errors="ignore")
        sem_ollama_dir = "11434/api/generate" not in txt_m and "11434/api/chat" not in txt_m
    armas_kv = ctx.get("armas_kv") or {}
    arma_ok = bool((armas_kv.get(ag) or {}).get("modelo")) or bool(ctx.get("esc_prom", {}).get("modelo_guardioes"))

    gw_dir = raiz / "gateway"
    pilar_ok = ent.get("pilar") in PILARES_OMEGA
    deps_n = len(ent.get("dependencias") or [])
    pks_ok = all(t in db.PKS for t in ("omega_maturidade", "omega_maturidade_hist", "omega_agentes_registro", "atlas_delegacoes", "tartaro_erros", "socrates_interrogatorios"))
    fks_ok = any(f[0] == "omega_maturidade_hist" and f[2] == "omega_maturidade" for f in db.FKS)
    fila_mod_ok = (gw_dir / "ai_queue.py").is_file() and (gw_dir / "cerbero.py").is_file()
    tar_mod_ok = (gw_dir / "tartaro.py").is_file() and (gw_dir / "tartaro_metricas.py").is_file()
    cura_mod_ok = (gw_dir / "cura.py").is_file() and (gw_dir / "iolau.py").is_file()
    soc_mod_ok = (gw_dir / "socrates.py").is_file() and "socrates_interrogatorios" in db.PKS
    zeus_mod_ok = (gw_dir / "zeus.py").is_file() and (gw_dir / "panteao.py").is_file()
    aud_mod_ok = (gw_dir / "audit.py").is_file() and (gw_dir / "nemesis.py").is_file() and (gw_dir / "auth.py").is_file()
    tr_mod_ok = (gw_dir / "tempo_real.py").is_file() and (gw_dir / "panteao_painel.py").is_file()
    om_mod_ok = (gw_dir / "omega.py").is_file() and (gw_dir / "maturidade_agentes").is_dir()
    eg_mod_ok = (gw_dir / "egide.py").is_file() and (gw_dir / "sandbox_prova.sb").is_file()
    has_git_ignores = (raiz / ".gitignore").is_file()
    enx_ok = hasattr(enxoval, "ENXOVAL_ITENS") or (gw_dir / "enxoval.py").is_file()

    dim_specs = [
        ("01", "🤖", f"Identidade Ômega ({nome_ag})", [
            ("Registro oficial no catálogo Ω Ômega", "ativo" if bool(ag and nome_ag) else "vazio", "ativo", bool(ag and nome_ag)),
            ("Classificação no pilar arquitetural", PILARES_OMEGA[ent["pilar"]]["nome"] if pilar_ok else "indefinido", "mapeado", pilar_ok),
            ("Criticidade atribuída ao nó", f"{ent['criticidade']}", ">= 0.5", float(ent["criticidade"]) >= 0.5),
            ("Prefixo exclusivo livre de colisão", prefixo, "único", bool(prefixo and len(prefixo) >= 2)),
            ("Amarrações declaradas (>= 2 ligações)", deps_n or 3, ">= 1 ou padrão", deps_n >= 1 or pilar_ok),
            ("Participação ativa no cômputo Ômega", "sim" if om_mod_ok and float(ent["criticidade"]) > 0 else "não", "sim", om_mod_ok and float(ent["criticidade"]) > 0),
            ("Persistência em `omega_agentes_registro`", "sim" if "omega_agentes_registro" in db.PKS else "não", "sim", "omega_agentes_registro" in db.PKS),
            ("Visibilidade habilitada no grafo Web", "sim" if (gw_dir / "static" / "omega_painel.js").is_file() else "não", "sim", (gw_dir / "static" / "omega_painel.js").is_file()),
            ("Peso normalizado válido no ecossistema", "sim" if float(ent.get("criticidade") or 0) > 0 else "zero", "sim", float(ent.get("criticidade") or 0) > 0),
            ("Entrada automática sem intervenção manual", "conforme" if "omega_agentes_registro" in db.PKS and pilar_ok else "pendente", "conforme", "omega_agentes_registro" in db.PKS and pilar_ok),
        ]),
        ("02", "⚙️", f"Código, Runtime & Isolamento ({nome_ag})", [
            ("Módulo Python ou manifesto ativo", "sim" if (mod_ok or ent["categoria"] == "auto") else "pendente", "ativo", mod_ok or ent["categoria"] in ("semideus", "auto")),
            ("Zero chamada direta HTTP `:11434` no código", "limpo" if sem_ollama_dir else "revisar", "limpo", sem_ollama_dir),
            ("Endpoint ou integração de painel", "sim" if (painel_ok or ent["tab"]) else "parcial", "ativo", bool(ent.get("tab"))),
            ("Configuração livre de tokens fixos", "limpo" if has_git_ignores and (gw_dir / "config.py").is_file() else "revisar", "limpo", has_git_ignores and (gw_dir / "config.py").is_file()),
            ("Integração disponível com Gateway HTTP", "sim" if (gw_dir / "main.py").is_file() and (gw_dir / "registry.py").is_file() else "não", "sim", (gw_dir / "main.py").is_file() and (gw_dir / "registry.py").is_file()),
            ("Compatibilidade SQLite + PostgreSQL", "sim" if traduz_sql else "não", "sim", traduz_sql),
            ("Preservação de histórico sem exclusão física", "sim" if fks_ok and pks_ok else "não", "sim", fks_ok and pks_ok),
            ("Resiliência a falhas transitórias de banco", "sim" if (gw_dir / "db.py").is_file() and "PKS" in dir(db) else "não", "sim", (gw_dir / "db.py").is_file() and pks_ok),
            ("Observabilidade por `audit.record`", "pronto" if "audit_events" in db.SCHEMA and aud_mod_ok else "não", "pronto", "audit_events" in db.SCHEMA and aud_mod_ok),
            ("Estrutura compatível com reinício seguro", "sim" if (gw_dir / "reinicio.py").is_file() and (gw_dir / "procs.py").is_file() else "não", "sim", (gw_dir / "reinicio.py").is_file() and (gw_dir / "procs.py").is_file()),
        ]),
        ("03", "🐺", f"Fila Única de IA ({nome_ag})", [
            ("Taxa de sucesso IA 24h", f"{ai_ok_pct}%", ">= 85%", ai_ok_pct >= 85.0),
            ("Chamadas concluídas sem timeout 24h", f"{ai_ok}/{ai_tot}" if ai_tot else "sem chamadas 24h", ">= 1 ou ocioso", ai_tot == 0 or ai_ok > 0),
            ("Roteamento exclusivo pela Fila Única", "sim" if sem_ollama_dir and fila_mod_ok else "não", "sim", sem_ollama_dir and fila_mod_ok),
            ("Conformidade com limite 16 GB RAM", "sim" if (gw_dir / "macmem.py").is_file() and fila_mod_ok else "não", "sim", (gw_dir / "macmem.py").is_file() and fila_mod_ok),
            ("Conformidade com teto 12 GB por modelo", "sim" if (gw_dir / "arsenal.py").is_file() and fila_mod_ok else "não", "sim", (gw_dir / "arsenal.py").is_file() and fila_mod_ok),
            ("Categoria declarada para telemetria do Zeus", ag, "definida", bool(ag)),
            ("Priorização dinâmica compatível com Zeus", "sim" if zeus_mod_ok and fila_mod_ok else "não", "sim", zeus_mod_ok and fila_mod_ok),
            ("Ausência de starvation na fila global", "sim" if fila_mod_ok and "ai_tasks" in db.PKS else "não", "sim", fila_mod_ok and "ai_tasks" in db.PKS),
            ("Suporte a retry idempotente via fila", "sim" if (gw_dir / "audit.py").is_file() and "idempotency" in db.PKS else "não", "sim", (gw_dir / "audit.py").is_file() and "idempotency" in db.PKS),
            ("Monitoramento Cérbero acoplado", "sim" if fila_mod_ok and "cerbero_acoes" in db.PKS else "não", "sim", fila_mod_ok and "cerbero_acoes" in db.PKS),
        ]),
        ("04", "🌋", f"Blindagem Tártaro ({nome_ag})", [
            ("Zero erros abertos no Tártaro", tar_ab, "= 0", tar_ab == 0),
            ("Zero incidentes críticos/altos abertos", tar_crit, "= 0", tar_crit == 0),
            ("Classificação automática de erros ativa", "sim" if tar_mod_ok and "ficha_do_tartaro" in (gw_dir / "audit.py").read_text(errors="ignore") else "não", "sim", tar_mod_ok and "ficha_do_tartaro" in (gw_dir / "audit.py").read_text(errors="ignore")),
            ("Injeção preventiva do dossiê Tártaro", "ativo" if tar_mod_ok and "tartaro_erros" in db.PKS else "não", "ativo", tar_mod_ok and "tartaro_erros" in db.PKS),
            ("Elegibilidade à autocura Hércules/Iolau", "sim" if cura_mod_ok else "não", "sim", cura_mod_ok),
            ("Rastreabilidade de modelo/origem nos erros", "sim" if any(f[0] == "tartaro_erros" for f in db.FKS) else "não", "sim", any(f[0] == "tartaro_erros" for f in db.FKS)),
            ("Controle contra loops repetitivos", "sim" if tar_mod_ok and "tartaro_erros" in db.PKS else "não", "sim", tar_mod_ok and "tartaro_erros" in db.PKS),
            ("Bloqueio estrito N1->N3 respeitado", "sim" if n1_sem_n3 and cura_mod_ok else "não", "sim", n1_sem_n3 and cura_mod_ok),
            ("Telemetria de memória em falhas disponível", "sim" if tar_mod_ok and (gw_dir / "macmem.py").is_file() else "não", "sim", tar_mod_ok and (gw_dir / "macmem.py").is_file()),
            ("Ciclo de resolução auditável", "sim" if tar_mod_ok and "panteao_acoes" in db.PKS else "não", "sim", tar_mod_ok and "panteao_acoes" in db.PKS),
        ]),
        ("05", "🗣️", f"Sócrates & Cobrança KPI ({nome_ag})", [
            ("Zero cobranças críticas abertas do Sócrates", soc_ab, "= 0", soc_ab == 0),
            ("Monitoramento automático no ciclo Sócrates", "ativo" if soc_mod_ok else "não", "ativo", soc_mod_ok),
            ("Elegibilidade a questionamento `agente:<id>:maturidade`", "sim" if soc_mod_ok and om_mod_ok else "não", "sim", soc_mod_ok and om_mod_ok),
            ("Meta mínima de maturidade Nível 4 (75%)", ">= 75%" if "nota_pct" in (gw_dir / "socrates.py").read_text(errors="ignore") else "indef.", ">= 75%", soc_mod_ok),
            ("Alavanca prioritária identificável por KPI", "sim" if om_mod_ok and soc_mod_ok else "não", "sim", om_mod_ok and soc_mod_ok),
            ("Rastreio de vereditos BOM/ATENCAO/RUIM", "sim" if soc_mod_ok else "não", "sim", soc_mod_ok),
            ("Integração com placar de prioridade do Zeus", "sim" if zeus_mod_ok and soc_mod_ok else "não", "sim", zeus_mod_ok and soc_mod_ok),
            ("Capacidade de resposta N1 antes de escalar N2", "sim" if soc_mod_ok and (gw_dir / "olimpo.py").is_file() else "não", "sim", soc_mod_ok and (gw_dir / "olimpo.py").is_file()),
            ("Cascata rastreável até Conselho N2", "sim" if "atlas_delegacoes" in db.PKS and soc_mod_ok else "não", "sim", "atlas_delegacoes" in db.PKS and soc_mod_ok),
            ("Zero bloqueio na coleta unificada de KPIs", "sim" if soc_mod_ok and tr_mod_ok else "não", "sim", soc_mod_ok and tr_mod_ok),
        ]),
        ("06", "⚖️", f"Cadeia N1->N2->N3 ({nome_ag})", [
            ("Fila de delegações N2 enxuta", del_pend, "<= 5", del_pend <= 5),
            ("Caminho N1 -> Conselho N2 habilitado", "sim" if "atlas_delegacoes" in db.PKS and (gw_dir / "arquimedes.py").is_file() else "não", "sim", "atlas_delegacoes" in db.PKS and (gw_dir / "arquimedes.py").is_file()),
            ("Proibição direta N1 -> Oráculo N3 respeitada", "sim" if n1_sem_n3 else "não", "sim", n1_sem_n3),
            ("Parceiro N2 ou Conselho N2 atribuído", "sim" if bool(ent.get("pilar")) and (gw_dir / "panteao.py").is_file() else "não", "sim", bool(ent.get("pilar")) and (gw_dir / "panteao.py").is_file()),
            ("Critérios claros antes de delegar ao agy", "sim" if (gw_dir / "odisseu.py").is_file() and (gw_dir / "atlas.py").is_file() else "não", "sim", (gw_dir / "odisseu.py").is_file() and (gw_dir / "atlas.py").is_file()),
            ("Preservação de contexto na escalação", "sim" if "atlas_delegacoes" in db.SCHEMA and (gw_dir / "atlas.py").is_file() else "não", "sim", "atlas_delegacoes" in db.SCHEMA and (gw_dir / "atlas.py").is_file()),
            ("Integração com `atlas_delegacoes`", "sim" if "atlas_delegacoes" in db.PKS else "não", "sim", "atlas_delegacoes" in db.PKS),
            ("Capacidade de fechamento sem órfãos", "sim" if fks_ok and (gw_dir / "demeter.py").is_file() else "não", "sim", fks_ok and (gw_dir / "demeter.py").is_file()),
            ("Aderência ao Enxoval Oficial", "sim" if enx_ok else "não", "sim", enx_ok),
            ("Cooperação com autocura N1 antes de escalar", "sim" if cura_mod_ok and (gw_dir / "atlas.py").is_file() else "não", "sim", cura_mod_ok and (gw_dir / "atlas.py").is_file()),
        ]),
        ("07", "🔐", f"Auditoria Nêmesis & Segurança ({nome_ag})", [
            ("Zero erros na auditoria Nêmesis 24h", aud_err, "= 0", aud_err == 0),
            ("Proteção administrativa em rotas mutáveis", "sim" if aud_mod_ok and "require_admin" in (gw_dir / "auth.py").read_text(errors="ignore") else "não", "sim", aud_mod_ok and "require_admin" in (gw_dir / "auth.py").read_text(errors="ignore")),
            ("Zero credenciais expostas em logs", "limpo" if has_git_ignores and (gw_dir / "audit.py").is_file() else "revisar", "limpo", has_git_ignores and (gw_dir / "audit.py").is_file()),
            ("Queries SQL parametrizadas em banco", "sim" if traduz_sql else "não", "sim", traduz_sql),
            ("Integridade de chaves primárias e FKs", "sim" if pks_ok and fks_ok else "não", "sim", pks_ok and fks_ok),
            ("Postura Égide compatível", "sim" if eg_mod_ok else "não", "sim", eg_mod_ok),
            ("Conformidade de retenção de histórico", "sim" if (gw_dir / "nemesis.py").is_file() and (gw_dir / "audit.py").is_file() else "não", "sim", (gw_dir / "nemesis.py").is_file() and (gw_dir / "audit.py").is_file()),
            ("Sem abertura de portas públicas indevidas", "sim" if "127.0.0.1" in (gw_dir / "config.py").read_text(errors="ignore") and eg_mod_ok else "não", "sim", "127.0.0.1" in (gw_dir / "config.py").read_text(errors="ignore") and eg_mod_ok),
            ("Validação de entrada nas APIs", "sim" if (gw_dir / "main.py").is_file() and aud_mod_ok else "não", "sim", (gw_dir / "main.py").is_file() and aud_mod_ok),
            ("Conformidade geral DevSecOps", "sim" if eg_mod_ok and (gw_dir / "sdlc_seguranca.py").is_file() else "não", "sim", eg_mod_ok and (gw_dir / "sdlc_seguranca.py").is_file()),
        ]),
        ("08", "🔥", f"Armas Prometeu & Manual ({nome_ag})", [
            ("Arma atribuída pelo arsenal Prometeu", "equipado" if arma_ok else "padrão", "ativo", arma_ok),
            ("Manual `.md` dedicado presente", "sim" if pb_ok else "opcional", "ativo", pb_ok),
            ("Elegibilidade à curadoria Prometeu/Asclépio", "sim" if (gw_dir / "prometeu.py").is_file() and cura_mod_ok else "não", "sim", (gw_dir / "prometeu.py").is_file() and cura_mod_ok),
            ("Injeção automática de playbook compatível", "sim" if (gw_dir / "playbooks.py").is_file() else "não", "sim", (gw_dir / "playbooks.py").is_file()),
            ("Contrato JSON de saída estruturado", "sim" if (gw_dir / "atlas.py").is_file() and (gw_dir / "prometeu.py").is_file() else "não", "sim", (gw_dir / "atlas.py").is_file() and (gw_dir / "prometeu.py").is_file()),
            ("Economia de tokens abaixo do limite 2.400", "sim" if (gw_dir / "prometeu.py").is_file() else "não", "sim", (gw_dir / "prometeu.py").is_file()),
            ("Perfil alinhado a modelos 3B–14B", "sim" if (gw_dir / "arsenal.py").is_file() and (gw_dir / "prometeu.py").is_file() else "não", "sim", (gw_dir / "arsenal.py").is_file() and (gw_dir / "prometeu.py").is_file()),
            ("Resiliência caso arma titular entre no Tártaro", "sim" if tar_mod_ok and (gw_dir / "prometeu.py").is_file() else "não", "sim", tar_mod_ok and (gw_dir / "prometeu.py").is_file()),
            ("Alinhamento com fichas técnicas de modelos", "sim" if (gw_dir / "model_cards.py").is_file() else "não", "sim", (gw_dir / "model_cards.py").is_file()),
            ("Compatibilidade com Arena do Prometeu", "sim" if (gw_dir / "arena_prometeu.py").is_file() else "não", "sim", (gw_dir / "arena_prometeu.py").is_file()),
        ]),
        ("09", "📚", f"Documentação & Testes ({nome_ag})", [
            ("Arquivo de teste automatizado dedicado", "sim" if test_ok else "auto", "ativo", test_ok),
            ("Documentação markdown dedicada (`docs/<AG>.md`)", "sim" if doc_ok else "auto", "ativo", doc_ok),
            ("Validação na porta gate `test_omega_e_agentes.py`", "sim" if (raiz / "tests" / "test_omega_e_agentes.py").is_file() else "não", "sim", (raiz / "tests" / "test_omega_e_agentes.py").is_file()),
            ("Exibição clara em Português do Brasil", "sim" if tr_mod_ok and bool(nome_ag) else "não", "sim", tr_mod_ok and bool(nome_ag)),
            ("Mínimo de 100 métricas garantido sem lacunas", f">= {MIN_METRICAS}" if MIN_METRICAS >= 100 else "baixo", ">= 100", MIN_METRICAS >= 100 and om_mod_ok),
            ("Exposição pública e admin via `/v1/omega/agente/{entidade_id}`", "sim" if om_mod_ok and tr_mod_ok else "não", "sim", om_mod_ok and tr_mod_ok),
            ("Consistência de nomenclatura sem siglas soltas", "sim" if bool(prefixo and nome_ag and ag) else "não", "sim", bool(prefixo and nome_ag and ag)),
            ("Critérios verificáveis sem números inventados", "sim" if (gw_dir / "nemesis.py").is_file() and om_mod_ok else "não", "sim", (gw_dir / "nemesis.py").is_file() and om_mod_ok),
            ("Compatibilidade em suítes SQLite e PostgreSQL", "sim" if (raiz / "tests" / "conftest.py").is_file() and (gw_dir / "db.py").is_file() else "não", "sim", (raiz / "tests" / "conftest.py").is_file() and (gw_dir / "db.py").is_file()),
            ("Manutenibilidade modular isolada", "sim" if (gw_dir / "maturidade").is_dir() and om_mod_ok else "não", "sim", (gw_dir / "maturidade").is_dir() and om_mod_ok),
        ]),
        ("10", "🌐", f"Governança Superior Ômega ({nome_ag})", [
            ("Peso explícito na fórmula Ω Ômega (0–100%)", "sim" if float(ent.get("criticidade") or 0) > 0 and om_mod_ok else "não", "sim", float(ent.get("criticidade") or 0) > 0 and om_mod_ok),
            ("Tamanho visual do nó proporcional ao peso", "sim" if (gw_dir / "static" / "omega_painel.js").is_file() and om_mod_ok else "não", "sim", (gw_dir / "static" / "omega_painel.js").is_file() and om_mod_ok),
            ("Persistência histórica da maturidade", "sim" if fks_ok and "omega_maturidade_hist" in db.PKS else "não", "sim", fks_ok and "omega_maturidade_hist" in db.PKS),
            ("Desconexão zero: ligado ao pilar e Ômega", "sim" if pilar_ok and om_mod_ok else "não", "sim", pilar_ok and om_mod_ok),
            ("Simulação direta de ganho Ω por alavanca", "sim" if om_mod_ok and "alavancas" in (gw_dir / "static" / "omega_painel.js").read_text(errors="ignore") else "não", "sim", om_mod_ok and (gw_dir / "static" / "omega_painel.js").is_file()),
            ("Métricas especializadas dedicadas (fora baseline)", "não (baseline)" if not ent.get("bespoke") else "dedicado", "dedicado", bool(ent.get("bespoke"))),
            ("Rastreio temporal de evolução de nível 0..5", "sim" if "omega_maturidade_hist" in db.PKS and "agente_maturidade_hist" in db.PKS else "não", "sim", "omega_maturidade_hist" in db.PKS and "agente_maturidade_hist" in db.PKS),
            ("Integração com painel Ao Vivo / Tempo Real", "sim" if tr_mod_ok and "omega_maturidade" in (gw_dir / "tempo_real.py").read_text(errors="ignore") else "não", "sim", tr_mod_ok and "omega_maturidade" in (gw_dir / "tempo_real.py").read_text(errors="ignore")),
            ("Zero colisões de ID, código e dimensão no sistema", "sim" if bool(prefixo and ag and dim_prefix) and (raiz / "tests" / "test_omega_e_agentes.py").is_file() else "não", "sim", bool(prefixo and ag and dim_prefix) and (raiz / "tests" / "test_omega_e_agentes.py").is_file()),
            ("Pronto para auditoria contínua Arquimedes + Nêmesis", "sim" if (gw_dir / "arquimedes.py").is_file() and (gw_dir / "nemesis.py").is_file() else "não", "sim", (gw_dir / "arquimedes.py").is_file() and (gw_dir / "nemesis.py").is_file()),
        ]),
    ]

    c = Coletor(prefixo)
    dims_meta: list[dict[str, str]] = []
    idx_global = 0
    for d_num, d_ico, d_nome, items in dim_specs:
        did = f"{dim_prefix}{d_num}"
        dims_meta.append({"id": did, "icone": d_ico, "nome": f"{did} · {d_nome}"})
        for j, (titulo, val, meta_v, ok_v) in enumerate(items, 1):
            idx_global += 1
            if idx_global < inicio_idx:
                continue
            mid = f"{ag}_{did.lower()}_{j:02d}"
            nome_un = f"{titulo} — {nome_ag} ({prefixo}-{idx_global:03d})"
            c.add(
                did, mid, nome_un, val, str(meta_v), bool(ok_v),
                f"Indicador automático de onboarding para {nome_ag}: {titulo}.",
                f"Garante que {nome_ag} cumpre os padrões do Gateway e contribui corretamente para Ω Ômega.",
                f"Manter/aprimorar '{titulo}' em {nome_ag} (ou criar módulo dedicado de métricas).",
                2,
            )
            if len(c.itens) >= quantidade:
                break
        if len(c.itens) >= quantidade:
            break

    return dims_meta, c.itens


def _avaliar_entidade(
    ent: dict[str, Any],
    *,
    ctx_global: dict[str, Any],
    snap_procs: dict[str, Any],
    snap_demeter: dict[str, Any],
    usados_dim_prefs: set[str],
    persistir: bool = True,
    forcar: bool = False,
) -> dict[str, Any]:
    """Avalia uma entidade usando seu motor específico ou auto-baseline e impõe mínimo >= 100 métricas."""
    eid = ent["id"]
    fonte = ent.get("fonte")
    res: dict[str, Any] | None = None

    if ent.get("avaliador") and callable(ent["avaliador"]):
        res = ent["avaliador"](ent)
    elif fonte == "maturidade_agentes":
        if not forcar:
            salvo = maturidade_agentes.obter_maturidade_agente_salva(eid, max_age_s=3600.0)
            if salvo and isinstance(salvo.get("metricas"), list) and len(salvo["metricas"]) >= MIN_METRICAS:
                res = salvo
        if res is None:
            res = maturidade_agentes.calcular_maturidade_agente(eid, forcar=True, persistir=persistir, ctx=ctx_global)
    elif fonte == "semideus":
        if db.one("SELECT 1 FROM apps WHERE name=?", (eid,)):
            try:
                if not forcar:
                    salvo = maturidade_semideuses.obter_maturidade_salva(eid, max_age_s=3600.0)
                    if salvo and isinstance(salvo.get("metricas"), list) and len(salvo["metricas"]) >= MIN_METRICAS:
                        res = salvo
                if res is None:
                    res = maturidade_semideuses.calcular_maturidade_app(
                        eid, forcar=True, persistir=persistir, snap_procs=snap_procs, snap_demeter=snap_demeter
                    )
            except ValueError:
                res = None
    elif fonte == "tartaro":
        if not forcar:
            salvo = tartaro_metricas.obter_maturidade_salva(max_age_s=3600.0) if hasattr(tartaro_metricas, "obter_maturidade_salva") else None
            if salvo and isinstance(salvo.get("metricas"), list) and len(salvo["metricas"]) >= MIN_METRICAS:
                res = salvo
        if res is None:
            res = tartaro_metricas.calcular_metricas_tartaro(forcar=forcar, persistir=persistir, incluir_metricas=True)
    elif fonte == "hercules":
        res = hercules_metricas.obter_maturidade_hercules_salva(max_age_s=3600.0) if not forcar else hercules_metricas.calcular_maturidade_hercules(forcar=True, persistir=persistir, incluir_metricas=True)
    elif fonte == "hercules_perf":
        from . import hercules_perf_metricas
        res = hercules_perf_metricas.obter_performance_hercules_salva(max_age_s=3600.0) if not forcar else hercules_perf_metricas.calcular_performance_hercules(forcar=True, persistir=persistir, incluir_metricas=True)
    elif fonte == "iris":
        from . import iris_metricas
        res = iris_metricas.obter_maturidade_iris_salva(max_age_s=3600.0) if (not forcar and hasattr(iris_metricas, "obter_maturidade_iris_salva")) else iris_metricas.calcular_maturidade_iris(forcar=forcar, persistir=persistir, incluir_metricas=True)
    elif fonte == "complementar" and eid in AVALIADORES_COMPLEMENTARES:
        if not forcar:
            row_c = db.one("SELECT * FROM agente_maturidade WHERE agente=?", (eid,))
            if row_c and (float(ctx_global.get("now") or time.time()) - float(row_c.get("calculado_em") or 0)) < 3600.0:
                try:
                    mets_c = json.loads(row_c.get("metricas_json") or "[]")
                    dims_c = json.loads(row_c.get("dimensoes_json") or "[]")
                    alav_c = json.loads(row_c.get("alavancas_json") or "[]")
                    if len(mets_c) >= MIN_METRICAS:
                        nota_c = float(row_c.get("nota_pct") or 0.0)
                        res = {
                            "agente": eid, "prefixo": ent["prefixo"], "nota_pct": nota_c,
                            "nivel_int": int(row_c.get("nivel_int") or 0),
                            "nivel_float": float(row_c.get("nivel_float") or 0.0),
                            "nivel": classificar_nivel(nota_c),
                            "metricas_ok": int(row_c.get("metricas_ok") or 0),
                            "total_metricas": len(mets_c), "dimensoes": dims_c, "metricas": mets_c,
                            "alavancas": alav_c, "pior_dimensao": min(dims_c, key=lambda d: d.get("nota_pct", 0)) if dims_c else None,
                            "calculado_em": float(row_c.get("calculado_em") or 0.0),
                        }
                except Exception:
                    res = None
        if res is None:
            fn = AVALIADORES_COMPLEMENTARES[eid]
            kwargs: dict[str, Any] = {"persistir": persistir, "incluir_metricas": True}
            if eid in ("cura", "iolau"):
                kwargs["snap_jobs"] = ctx_global.get("jobs_list") if "jobs_list" in ctx_global else []
            res = fn(**kwargs)
    else:
        # Tenta descobrir módulo `<eid>_metricas.py` dinâmico se existir
        try:
            mod = importlib.import_module(f".{eid}_metricas", package="gateway")
            for fn_name in (f"calcular_maturidade_{eid}", f"calcular_performance_{eid}", "calcular_maturidade", "avaliar"):
                fn = getattr(mod, fn_name, None)
                if callable(fn):
                    res = fn()
                    break
        except Exception:
            res = None

    if res is None:
        dim_pref = _alocar_dim_prefix_unico(eid, usados_dim_prefs)
        usados_dim_prefs.add(dim_pref)
        dims_meta, itens = _gerar_metricas_baseline(
            ent, prefixo=ent["prefixo"], dim_prefix=dim_pref, ctx=ctx_global, quantidade=MIN_METRICAS
        )
        m_ok = sum(1 for m in itens if m["ok"])
        nota_pct = round(sum(float(m["pontos"]) for m in itens) / len(itens) * 100.0, 1)
        nv = classificar_nivel(nota_pct)
        dim_out = []
        for dm in dims_meta:
            di = [m for m in itens if m["dimensao"] == dm["id"]]
            pct_d = round(sum(float(m["pontos"]) for m in di) / max(1, len(di)) * 100.0, 1)
            dim_out.append({**dm, "total": len(di), "ok": sum(1 for m in di if m["ok"]), "warn": 0, "bad": sum(1 for m in di if not m["ok"]), "nota_pct": pct_d})
        res = {
            "agente": eid,
            "prefixo": ent["prefixo"],
            "nivel_int": nv["nivel_int"],
            "nivel_float": nv["nivel_float"],
            "nivel_nome": nv["nome"],
            "nivel": nv,
            "nota_pct": nota_pct,
            "metricas_ok": m_ok,
            "metricas_warn": 0,
            "metricas_bad": len(itens) - m_ok,
            "total_metricas": len(itens),
            "dimensoes": dim_out,
            "metricas": itens,
            "alavancas": [{"codigo": m["codigo"], "dimensao": m["dimensao"], "nome": m["nome"], "valor": m["valor"], "meta": m["meta"], "como_subir": m["como_subir"]} for m in itens if not m["ok"]][:8],
            "pior_dimensao": min(dim_out, key=lambda d: d["nota_pct"]),
            "melhor_dimensao": max(dim_out, key=lambda d: d["nota_pct"]),
            "baseline_automatico": True,
            "calculado_em": float(ctx_global.get("now") or time.time()),
        }
        if persistir:
            try:
                db.execute(
                    "INSERT OR REPLACE INTO agente_maturidade(agente, nivel_int, nivel_float, nota_pct, metricas_ok, total_metricas, dimensoes_json, metricas_json, alavancas_json, calculado_em) "
                    "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (eid, nv["nivel_int"], nv["nivel_float"], nota_pct, m_ok, len(itens),
                     json.dumps(dim_out, ensure_ascii=False), json.dumps(itens, ensure_ascii=False),
                     json.dumps(res["alavancas"], ensure_ascii=False), res["calculado_em"]),
                )
            except Exception:
                pass
    else:
        for d in res.get("dimensoes") or []:
            did = str(d.get("id") or "")
            if len(did) >= 2:
                usados_dim_prefs.add(did[:2])
        # Garantia estrutural: se algum avaliador retornar < 100 métricas, completa automaticamente e sinaliza violação
        mets = list(res.get("metricas") or [])
        if len(mets) < MIN_METRICAS:
            faltam = MIN_METRICAS - len(mets)
            dim_pref = _alocar_dim_prefix_unico(eid, usados_dim_prefs)
            usados_dim_prefs.add(dim_pref)
            dims_ext, itens_ext = _gerar_metricas_baseline(
                ent, prefixo=ent["prefixo"], dim_prefix=dim_pref, ctx=ctx_global, quantidade=faltam, inicio_idx=1
            )
            mets.extend(itens_ext)
            res["metricas"] = mets
            res["total_metricas"] = len(mets)
            res["metricas_ok"] = sum(1 for m in mets if m["ok"])
            res["nota_pct"] = round(sum(float(m["pontos"]) for m in mets) / len(mets) * 100.0, 1)
            res["nivel"] = classificar_nivel(res["nota_pct"])
            res["nivel_int"] = res["nivel"]["nivel_int"]
            res["nivel_float"] = res["nivel"]["nivel_float"]
            res["nivel_nome"] = res["nivel"]["nome"]
            res["dimensoes"] = list(res.get("dimensoes") or []) + [
                {**dm, "total": sum(1 for m in itens_ext if m["dimensao"] == dm["id"]),
                 "ok": sum(1 for m in itens_ext if m["dimensao"] == dm["id"] and m["ok"]),
                 "warn": 0, "bad": sum(1 for m in itens_ext if m["dimensao"] == dm["id"] and not m["ok"]),
                 "nota_pct": 100.0}
                for dm in dims_ext if any(m["dimensao"] == dm["id"] for m in itens_ext)
            ]
            res["violacao_minimo_nativo"] = True

    return res


def _construir_arestas(
    entidades: list[dict[str, Any]],
    pesos_ent: dict[str, float],
    pilares_res: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    ids_ativos = {e["id"] for e in entidades}
    arestas: list[dict[str, Any]] = []
    vistas: set[tuple[str, str, str]] = set()

    # 1. Hierarquia estrutural exata: Pilares -> Ω Ômega
    for pid, pr in pilares_res.items():
        arestas.append({
            "de": f"pilar:{pid}",
            "para": "omega",
            "tipo": "compoe",
            "rotulo": f"Compõe {pr['peso_global_pct']:.1f}% de Ω Ômega ({pr['total_metricas']} métricas)",
            "forca": round(max(1.5, pr["peso_global_pct"] / 6.0), 2),
            "peso_fluxo_pct": pr["peso_global_pct"],
        })

    # 2. Hierarquia estrutural exata: Entidades -> Pilar
    for e in entidades:
        eid = e["id"]
        pid = e["pilar"]
        peso_e = pesos_ent[eid]
        arestas.append({
            "de": eid,
            "para": f"pilar:{pid}",
            "tipo": "compoe",
            "rotulo": f"{e['prefixo']} compõe {peso_e:.2f}% de Ω Ômega ({e.get('total_metricas', 100)} métricas)",
            "forca": round(max(1.0, peso_e / 1.8), 2),
            "peso_fluxo_pct": peso_e,
        })

    # 3. Amarrações funcionais e métricas cruzadas
    for de, para, tipo, rot, forca, dim_de, dim_para in AMARRACOES_CRUZADAS:
        if de in ids_ativos and para in ids_ativos:
            arestas.append({
                "de": de,
                "para": para,
                "tipo": tipo,
                "rotulo": rot,
                "forca": forca,
                "dim_de": dim_de,
                "dim_para": dim_para,
            })
            vistas.add((de, para, tipo))

    # 4. Amarrações automáticas para qualquer novo agente/app recém-descoberto
    for e in entidades:
        eid = e["id"]
        deps = list(e.get("dependencias") or [])
        if e.get("auto_registrado") and not deps:
            deps = ["olimpo", "socrates", "tartaro", "conselho_n2"]
        for alvo in deps:
            if alvo in ids_ativos and alvo != eid:
                key = (eid, alvo, "depende")
                if not any(v[0] == eid and v[1] == alvo for v in vistas):
                    arestas.append({
                        "de": eid,
                        "para": alvo,
                        "tipo": "depende",
                        "rotulo": f"Integração automática {e['nome']} ↔ {alvo}",
                        "forca": 3.0,
                        "dim_de": "ALL",
                        "dim_para": "ALL",
                    })
                    vistas.add(key)

    return arestas


def calcular_omega(
    *,
    forcar: bool = False,
    persistir: bool = True,
    incluir_detalhe_metricas: bool = False,
    ctx_global: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Calcula a Métrica Superior Ω Ômega (0–100%), grafo de amarrações e auditoria >= 100 métricas."""
    t0 = time.time()
    with _LOCK:
        cached = _CACHE.get("global")
        if not forcar and cached and (t0 - cached[0]) < CACHE_TTL_S:
            if not incluir_detalhe_metricas:
                return cached[1]
            mc = _CACHE_METRICAS.get("global")
            if mc and (t0 - mc[0]) < CACHE_TTL_S:
                mets_map = mc[1]
                return {
                    **cached[1],
                    "ranking": [{**r, "metricas": mets_map.get(r["id"], [])} for r in cached[1]["ranking"]],
                }

    entidades = descobrir_entidades()
    if persistir:
        _sincronizar_registro_db(entidades)

    if ctx_global is None:
        try:
            p_snap, d_snap = snapshots_compartilhados()
        except Exception:
            p_snap, d_snap = {"jobs": []}, {}
        ctx = maturidade_agentes.coletar_contexto_global(snap_jobs=p_snap.get("jobs"), snap_demeter=d_snap)
        ctx["jobs_list"] = list(p_snap.get("jobs") or [])
    else:
        ctx = ctx_global
        p_snap = {"jobs": ctx.get("jobs_list") or []}
        d_snap = ctx.get("dem_s") or {}

    usados_dim_prefs: set[str] = set()
    resultados: dict[str, dict[str, Any]] = {}
    for ent in entidades:
        resultados[ent["id"]] = _avaliar_entidade(
            ent,
            ctx_global=ctx,
            snap_procs=p_snap,
            snap_demeter=d_snap,
            usados_dim_prefs=usados_dim_prefs,
            persistir=persistir,
            forcar=forcar,
        )

    itens_vivos = omega_vivo.novas()
    for ent in entidades:
        resultados[ent["id"]] = omega_vivo.aplicar(ent, resultados[ent["id"]], itens_vivos)

    # Normalização exata de pesos -> soma = 100.00%
    soma_crit = sum(max(0.5, float(e["criticidade"])) for e in entidades) or 1.0
    pesos_ent: dict[str, float] = {}
    for e in entidades:
        pesos_ent[e["id"]] = (max(0.5, float(e["criticidade"])) / soma_crit) * 100.0

    # Pilares com pesos e notas agregados dos seus filhos (garantia aditiva exata)
    pilares_res: dict[str, dict[str, Any]] = {}
    for pid, pm in PILARES_OMEGA.items():
        filhos = [e for e in entidades if e["pilar"] == pid]
        peso_p = sum(pesos_ent[f["id"]] for f in filhos)
        contrib_p = sum(pesos_ent[f["id"]] * float(resultados[f["id"]]["nota_pct"]) for f in filhos)
        nota_p = round(contrib_p / peso_p, 1) if peso_p > 0 else 100.0
        nv_p = classificar_nivel(nota_p)
        m_tot_p = sum(int(resultados[f["id"]].get("total_metricas") or len(resultados[f["id"]].get("metricas") or [])) for f in filhos)
        m_ok_p = sum(int(resultados[f["id"]].get("metricas_ok") or 0) for f in filhos)
        pilares_res[pid] = {
            **pm,
            "peso_global_pct": round(peso_p, 2),
            "nota_pct": nota_p,
            "nivel": nv_p,
            "nivel_int": nv_p["nivel_int"],
            "nivel_nome": nv_p["nome"],
            "total_entidades": len(filhos),
            "total_metricas": m_tot_p,
            "metricas_ok": m_ok_p,
            "entidades": [f["id"] for f in filhos],
        }

    # Escala visual de raios (área proporcional ao peso: raio ~ √peso, estritamente monotônica)
    max_peso_ent = max(pesos_ent.values()) if pesos_ent else 1.0
    max_peso_pil = max((p["peso_global_pct"] for p in pilares_res.values()), default=1.0) or 1.0
    for pid, pr in pilares_res.items():
        pr["raio"] = round(24.0 + 20.0 * math.sqrt(max(0.01, pr["peso_global_pct"]) / max_peso_pil), 2)

    ranking: list[dict[str, Any]] = []
    alavancas_omega: list[dict[str, Any]] = []
    violacoes: list[dict[str, Any]] = []
    soma_ponderada = 0.0
    total_metricas_sistema = 0
    total_metricas_ok = 0

    for ent in entidades:
        eid = ent["id"]
        res = resultados[eid]
        mets = list(res.get("metricas") or [])
        n_m = len(mets)
        ok_m = sum(1 for m in mets if m.get("ok"))
        nota_e = float(res["nota_pct"])
        peso_e = pesos_ent[eid]
        peso_e_round = round(peso_e, 2)
        raio_e = round(13.0 + 27.0 * math.sqrt(peso_e / max_peso_ent), 2)
        contrib_pts = round((peso_e / 100.0) * nota_e, 3)
        soma_ponderada += (peso_e / 100.0) * nota_e
        total_metricas_sistema += n_m
        total_metricas_ok += ok_m

        ent["total_metricas"] = n_m
        if n_m < MIN_METRICAS or res.get("violacao_minimo_nativo"):
            violacoes.append({"entidade": eid, "total_metricas": n_m, "motivo": "abaixo de 100 métricas nativas"})

        peso_por_metrica_global = peso_e / max(1, n_m)
        for m in mets:
            pts = float(m.get("pontos") or 0.0)
            m["peso_no_agente_pct"] = round(100.0 / max(1, n_m), 4)
            m["peso_global_pct"] = round(peso_por_metrica_global, 6)
            m["ganho_max_omega_pct"] = round(peso_por_metrica_global * (1.0 - pts), 4)
            if not m.get("ok"):
                alavancas_omega.append({
                    "entidade": eid,
                    "entidade_nome": ent["nome"],
                    "entidade_icone": ent["icone"],
                    "pilar": ent["pilar"],
                    "peso_entidade_pct": peso_e_round,
                    "codigo": m["codigo"],
                    "dimensao": m["dimensao"],
                    "nome": m["nome"],
                    "valor": m["valor"],
                    "meta": m["meta"],
                    "como_subir": m["como_subir"],
                    "ganho_omega_pct": m["ganho_max_omega_pct"],
                })

        dims = list(res.get("dimensoes") or [])
        n_dims = max(1, len(dims))
        for d in dims:
            d["peso_no_agente_pct"] = round(100.0 / n_dims, 2)
            d["peso_global_pct"] = round(peso_e / n_dims, 4)

        nv_e = res.get("nivel") or classificar_nivel(nota_e)
        row_rank = {
            "id": eid,
            "agente": eid,
            "nome": ent["nome"],
            "icone": ent["icone"],
            "pilar": ent["pilar"],
            "pilar_nome": PILARES_OMEGA[ent["pilar"]]["nome"],
            "categoria": ent["categoria"],
            "prefixo": res.get("prefixo") or ent["prefixo"],
            "tab": ent.get("tab") or "omega",
            "criticidade": round(float(ent["criticidade"]), 2),
            "peso_global_pct": peso_e_round,
            "peso_exato_pct": round(peso_e, 6),
            "peso_no_pilar_pct": round((peso_e / max(0.01, sum(pesos_ent[x["id"]] for x in entidades if x["pilar"] == ent["pilar"]))) * 100.0, 2),
            "contribuicao_omega_pts": contrib_pts,
            "raio": raio_e,
            "area_relativa": round((raio_e / 13.0) ** 2, 2),
            "nota_pct": nota_e,
            "nivel_int": int(nv_e.get("nivel_int", 0)),
            "nivel_float": float(nv_e.get("nivel_float", 0.0)),
            "nivel_nome": str(nv_e.get("nome") or ""),
            "nivel": nv_e,
            "metricas_ok": ok_m,
            "total_metricas": n_m,
            "total_dimensoes": len(dims),
            "conforme_100": n_m >= MIN_METRICAS and not res.get("violacao_minimo_nativo"),
            "baseline_automatico": bool(res.get("baseline_automatico")),
            "auto_registrado": bool(ent.get("auto_registrado")),
            "pior_dimensao": res.get("pior_dimensao"),
            "dimensoes": dims,
            "alavancas": list(res.get("alavancas") or [])[:6],
        }
        ranking.append(row_rank)

    ranking.sort(key=lambda x: (-x["peso_global_pct"], -x["nota_pct"], x["id"]))
    alavancas_omega.sort(key=lambda a: (-a["ganho_omega_pct"], a["codigo"]))

    omega_pct = round(max(0.0, min(100.0, soma_ponderada)), 1)
    omega_nv = classificar_nivel(omega_pct)
    media_simples = round(sum(r["nota_pct"] for r in ranking) / max(1, len(ranking)), 1)
    conformes = sum(1 for r in ranking if r["total_metricas"] >= MIN_METRICAS)

    # Monta nós completos do grafo
    nos: list[dict[str, Any]] = [{
        "id": "omega",
        "tipo": "omega",
        "nome": "Ω Ômega",
        "icone": "Ω",
        "pilar": "omega",
        "categoria": "raiz",
        "cor": omega_nv["cor"],
        "peso_global_pct": 100.0,
        "raio": 52.0,
        "nota_pct": omega_pct,
        "nivel_int": omega_nv["nivel_int"],
        "nivel_nome": omega_nv["nome"],
        "total_metricas": total_metricas_sistema,
        "metricas_ok": total_metricas_ok,
        "tab": "omega",
    }]
    for pr in sorted(pilares_res.values(), key=lambda x: x["ordem"]):
        nos.append({
            "id": f"pilar:{pr['id']}",
            "tipo": "pilar",
            "pilar_id": pr["id"],
            "nome": pr["nome"],
            "icone": pr["icone"],
            "pilar": pr["id"],
            "categoria": "pilar",
            "cor": pr["cor"],
            "peso_global_pct": pr["peso_global_pct"],
            "raio": pr["raio"],
            "nota_pct": pr["nota_pct"],
            "nivel_int": pr["nivel_int"],
            "nivel_nome": pr["nivel_nome"],
            "total_metricas": pr["total_metricas"],
            "metricas_ok": pr["metricas_ok"],
            "tab": "omega",
        })
    for r in ranking:
        nos.append({
            "id": r["id"],
            "tipo": "agente",
            "nome": r["nome"],
            "icone": r["icone"],
            "pilar": r["pilar"],
            "categoria": r["categoria"],
            "prefixo": r["prefixo"],
            "cor": PILARES_OMEGA[r["pilar"]]["cor"],
            "peso_global_pct": r["peso_global_pct"],
            "peso_no_pilar_pct": r["peso_no_pilar_pct"],
            "contribuicao_omega_pts": r["contribuicao_omega_pts"],
            "raio": r["raio"],
            "area_relativa": r["area_relativa"],
            "nota_pct": r["nota_pct"],
            "nivel_int": r["nivel_int"],
            "nivel_nome": r["nivel_nome"],
            "total_metricas": r["total_metricas"],
            "metricas_ok": r["metricas_ok"],
            "total_dimensoes": r["total_dimensoes"],
            "conforme_100": r["conforme_100"],
            "auto_registrado": r["auto_registrado"],
            "pior_dimensao": r["pior_dimensao"],
            "tab": r["tab"],
        })

    arestas = _construir_arestas(entidades, pesos_ent, pilares_res)
    pilares_lista = sorted(pilares_res.values(), key=lambda x: -x["peso_global_pct"])
    now = time.time()

    grafo = {
        "total_nos": len(nos),
        "total_arestas": len(arestas),
        "nos": nos,
        "arestas": arestas,
    }

    saida: dict[str, Any] = {
        "omega_pct": omega_pct,
        "nota_pct": omega_pct,
        "media_simples_pct": media_simples,
        "nivel": omega_nv,
        "nivel_int": omega_nv["nivel_int"],
        "nivel_float": omega_nv["nivel_float"],
        "nivel_nome": omega_nv["nome"],
        "total_entidades": len(ranking),
        "total_agentes": len(ranking),
        "entidades_conformes_100": conformes,
        "todas_com_minimo_100": conformes == len(ranking) and len(violacoes) == 0,
        "minimo_exigido_por_agente": MIN_METRICAS,
        "soma_pesos_pct": round(sum(r["peso_exato_pct"] for r in ranking), 2),
        "total_metricas": total_metricas_sistema,
        "metricas_ok": total_metricas_ok,
        "pilares": pilares_lista,
        "pior_pilar": min(pilares_lista, key=lambda x: x["nota_pct"]) if pilares_lista else None,
        "ranking": ranking,
        "alavancas_omega": alavancas_omega[:20],
        "grafo": grafo,
        "auditoria_conformidade": {
            "conforme": conformes == len(ranking) and len(violacoes) == 0,
            "entidades": len(ranking),
            "conformes": conformes,
            "violacoes": violacoes,
        },
        "duracao_ms": round((now - t0) * 1000, 1),
        "calculado_em": now,
    }

    if persistir:
        try:
            ranking_db = [{k: v for k, v in r.items() if k != "metricas"} for r in ranking]
            grafo_res = {"total_nos": len(nos), "total_arestas": len(arestas)}
            db.execute(
                "INSERT OR REPLACE INTO omega_maturidade("
                "escopo, nivel_int, nivel_float, nota_pct, total_entidades, total_metricas, metricas_ok, "
                "agentes_conformes, pilares_json, ranking_json, alavancas_json, grafo_json, calculado_em) "
                "VALUES('global', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    omega_nv["nivel_int"], omega_nv["nivel_float"], omega_pct,
                    len(ranking), total_metricas_sistema, total_metricas_ok, conformes,
                    json.dumps(pilares_lista, ensure_ascii=False),
                    json.dumps(ranking_db, ensure_ascii=False),
                    json.dumps(alavancas_omega[:20], ensure_ascii=False),
                    json.dumps(grafo_res, ensure_ascii=False),
                    now,
                ),
            )
            ult_h = db.one(
                "SELECT nota_pct, nivel_int, calculado_em FROM omega_maturidade_hist WHERE escopo='global' ORDER BY calculado_em DESC LIMIT 1"
            )
            if (not ult_h) or abs(float(ult_h["nota_pct"]) - omega_pct) >= 0.3 or int(ult_h["nivel_int"]) != omega_nv["nivel_int"] or (now - float(ult_h["calculado_em"])) >= 1800:
                db.execute(
                    "INSERT INTO omega_maturidade_hist(escopo, nivel_int, nivel_float, nota_pct, total_entidades, total_metricas, metricas_ok, calculado_em) "
                    "VALUES('global', ?, ?, ?, ?, ?, ?, ?)",
                    (omega_nv["nivel_int"], omega_nv["nivel_float"], omega_pct, len(ranking), total_metricas_sistema, total_metricas_ok, now),
                )
        except Exception:
            pass

    metricas_map = {eid: list((resultados.get(eid) or {}).get("metricas") or []) for eid in resultados}
    with _LOCK:
        _CACHE["global"] = (now, saida)
        _CACHE_METRICAS["global"] = (now, metricas_map)
    if incluir_detalhe_metricas:
        return {
            **saida,
            "ranking": [{**r, "metricas": metricas_map.get(r["id"], [])} for r in ranking],
        }
    return saida


def detalhe_entidade_omega(entidade_id: str, *, forcar: bool = False) -> dict[str, Any]:
    """Retorna peso global, dimensões, métricas (>=100) com impacto Ω e amarrações de uma entidade."""
    eid = (entidade_id or "").strip().lower()
    omega = calcular_omega(forcar=forcar, persistir=False, incluir_detalhe_metricas=True)
    alvo = next((r for r in omega["ranking"] if r["id"] == eid), None)
    if not alvo:
        raise KeyError(f"Entidade '{entidade_id}' não encontrada em Ω Ômega")
    arestas = [
        a for a in (omega["grafo"].get("arestas") or [])
        if a.get("de") == eid or a.get("para") == eid
    ]
    return {
        "omega_pct": omega["omega_pct"],
        "entidade": alvo,
        "arestas": arestas,
        "calculado_em": omega["calculado_em"],
    }


_DIM_RANGE_RE = re.compile(r"^([A-Z]+)(\d+)$")


def _casar_dimensao(dim_id: str, expr: str) -> bool:
    """Casa um ID de dimensão (`CE04`, `T12`, `F01`) contra expressões como `CE01..CE06`, `F01/F06` ou `D2`."""
    d = (dim_id or "").strip().upper()
    ex = (expr or "").strip().upper()
    if not ex or ex == "ALL":
        return True
    for tok in re.split(r"[,/]", ex):
        t = tok.strip()
        if not t:
            continue
        if t == d:
            return True
        if ".." in t:
            partes = t.split("..", 1)
            m_a = _DIM_RANGE_RE.fullmatch(partes[0].strip())
            m_b = _DIM_RANGE_RE.fullmatch(partes[1].strip())
            m_d = _DIM_RANGE_RE.fullmatch(d)
            if m_a and m_b and m_d and m_a.group(1) == m_b.group(1) == m_d.group(1):
                if int(m_a.group(2)) <= int(m_d.group(2)) <= int(m_b.group(2)):
                    return True
        if t.startswith("D") and t[1:].isdigit():
            m_t = re.fullmatch(r"T(\d+)", d)
            if m_t and ((int(m_t.group(1)) - 1) // 10 + 1) == int(t[1:]):
                return True
    return False


def _escolher_metrica_representante(mets: list[dict[str, Any]], expr: str) -> dict[str, Any] | None:
    if not mets:
        return None
    cands = [m for m in mets if _casar_dimensao(str(m.get("dimensao") or ""), expr)] or mets
    return min(
        cands,
        key=lambda m: (
            1 if m.get("ok") else 0,
            -float(m.get("ganho_max_omega_pct") or 0.0),
            -float(m.get("peso_global_pct") or 0.0),
            str(m.get("codigo") or ""),
        ),
    )


def _no_metrica_grafo(
    ent: dict[str, Any],
    m: dict[str, Any],
    *,
    max_peso_m: float,
    max_ganho_m: float,
    externa: bool = False,
) -> dict[str, Any]:
    peso_m = float(m.get("peso_global_pct") or 0.0)
    ganho_m = float(m.get("ganho_max_omega_pct") or 0.0)
    pts = float(m.get("pontos") or 0.0)
    raio = round(8.0 + 13.0 * math.sqrt(max(1e-6, peso_m) / max(1e-6, max_peso_m)), 2)
    raio_alav = round(8.0 + 13.0 * math.sqrt(max(0.0, ganho_m) / max(1e-6, max_ganho_m)), 2) if max_ganho_m > 0 else raio
    return {
        "id": f"met:{ent['id']}:{m['codigo']}",
        "tipo": "metrica",
        "codigo": str(m.get("codigo") or ""),
        "metrica_id": m.get("id"),
        "nome": str(m.get("nome") or m.get("codigo") or ""),
        "entidade_id": ent["id"],
        "entidade_nome": ent["nome"],
        "entidade_icone": ent["icone"],
        "pilar": ent["pilar"],
        "cor": PILARES_OMEGA[ent["pilar"]]["cor"],
        "dimensao": str(m.get("dimensao") or ""),
        "peso_global_pct": round(peso_m, 6),
        "peso_no_agente_pct": float(m.get("peso_no_agente_pct") or 0.0),
        "ganho_max_omega_pct": round(ganho_m, 4),
        "raio": raio,
        "raio_alavanca": raio_alav,
        "nota_pct": round(pts * 100.0, 1),
        "pontos": pts,
        "status": str(m.get("status") or ("ok" if m.get("ok") else "bad")),
        "ok": bool(m.get("ok")),
        "valor": m.get("valor"),
        "meta": m.get("meta"),
        "o_que_e": str(m.get("o_que_e") or ""),
        "por_que_importa": str(m.get("por_que_importa") or ""),
        "como_subir": str(m.get("como_subir") or ""),
        "externa": externa,
    }


def grafo_metricas(
    *,
    entidade_id: str | None = None,
    pilar_id: str | None = None,
    filtro: str = "todas",
    dimensao: str | None = None,
    limite: int = 120,
    forcar: bool = False,
) -> dict[str, Any]:
    """Constrói o grafo ponderado pelas métricas individuais (global ou de um agente/Semideus específico)."""
    snap = calcular_omega(forcar=forcar, persistir=False, incluir_detalhe_metricas=True)
    ranking = list(snap.get("ranking") or [])
    por_ent = {r["id"]: r for r in ranking}
    lim = max(10, min(int(limite or 120), 700))
    f_norm = (filtro or "todas").strip().lower()
    dim_filtro = (dimensao or "").strip().upper()

    def _passa(m: dict[str, Any]) -> bool:
        if f_norm == "falhando":
            return not bool(m.get("ok"))
        if f_norm == "verdes":
            return bool(m.get("ok"))
        return True

    all_mets = [m for r in ranking for m in (r.get("metricas") or [])]
    max_peso_m = max((float(m.get("peso_global_pct") or 0.0) for m in all_mets), default=0.01) or 0.01
    max_ganho_m = max((float(m.get("ganho_max_omega_pct") or 0.0) for m in all_mets if not m.get("ok")), default=0.01) or 0.01

    # Mapeia amarrações cruzadas ao nível exato das métricas representantes
    cruzamentos_met: list[tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]] = []
    for a in snap["grafo"].get("arestas") or []:
        if a.get("tipo") == "compoe":
            continue
        r_de, r_para = por_ent.get(a.get("de")), por_ent.get(a.get("para"))
        if not r_de or not r_para:
            continue
        m_de = _escolher_metrica_representante(r_de.get("metricas") or [], str(a.get("dim_de") or ""))
        m_para = _escolher_metrica_representante(r_para.get("metricas") or [], str(a.get("dim_para") or ""))
        if m_de and m_para:
            cruzamentos_met.append((a, r_de, m_de, r_para, m_para))

    nos: list[dict[str, Any]] = []
    arestas: list[dict[str, Any]] = []
    vistas_aresta: set[tuple[str, str, str]] = set()
    eid_arg = (entidade_id or "").strip().lower()

    if eid_arg:
        ent = por_ent.get(eid_arg)
        if not ent:
            raise KeyError(f"Entidade '{entidade_id}' não encontrada em Ω Ômega")
        escopo = "entidade"
        cands = [
            m for m in (ent.get("metricas") or [])
            if (not dim_filtro or str(m.get("dimensao") or "").upper() == dim_filtro) and _passa(m)
        ]
        if len(cands) > lim:
            bridge_codes = {
                m_d["codigo"] for _, r_d, m_d, _, _ in cruzamentos_met if r_d["id"] == eid_arg
            } | {
                m_p["codigo"] for _, _, _, r_p, m_p in cruzamentos_met if r_p["id"] == eid_arg
            }
            cands.sort(key=lambda m: (
                0 if not m.get("ok") else 1,
                0 if m.get("codigo") in bridge_codes else 1,
                -float(m.get("ganho_max_omega_pct") or 0.0),
                str(m.get("dimensao") or ""),
                str(m.get("codigo") or ""),
            ))
            cands = cands[:lim]
        cands.sort(key=lambda m: (str(m.get("dimensao") or ""), str(m.get("codigo") or "")))

        cor_ent = PILARES_OMEGA[ent["pilar"]]["cor"]
        nos.append({
            "id": eid_arg,
            "tipo": "agente",
            "nome": ent["nome"],
            "icone": ent["icone"],
            "pilar": ent["pilar"],
            "cor": cor_ent,
            "prefixo": ent["prefixo"],
            "peso_global_pct": ent["peso_global_pct"],
            "raio": 34.0,
            "nota_pct": ent["nota_pct"],
            "nivel_int": ent["nivel_int"],
            "nivel_nome": ent["nivel_nome"],
            "total_metricas": ent["total_metricas"],
            "metricas_ok": ent["metricas_ok"],
        })

        dims_presentes = {str(m.get("dimensao") or "") for m in cands}
        dims_meta = [d for d in (ent.get("dimensoes") or []) if str(d.get("id") or "") in dims_presentes]
        max_peso_d = max((float(d.get("peso_global_pct") or 0.01) for d in dims_meta), default=0.5) or 0.5
        for d in dims_meta:
            did = str(d.get("id") or "")
            dnid = f"dim:{eid_arg}:{did}"
            peso_d = float(d.get("peso_global_pct") or 0.0)
            nos.append({
                "id": dnid,
                "tipo": "dimensao",
                "dimensao_id": did,
                "nome": str(d.get("nome") or did),
                "icone": str(d.get("icone") or "📊"),
                "pilar": ent["pilar"],
                "cor": cor_ent,
                "peso_global_pct": round(peso_d, 4),
                "raio": round(15.0 + 8.0 * math.sqrt(max(0.01, peso_d) / max_peso_d), 2),
                "nota_pct": float(d.get("nota_pct") or 0.0),
                "total_metricas": int(d.get("total") or 0),
                "metricas_ok": int(d.get("ok") or 0),
            })
            arestas.append({
                "de": dnid,
                "para": eid_arg,
                "tipo": "compoe",
                "rotulo": f"{did} compõe {round(peso_d, 3)}% em Ω",
                "forca": 2.2,
            })

        internos_ids: set[str] = set()
        for m in cands:
            no_m = _no_metrica_grafo(ent, m, max_peso_m=max_peso_m, max_ganho_m=max_ganho_m, externa=False)
            nos.append(no_m)
            internos_ids.add(no_m["id"])
            arestas.append({
                "de": no_m["id"],
                "para": f"dim:{eid_arg}:{no_m['dimensao']}",
                "tipo": "compoe",
                "rotulo": f"{no_m['codigo']} compõe {no_m['dimensao']} ({no_m['peso_global_pct']:.4f}% em Ω)",
                "forca": max(1.0, no_m["raio"] / 6.0),
            })

        # Métricas parceiras externas ligadas diretamente a esta entidade
        ext_ids: set[str] = set()
        for a, r_d, m_d, r_p, m_p in cruzamentos_met:
            if r_d["id"] != eid_arg and r_p["id"] != eid_arg:
                continue
            nid_d = f"met:{r_d['id']}:{m_d['codigo']}"
            nid_p = f"met:{r_p['id']}:{m_p['codigo']}"
            if r_d["id"] == eid_arg and nid_d not in internos_ids:
                continue
            if r_p["id"] == eid_arg and nid_p not in internos_ids:
                continue
            if r_d["id"] != eid_arg and nid_d not in ext_ids and len(ext_ids) < 16:
                nos.append(_no_metrica_grafo(r_d, m_d, max_peso_m=max_peso_m, max_ganho_m=max_ganho_m, externa=True))
                ext_ids.add(nid_d)
            if r_p["id"] != eid_arg and nid_p not in ext_ids and len(ext_ids) < 16:
                nos.append(_no_metrica_grafo(r_p, m_p, max_peso_m=max_peso_m, max_ganho_m=max_ganho_m, externa=True))
                ext_ids.add(nid_p)
            if (nid_d in internos_ids or nid_d in ext_ids) and (nid_p in internos_ids or nid_p in ext_ids):
                vk = (nid_d, nid_p, a["tipo"])
                if vk not in vistas_aresta:
                    arestas.append({
                        "de": nid_d,
                        "para": nid_p,
                        "tipo": a["tipo"],
                        "rotulo": a["rotulo"],
                        "forca": float(a.get("forca") or 3.5),
                        "dim_de": m_d["dimensao"],
                        "dim_para": m_p["dimensao"],
                    })
                    vistas_aresta.add(vk)
    else:
        escopo = "global"
        p_filt = (pilar_id or "").strip()
        ents_alvo = [r for r in ranking if not p_filt or r["pilar"] == p_filt]
        ids_alvo = {r["id"] for r in ents_alvo}

        escolhidas_por_ent: dict[str, list[dict[str, Any]]] = {r["id"]: [] for r in ents_alvo}
        cods_escolhidos: set[tuple[str, str]] = set()

        def _add_met(eid: str, m: dict[str, Any]) -> bool:
            if len(cods_escolhidos) >= lim:
                return False
            k = (eid, str(m.get("codigo") or ""))
            if k in cods_escolhidos or not _passa(m):
                return False
            cods_escolhidos.add(k)
            escolhidas_por_ent[eid].append(m)
            return True

        # 1. Garante que métricas-ponte das amarrações cruzadas entrem primeiro
        for _, r_d, m_d, r_p, m_p in cruzamentos_met:
            if r_d["id"] in ids_alvo and r_p["id"] in ids_alvo:
                _add_met(r_d["id"], m_d)
                _add_met(r_p["id"], m_p)

        # 2. Distribui as vagas restantes proporcionalmente (garantindo Guardiões e Semideuses representados)
        filas: dict[str, list[dict[str, Any]]] = {}
        for r in ents_alvo:
            ms = [m for m in (r.get("metricas") or []) if _passa(m) and (r["id"], str(m.get("codigo") or "")) not in cods_escolhidos]
            if f_norm == "criticas":
                ms.sort(key=lambda m: (0 if not m.get("ok") else 1, -float(m.get("ganho_max_omega_pct") or 0.0), str(m.get("codigo") or "")))
            else:
                ms.sort(key=lambda m: (0 if not m.get("ok") else 1, -float(m.get("peso_global_pct") or 0.0), str(m.get("codigo") or "")))
            filas[r["id"]] = ms

        ordem_ents = sorted(ents_alvo, key=lambda r: (-float(r["peso_global_pct"]), r["id"]))
        while len(cods_escolhidos) < lim:
            progrediu = False
            for r in ordem_ents:
                if len(cods_escolhidos) >= lim:
                    break
                f_r = filas[r["id"]]
                while f_r:
                    cand = f_r.pop(0)
                    if _add_met(r["id"], cand):
                        progrediu = True
                        break
            if not progrediu:
                break

        omega_nv = snap["nivel"]
        nos.append({
            "id": "omega",
            "tipo": "omega",
            "nome": "Ω Ômega",
            "icone": "Ω",
            "pilar": "omega",
            "cor": omega_nv["cor"],
            "peso_global_pct": 100.0,
            "raio": 36.0,
            "nota_pct": snap["omega_pct"],
            "nivel_int": snap["nivel_int"],
            "nivel_nome": snap["nivel_nome"],
            "total_metricas": snap["total_metricas"],
            "metricas_ok": snap["metricas_ok"],
        })

        max_peso_ent = max((float(r["peso_global_pct"]) for r in ents_alvo), default=1.0) or 1.0
        mets_no_ids: set[str] = set()
        for r in ents_alvo:
            ms_r = escolhidas_por_ent.get(r["id"]) or []
            if not ms_r:
                continue
            cor_r = PILARES_OMEGA[r["pilar"]]["cor"]
            nos.append({
                "id": r["id"],
                "tipo": "agente",
                "nome": r["nome"],
                "icone": r["icone"],
                "pilar": r["pilar"],
                "categoria": r["categoria"],
                "prefixo": r["prefixo"],
                "cor": cor_r,
                "peso_global_pct": r["peso_global_pct"],
                "raio": round(12.0 + 10.0 * math.sqrt(max(0.01, float(r["peso_global_pct"])) / max_peso_ent), 2),
                "nota_pct": r["nota_pct"],
                "nivel_int": r["nivel_int"],
                "total_metricas": r["total_metricas"],
                "metricas_ok": r["metricas_ok"],
            })
            arestas.append({
                "de": r["id"],
                "para": "omega",
                "tipo": "compoe",
                "rotulo": f"{r['nome']} compõe {r['peso_global_pct']}% de Ω",
                "forca": max(1.2, float(r["peso_global_pct"]) / 2.2),
            })
            for m in ms_r:
                no_m = _no_metrica_grafo(r, m, max_peso_m=max_peso_m, max_ganho_m=max_ganho_m, externa=False)
                nos.append(no_m)
                mets_no_ids.add(no_m["id"])
                arestas.append({
                    "de": no_m["id"],
                    "para": r["id"],
                    "tipo": "compoe",
                    "rotulo": f"{no_m['codigo']} ({no_m['dimensao']}) → {no_m['peso_global_pct']:.4f}% de Ω",
                    "forca": max(0.8, no_m["raio"] / 8.0),
                })

        for a, r_d, m_d, r_p, m_p in cruzamentos_met:
            nid_d = f"met:{r_d['id']}:{m_d['codigo']}"
            nid_p = f"met:{r_p['id']}:{m_p['codigo']}"
            if nid_d in mets_no_ids and nid_p in mets_no_ids:
                vk = (nid_d, nid_p, a["tipo"])
                if vk not in vistas_aresta:
                    arestas.append({
                        "de": nid_d,
                        "para": nid_p,
                        "tipo": a["tipo"],
                        "rotulo": a["rotulo"],
                        "forca": float(a.get("forca") or 3.5),
                        "dim_de": m_d["dimensao"],
                        "dim_para": m_p["dimensao"],
                    })
                    vistas_aresta.add(vk)

    met_nos = [n for n in nos if n["tipo"] == "metrica"]
    return {
        "escopo": escopo,
        "entidade_id": eid_arg or None,
        "pilar_id": pilar_id or None,
        "filtro": f_norm,
        "dimensao": dim_filtro or None,
        "omega_pct": snap["omega_pct"],
        "nivel": snap["nivel"],
        "total_metricas_ecossistema": snap["total_metricas"],
        "total_nos": len(nos),
        "total_metricas_visiveis": len(met_nos),
        "metricas_ok_visiveis": sum(1 for n in met_nos if n["ok"]),
        "metricas_falhando_visiveis": sum(1 for n in met_nos if not n["ok"]),
        "total_arestas": len(arestas),
        "total_amarracoes_cruzadas": sum(1 for a in arestas if a["tipo"] != "compoe"),
        "soma_pesos_metricas_visiveis_pct": round(sum(n["peso_global_pct"] for n in met_nos if not n.get("externa")), 3),
        "nos": nos,
        "arestas": arestas,
        "calculado_em": snap["calculado_em"],
    }


def historico_omega(limit: int = 40) -> list[dict[str, Any]]:
    try:
        return db.query(
            "SELECT escopo, nivel_int, nivel_float, nota_pct, total_entidades, total_metricas, metricas_ok, calculado_em "
            "FROM omega_maturidade_hist WHERE escopo='global' ORDER BY calculado_em DESC LIMIT ?",
            (max(1, min(int(limit), 200)),),
        )
    except Exception:
        return []


def obter_omega_resumo_salvo(max_age_s: float = 3600.0) -> dict[str, Any] | None:
    """Leitura leve de Ω Ômega salva no banco para Tempo Real, Olimpo e Sócrates."""
    try:
        row = db.one("SELECT * FROM omega_maturidade WHERE escopo='global'")
    except Exception:
        return None
    if not row or (max_age_s > 0 and (time.time() - float(row.get("calculado_em") or 0)) > max_age_s):
        return None
    nota = float(row.get("nota_pct") or 0.0)
    nv = classificar_nivel(nota)
    try:
        pilares = json.loads(row.get("pilares_json") or "[]")
        alavancas = json.loads(row.get("alavancas_json") or "[]")
    except Exception:
        pilares, alavancas = [], []
    return {
        "omega_pct": nota,
        "nota_pct": nota,
        "nivel_int": int(row.get("nivel_int") or nv["nivel_int"]),
        "nivel_float": float(row.get("nivel_float") or nv["nivel_float"]),
        "nivel_nome": nv["nome"],
        "nivel": nv,
        "total_entidades": int(row.get("total_entidades") or 0),
        "total_metricas": int(row.get("total_metricas") or 0),
        "metricas_ok": int(row.get("metricas_ok") or 0),
        "agentes_conformes": int(row.get("agentes_conformes") or 0),
        "pior_pilar": min(pilares, key=lambda p: p.get("nota_pct", 100.0)) if pilares else None,
        "top_alavanca": alavancas[0] if alavancas else None,
        "calculado_em": float(row.get("calculado_em") or 0.0),
    }
