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
