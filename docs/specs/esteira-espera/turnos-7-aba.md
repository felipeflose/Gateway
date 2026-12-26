# Aba Turnos ao lado do Olimpo (24/12/2026)

**Depois de:** `turnos-5-tela.md` e `turnos-6-rota.md`

Felipe (24/12/2026): a página dos turnos no Olimpo. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — Ligar a aba
**Arquivos:** gateway/panel.html, tests/test_turnos_aba.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/static/turnos_painel.js && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_turnos_aba.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/turnos-7-aba-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_turnos_aba.py']).returncode or (subprocess.run(['git','hash-object','tests/test_turnos_aba.py'],capture_output=True,text=True).stdout.strip()!='0a2b90ff407d57016a4addbd8d66c184932a02d0'))"`
**Nível:** pleno
**O QUE:** Três trocas pequenas em `gateway/panel.html`, um bloco EDITAR para cada uma.
**ASSINATURA:** nada muda.
**EXEMPLOS:**
- clicar em "🕰️ Turnos" chama `window.VIEW_TURNOS`
**CASOS-LIMITE:** nenhum
**PASSOS:**
1. Troque `["olimpo","👑 Olimpo"],` por `["olimpo","👑 Olimpo"],["turnos","🕰️ Turnos"],`.
2. Troque `<script src="/static/talos_painel.js"></script>` por duas linhas: a mesma e `<script src="/static/turnos_painel.js"></script>`.
3. Antes da linha que começa com `talos:v=>window.VIEW_TALOS(v),`, acrescente a linha `turnos:v=>window.VIEW_TURNOS(v),`.
**NÃO FAÇA:** não mude mais nada.
