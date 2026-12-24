"""Festive Trail modelling kit: palette, chunky primitives, snowfall, windows, lights,
rigid-part animation, previews and export. Every model script imports this.

Conventions
  * 1 unit = 1 Godot unit. Z is up. Models stand on z = 0 and FACE -Y (towards the camera).
  * Colours live in a vertex colour layer called "Col"; there are only five materials:
    Matte, Satin, Shiny, Glow (lights up) and Tint (recoloured per team in the game).
  * Primitives return ordinary objects with real geometry (no modifiers).
"""
import fcntl
import math
import os
import random
import sys
import tempfile

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MODELS = os.path.join(ROOT, "assets", "models")
TAU = math.tau

# name: (sRGB hex, material kind)
PALETTE = {
    # winter
    "Snow": ("#f2f6ff", "Matte"), "SnowShade": ("#d5e1f7", "Matte"), "Ice": ("#a9def4", "Shiny"),
    "IceDeep": ("#5cb2de", "Shiny"), "IceWhite": ("#dff3fb", "Shiny"),
    # wood, stone, metal
    "Wood": ("#7d4c2c", "Matte"), "WoodDark": ("#4b2b1a", "Matte"), "WoodLight": ("#b07843", "Matte"),
    "Plank": ("#93603a", "Matte"), "Bark": ("#5a3b28", "Matte"),
    "Stone": ("#7f889c", "Matte"), "StoneDark": ("#535b70", "Matte"), "StoneLight": ("#aab3c6", "Matte"),
    "Brick": ("#ad4b3a", "Matte"), "BrickDark": ("#7f3429", "Matte"),
    "Gold": ("#ffc23a", "Shiny"), "Brass": ("#cf942d", "Shiny"), "Silver": ("#cdd6e2", "Shiny"),
    "Iron": ("#2b303b", "Satin"), "Copper": ("#c06a3c", "Shiny"),
    # painted walls and roofs
    "PlasterCream": ("#f6e6c9", "Matte"), "PlasterPink": ("#ecb5a2", "Matte"), "PlasterBlue": ("#9fbfdc", "Matte"),
    "PlasterGreen": ("#aecb9d", "Matte"), "PlasterYellow": ("#f5cf7b", "Matte"), "PlasterWhite": ("#f8f3e8", "Matte"),
    "RoofRed": ("#a92c2d", "Matte"), "RoofGreen": ("#2c6b4b", "Matte"), "RoofBlue": ("#345388", "Matte"),
    "RoofBrown": ("#5d3b2b", "Matte"), "RoofPlum": ("#6a3560", "Matte"),
    # festive
    "Red": ("#d62b37", "Satin"), "RedDark": ("#9c1a28", "Satin"), "Green": ("#1f8f4e", "Satin"),
    "GreenDark": ("#13573a", "Matte"), "Pine": ("#1c5f3f", "Matte"), "PineLight": ("#2f8053", "Matte"),
    "PineDark": ("#12432f", "Matte"), "White": ("#fbfaf5", "Satin"), "Cream": ("#fff1d6", "Satin"),
    "Blue": ("#2d76d2", "Satin"), "Purple": ("#8d4fd0", "Satin"), "Orange": ("#ff8a2b", "Satin"),
    "Yellow": ("#ffd23c", "Satin"), "Pink": ("#ff82ab", "Satin"), "Teal": ("#2bb3a3", "Satin"),
    # sweets
    "Ginger": ("#c1743a", "Matte"), "GingerDark": ("#934f25", "Matte"), "Icing": ("#fff8f2", "Satin"),
    "CandyRed": ("#ea2440", "Shiny"), "CandyPink": ("#ff86b0", "Shiny"), "Mint": ("#93e8ca", "Shiny"),
    "GumGreen": ("#5ed254", "Shiny"), "GumPurple": ("#a263ea", "Shiny"), "GumYellow": ("#ffd640", "Shiny"),
    "GumOrange": ("#ff9233", "Shiny"), "GumBlue": ("#46a8ff", "Shiny"), "Choc": ("#53301f", "Satin"),
    "ChocLight": ("#8a5636", "Satin"),
    # characters
    "HumbugPlum": ("#4a2145", "Shiny"), "HumbugCream": ("#f6e7c6", "Shiny"), "Wrapper": ("#8a4fb5", "Shiny"),
    "Liquorice": ("#18151d", "Satin"),
    "SkinA": ("#f6c8a2", "Matte"), "SkinB": ("#cb9066", "Matte"), "SkinC": ("#7d4d30", "Matte"),
    "FurWhite": ("#f7f4ee", "Matte"), "YetiFur": ("#eaf3fc", "Matte"), "YetiSkin": ("#8fbbdc", "Matte"),
    "Deer": ("#a0663a", "Matte"), "DeerLight": ("#d9b083", "Matte"), "Antler": ("#d0ac76", "Matte"),
    "Coal": ("#1b1d25", "Satin"), "Carrot": ("#ff7b22", "Satin"),
    # things that light up. The number is the emission strength in previews and in the light bake
    "GlowWindow": ("#ffb95a", "Glow"), "GlowWarm": ("#ffcf80", "Glow"), "GlowWhite": ("#fff0cf", "Glow"),
    "GlowRed": ("#ff4136", "Glow"), "GlowGreen": ("#4bea6c", "Glow"), "GlowBlue": ("#4facff", "Glow"),
    "GlowPink": ("#ff78bb", "Glow"), "GlowYellow": ("#ffd83d", "Glow"), "GlowPlum": ("#c873ff", "Glow"),
    "GlowIce": ("#8fe6ff", "Glow"),
    # becomes the team colour in the game
    "Tint": ("#d62b37", "Tint"),
}
FAIRY = ["GlowRed", "GlowYellow", "GlowGreen", "GlowBlue", "GlowPink"]
KINDS = {"Matte": (0.92, 0.0), "Satin": (0.45, 0.0), "Shiny": (0.16, 0.25), "Glow": (0.5, 0.0), "Tint": (0.38, 0.0)}
GLOW_STRENGTH = 4.0

