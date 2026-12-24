# Talos: desligar apps para caber um modelo pesado, parte 1 (Felipe, 23/12/2026)

Reenvio de 23/12 para o começo da fila (autorizado pelo Felipe): substitui o KAN-3251.

O dono decidiu: quando um modelo pesado não cabe na memória, o Talos desliga apps, sem perguntar, e religa depois. O estado
mora no Jira e no banco, então nada do que há para fazer se perde. É a fila de IA aplicada aos apps.
O PostgreSQL, o Gateway, o WhatsApp do Gateway e o Ollama NUNCA saem: por isso a lista é de serviços (`label`), não de apps.

## Tarefas

### T1 — `talos_apps`
**Arquivos:** gateway/talos_apps.py (novo), tests/test_talos_apps.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_talos_apps.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/talos-apps-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_talos_apps.py']).returncode or (subprocess.run(['git','hash-object','tests/test_talos_apps.py'],capture_output=True,text=True).stdout.strip()!='92d2dd4f312213ee6c5471398a949db413a187c3'))"`
**Nível:** pleno
**O QUE:** Desligar os serviços da lista quando há tarefa de modelo grande sem espaço, e religar quando ela acabar.
**ASSINATURA:** `pesadas(q)` → lista de tarefas; `ajustar(q, agora, mem, avisar)` → `"desligou"`, `"religou"` ou `None`.
**EXEMPLOS:**
- tarefa com `meta["precisa_gb"]` 11, 2 GB livres → desliga os serviços ligados e devolve `"desligou"`
- 5 minutos (300 s) sem tarefa pesada → religa na ordem inversa e devolve `"religou"`
- alguém religa um serviço com a fila pesada → o Talos derruba de novo; religar é SÓ com a fila leve, sem prazo
**CASOS-LIMITE:** sem pesada, ou `mem["livre_gb"]` já maior ou igual ao maior `precisa_gb` → `None` sem desligar; o app que pediu o modelo (`t.app`) não é desligado, mas os vigias caem sempre; serviço que já estava desligado não é desligado nem religado.
**PASSOS:**
1. `from . import db, procs, talos`.
2. Constantes, nesta ordem exata:
   `SENTINELAS = ("com.flose.falador-watchdog", "com.flose.falador-autoheal")`
   `APPS = (("obsidian-graph", ("com.flose.obsidian-flask",)), ("investigador", ("com.flose.investigador", "com.flose.investigador-painel")), ("infra-dados", ("com.flose.openmetadata", "sh.brew.opensearch")), ("falador", ("com.flose.falador",)))`
   `CHAVE = "talos_apps_desligados"` e `CALMA_S = 300`.
3. `pesadas(q)`: dentro de `with q._lock`, `tarefas = list(q._heap) + ([q._active] if q._active else [])`; devolva as que têm `float(t.meta.get("precisa_gb") or 0) > q.GRANDE_GB`.
4. `_anotar(acao, porque, mem, agora, avisar, quem)`: `talos.registrar(quem, "modelo_pesado", acao, porque, porque, mem, agora)` e `avisar(f"🗿 Talos: {porque}", key=f"talos_{acao}", min_interval_s=60)`.
5. `_ligados()`: `return {j["label"] for j in procs.launchd_jobs() if j["loaded"]}`.
6. `_desligar(precisam, agora, mem, avisar)`: devolva `None` se não há `precisam` ou se `mem["livre_gb"] >= max(float(t.meta["precisa_gb"]) for t in precisam)`.
7. Ainda em `_desligar`: `donos = {t.app for t in precisam}`; `ligados = _ligados()`; `alvos = [("vigias", x) for x in SENTINELAS if x in ligados]`; `alvos += [(app, x) for app, labels in APPS if app not in donos for x in labels if x in ligados]`; `feitos = [(app, x) for app, x in alvos if procs.job_stop(x)["ok"]]`; se vazio, `None`.
8. Ainda em `_desligar`: `db.kv_set(CHAVE, {"labels": [x for _, x in feitos], "vazio_desde": None})`; `nomes = ", ".join(dict.fromkeys(app for app, _ in feitos))`; `_anotar("desligar_apps", f"desliguei {nomes} para caber um modelo pesado", mem, agora, avisar, "regra")`; devolva `"desligou"`.
9. `ajustar`: `precisam = pesadas(q)`; `estado = db.kv_get(CHAVE)`; sem estado, `return _desligar(precisam, agora, mem, avisar)`.
10. `estado["vazio_desde"] = None if precisam else (estado["vazio_desde"] or agora)` e `db.kv_set(CHAVE, estado)`.
11. Se `precisam or agora - estado["vazio_desde"] < CALMA_S`: para cada `x` de `estado["labels"]` que esteja em `_ligados()`, chame `procs.job_stop(x)` (alguém religou: derrube de novo); `return None`.
12. Religar: `for x in reversed(estado["labels"]): procs.job_start(x)`; `db.kv_set(CHAVE, None)`; `_anotar("religar_apps", "a fila aliviou: religuei o que tinha desligado", mem, agora, avisar, "apps")`; devolva `"religou"`.
**NÃO FAÇA:** não ponha `sh.brew.postgresql@16`, `com.flose.gateway`, `com.flose.gateway-whatsapp` nem Ollama na lista; não use `app_stop`; não mude outro arquivo.
