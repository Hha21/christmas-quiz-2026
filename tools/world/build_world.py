"""Assemble the island, scatter the forest, bake the light and write the files Godot loads.

Run with the official Blender 5.0.1 after cache_props.py:
  blender -b -t 4 --python tools/world/build_world.py -- preview out.png [main|globe|x,y,z,tx,ty,tz,fov]
  blender -b -t 4 --python tools/world/build_world.py -- bake        lights everything and writes .shots/world/out
Then tools/world/import_world.gd turns the result into Godot resources.
"""
import json
import math
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path[:0] = [HERE, os.path.join(ROOT, "tools", "blender")]
import bpy  # noqa: E402
import numpy as np  # noqa: E402

import festive_lib as F  # noqa: E402
import layout as L  # noqa: E402
import paint_ground as G  # noqa: E402
from cache_props import CACHE, GLOW, SCATTER, SHINY, TWINKLE, arrays, lights  # noqa: E402

OUT = os.path.join(ROOT, ".shots", "world", "out")
rng = random.Random(2412)
T0 = time.time()
FAIRY = {"start": ["GlowWarm"], "market": ["GlowRed", "GlowYellow", "GlowGreen", "GlowBlue"], "ice": ["GlowIce"], "mountain": ["GlowWarm"],
         "scenic": ["GlowIce", "GlowWhite"], "pass": ["GlowIce"], "summit": ["GlowYellow", "GlowRed"]}


def log(*a):
    print(f"[{time.time() - T0:5.1f}s]", *a, flush=True)


# ---------------------------------------------------------------- mesh arrays
def load(name, v=0):
    path = os.path.join(CACHE, f"{name}_{v}.npz")
    if not os.path.exists(path):
        return None
    with np.load(path) as f:
        return {k: f[k] for k in f.files}


def made(objs):
    """Arrays for something built right here with the modelling kit (Blender coordinates, already in place)."""
    objs = [o for o in F.flatten([objs]) if o is not None]
    bpy.context.view_layer.update()
    lamps = lights(objs)
    mesh = [o for o in objs if o.type == "MESH"]
    whole = F.join(mesh) if len(mesh) > 1 else mesh[0]
    a = arrays(whole, F)
    a["lights"] = lamps
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    return a


