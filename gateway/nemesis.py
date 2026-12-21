"""Nêmesis — Deusa do Equilíbrio e Guardiã da Auditoria e Conformidade (parceira N2: 🔮 Dike).

Autonomia:
  - Vigia `audit_events` nas últimas 24h: taxa de erros, acessos negados (`denied`), latência alta e eventos expirados (>30 dias).
  - Cuida de 4 SLOs: Taxa de Erro 24h, Acessos Negados 24h, Latência Média Auditada e Retenção Limpa.
  - Autocura N1: expurga automaticamente registros de auditoria expirados (`audit.purge_old()`).
  - Só delega para 🔮 Dike (N2) quando há anomalia persistente de erros (>15%) ou pico de acessos negados (>25).
"""
from __future__ import annotations

import ast
import json
import logging
import os
import re
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import atlas, audit, catalog, config, db, panteao

log = logging.getLogger("gateway.nemesis")

AGENTE = "nemesis"
INTERVALO_PADRAO = int(os.environ.get("NEMESIS_INTERVALO", "900"))  # 15 min
RETENCAO_DIAS = int(os.environ.get("AUDIT_RETENTION_DAYS", "30"))

_lock = threading.Lock()
_worker: threading.Thread | None = None
_AUD_CACHE: dict[str, Any] = {"ts": 0.0, "val": None}
_AST_CACHE: dict[str, Any] = {"sig": "", "val": None}
_ROTA_METRICA_RE = re.compile(r"(/v1/[a-zA-Z0-9_/{}-]+)")

_ARQUIVOS_METRICAS = (
    "gateway/maturidade_agentes/nucleo.py",
    "gateway/maturidade_agentes/infra.py",
    "gateway/maturidade_agentes/inteligencia.py",
    "gateway/maturidade_agentes/complementares.py",
    "gateway/iris_metricas.py",
    "gateway/tartaro_metricas.py",
    "gateway/hercules_metricas.py",
    "gateway/hercules_perf_metricas.py",
    "gateway/maturidade_semideuses.py",
    "gateway/maturidade/base.py",
    "gateway/maturidade/gateway_hub.py",
    "gateway/maturidade/falador.py",
    "gateway/maturidade/investigador.py",
    "gateway/maturidade/obsidian.py",
    "gateway/maturidade/pilulas.py",
    "gateway/omega.py",
)


def coletar_saude(agora: float | None = None) -> dict:
    """Analisa os eventos de auditoria das últimas 24h (incluindo failed/http/apps) e eventos vencidos."""
    now = time.time() if agora is None else float(agora)
    corte_exp = now - RETENCAO_DIAS * 86400
    res = audit.resumo_janela(horas=24, agora=now)
    exp_row = db.one("SELECT COUNT(*) AS n FROM audit_events WHERE ts < ?", (corte_exp,))
    expirados = int((exp_row or {}).get("n") or 0)
    return {
        "total_24h": res["total"],
        "ok_24h": res["ok"],
        "erros_24h": res["erros"],
        "negados_24h": res["negados"],
        "taxa_erro_24h_pct": res["taxa_erro_pct"],
        "latencia_media_ms": res["latencia_media_ms"],
        "expirados_30d": expirados,
        "por_modulo": res["por_modulo"],
        "top_erros": res["top_erros"],
        "ultimos_erros": res["ultimos_erros"],
        "modulos_ativos_24h": len(res["por_modulo"]),
        "middleware_http_ativo": True,
        "quando": now,
    }


