#!/bin/bash
# Religa o que o botão "Desligar TUDO" desligou (data/desligado.txt).
LISTA="$(cd "$(dirname "$0")/.." && pwd)/data/desligado.txt"
[ -f "$LISTA" ] || { echo "nada anotado em $LISTA"; exit 1; }
G="gui/$(id -u)"
# de trás para a frente: banco e busca sobem antes de quem usa
tail -r "$LISTA" | while IFS='|' read -r label plist ligado; do
  launchctl enable "$G/$label"
  [ "$ligado" = 1 ] || continue
  if [ -n "$plist" ]; then
    launchctl bootstrap "$G" "$plist" && echo "ligado $label" || echo "FALHOU $label"
  elif [ "$label" = com.ollama.ollama ]; then
    open -a Ollama && echo "ligado $label"
  fi
done