def turn(yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def put(a, x, y, z, yaw=0.0, scale=1.0, grade=0.0):
    """A copy of some arrays, moved into the world. grade tilts long pieces along their own x axis."""
    m = turn(yaw)
    pos = a["pos"] * scale
    if grade:
        pos = pos.copy()
        pos[:, 1] += pos[:, 0] * grade
    out = dict(a, pos=(pos @ m.T + (x, y, z)).astype(np.float32), nrm=(a["nrm"] @ m.T).astype(np.float32))
    lamp = a["lights"].copy()
    if len(lamp):
        lamp[:, :3] = (lamp[:, :3] * scale) @ m.T + (x, y, z)
        lamp[:, 3] *= scale ** 2
        lamp[:, 4] *= scale
    out["lights"] = lamp
    return out


def merge(parts):
    parts = [p for p in parts if p is not None and len(p["pos"])]
    out, off = {}, 0
    tris = []
    for p in parts:
        tris.append(p["tris"] + off)
        off += len(p["pos"])
    for k in ("pos", "nrm", "col", "kind", "phase", "lights"):
        out[k] = np.concatenate([p[k] for p in parts])
    out["tris"] = np.concatenate(tris)
    return out


def refine(a, limit=0.5, rounds=4):
    """Split long edges so baked light has enough points to land on. Shared edges always split alike."""
    keys = ("pos", "nrm", "col", "kind", "phase")
    v = {k: a[k] for k in keys}
    t = a["tris"]
    for _ in range(rounds):
        e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
        e.sort(1)
        uniq, back = np.unique(e, axis=0, return_inverse=True)
        back = back.reshape(-1)
        long = np.linalg.norm(v["pos"][uniq[:, 0]] - v["pos"][uniq[:, 1]], axis=1) > limit
        long &= ~np.isin(v["kind"][uniq[:, 0]], (GLOW, TWINKLE))
        if not long.any():
            break
        base = len(v["pos"])
        new_id = np.full(len(uniq), -1)
        new_id[long] = base + np.arange(long.sum())
        p, q = uniq[long, 0], uniq[long, 1]
        for k in keys:
            mid = v[k][p] if k in ("kind", "phase") else (v[k][p] + v[k][q]) / 2
            if k == "nrm":
                mid = mid / np.maximum(np.linalg.norm(mid, axis=1, keepdims=True), 1e-6)
            v[k] = np.concatenate([v[k], mid.astype(v[k].dtype)])
        n = len(t)
        m = np.stack([new_id[back[:n]], new_id[back[n:2 * n]], new_id[back[2 * n:]]], 1)
        cut = m >= 0
        count = cut.sum(1)
        out = [t[count == 0]]
        for r in range(3):                                      # rotate so the pattern starts at corner r
            tr, mr, cr = np.roll(t, -r, 1), np.roll(m, -r, 1), np.roll(cut, -r, 1)
            one = (count == 1) & cr[:, 0]
            A, B, C, M = tr[one, 0], tr[one, 1], tr[one, 2], mr[one, 0]
            out += [np.stack([A, M, C], 1), np.stack([M, B, C], 1)]
            two = (count == 2) & cr[:, 0] & cr[:, 1]
            A, B, C, M, N = tr[two, 0], tr[two, 1], tr[two, 2], mr[two, 0], mr[two, 1]
            out += [np.stack([M, B, N], 1), np.stack([A, M, N], 1), np.stack([A, N, C], 1)]
        three = count == 3
        A, B, C = t[three].T
        M, N, K = m[three].T
        out += [np.stack(s, 1) for s in ((A, M, K), (M, B, N), (K, N, C), (M, N, K))]
        t = np.concatenate(out)
    return dict(v, tris=t.astype(np.int32), lights=a["lights"])


# ---------------------------------------------------------------- things built to fit the land
def b(x, z, y):
    return (x, -z, y)


def headings(line):
    d = np.gradient(line, axis=0)
    return np.arctan2(-d[:, 1], d[:, 0]), d[:, 2] / np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-6)


def railway(ground):
    line = L.resample(L.spline(L.RAILWAY), 2000)
    length = np.hypot(np.diff(line[:, 0]), np.diff(line[:, 1])).sum()
    parts = []
    ties = L.resample(line, int(length / 0.46))
    yaw, grade = headings(ties)
    sleeper = made([F.box("WoodDark", (0, 0, -0.05), (0.2, 1.3, 0.1), 0.02)])
    for (x, z, y), a in zip(ties, yaw):
        parts.append(put(sleeper, x, y, z, a))
    fine = L.resample(line, int(length / 0.8))
    yaw, _ = headings(fine)
    for side in (-0.4, 0.4):
        rail = [b(x + math.sin(a) * side, z + math.cos(a) * side, y + 0.03) for (x, z, y), a in zip(fine, yaw)]
        parts.append(made([F.tube("Silver", rail, 0.05, segs=5)]))
    # stone arches on the high level, timber trestle on the climb
    for name, size, rows in (("viaduct", 3.0, lambda x, z: x < 21.4 and z < 1.0), ("trestle", 1.5, lambda x, z: x >= 21.4 or z >= 1.0)):
        a = load(name)
        if a is None:
            log("missing", name)
            continue
        n = int(length / size)
        mids = L.resample(line, n * 2)[1::2]
        yaw, grade = headings(L.resample(line, n * 2))
        for (x, z, y), t, g in zip(mids, yaw[1::2], grade[1::2]):
            under = float(ground.at(x, z))
            if rows(x, z) and y - under > 0.75 and x > -8.6:
                parts.append(put(a, x, y - 0.1, z, t, 1.0, g))
    return parts


