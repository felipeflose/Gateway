# O Prometeu mantém uma arma leve (Felipe, 23/12/2026), parte 1

Agente esperando memória é culpa do Prometeu: os modelos pequenos fizeram as 6 provas, nenhum tirou 100%, e por isso
ele nunca mantém um no SSD. Os agentes acabam num modelo de 14b que não cabe.

## Tarefas

### T1 — `prometeu_leve`
**Arquivos:** gateway/prometeu_leve.py (novo), tests/test_prometeu_leve.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_prometeu_leve.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/prometeu-leve-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_prometeu_leve.py']).returncode or (subprocess.run(['git','hash-object','tests/test_prometeu_leve.py'],capture_output=True,text=True).stdout.strip()!='8dcb4337ef21b348f21d20a3b68880c25810abc1'))"`
**Nível:** junior
**O QUE:** Dizer qual é o melhor modelo de até 3,5 GB nas provas.
**ASSINATURA:** `arma_leve(placar, funcoes)` → nome ou `None`; `atual()` → nome ou `None`.
**EXEMPLOS:**
- placar com um modelo de 1,3 GB (notas 80 e 40) e um de 9 GB (notas 100 e 100) → o de 1,3 GB
**CASOS-LIMITE:** sem tamanho, `aptidao == "barrado"` ou faltando alguma prova → não entra; ninguém serve → `None`.
**PASSOS:** o arquivo é este, mande exatamente assim:

```python
"""A arma leve do Prometeu: o melhor modelo pequeno nas provas. Fica no SSD para os agentes não esperarem memória."""
TETO_GB = 3.5


def arma_leve(placar, funcoes):
    melhor, nota_melhor = None, 0.0
    for p in placar:
        gb = float(p.get("size_gb") or 0)
        f = p.get("funcoes") or {}
        if not 0 < gb <= TETO_GB or p.get("aptidao") == "barrado" or any(x not in f for x in funcoes):
            continue
        nota = sum(float(f[x].get("nota_pct") or 0) for x in funcoes) / len(funcoes)
        if nota > nota_melhor:
            melhor, nota_melhor = p["model"], nota
    return melhor


def atual():
    from . import arena_prometeu
    return arma_leve(arena_prometeu._placar_unificado(), arena_prometeu.FUNCOES)
```
**NÃO FAÇA:** não mude outro arquivo; não escreva o arquivo de teste.
