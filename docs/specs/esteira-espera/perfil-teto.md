# Perfil do modelo com teto — a esteira volta a caber no 14b

**Espera:** só vai para `docs/specs/esteira/` depois que o perfil do `qwen2.5-coder:14b` for aparado no banco
(senão este card cai no mesmo estouro que conserta). Diagnóstico completo no KAN-2005 (comentário de 19/12/2026).

## Causa (provada em 19/12/2026)
`gateway/sdlc_perfil.py`, `texto(modelo)`, cola TODOS os avisos do perfil no fim de todo pedido da esteira
(`sdlc_parte.pedir`). O perfil só cresce: o Atlas acrescenta um aviso por falha e nada tira. Em 19/12 o
`qwen2.5-coder:14b` tinha 233 avisos (25.433 caracteres), `phi4:14b` 178 (17.599) e o 7b 77 (8.504). O 14b é a
única arma da esteira (júnior e pleno vazios) e aceita 8192 tokens: todo card caiu na fila com "pedido de ~17 mil
tokens não cabe" (273 ocorrências no Tártaro, família `contexto_estouro / ai_queue / sdlc`), e o laço registrou
isso como "teste falhou". Exemplo: KAN-2327 (Falador), pedido de 34.735 caracteres, dos quais ~25 mil são perfil.

## Comportamento
- `texto(modelo)` leva só os `MAX_AVISOS = 8` avisos mais novos (os últimos da lista), cada um cortado em 200 caracteres.
- Sem aviso, devolve `""` (como hoje). Cabeçalho e formato de cada linha (`- aviso\n`) não mudam.
- O perfil guardado no banco não muda: só o que vai no pedido.

## Tarefas

### T1 — Teto no texto do perfil que vai no pedido
**Arquivos:** gateway/sdlc_perfil.py, tests/test_sdlc_perfil_teto.py (novo, vem do git; não escreva)
**Aceite:** `git cat-file -p refs/sdlc/perfil-teto-teste > tests/test_sdlc_perfil_teto.py && .venv/bin/python -m pytest -q tests/test_sdlc_perfil_teto.py tests/test_sdlc_perfil.py tests/test_sdlc_perfil_parte.py tests/test_sdlc_perfil_painel.py && test "$(git hash-object tests/test_sdlc_perfil_teto.py)" = 4474e76a1d2f3eeb9b42f9b6e62c87cf3dbbf4de && test "$(git diff --numstat HEAD -- gateway/sdlc_perfil.py | cut -f1,2)" = "$(printf '5\t2')"`
**Nível:** junior
**O QUE:** O texto do perfil leva só os 8 avisos mais novos, cada um com no máximo 200 caracteres.
**ASSINATURA:** `texto(modelo: str) -> str` (já existe; só muda o corpo) e a constante `MAX_AVISOS = 8` (nível módulo)
**EXEMPLOS:**
- perfil com 233 avisos → texto com os avisos 225 a 232, menos de 2000 caracteres
- aviso de 5000 caracteres → entra só com os 200 primeiros
- perfil com 3 avisos → os 3 entram
- perfil vazio → `""`
**CASOS-LIMITE:** lista vazia → `return ""`; aviso que não é texto → `str(...)` antes de cortar
**PASSOS:**
1. EDITAR `gateway/sdlc_perfil.py`, troque exatamente este trecho:
   ```
   <<<<
   def texto(modelo):
       avisos = perfil(modelo)["avisos"]
       if not avisos:
           return ""
       return f"\n--- Perfil de {modelo} (erros que você já cometeu; não repita) ---\n" + "\n".join(f"- {a['aviso']}\n" for a in avisos)
   ====
   MAX_AVISOS = 8


   def texto(modelo):
       avisos = perfil(modelo)["avisos"][-MAX_AVISOS:]
       if not avisos:
           return ""
       return f"\n--- Perfil de {modelo} (erros que você já cometeu; não repita) ---\n" + "\n".join(f"- {str(a['aviso'])[:200]}\n" for a in avisos)
   >>>>
   ```
**NÃO FAÇA:** não mexa em `perfil`, `avisar`, `tirar`, `estilo` nem `cli` (o Aceite confere que continuam lá e que
o diff é 5 linhas a mais e 2 a menos); não mude o cabeçalho nem o formato `- aviso\n`; não apague avisos do banco;
não escreva o arquivo de teste (vem do git); não use `while`.
**A RESPOSTA NÃO É JSON**

(ensaio em 19/12/2026 num worktree: com o EDITAR, 13 passed nos 4 arquivos; sem ele, o teste novo dá 3 failed)
