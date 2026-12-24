#!/usr/bin/env bash
# Run every check side by side (about 20 seconds). Three game windows open briefly.
cd "$(dirname "$0")/.."
out="$PWD/.shots"; mkdir -p "$out"; rm -f "$out"/*.png "$out"/*.log
godot=$(command -v godot-4 || command -v godot4 || command -v godot)
"$godot" --headless --path . --import > "$out/import.log" 2>&1
pids=()
timeout 60 "$godot" --headless --path . --script tests/simulate.gd > "$out/simulate.log" 2>&1 & pids+=($!)
timeout 60 "$godot" --headless --path . -- --quick > "$out/quick.log" 2>&1 & pids+=($!)
for p in 1 2 3; do
  timeout 60 "$godot" --path . --resolution 1920x1080 -- --shots="$out" --part=$p > "$out/part$p.log" 2>&1 & pids+=($!)
done
bad=0; for p in "${pids[@]}"; do wait "$p" || bad=1; done
grep -hE '^pass|FAIL|last round|wins per|OK:|OK$|PART|frames per|SCRIPT ERROR|Assertion' "$out"/*.log
grep -qhE 'FAIL|SCRIPT ERROR|Assertion' "$out"/*.log && bad=1
[ $bad = 0 ] && echo "ALL CHECKS PASSED" || echo "SOMETHING FAILED: see .shots/*.log"
exit $bad
