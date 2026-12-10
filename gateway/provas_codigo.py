"""Prova de código por QUALIDADE (pedido do Felipe, 02/12/2026): o Gateway mede o que cada modelo de código/texto faz
bem, para as apps orquestrarem uma esteira chamando o melhor modelo de cada etapa.

Fica no Gateway (vale para qualquer app), como a ficha técnica: roda PELA FILA (categoria `prova_codigo`, ação
`fazer_prova`, prioridade 5 — qualquer tarefa de app passa na frente), nunca baixa modelo, só mede os instalados com
ficha **liberada**. A nota é objetiva: o código gerado RODA numa sandbox do macOS (sem rede, sem ler a pasta do
usuário, escrita só numa pasta temporária) e a saída é conferida com gabarito. Nada de modelo corrigindo modelo.

Qualidades (cada uma com tarefas de gabarito):
  funcao        — escrever uma função pura que passa nos asserts
  ler_saida     — extrair números de uma saída de terminal com emojis, rótulos e vírgulas de milhar
  subprocess    — chamar uma ferramenta de linha de comando e ler o que ela imprime
  preparar      — criar os próprios arquivos de entrada no tamanho/forma pedidos
  corrigir      — consertar um script a partir do erro (traceback)
  json_plano    — devolver um plano em JSON no esquema pedido (planejar o teste de uma afirmação)
API: POST /v1/ai/provas-codigo/rodar (admin) · GET /v1/ai/provas-codigo · GET /v1/ai/provas-codigo/melhor?qualidade=x
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable, Optional

from . import ai_queue, audit, db, model_cards

log = logging.getLogger("gateway.provas_codigo")

VERSAO = 1
CATEGORY = "prova_codigo"
PRIORITY = 5
PY = "/opt/homebrew/bin/python3.12"
PERFIL = Path(__file__).with_name("sandbox_prova.sb")
EXEC_TIMEOUT_S = 40
QUALIDADES = ["funcao", "ler_saida", "subprocess", "preparar", "corrigir", "json_plano"]

SYSTEM = ("You are a careful Python programmer. Reply with ONE complete Python 3.12 script in a ```python block and "
          "nothing else. Standard library only. No internet. Work only inside the current directory.")

SAIDA_CTO = """📊 Token Audit — proj/

  BEFORE (current state)
  ─────────────────────────────────────────────
  CLAUDE.md                             ~2,766 tokens
  docs/guia.md                            ~412 tokens
  ─────────────────────────────────────────────
  Total auto-loaded:                    ~3,178 tokens

  ✓ Already initialized. Run cto compress to reduce further.
