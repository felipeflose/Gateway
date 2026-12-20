"""🔥 Forja do Prometeu para os modelos da NVIDIA (Felipe, 19/12/2026).

"Colocar o Prometeu como responsável por testar esses modelos, e o Hércules pede os modelos para ajudar ele";
"por enquanto, os modelos da NVIDIA, só o Hércules e o Asclépio têm acesso".

- O Prometeu prova os candidatos a cada 30 min (gateway/prometeu.py, start_worker): um pedido curto que precisa usar
  ferramenta (necessidade "codigo", a do Hércules) e um que precisa responder JSON ("json", a do Asclépio). Mede se
  respondeu e em quanto tempo. Falha vai para o 🌋 Tártaro (origem "nvidia": o Hércules não persegue, não é código).
- Quem usa pede a lista com `armas(necessidade, quem)`: primeiro os que passaram na última prova, depois os sem prova,
  por último os que falharam (ainda servem de último recurso). Na mesma necessidade, a ordem de CANDIDATOS.
- Quem usa conta como foi com `relatar(...)`: um Kimi que trava no meio do trabalho já desce na lista de todos.
- Tudo fica no banco (tabela prometeu_nvidia_provas). Toda chamada à NVIDIA (prova ou trabalho) passa pela fila de
  IA, na pista expressa (gateway/nvidia.py). Este módulo não abre a fila: o Hércules e o Asclépio rodam em processos
  próprios (launchd), leem a lista no banco e pedem à fila pelo HTTP do Gateway.
"""
from __future__ import annotations

import logging
import threading
import time
import uuid

from . import db, nvidia

log = logging.getLogger("gateway.forja_nvidia")

ACESSO = ("hercules", "asclepio")
PELA_FILA = ACESSO + ("prometeu",)              # quem a fila deixa pedir modelo da NVIDIA (o Prometeu só para provar)
CANDIDATOS = [                                  # ordem de preferência quando todos estão bem
    "nvidia/moonshotai/kimi-k3.1-pro",
    "nvidia/qwen/qwen4-35b-a3b",
    "nvidia/z-ai/glm-5.3-flash",
]
NECESSIDADES = ("codigo", "json")
VALIDADE_S = 2 * 3600                           # prova mais velha que isso não conta
INTERVALO_S = 1800
ESPERA_PROVA_S = 90

DDL = """CREATE TABLE IF NOT EXISTS prometeu_nvidia_provas (
    prova_id TEXT PRIMARY KEY, modelo TEXT NOT NULL REFERENCES modelos(nome), necessidade TEXT NOT NULL,
    quem TEXT NOT NULL, ok BIGINT NOT NULL, segundos DOUBLE PRECISION, erro TEXT, criado_em DOUBLE PRECISION NOT NULL)"""


class SemAcesso(PermissionError):
    pass


def _tabela() -> None:
    db.execute(DDL)


def relatar(modelo: str, necessidade: str, quem: str, ok: bool, segundos: float | None = None,
            erro: str | None = None) -> None:
    """Grava como o modelo se saiu (prova do Prometeu ou uso de verdade). Falha vai para o Tártaro."""
    _tabela()
    db.garantir_modelo(modelo)
    db.execute("INSERT INTO prometeu_nvidia_provas(prova_id, modelo, necessidade, quem, ok, segundos, erro, criado_em) "
               "VALUES(?,?,?,?,?,?,?,?)", (uuid.uuid4().hex[:12], modelo, necessidade, quem, 1 if ok else 0,
                                          segundos, (erro or "")[:500] or None, time.time()))
    if not ok and "(pela fila" not in (erro or "") and "Gateway fora do ar" not in (erro or ""):     # falha da fila ou Gateway fora não é da NVIDIA
        try:
            from . import tartaro
            tartaro.registrar_erro(origem="nvidia", agente="prometeu", modelo=modelo,
                                   erro_bruto=f"NVIDIA {modelo} ({necessidade}, {quem}): {erro or 'falhou'}",
                                   capturar_infra=False)
        except Exception as e:                  # o Tártaro fora não pode derrubar quem relata
            log.warning("forja: não registrou no Tártaro: %s", e)


