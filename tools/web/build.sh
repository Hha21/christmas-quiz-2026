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
git ls-files -co --exclude-standard | grep -vE '^(docs|tests|tools)/|^data/teams\.json$|^\.skills\.json$' | while read -r f; do [ -e "$f" ] && echo "$f"; done | tar -cf - -T - | tar -xf - -C "$copy"
# photos and the ground can lose a little detail, which makes the download far smaller
sed -i 's/^compress\/mode=0/compress\/mode=1/; s/^compress\/lossy_quality=.*/compress\/lossy_quality=0.85/' \
  "$copy"/assets/photos/*.import "$copy"/assets/world/ground_colour.png.import "$copy"/assets/world/ground_normal.png.import
for song in "$copy"/assets/audio/music/*.ogg; do
  ffmpeg -nostdin -v error -y -i "$song" -c:a libvorbis -q:a 1.5 "$copy/song.ogg" && mv "$copy/song.ogg" "$song"
done
cp tools/web/pack_scenery.gd "$copy/pack_scenery.gd"
rm -rf "$root/.shots/web/site"
mkdir -p "$root/.shots/web/site"
"$godot" --headless --path "$copy" --import > "$root/.shots/web/build.log" 2>&1
"$godot" --headless --path "$copy" --script pack_scenery.gd >> "$root/.shots/web/build.log" 2>&1
rm -f "$copy"/pack_scenery.gd*
"$godot" --headless --path "$copy" --export-release Web "$root/.shots/web/site/index.html" >> "$root/.shots/web/build.log" 2>&1
if grep -E "SCRIPT ERROR|Parse Error|^ERROR" "$root/.shots/web/build.log"; then exit 1; fi
cd "$root/.shots/web/site"
# small pieces, named after their contents so that a browser never mixes an old one with a new one
python3 - "$root/tools/web/pieces.js" <<'PY'
import gzip, hashlib, json, os, sys
SIZE = 4_000_000
pieces, packed = {}, 0
for name in ('index.pck', 'index.wasm'):
    data = open(name, 'rb').read()
    pieces[name] = []
    for at in range(0, len(data), SIZE):
        part = data[at:at + SIZE]
        packed += len(gzip.compress(part, 6)) # web hosts compress them on the way out
        pieces[name].append(f'part-{len(pieces[name]):02d}-{hashlib.sha256(part).hexdigest()[:10]}.bin')
        open(pieces[name][-1], 'wb').write(part)
    os.remove(name)
page = open('index.html').read()
total = round(packed / 1e6 / 5) * 5
script = '<script>const PIECES = ' + json.dumps(pieces) + ';\n' + open(sys.argv[1]).read() + '</script>\n'
assert page.count('<script src="index.js">') == 1 and page.count('ABOUT_MB') == 1
page = page.replace('<script src="index.js">', script + '<script src="index.js" onerror="setTimeout(() => location.reload(), 2000)">').replace('ABOUT_MB', f'{total} MB')
open('index.html', 'w').write(page)
PY
rm -f ../festive-trail-web.zip
zip -qr ../festive-trail-web.zip .
ls -la . ../festive-trail-web.zip
