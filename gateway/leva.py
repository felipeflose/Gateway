"""A leva do barco (Felipe, 24/12/2026): os cards acontecem na janela do DEV; quantos sobem e quanto tempo cada ilha fica
quem escolhe é o Zeus.

A esteira chama `embarcar(cards)` antes de escolher o que fazer. Quem está na leva vai; o resto espera o barco voltar.
Sem a agenda do Limentino rodando, o portão não existe: a fila nunca para por causa dele."""
import json
import logging
import statistics
import time

from . import audit, db, limentino

log = logging.getLogger("gateway.leva")

KV = "viagem_leva"
JANELA_S = 1800            # sem o Zeus dizer, cada ilha fica 30 min
MINUTOS = (10, 55)         # o que ele pode escolher: cabe entre uma partida e a seguinte
AGENDA_MORTA_S = 7200      # duas horas sem partida: o Limentino parou, não segure ninguém
MAXIMO = 10
PROMPT = """Você é o Zeus. O barco vai partir: decida quantos cards a esteira leva, quantos minutos o DEV fica aberto para
eles e quantos minutos o QA fica aberto para testar ({minimo} a {maximo} minutos cada).
A esteira faz um card por vez, numa fila de IA compartilhada. Aprove só o que dá para terminar; com vídeo esperando ou fila
cheia, aprove menos. Zero só se a fila não aguenta nada agora.

Medidas: {medidas}

Responda só com JSON: {{"quantos": número inteiro, "minutos_dev": número, "minutos_qa": número, "porque": "até 15 palavras, citando a medida que decidiu"}}"""


def _medidas(prontos: int) -> dict:
    from . import zeus_metricas
    desde = time.time() - 2 * 86400
    duracoes = [e["fim"] - e["inicio"] for e in db.kv_get("sdlc_execucoes") or []
                if e.get("inicio") and e.get("fim", 0) > desde]
    mediana = statistics.median(duracoes) if duracoes else 900
    medidas = {"cards_prontos": prontos, "minutos_por_card": round(mediana / 60), "cabem_em_30_min": max(1, round(JANELA_S / mediana))}
    try:
        fila = zeus_metricas._fila("esteira", time.time())
        medidas.update({k: fila[k] for k in ("fila_toda_esperando", "videos_esperando", "video_mais_antigo_s")})
    except Exception:
        log.exception("leva: não medi a fila")
    return medidas


def _perguntar(medidas: dict) -> dict:
    """A escada do Zeus; ninguém respondeu, vale o que cabe na janela."""
    from . import zeus_haiku
    texto = PROMPT.format(minimo=MINUTOS[0], maximo=MINUTOS[1], medidas=json.dumps(medidas, ensure_ascii=False))
    for quem in zeus_haiku.LIGADOS:
        try:
            dados = zeus_haiku.JUIZES[quem](texto, "esteira")
            tempo = {k: _minutos(dados.get(k)) for k in ("minutos_dev", "minutos_qa")}
            return {"quantos": int(dados["quantos"]), **tempo, "porque": str(dados.get("porque") or "")[:200], "quem": quem}
        except Exception as e:
            log.warning("leva: %s não disse quantos: %s", quem, str(e)[:200])
    return {"quantos": medidas["cabem_em_30_min"], "minutos_dev": JANELA_S // 60, "minutos_qa": JANELA_S // 60,
            "porque": "ninguém da escada respondeu; vale o que cabe em 30 min", "quem": "conta"}


def _minutos(dito) -> int:
    try:
        return max(MINUTOS[0], min(int(dito), MINUTOS[1]))
    except (TypeError, ValueError):
        return JANELA_S // 60


def segundos(amb: str) -> int:
    """Quanto a ilha fica aberta, pela última leva."""
    return int((db.kv_get(KV) or {}).get(f"minutos_{amb}") or JANELA_S // 60) * 60


def partida() -> float:
    return limentino._ler("dev").get("agenda", 0)


def atual() -> dict:
    """A leva da partida corrente, ou vazio."""
    leva = db.kv_get(KV) or {}
    return leva if leva and leva.get("partida") == partida() else {}


def fechou(agora: float | None = None) -> bool:
    """A janela do DEV desta partida já venceu? Sem agenda (ou com ela morta), não há janela que vença."""
    agora = agora or time.time()
    saiu = partida()
    if not saiu or agora - saiu > AGENDA_MORTA_S:
        return False
    return agora - saiu > atual().get("minutos_dev", JANELA_S // 60) * 60


def embarcar(cards: list[dict], agora: float | None = None) -> list[dict]:
    agora = agora or time.time()
    saiu = partida()
    if not saiu or agora - saiu > AGENDA_MORTA_S:
        return cards
    if fechou(agora):
        return []
    leva = atual()
    if not leva:
        if not cards:
            return []                       # barco vazio não gasta o Zeus: quem chegar ainda na janela embarca
        dito = _perguntar(_medidas(len(cards)))
        quantos = max(0, min(dito["quantos"], len(cards), MAXIMO))
        leva = {**dito, "quantos": quantos, "partida": saiu, "cards": [c["key"] for c in cards[:quantos]]}
        db.kv_set(KV, leva)
        audit.record("zeus", "leva", target=",".join(leva["cards"]) or "ninguem", kind=leva["quem"], status="ok")
    return [c for c in cards if c["key"] in leva["cards"]]
