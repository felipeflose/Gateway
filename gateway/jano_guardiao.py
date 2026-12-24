"""🚪 Jano no Panteão: o rosto de agente do porteiro (gateway/jano.py), como os outros guardiões.

Aqui só se observa e relata. Quem decide o que vai para a prod é a regra fixa de `jano.py` e `promover.py`.
"""
from __future__ import annotations

import json
import logging
import threading
import time

from . import atlas, config, jano, jano_zelo, panteao

log = logging.getLogger("gateway.jano")
AGENTE = "jano"
INTERVALO_PADRAO = 300
FILA_PARADA_S = 3600
_worker: threading.Thread | None = None


def _ler_json(arq) -> dict | None:
    try:
        return json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def historico() -> list[dict]:
    arq = config.DATA_DIR / "jano" / "historico.jsonl"
    if not arq.is_file():
        return []
    out = []
    for linha in arq.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(linha))
        except ValueError:
            pass
    return out


def fila() -> list[dict]:
    pasta = config.DATA_DIR / "jano" / "fila"
    return [p for p in (_ler_json(a) for a in sorted(pasta.glob("*.json"))) if p]


def _commit(pasta) -> str:
    return jano._git(pasta, "rev-parse", "HEAD").stdout.strip() if pasta.is_dir() else ""


ARVORE_VAZIA = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"


def _linhas(*args) -> tuple[int, int]:
    """(somadas, tiradas) de um `git diff --numstat` na prod; arquivo binário não conta."""
    mais = menos = 0
    for linha in jano._git(jano.PROD, "diff", "--numstat", *args).stdout.splitlines():
        a, m = linha.split("\t")[:2]
        if a.isdigit():
            mais, menos = mais + int(a), menos + int(m)
    return mais, menos


def quadro_de_ramos() -> dict:
    """Ramos, linhas no QA e o veredito do QA por entrega (o fluxo não usa PR: aprovar é passar no QA)."""
    git = lambda *a: jano._git(jano.PROD, *a).stdout.splitlines()  # noqa: E731
    fora = []
    for linha in git("branch", "--no-merged", "main", "--sort=-committerdate",
                     "--format=%(refname:short)|%(committerdate:unix)"):
        nome, quando = linha.rsplit("|", 1)
        mais, menos = _linhas(f"main...{nome}")
        fora.append({"ramo": nome, "quando": int(quando), "somadas": mais, "tiradas": menos,
                     "commits": int((git("rev-list", "--count", f"main..{nome}") or ["0"])[0])})
    hist = historico()
    mais, menos = _linhas("main", "qa")
    return {
        "ramos_total": len(git("branch", "--format=%(refname:short)")),
        "ramos_fora": fora,
        "qa_linhas": _linhas(ARVORE_VAZIA, "qa")[0],
        "qa_linhas_py": _linhas(ARVORE_VAZIA, "qa", "--", "*.py")[0],
        "qa_a_mais": mais,
        "qa_a_menos": menos,
        "aprovadas": sum(h.get("status") == "promovido" for h in hist),
        "reprovadas": sum(h.get("status") != "promovido" for h in hist),
        "entregas": hist[-15:][::-1],
    }


def coletar_saude(agora: float | None = None) -> dict:
    agora = agora or time.time()
    hist, pendentes = historico(), fila()
    dia = [h for h in hist if h.get("quando", 0) >= agora - 86400]
    semana = [h for h in hist if h.get("quando", 0) >= agora - 7 * 86400]
    return {
        "ligado": jano.ativo(),
        "qa_existe": (jano.QA / ".env").is_file(),
        "prod_commit": _commit(jano.PROD)[:8],
        "qa_commit": _commit(jano.QA)[:8],
        "fila": len(pendentes),
        "fila_mais_antiga_s": round(agora - min((p.get("quando", agora) for p in pendentes if jano.embarcou(p)), default=agora)),
        "entregas_24h": len(dia),
        "entregas_7d": len(semana),
        "promovidas_7d": sum(h.get("status") == "promovido" for h in semana),
        "reprovadas_7d": sum(h.get("status") == "reprovado_qa" for h in semana),
        "revertidas_7d": sum(h.get("status") == "revertido" for h in semana),
        "prod_caida_7d": sum(h.get("status") == "prod_caida" for h in semana),
        "ultimas": hist[-10:][::-1],
    }


