# Executor de testes das animações: sair da pasta da cena antiga

## Causa (23/12/2026)
O executor dos testes de animação (`testar.sh`) está dentro de `painel-anim/src/esteira/`, a cena v2 que já saiu
do Gateway (`tests/test_sdlc_aba_animacao.py`). Enquanto ele morar lá, apagar a v2 quebra todos os testes. Esta parte
só cria o executor no lugar certo, sem apagar nada.

## Tarefas

### T1 — Criar `painel-anim/testar.sh`
**Arquivos:** painel-anim/testar.sh (novo)
**Aceite:** `bash painel-anim/testar.sh src/mito/testes/esteira.test.tsx && grep -q 'cd "$(dirname "$0")"$' painel-anim/testar.sh && test -f painel-anim/src/esteira/testar.sh`
**Nível:** junior
**O QUE:** um executor que roda um teste da cena em Node: empacota com esbuild e executa. É o mesmo de `painel-anim/src/esteira/testar.sh`, só com a raiz em `painel-anim/`.
**ASSINATURA:** nenhuma função; script bash com um argumento (caminho do teste, relativo a `painel-anim/`).
**EXEMPLOS:**
- `bash painel-anim/testar.sh src/mito/testes/esteira.test.tsx` → sai com 0 e imprime `ok - ...`
- `bash painel-anim/testar.sh` (sem argumento) → sai com erro
**CASOS-LIMITE:** nenhum.
**PASSOS:**
1. CRIAR `painel-anim/testar.sh` com exatamente este conteúdo:
   ```
   #!/bin/bash
   # Roda um teste da cena da esteira em Node: empacota com esbuild (o mesmo do build) e executa.
   # Uso: bash painel-anim/testar.sh src/mito/testes/esteira.test.tsx   (caminho relativo a painel-anim/)
   set -e
   cd "$(dirname "$0")"
   NM="${VIDEO_WORKDIR:-$HOME/.cache/video-design-estilos}/node_modules"
   OUT="$(mktemp -d)/t.cjs"
   NODE_PATH="$NM" "$NM/.bin/esbuild" "$1" --bundle --platform=node --format=cjs --jsx=automatic --loader:.tsx=tsx \
     --log-level=error --outfile="$OUT"
   NODE_PATH="$NM" node "$OUT"
   ```
**NÃO FAÇA:** não apague nem mude `painel-anim/src/esteira/testar.sh` (outra spec faz isso). Não mexa em nenhum teste.
**A RESPOSTA NÃO É JSON**