rng = random.Random(24)


# ---------------------------------------------------------------- colour and materials
def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgb(name):
    """Linear RGB of a palette name or a '#rrggbb' string."""
    code = PALETTE[name][0] if name in PALETTE else name
    code = code.lstrip("#")
    return tuple(srgb_to_linear(int(code[i:i + 2], 16) / 255) for i in (0, 2, 4))


def kind_of(name):
    return PALETTE[name][1] if name in PALETTE else "Matte"


def material(kind):
    m = bpy.data.materials.get(kind)
    if m:
        return m
    rough, metal = KINDS[kind]
    m = bpy.data.materials.new(kind)
    m.use_nodes = True
    tree = m.node_tree
    b = tree.nodes["Principled BSDF"]
    col = tree.nodes.new("ShaderNodeVertexColor")
    col.layer_name = "Col"
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if kind == "Glow":
        b.inputs["Base Color"].default_value = (0, 0, 0, 1)
        tree.links.new(col.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = GLOW_STRENGTH
    else:
        tree.links.new(col.outputs["Color"], b.inputs["Base Color"])
    return m


def paint(o, name, jitter=0.035):
    """Give a whole object one palette colour, very slightly varied so it feels hand-made."""
    me = o.data
    c = rgb(name)
    kind = kind_of(name)
    k = 1.0 + (rng.uniform(-jitter, jitter) if kind != "Glow" else 0.0)
    if "Col" not in me.color_attributes:
        me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    me.color_attributes.active_color = me.color_attributes["Col"]
    data = np.tile(np.array([c[0] * k, c[1] * k, c[2] * k, 1.0], dtype=np.float32), len(me.loops))
    me.color_attributes["Col"].data.foreach_set("color", data)
    me.materials.clear()
    me.materials.append(material(kind))
    me.polygons.foreach_set("material_index", np.zeros(len(me.polygons), dtype=np.int32))
    return o


# ---------------------------------------------------------------- building meshes
def from_bmesh(bm, name, loc=(0, 0, 0), rot=(0, 0, 0), sharp=38, label="part"):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(label)
    bm.to_mesh(me)
    bm.free()
    me.set_sharp_from_angle(angle=math.radians(sharp))
    o = bpy.data.objects.new(label, me)
    bpy.context.scene.collection.objects.link(o)
    me.transform(Matrix.Translation(loc) @ Euler(rot).to_matrix().to_4x4())
    return paint(o, name)


def box(m, loc, size, bevel=0.04, rot=(0, 0, 0), taper=1.0):
    """A chunky bevelled box, centred on loc. taper < 1 narrows the top."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        k = taper if v.co.z > 0 else 1.0
        v.co = Vector((v.co.x * size[0] * k, v.co.y * size[1] * k, v.co.z * size[2]))
    b = min(bevel, min(size) * 0.45)
    if b > 0.001:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b, segments=2, profile=0.6, affect="EDGES")
    return from_bmesh(bm, m, loc, rot)


def cyl(m, loc, r, h, segs=20, bevel=0.0, rot=(0, 0, 0), r2=None):
    """A cylinder or cone frustum centred on loc (r at the bottom, r2 at the top)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r if r2 is None else max(r2, 0.0), depth=h)
    if bevel > 0.001:
        rims = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-5]
        bmesh.ops.bevel(bm, geom=rims, offset=bevel, segments=2, profile=0.6, affect="EDGES")
    return from_bmesh(bm, m, loc, rot)


def cone(m, loc, r, h, segs=18, rot=(0, 0, 0), tip=0.0):
    return cyl(m, loc, r, h, segs, 0.0, rot, tip)


