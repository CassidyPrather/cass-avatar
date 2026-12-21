"""Meshes as arrays, and a GLB writer. No Blender, no dependencies past numpy."""
import json
import struct

import numpy as np


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def mix(a, b, t):
    t = np.asarray(t, float)[..., None]
    return np.asarray(a) * (1 - t) + np.asarray(b) * t


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def normals(v, tri):
    n = np.zeros_like(v)
    f = np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]])
    for k in range(3):
        np.add.at(n, tri[:, k], f)
    return unit(n)


def weld_normals(v, tri, tol=1e-5):
    """Smooth normals as if vertices in the same place were one: no seam where a UV seam is."""
    key = np.round(v / tol).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    f = np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]])
    n = np.zeros((inv.max() + 1, 3))
    for k in range(3):
        np.add.at(n, inv[tri[:, k]], f)
    return unit(n)[inv]


def grid_tris(rows, cols, wrap=False, flip=False):
    """Triangles of a rows x cols grid of vertices, row-major; wrap joins the last column to the first."""
    out = []
    for r in range(rows - 1):
        for c in range(cols if wrap else cols - 1):
            a, b = r * cols + c, r * cols + (c + 1) % cols
            d, e = a + cols, b + cols
            out += [(a, b, e), (a, e, d)]
    t = np.array(out)
    return t[:, ::-1] if flip else t


class Mesh:
    """One primitive. Any of uv, col (rgba), sway (4), w (dense bone weights) may be None."""

    def __init__(self, name, v, tri, material, n=None, uv=None, col=None, w=None, extra=None):
        self.name, self.material = name, material
        self.v, self.tri = np.asarray(v, float), np.asarray(tri, int)
        self.n = normals(self.v, self.tri) if n is None else np.asarray(n, float)
        self.uv = None if uv is None else np.asarray(uv, float)
        self.col = None if col is None else np.asarray(col, float)
        if self.col is not None and self.col.ndim == 1:
            self.col = np.tile(self.col, (len(self.v), 1))
        if self.col is not None and self.col.shape[1] == 3:
            self.col = np.concatenate([self.col, np.ones((len(self.col), 1))], 1)
        self.w, self.extra = w, extra
        self.morphs = {}
        self.outline, self.hang = False, None      # drawn with an outline; offsets from the root of a hanging strand

    def flipped(self):
        self.tri = self.tri[:, ::-1]
        return self


def join(name, meshes, material=None):
    material = material or meshes[0].material
    count = np.cumsum([0] + [len(m.v) for m in meshes])
    total = count[-1]

    def cat(attr, default):
        if all(getattr(m, attr) is None for m in meshes):
            return None
        return np.concatenate([getattr(m, attr) if getattr(m, attr) is not None else np.tile(np.array(default, float), (len(m.v), 1)) for m in meshes])
    width = next((m.w.shape[1] for m in meshes if m.w is not None), 1)
    out = Mesh(name, np.concatenate([m.v for m in meshes]),
               np.concatenate([m.tri + count[i] for i, m in enumerate(meshes)]), material,
               n=np.concatenate([m.n for m in meshes]), uv=cat("uv", (0, 0)), col=cat("col", (1, 1, 1, 1)),
               w=cat("w", np.zeros(width)), extra=cat("extra", (0, 0, 0, 0)))
    for key in dict.fromkeys(k for m in meshes for k in m.morphs):
        d = np.zeros((total, 3))
        for i, m in enumerate(meshes):
            if key in m.morphs:
                d[count[i]:count[i + 1]] = m.morphs[key]
        out.morphs[key] = d
    return out


def to_y_up(a):
    """The model is made as Blender has it, Z up and facing -Y; glTF is Y up and faces +Z."""
    a = np.asarray(a, float)
    return np.stack([a[..., 0], a[..., 2], -a[..., 1]], -1)


