#!/usr/bin/env bash
# Start Festive Trail. The first run also prepares the images and models (a few seconds).
set -e
cd "$(dirname "$0")"
godot=$(command -v godot-4 || command -v godot4 || command -v godot || true)
if [ -z "$godot" ]; then
  echo "Godot 4 isn't installed. Try: sudo snap install godot-4" >&2
  exit 1
fi
[ -d .godot/imported ] || "$godot" --headless --path . --import
exec "$godot" --path . "$@"
