"""Light the island in Cycles and write it out for Godot.

Two separate layers of light are baked: the evening sky (with soft shading in every corner), and all
the lamps, windows and fairy lights. The game mixes them, so it can switch the whole world's lights on.
The ground gets textures. Buildings store their light in their vertices.
"""
import fcntl
import json
import os
import struct
import tempfile
import zlib

import bpy
import numpy as np

import festive_lib as F
import layout as L
import paint_ground as G

SIZE, LIGHT_SIZE = 2048, 1024            # ground pictures, and the softer light on it
SKY_SCALE, LAMP_SCALE = 1.6, 6.0       # brightest storable light. The shaders use the same numbers


def png(path, rgb):
    """Write an 8-bit RGB(A) image given as [row, column, channel]."""
    h, w, c = rgb.shape
    raw = np.concatenate([np.zeros((h, 1), np.uint8), rgb.reshape(h, w * c)], 1).tobytes()

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, {3: 2, 4: 6}[c], 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def rows(a):
    """[x, z] arrays become image rows running from the back of the island to the front."""
    return np.swapaxes(a, 0, 1)


def encode(light, scale):
    """Square root packing keeps detail in the shadows. A little noise hides banding."""
    v = np.sqrt(np.clip(light / scale, 0, 1)) * 255
    return np.clip(v + np.random.RandomState(1).rand(*v.shape), 0, 255).astype(np.uint8)


def prepare(scene, objects):
    scene.render.engine = "CYCLES"
    device = F.use_gpu(scene)
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces, scene.cycles.diffuse_bounces = 3, 2
    scene.cycles.sample_clamp_indirect, scene.cycles.sample_clamp_direct = 4.0, 12.0
    scene.cycles.use_light_tree = True
    scene.render.bake.use_pass_direct = scene.render.bake.use_pass_indirect = True
    scene.render.bake.use_pass_color = False
    scene.render.bake.margin = 3
    g = objects["ground"].data
    uv = g.uv_layers.new(name="UV")
    co = np.empty(len(g.vertices) * 3, np.float32)
    g.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    vi = np.empty(len(g.loops), np.int32)
    g.loops.foreach_get("vertex_index", vi)
    u = (co[vi, 0] - (L.CENTRE[0] - L.RADIUS)) / (2 * L.RADIUS)
    v = (co[vi, 1] - (-L.CENTRE[1] - L.RADIUS)) / (2 * L.RADIUS)
    uv.data.foreach_set("uv", np.stack([u, v], 1).astype(np.float32).ravel())
    # the ground needs its own material, because the image to bake into is chosen there
    m = objects["ground"].material_slots[0].material.copy()
    objects["ground"].material_slots[0].material = m
    node = m.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = bpy.data.images.new("bake", LIGHT_SIZE, LIGHT_SIZE, float_buffer=True, alpha=False)
    node.image.colorspace_settings.name = "Non-Color"
    m.node_tree.nodes.active = node
    s = objects["static"].data
    s.color_attributes.new("Bake", "FLOAT_COLOR", "POINT")
    s.color_attributes.active_color = s.color_attributes["Bake"]
    return device, node.image


def bake(objects, image, samples_ground, samples_static, log):
    sc = bpy.context.scene
    out = []
    for name, target, samples in (("ground", "IMAGE_TEXTURES", samples_ground), ("static", "VERTEX_COLORS", samples_static)):
        bpy.ops.object.select_all(action="DESELECT")
        o = objects[name]
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        sc.cycles.samples = samples
        sc.render.bake.target = target
        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, target=target, use_clear=True, margin=3)
        if name == "ground":
            px = np.empty(LIGHT_SIZE * LIGHT_SIZE * 4, np.float32)
            image.pixels.foreach_get(px)
            # image rows run bottom to top, which is front to back here; return [x, z]
            out.append(np.swapaxes(px.reshape(LIGHT_SIZE, LIGHT_SIZE, 4)[::-1, :, :3], 0, 1))
        else:
            c = np.empty(len(o.data.vertices) * 4, np.float32)
            o.data.color_attributes["Bake"].data.foreach_get("color", c)
            out.append(c.reshape(-1, 4)[:, :3].copy())
        log("baked", name, "mean %.3f max %.2f" % (out[-1].mean(), out[-1].max()))
    return out


