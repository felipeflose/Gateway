"""🗿 Talos, semideus do Mac mini (22/12/2026): lê a memória a cada 10 s, age antes do travamento e explica cada decisão.

Em 21/12 o swap chegou a 8,38 GB nove minutos antes da queda e o primeiro aviso "crítico" veio dois minutos depois.
Por isso a regra olha o swap e a velocidade dele, sem esperar o macOS dizer "crítico".
O que ele faz sozinho: frear a fila, soltar modelos, desligar os apps da lista para caber um modelo pesado (talos_apps),
fechar o Ollama se o chip esquentar demais e religar ao esfriar (talos_calor), e reiniciar o fseventsd inchado (talos_cura).
Nunca apaga arquivo nem reinicia o Mac.
"""
from __future__ import annotations

import json
import logging
import re
import subprocess
import time
from collections import deque

from . import audit, db, disco, macmem, quiron_memoria

log = logging.getLogger("gateway")

SWAP_PADRAO_GB, SWAP_MIN_GB, SWAP_MAX_GB = 6.0, 5.0, 6.5   # a análise do Claude só mexe dentro desta faixa
SWAP_PASSO_GB, LIMITE_ESPERA_S = 0.25, 1800   # o limite sobe de pouco em pouco, no máximo a cada 30 min
SUBIDA_GB, SUBIDA_JANELA_S = 2.0, 300
LIVRE_FOLGADO_GB = 3.0      # com isto livre, swap alto é sobra antiga, não perigo
LIVRE_MINIMO_GB = 0.5       # o modelo de 14b trabalha normalmente com ~0,9 GB livres: com 1,0 o freio cortava a esteira (22/12/2026)
SWAP_VIVO_GB = 0.5          # swap alto só é perigo se subiu isto em 5 min: em 22/12, 32 cortes foram por swap antigo e parado
SWAP_NUNCA_GB = 7.0         # daqui para cima é perigo mesmo parado...
LIVRE_COM_PARADO_GB = 2.0   # ...se sobra menos que isto: em 23/12, 28 de 30 cortes por swap parado tinham 2 GB ou mais
LEITURA_S, EFEITO_S = 60, 90
PAUSA_AGIU_S, PAUSA_SEM_ACAO_S = 60, 600
PIOROU_GB = 0.5             # swap subiu isto desde a última ação: a pausa acaba
TETO_SWAP_GB, TETO_LIVRE_GB = 7.5, 1.5   # perto da queda de 21/12 (8,4 GB): freia mesmo quem já foi freado 2 vezes
GUARDA_DIAS = 30
PARADA_S = 180              # sem leitura por mais que isto = Mac (ou Gateway) parado
CHAVE_LIMITE = "talos_swap_gb"
PORQUE_MEMORIA = {
    "travamentos_7d": "O objetivo é zero.", "critico_sem_alivio_24h": "Vezes em que faltou memória e nada foi solto.",
    "swap_gb": "Memória jogada no disco. Em 21/12 chegou a 8,4 GB antes da queda.", "wired_gb": "Memória que o Mac não consegue liberar.",
    "livre_gb": "Folga para o sistema respirar.", "trocas_modelo_1h": "Cada troca carrega vários GB de novo.",
    "cedeu_a_vez_24h": "Trabalho cortado e refeito: gasta memória à toa.", "freios_24h": "Muitos freios = a causa continua lá."}
ACOES_CLAUDE = ("soltar_modelos", "ajustar_limite_swap", "nada")

PROGRAMAS = [("Ollama (IA)", r"(?:^|/)(?:ollama|llama-server)(?:\s|$)|Ollama\.app/"), ("Chrome", r"Google Chrome"), ("VS Code", r"Visual Studio Code"),
             ("Claude", r"claude"), ("agy", r"\bagy\b|antigravity"), ("Java", r"java|opensearch"),
             ("PostgreSQL", r"postgres"), ("Drive", r"Google Drive"), ("Python", r"python"), ("Node", r"\bnode\b")]