def bridge(ground):
    line = L.resample(L.spline(L.MOUNTAIN_ROAD), 1500)
    over = [p for p in line if p[2] - ground.at(p[0], p[1]) > 0.28 and -3 < p[1] < 2 and 1 < p[0] < 8]
    x0, x1 = min(p[0] for p in over) - 0.5, max(p[0] for p in over) + 0.5
    span = np.array([p for p in line if x0 <= p[0] <= x1 and -3 < p[1] < 2])
    span = L.resample(span, int((x1 - x0) / 0.3))
    out = []
    for i, (x, z, y) in enumerate(span):
        out.append(F.box(["Plank", "Wood", "WoodLight"][i % 3], b(x, z, y - 0.03 + 0.02 * math.sin(i * 2.1)), (0.26, 2.75, 0.10), 0.02, (0, 0, 0.03 * math.sin(i))))
    for side in (-1.32, 1.32):
        rail = [b(x, z + side, y + 0.52) for x, z, y in span[::3]]
        out += [F.tube("WoodDark", rail, 0.05, segs=6), F.tube("WoodDark", [b(x, z + side, y - 0.14) for x, z, y in span[::3]], 0.13, segs=6)]
        for x, z, y in span[::3]:
            out += [F.box("Wood", b(x, z + side, y + 0.24), (0.13, 0.13, 0.72), 0.02), F.ball("Snow", b(x, z + side, y + 0.62), 0.11, (1, 1, 0.6), 8)]
    for x, z, y in (span[0], span[-1]):
        out.append(F.box("Stone", b(x, z, y - 0.9), (0.7, 3.0, 1.6), 0.12))
    for x, z, y in span[2::4]:
        out += [F.cyl("WoodDark", b(x, z + s, y - 1.1), 0.11, 2.0, 8) for s in (-1.0, 1.0)]
    out += F.icicles(b(x0 + 0.4, span[0][1] + 1.42, span[0][2] - 0.2), b(x1 - 0.4, span[-1][1] + 1.42, span[-1][2] - 0.2), 14, 0.4)
    return [made(out)]


def frozen_falls():
    out = []
    for (tx, tz, ty), (bx, bz, by), wide, count in (((5.0, -4.35, 6.35), (4.75, -3.55, 2.2), 1.05, 40), ((4.3, 1.85, 1.75), (4.35, 2.55, 0.35), 0.95, 26), ((5.9, -8.7, 9.6), (5.7, -7.9, 7.0), 0.75, 22)):
        for i in range(count):
            s = (i + 0.5) / count * 2 - 1 + rng.uniform(-0.04, 0.04)
            r = rng.uniform(0.07, 0.17)
            end = rng.uniform(0.55, 1.0) if i % 3 else 1.0
            top = (tx + s * wide, tz + 0.1 * abs(s), ty - 0.12 * s * s)
            low = (bx + s * wide * 1.12, bz + rng.uniform(-0.12, 0.2), ty + (by - ty) * end)
            mid = ((top[0] + low[0]) / 2, (top[1] * 0.35 + low[1] * 0.65) + 0.08, top[2] * 0.72 + low[2] * 0.28)
            out.append(F.tube(rng.choice(["Ice", "IceWhite", "IceDeep", "Ice"]), [b(top[0], top[1] - 0.35, top[2] + 0.02), b(*top), b(*mid), b(*low)], [r * 0.9, r, r * rng.uniform(0.8, 1.15), r * (0.25 if end < 1 else 1.2)], segs=6))
        for i in range(9):
            s = rng.uniform(-1.15, 1.15)
            out.append(F.ico(rng.choice(["Snow", "IceWhite"]), b(bx + s * wide, bz + rng.uniform(0.0, 0.35), by), rng.uniform(0.14, 0.32), 2, (1.2, 1, 0.75), 0.25))
        for s in (-0.5, 0.5):
            out.append(F.light(b(bx + s * wide, bz + 0.75, by + (ty - by) * 0.35), 34, 0.3, "#79d4ff"))
    return [made(out)]


