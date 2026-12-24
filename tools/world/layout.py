"""The map of the island: trail, railway, water, terrain and every building.

Everything else reads this file: generate_board.py turns it into data/board.json,
build_world.py models and lights it, and plan.py checks that nothing hides a tile.

Coordinates are Godot's: x to the right, z towards the camera, y up.
"""
import math

import numpy as np

RADIUS = 31.5            # the island is a disc that fits inside the snow globe
CENTRE = (0.0, -1.0)
ICE_LEVEL = 0.30

# The main camera. The game uses the same numbers (see scripts/camera_director.gd).
EYE, PITCH, FOV = (0.0, 27.0, 41.0), 28.3, 38.7

# ---------------------------------------------------------------- the trail
# Control points (x, z, height). Each section is cut into equal steps.
START_ROAD = [(-20.0, 10.3, 0.6), (-16.0, 10.8, 0.6), (-11.0, 10.3, 0.6), (-6.4, 10.5, 0.6), (-3.4, 9.8, 0.6)]
MARKET_ROAD = [(-3.4, 9.8, 0.6), (-2.3, 7.6, 0.65), (0.6, 5.8, 0.7), (5.4, 5.4, 0.7), (10.4, 5.6, 0.7), (13.9, 6.8, 0.65), (15.8, 8.7, 0.6)]
ICE_ROAD = [(-3.4, 9.8, 0.6), (-0.4, 10.7, 0.34), (3.6, 10.3, 0.34), (7.6, 10.5, 0.34), (11.8, 10.0, 0.34), (15.8, 8.7, 0.6)]
MOUNTAIN_ROAD = [(15.8, 8.7, 0.6), (18.7, 7.6, 0.9), (20.5, 5.3, 1.7), (20.0, 2.8, 2.6), (17.3, 1.0, 3.3), (13.5, 0.5, 3.5),
                 (9.0, 0.8, 3.5), (4.4, 0.4, 3.5), (0.0, 0.7, 3.5), (-4.5, 0.4, 3.6), (-9.0, 0.8, 3.7), (-13.0, 0.4, 4.0),
                 (-16.3, -0.9, 4.6), (-17.7, -3.2, 5.4), (-16.3, -5.4, 6.2), (-12.5, -6.2, 6.6), (-8.0, -5.8, 6.7),
                 (-4.0, -6.2, 6.7), (0.0, -5.9, 6.7), (4.2, -6.1, 6.7), (8.4, -6.3, 6.8)]
SCENIC_ROAD = [(8.4, -6.3, 6.8), (12.4, -6.7, 7.1), (15.8, -7.8, 7.9), (16.6, -10.0, 8.9), (14.0, -11.8, 9.7), (10.2, -12.2, 10.0)]
PASS_ROAD = [(8.4, -6.3, 6.8), (7.4, -8.1, 7.8), (9.6, -9.8, 9.0), (10.2, -12.2, 10.0)]
SUMMIT_ROAD = [(10.2, -12.2, 10.0), (6.8, -12.0, 10.0), (3.2, -11.3, 10.0), (0.0, -10.8, 10.0)]
SECTIONS = {"start": (START_ROAD, 6), "market": (MARKET_ROAD, 8), "ice": (ICE_ROAD, 6), "mountain": (MOUNTAIN_ROAD, 27),
            "scenic": (SCENIC_ROAD, 6), "pass": (PASS_ROAD, 3), "summit": (SUMMIT_ROAD, 4)}

# ---------------------------------------------------------------- the railway. It hides inside the mountain between its two tunnel mouths
RAILWAY = [(-27.4, 3.2, 0.8), (-26.9, 8.0, 0.6), (-23.8, 12.6, 0.55), (-17.0, 14.0, 0.5), (-8.0, 14.2, 0.5), (2.0, 14.6, 0.5),
           (12.0, 14.3, 0.55), (19.0, 13.6, 0.7), (23.8, 10.9, 1.3), (25.2, 6.0, 2.8), (23.9, 1.2, 4.4), (19.8, -1.9, 5.3),
           (13.0, -2.4, 5.5), (4.4, -2.4, 5.5), (-4.0, -2.3, 5.5), (-9.4, -2.5, 5.5)]

