"""Proteção térmica do Talos (Felipe, 26/12/2026): se o Mac mini esquentar demais, fecha o Ollama e pausa a fila local.

Enquanto estiver em modo calor (`kv: talos_modo_calor`), a esteira SDLC usa o `agy` (Orchestrator Neon) só para
`gateway`, `sdlc` e `mac-mini` — nunca para Perseu (`investigador`), Orfeu (`falador`), Dédalo (`obsidian-graph`)
ou Pégaso (`pilulas`). Quando o chip esfriar de verdade e ficar estável, o Talos religa o Ollama e volta aos locais.
Desligar esta proteção: `db.kv_set("talos_calor_pausado", True)`.
"""
from __future__ import annotations

from . import audit, db, talos

TEMP_ENTRAR_C = 85.0        # fecha Ollama se ficar >= isto por ENTRAR_S seguidos
TEMP_SAIR_C = 65.0          # só religa Ollama se ficar <= isto por SAIR_S seguidos
ENTRAR_S = 120.0            # 2 min quentes evitam disparar em pico isolado
SAIR_S = 300.0              # 5 min frios evitam efeito sanfona (liga/desliga)
INTERVALO_LEITURA_S = 30.0
CHAVE = "talos_modo_calor"
PAUSADO = "talos_calor_pausado"

_estado: dict = {"leitura": 0.0, "temp": None, "quente_desde": None}


def zerar() -> None:
    _estado.update(leitura=0.0, temp=None, quente_desde=None)


def ativo() -> bool:
    st = db.kv_get(CHAVE)
    return bool(isinstance(st, dict) and st.get("ativo"))


def estado() -> dict:
    st = db.kv_get(CHAVE)
    if isinstance(st, dict) and st.get("ativo"):
        return dict(st)
    return {
        "ativo": False,
        "temp_c": _estado.get("temp"),
        "quente_desde": _estado.get("quente_desde"),
        "entrar_c": TEMP_ENTRAR_C,
        "sair_c": TEMP_SAIR_C,
        "pausado": bool(db.kv_get(PAUSADO)),
    }


def _ler_temperatura(agora: float, ler_temp=None) -> float | None:
    if _estado["leitura"] and 0.0 <= agora - _estado["leitura"] < INTERVALO_LEITURA_S:
        return _estado["temp"]
    fn = ler_temp or talos.temperatura
    t = fn()
    _estado["leitura"] = agora
    _estado["temp"] = t
    return t


def _restaurar_ollama(q, st: dict) -> None:
    if st.get("fechou_ollama") and hasattr(q, "ollama_up"):
        try:
            if not q.ollama_up():
                q._ollama_closed = True
        except Exception:  # noqa: BLE001
            q._ollama_closed = True
    q.resume()


def _entrar(q, agora: float, mem: dict, temp: float) -> str | None:
    from . import zeus_porta
    if not zeus_porta.pode("talos", "fechar Ollama: Mac muito quente"):
        return None
    if hasattr(q, "frear"):
        q.frear(teto=True)
    if hasattr(q, "aliviar_memoria"):
        q.aliviar_memoria()
    q.pause(close_ollama=True)
    db.kv_set(CHAVE, {
        "ativo": True,
        "desde": agora,
        "temp_c": temp,
        "frio_desde": None,
        "fechou_ollama": True,
        "entrar_c": TEMP_ENTRAR_C,
        "sair_c": TEMP_SAIR_C,
    })
    _estado["quente_desde"] = None
    porque = f"chip a {temp:.1f} °C (>= {TEMP_ENTRAR_C:.0f} °C por {int(ENTRAR_S // 60)} min)"
    resultado = "Ollama fechado e fila local pausada; esteira usa agy Orquestrador (só gateway/sdlc/mac-mini)"
    talos.registrar("regra", "mac_quente", "fechar_ollama", porque, resultado, mem, agora)
    audit.record("talos", "modo_calor_ativado", kind=f"{temp:.1f}C")
    return "fechou_ollama"


def _sair(q, agora: float, mem: dict, st: dict, temp: float | None, *, motivo_pausa: bool = False) -> str | None:
    from . import zeus_porta
    if not motivo_pausa and not zeus_porta.pode("talos", "religar Ollama: Mac esfriou"):
        return None
    _restaurar_ollama(q, st)
    db.kv_set(CHAVE, None)
    _estado["quente_desde"] = None
    if motivo_pausa:
        porque = "proteção térmica pausada manualmente (talos_calor_pausado)"
        regra = "calor_pausado"
        kind = "pausado"
    else:
        porque = f"chip a {temp:.1f} °C (<= {TEMP_SAIR_C:.0f} °C por {int(SAIR_S // 60)} min)"
        regra = "mac_esfriou"
        kind = f"{temp:.1f}C"
    resultado = "Ollama religado e modelos locais retomados"
    talos.registrar("regra", regra, "religar_ollama", porque, resultado, mem, agora)
    audit.record("talos", "modo_calor_desativado", kind=kind)
    return "pausado_restaurado" if motivo_pausa else "religou_ollama"


def ajustar(q, agora: float, mem: dict, *, ler_temp=None) -> str | None:
    """Chamado por `talos.cuidar`. Controla entrada/saída do modo calor com histerese."""
    st = db.kv_get(CHAVE)
    em_calor = isinstance(st, dict) and bool(st.get("ativo"))
    if db.kv_get(PAUSADO):
        _estado["quente_desde"] = None
        if em_calor:
            return _sair(q, agora, mem, st, _estado.get("temp"), motivo_pausa=True)
        return None

    temp = _ler_temperatura(agora, ler_temp=ler_temp)
    if temp is None:
        return None

    if not em_calor:
        if temp >= TEMP_ENTRAR_C:
            _estado["quente_desde"] = _estado["quente_desde"] or agora
            if agora - _estado["quente_desde"] < ENTRAR_S:
                return None
            return _entrar(q, agora, mem, temp)
        _estado["quente_desde"] = None
        return None

    st["temp_c"] = temp
    if temp <= TEMP_SAIR_C:
        st["frio_desde"] = st.get("frio_desde") or agora
        db.kv_set(CHAVE, st)
        if agora - st["frio_desde"] < SAIR_S:
            return None
        return _sair(q, agora, mem, st, temp)

    if st.get("frio_desde") is not None:
        st["frio_desde"] = None
    db.kv_set(CHAVE, st)
    return None
