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
PRAZO_CORTA = False        # Felipe, 29/12/2026: quem limita é a quantidade codada; o relógio não para a esteira
JANELA_S = 1800            # sem o Zeus dizer, cada ilha fica 30 min
JANELA_DRENO_S = 2700      # em Noite/Fim de semana (vão :15–:60 entre janelas de subida): 45 min
MINUTOS = (10, 55)         # o que ele pode escolher: cabe entre uma partida e a seguinte
AGENDA_MORTA_S = 7200      # duas horas sem partida: o Limentino parou, não segure ninguém
MAXIMO = 10
MAXIMO_DRENO = 20          # teto maior fora do Dia da Hórai para zerar backlog no vão de 45 min
CHAVE_DRENO = "sdlc_dreno_horai"
JANELAS_DRENO = frozenset({"Noite", "Fim de semana"})
PROMPT = """Você é o Zeus. O barco vai partir: decida quantos cards a esteira leva, quantos minutos o DEV fica aberto para
eles e quantos minutos o QA fica aberto para testar ({minimo} a {maximo} minutos cada).
A esteira faz um card por vez, numa fila de IA compartilhada. Aprove só o que dá para terminar; com vídeo esperando ou fila
cheia, aprove menos. Quando `dreno_horai` for true (Noite ou Fim de semana da Hórai) e não houver vídeo esperando, aprove
até `cabem_na_janela` cards e até 45 minutos para drenar o backlog respeitando a janela de subida horária.
Zero só se a fila não aguenta nada agora.

Medidas: {medidas}

Responda só com JSON: {{"quantos": número inteiro, "minutos_dev": número, "minutos_qa": número, "porque": "até 15 palavras, citando a medida que decidiu"}}"""


def _janela_horai(agora: float | None = None) -> str:
    try:
        from . import horai
        return str(horai.janela(time.time() if agora is None else agora)[0])
    except Exception:
        return ""


def _em_dreno_horai(agora: float | None = None) -> bool:
    return _janela_horai(agora) in JANELAS_DRENO


def _modo_calor_ativo() -> bool:
    try:
        from . import talos_calor
        return talos_calor.ativo()
    except Exception:
        return False


def _medidas(prontos: int, agora: float | None = None) -> dict:
    from . import zeus_metricas
    agora = time.time() if agora is None else agora
    desde = agora - 2 * 86400
    duracoes = [e["fim"] - e["inicio"] for e in db.kv_get("sdlc_execucoes") or []
                if e.get("inicio") and e.get("fim", 0) > desde]
    mediana = statistics.median(duracoes) if duracoes else 900
    dreno = _em_dreno_horai(agora)
    calor = _modo_calor_ativo()
    janela_s = JANELA_DRENO_S if dreno else JANELA_S
    min_card = round(mediana / 60)
    if calor:
        min_card = max(2, min(min_card, 4))  # só com Talos no modo calor (Ollama fechado) a esteira usa agy (~3 min)
    cabem = max(1, round(janela_s / (min_card * 60))) if calor else max(1, round(janela_s / mediana))
    medidas = {"cards_prontos": prontos, "minutos_por_card": min_card, "cabem_em_30_min": max(1, round(JANELA_S / mediana)),
               "cabem_na_janela": min(cabem, MAXIMO_DRENO if (dreno or calor) else MAXIMO),
               "janela_horai": _janela_horai(agora), "dreno_horai": dreno, "modo_calor": calor}
    try:
        fila = zeus_metricas._fila("esteira", agora)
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
    dreno = bool(medidas.get("dreno_horai"))
    padrao_min = (JANELA_DRENO_S if dreno else JANELA_S) // 60
    quantos = medidas.get("cabem_na_janela") if dreno else medidas["cabem_em_30_min"]
    return {"quantos": quantos, "minutos_dev": padrao_min, "minutos_qa": padrao_min,
            "porque": f"ninguém da escada respondeu; vale o que cabe em {padrao_min} min", "quem": "conta"}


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
    """A janela do DEV desta partida já venceu? No modo calor (agy na nuvem) ou sem agenda ativa, não bloqueia."""
    if not PRAZO_CORTA or _modo_calor_ativo():
        return False
    agora = agora or time.time()
    saiu = partida()
    if not saiu or agora - saiu > AGENDA_MORTA_S:
        return False
    return agora - saiu > atual().get("minutos_dev", JANELA_S // 60) * 60


def codados(desde: float) -> int:
    """Só conta o que saiu codado: erro não gasta vaga da leva (Felipe, 29/12/2026)."""
    return sum(1 for e in db.kv_get("sdlc_execucoes") or []
               if e.get("status") in ("aprovado", "aplicado") and (e.get("fim") or 0) >= desde)


KV_PROVAS = "esteira_espera_provas"      # até quando a esteira espera as provas de código


def _esperando_provas(agora: float) -> bool:
    """Pedido de pausa de pé: solta sozinho quando todo modelo de código tem nota, ou no prazo."""
    ate = db.kv_get(KV_PROVAS)
    if not ate:
        return False
    from . import arena_prometeu
    faltam = arena_prometeu.sem_nota_de_codigo() if agora < float(ate) else []
    if faltam:
        arena_prometeu.avaliar_instalados_bg(faltam, funcoes=["codigo_patch"])   # já rodando: não faz nada
        return True
    db.kv_set(KV_PROVAS, None)
    log.info("esteira liberada: provas de código feitas ou prazo vencido")
    return False


def embarcar(cards: list[dict], agora: float | None = None) -> list[dict]:
    agora = agora or time.time()
    if _esperando_provas(agora):
        return []
    if _modo_calor_ativo():
        return cards
    saiu = partida()
    if not saiu or agora - saiu > AGENDA_MORTA_S:
        return cards
    if fechou(agora):
        return []
    leva = atual()
    if not leva:
        if not cards:
            return []                       # barco vazio não gasta o Zeus: quem chegar ainda na janela embarca
        medidas = _medidas(len(cards), agora)
        dito = _perguntar(medidas)
        teto = MAXIMO_DRENO if medidas.get("dreno_horai") else MAXIMO
        quantos = max(0, min(dito["quantos"], len(cards), teto))
        nome = _janela_horai(agora)
        from . import horai
        if nome in horai.CODADOS:            # a janela da Hórai manda na trava; o Zeus segue escolhendo o tempo
            quantos = horai.CODADOS[nome]
            dito = {**dito, "porque": f"janela {nome} da Hórai: {quantos} cards codados"}
        leva = {**dito, "quantos": quantos, "partida": saiu, "cards": [c["key"] for c in cards[:quantos]]}
        db.kv_set(KV, leva)
        audit.record("zeus", "leva", target=",".join(leva["cards"]) or "ninguem", kind=leva["quem"], status="ok")
    return [] if codados(saiu) >= leva["quantos"] else cards     # errou, encaminha e o próximo entra