# ---------------------------------------------------------------- water
LAKE = (5.8, 9.75, 8.9, 2.85)                                  # centre x, z and radii
RIVER = [(5.9, -8.6, 7.6), (5.4, -6.1, 6.35), (5.0, -4.4, 6.2), (4.7, -3.5, 3.0), (4.5, -2.2, 2.1), (4.4, 0.4, 1.8), (4.3, 1.9, 1.6),
         (4.35, 2.7, 0.5), (4.6, 5.4, 0.42), (5.0, 7.6, 0.3)]

# ---------------------------------------------------------------- the lie of the land
# Edges of the three terraces: (x, z) of the cliff line, and how gently it slopes.
CLIFFS = [
    (2.9, [(-32, 2.0), (-20, 2.6), (-14, 2.0), (-8, 2.0), (0, 1.95), (6, 1.95), (12, 2.0), (15, 2.6), (17.5, 3.4), (22, 2.2), (26, 0.5), (32, 0)],
     [(-32, 1.6), (-14, 0.55), (12, 0.55), (18, 1.3), (32, 2.6)]),
    (3.2, [(-32, -2), (-19, -3.4), (-15, -4.0), (-12, -4.4), (-8, -4.3), (4, -4.4), (7.4, -4.6), (8.4, -5.0), (13.6, -5.1), (15, -4.8), (19, -4.0), (25, -4.2), (32, -5)],
     [(-32, 2.0), (-14, 0.6), (14, 0.5), (19, 0.9), (32, 2.0)]),
    (3.3, [(-32, -8), (-19, -10.4), (-16, -11.6), (-4.5, -11.9), (-2.6, -9.2), (5, -9.0), (12, -9.3), (18, -9.4), (24, -9.8), (32, -9)],
     [(-32, 2.0), (-16, 0.8), (-4, 0.7), (6, 0.7), (12, 1.6), (18, 1.6), (32, 2.0)]),
]
# x, z, height above the plateau, width in x, width in z
PEAKS = [(-23.5, -19.5, 8.5, 6.0, 6.0), (-16.0, -23.0, 4.0, 4.5, 4.0), (14.5, -21.5, 4.4, 4.5, 4.5), (22.5, -18.5, 8.8, 5.5, 6.0), (27.5, -11.0, 4.5, 3.0, 6.0), (-28.0, -11.0, 4.0, 3.0, 5.0)]
CRAG = (-23.4, -2.4, 3.5, 2.9, 8.2)                            # the villain's rock: centre x, z, radii, height
OUTCROP = (-11.3, -3.3, 1.9, 1.3, 7.7)                         # the rock the railway tunnels into

