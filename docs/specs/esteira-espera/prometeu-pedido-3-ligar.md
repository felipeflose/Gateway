# Prometeu pede a vez, parte 3: ligar na prova (22/12/2026)

**Espera:** só vai para a caixa depois que `prometeu-pedido-1-pesquisa.md`, `prometeu-pedido-2-motivo.md` e
`zeus-pedido-1-guardar.md` forem aplicadas. Quem dá a prioridade é a `zeus-pedido-2-atender.md`.
Para cada modelo que vai testar, o Prometeu pede a vez ao Zeus com justificativa, e a justificativa traz o que a
internet diz do modelo (Felipe, 22/12/2026). O Zeus dá ou não; a prova segue igual.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — pede a vez antes da primeira pergunta
**Arquivos:** gateway/arena_prometeu.py, tests/test_prometeu_pede_vez.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_prometeu_pede_vez.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/prometeu-pedido-3-ligar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_prometeu_pede_vez.py','tests/test_arena_honesta.py']).returncode or (subprocess.run(['git','hash-object','tests/test_prometeu_pede_vez.py'],capture_output=True,text=True).stdout.strip()!='1fcd5f334c0671ad6493440acd80bd6ea4db29b0'))"`
**Nível:** junior
**O QUE:** Uma troca em `gateway/arena_prometeu.py` (arquivo grande: só EDITAR).
**ASSINATURA:** nenhuma função nova
**EXEMPLOS:**
- modelo com 1 de 6 provas → um pedido, com as 5 que faltam, antes da primeira pergunta
**CASOS-LIMITE:** modelo com as 6 provas → não pede
**PASSOS:** responda com este bloco `=== EDITAR ===`, igual, e nada depois do `=== fim ===`:

```
=== EDITAR gateway/arena_prometeu.py ===
<<<<
        _marcar_em_prova(model, True)
        r = _avaliar(model, funcoes, chamar_fn)
====
        _marcar_em_prova(model, True)
        if chamar_fn is None:      # prova de verdade, pela fila: o Zeus dá a vez ou não, e a prova segue igual
            from . import prometeu_pedido
            prometeu_pedido.pedir_vez(model, list(funcoes or FUNCOES))
        r = _avaliar(model, funcoes, chamar_fn)
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha; não use `while`; não escreva o arquivo de teste.
