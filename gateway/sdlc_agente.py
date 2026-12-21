import os, json, re, time, threading, subprocess, base64, urllib.error, urllib.request, traceback
from pathlib import Path
from . import db, audit, registry, sdlc, sdlc_laco, sdlc_parte, sdlc_agora, sdlc_caixa, sdlc_validar, sdlc_seguranca
from .sdlc import SdlcErro

INTERVALO = 300  # fallback se event-driven falhar


_URL_ADF_RE = re.compile(r"(https?://[^\s<>\"'|\[\]]+)")


def _nos_texto_adf(linha: str) -> list[dict]:
    """Divide linha em nós ADF transformando URLs em links clicáveis (`marks` type=link)."""
    nos: list[dict] = []
    pos = 0
    for m in _URL_ADF_RE.finditer(linha):
        url = m.group(1)
        while url and (url[-1] in ".,;:!?" or (url.endswith(")") and url.count(")") > url.count("("))):
            url = url[:-1]
        if not url:
            continue
        inicio, fim = m.start(1), m.start(1) + len(url)
        if inicio > pos:
            nos.append({"type": "text", "text": linha[pos:inicio]})
        nos.append({"type": "text", "text": url, "marks": [{"type": "link", "attrs": {"href": url}}]})
        pos = fim
    if pos < len(linha):
        nos.append({"type": "text", "text": linha[pos:]})
    return nos or [{"type": "text", "text": linha}]


def _doc_adf(descricao: str) -> dict:
    paragrafos = [
        {"type": "paragraph", "content": _nos_texto_adf(linha)}
        for linha in (descricao or "").split("\n")
        if linha.strip()
    ]
    return {"type": "doc", "version": 1, "content": paragrafos}


def _urlopen(req, timeout=30, tentativas=3):
    """Abre URL com retry em falha transitória de rede (Errno 54/56, timeout de socket).
    O Jira (Atlassian) corta conexões de tempos em tempos; sem retry cada queda virava
    `ciclo_erro` no Tártaro e derrubava o ciclo inteiro do Odisseu/Íris/esteira."""
    for t in range(1, tentativas + 1):
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError:
            raise  # erro HTTP real (4xx/5xx) não é queda de socket: não adianta repetir
        except (urllib.error.URLError, OSError):
            if t >= tentativas:
                raise
            time.sleep(min(2 * t, 5))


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
        with _urlopen(req, timeout=30) as r:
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

    def buscar(self, jql):
        """Busca cards com JQL customizada (1ª página)."""
        import urllib.parse
        url = self.base + "/rest/api/3/search/jql"
        params = {"jql": jql, "fields": "summary,labels,description,parent,status,issuetype,created,priority"}
        req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers=self.cab, method="GET")
        with _urlopen(req, timeout=30) as r:
            return json.loads(r.read())["issues"]

    def buscar_todos(self, jql, max_total: int = 3000):
        """Busca TODOS os cards de uma JQL paginando `nextPageToken` (sem ficar preso nos primeiros 50)."""
        import urllib.parse
        url = self.base + "/rest/api/3/search/jql"
        todos = []
        token = None
        while len(todos) < max_total:
            params = {
                "jql": jql,
                "fields": "summary,labels,description,parent,status,issuetype,created,priority",
                "maxResults": min(100, max_total - len(todos)),
            }
            if token:
                params["nextPageToken"] = token
            req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers=self.cab, method="GET")
            with _urlopen(req, timeout=30) as r:
                data = json.loads(r.read())
            lote = data.get("issues") or []
            todos.extend(lote)
            token = data.get("nextPageToken")
            if data.get("isLast") or not token or not lote:
                break
        return todos

    def ler(self, key):
        return self._req("GET", f"/rest/api/3/issue/{key}?fields=summary,labels,description,parent,status,issuetype,created,priority")

    def atualizar_card(self, key, descricao, add_labels=()):
        corpo = {"fields": {"description": _doc_adf(descricao)}}
        if add_labels:
            corpo["update"] = {"labels": [{"add": lb} for lb in add_labels if lb]}
        self._req("PUT", f"/rest/api/3/issue/{key}", corpo)


