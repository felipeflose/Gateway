# Talos: desligar apps para caber um modelo pesado, parte 1 (Felipe, 23/12/2026)

O dono decidiu: quando um modelo pesado não cabe na memória, o Talos desliga apps, sem perguntar, e religa depois. O estado
mora no Jira e no banco, então nada do que há para fazer se perde. É a fila de IA aplicada aos apps.
O PostgreSQL, o Gateway, o WhatsApp do Gateway e o Ollama NUNCA saem: por isso a lista é de serviços (`label`), não de apps.

## Tarefas

### T1 — `talos_apps`
**Arquivos:** gateway/talos_apps.py (novo), tests/test_talos_apps.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_talos_apps.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/talos-apps-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_talos_apps.py']).returncode or (subprocess.run(['git','hash-object','tests/test_talos_apps.py'],capture_output=True,text=True).stdout.strip()!='0ec223a770ac997aacf3ae91772dce30a177937a'))"`
**Nível:** pleno
**O QUE:** Desligar os serviços da lista quando há tarefa de modelo grande sem espaço, e religar quando ela acabar.
**ASSINATURA:** `pesadas(q)` → lista de tarefas; `ajustar(q, agora, mem, avisar)` → `"desligou"`, `"religou"` ou `None`.
**EXEMPLOS:**
- tarefa com `meta["precisa_gb"]` 11, 2 GB livres → desliga os serviços ligados e devolve `"desligou"`
- 5 minutos (300 s) sem tarefa pesada → religa na ordem inversa e devolve `"religou"`
- 1 hora desligado → religa mesmo com pesada, e só desliga de novo 1800 s depois
**CASOS-LIMITE:** sem pesada, ou `mem["livre_gb"]` já maior ou igual ao maior `precisa_gb`, ou ainda no descanso → `None` sem desligar; o app que pediu o modelo (`t.app`) não é desligado; serviço que já estava desligado não é desligado nem religado.
**PASSOS:**
1. `from . import db, procs, talos`.
2. Constantes, nesta ordem exata:
   `APPS = (("obsidian-graph", ("com.flose.obsidian-flask",)), ("investigador", ("com.flose.investigador", "com.flose.investigador-painel")), ("infra-dados", ("com.flose.openmetadata", "sh.brew.opensearch")), ("falador", ("com.flose.falador-watchdog", "com.flose.falador-autoheal", "com.flose.falador")))`
   `CHAVE, CHAVE_DESCANSO = "talos_apps_desligados", "talos_apps_descanso"` e `CALMA_S, TETO_S, DESCANSO_S = 300, 3600, 1800`.
3. `pesadas(q)`: dentro de `with q._lock`, `tarefas = list(q._heap) + ([q._active] if q._active else [])`; devolva as que têm `float(t.meta.get("precisa_gb") or 0) > q.GRANDE_GB`.
4. `_anotar(acao, porque, mem, agora, avisar, quem)`: `talos.registrar(quem, "modelo_pesado", acao, porque, porque, mem, agora)` e `avisar(f"🗿 Talos: {porque}", key=f"talos_{acao}", min_interval_s=60)`.
5. `_desligar(precisam, agora, mem, avisar)`: devolva `None` se não há `precisam`, se `agora < float(db.kv_get(CHAVE_DESCANSO) or 0)` ou se `mem["livre_gb"] >= max(float(t.meta["precisa_gb"]) for t in precisam)`.
6. Ainda em `_desligar`: `donos = {t.app for t in precisam}`; `ligados = {j["label"] for j in procs.launchd_jobs() if j["loaded"]}`; `alvos = [(app, x) for app, labels in APPS if app not in donos for x in labels if x in ligados]`; `feitos = [(app, x) for app, x in alvos if procs.job_stop(x)["ok"]]`; se vazio, `None`.
7. Ainda em `_desligar`: `db.kv_set(CHAVE, {"labels": [x for _, x in feitos], "desde": agora, "vazio_desde": None})`; `nomes = ", ".join(dict.fromkeys(app for app, _ in feitos))`; `_anotar("desligar_apps", f"desliguei {nomes} para caber um modelo pesado", mem, agora, avisar, "regra")`; devolva `"desligou"`.
8. `ajustar`: `precisam = pesadas(q)`; `estado = db.kv_get(CHAVE)`; sem estado, `return _desligar(precisam, agora, mem, avisar)`.
9. `vencido = agora - estado["desde"] >= TETO_S`. Se não venceu: `estado["vazio_desde"] = None if precisam else (estado["vazio_desde"] or agora)`, `db.kv_set(CHAVE, estado)` e, se `precisam or agora - estado["vazio_desde"] < CALMA_S`, `return None`.
10. Religar: `for x in reversed(estado["labels"]): procs.job_start(x)`; `db.kv_set(CHAVE, None)`; se `vencido`, `db.kv_set(CHAVE_DESCANSO, agora + DESCANSO_S)`; `_anotar("religar_apps", "religuei os apps que tinha desligado", mem, agora, avisar, "apps")`; devolva `"religou"`.
**NÃO FAÇA:** não ponha `sh.brew.postgresql@16`, `com.flose.gateway`, `com.flose.gateway-whatsapp` nem Ollama na lista; não use `app_stop`; não mude outro arquivo.
