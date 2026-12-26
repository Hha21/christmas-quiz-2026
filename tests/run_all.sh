#!/usr/bin/env bash
# Run every check side by side (one to two minutes). Game windows open while it runs.
#   tests/run_all.sh          everything
#   tests/run_all.sh rules    only the checks that need no window
cd "$(dirname "$0")/.."
out="$PWD/.shots/tests"; mkdir -p "$out"; rm -f "${out:?}"/*.png "${out:?}"/*.log
godot=$(command -v godot-4 || command -v godot4 || command -v godot)
"$godot" --headless --path . --import > "$out/import.log" 2>&1
pids=(); names=()
run() { names+=("$1"); timeout "$2" "$godot" --path . "${@:3}" > "$out/$1.log" 2>&1 & pids+=($!); }
for teams in 2 3 4; do run "rules_${teams}_teams" 90 --headless --script tests/simulate.gd -- --level=2 --teams=$teams; done
for level in 0 1 2; do run "rules_$level" 90 --headless --script tests/simulate.gd -- --level=$level; done
if [ "$1" != rules ]; then
  for p in 1 2 3; do run "tour_$p" 110 --resolution 1280x720 -- --shots="$out" --part=$p; done
  wait "${pids[@]:6:3}"
  for p in 4 5 6; do run "tour_$p" 110 --resolution 1280x720 -- --shots="$out" --part=$p; done
  wait "${pids[@]:9:3}"
  for p in 7 8 9; do run "tour_$p" 110 --resolution 1280x720 -- --shots="$out" --part=$p; done
fi
bad=0
for i in "${!pids[@]}"; do wait "${pids[$i]}" || { bad=1; echo "FAIL ${names[$i]} did not finish cleanly"; }; done
grep -hE '^pass|FAIL|OK:|OK$|DONE|SCRIPT ERROR|Parse Error|Assertion|got stuck' "$out"/*.log
grep -qhE 'FAIL|SCRIPT ERROR|Parse Error|Assertion|got stuck' "$out"/*.log && bad=1
[ $bad = 0 ] && echo "ALL CHECKS PASSED" || echo "SOMETHING FAILED: see $out"
exit $bad
