#!/bin/bash
# Gera ../gateway/static/fila.js (React + Remotion Player + estilos da skill) usando o node_modules do template da skill.
set -e
cd "$(dirname "$0")"
NM="${VIDEO_WORKDIR:-$HOME/.cache/video-design-estilos}/node_modules"
mkdir -p ../gateway/static
NODE_PATH="$NM" "$NM/.bin/esbuild" src/fila/main.tsx --bundle --format=iife --global-name=FilaAoVivo \
  --jsx=automatic --loader:.tsx=tsx --minify --target=es2020 --define:process.env.NODE_ENV='"production"' \
  --outfile=../gateway/static/fila.js
ls -lh ../gateway/static/fila.js
