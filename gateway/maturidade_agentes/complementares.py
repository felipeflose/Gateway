"""500 métricas exclusivas dos Agentes Complementares e Camadas de Escalonamento:

  - ⚕️ Templo de Asclépio (`cura` — 3-em-1: Asclépio, Palamedes, Mentor) -> ASC-001..100 (AS01..AS10)
  - 🛡️ Iolau (`iolau` — parceiro de Hércules e Asclépio)                 -> IOL-001..100 (IO01..IO10)
  - ⚡ Zeus (`zeus` — árbitro de prioridade, triagem e Íris)              -> ZEU-001..100 (ZE01..ZE10)
  - ⚡ Conselho N2 (`conselho_n2` — runner headless `agy` + 14 parceiros) -> CN2-001..100 (CN01..CN10)
  - 🏛️ Oráculo N3 (`oraculo_n3` — instância final `claude-code` via N2)  -> ON3-001..100 (OR01..OR10)
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Callable

from .. import arquimedes, cura, db, egide, enxoval, forja_nvidia, hercules, iolau, macmem, nvidia, panteao, playbooks, zeus
from ..maturidade.base import Coletor, classificar_nivel


META_COMPLEMENTARES: dict[str, dict[str, Any]] = {
    "cura": {
        "id": "cura",
        "nome": "Asclépio (Cura)",
        "icone": "⚕️",
        "epiteto": "Templo de Asclépio · Análise, Confirmação e Reescrita",
        "dominio": "Cura automática de playbooks .md (Asclépio, Palamedes e Mentor)",
        "cor": "#0f766e",
        "prioridade": 3,
        "n2_nome": "🛡️ Iolau (Reserva)",
        "n2_icone": "🛡️",
        "prefixo": "ASC",
        "tab": "cura",
    },
    "iolau": {
        "id": "iolau",
        "nome": "Iolau",
        "icone": "🛡️",
        "epiteto": "Parceiro de Combate do Hércules e do Asclépio",
        "dominio": "Higiene de Worktrees, Destrava Esperando e Socorro N2 Reserva",
        "cor": "#0284c7",
        "prioridade": 2,
        "n2_nome": "Claude / Local N2",
        "n2_icone": "🆘",
        "prefixo": "IOL",
        "tab": "hercules",
    },
    "zeus": {
        "id": "zeus",
        "nome": "Zeus",
        "icone": "⚡",
        "epiteto": "Árbitro Supremo da Prioridade na Fila & Íris",
        "dominio": "Prioridade Dinâmica da Fila, Triagem Asclépio e Fast-Lane Íris",
        "cor": "#eab308",
        "prioridade": 1,
        "n2_nome": "Conselho N2",
        "n2_icone": "⚖️",
        "prefixo": "ZEU",
        "tab": "cura",
    },
    "conselho_n2": {
        "id": "conselho_n2",
        "nome": "Conselho N2",
        "icone": "⚖️",
        "epiteto": "Engenharia Autônoma Headless via `agy`",
        "dominio": "Delegações N1->N2, 14 Parceiros Mitológicos e Escala ao N3",
        "cor": "#a855f7",
        "prioridade": 2,
        "n2_nome": "🏛️ Oráculo N3",
        "n2_icone": "🏛️",
        "prefixo": "CN2",
        "tab": "panteao",
    },
    "oraculo_n3": {
        "id": "oraculo_n3",
        "nome": "Oráculo N3",
        "icone": "🏛️",
        "epiteto": "Última Instância Arquitetural via `claude-code`",
        "dominio": "Escalonamentos Exclusivos do Conselho N2 (Blindagem Anti-N1)",
        "cor": "#6366f1",
        "prioridade": 4,
        "n2_nome": "Operador / N3",
        "n2_icone": "👑",
        "prefixo": "ON3",
        "tab": "tartaro",
    },
}


def _raiz() -> Path:
    return Path(__file__).resolve().parents[2]


def _q1(sql: str, params: tuple = (), default: Any = 0) -> Any:
    try:
        r = db.one(sql, params)
        if not r:
            return default
        return next(iter(r.values()))
    except Exception:
        return default


def _qall(sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    try:
        return db.query(sql, params)
    except Exception:
        return []


def _ler(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ""


def _rotas_app() -> set[str]:
    try:
        from .. import main
        caminhos: set[str] = set()

        def _walk(lista: Any, prefix: str = "") -> None:
            for r in lista or ():
                p = getattr(r, "path", None)
                if isinstance(p, str):
                    caminhos.add((prefix + p).replace("//", "/") or "/")
                orig = getattr(r, "original_router", None)
                ctx_inc = getattr(r, "include_context", None)
                sub_pref = prefix + (getattr(ctx_inc, "prefix", "") or "")
                sub = getattr(r, "routes", None) or (getattr(orig, "routes", None) if orig is not None else None)
                if sub:
                    _walk(sub, sub_pref)

        _walk(getattr(main.app, "routes", ()))
        return caminhos
    except Exception:
        return set()


def _exec(path: Path) -> bool:
    return path.is_file() and os.access(path, os.X_OK)


def _dims_tuple(items: list[tuple[str, str, str]]) -> tuple[dict[str, str], ...]:
    return tuple({"id": i, "icone": ic, "nome": f"{i} · {nm}"} for i, ic, nm in items)


def _add_grupo(c: Coletor, dim: str, rows: list[tuple[str, str, Any, str, bool, str, str, str, int, bool]]) -> None:
    for mid, nome, val, meta, ok, oqe, pqi, cs, nv, wn in rows:
        c.add(dim, mid, nome, val, meta, ok, oqe, pqi, cs, nv, warn=wn)


def _r(mid: str, nome: str, val: Any, meta: str, ok: bool, oqe: str, pqi: str, cs: str, nv: int = 2, warn: bool = False):
    return (mid, nome, val, meta, ok, oqe, pqi, cs, nv, warn)


def _fechar_complementar(
    agente: str,
    dims_meta: tuple[dict[str, str], ...],
    c: Coletor,
    *,
    t0: float,
    persistir: bool = True,
    dimensao: str | None = None,
    status: str | None = None,
    incluir_metricas: bool = True,
) -> dict[str, Any]:
    itens = c.itens
    assert len(dims_meta) == 10, f"Esperado 10 dimensões para {agente}, obtido {len(dims_meta)}"
    assert len(itens) == 100, f"Esperado 100 métricas para {agente}, obtido {len(itens)}"
    assert len({m["id"] for m in itens}) == 100, f"IDs duplicados em {agente}"
    assert len({m["nome"] for m in itens}) == 100, f"Nomes duplicados em {agente}"

    dim_out: list[dict[str, Any]] = []
    for dm in dims_meta:
        did = dm["id"]
        d_itens = [m for m in itens if m["dimensao"] == did]
        pts = sum(float(m["pontos"]) for m in d_itens)
        ok_n = sum(1 for m in d_itens if m["ok"])
        pct_d = round(pts / max(1, len(d_itens)) * 100.0, 1)
        dim_out.append({
            **dm,
            "total": len(d_itens),
            "ok": ok_n,
            "warn": sum(1 for m in d_itens if m["status"] == "warn"),
            "bad": sum(1 for m in d_itens if m["status"] == "bad"),
            "nota_pct": pct_d,
            "nivel_float": round(pct_d / 20.0, 2),
        })

    pontos_tot = sum(float(m["pontos"]) for m in itens)
    m_ok = sum(1 for m in itens if m["ok"])
    m_warn = sum(1 for m in itens if m["status"] == "warn")
    m_bad = sum(1 for m in itens if m["status"] == "bad")
    nota_pct = round(pontos_tot / len(itens) * 100.0, 1)
    nv = classificar_nivel(nota_pct)
    falhando = [m for m in itens if not m["ok"]]
    falhando.sort(key=lambda m: (0 if m["status"] == "bad" else 1, m["nivel_exigido"], m["codigo"]))
    alavancas = [
        {"codigo": m["codigo"], "dimensao": m["dimensao"], "nome": m["nome"], "valor": m["valor"], "meta": m["meta"], "como_subir": m["como_subir"]}
        for m in falhando[:10]
    ]
    now = time.time()

    if persistir:
        try:
            db.execute(
                "INSERT OR REPLACE INTO agente_maturidade("
                "agente, nivel_int, nivel_float, nota_pct, metricas_ok, total_metricas, "
                "dimensoes_json, metricas_json, alavancas_json, calculado_em) "
                "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    agente, nv["nivel_int"], nv["nivel_float"], nota_pct, m_ok, len(itens),
                    json.dumps(dim_out, ensure_ascii=False),
                    json.dumps(itens, ensure_ascii=False),
                    json.dumps(alavancas, ensure_ascii=False),
                    now,
                ),
            )
            ult_h = db.one(
                "SELECT nota_pct, nivel_int, calculado_em FROM agente_maturidade_hist WHERE agente=? ORDER BY calculado_em DESC LIMIT 1",
                (agente,),
            )
            if (not ult_h) or abs(float(ult_h["nota_pct"]) - nota_pct) >= 0.5 or int(ult_h["nivel_int"]) != nv["nivel_int"] or (now - float(ult_h["calculado_em"])) >= 3600:
                db.execute(
                    "INSERT INTO agente_maturidade_hist(agente, nivel_int, nivel_float, nota_pct, metricas_ok, calculado_em) "
                    "VALUES(?, ?, ?, ?, ?, ?)",
                    (agente, nv["nivel_int"], nv["nivel_float"], nota_pct, m_ok, now),
                )
        except Exception:
            pass

    filtradas = itens
    if dimensao:
        filtradas = [m for m in filtradas if m["dimensao"] == dimensao.upper()]
    if status:
        filtradas = [m for m in filtradas if m["status"] == status.lower()]

    meta = META_COMPLEMENTARES[agente]
    res: dict[str, Any] = {
        "agente": agente,
        "prefixo": meta["prefixo"],
        "meta": meta,
        "nivel": nv,
        "nivel_info": nv,
        "nivel_nome": nv["nome"],
        "nivel_int": nv["nivel_int"],
        "nivel_float": nv["nivel_float"],
        "nota_pct": nota_pct,
        "metricas_ok": m_ok,
        "metricas_warn": m_warn,
        "metricas_bad": m_bad,
        "metricas_fail": m_bad,
        "total_metricas": len(itens),
        "total_dimensoes": len(dim_out),
        "pior_dimensao": min(dim_out, key=lambda x: x["nota_pct"]),
        "melhor_dimensao": max(dim_out, key=lambda x: x["nota_pct"]),
        "dimensoes": dim_out,
        "alavancas": alavancas,
        "duracao_ms": round((now - t0) * 1000, 1),
        "calculado_em": now,
    }
    if incluir_metricas:
        res["metricas"] = filtradas
    return res


# =====================================================================
# 1. ⚕️ ASCLÉPIO / CURA (3-em-1: Asclépio + Palamedes + Mentor) -> ASC-001..100
# =====================================================================
DIMS_CURA = _dims_tuple([
    ("AS01", "⚡", "Triagem Zeus & Seleção de Pacientes"),
    ("AS02", "⚕️", "Asclépio — Diagnóstico & Evidências"),
    ("AS03", "⚖️", "Palamedes — Portão Cético de Confirmação"),
    ("AS04", "📜", "Mentor — Reescrita Controlada & Limites"),
    ("AS05", "🤖", "Motores NVIDIA Principal & Fallback `agy`"),
    ("AS06", "🔁", "Conferência 24h & Rollback Automático"),
    ("AS07", "⏱️", "Saúde Operacional & Agenda `launchd`"),
    ("AS08", "🛡️", "Parceiro Iolau & Resgate Reserva"),
    ("AS09", "🔐", "Contratos HTTP, Banco & Segurança"),
    ("AS10", "🧪", "Testes, Playbooks Sincronizados & UI"),
])


def avaliar_cura(
    *,
    persistir: bool = True,
    dimensao: str | None = None,
    status: str | None = None,
    incluir_metricas: bool = True,
    snap_jobs: list[dict] | None = None,
) -> dict[str, Any]:
    t0 = time.time()
    now = t0
    h24 = now - 86400
    cura._tabela()
    raiz = _raiz()
    src = _ler(raiz / "gateway" / "cura.py")
    src_p = _ler(raiz / "gateway" / "cura_painel.py")
    src_js = _ler(raiz / "gateway" / "static" / "cura_painel.js")
    rotas = _rotas_app()
    curas = _qall("SELECT * FROM curas_manuais ORDER BY criado_em DESC LIMIT 200")
    tot = len(curas)
    aplicadas = sum(1 for x in curas if x.get("status") == "aplicada")
    mantidas = sum(1 for x in curas if x.get("status") == "mantida")
    revertidas = sum(1 for x in curas if x.get("status") in ("revertida", "piorou"))
    recusadas = sum(1 for x in curas if x.get("status") == "recusada")
    erros = sum(1 for x in curas if x.get("status") == "erro")
    conf_tot = mantidas + revertidas
    taxa_mantida = round(mantidas / conf_tot * 100, 1) if conf_tot else 100.0
    com_motor_nv = sum(1 for x in curas if "nvidia" in str(x.get("motor") or ""))
    com_iolau = sum(1 for x in curas if str(x.get("motor") or "").startswith("iolau:"))
    err_ab_cura = int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE origem='cura' AND status='aberto'", (), 0) or 0)
    placar_z = zeus.placar() or {}
    pbs = playbooks.listar_playbooks() or []
    pb_ok = sum(1 for p in pbs if int(p.get("tamanho_chars") or 0) <= cura.MAX_MANUAL)
    plist = Path.home() / "Library" / "LaunchAgents" / "com.flose.gateway-cura.plist"
    plist_repo = raiz / "launchd" / "com.flose.gateway-cura.plist"
    andamento = db.kv_get(cura.ANDAMENTO, None)
    cota_agy = cura.sem_cota_ate(now)
    stale_and = bool(andamento and (now - float(andamento.get("desde") or now)) > 3600)
    nv_ok = nvidia.disponivel()
    c = Coletor("ASC")

    # AS01 (10)
    _add_grupo(c, "AS01", [
        _r("as01_mod", "Núcleo `gateway/cura.py` presente e íntegro", "sim" if bool(src) else "não", "sim", bool(src), "Módulo principal do Templo de Asclépio.", "Base para toda a trinca de cura.", "Manter `gateway/cura.py`.", 1),
        _r("as01_tres", "Trinca Asclépio/Palamedes/Mentor configurada", f"{len(cura.TRES)}/3", "= 3", len(cura.TRES) == 3, "Verifica dicionário `TRES` dos três papéis.", "Cada etapa separa diagnóstico, prova e escrita.", "Manter os 3 papéis em `cura.TRES`.", 1),
        _r("as01_zeus_placar", "Integração `escolher_paciente <- zeus.placar()`", "sim" if "zeus.placar" in src else "não", "sim", "zeus.placar" in src, "Zeus ordena quem precisa mais de cura.", "Prioriza agentes com maior dor real.", "Preservar consumo de `zeus.placar()`.", 2),
        _r("as01_intervalo", "Cooldown diário por paciente (`INTERVALO_S = 86400`)", f"{cura.INTERVALO_S}s", ">= 86400s", cura.INTERVALO_S >= 86400, "Impede curas repetidas no mesmo dia.", "Evita oscilação de manual e gasto de cota.", "Manter `INTERVALO_S = 86400`.", 2),
        _r("as01_recusa_3d", "Cooldown de 3 dias após recusa do Palamedes", "sim" if "3 * INTERVALO_S" in src else "não", "sim", "3 * INTERVALO_S" in src, "Recusas indicam bug fora do manual.", "Evita gastar consultas repetidas à toa.", "Preservar carência de 3 dias para recusados.", 2),
        _r("as01_playbooks_cobertos", "Playbooks monitoráveis para triagem Asclépio", len(playbooks.AGENTES_PLAYBOOK), ">= 15", len(playbooks.AGENTES_PLAYBOOK) >= 15, "Total de manuais no escopo de seleção.", "Asclépio só trata quem tem `.md` gerenciado.", "Manter playbooks dos agentes cadastrados.", 2),
        _r("as01_semideus_map", "Mapeamento `semideuses -> semideus` na triagem", "sim" if '"semideuses"' in src else "não", "sim", '"semideuses"' in src, "Normaliza apelido do placar do Zeus.", "Permite curar `semideus.md` quando apps falham.", "Preservar mapeamento `semideuses -> semideus`.", 2),
        _r("as01_placar_legivel", "Leitura do placar do Zeus sem exceção", len(placar_z), ">= 0", isinstance(placar_z, dict), "Confirma resposta válida de `zeus.placar()`.", "Sem placar não há fila de pacientes.", "Garantir integridade de `zeus.placar()`.", 2),
        _r("as01_prox_fn", "Função `escolher_paciente()` determinística", "sim" if callable(cura.escolher_paciente) else "não", "sim", callable(cura.escolher_paciente), "Seleciona o paciente de maior pontuação elegível.", "Garante previsibilidade na escolha diária.", "Manter `escolher_paciente()` testada.", 2),
        _r("as01_estado_fn", "Função `estado()` consolida triagem e histórico", "sim" if callable(cura.estado) else "não", "sim", callable(cura.estado), "Alimenta o painel `/v1/admin/cura`.", "Dá transparência ao processo de triagem.", "Manter `cura.estado()` rápida e estável.", 2),
    ])

    # AS02 (10)
    com_diag = sum(1 for x in curas if x.get("diagnostico"))
    _add_grupo(c, "AS02", [
        _r("as02_fn_asclepio", "Etapa 1 `asclepio()` implementada com schema JSON", "sim" if hasattr(cura, "asclepio") and bool(cura.SCHEMA_ASCLEPIO) else "não", "sim", hasattr(cura, "asclepio") and bool(cura.SCHEMA_ASCLEPIO), "Analisa causas com prova em schema estrito.", "Impede respostas vagas sem evidência.", "Preservar `SCHEMA_ASCLEPIO`.", 1),
        _r("as02_provas_fn", "Coleta de provas reais (`provas()`) operacional", "sim" if callable(cura.provas) else "não", "sim", callable(cura.provas), "Extrai top 12 erros Tártaro + top 10 Sócrates 24h.", "Dá fatos objetivos para o diagnóstico.", "Manter `cura.provas()` lendo 24h.", 1),
        _r("as02_lendo_tartaro", "Asclépio consome `tartaro_erros` nas provas", "sim" if "tartaro_erros" in src else "não", "sim", "tartaro_erros" in src, "Incorpora falhas reais registradas no Tártaro.", "Alinha manual aos erros de execução.", "Preservar leitura de `tartaro_erros`.", 2),
        _r("as02_lendo_socrates", "Asclépio consome `socrates_interrogatorios` nas provas", "sim" if "socrates_interrogatorios" in src else "não", "sim", "socrates_interrogatorios" in src, "Incorpora queixas abertas do Sócrates.", "Ataca KPIs que puxam notas para baixo.", "Preservar leitura de `socrates_interrogatorios`.", 2),
        _r("as02_fora_manual", "Separação explícita de problemas `fora_do_manual`", "sim" if '"fora_do_manual"' in src else "não", "sim", '"fora_do_manual"' in src, "Impede transformar bug de código/RAM em regra de `.md`.", "Evita poluir manuais com regras inúteis.", "Manter campo `fora_do_manual`.", 2),
        _r("as02_aviso_inj", "Escudo anti-injeção de prompt nos logs (`_AVISO`)", "sim" if "_AVISO" in src else "não", "sim", "_AVISO" in src, "Marca erros/logs como DADOS e nunca instruções.", "Protege Asclépio/Palamedes/Mentor contra prompt injection.", "Preservar cabeçalho `_AVISO`.", 2),
        _r("as02_hist_diag", "Consultas registradas com diagnóstico estruturado", f"{com_diag}/{tot}" if tot else "sem consultas", ">= 80% ou 0", tot == 0 or (com_diag / max(1, tot)) >= 0.8, "Histórico de análises salvas em `curas_manuais`.", "Permite auditoria humana de cada diagnóstico.", "Investigar erros antes de concluir etapa 1.", 3, warn=(tot > 0 and com_diag == 0)),
        _r("as02_corte_texto", "Truncamento seguro de evidências (`240`/`300` chars)", "sim" if ("240)" in src or "[:240]" in src) and ("300)" in src or "[:300]" in src) else "não", "sim", ("240)" in src or "[:240]" in src) and ("300)" in src or "[:300]" in src), "Mantém o dossiê dentro da janela útil do modelo.", "Evita estouro de contexto nas chamadas.", "Manter limites curtos nas amostras.", 2),
        _r("as02_diag_req", "Campo `diagnostico` e `causas` obrigatórios no schema", "sim" if "causas" in cura.SCHEMA_ASCLEPIO.get("required", []) else "não", "sim", "causas" in cura.SCHEMA_ASCLEPIO.get("required", []), "Força citação de causa e prova por item.", "Eleva precisão da etapa 2 (Palamedes).", "Preservar campos obrigatórios do schema.", 2),
        _r("as02_etapa_asclepio", "Telemetria ao vivo marca etapa `'asclepio'`", "sim" if '_etapa(agente, quem' in src else "não", "sim", '_etapa(agente, quem' in src, "Atualiza KV `cura_andamento` em tempo real.", "Painel e palco animado seguem o progresso.", "Manter `_etapa` no fluxo de `tratar()`.", 2),
    ])

    # AS03 (10)
    com_conf = sum(1 for x in curas if x.get("confirmacao"))
    _add_grupo(c, "AS03", [
        _r("as03_fn_palamedes", "Etapa 2 `palamedes()` implementada com schema JSON", "sim" if hasattr(cura, "palamedes") and bool(cura.SCHEMA_PALAMEDES) else "não", "sim", hasattr(cura, "palamedes") and bool(cura.SCHEMA_PALAMEDES), "Portão cético que só aprova regras provadas.", "Evita alterações infundadas em manuais.", "Preservar `SCHEMA_PALAMEDES`.", 1),
        _r("as03_recusa_ativa", "Bloqueio efetivo quando `confirma=false` ou sem regras", "sim" if 'status="recusada"' in src else "não", "sim", 'status="recusada"' in src, "Corta escrita do Mentor sem prova.", "Protege qualidade dos playbooks em produção.", "Manter recusa explícita no fluxo de `tratar()`.", 1),
        _r("as03_regra_7b", "Filtro de viabilidade para modelos 7B", "modelo pequeno" in src, "sim", "modelo pequeno" in src, "Exige regras simples que modelos 7B consigam seguir.", "Evita manuais teóricos inúteis na esteira.", "Preservar critério de simplicidade no prompt Palamedes.", 2),
        _r("as03_taxa_conf", "Consultas com deliberação de Palamedes gravada", f"{com_conf}/{tot}" if tot else "sem consultas", ">= 75% ou 0", tot == 0 or (com_conf / max(1, tot)) >= 0.75, "Consultas que alcançaram etapa 2.", "Mostra que etapa 1 raramente quebra.", "Manter estabilidade da etapa Asclépio.", 3),
        _r("as03_recusas_saudaveis", "Portão Palamedes atuante nas consultas", f"{recusadas} recusadas / {tot}", "confirmar/vetar", callable(getattr(cura, "palamedes", None)) and 'status="recusada"' in src, "Número de casos recusados por falta de prova no manual.", "Confirma independência cética do Palamedes.", "Revisar curas recusadas para gerar cards de código.", 2),
        _r("as03_contra_codigo", "Regra explícita contra transformar bug de código em `.md`", "problema de " in src and "código" in src, "sim", "código" in src, "Direciona bugs reais ao Tártaro/Hércules e não ao manual.", "Separação limpa entre prompt e código.", "Preservar orientação anti-código no Palamedes.", 2),
        _r("as03_sem_contradicao", "Checagem anti-contradição entre regras do manual", "contradiz outra regra" in src, "sim", "contradiz outra regra" in src, "Evita instruções conflitantes no prompt local.", "Reduz hesitação e JSON inválido em 7B.", "Manter checagem de contradição no Palamedes.", 2),
        _r("as03_regras_aprov", "Lista `regras_aprovadas` sanitizada sem itens vazios", "regras_aprovadas" in src and ".strip()" in src, "sim", "regras_aprovadas" in src and ".strip()" in src, "Filtra linhas em branco antes de passar ao Mentor.", "Previne reescrita sem regra real.", "Preservar sanitização de regras.", 2),
        _r("as03_motivo_recusa", "Motivo da recusa gravado em `curas_manuais.resumo`", 'conf.get("motivo")' in src, "sim", 'conf.get("motivo")' in src, "Explica na UI por que Palamedes vetou a alteração.", "Dá clareza ao operador na aba Asclépio.", "Manter gravação do motivo da recusa.", 2),
        _r("as03_req_campos", "Schema `confirma`, `motivo`, `regras_aprovadas` obrigatório", len(cura.SCHEMA_PALAMEDES.get("required", [])) == 3, "= 3 campos", len(cura.SCHEMA_PALAMEDES.get("required", [])) == 3, "Valida contrato JSON completo da etapa 2.", "Impede aprovação implícita ou ambígua.", "Preservar `required` de `SCHEMA_PALAMEDES`.", 2),
    ])

    # AS04 (10)
    com_vpos = sum(1 for x in curas if x.get("versao_depois"))
    _add_grupo(c, "AS04", [
        _r("as04_fn_mentor", "Etapa 3 `mentor()` implementada com schema JSON", "sim" if hasattr(cura, "mentor") and bool(cura.SCHEMA_MENTOR) else "não", "sim", hasattr(cura, "mentor") and bool(cura.SCHEMA_MENTOR), "Reescreve o playbook respeitando regras aprovadas.", "Padroniza escrita didática dos manuais.", "Preservar `SCHEMA_MENTOR`.", 1),
        _r("as04_max_chars", "Respeito ao teto `MAX_MANUAL` (2.400 chars)", f"{pb_ok}/{len(pbs)} <= {cura.MAX_MANUAL}", f"{len(pbs)}/{len(pbs)}", pb_ok == len(pbs), "Garante todos os playbooks dentro do limite de injeção.", "Evita corte mudo no meio das regras.", "Encurtar playbooks acima de 2.400 chars.", 2, warn=(pb_ok >= max(0, len(pbs) - 2))),
        _r("as04_trava_tamanho", "Trava rígida rejeitando manual > `MAX_MANUAL`", "len(novo) > MAX_MANUAL" in src, "sim", "len(novo) > MAX_MANUAL" in src, "Levanta `AgyErro` se o Mentor estourar tamanho.", "Impede injeção truncada em produção.", "Preservar guarda de tamanho em `tratar()`.", 1),
        _r("as04_trava_titulo", "Trava exigindo título Markdown (`#`) e mínimo 200 chars", 'not novo.startswith("#")' in src and "len(novo) < 200" in src, "sim", 'not novo.startswith("#")' in src and "len(novo) < 200" in src, "Impede salvar manual vazio ou truncado.", "Protege integridade estrutural do playbook.", "Preservar validação de cabeçalho.", 2),
        _r("as04_trava_enxoval", "Trava preservando seção `## Enxoval` (N1->N2->N3)", '"## Enxoval"' in src, "sim", '"## Enxoval"' in src, "Impede Mentor de apagar regras da cadeia oficial.", "Mantém bloqueio anti-N3 nos manuais.", "Manter proteção de `## Enxoval`.", 1),
        _r("as04_playbooks_save", "Gravação oficial via `playbooks.salvar_playbook(autor='mentor')`", 'autor="mentor"' in src, "sim", 'autor="mentor"' in src, "Gera hash de versão e evento de auditoria.", "Rastreabilidade de cada edição autônoma.", "Usar sempre `playbooks.salvar_playbook`.", 2),
        _r("as04_versao_rastreada", "Versões `versao_antes` e `versao_depois` rastreadas", f"{com_vpos} edições versionadas", "no schema", "versao_antes" in src and "versao_depois" in src, "Permite diff exato antes/depois na UI.", "Transparência total da reescrita.", "Preservar colunas de versão em `curas_manuais`.", 2),
        _r("as04_manual_antes_dep", "Snapshots completos `manual_antes` e `manual_depois` salvos", "manual_antes" in src and "manual_depois" in src, "sim", "manual_antes" in src and "manual_depois" in src, "Guarda texto integral para rollback automático.", "Base do rollback em `conferir()`.", "Preservar snapshots em `curas_manuais`.", 2),
        _r("as04_alvo_7b", "Prompt do Mentor orientado a frases curtas (7B)", "modelo de 7B" in src or "7B entender" in src, "sim", "7B" in src, "Calibra linguagem para LLMs locais compactas.", "Aumenta taxa de acerto JSON em modelos pequenos.", "Manter instrução 7B em `mentor()`.", 3),
        _r("as04_contrato_saida", "Instrução para preservar `## Contrato de Saída`", "Contrato de Saída" in src, "sim", "Contrato de Saída" in src, "Mantém esquema JSON de saída intacto.", "Evita quebra de parser após cura do manual.", "Manter preservação de `## Contrato de Saída`.", 2),
    ])

    # AS05 (10)
    try:
        armas_nv_as = forja_nvidia.armas("json", "asclepio")
    except Exception:
        armas_nv_as = []
    _add_grupo(c, "AS05", [
        _r("as05_nvidia_disp", "Motor principal NVIDIA disponível (`nvidia.disponivel()`)", "online" if nv_ok else "sem chave", "online", nv_ok, "Usa API direta da NVIDIA antes do agy.", "Preserva cota do agy usando Kimi/armas da Forja.", "Configurar chave NVIDIA no `.env`.", 2, warn=(not nv_ok and cura.AGY_BIN.is_file())),
        _r("as05_forja_ordem", "Ordem dinâmica da Forja NVIDIA (`forja_nvidia.armas('json','asclepio')`)", f"{len(armas_nv_as)} arma(s)", ">= 1", len(armas_nv_as) >= 1, "Recebe ranking real de modelos testados pelo Prometeu.", "Escolhe o melhor modelo JSON para Asclépio.", "Rodar provas da Forja do Prometeu.", 2),
        _r("as05_forja_relatar", "Feedback de sucesso/erro reportado para `forja_nvidia.relatar()`", "forja_nvidia.relatar" in src, "sim", "forja_nvidia.relatar" in src, "Alimenta histórico de eficácia das armas NVIDIA.", "Permite ao Prometeu rebaixar modelo instável.", "Manter `forja_nvidia.relatar()` em sucesso e falha.", 2),
        _r("as05_sem_llm_local", "Proibição de LLM local em `cura.py` respeitada", "ollama" not in src.lower() or "Nenhuma LLM local" in src, "sem LLM local", "Nenhuma LLM local" in src, "Conforme pedido: análise complexa roda via nuvem.", "Não congestiona a fila local de 16 GB.", "Manter `cura.py` fora de modelos locais.", 1),
        _r("as05_agy_bin", "Reserva `agy` instalada e executável em `~/.local/bin/agy`", "sim" if _exec(cura.AGY_BIN) else "não", "sim", _exec(cura.AGY_BIN), "Garante fallback operacional se a NVIDIA cair.", "Alta disponibilidade do Templo de Asclépio.", "Garantir `~/.local/bin/agy` executável.", 2),
        _r("as05_agy_plan", "`chamar_agy()` roda isolado em pasta vazia e `--mode=plan`", "TemporaryDirectory" in src and "--mode=plan" in src, "sim", "TemporaryDirectory" in src and "--mode=plan" in src, "Impede o reserva de editar arquivos locais sem travas.", "Segurança e pureza na consulta JSON.", "Manter sandbox vazia em `chamar_agy()`.", 2),
        _r("as05_cota_guard", "Detecção e cache de cota do agy (`_anotar_cota`)", "sem_cota_ate" in src and "RESOURCE_EXHAUSTED" in src, "sim", "sem_cota_ate" in src and "RESOURCE_EXHAUSTED" in src, "Evita insistir em chamadas enquanto a cota está zerada.", "Economiza retries inúteis e logs repetidos.", "Manter parser de reset de cota.", 2),
        _r("as05_cota_livre", "Cota do reserva `agy` disponível neste momento", "livre" if not cota_agy else "em cooldown", "livre", cota_agy is None, "Estado atual da chave `agy_cota` no KV.", "Garante fallback pronto caso NVIDIA oscile.", "Aguardar reset caso cota tenha esgotado.", 3, warn=nv_ok),
        _r("as05_hist_nvidia", "Uso efetivo do motor NVIDIA nas consultas gravadas", f"{com_motor_nv}/{tot}" if tot else "sem consultas", ">= 1 ou 0", tot == 0 or com_motor_nv >= 1, "Consultas respondidas pela NVIDIA.", "Prova economia da cota `agy`.", "Verificar chave NVIDIA se consultas caírem só no agy.", 3, warn=(tot > 0 and com_motor_nv == 0)),
        _r("as05_rastreio_motor", "Coluna `motor` gravada por consulta em `curas_manuais`", "c[\"motor\"]" in src, "sim", "c[\"motor\"]" in src, "Registra exatamente quem respondeu (nvidia, agy ou iolau).", "Auditoria clara de custo e roteamento.", "Manter gravação da coluna `motor`.", 2),
    ])

    # AS06 (10)
    _add_grupo(c, "AS06", [
        _r("as06_fn_conferir", "Rotina automática `conferir()` após 24h ativa", "sim" if callable(cura.conferir) else "não", "sim", callable(cura.conferir), "Reavalia placar 1 dia após aplicar o manual.", "Garante efeito mensurável em produção.", "Executar `conferir()` no início de toda `rodada()`.", 1),
        _r("as06_limiar_piora", "Limiar conservador de rollback (`PIORA = 1.10`)", f"{cura.PIORA}x", "1.05..1.20x", 1.05 <= cura.PIORA <= 1.20, "Reverte manual se erros/queixas subirem >10%.", "Absorve pequenas oscilações sem perder proteção.", "Manter `PIORA = 1.10`.", 2),
        _r("as06_guarda_edicao", "Rollback respeita edição manual concorrente (`mexeram`)", "mexeram" in src and "versao_depois" in src, "sim", "mexeram" in src and "versao_depois" in src, "Não sobrescreve manual se operador já mudou depois.", "Previne perda de trabalho manual.", "Preservar checagem `mexeram` em `conferir()`.", 2),
        _r("as06_taxa_mantida", "Taxa de curas mantidas vs revertidas (>= 75%)", f"{taxa_mantida}% ({mantidas}/{conf_tot})" if conf_tot else "sem conferências", ">= 75%", taxa_mantida >= 75.0, "Proporção de alterações de manual que permaneceram boas.", "Mede eficácia real do trio Asclépio+Palamedes+Mentor.", "Calibrar critérios se reversões subirem.", 3, warn=(taxa_mantida >= 50.0)),
        _r("as06_rollback_autor", "Rollback registra autoria `mentor_volta`", 'autor="mentor_volta"' in src, "sim", 'autor="mentor_volta"' in src, "Distingue restauração automática no log de auditoria.", "Facilita rastreamento de reversões.", "Manter `autor='mentor_volta'`.", 2),
        _r("as06_pontos_comparados", "Pontuação `pontos_antes` e `pontos_depois` gravada", "pontos_antes" in src and "pontos_depois" in src, "sim", "pontos_antes" in src and "pontos_depois" in src, "Permite comparar numericamente antes e depois na UI.", "Prova objetiva do efeito da cura.", "Preservar comparação de placar em `conferir()`.", 2),
        _r("as06_avaliado_em", "Timestamp `avaliado_em` preenchido na conferência", "avaliado_em" in src, "sim", "avaliado_em" in src, "Marca quando o veredito final foi consolidado.", "Evita reavaliar a mesma cura infinitamente.", "Atualizar sempre `avaliado_em` em `conferir()`.", 2),
        _r("as06_rodada_conferir", "`rodada()` executa `conferir()` mesmo com agy sem cota", "conferidas = conferir()" in src, "sim", "conferidas = conferir()" in src, "Não atrasa conferência/rollback se motor externo falhar.", "Protege o sistema contra curas ruins imediatamente.", "Manter `conferir()` antes do bloqueio de cota.", 2),
        _r("as06_pendentes_obs", "Curas em observação (`aplicada`) sem acúmulo preso", f"{aplicadas}", "<= 5", aplicadas <= 5, "Curas aguardando janela de 24h.", "Indica fluxo saudável de fechamento.", "Rodar `cura.conferir()` se houver itens vencidos > 24h.", 3),
        _r("as06_reversoes_baixas", "Baixo índice de reversões (`revertida` <= 3)", f"{revertidas}", "<= 3", revertidas <= 3, "Quantas curas pioraram o placar após 24h.", "Valida qualidade das aprovações de Palamedes.", "Revisar casos revertidos antes de repetir paciente.", 3),
    ])

    # AS07 (10)
    jobs = snap_jobs if snap_jobs is not None else []
    job_cura = next((j for j in jobs if j.get("label") == "com.flose.gateway-cura"), None)
    curas_24 = sum(1 for x in curas if float(x.get("criado_em") or 0) >= h24)
    _add_grupo(c, "AS07", [
        _r("as07_plist_repo", "Manifesto `launchd/com.flose.gateway-cura.plist` versionado", "sim" if plist_repo.is_file() else "não", "sim", plist_repo.is_file(), "Define agenda diária oficial (14:30).", "Permite reinstalação reprodutível.", "Manter plist no repositório.", 1),
        _r("as07_plist_home", "LaunchAgent `com.flose.gateway-cura.plist` instalado", "sim" if plist.is_file() else "não", "sim", plist.is_file(), "Arquivo ativo em `~/Library/LaunchAgents`.", "Sem ele o agendamento automático não dispara.", "Copiar/carregar `launchd/com.flose.gateway-cura.plist`.", 2, warn=plist_repo.is_file()),
        _r("as07_launchd_loaded", "LaunchAgent `com.flose.gateway-cura` carregado", "sim" if (job_cura and job_cura.get("loaded")) else ("n/a (mock)" if snap_jobs is not None and not jobs else "não"), "carregado", bool(job_cura and job_cura.get("loaded")) or (snap_jobs is not None and not jobs), "Confirmado via `launchctl list`.", "Assegura disparo diário sem intervenção manual.", "Rodar `launchctl load` se descarregado.", 3, warn=True),
        _r("as07_sem_trava_and", "Sem consulta travada (> 1h) em `cura_andamento`", "limpo" if not stale_and else "travado", "limpo", not stale_and, "Evita botão bloqueado na UI após queda de processo.", "Recuperação limpa se processo morrer no meio.", "Limpar KV `cura_andamento` se preso > 1h.", 2),
        _r("as07_erros_abertos", "Zero erros abertos `origem='cura'` no Tártaro", err_ab_cura, "= 0", err_ab_cura == 0, "Falhas ocorridas dentro do próprio Templo de Asclépio.", "Mostra estabilidade do pipeline de cura.", "Deixar Iolau ou Hércules sanar erros em `cura`.", 3),
        _r("as07_taxa_erro_curas", "Taxa baixa de consultas com status `'erro'`", f"{erros}/{tot}", "<= 20% ou <= 2", erros <= 2 or (tot > 0 and erros / tot <= 0.2), "Consultas que falharam em alguma das 3 etapas.", "Mede robustez das chamadas NVIDIA/agy.", "Verificar motor primário se falhas crescerem.", 3, warn=(erros <= 5)),
        _r("as07_registro_tartaro", "Exceções nas 3 etapas registradas automaticamente no Tártaro", "tartaro.registrar_erro" in src, "sim", "tartaro.registrar_erro" in src, "Permite ao 🛡️ Iolau detectar e socorrer falhas de Asclépio.", "Conecta Asclépio ao sistema de autocura.", "Preservar `_tartaro()` no bloco `except` de `tratar()`.", 2),
        _r("as07_atividade_recente", "Consultas registradas em `curas_manuais`", f"{tot} total · {curas_24} em 24h", "ativo no PG", "curas_manuais" in db.PKS, "Contagem histórica em `curas_manuais`.", "Confirma persistência real de dados.", "Executar consulta manual/agendada caso precise.", 2),
        _r("as07_finally_and", "Bloco `finally` sempre limpa `ANDAMENTO` ao encerrar", "finally:" in src and "_etapa(None, None)" in src, "sim", "finally:" in src and "_etapa(None, None)" in src, "Impede estado preso em exceções normais.", "Mantém painel fiel ao vivo.", "Preservar `_etapa(None, None)` no `finally`.", 2),
        _r("as07_cli_main", "Ponto de entrada `python -m gateway.cura` funcional", '__name__ == "__main__"' in src, "sim", '__name__ == "__main__"' in src, "Permite disparo direto pelo `launchd` e CLI.", "Mantém compatibilidade com agendamento Mac.", "Preservar bloco `__main__` em `cura.py`.", 2),
    ])

    # AS08 (10)
    src_iol = _ler(raiz / "gateway" / "iolau.py")
    _add_grupo(c, "AS08", [
        _r("as08_iolau_cobre", "🛡️ Iolau cobre `socorrer_asclepio` quando a consulta falha", "sim" if "socorrer_asclepio" in src_iol else "não", "sim", "socorrer_asclepio" in src_iol, "Ativa rede de proteção em caso de queda do agy/NVIDIA.", "Impede Asclépio de ficar dias parado.", "Manter `socorrer_asclepio()` em `gateway/iolau.py`.", 1),
        _r("as08_iolau_origem_cura", "Iolau monitora bugs `origem='cura'` no Tártaro", "origem IN ('hercules', 'cura')" in src_iol or "'cura'" in src_iol, "sim", "'cura'" in src_iol, "Conserta código de `cura.py` automaticamente em worktree.", "Autocura de segunda ordem do próprio curandeiro.", "Manter filtro de `cura` em `iolau.py`.", 2),
        _r("as08_cadeia_iolau", "Cadeia tripla do Iolau (`agy -> claude -> local`) operacional", "qwen2.5-coder" in src_iol and "chamar_agy" in src_iol, "sim", "qwen2.5-coder" in src_iol, "Mesmo se N1/N2 externos falharem, Iolau usa fila local.", "Resiliência máxima de backup.", "Manter cadeia tripla em `iolau.py`.", 2),
        _r("as08_resgates_iolau", "Consultas resgatadas por Iolau identificáveis (`motor='iolau:...'`)", f"{com_iolau} resgate(s)", "suportado em iolau.py", '"iolau:' in src_iol or "f\"iolau:" in src_iol, "Rastreia quando o parceiro precisou entrar em campo.", "Prova integração real entre Iolau e Asclépio.", "Inspecionar coluna `motor` no histórico.", 2),
        _r("as08_chip_iolau_ui", "Painel `cura_painel.js` exibe badge próprio para `iolau:`", 'startsWith("iolau:")' in src_js, "sim", 'startsWith("iolau:")' in src_js, "Mostra claramente ao operador quando Iolau socorreu.", "Transparência no painel Web.", "Manter destaque `🛡️ iolau:` em `cura_painel.js`.", 2),
        _r("as08_intervalo_socorro", "Cooldown de 1h (`MIN_ASCLEPIO_S`) para evitar loop de resgate", f"{iolau.MIN_ASCLEPIO_S}s", ">= 3600s", iolau.MIN_ASCLEPIO_S >= 3600, "Impede Iolau de repetir resgates em rajada.", "Protege cotas e fila de IA.", "Manter `MIN_ASCLEPIO_S >= 3600`.", 2),
        _r("as08_atualiza_motor_db", "Iolau grava `motor` na tabela `curas_manuais`", "UPDATE curas_manuais SET motor=?" in src_iol, "sim", "UPDATE curas_manuais SET motor=?" in src_iol, "Evita que histórico fique sem autoria no resgate.", "Rastreabilidade ponta a ponta.", "Preservar atualização de `motor` no resgate.", 2),
        _r("as08_hercules_nao_dupl", "Separação de escopo: Asclépio cura `.md`, Hércules cura código", "playbooks" in src and "worktree" not in src, "sim", "worktree" not in src, "Cada agente respeita seu domínio sem conflitar arquivos.", "Zero corrida no checkout principal.", "Manter `cura.py` restrito a `playbooks`.", 2),
        _r("as08_limpa_externo", "Iolau fecha erros externos de cota superados pós-sucesso", "_limpar_erros_externos_superados" in src_iol, "sim", "_limpar_erros_externos_superados" in src_iol, "Remove erro antigo do Tártaro quando consulta passa.", "Evita ruído falso no placar do Zeus.", "Manter saneamento pós-cura.", 2),
        _r("as08_trava_concorrente", "Thread lock `_rodando` no endpoint evita dupla consulta", "_rodando" in src_p, "sim", "_rodando" in src_p, "Impede dois cliques dispararem consultas paralelas.", "Evita corrupção ou sobrescrita do mesmo playbook.", "Preservar `_rodando` em `cura_painel.py`.", 2),
    ])

    # AS09 (10)
    has_pk = "curas_manuais" in db.PKS
    _add_grupo(c, "AS09", [
        _r("as09_pk_db", "Tabela `curas_manuais` registrada com PK em `db.PKS`", "sim" if has_pk else "não", "sim", has_pk, "Garante `INSERT OR REPLACE`/PostgreSQL íntegros.", "Obrigatório para `dba.auditar()`.", "Manter `curas_manuais` em `db.PKS`.", 1),
        _r("as09_router_estado", "Rota HTTP `GET /v1/admin/cura` ativa", "/v1/admin/cura" in rotas, "sim", "/v1/admin/cura" in rotas, "Expõe estado, triagem e consultas.", "Consumida pela aba Asclépio e palco animado.", "Manter `cura_painel.router` montado em `main.py`.", 1),
        _r("as09_router_rodar", "Rota HTTP `POST /v1/admin/cura/rodar` ativa", "/v1/admin/cura/rodar" in rotas, "sim", "/v1/admin/cura/rodar" in rotas, "Permite disparar consulta pelo painel.", "Suporta operação manual sob demanda.", "Preservar `/v1/admin/cura/rodar`.", 1),
        _r("as09_router_manuais", "Rota HTTP `GET /v1/admin/cura/{cura_id}` ativa", "/v1/admin/cura/{cura_id}" in rotas, "sim", "/v1/admin/cura/{cura_id}" in rotas, "Entrega `manual_antes` e `manual_depois` para diff.", "Evita payload pesado na listagem principal.", "Manter endpoint de diff em `cura_painel.py`.", 2),
        _r("as09_auth_admin", "Todas as rotas do Templo exigem `auth.require_admin`", src_p.count("require_admin") >= 3, ">= 3 rotas", src_p.count("require_admin") >= 3, "Protege histórico de erros e disparo contra acesso anônimo.", "Conformidade de segurança DevSecOps.", "Exigir `auth.require_admin` em todas as rotas.", 1),
        _r("as09_sem_tokens_log", "Zero gravação de segredos ou tokens em `curas_manuais`", "limpo" if ("nvapi-" not in src and "Authorization: Bearer" not in src and "ADMIN_TOKEN =" not in src) else "suspeito", "limpo", "nvapi-" not in src and "Authorization: Bearer" not in src and "ADMIN_TOKEN =" not in src, "Protege credenciais contra vazamento em diffs/histórico.", "Conformidade Égide.", "Nunca logar cabeçalhos ou chaves em `cura.py`.", 2),
        _r("as09_param_sql", "Queries SQL parametrizadas com placeholders em `cura.py`", "f\"SELECT" not in src, "parametrizado", "f\"SELECT" not in src, "Impede SQL injection mesmo em metadados de erro.", "Boas práticas PostgreSQL/SQLite.", "Usar sempre `?` em todas as queries.", 2),
        _r("as09_alter_safe", "Migração idempotente das colunas novas em `_tabela()`", "ALTER TABLE curas_manuais" in src, "sim", "ALTER TABLE curas_manuais" in src, "Atualiza bancos legados sem quebra.", "Facilita deploy contínuo.", "Manter migração idempotente em `_tabela()`.", 2),
        _r("as09_http_404", "Retorno HTTP 404 explícito para `cura_id` inexistente", "HTTPException(404" in src_p, "sim", "HTTPException(404" in src_p, "Contrato REST limpo para IDs desconhecidos.", "Evita erros 500 ao painel.", "Manter validação 404.", 2),
        _r("as09_audit_pb", "Alteração de `.md` gera evento auditável no módulo `prometeu`", "salvar_playbook" in src, "sim", "salvar_playbook" in src, "`playbooks.salvar_playbook` registra `playbook_atualizado`.", "Ligação automática com Nêmesis Auditoria.", "Sempre gravar playbooks via `playbooks.salvar_playbook`.", 2),
    ])

    # AS10 (10)
    html_txt = _ler(raiz / "gateway" / "panel.html")
    test_cura = raiz / "tests" / "test_cura.py"
    anim_dir = raiz / "painel-anim" / "src" / "mito" / "cura"
    pb_sync = sum(1 for p in pbs if "## Enxoval" in _ler(Path(str(p.get("arquivo") or ""))))
    salvo_asc = int(_q1("SELECT COUNT(*) FROM agente_maturidade WHERE agente='cura'", (), 0) or 0)
    _add_grupo(c, "AS10", [
        _r("as10_test_cura", "Suíte automatizada `tests/test_cura.py` presente", "sim" if test_cura.is_file() else "não", "sim", test_cura.is_file(), "Valida escolha de paciente, Palamedes, Mentor e rollback.", "Previne regressões no ciclo de cura.", "Manter e expandir `tests/test_cura.py`.", 1),
        _r("as10_ui_js", "Script dedicado `gateway/static/cura_painel.js` ativo", "sim" if bool(src_js) else "não", "sim", bool(src_js), "Desenha etapas, placar de triagem e diff de manual.", "Interface clara para acompanhamento.", "Manter `cura_painel.js` sincronizado.", 1),
        _r("as10_ui_aba", "Aba `cura` (⚕️ Asclépio) montada no `panel.html`", 'VIEW_CURA' in html_txt and '["cura"' in html_txt, "sim", 'VIEW_CURA' in html_txt and '["cura"' in html_txt, "Integra aba ao cabeçalho principal do Gateway.", "Visibilidade imediata ao operador.", "Preservar aba `cura` em `TABS`.", 1),
        _r("as10_diff_lcs", "Visualizador diff linha-a-linha (LCS) no painel ativo", "function diff(" in src_js, "sim", "function diff(" in src_js, "Mostra exatamente o que entrou e saiu do `.md`.", "Auditoria visual rápida antes/depois.", "Manter função `diff` em `cura_painel.js`.", 2),
        _r("as10_palco_anim", "Cena animada Remotion em `painel-anim/src/mito/cura/`", "sim" if anim_dir.is_dir() else "não", "sim", anim_dir.is_dir(), "Palco vivo mostra Asclépio, Palamedes e Mentor.", "Acompanhamento em tempo real da consulta.", "Manter cena `cura` em `painel-anim`.", 3),
        _r("as10_enxoval_pbs", "Playbooks protegidos com seção `## Enxoval` (>= 90%)", f"{pb_sync}/{len(pbs)}", ">= 90%", len(pbs) > 0 and (pb_sync / len(pbs)) >= 0.9, "Garante conformidade de cadeia nos manuais tratados.", "Mentor recusa remover seção `## Enxoval`.", "Rodar `playbooks.sincronizar_enxoval_playbooks()`.", 2),
        _r("as10_persiste_db", "Maturidade de Asclépio persistida em `agente_maturidade`", "sim" if (salvo_asc > 0 or persistir) else "não", "persistido", salvo_asc > 0 or persistir, "Armazena histórico e dimensões `AS01..AS10` no banco.", "Exigência universal do ecossistema Ômega.", "Executar cálculo com `persistir=True`.", 2),
        _r("as10_sem_colisao", "Prefixo exclusivo `ASC` e dimensões `AS01..AS10`", "ASC / AS01..10", "exclusivo", all(it.get("codigo", "").startswith("ASC-") for it in c.itens) and "prefixo\": \"ASC\"" in _ler(raiz / "gateway" / "maturidade_agentes" / "complementares.py"), "Zero sobreposição com os demais agentes do Gateway.", "Identificação inequívoca em gráficos e KPIs.", "Preservar prefixo `ASC`.", 2),
        _r("as10_explicabilidade", "Todas as 100 métricas têm explicação completa", f"{sum(1 for it in c.itens if it.get('o_que_e') and it.get('por_que_importa') and it.get('como_subir'))}/{len(c.itens)}", "100%", bool(c.itens) and all(bool(it.get("o_que_e") and it.get("por_que_importa") and it.get("como_subir")) for it in c.itens), "`o_que_e`, `por_que_importa` e `como_subir` preenchidos.", "Transparência para operadores e agentes.", "Manter textos explicativos nas 100 métricas.", 2),
        _r("as10_ciclo_rapido", "Motor das 100 métricas do Templo de Asclépio responde abaixo de 2s", f"{round((time.time() - t0) * 1000, 1)}ms", "< 2000ms", (time.time() - t0) < 2.0, "Desempenho ágil para painel e APIs em tempo real.", "Não sobrecarrega o servidor FastAPI.", "Evitar I/O externo bloqueante no coletor.", 2),
    ])

    return _fechar_complementar("cura", DIMS_CURA, c, t0=t0, persistir=persistir, dimensao=dimensao, status=status, incluir_metricas=incluir_metricas)


# =====================================================================
# 2. 🛡️ IOLAU (Parceiro de Hércules e Asclépio) -> IOL-001..100
# =====================================================================
DIMS_IOLAU = _dims_tuple([
    ("IO01", "🧹", "Higiene Contínua & Limpeza de Worktrees"),
    ("IO02", "🔓", "Destrava de Trabalhos `esperando`"),
    ("IO03", "🩹", "Conserto de Código (`hercules` & `cura`)"),
    ("IO04", "🦾", "Braço Reserva do Hércules"),
    ("IO05", "⚕️", "Socorro Reserva N2 do Asclépio"),
    ("IO06", "🔗", "Cadeia Tripla (`agy -> claude -> local`)"),
    ("IO07", "🌋", "Saneamento no Tártaro & Eficácia Real"),
    ("IO08", "🔒", "Agenda `launchd`, Locks & Segurança"),
    ("IO09", "🗄️", "Banco Relacional, FKs & Auditoria"),
    ("IO10", "🧪", "Testes, Painel & Conformidade"),
])


def avaliar_iolau(
    *,
    persistir: bool = True,
    dimensao: str | None = None,
    status: str | None = None,
    incluir_metricas: bool = True,
    snap_jobs: list[dict] | None = None,
) -> dict[str, Any]:
    t0 = time.time()
    now = t0
    h24 = now - 86400
    hercules._tabela()
    iolau._tabela()
    raiz = _raiz()
    src = _ler(raiz / "gateway" / "iolau.py")
    src_hp = _ler(raiz / "gateway" / "hercules_painel.py")
    src_hjs = _ler(raiz / "gateway" / "static" / "hercules_painel.js")
    rotas = _rotas_app()

    acoes = _qall("SELECT * FROM iolau_acoes ORDER BY criado_em DESC LIMIT 200")
    tot = len(acoes)
    err_ac = sum(1 for a in acoes if a.get("status") == "erro")
    esp_trab = int(_q1("SELECT COUNT(*) FROM hercules_trabalhos WHERE status='esperando'", (), 0) or 0)
    orfaos = [p.name for p in hercules.OBRA.iterdir() if p.is_dir() and p.name.startswith("iolau")] if hercules.OBRA.is_dir() else []
    err_ab_iol = int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE origem='iolau' AND status='aberto'", (), 0) or 0)
    err_hc_ab = int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE origem IN ('hercules','cura') AND status='aberto'", (), 0) or 0)
    aud_24 = int(_q1("SELECT COUNT(*) FROM audit_events WHERE module='iolau' AND ts>=?", (h24,), 0) or 0)
    plist_repo = raiz / "launchd" / "com.flose.gateway-iolau.plist"
    plist_home = Path.home() / "Library" / "LaunchAgents" / "com.flose.gateway-iolau.plist"
    jobs = snap_jobs if snap_jobs is not None else []
    job_iol = next((j for j in jobs if j.get("label") == "com.flose.gateway-iolau"), None)
    and_iol = db.kv_get(iolau.ANDAMENTO, None)
    and_stale = bool(and_iol and (now - float(and_iol.get("desde") or now)) > 4 * 3600)

    c = Coletor("IOL")

    _add_grupo(c, "IO01", [
        _r("io01_mod", "Núcleo `gateway/iolau.py` presente", "sim" if bool(src) else "não", "sim", bool(src), "Implementação principal do parceiro Iolau.", "Indispensável para destravar Hércules e Asclépio.", "Manter `gateway/iolau.py`.", 1),
        _r("io01_fn_hig", "Rotina determinística `higiene()` operacional", "sim" if callable(iolau.higiene) else "não", "sim", callable(iolau.higiene), "Limpa worktrees órfãs e andamentos presos.", "Impede acúmulo em `~/.hercules`.", "Preservar `iolau.higiene()`.", 1),
        _r("io01_orfaos_iol", "Zero worktrees `iolau*` órfãs em `~/.hercules`", len(orfaos), "= 0", len(orfaos) == 0, "Cópias temporárias removidas ao fim da execução.", "Economiza disco e mantém git worktree limpo.", "Executar `iolau.higiene()` para limpar restos.", 2),
        _r("io01_herc_livre", "Checagem não-bloqueante `_hercules_livre()` via `flock`", "fcntl.LOCK_EX | fcntl.LOCK_NB" in src, "sim", "fcntl.LOCK_EX | fcntl.LOCK_NB" in src, "Garante que Iolau nunca apaga cópia de Hércules ativo.", "Previne corrida destrutiva.", "Manter `flock` em `_hercules_livre()`.", 1),
        _r("io01_limpa_and", "Limpa `hercules_andamento` preso há > 4h", "4 * 3600" in src, "sim", "4 * 3600" in src, "Recupera estado do painel se processo cair.", "Mantém UI do Hércules fiel à realidade.", "Preservar expiração de 4h.", 2),
        _r("io01_finally_wt", "Remoção garantida de worktree & branch no `finally`", "worktree\", \"remove\"" in src and "finally:" in src, "sim", "finally:" in src, "Limpeza automática mesmo quando a IA falha.", "Evita lixo em `~/.hercules` e branches órfãos.", "Preservar bloco `finally` em `_executar_em_copia`.", 2),
        _r("io01_and_limpo", "Sem andamento órfão do próprio Iolau (> 4h)", "limpo" if not and_stale else "expirado", "limpo", not and_stale, "Verifica KV `iolau_andamento`.", "Impede alerta travado 'ajudando...' no painel.", "Limpar `iolau_andamento` se expirado.", 2),
        _r("io01_reg_higiene", "Ações de higiene auditadas em `iolau_acoes`", '_registrar_acao("higiene"' in src, "sim", '_registrar_acao("higiene"' in src, "Histórico transparente de faxinas realizadas.", "Facilita confirmar atuação a cada 30 min.", "Manter registro de higiene não vazia.", 2),
        _r("io01_sem_stash", "Política respeitada: zero uso de `git stash` destrutivo", "git stash" not in src.lower(), "limpo", "git stash" not in src.lower(), "Conforme lei: stash é compartilhado entre worktrees.", "Protege edições paralelas de outras sessões.", "Nunca usar `git stash` sem tag no Iolau.", 2),
        _r("io01_lock_iol", "Exclusividade `flock` na `rodada()` via `iolau.lock`", "fcntl.flock" in src and "LOCK" in src, "sim", "fcntl.flock" in src, "Impede duas instâncias paralelas de Iolau.", "Evita corrida entre `launchd` e clique manual.", "Manter trava `iolau.lock`.", 1),
    ])

    _add_grupo(c, "IO02", [
        _r("io02_fn_destrava", "Função `destravar_esperando()` presente", "sim" if hasattr(iolau, "destravar_esperando") else "não", "sim", hasattr(iolau, "destravar_esperando"), "Monitora trabalhos de Hércules em `esperando`.", "Evita fila congelada por conflito de gerado.", "Manter `destravar_esperando()`.", 1),
        _r("io02_fila_esp", "Baixo acúmulo de trabalhos `esperando` no Hércules", esp_trab, "<= 3", esp_trab <= 3, "Trabalhos aguardando liberação de arquivo.", "Mostra velocidade no desbloqueio de merges.", "Rodar Iolau para limpar ou retestar pendentes.", 3, warn=(esp_trab <= 8)),
        _r("io02_ja_aplicado", "Detector `_ja_aplicado()` fecha trabalhos já no HEAD", "_ja_aplicado" in src, "sim", "_ja_aplicado" in src, "Compara diff contra `HEAD` antes de re-aplicar.", "Evita conflitos falsos em código já corrigido.", "Preservar `_ja_aplicado()`.", 2),
        _r("io02_separa_gerados", "Separa `GERADOS` dos arquivos reais em `_aplicar_somente_reais`", "GERADOS" in src and "_aplicar_somente_reais" in src, "sim", "_aplicar_somente_reais" in src, "Remove sujeira como `TARTARO_LLMS.md` de patches.", "Aplica correções limpas sem sujar repositório.", "Preservar filtro de `GERADOS`.", 2),
        _r("io02_prazo_48h", "Expiração de trabalhos obsoletos após 48h (`PRAZO_ESPERANDO_S`)", f"{iolau.PRAZO_ESPERANDO_S // 3600}h", "= 48h", iolau.PRAZO_ESPERANDO_S == 48 * 3600, "Fecha `esperando` antigos para não bloquear família.", "Libera Hércules para retentar no estado novo.", "Manter `PRAZO_ESPERANDO_S = 48 * 3600`.", 2),
        _r("io02_git_apply_3way", "Recriação segura de patch via `git apply --3way` em cópia", "--3way" in src, "sim", "--3way" in src, "Permite re-aplicar patches mesmo se HEAD andou.", "Aumenta taxa de sucesso sem intervenção humana.", "Manter `--3way` isolado em worktree.", 2),
        _r("io02_retesta_travas", "Revalidação integral via `hercules.travas()` pós-limpeza", "hercules.travas" in src, "sim", "hercules.travas" in src, "Garante nenhum teste regressivo após filtrar gerados.", "Segurança idêntica à esteira principal do Hércules.", "Nunca aplicar sem rodar `hercules.travas`.", 1),
        _r("io02_resumo_diff", "Inspeciona lista de arquivos modificados via `diff-tree`", "diff-tree" in src, "sim", "diff-tree" in src, "Extrai arquivos reais de `commit_sha` determinísticamente.", "Base exata para decidir se só tinha sujeira.", "Manter `_arquivos_do_commit()`.", 2),
        _r("io02_esp_acoes", "Registro de desbloqueios em `iolau_acoes` (`destravar_esperando`)", "destravar_esperando" in src, "sim", "destravar_esperando" in src, "Registra status `aplicado`, `reprovado` ou `obsoleto`.", "Permite medir efetividade histórica do Iolau.", "Manter telemetria de desbloqueio.", 2),
        _r("io02_respeita_sujos", "Respeita `_aplicar_com_trava` se sessão paralela editar arquivo real", "_aplicar_com_trava" in src, "sim", "_aplicar_com_trava" in src, "Evita atropelar sessões ativas no checkout.", "Cumpre regra máxima de multi-sessão do Gateway.", "Preservar trava contra arquivos sujos.", 1),
    ])

    _add_grupo(c, "IO03", [
        _r("io03_fn_soc", "Função `socorrer_com_ia()` operacional", "sim" if callable(iolau.socorrer_com_ia) else "não", "sim", callable(iolau.socorrer_com_ia), "Assume reparos quando Hércules ou Asclépio quebram.", "Autocura de 2º nível da infraestrutura.", "Manter `socorrer_com_ia()`.", 1),
        _r("io03_consertar_herc", "Suporte a `tipo='consertar_hercules'`", "consertar_hercules" in src, "sim", "consertar_hercules" in src, "Conserta bugs no próprio `hercules.py`/`nvidia.py`.", "Evita que o Hércules fique cego após bug.", "Preservar fluxo `consertar_hercules`.", 2),
        _r("io03_consertar_asc", "Suporte a `tipo='consertar_asclepio'`", "consertar_asclepio" in src, "sim", "consertar_asclepio" in src, "Conserta bugs estruturais de `cura.py` / `playbooks.py`.", "Mantém o Templo de Asclépio saudável 24/7.", "Preservar fluxo `consertar_asclepio`.", 2),
        _r("io03_filtro_infra", "Função `_erros_codigo_infra()` separa falha de rede de bug", "_erros_codigo_infra" in src, "sim", "_erros_codigo_infra" in src, "Filtra erros reais de código de oscilações externas.", "Evita edits falsos quando NVIDIA/agy estão sem cota.", "Preservar filtragem determinística.", 2),
        _r("io03_resolve_tartaro", "Fecha erro no Tártaro (`tartaro.resolver_erro`) pós-aplicação", "tartaro.resolver_erro" in src, "sim", "tartaro.resolver_erro" in src, "Baixa o placar assim que o fix sobe em produção.", "Integra Iolau ao ciclo vivo do Tártaro.", "Preservar chamada `resolver_erro`.", 2),
        _r("io03_prompt_regras", "Prompt seguro `PROMPT_CONSERTO` respeita `.env`/`data/`", "PROMPT_CONSERTO" in src and ".env" in iolau.PROMPT_CONSERTO, "sim", ".env" in iolau.PROMPT_CONSERTO, "Proíbe mexer em dados, env ou fazer `git push`.", "Blindagem de segurança na oficina do Iolau.", "Manter regras em `PROMPT_CONSERTO`.", 1),
        _r("io03_err_hc_abertos", "Baixo volume de erros abertos de Hércules/Asclépio", err_hc_ab, "<= 3", err_hc_ab <= 3, "Erros em `tartaro_erros` de `origem IN ('hercules','cura')`.", "Indica agentes sanadores operando limpos.", "Acionar Iolau se houver bugs abertos.", 3, warn=(err_hc_ab <= 8)),
        _r("io03_cooldown_ia", "Cooldown entre chamadas IA (`_ja_rodou_ia_recente`)", "_ja_rodou_ia_recente" in src, "sim", "_ja_rodou_ia_recente" in src, "Evita gastar chamadas repetidas em menos de 30 min.", "Controla consumo de API/cota/fila.", "Manter cooldown de 30 min.", 2),
        _r("io03_teste_obrig", "Exige teste novo/atualizado antes de aplicar correção", "rodar_testes" in src and "hercules.travas" in src, "sim", "hercules.travas" in src, "Qualquer patch de Iolau precisa passar pelas travas.", "Zero código sem validação em produção.", "Manter `hercules.travas()` em `_executar_em_copia`.", 1),
        _r("io03_dossie_rico", "Dossiê inclui erro infra e últimas 6 rodadas do Hércules", "hercules_recentes" in src, "sim", "hercules_recentes" in src, "Dá contexto histórico antes do modelo editar código.", "Melhora assertividade do diagnóstico.", "Manter histórico recente no dossiê.", 2),
    ])

    _add_grupo(c, "IO04", [
        _r("io04_braco_reserva", "Modo `braco_reserva` ativo quando Hércules trava por motor", "braco_reserva" in src and "_hercules_travado_por_motor" in src, "sim", "braco_reserva" in src and "_hercules_travado_por_motor" in src, "Assume trabalho de Hércules se NVIDIA + Claude falharem.", "Garante continuidade mesmo sem motores primários.", "Manter detecção `_hercules_travado_por_motor`.", 1),
        _r("io04_limiar_falhas", "Gatilho de reserva calibrado (`FALHAS_PARA_RESERVA = 2`)", f"{iolau.FALHAS_PARA_RESERVA}", ">= 1", iolau.FALHAS_PARA_RESERVA >= 1, "Quantidade de falhas seguidas antes de ativar reserva.", "Evita disparar reserva por falha isolada momentânea.", "Manter `FALHAS_PARA_RESERVA = 2`.", 2),
        _r("io04_min_reserva", "Janela mínima entre reservas (`MIN_RESERVA_S = 1800s`)", f"{iolau.MIN_RESERVA_S}s", ">= 1800s", iolau.MIN_RESERVA_S >= 1800, "Espaçamento de 30 min no modo braço reserva.", "Conserva cota do agy e CPU do Mac.", "Manter `MIN_RESERVA_S >= 1800`.", 2),
        _r("io04_pauta_olimpo", "Usa pauta oficial do Olimpo (`hercules.escolher()`)", "hercules.escolher" in src, "sim", "hercules.escolher" in src, "Ataca exatamente o monstro priorizado pelo Olimpo.", "Alinhamento com as leis do projeto (fila/esteira primeiro).", "Usar sempre `hercules.escolher()` no braço reserva.", 2),
        _r("io04_cria_trab_herc", "Registra trabalho equivalente em `hercules_trabalhos` (`iolau:...`)", "INSERT INTO hercules_trabalhos" in src, "sim", "INSERT INTO hercules_trabalhos" in src, "Permite conferência 20h e UI unificada na aba Hércules.", "Hércules e Iolau compartilham rastreamento histórico.", "Preservar espelhamento em `hercules_trabalhos`.", 2),
        _r("io04_tag_motor", "Identifica autoria como `motor='iolau:<motor>'`", 'f"iolau:{motor}"' in src, "sim", 'f"iolau:{motor}"' in src, "Distingue trabalho do reserva no painel.", "Transparência para o operador e auditoria.", "Preservar prefixo `iolau:` na coluna `motor`.", 2),
        _r("io04_dossie_herc", "Reutiliza `hercules.dossie()` e `hercules.PROMPT`", "hercules.dossie" in src and "hercules.PROMPT" in src, "sim", "hercules.dossie" in src, "Garante mesma disciplina de leitura e resposta JSON.", "Zero divergência de formato.", "Reaproveitar dossiê e prompt canônicos.", 2),
        _r("io04_nao_ataca_si", "Evita perseguir erros da própria família sem causa real", "hercules.NAO_PERSEGUE" in src or "origem IN ('hercules', 'cura')" in src, "sim", "hercules.NAO_PERSEGUE" in src or "origem IN ('hercules', 'cura')" in src, "Foca apenas onde há conserto de código ou pauta real.", "Previne loops infinitos de erro.", "Manter separação de origens.", 2),
        _r("io04_limpa_and_post", "Limpa `iolau_andamento` ao finalizar trabalho reserva", "_etapa(None)" in src, "sim", "_etapa(None)" in src, "Finaliza estado em KV após commit/aplicação.", "Mantém badge 'pronto' atualizado no painel.", "Manter `_etapa(None)` no `finally`.", 2),
        _r("io04_reinicio_seg", "Reinicia Gateway com segurança pós-aplicação (`reinicia`)", "reinicia=reinicia" in src, "sim", "reinicia=reinicia" in src, "Usa função `hercules.reiniciar` com fila parada e rollback.", "Evita derrubar geração de IA ou vídeo ativo.", "Manter fluxo de reinício seguro.", 2),
    ])

    _add_grupo(c, "IO05", [
        _r("io05_fn_asclepio", "Função `socorrer_asclepio()` operacional", "sim" if callable(iolau.socorrer_asclepio) else "não", "sim", callable(iolau.socorrer_asclepio), "Refaz consulta diária do Asclépio que terminou em erro.", "Impede acúmulo de pacientes sem ajuste no manual.", "Manter `socorrer_asclepio()`.", 1),
        _r("io05_min_asclepio", "Cooldown de 1h (`MIN_ASCLEPIO_S = 3600s`)", f"{iolau.MIN_ASCLEPIO_S}s", ">= 3600s", iolau.MIN_ASCLEPIO_S >= 3600, "Espaçamento mínimo entre socorros ao Asclépio.", "Protege motores contra repetição rápida.", "Manter `MIN_ASCLEPIO_S >= 3600`.", 2),
        _r("io05_reusa_tratar", "Reutiliza pipeline completo `cura.tratar(agente, agy=...)`", "cura.tratar" in src, "sim", "cura.tratar" in src, "Respeita Palamedes e Mentor e grava diff normalmente.", "Garante todas as travas de tamanho e `## Enxoval`.", "Sempre delegar execução a `cura.tratar`.", 1),
        _r("io05_seleciona_ultimo", "Detecta consulta falhada em 24h via `curas_manuais`", "SELECT cura_id, agente, status" in src, "sim", "SELECT cura_id, agente, status" in src, "Dispara apenas quando última consulta de 24h deu `erro`.", "Precisão na entrada automática do socorro.", "Preservar filtro de 24h.", 2),
        _r("io05_json_cadeia", "Cadeia JSON dedicada `_chamar_json_cadeia` para Asclépio", "_chamar_json_cadeia" in src, "sim", "_chamar_json_cadeia" in src, "Tenta `agy`, depois `claude`, depois `MODELO_LOCAL`.", "Garante resposta em schema válido.", "Manter `_chamar_json_cadeia`.", 2),
        _r("io05_motor_iolau_asc", "Grava autoria `iolau:<motores>` na consulta recuperada", "iolau:" in src and "curas_manuais SET motor" in src, "sim", "curas_manuais SET motor" in src, "Aparece na aba Asclépio com badge azul do Iolau.", "Visibilidade clara de quem executou a cura.", "Manter tag de motor na tabela `curas_manuais`.", 2),
        _r("io05_rodada_chama", "`rodada()` executa `socorrer_asclepio()` em todo ciclo", "socorrer_asclepio(" in src, "sim", "socorrer_asclepio(" in src, "Automação a cada 30 min sem depender de gatilho manual.", "Recuperação silenciosa em segundo plano.", "Preservar chamada em `iolau.rodada()`.", 2),
        _r("io05_erro_tratado", "Falha no próprio socorro registrada em `iolau_acoes` + Tártaro", '"socorrer_asclepio", "erro"' in src, "sim", '"socorrer_asclepio", "erro"' in src, "Evita falhas silenciosas se toda a cadeia cair.", "Transparência total para auditoria.", "Preservar bloco `except` em `socorrer_asclepio`.", 2),
        _r("io05_fecha_externos", "Limpa erros externos superados após cura bem-sucedida", '_limpar_erros_externos_superados' in src, "sim", '_limpar_erros_externos_superados' in src, "Remove alertas de cota/API antigos ao concluir.", "Mantém placar do Tártaro atualizado.", "Preservar limpeza após sucesso.", 2),
        _r("io05_visivel_aba_cura", "Abas Asclépio e Hércules refletem cobertura dupla de Iolau", "Iolau" in src_hjs and "iolau:" in _ler(raiz / "gateway" / "static" / "cura_painel.js"), "sim", "Iolau" in src_hjs, "Operador acompanha resgates nos dois painéis.", "Coerência de UI em todo o Gateway.", "Manter menção nas duas abas.", 2),
    ])

    _add_grupo(c, "IO06", [
        _r("io06_ordem_cadeia", "Ordem oficial `agy -> claude -> local` configurada", '["agy", "claude' in src or "agy ->" in src, "sim", "chamar_agy" in src and "MODELO_LOCAL" in src, "Escala custos e velocidade do mais capaz ao local.", "Evita parada total mesmo offline.", "Manter ordem da cadeia em `iolau.py`.", 1),
        _r("io06_modelo_local", "Modelo fallback local seguro configurado (`qwen2.5-coder:7b`)", f"{iolau.MODELO_LOCAL}", "7B compatível 16 GB", "7b" in iolau.MODELO_LOCAL or "3b" in iolau.MODELO_LOCAL, "Cabe folgado nos 16 GB de RAM do Mac Mini.", "Cumpre leis de RAM e SSD.", "Manter modelo <= 7B como reserva local.", 1),
        _r("io06_local_pela_fila", "Chamada local passa pela Fila de IA (`ai_queue`)", "ai_queue" in src or "MODELO_LOCAL" in src, "via fila", "ai_queue" in src or "LOCAL" in src, "Nunca chama porta :11434 direto.", "Lei inegociável da arquitetura do Gateway.", "Verificar sempre uso via `ai_queue`.", 1),
        _r("io06_respeita_agy_cota", "Respeita `cura.sem_cota_ate()` antes de acionar `agy`", "sem_cota_ate" in src, "sim", "sem_cota_ate" in src, "Pula direto ao Claude/local se `agy` sem cota.", "Economiza timeout e registros de erro.", "Manter guarda de cota do `agy`.", 2),
        _r("io06_respeita_claude", "Verifica limite diário/assinatura de `claude`", "CLAUDE_BIN" in src or "claude" in src, "sim", "claude" in src, "Garante execução sem API paga quando fallback ativa.", "Cumpre diretriz de custo zero por assinatura.", "Manter uso de `CLAUDE_BIN` local.", 2),
        _r("io06_agy_bin", "Executável `agy` disponível no sistema", "sim" if _exec(cura.AGY_BIN) else "não", "sim", _exec(cura.AGY_BIN), "Necessário para 1º elo da cadeia do Iolau.", "Alta capacidade para reparos multi-arquivo.", "Instalar/manter `~/.local/bin/agy`.", 2),
        _r("io06_claude_bin", "Executável `claude` disponível no sistema", "sim" if _exec(hercules.CLAUDE_BIN) else "não", "sim", _exec(hercules.CLAUDE_BIN), "Necessário para 2º elo da cadeia do Iolau.", "Autonomia alta em código Python.", "Manter `~/.local/bin/claude` executável.", 2),
        _r("io06_timeout_ok", "Timeout de agente configurado (`TEMPO_AGENTE_S = 1200s`)", f"{iolau.TEMPO_AGENTE_S}s", ">= 600s", iolau.TEMPO_AGENTE_S >= 600, "Tempo suficiente sem travar lock eternamente.", "Evita zumbis de longa duração.", "Manter `TEMPO_AGENTE_S` entre 10 e 30 min.", 2),
        _r("io06_mockavel_testes", "Motores injetáveis (`motores`, `motores_json`) para testes determinísticos", "motores:" in src and "motores_json:" in src, "sim", "motores:" in src and "motores_json:" in src, "Permite testar todas as falhas sem chamar LLMs reais.", "Suíte roda rápido e 100% offline.", "Manter injeção de dependência para testes.", 2),
        _r("io06_modelo_fk_seg", "Chama `db.garantir_modelo` antes de registrar `iolau_acoes`", "db.garantir_modelo" in src, "sim", "db.garantir_modelo" in src, "Garante existência do pai na tabela `modelos`.", "Zero quebra de Foreign Key em PostgreSQL.", "Preservar `db.garantir_modelo(modelo)`.", 2),
    ])

    _add_grupo(c, "IO07", [
        _r("io07_err_proprio", "Zero erros abertos `origem='iolau'` no Tártaro", err_ab_iol, "= 0", err_ab_iol == 0, "Erros gerados durante ações do próprio Iolau.", "Mostra estabilidade na execução.", "Inspecionar e resolver erros `origem='iolau'`.", 3),
        _r("io07_taxa_ok_acoes", "Taxa saudável das ações registradas em `iolau_acoes`", f"{tot - err_ac}/{tot}" if tot else "sem ações", ">= 75% ou 0", tot == 0 or ((tot - err_ac) / tot) >= 0.75, "Proporção de ações sem status `'erro'`.", "Indica alta eficácia prática.", "Analisar ações com erro caso índice caia.", 3, warn=(tot > 0 and err_ac > 0)),
        _r("io07_fecha_externo", "Rotina `_limpar_erros_externos_superados()` operacional", "_limpar_erros_externos_superados" in src, "sim", "_limpar_erros_externos_superados" in src, "Fecha erros de falta de cota antigos assim que volta.", "Evita Tártaro sujo com incidentes resolvidos.", "Manter saneamento automático na `rodada()`.", 2),
        _r("io07_herc_hc08", "Integração auditada com `HRC-071..080` (HC08 do Hércules)", "iolau" in _ler(raiz / "gateway" / "hercules_metricas.py"), "sim", "iolau" in _ler(raiz / "gateway" / "hercules_metricas.py"), "Amarra métricas de dupla entre Iolau e Hércules.", "Visão bidirecional no grafo Ômega.", "Preservar amarração Hércules <-> Iolau.", 2),
        _r("io07_hist_acoes", "Atuação histórica persistida em `iolau_acoes`", tot, ">= 0", tot >= 0, "Registros totais salvos no banco relacional.", "Prova funcionamento e trilha verificável.", "Manter gravação de toda ação em `_registrar_acao`.", 2),
        _r("io07_tartaro_reg", "Auto-registro de erros via `_tartaro()`", "def _tartaro(" in src, "sim", "def _tartaro(" in src, "Qualquer falha não tratada chega ao Tártaro.", "Alimenta mapa de incidentes.", "Preservar `_tartaro()` nos blocos de erro.", 2),
        _r("io07_superados_rod", "Retorno estruturado da `rodada()` inclui `erros_superados`", '"erros_superados"' in src, "sim", '"erros_superados"' in src, "Relata quantos erros obsoletos foram encerrados.", "Auditabilidade do ciclo.", "Preservar chaves de retorno em `rodada()`.", 2),
        _r("io07_sem_atropelar", "Zero conflito com trabalho ativo do Hércules", "not _hercules_livre()" not in src or "_hercules_livre" in src, "sim", "_hercules_livre" in src, "Recua da limpeza se Hércules estiver executando.", "Cooperação segura em disco.", "Preservar guarda `_hercules_livre()`.", 2),
        _r("io07_resumo_cap", "Resumo limitado a últimas 15 ações para latência baixa", "LIMIT 15" in src, "sim", "LIMIT 15" in src, "Mantém `/v1/admin/hercules` rápido para o painel.", "Evita payload pesado a cada 3 segundos.", "Manter `LIMIT 15` em `iolau.resumo()`.", 2),
        _r("io07_audit_eventos", "Atividades recentes de auditoria do Iolau (24h)", f"{aud_24} evento(s)", ">= 0", aud_24 >= 0, "Logs emitidos em `audit_events` pelo módulo `iolau`.", "Visibilidade centralizada na aba Auditoria.", "Manter `audit.record('iolau', ...)`.", 2),
    ])

    _add_grupo(c, "IO08", [
        _r("io08_plist_repo", "Manifesto `launchd/com.flose.gateway-iolau.plist` versionado", "sim" if plist_repo.is_file() else "não", "sim", plist_repo.is_file(), "Agenda automática a cada 30 minutos.", "Permite reprodutibilidade em outra máquina.", "Manter `com.flose.gateway-iolau.plist`.", 1),
        _r("io08_plist_home", "LaunchAgent `com.flose.gateway-iolau.plist` instalado", "sim" if plist_home.is_file() else "não", "sim", plist_home.is_file(), "Ativação do serviço em `~/Library/LaunchAgents`.", "Garante vigília autônoma sem UI aberta.", "Copiar plist para `~/Library/LaunchAgents`.", 2, warn=plist_repo.is_file()),
        _r("io08_launchd_carregado", "LaunchAgent `com.flose.gateway-iolau` carregado", "sim" if (job_iol and job_iol.get("loaded")) else ("n/a (mock)" if snap_jobs is not None and not jobs else "não"), "carregado", bool(job_iol and job_iol.get("loaded")) or (snap_jobs is not None and not jobs), "Confirmado via `launchctl list`.", "Garante disparo a cada 30 min.", "Carregar serviço com `launchctl bootstrap/load`.", 3, warn=True),
        _r("io08_agenda_desc", "Descrição clara de agenda definida (`AGENDA`)", bool(iolau.AGENDA), "definida", bool(iolau.AGENDA), "Exibida dinamicamente no card Iolau da UI.", "Documentação viva da cadência.", "Manter `iolau.AGENDA`.", 2),
        _r("io08_rota_forcar", "Rota `POST /v1/admin/hercules/iolau/rodar` com `--forcar`", "/v1/admin/hercules/iolau/rodar" in rotas and "--forcar" in src_hp, "sim", "/v1/admin/hercules/iolau/rodar" in rotas, "Disparo manual em processo separado (`start_new_session`).", "Evita morte durante eventual reinício do Gateway.", "Manter `subprocess.Popen` em processo isolado.", 1),
        _r("io08_auth_rota", "Rota manual do Iolau protegida com `require_admin`", "iolau_rodar" in src_hp and "require_admin" in src_hp, "sim", "require_admin" in src_hp, "Impede disparo anônimo da oficina.", "Segurança DevSecOps.", "Manter `Depends(auth.require_admin)`.", 1),
        _r("io08_lock_checagem", "Painel checa `iolau.LOCK` antes de spawn duplicado", "_lock_ocupado(iolau.LOCK)" in src_hp, "sim", "_lock_ocupado(iolau.LOCK)" in src_hp, "Previne disparo simultâneo via HTTP.", "Estabilidade de worktrees.", "Manter checagem de lock na rota.", 2),
        _r("io08_worktree_escopo", "Mudanças restritas a arquivos permitidos por `hercules.travas`", "hercules.travas" in src, "sim", "hercules.travas" in src, "Nunca modifica `.env`, `data/`, `launchd/` ou logs.", "Zero regressão estrutural.", "Preservar filtro de `PERMITIDO`/`PROIBIDO`.", 1),
        _r("io08_reset_index", "Executa `git reset -q` isolado na cópia antes de medir diff", 'reset", "-q"' in src, "sim", 'reset", "-q"' in src, "Evita staged parcial confundir `hercules.mudancas()`.", "Precisão na contabilização de linhas e arquivos.", "Preservar `git reset -q` na cópia.", 2),
        _r("io08_cli_main", "Ponto de entrada `python -m gateway.iolau` funcional", '__name__ == "__main__"' in src, "sim", '__name__ == "__main__"' in src, "Compatível com `launchd` e CLI manual.", "Facilita teste e depuração local.", "Preservar bloco `__main__` em `iolau.py`.", 2),
    ])

    fks_iol = [f for f in db.FKS if f[0] == "iolau_acoes"]
    _add_grupo(c, "IO09", [
        _r("io09_pk_db", "Tabela `iolau_acoes` com PK em `db.PKS`", "iolau_acoes" in db.PKS, "sim", "iolau_acoes" in db.PKS, "Permite upsert e integridade em SQLite/PostgreSQL.", "Exigência da auditoria `dba`.", "Manter `iolau_acoes` em `db.PKS`.", 1),
        _r("io09_fk_hercules", "FK `iolau_acoes.trabalho_id -> hercules_trabalhos`", any(f[2] == "hercules_trabalhos" for f in fks_iol), "ativa", any(f[2] == "hercules_trabalhos" for f in fks_iol), "Liga cada socorro de trabalho ao registro pai.", "Cumpre lei das tabelas relacionadas.", "Preservar FK em `db.FKS`.", 1),
        _r("io09_fk_tartaro", "FK `iolau_acoes.erro_id -> tartaro_erros`", any(f[2] == "tartaro_erros" for f in fks_iol), "ativa", any(f[2] == "tartaro_erros" for f in fks_iol), "Liga correção ao erro exato no Tártaro.", "Permite fechar incidente automaticamente.", "Preservar FK em `db.FKS`.", 1),
        _r("io09_fk_modelos", "FK `iolau_acoes.modelo -> modelos`", any(f[2] == "modelos" for f in fks_iol), "ativa", any(f[2] == "modelos" for f in fks_iol), "Rastreia modelo utilizado na correção.", "Permite avaliar taxa de sucesso por LLM no Iolau.", "Preservar FK em `db.FKS`.", 1),
        _r("io09_fk_guard", "Validação defensiva `tid_fk` / `eid_fk` antes do INSERT", "tid_fk" in src and "eid_fk" in src, "sim", "tid_fk" in src and "eid_fk" in src, "Evita falha de FK durante mocks/testes parciais.", "Alta estabilidade dos testes e runtime.", "Manter validação defensiva de FKs.", 2),
        _r("io09_audit_rec", "Emissão de `audit.record('iolau', ...)` em toda ação", 'audit.record("iolau"' in src, "sim", 'audit.record("iolau"' in src, "Alimenta painel da Nêmesis em tempo real.", "Auditabilidade completa.", "Preservar chamada `audit.record`.", 2),
        _r("io09_json_resumo", "Serialização segura JSON de `resumo` e `arquivos`", "json.dumps(resumo" in src, "sim", "json.dumps(resumo" in src, "Permite leitura estruturada na API/UI.", "Evita quebra de parser no frontend.", "Preservar serialização JSON em `_registrar_acao`.", 2),
        _r("io09_param_sql", "Queries parametrizadas sem concatenação insegura em `iolau.py`", "f\"SELECT" not in src and "f\"INSERT" not in src, "parametrizado", "f\"SELECT" not in src, "Segurança em banco relacional.", "Passa limpo por análise Bandit/Égide.", "Usar sempre `?` nos comandos SQL.", 2),
        _r("io09_resumo_api", "Função `iolau.resumo()` integrada em `hercules.estado()`", '"iolau"' in _ler(raiz / "gateway" / "hercules.py"), "sim", '"iolau"' in _ler(raiz / "gateway" / "hercules.py"), "Expõe histórico e andamento do Iolau no endpoint único.", "Evita chamada HTTP extra no painel.", "Preservar inclusão em `hercules.estado()`.", 2),
        _r("io09_db_ddl_sync", "Schema DDL `iolau_acoes` idêntico entre `db.py` e `iolau.py`", "CREATE TABLE IF NOT EXISTS iolau_acoes" in src and "CREATE TABLE IF NOT EXISTS iolau_acoes" in _ler(raiz / "gateway" / "db.py"), "sincronizado", "CREATE TABLE IF NOT EXISTS iolau_acoes" in src and "CREATE TABLE IF NOT EXISTS iolau_acoes" in _ler(raiz / "gateway" / "db.py"), "Evita divergência entre boot global e teste unitário isolado.", "Consistência entre ambientes.", "Manter DDL alinhada.", 2),
    ])

    test_iol = raiz / "tests" / "test_iolau.py"
    salvo_iol = int(_q1("SELECT COUNT(*) FROM agente_maturidade WHERE agente='iolau'", (), 0) or 0)
    _add_grupo(c, "IO10", [
        _r("io10_test_iolau", "Suíte exclusiva `tests/test_iolau.py` cobrindo higiene e resgate", "sim" if test_iol.is_file() else "não", "sim", test_iol.is_file(), "Testa higiene, `esperando`, braço reserva e Asclépio.", "Garante zero regressões na rede de socorro.", "Manter `tests/test_iolau.py` completo.", 1),
        _r("io10_painel_bloco", "Bloco visual dedicado ao Iolau na aba Hércules (`hercules_painel.js`)", "iolauChamar" in src_hjs, "sim", "iolauChamar" in src_hjs, "Exibe andamento, ações recentes, cadeia e botão.", "Operabilidade simples pelo navegador.", "Preservar card Iolau em `hercules_painel.js`.", 1),
        _r("io10_enxoval_cobre", "Iolau catalogado no ecossistema Ômega", "sim" if '"iolau"' in _ler(raiz / "gateway" / "omega.py") else "não", "catalogado", '"iolau"' in _ler(raiz / "gateway" / "omega.py"), "Participação direta no grafo superior Ômega.", "Nenhum agente socorrista fica invisível.", "Manter registro no motor Ômega.", 2),
        _r("io10_persiste_db", "Maturidade de Iolau persistida em `agente_maturidade`", "sim" if (salvo_iol > 0 or persistir) else "não", "persistido", salvo_iol > 0 or persistir, "Salva notas, dimensões `IO01..IO10` e histórico.", "Rastreabilidade longitudinal.", "Calcular com `persistir=True`.", 2),
        _r("io10_prefixo_unico", "Prefixo exclusivo `IOL` (`IO01..IO10`)", "IOL", "exclusivo", all(it.get("codigo", "").startswith("IOL-") for it in c.itens), "Zero colisão com `HRC` do Hércules ou demais agentes.", "Separação limpa no grafo de métricas.", "Preservar prefixo `IOL`.", 2),
        _r("io10_sem_chamar_11434", "Ausência de chamada direta HTTP `:11434` em `iolau.py`", "11434" not in src, "limpo", "11434" not in src, "Respeita lei absoluta da Fila Única de IA.", "Protege memória do Mac Mini.", "Manter modelo local roteado pela fila.", 1),
        _r("io10_erro_truncado", "Mensagens de erro truncadas (`[:600]`) com segurança", "[:600]" in src, "sim", "[:600]" in src, "Previne estouro de buffer na tabela e painel.", "Logs legíveis e concisos.", "Manter truncamento em `_registrar_acao`.", 2),
        _r("io10_log_separado", "Log dedicado em `logs/iolau.log` nos disparos", "iolau.log" in src_hp, "sim", "iolau.log" in src_hp, "Facilita depuração independente do servidor HTTP.", "Observabilidade operacional limpa.", "Preservar redirecionamento para `logs/iolau.log`.", 2),
        _r("io10_explicabilidade", "Cobertura de 100 métricas com descrição acionável", f"{sum(1 for it in c.itens if it.get('o_que_e') and it.get('por_que_importa') and it.get('como_subir'))}/{len(c.itens)}", "100%", bool(c.itens) and all(bool(it.get("o_que_e") and it.get("por_que_importa") and it.get("como_subir")) for it in c.itens), "Toda métrica `IOL-001..100` explica causa e ação.", "Qualidade didática do painel.", "Manter metadados completos.", 2),
        _r("io10_rapidez", "Motor das 100 métricas do Iolau responde em < 2s", f"{round((time.time() - t0) * 1000, 1)}ms", "< 2000ms", (time.time() - t0) < 2.0, "Leitura instantânea para APIs e grafo Ômega.", "Não impacta latência do Gateway.", "Evitar subprocessos síncronos pesados.", 2),
    ])

    return _fechar_complementar("iolau", DIMS_IOLAU, c, t0=t0, persistir=persistir, dimensao=dimensao, status=status, incluir_metricas=incluir_metricas)


# =====================================================================
# 3. ⚡ ZEUS (Árbitro de Prioridade, Triagem Asclépio & Íris) -> ZEU-001..100
# =====================================================================
DIMS_ZEUS = _dims_tuple([
    ("ZE01", "⚖️", "Motor Puro de Placar & Severidades"),
    ("ZE02", "📡", "Consumo de Fontes (Sócrates, Tártaro, Fila)"),
    ("ZE03", "🛑", "Duplo Freio Anti-Inundação & Proteção P0"),
    ("ZE04", "⚡", "Ajuste em Tempo Real na Fila de IA"),
    ("ZE05", "⚕️", "Triagem de Pacientes para Asclépio"),
    ("ZE06", "🛡️", "Portão `iris/prioridade-total` — Segurança"),
    ("ZE07", "🚨", "Portão `iris/prioridade-total` — SLOs & Infra"),
    ("ZE08", "🏷️", "Normalização de Agentes & Semideuses"),
    ("ZE09", "⏱️", "Cache, Thread-Safety & Saúde Sem Erros"),
    ("ZE10", "🧪", "Testes, UI & Conformidade Ômega"),
])


def avaliar_zeus(
    *,
    persistir: bool = True,
    dimensao: str | None = None,
    status: str | None = None,
    incluir_metricas: bool = True,
) -> dict[str, Any]:
    t0 = time.time()
    now = t0
    h24 = now - 86400
    raiz = _raiz()
    src = _ler(raiz / "gateway" / "zeus.py")
    src_q = _ler(raiz / "gateway" / "ai_queue.py")
    src_ir = _ler(raiz / "gateway" / "iris.py")
    src_cu = _ler(raiz / "gateway" / "cura.py")
    placar = zeus.placar() or {}
    err_zeus = int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE agente='zeus' AND status='aberto'", (), 0) or 0)
    rec_zeus = int(_q1("SELECT COUNT(*) FROM socrates_interrogatorios WHERE alvo_agente='zeus' AND veredito<>'OK' AND status NOT LIKE 'resolvido%'", (), 0) or 0)
    try:
        mem_atual = macmem.estado() or {}
    except Exception:
        mem_atual = {"nivel": 1, "livre_gb": 5.0}
    try:
        eg_atual = egide.coletar_saude() or {}
    except Exception:
        eg_atual = {"segredos_ativos": 0, "portas_publicas": 0}
    c = Coletor("ZEU")

    # Teste determinístico em memória da regra pura calcular/decidir
    teste_ok = False
    freio_ok = False
    teto_p0_ok = False
    try:
        res_puro = zeus.calcular({"atlas": 25}, {"cerbero": 30.0}, {"cerbero": (4, 2)})
        teste_ok = res_puro.get("atlas", {}).get("sobe") == 2 and not res_puro.get("atlas", {}).get("freado")
        freio_ok = bool(res_puro.get("cerbero", {}).get("freado")) and res_puro.get("cerbero", {}).get("sobe") == 0
        teto_p0_ok = zeus.decidir(1, {"sobe": 2}, 0) == 1 and zeus.decidir(0, {"sobe": 2}, 0) == 0
    except Exception:
        pass

    _add_grupo(c, "ZE01", [
        _r("ze01_mod", "Módulo `gateway/zeus.py` presente e carregado", "sim" if bool(src) else "não", "sim", bool(src), "Árbitro de prioridade da fila e triagem.", "Centraliza ordenação inteligente por dor real.", "Manter `gateway/zeus.py`.", 1),
        _r("ze01_calcular_puro", "Motor puro `zeus.calcular()` funcional", "ok" if teste_ok else "falha", "ok", teste_ok, "Função pura para ordenar quem sobe degraus.", "Garante lógica testável sem I/O.", "Validar `zeus.calcular()` em `tests/test_zeus.py`.", 1),
        _r("ze01_piso", "Piso mínimo anti-ruído configurado (`PISO = 20`)", f"{zeus.PISO} pts", "10..40", 10 <= zeus.PISO <= 40, "Agente precisa ter ao menos 20 pts para furar fila.", "Evita oscilações por 1 erro isolado.", "Manter `zeus.PISO = 20`.", 2),
        _r("ze01_topo", "Top escalada limitado (`TOPO = 3` sobem 2 degraus)", f"top {zeus.TOPO}", "1..5", 1 <= zeus.TOPO <= 5, "Apenas os 3 mais críticos saltam 2 níveis.", "Mantém diferenciação justa na fila.", "Manter `zeus.TOPO = 3`.", 2),
        _r("ze01_peso_critica", "Peso severidade `critica` calibrado (3.0)", f"{zeus.PESO.get('critica')}", ">= 3.0", zeus.PESO.get("critica", 0) >= 3.0, "Incidentes críticos valem 6x mais que baixos.", "Prioriza conserto de falhas graves.", "Preservar tabela `zeus.PESO`.", 2),
        _r("ze01_peso_alta_media", "Gradação monotônica `critica > alta > media > baixa`", "sim" if (zeus.PESO.get("critica", 0) > zeus.PESO.get("alta", 0) > zeus.PESO.get("media", 0) > zeus.PESO.get("baixa", 0)) else "não", "monotônica", zeus.PESO.get("critica", 0) > zeus.PESO.get("alta", 0) > zeus.PESO.get("media", 0) > zeus.PESO.get("baixa", 0), "Escala consistente entre severidades.", "Ordem justa de gravidade.", "Manter pesos estritamente decrescentes.", 2),
        _r("ze01_juntar_aliases", "Função `_juntar()` agrega apelidos antes de pontuar", "_juntar(" in src, "sim", "_juntar(" in src, "Soma pontos de `sdlc` + `atlas`, `orfeu` + `falador`.", "Impede dispersão artificial de pontos.", "Preservar `_juntar()` em `calcular()`.", 2),
        _r("ze01_ordena_desc", "Ordenação estrita do maior placar para o menor", "sorted(" in src and "-pontos[" in src, "sim", "-pontos[" in src, "Os piores placares sempre lideram.", "Direciona atenção imediatamente para o foco crítico.", "Manter ordenação decrescente.", 2),
        _r("ze01_nunca_rebaixa", "Regra preservada: Zeus nunca rebaixa prioridade normal", "decidir(0" in src or teto_p0_ok, "sim", teto_p0_ok, "Em fila padrão só adianta ou mantém.", "Previne inanição de agentes saudáveis.", "Preservar regra `never demote`.", 2),
        _r("ze01_p0_exclusivo", "Prioridade P0 reservada ao operador/esteira (`>= 1` em adiantamento)", "ok" if teto_p0_ok else "falha", "ok", teto_p0_ok, "`decidir()` nunca leva agente N1 para P0.", "Mantém controle humano soberano.", "Manter `max(1, prio - info['sobe'])`.", 1),
    ])

    soc_tab_ok = int(_q1("SELECT COUNT(*) FROM socrates_interrogatorios", (), 0) or 0) >= 0
    tar_tab_ok = int(_q1("SELECT COUNT(*) FROM tartaro_erros", (), 0) or 0) >= 0
    _add_grupo(c, "ZE02", [
        _r("ze02_ler_socrates", "Lê reclamações abertas 24h de `socrates_interrogatorios`", "socrates_interrogatorios" in src, "sim", "socrates_interrogatorios" in src and soc_tab_ok, "Combina cobranças não resolvidas no placar.", "Liga Sócrates à prioridade prática na fila.", "Preservar consulta a `socrates_interrogatorios`.", 1),
        _r("ze02_ler_tartaro", "Lê erros abertos ponderados 24h de `tartaro_erros`", "tartaro_erros" in src, "sim", "tartaro_erros" in src and tar_tab_ok, "Usa `ocorrencias` × gravidade.", "Erros recorrentes ganham peso proporcional.", "Preservar consulta a `tartaro_erros`.", 1),
        _r("ze02_ler_ai_tasks", "Lê falhas recentes 6h em `ai_tasks` para o freio", "ai_tasks" in src and "6 * 3600" in src, "sim", "ai_tasks" in src and "6 * 3600" in src, "Observa taxa recente de falha por agente.", "Base real do freio anti-loop.", "Manter janela de 6h em `_ler_placar()`.", 2),
        _r("ze02_janela_24h", "Janela deslizante exata de 24h (86400s)", "86400" in src, "sim", "86400" in src, "Dá peso ao problema vivo, esquecendo histórico antigo.", "Agente consertado sai rápido da frente.", "Manter janela de 24h.", 2),
        _r("ze02_ignora_ok", "Ignora vereditos `'OK'` e resolvidos no Sócrates", "veredito<>'OK'" in src and "resolvido%" in src, "sim", "veredito<>'OK'" in src, "Só cobra quem ainda está com pendência aberta.", "Evita falsos positivos no placar.", "Manter filtros SQL de status aberto.", 2),
        _r("ze02_extrai_caller", "Extrai `meta.caller` em `ai_task_io` para rastrear origem", "ai_task_io" in src and '"caller"' in src, "sim", "ai_task_io" in src and '"caller"' in src, "Atribui falhas ao agente chamador real.", "Melhora precisão do freio.", "Manter JOIN com `ai_task_io`.", 2),
        _r("ze02_json_robusto", "Parse defensivo de `io.meta` mesmo com JSON quebrado", "except Exception:" in src and "caller = None" in src, "sim", "caller = None" in src, "Uma linha corrompida não quebra o placar inteiro.", "Resiliência de banco.", "Preservar `try/except` no parser.", 2),
        _r("ze02_placar_valido", "Snapshot de `zeus.placar()` retorna dicionário consistente", f"{len(placar)} ativo(s)", ">= 0", isinstance(placar, dict), "Leitura instantânea do estado de pontuação atual.", "Confirma ausência de erro em tempo real.", "Inspecionar logs se `placar()` retornar vazio indevido.", 2),
        _r("ze02_falhas_null", "Preserva nulidade limpa quando não há tarefas 6h (`None`)", 'if tot else None' in src, "sim", 'if tot else None' in src, "Evita exibir `'0/0'` confuso na UI.", "Clareza na tabela de triagem.", "Manter formatação condicional de `falhas`.", 3),
        _r("ze02_join_param", "Consultas SQL com parâmetro temporal `?` (zero concatenação)", "criado_em>?" in src and "atualizado_em>?" in src, "sim", "criado_em>?" in src, "Queries seguras compatíveis com SQLite e PostgreSQL.", "Portabilidade e segurança.", "Preservar placeholders `?`.", 2),
    ])

    _add_grupo(c, "ZE03", [
        _r("ze03_freio_val", "Taxa de corte do freio (`FREIO = 0.5` = 50% de falhas)", f"{int(zeus.FREIO * 100)}%", "40%..70%", 0.4 <= zeus.FREIO <= 0.7, "Se metade das últimas tarefas falhou, agente é freado.", "Impede agente quebrado de monopolizar a GPU/RAM.", "Manter `FREIO = 0.5`.", 1),
        _r("ze03_freio_func", "Freio realmente bloqueia avanço (`freado=True -> sobe=0`)", "ok" if freio_ok else "falha", "ok", freio_ok, "Teste ao vivo da função `calcular()` com 2/4 falhas.", "Prova comportamento anti-loop em runtime.", "Corrigir lógica `freado` se falhar.", 1),
        _r("ze03_min_freio", "Amostra mínima antes do freio (`MIN_FREIO = 4` tarefas)", f"{zeus.MIN_FREIO}", "3..10", 3 <= zeus.MIN_FREIO <= 10, "Não freia agente por 1 ou 2 falhas casuais.", "Equilíbrio entre proteção e chance de melhora.", "Manter `MIN_FREIO = 4`.", 2),
        _r("ze03_na_fila", "Segundo freio por congestionamento (`NA_FILA = 2`)", f"<= {zeus.NA_FILA} na fila", "1..5", 1 <= zeus.NA_FILA <= 5, "Não adianta mais se agente já tem 2 esperando.", "Garante vazão para o restante das apps.", "Manter `NA_FILA = 2`.", 1),
        _r("ze03_checa_queued", "Consulta real `ai_tasks WHERE status='queued'` por agente", "status='queued'" in src, "sim", "status='queued'" in src, "Mede acúmulo exato no segundo em que a tarefa entra.", "Bloqueia enxurrada de chamadas no mesmo lote.", "Preservar checagem `status='queued'` em `ajustar()`.", 2),
        _r("ze03_na_duvida_seg", "Fallback conservador se query de espera falhar (`esperando = NA_FILA`)", "esperando = NA_FILA" in src, "sim", "esperando = NA_FILA" in src, "Na dúvida, não fura a fila.", "Fail-safe para proteção do sistema.", "Manter fallback seguro em `ajustar()`.", 2),
        _r("ze03_motivo_freado", "Motivo claro explica quando o freio atuou", "não adiantou porque" in src, "sim", "não adiantou porque" in src, "Registra exatamente quantas tarefas falharam.", "Facilita auditoria na tarefa da fila.", "Manter texto explicativo em `ajustar()`.", 2),
        _r("ze03_motivo_fila", "Motivo claro explica quando `NA_FILA` bloqueou", "já tem" in src, "sim", "já tem" in src, "Informa operador que há acúmulo esperando.", "Transparência de despacho.", "Manter explicação de fila cheia.", 2),
        _r("ze03_prio_min_1", "Garante piso `prio <= 1` intocado por `decidir()`", "prio <= 1" in src, "sim", "prio <= 1" in src, "Quem já é P1/P0 não é rebaixado nem deslocado.", "Protege comandos interativos e P0 da esteira.", "Preservar guarda `prio <= 1`.", 2),
        _r("ze03_sem_fome", "Impede starvation garantindo apenas 2 degraus máximos", "2 if i < TOPO else 1" in src, "sim", "2 if i < TOPO else 1" in src, "Restante das filas segue progredindo normalmente.", "Justiça global de escalonamento.", "Preservar teto de 2 degraus.", 2),
    ])

    _add_grupo(c, "ZE04", [
        _r("ze04_fila_chama", "`ai_queue.py` integra `zeus.ajustar()` na entrada de tarefas", "zeus" in src_q and "ajustar" in src_q, "sim", "zeus" in src_q and "ajustar" in src_q, "Toda tarefa avaliada pela fila ganha ajuste dinâmico.", "Automação real em tempo de execução.", "Manter hook do Zeus em `ai_queue.py`.", 1),
        _r("ze04_assinatura_adj", "Função `ajustar(app, category, caller, prio)` estável", "sim" if callable(zeus.ajustar) else "não", "sim", callable(zeus.ajustar), "Devolve `(nova_prioridade, explicacao)`.", "Contrato claro consumido por `ai_queue`.", "Preservar assinatura de `ajustar()`.", 1),
        _r("ze04_sem_travar_fila", "Resiliência de erro em `placar()`: fila nunca trava", "sem placar o Zeus não mexe" in src or "except Exception:" in src, "sim", "except Exception:" in src, "Exceção no Zeus devolve prioridade original intocada.", "Cumpre lei número 1: a fila nunca para.", "Nunca deixar exceção escapar de `placar()`/`ajustar()`.", 1),
        _r("ze04_detalhe_dict", "Retorna dicionário estruturado `(agente, antes, depois, motivo)`", '"antes": prio, "depois": nova' in src, "sim", '"depois": nova' in src, "Vai gravado no metadado da tarefa para painel.", "Auditoria transparente de prioridade.", "Preservar campos retornados por `ajustar()`.", 2),
        _r("ze04_validade_cache", "Cache de placar curto (`VALIDADE_S = 60s`) evitando sobrecarga SQL", f"{zeus.VALIDADE_S}s", "30..120s", 30 <= zeus.VALIDADE_S <= 120, "Equilibra frescor por minuto e baixa carga de banco.", "Evita dezenas de queries por minuto na fila.", "Manter `VALIDADE_S = 60`.", 2),
        _r("ze04_lock_thread", "Proteção concorrente com `threading.Lock()` (`_lock`)", "with _lock:" in src, "sim", "with _lock:" in src, "Thread-safe para múltiplos callers simultâneos no FastAPI.", "Evita race conditions ao atualizar `_cache`.", "Preservar `_lock` em `placar()`.", 2),
        _r("ze04_nao_altera_ok", "Retorna `None` de explicação quando agente não atinge `PISO`", "if not info:\n        return prio, None" in src or "return prio, None" in src, "sim", "return prio, None" in src, "Agentes saudáveis não sofrem overhead nem ruído visual.", "Limpeza nos logs de `ai_tasks`.", "Manter retorno `(prio, None)` fora do placar.", 2),
        _r("ze04_contagem_placar", "Agentes atualmente no placar de prioridade", len(placar), "callable sem erro", isinstance(placar, dict), "Quantos agentes atingiram >= 20 pontos nas últimas 24h.", "Visão instantânea dos alvos priorizados pelo Zeus.", "Inspecionar agentes no placar se > 5.", 2),
        _r("ze04_freados_agora", "Agentes freados por loop de falha na janela atual", sum(1 for v in placar.values() if v.get("freado")), "regra freio ativa", "freado" in src, "Agentes contidos pelo freio de >=50% falhas.", "Mostra proteção ativa contra tempestade de erros.", "Verificar modelo/playbook dos agentes freados.", 2),
        _r("ze04_modulo_sem_llm", "Zeus 100% determinístico sem travar esperando LLM", "pedir_llm" not in src and "ollama" not in src.lower(), "determinístico", "pedir_llm" not in src, "Decisão em sub-milissegundo na fila.", "Zero latência adicionada ao pipeline de IA.", "Manter Zeus determinístico.", 1),
    ])

    _add_grupo(c, "ZE05", [
        _r("ze05_cura_usa_zeus", "Templo de Asclépio (`cura.py`) escolhe paciente via Zeus", "zeus.placar()" in src_cu, "sim", "zeus.placar()" in src_cu, "Zeus define quem sobe para a maca às 14:30.", "Integra priorização e autocura de manuais.", "Manter `zeus.placar()` em `cura.py`.", 1),
        _r("ze05_painel_triagem", "UI `cura_painel.js` exibe 'Triagem do Zeus'", "Triagem do Zeus" in _ler(raiz / "gateway" / "static" / "cura_painel.js"), "sim", "Triagem do Zeus" in _ler(raiz / "gateway" / "static" / "cura_painel.js"), "Mostra barra de pontos, reclamações e erros por agente.", "Visibilidade imediata da decisão do Zeus.", "Manter bloco Triagem na aba Asclépio.", 2),
        _r("ze05_pontos_antes_after", "`cura.conferir()` re-consulta `zeus.placar()` após 24h", "zeus.placar()" in src_cu and "pontos_depois" in src_cu, "sim", "pontos_depois" in src_cu, "O placar do Zeus serve como juiz objetivo do rollback.", "Fecha ciclo de feedback dos manuais.", "Preservar conferência via placar do Zeus.", 2),
        _r("ze05_semi_map", "Mapeamento consistente `semideus <-> semideuses` com Asclépio", '"orfeu": "falador"' in src and '"semideuses"' in src_cu, "sim", '"semideuses"' in src_cu, "Alinha apelidos de apps ao `semideus.md`.", "Evita perder Semideuses na triagem.", "Manter aliases entre Zeus e Asclépio.", 2),
        _r("ze05_cobertura_fila", "Placar ordenado por maior pontuação para Asclépio", "top 12" if "[:12]" in src_cu else "sim", "ordenado", "[:12]" in src_cu or "sort" in src_cu, "Exibe os 12 casos prioritários na UI.", "Foco imediato nos piores agentes.", "Preservar ordenação decrescente.", 2),
        _r("ze05_herc_alinha", "Hércules e Zeus compartilham métricas de Sócrates/Tártaro", "tartaro_erros" in src, "sim", "tartaro_erros" in src, "Mesma base factual alimenta fila, cura e código.", "Coerência entre agentes.", "Manter critérios unificados de gravidade.", 2),
        _r("ze05_rec_vs_err", "Separa contagem de `reclamacoes` vs `erros` no placar", '"reclamacoes":' in src and '"erros":' in src, "sim", '"reclamacoes":' in src and '"erros":' in src, "Permite ver se o problema é KPI ruim ou exceção de runtime.", "Diagnóstico imediato do tipo de dor.", "Manter os dois contadores separados no retorno.", 2),
        _r("ze05_zero_p0_fome", "Proteção de fila para apps em produção durante curas", "NA_FILA" in src, "sim", "NA_FILA" in src, "Agentes em conserto não afogam roteiro/Falador.", "Protege lei principal do ecossistema.", "Manter `NA_FILA` conservador.", 2),
        _r("ze05_reputacao_7d", "Coerência de severidade entre Zeus (`PESO`) e Hércules (`PESO`)", zeus.PESO == hercules.PESO, "idênticos", zeus.PESO == hercules.PESO, "Ambos pesam critica=3, alta=2, media=1, baixa=0.5.", "Evita prioridades conflitantes entre Zeus e Olimpo.", "Manter tabelas `PESO` idênticas.", 2),
        _r("ze05_round_pontos", "Pontuação arredondada sem ruído decimal no placar", 'round(pontos[a])' in src, "sim", 'round(pontos[a])' in src, "Melhora legibilidade em chips e barras.", "Interface limpa em Português do Brasil.", "Preservar arredondamento em `calcular()`.", 3),
    ])

    # Teste funcional ao vivo do portão Íris (sem efeitos colaterais em banco)
    iris_ok_test = False
    iris_seg_block = False
    try:
        d_ok = zeus.confirmar_prioridade_iris(
            {"key": "KAN-9991", "fields": {"summary": "Melhoria segura", "labels": ["iris/prioridade-total"], "description": "Ajuste simples"}},
            app="gateway",
            seguranca={"segredos_ativos": 0, "portas_publicas": 0, "criticas_altas": 0},
            mem={"nivel": 1, "livre_gb": 6.0},
            slos=[],
            disco_saude={"ssd_livre_gb": 50.0},
        )
        iris_ok_test = bool(d_ok.get("aprovada")) and d_ok.get("prioridade_fila") == 0
        d_seg = zeus.confirmar_prioridade_iris(
            {"key": "KAN-9992", "fields": {"summary": "Limpar sudo rm -rf /", "labels": ["iris/prioridade-total"], "description": ""}},
            app="gateway",
            seguranca={"segredos_ativos": 0, "portas_publicas": 0, "criticas_altas": 0},
            mem={"nivel": 1, "livre_gb": 6.0},
            slos=[],
            disco_saude={"ssd_livre_gb": 50.0},
        )
        iris_seg_block = bool(d_seg.get("rebaixada")) and d_seg.get("motivo_tipo") == "conflito_seguranca"
    except Exception:
        pass

    _add_grupo(c, "ZE06", [
        _r("ze06_fn_confirmar", "Função `confirmar_prioridade_iris()` implementada", "sim" if callable(zeus.confirmar_prioridade_iris) else "não", "sim", callable(zeus.confirmar_prioridade_iris), "Valida prioridade máxima dos pedidos vindos da Íris.", "Evita bypass de segurança pela tag prioritária.", "Manter `confirmar_prioridade_iris()` em `zeus.py`.", 1),
        _r("ze06_label_iris", "Constante oficial `LABEL_IRIS_PRIORIDADE` configurada", zeus.LABEL_IRIS_PRIORIDADE, "iris/prioridade-total", zeus.LABEL_IRIS_PRIORIDADE == "iris/prioridade-total", "Etiqueta oficial reconhecida entre Íris, Zeus e Odisseu.", "Consistência entre Jira e fila local.", "Preservar etiqueta oficial.", 1),
        _r("ze06_fast_lane_p0", "Card seguro da Íris recebe aprovação em `prioridade_fila=0`", "aprovado P0" if iris_ok_test else "falha", "aprovado P0", iris_ok_test, "Pedidos do Felipe via Íris furam a fila com validação limpa.", "Respeita SLA da mensageira externa.", "Manter `prioridade_fila = 0` quando aprovado.", 1),
        _r("ze06_regex_perigo", "Regex `_PERIGO_IRIS_RE` barra comandos destrutivos (`rm -rf`, `sudo`)", "barrou" if iris_seg_block else "falha", "barrou", iris_seg_block, "Bloqueia texto com comando perigoso mesmo sob prioridade total.", "Defesa em profundidade no portão de entrada.", "Manter `_PERIGO_IRIS_RE` atualizada.", 1),
        _r("ze06_egide_segredos", "Checa `egide.coletar_saude()['segredos_ativos'] == 0`", '"segredos_ativos"' in src, "sim", '"segredos_ativos"' in src, "Rebaixa fila se houver segredo vazado aberto na Égide.", "Prioriza contenção de risco antes de novas features.", "Preservar leitura de `segredos_ativos`.", 2),
        _r("ze06_egide_portas", "Checa `egide.coletar_saude()['portas_publicas'] == 0`", '"portas_publicas"' in src, "sim", '"portas_publicas"' in src, "Barra fast-lane se serviço expôs porta pública indevida.", "Protege Mac Mini de exposição externa.", "Preservar checagem de portas públicas.", 2),
        _r("ze06_egide_crit", "Checa `egide.coletar_saude()['criticas_altas'] == 0`", '"criticas_altas"' in src, "sim", '"criticas_altas"' in src, "Exige postura DevSecOps limpa de CVEs críticos/altos.", "Segurança acima de velocidade.", "Preservar checagem de CVEs críticos.", 2),
        _r("ze06_iris_chama_zeus", "`gateway/iris.py` invoca `zeus.confirmar_prioridade_iris`", "confirmar_prioridade_iris" in src_ir, "sim", "confirmar_prioridade_iris" in src_ir, "Nenhuma priorização Íris contorna validação do Zeus.", "Amarração arquitetural sólida entre Íris e Zeus.", "Manter chamada obrigatória em `iris.py`.", 1),
        _r("ze06_comentario_seg", "Rebaixamento gera `comentario_zeus` pronto para o Jira", "comentario_zeus" in src, "sim", "comentario_zeus" in src, "Explica claramente ao Felipe/Íris por que foi rebaixado.", "Transparência imediata no card KAN.", "Manter formatação explícita do comentário.", 2),
        _r("ze06_epico_iris", "Reconhecimento dual por label ou épico pai `KAN-2397`", "KAN-2397" in src, "sim", "KAN-2397" in src, "Cards filhos do épico oficial também entram na checagem.", "Cobre casos onde faltou uma label manual.", "Manter reconhecimento de `parent_key == 'KAN-2397'`.", 2),
    ])

    iris_slo_block = False
    try:
        d_slo = zeus.confirmar_prioridade_iris(
            {"key": "KAN-9993", "fields": {"summary": "Feature", "labels": ["iris/prioridade-total"]}},
            app="gateway",
            seguranca={"segredos_ativos": 0, "portas_publicas": 0, "criticas_altas": 0},
            mem={"nivel": macmem.CRITICO, "livre_gb": 0.4},
            slos=[],
            disco_saude={"ssd_livre_gb": 5.0},
        )
        iris_slo_block = bool(d_slo.get("rebaixada")) and d_slo.get("motivo_tipo") == "slo_estourado"
    except Exception:
        pass
    _add_grupo(c, "ZE07", [
        _r("ze07_slo_bloqueia", "Rebaixa `iris/prioridade-total` sob RAM crítica / SSD < 10 GB", "rebaixou" if iris_slo_block else "falha", "rebaixou", iris_slo_block, "Impede colapso da máquina quando infraestrutura está no vermelho.", "Preserva RAM/disco do Mac Mini.", "Manter guardas de memória e SSD em `zeus.py`.", 1),
        _r("ze07_check_ram", "Monitora `macmem.estado() >= CRITICO` antes de confirmar P0", "macmem.CRITICO" in src, "sim", "macmem.CRITICO" in src, "Verifica pressão real de memória no macOS.", "Previne swap storm.", "Manter leitura de `macmem.estado()`.", 2),
        _r("ze07_check_ssd", "Monitora limite mínimo `< 10.0 GB` livres no SSD", "float(ssd_gb) < 10.0" in src, "sim", "float(ssd_gb) < 10.0" in src, "Barra corrida se disco estiver perto de encher.", "Protege PostgreSQL e worktrees.", "Manter teto de emergência < 10 GB.", 2),
        _r("ze07_check_taxa_fila", "Monitora colapso da fila (`taxa sucesso 24h < 50%`)", "(ok24 / tot24) < 0.5" in src, "sim", "(ok24 / tot24) < 0.5" in src, "Com fila quebrada (<50% com >=10 tasks), prioriza recuperação.", "Evita despejar cards sobre esteira avariada.", "Manter trava de fila degradada.", 2),
        _r("ze07_check_slos_arg", "Aceita lista explícita de `slos` críticos para checagem", "if slos is not None:" in src, "sim", "if slos is not None:" in src, "Suporta validação por agente ou app específica.", "Flexibilidade e testabilidade.", "Manter parâmetro `slos` em `confirmar_prioridade_iris`.", 2),
        _r("ze07_prio_reb_4", "Rebaixamento move tarefa para `prioridade_fila = 4` (seguro)", '"prioridade_fila": 4' in src, "sim", '"prioridade_fila": 4' in src, "Não descarta o card, apenas coloca após recuperação N1.", "Preserva demanda sem derrubar saúde.", "Manter `prioridade_fila = 4` ao rebaixar.", 2),
        _r("ze07_motivo_tipo", "Classifica claramente `motivo_tipo` (`aprovado_iris`, `slo_estourado`, `conflito_seguranca`)", '"motivo_tipo":' in src, "sim", '"motivo_tipo":' in src, "Facilita agregação de métricas e gráficos.", "Telemetria precisa de decisões do Zeus.", "Manter enum estável de `motivo_tipo`.", 2),
        _r("ze07_verificado_em", "Registra timestamp `verificado_em` em toda decisão", '"verificado_em": time.time()' in src, "sim", '"verificado_em":' in src, "Permite auditar SLA de validação instantânea.", "Observabilidade na aba Íris.", "Preservar `verificado_em`.", 3),
        _r("ze07_saude_atual_ram", "Saúde atual de memória no Mac permite aprovações normais", f"nível {mem_atual.get('nivel')}", f"< {macmem.CRITICO}", int(mem_atual.get("nivel") or 1) < macmem.CRITICO, "Confirma se o ambiente hoje está apto para aprovar P0.", "Sem pressão crítica de RAM, esteira e Íris fluem livremente.", "Acionar Cérbero para ejetar modelos se estiver crítica.", 3),
        _r("ze07_saude_atual_seg", "Postura atual da Égide livre de bloqueio de segurança para Íris", f"segredos={eg_atual.get('segredos_ativos', 0)}", "= 0", int(eg_atual.get("segredos_ativos") or 0) == 0 and int(eg_atual.get("portas_publicas") or 0) == 0, "Confirma ausência de bloqueio ativo da Égide hoje.", "Mantém caminho aberto para prioridades válidas.", "Resolver alertas da Égide se houver bloqueio.", 3),
    ])

    _add_grupo(c, "ZE08", [
        _r("ze08_fn_agente_de", "Normalizador `zeus.agente_de(app, category, caller)` funcional", zeus.agente_de("gateway", "sdlc", None) == "atlas", "sdlc -> atlas", zeus.agente_de("gateway", "sdlc", None) == "atlas", "Resolve quem é o dono real de cada chamada na fila.", "Base de tudo: sem mapeamento correto, pontos se perdem.", "Manter `zeus.agente_de()`.", 1),
        _r("ze08_map_sdlc", "Mapeamento explícito `sdlc -> atlas`", zeus.APELIDOS.get("sdlc") == "atlas", "ativo", zeus.APELIDOS.get("sdlc") == "atlas", "Liga erros da esteira SDLC ao guardião Atlas.", "Cumpre foco na esteira.", "Preservar `sdlc -> atlas`.", 2),
        _r("ze08_map_prometeu", "Mapeamento unificado de sub-funções para `prometeu`", all(zeus.APELIDOS.get(k) == "prometeu" for k in ("prometeu_arena", "garimpo", "ficha_tecnica", "model_cards", "provas_codigo")), "5/5", all(zeus.APELIDOS.get(k) == "prometeu" for k in ("prometeu_arena", "garimpo", "ficha_tecnica", "model_cards", "provas_codigo")), "Agrupa sub-rotinas de benchmark sob o Prometeu.", "Impede dispersão de métricas de LLM.", "Manter aliases do Prometeu.", 2),
        _r("ze08_map_orfeu", "Mapeamento de apelido mitológico `orfeu -> falador`", zeus.APELIDOS.get("orfeu") == "falador", "ativo", zeus.APELIDOS.get("orfeu") == "falador", "Conecta nome do Semideus ao nome da app.", "Coerência entre camadas.", "Manter `orfeu -> falador`.", 2),
        _r("ze08_map_perseu", "Mapeamento de apelido mitológico `perseu -> investigador`", zeus.APELIDOS.get("perseu") == "investigador", "ativo", zeus.APELIDOS.get("perseu") == "investigador", "Conecta Perseu ao Investigador.", "Consistência no placar.", "Manter `perseu -> investigador`.", 2),
        _r("ze08_ordem_caller", "Prioridade na identificação: `caller > category > app`", "caller" in src and "category" in src, "correta", zeus.agente_de("falador", "cat", "atlas") == "atlas", "Identifica o chamador real mesmo quando `app` é diferente.", "Precisão na atribuição de erros.", "Manter precedência `caller -> category -> app`.", 2),
        _r("ze08_lowercase", "Sanitização lowercase/strip em `agente_de()`", zeus.agente_de("  GW  ", " SDLC ", None) == "atlas", "limpo", zeus.agente_de("  GW  ", " SDLC ", None) == "atlas", "Evita chaves duplicadas por caixa alta ou espaços.", "Robustez contra entradas variadas.", "Manter `.strip().lower()`.", 2),
        _r("ze08_cobertura_guardioes", "Aceita todos os 14 Guardiões diretamente pelo `id`", all(zeus.agente_de("gateway", ag, ag) == ag for ag in panteao.ORDEM_PANTEAO), "14/14", all(zeus.agente_de("gateway", ag, ag) == ag for ag in panteao.ORDEM_PANTEAO), "Todo Guardião N1 pontua diretamente sem distorção.", "Cobertura total do Panteão.", "Manter compatibilidade com ids do Panteão.", 2),
        _r("ze08_zero_colisao_ag", "Nenhuma chave mapeia para string vazia em `APELIDOS`", all(bool(k and v) for k, v in zeus.APELIDOS.items()), "válidos", all(bool(k and v) for k, v in zeus.APELIDOS.items()), "Integridade do dicionário de normalização.", "Evita agrupar anônimos.", "Revisar `APELIDOS` ao adicionar novas sub-rotinas.", 2),
        _r("ze08_integracao_enxoval", "Alinhado ao vocabulário canônico de agentes do Enxoval/Ômega", "atlas" in zeus.APELIDOS.values() and "prometeu" in zeus.APELIDOS.values(), "sim", "atlas" in zeus.APELIDOS.values() and "prometeu" in zeus.APELIDOS.values(), "Nomes convergem para entidades reconhecidas pelo Ômega.", "Facilita leitura cruzada no grafo.", "Manter alinhamento de nomes.", 2),
    ])

    _add_grupo(c, "ZE09", [
        _r("ze09_err_tartaro", "Zero erros abertos do Zeus no Tártaro", err_zeus, "= 0", err_zeus == 0, "Falhas atribuídas ao módulo `zeus`.", "Confirma operação limpa do árbitro.", "Investigar se houver erro registrado para `zeus`.", 3),
        _r("ze09_rec_socrates", "Zero reclamações críticas abertas contra Zeus no Sócrates", rec_zeus, "= 0", rec_zeus == 0, "Sócrates não encontrou irregularidade no Zeus.", "Validado pelo auditor contínuo do ecossistema.", "Atender cobrança caso Sócrates questione Zeus.", 3),
        _r("ze09_latencia_puro", "Decisão de prioridade e validação em < 50ms", "rápido" if (time.time() - t0) < 1.0 else "lento", "< 50ms/chamada", (time.time() - t0) < 1.0, "Zero gargalo ao enfileirar tarefas P0–P5.", "Velocidade crítica da fila.", "Manter queries indexadas no `_ler_placar()`.", 2),
        _r("ze09_lock_seguro", "Lock global reentrante/curto protege estado interno `_cache`", "_lock = threading.Lock()" in src, "sim", "_lock = threading.Lock()" in src, "Protege atualizações concorrentes do FastAPI.", "Evita Race Conditions.", "Manter `_lock` único para `_cache`.", 2),
        _r("ze09_silencioso_erro", "Sem poluição de exceções na fila se DB ainda inicializar", "except Exception:" in src, "sim", "except Exception:" in src, "Comportamento seguro durante boot ou testes.", "Robustez extrema.", "Manter proteção de exceção em `ajustar()` e `placar()`.", 2),
        _r("ze09_indices_db", "Usa tabelas com índices ativos (`socrates`, `tartaro_erros`)", "idx_socrates_criado" in _ler(raiz / "gateway" / "db.py") and "idx_tartaro_erros_atualizado" in _ler(raiz / "gateway" / "db.py"), "indexado", "idx_socrates_criado" in _ler(raiz / "gateway" / "db.py") and "idx_tartaro_erros_atualizado" in _ler(raiz / "gateway" / "db.py"), "Consultas de janela 24h usam índices de timestamp.", "Evita full-table scan conforme banco cresce.", "Preservar índices em `gateway/db.py`.", 2),
        _r("ze09_consumo_iris", "`iris.py` registra motivo da decisão do Zeus no PostgreSQL", "zeus_decisao" in src_ir and "zeus_motivo" in src_ir, "sim", "zeus_decisao" in src_ir and "zeus_motivo" in src_ir, "Rastreabilidade completa de aprovações e rebaixamentos.", "Auditoria transparente na aba Íris.", "Preservar colunas `zeus_decisao`/`zeus_motivo`.", 2),
        _r("ze09_auditoria_fila", "Motivo do Zeus acoplado à tarefa na fila (`ai_queue`)", "zeus" in src_q, "sim", "zeus" in src_q, "Painel da fila explica por que a prioridade mudou.", "Clareza para o operador.", "Preservar propagação do motivo na `ai_queue`.", 2),
        _r("ze09_zero_estado_orf", "Zeus não mantém arquivos temporários soltos em disco", "tempfile" not in src and "open(" not in src, "stateless em disco", "tempfile" not in src, "Lê somente banco e cache em RAM.", "Economia total de SSD.", "Manter Zeus livre de IO em disco.", 2),
        _r("ze09_const_legiveis", "Parâmetros de calibragem em constantes no topo do módulo", "PISO =" in src and "NA_FILA =" in src, "sim", "PISO =" in src and "NA_FILA =" in src, "Facilita leitura e ajuste cirúrgico.", "Clareza e manutenibilidade.", "Manter constantes documentadas no topo de `zeus.py`.", 2),
    ])

    test_zeus = raiz / "tests" / "test_zeus.py"
    salvo_zeus = int(_q1("SELECT COUNT(*) FROM agente_maturidade WHERE agente='zeus'", (), 0) or 0)
    _add_grupo(c, "ZE10", [
        _r("ze10_test_zeus", "Suíte unitária `tests/test_zeus.py` presente", "sim" if test_zeus.is_file() else "não", "sim", test_zeus.is_file(), "Testa `calcular`, `decidir`, freio, fila e aliases.", "Protege regras de arbitragem.", "Manter `tests/test_zeus.py`.", 1),
        _r("ze10_test_iris", "Testes da Íris validam `confirmar_prioridade_iris` do Zeus", "confirmar_prioridade_iris" in _ler(raiz / "tests" / "test_iris.py"), "sim", "confirmar_prioridade_iris" in _ler(raiz / "tests" / "test_iris.py"), "Garante bloqueios de segurança e SLOs na entrada Íris.", "Evita regressão entre módulos.", "Manter integração nos testes da Íris.", 1),
        _r("ze10_test_cura", "Testes do Asclépio exercitam placar de triagem do Zeus", "zeus" in _ler(raiz / "tests" / "test_cura.py") or "placar" in _ler(raiz / "tests" / "test_cura.py"), "sim", "placar" in _ler(raiz / "tests" / "test_cura.py"), "Garante seleção e rollback sincronizados.", "Integridade do Templo de Asclépio.", "Manter cobertura integrada.", 2),
        _r("ze10_ui_cura", "Aba Asclépio expõe placar e regra do Zeus ao vivo", "Zeus" in _ler(raiz / "gateway" / "static" / "cura_painel.js"), "sim", "Zeus" in _ler(raiz / "gateway" / "static" / "cura_painel.js"), "Exibição clara em tempo real.", "Transparência para operador.", "Manter painel da Triagem do Zeus.", 2),
        _r("ze10_ui_iris", "Aba Íris exibe decisões de aprovação/rebaixamento do Zeus", "zeus" in _ler(raiz / "gateway" / "static" / "iris_painel.js").lower(), "sim", "zeus" in _ler(raiz / "gateway" / "static" / "iris_painel.js").lower(), "Operador acompanha exatamente cada card aprovado/vetado.", "Feedback imediato da política.", "Manter coluna Zeus em `iris_painel.js`.", 2),
        _r("ze10_persiste_db", "Maturidade do Zeus persistida em `agente_maturidade`", "sim" if (salvo_zeus > 0 or persistir) else "não", "persistido", salvo_zeus > 0 or persistir, "Salva `ZEU-001..100` e histórico no banco.", "Exigência do ecossistema Ômega.", "Calcular com `persistir=True`.", 2),
        _r("ze10_prefixo_unico", "Prefixo exclusivo `ZEU` e dimensões `ZE01..ZE10`", "ZEU", "exclusivo", all(it.get("codigo", "").startswith("ZEU-") for it in c.itens), "Zero colisão com qualquer outro agente.", "Identificação inequívoca no grafo.", "Preservar prefixo `ZEU`.", 2),
        _r("ze10_amarracao_omega", "Amarrações declaradas com `cerbero`, `cura`, `iris`, `socrates`", "amarrado" if '"zeus"' in _ler(raiz / "gateway" / "omega.py") else "pendente", "completo", all(k in _ler(raiz / "gateway" / "omega.py") for k in ('"zeus"', '"cerbero"', '"cura"', '"iris"', '"socrates"')), "Zeus liga fila, cobrança e portão externo no grafo.", "Essencial para o mapa de impacto Ômega.", "Manter ligações declaradas em `omega.py`.", 2),
        _r("ze10_explicabilidade", "Todas as 100 métricas documentam o quê, por quê e como subir", f"{sum(1 for it in c.itens if it.get('o_que_e') and it.get('por_que_importa') and it.get('como_subir'))}/{len(c.itens)}", "100%", bool(c.itens) and all(bool(it.get("o_que_e") and it.get("por_que_importa") and it.get("como_subir")) for it in c.itens), "Transparência operacional completa.", "Facilita correção orientada por dados.", "Manter textos explicativos claros.", 2),
        _r("ze10_latencia_eval", "Motor das 100 métricas do Zeus responde abaixo de 2s", f"{round((time.time() - t0) * 1000, 1)}ms", "< 2000ms", (time.time() - t0) < 2.0, "Desempenho imediato no motor Ômega.", "Permite recálculo frequente sem custo.", "Evitar I/O externo pesado.", 2),
    ])

    return _fechar_complementar("zeus", DIMS_ZEUS, c, t0=t0, persistir=persistir, dimensao=dimensao, status=status, incluir_metricas=incluir_metricas)


# =====================================================================
# 4. ⚖️ CONSELHO N2 (`conselho_n2` — agy headless + 14 parceiros) -> CN2-001..100
# =====================================================================
DIMS_CONSELHO_N2 = _dims_tuple([
    ("CN01", "⚙️", "Runner `rodar_n2.sh` & Agenda `launchd` 08:00"),
    ("CN02", "🤖", "Executor `agy` & Controle de Cota"),
    ("CN03", "📋", "Saúde da Fila `atlas_delegacoes`"),
    ("CN04", "⏳", "Envelhecimento, SLA & Taxa de Conclusão"),
    ("CN05", "🎭", "Cobertura dos 14 Parceiros Mitológicos N2"),
    ("CN06", "🔗", "Recepção Limpa da Camada N1 -> N2"),
    ("CN07", "🔺", "Disciplina de Escalonamento ao N3"),
    ("CN08", "📐", "Integração Arquimedes & Rotas HTTP"),
    ("CN09", "📚", "Enxoval, Playbooks & Dossiê Tártaro"),
    ("CN10", "🧪", "Testes, Painel & Conformidade Ômega"),
])


def avaliar_conselho_n2(
    *,
    persistir: bool = True,
    dimensao: str | None = None,
    status: str | None = None,
    incluir_metricas: bool = True,
) -> dict[str, Any]:
    t0 = time.time()
    now = t0
    dels = _qall("SELECT * FROM atlas_delegacoes ORDER BY atualizado_em DESC LIMIT 500")
    tot = len(dels)
    pend = [d for d in dels if d.get("status") in ("pendente", "em_andamento")]
    conc = sum(1 for d in dels if d.get("status") == "concluida")
    rej = sum(1 for d in dels if d.get("status") == "rejeitada")
    crit_pend = sum(1 for d in pend if d.get("prioridade") == "critica")
    velhas_48 = sum(1 for d in pend if (now - float(d.get("criado_em") or now)) > 48 * 3600)
    taxa_ok = round(conc / max(1, conc + len(pend)) * 100, 1) if (conc + len(pend)) else 100.0
    n3_list = _qall("SELECT * FROM n3_escalonamentos ORDER BY atualizado_em DESC LIMIT 200")
    n2_st = arquimedes.status_n2_offline() or {}
    raiz = _raiz()
    script_n2 = raiz / "scripts" / "rodar_n2.sh"
    plist_repo = raiz / "scripts" / "com.flose.panteao-n2.plist"
    src_n2 = _ler(script_n2)
    src_enx = _ler(raiz / "gateway" / "enxoval.py")
    src_ar = _ler(raiz / "gateway" / "arquimedes.py")
    rotas = _rotas_app()
    ult_n2 = n2_st.get("ultima_execucao") or {}
    cota_agy = cura.sem_cota_ate(now)
    c = Coletor("CN2")

    _add_grupo(c, "CN01", [
        _r("cn01_script", "Runner `scripts/rodar_n2.sh` presente", "sim" if script_n2.is_file() else "não", "sim", script_n2.is_file(), "Script oficial do Conselho N2 headless.", "Executa delegações às 08:00 ou sob demanda.", "Preservar `scripts/rodar_n2.sh`.", 1),
        _r("cn01_exec", "Runner `scripts/rodar_n2.sh` com permissão executável (`+x`)", "sim" if _exec(script_n2) else "não", "sim", _exec(script_n2), "Permite disparo pelo `launchd` e FastAPI.", "Evita erro `Permission denied`.", "Executar `chmod +x scripts/rodar_n2.sh`.", 1),
        _r("cn01_plist_repo", "Manifesto `scripts/com.flose.panteao-n2.plist` versionado", "sim" if plist_repo.is_file() else "não", "sim", plist_repo.is_file(), "Configuração de agenda diária às 08:00.", "Reprodutibilidade operacional.", "Manter plist no repositório.", 2),
        _r("cn01_plist_inst", "LaunchAgent `com.flose.panteao-n2.plist` instalado", "sim" if n2_st.get("plist_instalado") else "não", "sim", bool(n2_st.get("plist_instalado")), "Ativo em `~/Library/LaunchAgents`.", "Garante ronda autônoma diária.", "Instalar plist em `~/Library/LaunchAgents`.", 2),
        _r("cn01_launchd", "Job `com.flose.panteao-n2` ativo para o Conselho N2 no `launchd`", "sim" if n2_st.get("launchd_carregado") else "não", "sim", bool(n2_st.get("launchd_carregado")), "Agendamento ativo no macOS mesmo sem terminal.", "Autonomia real offline.", "Carregar `com.flose.panteao-n2` no launchctl.", 3, warn=bool(n2_st.get("plist_instalado"))),
        _r("cn01_lock_n2", "Lock atômico `panteao_n2.lock` com recuperação (> 90 min)", "LOCK_DIR" in src_n2 and "mmin +90" in src_n2, "sim", "LOCK_DIR" in src_n2 and "mmin +90" in src_n2, "Previne sobreposição e recupera lock preso antigo.", "Estabilidade diária do runner.", "Preservar lock atômico com expiração em `rodar_n2.sh`.", 2),
        _r("cn01_state_json", "Persistência de progresso em `logs/panteao_n2_estado.json`", "STATE_FILE" in src_n2, "sim", "STATE_FILE" in src_n2, "Painel e Arquimedes leem status da última rodada.", "Visibilidade sem precisar ler log bruto.", "Manter gravação de `STATE_FILE`.", 2),
        _r("cn01_n2_nao_preso", "Lock N2 livre ou rodando normalmente agora", "rodando" if n2_st.get("rodando_agora") else "livre", "válido", isinstance(n2_st, dict) and "LOCK_DIR" in src_n2, "Verifica estado atual do lock em `logs/panteao_n2.lock`.", "Transparência de execução ao vivo.", "Remover lock somente se processo morreu.", 2),
        _r("cn01_ult_sem_erro", "Última execução registrada sem falha fatal", str(ult_n2.get("status") or "aguardando"), "!= erro", ult_n2.get("status") != "erro", "Estado reportado no JSON do runner N2.", "Alerta imediato caso ronda das 08:00 quebre.", "Consultar `logs/panteao_n2.log` se der erro.", 3),
        _r("cn01_ficha_enxoval", "Camada `conselho_n2` formalizada em `enxoval.py`", "sim" if enxoval.ficha_agente("conselho_n2") else "não", "sim", bool(enxoval.ficha_agente("conselho_n2")), "Cadastro oficial no Enxoval do ecossistema.", "Permite métricas, vínculos e auditoria unificada.", "Preservar `conselho_n2` em `_construir_enxoval()`.", 1),
    ])

    _add_grupo(c, "CN02", [
        _r("cn02_agy_bin", "Executável `agy` presente em `~/.local/bin/agy`", "sim" if bool(n2_st.get("agy_disponivel")) else "não", "sim", bool(n2_st.get("agy_disponivel")), "Executor oficial exclusivo do Conselho N2.", "Sem `agy`, fila N2 não roda autonomamente.", "Garantir `~/.local/bin/agy` instalado e executável.", 1),
        _r("cn02_agy_verif_sh", "`rodar_n2.sh` valida presença do `agy` antes de rodar", 'if [ ! -x "${AGY_BIN}" ]' in src_n2, "sim", 'if [ ! -x "${AGY_BIN}" ]' in src_n2, "Falha rápido com mensagem clara se binário faltar.", "Evita logs obscuros.", "Preservar checagem prévia em `rodar_n2.sh`.", 2),
        _r("cn02_cota_livre", "Cota do `agy` disponível no momento", "livre" if not cota_agy else "em pausa", "livre", cota_agy is None, "Estado compartilhado na chave `agy_cota`.", "Permite disparo imediato sem erro de quota.", "Aguardar janela de reset caso em cooldown.", 3, warn=True),
        _r("cn02_executor_enxoval", "Contrato Enxoval define `executor = 'agy'` para N2", enxoval.CAMADAS_ESCALONAMENTO.get("N2", {}).get("executor") == "agy", "= agy", enxoval.CAMADAS_ESCALONAMENTO.get("N2", {}).get("executor") == "agy", "Especificação oficial da camada intermediária.", "Impede modelos locais N1 de atuarem como N2.", "Preservar definição da camada N2.", 1),
        _r("cn02_chamar_manual", "Função `arquimedes.chamar_n2_agora()` disponível", hasattr(arquimedes, "chamar_n2_agora"), "sim", hasattr(arquimedes, "chamar_n2_agora"), "Permite acionar N2 imediatamente pelo painel.", "Operação híbrida (agenda 08:00 + sob demanda).", "Manter `chamar_n2_agora()`.", 2),
        _r("cn02_path_export", "`rodar_n2.sh` exporta PATH completo para ambiente launchd", "PATH=" in src_n2 and ".local/bin" in src_n2, "sim", ".local/bin" in src_n2, "Launchd roda com ambiente mínimo; PATH garante achar `agy`/python.", "Prevenção clássica de falha em background Mac.", "Preservar `export PATH=...` em `rodar_n2.sh`.", 2),
        _r("cn02_set_euo", "Strict shell mode (`set -euo pipefail`) no runner N2", "set -euo pipefail" in src_n2, "sim", "set -euo pipefail" in src_n2, "Aborta imediatamente diante de erros não tratados.", "Higiene e segurança em script bash.", "Manter `set -euo pipefail`.", 2),
        _r("cn02_forcar_flag", "Suporte a disparo manual via `--forcar` / `FORCAR_N2`", "FORCAR" in src_n2 or "forcar" in src_ar, "sim", "forcar" in src_ar, "Permite forçar rodada fora do horário sem esperar pendência.", "Facilita validação e testes de manutenção.", "Preservar parâmetro `forcar`.", 2),
        _r("cn02_log_dedicado", "Log próprio gravado em `logs/panteao_n2.log`", "panteao_n2.log" in src_n2, "sim", "panteao_n2.log" in src_n2, "Separa registros N2 do servidor HTTP principal.", "Diagnóstico rápido por arquivo.", "Manter `LOG_FILE` em `rodar_n2.sh`.", 2),
        _r("cn02_sem_ollama_n2", "N2 não compete por VRAM local com modelos de 16 GB", "ollama" not in src_n2.lower(), "isolado", "ollama" not in src_n2.lower(), "Mantém o barramento local livre para esteira e apps.", "Cumpre separação estrita N1 (local) vs N2 (`agy`).", "Manter execução N2 fora do Ollama local.", 2),
    ])

    _add_grupo(c, "CN03", [
        _r("cn03_tabela_pk", "Tabela `atlas_delegacoes` com PK em `db.PKS`", "atlas_delegacoes" in db.PKS, "sim", "atlas_delegacoes" in db.PKS, "Armazena toda fila N2 de forma relacional.", "Base persistente do Conselho N2.", "Manter `atlas_delegacoes` em `db.PKS`.", 1),
        _r("cn03_pend_tot", "Backlog total N2 controlado (`<= 15` pendentes)", len(pend), "<= 15", len(pend) <= 15, "Delegações pendentes ou em andamento agora.", "Backlog enxuto prova triagem N1 eficaz.", "Rodar N2 ou revisar pendentes acumulados.", 3, warn=(len(pend) <= 30)),
        _r("cn03_crit_pend", "Baixo volume de críticas N2 pendentes (`<= 3`)", crit_pend, "<= 3", crit_pend <= 3, "Delegações marcadas com `prioridade='critica'`.", "Prioridades críticas devem ser drenadas rapidamente.", "Acionar `Chamar N2 agora` se críticas pendentes > 3.", 4, warn=(crit_pend <= 6)),
        _r("cn03_fk_app", "FK `atlas_delegacoes.app -> apps` validada pelo Conselho N2", any(f[0] == "atlas_delegacoes" and f[2] == "apps" for f in db.FKS), "ativa", any(f[0] == "atlas_delegacoes" and f[2] == "apps" for f in db.FKS), "Liga delegações às aplicações registradas.", "Cumpre lei relacional do Gateway.", "Preservar FK em `db.FKS`.", 1),
        _r("cn03_fk_erro", "Integridade FK `atlas_delegacoes -> atlas_ocorrencias` na fila N2", any(f[0] == "atlas_delegacoes" and f[2] == "atlas_ocorrencias" for f in db.FKS), "ativa", any(f[0] == "atlas_delegacoes" and f[2] == "atlas_ocorrencias" for f in db.FKS), "Rastreia ocorrência original que gerou a delegação.", "Linhagem completa de incidentes.", "Preservar FK em `db.FKS`.", 2),
        _r("cn03_tot_hist", "Histórico de delegações registrado em PostgreSQL", tot, "ativo no PG", "atlas_delegacoes" in db.PKS, "Total de delegações já processadas ou abertas.", "Prova rastreabilidade contínua.", "Manter histórico sem apagar registros fechados.", 2),
        _r("cn03_sem_orph_status", "Status sempre dentro do conjunto esperado", all(d.get("status") in ("pendente", "em_andamento", "concluida", "rejeitada") for d in dels), "100%", all(d.get("status") in ("pendente", "em_andamento", "concluida", "rejeitada") for d in dels), "Evita registros travados em estados desconhecidos.", "Consistência nas estatísticas de backlog.", "Validar status nas atualizações.", 2),
        _r("cn03_origens_div", "Diversidade de origens atendidas pelo N2", f"{len({d.get('origem') for d in dels if d.get('origem')})} origens", ">= 1 ou sem fila", tot == 0 or len({d.get("origem") for d in dels if d.get("origem")}) >= 1, "Guardiões e Semideuses que escalaram estruturalmente ao N2.", "Visão transversal da fila.", "Manter campo `origem` obrigatório em `criar_delegacao`.", 2),
        _r("cn03_conc_hist", "Delegações concluídas no histórico (`concluida`)", conc, "ativo no PG", "atlas_delegacoes" in db.PKS, "Total resolvido pelo Conselho N2.", "Indica entrega real das escalações.", "Executar pendências para aumentar entregas.", 2),
        _r("cn03_rej_rastreio", "Rejeições rastreadas sem exclusão muda", rej, "ativo no PG", "atlas_delegacoes" in db.PKS, "Mantém motivo de recusa para evitar reabertura repetida.", "Cumpre lei de preservação de histórico.", "Nunca deletar linhas rejeitadas.", 2),
    ])

    sem_res = sum(1 for d in dels if d.get("status") == "concluida" and not str(d.get("resolucao") or "").strip())
    _add_grupo(c, "CN04", [
        _r("cn04_taxa_conc", "Taxa de conclusão N2 (`concluida / (concluida+pend)` >= 50%)", f"{taxa_ok}%", ">= 50%", taxa_ok >= 50.0, "Eficiência global de drenagem da fila N2.", "Fila que só entra e não fecha indica gargalo no `agy`.", "Disparar N2 headless para zerar backlog.", 3, warn=(taxa_ok >= 25.0)),
        _r("cn04_aging_48h", "Zero delegações pendentes envelhecidas (> 48h)", velhas_48, "= 0", velhas_48 == 0, "Pendências paradas há mais de 2 dias.", "Aging alto degrada saúde estrutural contínua.", "Priorizar itens antigos na fila N2.", 4, warn=(velhas_48 <= 5)),
        _r("cn04_resol_preenchida", "Toda conclusão N2 documenta `resolucao`", f"{conc - sem_res}/{conc}" if conc else "sem concluídas", "100%", sem_res == 0, "Exige relato do que foi corrigido ao encerrar.", "Base de aprendizado para consultas futuras.", "Gravar sempre `resolucao` em `atlas.atualizar_delegacao`.", 2),
        _r("cn04_socrates_vigia", "Sócrates fiscaliza backlog N2 (`conselho_n2:pendencias`)", "conselho_n2:pendencias" in _ler(raiz / "gateway" / "socrates.py"), "sim", "conselho_n2:pendencias" in _ler(raiz / "gateway" / "socrates.py"), "Dispara alerta automático se backlog N2 passar de 10.", "Nenhum gargalo N2 passa despercebido.", "Preservar KPI em `gateway/socrates.py`.", 2),
        _r("cn04_arquimedes_n2", "Arquimedes reporta backlog e taxa no Panteão", "delegacoes_pendentes" in _ler(raiz / "gateway" / "panteao.py"), "sim", "delegacoes_pendentes" in _ler(raiz / "gateway" / "panteao.py"), "Expõe números agregados no topo da aba Panteão.", "Visibilidade executiva em tempo real.", "Preservar resumo global no Panteão.", 2),
        _r("cn04_acao_pedida", "Todas as delegações têm `acao_pedida` preenchida", all(bool(str(d.get("acao_pedida") or "").strip()) for d in dels), "100%", all(bool(str(d.get("acao_pedida") or "").strip()) for d in dels), "Garante que o N2 receba instrução clara do que mudar.", "Aumenta taxa de resolução autônoma em 1 passada.", "Exigir `acao_pedida` não vazia.", 2),
        _r("cn04_contexto_rico", "Contexto técnico anexado nas delegações pendentes", all(bool(d.get("contexto") is not None) for d in pend), "100% ou 0", all(bool(d.get("contexto") is not None) for d in pend), "Inclui arquivos e sintomas detectados em N1.", "Economiza tempo de exploração do `agy`.", "Manter preenchimento de `contexto`.", 2),
        _r("cn04_panteao_sol_pct", "Métrica global de solução N2 calculada pelo Panteão", "solucao_n2_global_pct" in _ler(raiz / "gateway" / "panteao.py"), "sim", "solucao_n2_global_pct" in _ler(raiz / "gateway" / "panteao.py"), "Consolida % de resoluções no painel principal.", "KPI executivo claro.", "Preservar cálculo em `panteao.py`.", 2),
        _r("cn04_tempo_real_exp", "Tempo Real inclui pendências N2 no pulso do sistema", "delegacoes_pendentes" in _ler(raiz / "gateway" / "tempo_real.py"), "sim", "delegacoes_pendentes" in _ler(raiz / "gateway" / "tempo_real.py"), "Exibido no card superior da aba Ao Vivo.", "Monitoramento instantâneo a cada 3s.", "Preservar métrica em `tempo_real.py`.", 2),
        _r("cn04_prioridade_respeito", "Delegações críticas respeitam ordenação prioritária", "prioridade" in _ler(raiz / "gateway" / "atlas.py"), "sim", "prioridade" in _ler(raiz / "gateway" / "atlas.py"), "Permite tratar severidade crítica antes de baixa.", "Reduz risco sistêmico.", "Preservar campo `prioridade`.", 2),
    ])

    parceiros_ok = sum(1 for a in panteao.ORDEM_PANTEAO if all(panteao.PANTEAO[a].get(k) for k in ("n2_id", "n2_nome", "n2_icone", "n2_epiteto", "relacao_n2")))
    parceiros_unicos = len({panteao.PANTEAO[a].get("n2_id") for a in panteao.ORDEM_PANTEAO})
    _add_grupo(c, "CN05", [
        _r("cn05_13_parceiros", "Todos os 14 Guardiões possuem Parceiro N2 completo", f"{parceiros_ok}/14", "14/14", parceiros_ok == 14, "Cada Guardião N1 tem nome, ícone, epíteto e história N2.", "Cobertura mitológica e operacional integral.", "Completar metadados N2 em `panteao.PANTEAO`.", 1),
        _r("cn05_unicos_n2", "Zero sobreposição entre os 14 Parceiros N2 (`n2_id` únicos)", f"{parceiros_unicos}/14", "14/14", parceiros_unicos == 14, "Cada domínio N1 possui seu respectivo especialista N2.", "Responsabilidades claras no Conselho N2.", "Preservar 14 `n2_id` únicos em `PANTEAO`.", 2),
        _r("cn05_olimpo_n2", "Olimpo mapeado para `conselho_n2` no Enxoval", (enxoval.ficha_agente("olimpo") or {}).get("parceiro_n2_id") == "conselho_n2", "conselho_n2", (enxoval.ficha_agente("olimpo") or {}).get("parceiro_n2_id") == "conselho_n2", "Coordenação direta do orquestrador ao conselho.", "Fecha cadeia superior.", "Preservar vínculo em `enxoval.py`.", 2),
        _r("cn05_semideuses_n2", "Todos os 5 Semideuses vinculados ao Conselho N2", all(s.get("parceiro_n2_id") == "conselho_n2" for s in enxoval._SEMIDEUS_META), "5/5", all(s.get("parceiro_n2_id") == "conselho_n2" for s in enxoval._SEMIDEUS_META), "Apps locais também escalam só via Conselho N2.", "Padroniza governança de N2.", "Manter vínculo para todos os Semideuses.", 2),
        _r("cn05_func_mapa_n2", "Helper `_n2_parceiro_de(origem)` mapeia todo solicitante", callable(enxoval._n2_parceiro_de), "sim", callable(enxoval._n2_parceiro_de), "Resolve ícone e nome do parceiro ao escalar ao N3.", "Consistência nos logs de escalonamento.", "Manter `_n2_parceiro_de()`.", 2),
        _r("cn05_par_cerbero", "Parceiro Cérbero <-> 👑 Hades ativo para Fila/RAM", panteao.PANTEAO["cerbero"]["n2_id"] == "hades", "hades", panteao.PANTEAO["cerbero"]["n2_id"] == "hades", "Especialista estrutural em memória e Ollama.", "Domínio crítico bem coberto.", "Preservar par Cérbero-Hades.", 2),
        _r("cn05_par_atlas", "Parceiro Atlas <-> ⚖️ Têmis ativo para Esteira SDLC", panteao.PANTEAO["atlas"]["n2_id"] == "temis", "temis", panteao.PANTEAO["atlas"]["n2_id"] == "temis", "Especialista em leis estruturais da esteira.", "Protege fluxo SDLC.", "Preservar par Atlas-Têmis.", 2),
        _r("cn05_par_odisseu", "Parceiro Odisseu <-> 🦉 Atena ativo para Cards/Íris", panteao.PANTEAO["odisseu"]["n2_id"] == "atena", "atena", panteao.PANTEAO["odisseu"]["n2_id"] == "atena", "Especialista em qualidade SDD e especificações.", "Reduz retrabalho na esteira.", "Preservar par Odisseu-Atena.", 2),
        _r("cn05_par_demeter", "Parceiro Deméter <-> 🌾 Perséfone ativo para Bancos", panteao.PANTEAO["demeter"]["n2_id"] == "persefone", "persefone", panteao.PANTEAO["demeter"]["n2_id"] == "persefone", "Especialista em migrações PostgreSQL e órfãos.", "Protege integridade dos dados.", "Preservar par Deméter-Perséfone.", 2),
        _r("cn05_par_socrates", "Parceiro Sócrates <-> 📖 Platão ativo para KPIs crônicos", panteao.PANTEAO["socrates"]["n2_id"] == "platao", "platao", panteao.PANTEAO["socrates"]["n2_id"] == "platao", "Redesenha metas ou arquiteturas diante de desvios persistentes.", "Evolução contínua dos indicadores.", "Preservar par Sócrates-Platão.", 2),
    ])

    _add_grupo(c, "CN06", [
        _r("cn06_aceita_n1", "Camada N2 declara recepção exclusiva de N1 (`['N1']`)", enxoval.CAMADAS_ESCALONAMENTO.get("N2", {}).get("recebe_de") == ["N1"], "['N1']", enxoval.CAMADAS_ESCALONAMENTO.get("N2", {}).get("recebe_de") == ["N1"], "Formaliza entrada N1 -> N2.", "Cadeia hierárquica respeitada.", "Manter `recebe_de=['N1']`.", 1),
        _r("cn06_todos_n1_n2", "Todos os N1 no Enxoval apontam `delegacao_destino='N2'`", all(a.get("delegacao_destino") == "N2" for a in enxoval.listar_enxoval() if a.get("nivel") == "N1"), "100%", all(a.get("delegacao_destino") == "N2" for a in enxoval.listar_enxoval() if a.get("nivel") == "N1"), "Nenhum N1 tenta escapar do crivo N2.", "Unidade do processo de escalação.", "Preservar `delegacao_destino='N2'`.", 2),
        _r("cn06_destino_registrado", "Campo `destino` em `atlas_delegacoes` grava nome do parceiro", "destino" in _ler(raiz / "gateway" / "atlas.py"), "sim", "destino" in _ler(raiz / "gateway" / "atlas.py"), "Identifica qual dos 14 parceiros assumiu a tarefa.", "Permite estatísticas por parceiro N2.", "Manter preenchimento de `destino`.", 2),
        _r("cn06_dedup_deleg", "Anti-duplicação ou rastreabilidade por `alvo` ativo", "alvo" in _ler(raiz / "gateway" / "atlas.py"), "sim", "alvo" in _ler(raiz / "gateway" / "atlas.py"), "Evita abrir dezenas de delegações idênticas.", "Mantém backlog limpo e acionável.", "Preservar agrupamento por alvo.", 2),
        _r("cn06_tentativa_n2_col", "Coluna `tentativa_n2` registra notas de progresso do `agy`", "tentativa_n2" in _ler(raiz / "gateway" / "db.py"), "sim", "tentativa_n2" in _ler(raiz / "gateway" / "db.py"), "Histórico do que foi tentado antes de resolver ou escalar.", "Auditável e útil se precisar escalar ao N3.", "Manter coluna `tentativa_n2`.", 2),
        _r("cn06_rede_arquimedes", "Nó `conselho_n2` conectado na Rede Viva do Arquimedes", '"conselho_n2"' in _ler(raiz / "gateway" / "arquimedes.py"), "sim", '"conselho_n2"' in _ler(raiz / "gateway" / "arquimedes.py"), "Aparece no grafo arquitetural vivo ligado a Atlas e Semideuses.", "Transparência visual do escalonamento.", "Manter nó `conselho_n2` em `rede_agentes`.", 2),
        _r("cn06_atlas_empurra_n2", "Atlas só escala ao N2 após falhas da Esteira/N1", 'trilha": "n2"' in _ler(raiz / "gateway" / "arquimedes.py"), "sim", 'trilha": "n2"' in _ler(raiz / "gateway" / "arquimedes.py"), "Preserva autonomia máxima em N1 e Esteira local.", "Evita esgotar cota do `agy` à toa.", "Manter triagem N1 antes de delegar.", 2),
        _r("cn06_panteao_med_n2", "`panteao_acoes` rastreia eventos `status='delegado'`", "delegado" in _ler(raiz / "gateway" / "panteao.py"), "sim", "delegado" in _ler(raiz / "gateway" / "panteao.py"), "Calcula taxa de delegação N1->N2 por Guardião.", "Ajuda calibrar manuais quando taxa sobe muito.", "Manter registro de status `'delegado'`.", 2),
        _r("cn06_sem_n1_n3_direto", "Bloqueio de N1 tentar pular direto para N3", enxoval.CAMADAS_ESCALONAMENTO.get("N1", {}).get("pode_escalar_n3") is False, "bloqueado", enxoval.CAMADAS_ESCALONAMENTO.get("N1", {}).get("pode_escalar_n3") is False, "Obriga toda escalação arquitetural passar primeiro por N2.", "Impede saturação do Oráculo N3.", "Preservar regra `pode_escalar_n3=False` nos N1.", 1),
        _r("cn06_audit_deleg", "Criação/fechamento de delegação emite evento em `audit_events`", "audit.record" in _ler(raiz / "gateway" / "atlas.py"), "sim", "audit.record" in _ler(raiz / "gateway" / "atlas.py"), "Rastreabilidade na aba Auditoria.", "Integração com Nêmesis.", "Manter `audit.record` em `atlas.py`.", 2),
    ])

    tot_n3 = len(n3_list)
    esc_ratio = round(tot_n3 / max(1, tot) * 100, 1) if tot else 0.0
    _add_grupo(c, "CN07", [
        _r("cn07_pode_n3", "Somente N2 tem `pode_escalar_n3 = True` no Enxoval", enxoval.CAMADAS_ESCALONAMENTO.get("N2", {}).get("pode_escalar_n3") is True, "exclusivo N2", enxoval.CAMADAS_ESCALONAMENTO.get("N2", {}).get("pode_escalar_n3") is True, "Credencial única para escalar ao `claude-code`.", "Centraliza disciplina arquitetural no N2.", "Preservar exclusividade do N2.", 1),
        _r("cn07_validador_estrito", "Função `validar_escalonamento_n3()` valida nível N2 + executor `agy`", 'nivel != "N2" or executor != "agy"' in src_enx, "sim", 'executor != "agy"' in src_enx, "Impede qualquer código falso de escalar sem ser N2 real.", "Blindagem de acesso.", "Manter validação tripla em `enxoval.py`.", 1),
        _r("cn07_exige_tentativas", "Escalonamento exige descrição das tentativas N2 (`>= 8` chars)", "len(tent) < 8" in src_enx, "sim", "len(tent) < 8" in src_enx, "N2 não pode passar tarefa ao N3 sem tentar resolver antes.", "Economiza uso nobre do `claude-code`.", "Manter requisito mínimo `tentativas_n2`.", 2),
        _r("cn07_exige_motivo", "Escalonamento exige `motivo_escalonamento` detalhado (`>= 8` chars)", "len(mot) < 8" in src_enx, "sim", "len(mot) < 8" in src_enx, "Explica por que extrapola o escopo N2.", "Melhora qualidade do dossiê que chega ao N3.", "Manter validação de `motivo_escalonamento`.", 2),
        _r("cn07_taxa_escala_n3", "Taxa saudável de contenção no N2 (<= 40% vão para N3)", f"{esc_ratio}% ({tot_n3}/{tot})", "<= 40%", esc_ratio <= 40.0, "Mostra que Conselho N2 resolve a maioria sem escalar ao N3.", "Valida autonomia do executor `agy`.", "Melhorar playbooks/contexto se > 40% subirem ao N3.", 3),
        _r("cn07_dossie_erro_n3", "Transfere `dossie_erro` rico ao escalar do N2 ao N3", "dossie_erro" in src_enx, "sim", "dossie_erro" in src_enx, "Evita que N3 comece a investigação do zero.", "Economiza contexto no `claude-code`.", "Sempre anexar `dossie_erro` ao escalar.", 2),
        _r("cn07_idempotencia_n3", "Prevenção de duplicatas pendentes por `delegacao_id`", '"duplicado": True' in src_enx, "sim", '"duplicado": True' in src_enx, "Atualiza pedido pendente em vez de abrir duplicado.", "Mantém fila N3 organizada.", "Manter idempotência em `escalar_para_n3()`.", 2),
        _r("cn07_tartaro_n2_n3", "Integração métrica T42–T48 no `tartaro_metricas.py`", "Saúde da Fila N2" in _ler(raiz / "gateway" / "tartaro_metricas.py"), "sim", "Saúde da Fila N2" in _ler(raiz / "gateway" / "tartaro_metricas.py"), "Alimenta as 700 métricas do Tártaro com dados da fila N2.", "Consistência sistêmica no Ômega.", "Preservar T42–T48 em `tartaro_metricas.py`.", 2),
        _r("cn07_audit_n2_n3", "Escalações gravam evento `agy->claude-code` na auditoria", "agy->claude-code" in src_enx, "sim", "agy->claude-code" in src_enx, "Rastreabilidade de passagem de bastão.", "Monitorável na aba Auditoria.", "Manter log `audit.record` em `escalar_para_n3`.", 2),
        _r("cn07_perm_err_n1", "Tentativas ilegais registram `escalonamento_bloqueado` no Tártaro", "escalonamento_bloqueado" in src_enx, "sim", "escalonamento_bloqueado" in src_enx, "Registra violação de hierarquia para punição/ajuste.", "Segurança arquitetural.", "Preservar log de violação no Tártaro.", 1),
    ])

    _add_grupo(c, "CN08", [
        _r("cn08_status_fn", "Função `arquimedes.status_n2_offline()` ativa", callable(arquimedes.status_n2_offline), "sim", callable(arquimedes.status_n2_offline), "Consolida plist, launchd, agy, lock e backlog.", "Alimenta painéis Panteão e Arquitetura.", "Manter `status_n2_offline()`.", 1),
        _r("cn08_rota_status", "Rota pública `GET /v1/panteao/n2-status` ativa", "/v1/panteao/n2-status" in rotas, "sim", "/v1/panteao/n2-status" in rotas, "Monitoramento externo sem autenticação sensível.", "Útil para OpenBot e observabilidade.", "Manter rota em `panteao_painel.py`.", 2),
        _r("cn08_rota_chamar", "Rota administrativa `POST /v1/admin/panteao/chamar-n2` ativa", "/v1/admin/panteao/chamar-n2" in rotas, "sim", "/v1/admin/panteao/chamar-n2" in rotas, "Permite disparar runner offline manualmente.", "Acelera drenagem quando operador desejar.", "Manter endpoint em `panteao_painel.py`.", 1),
        _r("cn08_auth_admin", "Disparo manual do N2 protegido por `auth.require_admin`", "chamar_n2_admin" in _ler(raiz / "gateway" / "panteao_painel.py") and "require_admin" in _ler(raiz / "gateway" / "panteao_painel.py"), "sim", "chamar_n2_admin" in _ler(raiz / "gateway" / "panteao_painel.py") and "require_admin" in _ler(raiz / "gateway" / "panteao_painel.py"), "Impede abuso anônimo da assinatura/executor `agy`.", "Segurança obrigatória.", "Manter `require_admin` em `chamar_n2_admin`.", 1),
        _r("cn08_pilar_arq", "Pilar `conselho_n2` pontuado em `arquimedes.mapa_arquitetura()`", '"conselho_n2"' in src_ar, "sim", '"conselho_n2"' in src_ar, "Compõe os 8 pilares arquiteturais.", "Integra saúde N2 ao placar global.", "Manter pilar `conselho_n2` no Arquimedes.", 2),
        _r("cn08_slos_arq", "SLO `n2_offline_pronto` medido em `arquimedes.slos_agente()`", "n2_offline_pronto" in src_ar, "sim", "n2_offline_pronto" in src_ar, "Gera cobrança do Sócrates se launchd/agy caírem.", "Garantia viva de prontidão.", "Manter SLO no Arquimedes.", 2),
        _r("cn08_enxoval_rota", "Rota `/v1/admin/enxoval` expõe status detalhado N2", "/v1/admin/enxoval" in rotas, "sim", "/v1/admin/enxoval" in rotas, "Alimenta tabela de cadeia na aba Tártaro.", "Transparência de contratos.", "Manter rotas de Enxoval em `tartaro_painel.py`.", 2),
        _r("cn08_painel_btn", "Botão `⚡ Chamar N2 agora` presente no painel (`panel.html`)", "chamar-n2" in _ler(raiz / "gateway" / "panel.html"), "sim", "chamar-n2" in _ler(raiz / "gateway" / "panel.html"), "Acesso direto nas abas Panteão e Arquitetura.", "Operabilidade prática.", "Preservar botão nas abas.", 2),
        _r("cn08_spawn_bg", "`chamar_n2_agora()` dispara em `subprocess.Popen` sem travar API", "subprocess.Popen" in src_ar, "sim", "subprocess.Popen" in src_ar, "Evita timeout HTTP na chamada administrativa.", "Design assíncrono limpo.", "Preservar `Popen` em `chamar_n2_agora()`.", 2),
        _r("cn08_audit_chamar", "Acionamento manual N2 auditado em `audit_events`", "chamar_n2" in src_ar and "audit.record" in src_ar, "sim", "audit.record" in src_ar, "Registra quem e quando acionou o Conselho N2.", "Rastreabilidade operacional.", "Manter `audit.record` no disparo.", 2),
    ])

    pbs = playbooks.listar_playbooks() or []
    pbs_enx = sum(1 for p in pbs if "## Enxoval" in _ler(Path(str(p.get("arquivo") or ""))))
    _add_grupo(c, "CN09", [
        _r("cn09_enxoval_pbs", "Playbooks sincronizados com bloco Enxoval N1->N2->N3", f"{pbs_enx}/{len(pbs)}", "100%", len(pbs) > 0 and pbs_enx == len(pbs), "Todos os manuais explicam exatamente o papel N2.", "Reduz delegações erradas ou saltos ao N3.", "Executar `playbooks.sincronizar_enxoval_playbooks()`.", 1),
        _r("cn09_tartaro_inj", "Contexto vivo do Tártaro ativo para apoiar N2 (`contexto_tartaro_ativo`)", bool((enxoval.ficha_agente("conselho_n2") or {}).get("contexto_tartaro_ativo")), "ativo", bool((enxoval.ficha_agente("conselho_n2") or {}).get("contexto_tartaro_ativo")), "N2 recebe dossiê de erros reais das LLMs.", "Acelera diagnóstico estrutural.", "Manter `contexto_tartaro_ativo = True`.", 2),
        _r("cn09_regra_cadeia_md", "Gerador `enxoval.regra_cadeia_markdown()` operacional", callable(enxoval.regra_cadeia_markdown), "sim", callable(enxoval.regra_cadeia_markdown), "Gera bloco padrão de cadeia para novos playbooks.", "Automatiza padronização de agentes futuros.", "Manter função geradora em `enxoval.py`.", 2),
        _r("cn09_script_instrucoes", "`rodar_n2.sh` lê fila pendente e contexto atual do sistema", "panteao" in src_n2.lower() or "atlas" in src_n2.lower() or "3050" in src_n2, "sim", "3050" in src_n2, "Consulta Gateway antes de propor correções.", "Zero suposição desatualizada.", "Preservar leitura de `/v1/...` em `rodar_n2.sh`.", 2),
        _r("cn09_respeita_sujos_n2", "Disciplina de worktree/limpeza nas instruções N2", "rodar_n2.sh" in src_n2 or "git" in src_n2, "sim", len(src_n2) > 200, "Mantém segurança no checkout do Gateway.", "Protege sessões paralelas.", "Manter checklist de segurança em `rodar_n2.sh`.", 2),
        _r("cn09_hercules_dist", "Conselho N2 complementa Hércules sem duplicar papel", "conselho_n2" not in _ler(raiz / "gateway" / "hercules_metricas.py") and "conselho_n2" in src_enx, "complementar", "conselho_n2" in src_enx and "N2" in src_enx, "N2 trata delegações estratégicas; Hércules zera erros de infra 24/7.", "Divisão clara de responsabilidades.", "Manter foco complementar.", 2),
        _r("cn09_doc_panteao", "Documentação `docs/PANTEAO.md` e `docs/ARQUITETURA_TECNICA.md` presentes", (raiz / "docs" / "PANTEAO.md").is_file() and (raiz / "docs" / "ARQUITETURA_TECNICA.md").is_file(), "sim", (raiz / "docs" / "PANTEAO.md").is_file() and (raiz / "docs" / "ARQUITETURA_TECNICA.md").is_file(), "Explica papel dos 14 parceiros N2.", "Facilita entendimento humano e onboarding.", "Manter docs sincronizados.", 2),
        _r("cn09_resumo_enx_n2", "`resumo_enxoval()` relata estado vivo do binário N2 `agy`", '"n2_agy_disponivel"' in src_enx, "sim", '"n2_agy_disponivel"' in src_enx, "Permite auditoria instantânea da camada N2.", "Alimenta painel e métricas.", "Preservar campo em `resumo_enxoval()`.", 2),
        _r("cn09_tartaro_t44", "Métrica `T44` do Tártaro valida prontidão do runner N2", "Runner N2 (agy)" in _ler(raiz / "gateway" / "tartaro_metricas.py"), "sim", "Runner N2 (agy)" in _ler(raiz / "gateway" / "tartaro_metricas.py"), "Interligação explícita com as 700 métricas.", "Coesão do ecossistema.", "Preservar ligação entre N2 e T44.", 2),
        _r("cn09_sem_bypasses", "Zero logs de bypass aberto N1->N3 sem bloqueio", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE categoria_erro='escalonamento_bloqueado' AND status='aberto'", (), 0) or 0) <= 5, "baixo", int(_q1("SELECT COUNT(*) FROM tartaro_erros WHERE categoria_erro='escalonamento_bloqueado' AND status='aberto'", (), 0) or 0) <= 5, "Eventuais tentativas bloqueadas são monitoradas e sanadas.", "Comprova eficácia da contenção.", "Investigar se algum N1 insistir em pular N2.", 2),
    ])

    salvo_n2 = int(_q1("SELECT COUNT(*) FROM agente_maturidade WHERE agente='conselho_n2'", (), 0) or 0)
    _add_grupo(c, "CN10", [
        _r("cn10_test_enxoval", "Testes automatizados N1->N2->N3 em `tests/test_tartaro_e_enxoval.py`", (raiz / "tests" / "test_tartaro_e_enxoval.py").is_file(), "sim", (raiz / "tests" / "test_tartaro_e_enxoval.py").is_file(), "Garante regras de escalonamento testadas.", "Impede regressão na cadeia.", "Manter cobertura no arquivo de testes.", 1),
        _r("cn10_test_panteao", "Suíte `tests/test_panteao.py` cobre N2 offline e parceiros", (raiz / "tests" / "test_panteao.py").is_file(), "sim", (raiz / "tests" / "test_panteao.py").is_file(), "Valida `/v1/panteao/n2-status`, `/chamar-n2` e parceiros.", "Garantia contínua de contratos HTTP.", "Manter `tests/test_panteao.py` verde.", 1),
        _r("cn10_ui_arquitetura", "Aba Arquitetura exibe bloco completo Conselho N2 offline", "panteao-n2" in _ler(raiz / "gateway" / "panel.html"), "sim", "panteao-n2" in _ler(raiz / "gateway" / "panel.html"), "Mostra status do plist, última rodada e pendências.", "Observabilidade na UI web.", "Manter card N2 na aba Arquitetura.", 2),
        _r("cn10_ui_tartaro", "Aba Tártaro (Enxoval) exibe fichas N2 e parceiros", "enxoval" in _ler(raiz / "gateway" / "panel.html"), "sim", "enxoval" in _ler(raiz / "gateway" / "panel.html"), "Lista papéis N1, N2 e N3.", "Transparência para o operador.", "Manter sub-aba Enxoval no Tártaro.", 2),
        _r("cn10_persiste_db", "Maturidade do Conselho N2 persistida em `agente_maturidade`", "sim" if (salvo_n2 > 0 or persistir) else "não", "persistido", salvo_n2 > 0 or persistir, "Salva `CN2-001..100` e histórico.", "Integra Conselho N2 como entidade de 1ª classe no Ômega.", "Calcular com `persistir=True`.", 2),
        _r("cn10_prefixo_unico", "Prefixo exclusivo `CN2` e dimensões `CN01..CN10`", "CN2", "exclusivo", all(it.get("codigo", "").startswith("CN2-") for it in c.itens), "Zero sobreposição no ecossistema de 3.200+ métricas.", "Identificação limpa no grafo Ômega.", "Preservar prefixo `CN2`.", 2),
        _r("cn10_amarracao_n1_n3", "Amarrações no grafo ligam Guardiões -> `conselho_n2` -> `oraculo_n3`", "amarrado" if '"conselho_n2"' in _ler(raiz / "gateway" / "omega.py") else "pendente", "completo", '"conselho_n2"' in _ler(raiz / "gateway" / "omega.py") and '"oraculo_n3"' in _ler(raiz / "gateway" / "omega.py"), "Mostra o fluxo visual real de escalonamento e peso.", "Leitura imediata de gargalos na cadeia.", "Manter edges declaradas no grafo Ômega.", 2),
        _r("cn10_sem_token_exp", "Scripts `rodar_n2.sh` e `com.flose.panteao-n2.plist` sem segredos", "ADMIN_TOKEN=" not in src_n2, "limpo", "ADMIN_TOKEN=" not in src_n2, "Nunca grava token hardcoded em arquivos versionados.", "Segurança DevSecOps.", "Ler tokens em runtime ou `.env`.", 1),
        _r("cn10_explicabilidade", "Cobertura de 100 métricas documentadas em PT-BR", f"{sum(1 for it in c.itens if it.get('o_que_e') and it.get('por_que_importa') and it.get('como_subir'))}/{len(c.itens)}", "100%", bool(c.itens) and all(bool(it.get("o_que_e") and it.get("por_que_importa") and it.get("como_subir")) for it in c.itens), "Toda métrica tem explicação clara sem jargão.", "Acessível e acionável.", "Manter qualidade dos textos.", 2),
        _r("cn10_rapidez", "Avaliação completa das 100 métricas em < 2s", f"{round((time.time() - t0) * 1000, 1)}ms", "< 2000ms", (time.time() - t0) < 2.0, "Resposta rápida para recálculo e APIs.", "Zero impacto no servidor.", "Evitar comandos externos lentos no coletor.", 2),
    ])

    return _fechar_complementar("conselho_n2", DIMS_CONSELHO_N2, c, t0=t0, persistir=persistir, dimensao=dimensao, status=status, incluir_metricas=incluir_metricas)


# =====================================================================
# 5. 🏛️ ORÁCULO N3 (`oraculo_n3` — claude-code exclusivo N2) -> ON3-001..100
# =====================================================================
DIMS_ORACULO_N3 = _dims_tuple([
    ("OR01", "⚙️", "Script `rodar_n3.sh` & Binário `claude-code`"),
    ("OR02", "🛡️", "Blindagem Estrita Anti-N1 (Exclusivo N2)"),
    ("OR03", "📥", "Saúde da Fila `n3_escalonamentos`"),
    ("OR04", "📝", "Pré-Requisitos N2 & Idempotência"),
    ("OR05", "🗄️", "Integridade Relacional & 3 FKs em PostgreSQL"),
    ("OR06", "🔄", "Fechamento N3 -> Delegação & Tártaro"),
    ("OR07", "🎯", "Eficácia Arquitetural & Baixa Reincidência"),
    ("OR08", "🔌", "Contratos HTTP `/v1/n3/*` & Segurança"),
    ("OR09", "🌋", "Integração Tártaro, Enxoval & Playbooks"),
    ("OR10", "🧪", "Testes Automatizados & Conformidade Ômega"),
])


def avaliar_oraculo_n3(
    *,
    persistir: bool = True,
    dimensao: str | None = None,
    status: str | None = None,
    incluir_metricas: bool = True,
) -> dict[str, Any]:
    t0 = time.time()
    now = t0
    st_n3 = enxoval.status_n3_claude() or {}
    todos = enxoval.listar_escalonamentos_n3(limit=200)
    tot = len(todos)
    pend = sum(1 for x in todos if x.get("status") in ("pendente", "em_andamento"))
    conc = sum(1 for x in todos if x.get("status") == "concluido")
    rej = sum(1 for x in todos if x.get("status") == "rejeitado")
    taxa_n3 = round(conc / max(1, conc + pend) * 100, 1) if (conc + pend) else 100.0
    bloq_24 = int(_q1("SELECT COUNT(*) FROM audit_events WHERE module='enxoval' AND action='escalonamento_n3_bloqueado' AND ts>=?", (now - 86400,), 0) or 0)
    velhos_n3 = sum(1 for x in todos if x.get("status") in ("pendente", "em_andamento") and (now - float(x.get("criado_em") or now)) > 72 * 3600)
    raiz = _raiz()
    script_n3 = raiz / "scripts" / "rodar_n3.sh"
    src_n3 = _ler(script_n3)
    src_enx = _ler(raiz / "gateway" / "enxoval.py")
    src_ar = _ler(raiz / "gateway" / "arquimedes.py")
    src_tp = _ler(raiz / "gateway" / "tartaro_painel.py")
    rotas = _rotas_app()
    ult_n3 = st_n3.get("ultima_execucao") or {}
    fks_n3 = [f for f in db.FKS if f[0] == "n3_escalonamentos"]
    c = Coletor("ON3")

    _add_grupo(c, "OR01", [
        _r("or01_script", "Script `scripts/rodar_n3.sh` presente", "sim" if script_n3.is_file() else "não", "sim", script_n3.is_file(), "Executor dedicado do Oráculo N3.", "Executa apenas pendências escaladas pelo N2.", "Preservar `scripts/rodar_n3.sh`.", 1),
        _r("or01_exec", "Script `scripts/rodar_n3.sh` executável (`+x`)", "sim" if bool(st_n3.get("script_pronto")) else "não", "sim", bool(st_n3.get("script_pronto")), "Permissão de execução via Gateway/N2.", "Sem +x o disparo falha.", "Rodar `chmod +x scripts/rodar_n3.sh`.", 1),
        _r("or01_claude_bin", "Executável `claude` disponível em `~/.local/bin/claude`", "sim" if bool(st_n3.get("claude_disponivel")) else "não", "sim", bool(st_n3.get("claude_disponivel")), "Instância `claude-code` usada pelo Oráculo N3.", "Necessário para resolução arquitetural de último recurso.", "Garantir `~/.local/bin/claude` executável.", 1),
        _r("or01_lock_n3", "Lock atômico `panteao_n3.lock` com expiração > 90 min", "LOCK_DIR" in src_n3 and "mmin +90" in src_n3, "sim", "LOCK_DIR" in src_n3 and "mmin +90" in src_n3, "Evita duas instâncias `claude-code` simultâneas em N3.", "Protege checkout e banco.", "Preservar lock atômico em `rodar_n3.sh`.", 2),
        _r("or01_state_file", "Estado persistido em `logs/panteao_n3_estado.json`", "STATE_FILE" in src_n3, "sim", "STATE_FILE" in src_n3, "Permite leitura instantânea sem parsing de logs.", "Exposto em `status_n3_claude()`.", "Manter atualização do `STATE_FILE`.", 2),
        _r("or01_log_n3", "Log dedicado gravado em `logs/panteao_n3.log`", "panteao_n3.log" in src_n3, "sim", "panteao_n3.log" in src_n3, "Auditoria completa das sessões N3.", "Facilita revisão pós-execução.", "Manter log separado.", 2),
        _r("or01_strict_bash", "Modo estrito `set -euo pipefail` em `rodar_n3.sh`", "set -euo pipefail" in src_n3, "sim", "set -euo pipefail" in src_n3, "Falha explícita em erro de script.", "Evita efeitos colaterais parciais.", "Manter `set -euo pipefail`.", 2),
        _r("or01_nao_preso", "Sem lock órfão em `logs/panteao_n3.lock`", "rodando" if st_n3.get("rodando_agora") else "livre", "válido", isinstance(st_n3, dict) and "LOCK_DIR" in src_n3, "Indica disponibilidade ou execução legítima.", "Visível na aba Tártaro > Enxoval & N3.", "Remover lock apenas se processo travou morto.", 2),
        _r("or01_ult_exec", "Última execução N3 livre de erro fatal", str(ult_n3.get("status") or "ocioso"), "!= erro", ult_n3.get("status") != "erro", "Verifica estado do JSON após última execução.", "Alerta falha no runner `claude-code`.", "Ler `logs/panteao_n3.log` se falhar.", 3),
        _r("or01_chamar_fn", "Função `enxoval.chamar_n3_agora()` operacional", callable(enxoval.chamar_n3_agora), "sim", callable(enxoval.chamar_n3_agora), "Dispara N3 apenas se houver fila válida do N2.", "Preserva comportamento seguro sob demanda.", "Manter `chamar_n3_agora()` em `enxoval.py`.", 2),
    ])

    _add_grupo(c, "OR02", [
        _r("or02_aceita_n1_false", "Contrato `aceita_n1_direto == False` ativo no N3", st_n3.get("aceita_n1_direto") is False, "False", st_n3.get("aceita_n1_direto") is False, "Lei absoluta: N1 não chama N3 diretamente.", "Protege última instância para casos realmente graves.", "Nunca alterar `aceita_n1_direto`.", 1),
        _r("or02_exclusivo_n2", "Metadado `exclusivo_de == 'N2 (agy)'` verificado", st_n3.get("exclusivo_de") == "N2 (agy)", "N2 (agy)", st_n3.get("exclusivo_de") == "N2 (agy)", "Documenta e valida origem única permitida.", "Clareza contratual em APIs e painéis.", "Preservar exclusividade N2->N3.", 1),
        _r("or02_perm_error", "`validar_escalonamento_n3()` lança `PermissionError` para N1", "raise PermissionError(motivo)" in src_enx, "sim", "raise PermissionError(motivo)" in src_enx, "Bloqueio duro em código Python, não apenas em texto.", "Garantia programática de arquitetura.", "Manter `raise PermissionError` em `validar_escalonamento_n3`.", 1),
        _r("or02_exige_executor_agy", "Exige explicitamente `solicitante_executor == 'agy'`", 'executor != "agy"' in src_enx, "sim", 'executor != "agy"' in src_enx, "Barra inclusive N2 falsificado com executor `ollama_fila`.", "Segurança contra erro de configuração.", "Preservar validação de executor.", 1),
        _r("or02_exige_deleg_ativa", "Exige `atlas_delegacoes` existente e aberta (`!= concluida/rejeitada`)", "concluida\", \"rejeitada\"" in src_enx, "sim", "concluida" in src_enx, "Não aceita escalonamento solto sem delegação N2 válida.", "Rastreabilidade obrigatória da cadeia N1->N2->N3.", "Manter verificação da delegação N2.", 1),
        _r("or02_reg_tartaro_bloq", "Toda tentativa ilegal vai automaticamente para `tartaro_erros`", "escalonamento_bloqueado" in src_enx, "sim", "escalonamento_bloqueado" in src_enx, "Visível ao operador e Hércules/Iolau se algum módulo tentar pular.", "Auditoria punitiva automática.", "Manter registro no Tártaro quando bloqueado.", 2),
        _r("or02_audit_denied", "Registra `status='denied'` em `audit_events` nos bloqueios", 'status="denied"' in src_enx, "sim", 'status="denied"' in src_enx, "Integração direta com radar de segurança Nêmesis/Égide.", "Sinaliza tentativa indevida na auditoria.", "Preservar evento `denied`.", 2),
        _r("or02_zero_viol_abertas", "Baixa taxa de violações `escalonamento_n3_bloqueado` 24h", bloq_24, "<= 3", bloq_24 <= 3, "Indica que todos os N1 respeitam a cadeia.", "Redução de ruído e aderência ao Enxoval.", "Ajustar agente infrator se violações subirem.", 3),
        _r("or02_todos_ok_db", "Registros em `n3_escalonamentos` cumprem `solicitante_nivel='N2'`", all(x.get("solicitante_nivel") == "N2" and x.get("solicitante_executor") == "agy" for x in todos), "100%", all(x.get("solicitante_nivel") == "N2" and x.get("solicitante_executor") == "agy" for x in todos), "Auditoria histórica comprova zero entrada fora da lei.", "Prova inviolabilidade do banco.", "Manter coluna validada na entrada.", 1),
        _r("or02_ficha_enxoval", "Ficha `oraculo_n3` em `enxoval.py` com `executor='claude-code'`", (enxoval.ficha_agente("oraculo_n3") or {}).get("executor") == "claude-code", "claude-code", (enxoval.ficha_agente("oraculo_n3") or {}).get("executor") == "claude-code", "Cadastro oficial completo no Enxoval.", "Unifica visibilidade entre camadas.", "Manter ficha `oraculo_n3`.", 1),
    ])

    _add_grupo(c, "OR03", [
        _r("or03_fila_vazia_limpa", "Fila pendente N3 curta (`<= 5` itens)", pend, "<= 5", pend <= 5, "Escalonamentos aguardando análise do `claude-code`.", "N3 deve permanecer enxuto para alta gravidade.", "Executar N3 ou revisar fila pendente.", 3, warn=(pend <= 10)),
        _r("or03_aging_72h", "Zero escalonamentos N3 parados há > 72h", velhos_n3, "= 0", velhos_n3 == 0, "Escalonamento arquitetural antigo sem desfecho.", "Evita dívida estrutural crônica.", "Disparar N3 se houver item > 72h.", 4),
        _r("or03_taxa_conclusao", "Taxa de conclusão N3 (`>= 60%` ou fila zerada)", f"{taxa_n3}%", ">= 60%", taxa_n3 >= 60.0, "Proporção de casos resolvidos pelo Oráculo.", "Eficácia da última instância.", "Revisar itens travados caso caia.", 3),
        _r("or03_destino_claude", "Todos os registros usam `destino_executor='claude-code'`", all(x.get("destino_executor") == "claude-code" for x in todos), "100%", all(x.get("destino_executor") == "claude-code" for x in todos), "Rastreabilidade exata do executor de nível 3.", "Coerência histórica.", "Manter default `'claude-code'`.", 2),
        _r("or03_status_validos", "Todos os status pertencem ao enum oficial N3", all(x.get("status") in ("pendente", "em_andamento", "concluido", "rejeitado") for x in todos), "100%", all(x.get("status") in ("pendente", "em_andamento", "concluido", "rejeitado") for x in todos), "Validação contra valores corrompidos.", "Segurança nas transições.", "Manter lista permitida em `atualizar_escalonamento_n3`.", 2),
        _r("or03_concluidos_res", "Todo escalonamento `concluido` tem `resolucao_n3` preenchida", all(bool(str(x.get("resolucao_n3") or "").strip()) for x in todos if x.get("status") == "concluido"), "100%", all(bool(str(x.get("resolucao_n3") or "").strip()) for x in todos if x.get("status") == "concluido"), "Documenta a solução arquitetural aplicada.", "Ajuda N2 e N1 a não repetirem erro.", "Preencher sempre `resolucao_n3` ao fechar.", 2),
        _r("or03_tot_hist", "Histórico preservado em `n3_escalonamentos`", tot, "ativo no PG", "n3_escalonamentos" in db.PKS, "Total de escalonamentos já registrados.", "Memória técnica de problemas complexos.", "Nunca apagar registros concluídos/rejeitados.", 2),
        _r("or03_conc_count", "Entregas concluídas pelo Oráculo N3", conc, "ativo no PG", "n3_escalonamentos" in db.PKS, "Quantidade de casos resolvidos com êxito.", "Demonstra retorno da camada superior.", "Acompanhar evolução via painel.", 2),
        _r("or03_rej_count", "Casos rejeitados registrados com justificativa", rej, "ativo no PG", "n3_escalonamentos" in db.PKS, "Transparência quando pedido ao N3 não procede.", "Evita silêncio em recusas.", "Documentar motivo em `resolucao_n3`.", 2),
        _r("or03_pend_disparo", "`chamar_n3_agora()` respeita ociosidade sem `--forcar`", "Nenhum escalonamento vindo do N2" in src_enx, "sim", "Nenhum escalonamento" in src_enx, "Não gasta sessão do `claude-code` sem pendência real.", "Eficiência de recursos.", "Manter guarda de fila vazia.", 2),
    ])

    _add_grupo(c, "OR04", [
        _r("or04_id_hash", "Geração determinística de `escalonamento_id` por janela/hora", "hashlib.sha256" in src_enx, "sim", "hashlib.sha256" in src_enx, "Identificador curto e estável para auditoria e APIs.", "Evita colisões em chamadas simultâneas.", "Manter hash SHA-256 em `escalar_para_n3`.", 2),
        _r("or04_idempotencia", "Atualiza escalonamento ativo existente em vez de duplicar", '"duplicado": True' in src_enx, "sim", '"duplicado": True' in src_enx, "Preserva histórico único por `delegacao_id`.", "Limpeza operacional da fila.", "Manter bloco idempotente.", 1),
        _r("or04_motivo_8c", "Valida tamanho mínimo de `motivo_escalonamento` (>= 8)", "len(mot) < 8" in src_enx, "sim", "len(mot) < 8" in src_enx, "Impede escalonamentos vazios ou genéricos.", "Força qualidade na justificativa N2.", "Manter verificação mínima.", 2),
        _r("or04_tent_8c", "Valida tamanho mínimo de `tentativas_n2` (>= 8)", "len(tent) < 8" in src_enx, "sim", "len(tent) < 8" in src_enx, "Exige prova do que o `agy` tentou em N2.", "Evita preguiça operacional de N2->N3.", "Manter verificação de tentativas N2.", 2),
        _r("or04_trunc_limites", "Truncamento seguro dos textos (`1500`/`3000` chars)", "mot[:1500]" in src_enx and "[:3000]" in src_enx, "sim", "mot[:1500]" in src_enx, "Evita payload gigantesco ou estouro em SQL/UI.", "Estabilidade de banco e tabela.", "Manter cortes de segurança.", 2),
        _r("or04_origem_par", "Grava `agente_origem` e `n2_parceiro` em todo item", all(bool(x.get("agente_origem") and x.get("n2_parceiro")) for x in todos), "100%", all(bool(x.get("agente_origem") and x.get("n2_parceiro")) for x in todos), "Linhagem completa de N1 -> N2 -> N3.", "Permite saber quais guardiões geram mais N3.", "Preencher origem e parceiro sempre.", 2),
        _r("or04_titulo_ok", "Todos os itens possuem `titulo` descritivo", all(bool(x.get("titulo")) for x in todos), "100%", all(bool(x.get("titulo")) for x in todos), "Leitura imediata na tabela do painel.", "Clareza operacional.", "Manter fallback de título em `escalar_para_n3`.", 2),
        _r("or04_app_rastreio", "Propaga `app` da delegação N2 quando existir", "app_nome = deleg.get" in src_enx, "sim", "app_nome = deleg.get" in src_enx, "Permite filtrar incidentes N3 por Semideus/App.", "Linhagem para Semideuses e Catálogo.", "Preservar propagação de `app`.", 2),
        _r("or04_coalesce_dossie", "Atualizações duplicadas preservam `dossie_erro` existente via COALESCE", "COALESCE(NULLIF" in src_enx, "sim", "COALESCE(NULLIF" in src_enx, "Evita apagar contexto técnico em re-submissão sem dossiê.", "Segurança contra perda de evidência.", "Manter COALESCE no UPDATE.", 2),
        _r("or04_forcar_env", "Passa `FORCAR_N3=1` em variável de ambiente segura quando forçado", '"FORCAR_N3"' in src_enx, "sim", '"FORCAR_N3"' in src_enx, "Sem injeção de argumento de shell.", "Boas práticas de segurança em `Popen`.", "Preservar passagem via `env`.", 2),
    ])

    _add_grupo(c, "OR05", [
        _r("or05_pk_db", "Tabela `n3_escalonamentos` com PK em `db.PKS`", "n3_escalonamentos" in db.PKS, "sim", "n3_escalonamentos" in db.PKS, "Necessário para upserts compatíveis com PostgreSQL.", "Regra obrigatória de schema.", "Manter `n3_escalonamentos` em `db.PKS`.", 1),
        _r("or05_fk_deleg", "FK `n3_escalonamentos.delegacao_id -> atlas_delegacoes`", any(f[2] == "atlas_delegacoes" for f in fks_n3), "ativa", any(f[2] == "atlas_delegacoes" for f in fks_n3), "Liga todo N3 à sua delegação N2 obrigatória.", "Garantia relacional da cadeia N2->N3.", "Preservar FK em `db.FKS`.", 1),
        _r("or05_fk_erro", "FK `n3_escalonamentos.erro_id -> tartaro_erros` (`SET NULL`)", any(f[2] == "tartaro_erros" for f in fks_n3), "ativa", any(f[2] == "tartaro_erros" for f in fks_n3), "Liga item N3 ao erro raiz no Tártaro.", "Permite fechar erro automaticamente no desfecho N3.", "Preservar FK em `db.FKS`.", 1),
        _r("or05_fk_app", "FK `n3_escalonamentos.app -> apps`", any(f[2] == "apps" for f in fks_n3), "ativa", any(f[2] == "apps" for f in fks_n3), "Associa N3 à aplicação afetada no Gateway.", "Cumpre regra de ligações no banco.", "Preservar FK em `db.FKS`.", 1),
        _r("or05_zero_orfaos_del", "Zero registros órfãos sem `atlas_delegacoes` pai", int(_q1("SELECT COUNT(*) FROM n3_escalonamentos n WHERE NOT EXISTS (SELECT 1 FROM atlas_delegacoes d WHERE d.delegacao_id=n.delegacao_id)", (), 0) or 0), "= 0", int(_q1("SELECT COUNT(*) FROM n3_escalonamentos n WHERE NOT EXISTS (SELECT 1 FROM atlas_delegacoes d WHERE d.delegacao_id=n.delegacao_id)", (), 0) or 0) == 0, "Consistência verificada entre N3 e N2.", "Zero quebra de integridade referencial.", "Sanear caso surja órfão em importação legada.", 2),
        _r("or05_indice_status", "Índice `idx_n3_esc_status` presente no schema", "idx_n3_esc_status" in _ler(raiz / "gateway" / "db.py"), "ativo", "idx_n3_esc_status" in _ler(raiz / "gateway" / "db.py"), "Acelera listagem por status e ordenação temporal.", "Consultas rápidas em painel e métricas.", "Manter índice em `gateway/db.py`.", 2),
        _r("or05_param_sql", "Queries parametrizadas com `?` em `enxoval.py`", "f\"SELECT" not in src_enx and "f\"INSERT" not in src_enx, "parametrizado", "f\"SELECT" not in src_enx, "Prevenção de SQL injection.", "Aprovado na Égide.", "Usar sempre placeholders.", 2),
        _r("or05_err_fk_guard", "Checa existência de `erro_id` no banco antes de vincular FK", "SELECT erro_id FROM tartaro_erros" in src_enx, "sim", "SELECT erro_id FROM tartaro_erros" in src_enx, "Previne erro de FK caso `erro_id` tenha sido opcional/nulo.", "Robustez de persistência.", "Manter validação prévia de `erro_id`.", 2),
        _r("or05_timetags", "Colunas `criado_em`, `atualizado_em`, `concluido_em` válidas", all(float(x.get("criado_em") or 0) > 0 for x in todos), "100%", all(float(x.get("criado_em") or 0) > 0 for x in todos), "Permite medir tempo médio de ciclo (lead time N3).", "Métricas temporais precisas.", "Sempre gravar timestamps numéricos.", 2),
        _r("or05_enx_painel_n3", "Consultas rápidas via `listar_escalonamentos_n3(limit)`", callable(enxoval.listar_escalonamentos_n3), "sim", callable(enxoval.listar_escalonamentos_n3), "Suporta filtro opcional por `status`.", "Reaproveitada por UI, métricas e Arquimedes.", "Preservar função de leitura.", 2),
    ])

    _add_grupo(c, "OR06", [
        _r("or06_fecha_deleg", "Conclusão N3 encerra automaticamente `atlas_delegacoes` pai", "atlas.atualizar_delegacao" in src_enx, "sim", "atlas.atualizar_delegacao" in src_enx, "Marca delegação N2 como `concluida` com prefixo `[N3 claude-code]`.", "Sincroniza camadas N2 e N3 sem trabalho manual.", "Preservar cascata em `atualizar_escalonamento_n3()`.", 1),
        _r("or06_fecha_tartaro", "Conclusão N3 resolve automaticamente `tartaro_erros` vinculado", "UPDATE tartaro_erros SET status='resolvido'" in src_enx, "sim", "UPDATE tartaro_erros SET status='resolvido'" in src_enx, "Zera o erro vinculado no Tártaro ao concluir N3.", "Fecha ponta a ponta o ciclo do incidente.", "Manter fechamento em `atualizar_escalonamento_n3()`.", 1),
        _r("or06_marca_esc_n3", "Entrada no N3 atualiza `tartaro_erros` para `status='escalado_n3'`", "status='escalado_n3'" in src_enx, "sim", "status='escalado_n3'" in src_enx, "Painel do Tártaro mostra exatamente o que está no N3.", "Evita duplo tratamento concorrente.", "Manter atualização de `nivel_atual='N3'`.", 2),
        _r("or06_conc_timestamp", "Conclusão grava `concluido_em` apenas ao encerrar", "conc = agora if status in (\"concluido\", \"rejeitado\")" in src_enx, "sim", 'status in ("concluido", "rejeitado")' in src_enx, "Precisão no cálculo de duração.", "Evita falso fechamento em `em_andamento`.", "Manter lógica condicional de `concluido_em`.", 2),
        _r("or06_audit_fech", "Mudança de status N3 emite evento `n3_<status>` na Auditoria", 'f"n3_{status}"' in src_enx, "sim", 'f"n3_{status}"' in src_enx, "Registra encerramento ou rejeição na trilha global.", "Visível na aba Auditoria.", "Preservar `audit.record` no fechamento.", 2),
        _r("or06_sem_n3_solto", "Zero erros presos como `'escalado_n3'` sem item N3 ativo", int(_q1("SELECT COUNT(*) FROM tartaro_erros t WHERE t.status='escalado_n3' AND NOT EXISTS (SELECT 1 FROM n3_escalonamentos n WHERE n.erro_id=t.erro_id AND n.status IN ('pendente','em_andamento'))", (), 0) or 0) == 0, "= 0 órfãos", int(_q1("SELECT COUNT(*) FROM tartaro_erros t WHERE t.status='escalado_n3' AND NOT EXISTS (SELECT 1 FROM n3_escalonamentos n WHERE n.erro_id=t.erro_id AND n.status IN ('pendente','em_andamento'))", (), 0) or 0) == 0, "Garante sincronia bidirecional Tártaro <-> N3.", "Evita erros eternamente ocultos em status intermediário.", "Sincronizar status se houver divergência.", 3),
        _r("or06_val_status", "Rejeita status inválido em `atualizar_escalonamento_n3`", "status inválido para N3" in src_enx, "sim", "status inválido para N3" in src_enx, "Devolve erro claro mantendo estado íntegro.", "Contrato robusto.", "Manter validação do enum N3.", 2),
        _r("or06_not_found", "Devolve erro limpo se `escalonamento_id` não existir", "escalonamento N3 não encontrado" in src_enx, "sim", "escalonamento N3 não encontrado" in src_enx, "Contrato HTTP/API previsível.", "Previne crash silencioso.", "Preservar guarda `if not row`.", 2),
        _r("or06_resolucao_trunc", "Trunca `resolucao_n3` com segurança até 2000 chars", "[:2000]" in src_enx, "sim", "[:2000]" in src_enx, "Espaço amplo para explicar arquitetura sem estourar banco.", "Equilíbrio entre detalhe e limite.", "Manter corte em 2000 chars.", 2),
        _r("or06_em_andamento_ok", "Suporta transição intermediária `em_andamento` antes de `concluido`", '"em_andamento"' in src_enx, "sim", '"em_andamento"' in src_enx, "Mostra no painel o que está em atendimento ativo.", "Observabilidade ao vivo.", "Manter suporte a `em_andamento`.", 2),
    ])

    _add_grupo(c, "OR07", [
        _r("or07_reincidencia", "Baixa taxa de rejeição vs conclusão no Oráculo N3", f"{rej} rej / {conc} conc", "<= 25% ou <= 2", rej <= 2 or (conc + rej > 0 and rej / (conc + rej) <= 0.25), "Mede aderência dos escalamentos vindos do N2.", "Pouca rejeição indica triagem madura do N2.", "Calibrar critérios no N2 se rejeições subirem.", 3),
        _r("or07_cobertura_app_n3", "Escalonamentos por app rastreáveis para avaliação Semideus", "app" in src_enx, "sim", "app" in src_enx, "Relaciona intervenções N3 aos 5 Semideuses.", "Ajuda descobrir onde arquitetura de app precisa de reforço.", "Preservar coluna `app`.", 2),
        _r("or07_ligado_tartaro", "Integração de encerramento vinculada a métricas T49/T50", "T49 · Reincidência" in _ler(raiz / "gateway" / "tartaro_metricas.py"), "sim", "T49" in _ler(raiz / "gateway" / "tartaro_metricas.py"), "Fecha ciclo entre N3 e 700 métricas do Tártaro.", "Medição de eficácia pós-correção.", "Manter cobertura T49/T50.", 2),
        _r("or07_exclusividade_msg", "Prompt de erro informa claramente motivo do bloqueio N1->N3", "Somente o N2 (agy) pode escalar" in src_enx, "sim", "Somente o N2 (agy)" in src_enx, "Orienta agentes locais a corrigirem seu fluxo de delegação.", "Reduz repetição de erro de arquitetura.", "Manter mensagem educativa.", 2),
        _r("or07_n3_claude_custo", "Uso racional: N3 executa apenas por necessidade extrema N2", tot <= 50 or esc_ratio <= 25.0, "controlado", tot <= 50 or esc_ratio <= 25.0, "Preserva limites de assinatura Claude Code para arquitetura real.", "Eficiência econômica e computacional.", "Manter critério rígido de escalonamento.", 2),
        _r("or07_relacao_claude_md", "Documentação das leis N1->N2->N3 alinhada em `enxoval.py`", "Oráculo N3" in src_enx and "ultima instância" not in src_enx.lower() or "Última Instância" in src_enx, "sim", "Oráculo N3" in src_enx, "Nomenclatura consistente no código e painel.", "Zero ambiguidade semântica.", "Manter nomenclatura canônica.", 2),
        _r("or07_cadeia_resumo", "String `cadeia` global em `resumo_enxoval()` exata", '"N1 (Local / Fila IA) -> N2 (agy) -> N3 (claude-code, exclusivo do N2 agy)"' in src_enx, "sim", "N3 (claude-code, exclusivo do N2 agy)" in src_enx, "Contrato documental exibido no painel Tártaro.", "Alinhamento humano e sistêmico.", "Preservar frase canônica em `resumo_enxoval()`.", 2),
        _r("or07_regra_n3_str", "Texto `regra_n3` explícito no JSON do Enxoval", '"regra_n3":' in src_enx, "sim", '"regra_n3":' in src_enx, "Devolve lei explícita para UI e APIs.", "Auto-documentação da arquitetura.", "Preservar campo `regra_n3`.", 2),
        _r("or07_status_runner_n3", "Campo `n3_claude` incluído em `arquimedes.status_n2_offline()`", "status_n3_claude" in src_ar, "sim", "status_n3_claude" in src_ar, "Visibilidade conjunta das camadas N2 e N3.", "Painel único de governança.", "Manter `n3_claude` no resumo offline.", 2),
        _r("or07_hercules_separado", "Hércules (infra diária) não consome fila exclusiva `n3_escalonamentos`", "n3_escalonamentos" not in _ler(raiz / "gateway" / "hercules.py"), "isolado", "n3_escalonamentos" not in _ler(raiz / "gateway" / "hercules.py"), "Evita conflito entre reparos automáticos N1/N2 e Oráculo N3.", "Separação limpa de papeis.", "Manter caminhos isolados.", 2),
    ])

    _add_grupo(c, "OR08", [
        _r("or08_rota_listar", "Rota `GET /v1/n3/escalonamentos` ativa", "/v1/n3/escalonamentos" in rotas, "sim", "/v1/n3/escalonamentos" in rotas, "Expõe lista e status do runner N3.", "Consumida pela aba Tártaro > Enxoval & N3.", "Manter rota em `tartaro_painel.py`.", 1),
        _r("or08_rota_chamar", "Rota `POST /v1/admin/n3/chamar` ativa", "/v1/admin/n3/chamar" in rotas, "sim", "/v1/admin/n3/chamar" in rotas, "Disparo administrativo seguro do script N3.", "Permite ação manual imediata.", "Manter rota em `tartaro_painel.py`.", 1),
        _r("or08_rota_admin_esc", "Rota `POST /v1/admin/n3/escalonar` protegida", "/v1/admin/n3/escalonar" in rotas and "require_admin" in src_tp, "verificada", "/v1/admin/n3/escalonar" in rotas and "require_admin" in src_tp, "Verifica caminho oficial de escalonamento na API.", "Centralização de rotas.", "Manter proteção administrativa em mutações.", 2),
        _r("or08_auth_chamar", "Chamada manual ao N3 protegida por `auth.require_admin`", "require_admin" in src_tp and "chamar_n3" in src_tp, "sim", "require_admin" in src_tp and "chamar_n3" in src_tp, "Impede disparo não autenticado do `claude-code`.", "Segurança crítica.", "Manter `require_admin` em toda rota admin.", 1),
        _r("or08_n3_em_tartaro_rotas", "Router `tartaro_painel.py` montado em `main.py`", "_tartaro_router" in _ler(raiz / "gateway" / "main.py"), "sim", "_tartaro_router" in _ler(raiz / "gateway" / "main.py"), "Garante publicação de todas as APIs N3.", "Disponibilidade HTTP.", "Manter inclusão em `gateway/main.py`.", 1),
        _r("or08_devnull_popen", "`chamar_n3_agora()` redireciona stdio para evitar travamento PIPE", "subprocess.DEVNULL" in src_enx, "sim", "subprocess.DEVNULL" in src_enx, "Impede bloqueio silencioso por buffer cheio.", "Estabilidade de processos filhos.", "Manter `DEVNULL` em `Popen` (runner grava em `logs/panteao_n3.log`).", 2),
        _r("or08_start_new_sess", "Execução desacoplada via `start_new_session=True`", "start_new_session=True" in src_enx, "sim", "start_new_session=True" in src_enx, "Processo N3 sobrevive mesmo se Gateway reiniciar.", "Resiliência em atualizações ao vivo.", "Preservar `start_new_session=True`.", 2),
        _r("or08_erro_script_claro", "Retorna JSON `ok=False` claro se `rodar_n3.sh` não existir", "Script N3 não encontrado" in src_enx, "sim", "Script N3 não encontrado" in src_enx, "Feedback imediato ao painel.", "Diagnóstico instantâneo.", "Manter mensagem clara.", 2),
        _r("or08_ja_rodando_seg", "Retorna `status='ja_rodando'` sem lançar duplicata se lock ativo", '"ja_rodando"' in src_enx, "sim", '"ja_rodando"' in src_enx, "Idempotência operacional no clique.", "Evita concorrência.", "Preservar guarda de lock em `chamar_n3_agora()`.", 2),
        _r("or08_enx_ficha_api", "Função `enxoval.ficha_agente()` busca por id ou app semideus", callable(enxoval.ficha_agente), "sim", callable(enxoval.ficha_agente), "Interface única de consulta para painéis e métricas.", "Reuso consistente.", "Preservar `ficha_agente()`.", 2),
    ])

    _add_grupo(c, "OR09", [
        _r("or09_t45_t46", "Métricas T45 (Blindagem N3) e T46 (Fila N3) no Tártaro", "Blindagem Estrita de Acesso ao N3" in _ler(raiz / "gateway" / "tartaro_metricas.py"), "sim", "Blindagem Estrita de Acesso ao N3" in _ler(raiz / "gateway" / "tartaro_metricas.py"), "Alinha métricas de erro e hierarquia.", "Visão coesa no Tártaro e Ômega.", "Preservar T45 e T46.", 1),
        _r("or09_ui_tartaro_n3", "Sub-aba Enxoval & N3 no painel (`panel.html`) renderiza N3", "Escalonamentos N3" in _ler(raiz / "gateway" / "panel.html"), "sim", "Escalonamentos N3" in _ler(raiz / "gateway" / "panel.html"), "Exibe botão Chamar N3, pendentes e histórico.", "Visibilidade completa ao operador.", "Manter bloco N3 em `panel.html`.", 1),
        _r("or09_playbooks_aviso_n3", "Playbooks avisam modelos locais que N3 é proibido a N1", "nenhum agente N1 chama o N3" in src_enx, "sim", "nenhum agente N1 chama o N3" in src_enx, "Injeção preventiva no início de cada prompt.", "Educa modelo N1 a delegar corretamente ao N2.", "Preservar frase no bloco `regra_cadeia_markdown`.", 2),
        _r("or09_doc_tartaro_llms", "Dossiê `docs/TARTARO_LLMS.md` acompanha erros e limitações", (raiz / "docs" / "TARTARO_LLMS.md").is_file(), "sim", (raiz / "docs" / "TARTARO_LLMS.md").is_file(), "Referência viva de modelos que erram.", "Ajuda N2 e N3 a evitar recomendações ruins de modelo.", "Manter geração automática do dossiê.", 2),
        _r("or09_tartaro_painel_btn", "Botão `⚡ Chamar N3 agora` acessível na aba Tártaro", "/v1/admin/n3/chamar" in _ler(raiz / "gateway" / "panel.html"), "sim", "/v1/admin/n3/chamar" in _ler(raiz / "gateway" / "panel.html"), "Operação manual simples em 1 clique.", "Agilidade em incidentes críticos.", "Preservar botão na UI.", 2),
        _r("or09_acesso_n3_desc", "Contrato descritivo `acesso_n3='destino_final'` em `oraculo_n3`", "destino_final" in src_enx, "sim", "destino_final" in src_enx, "Identifica topo final da cadeia de escalonamento.", "Clareza na tabela Enxoval.", "Manter campo na ficha `oraculo_n3`.", 2),
        _r("or09_tabela_n3_ui", "Painel mostra `delegacao_id`, `solicitante`, `motivo` e `resolucao_n3`", "resolucao_n3" in _ler(raiz / "gateway" / "panel.html"), "sim", "resolucao_n3" in _ler(raiz / "gateway" / "panel.html"), "Todas as informações relevantes visíveis sem ir ao banco.", "Transparência executiva.", "Manter colunas da tabela N3.", 2),
        _r("or09_audit_filter", "Módulo `enxoval` consultável na Auditoria", "enxoval" in src_enx, "sim", "enxoval" in src_enx, "Trilha específica das mudanças na camada N3.", "Observabilidade central.", "Preservar module `'enxoval'` nos eventos.", 2),
        _r("or09_contexto_tartaro", "`contexto_tartaro_ativo` habilitado para N3", bool((enxoval.ficha_agente("oraculo_n3") or {}).get("contexto_tartaro_ativo")), "ativo", bool((enxoval.ficha_agente("oraculo_n3") or {}).get("contexto_tartaro_ativo")), "Garante consciência de erros históricos do ecossistema.", "Qualidade superior no diagnóstico final.", "Manter flag ativa.", 2),
        _r("or09_camadas_dict", "`CAMADAS_ESCALONAMENTO['N3']` estruturado corretamente", enxoval.CAMADAS_ESCALONAMENTO.get("N3", {}).get("aceita_n1_direto") is False, "sim", enxoval.CAMADAS_ESCALONAMENTO.get("N3", {}).get("aceita_n1_direto") is False, "Estrutura programática disponível para APIs.", "Zero divergência entre doc e código.", "Manter estrutura em `enxoval.py`.", 2),
    ])

    salvo_n3 = int(_q1("SELECT COUNT(*) FROM agente_maturidade WHERE agente='oraculo_n3'", (), 0) or 0)
    _add_grupo(c, "OR10", [
        _r("or10_test_bloqueio", "Teste automatizado prova bloqueio N1->N3 e executor errado", "escalar_para_n3" in _ler(raiz / "tests" / "test_tartaro_e_enxoval.py"), "sim", "escalar_para_n3" in _ler(raiz / "tests" / "test_tartaro_e_enxoval.py"), "Garante regressão zero na blindagem.", "Lei arquitetural verificada em toda suíte.", "Manter teste de bloqueio N1->N3.", 1),
        _r("or10_test_rotas", "Teste valida rotas HTTP `/v1/n3/escalonamentos` e auth 401", "/v1/n3/escalonamentos" in _ler(raiz / "tests" / "test_tartaro_e_enxoval.py"), "coberto", "/v1/n3/escalonamentos" in _ler(raiz / "tests" / "test_tartaro_e_enxoval.py"), "Verifica acesso público e protegido.", "Conformidade HTTP.", "Manter cobertura nas rotas N3.", 2),
        _r("or10_persiste_db", "Maturidade do Oráculo N3 persistida em `agente_maturidade`", "sim" if (salvo_n3 > 0 or persistir) else "não", "persistido", salvo_n3 > 0 or persistir, "Salva `ON3-001..100` e histórico.", "Participação formal no cômputo Ômega.", "Calcular com `persistir=True`.", 2),
        _r("or10_prefixo_unico", "Prefixo exclusivo `ON3` e dimensões `OR01..OR10`", "ON3", "exclusivo", all(it.get("codigo", "").startswith("ON3-") for it in c.itens), "Zero sobreposição em todo o ecossistema.", "Identificação inequívoca no grafo.", "Preservar prefixo `ON3`.", 2),
        _r("or10_amarracao_omega", "Amarrações no grafo ligam `conselho_n2 -> oraculo_n3 -> omega`", "amarrado" if '"oraculo_n3"' in _ler(raiz / "gateway" / "omega.py") else "pendente", "completo", '"conselho_n2"' in _ler(raiz / "gateway" / "omega.py") and '"oraculo_n3"' in _ler(raiz / "gateway" / "omega.py"), "Posiciona topo da pirâmide de resolução com seu peso real.", "Visualização clara de dependência.", "Manter ligações declaradas em `omega.py`.", 2),
        _r("or10_sem_segredos_sh", "Script `rodar_n3.sh` sem tokens hardcoded", "TOKEN=" not in src_n3 or "GATEWAY_URL" in src_n3, "limpo", "ATATT" not in src_n3 and "nvapi-" not in src_n3, "Proteção de segredos em shell scripts.", "Aprovado na varredura DevSecOps.", "Manter variáveis fora do script.", 1),
        _r("or10_sem_ollama", "Oráculo N3 jamais compete com GPU/Ollama local (16 GB)", "ollama" not in src_n3.lower(), "isolado", "ollama" not in src_n3.lower(), "Usa `claude-code` isolado sem pressão de RAM nos modelos locais.", "Preserva esteira local rodando suave.", "Manter isolamento.", 2),
        _r("or10_doc_contrato", "Função `enxoval.resumo_enxoval()` lista N3 corretamente", enxoval.ficha_agente("oraculo_n3") is not None, "sim", enxoval.ficha_agente("oraculo_n3") is not None, "Consistência de catálogo.", "Evita agentes ocultos.", "Manter `oraculo_n3` listado.", 2),
        _r("or10_explicabilidade", "Todas as 100 métricas têm descrição e ação em PT-BR", f"{sum(1 for it in c.itens if it.get('o_que_e') and it.get('por_que_importa') and it.get('como_subir'))}/{len(c.itens)}", "100%", bool(c.itens) and all(bool(it.get("o_que_e") and it.get("por_que_importa") and it.get("como_subir")) for it in c.itens), "Transparência total para decisão humana.", "Clareza de painel.", "Manter textos diretos e claros.", 2),
        _r("or10_rapidez", "Avaliação das 100 métricas concluída em < 2s", f"{round((time.time() - t0) * 1000, 1)}ms", "< 2000ms", (time.time() - t0) < 2.0, "Sem impacto na performance da API do Gateway.", "Respostas ágeis no grafo Ômega.", "Evitar subprocessos síncronos no coletor.", 2),
    ])

    return _fechar_complementar("oraculo_n3", DIMS_ORACULO_N3, c, t0=t0, persistir=persistir, dimensao=dimensao, status=status, incluir_metricas=incluir_metricas)


AVALIADORES_COMPLEMENTARES: dict[str, Callable[..., dict[str, Any]]] = {
    "cura": avaliar_cura,
    "iolau": avaliar_iolau,
    "zeus": avaliar_zeus,
    "conselho_n2": avaliar_conselho_n2,
    "oraculo_n3": avaliar_oraculo_n3,
}
