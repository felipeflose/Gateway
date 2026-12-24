#!/bin/bash
# Gera ../gateway/static/rio.js (rio do Jano em Remotion Player), no mesmo molde do build.sh.
set -e
cd "$(dirname "$0")"
NM="${VIDEO_WORKDIR:-$HOME/.cache/video-design-estilos}/node_modules"
NODE_PATH="$NM" "$NM/.bin/esbuild" src/rio/main.tsx --bundle --format=iife --global-name=RioJano \
  --jsx=automatic --loader:.tsx=tsx --minify --target=es2020 --define:process.env.NODE_ENV='"production"' \
  --outfile=../gateway/static/rio.js
ls -lh ../gateway/static/rio.js