# ---------------------------------------------------------------- buildings and props: name, variant, x, z, turn (degrees), scale
# "flat" is the radius of level ground made for it. A height is only given for things that don't stand on the ground.
P = lambda name, v, x, z, yaw=0, scale=1.0, flat=0.0, y=None: dict(name=name, v=v, x=x, z=z, yaw=yaw, scale=scale, flat=flat, y=y)
PROPS = [
    # the village
    P("start_arch", 0, -20.1, 9.0, 4), P("house", 0, -22.6, 7.2, 14, flat=1.6), P("house", 1, -19.4, 7.2, 6, flat=1.5),
    P("inn", 0, -15.5, 7.1, 0, flat=2.6), P("shop", 0, -11.6, 7.2, -2, flat=1.8), P("shop", 1, -8.6, 7.1, -5, flat=1.8),
    P("house", 2, -21.3, 4.3, 10, flat=1.7), P("house", 3, -17.9, 4.1, 5, flat=1.5), P("house", 5, -14.8, 4.0, 0, flat=1.6),
    P("shop", 2, -11.5, 4.0, -3, flat=1.8), P("house", 4, -8.4, 3.8, -4, flat=1.6), P("church", 0, -24.9, 4.0, 16, 0.95, flat=2.6),
    P("great_tree", 0, -5.1, 5.3, 0, 0.82, flat=2.4), P("fountain", 0, -5.9, 8.3, 0, 0.8), P("signpost", 0, -4.5, 8.35, 10),
    P("lamp_post", 0, -21.0, 8.75), P("lamp_post", 0, -13.2, 8.85), P("lamp_post", 0, -7.3, 8.75), P("phone_box", 0, -17.9, 8.75, 4),
    P("pillar_box", 0, -12.7, 8.9, -6), P("gift_pile", 0, -8.3, 8.95, 0, 0.8), P("handcart", 0, -10.2, 8.85, 20, 0.8), P("bench", 0, -14.9, 8.95),
    P("snowman", 0, -23.4, 9.3, 20), P("lamp_post", 0, -17.0, 12.5), P("lamp_post", 0, -9.0, 12.5), P("bench", 0, -12.6, 12.5),
    P("log_pile", 0, -19.3, 5.4, 0, 0.7), P("sledge", 0, -21.2, 8.9, 60, 0.8),
    # the market and the lake
    P("stall", 0, -1.4, 3.25, 6, flat=1.4), P("stall", 1, 1.5, 3.1, 0, flat=1.4), P("stall", 2, 7.4, 3.1, 0, flat=1.4),
    P("stall", 3, 10.2, 3.2, -3, flat=1.4), P("stall", 1, 13.0, 3.7, -8, flat=1.4), P("lamp_post", 0, 0.1, 4.4), P("lamp_post", 0, 8.8, 4.2),
    P("lamp_post", 0, 14.6, 5.1), P("brazier", 0, 2.9, 7.35), P("bench", 0, 7.0, 7.0, 0), P("bench", 0, 10.6, 7.25, -8),
    P("pine_lit", 0, 12.6, 8.2, 0, 0.55), P("snowman", 0, 0.9, 8.0, 20, 0.85), P("station", 0, 21.6, 11.0, 33, 0.95, flat=3.2),
    P("signal", 0, 24.6, 12.6, 30),
    # round the bend, by the carousel
    P("candy_arch", 0, 20.25, 4.1, -4), P("lollipop", 0, 15.1, 2.9), P("lollipop", 2, 18.6, 2.6, 0, 0.9), P("candy_cane", 1, 22.4, 6.6),
    P("candy_cane", 0, 22.6, 4.4), P("ticket_booth", 0, 15.0, 4.7, 10, 0.8), P("gumdrops", 0, 18.6, 6.3, 0, 0.8), P("sweet_tree", 0, 23.0, 8.3, 0, 0.9),
    # up on the mountain road
    P("lamp_post", 0, 11.2, -1.15), P("lamp_post", 0, 1.4, -1.1), P("lamp_post", 0, -6.8, -1.15), P("signal", 0, 15.8, -1.0, 0, 0.9),
    P("station", 1, 11.2, -4.1, 0, 0.86, flat=2.8, y=5.14), P("water_tower", 0, 16.2, -4.0, 0, 0.9, flat=1.2), P("tunnel_portal", 0, -9.4, -2.5, 90, 0.86),
    P("tunnel_portal", 0, -27.4, 3.2, 2), P("fence", 0, 7.4, 1.95), P("fence", 0, 9.2, 1.95), P("fence", 0, -2.6, 1.8), P("fence", 0, -0.8, 1.85),
    # the villain's crag
    P("lair", 0, -23.4, -2.7, 14, 0.9, flat=3.0), P("lair_gate", 0, -17.4, -2.2, 6), P("keep_out", 0, -14.6, -1.0, 10), P("keep_out", 0, -19.9, -4.6, 20),
    P("thorn", 0, -19.7, -0.6, 0), P("thorn", 0, -20.2, -6.4, 200, 0.9),
    P("toboggan_gate", 0, -14.0, -4.9, 0, 1.2),
    # Sweet-Tooth Wood
    P("ginger_house", 0, -14.2, -9.3, 8, flat=1.9), P("ginger_house", 1, -10.3, -9.6, 0, flat=1.9), P("ginger_house", 2, -6.0, -9.5, -6, flat=1.9),
    P("cocoa_fountain", 0, -12.2, -8.1, 0, 0.62), P("candy_cane", 2, -16.7, -8.4, -10), P("candy_cane", 1, -8.2, -7.9, 10), P("candy_cane", 2, -3.7, -9.0, 170, 0.9),
    P("lollipop", 3, -12.3, -10.6), P("lollipop", 1, -8.0, -10.4), P("lollipop", 2, -4.4, -7.9, 0, 0.8), P("lollipop", 0, -15.9, -7.6, 0, 0.9),
    P("gumdrops", 0, -10.0, -7.7, 40, 0.8), P("gumdrops", 0, -5.6, -7.8, 130, 0.8), P("biscuit_fence", 0, -14.0, -7.75), P("biscuit_fence", 0, -6.9, -4.45),
    P("biscuit_fence", 0, -9.4, -4.45), P("sweet_tree", 1, -16.9, -10.6), P("sweet_tree", 2, -8.3, -11.3), P("sweet_tree", 0, -4.6, -10.8), P("sweet_tree", 1, -18.4, -8.4),
    # the high mountain
    P("ice_arch", 0, 7.5, -7.6, 8, 0.86), P("ice_crystals", 0, 6.0, -8.6), P("ice_crystals", 1, 11.8, -9.0), P("ice_crystals", 2, 12.9, -9.7, 90),
    P("ice_crystals", 0, 18.6, -9.4, 40), P("yeti_cave", 0, 20.4, -13.0, -14, flat=2.9), P("igloo", 0, 18.9, -7.3, -20, 0.85, flat=1.3),
    P("lodge", 0, 22.3, -5.9, -14, 0.92, flat=2.9), P("log_pile", 0, 19.1, -4.7, -10, 0.8), P("slalom_gate", 0, 16.0, -15.5, 0), P("slalom_gate", 1, 17.0, -17.0, 0),
    P("lift_station", 0, 26.3, -9.6, 10, 0.9, flat=1.8), P("lift_station", 1, 24.6, -18.6, 10, 0.9, flat=1.8, y=16.4), P("lift_pylon", 0, 25.8, -12.6, 10, 0.8), P("lift_pylon", 0, 25.2, -15.6, 10, 0.8),
    P("lantern", 0, 2.1, -7.5), P("lantern", 0, -1.8, -7.5), P("lantern", 0, 13.9, -5.4), P("lantern", 0, 17.9, -8.2),
    # the summit
    P("workshop", 0, 0.0, -14.9, 0, 1.0, flat=4.6), P("finish_arch", 0, 0.0, -12.0, 0, 0.9), P("stable", 0, 7.4, -14.6, -10, flat=1.8),
    P("north_pole", 0, 4.5, -13.2), P("lamp_post", 0, -3.2, -10.5, 0, 0.9), P("gift_pile", 1, -2.7, -11.9, 0, 0.9),
    P("sledge", 0, 9.6, -14.0, 40, 0.8), P("candy_cane", 1, -5.3, -12.6), P("pine_lit", 1, 1.6, -9.0, 0, 0.55), P("pine_lit", 1, -3.4, -13.2, 0, 0.8),
]
# Moving things keep a clear, level spot: name, x, z, radius, height (None = ground)
SPOTS = {"carousel": (17.1, 4.55, 2.0, 1.0), "ferris_wheel": (-9.6, -15.2, 2.2, 10.0), "chute_top": (-14.0, -5.0, 0.8, 6.5), "square": (-3.0, 12.4, 0.8, 0.6)}
CHUTE = [(-14.0, -5.0, 6.75), (-14.3, -3.4, 5.9), (-13.5, -2.0, 4.9), (-13.1, -0.9, 4.3)]
# width, depth and height, for keeping trees and sight lines clear
SIZES = {"house": (2.7, 2.4, 3.4), "inn": (4.8, 3.0, 4.2), "shop": (3.0, 2.5, 3.8), "church": (3.6, 4.8, 8.0), "great_tree": (5.2, 5.2, 9.0), "station": (6.4, 2.2, 3.0),
         "stall": (2.4, 1.8, 2.5), "lair": (5.2, 4.6, 7.5), "workshop": (8.6, 4.8, 7.0), "yeti_cave": (5.0, 3.6, 4.0), "lodge": (5.4, 3.6, 4.4), "ginger_house": (2.8, 2.5, 3.3),
         "finish_arch": (4.4, 0.8, 4.4), "start_arch": (4.4, 0.8, 3.6), "candy_arch": (4.0, 0.8, 3.6), "ice_arch": (4.0, 0.9, 3.4), "lair_gate": (4.0, 0.7, 3.2), "stable": (2.9, 2.1, 2.3),
         "fountain": (2.0, 2.0, 1.4), "water_tower": (1.8, 1.8, 3.4), "igloo": (2.6, 2.6, 1.6), "tunnel_portal": (3.4, 1.0, 3.2), "cocoa_fountain": (2.2, 2.2, 2.6),
         "candy_cane": (1.0, 0.6, 3.0), "lollipop": (1.0, 0.5, 2.6), "sweet_tree": (1.6, 1.6, 2.8), "thorn": (1.6, 1.6, 2.6), "pine_lit": (1.7, 1.7, 2.8), "toboggan_gate": (3.0, 0.6, 2.4),
         "carousel": (3.6, 3.6, 3.6), "ferris_wheel": (5.6, 1.8, 6.0), "lamp_post": (0.4, 0.4, 2.2), "signal": (0.6, 0.4, 2.4), "ticket_booth": (1.4, 1.4, 2.4), "lift_station": (3.0, 2.6, 3.2)}


