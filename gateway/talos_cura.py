"""Exceção do Talos à regra de não fechar programa: reinicia o fseventsd inchado."""
import subprocess

from . import pegada, talos

COMANDO = ["sudo", "-n", "/usr/bin/killall", "fseventsd"]
_estado = {"medida": 0.0, "cura": 0.0}


def _rodar(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=30)


def curar(agora, mem, avisar, rodar=None):
    if mem["swap_gb"] < 4.0 or agora - _estado["medida"] < 300:
        return None
    _estado["medida"] = agora
    rodar = rodar or _rodar
    try:
        texto = rodar(["top", "-l", "1", "-o", "mem", "-n", "5", "-stats", "pid,mem,command"]).stdout
    except Exception:
        return None
    gb = next((g for _, nome, g in pegada.pegadas(texto) if nome == "fseventsd" and g >= 4.0), None)
    if gb is None or agora - _estado["cura"] < 3600:
        return None
    _estado["cura"] = agora
    ok = rodar(COMANDO).returncode == 0
    porque = f"fseventsd com {gb:.1f} GB e swap em {mem['swap_gb']:.1f} GB"
    resultado = "fseventsd reiniciado" if ok else "sem permissão para reiniciar o fseventsd"
    talos.registrar("regra", "fseventsd_inchado", "reiniciar_fseventsd" if ok else "nada", porque, resultado, mem, agora)
    if not ok:          # o grupo admin é só para o que pede ação
        avisar(f"🗿 Talos: {porque}. {resultado}.", key="talos_fseventsd", min_interval_s=3600)
    return resultado
