# O Sócrates não elogia: o placar do Hércules mostra o que ele cobra (22/12/2026)

Felipe, 22/12/2026: "como o cara mais provocador consegue elogiar?". O número era só a conta de indicadores dentro da
meta de TODOS os agentes, com o nome errado. A aba do Hércules passa a mostrar quantos ele ainda cobra.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — placar de cobranças na aba do Hércules
**Arquivos:** gateway/static/hercules_painel.js, tests/test_socrates_placar_hercules.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_socrates_placar_hercules.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/socrates-placar-hercules-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_socrates_placar_hercules.py','tests/test_hercules.py::test_painel_js_mostra_rodadas_da_batalha']).returncode or (subprocess.run(['git','hash-object','tests/test_socrates_placar_hercules.py'],capture_output=True,text=True).stdout.strip()!='e8ca2a62d1abda16e0d3c71323a3b5fde61f8fb9'))"`
**Nível:** junior
**O QUE:** Duas trocas em `gateway/static/hercules_painel.js` (arquivo grande: só EDITAR).
**ASSINATURA:** nenhuma
**EXEMPLOS:**
- `{"perguntas": 177, "elogios": 101}` → `76 de 177`, em vermelho
- tudo na meta → `0 de 177`, em verde
**CASOS-LIMITE:** `d.socrates` ausente → `0 de 0`
**PASSOS:** responda com estes dois blocos `=== EDITAR ===`, iguais, e nada depois do último `=== fim ===`:

```
=== EDITAR gateway/static/hercules_painel.js ===
<<<<
    const soc = d.socrates || {}, pct = soc.perguntas ? Math.round((100 * soc.elogios) / soc.perguntas) : 0;
====
    const soc = d.socrates || {}, cobra = (soc.perguntas || 0) - (soc.elogios || 0);
>>>>
=== fim ===
=== EDITAR gateway/static/hercules_painel.js ===
<<<<
      ${[["🌋", "erros no Tártaro", mil((d.tartaro || {}).abertos), "var(--bad)"], ["🗣️", "elogios do Sócrates", pct + "%", pct >= 50 ? "var(--ok)" : "var(--warn)"],
====
      ${[["🌋", "erros no Tártaro", mil((d.tartaro || {}).abertos), "var(--bad)"], ["🗣️", "indicadores que o Sócrates ainda cobra", `${cobra} de ${soc.perguntas || 0}`, cobra ? "var(--bad)" : "var(--ok)"],
>>>>
=== fim ===
```
**NÃO FAÇA:** não mude outra linha; não mexa em `gateway/hercules.py`; não escreva o arquivo de teste.