# ---------------------------------------------------------------- curves
def spline(points, per=24):
    """A smooth curve through the control points (centripetal enough for our spacing)."""
    p = np.array(points, dtype=float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(p) - 2):
        t = np.linspace(0, 1, per, endpoint=False)[:, None]
        a, b, c, d = p[i - 1], p[i], p[i + 1], p[i + 2]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.vstack(out + [p[-2:-1]])


def resample(curve, count):
    """count + 1 points, equally spaced on the ground."""
    seg = np.hypot(np.diff(curve[:, 0]), np.diff(curve[:, 1]))
    run = np.concatenate([[0], np.cumsum(seg)])
    want = np.linspace(0, run[-1], count + 1)
    return np.stack([np.interp(want, run, curve[:, k]) for k in range(curve.shape[1])], axis=1)


def section(name):
    points, steps = SECTIONS[name]
    return resample(spline(points), steps)


def all_trail_points(step=0.25):
    """Every section as a dense line, for flattening the ground."""
    out = []
    for name, (points, _) in SECTIONS.items():
        c = spline(points)
        n = int(np.hypot(np.diff(c[:, 0]), np.diff(c[:, 1])).sum() / step)
        out.append((name, resample(c, n)))
    return out


# ---------------------------------------------------------------- noise
_perm = np.random.RandomState(1224).permutation(256)
_perm = np.concatenate([_perm, _perm])
_angle = np.random.RandomState(7).rand(256) * math.tau
_gx, _gz = np.cos(_angle), np.sin(_angle)


