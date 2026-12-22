import re, subprocess, json, urllib.error, urllib.request
from pathlib import Path
from . import config, sdlc, sdlc_selo, sdlc_perfil, db
from .sdlc_laco import _blocos
from .sdlc import escrever
import sys
import argparse
import difflib
import time

TEMPS = [0.2, 0.6, 0.9, 1.0]

def montar(spec_txt, n, worktree, arquivos, grandes, tentativa, erro) -> str:
    decisoes = spec_txt.split("## Parte 1")[0]
    parte = re.search(rf"## Parte {n} .*?(?=\n---\n|\Z)", spec_txt, flags=re.S).group(0)
    txt = decisoes + "\n" + parte + "\n"
    for a in arquivos:
        if a in grandes:
            txt += f"--- {a}: arquivo grande, use só EDITAR ---\n"
            continue
        p = Path(worktree) / a
        txt += f"--- {a} (versão atual) ---\n" + (p.read_text() if p.exists() else "(arquivo novo)\n") + "--- fim ---\n"
    if erro:
        txt += "SUA TENTATIVA ANTERIOR:\n" + tentativa + "\nERRO:\n" + erro[-1200:] + "\n"
        txt += ("A TENTATIVA ANTERIOR FOI DESFEITA: os arquivos estão como na versão atual acima. "
                "Arquivo novo vai INTEIRO de novo (=== caminho ===), nunca EDITAR.\n")
    FORMATO = """
    RESPONDA SÓ COM OS BLOCOS, sem explicação e sem repetir este modelo. Arquivo inteiro:
    === {um} ===
    (o arquivo inteiro)
    === fim ===
    Só um trecho:
    === EDITAR {um} ===
    <<<<
    (trecho exato que existe hoje)
    ====
    (trecho novo)
    >>>>
    === fim ===
    Arquivos que você pode escrever: {arquivos}
    """
    return txt + FORMATO.format(um=arquivos[0], arquivos=", ".join(arquivos))

InfraFilaErro = sdlc.InfraFilaErro


_INFRA_HINTS = (
    "não instalado",
    "ssd",
    "memória",
    "waiting_memory",
    "não cabe em",
    "timed out",
    "timeout",
    "connection refused",
    "connection reset",
    "volume externo",
    "fila pausada",
)


def _eh_erro_infra(msg: str, status_code: int | None = None) -> bool:
    if status_code in (429, 500, 502, 503, 504):
        return True
    low = (msg or "").lower()
    return any(h in low for h in _INFRA_HINTS)


PRAZO_FILA_S = 3 * 3600
PRIORIDADE_PADRAO = 3


def _prioridade() -> int:
    try:
        return int((db.kv_get("ai_category_priorities", {}) or {}).get("sdlc", PRIORIDADE_PADRAO))
    except Exception:
        return PRIORIDADE_PADRAO