def chute():
    line = L.resample(L.spline(L.CHUTE), 22)
    yaw, _ = headings(line)
    import bmesh
    parts = []
    for m, inner, outer in (("IceWhite", 0.72, None), ("CandyRed", None, None)):
        bm = bmesh.new()
        rows = []
        for (x, z, y), a in zip(line, yaw):
            sx, sz = math.sin(a), math.cos(a)
            ring = []
            prof = [(-0.86, 0.42), (-0.80, 0.46), (-0.70, 0.40), (-0.55, 0.12), (-0.25, 0.0), (0.25, 0.0), (0.55, 0.12), (0.70, 0.40), (0.80, 0.46), (0.86, 0.42), (0.80, -0.1), (-0.80, -0.1)]
            for s, h in prof:
                ring.append(bm.verts.new(b(x + sx * s, z + sz * s, y + h)))
            rows.append(ring)
        if m == "IceWhite":
            pick = range(2, 7)
        else:
            pick = [0, 1, 7, 8, 9, 10, 11]
        for i in range(len(rows) - 1):
            if m == "CandyRed" and i % 2:
                continue
            for k in pick:
                n = len(rows[0])
                bm.faces.new((rows[i][k], rows[i][(k + 1) % n], rows[i + 1][(k + 1) % n], rows[i + 1][k]))
        if m == "CandyRed":
            parts.append(F.from_bmesh(bm, m, sharp=50))
            bm = bmesh.new()
            rows2 = [[bm.verts.new(b(x + math.sin(a) * s, z + math.cos(a) * s, y + h)) for s, h in prof] for (x, z, y), a in zip(line, yaw)]
            for i in range(1, len(rows2) - 1, 2):
                for k in pick:
                    n = len(prof)
                    bm.faces.new((rows2[i][k], rows2[i][(k + 1) % n], rows2[i + 1][(k + 1) % n], rows2[i + 1][k]))
            parts.append(F.from_bmesh(bm, "White", sharp=50))
        else:
            parts.append(F.from_bmesh(bm, m, sharp=50))
    parts.append(F.light(b(line[8][0], line[8][1] + 0.4, line[8][2] + 1.0), 14, 0.2, "#9fe0ff"))
    return [made(parts)]


def trail_lights(ground):
    """Little striped posts with bulbs strung between them, all the way up the mountain."""
    post = made([F.cyl("White", (0, 0, 0.22), 0.055, 0.5, 8), F.cyl("CandyRed", (0, 0, 0.16), 0.06, 0.09, 8), F.cyl("CandyRed", (0, 0, 0.34), 0.06, 0.09, 8), F.ball("Snow", (0, 0, 0.49), 0.085, (1, 1, 0.7), 8)])
    bulb = {n: made([F.ico(n, (0, 0, 0), 0.062, 1)]) for names in FAIRY.values() for n in names}
    lines = dict(L.all_trail_points(0.05))
    parts, lamps = [], []
    water = L.resample(L.spline(L.RIVER), 60)
    for name, line in lines.items():
        others = [v for k, v in lines.items() if k != name]
        yaw, _ = headings(line)
        for side in (-1.45, 1.45):
            run, since_post, since_lamp, k = 0.0, 9.0, 9.0, 0
            last = None
            edge = np.stack([line[:, 0] + np.sin(yaw) * side, line[:, 1] + np.cos(yaw) * side, line[:, 2]], 1)
            for i, (x, z, y) in enumerate(edge):
                if last is not None:
                    step = math.hypot(x - last[0], z - last[1])
                    run += step
                    since_post += step
                    since_lamp += step
                last = (x, z)
                if any(np.hypot(o[::4, 0] - x, o[::4, 1] - z).min() < 1.38 for o in others):
                    continue
                if name == "mountain" and np.hypot(water[:, 0] - x, water[:, 1] - z).min() < 1.9 and z > -4:
                    continue
                if name == "ice" and not (L.ellipse(x, z, *L.LAKE) < 0.93 or z > 0):
                    continue
                base = max(float(ground.at(x, z)), L.ICE_LEVEL)
                if abs(base - y) > 0.9:
                    continue
                if since_post >= 1.75:
                    parts.append(put(post, x, base - 0.03, z, rng.uniform(0, 3)))
                    since_post = 0.0
                if run >= 0.29:
                    run = 0.0
                    sag = 0.13 * math.sin(math.pi * min(1.0, since_post / 1.75))
                    names = FAIRY[name]
                    parts.append(put(bulb[names[k % len(names)]], x, base + 0.42 - sag, z, 0, rng.uniform(0.9, 1.15)))
                    k += 1
                if since_lamp >= 1.55:
                    since_lamp = 0.0
                    names = FAIRY[name]
                    c = F.rgb(names[k % len(names)])
                    lamps.append((x, base + 0.42, z, 5.5, 0.10, *c))
    out = merge(parts)
    out["lights"] = np.array(lamps, np.float32)
    return [out]


