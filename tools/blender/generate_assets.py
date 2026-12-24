"""Festive Trail asset generator.

Run from the project root:

    blender --background --python tools/blender/generate_assets.py

Optional: build only some assets (handy for running several at once):

    blender --background --python tools/blender/generate_assets.py -- token_star dice

Every model is low-poly, uses flat PBR colours (no textures) and sits with its
base at the origin, so Godot can drop it straight onto a tile.
Materials called "Tint" are recoloured per team inside Godot.
"""
import json
import math
import os
import random
import sys

import bpy

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "assets", "models")
ICONS = os.path.join(ROOT, "assets", "icons")
TOKENS = {t["model"]: t for t in json.load(open(os.path.join(ROOT, "data", "tokens.json")))["tokens"]}

# name: (rgb, roughness, metallic, emission strength)
PALETTE = {
    "Tint": ((0.85, 0.10, 0.12), 0.35, 0.0, 0.0),
    "Snow": ((0.93, 0.96, 1.00), 0.60, 0.0, 0.0),
    "Ice": ((0.45, 0.80, 0.98), 0.08, 0.0, 0.0),
    "Gold": ((1.00, 0.68, 0.16), 0.25, 0.6, 0.0),
    "Wood": ((0.32, 0.17, 0.08), 0.75, 0.0, 0.0),
    "Pine": ((0.05, 0.30, 0.16), 0.80, 0.0, 0.0),
    "Coal": ((0.03, 0.03, 0.04), 0.60, 0.0, 0.0),
    "Carrot": ((1.00, 0.38, 0.05), 0.50, 0.0, 0.0),
    "Berry": ((0.75, 0.04, 0.08), 0.40, 0.0, 0.0),
    "White": ((0.95, 0.95, 0.95), 0.40, 0.0, 0.0),
    "Skin": ((0.90, 0.62, 0.45), 0.60, 0.0, 0.0),
    "Stone": ((0.42, 0.47, 0.58), 0.80, 0.0, 0.0),
    "Glow": ((1.00, 0.76, 0.30), 0.50, 0.0, 2.5),
    "TileRim": ((0.62, 0.70, 0.84), 0.70, 0.0, 0.0),
}


