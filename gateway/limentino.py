"""🚪 Limentino, o deus da soleira, sub-agente do Jano: liga e desliga o dev e o QA conforme alguém precisa. Sem IA.

python -m gateway.limentino ligar qa <quem>     → liga (ou renova o uso) por 30 min
python -m gateway.limentino desligar qa <quem>  → desliga se ninguém mais estiver usando
python -m gateway.limentino status
O QA sobe com uma cópia dos dados da prod. WhatsApp, Jira, agentes e Ollama ficam só na prod.
"""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

from . import ambiente, jano

USO_S = 1800
QA_DE_VERDADE = Path.home() / "Gateway-qa"      # fora dele (testes) nenhum banco é tocado
AMBS = ("qa", "dev")
AGENDA = {"qa": 7200, "dev": 2700}      # dev a cada 45 min casa com JANELA_DRENO_S (zero buraco morto entre partidas)


def pasta(amb: str) -> Path:
    if amb not in AMBS:
        raise ValueError(f"ambiente inválido: {amb!r} (só {' ou '.join(AMBS)}; a prod não se liga nem desliga por aqui)")
    return jano.QA if amb == "qa" else Path.home() / "Gateway-dev"


def _arq(amb: str) -> Path:
    p = jano._pasta() / "ambientes"
    p.mkdir(exist_ok=True)
    return p / f"{amb}.json"


def _ler(amb: str) -> dict:
    try:
        return json.loads(_arq(amb).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"pid": 0, "usos": {}}


def _gravar(amb: str, est: dict) -> None:
    _arq(amb).write_text(json.dumps(est), encoding="utf-8")


def _sh(*cmd) -> str:
    # no launchd o PATH é curto (lsof mora em /usr/sbin): sem isto o Jano quebrava no meio da rodada
    env = {**os.environ, "PATH": os.environ.get("PATH", "") + ":/usr/sbin:/usr/bin:/bin"}
    return subprocess.run(cmd, capture_output=True, text=True, env=env).stdout


def _e_meu(amb: str, pid: int) -> bool:
    """Só é o ambiente se o processo é um Gateway rodando DENTRO da pasta dele (nunca mata a prod nem um PID reusado)."""
    if not pid or "gateway.main" not in _sh("ps", "-o", "command=", "-p", str(pid)):
        return False
    cwd = [ln[1:] for ln in _sh("lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn").splitlines() if ln.startswith("n")]
    return bool(cwd) and os.path.realpath(cwd[0]) == os.path.realpath(pasta(amb))


def _env(amb: str) -> dict:
    arq = pasta(amb) / ".env"
    env = dict(ln.split("=", 1) for ln in arq.read_text(encoding="utf-8").splitlines()
               if "=" in ln and not ln.startswith("#"))
    porta, banco = ambiente.AMBIENTES[amb]
    if (ambiente.ambiente(env) != amb or banco not in env.get("GATEWAY_DB_URL", "")
            or int(env.get("GATEWAY_PORT") or 0) != porta):
        raise RuntimeError(f"o .env de {amb} não é de {amb}: não ligo nada")
    return env


def copiar_dados() -> str:
    """Refaz o banco do QA como cópia da prod. A prod só é lida. Pedido pendente vira cancelado na cópia."""
    if jano.QA != QA_DE_VERDADE:
        return ""
    passos = ("set -o pipefail; dropdb --force --if-exists gateway_qa_db && createdb gateway_qa_db && "
              "pg_dump --no-owner gateway_db | psql -q -v ON_ERROR_STOP=1 -d gateway_qa_db >/dev/null && "
              "psql -q -v ON_ERROR_STOP=1 -d gateway_qa_db -c "
              "\"UPDATE ai_tasks SET status='cancelled' WHERE status IN ('queued','running')\"")
    p = subprocess.run(["bash", "-c", passos], capture_output=True, text=True, timeout=1200)
    return "" if p.returncode == 0 else (p.stderr or "a cópia falhou").strip()[-300:]


