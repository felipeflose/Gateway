"""🚢 A viagem do card: em que ilha ele está, o rótulo `ilha-…` no Jira e as métricas de controle.

Ítaca (nasceu) → Troia (refinado pelo Odisseu) → Polifemo (em dev) → Circe (deu erro) → Trinácia (QA) → Elísios (concluído).
Fora da rota: Cila e Caríbdis (falhou 2 vezes ou mais) e Hades (sem solução: falhou 4 vezes e saiu da fila, ou tem a
label `hades`, posta à mão).
Os tempos contam a partir do que a ronda viu mudar: o que já estava numa ilha na primeira olhada não entra na média.
"""
from __future__ import annotations

import re
import statistics
import time

from . import db

ILHAS = ("itaca", "troia", "polifemo", "circe", "cila", "hades", "trinacia", "elisios")
CILA, HADES = 2, 4                                   # falhas da esteira no card que mandam para lá
_FALHOU = ("Esteira: falhou", "Suíte completa da app falhou", "Esteira: card barrado")
PRAZO_S = {"polifemo": 3600, "trinacia": 7200}       # passou disso, o card "ficou na ilha"
LOTE = 100                                           # rótulos por ronda: não afoga o Jira
FALAS = 30                                           # comentários de mudança por ronda
NOMES = {"itaca": "Ítaca", "troia": "Troia", "polifemo": "Polifemo", "circe": "Circe", "trinacia": "Trinácia", "cila": "Cila e Caríbdis", "hades": "Hades",
         "elisios": "Campos Elísios"}
_atual = lambda nome: "elisios" if nome == "casa" else nome      # noqa: E731 — o nome antigo do concluído
_ATLAS = re.compile(r"\[Atlas[^\]]*\]\s*(.+)", re.S)
_RESOLVEU = ("Esteira: aprovado", "Jano: passou")


def _texto(no: dict) -> str:
    return no.get("text", "") + "".join(_texto(f) for f in no.get("content", []))


def erro_do_atlas(comentarios: list) -> dict | None:
    """Comentários do mais novo para o mais velho: vale o que vier primeiro, erro do Atlas ou aprovação."""
    for c in comentarios:
        texto = _texto(c.get("body") or {})
        if any(r in texto for r in _RESOLVEU):
            return None
        if m := _ATLAS.search(texto):
            return {"texto": m.group(1).strip()[:300], "quando": c.get("created", "")}
    return None


def ler_atlas(jira) -> dict:
    """{chave: erro} dos cards com erro em aberto. Só relê quem mudou desde a última leitura."""
    erros = db.kv_get("viagem_erros") or {}
    lido = db.kv_get("viagem_lido")
    minutos = int((time.time() - lido) / 60) + 10 if lido else 7 * 1440
    inicio = time.time()
    falhas = db.kv_get("viagem_falhas") or {}
    mudados = [i["key"] for i in jira.buscar_todos(f"project = KAN AND updated >= -{minutos}m ORDER BY updated DESC", max_total=500)]
    ler = lambda chave: jira._req("GET", f"/rest/api/3/issue/{chave}/comment?orderBy=-created&maxResults=20").get("comments", [])  # noqa: E731
    conta = lambda falas: sum(any(m in _texto(c.get("body") or {}) for m in _FALHOU) for c in falas)  # noqa: E731
    for chave in mudados:
        falas = ler(chave)
        falhas[chave] = conta(falas)
        if erro := erro_do_atlas(falas):
            erros[chave] = erro
        else:
            erros.pop(chave, None)
    for chave in [k for k in erros if k not in falhas]:     # erro de antes desta conta: só conta, não reavalia
        falhas[chave] = conta(ler(chave))
    db.kv_set("viagem_falhas", falhas)
    db.kv_set("viagem_erros", erros)
    db.kv_set("viagem_lido", inicio)
    return erros


def contar_no_card(mudancas: list, erros: dict, jira, limite: int = FALAS, commits: dict | None = None) -> int:
    feitos = 0
    for chave, de, para, segundos in mudancas[:limite]:
        tempo = "" if segundos is None else f" depois de {int(segundos // 3600)}h{int(segundos % 3600 // 60):02d}"
        texto = f"🚢 Saiu de {NOMES[de]}{tempo} e chegou em {NOMES[para]}."
        if para in ("circe", "cila", "hades") and chave in erros:
            texto += f" O Atlas apontou: {erros[chave]['texto']}"
        if para in ("trinacia", "elisios") and (sha := (commits or {}).get(chave)):
            texto += f" Commit {sha[:8]}."
        try:
            jira.comentar(chave, texto)
            feitos += 1
        except Exception as e:  # noqa: BLE001
            print(f"viagem: não comentei {chave}: {e}")
    return feitos


