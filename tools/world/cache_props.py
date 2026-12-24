"""Build each prop once and store it as plain arrays, so the world can be assembled quickly.

Run with Blender:  blender -b -t 4 --python tools/world/cache_props.py -- [name ...]
With no names it (re)builds every prop the layout uses, plus the forest.
"""
import inspect
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path[:0] = [HERE, os.path.join(ROOT, "tools", "blender")]
import numpy as np  # noqa: E402

CACHE = os.path.join(ROOT, ".shots", "world", "props")
MATTE, SATIN, SHINY, GLOW, TWINKLE, TINT = range(6)
SCATTER = [("pine", v) for v in range(5)] + [("rock", v) for v in range(4)] + [("bush", v) for v in range(2)] + [("bare_tree", v) for v in range(2)] + [("stump", 0)]


def arrays(o, F):
    """One Blender mesh as split vertices in Godot's coordinates: pos, normal, colour, kind, phase, tris."""
    me = o.data
    me.calc_loop_triangles()
    nt, nl = len(me.loop_triangles), len(me.loops)
    tri = np.empty(nt * 3, np.int32)
    me.loop_triangles.foreach_get("loops", tri)
    poly = np.empty(nt, np.int32)
    me.loop_triangles.foreach_get("polygon_index", poly)
    vi = np.empty(nl, np.int32)
    me.loops.foreach_get("vertex_index", vi)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    mw = np.array(o.matrix_world, dtype=np.float64)
    co = co @ mw[:3, :3].T + mw[:3, 3]
    no = np.empty(nl * 3, np.float32)
    me.corner_normals.foreach_get("vector", no)
    no = no.reshape(-1, 3) @ np.linalg.inv(mw[:3, :3]).astype(np.float64)
    no /= np.maximum(np.linalg.norm(no, axis=1, keepdims=True), 1e-9)
    col = np.empty(nl * 4, np.float32)
    me.color_attributes["Col"].data.foreach_get("color", col)
    col = col.reshape(-1, 4)[:, :3]
    slot = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", slot)
    code = {"Matte": MATTE, "Satin": SATIN, "Shiny": SHINY, "Glow": GLOW, "Tint": TINT}
    slots = np.array([code.get(m.name.split(".")[0], MATTE) if m else MATTE for m in me.materials] or [MATTE])
    kind = np.empty(nl, np.int32)
    kind[tri] = np.repeat(slots[slot[poly]], 3)
    # coloured bulbs twinkle, windows and lamps glow steadily
    steady = np.array([F.rgb(n) for n in ("GlowWindow", "GlowWarm", "GlowWhite", "GlowPlum", "GlowIce")])
    g = kind == GLOW
    if g.any():
        gap = np.abs(col[g][:, None, :] - steady[None]).sum(2).min(1)
        kind[np.where(g)[0][gap > 0.05]] = TWINKLE
    pos = co[vi]
    key = np.concatenate([np.round(pos, 4), np.round(no, 2), np.round(col, 3), kind[:, None]], 1)
    _, first, back = np.unique(key, axis=0, return_index=True, return_inverse=True)
    back = back.reshape(-1)
    tris = back[tri].reshape(-1, 3)
    pos, no, col, kind = pos[first], no[first], col[first], kind[first]
    # every separate glowing piece gets its own phase
    phase = np.zeros(len(pos), np.float32)
    lit = np.isin(kind[tris[:, 0]], (GLOW, TWINKLE))
    if lit.any():
        _, weld = np.unique(np.round(pos, 4), axis=0, return_inverse=True)
        weld = weld.reshape(-1)
        root = np.arange(weld.max() + 1)
        t = weld[tris[lit]]
        for _ in range(40):
            low = root[t].min(1)
            new = root.copy()
            np.minimum.at(new, t.ravel(), np.repeat(low, 3))
            new = new[new]
            if (new == root).all():
                break
            root = new
        phase = np.random.RandomState(5).rand(len(root)).astype(np.float32)[root[weld]]
    swap = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1).astype(np.float32)
    return dict(pos=swap(pos), nrm=swap(no), col=col.astype(np.float32), kind=kind.astype(np.uint8), phase=phase, tris=tris.astype(np.int32))


def lights(objs):
    """x, y, z, energy, radius, r, g, b in Godot's coordinates."""
    out = []
    for o in objs:
        if o.type == "LIGHT":
            x, y, z = o.matrix_world.translation
            out.append((x, z, -y, o.data.energy, o.data.shadow_soft_size, *o.data.color))
    return np.array(out, np.float32).reshape(-1, 8)


def main():
    import bpy
    import festive_lib as F
    import layout as L
    for m in ("models_village", "models_transport", "models_places"):
        try:
            __import__(m)
        except Exception as e:  # noqa: BLE001 - one broken file must not stop the others
            print(f"SKIPPED {m}: {e!r}")
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    want = sorted({(p["name"], p["v"]) for p in L.PROPS} | set(SCATTER) | {("viaduct", 0), ("trestle", 0)})
    if args:
        want = [w for w in want if w[0] in args]
    os.makedirs(CACHE, exist_ok=True)
    total = 0
    for name, v in want:
        if name not in F.ASSETS:
            print("MISSING", name)
            continue
        F.clear()
        takes_v = "v" in inspect.signature(F.ASSETS[name][0]).parameters
        try:
            made = F.build(name, **({"v": v} if takes_v else {}))
        except Exception as e:  # noqa: BLE001
            print(f"FAILED {name}:{v} {e!r}")
            continue
        bpy.context.view_layer.update()
        mesh = [o for o in made if o.type == "MESH"]
        a = arrays(F.join(mesh, name) if len(mesh) > 1 else mesh[0], F)
        a["lights"] = lights(made)
        np.savez(os.path.join(CACHE, f"{name}_{v}.npz"), **a)
        size = a["pos"].max(0) - a["pos"].min(0)
        total += len(a["tris"])
        print(f"CACHED {name}:{v} {len(a['tris'])} tris {len(a['pos'])} verts {len(a['lights'])} lights size {size[0]:.1f}x{size[2]:.1f}x{size[1]:.1f}")
    print("TOTAL", total)


if __name__ == "__main__":
    main()
