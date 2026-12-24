# Zeus usa a liberação e a skill (24/12/2026)

**Depois de:** `zeus-ordem-1-perguntar.md` e `zeus-ordem-3-respostas.md` e `zeus-ordem-4-libera.md`

Felipe (24/12/2026): o Zeus autoriza tudo e aciona o Felipe o mínimo possível. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — Zeus usa a liberação e a skill
**Arquivos:** gateway/zeus_ordem.py, tests/test_zeus_ordem_usa.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/zeus_ordem.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_zeus_ordem_usa.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/zeus-ordem-5-ligar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_zeus_ordem_usa.py','tests/test_zeus_ordem.py']).returncode or (subprocess.run(['git','hash-object','tests/test_zeus_ordem_usa.py'],capture_output=True,text=True).stdout.strip()!='8c10bd5e7b94bc38045d0b810931dbb6507f4a75'))"`
**Nível:** pleno
**O QUE:** Em `perguntar`, olhar a liberação do Felipe e a skill antes de chamar qualquer juiz.
**ASSINATURA:** `perguntar(agente, pergunta)` não muda.
**EXEMPLOS:**
- `zeus_libera.liberado(agente)` → `{"aprova": True, "porque": "liberado pelo Felipe", "quem": "felipe"}`
- `zeus_respostas.consultar(agente, pergunta)` devolveu dicionário → ele é a resposta, sem juiz
**CASOS-LIMITE:** `consultar` devolveu `None` → os juízes, como hoje
**PASSOS:**
1. Importe também `zeus_libera` e `zeus_respostas` (`from . import ...`).
2. Logo depois do `if` que devolve `LIVRE`: se `zeus_libera.liberado(agente)`, devolva o dicionário do exemplo 1.
3. `r = zeus_respostas.consultar(agente, pergunta)`. Só se `r is None`, rode o que já existe (texto, resposta padrão e laço dos juízes).
4. O que vem depois (`NAO SEI`, aviso, `audit.record`, `return r`) vale para os dois casos.
5. No texto do aviso, acrescente no fim: `\nResponda: Zeus libera {agente}`.
**NÃO FAÇA:** não mude `PROMPT` nem `LIVRE`; não crie outra função.
