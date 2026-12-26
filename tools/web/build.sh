#!/usr/bin/env bash
# Builds the version that plays in a web browser, and zips it ready to upload.
#   tools/web/build.sh /path/to/Godot_v4.8-stable_linux.x86_64
# It needs the standard Godot with its export templates: the C# edition can't export to the web.
# The build works on a copy, and leaves out data/teams.json so nobody else gets our team names.
set -euo pipefail
godot=${1:?Give the path to the standard Godot 4.8}
cd "$(dirname "$0")/../.."
root=$PWD
copy=$(mktemp -d)
trap 'rm -rf "${copy:?}"' EXIT
git ls-files -co --exclude-standard | grep -vE '^(docs|tests|tools)/|^data/teams\.json$|^\.skills\.json$' | tar -cf - -T - | tar -xf - -C "$copy"
rm -rf "$root/.shots/web/site"
mkdir -p "$root/.shots/web/site"
"$godot" --headless --path "$copy" --import > "$root/.shots/web/build.log" 2>&1
"$godot" --headless --path "$copy" --export-release Web "$root/.shots/web/site/index.html" >> "$root/.shots/web/build.log" 2>&1
if grep -E "SCRIPT ERROR|Parse Error|^ERROR" "$root/.shots/web/build.log"; then exit 1; fi
cd "$root/.shots/web/site"
rm -f ../festive-trail-web.zip
zip -qr ../festive-trail-web.zip .
ls -la . ../festive-trail-web.zip
