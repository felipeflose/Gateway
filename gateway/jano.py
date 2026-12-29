"""🚪 Jano: o único que leva mudança para a prod do Gateway. Ramo → `qa` → `main`, por regra fixa, sem IA.

    .venv/bin/python -m gateway.jano entregar <ramo> [--eu-mesmo]   # agora
    .venv/bin/python -m gateway.jano pedir <ramo> [card]            # na fila (quem roda dentro do Gateway usa este)
    .venv/bin/python -m gateway.jano                                # esvazia a fila (launchd)

A esteira (`~/sdlc`) vai pelo mesmo caminho, com o ramo escrito `sdlc:quem/pedido`: `~/sdlc-qa` (branch qa) é a cópia
que o QA importa; passando as duas suítes e o QA de pé, o ramo entra na main do `~/sdlc`.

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

from . import ambiente, config, janela
from .promover import promover

PROD = Path(os.environ.get("JANO_PROD", str(Path.home() / "Gateway")))
QA = Path(os.environ.get("JANO_QA", str(Path.home() / "Gateway-qa")))
PY = PROD / ".venv" / "bin" / "python"
ROTAS_QA = ("/health", "/v1/admin/ocioso", "/v1/apps", "/v1/ai/status")
PROPRIOS = ("gateway/jano.py", "gateway/promover.py")   # mudança no próprio porteiro espera o Felipe
HADES_S = 3600                                          # quem caiu sem motivo espera isto e volta para a fila
_FALHA = re.compile(r"^(FAILED|ERROR) (\S+)", re.M)


def sdlc_prod() -> Path:
    return Path(os.environ.get("JANO_SDLC", str(PROD.parent / "sdlc")))


def sdlc_qa() -> Path:
    return Path(os.environ.get("JANO_SDLC_QA", str(PROD.parent / "sdlc-qa")))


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


def _env_de(pasta: Path) -> dict:
    """No QA a esteira importada é a do `~/sdlc-qa`: o PYTHONPATH ganha da instalação editável, que aponta para a prod."""
    env = _env_limpo()
    if pasta in (QA, sdlc_qa()) and sdlc_qa().is_dir():
        env.update(PYTHONPATH=str(sdlc_qa()), GATEWAY_DIR=str(QA))
    return env


def _env_qa() -> dict:
    linhas = (QA / ".env").read_text(encoding="utf-8").splitlines()
    env = dict(ln.split("=", 1) for ln in linhas if "=" in ln and not ln.startswith("#"))
    if ambiente.ambiente(env) != "qa" or "gateway_qa_db" not in env.get("GATEWAY_DB_URL", ""):
        raise RuntimeError("o .env do QA não é de QA: não subo nada")
    return env


def testes(pasta: Path, alvos=("tests",)) -> set[str]:
    p = subprocess.run([str(PY), "-m", "pytest", "-q", "-p", "no:cacheprovider", "-rfE", *alvos], cwd=str(pasta),
                       env=_env_de(pasta), capture_output=True, text=True, timeout=1500)
    falhas = {m.group(2) for m in _FALHA.finditer(p.stdout or "")}
    if p.returncode not in (0, 1) and not falhas:
        falhas = {f"<suíte não rodou: código {p.returncode}>"}
    return falhas


def _novas_falhas(antes: set[str], pasta: Path) -> set[str]:
    novas = testes(pasta) - antes
    if novas and not any(n.startswith("<") for n in novas):
        novas &= testes(pasta, sorted(novas))   # teste instável: só reprova o que falha duas vezes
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
        proc = subprocess.Popen([str(PY), "-m", "gateway.main"], cwd=str(QA), env=_env_de(QA), stdout=log, stderr=log)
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
    from . import zeus_porta
    if not zeus_porta.pode("jano", "reiniciar a prod: depois de promover"):
        return 1
    cmd = "import runpy,sys; g=runpy.run_path('scripts/reiniciar_ocioso.py'); sys.exit(g['main'](7200))"
    return subprocess.run([str(PY), "-c", cmd], cwd=str(PROD), env=_env_limpo(), timeout=7800).returncode


def _desfazer(prod: Path, candidato: str, anterior: str) -> bool:
    """Sem nada por cima, volta a `main`; com commits de outros por cima, reverte só o merge e preserva os deles."""
    if _head(prod) == candidato:
        return _git(prod, "reset", "--keep", anterior).returncode == 0
    if _git(prod, "revert", "--no-edit", "-m", "1", candidato).returncode == 0:
        return True
    _git(prod, "revert", "--abort")
    return False


def _anotar(registro: dict) -> None:
    with open(_pasta() / "historico.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"quando": time.time(), **registro}, ensure_ascii=False) + "\n")


def _zerar_qa() -> bool:
    """O `qa` é descartável: cada entrega parte da `main`, para um candidato reprovado não ir de carona."""
    for pasta in (QA, sdlc_qa()):
        if pasta != QA and not pasta.is_dir():
            continue
        if _git(pasta, "status", "--porcelain", "--untracked-files=no").stdout.strip():
            return False
        if _git(pasta, "checkout", "-q", "-B", "qa", "main").returncode:
            return False
    return True


def _uma_vez(ramo: str, forcar: bool) -> dict:
    motivo: list[str] = []
    if not _zerar_qa():
        return {"status": "qa_sujo", "motivo": "o QA tem mudança não salva ou não voltou para a main"}
    esteira = ramo.startswith("sdlc:")
    ramo = ramo.removeprefix("sdlc:")
    prod, qa = (sdlc_prod(), sdlc_qa()) if esteira else (PROD, QA)
    if esteira and not qa.is_dir():
        return {"status": "sem_qa", "motivo": f"falta a cópia {qa}: git -C {prod} worktree add -B qa {qa} main"}
    base = _head(qa)
    mudou = _git(qa, "diff", "--name-only", f"{base}...{ramo}").stdout.split()
    if not forcar and not esteira and set(mudou) & set(PROPRIOS):
        return {"status": "precisa_do_felipe", "motivo": "mexe no próprio Jano: rode com --eu-mesmo"}
    # a esteira roda dentro do Gateway: mudança nela só passa se as duas suítes continuarem passando
    antes = testes(qa)
    antes_gw = testes(QA) if esteira else set()
    junta = juntar_no_qa(qa, ramo)
    if junta["status"] != "juntou":
        return {"status": junta["status"], "motivo": f"não juntou no qa: {ramo}"}
    candidato = junta["sha"]

    quedas: list[str] = []

    def anotando(f):
        def g(*a):
            try:
                return f(*a)
            except Exception as e:           # o promover engole a exceção; sem isto o motivo some
                quedas.append(f"{type(e).__name__}: {e}"[:300])
                raise
        return g

    def sobe_qa(sha):
        novas = _novas_falhas(antes, qa)
        if esteira:
            novas |= _novas_falhas(antes_gw, QA)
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
            p = _git(prod, "merge", "--ff-only", sha)
            if p.returncode:
                motivo.append("a prod não avançou: " + (p.stderr or p.stdout).strip()[-200:])
                return False
        elif _git(prod, "merge-base", "--is-ancestor", candidato, "HEAD").returncode:
            return True                              # o candidato nunca entrou na prod: nada a desfazer
        elif not _desfazer(prod, candidato, sha):
            motivo.append("NÃO consegui desfazer: o código novo continua na main")
            return False
        rc = reiniciar_prod()
        if rc:
            motivo.append(f"reinício da prod saiu com {rc}")
        return rc == 0

    r = promover(candidato, sobe_qa=anotando(sobe_qa), saudavel_qa=anotando(saudavel_qa), sobe_prod=sobe_prod,
                 saudavel_prod=lambda: True, sha_prod=lambda: _head(prod))
    # reprovar exige motivo: queda (suíte estourou o tempo, QA não subiu) não é defeito do ramo (Felipe, 29/12/2026)
    if r["status"] == "reprovado_qa" and (quedas or not motivo):
        return {**r, "status": "hades", "motivo": "; ".join(quedas + motivo) or "caiu sem motivo"}
    return {**r, "motivo": "; ".join(motivo)}


def entregar(ramo: str, *, forcar: bool = False) -> dict:
    with open(_pasta() / "trava", "w") as trava:
        fcntl.flock(trava, fcntl.LOCK_EX)          # um por vez
        try:
            for _ in range(3):
                from . import limentino
                limentino.soltar_qa()                      # quem olhava o QA espera o teste acabar
                r = _uma_vez(ramo, forcar)
                # a main andou durante os testes (outro commit): o candidato ficou velho, testa de novo sobre ela
                prod = sdlc_prod() if ramo.startswith("sdlc:") else PROD
                if not (r["status"] == "revertido" and "não avançou" in r.get("motivo", "") and _head(prod) != r["anterior"]):
                    break
        except Exception as e:  # noqa: BLE001
            r = {"status": "hades", "motivo": f"{type(e).__name__}: {e}"[:300], "sha": "", "anterior": ""}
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


def _para_hades(ramo: str, card: str, motivo: str) -> None:
    """Espera no Hades e volta sozinho; o motivo atravessa com o Caronte, como todo erro."""
    pasta = _pasta() / "hades"
    pasta.mkdir(exist_ok=True)
    arq = pasta / (re.sub(r"[^\w.-]", "_", ramo) + ".json")
    arq.write_text(json.dumps({"ramo": ramo, "card": card, "quando": time.time()}), encoding="utf-8")
    try:
        from . import tartaro
        tartaro.registrar_erro(origem="jano", agente="jano", acao_origem=ramo,
                               erro_bruto=f"{ramo} foi para o Hades: {motivo}")
    except Exception:  # noqa: BLE001 — registrar nunca pode parar o porteiro
        pass


def _voltar_do_hades(agora: float | None = None) -> None:
    agora = agora or time.time()
    for arq in (_pasta() / "hades").glob("*.json"):
        if agora - arq.stat().st_mtime >= HADES_S:
            os.utime(arq, (agora, agora))                  # entra no fim da fila
            arq.replace(_pasta() / "fila" / arq.name)


def _avisar_card(card: str, r: dict) -> None:
    from . import sdlc_agente
    jira = sdlc_agente._jira()
    if r["status"] == "promovido":
        sdlc_agente.aplicar(card, jira)            # o commit já está na main: só fecha o card
        jira.comentar(card, "🚪 Jano: passou no QA e foi para a prod.")
    else:
        jira.comentar(card, f"🚪 Jano: não foi para a prod ({r['status']}). {r.get('motivo', '')}"[:900])


def leva() -> float:
    """Hora da última abertura do QA pelo Limentino: é quando o barco parte para Trinácia."""
    from . import limentino
    return limentino._ler("qa").get("agenda", 0)


def embarcou(pedido: dict) -> bool:
    """Card só vai se já estava pronto quando o barco partiu (Felipe, 24/12/2026). Ramo sem card passa direto."""
    partida = leva()
    return not pedido.get("card") or not partida or pedido.get("quando", 0) <= partida


def processar() -> int:
    from . import limentino
    feitos = 0
    _voltar_do_hades()
    fila = sorted((_pasta() / "fila").glob("*.json"), key=lambda p: p.stat().st_mtime)
    for arq in fila:
        pedido = json.loads(arq.read_text(encoding="utf-8"))
        if not embarcou(pedido):
            continue                               # fica na ilha até a próxima leva
        if not janela.aberta():
            break                                  # espera a janela de subida (gateway/janela.py)
        limentino.agendar()                        # com a fila cheia, o DEV e o QA abrem na hora deles
        r = entregar(pedido["ramo"])
        print(pedido["ramo"], r["status"], r.get("motivo", ""))
        try:
            if pedido.get("card"):
                _avisar_card(pedido["card"], r)
        finally:
            arq.unlink(missing_ok=True)
        if r["status"] == "hades":
            _para_hades(pedido["ramo"], pedido.get("card", ""), r.get("motivo", ""))
        feitos += 1
    return feitos


def main(argv: list[str]) -> int:
    if argv[:1] == ["entregar"] and len(argv) > 1:
        r = entregar(argv[1], forcar="--eu-mesmo" in argv)
        if r["status"] == "hades":
            _para_hades(argv[1], "", r.get("motivo", ""))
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
