"""The map's fantasy landmarks: the summit, Sweet-Tooth Wood, Baron Humbug's crag and the mountain.
Everything here is static. See festive_lib.main() for the command line."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from festive_lib import *  # noqa: E402,F403

FRONT = (math.pi / 2, 0, 0)  # turns a lathe, disc or ring so that its top faces -Y
CANE = ["CandyRed", "CandyRed", "CandyRed", "White", "CandyRed", "White"] * 2
HUMBUG = ["HumbugPlum", "HumbugCream"]
SWEETS = ["CandyRed", "GumYellow", "GumGreen", "GumBlue", "CandyPink", "GumOrange", "GumPurple"]


# ---------------------------------------------------------------- helpers
def box(m, loc, size, bevel=0.04, rot=(0, 0, 0), taper=1.0):
    """The library's box, but small ones get a single-step bevel (44 triangles, not 108)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        k = taper if v.co.z > 0 else 1.0
        v.co = Vector((v.co.x * size[0] * k, v.co.y * size[1] * k, v.co.z * size[2]))
    b = min(bevel, min(size) * 0.45)
    if b > 0.001:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b, segments=2 if b >= 0.05 else 1, profile=0.6, affect="EDGES")
    return from_bmesh(bm, m, loc, rot)


def prism(m, outline, depth, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.03):
    """The library's prism with a single-step bevel."""
    bm, n = bmesh.new(), len(outline)
    front, back = ([bm.verts.new((x, y * depth / 2, z)) for x, z in outline] for y in (-1, 1))
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    for i in range(n):
        bm.faces.new((front[i], back[i], back[(i + 1) % n], front[(i + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.001:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, depth * 0.45), segments=1, affect="EDGES", clamp_overlap=True)
    return from_bmesh(bm, m, loc, rot)


def star(m, loc, outer, inner=None, depth=0.1, points=5, rot=(0, 0, 0)):
    ring = [(outer if i % 2 == 0 else inner or outer * 0.47, TAU * i / (points * 2) + math.pi / 2) for i in range(points * 2)]
    return prism(m, [(r * math.cos(a), r * math.sin(a)) for r, a in ring], depth, loc, rot, depth * 0.3)


def curve(points, n=12):
    """A smooth line through a few points, as n + 1 points."""
    p = [Vector(q) for q in points]
    p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
    spans, out = len(p) - 3, []
    for i in range(n + 1):
        t = i / n * spans
        k = min(int(t), spans - 1)
        t -= k
        a, b, c, d = p[k:k + 4]
        out.append((b * 2 + (c - a) * t + (a * 2 - b * 5 + c * 4 - d) * t * t + (b * 3 - a - c * 3 + d) * t ** 3) * 0.5)
    return out


def paint_faces(o, pick):
    """Crisp multi-colour paint: pick(polygon) names the palette colour of each face."""
    me = o.data
    names = [pick(p) for p in me.polygons]
    kinds = list(dict.fromkeys(kind_of(n) for n in names))
    me.materials.clear()
    for k in kinds:
        me.materials.append(material(k))
    shade = {n: (*rgb(n), 1.0) for n in set(names)}
    col = np.empty((len(me.loops), 4), dtype=np.float32)
    for p, n in zip(me.polygons, names):
        col[p.loop_start:p.loop_start + p.loop_total] = shade[n]
        p.material_index = kinds.index(kind_of(n))
    me.color_attributes["Col"].data.foreach_set("color", col.ravel())
    return o


def finish(o, kind):
    """Swap the surface (matte chocolate to shiny, say) and keep the colour."""
    o.data.materials[0] = material(kind)
    return o


def skin(rings, colours, segs, name, loc=(0, 0, 0), rot=(0, 0, 0), sharp=50, bm=None):
    """Join rings of vertices into a surface whose columns of faces take the colours in turn."""
    tag = bm.faces.layers.int.new("band")
    for x, y in zip(rings, rings[1:]):
        for k in range(segs):
            q = list(dict.fromkeys([x[k % len(x)], x[(k + 1) % len(x)], y[(k + 1) % len(y)], y[k % len(y)]]))
            if len(q) > 2:
                bm.faces.new(q)[tag] = k
    for ring in (rings[0], rings[-1]):
        if len(ring) > 2:
            bm.faces.new(ring)[tag] = 0
    o = from_bmesh(bm, colours[0], loc, rot, sharp, name)
    band = [a.value for a in o.data.attributes["band"].data]
    o.data.attributes.remove(o.data.attributes["band"])
    return paint_faces(o, lambda p: colours[band[p.index] * len(colours) // segs])


def swirl(colours, profile, segs=24, turns=0.5, loc=(0, 0, 0), rot=(0, 0, 0), squash=(1, 1, 1), pleat=0.0, sharp=50):
    """A lathe whose stripes wind around it. Stripes follow mesh edges, so they are perfectly crisp."""
    pts, run = [Vector(p) for p in profile], [0.0]
    for a, b in zip(pts, pts[1:]):
        run.append(run[-1] + (b - a).length)
    bm, rings = bmesh.new(), []
    for (r, z), s in zip(pts, run):
        if r < 1e-4:
            rings.append([bm.verts.new((0, 0, z * squash[2]))])
            continue
        ring = []
        for k in range(segs):
            a, q = TAU * (k / segs + turns * s / run[-1]), r * (1 + (pleat if k % 2 else -pleat))
            ring.append(bm.verts.new((q * math.cos(a) * squash[0], q * math.sin(a) * squash[1], z * squash[2])))
        rings.append(ring)
    return skin(rings, colours, segs, "swirl", loc, rot, sharp, bm)


def rod(colours, points, r, segs=12, twist=1.0, step=0.42):
    """A sweet stick with rounded ends and crisp stripes winding round it."""
    pts, run = [Vector(p) for p in points], [0.0]
    for a, b in zip(pts, pts[1:]):
        run.append(run[-1] + (b - a).length)
    length = run[-1]

    def at(s):
        for i in range(1, len(pts)):
            if s <= run[i] or i == len(pts) - 1:
                return pts[i - 1].lerp(pts[i], (s - run[i - 1]) / max(1e-6, run[i] - run[i - 1]))

    n = max(2, int((length - 2 * r) / (r * step)))
    cap = [(r * k, r * math.sqrt(1 - (1 - k) ** 2)) for k in (0.0, 0.12, 0.45)]
    stops = cap + [(r + (length - 2 * r) * i / n, r) for i in range(n + 1)] + [(length - s, q) for s, q in reversed(cap)]
    bm, rings, up = bmesh.new(), [], None
    for s, q in stops:
        p, t = at(s), (at(min(length, s + 0.02)) - at(max(0.0, s - 0.02))).normalized()
        up = up or t.orthogonal().normalized()
        up = (up - t * up.dot(t)).normalized()
        side = t.cross(up)
        if q < 1e-5:
            rings.append([bm.verts.new(p)])
        else:
            rings.append([bm.verts.new(p + (up * math.cos(TAU * k / segs + twist * s / r) + side * math.sin(TAU * k / segs + twist * s / r)) * q)
                          for k in range(segs)])
    return skin(rings, colours, segs, "rod", sharp=60, bm=bm)


def cane_points(loc, h, r, hook, way=1, tail=0.4):
    x, y, z = loc
    top = z + h - hook - r
    pts = [(x, y, z - 0.05), (x, y, top)]
    pts += [(x + way * hook * (1 - math.cos(math.pi * i / 12)), y, top + hook * math.sin(math.pi * i / 12)) for i in range(1, 13)]
    return pts + [(x + way * 2 * hook, y, top - hook * tail)]


def warp(objs, fn):
    """Bend finished geometry (and its lights): fn takes a point and returns where it goes."""
    for o in flatten([objs]):
        if o.type == "MESH":
            for v in o.data.vertices:
                v.co = fn(v.co)
        else:
            o.location = fn(o.location)
    return objs


def beam(m, a, b, thick=0.12, deep=None, bevel=0.03):
    """A timber from a to b."""
    a, b = Vector(a), Vector(b)
    o = box(m, (0, 0, 0), ((b - a).length, deep or thick, thick), bevel)
    x = (b - a).normalized()
    z = x.cross(Vector((0, 1, 0)) if abs(x.y) < 0.95 else Vector((1, 0, 0))).normalized()
    if z.z < 0:
        z = -z
    o.data.transform(Matrix.Translation((a + b) / 2) @ Matrix((x, z.cross(x), z)).transposed().to_4x4())
    return o


def icing(a, b, c, d, m="Icing", depth=0.10, cover=0.9, drip=0.28, drips=7, nv=9, per=6):
    """Thick icing on one roof slope with round drips that run over the eave. a-b is the ridge, d-c the eave."""
    a, b, c, d = (Vector(p) for p in (a, b, c, d))
    n = (b - a).cross(d - a).normalized()
    n = n if n.z > 0 else -n
    out_dir = Vector((n.x, n.y, 0)).normalized()
    slope, nu = (d - a).length, drips * per
    long = [rng.uniform(0.3, 1.0) for _ in range(drips)]
    bm, top, under = bmesh.new(), [], []
    for j in range(nv + 1):
        v = j / nv
        top.append([])
        under.append([])
        for i in range(nu + 1):
            u = i / nu
            k = min(int(u * drips), drips - 1)
            bulge = max(0.0, math.sin(math.pi * (u * drips - k))) ** 0.7
            far = v * (cover * slope + drip * (long[k] * bulge - 0.1))
            start, eave = a.lerp(b, u), d.lerp(c, u)
            if far <= slope:
                p, up = start.lerp(eave, far / slope), n
            else:
                p, up = eave - Vector((0, 0, far - slope)), n.lerp(out_dir, min(1.0, (far - slope) / 0.05)).normalized()
            thick = depth * (0.3 + 0.7 * math.sqrt(max(0.0, 1 - v ** 5))) * (0.35 + 0.65 * math.sqrt(max(0.0, 1 - abs(2 * u - 1) ** 16)))
            top[j].append(bm.verts.new(p + up * thick))
            under[j].append(bm.verts.new(p + up * 0.004))
    for j in range(nv):
        for i in range(nu):
            bm.faces.new((top[j][i], top[j][i + 1], top[j + 1][i + 1], top[j + 1][i]))
    rim = [(0, i) for i in range(nu + 1)] + [(j, nu) for j in range(1, nv + 1)] + [(nv, i) for i in range(nu - 1, -1, -1)] + [(j, 0) for j in range(nv - 1, 0, -1)]
    for (j, i), (j2, i2) in zip(rim, rim[1:] + rim[:1]):
        bm.faces.new((top[j][i], under[j][i], under[j2][i2], top[j2][i2]))
    keep = {under[j][i] for j, i in rim}
    bmesh.ops.delete(bm, geom=[v for row in under for v in row if v not in keep], context="VERTS")
    return from_bmesh(bm, m, sharp=70, label="icing")


def piping(points, r=0.05, m="Icing", segs=6):
    """A line of piped icing blobs."""
    out = []
    for a, b in zip(points, points[1:]):
        a, b = Vector(a), Vector(b)
        n = max(2, int((b - a).length / (r * 1.7)))
        out.append(tube(m, [a.lerp(b, i / (2 * n)) for i in range(2 * n + 1)], [r * (1.2 if i % 2 else 0.72) for i in range(2 * n + 1)], segs=segs))
    return out


def snow_hat(loc, r, h, cover=0.62, depth=0.12, segs=24, waves=7, m="Snow", rows=7):
    """A thick cap of snow on a cone roof of radius r and height h standing on loc."""
    seed, bm, rings = rng.uniform(0, 50), bmesh.new(), []
    slope = math.atan2(h, r)
    for j in range(rows + 1):
        t = j / rows
        ring = []
        for k in range(segs):
            a = TAU * k / segs
            s = t * cover * (1 + 0.09 * math.sin(waves * a + seed) * t + 0.10 * noise.noise(Vector((math.cos(a) * 2, math.sin(a) * 2, seed))))
            thick = depth * (0.15 + 0.85 * math.sqrt(max(0.0, 1 - t ** 5)))
            q = r * s + thick * math.sin(slope)
            ring.append(bm.verts.new((q * math.cos(a), q * math.sin(a), h * (1 - s) + thick * math.cos(slope) * 1.3)))
        rings.append(ring)
    tip = bm.verts.new((0, 0, h + depth * 1.5))
    for k in range(segs):
        bm.faces.new((tip, rings[0][k], rings[0][(k + 1) % segs]))
        for x, y in zip(rings, rings[1:]):
            bm.faces.new((x[k], y[k], y[(k + 1) % segs], x[(k + 1) % segs]))
    bm.faces.new(rings[-1])
    return from_bmesh(bm, m, loc, sharp=75, label="snow")


def gumdrop(loc, r, m, segs=12):
    return lathe(m, [(r * 0.94, 0), (r, 0.12 * r), (r * 0.88, 0.62 * r), (r * 0.72, 1.12 * r), (r * 0.52, 1.38 * r), (r * 0.26, 1.5 * r), (0, 1.53 * r)], loc, segs, sharp=80)


def gift(loc, size=0.4, paper="Red", ribbon="Gold", turn=0.0, tall=0.85, tilt=(0, 0)):
    """A wrapped present standing on loc."""
    s, h = size, size * tall
    out = [box(paper, (0, 0, h / 2), (s, s, h), s * 0.07), box(ribbon, (0, 0, h / 2), (s * 0.22, s * 1.05, h * 1.05), 0), box(ribbon, (0, 0, h / 2), (s * 1.05, s * 0.22, h * 1.05), 0)]
    out += [ball(ribbon, (k * s * 0.19, 0, h + s * 0.10), s * 0.19, (1.1, 0.65, 0.7), 6, (0, -k * 0.5, 0)) for k in (-1, 1)]
    return move(out, loc, (tilt[0], tilt[1], turn))


def flag(m, loc, w, h, wave=0.07, thick=0.045, tail=False, droop=0.0):
    """A stiff waving flag flying towards +x. loc is the top corner on the pole."""
    bm, st = bmesh.new(), []
    for i in range(9):
        t = i / 8
        y = wave * math.sin(t * TAU * 0.9) * (0.3 + t)
        z = -droop * t * t + 0.04 * math.sin(t * 5)
        st.append([bm.verts.new((w * t, y + sy * thick / 2, z + sz)) for sy, sz in ((-1, 0), (1, 0), (1, -h * (1 - 0.35 * t * tail)), (-1, -h * (1 - 0.35 * t * tail)))])
    for x, y in zip(st, st[1:]):
        for k in range(4):
            bm.faces.new((x[k], x[(k + 1) % 4], y[(k + 1) % 4], y[k]))
    bm.faces.new(st[0])
    bm.faces.new(st[-1])
    return from_bmesh(bm, m, loc)


def pipe(m, points, r=0.09, bend=0.18, collars=True, segs=8):
    """A drainpipe with rounded elbows and a collar on each side of every bend."""
    pts, line, out = [Vector(p) for p in points], [], []
    line.append(pts[0])
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        k = min(bend, (b - a).length * 0.45, (c - b).length * 0.45)
        i, o = b + (a - b).normalized() * k, b + (c - b).normalized() * k
        line += [i.lerp(b, t).lerp(b.lerp(o, t), t) for t in (0, 0.25, 0.5, 0.75, 1)]
        if collars:
            for q, d in ((i, (a - b).normalized()), (o, (c - b).normalized())):
                out.append(tube(m, [q - d * 0.01, q + d * 0.07], r * 1.35, segs=segs))
    return [tube(m, line + [pts[-1]], r, segs=segs)] + out


def horn(loc, size, yaw=0.0, pitch=0.0, m="Brass"):
    """A loudspeaker horn. yaw 0 shouts towards -Y; pitch lifts it."""
    s = size
    o = [lathe(m, [(0, -0.12 * s), (0.10 * s, -0.12 * s), (0.10 * s, 0.05 * s), (0.055 * s, 0.10 * s), (0.08 * s, 0.35 * s), (0.17 * s, 0.62 * s), (0.36 * s, 0.86 * s),
                   (0.46 * s, 0.92 * s), (0.47 * s, 0.97 * s), (0.42 * s, 0.96 * s), (0.31 * s, 0.86 * s), (0.12 * s, 0.6 * s), (0, 0.55 * s)], segs=16)]
    o.append(ball("Liquorice", (0, 0, 0.62 * s), 0.11 * s, segs=8))
    return move(o, loc, (math.pi / 2 - pitch, 0, yaw))


def bulbs(points, size=0.06, colors=None):
    colors = colors or FAIRY
    return [ico(colors[i % len(colors)], p, size, 1) for i, p in enumerate(points)]


def along(a, b, n):
    a, b = Vector(a), Vector(b)
    return [a.lerp(b, i / (n - 1)) for i in range(n)]


def arc_points(loc, r, a0, a1, n, r2=None):
    """Points on an upright arc facing -Y. Angles in degrees, 0 is right and 90 is up."""
    return [Vector((loc[0] + r * math.cos(math.radians(a0 + (a1 - a0) * i / (n - 1))), loc[1], loc[2] + (r2 or r) * math.sin(math.radians(a0 + (a1 - a0) * i / (n - 1))))) for i in range(n)]


def arc_band(m, loc, r, half, height, depth=0.16, n=16, bevel=0.03):
    """A curved board, part of an upright ring of radius r whose top is at loc. half is in degrees."""
    ring = [(q * math.sin(math.radians(a)), q * math.cos(math.radians(a)) - r) for q, way in ((r + height / 2, 1), (r - height / 2, -1))
            for a in [way * (-half + 2 * half * i / n) for i in range(n + 1)]]
    return prism(m, ring, depth, loc, bevel=bevel)


def arc_text(m, words, loc, r, size, depth=0.07, gap=0.06):
    """Lettering that follows a curved board."""
    made, total = [], 0.0
    for ch in words:
        if ch == " ":
            made.append((None, size * 0.28))
        else:
            o = text(m, ch, (0, 0, 0), size, depth)
            xs = [v.co.x for v in o.data.vertices]
            o.data.transform(Matrix.Translation((-(max(xs) + min(xs)) / 2, 0, 0)))
            made.append((o, max(xs) - min(xs)))
        total += made[-1][1] + gap
    x, out = -(total - gap) / 2, []
    for o, w in made:
        if o:
            a = (x + w / 2) / r
            out += move(o, (loc[0] + r * math.sin(a), loc[1], loc[2] + r * math.cos(a) - r), (0, a, 0))
        x += w + gap
    return out


def plank_sign(words, loc, w, h, size, wood="WoodLight", ink="Cream", tilt=0.0, deep=0.10, glow=False):
    """A chunky painted plank with raised lettering."""
    out = [box(wood, (0, 0, 0), (w, deep, h), 0.035), text(ink, words, (0, -deep / 2 - 0.02, 0), size, 0.05)]
    out += [ball("Iron", (s * (w / 2 - 0.08), -deep / 2 - 0.005, 0), 0.03, segs=6) for s in (-1, 1)]
    return move(out, loc, (0, tilt, 0))


def mound(loc, r, h, flat=1.0, sub=2, m="Snow"):
    """A lighter snow_pile for small things."""
    o = ico(m, (0, 0, 0), 1.0, sub=sub, rough=0.18)
    o.data.transform(Matrix.Translation((loc[0], loc[1], loc[2] - h * 0.25)) @ Matrix.Diagonal((r, r * flat, h * 1.25, 1)))
    return o


def pane(loc, w, h, facing=0.0, arch=True, frame="White", glow="GlowWindow", sill=True):
    """A lit window that looks like window() for a third of the triangles."""
    r = w / 2
    shape = [(-r, -h / 2), (r, -h / 2)] + ([(r * math.cos(math.pi * i / 8), h / 2 - r * 0.5 + r * math.sin(math.pi * i / 8)) for i in range(9)] if arch else [(r, h / 2), (-r, h / 2)])
    top = max(z for _, z in shape)
    out = [prism(glow, shape, 0.05, (0, 0.01, 0), bevel=0), tube(frame, [(x * 1.06, -0.02, z) for x, z in shape], 0.05, closed=True, segs=5)]
    out += [box(frame, (0, -0.025, (top - h / 2) / 2), (0.045, 0.05, top + h / 2), 0), box(frame, (0, -0.025, 0), (w, 0.05, 0.045), 0)]
    if sill:
        out += [tube(frame, [(-r - 0.11, -0.07, -h / 2 - 0.05), (r + 0.11, -0.07, -h / 2 - 0.05)], 0.05, segs=6), ball("Snow", (0, -0.08, -h / 2 + 0.0), 0.5, (w + 0.16, 0.16, 0.11), 8)]
    return move(out, loc, (0, 0, facing))


def drop(loc, r, h, m="Icing", segs=8):
    """One round drip of icing hanging from loc."""
    return lathe(m, [(0, r * 0.5), (r * 0.85, r * 0.3), (r, 0), (r * 0.88, -h * 0.5), (r, -h * 0.8), (r * 0.62, -h * 0.96), (0, -h)], loc, segs, sharp=80)


def tooth(loc, r, h, m="IceWhite"):
    """A fat icicle with a rounded root, so it never shows a flat top."""
    return lathe(m, [(0, r * 0.9), (r * 0.75, r * 0.6), (r, 0), (r * 0.74, -h * 0.4), (r * 0.36, -h * 0.78), (0, -h)], loc, 8, sharp=80)


def big_roof(w, d, z, rise, m, over=0.3, thick=0.13, depth=0.28, cover=0.8, nu=18, nv=22):
    """gable_roof for grand buildings: one seamless blanket of snow over both slopes, so no crack along the ridge."""
    hx, hy, slope, out = w / 2 + over, d / 2, rise / (d / 2), []
    ey, ez, ridge, ang = hy + over, z - over * slope, z + rise, math.atan2(rise, hy)
    for s in (-1, 1):
        n = Vector((0, s * math.sin(ang), math.cos(ang))) * thick * 1.02
        out.append(box(m, (0, s * ey / 2, (ridge + ez) / 2 + thick / 2), (hx * 2, math.hypot(ey, ridge - ez), thick), 0.03, (-s * ang, 0, 0)))
        out.append(shingles(*[Vector(q) + n for q in ((-hx + 0.03, 0, ridge), (hx - 0.03, 0, ridge), (hx - 0.03, s * ey, ez), (-hx + 0.03, s * ey, ez))], m, rows=2, size=0.28, reach=0.30))
    seed, bm, top, under = rng.uniform(0, 50), bmesh.new(), [], []
    for j in range(nv + 1):
        v = 2 * j / nv - 1
        top.append([])
        under.append([])
        for i in range(nu + 1):
            u = i / nu
            wave = 0.5 + 0.5 * noise.noise(Vector((u * 5 + seed, 3.0 if v > 0 else -3.0, 0)))
            y = v * cover * (0.9 + 0.22 * wave) * ey
            soft = math.sqrt(y * y + 0.03)
            up = Vector((0, slope * y / soft, 1)).normalized()
            base = Vector((-hx + 0.02 + (2 * hx - 0.04) * u, y, ridge - slope * soft)) + up * thick
            lump = 1 + 0.3 * noise.noise(Vector((u * 4 + seed, v * 3, 1)))
            full = max(0.0, (1 - abs(2 * u - 1) ** 9) * (1 - abs(v) ** 7)) ** 0.5
            sag = Vector((0, 0, -0.05 * wave * max(0.0, abs(v) - 0.8) * 5))
            top[j].append(bm.verts.new(base + up * depth * lump * (0.25 + 0.75 * full) + sag))
            under[j].append(bm.verts.new(base + up * 0.005 + sag))
    for j in range(nv):
        for i in range(nu):
            bm.faces.new((top[j][i], top[j][i + 1], top[j + 1][i + 1], top[j + 1][i]))
    rim = [(0, i) for i in range(nu + 1)] + [(j, nu) for j in range(1, nv + 1)] + [(nv, i) for i in range(nu - 1, -1, -1)] + [(j, 0) for j in range(nv - 1, 0, -1)]
    for (j, i), (j2, i2) in zip(rim, rim[1:] + rim[:1]):
        bm.faces.new((top[j][i], under[j][i], under[j2][i2], top[j2][i2]))
    keep = {under[j][i] for j, i in rim}
    bmesh.ops.delete(bm, geom=[v for row in under for v in row if v not in keep], context="VERTS")
    return out + [from_bmesh(bm, "Snow", sharp=75, label="snow")]


def dormer(loc, wall, roof, w=0.6):
    """A little roof window with thick snow, far lighter than one made with gable_roof."""
    out = [box(wall, (0, 0.05, 0), (w, 0.8, w), 0.03), prism(wall, [(-w / 2, 0), (w / 2, 0), (0, w * 0.55)], 0.8, (0, 0.05, w / 2 - 0.02), bevel=0)] + pane((0, -0.36, 0.02), w * 0.5, w * 0.6, arch=False)
    for s in (-1, 1):
        a, b = Vector((-s * 0.03, 0.02, w * 1.12)), Vector((s * (w * 0.5 + 0.16), 0.02, w * 0.36))
        out += [beam(roof, a, b, 0.07, 1.02), beam("Snow", a + Vector((0, 0.04, 0.10)), a.lerp(b, 0.86) + Vector((0, 0.04, 0.10)), 0.13, 0.98, 0.06)]
    return move(out, loc)


# ---------------------------------------------------------------- the summit
def candy_tower(x, y, z, r, h, top, flag_colour, windows):
    """A striped tower with a snowy cone roof. windows is a list of (height, facing)."""
    out = [swirl(["CandyRed", "White"] * 6, curve([(r * 1.12, 0), (r * 1.0, 0.45), (r * 0.95, h * 0.5), (r * 1.04, h)], 16), 24, 0.95 * h / 4, (x, y, z))]
    out.append(lathe("StoneDark", [(r * 1.28, 0), (r * 1.28, 0.2), (r * 1.14, 0.3)], (x, y, z - 0.05), 20))
    out.append(lathe("Gold", [(r * 1.0, -0.04), (r * 1.22, 0.06), (r * 1.26, 0.2), (r * 1.1, 0.24)], (x, y, z + h), 24))
    out += bulbs([Vector((x + r * 1.28 * math.sin(a), y - r * 1.28 * math.cos(a), z + h + 0.10)) for a in [TAU * i / 14 for i in range(14)]], 0.062)
    rr, tiers = r * 1.5, []
    for i in range(6):
        t = i / 6
        tiers += [(rr * (1 - t) ** 1.12 + 0.02, top * t), (rr * (1 - t) ** 1.12 - 0.035, top * t + 0.055)]
    out.append(lathe("RoofGreen", [(0, 0)] + tiers + [(0, top)], (x, y, z + h + 0.2), 20))
    out.append(snow_hat((x, y, z + h + 0.24), rr * 0.97, top, 0.68, 0.14, 30, 5))
    tip = z + h + 0.2 + top
    out += [ball("Gold", (x, y, tip + 0.18), 0.12, segs=10), cyl("Gold", (x, y, tip + 0.5), 0.028, 0.7, 8), flag(flag_colour, (x + 0.02, y, tip + 0.84), 0.62, 0.32, tail=True)]
    for wz, f in windows:
        wall = r * 0.99
        out += pane((x + wall * math.sin(f), y - wall * math.cos(f), z + wz), 0.36, 0.46, f, frame="Gold")
    return out


def toys_inside():
    """What you can glimpse through the big doors: a tree, a teddy and towers of presents."""
    out = [cone("Pine", (-0.52, 0.1, 0.75 + i * 0.36), 0.42 - i * 0.09, 0.62, 12) for i in range(3)]
    out += bulbs([Vector((-0.52 + 0.3 * math.cos(a * 2.4) * (1 - a / 14), -0.02 - 0.3 * abs(math.sin(a * 2.4)) * (1 - a / 14), 0.6 + a * 0.12)) for a in range(9)], 0.04)
    out.append(star("GlowYellow", (-0.52, 0.0, 1.86), 0.15, depth=0.06))
    out += gift((0.35, 0.15, 0.36), 0.5, "Blue", "White", 0.2) + gift((0.38, 0.15, 0.80), 0.38, "Yellow", "Red", -0.3) + gift((0.72, -0.05, 0.36), 0.34, "Purple", "Gold", 0.5)
    bear = [ball("WoodLight", (0, 0, 0.17), 0.17), ball("WoodLight", (0, -0.02, 0.42), 0.14), ball("DeerLight", (0, -0.14, 0.39), 0.06, segs=8)]
    bear += [ball("WoodLight", (s * 0.11, 0, 0.53), 0.055, segs=8) for s in (-1, 1)] + [ball("WoodLight", (s * 0.14, -0.12, 0.06), 0.075, segs=8) for s in (-1, 1)]
    bear += [ball("Coal", (s * 0.05, -0.145, 0.46), 0.02, segs=6) for s in (-1, 1)]
    return out + move(bear, (0.38, 0.12, 1.12))


@asset()
def workshop():
    """Santa's workshop, the goal of the whole game: a toy factory that has outgrown itself."""
    z0, front, hw, wh, rise = 0.32, -1.0, 2.2, 3.0, 2.2
    red, trim = "RoofRed", "Icing"
    out = [box("StoneDark", (0, 0.5, 0.15), (4.9, 3.4, 0.36), 0.08), box("StoneDark", (-3.05, 0.5, 0.13), (1.55, 2.5, 0.32), 0.06), box("StoneDark", (3.2, 0.5, 0.13), (1.8, 2.5, 0.32), 0.06)]
    out += [box("StoneLight", (0, -1.5, 0.20), (2.8, 0.8, 0.22), 0.05), box("StoneLight", (0, -1.86, 0.08), (3.3, 0.84, 0.18), 0.05)]
    out += [box("Red", (0, -1.4, 0.325), (1.25, 1.06, 0.04), 0.015), box("Red", (0, -2.02, 0.185), (1.25, 0.56, 0.04), 0.015), box("Red", (0, -1.915, 0.24), (1.25, 0.04, 0.16), 0.0)]
    # the hall: a gabled front with a great round-topped doorway cut through it
    dw, dh = 1.0, 1.5
    arch = [(-dw * math.cos(math.pi * i / 14), dh + dw * math.sin(math.pi * i / 14)) for i in range(15)]
    out.append(prism(red, [(-hw, 0), (-dw, 0)] + arch + [(dw, 0), (hw, 0), (hw, wh), (0, wh + rise), (-hw, wh)], 0.3, (0, front, z0), bevel=0.04))
    out += [box(red, (s * (hw - 0.12), 0.55, z0 + wh / 2), (0.24, 2.9, wh), 0.03) for s in (-1, 1)]
    out.append(prism(red, [(-hw, 0), (hw, 0), (hw, wh), (0, wh + rise), (-hw, wh)], 0.2, (0, 2.05, z0), bevel=0.03))
    out += [box("WoodLight", (0, -0.15, z0 + 0.02), (4.0, 1.9, 0.06), 0), box("PlasterYellow", (0, 0.75, z0 + 1.5), (4.1, 0.1, 3.0), 0)]
    out.append(prism("GlowWindow", [(x * 0.82, z * 0.9) for x, z in [(-dw, 0)] + arch + [(dw, 0)]], 0.04, (0, 0.68, z0 + 0.1), bevel=0))
    out += toys_inside()
    # planks give the red walls a hand-built grain
    out += [box(red, (s * x, front - 0.16, z0 + 1.35), (0.05, 0.05, 2.6), 0.012) for s in (-1, 1) for x in (1.32, 1.62)]
    out += move(big_roof(3.3, 2 * hw, z0 + wh, rise, "RoofGreen", 0.3, 0.13, 0.28, 0.80), (0, 0.55, 0), (0, 0, math.pi / 2))
    peak, eave = Vector((0, -1.42, z0 + wh + rise + 0.10)), z0 + wh - 0.3 * rise / hw + 0.10
    for s in (-1, 1):
        low = Vector((s * (hw + 0.34), -1.42, eave))
        out.append(beam(trim, peak + Vector((-s * 0.04, 0, 0)), low, 0.24, 0.12, 0.04))
        out += bulbs([p + Vector((0, -0.08, 0)) for p in along(peak.lerp(low, 0.10), peak.lerp(low, 0.97), 11)], 0.072)
    # doors thrown wide open
    leaf = [(0, 0), (dw - 0.02, 0), (dw - 0.02, dh + dw)] + [(dw - dw * math.cos(math.pi / 2 * i / 7), dh + dw * math.sin(math.pi / 2 * i / 7)) for i in range(6, -1, -1)]
    for s in (-1, 1):
        d = [prism("Green", leaf, 0.12, bevel=0.025)] + [box("Gold", (dw / 2, 0, zz), (dw * 0.9, 0.17, 0.10), 0.02) for zz in (0.32, 1.35)]
        d += [box("GreenDark", (dw / 2, 0, 0.83), (dw * 0.66, 0.15, 0.66), 0.03), star("GlowYellow", (dw / 2, 0, 0.83), 0.22, depth=0.2)]
        d += move(wreath((0, 0, 0), 0.24), (dw * 0.56, 0.06, 1.82), (0, 0, math.pi))
        d = d if s < 0 else move(d, scale=(-1, 1, 1))
        out += move(d, (s * dw, front - 0.13, z0), (0, 0, s * math.radians(128)))
    # the doorway wears a fat garland, and two sugar-stick columns with lanterns
    rim = [Vector((s * (dw + 0.13), front - 0.24, z0 + z)) for s, z in ((-1, 0.0), (-1, 0.7))] + arc_points((0, front - 0.24, z0 + dh), dw + 0.13, 180, 0, 15) + [Vector((dw + 0.13, front - 0.24, z0 + z)) for z in (0.7, 0.0)]
    out.append(tube("Pine", rim, [0.13 + 0.03 * (i % 2) for i in range(len(rim))], segs=8))
    out += bulbs([p + Vector((0, -0.14, 0)) for p in curve(rim, 24)], 0.062)
    # sign
    out += [box("Gold", (0, -1.42, 3.27), (3.42, 0.14, 0.74), 0.05), box("GreenDark", (0, -1.47, 3.27), (3.26, 0.14, 0.60), 0.03), text("GlowWarm", "NORTH POLE", (0, -1.57, 3.27), 0.56, 0.08)]
    out.append(tube("Snow", along((-1.68, -1.42, 3.66), (1.68, -1.42, 3.66), 14), [0.05 + 0.06 * abs(math.sin(i * 1.3)) + 0.03 for i in range(14)], segs=8))
    # the clock, always five minutes to midnight
    c = Vector((0, front - 0.2, 4.32))
    out += [cyl("Gold", c, 0.68, 0.16, 28, 0.04, FRONT), cyl("GlowWhite", c + Vector((0, -0.07, 0)), 0.57, 0.08, 28, 0, FRONT)]
    out += [box("Iron", c + Vector((0.46 * math.sin(a), -0.12, 0.46 * math.cos(a))), (0.045, 0.03, 0.11 if i % 3 else 0.17), 0.0, (0, a, 0)) for i, a in enumerate(TAU * k / 12 for k in range(12))]
    out += [beam("Iron", c + Vector((0, -0.14, -0.08)), c + Vector((-0.19, -0.14, 0.36)), 0.06, 0.03, 0.01), beam("Iron", c + Vector((0.01, -0.15, -0.08)), c + Vector((-0.03, -0.15, 0.27)), 0.08, 0.03, 0.01), ball("Gold", c + Vector((0, -0.15, 0)), 0.06, segs=8)]
    out += [star("GlowYellow", (0, -1.36, 6.02), 0.42, depth=0.16), cyl("Gold", (0, -1.36, 5.62), 0.05, 0.4, 8)]
    # towers
    out += candy_tower(-2.5, -0.95, z0 - 0.1, 0.62, 4.0, 1.55, "Yellow", [(1.25, -0.25), (2.3, 0.15), (3.35, -0.25)])
    out += candy_tower(2.5, -0.95, z0 - 0.1, 0.62, 3.35, 1.45, "Blue", [(1.15, 0.25), (2.55, 0.0)])
    # wings
    for s, w, x in ((-1, 1.4, -3.1), (1, 1.65, 3.2)):
        out.append(box(red, (x, 0.5, z0 + 0.9), (w, 2.2, 1.8), 0.05))
        out += [prism(red, [(-1.1, 0), (1.1, 0), (0, 1.1)], 0.10, (x + s * (w / 2 - 0.06), 0.5, z0 + 1.78), (0, 0, math.pi / 2), 0.0)]
        out += move(gable_roof(w, 2.2, z0 + 1.78, 1.15, "RoofGreen", over=0.2, thick=0.11, snow=0.2, cover=0.76), (x, 0.5, 0))
        out += fairy_lights([(x - w / 2 - 0.1, -0.86, 1.95), (x, -0.86, 1.95), (x + w / 2 + 0.1, -0.86, 1.95)], 0.2, 0.05, 0.045)
        out += dormer((x + s * 0.18, 0.0, 2.66), red, "RoofGreen", 0.62)
    out += pane((-3.22, -0.6, 1.16), 0.74, 0.74, arch=False) + pane((4.03, 0.5, 1.2), 0.5, 0.6, math.pi / 2) + pane((-3.8, 0.7, 1.2), 0.5, 0.6, -math.pi / 2)
    # the conveyor belt
    out += [box("Iron", (3.2, -0.6, 1.02), (1.06, 0.14, 1.02), 0.05), box("GlowWindow", (3.2, -0.66, 0.98), (0.84, 0.06, 0.82), 0)]
    out += [box("Liquorice", (3.2 + (i - 2.5) * 0.145, -0.72, 1.24 - 0.02 * (i % 2)), (0.12, 0.03, 0.34), 0.01) for i in range(6)]
    a, b = Vector((3.2, -0.55, 0.62)), Vector((3.45, -2.05, 0.52))
    belt = [beam("Liquorice", a, b, 0.12, 0.66, 0.05)]
    side = Vector((0.33, 0.055, 0))
    belt += [beam("Gold", a + side * k, b + side * k, 0.16, 0.07, 0.02) for k in (-1, 1)]
    belt += [cyl("Silver", a.lerp(b, t) + side * k * 1.16, 0.045, 0.03, 8, 0, (0, math.pi / 2, 0)) for t in (0.2, 0.4, 0.6, 0.8, 0.97) for k in (-1, 1)]
    belt += [beam("Red", a.lerp(b, t) + side * k, a.lerp(b, t) + side * k * 1.1 - Vector((0, 0, 0.56)), 0.09, 0.09, 0.02) for t in (0.45, 0.94) for k in (-1, 1)]
    out += belt
    for t, size, paper, ribbon in ((0.22, 0.40, "Blue", "Gold"), (0.50, 0.44, "GumYellow", "Red"), (0.80, 0.40, "Green", "White")):
        out += gift(a.lerp(b, t) + Vector((0, 0, 0.06)), size, paper, ribbon, 0.17 + rng.uniform(-0.2, 0.2))
    out += gift((3.95, -1.95, 0.0), 0.46, "Purple", "Gold", 0.4) + gift((4.0, -1.35, 0.0), 0.36, "Red", "White", -0.2) + gift((3.93, -1.9, 0.4), 0.32, "Teal", "Yellow", 0.1)
    # a giant wind-up key in the left wall, because of course the factory is clockwork
    key = [cyl("Brass", (-0.17, 0, 0), 0.07, 0.36, 10, 0, (0, math.pi / 2, 0)), ball("Brass", (-0.36, 0, 0), 0.12, segs=10)]
    key += [torus("Gold", (-0.40, 0, s * 0.30), 0.20, 0.065, FRONT, 14, 7) for s in (-1, 1)]
    out += move(key, (-3.8, -0.25, 1.35), (0, 0.35, 0))
    # a hoist swinging one more parcel aboard
    out += [beam("Wood", (-2.75, -1.35, 3.0), (-3.7, -1.75, 3.55), 0.13), beam("Wood", (-2.9, -1.4, 2.5), (-3.35, -1.6, 3.32), 0.09), tube("Cream", [(-3.64, -1.74, 3.5), (-3.64, -1.74, 2.86)], 0.022, segs=5)]
    out += gift((-3.64, -1.74, 2.36), 0.46, "Pink", "White", 0.35)
    # crooked chimneys
    out += move(chimney((0, 0, 0), 1.9, 0.52), (1.28, 0.75, 3.95), (0, 0.06, 0)) + move(chimney((0, 0, 0), 1.25, 0.4), (-3.2, 1.05, 2.4), (0, -0.09, 0)) + move(chimney((0, 0, 0), 1.0, 0.34, "StoneDark"), (3.5, 1.0, 2.55), (0, 0.10, 0))
    out += pipe("Copper", [(-1.30, 0.5, 3.9), (-1.30, 0.5, 5.35), (-1.62, 0.5, 5.72), (-1.62, 0.5, 6.15)], 0.13, 0.2) + [cone("Copper", (-1.62, 0.5, 6.34), 0.27, 0.22, 12), mound((-1.62, 0.5, 6.40), 0.24, 0.12)]
    # drifts, and the light that spills out
    out += [snow_pile((x, y, 0), r, h, 0.6) for x, y, r, h in ((-1.95, -1.75, 0.6, 0.34), (1.95, -1.75, 0.6, 0.32), (-3.4, -0.95, 0.85, 0.36), (2.75, -1.85, 0.42, 0.3), (-4.0, -0.2, 0.4, 0.4), (4.05, -0.4, 0.35, 0.3))]
    light((0, -0.35, 1.9), 170, 0.3, "GlowWindow")
    light((0, -2.0, 1.3), 80, 0.3, "GlowWindow")
    light((0, -2.1, 3.3), 34, 0.3)
    light((0, -1.75, 4.45), 26, 0.2, "GlowWhite")
    light((0, -1.85, 6.0), 18, 0.15, "GlowYellow")
    for x, y, z, e in [(-2.7, -2.0, 1.6, 20), (-2.6, -2.0, 3.4, 20), (2.7, -2.0, 1.5, 18), (2.5, -2.0, 2.9, 20)]:
        light((x, y, z), e, 0.15)
    light((-3.25, -1.2, 1.2), 26, 0.2)
    light((3.25, -1.3, 1.35), 24, 0.2)
    light((-3.0, -0.9, 2.7), 9, 0.1)
    light((3.3, -0.9, 2.7), 9, 0.1)
    return out


# ---------------------------------------------------------------- Baron Humbug's crag
def twist(loc, r, length, rot, m="Wrapper", edge="HumbugCream", pleats=11):
    """The twisted end of a sweet wrapper, a pleated fan. It grows along +z from its pinch at loc."""
    n = pleats * 2
    prof = [(r * 0.30, -0.12 * length), (r * 0.24, 0.0), (r * 0.36, 0.22 * length), (r * 0.72, 0.62 * length), (r * 0.95, 0.9 * length)]
    fan = swirl([m], prof, n, 0.10, pleat=0.13, sharp=20)
    lip = swirl([edge], [(r * 0.95, 0.9 * length), (r * 1.02, length), (r * 0.80, 0.95 * length), (r * 0.30, 0.45 * length), (0, 0.4 * length)], n, 0.0, rot=(0, 0, TAU * 0.10), pleat=0.13, sharp=20)
    return move([fan, lip, torus("Gold", (0, 0, 0.0), r * 0.27, r * 0.09, segs=12, ring=6)], loc, rot)


def grumpy_face(loc, r, m="HumbugPlum", depth=0.05):
    """Two cross eyes and a frown. Used on flags and signs."""
    out = [ball(m, (s * r * 0.36, 0, r * 0.10), r * 0.13, (1, 0.5, 1.25), 8) for s in (-1, 1)]
    out += [box(m, (s * r * 0.38, 0, r * 0.42), (r * 0.46, depth, r * 0.14), 0.01, (0, s * -0.42, 0)) for s in (-1, 1)]
    out.append(tube(m, arc_points((0, 0, -r * 0.66), r * 0.40, 155, 25, 9), r * 0.075, segs=6))
    return move(out, loc)


@asset()
def lair():
    """Baron Humbug's house: an enormous wrapped mint sulking on top of a tower far too small for it."""
    ground = [ico("StoneDark", (0.0, 0.35, 0.0), 1.75, 3, (1.15, 1.0, 0.42), 0.55, 20), ico("StoneDark", (-1.55, 0.3, 0.0), 1.0, 2, (1.0, 1.2, 0.75), 0.6, 20),
              ico("StoneDark", (1.6, 0.6, 0.0), 0.95, 2, (1.05, 1.2, 0.85), 0.6, 20), ico("StoneDark", (0.7, 1.5, 0.1), 0.9, 2, (1.4, 0.7, 0.7), 0.6, 20)]
    ground.append(snowfall(ground, 0.16, 0.15, 58))
    steps = [box("Stone", (-0.05 + 0.06 * i, -1.95 + 0.27 * i, 0.10 + 0.13 * i), (1.15 - 0.08 * i, 0.42, 0.2), 0.05, (0, 0.04 * (-1) ** i, 0.08 * (-1) ** i)) for i in range(4)]
    up = [swirl(HUMBUG * 7, curve([(1.22, 0.35), (1.08, 0.9), (0.98, 1.6), (1.02, 2.4), (1.22, 3.1), (1.42, 3.5)], 14), 28, 0.42)]
    up.append(lathe("Wrapper", [(1.30, 3.36), (1.52, 3.46), (1.52, 3.62), (1.2, 3.7)], segs=28))
    # door: far too many locks
    door_ = [prism("WoodDark", [(-0.42, 0), (0.42, 0), (0.42, 0.95), (0.24, 1.22), (0, 1.3), (-0.24, 1.22), (-0.42, 0.95)], 0.16, bevel=0.03)]
    door_ += [tube("Iron", [(-0.5, 0, 0), (-0.5, 0, 0.98), (-0.29, 0, 1.31), (0, 0, 1.41), (0.29, 0, 1.31), (0.5, 0, 0.98), (0.5, 0, 0)], 0.085, segs=8)]
    door_ += [box("Iron", (0, -0.07, z), (0.8, 0.06, 0.08), 0.015) for z in (0.22, 0.98)]
    door_ += [box("Brass", (0.24 - 0.06 * (i % 2), -0.11, 0.36 + 0.13 * i), (0.12, 0.06, 0.09), 0.02) for i in range(5)]
    door_ += [box("GlowPlum", (-0.12, -0.085, 0.72), (0.3, 0.03, 0.10), 0.0)]
    up += move(door_, (0, -1.02, 0.55))
    up += [ball("GlowPlum", (0, -1.26, 2.13), 0.10, segs=10), lathe("Iron", [(0.17, 0), (0.05, 0.10), (0, 0.13)], (0, -1.26, 2.19), 8)]
    # drainpipes in a tangle
    up += pipe("Copper", [(-1.05, -0.75, 3.55), (-1.05, -0.95, 2.75), (-1.55, -0.95, 2.75), (-1.55, -0.95, 1.75), (-1.0, -1.0, 1.75), (-1.0, -1.0, 0.2)], 0.085)
    up += pipe("Iron", [(-1.3, -0.4, 3.5), (-1.3, -1.15, 2.35), (-0.78, -1.2, 2.35), (-0.78, -1.2, 1.35), (-1.45, -1.05, 1.35), (-1.45, -0.9, 0.2)], 0.075)
    up += pipe("Brass", [(1.1, -0.65, 3.5), (1.1, -0.95, 2.6), (1.5, -0.85, 2.6), (1.5, -0.85, 1.9), (0.95, -0.9, 1.9), (0.95, -0.9, 1.2), (1.35, -0.8, 1.2)], 0.075)
    up += [torus("CandyRed", (-1.0, -1.14, 1.45), 0.13, 0.03, FRONT, 12, 6), torus("CandyRed", (1.5, -0.97, 2.25), 0.12, 0.03, FRONT, 12, 6)]
    # the great humbug itself, lying on its side with its wrapper ends stuck out like ears
    rx, ry, rz = 1.62, 1.42, 1.18
    bug = [swirl(HUMBUG * 6, [(math.sin(math.pi * (0.06 + 0.88 * i / 14)) ** 0.72, -rx * math.cos(math.pi * (0.06 + 0.88 * i / 14))) for i in range(15)], 24, 0.34, rot=(0, math.pi / 2, 0), squash=(rz, ry, 1))]
    bug += twist((rx * 0.97, 0, 0), 0.95, 0.95, (0, math.pi / 2, 0)) + twist((-rx * 0.97, 0, 0), 0.95, 0.95, (0, -math.pi / 2, 0))
    for s in (-1, 1):  # mean windows under heavy brows
        eye = [(-0.44, 0.34), (0.44, 0.0), (0.36, -0.34), (-0.34, -0.34)]
        w = [prism("GlowPlum", eye, 0.10, bevel=0), tube("Iron", [(x, -0.03, z) for x, z in eye], 0.065, closed=True, segs=8)]
        w += [box("Iron", (-0.02, -0.05, -0.08), (0.05, 0.07, 0.52), 0), box("Iron", (0, -0.05, -0.10), (0.74, 0.07, 0.05), 0)]
        w += [beam("HumbugPlum", (-0.60, -0.12, 0.50), (0.56, -0.12, 0.05), 0.17, 0.42, 0.05), beam("Snow", (-0.56, -0.12, 0.60), (0.40, -0.12, 0.22), 0.10, 0.36, 0.045)]
        w = w if s < 0 else move(w, scale=(-1, 1, 1))
        bug += move(w, (s * 0.64, -1.33, 0.16), (0, 0, s * 0.30))
    # a coronet for a roof
    bug += [lathe("Brass", [(1.02, 0), (1.10, 0.05), (1.02, 0.12), (1.05, 0.34), (1.12, 0.40), (0.95, 0.42)], (0, 0, 0.92), 24), lathe("RoofPlum", [(0.98, 0), (0.95, 0.30), (0.66, 0.66), (0.22, 0.86), (0, 0.88)], (0, 0, 1.25), 24)]
    for i in range(8):
        a = TAU * (i + 0.5) / 8
        q = Vector((1.06 * math.sin(a), -1.06 * math.cos(a), 1.32))
        bug += [cone("Brass", q + Vector((0, 0, 0.12)), 0.13, 0.30, 8), ball("HumbugCream", q + Vector((0, 0, 0.36)), 0.15, segs=10)]
    bug.append(snow_hat((0, 0, 1.45), 0.86, 0.72, 0.72, 0.13, 20, 5))
    bug += [cyl("Iron", (0.05, 0, 2.6), 0.05, 1.3, 8)]
    bug += horn((-0.05, -0.10, 2.36), 0.72, -0.75, 0.25) + horn((0.15, -0.10, 2.40), 0.78, 0.55, 0.20) + horn((0.05, 0.05, 2.78), 0.6, -0.1, 0.35, "Copper")
    top = [flag("HumbugCream", (0.05, 0, 3.32), 1.05, 0.66, 0.05)] + grumpy_face((0.62, -0.08, 2.99), 0.30)
    bug += top
    up += move(bug, (0.05, 0, 4.42), (0, -0.13, 0))
    # turrets: smaller sweets, badly parked
    for x, y, z, r, lean in ((1.42, 0.25, 2.75, 0.46, 0.22), (-1.18, 0.75, 5.3, 0.42, -0.25)):
        t = [swirl(HUMBUG * 5, [(0, -r)] + [(r * math.cos(b), r * math.sin(b)) for b in [-1.2 + 2.4 * i / 8 for i in range(9)]] + [(0, r)], 20, 0.3)]
        t += twist((0, 0, r * 0.95), r * 1.15, r * 1.5, (0, 0, 0), pleats=9) + twist((0, 0, -r * 0.95), r * 0.8, r * 0.9, (math.pi, 0, 0), pleats=9)
        t += [prism("GlowPlum", [(-0.12, -0.16), (0.12, -0.16), (0.12, 0.06), (-0.12, 0.18)], 0.1, (0, -r * 0.96, 0), bevel=0), tube("Iron", [(-0.12, -r - 0.03, -0.16), (0.12, -r - 0.03, -0.16), (0.12, -r - 0.03, 0.06), (-0.12, -r - 0.03, 0.18)], 0.04, closed=True, segs=6)]
        up += move(t, (x, y, z), (0, lean, 0))
    # the sign, hung crooked on two chains
    sign = [box("Brass", (0, 0, 0), (2.15, 0.12, 0.98), 0.05), box("Liquorice", (0, -0.05, 0), (2.0, 0.12, 0.84), 0.04), text("GlowPlum", "BAH!", (0, -0.15, 0.0), 0.92, 0.10)]
    sign += bulbs([Vector((x, -0.09, z)) for x, z in [(-1.0 + 0.25 * i, s * 0.455) for i in range(9) for s in (-1, 1)]], 0.04, ["GlowPlum", "GlowPlum", "Iron", "GlowPlum", "GlowPlum"])
    sign += [tube("Iron", [(s * 0.85, 0.02, 0.45), (s * 0.80, 0.10, 1.05)], 0.03, segs=5) for s in (-1, 1)] + [snowfall([box("Brass", (0, 0, 0.0), (2.15, 0.16, 0.98), 0)], 0.08, 0.06)]
    up += move(sign, (0.02, -1.52, 2.78), (0, 0.10, 0))
    up.append(light((-0.6, -2.0, 4.5), 40, 0.2, "GlowPlum"))
    up.append(light((0.75, -2.0, 4.6), 40, 0.2, "GlowPlum"))
    up.append(light((0.0, -2.1, 2.7), 36, 0.3, "GlowPlum"))
    up.append(light((0.0, -1.7, 1.8), 26, 0.1, "GlowPlum"))
    warp(up, lambda p: Vector((p.x + 0.34 * math.sin(max(0.0, p.z - 0.3) * 0.60) - 0.02 * p.z, p.y, p.z)))
    # stolen presents
    heap = []
    for x, y, z, s, paper, ribbon in ((1.35, -1.55, 0, 0.56, "Red", "Gold"), (1.95, -1.35, 0, 0.50, "Green", "White"), (1.6, -1.05, 0.0, 0.62, "Blue", "White"), (2.25, -0.9, 0, 0.46, "GumYellow", "Red"),
                                      (1.6, -1.35, 0.47, 0.44, "Pink", "White"), (2.0, -1.05, 0.42, 0.42, "Teal", "Gold"), (1.78, -1.2, 0.84, 0.34, "Purple", "Yellow"), (1.15, -1.95, 0, 0.30, "Orange", "White")):
        heap += gift((x, y, z), s, paper, ribbon, rng.uniform(-0.6, 0.6), rng.uniform(0.7, 0.95), (rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08)))
    heap += [beam("WoodDark", (1.5, -1.75, 0.5), (1.42, -1.80, 1.18), 0.07)] + plank_sign("MINE!", (1.44, -1.86, 1.18), 0.66, 0.30, 0.24, "Plank", "HumbugCream", -0.12, 0.07)
    light((1.6, -2.1, 1.1), 14, 0.2)
    drifts = [snow_pile(p, r, h, 0.7) for p, r, h in (((-1.4, -1.35, 0), 0.75, 0.42), ((2.1, -0.7, 0), 0.7, 0.35), ((-2.1, 0.0, 0), 0.5, 0.4), ((0.85, -1.5, 0), 0.4, 0.22))]
    return ground + steps + up + heap + drifts


# ---------------------------------------------------------------- Sweet-Tooth Wood
def sugar_window(loc, w, h, facing=0.0, colours=("GlowPink", "GlowYellow", "GlowGreen", "GlowBlue"), frame="Icing"):
    """Four panes of coloured sugar glass in a piped icing frame, with a striped sill."""
    out = [box(colours[i], ((-1) ** i * w / 4, 0.0, (1 if i < 2 else -1) * h / 4), (w / 2, 0.08, h / 2), 0) for i in range(4)]
    corners = [(-w / 2, -0.05, -h / 2), (w / 2, -0.05, -h / 2), (w / 2, -0.05, h / 2), (-w / 2, -0.05, h / 2), (-w / 2, -0.05, -h / 2)]
    out += piping(corners, 0.05, frame) + [box(frame, (0, -0.045, 0), (0.05, 0.06, h), 0.015), box(frame, (0, -0.045, 0), (w, 0.06, 0.05), 0.015)]
    out.append(rod(["CandyRed", "White"] * 2, [(-w / 2 - 0.12, -0.09, -h / 2 - 0.09), (w / 2 + 0.12, -0.09, -h / 2 - 0.09)], 0.055, 8, step=1.0))
    return move(out, loc, (0, 0, facing))


def ginger_classic():
    """A cottage with a sweet-shop roof and a gable over the door."""
    w, d, h, rise = 2.25, 1.85, 1.45, 1.35
    f = -d / 2
    out = [box("Choc", (0, 0, 0.10), (w + 0.22, d + 0.22, 0.24), 0.07), box("Ginger", (0, 0, h / 2 + 0.12), (w, d, h), 0.09)]
    out += [prism("Ginger", [(-d / 2, 0), (d / 2, 0), (0, rise)], 0.12, (s * (w / 2 - 0.07), 0, h + 0.08), (0, 0, math.pi / 2), 0.0) for s in (-1, 1)]
    out += piping([(-w / 2 + 0.02, f + 0.02, 0.22), (-w / 2 + 0.02, f + 0.02, h + 0.05)], 0.065) + piping([(w / 2 - 0.02, f + 0.02, 0.22), (w / 2 - 0.02, f + 0.02, h + 0.05)], 0.065)
    # roof: two slabs of gingerbread under dripping icing, tiled with sweets
    hx, over, z = w / 2 + 0.2, 0.24, h + 0.1
    ey, ez, ridge = d / 2 + over, z - over * rise / (d / 2), z + rise
    ang = math.atan2(rise, d / 2)
    lift = 0.13
    for s in (-1, 1):
        out.append(box("GingerDark", (0, s * ey / 2, (ridge + ez) / 2 + 0.07), (hx * 2, math.hypot(ey, ridge - ez) + 0.04, 0.14), 0.045, (-s * ang, 0, 0)))
        n = Vector((0, s * math.sin(ang), math.cos(ang)))
        q = [Vector((-hx - 0.02, 0, ridge + 0.02)) + n * lift, Vector((hx + 0.02, 0, ridge + 0.02)) + n * lift, Vector((hx + 0.02, s * ey, ez)) + n * lift, Vector((-hx - 0.02, s * ey, ez)) + n * lift]
        out.append(icing(*q, depth=0.13, cover=0.95, drip=0.26, drips=8, nv=8, per=5) if s < 0 else icing(*q, depth=0.13, cover=0.9, drip=0.1, drips=4, nv=3, per=3))
        if s < 0:
            for r in range(3):
                for i in range(7 - r % 2):
                    u = (i + 0.5 + 0.5 * (r % 2)) / 7
                    if r > 0 and abs(u - 0.5) < 0.18:
                        continue
                    p = q[0].lerp(q[1], u).lerp(q[3].lerp(q[2], u), 0.24 + 0.25 * r) + n * 0.12
                    out.append(ball(SWEETS[(i + 2 * r) % 7], p, 0.125, (1, 1, 0.5), 10, (ang, 0, 0)))
    out.append(tube("Icing", along((-hx - 0.02, 0, ridge + 0.16), (hx + 0.02, 0, ridge + 0.16), 15), [0.08] + [0.15 + 0.02 * (-1) ** i for i in range(13)] + [0.08], segs=8))
    out += [gumdrop((-hx + 0.16 + i * (2 * hx - 0.32) / 6, 0, ridge + 0.27), 0.12, SWEETS[(i * 2) % 7], 10) for i in range(7)]
    # gable over the door
    gy = f - 0.28
    out += [box("Ginger", (0, f + 0.05, h * 0.62 + 0.12), (1.06, 0.62, h * 1.24), 0.06), prism("Ginger", [(-0.53, 0), (0.53, 0), (0, 0.62)], 0.62, (0, f + 0.05, h * 1.24 + 0.09), bevel=0.0)]
    for s in (-1, 1):
        out.append(beam("GingerDark", (-s * 0.03, f + 0.12, h * 1.24 + 0.80), (s * 0.70, f + 0.12, h * 1.24 - 0.02), 0.11, 0.92, 0.035))
        out.append(beam("Icing", (-s * 0.03, f + 0.12, h * 1.24 + 0.90), (s * 0.66, f + 0.12, h * 1.24 + 0.12), 0.12, 0.90, 0.055))
        out += [drop((s * (0.10 + 0.145 * i), gy - 0.07, h * 1.24 + 0.80 - 0.165 * i), 0.075, (0.24, 0.15, 0.27, 0.16)[i], segs=7) for i in range(4)]
    out += [swirl(["CandyRed", "White"] * 6, [(0, -0.05), (0.15, -0.045), (0.2, 0.0), (0.15, 0.045), (0, 0.05)], 24, 0.2, (0, gy - 0.02, h * 1.24 + 0.24), FRONT)]
    # chocolate door between two canes
    out += [box("Choc", (0, gy, 0.72), (0.56, 0.10, 1.02), 0.05)] + [box("ChocLight", (sx * 0.13, gy - 0.05, 0.46 + 0.25 * k), (0.21, 0.05, 0.20), 0.02) for sx in (-1, 1) for k in range(3)]
    out += [ball("GumYellow", (0.19, gy - 0.09, 0.62), 0.05, segs=8)]
    out += [rod(["CandyRed", "White"] * 2, cane_points((s * 0.40, gy - 0.06, 0.18), 1.32, 0.075, 0.16, -s, 0.2), 0.075, 8, step=0.7) for s in (-1, 1)]
    out += [cyl("ChocLight", (0.02, gy - 0.30, 0.07), 0.34, 0.14, 18, 0.04), cyl("Ginger", (-0.06, gy - 0.62, 0.03), 0.24, 0.09, 16, 0.03)]
    # sugar windows and trimmings
    out += sugar_window((-0.83, f, 0.84), 0.42, 0.50) + sugar_window((0.83, f, 0.84), 0.42, 0.50, colours=("GlowYellow", "GlowGreen", "GlowBlue", "GlowPink"))
    out += sugar_window((w / 2, 0.05, 0.95), 0.5, 0.5, math.pi / 2) + sugar_window((-w / 2, 0.05, 0.95), 0.5, 0.5, -math.pi / 2)
    out += [box("GingerDark", (0.72, 0.42, h + 1.1), (0.36, 0.36, 1.1), 0.05), box("Icing", (0.72, 0.42, h + 1.66), (0.46, 0.46, 0.14), 0.06), ball("Icing", (0.72, 0.42, h + 1.76), 0.2, (1, 1, 0.55), 12)]
    out += [gumdrop((x, y, 0), r, m) for x, y, r, m in ((-1.18, -1.02, 0.17, "GumGreen"), (-0.88, -1.12, 0.13, "CandyPink"), (1.2, -1.0, 0.18, "GumPurple"), (0.92, -1.13, 0.13, "GumOrange"))]
    out += [mound((s * 0.95, f - 0.02, 0), 0.52, 0.2, 0.55) for s in (-1, 1)]
    light((-0.83, f - 0.45, 0.95), 15, 0.15, "GlowPink")
    light((0.83, f - 0.45, 0.95), 15, 0.15, "GlowYellow")
    light((0, gy - 0.5, 1.35), 18, 0.1)
    return out


def ginger_chocolate():
    """A tall house roofed with chocolate bars, wearing a lollipop in its gable."""
    w, d, h, rise, z0 = 1.95, 1.85, 1.72, 1.12, 0.2
    f, deep = -d / 2, d + 0.42
    out = [box("ChocLight", (0, 0, 0.10), (w + 0.26, d + 0.26, 0.24), 0.07), prism("Ginger", [(-w / 2, 0), (w / 2, 0), (w / 2, h), (0, h + rise), (-w / 2, h)], d, (0, 0, z0), bevel=0.05)]
    ex, ang = w / 2 + 0.27, math.atan2(rise, w / 2)
    top, low = z0 + h + rise + 0.03, z0 + h - 0.27 * rise / (w / 2) + 0.03
    for s in (-1, 1):
        n, a, b = Vector((s * math.sin(ang), 0, math.cos(ang))), Vector((0, 0, top)), Vector((s * ex, 0, low))
        out.append(finish(beam("Choc", a + n * 0.06 - (b - a) * 0.02, b + n * 0.06, 0.14, deep, 0.04), "Shiny"))
        for i in range(4):
            for k in range(5):
                q = a.lerp(b, (i + 0.5) / 4) + n * 0.165 + Vector((0, (k - 2) * deep / 5, 0))
                out.append(finish(box("Choc", q, ((b - a).length / 4 * 0.88, deep / 5 * 0.86, 0.09), 0, (0, s * ang, 0), 0.76), "Shiny"))
        q = [Vector((x, y, z)) + n * 0.17 for x, y, z in ((0, -deep / 2, top), (0, deep / 2, top), (s * ex, deep / 2, low), (s * ex, -deep / 2, low))]
        out.append(icing(*q, m="Pink", depth=0.13, cover=0.36, drip=0.62, drips=6, nv=7, per=5))
        out.append(rod(["CandyRed", "White"] * 2, [(s * 0.02, -deep / 2 - 0.03, top + 0.16), (s * (ex + 0.05), -deep / 2 - 0.03, low + 0.04)], 0.095, 8, step=0.7))
        out += piping([(s * (w / 2 - 0.03), f + 0.0, 0.26), (s * (w / 2 - 0.03), f + 0.0, h + 0.12)], 0.065)
        out += sugar_window((s * 0.66, f, 0.98), 0.38, 0.50, colours=("GlowYellow", "GlowPink", "GlowBlue", "GlowGreen")[::s]) + sugar_window((s * w / 2, 0, 1.05), 0.46, 0.5, s * math.pi / 2)
        out += [mound((s * 0.95, f - 0.02, 0), 0.5, 0.2, 0.55), gumdrop((s * 1.08, f - 0.18, 0), 0.17, "GumGreen" if s < 0 else "GumBlue", 10), gumdrop((s * 0.82, f - 0.27, 0), 0.12, "GumYellow" if s < 0 else "CandyRed", 10)]
    out.append(tube("Pink", along((0, -deep / 2 - 0.02, top + 0.20), (0, deep / 2, top + 0.20), 9), [0.10, 0.17, 0.15, 0.17, 0.15, 0.17, 0.15, 0.17, 0.1], segs=8))
    out += [gumdrop((0, -deep / 2 + 0.2 + 0.46 * i, top + 0.32), 0.12, SWEETS[(i * 3 + 1) % 7], 10) for i in range(5)]
    big = 0.40
    out.append(swirl(["CandyPink", "White", "GumPurple", "White"] * 3, [(big * k, -0.09 * q) for k, q in ((0, 1), (0.25, 1), (0.5, 0.98), (0.75, 0.85), (0.93, 0.5), (1, 0), (0.9, -0.5), (0, -0.6))], 24, 0.6, (0, f - 0.05, z0 + h + 0.26), FRONT))
    out.append(tube("Icing", [(-0.80 + 0.16 * i, f - 0.02, z0 + h - 0.27 + 0.10 * (i % 2)) for i in range(11)], 0.03, segs=5))
    # a strawberry-pink door
    arch = [(-0.29, 0), (0.29, 0)] + [(0.29 * math.cos(math.pi * i / 8), 0.80 + 0.29 * math.sin(math.pi * i / 8)) for i in range(9)]
    out += [prism("Pink", arch, 0.12, (0, f - 0.02, z0), bevel=0.02), ball("GlowWarm", (0, f - 0.09, z0 + 0.80), 0.11, (1, 0.35, 1), 12), ball("GumYellow", (0.19, f - 0.11, z0 + 0.46), 0.045, segs=8)]
    rim = curve([(-0.36, f - 0.05, z0), (-0.36, f - 0.05, z0 + 0.8), (0, f - 0.05, z0 + 1.17), (0.36, f - 0.05, z0 + 0.8), (0.36, f - 0.05, z0)], 32)
    out.append(tube("Icing", rim, [0.075 if i % 2 else 0.045 for i in range(33)], segs=6))
    out += [box("Pink", (0, f - 0.09, z0 + z), (0.50, 0.03, 0.05), 0) for z in (0.24, 0.56)]
    out += [cyl("GingerDark", (0, f - 0.30, 0.07), 0.34, 0.14, 18, 0.04), cyl("ChocLight", (0.1, f - 0.64, 0.03), 0.22, 0.09, 14, 0.03)]
    out += [rod(["GumGreen", "White"] * 2, [(0.62, 0.42, h + 0.4), (0.66, 0.42, h + 1.62)], 0.16, 12, step=0.7), mound((0.66, 0.42, h + 1.62), 0.22, 0.13, m="Icing")]
    light((-0.66, f - 0.45, 1.0), 14, 0.15, "GlowPink")
    light((0.66, f - 0.45, 1.0), 14, 0.15, "GlowYellow")
    light((0, f - 0.55, 1.55), 18, 0.1)
    return out


def ginger_cupcake():
    """A round biscuit house under one enormous swirl of pink icing."""
    r, out = 1.0, []
    out += [lathe("ChocLight", [(1.16, 0), (1.21, 0.08), (1.16, 0.20), (1.0, 0.24)], segs=24), lathe("Ginger", [(r * 0.97, 0.15), (r, 0.9), (r * 1.05, 1.55), (r * 0.6, 1.66)], segs=28), lathe("GingerDark", [(1.05, 1.44), (1.24, 1.50), (1.26, 1.60), (1.1, 1.68)], segs=28)]
    out.append(cone("Pink", (0, 0, 2.15), 1.02, 1.2, 16, tip=0.12))
    turns, steps = 3.25, 62

    def coil(t):
        a = TAU * turns * t - 1.2
        rr = 0.90 * (1 - t) ** 0.85
        return Vector((rr * math.cos(a), rr * math.sin(a), 1.86 + 1.05 * t)), Vector((math.cos(a), math.sin(a), 0)), 0.35 * (1 - t) + 0.085
    out.append(tube("Pink", [coil(i / steps)[0] for i in range(steps + 1)], [0.12] + [coil(i / steps)[2] for i in range(1, steps + 1)], segs=10))
    out.append(torus("Pink", (0, 0, 1.68), 1.15, 0.13, segs=32, ring=8))
    for i in range(16):
        a = TAU * (i + 0.5) / 16
        out.append(drop((1.18 * math.sin(a), -1.18 * math.cos(a), 1.62), 0.14, rng.uniform(0.18, 0.42) if abs(math.sin(a / 2)) > 0.25 else 0.15, "Pink", 7))
    for i in range(46):  # hundreds and thousands
        p, away, rr = coil((i + 0.5) / 46 * 0.93)
        phi, turn = rng.uniform(-0.1, 1.2), rng.uniform(0, math.pi)
        q = p + away * rr * math.cos(phi) + Vector((0, 0, rr * math.sin(phi)))
        side = Vector((-away.y, away.x, 0)) * math.cos(turn) + (Vector((0, 0, 1)) * math.cos(phi) - away * math.sin(phi)) * math.sin(turn)
        out.append(tube(SWEETS[i % 7], [q - side * 0.055, q + side * 0.055], 0.027, segs=5))
    out += [ball("CandyRed", (0, 0, 3.10), 0.20, segs=14), tube("Choc", [(0, 0, 3.24), (0.05, 0, 3.38), (0.15, 0, 3.46)], 0.022, segs=5)]
    for a in (-1.35, -0.42, 0.42, 1.35, 2.2, -2.2):
        out.append(rod(["CandyRed", "White"] * 2, [(1.05 * math.sin(a), -1.05 * math.cos(a), 0.2), (1.10 * math.sin(a), -1.10 * math.cos(a), 1.5)], 0.065, 8, step=0.8))
    for a, c in ((-0.88, ("GlowPink", "GlowYellow", "GlowGreen", "GlowBlue")), (0.88, ("GlowBlue", "GlowGreen", "GlowYellow", "GlowPink"))):
        out += sugar_window((1.03 * math.sin(a), -1.03 * math.cos(a), 0.92), 0.44, 0.50, a, c)
    arch = [(-0.27, 0), (0.27, 0)] + [(0.27 * math.cos(math.pi * i / 8), 0.72 + 0.27 * math.sin(math.pi * i / 8)) for i in range(9)]
    out += [prism("Choc", arch, 0.16, (0, -1.0, 0.2), bevel=0.02), ball("GlowWarm", (0, -1.09, 0.92), 0.10, (1, 0.35, 1), 12), ball("GumYellow", (0.17, -1.11, 0.62), 0.045, segs=8)]
    rim = curve([(-0.33, -1.06, 0.2), (-0.33, -1.06, 0.92), (0, -1.06, 1.27), (0.33, -1.06, 0.92), (0.33, -1.06, 0.2)], 28)
    out.append(tube("Icing", rim, [0.07 if i % 2 else 0.042 for i in range(29)], segs=6))
    out += [cyl("GingerDark", (0, -1.30, 0.06), 0.32, 0.13, 18, 0.04), cyl("Ginger", (-0.08, -1.62, 0.03), 0.22, 0.09, 14, 0.03)]
    out += [mound((s * 0.85, -0.85, 0), 0.5, 0.2, 0.6) for s in (-1, 1)] + [gumdrop((x, y, 0), q, m, 10) for x, y, q, m in ((-0.72, -1.18, 0.16, "GumYellow"), (-1.02, -0.92, 0.19, "GumPurple"), (0.74, -1.18, 0.15, "GumGreen"), (1.04, -0.9, 0.18, "GumOrange"))]
    light((-1.05, -1.25, 0.95), 14, 0.15, "GlowPink")
    light((1.05, -1.25, 0.95), 14, 0.15, "GlowYellow")
    light((0, -1.65, 1.35), 18, 0.1)
    return out


@asset()
def ginger_house(v=0):
    out = [ginger_classic, ginger_chocolate, ginger_cupcake][v % 3]()
    lean = (0.045, -0.05, 0.03)[v % 3]
    return warp(out, lambda p: Vector((p.x * (1 + 0.012 * p.z) + lean * p.z * p.z * 0.35, p.y, p.z)))


# ---------------------------------------------------------------- the mountain
SOCK = [(-0.13, 0.62), (0.13, 0.62), (0.13, 0.22), (0.20, 0.13), (0.38, 0.11), (0.45, 0.02), (0.40, -0.09), (0.08, -0.12), (-0.08, -0.08), (-0.14, 0.06)]


def sock(loc, colour, cuff, size=1.0, tilt=0.0):
    """A yeti sock hanging by its cuff from loc."""
    out = [prism(colour, SOCK, 0.17, bevel=0.06), box(cuff, (0, 0, 0.60), (0.33, 0.22, 0.17), 0.05), ball(cuff, (0.36, 0, 0.01), 0.125, (0.95, 0.86, 1), 10), ball(cuff, (-0.05, 0, -0.01), 0.115, (0.9, 0.95, 0.9), 10)]
    out += [box(cuff, (0, 0, z), (0.285, 0.185, 0.06), 0.015) for z in (0.42, 0.28)] if colour != "Blue" else [box("Yellow", (0.02, -0.08, 0.30), (0.15, 0.05, 0.15), 0.015, (0, 0.2, 0))]
    out += [box("WoodLight", (0.0, 0, 0.72), (0.05, 0.10, 0.16), 0.015)]
    return move(move(out, (0, 0, -0.68), (0, 0, 0)), loc, (0, tilt, 0), size)


def carve(o, cutter):
    """Cut one closed shape out of another."""
    mod = o.modifiers.new("Cut", "BOOLEAN")
    mod.operation, mod.object, mod.solver = "DIFFERENCE", cutter, "EXACT"
    apply_modifiers(o)
    bpy.data.objects.remove(cutter)
    return o


@asset()
def yeti_cave():
    """A yeti's front door: a grin of icicles in a snowy crag, very proud of its washing."""
    rocks = [ico("Stone", (-1.55, 0.2, 0.8), 1.15, 3, (0.85, 1.1, 1.35), 0.5), ico("Stone", (1.55, 0.25, 0.7), 1.1, 3, (0.9, 1.1, 1.25), 0.5), ico("Stone", (0, 0.45, 2.3), 1.55, 3, (1.15, 0.95, 0.85), 0.45),
             ico("Stone", (0.55, 0.7, 2.9), 0.95, 3, (1.0, 1.0, 0.95), 0.5), ico("Stone", (-0.9, 0.5, 2.6), 0.9, 3, (1.0, 1.0, 0.85), 0.5), ico("Stone", (-2.05, -0.2, 0.2), 0.6, 3, (0.8, 1.2, 1.0), 0.5),
             ico("Stone", (2.05, 0.0, 0.2), 0.62, 3, (0.8, 1.2, 0.9), 0.5), ico("Stone", (0, 1.0, 0.9), 1.4, 3, (1.4, 0.5, 1.0), 0.3)]
    rock = clay(rocks, 0.11, 1)
    mouth = [(-1.22, -0.3), (1.22, -0.3)] + [(1.22 * math.cos(a), 0.95 + 1.35 * math.sin(a)) for a in [math.pi * i / 14 for i in range(15)]]
    carve(rock, prism("Ice", mouth, 1.75, (0, -0.55, 0), bevel=0))
    slim(rock, 3000)
    rock.data.set_sharp_from_angle(angle=math.radians(24))

    def tone(p):
        c, n = p.center, p.normal
        if (c.x / 1.30) ** 2 + ((c.z - 0.9) / 1.46) ** 2 < 1.0 and c.y > -1.2:
            return "RoofBlue" if c.y > 0.1 else "IceDeep" if c.y > -0.75 else "Ice"
        k = noise.noise(c * 1.3)
        if n.z > 0.60:
            return "Snow"
        if n.y < 0.2 and (c.x / 1.75) ** 2 + ((c.z - 0.9) / 1.95) ** 2 < 1.0 and k > -0.25:
            return "Ice" if k > 0.08 else "IceDeep"
        return "Stone" if k < 0.02 else "StoneLight"
    paint_faces(rock, tone)
    out = [rock, snowfall([rock], 0.24, 0.13, 50)]
    # the glow comes from a clump of crystals right at the back
    for x, y, r, h, a, m in ((0.05, 0.02, 0.24, 1.35, 0.03, "GlowBlue"), (-0.42, -0.02, 0.19, 0.92, -0.25, "GlowIce"), (0.48, -0.02, 0.20, 1.02, 0.24, "GlowIce"), (-0.80, 0.0, 0.14, 0.60, -0.40, "GlowBlue"), (0.84, 0.0, 0.13, 0.55, 0.42, "GlowBlue")):
        out.append(move(paint_faces(lathe(m, [(r * 0.7, -0.05), (r, 0.22 * h), (r * 0.86, 0.72 * h), (0, h)], segs=6, sharp=15), lambda p, m=m: m if p.index % 3 else "Ice"), (x, y, 0.05), (0, a, 0))[0])
    # a grin of icicles
    tree = BVHTree.FromPolygons([v.co for v in rock.data.vertices], [tuple(p.vertices) for p in rock.data.polygons])

    def face(x, z):
        """How far forward the rock reaches here."""
        hit = tree.ray_cast(Vector((x, -5, z)), Vector((0, 1, 0)))[0]
        return hit.y if hit else -1.0
    lip = arc_points((0, 0, 0.95), 1.27, 166, 14, 10, 1.40)
    for i, p in enumerate(lip):
        size = (0.55, 0.95, 0.66, 1.05, 0.60, 0.70, 1.0, 0.62, 0.95, 0.56)[i]
        out.append(tooth((p.x, max(-1.25, face(p.x, p.z + 0.12)) + 0.14, p.z + 0.02), 0.175, size, ("IceWhite", "Ice")[i % 2]))
    out += [mound((p.x, max(-1.25, face(p.x, p.z + 0.12)) + 0.10, p.z + 0.12), 0.22, 0.14, sub=1) for p in lip[1:-1:2]]
    out += [cone("IceWhite", (x, -1.05, h / 2 - 0.05), 0.16, h, 8, (0, 0, x), 0.012) for x, h in ((-1.08, 0.72), (-0.80, 0.42), (0.82, 0.46), (1.10, 0.78))]
    # frozen shards at the shoulders
    out += [cone(m, (x, y, h / 2 - 0.1), r, h, 6, (0.12, x * 0.10, 0), 0.02) for m, x, y, r, h in (("Ice", -1.75, -1.15, 0.24, 1.15), ("GlowIce", -1.98, -1.0, 0.15, 0.8), ("IceDeep", -1.5, -1.3, 0.16, 0.7), ("Ice", 2.2, -0.75, 0.2, 0.9))]
    # HOME SWEET CAVE
    out += move(plank_sign("HOME SWEET CAVE", (0, 0, 0), 2.62, 0.46, 0.33, "WoodLight", "Cream", 0.0, 0.13), (0.0, -1.32, 2.86), (0.06, 0.07, 0))
    out += [tube("Cream", [(s * 1.02, -1.30, 3.05 - s * 0.07), (s * 0.80, face(s * 0.8, 3.42) - 0.05, 3.42)], 0.028, segs=5) for s in (-1, 1)] + [ball("Wood", (s * 0.80, face(s * 0.8, 3.42) - 0.03, 3.43), 0.075, segs=8) for s in (-1, 1)]
    out.append(tube("Snow", along((-1.24, -1.32, 3.17), (1.24, -1.32, 3.0), 10), [0.04, 0.08, 0.10, 0.07, 0.10, 0.09, 0.06, 0.10, 0.08, 0.04], segs=7))
    # washing line
    a, b = Vector((1.02, -1.35, 2.42)), Vector((2.45, -1.45, 2.30))
    line = [a.lerp(b, i / 8) - Vector((0, 0, 0.30 * (i / 8) * (1 - i / 8))) for i in range(9)]
    out += [tube("Cream", line, 0.02, segs=5), beam("Wood", (2.42, -1.42, -0.1), (2.47, -1.47, 2.45), 0.10), mound((2.42, -1.4, 0), 0.3, 0.16)]
    out += sock(line[1] + Vector((0.05, 0, 0.02)), "Red", "White", 1.05, 0.08) + sock(line[4] + Vector((0, 0, 0.02)), "Blue", "Orange", 1.0, -0.06) + sock(line[7] + Vector((-0.05, 0, 0.02)), "Green", "Yellow", 0.95, 0.05)
    out += [snow_pile(p, r, h, 0.7) for p, r, h in (((-1.75, -1.2, 0), 0.7, 0.35), ((1.55, -1.25, 0), 0.7, 0.32), ((-2.2, 0.0, 0), 0.5, 0.5), ((0.2, -1.4, 0), 0.9, 0.08))]
    light((0, -0.45, 1.0), 40, 0.3, "GlowBlue")
    light((0, -1.75, 0.7), 24, 0.3, "GlowBlue")
    light((-0.2, -1.95, 3.1), 14, 0.2)
    return out


# ---------------------------------------------------------------- trail arches, stable, pole
def trail_arch(words, tall, board, stripes, chequers):
    """A grand gateway over the trail, 3.4 wide inside, with its lit name along a curved board."""
    px, r, mid = 1.96, 3.1, tall - 0.84
    half = math.degrees(math.asin((px + 0.12) / r))
    foot = mid - r * (1 - math.cos(math.radians(half)))
    out = []
    for s in (-1, 1):
        out += [rod(stripes, [(s * px, 0, -0.1), (s * px, 0, foot + 0.30)], 0.21, 12, 0.8, 0.5), lathe("Gold", [(0.36, 0), (0.38, 0.10), (0.30, 0.30), (0.23, 0.36)], (s * px, 0, 0.02), 14)]
        helix = [Vector((s * px + 0.25 * math.cos(a), 0.25 * math.sin(a), 0.42 + (foot - 0.6) * i / 26)) for i, a in enumerate(TAU * 2.2 * k / 26 for k in range(27))]
        out.append(tube("Pine", helix, [0.055 + 0.02 * (i % 2) for i in range(27)], segs=5))
        out += bulbs([q + Vector((0, -0.07, 0.0)) for q in helix if q.y < 0.02], 0.05)
        out += [star("GlowYellow", (s * px, -0.02, foot + 0.80), 0.30, depth=0.14), mound((s * px, -0.05, 0), 0.62, 0.26)]
    out += [arc_band("Gold", (0, 0, mid), r, half, 0.90, 0.46, 18), arc_band(board, (0, -0.03, mid), r, half - 1.2, 0.74, 0.48, 18)]
    out += arc_text("GlowWarm", words, (0, -0.30, mid - 0.01), r, 0.66, 0.10, 0.09)
    rim = [(q, a) for q in (r + 0.41, r - 0.41) for a in [-half * 0.96 + 2 * half * 0.96 * i / 17 for i in range(18)]]
    out += bulbs([Vector((q * math.sin(math.radians(a)), -0.26, mid - r + q * math.cos(math.radians(a)))) for q, a in rim], 0.05)
    snow = [Vector(((r + 0.49) * math.sin(math.radians(a)), 0, mid - r + (r + 0.49) * math.cos(math.radians(a)))) for a in [-half + 2 * half * i / 22 for i in range(23)]]
    out += move(tube("Snow", snow, [0.05] + [0.12 + 0.045 * math.sin(i * 1.7) for i in range(21)] + [0.05], segs=8), scale=(1, 1.9, 1))
    out += [star("GlowYellow", (0, -0.06, tall - 0.30), 0.40, depth=0.18)]
    if chequers:
        q = 0.165
        for row in range(2):
            rr = r - 0.53 - q * row
            n = int(2 * math.radians(half - 5.0) * rr / q)
            for i in range(n):
                a = (i + 0.5 - n / 2) * q / rr
                out.append(box("Liquorice" if (i + row) % 2 else "White", (rr * math.sin(a), 0, mid - r + rr * math.cos(a)), (q, 0.09, q), 0, (0, a, 0)))
    else:
        for i in (0, 1, 2, 6, 7, 8):  # none in the middle: a token is 2.2 tall
            a = math.radians(-half * 0.80 + half * 1.6 * i / 8)
            rr = r - 0.60
            out.append(prism(("Red", "GumYellow", "Blue", "Orange", "Green")[i % 5], [(-0.14, 0.15), (0.14, 0.15), (0, -0.18)], 0.06, (rr * math.sin(a), 0, mid - r + rr * math.cos(a)), (0, a, 0), 0.015))
    light((0, -1.1, mid + 0.1), 20, 0.4)
    for s in (-1, 1):
        light((s * 1.35, -1.0, mid - 0.35), 11, 0.3)
        light((s * px, -0.75, 1.0), 8, 0.2, "GlowYellow")
    return out


@asset()
def finish_arch():
    return trail_arch("FINISH", 4.4, "Red", ["CandyRed", "White"] * 2, True)


@asset()
def start_arch():
    return trail_arch("START", 3.6, "Green", ["GumGreen", "White"] * 2, False)


def hay(loc, r, h):
    """A heap of hay with stalks poking out."""
    out = [ico("PlasterYellow", (0, 0, 0), 1.0, 2, rough=0.35, sharp=25)]
    out[0].data.transform(Matrix.Translation((0, 0, h * 0.2)) @ Matrix.Diagonal((r, r * 0.8, h * 0.85, 1)))
    for i in range(12):
        a, k = rng.uniform(0, TAU), rng.uniform(0.3, 0.95)
        p = Vector((r * k * math.cos(a), r * 0.8 * k * math.sin(a), h * (0.2 + 0.8 * math.sqrt(1 - k * k))))
        out.append(tube("GumYellow" if i % 3 == 0 else "PlasterYellow", [p, p + Vector((rng.uniform(-0.14, 0.14), rng.uniform(-0.14, 0.02), rng.uniform(0.06, 0.2)))], 0.02, segs=4))
        finish(out[-1], "Matte")
    return move(out, loc)


def deer_head():
    """A sleepy, perfectly ordinary reindeer leaning over a half-door."""
    out = [ball("Deer", (0, 0, 0), 0.19, (0.9, 1.0, 1.0), 12), ball("DeerLight", (0, -0.20, -0.07), 0.13, (0.95, 1.15, 0.85), 12), ball("Coal", (0, -0.34, -0.03), 0.045, (1.2, 0.8, 0.8), 8),
           tube("Deer", [(0, 0.05, -0.05), (0, 0.22, -0.42)], [0.15, 0.2], segs=8)]
    for s in (-1, 1):
        out += [ball("Coal", (s * 0.085, -0.155, 0.055), 0.03, segs=6), ball("Deer", (s * 0.23, 0.03, 0.06), 0.09, (1.3, 0.5, 0.7), 8, (0, -s * 0.3, 0))]
        out += [tube("Antler", [(s * 0.08, 0.02, 0.15), (s * 0.18, 0.02, 0.34), (s * 0.34, 0.0, 0.46), (s * 0.36, 0.0, 0.62)], 0.033, segs=5), tube("Antler", [(s * 0.18, 0.02, 0.34), (s * 0.12, -0.02, 0.54)], 0.028, segs=5), tube("Antler", [(s * 0.30, 0, 0.43), (s * 0.44, -0.02, 0.44)], 0.026, segs=5)]
    return out


@asset()
def stable():
    """The reindeer stable, deep in hay."""
    w, d, h = 2.4, 1.6, 1.3
    f = -d / 2
    out = [box("StoneDark", (0, 0, 0.05), (w + 0.2, d + 0.25, 0.16), 0.05), box("WoodDark", (0, d / 2, h / 2 + 0.1), (w, 0.1, h), 0.02)]
    out += [box("Plank", (s * w / 2, 0, h / 2 + 0.1), (0.1, d, h), 0.02) for s in (-1, 1)] + [prism("Plank", [(-d / 2, 0), (d / 2, 0), (0, 0.72)], 0.10, (s * w / 2, 0, h + 0.08), (0, 0, math.pi / 2), 0) for s in (-1, 1)]
    out += [beam("Wood", (x, f, 0.05), (x + 0.03, f, h + 0.12), 0.15) for x in (-w / 2, 0, w / 2)] + [beam("Wood", (-w / 2 - 0.1, f, h + 0.08), (w / 2 + 0.1, f, h + 0.08), 0.15)]
    out += [beam("Wood", (s * 0.10, f, h - 0.28), (s * 0.40, f, h + 0.02), 0.09) for s in (-1, 1)]
    out += gable_roof(w, d, h + 0.12, 0.74, "RoofBrown", over=0.2, thick=0.09, snow=0.18)
    out += [box("Plank", (0.62, f, 0.34 + 0.17 * i), (1.02, 0.08, 0.155), 0.02) for i in range(3)] + [beam("WoodLight", (0.17, f - 0.05, 0.28), (1.06, f - 0.05, 0.70), 0.09, 0.05)]
    out += move(deer_head(), (0.62, f + 0.02, 0.98), (0.05, 0, -0.18))
    out += hay((-0.62, -0.25, 0.1), 0.56, 0.62) + hay((0.62, 0.25, 0.1), 0.5, 0.45) + hay((-1.0, -1.0, 0.0), 0.32, 0.24)
    out += [lathe("Red", [(0.13, 0), (0.17, 0.24), (0.15, 0.24), (0.12, 0.08), (0, 0.08)], (1.12, -1.02, 0.0), 12), torus("Silver", (1.12, -1.02, 0.25), 0.15, 0.02, (1.1, 0, 0), 12, 5, 0.5)]
    out += [cone("Carrot", (1.08 + 0.06 * i, -1.04 + 0.05 * (i % 2), 0.25), 0.045, 0.22, 8, (math.pi + 0.3 * (i - 1), 0.3 * (i - 1), 0)) for i in range(3)]
    # a carrot for a shop sign
    out += move([box("WoodLight", (0, 0, 0), (0.72, 0.08, 0.36), 0.04), cone("Carrot", (0.02, -0.07, 0), 0.085, 0.40, 10, (0, math.pi / 2, 0), 0.02)] + [ball("GumGreen", (-0.23, -0.07, 0.05 * k), 0.06, (1.5, 0.6, 0.5), 6, (0, 0.5 * k, 0)) for k in (-1, 0, 1)], (0, 0.0, h + 1.12), (0.0, -0.07, 0)) + [beam("Wood", (x, 0.05, h + 0.7), (x, 0.05, h + 1.05), 0.07) for x in (-0.24, 0.24)]
    out += fairy_lights([(-w / 2 - 0.15, f - 0.24, h + 0.0), (0, f - 0.24, h + 0.02), (w / 2 + 0.15, f - 0.24, h + 0.0)], 0.2, 0.05, 0.042)
    out += [lathe("Iron", [(0.09, 0), (0.03, 0.07), (0, 0.09)], (-0.34, f - 0.02, 1.02), 6), lathe("GlowWarm", [(0.05, 0), (0.075, 0.16), (0, 0.16)], (-0.34, f - 0.02, 0.86), 6), tube("Iron", [(-0.34, f - 0.02, 1.10), (-0.34, f - 0.02, 1.32)], 0.018, segs=4)]
    out += [mound((s * 1.2, -0.75, 0), 0.4, 0.2, 0.7) for s in (-1, 1)]
    light((-0.5, -0.45, 1.05), 30, 0.12)
    light((0.6, -1.25, 1.2), 14, 0.15)
    return out


@asset()
def north_pole():
    """The pole itself, with its golden globe."""
    out = [rod(["CandyRed", "White"] * 2, [(0, 0, 0), (0, 0, 2.2)], 0.17, 16, 0.75, 0.4), lathe("Gold", [(0.17, 0), (0.25, 0.05), (0.25, 0.13), (0.12, 0.20)], (0, 0, 2.06), 16)]
    out += [ball("Gold", (0, 0, 2.50), 0.30, segs=20)] + [torus("Brass", (0, 0, 2.50 + z), r, 0.022, segs=20, ring=5) for z, r in ((0, 0.302), (0.16, 0.255), (-0.16, 0.255))] + [torus("Brass", (0, 0, 2.5), 0.302, 0.022, (math.pi / 2, 0, a), 20, 5) for a in (0.5, 0.5 + math.pi / 2)]
    ring = [(0.52 * math.cos(a) * rng.uniform(0.95, 1.1), 0.52 * math.sin(a), 0.08) for a in [TAU * i / 9 for i in range(9)]]
    out += [ico("Stone" if i % 2 else "StoneLight", p, 0.18, 2, (1, 1, 0.8), 0.4, 25) for i, p in enumerate(ring)] + [mound((0, 0, 0.02), 0.5, 0.2)]
    out += plank_sign("90°N", (0.0, -0.27, 1.25), 0.78, 0.30, 0.26, "WoodDark", "Cream", -0.10, 0.08)
    helix = [Vector((0.21 * math.sin(a), -0.21 * math.cos(a), 0.35 + 1.6 * i / 26)) for i, a in enumerate(TAU * 2.5 * k / 26 for k in range(27))]
    out += [tube("Iron", helix, 0.012, segs=4)] + bulbs(helix[::2], 0.045)
    light((0, -0.75, 2.35), 16, 0.2, "GlowYellow")
    light((0, -0.8, 1.0), 9, 0.2, "GlowPink")
    return out


# ---------------------------------------------------------------- more of Sweet-Tooth Wood
def bow(loc, size, m="Red"):
    """A chunky ribbon bow facing -Y."""
    s = size
    out = [ball(m, (k * s * 0.55, 0, s * 0.10), s * 0.48, (1.1, 0.5, 0.72), 8, (0, -k * 0.35, 0)) for k in (-1, 1)]
    out += [ball(m, (0, -s * 0.12, 0), s * 0.22, segs=8)] + [beam(m, (0, 0, -0.05 * s), (k * s * 0.42, 0, -s * 0.95), s * 0.14, s * 0.30, 0.02) for k in (-1, 1)]
    return move(out, loc)


@asset()
def candy_cane(v=0):
    h, r, hook = ((1.6, 0.13, 0.27), (2.6, 0.20, 0.42), (4.0, 0.29, 0.62))[v % 3]
    colours, segs = (CANE, ["White", "CandyRed", "CandyRed", "White", "GumGreen", "White"] * 2, CANE)[v % 3], (12, 24, 24)[v % 3]
    x = -hook * 0.7
    out = [warp(rod(colours, cane_points((x, 0, 0), h, r, hook), r, segs, 1.0, 0.5), lambda p: Vector((p.x + 0.035 * p.z, p.y, p.z)))]
    top = h - hook - r
    cap = [Vector((x + hook - hook * math.cos(math.radians(a)) + 0.035 * h, 0, top + (hook + r * 0.62) * math.sin(math.radians(a)))) for a in range(52, 140, 12)]
    out += [tube("Snow", cap, [r * k for k in (0.30, 0.62, 0.74, 0.80, 0.80, 0.72, 0.58, 0.28)], segs=8), mound((x, -0.02, 0), r * 2.9, r * 1.5)]
    if v % 3:
        out += bow((x + 0.035 * h * 0.6, -r * 0.98, h * 0.56), r * 1.25, ("Red", "Green", "Green")[v % 3])
    return out


@asset()
def lollipop(v=0):
    h, big, colours, ribbon = ((1.6, 0.44, ["CandyPink", "White"] * 6, "Purple"), (2.1, 0.52, ["CandyRed", "GumOrange", "GumYellow", "GumGreen", "GumBlue", "GumPurple"] * 2, "Red"),
                               (2.6, 0.64, ["GumGreen", "White", "Mint", "White"] * 3, "Red"), (3.2, 0.78, ["GumOrange", "Icing", "GumYellow", "Icing"], "Blue"))[v % 4]
    z = h - big - 0.05
    out = [tube("White", [(0, 0, -0.1), (0.02, 0, z)], 0.045 + big * 0.03, segs=8)]
    if v % 4 == 3:  # a coiled rope of sugar
        t = big / 6.4
        line = [Vector((a / (3 * TAU) * (big - t) * math.cos(a), 0, z + a / (3 * TAU) * (big - t) * math.sin(a))) for a in [0.6 + (3 * TAU - 0.6) * i / 90 for i in range(91)]]
        out += [rod(colours * 2, line, t * 1.12, 8, 0.8, 0.7), cyl("GumOrange", (0, 0.0, z), big * 0.80, t * 1.1, 20, 0, FRONT)]
    else:
        t = 0.10 + big * 0.08
        prof = [(big * k, -t * q) for k, q in ((0, 1), (0.14, 1), (0.30, 1), (0.48, 0.98), (0.66, 0.92), (0.82, 0.80), (0.94, 0.52))]
        out.append(swirl(colours, prof + [(big, 0)] + [(a, -b) for a, b in reversed(prof)], 24, 0.75, (0, 0, z), FRONT))
    snow = arc_points((0, 0, z), big + (0.01 if v % 4 < 3 else -0.05), 130, 50, 9)
    out += [tube("Snow", snow, [0.03, 0.06, 0.08, 0.085, 0.09, 0.08, 0.085, 0.06, 0.03], segs=7), mound((0, -0.02, 0), 0.30 + big * 0.2, 0.18)]
    out += bow((0.02, -0.08, z - big - 0.05), 0.13 + big * 0.12, ribbon)
    return move(out, rot=(0, 0.05 * (-1) ** v, 0))


@asset()
def gumdrops():
    out = []
    for i, (x, y, r) in enumerate(((0, 0.12, 0.44), (-0.56, -0.12, 0.33), (0.58, -0.05, 0.35), (0.14, -0.48, 0.25), (-0.26, -0.55, 0.18), (0.55, -0.56, 0.17), (-0.86, -0.42, 0.17))):
        out.append(gumdrop((x, y, -0.02), r, ("CandyRed", "GumGreen", "GumPurple", "GumYellow", "CandyPink", "GumBlue", "GumOrange")[i], 14))
        for k in range(9):  # sugar
            a, q = rng.uniform(0, TAU), rng.uniform(0.15, 1.1)
            out.append(ico("Icing", (x + r * (1.0 - 0.24 * q) * math.cos(a), y + r * (1.0 - 0.24 * q) * math.sin(a), r * q), 0.028, 1))
    return out + [mound((0, 0.1, 0), 1.0, 0.10, 0.7)]


@asset()
def sweet_tree(v=0):
    """Trees of candyfloss, piped meringue and stacked mints. Light enough to plant a whole wood."""
    if v % 3 == 0:
        puffs = [(0, 0.05, 1.42, 0.60), (-0.46, -0.05, 1.30, 0.40), (0.48, -0.02, 1.36, 0.42), (0.10, -0.42, 1.24, 0.38), (-0.24, -0.20, 1.86, 0.42), (0.30, -0.06, 1.94, 0.40), (0.0, 0.0, 2.32, 0.34)]
        floss = [finish(ico("CandyPink" if k % 2 else "Pink", q[:3], q[3], 2, (1, 1, 0.92), 0.12), "Matte") for k, q in enumerate(puffs)]
        out = floss + [cone("White", (0, 0, 0.55), 0.09, 1.1, 8, tip=0.05), cone("CandyRed", (0, 0, 0.72), 0.06, 0.55, 8, tip=0.26)]
        out += [mound((0.0, -0.02, 2.58), 0.24, 0.12, sub=1), mound((0, 0, 0), 0.3, 0.12, sub=1)]
    elif v % 3 == 1:
        prof = curve([(0.10, 0.55), (0.78, 0.66), (0.70, 0.98), (0.40, 1.25), (0.62, 1.34), (0.50, 1.66), (0.27, 1.92), (0.42, 2.02), (0.26, 2.36), (0.05, 2.74), (0.0, 2.80)], 20)
        out = [swirl(["Mint", "Icing"] * 7, prof, 14, 0.30, pleat=0.07, sharp=70), cone("ChocLight", (0, 0, 0.3), 0.12, 0.7, 8, tip=0.09), ball("CandyRed", (0.0, 0, 2.84), 0.12, segs=8), mound((0, 0, 0), 0.32, 0.13)]
    else:
        out = [tube("Choc", [(0, 0, -0.05), (0, 0, 2.8)], [0.12, 0.05], segs=7)]
        for i in range(5):
            r, z = 0.88 - 0.15 * i, 0.64 + 0.50 * i
            out.append(swirl(["GumGreen", "White"] * 4, [(0, -0.11), (r * 0.86, -0.10), (r, 0.02), (r * 0.76, 0.14), (0, 0.18)], 16, 0.22, (0, 0, z), (0.05 * (-1) ** i, 0.07 * math.sin(i * 2.1), i * 0.5)))
        out += [star("GumYellow", (0, 0, 2.97), 0.24, depth=0.12), mound((0, 0, 0), 0.32, 0.13)]
    return out


@asset()
def cocoa_fountain():
    """Three tiers of hot chocolate that never go cold."""
    dark = lambda o: finish(o, "Shiny")  # noqa: E731
    out = [lathe("Cream", [(1.02, 0), (1.10, 0.08), (0.98, 0.16), (1.0, 0.40), (1.10, 0.52), (1.02, 0.60), (0.92, 0.52), (0.88, 0.30), (0, 0.30)], segs=28), torus("Gold", (0, 0, 0.56), 1.04, 0.05, segs=28, ring=6), torus("Gold", (0, 0, 0.13), 1.02, 0.045, segs=28, ring=5)]
    out.append(dark(lathe("Choc", [(0.95, 0.46), (0.80, 0.50), (0.72, 0.46), (0.60, 0.51), (0.45, 0.47), (0.2, 0.5), (0, 0.5)], segs=28)))
    out += [lathe("Cream", [(0.20, 0.4), (0.15, 0.8), (0.20, 1.02), (0.13, 1.1), (0.11, 1.6), (0.16, 1.75), (0.08, 1.85), (0.08, 2.3)], segs=14)]
    for r, z, low, n in ((0.70, 1.12, 0.48, 9), (0.41, 1.78, 1.30, 7)):
        out += [lathe("Cream", [(0.12, -0.20), (r * 0.55, -0.13), (r * 0.9, 0.0), (r, 0.12), (r * 0.97, 0.19), (r * 0.8, 0.10), (0, 0.10)], (0, 0, z), 24), torus("Gold", (0, 0, z + 0.15), r, 0.034, segs=22, ring=5), dark(torus("ChocLight", (0, 0, low + 0.01), r + 0.10, 0.05, segs=22, ring=5)), dark(lathe("Choc", [(r * 0.97, 0.16), (r * 0.6, 0.22), (r * 0.3, 0.18), (0, 0.2)], (0, 0, z), 24))]
        for i in range(n):
            a, k = TAU * (i + 0.5) / n + rng.uniform(-0.08, 0.08), rng.uniform(0.85, 1.2)
            way = Vector((math.sin(a), -math.cos(a), 0))
            out.append(dark(tube("Choc", [way * q + Vector((0, 0, zz)) for q, zz in ((r * 0.70, z + 0.17), (r * 0.98, z + 0.21), (r + 0.075, z + 0.12), (r + 0.10, (z + low) / 2), (r + 0.11, low))], [0.05 * k, 0.085 * k, 0.09 * k, 0.075 * k, 0.095 * k], segs=7)))
    out += [dark(lathe("Choc", [(0.13, 1.95), (0.17, 2.1), (0.15, 2.32), (0.20, 2.44), (0.15, 2.55), (0, 2.60)], segs=16))]
    out += [dark(tube("ChocLight", [(0.12 * math.cos(a), 0.12 * math.sin(a), 2.48), (0.24 * math.cos(a), 0.24 * math.sin(a), 2.42), (0.29 * math.cos(a), 0.29 * math.sin(a), 1.96)], [0.07, 0.06, 0.05], segs=6)) for a in [TAU * i / 5 + 0.3 for i in range(5)]]
    out += [cyl("Icing", (0.84 * math.cos(a), 0.84 * math.sin(a), 0.53), 0.085, 0.13, 10, 0.0, (rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), 0)) for a in (-2.4, -1.9, -1.35, -0.8, -0.3, 0.9, 2.2)]
    out += [gumdrop((1.045 * math.sin(a), -1.045 * math.cos(a), 0.56), 0.09, SWEETS[i % 7], 7) for i, a in enumerate([TAU * i / 12 for i in range(12)])]
    out += [rod(["CandyRed", "White"] * 2, cane_points((-0.62, -0.62, 0.42), 0.75, 0.05, 0.11, -1), 0.05, 8, step=0.7)]
    out += [mound((1.0 * math.cos(a), 1.0 * math.sin(a), 0), 0.4, 0.16) for a in (-2.6, -0.5, 0.8, 2.2)]
    light((-0.6, -1.45, 1.2), 26, 0.2)
    light((0.8, -1.3, 1.9), 20, 0.2)
    return out


def bonbon(loc, r, colours, wrap, rot=(0, 0, 0)):
    """A wrapped sweet lying along x."""
    out = [swirl(colours, [(r * math.sin(math.pi * (0.08 + 0.84 * i / 8)), -r * 1.1 * math.cos(math.pi * (0.08 + 0.84 * i / 8))) for i in range(9)], 20, 0.3, rot=(0, math.pi / 2, 0))]
    out += twist((r * 1.02, 0, 0), r * 0.85, r * 1.0, (0, math.pi / 2, 0), wrap, "White", 8) + twist((-r * 1.02, 0, 0), r * 0.85, r * 1.0, (0, -math.pi / 2, 0), wrap, "White", 8)
    return move(out, loc, rot)


@asset()
def candy_arch():
    """One enormous stick of rock bent right over the trail."""
    r, big, spring = 0.23, 1.74, 1.12
    path = [(-big, 0, -0.15)] + [tuple(p) for p in arc_points((0, 0, spring), big, 180, 0, 25)] + [(big, 0, -0.15)]
    out = [rod(CANE, path, r, 24, 1.0, 0.5)]
    top = arc_points((0, 0, spring), big + 0.17, 146, 34, 25)
    out.append(tube("Icing", top, [0.06] + [0.17 + 0.03 * math.sin(i * 2.1) for i in range(23)] + [0.06], segs=9))
    for i, a in enumerate((140, 125, 111, 69, 55, 40)):
        t = math.radians(a)
        out += move(gumdrop((0, 0, 0), 0.14, SWEETS[i], 10), ((big + 0.31) * math.cos(t), 0, spring + (big + 0.31) * math.sin(t)), (0, math.pi / 2 - t, 0))
    out += bonbon((0, -0.02, spring + big + 0.42), 0.32, ["CandyPink", "White"] * 5, "GumPurple", (0, 0.08, 0))
    out += fairy_lights([tuple(p) for p in arc_points((0, -0.14, spring), big - 0.24, 172, 8, 7)], 0.2, 0.05, 0.055)
    for s in (-1, 1):
        out += [gumdrop((s * 2.08, -0.22, 0), 0.24, "GumGreen" if s < 0 else "GumOrange"), gumdrop((s * 1.78, -0.42, 0), 0.17, "GumYellow" if s < 0 else "CandyPink", 10), mound((s * big, 0, 0), 0.62, 0.24)]
        lolly = [tube("White", [(0, 0, 0), (0, 0, 0.85)], 0.045, segs=6), swirl((["GumBlue", "White"] if s < 0 else ["GumPurple", "White"]) * 5, [(0, -0.09), (0.12, -0.09), (0.22, -0.08), (0.30, 0), (0.22, 0.08), (0.12, 0.09), (0, 0.09)], 20, 0.6, (0, 0, 1.05), FRONT)]
        out += move(lolly, (s * 2.12, 0.05, 0), (0, s * 0.14, 0))
    light((0, -0.7, 2.6), 22, 0.2, "GlowPink")
    light((-1.4, -0.7, 1.7), 14, 0.2, "GlowYellow")
    light((1.4, -0.7, 1.7), 14, 0.2, "GlowYellow")
    return out


@asset()
def biscuit_fence():
    """1.6 long along x. Five iced fingers on two chocolate rails; repeats end to end."""
    out = [box("ChocLight", (0, 0.03, z), (1.6, 0.07, 0.10), 0) for z in (0.24, 0.50)]
    for i in range(5):
        x, h = -0.64 + 0.32 * i, 0.74 + 0.06 * (-1) ** i
        out.append(prism("Ginger", [(-0.115, 0), (0.115, 0), (0.12, h - 0.10), (0.07, h), (-0.07, h), (-0.12, h - 0.10)], 0.10, (x, -0.04, 0), (0, 0.03 * (-1) ** i, 0), 0.025))
        out.append(tube("Icing", [(x + 0.06 * (-1) ** k, -0.105, 0.14 + 0.095 * k) for k in range(6)], 0.02, segs=3))
        out += [ico(SWEETS[(i * 3) % 7], (x, -0.10, h - 0.10), 0.045, 1), ico("Snow", (x, -0.03, h), 0.105, 1, (1, 0.8, 0.5))]
    return out


# ---------------------------------------------------------------- more of the Baron's crag
@asset()
def lair_gate():
    """The Baron's gateway: two crooked pillars, an iron arch and a warm welcome."""
    out = []
    for s, h in ((-1, 2.0), (1, 1.75)):
        px, y, lean = s * 1.86, 0.0, s * 0.05
        col = [box(("StoneDark", "Stone", "StoneDark", "Stone")[i], (0.03 * (-1) ** i, 0, 0.02 + (i + 0.5) * h / 4), (0.62 - 0.03 * i, 0.60, h / 4 + 0.02), 0.06, (0, 0.03 * (-1) ** i, 0.09 * (-1) ** i)) for i in range(4)]
        col += [box("StoneLight", (0, 0, h + 0.06), (0.78, 0.76, 0.14), 0.04), mound((0, 0.05, h + 0.13), 0.36, 0.12)]
        col += move([swirl(HUMBUG * 5, [(0.30 * math.sin(math.pi * (0.06 + 0.88 * i / 8)), -0.33 * math.cos(math.pi * (0.06 + 0.88 * i / 8))) for i in range(9)], 20, 0.35)] + twist((0, 0, 0.31), 0.26, 0.30, (0, 0, 0), pleats=8), (0, 0, h + 0.44), (0, 0.18 * s, 0))
        col += [lathe("GlowPlum", [(0.06, 0), (0.10, 0.20), (0, 0.20)], (-s * 0.0, -0.45, h - 0.52), 6), lathe("Iron", [(0.13, 0), (0.04, 0.09), (0, 0.11)], (0, -0.45, h - 0.32), 6), beam("Iron", (0, -0.28, h - 0.18), (0, -0.48, h - 0.20), 0.04)]
        out += move(col, (px, y, 0), (0, lean, 0)) + [mound((px, -0.15, 0), 0.62, 0.26)]
        leaf = [tube("Iron", [(0.12 + 0.24 * i, 0, 0.12), (0.12 + 0.24 * i, 0, 1.30 + 0.14 * i - 0.10 * (i % 2))], 0.03, segs=5) for i in range(4)] + [cone("Iron", (0.12 + 0.24 * i, 0, 1.40 + 0.14 * i - 0.10 * (i % 2)), 0.065, 0.22, 5) for i in range(4)]
        leaf += [beam("Iron", (0.02, 0, z), (0.94, 0, z + 0.03), 0.06) for z in (0.30, 1.05)]
        leaf = leaf if s > 0 else move(leaf, scale=(-1, 1, 1))
        out += move(leaf, (s * 1.56, 0.18, 0), (0, 0, s * 1.15))
    lower, upper = [(-1.74, 0, 2.02), (-1.0, 0, 2.52), (0.05, 0, 2.70), (1.0, 0, 2.42), (1.74, 0, 1.80)], [(-1.74, 0, 2.20), (-0.95, 0, 2.80), (0.1, 0, 2.98), (1.0, 0, 2.66), (1.74, 0, 1.98)]
    out += [tube("Iron", curve(lower, 14), 0.05, segs=6), tube("Iron", curve(upper, 14), 0.05, segs=6)]
    out += [cone("Iron", p + Vector((0, 0, 0.13)), 0.07, 0.30, 5) for p in curve(upper, 8)[1:-1]] + [ball("Brass", p + Vector((0, 0, -0.12)), 0.09, segs=8) for p in curve(upper, 6)[1:-1]]
    board = [box("Brass", (0, 0, 0), (2.02, 0.10, 0.52), 0.04), box("Liquorice", (0, -0.04, 0), (1.92, 0.10, 0.42), 0.03), text("GlowPlum", "TURN BACK", (0, -0.11, 0), 0.38, 0.06), tube("Snow", along((-0.95, 0, 0.29), (0.95, 0, 0.29), 9), [0.03, 0.07, 0.06, 0.08, 0.06, 0.07, 0.08, 0.06, 0.03], segs=6)]
    out += move(board, (0.05, -0.12, 2.62), (0, 0.075, 0))
    light((0, -0.8, 2.35), 26, 0.2, "GlowPlum")
    light((-1.86, -0.85, 1.6), 16, 0.1, "GlowPlum")
    light((1.86, -0.85, 1.35), 16, 0.1, "GlowPlum")
    return out


@asset()
def keep_out():
    """The Baron's position on fun."""
    out = [beam("WoodDark", (0.03, 0.05, -0.1), (-0.06, 0.0, 1.12), 0.13)] + move(plank_sign("NO FUN", (0, 0, 0), 1.12, 0.40, 0.36, "Plank", "HumbugCream", 0, 0.10), (0, -0.10, 0.92), (0, -0.11, 0))
    out += [tube("Snow", along((-0.52, -0.09, 1.07), (0.54, -0.09, 1.19), 8), [0.03, 0.06, 0.07, 0.055, 0.075, 0.06, 0.07, 0.03], segs=6), mound((0, 0, 0), 0.42, 0.16)]
    out += move([cyl("HumbugCream", (0, 0, 0), 0.22, 0.08, 16, 0.02, FRONT)] + grumpy_face((0, -0.055, 0.02), 0.30), (-0.05, -0.10, 0.50), (0, 0.12, 0))
    return out


@asset()
def thorn():
    """A bare, bad-tempered tree."""
    trunk = curve([(0, 0, -0.1), (0.10, 0, 0.4), (-0.12, 0.05, 0.95), (0.10, 0, 1.5), (0.0, 0, 2.0), (0.24, 0, 2.5)], 11)
    out = [tube("RoofPlum", trunk, [0.24, 0.19, 0.16, 0.145, 0.13, 0.12, 0.105, 0.09, 0.075, 0.06, 0.045, 0.02], segs=7)]
    for pts in ([(-0.10, 0, 0.95), (-0.50, -0.05, 1.10), (-0.66, -0.1, 1.45), (-0.95, -0.1, 1.55)], [(0.08, 0, 1.35), (0.45, -0.1, 1.45), (0.55, -0.1, 1.85), (0.86, -0.05, 2.0)], [(0.02, 0, 1.75), (-0.30, 0.0, 1.95), (-0.34, 0.0, 2.3)],
                [(-0.5, -0.05, 1.10), (-0.80, -0.15, 1.02)], [(0.55, -0.1, 1.62), (0.86, -0.15, 1.52)]):
        n = 5 if len(pts) > 2 else 2
        out.append(tube("RoofPlum", curve(pts, n), [0.085 - 0.07 * i / n for i in range(n + 1)], segs=5))
        out += [cone("Wrapper", p + Vector((0.02, -0.03, 0.07)), 0.035, 0.17, 4, (0.3, rng.uniform(-0.9, 0.9), 0)) for p in curve(pts, n)[1:-1]]
    out += [cone("Wrapper", trunk[i] + Vector((s * 0.12, -0.06, 0)), 0.045, 0.20, 4, (0, s * 1.2, 0)) for i, s in ((2, 1), (4, -1), (6, 1), (8, -1))]
    out += [mound(p, r, h, 0.7, 1) for p, r, h in (((-0.60, -0.1, 1.40), 0.13, 0.08), ((0.52, -0.1, 1.72), 0.12, 0.08), ((0.86, -0.05, 2.0), 0.11, 0.08), ((-0.93, -0.1, 1.54), 0.10, 0.07))] + [mound((0, 0, 0), 0.42, 0.16)]
    return out


# ---------------------------------------------------------------- more of the mountain
def ski(m, x, y, h=1.5, lean=0.16, tilt=0.0):
    """One ski propped against a wall behind it."""
    body = [box(m, (0, 0, h / 2), (0.11, 0.045, h), 0.02), box(m, (0, -0.035, h + 0.05), (0.10, 0.045, 0.17), 0.02, (0.55, 0, 0)), box("Iron", (0, -0.035, h * 0.42), (0.09, 0.06, 0.2), 0)]
    return move(body, (x, y, 0), (-lean, tilt, 0))


@asset()
def lodge():
    """A log-built ski lodge with a balcony made for hot chocolate."""
    w, back, f = 4.1, 1.45, -0.95
    d, cy = back - f, (back + f) / 2
    out = [box("StoneDark", (0, cy, 0.62), (w, d, 1.32), 0.07)]
    for i in range(24):  # rubble stones
        out.append(box(("Stone", "StoneLight", "Stone")[i % 3], (-1.92 + (i % 8) * 0.55 + rng.uniform(-0.06, 0.06) - 0.12 * (i // 8 % 2), f - 0.02, 0.2 + 0.42 * (i // 8)), (rng.uniform(0.34, 0.50), 0.14, rng.uniform(0.24, 0.34)), 0.06, (0, rng.uniform(-0.1, 0.1), 0)))
    for i in range(6):  # logs, with the side logs poking out at the corners
        z = 1.42 + 0.245 * i
        out.append(cyl(("Wood", "Plank")[i % 2], (0, f, z), 0.135, w + 0.36, 10, 0, (0, math.pi / 2, 0)))
        for s in (-1, 1):
            out += [cyl(("Plank", "Wood")[i % 2], (s * w / 2, cy - 0.12, z + 0.02), 0.13, d + 0.30, 10, 0, (math.pi / 2, 0, 0)), cyl("WoodLight", (s * w / 2, f - 0.285, z + 0.02), 0.10, 0.03, 10, 0, FRONT), cyl("WoodLight", (s * (w / 2 + 0.18), f, z), 0.10, 0.03, 10, 0, (0, math.pi / 2, 0))]
    out.append(box("WoodDark", (0, cy, 2.05), (w - 0.15, d - 0.1, 1.5), 0))
    out += [prism("Plank", [(-w / 2, 0), (w / 2, 0), (0, 1.28)], 0.16, (0, f, 2.74), bevel=0.0), prism("Plank", [(-w / 2, 0), (w / 2, 0), (0, 1.28)], 0.1, (0, back, 2.74), bevel=0.0)]
    # the glazed gable
    out.append(prism("GlowWindow", [(-1.02, 0.12), (1.02, 0.12), (0, 0.80)], 0.08, (0, f - 0.07, 2.76), bevel=0))
    out += [beam("WoodDark", a, b, t, 0.10, 0.02) for a, b, t in (((-1.16, f - 0.10, 2.87), (1.16, f - 0.10, 2.87), 0.09), ((-1.14, f - 0.10, 2.84), (0.02, f - 0.10, 3.62), 0.09), ((1.14, f - 0.10, 2.84), (-0.02, f - 0.10, 3.62), 0.09), ((0, f - 0.10, 2.86), (0, f - 0.10, 3.58), 0.07), ((-0.52, f - 0.10, 2.86), (-0.52, f - 0.10, 3.2), 0.06), ((0.52, f - 0.10, 2.86), (0.52, f - 0.10, 3.2), 0.06))]
    out += move(big_roof(2.9, w, 2.76, 1.28, "RoofBrown", 0.42, 0.15, 0.32, 0.88), (0, cy - 0.12, 0), (0, 0, math.pi / 2))
    eave = 2.76 - 0.42 * 1.28 / (w / 2) + 0.12
    for s in (-1, 1):
        out.append(beam("WoodLight", (-s * 0.12, f - 0.72, 4.30), (s * 2.52, f - 0.72, eave), 0.17, 0.10, 0.03))
        out += icicles((s * 0.5, f - 0.72, 3.78), (s * 2.4, f - 0.72, eave - 0.02), 7, 0.26)
    # windows
    out += pane((-1.12, f - 0.14, 2.02), 0.86, 0.98, arch=False, frame="WoodDark", sill=False) + pane((1.12, f - 0.14, 2.02), 0.86, 0.98, arch=False, frame="WoodDark", sill=False) + pane((0, f - 0.14, 1.98), 0.72, 1.10, arch=False, frame="WoodDark", sill=False)
    out += pane((-1.12, f - 0.10, 0.72), 0.80, 0.56, arch=False, frame="WoodLight") + move(door((0, 0, 0), 0.6, 1.0, color="Green", frame="WoodLight"), (0.02, f - 0.05, 0.0))
    # balcony
    by = f - 0.62
    out += [box("Plank", (0, f - 0.32, 1.32), (w + 0.45, 0.72, 0.11), 0.03)] + [beam("WoodDark", (x, by, 0), (x, by, 2.02 if abs(x) > 1 else 1.3), 0.13) for x in (-2.12, -0.62, 0.62, 2.12)]
    out += [beam("WoodDark", (-2.2, by, 1.92), (2.2, by, 1.92), 0.10, 0.13), beam("WoodDark", (-2.2, by, 1.50), (2.2, by, 1.50), 0.07)]
    out += [prism("WoodLight", [(-0.075, 0), (0.075, 0), (0.11, 0.14), (0.05, 0.22), (0.11, 0.30), (0.075, 0.44), (-0.075, 0.44), (-0.11, 0.30), (-0.05, 0.22), (-0.11, 0.14)], 0.06, (-1.98 + 0.264 * i, by, 1.46), bevel=0) for i in range(16) if not 5 <= i <= 10]
    out.append(tube("Snow", along((-2.2, by, 2.0), (2.2, by, 2.0), 20), [0.03] + [0.075 + 0.025 * math.sin(i * 1.9) for i in range(18)] + [0.03], segs=7))
    out += fairy_lights([(-2.15, by - 0.10, 1.88), (-0.85, by - 0.10, 1.88)], 0.2, 0.09, 0.05) + fairy_lights([(0.85, by - 0.10, 1.88), (2.15, by - 0.10, 1.88)], 0.2, 0.09, 0.05)
    # the antler sign
    out += [box("WoodLight", (0, by - 0.12, 1.72), (1.56, 0.12, 0.50), 0.05), text("GlowWarm", "LODGE", (0, by - 0.20, 1.71), 0.42, 0.06), ball("Wood", (0, by - 0.14, 2.06), 0.13, (1.1, 0.7, 0.9), 10)]
    for s in (-1, 1):
        out += [tube("Antler", curve([(s * 0.08, by - 0.14, 2.10), (s * 0.36, by - 0.16, 2.20), (s * 0.62, by - 0.16, 2.46), (s * 0.60, by - 0.16, 2.72)], 6), 0.042, segs=6)] + [tube("Antler", [a, b], 0.034, segs=5) for a, b in (((s * 0.34, by - 0.16, 2.19), (s * 0.30, by - 0.18, 2.48)), ((s * 0.53, by - 0.16, 2.35), (s * 0.80, by - 0.18, 2.44)))]
    # skis, logs and a stone chimney
    for i, m in enumerate(("Red", "Red", "Blue", "Blue", "Yellow", "Yellow")):
        out += ski(m, 1.02 + 0.15 * i + 0.10 * (i // 2), f - 0.33, (1.42, 1.42, 1.30, 1.30, 1.5, 1.5)[i] * 0.86, 0.17, 0.04 * (-1) ** i)
    for x, z in ((-1.95, 0.12), (-1.70, 0.12), (-1.45, 0.12), (-1.82, 0.33), (-1.57, 0.33)):
        out += [cyl("Bark", (x, f - 0.36, z), 0.115, 0.42, 9, 0, FRONT), cyl("WoodLight", (x, f - 0.58, z), 0.09, 0.02, 9, 0, FRONT)]
    out += move(chimney((0, 0, 0), 1.5, 0.52, "Stone"), (1.22, 0.55, 2.95), (0, 0.03, 0)) + [box(("StoneDark", "StoneLight")[i % 2], (1.22 + 0.13 * (-1) ** i, 0.28, 3.5 + 0.2 * i), (0.2, 0.06, 0.14), 0.03) for i in range(4)]
    out += [snow_pile(p, r, h, 0.6) for p, r, h in (((-2.2, -1.1, 0), 0.5, 0.3), ((2.3, -1.2, 0), 0.5, 0.3))]
    light((0, by - 0.45, 1.95), 24, 0.2)
    light((-1.1, f - 0.55, 2.2), 24, 0.2)
    light((1.1, f - 0.55, 2.2), 24, 0.2)
    light((-1.0, f - 0.95, 0.85), 22, 0.15)
    light((0.35, f - 0.95, 1.05), 16, 0.12)
    light((0, f - 0.55, 3.05), 20, 0.2)
    return out


def shard(loc, r, h, tilt=(0, 0), glow=True):
    """One faceted ice crystal, some faces lit from inside."""
    turn = rng.uniform(0, 1)
    o = lathe("Ice", [(r * 0.7, -0.05), (r, 0.22 * h), (r * 0.86, 0.72 * h), (r * 0.12, h * 0.99), (0, h)], (0, 0, 0), 6, (0, 0, turn), 15)
    pick = ["GlowIce", "Ice", "IceWhite", "IceDeep", "Ice", "GlowIce"] if glow else ["Ice", "IceWhite", "IceDeep", "Ice", "IceWhite", "IceDeep"]
    paint_faces(o, lambda p: "IceDeep" if p.center.z < 0.16 * h else pick[(int((math.atan2(p.center.y, p.center.x) - turn) / TAU * 6 + 12) + (p.center.z > 0.72 * h)) % 6])
    return move(o, loc, (tilt[0], tilt[1], 0))


@asset()
def ice_crystals(v=0):
    h = (0.8, 1.4, 2.0)[v % 3]
    spots = [(0, 0, 1.0, 0.20, 0, 0.04), (-0.27, -0.06, 0.66, 0.15, 0.05, -0.28), (0.28, 0.0, 0.76, 0.16, 0, 0.26), (0.10, -0.26, 0.44, 0.12, 0.30, 0.12), (-0.16, -0.28, 0.32, 0.10, 0.35, -0.20), (0.44, -0.20, 0.36, 0.10, 0.25, 0.42), (-0.46, 0.05, 0.40, 0.11, 0, -0.48)]
    out = [shard((x * h * 0.75, y * h * 0.75, 0), r * (0.35 + h * 0.62), k * h, (a, b), i % 2 == 0) for i, (x, y, k, r, a, b) in enumerate(spots[:5 + v % 3])]
    light((0, -0.55 * h, 0.5 * h), (9, 16, 24)[v % 3], 0.2, "GlowIce")
    return out + [mound((0, 0, 0), 0.55 * h + 0.1, 0.14, 0.8)]


@asset()
def ice_arch():
    """Blocks of ice over a glowing core: light leaks out of every joint."""
    big, spring = 1.80, 1.06
    path = [Vector((-big, 0, z)) for z in (0.0, 0.53)] + arc_points((0, 0, spring), big, 180, 0, 19) + [Vector((big, 0, z)) for z in (0.53, 0.0)]
    out = [tube("GlowIce", path, 0.215, segs=8)]
    blocks = []

    def block(p, a, size, m):
        return box(m, p, size, 0.075, (rng.uniform(-0.05, 0.05), a + rng.uniform(-0.04, 0.04), rng.uniform(-0.05, 0.05)), 0.94)
    tones = ["Ice", "IceWhite", "IceDeep", "IceWhite"]
    for s in (-1, 1):
        blocks += [block((s * big, 0, 0.24), 0, (0.72, 0.74, 0.50), "IceDeep"), block((s * big, 0, 0.78), 0, (0.62, 0.64, 0.46), "IceWhite")]
    for i in range(9):
        a = math.pi * (i + 0.5) / 9
        blocks.append(block((-big * math.cos(a), 0, spring + big * math.sin(a)), a - math.pi / 2, (0.56, 0.58 + 0.05 * (i % 2), 0.56 + 0.06 * (i % 2)), tones[i % 4]))
    out += blocks + [snowfall(blocks, 0.13, 0.09, 48)]
    for x, y, r, h, a, b in ((-2.18, -0.25, 0.15, 0.95, 0.1, -0.25), (-1.62, -0.46, 0.11, 0.6, 0.25, 0.05), (2.2, -0.2, 0.16, 1.05, 0.1, 0.25), (1.66, -0.46, 0.12, 0.55, 0.25, -0.05), (-2.42, 0.0, 0.11, 0.55, 0, -0.45), (2.44, 0.05, 0.10, 0.5, 0, 0.45)):
        out.append(shard((x, y, 0), r, h, (a, b)))
    out += [shard((x, 0, spring + big + 0.20), r, h, (0.05, b)) for x, r, h, b in ((0, 0.11, 0.42, 0.0), (-0.20, 0.08, 0.28, -0.35), (0.20, 0.08, 0.30, 0.35))]
    for p in arc_points((0, -0.12, spring), big - 0.24, 155, 25, 11):
        h = rng.uniform(0.16, 0.32)
        out.append(cone("IceWhite", p - Vector((0, 0, h / 2 - 0.04)), 0.07, h, 6, (math.pi, 0, 0), 0.01))
    out += [mound((s * big, -0.1, 0), 0.72, 0.2) for s in (-1, 1)]
    light((0, -0.8, 2.5), 32, 0.3, "GlowIce")
    light((-1.5, -0.9, 1.0), 20, 0.3, "GlowIce")
    light((1.5, -0.9, 1.0), 20, 0.3, "GlowIce")
    return out


@asset()
def igloo():
    """Proper snow bricks, a warm doorway and somebody's wellies outside."""
    r, out = 1.08, []

    def brick(a0, a1, e0, e1, m, inner=0.86, outer=1.0, centre=(0, 0.12, 0)):
        bm = bmesh.new()
        v = {}
        for i, a in enumerate((a0, a1)):
            for j, e in enumerate((e0, e1)):
                for k, q in enumerate((r * inner, r * outer)):
                    v[i, j, k] = bm.verts.new((centre[0] + q * math.cos(e) * math.cos(a), centre[1] + q * math.cos(e) * math.sin(a), centre[2] + q * math.sin(e) * 1.02))
        for f in (((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)), ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)), ((0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)), ((0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)), ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1))):
            bm.faces.new([v[c] for c in f])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.035, segments=1, affect="EDGES")
        return from_bmesh(bm, m, sharp=50)

    tones = ("Snow", "SnowShade", "IceWhite", "Snow", "SnowShade")
    out.append(ball("IceDeep", (0, 0.12, 0), r * 0.93, segs=20))
    for row, n in enumerate((13, 12, 10, 7, 4)):
        e0, e1 = [math.radians(18.5 * row + k) for k in (0.0, 17.6)]
        for i in range(n):
            a0 = TAU * (i + 0.5 * (row % 2)) / n
            mid = (a0 + TAU * 0.5 / n) % TAU
            if row < 2 and abs(mid - 1.5 * math.pi) < 0.34:
                continue
            out.append(brick(a0 + 0.012, a0 + TAU / n - 0.012, e0, e1, tones[(i * 2 + row) % 5]))
    out.append(mound((0, 0.12, r * 0.96), 0.42, 0.18))
    # the porch
    for y, m in ((-1.18, "Snow"), (-0.92, "IceWhite")):
        for i in range(7):
            a = math.pi * (i + 0.5) / 7
            out.append(box(m if i % 2 else "SnowShade", (0.50 * math.cos(a), y, 0.10 + 0.56 * math.sin(a)), (0.24, 0.27, 0.29), 0.04, (0, math.pi / 2 - a + math.pi / 2, 0)))
    out += [prism("GlowWindow", [(0.40 * math.cos(math.pi * i / 10), 0.62 * math.sin(math.pi * i / 10)) for i in range(11)], 0.05, (0, -0.80, 0.0), bevel=0)]
    out += fairy_lights([tuple(p) for p in arc_points((0, -1.36, 0.10), 0.64, 175, 5, 6, 0.70)], 0.17, 0.02, 0.045)
    out += [cyl("Wood", (0.62, 0.0, 1.3), 0.03, 0.8, 6), flag("Red", (0.63, 0.0, 1.70), 0.52, 0.30, tail=True)]
    for x, t in ((0.86, 0.15), (1.06, -0.2)):
        out += move([cyl("GumYellow", (0, 0, 0.18), 0.075, 0.30, 10, 0.02), ball("GumYellow", (0, -0.07, 0.07), 0.09, (0.9, 1.5, 0.75), 10), cyl("Red", (0, 0, 0.32), 0.085, 0.05, 10)], (x, -1.18, 0), (0, 0, t))
    out += [mound((s * 0.9, -0.62, 0), 0.4, 0.2) for s in (-1, 1)]
    light((0, -1.0, 0.42), 26, 0.1)
    light((0, -1.75, 0.55), 22, 0.2)
    return out


@asset()
def slalom_gate(v=0):
    """v 0 is red, 1 is blue."""
    m = ("Red", "Blue")[v % 2]
    out = []
    for s in (-1, 1):
        out += [tube(m, [(s * 0.58, 0, -0.1), (s * 0.60, 0, 1.36)], 0.042, segs=8), ball("White", (s * 0.60, 0, 1.40), 0.075, segs=8), tube("White", [(s * 0.583, 0, 0.42), (s * 0.587, 0, 0.56)], 0.05, segs=8), mound((s * 0.58, 0, 0), 0.20, 0.10)]
    out += [flag(m, (-0.57, 0, 1.26), 1.15, 0.52, 0.045, 0.05), flag("White", (-0.57, -0.006, 1.20), 1.15, 0.06, 0.045, 0.06), flag("White", (-0.57, -0.006, 0.86), 1.15, 0.06, 0.045, 0.06)]
    out += [beam("White", (0.0 - 0.15 * math.cos(a), -0.055, 1.01 - 0.15 * math.sin(a)), (0.15 * math.cos(a), -0.055, 1.01 + 0.15 * math.sin(a)), 0.045, 0.04, 0) for a in (0.0, math.pi / 3, 2 * math.pi / 3)]
    out.append(tube("Snow", along((-0.5, 0, 1.27), (0.52, 0, 1.28), 7), [0.02, 0.045, 0.04, 0.05, 0.04, 0.045, 0.02], segs=6))
    return out


def toboggan(m):
    """A wooden toboggan with a curled nose, standing on its tail."""
    out = [tube("WoodLight", curve([(s * 0.17, 0, 0), (s * 0.17, 0, 0.80), (s * 0.17, -0.10, 1.02), (s * 0.17, -0.24, 0.98)], 8), 0.035, segs=6) for s in (-1, 1)]
    out += [box(m, (0, -0.05, 0.10 + 0.17 * i), (0.46, 0.05, 0.12), 0.02) for i in range(5)] + [tube("Cream", [(-0.17, -0.24, 0.98), (0, -0.30, 0.80), (0.17, -0.24, 0.98)], 0.02, segs=4)]
    return out


@asset()
def toboggan_gate():
    """The timber start gate at the top of the toboggan run."""
    out = []
    for s in (-1, 1):
        out += [beam("Wood", (s * 1.36, 0, -0.1), (s * 1.32, 0, 2.55), 0.22), beam("Wood", (s * 1.36, 0.75, -0.1), (s * 1.34, 0.05, 1.75), 0.13), beam("WoodDark", (s * 1.30, -0.01, 1.62), (s * 0.86, -0.01, 2.12), 0.12), mound((s * 1.36, 0, 0), 0.45, 0.22)]
        out += [box("WoodDark", (s * 1.36, 0, 0.42), (0.28, 0.28, 0.09), 0.02), box("WoodDark", (s * 1.34, 0, 1.5), (0.28, 0.28, 0.09), 0.02)]
    top = [beam("Wood", (-1.72, 0, 2.18), (1.72, 0, 2.22), 0.2), beam("Wood", (-1.62, 0, 2.86), (1.62, 0, 2.90), 0.16)]
    out += top + [box("Gold", (0, -0.12, 2.54), (2.76, 0.09, 0.58), 0.04), box("Blue", (0, -0.16, 2.54), (2.66, 0.09, 0.48), 0.03), text("GlowWarm", "TOBOGGANS", (0, -0.23, 2.54), 0.42, 0.06), snowfall(top, 0.13, 0.08)]
    out += move([star("GlowYellow", (0, 0, 0), 0.24, depth=0.12)], (0, -0.05, 3.20))
    for i in range(8):
        x = -1.12 + 0.32 * i
        out.append(prism(("Red", "GumYellow", "White", "Green")[i % 4], [(-0.13, 0), (0.13, 0), (0, -0.26)], 0.05, (x, -0.05, 2.08), (0, 0, 0), 0.012))
    out += move(toboggan("Red"), (1.86, -0.12, 0.0), (-0.16, 0.06, -0.15)) + move(toboggan("Green"), (-1.84, -0.10, 0.0), (-0.16, -0.08, 0.2)) + move(toboggan("Orange"), (-2.12, -0.32, 0.0), (-0.2, -0.18, 0.35))
    out += fairy_lights([(-1.4, -0.22, 2.22), (0, -0.22, 2.2), (1.4, -0.22, 2.24)], 0.2, 0.05, 0.05)
    light((0, -0.8, 2.5), 28, 0.25)
    light((-1.5, -0.8, 1.6), 12, 0.2)
    light((1.5, -0.8, 1.6), 12, 0.2)
    return out


if __name__ == "__main__":
    main()
