"""Garimpo: testa a biblioteca inteira do Ollama no que cabe no Mac (pedido do Felipe, 02/12/2026: "no ollama tem mais
de 200 modelos, precisamos ver o que tem até 12 GB… pode testar todos").

O Gateway faz tudo sozinho, em segundo plano e sem atrapalhar as apps:
  1. descobrir() — lê https://ollama.com/library (272 modelos em 02/12) e, de cada um, a página de tags; guarda cada
     variante de tamanho (7b, 14b, e2b…) com o tamanho do download. Fica no banco (tabela `garimpo`).
  2. o trabalhador pega um por vez (código primeiro, depois os mais novos), só quando a fila de IA está livre, sem
     reserva de memória e com disco: baixa pelo `pull` do Gateway (que já faz a faxina), mede a FICHA TÉCNICA e, se for
     modelo de texto/código liberado, faz a PROVA DE CÓDIGO por qualidade.
  3. fica instalado só quem vale: o melhor (ou empatado com o melhor) em alguma qualidade, ou o que alguma app usa ou
     fixou (pin). O resto é apagado (`delete_model` já respeita pins e uso de outras apps). A ficha e as notas ficam.
Liga/desliga e acompanha: POST /v1/ai/garimpo/{descobrir|ligar|desligar} (admin) · GET /v1/ai/garimpo.
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time
from typing import Any, Optional

from . import ai_queue, audit, db, disco, model_cards, provas_codigo

log = logging.getLogger("gateway.garimpo")

LIMITE_GB = ai_queue.MAX_ALLOWED_MODEL_SIZE_GB      # 12 GB: o que o Mac de 16 GB roda
LIBRARY = "https://ollama.com/library"
UA = {"User-Agent": "gateway-garimpo (Mac local)"}
PAUSA_S = 60
TAG_TAMANHO = re.compile(r"^[a-z]?\d+(?:\.\d+)?[bm](?:-a\d+(?:\.\d+)?b)?$")   # 7b, 0.5b, e2b, 30b-a3b
FORA = ("embed", "bge", "minilm", "snowflake-arctic-embed", "paraphrase")     # embeddings: não escrevem código

_lock = threading.Lock()
_estado: dict[str, Any] = {"ligado": False, "atual": None, "fase": None, "ultimo_erro": None, "descobrindo": False}


def _get(url: str) -> str:
    import requests
    r = requests.get(url, headers=UA, timeout=30)
    r.raise_for_status()
    return r.text


def parse_biblioteca(html: str) -> list[str]:
    nomes: list[str] = []
    for m in re.finditer(r'href="/library/([a-z0-9][a-z0-9._-]*)"', html):
        if m.group(1) not in nomes:
            nomes.append(m.group(1))
    return nomes


def _gb(txt: str) -> Optional[float]:
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s?(GB|MB|KB)", txt or "")
    if not m:
        return None
    v = float(m.group(1))
    return round(v if m.group(2) == "GB" else v / 1024 if m.group(2) == "MB" else v / 1024 ** 2, 2)


def parse_tags(html: str, nome: str) -> list[tuple[str, float]]:
    """[(tag, GB)] das variantes de TAMANHO (não as de quantização) que aparecem na página de tags."""
    pos = [(m.start(), m.group(1)) for m in re.finditer(r'href="/library/' + re.escape(nome) + r':([\w.-]+)"', html)]
    vistos: dict[str, float] = {}
    for i, (p, tag) in enumerate(pos):
        if tag in vistos:
            continue
        fim = pos[i + 1][0] if i + 1 < len(pos) else p + 3000
        m = re.search(r"\d+(?:\.\d+)?\s?(?:GB|MB)", html[p:fim])
        gb = _gb(m.group(0).replace(" ", "")) if m else None
        if gb is not None:
            vistos[tag] = gb
    tamanhos = [(t, g) for t, g in vistos.items() if TAG_TAMANHO.match(t)]
    if not tamanhos and "latest" in vistos:      # modelo de um tamanho só
        tamanhos = [("latest", vistos["latest"])]
    return tamanhos


def prioridade(nome: str, ordem: int) -> int:
    """Menor = antes. Código primeiro; depois a ordem da biblioteca (os mais usados/novos aparecem antes)."""
    return (0 if re.search(r"cod(e|er)|starcoder|devstral|codestral|deepcoder", nome) else 1000) + ordem


def descobrir() -> dict:
    """Lê a biblioteca e grava as variantes que cabem (até LIMITE_GB). Pode rodar de novo: só acrescenta."""
    with _lock:
        _estado["descobrindo"] = True
    novos = cabem = grandes = 0
    try:
        nomes = parse_biblioteca(_get(LIBRARY))
        for ordem, nome in enumerate(nomes):
            if any(f in nome for f in FORA):
                continue
            try:
                tags = parse_tags(_get(f"{LIBRARY}/{nome}/tags"), nome)
            except Exception as e:  # noqa: BLE001
                log.warning("garimpo: tags de %s: %s", nome, e)
                continue
            for tag, gb in tags:
                mt = f"{nome}:{tag}"
                status = "novo" if gb <= LIMITE_GB else "grande_demais"
                cabem += status == "novo"
                grandes += status != "novo"
                db.garantir_modelo(mt)
                cur = db.execute("INSERT OR IGNORE INTO garimpo(model, nome, tamanho_gb, prioridade, status, visto_em, "
                                 "atualizado) VALUES(?,?,?,?,?,?,?)",
                                 (mt, nome, gb, prioridade(nome, ordem), status, time.time(), time.time()))
                novos += getattr(cur, "rowcount", 0) == 1
            time.sleep(0.3)
        audit.record("ai", "garimpo_descoberto", app="gateway", target=LIBRARY, status="ok",
                     error=f"{len(nomes)} modelos; {cabem} variantes cabem; {grandes} grandes demais; {novos} novas")
        return {"modelos": len(nomes), "cabem": cabem, "grandes_demais": grandes, "novas": novos}
    finally:
        with _lock:
            _estado["descobrindo"] = False


# ---------- decisão: fica ou sai ----------

def vale_manter(model: str) -> Optional[str]:
    """Motivo para manter instalado: ser O melhor (único) em alguma qualidade de código ou em alguma das 5 Funções do Panteão."""
    try:
        from . import arena_prometeu
        mot_arena = arena_prometeu.vale_manter_por_funcao(model)
        if mot_arena:
            return mot_arena
    except Exception:
        pass
    pl = [d for d in provas_codigo.placar() if not d.get("desatualizada")]
    if not any(d["model"] == model for d in pl):
        return None
    for q in provas_codigo.QUALIDADES:
        nota = lambda d: (d.get("notas") or {}).get(q) or 0  # noqa: E731
        melhor = min(pl, key=lambda d: (-nota(d), d.get("segundos") or 1e9, d["model"]))
        if melhor["model"] == model and nota(melhor) > 0:
            return f"melhor em {q} ({nota(melhor)})"
    return None


def _livre(q: ai_queue.AIQueue) -> bool:
    """Pode avaliar agora? Só não pode com reserva de memória aberta (trabalho pesado fora da fila, ex.: lip-sync).
    Pedido do Felipe (02/12): a fila não pode parar e o garimpo não espera quietude — as provas entram na fila com
    prioridade baixa (5) e rodam nas brechas entre os pedidos das apps; quem decide o que carrega é a própria fila."""
    return not q._reservas_ativas()


def precisa_gb(tamanho_gb: float) -> float:
    """Livre antes do pull: o modelo + a reserva que o pull do Gateway exige (`disco.garantir_download`) + folga.
    Régua menor que a do pull faz o garimpo tentar, falhar e marcar 'erro' em modelo que nunca foi testado."""
    return float(tamanho_gb or 6) + disco.RESERVA_GB + 1.5


def _faltou_o_mac(why: str) -> bool:
    return any(p.strip("%").lower() in str(why).lower() for p in _FALTA_DO_MAC)


_ultima_faxina = 0.0


def _proximo(q: Optional[ai_queue.AIQueue] = None) -> Optional[str]:
    """O próximo da fila que CABE no disco. Se nenhum cabe, pede a faxina do Gateway (caches, sobras, Drive e modelos
    parados sem pin), no máximo uma vez por hora. 02/12: com 22 GB fixos e ninguém liberando espaço, o garimpo
    ficou 9 h parado; agora cada modelo pede só o que precisa e o menor que cabe passa na frente do que não cabe."""
    global _ultima_faxina
    pronto = db.one("SELECT model FROM garimpo WHERE status='baixado' ORDER BY prioridade, model LIMIT 1")
    if pronto:   # já baixado adiantado: é o próximo a ser avaliado
        return pronto["model"]
    fila = db.query("SELECT model, tamanho_gb FROM garimpo WHERE status='novo' ORDER BY prioridade, model")
    if not fila:
        return None
    from . import resultado
    if resultado.bloqueado("baixar_arma_nova"):   # o SSD lota em poucos dias: espera, como quando não há espaço
        return ""
    livre = disco.livre_gb()
    for r in fila:
        if livre >= precisa_gb(r["tamanho_gb"]):
            return r["model"]
    menor = min(fila, key=lambda r: r["tamanho_gb"] or 99)
    if time.time() - _ultima_faxina > 3600:
        _ultima_faxina = time.time()
        # Felipe (02/12): "pode deletar os modelos à vontade e fazer o download" — a faxina pode apagar modelo parado;
        # os com pin ou usados por alguma app continuam protegidos pelas regras do próprio Gateway
        feito = disco.garantir(precisa_gb(menor["tamanho_gb"]), q, pode_apagar_modelo=True, motivo="garimpo")
        with _lock:
            _estado["ultima_faxina"] = feito
        if disco.livre_gb() >= precisa_gb(menor["tamanho_gb"]):
            return menor["model"]
    return ""   # "" = há fila, mas nada cabe agora (espera)


def _marca(model: str, **campos) -> None:
    sets = ", ".join(f"{k}=?" for k in campos) + ", atualizado=?"
    db.execute(f"UPDATE garimpo SET {sets} WHERE model=?", (*campos.values(), time.time(), model))


KV_BAIXADOS = "garimpo_baixados"


def _anota_baixado(model: str) -> None:
    db.kv_set(KV_BAIXADOS, sorted({*(db.kv_get(KV_BAIXADOS) or []), model}))


def _instalado(model: str, q: ai_queue.AIQueue) -> bool:
    try:
        return any(m.get("name") == model for m in q.installed_models())
    except Exception:  # noqa: BLE001
        return False


# O download falhou por causa do Mac ou da rede: o modelo nunca foi testado
_FALTA_DO_MAC = ("%volume externo%", "%faxina do SSD%", "%SSD com%", "%Connection refused%", "%NoneType%")


def reabrir() -> int:
    """Volta para a fila quem nunca foi testado por culpa do Mac e quem só tem nota de bateria antiga."""
    from . import arena_prometeu
    n = 0
    for padrao in _FALTA_DO_MAC:
        cur = db.execute("UPDATE garimpo SET status='novo', motivo=NULL WHERE status='erro' AND motivo LIKE ?", (padrao,))
        n += max(0, getattr(cur, "rowcount", 0) or 0)
    feitas: dict[str, int] = {}
    for r in arena_prometeu.provas_validas():
        feitas[r["model"]] = feitas.get(r["model"], 0) + 1
    for r in db.query("SELECT model FROM garimpo WHERE status IN ('apagado','mantido') AND COALESCE(aptidao,'') != 'barrado'"):
        if feitas.get(r["model"], 0) < len(arena_prometeu.FUNCOES):
            _marca(r["model"], status="novo")
            n += 1
    return n


def avaliar(model: str, q: ai_queue.AIQueue) -> dict:
    """Baixa → ficha → prova de código → fica ou sai. Devolve o que aconteceu."""
    # Baixado pelo próprio garimpo (adiantado ou antes de uma interrupção) não conta como "já estava aqui"
    ja_tinha = _instalado(model, q) and model not in (db.kv_get(KV_BAIXADOS) or [])
    if not ja_tinha:
        _anota_baixado(model)
    with _lock:
        _estado.update(atual=model, fase="baixando")
    _marca(model, status="baixando")
    ok, why = q.pull(model)
    if not ok and _faltou_o_mac(why):      # sem disco ou sem rede não é defeito do modelo: ele volta para a fila
        raise model_cards.BatteryInterrupted(f"download esperando: {why}"[:300])
    if not ok:
        _marca(model, status="erro", motivo=f"pull: {why}"[:300])
        return {"model": model, "status": "erro", "motivo": why}
    with _lock:
        _estado["fase"] = "ficha técnica"
    card = model_cards.measure(model, q)
    notas = None
    if card.get("aptidao") == "liberado" and card.get("tipo") in ("codigo", "texto"):
        with _lock:
            _estado["fase"] = "prova de código"
        notas = provas_codigo.medir(model, q).get("notas")
        try:
            from . import arena_prometeu
            with _lock:
                _estado["fase"] = "arena 5 funções (Prometeu)"
            r = arena_prometeu.avaliar_modelo(model, so_faltam=True)
            if r.get("status") == "inconclusiva":
                raise model_cards.BatteryInterrupted(f"arena: {r.get('error')}")
        except model_cards.BatteryInterrupted:      # sem as provas não dá para decidir se fica: volta para a fila
            raise
        except Exception as e:  # noqa: BLE001
            log.warning("garimpo: arena_prometeu falhou em %s: %s", model, e)
    motivo = "já estava instalado antes do teste" if ja_tinha else vale_manter(model) if notas else None
    motivo = motivo or ("o melhor aprovado do nível" if model.removesuffix(":latest") in disco.prateleira() else None)
    if motivo:
        status = "mantido"
    else:
        from . import zeus_porta
        apagado, why = q.delete_model(model) if zeus_porta.pode("prometeu", f"apagar modelo: {model}") else (False, "o Zeus não autorizou")
        status, motivo = ("apagado", "não foi o melhor em nenhuma qualidade") if apagado else ("mantido", f"protegido: {why}")
    _marca(model, status=status, motivo=motivo, aptidao=card.get("aptidao"), tipo=card.get("tipo"),
           notas=json.dumps(notas) if notas else None)
    audit.record("ai", "garimpo_avaliado", app="gateway", target=model, status=status, error=motivo)
    return {"model": model, "status": status, "motivo": motivo, "aptidao": card.get("aptidao"), "notas": notas}


def _baixar_adiantado(q: ai_queue.AIQueue) -> Optional[str]:
    """Deixa UM modelo baixado à espera da avaliação (nunca mais de um, para não encher o disco)."""
    if db.one("SELECT 1 FROM garimpo WHERE status IN ('baixado', 'baixando')"):   # baixar só usa rede e disco
        return None
    model = _proximo(q)
    if not model:
        return None
    _marca(model, status="baixando")
    if not _instalado(model, q):
        _anota_baixado(model)
    ok, why = q.pull(model)
    _marca(model, status="baixado" if ok else "novo" if _faltou_o_mac(why) else "erro", motivo=None if ok else f"pull: {why}"[:300])
    return model if ok else None


def _trabalhar() -> None:
    q = ai_queue.get_queue()
    while True:
        with _lock:
            if not _estado["ligado"]:
                _estado.update(atual=None, fase=None)
                return
        try:
            model = None
            if not _livre(q):
                # reserva de memória aberta: não carrega modelo, mas adianta o download (só rede e disco)
                adiantado = _baixar_adiantado(q)
                with _lock:
                    _estado.update(atual=adiantado, fase=("baixou adiantado " + adiantado) if adiantado else
                                   "esperando a reserva de memória acabar")
                time.sleep(PAUSA_S)
                continue
            from . import zeus_porta
            from . import horai
            motivo = horai.poupar(time.time()) or zeus_porta.quente()
            if motivo:                      # prova de modelo é o que mais esquenta, e pode esperar
                with _lock:
                    _estado.update(atual=None, fase=f"Zeus segurou: {motivo}")
                time.sleep(PAUSA_S * 5)
                continue
            zeus_porta.passa("prometeu", "garimpo", "provar")
            model = _proximo(q)
            if model is None:
                with _lock:
                    _estado.update(ligado=False, atual=None, fase="terminou")
                db.kv_set("garimpo_ligado", False)
                return
            if model == "":
                with _lock:
                    _estado.update(atual=None, fase=f"esperando disco (livre {disco.livre_gb():.1f} GB; "
                                                    f"nenhum modelo da fila cabe agora)")
                time.sleep(PAUSA_S * 5)
                continue
            avaliar(model, q)
        except model_cards.BatteryInterrupted as e:   # fila/Mac sem folga: o modelo volta para a fila do garimpo
            if model:
                _marca(model, status="novo")
            with _lock:
                _estado["ultimo_erro"] = str(e)[:200]
            time.sleep(PAUSA_S * 5)
        except Exception as e:  # noqa: BLE001
            log.warning("garimpo: %s", e)
            if model:
                _marca(model, status="erro", motivo=f"{type(e).__name__}: {str(e)[:250]}")
            with _lock:
                _estado["ultimo_erro"] = f"{model}: {type(e).__name__}: {str(e)[:200]}"
            time.sleep(PAUSA_S)


def ligar(*, reabrir_antigos: bool = True) -> bool:
    with _lock:
        if _estado["ligado"]:
            return False
        _estado["ligado"] = True
    db.kv_set("garimpo_ligado", True)
    if reabrir_antigos:
        reabrir()
    threading.Thread(target=_trabalhar, daemon=True, name="garimpo").start()
    return True


def desligar() -> None:
    with _lock:
        _estado["ligado"] = False
    db.kv_set("garimpo_ligado", False)


def retomar_se_ligado() -> None:
    """Ao subir o Gateway: o garimpo continua de onde parou (o que estava no meio volta para 'novo')."""
    db.execute("UPDATE garimpo SET status='novo' WHERE status='baixando'")   # 'baixado' continua: já está no disco
    if db.kv_get("garimpo_ligado"):
        ligar(reabrir_antigos=False)


def resumo() -> dict:
    cont = {r["status"]: r["n"] for r in db.query("SELECT status, COUNT(*) AS n FROM garimpo GROUP BY status")}
    mantidos = db.query("SELECT model, motivo, notas FROM garimpo WHERE status='mantido' ORDER BY model")
    with _lock:
        est = dict(_estado)
    return {"estado": est, "contagem": cont, "mantidos": mantidos,
            "proximos": [r["model"] for r in db.query("SELECT model FROM garimpo WHERE status='novo' "
                                                      "ORDER BY prioridade, model LIMIT 10")],
            "erros": db.query("SELECT model, motivo FROM garimpo WHERE status='erro' ORDER BY atualizado DESC LIMIT 20")}