def slos_agente(saude: dict | None = None) -> dict:
    s = saude or coletar_saude()
    return panteao.avaliar_slos([
        panteao.slo("ja_ligado", "Porteiro ligado", "sim" if s["ligado"] else "não", "", "sim", s["ligado"], critica=True),
        panteao.slo("ja_qa", "QA configurado", "sim" if s["qa_existe"] else "não", "", "sim", s["qa_existe"], critica=True),
        panteao.slo("ja_fila", "Pedido mais antigo na fila", s["fila_mais_antiga_s"], "s", "< 3600",
                    s["fila_mais_antiga_s"] < FILA_PARADA_S),
        panteao.slo("ja_prod", "Prod caída por entrega (7d)", s["prod_caida_7d"], "", "= 0", s["prod_caida_7d"] == 0,
                    critica=True),
        panteao.slo("ja_revertidas", "Entregas desfeitas (7d)", s["revertidas_7d"], "", "<= 1", s["revertidas_7d"] <= 1),
    ])


def rodar_ciclo() -> dict:
    """Ronda: cuida da fila e dos ramos e confere as metas. Não promove nada (isso é do launchd do porteiro)."""
    if jano.ativo() and config.ROOT.resolve() == jano.PROD.resolve():       # só a ronda da prod mexe no repositório
        jano_zelo.refazer(historico())
        jano_zelo.limpar({p.get("ramo", "") for p in fila()})
        from . import viagem
        try:
            viagem.ronda()                    # rótulo da ilha no card e tempos (não derruba a ronda)
        except Exception as e:  # noqa: BLE001
            log.warning("viagem dos cards: %s", e)
    s = coletar_saude()
    av = slos_agente(s)
    ruins = [x["nome"] for x in av["violados"]]
    panteao.marcar_passo(AGENTE, "vigiando", "prod", "Metas em dia" if not ruins else "Fora da meta: " + ", ".join(ruins))
    return {"ok": True, "nota_slos_pct": av["nota_slos_pct"], "violados": ruins}


def diagnosticar_com_ia(*, pedir=None) -> dict:
    s = coletar_saude()
    prompt = ("Você é Jano, porteiro da prod do Gateway (ramo → QA → main). Sua parceira N2 é Hécate.\n"
              "Explique por que as entregas reprovaram ou voltaram e o que fazer. Responda SOMENTE em JSON (pt-BR): "
              '{"diagnostico":"...", "acoes_imediatas":["..."]}\n\n' + json.dumps(s, ensure_ascii=False))
    resp = (pedir or (lambda p, t: panteao.pedir_llm(AGENTE, p, t)))(prompt, "entregas do Jano")
    if not resp.get("ok"):
        return {"ok": False, "error": resp.get("error")}
    dados = atlas._extrair_json(resp.get("response", "")) or {}
    diag = {"quando": time.time(), "modelo": resp.get("model", ""), **dados}
    panteao.db.kv_set("jano_diagnostico", diag)
    return {"ok": True, **diag}


_ramos = (0.0, {})


def _ramos_recentes() -> dict:
    """O Panteão relê o estado o tempo todo; são dezenas de comandos git, então vale 60 s."""
    global _ramos
    if time.time() - _ramos[0] > 60:
        _ramos = (time.time(), quadro_de_ramos())
    return _ramos[1]


def estado_completo() -> dict:
    s = coletar_saude()
    av = slos_agente(s)
    return panteao.estado_agente_generico(AGENTE, _worker, extra={"saude": s, "slos": av["slos"],
                                                                  "nota_slos_pct": av["nota_slos_pct"],
                                                                  "ramos": _ramos_recentes()})


def start_worker(intervalo: int = INTERVALO_PADRAO) -> threading.Thread | None:
    global _worker
    if not panteao.ativo():
        return None
    if _worker is not None and _worker.is_alive():
        return _worker

    def _laco():
        time.sleep(75)
        while True:
            try:
                if not panteao.pausado(AGENTE):
                    rodar_ciclo()
            except Exception as e:  # noqa: BLE001
                log.warning("Jano erro na ronda: %s", e, exc_info=True)
            time.sleep(max(120, int(intervalo)))

    def _ponteiro():
        from . import limentino
        while True:
            try:
                if jano.ativo() and config.ROOT.resolve() == jano.PROD.resolve():
                    limentino.relogio()
            except Exception as e:  # noqa: BLE001
                log.warning("Limentino, relógio do DEV: %s", e)
            time.sleep(30)

    threading.Thread(target=_ponteiro, name="limentino-relogio", daemon=True).start()
    _worker = threading.Thread(target=_laco, name="jano-agente", daemon=True)
    _worker.start()
    return _worker
