"""Every gameplay piece: the five team tokens, the board tiles and the event props.
See festive_lib.main() for the command line. All models here are dynamic."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from festive_lib import *  # noqa: E402,F403

FPS = 60
V = Vector


# ---------------------------------------------------------------- animation
def clip(name, frames):
    """festive_lib.animate, but from frame 0 and at 60 fps, so a clip lasts exactly as long as it says
    (the library starts on frame 1, which the exporter turns into 1/30 s of standing still)."""
    bpy.context.scene.render.fps = FPS
    for o, keys in frames.items():
        rest = o.location.copy()
        o.rotation_mode = "XYZ"
        ad = o.animation_data_create()
        ad.action = bpy.data.actions.new(f"{name}_{o.name}")
        for t, pose in keys:
            o.location = rest + V(pose.get("loc", (0, 0, 0)))
            o.rotation_euler = [math.radians(a) for a in pose.get("rot", (0, 0, 0))]
            s = pose.get("scale", 1)
            o.scale = (s,) * 3 if isinstance(s, (int, float)) else s
            for path in ("location", "rotation_euler", "scale"):
                o.keyframe_insert(path, frame=t * FPS)
        track = ad.nla_tracks.new()
        track.name = name
        track.strips.new(name, 0, ad.action)
        ad.action = None
        o.location, o.rotation_euler, o.scale = rest, (0, 0, 0), (1, 1, 1)


def pose_at(name, seconds, fps=FPS):
    """Like festive_lib.pose_at, for clips made by clip()."""
    for o in bpy.data.objects:
        if o.animation_data:
            for t in o.animation_data.nla_tracks:
                t.mute = t.name != name
    bpy.context.scene.frame_set(round(seconds * fps))


def K(t, rot=(0, 0, 0), loc=(0, 0, 0), scale=1):
    return t, {"rot": rot, "loc": loc, "scale": scale}


# ---------------------------------------------------------------- shapes
def dab(o, pick):
    """Repaint single faces: pick(centre, index) gives a palette name, or None to leave the face alone."""
    me = o.data
    layer = me.color_attributes["Col"].data
    for p in me.polygons:
        name = pick(p.center, p.index)
        if name:
            mat = material(kind_of(name))
            if mat.name not in me.materials:
                me.materials.append(mat)
            p.material_index = me.materials.find(mat.name)
            for i in p.loop_indices:
                layer[i].color = (*rgb(name), 1.0)
    return o


def bands(o, segs, names):
    """Paint the rows of a lathe or tube, first row first. None keeps the colour it has."""
    return dab(o, lambda c, i: names[i // segs] if i // segs < len(names) else None)


def chip(m, loc, size, bevel=0.04, rot=(0, 0, 0), taper=1.0):
    """box() with a one-step bevel: 44 triangles instead of about 110."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        k = taper if v.co.z > 0 else 1.0
        v.co = V((v.co.x * size[0] * k, v.co.y * size[1] * k, v.co.z * size[2]))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(size) * 0.3), segments=1, profile=0.5, affect="EDGES")
    return from_bmesh(bm, m, loc, rot, sharp=60)


def rounded(pts, rounds=2, cut=0.25):
    """Cut the corners off an outline until it is soft."""
    for _ in range(rounds):
        pts = [(a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k) for a, b in zip(pts, pts[1:] + pts[:1]) for k in (cut, 1 - cut)]
    return pts


def slab(m, outline, depth, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.03):
    """prism() with a cheap one-step bevel. outline is a list of (x, z) points; it faces -Y."""
    n = len(outline)
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))
    turn = 1 if area > 0 else -1
    inner = []
    for i in range(n):
        a, p, b = (V(outline[j % n]) for j in (i - 1, i, i + 1))
        t = (b - a).normalized()
        inner.append(p + V((-t.y, t.x)) * bevel * turn)
    bm = bmesh.new()
    rings = [[bm.verts.new((p[0], y, p[1])) for p in pts] for pts, y in
             ((inner, -depth / 2), (outline, -depth / 2 + bevel), (outline, depth / 2 - bevel), (inner, depth / 2))]
    bm.faces.new(rings[0])
    bm.faces.new(rings[3])
    for x, y in zip(rings, rings[1:]):
        for k in range(n):
            bm.faces.new((x[k], x[(k + 1) % n], y[(k + 1) % n], y[k]))
    return from_bmesh(bm, m, loc, rot, sharp=50)


def cushion(m, outline, depth, loc=(0, 0, 0), rot=(0, 0, 0), rings=(0.93, 0.78, 0.5), power=2.6, centre=(0, 0)):
    """A plump sewn cushion with this outline of (x, z) points, facing -Y."""
    bm = bmesh.new()
    cx, cz = centre
    rim = [bm.verts.new((x, 0, z)) for x, z in outline]
    n = len(outline)
    for side in (-1, 1):
        prev = rim
        for t in rings:
            h = depth / 2 * math.sqrt(1 - t ** power)
            row = [bm.verts.new((cx + (x - cx) * t, side * h, cz + (z - cz) * t)) for x, z in outline]
            for k in range(n):
                bm.faces.new((prev[k], prev[(k + 1) % n], row[(k + 1) % n], row[k]))
            prev = row
        mid = bm.verts.new((cx, side * depth / 2, cz))
        for k in range(n):
            bm.faces.new((prev[k], prev[(k + 1) % n], mid))
    return from_bmesh(bm, m, loc, rot, sharp=80)