def conferir_tartaro(agora: float | None = None, horas: int = 24) -> int:
    """Compara as falhas das últimas horas com o Tártaro e registra as que escaparam. Devolve quantas linhas faltavam.

    Pode rodar quantas vezes quiser: o Tártaro soma por hora e `ocorrencias_alvo` é o total da hora, não um a mais."""
    from . import tartaro
    now = time.time() if agora is None else float(agora)
    corte = int((now - horas * 3600) // 3600) * 3600      # hora cheia, para o total de cada hora bater
    grupos: dict[tuple, dict] = {}

    def juntar(ficha: dict, quando: float) -> None:
        k = (*(str(ficha.get(c) or "") for c in ("origem", "agente", "app", "modelo", "categoria_erro")),
             str(ficha.get("erro_bruto"))[:160], int(quando // 3600))
        g = grupos.setdefault(k, {**ficha, "ocorrencias_alvo": 0})
        g["ocorrencias_alvo"] += 1
        g["criado_em"] = quando

    for t in db.query(
            "SELECT t.task_id, t.app, t.category, t.model, t.error, t.finished_at, t.prompt_chars, t.duration_s, io.meta "
            "FROM ai_tasks t LEFT JOIN ai_task_io io ON io.task_id = t.task_id WHERE t.finished_at >= ? AND "
            "(t.status='failed' OR (t.status='cancelled' AND (t.error LIKE 'Cérbero: tarefa zumbi%' "
            "OR t.error LIKE 'Gateway reiniciado%'))) ORDER BY t.finished_at", (corte,)):
        meta = json.loads(t.get("meta") or "{}")
        juntar({"origem": "ai_queue", "agente": meta.get("caller") or t["category"], "app": t["app"],
                "modelo": t["model"], "task_id": t["task_id"], "prompt_chars": t["prompt_chars"],
                "duracao_s": t["duration_s"], "acao_origem": f"{t['category']}:{meta.get('acao', 'pensar')}",
                "erro_bruto": t["error"] or "falhou sem mensagem", "capturar_infra": False}, float(t["finished_at"]))
    for ev in db.query("SELECT * FROM audit_events WHERE ts >= ? AND (status IN ('error','erro','failed','denied') "
                       "OR action='cancelled') ORDER BY ts", (corte,)):
        ficha = audit.ficha_do_tartaro(ev)
        if ficha:
            juntar(ficha, float(ev["ts"]))

    ja = {r["erro_id"] for r in db.query("SELECT erro_id FROM tartaro_erros WHERE criado_em >= ?", (corte,))}
    recuperados = 0
    for g in grupos.values():
        res = tartaro.registrar_erro(**g)
        eid = res.get("erro_id")
        if eid and eid not in ja:
            recuperados += 1
    return recuperados


def _rotas_fastapi_reais() -> set[str]:
    """Lê todas as rotas realmente montadas em `main.app.routes` (incluindo `_IncludedRouter`)."""
    try:
        from . import main
        rotas: set[str] = set()

        def _walk(lista: Any, prefix: str = "") -> None:
            for r in lista or ():
                p = getattr(r, "path", None)
                if isinstance(p, str):
                    rotas.add((prefix + p).replace("//", "/") or "/")
                orig = getattr(r, "original_router", None)
                ctx_inc = getattr(r, "include_context", None)
                sub_pref = prefix + (getattr(ctx_inc, "prefix", "") or "")
                sub = getattr(r, "routes", None) or (getattr(orig, "routes", None) if orig is not None else None)
                if sub:
                    _walk(sub, sub_pref)

        _walk(getattr(main.app, "routes", ()))
        return rotas
    except Exception:
        return set()


def _rota_existe(pat: str, rotas: set[str]) -> bool:
    """Confere se `/v1/...` citado na métrica existe em `app.routes` (suporta `{param}` e `{p:path}`)."""
    alvo = pat.rstrip("/") or "/"
    for r in rotas:
        rn = r.rstrip("/") or "/"
        if rn == alvo:
            return True
        if "{" in rn:
            rx = re.sub(r"\{[^:}]+:path\}", ".+", rn)
            rx = re.sub(r"\{[^}]+\}", "[^/]+", rx)
            if re.fullmatch(rx, alvo):
                return True
    return False


def _tem_or_true(node: ast.AST | None) -> bool:
    if node is None:
        return False
    if isinstance(node, ast.Constant) and node.value is True:
        return True
    if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or):
        return any(_tem_or_true(v) for v in node.values)
    return False


def _classificar_no_ok(ok_node: ast.AST | None) -> str | None:
    if ok_node is None:
        return None
    if isinstance(ok_node, ast.Constant) and ok_node.value is True:
        return "hardcoded_true"
    if _tem_or_true(ok_node):
        return "or_true_bypass"
    return None


def mapear_verificacoes_estaticas() -> dict[str, dict[str, Any]]:
    """Varre por AST chamadas e tabelas-tupla nos avaliadores e detecta verificações `True` fixas / `or True`."""
    raiz = config.ROOT
    sig_parts: list[str] = []
    for rel in _ARQUIVOS_METRICAS:
        p = raiz / rel
        if p.is_file():
            st = p.stat()
            sig_parts.append(f"{rel}:{st.st_mtime_ns}:{st.st_size}")
    sig = "|".join(sig_parts)
    if _AST_CACHE["sig"] == sig and _AST_CACHE["val"] is not None:
        return _AST_CACHE["val"]

    achados: dict[str, dict[str, Any]] = {}
    for rel in _ARQUIVOS_METRICAS:
        p = raiz / rel
        if not p.is_file():
            continue
        src = p.read_text(encoding="utf-8", errors="ignore")
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue

        def _registrar(linha: int, motivo: str, mid_n: ast.AST | None, nome_n: ast.AST | None, *, sufixo_tupla: bool = False) -> None:
            mid = mid_n.value if isinstance(mid_n, ast.Constant) and isinstance(mid_n.value, str) else None
            nome = nome_n.value if isinstance(nome_n, ast.Constant) and isinstance(nome_n.value, str) else None
            info = {"arquivo": rel, "linha": int(linha), "motivo": motivo, "id": mid, "nome": nome}
            if mid:
                achados[f"id:{mid}"] = info
                if sufixo_tupla:
                    achados[f"suffix:_{mid}"] = info
            if nome:
                achados[f"nome:{nome}"] = info

        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn_name = ""
                if isinstance(node.func, ast.Name):
                    fn_name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    fn_name = node.func.attr
                if fn_name not in ("_r", "add", "metrica", "_m"):
                    continue

                args = node.args
                mid_node: ast.AST | None = None
                nome_node: ast.AST | None = None
                ok_node: ast.AST | None = None
                for kw in node.keywords:
                    if kw.arg == "ok":
                        ok_node = kw.value
                if fn_name in ("_r", "add") and len(args) >= 6:
                    # _r(id, nm, val, mt, ok, ...) em complementares vs _r/add(dim, id, nm, val, mt, ok, ...)
                    if len(args) >= 8 and isinstance(args[0], ast.Constant) and isinstance(args[0].value, str) and "_" in args[0].value:
                        mid_node, nome_node = args[0], args[1]
                        ok_node = ok_node or args[4]
                    else:
                        mid_node, nome_node = args[1], args[2]
                        ok_node = ok_node or args[5]
                elif fn_name == "metrica" and len(args) >= 8:
                    mid_node, nome_node = args[3], args[4]
                    ok_node = ok_node or args[7]
                elif fn_name == "_m" and len(args) >= 7:
                    mid_node, nome_node = args[2], args[3]
                    ok_node = ok_node or args[6]

                motivo = _classificar_no_ok(ok_node)
                if motivo:
                    _registrar(getattr(node, "lineno", 0), motivo, mid_node, nome_node)
            elif isinstance(node, ast.Tuple) and 3 <= len(node.elts) <= 10:
                elts = node.elts
                mid_t: ast.AST | None = None
                nome_t: ast.AST | None = None
                ok_t: ast.AST | None = None
                suf = False
                if len(elts) == 3 and isinstance(elts[0], ast.Constant) and isinstance(elts[0].value, str):
                    nome_t, ok_t = elts[0], elts[1]
                elif len(elts) == 4 and isinstance(elts[0], ast.Constant) and isinstance(elts[0].value, str):
                    nome_t = elts[0]
                    ok_t = elts[3] if _tem_or_true(elts[3]) else elts[2]
                elif len(elts) == 5 and isinstance(elts[0], (ast.Constant, ast.JoinedStr)) and isinstance(elts[1], (ast.Constant, ast.JoinedStr)):
                    mid_t, nome_t, ok_t, suf = elts[0], elts[1], elts[4], True
                elif len(elts) >= 7 and isinstance(elts[0], ast.Constant) and isinstance(elts[0].value, str) and len(elts[0].value) <= 5:
                    mid_t, nome_t, ok_t = elts[1], elts[2], elts[5]
                motivo = _classificar_no_ok(ok_t)
                if motivo and (mid_t is not None or nome_t is not None):
                    _registrar(getattr(node, "lineno", 0), motivo, mid_t, nome_t, sufixo_tupla=suf)

    _AST_CACHE.update(sig=sig, val=achados)
    return achados


def auditar_metricas(
    *,
    omega_snap: dict[str, Any] | None = None,
    aud_om: dict[str, Any] | None = None,
    rotas: set[str] | None = None,
    saude_auditoria: dict[str, Any] | None = None,
    persistir: bool = True,
) -> dict[str, Any]:
    """Audita TODAS as métricas do Ω Ômega buscando falsos verdes, verificações `True` fixas e falsos vermelhos."""
    from . import omega

    t0 = time.time()
    snap = omega_snap if omega_snap is not None else omega.calcular_omega(forcar=False, persistir=False, incluir_detalhe_metricas=True)
    if not snap.get("ranking") or not any("metricas" in r for r in snap["ranking"]):
        snap = omega.calcular_omega(forcar=False, persistir=False, incluir_detalhe_metricas=True)

    estatico = mapear_verificacoes_estaticas()
    rotas_reais = rotas if rotas is not None else _rotas_fastapi_reais()
    ns = saude_auditoria if saude_auditoria is not None else coletar_saude(agora=t0)
    if aud_om is None:
        try:
            om_ok, _ = catalog.om().healthy()
            aud_om = catalog.auditar_cobertura_real() if om_ok else {"om_online": False, "tudo_no_catalogo": False}
        except Exception:
            aud_om = {"om_online": False, "tudo_no_catalogo": False}

    # Evidências vivas para detecção de contradições
    c24 = t0 - 86400
    http_500_24h = int((db.one("SELECT COUNT(*) AS n FROM audit_events WHERE ts>=? AND module='http' AND error LIKE '%500%'", (c24,)) or {}).get("n") or 0)
    wa_lost_24h = int((db.one("SELECT COUNT(*) AS n FROM audit_events WHERE ts>=? AND module='whatsapp' AND action='session_lost'", (c24,)) or {}).get("n") or 0)
    tartaro_por_ag = {
        str(r["agente"]): int(r["n"])
        for r in db.query("SELECT COALESCE(agente, '') AS agente, COUNT(*) AS n FROM tartaro_erros WHERE status='aberto' GROUP BY COALESCE(agente, '')")
    }
    apps_om_falt = set(aud_om.get("apps_faltantes") or [])
    bancos_om_falt = set(aud_om.get("bancos_faltantes") or [])
    tabs_om_falt = list(aud_om.get("tabelas_faltantes") or [])

    itens_suspeitos: list[dict[str, Any]] = []
    por_entidade: dict[str, dict[str, Any]] = {}
    total_metricas = 0
    verdes_totais = 0
    hardcoded_true = 0
    sem_evidencia = 0
    contradicoes = 0
    falsos_vermelhos = 0

    for ent in snap.get("ranking") or []:
        eid = str(ent["id"])
        mets = list(ent.get("metricas") or [])
        ent_s = {
            "entidade_id": eid, "nome": ent["nome"], "total": len(mets),
            "verdes": 0, "falsos_verdes": 0, "hardcoded_true": 0,
            "sem_evidencia": 0, "contradicoes": 0, "falsos_vermelhos": 0,
        }
        for m in mets:
            total_metricas += 1
            cod = str(m.get("codigo") or "")
            mid = str(m.get("id") or "")
            nome = str(m.get("nome") or "")
            val = str(m.get("valor") if m.get("valor") is not None else "")
            meta = str(m.get("meta") or "")
            ok = bool(m.get("ok"))
            low_n = nome.lower()

            if ok:
                verdes_totais += 1
                ent_s["verdes"] += 1

            achados_m: list[tuple[str, str, str]] = []  # (veredito, categoria, evidencia)

            # 1. Prova estática AST: ok=True literal ou bypass `or True`
            ast_hit = estatico.get(f"id:{mid}") or estatico.get(f"nome:{nome}")
            if ast_hit is None and mid:
                ast_hit = next((v for k, v in estatico.items() if k.startswith("suffix:") and mid.endswith(k[7:])), None)
            if ok and ast_hit:
                hardcoded_true += 1
                ent_s["hardcoded_true"] += 1
                achados_m.append((
                    "falso_verde",
                    "hardcoded_true",
                    f"{ast_hit['motivo']} em {ast_hit['arquivo']}:{ast_hit['linha']}",
                ))

            # 2. Verdade vazia / sem evidência real
            if ok and ("(0/0)" in val or val.strip() == "0/0" or (meta.strip() == ">= 0" and val.strip() == "0")):
                sem_evidencia += 1
                ent_s["sem_evidencia"] += 1
                achados_m.append((
                    "falso_verde",
                    "sem_evidencia",
                    f"Valor '{val}' aprovado sem amostra/evidência positiva (meta '{meta}').",
                ))

            # 3. Contradições cruzadas ao vivo
            # 3A. Catálogo OpenMetadata (Mnemosine)
            if ok and aud_om.get("om_online") and not aud_om.get("tudo_no_catalogo"):
                if eid == "mnemosine" and ("5 bancos" in meta.lower() or "multi-banco" in low_n or "tabelas no openmetadata" in low_n or "suas tabelas reais" in low_n) and (bancos_om_falt or tabs_om_falt):
                    achados_m.append((
                        "falso_verde",
                        "contradicao_catalogo",
                        f"OpenMetadata sem {len(tabs_om_falt)} tabela(s) e {len(bancos_om_falt)} banco(s): {', '.join(list(bancos_om_falt)[:4])}",
                    ))
                elif eid == "mnemosine" and (("glossário" in low_n or "glossario" in low_n) and not aud_om.get("glossario_omega_ok")):
                    achados_m.append((
                        "falso_verde",
                        "contradicao_catalogo",
                        "Glossário Omega_Gateway ausente ou incompleto no OpenMetadata.",
                    ))
                elif eid == "mnemosine" and (("gateway` catalogad" in low_n or "serviço `gateway`" in low_n) and ("gateway" in apps_om_falt or "gateway_db" in bancos_om_falt)):
                    achados_m.append((
                        "falso_verde",
                        "contradicao_catalogo",
                        "`gateway` / `gateway_db` ausente no OpenMetadata ao vivo.",
                    ))

            # 3B. Rotas HTTP FastAPI mencionadas na métrica
            if rotas_reais and ("*" not in nome) and ("/v1/" in nome):
                caminhos = [c for c in _ROTA_METRICA_RE.findall(nome) if not c.endswith("/")]
                if caminhos:
                    existem = [_rota_existe(p, rotas_reais) for p in caminhos]
                    if ok and not all(existem):
                        falt = [p for p, e in zip(caminhos, existem) if not e]
                        achados_m.append((
                            "falso_verde",
                            "rota_inexistente",
                            f"Rota(s) citada(s) como ativa(s) não montada(s) no FastAPI: {', '.join(falt)}",
                        ))
                    elif (not ok) and all(existem):
                        falsos_vermelhos += 1
                        ent_s["falsos_vermelhos"] += 1
                        achados_m.append((
                            "falso_vermelho",
                            "falso_vermelho_rota",
                            f"Métrica marcou erro, mas rota(s) {', '.join(caminhos)} existem em app.routes.",
                        ))

            # 3C. Contradições operacionais de logs / erros / Tártaro
            if ok:
                if ("erro interno http 500" in low_n or "erro 5xx" in low_n) and http_500_24h > 0:
                    achados_m.append(("falso_verde", "contradicao_runtime", f"{http_500_24h} erro(s) HTTP 500 registrado(s) em audit_events 24h."))
                elif ("session_lost" in low_n or "sessão whatsapp" in low_n or "queda" in low_n) and eid == "hermes" and wa_lost_24h >= 5:
                    achados_m.append(("falso_verde", "contradicao_runtime", f"{wa_lost_24h} evento(s) whatsapp.session_lost nas últimas 24h."))
                elif ("zero erros abertos" in low_n or "zero erros do " in low_n) and tartaro_por_ag.get(eid, 0) > 0:
                    achados_m.append(("falso_verde", "contradicao_runtime", f"{tartaro_por_ag[eid]} erro(s) aberto(s) para `{eid}` em tartaro_erros."))
                elif eid == "nemesis" and "latência" in low_n and "<= 2000" in meta and float(ns.get("latencia_media_ms") or 0) > 2000.0:
                    achados_m.append(("falso_verde", "contradicao_runtime", f"Latência média real de auditoria está em {ns['latencia_media_ms']} ms."))

            if any(v == "falso_verde" and cat.startswith("contradicao_") or cat == "rota_inexistente" for v, cat, _ in achados_m):
                contradicoes += 1
                ent_s["contradicoes"] += 1

            # Agrupa pior veredito por métrica para contagem limpa de falsos verdes únicos
            if any(v == "falso_verde" for v, _, _ in achados_m):
                ent_s["falsos_verdes"] += 1

            for veredito, cat, ev in achados_m:
                itens_suspeitos.append({
                    "entidade_id": eid,
                    "entidade_nome": ent["nome"],
                    "codigo": cod,
                    "metrica_id": mid,
                    "nome": nome,
                    "status_declarado": "ok" if ok else str(m.get("status") or "bad"),
                    "valor": val[:120],
                    "veredito": veredito,
                    "categoria_falha": cat,
                    "evidencia": ev[:260],
                })

        por_entidade[eid] = ent_s

    falsos_verdes = sum(e["falsos_verdes"] for e in por_entidade.values())
    verdes_confiaveis = max(0, verdes_totais - falsos_verdes)
    confiabilidade_pct = round((verdes_confiaveis / max(1, verdes_totais)) * 100.0, 1) if verdes_totais else 100.0

    # Prioriza contradições reais antes de hardcoded_true e sem_evidencia
    ordem_cat = {"contradicao_catalogo": 0, "contradicao_runtime": 1, "rota_inexistente": 2, "falso_vermelho_rota": 3, "hardcoded_true": 4, "sem_evidencia": 5}
    itens_suspeitos.sort(key=lambda x: (ordem_cat.get(x["categoria_falha"], 9), x["entidade_id"], x["codigo"]))

    resumo = {
        "auditoria_id": f"nem_{int(t0 * 1000)}",
        "executado_em": t0,
        "duracao_ms": round((time.time() - t0) * 1000, 1),
        "total_metricas": total_metricas,
        "verdes_totais": verdes_totais,
        "verdes_confiaveis": verdes_confiaveis,
        "falsos_verdes": falsos_verdes,
        "hardcoded_true": hardcoded_true,
        "sem_evidencia": sem_evidencia,
        "contradicoes": contradicoes,
        "falsos_vermelhos": falsos_vermelhos,
        "confiabilidade_pct": confiabilidade_pct,
        "catalogo_auditado": aud_om,
        "por_entidade": sorted(por_entidade.values(), key=lambda x: (-x["falsos_verdes"], -x["falsos_vermelhos"], x["entidade_id"])),
        "suspeitas": itens_suspeitos[:200],
        "total_suspeitas": len(itens_suspeitos),
    }

    if persistir:
        try:
            # Garante pais de FK conforme regra do banco
            if not db.one("SELECT 1 FROM omega_maturidade WHERE escopo='global'"):
                db.execute(
                    "INSERT OR IGNORE INTO omega_maturidade(escopo, nivel_int, nivel_float, nota_pct, total_entidades, total_metricas, metricas_ok, agentes_conformes, pilares_json, ranking_json, alavancas_json, grafo_json, calculado_em) "
                    "VALUES('global', ?, ?, ?, ?, ?, ?, ?, '[]', '[]', '[]', '{}', ?)",
                    (int(snap.get("nivel_int") or 0), float(snap.get("nivel_float") or 0.0), float(snap.get("omega_pct") or 0.0),
                     int(snap.get("total_entidades") or 0), int(snap.get("total_metricas") or 0), int(snap.get("metricas_ok") or 0),
                     int(snap.get("entidades_conformes_100") or 0), t0),
                )
            aid = resumo["auditoria_id"]
            res_leve = {k: v for k, v in resumo.items() if k != "suspeitas"}
            db.execute(
                "INSERT INTO nemesis_auditoria_metricas("
                "auditoria_id, omega_escopo, total_metricas, verdes_totais, verdes_confiaveis, falsos_verdes, "
                "hardcoded_true, sem_evidencia, contradicoes, falsos_vermelhos, confiabilidade_pct, resumo_json, executado_em) "
                "VALUES(?, 'global', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (aid, total_metricas, verdes_totais, verdes_confiaveis, falsos_verdes, hardcoded_true,
                 sem_evidencia, contradicoes, falsos_vermelhos, confiabilidade_pct,
                 json.dumps(res_leve, ensure_ascii=False), t0),
            )
            ents_reg = {r["entidade_id"] for r in db.query("SELECT entidade_id FROM omega_agentes_registro")}
            for idx, it in enumerate(itens_suspeitos[:120]):
                eid_fk = it["entidade_id"] if it["entidade_id"] in ents_reg else None
                db.execute(
                    "INSERT INTO nemesis_auditoria_itens("
                    "item_id, auditoria_id, entidade_id, codigo, nome, status_declarado, veredito, categoria_falha, evidencia, criado_em) "
                    "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (f"{aid}_{idx}", aid, eid_fk, it["codigo"], it["nome"][:220], it["status_declarado"],
                     it["veredito"], it["categoria_falha"], it["evidencia"], t0),
                )
        except Exception as e:
            log.warning("Nêmesis erro ao persistir auditoria de métricas: %s", e)

    _AUD_CACHE.update(ts=t0, val=resumo)
    return resumo