def _criar_card(self, epico, titulo, descricao, labels):
    corpo = {"fields": {"project": {"key": "KAN"}, "issuetype": {"name": "Tarefa"}, "parent": {"key": epico},
                        "summary": titulo, "labels": list(labels),
                        "description": _doc_adf(descricao)}}
    return self._req("POST", "/rest/api/3/issue", corpo)["key"]


Jira.criar = _criar_card


def _app_para_sdlc(app):
    """Retorna o registro da app para a esteira (inclui apps 'sistema' como o próprio gateway, mas nunca 'removida')."""
    a = registry.get(app, todos=True)
    if not a or a.get("status") == "removida":
        return None
    return a


def _sdlc_cfg(app):
    a = _app_para_sdlc(app)
    return ((a or {}).get("manifest") or {}).get("sdlc") or {}


def _pasta(app):
    a = _app_para_sdlc(app)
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


def _validar_e_marcar_pronto(card, jira):
    """Valida spec + ensaio antes de marcar 'pronto-para-ia'. Se falha, comenta no card e remove label."""
    from .sdlc_quebrar import tarefas
    from .sdlc_parte import pedir
    
    pasta = _pasta(card["app"])
    spec_path = pasta / card["spec"]
    
    if not spec_path.exists():
        jira.comentar(card["key"], f"❌ Spec não encontrada: {spec_path}")
        jira.tirar_label(card["key"], "pronto-para-ia")
        return False
    
    # Validação + ensaio
    resultado = sdlc_validar.validar_e_ensaiar_spec(str(spec_path), pasta)
    
    if not resultado["ok"]:
        fase = resultado.get("fase", "desconhecida")
        erro = resultado.get("erro", str(resultado))
        tarefa = resultado.get("tarefa", "")
        msg = f"❌ **Validação/Ensaio falhou** (fase: {fase})"
        if tarefa:
            msg += f"\nTarefa: {tarefa}"
        msg += f"\n\n```\n{erro[:3000]}\n```"
        msg += "\n\nCorrija a spec e remova a label `pronto-para-ia`; ela será adicionada automaticamente quando a spec passar."
        jira.comentar(card["key"], msg)
        jira.tirar_label(card["key"], "pronto-para-ia")
        audit.record("sdlc", "validacao_falhou", app=card["app"], target=card["key"], error=erro[:200])
        return False
    
    # Sucesso: especifica que passou na validação
    jira.comentar(card["key"], f"✅ **Validação + Ensaio OK** — spec pronta para a esteira.\n"
                    f"Checklist: {resultado['validacao']['passou']}/{resultado['validacao']['total_checks']} "
                    f"| Ensaios: {len(resultado['ensaios'])} tarefas passaram")
    return True


def _tirar_label_execucao(jira, key: str, card: dict) -> None:
    """Remove label de execução sem nunca apagar `iris/prioridade-total`."""
    labels = [str(x) for x in (card.get("labels") or [])]
    if not labels or any(x.lower() == "pronto-para-ia" for x in labels):
        jira.tirar_label(key, "pronto-para-ia")
    for lb in labels:
        if sdlc.extrair_app_label(lb):
            jira.tirar_label(key, lb)


