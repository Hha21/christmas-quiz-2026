"""Santa, his sleigh team, and the little people and animals. See festive_lib.main() for the command line."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import festive_lib as kit  # noqa: E402
from festive_lib import *  # noqa: E402,F403

FPS = 30
BLUSH = {"SkinA": "#ee8a74", "SkinB": "#b9583f", "SkinC": "#7a3327"}
ZERO = 0.001


# ---------------------------------------------------------------- shapes
def warp(objs, fn):
    """Push every vertex through a function."""
    for o in flatten([objs]):
        for v in o.data.vertices:
            v.co = fn(v.co)
    return objs


def plain(objs, kind="Satin"):
    """One material for everything that does not glow. Colour lives in the vertices, so crowds stay cheap to draw."""
    out = list(flatten([objs]))
    for o in out:
        if any(m.name != "Glow" for m in o.data.materials):
            o.data.materials.clear()
            o.data.materials.append(material(kind))
            o.data.polygons.foreach_set("material_index", np.zeros(len(o.data.polygons), dtype=np.int32))
    return out


def smooth_path(points, times=2):
    """Catmull-Rom through the points."""
    p = [Vector(q) for q in points]
    out = []
    for i in range(len(p) - 1):
        a, b, c, d = p[max(i - 1, 0)], p[i], p[i + 1], p[min(i + 2, len(p) - 1)]
        for k in range(times):
            t = k / times
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [p[-1]]


def fur_ring(loc, rx, ry, r, n=22, segs=7, m="FurWhite", rot=(0, 0, 0), lump=0.15):
    """A thick, tufty ring of fur."""
    pts = [(math.cos(TAU * i / n) * rx, math.sin(TAU * i / n) * ry, 0) for i in range(n)]
    radii = [r * (1 + lump * (1 if i % 2 else -1) * rng.uniform(0.5, 1.3)) for i in range(n)]
    return move(tube(m, pts, radii, True, segs), loc, rot)[0]


def swirl(m, centre, size, turns, r, side=None, flip=1, start=0.0, n=14, segs=6, inner=0.18):
    """A flat curl. It lies in the x-z plane, or in the y-z plane when side is given (its x position)."""
    pts = []
    for i in range(n + 1):
        k = i / n
        a, rad = start + flip * TAU * turns * k, size * (1 - (1 - inner) * k)
        u, w = math.cos(a) * rad, math.sin(a) * rad
        pts.append((centre[0] + u, centre[1], centre[2] + w) if side is None else (side, centre[1] + u, centre[2] + w))
    return tube(m, pts, r, segs=segs, r_end=r * 0.65)


def aimed(objs, origin, direction):
    """Shapes modelled hanging down from the origin (-z), turned to hang along a direction instead."""
    turn = Vector((0, 0, -1)).rotation_difference(Vector(direction).normalized()).to_matrix().to_4x4()
    for o in flatten([objs]):
        o.data.transform(Matrix.Translation(origin) @ turn)
    return list(flatten([objs]))


class Shell:
    """A round body that knows where its own surface is, so trims and buttons can sit exactly on it."""

    def __init__(self, profile, depth=0.9, belly=0.0, belly_z=1.0, belly_w=0.3, fold=0.0, fold_z=0.6, folds=7):
        self.profile, self.depth, self.belly, self.belly_z, self.belly_w = profile, depth, belly, belly_z, belly_w
        self.fold, self.fold_z, self.folds = fold, fold_z, folds
        self.low = min(z for _, z in profile)

    def fix(self, v):
        a = math.atan2(v.x, -v.y)
        k = 1 + self.fold * math.cos(self.folds * a) * max(0.0, min(1.0, (self.fold_z - v.z) / max(0.01, self.fold_z - self.low)))
        push = self.belly * math.exp(-((v.z - self.belly_z) / self.belly_w) ** 2) * max(0.0, math.cos(a)) * min(1.0, math.hypot(v.x, v.y) * 4)
        return Vector((v.x * k, v.y * k * self.depth - push, v.z))

    def at(self, a, z, out=0.0):
        """A point on the surface. a is the angle from the front (radians, positive towards +x)."""
        ring = [(r, h) for r, h in self.profile if r > 0.001]
        r = float(np.interp(z, [h for _, h in ring], [r for r, _ in ring])) + out
        return self.fix(Vector((r * math.sin(a), -r * math.cos(a), z)))

    def mesh(self, m, segs=20):
        return warp(lathe(m, self.profile, segs=segs, sharp=62), self.fix)

    def ring(self, m, z, r, out=0.0, n=22, segs=7, lump=0.0):
        radii = [r * (1 + lump * (1 if i % 2 else -1) * rng.uniform(0.5, 1.3)) for i in range(n)]
        return tube(m, [self.at(TAU * i / n, z, out) for i in range(n)], radii, True, segs)

    def band(self, m, z0, z1, out=0.03, segs=22):
        ring = [(r, h) for r, h in self.profile if r > 0.001]
        rad = [float(np.interp(z, [h for _, h in ring], [r for r, _ in ring])) for z in (z0, z1)]
        return warp(lathe(m, [(rad[0] - 0.02, z0), (rad[0] + out, z0 + 0.008), (rad[1] + out, z1 - 0.008), (rad[1] - 0.02, z1)], segs=segs, sharp=50), self.fix)

    def strip(self, m, a, z0, z1, r, n=9, segs=7, lump=0.0, out=0.0):
        radii = [r * (1 + lump * (1 if i % 2 else -1) * rng.uniform(0.5, 1.3)) for i in range(n)]
        return tube(m, [self.at(a, z0 + (z1 - z0) * i / (n - 1), out) for i in range(n)], radii, segs=segs)


def dot(m, loc, r, scale=(1, 1, 1), u=6, v=4, rot=(0, 0, 0)):
    """A ball with as few faces as you like (u round, v from top to bottom)."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    for q in bm.verts:
        q.co = Vector((q.co.x * scale[0], q.co.y * scale[1], q.co.z * scale[2]))
    return from_bmesh(bm, m, loc, rot, sharp=89)


def spangle(m, loc, r, turn):
    """A flat four-pointed star, for embroidery."""
    pts = [((r if i % 2 == 0 else r * 0.42) * math.sin(TAU * i / 8), (r if i % 2 == 0 else r * 0.42) * math.cos(TAU * i / 8)) for i in range(8)]
    return prism(m, pts, 0.04, loc, (0, 0, turn), 0)


def badge(m, loc, r, depth, rot=(0, 0, 0)):
    """A five-pointed star without the costly bevels, domed towards its middle."""
    bm = bmesh.new()
    rim = [bm.verts.new(((r if i % 2 == 0 else r * 0.5) * math.sin(TAU * i / 10), 0, (r if i % 2 == 0 else r * 0.5) * math.cos(TAU * i / 10))) for i in range(10)]
    for y in (-depth, depth * 0.4):
        c = bm.verts.new((0, y, 0))
        for i in range(10):
            bm.faces.new((rim[i], rim[(i + 1) % 10], c))
    return from_bmesh(bm, m, loc, rot, sharp=20)