def mountain_sign(ground):
    """Big wonky letters on the left-hand mountain."""
    out = []
    for i, ch in enumerate("HO HO HO"):
        if ch == " ":
            continue
        x, z = L.sign_letter(i)
        y = float(ground.at(x, z))
        out += [F.text("White", ch, b(x, z, y + 0.75 + 0.1 * math.sin(i * 1.7)), 2.0, 0.28, (math.pi / 2 - 0.12, 0.06 * math.sin(i * 3.1), 0)),
                F.box("WoodDark", b(x - 0.35, z - 0.35, y + 0.3), (0.09, 0.09, 1.4), 0.0, (0.35, 0, 0)), F.box("WoodDark", b(x + 0.35, z - 0.35, y + 0.3), (0.09, 0.09, 1.4), 0.0, (0.35, 0, 0))]
        if i % 3 == 0:
            out.append(F.light(b(x + 0.8, z + 1.5, y + 0.5), 46, 0.2, "#ffd9a0"))
    return [made(out)]


def ski_lift(ground):
    pts = []
    for p in L.PROPS:
        if p["name"] in ("lift_station", "lift_pylon"):
            y = p["y"] if p["y"] is not None else float(ground.at(p["x"], p["z"]))
            pts.append((p["z"], p["x"], y + (2.6 if p["name"] == "lift_station" else 4.0) * p["scale"], p))
    pts.sort(key=lambda q: -q[0])
    way = [(x, z, y) for z, x, y, _ in pts]
    out = [F.tube("Iron", [b(x + s * 0.72, z, y) for x, z, y in way], 0.035, segs=4) for s in (-1, 1)]
    return [made(out)], way