def _porta_ocupada(porta: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", porta)) == 0


def _subir(amb: str, est: dict) -> str:
    if _e_meu(amb, est.get("pid", 0)):
        return ""
    _env(amb)
    porta = ambiente.AMBIENTES[amb][0]
    if _porta_ocupada(porta):
        return f"porta {porta} já ocupada por outro processo"
    if amb == "qa" and (erro := copiar_dados()):
        return f"não copiei os dados da prod: {erro}"
    (pasta(amb) / "logs").mkdir(exist_ok=True)
    with open(pasta(amb) / "logs" / f"{amb}.log", "w") as log:
        proc = subprocess.Popen([str(jano.PY), "-m", "gateway.main"], cwd=str(pasta(amb)), env=jano._env_de(pasta(amb)),
                                stdout=log, stderr=log, start_new_session=True)
    est["pid"] = proc.pid
    for _ in range(90):
        if _porta_ocupada(porta):
            return ""
        if proc.poll() is not None:
            break
        time.sleep(1)
    return f"{amb} não respondeu na porta {porta}: veja logs/{amb}.log"


def _descer(amb: str, est: dict) -> None:
    pid = est.get("pid", 0)
    from . import zeus_porta
    if _e_meu(amb, pid) and zeus_porta.pode("limentino", f"desligar o ambiente {amb}"):
        os.kill(pid, signal.SIGTERM)
        for _ in range(20):
            if not _e_meu(amb, pid):
                break
            time.sleep(1)
        else:
            os.kill(pid, signal.SIGKILL)
    est["pid"] = 0


def _trava(amb: str) -> Path:
    """O QA usa a trava da entrega (ninguém liga no meio de um teste); o DEV tem a dele e não espera entrega."""
    return jano._pasta() / ("trava" if amb == "qa" else "trava-dev")


@contextlib.contextmanager
def _vez(amb: str = "qa"):
    with open(_trava(amb), "w") as trava:
        fcntl.flock(trava, fcntl.LOCK_EX)
        yield


def ligar(amb: str, quem: str, segundos: int = USO_S) -> dict:
    pasta(amb)
    with _vez(amb):
        est = _ler(amb)
        erro = _subir(amb, est)
        if not erro:
            est["usos"][quem] = time.time() + segundos
        _gravar(amb, est)
    return {"ok": not erro, "amb": amb, "url": f"http://127.0.0.1:{ambiente.AMBIENTES[amb][0]}/", "erro": erro}


def _prazo(amb: str, est: dict) -> dict:
    """O Zeus escolheu quanto o DEV fica aberto nesta partida: vale o dele no uso da agenda.
    Sem trava de propósito: quem chama a leva é a esteira, e ela não espera a entrega do Jano."""
    from . import leva           # importado aqui: a leva lê a agenda deste módulo
    decidida = leva.atual() if amb == "dev" else {}
    if decidida and "agenda" in est["usos"]:
        est["usos"]["agenda"] = decidida["partida"] + leva.segundos("dev")
    return est


def desligar(amb: str, quem: str) -> dict:
    pasta(amb)
    with _vez(amb):
        est = _ler(amb)
        est["usos"].pop(quem, None)
        if not est["usos"]:
            _descer(amb, est)
        _gravar(amb, est)
    return {"ok": True, "amb": amb, "ligado": bool(est["pid"]), "em_uso_por": sorted(est["usos"])}


def agendar(agora: float | None = None, ambs: tuple = AMBS) -> None:
    """Dev de hora em hora e QA a cada 2 horas, por USO_S. A hora é anotada antes: se falhar, só tenta na próxima."""
    if jano.QA != QA_DE_VERDADE:
        return
    agora = agora or time.time()
    for amb, cada in AGENDA.items():
        if amb not in ambs:
            continue
        with _vez(amb):
            est = _ler(amb)
            if agora - est.get("agenda", 0) < cada:
                continue
            est["agenda"] = agora
            _gravar(amb, est)
        from . import leva           # importado aqui: a leva lê a agenda deste módulo
        r = ligar(amb, "agenda", leva.segundos(amb) if amb == "qa" else USO_S)   # fora da trava: ligar() pega a mesma
        if not r["ok"]:
            print(f"limentino: não abri o {amb}: {r['erro']}")
    fechar(agora, ambs)          # a janela vence na hora dela, mesmo com a fila do Jano cheia


def varrer(agora: float | None = None) -> None:
    """Chamado pelo launchd do Jano: uso vencido sai, e ambiente sem uso é desligado."""
    agora = agora or time.time()
    agendar(agora)
    fechar(agora)


def relogio() -> None:
    """O Gateway chama de 30 em 30 s: o DEV abre e fecha na hora dele, com o Jano entregando ou não."""
    if jano.QA == QA_DE_VERDADE:
        agendar(ambs=("dev",))


def _com_o_jano() -> bool:
    """A entrega está usando o QA agora?"""
    with open(_trava("qa"), "a") as trava:
        try:
            fcntl.flock(trava, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return True
    return False


def fechar(agora: float, ambs: tuple = AMBS) -> None:
    for amb in ambs:
        with _vez(amb):
            est = _prazo(amb, _ler(amb))
            est["usos"] = {q: t for q, t in est["usos"].items() if t > agora}
            if est["pid"] and not est["usos"]:
                _descer(amb, est)
            _gravar(amb, est)


def soltar_qa() -> None:
    """Antes de testar uma entrega, o QA de quem está olhando sai da porta. Quem chama já tem a trava."""
    est = _ler("qa")
    if est["pid"]:
        _descer("qa", est)
        _gravar("qa", est)
    if jano.QA == QA_DE_VERDADE:
        # o Gateway do QA regrava os próprios manuais; é gerado, e sujo o Jano recusaria toda entrega
        jano._git(jano.QA, "checkout", "-q", "--", "docs/playbooks", "docs/diagramas")


def retomar_qa() -> None:
    est = _ler("qa")
    if any(t > time.time() for t in est["usos"].values()):
        _subir("qa", est)
        _gravar("qa", est)


def status() -> dict:
    out = {}
    for amb in AMBS:
        est = _prazo(amb, _ler(amb))
        out[amb] = {"porta": ambiente.AMBIENTES[amb][0], "ligado": _e_meu(amb, est["pid"]),
                    "proximo": round(est["agenda"] + AGENDA[amb]) if est.get("agenda") else 0,
                    "usos": {q: round(t) for q, t in est["usos"].items() if t > time.time()}}
    out["qa"]["ocupado"] = _com_o_jano()
    from . import leva           # importado aqui: a leva lê a agenda deste módulo
    decidida = leva.atual()
    if decidida:
        out["dev"]["leva"] = decidida["quantos"]
        out["dev"]["janela"] = leva.segundos("dev")
    return out


def main(argv: list[str]) -> int:
    if argv[:1] == ["status"]:
        print(json.dumps(status()))
        return 0
    if len(argv) == 3 and argv[0] in ("ligar", "desligar"):
        r = (ligar if argv[0] == "ligar" else desligar)(argv[1], argv[2])
        print(json.dumps(r, ensure_ascii=False))
        return 0 if r["ok"] else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
