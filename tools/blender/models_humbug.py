"""Baron Humbug and the yeti, the game's two big comic characters. See festive_lib.main() for the command line.

Both are puppets. A clip gives hand and foot targets and a few face controls over time, and `Limb` bends the arms and
legs to reach them, so feet stay planted while the bodies bounce. The empty node `hold` marks where a held prop goes.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from festive_lib import *  # noqa: E402,F403

FPS = 30


# ---------------------------------------------------------------- modelling helpers
def recolour(o, pick):
    """Repaint face by face: pick(face) returns a palette name. Colours change crisply along mesh edges."""
    me = o.data
    names = [pick(p) for p in me.polygons]
    kinds = list(dict.fromkeys(kind_of(n) for n in names))
    me.materials.clear()
    for k in kinds:
        me.materials.append(material(k))
    col = np.ones((len(me.loops), 4), dtype=np.float32)
    for p, n in zip(me.polygons, names):
        col[p.loop_start:p.loop_start + p.loop_total, :3] = rgb(n)
        p.material_index = kinds.index(kind_of(n))
    me.color_attributes["Col"].data.foreach_set("color", col.ravel())
    return o


def sausage(m, points, r, segs=8):
    """A tube with rounded ends, for limbs, fingers and lips."""
    p = [Vector(q) for q in points]
    radii = list(r) if isinstance(r, (list, tuple)) else [r] * len(p)
    a, b = (p[0] - p[1]).normalized(), (p[-1] - p[-2]).normalized()
    p = [p[0] + a * radii[0] * 0.92, p[0] + a * radii[0] * 0.55] + p + [p[-1] + b * radii[-1] * 0.55, p[-1] + b * radii[-1] * 0.92]
    return tube(m, p, [radii[0] * 0.35, radii[0] * 0.84] + radii + [radii[-1] * 0.84, radii[-1] * 0.35], segs=segs)


def peg(m, loc, size, bevel=0.02, rot=(0, 0, 0), taper=1.0):
    """A cheap softened block (teeth, heels): 44 triangles."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        k = taper if v.co.z > 0 else 1.0
        v.co = Vector((v.co.x * size[0] * k, v.co.y * size[1] * k, v.co.z * size[2]))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect="EDGES")
    return from_bmesh(bm, m, loc, rot, sharp=60)


def eyeball(c, r, segs=14):
    """The front of a ball. The back would be buried in the head."""
    o = ball("White", c, r, segs=segs)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().y > c[1] + r * 0.35], context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    return o


def dome(m, c, r, angle, up=0.0, side=0.0, segs=14, rings=3):
    """A round patch lying on a ball (irises, pupils), looking to -Y and then turned up and sideways in degrees."""
    prof = [(r * math.sin(a), r * math.cos(a)) for a in (math.radians(angle) * (1 - i / rings) for i in range(rings + 1))]
    return move(lathe(m, prof, segs=segs, sharp=80), c, (math.pi / 2 - math.radians(up), 0, math.radians(side)))[0]


def lid_shell(m, c, r, tilt, segs=16, rings=4):
    """Half a hollow ball over an eye. Tilt 0 cuts the eye in half; positive tilt closes it."""
    prof = [(r * 0.90, 0.0)] + [(r * math.cos(a), r * math.sin(a)) for a in (math.pi / 2 * i / rings for i in range(rings + 1))]
    return move(lathe(m, prof, segs=segs, sharp=50), c, (math.radians(tilt), 0, 0))[0]