def ilha(status: str, chave: str, refinados: set, com_erro: set, no_qa: set, labels: list = (), falhas: int = 0) -> str:
    if status == "Concluído":
        return "elisios"
    if "hades" in labels:
        return "hades"
    if chave in no_qa:
        return "trinacia"
    if chave in com_erro:
        if falhas >= HADES and "pronto-para-ia" not in labels:
            return "hades"
        return "cila" if falhas >= CILA else "circe"
    if status == "Em análise":
        return "trinacia"
    if status == "Em andamento":
        return "polifemo"
    return "troia" if chave in refinados else "itaca"


def onde(issues: list, refinados: set, com_erro: set, no_qa: set, falhas: dict | None = None) -> dict:
    """{chave: ilha} de cada card (épico não é card)."""
    return {i["key"]: ilha(i["fields"]["status"]["name"], i["key"], refinados, com_erro, no_qa,
                           i["fields"].get("labels") or [], (falhas or {}).get(i["key"], 0))
            for i in issues if i["fields"]["issuetype"]["name"] != "Epic"}


_MARCA = re.compile(r"^(ilha-.+|(itaca|troia|polifemo|circe|cila|hades|trinacia|elisios|casa)_.+)$")


def rotulo(nome: str, desde: float) -> str:
    """`ilha_data_hora`: quem chegou na mesma leva leva a mesma marca."""
    return f"{nome}_{time.strftime('%Y-%m-%d_%Hh%M', time.localtime(desde))}"


def marcar(issues: list, lugares: dict, jira, desde: dict, lote: int = LOTE) -> int:
    """Deixa em cada card só a marca da ilha atual. Quem está em movimento vai primeiro."""
    ordem = {"trinacia": 0, "circe": 1, "cila": 1, "polifemo": 2, "troia": 3, "itaca": 4, "hades": 5, "elisios": 5}
    mudar = []
    for i in issues:
        if i["key"] in lugares:
            certo = rotulo(lugares[i["key"]], desde[i["key"]])
            tem = [r for r in i["fields"].get("labels", []) if _MARCA.match(r)]
            if tem != [certo]:
                mudar.append((ordem[lugares[i["key"]]], i["key"], certo, tem))
    feitos = 0
    for _, chave, certo, tem in sorted(mudar)[:lote]:
        ops = [{"remove": r} for r in tem if r != certo] + ([] if certo in tem else [{"add": certo}])
        try:
            jira._req("PUT", f"/rest/api/3/issue/{chave}?notifyUsers=false", {"update": {"labels": ops}})
            feitos += 1
        except Exception as e:  # noqa: BLE001 — um card recusado não para os outros
            print(f"viagem: não marquei {chave}: {e}")
    return feitos


def anotar(lugares: dict, agora: float | None = None) -> list:
    """Guarda onde cada um está e devolve as mudanças vistas: (chave, de, para, segundos ou None)."""
    mudancas = []
    agora = agora or time.time()
    antes = db.kv_get("viagem_cards") or {}
    primeira = not antes
    antes = {k: [_atual(c[0]), *c[1:]] for k, c in antes.items()}     # trocar o nome não é mudar de ilha
    trocas = [[_atual(t[0]), _atual(t[1]), *t[2:]] for t in db.kv_get("viagem_trocas") or []]
    depois = {}
    for chave, nova in lugares.items():
        velha = antes.get(chave)
        if velha and velha[0] == nova:
            depois[chave] = velha
            continue
        depois[chave] = [nova, agora, not primeira]
        if velha:
            segundos = agora - velha[1] if velha[2] else None
            trocas.append([velha[0], nova, segundos, agora, chave])
            mudancas.append((chave, velha[0], nova, segundos))
        elif not primeira:
            trocas.append(["", nova, None, agora, chave])
    db.kv_set("viagem_cards", depois)
    db.kv_set("viagem_trocas", [t for t in trocas if t[3] >= agora - 30 * 86400][-20000:])
    return mudancas


def metricas(agora: float | None = None) -> dict:
    agora = agora or time.time()
    cards = db.kv_get("viagem_cards") or {}
    trocas = db.kv_get("viagem_trocas") or []
    horas = lambda s: None if s is None else round(s / 3600, 1)  # noqa: E731
    linhas = []
    for nome in ILHAS:
        aqui = [c for c in cards.values() if c[0] == nome]
        tempos = [t[2] for t in trocas if t[0] == nome and t[2] is not None]
        prazo = PRAZO_S.get(nome)
        conta = lambda pos, dias: sum(t[pos] == nome and t[3] >= agora - dias * 86400 for t in trocas)  # noqa: E731
        linhas.append({
            "ilha": nome, "agora": len(aqui),
            "entraram_24h": conta(1, 1), "entraram_7d": conta(1, 7),
            "sairam_24h": conta(0, 1), "sairam_7d": conta(0, 7),
            "tempo_medio_h": horas(statistics.mean(tempos)) if tempos else None,
            "tempo_mediano_h": horas(statistics.median(tempos)) if tempos else None,
            "tempo_maximo_h": horas(max(tempos)) if tempos else None,
            "ficaram": sum(agora - c[1] > prazo for c in aqui) if prazo else None,
        })
    n = {linha["ilha"]: linha["agora"] for linha in linhas}
    erros = [{"card": k, **e} for k, e in (db.kv_get("viagem_erros") or {}).items() if cards.get(k, [""])[0] in ("circe", "cila", "hades")]
    com_erro = n["circe"] + n["cila"]
    ativos = n["polifemo"] + com_erro + n["trinacia"]
    return {"ilhas": linhas, "total": len(cards), "em_viagem": ativos,
            "erro_pct": round(100 * com_erro / ativos) if ativos else None,
            "erros": sorted(erros, key=lambda e: e["quando"], reverse=True)[:15],
            "medido_desde": min((c[1] for c in cards.values()), default=None)}