def _rodada(jira, cards=None):
    if cards is None:
        buscar_fn = getattr(jira, "buscar_todos", None) or getattr(jira, "buscar", None)
        cards = lambda: sdlc.cards_prontos(buscar=buscar_fn)
    try:
        todos = cards()
    except Exception as e:
        erro = str(e)
        if "weekly limit" in erro.lower() or "rate limit" in erro.lower():
            audit.record("sdlc", "jira_limite_rodada", error=erro)
            return {"status": "jira_rate_limited", "motivo": "Jira weekly limit atingido"}
        raise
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
    
    # Portão estrutural rápido (zero LLM) quando o card veio completo (com Arquivos e Aceite)
    if "arquivos" in card and "aceite" in card:
        ok_ent, mot_ent = sdlc_validar.validar_card_entrada(card, pasta)
        if not ok_ent:
            jira.comentar(key, f"Esteira: card barrado no portão de entrada — {mot_ent}. Ajuste e devolva `pronto-para-ia`.")
            _tirar_label_execucao(jira, key, card)
            audit.record("sdlc", "entrada_barrada", app=card.get("app"), target=key, error=mot_ent[:200])
            sdlc_agora.marcar(card["app"], key, card["spec"], "falhou", nota=mot_ent[:200])
            return {"key": key, "app": card.get("app"), "status": "entrada_barrada", "motivo": mot_ent}

    # Validação + ensaio é opt-in: o checklist é rígido e, se rodar sempre, desetiqueta cards bons.
    if os.environ.get("GATEWAY_SDLC_VALIDAR", "0") == "1":
        if not _validar_e_marcar_pronto(card, jira):
            return {"key": key, "status": "validacao_falhou", "motivo": "spec não passou no ensaio"}
    
    jira.mover(key, "Em andamento")
    inicio = time.time()
    try:
        sdlc_agora.marcar(card["app"], key, card["spec"], "card")
        vivo = sdlc_agora.vivo(card["app"], key, card["spec"], _perguntar, sdlc_laco._modelos()[1])
        res = sdlc_laco.executar(card, pasta, vivo)
    except Exception as e:
        res = {"status": "falhou", "voltas": 0, "diff": "", "motivo": str(e)[:500], "log": traceback.format_exc()}
    ex = {"key": key, "app": card.get("app"), "status": res["status"], "voltas": res["voltas"],
          "motivo": res.get("motivo", ""), "diff": res.get("diff", "")[:20000], "inicio": inicio, "fim": time.time(),
          "nivel": res.get("nivel", ""), "modelo": res.get("modelo", ""), "log": res.get("log", "")[-100000:],
          "iris_prioridade": bool(card.get("iris_prioridade"))}
    if ex["status"] == "aprovado":
        pasta_worktree = sdlc.preparar(pasta, key)
        subprocess.run(["git", "-C", str(pasta_worktree), "add", "-A"], check=True, capture_output=True)
        diff_cached = subprocess.run(["git", "-C", str(pasta_worktree), "diff", "--cached", "--quiet"], capture_output=True)
        if diff_cached.returncode != 0:
            subprocess.run(
                ["git", "-C", str(pasta_worktree), "-c", "user.name=esteira", "-c", "user.email=esteira@local", "commit", "-m", f"{key}: esteira sdlc"],
                check=True, capture_output=True,
            )
        else:
            ahead = subprocess.run(
                ["git", "-C", str(pasta), "rev-list", "--count", f"HEAD..esteira/{key}"],
                capture_output=True, text=True,
            )
            commits_ahead = int((ahead.stdout or "0").strip() or 0) if ahead.returncode == 0 else 0
            if commits_ahead == 0:
                ex["status"] = "falhou"
                ex["motivo"] = "Nenhuma alteração para commitar no worktree (diff vazio)"
                jira.comentar(key, f"Esteira: {ex['motivo']}")
                jira.mover(key, "Tarefas pendentes")
                _tirar_label_execucao(jira, key, card)
                _salvar(ex)
                sdlc_agora.marcar(card["app"], key, card["spec"], "falhou", nota=ex["motivo"][:200])
                audit.record("sdlc", "diff_vazio", app=card.get("app"), target=key)
                try:
                    sdlc.limpar(pasta, key)
                except Exception:
                    pass
                return ex
        jira.mover(key, "Em revisão")
        
        # === GATE DE SEGURANÇA (fail-closed) ===
        try:
            print(f"[sdlc_agente] Executando gate de segurança para {key}...", flush=True)
            resultado_seg = sdlc_seguranca.scan_seguranca_completo(pasta_worktree, arquivos=card.get("arquivos"))

            if sdlc_seguranca.bloquear_merge_se_inseguro(resultado_seg, limite_critico=0, limite_alto=0, fail_closed=True):
                relatorio = sdlc_seguranca.gerar_relatorio_seguranca(resultado_seg, "markdown")
                jira.comentar(key, f"🔴 **GATE DE SEGURANÇA FALHOU** — Merge bloqueado.\n\n{relatorio}")
                jira.mover(key, "Tarefas pendentes")
                _tirar_label_execucao(jira, key, card)
                ex["status"] = "falhou_seguranca"
                ex["motivo"] = (
                    "Gate de segurança falhou: "
                    + ("; ".join(resultado_seg.erros_scanner) if resultado_seg.erros_scanner
                       else "vulnerabilidades críticas/altas ou segredos detectados")
                )
                _salvar(ex)
                sdlc_agora.marcar(card["app"], key, card["spec"], "falhou", nota=ex["motivo"][:200])
                audit.record(
                    "sdlc", "gate_seguranca_falhou", app=card.get("app"), target=key,
                    error=(
                        f"criticas={resultado_seg.resumo.get('criticas', 0)},"
                        f"altas={resultado_seg.resumo.get('altas', 0)},"
                        f"segredos={len(resultado_seg.segredos)},"
                        f"erros={len(resultado_seg.erros_scanner)}"
                    ),
                )
                try:
                    sdlc.limpar(pasta, key)
                except Exception:
                    pass
                return ex

            scanners_txt = ", ".join(resultado_seg.scanners_executados) or "nenhum alvo aplicável"
            print(f"[sdlc_agente] ✅ Gate de segurança passou para {key} ({scanners_txt})", flush=True)
            jira.comentar(
                key,
                f"✅ **Gate de segurança passou** ({scanners_txt}) — "
                f"0 críticas/altas, 0 segredos. SLSA: {resultado_seg.slsa_nivel}/3",
            )
        except Exception as e:
            print(f"[sdlc_agente] 🔴 Erro no gate de segurança (fail-closed): {e}", flush=True)
            jira.comentar(key, f"🔴 **GATE DE SEGURANÇA BLOQUEOU (erro interno)** — {str(e)[:300]}")
            jira.mover(key, "Tarefas pendentes")
            _tirar_label_execucao(jira, key, card)
            ex["status"] = "falhou_seguranca"
            ex["motivo"] = f"Gate de segurança com erro (fail-closed): {str(e)[:200]}"
            _salvar(ex)
            sdlc_agora.marcar(card["app"], key, card["spec"], "falhou", nota=ex["motivo"][:200])
            audit.record("sdlc", "gate_seguranca_erro", app=card.get("app"), target=key, error=str(e)[:200])
            try:
                sdlc.limpar(pasta, key)
            except Exception:
                pass
            return ex
        
        cfg_sdlc = _sdlc_cfg(card["app"])
        suite_cmd = (cfg_sdlc.get("testes") or "").strip()
        if cfg_sdlc.get("auto_aplicar", True) and suite_cmd:
            suite_ok = True
            suite_res = sdlc.testar(pasta_worktree, suite_cmd, pasta_app=pasta)
            if not suite_res["ok"]:
                suite_ok = False
                ex["status"] = "falhou_suite"
                ex["motivo"] = "Suíte completa da app falhou antes do merge: " + (suite_res["saida"] or "")[-300:]
                jira.comentar(key, f"🔴 **Suíte completa da app falhou** (`{suite_cmd}`) — Merge bloqueado.\n\n```\n{(suite_res['saida'] or '')[-2000:]}\n```")
                jira.mover(key, "Tarefas pendentes")
                _tirar_label_execucao(jira, key, card)
                _salvar(ex)
                sdlc_agora.marcar(card["app"], key, card["spec"], "falhou", nota=ex["motivo"][:200])
                audit.record("sdlc", "falhou_suite", app=card.get("app"), target=key, error=ex["motivo"][:200])
                try:
                    sdlc.limpar(pasta, key)
                except Exception:
                    pass
                return ex

        if cfg_sdlc.get("auto_aplicar", True):
            jira.comentar(key, f"Esteira: aprovado em {ex['voltas']} volta(s) ({ex['nivel']} · {ex['modelo']}). Merge automático.")
            _salvar(ex)
            try:
                ex = aplicar(key, jira)
            except Exception as e:
                ex["motivo"] = (ex["motivo"] + " | merge automático falhou: " + str(e)[:200]).strip(" |")
                _registrar_evento_deploy(
                    key=key,
                    app=card.get("app", "?"),
                    status="falhou",
                    lead_time_s=time.time() - inicio,
                )
        else:
            jira.comentar(key, f"Esteira: aprovado em {ex['voltas']} volta(s). Falta clicar em aplicar.")
    elif ex["status"] == "infra_adiada":
        jira.mover(key, "Tarefas pendentes")
        jira.comentar(key, f"Esteira: adiado por infraestrutura (mantendo `pronto-para-ia`): {ex['motivo']}")
        try:
            sdlc.limpar(pasta, key)
        except Exception:
            pass
    else:
        jira.mover(key, "Tarefas pendentes")
        _tirar_label_execucao(jira, key, card)
        jira.comentar(key, f"Esteira: {ex['status']}. Motivo: {ex['motivo']}"
                      + (f"\n\nLog completo:\n{ex['log']}" if ex.get("log") else ""))
        try:
            sdlc.limpar(pasta, key)
        except Exception:
            pass
    _salvar(ex)
    try:
        sdlc.limpar_orfaos(pasta, ignorar_keys={key})
    except Exception:
        pass
    sdlc_agora.marcar(card["app"], key, card["spec"], "pronto" if ex["status"] in ("aprovado", "aplicado") else "falhou",
                      nota=(ex["motivo"] or "")[:200])
    audit.record("sdlc", ex["status"], app=card.get("app"), target=key)
    return ex


