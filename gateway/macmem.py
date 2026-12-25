"""Guardião de memória do Mac: lê a pressão de memória do macOS e diz se cabe mais um modelo.

Mac de 16 GB com Ollama + OpenMetadata (Java) + apps: se a pressão chega a "crítica", o WindowServer
trava comprimindo memória (aconteceu em 25/11/2026). A fila consulta isto antes de carregar modelo.
"""
from __future__ import annotations

import os
import re
import signal
import subprocess
import time

NORMAL, AVISO, CRITICO = 1, 2, 4
_cache: dict = {"t": 0.0, "v": None}


def ativo() -> bool:
    """GATEWAY_MEM_GUARD=0 desliga (testes)."""
    return os.environ.get("GATEWAY_MEM_GUARD", "1") != "0"


def _sysctl(name: str) -> int:
    try:
        return int(subprocess.run(["sysctl", "-n", name], capture_output=True, text=True, timeout=3).stdout.strip())
    except Exception:  # noqa: BLE001
        return 0


def estado(max_age_s: float = 3.0) -> dict:
    """{'nivel': 1|2|4, 'nome', 'total_gb', 'livre_gb' (free+inactive+purgeable+speculative), 'swap_gb', 'wired_gb'}."""
    if _cache["v"] and time.time() - _cache["t"] < max_age_s:
        return _cache["v"]
    nivel = _sysctl("kern.memorystatus_vm_pressure_level") or NORMAL
    total = _sysctl("hw.memsize")
    pages: dict[str, int] = {}
    page = 16384
    try:
        out = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=3).stdout
        m = re.search(r"page size of (\d+)", out)
        page = int(m.group(1)) if m else page
        for k, v in re.findall(r"^(Pages [^:]+):\s+(\d+)", out, re.M):
            pages[k] = int(v)
    except Exception:  # noqa: BLE001
        pass
    livre = sum(pages.get(k, 0) for k in ("Pages free", "Pages inactive", "Pages purgeable", "Pages speculative"))
    swap = 0.0
    try:
        s = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True, timeout=3).stdout
        m = re.search(r"used = ([\d.]+)M", s)
        swap = float(m.group(1)) / 1024 if m else 0.0
    except Exception:  # noqa: BLE001
        pass
    v = {
        "nivel": nivel, "nome": {NORMAL: "normal", AVISO: "aviso", CRITICO: "crítico"}.get(nivel, str(nivel)),
        "total_gb": round(total / 2**30, 1), "livre_gb": round(livre * page / 2**30, 2),
        "wired_gb": round(pages.get("Pages wired down", 0) * page / 2**30, 2), "swap_gb": round(swap, 2),
    }
    _cache.update(t=time.time(), v=v)
    return v


def cabe(precisa_gb: float, ja_carregado_gb: float = 0.0) -> tuple[bool, dict]:
    """Cabe carregar um modelo de `precisa_gb`? `ja_carregado_gb` = modelos que serão ejetados antes."""
    e = estado(max_age_s=0)
    if e["nivel"] >= CRITICO:
        return False, e
    swap = float(e.get("swap_gb") or 0.0)
    # Com swap pesado (>=4.5 GB), barra modelos grandes (>5 GB) para não travar o Mac de 16 GB
    if swap >= 4.5 and precisa_gb > 5.0:
        return False, e
    folga = 1.5 if e["nivel"] < AVISO else 2.5  # GB que o sistema precisa respirar
    if swap >= 2.0:
        folga += min(2.0, (swap - 1.5) * 0.6)
    return e["livre_gb"] + ja_carregado_gb - folga >= precisa_gb, e


def encerrar_modelos() -> int:
    """Encerra os processos que seguram modelo do Ollama (`llama-server` filho do `ollama serve`). O Ollama continua de pé e
    abre outro no próximo pedido. Usado só pelo freio, quando o corte normal não respondeu."""
    if not ativo():
        return 0          # nos testes, nunca toca no Ollama de verdade
    from . import zeus_porta
    if not zeus_porta.pode("talos", "soltar modelo: o corte normal não respondeu"):
        return 0
    n = 0
    try:
        linhas = subprocess.run(["ps", "-Ao", "pid=,ppid=,command="], capture_output=True, text=True, timeout=10).stdout.splitlines()
        procs = [(int(p[0]), int(p[1]), p[2]) for p in (x.split(None, 2) for x in linhas) if len(p) == 3]
        servidores = {pid for pid, _, c in procs if re.search(r"/ollama serve\b", c)}
        for pid, pai, comando in procs:
            if pai in servidores and re.search(r"/llama-server\s", comando):
                os.kill(pid, signal.SIGKILL)
                n += 1
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return n
