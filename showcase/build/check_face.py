"""Does speech survive every expression? Mixes each viseme into each mouth and counts what breaks.

    python3 showcase/build/check_face.py [OLD.npz]

A triangle of the skin that faces the other way once the shapes are added has been folded over:
that is what a torn or crossed mouth is made of. The lips are also checked against each other.
"""
import pathlib
import re
import subprocess
import json
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import head

VIS = ["pp", "ff", "th", "dd", "kk", "ch", "ss", "nn", "rr", "aa", "e", "ih", "oh", "ou"]


def folded(base, tri, moved):
    """Triangles in front that turned over, by area, as a share of a square centimetre."""
    def facing(p):
        a, b, c = (p[tri[:, k]][:, [0, 2]] for k in range(3))
        return ((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]) / 2
    r, m = facing(base), facing(moved)
    # only skin that is seen at rest: what faces inwards there is the inside of a lip
    size = np.linalg.norm(np.cross(base[tri[:, 1]] - base[tri[:, 0]], base[tri[:, 2]] - base[tri[:, 0]]), axis=1) / 2
    # and what is nearly edge-on is the underside of the jaw, which turns from sight when the mouth opens
    front = (r * np.sign(np.median(r)) > 2e-9) & (np.abs(r) > .35 * size)
    return np.abs(m[front & (r * m < 0) & (np.abs(m) > 2e-8)]).sum() * 1e4


def new_face():
    js = "import('" + str(pathlib.Path(__file__).resolve().parents[1] / "site/expressions.js") + "').then(m=>console.log(JSON.stringify(m.EXPRESSIONS.map(e=>[e.id,e.shapes]))))"
    presets = json.loads(subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, check=True).stdout)
    meshes, skin, states = head.build(0, 1)
    m = meshes["FaceSkin"]
    n = len(skin.rest)
    tri = m.tri[(m.tri < n).all(1)]
    v = m.v
    up = skin.loop_index["M"][:len(head.S_LIP)]
    lo = np.concatenate([[up[0]], skin.loop_index["M"][len(head.S_LIP):][::-1], [up[-1]]])
    rows, worst_gap = [], 1
    for name, shapes in presets:
        for vis in VIS:
            p = v.copy()
            for k, w in {**shapes, "vrc.v_" + vis: 1}.items():
                if k in m.morphs:
                    p = p + m.morphs[k] * w
            # around the mouth only: the lids are shut and opened by their own shapes
            near = (v[tri][:, :, 1].max(1) < -.05) & (np.abs(v[tri][:, :, 0]).max(1) < .045) & (v[tri][:, :, 2].max(1) < 1.560) & (v[tri][:, :, 2].min(1) > 1.500)
            rows.append((folded(v, tri[near], p), name, vis))
            worst_gap = min(worst_gap, (p[up, 2] - p[lo, 2]).min())
    return rows, worst_gap


def old_face(path):
    d = np.load(path)
    names = list(d["names"])
    base, tri, keys = d["base"], d["tri"], d["keys"]
    near = (base[tri][:, :, 1].max(1) < -.05) & (np.abs(base[tri][:, :, 0]).max(1) < .045) & (base[tri][:, :, 2].max(1) < 1.560) & (base[tri][:, :, 2].min(1) > 1.500)
    mouths = [["MouthCornerPullLeft", "MouthCornerPullRight"], ["MouthFrownLeft", "MouthFrownRight"], ["にっこり"], ["にやり"], ["ω"], ["▲"], ["∧"], ["□"], ["ワ"], ["ぺろっ"], ["口横広げ"]]
    rows = []
    for mouth in mouths:
        for vis in VIS:
            p = base.copy()
            for k in mouth + ["vrc.v_" + vis]:
                p = p + keys[names.index(k)] - base
            rows.append((folded(base, tri[near], p), "+".join(mouth), vis))
    return rows


def report(title, rows):
    bad = [r for r in rows if r[0] > .002]
    print(f"{title}: {len(rows)} mixes, {len(bad)} with skin folded over; worst {max(rows)[0] * 100:.1f} mm2 ({max(rows)[1]} + {max(rows)[2]})")
    by = {}
    for area, name, _ in bad:
        by[name] = max(by.get(name, 0), area * 100)
    if by:
        print("   ", ", ".join(f"{k} {v:.1f}" for k, v in sorted(by.items(), key=lambda x: -x[1])))
    return bad


if __name__ == "__main__":
    rows, gap = new_face()
    bad = report("new face", rows)
    print(f"new face: closest the lips come is {gap * 1000:+.3f} mm")
    if len(sys.argv) > 1:
        report("old face", old_face(sys.argv[1]))
    sys.exit(bool(bad) or gap < -1e-5)