# ---------------------------------------------------------------- the forest
def forest(ground, sizes):
    """Trees, rocks and bushes: never on the trail, never in front of a tile."""
    sight = np.concatenate([L.sight_points(), L.landmark_points(ground)])
    clear = [(line[::3], 1.55) for _, line in L.all_trail_points(0.3)] + [(L.resample(L.spline(L.RAILWAY), 200), 0.95), (L.resample(L.spline(L.RIVER), 60), 1.0), (L.resample(L.spline(L.CHUTE), 20), 1.1)]
    blocks = []
    for p in L.PROPS:
        w, d, _ = L.SIZES.get(p["name"], (0.7, 0.7, 1.0))
        blocks.append((p["x"], p["z"], max(w, d) * 0.5 * p["scale"] * (0.8 if w > 3 else 1.0)))
    blocks += [(x, z, r * 1.15) for x, z, r, _ in L.SPOTS.values()]
    blocks += [(*L.sign_letter(i), 0.9) for i in range(8)] + [(-3.0, -11.3, 1.7), (-1.8, -9.7, 0.8)]     # the winners' party needs room
    gy, gx = np.gradient(ground.y, ground.xs[1] - ground.xs[0])
    steep = np.hypot(gx, gy)
    out = {}
    taken = []

    def free(x, z, r, gap=0.55):
        if L.ellipse(x, z, *L.LAKE) < 1.10:
            return False
        for line, keep in clear:
            if np.hypot(line[:, 0] - x, line[:, 1] - z).min() < keep + r * 0.8:
                return False
        if any(math.hypot(bx - x, bz - z) < br + r * 0.75 for bx, bz, br in blocks):
            return False
        return all(math.hypot(tx - x, tz - z) > (tr + r) * gap for tx, tz, tr in taken)

    def slope_at(x, z):
        i = int((x - ground.xs[0]) / (ground.xs[1] - ground.xs[0]))
        j = int((z - ground.zs[0]) / (ground.zs[1] - ground.zs[0]))
        return steep[min(max(i, 0), len(ground.xs) - 1), min(max(j, 0), len(ground.zs) - 1)]

    def add(name, v, x, z, scale, sink=0.05):
        out.setdefault((name, v), []).append((x, float(ground.at(x, z)) - sink, z, rng.uniform(0, math.tau), scale))
        w, _, _ = sizes[(name, v)]
        taken.append((x, z, w * scale / 2))

    pines = [k for k in sizes if k[0] == "pine"]
    tries = 0
    while pines and sum(len(out.get(k, [])) for k in pines) < 430 and tries < 9000:
        tries += 1
        a, r = rng.uniform(0, math.tau), 30.0 * math.sqrt(rng.random())
        x, z = L.CENTRE[0] + r * math.cos(a), L.CENTRE[1] + r * math.sin(a)
        y = float(ground.at(x, z))
        want = 1.0 if z < -12.5 or z > 12.4 or abs(x) > 20.5 else 0.5
        if -19 < x < -2.5 and -12 < z < -6.5:
            want = 0.12                                         # leave room for the sweets
        if (-23 < x < -3 and 3 < z < 9) or (-3 < x < 19 and 2 < z < 9):
            want = 0.10                                         # and for the village
        if L.ellipse(x, z, *L.CRAG[:4]) < 1.7:
            want = 0.06
        want *= 0.55 + 0.9 * max(0.0, float(L.perlin(np.array([x * 0.17 + 7]), np.array([z * 0.17]))[0]) + 0.4)
        if rng.random() > want or slope_at(x, z) > 1.15 or y < -0.6:
            continue
        for v, scale in ((rng.choice([2, 3, 4, 4]), rng.uniform(0.85, 1.25)), (rng.choice([1, 2]), rng.uniform(0.8, 1.0)), (0, rng.uniform(0.7, 0.95))):
            w, d, h = sizes[("pine", v)]
            if free(x, z, w * scale / 2) and not L.hides(sight, x, z, y, w * scale, w * scale, h * scale, True).any():
                add("pine", v, x, z, scale, 0.05 + 0.5 * scale * min(slope_at(x, z), 1.2))    # bury the uphill side, so no roots float
                break
    for name, count, slopes, size in (("rock", 90, (0.55, 3.0), (0.6, 1.3)), ("bush", 46, (0.0, 0.5), (0.7, 1.1)), ("bare_tree", 22, (0.0, 0.7), (0.8, 1.1)), ("stump", 14, (0.0, 0.5), (0.8, 1.1))):
        kinds = [k for k in sizes if k[0] == name]
        have, tries = 0, 0
        while kinds and have < count and tries < 4000:
            tries += 1
            x, z = rng.uniform(-27, 27), rng.uniform(-22, 15.5)
            if not slopes[0] <= slope_at(x, z) <= slopes[1]:
                continue
            v = rng.choice(kinds)[1]
            scale = rng.uniform(*size)
            w, d, h = sizes[(name, v)]
            y = float(ground.at(x, z))
            if y > -0.2 and free(x, z, w * scale / 2, 0.8) and not L.hides(sight, x, z, y, w * scale, w * scale, h * scale).any():
                add(name, v, x, z, scale, 0.1 if name == "rock" else 0.04)
                have += 1
    return out


