# Prometeu pede a vez, parte 2: o pedido com motivo (22/12/2026)

Para cada modelo que vai testar, o Prometeu pede a vez ao Zeus com justificativa, e a justificativa traz o que a
internet diz do modelo (Felipe, 22/12/2026). O Zeus dá ou não; a prova segue igual.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — `pedir_vez`
**Arquivos:** gateway/prometeu_pedido.py (novo), tests/test_prometeu_pedido.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_prometeu_pedido.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/prometeu-pedido-2-motivo-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_prometeu_pedido.py']).returncode or (subprocess.run(['git','hash-object','tests/test_prometeu_pedido.py'],capture_output=True,text=True).stdout.strip()!='05e372fe1c09bab110fee4b3af2128919e06194c'))"`
**Nível:** pleno
**O QUE:** Arquivo novo que monta o motivo de um modelo e pede a vez ao Zeus.
**ASSINATURA:** `pedir_vez(model, faltam, pesquisar=None, pedir=None)` → o motivo enviado ou `None`
**EXEMPLOS:**
- `pedir_vez("a:7b", ["sql_dados"], ...)` com resumo `"a:7b é bom em código."` e fonte `https://ollama.com/library/a` → `"testar a:7b: faltam 1 de 6 provas (sql_dados). Sobre ele: a:7b é bom em código. Fonte: https://ollama.com/library/a"`
- sem nada na internet → `"testar a:7b: faltam 1 de 6 provas (sql_dados). Nada encontrado sobre ele na internet."`
**CASOS-LIMITE:** `faltam` vazia → `None`, sem pesquisar nem pedir; erro na pesquisa → pede mesmo assim, como sem nada; erro no Zeus → registra no log e devolve `None`
**PASSOS:**
1. Crie `gateway/prometeu_pedido.py` com docstring, `import logging` e `log = logging.getLogger("gateway.prometeu_pedido")`.
2. `pedir_vez`: `if not faltam: return None`.
3. Num `try`: se `pesquisar is None`, `from .modelo_pesquisa import pesquisar`; `achado = pesquisar(model)`. No `except Exception`: `log.exception("pesquisa de %s falhou", model)` e `achado = {"resumo": "", "fontes": []}`.
4. `motivo = f"testar {model}: faltam {len(faltam)} de 6 provas ({', '.join(faltam)}). "`. Se `achado["resumo"]`, some `f"Sobre ele: {achado['resumo']} Fonte: {', '.join(achado['fontes'])}"`; senão some `"Nada encontrado sobre ele na internet."`.
5. Noutro `try`: se `pedir is None`, `from .zeus_pedido import pedir`; `pedir("prometeu", motivo)`. No `except Exception`: `log.exception("pedido de %s ao Zeus falhou", model)` e `return None`.
6. `return motivo`.
**NÃO FAÇA:** não importe `zeus_pedido` nem `modelo_pesquisa` no topo do arquivo; não mude prioridade; não chame a fila de IA; não use `while`; não crie outra função; não escreva o arquivo de teste.