def _registrar_evento_deploy(key: str, app: str, status: str, lead_time_s: float, retrabalho: bool = False, recuperacao_s: float | None = None):
    """Append-only de eventos de entrega para as 5 métricas DORA."""
    eventos = db.kv_get("sdlc_deploys") or []
    eventos.append({
        "key": key,
        "app": app,
        "status": status,  # aplicado | falhou | revertido
        "quando": time.time(),
        "lead_time_s": round(max(0.0, lead_time_s), 2),
        "retrabalho": bool(retrabalho),
        "recuperacao_s": round(recuperacao_s, 2) if recuperacao_s is not None else None,
    })
    db.kv_set("sdlc_deploys", eventos[-200:])


def aplicar(key, jira):
    ex = next((e for e in (db.kv_get("sdlc_execucoes") or []) if e["key"] == key), None)
    if not ex or ex["status"] != "aprovado":
        raise SdlcErro(f"{key} não está aprovado")
    pasta = _pasta(ex["app"])
    branch = f"esteira/{key}"
    # 1. Tenta fast-forward direto preservando o commit do worktree
    ff = subprocess.run(["git", "-C", str(pasta), "merge", "--ff-only", branch], capture_output=True, text=True)
    if ff.returncode != 0:
        # 2. Se o branch principal avançou, tenta rebase seguro do worktree sobre o HEAD atual
        wt = sdlc.RAIZ / Path(pasta).name / key
        merge_ok = False
        if wt.exists():
            head_atual = subprocess.run(
                ["git", "-C", str(pasta), "rev-parse", "HEAD"], check=True, capture_output=True, text=True
            ).stdout.strip()
            rb = subprocess.run(["git", "-C", str(wt), "rebase", head_atual], capture_output=True, text=True)
            if rb.returncode == 0:
                ff2 = subprocess.run(["git", "-C", str(pasta), "merge", "--ff-only", branch], capture_output=True, text=True)
                merge_ok = (ff2.returncode == 0)
            else:
                subprocess.run(["git", "-C", str(wt), "rebase", "--abort"], check=False, capture_output=True)
        # 3. Fallback: merge 3-way automático sem fast-forward (aborta em conflito real)
        if not merge_ok:
            m3 = subprocess.run(
                ["git", "-C", str(pasta), "-c", "user.name=esteira", "-c", "user.email=esteira@local",
                 "merge", "--no-ff", "-m", f"Merge {branch}: entrega autônoma SDLC", branch],
                capture_output=True, text=True,
            )
            if m3.returncode != 0:
                subprocess.run(["git", "-C", str(pasta), "merge", "--abort"], check=False, capture_output=True)
                raise SdlcErro(f"conflito ao mergear {branch}: {(m3.stderr or m3.stdout).strip()[:200]}")
    sdlc.limpar(pasta, key)
    agora = time.time()
    jira.mover(key, "Concluído")
    ex["status"] = "aplicado"
    ex["aplicado_em"] = agora
    _salvar(ex)
    if ex.get("iris_prioridade"):
        try:
            resumo_concl = f"Entrega concluída e aplicada em `{ex.get('app')}` ({ex.get('voltas', 1)} volta(s), {ex.get('modelo') or 'local'})."
            jira.comentar(key, f"✅ [Esteira · 🌈 Íris] {resumo_concl} Status movido para Concluído.")
            from . import iris
            iris.marcar_concluido(key, ex.get("app"), resumo_concl)
        except Exception:
            pass
    # Detecta retrabalho e tempo de recuperação (DORA) a partir do histórico de deploys
    deploys_prev = db.kv_get("sdlc_deploys") or []
    ja_entregue = any(d.get("key") == key for d in deploys_prev)
    ultima_falha = next(
        (d for d in reversed(deploys_prev) if d.get("app") == ex.get("app") and d.get("status") in ("falhou", "revertido")),
        None,
    )
    recuperacao_s = None
    if ultima_falha and not any(
        d.get("app") == ex.get("app") and d.get("status") == "aplicado" and d.get("quando", 0) > ultima_falha.get("quando", 0)
        for d in deploys_prev
    ):
        recuperacao_s = max(0.0, agora - float(ultima_falha.get("quando", agora)))
    _registrar_evento_deploy(
        key=key,
        app=ex.get("app", "?"),
        status="aplicado",
        lead_time_s=agora - float(ex.get("inicio") or agora),
        retrabalho=ja_entregue,
        recuperacao_s=recuperacao_s,
    )
    audit.record("sdlc", "aplicado", app=ex["app"], target=key)
    return ex


