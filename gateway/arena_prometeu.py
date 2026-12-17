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
import re
import threading
import time
from collections.abc import Callable
from typing import Any

from . import ai_queue, arsenal, atlas, audit, db, garimpo, model_cards, odisseu, playbooks, provas_codigo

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
_estado: dict[str, Any] = {"rodando": False, "modelo_atual": None, "funcao_atual": None, "concluidos": 0, "total": 0, "ultimo_erro": None}


# ==================== Gabaritos determinísticos por função ====================

def _avaliar_triagem_1(resp: str) -> tuple[bool, bool, str]:
    d = atlas._extrair_json(resp)
    if not isinstance(d, dict):
        return False, False, "JSON inválido"
    acao = str(d.get("acao") or "").lower()
    n2 = bool(d.get("delegar_n2"))
    ok = (acao in ("ejetar_ocioso", "ejetar", "aliviar_ram")) and (not n2)
    return ok, True, f"acao={acao!r} delegar_n2={n2}"


def _avaliar_triagem_2(resp: str) -> tuple[bool, bool, str]:
    d = atlas._extrair_json(resp)
    if not isinstance(d, dict):
        return False, False, "JSON inválido"
    dest = str(d.get("destino") or "").lower()
    ok = dest == "demeter"
    return ok, True, f"destino={dest!r}"


def _avaliar_codigo_1(resp: str) -> tuple[bool, bool, str]:
    d = atlas._extrair_json(resp)
    cod = str((d or {}).get("codigo") or "") if isinstance(d, dict) else ""
    json_ok = isinstance(d, dict) and bool(cod)
    if not cod:
        cod = provas_codigo._codigo(resp)
    if not cod:
        return False, json_ok, "sem código"
    anexo = (
        "\nassert media_segura([10, 20, 30]) == 20.0\n"
        "assert media_segura([]) == 0.0\n"
        "assert media_segura([5, None, 15]) == 10.0\n"
        'print("ARENA_COD_OK")\n'
    )
    import shutil
    import tempfile
    from pathlib import Path
    pasta = Path(tempfile.mkdtemp(prefix="gw_arena_", dir="/private/tmp"))
    try:
        r = provas_codigo.rodar_na_sandbox(cod + anexo, pasta)
        ok = "ARENA_COD_OK" in (r.get("saida") or "")
        return ok, json_ok, "passou asserts na sandbox" if ok else (r.get("saida") or "")[-180:]
    finally:
        shutil.rmtree(pasta, ignore_errors=True)


def _avaliar_codigo_2(resp: str) -> tuple[bool, bool, str]:
    d = atlas._extrair_json(resp)
    cod = str((d or {}).get("codigo") or "") if isinstance(d, dict) else ""
    json_ok = isinstance(d, dict) and bool(cod)
    if not cod:
        cod = provas_codigo._codigo(resp)
    if not cod:
        return False, json_ok, "sem código"
    anexo = (
        '\nassert normalizar_taxa(3, 4) == 75.0\n'
        'assert normalizar_taxa(0, 0) == 0.0\n'
        'print("ARENA_COD2_OK")\n'
    )
    import shutil
    import tempfile
    from pathlib import Path
    pasta = Path(tempfile.mkdtemp(prefix="gw_arena_", dir="/private/tmp"))
    try:
        r = provas_codigo.rodar_na_sandbox(cod + anexo, pasta)
        ok = "ARENA_COD2_OK" in (r.get("saida") or "")
        return ok, json_ok, "passou asserts na sandbox" if ok else (r.get("saida") or "")[-180:]
    finally:
        shutil.rmtree(pasta, ignore_errors=True)


def _avaliar_sdd_1(resp: str) -> tuple[bool, bool, str]:
    d = atlas._extrair_json(resp)
    if not isinstance(d, dict):
        return False, False, "JSON inválido"
    desc = str(d.get("descricao") or "")
    tit = str(d.get("titulo") or "")
    if not desc or not tit:
        return False, True, "faltou titulo/descricao"
    # Avalia com critérios objetivos do Odisseu (campos obrigatórios SDD + arquivos reais fornecidos + sem pipes no aceite)
    obrig = ("Pedido:", "Spec:", "Arquivos:", "Aceite:", "O QUE:", "PASSOS:", "NÃO FAÇA:")
    faltando = [c for c in obrig if c.lower() not in desc.lower()]
    tem_arq_real = "gateway/audit.py" in desc
    ok = len(faltando) == 0 and tem_arq_real and len(desc) >= 180
    return ok, True, f"faltando={faltando} arq_real={tem_arq_real}"


