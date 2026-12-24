#!/usr/bin/env bash
# Start Festive Trail. After any change to the pictures, models or sounds it prepares them first.
set -e
cd "$(dirname "$0")"
godot=$(command -v godot-4 || command -v godot4 || command -v godot || true)
if [ -z "$godot" ]; then
  echo "Godot 4 isn't installed. Try: sudo snap install godot-4" >&2
  exit 1
fi
ready=.godot/ready_to_play
if [ ! -f "$ready" ] || [ -n "$(find assets data scripts scenes project.godot -newer "$ready" -type f -print -quit)" ]; then
  echo "Getting the island ready. The first time can take a minute."
  "$godot" --headless --path . --import > /dev/null 2>&1 || true
  mkdir -p .godot && touch "$ready"
fi
exec "$godot" --path . "$@"
