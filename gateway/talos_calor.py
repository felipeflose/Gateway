"""Proteção térmica do Talos (Felipe, 26/12/2026): se o Mac mini esquentar demais, fecha o Ollama e pausa a fila local.

Enquanto estiver em modo calor (`kv: talos_modo_calor`), a esteira SDLC usa o `agy` (Orchestrator Neon) só para
`gateway`, `sdlc` e `mac-mini` — nunca para Perseu (`investigador`), Orfeu (`falador`), Dédalo (`obsidian-graph`)
ou Pégaso (`pilulas`). Quando o chip esfriar de verdade e ficar estável, o Talos religa o Ollama e volta aos locais.
Desligar esta proteção: `db.kv_set("talos_calor_pausado", True)`.
"""
from __future__ import annotations

from . import audit, db, talos

TEMP_ENTRAR_C = 94.0        # M4 opera em 84–90 °C sob carga local; fecha Ollama só em superaquecimento real (>= 94 °C por 2 min)
TEMP_SAIR_C = 76.0          # histerese real de 18 °C abaixo da entrada
MARGEM_FRIO_C = 2.0         # mantida por compatibilidade de API
SWAP_SAIR_GB = 4.5          # alinhado à meta de saúde do Talos (<= 4.5 GB)
LIVRE_SAIR_GB = 2.0         # acima da meta 1.5 GB do Talos
NIVEL_SAIR_MAX = 1          # pressão normal (macmem.NORMAL = 1)
ENTRAR_S = 120.0            # 2 min quentes evitam disparar em pico isolado
SAIR_S = 120.0              # 2 min estáveis evitam efeito sanfona (liga/desliga)
MAX_PAUSA_S = 900.0         # teto de 15 min: a fila local nunca pode ficar horas parada
TEMP_TETO_VOLTA_C = 85.0    # após MAX_PAUSA_S, volta se chip < 85 °C e memória fora de crítico
SWAP_TETO_VOLTA_GB = 4.5
LIVRE_TETO_VOLTA_GB = 1.5
INTERVALO_LEITURA_S = 30.0
REFORCAR_S = 60.0           # re-aplica pausa/fechamento se Ollama voltar vivo ou fila despausar após reinício
CHAVE = "talos_modo_calor"
CHAVE_MIN = "talos_calor_min_c"
PAUSADO = "talos_calor_pausado"

_estado: dict = {"leitura": 0.0, "temp": None, "quente_desde": None, "reforco": 0.0}


def zerar() -> None:
    _estado.update(leitura=0.0, temp=None, quente_desde=None, reforco=0.0)


def ativo() -> bool:
    st = db.kv_get(CHAVE)
    return bool(isinstance(st, dict) and st.get("ativo"))


def temp_recente() -> float | None:
    """Última temperatura lida pelo Talos sem bloquear o worker da fila."""
    t = _estado.get("temp")
    return float(t) if isinstance(t, (int, float)) and t > 0 else None


def min_registrada(temp: float | None = None) -> float | None:
    """Menor temperatura já registrada do chip (só desce, nunca sobe)."""
    salva = db.kv_get(CHAVE_MIN)
    salva_f = float(salva) if isinstance(salva, (int, float)) and salva > 0 else None
    candidatos = [x for x in (salva_f, temp) if isinstance(x, (int, float)) and x > 0]
    try:
        r = db.one("SELECT MIN(temp_c) AS mn FROM memoria_leituras WHERE temp_c IS NOT NULL AND temp_c > 0")
        if r and r.get("mn") is not None and float(r["mn"]) > 0:
            candidatos.append(float(r["mn"]))
    except Exception:  # noqa: BLE001
        pass
    if not candidatos:
        return None
    menor = round(min(candidatos), 1)
    if salva_f is None or menor < round(salva_f, 1):
        db.kv_set(CHAVE_MIN, menor)
    return menor


def temp_sair_c(temp: float | None = None) -> float:
    """Alvo de saída com histerese fixa realista (68 °C): evita travar a fila esperando temperatura de boot a frio."""
    min_registrada(temp)
    return TEMP_SAIR_C


