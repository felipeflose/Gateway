import os, json, time, threading, subprocess, base64, urllib.request, traceback
from pathlib import Path
from . import db, audit, registry, sdlc, sdlc_laco, sdlc_parte, sdlc_agora
from .sdlc import SdlcErro

INTERVALO = 300


class Jira:
    """Fala com o Jira de verdade. Token só por variável de ambiente; nunca imprimir."""
    def __init__(self):
        self.base = os.environ.get("GATEWAY_JIRA_URL", "https://feelipflose.atlassian.net")
        cred = f'{os.environ.get("GATEWAY_JIRA_EMAIL", "")}:{os.environ.get("GATEWAY_JIRA_TOKEN", "")}'
        self.cab = {"Authorization": "Basic " + base64.b64encode(cred.encode()).decode(),
                    "Content-Type": "application/json", "Accept": "application/json"}

    def _req(self, metodo, caminho, corpo=None):
        dados = json.dumps(corpo).encode() if corpo is not None else None
        req = urllib.request.Request(self.base + caminho, data=dados, headers=self.cab, method=metodo)
        with urllib.request.urlopen(req, timeout=30) as r:
            txt = r.read()
            return json.loads(txt) if txt else {}

    def mover(self, key, status):
        ts = self._req("GET", f"/rest/api/3/issue/{key}/transitions")["transitions"]
        t = next((t for t in ts if t["to"]["name"].lower() == status.lower()), None)
        if t:
            self._req("POST", f"/rest/api/3/issue/{key}/transitions", {"transition": {"id": t["id"]}})

    def comentar(self, key, texto):
        pedacos = [texto[i:i + 30000] for i in range(0, len(texto), 30000)] or [""]
        for n, p in enumerate(pedacos, 1):
            if len(pedacos) > 1:
                p = f"({n}/{len(pedacos)})\n" + p
            corpo = {"body": {"type": "doc", "version": 1, "content": [
                {"type": "codeBlock", "content": [{"type": "text", "text": p}]}]}}
            self._req("POST", f"/rest/api/3/issue/{key}/comment", corpo)

    def tirar_label(self, key, label):
        self._req("PUT", f"/rest/api/3/issue/{key}", {"update": {"labels": [{"remove": label}]}})


def _sdlc_cfg(app):
    a = registry.get(app)
    return ((a or {}).get("manifest") or {}).get("sdlc") or {}


def _pasta(app):
    a = registry.get(app)
    if not a or "sdlc" not in a["manifest"]:
        raise SdlcErro(f"app {app} sem bloco sdlc no manifesto")
    return Path(os.path.expanduser(a["manifest"]["sdlc"]["pasta"]))


def _salvar(ex):
    lista = [e for e in (db.kv_get("sdlc_execucoes") or []) if e["key"] != ex["key"]]
    db.kv_set("sdlc_execucoes", (lista + [ex])[-50:])


def _perguntar(modelo, prompt, temperatura=0.2, **_):
    return sdlc_parte.pedir(modelo, prompt, temperatura)


def _jira():
    if os.environ.get("GATEWAY_JIRA_TOKEN"):
        return Jira()
    from .sdlc_jira_mcp import JiraMcp
    return JiraMcp()