APP = "mac-mini"
MACMON = "/opt/homebrew/bin/macmon"   # lê os sensores do Apple Silicon sem sudo (brew install macmon)
TEMP_MAX_C = 85
MANIFESTO = {"description": "O próprio Mac mini: memória, swap, disco, energia e paradas. O código dele mora no Gateway.",
             "owner": "felipe", "jira_epic": "KAN-1", "epico_emprestado": True,
             "sdlc": {"pasta": "~/Gateway", "testes": ".venv/bin/python -m pytest -q"}}

_serie: deque = deque(maxlen=60)
_cache: dict = {"t": 0.0, "v": None}
_estado = {"leitura": 0.0, "acao": 0.0, "pausa": 0.0, "tarefa": None, "swap": 0.0}


def zerar() -> None:
    _serie.clear()
    _estado.update(leitura=0.0, acao=0.0, pausa=0.0, tarefa=None, swap=0.0, aperto_ate=0.0)
    _cache.update(t=0.0, v=None)


def cadastrar() -> None:
    """O Mac entra como app de sistema (igual ao Gateway): assim o Talos aparece onde todo semideus aparece."""
    agora = time.time()
    db.execute("INSERT INTO apps(name, manifest, status, created_at, updated_at) VALUES(?,?,'sistema',?,?) "
               "ON CONFLICT(name) DO UPDATE SET manifest=excluded.manifest, status='sistema', updated_at=excluded.updated_at",
               (APP, json.dumps(MANIFESTO, ensure_ascii=False), agora, agora))


def limite_swap() -> float:
    return min(SWAP_MAX_GB, max(SWAP_MIN_GB, float(db.kv_get(CHAVE_LIMITE) or SWAP_PADRAO_GB)))


def _decisoes_desde(desde: float, *regras: str, so_cortes: bool = False) -> int:
    marcas = ",".join("?" * len(regras))
    corte = " AND acao='frear'" if so_cortes else ""
    return db.one(f"SELECT COUNT(*) AS n FROM memoria_decisoes WHERE quem='regra' AND regra IN ({marcas}) AND ts>?{corte}",
                  (*regras, desde))["n"]


def ajustar_limite(agora: float, mem: dict) -> float | None:
    """Felipe, 24/12/2026: o limite do freio sobe conforme a necessidade, até 6,5 GB. Aperto de verdade ou 6 h sem
    corte devolvem ao padrão. Devolve o limite novo, ou None se não mudou."""
    atual = limite_swap()
    mudou = db.one("SELECT COALESCE(MAX(ts), 0) AS t FROM memoria_decisoes WHERE quem='limite'")["t"]
    if mem["swap_gb"] >= SWAP_NUNCA_GB or _decisoes_desde(agora - 3600, "teto_swap", "livre_no_fim"):
        novo, porque = min(atual, SWAP_PADRAO_GB), "o Mac apertou de verdade"
    elif agora - mudou >= LIMITE_ESPERA_S and _decisoes_desde(max(mudou, agora - 3600), "swap_alto", so_cortes=True) >= 2:
        novo, porque = min(SWAP_MAX_GB, atual + SWAP_PASSO_GB), "2 ou mais cortes por swap sem aperto de verdade"
    elif not _decisoes_desde(agora - 6 * 3600, "swap_alto", so_cortes=True):
        novo, porque = min(atual, SWAP_PADRAO_GB), "6 h sem corte por swap"
    else:
        return None
    if novo == atual:
        return None
    db.kv_set(CHAVE_LIMITE, novo)
    # quem='limite': não é alívio de memória, fica fora das contas de ações que ajudaram
    registrar("limite", "limite_swap", "ajustar_limite", f"{porque}: {atual} -> {novo} GB", f"limite de swap {novo} GB", mem, agora)
    return novo


# ---------------------------------------------------------------- medir
def somar_programas(texto_ps: str) -> dict:
    soma: dict[str, int] = {}
    for linha in texto_ps.splitlines():
        m = re.match(r"\s*(\d+)\s+(.*)", linha)
        if m:
            nome = next((n for n, p in PROGRAMAS if re.search(p, m[2], re.I)), "Sistema e outros")
            soma[nome] = soma.get(nome, 0) + int(m[1])
    return {k: round(v / 2**20, 2) for k, v in sorted(soma.items(), key=lambda x: -x[1])}


def _sh(*cmd: str) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout
    except Exception:  # noqa: BLE001
        return ""


