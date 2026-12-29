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

ACESSO = ("hercules", "asclepio", "zeus", "sdlc")  # sdlc: 2ª camada oficial (Local → NVIDIA → agy)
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
LATENCIA_LENTA_S = 120.0                        # modelo NVIDIA que levou >2 min cede prioridade a modelos saudáveis rápidos

DDL = """CREATE TABLE IF NOT EXISTS prometeu_nvidia_provas (
    prova_id TEXT PRIMARY KEY, modelo TEXT NOT NULL REFERENCES modelos(nome), necessidade TEXT NOT NULL,
    quem TEXT NOT NULL, ok BIGINT NOT NULL, segundos DOUBLE PRECISION, erro TEXT, criado_em DOUBLE PRECISION NOT NULL)"""


class SemAcesso(PermissionError):
    pass


def _tabela() -> None:
    db.execute(DDL)


FALHAS_BANIR_SEGUIDAS = 2
FALHAS_BANIR_AMOSTRA_24H = 4


def _falha_local(erro: str | None) -> bool:
    """Falha do Gateway ou fila local: não deve culpar os modelos da NVIDIA nem poluir o Tártaro."""
    low = (erro or "").lower()
    return (
        "gateway fora do ar" in low
        or "sem fila para chegar" in low
        or "caller=" in low
        or "fila pausada" in low
        or "na fila sem a vez" in low
        or "gateway reiniciou" in low
    )


def _eh_timeout_erro(erro: str | None) -> bool:
    low = (erro or "").lower()
    return "timeout" in low or "timed out" in low or "não respondeu em" in low


def _ultimos_registros(modelo: str, agora: float, janela_s: float = 86400) -> list[dict]:
    _tabela()
    rows = db.query(
        "SELECT necessidade, quem, ok, segundos, erro, criado_em FROM prometeu_nvidia_provas "
        "WHERE modelo=? AND criado_em>? ORDER BY criado_em DESC",
        (modelo, agora - janela_s),
    )
    return [r for r in rows if int(r["ok"]) or not _falha_local(r.get("erro"))]


def _resumo_falhas(modelo: str, agora: float) -> dict:
    recs = _ultimos_registros(modelo, agora, janela_s=86400)
    recs_2h = [r for r in recs if float(r.get("criado_em") or 0) > agora - VALIDADE_S]

    falhas_seguidas = 0
    for r in recs_2h:
        if int(r["ok"]):
            break
        falhas_seguidas += 1

    ok_24 = sum(1 for r in recs if int(r["ok"]))
    falhas_24 = len(recs) - ok_24
    tot_24 = len(recs)
    taxa_24 = round(ok_24 / tot_24 * 100.0, 1) if tot_24 else 100.0
    timeouts_24 = sum(1 for r in recs if not int(r["ok"]) and _eh_timeout_erro(r.get("erro")))

    ult = _ultimas(agora)
    falhas_frescas = [
        nec for nec in NECESSIDADES
        if (modelo, nec) in ult and not int(ult[(modelo, nec)]["ok"])
    ]
    erros_txt = [str(r.get("erro") or "").strip() for r in recs if not int(r["ok"]) and str(r.get("erro") or "").strip()]
    pior = falhas_seguidas >= FALHAS_BANIR_SEGUIDAS or (tot_24 >= FALHAS_BANIR_AMOSTRA_24H and taxa_24 < 50.0)
    return {
        "falhas_seguidas": falhas_seguidas,
        "ok_24": ok_24,
        "falhas_24": falhas_24,
        "tot_24": tot_24,
        "taxa_24": taxa_24,
        "timeouts_24": timeouts_24,
        "falhas_frescas": falhas_frescas,
        "erros": erros_txt,
        "pior": pior,
    }


def esta_falhando_recente(modelo: str, agora: float | None = None) -> bool:
    """True se o modelo NVIDIA segue falhando na Forja (evita reabilitação prematura pelo ciclo 16 GB)."""
    res = _resumo_falhas(modelo, agora or time.time())
    return bool(res["pior"] or res["falhas_frescas"])