# ==================== WORKERS ====================

_worker = None
_worker_poll = None
_worker_event = None
_acordar_ev = threading.Event()


def acordar():
    """Acorda o worker da esteira imediatamente quando chega nova spec ou card."""
    _acordar_ev.set()


def start_worker(intervalo=INTERVALO):
    """Um único fio da esteira: caixa de specs + rodada. O FastAPI roda o startup mais de uma vez; aqui é idempotente.
    O watcher event-driven roda junto (GATEWAY_SDLC_EVENT=1) para acordar a esteira na hora."""
    global _worker
    if os.environ.get("GATEWAY_SDLC", "1") == "0":
        return None
    if _worker is not None and _worker.is_alive():
        return _worker

    def laco():
        try:
            start_event_worker()
        except Exception:
            pass
        backoff = 30  # backoff inicial 30s
        max_backoff = 300  # max 5 min
        while True:
            _acordar_ev.clear()
            try:
                j = _jira()
                sdlc_caixa.passar(j)
                r = _rodada(j)
                # Reset backoff on success
                backoff = 30
            except Exception as e:
                r = None
                audit.record("sdlc", "erro", status="erro", error=str(e)[:300])
            
            # Handle rate limited / infra / normal states
            if r and r.get("status") == "jira_rate_limited":
                print(f"[sdlc_agente] Jira rate limited, aguardando {backoff}s", flush=True)
                _acordar_ev.wait(backoff)
                backoff = min(backoff * 2, max_backoff)
            elif r and r.get("status") == "infra_adiada":
                _acordar_ev.wait(60)
            elif r and r.get("status") != "pulado":
                _acordar_ev.wait(5)
            else:
                _acordar_ev.wait(intervalo)

    _worker = threading.Thread(target=laco, name="sdlc-agente", daemon=True)
    _worker.start()
    return _worker


def start_poll_worker(intervalo=INTERVALO):
    """Compatibilidade: o worker de polling é o mesmo `start_worker`."""
    global _worker_poll
    _worker_poll = start_worker(intervalo)
    return _worker_poll


def start_event_worker():
    """Watcher de specs (puro Python, sem depender de watchdog). Dispara caixa + acorda esteira em 5s."""
    global _worker_event
    event_enabled = os.environ.get("GATEWAY_SDLC_EVENT", "1")
    if event_enabled == "0":
        return None
    if _worker_event is not None:
        return _worker_event
    try:
        from .sdlc_watch import start_event_worker as _start_watch
        _worker_event = _start_watch()
    except Exception as e:
        audit.record("sdlc", "watch_indisponivel", status="erro", error=str(e)[:200])
        _worker_event = None
    return _worker_event


def stop_workers():
    global _worker, _worker_poll, _worker_event
    _worker = None  # thread daemon morre sozinha
    _worker_poll = None
    if _worker_event is not None:
        try:
            from .sdlc_watch import stop_event_worker
            stop_event_worker()
        except Exception:
            pass
    _worker_event = None