def perlin(x, z):
    xi, zi = np.floor(x).astype(int), np.floor(z).astype(int)
    xf, zf = x - xi, z - zi
    u, v = xf ** 3 * (xf * (xf * 6 - 15) + 10), zf ** 3 * (zf * (zf * 6 - 15) + 10)

    def corner(dx, dz):
        h = _perm[(_perm[(xi + dx) & 255] + zi + dz) & 255]
        return _gx[h] * (xf - dx) + _gz[h] * (zf - dz)
    top = corner(0, 0) * (1 - u) + corner(1, 0) * u
    low = corner(0, 1) * (1 - u) + corner(1, 1) * u
    return (top * (1 - v) + low * v) * 1.5


def fbm(x, z, octaves=4, gain=0.5):
    total, amp = 0.0, 1.0
    for i in range(octaves):
        total = total + amp * perlin(x * 2 ** i + 17.3 * i, z * 2 ** i - 9.1 * i)
        amp *= gain
    return total


def ridged(x, z, octaves=4):
    total, amp = 0.0, 0.5
    for i in range(octaves):
        total = total + amp * (1 - np.abs(perlin(x * 2 ** i + 5.2 * i, z * 2 ** i + 3.7 * i)) * 2)
        amp *= 0.5
    return total


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def near(line, x, z):
    """Distance to a dense line, and the line's height at the closest point."""
    best = np.full(x.shape, 1e9)
    high = np.zeros(x.shape)
    for px, pz, py in line:
        d = (x - px) ** 2 + (z - pz) ** 2
        closer = d < best
        best = np.where(closer, d, best)
        high = np.where(closer, py, high)
    return np.sqrt(best), high


