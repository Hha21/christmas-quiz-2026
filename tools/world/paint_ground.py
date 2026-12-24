"""Colours and fine surface detail for the ground: snow, rock, cobbles, biscuit road, red carpet, footprints.

All inputs and outputs are numpy arrays over a square grid covering the island.
Run on its own (python3 tools/world/paint_ground.py) it stores the maps for build_world.py.
"""
import math
import os

import numpy as np

import layout as L


def srgb(code):
    c = np.array([int(code[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def mix(a, b, t):
    t = t[..., None]
    return a * (1 - t) + b * t


def cells(x, z, size, jitter=0.8, seed=3):
    """Cobblestones: distance to the gap between stones (0 at the gap) and a random number per stone."""
    u, v = x / size, z / size
    iu, iv = np.floor(u).astype(int), np.floor(v).astype(int)
    r = np.random.RandomState(seed)
    jx, jz, tone = r.rand(256, 256), r.rand(256, 256), r.rand(256, 256)
    d1 = np.full(x.shape, 9.0)
    d2 = np.full(x.shape, 9.0)
    who = np.zeros(x.shape)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            p, q = (iu + a) & 255, (iv + b) & 255
            d = np.hypot(iu + a + 0.5 + (jx[p, q] - 0.5) * jitter - u, iv + b + 0.5 + (jz[p, q] - 0.5) * jitter - v)
            first = d < d1
            d2 = np.where(first, d1, np.minimum(d2, d))
            who = np.where(first, tone[p, q], who)
            d1 = np.where(first, d, d1)
    return d2 - d1, who


def upsample(a, n):
    """Smoothly enlarge a square grid to n x n samples."""
    m = a.shape[0]
    t = np.linspace(0, m - 1, n)
    i = np.clip(t.astype(int), 0, m - 2)
    f = t - i
    f = f * f * (3 - 2 * f) * 0.35 + f * 0.65
    rows = a[i] * (1 - f)[:, None] + a[i + 1] * f[:, None]
    return rows[:, i] * (1 - f)[None] + rows[:, i + 1] * f[None]


def blur(a, passes=1):
    for _ in range(passes):
        p = np.pad(a, 1, mode="edge")
        a = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] + 4 * a) / 8
    return a


def stamp_prints(height, tone, xs, zs, path, stride=0.42, size=0.1, spread=0.13, depth=0.05):
    """Press a line of footprints into the snow."""
    step = xs[1] - xs[0]
    pts = L.resample(L.spline([(x, z, 0) for x, z in path]), int(sum(math.dist(a, b) for a, b in zip(path, path[1:])) / stride))
    for k in range(len(pts) - 1):
        dx, dz = pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1]
        n = math.hypot(dx, dz) or 1
        side = spread if k % 2 else -spread
        px, pz = pts[k][0] - dz / n * side, pts[k][1] + dx / n * side
        i0, i1 = np.searchsorted(xs, [px - size * 2.5, px + size * 2.5])
        j0, j1 = np.searchsorted(zs, [pz - size * 2.5, pz + size * 2.5])
        if i0 == i1 or j0 == j1 or i1 >= len(xs) or j1 >= len(zs):
            continue
        gx, gz = np.meshgrid(xs[i0:i1] - px, zs[j0:j1] - pz, indexing="ij")
        along, across = (gx * dx + gz * dz) / n, (-gx * dz + gz * dx) / n
        d = np.sqrt((along / 1.5) ** 2 + across ** 2) / size
        height[i0:i1, j0:j1] += depth * (-np.exp(-d ** 4) + 0.35 * np.exp(-((d - 1.35) / 0.35) ** 2))
        tone[i0:i1, j0:j1] = np.maximum(tone[i0:i1, j0:j1], np.exp(-d ** 4) * 0.55)
    return step


def ground_maps(ground, size=2048):
    """Albedo (linear), world-space normal and a snow mask, each size x size, indexed [x, z]."""
    lo_x, hi_x, lo_z, hi_z = ground.xs[0], ground.xs[-1], ground.zs[0], ground.zs[-1]
    xs, zs = np.linspace(lo_x, hi_x, size), np.linspace(lo_z, hi_z, size)
    x, z = np.meshgrid(xs.astype(np.float32), zs.astype(np.float32), indexing="ij")
    macro = upsample(blur(ground.y, 1), size).astype(np.float32)
    step = xs[1] - xs[0]
    gx, gz = np.gradient(macro, step, step)
    slope = np.degrees(np.arctan(np.hypot(gx, gz)))

    def dist(line):
        return upsample(L.near(line, ground.x, ground.z)[0], size).astype(np.float32)

    trail = {name: dist(pts) for name, pts in L.all_trail_points()}
    rail = dist(L.resample(L.spline(L.RAILWAY), 300))
    n1 = L.fbm(x * 0.9, z * 0.9, 3)
    n2 = L.fbm(x * 3.1 + 40, z * 3.1, 3)
    n3 = L.perlin(x * 11, z * 11)
    detail = 0.018 * n2 + 0.006 * n3
    prints = np.zeros_like(x)

    # snow, a little bluer in the hollows
    snow = np.ones(x.shape + (3,)) * srgb("#e9f0ff")
    snow = mix(snow, srgb("#c3d3f2"), np.clip(0.30 + 0.55 * n1, 0, 1) * 0.55)
    snow *= (1 + 0.05 * n2)[..., None]
    colour = snow

    # rock on the cliffs, in crooked layers, with snow lying on the ledges
    layer = macro * 2.3 + 0.9 * n1 + 0.25 * n2
    band = 0.5 + 0.5 * np.sin(layer * math.tau * 0.55)
    rock = mix(np.ones_like(colour) * srgb("#474d66"), srgb("#7a8199"), np.clip(band * 0.75 + 0.35 * n2, 0, 1))
    crag = 1 - L.smooth(1.15, 1.8, L.ellipse(x, z, *L.CRAG[:4]))
    plum = mix(np.ones_like(colour) * srgb("#3f2d4e"), srgb("#75577f"), np.clip(band * 0.7 + 0.4 * n2, 0, 1))
    rock = mix(rock, plum, crag)
    ledge = L.smooth(0.72, 0.95, 0.5 + 0.5 * np.sin(layer * math.tau * 1.1 + 1.0)) * L.smooth(74, 52, slope)
    bare = L.smooth(44, 56, slope + 7 * n2 + 3 * n1) * (1 - ledge)
    detail = detail + 0.07 * bare * (band - 0.5) + 0.05 * bare * n2
    colour = mix(colour, rock, bare)

    # cobbled village streets and market
    gap, tone = cells(x, z, 0.34)
    stone = mix(np.ones_like(colour) * srgb("#8d8592"), srgb("#b8aaa4"), tone)
    stone = mix(stone, srgb("#dfe7f7"), L.smooth(0.16, 0.04, gap) * 0.85)
    town = np.zeros_like(x)
    for cx, cz, r in ((-20, 8.8, 2.6), (-15.5, 9.2, 3.4), (-10.5, 9.2, 3.2), (-5.6, 7.6, 3.4), (-12.5, 5.6, 3.0), (-18.5, 5.7, 2.4), (0.5, 4.6, 2.6), (7.5, 4.6, 2.6), (12.4, 5.2, 2.4), (16.8, 4.9, 2.6)):
        town = np.maximum(town, 1 - L.smooth(r * 0.55, r * 1.05, np.hypot(x - cx, (z - cz) * 1.25) + 0.7 * n1))
    street = np.maximum(town * 0.85, 1 - L.smooth(1.0, 1.35, np.minimum(trail["start"], trail["market"]) + 0.12 * n2))
    drifted = L.smooth(0.15, 0.55, n1 + 0.45 * n2)
    street = street * (1 - 0.72 * drifted) * L.smooth(30, 18, slope)
    colour = mix(colour, stone, street)
    detail = detail + 0.045 * street * L.smooth(0.0, 0.3, gap)

    # the mountain road: trodden snow, then biscuit through Sweet-Tooth Wood
    road = 1 - L.smooth(0.95, 1.4, np.minimum.reduce([trail["mountain"], trail["scenic"], trail["pass"]]) + 0.15 * n2)
    sweet = L.smooth(-15.5, -13.0, x) * L.smooth(-1.0, -4.0, x) * L.smooth(-4.0, -4.8, z) * L.smooth(-9.0, -7.6, z)
    trodden = np.ones_like(colour) * srgb("#aebbd9") * (1 + 0.10 * n2 + 0.05 * n3)[..., None]
    gap2, tone2 = cells(x, z, 0.62, 0.35, 9)
    biscuit = mix(np.ones_like(colour) * srgb("#b9743c"), srgb("#d69a58"), tone2)
    biscuit = mix(biscuit, srgb("#fff3ea"), L.smooth(0.14, 0.05, gap2))
    gloom = np.clip(crag + (1 - L.smooth(2.0, 5.5, np.hypot(x + 17.0, z + 2.0))), 0, 1)
    trodden = mix(trodden, srgb("#8d7fb0"), gloom * 0.6)
    colour = mix(colour, mix(trodden, biscuit, sweet), road * (0.85 - 0.25 * L.smooth(0.2, 0.7, n1) * (1 - sweet)))
    detail = detail + road * (0.02 * n2 + 0.03 * sweet * L.smooth(0.0, 0.2, gap2))

    # a red carpet up to Santa's door
    carpet = 1 - L.smooth(0.98, 1.06, trail["summit"])
    trim = L.smooth(0.80, 0.84, trail["summit"]) * (1 - L.smooth(0.92, 0.96, trail["summit"]))
    red = mix(np.ones_like(colour) * srgb("#b3152a"), srgb("#d6303f"), np.clip(0.5 + 0.6 * n3, 0, 1))
    colour = mix(colour, mix(red, srgb("#f2b733"), trim), carpet * L.smooth(6.0, 8.0, macro))
    detail = np.where(carpet > 0.5, 0.004 * n3, detail)

    # railway ballast
    bed = (1 - L.smooth(0.62, 0.85, rail + 0.10 * n2)) * L.smooth(46, 30, slope)
    gap3, tone3 = cells(x, z, 0.13, 0.9, 21)
    colour = mix(colour, mix(np.ones_like(colour) * srgb("#5c5f70"), srgb("#9aa0b4"), tone3), bed * (1 - 0.6 * drifted))
    detail = detail + 0.03 * bed * L.smooth(0, 0.3, gap3)

    # tracks in the fresh snow
    for path in ([(-22, 12.3), (-14, 12.7), (-6, 12.4), (-1, 13.2)], [(13.5, 8.3), (12.2, 7.9), (10.9, 7.8)], [(-9.8, 6.0), (-7.6, 5.7), (-7.3, 4.2)],
                 [(-15.8, -7.4), (-14.2, -7.9), (-12.4, -7.3)], [(5.2, -13.0), (8.2, -13.0), (9.8, -12.4), (11.4, -13.8)], [(18.6, -5.4), (20.8, -4.2), (22.4, -4.0)],
                 [(-14.0, 5.7), (-12.7, 5.4), (-10.0, 5.8)], [(16.6, 7.0), (17.5, 6.6), (17.0, 6.4)], [(-3.2, 3.4), (-1.5, 4.9), (0.6, 4.5)]):
        stamp_prints(detail, prints, xs, zs, path)
    for path in ([(15.0, -13.2), (17.4, -12.0), (19.6, -11.2)], [(17.4, -12.0), (18.0, -14.6), (16.2, -17.0)]):
        stamp_prints(detail, prints, xs, zs, path, 0.85, 0.24, 0.24, 0.10)
    for phase in (0.0, 1.6, 3.1):                              # skiers weave down the right-hand slope
        weave = 14.6 + phase * 0.8 + 0.9 * np.sin((z + 22) * 1.1 + phase)
        for rut in (-0.07, 0.07):
            groove = np.exp(-(((x - weave) + rut) / 0.028) ** 2) * L.smooth(-21.5, -20.5, z) * L.smooth(-13.6, -14.8, z)
            detail = detail - 0.035 * groove
            prints = np.maximum(prints, groove * 0.4)
    colour = mix(colour, srgb("#9fb4e0"), np.clip(prints, 0, 1))

    full = macro + detail
    gx, gz = np.gradient(full, step, step)
    normal = np.stack([-gx, np.ones_like(gx), -gz], -1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    sparkle = np.clip(1 - bare - street - road * 0.6 - carpet - bed, 0, 1)
    return np.clip(colour, 0, 1), normal, sparkle


STORE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".shots", "world", "ground_maps.npz")


def stored(size):
    """The maps painted earlier, thinned out to the size asked for. None if they are missing or too small."""
    if not os.path.exists(STORE) or os.path.getmtime(STORE) < os.path.getmtime(L.__file__):
        return None
    with np.load(STORE) as f:
        have = f["colour"].shape[0]
        if have < size:
            return None
        return tuple(f[k][::have // size, ::have // size] for k in ("colour", "normal", "sparkle"))


if __name__ == "__main__":
    maps = ground_maps(L.Ground(0.2), 2048)
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    np.savez(STORE, colour=maps[0].astype(np.float32), normal=maps[1].astype(np.float32), sparkle=maps[2].astype(np.float32))
    print("PAINTED", maps[0].shape)