def eventos(limite: int = 12) -> list[dict]:
    """O que os logs contam, do mais velho ao mais novo: esteira, Jano e as mudanças vistas pela ronda."""
    from . import jano_guardiao
    ev = lambda quando, card, de, para, quem: {"id": f"{card}:{para}:{int(quando)}", "quando": quando, "card": card,  # noqa: E731
                                              "de": de, "para": para, "quem": quem}
    saida = []
    for e in db.kv_get("sdlc_execucoes") or []:
        s = str(e.get("status", ""))
        if e.get("fim") and (s == "aprovado" or s.startswith("falhou")):
            ok = s == "aprovado"
            saida.append(ev(e["fim"], e["key"], "polifemo", "trinacia" if ok else "circe", "esteira aprovou" if ok else "esteira falhou"))
    for h in jano_guardiao.historico():
        ok = h.get("status") == "promovido"
        card = h.get("ramo", "?").removeprefix("sdlc:").removeprefix("esteira/")
        saida.append(ev(h.get("quando", 0), card, "trinacia", "elisios" if ok else "circe",
                        "Jano promoveu" if ok else f"Jano: {h.get('status')}"))
    for t in db.kv_get("viagem_trocas") or []:
        if len(t) > 4 and t[0]:
            saida.append(ev(t[3], t[4], _atual(t[0]), _atual(t[1]), "ronda do Jano"))
    # quem nasce não tem ilha de origem; vem em conta separada para o movimento da esteira não o empurrar para fora
    nascidos = [ev(t[3], t[4], "", "itaca", "nasceu") for t in db.kv_get("viagem_trocas") or []
                if len(t) > 4 and t[4] and not t[0]]
    quando = lambda e: e["quando"]  # noqa: E731
    return sorted(sorted(saida, key=quando)[-limite:] + sorted(nascidos, key=quando)[-limite:], key=quando)


def itaca() -> dict:
    """Contagens ao vivo (Ítaca e os destinos fora da rota): o painel pergunta junto com os ambientes."""
    cards = db.kv_get("viagem_cards") or {}
    n = lambda nome: sum(_atual(c[0]) == nome for c in cards.values())  # noqa: E731
    return {"agora": n("itaca"), "nascidos": len(cards), "elisios": n("elisios"), "cila": n("cila"), "hades": n("hades")}


def marca_de_chegada(lugares: dict, desde: dict, na_leva: set, partida: float) -> dict:
    """Quem embarcou para o QA leva a hora da partida na marca: todos da mesma leva ficam iguais."""
    return {k: partida if partida and k in na_leva and lugares.get(k) == "trinacia" else v for k, v in desde.items()}


def ronda(jira=None) -> dict:
    """Uma passada: descobre onde cada card está, anota a mudança e marca o rótulo."""
    from . import jano, jano_guardiao, sdlc_agente
    jira = jira or sdlc_agente._jira()
    if not hasattr(jira, "_req"):
        return {"ok": False, "erro": "sem GATEWAY_JIRA_TOKEN: não marco cards"}
    issues = jira.buscar_todos("project = KAN", max_total=10000)
    refinados = {r["card_key"] for r in db.query("SELECT card_key FROM odisseu_cards")}
    no_qa = {p.get("card") for p in jano_guardiao.fila() if p.get("card") and jano.embarcou(p)}
    erros = ler_atlas(jira)
    lugares = onde(issues, refinados, set(erros), no_qa, db.kv_get("viagem_falhas") or {})
    mudancas = anotar(lugares)
    desde = {k: v[1] for k, v in (db.kv_get("viagem_cards") or {}).items()}
    desde = marca_de_chegada(lugares, desde, no_qa, jano.leva())
    commits = {h["ramo"].removeprefix("sdlc:").removeprefix("esteira/"): h["sha"]
               for h in jano_guardiao.historico() if "esteira/" in h.get("ramo", "") and h.get("sha")}
    return {"ok": True, "cards": len(lugares), "marcados": marcar(issues, lugares, jira, desde),
            "comentados": contar_no_card(mudancas, erros, jira, commits=commits)}