def tufts(m, items, curl=0.22, sides=4, rings=((0.0, 0.8), (0.5, 1.0)), root_shade=0.62, vary=0.06):
    """Shaggy locks in one mesh. items = [(root, direction, outward, length, width), ...]"""
    bm = bmesh.new()
    for p, d, n, length, width in items:
        d = d.normalized()
        n = (n - d * n.dot(d)).normalized()
        s = d.cross(n)
        loops = []
        for t, w in rings:
            c = p + d * length * t + n * curl * length * t * t
            loops.append([bm.verts.new(c + s * math.cos(TAU * k / sides) * width * w + n * math.sin(TAU * k / sides) * width * w * 0.62) for k in range(sides)])
        tip = bm.verts.new(p + d * length + n * curl * length * 1.25)
        bm.faces.new(list(reversed(loops[0])))
        for a, b in zip(loops, loops[1:]):
            for k in range(sides):
                bm.faces.new((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]))
        for k in range(sides):
            bm.faces.new((loops[-1][k], loops[-1][(k + 1) % sides], tip))
    o = from_bmesh(bm, m, sharp=179)
    # Darker roots and a slightly different white for every lock, so the clumps read from far away.
    me = o.data
    per = sides * len(rings) + 1
    base = np.array(rgb(m), dtype=np.float32)
    shade = [rng.uniform(1 - vary * 1.6, 1 + vary * 0.6) for _ in items]
    col = np.ones((len(me.loops), 4), dtype=np.float32)
    for v in range(len(me.loops)):
        i, k = divmod(me.loops[v].vertex_index, per)
        t = 1.0 if k == per - 1 else rings[k // sides][0]
        col[v, :3] = base * shade[i] * (root_shade + (1 - root_shade) * min(1.0, t * 1.7))
    me.color_attributes["Col"].data.foreach_set("color", col.ravel())
    return o


def shag(centre, radii, rows, length, width, keep=None, gap=1.35):
    """Rows of locks hanging down an ellipsoid like roof tiles. rows = latitudes in degrees, lowest first."""
    c, r = Vector(centre), Vector(radii)
    out = []
    for i, lat in enumerate(rows):
        z, k = math.sin(math.radians(lat)), math.cos(math.radians(lat))
        count = max(5, round(TAU * k * (r.x + r.y) / 2 / (width * gap)))
        for j in range(count):
            a = TAU * (j + (i % 2) / 2 + rng.uniform(-0.2, 0.2)) / count
            q = Vector((k * math.cos(a), k * math.sin(a), z))
            n = Vector((q.x / r.x, q.y / r.y, q.z / r.z)).normalized()
            p = c + Vector((q.x * r.x, q.y * r.y, q.z * r.z))
            if keep and not keep(p):
                continue
            down = Vector((0, 0, -1)) + n * n.z
            side = down.cross(n)
            d = down.normalized() + side.normalized() * rng.uniform(-0.22, 0.22) + n * 0.16
            out.append((p - n * width * 0.35, d, n, length * rng.uniform(0.85, 1.2), width * rng.uniform(0.9, 1.15)))
    return out


def shag_limb(a, b, ra, rb, rows, count, length, width):
    """Rows of locks round a limb, pointing from a to b."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    u = d.orthogonal().normalized()
    w = d.cross(u)
    out = []
    for i, t in enumerate(rows):
        c, r = a.lerp(b, t), ra + (rb - ra) * t
        for j in range(count):
            q = TAU * (j + (i % 2) / 2 + rng.uniform(-0.15, 0.15)) / count
            n = u * math.cos(q) + w * math.sin(q)
            out.append((c + n * (r - width * 0.35), d + n * 0.18 + Vector((0, 0, -0.25)), n, length * rng.uniform(0.85, 1.2), width * rng.uniform(0.9, 1.15)))
    return out


# ---------------------------------------------------------------- the puppet rig
EASE = {
    "io": lambda t: t * t * (3 - 2 * t),                                    # slow out, slow in
    "in": lambda t: t ** 2.4,                                               # speeds up into the key
    "out": lambda t: 1 - (1 - t) ** 2.4,                                    # arrives gently
    "over": lambda t: 1 + 3 * (t - 1) ** 3 + 2 * (t - 1) ** 2,              # shoots 13 % past, then settles
    "lin": lambda t: t,
}


def blend(a, b, k):
    return a + (b - a) * k if isinstance(a, (int, float)) else tuple(x + (y - x) * k for x, y in zip(a, b))


def at(track, t):
    """A track is a constant, a function of time, or keys [(seconds, value, ease into this key), ...]."""
    if callable(track):
        return track(t)
    if not isinstance(track, list):
        return track
    if t <= track[0][0]:
        return track[0][1]
    for a, b in zip(track, track[1:]):
        if t <= b[0]:
            return blend(a[1], b[1], EASE[b[2] if len(b) > 2 else "io"]((t - a[0]) / (b[0] - a[0])))
    return track[-1][1]


def turn(deg):
    return Euler([math.radians(a) for a in deg]).to_matrix()


def frame(d, p):
    """Axes from a direction and a second direction roughly across it."""
    d = Vector(d).normalized()
    s = d.cross(Vector(p)).normalized()
    return Matrix((d, s, d.cross(s))).transposed()


class Limb:
    """A two-bone arm or leg in its rest pose."""

    def __init__(self, root, joint, end):
        self.root, self.joint, self.end = Vector(root), Vector(joint), Vector(end)
        self.a, self.b = self.joint - self.root, self.end - self.joint
        d = (self.end - self.root).normalized()
        self.pole = (self.a - d * self.a.dot(d)).normalized()

    def reach(self, target, pole):
        """Turns for the upper and lower bone that put the end on target, bending towards pole."""
        a, b = self.a.length, self.b.length
        d = Vector(target) - self.root
        dist = min(max(d.length, abs(a - b) + 0.02), (a + b) * 0.998)
        d.normalize()
        p = Vector(pole) - d * Vector(pole).dot(d)
        p = p.normalized() if p.length > 1e-4 else self.pole
        x = (a * a - b * b + dist * dist) / (2 * dist)
        joint = d * x + p * math.sqrt(max(a * a - x * x, 0.0))
        return frame(joint, p) @ frame(self.a, self.pole).transposed(), frame(d * dist - joint, p) @ frame(self.b, self.pole).transposed(), self.root + d * dist


def flip(v):
    """The same control for the other side of the body."""
    return v if isinstance(v, (int, float)) else (-v[0],) + tuple(v[1:])


def perform(clip, seconds, parts, rig, rest, tracks):
    """Sample one clip at 30 fps. `tracks` moves some controls away from `rest`; "hands" drives hand_l and its mirror image
    hand_r, and so on for every control that has two sides. Returns what `bake` needs."""
    full = {}
    for name, tr in tracks.items():
        if name in rest:
            full[name] = tr
        else:
            stem = name[:-1]
            assert stem + "_l" in rest, f"{clip}: no control called {name}"
            full.setdefault(stem + "_l", tr)
            full.setdefault(stem + "_r", lambda t, tr=tr: flip(at(tr, t)))
    n = round(seconds * FPS)
    samples = {k: [] for k in parts}
    for f in range(n + 1):
        moved = rig({k: at(full.get(k, v), f / FPS) for k, v in rest.items()})
        for k in parts:
            loc, rot, scale = moved.get(k, ((0, 0, 0), STILL, ONE))
            q = rot.to_quaternion()
            if samples[k] and Vector(q).dot(Vector(samples[k][-1][3:7])) < 0:
                q.negate()
            samples[k].append([*(parts[k].location + Vector(loc)), *q, *scale])
    return clip, {k: np.array(v, dtype=np.float32) for k, v in samples.items()}


def bake(parts, clips):
    """Turn sampled clips into NLA tracks. Every clip keys everything that any clip moves, so a clip that is cut short
    can't leave an arm in the air. The exporter drops channels that never change, so those get an invisible nudge."""
    bpy.context.scene.render.fps = FPS
    groups = (("location", slice(0, 3)), ("rotation_quaternion", slice(3, 7)), ("scale", slice(7, 10)))
    for k, o in parts.items():
        o.rotation_mode = "QUATERNION"
        used = [(path, cols) for path, cols in groups if any(np.ptp(c[k][:, cols], axis=0).max() > 1e-4 for _, c in clips)]
        for clip, samples in clips:
            data = samples[k].copy()
            act = bpy.data.actions.new(f"{clip}_{k}")
            slot = act.slots.new(id_type="OBJECT", name=o.name)
            bag = act.layers.new("Layer").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)
            for path, cols in used:
                if np.ptp(data[:, cols], axis=0).max() < 2e-4:
                    data[len(data) // 2, cols.stop - 1] += 4e-4
                for i in range(cols.stop - cols.start):
                    fc = bag.fcurves.new(path, index=i)
                    fc.keyframe_points.add(len(data))
                    co = np.empty(2 * len(data), dtype=np.float32)
                    co[0::2], co[1::2] = np.arange(len(data)), data[:, cols.start + i]
                    fc.keyframe_points.foreach_set("co", co)
                    fc.keyframe_points.foreach_set("interpolation", [1] * len(data))
                    fc.update()
            track = (o.animation_data or o.animation_data_create()).nla_tracks.new()
            track.name = clip
            track.strips.new(clip, 0, act).action_slot = slot
    bpy.context.scene.frame_set(0)


def holder(parent, at_):
    """An empty node that follows the hands. The game can hang a prop on it."""
    o = bpy.data.objects.new("hold", None)
    bpy.context.scene.collection.objects.link(o)
    o.location = Vector(at_) - Vector(parent["pivot"])
    o["pivot"] = tuple(at_)
    o.parent = parent
    return o


ONE = (1, 1, 1)
STILL = Matrix.Identity(3)


def sin(t, period, phase=0.0):
    return math.sin(TAU * (t / period + phase))


def bump(t, start, end):
    """0 to 1 to 0 between two moments."""
    return math.sin(math.pi * (t - start) / (end - start)) if start < t < end else 0.0


def arm_controls(limb, fingers, palm):
    """Rest values for the controls every arm has."""
    out = {}
    for side, k in (("l", 1), ("r", -1)):
        for name, v in (("hand", limb.end), ("elbow", limb.pole), ("point", fingers), ("palm", palm)):
            out[f"{name}_{side}"] = (k * v[0], v[1], v[2])
    return out


def pose_arms(c, out, limb, fingers, palm, back, grab):
    """Bend both arms to their hand targets. Returns where the middle of each palm ends up, in the body's own space."""
    spots = []
    for side, k in (("l", 1), ("r", -1)):
        m = Matrix.Diagonal((k, 1, 1))
        arm = limb if k == 1 else Limb(m @ limb.root, m @ limb.joint, m @ limb.end)
        target = Vector(c["hand_" + side])
        target = target.lerp(back @ target, c["grip"])
        q1, q2, end = arm.reach(target, c["elbow_" + side])
        q3 = frame(c["point_" + side], c["palm_" + side]) @ frame(m @ fingers, m @ palm).transposed()
        out["arm_" + side] = ((0, 0, 0), q1, ONE)
        out["fore_" + side] = ((0, 0, 0), q1.transposed() @ q2, ONE)
        out["hand_" + side] = ((0, 0, 0), q2.transposed() @ q3, ONE)
        spots.append(end + q3 @ (m @ (fingers * grab[0] + palm * grab[1])))
    return spots


def body_pose(c, hips):
    """The root's own pose, and the matrix that takes rest positions to posed ones."""
    r = turn((0, 0, c["spin"])) @ turn(c["rot"])
    s = c["sq"]
    size = (s ** -0.5, s ** -0.5, s)
    m = Matrix.Translation(hips + Vector(c["loc"])) @ r.to_4x4() @ Matrix.Diagonal((*size, 1)) @ Matrix.Translation(-hips)
    return (c["loc"], r, size), m, r


# ---------------------------------------------------------------- Baron Humbug
HIPS = Vector((0, 0, 1.08))
MID = 1.70                                 # height of the middle of the sweet
SWEET = (0.88, 0.60, 0.74)                 # half width, half depth, half height
ARM = Limb((0.74, -0.04, 1.36), (1.32, 0.04, 1.14), (0.86, -0.34, 1.10))
LEG = Limb((0.27, 0.02, 1.12), (0.35, -0.09, 0.64), (0.31, 0.0, 0.17))
FINGERS, PALM = Vector((-0.80, -0.28, -0.50)).normalized(), Vector((-0.45, 0.85, 0.1)).normalized()
SHUT = 0.10                                # how flat the mouth is while it is closed


def sweet_point(a, th):
    """The boiled sweet: a puffed-up box lying along x, twisted a little about its length."""
    sa, ca = math.sin(a), max(math.cos(a), 0.0)
    r = max(ca ** 0.60, 0.17)
    c, s = math.cos(th), math.sin(th)
    x = SWEET[0] * math.copysign(abs(sa) ** 0.74, sa)
    y = -SWEET[1] * r * math.copysign(abs(c) ** 0.82, c)
    z = SWEET[2] * r * math.copysign(abs(s) ** 0.82, s)
    k = math.radians(8) * sa
    return Vector((x, y * math.cos(k) - z * math.sin(k), MID + y * math.sin(k) + z * math.cos(k)))


def boiled_sweet(across=14, around=40, slant=0.95, phase=0.10):
    """The mesh lines follow the stripes, so every stripe edge is perfectly crisp."""
    bm = bmesh.new()
    rings = []
    for i in range(across + 1):
        a = math.pi * (i / across - 0.5)
        rings.append([bm.verts.new(sweet_point(a, TAU * (j / around) + slant * math.sin(a) + phase)) for j in range(around)])
    for x, y in zip(rings, rings[1:]):
        for j in range(around):
            bm.faces.new((x[j], x[(j + 1) % around], y[(j + 1) % around], y[j]))
    o = from_bmesh(bm, "HumbugPlum", sharp=80)
    return recolour(o, lambda p: "HumbugPlum" if (p.index % around) // 4 % 2 else "HumbugCream")


def wrapper_fan():
    """Crinkled cellophane: pinched at the sweet, then bursting out in pleats. It has an inside skin too."""
    n, bm = 24, bmesh.new()
    skin = [(0.76, 0.22, 0.0, 0.0), (0.89, 0.12, 0.10, 0.0), (0.98, 0.22, 0.25, 0.0), (1.14, 0.42, 0.28, 0.0), (1.34, 0.60, 0.24, 0.05),
            (1.31, 0.55, 0.24, 0.05), (1.12, 0.32, 0.28, 0.0), (0.99, 0.10, 0.10, 0.0)]
    wob = [rng.uniform(0.86, 1.12) for _ in range(n)]
    rings = []
    for x, r, pleat, zig in skin:
        ring = []
        for k in range(n):
            s = 1 if k % 2 else -1
            rr = r * (1 + pleat * 0.5 * s) * (1 + (wob[k] - 1) * min(1.0, max(0.0, (x - 0.9) * 3)))
            ring.append(bm.verts.new((x + zig * s * wob[k], rr * math.cos(TAU * k / n) * 0.62, MID + rr * math.sin(TAU * k / n))))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    bm.faces.new(rings[-1])
    o = from_bmesh(bm, "Wrapper", sharp=30)
    return recolour(o, lambda p: "GumPurple" if p.index % 2 and p.index < 5 * n else "Wrapper")


def glove():
    """The left glove: wrist at the origin, fingers down, palm towards -x, thumb to the front."""
    out = [ball("Wrapper", (0, 0, -0.16), 0.15, (0.68, 1.0, 1.05), 10)]
    for y, length, splay in ((-0.095, 0.15, -0.20), (0.0, 0.18, 0.0), (0.095, 0.15, 0.20)):
        out.append(sausage("Wrapper", [(0.0, y, -0.25), (-0.02, y + splay * length * 0.6, -0.25 - length * 0.55), (-0.075, y + splay * length, -0.25 - length)], [0.056, 0.058, 0.052], 6))
    out.append(sausage("Wrapper", [(-0.02, -0.10, -0.12), (-0.05, -0.19, -0.17), (-0.09, -0.23, -0.25)], [0.058, 0.055, 0.050], 6))
    out.append(lathe("HumbugCream", [(0.06, -0.06), (0.085, -0.05), (0.145, 0.10), (0.155, 0.115), (0.13, 0.12), (0.05, 0.02)], segs=10))
    return out


def boot():
    """The left boot, ankle at the origin, toe to -Y. The sole is 0.17 below."""
    out = [lathe("Liquorice", [(0.08, -0.06), (0.085, 0.04), (0.115, 0.12), (0.125, 0.145), (0.10, 0.155), (0.04, 0.13)], segs=10),
           sausage("Liquorice", [(0, 0.05, -0.075), (0, -0.08, -0.075), (0, -0.22, -0.095), (0, -0.36, -0.10), (0, -0.47, -0.05), (0, -0.52, 0.03)],
                   [0.088, 0.105, 0.085, 0.060, 0.038, 0.022], 8),
           peg("Liquorice", (0, 0.08, -0.125), (0.12, 0.11, 0.09), 0.015),
           *move(tube("Gold", [(-0.062, 0, -0.055), (0.062, 0, -0.055), (0.062, 0, 0.055), (-0.062, 0, 0.055)], 0.019, closed=True, segs=5), (0, -0.160, 0.030), (math.radians(-52), 0, 0))]
    return out


def striped_leg(a, b, r, bands, colours=("HumbugCream", "Wrapper"), segs=7):
    pts = [Vector(a).lerp(Vector(b), i / bands) for i in range(bands + 1)]
    return recolour(tube(colours[0], pts, r, segs=segs), lambda p: colours[min(p.index // segs, bands - 1) % 2])


def laces(front):
    """Half a moustache: three liquorice laces that sweep out from under the nose and end in curls."""
    out = []
    for (p0, c1, c2, p3), curl, turns, r, lift in (
            (((0.02, 1.72), (0.30, 1.52), (0.62, 1.48), (0.84, 1.74)), 0.155, 1.45, 0.052, 0.10),
            (((0.02, 1.68), (0.26, 1.47), (0.50, 1.39), (0.71, 1.52)), 0.100, 1.30, 0.046, 0.13),
            (((0.02, 1.65), (0.18, 1.46), (0.34, 1.36), (0.50, 1.40)), 0.068, 1.20, 0.040, 0.11)):
        pts = []
        for i in range(6):
            t = i / 5
            x, z = (sum(k * v[n] for k, v in zip(((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3), (p0, c1, c2, p3))) for n in (0, 1))
            pts.append((x, z))
        dx, dz = p3[0] - c2[0], p3[1] - c2[1]
        a0 = math.atan2(dz, dx) - math.pi / 2
        cx, cz = p3[0] - math.cos(a0) * curl, p3[1] - math.sin(a0) * curl
        for i in range(1, 12):
            t = i / 11
            a, q = a0 + TAU * turns * t, curl * (1 - 0.72 * t)
            pts.append((cx + math.cos(a) * q, cz + math.sin(a) * q))
        line = [(x, front(min(x, 0.55), max(z, 1.42)) - lift + max(0.0, x - 0.55) * 0.25, z) for x, z in pts]
        n = len(line)
        out.append(tube("Liquorice", line, [r * (1 - 0.55 * max(0.0, i / (n - 1) - 0.35) / 0.65) for i in range(n)], segs=5))
    return out


def brow_l():
    """An enormous bristly eyebrow."""
    spine = [Vector(p) for p in ((0.05, -0.78, 2.10), (0.20, -0.82, 2.19), (0.38, -0.80, 2.26), (0.56, -0.70, 2.25))]
    items = []
    for i in range(13):
        t = i / 12 * 2.999
        k = int(t)
        p = spine[k].lerp(spine[k + 1], t - k)
        out = Vector((0.25 + 0.75 * i / 12, -0.35 + 0.1 * (i % 3), 0.95 - 0.55 * i / 12))
        items.append((p + Vector((0, 0.02 * (i % 2), -0.02)), out, Vector((0, -1, 0.2)), rng.uniform(0.19, 0.29), rng.uniform(0.050, 0.064)))
    return [sausage("Liquorice", spine, [0.062, 0.088, 0.080, 0.050], 8), tufts("Liquorice", items, curl=0.10, sides=4, root_shade=1.0, vary=0.0)]


def cape():
    """Short and tattered: deep plum outside, cream lining inside, a ragged hem."""
    nu, nv = 16, 3
    bm = bmesh.new()
    rag = [rng.uniform(-0.05, 0.05) + (0.13 if i % 2 else -0.05) for i in range(nu + 1)]
    skins = []
    for skin in (0.0, 0.035):
        grid = []
        for j in range(nv + 1):
            v = j / nv
            row = []
            for i in range(nu + 1):
                a = math.radians(80) * (2 * i / nu - 1)
                k = 1 + 0.78 * v ** 1.15 + (0.06 * v if i % 2 else -0.06 * v) - skin
                row.append(bm.verts.new((0.78 * math.sin(a) * k, 0.10 + 0.58 * math.cos(a) * k + 0.05 * v, 1.62 - 1.22 * v + (rag[i] if j == nv else 0))))
            grid.append(row)
        skins.append(grid)
    outer, inner = skins
    faces = []
    for g in (outer, inner):
        for j in range(nv):
            for i in range(nu):
                q = (g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i])
                bm.faces.new(q)
    rim = [(0, i) for i in range(nu + 1)] + [(j, nu) for j in range(1, nv + 1)] + [(nv, i) for i in range(nu - 1, -1, -1)] + [(j, 0) for j in range(nv - 1, 0, -1)]
    for (j, i), (j2, i2) in zip(rim, rim[1:] + rim[:1]):
        bm.faces.new((outer[j][i], inner[j][i], inner[j2][i2], outer[j2][i2]))
    o = recolour(from_bmesh(bm, "HumbugPlum", sharp=80), lambda p: "HumbugCream" if nu * nv <= p.index < 2 * nu * nv else "HumbugPlum")
    return [o] + [ball("Gold", (s * 0.77, 0.18, 1.60), 0.065, segs=6) for s in (-1, 1)]


def coronet():
    """A baron's circlet with six silver balls, at a jaunty angle."""
    out = [lathe("Gold", [(0.265, 0.0), (0.31, 0.0), (0.312, 0.04), (0.285, 0.06), (0.285, 0.13), (0.315, 0.155), (0.29, 0.19), (0.25, 0.17)], segs=15),
           lathe("Red", [(0.255, 0.14), (0.20, 0.25), (0.0, 0.30)], segs=12, sharp=80)]
    out += [ball("Silver", (0.288 * math.cos(TAU * i / 6 + 0.52), 0.288 * math.sin(TAU * i / 6 + 0.52), 0.245), 0.078, segs=6) for i in range(6)]
    return out


HOLD = Vector((0, -0.62, 1.10))
HUMBUG_REST = {
    "loc": (0, 0, 0), "rot": (0, 0, 0), "spin": 0.0, "sq": 1.0,             # body: offset, lean, turn with the feet, squash
    **arm_controls(ARM, FINGERS, PALM), "grip": 0.0, "hold": 0.0,          # grip 1: hands stay put in the world. hold -1/1: left/right palm
    "foot_l": (0, 0, 0), "foot_r": (0, 0, 0), "toe_l": 0.0, "toe_r": 0.0, "knee_l": (0.25, -1, 0), "knee_r": (-0.25, -1, 0),
    "brow_l": 0.0, "brow_r": 0.0, "frown_l": 0.0, "frown_r": 0.0, "lid_l": 0.0, "lid_r": 0.0, "slant_l": 0.0, "slant_r": 0.0,
    "look": (0, 0), "mouth": 0.0, "wide": 1.0, "tash": (0, 0, 1.0), "crown": (0, 0, 0), "crown_rot": (0, 0, 0),
    "cape": 0.0, "cape_side": 0.0, "ear_l": 0.0, "ear_r": 0.0, "fan": 1.0,
}


def humbug_rig(c):
    root, m, r = body_pose(c, HIPS)
    back = m.inverted()
    out = {"body": root}
    left, right = pose_arms(c, out, ARM, FINGERS, PALM, back, (0.20, 0.10))
    mid = (left + right) / 2
    out["hold"] = ((mid.lerp(right, c["hold"]) if c["hold"] >= 0 else mid.lerp(left, -c["hold"])) - HOLD, STILL, ONE)
    spin = turn((0, 0, c["spin"]))
    for side, k in (("l", 1), ("r", -1)):
        flat = Matrix.Diagonal((k, 1, 1))
        leg = LEG if k == 1 else Limb(flat @ LEG.root, flat @ LEG.joint, flat @ LEG.end)
        q1, q2, _ = leg.reach(back @ (spin @ (leg.end + Vector(c["foot_" + side]))), c["knee_" + side])
        out["leg_" + side] = ((0, 0, 0), q1, ONE)
        out["shin_" + side] = ((0, 0, 0), q1.transposed() @ q2, ONE)
        out["foot_" + side] = ((0, 0, 0), q2.transposed() @ r.transposed() @ spin @ turn((c["toe_" + side], 0, 0)), ONE)
        out["brow_" + side] = ((0, 0, c["brow_" + side]), turn((0, -k * c["frown_" + side], 0)), ONE)
        out["lid_" + side] = ((0, 0, 0), turn((c["lid_" + side], k * c["slant_" + side], 0)), ONE)
        out["eye_" + side] = ((0, 0, 0), turn((-c["look"][1], 0, c["look"][0])), ONE)
        out["twist_" + side] = ((0, 0, 0), turn((0, -k * c["ear_" + side], 0)), (1.0, c["fan"], c["fan"]))
    o = c["mouth"]
    out["mouth"] = ((0, 0, 0), STILL, (c["wide"], 1.0, SHUT + (1 - SHUT) * o))
    out["jaw"] = ((0, 0.17 * o, -0.35 * o), turn((-16 * o, 0, 0)), (c["wide"], 1.0, 1.0))
    lift, tilt, spread = c["tash"]
    out["moustache"] = ((0, 0, lift), turn((0, tilt, 0)), (spread, 1.0, 1.0 + (1 - spread) * 0.6))
    out["coronet"] = (c["crown"], turn(c["crown_rot"]), ONE)
    out["cape"] = ((0, 0, 0), turn((c["cape"], 0, c["cape_side"])), ONE)
    return out


def tiptoe(t):
    """One foot of the sneak: (offset, toe angle). Swings for half a second, then slides back under him."""
    u = (t % 1.0) * 2
    if u >= 1:
        return (0, -0.27 + 0.54 * (u - 1), 0.12), 26.0
    y = at([(0.0, 0.27), (0.35, 0.02), (0.65, -0.10), (1.0, -0.27, "in")], u)
    z = at([(0.0, 0.12), (0.40, 0.62, "out"), (0.66, 0.58), (1.0, 0.12, "in")], u)
    return (0, y, z), at([(0.0, 26.0), (0.35, 48.0), (0.75, 20.0), (1.0, 26.0)], u)


def humbug_clips(parts):
    clips = []

    def clip(name, seconds, **tracks):
        clips.append(perform(name, seconds, parts, humbug_rig, HUMBUG_REST, tracks))

    rest = {k: HUMBUG_REST[k + "_l"] for k in ("hand", "point", "palm", "elbow")}

    # He waits, and he is not a patient sweet.
    tap = [(0.0, 0.0), (0.12, -26.0, "out"), (0.22, 0.0, "in")]
    clip("idle", 2.4,
         sq=lambda t: 1 + 0.020 * sin(t, 2.4), rot=lambda t: (1.2 * sin(t, 2.4, 0.2) - 1.2 * math.sin(TAU * 0.2), 0, 0), foots=(0, 0, 0),
         toe_r=lambda t: at(tap, (t - 0.1) % 0.4) if 0.1 <= t < 1.7 else 0.0,
         brow_l=[(0, 0.0), (1.62, 0.0), (1.70, 0.09, "out"), (1.80, 0.02), (1.88, 0.10, "out"), (2.05, 0.09), (2.25, 0.0)],
         frown_l=[(0, 0.0), (1.62, 0.0), (1.70, 9.0, "out"), (1.80, 2.0), (1.88, 10.0, "out"), (2.05, 9.0), (2.25, 0.0)],
         look=[(0, (0, 0)), (0.50, (0, 0)), (0.60, (24, 6), "out"), (1.15, (24, 6)), (1.25, (-22, 4), "out"), (1.60, (-22, 4)), (1.72, (0, 0), "out")],
         lids=[(0, 0.0), (0.46, 0.0), (0.53, 62.0), (0.62, 0.0), (2.08, 0.0), (2.15, 62.0), (2.26, 0.0)],
         tash=lambda t: (0.008 * sin(t, 1.2), 0.0, 1 + 0.012 * sin(t, 2.4)), ears=lambda t: 3.0 * sin(t, 1.2), cape=lambda t: 2.0 * sin(t, 2.4),
         crown_rot=lambda t: (0, 1.5 * sin(t, 2.4), 0))

    # Exaggerated tiptoe. In half a second a planted foot slides back 0.54.
    clip("sneak", 1.0,
         loc=lambda t: (0.075 * sin(t, 1.0, 0.5), -0.02, -0.07 + 0.045 * sin(t, 0.5, -0.05)), sq=lambda t: 1 + 0.035 * sin(t, 0.5, -0.10),
         rot=lambda t: (15 + 3 * sin(t, 0.5, 0.2), 5 * sin(t, 1.0, 0.5), 9 * sin(t, 1.0, 0.05)),
         foot_l=lambda t: tiptoe(t)[0], toe_l=lambda t: tiptoe(t)[1], foot_r=lambda t: tiptoe(t + 0.5)[0], toe_r=lambda t: tiptoe(t + 0.5)[1],
         hand_l=lambda t: (0.70, -0.86, 1.50 + 0.08 * sin(t, 1.0, 0.25)), hand_r=lambda t: (-0.70, -0.86, 1.50 + 0.08 * sin(t, 1.0, 0.75)),
         points=(0.0, -0.62, -0.78), palms=(0.0, 0.78, -0.62), elbows=(0.8, 0.2, -1.0),
         look=lambda t: (28 * math.tanh(2.2 * sin(t, 1.0, 0.1)), 2), lids=-6.0, frowns=6.0, brows=lambda t: 0.03 + 0.03 * sin(t, 0.5),
         tash=lambda t: (0.01 * sin(t, 0.5), 4 * sin(t, 1.0), 1.0), ears=lambda t: -10 + 6 * sin(t, 0.5, 0.3), cape=lambda t: 10 + 5 * sin(t, 0.5, 0.4),
         cape_side=lambda t: 6 * sin(t, 1.0, 0.4), crown_rot=lambda t: (0, 3 * sin(t, 1.0, 0.4), 0))

    # Mwah-ha-ha. The belly keeps its own time.
    shake = lambda t: bump(t, 0.28, 1.55) ** 0.6 * sin(t, 0.19)
    clip("laugh", 1.8,
         rot=[(0, (0, 0, 0)), (0.18, (11, 0, 0)), (0.38, (-21, 0, 4), "over"), (0.85, (-17, 0, -5)), (1.30, (-20, 0, 4)), (1.55, (4, 0, 0)), (1.8, (0, 0, 0))],
         sq=lambda t: at([(0, 1.0), (0.18, 0.92), (0.36, 1.05), (1.45, 1.03), (1.58, 0.96), (1.8, 1.0)], t) + 0.060 * shake(t),
         loc=lambda t: (0, at([(0, 0.0), (0.18, -0.04), (0.38, 0.08), (1.45, 0.08), (1.8, 0.0)], t), 0.035 * abs(shake(t))),
         hands=[(0, rest["hand"]), (0.18, (0.98, -0.52, 1.36)), (0.40, (0.88, -0.44, 1.26), "over"), (1.45, (0.88, -0.44, 1.26)), (1.8, rest["hand"])],
         points=[(0, rest["point"]), (0.40, (-0.55, -0.75, -0.25)), (1.45, (-0.55, -0.75, -0.25)), (1.8, rest["point"])],
         palms=[(0, rest["palm"]), (0.40, (-0.75, 0.6, 0.1)), (1.45, (-0.75, 0.6, 0.1)), (1.8, rest["palm"])],
         mouth=lambda t: at([(0, 0.0), (0.18, 0.05), (0.36, 1.0, "over"), (1.40, 0.9), (1.60, 0.12), (1.8, 0.0)], t) + 0.13 * shake(t),
         wide=[(0, 1.0), (0.36, 1.12), (1.40, 1.12), (1.6, 1.0)], lids=[(0, 0.0), (0.18, -14.0), (0.38, 58.0), (1.42, 58.0), (1.58, 0.0)],
         slants=[(0, 0.0), (0.38, -12.0), (1.42, -12.0), (1.6, 0.0)], brows=lambda t: at([(0, 0.0), (0.38, 0.12, "over"), (1.42, 0.12), (1.65, 0.0)], t) + 0.012 * shake(t),
         frowns=[(0, 0.0), (0.18, 6.0), (0.38, -8.0), (1.42, -8.0), (1.65, 0.0)], tash=lambda t: (at([(0, 0.0), (0.36, 0.05), (1.45, 0.05), (1.65, 0.0)], t) + 0.012 * shake(t), 0, at([(0, 1.0), (0.36, 1.08), (1.45, 1.08), (1.65, 1.0)], t)),
         crown=lambda t: (0, 0, 0.045 * max(0.0, shake(t - 0.03))), crown_rot=lambda t: (-4 * shake(t), 4 * shake(t - 0.05), 0),
         ears=lambda t: at([(0, 0.0), (0.38, 14.0, "over"), (1.45, 12.0), (1.8, 0.0)], t) + 5 * shake(t - 0.03), cape=[(0, 0.0), (0.4, 14.0), (1.4, 12.0), (1.65, -4.0), (1.8, 0.0)])

    # Wind up, lunge, grab at 0.45, cuddle the loot.
    hug, near, far = (0.26, -0.98, 1.34), (0.95, 0.06, 1.62), (0.32, -1.12, 1.42)
    clip("snatch", 1.0,
         loc=[(0, (0, 0, 0)), (0.20, (0, 0.17, -0.10), "out"), (0.42, (0, -0.44, -0.17), "in"), (0.50, (0, -0.46, -0.18), "out"), (0.66, (0, -0.16, 0.03)), (0.76, (0, -0.10, -0.04)), (0.86, (0, -0.06, 0.05)), (1.0, (0, 0, 0))],
         rot=[(0, (0, 0, 0)), (0.20, (-13, 0, 0), "out"), (0.42, (25, 0, 0), "in"), (0.50, (27, 0, 0), "out"), (0.66, (-8, 0, 7)), (0.78, (-4, 0, -7)), (0.90, (0, 0, 3)), (1.0, (0, 0, 0))],
         sq=[(0, 1.0), (0.18, 0.90), (0.36, 1.10), (0.46, 0.92), (0.62, 1.05), (0.76, 0.97), (0.88, 1.01), (1.0, 1.0)],
         hands=[(0, rest["hand"]), (0.20, near, "out"), (0.42, far, "in"), (0.48, far), (0.64, hug, "over"), (0.84, hug), (1.0, rest["hand"])],
         points=[(0, rest["point"]), (0.20, (0.1, -0.7, 0.7)), (0.42, (-0.15, -1, 0.10)), (0.48, (-0.35, -1, 0.05)), (0.64, (-0.85, -0.45, 0.10)), (0.84, (-0.85, -0.45, 0.10)), (1.0, rest["point"])],
         palms=[(0, rest["palm"]), (0.20, (-0.4, -0.7, -0.6)), (0.42, (-1, 0.1, 0.15)), (0.48, (-1, 0.3, 0.15)), (0.64, (-0.45, 0.85, 0.15)), (0.84, (-0.45, 0.85, 0.15)), (1.0, rest["palm"])],
         elbows=[(0, rest["elbow"]), (0.20, (0.8, 0.8, -0.2)), (0.42, (1, 0.2, -0.3)), (0.84, (1, 0.2, -0.2)), (1.0, rest["elbow"])],
         foot_l=[(0, (0, 0, 0)), (0.22, (0, 0.04, 0.08)), (0.32, (0, -0.30, 0.20)), (0.42, (0.04, -0.52, 0), "in"), (0.66, (0.04, -0.52, 0)), (0.78, (0, -0.22, 0.14)), (0.90, (0, 0, 0))],
         toe_l=[(0, 0.0), (0.30, -20.0), (0.42, 0.0)], foot_r=[(0, (0, 0, 0)), (0.30, (0, 0, 0)), (0.42, (0, 0.05, 0.14)), (0.54, (0, 0.05, 0.14)), (0.66, (0, 0, 0))], toe_r=[(0, 0.0), (0.30, 0.0), (0.42, 32.0), (0.54, 32.0), (0.66, 0.0)],
         brows=[(0, 0.0), (0.20, 0.06), (0.42, -0.02), (0.64, 0.07), (0.86, 0.05), (1.0, 0.0)], frowns=[(0, 0.0), (0.20, -4.0), (0.42, 13.0), (0.52, 13.0), (0.66, -10.0), (0.86, -8.0), (1.0, 0.0)],
         lids=[(0, 0.0), (0.18, -26.0), (0.50, -20.0), (0.62, 50.0), (0.84, 46.0), (0.96, 0.0)], look=[(0, (0, 0)), (0.18, (0, -8)), (0.50, (0, -10)), (0.66, (0, 0))],
         mouth=[(0, 0.0), (0.22, 0.10), (0.42, 0.70, "in"), (0.52, 0.65), (0.64, 0.15), (0.84, 0.15), (1.0, 0.0)], wide=[(0, 1.0), (0.42, 1.1), (0.64, 1.15), (0.84, 1.15), (1.0, 1.0)],
         tash=[(0, (0, 0, 1)), (0.20, (-0.02, 0, 0.95)), (0.42, (0.04, 0, 1.10)), (0.66, (0.03, 0, 1.03)), (1.0, (0, 0, 1))],
         ears=[(0, 0.0), (0.20, 14.0), (0.42, -20.0), (0.58, 16.0), (0.72, -5.0), (0.86, 3.0), (1.0, 0.0)], cape=[(0, 0.0), (0.20, -6.0), (0.46, 46.0), (0.68, -10.0), (0.84, 6.0), (1.0, 0.0)],
         crown=[(0, (0, 0, 0)), (0.40, (0, 0, 0)), (0.50, (0, -0.02, 0.05)), (0.62, (0, 0, 0))], crown_rot=[(0, (0, 0, 0)), (0.20, (-6, 0, 0)), (0.42, (-10, 0, 0)), (0.54, (14, 0, 0)), (0.68, (-5, 0, 0)), (0.85, (0, 0, 0))])

    # Both palms, contact at 0.5.
    back, shove = (0.92, -0.42, 1.44), (0.46, -1.20, 1.46)
    clip("push", 1.0,
         loc=[(0, (0, 0, 0)), (0.28, (0, 0.17, -0.09), "out"), (0.50, (0, -0.40, -0.12), "in"), (0.66, (0, -0.44, -0.13)), (0.84, (0, 0.04, 0.02)), (1.0, (0, 0, 0))],
         rot=[(0, (0, 0, 0)), (0.28, (-12, 0, 0), "out"), (0.50, (19, 0, 0), "in"), (0.66, (21, 0, 0)), (0.84, (-5, 0, 0)), (1.0, (0, 0, 0))],
         sq=[(0, 1.0), (0.28, 0.93), (0.44, 1.06), (0.54, 0.93), (0.66, 0.98), (0.84, 1.02), (1.0, 1.0)],
         hands=[(0, rest["hand"]), (0.28, back, "out"), (0.50, shove, "in"), (0.66, shove), (1.0, rest["hand"])],
         points=[(0, rest["point"]), (0.28, (-0.1, 0.1, 1)), (0.50, (-0.1, -0.12, 1)), (0.66, (-0.1, -0.12, 1)), (1.0, rest["point"])],
         palms=[(0, rest["palm"]), (0.14, (-0.8, -0.3, 0.1)), (0.28, (0, -1, 0.1)), (0.50, (0, -1, -0.12)), (0.66, (0, -1, -0.12)), (0.84, (-0.8, -0.2, 0.1)), (1.0, rest["palm"])],
         elbows=[(0, rest["elbow"]), (0.28, (1, 0.7, -0.6)), (0.50, (1, 0.2, -0.6)), (0.66, (1, 0.2, -0.6)), (1.0, rest["elbow"])],
         foot_r=[(0, (0, 0, 0)), (0.30, (0, 0.03, 0.06)), (0.40, (0, -0.30, 0.18)), (0.50, (-0.03, -0.46, 0), "in"), (0.68, (-0.03, -0.46, 0)), (0.78, (0, -0.2, 0.12)), (0.90, (0, 0, 0))],
         foot_l=[(0, (0, 0, 0)), (0.36, (0, 0, 0)), (0.50, (0, 0.05, 0.13)), (0.68, (0, 0.05, 0.13)), (0.82, (0, 0, 0))], toe_l=[(0, 0.0), (0.36, 0.0), (0.50, 30.0), (0.68, 30.0), (0.82, 0.0)],
         frowns=[(0, 0.0), (0.28, 6.0), (0.50, 15.0), (0.70, 15.0), (1.0, 0.0)], brows=[(0, 0.0), (0.50, -0.04), (0.70, -0.04), (1.0, 0.0)],
         lids=[(0, 0.0), (0.28, 8.0), (0.46, 40.0), (0.56, 14.0), (0.80, 0.0)], mouth=[(0, 0.0), (0.28, 0.0), (0.50, 0.42), (0.66, 0.35), (0.86, 0.0)], wide=[(0, 1.0), (0.50, 1.18), (0.66, 1.18), (0.9, 1.0)],
         ears=[(0, 0.0), (0.28, 10.0), (0.50, -18.0), (0.62, 12.0), (0.80, -4.0), (1.0, 0.0)], cape=[(0, 0.0), (0.28, -6.0), (0.54, 40.0), (0.78, -8.0), (0.9, 3.0), (1.0, 0.0)],
         crown_rot=[(0, (0, 0, 0)), (0.28, (-6, 0, 0)), (0.52, (12, 0, 0)), (0.70, (-4, 0, 0)), (0.9, (0, 0, 0))], crown=[(0, (0, 0, 0)), (0.48, (0, 0, 0)), (0.56, (0, -0.02, 0.05)), (0.66, (0, 0, 0))])

    # Overarm with the right hand, release at 0.7.
    clip("throw", 1.2,
         loc=[(0, (0, 0, 0)), (0.44, (-0.06, 0.18, -0.08), "out"), (0.70, (0.04, -0.28, -0.04), "in"), (0.86, (0.06, -0.34, -0.12), "out"), (1.06, (0, 0.03, 0.01)), (1.2, (0, 0, 0))],
         rot=[(0, (0, 0, 0)), (0.44, (-15, -7, -36), "out"), (0.70, (17, 4, 20), "in"), (0.86, (25, 5, 34), "out"), (1.06, (-3, 0, -4)), (1.2, (0, 0, 0))],
         sq=[(0, 1.0), (0.20, 0.94), (0.44, 1.05), (0.60, 1.06), (0.80, 0.93), (1.02, 1.03), (1.2, 1.0)], hold=[(0, 0.0), (0.20, 1.0), (0.90, 1.0), (1.2, 0.0)],
         hand_r=[(0, flip(rest["hand"])), (0.22, (-1.05, -0.40, 1.50)), (0.44, (-1.08, 0.30, 2.42), "out"), (0.58, (-0.98, 0.02, 2.50), "in"), (0.70, (-0.70, -0.86, 2.12), "lin"), (0.86, (-0.16, -1.02, 1.20), "out"), (1.2, flip(rest["hand"]))],
         point_r=[(0, flip(rest["point"])), (0.44, (-0.2, 0.75, 0.6)), (0.58, (0, 0.5, 0.85)), (0.70, (0.05, -0.55, 0.85)), (0.86, (0.4, -0.7, -0.6)), (1.2, flip(rest["point"]))],
         palm_r=[(0, flip(rest["palm"])), (0.22, (0.2, -0.3, 1)), (0.44, (0, -0.6, 0.8)), (0.70, (0, -0.85, -0.5)), (0.86, (0.2, 0.6, -0.8)), (1.2, flip(rest["palm"]))],
         elbow_r=[(0, flip(rest["elbow"])), (0.44, (-1, 0.2, -0.3)), (0.70, (-1, 0.3, -0.3)), (1.2, flip(rest["elbow"]))],
         hand_l=[(0, rest["hand"]), (0.40, (1.27, -0.84, 1.16), "out"), (0.54, (1.27, -0.84, 1.16)), (0.72, (0.98, -0.30, 1.15), "io"), (1.2, rest["hand"])],
         point_l=[(0, rest["point"]), (0.40, (0.65, -0.75, 0.25)), (0.54, (0.65, -0.75, 0.25)), (0.72, (0.1, 0.3, -1)), (1.2, rest["point"])],
         palm_l=[(0, rest["palm"]), (0.40, (-0.3, 0, -1)), (0.54, (-0.3, 0, -1)), (0.72, (-1, 0, 0.2)), (1.2, rest["palm"])],
         foot_l=[(0, (0, 0, 0)), (0.20, (0, 0, 0)), (0.44, (0.02, -0.16, 0.34), "out"), (0.52, (0.02, -0.22, 0.32)), (0.66, (0.04, -0.46, 0), "in"), (0.94, (0.04, -0.46, 0)), (1.04, (0, -0.2, 0.10)), (1.15, (0, 0, 0))],
         toe_l=[(0, 0.0), (0.20, 0.0), (0.44, -24.0), (0.66, 0.0, "in")], foot_r=[(0, (0, 0, 0)), (0.58, (0, 0, 0)), (0.74, (0, 0.03, 0.16)), (0.90, (0, 0.03, 0.18)), (1.06, (0, 0, 0))], toe_r=[(0, 0.0), (0.58, 0.0), (0.74, 36.0), (0.90, 38.0), (1.06, 0.0)],
         brow_l=[(0, 0.0), (0.40, 0.07), (0.68, -0.02), (1.1, 0.0)], brow_r=[(0, 0.0), (0.40, -0.03), (1.1, 0.0)], frowns=[(0, 0.0), (0.40, 9.0), (0.70, 15.0), (0.9, 12.0), (1.15, 0.0)],
         lid_r=[(0, 0.0), (0.36, 50.0), (0.56, 50.0), (0.70, -16.0), (0.95, -10.0), (1.15, 0.0)], lid_l=[(0, 0.0), (0.36, 6.0), (0.70, -16.0), (0.95, -10.0), (1.15, 0.0)], look=[(0, (0, 0)), (0.36, (30, 0)), (0.54, (30, 0)), (0.70, (-10, 0)), (1.0, (0, 0))],
         mouth=[(0, 0.0), (0.44, 0.12), (0.70, 0.80, "in"), (0.88, 0.65), (1.08, 0.0)], wide=[(0, 1.0), (0.70, 1.1), (0.88, 1.1), (1.1, 1.0)], ears=[(0, 0.0), (0.44, 8.0), (0.70, -18.0), (0.88, 14.0), (1.04, -5.0), (1.2, 0.0)],
         cape=[(0, 0.0), (0.44, -5.0), (0.76, 38.0), (1.02, -8.0), (1.2, 0.0)], cape_side=[(0, 0.0), (0.44, 14.0), (0.76, -16.0), (1.05, 4.0), (1.2, 0.0)],
         crown_rot=[(0, (0, 0, 0)), (0.44, (-7, -5, 0)), (0.74, (13, 4, 0)), (1.0, (-4, 0, 0)), (1.2, (0, 0, 0))])

    # The coronet leaves without him and is back before the end.
    clip("shock", 1.2,
         loc=[(0, (0, 0, 0)), (0.08, (0, 0, -0.12), "out"), (0.28, (0, 0.10, 0.62), "out"), (0.50, (0, 0.12, -0.06), "in"), (0.58, (0, 0.12, -0.16), "out"), (0.74, (0, 0.10, 0.03)), (0.90, (0, 0.05, 0)), (1.2, (0, 0, 0))],
         rot=[(0, (0, 0, 0)), (0.08, (6, 0, 0)), (0.28, (-13, 0, 0), "out"), (0.52, (-6, 0, 0)), (0.62, (5, 0, 0)), (0.80, (-4, 0, 0)), (1.2, (0, 0, 0))],
         sq=[(0, 1.0), (0.08, 0.84, "out"), (0.20, 1.18, "out"), (0.34, 1.06), (0.48, 1.08), (0.58, 0.80, "out"), (0.74, 1.08), (0.88, 0.97), (1.0, 1.0)],
         hands=[(0, rest["hand"]), (0.08, (0.80, -0.55, 1.20)), (0.24, (1.50, -0.42, 2.08), "over"), (0.52, (1.52, -0.40, 2.02)), (0.62, (1.50, -0.45, 1.75)), (0.86, (1.36, -0.45, 1.80)), (1.2, rest["hand"])],
         points=[(0, rest["point"]), (0.24, (0.6, -0.25, 0.8)), (0.86, (0.6, -0.25, 0.7)), (1.2, rest["point"])], palms=[(0, rest["palm"]), (0.24, (-0.15, -1, -0.2)), (0.86, (-0.15, -1, -0.2)), (1.2, rest["palm"])],
         elbows=[(0, rest["elbow"]), (0.24, (0.4, 0.3, -1)), (0.86, (0.4, 0.3, -1)), (1.2, rest["elbow"])],
         foots=[(0, (0, 0, 0)), (0.10, (0, 0, 0)), (0.28, (0.20, -0.10, 0.62), "out"), (0.42, (0.22, -0.10, 0.36)), (0.50, (0.14, 0, 0), "in"), (0.88, (0.14, 0, 0)), (0.98, (0.07, 0, 0.08)), (1.08, (0, 0, 0))],
         toes=[(0, 0.0), (0.10, 0.0), (0.28, 34.0), (0.50, 0.0)],
         crown=[(0, (0, 0, 0)), (0.10, (0, 0, 0)), (0.40, (0.02, -0.04, 1.02), "out"), (0.72, (0, 0, 0.0), "in"), (0.80, (0, 0, 0.13), "out"), (0.89, (0, 0, 0), "in"), (0.94, (0, 0, 0.03), "out"), (0.99, (0, 0, 0), "in")],
         crown_rot=[(0, (0, 0, 0)), (0.10, (0, 0, 0)), (0.72, (360, 0, 40), "lin"), (0.80, (352, 7, 30)), (0.99, (360, 0, 0))],
         lids=[(0, 0.0), (0.07, 30.0), (0.20, -46.0, "over"), (0.88, -44.0), (1.0, 40.0), (1.10, 0.0)], brows=[(0, 0.0), (0.07, -0.03), (0.22, 0.17, "over"), (0.90, 0.15), (1.1, 0.0)], frowns=[(0, 0.0), (0.22, -14.0), (0.90, -14.0), (1.1, 0.0)],
         mouth=[(0, 0.0), (0.08, 0.0), (0.24, 0.92, "over"), (0.84, 0.80), (1.06, 0.0)], wide=[(0, 1.0), (0.24, 0.66), (0.84, 0.72), (1.06, 1.0)], look=[(0, (0, 0)), (0.30, (0, 4)), (0.56, (0, 26)), (0.72, (0, 22)), (0.86, (0, 0))],
         tash=[(0, (0, 0, 1)), (0.22, (0.09, 0, 1.12), "over"), (0.84, (0.07, 0, 1.08)), (1.08, (0, 0, 1))], ears=[(0, 0.0), (0.08, -8.0), (0.24, 30.0, "over"), (0.50, 26.0), (0.60, -10.0), (0.74, 16.0), (1.0, 6.0), (1.2, 0.0)], fan=[(0, 1.0), (0.24, 1.18, "over"), (0.84, 1.08), (1.1, 1.0)],
         cape=[(0, 0.0), (0.22, -8.0), (0.48, 44.0), (0.66, -8.0), (0.84, 6.0), (1.1, 0.0)])

    # The soft centre. He would deny it.
    heart = (0.12, -0.80, 1.22)
    clip("soft", 2.4,
         sq=lambda t: at([(0, 1.0), (0.18, 1.05), (0.50, 0.92, "over"), (1.90, 0.90), (2.12, 1.05), (2.26, 0.98), (2.4, 1.0)], t) + 0.012 * sin(t, 0.5) * bump(t, 0.4, 2.0),
         rot=lambda t: tuple(a + b for a, b in zip(at([(0, (0, 0, 0)), (0.18, (-4, 0, 0)), (0.55, (3, 0, 0)), (1.95, (3, 0, 0)), (2.12, (-3, 0, 0)), (2.4, (0, 0, 0))], t), (0, 9 * sin(t - 0.45, 1.5) * at([(0.45, 0.0), (0.75, 1.0), (1.70, 1.0), (1.95, 0.0)], t), 0))),
         loc=lambda t: (0.10 * sin(t - 0.45, 1.5) * at([(0.45, 0.0), (0.75, 1.0), (1.70, 1.0), (1.95, 0.0)], t), 0, 0),
         hand_l=[(0, rest["hand"]), (0.20, (0.70, -0.80, 1.60)), (0.48, heart, "over"), (1.92, heart), (2.15, (0.70, -0.60, 1.35)), (2.4, rest["hand"])],
         hand_r=[(0, flip(rest["hand"])), (0.20, (-0.70, -0.80, 1.60)), (0.48, (-0.12, -0.90, 1.16), "over"), (1.92, (-0.12, -0.90, 1.16)), (2.15, (-0.70, -0.60, 1.35)), (2.4, flip(rest["hand"]))],
         points=[(0, rest["point"]), (0.20, (-0.5, -0.4, 0.6)), (0.48, (-0.95, -0.05, 0.42)), (1.92, (-0.95, -0.05, 0.42)), (2.4, rest["point"])], palms=[(0, rest["palm"]), (0.48, (0.05, 1, 0.1)), (1.92, (0.05, 1, 0.1)), (2.4, rest["palm"])],
         elbows=[(0, rest["elbow"]), (0.48, (0.9, 0.1, -0.7)), (1.92, (0.9, 0.1, -0.7)), (2.4, rest["elbow"])],
         knees=[(0, (0.25, -1, 0)), (0.5, (-0.35, -1, 0)), (1.92, (-0.35, -1, 0)), (2.2, (0.25, -1, 0))], foots=[(0, (0, 0, 0)), (0.30, (0, 0, 0)), (0.50, (-0.08, 0, 0)), (1.95, (-0.08, 0, 0)), (2.15, (0, 0, 0))],
         brows=[(0, 0.0), (0.18, 0.12), (0.45, 0.13), (1.95, 0.13), (2.12, -0.02), (2.35, 0.0)], frowns=[(0, 0.0), (0.18, -10.0), (0.48, -30.0, "over"), (1.95, -30.0), (2.12, 10.0), (2.35, 0.0)],
         lids=[(0, 0.0), (0.14, 55.0), (0.26, -28.0), (0.95, -24.0), (1.03, 58.0), (1.13, -24.0), (1.92, -20.0), (2.04, 55.0), (2.16, 0.0)], slants=[(0, 0.0), (0.48, 20.0), (1.95, 20.0), (2.12, 0.0)],
         look=[(0, (0, 0)), (0.30, (0, 10)), (1.0, (6, 16)), (1.6, (-6, 14)), (2.0, (0, 0))], mouth=[(0, 0.0), (0.26, 0.26), (0.50, 0.20), (1.90, 0.22), (2.08, 0.0)], wide=[(0, 1.0), (0.45, 1.16), (1.90, 1.16), (2.08, 1.0)],
         tash=lambda t: (at([(0, 0.0), (0.45, 0.05), (1.9, 0.05), (2.1, 0.0)], t), 0, at([(0, 1.0), (0.45, 0.95), (1.9, 0.95), (2.1, 1.0)], t)),
         ears=lambda t: at([(0, 0.0), (0.18, 10.0), (0.52, -27.0, "over"), (1.92, -27.0), (2.14, 12.0), (2.4, 0.0)], t) + 4 * sin(t, 0.75) * bump(t, 0.5, 2.0),
         crown_rot=lambda t: (0, at([(0, 0.0), (0.5, 7.0), (1.9, 7.0), (2.15, 0.0)], t) + 4 * sin(t - 0.6, 1.5) * bump(t, 0.4, 2.0), 0), cape=lambda t: 3 * sin(t, 1.2) * bump(t, 0.2, 2.2))

    # A royal wave with no royal warmth.
    up = (-1.16, -0.56, 2.02)
    wag = lambda t: 42 * sin(t - 0.38, 0.40) * at([(0.34, 0.0), (0.46, 1.0), (1.14, 1.0), (1.28, 0.0)], t)
    clip("wave", 1.6,
         rot=[(0, (0, 0, 0)), (0.16, (5, 0, 0)), (0.42, (-8, 5, 7), "over"), (1.22, (-7, 4, 7)), (1.6, (0, 0, 0))], sq=[(0, 1.0), (0.16, 0.96), (0.40, 1.03, "over"), (1.22, 1.02), (1.42, 0.98), (1.6, 1.0)],
         hand_r=[(0, flip(rest["hand"])), (0.16, (-0.98, -0.45, 1.02)), (0.40, up, "over"), (1.22, up), (1.6, flip(rest["hand"]))],
         point_r=[(0, flip(rest["point"])), (0.16, (0.2, -0.5, -0.8)), (0.40, (0.12, -0.10, 1)), (1.22, (0.12, -0.10, 1)), (1.6, flip(rest["point"]))],
         palm_r=lambda t: blend(flip(rest["palm"]), (math.sin(math.radians(28 + wag(t))), -math.cos(math.radians(28 + wag(t))), 0.0), at([(0.10, 0.0), (0.36, 1.0), (1.24, 1.0), (1.52, 0.0)], t)),
         elbow_r=[(0, flip(rest["elbow"])), (0.40, (-0.5, 0.2, -1)), (1.22, (-0.5, 0.2, -1)), (1.6, flip(rest["elbow"]))],
         brow_l=[(0, 0.0), (0.42, 0.12, "over"), (1.24, 0.12), (1.5, 0.0)], brow_r=[(0, 0.0), (0.42, -0.01), (1.5, 0.0)], frown_l=[(0, 0.0), (0.42, 4.0), (1.24, 4.0), (1.5, 0.0)], lids=[(0, 0.0), (0.42, 26.0), (1.24, 26.0), (1.5, 0.0)],
         look=[(0, (0, 0)), (0.42, (-6, -4)), (0.80, (8, -4)), (1.24, (0, -4)), (1.5, (0, 0))], mouth=[(0, 0.0), (0.42, 0.12), (1.24, 0.12), (1.45, 0.0)], wide=[(0, 1.0), (0.42, 1.18), (1.24, 1.18), (1.45, 1.0)],
         tash=[(0, (0, 0, 1)), (0.42, (0.02, 4, 1.03)), (1.24, (0.02, 4, 1.03)), (1.5, (0, 0, 1))], ears=[(0, 0.0), (0.16, -5.0), (0.40, 9.0, "over"), (1.22, 7.0), (1.6, 0.0)], cape=[(0, 0.0), (0.40, 7.0), (0.7, 2.0), (1.6, 0.0)], crown_rot=[(0, (0, 0, 0)), (0.42, (0, 5, 0)), (1.24, (0, 5, 0)), (1.6, (0, 0, 0))])

    clip("hop", 0.6,
         loc=[(0, (0, 0, 0)), (0.11, (0, 0.02, -0.15), "out"), (0.29, (0, 0, 0.50), "out"), (0.44, (0, 0, 0.0), "in"), (0.50, (0, 0, -0.11), "out"), (0.6, (0, 0, 0))],
         sq=[(0, 1.0), (0.11, 0.84, "out"), (0.20, 1.13), (0.31, 1.02), (0.43, 1.08), (0.50, 0.86, "out"), (0.6, 1.0)], rot=[(0, (0, 0, 0)), (0.11, (7, 0, 0)), (0.28, (-5, 0, 0)), (0.50, (6, 0, 0)), (0.6, (0, 0, 0))],
         foots=[(0, (0, 0, 0)), (0.13, (0, 0, 0)), (0.30, (0.03, 0.04, 0.56), "out"), (0.44, (0, 0, 0), "in")], toes=[(0, 0.0), (0.13, 0.0), (0.24, 38.0), (0.44, 0.0)],
         hands=[(0, rest["hand"]), (0.11, (0.92, -0.10, 1.00)), (0.29, (1.30, -0.35, 1.62)), (0.50, (0.95, -0.35, 1.02)), (0.6, rest["hand"])], ears=[(0, 0.0), (0.11, 9.0), (0.24, -16.0), (0.42, 22.0), (0.52, -6.0), (0.6, 0.0)],
         crown=[(0, (0, 0, 0)), (0.20, (0, 0, 0)), (0.38, (0, 0, 0.17), "out"), (0.50, (0, 0, 0), "in")], cape=[(0, 0.0), (0.18, -5.0), (0.40, 34.0), (0.52, -4.0), (0.6, 0.0)], brows=[(0, 0.0), (0.11, -0.02), (0.30, 0.07), (0.50, -0.02), (0.6, 0.0)],
         lids=[(0, 0.0), (0.10, 34.0), (0.24, -14.0), (0.44, -10.0), (0.50, 40.0), (0.6, 0.0)], tash=[(0, (0, 0, 1)), (0.12, (0.03, 0, 1)), (0.24, (-0.03, 0, 1)), (0.42, (0.06, 0, 1.03)), (0.52, (-0.03, 0, 1)), (0.6, (0, 0, 1))], mouth=[(0, 0.0), (0.12, 0.0), (0.28, 0.25), (0.48, 0.0)])

    # Four beats of 0.4: he sways, kicks on every beat and throws up the opposite hand.
    def kick(t, k):
        u = ((t / 0.8 + (0.0 if k == 1 else 0.5)) % 1.0) * 2
        return bump(u, 0.0, 1.0) ** 0.8 if u < 1 else 0.0
    high, low = (0.98, -0.62, 2.12), (0.62, -0.72, 1.28)
    lift = lambda t, k: (1 + k * math.tanh(2.4 * sin(t, 0.8)) / math.tanh(2.4)) / 2
    swing = lambda t, k: tuple(a + b * (1 - (2 * lift(t, k) - 1) ** 2) for a, b in zip(blend(low, high, lift(t, k)), (0.42, 0.22, -0.05)))
    clip("dance", 1.6,
         loc=lambda t: (-0.19 * sin(t, 0.8), 0, -0.06 + 0.10 * abs(sin(t, 0.8))), sq=lambda t: 1.0 + 0.075 * -math.cos(TAU * t / 0.4) * 0.8,
         rot=lambda t: (-3 + 3 * sin(t, 0.4), -14 * sin(t, 0.8), 14 * sin(t, 0.8)),
         foot_l=lambda t: (0.12 * kick(t, 1), -0.42 * kick(t, 1), 0.44 * kick(t, 1)), foot_r=lambda t: (-0.12 * kick(t, -1), -0.42 * kick(t, -1), 0.44 * kick(t, -1)),
         toe_l=lambda t: -34 * kick(t, 1), toe_r=lambda t: -34 * kick(t, -1),
         hand_l=lambda t: swing(t, -1), hand_r=lambda t: flip(swing(t, 1)),
         point_l=lambda t: blend((-0.8, -0.5, 0.2), (0.25, -0.2, 1), lift(t, -1)), point_r=lambda t: flip(blend((-0.8, -0.5, 0.2), (0.25, -0.2, 1), lift(t, 1))),
         palm_l=lambda t: blend((-0.2, 0.9, -0.3), (-0.4, -0.9, 0), lift(t, -1)), palm_r=lambda t: flip(blend((-0.2, 0.9, -0.3), (-0.4, -0.9, 0), lift(t, 1))),
         elbows=(1.0, 0.3, -0.8), brows=lambda t: 0.06 + 0.03 * math.cos(TAU * t / 0.4), frowns=-7.0, lids=lambda t: 4 + 10 * sin(t, 0.8), look=lambda t: (-14 * sin(t, 0.8), 3), mouth=lambda t: 0.28 + 0.10 * math.cos(TAU * t / 0.4), wide=1.14,
         tash=lambda t: (0.03 + 0.02 * math.cos(TAU * t / 0.4), 6 * sin(t, 0.8), 1.03), ears=lambda t: 6 + 15 * sin(t, 0.4, 0.1), cape=lambda t: 10 + 8 * sin(t, 0.4, 0.4), cape_side=lambda t: -14 * sin(t, 0.8, -0.12),
         crown=lambda t: (0, 0, 0.05 * max(0.0, math.cos(TAU * t / 0.4))), crown_rot=lambda t: (0, -7 * sin(t, 0.8, -0.1), 0))

    # Starts and ends hidden below the floor. The hands grab a ledge at z = 1.3, 0.75 in front of him.
    clip("peek", 2.0,
         loc=[(0, (0, 0, -3.2)), (0.26, (0, 0, -1.02), "out"), (0.40, (0, 0, -1.06)), (0.62, (0, 0, -0.36), "over"), (1.62, (0, 0, -0.38)), (1.72, (0, 0, -0.30), "out"), (2.0, (0, 0, -3.2), "in")],
         rot=[(0, (0, 0, 0)), (0.66, (4, 0, 0)), (0.80, (4, 5, 20)), (1.08, (4, 5, 20)), (1.24, (4, -5, -20)), (1.50, (4, -5, -20)), (1.62, (0, 0, 0))], sq=[(0, 1.12), (0.30, 1.0), (0.42, 0.95), (0.60, 1.06), (0.72, 1.0), (1.72, 1.04), (2.0, 1.12)],
         grip=1.0, hands=[(0, (0.80, -0.60, 1.42)), (1.70, (0.80, -0.60, 1.42)), (2.0, (0.80, -0.50, 1.30))], points=(-0.10, -1, -0.55), palms=(0.0, 0.5, -0.9), elbows=(0.8, 0.5, -0.8),
         look=[(0, (0, 8)), (0.66, (0, 0)), (0.76, (30, 0), "out"), (1.10, (30, 0)), (1.20, (-30, 0), "out"), (1.52, (-30, 0)), (1.60, (0, 0), "out")], lids=[(0, 0.0), (0.60, -12.0), (0.72, 10.0), (1.08, 10.0), (1.14, 60.0), (1.22, 8.0), (1.54, 8.0), (1.62, -34.0, "over"), (2.0, -20.0)],
         brows=[(0, 0.0), (0.62, 0.06), (1.54, 0.03), (1.62, 0.14, "over"), (2.0, 0.10)], frowns=[(0, 0.0), (0.72, 8.0), (1.54, 8.0), (1.62, -8.0), (2.0, 0.0)], foots=lambda t: (0, 0, at([(0, -3.2), (0.26, -1.02, "out"), (0.40, -1.06), (0.62, -0.36, "over"), (1.62, -0.38), (1.72, -0.30, "out"), (2.0, -3.2, "in")], t)),
         ears=[(0, -26.0), (0.30, -20.0), (0.62, 16.0, "over"), (0.80, 4.0), (1.54, 4.0), (1.64, 18.0, "over"), (1.80, 24.0), (2.0, 24.0)], crown=[(0, (0, 0, 0)), (1.70, (0, 0, 0)), (1.86, (0, 0, 0.22)), (2.0, (0, 0, 0.10))])

    # Arms crossed, back turned, one eye open to check that you noticed.
    clip("sulk", 2.0,
         spin=[(0, 0.0), (0.10, 8.0), (0.38, -62.0, "over"), (1.62, -62.0), (1.88, 0.0)],
         loc=[(0, (0, 0, 0)), (0.12, (0, 0, -0.07)), (0.26, (0, 0, 0.12)), (0.38, (0, 0, -0.07)), (0.50, (0, 0, 0)), (1.62, (0, 0, 0)), (1.75, (0, 0, 0.10)), (1.88, (0, 0, -0.04)), (2.0, (0, 0, 0))],
         sq=[(0, 1.0), (0.12, 0.92), (0.26, 1.07), (0.40, 0.92), (0.54, 1.03), (0.66, 1.0), (0.80, 1.05), (0.92, 0.96), (1.05, 1.0), (1.62, 1.0), (1.75, 1.04), (1.88, 0.96), (2.0, 1.0)],
         rot=[(0, (0, 0, 0)), (0.12, (7, 0, 0)), (0.42, (-12, 0, 0), "over"), (0.80, (-15, 0, 0)), (0.92, (-8, 0, 0)), (1.10, (-11, 0, 0)), (1.22, (-7, 0, 9)), (1.50, (-7, 0, 9)), (1.60, (-12, 0, 0)), (2.0, (0, 0, 0))],
         hand_l=[(0, rest["hand"]), (0.14, (0.95, -0.70, 1.62)), (0.40, (-0.08, -0.74, 1.26), "over"), (1.64, (-0.08, -0.74, 1.26)), (2.0, rest["hand"])], hand_r=[(0, flip(rest["hand"])), (0.14, (-0.95, -0.70, 1.62)), (0.40, (0.08, -0.88, 1.17), "over"), (1.64, (0.08, -0.88, 1.17)), (2.0, flip(rest["hand"]))],
         points=[(0, rest["point"]), (0.40, (-0.95, 0.12, 0.30)), (1.64, (-0.95, 0.12, 0.30)), (2.0, rest["point"])], palms=[(0, rest["palm"]), (0.40, (0.1, 1, 0.05)), (1.64, (0.1, 1, 0.05)), (2.0, rest["palm"])], elbows=[(0, rest["elbow"]), (0.40, (0.8, -0.35, -0.5)), (1.64, (0.8, -0.35, -0.5)), (2.0, rest["elbow"])],
         foots=[(0, (0, 0, 0)), (0.12, (0, 0, 0)), (0.26, (0, 0, 0.18)), (0.38, (0, 0, 0)), (1.62, (0, 0, 0)), (1.75, (0, 0, 0.14)), (1.88, (0, 0, 0))],
         lid_l=[(0, 0.0), (0.38, 66.0), (1.14, 66.0), (1.22, -22.0, "over"), (1.50, -18.0), (1.56, 66.0), (1.72, 66.0), (1.90, 0.0)], lid_r=[(0, 0.0), (0.38, 66.0), (1.72, 66.0), (1.90, 0.0)], look=[(0, (0, 0)), (0.5, (30, 0)), (1.55, (32, 0)), (1.8, (0, 0))],
         brows=[(0, 0.0), (0.40, 0.06), (1.7, 0.06), (1.95, 0.0)], brow_l=[(0, 0.0), (0.40, 0.06), (1.14, 0.06), (1.22, 0.16, "over"), (1.50, 0.15), (1.58, 0.05), (1.95, 0.0)], frowns=[(0, 0.0), (0.40, 6.0), (1.7, 6.0), (1.95, 0.0)],
         tash=[(0, (0, 0, 1)), (0.78, (0, 0, 1)), (0.86, (0.05, 0, 1.05)), (1.0, (0, 0, 1))], ears=[(0, 0.0), (0.14, 10.0), (0.42, -16.0, "over"), (0.80, -12.0), (0.90, -20.0), (1.14, -16.0), (1.22, 8.0, "over"), (1.50, 6.0), (1.60, -14.0), (2.0, 0.0)],
         cape=[(0, 0.0), (0.24, 14.0), (0.46, -4.0), (0.60, 0.0), (1.74, 12.0), (1.95, 0.0)], cape_side=[(0, 0.0), (0.24, 24.0), (0.44, -14.0), (0.62, 0.0), (1.74, -20.0), (1.92, 7.0), (2.0, 0.0)], crown_rot=[(0, (0, 0, 0)), (0.24, (0, 0, 12)), (0.44, (0, -5, -4)), (0.6, (0, 0, 0))])
    return clips


@asset("dynamic")
def humbug():
    """The villain: a giant, pompous, sulky boiled mint."""
    sweet = boiled_sweet()
    tree = BVHTree.FromPolygons([v.co for v in sweet.data.vertices], [tuple(p.vertices) for p in sweet.data.polygons])

    def front(x, z):
        hit = tree.ray_cast(Vector((x, -3, z)), Vector((0, 1, 0)))[0]
        return hit.y if hit else -0.2

    eye_r = 0.255
    eye = Vector((0.262, front(0.26, 1.98) + 0.05, 1.98))
    nose = [ball("Wrapper", (0, front(0, 1.82) - 0.07, 1.80), 0.115, (1.0, 1.0, 0.88), 10)]
    sockets = [lid_shell("Wrapper", Vector((s * eye.x, eye.y, eye.z)), eye_r * 1.03, -62, 14, 3) for s in (-1, 1)]
    body = part("body", [sweet, nose, sockets], HIPS)
    parts = {"body": body}

    def add(name, objs, pivot, parent):
        parts[name] = part(name, objs, pivot, parent)

    def both(name, objs, pivot, parent=None, stem=None):
        """A left part and its mirror image. The parent is the body or another pair of parts."""
        other = mirrored(objs)
        p = Vector(pivot)
        add(name + "_l", objs, p, parts[stem + "_l"] if stem else body)
        add(name + "_r", other, (-p.x, p.y, p.z), parts[stem + "_r"] if stem else body)

    for s, side in ((1, "l"), (-1, "r")):
        c = Vector((s * eye.x, eye.y, eye.z))
        add("eye_" + side, [eyeball(c, eye_r), dome("Gold", c, eye_r * 1.020, 33, 0, -s * 7), dome("Coal", c, eye_r * 1.048, 21, 0, -s * 7),
                            dome("White", c, eye_r * 1.075, 6.5, 13, -s * 7 + 13, 8, 2)], c, body)
    both("lid", [lid_shell("Wrapper", eye, eye_r * 1.12, -12)], eye)
    both("brow", brow_l(), (0.30, -0.72, 2.18))
    n = 12
    bm = bmesh.new()
    rows = [[bm.verts.new((0.33 * u, front(0.33 * u, 1.58 - 0.46 * v * (1 - u * u) ** 0.45) - 0.03, 1.58 - 0.46 * v * (1 - u * u) ** 0.45)) for u in (2 * i / n - 1 for i in range(n + 1))]
            for v in (0.0, 0.35, 0.7, 1.0)]
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            q = list(dict.fromkeys((a[i], a[i + 1], b[i + 1], b[i])))
            bm.faces.new(q)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    cavity = from_bmesh(bm, "Liquorice")
    tongue = ball("CandyPink", (0, front(0, 1.25) - 0.02, 1.24), 0.17, (1.15, 0.35, 0.62), 10)
    add("mouth", [cavity, tongue], (0, front(0, 1.58), 1.58), body)
    parts["mouth"].scale.z = SHUT
    lip = [(x, front(x, z) - 0.075, z) for x, z in ((-0.36, 1.49), (-0.26, 1.41), (-0.13, 1.365), (0, 1.355), (0.13, 1.365), (0.26, 1.41), (0.36, 1.49))]
    y = front(0, 1.42) - 0.12
    add("jaw", [sausage("Wrapper", lip, [0.045, 0.070, 0.088, 0.092, 0.088, 0.070, 0.045], 9), peg("White", (0.135, y, 1.465), (0.105, 0.06, 0.17), 0.022, (0, 0.10, 0), 0.85),
                peg("White", (-0.135, y, 1.465), (0.105, 0.06, 0.17), 0.022, (0, -0.10, 0), 0.85), peg("Gold", (0.25, y + 0.03, 1.455), (0.075, 0.05, 0.11), 0.016, (0, 0.2, 0), 0.85)],
        (0, front(0, 1.42), 1.52), body)
    half = laces(front)
    add("moustache", half + mirrored(half), (0, front(0, 1.72), 1.72), body)
    crown = (0.20, 0.0, 2.39)
    add("coronet", move(coronet(), crown, (math.radians(5), math.radians(15), 0)), crown, body)
    fan = wrapper_fan()
    fan.data.transform(Matrix.Translation((0.88, 0, MID)) @ Matrix.Rotation(math.radians(-13), 4, "Y") @ Matrix.Translation((-0.88, 0, -MID)))
    both("twist", [fan], (0.88, 0, MID))
    add("cape", cape(), (0, 0.55, 1.62), body)
    both("arm", [tube("Liquorice", [ARM.root, ARM.joint], 0.055, segs=8), ball("Liquorice", ARM.joint, 0.060, segs=8), ball("Wrapper", ARM.root, 0.13, (1, 1, 0.9), 8)], ARM.root)
    both("fore", [tube("Liquorice", [ARM.joint, ARM.end], 0.052, segs=8)], ARM.joint, stem="arm")
    hand = glove()
    turned = (frame(FINGERS, PALM) @ frame((0, 0, -1), (-1, 0, 0)).transposed()).to_4x4()
    for o in hand:
        o.data.transform(Matrix.Translation(ARM.end) @ turned)
    both("hand", hand, ARM.end, stem="fore")
    both("leg", [striped_leg(LEG.root, LEG.joint, 0.062, 5), ball("HumbugCream", LEG.joint, 0.064, segs=8)], LEG.root)
    both("shin", [striped_leg(LEG.joint, LEG.end, 0.060, 5)], LEG.joint, stem="leg")
    both("foot", move(boot(), LEG.end, (0, 0, math.radians(20))), LEG.end, stem="shin")
    parts["hold"] = holder(body, HOLD)
    bake(parts, humbug_clips(parts))


# ---------------------------------------------------------------- the yeti
Y_HIPS = Vector((0, 0.05, 1.0))
Y_NECK = Vector((0, -0.10, 2.25))
Y_ARM = Limb((0.90, 0.0, 2.10), (1.42, 0.10, 1.52), (1.42, -0.28, 0.98))
Y_LEG = Vector((0.47, 0.02, 0.95))
Y_FINGERS, Y_PALM = Vector((-0.05, -0.35, -0.94)).normalized(), Vector((-0.9, -0.3, 0.1)).normalized()


def paw():
    """The yeti's left hand: wrist at the origin, fingers down, palm towards -x, thumb to the front."""
    out = [ball("YetiSkin", (0, 0, -0.18), 0.23, (0.72, 1.0, 1.0), 10)]
    for y, splay in ((-0.15, -0.12), (0.0, 0.0), (0.15, 0.12)):
        out.append(sausage("YetiSkin", [(0, y, -0.30), (-0.02, y + splay * 0.5, -0.40), (-0.08, y + splay, -0.49)], [0.088, 0.092, 0.080], 6))
    out.append(sausage("YetiSkin", [(-0.03, -0.17, -0.12), (-0.07, -0.29, -0.19), (-0.11, -0.33, -0.28)], [0.085, 0.082, 0.074], 6))
    return out


def ram_horn():
    """A small curled horn on the left of the head."""
    pts, radii = [], []
    for i in range(15):
        t = i / 14
        a = math.radians(150) - t * TAU * 1.10
        q = 0.23 * (1 - 0.62 * t)
        pts.append((0.58 + 0.30 * t, -0.52 - math.cos(a) * q, 2.80 + math.sin(a) * q))
        radii.append(0.125 * (1 - 0.78 * t) * (1.0 if i % 2 else 0.84))
    return tube("Antler", pts, radii, segs=6)


def bobble_hat():
    """Knitted, red and far too small. Its base is at the origin."""
    ribs = lathe("White", [(0.20, -0.02), (0.25, -0.02), (0.27, 0.03), (0.265, 0.09), (0.24, 0.11), (0.18, 0.10)], segs=18)
    knit = lathe("Red", [(0.235, 0.08), (0.24, 0.15), (0.20, 0.25), (0.11, 0.33), (0.0, 0.35)], segs=18, sharp=80)
    knit = recolour(knit, lambda p: "White" if 18 <= p.index < 36 and p.index % 2 else "Red")
    bob = [ico("FurWhite", (0, 0, 0.42), 0.12, 2, rough=0.35)]
    return [ribs, knit] + bob


def mitten():
    """A tiny red mitten hanging from the origin."""
    return [ball("Red", (0, 0, -0.27), 0.135, (0.95, 0.60, 1.15), 10), sausage("Red", [(-0.08, 0, -0.22), (-0.16, 0, -0.27)], 0.050, 6),
            lathe("White", [(0.07, -0.16), (0.105, -0.16), (0.115, -0.12), (0.105, -0.06), (0.06, -0.05)], segs=10)]


Y_HOLD = Vector((0, -0.95, 1.20))
YETI_REST = {
    "loc": (0, 0, 0), "rot": (0, 0, 0), "spin": 0.0, "sq": 1.0, **arm_controls(Y_ARM, Y_FINGERS, Y_PALM), "grip": 0.0, "hold": 0.0,
    "foot_l": (0, 0, 0), "foot_r": (0, 0, 0), "toe_l": 0.0, "toe_r": 0.0, "head": (0, 0, 0), "nod": (0, 0, 0), "jaw": 0.0, "brow": 0.0, "fringe": 0.0,
    "hat": (0, 0, 0), "hat_rot": (0, 0, 0), "mitts": (0, 0, 0),
}


def yeti_rig(c):
    root, m, r = body_pose(c, Y_HIPS)
    back = m.inverted()
    out = {"body": root}
    left, right = pose_arms(c, out, Y_ARM, Y_FINGERS, Y_PALM, back, (0.28, 0.17))
    mid = (left + right) / 2
    out["hold"] = ((mid.lerp(right, c["hold"]) if c["hold"] >= 0 else mid.lerp(left, -c["hold"])) - Y_HOLD, STILL, ONE)
    spin = turn((0, 0, c["spin"]))
    for side, k in (("l", 1), ("r", -1)):
        # Stumpy one-piece legs: they slide in and out of the fur, and undo the body's squash to stay on the ground.
        pivot = Vector((k * Y_LEG.x, Y_LEG.y, Y_LEG.z))
        out["leg_" + side] = (back @ (spin @ (pivot + Vector(c["foot_" + side]))) - pivot, r.transposed() @ spin @ turn((c["toe_" + side], 0, 0)), tuple(1 / s for s in root[2]))
    out["head"] = (c["nod"], turn(c["head"]), ONE)
    out["jaw"] = ((0, 0, 0), turn((c["jaw"], 0, 0)), ONE)
    out["brow"] = ((0, 0, c["brow"]), turn((c["fringe"], 0, 0)), ONE)
    out["hat"] = (c["hat"], turn(c["hat_rot"]), ONE)
    out["mitts"] = ((0, 0, 0), turn(c["mitts"]), ONE)
    return out


def yeti_clips(parts):
    clips = []

    def clip(name, seconds, **tracks):
        clips.append(perform(name, seconds, parts, yeti_rig, YETI_REST, tracks))

    rest = {k: YETI_REST[k + "_l"] for k in ("hand", "point", "palm", "elbow")}
    hx, hy, hz = rest["hand"]

    # Breathes, sways, loses his train of thought and gives his head a puzzled tilt.
    clip("idle", 2.4,
         sq=lambda t: 1 + 0.022 * sin(t, 2.4), loc=lambda t: (0.05 * sin(t, 2.4), 0, 0), rot=lambda t: (0, 2.5 * sin(t, 2.4), 0),
         head=[(0, (0, 0, 0)), (0.45, (2, 3, 12)), (0.95, (2, 3, 12)), (1.20, (-4, -15, -6), "over"), (1.95, (-3, -14, -5)), (2.4, (0, 0, 0))],
         jaw=[(0, 0.0), (1.0, 2.0), (1.22, 11.0), (1.90, 8.0), (2.10, 0.0)], brow=[(0, 0.0), (0.40, 0.0), (0.47, -0.10), (0.56, 0.0), (1.05, 0.0), (1.22, 0.06, "over"), (1.95, 0.05), (2.15, 0.0)],
         hand_l=lambda t: (hx + 0.05 * sin(t, 2.4, -0.1), hy + 0.04 * sin(t, 2.4, 0.2), hz + 0.02 * sin(t, 2.4)), hand_r=lambda t: (-hx + 0.05 * sin(t, 2.4, -0.1), hy + 0.04 * sin(t, 2.4, 0.4), hz + 0.02 * sin(t, 2.4)),
         hat_rot=lambda t: (0, 4 * sin(t, 2.4, -0.1), 0), mitts=lambda t: (3 * sin(t, 1.2), -4 * sin(t, 2.4, -0.1), 0))

    # Heavy walk on the spot. The left foot lands at 0.0, the right at 0.6.
    def tread(t):
        u = ((t % 1.2) - 0.08) / 0.52
        z = at([(0.0, 0.0), (0.55, 0.50, "out"), (0.70, 0.50), (1.0, 0.0, "in")], u) if 0 < u < 1 else 0.0
        return (0, -0.34 * z, z)
    half = lambda keys: lambda t: at(keys, t % 0.6)
    clip("stomp", 1.2,
         foot_r=tread, foot_l=lambda t: tread(t + 0.6), toe_r=lambda t: -24 * tread(t)[2], toe_l=lambda t: -24 * tread(t + 0.6)[2],
         loc=lambda t: (0.13 * sin(t - 0.05, 1.2), 0, at([(0.0, -0.02), (0.07, -0.16, "out"), (0.22, 0.0), (0.42, 0.07), (0.6, -0.02, "in")], t % 0.6)),
         sq=half([(0.0, 1.0), (0.07, 0.92, "out"), (0.20, 1.03), (0.42, 1.03), (0.6, 1.0)]), rot=lambda t: (6, 8 * sin(t - 0.05, 1.2), -9 * sin(t, 1.2)),
         hand_l=lambda t: (hx - 0.05, hy - 0.10 - 0.42 * sin(t, 1.2), hz + 0.14 + 0.12 * abs(sin(t, 1.2))), hand_r=lambda t: (-hx + 0.05, hy - 0.10 + 0.42 * sin(t, 1.2), hz + 0.14 + 0.12 * abs(sin(t, 1.2))),
         head=lambda t: (at([(0, -3.0), (0.10, 8.0), (0.30, -4.0), (0.6, -3.0)], t % 0.6), -5 * sin(t, 1.2), 7 * sin(t, 1.2)), jaw=half([(0, 2.0), (0.09, 13.0, "out"), (0.30, 3.0), (0.6, 2.0)]),
         brow=half([(0, 0.0), (0.09, -0.05), (0.25, 0.03), (0.6, 0.0)]), hat=half([(0, (0, 0, 0)), (0.06, (0, 0, 0)), (0.18, (0, 0, 0.12), "out"), (0.32, (0, 0, 0), "in"), (0.6, (0, 0, 0))]),
         hat_rot=lambda t: (0, 8 * sin(t - 0.1, 1.2), 0), mitts=lambda t: (12 * sin(t, 0.6, 0.3), 12 * sin(t - 0.12, 1.2), 0))

    # A deep breath, then everything he has.
    rage = lambda t: bump(t, 0.55, 1.55) ** 0.5
    clip("roar", 2.0,
         loc=[(0, (0, 0, 0)), (0.42, (0, 0.18, 0.03), "out"), (0.62, (0, -0.30, -0.06), "in"), (0.74, (0, -0.24, 0)), (1.46, (0, -0.24, 0)), (1.72, (0, 0.03, 0)), (2.0, (0, 0, 0))],
         rot=[(0, (0, 0, 0)), (0.42, (-13, 0, 0), "out"), (0.62, (19, 0, 0), "in"), (0.76, (14, 0, 0)), (1.46, (15, 0, 0)), (1.74, (-4, 0, 0)), (2.0, (0, 0, 0))],
         sq=lambda t: at([(0, 1.0), (0.42, 1.08), (0.62, 0.95), (0.76, 1.02), (1.46, 1.0), (1.62, 0.96), (1.82, 1.02), (2.0, 1.0)], t) + 0.012 * sin(t, 0.10) * rage(t),
         head=lambda t: tuple(a + b for a, b in zip(at([(0, (0, 0, 0)), (0.42, (-16, 0, 0)), (0.62, (-14, 0, 0), "in"), (1.46, (-13, 0, 0)), (1.70, (5, 0, 0)), (2.0, (0, 0, 0))], t), (0, 2.5 * sin(t, 0.13) * rage(t), 9 * sin(t, 0.62) * rage(t)))),
         jaw=lambda t: at([(0, 0.0), (0.30, 7.0), (0.44, 0.0), (0.64, 47.0, "over"), (1.44, 42.0), (1.58, 0.0, "in"), (1.66, 6.0), (1.8, 0.0)], t) + 3 * sin(t, 0.10) * rage(t),
         brow=[(0, 0.0), (0.42, 0.06), (0.64, 0.05), (1.46, 0.05), (1.62, -0.06), (1.85, 0.0)], fringe=lambda t: at([(0, 0.0), (0.42, 7.0), (0.66, -30.0, "over"), (1.44, -26.0), (1.64, 6.0), (1.9, 0.0)], t) + 4 * sin(t, 0.12) * rage(t),
         hands=[(0, rest["hand"]), (0.42, (1.42, -0.12, 1.45)), (0.64, (1.62, -0.62, 2.92), "over"), (1.46, (1.60, -0.62, 2.88)), (2.0, rest["hand"])],
         points=[(0, rest["point"]), (0.42, (0.1, -0.5, -0.85)), (0.64, (0.30, -0.35, 1)), (1.46, (0.30, -0.35, 1)), (2.0, rest["point"])], palms=[(0, rest["palm"]), (0.64, (-0.25, -1, -0.2)), (1.46, (-0.25, -1, -0.2)), (2.0, rest["palm"])],
         elbows=[(0, rest["elbow"]), (0.64, (1, 0.2, -0.7)), (1.46, (1, 0.2, -0.7)), (2.0, rest["elbow"])],
         hat=[(0, (0, 0, 0)), (0.58, (0, 0, 0)), (0.74, (0, 0.04, 0.24), "out"), (0.92, (0, 0, 0), "in"), (1.0, (0, 0, 0.05), "out"), (1.08, (0, 0, 0), "in")], hat_rot=lambda t: (at([(0, 0.0), (0.42, 8.0), (0.74, -18.0), (0.92, 0.0)], t), 6 * sin(t, 0.13) * rage(t), 0),
         mitts=lambda t: (at([(0, 0.0), (0.42, 14.0), (0.64, -30.0), (0.84, 10.0), (1.0, -4.0), (1.5, 0.0), (1.75, 12.0), (2.0, 0.0)], t), 5 * sin(t, 0.2) * rage(t), 0))

    # Scoops with both hands, heaves it overhead and hurls it at 0.9.
    clip("throw", 1.6,
         loc=[(0, (0, 0, 0)), (0.34, (0, -0.10, -0.24)), (0.42, (0, -0.10, -0.27)), (0.64, (0, 0.10, 0.06), "out"), (0.76, (0, 0.17, 0.02)), (0.90, (0, -0.22, -0.05), "in"), (1.04, (0, -0.30, -0.16), "out"), (1.32, (0, 0.04, 0.03)), (1.6, (0, 0, 0))],
         rot=[(0, (0, 0, 0)), (0.34, (37, 0, 0)), (0.42, (39, 0, 0)), (0.64, (-9, 0, 0), "out"), (0.76, (-17, 0, 0)), (0.90, (13, 0, 0), "in"), (1.04, (29, 0, 0), "out"), (1.32, (-5, 0, 0)), (1.6, (0, 0, 0))],
         sq=[(0, 1.0), (0.34, 0.93), (0.60, 1.08), (0.76, 0.97), (0.88, 1.06), (1.04, 0.93), (1.30, 1.03), (1.6, 1.0)],
         hands=[(0, rest["hand"]), (0.30, (0.62, -1.02, 1.18)), (0.42, (0.36, -1.16, 1.22)), (0.64, (0.44, -0.20, 3.28), "out"), (0.76, (0.44, 0.10, 3.26)), (0.90, (0.42, -0.86, 3.08), "in"), (1.04, (0.48, -1.20, 1.90), "out"), (1.6, rest["hand"])],
         points=[(0, rest["point"]), (0.30, (-0.3, -0.7, -0.7)), (0.42, (-0.45, -0.8, -0.3)), (0.64, (-0.15, -0.1, 1)), (0.76, (-0.15, 0.3, 1)), (0.90, (0, -0.55, 0.85)), (1.04, (0, -0.8, -0.6)), (1.6, rest["point"])],
         palms=[(0, rest["palm"]), (0.30, (-0.8, 0.1, 0.5)), (0.42, (-0.7, 0.2, 0.7)), (0.64, (-1, 0, 0.1)), (0.76, (-1, -0.1, 0.1)), (0.90, (-0.6, -0.7, -0.4)), (1.04, (-0.2, 0.4, -0.9)), (1.6, rest["palm"])],
         elbows=[(0, rest["elbow"]), (0.40, (1, 0.5, 0.1)), (0.64, (1, -0.1, 0.1)), (0.90, (1, 0.1, -0.2)), (1.6, rest["elbow"])],
         foot_l=[(0, (0, 0, 0)), (0.62, (0, 0, 0)), (0.78, (0, -0.16, 0.34), "out"), (0.92, (0, -0.34, 0), "in"), (1.28, (0, -0.34, 0)), (1.42, (0, -0.16, 0.12)), (1.56, (0, 0, 0))], toe_l=[(0, 0.0), (0.62, 0.0), (0.78, -14.0), (0.92, 0.0)],
         head=[(0, (0, 0, 0)), (0.34, (-10, 0, 0)), (0.44, (-6, 0, 0)), (0.70, (-10, 0, 0)), (0.90, (-13, 0, 0)), (1.04, (-20, 0, 0)), (1.35, (4, 0, 0)), (1.6, (0, 0, 0))], jaw=[(0, 0.0), (0.42, 6.0), (0.60, 2.0), (0.78, 8.0), (0.92, 34.0), (1.10, 26.0), (1.35, 4.0), (1.6, 0.0)],
         brow=[(0, 0.0), (0.42, -0.05), (0.76, 0.04), (0.92, -0.05), (1.3, 0.05), (1.6, 0.0)], fringe=[(0, 0.0), (0.70, 8.0), (0.94, -22.0), (1.2, 6.0), (1.5, 0.0)],
         hat=[(0, (0, 0, 0)), (0.90, (0, 0, 0)), (1.06, (0, -0.02, 0.16), "out"), (1.20, (0, 0, 0), "in")], hat_rot=[(0, (0, 0, 0)), (0.40, (6, 0, 0)), (0.76, (-8, 0, 0)), (1.04, (12, 0, 0)), (1.35, (-4, 0, 0)), (1.6, (0, 0, 0))],
         mitts=[(0, (0, 0, 0)), (0.38, (-34, 0, 0)), (0.68, (14, 0, 0)), (0.90, (-12, 0, 0)), (1.06, (-34, 0, 0)), (1.32, (10, 0, 0)), (1.6, (0, 0, 0))])

    # Claps at 0.36, 0.62, 0.88 and 1.14, bouncing on each one.
    beat = lambda t: math.cos(TAU * (t - 0.36) / 0.26)
    glee = lambda t: at([(0, 0.0), (0.24, 1.0), (1.20, 1.0), (1.6, 0.0)], t)
    clip("happy", 1.6,
         hand_l=lambda t: blend(rest["hand"], blend((0.80, -1.06, 1.50), (0.17, -1.26, 1.58), (1 + math.tanh(2 * beat(t)) / math.tanh(2)) / 2), glee(t)), hand_r=lambda t: flip(blend(rest["hand"], blend((0.80, -1.06, 1.50), (0.17, -1.26, 1.58), (1 + math.tanh(2 * beat(t)) / math.tanh(2)) / 2), glee(t))),
         points=lambda t: blend(rest["point"], (-0.05, -0.65, 0.75), glee(t)), palms=lambda t: blend(rest["palm"], (-1, 0, 0), glee(t)), elbows=lambda t: blend(rest["elbow"], (1, 0.1, -0.7), glee(t)),
         loc=lambda t: (0.06 * sin(t - 0.36, 0.52) * glee(t), 0, (0.06 - 0.07 * beat(t)) * glee(t)), sq=lambda t: 1 - 0.045 * beat(t) * glee(t), rot=lambda t: (-3 * glee(t), 6 * sin(t - 0.36, 0.52) * glee(t), 0),
         foot_l=lambda t: (0, 0, 0.17 * max(0.0, sin(t - 0.36, 0.52)) * glee(t)), foot_r=lambda t: (0, 0, 0.17 * max(0.0, -sin(t - 0.36, 0.52)) * glee(t)),
         head=lambda t: tuple(v * glee(t) for v in (-6 + 4 * beat(t), 11 * sin(t - 0.40, 0.52), 0)), jaw=lambda t: (17 + 6 * beat(t)) * glee(t), brow=lambda t: 0.07 * glee(t), fringe=lambda t: (-6 + 7 * beat(t - 0.05)) * glee(t),
         hat=lambda t: (0, 0, 0.09 * max(0.0, -beat(t - 0.04)) * glee(t)), hat_rot=lambda t: (0, 9 * sin(t - 0.44, 0.52) * glee(t), 0), mitts=lambda t: (10 * beat(t - 0.08) * glee(t), 10 * sin(t - 0.44, 0.52) * glee(t), 0))

    # Starts and ends hidden below the floor. The hands grab a ledge at z = 1.8, 0.9 in front of him.
    sink = [(0, -3.9), (0.28, -1.22, "out"), (0.44, -1.26), (0.68, -0.50, "over"), (1.62, -0.52), (1.72, -0.44, "out"), (2.0, -3.9, "in")]
    clip("peek", 2.0,
         loc=lambda t: (0, 0, at(sink, t)), foots=lambda t: (0, 0, at(sink, t)), grip=1.0, hands=[(0, (1.18, -0.70, 1.96)), (1.70, (1.18, -0.70, 1.96)), (2.0, (1.18, -0.60, 1.80))], points=(-0.05, -1, -0.5), palms=(0.0, 0.45, -0.9), elbows=(0.9, 0.4, -0.8),
         sq=[(0, 1.10), (0.32, 1.0), (0.46, 0.95), (0.66, 1.05), (0.80, 1.0), (1.72, 1.03), (2.0, 1.10)], rot=[(0, (0, 0, 0)), (0.70, (3, 0, 0)), (0.84, (3, 3, 8)), (1.10, (3, 3, 8)), (1.28, (3, -3, -8)), (1.50, (3, -3, -8)), (1.64, (0, 0, 0))],
         head=[(0, (0, 0, 0)), (0.68, (-4, 0, 0)), (0.82, (-9, 6, 27), "out"), (1.12, (-9, 6, 27)), (1.28, (-9, -6, -27), "out"), (1.52, (-9, -6, -27)), (1.64, (-6, 0, 0), "over"), (2.0, (0, 0, 0))], jaw=[(0, 0.0), (1.56, 0.0), (1.66, 18.0, "over"), (2.0, 6.0)],
         brow=[(0, 0.0), (0.68, 0.08), (1.17, 0.08), (1.22, -0.05), (1.28, 0.08), (1.56, 0.08), (1.66, 0.14, "over"), (2.0, 0.05)], hat=[(0, (0, 0, 0)), (0.68, (0, 0, 0)), (0.80, (0, 0, 0.08), "out"), (0.92, (0, 0, 0), "in"), (1.72, (0, 0, 0)), (1.88, (0, 0, 0.30)), (2.0, (0, 0, 0.12))], hat_rot=[(0, (0, 0, 0)), (0.86, (0, -8, 0)), (1.1, (0, 0, 0)), (1.32, (0, 8, 0)), (1.6, (0, 0, 0))])

    # Arms in the air, side to side, one enormous foot at a time.
    clip("dance", 1.6,
         loc=lambda t: (-0.15 * sin(t, 0.8), 0, -0.05 + 0.10 * abs(sin(t, 0.8))), sq=lambda t: 1 - 0.05 * math.cos(TAU * t / 0.4), rot=lambda t: (0, -9 * sin(t, 0.8), 10 * sin(t, 1.6)),
         foot_l=lambda t: (0.10 * max(0.0, sin(t, 0.8)), 0, 0.34 * max(0.0, sin(t, 0.8)) ** 0.8), foot_r=lambda t: (-0.10 * max(0.0, -sin(t, 0.8)), 0, 0.34 * max(0.0, -sin(t, 0.8)) ** 0.8), toe_l=lambda t: -14 * max(0.0, sin(t, 0.8)), toe_r=lambda t: -14 * max(0.0, -sin(t, 0.8)),
         hand_l=lambda t: (1.12 - 0.36 * sin(t - 0.05, 0.8), -0.55, 2.92 + 0.12 * sin(t, 0.8)), hand_r=lambda t: (-1.12 - 0.36 * sin(t - 0.05, 0.8), -0.55, 2.92 - 0.12 * sin(t, 0.8)), point_l=lambda t: (-0.55 * sin(t - 0.10, 0.8), -0.1, 1), point_r=lambda t: (-0.55 * sin(t - 0.10, 0.8), -0.1, 1),
         palms=(-0.35, -0.9, 0), elbows=(1, 0.1, -0.6), head=lambda t: (-5 + 5 * math.cos(TAU * t / 0.4), 12 * sin(t - 0.06, 0.8), 0), jaw=lambda t: 13 + 8 * math.cos(TAU * t / 0.4), brow=lambda t: 0.05 + 0.03 * math.cos(TAU * t / 0.4), fringe=lambda t: -4 + 7 * math.cos(TAU * (t - 0.05) / 0.4),
         hat=lambda t: (0, 0, 0.10 * max(0.0, math.cos(TAU * (t - 0.16) / 0.4))), hat_rot=lambda t: (0, 10 * sin(t - 0.12, 0.8), 0), mitts=lambda t: (9 * sin(t, 0.4), 16 * sin(t - 0.10, 0.8), 0))

    # Keep a clip that starts at rest last: the exporter saves its first pose as the model's default pose.
    flap = lambda t: sin(t - 0.36, 0.40) * at([(0.30, 0.0), (0.42, 1.0), (1.14, 1.0), (1.28, 0.0)], t)
    clip("wave", 1.6,
         hand_r=lambda t: (at([(0, -hx), (0.16, -1.36), (0.40, -1.52, "over"), (1.20, -1.52), (1.6, -hx)], t) + 0.27 * flap(t), at([(0, hy), (0.40, -0.48), (1.20, -0.48), (1.6, hy)], t), at([(0, hz), (0.16, 0.90), (0.40, 2.98, "over"), (1.20, 2.98), (1.6, hz)], t) - 0.05 * abs(flap(t))),
         point_r=lambda t: blend(flip(rest["point"]), (0.45 * flap(t), -0.15, 1), at([(0.12, 0.0), (0.38, 1.0), (1.22, 1.0), (1.54, 0.0)], t)), palm_r=[(0, flip(rest["palm"])), (0.38, (0.1, -1, -0.1)), (1.22, (0.1, -1, -0.1)), (1.6, flip(rest["palm"]))], elbow_r=[(0, flip(rest["elbow"])), (0.40, (-1, 0.1, -0.6)), (1.22, (-1, 0.1, -0.6)), (1.6, flip(rest["elbow"]))],
         rot=lambda t: (0, at([(0, 0.0), (0.16, -3.0), (0.42, 6.0, "over"), (1.20, 6.0), (1.6, 0.0)], t) + 1.5 * flap(t), 0), loc=[(0, (0, 0, 0)), (0.16, (0, 0, -0.08)), (0.42, (0.07, 0, 0.02), "over"), (1.20, (0.07, 0, 0)), (1.6, (0, 0, 0))], sq=[(0, 1.0), (0.16, 0.95), (0.40, 1.04, "over"), (1.2, 1.01), (1.42, 0.98), (1.6, 1.0)],
         head=lambda t: (at([(0, 0.0), (0.42, -5.0), (1.2, -5.0), (1.6, 0.0)], t), at([(0, 0.0), (0.42, 13.0, "over"), (1.2, 13.0), (1.6, 0.0)], t) + 2 * flap(t), 0), jaw=[(0, 0.0), (0.42, 16.0, "over"), (1.2, 14.0), (1.45, 0.0)], brow=[(0, 0.0), (0.40, 0.07, "over"), (1.2, 0.06), (1.5, 0.0)],
         hat_rot=lambda t: (0, 5 * flap(t - 0.05), 0), mitts=lambda t: (0, -6 * flap(t - 0.08), 0), foot_r=[(0, (0, 0, 0)), (0.20, (0, 0, 0)), (0.36, (0, 0, 0.10)), (0.50, (0, 0, 0))])
    return clips


@asset("dynamic")
def yeti():
    """Enormous, dim and lovable."""
    trunk, hump = ((0, 0.08, 1.48), (1.06, 0.84, 0.92)), ((0, 0.12, 2.06), (0.92, 0.70, 0.56))
    fur = shag(*trunk, (-48, -24, 0, 26), 0.60, 0.225) + shag(*hump, (-8, 24, 54), 0.54, 0.215)
    body = part("body", [ball("YetiFur", trunk[0], 1.0, trunk[1], 14), ball("YetiFur", hump[0], 1.0, hump[1], 12), tufts("YetiFur", fur)], Y_HIPS)
    parts = {"body": body}

    def add(name, objs, pivot, parent):
        parts[name] = part(name, objs, pivot, parent)

    def both(name, objs, pivot, stem=None):
        other = mirrored(objs)
        p = Vector(pivot)
        add(name + "_l", objs, p, parts[stem + "_l"] if stem else body)
        add(name + "_r", other, (-p.x, p.y, p.z), parts[stem + "_r"] if stem else body)

    skull = ((0, -0.36, 2.52), (0.64, 0.56, 0.55))
    skin = slim(clay([ball("YetiSkin", (0, -0.62, 2.50), 0.46, (1.04, 0.78, 0.92)), ball("YetiSkin", (0, -0.86, 2.36), 0.34, (1.28, 0.80, 0.52)),
                      ball("YetiSkin", (0.27, -0.84, 2.42), 0.17), ball("YetiSkin", (-0.27, -0.84, 2.42), 0.17)], 0.05), 560)
    mane = shag(*skull, (-15, 14, 42, 70), 0.42, 0.170, keep=lambda p: p.y > -0.62 or p.z > 2.86)
    face = [ball("IceDeep", (0, -1.13, 2.48), 0.125, (1.25, 0.75, 0.80), 10)]
    for s in (-1, 1):
        c = Vector((s * 0.150, -0.97, 2.66))
        face += [eyeball(c, 0.105, 12), dome("Coal", c, 0.109, 34, -4 - 4 * s, -s * 12, 10, 2), dome("White", c, 0.113, 10, 14, -s * 12 + 14, 6, 1)]
    horns = [ram_horn()]
    head = part("head", [ball("YetiFur", skull[0], 1.0, skull[1], 12), skin, tufts("YetiFur", mane), face, horns, mirrored(horns)], Y_NECK, body)
    parts["head"] = head
    fringe = [(Vector((x + rng.uniform(-0.03, 0.03), -0.64 - 0.20 * math.cos(x * 2) - 0.05 * (i % 2), 3.02 - 0.12 * abs(x))), Vector((x * 0.9 + rng.uniform(-0.12, 0.12), -0.42, -0.62)), Vector((0, -1, 0.5)),
               rng.uniform(0.30, 0.47), rng.uniform(0.10, 0.135)) for i, x in enumerate((-0.48, -0.37, -0.26, -0.15, -0.04, 0.07, 0.18, 0.29, 0.40, 0.50))]
    add("brow", [tufts("YetiFur", fringe, curl=0.12)], (0, -0.70, 2.95), head)
    bowl = lathe("YetiSkin", [(0.0, -0.25), (0.20, -0.235), (0.37, -0.16), (0.455, -0.02), (0.44, 0.03), (0.38, 0.0), (0.26, -0.10), (0.0, -0.13)], segs=20, sharp=80)
    recolour(bowl, lambda p: "RedDark" if p.index >= 4 * 20 + 20 else "YetiSkin")
    move(bowl, (0, -0.80, 2.24), scale=(1, 0.80, 1))
    beard = [(Vector((x, -1.02 + abs(x) * 0.35, 2.10 + abs(x) * 0.12)), Vector((x * 0.3, -0.05, -1)), Vector((0, -1, 0)), rng.uniform(0.26, 0.34), 0.115) for x in (-0.40, -0.24, -0.08, 0.08, 0.24, 0.40)]
    tusks = [cone("Cream", (s * 0.21, -1.06, 2.36), 0.062, 0.25, 9, (0.08, s * 0.10, 0), 0.018) for s in (-1, 1)]
    add("jaw", [bowl, ball("CandyPink", (0, -0.84, 2.17), 0.19, (1.05, 1.15, 0.42), 12), tufts("YetiFur", beard), tusks], (0, -0.42, 2.28), head)
    crown = (0.06, -0.40, 3.03)
    add("hat", move(bobble_hat(), crown, (math.radians(8), math.radians(14), 0)), crown, head)
    both("arm", [sausage("YetiFur", [Y_ARM.root, Y_ARM.joint], [0.27, 0.23], 10), tufts("YetiFur", shag_limb(Y_ARM.root, Y_ARM.joint, 0.29, 0.25, (0.0, 0.48), 6, 0.52, 0.190))], Y_ARM.root)
    both("fore", [sausage("YetiFur", [Y_ARM.joint, Y_ARM.end], [0.23, 0.17], 10), tufts("YetiFur", shag_limb(Y_ARM.joint, Y_ARM.end, 0.25, 0.20, (0.0, 0.48), 6, 0.44, 0.170))], Y_ARM.joint, "arm")
    hand = paw()
    turned = (frame(Y_FINGERS, Y_PALM) @ frame((0, 0, -1), (-1, 0, 0)).transposed()).to_4x4()
    for o in hand:
        o.data.transform(Matrix.Translation(Y_ARM.end) @ turned)
    both("hand", hand, Y_ARM.end, "fore")
    x = Y_LEG.x
    leg = [sausage("YetiFur", [Y_LEG, (x + 0.03, 0.0, 0.38)], [0.38, 0.30], 12), tufts("YetiFur", shag_limb(Y_LEG, (x + 0.03, 0, 0.30), 0.40, 0.32, (0.42,), 9, 0.44, 0.190)),
           ball("YetiSkin", (x + 0.05, -0.16, 0.13), 0.30, (1.0, 1.32, 0.46), 12)]
    leg += [ball("YetiSkin", (x + 0.05 + d, -0.52 + abs(d) * 0.45, 0.115), 0.125, (1, 1.05, 0.90), 7) for d in (-0.19, 0.0, 0.19)]
    both("leg", leg, Y_LEG)
    string = [tube("Red", [(s * 0.62, -0.60, 2.14), (s * 0.50, -0.86, 1.98), (s * 0.42, -0.98, 1.80)], 0.024, segs=5) for s in (-1, 1)]
    left = mitten()
    right = mirrored(left)
    add("mitts", [string, move(left, (0.42, -1.0, 1.84), (0, 0.10, 0.15)), move(right, (-0.42, -1.0, 1.84), (0, -0.10, -0.15))], (0, -0.75, 2.10), body)
    parts["hold"] = holder(body, Y_HOLD)
    bake(parts, yeti_clips(parts))


if __name__ == "__main__":
    main()