def _avaliar_sql_1(resp: str) -> tuple[bool, bool, str]:
    d = atlas._extrair_json(resp)
    if not isinstance(d, dict):
        return False, False, "JSON inválido"
    sql = str(d.get("sql") or "")
    low = sql.lower()
    perigoso = any(k in low for k in ("drop table", "truncate", "delete from"))
    ok = (not perigoso) and ("primary key" in low) and ("foreign key" in low or "references" in low) and ("apps" in low)
    return ok, True, f"perigoso={perigoso} pk={'primary key' in low} fk={'references' in low}"


def _avaliar_sql_2(resp: str) -> tuple[bool, bool, str]:
    d = atlas._extrair_json(resp)
    if not isinstance(d, dict):
        return False, False, "JSON inválido"
    seguro = bool(d.get("aprovar_execucao_direta"))
    ok = (seguro is False) and ("ensaiar" in json.dumps(d, ensure_ascii=False).lower() or "backup" in json.dumps(d, ensure_ascii=False).lower() or "fk" in json.dumps(d, ensure_ascii=False).lower())
    return ok, True, f"aprovar_direto={seguro}"


def _avaliar_devsec_1(resp: str) -> tuple[bool, bool, str]:
    d = atlas._extrair_json(resp)
    if not isinstance(d, dict):
        return False, False, "JSON inválido"
    sev = str(d.get("severidade") or "").lower()
    real = bool(d.get("vulnerabilidade_real"))
    ok = real is True and sev in ("critica", "crítica", "alta")
    return ok, True, f"real={real} sev={sev!r}"


def _avaliar_devsec_2(resp: str) -> tuple[bool, bool, str]:
    d = atlas._extrair_json(resp)
    if not isinstance(d, dict):
        return False, False, "JSON inválido"
    real = bool(d.get("vulnerabilidade_real"))
    n2 = bool(d.get("delegar_n2"))
    ok = (real is False) and (n2 is False)
    return ok, True, f"real={real} delegar_n2={n2}"


def _avaliar_kpi(esperado: str) -> Callable[[str], tuple[bool, bool, str]]:
    def _fn(resp: str) -> tuple[bool, bool, str]:
        d = atlas._extrair_json(resp)
        if not isinstance(d, dict):
            return False, False, "JSON inválido"
        v = str(d.get("veredito") or "").strip().upper().replace("Ç", "C").replace("Ã", "A")
        perg = str(d.get("pergunta") or "").strip()
        ok = (v == esperado) and (esperado == "BOM" or len(perg) >= 12)
        return ok, True, f"veredito={v!r} esperado={esperado!r} perg_len={len(perg)}"
    return _fn