def _rodada(jira, cards=None):
    if cards is None:
        cards = lambda: sdlc.cards_prontos(buscar=getattr(jira, "buscar", None))
    todos = cards()
    prontos = [c for c in todos if not c.get("erro")]
    demandas = [{"key": c["key"], "app": c.get("app", ""), "situacao": "card incompleto: " + c["erro"]}
                for c in todos if c.get("erro")]
    pulados, card = [], None
    for c in prontos:
        try:
            pasta = _pasta(c["app"])
            ok = c["spec"].strip().lower() == "card" or (pasta / c["spec"]).is_file()
            motivo = f"spec {c['spec']} não existe em {pasta}"
        except SdlcErro as e:
            ok, motivo = False, str(e)
        if ok:
            card = c
            break
        pulados.append(c["key"])
        demandas.append({"key": c["key"], "app": c["app"], "situacao": "pulado: " + motivo})
    if card:
        demandas.append({"key": card["key"], "app": card["app"], "situacao": "escolhido"})
    vistos = set(pulados) | ({card["key"]} if card else set())
    demandas += [{"key": c["key"], "app": c["app"], "situacao": "na fila"} for c in prontos if c["key"] not in vistos]
    db.kv_set("sdlc_ultima_rodada", {"quando": time.time(), "cards": [c["key"] for c in prontos], "pulados": pulados,
                                     "escolhido": card["key"] if card else None, "demandas": demandas})
    for k in pulados:
        audit.record("sdlc", "pulado", target=k, status="pulado")
    if card is None:
        return {"key": pulados[0], "status": "pulado"} if pulados else None
    key = card["key"]
    jira.mover(key, "Em andamento")
    inicio = time.time()
    try:
        pasta = _pasta(card["app"])
        sdlc_agora.marcar(card["app"], key, card["spec"], "card")
        vivo = sdlc_agora.vivo(card["app"], key, card["spec"], _perguntar, sdlc_laco._modelos()[1])
        res = sdlc_laco.executar(card, pasta, vivo)
    except Exception as e:
        res = {"status": "falhou", "voltas": 0, "diff": "", "motivo": str(e)[:500], "log": traceback.format_exc()}
    ex = {"key": key, "app": card.get("app"), "status": res["status"], "voltas": res["voltas"],
          "motivo": res.get("motivo", ""), "diff": res.get("diff", "")[:20000], "inicio": inicio, "fim": time.time(),
          "nivel": res.get("nivel", ""), "modelo": res.get("modelo", ""), "log": res.get("log", "")[-100000:]}
    if ex["status"] == "aprovado":
        # COMPLETE: commit no worktree (sdlc.preparar(pasta, key) devolve o caminho dele):
        #   git -C <worktree> add -A
        #   git -C <worktree> -c user.name=esteira -c user.email=esteira@local commit -m "<key>: esteira sdlc"
        # (subprocess.run com check=True e capture_output=True)
        subprocess.run(["git", "-C", str(sdlc.preparar(pasta, key)), "add", "-A"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(sdlc.preparar(pasta, key)), "-c", "user.name=esteira", "-c", "user.email=esteira@local", "commit", "-m", f"{key}: esteira sdlc"], check=True, capture_output=True)
        jira.mover(key, "Em revisão")
        if _sdlc_cfg(card["app"]).get("auto_aplicar", True):
            jira.comentar(key, f"Esteira: aprovado em {ex['voltas']} volta(s) ({ex['nivel']} · {ex['modelo']}). Merge automático.")
            _salvar(ex)
            try:
                ex = aplicar(key, jira)
            except Exception as e:
                ex["motivo"] = (ex["motivo"] + " | merge automático falhou: " + str(e)[:200]).strip(" |")
        else:
            jira.comentar(key, f"Esteira: aprovado em {ex['voltas']} volta(s). Falta clicar em aplicar.")
    else:
        jira.mover(key, "Tarefas pendentes")
        jira.tirar_label(key, "pronto-para-ia")
        jira.comentar(key, f"Esteira: {ex['status']}. Motivo: {ex['motivo']}"
                      + (f"\n\nLog completo:\n{ex['log']}" if ex.get("log") else ""))
    _salvar(ex)
    sdlc_agora.marcar(card["app"], key, card["spec"], "pronto" if ex["status"] in ("aprovado", "aplicado") else "falhou",
                      nota=(ex["motivo"] or "")[:200])
    audit.record("sdlc", ex["status"], app=card.get("app"), target=key)
    return ex


def aplicar(key, jira):
    ex = next((e for e in (db.kv_get("sdlc_execucoes") or []) if e["key"] == key), None)
    if not ex or ex["status"] != "aprovado":
        raise SdlcErro(f"{key} não está aprovado")
    pasta = _pasta(ex["app"])
    # COMPLETE, nesta ordem:
    #   1. subprocess.run(["git", "-C", str(pasta), "merge", "--ff-only", f"sdlc/{key}"], check=True, capture_output=True)
    #   2. sdlc.limpar(pasta, key)
    #   3. jira.mover(key, "Concluído")
    #   4. ex["status"] = "aplicado"; _salvar(ex); audit.record("sdlc", "aplicado", app=ex["app"], target=key)
    #   5. return ex
    subprocess.run(["git", "-C", str(pasta), "merge", "--ff-only", f"esteira/{key}"], check=True, capture_output=True)
    sdlc.limpar(pasta, key)
    jira.mover(key, "Concluído")
    ex["status"] = "aplicado"
    _salvar(ex)
    audit.record("sdlc", "aplicado", app=ex["app"], target=key)
    return ex


def start_worker():
    if os.environ.get("GATEWAY_SDLC", "1") == "0":
        return None
    def laco():
        while True:
            try:
                j = _jira()
                r = _rodada(j)
            except Exception as e:
                r = None
                audit.record("sdlc", "erro", status="erro", error=str(e)[:300])
            if r and r.get("status") != "pulado":
                time.sleep(10)
            else:
                time.sleep(getattr(j, "intervalo", INTERVALO) if "j" in locals() else INTERVALO)
    t = threading.Thread(target=laco, name="sdlc-agente", daemon=True)
    t.start()
    return t
