# Zeus atende pedido, parte 1: guardar o pedido (22/12/2026)

O agente pede, com motivo, e o Zeus dá prioridade na fila de IA (Felipe, 22/12/2026: "Zeus precisa dar prioridade
quando um agente pede"). Hoje o Zeus só olha o placar do Sócrates e do Tártaro; o pedido feito no Olimpo às 19:52 de
22/12 ficou sem resposta dele. O pedido sobe ao 1 (o 0 continua do operador e do roteiro), vale 6 h e respeita os freios.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — `pedir`, `vigente` e `agente_do_texto`
**Arquivos:** gateway/zeus_pedido.py (novo), tests/test_zeus_pedido.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_zeus_pedido.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/zeus-pedido-1-guardar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_zeus_pedido.py']).returncode or (subprocess.run(['git','hash-object','tests/test_zeus_pedido.py'],capture_output=True,text=True).stdout.strip()!='30cfce930f9b49e4e0eea3b1de5fd12b234ad5f0'))"`
**Nível:** pleno
**O QUE:** Arquivo novo que guarda o pedido de prioridade de um agente, com motivo e prazo de 6 h, e acha num texto qual agente pede.
**ASSINATURA:** `pedir(agente, motivo, agora=None)` → dicionário `{"motivo", "ate"}`; `vigente(agente, agora=None)` → o mesmo dicionário ou `None`; `agente_do_texto(texto)` → nome do agente ou `None`
**EXEMPLOS:**
- `pedir("prometeu", " faltam provas ", agora=1000.0)` → `{"motivo": "faltam provas", "ate": 22600.0}`
- `vigente("prometeu", agora=2000.0)` → `{"motivo": "faltam provas", "ate": 22600.0}`; com `agora=22600.0` → `None`
- `agente_do_texto("Zeus, a esteira precisa de prioridade")` → `"atlas"`
- `agente_do_texto("Zeus, tire a prioridade do Prometeu")` → `None`
**CASOS-LIMITE:** motivo `None`, vazio ou só espaços → `raise ValueError("diga o motivo do pedido")`; banco com erro em `vigente` → `None`; texto `None` ou vazio → `None`
**PASSOS:**
1. Crie `gateway/zeus_pedido.py` com docstring, `import re`, `import time` e `from . import db`.
2. Copie estas constantes, iguais:
```
KV = "zeus_pedidos"
VALE_S = 6 * 3600.0
NOMES = {"prometeu": "prometeu", "atlas": "atlas", "esteira": "atlas", "sdlc": "atlas", "odisseu": "odisseu",
         "héstia": "hestia", "hestia": "hestia", "égide": "egide", "egide": "egide", "hermes": "hermes",
         "argos": "argos", "mnemosine": "mnemosine", "nêmesis": "nemesis", "nemesis": "nemesis",
         "arquimedes": "arquimedes", "deméter": "demeter", "demeter": "demeter", "sócrates": "socrates",
         "socrates": "socrates", "íris": "iris", "iris": "iris", "cérbero": "cerbero", "cerbero": "cerbero",
         "perseu": "investigador", "investigador": "investigador"}
PEDE = re.compile(r"priorid|na frente")
NAO_PEDE = re.compile(r"\b(tir[ae]|tirar|remov\w+|cancel\w+|por que)\b")
```
3. `pedir`: `motivo = (motivo or "").strip()`; se vazio, `raise ValueError("diga o motivo do pedido")`. Se `agora is None`, `agora = time.time()`. `dados = db.kv_get(KV) or {}`; `dados[agente] = {"motivo": motivo, "ate": agora + VALE_S}`; `db.kv_set(KV, dados)`; `return dados[agente]`.
4. `vigente`: se `agora is None`, `agora = time.time()`. Num `try`, `pedido = (db.kv_get(KV) or {}).get(agente)`; no `except Exception`, `return None`. Devolva `pedido` se `pedido and agora < pedido["ate"]`; senão, `None`.
5. `agente_do_texto`: `low = (texto or "").lower()`. Se `not re.search(r"\bzeus\b", low) or not PEDE.search(low) or NAO_PEDE.search(low)`, `return None`.
6. Ainda nela: `for palavra in re.findall(r"\w+", low):` se `palavra in NOMES`, `return NOMES[palavra]`. Depois do laço, `return None`. Vale o primeiro nome do texto.
**NÃO FAÇA:** não crie tabela; não chame a fila de IA; não importe `zeus`; não use `while`; não crie outra função; não escreva o arquivo de teste.
