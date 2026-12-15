#!/bin/bash
# Gera ../gateway/static/mito_anim.js (o palco mitológico de cada aba) com o mesmo node_modules da Fila.
set -e
cd "$(dirname "$0")"
NM="${VIDEO_WORKDIR:-$HOME/.cache/video-design-estilos}/node_modules"
NODE_PATH="$NM" "$NM/.bin/esbuild" src/mito/Widget.tsx --bundle --format=iife --global-name=MitoAnim \
  --jsx=automatic --loader:.tsx=tsx --minify --target=es2020 --define:process.env.NODE_ENV='"production"' \
  --outfile=../gateway/static/mito_anim.js
ls -lh ../gateway/static/mito_anim.js
