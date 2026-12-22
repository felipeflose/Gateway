# Métricas de processo, parte 7: ligar no Gateway (22/12/2026)

**Espera:** só vai para a caixa depois que `processo-5-rotas.md` e `processo-6-alerta.md` forem aplicadas.
Desenho completo, números medidos e ordem das partes: `docs/METRICAS_PROCESSO.md`.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — rotas e worker no `main.py`
**Arquivos:** gateway/main.py, tests/test_processo_ligar.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_processo_ligar.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/processo-7-ligar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_processo_ligar.py','tests/test_processo_painel.py','tests/test_processo_alerta.py']).returncode or (subprocess.run(['git','hash-object','tests/test_processo_ligar.py'],capture_output=True,text=True).stdout.strip()!='c53d66f9f587eb8c38d5f0bef81aa455319d7d64'))"`
**Nível:** junior
**O QUE:** Duas trocas em `gateway/main.py` (arquivo grande: só EDITAR).
**ASSINATURA:** nenhuma função nova
**EXEMPLOS:**
- `GET /v1/processos` → existe no Gateway
**CASOS-LIMITE:** nenhum
**PASSOS:** responda com estes blocos `=== EDITAR ===`, iguais, e nada depois do último `=== fim ===`:

```
=== EDITAR gateway/main.py ===
<<<<
from .resultado_painel import router as _resultado_router; app.include_router(_resultado_router)
====
from .resultado_painel import router as _resultado_router; app.include_router(_resultado_router)
from .processo_painel import router as _processo_router; app.include_router(_processo_router)
>>>>
=== fim ===
=== EDITAR gateway/main.py ===
<<<<
    resultado.start_worker()        # métricas de resultado: coleta, mede e aplica a consequência a cada 15 min
====
    resultado.start_worker()        # métricas de resultado: coleta, mede e aplica a consequência a cada 15 min
    from . import processo_alerta
    processo_alerta.start_worker()  # métricas de processo: 100 por agente, de hora em hora
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha; não escreva o arquivo de teste.
