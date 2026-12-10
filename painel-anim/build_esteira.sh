#!/bin/bash
# Gera ../gateway/static/esteira_anim.js (a Esteira ao Vivo v2) com o mesmo node_modules da Fila.
set -e
cd "$(dirname "$0")"
NM="${VIDEO_WORKDIR:-$HOME/.cache/video-design-estilos}/node_modules"
NODE_PATH="$NM" "$NM/.bin/esbuild" src/esteira/Widget.tsx --bundle --format=iife --global-name=EsteiraAnim \
  --jsx=automatic --loader:.tsx=tsx --minify --target=es2020 --define:process.env.NODE_ENV='"production"' \
  --outfile=../gateway/static/esteira_anim.js
ls -lh ../gateway/static/esteira_anim.js