def _limites(temp: float | None = None) -> dict:
    mn = min_registrada(temp)
    return {
        "entrar_c": TEMP_ENTRAR_C,
        "sair_c": TEMP_SAIR_C,
        "menor_temp_c": mn,
        "margem_frio_c": MARGEM_FRIO_C,
        "swap_sair_gb": SWAP_SAIR_GB,
        "livre_sair_gb": LIVRE_SAIR_GB,
        "nivel_sair_max": NIVEL_SAIR_MAX,
        "sair_s": SAIR_S,
        "max_pausa_s": MAX_PAUSA_S,
    }


def _pode_voltar(temp: float, mem: dict, *, limite_c: float | None = None) -> bool:
    """Volta aos modelos locais quando o chip saiu da zona quente e a memória está saudável."""
    if not isinstance(mem, dict):
        return False
    nivel, swap, livre = mem.get("nivel"), mem.get("swap_gb"), mem.get("livre_gb")
    if nivel is None or swap is None or livre is None:
        return False
    alvo = TEMP_SAIR_C if limite_c is None else limite_c
    return (
        temp <= alvo
        and float(swap) <= SWAP_SAIR_GB
        and float(livre) >= LIVRE_SAIR_GB
        and int(nivel) <= NIVEL_SAIR_MAX
    )


def _pode_voltar_por_teto(temp: float, mem: dict, agora: float, st: dict) -> bool:
    """Lei 'A fila nunca para': após MAX_PAUSA_S (30 min), retoma se chip < 80 °C e memória fora de crítico."""
    desde = st.get("desde")
    if desde is None or (agora - float(desde)) < MAX_PAUSA_S or not isinstance(mem, dict):
        return False
    nivel, swap, livre = mem.get("nivel"), mem.get("swap_gb"), mem.get("livre_gb")
    if nivel is None or swap is None or livre is None:
        return False
    return (
        temp < TEMP_TETO_VOLTA_C
        and float(swap) <= SWAP_TETO_VOLTA_GB
        and float(livre) >= LIVRE_TETO_VOLTA_GB
        and int(nivel) < 4
    )


def estado() -> dict:
    st = db.kv_get(CHAVE)
    lim = _limites()
    if isinstance(st, dict) and st.get("ativo"):
        return {**st, **lim}
    return {
        "ativo": False,
        "temp_c": _estado.get("temp"),
        "quente_desde": _estado.get("quente_desde"),
        **lim,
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
        **_limites(temp),
    })
    _estado["quente_desde"] = None
    porque = f"chip a {temp:.1f} °C (>= {TEMP_ENTRAR_C:.0f} °C por {int(ENTRAR_S // 60)} min)"
    resultado = "Ollama fechado e fila local pausada; esteira usa agy Orquestrador (só gateway/sdlc/mac-mini)"
    talos.registrar("regra", "mac_quente", "fechar_ollama", porque, resultado, mem, agora)
    audit.record("talos", "modo_calor_ativado", kind=f"{temp:.1f}C")
    return "fechou_ollama"


