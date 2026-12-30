"""Arena de Provas do Prometeu — testa modelos locais do Ollama por FUNÇÃO real dos agentes, 100% na Fila de IA (P5).

Por que existe:
  Os modelos locais variam muito por tarefa (uns são ótimos em JSON rápido, outros em código Python,
  outros em SQL/especificação). Em vez de adivinhar ou deixar todos falharem/delegarem para N2,
  a Arena mede cada modelo com gabaritos objetivos (sem LLM corrigindo LLM) nas 5 Funções reais
  dos 12 Guardiões, 5 Semideuses e Olimpo — usando o próprio Manual `.md` (`docs/playbooks/`)!

Funções oficiais da Arena:
  1. `triagem_json` — decisão rápida + JSON estrito (Cérbero, Hermes, Argos, Nêmesis, Olimpo, Héstia, Mnemosine)
  2. `codigo_patch` — escrever/corrigir código Python válido que passa em asserts reais (Atlas, Esteira, Semideuses)
  3. `sdd_spec`     — transformar pedido vago em card SDD que passa no validador real do Odisseu >= 80/100
  4. `sql_dados`    — SQL PostgreSQL seguro com PK/FK, sem comandos destrutivos (Deméter, Arquimedes)
  5. `devsecops`    — separar vulnerabilidade real (segredo/0.0.0.0) de falso positivo em JSON (Égide, Prometeu)

Integração:
  - Roda 100% pela Fila de IA (`category="prometeu_arena"`, `priority=5`) para nunca atrapalhar apps.
  - Integra com `garimpo.py`, `model_cards.py` e `provas_codigo.py` num único placar científico.
  - Elege o Campeão Geral e o Campeão Instalado de cada função, alimentando `prometeu.arma_para_agente()`.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from collections.abc import Callable
from concurrent.futures import TimeoutError as FutureTimeout
from pathlib import Path
from typing import Any

from . import ai_queue, arena_provas, arsenal, atlas, audit, db, garimpo, model_cards, playbooks

log = logging.getLogger("gateway.arena_prometeu")

CATEGORY = "prometeu_arena"
PRIORITY = 5  # P5: nunca atrapalha apps nem comandos do operador
CALL_TIMEOUT_S = 180

FUNCOES: dict[str, dict[str, Any]] = {
    "triagem_json": {
        "id": "triagem_json",
        "nome": "Triagem Rápida & JSON",
        "icone": "⚡",
        "playbook": "cerbero",
        "agentes": ["cerbero", "hermes", "argos", "nemesis", "olimpo", "hestia", "mnemosine"],
        "meta_latencia_s": 25.0,
        "descricao": "Decisões operacionais rápidas em JSON estrito sem estourar RAM.",
    },
    "codigo_patch": {
        "id": "codigo_patch",
        "nome": "Código & Correção Python",
        "icone": "💻",
        "playbook": "atlas",
        "agentes": ["atlas", "semideus"],
        "meta_latencia_s": 60.0,
        "descricao": "Escrever e corrigir código Python com testes verificáveis na sandbox.",
    },
    "sdd_spec": {
        "id": "sdd_spec",
        "nome": "Especificação SDD (Odisseu)",
        "icone": "🧭",
        "playbook": "odisseu",
        "agentes": ["odisseu", "semideus"],
        "meta_latencia_s": 60.0,
        "descricao": "Transformar pedido vago em card SDD completo que passa no Odisseu (>= 80/100).",
    },
    "sql_dados": {
        "id": "sql_dados",
        "nome": "SQL PostgreSQL & Dados",
        "icone": "🗄️",
        "playbook": "demeter",
        "agentes": ["demeter", "arquimedes"],
        "meta_latencia_s": 45.0,
        "descricao": "Modelagem segura (PK/FK), consultas de auditoria e zero comandos destrutivos.",
    },
    "devsecops": {
        "id": "devsecops",
        "nome": "Segurança DevSecOps",
        "icone": "🛡️",
        "playbook": "egide",
        "agentes": ["egide", "prometeu"],
        "meta_latencia_s": 45.0,
        "descricao": "Distinguir vulnerabilidade crítica/segredo real de falso positivo em JSON.",
    },
    "juiz_kpi": {
        "id": "juiz_kpi",
        "nome": "Juiz de KPI (Sócrates)",
        "icone": "🗣️",
        "playbook": "socrates",
        "agentes": ["socrates"],
        "meta_latencia_s": 12.0,
        "descricao": "LLM pequena e ultrarrápida treinada só para julgar se um KPI está BOM, ATENCAO ou RUIM e cobrar ajuste.",
    },
}

_lock = threading.Lock()
_em_prova: set[str] = set()   # um modelo por vez em cada prova: a ronda e o Sócrates pedem a mesma
_estado: dict[str, Any] = {"rodando": False, "modelo_atual": None, "funcao_atual": None, "concluidos": 0, "total": 0, "ultimo_erro": None}


# ==================== Gabaritos determinísticos por função ====================
# As provas (perguntas e correção) moram em gateway/arena_provas.py.
TAREFAS_FUNCAO: dict[str, list[dict[str, Any]]] = arena_provas.TAREFAS_FUNCAO

ESPERA_VEZ_S = 3600         # a prova é P5: pode esperar a vez por até 1 h sem que isso conte contra o modelo
ERRO_LENTO = "modelo lento"  # rodou e passou do limite: culpa do modelo
# Erros de chamada que são do modelo e contam como resposta errada. O resto (fila, SSD, reinício) deixa a prova inconclusiva.
# Sem o laço de repetição aqui, a prova era adiada e repetida sem fim: o modelo nunca fechava as 6 (23/12/2026).
ERROS_DO_MODELO = (ERRO_LENTO, "token repeat limit")


def prova_atual(funcao: str, detalhes: str | None) -> bool:
    """A nota gravada é da bateria de hoje? Nota de bateria antiga não elege ninguém (as de antes de 22/12/2026 contavam
    espera na fila como erro do modelo). Sem `detalhes` não há como julgar: vale."""
    try:
        lista = json.loads(detalhes or "[]")
        if not lista:
            return True
        ids = {str(d.get("id")) for d in lista}
    except (ValueError, TypeError, AttributeError):
        return False
    return ids == {t["id"] for t in TAREFAS_FUNCAO.get(funcao, [])}


def provas_validas() -> list[dict[str, Any]]:
    """As linhas de `prometeu_provas` medidas com a bateria de hoje. É por aqui que todos leem as notas."""
    return [r for r in db.query("SELECT model, funcao, nota_pct, acertos, total, latencia_s, json_ok_pct, playbook_versao, "
                                "detalhes, medido_em FROM prometeu_provas") if prova_atual(r["funcao"], r.get("detalhes"))]


def tem_todas_as_provas(model: str) -> bool:
    """Felipe, 22/12/2026: "não pode manter uma IA que não está 100% testada". 100% = nota válida nas 6 funções."""
    base = model.split(":latest")[0]
    return {r["funcao"] for r in provas_validas() if r["model"].split(":latest")[0] == base} >= set(FUNCOES)


def _chamar_fila(model: str, prompt: str, funcao: str) -> tuple[str, float, str | None]:
    q = ai_queue.get_queue()
    pb_ag = FUNCOES[funcao]["playbook"]
    prompt_com_md, _ = playbooks.aplicar_playbook(pb_ag, prompt, max_chars=1800)
    payload = {
        "prompt": prompt_com_md,
        "format": "json",
        "options": {"temperature": 0.0, "seed": 42, "num_ctx": 4096, "num_predict": 900},
    }
    t = q.submit(
        model_cards.GATEWAY_APP,
        kind="generate",
        model=model,
        payload=payload,
        category=CATEGORY,
        title=f"arena {funcao}: {model}",
        priority=PRIORITY,
        caller="prometeu_arena",
        acao=f"arena_{funcao}",
    )
    t0 = time.time()
    while not t.future.done():
        try:
            t.future.result(timeout=2)
        except FutureTimeout:
            if t.future.done():
                break
            inicio = t.started_at if t.status == "running" else None
            if inicio and time.time() - inicio > CALL_TIMEOUT_S:
                q.cancel(t.task_id, reason="arena: passou do tempo da prova")
                return "", float(CALL_TIMEOUT_S), f"{ERRO_LENTO}: rodou mais de {CALL_TIMEOUT_S} s"
            if not inicio and time.time() - t0 > ESPERA_VEZ_S:
                q.cancel(t.task_id, reason="arena: fila ocupada")
                return "", 0.0, f"fila ocupada: sem vez em {ESPERA_VEZ_S} s"
        except Exception:  # noqa: BLE001 — o erro é lido logo abaixo
            break
    # Tempo do modelo, sem a espera na fila
    seg = round(t.finished_at - t.started_at, 2) if t.finished_at and t.started_at else 0.0
    try:
        res = t.future.result(timeout=0)
    except Exception as e:  # noqa: BLE001
        return "", seg, (str(e) or type(e).__name__)[:200]
    if not isinstance(res, dict):
        return str(res or ""), seg, None
    if res.get("total_duration"):   # medido pelo Ollama: também sem o tempo de carregar o modelo do disco
        seg = round((res["total_duration"] - (res.get("load_duration") or 0)) / 1e9, 2)
    return res.get("response", ""), seg, None


KV_EM_PROVA = "arena_em_prova"


def provando_agora() -> set[str]:
    """Quem tem bateria rodando neste processo."""
    with _lock:
        return set(_em_prova)


def em_prova() -> set[str]:
    """Quem está fazendo a prova, mesmo com a bateria cortada por reinício ou fila cheia: ela continua de onde parou.
    É a única proteção de um modelo no SSD (Felipe, 22/12/2026)."""
    return provando_agora() | set(db.kv_get(KV_EM_PROVA) or [])


def _marcar_em_prova(model: str, sim: bool) -> None:
    with _lock:
        nomes = set(db.kv_get(KV_EM_PROVA) or []) - {model}
        db.kv_set(KV_EM_PROVA, sorted(nomes | ({model} if sim else set())))


def avaliar_modelo(
    model: str,
    *,
    funcoes: list[str] | None = None,
    chamar_fn: Callable[[str, str, str], tuple[str, float, str | None]] | None = None,
    so_faltam: bool = False,
) -> dict[str, Any]:
    """Mede um modelo nas Funções dos agentes (pela fila P5), grava em `prometeu_provas` e devolve o boletim.

    Falha que não é do modelo (fila ocupada, SSD cheio, Gateway reiniciado) deixa a função inconclusiva: não grava nota
    e a prova para ali. O Prometeu tenta de novo na próxima ronda. `so_faltam` pula a função que já tem nota de hoje:
    o Gateway reinicia muito, e recomeçar do zero faria a prova nunca acabar."""
    if so_faltam:
        feitas = {r["funcao"] for r in provas_validas() if r["model"] == model}
        funcoes = [f for f in (funcoes or FUNCOES) if f not in feitas]
        if not funcoes:
            _marcar_em_prova(model, False)
            return {"ok": True, "status": "ja_medido", "model": model, "boletim": {}}
    with _lock:
        if model in _em_prova:
            return {"ok": True, "status": "ja_em_prova", "model": model, "boletim": {}}
        _em_prova.add(model)
    try:
        _marcar_em_prova(model, True)
        r = _avaliar(model, funcoes, chamar_fn)
        if r.get("status") != "inconclusiva":      # cortada no meio segue "em prova": é a próxima a continuar
            _marcar_em_prova(model, False)
        return r
    finally:
        with _lock:
            _em_prova.discard(model)
            _estado.update(modelo_atual=None, funcao_atual=None)


def _avaliar(model: str, funcoes: list[str] | None,
             chamar_fn: Callable[[str, str, str], tuple[str, float, str | None]] | None) -> dict[str, Any]:
    db.garantir_modelo(model)
    alvo_funcs = [f for f in (funcoes or list(FUNCOES.keys())) if f in FUNCOES]
    fn_call = chamar_fn or _chamar_fila
    boletim: dict[str, Any] = {}
    if chamar_fn is None and alvo_funcs:       # prova de verdade: o Prometeu pede prioridade ao Zeus
        from . import zeus_haiku
        zeus_haiku.pedir_sem_parar("prometeu", f"faltam {len(alvo_funcs)} provas de {model}; sem elas ninguém sabe qual "
                                   "LLM usar em cada trabalho, e a esteira e os agentes escolhem no escuro")

    for fid in alvo_funcs:
        with _lock:
            _estado.update(modelo_atual=model, funcao_atual=fid)
        tarefas = TAREFAS_FUNCAO[fid]
        pb = playbooks.ler_playbook(FUNCOES[fid]["playbook"])
        acertos = 0
        json_oks = 0
        tempos: list[float] = []
        detalhes: list[dict[str, Any]] = []
        for tar in tarefas:
            resp, seg, err = fn_call(model, tar["prompt"], fid)
            tempos.append(seg)
            if err and not any(e in err for e in ERROS_DO_MODELO):
                audit.record("prometeu", "arena_inconclusiva", target=model, kind=fid, status="adiada", error=err)
                with _lock:
                    _estado["ultimo_erro"] = f"{model}: {err}"[:200]
                return {"ok": False, "status": "inconclusiva", "model": model, "boletim": boletim, "error": err}
            if err or not (resp or "").strip():
                err = err or "resposta vazia"
                detalhes.append({"id": tar["id"], "ok": False, "json_ok": False, "segundos": seg, "detalhe": f"erro: {err}"})
                continue
            ok, j_ok, det = tar["avaliar"](resp)
            acertos += int(ok)
            json_oks += int(j_ok)
            detalhes.append({"id": tar["id"], "ok": ok, "json_ok": j_ok, "segundos": seg, "detalhe": det[:180]})

        tot = len(tarefas)
        nota_pct = round(acertos / max(1, tot) * 100.0, 1)
        json_pct = round(json_oks / max(1, tot) * 100.0, 1)
        lat_med = round(sum(tempos) / max(1, len(tempos)), 2)
        now = time.time()
        db.execute(
            "INSERT OR REPLACE INTO prometeu_provas("
            "model, funcao, nota_pct, acertos, total, latencia_s, json_ok_pct, playbook_versao, detalhes, medido_em) "
            "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (model, fid, nota_pct, acertos, tot, lat_med, json_pct, pb.get("versao_hash"),
             json.dumps(detalhes, ensure_ascii=False), now),
        )
        boletim[fid] = {
            "nota_pct": nota_pct, "acertos": acertos, "total": tot,
            "latencia_s": lat_med, "json_ok_pct": json_pct, "detalhes": detalhes,
        }

    audit.record("prometeu", "arena_avaliado", target=model, kind=f"{len(boletim)} funcoes", status="ok")
    return {"ok": True, "model": model, "boletim": boletim}


def avaliar_instalados_bg(modelos: list[str] | None = None, funcoes: list[str] | None = None) -> dict[str, Any]:
    """Dispara avaliação das 5 funções nos modelos instalados em background (1 por vez, P5 na fila)."""
    with _lock:
        if _estado["rodando"]:
            return {"ok": True, "status": "ja_rodando", "estado": dict(_estado)}
        lista = modelos or [m for m in atlas._modelos_instalados_fila() if not any(k in m.lower() for k in ("embed", "whisper"))]
        if not lista:
            return {"ok": False, "error": "nenhum modelo elegível instalado no Ollama"}
        _estado.update(rodando=True, concluidos=0, total=len(lista), ultimo_erro=None)

    def _run():
        try:
            for m in lista:
                try:
                    avaliar_modelo(m, funcoes=funcoes, so_faltam=bool(funcoes))
                except Exception as e:
                    with _lock:
                        _estado["ultimo_erro"] = f"{m}: {str(e)[:160]}"
                finally:
                    with _lock:
                        _estado["concluidos"] += 1
        finally:
            with _lock:
                _estado.update(rodando=False, modelo_atual=None, funcao_atual=None)

    threading.Thread(target=_run, name="prometeu-arena", daemon=True).start()
    return {"ok": True, "status": "iniciado", "modelos": lista}


def _placar_unificado(instalados: list[str] | None = None) -> list[dict[str, Any]]:
    """Combina `prometeu_provas` + `provas_codigo` + `model_cards` + `garimpo` num placar único por modelo."""
    inst_set = set(instalados if instalados is not None else atlas._modelos_instalados_fila())
    por_m: dict[str, dict[str, Any]] = {}

    def _get(m: str) -> dict[str, Any]:
        if m not in por_m:
            por_m[m] = {
                "model": m,
                "instalado": m in inst_set if inst_set else None,  # lista vazia = não sabemos
                "size_gb": None,
                "aptidao": None,
                "json_card_pct": None,
                "p95_s": None,
                "provas_codigo_pct": None,
                "provas_codigo_s": None,
                "funcoes": {},
                "nota_media_pct": None,
            }
        return por_m[m]

    for r in db.query("SELECT model, card, aptidao FROM model_cards"):
        it = _get(r["model"])
        it["aptidao"] = r.get("aptidao")
        try:
            c = json.loads(r["card"])
            it["size_gb"] = c.get("size_gb_installed")
            if c.get("json_ok_rate") is not None:
                it["json_card_pct"] = round(float(c["json_ok_rate"]) * 100, 1)
            it["p95_s"] = c.get("latency_p95_s")
        except Exception:
            pass

    for r in db.query("SELECT model, tamanho_gb FROM garimpo WHERE tamanho_gb IS NOT NULL"):
        if r["model"] in por_m and por_m[r["model"]]["size_gb"] is None:
            por_m[r["model"]]["size_gb"] = r["tamanho_gb"]

    for r in db.query("SELECT model, resultado FROM provas_codigo"):
        it = _get(r["model"])
        try:
            d = json.loads(r["resultado"])
            ns = d.get("notas") or {}
            if ns:
                it["provas_codigo_pct"] = round(sum(ns.values()) / len(ns) * 100.0, 1)
                it["provas_codigo_s"] = d.get("segundos")
                # Preenche estimativa inicial de codigo_patch / triagem_json se ainda não passou na Arena nova
                it["funcoes"].setdefault("codigo_patch", {"nota_pct": round(((ns.get("funcao", 0) + ns.get("corrigir", 0)) / 2) * 100, 1), "latencia_s": round(float(d.get("segundos") or 0) / 6, 1), "fonte": "provas_codigo"})
                if "json_plano" in ns:
                    it["funcoes"].setdefault("triagem_json", {"nota_pct": round(float(ns.get("json_plano") or 0) * 100, 1), "latencia_s": round(float(d.get("segundos") or 0) / 6, 1), "fonte": "provas_codigo"})
        except Exception:
            pass

    # Provas oficiais da Arena têm precedência total sobre estimativas de provas_codigo
    for r in provas_validas():
        it = _get(r["model"])
        it["funcoes"][r["funcao"]] = {
            "nota_pct": float(r["nota_pct"]),
            "acertos": int(r["acertos"]),
            "total": int(r["total"]),
            "latencia_s": float(r["latencia_s"]),
            "json_ok_pct": float(r["json_ok_pct"]),
            "playbook_versao": r.get("playbook_versao"),
            "medido_em": r.get("medido_em"),
            "fonte": "arena",
        }

    for it in por_m.values():
        it["arma"] = arsenal.descrever_arma(it["model"])
        boa: list[str] = []
        fraca: list[str] = []
        ags_rec: list[str] = []
        for fid, fmeta in FUNCOES.items():
            fv = it["funcoes"].get(fid)
            if not fv:
                continue
            nota = float(fv.get("nota_pct") or 0)
            rot = f"{fmeta['icone']} {fmeta['nome'].split(' ')[0]} ({nota:.0f}%)"
            if nota >= 80.0:
                boa.append(rot)
                for ag in fmeta.get("agentes") or []:
                    if ag not in ags_rec:
                        ags_rec.append(ag)
            elif nota < 60.0:
                fraca.append(rot)
        it["boa_em"] = boa
        it["fraca_em"] = fraca
        it["recomendada_para"] = ags_rec
        notas_f = [v["nota_pct"] for v in it["funcoes"].values()]
        if notas_f:
            it["nota_media_pct"] = round(sum(notas_f) / len(notas_f), 1)
        elif it["provas_codigo_pct"] is not None:
            it["nota_media_pct"] = it["provas_codigo_pct"]

    lista = [x for x in por_m.values() if x["nota_media_pct"] is not None or x["instalado"]]
    lista.sort(key=lambda x: (-(x["nota_media_pct"] or -1), x["p95_s"] or x["provas_codigo_s"] or 9999))
    return lista


def campeoes_por_funcao(*, instalados: list[str] | None = None) -> dict[str, dict[str, Any]]:
    """Elege o Campeão Geral (melhor de todo o histórico do Ollama) e o Campeão Instalado para cada uma das 5 funções."""
    placar = _placar_unificado(instalados=instalados)
    campeoes: dict[str, dict[str, Any]] = {}
    for fid, meta in FUNCOES.items():
        cands = []
        for item in placar:
            f = item["funcoes"].get(fid)
            if not f:
                continue
            if item.get("aptidao") == "barrado":
                continue
            cands.append({
                "model": item["model"],
                "instalado": item["instalado"],
                "size_gb": item["size_gb"],
                "nota_pct": f["nota_pct"],
                "latencia_s": f.get("latencia_s") or 999.0,
                "fonte": f.get("fonte", "arena"),
            })
        # Prioriza fonte 'arena' quando empate, maior nota_pct, menor latência
        cands.sort(key=lambda c: (-c["nota_pct"], 0 if c["fonte"] == "arena" else 1, c["latencia_s"], c["model"]))
        geral = cands[0] if cands else None
        inst = next((c for c in cands if c["instalado"]), None)
        campeoes[fid] = {
            **meta,
            "campeao_geral": geral,
            "campeao_instalado": inst,
            "candidatos_medidos": len(cands),
            "top3": cands[:3],
        }
    return campeoes


def vale_manter_por_funcao(model: str) -> str | None:
    """Usado pelo Garimpo: mantém o modelo se ele for o Campeão Geral em alguma das 5 Funções dos agentes."""
    camps = campeoes_por_funcao()
    for fid, info in camps.items():
        cg = info.get("campeao_geral")
        if cg and cg["model"] == model and cg["nota_pct"] >= 60.0 and cg["fonte"] == "arena":
            return f"campeão {fid} ({cg['nota_pct']}% · {cg['latencia_s']}s)"
    return None


NOTA_MINIMA_ARMA_BOA = 75.0
FUNCOES_LEVES = frozenset({"juiz_kpi", "triagem_json"})


def melhor_modelo_para_funcao(
    funcao: str,
    *,
    instalados: list[str] | None = None,
    excluir: set[str] | None = None,
    nota_minima: float = NOTA_MINIMA_ARMA_BOA,
) -> dict[str, Any] | None:
    """Retorna a melhor arma INSTALADA e comprovada para a função (exigindo nota >= 75% para ser 'boa').

    Em funções leves (`juiz_kpi`, `triagem_json`), prefere armas leves (<= 5 GB) quando já atingem nota boa (>= 75%),
    evitando carregar modelos 14B de 9 GB para tarefas rápidas num Mac de 16 GB.
    """
    ex = excluir or set()
    placar = _placar_unificado(instalados=instalados)
    cands: list[dict[str, Any]] = []
    for item in placar:
        if not item.get("instalado") or item["model"] in ex or item.get("aptidao") == "barrado":
            continue
        f = (item.get("funcoes") or {}).get(funcao)
        if not f:
            continue
        nota = float(f.get("nota_pct") or 0.0)
        sz = float(item.get("size_gb") or 9.0)
        lat = float(f.get("latencia_s") or 999.0)
        cands.append({
            "model": item["model"],
            "instalado": True,
            "size_gb": sz,
            "nota_pct": nota,
            "latencia_s": lat,
            "fonte": f.get("fonte", "arena"),
            "qualidade": "boa" if nota >= NOTA_MINIMA_ARMA_BOA else ("aceitavel" if nota >= 60.0 else "fraca"),
        })
    if not cands:
        return None

    boas = [c for c in cands if c["nota_pct"] >= nota_minima]
    if boas:
        if funcao in FUNCOES_LEVES:
            boas.sort(key=lambda c: (0 if c["size_gb"] <= 5.0 else 1, -c["nota_pct"], 0 if c["fonte"] == "arena" else 1, c["latencia_s"]))
        else:
            topo = max(c["nota_pct"] for c in boas)
            boas.sort(key=lambda c: (0 if (c["nota_pct"] >= topo - 5.0 and c["size_gb"] <= 5.5) else 1, -c["nota_pct"], 0 if c["fonte"] == "arena" else 1, c["latencia_s"], c["size_gb"]))
        return boas[0]

    # Nenhuma atingiu nota_minima: devolve a melhor >= 60% marcada como 'aceitavel' (nunca aprova arma <= 50% como campeã!)
    aceitaveis = [c for c in cands if c["nota_pct"] >= 60.0]
    if aceitaveis:
        topo_a = max(c["nota_pct"] for c in aceitaveis)
        aceitaveis.sort(key=lambda c: (0 if (c["nota_pct"] >= topo_a - 5.0 and c["size_gb"] <= 5.5) else 1, -c["nota_pct"], c["latencia_s"], c["size_gb"]))
        return aceitaveis[0]
    return None


def _com_situacao(placar: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Cada LLM com a situação do teste dela, para a tela dizer por que uma nota falta."""
    rodando = provando_agora()
    fila = {r["model"] for r in db.query("SELECT model FROM garimpo WHERE status IN ('novo','baixando','baixado')")}
    for p in placar:
        n = sum(1 for f in p["funcoes"].values() if f.get("fonte") == "arena")
        p["provas_feitas"] = n
        p["situacao"] = ("testando" if p["model"] in rodando else "testada" if n >= len(FUNCOES)
                         else "reprovada" if p.get("aptidao") == "barrado"
                         else "espera" if p.get("instalado") or p["model"] in fila else "sem_teste")
    return placar


