"""Memória real de cada processo, contando o que foi para o swap."""
import re
import subprocess

LINHA = re.compile(r"^\s*(\d+)\s+(\d+(?:\.\d+)?)([BKMG])[+-]?\s+(.+?)\s*$", re.M)
EM_GB = {"B": 1 / 2**30, "K": 1 / 2**20, "M": 1 / 2**10, "G": 1}
_estado = {"t": 0.0}


def pegadas(texto):
    r = [(int(p), nome, round(float(v) * EM_GB[u], 2)) for p, v, u, nome in LINHA.findall(texto)]
    return sorted(r, key=lambda x: -x[2])


def frase(texto, limite_gb=4.0):
    for pid, nome, gb in pegadas(texto):
        if gb >= limite_gb and not re.search(r"ollama|llama-server", nome, re.I):
            return (f"🗿 Talos: {nome} (PID {pid}) está ocupando {gb:.1f} GB de memória, contando o que foi para o swap. "
                    "Nada foi fechado.")
    return None


def _top():
    return subprocess.run(["top", "-l", "1", "-o", "mem", "-n", "5", "-stats", "pid,mem,command"],
                          capture_output=True, text=True, timeout=30).stdout


def vigiar(agora, avisar, rodar=None):
    if agora - _estado["t"] < 300:
        return None
    _estado["t"] = agora
    try:
        texto = (rodar or _top)()
    except Exception:
        return None
    f = frase(texto)
    if f:
        avisar(f, key="pegada_culpado", min_interval_s=21600)
    return f
