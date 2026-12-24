"""🚢 A viagem do card: em que ilha ele está, o rótulo `ilha-…` no Jira e as métricas de controle.

Ítaca (nasceu) → Troia (refinado pelo Odisseu) → Polifemo (em dev) → Circe (deu erro) → Trinácia (QA) → casa (concluído).
Os tempos contam a partir do que a ronda viu mudar: o que já estava numa ilha na primeira olhada não entra na média.
"""
from __future__ import annotations

import re
import statistics
import time

from . import db

ILHAS = ("itaca", "troia", "polifemo", "circe", "trinacia", "casa")
PRAZO_S = {"polifemo": 3600, "trinacia": 7200}       # passou disso, o card "ficou na ilha"
LOTE = 100                                           # rótulos por ronda: não afoga o Jira
FALAS = 30                                           # comentários de mudança por ronda
NOMES = {"itaca": "Ítaca", "troia": "Troia", "polifemo": "Polifemo", "circe": "Circe", "trinacia": "Trinácia", "casa": "casa"}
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
    for i in jira.buscar_todos(f"project = KAN AND updated >= -{minutos}m ORDER BY updated DESC", max_total=500):
        r = jira._req("GET", f"/rest/api/3/issue/{i['key']}/comment?orderBy=-created&maxResults=20")
        if erro := erro_do_atlas(r.get("comments", [])):
            erros[i["key"]] = erro
        else:
            erros.pop(i["key"], None)
    db.kv_set("viagem_erros", erros)
    db.kv_set("viagem_lido", inicio)
    return erros


def contar_no_card(mudancas: list, erros: dict, jira, limite: int = FALAS, commits: dict | None = None) -> int:
    feitos = 0
    for chave, de, para, segundos in mudancas[:limite]:
        tempo = "" if segundos is None else f" depois de {int(segundos // 3600)}h{int(segundos % 3600 // 60):02d}"
        texto = f"🚢 Saiu de {NOMES[de]}{tempo} e chegou em {NOMES[para]}."
        if para == "circe" and chave in erros:
            texto += f" O Atlas apontou: {erros[chave]['texto']}"
        if para in ("trinacia", "casa") and (sha := (commits or {}).get(chave)):
            texto += f" Commit {sha[:8]}."
        try:
            jira.comentar(chave, texto)
            feitos += 1
        except Exception as e:  # noqa: BLE001
            print(f"viagem: não comentei {chave}: {e}")
    return feitos


def ilha(status: str, chave: str, refinados: set, com_erro: set, no_qa: set) -> str:
    if status == "Concluído":
        return "casa"
    if chave in no_qa:
        return "trinacia"
    if chave in com_erro:
        return "circe"
    if status == "Em análise":
        return "trinacia"
    if status == "Em andamento":
        return "polifemo"
    return "troia" if chave in refinados else "itaca"


def onde(issues: list, refinados: set, com_erro: set, no_qa: set) -> dict:
    """{chave: ilha} de cada card (épico não é card)."""
    return {i["key"]: ilha(i["fields"]["status"]["name"], i["key"], refinados, com_erro, no_qa)
            for i in issues if i["fields"]["issuetype"]["name"] != "Epic"}


_MARCA = re.compile(r"^(ilha-.+|(itaca|troia|polifemo|circe|trinacia|casa)_.+)$")


def rotulo(nome: str, desde: float) -> str:
    """`ilha_data_hora`: quem chegou na mesma leva leva a mesma marca."""
    return f"{nome}_{time.strftime('%Y-%m-%d_%Hh%M', time.localtime(desde))}"


def marcar(issues: list, lugares: dict, jira, desde: dict, lote: int = LOTE) -> int:
    """Deixa em cada card só a marca da ilha atual. Quem está em movimento vai primeiro."""
    ordem = {"trinacia": 0, "circe": 1, "polifemo": 2, "troia": 3, "itaca": 4, "casa": 5}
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
    trocas = db.kv_get("viagem_trocas") or []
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
    erros = [{"card": k, **e} for k, e in (db.kv_get("viagem_erros") or {}).items() if cards.get(k, [""])[0] == "circe"]
    ativos = n["polifemo"] + n["circe"] + n["trinacia"]
    return {"ilhas": linhas, "total": len(cards), "em_viagem": ativos,
            "erro_pct": round(100 * n["circe"] / ativos) if ativos else None,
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
        saida.append(ev(h.get("quando", 0), card, "trinacia", "casa" if ok else "circe",
                        "Jano promoveu" if ok else f"Jano: {h.get('status')}"))
    for t in db.kv_get("viagem_trocas") or []:
        if len(t) > 4 and t[0]:
            saida.append(ev(t[3], t[4], t[0], t[1], "ronda do Jano"))
    # quem nasce não tem ilha de origem; vem em conta separada para o movimento da esteira não o empurrar para fora
    nascidos = [ev(t[3], t[4], "", "itaca", "nasceu") for t in db.kv_get("viagem_trocas") or []
                if len(t) > 4 and t[4] and not t[0]]
    quando = lambda e: e["quando"]  # noqa: E731
    return sorted(sorted(saida, key=quando)[-limite:] + sorted(nascidos, key=quando)[-limite:], key=quando)


def itaca() -> dict:
    """Quantos cards estão em Ítaca agora e quantos já nasceram: o painel pergunta junto com os ambientes."""
    cards = db.kv_get("viagem_cards") or {}
    return {"agora": sum(c[0] == "itaca" for c in cards.values()), "nascidos": len(cards)}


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
    lugares = onde(issues, refinados, set(erros), no_qa)
    mudancas = anotar(lugares)
    desde = {k: v[1] for k, v in (db.kv_get("viagem_cards") or {}).items()}
    desde = marca_de_chegada(lugares, desde, no_qa, jano.leva())
    commits = {h["ramo"].removeprefix("sdlc:").removeprefix("esteira/"): h["sha"]
               for h in jano_guardiao.historico() if "esteira/" in h.get("ramo", "") and h.get("sha")}
    return {"ok": True, "cards": len(lugares), "marcados": marcar(issues, lugares, jira, desde),
            "comentados": contar_no_card(mudancas, erros, jira, commits=commits)}
