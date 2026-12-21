"""Takes the body, hair, ears, tail and armature out of a built cass.blend as plain arrays.

    blender -b --factory-startup FILE.blend --python showcase/build/extract.py -- OUT.npz

Everything after this step is numpy and needs no Blender.
"""
import json
import sys

import bpy
import numpy as np

OUT = sys.argv[sys.argv.index("--") + 1]
# The tiles worn at rest: Cor's hair and not the retired short one.
SKIP = {"Hair": {"hair.short", "hair.default.short"}}
data = {}

arm = bpy.data.objects["Armature"].data
bones = [b for b in arm.bones if not b.name.startswith("Skirt")]
data["bones"] = np.array(json.dumps([
    {"name": b.name, "parent": b.parent.name if b.parent else None,
     "head": list(b.head_local), "tail": list(b.tail_local)} for b in bones]))
index = {b.name: i for i, b in enumerate(bones)}


def take(name):
    obj = bpy.data.objects[name]
    mesh = obj.data
    mesh.calc_loop_triangles()
    n = len(mesh.loops)
    co = np.array([v.co[:] for v in mesh.vertices])
    vi = np.empty(n, int); mesh.loops.foreach_get("vertex_index", vi)
    nor = np.empty(n * 3); mesh.corner_normals.foreach_get("vector", nor); nor = nor.reshape(-1, 3)
    uv = np.empty(n * 2); mesh.uv_layers["UVMap"].data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
    tile = np.empty(n * 2); mesh.uv_layers["Tile"].data.foreach_get("uv", tile); tile = np.floor(tile.reshape(-1, 2)).astype(int)
    tris = np.array([t.loops[:] for t in mesh.loop_triangles])
    groups = [index.get(g.name, -1) for g in obj.vertex_groups]
    W = np.zeros((len(co), len(bones)))
    for v in mesh.vertices:
        for g in v.groups:
            if groups[g.group] >= 0:
                W[v.index, groups[g.group]] += g.weight
    key = np.concatenate([vi[:, None], np.round(nor * 200), np.round(uv * 40000), tile], 1)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    data[name + ".v"] = co[vi[first]]; data[name + ".n"] = nor[first]; data[name + ".uv"] = uv[first]
    data[name + ".tile"] = tile[first]; data[name + ".tri"] = inv[tris]; data[name + ".w"] = W[vi[first]]
    data[name + ".src"] = vi[first]
    print("took", name, len(first), len(tris), {tuple(t) for t in tile[first]})


for name in ("Skin", "Hair", "Ears", "Tail", "Outfit_Boots"):
    take(name)
np.savez_compressed(OUT, **data)
