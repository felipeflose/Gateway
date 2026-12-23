# O Prometeu mantém uma arma leve (Felipe, 23/12/2026), parte 2

**Depois de:** `prometeu-leve-1-escolher.md`

Agente esperando memória é culpa do Prometeu: os modelos pequenos fizeram as 6 provas, nenhum tirou 100%, e por isso
ele nunca mantém um no SSD. Os agentes acabam num modelo de 14b que não cabe.

## Tarefas

### T1 — a arma leve fica no SSD
**Arquivos:** gateway/disco.py, tests/test_prometeu_leve_fica.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_prometeu_leve_fica.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/prometeu-leve-fica-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_prometeu_leve_fica.py']).returncode or (subprocess.run(['git','hash-object','tests/test_prometeu_leve_fica.py'],capture_output=True,text=True).stdout.strip()!='21e82e9aeb75d30ea1318cadef46e55a356d1e3e'))"`
**Nível:** junior
**O QUE:** Em `motivo_para_ficar`, a arma leve do Prometeu tem motivo para ficar.
**ASSINATURA:** `motivo_para_ficar(model)` → `str` ou `None`, como hoje.
**EXEMPLOS:**
- `motivo_para_ficar(prometeu_leve.atual())` → `"arma leve do Prometeu"`
**CASOS-LIMITE:** nenhum.
**PASSOS:** responda com estes blocos, iguais, e nada depois do último `=== fim ===`:

```
=== EDITAR gateway/disco.py ===
<<<<
    if nota_cheia(model):
        return "100% em todas as provas"
====
    from . import prometeu_leve
    if model == prometeu_leve.atual():
        return "arma leve do Prometeu"
    if nota_cheia(model):
        return "100% em todas as provas"
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha; não escreva o arquivo de teste.
