"""🚪 Jano: o único que leva mudança para a prod do Gateway. Ramo → `qa` → `main`, por regra fixa, sem IA.

    .venv/bin/python -m gateway.jano entregar <ramo> [--eu-mesmo]   # agora
    .venv/bin/python -m gateway.jano pedir <ramo> [card]            # na fila (quem roda dentro do Gateway usa este)
    .venv/bin/python -m gateway.jano                                # esvazia a fila (launchd)

Liga e desliga: o arquivo `data/jano/ativo`. Ligado, a esteira e o Hércules entregam aqui em vez de mexer na prod.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

from . import ambiente, config
from .promover import promover

PROD = Path(os.environ.get("JANO_PROD", str(Path.home() / "Gateway")))
QA = Path(os.environ.get("JANO_QA", str(Path.home() / "Gateway-qa")))
PY = PROD / ".venv" / "bin" / "python"
ROTAS_QA = ("/health", "/v1/admin/ocioso", "/v1/apps", "/v1/ai/status")
PROPRIOS = ("gateway/jano.py", "gateway/promover.py")   # mudança no próprio porteiro espera o Felipe
_FALHA = re.compile(r"^(FAILED|ERROR) (\S+)", re.M)


def _pasta() -> Path:
    p = PROD / "data" / "jano"
    (p / "fila").mkdir(parents=True, exist_ok=True)
    return p


def ativo() -> bool:
    return (config.DATA_DIR / "jano" / "ativo").exists()


def _git(pasta, *args) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(pasta), capture_output=True, text=True)


def _head(pasta) -> str:
    return _git(pasta, "rev-parse", "HEAD").stdout.strip()


def juntar_no_qa(pasta, ramo) -> dict:
    """Merge de `ramo` na cópia que está no branch `qa`. Nunca fora dele, nunca deixando sujeira."""
    def r(status):
        return {"status": status, "sha": _head(pasta)}

    if _git(pasta, "branch", "--show-current").stdout.strip() != "qa":
        return r("fora_do_qa")
    if _git(pasta, "status", "--porcelain", "--untracked-files=no").stdout.strip():
        return r("sujo")
    if _git(pasta, "rev-parse", "--verify", "--quiet", f"{ramo}^{{commit}}").returncode:
        return r("sem_ramo")
    if _git(pasta, "merge", "--no-ff", "--no-edit", ramo).returncode:
        _git(pasta, "merge", "--abort")
        return r("conflito")
    return r("juntou")


def _env_limpo() -> dict:
    """Nada da prod vaza para o QA: o que já está no ambiente ganha do .env dele (banco, porta, tokens)."""
    env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "TMPDIR", "USER") if k in os.environ}
    return {**env, "PYTHONDONTWRITEBYTECODE": "1"}


def _env_qa() -> dict:
    linhas = (QA / ".env").read_text(encoding="utf-8").splitlines()
    env = dict(ln.split("=", 1) for ln in linhas if "=" in ln and not ln.startswith("#"))
    if ambiente.ambiente(env) != "qa" or "gateway_qa_db" not in env.get("GATEWAY_DB_URL", ""):
        raise RuntimeError("o .env do QA não é de QA: não subo nada")
    return env


def testes(pasta: Path, alvos=("tests",)) -> set[str]:
    p = subprocess.run([str(PY), "-m", "pytest", "-q", "-p", "no:cacheprovider", "-rfE", *alvos], cwd=str(pasta),
                       env=_env_limpo(), capture_output=True, text=True, timeout=1500)
    falhas = {m.group(2) for m in _FALHA.finditer(p.stdout or "")}
    if p.returncode not in (0, 1) and not falhas:
        falhas = {f"<suíte não rodou: código {p.returncode}>"}
    return falhas


def _novas_falhas(antes: set[str]) -> set[str]:
    novas = testes(QA) - antes
    if novas and not any(n.startswith("<") for n in novas):
        novas &= testes(QA, sorted(novas))      # teste instável: só reprova o que falha duas vezes
    return novas


def fumaca_qa(prazo_s: float = 90) -> list[str]:
    """Sobe o Gateway do QA, confere as rotas e derruba. Devolve o que falhou."""
    import requests
    env = _env_qa()
    porta = int(env.get("GATEWAY_PORT") or ambiente.porta(env))
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", porta)) == 0:
            return [f"porta {porta} já ocupada"]
    base, h = f"http://127.0.0.1:{porta}", {"Authorization": "Bearer " + env["ADMIN_TOKEN"]}
    (QA / "logs").mkdir(exist_ok=True)
    with open(QA / "logs" / "qa.log", "w") as log:
        proc = subprocess.Popen([str(PY), "-m", "gateway.main"], cwd=str(QA), env=_env_limpo(), stdout=log, stderr=log)
        try:
            fim = time.time() + prazo_s
            while time.time() < fim and proc.poll() is None:
                try:
                    requests.get(base + "/health", timeout=2)
                    break
                except requests.RequestException:
                    time.sleep(1)
            falhas = []
            for rota in ROTAS_QA:
                try:
                    code = requests.get(base + rota, headers=h, timeout=30).status_code
                except requests.RequestException as e:
                    code = type(e).__name__
                if code != 200:
                    falhas.append(f"{rota} {code}")
            return falhas
        finally:
            proc.terminate()
            try:
                proc.wait(20)
            except subprocess.TimeoutExpired:
                proc.kill()


def reiniciar_prod() -> int:
    """0 = voltou saudável; 1 = não deu para reiniciar; 2 = voltou doente."""
    cmd = "import runpy,sys; g=runpy.run_path('scripts/reiniciar_ocioso.py'); sys.exit(g['main'](7200))"
    return subprocess.run([str(PY), "-c", cmd], cwd=str(PROD), env=_env_limpo(), timeout=7800).returncode


def _desfazer(candidato: str, anterior: str) -> bool:
    """Sem nada por cima, volta a `main`; com commits de outros por cima, reverte só o merge e preserva os deles."""
    if _head(PROD) == candidato:
        return _git(PROD, "reset", "--keep", anterior).returncode == 0
    if _git(PROD, "revert", "--no-edit", "-m", "1", candidato).returncode == 0:
        return True
    _git(PROD, "revert", "--abort")
    return False


def _anotar(registro: dict) -> None:
    with open(_pasta() / "historico.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"quando": time.time(), **registro}, ensure_ascii=False) + "\n")


def _zerar_qa() -> bool:
    """O `qa` é descartável: cada entrega parte da `main`, para um candidato reprovado não ir de carona."""
    if _git(QA, "status", "--porcelain", "--untracked-files=no").stdout.strip():
        return False
    return _git(QA, "checkout", "-q", "-B", "qa", "main").returncode == 0


def _uma_vez(ramo: str, forcar: bool) -> dict:
    motivo: list[str] = []
    if not _zerar_qa():
        return {"status": "qa_sujo", "motivo": "~/Gateway-qa tem mudança não salva ou não voltou para a main"}
    base = _head(QA)
    mudou = _git(QA, "diff", "--name-only", f"{base}...{ramo}").stdout.split()
    if not forcar and set(mudou) & set(PROPRIOS):
        return {"status": "precisa_do_felipe", "motivo": "mexe no próprio Jano: rode com --eu-mesmo"}
    antes = testes(QA)
    junta = juntar_no_qa(QA, ramo)
    if junta["status"] != "juntou":
        return {"status": junta["status"], "motivo": f"não juntou no qa: {ramo}"}
    candidato = junta["sha"]

    def sobe_qa(sha):
        novas = _novas_falhas(antes)
        if novas:
            motivo.append("testes que passavam agora falham: " + ", ".join(sorted(novas)[:6]))
        return not novas

    def saudavel_qa():
        from . import limentino
        if erro := limentino.copiar_dados():          # o QA é idêntico à prod também nos dados
            motivo.append(f"não copiei os dados da prod para o QA: {erro}")
            return False
        falhas = fumaca_qa()
        motivo.extend(falhas)
        return not falhas

    def sobe_prod(sha):
        if sha == candidato:
            p = _git(PROD, "merge", "--ff-only", sha)
            if p.returncode:
                motivo.append("a prod não avançou: " + (p.stderr or p.stdout).strip()[-200:])
                return False
        elif _git(PROD, "merge-base", "--is-ancestor", candidato, "HEAD").returncode:
            return True                              # o candidato nunca entrou na prod: nada a desfazer
        elif not _desfazer(candidato, sha):
            motivo.append("NÃO consegui desfazer: o código novo continua na main")
            return False
        rc = reiniciar_prod()
        if rc:
            motivo.append(f"reinício da prod saiu com {rc}")
        return rc == 0

    r = promover(candidato, sobe_qa=sobe_qa, saudavel_qa=saudavel_qa, sobe_prod=sobe_prod,
                 saudavel_prod=lambda: True, sha_prod=lambda: _head(PROD))
    return {**r, "motivo": "; ".join(motivo)}


def entregar(ramo: str, *, forcar: bool = False) -> dict:
    with open(_pasta() / "trava", "w") as trava:
        fcntl.flock(trava, fcntl.LOCK_EX)          # um por vez
        for _ in range(3):
            from . import limentino
            limentino.soltar_qa()                      # quem olhava o QA espera o teste acabar
            r = _uma_vez(ramo, forcar)
            # a main andou durante os testes (outro commit): o candidato ficou velho, testa de novo sobre ela
            if not (r["status"] == "revertido" and "não avançou" in r.get("motivo", "") and _head(PROD) != r["anterior"]):
                break
        _zerar_qa()
        limentino.retomar_qa()
    _anotar({"ramo": ramo, **r})
    return r


def pedir(ramo: str, card: str = "") -> Path:
    """Põe na fila. O mesmo ramo pedido duas vezes entra uma."""
    arq = _pasta() / "fila" / (re.sub(r"[^\w.-]", "_", ramo) + ".json")
    if not arq.exists():
        arq.write_text(json.dumps({"ramo": ramo, "card": card, "quando": time.time()}), encoding="utf-8")
    return arq


def _avisar_card(card: str, r: dict) -> None:
    from . import sdlc_agente
    jira = sdlc_agente._jira()
    if r["status"] == "promovido":
        sdlc_agente.aplicar(card, jira)            # o commit já está na main: só fecha o card
        jira.comentar(card, "🚪 Jano: passou no QA e foi para a prod.")
    else:
        jira.comentar(card, f"🚪 Jano: não foi para a prod ({r['status']}). {r.get('motivo', '')}"[:900])


def processar() -> int:
    feitos = 0
    fila = sorted((_pasta() / "fila").glob("*.json"), key=lambda p: p.stat().st_mtime)
    for arq in fila:
        pedido = json.loads(arq.read_text(encoding="utf-8"))
        r = entregar(pedido["ramo"])
        print(pedido["ramo"], r["status"], r.get("motivo", ""))
        try:
            if pedido.get("card"):
                _avisar_card(pedido["card"], r)
        finally:
            arq.unlink(missing_ok=True)
        feitos += 1
    return feitos


def main(argv: list[str]) -> int:
    if argv[:1] == ["entregar"] and len(argv) > 1:
        r = entregar(argv[1], forcar="--eu-mesmo" in argv)
        print(json.dumps(r, ensure_ascii=False))
        return 0 if r["status"] == "promovido" else 1
    if argv[:1] == ["pedir"] and len(argv) > 1:
        print(pedir(argv[1], argv[2] if len(argv) > 2 else ""))
        return 0
    if ativo():
        processar()
    from . import limentino
    limentino.varrer()                                # desliga dev/QA que ninguém está usando
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