def obter_auditoria_metricas_salva(max_age_s: float = 3600.0) -> dict[str, Any] | None:
    """Lê a última auditoria de métricas da Nêmesis em memória ou PostgreSQL sem recalcular."""
    now = time.time()
    cached = _AUD_CACHE.get("val")
    if cached and (now - float(_AUD_CACHE.get("ts") or 0)) < min(max_age_s, 60.0):
        return cached
    try:
        row = db.one("SELECT * FROM nemesis_auditoria_metricas ORDER BY executado_em DESC LIMIT 1")
        if not row or (max_age_s > 0 and (now - float(row.get("executado_em") or 0)) > max_age_s):
            return None
        res = json.loads(row.get("resumo_json") or "{}")
        itens = db.query(
            "SELECT entidade_id, codigo, nome, status_declarado, veredito, categoria_falha, evidencia "
            "FROM nemesis_auditoria_itens WHERE auditoria_id=? ORDER BY item_id LIMIT 200",
            (row["auditoria_id"],),
        )
        res["suspeitas"] = itens
        return res
    except Exception:
        return None


def slos_agente(saude: dict | None = None, *, auditoria_metricas: dict[str, Any] | None = None) -> dict:
    """5 métricas (SLOs) sob responsabilidade de Nêmesis (Auditoria de Eventos & Veracidade das Métricas)."""
    s = saude or coletar_saude()
    tot = int(s.get("total_24h") or 0)
    taxa_e = float(s.get("taxa_erro_24h_pct") or 0.0)
    neg = int(s.get("negados_24h") or 0)
    lat = float(s.get("latencia_media_ms") or 0.0)
    exp = int(s.get("expirados_30d") or 0)
    aud_m = auditoria_metricas if auditoria_metricas is not None else obter_auditoria_metricas_salva()
    conf_pct = float((aud_m or {}).get("confiabilidade_pct") if aud_m else 100.0)
    fv_n = int((aud_m or {}).get("falsos_verdes") or 0) if aud_m else 0
    slos = [
        panteao.slo("taxa_erro_audit", "Taxa de Erro (24h)", taxa_e, "%", "<= 5%",
                    taxa_e <= 5.0 or tot < 10, critica=(tot >= 20 and taxa_e > 15.0),
                    detalhe=f"{s.get('erros_24h', 0)}/{tot} eventos"),
        panteao.slo("acessos_negados", "Acessos Negados (24h)", neg, "", "<= 10",
                    neg <= 10, critica=(neg > 25), detalhe="status=denied"),
        panteao.slo("latencia_audit", "Latência Média Audit", lat, " ms", "<= 2000 ms",
                    lat <= 2000.0, critica=(lat > 5000.0), detalhe="média 24h"),
        panteao.slo("retencao_audit", "Retenção Limpa (>30d)", exp, " venc.", "= 0",
                    exp == 0, critica=False, detalhe=f"janela {RETENCAO_DIAS}d"),
        panteao.slo("confiabilidade_metricas", "Confiabilidade das Métricas", conf_pct, "%", ">= 90%",
                    conf_pct >= 90.0 and fv_n == 0, critica=(aud_m is not None and conf_pct < 70.0),
                    detalhe=f"{fv_n} falso(s) verde(s)" if aud_m else "aguardando auditoria"),
    ]
    return panteao.avaliar_slos(slos)