def _banidos_tartaro() -> set[str]:
    try:
        from . import tartaro
        return {str(m["model"]) for m in tartaro.modelos_no_tartaro(apenas_banidos=True) if m.get("model")}
    except Exception:
        return set()


def _sincronizar_tartaro(modelo: str, *, ok_atual: bool | None = None, agora: float | None = None) -> str | None:
    try:
        from . import tartaro
        ts = agora or time.time()
        res = _resumo_falhas(modelo, ts)
        if res["pior"]:
            topo_err = (res["erros"] or ["falha na Forja NVIDIA"])[0]
            cat, _sev, _mot = tartaro.classificar_erro(topo_err, origem="nvidia")
            erros_comuns = list(dict.fromkeys(e[:120] for e in res["erros"]))[:5]
            if res["falhas_seguidas"] >= FALHAS_BANIR_SEGUIDAS:
                motivo = f"{res['falhas_seguidas']} falhas seguidas na Forja NVIDIA ({cat}): {topo_err[:180]}"
            else:
                motivo = f"Taxa 24h na Forja NVIDIA em {res['taxa_24']}% ({res['ok_24']} ok / {res['falhas_24']} falhas)"
            tartaro.banir_modelo(
                modelo,
                motivo=motivo,
                categoria_principal=cat,
                agente_afetado="prometeu",
                falhas_24h=res["falhas_24"],
                timeouts_24h=res["timeouts_24"],
                taxa_ok_7d=res["taxa_24"],
                erros_comuns=erros_comuns,
                status="banido",
            )
            return "banido"
        if ok_atual is not False and not res["falhas_frescas"] and res["ok_24"] > 0:
            row = db.one("SELECT status FROM tartaro_modelos WHERE model=?", (modelo,))
            if row and row.get("status") == "banido":
                tartaro.reabilitar_modelo(modelo, motivo="Recuperado na Forja NVIDIA (sem falhas recentes)")
                return "reabilitado"
    except Exception as e:
        log.warning("forja: não sincronizou tartaro_modelos para %s: %s", modelo, e)
    return None


def sincronizar_tartaro(agora: float | None = None) -> dict[str, str]:
    """Sincroniza todos os candidatos NVIDIA da Forja com `tartaro_modelos`."""
    ts = agora or time.time()
    out: dict[str, str] = {}
    for m in CANDIDATOS:
        acao = _sincronizar_tartaro(m, agora=ts)
        if acao:
            out[m] = acao
    return out


def relatar(modelo: str, necessidade: str, quem: str, ok: bool, segundos: float | None = None,
            erro: str | None = None) -> None:
    """Grava como o modelo se saiu (prova do Prometeu ou uso de verdade). Falha real vai para o Tártaro."""
    _tabela()
    db.garantir_modelo(modelo)
    agora = time.time()
    db.execute("INSERT INTO prometeu_nvidia_provas(prova_id, modelo, necessidade, quem, ok, segundos, erro, criado_em) "
               "VALUES(?,?,?,?,?,?,?,?)", (uuid.uuid4().hex[:12], modelo, necessidade, quem, 1 if ok else 0,
                                          segundos, (erro or "")[:500] or None, agora))
    if not ok and _falha_local(erro):        # Gateway fora do ar ou fila indisponível não é culpa da NVIDIA
        return
    if not ok:
        try:
            from . import tartaro
            tartaro.registrar_erro(origem="nvidia", agente="prometeu", modelo=modelo,
                                   acao_origem=f"nvidia:{necessidade}", solicitante=quem.split(":")[0],
                                   erro_bruto=f"NVIDIA {modelo} ({necessidade}, {quem}): {erro or 'falhou'}",
                                   capturar_infra=False)
        except Exception as e:                  # o Tártaro fora não pode derrubar quem relata
            log.warning("forja: não registrou no Tártaro: %s", e)
    _sincronizar_tartaro(modelo, ok_atual=ok, agora=agora)


def _ultimas(agora: float) -> dict[tuple[str, str], dict]:
    _tabela()
    out: dict[tuple[str, str], dict] = {}
    for r in db.query("SELECT modelo, necessidade, quem, ok, segundos, erro, criado_em FROM prometeu_nvidia_provas "
                      "WHERE criado_em>? ORDER BY criado_em", (agora - VALIDADE_S,)):
        if not int(r["ok"]) and _falha_local(r.get("erro")):
            continue
        out[(r["modelo"], r["necessidade"])] = r          # fica a mais recente
    return out


