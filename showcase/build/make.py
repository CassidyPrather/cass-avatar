"""Builds showcase/site/cass.glb and its textures.

    python3 showcase/build/make.py BASE.npz        (BASE.npz is extract.py's)
"""
import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import head
import outfit
from lib import Glb, Mesh, join, rgb, rounder

SITE = HERE.parent / "site"
BANGS = False                             # head.fringe, which is not Cor's hair but goes under it


def load(path):
    data = np.load(path)
    bones = json.loads(str(data["bones"]))
    return data, bones


def taken(data, name, material, tiles=None, col=None):
    tri = data[name + ".tri"]
    if tiles:
        keep = np.array([tuple(t) in tiles for t in data[name + ".tile"]])
        tri = tri[keep[tri].all(1)]
    m = Mesh(name, data[name + ".v"], tri, material, n=data[name + ".n"], uv=data[name + ".uv"] * [1, -1] + [0, 1], w=data[name + ".w"], col=col)
    m.outline = True
    return m


def main():
    data, bones = load(sys.argv[1])
    clothes, bones, hide, sit = outfit.build(data, bones)
    index = {b["name"]: i for i, b in enumerate(bones)}
    meshes = []
    face, _, _ = head.build(index["Head"], len(bones))
    face["FaceSkin"].outline = True
    meshes += face.values()
    hair = taken(data, "Hair", "hair", tiles={(2, 3)})
    if BANGS:
        meshes.append(head.fringe(index["Head"], len(bones), hair))
    # the old tail was made to sit on bare skin; this one sits on the skirt
    for b in bones:
        if b["name"].startswith("Tail"):
            b["head"] = list(sit - [0, .05 if b["name"] == "Tail1" else .02, 0]); b["tail"] = list(sit + [0, .04, 0])
    tail = outfit.cotton_tail(sit, .064, np.eye(len(bones))[[index["Tail2"]]])
    meshes += [rounder(hair), taken(data, "Ears", "hair"), tail]
    skin = taken(data, "Skin", "skin", col=np.tile(head.SKIN, (len(data["Skin.v"]), 1)))
    skin.uv = None
    skin.tri = skin.tri[~hide[data["Skin.src"]][skin.tri].all(1)]
    meshes.append(skin)
    for m in meshes:
        m.w = np.pad(m.w, ((0, 0), (0, len(bones) - m.w.shape[1])))
    meshes += clothes
    glb = Glb()
    glb.skeleton(bones)
    for m in meshes:
        glb.mesh(m)
    glb.save(SITE / "cass.glb")
    print("cass.glb", (SITE / "cass.glb").stat().st_size, "bytes;", sum(len(m.tri) for m in meshes), "triangles")


if __name__ == "__main__":
    main()