def rodar_ciclo(*, agora: float | None = None, purge_fn: Callable[[], None] | None = None, auditar_m: bool = True) -> dict:
    """Patrulha auditoria: expurga logs vencidos (autocura N1), confere Tártaro, valida métricas e delega picos a 🔮 Dike (N2)."""
    if not _lock.acquire(blocking=False):
        return {"ok": False, "motivo": "nêmesis já está em ronda"}
    now = time.time() if agora is None else float(agora)
    inicio = time.time()
    try:
        panteao.marcar_passo(AGENTE, "varrendo", "auditoria", "Auditando eventos 24h, métricas Ω, acessos negados e retenção...")
        saude = coletar_saude(agora=now)
        acoes: list[dict] = []

        # 1. Autocura N1: expurgo de eventos vencidos (>30 dias)
        if saude["expirados_30d"] > 0:
            try:
                (purge_fn or audit.purge_old)()
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="expurgo_auditoria", alvo="audit_events", severidade="baixa",
                    detalhe=f"{saude['expirados_30d']} evento(s) acima da retenção de {RETENCAO_DIAS}d",
                    acao_tomada=f"Autocura N1: expurgou {saude['expirados_30d']} evento(s) expirados",
                    status="autocura",
                ))
            except Exception as e:
                log.warning("Nêmesis erro ao expurgar auditoria: %s", e)

        # Todo erro tem de estar no Tártaro: o que escapou entra agora
        try:
            faltavam = conferir_tartaro(agora=now)
            if faltavam:
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="erros_recuperados", alvo="tartaro_erros", severidade="media",
                    detalhe=f"{faltavam} erro(s) das últimas 24h não estavam no Tártaro",
                    acao_tomada=f"Registrou {faltavam} erro(s) no Tártaro", status="autocura",
                ))
        except Exception as e:
            log.warning("Nêmesis não conseguiu conferir o Tártaro: %s", e)

        # Auditoria independente das métricas do sistema (só se snapshot de Ω já existir ou em produção com PG)
        aud_met: dict[str, Any] | None = None
        if auditar_m:
            try:
                from . import omega
                tem_snap = bool(omega._CACHE.get("global") or db.one("SELECT 1 FROM omega_maturidade WHERE escopo='global'"))
                if tem_snap:
                    aud_met = auditar_metricas(saude_auditoria=saude, persistir=True)
                    acoes.append(panteao.registrar_acao(
                        agente=AGENTE, tipo="auditoria_metricas", alvo="omega_maturidade",
                        severidade="alta" if aud_met["falsos_verdes"] > 0 else "baixa",
                        detalhe=f"Confiabilidade {aud_met['confiabilidade_pct']}% · {aud_met['falsos_verdes']} falso(s) verde(s) · {aud_met['falsos_vermelhos']} falso(s) vermelho(s)",
                        acao_tomada="Validou integridade e veracidade das métricas em Ω Ômega",
                        status="autocura",
                    ))
            except Exception as e:
                log.warning("Nêmesis erro ao auditar métricas: %s", e)

        # 2. Pico de acessos negados -> delega para 🔮 Dike (N2)
        if saude["negados_24h"] > 25:
            d = atlas.criar_delegacao(
                alvo="nemesis:acessos_negados",
                titulo=f"Pico de {saude['negados_24h']} acessos negados em 24h na auditoria",
                acao_pedida="Investigar tokens inválidos, apps com credencial expirada ou tentativas indevidas em audit_events.",
                contexto=json.dumps(saude, ensure_ascii=False)[:1400],
                prioridade="alta",
                arquivos_sugeridos="gateway/auth.py, gateway/audit.py",
                origem=AGENTE,
            )
            if not d.get("duplicada"):
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="pico_negados", alvo="auth", severidade="alta",
                    detalhe=f"{saude['negados_24h']} eventos denied em 24h",
                    acao_tomada=f"Delegado para 🔮 Dike ({d['delegacao_id']})",
                    delegacao_id=d["delegacao_id"], status="delegado",
                ))

        # 3. Taxa alta de erros na auditoria -> delega para 🔮 Dike (N2)
        if saude["total_24h"] >= 20 and saude["taxa_erro_24h_pct"] > 15.0:
            resumo_e = ", ".join(f"{x['module']}.{x['action']}({x['n']}x)" for x in saude["top_erros"])
            d = atlas.criar_delegacao(
                alvo="nemesis:taxa_erro",
                titulo=f"Taxa de erro na auditoria em {saude['taxa_erro_24h_pct']}% ({saude['erros_24h']}/{saude['total_24h']})",
                acao_pedida=f"Investigar fontes principais de erro nas últimas 24h: {resumo_e or 'ver audit_events'}.",
                contexto=json.dumps(saude, ensure_ascii=False)[:1400],
                prioridade="alta",
                arquivos_sugeridos="gateway/audit.py",
                origem=AGENTE,
            )
            if not d.get("duplicada"):
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="anomalia_erros", alvo="audit_events", severidade="alta",
                    detalhe=resumo_e[:300] or f"{saude['taxa_erro_24h_pct']}% erros",
                    acao_tomada=f"Delegado para 🔮 Dike ({d['delegacao_id']})",
                    delegacao_id=d["delegacao_id"], status="delegado",
                ))

        saude_pos = coletar_saude(agora=now)
        av = slos_agente(saude_pos, auditoria_metricas=aud_met)
        fim = time.time()
        resumo = f"{saude_pos['total_24h']} eventos 24h · erro {saude_pos['taxa_erro_24h_pct']}% · metas {av['nota_slos_pct']}%"
        panteao.marcar_passo(AGENTE, "vigiando", "", resumo)
        return {"ok": True, "saude": saude_pos, "slos": av["slos"], "nota_slos_pct": av["nota_slos_pct"], "auditoria_metricas": aud_met, "acoes": acoes, "duracao_s": round(fim - inicio, 1)}
    finally:
        _lock.release()


