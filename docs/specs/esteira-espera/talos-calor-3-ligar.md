# Talos cobra o calor (24/12/2026)

**Depois de:** `talos-calor-1-medir.md`

Felipe (24/12/2026): o Talos cuida do KPI de calor. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — O calor entra nas medidas do Talos
**Arquivos:** gateway/talos.py, tests/test_talos_calor_ligado.py (novo, vem do git; não escreva), tests/test_talos.py (vem do git; não escreva)
**Aceite:** `test -f gateway/talos_calor.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; [open(a,'wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/'+r],capture_output=True,check=True).stdout) for a,r in (('tests/test_talos_calor_ligado.py','talos-calor-3-ligar-teste'),('tests/test_talos.py','talos-calor-3-suite'))]; sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_talos_calor_ligado.py','tests/test_talos.py']).returncode)"`
**Nível:** pleno
**O QUE:** `metricas(agora)` de `gateway/talos.py` passa a devolver, no fim, as três medidas de `talos_calor.metricas(agora)`.
**ASSINATURA:** `metricas(agora)` não muda.
**EXEMPLOS:**
- `talos.metricas(agora)[-1]["id"]` → `"ia_ritmo_pct"`
**CASOS-LIMITE:** nenhum
**PASSOS:**
1. Em `metricas`, troque este trecho exato:
```
    return [{"id": i, "nome": n, "valor": v, "meta": f"{s} {m}", "ok": v <= m if s == "<=" else v >= m, "porque": p}
            for i, n, v, s, m, p in linhas]
```
2. por este:
```
    from . import talos_calor
    return [{"id": i, "nome": n, "valor": v, "meta": f"{s} {m}", "ok": v <= m if s == "<=" else v >= m, "porque": p}
            for i, n, v, s, m, p in linhas] + talos_calor.metricas(agora)
```
**NÃO FAÇA:** não mude as outras medidas nem outra função.
