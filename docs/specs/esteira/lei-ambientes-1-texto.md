# Todo agente recebe a lei dos ambientes, parte 1 (Felipe, 23/12/2026)

"Todos os agentes precisam saber disso, principalmente o Perseu, Atlas, Odisseu." O texto da lei está em
`docs/LEI_AMBIENTES.md`. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — `com_lei` põe a lei no pedido de um agente
**Arquivos:** gateway/lei.py (novo), tests/test_lei.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_lei.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/lei-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_lei.py']).returncode or (subprocess.run(['git','hash-object','tests/test_lei.py'],capture_output=True,text=True).stdout.strip()!='300c7407f7064b7ed34c0d560a456dd39cc70b30'))"`
**Nível:** pleno
**O QUE:** Devolver uma cópia do pedido à IA com a lei na frente, só para categorias de agente.
**ASSINATURA:** `com_lei(categoria, payload, texto=None)` → dict
**EXEMPLOS:**
- `com_lei("atlas", {"prompt": "faça"}, "LEI")` → `{"prompt": "LEI\n\nfaça"}`
- `com_lei("atlas", {"messages": []}, "LEI")` → `{"messages": [{"role": "system", "content": "LEI"}]}`
- `com_lei("sdlc", {"prompt": "faça"}, "LEI")` → `{"prompt": "faça"}`
**CASOS-LIMITE:** categoria fora da lista (inclusive `None`), texto vazio ou pedido sem `prompt` nem `messages` → devolve o próprio `payload`. Lei já presente → não repete.
**PASSOS:**
1. `AGENTES = {"atlas","odisseu","semideus","cerbero","hestia","egide","hermes","prometeu","argos","mnemosine","nemesis","arquimedes","demeter","socrates","olimpo","hercules","iolau","asclepio"}`.
2. Se `categoria` não está em `AGENTES`, devolva `payload`.
3. Se `texto is None`, leia `Path(__file__).resolve().parent.parent / "docs" / "LEI_AMBIENTES.md"` com `.strip()`; arquivo ausente vira `""`. Texto vazio → devolva `payload`.
4. Com `"prompt"`: se já começa com o texto, devolva `payload`; senão `{**payload, "prompt": texto + "\n\n" + payload["prompt"]}`.
5. Com `"messages"`: `m = {"role": "system", "content": texto}`; se `payload["messages"][:1] == [m]`, devolva `payload`; senão `{**payload, "messages": [m, *payload["messages"]]}`.
**NÃO FAÇA:** não altere o `payload` recebido; não importe nada do `gateway`.