def _acompanhar(task_id, headers) -> str:
    url = f"http://127.0.0.1:3050/v1/ai/tasks/{task_id}"
    auth = {"Authorization": headers["Authorization"]}
    for _ in range(int(PRAZO_FILA_S // 10) + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=auth), timeout=30) as r:
                t = json.load(r)
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(10)
            continue
        st = t.get("status")
        if st == "completed":
            return t.get("response", "")
        if st == "cancelled":
            raise InfraFilaErro(str(t.get("error") or "tarefa cancelada na fila")[:400])
        if st == "failed":
            msg = str(t.get("error") or "falhou")[:400]
            if _eh_erro_infra(msg):
                raise InfraFilaErro(msg)
            return f"(a fila falhou: {msg})"
        time.sleep(10)
    try:
        urllib.request.urlopen(urllib.request.Request(url, headers=auth, method="DELETE"), timeout=5)
    except Exception:
        pass
    raise InfraFilaErro(f"esperou {PRAZO_FILA_S} s na fila sem a vez (tarefa {task_id} cancelada)")


def pedir(modelo, prompt, temperatura) -> str:
    url = "http://127.0.0.1:3050/v1/ai/generate"
    headers = {"Authorization": f"Bearer {config.env('ADMIN_TOKEN')}", "Content-Type": "application/json"}
    perfil_txt = sdlc_perfil.texto(modelo)
    prompt_final = prompt + perfil_txt
    if len(prompt_final) > 17200:
        prompt_final = prompt
        if len(prompt_final) > 17200:
            prompt_final = prompt_final[:11200] + "\n\n[... trecho intermediário omitido para caber no limite de contexto ...]\n\n" + prompt_final[-5800:]
            prompt_final = prompt_final[:17200]
    data = {
        "model": modelo,
        "prompt": prompt_final,
        "category": "sdlc",
        "priority": _prioridade(),
        "wait": False,
        "timeout": 1800,
        "options": {
            "temperature": temperatura,
            "num_ctx": 8192,
            "num_predict": max(1500, min(4096, 8192 - 400 - int(len(prompt_final) / 2.7)))
        }
    }
    try:
        req = urllib.request.Request(url, headers=headers, data=json.dumps(data).encode())
        with urllib.request.urlopen(req, timeout=1860) as response:
            body_resp = json.load(response)
            if "response" not in body_resp and body_resp.get("task_id"):
                return _acompanhar(body_resp["task_id"], headers)
            if "response" not in body_resp:
                err_msg = str(body_resp.get("error") or body_resp.get("detail") or body_resp)[:400]
                if _eh_erro_infra(err_msg):
                    raise InfraFilaErro(err_msg)
                return f"(a fila falhou: {err_msg})"
            return body_resp["response"]
    except urllib.error.HTTPError as e:
        raw = ""
        parsed = None
        try:
            raw = e.read().decode("utf-8", errors="ignore")
            parsed = json.loads(raw)
            detail = parsed.get("detail") or parsed.get("error") or raw
        except Exception:
            detail = raw or str(e)
        if e.code == 504 and isinstance(parsed, dict) and parsed.get("task_id"):
            try:
                del_req = urllib.request.Request(
                    f"http://127.0.0.1:3050/v1/ai/tasks/{parsed['task_id']}",
                    headers={"Authorization": headers["Authorization"]},
                    method="DELETE",
                )
                with urllib.request.urlopen(del_req, timeout=5):
                    pass
            except Exception:
                pass
        msg = f"HTTP {e.code}: {str(detail)[:400]}"
        if _eh_erro_infra(msg, e.code):
            raise InfraFilaErro(msg) from e
        return f"(a fila falhou: {msg})"
    except InfraFilaErro:
        raise
    except (urllib.error.URLError, TimeoutError) as e:
        raise InfraFilaErro(str(e)[:400]) from e
    except Exception as e:
        msg = str(e)[:400]
        if _eh_erro_infra(msg):
            raise InfraFilaErro(msg) from e
        return f"(a fila falhou: {msg})"

def rodar(spec_txt, n, worktree, modelos, voltas, testes, arquivos, grandes=(), pedir=pedir) -> dict:
    worktree = Path(worktree)
    originais = {a: (worktree / a).read_text() if (worktree / a).exists() else None for a in arquivos}
    for modelo in modelos:
        erro, tentativa = "", ""
        for volta in range(1, voltas + 1):
            for a, txt in originais.items():
                if txt is None: (worktree / a).unlink(missing_ok=True)
                else: (worktree / a).write_text(txt)
            atuais = {a: txt or "" for a, txt in originais.items()}
            prompt = montar(spec_txt, n, worktree, arquivos, grandes, tentativa, erro)
            resposta = pedir(modelo, prompt, TEMPS[min(volta, len(TEMPS)) - 1])
            tentativa = resposta[-3000:]
            try:
                blocos = _blocos(resposta, atuais)
                if not blocos:
                    raise ValueError("nenhum bloco reconhecido na resposta: use === caminho === ... === fim === "
                                     "ou === EDITAR caminho === com <<<<, ====, >>>> e === fim ===")
                escrever(worktree, list(arquivos), blocos)
            except Exception as e:
                erro = str(e); continue
            encolheu = [a for a in grandes if originais.get(a) and len((worktree / a).read_text()) < 0.8 * len(originais[a])]
            if encolheu:
                erro = "arquivo grande reescrito pela metade: " + ", ".join(encolheu) + ". Use só EDITAR com o trecho exato."
                continue
            try:
                t = subprocess.run([sys.executable, "-m", "pytest", "-q", *testes], cwd=worktree,
                                   capture_output=True, text=True, timeout=180)
                ok, erro = t.returncode == 0, (t.stdout + t.stderr)
            except subprocess.TimeoutExpired:
                ok, erro = False, "travou: passou de 180 s"
            if ok:
                return {"ok": True, "modelo": modelo, "volta": volta,
                        "auditoria": auditar(spec_txt, n, worktree, originais, pedir)}
    for a, txt in originais.items():
        if txt is None: (worktree / a).unlink(missing_ok=True)
        else: (worktree / a).write_text(txt)
    return {"ok": False, "modelo": modelos[-1], "volta": voltas, "erro": erro[-1200:]}

AUDITOR = "qwen2.5-coder:14b"      # só quando o Prometeu não tem uma arma sênior


def _auditor():
    from . import arena_prometeu
    return (arena_prometeu.armas_por_nivel("senior", (AUDITOR,)) or [AUDITOR])[0]


def auditar(spec_txt, n, worktree, originais, pedir=pedir) -> str:
    parte = re.search(rf"^## Parte {n} .*?(?=\n---\n|\Z)", spec_txt, flags=re.S | re.M).group(0).split("### Teste")[0]
    d = ""
    for a, antes in originais.items():
        depois = (Path(worktree) / a).read_text()
        d += "".join(difflib.unified_diff((antes or "").splitlines(True), depois.splitlines(True), a, a))
    prompt = (f"Você audita a entrega de um modelo local. Parte da spec:\n{parte}\n\nDiff entregue:\n{d[-9000:]}\n\n"
              "A parte da spec acima É o pedido: o que ela manda mudar não é erro. "
              "Os testes da parte já passaram. Responda em pt-BR, até 8 linhas, sem repetir o diff:\n"
              "1. O que o código fez diferente da spec, ou a mais do que ela pede.\n"
              "2. O que a spec deixou ambíguo ou faltando, e que fez ou poderia fazer o modelo errar.\n"
              "Se estiver tudo certo, responda só: OK")
    try:
        return pedir(_auditor(), prompt, 0.2).strip()
    except Exception as e:
        return f"auditoria falhou: {e}"


def _guardar_item(item):
    from . import db
    db.kv_set("sdlc_partes", ((db.kv_get("sdlc_partes") or []) + [item])[-500:])
    return item


def registrar(n, r, segundos, texto="", alvo=""):
    import hashlib
    item = {"parte": n, "ok": bool(r.get("ok")), "modelo": r.get("modelo", ""), "volta": r.get("volta", 0),
            "spec": hashlib.sha1(texto.encode()).hexdigest()[:12] if texto else "",
            "copiado": sdlc_selo.copiado(texto),
            "segundos": round(segundos), "quando": time.time(),
            "estilo": sdlc_perfil.estilo(texto),
            "auditoria": (r.get("auditoria") or "")[:300], "erro": (r.get("erro") or "")[-300:]}
    if alvo:
        item["alvo"] = alvo
    return _guardar_item(item)


def registrar_tentativa(alvo, modelo, nivel, volta, ok, segundos, spec_txt="", erro=""):
    """Cada tentativa do worker vira uma linha em sdlc_partes: o painel mede o trabalho real do card, não só o
    fluxo de partes de spec. O `spec` é o hash do texto da spec do card, então a falha só vira 'do Claude' quando
    a spec mudou de verdade antes de a mesma parte passar."""
    import hashlib
    item = {"parte": 1, "alvo": alvo or "", "ok": bool(ok), "modelo": modelo, "nivel": nivel, "volta": volta,
            "spec": hashlib.sha1(spec_txt.encode()).hexdigest()[:12] if spec_txt else "",
            "copiado": sdlc_selo.copiado(spec_txt), "segundos": round(segundos), "quando": time.time(),
            "estilo": sdlc_perfil.estilo(spec_txt) if spec_txt else "card",
            "auditoria": "", "erro": (erro or "")[-300:]}
    return _guardar_item(item)


def principal(argv, rodar=rodar):
    ap = argparse.ArgumentParser()
    ap.add_argument("spec"); ap.add_argument("n", type=int); ap.add_argument("worktree")
    for nome in ("--modelos", "--testes", "--arquivos"):
        ap.add_argument(nome, nargs="+", required=True)
    ap.add_argument("--grandes", nargs="+", default=[])
    ap.add_argument("--voltas", type=int, default=2)
    a = ap.parse_args(argv)
    from . import sdlc_agora
    alvo, nome = f"Parte {a.n}", Path(a.spec).name
    sdlc_agora.marcar("gateway", alvo, nome, "card")
    inicio = time.time()
    r = rodar(Path(a.spec).read_text(), a.n, Path(a.worktree), a.modelos, a.voltas, a.testes, a.arquivos, a.grandes,
              pedir=sdlc_agora.vivo("gateway", alvo, nome, pedir, _auditor()))
    achou = re.search(rf"## Parte {a.n} .*?(?=\n---\n|\Z)", Path(a.spec).read_text(), flags=re.S)
    registrar(a.n, r, time.time() - inicio, achou.group(0) if achou else "")
    sdlc_agora.marcar("gateway", alvo, nome, "pronto" if r.get("ok") else "falhou", r.get("modelo", ""),
                      r.get("volta", 0), (r.get("erro") or "")[-200:], porque=sdlc_selo.porque_fim(r.get("ok")))
    print(json.dumps(r))
    return r

if __name__ == "__main__":
    principal(sys.argv[1:])