def _modelo_ativo(q) -> str | None:
    t = getattr(q, "_active", None)
    return getattr(t, "model", None)


def temperatura() -> float | None:
    """Temperatura média da CPU em °C. None quando o sensor não responde."""
    try:
        t = json.loads(_sh(MACMON, "pipe", "-s", "1", "-i", "200"))["temp"]["cpu_temp_avg"]
    except (ValueError, KeyError, TypeError):
        return None
    return round(t, 1) if t > 0 else None


def gravar_leitura(q, agora: float, mem: dict) -> None:
    modelo = _modelo_ativo(q)
    db.garantir_modelo(modelo)
    db.execute("INSERT OR IGNORE INTO memoria_leituras(ts, nivel, livre_gb, swap_gb, wired_gb, disco_gb, modelo, programas, temp_c) "
               "VALUES(?,?,?,?,?,?,?,?,?)",
               (agora, mem["nivel"], mem["livre_gb"], mem["swap_gb"], mem["wired_gb"], disco.livre_gb(), modelo,
                json.dumps(somar_programas(_sh("ps", "-Ao", "rss=,command=")), ensure_ascii=False), temperatura()))
    db.execute("DELETE FROM memoria_leituras WHERE ts<?", (agora - GUARDA_DIAS * 86400,))


# ---------------------------------------------------------------- decidir
def subida_swap(agora: float) -> float:
    recentes = [s for t, s in _serie if agora - t <= SUBIDA_JANELA_S]
    return round(recentes[-1] - min(recentes), 2) if recentes else 0.0


def no_teto(mem: dict) -> bool:
    return mem["swap_gb"] >= TETO_SWAP_GB and mem["livre_gb"] < TETO_LIVRE_GB


def avaliar(mem: dict, subida: float, limite: float) -> tuple[str, str] | None:
    """(regra, porquê em português) ou None. Só conta, sem efeito."""
    livre, swap = mem["livre_gb"], mem["swap_gb"]
    if no_teto(mem):
        return "teto_swap", f"swap em {swap} GB, perto da queda de 21/12 (8,4 GB), com só {livre} GB livres"
    if livre < LIVRE_MINIMO_GB and mem["nivel"] >= macmem.AVISO:
        return "livre_no_fim", f"só {livre} GB livres (mínimo {LIVRE_MINIMO_GB}) e o macOS já avisa pressão"
    parado_perigoso = swap >= SWAP_NUNCA_GB and livre < LIVRE_COM_PARADO_GB
    if swap >= limite and livre < LIVRE_FOLGADO_GB and (subida >= SWAP_VIVO_GB or parado_perigoso):
        return "swap_alto", f"swap em {swap} GB (limite {limite}), subiu {subida} GB em 5 min, com só {livre} GB livres"
    if subida >= SUBIDA_GB and swap >= 4.5 and livre < LIVRE_FOLGADO_GB:
        return "swap_subindo", f"swap subiu {subida} GB em 5 min e está em {swap} GB"
    return None


def registrar(quem: str, regra: str, acao: str, porque: str, resultado: str, mem: dict, agora: float, ref=None) -> None:
    db.execute("INSERT INTO memoria_decisoes(ts, quem, regra, acao, porque, resultado, antes, ref) VALUES(?,?,?,?,?,?,?,?)",
               (agora, quem, regra, acao, porque[:600], resultado[:300],
                json.dumps({k: mem[k] for k in ("nivel", "livre_gb", "swap_gb", "wired_gb")}), ref))


def _aliviar(q, teto: bool = False) -> tuple[str, str, str | None]:
    from . import zeus_porta
    if not zeus_porta.pode("talos", "soltar modelo: aliviar a memória"):
        return ("nada", "o Zeus não autorizou", None)
    ref = q.frear(teto=True) if teto else q.frear()
    if ref:
        quiron_memoria.AVISOS.clear()          # a regra antiga não puxa outro freio em cima deste
        audit.record("talos", "freio_memoria", ref=ref)
        return "frear", "tarefa devolvida para a fila e modelo solto" + ("; modelo grande espera o swap baixar, até 10 min" if teto else ""), ref
    n = q.aliviar_memoria()
    if n:
        return "soltar_modelos", f"{n} modelo(s) saíram da memória", None
    if macmem.ativo():                        # sem modelo para soltar: abre espaço desligando apps
        from . import talos_apps
        dono = getattr(getattr(q, "_active", None), "app", None)
        if nomes := talos_apps.liberar({dono}, q):
            return "desligar_apps", f"não havia modelo para soltar: desliguei {', '.join(nomes)}", None
    return "nada", "a fila não tinha o que soltar: a memória está com outros programas ou a tarefa já foi freada 2 vezes", None