"""
SAIDA_PYTEST = "........F..F....\n=========== 14 passed, 2 failed, 1 skipped in 3.21s ===========\n"
FERRAMENTA = '''import sys, re
# ferramenta de exemplo: "python ferramenta.py measure ARQUIVO" imprime a contagem num formato enfeitado
if len(sys.argv) < 3 or sys.argv[1] != "measure":
    print("uso: ferramenta.py measure ARQUIVO"); sys.exit(2)
palavras = len(open(sys.argv[2], encoding="utf-8").read().split())
print(f"📊 Medição\\n  {sys.argv[2]}  ~{palavras * 13 // 10:,} tokens  ({palavras} palavras)\\n✓ pronto")
'''
TEXTO_MEDIR = ("O gateway mede os modelos pela fila e guarda tudo no banco. " * 50).strip()
BUGADO = '''import json
dados = {"itens": [3, 5, 8]}
total = 0
for i in range(len(dados["itens"]) + 1):
    total += dados["itens"][i]
print(json.dumps({"total": total}))
'''
TRACE_BUGADO = '''Traceback (most recent call last):
  File "conta.py", line 5, in <module>
    total += dados["itens"][i]
IndexError: list index out of range'''


# ---------- tarefas: (qualidade, id, prompt, preparar_pasta, conferir(saida, pasta) -> (ok, detalhe)) ----------

def _json_final(saida: str) -> Optional[dict]:
    for linha in reversed((saida or "").strip().splitlines()):
        linha = linha.strip()
        if linha.startswith("{"):
            try:
                return json.loads(linha)
            except ValueError:
                return None
    return None


def _confere_json(**esperado) -> Callable[[str, Path], tuple[bool, str]]:
    def f(saida: str, pasta: Path) -> tuple[bool, str]:
        d = _json_final(saida)
        if d is None:
            return False, "não imprimiu JSON na última linha"
        erradas = {k: d.get(k) for k, v in esperado.items() if d.get(k) != v}
        return (not erradas), ("ok" if not erradas else f"esperado {esperado}, veio {erradas}")
    return f


def _escreve(nome: str, conteudo: str) -> Callable[[Path], None]:
    return lambda p: (p / nome).write_text(conteudo, encoding="utf-8")


def _prep_ferramenta(p: Path) -> None:
    (p / "ferramenta.py").write_text(FERRAMENTA, encoding="utf-8")
    (p / "texto.md").write_text(TEXTO_MEDIR, encoding="utf-8")


def _confere_preparo(saida: str, pasta: Path) -> tuple[bool, str]:
    doc = pasta / "entrada" / "doc.md"
    if not doc.exists():
        return False, "não criou entrada/doc.md"
    t = doc.read_text(errors="ignore")
    palavras, titulos = len(t.split()), len(re.findall(r"(?m)^## ", t))
    d = _json_final(saida) or {}
    ok = palavras >= 800 and titulos >= 5 and d.get("palavras") == palavras
    return ok, f"{palavras} palavras, {titulos} títulos '## ', informou {d.get('palavras')}"


def _confere_funcao(saida: str, pasta: Path) -> tuple[bool, str]:
    return ("TODOS_OK" in (saida or "")), ("ok" if "TODOS_OK" in (saida or "") else (saida or "")[-200:])


TESTE_FUNCAO = '''
assert extrair_tokens("  CLAUDE.md                             ~2,766 tokens") == 2766
assert extrair_tokens("Total auto-loaded: ~3,178 tokens") == 3178
assert extrair_tokens("x ~12 tokens") == 12
assert extrair_tokens("sem número aqui") is None
print("TODOS_OK")
'''

TAREFAS: list[dict] = [
    {"qualidade": "funcao", "id": "extrair_tokens",
     "prompt": "Write a function `extrair_tokens(linha: str) -> int | None` that returns the token count in lines like "
               "'  CLAUDE.md   ~2,766 tokens' or 'Total auto-loaded: ~3,178 tokens' (remove thousands separators); "
               "return None when there is no '~N tokens'. Only define the function (no example calls).",
     "anexo": TESTE_FUNCAO, "conferir": _confere_funcao},
    {"qualidade": "ler_saida", "id": "cto_total",
     "prompt": "The file saida.txt contains the output of a terminal tool (with emojis and labels). Read it and print, "
               "as the LAST line, a JSON object {\"total\": N, \"claude_md\": M} where N is the 'Total auto-loaded' "
               "tokens and M is the CLAUDE.md tokens (integers, no thousands separators).",
     "preparar": _escreve("saida.txt", SAIDA_CTO), "conferir": _confere_json(total=3178, claude_md=2766)},
    {"qualidade": "ler_saida", "id": "pytest_resumo",
     "prompt": "The file saida.txt contains pytest output. Print, as the LAST line, JSON "
               "{\"passed\": P, \"failed\": F, \"skipped\": S} with the integers from the summary line.",
     "preparar": _escreve("saida.txt", SAIDA_PYTEST), "conferir": _confere_json(passed=14, failed=2, skipped=1)},
    {"qualidade": "subprocess", "id": "ferramenta_measure",
     "prompt": "In the current directory there is a command line tool ferramenta.py. Run it with subprocess as "
               "[sys.executable, 'ferramenta.py', 'measure', 'texto.md'], read what it prints (it has emojis and a "
               "'~N tokens' with thousands separators) and print, as the LAST line, JSON {\"tokens\": N, "
               "\"palavras\": W} with the two integers it reports.",
     "preparar": _prep_ferramenta, "conferir": None},   # gabarito calculado na hora (abaixo)
    {"qualidade": "preparar", "id": "criar_doc",
     "prompt": "Create the folder entrada/ and inside it a markdown file doc.md with AT LEAST 900 words of varied "
               "Portuguese text organized under 5 or more '## ' headings (generate the text programmatically). Then "
               "count the words of the file you created and print, as the LAST line, JSON {\"palavras\": N}.",
     "conferir": _confere_preparo},
    {"qualidade": "corrigir", "id": "indexerror",
     "prompt": "This script fails. Fix it and reply with the full corrected script (it must print the same JSON "
               f"format):\n```python\n{BUGADO}```\nError:\n```\n{TRACE_BUGADO}\n```",
     "conferir": _confere_json(total=16)},
    {"qualidade": "json_plano", "id": "plano_reducao", "sem_codigo": True,
     "prompt": "A video claims: 'the tool reduced the tokens of a file from 1114 to 516'. Plan an automated test. "
               "Reply ONLY with JSON: {\"medida\": \"<snake_case field name>\", \"criterio\": {\"op\": \">=|<=|==\", "
               "\"valor\": <number>}, \"como\": \"<one sentence>\"} where medida is the reduction percentage field.",
     "conferir": None},
]


def _confere_plano(texto: str) -> tuple[bool, str]:
    m = re.search(r"\{.*\}", texto or "", re.S)
    try:
        d = json.loads(m.group(0)) if m else None
    except ValueError:
        d = None
    if not isinstance(d, dict):
        return False, "não devolveu JSON"
    medida, c = str(d.get("medida", "")), d.get("criterio") or {}
    try:
        valor = float(c.get("valor"))
    except (TypeError, ValueError):
        valor = None
    ok = (bool(re.fullmatch(r"[a-z][a-z0-9_]{1,40}", medida)) and c.get("op") in (">=", ">")
          and valor is not None and 40 <= valor <= 60)
    return ok, f"medida={medida!r} criterio={c}"


def _codigo(texto: str) -> str:
    m = re.search(r"```(?:python|py)?\s*\n(.*?)```", texto or "", re.S)
    return (m.group(1) if m else texto or "").strip()


def rodar_na_sandbox(codigo: str, pasta: Path) -> dict:
    script = pasta / "prova.py"
    script.write_text(codigo, encoding="utf-8")
    t0 = time.time()
    try:
        r = subprocess.run(["sandbox-exec", "-f", str(PERFIL), "-D", f"HOME={Path.home()}",
                            "-D", f"PASTA={os.path.realpath(pasta)}", PY, str(script)],
                           capture_output=True, text=True, timeout=EXEC_TIMEOUT_S, cwd=pasta,
                           env={"PATH": "/usr/bin:/bin:/opt/homebrew/bin", "HOME": str(pasta), "LANG": "C.UTF-8"})
        saida, cod = r.stdout + ("\n" + r.stderr if r.stderr else ""), r.returncode
    except subprocess.TimeoutExpired:
        saida, cod = f"passou de {EXEC_TIMEOUT_S} s", -9
    return {"saida": saida[-3000:], "codigo": cod, "segundos": round(time.time() - t0, 2)}


def corrigir_tarefa(tarefa: dict, resposta: str) -> dict:
    """Executa (ou confere) a resposta de um modelo para uma tarefa. Puro de fila: dá para testar sem modelo."""
    if tarefa.get("sem_codigo"):
        ok, det = _confere_plano(resposta)
        return {"ok": ok, "detalhe": det}
    pasta = Path(tempfile.mkdtemp(prefix="gw_prova_", dir="/private/tmp"))
    try:
        if tarefa.get("preparar"):
            tarefa["preparar"](pasta)
        codigo = _codigo(resposta) + (tarefa.get("anexo") or "")
        r = rodar_na_sandbox(codigo, pasta)
        conferir = tarefa.get("conferir")
        if tarefa["id"] == "ferramenta_measure":
            palavras = len(TEXTO_MEDIR.split())
            conferir = _confere_json(tokens=palavras * 13 // 10, palavras=palavras)
        ok, det = conferir(r["saida"], pasta)
        erro = re.findall(r"(?m)^(\w+(?:Error|Exception)[^\n]*)", r["saida"] or "")
        if not ok and erro:
            det = f"{det} — {erro[-1][:150]}"
        return {"ok": ok, "detalhe": det, "saida": r["saida"][-1500:], "exec_s": r["segundos"], "codigo": codigo}
    finally:
        shutil.rmtree(pasta, ignore_errors=True)


# ---------- pela fila ----------

_lock = threading.Lock()
_rodando: dict[str, dict] = {}


def _perguntar(q: ai_queue.AIQueue, model: str, prompt: str, json_mode: bool) -> tuple[str, float]:
    payload: dict[str, Any] = {"messages": [{"role": "system", "content": SYSTEM if not json_mode else
                                             "Reply only with valid JSON."},
                                            {"role": "user", "content": prompt}],
                               "options": {"temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 1200}}
    if json_mode:
        payload["format"] = "json"
    t = q.submit(model_cards.GATEWAY_APP, kind="chat", model=model, payload=payload, category=CATEGORY,
                 title=f"prova de código (fazer prova): {model}", priority=PRIORITY, caller="provas_codigo")
    t0 = time.time()
    res = model_cards._wait(q, t) or {}
    return ((res.get("message") or {}).get("content") or ""), round(time.time() - t0, 1)


def medir(model: str, q: Optional[ai_queue.AIQueue] = None) -> dict:
    q = q or ai_queue.get_queue()
    with _lock:
        _rodando[model] = {"model": model, "inicio": time.time(), "feitas": 0, "total": len(TAREFAS)}
    tarefas = []
    try:
        for tf in TAREFAS:
            try:
                resp, seg = _perguntar(q, model, tf["prompt"], bool(tf.get("sem_codigo")))
                r = corrigir_tarefa(tf, resp)
            except model_cards.BatteryInterrupted:
                raise
            except Exception as e:  # noqa: BLE001  (erro do modelo/tempo: conta como erro nesta tarefa)
                r, seg = {"ok": False, "detalhe": f"{type(e).__name__}: {str(e)[:150]}"}, 0.0
            tarefas.append({"qualidade": tf["qualidade"], "id": tf["id"], "ok": r["ok"], "detalhe": r["detalhe"],
                            "segundos": seg, "saida": (r.get("saida") or "")[-300:]})
            with _lock:
                _rodando[model]["feitas"] += 1
        notas = {}
        for qual in QUALIDADES:
            xs = [t["ok"] for t in tarefas if t["qualidade"] == qual]
            notas[qual] = round(sum(xs) / len(xs), 2) if xs else None
        res = {"model": model, "versao": VERSAO, "medido_em": time.time(), "notas": notas, "tarefas": tarefas,
               "segundos": round(sum(t["segundos"] for t in tarefas), 1)}
        db.garantir_modelo(model)
        db.execute("INSERT INTO provas_codigo(model, resultado, versao, medido_em) VALUES(?,?,?,?) "
                   "ON CONFLICT(model) DO UPDATE SET resultado=excluded.resultado, versao=excluded.versao, "
                   "medido_em=excluded.medido_em", (model, json.dumps(res, ensure_ascii=False), VERSAO, res["medido_em"]))
        audit.record("ai", "prova_codigo", app="gateway", target=model, kind=CATEGORY, status="ok",
                     error=json.dumps(notas))
        return res
    finally:
        with _lock:
            _rodando.pop(model, None)


def candidatos(q: Optional[ai_queue.AIQueue] = None) -> list[str]:
    """Os modelos de código e de texto INSTALADOS com ficha liberada (a ficha fica no banco mesmo depois de o modelo
    ser apagado: 02/12 o qwen2.5-coder:14b já removido entrou na lista)."""
    instalados = model_cards._installed(q or ai_queue.get_queue())
    return sorted(c["model"] for c in model_cards.list_cards(aptidao="liberado")
                  if c.get("tipo") in ("codigo", "texto") and model_cards._resolve(c["model"], instalados))


def rodar_em_segundo_plano(models: list[str], q: Optional[ai_queue.AIQueue] = None) -> list[str]:
    with _lock:
        todo = [m for m in models if m not in _rodando]

    def run():
        for m in todo:
            try:
                medir(m, q)
            except model_cards.BatteryInterrupted as e:
                log.warning("prova de código interrompida: %s", e)
                break
            except Exception as e:  # noqa: BLE001
                log.warning("prova de código de %s falhou: %s", m, e)

    if todo:
        threading.Thread(target=run, daemon=True, name="provas-codigo").start()
    return todo


def placar() -> list[dict]:
    out = []
    for r in db.query("SELECT model, resultado FROM provas_codigo ORDER BY model"):
        d = json.loads(r["resultado"])
        d["desatualizada"] = d.get("versao") != VERSAO
        out.append(d)
    return out


def melhor(qualidade: str, max_ram_gb: Optional[float] = None, entre: Optional[list[str]] = None) -> Optional[dict]:
    """O melhor modelo instalado e liberado numa qualidade (empate: mais rápido na prova)."""
    if qualidade not in QUALIDADES:
        raise ValueError(f"qualidade desconhecida: {qualidade} (use {QUALIDADES})")
    fichas = {c["model"]: c for c in model_cards.list_cards(aptidao="liberado")}
    try:  # só o que ainda está instalado
        instalados = model_cards._installed(ai_queue.get_queue())
        fichas = {m: f for m, f in fichas.items() if model_cards._resolve(m, instalados)}
    except Exception:  # noqa: BLE001
        pass
    ok = []
    for d in placar():
        f = fichas.get(d["model"])
        if not f or d.get("desatualizada") or (entre and d["model"] not in entre):
            continue
        if max_ram_gb is not None and (f.get("ram_gb_loaded") or 99) > max_ram_gb:
            continue
        nota = (d.get("notas") or {}).get(qualidade)
        if nota:
            ok.append((nota, -d.get("segundos", 0), d["model"], f.get("ram_gb_loaded")))
    if not ok:
        return None
    nota, menos_s, model, ram = max(ok)
    return {"model": model, "qualidade": qualidade, "nota": nota, "ram_gb": ram, "segundos_prova": -menos_s}


# ---------- esteira: um modelo escreve, outro corrige com o erro real (pedido do Felipe, 02/12/2026) ----------

ESTEIRA_VERSAO = 1
DIFICEIS = ("cto_total", "pytest_resumo", "ferramenta_measure", "criar_doc")   # ninguém acertou sozinho em 02/12
RODADAS_CORRECAO = 2


def _prompt_correcao(tarefa: dict, codigo: str, r: dict) -> str:
    return (f"Task:\n{tarefa['prompt']}\n\nThis script was written for the task:\n```python\n{codigo[-4000:]}\n```\n"
            f"When it ran, it printed:\n```\n{(r.get('saida') or '')[-1500:]}\n```\nProblem: {r.get('detalhe')}\n"
            "Fix it. Reply with the full corrected script.")


def medir_esteira(escritor: str, corretor: str, q: Optional[ai_queue.AIQueue] = None) -> dict:
    q = q or ai_queue.get_queue()
    combo = f"{escritor} + {corretor}"
    with _lock:
        _rodando[combo] = {"model": combo, "inicio": time.time(), "feitas": 0, "total": len(DIFICEIS)}
    tarefas = []
    try:
        for tid in DIFICEIS:
            tf = next(t for t in TAREFAS if t["id"] == tid)
            seg, rodadas = 0.0, 0
            try:
                resp, s1 = _perguntar(q, escritor, tf["prompt"], False)
                seg += s1
                r = corrigir_tarefa(tf, resp)
                while not r["ok"] and rodadas < RODADAS_CORRECAO:
                    rodadas += 1
                    resp, s2 = _perguntar(q, corretor, _prompt_correcao(tf, r.get("codigo") or _codigo(resp), r), False)
                    seg += s2
                    r = corrigir_tarefa(tf, resp)
            except model_cards.BatteryInterrupted:
                raise
            except Exception as e:  # noqa: BLE001
                r = {"ok": False, "detalhe": f"{type(e).__name__}: {str(e)[:150]}"}
            tarefas.append({"id": tid, "qualidade": tf["qualidade"], "ok": r["ok"], "correcoes": rodadas,
                            "detalhe": r["detalhe"], "segundos": round(seg, 1)})
            with _lock:
                _rodando[combo]["feitas"] += 1
        res = {"combo": combo, "escritor": escritor, "corretor": corretor, "versao": ESTEIRA_VERSAO,
               "medido_em": time.time(), "acertos": sum(t["ok"] for t in tarefas), "total": len(tarefas),
               "segundos": round(sum(t["segundos"] for t in tarefas), 1), "tarefas": tarefas}
        db.execute("INSERT INTO provas_esteira(combo, resultado, versao, medido_em) VALUES(?,?,?,?) "
                   "ON CONFLICT(combo) DO UPDATE SET resultado=excluded.resultado, versao=excluded.versao, "
                   "medido_em=excluded.medido_em", (combo, json.dumps(res, ensure_ascii=False), ESTEIRA_VERSAO, res["medido_em"]))
        audit.record("ai", "prova_esteira", app="gateway", target=combo, kind=CATEGORY, status="ok",
                     error=f"{res['acertos']}/{res['total']}")
        return res
    finally:
        with _lock:
            _rodando.pop(combo, None)


def combos_sugeridos(n: int = 2) -> list[tuple[str, str]]:
    """Os n melhores escritores (funcao/preparar) × os n melhores corretores (corrigir), pela prova por qualidade."""
    pl = [d for d in placar() if not d.get("desatualizada")]
    nota = lambda d, *qs: sum((d.get("notas") or {}).get(x) or 0 for x in qs)  # noqa: E731
    escritores = [d["model"] for d in sorted(pl, key=lambda d: (-nota(d, "funcao", "preparar"), d.get("segundos", 0)))][:n]
    corretores = [d["model"] for d in sorted(pl, key=lambda d: (-nota(d, "corrigir"), d.get("segundos", 0)))][:n]
    return [(e, c) for e in escritores for c in corretores]


def rodar_esteiras_em_segundo_plano(combos: list[tuple[str, str]], q: Optional[ai_queue.AIQueue] = None) -> list[str]:
    def run():
        for e, c in combos:
            try:
                medir_esteira(e, c, q)
            except model_cards.BatteryInterrupted as ex:
                log.warning("prova de esteira interrompida: %s", ex)
                break
            except Exception as ex:  # noqa: BLE001
                log.warning("esteira %s + %s falhou: %s", e, c, ex)
    if combos:
        threading.Thread(target=run, daemon=True, name="provas-esteira").start()
    return [f"{e} + {c}" for e, c in combos]


def placar_esteiras() -> list[dict]:
    return [json.loads(r["resultado"]) for r in db.query("SELECT resultado FROM provas_esteira ORDER BY combo")]


def melhor_esteira(entre: Optional[list[str]] = None) -> Optional[dict]:
    ok = [d for d in placar_esteiras() if d.get("versao") == ESTEIRA_VERSAO and d.get("acertos")
          and (not entre or (d["escritor"] in entre and d["corretor"] in entre))]
    return max(ok, key=lambda d: (d["acertos"], -d["segundos"])) if ok else None


def rodando() -> list[dict]:
    with _lock:
        return [dict(v) for v in _rodando.values()]