def ball(m, loc, r, scale=(1, 1, 1), segs=18, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=max(6, segs * 2 // 3), radius=r)
    for v in bm.verts:
        v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
    return from_bmesh(bm, m, loc, rot, sharp=80)


def ico(m, loc, r, sub=1, scale=(1, 1, 1), rough=0.0, sharp=80):
    """An icosphere. Use sub=1 for tiny bulbs, or rough > 0 with sharp=20 for rocks."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    seed = Vector((rng.uniform(0, 90), rng.uniform(0, 90), rng.uniform(0, 90)))
    for v in bm.verts:
        if rough:
            v.co *= 1.0 + rough * noise.noise(v.co * (1.6 / r) + seed)
        v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
    return from_bmesh(bm, m, loc, sharp=sharp)


def torus(m, loc, major, minor, rot=(0, 0, 0), segs=24, ring=10, arc=1.0):
    pts = [Vector((math.cos(TAU * arc * i / segs) * major, math.sin(TAU * arc * i / segs) * major, 0)) for i in range(segs + (arc < 1))]
    o = tube(m, pts, minor, closed=arc >= 1.0, segs=ring)
    o.data.transform(Matrix.Translation(loc) @ Euler(rot).to_matrix().to_4x4())
    return o


def tube(m, points, r, closed=False, segs=8, r_end=None):
    """A round tube through a list of points. r may be a number, or a list with one radius per point."""
    pts = [Vector(p) for p in points]
    n = len(pts)
    radii = list(r) if isinstance(r, (list, tuple)) else [r + ((r_end if r_end is not None else r) - r) * i / max(1, n - 1) for i in range(n)]
    bm = bmesh.new()
    rings, up = [], None
    for i, p in enumerate(pts):
        a = pts[(i - 1) % n] if closed or i > 0 else p
        b = pts[(i + 1) % n] if closed or i < n - 1 else p
        t = (b - a).normalized()
        if up is None:
            up = t.orthogonal().normalized()
        up = (up - t * up.dot(t)).normalized()
        side = t.cross(up)
        rings.append([bm.verts.new(p + (up * math.cos(TAU * k / segs) + side * math.sin(TAU * k / segs)) * radii[i]) for k in range(segs)])
    for i in range(n if closed else n - 1):
        x, y = rings[i], rings[(i + 1) % n]
        for k in range(segs):
            bm.faces.new((x[k], x[(k + 1) % segs], y[(k + 1) % segs], y[k]))
    if not closed:
        bm.faces.new(reversed(rings[0]))
        bm.faces.new(rings[-1])
    return from_bmesh(bm, m, sharp=60)


def lathe(m, profile, loc=(0, 0, 0), segs=24, rot=(0, 0, 0), sharp=38):
    """Spin a list of (radius, z) points around the z axis. Good for bells, pots, domes, lamps."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r < 1e-4:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(TAU * k / segs), r * math.sin(TAU * k / segs), z)) for k in range(segs)])
    for x, y in zip(rings, rings[1:]):
        for k in range(segs):
            q = [x[k % len(x)], x[(k + 1) % len(x)], y[(k + 1) % len(y)], y[k % len(y)]]
            q = list(dict.fromkeys(q))
            if len(q) > 2:
                bm.faces.new(q)
    for ring, end in ((rings[0], True), (rings[-1], False)):
        if len(ring) > 2:
            bm.faces.new(ring if not end else list(reversed(ring)))
    return from_bmesh(bm, m, loc, rot, sharp)


def prism(m, outline, depth, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.03):
    """Extrude a flat outline of (x, z) points along y, centred on loc. Good for gables, signs, stars."""
    bm = bmesh.new()
    front = [bm.verts.new((x, -depth / 2, z)) for x, z in outline]
    back = [bm.verts.new((x, depth / 2, z)) for x, z in outline]
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    n = len(outline)
    for i in range(n):
        bm.faces.new((front[i], back[i], back[(i + 1) % n], front[(i + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.001:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, depth * 0.45), segments=2, profile=0.6, affect="EDGES", clamp_overlap=True)
    return from_bmesh(bm, m, loc, rot)


def star(m, loc, outer, inner=None, depth=0.1, points=5, rot=(0, 0, 0)):
    inner = inner or outer * 0.45
    pts = [((outer if i % 2 == 0 else inner) * math.cos(TAU * i / (points * 2) + math.pi / 2),
            (outer if i % 2 == 0 else inner) * math.sin(TAU * i / (points * 2) + math.pi / 2)) for i in range(points * 2)]
    return prism(m, pts, depth, loc, rot, bevel=depth * 0.3)


def text(m, words, loc, size=0.3, depth=0.05, rot=(math.pi / 2, 0, 0), font="LilitaOne-Regular.ttf"):
    """Raised lettering, centred on loc and readable from -Y."""
    cu = bpy.data.curves.new("text", "FONT")
    cu.body, cu.size, cu.extrude, cu.align_x, cu.align_y = words, size, depth / 2, "CENTER", "CENTER"
    cu.resolution_u = 2
    cu.font = bpy.data.fonts.load(os.path.join(ROOT, "assets", "fonts", font), check_existing=True)
    o = bpy.data.objects.new("text", cu)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o)
    mo = bpy.data.objects.new("text", me)
    bpy.context.scene.collection.objects.link(mo)
    me.transform(Matrix.Translation(loc) @ Euler(rot).to_matrix().to_4x4())
    return paint(mo, m)


def clay(objs, voxel=0.045, smooth=6):
    """Melt several shapes into one soft, seamless clay form (for faces, bodies, snow piles).
    Colours are carried over from whichever original shape was closest."""
    sources = []
    for o in objs:
        cols = np.empty(len(o.data.loops) * 4, dtype=np.float32)
        o.data.color_attributes["Col"].data.foreach_get("color", cols)
        sources.append((BVHTree.FromPolygons([v.co for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons]),
                        cols[:4].copy(), o.data.materials[0]))
    base = join(objs, "clay")
    mod = base.modifiers.new("Remesh", "REMESH")
    mod.mode, mod.voxel_size, mod.use_smooth_shade = "VOXEL", voxel, True
    if smooth:
        s = base.modifiers.new("Smooth", "SMOOTH")
        s.factor, s.iterations = 0.5, smooth
    apply_modifiers(base)
    me = base.data
    kinds = []
    for _, _, material_ in sources:
        if material_ not in kinds:
            kinds.append(material_)
    me.materials.clear()
    for k in kinds:
        me.materials.append(k)
    if "Col" in me.color_attributes:
        me.color_attributes.remove(me.color_attributes["Col"])
    layer = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    me.color_attributes.active_color = layer
    out = np.empty((len(me.loops), 4), dtype=np.float32)
    for p in me.polygons:
        best = min(sources, key=lambda s: s[0].find_nearest(p.center)[3] or 0.0)
        out[p.loop_start:p.loop_start + p.loop_total] = best[1]
        p.material_index = kinds.index(best[2])
        p.use_smooth = True
    layer.data.foreach_set("color", out.ravel())
    return base


def apply_modifiers(o):
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    old = o.data
    o.modifiers.clear()
    o.data = me
    bpy.data.meshes.remove(old)
    return o


def join(objs, name="joined"):
    """Merge objects into the first one and return it."""
    objs = [o for o in objs if o is not None]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    objs[0].name = objs[0].data.name = name
    return objs[0]


def move(objs, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    """Move finished geometry (rotates and scales about the origin first)."""
    objs = objs if isinstance(objs, (list, tuple)) else [objs]
    s = (scale,) * 3 if isinstance(scale, (int, float)) else scale
    m = Matrix.Translation(loc) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal((*s, 1.0))
    for o in objs:
        if o.type == "MESH":
            o.data.transform(m)
            if s[0] * s[1] * s[2] < 0:
                o.data.flip_normals()
        else:
            o.location = m @ o.location
    return objs


def mirrored(objs):
    """Copies of finished objects with the geometry flipped left to right (x becomes -x)."""
    out = []
    for o in flatten([objs]):
        c = o.copy()
        c.data = o.data.copy()
        bpy.context.scene.collection.objects.link(c)
        out.append(c)
    return move(out, scale=(-1, 1, 1))


def slim(o, triangles):
    """Reduce a heavy mesh (usually clay) to about this many triangles."""
    now = sum(len(p.vertices) - 2 for p in o.data.polygons)
    if now > triangles:
        o.modifiers.new("Slim", "DECIMATE").ratio = triangles / now
        apply_modifiers(o)
    return o


# ---------------------------------------------------------------- snow
def snowfall(objs, depth=0.09, res=0.07, max_slope=52, min_z=0.05, skip_glow=True):
    """Let snow settle on top of finished objects, the way it really falls: rays come down on a
    grid, gentle slopes collect a soft pillow, and it thins out towards every edge."""
    pts, polys, off = [], [], 0
    for o in objs:
        if o.type != "MESH" or (skip_glow and all(m and m.name == "Glow" for m in o.data.materials)):
            continue
        pts += [v.co.copy() for v in o.data.vertices]
        polys += [tuple(i + off for i in p.vertices) for p in o.data.polygons]
        off = len(pts)
    tree = BVHTree.FromPolygons(pts, polys)
    xs, ys, zs = zip(*pts)
    x0, y0, top = min(xs) - res, min(ys) - res, max(zs) + 1.0
    nx, ny = int((max(xs) - x0) / res) + 3, int((max(ys) - y0) / res) + 3
    z = np.full((nx, ny), np.nan)
    limit = math.cos(math.radians(max_slope))
    for i in range(nx):
        for j in range(ny):
            hit, normal, _, _ = tree.ray_cast(Vector((x0 + i * res, y0 + j * res, top)), Vector((0, 0, -1)))
            if hit and abs(normal.z) > limit and hit.z > min_z:
                z[i, j] = hit.z
    jump = res * math.tan(math.radians(max_slope)) + 0.05
    quads = [(i, j) for i in range(nx - 1) for j in range(ny - 1)
             if not np.isnan(c := z[i:i + 2, j:j + 2]).any() and c.max() - c.min() < jump * 1.4]
    if not quads:
        return None
    solid = np.zeros((nx + 1, ny + 1), dtype=bool)
    for i, j in quads:
        solid[i + 1, j + 1] = True
    # How many cells deep is each corner? That sets how thick the snow is there.
    inside = solid[:-1, :-1] & solid[1:, :-1] & solid[:-1, 1:] & solid[1:, 1:]
    deep, layer = np.zeros((nx, ny)), inside.copy()
    for _ in range(max(2, int(depth * 2.2 / res) + 1)):
        deep += layer
        p = np.pad(layer, 1)
        layer = layer & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    deep = np.clip(deep * res / (depth * 2.2), 0, 1)
    seed = rng.uniform(0, 50)
    bm = bmesh.new()
    vert = {}
    for i, j in quads:
        for k in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
            if k not in vert:
                x, y, d = x0 + k[0] * res, y0 + k[1] * res, deep[k]
                lump = 1.0 + 0.35 * noise.noise(Vector((x * 1.7, y * 1.7, seed)))
                vert[k] = bm.verts.new((x, y, z[k] + depth * lump * math.sqrt(1 - (1 - d) ** 2) - (0.012 if d == 0 else 0)))
        bm.faces.new([vert[k] for k in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))])
    # Round off the staircase edges left by the grid.
    edge = [v for v in bm.verts if v.is_boundary]
    for _ in range(3):
        goal = {v: sum((e.other_vert(v).co for e in v.link_edges if e.is_boundary), Vector()) / 2 for v in edge
                if sum(e.is_boundary for e in v.link_edges) == 2}
        for v, c in goal.items():
            v.co = v.co.lerp(c, 0.6)
    return from_bmesh(bm, "Snow", sharp=75, label="snow")


def snow_slab(a, b, c, d, depth=0.15, droop=0.05, cover=0.74, steps=(18, 9)):
    """A thick, soft blanket on one roof slope. a-b is the ridge, d-c is the eave below it.
    cover is how far down the slope it reaches: below 1 the roof colour shows along the eaves."""
    a, b, c, d = (Vector(p) for p in (a, b, c, d))
    n = (b - a).cross(d - a).normalized()
    n = n if n.z > 0 else -n
    nu, nv = steps
    seed = rng.uniform(0, 50)
    bm = bmesh.new()
    top, under = [], []
    for j in range(nv + 1):
        v = j / nv
        top.append([])
        under.append([])
        for i in range(nu + 1):
            u = i / nu
            wave = 0.5 + 0.5 * noise.noise(Vector((u * 5.0 + seed, 0.0, 0.0)))
            vv = v * cover * (0.90 + 0.24 * wave)
            p = a.lerp(b, u).lerp(d.lerp(c, u), vv)
            edge = (1 - abs(2 * u - 1) ** 9) * (1 - max(0.0, v) ** 5)
            lump = 1.0 + 0.3 * noise.noise(Vector((u * 4 + seed, v * 3, 1.0)))
            drop = Vector((0, 0, -droop * wave * max(0.0, v - 0.75) * 4))
            top[j].append(bm.verts.new(p + n * depth * lump * (0.25 + 0.75 * max(0.0, edge) ** 0.5) + drop))
            under[j].append(bm.verts.new(p + n * 0.005 + drop * 1.15))
    for j in range(nv):
        for i in range(nu):
            bm.faces.new((top[j][i], top[j][i + 1], top[j + 1][i + 1], top[j + 1][i]))
    rim = [(0, i) for i in range(nu + 1)] + [(j, nu) for j in range(1, nv + 1)] + [(nv, i) for i in range(nu - 1, -1, -1)] + [(j, 0) for j in range(nv - 1, 0, -1)]
    for (j, i), (j2, i2) in zip(rim, rim[1:] + rim[:1]):
        bm.faces.new((top[j][i], under[j][i], under[j2][i2], top[j2][i2]))
    keep = {under[j][i] for j, i in rim}
    bmesh.ops.delete(bm, geom=[v for row in under for v in row if v not in keep], context="VERTS")
    return from_bmesh(bm, "Snow", sharp=75, label="snow")


def snow_pile(loc, r, h, flat=1.0):
    """A soft mound, for drifts against walls and the bases of things."""
    o = ico("Snow", (0, 0, 0), 1.0, sub=3, rough=0.22)
    o.data.transform(Matrix.Translation((loc[0], loc[1], loc[2] - h * 0.25)) @ Matrix.Diagonal((r, r * flat, h * 1.25, 1)))
    return o


def icicles(a, b, count=8, longest=0.22):
    a, b = Vector(a), Vector(b)
    out = []
    for i in range(count):
        h = longest * rng.uniform(0.35, 1.0)
        p = a.lerp(b, (i + rng.uniform(0.2, 0.8)) / count)
        out.append(cone("IceWhite", p - Vector((0, 0, h / 2)), 0.028, h, 6, (math.pi, 0, 0)))
    return out


# ---------------------------------------------------------------- lights and building parts
def light(loc, energy=40.0, radius=0.12, color="#ffb765"):
    """A real light for the light bake (and the preview). Not exported as geometry."""
    data = bpy.data.lights.new("bake_light", "POINT")
    data.energy, data.shadow_soft_size, data.color = energy, radius, rgb(color)
    o = bpy.data.objects.new("bake_light", data)
    o.location = loc
    bpy.context.scene.collection.objects.link(o)
    return o


def window(loc, w=0.42, h=0.55, facing=0.0, frame="White", glow="GlowWindow", arch=False, sill=True, shutters=None):
    """A lit window with frame, bars and a snowy sill. facing is a turn about z: 0 looks to -Y."""
    z = 0.0
    out = [box(glow, (0, 0.02, z), (w, 0.04, h), 0.0)]
    t = 0.055
    out += [box(frame, (sx * (w / 2 + t / 2), 0, z), (t, 0.11, h + 2 * t), 0.015) for sx in (-1, 1)]
    out += [box(frame, (0, 0, z - h / 2 - t / 2), (w, 0.11, t), 0.015), box(frame, (0, 0, z), (w, 0.07, t * 0.65), 0.0),
            box(frame, (0, 0, z), (t * 0.65, 0.07, h), 0.0)]
    if arch:
        r = w / 2
        fan = [(r * math.cos(math.pi * i / 10), h / 2 + r * math.sin(math.pi * i / 10)) for i in range(11)]
        out.append(prism(glow, fan, 0.04, (0, 0.02, 0), bevel=0))
        out.append(tube(frame, [(x * 1.12, 0, h / 2 + (zz - h / 2) * 1.12) for x, zz in fan], 0.035, segs=6))
    else:
        out.append(box(frame, (0, 0, z + h / 2 + t / 2), (w + 2 * t, 0.11, t), 0.015))
    if shutters:
        out += [box(shutters, (sx * (w / 2 + t + w * 0.24), 0.01, z), (w * 0.44, 0.05, h + t), 0.015) for sx in (-1, 1)]
    if sill:
        out.append(box(frame, (0, -0.05, z - h / 2 - t), (w + 0.2, 0.18, 0.05), 0.015))
        out.append(ball("Snow", (0, -0.06, z - h / 2 - t + 0.035), 0.5, (w + 0.12, 0.17, 0.10), 12))
    return move(out, loc, (0, 0, facing))


def door(loc, w=0.55, h=1.05, facing=0.0, color="Red", frame="White", wreath_=True):
    """A door standing on loc, with a step and a wreath."""
    out = [box(color, (0, 0, h / 2), (w, 0.08, h), 0.02),
           box(frame, (0, 0.01, h + 0.05), (w + 0.22, 0.14, 0.10), 0.02), ball("Gold", (w * 0.33, -0.07, h * 0.47), 0.035, segs=8),
           box("Stone", (0, -0.17, 0.04), (w + 0.3, 0.34, 0.09), 0.03)]
    out += [box(frame, (sx * (w / 2 + 0.05), 0.01, h / 2), (0.10, 0.14, h), 0.02) for sx in (-1, 1)]
    out += [box(color, (sx * w * 0.22, -0.045, h * k), (w * 0.3, 0.03, h * 0.3), 0.012) for sx in (-1, 1) for k in (0.27, )]
    if wreath_:
        out += wreath((0, -0.08, h * 0.72), 0.16)
    return move(out, loc, (0, 0, facing))


def wreath(loc, r=0.18, facing=0.0):
    out = [torus("Pine", (0, 0, 0), r, r * 0.34, (math.pi / 2, 0, 0), 16, 7)]
    out += [ico("Red", (r * math.cos(a), -r * 0.32, r * math.sin(a)), r * 0.13, 1) for a in (0.5, 1.9, 3.0, 4.1, 5.6)]
    out += [ball("Red", (s * r * 0.3, -r * 0.35, -r * 0.95), r * 0.3, (1.1, 0.5, 0.75), 8) for s in (-1, 1)]
    return move(out, loc, (0, 0, facing))


def fairy_lights(points, spacing=0.22, sag=0.10, size=0.036, colors=None):
    """A wire hung between points with coloured bulbs. The game makes them twinkle."""
    colors = colors or FAIRY
    out, k = [], rng.randrange(5)
    for a, b in zip(points, points[1:]):
        a, b = Vector(a), Vector(b)
        n = max(2, int((b - a).length / spacing))
        line = [a.lerp(b, i / n) - Vector((0, 0, sag * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)]
        out.append(tube("Iron", line, 0.008, segs=4))
        for p in line[:-1]:
            out.append(ico(colors[k % len(colors)], p - Vector((0, 0, size)), size, 1, (1, 1, 1.3)))
            k += 1
    return out


def garland(points, r=0.06, sag=0.12, berries=True):
    out = []
    for a, b in zip(points, points[1:]):
        a, b = Vector(a), Vector(b)
        line = [a.lerp(b, i / 10) - Vector((0, 0, sag * 4 * (i / 10) * (1 - i / 10))) for i in range(11)]
        out.append(tube("Pine", line, [r * (0.8 + 0.4 * rng.random()) for _ in line], segs=6))
        if berries:
            out += [ico("Red", p + Vector((0, -r * 0.8, rng.uniform(-r, r) * 0.6)), r * 0.42, 1) for p in line[1:-1:2]]
    return out


def shingles(a, b, c, d, m, rows=4, size=0.25, reach=0.55):
    """Rows of slightly uneven roof tiles on the lower part of a slope. a-b is the ridge, d-c the eave."""
    a, b, c, d = (Vector(p) for p in (a, b, c, d))
    along, down = (b - a), (d - a)
    n = along.cross(down).normalized()
    n = n if n.z > 0 else -n
    count = max(3, int(along.length / size))
    bm = bmesh.new()
    x, y = along.normalized(), down.normalized()
    step = down.length * reach / rows
    for r in range(rows):
        for i in range(count + (r % 2)):
            u = (i + 0.5 - 0.5 * (r % 2)) / count
            half = size * 0.47 if 0 < u < 1 else size * 0.24
            p = a + along * min(max(u, 0.012), 0.988) + y * (down.length - step * (r + 0.42)) + n * (0.022 + rng.uniform(0, 0.012))
            tilt = n * 0.022
            q = [p - x * half - y * step * 0.62 - tilt, p + x * half - y * step * 0.62 - tilt,
                 p + x * half + y * step * 0.42 + tilt, p + x * half * 0.6 + y * step * 0.62 + tilt,
                 p - x * half * 0.6 + y * step * 0.62 + tilt, p - x * half + y * step * 0.42 + tilt]
            top = [bm.verts.new(k + n * 0.02) for k in q]
            low = [bm.verts.new(k - n * 0.03) for k in q]
            bm.faces.new(top)
            for k in range(1, 6):
                bm.faces.new((top[k], low[k], low[(k + 1) % 6], top[(k + 1) % 6]))
    return from_bmesh(bm, m, sharp=20, label="shingles")


def gable_roof(w, d, z, rise, m="RoofRed", over=0.22, thick=0.09, snow=0.17, ice=True, cover=0.74):
    """A pitched roof with the ridge along x, sitting on walls w wide and d deep whose tops are at z."""
    hx, hy = w / 2 + over, d / 2
    slope = rise / hy
    eave_y, eave_z = hy + over, z - over * slope
    ridge = z + rise
    out = []
    for s in (-1, 1):
        ang = math.atan2(rise, hy)
        length = math.hypot(eave_y, ridge - eave_z)
        mid = Vector((0, s * eave_y / 2, (ridge + eave_z) / 2 + thick / 2))
        out.append(box(m, mid, (hx * 2, length, thick), 0.025, (-s * ang, 0, 0)))
        lift = Vector((0, -s * -math.sin(ang), math.cos(ang))) * thick
        q = [Vector((-hx + 0.03, 0, ridge)), Vector((hx - 0.03, 0, ridge)), Vector((hx - 0.03, s * eave_y, eave_z)), Vector((-hx + 0.03, s * eave_y, eave_z))]
        out.append(shingles(*[p + lift * 1.02 for p in q], m, rows=4 if w > 1 else 3, size=0.25 if w > 1 else 0.14))
        if snow:
            out.append(snow_slab(*[p + lift for p in q], depth=snow, cover=cover))
        if ice and s == -1:
            out += icicles((-hx + 0.1, -eave_y - 0.02, eave_z + 0.02), (hx - 0.1, -eave_y - 0.02, eave_z + 0.02), int(w * 4))
    return out


def chimney(loc, h=0.8, w=0.34, m="Brick"):
    x, y, z = loc
    return [box(m, (x, y, z + h / 2), (w, w, h), 0.03), box("StoneLight", (x, y, z + h), (w + 0.1, w + 0.1, 0.09), 0.02),
            ball("Snow", (x, y, z + h + 0.05), 0.5, (w + 0.08, w + 0.08, 0.2), 12)]


def lamp(loc, h=2.0, glow="GlowWarm", energy=90.0):
    """A cast-iron lamp post with a snowy cap and a real light in it."""
    x, y, z = loc
    out = [lathe("Iron", [(0.14, 0), (0.14, 0.08), (0.08, 0.14), (0.045, 0.3), (0.035, h * 0.6), (0.05, h * 0.62), (0.035, h * 0.65), (0.03, h - 0.3), (0.09, h - 0.25), (0.0, h - 0.24)], (x, y, z), 10),
           lathe(glow, [(0.0, 0), (0.07, 0.0), (0.11, 0.24), (0.0, 0.24)], (x, y, z + h - 0.24), 6),
           lathe("Iron", [(0.14, 0), (0.05, 0.10), (0.0, 0.14)], (x, y, z + h), 6),
           ball("Snow", (x, y, z + h + 0.06), 0.12, (1, 1, 0.6), 10), light((x, y - 0.02, z + h - 0.10), energy, 0.10)]
    return out


# ---------------------------------------------------------------- assets: registry, parts, animation
ASSETS = {}


def asset(kind="static"):
    """Register a model. Static models are baked into the world; dynamic ones are exported as
    their own .glb with named parts and animations."""
    def wrap(fn):
        ASSETS[fn.__name__] = (fn, kind)
        return fn
    return wrap


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for pool in (bpy.data.meshes, bpy.data.lights, bpy.data.actions, bpy.data.cameras, bpy.data.curves):
        for item in list(pool):
            pool.remove(item)


def flatten(items):
    for i in items:
        if isinstance(i, (list, tuple)):
            yield from flatten(i)
        elif i is not None:
            yield i


def part(name, objs, pivot=(0, 0, 0), parent=None):
    """Join objects into one named moving part whose origin is at pivot (world coordinates)."""
    o = join(list(flatten([objs])), name)
    o.data.transform(Matrix.Translation(-Vector(pivot)))
    o.location = Vector(pivot) - (Vector(parent["pivot"]) if parent else Vector())
    o["pivot"] = tuple(pivot)
    if parent:
        o.parent = parent
    return o


def animate(name, frames, fps=30):
    """Add one animation. frames = {part object: [(seconds, {"rot": degrees xyz, "loc": offset, "scale": xyz}), ...]}.
    Rotations and offsets are relative to the rest pose. Loops should end on the pose they start with."""
    bpy.context.scene.render.fps = fps
    for o, keys in frames.items():
        rest = o.location.copy()
        o.rotation_mode = "XYZ"
        ad = o.animation_data_create()
        ad.action = bpy.data.actions.new(f"{name}_{o.name}")
        for t, pose in keys:
            f = 1 + t * fps
            o.location = rest + Vector(pose.get("loc", (0, 0, 0)))
            o.rotation_euler = [math.radians(a) for a in pose.get("rot", (0, 0, 0))]
            s = pose.get("scale", (1, 1, 1))
            o.scale = (s,) * 3 if isinstance(s, (int, float)) else s
            for path in ("location", "rotation_euler", "scale"):
                o.keyframe_insert(path, frame=f)
        track = ad.nla_tracks.new()
        track.name = name
        track.strips.new(name, 1, ad.action)
        ad.action = None
        o.location, o.rotation_euler, o.scale = rest, (0, 0, 0), (1, 1, 1)


def pose_at(name, seconds, fps=30):
    """Put the model into one moment of an animation, for previews."""
    for o in bpy.data.objects:
        if o.animation_data:
            for t in o.animation_data.nla_tracks:
                t.mute = t.name != name
    bpy.context.scene.frame_set(1 + int(seconds * fps))


def shade_corners(objs, reach=0.55, rays=18, strength=0.6):
    """Darken creases and undersides (ambient occlusion) straight into the vertex colours.
    For dynamic models only: static ones get this from the light bake."""
    bpy.context.view_layer.update()
    pts, polys, off = [], [], 0
    meshes = [o for o in objs if o.type == "MESH"]
    for o in meshes:
        pts += [o.matrix_world @ v.co for v in o.data.vertices]
        polys += [tuple(i + off for i in p.vertices) for p in o.data.polygons]
        off = len(pts)
    tree = BVHTree.FromPolygons(pts, polys)
    dirs = []
    for i in range(rays):
        z = 1 - (i + 0.5) / rays
        a = i * 2.39996
        dirs.append(Vector((math.sqrt(1 - z * z) * math.cos(a), math.sqrt(1 - z * z) * math.sin(a), z)))
    for o in meshes:
        me, mw = o.data, o.matrix_world
        rot = mw.to_3x3()
        ao = np.ones(len(me.vertices), dtype=np.float32)
        for v in me.vertices:
            n = (rot @ v.normal).normalized()
            q = Vector((0, 0, 1)).rotation_difference(n)
            p = mw @ v.co + n * 0.012
            ao[v.index] = 1 - strength * sum(1 for d in dirs if tree.ray_cast(p, q @ d, reach)[0]) / rays
        loops = np.empty(len(me.loops), dtype=np.int32)
        me.loops.foreach_get("vertex_index", loops)
        glow = {i for i, m in enumerate(me.materials) if m and m.name == "Glow"}
        mask = np.ones(len(me.loops), dtype=np.float32)
        for p in me.polygons:
            if p.material_index in glow:
                mask[p.loop_start:p.loop_start + p.loop_total] = 0
        col = np.empty(len(me.loops) * 4, dtype=np.float32)
        me.color_attributes["Col"].data.foreach_get("color", col)
        col = col.reshape(-1, 4)
        col[:, :3] *= (1 - mask * (1 - ao[loops]))[:, None]
        me.color_attributes["Col"].data.foreach_set("color", col.ravel())


def soft_normals(o):
    """Weighted normals keep big faces flat while the bevels stay round."""
    if o.type == "MESH" and len(o.data.polygons):
        m = o.modifiers.new("WN", "WEIGHTED_NORMAL")
        m.keep_sharp, m.weight = True, 60
        apply_modifiers(o)


def build(name, **kw):
    """Build a registered model at the origin. Returns its objects (meshes and lights)."""
    rng.seed(name + str(sorted(kw.items())))
    before = set(bpy.data.objects)
    ASSETS[name][0](**kw)
    made = [o for o in bpy.data.objects if o not in before]
    # Loose pieces become one mesh (fast to light and draw). Named parts stay separate.
    loose = [o for o in made if o.type == "MESH" and "pivot" not in o]
    if len(loose) > 1:
        made = [o for o in made if o not in loose] + [join(loose, name)]
    for o in made:
        soft_normals(o)
    return made


def export_dynamic(name):
    """Write one dynamic model to assets/models/<name>.glb with its parts and animations."""
    clear()
    made = build(name)
    shade_corners(made)
    os.makedirs(MODELS, exist_ok=True)
    for o in made:
        o.select_set(o.type != "LIGHT")
    path = os.path.join(MODELS, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_texcoords=False,
                              export_animations=True, export_animation_mode="NLA_TRACKS",
                              export_anim_slide_to_zero=True, export_lights=False, export_cameras=False)
    tris = sum(len(p.vertices) - 2 for o in made if o.type == "MESH" for p in o.data.polygons)
    names = sorted({t.name for o in made if o.animation_data for t in o.animation_data.nla_tracks})
    print(f"EXPORTED {name}: {tris} triangles, parts {[o.name for o in made if o.type == 'MESH']}, animations {names}")


# ---------------------------------------------------------------- previews
def use_gpu(scene):
    """Use the graphics card if this Blender can. Returns the device name."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            cards = [d for d in prefs.devices if d.type == kind]
            if cards:
                for d in prefs.devices:
                    d.use = d.type == kind
                scene.cycles.device = "GPU"
                return cards[0].name
        except TypeError:
            continue
    scene.cycles.device = "CPU"
    scene.render.threads_mode, scene.render.threads = "FIXED", 4
    return "CPU"


def dusk(scene, ground=True, size=40.0, ground_z=0.0):
    """The game's light: blue evening sky, a low cool moon, and warm lamps doing the rest."""
    w = bpy.data.worlds.get("dusk") or bpy.data.worlds.new("dusk")
    scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.13, 0.24, 0.62, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    moon = bpy.data.objects.new("moon", bpy.data.lights.new("moon", "SUN"))
    moon.data.energy, moon.data.angle, moon.data.color = 1.15, 0.05, (0.72, 0.84, 1.0)
    moon.rotation_euler = (math.radians(50), math.radians(8), math.radians(-38))
    scene.collection.objects.link(moon)
    if ground:
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=2, y_segments=2, size=size / 2)
        from_bmesh(bm, "Snow", (0, 0, ground_z), label="ground")


def render(path, target=(0, 0, 1.2), distance=9.0, yaw=0.0, pitch=24.0, res=(800, 600), samples=48, fov=30.0):
    """Render the current scene. yaw 0 looks from the front (-Y); positive yaw walks round to the right."""
    sc = bpy.context.scene
    cam = bpy.data.objects.get("preview_cam")
    if not cam:
        cam = bpy.data.objects.new("preview_cam", bpy.data.cameras.new("preview_cam"))
        sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.angle = math.radians(fov)
    a, p = math.radians(yaw), math.radians(pitch)
    t = Vector(target)
    cam.location = t + Vector((math.sin(a) * math.cos(p), -math.cos(a) * math.cos(p), math.sin(p))) * distance
    cam.rotation_euler = (t - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.engine = "CYCLES"
    device = use_gpu(sc)
    sc.cycles.samples = samples
    try:
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
        sc.cycles.use_denoising = True
    except TypeError:
        sc.cycles.use_denoising = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Punchy"
    sc.view_settings.exposure = 0.6
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = path
    # One render at a time on this machine: the graphics card only has 4 GB.
    with open(os.path.join(tempfile.gettempdir(), "festive_render.lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        bpy.ops.render.render(write_still=True)
    print(f"RENDERED {path} on {device}")


def variant(spec):
    """'house:3' means build("house", v=3)."""
    name, _, v = spec.partition(":")
    return name, {"v": int(v)} if v else {}


def preview(names, path, spacing=5.0, columns=4, **kw):
    """One contact-sheet render of several models, standing side by side in the snow."""
    clear()
    dusk(bpy.context.scene, size=200)
    rows = (len(names) + columns - 1) // columns
    for i, n in enumerate(names):
        name, args = variant(n) if isinstance(n, str) else n
        made = build(name, **args)
        at = Vector(((i % columns - (min(columns, len(names)) - 1) / 2) * spacing, (i // columns) * spacing * 1.15, 0))
        for o in made:
            if o.parent is None:
                o.location += at
    kw.setdefault("distance", max(9.0, spacing * max(min(columns, len(names)) * 1.55, rows * 1.9)))
    kw.setdefault("target", (0, (rows - 1) * spacing * 0.5, 1.2))
    render(path, **kw)


def main():
    """Command line for a model script:
       blender -b --python models_x.py -- preview out.png [name ...]    contact sheet
       blender -b --python models_x.py -- look out.png name[:variant] [yaw] [distance]  one model, close up
       blender -b --python models_x.py -- pose out.png name animation seconds [yaw]     one moment of an animation
       blender -b --python models_x.py -- export [name ...]             write dynamic models to assets/models
    """
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not args:
        return
    if args[0] == "preview":
        names = args[2:] or list(ASSETS)
        preview(names, os.path.abspath(args[1]))
    elif args[0] == "look":
        clear()
        dusk(bpy.context.scene)
        name, kw = variant(args[2])
        made = build(name, **kw)
        zs = [(o.matrix_world @ Vector(c)).z for o in made if o.type == "MESH" for c in o.bound_box]
        tall = max(zs)
        render(os.path.abspath(args[1]), target=(0, 0, tall * 0.45), yaw=float(args[3]) if len(args) > 3 else 25,
               distance=float(args[4]) if len(args) > 4 else max(4.0, tall * 3.2), res=(900, 800))
        print("TRIANGLES", sum(len(p.vertices) - 2 for o in made if o.type == "MESH" for p in o.data.polygons), "HEIGHT", round(tall, 2))
    elif args[0] == "pose":
        clear()
        dusk(bpy.context.scene)
        made = build(args[2])
        tall = max((o.matrix_world @ Vector(c)).z for o in made if o.type == "MESH" for c in o.bound_box)
        pose_at(args[3], float(args[4]))
        render(os.path.abspath(args[1]), target=(0, 0, tall * 0.5), yaw=float(args[5]) if len(args) > 5 else 20,
               distance=max(4.0, tall * 3.4), res=(700, 700), samples=32)
    elif args[0] == "export":
        for n in args[1:] or [k for k, (_, kind) in ASSETS.items() if kind == "dynamic"]:
            export_dynamic(n)
