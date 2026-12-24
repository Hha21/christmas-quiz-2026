"""The village at the foot of the mountain, and the nature that covers the whole map.
See festive_lib.main() for the command line."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from festive_lib import *  # noqa: E402,F403


# ---------------------------------------------------------------- helpers: light meshes with a colour per corner
def lin(c, k=1.0):
    """Linear colour from a palette name, a '#rrggbb' string or a tuple, scaled by k."""
    c = rgb(c) if isinstance(c, str) else c
    return (c[0] * k, c[1] * k, c[2] * k)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(lin(a), lin(b)))


def vary(c, k=0.1):
    return lin(c, 1.0 + rng.uniform(-k, k))


class Sheet:
    """Collects faces that each have their own colours into one mesh of one material kind.
    Much lighter than many bevelled boxes, and allows soft colour gradients."""

    def __init__(self, kind="Matte", sharp=40):
        self.v, self.f, self.c, self.kind, self.sharp = [], [], [], kind, sharp

    def add(self, points):
        n = len(self.v)
        self.v += [Vector(p) for p in points]
        return list(range(n, len(self.v)))

    def face(self, idx, col):
        self.f.append(tuple(idx))
        self.c.append([lin(c) for c in col] if isinstance(col, list) else [lin(col)] * len(idx))

    def poly(self, points, col):
        self.face(self.add(points), col)

    def loop(self, a, b, ca, cb=None):
        """Join two closed rings (upper or inner one first, counter-clockwise from above)."""
        n = len(a)
        cb = ca if cb is None else cb
        ca = ca if isinstance(ca, list) else [ca] * n
        cb = cb if isinstance(cb, list) else [cb] * n
        for k in range(n):
            q = (k + 1) % n
            self.face((a[k], b[k], b[q], a[q]), [ca[k], cb[k], cb[q], ca[q]])

    def fan(self, tip, ring, ct, cr, under=False):
        n = len(ring)
        cr = cr if isinstance(cr, list) else [cr] * n
        for k in range(n):
            q = (k + 1) % n
            if under:
                self.face((ring[k], tip, ring[q]), [cr[k], ct, cr[q]])
            else:
                self.face((tip, ring[k], ring[q]), [ct, cr[k], cr[q]])

    def block(self, loc, size, col, turn=0.0, back=False, side=0.7, cut=0.012):
        """A small raised block standing out of a wall that faces -Y (no back face): 10 triangles."""
        x, y, z = loc
        w, d, h = size[0] / 2, size[1], size[2] / 2
        c = cut
        f = self.add([(x - w + c, y - d, z - h + c), (x + w - c, y - d, z - h + c), (x + w - c, y - d, z + h - c), (x - w + c, y - d, z + h - c)])
        b = self.add([(x - w, y, z - h), (x + w, y, z - h), (x + w, y, z + h), (x - w, y, z + h)])
        self.face(f, col)
        for k in range(4):
            q = (k + 1) % 4
            self.face((f[k], b[k], b[q], f[q]), lin(col, side if k != 2 else 1.1))

    def done(self, loc=(0, 0, 0), rot=(0, 0, 0), label="sheet"):
        me = bpy.data.meshes.new(label)
        me.from_pydata([tuple(p) for p in self.v], [], self.f)
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
        layer = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        me.color_attributes.active_color = layer
        data = np.ones((len(me.loops), 4), dtype=np.float32)
        data[:, :3] = np.array([c for f in self.c for c in f], dtype=np.float32).reshape(-1, 3)
        layer.data.foreach_set("color", data.ravel())
        me.materials.append(material(self.kind))
        me.set_sharp_from_angle(angle=math.radians(self.sharp))
        me.transform(Matrix.Translation(loc) @ Euler(rot).to_matrix().to_4x4())
        o = bpy.data.objects.new(label, me)
        bpy.context.scene.collection.objects.link(o)
        return o


# ---------------------------------------------------------------- helpers: cheap chunky parts
def chip(m, loc, size, cut=0.03, rot=(0, 0, 0), taper=1.0):
    """A box with one cut along every edge: 44 triangles, for the many small parts of a building."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        k = taper if v.co.z > 0 else 1.0
        v.co = Vector((v.co.x * size[0] * k, v.co.y * size[1] * k, v.co.z * size[2]))
    c = min(cut, min(size) * 0.4)
    if c > 0.001:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=c, segments=1, profile=0.5, affect="EDGES")
    return from_bmesh(bm, m, loc, rot)