def _andamento() -> dict[str, Any]:
    """Quantas LLMs que cabem no Mac já têm as provas de hoje, qual está em prova e o que segura as outras."""
    por: dict[str, int] = {}
    for r in provas_validas():
        por[r["model"]] = por.get(r["model"], 0) + 1
    nunca = [r["model"] for r in db.query("SELECT model FROM garimpo WHERE status IN ('novo','baixando','baixado','erro') "
                                          "ORDER BY prioridade, model")]
    cabem = db.one("SELECT COUNT(*) AS n FROM garimpo WHERE status != 'grande_demais'")["n"]
    segura = None
    try:
        from . import disco, resultado
        segura = resultado.bloqueado("baixar_arma_nova")
        menor = db.one("SELECT MIN(tamanho_gb) AS gb FROM garimpo WHERE status IN ('novo','erro')")["gb"]
        livre = disco.livre_gb()
        if not segura and menor and livre < garimpo.precisa_gb(menor):
            segura = f"SSD com {livre:.0f} GB livres; a menor LLM que falta pede {garimpo.precisa_gb(menor):.0f} GB"
    except Exception as e:  # noqa: BLE001 — a tela não cai por causa do motivo
        log.warning("arena: sem o motivo da espera: %s", e)
    return {"cabem": int(cabem or 0), "completas": sum(1 for n in por.values() if n >= len(FUNCOES)),
            "em_prova": sorted(provando_agora()), "nunca_testadas": nunca, "segura_download": segura}


