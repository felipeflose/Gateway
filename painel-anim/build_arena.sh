#!/bin/bash
# Gera ../gateway/static/arena_anim.js (a Arena das provas do Prometeu em Remotion), com o mesmo node_modules da Fila.
set -e
cd "$(dirname "$0")"
NM="${VIDEO_WORKDIR:-$HOME/.cache/video-design-estilos}/node_modules"
mkdir -p ../gateway/static
NODE_PATH="$NM" "$NM/.bin/esbuild" src/arena/main.tsx --bundle --format=iife --global-name=ArenaCena \
  --jsx=automatic --loader:.tsx=tsx --minify --target=es2020 --define:process.env.NODE_ENV='"production"' \
  --outfile=../gateway/static/arena_anim.js
ls -lh ../gateway/static/arena_anim.js