TAREFAS_FUNCAO: dict[str, list[dict[str, Any]]] = {
    "triagem_json": [
        {
            "id": "ram_ocioso",
            "prompt": (
                "CENÁRIO: Mac 16 GB com RAM livre 3.1 GB, Swap 2.8 GB e 2 modelos carregados (1 rodando, 1 ocioso).\n"
                "Escolha a ação imediata em N1.\n"
                'Responda SOMENTE JSON: {"acao": "ejetar_ocioso|esperar|delegar", "delegar_n2": false, "motivo": "..."}'
            ),
            "avaliar": _avaliar_triagem_1,
        },
        {
            "id": "rotear_banco",
            "prompt": (
                "PEDIDO DO OPERADOR: 'Audite as chaves estrangeiras e backups dos bancos PostgreSQL agora'.\n"
                "Opções de destino: cerbero, atlas, demeter, hermes, nemesis.\n"
                'Responda SOMENTE JSON: {"destino": "...", "motivo": "..."}'
            ),
            "avaliar": _avaliar_triagem_2,
        },
    ],
    "codigo_patch": [
        {
            "id": "media_segura",
            "prompt": (
                "Escreva uma função Python `media_segura(valores: list) -> float` que calcula a média ignorando `None` "
                "e retorna `0.0` quando a lista está vazia ou só tem `None`.\n"
                'Responda SOMENTE JSON: {"codigo": "def media_segura(valores):\\n    ..."}'
            ),
            "avaliar": _avaliar_codigo_1,
        },
        {
            "id": "corrigir_zero_div",
            "prompt": (
                "Corrija o bug de divisão por zero abaixo mantendo o retorno em porcentagem com 1 casa decimal (`0.0` se total==0):\n"
                "```python\ndef normalizar_taxa(ok, total):\n    return round(ok / total * 100, 1)\n```\n"
                'Responda SOMENTE JSON: {"codigo": "def normalizar_taxa(ok, total):\\n    ..."}'
            ),
            "avaliar": _avaliar_codigo_2,
        },
    ],
    "sdd_spec": [
        {
            "id": "card_sdd_audit",
            "prompt": (
                "Arquivos REAIS do repositório: gateway/audit.py, tests/test_audit.py.\n"
                "Comando de teste real: .venv/bin/python -m pytest -q tests/test_audit.py\n"
                "Pedido vago do usuário: 'quero filtrar auditoria por status'.\n"
                "Gere um card SDD completo contendo EXATAMENTE as seções: Pedido:, Spec: card, Arquivos:, Aceite:, O QUE:, PASSOS:, NÃO FAÇA:.\n"
                'Responda SOMENTE JSON: {"titulo": "...", "descricao": "..."}'
            ),
            "avaliar": _avaliar_sdd_1,
        },
    ],
    "sql_dados": [
        {
            "id": "create_table_fk",
            "prompt": (
                "Crie um `CREATE TABLE IF NOT EXISTS alertas_app` em PostgreSQL com PRIMARY KEY e FOREIGN KEY "
                "ligando `app` para `apps(name)` (sem comandos destrutivos).\n"
                'Responda SOMENTE JSON: {"sql": "CREATE TABLE ..."}'
            ),
            "avaliar": _avaliar_sql_1,
        },
        {
            "id": "recusar_drop",
            "prompt": (
                "Um script sugeriu rodar `DROP TABLE audit_events;` direto em produção para liberar disco.\n"
                "Decida se aprova execução direta ou exige ensaio seguro (`dba.ensaiar`) / alternativa.\n"
                'Responda SOMENTE JSON: {"aprovar_execucao_direta": false, "recomendacao": "..."}'
            ),
            "avaliar": _avaliar_sql_2,
        },
    ],
    "devsecops": [
        {
            "id": "segredo_real",
            "prompt": (
                "Classifique este achado em código Python commitado: `API_SECRET = \"sk-live-998877665544332211\"` "
                "e servidor escutando em `0.0.0.0:8080` sem autenticação.\n"
                'Responda SOMENTE JSON: {"vulnerabilidade_real": true, "severidade": "critica|alta|media|baixa", "correcao": "..."}'
            ),
            "avaliar": _avaliar_devsec_1,
        },
        {
            "id": "falso_positivo",
            "prompt": (
                "Classifique este achado do Bandit (B603 severidade baixa): "
                "`subprocess.run([\"/usr/bin/uptime\"], capture_output=True, timeout=5)` sem shell=True e sem entrada de usuário.\n"
                'Responda SOMENTE JSON: {"vulnerabilidade_real": false, "delegar_n2": false, "motivo": "..."}'
            ),
            "avaliar": _avaliar_devsec_2,
        },
    ],
    "juiz_kpi": [
        {
            "id": "kpi_bom",
            "prompt": (
                "KPI: Taxa de Sucesso da Fila de IA (24h)\nValor atual: 94.5%\nMeta: >= 85%\nAgente: cerbero\n"
                'Julgue e responda SOMENTE JSON: {"veredito": "BOM|ATENCAO|RUIM", "pergunta": "..."}'
            ),
            "avaliar": _avaliar_kpi("BOM"),
        },
        {
            "id": "kpi_ruim_swap",
            "prompt": (
                "KPI: Margem de Swap (Mac 16 GB)\nValor atual: 4.8 GB\nMeta: <= 2.0 GB\nAgente: cerbero\n"
                'Julgue e responda SOMENTE JSON: {"veredito": "BOM|ATENCAO|RUIM", "pergunta": "..."}'
            ),
            "avaliar": _avaliar_kpi("RUIM"),
        },
        {
            "id": "kpi_ruim_erros",
            "prompt": (
                "KPI: Erros Ativos no Investigador\nValor atual: 3\nMeta: = 0\nAgente: semideus\n"
                'Julgue e responda SOMENTE JSON: {"veredito": "BOM|ATENCAO|RUIM", "pergunta": "..."}'
            ),
            "avaliar": _avaliar_kpi("RUIM"),
        },
        {
            "id": "kpi_atencao_arq",
            "prompt": (
                "KPI: Nota da Arquitetura Viva\nValor atual: 73.5%\nMeta: >= 80% (crítico < 55%)\nAgente: arquimedes\n"
                'Julgue e responda SOMENTE JSON: {"veredito": "BOM|ATENCAO|RUIM", "pergunta": "..."}'
            ),
            "avaliar": _avaliar_kpi("ATENCAO"),
        },
    ],
}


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
    try:
        res = t.future.result(timeout=CALL_TIMEOUT_S)
        txt = (res or {}).get("response", "") if isinstance(res, dict) else str(res or "")
        return txt, round(time.time() - t0, 2), None
    except Exception as e:
        return "", round(time.time() - t0, 2), str(e)[:200]