def _em_pausa(agora: float, ativa: str | None, mem: dict) -> bool:
    """Depois de agir, espera um pouco. Se não tinha o que soltar, a espera é longa, mas acaba se entrou outra tarefa ou se
    piorou: em 22/12, 08:54, o phi4 entrou nessa pausa e o swap foi a 7,8 GB sem ninguém agir."""
    passou = agora - _estado["acao"]
    if passou >= _estado["pausa"]:
        return False
    if _estado["pausa"] <= PAUSA_AGIU_S or passou < PAUSA_AGIU_S:
        return True
    return ativa == _estado["tarefa"] and mem["swap_gb"] < _estado["swap"] + PIOROU_GB


def olhar(q, agora: float, mem: dict) -> bool:
    """Chamado a cada 10 s pelo guardião. True = agiu agora. Age primeiro e mede depois: com o Mac engasgado, medir demora."""
    _serie.append((agora, mem["swap_gb"]))
    try:
        return _agir(q, agora, mem)
    finally:
        _medir(q, agora, mem)


def _medir(q, agora: float, mem: dict) -> None:
    if agora - _estado["leitura"] >= LEITURA_S:
        _estado["leitura"] = agora
        try:
            gravar_leitura(q, agora, mem)
            medir_efeito(agora, mem)
        except Exception:  # noqa: BLE001 — medir nunca pode impedir o freio
            log.exception("leitura de memória do Talos falhou")


def _agir(q, agora: float, mem: dict) -> bool:
    ativo = getattr(q, "_active", None)
    ativa = getattr(ativo, "task_id", None)
    meta = getattr(ativo, "meta", None)
    if isinstance(meta, dict) and meta.get("freio_pedido"):
        return False
    if _em_pausa(agora, ativa, mem):
        return False
    motivo = avaliar(mem, subida_swap(agora), limite_swap())
    if not motivo:
        return False
    teto = motivo[0] in ("teto_swap", "livre_no_fim") or mem["nivel"] >= macmem.CRITICO
    acao, resultado, ref = _aliviar(q, teto)
    _estado.update(tarefa=ativa, swap=mem["swap_gb"], acao=agora, pausa=PAUSA_SEM_ACAO_S if acao == "nada" else PAUSA_AGIU_S)
    registrar("regra", motivo[0], acao, motivo[1], resultado, mem, agora, ref)
    return acao != "nada"


def cuidar(q, agora: float, mem: dict, avisar) -> None:
    """O que o Talos faz além do freio. Um passo que falha não para os outros. Guardião desligado (testes): nada."""
    if not macmem.ativo():
        return
    from . import pegada, talos_apps, talos_calor, talos_cura
    for nome, passo in (("apps", lambda: talos_apps.ajustar(q, agora, mem)),
                        ("calor", lambda: talos_calor.ajustar(q, agora, mem)),
                        ("limite", lambda: ajustar_limite(agora, mem)),
                        ("medida", lambda: pegada.vigiar(agora, avisar)),
                        ("cura", lambda: talos_cura.curar(agora, mem, avisar))):
        try:
            passo()
        except Exception:  # noqa: BLE001
            log.exception("o passo %s do Talos falhou", nome)


def aperto_novo(agora: float) -> bool:
    """True só no começo de um aperto sem alívio. O guardião olha a cada 10 s: o mesmo aperto contava dezenas de vezes."""
    novo = agora > _estado.get("aperto_ate", 0.0)
    _estado["aperto_ate"] = agora + 120
    return novo


