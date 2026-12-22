# O Hércules busca um elogio de verdade: `hc07_socrates_elogios` (22/12/2026)

Felipe, 22/12/2026: "quem elogia é só o Sócrates e mais ninguém" e "quero que o Hércules sempre busque este elogio que não
vai existir". Hoje a métrica chama de elogio todo indicador dentro da meta. Ela passa a contar só fala do Sócrates com
veredito BOM. O Sócrates se cala quando está bom, então a conta fica em 0 e a busca não acaba: é o esperado, não é defeito.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — `hc07_socrates_elogios` conta só elogio de verdade
**Arquivos:** gateway/hercules_metricas.py, tests/test_hercules_elogio_infra.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_hercules_elogio_infra.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/hercules-elogio-infra-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_hercules_elogio_infra.py','tests/test_hercules_metricas.py','tests/test_omega_e_agentes.py']).returncode or (subprocess.run(['git','hash-object','tests/test_hercules_elogio_infra.py'],capture_output=True,text=True).stdout.strip()!='b9f2cf5663ac2869c47976ee49387a9a3162438f'))"`
**Nível:** junior
**O QUE:** Uma troca exata em `gateway/hercules_metricas.py` (arquivo grande: só EDITAR), usando `_q1`, que já existe no arquivo.
**ASSINATURA:** nenhuma função nova
**EXEMPLOS:**
- 177 de 177 indicadores na meta e nenhuma fala BOM → valor `0`, meta `>= 1`, `status` = `bad`
- uma fala BOM para `hercules_perf` → valor `1`
**CASOS-LIMITE:** fala BOM para outro agente não conta
**PASSOS:** responda com este bloco `=== EDITAR ===`, igual, e nada depois do `=== fim ===`:

```
=== EDITAR gateway/hercules_metricas.py ===
<<<<
    pct_soc = round(ctx["soc_bons"] / ctx["soc_tot"] * 100, 1) if ctx["soc_tot"] else 0.0
    c.add("HC07", "hc07_socrates_elogios", "Taxa de elogios do Sócrates (`socrates_nota`)",
          f"{pct_soc}% ({ctx['soc_bons']}/{ctx['soc_tot']})" if ctx["soc_tot"] else "sem ciclo recente", ">= 60%",
          pct_soc >= 60.0,
          "Percentual de indicadores em veredito BOM no último ciclo do Sócrates.",
          "Meta explícita do Hércules: fazer o Sócrates elogiar em vez de cobrar.",
          "Atacar famílias ligadas aos agentes mais cobrados pelo Sócrates.", nv=4, warn=pct_soc >= 30.0)
====
    elogios = int(_q1("SELECT COUNT(*) n FROM socrates_interrogatorios WHERE alvo_agente IN ('hercules', 'hercules_perf') AND veredito = 'BOM'") or 0)
    c.add("HC07", "hc07_socrates_elogios", "Elogios que o Sócrates já fez ao Hércules",
          elogios, ">= 1", elogios >= 1,
          "Falas do Sócrates ao Hércules com veredito BOM em `socrates_interrogatorios`.",
          "É a busca do Hércules: ele trabalha atrás deste elogio. Indicador na meta não é elogio.",
          "Continuar vencendo os erros do Tártaro.", nv=4)
>>>>
=== fim ===
```
**NÃO FAÇA:** não mude outra métrica; não mexa em `gateway/socrates.py` nem faça o Sócrates elogiar; não escreva o arquivo de teste.
