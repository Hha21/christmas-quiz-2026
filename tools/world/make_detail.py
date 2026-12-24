"""One small seamless noise texture, shared by the shaders. Run: python3 tools/world/make_detail.py"""
import os

import numpy as np
from PIL import Image

SIZE = 512


def tile_noise(freq, seed):
    r = np.random.RandomState(seed)
    a = r.rand(freq, freq) * 2 * np.pi
    t = np.arange(SIZE) / SIZE * freq
    i = t.astype(int)
    f = t - i
    s = f ** 3 * (f * (f * 6 - 15) + 10)

    def corner(dx, dy):
        g = a[np.ix_((i + dx) % freq, (i + dy) % freq)]
        return np.cos(g) * (f - dx)[:, None] + np.sin(g) * (f - dy)[None]
    top = corner(0, 0) * (1 - s)[:, None] + corner(1, 0) * s[:, None]
    low = corner(0, 1) * (1 - s)[:, None] + corner(1, 1) * s[:, None]
    return top * (1 - s)[None] + low * s[None]


def fbm(freq, octaves, seed):
    n = sum(tile_noise(freq * 2 ** k, seed + k) * 0.55 ** k for k in range(octaves))
    lo, hi = np.percentile(n, (1, 99))
    return np.clip((n - lo) / (hi - lo), 0, 1)


strata = fbm(3, 6, 5)
rows = np.arange(SIZE)[:, None] / SIZE
layers = 0.5 + 0.5 * np.sin((rows * 7 + (strata - 0.5) * 1.6) * 2 * np.pi)
r = np.clip(layers * 0.55 + fbm(6, 6, 11) * 0.55 - 0.05, 0, 1)          # rock tone
g = np.clip(0.5 + 0.5 * np.sin((rows * 5 + (strata - 0.5) * 2.0) * 2 * np.pi) * 0.7 + (fbm(5, 4, 23) - 0.5) * 0.7, 0, 1)   # ledges
b, a = fbm(4, 5, 37), fbm(5, 4, 53)
out = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "world", "detail.png")
os.makedirs(os.path.dirname(out), exist_ok=True)
Image.fromarray((np.stack([r, g, b, a], -1) * 254 + 1).astype(np.uint8), "RGBA").save(out)
print("detail", out)
