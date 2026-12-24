"""Lay out the trail and write data/board.json.  Run: python3 tools/board/generate_board.py

The main trail zigzags up the mountain in four rows. Each junction swaps one bend
(the scenic route) for a shorter, riskier cut across it.
"""
import json
import math
import os

SPACING = 2.45         # distance between tiles
HALF_WIDTH = 12.5      # the straight rows run from -HALF_WIDTH to +HALF_WIDTH
ROWS = [9.0, 3.5, -2.0, -7.5]
OUT = os.path.join(os.path.dirname(__file__), "..", "..", "data", "board.json")

# Effects by position along the main trail. Everything else is a plain tile.
EFFECTS = {4: "gift", 7: "ice", 16: "gift", 19: "gust", 22: "ice", 25: "drift", 28: "gift", 31: "ice", 34: "gust"}
JUNCTIONS = [
    {"row": 0, "tiles": ["ice", "gust", "drift"], "prompt": "Round the lake, or straight across it?",
     "scenic": "Lakeside Path", "scenic_hint": "Longer, but there are gifts", "scenic_gifts": [1, 3, 5],
     "short": "Frozen Lake", "short_hint": "3 tiles shorter: ice, wind and a snowdrift"},
    {"row": 2, "tiles": ["gust", "drift", "ice"], "prompt": "Through the village, or over the pass?",
     "scenic": "Gingerbread Lane", "scenic_hint": "Longer, but there are gifts", "scenic_gifts": [1, 3, 5],
     "short": "Blizzard Pass", "short_hint": "3 tiles shorter: wind, a snowdrift and ice"},
]


def trail():
    pts = []
    for i, z in enumerate(ROWS):
        d = 1 if i % 2 == 0 else -1
        end = 0.0 if i == len(ROWS) - 1 else HALF_WIDTH * d
        pts += [(-HALF_WIDTH * d + (end + HALF_WIDTH * d) * t / 100, z) for t in range(101)]
        if i < len(ROWS) - 1:
            r = (z - ROWS[i + 1]) / 2
            pts += [(HALF_WIDTH * d + d * r * 0.8 * math.sin(a), z - r + r * math.cos(a))
                    for a in (math.pi * t / 60 for t in range(1, 60))]
    pts.append((0.0, -10.2))
    return pts


def resample(pts, step=None, count=None):
    length = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
    n = count or round(length / step)
    out, need, run = [pts[0]], length / n, 0.0
    for a, b in zip(pts, pts[1:]):
        seg = math.dist(a, b)
        while seg and run + seg >= need * len(out) - 1e-9 and len(out) <= n:
            t = (need * len(out) - run) / seg
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        run += seg
    return out


def main():
    main_pts = resample(trail(), step=SPACING)
    last = len(main_pts) - 1
    tiles = [{"id": i, "type": EFFECTS.get(i, "standard"), "pos": [round(x, 2), round(z, 2)],
              "next": [i + 1] if i < last else []} for i, (x, z) in enumerate(main_pts)]
    tiles[0]["type"], tiles[last]["type"] = "start", "finish"
    for j in JUNCTIONS:
        z0, z1, side = ROWS[j["row"]], ROWS[j["row"] + 1], 1 if j["row"] % 2 == 0 else -1
        bend = [i for i, (x, z) in enumerate(main_pts) if z1 + 0.05 < z < z0 - 0.05]
        a = bend[0] - 2
        b = a + len(j["tiles"]) + 4
        (ax, az), (bx, bz) = main_pts[a], main_pts[b]
        # Bow the cut inwards so its tiles stay clear of the main trail.
        curve = [(ax + (bx - ax) * t - side * 2.2 * math.sin(math.pi * t) ** 1.6, az + (bz - az) * t)
                 for t in (k / 80 for k in range(81))]
        cut = resample(curve, count=len(j["tiles"]) + 1)[1:-1]
        first = len(tiles)
        for k, ((x, z), kind) in enumerate(zip(cut, j["tiles"])):
            tiles.append({"id": first + k, "type": kind, "pos": [round(x, 2), round(z, 2)],
                          "next": [first + k + 1] if k < len(cut) - 1 else [b]})
        for i in range(a + 1, b):
            tiles[i]["type"] = "gift" if i - a in j["scenic_gifts"] else "standard"
        tiles[b]["type"] = "standard"
        tiles[a].update(type="junction", next=[a + 1, first], prompt=j["prompt"],
                        labels=[j["scenic"], j["short"]], hints=[j["scenic_hint"], j["short_hint"]])
    with open(OUT, "w") as f:
        f.write('{"start": 0, "finish": %d, "tiles": [\n' % last)
        f.write(",\n".join("  " + json.dumps(t) for t in tiles) + "\n]}\n")
    gap = min(math.dist(p["pos"], q["pos"]) for p in tiles for q in tiles if p["id"] < q["id"])
    print(f"{len(tiles)} tiles, main trail {last} steps, closest pair {gap:.2f}")


main()