def medir_efeito(agora: float, mem: dict) -> None:
    """Uns 90 s depois de agir, mede de novo: a decisão ajudou?"""
    for d in db.query("SELECT id, antes FROM memoria_decisoes WHERE depois IS NULL AND ts<=?", (agora - EFEITO_S,)):
        a = json.loads(d["antes"])
        ajudou = mem["swap_gb"] <= a["swap_gb"] - 0.3 or mem["livre_gb"] >= a["livre_gb"] + 1.0
        db.execute("UPDATE memoria_decisoes SET depois=?, ajudou=? WHERE id=?",
                   (json.dumps({k: mem[k] for k in ("nivel", "livre_gb", "swap_gb", "wired_gb")}), int(ajudou), d["id"]))


# ---------------------------------------------------------------- explicar
def paradas(agora: float, dias: int = 7) -> list[dict]:
    ts = [r["ts"] for r in db.query("SELECT ts FROM memoria_leituras WHERE ts>? ORDER BY ts", (agora - dias * 86400,))] + [agora]
    return [{"de": a, "ate": b, "min": round((b - a) / 60, 1)} for a, b in zip(ts, ts[1:]) if b - a > PARADA_S]


def _energia() -> dict:
    a, g = _sh("pmset", "-g", "assertions"), _sh("pmset", "-g")
    m = re.search(r"autorestart\s+(\d)", g)
    return {"acordado": int(bool(re.search(r"PreventUserIdleSystemSleep\s+1", a))), "religa": int(m[1]) if m else 0}


def metricas(agora: float) -> list[dict]:
    e, par = _energia(), paradas(agora)
    ult = db.one("SELECT programas, disco_gb, temp_c FROM memoria_leituras ORDER BY ts DESC LIMIT 1")
    prog = json.loads(ult["programas"]) if ult else {}
    fora = round(sum(v for k, v in prog.items() if k != "Ollama (IA)"), 2)
    ef = db.one("SELECT COUNT(*) AS n, COALESCE(SUM(ajudou),0) AS s FROM memoria_decisoes "
                "WHERE acao<>'nada' AND quem='regra' AND ajudou IS NOT NULL AND ts>?", (agora - 7 * 86400,))
    sem = db.one("SELECT COUNT(*) AS n FROM memoria_decisoes WHERE acao='nada' AND quem='regra' AND ts>?", (agora - 86400,))
    an = db.kv_get("talos_analise") or {}
    temp = (ult or {}).get("temp_c")
    linhas = [
        ("temperatura_c", "Temperatura do chip (°C)", 999 if temp is None else temp, "<=", TEMP_MAX_C, "Quente demais, o chip reduz a velocidade. 999 = sem leitura do sensor."),
        ("mac_acordado", "Mac impedido de dormir (1 = sim)", e["acordado"], ">=", 1, "Dormindo, tudo para por ~15 min de cada vez."),
        ("religa_apos_luz", "Mac religa sozinho após falta de luz (1 = sim)", e["religa"], ">=", 1, "Sem isto, uma queda de luz deixa tudo desligado."),
        ("minutos_parado_7d", "Minutos parado em 7 dias", round(sum(p["min"] for p in par), 1), "<=", 10, "Soma dos buracos sem leitura: queda, sono ou tela de senha."),
        ("maior_parada_7d_min", "Maior parada em 7 dias (min)", max((p["min"] for p in par), default=0), "<=", 5, "Mostra quanto demora para tudo voltar."),
        ("subida_swap_5min_gb", "Subida do swap em 5 min (GB)", subida_swap(agora), "<=", SUBIDA_GB, "Swap subindo rápido foi o sinal antes da queda de 21/12."),
        ("fora_da_ia_gb", "Memória dos programas fora da IA (GB)", fora, "<=", 5.0, "O que sobra para a IA depende disto."),
        ("disco_livre_gb", "Disco livre (GB)", round((ult or {}).get("disco_gb") or 0, 1), ">=", 15, "O swap mora no disco: sem espaço, o Mac trava."),
        ("acoes_que_ajudaram_pct", "Ações que aliviaram a memória em 7 dias (%)", round(100 * ef["s"] / ef["n"]) if ef["n"] else 100, ">=", 70, "Se cair, a regra está errada. Sem ação no período, conta 100."),
        ("alertas_sem_acao_24h", "Alertas sem nada a soltar em 24 h", sem["n"], "<=", 2, "A memória está com algo que o Talos não pode fechar."),
        ("horas_sem_analise", "Horas desde a última análise do Claude", round((agora - an["quando"]) / 3600, 1) if an else 999, "<=", 8, "O segundo par de olhos está vivo?"),
    ]
    return [{"id": i, "nome": n, "valor": v, "meta": f"{s} {m}", "ok": v <= m if s == "<=" else v >= m, "porque": p}
            for i, n, v, s, m, p in linhas]