class Glb:
    def __init__(self):
        self.bin = bytearray()
        self.doc = {"asset": {"version": "2.0", "generator": "cass showcase"}, "scene": 0,
                    "scenes": [{"nodes": []}], "nodes": [], "meshes": [], "accessors": [], "bufferViews": [],
                    "buffers": [{}], "materials": [], "skins": [], "textures": [], "images": [], "samplers": [{"wrapS": 10497, "wrapT": 10497, "magFilter": 9729, "minFilter": 9987}]}
        self.materials = {}

    def view(self, raw, target=None):
        while len(self.bin) % 4:
            self.bin.append(0)
        v = {"buffer": 0, "byteOffset": len(self.bin), "byteLength": len(raw)}
        if target:
            v["target"] = target
        self.bin += raw
        self.doc["bufferViews"].append(v)
        return len(self.doc["bufferViews"]) - 1

    def accessor(self, arr, ctype, kind, target=None, minmax=False, normalized=False):
        dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8, 5122: np.int16, 5120: np.int8}[ctype]
        a = np.asarray(arr).astype(dt)
        acc = {"bufferView": self.view(a.tobytes(), target), "componentType": ctype, "count": len(a), "type": kind}
        if normalized:
            acc["normalized"] = True
        if minmax:
            acc["min"], acc["max"] = [float(x) for x in np.atleast_1d(a.min(0))], [float(x) for x in np.atleast_1d(a.max(0))]
        self.doc["accessors"].append(acc)
        return len(self.doc["accessors"]) - 1

    def direction(self, n):
        """Unit vectors as signed bytes, padded to four (KHR_mesh_quantization)."""
        a = np.round(np.c_[unit(n), np.zeros(len(n))] * 127).astype(np.int8)
        i = self.view(a.tobytes(), 34962); self.doc["bufferViews"][i]["byteStride"] = 4
        self.doc["accessors"].append({"bufferView": i, "componentType": 5120, "count": len(a), "type": "VEC3", "normalized": True})
        return len(self.doc["accessors"]) - 1

    def sparse(self, delta):
        moved = np.flatnonzero(np.abs(delta).max(1) > 2e-6)
        d = delta.astype(np.float32)
        acc = {"componentType": 5126, "count": len(d), "type": "VEC3", "min": [float(x) for x in d.min(0)], "max": [float(x) for x in d.max(0)]}
        if len(moved):
            acc["sparse"] = {"count": len(moved),
                             "indices": {"bufferView": self.view(moved.astype(np.uint16 if len(d) < 65536 else np.uint32).tobytes()), "componentType": 5123 if len(d) < 65536 else 5125},
                             "values": {"bufferView": self.view(d[moved].tobytes())}}
        self.doc["accessors"].append(acc)
        return len(self.doc["accessors"]) - 1

    def material(self, name, **kw):
        if name not in self.materials:
            self.materials[name] = len(self.doc["materials"])
            m = {"name": name, "doubleSided": True, "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 1}}
            m.update(kw)
            self.doc["materials"].append(m)
        return self.materials[name]

    def skeleton(self, bones):
        """bones: list of {name, parent, head}. World-aligned joints, so a pose is a rotation about world axes."""
        self.bones = bones
        head = to_y_up([b["head"] for b in bones])
        index = {b["name"]: i for i, b in enumerate(bones)}
        base = len(self.doc["nodes"])
        for i, b in enumerate(bones):
            p = index[b["parent"]] if b["parent"] else None
            t = head[i] - (head[p] if p is not None else 0)
            self.doc["nodes"].append({"name": b["name"], "translation": [float(x) for x in t]})
        for i, b in enumerate(bones):
            if b["parent"]:
                self.doc["nodes"][base + index[b["parent"]]].setdefault("children", []).append(base + i)
            else:
                self.doc["scenes"][0]["nodes"].append(base + i)
        ibm = np.tile(np.eye(4), (len(bones), 1, 1))
        ibm[:, 3, :3] = -head
        self.doc["skins"].append({"joints": [base + i for i in range(len(bones))], "inverseBindMatrices": self.accessor(ibm.reshape(-1, 16), 5126, "MAT4")})

    def mesh(self, m, material_extra=None):
        used = np.unique(m.tri)
        remap = np.zeros(len(m.v), int); remap[used] = np.arange(len(used))
        tri = remap[m.tri]
        at = {"POSITION": self.accessor(to_y_up(m.v[used]), 5126, "VEC3", 34962, True),
              "NORMAL": self.direction(to_y_up(m.n[used]))}
        if getattr(m, "outline", False):
            at["_LINE"] = self.direction(to_y_up(weld_normals(m.v[used], tri)))
        if m.uv is not None:
            at["TEXCOORD_0"] = self.accessor(m.uv[used], 5126, "VEC2", 34962)
        if m.col is not None:
            c = np.clip(m.col[used], 0, 1)
            at["COLOR_0"] = self.accessor(np.round(c * 255), 5121, "VEC4", 34962, normalized=True)
        if m.extra is not None:
            at["_SWAY"] = self.accessor(m.extra[used], 5126, "VEC4", 34962)
        if getattr(m, "hang", None) is not None:
            h = m.hang[used]
            at["_HANG"] = self.accessor(np.concatenate([to_y_up(h[:, :3]), h[:, 3:]], 1), 5126, "VEC4", 34962)
        if m.w is not None:
            w = m.w[used]
            j = np.argsort(-w, 1)[:, :4]
            k = np.take_along_axis(w, j, 1)
            k = k / np.maximum(k.sum(1, keepdims=True), 1e-9)
            j = np.where(k > 0, j, 0)
            at["JOINTS_0"] = self.accessor(j, 5121, "VEC4", 34962)
            # whole parts of 255; what rounding loses goes to the heaviest
            b = np.floor(k * 255 + .5).astype(int); b[:, 0] += 255 - b.sum(1)
            at["WEIGHTS_0"] = self.accessor(b, 5121, "VEC4", 34962, normalized=True)
        prim = {"attributes": at, "indices": self.accessor(tri.reshape(-1), 5123 if len(used) < 65536 else 5125, "SCALAR", 34963),
                "material": self.material(m.material, **(material_extra or {}))}
        mesh = {"name": m.name, "primitives": [prim]}
        if m.morphs:
            prim["targets"] = [{"POSITION": self.sparse(to_y_up(d[used]))} for d in m.morphs.values()]
            mesh["extras"] = {"targetNames": list(m.morphs)}
            mesh["weights"] = [0.0] * len(m.morphs)
        self.doc["meshes"].append(mesh)
        node = {"name": m.name, "mesh": len(self.doc["meshes"]) - 1}
        if m.w is not None:
            node["skin"] = 0
        self.doc["nodes"].append(node)
        self.doc["scenes"][0]["nodes"].append(len(self.doc["nodes"]) - 1)

    def save(self, path):
        doc = {k: v for k, v in self.doc.items() if v != []}
        while len(self.bin) % 4:
            self.bin.append(0)
        doc["extensionsUsed"] = doc["extensionsRequired"] = ["KHR_mesh_quantization"]
        doc["buffers"] = [{"byteLength": len(self.bin)}]
        j = json.dumps(doc, separators=(",", ":"), ensure_ascii=True).encode()
        j += b" " * (-len(j) % 4)
        with open(path, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(j) + 8 + len(self.bin)))
            f.write(struct.pack("<II", len(j), 0x4E4F534A) + j)
            f.write(struct.pack("<II", len(self.bin), 0x004E4942) + bytes(self.bin))