def beam(m, a, b, y, t=0.10, deep=0.08):
    """A timber on a wall that faces -Y, from a to b (both are (x, z))."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    s = Sheet(kind_of(m), 20)
    s.block((0, deep / 2, 0), (t, deep, math.hypot(dx, dz)), vary(m, 0.06), cut=0.018)
    return s.done(((a[0] + b[0]) / 2, y, (a[1] + b[1]) / 2), (0, math.atan2(dx, dz), 0), "beam")


def drift(loc, r, h, flat=0.7, segs=11):
    """A soft low mound of snow: about 55 triangles."""
    sh, seed = Sheet(sharp=89), rng.uniform(0, 60)
    x, y, z = loc
    rings = []
    for rr, zz in ((0.42, 0.88), (0.78, 0.48), (1.0, -0.06)):
        ring = []
        for k in range(segs):
            a = TAU * k / segs
            q = 1 + 0.32 * noise.noise(Vector((math.cos(a) * 1.3, math.sin(a) * 1.3, seed)))
            ring.append((x + math.cos(a) * rr * r * q, y + math.sin(a) * rr * r * q * flat, z + zz * h * (0.8 + 0.3 * q)))
        rings.append(sh.add(ring))
    sh.fan(sh.add([(x, y, z + h * 1.04)])[0], rings[0], "Snow", "Snow")
    sh.loop(rings[0], rings[1], "Snow", "Snow")
    sh.loop(rings[1], rings[2], "Snow", "SnowShade")
    return sh.done(label="drift")


def cushion(loc, w, d, h, segs=10):
    """A little pillow of snow for the top of a post, sill or cap."""
    sh = Sheet(sharp=89)
    x, y, z = loc
    def ring(k, zz):
        return sh.add([(x + math.copysign(abs(math.cos(a)) ** 0.6, math.cos(a)) * w / 2 * k,
                        y + math.copysign(abs(math.sin(a)) ** 0.6, math.sin(a)) * d / 2 * k, z + zz) for a in (TAU * i / segs for i in range(segs))])
    a, b, c = ring(0.62, h * 0.88), ring(0.98, h * 0.42), ring(0.94, -0.012)
    sh.fan(sh.add([(x, y, z + h)])[0], a, "Snow", "Snow")
    sh.loop(a, b, "Snow", "Snow")
    sh.loop(b, c, "Snow", "SnowShade")
    return sh.done(label="cushion")


def lettering(m, words, loc, size, depth=0.05, tilt=0.0):
    """Raised letters without their hidden backs."""
    o = text(m, words, (0, 0, 0), size, depth)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.normal_update()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.y > 0.9], context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    return move([o], loc, (tilt, 0, 0))[0]


def fit(before, k):
    """Scale everything made since `before` (a set of objects) about the origin, lights included."""
    move([o for o in bpy.data.objects if o not in before], scale=k)


def tile_rows(sh, a, b, c, d, m, rows=4, size=0.26, reach=0.5):
    """Rows of chunky tiles on the lower part of a slope. a-b is the ridge, d-c the eave below it."""
    a, b, c, d = (Vector(p) for p in (a, b, c, d))
    n = (c - d).cross(d - a)
    if n.z > 0:
        a, b, c, d = b, a, d, c
        n = (c - d).cross(d - a)
    n = -n.normalized()
    for r in range(rows):
        v1 = 1 - reach * r / rows
        v0 = max(0.0, v1 - reach / rows * 1.3)
        vm = v0 + (v1 - v0) * 0.70
        def at(u, v):
            return a.lerp(b, u).lerp(d.lerp(c, u), v)
        count = max(2, round((at(1, v1) - at(0, v1)).length / size))
        off = 0.5 * (r % 2)
        for i in range(count + (r % 2)):
            u0, u1 = max(0.0, (i - off) / count), min(1.0, (i + 1 - off) / count)
            g = 0.035 * (u1 - u0)
            u0, u1 = u0 + g, u1 - g
            col, up = vary(m, 0.16), n * (0.052 + rng.uniform(0, 0.02))
            low = n * 0.004
            q = sh.add([at(u0, v0) + low, at(u0, vm) + up * 0.86, at(u0 + (u1 - u0) * 0.24, v1) + up, at(u1 - (u1 - u0) * 0.24, v1) + up,
                        at(u1, vm) + up * 0.86, at(u1, v0) + low])
            lit, dim = lin(col, 1.12), lin(col, 0.7)
            sh.face(q, [dim, col, lit, lit, col, dim])
            k = sh.add([sh.v[j] - n * 0.06 for j in q[1:5]])
            for j in range(3):
                sh.face((q[j + 1], k[j], k[j + 1], q[j + 2]), lin(col, 0.6))


def blanket(a, b, front, back, depth=0.16, cover=0.70, cover_back=0.86, nu=None, nf=6, nb=3, lobes=None, wave=0.20, lift=0.0):
    """One continuous puffy snow cover lying over the ridge a-b. front and back are vectors from the ridge to each eave."""
    a, b, F, B = Vector(a), Vector(b), Vector(front), Vector(back)
    if F.cross(b - a).z < 0:
        a, b = b, a
    ax = (b - a).normalized()
    nF, nB = F.cross(ax).normalized(), -B.cross(ax).normalized()
    nR = (nF + nB).normalized()
    lobes = lobes or max(1, round((b - a).length / 0.85))
    nu = nu or max(8, lobes * 5)
    ph, seed = rng.uniform(0, TAU), rng.uniform(0, 50)
    sh, grid, cols = Sheet(sharp=89), [], []
    for j in range(-nb - 1, nf + 2):
        jj = min(max(j, -nb), nf)
        row, col = [], []
        for i in range(-1, nu + 2):
            ii = min(max(i, 0), nu)
            u = ii / nu
            s = jj / nf if jj >= 0 else -jj / nb
            wav = 0.5 + 0.5 * math.sin(TAU * lobes * u + ph + 2.2 * noise.noise(Vector((u * 3, seed, 0))))
            reach = (cover * (1 - wave / 2 + wave * wav) if jj >= 0 else cover_back)
            D, n = (F, nF if jj > 0 else nR) if jj >= 0 else (B, nB)
            p = a.lerp(b, u) + D * s * reach
            edge = (1 - abs(2 * u - 1) ** 8) * (1 - s ** 4)
            lump = 1.0 + 0.55 * noise.noise(Vector((u * (b - a).length * 1.3, s * 1.8 + seed, 1.0)))
            t = depth * lump * (0.42 + 0.58 * math.sqrt(max(0.0, edge)))
            if i != ii or j != jj:  # the rim tucks in under the edge
                out = ax * 0.028 * (i - ii) + (D.normalized() * 0.02 if j != jj else Vector())
                row.append(p + out + n * 0.0)
                col.append("SnowShade")
            else:
                row.append(p + n * (t + lift))
                col.append(mix("SnowShade", "Snow", min(1.0, 0.45 + edge)))
        grid.append(sh.add(row))
        cols.append(col)
    for j in range(len(grid) - 1):
        for i in range(nu + 2):
            sh.face((grid[j][i], grid[j + 1][i], grid[j + 1][i + 1], grid[j][i + 1]), [cols[j][i], cols[j + 1][i], cols[j + 1][i + 1], cols[j][i + 1]])
    return sh.done(label="blanket")


def spikes(a, b, count=8, longest=0.22):
    """Icicles: 5 triangles each."""
    sh = Sheet("Shiny", 60)
    a, b = Vector(a), Vector(b)
    for i in range(count):
        h, r = longest * rng.uniform(0.35, 1.0), rng.uniform(0.026, 0.04)
        p = a.lerp(b, (i + rng.uniform(0.15, 0.85)) / count)
        ring = sh.add([p + Vector((math.cos(TAU * k / 5) * r, math.sin(TAU * k / 5) * r, 0.02)) for k in range(5)])
        sh.fan(sh.add([p - Vector((0, 0, h))])[0], ring, "IceWhite", "Ice", under=True)
    return sh.done(label="ice")


def roof(w, d, z, rise, m="RoofRed", over=0.2, ends=None, thick=0.09, snow=0.17, rows=4, tile=0.26, reach=0.5, cover=0.68, both=False,
         trim=None, ice=True, nu=None, nf=6):
    """A pitched roof with its ridge along x on walls w wide and d deep whose tops are at z."""
    hx, hy = w / 2 + (over if ends is None else ends), d / 2
    ang = math.atan2(rise, hy)
    ey, ez, ridge = hy + over, z - over * rise / hy, z + rise
    length = math.hypot(ey, ridge - ez)
    out, sh = [], Sheet(sharp=25)
    for s in (-1, 1):
        out.append(chip(m, (0, s * ey / 2, (ridge + ez) / 2 + thick / 2), (hx * 2, length, thick), 0.025, (-s * ang, 0, 0)))
        lift = Vector((0, s * math.sin(ang), math.cos(ang))) * thick
        if s < 0 or both:
            tile_rows(sh, Vector((-hx, 0, ridge)) + lift, Vector((hx, 0, ridge)) + lift, Vector((hx, s * ey, ez)) + lift, Vector((-hx, s * ey, ez)) + lift, m, rows, tile, reach)
        if trim:
            for q in (-1, 1):
                out.append(chip(trim, (q * (hx + 0.015), s * ey / 2, (ridge + ez) / 2 + thick * 0.4), (0.07, length + 0.06, 0.17), 0.02, (-s * ang, 0, 0)))
    out.append(sh.done(label="tiles"))
    up = Vector((0, 0, thick / math.cos(ang)))
    if snow:
        F, B = Vector((0, -ey, ez - ridge)), Vector((0, ey, ez - ridge))
        out.append(blanket(Vector((-hx - 0.02, 0, ridge)) + up, Vector((hx + 0.02, 0, ridge)) + up, F, B, snow, cover, cover if both else 0.86, nu, nf, nf if both else 2, lift=0.055))
    if ice:
        out.append(spikes((-hx + 0.06, -ey, ez + 0.02), (hx - 0.06, -ey, ez + 0.02), int(w * 4)))
    return out


def scale_cone(m, loc, profile, scales=12, rows=6, sides=None):
    """A conical roof of overlapping scalloped rows. profile(v) gives (radius, z) for v from 0 (tip) to 1 (eave)."""
    sh = Sheet(sharp=30)
    n = scales * 2
    x, y, z = loc
    for r in range(rows):
        v0, v1 = max(0.0, (r - 0.35) / rows), (r + 1) / rows
        (r0, z0), (r1, z1) = profile(v0), profile(v1)
        turn = math.pi / scales * (r % 2)
        col = [vary(m, 0.13) for _ in range(scales)]
        up, low, lip = [], [], []
        for k in range(n):
            a = TAU * k / n + turn
            tip = k % 2 == 0
            zz = z1 if tip else z1 + (z0 - z1) * 0.20
            rr = (r1 + 0.035) if tip else r1 * 0.95 + 0.02
            up.append((x + math.cos(a) * r0, y + math.sin(a) * r0, z + z0))
            low.append((x + math.cos(a) * rr, y + math.sin(a) * rr, z + zz))
            lip.append((x + math.cos(a) * (rr - 0.05), y + math.sin(a) * (rr - 0.05), z + zz - 0.03))
        up, low, lip = sh.add(up), sh.add(low), sh.add(lip)
        cu = [lin(col[k // 2], 0.6) for k in range(n)]
        cl = [lin(col[k // 2], 1.15 if k % 2 == 0 else 0.85) for k in range(n)]
        sh.loop(up, low, cu, cl)
        sh.loop(low, lip, [lin(c, 0.6) for c in cl])
    return sh.done(label="scales")


def snow_cone(loc, profile, v0=0.0, v1=0.6, depth=0.12, lobes=5, segs=20, rings=4, wave=0.16):
    """Snow lying over the upper part of a cone made with the same profile, with a lobed lower edge."""
    sh = Sheet(sharp=89)
    x, y, z = loc
    ph, seed = rng.uniform(0, TAU), rng.uniform(0, 50)
    prev = None
    for j in range(rings + 2):
        rim = j == rings + 1
        s = min(1.0, j / rings)
        ring, col = [], []
        for k in range(segs):
            a = TAU * k / segs
            wav = 0.5 + 0.5 * math.sin(lobes * a + ph) + 0.4 * noise.noise(Vector((math.cos(a), math.sin(a), seed)))
            v = v0 + (v1 - v0) * s * (1 - wave + 2 * wave * wav)
            r, zz = profile(v)
            t = 0.0 if rim else depth * (0.45 + 0.55 * math.sqrt(max(0.0, 1 - s ** 4))) * (1 + 0.4 * noise.noise(Vector((math.cos(a) * 2, math.sin(a) * 2, s * 2 + seed))))
            ring.append((x + math.cos(a) * (r + t * 0.8 + 0.03), y + math.sin(a) * (r + t * 0.8 + 0.03), z + zz + t * 0.7))
            col.append("SnowShade" if rim else mix("Snow", "SnowShade", s ** 3 * 0.5))
        idx = sh.add(ring)
        if prev:
            sh.loop(prev[0], idx, prev[1], col)
        else:
            r, zz = profile(v0)
            sh.fan(sh.add([(x, y, z + zz + depth * 1.2)])[0], idx, "Snow", col)
        prev = (idx, col)
    return sh.done(label="snowcone")


# ---------------------------------------------------------------- helpers: windows and doors
def arch_shape(w, h, arch):
    """Half widths of an opening at rising heights: [(z, half width), ...]. arch is None, 'round' or 'point'."""
    if not arch:
        return [(0, w / 2), (h, w / 2)]
    if arch == "round":
        s, r = h - w / 2, w / 2
        return [(0, r)] + [(s + r * math.sin(t), r * math.cos(t)) for t in (0, 0.42, 0.8, 1.15, 1.42)] + [(h, 0.0)]
    s, top = h - 0.866 * w, 0.866 * w
    return [(0, w / 2)] + [(s + top * t, math.sqrt(max(0.0, w * w - (top * t) ** 2)) - w / 2) for t in (0, 0.3, 0.55, 0.78, 0.92)] + [(h, 0.0)]


def half_at(shape, z):
    for (z0, a), (z1, b) in zip(shape, shape[1:]):
        if z <= z1:
            return a + (b - a) * (z - z0) / max(1e-6, z1 - z0)
    return shape[-1][1]


def frame_ring(m, shape, t=0.055, front=0.07, back=-0.02):
    """The surround of an opening: 8 triangles per side of its outline."""
    inner = [(hw, z) for z, hw in shape] + [(-hw, z) for z, hw in reversed(shape) if hw > 1e-6]
    n = len(inner)
    outer = []
    for i in range(n):
        p, q, r = Vector(inner[i - 1]), Vector(inner[i]), Vector(inner[(i + 1) % n])
        d1, d2 = (q - p).normalized(), (r - q).normalized()
        n1, n2 = Vector((d1.y, -d1.x)), Vector((d2.y, -d2.x))
        nn = (n1 + n2).normalized()
        outer.append(q + nn * t / max(0.5, nn.dot(n1)))
    sh = Sheet(kind_of(m), 35)
    def ring(pts, y, shrink=0.0):
        return sh.add([(Vector(o).lerp(Vector(i), shrink).x, y, Vector(o).lerp(Vector(i), shrink).y) for o, i in zip(pts, inner)])
    a, b, c, d = ring(inner, -back), ring(inner, -front), ring(outer, -front, 0.22), ring(outer, -front * 0.7)
    e = ring(outer, -back)
    col = vary(m, 0.04)
    for x, y, k in ((a, b, 0.6), (b, c, 1.0), (c, d, 0.95), (d, e, 0.8)):
        for i in range(n):
            j = (i + 1) % n
            sh.face((x[i], y[i], y[j], x[j]), lin(col, k))
    return sh.done(label="frame")


def win(loc, w=0.42, h=0.52, facing=0.0, frame="White", bars=(1, 1), sill=True, shutters=None, arch=None, glow="GlowWindow", t=0.05, bright=1.0, thing=None):
    """A lit window with its bottom edge centred on loc. The light inside is warmer and dimmer towards the corners."""
    shape = arch_shape(w, h, arch)
    g, out = Sheet("Glow"), []
    rows = sorted({0, h * 0.33, h * 0.66, h} | {z for z, _ in shape})
    lampx = rng.uniform(-0.25, 0.25) * w
    def tone(x, z):
        f = math.exp(-(((x - lampx) / (w * 0.62)) ** 2 + ((z - h * 0.42) / (h * 0.55)) ** 2))
        return tuple(c * bright for c in mix(lin("#ff7a22", 0.32), lin(glow, 1.0), min(1.0, f * 1.1)))
    grid = [[(half_at(shape, z) * k, z) for k in (-1, -0.34, 0.34, 1)] for z in rows]
    for lo, hi in zip(grid, grid[1:]):
        for k in range(3):
            q = [lo[k], lo[k + 1], hi[k + 1], hi[k]]
            g.poly([(x, -0.012, z) for x, z in q], [tone(x, z) for x, z in q])
    out.append(g.done(label="pane"))
    out.append(frame_ring(frame, shape, t))
    b = Sheet(kind_of(frame), 30)
    for i in range(bars[0]):
        x = -w / 2 + w * (i + 1) / (bars[0] + 1)
        top = next((z for z in (h * k / 40 for k in range(40, 0, -1)) if half_at(shape, z) >= abs(x) + 0.01), h)
        b.block((x, 0, top / 2), (t * 0.62, 0.045, top), frame)
    for i in range(bars[1]):
        z = h * (i + 1) / (bars[1] + 1) if not arch else (h * 0.55) * (i + 1) / bars[1]
        b.block((0, 0, z), (2 * half_at(shape, z), 0.045, t * 0.62), frame)
    out.append(b.done(label="bars"))
    if thing == "tree":
        s = Sheet("Matte", 20)
        for k, (r, z0, z1) in enumerate(((0.12, 0.02, 0.17), (0.095, 0.11, 0.25), (0.06, 0.2, 0.32))):
            s.poly([(lampx - r, -0.02, z0), (lampx + r, -0.02, z0), (lampx, -0.02, z1)], "PineDark")
        out.append(s.done())
    elif thing == "candles":
        out += [chip("White", (x, -0.03, 0.06), (0.03, 0.03, 0.12), 0.0) for x in (-w * 0.25, 0, w * 0.25)]
        out += [ico("GlowYellow", (x, -0.035, 0.15), 0.026, 1, (0.8, 0.8, 1.5)) for x in (-w * 0.25, 0, w * 0.25)]
    if shutters:
        for s in (-1, 1):
            x = s * (w / 2 + t + w * 0.23)
            out.append(chip(shutters, (x, -0.02, h / 2), (w * 0.42, 0.05, h + t), 0.018))
            b2 = Sheet(kind_of(shutters))
            for k in (0.27, 0.73):
                b2.block((x, -0.043, h * k), (w * 0.27, 0.018, h * 0.34), lin(shutters, 0.72))
            out.append(b2.done())
    if sill:
        out.append(chip(frame, (0, -0.07, -t - 0.02), (w + 0.2, 0.17, 0.06), 0.015))
        out.append(cushion((0, -0.075, -t + 0.008), w + 0.17, 0.16, 0.07, 10))
    return move(out, loc, (0, 0, facing))


def stained(loc, w, h, facing=0.0, cells=(4, 8), frame="StoneLight", t=0.1, arch="point", bright=0.28, sill=True, picture=False):
    """An arched stained-glass window: a mirrored mosaic of glowing panes between dark lead lines."""
    shape = arch_shape(w, h, arch)
    g, back = Sheet("Glow"), Sheet("Satin")
    inner = [(hw, z) for z, hw in shape] + [(-hw, z) for z, hw in reversed(shape) if hw > 1e-6]
    back.poly([(x, -0.005, z) for x, z in inner], "Coal")
    nc, nr = cells
    gap = 0.012
    edge, mid = ["GlowBlue", "GlowPlum", "GlowBlue", "GlowIce"], ["GlowRed", "GlowYellow", "GlowRed", "GlowGreen", "GlowPink", "GlowYellow"]
    for r in range(nr):
        z0, z1 = h * 0.985 * r / nr + gap, h * 0.985 * (r + 1) / nr - gap * 0.5
        h0, h1 = max(0.0, half_at(shape, z0) - gap), max(0.0, half_at(shape, z1) - gap)
        for c in range(nc):
            m = min(c, nc - 1 - c)
            name = edge[r % len(edge)] if m == 0 and h1 > w * 0.2 else mid[(r + m) % len(mid)]
            f0, f1 = -1 + 2 * c / nc, -1 + 2 * (c + 1) / nc
            a, b, e, d = f0 * h0 + gap / 2, f1 * h0 - gap / 2, f1 * h1 - gap / 2, f0 * h1 + gap / 2
            if b - a < 0.01:
                continue
            if picture:  # night sky over snowy hills, framed in red and gold
                x, z = (a + b) / 2, (z0 + z1) / 2
                hill = h * (0.18 + 0.05 * math.sin(x / w * 7 + 1))
                name = ("GlowRed" if r % 2 else "GlowYellow") if m == 0 else "GlowIce" if z < hill * 0.6 else "GlowGreen" if z < hill * 1.25 else rng.choice(["GlowBlue", "GlowBlue", "GlowPlum"])
            col = lin(name, bright * rng.uniform(0.75, 1.15))
            g.poly([(a, -0.014, z0), (b, -0.014, z0), (max(e, d + 0.001), -0.014, z1), (d, -0.014, z1)], [lin(col, 1.15), lin(col, 1.15), lin(col, 0.8), lin(col, 0.8)])
    if picture:  # the great star
        for big, small, y, sheet in ((0.41, 0.17, -0.017, back), (0.35, 0.125, -0.022, g)):
            ring = []
            for k in range(16):
                q, a = (big if k % 4 == 0 else big * 0.72 if k % 2 == 0 else small) * w, TAU * k / 16 + math.pi / 2
                ring.append((q * math.cos(a), y, h * 0.60 + q * math.sin(a)))
            ring, c = sheet.add(ring), sheet.add([(0, y, h * 0.60)])[0]
            if sheet is back:
                sheet.fan(c, ring, "Coal", "Coal")
            else:
                sheet.fan(c, ring, lin("GlowWhite", bright * 3.2), [lin("GlowYellow", bright * (2.2 if k % 2 == 0 else 1.2)) for k in range(16)])
    out = [g.done(label="panes"), back.done(label="lead"), frame_ring(frame, shape, t, 0.10)]
    if sill:
        out.append(chip(frame, (0, -0.08, -t * 0.7), (w + 0.3, 0.2, 0.09), 0.02))
        out.append(cushion((0, -0.09, -t * 0.7 + 0.04), w + 0.26, 0.18, 0.08, 10))
    return move(out, loc, (0, 0, facing))


def arch_door(loc, w=0.62, h=1.15, facing=0.0, color="Wood", frame="StoneLight", t=0.1, arch="round", bands=True, wreath_r=0.15, step=True):
    """A planked arched door with iron bands, a surround, a step and a wreath."""
    shape = arch_shape(w, h, arch)
    s = Sheet(kind_of(color), 30)
    s.poly([(hw, -0.006, z) for z, hw in shape] + [(-hw, -0.006, z) for z, hw in reversed(shape) if hw > 1e-6], lin(color, 0.5))
    n = 5
    for k in range(n):
        x0, x1 = -w / 2 + w * k / n + 0.008, -w / 2 + w * (k + 1) / n - 0.008
        top = min(next((z for z in (h * q / 40 for q in range(40, 0, -1)) if half_at(shape, z) >= abs(x)), 0) for x in (x0, x1))
        s.block(((x0 + x1) / 2, 0.0, top / 2), (x1 - x0, 0.035, top), vary(color, 0.12), cut=0.01)
    out = [s.done(label="planks"), frame_ring(frame, shape, t, 0.10)]
    if bands:
        i = Sheet("Satin")
        for z in (h * 0.2, h * 0.62):
            i.block((-w * 0.08, -0.035, z), (w * 0.72, 0.018, 0.05), "Iron")
        out.append(i.done())
    out.append(ico("Gold", (w * 0.33, -0.06, h * 0.42), 0.04, 1))
    if wreath_r:
        out += small_wreath((0, -0.06, h * 0.66), wreath_r)
    if step:
        out.append(chip("Stone", (0, -0.2, 0.0), (w + 0.42, 0.42, 0.14), 0.03))
        out.append(cushion((-w * 0.5 - 0.06, -0.26, 0.06), 0.26, 0.3, 0.07, 8))
    return move(out, loc, (0, 0, facing))


def small_wreath(loc, r=0.16, facing=0.0, segs=12):
    """About 250 triangles."""
    out = [torus("Pine", (0, 0, 0), r, r * 0.36, (math.pi / 2, 0, 0), segs, 6)]
    out += [ico(rng.choice(["Red", "Gold", "Red"]), (r * math.cos(a), -r * 0.34, r * math.sin(a)), r * 0.15, 1) for a in (0.4, 1.5, 2.6, 3.7, 5.7)]
    out += [ico("Red", (s * r * 0.34, -r * 0.38, -r * 0.95), r * 0.34, 1, (1.15, 0.5, 0.75)) for s in (-1, 1)]
    return move(out, loc, (0, 0, facing))


# ---------------------------------------------------------------- helpers: decorations
def candy_tube(points, r, cols=("CandyRed", "White"), segs=8, per=3.0, kind="Shiny"):
    """A tube with colours that wind round it like a stick of rock."""
    pts, sh, rings, up = [Vector(p) for p in points], Sheet(kind, 60), [], None
    n = len(pts)
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        up = t.orthogonal().normalized() if up is None else (up - t * up.dot(t)).normalized()
        side = t.cross(up)
        rings.append(sh.add([p + (up * math.cos(TAU * k / segs) + side * math.sin(TAU * k / segs)) * r for k in range(segs)]))
    for i in range(n - 1):
        for k in range(segs):
            c = cols[int((i / per + k / segs) * 2) % 2]
            q = (k + 1) % segs
            sh.face((rings[i][k], rings[i][q], rings[i + 1][q], rings[i + 1][k]), c)
    sh.face(list(reversed(rings[0])), cols[0])
    sh.face(rings[-1], cols[1])
    return sh.done(label="candy")


def cane(loc, h=0.6, r=0.045, turn=0.0, flip=False, segs=6):
    """A candy cane standing on loc with its crook to one side."""
    k = h * 0.2
    pts = [(0, 0, z * (h - k) / 7) for z in range(8)] + [(k - k * math.cos(a), 0, h - k + k * math.sin(a)) for a in (0.6, 1.2, 1.8, 2.5, 3.2)]
    o = candy_tube(pts, r, segs=segs, per=2.6)
    return move([o], loc, (math.pi if flip else 0, 0, turn))[0]


def gift(loc, size, paper="Red", ribbon="Gold", turn=0.0, hat=False, bow=True):
    """A wrapped present standing on loc: about 130 triangles."""
    w, d, h = size
    if hat:
        out = [cyl(paper, (0, 0, h * 0.42), w / 2, h * 0.84, 12), cyl(paper, (0, 0, h * 0.87), w / 2 * 1.07, h * 0.26, 12)]
        out += [chip(ribbon, (0, 0, h / 2 + 0.006), (w * 0.2, w * 1.09, h + 0.012), 0)]
    else:
        out = [chip(paper, (0, 0, h / 2), (w, d, h), 0.02)]
        out += [chip(ribbon, (0, 0, h / 2 + 0.004), (w * 0.19, d + 0.026, h + 0.012), 0), chip(ribbon, (0, 0, h / 2 + 0.004), (w + 0.026, d * 0.19, h + 0.012), 0)]
    if bow:
        k = min(w, d) * 0.24
        out += move([ico(ribbon, (0, 0, 0), k, 1, (1.15, 0.6, 0.62))], (-k * 0.95, 0, h + k * 0.5), (0, 0.45, 0.2))
        out += move([ico(ribbon, (0, 0, 0), k, 1, (1.15, 0.6, 0.62))], (k * 0.95, 0, h + k * 0.5), (0, -0.45, -0.2))
        out.append(ico(ribbon, (0, 0, h + k * 0.35), k * 0.5, 1))
    return move(out, loc, (0, 0, turn))


PAPERS = [("Red", "Gold"), ("Green", "White"), ("Blue", "White"), ("Purple", "Yellow"), ("Yellow", "Red"), ("Pink", "White"), ("Teal", "Yellow"), ("White", "Red"),
          ("RedDark", "Mint"), ("Orange", "White")]


def globe(loc, r, m, segs=10, cap=True):
    """A shiny bauble: about 90 triangles."""
    out = [lathe(m, [(0, -r), (r * 0.6, -r * 0.8), (r * 0.98, -r * 0.2), (r * 0.9, r * 0.45), (r * 0.42, r * 0.9), (0, r)], loc, segs, sharp=80)]
    if cap:
        out.append(cyl("Gold", (loc[0], loc[1], loc[2] + r * 1.02), r * 0.24, r * 0.24, 6))
    return out


def glow_star(loc, outer, depth=0.2, rim=True):
    """A faceted glowing star with a gold rim behind it."""
    g = Sheet("Glow", 10)
    pts = [((outer if i % 2 == 0 else outer * 0.46) * math.cos(TAU * i / 10 + math.pi / 2), (outer if i % 2 == 0 else outer * 0.46) * math.sin(TAU * i / 10 + math.pi / 2)) for i in range(10)]
    for s in (-1, 1):
        for i in range(10):
            (x0, z0), (x1, z1) = pts[i], pts[(i + 1) % 10]
            tri = [(0, s * depth, 0), (x0, 0, z0), (x1, 0, z1)]
            col = lin("GlowYellow", 1.0) if i % 2 == 0 else lin("GlowYellow", 0.5)
            g.poly(tri if s < 0 else list(reversed(tri)), [lin("GlowWhite", 1.2), col, col] if s < 0 else [col, col, lin("GlowWhite", 1.2)])
    out = [g.done(label="star")]
    if rim:
        out.append(star("Gold", (0, 0.02, 0), outer * 1.16, outer * 0.60, depth * 0.55))
    return move(out, loc)


def bulbs(points, size=0.05, colors=None, k=0):
    """Loose glowing bulbs, 20 triangles each, in deep colours."""
    colors = colors or FAIRY
    out = []
    for i, p in enumerate(points):
        c = colors[(i + k) % len(colors)]
        out.append(ico(c, p, size, 1, (1, 1, 1.15)))
    return out


# ---------------------------------------------------------------- nature
PINES = [  # height, radius of the lowest skirt, boughs in each skirt from the bottom up
    (1.7, 0.66, (13, 11, 8)),
    (2.2, 0.80, (12, 11, 9, 7)),
    (2.7, 0.98, (13, 12, 10, 7)),
    (3.2, 1.08, (12, 11, 9, 8, 6)),
    (3.8, 1.24, (12, 10, 9, 8, 6)),
]


def skirt(sh, top, bottom, R, K, turn, off, tilt, load=0.80, tip=False):
    """One layer of a pine: snow lying on K drooping boughs, with dark green showing between, below and at the tips."""
    h, n = top - bottom, 2 * K
    cx, cy = off
    def slope(x):
        return bottom + h * max(0.0, 1 - x) ** 1.4
    long = [rng.uniform(0.86, 1.13) for _ in range(K)]
    cover = [rng.uniform(0.80, 1.06) * load for _ in range(K)]
    rows = [[], [], [], [], []]
    cols = [[], [], [], [], []]
    for k in range(n):
        a = turn + TAU * (k + rng.uniform(-0.2, 0.2)) / n
        out = k % 2 == 0
        L = R * (long[k // 2] if out else rng.uniform(0.66, 0.76))
        c = cover[k // 2] if out else rng.uniform(0.62, 0.78)
        hang = rng.uniform(-0.05, 0.03) * h if out else 0.16 * h
        def put(row, x, z, col):
            px, py = math.cos(a) * x * L, math.sin(a) * x * L
            rows[row].append((cx + px, cy + py, z + px * tilt[0] + py * tilt[1]))
            cols[row].append(col)
        puff = 0.085 * R ** 0.5
        put(0, 0.36, slope(0.36) + puff * 0.5, "Snow")
        put(1, c * 0.86, slope(c * 0.86) + hang * 0.6 + puff * (1.25 if out else 0.6), "Snow")
        put(2, c, slope(c) + hang * 0.85 + 0.004, mix("Snow", "SnowShade", 0.9))
        put(3, 1.0, bottom + hang, mix("Pine", "PineLight", rng.uniform(0.35, 1.0)) if out else lin("PineDark", 0.9))
        put(4, 0.80, bottom + hang - 0.055 * R ** 0.5, lin("PineDark", 0.55))
    r = [sh.add(p) for p in rows]
    if tip:
        sh.fan(sh.add([(cx, cy, top + 0.03)])[0], r[0], "Snow", "Snow")
    sh.loop(r[0], r[1], cols[0], cols[1])
    sh.loop(r[1], r[2], cols[1], cols[2])
    dark = [mix("PineDark", "Pine", 0.55 if k % 2 == 0 else 0.0) for k in range(n)]
    sh.loop(r[2], r[3], dark, cols[3])
    sh.loop(r[3], r[4], [lin("PineDark", 0.8)] * n, cols[4])
    sh.fan(sh.add([(cx, cy, bottom + h * 0.35)])[0], r[4], lin("PineDark", 0.35), cols[4], under=True)


def pine_body(H, R, boughs, load=0.80):
    """A snowy pine within the triangle budget for things copied hundreds of times. Returns its skirts too, for lights."""
    sh = Sheet(sharp=48)
    n = len(boughs)
    lean, way = rng.uniform(0.02, 0.05) * H, rng.uniform(0, TAU)
    def axis(z):
        k = lean * (z / H) ** 2
        return (math.cos(way) * k, math.sin(way) * k)
    ring = [sh.add([(math.cos(TAU * k / 6) * r, math.sin(TAU * k / 6) * r, z) for k in range(6)]) for r, z in ((0.055 * H ** 0.6 + 0.03, H * 0.24), (0.075 * H ** 0.6 + 0.04, -0.2))]
    sh.loop(ring[0], ring[1], "Bark", lin("Bark", 0.8))
    base = H * 0.115
    layers = []
    for i, K in enumerate(boughs):
        u = i / n
        bottom = base + (H - base) * (u * 0.93) ** 0.95
        top = min(H, bottom + (H - base) / n * (1.75 if i < n - 1 else 1.4)) if i < n - 1 else H
        rr = R * ((1 - u) ** 0.82) * rng.uniform(0.95, 1.05) + 0.05
        tilt = (rng.uniform(-0.07, 0.07), rng.uniform(-0.07, 0.07))
        skirt(sh, top, bottom, rr, K, rng.uniform(0, TAU), axis(bottom), tilt, load, i == n - 1)
        layers.append((bottom, top, rr))
    r = R * 0.62
    a = sh.add([(math.cos(TAU * k / 8) * r * 0.5, math.sin(TAU * k / 8) * r * 0.5, 0.085) for k in range(8)])
    b = sh.add([(math.cos(TAU * k / 8) * r, math.sin(TAU * k / 8) * r, -0.03) for k in range(8)])
    sh.fan(sh.add([(0, 0, 0.13)])[0], a, "Snow", "Snow")
    sh.loop(a, b, "Snow", "Snow")
    return sh, layers


@asset()
def pine(v=0):
    H, R, boughs = PINES[v % len(PINES)]
    return pine_body(H, R, boughs)[0].done(label="pine")


# ---------------------------------------------------------------- the great tree
def bough(green, snow, M, L, W, rise, droop, load):
    """One drooping, feathery bough lying along +x, with a pillow of snow on it. About 90 triangles."""
    def spine(t):
        return L * (rise * t - droop * t * t + 0.10 * droop * t ** 5)
    stations = [(0.0, 0.34, 0.12), (0.24, 0.82, 0.34), (0.30, 0.54, 0.20), (0.50, 1.0, 0.42), (0.56, 0.62, 0.24), (0.76, 0.80, 0.40), (0.81, 0.42, 0.20)]
    S, B, El, Er, cl, cr = [], [], [], [], [], []
    for t, w, hang in stations:
        x = t * L
        S.append(M @ Vector((x, 0, spine(t))))
        B.append(M @ Vector((x, 0, spine(t) - 0.30 * W * (1 - t * 0.6))))
        for E, c, s in ((El, cl, 1), (Er, cr, -1)):
            k = rng.uniform(0.88, 1.12)
            E.append(M @ Vector((x + 0.05 * L * (w > 0.7), s * w * W * k, spine(t) - hang * W * k)))
            c.append(mix("Pine", "PineLight", rng.uniform(0.35, 1.1)) if w > 0.7 else lin("PineDark", 0.9))
    S, B, El, Er = green.add(S), green.add(B), green.add(El), green.add(Er)
    tip = green.add([M @ Vector((L * 1.02, 0, spine(1.0) + 0.01))])[0]
    dark, mid, under = lin("PineDark", 0.7), lin("Pine", 0.9), lin("PineDark", 0.45)
    tc = lin("PineLight", 1.15)
    n = len(stations)
    for j in range(n):
        last = j == n - 1
        cs = [dark, mid, mid, tc]
        c0, c1 = (dark if j < 2 else mid), (tc if last else mid)
        if last:
            green.face((S[j], tip, El[j]), [c0, tc, cl[j]])
            green.face((S[j], Er[j], tip), [c0, cr[j], tc])
            green.face((B[j], El[j], tip), under)
            green.face((B[j], tip, Er[j]), under)
        else:
            green.face((S[j], S[j + 1], El[j + 1], El[j]), [c0, c1, cl[j + 1], cl[j]])
            green.face((S[j], Er[j], Er[j + 1], S[j + 1]), [c0, cr[j], cr[j + 1], c1])
            green.face((B[j], El[j], El[j + 1], B[j + 1]), under)
            green.face((B[j], B[j + 1], Er[j + 1], Er[j]), under)
    # the snow: narrower than the bough so its feathery green edge shows
    rows, thick = [], W * 0.42 * rng.uniform(0.75, 1.2)
    side = rng.uniform(-0.1, 0.1) * W
    for t, w in ((0.10, 0.50), (0.30, 0.66), (0.50, 0.70), (0.68, 0.56), (0.82, 0.34)):
        ww = w * W * load * rng.uniform(0.85, 1.15)
        z = spine(t)
        fall = 0.44 * ww
        p = [(-ww, z - fall - 0.012), (-ww * 0.52, z + thick * 0.72), (ww * 0.52, z + thick * 0.72), (ww, z - fall - 0.012)]
        rows.append(snow.add([M @ Vector((t * L, y + side * t, zz)) for y, zz in p]))
    end = snow.add([M @ Vector((0.90 * L, side, spine(0.90) + 0.005))])[0]
    cs = ["SnowShade", "Snow", "Snow", "SnowShade"]
    for a, b in zip(rows, rows[1:]):
        for k in range(3):
            snow.face((a[k], b[k], b[k + 1], a[k + 1]), [cs[k], cs[k], cs[k + 1], cs[k + 1]])
    for k in range(3):
        snow.face((rows[-1][k], end, rows[-1][k + 1]), [cs[k], "SnowShade", cs[k + 1]])
    return M @ Vector((L * 1.0, 0, spine(1.0)))


@asset()
def great_tree():
    """The village Christmas tree."""
    green, snow, out = Sheet(sharp=42), Sheet(sharp=85), []
    tiers, tips = 12, []
    for i in [*range(tiers), 10.5]:  # one extra ring close under the star
        u = i / (tiers - 1)
        z = 1.78 + 5.72 * u ** 0.95
        L = 2.02 * (1 - u) ** 0.90 + 0.40
        n = round(17 - 10.0 * u)
        W = TAU * L * 0.60 / n * 0.66
        for k in range(n):
            a = TAU * (k + 0.5 * (int(i) % 2) + rng.uniform(-0.17, 0.17)) / n + i * 0.13
            l = L * rng.uniform(0.86, 1.07)
            M = Matrix.Translation((0, 0, z + rng.uniform(-0.09, 0.09))) @ Euler((rng.uniform(-0.12, 0.12), rng.uniform(-0.05, 0.05), a)).to_matrix().to_4x4() @ Matrix.Translation((0.06 * L, 0, 0))
            p = bough(green, snow, M, l, W * rng.uniform(0.92, 1.12), 0.10 + 0.42 * u, 0.44 + 0.12 * u, rng.uniform(0.66, 0.92) * (1 - 0.30 * u))
            tips.append((p, a, u))
    out += [cone("PineDark", (0, 0, 4.5), 1.25, 6.4, 12), cyl("Bark", (0, 0, 0.8), 0.36, 1.8, 10, r2=0.28)]
    solid = BVHTree.FromPolygons(green.v + snow.v, green.f + [tuple(i + len(green.v) for i in f) for f in snow.f])

    def on_tree(a, z, up=0.55):
        """Where a line of sight from outside and above first meets the boughs."""
        d = Vector((math.cos(a), math.sin(a), 0))
        start = Vector((0, 0, z)) + d * 4 + Vector((0, 0, 4 * up))
        hit, nrm, _, _ = solid.ray_cast(start, (Vector((0, 0, z)) - start).normalized())
        return (hit, nrm if nrm.dot(start - hit) > 0 else -nrm) if hit else (Vector((0, 0, z)) + d * 0.3, d)

    def spiral(z0, z1, pitch, step, a0):
        a, z = a0, z0
        while z < z1:
            r = 2.35 * max(0.0, 1 - (z - 1.0) / 6.9) ** 0.9 + 0.2
            yield a, z
            a += step / r
            z += pitch * step / (TAU * r)

    # fairy lights: a warm spiral with coloured bulbs in it
    colours = ["GlowWarm", "GlowRed", "GlowWarm", "GlowBlue", "GlowWarm", "GlowYellow", "GlowWarm", "GlowGreen", "GlowWarm", "GlowPink"]
    for i, (a, z) in enumerate(spiral(1.15, 7.45, 0.98, 0.235, 0.4)):
        if math.sin(a) > 0.80:
            continue
        p, nrm = on_tree(a, z)
        c = colours[i % len(colours)]
        out.append(ico(c, p + nrm * 0.05, 0.068 if c == "GlowWarm" else 0.090, 1, (1, 1, 1.12)))
    # ribbon garland, half a turn away from the lights
    path = [(a, z, (on_tree(a, z, 0.45)[0].xy).length) for a, z in spiral(1.5, 7.3, 0.98, 0.26, 0.4 + math.pi)]
    r_ = Sheet("Satin", 60)
    prev = None
    for i, (a, z, _) in enumerate(path):
        near = sorted(p[2] for p in path[max(0, i - 3):i + 4])
        r = near[int(len(near) * 0.72)] + 0.03
        zz = on_tree(a, z, 0.45)[0].z * 0.5 + (z + 0.45 * r) * 0.5 + 0.05 * math.sin(i * 1.4)
        d = Vector((math.cos(a), math.sin(a), 0))
        c = d * r + Vector((0, 0, zz))
        q = [c + Vector((0, 0, 0.10)), c + d * 0.02 + Vector((0, 0, 0.066)), c + d * 0.02 - Vector((0, 0, 0.066)), c - Vector((0, 0, 0.10)), c - d * 0.03]
        ids = r_.add(q)
        if prev:
            for k, m in enumerate(("Gold", "Red", "Gold", "RedDark", "RedDark")):
                r_.face((prev[k], prev[(k + 1) % 5], ids[(k + 1) % 5], ids[k]), m)
        prev = ids
    out.append(r_.done(label="ribbon"))
    # baubles and candy canes hang from the tips of the boughs
    shades = ["CandyRed", "Gold", "GumBlue", "CandyPink", "Gold", "GumPurple", "CandyRed", "Silver", "GumGreen"]
    j = 0
    for i, (p, a, u) in enumerate(tips):
        front = math.sin(a) < 0.45
        if not front or u > 0.93:
            continue
        if i % 9 == 4 and u < 0.75:
            o = cane((0, 0, 0), 0.56 - 0.12 * u, 0.045, 0)
            out += move([o], p + Vector((math.cos(a), math.sin(a), 0)) * 0.04 + Vector((0, 0, -0.42)), (0, 0, a + math.pi))
        elif i % 9 == 7:
            s = glow_star((0, 0, 0), 0.19 - 0.07 * u, 0.05, rim=False)
            out += move(s, p + Vector((math.cos(a) * 0.05, math.sin(a) * 0.05, -0.17)), (0, 0, a + math.pi / 2))
        elif i % 2 == 0:
            r = (0.205 - 0.085 * u) * rng.uniform(0.85, 1.12)
            out += globe(p + Vector((math.cos(a) * 0.03, math.sin(a) * 0.03, -r * 1.15)), r, shades[j % len(shades)])
            j += 1
    out += [green.done(label="boughs"), snow.done(label="snow")]
    # the star
    out += glow_star((0, -0.05, 8.36), 0.60, 0.17)
    out += [cone("Gold", (0, 0, 7.72), 0.13, 0.5, 8, tip=0.05)]
    # the ring of ground: mound, presents, low fence and its two big canes
    out.append(lathe("Snow", [(0, 0.20), (0.9, 0.17), (1.9, 0.10), (2.48, 0.05), (2.6, -0.04)], segs=22, sharp=80))
    for i in range(25):
        a = -math.pi / 2 + (i / 24 * 2 - 1) * 2.25 + rng.uniform(-0.05, 0.05)
        far = i % 3
        s = rng.uniform(0.30, 0.46) * (1.12 if far == 1 else 0.92)
        r = (2.10, 1.62, 1.95)[far]
        paper, rib = PAPERS[(i * 7 + i // 4) % len(PAPERS)]
        out += gift((math.cos(a) * r, math.sin(a) * r, 0.08), (s * rng.uniform(0.9, 1.3), s, s * rng.uniform(0.7, 1.45 if far == 1 else 1.0)), paper, rib, a + math.pi / 2 + rng.uniform(-0.5, 0.5), hat=i % 6 == 2)
    ring, gap, count = 2.48, 0.22, 40
    f = Sheet("Satin", 30)
    pts = []
    for i in range(count + 1):
        a = -math.pi / 2 + gap + (TAU - 2 * gap) * i / count
        c, t = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        pts.append(c * ring)
        outl = [(-0.055, 0.0), (0.055, 0.0), (0.055, 0.36), (0, 0.45), (-0.055, 0.36)]
        o1 = f.add([c * (ring + 0.045) + t * x + Vector((0, 0, z)) for x, z in outl])
        o0 = f.add([c * (ring + 0.005) + t * x + Vector((0, 0, z)) for x, z in outl])
        col = vary("White", 0.05)
        f.face(o1, col)
        f.face(list(reversed(o0)), lin(col, 0.8))
        for k in (1, 2, 3, 4):
            q = (k + 1) % 5
            f.face((o1[k], o0[k], o0[q], o1[q]), lin(col, 0.8 if k in (1, 4) else 1.0))
    out.append(f.done(label="pickets"))
    for z, m, rr in ((0.14, "Red", 0.028), (0.28, "Red", 0.028), (0.315, "Snow", 0.036)):
        out.append(tube(m, [p + Vector((0, 0, z)) for p in pts], rr, segs=5))
    for s in (-1, 1):
        x = s * ring * math.sin(gap)
        out.append(cane((x, -ring * math.cos(gap), 0), 1.0, 0.07, 0 if s < 0 else math.pi, segs=8))
        out += [ico("Green", (x + q * 0.09, -ring * math.cos(gap) - 0.07, 0.62), 0.1, 1, (1.1, 0.5, 0.7)) for q in (-1, 1)]
    # light: the star, the presents, and colour among the boughs
    light((0, -0.75, 8.5), 130.0, 0.25, "#ffd873")
    for a, e in ((-2.55, 42), (-1.57, 60), (-0.6, 42)):
        light((math.cos(a) * 2.85, math.sin(a) * 2.85, 0.95), e, 0.2)
    for i, (a, z) in enumerate(((-2.4, 2.4), (-1.2, 2.7), (-0.4, 3.3), (-1.9, 3.9), (-1.0, 4.7), (-2.3, 5.4), (-1.3, 6.3), (-0.4, 5.5))):
        r = 2.35 * (1 - (z - 1.0) / 6.9) ** 0.9 + 0.75
        light((math.cos(a) * r, math.sin(a) * r, z + 0.35), 32.0, 0.15, ("#ffb765", "#ff7fae", "#ffb765", "#7fb6ff", "#ffb765", "#ffd25a", "#ffb765", "#ff8a70")[i])
    return out


# ---------------------------------------------------------------- church
def rubble(w, h, count, loc, facing=0.0, m=("StoneLight", "StoneDark", "Stone"), size=(0.2, 0.12), taken=()):
    """Scattered raised stones or bricks on a wall that is w wide and h high, with its bottom centre at loc."""
    sh = Sheet(sharp=20)
    for _ in range(count):
        bw = size[0] * rng.uniform(0.8, 1.3)
        z = (round(rng.uniform(0.1, h - 0.1) / (size[1] * 1.15)) + 0.5) * size[1] * 1.15
        x = rng.uniform(-w / 2 + bw * 0.6, w / 2 - bw * 0.6)
        if any(abs(x - a) < c + bw / 2 and b0 - 0.05 < z < b1 + 0.05 for a, c, b0, b1 in taken):
            continue
        for k in range(rng.choice((1, 1, 2))):
            if abs(x + k * bw * 1.08) < w / 2 - bw * 0.5:
                sh.block((x + k * bw * 1.08, 0, z), (bw, 0.028, size[1]), vary(rng.choice(m), 0.08))
    return sh.done(loc, (0, 0, facing), "stones")


def quoins(x, y, h, z0=0.3, m="StoneLight", s=0.2):
    """Alternating corner stones up a corner at x, y."""
    out, n = [], int((h - z0) / (s * 1.1))
    for k in range(n):
        long = k % 2 == 0
        out.append(chip(m, (x - math.copysign(0.06 if long else 0.0, x), y + (0.0 if long else 0.06), z0 + (k + 0.5) * s * 1.1), (s * (1.5 if long else 1.0), s * (1.0 if long else 1.5), s), 0.025))
    return out


def clock(loc, r=0.42, facing=0.0, hour=11.9):
    """A lit clock face, five minutes before midnight."""
    face = Sheet("Glow")
    ring = face.add([(math.cos(-TAU * k / 20) * r, -0.02, math.sin(-TAU * k / 20) * r) for k in range(20)])
    face.fan(face.add([(0, -0.02, 0)])[0], ring, lin("GlowWhite", 1.05), lin("GlowWarm", 0.55), under=True)
    out = [face.done(label="clock"), torus("Gold", (0, -0.03, 0), r * 1.06, r * 0.13, (math.pi / 2, 0, 0), 20, 6)]
    marks = Sheet("Satin")
    for k in range(12):
        a = TAU * k / 12
        big = k % 3 == 0
        c, l, w = Vector((math.sin(a), 0, math.cos(a))), r * (0.2 if big else 0.12), r * (0.05 if big else 0.032)
        s, y = Vector((math.cos(a), 0, -math.sin(a))), Vector((0, -0.035, 0))
        p = [c * (r * 0.88 - l) - s * w + y, c * (r * 0.88 - l) + s * w + y, c * r * 0.88 + s * w + y, c * r * 0.88 - s * w + y]
        marks.poly(p, "Coal")
    for turn, l, w in ((hour / 12, 0.48, 0.055), (hour % 1, 0.74, 0.038)):
        a = TAU * turn
        c, s, y = Vector((math.sin(a), 0, math.cos(a))) * r, Vector((math.cos(a), 0, -math.sin(a))) * r, Vector((0, -0.05, 0))
        marks.poly([-c * 0.14 - s * w + y, -c * 0.14 + s * w + y, c * l + s * w * 0.4 + y, c * l - s * w * 0.4 + y], "Coal")
    out += [marks.done(label="hands"), ico("Gold", (0, -0.06, 0), r * 0.09, 1)]
    return move(out, loc, (0, 0, facing))


def bell(loc, r=0.26):
    x, y, z = loc
    return [lathe("Gold", [(r, 0), (r * 1.04, r * 0.12), (r * 0.76, r * 0.5), (r * 0.62, r * 1.2), (r * 0.42, r * 1.55), (0, r * 1.68)], loc, 16), ico("Brass", (x, y, z - r * 0.08), r * 0.26, 1),
            cyl("WoodDark", (x, y, z + r * 1.8), 0.05, r * 4.4, 6, rot=(0, math.pi / 2, 0))]


@asset()
def church():
    out = []
    nx, ny, nw, nd, nh, rise = 0.52, 0.40, 2.16, 3.55, 2.30, 1.62
    fy = ny - nd / 2
    out += [chip("StoneDark", (nx, ny, 0.14), (nw + 0.2, nd + 0.2, 0.36), 0.05), chip("Stone", (nx, ny, nh / 2 + 0.1), (nw, nd, nh), 0.04)]
    out += [prism("Stone", [(-nw / 2, 0), (nw / 2, 0), (0, rise)], 0.24, (nx, ny + s * (nd / 2 - 0.12), nh + 0.08), bevel=0) for s in (-1, 1)]
    out += move(roof(nd - 0.1, nw, nh + 0.06, rise, "RoofBlue", over=0.17, ends=0.05, snow=0.19, rows=3, tile=0.25, reach=0.36, cover=0.80, both=True, ice=False, nf=6), (nx, ny + 0.05, 0), (0, 0, math.pi / 2))
    # a stone coping up the front gable, with snow on it
    ang = math.atan2(rise, nw / 2)
    for s in (-1, 1):
        l = math.hypot(nw / 2 + 0.16, rise + 0.16 * rise / (nw / 2))
        cx, cz = nx + s * (nw / 2 + 0.16) / 2, nh + 0.08 + rise / 2 - 0.05
        out.append(chip("StoneLight", (cx, fy - 0.02, cz + 0.14), (l, 0.26, 0.16), 0.03, (0, s * ang, 0)))
        out.append(chip("Snow", (cx, fy - 0.03, cz + 0.27), (l * 0.98, 0.25, 0.13), 0.05, (0, s * ang, 0)))
    out += [chip("StoneLight", (nx, fy - 0.03, nh + rise + 0.2), (0.24, 0.27, 0.3), 0.04), cushion((nx, fy - 0.03, nh + rise + 0.34), 0.32, 0.34, 0.16)]
    # the great window
    gx = nx + 0.16
    out += stained((gx, fy - 0.01, 0.98), 1.02, 1.92, cells=(8, 15), t=0.12, picture=True)
    out.append(rubble(nw, nh, 90, (nx, fy, 0.25), taken=((gx - nx, 0.66, 0.4, 3.2),)))
    out.append(rubble(nw * 0.5, 0.8, 16, (nx, fy, nh + 0.35), size=(0.17, 0.11), taken=((gx - nx, 0.36, 0, 0.62),)))
    # sides: windows between buttresses
    for s in (-1, 1):
        for k, y in enumerate((-0.55, 0.6, 1.72)):
            if s < 0 and k == 0:
                continue
            out += stained((nx + s * nw / 2, y - 0.28 * (k == 0), 0.85), 0.42, 1.12, s * math.pi / 2, cells=(2, 6), t=0.07)
        for y in (-0.22, 1.15, 2.1):
            out += [chip("StoneLight", (nx + s * (nw / 2 + 0.07), y, 0.85), (0.3, 0.26, 1.7), 0.04, taper=0.85), cushion((nx + s * (nw / 2 + 0.07), y, 1.69), 0.32, 0.3, 0.16)]
        out.append(rubble(nd, nh, 18, (nx + s * nw / 2, ny, 0.2), s * math.pi / 2))
    out += quoins(nx + nw / 2 - 0.05, fy + 0.04, nh)
    # tower
    tx, ty, tw, th = -0.98, -1.28, 1.34, 4.72
    front = ty - tw / 2
    out += [chip("StoneDark", (tx, ty, 0.16), (tw + 0.26, tw + 0.26, 0.4), 0.05), chip("Stone", (tx, ty, th / 2), (tw, tw, th), 0.04)]
    for z, extra in ((2.18, 0.14), (3.42, 0.12), (4.74, 0.24)):
        out.append(chip("StoneLight", (tx, ty, z), (tw + extra, tw + extra, 0.13), 0.035))
        out.append(cushion((tx, ty, z + 0.05), tw + extra + 0.02, tw + extra + 0.02, 0.12, 12))
    for s in (-1, 1):
        out += quoins(tx + s * (tw / 2 - 0.05), front + 0.04, 2.1, 0.42) + quoins(tx + s * (tw / 2 - 0.05), front + 0.04, 3.34, 2.28) + quoins(tx + s * (tw / 2 - 0.05), front + 0.04, 4.62, 3.54)
    out += arch_door((tx, front - 0.01, 0.14), 0.72, 1.36, color="Wood", t=0.14, arch="point", wreath_r=0.17)
    out += stained((tx, front, 2.42), 0.36, 0.84, cells=(2, 5), t=0.07)
    out += clock((tx, front - 0.02, 4.06), 0.45) + clock((tx + tw / 2 + 0.02, ty, 4.06), 0.45, math.pi / 2) + clock((tx - tw / 2 - 0.02, ty, 4.06), 0.45, -math.pi / 2)
    out.append(rubble(tw, 4.3, 46, (tx, front, 0.3), taken=((0, 0.52, 0, 1.6), (0, 0.32, 1.9, 3.1), (0, 0.55, 3.2, 4.4))))
    out.append(rubble(tw, 4.3, 22, (tx + tw / 2, ty, 0.3), math.pi / 2, taken=((0, 0.55, 3.2, 4.4),)))
    # belfry: four open arches with the bell in the middle
    bz, bw, bh = 4.80, 1.22, 1.02
    a, hs = 0.36, 0.50
    arch = [(-bw / 2, 0), (-a, 0), (-a, hs)] + [(-a * math.cos(t), hs + a * 0.95 * math.sin(t)) for t in (0.45, 0.9, 1.3, 1.84, 2.24, 2.69)] + [(a, hs), (a, 0), (bw / 2, 0), (bw / 2, bh), (-bw / 2, bh)]
    for k in range(4):
        r = k * math.pi / 2
        out += move([prism("Stone", arch, 0.17, (0, -bw / 2 + 0.085, 0), bevel=0)] + [chip("StoneLight", (s * (bw / 2 - 0.03), -bw / 2 + 0.03, bh / 2), (0.2, 0.2, bh), 0.03) for s in (-1,)], (tx, ty, bz), (0, 0, r))
    out += bell((tx, ty, bz + 0.22), 0.30)
    out.append(chip("StoneDark", (tx, ty, bz + 0.03), (bw - 0.1, bw - 0.1, 0.06), 0))
    out += [chip("StoneLight", (tx, ty, bz + bh + 0.05), (bw + 0.34, bw + 0.34, 0.15), 0.035), cushion((tx, ty, bz + bh + 0.1), bw + 0.36, bw + 0.36, 0.14, 12)]
    sz = bz + bh + 0.08
    out += [cone("StoneLight", (tx + s * 0.68, ty + q * 0.68, sz + 0.30), 0.12, 0.46, 6) for s in (-1, 1) for q in (-1, 1)]
    out += [ico("Snow", (tx + s * 0.68, ty + q * 0.68, sz + 0.52), 0.085, 1, (1, 1, 1.3)) for s in (-1, 1) for q in (-1, 1)]
    # spire
    def spire(v):
        return (0.02 + 0.52 * v + 0.27 * v ** 5, 1.66 * (1 - v))
    out += [scale_cone("RoofBlue", (tx, ty, sz), spire, 9, 8), snow_cone((tx, ty, sz), spire, 0.0, 0.52, 0.075, lobes=4, segs=18, rings=5, wave=0.17)]
    out += [ico("Gold", (tx, ty, sz + 1.76), 0.085, 2), cyl("Gold", (tx, ty, sz + 1.84), 0.022, 0.3, 6), star("Gold", (tx, ty, sz + 1.99), 0.155, depth=0.07)]
    # warm corners: lanterns by the door, a garland over it, drifts
    for s in (-1, 1):
        out += hung_lantern((tx + s * 0.62, front - 0.13, 1.52), 0.8)
    out += [drift((-1.52, -1.94, 0), 0.32, 0.28), drift((-0.05, -1.78, 0), 0.55, 0.32), drift((1.40, -1.50, 0), 0.42, 0.36), drift((1.58, 1.2, 0), 0.3, 0.32, 1.6), drift((-0.7, 1.9, 0), 0.45, 0.34, 1.2)]
    light((tx, front - 0.55, 1.35), 30.0, 0.1)
    light((gx, fy - 0.75, 1.75), 26.0, 0.3, "#ff9d8a")
    light((gx, fy - 0.6, 0.9), 16.0, 0.3, "#8fb4ff")
    light((tx, front - 0.55, 4.05), 20.0, 0.2, "#ffdca0")
    light((tx - 0.1, ty - 0.42, bz + 0.18), 16.0, 0.08)
    light((nx + nw / 2 + 0.6, 0.4, 1.4), 16.0, 0.3, "#c79bff")
    return out


def hung_lantern(loc, k=1.0, glow="GlowWarm", bracket=True):
    """A small iron lantern on a wall that faces -Y, hanging at loc."""
    x, y, z = loc
    out = [lathe(glow, [(0.045 * k, 0), (0.06 * k, 0.13 * k), (0.05 * k, 0.14 * k)], (x, y, z), 6), lathe("Iron", [(0.06 * k, -0.03 * k), (0.06 * k, 0.005)], (x, y, z), 6),
           lathe("Iron", [(0.09 * k, 0.13 * k), (0.03 * k, 0.2 * k), (0.0, 0.23 * k)], (x, y, z), 6), ico("Snow", (x, y, z + 0.19 * k), 0.06 * k, 1, (1.1, 1.1, 0.7))]
    if bracket:
        out.append(chip("Iron", (x, y + 0.06, z + 0.26 * k), (0.035, 0.18, 0.035), 0))
    return out


# ---------------------------------------------------------------- inn
def studs(x0, x1, z0, z1, y, n, brace=True, t=0.09, m="WoodDark"):
    """Half-timbering on a wall facing -Y: posts, a middle rail and corner braces."""
    out = [beam(m, (x0, z0), (x1, z0), y, t * 1.15), beam(m, (x0, z1), (x1, z1), y, t * 1.15)]
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        out.append(beam(m, (x + rng.uniform(-0.012, 0.012), z0), (x + rng.uniform(-0.02, 0.02), z1), y, t * (1.2 if i in (0, n) else 0.95)))
    if brace:
        for s, x in ((1, x0), (-1, x1)):
            out.append(beam(m, (x + s * 0.05, z0 + (z1 - z0) * 0.55), (x + s * (x1 - x0) / n * 0.95, z0 + 0.03), y + 0.012, t * 0.85))
    return out


def barrel(loc, r=0.2, h=0.5):
    x, y, z = loc
    return [lathe("Plank", [(r * 0.82, 0), (r * 0.98, h * 0.25), (r * 1.04, h * 0.5), (r * 0.98, h * 0.75), (r * 0.82, h)], loc, 9)] + \
           [cyl("Iron", (x, y, z + h * k), r * 1.05, 0.04, 9) for k in (0.24, 0.76)] + [cushion((x, y, z + h - 0.01), r * 1.8, r * 1.8, 0.11)]


def stack(loc, h=0.8, w=0.4, m="Brick", pots=2):
    """A chimney stack with snow and pots."""
    x, y, z = loc
    out = [chip(m, (x, y, z + h / 2), (w, w * 0.9, h), 0.03), chip("StoneLight", (x, y, z + h), (w + 0.12, w * 0.9 + 0.12, 0.10), 0.025), cushion((x, y, z + h + 0.04), w + 0.1, w * 0.9 + 0.1, 0.12)]
    for i in range(pots):
        px = x + (i - (pots - 1) / 2) * w * 0.48
        out += [cyl("Copper", (px, y, z + h + 0.17), 0.075, 0.2, 8, r2=0.06), ico("Snow", (px, y, z + h + 0.27), 0.065, 1, (1.1, 1.1, 0.6))]
    out.append(rubble(w, h, int(h * 14), (x, y - w * 0.45, z), m=("Brick", "BrickDark", "Brick"), size=(0.13, 0.07)))
    return out


def dormer(loc, wall, m, w=0.62, timber=True, snow=0.11):
    """A little gabled window on a roof slope; loc is the middle of its front, at the sill."""
    x, y, z = loc
    out = [chip(wall, (0, 0.42, 0.16), (w, 0.84, 0.66), 0.02), prism(wall, [(-w / 2, 0), (w / 2, 0), (0, w * 0.42)], 0.1, (0, 0.05, 0.47), bevel=0)]
    out += win((0, 0, -0.02), w * 0.52, 0.36, frame="White", t=0.045)
    if timber:
        out += [beam("WoodDark", (s * w * 0.46, -0.16), (s * w * 0.46, 0.48), -0.01, 0.07) for s in (-1, 1)]
    out += move(roof(0.92, w, 0, w * 0.46, m, over=0.10, ends=0.06, thick=0.06, snow=snow, rows=2, tile=0.16, reach=0.42, cover=0.76, both=True, ice=False, nu=8, nf=4), (0, 0.38, 0.47), (0, 0, math.pi / 2))
    return move(out, loc)


@asset()
def inn():
    before, out, cream = set(bpy.data.objects), [], "PlasterCream"
    # --- left wing with its gable to the front; the upper floor leans out over the lower one
    ax, aw, ad, ay = -1.38, 1.46, 2.25, 0.02
    af = ay - ad / 2
    g, u = 1.22, 1.30
    out += [chip("StoneDark", (ax, ay, 0.12), (aw + 0.08, ad + 0.1, 0.3), 0.04), chip("Brick", (ax, ay, g / 2 + 0.1), (aw - 0.08, ad - 0.05, g), 0.03),
            chip(cream, (ax, ay - 0.04, g + u / 2 + 0.05), (aw + 0.06, ad + 0.14, u), 0.03), chip("WoodDark", (ax, af - 0.05, g + 0.05), (aw + 0.14, 0.24, 0.13), 0.03)]
    uf = ay - 0.04 - (ad + 0.14) / 2
    out += [chip("Wood", (ax + (k - 2) * 0.3, af - 0.08, g - 0.05), (0.09, 0.22, 0.09), 0) for k in range(5)]
    gz, gr = g + u + 0.02, 1.16
    out.append(prism(cream, [(-aw / 2 - 0.02, 0), (aw / 2 + 0.02, 0), (0, gr)], 0.12, (ax, uf + 0.06, gz), bevel=0))
    out.append(prism(cream, [(-aw / 2 - 0.02, 0), (aw / 2 + 0.02, 0), (0, gr)], 0.12, (ax, ay + ad / 2, gz), bevel=0))
    out += studs(ax - aw / 2, ax + aw / 2, g + 0.16, gz + 0.02, uf - 0.02, 2, brace=False)
    out += [beam("WoodDark", (ax, gz), (ax, gz + gr * 0.9), uf - 0.02, 0.09), beam("WoodDark", (ax - 0.36, gz + 0.48), (ax + 0.36, gz + 0.48), uf - 0.022, 0.08)]
    out += [beam("WoodDark", (ax + s * 0.42, gz + 0.03), (ax + s * 0.10, gz + 0.46), uf - 0.018, 0.075) for s in (-1, 1)]
    out += move(roof(ad + 0.10, aw + 0.06, gz, gr, "RoofRed", over=0.17, ends=0.16, snow=0.19, rows=4, tile=0.25, reach=0.42, cover=0.76, both=True, trim="WoodDark", ice=False, nf=5), (ax, ay - 0.03, 0), (0, 0, math.pi / 2))
    out += win((ax, af + 0.02, 0.52), 0.92, 0.56, bars=(3, 1), thing="candles", t=0.06)
    out += [w for s in (-1, 1) for w in win((ax + s * 0.36, uf - 0.02, g + 0.42), 0.36, 0.52, bars=(1, 2), t=0.05)]
    # --- main range
    bx, bw, bd, by, bh = 0.36, 2.06, 1.95, 0.16, 2.60
    bf = by - bd / 2
    out += [chip("StoneDark", (bx, by, 0.12), (bw + 0.08, bd + 0.1, 0.3), 0.04), chip("Brick", (bx, by, 0.72), (bw, bd - 0.05, 1.3), 0.03), chip(cream, (bx, by, 1.98), (bw + 0.02, bd + 0.06, 1.28), 0.03)]
    out += [prism(cream, [(-bd / 2, 0), (bd / 2, 0), (0, 1.12)], 0.1, (bx + s * (bw / 2 - 0.05), by, bh), (0, 0, math.pi / 2), 0) for s in (-1, 1)]
    out += studs(bx - bw / 2 + 0.05, bx + bw / 2 - 0.04, 1.42, bh, bf - 0.045, 3)
    out += roof(bw, bd, bh, 1.12, "RoofRed", over=0.2, ends=0.14, snow=0.20, rows=4, tile=0.25, reach=0.44, cover=0.72, trim="WoodDark")
    for x in (-0.65, 0.005, 0.66):
        out += win((bx + x, bf - 0.045, 1.84), 0.38, 0.50, bars=(1, 2), t=0.05, thing="candles" if x == 0.005 else None)
    out += dormer((bx - 0.46, bf - 0.12, bh + 0.40), cream, "RoofRed") + dormer((bx + 0.50, bf - 0.12, bh + 0.40), cream, "RoofRed")
    # --- low range on the right
    cx, cw, cd, cy, ch = 1.80, 0.86, 1.65, 0.24, 1.42
    cf = cy - cd / 2
    out += [chip("StoneDark", (cx, cy, 0.12), (cw + 0.06, cd + 0.1, 0.3), 0.04), chip(cream, (cx, cy, ch / 2 + 0.1), (cw, cd, ch), 0.03)]
    out.append(prism(cream, [(-cd / 2, 0), (cd / 2, 0), (0, 0.9)], 0.1, (cx + cw / 2 - 0.05, cy, ch + 0.08), (0, 0, math.pi / 2), 0))
    out += studs(cx - cw / 2 + 0.05, cx + cw / 2 - 0.04, 0.34, ch + 0.02, cf - 0.01, 3)
    out += move(roof(cw, cd, 0, 0.9, "RoofRed", over=0.18, ends=0.12, snow=0.18, rows=3, tile=0.24, reach=0.42, cover=0.74, trim="WoodDark"), (cx, cy, ch + 0.08), (0, 0.03, 0))
    out += win((cx + 0.02, cf - 0.02, 0.62), 0.42, 0.5, bars=(1, 1), thing="tree")
    # --- the porch: posts, a snowy lean-to roof and the name board along its front
    px, pw, pf = bx + 0.02, 2.02, bf - 0.58
    out.append(chip("Stone", (px, bf - 0.3, 0.05), (pw + 0.14, 0.72, 0.14), 0.03))
    for x in (-1, -0.02, 1):
        out += [chip("WoodDark", (px + x * (pw / 2 - 0.06), pf + 0.04, 0.66), (0.10, 0.10, 1.12), 0.02), chip("Stone", (px + x * (pw / 2 - 0.06), pf + 0.04, 0.16), (0.17, 0.17, 0.18), 0.03)]
    for x0, s in ((-pw / 2 + 0.06, 1), (-0.02, -1), (-0.02, 1), (pw / 2 - 0.06, -1)):
        out.append(beam("WoodDark", (px + x0 + s * 0.03, 0.98), (px + x0 + s * 0.24, 1.20), pf + 0.04, 0.07, 0.07))
    out += [chip("RoofRed", (px, bf - 0.30, 1.55), (pw + 0.16, 0.80, 0.08), 0.02, (0.34, 0, 0)), blanket((px - pw / 2 - 0.09, bf + 0.03, 1.70), (px + pw / 2 + 0.09, bf + 0.03, 1.70), (0, -0.74, -0.25), (0, 0.05, -0.01), 0.15, 0.93, 1.0, nu=16, nf=4, nb=1, wave=0.10)]
    out += [chip("GreenDark", (px, pf - 0.10, 1.335), (pw + 0.12, 0.09, 0.31), 0.02), chip("Gold", (px, pf - 0.10, 1.335), (pw + 0.18, 0.06, 0.37), 0.02)]
    out.append(lettering("Gold", "THE SNOWED INN", (px, pf - 0.155, 1.33), 0.235, 0.05))
    out.append(spikes((px - pw / 2, pf - 0.13, 1.16), (px + pw / 2, pf - 0.13, 1.16), 9, 0.13))
    out += arch_door((px - 0.46, bf - 0.03, 0.12), 0.56, 1.0, color="Green", frame="WoodDark", t=0.07, wreath_r=0.13, step=False)
    out += win((px + 0.50, bf - 0.03, 0.46), 0.66, 0.54, bars=(2, 1), thing="tree")
    out += hung_lantern((px - 0.02, pf + 0.02, 0.86), 0.85, bracket=False)
    # --- chimneys
    out += stack((bx + bw / 2 - 0.12, by + 0.22, 2.9), 1.05, 0.42, pots=2) + stack((ax - 0.42, ay + 0.55, 3.0), 0.72, 0.34, pots=1)
    # --- the hanging sign: a cottage up to its chimney in snow, under a moon
    sx, sy = 2.10, -1.18
    out += [chip("WoodDark", (sx, sy, 1.02), (0.11, 0.11, 2.05), 0.02), chip("WoodDark", (sx - 0.24, sy, 1.90), (0.62, 0.08, 0.08), 0.015), beam("WoodDark", (sx - 0.03, 1.60), (sx - 0.26, 1.87), sy, 0.06, 0.06),
            cushion((sx, sy, 2.03), 0.19, 0.19, 0.12), cushion((sx - 0.30, sy, 1.93), 0.5, 0.12, 0.07), drift((sx, sy, 0), 0.3, 0.16)]
    q = -0.28
    out += [chip("Iron", (sx + q + s * 0.17, sy, 1.83), (0.025, 0.025, 0.12), 0) for s in (-1, 1)]
    out += [chip("Gold", (sx + q, sy, 1.50), (0.56, 0.07, 0.56), 0.02), chip("RoofBlue", (sx + q, sy, 1.50), (0.48, 0.09, 0.48), 0.01)]
    s_ = Sheet("Matte", 20)
    y0 = sy - 0.052
    s_.poly([(sx + q - 0.24, y0, 1.265), (sx + q + 0.24, y0, 1.265), (sx + q + 0.24, y0, 1.40), (sx + q + 0.1, y0, 1.455), (sx + q - 0.1, y0, 1.44), (sx + q - 0.24, y0, 1.38)], "Snow")
    s_.poly([(sx + q - 0.15, y0 - 0.006, 1.41), (sx + q + 0.15, y0 - 0.006, 1.42), (sx + q + 0.07, y0 - 0.006, 1.57), (sx + q - 0.07, y0 - 0.006, 1.57)], "Red")
    s_.poly([(sx + q + 0.03, y0 - 0.003, 1.55), (sx + q + 0.08, y0 - 0.003, 1.55), (sx + q + 0.08, y0 - 0.003, 1.64), (sx + q + 0.03, y0 - 0.003, 1.64)], "Brick")
    s_.poly([(sx + q - 0.085, y0 - 0.009, 1.55), (sx + q + 0.085, y0 - 0.009, 1.55), (sx + q + 0.05, y0 - 0.009, 1.60), (sx + q - 0.05, y0 - 0.009, 1.60)], "Snow")
    out.append(s_.done(label="signpaint"))
    out.append(cyl("GlowYellow", (sx + q - 0.14, sy - 0.045, 1.65), 0.045, 0.03, 10, rot=(math.pi / 2, 0, 0)))
    # --- fairy lights, barrels, drifts, brick texture
    out += fairy_lights([(ax - aw / 2 - 0.06, uf - 0.10, g + 0.13), (ax, uf - 0.10, g + 0.13), (ax + aw / 2 + 0.06, uf - 0.10, g + 0.13)], 0.24, 0.05, 0.046)
    ev = bh - 0.2 * 1.12 / (bd / 2)
    out += fairy_lights([(bx - bw / 2 + 0.06, bf - 0.25, ev + 0.03), (bx, bf - 0.25, ev + 0.03), (bx + bw / 2 + 0.1, bf - 0.25, ev + 0.03)], 0.24, 0.05, 0.046)
    out += fairy_lights([(cx - cw / 2 + 0.02, cf - 0.24, 1.33), (cx + cw / 2 + 0.1, cf - 0.24, 1.30)], 0.24, 0.04, 0.046)
    out += barrel((cx - 0.30, cf - 0.26, 0), 0.19, 0.46) + barrel((ax - 0.52, af - 0.24, 0), 0.18, 0.44)
    out.append(rubble(aw - 0.1, g, 26, (ax, af + 0.025, 0.2), m=("Brick", "BrickDark", "Brick"), size=(0.16, 0.08), taken=((0, 0.54, 0.2, 1.0),)))
    out.append(rubble(bw, 1.1, 24, (bx, bf + 0.02, 0.2), m=("Brick", "BrickDark", "Brick"), size=(0.16, 0.08), taken=((0.52, 0.42, 0.1, 0.95), (-0.44, 0.38, 0, 1.1))))
    out += [drift((-1.98, af - 0.05, 0), 0.34, 0.28), drift((ax + 0.62, af - 0.12, 0), 0.4, 0.2), drift((2.08, cf - 0.05, 0), 0.32, 0.26), drift((cx + 0.1, cf - 0.1, 0), 0.4, 0.16)]
    light((px - 0.02, pf - 0.18, 0.95), 26.0, 0.08)
    light((px - 0.1, pf - 0.6, 1.5), 16.0, 0.15)
    light((ax, af - 0.6, 0.95), 24.0, 0.2)
    light((ax, uf - 0.6, 2.0), 18.0, 0.2)
    light((bx + 0.2, bf - 0.7, 2.25), 18.0, 0.2)
    light((sx - 0.3, sy - 0.5, 1.75), 12.0, 0.1)
    fit(before, 0.95)
    return out


# ---------------------------------------------------------------- goods for windows, counters and carts
def loaf(p, k=1.0, turn=0.3):
    out = [ico("Ginger", (0, 0, 0.055 * k), 0.10 * k, 2, (1.55, 0.75, 0.68))]
    out += [chip("Cream", (x * k, 0, 0.115 * k), (0.022 * k, 0.09 * k, 0.02 * k), 0, (0, 0, 0.5)) for x in (-0.07, 0, 0.07)]
    return move(out, p, (0, 0, turn))


def cupcake(p, k=1.0, icing="CandyPink", case="RedDark"):
    x, y, z = p
    return [cyl(case, (x, y, z + 0.045 * k), 0.05 * k, 0.09 * k, 8, r2=0.072 * k), lathe(icing, [(0.085 * k, 0), (0.09 * k, 0.03 * k), (0.045 * k, 0.09 * k), (0, 0.12 * k)], (x, y, z + 0.085 * k), 8, sharp=80), ico("CandyRed", (x, y, z + 0.215 * k), 0.025 * k, 1)]


def tier_cake(p, k=1.0, a="Icing", b="CandyPink"):
    x, y, z = p
    out = [cyl("Silver", (x, y, z + 0.015 * k), 0.17 * k, 0.03 * k, 12)]
    for r, h0, h1, m in ((0.145, 0.03, 0.15, b), (0.10, 0.15, 0.26, a), (0.06, 0.26, 0.35, b)):
        out.append(cyl(m, (x, y, z + (h0 + h1) / 2 * k), r * k, (h1 - h0) * k, 12, 0.012))
    out += [ico("CandyRed", (x + math.cos(t) * 0.12 * k, y + math.sin(t) * 0.12 * k, z + 0.16 * k), 0.022 * k, 1) for t in (3.6, 4.3, 5.0, 5.7)]
    return out + [ico("CandyRed", (x, y, z + 0.37 * k), 0.03 * k, 1)]


def ginger_man(p, k=1.0, turn=0.0):
    """A gingerbread figure standing on p, with piped icing."""
    pts = [(-0.05, 0.0), (-0.14, 0.0), (-0.155, 0.05), (-0.085, 0.16), (-0.19, 0.17), (-0.20, 0.235), (-0.07, 0.25), (-0.085, 0.31), (-0.05, 0.375), (0, 0.39)]
    outline = pts + [(-x, z) for x, z in reversed(pts[:-1])] + [(0, 0.07)]
    out = [prism("Ginger", list(reversed(outline)), 0.06, (0, 0, 0), bevel=0)]
    d = Sheet("Satin")
    for x, z in ((-0.032, 0.335), (0.032, 0.335), (0, 0.22), (0, 0.165)):
        d.block((x, -0.03, z), (0.026, 0.015, 0.026), "Choc" if z > 0.3 else "Red", cut=0.006)
    for x, z, w in ((-0.165, 0.2, 0.02), (0.165, 0.2, 0.02)):
        d.block((x, -0.03, z), (w, 0.012, 0.055), "Icing", cut=0.004)
    for s in (-1, 1):
        d.block((s * 0.10, -0.03, 0.045), (0.07, 0.012, 0.018), "Icing", cut=0.004)
    d.block((0, -0.03, 0.29), (0.05, 0.012, 0.014), "Icing", cut=0.003)
    out.append(d.done())
    return move(out, p, (0, 0, turn), k)


def ginger_house(p, k=1.0, turn=0.2):
    out = [chip("Ginger", (0, 0, 0.09), (0.26, 0.2, 0.18), 0.012), prism("Ginger", [(-0.13, 0), (0.13, 0), (0, 0.13)], 0.2, (0, 0, 0.18), bevel=0)]
    for s in (-1, 1):
        out.append(chip("Icing", (s * 0.075, 0, 0.262), (0.21, 0.25, 0.03), 0.01, (0, s * 0.79, 0)))
        out += [ico(m, (s * (0.03 + j * 0.05), -0.128, 0.31 - j * 0.052), 0.02, 1) for j, m in enumerate(("CandyRed", "GumGreen", "GumYellow"))]
    out += [chip("GlowWindow", (0, -0.1, 0.07), (0.07, 0.015, 0.1), 0), chip("Icing", (0, -0.1, 0.13), (0.1, 0.02, 0.015), 0)]
    return move(out, p, (0, 0, turn), k)


def lolly(p, k=1.0, m="CandyRed", lean=0.0):
    out = [chip("White", (0, 0, 0.11), (0.018, 0.018, 0.22), 0)]
    d = Sheet("Shiny", 30)
    for s in (-1, 1):
        ring = d.add([(math.cos(-s * TAU * j / 12) * 0.085, s * 0.018, 0.28 + math.sin(-s * TAU * j / 12) * 0.085) for j in range(12)])
        c = d.add([(0, s * 0.032, 0.28)])[0]
        for j in range(12):
            tri = (c, ring[j], ring[(j + 1) % 12])
            d.face(tri if s > 0 else tri, m if (j // 2) % 2 == 0 else "White")
    out += [d.done(), torus(m, (0, 0, 0.28), 0.085, 0.022, (math.pi / 2, 0, 0), 12, 5)]
    return move(out, p, (0, lean, 0), k)


def jar(p, m="GumGreen", k=1.0):
    """A sweet jar: heaped colour under a gold lid."""
    x, y, z = p
    out = [lathe(m, [(0.06 * k, 0), (0.075 * k, 0.02 * k), (0.075 * k, 0.13 * k), (0.05 * k, 0.165 * k)], p, 10), cyl("Gold", (x, y, z + 0.18 * k), 0.058 * k, 0.035 * k, 10), ico("Gold", (x, y, z + 0.21 * k), 0.018 * k, 1)]
    d = Sheet("Satin")
    d.block((x, y - 0.073 * k, z + 0.075 * k), (0.08 * k, 0.008, 0.055 * k), "Cream", cut=0.003)
    return out + [d.done()]


def teddy(p, k=1.0, turn=0.0, m="ChocLight", scarf="Red"):
    out = [ico(m, (0, 0, 0.12), 0.115, 2, (1, 0.9, 1.05)), ico(m, (0, -0.01, 0.30), 0.10, 2, (1.05, 0.95, 0.95)), ico("DeerLight", (0, -0.095, 0.275), 0.045, 1, (1.1, 0.7, 0.8)), ico("DeerLight", (0, -0.075, 0.125), 0.07, 1, (1, 0.6, 1.1))]
    for s in (-1, 1):
        out += [ico(m, (s * 0.078, 0, 0.385), 0.038, 1, (1, 0.6, 1)), ico(m, (s * 0.115, -0.05, 0.17), 0.045, 1, (0.8, 1.2, 1.2)), ico(m, (s * 0.085, -0.12, 0.045), 0.055, 1, (0.9, 1.4, 0.9)), ico("Coal", (s * 0.036, -0.103, 0.318), 0.013, 1)]
    out += [ico("Coal", (0, -0.13, 0.285), 0.016, 1, (1.3, 0.8, 0.9)), cyl(scarf, (0, -0.005, 0.215), 0.085, 0.045, 10), chip(scarf, (0.045, -0.095, 0.17), (0.04, 0.02, 0.09), 0)]
    return move(out, p, (0, 0, turn), k)


def drum(p, k=1.0, m="Red"):
    x, y, z = p
    out = [cyl(m, (x, y, z + 0.08 * k), 0.11 * k, 0.16 * k, 12), cyl("Cream", (x, y, z + 0.165 * k), 0.105 * k, 0.012 * k, 12)]
    out += [torus("Gold", (x, y, z + q * k), 0.112 * k, 0.014 * k, segs=12, ring=5) for q in (0.015, 0.155)]
    z_ = Sheet("Satin", 20)
    for j in range(8):
        a0, a1, a2 = (TAU * (j + q) / 8 for q in (0, 0.5, 1))
        P = [Vector((x + math.cos(a) * 0.115 * k, y + math.sin(a) * 0.115 * k, z + h * k)) for a, h in ((a0, 0.03), (a1, 0.14), (a2, 0.03))]
        up = Vector((0, 0, 0.016 * k))
        z_.poly([P[0] - up, P[1] - up, P[1] + up, P[0] + up], "White")
        z_.poly([P[1] - up, P[2] - up, P[2] + up, P[1] + up], "White")
    out.append(z_.done())
    return out + [tube("WoodLight", [(x - 0.09 * k, y - 0.03 * k, z + 0.185 * k), (x + 0.10 * k, y + (0.05 * s - 0.02) * k, z + 0.19 * k)], 0.009 * k, segs=4) for s in (-1, 1)]


def toy_block(p, k=1.0, m="Blue", face="Yellow", turn=0.2):
    s = Sheet("Satin")
    s.block((0, -0.06, 0.06), (0.075, 0.008, 0.075), face, cut=0.004)
    return move([chip(m, (0, 0, 0.06), (0.12, 0.12, 0.12), 0.012), s.done(), chip(face, (0, 0, 0.121), (0.075, 0.075, 0.008), 0)], p, (0, 0, turn), k)


def beach_ball(p, r=0.1, cols=("CandyRed", "White", "GumBlue", "White", "GumYellow", "White")):
    s, n = Sheet("Shiny", 80), len(cols) * 2
    rings = [s.add([(p[0] + math.cos(TAU * k / n) * r * math.sin(t), p[1] + math.sin(TAU * k / n) * r * math.sin(t) * math.cos(0.5) - r * math.cos(t) * math.sin(0.5), p[2] + r + r * math.cos(t) * math.cos(0.5) + math.sin(TAU * k / n) * r * math.sin(t) * math.sin(0.5)) for k in range(n)]) for t in (0.45, 1.0, 1.57, 2.14, 2.7)]
    def col(k):
        return cols[k // 2]
    for a, b in zip(rings, rings[1:]):
        for k in range(n):
            q = (k + 1) % n
            s.face((a[k], b[k], b[q], a[q]), col(k))
    s.face(rings[0], "White")
    s.face(list(reversed(rings[-1])), "White")
    return [s.done()]


def spinning_top(p, k=1.0, a="Purple", b="Gold"):
    x, y, z = p
    return [lathe(a, [(0, 0), (0.03 * k, 0.03 * k), (0.12 * k, 0.12 * k), (0.11 * k, 0.155 * k)], p, 12), lathe(b, [(0.11 * k, 0.155 * k), (0.05 * k, 0.2 * k), (0.015 * k, 0.21 * k), (0.015 * k, 0.28 * k), (0, 0.28 * k)], p, 12), torus("Yellow", (x, y, z + 0.13 * k), 0.118 * k, 0.012 * k, segs=12, ring=4)]


def teapot(p, k=1.0, m="White", trim="CandyPink", turn=0.0, segs=14):
    """A round-bellied teapot, spout to the left."""
    out = [lathe(m, [(0.10, 0), (0.12, 0.02), (0.19, 0.09), (0.205, 0.16), (0.17, 0.24), (0.10, 0.285)], (0, 0, 0), segs, sharp=80), lathe(trim, [(0.115, 0.28), (0.10, 0.31), (0.04, 0.345), (0, 0.35)], (0, 0, 0), segs, sharp=80), ico("Gold", (0, 0, 0.37), 0.032, 1),
           tube(m, [(-0.16, 0, 0.09), (-0.25, 0, 0.13), (-0.285, 0, 0.21), (-0.335, 0, 0.265)], [0.055, 0.045, 0.034, 0.03], segs=8), tube(m, [(0.17, 0, 0.22), (0.26, 0, 0.235), (0.295, 0, 0.17), (0.25, 0, 0.10), (0.175, 0, 0.085)], 0.022, segs=6)]
    out += [ico(trim, (0.2 * math.cos(a), 0.2 * math.sin(a), 0.15), 0.036, 1, (1, 1, 1)) for a in (-2.35, -1.95, -1.55, -1.15, -0.75)]
    out += [torus("Gold", (0, 0, 0.275), 0.115, 0.012, segs=segs, ring=5)]
    return move(out, p, (0, 0, turn), k)


def mug(p, k=1.0, m="Red", turn=0.0, cream=True):
    """Hot chocolate with cream and a marshmallow or two."""
    out = [lathe(m, [(0.055, 0), (0.065, 0.015), (0.065, 0.13), (0.055, 0.12)], (0, 0, 0), 9), cyl("Choc", (0, 0, 0.118), 0.055, 0.01, 9), torus(m, (0.075, 0, 0.07), 0.038, 0.014, (math.pi / 2, 0, 0), 7, 4)]
    if cream:
        out += [lathe("Icing", [(0.05, 0), (0.052, 0.02), (0.02, 0.055), (0, 0.075)], (0, 0, 0.115), 8, sharp=80), chip("CandyPink", (0.03, -0.03, 0.15), (0.03, 0.03, 0.03), 0.006)]
    return move(out, p, (0, 0, turn), k)


def pretzel(p, k=1.0, m="Gold", r=0.058):
    """A knotted pretzel, about 0.95 wide before scaling."""
    half = [(-0.19, -0.075, -0.31), (-0.09, -0.07, -0.14), (0.02, -0.05, 0.03), (0.18, -0.01, 0.24), (0.35, 0, 0.25), (0.45, 0, 0.05), (0.36, 0, -0.19), (0.17, 0, -0.34)]
    knots = half + [(0, 0, -0.38)] + [(-x, -y * 0.2 if 1 <= n <= 2 else y, z) for n, (x, y, z) in reversed(list(enumerate(half)))]
    q, pts = [Vector(c) for c in knots], []
    for n in range(len(q) - 1):  # a smooth curve through the knots
        a, b, c, d = q[max(n - 1, 0)], q[n], q[n + 1], q[min(n + 2, len(q) - 1)]
        for t in (0.0, 0.5):
            pts.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    pts.append(q[-1])
    return move([tube(m, pts, [r * (0.75 if n in (0, len(pts) - 1) else 1.0) for n in range(len(pts))], segs=7)], p, scale=k)


# ---------------------------------------------------------------- shop parts
def awning(loc, w, depth, drop, cols=("Red", "White"), stripes=10, valance=0.13, snow=True, bulge=0.05):
    """A striped shop awning fixed to a wall at loc (the middle of its top edge), falling towards -Y."""
    x, y, z = loc
    s = Sheet("Satin", 30)
    for i in range(stripes):
        a, b = x - w / 2 + w * i / stripes, x - w / 2 + w * (i + 1) / stripes
        col = lin(cols[i % 2], rng.uniform(0.96, 1.04))
        up = [(y, z), (y - depth * 0.5, z - drop * 0.5 + bulge), (y - depth, z - drop)]
        low = [(yy + 0.02, zz - 0.04) for yy, zz in up]
        for (y0, z0), (y1, z1) in zip(up, up[1:]):
            s.poly([(a, y0, z0), (a, y1, z1), (b, y1, z1), (b, y0, z0)], col)
        for (y0, z0), (y1, z1) in zip(low, low[1:]):
            s.poly([(a, y0, z0), (b, y0, z0), (b, y1, z1), (a, y1, z1)], lin(col, 0.6))
        yf, zf, m = y - depth, z - drop, (a + b) / 2
        fr = [(a, zf), (a, zf - valance * 0.62), (a + (b - a) * 0.22, zf - valance * 0.92), (m, zf - valance), (b - (b - a) * 0.22, zf - valance * 0.92), (b, zf - valance * 0.62), (b, zf)]
        s.poly([(xx, yf, zz) for xx, zz in fr], lin(col, 1.05))
        s.poly([(xx, yf + 0.03, zz) for xx, zz in reversed(fr)], lin(col, 0.6))
    for e, sg in ((x - w / 2, -1), (x + w / 2, 1)):
        q = [(e, y, z), (e, y - depth * 0.5, z - drop * 0.5 + bulge), (e, y - depth, z - drop), (e, y, z - drop)]
        s.poly(q if sg > 0 else list(reversed(q)), lin(cols[0], 0.8))
        q = [(e - sg * 0.02, b, c) for _, b, c in q]
        s.poly(q if sg < 0 else list(reversed(q)), lin(cols[0], 0.6))
    out = [s.done(label="awning")]
    if snow:
        out.append(blanket((x - w / 2 + 0.03, y + 0.01, z + 0.03), (x + w / 2 - 0.03, y + 0.01, z + 0.03), (0, -depth, -drop + 0.03), (0, 0.03, 0), 0.09, 0.60, 1.0, nf=4, nb=1, wave=0.42, lobes=max(2, round(w / 0.5)), lift=0.02))
    return out


def slab(points, z0, z1, m, shade=1.0, top=None):
    """A flat shape seen from above (counter-clockwise points) with straight sides."""
    s = Sheet(kind_of(m), 40)
    col = vary(m, 0.05)
    lo, hi = s.add([(x, y, z0) for x, y in points]), s.add([(x, y, z1) for x, y in points])
    s.loop(hi, lo, lin(col, shade), lin(col, shade * 0.8))
    s.face(hi, top or col)
    s.face(list(reversed(lo)), lin(col, 0.6))
    return s.done(label="slab")


def bow_window(loc, w=1.3, d=0.42, z0=0.40, z1=1.40, frame="White", base="Wood", goods=(), panes=5):
    """A curved shop window standing out of a wall: goods on a shelf, with a glowing room behind."""
    def arc(k):
        return [(w / 2 * k * math.cos(t), -d * k * math.sin(t)) for t in (math.pi + math.pi * i / panes for i in range(panes + 1))]
    def bow(k):
        return [(x, -abs(y)) for x, y in arc(k)]
    pts = bow(1.0)
    close = [(w / 2, 0.02), (-w / 2, 0.02)]
    out = [slab(bow(0.97) + close, 0.0, z0, base), slab(bow(1.10) + [(w * 0.55, 0.02), (-w * 0.55, 0.02)], z0 - 0.03, z0 + 0.05, frame), slab(bow(1.07) + [(w * 0.535, 0.02), (-w * 0.535, 0.02)], z1, z1 + 0.10, frame)]
    g = Sheet("Glow")
    for i in range(4):
        xa, xb = -w / 2 + w * i / 4, -w / 2 + w * (i + 1) / 4
        def tone(x, z):
            f = math.exp(-((x / (w * 0.42)) ** 2 + ((z - (z0 + z1) / 2) / (z1 - z0)) ** 2))
            return mix(lin("#ff8a2c", 0.30), lin("GlowWindow", 0.95), f)
        g.poly([(xa, -0.01, z0), (xb, -0.01, z0), (xb, -0.01, z1), (xa, -0.01, z1)], [tone(xa, z0), tone(xb, z0), tone(xb, z1), tone(xa, z1)])
    out.append(g.done(label="backglow"))
    for i, (x, y) in enumerate(pts):
        if 0 < i < panes:
            out.append(chip(frame, (x, y, (z0 + z1) / 2), (0.04, 0.04, z1 - z0), 0))
    out += [tube(frame, [(x, y, z) for x, y in pts], 0.02, segs=4) for z in (z0 + (z1 - z0) * 0.62,)]
    out.append(blanket((-w * 0.52, 0.0, z1 + 0.10), (w * 0.52, 0.0, z1 + 0.10), (0, -d * 0.8, -0.01), (0, 0.02, 0), 0.08, 1.0, 1.0, nu=10, nf=2, nb=1, wave=0.05))
    return move(out + list(flatten(goods)), loc)


SHOPS = [
    # name, walls, roof, fascia, letters, awning, door
    ("BAKERY", "PlasterCream", "RoofBrown", "RedDark", "Cream", ("CandyRed", "White"), "RedDark"),
    ("TOYS", "PlasterBlue", "RoofRed", "Blue", "Yellow", ("Yellow", "Blue"), "Red"),
    ("TEA ROOM", "PlasterPink", "RoofGreen", "Teal", "White", ("Teal", "White"), "Teal"),
]


@asset()
def shop(v=0):
    """0 bakery, 1 toy shop, 2 tea room."""
    name, wall, tiles, board, letters, stripe, dcol = SHOPS[v % 3]
    before = set(bpy.data.objects)
    w, d, h = 2.42, 1.86, 2.28
    f, side = -d / 2 + 0.12, (-1, 1, -1)[v % 3]
    y = 0.12
    out = [chip("StoneDark", (0, y, 0.10), (w + 0.12, d + 0.12, 0.26), 0.04), chip(wall, (0, y, h / 2 + 0.08), (w, d, h), 0.04)]
    out += [chip("White", (s * (w / 2 - 0.05), f - 0.02, 0.93), (0.16, 0.10, 1.66), 0.02) for s in (-1, 1)]
    wx = side * 0.42
    # goods in the window
    zf = 0.45
    if v % 3 == 0:
        goods = [tier_cake((0.02, -0.2, zf), 1.2), loaf((-0.40, -0.2, zf), 1.05), loaf((-0.33, -0.12, zf + 0.12), 0.9, -0.4), ginger_man((0.27, -0.27, zf), 0.85, 0.15), cupcake((0.44, -0.18, zf), 1.0), cupcake((-0.18, -0.30, zf), 1.0, "Mint")]
        goods += [loaf((x, -0.06, zf + 0.60), 0.8, 0.1) for x in (-0.3, 0.0, 0.3)]
    elif v % 3 == 1:
        goods = [teddy((-0.32, -0.2, zf), 1.05, 0.2), drum((0.08, -0.27, zf), 1.05), beach_ball((0.42, -0.16, zf), 0.10), toy_block((-0.04, -0.10, zf), 1.1), toy_block((0.02, -0.09, zf + 0.13), 1.0, "Red", "White", 0.5), spinning_top((0.28, -0.12, zf), 1.0)]
        goods += [teddy((0.30, -0.04, zf + 0.52), 0.7, 0, "DeerLight", "Blue"), toy_block((-0.30, -0.04, zf + 0.55), 1.1, "Green", "White")]
    else:
        goods = [teapot((-0.20, -0.22, zf), 0.85, "PlasterBlue", "White"), tier_cake((0.22, -0.20, zf), 1.15, "Icing", "Mint"), cupcake((0.44, -0.18, zf), 1.0), cupcake((-0.48, -0.12, zf), 1.0, "Icing", "Teal"), cupcake((0.03, -0.32, zf), 0.95, "CandyPink", "Purple")]
        goods += [mug((x, -0.05, zf + 0.6), 1.0, m, cream=False) for x, m in ((-0.3, "Pink"), (0, "White"), (0.3, "Yellow"))]
    out += bow_window((wx, f, 0), 1.34, 0.44, 0.40, 1.42, goods=goods, base=board)
    out += awning((wx, f - 0.02, 1.76), 1.50, 0.50, 0.22, stripe, 9, 0.12)
    # door
    dx = -side * 0.76
    out += arch_door((dx, f, 0.10), 0.56, 1.18, color=dcol, frame="White", t=0.08, bands=False, wreath_r=0.13)
    out += hung_lantern((dx + side * 0.42, f - 0.13, 1.30), 0.75)
    # name board
    out += [chip("Gold", (0, f - 0.06, 1.96), (w + 0.12, 0.08, 0.37), 0.02), chip(board, (0, f - 0.09, 1.96), (w + 0.04, 0.08, 0.30), 0.02), cushion((0, f - 0.09, 2.13), w + 0.16, 0.2, 0.09, 14)]
    out.append(lettering(letters, name, (0, f - 0.145, 1.955), 0.36 if v % 3 != 2 else 0.33, 0.05))
    if v % 3 == 0:  # a steep gable to the street with a golden pretzel
        rise = 1.30
        out += [prism(wall, [(-w / 2, 0), (w / 2, 0), (0, rise)], 0.12, (0, f + 0.06, h + 0.06), bevel=0), prism(wall, [(-w / 2, 0), (w / 2, 0), (0, rise)], 0.12, (0, y + d / 2 - 0.06, h + 0.06), bevel=0)]
        out += move(roof(d, w, h + 0.06, rise, tiles, over=0.18, ends=0.17, snow=0.19, rows=4, tile=0.24, reach=0.42, cover=0.76, both=True, trim="White", ice=False, nf=5), (0, y, 0), (0, 0, math.pi / 2))
        out += win((-0.42, f, 2.36), 0.36, 0.46, arch="round") + win((0.42, f, 2.36), 0.36, 0.46, arch="round")
        out += pretzel((0, f - 0.09, 3.04), 0.74) + [ico("Snow", (s * 0.20, f - 0.10, 3.265), 0.075, 1, (1.4, 0.8, 0.5)) for s in (-1, 1)]
        out += stack((0.62, y + 0.35, 2.9), 0.85, 0.42)
    elif v % 3 == 1:  # a stepped gable with a ball on every step
        steps, z0, sh = 4, h - 0.06, 0.30
        hw = [w / 2 + 0.06 - 0.285 * k for k in range(steps + 1)]
        line = [(hw[0], 0)]
        for k in range(steps + 1):
            line += [(hw[k], sh * (k + 1)), (hw[k + 1], sh * (k + 1))] if k < steps else [(hw[k], sh * (k + 1))]
        outline = line + [(-x, z) for x, z in reversed(line)]
        out.append(prism(wall, list(reversed(outline)), 0.24, (0, f + 0.10, z0), bevel=0.02))
        gum = ["GumYellow", "GumGreen", "CandyRed", "GumPurple"]
        for k in range(steps):
            for s in (-1, 1):
                cx = s * (hw[k] - 0.13)
                out += [chip("White", (cx, f + 0.10, z0 + sh * (k + 1) + 0.02), (0.33, 0.32, 0.07), 0.015), cushion((cx, f + 0.10, z0 + sh * (k + 1) + 0.05), 0.31, 0.32, 0.12, 8), ico(gum[k], (cx + s * 0.02, f + 0.08, z0 + sh * (k + 1) + 0.20), 0.085, 2)]
        zt = z0 + sh * (steps + 1)
        out += [chip("White", (0, f + 0.10, zt + 0.02), (0.30, 0.34, 0.07), 0.015), cushion((0, f + 0.1, zt + 0.05), 0.28, 0.32, 0.08, 8)]
        out += spinning_top((0, f + 0.08, zt + 0.04), 1.15, "CandyRed", "GumYellow")
        out += win((0, f - 0.02, 2.42), 0.50, 0.60, bars=(1, 1), shutters="Red") + [star("Yellow", (0, f - 0.03, 3.36), 0.17, depth=0.07)]
        out += [star("White", (s * 0.82, f - 0.03, 2.42), 0.10, depth=0.05) for s in (-1, 1)]
        out += move(roof(d - 0.2, w - 0.1, h + 0.02, 1.12, tiles, over=0.18, ends=0.0, snow=0.2, rows=3, tile=0.24, reach=0.36, cover=0.80, both=True, ice=False, nf=5), (0, y + 0.10, 0), (0, 0, math.pi / 2))
        out += stack((-0.62, y + 0.42, 2.85), 0.6, 0.36, pots=1)
    else:  # a long roof with a round turret and a giant teapot
        out += [prism(wall, [(-d / 2, 0), (d / 2, 0), (0, 1.0)], 0.1, (s * (w / 2 - 0.05), y, h + 0.06), (0, 0, math.pi / 2), 0) for s in (-1, 1)]
        out += move(roof(w, d, h + 0.06, 1.0, tiles, over=0.18, ends=0.12, snow=0.19, rows=3, tile=0.24, reach=0.42, cover=0.74, trim="White"), (0, y, 0))
        tx, ty = 0.80, f + 0.22
        out += [cyl(wall, (tx, ty, 2.52), 0.44, 0.86, 16), cone("White", (tx, ty, 2.10), 0.18, 0.2, 16), cyl("White", (tx, ty, 2.17), 0.48, 0.09, 16), cyl("White", (tx, ty, 2.93), 0.49, 0.08, 16)]
        for a in (-0.72, 0.0, 0.72):
            out += win((tx + math.sin(a) * 0.435, ty - math.cos(a) * 0.435, 2.36), 0.23, 0.44, a, arch="round", t=0.035, bars=(1, 0), sill=False)
        def cap(q):
            return (0.02 + 0.46 * q + 0.12 * q ** 4, 0.92 * (1 - q))
        out += [scale_cone(tiles, (tx, ty, 2.95), cap, 8, 5), snow_cone((tx, ty, 2.95), cap, 0.0, 0.58, 0.08, lobes=4, segs=16, rings=4)]
        out += [ico("Gold", (tx, ty, 3.98), 0.065, 1), ico("Gold", (tx, ty, 4.07), 0.035, 1, (1, 1, 2))]
        out += dormer((-0.52, f - 0.10, h + 0.41), wall, tiles, 0.58, timber=False)
        rz = h + 0.06 + 1.0 + 0.2
        out += teapot((-0.10, y - 0.05, rz - 0.02), 1.7, "White", "CandyPink", 0.0, 16) + [cushion((-0.10, y - 0.05, rz + 0.57), 0.32, 0.3, 0.07, 8)]
        out += stack((-0.98, y + 0.35, 2.75), 0.75, 0.32, pots=1)
    # sides, lights along the board, drifts
    for s in (-1, 1):
        out += win((s * w / 2, y + 0.1, 1.0), 0.42, 0.55, s * math.pi / 2)
    out += fairy_lights([(-w / 2 - 0.08, f - 0.17, 2.24), (0, f - 0.17, 2.26), (w / 2 + 0.08, f - 0.17, 2.24)], 0.2, 0.045, 0.038)
    out += [drift((s * (w / 2 + 0.02), f - 0.02, 0), 0.34, 0.26) for s in (-1, 1)]
    light((wx, f - 0.30, 1.18), 9.0, 0.10)
    light((wx, f - 0.95, 0.85), 22.0, 0.25)
    light((dx, f - 0.5, 1.35), 16.0, 0.08)
    light((0, f - 0.6, 2.35), 18.0, 0.2)
    fit(before, 0.93)
    return out


# ---------------------------------------------------------------- market stalls
STALLS = [("COCOA", ("RedDark", "Cream"), "Choc", "Cream"), ("TOYS", ("Blue", "Yellow"), "Red", "Yellow"), ("SWEETS", ("Pink", "White"), "Purple", "White"), ("WREATHS", ("Green", "White"), "Red", "White")]


@asset()
def stall(v=0):
    """Market stalls: 0 hot chocolate, 1 toys, 2 gingerbread and sweets, 3 wreaths and baubles."""
    name, cols, board, letters = STALLS[v % 4]
    w, f, bk, top = 1.86, -0.42, 0.52, 0.84
    out = []
    s = Sheet("Matte", 30)
    n = 9
    for k in range(n):
        s.block((-w / 2 + w * (k + 0.5) / n, f, 0.42), (w / n - 0.012, 0.045, 0.78), vary(("Plank", "Red", "WoodLight", "GreenDark")[v % 4], 0.12), cut=0.012)
    out += [s.done(label="planks"), chip("WoodDark", (0, f + 0.24, 0.42), (w, 0.5, 0.8), 0), chip("WoodLight", (0, f + 0.18, top), (w + 0.16, 0.62, 0.08), 0.02)]
    out += [chip("WoodDark", (sx * (w / 2 + 0.02), yy, 1.02), (0.09, 0.09, 2.04), 0.015) for sx in (-1, 1) for yy in (f - 0.02, bk)]
    p = Sheet("Matte", 30)
    for k in range(5):
        p.block((0, bk, 0.3 + 0.33 * k), (w, 0.04, 0.32), vary("Wood", 0.12), cut=0.012)
    out += [p.done(label="back"), chip("Wood", (0, bk + 0.03, 1.0), (w, 0.03, 1.9), 0), chip("WoodLight", (0, bk - 0.12, 1.30), (w, 0.22, 0.05), 0.012)]
    # canopy: ridge along x, striped front, a dusting of snow
    rz, ey = 2.32, 0.78
    out += awning((0, 0.05, rz), 2.24, 0.80, 0.44, cols, 11, 0.15, snow=True, bulge=0.04)
    out += move(awning((0, 0.05, rz), 2.24, 0.70, 0.40, cols, 3, 0.12, snow=False), (0, 0.10, 0), (0, 0, math.pi))
    out += [tube("WoodDark", [(-1.12, 0.05, rz - 0.01), (1.12, 0.05, rz - 0.01)], 0.035, segs=6)]
    # name board standing on the ridge
    bw = 0.17 * len(name) + 0.24
    out += [chip("Gold", (0, -0.12, rz + 0.22), (bw + 0.08, 0.05, 0.34), 0.02, (-0.1, 0, 0)), chip(board, (0, -0.145, rz + 0.22), (bw, 0.05, 0.27), 0.02, (-0.1, 0, 0)), cushion((0, -0.105, rz + 0.385), bw + 0.1, 0.12, 0.08, 10),
            lettering(letters, name, (0, -0.183, rz + 0.215), 0.24, 0.04, -0.1)]
    # warm bulbs under the front edge
    line = [Vector((-1.08 + 2.16 * k / 10, f - 0.36, 1.68 - 0.05 * math.sin(math.pi * (k % 5) / 5))) for k in range(11)]
    out += [tube("Iron", line, 0.009, segs=4)] + [ico("GlowWarm", q - Vector((0, 0, 0.05)), 0.05, 1, (1, 1, 1.25)) for q in line]
    c, sh = top + 0.04, 1.325
    if v % 4 == 0:
        out += [lathe("Copper", [(0.12, 0), (0.17, 0.04), (0.18, 0.28), (0.13, 0.36), (0.05, 0.40), (0, 0.41)], (-0.62, f + 0.20, c), 14), ico("Gold", (-0.62, f + 0.20, c + 0.44), 0.04, 1), torus("Gold", (-0.62, f + 0.20, c + 0.10), 0.178, 0.015, segs=14, ring=5),
                tube("Gold", [(-0.62, f + 0.02, c + 0.10), (-0.62, f - 0.05, c + 0.10), (-0.62, f - 0.05, c + 0.05)], 0.018, segs=5)]
        out += [mug(q, 1.25, m, t) for q, m, t in (((-0.28, f + 0.05, c), "Red", 0.3), ((-0.05, f + 0.16, c), "Green", -0.4), ((0.16, f + 0.02, c), "Blue", 0.2), ((0.40, f + 0.15, c), "Red", 0.0), ((0.62, f + 0.03, c), "White", 0.6))]
        out += jar((0.80, f + 0.18, c), "Icing", 1.2) + [mug((x, bk - 0.12, sh), 1.05, m, cream=False) for x, m in ((-0.45, "White"), (0.05, "Red"))] + jar((0.6, bk - 0.12, sh), "Choc", 1.3)
        # a giant mug on the roof end
        out += move(mug((0, 0, 0), 2.7, "Red"), (0.86, -0.12, rz - 0.06), (0, 0.06, 0))
    elif v % 4 == 1:
        out += [teddy((-0.66, f + 0.12, c), 1.1, 0.2), drum((-0.30, f + 0.05, c), 1.1), spinning_top((-0.02, f + 0.06, c), 1.1), beach_ball((0.27, f + 0.10, c), 0.115), toy_block((0.52, f + 0.05, c), 1.15), toy_block((0.67, f + 0.14, c), 1.1, "Red", "White", 0.6), toy_block((0.60, f + 0.10, c + 0.135), 1.1, "Green", "Yellow", 0.1)]
        out += [teddy((-0.45, bk - 0.12, sh), 0.85, 0, "DeerLight", "Green"), beach_ball((0.62, bk - 0.12, sh), 0.09, ("Green", "White") * 3)]
        out += teddy((0.80, -0.10, rz - 0.06), 1.0, -0.2)
    elif v % 4 == 2:
        out += [ginger_house((-0.60, f + 0.10, c), 1.35), ginger_man((-0.22, f + 0.05, c), 0.95, 0.1), ginger_man((0.05, f + 0.09, c), 0.95, -0.1), jar((0.32, f + 0.04, c), "GumGreen", 1.25), jar((0.52, f + 0.12, c), "CandyPink", 1.25), jar((0.72, f + 0.03, c), "GumYellow", 1.25)]
        out += [jar((-0.7 + 0.24 * k, bk - 0.12, sh), m, 1.2) for k, m in enumerate(("GumPurple", "GumBlue"))] + [lolly((0.36 + 0.18 * k, bk - 0.12, sh), 1.0, m, 0.1 * (k - 1)) for k, m in enumerate(("CandyRed", "GumGreen", "GumPurple"))]
        out += lolly((-0.90, -0.10, rz - 0.12), 1.9, "CandyRed", -0.12) + lolly((0.90, -0.10, rz - 0.12), 1.9, "GumGreen", 0.12)
    else:
        out += [w_ for x, r in ((-0.62, 0.17), (0.0, 0.2), (0.62, 0.17)) for w_ in small_wreath((x, bk - 0.09, 1.58), r)]
        for j, x in enumerate((-0.58, 0.02, 0.60)):
            out.append(chip("Plank", (x, f + 0.10, c + 0.05), (0.50, 0.34, 0.11), 0.012))
            for q in range(6):
                out += globe((x - 0.16 + 0.16 * (q % 3), f + 0.02 + 0.16 * (q // 3), c + 0.15), 0.078, ("CandyRed", "Gold", "GumBlue", "CandyPink", "Silver", "GumGreen")[(q + j * 2) % 6], 7, cap=False)
        out += small_wreath((-0.72, f - 0.05, 0.46), 0.19) + small_wreath((0.72, f - 0.05, 0.46), 0.19)
        out += [cone("Pine", (x, bk - 0.12, sh + 0.13), 0.09, 0.24, 8) for x in (-0.32, 0.32)]
    if v % 4 != 3:
        out += garland([(-w / 2, f - 0.05, 0.74), (0, f - 0.05, 0.74), (w / 2, f - 0.05, 0.74)], 0.04, 0.10, berries=False) + [ico("Red", (x, f - 0.085, 0.70 - 0.05 * (abs(x) < 0.7)), 0.03, 1) for x in (-0.75, -0.45, -0.1, 0.1, 0.45, 0.75)]
    out += [cushion((s_ * (w / 2 + 0.02), f - 0.02, 0.86), 0.17, 0.2, 0.05, 8) for s_ in (-1, 1)] + [drift((s_ * 0.95, f + 0.05, 0), 0.28, 0.16) for s_ in (-1, 1)]
    light((0, f + 0.10, 1.55), 24.0, 0.12)
    light((0, f - 0.75, 1.25), 26.0, 0.2)
    return out


@asset()
def bandstand():
    """An eight-sided bandstand with fairy lights, a bass drum and a golden horn."""
    R, n = 1.16, 8
    def at(k, r, z=0.0):
        a = TAU * (k + 0.5) / n - math.pi / 2
        return Vector((math.cos(a) * r, math.sin(a) * r, z))
    ring = lambda r: [tuple(at(k, r).xy) for k in range(n)]
    out = [slab(ring(1.36), 0.0, 0.14, "Stone"), slab(ring(1.27), 0.14, 0.40, "GreenDark"), slab(ring(1.34), 0.40, 0.47, "White", top="WoodLight")]
    out += [chip("Stone", (0, -1.32, 0.10), (0.72, 0.34, 0.2), 0.03), chip("Stone", (0, -1.22, 0.26), (0.62, 0.26, 0.16), 0.03)]
    for k in range(n):
        p, q = at(k, R, 0.47), at(k + 1, R, 0.47)
        out += [chip("White", p + Vector((0, 0, 0.76)), (0.09, 0.09, 1.52), 0.02), cyl("Red", p + Vector((0, 0, 0.5)), 0.062, 0.05, 8), cyl("Red", p + Vector((0, 0, 1.36)), 0.075, 0.06, 8)]
        if k != n - 1:  # the front side is open for the steps
            for z in (0.12, 0.44):
                out.append(tube("White", [p + Vector((0, 0, z)), q + Vector((0, 0, z))], 0.026, segs=4))
            for j in range(1, 5):
                out.append(tube("White", [p.lerp(q, j / 5) + Vector((0, 0, 0.12)), p.lerp(q, j / 5) + Vector((0, 0, 0.44))], 0.018, segs=4))
            out.append(tube("Snow", [p + Vector((0, 0, 0.475)), q + Vector((0, 0, 0.475))], 0.036, segs=5))
        out.append(tube("White", [p + Vector((0, 0, 1.46)), q + Vector((0, 0, 1.46))], 0.055, segs=4))
        for a, b in ((p, q), (q, p)):  # little curved brackets
            out.append(tube("White", [a + Vector((0, 0, 1.18)), a.lerp(b, 0.10) + Vector((0, 0, 1.32)), a.lerp(b, 0.26) + Vector((0, 0, 1.42))], 0.022, segs=4))
    def dome(v):
        return (0.05 + 1.34 * (0.62 * v + 0.38 * v ** 3) - 0.10 * math.sin(math.pi * v), 1.02 * (1 - v) ** 0.85)
    out += [scale_cone("RoofRed", (0, 0, 1.92), dome, 12, 6), snow_cone((0, 0, 1.92), dome, 0.0, 0.68, 0.10, lobes=6, segs=26, rings=5, wave=0.13)]
    out += [lathe("Gold", [(0.07, 0), (0.09, 0.05), (0.03, 0.10), (0.07, 0.18), (0.0, 0.32)], (0, 0, 2.98), 8)]
    out += fairy_lights([at(k, 1.40, 1.90) for k in range(n + 1)], 0.17, 0.07, 0.042)
    # the band left its instruments
    out += move([cyl("Red", (0, 0, 0), 0.24, 0.2, 16, rot=(math.pi / 2, 0, 0)), cyl("Cream", (0, -0.105, 0), 0.215, 0.015, 16, rot=(math.pi / 2, 0, 0)), torus("Gold", (0, -0.1, 0), 0.24, 0.022, (math.pi / 2, 0, 0), 16, 5), star("Gold", (0, -0.12, 0), 0.11, depth=0.02)], (0.38, 0.05, 0.74), (0, 0, 0.25))
    out += move([lathe("Gold", [(0.17, 0), (0.12, 0.05), (0.05, 0.16), (0.03, 0.34)], (0, 0, 0), 12), torus("Gold", (0.07, 0, 0.36), 0.075, 0.022, (math.pi / 2, 0, 0), 12, 5)], (-0.36, 0.05, 0.92), (math.pi * 0.62, 0, 0.35))
    out += [chip("WoodDark", (-0.36, 0.12, 0.60), (0.3, 0.26, 0.26), 0.02)]
    light((0, -0.25, 1.65), 40.0, 0.15)
    light((-0.9, -1.6, 1.6), 12.0, 0.2, "#ff9db0")
    light((0.9, -1.6, 1.6), 12.0, 0.2, "#9dc4ff")
    return out


# ---------------------------------------------------------------- cottages and lamp posts
HOUSES = [
    # width, depth, wall height, roof rise, walls, roof, door, shutters
    (2.5, 2.1, 1.75, 1.25, "PlasterCream", "RoofRed", "Green", "Green"),
    (2.1, 2.0, 2.25, 1.35, "PlasterBlue", "RoofBlue", "Red", None),
    (2.9, 2.2, 1.55, 1.30, "PlasterYellow", "RoofGreen", "Red", "RedDark"),
    (2.0, 1.9, 2.55, 1.20, "PlasterPink", "RoofPlum", "Teal", None),
    (2.6, 2.1, 1.80, 1.45, "PlasterGreen", "RoofBrown", "Red", "White"),
    (2.3, 2.0, 2.05, 1.30, "PlasterWhite", "RoofRed", "Blue", "Blue"),
]


@asset()
def lamp_post():
    return lamp((0, 0, 0)) + small_wreath((0, -0.05, 1.42), 0.13) + [drift((0, 0, 0), 0.30, 0.14)]


@asset()
def house(v=0):
    """A timber-framed cottage with a dormer, in six sizes and colours."""
    w, d, h, rise, wall, tiles, dcol, shutters = HOUSES[v % len(HOUSES)]
    front, side, trim = -d / 2, 0.5 if v % 2 else -0.5, "White" if v % 2 else "WoodDark"
    dx, wx = side * w * 0.42, -side * w * 0.46
    out = [chip("StoneDark", (0, 0, 0.12), (w + 0.12, d + 0.12, 0.26), 0.05), chip(wall, (0, 0, h / 2 + 0.1), (w, d, h), 0.04)]
    out += [prism(wall, [(-d / 2, 0), (d / 2, 0), (0, rise)], 0.10, (s * (w / 2 - 0.06), 0, h + 0.08), (0, 0, math.pi / 2), 0.0) for s in (-1, 1)]
    out += [beam("WoodDark", (s * (w / 2 - 0.05), 0.2), (s * (w / 2 - 0.05), h + 0.08), front - 0.01, 0.14, 0.10) for s in (-1, 1)]
    out.append(beam("WoodDark", (-w / 2, h + 0.03), (w / 2, h + 0.03), front - 0.01, 0.13, 0.10))
    out += [beam("WoodDark", (s * (w / 2 - 0.08), h * 0.62), (s * (w / 2 - 0.34), h * 0.98), front - 0.005, 0.09, 0.07) for s in (-1, 1)]
    out += arch_door((dx, front, 0.10), 0.56, 1.10, color=dcol, frame="White", t=0.08, bands=False, wreath_r=0.14)
    out += win((wx, front, 0.56), 0.55, 0.60, shutters=shutters, thing=("tree", "candles", None)[v % 3])
    if h > 2.0:  # an upper floor
        mid = max(1.38, h * 0.60)
        out.append(beam("WoodDark", (-w / 2 + 0.1, mid), (w / 2 - 0.1, mid), front - 0.005, 0.10, 0.08))
        for x in (dx, wx):
            out += win((x, front, mid + 0.15), 0.40, min(0.48, h - mid - 0.26), t=0.045)
    for s in (-1, 1):
        out += win((s * w / 2, 0.0, h * 0.55 - 0.3), 0.50, 0.58, s * math.pi / 2, shutters=shutters)
    out += roof(w, d, h + 0.08, rise, tiles, over=0.22, ends=0.19, snow=0.20, rows=4, tile=0.25, reach=0.46, cover=0.72, trim=trim)
    out += dormer((0, front - 0.12, h + 0.41), wall, tiles, 0.62, timber=v % 2 == 0)
    out += stack((-side * w * 0.5, d * 0.16, h + rise * 0.45), 0.95, 0.36, pots=1 + v % 2)
    eave = h + 0.08 - 0.22 * rise / (d / 2)
    out += fairy_lights([(-w / 2 - 0.18, front - 0.26, eave + 0.03), (0, front - 0.26, eave + 0.03), (w / 2 + 0.18, front - 0.26, eave + 0.03)], 0.2, 0.05, 0.04)
    out += [drift((s * w * 0.5, front - 0.05, 0), 0.46, 0.28) for s in (-1, 1)] + [drift((wx, front - 0.12, 0), 0.42, 0.16, 0.5)]
    light((dx, front - 0.55, 1.45), 32.0, 0.08)
    light((wx, front - 0.5, 0.95), 26.0, 0.15)
    return out


# ---------------------------------------------------------------- street furniture
def robin(p, k=1.0, turn=0.0):
    out = [ico("Bark", (0, 0.01, 0.07), 0.06, 2, (0.95, 1.15, 0.95)), ico("Red", (0, -0.03, 0.068), 0.047, 2, (0.95, 0.9, 1.0)), ico("Bark", (0, -0.012, 0.145), 0.043, 2), ico("Red", (0, -0.034, 0.133), 0.034, 1),
           chip("Bark", (0, 0.095, 0.075), (0.045, 0.10, 0.02), 0, (0.35, 0, 0)), cone("Gold", (0, -0.066, 0.148), 0.013, 0.04, 5, (math.pi / 2, 0, 0))]
    out += [ico("Coal", (s * 0.023, -0.044, 0.160), 0.009, 1) for s in (-1, 1)]
    return move(out, p, (0, 0, turn), k)


@asset()
def bridge():
    """A little humped stone footbridge, running along x."""
    L = 1.62
    def hump(x):
        return 0.10 + 0.56 * max(0.0, math.cos(math.pi * x / (2 * L))) ** 1.3
    xs = [-L + 2 * L * i / 14 for i in range(15)]
    arch = [(0.74 * math.cos(t), 0.46 * math.sin(t)) for t in (math.pi * i / 10 for i in range(11))]
    out = [prism("Stone", [(-L, -0.06)] + [(x, hump(x)) for x in xs] + [(L, -0.06), (0.74, -0.06)] + arch + [(-0.74, -0.06)], 1.26, bevel=0)]
    for s in (-1, 1):
        out.append(prism("StoneLight", [(x, hump(x) + 0.22) for x in xs] + [(x, hump(x) - 0.03) for x in reversed(xs)], 0.16, (0, s * 0.62, 0), bevel=0))
        out.append(tube("Snow", [(x, s * 0.62, hump(x) + 0.235) for x in xs], [0.085 * rng.uniform(0.85, 1.25) for _ in xs], segs=7))
    for k in range(9):  # the ring of arch stones
        t = 0.12 + (math.pi - 0.24) * k / 8
        out.append(chip("StoneLight" if k % 2 else "Stone", (0.83 * math.cos(t), -0.665, 0.55 * math.sin(t)), (0.21, 0.11, 0.235), 0.025, (0, -t, 0)))
    r = Sheet(sharp=20)
    for _ in range(170):
        x = rng.uniform(-1.5, 1.5)
        z = 0.06 + round(rng.uniform(0, 5)) * 0.105
        if z < hump(abs(x) + 0.08) - 0.04 and (x / 1.02) ** 2 + (z / 0.72) ** 2 > 1:
            r.block((x, -0.632, z), (0.17 * rng.uniform(0.8, 1.3), 0.03, 0.09), vary(rng.choice(("StoneLight", "StoneDark", "Stone")), 0.08))
    deck = Sheet(sharp=80)
    rows = [deck.add([(x, y, hump(x) + z) for y, z in ((-0.56, 0.075), (-0.24, 0.045), (0.24, 0.045), (0.56, 0.075))]) for x in xs]
    for a, b in zip(rows, rows[1:]):
        for k in range(3):
            deck.face((a[k], b[k], b[k + 1], a[k + 1]), "SnowShade" if k == 1 else "Snow")
    out += [r.done(label="stones"), deck.done(label="deck")]
    for sx in (-1, 1):
        for sy in (-1, 1):
            out += [chip("Stone", (sx * L, sy * 0.62, 0.26), (0.25, 0.25, 0.62), 0.03), chip("StoneLight", (sx * L, sy * 0.62, 0.59), (0.31, 0.31, 0.08), 0.02), cushion((sx * L, sy * 0.62, 0.62), 0.29, 0.29, 0.10, 8)]
        out += hung_lantern((sx * L, -0.62, 0.70), 1.15, bracket=False) + [drift((sx * (L - 0.05), -0.72, 0), 0.30, 0.14)]
        light((sx * (L - 0.02), -0.95, 0.86), 12.0, 0.08)
    out += [spikes((x - 0.05, -0.68, z), (x + 0.05, -0.68, z), 1, 0.2) for x, z in ((-0.42, 0.40), (-0.2, 0.46), (0.05, 0.48), (0.3, 0.44), (0.5, 0.36))]
    return out


@asset()
def fountain():
    """A two-tier fountain that froze solid while it was running."""
    out = [lathe("Stone", [(0.98, 0), (1.0, 0.06), (0.92, 0.11), (0.92, 0.33), (0.99, 0.37), (0.99, 0.46), (0.85, 0.46), (0.84, 0.28), (0, 0.28)], segs=20), lathe("Ice", [(0.86, 0.33), (0.4, 0.35), (0, 0.36)], segs=20, sharp=80)]
    out.append(lathe("StoneLight", [(0.27, 0.3), (0.21, 0.42), (0.11, 0.52), (0.10, 0.84), (0.2, 0.93), (0.55, 1.03), (0.60, 1.10), (0.5, 1.12), (0, 1.07)], segs=18))
    out.append(lathe("StoneLight", [(0.10, 1.06), (0.07, 1.18), (0.07, 1.36), (0.27, 1.45), (0.32, 1.52), (0.25, 1.54), (0, 1.5)], segs=14))
    for n, r, top, floor, reach in ((13, 0.58, 1.08, 0.35, 0.20), (8, 0.30, 1.50, 1.10, 0.10)):
        for k in range(n):
            a = TAU * (k + rng.uniform(-0.25, 0.25)) / n
            d, whole = Vector((math.cos(a), math.sin(a), 0)), k % 3 != 1
            end = floor if whole else top - (top - floor) * rng.uniform(0.35, 0.7)
            pts = [d * (r - 0.03) + Vector((0, 0, top + 0.03)), d * (r + reach * 0.25) + Vector((0, 0, top - 0.06)), d * (r + reach * 0.5) + Vector((0, 0, (top + end) / 2)), d * (r + reach * 0.6) + Vector((0, 0, end))]
            out.append(tube(rng.choice(("Ice", "IceWhite", "Ice")), pts, [0.05, 0.06, 0.045, 0.075 if whole else 0.012], segs=6))
    out += [cone("Ice", (0, 0, 1.72), 0.09, 0.44, 6), cone("IceWhite", (0.09, -0.04, 1.62), 0.055, 0.26, 5, (0.2, 0.4, 0)), cone("IceWhite", (-0.09, -0.03, 1.60), 0.05, 0.22, 5, (0.15, -0.45, 0))]
    for r, z, t, n in ((0.92, 0.47, 0.085, 22), (0.55, 1.12, 0.055, 16), (0.27, 1.54, 0.04, 10)):
        out.append(tube("Snow", [(math.cos(TAU * k / n) * r, math.sin(TAU * k / n) * r, z) for k in range(n)], [t * rng.uniform(0.75, 1.25) for _ in range(n)], closed=True, segs=6))
    out += [ico("GlowIce", (math.cos(a) * 0.66, math.sin(a) * 0.66, 0.345), 0.055, 1, (1, 1, 0.6)) for a in (3.6, 4.4, 5.1, 5.9)]
    out += [drift((math.cos(a) * 0.95, math.sin(a) * 0.95, 0), 0.34, 0.18) for a in (3.7, 5.6, 1.0)]
    light((-0.2, -0.75, 0.62), 12.0, 0.12, "#8fdcff")
    light((0.35, -0.70, 1.25), 8.0, 0.12, "#8fdcff")
    light((0, -1.35, 0.7), 12.0, 0.2, "#a9e4ff")
    return out


@asset()
def snowman():
    """A snowman in a bobble hat, with a robin on one mitten."""
    out = [ico("Snow", (0, 0, 0.32), 0.38, 3, (1.04, 1, 0.94), 0.10), ico("Snow", (0, 0, 0.74), 0.275, 3, (1.03, 1, 0.95), 0.08), ico("Snow", (0, -0.01, 1.05), 0.205, 3, (1.04, 1, 0.98), 0.05)]
    hat = [lathe("Red", [(0.205, 0), (0.205, 0.05), (0.165, 0.135), (0.085, 0.195), (0, 0.21)], segs=14, sharp=80), torus("White", (0, 0, 0.02), 0.198, 0.04, segs=14, ring=6), torus("White", (0, 0, 0.115), 0.172, 0.022, segs=14, ring=5), ico("White", (0, 0, 0.245), 0.068, 2, rough=0.4, sharp=15)]
    out += move(hat, (0.01, 0.01, 1.13), (0.12, 0.16, 0))
    out += [torus("Green", (0, 0, 0.92), 0.175, 0.055, segs=14, ring=6)]
    out += move([chip(m, (0, 0, -0.045 - 0.075 * k), (0.11, 0.045, 0.076), 0.01) for k, m in enumerate(("Green", "Yellow", "Green", "Yellow", "Green"))], (0.11, -0.245, 0.93), (0.10, 0.08, 0.2))
    out += [cone("Carrot", (0, -0.30, 1.05), 0.038, 0.22, 7, (math.pi / 2 + 0.06, 0, 0))]
    out += [ico("Coal", (s * 0.072, -0.192, 1.105), 0.026, 1) for s in (-1, 1)] + [ico("Pink", (s * 0.125, -0.168, 1.03), 0.03, 1, (1, 0.4, 0.75)) for s in (-1, 1)]
    out += [ico("Coal", (x, -0.196 + abs(x) * 0.22, 0.965 + x * x * 5.0), 0.015, 1) for x in (-0.08, -0.042, 0, 0.042, 0.08)]
    out += [ico(m, (0, -0.272 - 0.004 * k, 0.83 - 0.10 * k), 0.027, 1, (1, 0.6, 1)) for k, m in enumerate(("Red", "Red", "Red"))]
    for s in (-1, 1):
        out += [tube("Bark", [(s * 0.22, -0.03, 0.80), (s * 0.36, -0.07, 0.86), (s * 0.50, -0.10, 0.98 if s < 0 else 0.90)], 0.022, segs=5), ico("Red", (s * 0.53, -0.105, 1.03 if s < 0 else 0.93), 0.062, 2, (0.9, 0.8, 1.15)), ico("Red", (s * 0.475, -0.125, 1.03 if s < 0 else 0.93), 0.028, 1)]
    out += robin((-0.535, -0.105, 1.085), 0.95, 0.35)
    return out + [drift((0, 0, 0), 0.55, 0.13, 0.9)]


@asset()
def signpost():
    out = [chip("Wood", (0, 0, 0.86), (0.13, 0.13, 1.76), 0.025, (0, 0.03, 0)), cushion((0.03, 0, 1.73), 0.21, 0.21, 0.14, 8), drift((0, 0, 0), 0.36, 0.2)]
    for z, words, s, m, turn in ((1.49, "SUMMIT", 1, "Red", -0.14), (1.18, "VILLAGE", -1, "Green", 0.10), (0.87, "INN", 1, "Blue", 0.10)):
        l = 0.125 * len(words) + 0.34
        shape = [(-l / 2, -0.115), (l / 2 - 0.10, -0.115), (l / 2 + 0.05, 0), (l / 2 - 0.10, 0.115), (-l / 2, 0.115), (-l / 2 + 0.04, 0)]
        cx = s * (l / 2 - 0.17)
        out += move([prism(m, [(x * s, q) for x, q in shape], 0.07, (cx, -0.10, 0), bevel=0.012), lettering("White", words, (cx - s * 0.02, -0.145, -0.005), 0.185, 0.03), cushion((cx, -0.10, 0.10), l * 0.92, 0.13, 0.08, 10)], (0.02, 0, z), (0, -s * 0.05, turn))
    out += [chip("Iron", (-0.17, 0, 1.60), (0.28, 0.035, 0.035), 0)] + hung_lantern((-0.26, 0, 1.335), 1.0, bracket=False)
    light((-0.28, -0.28, 1.40), 12.0, 0.06)
    return out


@asset()
def bench():
    out = [chip("Wood", (0, y, 0.42), (1.3, 0.12, 0.05), 0.015) for y in (-0.17, -0.03, 0.11)]
    out += [chip("Wood", (0, 0.20 + 0.03 * k, 0.60 + 0.16 * k), (1.3, 0.05, 0.12), 0.015, (-0.2, 0, 0)) for k in (0, 1)]
    for x in (-0.55, 0.55):
        out += [tube("Iron", [(x, -0.20, 0), (x, -0.21, 0.42), (x, -0.22, 0.60), (x, -0.12, 0.64), (x, 0.20, 0.62)], 0.03, segs=6), tube("Iron", [(x, 0.24, 0), (x, 0.17, 0.42), (x, 0.26, 0.84)], 0.03, segs=6), tube("Iron", [(x, -0.2, 0.38), (x, 0.18, 0.38)], 0.026, segs=5)]
    return out + [cushion((0.05, -0.04, 0.44), 1.10, 0.36, 0.13, 14), cushion((0, 0.245, 0.81), 1.28, 0.13, 0.10, 14), drift((-0.5, 0.1, 0), 0.35, 0.12), drift((0.55, 0.05, 0), 0.32, 0.12)]


@asset()
def fence():
    """One section, 1.6 long along x. The rails run to both ends, so sections join up."""
    out = []
    for x in (-0.4, 0.4):
        out += [chip("Wood", (x, 0, 0.32), (0.12, 0.12, 0.84), 0.02, (rng.uniform(-0.04, 0.04), rng.uniform(-0.05, 0.05), 0)), cushion((x, 0, 0.72), 0.17, 0.17, 0.11, 8), drift((x, 0, 0), 0.24, 0.10)]
    for z, tilt in ((0.26, 0.012), (0.54, -0.012)):
        out.append(chip("Plank", (0, -0.075, z), (1.6, 0.05, 0.12), 0.015, (0, tilt, 0)))
        xs = [-0.8 + 1.6 * i / 9 for i in range(10)]
        out.append(tube("Snow", [(x, -0.075, z + 0.062 - x * tilt) for x in xs], [0.032] + [rng.uniform(0.034, 0.055) for _ in xs[2:]] + [0.032], segs=6))
    return out


@asset()
def pillar_box():
    """A red post box with a robin on it and one letter not quite posted."""
    out = [lathe("Coal", [(0.235, 0), (0.235, 0.12), (0.21, 0.14)], segs=18), lathe("Red", [(0.205, 0.12), (0.205, 0.99), (0.245, 1.01), (0.245, 1.08), (0.21, 1.14), (0.12, 1.19), (0, 1.21)], segs=18)]
    out += [chip("RedDark", (0, -0.198, 0.95), (0.27, 0.07, 0.045), 0.01), chip("Coal", (0, -0.196, 0.895), (0.20, 0.03, 0.045), 0), chip("Cream", (0.03, -0.235, 0.905), (0.15, 0.10, 0.02), 0, (0.15, 0, 0.12))]
    out += [chip("White", (0, -0.198, 0.735), (0.13, 0.03, 0.16), 0.006), chip("RedDark", (0, -0.194, 0.42), (0.19, 0.035, 0.36), 0.01), star("Gold", (0, -0.214, 0.47), 0.055, depth=0.025), ico("Gold", (0.07, -0.21, 0.34), 0.018, 1)]
    s = Sheet("Satin")
    for k in range(4):
        s.block((0, -0.212, 0.785 - 0.032 * k), (0.085 - 0.02 * (k == 3), 0.005, 0.012), "Coal", cut=0.001)
    return out + [s.done(), cushion((0, 0, 1.145), 0.47, 0.47, 0.17, 14)] + robin((0.06, -0.05, 1.30), 1.0, -0.4) + [drift((0, 0.02, 0), 0.38, 0.17)]


@asset()
def phone_box():
    """A red phone box, lit inside."""
    w, h = 0.72, 1.84
    out = [chip("RedDark", (0, 0, 0.07), (w + 0.12, w + 0.12, 0.14), 0.02), chip("Red", (0, 0, h - 0.09), (w + 0.10, w + 0.10, 0.26), 0.03), chip("Red", (0, 0, h + 0.10), (w + 0.02, w + 0.02, 0.17), 0.05, taper=0.72), chip("Red", (0, w / 2 - 0.05, 0.95), (w - 0.04, 0.06, 1.7), 0),
           cushion((0, 0, h + 0.11), w + 0.02, w + 0.02, 0.22, 14)]
    out += [chip("Red", (sx * (w / 2 - 0.045), sy * (w / 2 - 0.045), h / 2), (0.11, 0.11, h - 0.1), 0.02) for sx in (-1, 1) for sy in (-1, 1)]
    pw, z0, z1, y = w - 0.18, 0.40, h - 0.22, -(w / 2 - 0.05)
    def tone(x, z):
        return mix(lin("#ff8a2c", 0.35), lin("GlowWarm", 0.95), math.exp(-((x / 0.32) ** 2 + ((z - 1.15) / 0.62) ** 2)))
    for facing in (0, math.pi / 2, -math.pi / 2):
        g, b = Sheet("Glow"), Sheet("Satin", 30)
        for i in range(2):
            for j in range(4):
                q = [(-pw / 2 + pw * (i + a) / 2, z0 + (z1 - z0) * (j + c) / 4) for a, c in ((0, 0), (1, 0), (1, 1), (0, 1))]
                g.poly([(x, y, z) for x, z in q], [tone(x, z) for x, z in q])
        g.poly([(x, -w / 2 - 0.056, z) for x, z in ((-0.31, h - 0.155), (0.31, h - 0.155), (0.31, h - 0.025), (-0.31, h - 0.025))], lin("GlowWhite", 0.45))
        b.block((0, y, 0.27), (pw, 0.035, 0.27), "Red")
        b.block((0, y - 0.03, 0.27), (pw * 0.7, 0.015, 0.16), "RedDark")
        for x in (-0.33, 0.33):
            b.block((x * pw, y, (z0 + z1) / 2), (0.036, 0.04, z1 - z0), "Red", cut=0.006)
        for j in range(6):
            b.block((0, y, z0 + (z1 - z0) * j / 6 + 0.01), (pw, 0.04, 0.036), "Red", cut=0.006)
        out += move([g.done(label="light"), b.done(label="bars")], (0, 0, 0), (0, 0, facing))
    out += [chip("Coal", (0.02, y - 0.004, 1.06), (0.17, 0.02, 0.24), 0), chip("Coal", (0.02, y - 0.006, 1.235), (0.25, 0.025, 0.06), 0), lettering("Coal", "TELEPHONE", (0, -w / 2 - 0.062, h - 0.092), 0.108, 0.015), drift((-0.4, -0.28, 0), 0.28, 0.2), drift((0.4, -0.1, 0), 0.26, 0.24)]
    light((0, -0.85, 1.05), 22.0, 0.2)
    light((0.8, -0.1, 1.05), 10.0, 0.2)
    light((-0.8, -0.1, 1.05), 10.0, 0.2)
    return out


@asset()
def lantern():
    """A lantern standing in the snow."""
    out = [lathe("Iron", [(0.15, 0), (0.15, 0.04), (0.11, 0.06)], segs=6), lathe("GlowWarm", [(0.085, 0.055), (0.115, 0.27), (0.1, 0.28)], segs=6), lathe("Iron", [(0.165, 0.27), (0.15, 0.295), (0.06, 0.375), (0, 0.39)], segs=6), torus("Iron", (0, 0, 0.44), 0.05, 0.016, (math.pi / 2, 0, 0), 10, 5)]
    out += [chip("Iron", (math.cos(TAU * k / 6) * 0.108, math.sin(TAU * k / 6) * 0.108, 0.165), (0.024, 0.024, 0.23), 0, (0, 0, 0)) for k in range(6)]
    light((0, -0.34, 0.30), 16.0, 0.06)
    return out + [lathe("Snow", [(0.15, 0.30), (0.12, 0.345), (0.05, 0.405), (0, 0.41)], segs=9, sharp=80), drift((0, 0.03, -0.01), 0.30, 0.09)]


@asset()
def log_pile():
    logs, out, r = [], [], 0.135
    for row in range(3):
        for i in range(4 - row):
            x, z, q, y = (i - (3 - row) / 2) * r * 2.02, r + row * r * 1.74, r * rng.uniform(0.92, 1.0), rng.uniform(-0.03, 0.03)
            logs.append(cyl("Bark", (x, y, z), q, 0.72, 9, rot=(math.pi / 2, 0, 0)))
            out += [cyl(m, (x + 0.01 * (k > 0), y - 0.355 - 0.012 * k, z), q * f, 0.03, n, rot=(math.pi / 2, 0, 0)) for k, (m, f, n) in enumerate((("WoodLight", 0.86, 9), ("Plank", 0.52, 8), ("WoodLight", 0.32, 7)))]
    out += logs + [cushion((x, 0.0, z), 0.23, 0.70, 0.11, 10) for x, z in ((-0.14, 0.70), (0.14, 0.70), (-0.30, 0.455), (0.30, 0.455), (-0.44, 0.215), (0.44, 0.215))] + [chip("WoodDark", (s * 0.60, y, 0.22), (0.07, 0.07, 0.5), 0.015, (0, s * 0.10, 0)) for s in (-1, 1) for y in (-0.25, 0.25)]
    out += move([chip("WoodLight", (0, 0, 0.22), (0.045, 0.04, 0.50), 0.01), chip("Silver", (-0.07, 0, 0.0), (0.22, 0.045, 0.14), 0.012)], (0.05, -0.12, 0.84), (0, 0.8, 0.35))
    return out + [drift((0, 0, -0.01), 0.85, 0.10, 0.6)]


@asset()
def gift_pile(v=0):
    spots = ([((-0.30, 0.10, 0), (0.50, 0.42, 0.36), 0.2, 0), ((0.30, 0.10, 0), (0.44, 0.42, 0.46), -0.15, 0), ((0.02, -0.32, 0), (0.38, 0.30, 0.22), 0.1, 0), ((0.50, -0.28, 0), (0.26, 0.26, 0.24), 0.5, 0),
              ((-0.48, -0.30, 0), (0.26, 0.26, 0.30), -0.3, 1), ((-0.26, 0.10, 0.36), (0.34, 0.30, 0.24), -0.35, 0), ((0.28, 0.10, 0.46), (0.30, 0.30, 0.26), 0.3, 1)],
             [((0, 0.08, 0), (0.62, 0.52, 0.42), 0.1, 0), ((-0.50, -0.10, 0), (0.34, 0.34, 0.30), 0.4, 0), ((0.48, -0.12, 0), (0.30, 0.30, 0.40), -0.35, 0), ((0.08, -0.36, 0), (0.30, 0.24, 0.20), -0.1, 0),
              ((0.02, 0.08, 0.42), (0.46, 0.40, 0.32), -0.2, 0), ((-0.02, 0.08, 0.74), (0.32, 0.32, 0.26), 0.3, 1)])[v % 2]
    out = [drift((0, 0, -0.03), 0.95, 0.10, 0.75)]
    for i, (p, size, turn, hat) in enumerate(spots):
        paper, rib = PAPERS[(i * 3 + v * 4) % len(PAPERS)]
        out += gift((p[0], p[1], p[2] + 0.04), size, paper, rib, turn, bool(hat))
    if v % 2 == 0:
        out += teddy((0.04, -0.33, 0.26), 0.9, 0.1)
    else:
        out += beach_ball((-0.28, -0.40, 0.03), 0.12) + [cane((0.36, -0.36, 0.02), 0.62, 0.045, 0.3)]
    return out


def wheel(p, r=0.33, m="Red"):
    out = [torus(m, (0, 0, 0), r, 0.042, (math.pi / 2, 0, 0), 16, 6), cyl("Gold", (0, 0, 0), 0.07, 0.11, 8, rot=(math.pi / 2, 0, 0))]
    return move(out + [chip(m, (0, 0, 0), (0.045, 0.04, 2 * r), 0, (0, math.pi * k / 4, 0)) for k in range(4)], p)


@asset()
def handcart():
    """A painted handcart heaped with presents."""
    out = [chip("Plank", (0, 0, 0.47), (1.16, 0.64, 0.06), 0.015)] + [chip("Green", (0, s * 0.33, 0.63), (1.24, 0.055, 0.30), 0.02) for s in (-1, 1)] + [chip("Green", (s * 0.59, 0, 0.61), (0.055, 0.62, 0.26), 0.02) for s in (-1, 1)]
    out += [chip("Gold", (0, s * 0.335, 0.785), (1.30, 0.08, 0.045), 0.012) for s in (-1, 1)] + [star("Yellow", (x, -0.365, 0.62), 0.09, depth=0.03) for x in (-0.42, 0.50)]
    for s in (-1, 1):
        out += wheel((0.10, s * 0.44, 0.37)) + [tube("Wood", [(-0.5, s * 0.26, 0.48), (-0.9, s * 0.26, 0.56), (-1.08, s * 0.26, 0.64)], 0.035, segs=6), chip("Wood", (-0.5, s * 0.26, 0.24), (0.07, 0.07, 0.48), 0.012)]
    out.append(cyl("Iron", (0.10, 0, 0.37), 0.03, 0.9, 6, rot=(math.pi / 2, 0, 0)))
    for i, (p, size, t, hat) in enumerate((((-0.36, 0.05, 0.5), (0.36, 0.40, 0.36), 0.1, 0), ((0.06, 0.08, 0.5), (0.40, 0.40, 0.48), -0.12, 0), ((0.42, 0.02, 0.5), (0.28, 0.40, 0.33), 0.08, 0), ((-0.33, 0.06, 0.86), (0.30, 0.28, 0.24), -0.3, 0), ((0.08, 0.06, 0.98), (0.30, 0.30, 0.26), 0.2, 1), ((0.42, 0.04, 0.83), (0.24, 0.26, 0.20), 0.4, 0))):
        paper, rib = PAPERS[(i * 3 + 1) % len(PAPERS)]
        out += gift(p, size, paper, rib, t, bool(hat))
    out += teddy((-0.13, -0.22, 0.60), 0.85, 0.15) + garland([(-0.60, -0.38, 0.78), (0.0, -0.38, 0.78), (0.60, -0.38, 0.78)], 0.036, 0.08)
    out += hung_lantern((0.70, -0.28, 0.56), 0.95) + [drift((0.1, -0.44, 0), 0.26, 0.08), drift((-0.45, 0.1, 0), 0.4, 0.08)]
    light((0.72, -0.62, 0.70), 12.0, 0.06)
    move([o for o in flatten(out)] + [o for o in bpy.data.objects if o.type == "LIGHT" and o not in out and (o.location - Vector((0.72, -0.62, 0.70))).length < 1e-4], (0.20, 0, 0))
    return out


@asset()
def sledge():
    """A wooden sledge with a tartan blanket."""
    out = []
    for y in (-0.24, 0.24):
        out.append(tube("Red", [(-0.62, y, 0.045), (0.0, y, 0.045), (0.38, y, 0.05), (0.56, y, 0.12), (0.64, y, 0.25), (0.56, y, 0.35), (0.46, y, 0.33)], 0.035, segs=7))
        out += [chip("Red", (x, y, 0.15), (0.06, 0.05, 0.22), 0.01) for x in (-0.45, 0.0, 0.36)]
    out += [chip("WoodLight", (-0.03, y, 0.275), (1.14, 0.165, 0.05), 0.015) for y in (-0.20, 0, 0.20)] + [chip("Wood", (x, 0, 0.24), (0.07, 0.6, 0.04), 0.01) for x in (-0.45, 0.36)]
    thread = [("Red", 3.0), ("GreenDark", 2.0), ("Red", 1.0), ("Yellow", 0.6), ("Red", 1.0), ("GreenDark", 2.0)] * 2
    def spread(a, b):
        total, x, res = sum(t[1] for t in thread), 0, [a]
        for t in thread:
            x += t[1]
            res.append(a + (b - a) * x / total)
        return res
    path = [(0, -0.40, 0.09), (0.18, -0.355, 0.27), (0.26, -0.29, 0.335), (0.74, 0.29, 0.335), (0.82, 0.355, 0.27), (1, 0.39, 0.12)]
    def over(q):
        for (a, y0, z0), (b, y1, z1) in zip(path, path[1:]):
            if q <= b + 1e-9:
                f = (q - a) / (b - a)
                return y0 + (y1 - y0) * f, z0 + (z1 - z0) * f
        return path[-1][1:]
    s, grid = Sheet("Matte", 50), []
    for x in spread(-0.44, 0.16):
        grid.append(s.add([(x + 0.012 * math.sin(q * 20), over(q)[0] - 0.018 * math.sin(x * 22) * (abs(q - 0.5) > 0.3), over(q)[1] + 0.008 * math.sin(x * 17 + q * 9)) for q in spread(0, 1)]))
    for i in range(12):
        for j in range(12):
            s.face((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]), mix(thread[i][0], thread[j][0], 0.5))
    out += [s.done(label="tartan")] + gift((0.33, 0.0, 0.30), (0.26, 0.30, 0.24), "White", "Green", 0.15)
    out += [tube("Cream", [(0.62, -0.24, 0.28), (0.80, -0.20, 0.10), (0.92, -0.02, 0.05), (0.80, 0.18, 0.08), (0.62, 0.24, 0.28)], 0.02, segs=5), drift((-0.35, 0, -0.02), 0.5, 0.07, 0.8)]
    return out


def flame(p, h, r, lean=(0.0, 0.0)):
    g, rings = Sheet("Glow", 80), []
    x, y, z = p
    cols = [lin("GlowYellow", 1.0), lin("GlowYellow", 0.8), lin("#ff7a1e", 0.8)]
    for f, k in ((0, 0.55), (0.28, 1.0), (0.62, 0.6)):
        rings.append(g.add([(x + lean[0] * f * f + math.cos(TAU * i / 6) * r * k, y + lean[1] * f * f + math.sin(TAU * i / 6) * r * k, z + f * h) for i in range(6)]))
    g.loop(rings[1], rings[0], cols[1], cols[0])
    g.loop(rings[2], rings[1], cols[2], cols[1])
    g.fan(g.add([(x + lean[0], y + lean[1], z + h)])[0], rings[2], lin("GlowRed", 0.7), cols[2])
    return g.done(label="flame")


@asset()
def brazier():
    """An iron basket of glowing coals to warm your hands at."""
    out = [lathe("Iron", [(0.12, 0.30), (0.25, 0.40), (0.30, 0.60), (0.33, 0.62), (0.33, 0.655), (0.27, 0.655), (0.22, 0.46), (0, 0.44)], segs=12)]
    out += [tube("Iron", [(math.cos(a) * 0.14, math.sin(a) * 0.14, 0.34), (math.cos(a) * 0.22, math.sin(a) * 0.22, 0.16), (math.cos(a) * 0.33, math.sin(a) * 0.33, 0.0)], 0.03, segs=5) for a in (-0.5, 1.57, 3.64, 4.71)]
    slots = Sheet("Glow")
    for k in range(8):
        a = -math.pi / 2 + (k - 3.5) * 0.42
        c, t = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        slots.poly([c * 0.272 - t * 0.03 + Vector((0, 0, 0.44)), c * 0.272 + t * 0.03 + Vector((0, 0, 0.44)), c * 0.300 + t * 0.035 + Vector((0, 0, 0.56)), c * 0.300 - t * 0.035 + Vector((0, 0, 0.56))], [lin("GlowRed", 0.7), lin("GlowRed", 0.7), lin("#ff7a1e", 0.8), lin("#ff7a1e", 0.8)])
    out.append(slots.done(label="slots"))
    for i in range(11):
        a, r = i * 2.4, 0.055 * i ** 0.6
        out.append(ico(("GlowRed", "Coal", "GlowRed", "GlowWindow")[i % 4], (math.cos(a) * r, math.sin(a) * r, 0.635 + rng.uniform(0, 0.03)), 0.065, 1, rough=0.3, sharp=15))
    out += [flame((0, 0, 0.66), 0.34, 0.075, (0.04, 0)), flame((-0.11, -0.05, 0.65), 0.24, 0.055, (-0.03, 0)), flame((0.11, -0.04, 0.65), 0.20, 0.05, (0.05, 0)), flame((0.02, -0.13, 0.65), 0.17, 0.045, (0.0, -0.02)), drift((0.1, 0.25, 0), 0.4, 0.08)]
    light((0, -0.12, 1.08), 34.0, 0.12, "#ff9340")
    light((0, -0.62, 0.45), 14.0, 0.12, "#ff7a30")
    return out


def pennant(p, l, h, m):
    """A waving pennant flying towards +x from the pole at p (its top corner)."""
    s, rows, n = Sheet("Satin", 50), [], 9
    for i in range(n + 1):
        f = i / n
        half, y, zc = h / 2 * (1 - 0.94 * f), 0.11 * l * math.sin(f * 5.4) * f ** 0.6, -h / 2 - 0.08 * l * f * f
        rows.append((s.add([(l * f, y - 0.018, zc - half), (l * f, y - 0.018, zc + half), (l * f, y + 0.018, zc + half), (l * f, y + 0.018, zc - half)]), lin(m, 1.0 + 0.25 * math.cos(f * 5.4))))
    for (a, ca), (b, cb) in zip(rows, rows[1:]):
        for k in range(4):
            q = (k + 1) % 4
            s.face((a[k], b[k], b[q], a[q]), [ca, cb, cb, ca])
    e = rows[-1][0]
    s.face((e[0], e[3], e[2], e[1]), m)
    return s.done(p, label="pennant")


@asset()
def flag_pole():
    out = [chip("Stone", (0, 0, 0.10), (0.42, 0.42, 0.24), 0.03), chip("StoneLight", (0, 0, 0.25), (0.28, 0.28, 0.10), 0.02), candy_tube([(0, 0, 0.26 + 0.118 * k) for k in range(23)], 0.05, ("Red", "White"), 8, 3.4, "Satin"), ico("Gold", (0, 0, 2.92), 0.085, 2)]
    out += [pennant((0.045, 0, 2.80), 1.05, 0.40, "Red"), pennant((0.045, 0, 2.32), 0.85, 0.34, "White"), pennant((0.045, 0, 1.90), 0.66, 0.28, "Red")]
    return out + [cushion((0, 0, 0.29), 0.27, 0.27, 0.08, 8), drift((0, 0, 0), 0.42, 0.15), ico("Snow", (0, 0, 2.985), 0.06, 1, (1, 1, 0.5))]


# ---------------------------------------------------------------- more nature
def mottle(o, m, k=0.14):
    """Vary the colour of every face a little."""
    me, c = o.data, np.array(lin(m), dtype=np.float32)
    data = np.ones((len(me.loops), 4), dtype=np.float32)
    for p in me.polygons:
        data[p.loop_start:p.loop_start + p.loop_total, :3] = c * (1 + rng.uniform(-k, k))
    me.color_attributes["Col"].data.foreach_set("color", data.ravel())
    return o


def drape(objs, centre, rx, ry, depth=0.09, segs=9):
    """A cap of snow that follows whatever is underneath: 5 triangles per segment."""
    pts, polys = [], []
    for o in objs:
        n = len(pts)
        pts += [v.co.copy() for v in o.data.vertices]
        polys += [tuple(i + n for i in p.vertices) for p in o.data.polygons]
    tree = BVHTree.FromPolygons(pts, polys)
    cx, cy = centre
    def top(x, y):
        hit = tree.ray_cast(Vector((x, y, 50)), Vector((0, 0, -1)))[0]
        return hit.z if hit else None
    sh, z0, reach = Sheet(sharp=88), top(cx, cy) or 0.0, []
    for k in range(segs):
        a, wob = TAU * k / segs, rng.uniform(0.84, 1.14)
        for shrink in (1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3):
            z = top(cx + math.cos(a) * rx * wob * shrink, cy + math.sin(a) * ry * wob * shrink)
            if z is not None and z > z0 - 0.8 * max(rx, ry):
                break
        reach.append((math.cos(a) * rx * wob * shrink, math.sin(a) * ry * wob * shrink))
    rings = []
    for f, t in ((0.5, 1.0), (0.84, 0.78), (1.0, -0.05)):
        rings.append(sh.add([(cx + x * f, cy + y * f, (top(cx + x * f, cy + y * f) or 0.0) + depth * t) for x, y in reach]))
    sh.fan(sh.add([(cx, cy, z0 + depth * 1.1)])[0], rings[0], "Snow", "Snow")
    sh.loop(rings[0], rings[1], "Snow", "Snow")
    sh.loop(rings[1], rings[2], "Snow", "SnowShade")
    return sh.done(label="drape")


def sprout(sh, points, radii, segs, m="Bark"):
    """Add a tapering limb to a sheet."""
    pts, up, rings = [Vector(p) for p in points], None, []
    n = len(pts)
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        up = t.orthogonal().normalized() if up is None else (up - t * up.dot(t)).normalized()
        side = t.cross(up)
        rings.append(sh.add([p + (up * math.cos(TAU * k / segs) + side * math.sin(TAU * k / segs)) * radii[i] for k in range(segs)]))
    for i in range(n - 1):
        c0, c1 = lin(m, 0.75 + 0.4 * i / n), lin(m, 0.75 + 0.4 * (i + 1) / n)
        for k in range(segs):
            q = (k + 1) % segs
            sh.face((rings[i][k], rings[i][q], rings[i + 1][q], rings[i + 1][k]), [c0, c0, c1, c1])
    sh.face(rings[-1], lin(m, 1.1))


def frost(sh, points, radii, depth=0.05):
    """Snow lying along the top of a limb."""
    pts, rows = [Vector(p) for p in points], []
    n = len(pts)
    for i, p in enumerate(pts):
        t = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]
        side = Vector((t.y, -t.x, 0))
        side = side.normalized() if side.length > 1e-4 else Vector((1, 0, 0))
        r, d = radii[i], depth * (0.3 if i in (0, n - 1) else 1.0)
        rows.append(sh.add([p + side * r * 1.05 + Vector((0, 0, r * 0.25)), p + Vector((0, 0, r + d)), p - side * r * 1.05 + Vector((0, 0, r * 0.25))]))
    for a, b in zip(rows, rows[1:]):
        sh.face((a[0], b[0], b[1], a[1]), ["SnowShade", "SnowShade", "Snow", "Snow"])
        sh.face((a[1], b[1], b[2], a[2]), ["Snow", "Snow", "SnowShade", "SnowShade"])


@asset()
def pine_lit(v=0):
    """A pine with fairy lights and a glowing star."""
    H, R, boughs = ((2.4, 0.88, (13, 11, 9, 7)), (3.2, 1.10, (13, 12, 10, 8, 6)))[v % 2]
    top = H * 0.93
    sh, _ = pine_body(top, R, boughs, 0.74)
    solid, out = BVHTree.FromPolygons(sh.v, sh.f), []
    a, z, i = -2.0, H * 0.15, 0
    while z < top * 0.95:
        r, d = R * max(0.0, 1 - z / top) ** 0.85 + 0.10, Vector((math.cos(a), math.sin(a), 0))
        start = Vector((0, 0, z + 1.6)) + d * 3
        hit = solid.ray_cast(start, (Vector((0, 0, z)) - start).normalized())[0]
        if hit and d.y < 0.75:
            out.append(ico(FAIRY[(i // 2) % 5] if i % 2 else "GlowWarm", hit + d * 0.03 + Vector((0, 0, 0.03)), 0.052, 1, (1, 1, 1.15)))
        i += 1
        a += 0.33 / r
        z += 0.46 * 0.33 / (TAU * r)
    light((-0.4, -R - 0.25, H * 0.30), 14.0, 0.15)
    light((0.35, -R * 0.65 - 0.3, H * 0.68), 10.0, 0.12, "#ff9db8")
    light((0, -0.35, H * 0.98), 10.0, 0.08, "#ffd873")
    return out + [sh.done(label="pine")] + glow_star((0, -0.01, H * 0.985), 0.17, 0.055, rim=False)


@asset()
def bare_tree(v=0):
    """A bare winter tree with snow along every branch."""
    wood, snow = Sheet(sharp=60), Sheet(sharp=88)
    bend = (0.16, -0.12)[v % 2]
    trunk = [(0, 0, -0.15), (0.02, 0, 0.12), (bend * 0.5, 0.02, 0.6), (bend * 0.3, -0.02, 1.05), (bend * 1.1, 0.0, 1.5), (bend * 1.4, 0.03, 1.95)]
    sprout(wood, trunk, [0.24, 0.15, 0.115, 0.10, 0.07, 0.03], 6)
    Z = Vector((0, 0, 1))
    for i in range(7):
        a, z = i * 2.4 + v * 1.3 + rng.uniform(-0.25, 0.25), 0.82 + 0.15 * i
        lo, hi = next((Vector(p), Vector(q)) for p, q in zip(trunk, trunk[1:]) if q[2] >= z)
        b, L = lo.lerp(hi, (z - lo.z) / (hi.z - lo.z)), rng.uniform(0.82, 1.0) - 0.055 * i
        d = Vector((math.cos(a), math.sin(a), 0))
        pts, k = [b, b + d * L * 0.36 + Z * L * 0.13, b + d * L * 0.70 + Z * L * 0.36, b + d * L * 0.94 + Z * L * 0.72], 1 - 0.05 * i
        rad = [0.065 * k, 0.05 * k, 0.036 * k, 0.02]
        sprout(wood, pts, rad, 5)
        frost(snow, pts, rad, 0.055)
        for j, turn in ((1, 0.95), (2, -0.9)):
            e = Vector((math.cos(a + turn), math.sin(a + turn), 0))
            tw = [pts[j], pts[j] + e * 0.17 * L + Z * 0.08, pts[j] + e * 0.30 * L + Z * 0.26]
            sprout(wood, tw, [0.034, 0.027, 0.018], 4)
            frost(snow, tw, [0.034, 0.027, 0.018], 0.045)
    ring = [snow.add([(math.cos(TAU * k / 8) * r, math.sin(TAU * k / 8) * r, z) for k in range(8)]) for r, z in ((0.12, 0.12), (0.26, 0.08), (0.42, -0.02))]
    snow.loop(ring[0], ring[1], "Snow")
    snow.loop(ring[1], ring[2], "Snow", "SnowShade")
    return [wood.done(label="branches"), snow.done(label="frost")]


ROCKS = [  # boulders in each: x, y, radius, stretch
    [(0, 0, 0.25, (1.0, 0.85, 0.85))],
    [(0, 0, 0.44, (1.0, 0.82, 0.9))],
    [(-0.18, 0.04, 0.46, (1.0, 0.9, 1.0)), (0.37, -0.10, 0.30, (1.0, 0.9, 0.8))],
    [(-0.30, 0.08, 0.58, (1.0, 0.85, 1.05)), (0.46, 0.0, 0.42, (1.0, 0.9, 0.85)), (0.04, -0.40, 0.25, (1.25, 0.85, 0.75))],
]


@asset()
def rock(v=0):
    group = ROCKS[v % 4]
    stones = [mottle(ico("Stone", (x, y, r * k[2] * 0.52), r, 2, k, 0.55, 18), ("Stone", "StoneDark", "StoneLight")[i], 0.16) for i, (x, y, r, k) in enumerate(group)]
    return stones + [drape(stones, (x, y + r * 0.10), r * 0.80, r * 0.66, 0.05 + 0.10 * r, 9) for x, y, r, _ in group]


@asset()
def bush(v=0):
    """A round evergreen bush with red berries."""
    clumps = ([(-0.22, 0.02, 0.27), (0.20, 0.06, 0.30), (0.02, -0.16, 0.22)], [(-0.34, 0.0, 0.26), (0.02, 0.06, 0.34), (0.36, -0.02, 0.25)])[v % 2]
    leaves = [mottle(ico("Pine", (x, y, r * 0.72), r, 2, (1.05, 1, 0.94), 0.55, 12), rng.choice(("Pine", "PineLight")), 0.3) for x, y, r in clumps]
    out = leaves + [drape(leaves, (x, y + 0.04), r * 0.78, r * 0.68, 0.075, 8) for x, y, r in clumps]
    b = Sheet("Shiny", 80)
    for i in range(13):
        x, y, r = clumps[i % 3]
        a, e, q = -math.pi / 2 + rng.uniform(-1.25, 1.25), rng.uniform(0.0, 0.75), 0.038
        p = Vector((x, y, r * 0.72)) + Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))) * r * 1.04
        ring = b.add([p + Vector((q, 0, 0)), p + Vector((0, q, 0)), p - Vector((q, 0, 0)), p - Vector((0, q, 0))])
        b.fan(b.add([p + Vector((0, 0, q))])[0], ring, lin("CandyRed", 1.2), "CandyRed")
        b.fan(b.add([p - Vector((0, 0, q))])[0], ring, lin("CandyRed", 0.6), "CandyRed", under=True)
    return out + [b.done(label="berries")]


@asset()
def stump():
    out = [lathe("Bark", [(0.31, -0.03), (0.225, 0.10), (0.205, 0.33)], segs=10, sharp=25), lathe("WoodLight", [(0.19, 0.335), (0.17, 0.35), (0, 0.352)], segs=10), lathe("Plank", [(0.125, 0.345), (0.115, 0.358), (0, 0.358)], segs=9), lathe("WoodLight", [(0.075, 0.35), (0.07, 0.365), (0, 0.365)], segs=7)]
    out += [ico("Bark", (math.cos(a) * 0.26, math.sin(a) * 0.26, 0.04), 0.10, 1, (1.1, 1.1, 0.7)) for a in (-2.4, -0.8, 1.4)]
    return out + [cushion((0.06, 0.07, 0.35), 0.30, 0.25, 0.12, 8), drift((0.05, 0.08, -0.01), 0.42, 0.13, 0.8, 9)]


if __name__ == "__main__":
    main()
