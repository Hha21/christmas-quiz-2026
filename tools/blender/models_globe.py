"""The snow globe's base for the title screen. Island units: the glass is 33.6 in radius."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from festive_lib import *  # noqa: E402,F401,F403


@asset("dynamic")
def globe_base():
    """Polished wood with gold bands, a holly garland and a name plate."""
    wood = [(31.0, -2.4), (32.6, -2.4), (33.4, -3.2), (33.4, -4.4), (32.4, -5.4), (32.8, -7.0), (35.2, -10.2), (36.6, -11.6), (36.6, -14.2), (37.6, -15.2), (37.6, -17.4), (30.0, -17.4)]
    parts = [lathe("WoodDark", wood, segs=96, sharp=30)]
    parts += [lathe("Gold", [(32.2, -1.2), (32.9, -1.0), (33.5, -1.5), (33.5, -2.3), (32.9, -2.7), (32.2, -2.6)], segs=96, sharp=30)]
    parts += [torus("Gold", (0, 0, -5.6), 32.7, 0.42, segs=96, ring=8), torus("Gold", (0, 0, -11.2), 36.4, 0.55, segs=96, ring=8), torus("Gold", (0, 0, -15.0), 37.4, 0.5, segs=96, ring=8)]
    # a snowy lip hides the join between the island and the glass
    parts += [lathe("Snow", [(30.6, -1.8), (30.9, -0.7), (31.6, -0.35), (32.3, -0.6), (32.6, -1.3), (32.4, -1.8)], segs=96, sharp=60)]
    # holly garland looping round the base, with a bow at each peak
    r = 35.4
    loops = 14
    for k in range(loops):
        a0, a1 = [math.tau * (k + j) / loops - math.pi / 2 + math.pi / loops for j in (0, 1)]
        line = []
        for i in range(13):
            t = i / 12
            a = a0 + (a1 - a0) * t
            sag = 4 * t * (1 - t)
            rr = r - 1.6 + 1.0 * sag
            line.append((rr * math.cos(a), rr * math.sin(a), -6.3 - 2.6 * sag))
        parts += [tube("Pine", line, [0.62 + 0.12 * math.sin(i * 2.4) for i in range(13)], segs=7)]
        parts += [ball(("Red", "Gold", "GlowWarm")[i % 3], line[i], 0.42 if i % 3 < 2 else 0.3, segs=8) for i in range(1, 12)]
        x, y = line[0][0] * 1.012, line[0][1] * 1.012
        parts += [ball("Red", (x, y, -6.0), 0.75, segs=10)]
        for s in (-1, 1):
            parts += [ball("Red", (x - s * 1.25 * math.sin(a0), y + s * 1.25 * math.cos(a0), -5.7), 1.0, scale=(1.0, 1.0, 0.72), segs=10)]
    # the name plate faces the viewer
    parts += [box("Gold", (0, -36.4, -12.9), (22.0, 0.9, 3.9), 0.4), box("Night" if "Night" in PALETTE else "BlueDark" if "BlueDark" in PALETTE else "Red", (0, -36.95, -12.9), (21.0, 0.3, 3.1), 0.3)]
    parts += [text("Cream", "FESTIVE TRAIL", (0, -37.2, -12.95), 2.5, 0.3)]
    return part("globe_base", parts)


main()