def todas(agora: float) -> list[dict]:
    """As 19 medidas ao vivo. Guardadas por 20 s: várias telas perguntam ao mesmo tempo."""
    if not _cache["v"] or not 0 <= agora - _cache["t"] < 20:
        _cache.update(t=agora, v=[{"porque": PORQUE_MEMORIA.get(m["id"], ""), **m} for m in quiron_memoria.metricas(agora)] + metricas(agora))
    return _cache["v"]


def saude(agora: float) -> dict:
    """No formato dos outros semideuses. Ele mesmo age; por isso medida fora da meta não abre card nem chama o N2."""
    mem = macmem.estado()
    achados = [{"tipo": m["id"], "severidade": "media", "titulo": m["nome"], "detalhe": f"{m['valor']} (meta {m['meta']}). {m['porque']}",
                "autocura_possivel": True, "exige_n2": False, "arquivos_sugeridos": "gateway/talos.py"} for m in todas(agora) if not m["ok"]]
    perigo = avaliar(mem, subida_swap(agora), limite_swap()) or (mem["nivel"] >= macmem.CRITICO and ("critico", "pressão crítica"))
    status = "critico" if perigo else "atencao" if achados else "ok"
    texto = [f"Status: {status} | livre {mem['livre_gb']} GB, swap {mem['swap_gb']} GB, presa {mem['wired_gb']} GB, pressão {mem['nome']}"]
    r = {"app": APP, "status": status, "erros_ativos": len(achados), "achados": achados, "verificado_em": agora,
         "resumo_texto": "\n".join(texto + [f"- {a['titulo']}: {a['detalhe']}" for a in achados])}
    db.kv_set(f"semideus_saude_{APP}", r)
    return r


def slos(agora: float) -> dict:
    from . import panteao
    return panteao.avaliar_slos([panteao.slo(m["id"], m["nome"], m["valor"], "", m["meta"], m["ok"], critica=False, detalhe=m["porque"])
                                 for m in todas(agora)])


def por_modelo(leituras: list[dict]) -> list[dict]:
    """Temperatura por modelo, do mais quente para o mais frio. Cada leitura vale cerca de um minuto."""
    grupos: dict[str, list[float]] = {}
    for x in leituras:
        if x.get("temp_c") is not None:
            grupos.setdefault(x.get("modelo") or "nenhum na fila", []).append(x["temp_c"])
    linhas = [{"modelo": m, "minutos": len(t), "media_c": round(sum(t) / len(t), 1), "pico_c": round(max(t), 1),
               "quente_pct": round(100 * sum(v > TEMP_MAX_C for v in t) / len(t))} for m, t in grupos.items()]
    return sorted(linhas, key=lambda x: -x["media_c"])


