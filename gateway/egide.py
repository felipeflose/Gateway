"""Égide — Escudo DevSecOps Contínuo (parceiro N2: ⚡ Zeus).

Autonomia:
  - Monitora portas públicas expostas na rede local (via `procs`) e postura de segurança das apps registradas.
  - Executa varredura real (`bandit` high/critical, `detect-secrets` e SBOM CycloneDX) nos repositórios-chave.
  - Gera SBOM atualizado automaticamente (autocura de inventário).
  - Delega vulnerabilidades críticas/altas, segredos ou portas expostas para ⚡ Zeus (N2).
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections.abc import Callable
from pathlib import Path

from . import atlas, db, panteao, procs, sdlc_seguranca

log = logging.getLogger("gateway.egide")

AGENTE = "egide"
INTERVALO_PADRAO = int(os.environ.get("EGIDE_INTERVALO", "3600"))  # 1x por hora
KV_SAUDE = "egide_saude"

_lock = threading.Lock()
_worker: threading.Thread | None = None


def _apps_alvos() -> list[tuple[str, Path]]:
    rows = db.query("SELECT name, manifest FROM apps WHERE status != 'removida'")
    out: list[tuple[str, Path]] = []
    for r in rows:
        try:
            m = json.loads(r["manifest"] or "{}")
        except Exception:
            m = {}
        pasta = ((m.get("sdlc") or {}).get("pasta")) or m.get("repo_path")
        if pasta:
            p = Path(os.path.expanduser(pasta))
            if p.is_dir():
                out.append((r["name"], p))
    return out


def coletar_saude() -> dict:
    salvo = db.kv_get(KV_SAUDE) or {}
    salvo.setdefault("postura_pct", 100.0)
    salvo.setdefault("portas_publicas", 0)
    salvo.setdefault("segredos_ativos", 0)
    salvo.setdefault("criticas_altas", 0)
    salvo.setdefault("sboms_gerados", 0)
    return salvo


def rodar_ciclo(*, escanear_repos: bool = True, portas_override: list[dict] | None = None) -> dict:
    """Executa auditoria DevSecOps contínua nas apps e portas públicas, delegando riscos reais a ⚡ Zeus."""
    if not _lock.acquire(blocking=False):
        return {"ok": False, "motivo": "égide já está em varredura"}
    inicio = time.time()
    try:
        panteao.marcar_passo(AGENTE, "varrendo", "seguranca", "Inspecionando portas abertas e repositórios...")
        acoes: list[dict] = []

        # 1. Portas públicas abertas no Mac
        portas_pub: list[dict] = []
        if portas_override is not None:
            portas_pub = portas_override
        else:
            try:
                snap = procs.snapshot()
                portas_pub = list(snap.get("public_ports") or [])
            except Exception:
                portas_pub = []

        if portas_pub:
            desc_p = ", ".join(f":{p.get('port')} (pid {p.get('pid')})" for p in portas_pub[:6])
            d = atlas.criar_delegacao(
                alvo="egide:portas",
                titulo=f"{len(portas_pub)} porta(s) pública(s) aberta(s) no Mac",
                acao_pedida=f"Restringir bind para 127.0.0.1 nos serviços expostos: {desc_p}",
                contexto=json.dumps(portas_pub[:8], ensure_ascii=False),
                prioridade="alta",
                origem=AGENTE,
            )
            acoes.append(panteao.registrar_acao(
                agente=AGENTE, tipo="porta_publica", alvo="rede", severidade="alta",
                detalhe=desc_p, acao_tomada=f"Delegado para ⚡ Zeus ({d['delegacao_id']})",
                delegacao_id=d["delegacao_id"], status="delegado",
            ))

        # 2. SBOM CycloneDX + Scan leve nos arquivos de requisitos e scripts críticos das apps
        total_segredos = 0
        total_crit_altas = 0
        sboms_ok = 0
        if escanear_repos:
            for app_nome, pasta in _apps_alvos()[:6]:
                panteao.marcar_passo(AGENTE, "escaneando", app_nome, f"Gerando SBOM e validando segredos em {app_nome}")
                reqs = [
                    str(p.relative_to(pasta))
                    for p in list(pasta.glob("requirements*.txt"))[:2]
                ]
                # Checa arquivos principais de configuração/entry points (rápido, sem travar)
                candidatos = list(reqs)
                for arq in ("gateway/atlas.py", "gateway/cerbero.py", "gateway/odisseu.py", "gateway/sdlc_agente.py", "sdlc/gw.py"):
                    if (pasta / arq).is_file():
                        candidatos.append(arq)
                if not candidatos:
                    continue
                res = sdlc_seguranca.scan_seguranca_completo(pasta, arquivos=candidatos)
                if res.sbom:
                    sboms_ok += 1
                    acoes.append(panteao.registrar_acao(
                        agente=AGENTE, tipo="sbom_gerado", alvo=app_nome, severidade="baixa",
                        detalhe=f"SBOM CycloneDX gerado para {app_nome}",
                        acao_tomada="Inventário de componentes atualizado", app=app_nome, status="autocura",
                    ))
                n_seg = len(res.segredos)
                n_ca = res.resumo.get("criticas", 0) + res.resumo.get("altas", 0)
                total_segredos += n_seg
                total_crit_altas += n_ca
                if n_seg > 0 or n_ca > 0:
                    d = atlas.criar_delegacao(
                        alvo=f"egide:{app_nome}",
                        titulo=f"Achados de segurança em {app_nome} ({n_ca} altas/críticas, {n_seg} segredos)",
                        acao_pedida=sdlc_seguranca.gerar_relatorio_seguranca(res, "markdown")[:1200],
                        contexto=f"App {app_nome} em {pasta}",
                        prioridade="critica" if n_seg > 0 else "alta",
                        app=app_nome,
                        origem=AGENTE,
                    )
                    acoes.append(panteao.registrar_acao(
                        agente=AGENTE, tipo="vulnerabilidade", alvo=app_nome,
                        severidade="critica" if n_seg > 0 else "alta",
                        detalhe=f"{n_ca} vulns críticas/altas, {n_seg} segredos",
                        acao_tomada=f"Delegado para ⚡ Zeus ({d['delegacao_id']})",
                        app=app_nome, delegacao_id=d["delegacao_id"], status="delegado",
                    ))

        postura = max(0.0, round(100.0 - len(portas_pub) * 10 - total_segredos * 25 - total_crit_altas * 10, 1))
        saude = {
            "postura_pct": postura,
            "portas_publicas": len(portas_pub),
            "segredos_ativos": total_segredos,
            "criticas_altas": total_crit_altas,
            "sboms_gerados": sboms_ok,
            "quando": time.time(),
        }
        db.kv_set(KV_SAUDE, saude)
        fim = time.time()
        panteao.marcar_passo(AGENTE, "vigiando", "", f"Postura {postura}% · {sboms_ok} SBOMs · {len(portas_pub)} portas pub.")
        return {"ok": True, "saude": saude, "acoes": acoes, "duracao_s": round(fim - inicio, 1)}
    finally:
        _lock.release()


def diagnosticar_com_ia(*, pedir: Callable[..., dict] | None = None) -> dict:
    panteao.marcar_passo(AGENTE, "fila_ia", "devsecops", "Consultando LLM local (P3) para plano de segurança...")
    saude = coletar_saude()
    prompt = (
        "Você é Égide, guardiã DevSecOps do Gateway. Seu parceiro N2 é Zeus.\n"
        "Com base na postura abaixo, responda SOMENTE em JSON válido (pt-BR):\n"
        '{"diagnostico":"...", "acoes_imediatas":["..."], "delegar_n2":false, "tarefa_n2_titulo":"", "tarefa_n2_acao":""}\n\n'
        f"POSTURA:\n{json.dumps(saude, ensure_ascii=False)}\n"
    )
    fn = pedir or (lambda p, t: panteao.pedir_llm(AGENTE, p, t))
    resp = fn(prompt, "análise de postura DevSecOps")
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
            alvo="egide:seguranca", titulo=str(dados["tarefa_n2_titulo"]),
            acao_pedida=str(dados.get("tarefa_n2_acao") or diag["diagnostico"]),
            contexto=diag["diagnostico"], prioridade="alta", origem=AGENTE,
        )
        did = d["delegacao_id"]
    panteao.registrar_acao(
        agente=AGENTE, tipo="diagnostico_ia", alvo="devsecops", severidade="baixa",
        detalhe=diag["diagnostico"][:300], acao_tomada="Análise de segurança gerada via LLM",
        modelo=resp.get("model"), task_id=resp.get("task_id"), delegacao_id=did,
        status="delegado" if did else "tratado",
    )
    panteao.marcar_passo(AGENTE, "vigiando", "", "Diagnóstico DevSecOps concluído")
    return {"ok": True, **diag}


def slos_agente(saude: dict | None = None) -> dict:
    """4 métricas (SLOs) sob responsabilidade de Égide (DevSecOps contínuo)."""
    s = saude or coletar_saude()
    post = float(s.get("postura_pct") if s.get("postura_pct") is not None else 100.0)
    portas = int(s.get("portas_publicas") or 0)
    vuln = int(s.get("criticas_altas") or 0) + int(s.get("segredos_ativos") or 0)
    sboms = int(s.get("sboms_gerados") or 0)
    slos = [
        panteao.slo("postura_seg", "Postura DevSecOps", post, "%", ">= 90%",
                    post >= 90.0, critica=(post < 70.0), detalhe="score de segurança"),
        panteao.slo("portas_publicas", "Portas Públicas", portas, "", "= 0",
                    portas == 0, critica=(portas > 0), detalhe="bind 0.0.0.0 indevido"),
        panteao.slo("criticas_segredos", "Críticas & Segredos", vuln, "", "= 0",
                    vuln == 0, critica=(vuln > 0), detalhe="bandit + detect-secrets"),
        panteao.slo("sboms_gerados", "SBOMs CycloneDX", sboms, "", ">= 1",
                    sboms >= 1 or not s.get("ultima_varredura"), critica=False, detalhe="inventário atualizado"),
    ]
    return panteao.avaliar_slos(slos)


def estado_completo() -> dict:
    s = coletar_saude()
    av = slos_agente(s)
    return panteao.estado_agente_generico(AGENTE, _worker, extra={"saude": s, "slos": av["slos"], "nota_slos_pct": av["nota_slos_pct"]})


def start_worker(intervalo: int = INTERVALO_PADRAO) -> threading.Thread | None:
    global _worker
    if not panteao.ativo():
        return None
    if _worker is not None and _worker.is_alive():
        return _worker

    def _laco():
        time.sleep(50)
        while True:
            try:
                if not panteao.pausado(AGENTE):
                    rodar_ciclo()
            except Exception as e:
                log.warning("Égide erro na ronda: %s", e, exc_info=True)
            time.sleep(max(300, int(intervalo)))

    _worker = threading.Thread(target=_laco, name="egide-agente", daemon=True)
    _worker.start()
    return _worker