# ---------------------------------------------------------------- the ground
def ellipse(x, z, cx, cz, rx, rz):
    return np.sqrt(((x - cx) / rx) ** 2 + ((z - cz) / rz) ** 2)


def terrain(x, z, water=True):
    """Height of the ground for arrays of positions."""
    wob = perlin(x * 0.21 + 3, z * 0.21) * 0.75 + perlin(x * 0.6, z * 0.6 + 8) * 0.32
    y = np.full(x.shape, 0.62)
    for rise, edge, width in CLIFFS:
        e = np.interp(x, *zip(*edge)) + wob * 0.75 + 0.35 * perlin(x * 0.42 + rise * 9, z * 0.05)
        w = np.interp(x, *zip(*width))
        y = y + rise * smooth(-w, w, e - z)
    # mountains behind the summit
    rough = ridged(x * 0.16 + 2, z * 0.16) * 0.55 + ridged(x * 0.42, z * 0.42 + 4) * 0.2
    for px, pz, high, wx, wz in PEAKS:
        d = ellipse(x, z, px, pz, wx, wz)
        y = y + high * np.exp(-d ** 1.7) * (0.62 + rough)
    y = y + smooth(-15.5, -21, z) * (rough * 2.2 - 0.6)
    y = y - 3.6 * smooth(-16.8, -20.5, z) * (1 - smooth(9, 15, np.abs(x)))   # open sky behind the workshop
    # the villain's crag and the tunnel rock
    for cx, cz, rx, rz, top in (CRAG, OUTCROP):
        d = ellipse(x, z, cx, cz, rx, rz) + wob * 0.16
        lift = 1 - smooth(1.0, 1.5, d)
        y = np.maximum(y, y * (1 - lift) + (top + (wob * 0.5 if top != CRAG[4] else 0)) * lift)
    # soft drifts everywhere
    y = y + 0.10 * fbm(x * 0.5, z * 0.5, 3) + 0.035 * perlin(x * 2.1, z * 2.1)

    river, river_y = near(resample(spline(RIVER), 90), x, z)
    keep = smooth(1.5, 2.1, river)                             # the trail bridges the river instead of filling it
    for prop in PROPS:
        if prop["flat"]:
            r = prop["flat"] * prop["scale"]
            d = np.hypot(x - prop["x"], z - prop["z"])
            level = prop["y"] if prop["y"] is not None else ground_level(prop["x"], prop["z"])
            y = y + (level - y) * (1 - smooth(r * 0.85, r * 1.35, d))
    for cx, cz, r, level in SPOTS.values():
        d = np.hypot(x - cx, z - cz)
        y = y + (level - y) * (1 - smooth(r * 0.9, r * 1.4, d))
    line = resample(spline(RAILWAY), 260)
    d, high = near(line, x, z)
    y = y + (high - 0.16 - y) * (1 - smooth(0.95, 1.9, d)) * smooth(1.7, 0.9, high - y)
    for name, pts in all_trail_points():
        d, high = near(pts, x, z)
        hold = keep if name == "mountain" else 1.0
        y = y + (high - 0.05 - y) * (1 - smooth(1.25, 2.5, d)) * hold
        y = y + 0.09 * np.exp(-((d - 1.75) / 0.32) ** 2) * hold
    if water:
        y = np.minimum(y, y + (river_y - 0.35 - y) * (1 - smooth(0.8, 1.7, river)) * np.where(river_y > 6.1, smooth(0.0, 1.0, near(resample(spline(MOUNTAIN_ROAD), 200), x, z)[0] - 1.2), 1.0))
        cx, cz, rx, rz = LAKE
        lake = ellipse(x, z, cx, cz, rx, rz) + 0.05 * perlin(x * 0.7, z * 0.7)
        y = y + (-0.3 - y) * (1 - smooth(0.96, 1.07, lake))
    # the island ends in a soft edge
    r = np.hypot(x - CENTRE[0], z - CENTRE[1])
    return y + (-1.6 - y) * smooth(26.5, RADIUS, r) ** 1.3