def star_outline(outer, inner, points=5, tips=None):
    """(x, z) points of a star. tips may shorten single points: {index: radius}, index 0 is the top, going left."""
    tips = tips or {}
    return [((tips.get(i // 2, outer) if i % 2 == 0 else inner) * math.cos(TAU * i / (points * 2) + math.pi / 2),
             (tips.get(i // 2, outer) if i % 2 == 0 else inner) * math.sin(TAU * i / (points * 2) + math.pi / 2)) for i in range(points * 2)]


def flat_star(m, loc, outer, depth=0.05, rot=(0, 0, 0), inner=0.48):
    """A star without a bevel: 36 triangles."""
    return prism(m, star_outline(outer, outer * inner), depth, loc, rot, bevel=0)


def swirl(profile, colors=("Red", "White"), segs=16, group=2, twist=0.0, loc=(0, 0, 0), rot=(0, 0, 0), sharp=50):
    """A lathe painted in stripes. twist is the turn (radians) per unit of height, like a stick of rock."""
    bm = bmesh.new()
    rings, picks = [], []
    for r, z in profile:
        rings.append([bm.verts.new((0, 0, z))] if r < 1e-4 else
                     [bm.verts.new((r * math.cos(TAU * k / segs + twist * z), r * math.sin(TAU * k / segs + twist * z), z)) for k in range(segs)])
    for x, y in zip(rings, rings[1:]):
        for k in range(segs):
            bm.faces.new(list(dict.fromkeys([x[k % len(x)], x[(k + 1) % len(x)], y[(k + 1) % len(y)], y[k % len(y)]])))
            picks.append(colors[(k // group) % len(colors)])
    for ring, flip in ((rings[0], True), (rings[-1], False)):
        if len(ring) > 2:
            bm.faces.new(list(reversed(ring)) if flip else ring)
            picks.append(colors[0])
    return dab(from_bmesh(bm, colors[0], loc, rot, sharp), lambda c, i: picks[i])


def candy(points, r, colors=("Red", "White"), segs=8, twist=0.8):
    """A sugar stick along a path, with stripes that really wind round it."""
    pts = [V(p) for p in points]
    n = len(pts)
    bm = bmesh.new()
    rings, up = [], None
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        up = up or t.orthogonal().normalized()
        up = (up - t * up.dot(t)).normalized()
        side = t.cross(up)
        rings.append([bm.verts.new(p + (up * math.cos(TAU * k / segs + i * twist) + side * math.sin(TAU * k / segs + i * twist)) * r) for k in range(segs)])
    for x, y in zip(rings, rings[1:]):
        for k in range(segs):
            bm.faces.new((x[k], x[(k + 1) % segs], y[(k + 1) % segs], y[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    group = max(1, segs // 4)
    return dab(from_bmesh(bm, colors[0], sharp=60), lambda c, i: colors[(i % segs) // group % 2] if i < segs * (n - 1) else colors[1])


def cane(height, hook, steps=9):
    """Points of a candy cane standing on the origin, hooking over to +x."""
    stem = [(0, 0, (height - hook) * i / steps) for i in range(steps + 1)]
    return stem + [(hook - hook * math.cos(a), 0, height - hook + hook * math.sin(a)) for a in (math.pi * i / 6 for i in range(1, 8))]


def strap(m, points, width, thick, side=(1, 0, 0), widths=None, segs=8):
    """A soft flat band along a path: scarves, ribbons, planks. side is the direction of its width."""
    pts = [V(p) for p in points]
    n = len(pts)
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        s = V(side)
        s = (s - t * s.dot(t)).normalized()
        u = t.cross(s)
        w = width * (widths[i] if widths else 1)
        ring = []
        for k in range(segs):
            a = TAU * (k + 0.5) / segs
            x, y = (math.copysign(abs(f) ** 0.55, f) for f in (math.cos(a), math.sin(a)))
            ring.append(bm.verts.new(p + s * x * w / 2 + u * y * thick / 2))
        rings.append(ring)
    for x, y in zip(rings, rings[1:]):
        for k in range(segs):
            bm.faces.new((x[k], x[(k + 1) % segs], y[(k + 1) % segs], y[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    return from_bmesh(bm, m, sharp=55)


def knit(m, profile, segs=28, rib=0.03, loc=(0, 0, 0), rot=(0, 0, 0)):
    """A lathe with little ribs, for woolly and pleated things."""
    o = lathe(m, profile, (0, 0, 0), segs, sharp=85)
    for v in o.data.vertices:
        if math.hypot(v.co.x, v.co.y) > 1e-4:
            k = 1 + (rib if round(math.atan2(v.co.y, v.co.x) / (TAU / segs)) % 2 else -rib)
            v.co.x, v.co.y = v.co.x * k, v.co.y * k
    return move(o, loc, rot)[0]


def pom(m, loc, r, sub=2, fluff=0.09):
    o = ico(m, (0, 0, 0), r, sub)
    for v in o.data.vertices:
        v.co *= 1 + rng.uniform(-fluff, fluff)
    return move(o, loc)[0]


def lumpy(m, loc, r, scale=(1, 1, 1), segs=20, amount=0.07, freq=1.8):
    """A ball patted together by hand."""
    o = ball(m, (0, 0, 0), r, scale, segs)
    seed = V((rng.uniform(0, 90), rng.uniform(0, 90), rng.uniform(0, 90)))
    for v in o.data.vertices:
        v.co *= 1 + amount * noise.noise(v.co * (freq / r) + seed)
    return move(o, loc)[0]


def icing(m, surf, reach, lift=0.05, segs=28, rows=5, lobes=6, wave=0.22, phase=None):
    """A soft drippy coat of snow or sugar. surf(v, angle) is the surface below it: v = 0 at the top, 1 at the bottom."""
    phase = rng.uniform(0, TAU) if phase is None else phase
    bm = bmesh.new()
    rings = [[bm.verts.new(sum((surf(0, TAU * k / 8) for k in range(8)), V()) / 8 + V((0, 0, lift)))]]
    for j in range(1, rows + 1):
        q = j / rows
        ring = []
        for k in range(segs):
            a = TAU * k / segs
            v = q * reach * (1 + wave * (0.65 * math.sin(lobes * a + phase) + 0.35 * math.sin((2 * lobes - 3) * a + phase * 2.3)))
            n = (surf(v + 0.01, a) - surf(v - 0.01, a)).cross(surf(v, a + 0.01) - surf(v, a - 0.01)).normalized()
            ring.append(bm.verts.new(surf(v, a) + n * (lift * math.sqrt(1 - q ** 4) - (0.012 if j == rows else 0))))
        rings.append(ring)
    for x, y in zip(rings, rings[1:]):
        for k in range(segs):
            bm.faces.new(list(dict.fromkeys([x[k % len(x)], x[(k + 1) % len(x)], y[(k + 1) % len(y)], y[k % len(y)]])))
    o = from_bmesh(bm, m, sharp=80)
    return o


def patch(m, top, low, thick=0.03, n=12, rows=2, sink=0.05):
    """A sticker between two curves; top(u) and low(u) give (x, z) for u from 0 to 1."""
    bm = bmesh.new()
    grid = []
    for j in range(rows + 1):
        pts = [V(top(i / n)).lerp(V(low(i / n)), j / rows) for i in range(n + 1)]
        grid.append([bm.verts.new((p[0], -thick, p[1])) for p in pts])
    for a, b in zip(grid, grid[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-4)
    new = bmesh.ops.extrude_edge_only(bm, edges=[e for e in bm.edges if e.is_boundary])["geom"]
    for v in new:
        if isinstance(v, bmesh.types.BMVert):
            v.co.y = sink
    return from_bmesh(bm, m, sharp=50)


def wrap(objs, centre, r, side=0.0, up=0.0, scale=(1, 1, 1)):
    """Bend flat pieces (drawn in x-z, facing -Y) on to a ball, like stickers. -y becomes height above it."""
    objs = list(flatten([objs]))
    for o in objs:
        for v in o.data.vertices:
            yaw, pitch = (v.co.x + side) / r, (v.co.z + up) / r
            d = V((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch))) * (r - v.co.y)
            v.co = V(centre) + V((d.x * scale[0], d.y * scale[1], d.z * scale[2]))
    return objs


def drape(objs, cloth, centre, r, side=0.0, up=0.0):
    """wrap(), but on to the real, bumpy surface of an object."""
    tree = BVHTree.FromPolygons([v.co for v in cloth.data.vertices], [tuple(p.vertices) for p in cloth.data.polygons])
    objs, c = list(flatten([objs])), V(centre)
    for o in objs:
        for v in o.data.vertices:
            yaw, pitch = (v.co.x + side) / r, (v.co.z + up) / r
            d = V((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
            hit = tree.ray_cast(c + d * r * 3, -d)[0]
            v.co = (hit if hit else c + d * r) - d * v.co.y
    return objs


# ---------------------------------------------------------------- trimmings
def bow(m, loc, size, rot=(0, 0, 0), tails=True, segs=8, knot=None):
    """A chunky ribbon bow facing -Y. size is half its width."""
    out = []
    for s in (-1, 1):
        loop = [(0, 0, 0), (s * 0.40, 0, 0.36), (s * 0.82, 0, 0.44), (s * 1.0, 0, 0.12), (s * 0.80, 0, -0.18), (s * 0.40, 0, -0.10), (0, 0, 0)]
        out.append(strap(m, loop, 0.46, 0.13, (0, 1, 0), [0.6, 1, 1.15, 1.2, 1.1, 0.9, 0.6], segs))
        if tails:
            out.append(strap(m, [(0, -0.04, 0), (s * 0.30, -0.12, -0.36), (s * 0.60, -0.10, -0.80)], 0.30, 0.12, (1, 0, 0.4), [0.6, 1, 1.25], segs))
    out.append(ball(knot or m, (0, -0.06, 0.02), 0.22, (1, 1.1, 1), 8))
    return move(out, loc, rot, size)


def parcel(loc, size, color, ribbon="Gold", turn=0.0, tie=0.24, segs=6):
    """A wrapped present standing on loc. tie is the size of its bow (0 for none)."""
    w, d, h = size
    out = [chip(color, (0, 0, h / 2), size, 0.035), chip(ribbon, (0, 0, h / 2), (w * 0.2, d + 0.03, h + 0.03), 0.015),
           chip(ribbon, (0, 0, h / 2), (w + 0.03, d * 0.2, h + 0.03), 0.015)]
    if tie:
        out += bow(ribbon, (0, 0, h + tie * 0.12), tie, (0.25, 0, 0), False, segs)
    return move(out, loc, (0, 0, turn))


def holly(loc, size=0.25, rot=(0, 0, 0), spread=(200, -20), berry="CandyRed", fine=2):
    half = [(0.0, 0.0), (0.16, 0.18), (0.30, 0.10), (0.48, 0.24), (0.64, 0.11), (0.80, 0.16), (1.0, 0.0)]
    leaf = half + [(x, -z) for x, z in reversed(half[1:-1])]
    out = [move(prism("Green", leaf, 0.2, bevel=0), rot=(0, -math.radians(a), 0)) for a in spread]
    out += [ico(berry, (0.17 * math.cos(a), -0.12, 0.17 * math.sin(a)), 0.16, fine) for a in (0.5, 2.6, 4.7)]
    return move(list(flatten(out)), loc, rot, size)


def bobble_hat(main, trim, r, h, loc, rot=(0, 0, 0), puff=0.13, segs=22):
    """A knitted hat whose brim centre is at loc. h is the height without the bobble."""
    dome = knit(main, [(r * 0.92, 0), (r * 0.98, h * 0.2), (r * 0.93, h * 0.45), (r * 0.74, h * 0.70), (r * 0.42, h * 0.90), (0, h)], segs, 0.02)
    bands(dome, segs, [None, trim, None, trim, None])
    brim = knit(main, [(r * 0.88, -0.05), (r * 1.10, -0.04), (r * 1.17, 0.03), (r * 1.15, 0.11), (r * 0.94, 0.14)], segs, 0.035)
    return move([dome, brim, pom("White" if main == "Tint" else trim, (0, 0, h + puff * 0.62), puff, 3)], loc, rot)


def neck_scarf(a, b, centre, rx, ry, thick=0.085, segs=8, steps=24, group=3):
    """A knitted ring in two colours."""
    pts = [V(centre) + V((rx * math.cos(TAU * i / steps), ry * math.sin(TAU * i / steps), 0.02 * math.sin(3 * TAU * i / steps))) for i in range(steps)]
    o = tube(a, pts, [thick * (1.06 if i % 2 else 0.94) for i in range(steps)], True, segs)
    return dab(o, lambda c, i: b if (i // segs) // group % 2 else None)


def scarf_tail(a, b, points, width, thick=0.06, group=1):
    """The loose end of a scarf, with a fringe."""
    segs = 8
    o = strap(a, points, width, thick, (1, 0, 0.1), segs=segs)
    dab(o, lambda c, i: b if (i // segs) // group % 2 else None)
    end, way = V(points[-1]), (V(points[-1]) - V(points[-2])).normalized()
    return [o] + [tube(b, [end + V((k * width * 0.32, 0, 0)), end + way * 0.09 + V((k * width * 0.38, 0, 0))], 0.026, segs=5) for k in (-1, 0, 1)]


def sign(m, words, loc, size, depth, rot=(math.pi / 2, 0, 0)):
    """text() without the faces nobody can see."""
    o = text(m, words, loc, size, depth, rot)
    back = Euler(rot).to_matrix() @ V((0, 0, -1))
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.dot(back) > 0.9], context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    return o


def robin(loc, size=1.0, facing=0.0):
    out = [ball("Wood", (0, 0.02, 0.09), 0.085, (1, 1.15, 1), 10), ball("Orange", (0, -0.035, 0.08), 0.068, (0.95, 0.85, 1), 8),
           cone("Gold", (0, -0.115, 0.125), 0.02, 0.06, 5, (math.pi / 2, 0, 0)), chip("WoodDark", (0, 0.13, 0.09), (0.06, 0.12, 0.03), 0.01, (-0.5, 0, 0))]
    out += [ico("Coal", (s * 0.037, -0.075, 0.135), 0.016, 1) for s in (-1, 1)]
    return move(out, loc, (0, 0, facing), size)


# ---------------------------------------------------------------- faces
def eyeballs(specs, gaze=(0, 0), pupil=0.54):
    """Flat eyes for wrap(): (whites, pupils). specs holds (x, z, radius) for each eye; gaze is in eye radii."""
    whites = [ball("White", (x, 0, z), r, (1, 0.45, 1.1), 12) for x, z, r in specs]
    dots = []
    for x, z, r in specs:
        gx, gz = x + gaze[0] * r, z + gaze[1] * r
        dots += [ball("Coal", (gx, -r * 0.33, gz), r * pupil, (1, 0.45, 1.12), 10), ico("White", (gx - r * 0.18, -r * 0.33 - r * pupil * 0.38, gz + r * 0.22), r * 0.16, 1)]
    return whites, dots


def eyelid(m, x, z, r, cut=0.2, tilt=0.0):
    """The top part of an eye, in the colour of the face, to make it look sly or sleepy."""
    o = ball(m, (0, 0, 0), r * 1.08, (1, 0.54, 1.1), 12)
    for v in o.data.vertices:
        v.co.z = max(v.co.z, r * cut)
    return move(o, (x, 0, z), (0, tilt, 0))[0]


def grin(w, h, curve=0.4, skew=0.0, teeth=0.32, tongue=0.0):
    """An open laughing mouth as stickers round (0, 0). curve lifts both corners, skew only the right one."""
    fall = lambda u: 1 - abs(2 * u - 1) ** 2.4  # noqa: E731
    top = lambda u: ((u - 0.5) * w, h * (curve * (2 * u - 1) ** 2 + skew * (2 * u - 1)))  # noqa: E731
    low = lambda u, k=1.0: ((u - 0.5) * w, top(u)[1] - h * k * fall(u))  # noqa: E731
    out = [patch("#4d0b18", top, low, 0.02)]
    if teeth:
        f = lambda u: 0.05 + 0.9 * u  # noqa: E731
        out.append(patch("White", lambda u: (top(f(u))[0], top(f(u))[1] + 0.012), lambda u: low(f(u), teeth), 0.04, 12, 1))
    if tongue:
        out.append(ball("CandyPink", (tongue * w, -0.02, top(0.5 + tongue)[1] - h * 0.70), h * 0.34, (1.35, 0.4, 0.75), 10))
    return out


def smile(m, w, dip, r=0.022, skew=0.0, steps=7):
    """A stitched or drawn smile, as a sticker."""
    return tube(m, [((u - 0.5) * w, 0, dip * ((2 * u - 1) ** 2 - 1) + skew * (2 * u - 1)) for u in (i / steps for i in range(steps + 1))], r, segs=6)


def brow(m, x, z, w, arch=0.03, tilt=0.0, r=0.026):
    """An eyebrow sticker. tilt in degrees, positive lifts its right end."""
    o = tube(m, [((u - 0.5) * w, 0, arch * (1 - (2 * u - 1) ** 2)) for u in (0, 0.25, 0.5, 0.75, 1)], [r * 0.6, r, r * 1.1, r, r * 0.6], segs=6)
    return move(o, (x, -0.01, z), (0, -math.radians(tilt), 0))[0]


# ---------------------------------------------------------------- tokens
def plinth():
    """The playing-piece base that every token stands on."""
    o = lathe("Tint", [(0.59, 0), (0.62, 0.03), (0.62, 0.105), (0.575, 0.15), (0.535, 0.145), (0.51, 0.165), (0, 0.165)], segs=30)
    return part("base", [bands(o, 30, [None, None, None, None, "White", "White"])])


def whirl(centre, parent):
    """Three tiny stars hidden inside the head. act() lets them out to circle it when dizzy."""
    c = V(centre)
    return part("stars", [flat_star("GlowYellow", c + V((math.cos(a), math.sin(a), 0)) * 0.055, 0.021, 0.010, (0, 0, a + math.pi / 2)) for a in (0, TAU / 3, TAU * 2 / 3)], c, parent)


def act(body, eyes=None, gaze=None, head=None, arms=(), lift=80, flop=None, stars=None, above=0.9, flags=(), turn=0.0,
        arm=None, spin=360, roll=0.036, more=None):
    """The seven clips every token knows.
    body squashes and stretches; eyes blink; gaze (the pupils) slides about by roll; head turns; arms = [(part, side)] rise by
    lift degrees; flop (hat, cap, load) follows a moment later; stars come out above the head when dizzy; flags are scarf
    ends that flutter. turn is how far the body faces away from -Y, in degrees. more = {clip: {part: keys}} overrides."""
    ct, st = math.cos(math.radians(turn)), math.sin(math.radians(turn))

    def b(t, p=0.0, r=0.0, y=0.0, up=0.0, wide=1.0, tall=1.0):  # p nods towards the camera, r leans right, y turns
        return K(t, (p * ct - r * st, p * st + r * ct, y), (0, 0, up), (wide, wide, tall))

    arm = arm or (lambda side, up, fwd: (0, -side * up, -side * fwd))
    whole = head or body

    def limbs(keys, uneven=0.0):  # keys: (seconds, share of lift, forward)
        return {a: [K(t, arm(side, lift * up * (1 - uneven * (side > 0)), fwd)) for t, up, fwd in keys] for a, side in arms}

    def look_at(keys):  # keys: (seconds, x, z); the pupils also come forward a little, to clear the bulge of the eye
        slide = lambda x, z, out: (x * ct + out * st, x * st - out * ct, z)  # noqa: E731
        return {gaze: [K(t, loc=slide(x * roll, z * roll, 0.3 * roll * min(1, math.hypot(x, z)))) for t, x, z in keys]} if gaze else {}

    def lids(*keys):
        return {eyes: [K(t, scale=(w, 1, h)) for t, w, h in keys]} if eyes else {}

    def flutter(length, waves, size):
        return {f: [K(length * i / (waves * 4), (0, 0, 0) if i % 2 == 0 else (-size * 0.6, size * (1 if i % 4 == 1 else -1), 0)) for i in range(waves * 4 + 1)] for f in flags}

    clips = {}
    clips["idle"] = {body: [b(0), b(0.5, r=2.0, wide=0.985, tall=1.03), b(1.0), b(1.5, r=-2.0, wide=1.015, tall=0.97), b(2.0)],
                     **limbs([(0, 0, 0), (0.55, 0.10, 0), (1.05, 0, 0), (1.55, -0.08, 0), (2.0, 0, 0)]),
                     **lids((0, 1, 1), (1.20, 1, 1), (1.27, 1.05, 0.08), (1.36, 1, 1), (2.0, 1, 1)), **flutter(2.0, 2, 7)}
    if head:
        clips["idle"][head] = [b(0), b(0.6, p=-2, r=-3), b(1.1), b(1.6, p=2, r=3), b(2.0)]
    if flop:
        clips["idle"][flop] = [b(0), b(0.65, r=-3.5), b(1.15), b(1.65, r=3.5), b(2.0)]

    clips["hop"] = {body: [b(0), b(0.07, p=5, wide=1.12, tall=0.80), b(0.17, p=-3, wide=0.89, tall=1.18), b(0.28, p=-6, wide=1.06, tall=0.92), b(0.37, p=3, wide=1.14, tall=0.78), b(0.45)],
                    **limbs([(0, 0, 0), (0.07, -0.25, 0), (0.18, 0.75, 0), (0.28, 0.55, 0), (0.38, -0.2, 0), (0.45, 0, 0)]),
                    **lids((0, 1, 1), (0.07, 1.05, 0.7), (0.18, 1.05, 1.15), (0.30, 1, 1.1), (0.37, 1.05, 0.5), (0.45, 1, 1)), **flutter(0.45, 1, 16)}
    if flop:
        clips["hop"][flop] = [b(0), b(0.09, p=5), b(0.19, p=9), b(0.30, p=-9), b(0.39, p=9), b(0.45)]

    clips["cheer"] = {body: [b(0), b(0.12, p=5, wide=1.12, tall=0.8), b(0.30, p=-4, r=5, up=0.28, wide=0.93, tall=1.12), b(0.47, wide=1.14, tall=0.8),
                             b(0.55, p=3, wide=1.10, tall=0.84), b(0.74, y=spin / 2, up=0.40, wide=0.93, tall=1.12), b(0.93, y=spin, wide=1.14, tall=0.8),
                             b(1.07, y=spin, r=-3, wide=0.96, tall=1.06), b(1.22, y=spin, r=2), b(1.4, y=spin)],
                      **limbs([(0, 0, 0), (0.12, -0.2, 0), (0.30, 1.0, 0), (0.44, 0.75, 0), (0.60, 1.05, 0), (0.74, 0.95, 0), (0.90, 1.1, 0), (1.05, 0.7, 0), (1.18, 0.85, 0), (1.4, 0, 0)]),
                      **lids((0, 1, 1), (0.12, 1.05, 0.8), (0.28, 1.12, 1.15), (1.08, 1.12, 1.15), (1.20, 1.05, 0.08), (1.30, 1, 1), (1.4, 1, 1)),
                      **look_at([(0, 0, 0), (0.25, 0, 0.6), (1.1, 0, 0.6), (1.4, 0, 0)]), **flutter(1.4, 4, 14)}
    if head:
        clips["cheer"][head] = [b(0), b(0.12, p=8), b(0.30, p=-12), b(0.47, p=6), b(0.74, p=-12), b(0.93, p=6), b(1.1, p=-6), b(1.4)]
    if flop:
        clips["cheer"][flop] = [b(0), b(0.16, p=5), b(0.32, p=8, r=-6), b(0.50, p=-8), b(0.76, p=8, r=6), b(0.96, p=-8), b(1.14, p=5), b(1.4)]

    clips["sad"] = {body: [b(0), b(0.14, p=-3, tall=1.03), b(0.42, p=8, wide=1.05, tall=0.89), b(0.72, p=9, r=3, wide=1.05, tall=0.88), b(1.0, p=9, r=-3, wide=1.05, tall=0.88), b(1.25, p=8, wide=1.04, tall=0.9), b(1.6)],
                    **limbs([(0, 0, 0), (0.42, -0.42, 0), (1.25, -0.42, 0), (1.6, 0, 0)]),
                    **lids((0, 1, 1), (0.35, 1, 0.55), (0.75, 1, 0.55), (0.82, 1, 0.08), (0.92, 1, 0.55), (1.3, 1, 0.55), (1.6, 1, 1)),
                    **look_at([(0, 0, 0), (0.35, 0, -0.8), (1.3, 0, -0.8), (1.6, 0, 0)]), **flutter(1.6, 1, 4)}
    if head:
        clips["sad"][head] = [b(0), b(0.14, p=-4), b(0.42, p=15), b(0.65, p=15, y=9), b(0.88, p=15, y=-9), b(1.10, p=15, y=5), b(1.28, p=13), b(1.6)]
    if flop:
        clips["sad"][flop] = [b(0), b(0.5, p=9), b(1.25, p=9), b(1.6)]

    whirls, n = [], 16
    for i in range(n + 1):
        a, k = TAU * 2 * i / n, math.sin(math.pi * i / n) ** 0.6 if 0 < i < n else 0.0
        whirls.append((1.6 * i / n, k * math.cos(a), k * math.sin(a)))
    clips["dizzy"] = {body: [b(t, p=10 * x, r=10 * y, y=7 * y) for t, x, y in whirls],
                      **limbs([(0, 0, 0), (0.25, 0.45, 0), (0.55, 0.15, 0), (0.85, 0.5, 0), (1.15, 0.2, 0), (1.35, 0.35, 0), (1.6, 0, 0)], 0.4),
                      **lids((0, 1, 1), (0.2, 1.08, 1.08), (1.35, 1.08, 1.08), (1.42, 1, 0.08), (1.5, 1, 1), (1.6, 1, 1)),
                      **look_at([(t, 1.1 * math.cos(TAU * 3 * i / n) * (0 < i < n), 1.1 * math.sin(TAU * 3 * i / n) * (0 < i < n)) for i, (t, _, _) in enumerate(whirls)]),
                      **flutter(1.6, 3, 9)}
    if head:
        clips["dizzy"][head] = [b(t, p=-9 * y, r=9 * x) for t, x, y in whirls]
    if flop:
        clips["dizzy"][flop] = [b(t, p=-7 * y, r=7 * x) for t, x, y in whirls]
    if stars:
        clips["dizzy"][stars] = [K(0), K(0.22, (0, 0, 130), (0, 0, above), 7), K(0.8, (0, 0, 400), (0, 0, above + 0.04), 7), K(1.38, (0, 0, 700), (0, 0, above), 7), K(1.6, (0, 0, 810), (0, 0, 0), 1)]

    beat = [(1.2 * i / 24, 1 if i % 2 else -1) for i in range(25)]
    clips["scared"] = {body: [b(t, p=-6, r=1.5 * s, y=2.4 * s, wide=0.96, tall=0.93) for t, s in beat],
                       **limbs([(t, 0.42 + 0.05 * s, 42) for t, s in beat]), **lids((0, 1.18, 1.2), (1.2, 1.18, 1.2)),
                       **look_at([(0, 0, 0), (0.12, -0.7, 0), (0.5, -0.7, 0), (0.62, 0.7, 0), (1.08, 0.7, 0), (1.2, 0, 0)]), **flutter(1.2, 6, 5)}
    if head:
        clips["scared"][head] = [b(t, p=5, r=-1.5 * s, y=-2 * s, up=-0.02) for t, s in beat]
    if flop:
        clips["scared"][flop] = [b(t, p=-4, r=2.5 * s) for t, s in beat]

    glance = [(0, 0), (0.28, -1), (0.85, -1), (1.18, 1), (1.68, 1), (2.0, 0)]
    clips["look"] = {body: [b(t, y=(9 if head else 32) * s, r=-2 * s) for t, s in glance],
                     **look_at([(0, 0, 0), (0.16, -1, 0), (0.85, -1, 0), (1.02, 1, 0), (1.68, 1, 0), (1.9, 0, 0), (2.0, 0, 0)]),
                     **limbs([(0, 0, 0), (0.4, 0.12, 0), (1.0, 0, 0), (1.3, 0.12, 0), (2.0, 0, 0)]),
                     **lids((0, 1, 1), (0.90, 1, 1), (0.98, 1, 0.08), (1.08, 1, 1), (2.0, 1, 1)), **flutter(2.0, 2, 6)}
    if head:
        clips["look"][head] = [b(t, y=34 * s, r=3 * s) for t, s in glance]
    if flop:
        clips["look"][flop] = [b(0), b(0.2, r=6), b(0.42, r=-3), b(0.6), b(0.9), b(1.08, r=-8), b(1.32, r=4), b(1.5), b(1.8, r=4), b(2.0)]

    # Every clip holds every part, so a clip that interrupts another never leaves a head turned or an eye shut.
    everyone = [o for o in [body, eyes, gaze, head, flop, stars, *flags, *(a for a, _ in arms)] if o]
    for name, frames in clips.items():
        frames.update((more or {}).get(name, {}))
        length = max(t for keys in frames.values() for t, _ in keys)
        for o in everyone:
            frames.setdefault(o, [K(0), K(length)])
        clip(name, frames)


@asset("dynamic")
def token_bauble():
    """Red. The cheeky one: a glass bauble with a lopsided grin."""
    base = plinth()
    c, r = V((0, 0, 0.965)), 0.72
    globe = lambda v, a: V((math.sin(v * math.pi) * math.cos(a), math.sin(v * math.pi) * math.sin(a), math.cos(v * math.pi))) * r  # noqa: E731
    crown = [icing("Snow", globe, 0.20, 0.055, 30, 5, 5, 0.30, 0.9),
             knit("Gold", [(0.19, 0), (0.225, 0.02), (0.215, 0.07), (0.20, 0.10), (0.20, 0.21), (0.175, 0.255), (0.0, 0.27)], 24, 0.035, (0, 0, r - 0.01)),
             torus("Gold", (0, 0, r + 0.37), 0.11, 0.036, (math.pi / 2, 0, 0), 14, 6)] + holly((0.12, -0.17, r + 0.09), 0.20, (-0.35, 0, 0.3), (165, 35), fine=1)
    move(crown, c, (0, 0.13, 0))
    shine = [ball("White", (0, 0, 0), 0.055, (0.75, 0.2, 2.0), 10, (0, 0.55, 0)), ball("White", (-0.10, 0, -0.17), 0.035, (0.9, 0.25, 1.1), 8)]
    face = grin(0.50, 0.27, 0.42, 0.20, 0.34, 0.12)
    wrap(face, c, r, 0.02, -0.16)
    wrap(shine, c, r, -0.50, 0.30)
    wrap([ball("CandyPink", (s * 0.40, 0, -0.02), 0.085, (1, 0.25, 0.8), 10) for s in (-1, 1)], c, r)
    marks = wrap([brow("Liquorice", -0.18, 0.355, 0.24, 0.03, -10, 0.032), brow("Liquorice", 0.19, 0.44, 0.24, 0.06, 12, 0.032)], c, r)
    blush = [o for o in bpy.data.objects if o.name.startswith("part") and "pivot" not in o and o.parent is None and o not in crown + shine + face + marks]
    boots = []
    for s in (-1, 1):
        boots += [ball("Green", (s * 0.25, -0.24, 0.245), 0.145, (1, 1.45, 0.62), 10), ball("White", (s * 0.25, -0.13, 0.325), 0.125, (1, 1, 0.5), 8)]
    body = part("body", [ball("Tint", c, r, segs=28), crown, shine, face, marks, blush, boots], (0, 0, 0.16), base)
    whites, dots = eyeballs([(-0.165, 0.17, 0.165), (0.17, 0.19, 0.15)], (0.24, 0.12))
    whites.append(eyelid("Tint", -0.165, 0.17, 0.165, 0.30, -0.15))
    eyes = part("eyes", wrap(whites, c, r), c + V((0, -r * 0.96, 0.18)), body)
    gaze = part("pupils", wrap(dots, c, r), c + V((0, -r * 0.98, 0.19)), eyes)
    limb = [tube("Tint", [(0.62, 0, 0.90), (0.76, -0.05, 0.80), (0.85, -0.10, 0.90)], 0.055, segs=8), ball("White", (0.865, -0.11, 0.935), 0.085, (1, 1, 0.62), 8),
            ball("Green", (0.89, -0.13, 1.06), 0.125, (0.95, 0.75, 1.15), 11), ball("Green", (0.79, -0.17, 1.04), 0.052, (0.9, 0.9, 1.5), 7, (0, -0.5, 0))]
    other = mirrored(limb)
    arms = [(part("arm_l", other, (-0.63, 0, 0.90), body), -1), (part("arm_r", limb, (0.63, 0, 0.90), body), 1)]
    act(body, eyes, gaze, arms=arms, lift=62, stars=whirl(c, body), above=0.95)


STITCH = "#a04a12"


def stitches(outline, centre, inset, depth, count, m=STITCH, r=0.021, keep=lambda x, z: True, loc=(0, 0, 0), power=2.6):
    """Chunky running stitches just inside the edge of a cushion()."""
    pts = [V(p) for p in outline] + [V(outline[0])]
    run = [0.0]
    for a, b in zip(pts, pts[1:]):
        run.append(run[-1] + (b - a).length)

    def at(d):
        d %= run[-1]
        i = max(k for k in range(len(run) - 1) if run[k] <= d)
        p = pts[i].lerp(pts[i + 1], (d - run[i]) / max(1e-6, run[i + 1] - run[i]))
        q = V(centre) + (p - V(centre)) * inset
        return V((q.x, 0, q.y))
    y = -depth / 2 * math.sqrt(1 - inset ** power) - 0.004
    out, step = [], run[-1] / count
    for i in range(count):
        a, m_, b = at(step * i), at(step * (i + 0.3)), at(step * (i + 0.6))
        if keep(m_.x, m_.z):
            out.append(tube(m, [a + V((0, y + 0.012, 0)), m_ + V((0, y - 0.008, 0)), b + V((0, y + 0.012, 0))], [r * 0.7, r, r * 0.7], segs=5))
    return move(out, loc)


@asset("dynamic")
def token_star():
    """Gold. A home-made felt tree topper, terribly proud of it."""
    base = plinth()
    c = (0, 0, 0.94)
    soft = lambda pts: rounded(rounded(pts, 1, 0.13), 1, 0.25)  # noqa: E731
    outline = soft(star_outline(1.04, 0.50, tips={1: 0.60, 4: 0.60}))
    felt = [cushion("Tint", outline, 0.46, c)]
    felt += stitches(outline, (0, 0), 0.85, 0.46, 36, keep=lambda x, z: not (abs(x) > 0.34 and -0.12 < z < 0.36) and z < 0.62 and not (-0.36 < z < -0.14), loc=c)
    front = lambda objs, up=0.0: move(list(flatten([objs])), (0, -0.212, c[2] + up))  # noqa: E731
    felt += front(grin(0.24, 0.15, 0.42, 0.0, 0.34, 0.0), -0.055)
    felt += front([ball("CandyRed", (0, -0.03, 0.045), 0.058, (1.05, 0.9, 1), 10), brow(STITCH, -0.155, 0.315, 0.16, 0.035, 10, 0.024), brow(STITCH, 0.155, 0.325, 0.16, 0.035, -4, 0.024)] +
                  [ball("CandyPink", (s * 0.30, 0.02, 0.005), 0.072, (1, 0.4, 0.85), 10) for s in (-1, 1)])
    scarf = [neck_scarf("Teal", "White", (0, 0, 0.67), 0.475, 0.225, 0.082, 7), ball("Teal", (0.22, -0.265, 0.665), 0.09, (1.1, 0.8, 1), 8)]
    body = part("body", felt + scarf, (0, 0, 0.16), base)
    whites, dots = eyeballs([(-0.15, 0.165, 0.125), (0.15, 0.165, 0.112)], (0.05, 0.12), 0.56)
    eyes = part("eyes", front(whites), (0, -0.215, c[2] + 0.165), body)
    gaze = part("pupils", front(dots), (0, -0.25, c[2] + 0.165), eyes)
    shape = soft([(1.0, 0.325), (0.27, 0.42), (0.10, 0.10), (0.44, -0.17)])
    mid = (0.50, 0.17)
    limb = [cushion("Tint", shape, 0.38, c, centre=mid)] + stitches(shape, mid, 0.78, 0.38, 15, keep=lambda x, z: x > 0.47, loc=c)
    other = mirrored(limb)
    pivot = (0.36, 0, c[2] + 0.12)
    arms = [(part("arm_l", other, (-0.36, 0, pivot[2]), body), -1), (part("arm_r", limb, pivot, body), 1)]
    hat = part("hat", bobble_hat("Teal", "White", 0.225, 0.40, (0.01, 0, 1.63), (0, 0.13, 0), 0.115), (0, 0, 1.63), body)
    tail = part("scarf", scarf_tail("Teal", "White", [(0.22, -0.30, 0.65), (0.26, -0.36, 0.55), (0.28, -0.37, 0.44), (0.29, -0.36, 0.34)], 0.16), (0.22, -0.29, 0.65), body)
    act(body, eyes, gaze, arms=arms, lift=30, flop=hat, stars=whirl((0, 0, 1.0), body), above=1.0, flags=[tail], roll=0.032)


@asset("dynamic")
def token_snowman():
    """Blue. A lopsided optimist whose best friend is a robin."""
    base = plinth()
    belly = [lumpy("Snow", (0, 0, 0.60), 0.50, (1.06, 1, 0.94), 22, 0.09), ball("Snow", (0, 0, 0.17), 0.50, (1.04, 1.04, 0.16), 16)]
    belly += [ball("Coal", (0.01, -0.50, 0.735), 0.052, (1, 0.7, 1), 8), ball("Coal", (-0.01, -0.515, 0.555), 0.052, (1, 0.7, 1), 8)]
    belly += [neck_scarf("Tint", "White", (0, 0, 1.0), 0.34, 0.32, 0.095), ball("Tint", (0.17, -0.35, 0.985), 0.10, (1.1, 0.8, 1), 10)]
    body = part("body", belly, (0, 0, 0.16), base)
    c, r = V((0, 0, 1.345)), 0.41
    skull = [lumpy("Snow", c, r, (1.03, 1, 0.97), 20, 0.05)]
    skull += [tube("Carrot", [(0, -0.36, 1.33), (0.03, -0.49, 1.345), (0.09, -0.61, 1.35), (0.18, -0.72, 1.33)], [0.088, 0.074, 0.05, 0.014], segs=9)]
    skull += wrap([ico("Coal", (x, -0.005, -0.150 + 1.35 * x * x + 0.10 * x), 0.030, 1) for x in (-0.20, -0.125, -0.045, 0.04, 0.12, 0.20)], c, r)
    skull += wrap([ball("CandyPink", (s * 0.255, 0.012, -0.035), 0.07, (1, 0.3, 0.8), 10) for s in (-1, 1)], c, r)
    skull += wrap([brow("Bark", -0.14, 0.185, 0.15, 0.02, 4, 0.024), brow("Bark", 0.15, 0.215, 0.16, 0.045, 6, 0.024)], c, r)
    head = part("head", skull, (0, 0, 1.02), body)
    coals = []
    for x, s in ((-0.13, 0.072), (0.135, 0.062)):
        coals += [ball("Coal", (x, -0.005, 0.075), s, (1, 0.55, 1.15), 10), ico("White", (x - 0.022, -0.005 - s * 0.5, 0.105), s * 0.28, 1)]
    eyes = part("eyes", wrap(coals, c, r), c + V((0, -r * 0.94, 0.075)), head)
    hat = part("hat", bobble_hat("Tint", "White", 0.335, 0.39, (0.01, 0.03, 1.60), (-0.14, 0.13, 0)), (0, 0.03, 1.60), head)
    right = [tube("Bark", [(0.42, -0.02, 0.76), (0.60, -0.07, 0.86), (0.73, -0.12, 1.02), (0.79, -0.14, 1.20)], [0.042, 0.036, 0.032, 0.026], segs=7)]
    right += [tube("Bark", [a, b], [0.026, 0.02], segs=6) for a, b in (((0.74, -0.12, 1.06), (0.88, -0.14, 1.15)), ((0.765, -0.13, 1.12), (0.68, -0.16, 1.24)))]
    left = [tube("Bark", [(-0.42, -0.02, 0.76), (-0.62, -0.10, 0.80), (-0.78, -0.16, 0.86), (-0.92, -0.20, 0.98)], [0.042, 0.036, 0.032, 0.026], segs=7)]
    left += [tube("Bark", [a, b], [0.026, 0.02], segs=6) for a, b in (((-0.80, -0.17, 0.88), (-0.95, -0.20, 0.84)), ((-0.86, -0.18, 0.92), (-0.83, -0.22, 1.05)))]
    left += robin((-0.66, -0.12, 0.82), 1.35, 0.2)
    arms = [(part("arm_l", left, (-0.44, -0.02, 0.76), body), -1), (part("arm_r", right, (0.44, -0.02, 0.76), body), 1)]
    tail = part("scarf", scarf_tail("Tint", "White", [(0.17, -0.38, 0.97), (0.20, -0.50, 0.86), (0.22, -0.56, 0.72), (0.23, -0.56, 0.58)], 0.18, 0.065), (0.17, -0.37, 0.97), body)
    act(body, eyes, head=head, arms=arms, lift=42, flop=hat, stars=whirl(c, head), above=0.62, flags=[tail])


def tier(z0, z1, r0, r1, lobes, phase=0.0, wave=0.07, belly=0.05, tilt=0.0):
    """The surface of one skirt of a plump toy tree, for skirt() and icing()."""
    lean = Matrix.Rotation(tilt, 3, "X")

    def surf(v, a):
        k = max(0.0, v)
        f = math.cos(lobes * a + phase) * k ** 4
        r = (r1 + (r0 - r1) * k ** 0.85 + belly * math.sin(math.pi * min(k, 1))) * (1 + wave * f)
        return V((0, 0, z1)) + lean @ V((r * math.cos(a), r * math.sin(a), (z0 - z1) * k - 0.055 * f))
    return surf


def skirt(m, surf, segs=26, rows=(0, 0.35, 0.7, 1.0)):
    bm = bmesh.new()
    rings = [[bm.verts.new(surf(v, TAU * k / segs)) for k in range(segs)] for v in rows]
    top = surf(0, 0)
    for shrink, up in ((0.90, -0.035), (0.5, 0.05)):
        ring = [surf(1.0, TAU * k / segs) for k in range(segs)]
        mid = sum(ring, V()) / segs
        rings.append([bm.verts.new(mid + (p - mid) * shrink + V((0, 0, up))) for p in ring])
    for x, y in zip(rings, rings[1:]):
        for k in range(segs):
            bm.faces.new((x[k], x[(k + 1) % segs], y[(k + 1) % segs], y[k]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    return from_bmesh(bm, m, sharp=60)


def on_skirt(surf, v, a, out=0.03):
    """A point just outside a skirt. a is in degrees, 0 is the front."""
    a = math.radians(a - 90)
    n = (surf(v + 0.01, a) - surf(v - 0.01, a)).cross(surf(v, a + 0.01) - surf(v, a - 0.01)).normalized()
    return surf(v, a) + n * out


@asset("dynamic")
def token_tree():
    """Green. Painfully shy: it holds its top skirt up just far enough to peep out."""
    base = plinth()
    low, mid = tier(0.36, 1.06, 0.70, 0.20, 8), tier(0.84, 1.32, 0.56, 0.20, 7, 1.0)
    top = tier(1.47, 1.95, 0.46, 0.06, 6, 1.6, belly=0.06, tilt=-0.27)
    trunk = [cyl("Wood", (0, 0, 0.27), 0.17, 0.26, 12), skirt("Tint", low), icing("Snow", low, 0.52, 0.055, 26, 4, 6, 0.26)]
    trunk += [ico(FAIRY[i % 5], on_skirt(low, 0.80 + 0.07 * (i % 2), a), 0.042, 1) for i, a in enumerate((-100, -66, -34, -2, 30, 63, 98))]
    trunk += [ball(m, on_skirt(low, 1.0, a, 0.035) - V((0, 0, 0.02)), 0.066, segs=7) for m, a in (("CandyRed", -52), ("Gold", -12), ("GumBlue", 45), ("CandyRed", 85))]
    body = part("body", trunk, (0, 0, 0.16), base)
    c, r = V((0, -0.11, 1.275)), 0.335
    cape = [skirt("Tint", mid), icing("Snow", mid, 0.58, 0.05, 26, 4, 6, 0.24)]
    cape += [ico(FAIRY[(i * 2 + 1) % 5], on_skirt(mid, 0.84 + 0.06 * (i % 2), a), 0.040, 1) for i, a in enumerate((-88, -48, -14, 20, 54, 92))]
    cape += [ball(m, on_skirt(mid, 1.0, a, 0.03) - V((0, 0, 0.02)), 0.06, segs=7) for m, a in (("GumBlue", -32), ("CandyRed", 5), ("Gold", 38), ("CandyRed", -70))]
    cape += [ball("#dba468", c, r, (1.05, 1, 1), 14)]
    cape += wrap([ball("CandyRed", (0, -0.03, -0.02), 0.058, (1.15, 0.9, 0.95), 12), smile("WoodDark", 0.15, 0.035, 0.018, steps=5)] + [ball("CandyPink", (s * 0.225, 0.01, -0.045), 0.058, (1, 0.3, 0.8), 8) for s in (-1, 1)], c, r)
    move(cape[-3], (0, 0, -0.095))
    chest = part("cape", cape, (0, 0, 0.92), body)
    whites, dots = eyeballs([(-0.125, 0.10, 0.118), (0.125, 0.10, 0.118)], (0.0, 0.05), 0.58)
    eyes = part("eyes", wrap(whites, c, r), c + V((0, -r * 0.97, 0.085)), chest)
    gaze = part("pupils", wrap(dots, c, r), c + V((0, -r, 0.085)), eyes)
    hood = [skirt("Tint", top), icing("Snow", top, 0.56, 0.05, 26, 4, 5, 0.32)]
    hood += [ico(FAIRY[(i * 2) % 5], on_skirt(top, 0.86, a), 0.038, 1) for i, a in enumerate((-75, -38, 0, 38, 75))]
    hood += [star("Gold", (0.03, 0.03, 2.02), 0.205, 0.10, 0.10, rot=(-0.1, 0.24, 0))]
    hood = part("top", hood, (0, 0.26, 1.42), chest)
    limb = [tube("Bark", [(0.36, -0.14, 1.08), (0.47, -0.27, 1.16), (0.42, -0.36, 1.31)], 0.034, segs=7), ball("CandyRed", (0.40, -0.40, 1.41), 0.088, (0.95, 0.75, 1.15), 9),
            ball("CandyRed", (0.325, -0.42, 1.39), 0.038, (0.9, 0.9, 1.4), 6, (0, -0.6, 0)), ball("White", (0.415, -0.375, 1.325), 0.062, (1, 1, 0.6), 8)]
    other = mirrored(limb)
    arms = [(part("arm_l", other, (-0.37, -0.15, 1.08), chest), -1), (part("arm_r", limb, (0.37, -0.15, 1.08), chest), 1)]
    hide = [K(1.2 * i / 24, (16, 1.5 * (1 if i % 2 else -1), 0), (0, -0.04, -0.17)) for i in range(25)]
    fling = [K(0), K(0.12, (6, 0, 0), (0, 0, -0.06)), K(0.32, (-16, 6, 0), (0, 0, 0.13)), K(0.50, (4, 0, 0), (0, 0, -0.04)), K(0.76, (-18, -6, 0), (0, 0, 0.16)), K(0.96, (5, 0, 0), (0, 0, -0.04)), K(1.12, (-6, 0, 0), (0, 0, 0.04)), K(1.4)]
    droop = [K(0), K(0.45, (-6, 0, 0), (0, 0, 0.03)), K(1.25, (-6, 0, 0), (0, 0, 0.03)), K(1.6)]
    mope = [K(0), K(0.42, (4, 0, 0)), K(0.65, (4, 0, 9)), K(0.88, (4, 0, -9)), K(1.10, (4, 0, 5)), K(1.28, (4, 0, 0)), K(1.6)]
    act(body, eyes, gaze, head=chest, arms=arms, lift=55, flop=hood, stars=whirl((0, 0.05, 1.62), hood), above=0.62, roll=0.032, arm=lambda side, up, fwd: (0, side * up * 0.6, 0),
        more={"scared": {hood: hide}, "cheer": {hood: fling}, "sad": {hood: droop, chest: mope}})


@asset("dynamic")
def token_sleigh():
    """Purple. A very small teddy who has clearly never driven a sleigh before."""
    base = plinth()
    deg_ = 40
    turn = Matrix.Rotation(math.radians(deg_), 3, "Z")

    def put(name, objs, pivot, parent):
        return part(name, move(list(flatten([objs])), rot=(0, 0, math.radians(deg_))), turn @ V(pivot), parent)

    # side view as (y, z): the front is at -y
    edge = [(0.86, 1.24), (0.74, 1.05), (0.54, 0.90), (0.22, 0.82), (-0.08, 0.80), (-0.34, 0.86), (-0.52, 1.00), (-0.68, 1.12)]
    shell = edge + [(-0.80, 1.02), (-0.75, 0.80), (-0.62, 0.57), (-0.42, 0.44), (0.46, 0.41), (0.68, 0.52), (0.84, 0.80), (0.96, 1.22)]
    side = rounded(shell, 1)
    hull = [slab("Tint", side, 0.09, (s * 0.33, 0, 0), (0, 0, math.pi / 2), 0.025) for s in (-1, 1)]
    hull += [strap("Tint", [(0, -0.44, 0.47), (0, -0.62, 0.62), (0, -0.74, 0.84), (0, -0.74, 1.03)], 0.62, 0.08, segs=6), strap("Tint", [(0, 0.60, 0.50), (0, 0.76, 0.76), (0, 0.88, 1.06), (0, 0.89, 1.20)], 0.62, 0.08, segs=6),
             chip("Wood", (0, 0.06, 0.60), (0.58, 1.15, 0.36), 0.03)]
    rail = [V((0, y, z + 0.02)) for y, z in ([(0.93, 1.20)] + edge + [(-0.80, 1.05), (-0.79, 0.93), (-0.72, 0.92)])]
    hull += [tube("Gold", [p + V((s * 0.33, 0, 0)) for p in rail], 0.036, segs=5) for s in (-1, 1)]
    curl = [(0.92, 0.42), (0.84, 0.28), (0.66, 0.215), (0.3, 0.21), (-0.1, 0.21), (-0.46, 0.215), (-0.72, 0.27), (-0.92, 0.41), (-1.0, 0.60), (-0.94, 0.77), (-0.80, 0.80), (-0.74, 0.69), (-0.82, 0.62)]
    for s in (-1, 1):
        hull += [tube("Gold", [(s * 0.30, y, z) for y, z in curl], 0.042, segs=6)]
        hull += [tube("Gold", [(s * 0.30, y, 0.21), (s * 0.31, y + 0.02, 0.46)], 0.036, segs=5) for y in (-0.38, 0.42)]
    hull += [flat_star("Gold", (-0.39, 0.16, 0.62), 0.15, 0.05, (0, 0.2, -math.pi / 2))]
    hull += [ico("White", (-0.375, y, z), 0.038, 1) for y, z in ((-0.16, 0.61), (-0.38, 0.65), (0.48, 0.64), (0.68, 0.78))]
    hull += [ball("GlowWarm", (0, -0.90, 1.0), 0.085, segs=8), cyl("Gold", (0, -0.90, 1.09), 0.085, 0.05, 8, r2=0.03), cyl("Gold", (0, -0.82, 0.99), 0.035, 0.12, 8, rot=(math.pi / 2, 0, 0))]
    body = put("body", hull, (0, 0, 0.17), base)
    load = parcel((0, 0.47, 0.76), (0.58, 0.54, 0.56), "Teal", "Gold", 0, 0)
    load += parcel((-0.05, 0.47, 1.33), (0.42, 0.42, 0.38), "GumOrange", "White", 0.35, 0)
    load += parcel((0.02, 0.47, 1.72), (0.30, 0.30, 0.27), "CandyPink", "White", -0.3, 0.24)
    load += [move(candy(cane(0.76, 0.12, 5), 0.045), (-0.19, 0.62, 1.26), (0, -0.28, 0.6))[0]]
    load += [move(candy([(0, 0, 0), (0, 0, 0.12), (0, 0, 0.24), (0, 0, 0.36)], 0.05, ("Green", "White")), (0.22, 0.52, 1.24), (0.1, 0.35, 0))[0]]
    pile = put("presents", load, (0, 0.47, 0.78), body)
    fur, pale = "#b8713c", "DeerLight"
    suit = [ball(fur, (0, -0.13, 0.97), 0.215, (1.05, 0.9, 1.1), 11), ball(pale, (0, -0.24, 0.97), 0.13, (1, 0.8, 1.1), 8)]
    bear = put("bear", suit + [neck_scarf("Red", "White", (0, -0.13, 1.155), 0.165, 0.15, 0.06, 6, 12, 2)], (0, -0.10, 0.80), body)
    c, r = V((0, -0.16, 1.42)), 0.27
    skull = [ball(fur, c, r, (1.08, 0.98, 0.96), 14), ball(pale, (0, -0.385, 1.335), 0.125, (1.15, 0.75, 0.85), 10), ball("Coal", (0, -0.475, 1.385), 0.044, (1.35, 0.8, 0.95), 7)]
    skull += wrap([smile("#4d2a18", 0.10, 0.03, 0.013, steps=5)], (0, -0.385, 1.31), 0.115)
    for s in (-1, 1):
        skull += [ball(fur, (s * 0.215, -0.12, 1.625), 0.098, (1, 0.65, 1), 8), ball(pale, (s * 0.215, -0.17, 1.62), 0.06, (1, 0.5, 1), 6)]
        skull += [torus("Brass", (s * 0.112, -0.405, 1.475), 0.098, 0.028, (math.pi / 2, 0, s * 0.22), 12, 5), ball("White", (s * 0.112, -0.395, 1.475), 0.095, (1, 0.35, 1), 10, (0, 0, s * 0.22))]
    skull += [tube("WoodDark", [(c.x + 0.292 * math.sin(a), c.y - 0.268 * math.cos(a), 1.475 + 0.015 * math.cos(a)) for a in (TAU * i / 14 for i in range(14))], 0.036, True, 4)]
    peek = -math.radians(22)
    about = c + V((0, 0, 0))

    def face_us(objs):
        objs = list(flatten([objs]))
        return move(move(move(objs, -about), rot=(0.06, 0, peek)), about)
    head = put("head", face_us(skull), (0, -0.14, 1.18), bear)
    dots = []
    for s in (-1, 1):
        dots += [ball("Coal", (s * 0.112 - 0.005, -0.43, 1.475), 0.047, (1, 0.4, 1.1), 8), ico("White", (s * 0.112 - 0.022, -0.452, 1.495), 0.015, 1)]
    gaze = put("pupils", face_us(dots), about + Matrix.Rotation(peek, 3, "Z") @ (V((0, -0.43, 1.475)) - about), head)
    limb = [tube(fur, [(0.16, -0.16, 1.07), (0.24, -0.32, 1.03), (0.21, -0.50, 1.10)], 0.062, segs=8), ball(fur, (0.205, -0.54, 1.12), 0.078, segs=8)]
    other = mirrored(limb)
    arms = [(put("arm_l", other, (-0.16, -0.17, 1.07), bear), -1), (put("arm_r", limb, (0.16, -0.17, 1.07), bear), 1)]
    tail = put("scarf", [strap("Red", [(-0.12, -0.02, 1.16), (-0.26, 0.10, 1.20), (-0.40, 0.22, 1.16), (-0.52, 0.36, 1.21)], 0.13, 0.05, (0.2, 0, 1), segs=6)], (-0.10, -0.03, 1.16), bear)
    dab(tail, lambda p, i: "White" if (i // 6) == 1 else None)
    ct, st = math.cos(math.radians(deg_)), math.sin(math.radians(deg_))
    act(body, None, gaze, head=head, arms=arms, lift=78, flop=pile, stars=whirl(turn @ c, head), above=0.42, flags=[tail], turn=deg_, roll=0.025,
        arm=lambda side, up, fwd: (-up * ct, -up * st, side * fwd * 0.35))


# ---------------------------------------------------------------- tiles
def counter(top, rims, r=1.05, segs=28, group=2):
    """A board tile: a bevelled disc whose top face is at z = 0.22, with a raised rim in one or more colours."""
    rims = (rims,) if isinstance(rims, str) else rims
    o = lathe(rims[0], [(r - 0.05, 0), (r, 0.05), (r, 0.20), (r - 0.045, 0.27), (r - 0.13, 0.27), (r - 0.17, 0.22)], segs=segs)
    dab(o, lambda c, i: top if i > segs * 5 else rims[(i % segs) // group % len(rims)])
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < -0.9], context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    return o


def tile(top, rims, icon, r=1.05, lift=0.06, extra=(), **kw):
    """icon is modelled standing on z = 0 and is lifted to hover just above the disc."""
    disc = part("disc", [counter(top, rims, r, **kw), list(extra)])
    icon = list(flatten([icon]))
    tall = max(v.co.z for o in icon for v in o.data.vertices)
    part("icon", move(icon, (0, 0, 0.22 + lift), scale=min(1.0, 1.0 / tall)), (0, 0, 0.22), disc)


def snowflake(m, r, thick=0.07):
    out = [cyl(m, (0, 0, 0), r * 0.2, thick * 2, 6)]
    for k in range(6):
        a = TAU * k / 6
        d = V((math.sin(a), -math.cos(a), 0))
        out += [tube(m, [d * 0.0, d * r], thick, segs=6), ico(m, d * r, thick * 1.35, 1)]
        for at, long in ((0.42, 0.30), (0.70, 0.24)):
            out += [tube(m, [d * r * at, d * r * at + Matrix.Rotation(s * TAU / 6.5, 3, "Z") @ d * r * long], thick * 0.85, segs=5) for s in (-1, 1)]
    return out


@asset("dynamic")
def tile_normal():
    tile("#7fb2ea", "Snow", snowflake("White", 0.70), lift=0.07)


@asset("dynamic")
def tile_present():
    gift = parcel((0, 0, 0), (0.70, 0.62, 0.52), "White", "Gold", 0.32, 0.40, 8)
    tile("Red", "Gold", gift)


def humbug_body(length, r, segs=12, twist=2.0, group=1):
    """A stripy mint pillow along x."""
    prof = [(r * math.sin(math.pi * (0.06 + 0.88 * i / 8)) ** 0.62, -length / 2 + length * i / 8) for i in range(9)]
    return swirl(prof, ("HumbugPlum", "HumbugCream"), segs, group, twist, rot=(0, math.pi / 2, 0), sharp=80)


@asset("dynamic")
def tile_humbug():
    z = 0.40
    icon = [move(humbug_body(0.70, 0.345), (0, 0, z))]
    for s in (-1, 1):
        icon += [knit("GumPurple", [(0.08, 0), (0.12, 0.05), (0.30, 0.25), (0.0, 0.15)], 12, 0.15, (s * 0.31, 0, z), (0, s * math.pi / 2, 0))]
        icon += [ball("GlowYellow", (s * 0.125, -0.315, z + 0.03), 0.088, (1, 0.45, 0.85), 9), ball("Liquorice", (s * 0.105, -0.355, z + 0.02), 0.036, (1, 0.5, 1.1), 6),
                 chip("RedDark", (s * 0.145, -0.345, z + 0.135), (0.25, 0.10, 0.085), 0.02, (0, s * -0.45, 0))]
    tile("HumbugPlum", "Wrapper", icon, lift=0.08)


@asset("dynamic")
def tile_snowball():
    tile("Blue", "White", [lumpy("Snow", p, s, segs=12, amount=0.12) for p, s in (((-0.27, 0, 0.27), 0.29), ((0.27, 0.03, 0.26), 0.28), ((0.01, -0.02, 0.68), 0.27))], lift=0.02)


@asset("dynamic")
def tile_train():
    icon = [lathe("Red", [(0.0, -0.44), (0.12, -0.43), (0.19, -0.38), (0.21, -0.30), (0.21, 0.12), (0, 0.12)], (0, 0, 0.40), 12, (0, math.pi / 2, 0)),
            chip("Red", (0.28, 0, 0.46), (0.34, 0.46, 0.56), 0.03), chip("Gold", (0.28, 0, 0.78), (0.46, 0.56, 0.09), 0.03), chip("GlowWindow", (0.28, -0.225, 0.58), (0.19, 0.04, 0.19), 0.01),
            chip("Iron", (0.0, 0, 0.20), (0.86, 0.36, 0.12), 0.03), lathe("Iron", [(0.07, 0), (0.07, 0.16), (0.13, 0.27), (0.10, 0.29), (0, 0.27)], (-0.25, 0, 0.57), 10),
            ball("Gold", (0.0, 0, 0.61), 0.09, segs=8), prism("Gold", [(-0.62, 0.02), (-0.38, 0.02), (-0.38, 0.20)], 0.36, bevel=0)]
    icon += [cyl("Iron", (x, -0.20, z), z, 0.09, 12, rot=(math.pi / 2, 0, 0)) for x, z in ((-0.22, 0.13), (0.03, 0.13), (0.29, 0.17))]
    icon += [cyl("Gold", (x, -0.25, z), z * 0.45, 0.04, 8, rot=(math.pi / 2, 0, 0)) for x, z in ((-0.22, 0.13), (0.03, 0.13), (0.29, 0.17))]
    icon += [pom("White", (-0.20, 0, 0.93), 0.11, 1, 0.05), pom("White", (-0.05, 0.02, 1.03), 0.08, 1, 0.05)]
    tile("GreenDark", "Gold", move(icon, (0.05, 0, 0), (0, 0, 0.38), 1.08))


@asset("dynamic")
def tile_toboggan():
    rail = [(0.46, 0.05), (-0.18, 0.05), (-0.42, 0.12), (-0.54, 0.28), (-0.47, 0.42)]
    icon = [tube("Red", [(s * 0.25, y, z) for y, z in rail], 0.048, segs=6) for s in (-1, 1)]
    icon += [chip("WoodLight", (x, 0.06, 0.25), (0.165, 0.94, 0.07), 0.02) for x in (-0.18, 0, 0.18)]
    icon += [chip("Wood", (0, y, 0.19), (0.62, 0.10, 0.07), 0.02) for y in (-0.24, 0.32)] + [tube("Wood", [(-0.27, -0.47, 0.42), (0.27, -0.47, 0.42)], 0.045, segs=6)]
    icon += [tube("Wood", [(s * 0.25, y, 0.05), (s * 0.25, y, 0.2)], 0.035, segs=5) for s in (-1, 1) for y in (-0.24, 0.32)]
    icon += [tube("White", [(-0.25, -0.50, 0.40), (-0.22, -0.40, 0.53), (0, -0.20, 0.60), (0.22, -0.40, 0.53), (0.25, -0.50, 0.40)], 0.026, segs=5)]
    tile("Orange", "White", move(icon, (0.02, 0.10, 0.34), (0.42, 0, 0.55), 1.2))


@asset("dynamic")
def tile_yeti():
    n = 30
    fuzz = [((0.44 if i % 2 else 0.53) * math.sin(TAU * i / n) * 1.0, (0.44 if i % 2 else 0.53) * math.cos(TAU * i / n) * 0.98) for i in range(n)]
    paw = [cushion("YetiFur", fuzz, 0.34, rings=(0.86, 0.5))]
    paw += [ball("#2f6fa8", (0, -0.13, -0.15), 0.215, (1.15, 0.45, 0.85), 10)]
    paw += [ball("#2f6fa8", (x, -0.13, z), 0.092, (0.95, 0.6, 1.2), 8, (0, t, 0)) for x, z, t in ((-0.30, 0.07, -0.45), (-0.115, 0.215, -0.12), (0.115, 0.215, 0.12), (0.30, 0.07, 0.45))]
    paw += [cone("Cream", (x, -0.05, z), 0.055, 0.17, 6, (0, t, 0)) for x, z, t in ((-0.40, 0.40, -0.6), (-0.145, 0.55, -0.18), (0.145, 0.55, 0.18), (0.40, 0.40, 0.6))]
    tile("Teal", "White", move(paw, (0, 0, 0.50), (-0.28, 0, 0)))


# one colour per wedge, clockwise from the top: +3, present, jackpot, others back, back 2, two presents, all forward, overtake
WEDGES = ["CandyRed", "Green", "GumYellow", "Purple", "Coal", "Teal", "Blue", "GumOrange"]


@asset("dynamic")
def tile_wheel():
    segs, r = 16, 0.42
    disc = lathe("White", [(0.0, 0.05), (r, 0.05), (r, -0.05), (0, -0.05)], segs=segs)
    dab(disc, lambda c, i: WEDGES[(i // 2) % 4] if i < segs else None)
    icon = [disc, torus("White", (0, 0, 0), r + 0.015, 0.06, segs=16, ring=6), ball("Gold", (0, 0, 0.07), 0.11, (1, 1, 0.6), 8)]
    icon += [ico("GlowWhite", ((r + 0.015) * math.cos(TAU * k / 8), (r + 0.015) * math.sin(TAU * k / 8), 0.065), 0.045, 1) for k in range(8)]
    move(icon, (0, 0, 0.56), (math.pi / 2, 0, 0))
    icon += [cone("CandyRed", (0, -0.09, 1.03), 0.10, 0.17, 6, (math.pi, 0, 0)), tube("Wood", [(-0.32, 0.12, 0), (0, 0.12, 0.62)], 0.055, segs=6), tube("Wood", [(0.32, 0.12, 0), (0, 0.12, 0.62)], 0.055, segs=6), chip("Wood", (0, 0.10, 0.03), (0.86, 0.26, 0.09), 0.02)]
    tile("Purple", "Gold", move(icon, rot=(-0.16, 0, 0)), lift=0.02)


@asset("dynamic")
def tile_camera():
    icon = [chip("Iron", (0, 0, 0.30), (0.90, 0.34, 0.56), 0.06), chip("Silver", (0, 0, 0.56), (0.92, 0.36, 0.13), 0.04), chip("Silver", (0, 0, 0.67), (0.36, 0.30, 0.17), 0.05, taper=0.8),
            lathe("Silver", [(0.25, 0), (0.25, 0.13), (0.215, 0.17), (0.185, 0.17), (0.175, 0.12)], (0, -0.14, 0.29), 14, (math.pi / 2, 0, 0)),
            ball("IceDeep", (0, -0.25, 0.29), 0.18, (1, 0.45, 1), 12), ico("White", (-0.065, -0.325, 0.35), 0.036, 1), chip("GlowWhite", (0.32, -0.165, 0.57), (0.17, 0.05, 0.10), 0.015), cyl("CandyRed", (-0.32, 0, 0.65), 0.07, 0.08, 8)]
    tile("Pink", "White", move(icon, (0, 0.03, 0.06), (-0.22, 0, 0.22)))


def cracker_profile(length, r, flare):
    """(radius, x) from the middle to one end."""
    return [(r, 0), (r, length * 0.50), (r * 0.93, length * 0.55), (r * 0.48, length * 0.64), (r * 0.52, length * 0.68), (flare * 0.95, length * 0.92), (flare, length), (flare * 0.8, length * 0.985), (0, length * 0.80)]


@asset("dynamic")
def tile_cracker():
    icon, segs = [], 14
    for s in (-1, 1):
        half = knit("CandyRed", cracker_profile(0.62, 0.215, 0.25), segs, 0.03)
        bands(half, segs, [None, "Green", None, "Green", "White", None, None, None])
        icon += [move(half, rot=(0, s * math.pi / 2, 0))[0]]
    icon += [flat_star("White", (0, -0.225, 0), 0.15, 0.05)]
    tile("Gold", "RedDark", move(icon, (0, 0, 0.46), (0, -0.5, 0)))


@asset("dynamic")
def tile_cocoa():
    cup = lathe("Red", [(0.23, 0), (0.29, 0.04), (0.33, 0.20), (0.33, 0.52), (0.30, 0.55), (0.28, 0.50)], (0, 0, 0), 16)
    dab(cup, lambda c, i: "Choc" if c.z > 0.49 and math.hypot(c.x, c.y) < 0.2 else None)
    icon = [cup, torus("Red", (0.34, 0, 0.29), 0.15, 0.052, (math.pi / 2, 0, 0), 12, 6), flat_star("White", (0, -0.335, 0.28), 0.15, 0.05)]
    icon += [chip(m, p, (0.16, 0.16, 0.13), 0.03, (0.3, 0.2, t)) for m, p, t in (("White", (-0.10, -0.08, 0.555), 0.4), ("Pink", (0.09, -0.12, 0.55), 1.0), ("White", (0.02, 0.08, 0.59), 0.1))]
    icon += [move(candy(cane(0.70, 0.10, 6), 0.042, segs=8), (0.13, 0.10, 0.30), (0, 0.22, 0.3))[0]]
    tile("Choc", "Cream", move(icon, (-0.06, 0, 0)))


@asset("dynamic")
def tile_ice():
    boot = rounded([(-0.12, 0.26), (0.24, 0.26), (0.24, 0.52), (0.20, 0.86), (-0.17, 0.86), (-0.15, 0.62), (-0.32, 0.53), (-0.46, 0.44), (-0.46, 0.26)], 1, 0.2)
    icon = [slab("Red", boot, 0.27, bevel=0.05), pom("White", (0.02, 0, 0.87), 0.21, 2, 0.06)]
    move(icon[1], (0, 0, 0.43), scale=(1.08, 0.86, 0.5))
    blade = rounded([(-0.56, 0.16), (-0.50, 0.03), (0.32, 0.03), (0.32, 0.11), (-0.44, 0.11), (-0.48, 0.19)], 1)
    icon += [prism("Gold", blade, 0.10, bevel=0)] + [chip("Gold", (x, 0, 0.18), (0.12, 0.10, 0.18), 0.015) for x in (-0.28, 0.14)] + [chip("White", (-0.10, 0, 0.27), (0.74, 0.30, 0.07), 0.025)]
    icon += [tube("White", [(-0.20 + 0.03 * k, -0.15, 0.52 + 0.10 * k), (-0.02 + 0.03 * k, -0.15, 0.56 + 0.10 * k)], 0.026, segs=5) for k in range(3)]
    tile("IceWhite", "IceDeep", move(icon, (0.05, 0, 0.02), (-0.08, 0, 0.30)))


@asset("dynamic")
def tile_santa():
    path = [(0, 0, 0.14), (0.0, 0, 0.32), (0.03, 0, 0.50), (0.12, 0, 0.66), (0.26, -0.02, 0.72), (0.38, -0.04, 0.64), (0.44, -0.06, 0.50)]
    hat = [tube("Red", path, [0.37, 0.34, 0.27, 0.19, 0.13, 0.09, 0.06], segs=14), pom("White", (0.45, -0.07, 0.41), 0.135, 2)]
    brim = torus("White", (0, 0, 0.12), 0.34, 0.125, segs=16, ring=8)
    for v in brim.data.vertices:
        v.co += V((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * 0.016
    tile("Green", "White", move(hat + [brim], (-0.05, 0, 0), (-0.10, 0, 0)))


@asset("dynamic")
def tile_fork():
    icon = [tube("Wood", [(0, 0, 0), (0.01, 0, 0.5), (0, 0, 0.95)], 0.07, segs=8), ball("Snow", (0, 0, 0.96), 0.12, (1, 1, 0.55), 8), ball("Snow", (0, 0, 0.02), 0.25, (1, 0.9, 0.4), 10)]
    for s, z, m, t in ((-1, 0.70, "Red", 0.10), (1, 0.41, "Green", 0.07)):
        sign = [(-0.16, -0.125), (0.34, -0.125), (0.54, 0.0), (0.34, 0.125), (-0.16, 0.125)]
        icon += [move(slab(m, sign, 0.10, bevel=0.022), (0, -0.09, z), (0, s * t, 0), (s, 1, 1))[0]]
        icon += [move(strap("Snow", [(-0.15, -0.09, 0.14), (0.10, -0.09, 0.145), (0.33, -0.09, 0.14)], 0.13, 0.075, (0, 1, 0), [0.8, 1.0, 0.7], 6), (0, 0, z), (0, s * t, 0), (s, 1, 1))[0]]
        icon += [move(prism("White", [(0.02, -0.03), (0.22, -0.03), (0.22, -0.075), (0.36, 0.0), (0.22, 0.075), (0.22, 0.03), (0.02, 0.03)], 0.05, bevel=0), (0, -0.13, z), (0, s * t, 0), (s, 1, 1))[0]]
    tile("SnowShade", "Wood", move(icon, scale=(1.22, 1.22, 1.08)), lift=0.0)


@asset("dynamic")
def tile_start():
    flag = [tube("White", [(-0.42, 0, 0), (-0.42, 0, 1.0)], 0.045, segs=8), ball("Gold", (-0.42, 0, 1.03), 0.075, segs=8)]
    cloth = strap("Green", [(-0.42 + 0.17 * i, 0.05 * math.sin(i * 1.5), 0.74 - 0.015 * i) for i in range(6)], 0.46, 0.05, (0, 0, 1), segs=6)
    flag += [cloth, flat_star("White", (0.0, -0.05, 0.72), 0.16, 0.05)]
    words = sign("CandyRed", "START", (0, -0.62, 0.245), 0.58, 0.07, (0, 0, 0))
    tile("Snow", ("CandyRed", "White"), move(flag, (0, 0.62, 0)), 1.5, 0.0, [words], segs=40, group=2)


@asset("dynamic")
def tile_finish():
    outline = rounded(star_outline(1.13, 0.56), 1, 0.12)
    big = cushion("White", outline, 0.26, rings=(0.94, 0.80))
    move(big, (0, 0, 0.02), (-math.pi / 2, 0, 0))
    bulbs = [ico(FAIRY[k % 5], (1.415 * math.cos(TAU * k / 20), 1.415 * math.sin(TAU * k / 20), 0.29), 0.055, 1) for k in range(20)]
    tile("Gold", "RedDark", [big], 1.5, 0.05, bulbs, segs=40)


# ---------------------------------------------------------------- props
@asset("dynamic")
def present():
    w, h, t = 0.80, 0.62, 0.05
    walls = [chip("Tint", (s * (w - t) / 2, 0, h / 2), (t, w, h), 0.015) for s in (-1, 1)] + [chip("Tint", (0, s * (w - t) / 2, h / 2), (w - 0.02, t, h), 0.015) for s in (-1, 1)]
    walls += [chip("Tint", (0, 0, 0.05), (w - 0.02, w - 0.02, 0.08), 0.02), chip("GlowWarm", (0, 0, h - 0.17), (w - 2 * t, w - 2 * t, 0.06), 0.01)]
    walls += [chip("Gold", (0, s * (w / 2 + 0.005), h / 2), (0.17, 0.045, h - 0.01), 0.012) for s in (-1, 1)] + [chip("Gold", (s * (w / 2 + 0.005), 0, h / 2), (0.045, 0.17, h - 0.01), 0.012) for s in (-1, 1)]
    dots = [(x, z) for x in (-0.31, -0.17, 0.17, 0.31) for z in (0.13, 0.30, 0.47)]
    walls += [ball("White", (x + (0.02 if z == 0.30 else 0), -w / 2 - 0.002, z), 0.026, (1, 0.45, 1), 6) for x, z in dots]
    box_ = part("box", walls)
    lid = [chip("Tint", (0, 0, h + 0.05), (0.87, 0.87, 0.15), 0.035), chip("Gold", (0, 0, h + 0.05), (0.17, 0.90, 0.175), 0.02), chip("Gold", (0, 0, h + 0.05), (0.90, 0.17, 0.175), 0.02)]
    lid += bow("Gold", (0, -0.01, h + 0.17), 0.36, (0.12, 0, 0.12), True)
    top = part("lid", lid, (0, 0, h), box_)
    b = lambda t, r=0.0, wide=1.0, tall=1.0: K(t, (0, r, 0), (0, 0, 0), (wide, wide, tall))  # noqa: E731
    clip("open", {box_: [b(0), b(0.12, wide=1.10, tall=0.84), b(0.24, wide=0.93, tall=1.12), b(0.38, wide=1.05, tall=0.95), b(0.52), b(0.8)],
                  top: [K(0), K(0.12), K(0.20, (0, 0, 0), (0, 0, 0.12)), K(0.40, (-40, 60, 20), (0.50, 0.30, 0.95)), K(0.62, (0, 118, 10), (0.86, 0.34, -0.10)), K(0.70, (0, 108, 10), (0.88, 0.34, -0.06)), K(0.8, (0, 113, 10), (0.87, 0.34, -0.10))]})
    clip("wobble", {box_: [b(0), b(0.08, 5, 1.03, 0.96), b(0.20, -6, 0.98, 1.03), b(0.32, 5, 1.02, 0.97), b(0.44, -4, 0.99, 1.02), b(0.6)],
                    top: [K(0), K(0.10, (0, -4, 0), (0, 0, 0.05)), K(0.20, (0, 5, 0)), K(0.32, (3, -5, 0), (0, 0, 0.07)), K(0.45, (0, 4, 0), (0, 0, 0.01)), K(0.6)]})


@asset("dynamic")
def swag_sack():
    cloth = "#b8925f"
    prof = [(0.36, 0.0), (0.50, 0.06), (0.585, 0.26), (0.56, 0.50), (0.44, 0.70), (0.355, 0.80), (0.33, 0.855), (0.42, 0.93), (0.45, 0.97), (0.40, 0.985), (0.29, 0.90), (0, 0.88)]
    bag = lathe(cloth, prof, segs=26, sharp=70)
    seed = V((3.1, 7.7, 1.3))
    for v in bag.data.vertices:
        k = 1 + 0.16 * noise.noise(V((v.co.x * 2.2, v.co.y * 2.2, v.co.z * 2.6)) + seed)
        if v.co.z > 0.72:
            k += 0.045 * math.cos(9 * math.atan2(v.co.y, v.co.x))
        v.co.x, v.co.y = v.co.x * k, v.co.y * k
        v.co.z *= 1 + (0.05 * math.sin(5 * math.atan2(v.co.y, v.co.x)) if v.co.z > 0.9 else 0)
    dab(bag, lambda c, i: "WoodDark" if i // 26 >= 10 else None)
    out = [bag, tube("Red", [(0.385 * math.cos(a), 0.385 * math.sin(a), 0.80 + 0.012 * math.sin(3 * a)) for a in (TAU * i / 20 for i in range(20))], 0.04, True, 6)]
    out += bow("Red", (0.10, -0.40, 0.80), 0.17, (0, 0, 0.1), True, 6)
    c, r = (0, 0, 0.33), 0.565
    for x, z, m, t in ((-0.43, -0.13, "Blue", 0.15), (0.47, 0.20, "Green", -0.2)):
        sq = 0.15
        bits = [chip(m, (0, 0, 0), (sq * 2, 0.07, sq * 1.8), 0.015)]
        for k in (-0.6, 0.0, 0.6):
            bits += [tube("Cream", [(sq * k, -0.045, s * sq * 0.72), (sq * k, -0.045, s * sq * 1.08)], 0.016, segs=5) for s in (-1, 1)]
            bits += [tube("Cream", [(s * sq * 0.82, -0.045, sq * k * 0.85), (s * sq * 1.18, -0.045, sq * k * 0.85)], 0.016, segs=5) for s in (-1, 1)]
        drape(move(bits, rot=(0, t, 0)), bag, c, r, x, z)
        out += bits
    letters = text("WoodDark", "SWAG", (0, -0.02, 0), 0.27, 0.07)
    out += drape([letters], bag, c, r, 0.0, 0.03)
    out += move(parcel((0, 0, 0), (0.36, 0.34, 0.34), "CandyRed", "Gold", 0, 0.17), (-0.15, -0.03, 0.80), (0.12, -0.25, 0.3))
    out += move(parcel((0, 0, 0), (0.28, 0.28, 0.28), "GumBlue", "White", 0, 0), (0.17, -0.10, 0.80), (0.1, 0.3, -0.4))
    out += [move(candy(cane(0.66, 0.11), 0.05), (0.10, 0.14, 0.64), (0, 0.18, -0.4))[0], ball("GumPurple", (0.05, 0.20, 0.93), 0.14, segs=12)]
    part("swag_sack", out)


@asset("dynamic")
def snowball():
    o = ico("Snow", (0, 0, 0.337), 0.345, 3, rough=0.16)
    part("snowball", [o], (0, 0, 0.35))


@asset("dynamic")
def cracker():
    segs, z = 20, 0.40
    halves = []
    for s, name in ((-1, "half_l"), (1, "half_r")):
        rough = 0.36 if s < 0 else 0.345
        prof = [(rough, -0.05)] + [(r_, x) for r_, x in cracker_profile(1.2, 0.36, 0.40)[1:]]
        prof.insert(1, (rough, 0.16))
        prof.insert(2, (0.375, 0.17))
        prof.insert(3, (0.375, 0.30))
        prof.insert(4, (0.36, 0.31))
        o = knit("CandyRed", prof, segs, 0.018)
        bands(o, segs, ["Green", "Gold", "Gold", "Gold", None, None, "Gold", "Gold", "White", "White", "Green", "Green"])
        for v in o.data.vertices:  # the torn, zigzag edge
            if v.co.z < -0.04 and math.hypot(v.co.x, v.co.y) > 0.1:
                v.co.z = -0.075 + 0.065 * (1 if round(math.atan2(v.co.y, v.co.x) / (TAU / segs)) % 2 else -1)
        dab(o, lambda c, i, n=len(prof): "GlowWarm" if i == segs * (n - 1) else None)
        bits = move([o], (0, 0, z), (0, s * math.pi / 2, 0))
        bits += [flat_star("White", (s * 0.43, -0.365, z), 0.12, 0.05)]
        halves.append(part(name, bits, (0, 0, z)))
    l, r = halves
    pop = [flat_star("GlowYellow", (0, 0, z), 0.10, 0.03, (0, a, 0)) for a in (0, 0.63)]
    for i in range(12):
        d = V((math.sin(i * 2.4) * 0.8, math.cos(i * 1.7) * 0.6, math.sin(i * 1.1 + 0.5) + 0.35)).normalized()
        pop.append(box(("GumBlue", "GumYellow", "GumGreen", "CandyPink", "GlowWhite")[i % 5], V((0, 0, z)) + d * (0.10 + 0.05 * (i % 3)), (0.035, 0.012, 0.025), 0, (i, i * 2, i * 3)))
    pop = part("pop", pop, (0, 0, z), l)

    def strain(s):
        keys = [K(0), K(0.10, loc=(s * 0.03, 0, 0), scale=(1.05, 0.97, 0.97))]
        for i in range(12):
            k, q = 1 if i % 2 else -1, i / 11
            keys.append(K(0.18 + 0.05 * i, (0, s * (2 + 5 * q) + 1.5 * k, 2 * k), (s * (0.02 + 0.03 * q), 0, 0.012 * k), (1.06 + 0.07 * q, 0.96 - 0.05 * q, 0.96 - 0.05 * q)))
        return keys + [K(0.79, (0, s * 8, 0), (s * 0.05, 0, 0), (1.14, 0.90, 0.90)), K(0.86, (0, s * -28, 0), (s * 0.48, 0, 0.24), (0.92, 1.06, 1.06)), K(1.0, (0, s * -14, 0), (s * 0.72, 0, 0.08)), K(1.1, (0, s * -20, 0), (s * 0.78, 0, 0.12)), K(1.2, (0, s * -17, 0), (s * 0.80, 0, 0.10))]
    clip("pull", {l: strain(-1), r: strain(1), pop: [K(0), K(0.79), K(0.90, (0, 40, 0), (0.48, 0, 0.10), 7.0), K(1.05, (0, 70, 0), (0.75, 0, 0.35), 5.0), K(1.17, (0, 90, 0), (0.8, 0, 0.2), 0.02), K(1.2, (0, 90, 0), (0.8, 0, 0.2), 0.02)]})


@asset("dynamic")
def mug():
    segs = 28
    prof = [(0.26, 0), (0.33, 0.025), (0.365, 0.09), (0.375, 0.17), (0.378, 0.25), (0.378, 0.33), (0.375, 0.41), (0.37, 0.50), (0.375, 0.56), (0.35, 0.585), (0.325, 0.56), (0.315, 0.50), (0, 0.50)]
    cup = lathe("Red", prof, segs=segs)
    dab(cup, lambda c, i: "White" if (i // segs == 3 and i % 2) or (i // segs == 4 and i % 2 == 0) else ("Choc" if i // segs == 11 else ("White" if i // segs in (2, 5) and i % 4 == 1 else None)))
    out = [cup, torus("Red", (0.40, 0, 0.30), 0.165, 0.055, (math.pi / 2, 0, 0), 18, 8)]
    cream = [(0.24, 0.50), (0.27, 0.55), (0.23, 0.61), (0.17, 0.62), (0.19, 0.66), (0.155, 0.715), (0.10, 0.72), (0.11, 0.75), (0.07, 0.80), (0, 0.87)]
    out += [knit("Icing", cream, 16, 0.05, (-0.03, 0.03, 0))]
    out += [box(m, p, (0.13, 0.13, 0.11), 0.03, (0.35, 0.2, t)) for m, p, t in (("White", (-0.17, -0.18, 0.555), 0.4), ("Pink", (0.02, -0.24, 0.55), 1.1), ("White", (0.19, -0.14, 0.555), 0.2))]
    out += [move(candy(cane(0.68, 0.10), 0.040), (0.10, 0.10, 0.36), (0.0, 0.20, 0.2))[0]]
    out += [chip(m, (-0.03 + 0.17 * math.cos(a), 0.03 + 0.17 * math.sin(a), 0.635 + 0.02 * k), (0.045, 0.02, 0.02), 0.004, (0, 0.5, a * 2)) for k, (m, a) in enumerate((("GumBlue", 4.0), ("CandyRed", 5.0), ("GumGreen", 5.8), ("GumYellow", 3.2)))]
    part("mug", out)


@asset("dynamic")
def wheel():
    """The Wheel of Christmas. Wedge 0 is centred at 12 o'clock; the others follow clockwise as you look at it."""
    hub, y = V((0, 0, 2.72)), -0.10
    # platform and legs
    stand = [box("GreenDark", (0, 0.12, 0.16), (3.3, 1.35, 0.32), 0.06), box("Red", (0, 0.14, 0.38), (2.9, 1.05, 0.16), 0.05)]
    stand += [ball("Snow", (s * 1.5, -0.45, 0.02), 0.42, (1, 0.7, 0.55), 10) for s in (-1, 1)]
    for o in stand[-2:]:
        for v in o.data.vertices:
            v.co.z = max(0.0, v.co.z)
    for s in (-1, 1):
        a, b = V((s * 1.25, 0.34, 0.42)), V((s * 0.12, 0.34, 3.0))
        stand += [candy([a.lerp(b, i / 12) for i in range(13)], 0.13, segs=8, twist=0.62)]
    stand += [chip("Wood", (0, 0.40, 2.75), (0.30, 0.16, 4.1), 0.04), cyl("Gold", (0, 0.20, hub.z), 0.24, 0.35, 12, 0, (math.pi / 2, 0, 0))]
    stand += [chip("Wood", (0, -0.02, 4.835), (0.34, 0.90, 0.16), 0.04), star("Gold", (0, -0.52, 4.835), 0.175, 0.09, 0.09)]
    stand += [sign("Gold", "WHEEL OF CHRISTMAS", (0, -0.575, 0.165), 0.265, 0.06)]
    stand += garland([(-1.45, -0.42, 0.50), (0, -0.42, 0.50), (1.45, -0.42, 0.50)], 0.055, 0.03, True)
    root = part("stand", stand)
    # the wheel, modelled facing up and then stood on its edge
    segs, group = 48, 6
    face = lathe("Gold", [(0.0, 0.10), (0.30, 0.10), (1.68, 0.10), (1.70, -0.06), (0, -0.06)], segs=segs)

    def wedge(c, i):  # after standing up, x stays x and y becomes z
        if c.z < 0.09:
            return "Wood"
        clock = math.degrees(math.atan2(c.x, c.y)) % 360
        return WEDGES[int((clock + 22.5) // 45) % 8]
    dab(face, wedge)
    parts = [face]
    rim = lathe("Gold", [(1.66, -0.08), (2.0, -0.08), (2.0, 0.12), (1.95, 0.17), (1.71, 0.17), (1.66, 0.12)], segs=segs)
    dab(rim, lambda c, i: "White" if i // segs == 3 else None)
    bm = bmesh.new()
    bm.from_mesh(rim.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if len(f.verts) > 6], context="FACES")
    bm.to_mesh(rim.data)
    bm.free()
    parts.append(rim)
    for k in range(8):
        a = TAU * (k + 0.5) / 8
        d = V((math.sin(a), math.cos(a), 0))
        parts.append(chip("White", d * 1.0 + V((0, 0, 0.11)), (0.055, 1.42, 0.07), 0.015, (0, 0, -a)))
    for k in range(24):
        a = TAU * k / 24
        parts.append(lathe("GlowWhite" if k % 2 else "GlowRed", [(0.075, 0.16), (0.07, 0.20), (0.045, 0.24), (0, 0.255)], (1.83 * math.sin(a), 1.83 * math.cos(a), 0), 7, sharp=80))
    parts += [lathe("Red", [(0.42, 0.08), (0.42, 0.15), (0.36, 0.19), (0, 0.19)], segs=24), move(star("Gold", (0, 0, 0), 0.31, 0.16, 0.12), (0, 0, 0.22), (-math.pi / 2, 0, 0))[0]]
    move(parts, hub + V((0, y, 0)), (math.pi / 2, 0, 0))
    part("wheel", parts, hub + V((0, y, 0)), root)
    shape = [(-0.17, 0.10), (-0.17, 0.0), (0, -0.40), (0.17, 0.0), (0.17, 0.10)]
    arrow = [slab("White", [(x * 1.42, z * 1.22 - 0.02) for x, z in shape], 0.07, (0, -0.425, 4.65), bevel=0.02), slab("CandyRed", shape, 0.09, (0, -0.47, 4.65), bevel=0.025)]
    part("pointer", arrow, (0, -0.45, 4.74), root)


@asset("dynamic")
def die():
    n, h, r = 5, 0.488, 0.205
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=n, use_grid_fill=True)
    for v in bm.verts:
        p = V([math.copysign(min(h, abs(k) ** 0.8 * 0.5 ** 0.2 * h * 2), k) for k in v.co])
        core = V([max(-h + r, min(h - r, k)) for k in p])
        v.co = core + (p - core).normalized() * r if (p - core).length > 1e-6 else p
    out = [from_bmesh(bm, "White", (0, 0, 0.5), sharp=80)]
    q = 0.215
    spots = {1: [(0, 0)], 2: [(-q, q), (q, -q)], 3: [(-q, q), (0, 0), (q, -q)], 4: [(-q, q), (q, q), (-q, -q), (q, -q)],
             5: [(-q, q), (q, q), (0, 0), (-q, -q), (q, -q)], 6: [(-q, q), (q, q), (-q, 0), (q, 0), (-q, -q), (q, -q)]}
    turns = {1: (0, 0, 0), 6: (0, 0, math.pi), 2: (0, 0, -math.pi / 2), 5: (0, 0, math.pi / 2), 3: (-math.pi / 2, 0, 0), 4: (math.pi / 2, 0, 0)}
    for number, pips in spots.items():
        size = 0.13 if number == 1 else 0.088
        bits = [lathe("CandyRed", [(size, -0.03), (size, 0.003), (size * 0.8, 0.010), (0, 0.012)], (x, -h, z), 12, (math.pi / 2, 0, 0)) for x, z in pips]
        out += move(bits, (0, 0, 0.5), turns[number])
    part("die", out, (0, 0, 0.5))


@asset("dynamic")
def toboggan():
    path = [(1.06, 0.318), (0.60, 0.318), (0.10, 0.318), (-0.40, 0.318), (-0.66, 0.335), (-0.86, 0.41), (-1.0, 0.55), (-1.045, 0.73), (-0.98, 0.89), (-0.84, 0.965), (-0.71, 0.92)]
    out = [strap("WoodLight" if i % 2 else "#c58b50", [(x, y, z) for y, z in path], 0.222, 0.064, segs=6) for i, x in enumerate((-0.47, -0.235, 0, 0.235, 0.47))]
    out += [chip("Wood", (0, y, 0.265), (1.16, 0.13, 0.07), 0.02) for y in (-0.36, 0.25, 0.86)] + [tube("Wood", [(-0.60, -0.80, 0.90), (0.60, -0.80, 0.90)], 0.055, segs=8)]
    run = [(1.10, 0.10), (0.95, 0.055), (0.3, 0.055), (-0.45, 0.055), (-0.78, 0.13), (-0.98, 0.32), (-1.06, 0.55), (-1.0, 0.78), (-0.84, 0.90)]
    for s in (-1, 1):
        out += [tube("Tint", [(s * 0.595, y, z) for y, z in run], 0.054, segs=8)] + [tube("Tint", [(s * 0.595, y, 0.06), (s * 0.56, y, 0.27)], 0.042, segs=7) for y in (-0.36, 0.25, 0.86)]
    rope = [(-0.56, -0.86, 0.96), (-0.50, -0.62, 0.72), (-0.30, -0.44, 0.50), (0, -0.36, 0.42), (0.30, -0.44, 0.50), (0.50, -0.62, 0.72), (0.56, -0.86, 0.96)]
    out += [tube("White", rope, 0.03, segs=6)] + [ball("Gold", (s * 0.60, -0.80, 0.90), 0.082, segs=10) for s in (-1, 1)] + [ball("Gold", (0, -1.09, 0.62), 0.085, segs=10)]
    out += bow("Red", (0, -1.09, 0.76), 0.24, (0.1, 0, 0), True, 6)
    part("toboggan", out)


@asset("dynamic")
def camera():
    mount = V((0, 0.05, 1.38))
    legs = []
    for a in (-0.62, 0.62, math.pi):
        foot = V((0.66 * math.sin(a), 0.05 - 0.62 * math.cos(a), 0.03))
        knee = mount.lerp(foot, 0.55)
        legs += [tube("Wood", [mount + (foot - mount) * 0.03, knee], 0.062, segs=8), tube("WoodLight", [knee, foot], 0.045, segs=8), ball("Brass", knee, 0.078, segs=8), ball("Brass", foot + V((0, 0, 0.03)), 0.06, segs=8)]
    root = part("tripod", legs + [cyl("Brass", mount + V((0, 0, 0.02)), 0.17, 0.12, 14, 0.02)])
    body = [box("Wood", (0, 0.36, 1.86), (0.86, 0.30, 0.76), 0.045), box("WoodDark", (0, 0.04, 1.49), (0.50, 0.95, 0.09), 0.025), box("Wood", (0, -0.36, 1.83), (0.60, 0.10, 0.62), 0.03)]
    folds = [((0.50 - 0.013 * i) * (1.0 if i % 2 else 0.86), 0.075 * i) for i in range(9)]
    body += [move(lathe("RedDark", folds, segs=4, sharp=20), (0, 0.24, 1.84), (math.pi / 2, 0, 0))[0]]
    body[-1].data.transform(Matrix.Translation((0, 0.24, 1.84)) @ Matrix.Rotation(math.pi / 4, 4, "Y") @ Matrix.Translation((0, -0.24, -1.84)))
    body += [lathe("Brass", [(0.21, 0), (0.21, 0.05), (0.165, 0.06), (0.165, 0.20), (0.195, 0.22), (0.195, 0.27), (0.155, 0.27), (0.145, 0.21)], (0, -0.40, 1.84), 20, (math.pi / 2, 0, 0)),
             ball("IceDeep", (0, -0.61, 1.84), 0.15, (1, 0.35, 1), 14), ico("White", (-0.05, -0.655, 1.895), 0.028, 1)]
    body += [box("Liquorice", (0, 0.50, 2.0), (0.94, 0.24, 0.62), 0.09), strap("Liquorice", [(0, 0.16, 2.27), (0, 0.36, 2.30), (0, 0.60, 2.22), (0, 0.68, 1.9), (0, 0.72, 1.55)], 0.98, 0.08, widths=[0.9, 1, 1, 1.02, 1.08])]
    body += [ball("Brass", (s * 0.44, 0.24, z), 0.035, segs=8) for s in (-1, 1) for z in (1.58, 2.12)] + holly((0.27, -0.42, 2.12), 0.17, (0, 0, 0), (170, 20))
    body += [tube("Brass", [(0.42, 0.30, 1.70), (0.62, 0.22, 1.72), (0.66, 0.18, 2.10)], 0.032, segs=7), box("Brass", (0.66, 0.16, 2.13), (0.46, 0.20, 0.06), 0.02),
             ball("GlowWhite", (0.66, 0.15, 2.165), 0.10, (1.7, 0.7, 0.38), 10)]
    head = part("camera", body, (0, 0.05, 1.44), root)
    flash = [prism("GlowWhite", star_outline(0.05, 0.022, 9), 0.012, (0.66, 0.15, 2.155), bevel=0), prism("GlowYellow", star_outline(0.036, 0.018, 9), 0.02, (0.66, 0.15, 2.155), (0, 0.3, 0), bevel=0)]
    flash = part("flash", flash, (0.66, 0.15, 2.155), head)
    clip("flash", {head: [K(0), K(0.14, (2, 0, 0), scale=(1.03, 1.03, 0.95)), K(0.29, (1, 0, 0), scale=(1.02, 1.0, 0.97)), K(0.34, (-9, 3, 0), (0, 0.05, 0.04), (0.97, 1.05, 1.06)), K(0.46, (4, -2, 0), (0, 0, 0)), K(0.60, (-2, 1, 0)), K(0.8)],
                   root: [K(0), K(0.29), K(0.35, scale=(1.03, 1.03, 0.96)), K(0.5, scale=(0.99, 0.99, 1.01)), K(0.8)],
                   flash: [K(0), K(0.26), K(0.30, (0, 10, 0), (0, -0.06, 0.12), 15), K(0.38, (0, 30, 0), (0, -0.06, 0.16), 12), K(0.55, (0, 60, 0), (0, 0, 0), 1), K(0.8)]})


@asset("dynamic")
def trophy():
    cup = lathe("Gold", [(0.20, 0.26), (0.22, 0.30), (0.12, 0.36), (0.075, 0.46), (0.11, 0.53), (0.075, 0.58), (0.15, 0.66), (0.33, 0.78), (0.42, 0.98), (0.445, 1.20), (0.475, 1.24), (0.455, 1.275), (0.40, 1.25), (0.36, 1.05), (0, 0.95)], segs=28)
    out = [cup, box("RedDark", (0, 0, 0.09), (0.66, 0.58, 0.18), 0.045), box("Red", (0, 0, 0.215), (0.50, 0.44, 0.12), 0.035), box("Gold", (0, -0.285, 0.095), (0.36, 0.04, 0.11), 0.015)]
    for s in (-1, 1):
        out += [tube("Gold", [(s * 0.40, 0, 1.13), (s * 0.58, 0, 1.19), (s * 0.69, 0, 1.06), (s * 0.63, 0, 0.88), (s * 0.45, 0, 0.78), (s * 0.30, 0, 0.76)], [0.045, 0.05, 0.05, 0.047, 0.043, 0.04], segs=8)]
    out += [star("Gold", (0, 0, 1.46), 0.26, 0.13, 0.13, rot=(0, 0.10, 0)), star("White", (0, -0.425, 1.05), 0.19, 0.095, 0.10, rot=(0.12, 0, 0))]
    out += [ball("Snow", (0, 0, 1.17), 0.40, (1, 1, 0.32), 16)] + [ico(m, p, 0.10, 2) for m, p in (("CandyRed", (-0.24, -0.16, 1.27)), ("GumBlue", (0.25, -0.12, 1.27)), ("GumGreen", (0.10, -0.27, 1.26)))]
    out += bow("Red", (0, -0.13, 0.545), 0.27, (0, 0, 0), True) + holly((0, -0.23, 0.36), 0.20, (0, 0, 0), (195, -15))
    part("trophy", out)


@asset("dynamic")
def rocket():
    r = 0.19
    out = [tube("WoodLight", [(0, 0.20, 0), (0, 0.20, 0.80)], 0.035, segs=7), swirl([(r * 0.9, 0.34), (r, 0.37), (r, 0.60), (r, 0.80), (r, 1.0)], ("CandyRed", "White"), 16, 4, 4.2, sharp=60)]
    out += [lathe("Blue", [(r * 1.18, 0.98), (r * 1.22, 1.02), (r * 0.95, 1.14), (r * 0.5, 1.28), (0, 1.36)], segs=18), torus("Gold", (0, 0, 0.99), r * 1.12, 0.032, segs=18, ring=6), torus("Gold", (0, 0, 0.37), r * 1.06, 0.032, segs=18, ring=6),
            lathe("Iron", [(0.09, 0.24), (0.13, 0.35), (0, 0.35)], segs=12)]
    fin = [(0.0, 0.42), (0.0, 0.20), (0.20, 0.06), (0.24, 0.14), (0.20, 0.34)]
    out += [move(slab("Blue", fin, 0.06, bevel=0.015), (r * 0.9 * math.cos(a), r * 0.9 * math.sin(a), 0.16), (0, 0, a))[0] for a in (-0.35, -TAU / 4, math.pi + 0.35)]
    out += [flat_star("Gold", (0, -r - 0.012, 0.72), 0.13, 0.05), ico("Gold", (0, 0, 1.36), 0.05, 2)]
    out += [tube("Cream", [(0.0, 0, 0.26), (0.05, -0.05, 0.17), (0.02, -0.12, 0.12)], 0.022, segs=5), ico("GlowYellow", (0.02, -0.14, 0.11), 0.045, 1)]
    part("rocket", out)


if __name__ == "__main__":
    import festive_lib
    festive_lib.pose_at = pose_at  # clips here run at 60 fps
    main()