def armas(necessidade: str, quem: str, agora: float | None = None) -> list[str]:
    """A lista em ordem para quem tem acesso. Ninguém mais recebe modelo da NVIDIA."""
    if quem not in ACESSO:
        raise SemAcesso(f"'{quem}' não tem acesso aos modelos da NVIDIA (só {', '.join(ACESSO)})")
    if necessidade not in NECESSIDADES:
        raise ValueError(f"necessidade '{necessidade}' desconhecida ({', '.join(NECESSIDADES)})")
    ult = _ultimas(agora or time.time())
    banidos = _banidos_tartaro()
    def grupo(m: str) -> int:
        r = ult.get((m, necessidade))
        return 1 if r is None else (0 if int(r["ok"]) else 2)
    def lento(m: str) -> int:
        r = ult.get((m, necessidade))
        return 1 if (r is not None and int(r["ok"]) and float(r.get("segundos") or 0.0) > LATENCIA_LENTA_S) else 0
    return sorted(CANDIDATOS, key=lambda m: (grupo(m), 1 if m in banidos else 0, lento(m), CANDIDATOS.index(m)))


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


COOLDOWN_BANIDO_S = 6 * 3600
COOLDOWN_MORTO_S = 12 * 3600


def _cooldown_banido_ativo(modelo: str, agora: float) -> bool:
    """True se o modelo está banido no Tártaro e foi provado há menos tempo que o cooldown."""
    _tabela()
    res = _resumo_falhas(modelo, agora)
    cd = COOLDOWN_MORTO_S if (res["ok_24"] == 0 and res["falhas_24"] >= 4) else COOLDOWN_BANIDO_S
    ult = db.one("SELECT MAX(criado_em) AS ts FROM prometeu_nvidia_provas WHERE modelo=?", (modelo,))
    ult_ts = float((ult or {}).get("ts") or 0.0)
    return bool(ult_ts and (agora - ult_ts) < cd)


def provar_todos(*, respeitar_cooldown: bool = False, agora: float | None = None) -> list[dict]:
    """Uma rodada de provas: cada candidato em cada necessidade (respeita cooldown de modelos banidos quando pedido)."""
    if not nvidia.disponivel():
        return []
    ts = agora or time.time()
    banidos = _banidos_tartaro() if respeitar_cooldown else set()
    out = []
    for m in CANDIDATOS:
        if respeitar_cooldown and m in banidos:
            if _cooldown_banido_ativo(m, ts):
                continue
            # Modelo banido em janela de reteste: prova primeiro 'json' (1 chamada leve) antes de arriscar 'codigo'
            ok_j, seg_j, erro_j = _provar(m, "json")
            relatar(m, "json", "prometeu", ok_j, seg_j, erro_j)
            out.append({"modelo": m, "necessidade": "json", "ok": ok_j, "segundos": round(seg_j, 1), "erro": erro_j})
            if not ok_j:
                continue
            time.sleep(1.0)
            ok_c, seg_c, erro_c = _provar(m, "codigo")
            relatar(m, "codigo", "prometeu", ok_c, seg_c, erro_c)
            out.append({"modelo": m, "necessidade": "codigo", "ok": ok_c, "segundos": round(seg_c, 1), "erro": erro_c})
            continue
        for nec in NECESSIDADES:
            ok, seg, erro = _provar(m, nec)
            relatar(m, nec, "prometeu", ok, seg, erro)
            out.append({"modelo": m, "necessidade": nec, "ok": ok, "segundos": round(seg, 1), "erro": erro})
            if respeitar_cooldown:
                time.sleep(1.0)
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
                provar_todos(respeitar_cooldown=True)
            except Exception as e:
                log.warning("forja NVIDIA: erro na rodada de provas: %s", e, exc_info=True)
            time.sleep(INTERVALO_S)

    _thread = threading.Thread(target=_laco, name="prometeu-forja-nvidia", daemon=True)
    _thread.start()
    return _thread