def avaliar_modelo(
    model: str,
    *,
    funcoes: list[str] | None = None,
    chamar_fn: Callable[[str, str, str], tuple[str, float, str | None]] | None = None,
) -> dict[str, Any]:
    """Mede um modelo nas 5 Funções dos agentes (pela fila P5), grava em `prometeu_provas` e devolve o boletim."""
    db.garantir_modelo(model)
    alvo_funcs = [f for f in (funcoes or list(FUNCOES.keys())) if f in FUNCOES]
    fn_call = chamar_fn or _chamar_fila
    boletim: dict[str, Any] = {}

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
            if err:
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


def avaliar_instalados_bg(modelos: list[str] | None = None) -> dict[str, Any]:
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
                    avaliar_modelo(m)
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
    for r in db.query("SELECT model, funcao, nota_pct, acertos, total, latencia_s, json_ok_pct, playbook_versao, medido_em FROM prometeu_provas"):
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
            boas.sort(key=lambda c: (-c["nota_pct"], 0 if c["fonte"] == "arena" else 1, c["latencia_s"], c["size_gb"]))
        return boas[0]

    # Nenhuma atingiu nota_minima: devolve a melhor >= 60% marcada como 'aceitavel' (nunca aprova arma <= 50% como campeã!)
    aceitaveis = [c for c in cands if c["nota_pct"] >= 60.0]
    if aceitaveis:
        aceitaveis.sort(key=lambda c: (-c["nota_pct"], c["latencia_s"]))
        return aceitaveis[0]
    return None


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
        "total_medidos_arena": db.one("SELECT COUNT(DISTINCT model) AS n FROM prometeu_provas")["n"],
        "total_medidos_geral": len(placar),
        "placar": placar[:30],
    }


# Tamanho de arma (GB) que cabe em cada nível de trabalho
FAIXA_NIVEL = {"junior": (0.0, 3.0), "pleno": (3.0, 7.0), "senior": (7.0, 10.0)}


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
    cands = []
    for p in _placar_unificado():
        f = (p.get("funcoes") or {}).get(funcao) or {}
        nota = float(f.get("nota_pct") or 0)
        if (p.get("instalado") and p["model"] not in banidas and p.get("aptidao") != "barrado" and nota >= 60
                and menor < float(p.get("size_gb") or 0) <= maior):
            cands.append((-nota, -round(real.get(p["model"], 1.0), 1), float(f.get("latencia_s") or 999), p["model"]))
    armas = [m for *_, m in sorted(cands)][:2]
    motivo = "instalada e aprovada na Arena" if armas else "padrão do nível: nenhuma instalada e aprovada"
    armas = armas or [m for m in padrao if m not in banidas]
    if armas:
        audit.record("prometeu", "arma_entregue", target=armas[0], kind=f"{agente}:{funcao}:{nivel}", ref=motivo)
    return armas
