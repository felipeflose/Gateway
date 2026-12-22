# A aba do Sócrates mostra a ronda completa (22/12/2026)

**Espera:** só vai para a caixa depois que `socrates-ronda-ligar.md` for aplicada (é ela que põe `ronda` no estado).
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — quadro da ronda na aba
**Arquivos:** gateway/panel.html, tests/test_socrates_ronda_painel.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_socrates_ronda_painel.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/socrates-ronda-painel-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_socrates_ronda_painel.py']).returncode or (subprocess.run(['git','hash-object','tests/test_socrates_ronda_painel.py'],capture_output=True,text=True).stdout.strip()!='b8fd9446447960f52f39ab613fb8b2b73e21c6a5'))"`
**Nível:** junior
**O QUE:** Uma troca em `gateway/panel.html` (arquivo grande: só EDITAR).
**ASSINATURA:** nenhuma
**EXEMPLOS:**
- `dt.ronda` ausente → nada aparece
- `dt.ronda` presente → total, fora do verde, voltas e as perguntas do último lote
**CASOS-LIMITE:** todo texto que vem do banco passa por `esc()`
**PASSOS:** responda com este bloco `=== EDITAR ===`, igual, e nada depois do último `=== fim ===`:

```
=== EDITAR gateway/panel.html ===
<<<<
   <details style="margin-top:10px"><summary class="small" style="cursor:pointer;font-weight:600">📊 Ver todos os KPIs fora da meta agora (${fora.length} de ${sk.total_kpis??0})</summary>
====
   ${dt.ronda?`<details open style="margin-top:10px"><summary class="small" style="cursor:pointer;font-weight:600">🔎 Ronda por todas as métricas: ${dt.ronda.total} no total, ${dt.ronda.fora} fora do verde, ${dt.ronda.voltas} volta(s) completa(s)</summary>
    <div class="tbl" style="max-height:30vh;margin-top:6px"><table><tr><th>De quem</th><th>🗣️ Pergunta</th></tr>
    ${dt.ronda.perguntas.map(p=>`<tr><td class="small"><b>${esc(p.dono)}</b></td><td class="small">${esc(p.pergunta)}</td></tr>`).join("")}
    </table></div>
   </details>`:""}
   <details style="margin-top:10px"><summary class="small" style="cursor:pointer;font-weight:600">📊 Ver todos os KPIs fora da meta agora (${fora.length} de ${sk.total_kpis??0})</summary>
>>>>
=== fim ===
```
**NÃO FAÇA:** não mude outra linha; não escreva o arquivo de teste.
