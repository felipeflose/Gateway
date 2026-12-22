# Métricas de processo, parte 10: o quadro na aba Ômega (22/12/2026)

**Espera:** só vai para a caixa depois que `processo-7-ligar.md` e `processo-9-script.md` forem aplicadas.
Desenho completo, números medidos e ordem das partes: `docs/METRICAS_PROCESSO.md`.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — o lugar do quadro e a chamada
**Arquivos:** gateway/static/omega_painel.js, tests/test_processo_tela_omega.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_processo_tela_omega.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/processo-10-aba-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_processo_tela_omega.py']).returncode or (subprocess.run(['git','hash-object','tests/test_processo_tela_omega.py'],capture_output=True,text=True).stdout.strip()!='684860faf746dd0d77594b9925bc6cf435f55c0f'))"`
**Nível:** junior
**O QUE:** Duas trocas em `gateway/static/omega_painel.js` (arquivo grande: só EDITAR).
**ASSINATURA:** nenhuma função nova
**EXEMPLOS:**
- a aba Ômega mostra o quadro logo abaixo das métricas de resultado
**CASOS-LIMITE:** sem o script carregado → a aba abre normal, sem o quadro
**PASSOS:** responda com estes blocos `=== EDITAR ===`, iguais, e nada depois do último `=== fim ===`:

```
=== EDITAR gateway/static/omega_painel.js ===
<<<<
      ${resSecao(resultados)}
====
      ${resSecao(resultados)}
      <div id="processos"></div>
>>>>
=== fim ===
=== EDITAR gateway/static/omega_painel.js ===
<<<<
            </tr>`).join("")}
          </table></div>
        </div>
      </div>`;
====
            </tr>`).join("")}
          </table></div>
        </div>
      </div>`;
    if (window.montarProcessos) window.montarProcessos();
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha; não escreva o arquivo de teste.
