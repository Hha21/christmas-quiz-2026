"""The railway, the cable car and the fairground rides. See festive_lib.main() for the command line."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from festive_lib import *  # noqa: E402,F403

PALETTE.setdefault("EngineGreen", ("#17693f", "Satin"))
DARK = "#06070c"
RIGHT = math.pi / 2


# ---------------------------------------------------------------- helpers (cheaper cousins of the library's shapes)
def block(m, loc, size, chamfer=0.03, rot=(0, 0, 0), taper=1.0):
    """A box with one soft chamfer: 44 triangles, or 12 with chamfer=0."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        k = taper if v.co.z > 0 else 1.0
        v.co = Vector((v.co.x * size[0] * k, v.co.y * size[1] * k, v.co.z * size[2]))
    c = min(chamfer, min(size) * 0.4)
    if c > 0.001:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=c, segments=1, affect="EDGES")
    return from_bmesh(bm, m, loc, rot, sharp=50)


def beam(m, a, b, w, t=None, chamfer=0.02):
    """A timber from a to b: w wide sideways, t thick upwards."""
    a, b = Vector(a), Vector(b)
    d = b - a
    o = block(m, (0, 0, 0), (w, t or w, d.length), chamfer)
    o.data.transform(Matrix.Translation((a + b) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4())
    return o


def hoop(m, profile, loc=(0, 0, 0), segs=24, rot=(0, 0, 0), sharp=38):
    """Spin a closed (radius, z) outline around z: tyres, bands, rims."""
    bm = bmesh.new()
    rings = [[bm.verts.new((r * math.cos(TAU * k / segs), r * math.sin(TAU * k / segs), z)) for r, z in profile] for k in range(segs)]
    for k in range(segs):
        a, b = rings[k], rings[(k + 1) % segs]
        for i in range(len(profile)):
            j = (i + 1) % len(profile)
            bm.faces.new((a[i], b[i], b[j], a[j]))
    return from_bmesh(bm, m, loc, rot, sharp)


def plate(m, outline, depth, loc=(0, 0, 0), rot=(0, 0, 0), chamfer=0.015):
    """Like prism, but only the front and back rims are chamfered, so curved outlines stay cheap."""
    bm = bmesh.new()
    front = [bm.verts.new((x, -depth / 2, z)) for x, z in outline]
    back = [bm.verts.new((x, depth / 2, z)) for x, z in outline]
    n = len(outline)
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    for i in range(n):
        bm.faces.new((front[i], back[i], back[(i + 1) % n], front[(i + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if chamfer > 0.001:
        rim = [e for e in bm.edges if abs(e.verts[0].co.y - e.verts[1].co.y) < 1e-6]
        bmesh.ops.bevel(bm, geom=rim, offset=min(chamfer, depth * 0.45), segments=1, affect="EDGES", clamp_overlap=True)
    return from_bmesh(bm, m, loc, rot)


def loft(m, rings, segs=24, power=2.0, loc=(0, 0, 0), rot=(0, 0, 0), sharp=40):
    """A skin over rounded-rectangle rings (half width, half depth, z). power 2 is an ellipse, 4 is squarish."""
    bm = bmesh.new()
    rows = []
    for hx, hy, z in rings:
        row = []
        for k in range(segs):
            c, s = math.cos(TAU * (k + 0.5) / segs), math.sin(TAU * (k + 0.5) / segs)
            row.append(bm.verts.new((hx * math.copysign(abs(c) ** (2 / power), c), hy * math.copysign(abs(s) ** (2 / power), s), z)))
        rows.append(row)
    for x, y in zip(rows, rows[1:]):
        for k in range(segs):
            bm.faces.new((x[k], x[(k + 1) % segs], y[(k + 1) % segs], y[k]))
    bm.faces.new(list(reversed(rows[0])))
    bm.faces.new(rows[-1])
    return from_bmesh(bm, m, loc, rot, sharp)


def recolor(o, pick):
    """Repaint single faces. pick(centre, normal, index) returns a palette name, or None to leave the face alone."""
    me = o.data
    layer = me.color_attributes["Col"]
    cols = np.empty(len(me.loops) * 4, dtype=np.float32)
    layer.data.foreach_get("color", cols)
    cols = cols.reshape(-1, 4)
    for p in me.polygons:
        name = pick(p.center, p.normal, p.index)
        if name:
            cols[p.loop_start:p.loop_start + p.loop_total, :3] = rgb(name)
            mat = material(kind_of(name))
            at = me.materials.find(mat.name)
            if at < 0:
                me.materials.append(mat)
                at = len(me.materials) - 1
            p.material_index = at
    layer.data.foreach_set("color", cols.ravel())
    return o


def pillow(loc, w, d, h, nx=8, ny=6, base=None, rot=(0, 0, 0), lump=0.3):
    """A soft cushion of snow on a flat or curved top. base(x, y) gives the height of a curved top."""
    seed = rng.uniform(0, 50)
    bm = bmesh.new()
    grid = []
    for i in range(nx + 1):
        u = -1 + 2 * i / nx
        u = math.copysign(abs(u) ** 0.75, u)
        row = []
        for j in range(ny + 1):
            v = -1 + 2 * j / ny
            v = math.copysign(abs(v) ** 0.75, v)
            k = 1 - 0.10 * u * u * v * v
            wob = 1 + 0.05 * noise.noise(Vector((u * 2.3 + seed, v * 2.3, 4.0)))
            x, y = w / 2 * u * k * wob, d / 2 * v * k * wob
            body = max(0.0, (1 - abs(u) ** 4) * (1 - abs(v) ** 4)) ** 0.45
            z = h * body * (1 + lump * noise.noise(Vector((x * 2.2 + seed, y * 2.2, 0.0)))) + (base(x, y) if base else 0.0)
            row.append(bm.verts.new((x, y, z - (0.012 if body < 0.01 else 0))))
        grid.append(row)
    for i in range(nx):
        for j in range(ny):
            bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
    o = from_bmesh(bm, "Snow", (0, 0, 0), sharp=75, label="snow")
    if sum(p.normal.z * p.area for p in o.data.polygons) < 0:
        o.data.flip_normals()
    o.data.transform(Matrix.Translation(loc) @ Euler(rot).to_matrix().to_4x4())
    return o


def arc(r, a0, a1, n, cx=0.0, cz=0.0, rz=None):
    """n + 1 points (x, z) along an arc. Angles in degrees, 90 is up."""
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cz + (rz or r) * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def candy(points, r, colors=("Red", "White"), segs=7):
    """A striped stick: one coloured length between each pair of points."""
    return [tube(colors[i % len(colors)], [a, b], r, segs=segs) for i, (a, b) in enumerate(zip(points, points[1:]))]


def between(a, b, n):
    a, b = Vector(a), Vector(b)
    return [a.lerp(b, i / n) for i in range(n + 1)]


def bulb(m, p, size=0.045):
    return ico(m, p, size, 1)


def spark(m, loc, r, depth=0.05, inner=None, facing=0.0, points=5):
    """A small cheap star."""
    pts = [((r if i % 2 == 0 else (inner or r * 0.47)) * math.cos(TAU * i / (2 * points) + RIGHT),
            (r if i % 2 == 0 else (inner or r * 0.47)) * math.sin(TAU * i / (2 * points) + RIGHT)) for i in range(2 * points)]
    return plate(m, pts, depth, loc, (0, 0, facing), depth * 0.3)


def bow(m, loc, r, rot=(0, 0, 0), tails=True):
    """A ribbon bow with two loops, a knot and two tails, facing -Y."""
    out = [ball(m, (s * r * 0.52, 0, r * 0.18), r * 0.5, (1.05, 0.45, 0.62), 8, (0, -s * 0.35, 0)) for s in (-1, 1)]
    out += [ico(m, (0, -r * 0.14, 0.03 * r), r * 0.24, 1)]
    if tails:
        out += [beam(m, (s * r * 0.06, 0, 0), (s * r * 0.5, 0, -r * 0.8), 0.03, r * 0.3, 0) for s in (-1, 1)]
    return move(out, loc, rot)


def present(m, ribbon, loc, size, turn=0.0):
    """A wrapped box standing on loc."""
    w, d, h = size
    out = [block(m, (0, 0, h / 2), size, 0.02), block(ribbon, (0, 0, h / 2), (w * 0.2, d + 0.016, h + 0.016), 0),
           block(ribbon, (0, 0, h / 2), (w + 0.016, d * 0.2, h + 0.016), 0)]
    r = min(w, d) * 0.42
    out += [ball(ribbon, (s * r * 0.5, 0, h + r * 0.22), r * 0.5, (1.1, 0.6, 0.6), 6, (0, -s * 0.5, 0)) for s in (-1, 1)]
    return move(out, loc, (0, 0, turn))


def small_wreath(loc, r=0.13, facing=0.0):
    out = [torus("PineLight", (0, 0, 0), r, r * 0.36, (RIGHT, 0, 0), 11, 5)]
    out += [ico("Red", (r * math.cos(a), -r * 0.34, r * math.sin(a)), r * 0.17, 1) for a in (0.5, 1.9, 3.3)]
    out += bow("Red", (0, -r * 0.36, -r * 0.9), r * 0.75, tails=False)
    return move(out, loc, (0, 0, facing))


def arch_window(loc, w, h, facing=0.0, frame="Gold", glow="GlowWindow", bars=True, t=0.022):
    """A small lit window with a round top (h includes the arch), in a wall that faces -Y when facing is 0."""
    r = w / 2
    pts = [(-r, -h / 2), (r, -h / 2)] + arc(r, 0, 180, 6, 0, h / 2 - r)
    out = [plate(glow, pts, 0.03, (0, 0.0, 0), chamfer=0), tube(frame, [(x * 1.06, -0.012, z * 1.03) for x, z in pts], t, closed=True, segs=5)]
    if bars:
        out += [block(frame, (0, -0.016, 0), (t * 1.3, 0.03, h), 0), block(frame, (0, -0.016, h * 0.08), (w, 0.03, t * 1.3), 0)]
    return move(out, loc, (0, 0, facing))


def porthole(loc, r, facing=0.0, frame="Gold", glow="GlowWindow"):
    out = [cyl(glow, (0, 0, 0), r, 0.03, 12, rot=(RIGHT, 0, 0)), torus(frame, (0, -0.012, 0), r, r * 0.22, (RIGHT, 0, 0), 12, 5)]
    return move(out, loc, (0, 0, facing))


def lining(loc, w, h, facing=0.0, m="Gold", t=0.013):
    """A painted gold line round a panel."""
    pts = [(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)]
    return move([tube(m, pts, t, closed=True, segs=4)], loc, (0, 0, facing))


def barrel_roof(half, y0, y1, z, radius=1.0, thick=0.06, m="Red", snow=0.11, fill=None, nx=9, ny=7):
    """A curved vehicle roof, half wide each side, whose edges rest at height z. fill closes the gable below it."""
    a = math.degrees(math.asin(half / (radius + thick)))
    cz = z - radius * math.cos(math.radians(a))
    outer = arc(radius + thick, 90 - a, 90 + a, 10, 0, cz)
    inner = arc(radius, 90 + a, 90 - a, 10, 0, cz)
    mid, depth = (y0 + y1) / 2, y1 - y0
    out = [plate(m, outer + inner, depth, (0, mid, 0), chamfer=0.018)]
    if fill:
        k = 0.93
        out.append(plate(fill, arc(radius * k, 90 - a, 90 + a, 8, 0, cz + radius * (1 - k) * 0.85), depth - 0.2, (0, mid, 0), chamfer=0))
    if snow:
        out.append(pillow((0, mid, 0), half * 2 * 0.95, depth * 0.96, snow, nx, ny, lambda x, y: cz + math.sqrt((radius + thick) ** 2 - x * x)))
    return out


# ---------------------------------------------------------------- the train
def wheelset(name, y, r, parent, spokes=8, m="Red"):
    """Two spoked wheels on an axle, turning about x. The treads run on rails 0.8 apart."""
    out = [cyl("Iron", (0, 0, 0), 0.05, 0.74, 6, rot=(0, RIGHT, 0))]
    t = r * 0.15
    for s in (-1, 1):
        w = [recolor(hoop("Iron", [(r, -0.05), (r, 0.04), (r - t, 0.055), (r - 2.1 * t, 0.04), (r - 2.1 * t, -0.04)], segs=18),
                     lambda c, n, i: m if math.hypot(c.x, c.y) < r - t * 1.2 and c.z > -0.03 else None)]
        for k in range(spokes):
            a = TAU * k / spokes
            mid = (r - 1.6 * t) / 2 + 0.01
            w.append(block(m, (math.cos(a) * mid, math.sin(a) * mid, 0.0), (r - 1.6 * t, 0.042, 0.05), 0, (0, 0, a)))
        w.append(lathe("Gold", [(0.07, -0.02), (0.07, 0.05), (0.04, 0.075), (0, 0.08)], segs=9))
        out += move(w, (s * 0.4, 0, 0), (0, s * RIGHT, 0))
    return part(name, move(out, (0, y, r)), (0, y, r), parent)


def plough():
    """A candy-striped snowplough: two curved blades meeting in a prow."""
    nu, nv = 12, 5
    bm = bmesh.new()

    def at(u, v, back):
        side = abs(u)
        curl = 0.13 * math.sin(math.pi * min(1.0, v * 0.92 + 0.02))
        return Vector((u * 0.63, -1.35 + 0.30 * side ** 1.1 + curl + back, 0.04 + v * (0.44 + 0.08 * side)))
    front = [[bm.verts.new(at(-1 + 2 * i / nu, j / nv, 0)) for j in range(nv + 1)] for i in range(nu + 1)]
    rear = [[bm.verts.new(at(-1 + 2 * i / nu, j / nv, 0.055)) for j in range(nv + 1)] for i in range(nu + 1)]
    for i in range(nu):
        for j in range(nv):
            bm.faces.new((front[i][j], front[i + 1][j], front[i + 1][j + 1], front[i][j + 1]))
            bm.faces.new((rear[i][j], rear[i][j + 1], rear[i + 1][j + 1], rear[i + 1][j]))
        for j in (0, nv):
            bm.faces.new((front[i][j], rear[i][j], rear[i + 1][j], front[i + 1][j]))
    for i in (0, nu):
        for j in range(nv):
            bm.faces.new((front[i][j], front[i][j + 1], rear[i][j + 1], rear[i][j]))
    blade = recolor(from_bmesh(bm, "Red", sharp=50), lambda c, n, i: "White" if int((abs(c.x) / 0.63) * nu / 2) % 2 else None)
    lip = tube("Gold", [at(-1 + 2 * i / nu, 1.0, 0.03) for i in range(nu + 1)], 0.03, segs=6)
    return [blade, lip]


@asset("dynamic")
def loco():
    """The engine. Smoke leaves the chimney at x 0, y -0.70, z 1.90; the headlamp is at y -1.12, z 1.56."""
    cz = 1.02
    b = [block("Iron", (0, 0.10, 0.44), (0.60, 2.2, 0.20)), block("EngineGreen", (0, 0.12, 0.60), (1.20, 2.26, 0.07), 0.02)]
    b += [block("Gold", (s * 0.60, 0.12, 0.60), (0.035, 2.24, 0.045), 0) for s in (-1, 1)]
    b += [block("Red", (0, -1.01, 0.53), (1.18, 0.10, 0.20), 0.025)] + plough()
    # boiler and smokebox
    b.append(cyl("Red", (0, -0.10, cz), 0.40, 1.24, 24, rot=(RIGHT, 0, 0)))
    b += [hoop("Gold", [(0.39, -0.05), (0.432, 0), (0.39, 0.05)], (0, y, cz), 24, (RIGHT, 0, 0)) for y in (-0.45, 0.0, 0.44)]
    b.append(lathe("Iron", [(0.435, 0), (0.435, 0.29), (0.40, 0.335), (0.30, 0.365), (0, 0.38)], (0, -0.70, cz), 24, (RIGHT, 0, 0)))
    b.append(hoop("Gold", [(0.42, -0.03), (0.45, -0.015), (0.45, 0.02), (0.42, 0.035)], (0, -0.985, cz), 24, (RIGHT, 0, 0)))
    b += [torus("PineLight", (0, -1.10, cz), 0.275, 0.085, (RIGHT, 0, 0), 14, 6), spark("Gold", (0, -1.10, cz), 0.13, 0.06)] + bow("Red", (0, -1.19, cz - 0.27), 0.20)
    b += [bulb(FAIRY[i % 5], (0.275 * math.cos(a), -1.185, cz + 0.275 * math.sin(a)), 0.036) for i, a in enumerate([-0.55 + i * 0.708 for i in range(7)])]
    # headlamp
    b += [block("Iron", (0, -0.93, 1.42), (0.16, 0.14, 0.10), 0.02),
          lathe("Brass", [(0.09, -0.15), (0.15, -0.08), (0.165, 0.08), (0.185, 0.10), (0.185, 0.125), (0.145, 0.125)], (0, -0.96, 1.57), 16, (RIGHT, 0, 0)),
          lathe("GlowWhite", [(0.148, 0.12), (0.10, 0.155), (0, 0.17)], (0, -0.96, 1.57), 14, (RIGHT, 0, 0)),
          pillow((0, -0.96, 1.70), 0.24, 0.24, 0.07, 5, 4, lambda x, y: -x * x * 2.5)]
    # chimney with a dark hole, a bell for a steam dome, and a kettle keeping warm
    b.append(recolor(lathe("EngineGreen", [(0.17, 0), (0.135, 0.05), (0.11, 0.10), (0.118, 0.23), (0.20, 0.36), (0.205, 0.42), (0.18, 0.46), (0.18, 0.52), (0.14, 0.52), (0.125, 0.42), (0, 0.42)],
                           (0, -0.70, 1.38), 16), lambda c, n, i: DARK if c.z > 1.79 and math.hypot(c.x, c.y + 0.70) < 0.135 else None))
    b += [hoop("Gold", [(0.17, 0.44), (0.225, 0.455), (0.225, 0.505), (0.17, 0.525)], (0, -0.70, 1.38), 16),
          hoop("Gold", [(0.10, 0.10), (0.142, 0.12), (0.10, 0.15)], (0, -0.70, 1.38), 16)]
    b += [lathe("Gold", [(0.21, -0.02), (0.215, 0.02), (0.165, 0.07), (0.145, 0.17), (0.115, 0.24), (0.05, 0.275), (0, 0.28)], (0, -0.22, 1.40), 18),
          hoop("Red", [(0.14, 0.13), (0.172, 0.145), (0.165, 0.18), (0.13, 0.19)], (0, -0.22, 1.40), 18), ball("Gold", (0, -0.22, 1.70), 0.045, segs=8)]
    b += [lathe("Blue", [(0.07, 0), (0.105, 0.03), (0.10, 0.09), (0.06, 0.125), (0, 0.13)], (0, 0.22, 1.425), 12), ball("White", (0, 0.22, 1.565), 0.025, segs=6),
          tube("Blue", [(0.07, 0.20, 1.47), (0.14, 0.17, 1.49), (0.16, 0.16, 1.55)], [0.03, 0.022, 0.018], segs=5),
          tube("Iron", [(0, 0.13, 1.54), (0, 0.16, 1.63), (0, 0.28, 1.63), (0, 0.31, 1.54)], 0.016, segs=4)]
    # splashers, cylinders, steps
    for s in (-1, 1):
        for y in (-0.17, 0.60):
            b.append(plate("Red", arc(0.42, 37, 143, 8, 0, 0.34), 0.15, (s * 0.50, y, 0), (0, 0, RIGHT), 0.02))
            b.append(tube("Gold", [(s * 0.575, y + c, z) for c, z in arc(0.42, 37, 143, 8, 0, 0.34)], 0.018, segs=4))
        b += [cyl("Red", (s * 0.51, -0.70, 0.45), 0.13, 0.36, 14, rot=(RIGHT, 0, 0))]
        b += [cyl("Gold", (s * 0.51, -0.70 + k * 0.19, 0.45), 0.142, 0.04, 14, rot=(RIGHT, 0, 0)) for k in (-1, 1)]
        b += [cyl("Silver", (s * 0.49, -0.42, 0.45), 0.028, 0.30, 6, rot=(RIGHT, 0, 0))]
        b += [block("Iron", (s * 0.55, 1.02, z), (0.14, 0.24, 0.035), 0) for z in (0.24, 0.42)] + [block("Iron", (s * 0.52, 1.13, 0.40), (0.04, 0.04, 0.36), 0)]
    # cab
    b.append(block("EngineGreen", (0, 0.88, 1.06), (1.16, 0.74, 0.90), 0.045))
    b += barrel_roof(0.65, 0.40, 1.34, 1.475, m="Red", fill="EngineGreen", snow=0.12)
    for s in (-1, 1):
        f = s * RIGHT
        b += arch_window((s * 0.587, 0.88, 1.27), 0.42, 0.36, f, "Cream") + lining((s * 0.585, 0.88, 0.84), 0.58, 0.28, f)
        b += [spark("Gold", (s * 0.59, 0.88, 0.84), 0.10, 0.04, facing=f)]
        b += porthole((s * 0.47, 0.505, 1.33), 0.075)
        b += fairy_lights([(s * 0.44, -0.97, 1.21), (s * 0.44, -0.45, 1.24), (s * 0.44, 0.0, 1.24), (s * 0.44, 0.47, 1.24)], 0.15, 0.07, 0.036)
    b += porthole((0, 1.255, 1.2), 0.14, math.pi) + [block("Iron", (0, 1.30, 0.42), (0.10, 0.12, 0.08), 0.02)]
    b += [pillow((s * 0.49, -0.90, 0.63), 0.22, 0.30, 0.07, 4, 4) for s in (-1, 1)] + [pillow((0, -1.15, 0.45), 0.52, 0.20, 0.11, 6, 4)]
    body = part("loco", b)
    wheelset("wheels_1", -0.76, 0.19, body, 6)
    wheelset("wheels_2", -0.17, 0.34, body, 8)
    wheelset("wheels_3", 0.60, 0.34, body, 8)
    rods = []
    for s in (-1, 1):
        rods.append(block("Silver", (s * 0.505, 0.215, 0.18), (0.045, 0.90, 0.075), 0.015))
        rods += [cyl("Gold", (s * 0.515, y, 0.18), 0.062, 0.07, 10, rot=(0, RIGHT, 0)) for y in (-0.17, 0.60)]
    part("rods", rods, (0, 0.215, 0.18), body)


@asset("dynamic")
def tender():
    b = [block("Iron", (0, 0, 0.40), (0.60, 1.28, 0.16)), block("Red", (0, 0, 0.52), (1.22, 1.36, 0.10), 0.025)]
    b += [block("Gold", (s * 0.61, 0, 0.52), (0.03, 1.34, 0.04), 0) for s in (-1, 1)]
    b += [block("EngineGreen", (0, 0, 0.79), (1.08, 1.24, 0.46), 0.05)]
    # flared coping round the top
    for s in (-1, 1):
        b += [block("EngineGreen", (s * 0.565, 0, 1.06), (0.06, 1.28, 0.15), 0.018, (0, s * 0.35, 0)), block("Gold", (s * 0.592, 0, 1.135), (0.055, 1.34, 0.035), 0)]
        b += [block("EngineGreen", (0, s * 0.635, 1.06), (1.14, 0.06, 0.15), 0.018, (-s * 0.30, 0, 0)), block("Gold", (0, s * 0.66, 1.135), (1.22, 0.05, 0.035), 0)]
        b += lining((s * 0.548, 0, 0.80), 1.02, 0.27, s * RIGHT) + [spark("Gold", (s * 0.55, 0, 0.80), 0.105, 0.04, facing=s * RIGHT)]
    # coal: a heap, then loose lumps on top
    b.append(ico("Coal", (0, -0.16, 1.02), 0.5, 2, (1.0, 0.9, 0.42), 0.35, 20))
    for i in range(16):
        a, r = i * 2.4, 0.10 + 0.32 * math.sqrt(i / 16)
        b.append(ico("Coal" if i % 3 else "Iron", (r * math.cos(a) * 1.1, -0.18 + r * math.sin(a), 1.22 - r * 0.32), rng.uniform(0.075, 0.12), 1, rough=0.7, sharp=20))
    b += present("CandyRed", "Gold", (-0.27, 0.40, 1.02), (0.36, 0.34, 0.32), 0.15) + present("GumBlue", "White", (0.17, 0.42, 1.02), (0.30, 0.30, 0.24), -0.2)
    b += present("GumGreen", "Red", (0.40, 0.36, 1.02), (0.22, 0.26, 0.36), 0.1) + present("GumYellow", "GumPurple", (0.12, 0.42, 1.26), (0.22, 0.22, 0.16), 0.5)
    b += [beam("WoodLight", (0.30, -0.42, 1.12), (0.50, -0.05, 1.52), 0.04, None, 0), block("Silver", (0.275, -0.46, 1.10), (0.16, 0.03, 0.2), 0, (0.5, 0.3, 0.4))]
    b += [pillow((-0.36, -0.44, 1.10), 0.34, 0.34, 0.09, 5, 5), pillow((0.42, -0.50, 1.12), 0.26, 0.22, 0.07, 4, 4), pillow((0, 0.66, 1.15), 1.0, 0.09, 0.05, 6, 3)]
    b += [block("Iron", (0, s * 0.67, 0.40), (0.10, 0.10, 0.08), 0.02) for s in (-1, 1)]
    body = part("tender", b)
    wheelset("wheels_1", -0.37, 0.23, body)
    wheelset("wheels_2", 0.37, 0.23, body)


@asset("dynamic")
def coach():
    """Open excursion carriage. The deck (z 0.5) is clear for 0.65 around the middle: the token stands there."""
    b = [block("Iron", (0, 0, 0.33), (0.56, 2.40, 0.14))]
    b += [block("WoodLight" if i % 2 else "Plank", (-0.5 + i * 0.2, 0, 0.455), (0.197, 2.42, 0.09), 0.01) for i in range(6)]
    b.append(hoop("Gold", [(0.60, 0), (0.60, 0.006), (0.55, 0.006), (0.55, 0)], (0, 0, 0.5), 32))
    swoop = []
    for i in range(10):
        t = i / 9
        swoop.append((0.45 + 0.76 * t, 0.68 + 0.50 * t * t * (3 - 2 * t)))
    for s in (-1, 1):
        b += [block("Red", (s * 0.60, 0, 0.42), (0.08, 2.50, 0.15), 0.02), block("Gold", (s * 0.635, 0, 0.475), (0.025, 2.48, 0.035), 0)]
        for e in (-1, 1):
            side = [plate("Cream", [(1.21, 0.49), (0.45, 0.49)] + swoop, 0.06, chamfer=0.012), plate("Red", [(1.18, 0.50), (0.49, 0.50), (0.49, 0.66), (1.18, 0.74)], 0.08, chamfer=0.012)]
            side += [tube("Gold", [(y, 0, z) for y, z in swoop], 0.032, segs=6), ball("Gold", (0.45, 0, 0.67), 0.055, segs=8), beam("Gold", (0.49, 0, 0.675), (1.18, 0, 0.755), 0.095, 0.03, 0)]
            side += [spark("Gold", (0.98, s * -0.035, 0.62), 0.055, 0.05)]
            b += move(side, (s * 0.585, 0, 0), (0, 0, RIGHT), (e, 1, 1))
    for e in (-1, 1):
        y = e * 1.215
        top = arc(0.60, 0, 180, 10, 0, 1.17, 0.17)
        b += [plate("Cream", [(-0.60, 0.46), (0.60, 0.46)] + top, 0.07, (0, y, 0)), plate("Red", [(-0.53, 0.52), (0.53, 0.52), (0.53, 0.74), (-0.53, 0.74)], 0.10, (0, y, 0)),
              tube("Gold", [(px, y, pz) for px, pz in top], 0.035, segs=6), block("Gold", (0, y, 0.755), (1.08, 0.115, 0.03), 0)]
        b += [block("WoodDark", (0, e * 1.02, 0.56), (1.0, 0.28, 0.14), 0), block("Red", (0, e * 0.99, 0.67), (1.06, 0.38, 0.12), 0.045), block("RedDark", (0, e * 1.15, 0.94), (1.02, 0.09, 0.40), 0.04)]
        b += candy([(px, y, pz) for px, pz in arc(0.55, 0, 180, 14, 0, 1.16, 0.76)], 0.042)
        b += [bulb(FAIRY[i % 5], (px, y, pz), 0.05) for i, (px, pz) in enumerate(arc(0.60, 8, 172, 12, 0, 1.17, 0.83))]
        b += [spark("Gold", (0, y, 2.02), 0.15, 0.07)] + bow("Red", (0, y + e * 0.05, 1.36), 0.17, (0, 0, 0 if e < 0 else math.pi))
        b += [pillow((s * 0.30, y, 1.29), 0.46, 0.13, 0.06, 5, 3, lambda px, py, s=s: -0.2 * s * px) for s in (-1, 1)]
        b += garland([(-0.55, e * 1.265, 1.10), (0, e * 1.27, 1.12), (0.55, e * 1.265, 1.10)], 0.045, 0.09)
        b.append(block("Iron", (0, e * 1.27, 0.36), (0.10, 0.10, 0.08), 0.02))
    b += present("GumBlue", "White", (-0.30, 1.0, 0.73), (0.26, 0.24, 0.24), 0.3) + present("GumGreen", "Gold", (0.05, 1.02, 0.73), (0.22, 0.22, 0.18), -0.2)
    b += [block("EngineGreen", (0.30, -0.98, 0.755), (0.34, 0.30, 0.06), 0.02), block("Red", (0.30, -0.98, 0.79), (0.30, 0.08, 0.02), 0)]
    body = part("coach", b)
    wheelset("wheels_1", -0.78, 0.21, body)
    wheelset("wheels_2", 0.78, 0.21, body)


@asset("dynamic")
def guards_van():
    b = [block("Iron", (0, 0, 0.36), (0.58, 1.86, 0.14)), block("EngineGreen", (0, 0, 0.47), (1.24, 1.92, 0.11), 0.025)]
    b += [block("Gold", (s * 0.62, 0, 0.47), (0.03, 1.90, 0.04), 0) for s in (-1, 1)]
    b.append(block("Red", (0, -0.16, 0.98), (1.10, 1.46, 0.94), 0.045))
    b += [block("Cream", (0, -0.16, 0.86), (1.13, 1.49, 0.045), 0), block("Cream", (0, -0.16, 1.40), (1.13, 1.49, 0.06), 0)]
    for s in (-1, 1):
        f = s * RIGHT
        for y in (-0.56, 0.24):
            b += arch_window((s * 0.56, y, 1.13), 0.34, 0.42, f, "Cream", t=0.028)
        b += small_wreath((s * 0.575, -0.16, 1.14), 0.12, f)
        b += [block("RedDark", (s * 0.553, -0.80 + i * 0.183, 0.69), (0.02, 0.03, 0.28), 0) for i in range(8)]
        # veranda posts and rail
        b += [beam("Cream", (s * 0.55, 0.90, 0.5), (s * 0.55, 0.90, 1.47), 0.06, None, 0.012), beam("Gold", (s * 0.55, 0.57, 0.84), (s * 0.55, 0.90, 0.84), 0.04, None, 0)]
        b += [beam("Gold", (s * k, 0.90, 0.5), (s * k, 0.90, 0.84), 0.035, None, 0) for k in (0.18, 0.37)]
    b += [beam("Gold", (-0.55, 0.90, 0.85), (0.55, 0.90, 0.85), 0.05, None, 0), block("EngineGreen", (0, 0.575, 0.92), (0.40, 0.04, 0.84), 0.015)]
    b += arch_window((0, 0.60, 1.10), 0.24, 0.30, math.pi, "Cream") + arch_window((0, -0.895, 1.13), 0.36, 0.42, 0, "Cream", t=0.028)
    b += barrel_roof(0.65, -0.99, 0.99, 1.45, m="EngineGreen", fill="Red", snow=0.12, nx=9, ny=11)
    # lookout on the roof
    b.append(block("EngineGreen", (0, -0.02, 1.83), (0.66, 0.60, 0.34), 0.03))
    for s in (-1, 1):
        b += [block("GlowWindow", (s * 0.325, -0.02, 1.88), (0.03, 0.44, 0.15), 0), block("Cream", (s * 0.335, -0.02, 1.88), (0.035, 0.035, 0.17), 0)]
        b += [block("GlowWindow", (0, -0.02 + s * 0.295, 1.88), (0.48, 0.03, 0.15), 0), block("Cream", (0, -0.02 + s * 0.305, 1.88), (0.035, 0.035, 0.17), 0)]
    b += [block("Red", (0, -0.02, 2.015), (0.80, 0.74, 0.06), 0.02), pillow((0, -0.02, 2.04), 0.78, 0.72, 0.12, 6, 6)]
    # stove chimney with a hat, tail lantern, hanging lamp
    b += [tube("Iron", [(0.40, -0.66, 1.5), (0.40, -0.66, 1.98)], 0.055, segs=8), lathe("Iron", [(0.10, 0), (0.10, 0.03), (0, 0.11)], (0.40, -0.66, 2.03), 8),
          tube("Iron", [(0.40, -0.66, 1.98), (0.40, -0.66, 2.05)], 0.03, segs=5), pillow((0.40, -0.66, 2.09), 0.15, 0.15, 0.05, 4, 4)]
    for x, y, z, g in ((0, 0.955, 1.02, "GlowRed"), (0, 0.78, 1.42, "GlowWarm")):
        b += [lathe("Gold", [(0.075, 0), (0.075, 0.03), (0.055, 0.04)], (x, y, z - 0.10), 8), lathe(g, [(0.055, 0), (0.07, 0.05), (0.055, 0.12)], (x, y, z - 0.06), 8),
              lathe("Gold", [(0.08, 0), (0.03, 0.06), (0, 0.065)], (x, y, z + 0.06), 8)]
    b += fairy_lights([(s * 0.612, y, 1.43) for s, y in ((-1, 0.95), (-1, 0.3), (-1, -0.35), (-1, -0.97), (1, -0.97), (1, -0.35), (1, 0.3), (1, 0.95))], 0.17, 0.05, 0.036)
    b += [block("Iron", (0, s * 0.95, 0.38), (0.10, 0.10, 0.08), 0.02) for s in (-1, 1)]
    body = part("guards_van", b)
    wheelset("wheels_1", -0.58, 0.21, body)
    wheelset("wheels_2", 0.58, 0.21, body)


# ---------------------------------------------------------------- stations
def snow_strip(length, y, z, w, h, n=12):
    """Snow along a wall, whose ends match so that repeated sections join without a step."""
    bm = bmesh.new()
    rows = []
    for i in range(n + 1):
        x = -length / 2 + length * i / n
        a = TAU * i / n
        k = 1 + 0.22 * math.sin(a + y * 5) + 0.16 * math.sin(2 * a + 1 + z)
        edge = 1 + 0.10 * math.sin(3 * a + y)
        rows.append([bm.verts.new((x, y + w / 2 * edge * u, z + h * k * (1 - abs(u) ** 3) ** 0.6 - (0.02 if abs(u) == 1 else 0))) for u in (-1, -0.75, 0, 0.75, 1)])
    for a, b in zip(rows, rows[1:]):
        for k in range(4):
            bm.faces.new((a[k], b[k], b[k + 1], a[k + 1]))
    o = from_bmesh(bm, "Snow", sharp=75, label="snow")
    if sum(p.normal.z * p.area for p in o.data.polygons) < 0:
        o.data.flip_normals()
    return o


def clock(loc, r):
    """A lit clock face showing five to midnight."""
    out = [cyl("GlowWarm", (0, 0, 0), r, 0.05, 20, rot=(RIGHT, 0, 0)), torus("Gold", (0, -0.02, 0), r * 1.04, r * 0.15, (RIGHT, 0, 0), 20, 6)]
    for i in range(12):
        a = TAU * i / 12
        out.append(block("WoodDark", (r * 0.78 * math.sin(a), -0.032, r * 0.78 * math.cos(a)), (0.022 if i % 3 else 0.034, 0.012, r * 0.16), 0, (0, a, 0)))
    for a, n, w in ((-TAU / 12, 0.70, 0.030), (-TAU / 144, 0.46, 0.042)):
        out.append(block("Coal", (r * n / 2 * math.sin(a), -0.045, r * n / 2 * math.cos(a)), (w, 0.02, r * n), 0, (0, a, 0)))
    out.append(cyl("Gold", (0, -0.05, 0), 0.03, 0.03, 8, rot=(RIGHT, 0, 0)))
    return move(out, loc)


def iron_post(m, x, y, z0, z1, left=True, right=True):
    """A turned canopy post with fretted brackets."""
    h = z1 - z0
    out = [lathe(m, [(0.085, 0), (0.085, 0.12), (0.05, 0.17), (0.04, 0.5), (0.055, 0.53), (0.036, 0.57), (0.034, h - 0.42), (0.06, h - 0.38), (0.06, h - 0.33), (0.036, h - 0.3), (0.036, h)], (x, y, z0), 6)]
    for s in [k for k, on in ((-1, left), (1, right)) if on]:
        out.append(tube(m, [(x + s * (0.36 - px), y, z1 - 0.36 + pz) for px, pz in arc(0.34, 0, 90, 4)], 0.026, segs=4))
        out.append(torus(m, (x + s * 0.105, y, z1 - 0.115), 0.062, 0.02, (RIGHT, 0, 0), 7, 3))
        out.append(ico("Gold", (x + s * 0.105, y, z1 - 0.115), 0.032, 1))
    return out


def poster(loc, k):
    """A framed holiday poster: 0 a pine under a star, 1 a mug of cocoa, 2 a mountain."""
    out = [block("WoodDark", (0, 0, 0), (0.30, 0.04, 0.42), 0), block(("PlasterBlue", "PlasterYellow", "PlasterPink")[k], (0, -0.018, 0), (0.24, 0.02, 0.36), 0)]
    if k == 0:
        out += [plate("Pine", [(-0.08, z), (0.08, z), (0, z + 0.13)], 0.015, (0, -0.032, 0), chamfer=0) for z in (-0.13, -0.05)] + [spark("Gold", (0, -0.034, 0.115), 0.045, 0.015)]
    elif k == 1:
        out += [block("Red", (-0.01, -0.034, -0.05), (0.12, 0.015, 0.13), 0), torus("Red", (0.055, -0.034, -0.05), 0.035, 0.012, (RIGHT, 0, 0), 8, 4), ball("White", (-0.01, -0.034, 0.03), 0.06, (1, 0.2, 0.5), 8)]
    else:
        out += [plate("RoofBlue", [(-0.11, -0.13), (0.11, -0.13), (0.0, 0.10)], 0.015, (0, -0.032, 0), chamfer=0), plate("White", [(-0.04, 0.02), (0.04, 0.02), (0.0, 0.10)], 0.015, (0, -0.038, 0), chamfer=0)]
    return move(out, loc)


def big_window(loc, w, h, facing=0.0, frame="White"):
    """An arched window for buildings, with a snowy sill (about 260 triangles)."""
    out = arch_window((0, -0.01, 0), w, h, 0, frame, t=0.036)
    out += [block(frame, (0, -0.06, -h / 2 - 0.04), (w + 0.22, 0.17, 0.06), 0.015), pillow((0, -0.07, -h / 2 - 0.01), w + 0.16, 0.15, 0.05, 6, 3)]
    return move(out, loc, (0, 0, facing))


def front_door(loc, color="Red", frame="White", w=0.62, h=1.08):
    """A cheaper take on the library's door: panels, knob, wreath and step."""
    out = [block(color, (0, 0, h / 2), (w, 0.08, h), 0.015), block(frame, (0, -0.01, h + 0.05), (w + 0.24, 0.15, 0.11), 0.02), ico("Gold", (w * 0.36, -0.06, h * 0.46), 0.036, 1), block("Stone", (0, -0.18, 0.03), (w + 0.3, 0.32, 0.08), 0.02)]
    out += [block(frame, (s * (w / 2 + 0.05), -0.01, h / 2), (0.10, 0.13, h), 0.015) for s in (-1, 1)] + [block(color, (s * w * 0.22, -0.045, h * 0.24), (w * 0.32, 0.03, h * 0.30), 0.01) for s in (-1, 1)]
    return move(out + small_wreath((0, -0.075, h * 0.70), 0.15), loc)


def no_back_tiles(objs):
    """Drop the roof tiles on the far slope: nobody sees them."""
    keep = []
    for o in flatten([objs]):
        if o.name.startswith("shingles") and sum(v.co.y for v in o.data.vertices) > 0:
            bpy.data.objects.remove(o, do_unlink=True)
        else:
            keep.append(o)
    return keep


def snow_ridge(length, z, r):
    """Snow along the top of a pitched roof (ridge along x), closing the gap between its two blankets."""
    n = 8
    pts = [(-length / 2 + length * i / n, 0, z + 0.02 * math.sin(i * 2.1)) for i in range(n + 1)]
    return tube("Snow", pts, [r * (0.55 if i in (0, n) else 1 + 0.10 * math.sin(i * 1.7)) for i in range(n + 1)], segs=8)


def bench(loc, m="Red"):
    out = [block(m, (0, -0.13 + 0.10 * i, 0.36), (0.95, 0.08, 0.04), 0) for i in range(3)] + [block(m, (0, 0.15, 0.52 + 0.12 * i), (0.95, 0.04, 0.09), 0, (-0.12, 0, 0)) for i in range(2)]
    out += [block("Iron", (s * 0.40, 0, 0.18), (0.06, 0.30, 0.36), 0) for s in (-1, 1)] + [block("Iron", (s * 0.40, 0.15, 0.50), (0.05, 0.05, 0.36), 0) for s in (-1, 1)]
    out += [pillow((0.12, -0.02, 0.38), 0.62, 0.28, 0.08, 6, 4), pillow((0, 0.16, 0.69), 0.9, 0.09, 0.05, 6, 3)]
    return move(out, loc)


def suitcase(m, loc, size, turn=0.0):
    w, d, h = size
    out = [block(m, (0, 0, h / 2), size, 0.03), block("WoodDark", (-w * 0.27, 0, h / 2), (0.045, d + 0.02, h + 0.02), 0), block("WoodDark", (w * 0.27, 0, h / 2), (0.045, d + 0.02, h + 0.02), 0),
           torus("WoodDark", (0, 0, h), 0.05, 0.016, (RIGHT, 0, 0), 8, 4)]
    return move(out, loc, (0, 0, turn))


def little_tree(loc, h=1.6, tub="Red"):
    """A lit Christmas tree in a tub."""
    out = [lathe(tub, [(0.16, 0), (0.21, 0.24), (0.225, 0.24), (0.225, 0.28)], (0, 0, 0), 10), cyl("Bark", (0, 0, 0.32), 0.05, 0.16, 6)]
    k = h - 0.36
    for i, (r, z) in enumerate(((0.44, 0.0), (0.35, 0.30), (0.24, 0.58))):
        out.append(lathe("Pine" if i % 2 == 0 else "PineLight", [(r * 0.75, 0.0), (r, 0.03), (r * 0.45, 0.24 * k), (0, 0.44 * k)], (0, 0, 0.34 + z * k), 11))
        out.append(lathe("Snow", [(r * 0.62, 0.20 * k), (r * 0.40, 0.30 * k), (0, 0.47 * k)], (0, 0, 0.34 + z * k), 9))
        out += [bulb(FAIRY[(j + i) % 5], (r * 0.98 * math.cos(j * TAU / (7 - i) - 1.2), r * 0.98 * math.sin(j * TAU / (7 - i) - 1.2), 0.37 + z * k), 0.04) for j in range(7 - i)]
    out.append(spark("GlowYellow", (0, 0, h + 0.06), 0.13, 0.05))
    return move(out, loc)


@asset()
def station(v=0):
    """Platform 6.4 x 2.0 x 0.42, edge at y -1.0, for a track along x at y -1.75. v 0 is VILLAGE, 1 is MOUNTAIN."""
    up = v % 2 == 1
    wall, roof, trim, accent, words = (("PlasterCream", "RoofRed", "EngineGreen", "Red", "VILLAGE"), ("Plank", "RoofBlue", "RedDark", "RoofBlue", "MOUNTAIN"))[v % 2]
    top, cy, w, d, h = 0.42, 0.44, 3.4, 1.05, 2.05
    front = cy - d / 2
    # platform: a brick face, pale coping stones, worn flags
    out = [block("StoneDark" if up else "Brick", (0, 0.02, 0.18), (6.34, 1.92, 0.36), 0.02)]
    out += [block("StoneLight", (-2.954 + i * 0.4923, -0.87, 0.35), (0.475, 0.26, 0.14), 0.03) for i in range(13)]
    out += [block("Stone" if (i + j) % 3 else "StoneLight", (-2.88 + i * 0.64 + (0.16 if j else 0), -0.55 + j * 0.37, 0.385 + 0.008 * ((i * 7 + j * 3) % 3)), (0.62, 0.35, 0.06), 0) for i in range(10) for j in range(2) if abs(-2.88 + i * 0.64 + (0.16 if j else 0)) < 3.0]
    out += [block("Stone" if up else "BrickDark", (rng.uniform(-3.0, 3.0), -0.945, rng.choice((0.07, 0.16, 0.25))), (0.24, 0.03, 0.07), 0) for i in range(16)]
    # the building
    out += [block("StoneDark", (0, cy, top + 0.12), (w + 0.12, d + 0.12, 0.26), 0.04), block(wall, (0, cy, top + h / 2), (w, d, h), 0.04)]
    if up:
        out += [cyl("Wood" if i % 2 else "Plank", (0, front - 0.01, top + 0.34 + i * 0.2), 0.105, w + 0.26, 8, rot=(0, RIGHT, 0)) for i in range(9)]
    else:
        out += [block("Brick" if i % 2 else "BrickDark", (s * (w / 2 - (0.11 if i % 2 else 0.08)), front - 0.01, top + 0.32 + i * 0.2), (0.24 if i % 2 else 0.17, 0.09, 0.18), 0) for i in range(9) for s in (-1, 1)]
    fy = front - (0.10 if up else 0.0)
    out += front_door((0, fy, top + 0.02), "Teal" if up else "Green")
    for s in (-1, 1):
        out += big_window((s * 0.98, fy, top + 0.92), 0.58, 0.84)
    out += poster((-1.53, fy - 0.02, top + 0.78), 0) + poster((1.53, fy - 0.02, top + 0.78), 2 if up else 1)
    out += move(no_back_tiles(gable_roof(w, d, top + h, 0.60, roof, over=0.20, snow=0.2 if up else 0.17)) + [snow_ridge(w + 0.34, top + h + 0.66, 0.19)], (0, cy, 0))
    # canopy: slab, snow, striped valance, posts with brackets, fairy lights
    y0, y1, z0, z1, cw = front + 0.02, -0.93, top + 1.88, top + 1.72, 4.6
    tilt = math.atan2(z0 - z1, y0 - y1)
    out.append(box(roof, (0, (y0 + y1) / 2, (z0 + z1) / 2), (cw, math.hypot(y0 - y1, z0 - z1), 0.08), 0.02, (tilt, 0, 0)))
    out.append(snow_slab((-cw / 2 + 0.04, y0, z0 + 0.04), (cw / 2 - 0.04, y0, z0 + 0.04), (cw / 2 - 0.04, y1, z1 + 0.04), (-cw / 2 + 0.04, y1, z1 + 0.04), 0.13, 0.02, 0.92, (14, 5)))
    n = 25
    out += [plate(accent if i % 2 else "Cream", [(-0.088, 0.03), (0.088, 0.03), (0.088, -0.11), (0, -0.19), (-0.088, -0.11)], 0.045, (-cw / 2 + cw * (i + 0.5) / n, y1 - 0.02, z1 - 0.01), chamfer=0) for i in range(n)]
    out.append(block("Gold", (0, y1 - 0.03, z1 + 0.03), (cw + 0.04, 0.05, 0.05), 0.012))
    for x, l, r in ((-2.12, False, True), (-0.66, True, False), (0.66, False, True), (2.12, True, False)):
        out += iron_post(trim, x, -0.80, top, z1, l, r)
    out += fairy_lights([(cw * k, y1 - 0.06, z1 - 0.17) for k in (-0.5, -0.25, 0, 0.25, 0.5)], 0.23, 0.05, 0.042)
    # the name, in lit letters
    bw, sz = (2.95 if up else 2.45), z1 + 0.42
    out += [box("EngineGreen" if not up else "RoofBlue", (0, y1 + 0.02, sz), (bw, 0.10, 0.54), 0.03), text("GlowWarm", words, (0, y1 - 0.055, sz - 0.01), 0.50, 0.06)]
    out += [block("Gold", (0, y1, sz + s * 0.265), (bw + 0.06, 0.15, 0.055), 0.015) for s in (-1, 1)] + [block("Gold", (s * bw / 2, y1, sz), (0.055, 0.15, 0.56), 0.015) for s in (-1, 1)]
    out += [pillow((0, y1 + 0.02, sz + 0.285), bw + 0.02, 0.19, 0.10, 12, 4)] + [ball("Gold", (s * bw / 2, y1, sz + 0.33), 0.06, segs=8) for s in (-1, 1)]
    # clock turret
    tz = top + h + 0.42
    out += [block(wall if not up else "Wood", (0, cy - 0.10, tz + 0.32), (0.80, 0.72, 0.95), 0.03), block(trim, (0, cy - 0.10, tz + 0.80), (0.92, 0.84, 0.08), 0.02)] + clock((0, cy - 0.48, tz + 0.42), 0.27)
    out += [block(roof, (0, cy - 0.10, tz + 1.04), (1.06, 0.98, 0.42), 0.03, taper=0.14), loft("Snow", [(0.42, 0.38, 0.0), (0.40, 0.36, 0.05), (0.26, 0.24, 0.20), (0.10, 0.09, 0.32), (0.02, 0.02, 0.36)], 16, 4.0, (0, cy - 0.10, tz + 0.96)),
            spark("Gold", (0, cy - 0.10, tz + 1.46), 0.17, 0.06)]
    # platform life
    out += lamp((-3.0, -0.70, top), 1.75, energy=70) + lamp((3.0, -0.70, top), 1.75, energy=70) + bench((-2.62, -0.12, top), "Teal" if up else "Red")
    if up:
        # skis against the wall, a sledge, a wood pile
        for i, m in enumerate(("Red", "Yellow")):
            out += [beam(m, (2.05 + i * 0.13, -0.32, top + 0.02), (1.98 + i * 0.13, -0.10, top + 1.25), 0.075, 0.03, 0.01), ball(m, (1.975 + i * 0.13, -0.12, top + 1.27), 0.05, (0.75, 0.6, 1.4), 6)]
        out += [block("Red", (2.62, -0.30, top + 0.20 + 0.0 * i), (0.62, 0.07, 0.035), 0.01, (0, 0, 0)) for i in range(1)] + [block("Red", (2.62, -0.40 + i * 0.1, top + 0.20), (0.66, 0.08, 0.035), 0.01) for i in range(3)]
        out += [tube("Gold", [(2.28, y, top + 0.05), (2.85, y, top + 0.05), (3.0, y, top + 0.12), (3.0, y, top + 0.24)], 0.022, segs=5) for y in (-0.42, -0.18)]
        out += [cyl("WoodLight" if (i + j) % 2 else "Wood", (2.22 + i * 0.17 + j * 0.085, 0.55, top + 0.10 + j * 0.15), 0.085, 0.62, 8, rot=(RIGHT, 0, 0)) for j in range(3) for i in range(4 - j)]
        out += [pillow((2.48, 0.55, top + 0.46), 0.5, 0.6, 0.12, 5, 5), snow_pile((-2.5, 0.72, top), 0.62, 0.42, 0.55)]
    else:
        # luggage trolley
        out += [block("Wood", (2.52, -0.22, top + 0.20), (0.95, 0.50, 0.06), 0.015)] + [cyl("Red", (2.52 + sx * 0.33, -0.22 + sy * 0.24, top + 0.10), 0.10, 0.05, 10, rot=(RIGHT, 0, 0)) for sx in (-1, 1) for sy in (-1, 1)]
        out += [tube("Gold", [(2.95, y, top + 0.22), (3.0, y, top + 0.70)], 0.022, segs=5) for y in (-0.42, -0.02)] + [tube("Gold", [(3.0, -0.42, top + 0.70), (3.0, -0.02, top + 0.70)], 0.022, segs=5)]
        out += suitcase("ChocLight", (2.36, -0.24, top + 0.23), (0.50, 0.34, 0.26), 0.1) + suitcase("Teal", (2.38, -0.22, top + 0.50), (0.40, 0.28, 0.20), -0.12)
        out += present("CandyRed", "White", (2.78, -0.26, top + 0.23), (0.26, 0.28, 0.30), 0.2) + little_tree((2.55, 0.55, top), 1.7, "RedDark")
        out += [pillow((-2.55, 0.62, top + 0.05), 1.0, 0.62, 0.26, 7, 5)]
    out += [pillow((s * 2.45, 0.55, top - 0.01), 1.45, 0.86, 0.09, 8, 6) for s in (-1, 1)] + [pillow((s * 2.9, -0.86, top), 0.55, 0.24, 0.05, 6, 4) for s in (-1, 1)]
    light((0, -0.78, top + 1.40), 34, 0.10)
    for s in (-1, 1):
        light((s * 1.35, -0.66, top + 1.25), 30, 0.12)
        light((s * bw * 0.27, y1 - 0.55, sz + 0.05), 11, 0.10, "GlowWarm")
        light((s * 1.7, y1 - 0.35, z1 - 0.1), 6, 0.08, "GlowPink" if s < 0 else "GlowBlue")
    light((0, cy - 0.85, tz + 0.42), 9, 0.08)
    return out


@asset()
def viaduct():
    """One bay, 3.0 long: repeat along x. The deck top is z 0; the clear width between the parapets is 1.42."""
    r, spring = 1.10, -1.72
    ring = arc(r, 0, 180, 12, 0, spring)
    out = [plate("Stone", [(-1.5, -0.03), (1.5, -0.03), (1.5, -9), (r, -9)] + ring + [(-r, -9), (-1.5, -9)], 1.5, chamfer=0)]
    out.append(block("Snow", (0, 0, -0.03), (3.0, 1.46, 0.06), 0))
    for i in range(11):
        a = math.radians(180 * (i + 0.5) / 11)
        k = 0.36 if i == 5 else 0.27
        out.append(block("StoneLight" if i % 2 else "StoneDark", ((r + k / 2 - 0.02) * math.cos(a), -0.76, spring + (r + k / 2 - 0.02) * math.sin(a)), (0.29, 0.14 if i != 5 else 0.20, k), 0.02, (0, RIGHT - a, 0)))
    for s in (-1, 1):
        out += [block("StoneLight", (0, s * 0.79, -0.13), (3.0, 0.12, 0.13), 0), block("Stone", (0, s * 0.78, 0.07), (3.0, 0.14, 0.28), 0), snow_strip(3.0, s * 0.78, 0.205, 0.19, 0.10)]
        # long and short quoins up the pier, a snowy ledge where the arch springs and a wider foot
        for i in range(8):
            q = 0.30 if i % 2 else 0.18
            out.append(block("StoneLight" if i % 3 else "StoneDark", (s * (r - 0.02 + q / 2), -0.76, -2.14 - i * 0.40), (q, 0.08, 0.34), 0))
        out += [block("StoneLight", (s * 1.28, -0.78, spring - 0.06), (0.44, 0.20, 0.14), 0), block("Snow", (s * 1.28, -0.80, spring + 0.035), (0.42, 0.15, 0.06), 0)]
        out += [block("StoneDark", (s * 1.26, 0, -7.2), (0.48, 1.72, 3.6), 0), block("Snow", (s * 1.26, 0, -5.38), (0.46, 1.68, 0.06), 0)]
    out += [block("StoneDark", (-1.25 + i * 0.5, -0.79, -0.25), (0.14, 0.10, 0.12), 0) for i in range(6)]
    out += [cone("IceWhite", (x, -0.83, -0.19 - k / 2), 0.032, k, 5, (math.pi, 0, 0)) for x, k in ((-1.05, 0.26), (-0.93, 0.15), (-0.2, 0.2), (0.32, 0.3), (0.42, 0.16), (1.12, 0.22))]
    return out


# ---------------------------------------------------------------- rides
CABINS = ["CandyRed", "GumGreen", "GumYellow", "GumBlue", "CandyPink", "Mint", "GumPurple", "GumOrange"]


@asset("dynamic")
def ferris_wheel():
    """The big wheel. Turn 'wheel' about the y axis and give every cabin the opposite turn to keep it upright."""
    hz, big, gap = 3.47, 2.5, 0.43
    up = (RIGHT, 0, 0)
    st = [loft("EngineGreen", [(2.05, 1.05, 0), (2.05, 1.05, 0.05), (2.0, 1.0, 0.075)], 20, 5.0), loft("Red", [(1.85, 0.90, 0.07), (1.85, 0.90, 0.10), (1.82, 0.87, 0.12)], 20, 5.0)]
    st += [tube("Gold", [(1.86 * math.copysign(abs(math.cos(a)) ** 0.4, math.cos(a)), 0.91 * math.copysign(abs(math.sin(a)) ** 0.4, math.sin(a)), 0.105) for a in [TAU * (i + 0.5) / 20 for i in range(20)]], 0.022, True, 4)]
    for s in (-1, 1):
        a, b = Vector((s * 1.55, -0.80, 0.10)), Vector((s * 0.05, -0.66, hz))
        st += candy(between(a, b, 15), 0.085, ("Red", "White"), 7)
        st += [bulb("GlowWarm", a.lerp(b, t) + Vector((s * 0.05, -0.08, 0.02)), 0.045) for t in (0.1, 0.233, 0.367, 0.5, 0.633, 0.767)]
        st.append(tube("Red", [(s * 1.55, 0.80, 0.10), (s * 0.05, 0.66, hz)], 0.08, segs=6))
        st += [lathe("Gold", [(0.17, 0), (0.17, 0.05), (0.11, 0.09)], (s * 1.55, y, 0.11), 10) for y in (-0.80, 0.80)]
        st += [pillow((s * 1.50, 0.30, 0.115), 0.62, 1.0, 0.10, 5, 6), pillow((s * 1.80, -0.82, 0.05), 0.6, 0.42, 0.10, 5, 4)]
        # queue rails
        st += [tube("Gold", [(s * 0.55, -0.95, 0.05), (s * 0.55, -0.95, 0.55), (s * 1.15, -0.95, 0.55), (s * 1.15, -0.95, 0.05)], 0.026, segs=5), ball("Gold", (s * 0.55, -0.95, 0.57), 0.05, segs=6)]
    st += [block("StoneLight", (0, -1.08, 0.03), (0.90, 0.24, 0.08), 0.025)]
    st += [cyl("Iron", (0, 0, hz), 0.08, 1.44, 8, rot=up), lathe("Gold", [(0.21, -0.05), (0.21, 0.04), (0.13, 0.08)], (0, -0.68, hz), 14, up), lathe("Gold", [(0.19, -0.05), (0.19, 0.05)], (0, 0.68, hz), 10, up)]
    st += present("GumBlue", "White", (-1.22, -0.55, 0.12), (0.30, 0.28, 0.28), 0.3)
    stand = part("stand", st)
    w = []

    def at(r, a, y):
        return Vector((r * math.cos(a), y, hz + r * math.sin(a)))
    for y in (-gap, gap):
        seen = y < 0
        w += [torus("Red", (0, y, hz), big, 0.062, up, 48 if seen else 40, 6 if seen else 4), torus("Gold", (0, y, hz), 1.42, 0.038, up, 32 if seen else 24, 5 if seen else 4)]
        for k in range(16):
            a = TAU * k / 16
            w.append(beam("EngineGreen" if k % 2 == 0 else "Gold", at(0.16, a, y), at(big, a, y), 0.065 if k % 2 == 0 else 0.045, None, 0))
    w += [cyl("Gold", at(big, TAU * k / 8, 0), 0.036, 2 * gap, 6, rot=up) for k in range(8)]
    w += [lathe("Red", [(0.24, -0.50), (0.27, -0.46), (0.27, 0.46), (0.24, 0.50)], (0, 0, hz), 14, up)]
    y = -gap - 0.075
    w += [bulb(FAIRY[i % 5], at(big, TAU * i / 40, y), 0.066) for i in range(40)]
    w += [bulb("GlowWarm", at(1.42, TAU * (i + 0.5) / 16, y + 0.02), 0.052) for i in range(16)]
    w += [bulb("GlowYellow" if j % 2 else "GlowWarm", at(r, TAU * k / 8, y + 0.02), 0.05) for k in range(8) for j, r in enumerate((0.72, 1.06, 1.42, 1.78, 2.14))]
    w += [plate("Gold", [((0.62 if i % 2 == 0 else 0.30) * math.cos(TAU * i / 16 + RIGHT), (0.62 if i % 2 == 0 else 0.30) * math.sin(TAU * i / 16 + RIGHT)) for i in range(16)], 0.08, (0, -0.80, hz), chamfer=0.02),
          plate("GlowYellow", [((0.46 if i % 2 == 0 else 0.22) * math.cos(TAU * i / 16 + RIGHT), (0.46 if i % 2 == 0 else 0.22) * math.sin(TAU * i / 16 + RIGHT)) for i in range(16)], 0.06, (0, -0.85, hz), chamfer=0.015),
          ball("CandyRed", (0, -0.88, hz), 0.13, (1, 0.6, 1), 10)]
    wheel = part("wheel", w, (0, 0, hz), stand)
    for k in range(8):
        p = at(big, RIGHT - TAU * k / 8, 0)
        r, zc, m = 0.345, -0.44, CABINS[k]
        dome = [(r * math.cos(math.radians(t)), zc + r * math.sin(math.radians(t))) for t in (18, 38, 58, 76)]
        bowl = [(r * math.cos(math.radians(t)), zc + r * math.sin(math.radians(t))) for t in (-88, -62, -38, -8)]
        c = [lathe(m, dome, segs=12), lathe(m, bowl, segs=12), cyl("GlowWindow", (0, 0, zc + 0.03), 0.27, 0.18, 12)]
        c += [hoop("Gold", [(r - 0.03, z - 0.022), (r + 0.022, z), (r - 0.03, z + 0.022)], segs=12) for z in (zc + 0.105, zc - 0.045)]
        c += [block("Gold", (0.325 * math.cos(a), 0.325 * math.sin(a), zc + 0.03), (0.035, 0.035, 0.16), 0, (0, 0, a)) for a in [TAU * (i + 0.5) / 5 + 0.3 for i in range(5)]]
        c += [hoop("White", [(0.30, zc - 0.215), (0.325, zc - 0.165), (0.318, zc - 0.125)], segs=12)]
        c += [lathe("Snow", [(0.262, zc + 0.245), (0.20, zc + 0.318), (0.08, zc + 0.375)], segs=10), lathe("Gold", [(0.085, zc + 0.34), (0.085, zc + 0.41), (0.05, zc + 0.43)], segs=8), torus("Gold", (0, 0, -0.01), 0.05, 0.02, up, 7, 3)]
        part(f"cabin_{k}", move(c, p), p, wheel)


def carousel_deer(coat, cloth, trim="Gold"):
    """A galloping reindeer on its pole, facing +x, with the pole at x = y = 0."""
    a = [ball(coat, (0, 0, 0), 0.165, (1.5, 0.95, 1.0), 12), ball(coat, (0.17, 0, 0.03), 0.15, (1, 0.95, 1.05), 12), ball(coat, (-0.19, 0, 0.02), 0.155, (1, 0.95, 1), 12),
         tube(coat, [(0.18, 0, 0.05), (0.31, 0, 0.19), (0.37, 0, 0.36)], [0.13, 0.095, 0.08]), ball(coat, (0.42, 0, 0.40), 0.10, (1.3, 0.85, 0.92), 12), ball(coat, (0.535, 0, 0.355), 0.066, (1.2, 0.95, 0.85), 10),
         ball(coat, (-0.35, 0, 0.12), 0.06, (0.9, 0.7, 1.2), 8)]
    for pts in ([(0.20, 0.09, -0.05), (0.37, 0.10, -0.13), (0.42, 0.10, -0.32)], [(0.20, -0.09, -0.05), (0.40, -0.10, -0.07), (0.53, -0.10, -0.21)],
                [(-0.22, 0.09, -0.03), (-0.29, 0.10, -0.20), (-0.47, 0.10, -0.29)], [(-0.22, -0.09, -0.03), (-0.34, -0.10, -0.16), (-0.54, -0.10, -0.19)]):
        a.append(tube(coat, pts, [0.075, 0.055, 0.048], segs=8))
    out = [slim(clay(a, 0.03, 3), 440)]
    out += [ico("Coal" if coat != "Deer" else "WoodDark", p, 0.052, 1, (1, 1, 0.9)) for p in ((0.43, 0.10, -0.335), (0.55, -0.10, -0.225), (-0.49, 0.10, -0.30), (-0.56, -0.10, -0.195))]
    for s in (-1, 1):
        out += [tube(trim, [(0.38, s * 0.05, 0.47), (0.33, s * 0.12, 0.60), (0.36, s * 0.17, 0.74)], [0.026, 0.022, 0.018], segs=5), tube(trim, [(0.34, s * 0.11, 0.58), (0.43, s * 0.14, 0.67)], 0.018, segs=4),
                tube(trim, [(0.34, s * 0.145, 0.66), (0.26, s * 0.19, 0.73)], 0.017, segs=4), ico("Coal", (0.475, s * 0.076, 0.425), 0.02, 1), ico(coat, (0.345, s * 0.105, 0.44), 0.05, 1, (0.6, 1.4, 0.7))]
    out += [ico("Choc", (0.605, 0, 0.375), 0.032, 1), hoop(cloth, [(0.13, -0.12), (0.178, -0.11), (0.178, 0.11), (0.13, 0.12)], (0, 0, 0), 10, (0, RIGHT, 0)), ball(cloth, (-0.01, 0, 0.155), 0.10, (1.15, 0.9, 0.5), 6)]
    out += [hoop(trim, [(0.15, x - 0.02), (0.192, x), (0.15, x + 0.02)], (0, 0, 0), 10, (0, RIGHT, 0)) for x in (-0.115, 0.115)]
    out += [torus(cloth, (0.27, 0, 0.155), 0.105, 0.03, (0, 0.75, 0), 9, 3), ico(trim, (0.355, 0, 0.075), 0.04, 1)]
    return out


def carousel_sleigh():
    side = [(-0.36, -0.17), (0.26, -0.17), (0.38, -0.07), (0.45, 0.12), (0.38, 0.17), (0.28, 0.03), (0.04, 0.0), (-0.12, 0.08), (-0.26, 0.28), (-0.40, 0.36), (-0.46, 0.24)]
    out = [block("Red", (-0.04, 0, -0.13), (0.62, 0.34, 0.07), 0.015), block("Red", (-0.36, 0, 0.09), (0.07, 0.34, 0.46), 0.02, (0, -0.2, 0)), block("Red", (0.34, 0, -0.02), (0.06, 0.34, 0.26), 0.02, (0, 0.4, 0)), block("EngineGreen", (-0.18, 0, -0.03), (0.30, 0.32, 0.13), 0.04)]
    for s in (-1, 1):
        out += [plate("Red", side, 0.055, (0, s * 0.18, 0), chamfer=0.012), tube("Gold", [(x, s * 0.185, z) for x, z in side[3:]], 0.024, segs=5), spark("Gold", (-0.12, s * 0.215, -0.06), 0.07, 0.03)]
        out += [tube("Gold", [(-0.44, s * 0.16, -0.31), (0.30, s * 0.16, -0.31), (0.46, s * 0.16, -0.24), (0.53, s * 0.16, -0.10), (0.47, s * 0.16, -0.03)], 0.026, segs=5)] + [block("Gold", (x, s * 0.16, -0.24), (0.035, 0.035, 0.14), 0) for x in (-0.26, 0.18)]
    return out + present("GumBlue", "White", (0.17, 0.03, -0.09), (0.20, 0.22, 0.24), 0.2) + present("GumGreen", "Gold", (-0.20, -0.05, 0.04), (0.18, 0.18, 0.18), -0.2)


def carousel_swan():
    body = [ball("White", (-0.02, 0, -0.04), 0.20, (1.6, 0.98, 0.85), 12), tube("White", [(0.20, 0, 0.0), (0.38, 0, 0.12), (0.36, 0, 0.30), (0.34, 0, 0.42), (0.40, 0, 0.50)], [0.13, 0.088, 0.066, 0.064, 0.07]), ball("White", (0.43, 0, 0.50), 0.082, (1.15, 0.9, 0.95), 10),
            tube("White", [(-0.24, 0, 0.0), (-0.38, 0, 0.09), (-0.48, 0, 0.22)], [0.13, 0.09, 0.03])]
    out = [slim(clay(body, 0.032, 3), 480), cone("Orange", (0.555, 0, 0.475), 0.042, 0.13, 7, (0, RIGHT + 0.25, 0)), torus("Red", (0.365, 0, 0.27), 0.072, 0.026, (0, 0.1, 0), 9, 4), ico("Gold", (0.44, 0, 0.24), 0.036, 1),
           lathe("Gold", [(0.045, 0), (0.065, 0.075), (0.03, 0.045)], (0.42, 0, 0.57), 6)]
    for s in (-1, 1):
        out += [ball("White", (-0.10, s * 0.20, 0.07), 0.21, (1.35, 0.30, 0.72), 10, (s * -0.25, 0.42, 0)), ball("SnowShade", (-0.20, s * 0.225, 0.02), 0.15, (1.35, 0.30, 0.6), 8, (s * -0.25, 0.42, 0)), ico("Coal", (0.485, s * 0.062, 0.525), 0.018, 1)]
    return out + [hoop("Red", [(0.14, -0.10), (0.206, -0.09), (0.206, 0.09), (0.14, 0.10)], (0.02, 0, -0.03), 12, (0, RIGHT, 0))] + [hoop("Gold", [(0.17, x - 0.02), (0.216, x), (0.17, x + 0.02)], (0.02, 0, -0.03), 12, (0, RIGHT, 0)) for x in (-0.095, 0.095)]


@asset("dynamic")
def carousel():
    """Turn 'top' about z (it runs anticlockwise seen from above) and slide ride_0 to ride_5 up and down by about 0.15."""
    b = [lathe("StoneLight", [(1.70, 0), (1.70, 0.07), (1.67, 0.10), (1.60, 0.10)], segs=24), lathe("Red", [(1.60, 0.09), (1.60, 0.20), (1.57, 0.23)], segs=24), hoop("Gold", [(1.59, 0.19), (1.625, 0.215), (1.59, 0.24)], segs=24)]
    b += [bulb("GlowWarm", (1.615 * math.cos(TAU * i / 20), 1.615 * math.sin(TAU * i / 20), 0.145), 0.044) for i in range(20)]
    b += [pillow((1.50 * math.cos(a), 1.50 * math.sin(a), 0.03), 0.85, 0.34, 0.14, 6, 4, rot=(0, 0, a + RIGHT)) for a in (0.35, 2.3, 3.6, 5.6)]
    base = part("base", b)
    segs = 24
    t = [recolor(lathe("WoodLight", [(1.50, 0.23), (1.52, 0.25), (1.52, 0.31), (0, 0.31)], segs=segs), lambda c, n, i: "Plank" if n.z > 0.9 and int((math.atan2(c.y, c.x) % TAU) / TAU * segs) % 2 else None),
         hoop("Gold", [(1.50, 0.255), (1.55, 0.28), (1.50, 0.325)], segs=segs)]
    # middle: a mirrored drum
    t += [cyl("Red", (0, 0, 1.36), 0.44, 2.10, 8, rot=(0, 0, TAU / 16)), lathe("Gold", [(0.52, 0.31), (0.52, 0.40), (0.45, 0.46)], segs=8, rot=(0, 0, TAU / 16)), lathe("Gold", [(0.45, 1.98), (0.60, 2.12), (0.60, 2.2)], segs=8, rot=(0, 0, TAU / 16))]
    for k in range(8):
        a = TAU * k / 8
        t += arch_window((0.412 * math.cos(a), 0.412 * math.sin(a), 1.20), 0.25, 1.26, a + RIGHT, "Gold", "IceWhite", False, 0.022)
        a += TAU / 16
        t += [bulb("GlowWarm", (0.455 * math.cos(a), 0.455 * math.sin(a), z), 0.04) for z in (0.85, 1.55)]
    # striped canopy
    prof = [(1.70, 2.40), (1.30, 2.56), (0.90, 2.76), (0.52, 2.99), (0.22, 3.21), (0.09, 3.30), (0, 3.32)]
    t.append(recolor(lathe("Red", prof, segs=segs), lambda c, n, i: "Cream" if n.z < -0.9 or int((math.atan2(c.y, c.x) % TAU) / TAU * segs) % 2 else None))
    t += [hoop("EngineGreen", [(1.66, 2.16), (1.715, 2.16), (1.715, 2.38), (1.66, 2.42)], segs=segs)] + [hoop("Gold", [(1.69, z - 0.028), (1.745, z), (1.69, z + 0.028)], segs=segs) for z in (2.17, 2.39)]
    for i in range(segs):
        a = TAU * (i + 0.5) / segs
        t.append(plate("Cream" if i % 2 else "Red", [(-0.19, 0.02), (0.19, 0.02)] + arc(0.19, 0, -180, 4)[1:-1], 0.04, (1.675 * math.cos(a), 1.675 * math.sin(a), 2.15), (0, 0, a + RIGHT), 0))
    t += [bulb(FAIRY[i % 5], (1.745 * math.cos(TAU * i / 25), 1.745 * math.sin(TAU * i / 25), 2.28), 0.054) for i in range(25)]
    rs, zs = [p[0] for p in prof][::-1], [p[1] for p in prof][::-1]
    t += [bulb("GlowWarm", (r * math.cos(TAU * k / 8), r * math.sin(TAU * k / 8), float(np.interp(r, rs, zs)) + 0.035), 0.04) for k in range(8) for r in (1.55, 1.30, 1.05)]
    # snow slipping down the canopy
    bm = bmesh.new()
    rows = []
    for j in range(5):
        row = []
        for k in range(segs):
            a = TAU * k / segs
            r = 0.05 + (0.66 + 0.16 * math.sin(3 * a + 0.6) + 0.10 * math.sin(5 * a + 1.0)) * (j / 4) ** 0.8
            row.append(bm.verts.new((r * math.cos(a), r * math.sin(a), float(np.interp(r, rs, zs)) + (0.10, 0.11, 0.105, 0.085, -0.01)[j])))
        rows.append(row)
    for x, y in zip(rows, rows[1:]):
        for k in range(segs):
            bm.faces.new((x[k], y[k], y[(k + 1) % segs], x[(k + 1) % segs]))
    bm.faces.new(rows[0])
    snow = from_bmesh(bm, "Snow", sharp=75)
    if sum(p.normal.z * p.area for p in snow.data.polygons) < 0:
        snow.data.flip_normals()
    t += [snow, lathe("Gold", [(0.10, 3.36), (0.07, 3.41), (0.03, 3.45)], segs=8), spark("GlowYellow", (0, 0, 3.50), 0.17, 0.07)]
    rides = [("Deer", "Red"), None, ("White", "Blue"), ("Deer", "Green"), None, ("White", "Red")]
    places = []
    for k in range(6):
        a = TAU * k / 6 - RIGHT
        places.append((a, Vector((1.10 * math.cos(a), 1.10 * math.sin(a), 0.98 + (0.10 if k % 2 else -0.06)))))
        t.append(tube("Gold", [(places[k][1].x, places[k][1].y, 0.30), (places[k][1].x, places[k][1].y, 2.36)], 0.03, segs=6))
    turning = part("top", t, (0, 0, 0), base)
    for k, (a, p) in enumerate(places):
        objs = carousel_deer(*rides[k]) if rides[k] else carousel_sleigh() if k == 1 else carousel_swan()
        part(f"ride_{k}", move(objs, p, (0, 0, a + RIGHT), 1.12), p, turning)


# ---------------------------------------------------------------- along the line
@asset()
def trestle():
    """One bay, 1.5 long: repeat along x. The deck top is z 0."""
    out = [block("Plank" if i % 2 else "WoodLight", (-0.6 + i * 0.3, 0, -0.06), (0.25, 1.5, 0.12), 0.018) for i in range(5)]
    out += [block("Wood", (0, s * 0.46, -0.22), (1.5, 0.16, 0.20), 0) for s in (-1, 1)] + [block("WoodDark", (0, 0, -0.41), (0.20, 1.5, 0.18), 0)]

    def leg(z):
        return 0.50 + 0.45 * (-z - 0.45) / 7.55
    for s in (-1, 1):
        out.append(beam("Wood", (0, s * leg(-0.45), -0.45), (0, s * leg(-8.0), -8.0), 0.18))
        out += [block("Wood", (0, s * leg(z), z), (1.5, 0.09, 0.13), 0) for z in (-2.5, -5.0)] + [block("Snow", (0, s * leg(-2.5), -2.42), (1.5, 0.10, 0.04), 0)]
        out += [beam("WoodDark", (0, s * (leg(-1.4) + 0.05), -2.5), (k * 0.75, s * (leg(-1.4) + 0.05), -0.36), 0.08, 0.10, 0) for k in (-1, 1)]
        out.append(snow_strip(1.5, s * 0.69, 0.0, 0.12, 0.055, 6))
    levels = (-0.5, -2.5, -5.0, -7.5)
    for a, b in zip(levels, levels[1:]):
        out.append(beam("WoodDark", (-0.05, -leg(b), b), (-0.05, leg(b), b), 0.09, 0.13, 0))
        out += [beam("Wood", (0.06 * s, -s * leg(a), a), (0.06 * s, s * leg(b), b), 0.07, 0.10, 0) for s in (-1, 1)]
    return out + [cone("IceWhite", (x, -0.75, -0.12 - k / 2), 0.03, k, 5, (math.pi, 0, 0)) for x, k in ((-0.3, 0.22), (0.32, 0.15))]


def lantern(loc, glow="GlowWarm", r=0.09, energy=16.0, spill="GlowWarm"):
    """A hanging lantern with a real light. loc is its middle."""
    out = [lathe("Iron", [(r, 0), (r, 0.02), (r * 0.7, 0.035)], (0, 0, -r * 1.5), 6), lathe(glow, [(r * 0.65, 0), (r * 0.85, r * 1.1), (r * 0.65, r * 2.2)], (0, 0, -r * 1.2), 6),
           lathe("Iron", [(r * 1.25, 0), (r * 0.4, r * 0.8), (0, r)], (0, 0, r), 6), torus("Iron", (0, 0, r * 2.2), r * 0.35, 0.012, (RIGHT, 0, 0), 7, 4)]
    if energy:
        out.append(light((0, -r * 2.2, 0), energy, 0.07, spill))
    return move(out, loc)


@asset()
def tunnel_portal():
    """Faces -Y with its face at y 0. Opening 1.9 wide, 2.4 high, closed by darkness 0.5 further in."""
    r, spring, w = 0.95, 1.45, 1.85
    curve = arc(r, 180, 0, 12, 0, spring)
    out = [recolor(plate("Stone", [(-w, 0), (-r, 0)] + curve + [(r, 0), (w, 0), (w, 2.72), (1.15, 3.06), (-1.15, 3.06), (-w, 2.72)], 0.60, (0, 0.30, 0), chamfer=0),
                   lambda c, n, i: "#22252f" if abs(n.y) < 0.5 and math.hypot(c.x, max(0.0, c.z - spring)) < 0.98 else None)]
    out.append(block(DARK, (0, 0.50, 1.25), (2.0, 0.08, 2.6), 0))
    for i in range(13):
        a = math.radians(180 * (i + 0.5) / 13)
        k = 0.50 if i == 6 else 0.32
        out.append(block("StoneLight" if i % 2 == 0 else "StoneDark", ((r + k / 2 - 0.02) * math.cos(a), -0.05, spring + (r + k / 2 - 0.02) * math.sin(a)), (0.25 if i != 6 else 0.30, 0.22 if i != 6 else 0.32, k), 0.03, (0, RIGHT - a, 0)))
    for s in (-1, 1):
        for i in range(4):
            q = 0.34 if i % 2 else 0.46
            out.append(block("StoneLight" if i % 2 else "StoneDark", (s * (r - 0.02 + q / 2), -0.05, 0.19 + i * 0.36), (q, 0.22, 0.33), 0.03))
        out += [block(m, (s * x, -0.02, z), (k, 0.10, 0.27), 0.025) for x, z, k, m in ((1.60, 0.55, 0.36, "StoneLight"), (1.62, 1.25, 0.34, "StoneDark"), (1.52, 1.75, 0.42, "StoneLight"), (1.62, 2.28, 0.34, "StoneDark"), (1.28, 2.52, 0.38, "StoneLight"))]
        # wing wall, stepping down towards the viewer
        wing = [plate("Stone", [(0, 0), (1.35, 0), (1.35, 0.95), (0.95, 1.0), (0.90, 1.45), (0.48, 1.5), (0.44, 2.0), (0, 2.05)], 0.34, chamfer=0.03)]
        wing += [block("StoneLight", (x, 0, z), (k, 0.44, 0.12), 0.03) for x, z, k in ((0.22, 2.08, 0.50), (0.70, 1.54, 0.50), (1.15, 1.04, 0.50))]
        wing += [pillow((x, 0, z), 0.52, 0.46, 0.15, 5, 5) for x, z in ((0.22, 2.13), (0.70, 1.59), (1.15, 1.09))]
        wing += [block("StoneDark" if i % 2 else "StoneLight", (0.24 + (i % 3) * 0.40, -0.16, 0.28 + (i // 3) * 0.42 + (i % 2) * 0.1), (0.32, 0.07, 0.22), 0.02) for i in range(5)]
        out += move(wing, (s * 1.72, 0.10, 0), (0, 0, -s * 0.62), (s, 1, 1))
        out += [snow_pile((s * 1.45, -0.28, 0), 0.52, 0.34, 0.7), snow_pile((s * 2.35, -0.72, 0), 0.62, 0.42, 0.8)]
        out += [tube("Iron", [(s * 1.42, 0.0, 2.10), (s * 1.42, -0.24, 2.16), (s * 1.42, -0.26, 2.08)], 0.022, segs=5)] + lantern((s * 1.42, -0.26, 1.86), energy=22)
    # coping, deep snow, a wreath on the keystone
    out += [block("StoneLight", (x, 0.24, 3.10), (0.45, 0.84, 0.14), 0.035) for x in (-0.94, -0.47, 0, 0.47, 0.94)] + [block("StoneLight", (s * 1.54, 0.24, 2.92), (0.84, 0.84, 0.14), 0.035, (0, s * 0.45, 0)) for s in (-1, 1)]
    out.append(pillow((0, 0.26, 3.15), 3.95, 0.92, 0.34, 14, 7, lambda x, y: -max(0.0, abs(x) - 1.12) * 0.46))
    out += small_wreath((0, -0.24, 2.62), 0.18) + icicles((-1.1, -0.17, 3.05), (1.1, -0.17, 3.05), 12, 0.26) + [i for k in (-1, 1) for i in icicles((k * 0.60, -0.13, 2.20), (k * 0.30, -0.13, 2.36), 2, 0.13)]
    return out


@asset()
def signal():
    """A semaphore set to clear, 2.4 high."""
    out = [block("StoneLight", (0, 0, 0.06), (0.42, 0.42, 0.12), 0.03), block("Iron", (0, 0, 0.38), (0.15, 0.15, 0.62), 0.02), block("White", (0, 0, 1.45), (0.12, 0.12, 1.55), 0.02), lathe("Red", [(0.10, 0), (0.10, 0.03), (0.035, 0.07), (0.06, 0.12), (0, 0.19)], (0, 0, 2.21), 8)]
    arm = [plate("Red", [(-0.10, -0.085), (0.72, -0.105), (0.76, 0.0), (0.72, 0.105), (-0.10, 0.085)], 0.05, chamfer=0.012), block("White", (0.52, 0, 0), (0.10, 0.064, 0.205), 0), pillow((0.34, 0, 0.09), 0.72, 0.08, 0.05, 6, 3),
           torus("Iron", (-0.20, 0, 0), 0.10, 0.028, (RIGHT, 0, 0), 12, 5), cyl("GlowGreen", (-0.20, 0, 0), 0.095, 0.03, 12, rot=(RIGHT, 0, 0))]
    out += move(arm, (0.02, -0.11, 2.02), (0, -0.62, 0)) + [cyl("Gold", (0.02, -0.12, 2.02), 0.045, 0.08, 8, rot=(RIGHT, 0, 0))]
    out += [tube("Iron", [(x, 0.13, 0.1), (x, 0.13, 1.9)], 0.02, segs=4) for x in (-0.10, 0.10)] + [beam("Iron", (-0.10, 0.13, 0.35 + i * 0.25), (0.10, 0.13, 0.35 + i * 0.25), 0.035, None, 0) for i in range(6)]
    out += [snow_pile((0, 0, 0), 0.42, 0.20), light((-0.16, -0.40, 1.88), 7, 0.06, "GlowGreen")]
    return out


@asset()
def water_tower():
    """1.7 across, 3.4 high, with the spout towards -Y."""
    out = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            out += [beam("Wood", (sx * 0.62, sy * 0.62, 0), (sx * 0.48, sy * 0.48, 1.60), 0.15), block("StoneLight", (sx * 0.62, sy * 0.62, 0.05), (0.28, 0.28, 0.12), 0.03)]
        out += [beam("WoodDark", (-sx * 0.60, -0.60, 0.25), (sx * 0.50, -0.50, 1.40), 0.05, 0.10, 0.01), beam("WoodDark", (sx * 0.60, -0.60, 0.25), (sx * 0.50, 0.50, 1.40), 0.05, 0.10, 0)]
    segs = 20
    out += [block("Wood", (-0.60 + i * 0.24, 0, 1.63), (0.22, 1.50 if 0 < i < 5 else 1.1, 0.10), 0.02) for i in range(6)]
    out.append(recolor(lathe("WoodLight", [(0.70, 1.68), (0.735, 2.1), (0.70, 2.66)], segs=segs), lambda c, n, i: "Plank" if int((math.atan2(c.y, c.x) % TAU) / TAU * segs) % 2 else None))
    out += [hoop("Iron", [(r - 0.02, z - 0.04), (r + 0.03, z - 0.035), (r + 0.03, z + 0.035), (r - 0.02, z + 0.04)], segs=segs) for r, z in ((0.712, 1.80), (0.735, 2.12), (0.712, 2.50))]
    out += [lathe("RoofRed", [(0.86, 2.64), (0.88, 2.68), (0.10, 3.24), (0, 3.25)], segs=14), lathe("Snow", [(0.74, 2.76), (0.70, 2.88), (0.44, 3.08), (0.16, 3.27), (0, 3.33)], segs=14), ball("Gold", (0, 0, 3.36), 0.055, segs=8)]
    out += [bulb(FAIRY[i % 5], (0.88 * math.cos(TAU * i / 15), 0.88 * math.sin(TAU * i / 15), 2.60), 0.042) for i in range(15)]
    out += [spark("White", (0, -0.765, 2.28), 0.20, 0.05), tube("Iron", [(0, -0.60, 1.90), (0, -0.92, 1.90), (0, -1.04, 1.80), (0, -1.06, 1.45)], 0.065, segs=8), hoop("Gold", [(0.06, -0.03), (0.09, -0.02), (0.09, 0.02), (0.06, 0.03)], (0, -1.06, 1.46), 10)]
    out += [cone("IceWhite", (0.72 * math.cos(a), 0.72 * math.sin(a), 1.60 - k / 2), 0.032, k, 5, (math.pi, 0, 0)) for a, k in ((-2.4, 0.3), (-2.15, 0.18), (-1.9, 0.26), (-1.2, 0.2), (-1.0, 0.34), (-0.7, 0.2))]
    out += [cone("IceWhite", (0.02, -1.06, 1.32), 0.045, 0.26, 6, (math.pi, 0, 0)), pillow((0, -0.96, 1.955), 0.14, 0.26, 0.06, 4, 4)]
    out += [snow_pile((0.45, -0.52, 0), 0.5, 0.26, 0.8), snow_pile((-0.6, 0.2, 0), 0.5, 0.22, 0.9)] + lantern((-0.30, -0.62, 1.36), energy=14) + [light((0, -1.2, 2.45), 5, 0.1, "GlowPink")]
    return out


@asset()
def ticket_booth():
    """1.4 x 1.4 x 2.4, a candy-striped kiosk with its hatch towards -Y."""
    out = [block("StoneDark", (0, 0.05, 0.07), (1.30, 1.20, 0.14), 0.03), block("White", (0, 0.05, 0.92), (1.06, 0.96, 1.60), 0.03)]
    out += [block("Red", (-0.455 + i * 0.26, -0.44, 0.92), (0.13, 0.05, 1.58), 0.012) for i in range(4)] + [block("Red", (s * 0.54, -0.28 + i * 0.26, 0.92), (0.05, 0.13, 1.58), 0.012) for s in (-1, 1) for i in range(4)]
    out += [block("GlowWindow", (0, -0.47, 1.16), (0.62, 0.05, 0.50), 0)] + [block("Gold", (s * 0.34, -0.48, 1.16), (0.07, 0.09, 0.60), 0.015) for s in (-1, 1)] + [block("Gold", (0, -0.48, 1.44), (0.74, 0.09, 0.07), 0.015), block("Gold", (0, -0.49, 1.06), (0.03, 0.03, 0.32), 0)]
    out += [block("WoodLight", (0, -0.56, 0.86), (0.86, 0.26, 0.06), 0.02), pillow((-0.25, -0.58, 0.885), 0.32, 0.20, 0.05, 4, 4), lathe("Gold", [(0.06, 0), (0.05, 0.03), (0.025, 0.06), (0, 0.065)], (0.26, -0.60, 0.89), 8)]
    # awning
    for i in range(7):
        x = -0.48 + i * 0.16
        m = "Red" if i % 2 == 0 else "Cream"
        out += [beam(m, (x, -0.46, 1.62), (x, -0.80, 1.47), 0.16, 0.035, 0), plate(m, [(-0.08, 0.02), (0.08, 0.02), (0.08, -0.05), (0, -0.11), (-0.08, -0.05)], 0.035, (x, -0.80, 1.45), chamfer=0)]
    out += [block("EngineGreen", (0, 0.05, 1.76), (1.24, 1.14, 0.10), 0.025), block("EngineGreen", (0, -0.52, 1.83), (1.06, 0.07, 0.26), 0.02), text("GlowWarm", "TICKETS", (0, -0.565, 1.825), 0.225, 0.03), block("Gold", (0, -0.52, 1.97), (1.10, 0.09, 0.035), 0)]
    out += [block("RoofRed", (0, 0.05, 1.98), (1.40, 1.30, 0.36), 0.03, taper=0.18), loft("Snow", [(0.56, 0.52, 0), (0.54, 0.50, 0.05), (0.34, 0.31, 0.16), (0.14, 0.13, 0.27), (0.02, 0.02, 0.30)], 16, 4.0, (0, 0.05, 1.90)), spark("GlowYellow", (0, 0.05, 2.30), 0.14, 0.05)]
    out += fairy_lights([(-0.66, -0.60, 1.79), (0, -0.62, 1.70), (0.66, -0.60, 1.79)], 0.17, 0.03, 0.036)
    out += [snow_pile((s * 0.62, -0.42, 0), 0.32, 0.18, 0.8) for s in (-1, 1)] + [light((0, -0.86, 1.15), 15, 0.1), light((0, -0.9, 1.9), 5, 0.08)]
    return out


# ---------------------------------------------------------------- cable car
@asset("dynamic")
def gondola():
    """Hangs from the cable: the origin is the grip. The hanger bows towards +x, so keep +x on the outside of the pylons."""
    c = [block("Iron", (0, 0, -0.03), (0.15, 0.46, 0.11), 0.03)] + [cyl("Gold", (0, y, 0.01), 0.065, 0.10, 10, rot=(0, RIGHT, 0)) for y in (-0.15, 0.15)]
    c += [tube("Iron", [(0, 0, -0.06), (0.15, 0, -0.14), (0.17, 0, -0.26), (0.15, 0, -0.38), (0, 0, -0.50)], 0.042, segs=7)]
    n = 24
    c += [loft("Tint", [(0.30, 0.25, -1.70), (0.46, 0.38, -1.66), (0.58, 0.48, -1.51), (0.615, 0.515, -1.32), (0.60, 0.50, -1.20)], n, 3.4), loft("White", [(0.603, 0.505, -1.40), (0.622, 0.522, -1.37), (0.622, 0.522, -1.33), (0.605, 0.505, -1.30)], n, 3.4),
          loft("Gold", [(0.60, 0.50, -1.245), (0.64, 0.54, -1.215), (0.60, 0.50, -1.175)], n, 3.4), loft("GlowWindow", [(0.55, 0.455, -1.22), (0.54, 0.445, -0.76)], n, 3.6)]
    for k in range(10):
        a = TAU * (k + 0.5) / 10
        x, y = 0.565 * math.copysign(abs(math.cos(a)) ** (2 / 3.6), math.cos(a)), 0.47 * math.copysign(abs(math.sin(a)) ** (2 / 3.6), math.sin(a))
        c.append(block("Cream", (x, y, -0.99), (0.055, 0.055, 0.46), 0, (0, 0, a)))
    c += [loft("Red", [(0.56, 0.46, -0.82), (0.645, 0.54, -0.79), (0.635, 0.53, -0.73), (0.52, 0.43, -0.60), (0.28, 0.23, -0.51), (0.08, 0.07, -0.49)], n, 3.2), loft("Snow", [(0.585, 0.485, -0.70), (0.53, 0.44, -0.585), (0.33, 0.27, -0.475), (0.12, 0.10, -0.44)], n, 3.0)]
    c += [bulb(FAIRY[i % 5], (0.64 * math.copysign(abs(math.cos(a)) ** 0.625, math.cos(a)), 0.54 * math.copysign(abs(math.sin(a)) ** 0.625, math.sin(a)), -0.82), 0.038) for i, a in enumerate([TAU * j / 20 for j in range(20)])]
    # passengers in bobble hats, and their skis on the rack
    for x, y, skin, hat in ((-0.24, -0.41, "SkinA", "Teal"), (0.02, -0.42, "SkinC", "Yellow")):
        c += [ball(skin, (x, y, -1.05), 0.105, (1, 0.9, 1), 10), lathe(hat, [(0.115, 0), (0.12, 0.035), (0.09, 0.10), (0, 0.13)], (x, y, -1.01), 10), ico("White", (x, y, -0.865), 0.042, 1)]
        c += [ball("Blue" if x < 0 else "Red", (x, y + 0.01, -1.235), 0.14, (1.0, 0.72, 0.85), 10), torus("White", (x, y, -1.135), 0.07, 0.032, segs=9, ring=4)]
        c += [ico("Coal", (x + s * 0.038, y - 0.092, -1.055), 0.017, 1) for s in (-1, 1)] + [ico("SkinB", (x, y - 0.10, -1.085), 0.02, 1)]
    for i, m in enumerate(("Yellow", "GumBlue")):
        c += [block(m, (0.34 + i * 0.10, -0.545, -1.12), (0.07, 0.03, 0.86), 0.01), block(m, (0.34 + i * 0.10, -0.575, -0.67), (0.07, 0.03, 0.12), 0.01, (0.5, 0, 0))]
    c += [block("Iron", (0.39, -0.565, -1.30), (0.27, 0.035, 0.05), 0), spark("Gold", (-0.16, -0.525, -1.47), 0.10, 0.05)] + [spark("Gold", (s * 0.62, 0, -1.47), 0.10, 0.05, facing=s * RIGHT) for s in (-1, 1)]
    part("cabin", c)


@asset()
def lift_pylon():
    """4.0 high. The cables run along y at x -0.8 and 0.8 and rest on the wheels at z 4.0."""
    out = [block("StoneLight", (0, 0, 0.10), (0.62, 0.62, 0.24), 0.05)] + candy(between((0, 0, 0.2), (0, 0, 1.25), 5), 0.155, ("Red", "White"), 12)
    out += [cyl("EngineGreen", (0, 0, 2.48), 0.145, 2.50, 12, r2=0.11), lathe("Gold", [(0.17, 0), (0.17, 0.05), (0.13, 0.08)], (0, 0, 1.23), 12), ball("Gold", (0, 0, 3.98), 0.07, segs=8), cyl("EngineGreen", (0, 0, 3.82), 0.11, 0.24, 12)]
    for s in (-1, 1):
        out += [beam("EngineGreen", (0, 0, 3.66), (s * 0.80, 0, 3.74), 0.16, 0.16, 0.03), beam("EngineGreen", (s * 0.08, 0, 3.15), (s * 0.56, 0, 3.66), 0.08, 0.08, 0.015), block("Iron", (s * 0.80, 0, 3.80), (0.07, 0.86, 0.09), 0.02), pillow((s * 0.42, 0, 3.77), 0.50, 0.18, 0.09, 5, 4)]
        out += [recolor(cyl("Red", (s * 0.80, y, 3.89), 0.092, 0.11, 12, rot=(0, RIGHT, 0)), lambda c, n, i: "Gold" if abs(n.x) > 0.9 else None) for y in (-0.33, -0.11, 0.11, 0.33)]
    out += [block("Iron", (0, -0.165, 1.45 + i * 0.26), (0.24, 0.05, 0.04), 0) for i in range(7)] + [snow_pile((0, 0, 0), 0.62, 0.34)] + lantern((0, -0.24, 2.95), energy=16)
    return out


@asset()
def lift_station(v=0):
    """v 0 is the valley station (the cable leaves towards +Y), v 1 the top station (towards -Y). Cables at x +-0.8, z 2.6."""
    m = -1 if v % 2 else 1     # which way the mouth looks
    wall, roof, accent = (("Plank", "RoofGreen", "Red"), ("Wood", "RoofRed", "Teal"))[v % 2]
    out = [box("StoneDark", (0, 0, 0.14), (3.04, 2.6, 0.30), 0.04)] + [block("WoodLight" if i % 2 else "Plank", (-1.35 + i * 0.30, 0, 0.30), (0.285, 2.56, 0.06), 0.01) for i in range(10)]
    # closed end, side walls half way, then a gantry that carries the wheel out into the open
    out += [plate(wall, [(-1.45, 0), (1.45, 0), (1.45, 2.24), (0, 2.68), (-1.45, 2.24)], 0.14, (0, -m * 1.12, 0.30), chamfer=0.02)]
    for s in (-1, 1):
        out += [block(wall, (s * 1.42, -m * 0.50, 1.40), (0.12, 1.30, 2.22), 0.02), block("WoodDark", (s * 1.47, m * 0.34, 1.42), (0.15, 0.15, 2.26), 0.025), block("WoodDark", (s * 1.47, m * 1.18, 1.62), (0.15, 0.15, 2.66), 0.025)]
        out += [beam("WoodDark", (s * 1.47, m * 1.18, 2.35), (s * 1.02, m * 1.18, 2.88), 0.09, 0.09, 0.015), pillow((s * 1.47, m * 0.93, 2.97), 0.16, 0.62, 0.07, 4, 5)]
        out += [block("WoodDark", (s * 1.49, -m * 1.14, 1.40), (0.15, 0.18, 2.24), 0.025), block("WoodDark", (s * 1.47, -m * 0.42, 2.50), (0.13, 1.76, 0.13), 0.02), block("WoodDark", (s * 1.47, m * 0.80, 2.90), (0.13, 0.86, 0.13), 0.02)]
        out += [block("WoodDark", (s * 1.49, -m * 0.5, 0.62 + i * 0.36), (0.04, 1.26, 0.035), 0) for i in range(5)]
        out += big_window((s * 1.49, -m * 0.45, 1.55), 0.50, 0.66, s * RIGHT)
        out += [beam(roof, (0, m * 0.60, 3.03), (s * 1.66, m * 0.60, 2.53), 0.07, 0.17, 0.015)]
    out += move(gable_roof(1.76, 3.0, 2.56, 0.44, roof, over=0.16, snow=0.19) + [snow_ridge(2.0, 3.17, 0.13)], (0, -m * 0.42, 0), (0, 0, RIGHT))
    out += [block("WoodDark", (0, m * 1.18, 2.92), (3.08, 0.14, 0.15), 0.025), block("WoodDark", (0, m * 0.85, 2.92), (0.14, 0.80, 0.13), 0.02), pillow((0, m * 1.18, 2.99), 2.7, 0.16, 0.08, 10, 4)]
    # the big wheel, its shaft and the cables
    yb = m * 0.66
    out += [recolor(hoop(accent, [(0.80, -0.06), (0.87, -0.075), (0.82, 0.0), (0.87, 0.075), (0.68, 0.075), (0.68, -0.06)], (0, yb, 2.6), 28), lambda c, n, i: "Gold" if math.hypot(c.x, c.y - yb) > 0.80 else None)]
    out += [beam("Gold", (0, yb, 2.6), (0.72 * math.cos(TAU * i / 6 + 0.26), yb + 0.72 * math.sin(TAU * i / 6 + 0.26), 2.6), 0.10, 0.06, 0) for i in range(6)]
    out += [bulb("GlowWarm", (0.75 * math.cos(TAU * i / 14), yb + 0.75 * math.sin(TAU * i / 14), 2.70), 0.042) for i in range(14)]
    out += [lathe("Iron", [(0.16, -0.10), (0.16, 0.10), (0.07, 0.14), (0.07, 0.30)], (0, yb, 2.6), 10)] + [tube("Iron", [(s * 0.80, yb, 2.6), (s * 0.80, m * 1.34, 2.6)], 0.022, segs=5) for s in (-1, 1)]
    # inside: a control desk, a bench, lamps
    out += [block("Red", (0.95, -m * 0.72, 0.68), (0.55, 0.36, 0.72), 0.04), block("Gold", (0.95, -m * 0.72, 1.06), (0.60, 0.40, 0.05), 0.015), tube("Iron", [(1.02, -m * 0.66, 1.06), (1.06, -m * 0.56, 1.36)], 0.022, segs=5), ball("CandyRed", (1.06, -m * 0.56, 1.38), 0.055, segs=8)]
    out += [bulb(g, (0.80 + i * 0.09, -m * 0.72, 1.105), 0.03) for i, g in enumerate(("GlowGreen", "GlowYellow", "GlowRed"))]
    out += [light((0, -m * 0.20, 1.95), 75, 0.18), light((0, m * 1.25, 1.4), 30, 0.18), light((0, m * 0.75, 3.35), 14, 0.12)] + lantern((0, -m * 0.25, 2.40), energy=0)
    board = [block("EngineGreen", (0, 0, 0), (2.02, 0.09, 0.40), 0.025), text("GlowWarm", "CABLE CAR", (0, -0.055, 0), 0.31, 0.04), pillow((0, 0, 0.20), 2.0, 0.17, 0.08, 9, 4)] + [block("Gold", (0, 0, s * 0.20), (2.08, 0.12, 0.045), 0.012) for s in (-1, 1)]
    if m == 1:
        # the public side: doors, windows, a rack of skis
        f = -1.19
        out += front_door((0, f, 0.30), "Red", w=0.74, h=1.12) + move(board, (0, f - 0.16, 2.12)) + [block("StoneDark", (0, f - 0.30, 0.10), (1.20, 0.40, 0.20), 0.03)]
        for s in (-1, 1):
            out += big_window((s * 0.92, f, 1.24), 0.50, 0.74) + [block("EngineGreen", (s * 0.92 + k * 0.38, f - 0.01, 1.20), (0.16, 0.05, 0.70), 0.012) for k in (-1, 1)]
        out += [light((0, f - 0.55, 1.55), 30, 0.10), light((0.7, f - 0.8, 2.2), 9, 0.1), light((-0.7, f - 0.8, 2.2), 9, 0.1)] + [light((s * 0.95, f - 0.5, 1.1), 16, 0.12) for s in (-1, 1)]
        for i, c in enumerate(("Red", "Yellow", "Teal")):
            out += [beam(c, (1.36 + i * 0.12, f - 0.40, 0.02), (1.32 + i * 0.12, f - 0.10, 1.40), 0.08, 0.03, 0.01)]
        out += fairy_lights([(-1.60, f - 0.26, 2.56), (0, f - 0.26, 2.98), (1.60, f - 0.26, 2.56)], 0.2, 0.04, 0.04) + [snow_pile((s * 1.35, f - 0.10, 0), 0.50, 0.30, 0.7) for s in (-1, 1)]
    else:
        out += move(board, (0, -0.72, 3.10)) + [light((s * 0.6, -1.25, 3.2), 7, 0.1) for s in (-1, 1)]
        out += big_window((-0.62, 1.04, 1.52), 0.50, 0.70) + big_window((0.45, 1.04, 1.52), 0.50, 0.70) + bench((-0.72, 0.72, 0.33), "Red")
        out += fairy_lights([(-1.50, -1.29, 2.88), (-0.75, -1.29, 2.88), (0, -1.29, 2.88), (0.75, -1.29, 2.88), (1.50, -1.29, 2.88)], 0.2, 0.07, 0.042)
        out += [block("Snow", (0, -1.40, 0.10), (2.4, 0.30, 0.16), 0.05), snow_pile((-1.62, -1.10, 0), 0.48, 0.40, 0.9), snow_pile((1.62, -1.05, 0), 0.52, 0.46, 0.9)]
    return out


if __name__ == "__main__":
    main()
