"""Make the game's small sound effects.  Run: python3 tools/audio/generate_sfx.py"""
import math
import os
import random
import struct
import wave

RATE = 44100
OUT = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "sfx")


def bell(freq, secs, vol=0.4):
    """A soft bell: a few overtones that fade at different speeds."""
    parts = ((1, 1.0, 3.0), (2.0, 0.45, 5.0), (3.01, 0.25, 7.0), (5.4, 0.10, 11.0))
    return [vol * min(1, i / 120) * sum(a * math.sin(math.tau * freq * m * i / RATE) * math.exp(-d * i / RATE) for m, a, d in parts)
            for i in range(int(secs * RATE))]


def mix(*layers):
    """layers: (start time, samples)"""
    out = [0.0] * max(int(t * RATE) + len(s) for t, s in layers)
    for t, s in layers:
        for i, v in enumerate(s):
            out[int(t * RATE) + i] += v
    return out


def slide(f0, f1, secs, vol):
    n, ph, out = int(secs * RATE), 0.0, []
    for i in range(n):
        ph += math.tau * (f0 + (f1 - f0) * i / n) / RATE
        out.append(vol * math.sin(ph) * math.sin(math.pi * i / n))
    return out


def rattle(secs, vol):
    rnd, out = random.Random(3), [0.0] * int(secs * RATE)
    t = 0.0
    while t < secs - 0.05:
        for i in range(1400):
            out[int(t * RATE) + i] += vol * rnd.uniform(-1, 1) * math.exp(-i / 180)
        t += rnd.uniform(0.04, 0.09)
    return out


def save(name, samples):
    peak = max(1.0, max(abs(v) for v in samples))
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(v / peak * 30000)) for v in samples))


C, E, G, C2, E2 = 1046.5, 1318.5, 1568.0, 2093.0, 2637.0
os.makedirs(OUT, exist_ok=True)
save("tick", bell(1568, 0.12, 0.25))
save("lock", mix((0, bell(784, 0.25, 0.3)), (0.07, bell(1046.5, 0.3, 0.3))))
save("reveal", mix((0, bell(C, 0.8, 0.28)), (0.09, bell(E, 0.8, 0.28)), (0.18, bell(G, 0.9, 0.28)), (0.27, bell(C2, 1.1, 0.3))))
save("dice", rattle(0.7, 0.35))
save("hop", slide(420, 720, 0.10, 0.22))
save("gift", mix((0, bell(G, 0.5, 0.25)), (0.08, bell(C2, 0.5, 0.25)), (0.16, bell(E2, 0.7, 0.25))))
save("hazard", slide(520, 180, 0.45, 0.3))
save("win", mix(*[(i * 0.16, bell(f, 1.3, 0.26)) for i, f in enumerate((C, C, C, E, G, E, G, C2))]))
print("sound effects written")