_levels = {}


def ground_level(x, z):
    """The natural height of the terrace at one spot, before buildings and roads."""
    key = (round(x, 2), round(z, 2))
    if key not in _levels:
        level = 0.62
        for rise, edge, width in CLIFFS:
            w = np.interp(x, *zip(*width))
            level += rise * float(smooth(-w, w, np.interp(x, *zip(*edge)) - z))
        for cx, cz, rx, rz, top in (CRAG,):
            if ellipse(x, z, cx, cz, rx, rz) < 1.0:
                level = top
        _levels[key] = level
    return _levels[key]


class Ground:
    """The finished terrain on a grid, with quick lookups."""

    def __init__(self, step=0.2):
        n = int(2 * RADIUS / step) + 1
        self.xs = np.linspace(-RADIUS, RADIUS, n) + CENTRE[0]
        self.zs = np.linspace(-RADIUS, RADIUS, n) + CENTRE[1]
        self.x, self.z = np.meshgrid(self.xs, self.zs, indexing="ij")
        self.y = terrain(self.x, self.z)

    def at(self, x, z):
        n = len(self.xs)
        u = np.clip((np.asarray(x, float) - self.xs[0]) / (self.xs[1] - self.xs[0]), 0, n - 1.001)
        v = np.clip((np.asarray(z, float) - self.zs[0]) / (self.zs[1] - self.zs[0]), 0, n - 1.001)
        i, j = u.astype(int), v.astype(int)
        a, b = u - i, v - j
        g = self.y
        return (g[i, j] * (1 - a) + g[i + 1, j] * a) * (1 - b) + (g[i, j + 1] * (1 - a) + g[i + 1, j + 1] * a) * b


# ---------------------------------------------------------------- sight lines
def tiles():
    """Every tile as (section, step, x, z, y). Shared tiles appear once."""
    out = []
    for name in SECTIONS:
        pts = section(name)
        last = len(pts) - (0 if name == "summit" else 1)
        first = 0 if name == "start" else 1
        for i in range(first, last):
            out.append((name, i, *pts[i]))
    joints = {"fork1": START_ROAD[-1], "merge1": MARKET_ROAD[-1], "fork2": MOUNTAIN_ROAD[-1], "merge2": SCENIC_ROAD[-1]}
    return out + [(k, 0, *v) for k, v in joints.items()]


