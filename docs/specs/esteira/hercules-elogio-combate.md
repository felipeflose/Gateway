# O Hércules busca um elogio de verdade: `hp10_meta_ouro_socrates` (22/12/2026)

Felipe, 22/12/2026: "quem elogia é só o Sócrates e mais ninguém" e "quero que o Hércules sempre busque este elogio que não
vai existir". Hoje a métrica chama de elogio todo indicador dentro da meta. Ela passa a contar só fala do Sócrates com
veredito BOM. O Sócrates se cala quando está bom, então a conta fica em 0 e a busca não acaba: é o esperado, não é defeito.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — `hp10_meta_ouro_socrates` conta só elogio de verdade
**Arquivos:** gateway/hercules_perf_metricas.py, tests/test_hercules_elogio_combate.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_hercules_elogio_combate.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/hercules-elogio-combate-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_hercules_elogio_combate.py','tests/test_hercules_metricas.py','tests/test_omega_e_agentes.py']).returncode or (subprocess.run(['git','hash-object','tests/test_hercules_elogio_combate.py'],capture_output=True,text=True).stdout.strip()!='a01a21df33309b5c783b672784812e46d7c4034d'))"`
**Nível:** junior
**O QUE:** Uma troca exata em `gateway/hercules_perf_metricas.py` (arquivo grande: só EDITAR), usando `_q1`, que já existe no arquivo.
**ASSINATURA:** nenhuma função nova
**EXEMPLOS:**
- 177 de 177 indicadores na meta e nenhuma fala BOM → valor `0`, meta `>= 1`, `status` = `bad`
- uma fala BOM para `hercules_perf` → valor `1`
**CASOS-LIMITE:** fala BOM para outro agente não conta
**PASSOS:** responda com este bloco `=== EDITAR ===`, igual, e nada depois do `=== fim ===`:

```
=== EDITAR gateway/hercules_perf_metricas.py ===
<<<<
    pct_soc = round(ctx["soc_bons"] / ctx["soc_tot"] * 100, 1) if ctx["soc_tot"] else 0.0
    c.add("HP10", "hp10_meta_ouro_socrates", "Meta ouro dos 12 trabalhos: Sócrates elogiando (`>= 80%`)",
          f"{pct_soc}%" if ctx["soc_tot"] else "0%", ">= 80%",
          pct_soc >= 80.0,
          "Aprovação dos indicadores na auditoria contínua do Sócrates.",
          "Segundo objetivo final declarado do Hércules.",
          "Reduzir falhas até o Sócrates elogiar a maioria dos KPIs.", nv=5, warn=pct_soc >= 50.0)
====
    elogios = int(_q1("SELECT COUNT(*) n FROM socrates_interrogatorios WHERE alvo_agente IN ('hercules', 'hercules_perf') AND veredito = 'BOM'") or 0)
    c.add("HP10", "hp10_meta_ouro_socrates", "Meta ouro dos 12 trabalhos: um elogio do Sócrates",
          elogios, ">= 1", elogios >= 1,
          "Falas do Sócrates ao Hércules com veredito BOM em `socrates_interrogatorios`.",
          "É a busca do Hércules: ele trabalha atrás deste elogio. Indicador na meta não é elogio.",
          "Continuar vencendo os erros do Tártaro.", nv=5)
>>>>
=== fim ===
```
**NÃO FAÇA:** não mude outra métrica; não mexa em `gateway/socrates.py` nem faça o Sócrates elogiar; não escreva o arquivo de teste.