def cards_24h(agora: float) -> list[dict]:
    """Cards concluídos (aprovados/aplicados) por hora nas últimas 24 h, separados por LLM local × agy."""
    hora_fim = int(agora // 3600) * 3600
    horas = [hora_fim - i * 3600 for i in range(23, -1, -1)]
    baldes = {h: {"ts": min(agora, float(h + 1800)), "hora": float(h), "local": 0, "agy": 0} for h in horas}
    inicio = float(horas[0])
    por_id: dict[tuple[str, int], dict] = {}
    sem_id: list[dict] = []
    try:
        rows = db.query("SELECT chave, quando, dados FROM sdlc_historico WHERE tipo='execucao' AND quando>=?", (inicio - 3600,))
    except Exception:  # noqa: BLE001
        rows = []
    fontes = []
    for r in rows:
        try:
            d = json.loads(r["dados"])
        except Exception:  # noqa: BLE001
            continue
        if isinstance(d, dict):
            d.setdefault("key", r.get("chave"))
            fontes.append(d)
    for d in (db.kv_get("sdlc_execucoes") or []):
        if isinstance(d, dict):
            fontes.append(d)
    for e in fontes:
        k = e.get("key")
        ref = e.get("inicio") if e.get("inicio") is not None else e.get("fim")
        if k and ref is not None:
            por_id[(str(k), round(float(ref)))] = e
        else:
            sem_id.append(e)
    for e in list(por_id.values()) + sem_id:
        if e.get("status") not in ("aprovado", "aplicado"):
            continue
        quando = e.get("fim") if e.get("fim") is not None else e.get("inicio")
        if quando is None:
            continue
        h = int(float(quando) // 3600) * 3600
        if h not in baldes:
            continue
        orig = "agy" if str(e.get("modelo") or "").startswith("agy/") else "local"
        baldes[h][orig] += 1
    return [baldes[h] for h in horas]


def dossie(agora: float) -> dict:
    leituras = db.query("SELECT ts, nivel, livre_gb, swap_gb, wired_gb, temp_c, modelo FROM memoria_leituras WHERE ts>? ORDER BY ts",
                        (agora - 86400,))
    passo = max(1, len(leituras) // 144)
    ult = db.one("SELECT programas FROM memoria_leituras ORDER BY ts DESC LIMIT 1")
    decisoes = db.query("SELECT * FROM memoria_decisoes ORDER BY ts DESC LIMIT 60")
    for d in decisoes:
        d["antes"], d["depois"] = json.loads(d["antes"]), json.loads(d["depois"]) if d["depois"] else None
    from . import talos_calor, talos_llm
    return {"agora": agora, "memoria": macmem.estado(), "limite_swap_gb": limite_swap(),
            "modo_calor": talos_calor.estado(),
            "metricas": todas(agora), "programas_gb": json.loads(ult["programas"]) if ult else {},
            "leituras": leituras[::-1][::passo][::-1], "por_modelo": por_modelo(leituras), "cards_24h": cards_24h(agora), "llm_24h": talos_llm.llm_24h(agora),
            "decisoes": decisoes, "paradas": paradas(agora),
            "analise": db.kv_get("talos_analise")}


# ---------------------------------------------------------------- aplicar a análise do Claude
def aplicar_analise(q, analise: dict, agora: float) -> dict:
    """Só passam as ações da lista, dentro da faixa. O resto vira recomendação, sem efeito."""
    mem, feitas = macmem.estado(max_age_s=0), []
    for a in [x for x in (analise.get("acoes") or []) if isinstance(x, dict)][:3]:
        acao, porque = str(a.get("acao")), str(a.get("porque") or "sem motivo informado")
        if acao == "nada":
            continue
        if acao not in ACOES_CLAUDE:
            resultado = "recusada: fora da lista de ações permitidas"
        elif acao == "soltar_modelos" and not __import__("gateway.zeus_porta", fromlist=["pode"]).pode("talos", "soltar modelo: análise do Claude"):
            resultado = "o Zeus não autorizou"
        elif acao == "soltar_modelos":
            resultado = f"{q.aliviar_memoria()} modelo(s) saíram da memória"
        else:
            try:
                novo = round(min(SWAP_MAX_GB, max(SWAP_MIN_GB, float(a.get("valor")))), 1)
                antes = limite_swap()
                db.kv_set(CHAVE_LIMITE, novo)
                resultado = f"limite de swap: {antes} -> {novo} GB"
            except (TypeError, ValueError):
                resultado = "recusada: valor inválido"
        registrar("claude", "analise", acao[:60], porque, resultado, mem, agora)
        feitas.append({"acao": acao[:60], "resultado": resultado})
    guardada = {"quando": agora, "risco": str(analise.get("risco") or "?")[:10], "acoes": feitas,
                **{k: str(analise.get(k) or "")[:1200] for k in ("diagnostico", "causa", "recomendacao", "motivo", "modelo")},
                "fora": [m["id"] for m in todas(agora) if not m["ok"] and m["id"] != "horas_sem_analise"]}
    db.kv_set("talos_analise", guardada)
    db.kv_set("talos_analises", ((db.kv_get("talos_analises") or []) + [guardada])[-200:])
    audit.record("talos", "analise_claude", kind=guardada["risco"])
    return guardada