def rounder(m, times=1):
    """Each triangle made four, the new points lifted onto a curve that the corner normals describe (PN triangles).

    The modelled vertices stay where they are; only the straight edges between them round out.
    """
    for _ in range(times):
        wn = weld_normals(m.v, m.tri)
        e = np.sort(np.concatenate([m.tri[:, [0, 1]], m.tri[:, [1, 2]], m.tri[:, [2, 0]]]), 1)
        uniq, inv = np.unique(e, axis=0, return_inverse=True)
        inv = inv.reshape(3, -1) + len(m.v)
        a, b = uniq[:, 0], uniq[:, 1]
        pa, pb, na, nb = m.v[a], m.v[b], wn[a], wn[b]
        d = pb - pa
        # a fold sharper than this is meant to be sharp
        soft = np.clip((np.einsum("ij,ij->i", na, nb) - .2) / .4, 0, 1)[:, None]
        mid = (pa + pb) / 2 + soft * (np.einsum("ij,ij->i", d, nb)[:, None] * nb - np.einsum("ij,ij->i", d, na)[:, None] * na) / 8
        t = m.tri
        ab, bc, ca = inv
        tri = np.concatenate([np.stack(x, 1) for x in ((t[:, 0], ab, ca), (t[:, 1], bc, ab), (t[:, 2], ca, bc), (ab, bc, ca))])

        def half(x):
            return None if x is None else np.concatenate([x, (x[a] + x[b]) / 2])
        out = Mesh(m.name, np.concatenate([m.v, mid]), tri, m.material, n=unit(half(m.n)), uv=half(m.uv), col=half(m.col), w=half(m.w), extra=half(m.extra))
        out.outline = getattr(m, "outline", False)
        m = out
    return m