# ---------------------------------------------------------------- assembly
def assemble():
    F.clear()
    ground = L.Ground(0.2)
    log("ground", ground.y.shape)
    parts, missing = [], set()
    for p in L.PROPS:
        a = load(p["name"], p["v"])
        if a is None:
            missing.add(f"{p['name']}:{p['v']}")
            continue
        y = p["y"] if p["y"] is not None else float(ground.at(p["x"], p["z"]))
        parts.append(put(a, p["x"], y - 0.03, p["z"], math.radians(p["yaw"]), p["scale"]))
    log("props", len(parts), "missing", sorted(missing))
    parts += railway(ground) + bridge(ground) + frozen_falls() + chute() + mountain_sign(ground)
    if load("lift_pylon") is not None:
        lift, way = ski_lift(ground)
        parts += lift
    else:
        way = []
    parts += trail_lights(ground)
    sizes = {}
    for key in SCATTER:
        a = load(*key)
        if a is not None:
            s = a["pos"].max(0) - a["pos"].min(0)
            sizes[key] = (float(max(s[0], s[2])) * 0.9, float(s[2]), float(s[1]))
    trees = forest(ground, sizes)
    log("forest", {f"{k[0]}{k[1]}": len(v) for k, v in trees.items()}, "triangles", sum(len(load(*k)["tris"]) * len(v) for k, v in trees.items()))
    return ground, parts, trees, way


# ---------------------------------------------------------------- the Blender scene, for previews and for baking
def to_blender(name, a, material=None, soft=True):
    me = bpy.data.meshes.new(name)
    n, t = len(a["pos"]), len(a["tris"])
    me.vertices.add(n)
    co = np.stack([a["pos"][:, 0], -a["pos"][:, 2], a["pos"][:, 1]], 1).astype(np.float32)
    me.vertices.foreach_set("co", co.ravel())
    me.loops.add(t * 3)
    me.loops.foreach_set("vertex_index", a["tris"].ravel())
    me.polygons.add(t)
    me.polygons.foreach_set("loop_start", np.arange(0, t * 3, 3, dtype=np.int32))
    me.update(calc_edges=True)
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    col.data.foreach_set("color", np.concatenate([a["col"], np.ones((n, 1), np.float32)], 1).astype(np.float32).ravel())
    if "nrm" in a and soft:
        me.normals_split_custom_set_from_vertices(np.stack([a["nrm"][:, 0], -a["nrm"][:, 2], a["nrm"][:, 1]], 1))
    if material:
        me.materials.append(material)
    else:
        kinds = ["Matte", "Satin", "Shiny", "Glow", "Glow", "Tint"]
        for k in kinds:
            me.materials.append(F.material(k))
        me.polygons.foreach_set("material_index", a["kind"][a["tris"][:, 0]].astype(np.int32))
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def ground_mesh(ground, colour, with_ice):
    """The terrain as arrays. With ice, frozen water is part of the surface (used for light baking)."""
    y = ground.y
    if with_ice:
        y = np.maximum(y, ice_height(ground))
    n = len(ground.xs)
    pos = np.stack([ground.x, y, ground.z], -1).reshape(-1, 3).astype(np.float32)
    i, j = np.meshgrid(np.arange(n - 1), np.arange(n - 1), indexing="ij")
    k = (i * n + j).ravel()
    quads = np.stack([k, k + 1, k + n + 1, k + n], 1)
    r = np.hypot(pos[:, 0] - L.CENTRE[0], pos[:, 2] - L.CENTRE[1])
    quads = quads[(r[quads] < L.RADIUS).all(1)]
    tris = np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]])
    step = colour.shape[0] / n
    pick = np.minimum((np.arange(n) * step).astype(int), colour.shape[0] - 1)
    col = colour[np.ix_(pick, pick)].reshape(-1, 3).astype(np.float32)
    return dict(pos=pos, tris=tris.astype(np.int32), col=col, kind=np.zeros(len(pos), np.uint8))


