#!/bin/bash
# Gera ../gateway/static/aovivo_anim.js (o Olimpo ao vivo da aba Ao Vivo), com o mesmo node_modules da Fila.
set -e
cd "$(dirname "$0")"
NM="${VIDEO_WORKDIR:-$HOME/.cache/video-design-estilos}/node_modules"
NODE_PATH="$NM" "$NM/.bin/esbuild" src/aovivo/main.tsx --bundle --format=iife --global-name=OlimpoVivo \
  --jsx=automatic --loader:.tsx=tsx --minify --target=es2020 --define:process.env.NODE_ENV='"production"' \
  --outfile=../gateway/static/aovivo_anim.js
ls -lh ../gateway/static/aovivo_anim.js