def _ultimas(agora: float) -> dict[tuple[str, str], dict]:
    _tabela()
    out: dict[tuple[str, str], dict] = {}
    for r in db.query("SELECT modelo, necessidade, quem, ok, segundos, erro, criado_em FROM prometeu_nvidia_provas "
                      "WHERE criado_em>? ORDER BY criado_em", (agora - VALIDADE_S,)):
        out[(r["modelo"], r["necessidade"])] = r          # fica a mais recente
    return out


def armas(necessidade: str, quem: str, agora: float | None = None) -> list[str]:
    """A lista em ordem para quem tem acesso. Ninguém mais recebe modelo da NVIDIA."""
    if quem not in ACESSO:
        raise SemAcesso(f"'{quem}' não tem acesso aos modelos da NVIDIA (só {', '.join(ACESSO)})")
    if necessidade not in NECESSIDADES:
        raise ValueError(f"necessidade '{necessidade}' desconhecida ({', '.join(NECESSIDADES)})")
    ult = _ultimas(agora or time.time())
    def grupo(m: str) -> int:
        r = ult.get((m, necessidade))
        return 1 if r is None else (0 if int(r["ok"]) else 2)
    return sorted(CANDIDATOS, key=lambda m: (grupo(m), CANDIDATOS.index(m)))


def _provar(modelo: str, necessidade: str) -> tuple[bool, float, str | None]:
    t0 = time.time()
    try:
        if necessidade == "codigo":
            msg = nvidia.conversar([{"role": "user", "content": "Leia o arquivo README.md usando a ferramenta ler."}],
                                   ferramentas=[nvidia.FERRAMENTAS[1]], timeout_s=ESPERA_PROVA_S, max_tokens=1024,
                                   modelo=modelo, quem="prometeu", titulo=f"prova de código: {modelo}")
            nomes = [((tc.get("function") or {}).get("name")) for tc in msg.get("tool_calls") or []]
            if "ler" not in nomes:
                return False, time.time() - t0, "não usou a ferramenta"
        else:
            out = nvidia.pedir_json("Qual é a capital do Brasil?", {"type": "object", "required": ["capital"]},
                                    timeout_s=ESPERA_PROVA_S, modelo=modelo, max_tokens=1024,
                                    quem="prometeu")
            if "bras" not in str(out.get("capital", "")).lower():
                return False, time.time() - t0, f"resposta errada: {out}"
        return True, time.time() - t0, None
    except Exception as e:
        return False, time.time() - t0, str(e)[:300]


def provar_todos() -> list[dict]:
    """Uma rodada de provas: cada candidato em cada necessidade."""
    if not nvidia.disponivel():
        return []
    out = []
    for m in CANDIDATOS:
        for nec in NECESSIDADES:
            ok, seg, erro = _provar(m, nec)
            relatar(m, nec, "prometeu", ok, seg, erro)
            out.append({"modelo": m, "necessidade": nec, "ok": ok, "segundos": round(seg, 1), "erro": erro})
    return out


def painel(agora: float | None = None) -> dict:
    agora = agora or time.time()
    ult = _ultimas(agora)
    return {
        "acesso": list(ACESSO),
        "armas": {nec: [{"modelo": m, **({k: ult[(m, nec)][k] for k in ("ok", "segundos", "erro", "criado_em", "quem")}
                                         if (m, nec) in ult else {"ok": None})}
                        for m in armas(nec, ACESSO[0], agora)] for nec in NECESSIDADES},
        "intervalo_min": INTERVALO_S // 60,
    }


_thread: threading.Thread | None = None


def start() -> threading.Thread | None:
    """Laço das provas (chamado pelo Prometeu dentro do Gateway)."""
    global _thread
    if _thread is not None and _thread.is_alive():
        return _thread

    def _laco() -> None:
        time.sleep(90)
        while True:
            try:
                provar_todos()
            except Exception as e:
                log.warning("forja NVIDIA: erro na rodada de provas: %s", e, exc_info=True)
            time.sleep(INTERVALO_S)

    _thread = threading.Thread(target=_laco, name="prometeu-forja-nvidia", daemon=True)
    _thread.start()
    return _thread