def ice_height(ground):
    out = np.full(ground.y.shape, -9.0)
    out[L.ellipse(ground.x, ground.z, *L.LAKE) < 1.12] = L.ICE_LEVEL
    d, high = L.near(L.resample(L.spline(L.RIVER), 120), ground.x, ground.z)
    return np.maximum(out, np.where(d < 1.5, high - 0.16, -9.0))


def scene_from(ground, colour, parts, trees, lamp_scale=1.0, bake=False):
    static = merge(parts)
    static = refine(static)
    log("static", len(static["tris"]), "triangles", len(static["pos"]), "vertices", len(static["lights"]), "lights")
    objects = {}
    flat = None
    if bake:
        flat = bpy.data.materials.new("BakeDiffuse")
        flat.use_nodes = True
        nt = flat.node_tree
        vc = nt.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "Col"
        bs = nt.nodes["Principled BSDF"]
        bs.inputs["Roughness"].default_value = 1.0
        bs.inputs["Specular IOR Level"].default_value = 0.0
        nt.links.new(vc.outputs["Color"], bs.inputs["Base Color"])
    objects["static"] = to_blender("static", static, flat)
    objects["ground"] = to_blender("ground", ground_mesh(ground, colour, True), flat, soft=False)
    objects["ground"].data.shade_smooth()
    for key, spots in trees.items():
        proto = to_blender(f"{key[0]}{key[1]}", load(*key), flat)
        for x, y, z, yaw, s in spots:
            o = bpy.data.objects.new(proto.name, proto.data)
            o.location, o.rotation_euler, o.scale = b(x, z, y), (0, 0, yaw), (s, s, s)
            bpy.context.scene.collection.objects.link(o)
        bpy.data.objects.remove(proto)
    lamps = []
    for x, y, z, e, r, cr, cg, cb in static["lights"]:
        o = F.light(b(x, z, y), float(e) * lamp_scale, float(max(r, 0.05)))
        o.data.color = (cr, cg, cb)
        lamps.append(o)
    objects["lamps"] = lamps
    return objects, static


def camera(spec):
    """main, globe, or x,y,z,tx,ty,tz,fov in Godot's coordinates."""
    from mathutils import Vector
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    if spec == "main":
        x, y, z = L.EYE
        p = math.radians(L.PITCH)
        t = (x, y - math.sin(p) * 10, z - math.cos(p) * 10)
        eye, fov = L.EYE, L.FOV
    else:
        v = [float(k) for k in spec.split(",")]
        eye, t, fov = v[:3], v[3:6], v[6]
    cam.location = b(eye[0], eye[2], eye[1])
    cam.rotation_euler = (Vector(b(t[0], t[2], t[1])) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.sensor_fit = "VERTICAL"
    cam.data.angle = math.radians(fov)
    cam.data.clip_end = 400


def preview(path, spec="main", samples=40, res=(1280, 720)):
    ground, parts, trees, _ = assemble()
    colour, _, _ = G.stored(1024) or G.ground_maps(ground, 1024)
    log("painted")
    F.dusk(bpy.context.scene, ground=False)
    bpy.data.worlds["dusk"].node_tree.nodes["Background"].inputs[1].default_value = 0.42
    scene_from(ground, colour, parts, trees)
    camera(spec)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    F.use_gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.denoiser = samples, True, "OPENIMAGEDENOISE"
    sc.cycles.max_bounces = 3
    sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = "AgX", "AgX - Punchy", 0.6
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = os.path.abspath(path)
    log("rendering")
    import fcntl
    import tempfile
    with open(os.path.join(tempfile.gettempdir(), "festive_render.lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        log("got the graphics card")
        bpy.ops.render.render(write_still=True)
    log("RENDERED", path)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if args and args[0] == "preview":
        preview(args[1], *(args[2:3] or ["main"]))
    elif args and args[0] == "bake":
        import bake_world
        bake_world.main()