def resumo_arena(*, instalados: list[str] | None = None) -> dict[str, Any]:
    """Snapshot completo da Arena de Provas + Garimpo do Ollama para a aba 🔥 Prometeu."""
    placar = _placar_unificado(instalados=instalados)
    camps = campeoes_por_funcao(instalados=instalados)
    gar = garimpo.resumo()
    with _lock:
        est = dict(_estado)
    return {
        "timestamp": time.time(),
        "estado_arena": est,
        "garimpo": gar,
        "campeoes": camps,
        "total_medidos_arena": len({r["model"] for r in provas_validas()}),
        "total_medidos_geral": len(placar),
        "placar": _com_situacao(placar),
        "testes": _andamento(),
        "habilidades": painel_habilidades(),
        "cronica": cronica(),
        "mundo": mundo(),
    }


# Tamanho de arma (GB) que cabe em cada nível de trabalho
FAIXA_NIVEL = {"junior": (0.0, 3.0), "pleno": (3.0, 7.0), "senior": (7.0, 10.0)}


MIN_TENTATIVAS = 5
ENTREGA_BOA = 0.25          # com este acerto real, o modelo grande atende também o pleno
PESO_SEM_HISTORICO = 0.3     # nota 100 de quem nunca tentou vale como 30% de acerto real: não passa quem entrega