def soften(light, passes):
    """Remove leftover speckle: clip isolated bright texels, then blur very slightly."""
    for c in range(3):
        a = light[..., c]
        p = np.pad(a, 1, mode="edge")
        around = np.stack([p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:], p[:-2, :-2], p[2:, 2:], p[:-2, 2:], p[2:, :-2]])
        a = np.clip(a, np.partition(around, 1, 0)[1], np.partition(around, 6, 0)[6])
        light[..., c] = G.blur(a, passes)
    return light


class Writer:
    """Raw little-endian arrays plus a JSON index that import_world.gd reads."""

    def __init__(self, folder):
        self.folder, self.index = folder, {}
        os.makedirs(folder, exist_ok=True)

    def mesh(self, name, **data):
        entry = {"vertices": len(data["pos"]), "triangles": len(data["tris"]), "arrays": {}}
        with open(os.path.join(self.folder, name + ".bin"), "wb") as f:
            for key, a in data.items():
                a = np.ascontiguousarray(a)
                if key == "tris":
                    a = a[:, [0, 2, 1]].astype(np.int32)       # Godot's front faces are clockwise
                entry["arrays"][key] = {"at": f.tell(), "bytes": a.nbytes}
                f.write(a.tobytes())
        self.index[name] = entry


def pack_colour(col):
    c = np.clip(np.where(col <= 0.0031308, col * 12.92, 1.055 * np.maximum(col, 1e-6) ** (1 / 2.4) - 0.055), 0, 1)
    return (c * 255 + 0.5).astype(np.uint8)


def main():
    import build_world as W
    log = W.log
    quick = "quick" in os.sys.argv
    ground, parts, trees, lift = W.assemble()
    colour, normal, sparkle = G.stored(SIZE) or G.ground_maps(ground, SIZE)
    log("painted")
    objects, static = W.scene_from(ground, colour, parts, trees, bake=True)
    sc = bpy.context.scene
    world = bpy.data.worlds.new("sky")
    sc.world = world
    world.use_nodes = True
    back = world.node_tree.nodes["Background"]
    back.inputs[0].default_value = (1, 1, 1, 1)
    device, image = prepare(sc, objects)
    with open(os.path.join(tempfile.gettempdir(), "festive_render.lock"), "w") as lock:
        log("waiting for the graphics card")
        fcntl.flock(lock, fcntl.LOCK_EX)
        log("baking on", device)
        for o in objects["lamps"]:
            o.hide_render = True
        sky_ground, sky_static = bake(objects, image, 32 if quick else 128, 16 if quick else 96, log)
        back.inputs[1].default_value = 0.0
        for o in objects["lamps"]:
            o.hide_render = False
        lamp_ground, lamp_static = bake(objects, image, 48 if quick else 256, 24 if quick else 160, log)
    soften(sky_ground, 2)
    soften(lamp_ground, 1)
    write(W, ground, colour, normal, sparkle, static, trees, lift, sky_ground, sky_static, lamp_ground, lamp_static)


