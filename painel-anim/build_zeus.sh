#!/bin/bash
# Gera ../gateway/static/zeus.js (a página do Zeus, Remotion Player), no mesmo molde do build.sh.
set -e
cd "$(dirname "$0")"
NM="${VIDEO_WORKDIR:-$HOME/.cache/video-design-estilos}/node_modules"
NODE_PATH="$NM" "$NM/.bin/esbuild" src/zeus/main.tsx --bundle --format=iife \
  --jsx=automatic --loader:.tsx=tsx --minify --target=es2020 --define:process.env.NODE_ENV='"production"' \
  --outfile=../gateway/static/zeus.js
ls -lh ../gateway/static/zeus.js