def diagnosticar_com_ia(*, pedir: Callable[..., dict] | None = None) -> dict:
    panteao.marcar_passo(AGENTE, "fila_ia", "auditoria", "Consultando LLM local (P3) sobre tendências de auditoria...")
    saude = coletar_saude()
    prompt = (
        "Você é Nêmesis, Deusa do Equilíbrio e guardiã da Auditoria no Gateway. Sua parceira N2 é Dike.\n"
        "Analise os metadados de auditoria abaixo e responda SOMENTE em JSON válido (pt-BR):\n"
        '{"diagnostico":"...", "acoes_imediatas":["..."], "delegar_n2":false, "tarefa_n2_titulo":"", "tarefa_n2_acao":""}\n\n'
        f"AUDITORIA 24H:\n{json.dumps(saude, ensure_ascii=False)}\n"
    )
    fn = pedir or (lambda p, t: panteao.pedir_llm(AGENTE, p, t))
    resp = fn(prompt, "análise de auditoria")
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
            alvo="nemesis:auditoria", titulo=str(dados["tarefa_n2_titulo"]),
            acao_pedida=str(dados.get("tarefa_n2_acao") or diag["diagnostico"]),
            contexto=diag["diagnostico"], prioridade="media", origem=AGENTE,
        )
        did = d["delegacao_id"]
    panteao.registrar_acao(
        agente=AGENTE, tipo="diagnostico_ia", alvo="auditoria", severidade="baixa",
        detalhe=diag["diagnostico"][:300], acao_tomada="Diagnóstico de auditoria gerado via LLM",
        modelo=resp.get("model"), task_id=resp.get("task_id"), delegacao_id=did,
        status="delegado" if did else "tratado",
    )
    panteao.marcar_passo(AGENTE, "vigiando", "", "Diagnóstico de auditoria concluído")
    return {"ok": True, **diag}


def estado_completo() -> dict:
    s = coletar_saude()
    aud_m = obter_auditoria_metricas_salva()
    av = slos_agente(s, auditoria_metricas=aud_m)
    return panteao.estado_agente_generico(
        AGENTE,
        _worker,
        extra={"saude": s, "slos": av["slos"], "nota_slos_pct": av["nota_slos_pct"], "auditoria_metricas": aud_m},
    )


def start_worker(intervalo: int = INTERVALO_PADRAO) -> threading.Thread | None:
    global _worker
    if not panteao.ativo():
        return None
    if _worker is not None and _worker.is_alive():
        return _worker

    def _laco():
        time.sleep(70)
        while True:
            try:
                if not panteao.pausado(AGENTE):
                    rodar_ciclo()
            except Exception as e:
                log.warning("Nêmesis erro na ronda: %s", e, exc_info=True)
            time.sleep(max(120, int(intervalo)))

    _worker = threading.Thread(target=_laco, name="nemesis-agente", daemon=True)
    _worker.start()
    return _worker