def _sair(q, agora: float, mem: dict, st: dict, temp: float | None, *, motivo_pausa: bool = False, motivo_teto: bool = False) -> str | None:
    from . import zeus_porta
    if not motivo_pausa and not zeus_porta.pode("talos", "religar Ollama: Mac esfriou"):
        return None
    _restaurar_ollama(q, st)
    if getattr(q, "_ollama_closed", False) or getattr(q, "_paused", False):
        # Ollama não subiu: mantém modo calor ativo para o Talos tentar religar novamente no próximo ciclo
        audit.record("talos", "modo_calor_falha_religar", status="error",
                     error="Ollama não subiu ao sair do modo calor; mantendo estado para nova tentativa")
        return "falhou_religar_ollama"
    db.kv_set(CHAVE, None)
    _estado["quente_desde"] = None
    if motivo_pausa:
        porque = "proteção térmica pausada manualmente (talos_calor_pausado)"
        regra = "calor_pausado"
        kind = "pausado"
    elif motivo_teto:
        minutos = int((agora - float(st.get("desde") or agora)) // 60)
        porque = (
            f"teto de pausa térmica ({minutos} min >= {int(MAX_PAUSA_S // 60)} min) com chip a {temp:.1f} °C "
            f"(< {TEMP_TETO_VOLTA_C:.0f} °C), swap {float(mem.get('swap_gb', 0.0)):.2f} GB e "
            f"livre {float(mem.get('livre_gb', 0.0)):.2f} GB"
        )
        regra = "calor_teto_pausa"
        kind = f"teto_{temp:.1f}C"
    else:
        alvo = st.get("sair_c") or temp_sair_c(temp)
        porque = (
            f"chip a {temp:.1f} °C (<= {float(alvo):.1f} °C), "
            f"swap {float(mem.get('swap_gb', 0.0)):.2f} GB (<= {SWAP_SAIR_GB:.1f} GB), "
            f"livre {float(mem.get('livre_gb', 0.0)):.2f} GB (>= {LIVRE_SAIR_GB:.1f} GB) "
            f"e pressão {mem.get('nome', mem.get('nivel'))} por {int(SAIR_S // 60)} min"
        )
        regra = "mac_esfriou"
        kind = f"{temp:.1f}C"
    resultado = "Ollama religado e modelos locais retomados"
    talos.registrar("regra", regra, "religar_ollama", porque, resultado, mem, agora)
    audit.record("talos", "modo_calor_desativado", kind=kind)
    return "pausado_restaurado" if motivo_pausa else "religou_ollama"


def _garantir_fechado(q, agora: float) -> bool:
    """Enquanto o modo calor estiver ativo (inclusive após reinício do Gateway), mantém a fila pausada e o Ollama fechado."""
    despausada = hasattr(q, "_paused") and not getattr(q, "_paused", False)
    ollama_vivo = False
    if hasattr(q, "ollama_up"):
        try:
            ollama_vivo = bool(q.ollama_up())
        except Exception:  # noqa: BLE001
            ollama_vivo = False
    if not despausada and not ollama_vivo:
        return False
    if _estado["reforco"] and 0.0 <= agora - _estado["reforco"] < REFORCAR_S:
        return False
    _estado["reforco"] = agora
    if hasattr(q, "frear"):
        q.frear(teto=True)
    if hasattr(q, "aliviar_memoria"):
        q.aliviar_memoria()
    q.pause(close_ollama=True)
    audit.record("talos", "modo_calor_reforcado", kind="ollama_vivo" if ollama_vivo else "fila_despausada")
    return True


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
    lim = _limites(temp)

    if not em_calor:
        ollama_ativo = True
        if hasattr(q, "ollama_up"):
            try:
                ollama_ativo = bool(q.ollama_up())
            except Exception:  # noqa: BLE001
                ollama_ativo = True
        if temp >= TEMP_ENTRAR_C and ollama_ativo:
            _estado["quente_desde"] = _estado["quente_desde"] or agora
            if agora - _estado["quente_desde"] < ENTRAR_S:
                return None
            return _entrar(q, agora, mem, temp)
        _estado["quente_desde"] = None
        return None

    st["temp_c"] = temp
    st.update(lim)
    if isinstance(mem, dict):
        st["swap_gb"] = mem.get("swap_gb")
        st["livre_gb"] = mem.get("livre_gb")
        st["nivel"] = mem.get("nivel")
    if _pode_voltar(temp, mem, limite_c=lim["sair_c"]):
        st["frio_desde"] = st.get("frio_desde") or agora
        db.kv_set(CHAVE, st)
        if agora - st["frio_desde"] < SAIR_S:
            return None
        return _sair(q, agora, mem, st, temp)
    if _pode_voltar_por_teto(temp, mem, agora, st):
        return _sair(q, agora, mem, st, temp, motivo_teto=True)

    if st.get("frio_desde") is not None:
        st["frio_desde"] = None
    db.kv_set(CHAVE, st)
    _garantir_fechado(q, agora)
    return None
