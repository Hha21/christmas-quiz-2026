"""The snow globe's base for the title screen. Island units: the glass is 33.6 in radius."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from festive_lib import *  # noqa: E402,F401,F403


def ring(r, z, thick, m="Gold"):
    """A rounded metal band."""
    turn = [(r + thick * math.cos(a) * 0.8, z + thick * math.sin(a)) for a in [math.tau * k / 10 for k in range(11)]]
    return lathe(m, list(reversed(turn)), segs=128, sharp=80)


@asset("dynamic")
def globe_base():
    """Red lacquer with gold bands, a holly garland and a name plate that nobody will obey."""
    body = [(31.0, -2.2), (32.8, -2.2), (33.6, -3.0), (33.4, -3.9), (32.6, -4.7), (33.0, -5.6), (34.5, -7.4), (35.3, -9.4), (35.6, -11.6), (35.4, -13.0)]
    foot = [(34.6, -12.9), (36.6, -13.1), (37.4, -13.9), (37.5, -15.4), (36.9, -16.2), (30.0, -16.2)]
    parts = [lathe("RedDark", list(reversed(body)), segs=128, sharp=50), lathe("WoodDark", list(reversed(foot)), segs=128, sharp=40)]
    parts += [ring(33.0, -1.75, 0.75), ring(32.7, -4.75, 0.42), ring(35.7, -12.4, 0.62)]
    # a snowy lip hides the join between the island and the glass
    parts += [lathe("Snow", list(reversed([(30.4, -1.8), (30.8, -0.6), (31.6, -0.2), (32.5, -0.5), (32.9, -1.3), (32.6, -1.9)])), segs=128, sharp=80)]
    # holly garland looped round the base, leaving room for the plate at the front
    loops = 14
    for k in range(loops):
        a0, a1 = [math.tau * (k + j - 0.5) / loops - math.pi / 2 for j in (0, 1)]
        x, y = 34.7 * math.cos(a0), 34.7 * math.sin(a0)
        parts += [ball("Red", (x, y, -6.3), 0.72, segs=12)]
        for s in (-1, 1):
            parts += [ball("Red", (x - s * 1.25 * math.sin(a0), y + s * 1.25 * math.cos(a0), -6.0), 1.05, scale=(1.0, 1.0, 0.74), segs=12)]
            parts += [tube("Red", [(x, y, -6.4), (x * 1.012 - s * 0.7 * math.sin(a0), y * 1.012 + s * 0.7 * math.cos(a0), -7.6), (x * 1.02 - s * 1.2 * math.sin(a0), y * 1.02 + s * 1.2 * math.cos(a0), -8.9)], [0.3, 0.42, 0.5], segs=6)]
        if k == 0:
            continue
        line = []
        for i in range(17):
            t = i / 16
            a = a0 + (a1 - a0) * t
            sag = 4 * t * (1 - t)
            line.append(((34.0 + 1.6 * sag) * math.cos(a), (34.0 + 1.6 * sag) * math.sin(a), -6.4 - 3.0 * sag))
        parts += [tube("Pine", line, [0.66 + 0.16 * math.sin(i * 2.4) for i in range(17)], segs=7)]
        parts += [ball(("CandyRed", "Gold", "GlowWarm")[i % 3], (p[0] * 1.012, p[1] * 1.012, p[2]), 0.44 if i % 3 < 2 else 0.32, segs=10) for i, p in enumerate(line) if 1 < i < 15]
    # the plate faces the viewer
    parts += [box("Gold", (0, -35.35, -9.2), (13.4, 1.4, 3.7), 0.5, (-0.10, 0, 0)), box("Coal", (0, -35.95, -9.26), (12.5, 0.5, 2.9), 0.35, (-0.10, 0, 0))]
    parts += [text("Gold", "PLEASE DO NOT SHAKE", (0, -36.25, -9.3), 1.18, 0.22, (math.pi / 2 - 0.10, 0, 0))]
    parts += [ball("Gold", (s * 5.75, -36.1, -9.3 + h * 1.0), 0.17, segs=8) for s in (-1, 1) for h in (-1, 1)]
    return part("globe_base", parts)


main()
