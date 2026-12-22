# Métricas de processo, parte 5: rotas (22/12/2026)

**Espera:** só vai para a caixa depois que `processo-4-leitura.md` for aplicada.
Desenho completo, números medidos e ordem das partes: `docs/METRICAS_PROCESSO.md`.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — três rotas
**Arquivos:** gateway/processo_painel.py (novo), tests/test_processo_painel.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_processo_painel.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/processo-5-rotas-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_processo_painel.py']).returncode or (subprocess.run(['git','hash-object','tests/test_processo_painel.py'],capture_output=True,text=True).stdout.strip()!='96525049d36953b6ee35693159b681c788a6bf06'))"`
**Nível:** junior
**O QUE:** Arquivo novo com as rotas que o painel lê. Molde: `gateway/resultado_painel.py`.
**ASSINATURA:** `router`; `processos_resumo()`, `processos_agente(agente: str)`, `processos_recalcular(_)`
**EXEMPLOS:**
- `GET /v1/processos` → `{"calculado_em": 50.0, "agentes": {"cerbero": {"nota", "verde", "vermelho", "cinza"}}}`
- `GET /v1/processos/cerbero` → tem `agente` e as 100 `metricas`
**CASOS-LIMITE:** agente que não está na foto → erro 404; recalcular sem token de admin → recusado
**PASSOS:**
1. Crie `gateway/processo_painel.py` com docstring, `from fastapi import APIRouter, Depends, HTTPException`, `from . import auth, processo` e `router = APIRouter()`.
2. `@router.get("/v1/processos")` em `processos_resumo()`: `e = processo.estado()`; devolva `calculado_em` e `agentes`, cada agente sem a chave `metricas`.
3. `@router.get("/v1/processos/{agente}")` em `processos_agente(agente: str)`: se `agente` não está em `e["agentes"]`, `raise HTTPException(404, f"agente '{agente}' sem métricas de processo")`; devolva `{"calculado_em": e["calculado_em"], "agente": agente, **e["agentes"][agente]}`.
4. `@router.post("/v1/admin/processos/recalcular")` em `processos_recalcular(_: str = Depends(auth.require_admin))`: chame `processo.rodar()` e devolva `processos_resumo()`.
**NÃO FAÇA:** não mexa em `gateway/main.py` (é a parte 7); não crie outra rota; não escreva o arquivo de teste.
