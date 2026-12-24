"""Write data/board.json from the map in tools/world/layout.py.  Run: python3 tools/board/generate_board.py"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "world"))
import layout as L  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "data", "board.json")
# What each tile does, section by section. Shared corners are added separately.
TYPES = {
    "start": "start normal present camera humbug cocoa",
    "market": "normal present cracker wheel present santa cocoa",
    "ice": "ice snowball ice humbug ice",
    "mountain": "train present wheel normal snowball normal cracker present normal camera humbug cocoa present "
                "humbug normal present humbug snowball toboggan wheel present camera santa cracker cocoa humbug",
    "scenic": "present snowball wheel present yeti",
    "pass": "ice yeti",
    "summit": "humbug cracker present finish",
}
FORKS = {
    "fork1": dict(prompt="Through the market, or straight across the lake?", labels=["Market Road", "Frozen Lake"],
                  hints=["2 tiles longer, with presents and treats", "Shorter, but it's slippery out there"]),
    "fork2": dict(prompt="Round the mountain, or over Blizzard Pass?", labels=["Mountain Road", "Blizzard Pass"],
                  hints=["3 tiles longer, with presents on the way", "Shorter, but something hairy lives up there"]),
}


def main():
    tiles, ids = [], {}

    def add(kind, x, z, y, key):
        ids[key] = len(tiles)
        tiles.append({"id": len(tiles), "type": kind, "pos": [round(float(v), 3) for v in (x, y, z)], "next": []})

    for name, corner in (("start", "fork1"), ("market", None), ("ice", "merge1"), ("mountain", "fork2"), ("scenic", None), ("pass", "merge2"), ("summit", None)):
        pts, kinds = L.section(name), TYPES[name].split()
        first = 0 if name == "start" else 1
        want = len(pts) - 1 - first + (1 if name == "summit" else 0)
        assert len(kinds) == want, f"{name} needs {want} tiles, has {len(kinds)}"
        for i, kind in enumerate(kinds):
            add(kind, *pts[first + i], (name, i))
        if corner:
            add("fork" if corner.startswith("fork") else "normal", *pts[-1], corner)
    count = {k: len(v.split()) for k, v in TYPES.items()}

    def link(section, before, after):
        chain = [before] + [(section, i) for i in range(count[section])] + [after]
        for a, b in zip(chain, chain[1:]):
            if a is not None and b is not None:
                tiles[ids[a]]["next"].append(ids[b])
    link("start", None, "fork1")
    link("market", "fork1", "merge1")
    link("ice", "fork1", "merge1")
    link("mountain", "merge1", "fork2")
    link("scenic", "fork2", "merge2")
    link("pass", "fork2", "merge2")
    link("summit", "merge2", None)
    for name, words in FORKS.items():
        tiles[ids[name]].update(words)
    # where the train and the toboggan take you
    tiles[ids[("mountain", 0)]]["to"] = ids[("mountain", 5)]
    tiles[ids[("mountain", 18)]]["to"] = ids[("mountain", 14)]
    with open(OUT, "w") as f:
        f.write('{"start": 0, "finish": %d, "tiles": [\n' % ids[("summit", count["summit"] - 1)])
        f.write(",\n".join("  " + json.dumps(t) for t in tiles) + "\n]}\n")
    gap = min(math.hypot(p["pos"][0] - q["pos"][0], p["pos"][2] - q["pos"][2]) for p in tiles for q in tiles if p["id"] < q["id"])
    tally = {}
    for t in tiles:
        tally[t["type"]] = tally.get(t["type"], 0) + 1
    print(len(tiles), "tiles, closest pair %.2f" % gap, tally)


main()
