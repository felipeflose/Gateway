# Métricas de processo, parte 9: carregar o script (22/12/2026)

**Espera:** só vai para a caixa depois que `processo-8-tela.md` for aplicada.
Desenho completo, números medidos e ordem das partes: `docs/METRICAS_PROCESSO.md`.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — uma linha no `panel.html`
**Arquivos:** gateway/panel.html, tests/test_processo_tela_script.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_processo_tela_script.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/processo-9-script-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_processo_tela_script.py']).returncode or (subprocess.run(['git','hash-object','tests/test_processo_tela_script.py'],capture_output=True,text=True).stdout.strip()!='fee556a12ea6c8d4356a79524c379741ee959553'))"`
**Nível:** junior
**O QUE:** Uma troca em `gateway/panel.html` (arquivo grande: só EDITAR).
**ASSINATURA:** nenhuma
**EXEMPLOS:**
- o painel carrega `/static/processo_painel.js` antes de `/static/omega_painel.js`
**CASOS-LIMITE:** nenhum
**PASSOS:** responda com estes blocos `=== EDITAR ===`, iguais, e nada depois do último `=== fim ===`:

```
=== EDITAR gateway/panel.html ===
<<<<
<script src="/static/omega_painel.js"></script>
====
<script src="/static/processo_painel.js"></script>
<script src="/static/omega_painel.js"></script>
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha; não escreva o arquivo de teste.
