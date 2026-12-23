# Três ambientes: dev, QA e prod (Felipe, 23/12/2026)

Hoje o Hércules commita e reinicia o mesmo Gateway que está atendendo. O combinado: em dev se testa; o QA é
idêntico à prod e é onde se sobe; subiu sem falhar, promove para prod. Esta spec traz só as duas regras puras,
ainda sem ligar em nada. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — Identidade do ambiente (nome, porta, banco, efeitos externos)
**Arquivos:** gateway/ambiente.py (novo), tests/test_ambiente.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_ambiente.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/ambiente-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_ambiente.py']).returncode or (subprocess.run(['git','hash-object','tests/test_ambiente.py'],capture_output=True,text=True).stdout.strip()!='9bd17404cf9d2be346947b971da82491bbff818a'))"`
**Nível:** junior
**O QUE:** Dizer em que ambiente o Gateway está e o que muda entre eles.
**ASSINATURA:** `ambiente(env)` → str; `porta(env)` → int; `banco(env)` → str; `efeitos_externos(env)` → bool. `env` é um dict.
**EXEMPLOS:**
- `ambiente({})` → `"prod"`
- `porta({"GATEWAY_AMBIENTE": "qa"})` → `3060`
- `banco({"GATEWAY_AMBIENTE": "dev"})` → `"gateway_dev_db"`
- `efeitos_externos({"GATEWAY_AMBIENTE": "qa"})` → `False`
**CASOS-LIMITE:** variável ausente ou vazia → `"prod"`; valor desconhecido (ex.: `"homolog"`) → `"dev"`; maiúsculas e espaços são ignorados.
**PASSOS:**
1. Um dicionário: prod → (3050, "gateway_db"), qa → (3060, "gateway_qa_db"), dev → (3070, "gateway_dev_db").
2. `ambiente`: `env.get("GATEWAY_AMBIENTE", "").strip().lower() or "prod"`; fora do dicionário, `"dev"`.
3. `porta` e `banco` leem o dicionário; `efeitos_externos` é `ambiente(env) == "prod"`.
**NÃO FAÇA:** não importe nada do `gateway`; não leia `os.environ`.

### T2 — Regra de promoção QA → prod
**Arquivos:** gateway/promover.py (novo), tests/test_promover.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_promover.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/promover-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_promover.py']).returncode or (subprocess.run(['git','hash-object','tests/test_promover.py'],capture_output=True,text=True).stdout.strip()!='e534e86a2a01057222bb2a854edff867fac035b2'))"`
**Nível:** pleno
**O QUE:** Subir um commit no QA e só levar para prod se o QA ficar saudável; se a prod falhar, voltar.
**ASSINATURA:** `promover(sha, *, sobe_qa, saudavel_qa, sobe_prod, saudavel_prod, sha_prod)` → `{"status": str, "sha": sha, "anterior": str}`
**EXEMPLOS:**
- QA sobe e está saudável, prod também → `status` `"promovido"`
- `sobe_qa(sha)` devolve `False` → `"reprovado_qa"`, `sobe_prod` nunca é chamada
- prod doente → chama `sobe_prod(anterior)` e devolve `"revertido"`
- prod doente e a volta também falha → `"prod_caida"`
**CASOS-LIMITE:** exceção em qualquer `sobe_*` ou `saudavel_*` conta como falha, não sobe para quem chamou.
**PASSOS:**
1. `_ok(sobe, saudavel, sha)`: dentro de `try`, devolve `bool(sobe(sha) and saudavel())`; no `except Exception`, `False`.
2. `anterior = sha_prod()`, antes de tudo.
3. Se `_ok` do QA falhar → `"reprovado_qa"`.
4. Senão, se `_ok` da prod falhar → `_ok(sobe_prod, saudavel_prod, anterior)`: deu certo `"revertido"`, não deu `"prod_caida"`.
5. Senão `"promovido"`.
**NÃO FAÇA:** não rode git, launchctl nem rede; não importe nada do `gateway`.