def mat(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    rgb, rough, metal, glow = PALETTE[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if glow:
        b.inputs["Emission Color"].default_value = (*rgb, 1.0)
        b.inputs["Emission Strength"].default_value = glow
    return m


def finish(material, bevel=0.0, smooth=True):
    o = bpy.context.object
    o.data.materials.clear()
    o.data.materials.append(mat(material))
    if bevel:
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        mod = o.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        mod.limit_method = "ANGLE"
    if smooth:
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    return o


def box(m, loc, size, bevel=0.03, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    bpy.context.object.scale = size
    return finish(m, bevel)


def cyl(m, loc, r, h, bevel=0.0, verts=24, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, vertices=verts, rotation=rot)
    return finish(m, bevel)


def cone(m, loc, r1, r2, h, verts=20, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(radius1=r1, radius2=r2, depth=h, location=loc, vertices=verts, rotation=rot)
    return finish(m)


def ball(m, loc, r, scale=(1, 1, 1), seg=20):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=seg, ring_count=seg // 2)
    bpy.context.object.scale = scale
    return finish(m)


def torus(m, loc, major, minor, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(location=loc, major_radius=major, minor_radius=minor,
                                     major_segments=28, minor_segments=10, rotation=rot)
    return finish(m)


def prism(m, points, depth, loc, rot=(0, 0, 0), bevel=0.03):
    """Extrude a flat outline (XZ plane) into a solid."""
    n = len(points)
    verts = [(x, -depth / 2, z) for x, z in points] + [(x, depth / 2, z) for x, z in points]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    faces += [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    me = bpy.data.meshes.new("prism")
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new("prism", me)
    bpy.context.collection.objects.link(o)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    o.location, o.rotation_euler = loc, rot
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    return finish(m, bevel)


def star_points(outer, inner, n=5, cz=0.0):
    pts = []
    for i in range(n * 2):
        r = outer if i % 2 == 0 else inner
        a = math.pi / 2 + i * math.pi / n
        pts.append((r * math.cos(a), cz + r * math.sin(a)))
    return pts


def base():
    """Every token stands on the same tinted disc, so team colour always reads."""
    cyl("Tint", (0, 0, 0.05), 0.34, 0.10, bevel=0.025, verts=32)
    cyl("Gold", (0, 0, 0.115), 0.27, 0.03, verts=32)


# ---------------------------------------------------------------- tokens
def token_star():
    base()
    cyl("Gold", (0, 0, 0.25), 0.04, 0.26)
    prism("Tint", star_points(0.42, 0.19, cz=0.0), 0.16, (0, 0, 0.74), bevel=0.04)
    prism("Gold", star_points(0.20, 0.09, cz=0.0), 0.20, (0, 0, 0.74), bevel=0.01)


def token_tree():
    base()
    cyl("Wood", (0, 0, 0.20), 0.07, 0.18)
    cone("Tint", (0, 0, 0.42), 0.32, 0.12, 0.30)
    cone("Tint", (0, 0, 0.64), 0.25, 0.08, 0.28)
    cone("Tint", (0, 0, 0.86), 0.18, 0.0, 0.28)
    for z, r in ((0.32, 0.30), (0.54, 0.24), (0.76, 0.17)):
        for i in range(6):
            a = i * math.pi / 3 + z * 3
            ball("Gold" if i % 2 else "White", (r * math.cos(a), r * math.sin(a), z), 0.032, seg=10)
    prism("Gold", star_points(0.11, 0.05), 0.05, (0, 0, 1.06), bevel=0.01)


def token_snowman():
    base()
    ball("White", (0, 0, 0.34), 0.25)
    ball("White", (0, 0, 0.68), 0.18)
    torus("Tint", (0, 0, 0.54), 0.15, 0.05)
    box("Tint", (0.10, -0.17, 0.42), (0.08, 0.05, 0.22), 0.015)
    cone("Carrot", (0, -0.24, 0.68), 0.035, 0.0, 0.16, rot=(math.pi / 2, 0, 0))
    for x in (-0.065, 0.065):
        ball("Coal", (x, -0.165, 0.74), 0.026, seg=10)
    for z in (0.30, 0.40):
        ball("Coal", (0, -0.245, z), 0.024, seg=10)
    cyl("Tint", (0, 0, 0.84), 0.20, 0.03)
    cyl("Tint", (0, 0, 0.95), 0.13, 0.20, bevel=0.015)


def token_sleigh():
    base()
    for y in (-0.16, 0.16):
        box("Gold", (0, y, 0.18), (0.72, 0.04, 0.04), 0.012)
        torus("Gold", (-0.36, y, 0.25), 0.07, 0.02, rot=(math.pi / 2, 0, 0))
        for x in (-0.18, 0.18):
            box("Gold", (x, y, 0.25), (0.03, 0.03, 0.14), 0.0)
    outline = [(-0.36, 0.0), (0.34, 0.0), (0.42, 0.46), (0.30, 0.46), (0.22, 0.18), (-0.20, 0.16), (-0.34, 0.28), (-0.44, 0.24)]
    prism("Tint", outline, 0.40, (0, 0, 0.32), bevel=0.03)
    ball("Wood", (0.05, 0, 0.62), 0.18, scale=(1, 0.95, 1.05))
    torus("Gold", (0.05, 0, 0.78), 0.07, 0.02)
    box("White", (-0.16, 0, 0.55), (0.14, 0.20, 0.14), 0.02)


def token_bauble():
    base()
    ball("Tint", (0, 0, 0.50), 0.36, seg=28)
    torus("Gold", (0, 0, 0.50), 0.355, 0.028)
    for i in range(8):
        a = i * math.pi / 4
        ball("White", (0.33 * math.cos(a), 0.33 * math.sin(a), 0.64), 0.035, seg=10)
    cyl("Gold", (0, 0, 0.88), 0.09, 0.09, bevel=0.012)
    torus("Gold", (0, 0, 0.97), 0.06, 0.016, rot=(math.pi / 2, 0, 0))


# ---------------------------------------------------------------- tiles
def tile(top, rim="TileRim"):
    cyl(rim, (0, 0, -0.10), 0.92, 0.20, bevel=0.05, verts=8)
    cyl(top, (0, 0, 0.02), 0.80, 0.06, bevel=0.02, verts=8)


def tile_standard():
    tile("Tint")


def tile_junction():
    tile("Gold")
    for a in (-0.6, 0.6):
        prism("White", [(-0.08, -0.2), (0.08, -0.2), (0.08, 0.05), (0.18, 0.05), (0, 0.28), (-0.18, 0.05), (-0.08, 0.05)],
              0.05, (0.28 * math.sin(a), 0.28 * math.cos(a), 0.06), rot=(-math.pi / 2, 0, -a), bevel=0.0)


def tile_ice():
    tile("Ice", "Snow")
    for x, y, h in ((0.60, 0.42, 0.34), (0.70, 0.24, 0.22), (-0.62, -0.40, 0.28)):
        cone("Ice", (x, y, h / 2), 0.09, 0.0, h, verts=6)


def tile_drift():
    tile("Snow", "Snow")
    ball("Snow", (0.52, 0.40, 0.04), 0.34, scale=(1, 0.8, 0.6))
    ball("Snow", (-0.56, 0.34, 0.03), 0.26, scale=(1, 0.8, 0.6))
    ball("Snow", (0.30, -0.62, 0.02), 0.22, scale=(1, 0.8, 0.6))


def tile_start():
    tile("Pine")
    for x in (-0.62, 0.62):
        cyl("White", (x, 0.45, 0.60), 0.05, 1.2)
        for z in (0.25, 0.55, 0.85):
            cyl("Berry", (x, 0.45, z), 0.055, 0.13)
    box("Berry", (0, 0.45, 1.28), (1.45, 0.10, 0.28), 0.03)
    for i in range(6):
        ball("Glow", (-0.6 + i * 0.24, 0.38, 1.46), 0.045, seg=10)


def tile_finish():
    """Santa's workshop: the goal at the top of the trail."""
    cyl("Snow", (0, 0, -0.10), 1.9, 0.24, bevel=0.06, verts=16)
    cyl("Gold", (0, 0, 0.03), 1.25, 0.05, verts=16)
    box("Wood", (0, 1.0, 0.65), (1.9, 1.1, 1.2), 0.04)
    for s in (-1, 1):
        box("Snow", (s * 0.52, 1.0, 1.52), (1.35, 1.35, 0.14), 0.05, rot=(0, s * 0.72, 0))
    prism("Berry", [(-0.92, 0.0), (0.92, 0.0), (0, 0.80)], 1.06, (0, 1.0, 1.22), bevel=0.0)
    box("Berry", (0, 0.43, 0.42), (0.42, 0.06, 0.74), 0.02)
    ball("Gold", (0.13, 0.38, 0.42), 0.035, seg=10)
    for x in (-0.62, 0.62):
        box("Glow", (x, 0.44, 0.70), (0.38, 0.05, 0.38), 0.01)
        box("White", (x, 0.41, 0.70), (0.04, 0.05, 0.40), 0.0)
        box("White", (x, 0.41, 0.70), (0.40, 0.05, 0.04), 0.0)
    box("Stone", (0.62, 1.2, 1.85), (0.28, 0.28, 0.70), 0.03)
    box("Snow", (0.62, 1.2, 2.22), (0.34, 0.34, 0.08), 0.03)
    prism("Gold", star_points(0.24, 0.10), 0.08, (0, 0.40, 2.12), bevel=0.015)


# ---------------------------------------------------------------- dice and props
def dice():
    """Opposite faces add up to 7. Origin is the centre of the cube."""
    box("White", (0, 0, 0), (1, 1, 1), 0.12)
    s = 0.25
    spots = {1: [(0, 0)], 2: [(-s, -s), (s, s)], 3: [(-s, -s), (0, 0), (s, s)],
             4: [(-s, -s), (-s, s), (s, -s), (s, s)],
             5: [(-s, -s), (-s, s), (s, -s), (s, s), (0, 0)],
             6: [(-s, -s), (-s, 0), (-s, s), (s, -s), (s, 0), (s, s)]}
    # Blender Z up becomes Godot Y up: 1 on top, 6 below, 2 front, 5 back, 3 right, 4 left
    place = {1: lambda u, v: ((u, v, 0.5), (0, 0, 0)), 6: lambda u, v: ((u, v, -0.5), (0, 0, 0)),
             2: lambda u, v: ((u, -0.5, v), (math.pi / 2, 0, 0)), 5: lambda u, v: ((u, 0.5, v), (math.pi / 2, 0, 0)),
             3: lambda u, v: ((0.5, u, v), (0, math.pi / 2, 0)), 4: lambda u, v: ((-0.5, u, v), (0, math.pi / 2, 0))}
    for face, pips in spots.items():
        for u, v in pips:
            loc, rot = place[face](u, v)
            cyl("Berry", loc, 0.14 if face == 1 else 0.095, 0.03, rot=rot, verts=16)


def prop_pine():
    cyl("Wood", (0, 0, 0.2), 0.12, 0.4, verts=8)
    for z, r, h in ((0.75, 0.75, 0.9), (1.25, 0.58, 0.8), (1.70, 0.40, 0.7)):
        cone("Pine", (0, 0, z), r, 0.05, h, verts=9)
    for z, r, r2, h in ((1.00, 0.44, 0.14, 0.42), (1.46, 0.35, 0.11, 0.38), (1.90, 0.25, 0.02, 0.36)):
        cone("Snow", (0, 0, z), r, r2, h, verts=9)


def prop_gift():
    box("Berry", (0, 0, 0.22), (0.44, 0.44, 0.44), 0.03)
    box("Gold", (0, 0, 0.225), (0.46, 0.09, 0.455), 0.0)
    box("Gold", (0, 0, 0.225), (0.09, 0.46, 0.455), 0.0)
    for s in (-1, 1):
        torus("Gold", (s * 0.09, 0, 0.51), 0.075, 0.025, rot=(math.pi / 2, 0, 0))


def prop_wind():
    """A little weather vane with streamers for Wind Gust tiles."""
    cyl("Stone", (0, 0, 0.45), 0.03, 0.9, verts=10)
    for i, z in enumerate((0.62, 0.76, 0.90)):
        w = 0.62 - i * 0.12
        prism("Ice", [(0, -0.05), (w, -0.02), (w + 0.1, 0.03), (w, 0.04), (0, 0.05)], 0.03, (0, 0, z), bevel=0.0)


def prop_mountain():
    random.seed(7)
    cone("Stone", (0, 0, 2.0), 3.2, 0.25, 4.0, verts=9)
    cone("Snow", (0, 0, 3.25), 1.34, 0.12, 1.7, verts=9)
    for _ in range(5):
        a, r = random.uniform(0, math.tau), random.uniform(1.9, 2.6)
        cone("Stone", (r * math.cos(a), r * math.sin(a), 0.8), 1.2, 0.1, 1.6, verts=7)


def prop_candy():
    cyl("White", (0, 0, 0.5), 0.07, 1.0, verts=14)
    for i in range(4):
        cyl("Berry", (0, 0, 0.12 + i * 0.25), 0.075, 0.11, verts=14)
    bpy.ops.mesh.primitive_torus_add(location=(0.17, 0, 1.0), major_radius=0.17, minor_radius=0.07,
                                     major_segments=24, minor_segments=10, rotation=(math.pi / 2, 0, 0))
    # Keep only the top half of the ring, so it becomes the hook of the cane.
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.bisect(plane_co=(0.17, 0, 1.0), plane_no=(0, 0, 1), clear_inner=True, use_fill=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    finish("White")
    ball("Berry", (0.34, 0, 0.99), 0.072, seg=14)


BUILDERS = [token_star, token_tree, token_snowman, token_sleigh, token_bauble,
            tile_standard, tile_junction, tile_ice, tile_drift, tile_start, tile_finish,
            dice, prop_pine, prop_gift, prop_wind, prop_mountain, prop_candy]


def build(fn):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    fn()
    # Bake bevels, then join everything into one mesh per model.
    bpy.ops.object.select_all(action="SELECT")
    bpy.context.view_layer.objects.active = bpy.context.selected_objects[0]
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    o = bpy.context.object
    o.name = o.data.name = fn.__name__
    path = os.path.join(OUT, fn.__name__ + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                              export_animations=False, export_yup=True)
    print(f"ASSET {fn.__name__}: {len(o.data.polygons)} faces, height {o.dimensions.z:.2f}")


    if fn.__name__ in TOKENS:
        render_icon(fn.__name__)


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def render_icon(name):
    """Render the token in its team colour on a transparent background, for the scoreboard."""
    code = TOKENS[name]["color"].lstrip("#")
    rgb = [srgb_to_linear(int(code[i:i + 2], 16) / 255) for i in (0, 2, 4)]
    mat("Tint").node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*rgb, 1)
    sc = bpy.context.scene
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type, cam.data.ortho_scale = "ORTHO", 1.32
    cam.location, cam.rotation_euler = (0, -4, 1.62), (math.radians(75), 0, 0)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.rotation_euler = 3.5, (0.7, 0.35, 0)
    for o in (cam, sun):
        sc.collection.objects.link(o)
    sc.camera = cam
    sc.world = sc.world or bpy.data.worlds.new("world")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.82, 1.0, 1)
    sc.render.engine, sc.cycles.samples, sc.cycles.use_denoising = "CYCLES", 48, False
    sc.render.threads_mode, sc.render.threads = "FIXED", 3
    sc.view_settings.view_transform = "Standard"
    sc.render.film_transparent = True
    sc.render.resolution_x = sc.render.resolution_y = 320
    sc.render.filepath = os.path.join(ICONS, name + ".png")
    bpy.ops.render.render(write_still=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(ICONS, exist_ok=True)
    wanted = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    unknown = set(wanted) - {f.__name__ for f in BUILDERS}
    if unknown:
        sys.exit(f"Unknown assets: {sorted(unknown)}")
    for fn in BUILDERS:
        if not wanted or fn.__name__ in wanted:
            build(fn)


main()