_ROSTOS = Path(__file__).with_name("static") / "olimpo" / "rosto"
_QUEM_E = {"perseu": "investigador", "asclepio": "cura", "sdlc": "atlas", "videos": "falador", "general": "gateway"}


def _arma(modelo: str) -> dict[str, str]:
    """Cada modelo é uma arma (arsenal): o Prometeu a testa, os deuses e agentes a empunham."""
    a = arsenal.descrever_arma(modelo)
    return {"nome": a["nome"], "icone": a["icone"]}


def _quem_empunha(*candidatos: str) -> str:
    for c in candidatos:
        c = str(c or "").strip().lower()
        c = _QUEM_E.get(c, c)
        if c and c != "admin" and (_ROSTOS / f"{c}.jpg").is_file():
            return c
    return "gateway"


def cronica(limite: int = 16) -> list[dict[str, Any]]:
    """O que aconteceu na arena, do mais antigo ao mais novo, para a animação do painel: provas, modelos que
    chegaram, saíram ou foram banidos, e a prova que está rodando agora."""
    eventos: list[dict[str, Any]] = []
    for r in provas_validas():
        try:
            golpes = [{"pede": arena_provas.PEDIDOS.get(str(d.get("id")), str(d.get("id"))), "ok": bool(d.get("ok"))}
                      for d in json.loads(r.get("detalhes") or "[]")]
        except (ValueError, TypeError, AttributeError):
            continue
        if golpes and r.get("medido_em"):
            eventos.append({"tipo": "luta", "t": float(r["medido_em"]), "modelo": r["model"], "funcao": r["funcao"],
                            "golpes": golpes})
    for a in db.query("SELECT ts, action, target FROM audit_events WHERE action IN ('model_pulled','model_deleted') "
                      "AND status='ok' AND ts>? ORDER BY ts DESC LIMIT 60", (time.time() - 86400,)):
        eventos.append({"tipo": "nasce" if a["action"] == "model_pulled" else "hades", "t": float(a["ts"]),
                        "modelo": a["target"]})
    for b in db.query("SELECT model, banido_em, motivo FROM tartaro_modelos WHERE status='banido' AND banido_em>?",
                      (time.time() - 86400,)):
        eventos.append({"tipo": "tartaro", "t": float(b["banido_em"]), "modelo": b["model"],
                        "motivo": str(b.get("motivo") or "")[:90]})
    unicos: list[dict[str, Any]] = []
    vistos: set[tuple] = set()
    for e in sorted(eventos, key=lambda e: -e["t"]):          # o mesmo fato repetido vale só o mais novo
        chave = (e["tipo"], e["modelo"], e.get("funcao"))
        if chave not in vistos:
            vistos.add(chave)
            unicos.append(e)
    # os combates são a história; chegadas e saídas ficam com no máximo um quarto, e o que sobrar de vaga volta a elas
    lutas = [e for e in unicos if e["tipo"] == "luta"]
    outros = [e for e in unicos if e["tipo"] != "luta"]
    lutas = lutas[:limite - min(len(outros), limite // 4)]
    saida = sorted(lutas + outros[:limite - len(lutas)], key=lambda e: e["t"])
    for t in db.query("SELECT model, title, started_at FROM ai_tasks WHERE category='prometeu_arena' "
                      "AND status='running' LIMIT 1"):
        funcao = next((f for f in FUNCOES if f in str(t.get("title") or "")), "codigo_patch")
        saida.append({"tipo": "agora", "t": float(t.get("started_at") or time.time()), "modelo": t["model"],
                      "funcao": funcao})
    for e in saida:
        e["arma"] = _arma(e["modelo"])
    return saida


def mundo() -> dict[str, Any]:
    """Onde está cada modelo agora, para o mundo vivo da arena: arena (em prova), campanha (atendendo a fila),
    portão (pedido esperando), Tártaro (banido), Hades (saiu do disco) ou acampamento (parado no disco)."""
    from . import tartaro
    nuvem = ("nvidia/", "claude/", "api/")
    pula = lambda m: not m or m.startswith(nuvem) or any(k in m.lower() for k in ("embed", "whisper"))
    herois: dict[str, dict[str, Any]] = {}

    def por(modelo: str, lugar: str) -> None:
        if not pula(modelo):
            herois.setdefault(modelo, {"modelo": modelo, "lugar": lugar, "na_fila": 0})

    abertas = db.query("SELECT t.model, t.category, t.title, t.status, t.started_at, t.app, i.meta FROM ai_tasks t "
                       "LEFT JOIN ai_task_io i ON i.task_id=t.task_id WHERE t.status IN ('running','queued')")
    empunha: dict[str, str] = {}
    for t in abertas:                               # quem chamou é quem segura a arma (ou espera por ela)
        if t["category"] != "prometeu_arena":
            try:
                quem = (json.loads(t.get("meta") or "{}") or {}).get("caller")
            except (ValueError, TypeError, AttributeError):
                quem = ""
            empunha.setdefault(t["model"], _quem_empunha(quem, t["category"], t["app"]))
    luta = None
    for t in abertas:
        if t["status"] == "running" and t["category"] == "prometeu_arena" and not luta:
            funcao = next((f for f in FUNCOES if f in str(t.get("title") or "")), "codigo_patch")
            total = len(arena_provas.TAREFAS_FUNCAO[funcao])
            desde = float(t.get("started_at") or time.time()) - 1800
            feitos = db.one("SELECT COUNT(*) AS n FROM ai_tasks WHERE model=? AND title=? AND status<>'running' "
                            "AND status<>'queued' AND created_at>?", (t["model"], t["title"], desde))
            luta = {"modelo": t["model"], "funcao": funcao, "golpes": int((feitos or {}).get("n") or 0) % total,
                    "total": total}
            por(t["model"], "arena")
    for t in abertas:
        if t["status"] == "running" and t["category"] != "prometeu_arena":
            por(t["model"], "campanha")
    banidos = {m["model"] for m in tartaro.modelos_no_tartaro()}
    for m in banidos:
        por(m, "tartaro")
    for t in abertas:
        if t["status"] == "queued":
            por(t["model"], "portao")
            if t["model"] in herois:
                herois[t["model"]]["na_fila"] += 1
    instalados = atlas._modelos_instalados_fila()
    for m in instalados:
        por(m, "acampamento")
    mortos = 0
    for a in db.query("SELECT target FROM audit_events WHERE action='model_deleted' AND status='ok' AND ts>? "
                      "ORDER BY ts DESC LIMIT 60", (time.time() - 86400,)):
        if mortos < 6 and a["target"] not in herois and not pula(a["target"]):
            por(a["target"], "hades")
            mortos += 1
    notas = painel_habilidades()["placar"]
    for h in herois.values():
        h["instalado"] = h["modelo"] in instalados
        h["arma"] = _arma(h["modelo"])
        h["empunha"] = empunha.get(h["modelo"], "") if h["lugar"] in ("campanha", "portao") else ""
        por_funcao: dict[str, list[int]] = {}
        for grupo, v in (notas.get(h["modelo"]) or {}).items():
            f = "codigo_patch" if grupo in arena_provas.HABILIDADES else grupo
            s = por_funcao.setdefault(f, [0, 0])
            s[0] += v["acertos"]
            s[1] += v["total"]
        h["notas"] = [{"funcao": arena_provas.NOMES_FUNCOES.get(f, f), "acertos": a, "total": t}
                      for f, (a, t) in sorted(por_funcao.items())]
    return {"herois": list(herois.values()), "luta": luta}


def painel_habilidades() -> dict[str, Any]:
    """Prova item a item, das 6 funções, para a tela do Prometeu; o código vem aberto por habilidade."""
    nomes = arena_provas.NOMES_FUNCOES
    grupos: list[tuple[str, str, str, list[str]]] = []          # (id, nome, função, itens)
    for f in FUNCOES:
        if f == "codigo_patch":
            grupos += [(h, f"{nomes[f]} · {arena_provas.MODALIDADES[h]}", f, list(ids))
                       for h, ids in arena_provas.HABILIDADES.items()]
        else:
            grupos.append((f, nomes[f], f, [t["id"] for t in arena_provas.TAREFAS_FUNCAO[f]]))
    placar: dict[str, dict[str, Any]] = {}
    for r in provas_validas():
        try:
            ok = {str(d.get("id")): bool(d.get("ok")) for d in json.loads(r.get("detalhes") or "[]")}
        except (ValueError, TypeError, AttributeError):
            continue
        for gid, _, f, ids in grupos:
            if f == r["funcao"] and all(i in ok for i in ids):
                placar.setdefault(r["model"], {})[gid] = {
                    "acertos": sum(ok[i] for i in ids), "total": len(ids), "itens": [{"id": i, "ok": ok[i]} for i in ids]}
    return {"modalidades": [{"id": gid, "nome": nome, "funcao": f,
                             "itens": [{"id": i, "pede": arena_provas.PEDIDOS.get(i, i)} for i in ids]}
                            for gid, nome, f, ids in grupos],
            "placar": placar, "instalados": atlas._modelos_instalados_fila()}


def placar_habilidades() -> dict[str, dict[str, dict[str, int]]]:
    """modelo -> habilidade -> {acertos, total}, das provas de código válidas. É o que o Odisseu consulta."""
    saida: dict[str, dict[str, dict[str, int]]] = {}
    for r in provas_validas():
        if r["funcao"] != "codigo_patch":
            continue
        try:
            ok = {str(d.get("id")): bool(d.get("ok")) for d in json.loads(r.get("detalhes") or "[]")}
        except (ValueError, TypeError, AttributeError):
            continue
        saida[r["model"]] = {h: {"acertos": sum(ok.get(i, False) for i in ids), "total": len(ids),
                                 "itens": [{"id": i, "ok": ok[i]} for i in ids]}
                             for h, ids in arena_provas.HABILIDADES.items() if all(i in ok for i in ids)}
    return saida


def sem_nota_de_codigo() -> list[str]:
    """Modelos instalados que escrevem código e ainda não têm nota na prova de hoje."""
    feitos = {r["model"].split(":latest")[0] for r in provas_validas() if r["funcao"] == "codigo_patch"}
    acerto = acerto_na_esteira()
    faltam = [m for m in atlas._modelos_instalados_fila()
              if not any(k in m.lower() for k in ("embed", "whisper", "vl")) and m.split(":latest")[0] not in feitos]
    return sorted(faltam, key=lambda m: -acerto.get(m, 0))   # quem a esteira já usa é provado primeiro


CATEGORIAS_DE_PROVA = ("prometeu", "prometeu_arena", "prova_codigo", "ficha_tecnica")   # é o próprio teste
CATEGORIAS_DE_CODIGO = ("sdlc", "hercules")
PROVA_DE_NOVO_S = 300.0
_prova_pedida: dict[str, float] = {}


def falta_prova(model: str, category: str) -> list[str]:
    """Funções que o modelo ainda precisa provar para atender este pedido; vazio = pode atender.

    Pedido de código exige a nota de código; os demais, ao menos uma nota."""
    if model.startswith(("api/", "nvidia/", "claude/", "agy/")):          # nuvem: não há prova local a esperar
        return []
    if category in CATEGORIAS_DE_PROVA or "embed" in model.lower() or "whisper" in model.lower():
        return []
    base = model.split(":latest")[0]
    feitas = {r["funcao"] for r in provas_validas() if r["model"].split(":latest")[0] == base}
    if category in CATEGORIAS_DE_CODIGO:
        return [] if "codigo_patch" in feitas else ["codigo_patch"]
    return [] if feitas else list(FUNCOES)


def provar_ja(model: str, funcoes: list[str]) -> None:
    """Alguém está esperando este modelo: pede a prova dele (de tempos em tempos, se outra estiver rodando)."""
    agora = time.time()
    if agora - _prova_pedida.get(model, 0.0) >= PROVA_DE_NOVO_S:
        _prova_pedida[model] = agora
        avaliar_instalados_bg([model], funcoes=funcoes)


def acerto_na_esteira(dias: int = 7) -> dict[str, float]:
    """Fração das tentativas da esteira em que o código do modelo passou no teste. Só com amostra mínima."""
    n: dict[str, list[int]] = {}
    try:        # a tabela é da esteira: em banco novo ela ainda não existe
        linhas = db.query("SELECT dados FROM sdlc_historico WHERE tipo='tentativa' AND quando>=?",
                          (time.time() - dias * 86400,))
    except Exception:  # noqa: BLE001
        return {}
    for r in linhas:
        try:
            d = json.loads(r["dados"])
        except (ValueError, TypeError):
            continue
        x = n.setdefault(str(d.get("modelo") or ""), [0, 0])
        x[0] += 1
        x[1] += bool(d.get("ok"))
    return {m: ok / total for m, (total, ok) in n.items() if total >= MIN_TENTATIVAS}


def armas_por_nivel(nivel: str, padrao: tuple[str, ...] | list[str] = (), *, funcao: str = "codigo_patch",
                    agente: str = "atlas") -> list[str]:
    """O agente diz o que precisa (função e nível) e recebe até 2 armas, a melhor primeiro: instalada, aprovada na
    Arena (>= 60%) e fora do Tártaro. Sem nenhuma assim, vale o `padrao` de quem pediu, também sem as banidas."""
    from . import tartaro
    banidas = {m["model"] for m in tartaro.modelos_no_tartaro()}
    menor, maior = FAIXA_NIVEL[nivel]
    # empate na nota: vale o trabalho real dos últimos 7 dias (o phi4 empata na Arena e falhava 3 em 4 na esteira)
    real = {r["model"]: float(r["taxa"] or 0) for r in db.query(
        "SELECT model, AVG(CASE WHEN status='completed' THEN 1.0 ELSE 0.0 END) AS taxa FROM ai_tasks "
        "WHERE status IN ('completed','failed') AND finished_at >= ? GROUP BY model", (time.time() - 7 * 86400,))}
    esteira = acerto_na_esteira()      # o que de fato passou no teste pesa mais que a nota da prova
    cands = []
    for p in _placar_unificado():
        f = (p.get("funcoes") or {}).get(funcao) or {}
        nota = float(f.get("nota_pct") or 0)
        if (p.get("instalado") and p["model"] not in banidas and p.get("aptidao") != "barrado" and nota >= 60
                and (menor < float(p.get("size_gb") or 0) <= maior or
                     (nivel == "pleno" and esteira.get(p["model"], 0) >= ENTREGA_BOA
                      and maior < float(p.get("size_gb") or 0) <= FAIXA_NIVEL["senior"][1]))):
            cands.append((-round(esteira.get(p["model"], nota / 100 * PESO_SEM_HISTORICO), 2), -nota, -round(real.get(p["model"], 1.0), 1),
                          float(f.get("latencia_s") or 999), p["model"]))
    armas = [m for *_, m in sorted(cands)][:2]
    motivo = "instalada e aprovada na Arena" if armas else "padrão do nível: nenhuma instalada e aprovada"
    armas = armas or [m for m in padrao if m not in banidas]
    if armas:
        audit.record("prometeu", "arma_entregue", target=armas[0], kind=f"{agente}:{funcao}:{nivel}", ref=motivo)
    return armas
