"""Atlas — Agente autônomo com LLM local (prioridade máxima P0 na fila de IA) que sustenta e melhora a esteira SDLC.

Responsabilidades:
  1. Monitorar todos os erros da esteira (execuções falhas, gate de segurança, demandas puladas/incompletas,
     eventos de erro na auditoria, falhas de partes/modelos, estado travado e worktrees órfãos).
  2. Executar autocura operacional segura quando determinístico (worktree prune, destravar estado órfão).
  3. Diagnosticar cada erro via LLM local SEMPRE pela fila oficial de IA do Gateway com prioridade máxima (P0).
  4. Aplicar aprendizados reais: grava avisos no perfil do modelo (sdlc_perfil), comenta diagnóstico no Jira
     (idempotente) e gera plano contínuo de melhorias baseado em DORA + falhas reais.
  5. Persistir tudo no PostgreSQL (tabela `atlas_ocorrencias` ligada a `apps` e `modelos` + `kv` + `audit_events`).
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

from . import ai_queue, audit, config, db, registry, sdlc, sdlc_metricas, sdlc_parte, sdlc_perfil

log = logging.getLogger("gateway.atlas")

CATEGORIA = "atlas"
PRIORIDADE = 0  # P0: prioridade máxima na fila de IA do Gateway
MODELO_PADRAO = os.environ.get("ATLAS_MODEL", "qwen2.5-coder:14b")
MODELOS_FALLBACK = ("qwen2.5-coder:14b", "phi4:14b", "qwen2.5-coder:7b")
INTERVALO_PADRAO = int(os.environ.get("ATLAS_INTERVALO", "120"))
MAX_POR_RODADA = int(os.environ.get("ATLAS_MAX_POR_RODADA", "3"))
TRAVA_AGORA_S = int(os.environ.get("ATLAS_TRAVA_S", "2700"))  # 45 min sem tarefa na fila
MELHORIAS_INTERVALO_S = int(os.environ.get("ATLAS_MELHORIAS_INTERVALO", "86400"))  # 24h
OBSOLETA_RESOLVER_S = int(os.environ.get("ATLAS_OBSOLETA_S", "86400"))  # 24h fora dos erros ativos -> resolvido
DELEGACAO_OBSOLETA_S = int(os.environ.get("ATLAS_DEL_OBSOLETA_S", str(3 * 86400)))
RETENTATIVA_ERRO_S = int(os.environ.get("ATLAS_RETENTATIVA_ERRO_S", "900"))
MAX_RETENTATIVAS_ERRO = 3

KV_ESTADO = "atlas_estado"
KV_MELHORIAS = "atlas_melhorias"
KV_MELHORIAS_TENTATIVA = "atlas_melhorias_tentativa"
KV_PAUSADO = "atlas_pausado"
KV_PASSOS = "atlas_passos"

_lock = threading.Lock()
_worker: threading.Thread | None = None
_KAN_RE = re.compile(r"\b(KAN-\d+)\b")


def ativo() -> bool:
    return os.environ.get("GATEWAY_ATLAS", "1") != "0"


def pausado() -> bool:
    return bool(db.kv_get(KV_PAUSADO, False))


def set_pausado(valor: bool) -> dict:
    db.kv_set(KV_PAUSADO, bool(valor))
    _marcar_passo("pausado" if valor else "retomado", detalhe="Pausado manualmente" if valor else "Retomado manualmente")
    audit.record("atlas", "pausado" if valor else "retomado", status="ok")
    return {"ok": True, "pausado": bool(valor)}


def _marcar_passo(
    etapa: str,
    alvo: str = "",
    detalhe: str = "",
    *,
    modelo: str | None = None,
    task_id: str | None = None,
    progresso: str | None = None,
) -> None:
    """Atualiza o estado atual e grava no feed ao vivo do Atlas (últimos 40 passos)."""
    agora = time.time()
    est = db.kv_get(KV_ESTADO) or {}
    est.update({
        "etapa": etapa,
        "alvo_atual": alvo,
        "detalhe_atual": detalhe[:240],
        "modelo": modelo or est.get("modelo") or modelo_preferido(),
        "prioridade": PRIORIDADE,
        "pausado": pausado(),
        "atualizado_em": agora,
    })
    if task_id is not None:
        est["task_id_atual"] = task_id
    if progresso is not None:
        est["progresso"] = progresso
    db.kv_set(KV_ESTADO, est)

    passos = db.kv_get(KV_PASSOS) or []
    passos.append({
        "ts": agora,
        "etapa": etapa,
        "alvo": alvo,
        "detalhe": detalhe[:240],
        "modelo": modelo or "",
    })
    db.kv_set(KV_PASSOS, passos[-40:])


def _fila_ao_vivo() -> dict:
    """Inspeciona em memória a fila oficial de IA para mostrar o que o Atlas está fazendo agora."""
    agora = time.time()
    try:
        q = ai_queue.get_queue()
        with q._lock:
            ativo = q._active
            fila = list(q._heap)
        av = q.ao_vivo()
    except Exception:
        return {"status": "livre", "mensagem": "Aguardando próxima ação"}

    if ativo and ativo.category == CATEGORIA:
        segs = round(max(0.0, agora - (ativo.started_at or ativo.created_at)), 1)
        tail = (av or {}).get("tail", "") if av and av.get("task_id") == ativo.task_id else ""
        chars = int((av or {}).get("chars", 0)) if av and av.get("task_id") == ativo.task_id else 0
        pensando = (av or {}).get("pensando", "") if av and av.get("task_id") == ativo.task_id else ""
        return {
            "status": "gerando_llm",
            "task_id": ativo.task_id,
            "model": ativo.model,
            "priority": ativo.priority,
            "title": ativo.title,
            "segundos": segs,
            "chars": chars,
            "tail": tail[-600:],
            "pensando": pensando[-250:],
            "mensagem": f"Gerando resposta em {ativo.model} (P{ativo.priority}) há {segs}s · {chars} chars",
        }

    na_fila = [t for t in fila if t.category == CATEGORIA and t.status == "queued"]
    if na_fila:
        t = sorted(na_fila, key=lambda x: (x.priority, x.seq))[0]
        espera = round(max(0.0, agora - t.created_at), 1)
        if getattr(t, "blocked_reason", None) == "waiting_memory":
            return {
                "status": "esperando_memoria",
                "task_id": t.task_id,
                "model": t.model,
                "priority": t.priority,
                "title": t.title,
                "segundos": espera,
                "mensagem": f"Aguardando RAM livre para carregar {t.model} (P{t.priority}) há {espera}s",
            }
        ocupante = f"{ativo.app}/{ativo.category} ({ativo.model}, P{ativo.priority})" if ativo else "próximo slot"
        return {
            "status": "na_fila",
            "task_id": t.task_id,
            "model": t.model,
            "priority": t.priority,
            "title": t.title,
            "segundos": espera,
            "mensagem": f"Na fila P{t.priority} há {espera}s (aguardando {ocupante})",
        }

    return {"status": "livre", "mensagem": "Sem tarefa ativa na fila de IA neste instante"}


def _erro_id(tipo: str, alvo: str, detalhe: str) -> str:
    chave = f"{tipo}|{alvo}|{detalhe[:200]}".encode("utf-8", errors="ignore")
    return hashlib.sha256(chave).hexdigest()[:16]


def _app_valida_fk(app: str | None) -> str | None:
    """Retorna o nome da app apenas se existir em `apps` (respeitando FK)."""
    if not app:
        return None
    row = db.one("SELECT name FROM apps WHERE name=?", (app,))
    return row["name"] if row else None


_MODELOS_CACHE: dict = {"ts": 0.0, "val": None}


def _modelos_instalados_fila(max_age_s: float = 60.0) -> list[str]:
    """Consulta os modelos locais conhecidos pela fila do Gateway (cache 60s para não travar polling)."""
    if _MODELOS_CACHE["val"] is not None and (time.time() - _MODELOS_CACHE["ts"]) < max_age_s:
        return list(_MODELOS_CACHE["val"])
    out: list[str] = []
    try:
        q = ai_queue.get_queue()
        out = [
            m["name"]
            for m in q.installed_models()
            if m.get("name") and not str(m["name"]).startswith("nvidia/")
        ]
    except Exception:
        pass
    if not out:
        try:
            url = f"http://{config.HOST}:{config.PORT}/v1/ai/models"
            req = urllib.request.Request(url, headers={"Authorization": f"Bearer {config.env('ADMIN_TOKEN')}"})
            with urllib.request.urlopen(req, timeout=3) as r:
                data = json.load(r)
                lista = data.get("installed") if "installed" in data else data.get("models", [])
                out = [
                    m["name"]
                    for m in lista
                    if isinstance(m, dict) and m.get("name") and not str(m["name"]).startswith("nvidia/")
                ]
        except Exception:
            out = []
    if not out and _MODELOS_CACHE["val"]:
        out = [m for m in _MODELOS_CACHE["val"] if not str(m).startswith("nvidia/")]  # Ollama não respondeu (ex.: disco preso): vale a última lista conhecida
    _MODELOS_CACHE.update(ts=time.time(), val=list(out))
    return out


def modelo_preferido() -> str:
    """Escolhe o melhor modelo local disponível (respeitando ATLAS_MODEL explícito, depois a escolha dinâmica do Prometeu)."""
    forcado = os.environ.get("ATLAS_MODEL", "").strip()
    if forcado.startswith("nvidia/"):
        forcado = ""
    instalados = _modelos_instalados_fila()
    if forcado:
        if not instalados or forcado in instalados:
            return forcado
    try:
        from . import prometeu
        rec = prometeu.modelo_recomendado(instalados if instalados else None)
        if rec and not str(rec).startswith("nvidia/"):
            return rec
    except Exception:
        pass
    desejado = forcado or MODELO_PADRAO
    if not instalados:
        return desejado
    if desejado in instalados:
        return desejado
    for m in MODELOS_FALLBACK:
        if m in instalados:
            return m
    # Evita modelos de visão/embedding como fallback de texto se houver outro
    for m in instalados:
        if "embed" not in m and "vl" not in m and not str(m).startswith("nvidia/"):
            return m
    return instalados[0]


def pedir_llm(
    prompt: str,
    titulo: str,
    modelo: str | None = None,
    timeout: int = 600,
) -> dict:
    """Envia prompt à LLM local SEMPRE pela fila oficial de IA (P0) com arma do Prometeu e playbook `docs/playbooks/atlas.md`."""
    try:
        from . import prometeu
        m, prompt_final, opts_p, _ = prometeu.preparar_combate("atlas", prompt, modelo_override=modelo)
        options = {
            "temperature": opts_p.get("temperature", 0.15),
            "num_ctx": opts_p.get("num_ctx", 8192),
            "num_predict": 1200,
        }
    except Exception:
        m = modelo or modelo_preferido()
        prompt_final = prompt
        options = {"temperature": 0.2, "num_ctx": 8192, "num_predict": 1200}
    from . import zeus_haiku
    prompt_final = zeus_haiku.aviso("atlas") + prompt_final
    # Garante que prompts muito longos (tracebacks/diffs/playbooks) não estourem TETO_GRANDE_MAX (8192)
    if len(prompt_final) > 17500:
        prompt_final = (
            prompt_final[:11200]
            + "\n\n[... trecho intermediário omitido para caber no limite de contexto ...]\n\n"
            + prompt_final[-5800:]
        )[:17500]
    payload = {
        "prompt": prompt_final,
        "options": options,
    }

    # 1. Caminho preferencial dentro do processo do Gateway: submete direto na AIQueue com P0 (sem HTTP loopback)
    titulo_completo = f"Atlas: {titulo[:80]}"
    task = None
    try:
        q = ai_queue.get_queue()
        if getattr(q, "_worker", None) is not None and q._worker.is_alive():
            # Deduplicação: evita empilhar duas tarefas idênticas do Atlas na fila
            duplicada = None
            if hasattr(q, "_lock") and hasattr(q, "_heap"):
                with q._lock:
                    existentes = [getattr(q, "_active", None), *q._heap]
                duplicada = next(
                    (t for t in existentes if t and t.category == CATEGORIA and t.title == titulo_completo and t.status in ("queued", "running")),
                    None,
                )
            if duplicada is not None:
                task = duplicada
            else:
                app_admin = {"name": "admin", "admin": True, "manifest": {}}
                task = q.submit(
                    app_admin,
                    kind="generate",
                    model=m,
                    payload=payload,
                    category=CATEGORIA,
                    title=titulo_completo,
                    priority=PRIORIDADE,
                    caller="atlas",
                    acao="sustentar_esteira",
                )
            try:
                res = task.future.result(timeout=timeout)
            except TimeoutError:
                if task.future.done():      # o prazo que estourou foi o do modelo, não o da espera
                    raise
                # Fila cheia não é falha: quem ainda esperava a vez sai e volta na próxima rodada; o que já está
                # gerando segue (a deduplicação reaproveita). Nunca mandar o mesmo pedido de novo por HTTP.
                if duplicada is None and getattr(task, "status", "") == "queued":
                    q.cancel(task.task_id, reason="Atlas desistiu de esperar a vez")
                return {"ok": False, "adiado": True, "error": "fila cheia: fica para a próxima rodada",
                        "response": "", "model": m, "task_id": task.task_id, "priority": task.priority}
            texto = (res or {}).get("response", "") if isinstance(res, dict) else str(res or "")
            if not texto.strip():
                return {
                    "ok": False,
                    "error": getattr(task, "error", None) or f"resposta vazia da fila (status={getattr(task, 'status', '?')})",
                    "response": "",
                    "model": m,
                    "task_id": task.task_id,
                    "priority": task.priority,
                }
            zeus_haiku.ouvir("atlas", texto)
            return {
                "ok": True,
                "response": texto,
                "model": m,
                "task_id": task.task_id,
                "priority": task.priority,
            }
    except Exception as e:
        if task is not None:       # o pedido já entrou na fila: mandar de novo por HTTP só dobra o trabalho
            return {"ok": False, "error": str(e)[:300] or type(e).__name__, "response": "", "model": m,
                    "task_id": task.task_id, "priority": PRIORIDADE}
        log.warning("Atlas submit in-process falhou, tentando HTTP /v1/ai/generate: %s", e)

    # 2. Fallback oficial: HTTP POST /v1/ai/generate no próprio Gateway com priority=0
    url = f"http://{config.HOST}:{config.PORT}/v1/ai/generate"
    headers = {
        "Authorization": f"Bearer {config.env('ADMIN_TOKEN')}",
        "Content-Type": "application/json",
    }
    corpo = {
        "model": m,
        "prompt": prompt_final,
        "category": CATEGORIA,
        "title": f"Atlas: {titulo[:80]}",
        "priority": PRIORIDADE,
        "wait": True,
        "options": payload["options"],
    }
    try:
        req = urllib.request.Request(url, headers=headers, data=json.dumps(corpo).encode("utf-8"))
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
        return {
            "ok": True,
            "response": data.get("response", ""),
            "model": m,
            "task_id": data.get("task_id"),
            "priority": PRIORIDADE,
        }
    except urllib.error.HTTPError as e:
        corpo_err = ""
        try:
            corpo_err = e.read().decode("utf-8", errors="ignore")[:300]
        except Exception:
            corpo_err = str(e)[:300]
        return {"ok": False, "error": corpo_err or str(e)[:300], "response": "", "model": m, "task_id": None, "priority": PRIORIDADE}
    except Exception as e:
        return {"ok": False, "error": str(e)[:300], "response": "", "model": m, "task_id": None, "priority": PRIORIDADE}


def _extrair_json(texto: str) -> dict:
    """Parse tolerante do JSON retornado pela LLM local."""
    s = (texto or "").strip()
    if not s:
        return {}
    # Tenta bloco ```json ... ```
    m = re.search(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", s, re.DOTALL)
    if m:
        s = m.group(1).strip()
    else:
        # Tenta primeiro objeto ou lista JSON no texto
        m2 = re.search(r"(\{.*\}|\[.*\])", s, re.DOTALL)
        if m2:
            s = m2.group(1).strip()
    try:
        parsed = json.loads(s)
        return parsed if isinstance(parsed, (dict, list)) else {}
    except Exception:
        return {}


def coletar_erros(agora: float | None = None) -> list[dict]:
    """Varre todas as fontes da esteira SDLC e retorna a lista normalizada de erros ativos."""
    now = time.time() if agora is None else float(agora)
    erros: list[dict] = []
    vistos: set[str] = set()

    def _add(tipo: str, alvo: str, resumo: str, severidade: str = "media",
             app: str | None = None, modelo_erro: str | None = None, detalhe: str = "",
             chave_id: str | None = None):
        eid = _erro_id(tipo, alvo, chave_id or resumo)
        if eid in vistos:
            return
        vistos.add(eid)
        erros.append({
            "erro_id": eid,
            "tipo": tipo,
            "app": app,
            "alvo": alvo,
            "severidade": severidade,
            "resumo": resumo[:500],
            "modelo_erro": modelo_erro,
            "detalhe": detalhe[:3000],
        })

    # 1. Execuções falhas, bloqueadas por segurança ou com falha de merge
    execucoes = db.kv_get("sdlc_execucoes") or []
    for ex in execucoes:
        st = ex.get("status") or ""
        motivo = ex.get("motivo") or ""
        key = ex.get("key") or "?"
        if st in ("falhou", "falhou_seguranca", "reprovado", "falhou_suite") or "merge automático falhou" in motivo:
            tipo = "seguranca" if st == "falhou_seguranca" else "execucao_falha"
            sev = "critica" if st == "falhou_seguranca" else "alta"
            resumo = f"{key} ({st}): {motivo or 'sem motivo detalhado'}"
            _add(
                tipo=tipo,
                alvo=key,
                resumo=resumo,
                severidade=sev,
                app=ex.get("app"),
                modelo_erro=ex.get("modelo") or None,
                detalhe=(ex.get("log") or motivo)[-2500:],
            )

    # 2. Demandas puladas ou incompletas na última rodada do Jira
    rodada = db.kv_get("sdlc_ultima_rodada") or {}
    for dem in rodada.get("demandas") or []:
        sit = dem.get("situacao") or ""
        key = dem.get("key") or "?"
        if sit.startswith("card incompleto:"):
            _add(
                tipo="demanda_incompleta",
                alvo=key,
                resumo=f"{key}: {sit}",
                severidade="media",
                app=dem.get("app") or None,
                detalhe=sit,
            )
        elif sit.startswith("pulado:"):
            _add(
                tipo="demanda_pulada",
                alvo=key,
                resumo=f"{key} ({dem.get('app') or '?'}): {sit}",
                severidade="alta",
                app=dem.get("app") or None,
                detalhe=sit,
            )

    # 3. Eventos de erro recentes na auditoria (módulo sdlc, últimas 24h)
    desde = now - 86400
    evs = db.query(
        "SELECT action, app, target, status, error, ts FROM audit_events "
        "WHERE module = 'sdlc' AND status NOT IN ('ok', 'aprovado', 'aplicado') AND ts >= ? "
        "ORDER BY ts DESC LIMIT 30",
        (desde,),
    )
    for ev in evs:
        if ev.get("action") in ("pulado", "infra_adiada", "entrada_barrada", "falhou_suite"):
            continue  # pulado/falhou_suite já têm fonte própria; infra_adiada/entrada_barrada não são defeitos de execução
        alvo = ev.get("target") or ev.get("action") or "sdlc"
        msg = f"{ev.get('action')}: {ev.get('error') or ev.get('status')}"
        _add(
            tipo="auditoria",
            alvo=str(alvo),
            resumo=msg,
            severidade="alta" if "seguranca" in (ev.get("action") or "") or ev.get("status") == "erro" else "media",
            app=ev.get("app"),
            detalhe=msg,
        )

    # 4. Falhas recentes de partes/modelos (erros de formato ou teste; exclui falhas transitórias de infra/fila)
    partes = db.kv_get("sdlc_partes") or []
    falhas_por_modelo: dict[str, list[dict]] = {}
    for p in partes[-40:]:
        if p.get("ok"):
            continue
        erro_p = str(p.get("erro") or "")
        if sdlc_parte._eh_erro_infra(erro_p):
            continue
        m = p.get("modelo") or "?"
        falhas_por_modelo.setdefault(m, []).append(p)
    for modelo_m, lista in falhas_por_modelo.items():
        if len(lista) >= 2:
            ultima = lista[-1]
            alvo = ultima.get("alvo") or f"modelo:{modelo_m}"
            erro_txt = ultima.get("erro") or "falhas recorrentes em partes"
            # Assinatura estável sem contador volátil (`14x`, `15x`) para evitar re-diagnóstico em loop no mesmo card
            assinatura = f"{modelo_m}|{alvo}|{' '.join(erro_txt.split())[:140]}"
            _add(
                tipo="parte_falha",
                alvo=str(alvo),
                resumo=f"{modelo_m} falhou {len(lista)}x recentemente: {erro_txt[:180]}",
                severidade="media",
                modelo_erro=modelo_m,
                detalhe=erro_txt[:2000],
                chave_id=assinatura,
            )

    # 5. Saúde: estado `sdlc_agora` travado sem tarefa na fila
    st_agora = db.kv_get("sdlc_agora") or {}
    etapa = st_agora.get("etapa") or ""
    quando_agora = float(st_agora.get("quando") or 0)
    if etapa in ("card", "coder", "teste", "tech_lead") and quando_agora > 0 and (now - quando_agora) > TRAVA_AGORA_S:
        ativas = db.query(
            "SELECT task_id FROM ai_tasks WHERE category = 'sdlc' AND status IN ('queued', 'running') LIMIT 1"
        )
        if not ativas:
            alvo = st_agora.get("alvo") or "esteira"
            minutos = int((now - quando_agora) / 60)
            _add(
                tipo="esteira_travada",
                alvo=str(alvo),
                resumo=f"Estado sdlc_agora preso em '{etapa}' há {minutos} min sem tarefa rodando na fila",
                severidade="alta",
                app=st_agora.get("app"),
                detalhe=json.dumps(st_agora, ensure_ascii=False),
            )

    # 6. Saúde: worktrees órfãos ou quebrados em ~/.sdlc
    aplicados_keys = {e.get("key") for e in execucoes if e.get("status") == "aplicado"}
    if sdlc.RAIZ.exists():
        for app_dir in sdlc.RAIZ.iterdir():
            if not app_dir.is_dir():
                continue
            for wt in app_dir.iterdir():
                if not wt.is_dir():
                    continue
                key = wt.name
                quebrado = not (wt / ".git").exists()
                orfao_aplicado = key in aplicados_keys
                if quebrado or orfao_aplicado:
                    motivo = "worktree sem .git (corrompido)" if quebrado else "worktree sobrou após card aplicado"
                    _add(
                        tipo="worktree_orfao",
                        alvo=f"{app_dir.name}/{key}",
                        resumo=f"{motivo}: {wt}",
                        severidade="baixa",
                        detalhe=str(wt),
                    )

    return erros


def _tentar_autocura(erro: dict) -> str | None:
    """Executa ações corretivas determinísticas e seguras antes de gastar IA."""
    tipo = erro["tipo"]

    if tipo == "esteira_travada":
        st = db.kv_get("sdlc_agora") or {}
        st["etapa"] = "parado"
        st["nota"] = f"Atlas destravou estado órfão ({erro['alvo']})"
        st["quando"] = time.time()
        db.kv_set("sdlc_agora", st)
        audit.record("atlas", "autocura_destravar", app=_app_valida_fk(erro.get("app")),
                     target=erro["alvo"], status="ok")
        return "Estado `sdlc_agora` resetado para `parado` (não havia tarefa ativa na fila)."

    if tipo == "worktree_orfao":
        wt = Path(erro.get("detalhe") or "")
        # Só permite limpar dentro de sdlc.RAIZ (nunca fora!)
        try:
            wt_res = wt.resolve()
            raiz_res = sdlc.RAIZ.resolve()
            if not str(wt_res).startswith(str(raiz_res) + os.sep):
                return None
        except Exception:
            return None
        if wt.exists():
            shutil.rmtree(wt, ignore_errors=True)
        # Roda limpar_orfaos e git worktree prune nas apps registradas com sdlc
        for a in registry.all_apps():
            pasta = ((a.get("manifest") or {}).get("sdlc") or {}).get("pasta")
            if pasta:
                p = Path(os.path.expanduser(pasta))
                if (p / ".git").exists():
                    try:
                        sdlc.limpar_orfaos(p)
                    except Exception:
                        pass
                    try:
                        subprocess.run(
                            ["git", "-C", str(p), "worktree", "prune"],
                            check=False,
                            capture_output=True,
                            timeout=30,
                        )
                    except Exception:
                        pass
        audit.record("atlas", "autocura_worktree", target=erro["alvo"], status="ok")
        return f"Worktree órfão removido com segurança ({wt.name}) e `git worktree prune` executado."

    return None


def _prompt_diagnostico(erro: dict) -> str:
    return (
        "Você é o Atlas, engenheiro SRE responsável por sustentar e melhorar a esteira SDLC local do Mac.\n"
        "Você trabalha em dupla com um agente arquiteto N2 que atua 1 vez por dia na fila de delegações para "
        "alterar código, corrigir specs/cards e aplicar melhorias estruturais que você não edita sozinho.\n"
        "Analise o erro abaixo e responda SOMENTE com um objeto JSON válido (sem markdown extra), "
        "em português do Brasil, curto e direto:\n"
        "{\n"
        '  "causa_raiz": "1 a 2 frases explicando o porquê real do erro",\n'
        '  "acao_sugerida": "passo objetivo para corrigir agora",\n'
        '  "aviso_modelo": "regra curta para o modelo não repetir o erro (ou string vazia se não for culpa de modelo)",\n'
        '  "melhoria_esteira": "melhoria na esteira/spec/validação para evitar recorrência (ou string vazia)",\n'
        '  "comentario_jira": "mensagem curta pronta para o card do Jira (ou string vazia se não for card KAN-)",\n'
        '  "delegar_n2": false,\n'
        '  "tarefa_n2_titulo": "só use delegar_n2=true se houver bug estrutural no código/infra da esteira (gateway/sdlc*), nunca por teste pontual de card",\n'
        '  "tarefa_n2_acao": "o que o N2 deve alterar no código da esteira e como testar (ou vazio se delegar_n2=false)",\n'
        '  "tarefa_n2_arquivos": "caminhos prováveis separados por vírgula (ou vazio)"\n'
        "}\n\n"
        f"TIPO: {erro['tipo']}\n"
        f"SEVERIDADE: {erro['severidade']}\n"
        f"APP: {erro.get('app') or 'desconhecida'}\n"
        f"ALVO: {erro['alvo']}\n"
        f"MODELO ENVOLVIDO: {erro.get('modelo_erro') or 'nenhum'}\n"
        f"RESUMO: {erro['resumo']}\n"
        f"DETALHE/LOG:\n{(erro.get('detalhe') or '')[:2200]}\n"
    )


def _salvar_ocorrencia(
    erro: dict,
    *,
    causa_raiz: str,
    acao_tomada: str,
    melhoria: str,
    modelo: str | None,
    task_id: str | None,
    status: str,
):
    agora = time.time()
    app_fk = _app_valida_fk(erro.get("app"))
    if modelo:
        db.garantir_modelo(modelo)
    existente = db.one("SELECT tentativas, criado_em FROM atlas_ocorrencias WHERE erro_id=?", (erro["erro_id"],))
    tentativas = (existente["tentativas"] + 1) if existente else 1
    criado_em = existente["criado_em"] if existente else agora
    db.execute(
        "INSERT OR REPLACE INTO atlas_ocorrencias("
        "erro_id, tipo, app, alvo, severidade, resumo, causa_raiz, acao_tomada, melhoria, "
        "modelo, task_id, status, tentativas, criado_em, atualizado_em) "
        "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            erro["erro_id"],
            erro["tipo"],
            app_fk,
            erro["alvo"],
            erro["severidade"],
            erro["resumo"],
            causa_raiz[:1000],
            acao_tomada[:1000],
            melhoria[:1000],
            modelo,
            task_id,
            status,
            tentativas,
            criado_em,
            agora,
        ),
    )


def _comentar_jira_se_aplicavel(erro: dict, texto: str, jira=None) -> bool:
    if not texto or os.environ.get("ATLAS_COMENTAR_JIRA", "1") == "0":
        return False
    m = _KAN_RE.search(erro.get("alvo") or "")
    if not m:
        return False
    key = m.group(1)
    try:
        if jira is None:
            from . import sdlc_agente
            jira = sdlc_agente._jira()
        jira.comentar(key, f"🏛️ [Atlas · P0] {texto[:1500]}")
        audit.record("atlas", "jira_comentado", app=_app_valida_fk(erro.get("app")), target=key, status="ok")
        return True
    except Exception as e:
        audit.record("atlas", "jira_erro", app=_app_valida_fk(erro.get("app")), target=key,
                     status="erro", error=str(e)[:200])
        return False


def tratar_erro(
    erro: dict,
    *,
    pedir: Callable[..., dict] = pedir_llm,
    jira=None,
) -> dict:
    """Trata um erro individual: tenta autocura segura e/ou diagnostica via LLM local (P0)."""
    # 1. Autocura determinística para problemas de saúde operacional
    _marcar_passo("verificando_autocura", erro["alvo"], f"Checando autocura para {erro['tipo']}")
    cura = _tentar_autocura(erro)
    if cura:
        _marcar_passo("autocura", erro["alvo"], cura)
        _salvar_ocorrencia(
            erro,
            causa_raiz=erro["resumo"],
            acao_tomada=cura,
            melhoria="Autocura automática aplicada pelo Atlas.",
            modelo=None,
            task_id=None,
            status="autocura",
        )
        return {"erro_id": erro["erro_id"], "status": "autocura", "acao": cura}

    # 2. Diagnóstico via LLM local na fila de IA com prioridade máxima (P0)
    m_pref = modelo_preferido()
    _marcar_passo("fila_ia", erro["alvo"], f"Enviado à fila de IA (P0) · {m_pref}: {erro['resumo'][:120]}", modelo=m_pref)
    resp = pedir(_prompt_diagnostico(erro), f"diagnosticar {erro['alvo']}")
    if resp.get("adiado"):     # sem ocorrência nem auditoria de erro: o erro segue aguardando diagnóstico
        _marcar_passo("adiado", erro["alvo"], str(resp.get("error", "")), modelo=resp.get("model"))
        return {"erro_id": erro["erro_id"], "status": "adiado"}
    if not resp.get("ok"):
        _marcar_passo("erro_fila", erro["alvo"], f"Falha na fila P0: {resp.get('error', '?')}", modelo=resp.get("model"))
        _salvar_ocorrencia(
            erro,
            causa_raiz="Falha ao consultar LLM local na fila de IA.",
            acao_tomada=f"Erro na fila P0: {resp.get('error', '?')}",
            melhoria="",
            modelo=resp.get("model"),
            task_id=resp.get("task_id"),
            status="erro",
        )
        audit.record("atlas", "diagnostico_falhou", app=_app_valida_fk(erro.get("app")),
                     target=erro["alvo"], status="erro", error=str(resp.get("error", ""))[:200])
        return {"erro_id": erro["erro_id"], "status": "erro", "erro": resp.get("error")}

    _marcar_passo("aplicando", erro["alvo"], "Gravando diagnóstico, perfil do modelo, Jira e delegação N2", modelo=resp.get("model"), task_id=resp.get("task_id"))

    dados = _extrair_json(resp.get("response", ""))
    if not isinstance(dados, dict):
        dados = {}
    causa = str(dados.get("causa_raiz") or resp.get("response", "")[:400]).strip()
    acao = str(dados.get("acao_sugerida") or "Revisar erro e aplicar correção sugerida.").strip()
    aviso_modelo = str(dados.get("aviso_modelo") or "").strip()
    melhoria = str(dados.get("melhoria_esteira") or "").strip()
    comentario_jira = str(dados.get("comentario_jira") or "").strip()

    acoes_executadas = [acao]

    # 3. Injeta aprendizado no perfil do modelo apenas se o erro for do modelo (não infra/SSD/timeout)
    eh_infra = sdlc_parte._eh_erro_infra(f"{erro.get('resumo', '')}\n{erro.get('detalhe', '')}")
    if aviso_modelo and erro.get("modelo_erro") and not eh_infra:
        try:
            sdlc_perfil.avisar(
                erro["modelo_erro"],
                f"Atlas: {aviso_modelo[:180]}",
                f"{erro['alvo']} — {erro['resumo'][:140]}",
            )
            acoes_executadas.append(f"regra gravada no perfil de {erro['modelo_erro']}")
        except Exception as e:
            log.warning("Atlas falhou ao atualizar sdlc_perfil: %s", e)

    # 4. Comenta no Jira para cards KAN-xxx
    msg_jira = comentario_jira or (f"Causa raiz: {causa}\nAção recomendada: {acao}" if _KAN_RE.search(erro["alvo"]) else "")
    if msg_jira and _comentar_jira_se_aplicavel(erro, msg_jira, jira=jira):
        acoes_executadas.append("diagnóstico comentado no Jira")

    acao_final = " | ".join(acoes_executadas)
    _salvar_ocorrencia(
        erro,
        causa_raiz=causa,
        acao_tomada=acao_final,
        melhoria=melhoria,
        modelo=resp.get("model"),
        task_id=resp.get("task_id"),
        status="tratado",
    )

    # 5. Delega ao agente N2 quando a LLM apontar defeito estrutural ou em falhas sistêmicas da esteira
    delegacao_criada = None
    quer_delegar = bool(dados.get("delegar_n2")) or (
        bool(melhoria) and erro.get("tipo") in ("seguranca", "esteira_travada", "auditoria")
    )
    if quer_delegar:
        titulo_n2 = str(dados.get("tarefa_n2_titulo") or f"Corrigir {erro['alvo']}: {erro['tipo']}").strip()
        acao_n2 = str(dados.get("tarefa_n2_acao") or melhoria or acao).strip()
        arquivos_n2 = str(dados.get("tarefa_n2_arquivos") or "").strip()
        delegacao_criada = criar_delegacao(
            alvo=erro["alvo"],
            titulo=titulo_n2,
            acao_pedida=acao_n2,
            contexto=f"Causa raiz: {causa}\nResumo: {erro['resumo']}",
            prioridade=erro.get("severidade", "media"),
            app=erro.get("app"),
            erro_id=erro["erro_id"],
            arquivos_sugeridos=arquivos_n2,
        )

    audit.record(
        "atlas",
        "erro_tratado",
        app=_app_valida_fk(erro.get("app")),
        target=erro["alvo"],
        kind=erro["tipo"],
        status="ok",
    )
    return {
        "erro_id": erro["erro_id"],
        "status": "tratado",
        "causa_raiz": causa,
        "acao_tomada": acao_final,
        "melhoria": melhoria,
        "modelo": resp.get("model"),
        "task_id": resp.get("task_id"),
        "priority": resp.get("priority", PRIORIDADE),
        "delegacao_id": delegacao_criada.get("delegacao_id") if delegacao_criada else None,
    }


def analisar_melhorias(*, pedir: Callable[..., dict] = pedir_llm) -> dict:
    """Usa a LLM local (P0) para propor melhorias estruturais na esteira com base em DORA + erros reais."""
    dora = sdlc_metricas.metricas_dora()
    m = sdlc_metricas.coletar_metricas()
    ocorrencias = db.query(
        "SELECT tipo, app, alvo, severidade, resumo, causa_raiz, melhoria, status "
        "FROM atlas_ocorrencias ORDER BY atualizado_em DESC LIMIT 15"
    )
    prompt = (
        "Você é o Atlas, arquiteto responsável por evoluir a esteira SDLC local do Gateway.\n"
        "Com base nas métricas DORA e nas ocorrências recentes abaixo, proponha de 3 a 5 melhorias "
        "concretas, simples e de alto impacto para aumentar a confiabilidade e taxa de aprovação da esteira.\n"
        "Responda SOMENTE com um JSON array de objetos:\n"
        '[{"titulo": "...", "area": "spec|modelos|seguranca|merge|observabilidade", '
        '"prioridade": "alta|media|baixa", "problema": "...", "acao": "..."}]\n\n'
        f"DORA (7d): {json.dumps(dora, ensure_ascii=False)}\n"
        f"RESUMO SDLC: {json.dumps(m.get('resumo', {}), ensure_ascii=False)}\n"
        f"OCORRÊNCIAS RECENTES:\n{json.dumps(ocorrencias, ensure_ascii=False)[:3500]}\n"
    )
    _marcar_passo("melhorias", "esteira", "Consultando LLM local (P0) para propor melhorias baseadas em DORA")
    resp = pedir(prompt, "propor melhorias da esteira")
    if not resp.get("ok"):
        _marcar_passo("ocioso", "esteira", f"Análise de melhorias falhou: {resp.get('error', '?')}")
        return {"ok": False, "error": resp.get("error", "falha na fila de IA")}

    parsed = _extrair_json(resp.get("response", ""))
    itens = parsed if isinstance(parsed, list) else (parsed.get("melhorias", []) if isinstance(parsed, dict) else [])
    limpos = []
    for it in itens[:6]:
        if isinstance(it, dict) and it.get("titulo"):
            limpos.append({
                "titulo": str(it.get("titulo", ""))[:120],
                "area": str(it.get("area", "esteira"))[:40],
                "prioridade": str(it.get("prioridade", "media"))[:20],
                "problema": str(it.get("problema", ""))[:300],
                "acao": str(it.get("acao", ""))[:400],
            })
    if not limpos and resp.get("response"):
        limpos.append({
            "titulo": "Diagnóstico geral do Atlas",
            "area": "esteira",
            "prioridade": "media",
            "problema": "Análise textual livre retornada pelo modelo.",
            "acao": str(resp["response"])[:400],
        })
    registro = {
        "quando": time.time(),
        "modelo": resp.get("model"),
        "task_id": resp.get("task_id"),
        "priority": resp.get("priority", PRIORIDADE),
        "itens": limpos,
    }
    db.kv_set(KV_MELHORIAS, registro)
    for it in limpos:
        if it.get("prioridade") in ("critica", "alta"):
            criar_delegacao(
                alvo=f"esteira:{it.get('area', 'geral')}",
                titulo=it["titulo"],
                acao_pedida=it["acao"],
                contexto=it["problema"],
                prioridade=it["prioridade"],
            )
    audit.record("atlas", "melhorias_geradas", target=str(len(limpos)), status="ok")
    _marcar_passo("ocioso", "esteira", f"Plano atualizado com {len(limpos)} melhoria(s) para a esteira", modelo=resp.get("model"))
    return {"ok": True, **registro}


def _delegacao_id(alvo: str, titulo: str) -> str:
    chave = f"{alvo.strip().lower()}|{titulo.strip().lower()[:140]}".encode("utf-8", errors="ignore")
    return hashlib.sha256(chave).hexdigest()[:16]


def criar_delegacao(
    *,
    alvo: str,
    titulo: str,
    acao_pedida: str,
    contexto: str = "",
    prioridade: str = "media",
    app: str | None = None,
    erro_id: str | None = None,
    arquivos_sugeridos: str = "",
    origem: str = "atlas",
) -> dict:
    """Cria (idempotente) uma tarefa delegada pelo Atlas ou Cérbero para a fila diária do agente N2."""
    prio = prioridade if prioridade in ("critica", "alta", "media", "baixa") else "media"
    origens_ok = ("atlas", "cerbero", "odisseu", "hestia", "egide", "hermes", "prometeu", "argos", "mnemosine", "nemesis", "arquimedes", "demeter", "socrates", "olimpo", "semideus")
    org = origem if origem in origens_ok else "atlas"
    did = _delegacao_id(alvo, titulo)
    agora = time.time()
    # Deduplicação por (origem, alvo) enquanto já houver delegação aberta (evita centenas de cópias
    # quando números dinâmicos no título mudam a cada ciclo, ex.: "9.9 GB" vs "9.8 GB").
    aberta = db.one(
        "SELECT delegacao_id, status FROM atlas_delegacoes "
        "WHERE origem=? AND alvo=? AND status IN ('pendente', 'em_andamento') "
        "ORDER BY atualizado_em DESC LIMIT 1",
        (org, alvo[:120]),
    )
    if aberta:
        db.execute(
            "UPDATE atlas_delegacoes SET titulo=?, contexto=?, acao_pedida=?, prioridade=?, "
            "arquivos_sugeridos=COALESCE(NULLIF(?, ''), arquivos_sugeridos), atualizado_em=? "
            "WHERE delegacao_id=?",
            (titulo[:180], contexto[:1500], acao_pedida[:1500], prio, arquivos_sugeridos[:400], agora, aberta["delegacao_id"]),
        )
        return {"ok": True, "delegacao_id": aberta["delegacao_id"], "status": aberta["status"], "duplicada": True, "origem": org}

    existente = db.one("SELECT delegacao_id, status FROM atlas_delegacoes WHERE delegacao_id=?", (did,))
    if existente and existente["status"] in ("pendente", "em_andamento", "concluida"):
        return {"ok": True, "delegacao_id": did, "status": existente["status"], "duplicada": True}

    app_fk = _app_valida_fk(app)
    erro_fk = None
    if erro_id and db.one("SELECT erro_id FROM atlas_ocorrencias WHERE erro_id=?", (erro_id,)):
        erro_fk = erro_id
    db.execute(
        "INSERT OR REPLACE INTO atlas_delegacoes("
        "delegacao_id, erro_id, app, origem, alvo, prioridade, titulo, contexto, acao_pedida, "
        "arquivos_sugeridos, status, resolucao, criado_em, atualizado_em, concluido_em) "
        "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pendente', NULL, ?, ?, NULL)",
        (
            did,
            erro_fk,
            app_fk,
            org,
            alvo[:120],
            prio,
            titulo[:180],
            contexto[:1500],
            acao_pedida[:1500],
            arquivos_sugeridos[:400],
            agora,
            agora,
        ),
    )
    audit.record(org, "delegado_n2", app=app_fk, target=alvo[:120], kind=prio, status="ok")
    return {"ok": True, "delegacao_id": did, "status": "pendente", "duplicada": False, "origem": org}


def delegar_ocorrencia(erro_id: str) -> dict:
    """Promove manualmente uma ocorrência já registrada pelo Atlas para a fila do agente N2."""
    o = db.one("SELECT * FROM atlas_ocorrencias WHERE erro_id=?", (erro_id,))
    if not o:
        return {"ok": False, "error": "ocorrência não encontrada"}
    return criar_delegacao(
        alvo=o["alvo"],
        titulo=f"Corrigir {o['alvo']}: {o['tipo']}",
        acao_pedida=o.get("melhoria") or o.get("acao_tomada") or o["resumo"],
        contexto=f"Causa raiz: {o.get('causa_raiz') or '-'}\nResumo: {o['resumo']}",
        prioridade=o.get("severidade") or "media",
        app=o.get("app"),
        erro_id=o["erro_id"],
    )


def listar_delegacoes(status: str | None = None, limit: int = 50, origem: str | None = None) -> list[dict]:
    """Lista delegações do Atlas/Cérbero para o agente N2 (mais prioritárias primeiro)."""
    clausulas, params = [], []
    if status:
        clausulas.append("status = ?")
        params.append(status)
    if origem:
        clausulas.append("origem = ?")
        params.append(origem)
    where = (" WHERE " + " AND ".join(clausulas)) if clausulas else ""
    params.append(limit)
    return db.query(
        f"SELECT * FROM atlas_delegacoes{where} "
        "ORDER BY CASE status WHEN 'em_andamento' THEN 0 WHEN 'pendente' THEN 1 WHEN 'concluida' THEN 2 WHEN 'rejeitada' THEN 3 ELSE 9 END, "
        "CASE prioridade WHEN 'critica' THEN 0 WHEN 'alta' THEN 1 WHEN 'media' THEN 2 WHEN 'baixa' THEN 3 ELSE 9 END, "
        "CASE WHEN origem='odisseu' THEN 1 ELSE 0 END, "
        "atualizado_em DESC LIMIT ?",
        tuple(params),
    )


def atualizar_delegacao(delegacao_id: str, status: str, resolucao: str = "") -> dict:
    """Atualiza status de uma delegação; ao concluir, resolve também a ocorrência vinculada."""
    if status not in ("pendente", "em_andamento", "concluida", "rejeitada"):
        return {"ok": False, "error": "status inválido"}
    row = db.one("SELECT delegacao_id, erro_id, app, alvo FROM atlas_delegacoes WHERE delegacao_id=?", (delegacao_id,))
    if not row:
        return {"ok": False, "error": "delegação não encontrada"}
    agora = time.time()
    concluido_em = agora if status in ("concluida", "rejeitada") else None
    db.execute(
        "UPDATE atlas_delegacoes SET status=?, resolucao=?, atualizado_em=?, concluido_em=? WHERE delegacao_id=?",
        (status, (resolucao or "")[:1500] or None, agora, concluido_em, delegacao_id),
    )
    if status == "concluida" and row.get("erro_id"):
        db.execute(
            "UPDATE atlas_ocorrencias SET status='resolvido', atualizado_em=? WHERE erro_id=?",
            (agora, row["erro_id"]),
        )
    if status == "concluida" and row.get("alvo"):
        db.execute(
            "UPDATE odisseu_cards SET status='ajustado', resumo_acao=?, atualizado_em=? WHERE delegacao_id=?",
            ((f"Resolvido pelo N2: {resolucao}" if resolucao else "Resolvido pelo N2")[:500], agora, delegacao_id),
        )
    audit.record("atlas", f"delegacao_{status}", app=row.get("app"), target=row.get("alvo"), status="ok")
    return {"ok": True, "delegacao_id": delegacao_id, "status": status}


def resolver_ocorrencia(erro_id: str, novo_status: str = "resolvido") -> dict:
    if novo_status not in ("resolvido", "pendente"):
        return {"ok": False, "error": "status inválido (use 'resolvido' ou 'pendente')"}
    row = db.one("SELECT erro_id FROM atlas_ocorrencias WHERE erro_id=?", (erro_id,))
    if not row:
        return {"ok": False, "error": "ocorrência não encontrada"}
    db.execute(
        "UPDATE atlas_ocorrencias SET status=?, atualizado_em=? WHERE erro_id=?",
        (novo_status, time.time(), erro_id),
    )
    audit.record("atlas", f"ocorrencia_{novo_status}", target=erro_id, status="ok")
    return {"ok": True, "erro_id": erro_id, "status": novo_status}


def _ids_ja_tratados() -> set[str]:
    return {
        str(r["erro_id"])
        for r in db.query(
            "SELECT erro_id FROM atlas_ocorrencias WHERE status IN ('tratado', 'autocura', 'resolvido', 'ignorado')"
        )
        if r.get("erro_id")
    }


def _aplicados_keys() -> set[str]:
    keys: set[str] = set()
    for kv_name in ("sdlc_execucoes", "sdlc_deploys"):
        for item in (db.kv_get(kv_name) or []):
            if isinstance(item, dict) and item.get("status") == "aplicado" and item.get("key"):
                keys.add(str(item["key"]))
    return keys


def sanear_obsoletas(
    erros_ativos: list[dict] | None = None,
    agora: float | None = None,
) -> dict:
    """Encerra ocorrências e delegações N2 obsoletas cujo erro já saiu da esteira (sem apagar histórico)."""
    now = time.time() if agora is None else float(agora)
    ativos = coletar_erros(agora=now) if erros_ativos is None else list(erros_ativos)
    ativos_ids = {str(e["erro_id"]) for e in ativos if e.get("erro_id")}
    ativos_alvos = {str(e["alvo"]) for e in ativos if e.get("alvo")}
    aplicados = _aplicados_keys()

    oc_resolvidas = 0
    oc_ignoradas = 0
    corte_oc = now - OBSOLETA_RESOLVER_S
    rows_oc = db.query(
        "SELECT erro_id, alvo, status, atualizado_em FROM atlas_ocorrencias "
        "WHERE status NOT IN ('resolvido', 'ignorado')"
    )
    for r in rows_oc:
        eid = str(r["erro_id"])
        alvo = str(r.get("alvo") or "")
        st = str(r.get("status") or "")
        att = float(r.get("atualizado_em") or 0.0)
        saiu_ativos = eid not in ativos_ids
        card_aplicado = bool(alvo and alvo in aplicados)
        if st in ("tratado", "autocura") and (card_aplicado or (saiu_ativos and att > 100 and att <= corte_oc)):
            db.execute("UPDATE atlas_ocorrencias SET status='resolvido', atualizado_em=? WHERE erro_id=?", (now, eid))
            oc_resolvidas += 1
        elif st == "erro" and saiu_ativos and att > 100 and att <= corte_oc:
            db.execute("UPDATE atlas_ocorrencias SET status='ignorado', atualizado_em=? WHERE erro_id=?", (now, eid))
            oc_ignoradas += 1

    del_fechadas = 0
    corte_del = now - DELEGACAO_OBSOLETA_S
    rows_del = db.query(
        "SELECT delegacao_id, erro_id, alvo, atualizado_em FROM atlas_delegacoes "
        "WHERE origem='atlas' AND status='pendente'"
    )
    oc_fechados_ids = {
        str(r["erro_id"])
        for r in db.query("SELECT erro_id FROM atlas_ocorrencias WHERE status IN ('resolvido', 'ignorado')")
    }
    for d in rows_del:
        did = str(d["delegacao_id"])
        deid = str(d.get("erro_id") or "")
        dalvo = str(d.get("alvo") or "")
        datt = float(d.get("atualizado_em") or 0.0)
        if (deid and deid in oc_fechados_ids) or (dalvo and dalvo in aplicados):
            db.execute(
                "UPDATE atlas_delegacoes SET status='concluida', resolucao=?, atualizado_em=?, concluido_em=? WHERE delegacao_id=?",
                ("Encerrada automaticamente pelo Atlas: ocorrência resolvida ou card aplicado na esteira.", now, now, did),
            )
            del_fechadas += 1
        elif dalvo.startswith("KAN-") and dalvo not in ativos_alvos and datt > 100 and datt <= corte_del:
            db.execute(
                "UPDATE atlas_delegacoes SET status='rejeitada', resolucao=?, atualizado_em=?, concluido_em=? WHERE delegacao_id=?",
                ("Encerrada automaticamente pelo Atlas: card sem falha ativa há > 72h.", now, now, did),
            )
            del_fechadas += 1

    total = oc_resolvidas + oc_ignoradas + del_fechadas
    if total > 0:
        audit.record("atlas", "saneamento_obsoletas", target=f"oc={oc_resolvidas + oc_ignoradas},del={del_fechadas}", status="ok")
    return {
        "ocorrencias_resolvidas": oc_resolvidas,
        "ocorrencias_ignoradas": oc_ignoradas,
        "delegacoes_fechadas": del_fechadas,
    }


def rodar_ciclo(
    *,
    max_erros: int = MAX_POR_RODADA,
    pedir: Callable[..., dict] = pedir_llm,
    jira=None,
    forcar: bool = False,
) -> dict:
    """Executa um ciclo completo de vigilância e tratamento do Atlas."""
    if not _lock.acquire(blocking=False):
        return {"ok": False, "motivo": "atlas já está em execução"}
    inicio = time.time()
    try:
        _marcar_passo("varrendo", "esteira", "Varrendo as 6 fontes de erro da esteira SDLC...", progresso="0/0")
        erros = coletar_erros(agora=inicio)
        saneamento = sanear_obsoletas(erros_ativos=erros, agora=inicio)
        ja_tratados = _ids_ja_tratados()
        falhas_hist = {
            str(r["erro_id"]): (int(r.get("tentativas") or 1), float(r.get("atualizado_em") or 0.0))
            for r in db.query("SELECT erro_id, tentativas, atualizado_em FROM atlas_ocorrencias WHERE status='erro'")
        }
        pendentes = []
        for e in erros:
            if not forcar and e["erro_id"] in ja_tratados:
                continue
            if not forcar and e["erro_id"] in falhas_hist:
                tent, ult_err = falhas_hist[e["erro_id"]]
                if tent >= MAX_RETENTATIVAS_ERRO or (inicio - ult_err) < RETENTATIVA_ERRO_S:
                    continue
            pendentes.append(e)
        # Prioriza severidade: critica > alta > media > baixa
        ordem_sev = {"critica": 0, "alta": 1, "media": 2, "baixa": 3}
        pendentes.sort(key=lambda e: ordem_sev.get(e["severidade"], 9))

        lote = pendentes[:max_erros]
        resultados = []
        for idx, erro in enumerate(lote, 1):
            _marcar_passo(
                "analisando",
                erro["alvo"],
                f"Tratando {idx}/{len(lote)} ({erro['severidade']}): {erro['resumo'][:120]}",
                progresso=f"{idx}/{len(lote)}",
            )
            resultados.append(tratar_erro(erro, pedir=pedir, jira=jira))

        fim = time.time()
        resumo_fim = (
            f"Ciclo concluído em {round(fim - inicio, 1)}s: {len(resultados)} tratado(s), "
            f"{max(0, len(pendentes) - len(resultados))} restante(s)"
        )
        _marcar_passo("ocioso", "", resumo_fim, progresso=f"{len(resultados)}/{len(lote)}")
        estado = {
            "etapa": "ocioso",
            "alvo_atual": "",
            "detalhe_atual": resumo_fim,
            "modelo": modelo_preferido(),
            "prioridade": PRIORIDADE,
            "pausado": pausado(),
            "ultima_rodada": fim,
            "atualizado_em": fim,
            "duracao_s": round(fim - inicio, 1),
            "erros_detectados": len(erros),
            "erros_novos": len(pendentes),
            "tratados_na_rodada": len(resultados),
            "saneamento": saneamento,
            "progresso": f"{len(resultados)}/{len(lote)}",
        }
        db.kv_set(KV_ESTADO, estado)
        return {"ok": True, "estado": estado, "resultados": resultados}
    finally:
        _lock.release()


def metricas_eficiencia() -> dict:
    """Calcula as 3 métricas de eficácia Atlas + N2 sobre o histórico completo no PostgreSQL."""
    todas_oc = db.query("SELECT erro_id, status FROM atlas_ocorrencias")
    todas_del = db.query("SELECT delegacao_id, erro_id, status FROM atlas_delegacoes")

    total_oc = len(todas_oc)
    ids_delegados = {d["erro_id"] for d in todas_del if d.get("erro_id")}

    atlas_sozinho = sum(
        1 for o in todas_oc
        if o.get("status") in ("autocura", "tratado", "resolvido") and o["erro_id"] not in ids_delegados
    )
    ocorrencias_delegadas = sum(1 for o in todas_oc if o["erro_id"] in ids_delegados)

    n2_total = len(todas_del)
    n2_concluidas = sum(1 for d in todas_del if d.get("status") == "concluida")
    n2_pendentes = sum(1 for d in todas_del if d.get("status") in ("pendente", "em_andamento"))
    n2_rejeitadas = sum(1 for d in todas_del if d.get("status") == "rejeitada")

    return {
        "total_ocorrencias": total_oc,
        "atlas_resolveu_sozinho": atlas_sozinho,
        "solucao_atlas_pct": round(atlas_sozinho / total_oc * 100, 1) if total_oc else None,
        "ocorrencias_delegadas": ocorrencias_delegadas,
        "delegacao_n2_pct": round(ocorrencias_delegadas / total_oc * 100, 1) if total_oc else None,
        "n2_total": n2_total,
        "n2_concluidas": n2_concluidas,
        "n2_pendentes": n2_pendentes,
        "n2_rejeitadas": n2_rejeitadas,
        "solucao_n2_pct": round(n2_concluidas / n2_total * 100, 1) if n2_total else None,
    }


def slos_agente(ef: dict | None = None, erros_aguardando: int | None = None) -> dict:
    """5 métricas (SLOs DORA + Esteira) sob responsabilidade do Atlas."""
    from . import panteao, sdlc_metricas
    m_ef = ef or metricas_eficiencia()
    dora = sdlc_metricas.metricas_dora(janela_dias=7)
    execs = db.kv_get("sdlc_execucoes") or []
    aprov = sum(1 for e in execs if e.get("status") in ("aprovado", "aplicado"))
    aprov_pct = round(aprov / len(execs) * 100, 1) if execs else 100.0
    if erros_aguardando is None:
        ja_tratados = _ids_ja_tratados()
        aguard = sum(1 for e in coletar_erros() if e["erro_id"] not in ja_tratados)
    else:
        aguard = int(erros_aguardando)
    cfr = float(dora.get("change_fail_rate_pct") or 0.0)
    lt = float(dora.get("change_lead_time_s") or 0.0)
    sol = m_ef.get("solucao_atlas_pct")
    slos = [
        panteao.slo("dora_cfr", "Change Fail Rate (7d)", cfr, "%", "<= 20%",
                    cfr <= 20.0 or int(dora.get("amostra") or 0) < 3,
                    critica=(int(dora.get("amostra") or 0) >= 3 and cfr > 40.0),
                    detalhe=f"amostra={dora.get('amostra', 0)} deploys"),
        panteao.slo("cards_aprovados", "Aprovação Esteira", aprov_pct, "%", ">= 70%",
                    aprov_pct >= 70.0 or len(execs) < 3,
                    critica=(len(execs) >= 5 and aprov_pct < 50.0),
                    detalhe=f"{aprov}/{len(execs)} execuções"),
        panteao.slo("dora_lead_time", "Change Lead Time", round(lt, 0), "s", "<= 900s",
                    lt <= 900.0, critica=(lt > 2400.0), detalhe="card → merge"),
        panteao.slo("erros_aguardando", "Erros Aguardando", aguard, "", "<= 2",
                    aguard <= 2, critica=(aguard >= 6), detalhe="ocorrências sem tratamento"),
        panteao.slo("solucao_atlas", "Solução Autônoma N1", sol if sol is not None else 100.0, "%", ">= 50%",
                    sol is None or sol >= 50.0, critica=(sol is not None and sol < 25.0),
                    detalhe=f"{m_ef['atlas_resolveu_sozinho']}/{m_ef['total_ocorrencias']} ocorrências"),
    ]
    return panteao.avaliar_slos(slos)


def metricas_controle(
    *,
    agora: float | None = None,
    erros_ativos: list[dict] | None = None,
    ja_tratados: set[str] | None = None,
    ef: dict | None = None,
    av: dict | None = None,
) -> dict:
    """Métricas operacionais completas de controle de saúde e infraestrutura do Atlas + N2."""
    from . import sdlc_metricas
    now = time.time() if agora is None else float(agora)
    ativos = coletar_erros(agora=now) if erros_ativos is None else list(erros_ativos)
    trat_ids = _ids_ja_tratados() if ja_tratados is None else set(ja_tratados)
    aguard = sum(1 for e in ativos if e["erro_id"] not in trat_ids)
    ativos_ids = {e["erro_id"] for e in ativos}

    est = db.kv_get(KV_ESTADO) or {}
    ult_rod = est.get("ultima_rodada")
    heartbeat_idade = round(max(0.0, now - float(ult_rod)), 1) if ult_rod else None
    worker_vivo = bool(_worker is not None and _worker.is_alive())
    heartbeat_ok = (not pausado()) and worker_vivo and heartbeat_idade is not None and heartbeat_idade <= (INTERVALO_PADRAO * 3)

    oc_rows = db.query("SELECT erro_id, tipo, status, tentativas, atualizado_em FROM atlas_ocorrencias")
    oc_tot = len(oc_rows)
    por_st = {"tratado": 0, "autocura": 0, "resolvido": 0, "ignorado": 0, "erro": 0, "pendente": 0}
    obsoletas_ab = 0
    tent_sum = 0
    parte_24h = 0
    corte_24h = now - 86400
    corte_obs = now - OBSOLETA_RESOLVER_S
    for r in oc_rows:
        st = str(r.get("status") or "pendente")
        por_st[st] = por_st.get(st, 0) + 1
        tent_sum += int(r.get("tentativas") or 1)
        att = float(r.get("atualizado_em") or 0.0)
        if st not in ("resolvido", "ignorado") and r["erro_id"] not in ativos_ids and att > 100 and att <= corte_obs:
            obsoletas_ab += 1
        if r.get("tipo") == "parte_falha" and att >= corte_24h:
            parte_24h += 1

    reinc_media = round(tent_sum / max(1, oc_tot), 2) if oc_tot else 1.0
    mel = db.kv_get(KV_MELHORIAS) or {}
    mel_quando = mel.get("quando")
    mel_idade_h = round(max(0.0, now - float(mel_quando)) / 3600, 1) if mel_quando else None
    mel_ok = mel_idade_h is not None and mel_idade_h <= 48.0 and bool(mel.get("itens"))

    del_atlas_pend = int(
        (db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE origem='atlas' AND status IN ('pendente','em_andamento')") or {}).get("n") or 0
    )
    del_cod_pend = int(
        (db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE origem!='odisseu' AND status IN ('pendente','em_andamento')") or {}).get("n") or 0
    )

    m_ef = ef or metricas_eficiencia()
    m_av = av or slos_agente(ef=m_ef, erros_aguardando=aguard)
    dora = sdlc_metricas.metricas_dora(janela_dias=7, agora=now)

    return {
        "worker_ativo": worker_vivo,
        "pausado": pausado(),
        "heartbeat_idade_s": heartbeat_idade,
        "heartbeat_saudavel": heartbeat_ok,
        "erros_ativos": len(ativos),
        "erros_aguardando": aguard,
        "ocorrencias_total": oc_tot,
        "ocorrencias_abertas": sum(v for k, v in por_st.items() if k not in ("resolvido", "ignorado")),
        "ocorrencias_tratadas": por_st["tratado"],
        "ocorrencias_autocuras": por_st["autocura"],
        "ocorrencias_resolvidas": por_st["resolvido"],
        "ocorrencias_ignoradas": por_st["ignorado"],
        "ocorrencias_em_erro": por_st["erro"],
        "ocorrencias_obsoletas_abertas": obsoletas_ab,
        "reincidencia_media_tentativas": reinc_media,
        "reincidencia_parte_falha_24h": parte_24h,
        "melhorias_idade_h": mel_idade_h,
        "melhorias_atualizadas": mel_ok,
        "n2_pendentes_total": m_ef["n2_pendentes"],
        "n2_atlas_pendentes": del_atlas_pend,
        "n2_codigo_pendentes": del_cod_pend,
        "n2_concluidas": m_ef["n2_concluidas"],
        "solucao_atlas_pct": m_ef["solucao_atlas_pct"],
        "delegacao_n2_pct": m_ef["delegacao_n2_pct"],
        "solucao_n2_pct": m_ef["solucao_n2_pct"],
        "nota_slos_pct": m_av["nota_slos_pct"],
        "dora_amostra_7d": int(dora.get("amostra") or 0),
        "dora_change_fail_rate_pct": float(dora.get("change_fail_rate_pct") or 0.0),
        "saude_infra_ok": (aguard <= 2 and obsoletas_ab == 0 and por_st["erro"] <= 2 and (not worker_vivo or heartbeat_ok)),
        "calculado_em": now,
    }


def estado_completo() -> dict:
    """Snapshot completo para `/v1/atlas`, `/v1/admin/atlas` e o HTML do Gateway."""
    est = db.kv_get(KV_ESTADO) or {}
    est.setdefault("etapa", "ocioso")
    est["pausado"] = pausado()
    est["prioridade"] = PRIORIDADE
    est.setdefault("modelo", modelo_preferido())
    est["worker_ativo"] = bool(_worker is not None and _worker.is_alive())

    ocorrencias = db.query(
        "SELECT erro_id, tipo, app, alvo, severidade, resumo, causa_raiz, acao_tomada, melhoria, "
        "modelo, task_id, status, tentativas, criado_em, atualizado_em "
        "FROM atlas_ocorrencias ORDER BY atualizado_em DESC LIMIT 50"
    )
    cont = {"tratado": 0, "autocura": 0, "resolvido": 0, "ignorado": 0, "pendente": 0, "erro": 0}
    for r in db.query("SELECT status, COUNT(*) AS n FROM atlas_ocorrencias GROUP BY status"):
        st = str(r.get("status") or "pendente")
        cont[st] = int(r.get("n") or 0)

    melhorias = db.kv_get(KV_MELHORIAS) or {"quando": None, "itens": []}
    erros_ativos = coletar_erros()
    tratados_ids = _ids_ja_tratados()
    novos_agora = [e for e in erros_ativos if e["erro_id"] not in tratados_ids]

    tarefas_fila = db.query(
        "SELECT task_id, model, priority, status, title, created_at, started_at, finished_at "
        "FROM ai_tasks WHERE category = ? ORDER BY created_at DESC LIMIT 20",
        (CATEGORIA,),
    )
    delegacoes = listar_delegacoes(limit=40)
    ef = metricas_eficiencia()
    av = slos_agente(ef=ef, erros_aguardando=len(novos_agora))
    ctrl = metricas_controle(erros_ativos=erros_ativos, ja_tratados=tratados_ids, ef=ef, av=av)

    return {
        "estado": est,
        "slos": av["slos"],
        "nota_slos_pct": av["nota_slos_pct"],
        "resumo": {
            "erros_ativos": len(erros_ativos),
            "erros_aguardando": len(novos_agora),
            "total_ocorrencias": ef["total_ocorrencias"],
            "tratados": cont["tratado"],
            "autocuras": cont["autocura"],
            "resolvidos": cont["resolvido"],
            "ignorados": cont["ignorado"],
            "com_erro": cont["erro"],
            "chamadas_fila": len(tarefas_fila),
            "delegacoes_pendentes": ef["n2_pendentes"],
            "delegacoes_concluidas": ef["n2_concluidas"],
            "delegacoes_total": ef["n2_total"],
            "atlas_resolveu_sozinho": ef["atlas_resolveu_sozinho"],
            "ocorrencias_delegadas": ef["ocorrencias_delegadas"],
            "solucao_atlas_pct": ef["solucao_atlas_pct"],
            "delegacao_n2_pct": ef["delegacao_n2_pct"],
            "solucao_n2_pct": ef["solucao_n2_pct"],
        },
        "eficiencia": ef,
        "controle": ctrl,
        "ocorrencias": ocorrencias,
        "erros_aguardando": novos_agora[:20],
        "delegacoes": delegacoes,
        "melhorias": melhorias,
        "tarefas_fila": tarefas_fila,
        "ao_vivo": _fila_ao_vivo(),
        "passos": list(reversed((db.kv_get(KV_PASSOS) or [])[-25:])),
        "dora": sdlc_metricas.metricas_dora(),
    }


def _deve_analisar_melhorias(agora: float) -> bool:
    mel = db.kv_get(KV_MELHORIAS) or {}
    ult_ok = float(mel.get("quando") or 0.0)
    if ult_ok and (agora - ult_ok) < MELHORIAS_INTERVALO_S:
        return False
    ult_tent = float(db.kv_get(KV_MELHORIAS_TENTATIVA) or 0.0)
    return (agora - ult_tent) >= 3600.0


def start_worker(intervalo: int = INTERVALO_PADRAO) -> threading.Thread | None:
    """Liga o loop contínuo do Atlas (idempotente)."""
    global _worker
    if not ativo():
        return None
    if _worker is not None and _worker.is_alive():
        return _worker

    def _laco():
        time.sleep(15)  # dá tempo para o Gateway e a fila terminarem de subir
        while True:
            try:
                if not pausado():
                    rodar_ciclo()
                    agora = time.time()
                    if _deve_analisar_melhorias(agora):
                        db.kv_set(KV_MELHORIAS_TENTATIVA, agora)
                        analisar_melhorias()
            except Exception as e:
                log.warning("Atlas erro no ciclo: %s", e, exc_info=True)
                audit.record("atlas", "ciclo_erro", status="erro", error=str(e)[:300])
            time.sleep(max(30, int(intervalo)))

    _worker = threading.Thread(target=_laco, name="atlas-agente", daemon=True)
    _worker.start()
    return _worker