def sight_points():
    """Points that must stay visible: each tile's face, the token standing on it, and the landmarks."""
    pts = []
    for _, _, x, z, y in tiles():
        pts += [(x + dx, y + dy, z + dz) for dx, dy, dz in ((0, 0.25, 0), (-0.8, 0.25, 0), (0.8, 0.25, 0), (0, 0.25, 0.7), (0, 0.25, -0.7), (0, 1.4, 0), (0, 2.2, 0))]
    return np.array(pts)


LANDMARKS = ("great_tree", "church", "inn", "shop", "house", "workshop", "lair", "yeti_cave", "lodge", "station", "ginger_house", "stable", "igloo", "lift_station")


def landmark_points(ground):
    """Points on the main buildings that trees must not cover."""
    pts = []
    for p in PROPS:
        if p["name"] in LANDMARKS:
            w, d, h = (k * p["scale"] for k in SIZES.get(p["name"], (2.4, 2.0, 2.8)))
            y = p["y"] if p["y"] is not None else float(ground.at(p["x"], p["z"]))
            pts += [(p["x"] + dx * w, y + dy * h, p["z"] + d / 2) for dx in (-0.35, 0.0, 0.35) for dy in (0.3, 0.55, 0.85)]
    for x, z, r, _ in (SPOTS["carousel"], SPOTS["ferris_wheel"]):
        y = float(ground.at(x, z))
        pts += [(x + dx, y + dy, z) for dx in (-1.6, 0, 1.6) for dy in (1.0, 3.0)]
    for i in range(8):
        x, z = sign_letter(i)
        pts += [(x + dx, float(ground.at(x, z)) + dy, z) for dx in (-0.7, 0.0, 0.7) for dy in (0.2, 0.9, 1.6, 2.2)]
    return np.array(pts)


def sign_letter(i):
    """Where each letter of the hillside sign stands."""
    return -22.6 + i * 1.28, -15.9 - 0.12 * i + 0.25 * math.sin(i * 2.0)


ARCHES = {"finish_arch": 3.4, "start_arch": 3.4, "candy_arch": 3.0, "ice_arch": 3.0, "lair_gate": 3.0, "toboggan_gate": 2.4}


def prop_hides(points, prop, base):
    """Sight-line test for one prop. You can see through the opening of an arch."""
    if prop["name"] not in SIZES:
        return np.zeros(len(points), bool)
    w, d, h = (k * prop["scale"] for k in SIZES[prop["name"]])
    a = math.radians(prop["yaw"])
    w, d = abs(w * math.cos(a)) + abs(d * math.sin(a)), abs(d * math.cos(a)) + abs(w * math.sin(a))
    x, z = prop["x"], prop["z"]
    if prop["name"] in ARCHES:
        gap = ARCHES[prop["name"]] * prop["scale"]
        post = (w - gap) / 2
        hit = hides(points, x, z, base + h * 0.72, w, d, h * 0.28)
        for side in (-1, 1):
            hit |= hides(points, x + side * (gap + post) / 2, z, base, post, d, h)
        return hit
    return hides(points, x, z, base, w * 0.92, d, h * 0.97, prop["name"] in ("great_tree", "pine_lit", "sweet_tree"))


def hides(points, x, z, base, width, depth, height, cone=False):
    """Which points does a box (or cone) standing at x, z hide from the main camera?"""
    eye = np.array(EYE)
    ray = points - eye
    hit = np.zeros(len(points), bool)
    for t in np.linspace(z - depth / 2, z + depth / 2, 5):
        k = (t - eye[2]) / ray[:, 2]
        ok = (k > 0) & (k < 0.995)
        px, py = eye[0] + ray[:, 0] * k, eye[1] + ray[:, 1] * k
        up = (py - base) / height
        half = width / 2 * (np.clip(1 - up, 0, 1) if cone else 1.0)
        if cone:
            half = half * math.sqrt(max(0.0, 1 - ((t - z) / (depth / 2 + 1e-6)) ** 2))
        hit |= ok & (up > 0) & (up < 1) & (np.abs(px - x) < half)
    return hit