def eyes(x, y, z, r, segs=8):
    out = [dot("Coal", (s * x, y, z), r, (0.95, 0.6, 1.2), segs, max(4, segs * 2 // 3)) for s in (-1, 1)]
    return out + [ico("White", (s * x - r * 0.3, y - r * 0.52, z + r * 0.45), r * 0.32, 1) for s in (-1, 1)]


def present(size=0.32, box_="Blue", ribbon="Gold", loc=(0, 0, 0), turn=0.0, cheap=False):
    """A wrapped present standing on loc."""
    s = size
    out = [box(box_, (0, 0, s / 2), (s, s, s), 0 if cheap else 0.03)]
    out += [box(ribbon, (0, 0, s / 2), (s * 0.2, s * 1.04, s * 1.04), 0), box(ribbon, (0, 0, s / 2), (s * 1.04, s * 0.2, s * 1.04), 0)]
    out += [dot(ribbon, (k * s * 0.2, 0, s * 1.12), s * 0.2, (1.15, 0.55, 0.75), 7, 5, (0, -k * 0.5, 0)) for k in (-1, 1)]
    return move(out, loc, (0, 0, turn))


# ---------------------------------------------------------------- movement
def S(p, k=1, shift=0.0):
    return math.sin(TAU * (p * k + shift))


def bump(p, a, b):
    """0 outside a..b, rising smoothly to 1 in the middle."""
    return math.sin(math.pi * (p - a) / (b - a)) ** 2 if a < p < b else 0.0


def hold(p, a, b, c, d):
    """Rises between a and b, stays at 1, falls between c and d."""
    up, down = min(1, max(0, (p - a) / (b - a))), min(1, max(0, (p - c) / (d - c)))
    return up * up * (3 - 2 * up) * (1 - down * down * (3 - 2 * down))


def pose(rot=(0, 0, 0), loc=(0, 0, 0), scale=1.0):
    q = rot.to_quaternion() if isinstance(rot, Matrix) else Euler([math.radians(a) for a in rot]).to_quaternion()
    return np.array([*q, *loc, *((scale,) * 3 if isinstance(scale, (int, float)) else scale)], dtype=float)


def between(keys, length):
    """Turn [(seconds, rot, loc, scale), ...] into a smooth function of the phase, with no overshoot of its own."""
    keys = [(k[0], pose(*k[1:])) for k in keys]
    if keys[0][0] > 0:
        keys.insert(0, (0.0, keys[0][1]))
    if keys[-1][0] < length - 1e-6:
        keys.append((length, keys[0][1].copy()))
    for (_, a), (_, b) in zip(keys, keys[1:]):
        if a[:4].dot(b[:4]) < 0:
            b[:4] *= -1
    t = np.array([k[0] for k in keys])
    v = np.array([k[1] for k in keys])
    step = np.diff(v, axis=0) / np.diff(t)[:, None]
    slope = np.zeros_like(v)
    for i in range(1, len(t) - 1):
        same = step[i - 1] * step[i] > 0
        slope[i] = np.where(same, 2 * step[i - 1] * step[i] / np.where(same, step[i - 1] + step[i], 1), 0)

    def at(p):
        s = min(max(p * length, 0), length)
        i = min(int(np.searchsorted(t, s, side="right")) - 1, len(t) - 2)
        h = t[i + 1] - t[i]
        u = (s - t[i]) / h
        return ((2 * u ** 3 - 3 * u ** 2 + 1) * v[i] + (u ** 3 - 2 * u ** 2 + u) * h * slope[i]
                + (3 * u ** 2 - 2 * u ** 3) * v[i + 1] + (u ** 3 - u ** 2) * h * slope[i + 1])
    return at


def act(name, length, parts, moves):
    """Add one clip. moves[part] is a list of (seconds, rot, loc, scale) keys, or a function of the phase 0..1 that
    returns pose(...). Every part is keyed in every clip and never perfectly still, so an importer cannot drop its
    track and leave a limb stuck where the previous clip put it."""
    frames = round(length * FPS)
    bpy.context.scene.render.fps = FPS
    for key, o in parts.items():
        spec = moves.get(key) or [(0,)]
        if o.get("prop") and key not in moves:
            spec = [(0, (0, 0, 0), (0, 0, 0), ZERO)]
        fn = spec if callable(spec) else between(spec, length)
        rest = o.location.copy()
        o.rotation_mode = "QUATERNION"
        ad = o.animation_data_create()
        ad.action = bpy.data.actions.new(f"{name}_{o.name}")
        last = None
        for f in range(frames + 1):
            v = fn(f / frames)
            q = v[:4] / np.linalg.norm(v[:4])
            if last is not None and q.dot(last) < 0:
                q = -q
            last = q
            tiny = 0.0012 * math.sin(math.pi * f / frames)
            o.rotation_quaternion = q + np.array([0, tiny, 0, 0])
            o.location = rest + Vector(v[4:7]) + Vector((0, 0, tiny))
            o.scale = v[7:10] + tiny
            for path in ("location", "rotation_quaternion", "scale"):
                o.keyframe_insert(path, frame=f)
        track = ad.nla_tracks.new()
        track.name = name
        track.strips.new(name, 0, ad.action)
        ad.action = None
        o.location, o.rotation_quaternion = rest, (1, 0, 0, 0)
        o.scale = (ZERO,) * 3 if o.get("prop") else (1, 1, 1)


class Reach:
    """Aims a two-piece arm: reach(target, pole) gives the turns of the upper arm and the forearm that put the hand
    on target (in rest-pose coordinates) with the elbow pointing towards pole."""

    def __init__(self, shoulder, elbow, hand):
        self.s, self.e, self.h = Vector(shoulder), Vector(elbow), Vector(hand)

    @staticmethod
    def frame(a, n):
        a = a.normalized()
        n = (n - a * n.dot(a)).normalized()
        return Matrix((a, n, a.cross(n))).transposed()

    def __call__(self, target, pole=(0, 1, -0.5)):
        u, f = self.e - self.s, self.h - self.e
        a, b = u.length, f.length
        d = Vector(target) - self.s
        far = min(max(d.length, abs(a - b) + 0.02), a + b - 0.004)
        d.normalize()
        p = Vector(pole)
        p = (p - d * p.dot(d)).normalized()
        c = (a * a + far * far - b * b) / (2 * a * far)
        elbow = d * (a * c) + p * (a * math.sqrt(max(0.0, 1 - c * c)))
        u2, f2 = elbow, d * far - elbow
        n, n2 = u.cross(f), u2.cross(f2)
        upper = self.frame(u2, n2) @ self.frame(u, n).transposed()
        lower = self.frame(f2, n2) @ self.frame(f, n).transposed()
        return upper, upper.transposed() @ lower


def arm_keys(reach, keys):
    """[(seconds, target or None for rest, pole)] -> key lists for the upper arm and the forearm."""
    upper, lower = [], []
    for k in keys:
        a, b = reach(*k[1:]) if k[1] is not None else ((0, 0, 0), (0, 0, 0))
        upper.append((k[0], a))
        lower.append((k[0], b))
    return upper, lower


def assemble(shapes, joints, scale=1.0, at=(0, 0, 0), turn=0.0, names="{}", kind=None, root=None):
    """Turn {part: shapes} into parts. joints = {part: (pivot, parent)} in the same space as the shapes."""
    m = Matrix.Translation(at) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Scale(scale, 4)
    out = {}
    for k, (pivot, parent) in joints.items():
        if not shapes.get(k):
            continue
        objs = move(list(flatten([shapes[k]])), at, (0, 0, turn), scale)
        if kind:
            plain(objs, kind)
        out[k] = part(names.format(k), objs, m @ Vector(pivot), out.get(parent) or root)
    return out


_shade = kit.shade_corners


def shade_with_props(objs, **kw):
    """Props that hide at rest (tiny) are shaded at full size and on their own. Faces only get half of the
    shading, or they turn muddy under a hat brim."""
    def colours(o):
        data = np.empty(len(o.data.loops) * 4, dtype=np.float32)
        o.data.color_attributes["Col"].data.foreach_get("color", data)
        return data
    props = [o for o in objs if o.get("prop")]
    faces = {o: colours(o) for o in objs if o.type == "MESH" and "head" in o.name}
    _shade([o for o in objs if not o.get("prop")], **kw)
    for o, clean in faces.items():
        o.data.color_attributes["Col"].data.foreach_set("color", (clean + colours(o)) / 2)
    for o in props:
        o.scale = (1, 1, 1)
        _shade([o], **kw)
        o.scale = (ZERO,) * 3
    bpy.context.view_layer.update()


kit.shade_corners = shade_with_props


# ---------------------------------------------------------------- Santa
SHOULDER, ELBOW, HAND = (0.50, 0.0, 1.40), (0.79, 0.04, 1.05), (0.84, -0.17, 0.70)


def flip(p):
    return (-p[0], p[1], p[2])


def santa_shell():
    return Shell([(0.0, 0.34), (0.48, 0.34), (0.69, 0.36), (0.70, 0.46), (0.665, 0.62), (0.655, 0.78), (0.675, 0.90), (0.71, 1.02), (0.70, 1.14),
                  (0.645, 1.28), (0.54, 1.42), (0.40, 1.54), (0.24, 1.62), (0.0, 1.66)], 0.92, 0.11, 1.02, 0.30, 0.035, 0.75, 8)


def santa_body(q=1):
    s = santa_shell()
    out = [s.mesh("Red", 24 if q else 14)]
    out += [s.ring("FurWhite", 0.42, 0.105, 0.0, 22, 7, 0.16)] if q else []
    out += [s.strip("FurWhite", 0, 0.46, 1.04, 0.082, 6, 7, 0.14, 0.012), s.strip("FurWhite", 0, 1.03, 1.36, 0.07, 4, 7, 0.10, -0.03)] if q else []  # thinner under the beard, so it never pokes through
    out += [s.band("Choc", 0.80, 0.955, 0.035, 26)] if q else []
    if q:
        b = s.at(0, 0.878, 0.085)
        out += [box("Gold", b, (0.30, 0.07, 0.25), 0.03), box("Choc", b + Vector((0, -0.012, 0)), (0.17, 0.07, 0.125), 0.0), box("Gold", b + Vector((0.035, -0.03, 0)), (0.13, 0.05, 0.04), 0.0)]
        # gold stars stitched above the hem, and a gingerbread stowaway in the pocket
        for k in (-1, 1):
            for a in (0.42, 0.86, 1.30):
                out.append(spangle("Gold", s.at(k * a, 0.60, 0.012), 0.082, k * a))
        g = s.at(0.62, 0.70, 0.045)
        cookie = [dot("Ginger", (0, 0, 0.13), 0.08, (1, 0.55, 1), 10, 6), dot("Ginger", (0, 0, 0.02), 0.075, (1, 0.5, 1.1), 8, 5)]
        cookie += [dot("Ginger", (k * 0.085, -0.01, 0.075), 0.036, (1.3, 0.8, 1), rot=(0, -k * 0.5, 0)) for k in (-1, 1)]
        cookie += [ico("Icing", (k * 0.028, -0.043, 0.15), 0.013, 1) for k in (-1, 1)] + [ico("CandyRed", (0, -0.046, 0.045), 0.017, 1)]
        out += move(cookie, g + Vector((0, 0, 0.0)), (0, 0.12, 0.55))
        out += move([box("RedDark", (0, 0, -0.07), (0.26, 0.07, 0.17), 0.0), tube("FurWhite", [(-0.13, -0.02, 0.02), (0, -0.035, 0.015), (0.13, -0.02, 0.02)], 0.036, segs=6)], g, (0, 0, 0.58))
    return out


def santa_head(q=1):
    """Returns the shapes of the head, beard, hat and eyes."""
    c = (0, -0.05, 1.87)
    head = [dot("SkinA", c, 0.33, (1.02, 0.95, 1.0), 16 if q else 10, 10 if q else 7)]
    head += [ball("#e8705c", (0, -0.415, 1.845), 0.092, (1.08, 0.95, 0.95), 10 if q else 7)]
    head += [ball("#ef8d77", (k * 0.195, -0.295, 1.80), 0.105, (1, 0.7, 0.85), 10 if q else 6) for k in (-1, 1)]
    head += [ball("#eeb08b", (k * 0.338, -0.02, 1.87), 0.075, (0.6, 0.9, 1.15), 6) for k in (-1, 1)] if q else []
    head += [tube("FurWhite", [(k * 0.05, -0.365, 2.005), (k * 0.13, -0.38, 2.05), (k * 0.225, -0.325, 2.01)], [0.028, 0.046, 0.024], segs=6) for k in (-1, 1)]
    head += [torus("Gold", (k * 0.132, -0.40, 1.915), 0.092, 0.0175, (math.pi / 2, 0, k * 0.22), 16 if q else 9, 5 if q else 4) for k in (-1, 1)]
    head += [tube("Gold", [(-0.045, -0.418, 1.925), (0, -0.43, 1.94), (0.045, -0.418, 1.925)], 0.0165, segs=4)]
    head += [tube("Gold", [(k * 0.22, -0.375, 1.93), (k * 0.335, -0.16, 1.94)], 0.0165, segs=4) for k in (-1, 1)] if q else []
    head += [dot("#6d1420", (0, -0.355, 1.665), 0.085, (1.15, 0.55, 0.75), 8)] if q else []
    for k in (-1, 1):
        path = smooth_path([(0, -0.435, 1.755), (k * 0.10, -0.47, 1.735), (k * 0.22, -0.445, 1.695), (k * 0.33, -0.375, 1.715), (k * 0.385, -0.32, 1.80), (k * 0.345, -0.325, 1.85)], 2 if q else 1)
        n = len(path) - 1
        head.append(tube("FurWhite", path, [0.03 + 0.062 * math.sin(math.pi * min(1, (i / n) * 1.25 + 0.12)) ** 0.8 if i / n < 0.7 else 0.05 - 0.09 * (i / n - 0.7) for i in range(n + 1)], segs=8 if q else 5))
    lumps = [(0.325, -0.07, 1.90, 0.07), (0.35, -0.12, 1.77, 0.115), (0.36, -0.21, 1.63, 0.14), (0.19, -0.33, 1.60, 0.13), (0.42, -0.30, 1.48, 0.145),
             (0.22, -0.46, 1.47, 0.155), (0.37, -0.49, 1.33, 0.14), (0.15, -0.63, 1.32, 0.15), (0.26, -0.69, 1.18, 0.13), (0.11, -0.79, 1.08, 0.12)]
    balls = [ball("FurWhite", (k * x, y, z), r, segs=10) for x, y, z, r in lumps for k in (-1, 1)]
    balls += [ball("FurWhite", (0, y, z), r, segs=10) for y, z, r in ((-0.36, 1.56, 0.12), (-0.52, 1.44, 0.14), (-0.70, 1.20, 0.14), (-0.83, 0.98, 0.095))]
    beard = [slim(clay(balls, 0.04, 2), 1200 if q else 380)]
    if q:
        beard += [swirl("FurWhite", (k * x, y, z), size, 1.2, 0.048, None, k * f, st if k > 0 else math.pi - st, 11, 5, 0.3)
                  for x, y, z, size, f, st in ((0.415, -0.445, 1.47, 0.115, 1, 2.0), (0.27, -0.80, 1.20, 0.115, 1, 2.2)) for k in (-1, 1)]
        beard += [swirl("FurWhite", (0.015, -0.91, 1.0), 0.10, 1.2, 0.045, None, 1, 2.4, 11, 5, 0.3)]
    path = smooth_path([(0, -0.03, 2.08), (0, 0.01, 2.21), (0.02, 0.04, 2.33), (0.12, 0.05, 2.42), (0.29, 0.03, 2.41), (0.44, 0.0, 2.29), (0.52, -0.04, 2.13)], 2 if q else 1)
    n = len(path) - 1
    hat = [tube("Red", path, [0.33] + [0.365 * (1 - i / n) ** 0.85 + 0.045 for i in range(1, n + 1)], segs=14 if q else 9)]
    hat += [fur_ring((0, -0.035, 2.13), 0.35, 0.34, 0.09, 22 if q else 14, 7 if q else 5, rot=(-0.12, 0, 0), lump=0.15 if q else 0.10), ico("FurWhite", (0.535, -0.05, 2.06), 0.125, 2, rough=0.25)]
    # a sprig of holly on the brim
    leaf = [(-0.12, 0), (-0.06, 0.05), (-0.03, 0.03), (0.02, 0.06), (0.05, 0.03), (0.11, 0.0), (0.05, -0.03), (0.02, -0.06), (-0.03, -0.03), (-0.06, -0.05)]
    for k in (-1, 1):
        hat.append(move(prism("Green", leaf, 0.04, bevel=0), (-0.20 + k * 0.10, (-0.405 if q else -0.375) + k * 0.035, 2.17 + 0.01 * k), (0, -k * 0.35, -0.45))[0])
    hat += [dot("CandyRed", (-0.20 + dx, -0.445 if q else -0.41, 2.17 + dz), 0.04, (1, 1, 1), 7 if q else 5, 4) for dx, dz in ((-0.03, 0.03), (0.035, 0.035), (0.0, -0.025))]
    return head, beard, hat, eyes(0.128, -0.345, 1.915, 0.044, 8 if q else 5)


def santa_mitten(q=1):
    """Fur cuff and mitten, hanging down from the wrist at the origin."""
    return [fur_ring((0, 0, 0.03), 0.125, 0.125, 0.072, 12 if q else 8, 6 if q else 5), dot("Green", (0, 0, -0.075), 0.135, (0.92, 1.0, 1.2), 10 if q else 7, 7 if q else 5), dot("Green", (-0.045, -0.115, -0.045), 0.058, (0.9, 1.25, 1.15), 7 if q else 5, 5 if q else 4, (0.6, 0, 0))]


def santa_arm(shoulder, elbow, hand, q=1):
    a, b, c = Vector(shoulder), Vector(elbow), Vector(hand)
    wrist = b.lerp(c, 0.80)
    end = b.lerp(wrist, 0.86)
    upper = [dot("Red", a, 0.195, (1, 1, 1), 12 if q else 7, 7 if q else 5), tube("Red", [a, a.lerp(b, 0.5), b], [0.19, 0.18, 0.165], segs=12 if q else 7)]
    fore = [dot("Red", b, 0.166, (1, 1, 1), 12 if q else 7, 7 if q else 5), tube("Red", [b, b.lerp(end, 0.5), end], [0.165, 0.155, 0.145], segs=12 if q else 7)]
    return upper, fore + aimed(santa_mitten(q), wrist, c - b)


def santa_leg():
    x = 0.27
    out = [tube("RedDark", [(x, 0.02, 0.62), (x, 0.02, 0.30)], 0.17, segs=10)]
    out += [lathe("Coal", [(0.0, 0.0), (0.175, 0.0), (0.185, 0.05), (0.165, 0.16), (0.165, 0.30), (0.0, 0.30)], (x, 0.03, 0.01), 12)]
    out += [dot("Coal", (x + 0.015, -0.11, 0.115), 0.18, (0.98, 1.32, 0.80), 12, 8)]
    out += move(cyl("#3a2a22", (0, 0, 0.03), 0.185, 0.06, 14), (x + 0.012, -0.075, 0), scale=(1.0, 1.52, 1.0))
    out += [fur_ring((x, 0.03, 0.30), 0.165, 0.165, 0.06, 12, 5)]
    return out


@asset("dynamic")
def santa():
    head, beard, hat, eye = santa_head()
    upper, fore = santa_arm(SHOULDER, ELBOW, HAND)
    leg = santa_leg()
    shapes = {"body": santa_body(), "head": head, "beard": beard, "hat": hat, "eyes": eye, "arm_l": upper, "fore_l": fore,
              "arm_r": mirrored(upper), "fore_r": mirrored(fore), "leg_l": leg, "leg_r": mirrored(leg), "gift": present(0.40, "Blue", "Gold", flip(HAND))}
    move(shapes["gift"], (0, 0, 0.06))
    along = (Vector(HAND) - Vector(ELBOW)).normalized()
    tip = Vector(flip(HAND)) + Vector(flip(along)) * 0.04
    shapes["finger"] = [tube("Green", [tip, tip + Vector(flip(along)) * 0.16, tip + Vector(flip(along)) * 0.25], [0.06, 0.056, 0.03], segs=6)]
    joints = {"body": ((0, 0, 0), None), "head": ((0, -0.02, 1.60), "body"), "beard": ((0, -0.16, 1.74), "head"), "hat": ((0, 0, 2.10), "head"),
              "eyes": ((0, -0.345, 1.915), "head"), "arm_l": (SHOULDER, "body"), "fore_l": (ELBOW, "arm_l"), "arm_r": (flip(SHOULDER), "body"),
              "fore_r": (flip(ELBOW), "arm_r"), "leg_l": ((0.27, 0.0, 0.62), "body"), "leg_r": ((-0.27, 0.0, 0.62), "body"), "gift": (flip(HAND), "fore_r"), "finger": (tip, "fore_r")}
    p = assemble(shapes, joints)
    p["gift"]["prop"] = p["finger"]["prop"] = 1
    left, right = Reach(SHOULDER, ELBOW, HAND), Reach(flip(SHOULDER), flip(ELBOW), flip(HAND))

    act("idle", 2.4, p, {
        "body": lambda t: pose((0.6 * S(t), 1.3 * S(t, 1, 0.1), 0), (0, 0, 0), (1 + 0.012 * S(t, 2), 1 + 0.018 * S(t, 2), 1 + 0.008 * S(t, 2, 0.5))),
        "head": lambda t: pose((1.5 * S(t, 2, 0.1), -2.2 * S(t, 1, 0.1), 5 * S(t))),
        "beard": lambda t: pose((2.0 * S(t, 2, -0.1), 1.8 * S(t, 1, -0.05), 0)),
        "hat": lambda t: pose((1.0 * S(t, 2), 2.5 * S(t, 1, -0.1), 0)),
        "eyes": lambda t: pose(scale=(1, 1, 1 - 0.9 * bump(t, 0.60, 0.68))),
        "arm_l": lambda t: pose((3 * S(t, 1, 0.2), -2.5 - 2.5 * S(t, 2), 0)), "arm_r": lambda t: pose((-3 * S(t, 1, 0.2), 2.5 + 2.5 * S(t, 2), 0)),
        "fore_l": lambda t: pose((-6 - 4 * S(t, 1, 0.1), 0, 0)), "fore_r": lambda t: pose((-6 + 4 * S(t, 1, 0.1), 0, 0)),
        "leg_l": lambda t: pose((-0.6 * S(t), -1.3 * S(t, 1, 0.1), 0)), "leg_r": lambda t: pose((-0.6 * S(t), -1.3 * S(t, 1, 0.1), 0))})

    def stride(shift):
        return lambda t: pose((-32 * math.cos(TAU * (t + shift)), 0, 0), (0, 0, 0.10 * max(0.0, -S(t, 1, shift))))
    act("walk", 1.0, p, {
        "body": lambda t: pose((-2, 5 * S(t, 1, 0.0), -5 * math.cos(TAU * t)), (0, 0, 0.035 - 0.035 * math.cos(2 * TAU * (t + 0.02))), (1, 1, 1 + 0.015 * math.cos(2 * TAU * t + math.pi))),
        "head": lambda t: pose((2 * S(t, 2), -4 * S(t), 4 * math.cos(TAU * t))),
        "beard": lambda t: pose((4 * S(t, 2, -0.15), -5 * S(t, 1, -0.12), 0)), "hat": lambda t: pose((3 * S(t, 2, -0.2), -7 * S(t, 1, -0.15), 0)),
        "leg_l": stride(0.0), "leg_r": stride(0.5),
        "arm_l": lambda t: pose((30 * math.cos(TAU * t), -6, 0)), "arm_r": lambda t: pose((-30 * math.cos(TAU * t), 6, 0)),
        "fore_l": lambda t: pose((-24 + 12 * math.cos(TAU * t), 0, 0)), "fore_r": lambda t: pose((-24 - 12 * math.cos(TAU * t), 0, 0))})

    up = lambda x, z: (x, -0.24, z)  # noqa: E731
    a, f = arm_keys(right, [(0, None), (0.12, (-0.80, -0.05, 0.66)), (0.40, up(-0.92, 2.02), (-1, 0.2, -0.3)), (0.55, up(-0.70, 2.10), (-1, 0.2, -0.3)), (0.72, up(-1.10, 1.98), (-1, 0.2, -0.3)),
                            (0.89, up(-0.70, 2.10), (-1, 0.2, -0.3)), (1.06, up(-1.10, 1.98), (-1, 0.2, -0.3)), (1.20, up(-0.88, 2.04), (-1, 0.2, -0.3)), (1.46, (-0.82, -0.24, 0.72)), (1.6, None)])
    act("wave", 1.6, p, {
        "arm_r": a, "fore_r": f, "arm_l": [(0,), (0.4, (6, -8, 0)), (1.2, (6, -8, 0)), (1.6,)], "fore_l": [(0,), (0.4, (-22, 0, 0)), (1.2, (-22, 0, 0)), (1.6,)],
        "body": [(0,), (0.12, (2, -2, 0), (0, 0, 0), (1.02, 1.02, 0.97)), (0.40, (-2, 5, 0), (0, 0, 0), (0.985, 0.985, 1.025)), (0.55, (-1, 4, 0)), (1.15, (-1, 4, 0)), (1.45, (0, -1, 0), (0, 0, 0), (1.01, 1.01, 0.985)), (1.6,)],
        "head": [(0,), (0.12, (6, 0, 0)), (0.42, (-6, -9, -8)), (0.8, (-4, -5, -6)), (1.15, (-6, -9, -6)), (1.45, (3, 1, 0)), (1.6,)],
        "beard": [(0,), (0.2, (5, 0, 0)), (0.45, (-6, 3, 0)), (0.7, (5, -3, 0)), (0.95, (-3, 3, 0)), (1.2, (3, 0, 0)), (1.6,)],
        "hat": [(0,), (0.2, (4, 0, 0)), (0.5, (-3, 9, 0)), (0.75, (0, -6, 0)), (1.0, (0, 6, 0)), (1.4, (3, -3, 0)), (1.6,)],
        "eyes": [(0,), (0.38,), (0.46, (0, 0, 0), (0, 0, 0), (1.1, 1, 0.35)), (1.1, (0, 0, 0), (0, 0, 0), (1.1, 1, 0.35)), (1.2,), (1.6,)]})

    a, f = arm_keys(left, [(0, None), (0.30, (0.42, -0.74, 0.96), (1, 0.4, -0.2)), (1.62, (0.42, -0.74, 0.96), (1, 0.4, -0.2)), (2.0, None)])
    b, g = arm_keys(right, [(0, None), (0.30, (-0.42, -0.74, 1.0), (-1, 0.4, -0.2)), (1.62, (-0.42, -0.74, 1.0), (-1, 0.4, -0.2)), (2.0, None)])
    env = lambda t: hold(t, 0.12, 0.22, 0.66, 0.90)  # noqa: E731
    act("laugh", 2.0, p, {
        "arm_l": a, "fore_l": f, "arm_r": b, "fore_r": g,
        "body": lambda t: pose((4 * bump(t, 0, 0.18) - 8 * hold(t, 0.08, 0.22, 0.70, 0.98), 1.6 * env(t) * S(t, 5), 0), (0, 0, 0.022 * env(t) * abs(S(t, 5))),
                               (1 + 0.032 * env(t) * S(t, 10), 1 + 0.045 * env(t) * S(t, 10), 1 - 0.030 * env(t) * S(t, 10) - 0.03 * bump(t, 0, 0.16))),
        "head": lambda t: pose((8 * bump(t, 0, 0.18) - 17 * hold(t, 0.08, 0.24, 0.68, 0.96) + 3.5 * env(t) * S(t, 10, 0.2), 4 * env(t) * S(t, 2.5), 0)),
        "beard": lambda t: pose((-13 * env(t) + 7 * env(t) * S(t, 10, -0.15), 0, 0), (0, -0.01 * env(t), -0.045 * env(t))),
        "hat": lambda t: pose((5 * env(t) * S(t, 10, -0.2), 7 * env(t) * S(t, 5, -0.1), 0)),
        "eyes": lambda t: pose(scale=(1 + 0.2 * hold(t, 0.12, 0.2, 0.72, 0.8), 1, 1 - 0.78 * hold(t, 0.12, 0.2, 0.72, 0.8))),
        "leg_l": lambda t: pose((6 * hold(t, 0.08, 0.22, 0.70, 0.98), 0, 0)), "leg_r": lambda t: pose((6 * hold(t, 0.08, 0.22, 0.70, 0.98), 0, 0))})

    out_ = (-0.50, -0.92, 1.50)
    a, f = arm_keys(right, [(0, None), (0.20, (-0.80, 0.18, 1.00), (-0.5, 1, 0)), (0.42, (-0.47, -1.1, 1.54), (-1, 0.2, -0.6)), (0.54, (-0.52, -0.76, 1.45), (-1, 0.2, -0.6)), (0.68, out_, (-1, 0.2, -0.6)),
                            (1.02, out_, (-1, 0.2, -0.6)), (1.26, (-0.80, -0.36, 0.74)), (1.4, None)])
    b, g = arm_keys(left, [(0, None), (0.40, (0.66, -0.30, 0.86), (1, 0.5, 0)), (1.05, (0.66, -0.30, 0.86), (1, 0.5, 0)), (1.4, None)])
    push = {0.42: -0.20, 0.54: -0.10, 0.68: -0.15, 1.02: -0.15}
    a = [(t, turn, (0, push.get(t, 0.0), 0)) for t, turn in a]
    finger = [(0, (0, 0, 0), (0, 0, 0), ZERO), (0.24, (0, 0, 0), (0, 0, 0), ZERO), (0.40, (0, 0, 0), (0, 0, 0), 1.25), (0.52,), (1.06,), (1.18, (0, 0, 0), (0, 0, 0), ZERO), (1.4, (0, 0, 0), (0, 0, 0), ZERO)]
    act("point", 1.4, p, {
        "finger": finger, "arm_r": a, "fore_r": f, "arm_l": b, "fore_l": g,
        "body": [(0,), (0.20, (-5, 0, -14), (0, 0.03, 0), (1.01, 1.01, 0.98)), (0.42, (8, 0, 14), (0, -0.07, 0), (0.99, 0.99, 1.02)), (0.56, (4, 0, 9), (0, -0.04, 0)), (1.0, (5, 0, 10), (0, -0.05, 0)), (1.24, (-1.5, 0, -2)), (1.4,)],
        "head": [(0,), (0.20, (-4, 0, 10)), (0.42, (3, 0, -14)), (0.6, (-2, 0, -10)), (0.8, (4, 0, -10)), (1.0, (-1, 0, -10)), (1.24, (2, 0, 2)), (1.4,)],
        "beard": [(0,), (0.2, (4, 0, 0)), (0.45, (-9, 0, 0)), (0.62, (6, 0, 0)), (0.85, (-2, 0, 0)), (1.2, (4, 0, 0)), (1.4,)],
        "hat": [(0,), (0.22, (6, 0, 0)), (0.48, (-9, 5, 0)), (0.68, (5, -4, 0)), (0.9, (-2, 0, 0)), (1.4,)],
        "eyes": [(0,), (0.3, (0, 0, 0), (0, 0, 0), (1, 1, 0.15)), (0.42, (0, 0, 0), (0, 0, 0), (1.1, 1, 1.15)), (1.1,), (1.4,)],
        "leg_l": [(0,), (0.42, (-8, 0, 0)), (1.0, (-5, 0, 0)), (1.4,)], "leg_r": [(0,), (0.42, (-8, 0, 0)), (1.0, (-5, 0, 0)), (1.4,)]})

    def pump(reach, side, shift):
        lo, hi = Vector((side * 0.72, -0.42, 1.02)), Vector((side * 0.86, -0.30, 1.98))
        def both(t):
            k = 0.5 - 0.5 * math.cos(TAU * (t + shift))
            return reach(lo.lerp(hi, k) + Vector((side * 0.16 * math.sin(math.pi * k), 0, 0)), (side, 0.3, -0.5))
        return (lambda t: pose(both(t)[0])), (lambda t: pose(both(t)[1]))
    (a, f), (b, g) = pump(left, 1, 0.0), pump(right, -1, 0.5)
    act("dance", 1.6, p, {
        "arm_l": a, "fore_l": f, "arm_r": b, "fore_r": g,
        "body": lambda t: pose((0, 9 * S(t, 1, 0.25), 12 * S(t, 1, 0.25)), (-0.10 * S(t, 1, 0.25), 0, 0.075 * abs(S(t, 2))), (1 + 0.03 * math.cos(4 * TAU * t), 1 + 0.03 * math.cos(4 * TAU * t), 1 - 0.035 * math.cos(4 * TAU * t))),
        "head": lambda t: pose((3 * S(t, 4), -13 * S(t, 1, 0.22), -8 * S(t, 1, 0.25))),
        "beard": lambda t: pose((7 * S(t, 4, -0.2), 9 * S(t, 1, 0.12), 0)), "hat": lambda t: pose((5 * S(t, 4, -0.2), 14 * S(t, 1, 0.12), 0)),
        "eyes": lambda t: pose(scale=(1.1, 1, 0.45 + 0.1 * S(t, 2))),
        "leg_l": lambda t: pose((-26 * max(0, S(t, 1, 0.0)), -9 * S(t, 1, 0.25) - 12 * max(0, S(t)), 0), (0, 0, 0.09 * max(0, S(t)))),
        "leg_r": lambda t: pose((-26 * max(0, -S(t, 1, 0.0)), -9 * S(t, 1, 0.25) + 12 * max(0, -S(t)), 0), (0, 0, 0.09 * max(0, -S(t))))})

    # The present rides in his right hand and is kept upright by undoing the turns of the arm.
    path = [(0, None, None, ZERO), (0.24, (-0.62, 0.62, 0.98), (-1, 0.3, 0.3), ZERO), (0.30, (-0.70, 0.58, 1.00), (-1, 0.3, 0.3), 1.0), (0.48, (-1.10, -0.20, 1.10), (-0.6, 0.5, -0.6), 1.0),
            (0.70, (-0.26, -0.90, 1.18), (-1, 0.1, -0.8), 1.08), (0.82, (-0.28, -0.82, 1.08), (-1, 0.1, -0.8), 1.0), (1.06, (-0.28, -0.84, 1.10), (-1, 0.1, -0.8), 1.0), (1.14, (-0.30, -0.80, 1.06), (-1, 0.1, -0.8), ZERO),
            (1.28, (-0.76, -0.40, 0.76), (0, 1, -0.5), ZERO), (1.4, None, None, ZERO)]
    a, f = arm_keys(right, [k[:3] if k[2] else k[:2] for k in path])
    gift = [(t, (right(target, pole)[0] @ right(target, pole)[1]).transposed() if target else (0, 0, 0), (0, 0, 0), s) for t, target, pole, s in path]
    b, g = arm_keys(left, [(0, None), (0.24, (0.84, -0.30, 0.74)), (0.70, (0.98, -0.60, 1.26), (1, 0.5, -0.5)), (0.84, (0.96, -0.56, 1.18), (1, 0.5, -0.5)), (1.08, (0.96, -0.56, 1.20), (1, 0.5, -0.5)), (1.4, None)])
    act("give", 1.4, p, {
        "arm_r": a, "fore_r": f, "gift": gift, "arm_l": b, "fore_l": g,
        "body": [(0,), (0.26, (-3, 3, -24), (0, 0.02, 0), (1.01, 1.01, 0.98)), (0.50, (2, 0, 2)), (0.70, (9, 0, 13), (0, -0.09, 0), (0.99, 0.99, 1.02)), (0.84, (6, 0, 9), (0, -0.06, 0)), (1.08, (7, 0, 9), (0, -0.07, 0)), (1.28, (-1, 0, -1)), (1.4,)],
        "head": [(0,), (0.26, (4, 4, 20)), (0.70, (4, -7, -12)), (0.86, (-3, -7, -8)), (1.08, (3, -7, -8)), (1.28, (1, 0, 2)), (1.4,)],
        "beard": [(0,), (0.28, (4, -4, 0)), (0.74, (-9, 4, 0)), (0.90, (6, 0, 0)), (1.1, (-2, 0, 0)), (1.4,)],
        "hat": [(0,), (0.28, (4, -8, 0)), (0.74, (-8, 9, 0)), (0.92, (5, -4, 0)), (1.1, (-2, 0, 0)), (1.4,)],
        "eyes": [(0,), (0.60,), (0.72, (0, 0, 0), (0, 0, 0), (1.15, 1, 0.35)), (1.08, (0, 0, 0), (0, 0, 0), (1.15, 1, 0.35)), (1.2,), (1.4,)],
        "leg_l": [(0,), (0.26, (3, 0, 0)), (0.70, (-9, 0, 0)), (1.08, (-7, 0, 0)), (1.4,)], "leg_r": [(0,), (0.26, (3, 0, 0)), (0.70, (-9, 0, 0)), (1.08, (-7, 0, 0)), (1.4,)]})


# ---------------------------------------------------------------- reindeer
DEER = {"body": ((0, 0, 0.90), None), "neck": ((0, -0.42, 1.02), "body"), "head": ((0, -0.80, 1.46), "neck"), "ear_l": ((0.13, -0.80, 1.62), "head"), "ear_r": ((-0.13, -0.80, 1.62), "head"),
        "fl": ((0.17, -0.36, 0.80), "body"), "fr": ((-0.17, -0.36, 0.80), "body"), "bl": ((0.17, 0.46, 0.80), "body"), "br": ((-0.17, 0.46, 0.80), "body"), "tail": ((0, 0.70, 1.02), "body")}


def deer_leg(y, back, segs=7):
    x = 0.17
    knee = 0.07 if back else -0.02
    return [tube("Deer", [(x, y, 0.92), (x, y + knee * 0.3, 0.66), (x, y + knee, 0.42), (x, y, 0.10)], [0.15, 0.12, 0.068, 0.058], segs=segs), cyl("Coal", (x, y - 0.015, 0.065), 0.082, 0.13, segs, r2=0.062)]


def deer_collar(a, out=0.0):
    """A point on a collar that sits square on the neck and passes over the ruff. a = 0 is under the chin."""
    r = 0.205 + 0.045 * (1 + math.cos(a)) + out
    return Vector((math.sin(a) * (0.215 + out), -0.63 - math.cos(a) * r * 0.676, 1.26 - math.cos(a) * r * 0.737))


def deer(q=1):
    """One plain, stout reindeer, by part."""
    body = [slim(clay([ball("Deer", (0, 0.44, 0.96), 0.30, (0.96, 1.08, 1.0)), ball("Deer", (0, 0.02, 0.92), 0.30, (1.02, 1.25, 1.0)), ball("Deer", (0, -0.36, 1.0), 0.31, (0.96, 1.0, 1.06))], 0.06, 4), 620 if q else 330)]
    neck = [tube("Deer", [(0, -0.36, 1.0), (0, -0.60, 1.22), (0, -0.80, 1.46)], [0.26, 0.20, 0.165], segs=12 if q else 9)]
    neck += [slim(clay([ball("FurWhite", (k * 0.08, y, z), r, segs=10) for k in (-1, 1) for y, z, r in ((-0.60, 0.98, 0.15), (-0.70, 1.12, 0.14), (-0.78, 1.26, 0.11))], 0.05, 2), 340 if q else 150)]
    head = [dot("Deer", (0, -0.90, 1.55), 0.205, (0.95, 1.15, 1.0), 14 if q else 9, 8 if q else 6), dot("DeerLight", (0, -1.13, 1.47), 0.14, (1.02, 1.15, 0.92), 12 if q else 8, 7 if q else 5), dot("Coal", (0, -1.275, 1.52), 0.06, (1.25, 0.8, 0.85), 8 if q else 6, 5 if q else 4)]
    head += eyes(0.155, -1.03, 1.60, 0.038, 8 if q else 6) if q else [dot("Coal", (k * 0.16, -1.03, 1.60), 0.042, u=5) for k in (-1, 1)]
    ear = [dot("Deer", (0.27, -0.80, 1.67), 0.13, (1.25, 0.42, 0.62), 8 if q else 6, 6 if q else 4, (0, -0.35, 0.2))]
    if q:
        ear += [ball("DeerLight", (0.28, -0.835, 1.67), 0.085, (1.3, 0.35, 0.55), 6, (0, -0.35, 0.2))]
    antler = [tube("Antler", smooth_path([(0.07, -0.86, 1.70), (0.17, -0.78, 1.84), (0.33, -0.76, 1.96), (0.42, -0.86, 2.06)], 2 if q else 1), 0.04, segs=6 if q else 5, r_end=0.024)]
    antler += [tube("Antler", [(0.16, -0.785, 1.83), (0.13, -0.92, 1.93), (0.11, -0.98, 2.02)], 0.032, segs=5, r_end=0.02), tube("Antler", [(0.31, -0.765, 1.945), (0.29, -0.70, 2.05), (0.24, -0.67, 2.12)], 0.030, segs=5, r_end=0.02)]
    front, back = deer_leg(-0.36, False, 8 if q else 6), deer_leg(0.46, True, 8 if q else 6)
    return {"body": body, "neck": neck, "head": head + antler + mirrored(antler), "ear_l": ear, "ear_r": mirrored(ear), "fl": front, "fr": mirrored(front), "bl": back, "br": mirrored(back),
            "tail": [dot("FurWhite", (0, 0.76, 1.03), 0.10, (0.85, 1.0, 1.25), 7, 5, (0.4, 0, 0))]}


@asset("dynamic")
def reindeer():
    shapes = deer()
    shapes["neck"] += [tube("Red", [deer_collar(TAU * i / 14) for i in range(14)], 0.05, True, 6), dot("Gold", deer_collar(0, 0.075), 0.085, u=9, v=6), dot("Coal", deer_collar(0, 0.12) + Vector((0, -0.035, -0.02)), 0.024)]
    p = assemble(shapes, DEER)
    down = 97
    act("graze", 3.0, p, {
        "body": lambda t: pose((7, 0, 0), (0, 0, -0.04)), "fl": lambda t: pose((-20, 0, 0), (0, 0, 0.03)), "fr": lambda t: pose((8, 0, 0), (0, 0, 0.05)), "bl": lambda t: pose((-7, 0, 0)), "br": lambda t: pose((-2, 0, 0)),
        "neck": lambda t: pose((down + 3 * S(t, 2) - 7 * bump(t, 0.55, 0.85), 0, 5 * S(t))), "head": lambda t: pose((-25 + 6 * S(t, 6) * (1 - bump(t, 0.5, 0.9)) + 6 * bump(t, 0.55, 0.85), 0, 8 * S(t, 1, -0.1))),
        "ear_l": lambda t: pose((0, 26 * bump(t, 0.15, 0.23) + 22 * bump(t, 0.23, 0.31), 0)), "ear_r": lambda t: pose((0, -26 * bump(t, 0.6, 0.68) - 22 * bump(t, 0.68, 0.76), 0)),
        "tail": lambda t: pose((0, 0, 25 * S(t, 8) * bump(t, 0.35, 0.6)))})
    # The clip added last is the pose the model is shaded and exported in, so it must start at rest.
    act("idle", 3.0, p, {
        "body": lambda t: pose((0, 1.0 * S(t), 0), (0, 0, 0), (1 + 0.012 * S(t, 2), 1, 1 + 0.012 * S(t, 2))),
        "neck": [(0,), (0.7, (4, 0, 3)), (1.1, (-3, 0, 14)), (1.8, (-2, 0, 14)), (2.3, (5, 0, -5)), (3.0,)], "head": [(0,), (0.7, (5, 0, 0)), (1.05, (-6, 5, 26)), (1.8, (-4, 4, 24)), (2.3, (6, 0, -8)), (3.0,)],
        "ear_l": [(0,), (0.3,), (0.38, (0, 30, 22)), (0.46, (0, -8, 0)), (0.54, (0, 26, 18)), (0.66,), (1.4,), (1.48, (0, 28, 22)), (1.6,), (3.0,)],
        "ear_r": [(0,), (1.3,), (1.38, (0, -30, -22)), (1.46, (0, 8, 0)), (1.54, (0, -26, -18)), (1.66,), (2.5,), (2.58, (0, -28, -22)), (2.7,), (3.0,)],
        "tail": [(0,), (0.9,), (0.98, (0, 0, 25)), (1.06, (0, 0, -25)), (1.14, (0, 0, 20)), (1.25,), (3.0,)],
        "fr": [(0,), (1.9,), (2.05, (-20, 0, 0), (0, 0, 0.05)), (2.2, (-24, 0, 0), (0, 0, 0.05)), (2.3, (4, 0, 0)), (2.45,), (3.0,)]})


# ---------------------------------------------------------------- the sleigh team
def hull(m, inset=0.0, times=2, around=10):
    """The body of the sleigh: a curved tub whose floor sweeps up into the dash and the high back."""
    low = [(-1.80, 1.52), (-1.90, 1.20), (-1.72, 0.84), (-1.30, 0.57), (-0.60, 0.43), (0.20, 0.40), (1.00, 0.45), (1.52, 0.62), (1.84, 0.96), (1.98, 1.42), (2.06, 1.86)]
    top = [(-1.86, 1.64), (-1.66, 1.50), (-1.38, 1.30), (-1.02, 1.13), (-0.50, 1.02), (0.20, 0.98), (0.85, 1.05), (1.30, 1.24), (1.64, 1.54), (1.88, 1.82), (2.08, 2.0)]
    wide = [0.60, 0.70, 0.77, 0.81, 0.83, 0.84, 0.84, 0.83, 0.80, 0.75, 0.66]
    a = smooth_path([(w, *p) for w, p in zip(wide, low)], times)
    b = smooth_path([(w, *p) for w, p in zip(wide, top)], times)
    bm = bmesh.new()
    rows = []
    for i, (lo, hi) in enumerate(zip(a, b)):
        t = i / (len(a) - 1)
        shift = Vector((0, inset * math.cos(math.pi * t) , inset * math.sin(math.pi * t)))
        row = []
        for k in range(around + 1):
            f = math.pi * k / around
            c, s = math.cos(f), math.sin(f)
            x = -math.copysign(abs(c) ** 0.55, c) * (hi.x - inset)
            d = s ** 0.62
            row.append(bm.verts.new((x, hi.y + (lo.y + shift.y - hi.y) * d, hi.z + (lo.z + shift.z - hi.z) * d)))
        rows.append(row)
    for x, y in zip(rows, rows[1:]):
        for k in range(around):
            bm.faces.new((x[k], x[k + 1], y[k + 1], y[k]))
    o = from_bmesh(bm, m, sharp=70)
    rim = [Vector((-p.x, p.y, p.z)) for p in b] + [Vector((p.x, p.y, p.z)) for p in reversed(b)]
    return o, rim


@asset("dynamic")
def sleigh_team():
    outer, rim = hull("Red")
    inner, _ = hull("RedDark", 0.07, 1, 6)
    inner.data.flip_normals()
    body = [outer, inner, tube("Gold", rim, 0.058, True, 5)]
    # runners with a proud curl, and their struts
    run = smooth_path([(0.72, 2.05, 0.16), (0.72, 1.70, 0.06), (0.72, 0.6, 0.05), (0.72, -0.8, 0.05), (0.72, -1.7, 0.07), (0.72, -2.18, 0.28), (0.72, -2.34, 0.66), (0.72, -2.20, 0.98), (0.72, -1.96, 1.02), (0.72, -1.88, 0.84), (0.72, -2.02, 0.76)], 2)
    side = [tube("Gold", run, 0.058, segs=5)]
    side += [tube("Gold", [(0.72, y0, 0.06), (0.76, (y0 + y1) / 2 + 0.05, 0.32), (0.64, y1, z1)], 0.045, segs=5) for y0, y1, z1 in ((-1.35, -1.10, 0.72), (0.0, 0.0, 0.55), (1.35, 1.10, 0.70))]
    side += [swirl("Gold", (0, -1.12, 0.93), 0.20, 1.5, 0.036, 0.815, 1, -0.6, 12, 5), swirl("Gold", (0, 1.40, 1.02), 0.25, 1.6, 0.038, 0.825, -1, 3.6, 12, 5),
             tube("Gold", smooth_path([(0.835, -0.96, 0.80), (0.85, -0.55, 0.62), (0.855, 0.2, 0.58), (0.85, 0.85, 0.66), (0.835, 1.17, 0.88)], 1), 0.036, segs=5)]
    side += [badge("Gold", (0.865, 0.15, 0.79), 0.13, 0.06, (0, 0, math.pi / 2))]
    top = [p for p in rim[len(rim) // 2:]]
    green = [p + Vector((0.045, 0, -0.03)) for p in top[4:17:2]]
    side += [tube("Pine", green, [0.055 + 0.02 * (i % 2) for i in range(len(green))], segs=6)]
    side += [ico(FAIRY[i % 5], p + Vector((0.075, 0, -0.045)), 0.042, 1) for i, p in enumerate(top[4:18:1]) if i % 4 != 3]
    side += [tube("Gold", [(0.60, -1.84, 1.60), (0.66, -1.95, 1.76), (0.68, -2.08, 1.80)], 0.035, segs=5), lathe("GlowWarm", [(0.0, 0), (0.085, 0.0), (0.105, 0.17), (0.0, 0.17)], (0.68, -2.10, 1.52), 8),
             lathe("Gold", [(0.10, 0), (0.12, 0.03), (0.05, 0.10), (0.0, 0.13)], (0.68, -2.10, 1.68), 8), cyl("Gold", (0.68, -2.10, 1.505), 0.10, 0.035, 8)]
    body += side + mirrored(side)
    body += [badge("Gold", (0, -1.915, 1.18), 0.26, 0.09, (-0.12, 0, 0))]
    body += [box("Green", (0, 0.36, 0.60), (1.36, 0.78, 0.24), 0.07), box("Green", (0, 0.86, 0.92), (1.36, 0.20, 0.62), 0.08, (-0.12, 0, 0))]
    # the sack, stuffed to bursting
    sack = slim(clay([ball("#c08a4a", (0, 1.36, 1.10), 0.50, (1.18, 0.86, 1.05)), ball("#c08a4a", (0.24, 1.32, 1.42), 0.32), ball("#c08a4a", (-0.26, 1.36, 1.36), 0.34), ball("#c08a4a", (0, 1.38, 1.62), 0.30)], 0.07, 4), 320)
    body += [sack, fur_ring((0, 1.38, 1.86), 0.27, 0.24, 0.06, 12, 5, "#d6a767", (0.1, 0.05, 0))]
    body += present(0.34, "GumBlue", "Gold", (-0.20, 1.40, 1.82), 0.4, True) + move(present(0.30, "GumGreen", "CandyRed", (0, 0, 0), 0.2, True), (0.20, 1.30, 1.84), (0.1, 0.35, 0.2))
    cane = smooth_path([(0.02, 1.52, 1.80), (0.04, 1.54, 2.22), (0.10, 1.54, 2.38), (0.22, 1.54, 2.38), (0.27, 1.54, 2.26)], 2)
    body += [tube("White" if i % 2 else "CandyRed", cane[i:i + 2], 0.052, segs=5) for i in range(len(cane) - 1)]
    # reins and the tow line
    hands = (0.27, -1.40, 1.40)
    pairs = [(0.52, -5.42), (-0.52, -5.42), (0.52, -3.30), (-0.52, -3.30)]
    reins = [tube("Choc", smooth_path([(0.27, -1.44, 1.42), (0.34, -1.92, 1.74), (0.62, -2.9, 1.30), (0.78, -3.86, 1.22), (0.78, -4.9, 1.16), (0.78, -5.96, 1.22)], 2), 0.022, segs=4)]
    body += reins + mirrored(reins) + [tube("Choc", [(0, -1.85, 0.72), (0, -3.6, 0.86), (0, -5.75, 0.92)], 0.03, segs=5)]
    body += [tube("Gold", [(-0.52, y, z), (0, y - 0.05, z - 0.03), (0.52, y, z)], 0.032, segs=5) for y, z in ((-3.72, 0.90), (-5.84, 0.90))]
    root = part("sleigh", body, (0, 0, 0))

    # Santa, sitting down and holding the reins
    head, beard, hat, eye = santa_head(0)
    grip = (0.33, -0.76, 1.42)
    elbow = Reach(SHOULDER, ELBOW, HAND)
    up, low = elbow(grip, (1, 0.3, -0.7))
    s0 = Vector(SHOULDER)
    e0 = s0 + up @ (Vector(ELBOW) - s0)
    arm = [o for group in santa_arm(SHOULDER, e0, grip, 0) for o in group]
    rider = santa_body(0) + head + beard + hat + eye + arm + mirrored(arm)
    move(rider, (0, -0.74, 0.16), scale=0.88)
    parts = {"sleigh": root, "santa": part("santa", rider, (0, -0.70, 0.60), root)}

    phase = [0.0, 0.10, 0.30, 0.42]
    moves = {}
    legs = {"fl": 0.0, "fr": 0.09, "bl": 0.48, "br": 0.57}
    for i, (x, y) in enumerate(pairs):
        shapes = deer(0)
        n = i + 1
        strap = [tube("Red", [deer_collar(TAU * j / 12) for j in range(12)], 0.052, True, 4)]
        strap += [dot("Gold", deer_collar(a, 0.05), 0.058, u=5) for a in (-1.1, -0.4, 0.4, 1.1)]
        cloth = [tube(m, [(math.sin(a) * 0.335, yy, 0.93 + math.cos(a) * 0.335) for a in [-1.75 + 3.5 * j / 6 for j in range(7)]], r, segs=4) for m, yy, r in (("Red", -0.02, 0.05), ("Gold", 0.05, 0.028), ("Gold", -0.09, 0.028))]
        shapes = {"body": shapes["body"] + shapes["tail"] + cloth, "head": strap + shapes["neck"] + shapes["head"] + shapes["ear_l"] + shapes["ear_r"], **{k: shapes[k] for k in legs}}
        joints = {k: DEER[k] for k in ("body", *legs)}
        joints["head"] = DEER["neck"][0], "body"
        names = {"body": f"deer_{n}"}
        made = {}
        for k, (pivot, parent) in joints.items():
            objs = move(list(flatten([shapes[k]])), (x, y, 0.0))
            made[k] = part(names.get(k, f"d{n}_{k}"), objs, Vector(pivot) + Vector((x, y, 0)), made.get(parent) or root)
            parts[f"{n}{k}"] = made[k]
        f = phase[i]
        moves[f"{n}body"] = lambda t, f=f: pose((7 * S(t, 1, f + 0.10), 2 * S(t, 1, f), 0), (0, -0.06 * S(t, 1, f + 0.2), 0.12 * S(t, 1, f - 0.12)))
        moves[f"{n}head"] = lambda t, f=f: pose((-4 - 8 * S(t, 1, f + 0.02), 0, 3 * S(t, 1, f)))
        for k, shift in legs.items():
            lean = -8 if k[0] == "f" else 8
            moves[f"{n}{k}"] = lambda t, f=f, shift=shift, lean=lean: pose((lean + 44 * S(t, 1, f + shift), 0, 0), (0, 0, 0.03 * S(t, 1, f + shift + 0.25)))
    moves["sleigh"] = lambda t: pose((1.6 * S(t, 1, 0.15), 2.4 * S(t), 0.8 * S(t, 1, 0.3)), (0.03 * S(t), 0, 0.05 * S(t, 1, 0.4)))
    moves["santa"] = lambda t: pose((-3 + 4 * S(t, 1, 0.1), -4 * S(t, 1, -0.1), 0), (0, 0, 0.03 + 0.055 * abs(S(t, 1, 0.1))), (1, 1, 1 + 0.02 * S(t, 2)))
    act("fly", 0.9, parts, moves)


# ---------------------------------------------------------------- elf
ELF = {"body": ((0, 0, 0), None), "head": ((0, 0, 0.71), "body"), "hat": ((0, 0.02, 1.0), "head"), "arm_l": ((0.165, 0, 0.665), "body"), "arm_r": ((-0.165, 0, 0.665), "body"),
       "leg_l": ((0.085, 0, 0.42), "body"), "leg_r": ((-0.085, 0, 0.42), "body"), "mallet": ((-0.29, -0.04, 0.40), "arm_r")}


@asset("dynamic")
def elf():
    s = Shell([(0.0, 0.34), (0.20, 0.34), (0.235, 0.355), (0.205, 0.46), (0.175, 0.56), (0.165, 0.64), (0.12, 0.71), (0.0, 0.735)], 0.85, 0.02, 0.5, 0.12, 0.10, 0.5, 8)
    body = [s.mesh("Green", 24), s.band("Choc", 0.485, 0.545, 0.02, 14), ball("Gold", s.at(0, 0.515, 0.035), 0.042, (1.1, 0.6, 1.0), 8)]
    body += [ico("Gold", s.at(k * TAU / 8, 0.35, 0.02), 0.028, 1) for k in range(-3, 4)]
    zig = [prism("Red", [(-0.055, 0), (0.055, 0), (0.0, -0.11)], 0.035, (math.sin(a) * 0.15, -math.cos(a) * 0.135, 0.70), (0.35 * math.cos(a), 0.35 * math.sin(a), a), 0) for a in [TAU * k / 8 for k in range(8)]]
    body += zig + [torus("Red", (0, 0, 0.71), 0.115, 0.036, segs=12, ring=5)]
    skin = "SkinA"
    head = [ball(skin, (0, 0, 0.88), 0.20, (1.05, 0.96, 0.95), 16), ball("#c4562c", (0, 0.045, 0.915), 0.203, (1.05, 0.95, 0.95), 10)]
    head += [ball(BLUSH[skin], (0, -0.21, 0.865), 0.042, segs=8)] + [ball(BLUSH[skin], (k * 0.115, -0.155, 0.83), 0.045, (1, 0.6, 0.8), 6) for k in (-1, 1)] + eyes(0.075, -0.18, 0.90, 0.03, 6)
    head += [tube("#8a2a2a", [(-0.055, -0.183, 0.815), (0, -0.197, 0.795), (0.055, -0.183, 0.815)], 0.0165, segs=4)]
    head += [tube(skin, [(k * 0.18, 0.0, 0.885), (k * 0.27, 0.01, 0.92), (k * 0.36, 0.03, 0.98)], [0.062, 0.05, 0.016], segs=6) for k in (-1, 1)]
    path = smooth_path([(0, 0.01, 0.97), (0, 0.03, 1.10), (-0.02, 0.05, 1.20), (-0.09, 0.05, 1.27), (-0.17, 0.03, 1.26), (-0.22, 0.01, 1.19)], 2)
    n = len(path) - 1
    hat = [tube("Red", path, [0.20 * (1 - i / n) ** 0.9 + 0.022 for i in range(n + 1)], segs=12), fur_ring((0, 0.0, 0.985), 0.195, 0.185, 0.045, 14, 5, "Yellow", (-0.08, 0, 0), 0.05), ball("Gold", (-0.23, 0.005, 1.15), 0.05, segs=8)]
    arm = [tube("Green", [(0.15, 0, 0.665), (0.225, 0.0, 0.55), (0.275, -0.03, 0.44)], [0.066, 0.06, 0.056], segs=7), ball("Green", (0.155, 0, 0.665), 0.068, segs=7), ball("Red", (0.27, -0.028, 0.455), 0.066, (1, 1, 0.55), 7, (0, 0.4, 0)), ball(skin, (0.292, -0.04, 0.395), 0.06, (0.9, 1, 1.1), 8)]
    leg = [cyl("Red" if i % 2 else "White", (0.09, 0, 0.115 + 0.062 * i), 0.058, 0.063, 8) for i in range(5)]
    toe = smooth_path([(0.095, 0.05, 0.06), (0.095, -0.06, 0.065), (0.10, -0.17, 0.05), (0.105, -0.25, 0.085), (0.105, -0.265, 0.16), (0.105, -0.215, 0.185)], 2)
    leg += [tube("GreenDark", toe, [0.066, 0.078, 0.08, 0.078, 0.07, 0.062, 0.05, 0.04, 0.032, 0.028, 0.024], segs=7), ico("Gold", (0.105, -0.20, 0.195), 0.034, 1), cyl("GreenDark", (0.092, 0.0, 0.105), 0.075, 0.05, 8)]
    mallet = [cyl("WoodLight", (-0.29, -0.16, 0.40), 0.026, 0.42, 6, rot=(math.pi / 2, 0, 0)), cyl("Wood", (-0.29, -0.36, 0.40), 0.085, 0.24, 9, 0.015)]
    shapes = {"body": body, "head": head, "hat": hat, "arm_l": arm, "arm_r": mirrored(arm), "leg_l": leg, "leg_r": mirrored(leg), "mallet": mallet}
    for k, o in shapes.items():
        plain(o, "Satin")
    p = assemble(shapes, ELF)
    p["mallet"]["prop"] = 1

    act("idle", 2.0, p, {
        "body": lambda t: pose((0, 2.5 * S(t), 4 * S(t, 1, 0.2)), (0, 0, 0), (1 - 0.015 * S(t, 2), 1 - 0.015 * S(t, 2), 1 + 0.02 * S(t, 2))), "head": lambda t: pose((3 * S(t, 2), -7 * S(t, 1, -0.05), 9 * S(t, 1, 0.1))),
        "hat": lambda t: pose((4 * S(t, 2, -0.15), 8 * S(t, 1, -0.15), 0)), "arm_l": lambda t: pose((8 * S(t), -14 - 6 * S(t, 2), 0)), "arm_r": lambda t: pose((-8 * S(t), 14 + 6 * S(t, 2), 0)),
        "leg_l": lambda t: pose((0, -2.5 * S(t), 0)), "leg_r": lambda t: pose((-14 * bump(t, 0.1, 0.25) - 14 * bump(t, 0.25, 0.4), -2.5 * S(t), 0))})
    act("cheer", 1.2, p, cheer_moves(1.2, 0.26))
    act("hammer", 0.8, p, {
        "body": lambda t: pose((9 - 9 * math.cos(TAU * t), 0, 8 * math.cos(TAU * t)), (0, 0, -0.01 + 0.02 * math.cos(TAU * t))), "head": lambda t: pose((6 + 5 * S(t, 1, 0.3), 0, -8 * math.cos(TAU * t))),
        "hat": lambda t: pose((-14 * S(t, 1, 0.12), 0, 0)), "arm_r": lambda t: pose((-105 + 62 * (-math.cos(TAU * t) * 0.5 - 0.5 * math.cos(TAU * t) * abs(math.cos(TAU * t))), 0, 10)),
        "arm_l": lambda t: pose((-62 + 6 * S(t), 0, -26)), "mallet": lambda t: pose((-22 * S(t, 1, 0.0), 0, 0), (0, 0, 0), 1.0),
        "leg_l": lambda t: pose((-24 + 9 * math.cos(TAU * t), 0, 0)), "leg_r": lambda t: pose((4 + 9 * math.cos(TAU * t), 0, 0))})
    act("run", 0.6, p, {
        "body": lambda t: pose((13, 5 * S(t), -9 * math.cos(TAU * t)), (0, 0, 0.05 + 0.05 * math.cos(2 * TAU * (t - 0.08)))), "head": lambda t: pose((-9 + 4 * S(t, 2), -5 * S(t), 7 * math.cos(TAU * t))),
        "hat": lambda t: pose((-24 + 11 * S(t, 2), 9 * S(t, 1, -0.1), 0)),
        "leg_l": lambda t: pose((-10 - 50 * math.cos(TAU * t), 0, 0), (0, 0, 0.06 * max(0, -S(t)))), "leg_r": lambda t: pose((-10 + 50 * math.cos(TAU * t), 0, 0), (0, 0, 0.06 * max(0, S(t)))),
        "arm_l": lambda t: pose((-12 + 58 * math.cos(TAU * t), -18, 0)), "arm_r": lambda t: pose((-12 - 58 * math.cos(TAU * t), 18, 0))})
    act("dance", 1.6, p, {
        "body": lambda t: pose((0, 11 * S(t, 1, 0.25), 18 * S(t, 1, 0.25)), (-0.07 * S(t, 1, 0.25), 0, 0.10 * abs(S(t, 2))), (1 + 0.04 * math.cos(4 * TAU * t), 1 + 0.04 * math.cos(4 * TAU * t), 1 - 0.05 * math.cos(4 * TAU * t))),
        "head": lambda t: pose((4 * S(t, 4), -18 * S(t, 1, 0.22), 0)), "hat": lambda t: pose((9 * S(t, 4, -0.2), 20 * S(t, 1, 0.1), 0)),
        "arm_l": lambda t: pose((0, -92 - 52 * S(t, 1, 0.25) + 10 * S(t, 4), 0)), "arm_r": lambda t: pose((0, 92 - 52 * S(t, 1, 0.25) - 10 * S(t, 4), 0)),
        "leg_l": lambda t: pose((-58 * max(0, S(t)), -11 * S(t, 1, 0.25), 0)), "leg_r": lambda t: pose((-58 * max(0, -S(t)), -11 * S(t, 1, 0.25), 0))})
    # The clip added last is the pose the model is shaded and exported in, so it must start at rest.
    act("wave", 1.4, p, wave_moves(1.4))


def cheer_moves(length, height, legs=True):
    """Crouch, leap with both arms up, land, settle. For anyone with one-piece arms."""
    k = length / 1.2
    t = [x * k for x in (0, 0.16, 0.30, 0.42, 0.56, 0.68, 0.84, 1.0, 1.2)]
    z = (0, 0, 0)
    out = {"body": [(0,), (t[1], (7, 0, 0), z, (1.08, 1.08, 0.86)), (t[2], (-4, 0, 0), (0, 0, height * 0.6), (0.94, 0.94, 1.10)), (t[3], (-5, 0, 0), (0, 0, height)), (t[4], (0, 0, 0), (0, 0, height * 0.35), (0.96, 0.96, 1.06)),
                    (t[5], (5, 0, 0), z, (1.09, 1.09, 0.87)), (t[6], (-2, 0, 0), z, (0.98, 0.98, 1.03)), (t[8],)],
           "head": [(0,), (t[1], (14, 0, 0)), (t[3], (-16, 0, 0)), (t[5], (10, 0, 0)), (t[6], (-6, 0, 0)), (t[8],)],
           "hat": [(0,), (t[1], (-4, 0, 0)), (t[2], (-14, 0, 0)), (t[4], (10, 0, 0), (0, 0, 0.03)), (t[5], (-12, 0, 0)), (t[6], (8, 0, 0)), (t[8],)]}
    for side, s in (("arm_l", -1), ("arm_r", 1)):
        # (their arms already hang about 25 degrees out, so 130 is almost straight up)
        out[side] = [(0,), (t[1], (34, s * 12, 0)), (t[2], (-20, s * 126, 0)), (t[3], (0, s * 104, 0)), (t[4], (0, s * 132, 0)), (t[5], (0, s * 106, 0)), (t[6], (0, s * 126, 0)), (t[7], (-10, s * 44, 0)), (t[8],)]
    if legs:
        out["leg_l"] = [(0,), (t[1], (-6, 0, 0)), (t[3], (24, -14, 0)), (t[5], (-6, 0, 0)), (t[6],), (t[8],)]
        out["leg_r"] = [(0,), (t[1], (-6, 0, 0)), (t[3], (-26, 14, 0)), (t[5], (-6, 0, 0)), (t[6],), (t[8],)]
    return out


def wave_moves(length):
    k = length / 1.4
    z = (0, 0, 0)
    out = [(0,), (0.12 * k, (12, 4, 0)), (0.36 * k, (-12, 128, 0)), (0.50 * k, (-12, 84, 0)), (0.64 * k, (-12, 126, 0)), (0.78 * k, (-12, 84, 0)), (0.92 * k, (-12, 124, 0)), (1.04 * k, (-12, 98, 0)), (1.28 * k, (6, -4, 0)), (1.4 * k,)]
    return {"arm_r": out, "arm_l": [(0,), (0.36 * k, (0, -18, 0)), (1.0 * k, (0, -14, 0)), (1.4 * k,)],
            "body": [(0,), (0.12 * k, (3, -3, 0), z, (1.03, 1.03, 0.95)), (0.36 * k, (-2, 7, 0), z, (0.98, 0.98, 1.04)), (0.55 * k, (0, 5, 0)), (1.0 * k, (0, 6, 0)), (1.26 * k, (0, -2, 0), z, (1.02, 1.02, 0.97)), (1.4 * k,)],
            "head": [(0,), (0.12 * k, (8, 0, 0)), (0.40 * k, (-6, -14, 0)), (0.70 * k, (-2, -6, 0)), (1.0 * k, (-6, -13, 0)), (1.26 * k, (4, 2, 0)), (1.4 * k,)],
            "hat": [(0,), (0.2 * k, (4, -8, 0)), (0.5 * k, (0, 12, 0)), (0.8 * k, (0, -8, 0)), (1.1 * k, (0, 8, 0)), (1.4 * k,)],
            "leg_l": [(0,), (0.36 * k, (0, -7, 0)), (1.0 * k, (0, -6, 0)), (1.4 * k,)], "leg_r": [(0,), (0.36 * k, (0, -7, 0)), (1.0 * k, (0, -6, 0)), (1.4 * k,)]}


# ---------------------------------------------------------------- penguin
@asset("dynamic")
def penguin():
    dark = "#26324d"
    s = Shell([(0.0, 0.04), (0.18, 0.045), (0.29, 0.12), (0.335, 0.26), (0.325, 0.40), (0.275, 0.52), (0.22, 0.60), (0.0, 0.64)], 0.95)
    white = Shell([(0.0, 0.07), (0.15, 0.075), (0.24, 0.13), (0.285, 0.26), (0.275, 0.39), (0.23, 0.50), (0.17, 0.57), (0.0, 0.60)], 0.98)
    body = [s.mesh(dark, 18), move(white.mesh("FurWhite", 14), (0, -0.078, 0))[0], ball(dark, (0, 0.33, 0.13), 0.09, (0.9, 1.3, 0.6), 8, (-0.5, 0, 0))]
    n = 12
    ring = [Vector((math.sin(TAU * i / n) * 0.245, -math.cos(TAU * i / n) * 0.235, 0.575)) for i in range(n)]
    body += [tube("Red" if i % 2 else "Yellow", [ring[i], ring[(i + 1) % n]], 0.068, segs=6) for i in range(n)]
    tail = [tube("Red" if i % 2 else "Yellow", [(0.15 + 0.012 * i, -0.27 - 0.022 * i, 0.555 - 0.062 * i), (0.162 + 0.012 * i, -0.292 - 0.022 * i, 0.493 - 0.062 * i)], 0.052, segs=6) for i in range(4)]
    head = [ball(dark, (0, 0, 0.735), 0.215, (1.04, 0.98, 0.92), 16)] + [ball("FurWhite", (k * 0.078, -0.105, 0.735), 0.115, (0.95, 0.98, 1.05), 10) for k in (-1, 1)] + eyes(0.082, -0.208, 0.755, 0.031, 6)
    head += [cone("Orange", (0, -0.265, 0.695), 0.062, 0.14, 8, (math.pi / 2 + 0.1, 0, 0), 0.012)] + [ball("#ff9fa8", (k * 0.142, -0.168, 0.70), 0.034, (1, 0.5, 0.8), 6) for k in (-1, 1)]
    head += [tube(dark, [(0.0, 0.0, 0.92), (0.02, 0.02, 0.965), (0.055, 0.03, 0.975)], 0.024, segs=5, r_end=0.017)]
    wing = [ball(dark, (0.345, -0.01, 0.37), 0.17, (0.32, 0.62, 1.08), 10, (0, -0.35, 0))]
    foot = [ball("Orange", (0.125, -0.13, 0.035), 0.10, (0.95, 1.35, 0.36), 8)] + [ball("Orange", (0.125 + dx, -0.245, 0.034), 0.038, (1, 1.2, 0.8), 6) for dx in (-0.06, 0, 0.06)]
    shapes = {"body": body, "head": head, "scarf": tail, "wing_l": wing, "wing_r": mirrored(wing), "foot_l": foot, "foot_r": mirrored(foot)}
    p = assemble(shapes, {"body": ((0, 0, 0), None), "head": ((0, 0, 0.60), "body"), "scarf": ((0.15, -0.26, 0.57), "body"), "wing_l": ((0.27, 0, 0.51), "body"), "wing_r": ((-0.27, 0, 0.51), "body"),
                          "foot_l": ((0.12, 0.0, 0.06), "body"), "foot_r": ((-0.12, 0.0, 0.06), "body")}, kind="Satin")
    act("idle", 2.0, p, {
        "body": lambda t: pose((0, 4 * S(t), 0), (0, 0, 0), (1 - 0.02 * S(t, 2), 1 - 0.02 * S(t, 2), 1 + 0.025 * S(t, 2))), "head": lambda t: pose((3 * S(t, 2), -8 * S(t), 16 * S(t, 1, 0.1))), "scarf": lambda t: pose((-6 + 6 * S(t, 2), 8 * S(t, 1, -0.1), 0)),
        "wing_l": lambda t: pose((0, -10 - 10 * S(t, 2) - 20 * bump(t, 0.5, 0.62) - 20 * bump(t, 0.62, 0.74), 0)), "wing_r": lambda t: pose((0, 10 + 10 * S(t, 2) + 20 * bump(t, 0.5, 0.62) + 20 * bump(t, 0.62, 0.74), 0)),
        "foot_l": lambda t: pose((0, -4 * S(t), 0)), "foot_r": lambda t: pose((-16 * bump(t, 0.05, 0.2) - 16 * bump(t, 0.2, 0.35), -4 * S(t), 0))})
    act("waddle", 0.7, p, {
        "body": lambda t: pose((4, 14 * S(t), 11 * math.cos(TAU * t)), (0.03 * S(t), 0, 0.025 * abs(S(t)))), "head": lambda t: pose((-2, -11 * S(t, 1, -0.04), -8 * math.cos(TAU * t))), "scarf": lambda t: pose((-10 + 8 * S(t, 2), 14 * S(t, 1, -0.15), 0)),
        "wing_l": lambda t: pose((0, -34 - 14 * S(t), 0)), "wing_r": lambda t: pose((0, 34 - 14 * S(t), 0)),
        "foot_l": lambda t: pose((18 * math.cos(TAU * t), -14 * S(t), 0), (0, 0.07 * math.cos(TAU * t), 0.05 * max(0, -S(t)))), "foot_r": lambda t: pose((-18 * math.cos(TAU * t), -14 * S(t), 0), (0, -0.07 * math.cos(TAU * t), 0.05 * max(0, S(t))))})
    act("slide", 0.6, p, {
        "body": lambda t: pose((84 + 3 * S(t), 4 * S(t, 1, 0.25), 0), (0, 0.42, 0.345 + 0.012 * S(t, 2))), "head": lambda t: pose((-52 + 4 * S(t, 1, 0.2), 0, 5 * S(t, 1, 0.25))), "scarf": lambda t: pose((34 + 12 * S(t, 2), -58 + 12 * S(t, 2, 0.2), 0)),
        "wing_l": lambda t: pose((30, -58 - 14 * S(t, 2), 0)), "wing_r": lambda t: pose((30, 58 + 14 * S(t, 2), 0)), "foot_l": lambda t: pose((62 + 16 * S(t, 2), 0, 0), (0, 0.03, -0.02)), "foot_r": lambda t: pose((62 - 16 * S(t, 2), 0, 0), (0, 0.03, -0.02))})
    # The clip added last is the pose the model is shaded and exported in, so it must start at rest.
    hop = cheer_moves(1.0, 0.24, False)
    flap = {side: [(0,), (0.14, (0, s * -6, 0)), (0.25, (0, s * 135, 0)), (0.34, (0, s * 95, 0)), (0.43, (0, s * 138, 0)), (0.52, (0, s * 98, 0)), (0.62, (0, s * 135, 0)), (0.72, (0, s * 100, 0)), (0.86, (0, s * 30, 0)), (1.0,)] for side, s in (("wing_l", -1), ("wing_r", 1))}
    act("cheer", 1.0, p, {"body": hop["body"], "head": hop["head"], **flap, "scarf": [(0,), (0.25, (12, 0, 0)), (0.42, (-50, 0, 0)), (0.58, (10, 0, 0)), (0.75, (-14, 0, 0)), (1.0,)],
                          "foot_l": [(0,), (0.35, (40, 0, 0)), (0.56,), (1.0,)], "foot_r": [(0,), (0.35, (40, 0, 0)), (0.56,), (1.0,)]})


# ---------------------------------------------------------------- townsfolk
FOLK = {"body": ((0, 0, 0), None), "head": ((0, 0, 0.88), "body"), "mouth": ((0, -0.195, 0.975), "head"), "arm_l": ((0.20, 0, 0.79), "body"), "arm_r": ((-0.20, 0, 0.79), "body"), "leg_l": ((0.115, 0, 0.42), "body"),
        "leg_r": ((-0.115, 0, 0.42), "body"), "tail": ((0.02, 0.17, 0.86), "body")}


def headgear(style, m, trim, hair):
    """Hats for the crowd, sitting on a head of radius 0.2 at z = 1.06."""
    if style == "bobble":
        return [lathe(m, [(0.0, 0), (0.222, 0.0), (0.218, 0.07), (0.17, 0.145), (0.09, 0.19), (0.0, 0.20)], (0, 0.012, 1.125), 12, (-0.12, 0, 0)), fur_ring((0, 0.012, 1.135), 0.212, 0.206, 0.046, 12, 5, trim, (-0.12, 0, 0), 0.06), dot(trim, (0, 0.035, 1.355), 0.078, u=7, v=5)]
    if style == "top":
        return [lathe(m, [(0.0, 0), (0.30, 0.0), (0.30, 0.032), (0.186, 0.036), (0.172, 0.27), (0.186, 0.29), (0.0, 0.295)], (0, 0.012, 1.175), 14, (-0.07, 0.05, 0)), lathe(trim, [(0.186, 0.04), (0.196, 0.045), (0.194, 0.10), (0.180, 0.105)], (0, 0.012, 1.175), 14, (-0.07, 0.05, 0))]
    if style == "cap":
        return [ball(m, (0, -0.01, 1.185), 0.24, (0.98, 1.04, 0.46), 12, (0.10, 0, 0)), ball(m, (0, -0.20, 1.15), 0.13, (1.15, 0.85, 0.22), 7, (0.2, 0, 0)), ico(m, (0, 0.0, 1.295), 0.03, 1)]
    if style == "bonnet":
        return [ball(m, (0, 0.105, 1.095), 0.235, (1.0, 0.98, 1.05), 10), fur_ring((0, -0.045, 1.085), 0.218, 0.235, 0.05, 14, 5, trim, (math.pi / 2 - 0.12, 0, 0), 0.08), dot(trim, (0.05, -0.17, 0.875), 0.05, (1.3, 0.6, 0.8)), dot(trim, (-0.05, -0.17, 0.875), 0.05, (1.3, 0.6, 0.8))]
    if style == "fur":
        return [ball(m, (0, 0.01, 1.20), 0.205, (1.02, 1.0, 0.75), 10), fur_ring((0, 0.0, 1.175), 0.205, 0.20, 0.078, 12, 5, trim, (-0.08, 0, 0), 0.10)] + [ball(trim, (k * 0.205, 0.015, 1.04), 0.08, (0.62, 0.95, 1.35), 6) for k in (-1, 1)]
    if style == "muffs":
        return [tube(trim, [(math.sin(a) * 0.222, 0.01, 1.075 + math.cos(a) * 0.222) for a in [-1.5 + 3.0 * i / 8 for i in range(9)]], 0.024, segs=5)] + [ball(m, (k * 0.222, 0.0, 1.06), 0.08, (0.62, 1, 1), 7) for k in (-1, 1)] + [ball(hair, (0, 0.10, 1.25), 0.10, (1.1, 1, 0.9), 7)]
    if style == "stocking":
        path = [(0, 0.01, 1.13), (0, 0.03, 1.24), (0.02, 0.08, 1.33), (0.06, 0.16, 1.36), (0.10, 0.24, 1.30)]
        return [tube(m, path, [0.216, 0.17, 0.11, 0.07, 0.04], segs=10), fur_ring((0, 0.01, 1.14), 0.21, 0.205, 0.046, 12, 5, trim, (-0.1, 0, 0), 0.06), dot(trim, (0.105, 0.265, 1.26), 0.07, u=7, v=5)]
    if style == "hood":
        return [ball(m, (0, 0.105, 1.085), 0.245, (1.0, 0.98, 1.06), 10), cone(m, (0, 0.20, 1.27), 0.12, 0.20, 7, (-0.8, 0, 0), 0.02), fur_ring((0, -0.055, 1.07), 0.212, 0.23, 0.058, 14, 5, trim, (math.pi / 2 - 0.1, 0, 0), 0.12)]
    return []


def person(coat="Red", skin="SkinA", hat="bobble", hatc="Green", trim="FurWhite", scarf=("Yellow", "Red"), trousers="#39466b", hair="#4a2c1a", boots="WoodDark", mitts="Red", wide=1.0, hem=0.30,
           skates=False, beard=None, glasses=False, hands=None, long_hair=False, smile=True, tail=False, fur_hem=True, lite=False):
    """A bundled-up little person about 1.4 high, by part. hands moves the hands (x, y, z), for holding things."""
    w = wide
    s = Shell([(0.0, hem), (0.22 * w, hem), (0.30 * w, hem + 0.02), (0.285 * w, hem + 0.16), (0.262 * w, 0.62), (0.225 * w, 0.76), (0.15, 0.86), (0.0, 0.90)], 0.88, 0.03 * w, 0.55, 0.15, 0.07, hem + 0.2, 6)
    body = [s.mesh(coat, 12 if lite else 14)]
    if fur_hem:
        body += [s.ring(trim, hem + 0.045, 0.05, 0.0, 14, 4, 0.12)]
    body += [] if lite else [ico("Gold", s.at(0, z, 0.012), 0.028, 1) for z in (0.50, 0.61, 0.72)]
    n = 8
    ring = [Vector((math.sin(TAU * i / n) * 0.165, -math.cos(TAU * i / n) * 0.155, 0.855)) for i in range(n)]
    body += [tube(scarf[i % len(scarf)], [ring[i], ring[(i + 1) % n]], 0.064, segs=4 if lite else 5) for i in range(n)]
    ends = [Vector((0.02 + 0.015 * i, 0.17 + 0.082 * i, 0.86 - 0.012 * i)) for i in range(6)] if tail else [Vector((0.075 + 0.008 * i, -0.195 - 0.022 * i, 0.83 - 0.062 * i)) for i in range(4)]
    stripes = [tube(scarf[i % len(scarf)], [ends[i], ends[i + 1]], 0.052, segs=4 if lite else 5) for i in range(len(ends) - 1)]
    body += [] if tail else stripes
    blush = BLUSH[skin]
    head = [dot(skin, (0, 0, 1.06), 0.205, (1.02, 0.96, 0.98), 12, 7), dot(hair, (0, 0.04, 1.092), 0.206, (1.03, 0.96, 0.98), 8 if lite else 9, 5 if lite else 6)]
    head += [dot(blush, (0, -0.205, 1.045), 0.036)] + [dot(blush, (k * 0.115, -0.158, 1.005), 0.042, (1, 0.6, 0.8)) for k in (-1, 1)] + [dot("Coal", (k * 0.075, -0.186, 1.08), 0.028, (0.95, 0.7, 1.25)) for k in (-1, 1)]
    if long_hair:
        head += [ball(hair, (k * 0.13, 0.055, 0.95), 0.10, (0.9, 1, 1.3), 6) for k in (-1, 1)]
    if beard:
        head += [ball(beard, (0, -0.125, 0.945), 0.125, (1.12, 0.75, 0.95), 8)] + [dot(beard, (k * 0.05, -0.215, 1.0), 0.044, (1.4, 0.7, 0.7), rot=(0, k * 0.35, 0)) for k in (-1, 1)]
    elif smile:
        head += [tube("#7d2626", [(-0.05, -0.183, 0.985), (0, -0.195, 0.967), (0.05, -0.183, 0.985)], 0.0165, segs=4)]
    if glasses:
        head += [torus("Gold", (k * 0.078, -0.208, 1.08), 0.05, 0.013, (math.pi / 2, 0, 0), 8, 4) for k in (-1, 1)]
    head += headgear(hat, hatc, trim, hair)

    def arm(side):
        a = Vector((side * 0.195 * w, 0, 0.785))
        b = Vector(hands) if hands else Vector((0.335 * w + 0.02, -0.05, 0.47))
        b.x *= side
        mid = a.lerp(b, 0.5) + Vector((side * 0.035, 0.03, -0.03 if hands else 0))
        d = (b - mid).normalized()
        out = [dot(coat, a, 0.092, u=7, v=5), tube(coat, [a, mid, b], [0.09, 0.086, 0.078], segs=6), dot(mitts, b + d * 0.075, 0.082, (0.95, 1, 1.1), 7, 5)]
        out += [dot(trim, b, 0.09, u=7)] if fur_hem else []
        return out + ([] if hands else [dot(mitts, b + d * 0.05 + Vector((-side * 0.03, -0.065, 0)), 0.036, u=5)])
    if lite:
        leg = [dot(boots, (0.12, -0.045, 0.088), 0.108, (0.95, 1.42, 0.9), 7, 5), cyl(boots, (0.115, 0, 0.20), 0.09, 0.20, 5)]
    else:
        leg = [tube(trousers, [(0.115, 0, 0.46), (0.115, 0, 0.12)], 0.088, segs=6), dot(boots, (0.12, -0.045, 0.088), 0.102, (0.92, 1.42, 0.86), 8, 6), cyl(boots, (0.115, 0, 0.17), 0.10, 0.10, 7)]
    if skates:
        leg += [box("Silver", (0.12, -0.05, -0.03), (0.036, 0.36, 0.055), 0), box("Silver", (0.12, -0.15, 0.0), (0.036, 0.04, 0.06), 0), box("Silver", (0.12, 0.06, 0.0), (0.036, 0.04, 0.06), 0)]
    return {"body": body, "head": head, "arm_l": arm(1), "arm_r": arm(-1), "leg_l": leg, "leg_r": mirrored(leg), "tail": stripes if tail else None}


def skater(scale, **look):
    shapes = person(skates=True, tail=True, **look)
    for objs in shapes.values():
        move(list(flatten([objs])), (0, 0, 0.058))
    joints = {k: ((x, y, z + 0.058 if k != "body" else 0), parent) for k, ((x, y, z), parent) in FOLK.items()}
    p = assemble(shapes, joints, scale, kind="Satin")
    c = lambda t, s=0.0: math.cos(TAU * (t + s))  # noqa: E731

    # c > 0: weight on the left leg (+x) while the right one pushes out behind
    act("glide", 1.6, p, {
        "body": lambda t: pose((15 + 3 * S(t, 2), 13 * c(t), 10 * c(t, -0.05)), (0.13 * c(t, -0.06), 0, -0.02 - 0.012 * math.cos(2 * TAU * t))), "head": lambda t: pose((-12, -9 * c(t, -0.03), -9 * c(t, -0.05))),
        "leg_l": lambda t: pose((6 - 10 * c(t) + 34 * max(0, -c(t, -0.04)), -13 * c(t) - 30 * max(0, -c(t, -0.04)), 0), (0, 0, 0.05 * max(0, -c(t, -0.12)))), "leg_r": lambda t: pose((6 + 10 * c(t) + 34 * max(0, c(t, -0.04)), -13 * c(t) + 30 * max(0, c(t, -0.04)), 0), (0, 0, 0.05 * max(0, c(t, -0.12)))),
        "arm_l": lambda t: pose((44 * c(t, -0.03), -34 - 10 * c(t), 0)), "arm_r": lambda t: pose((-44 * c(t, -0.03), 34 - 10 * c(t), 0)), "tail": lambda t: pose((8 + 13 * S(t, 2, -0.1), 0, -20 * c(t, -0.12)))})
    act("spin", 1.2, p, {
        "body": lambda t: pose((3 * S(t), 3 * c(t), 360 * t), (0, 0, 0.012 * S(t, 2))), "head": lambda t: pose((-14 + 3 * S(t), 0, 0)),
        "leg_l": lambda t: pose((0, 5, 0)), "leg_r": lambda t: pose((-58 + 4 * S(t, 2), -18, 0), (0, 0, 0.06)),
        "arm_l": lambda t: pose((-78 + 4 * S(t, 2), 0, -52), (0, 0, 0)), "arm_r": lambda t: pose((-86 + 4 * S(t, 2), 0, 52)), "tail": lambda t: pose((5 + 7 * S(t, 3), 0, -58 + 7 * S(t, 2)))})


@asset("dynamic")
def skater_a():
    skater(0.97, coat="Red", skin="SkinA", hat="bobble", hatc="Red", trim="White", scarf=("White", "Green"), trousers="#39466b", hair="#d9a441", mitts="Green", long_hair=True, hem=0.36)


@asset("dynamic")
def skater_b():
    skater(0.98, coat="#2b63b8", skin="SkinC", hat="fur", hatc="#7a4a2a", trim="#c99a63", scarf=("Orange", "Yellow"), trousers="#5b3a2a", hair="#1c1410", mitts="Orange", wide=1.18, hem=0.38)


@asset("dynamic")
def skater_c():
    skater(0.94, coat="#8d4fd0", skin="SkinB", hat="muffs", hatc="Pink", trim="FurWhite", scarf=("Pink", "White"), trousers="#e8e2f2", hair="#2a1a12", mitts="Pink", wide=0.95, hem=0.26, long_hair=True)


def villager(scale, extra=None, **look):
    shapes = person(**look)
    if extra:
        extra(shapes)
    p = assemble(shapes, FOLK, scale, kind="Satin")
    act("idle", 2.4, p, {
        "body": lambda t: pose((0, 3 * S(t), 4 * S(t, 1, 0.2)), (0, 0, 0), (1 - 0.012 * S(t, 2), 1 - 0.012 * S(t, 2), 1 + 0.018 * S(t, 2))), "head": lambda t: pose((3 * S(t, 2, 0.1), -5 * S(t, 1, -0.05), 14 * S(t, 1, 0.15))),
        "arm_l": lambda t: pose((9 * S(t), -8 - 5 * S(t, 2), 0)), "arm_r": lambda t: pose((-9 * S(t), 8 + 5 * S(t, 2), 0)), "leg_l": lambda t: pose((0, -3 * S(t), 0)), "leg_r": lambda t: pose((0, -3 * S(t), 0))})
    act("cheer", 1.2, p, cheer_moves(1.2, 0.20))
    act("wave", 1.4, p, wave_moves(1.4))
    return p


@asset("dynamic")
def villager_a():
    villager(1.0, coat="GreenDark", skin="SkinA", hat="top", hatc="#2a2230", trim="Red", scarf=("Red", "Cream"), trousers="#4a4f63", hair="#8f8a86", beard="#d8d4cf", mitts="Choc", wide=1.18, hem=0.26, fur_hem=False, glasses=True)


@asset("dynamic")
def villager_b():
    villager(1.02, coat="#c2356b", skin="SkinC", hat="bonnet", hatc="#7d2350", trim="Cream", scarf=("Yellow", "Orange"), trousers="#4b2b1a", hair="#1c1410", mitts="Yellow", hem=0.14)


@asset("dynamic")
def villager_c():
    """A child with a balloon."""
    def balloon(shapes):
        bpy.data.objects.remove(shapes["arm_l"].pop())  # that mitten is a fist round the string, so no thumb
        shapes["arm_l"] += [tube("White", [(0.40, -0.09, 0.42), (0.42, -0.08, 0.95), (0.45, -0.05, 1.42)], 0.018, segs=3), dot("GlowRed", (0.46, -0.05, 1.68), 0.22, (1, 1, 1.18), 10, 6), cone("GlowRed", (0.455, -0.05, 1.41), 0.05, 0.06, 6)]
    villager(0.86, balloon, coat="Yellow", skin="SkinB", hat="stocking", hatc="#2b8f8a", trim="White", scarf=("Teal", "White"), trousers="Red", hair="#3a2417", mitts="Teal", hem=0.36, wide=1.05)


@asset("dynamic")
def villager_d():
    villager(1.0, coat="#a5602d", skin="SkinB", hat="cap", hatc="#7f8c4e", trim="Cream", scarf=("Blue", "White"), trousers="#2e3a52", hair="#2a1a12", mitts="Blue", wide=1.08, hem=0.36)


@asset("dynamic")
def carol_singers():
    root = part("base", [dot("Snow", (0.12, 0.10, -0.03), 1.0, (0.85, 0.42, 0.12), 12, 6), cyl("WoodDark", (0.48, 0.16, 0.95), 0.035, 1.9, 6), tube("WoodDark", [(0.48, 0.16, 1.86), (0.44, 0.0, 1.95), (0.42, -0.16, 1.93)], 0.03, segs=5),
                         lathe("GlowWarm", [(0.0, 0), (0.085, 0.0), (0.12, 0.22), (0.0, 0.22)], (0.42, -0.17, 1.60), 8), lathe("Iron", [(0.15, 0), (0.05, 0.10), (0.0, 0.13)], (0.42, -0.17, 1.82), 8), cyl("Iron", (0.42, -0.17, 1.59), 0.10, 0.035, 8)], (0, 0, 0))
    looks = [dict(coat="#6b2140", skin="SkinB", hat="top", hatc="#2a2230", trim="Gold", scarf=("Green", "White"), hair="#2a1a12", mitts="Choc", beard=None, wide=1.12, hem=0.24, fur_hem=False),
             dict(coat="Green", skin="SkinA", hat="hood", hatc="Green", trim="FurWhite", scarf=("Red", "Red"), hair="#b5602c", mitts="Red", hem=0.12),
             dict(coat="#2b63b8", skin="SkinC", hat="bobble", hatc="Red", trim="White", scarf=("Yellow", "Red"), hair="#1c1410", mitts="Yellow", hem=0.32)]
    parts, moves = {"base": root}, {}
    for i, (x, size, turn, look) in enumerate(((-0.86, 1.06, 0.22, looks[0]), (0.0, 1.0, 0.0, looks[1]), (0.88, 0.88, -0.22, looks[2]))):
        shapes = person(hands=(0.135, -0.33, 0.60), smile=False, lite=True, **look)
        book = [box("RedDark", (k * 0.105, -0.40, 0.685), (0.21, 0.035, 0.28), 0, (-0.75, 0, k * 0.16)) for k in (-1, 1)] + [box("White", (k * 0.10, -0.383, 0.70), (0.185, 0.035, 0.25), 0, (-0.75, 0, k * 0.16)) for k in (-1, 1)]
        shapes["body"] = [shapes["body"], shapes["leg_l"], shapes["leg_r"], shapes["arm_l"], shapes["arm_r"], book]
        shapes["mouth"] = [dot("#5a1420", (0, -0.185, 0.965), 0.05, (0.9, 0.45, 1.05), 7, 4)]
        n = i + 1
        made = assemble({k: shapes[k] for k in ("body", "head", "mouth")}, FOLK, size, (x, -0.12 * (i != 1), 0), turn, "{}_" + str(n), "Satin", root)
        parts |= {f"{k}{n}": o for k, o in made.items()}
        f = (0.0, 0.37, 0.68)[i]
        note = lambda t, f=f: 0.5 + 0.5 * math.sin(TAU * (t * 4 + f)) * math.cos(TAU * (t + f) * 1.0)  # noqa: E731
        moves[f"body{n}"] = lambda t, f=f: pose((1.5 * S(t, 2, f), 6 * S(t, 1, f), 5 * S(t, 1, f + 0.2)), (0, 0, 0.012 * (1 + S(t, 2, f))), (1, 1, 1 + 0.015 * S(t, 4, f)))
        moves[f"head{n}"] = lambda t, f=f, note=note: pose((-3 - 10 * note(t), -6 * S(t, 1, f - 0.06), 6 * S(t, 1, f)))
        moves[f"mouth{n}"] = lambda t, note=note: pose((0, 0, 0), (0, 0, -0.012 * note(t)), (0.75 + 0.4 * note(t), 1, 0.30 + 1.05 * note(t)))
    act("sing", 2.4, parts, moves)


if __name__ == "__main__":
    main()