def write(W, ground, colour, normal, sparkle, static, trees, lift, sky_ground, sky_static, lamp_ground, lamp_static):
    log = W.log
    out = Writer(W.OUT)
    art = os.path.join(W.ROOT, "assets", "world")
    os.makedirs(art, exist_ok=True)
    png(os.path.join(art, "ground_colour.png"), np.concatenate([rows(pack_colour(colour)), (128 + rows(sparkle)[..., None] * 127).astype(np.uint8)], 2))
    png(os.path.join(art, "ground_normal.png"), ((rows(normal) * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8))
    png(os.path.join(art, "ground_sky.png"), encode(rows(sky_ground), SKY_SCALE))
    png(os.path.join(art, "ground_lamps.png"), encode(rows(lamp_ground), LAMP_SCALE))

    g = W.ground_mesh(ground, colour, False)
    n = len(ground.xs)
    gx, gz = np.gradient(ground.y, ground.xs[1] - ground.xs[0])
    nrm = np.stack([-gx, np.ones_like(gx), -gz], -1).reshape(-1, 3)
    used = np.unique(g["tris"])
    remap = np.full(len(g["pos"]), -1, np.int32)
    remap[used] = np.arange(len(used))
    out.mesh("ground", pos=g["pos"][used], nrm=(nrm / np.linalg.norm(nrm, axis=1, keepdims=True))[used].astype(np.float32), tris=remap[g["tris"]])

    ice = W.ice_height(ground)
    keep = (ice > ground.y - 0.12).ravel()
    pos = np.stack([ground.x, ice, ground.z], -1).reshape(-1, 3).astype(np.float32)
    i, j = np.meshgrid(np.arange(n - 1), np.arange(n - 1), indexing="ij")
    k = (i * n + j).ravel()
    quads = np.stack([k, k + 1, k + n + 1, k + n], 1)
    flat = ice.ravel()[quads]
    quads = quads[(flat > -5).all(1) & (flat.max(1) - flat.min(1) < 0.4) & keep[quads].any(1)]
    tris = np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]])
    used = np.unique(tris)
    remap[:] = -1
    remap[used] = np.arange(len(used))
    out.mesh("ice", pos=pos[used], nrm=np.tile(np.array([0, 1, 0], np.float32), (len(used), 1)), tris=remap[tris])

    # buildings, split into a grid of chunks so close-ups only draw what they see
    centre = static["pos"][static["tris"]].mean(1)
    cell = np.clip(((centre[:, 0] + 28) / 14).astype(int), 0, 3) + 4 * np.clip(((centre[:, 2] + 22) / 12.7).astype(int), 0, 2)
    light = np.concatenate([encode(sky_static, SKY_SCALE), (static["kind"][:, None] * 40).astype(np.uint8),
                            encode(lamp_static, LAMP_SCALE), (static["phase"][:, None] * 255).astype(np.uint8)], 1)
    for c in np.unique(cell):
        t = static["tris"][cell == c]
        used, back = np.unique(t, return_inverse=True)
        out.mesh(f"static_{c}", pos=static["pos"][used], nrm=static["nrm"][used].astype(np.float32),
                 col=np.concatenate([pack_colour(static["col"][used]), np.full((len(used), 1), 255, np.uint8)], 1),
                 sky=light[used][:, :4].copy(), lamp=light[used][:, 4:].copy(), tris=back.reshape(-1, 3))

    # the forest: one mesh per kind, one transform and one light sample per tree
    out.index["forest"] = {}
    for key, spots in trees.items():
        a = W.load(*key)
        name = f"{key[0]}_{key[1]}"
        out.mesh(name, pos=a["pos"], nrm=a["nrm"], col=np.concatenate([pack_colour(a["col"]), np.full((len(a["pos"]), 1), 255, np.uint8)], 1), tris=a["tris"])
        s = np.array(spots)
        u = np.clip(((s[:, 0] - ground.xs[0]) / (2 * L.RADIUS) * LIGHT_SIZE).astype(int), 2, LIGHT_SIZE - 3)
        v = np.clip(((s[:, 2] - ground.zs[0]) / (2 * L.RADIUS) * LIGHT_SIZE).astype(int), 2, LIGHT_SIZE - 3)
        lamp = np.max([lamp_ground[np.clip(u + a, 0, LIGHT_SIZE - 1), np.clip(v + b, 0, LIGHT_SIZE - 1)] for a in (-17, 0, 17) for b in (-17, 0, 17)], 0)
        out.index["forest"][name] = [[round(float(q), 3) for q in (*row, *l)] for row, l in zip(s, np.clip(lamp, 0, 3))]

    ys = np.maximum(ground.y, W.ice_height(ground))[::2, ::2].astype(np.float32)
    ys.tofile(os.path.join(art, "height.bin"))
    out.index["height"] = {"count": int(ys.shape[0]), "x": float(ground.xs[0]), "z": float(ground.zs[0]), "step": float(ground.xs[2] - ground.xs[0])}
    rail = L.resample(L.spline(L.RAILWAY), 400)
    out.index["paths"] = {"railway": rail[:, [0, 2, 1]].round(3).tolist(), "lift": [[round(q, 3) for q in (x, y, z)] for x, z, y in lift],
                          "chute": L.resample(L.spline(L.CHUTE), 24)[:, [0, 2, 1]].round(3).tolist()}
    with open(os.path.join(W.OUT, "index.json"), "w") as f:
        json.dump(out.index, f)
    log("WROTE", {k: (v["triangles"] if isinstance(v, dict) and "triangles" in v else "") for k, v in out.index.items()})
