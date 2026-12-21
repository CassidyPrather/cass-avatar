"""Tools for cutting and sewing: shells off the body, tubes, ruffles, strands."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.spatial import cKDTree

from lib import Mesh, grid_tris, normals, smooth, unit

TAU = 2 * np.pi


class Body:
    """The skin with its seams welded, as the thing clothes are cut from and weighted by."""

    def __init__(self, data, bones):
        src, tri = data["Skin.src"], data["Skin.tri"]
        n = src.max() + 1
        self.v, self.w = np.zeros((n, 3)), np.zeros((n, data["Skin.w"].shape[1]))
        self.v[src], self.w[src] = data["Skin.v"], data["Skin.w"]
        self.tri = src[tri]
        used = np.zeros(n, bool); used[self.tri] = True
        self.n = normals(self.v, self.tri)
        self.bones = bones
        self.index = {b["name"]: i for i, b in enumerate(bones)}
        self.used = np.flatnonzero(used)
        self.arm = self.w[:, [i for k, i in self.index.items() if any(s in k for s in ("Arm", "Hand", "Index", "Middle", "Ring", "Little", "Thumb"))]].sum(1)
        self._trees = {}

    def weights(self, p, only=None, k=6, blur=1.0):
        """Bone weights for points, from the skin nearest them. `only`: a mask of skin vertices to ask."""
        key = None if only is None else only.tobytes()
        if key not in self._trees:
            ids = self.used if only is None else np.intersect1d(self.used, np.flatnonzero(only))
            self._trees[key] = ids, cKDTree(self.v[ids])
        ids, tree = self._trees[key]
        d, i = tree.query(p, k=k)
        s = 1 / (d + .004 * blur) ** 2
        w = np.einsum("nk,nkb->nb", s, self.w[ids[i]])
        return w / w.sum(1, keepdims=True)

    def bone(self, name, n):
        w = np.zeros((n, self.w.shape[1])); w[:, self.index[name]] = 1
        return w


class Rings:
    """How far the trunk stands out from its middle at each height and angle, with the arms left off."""

    def __init__(self, body, z0=.80, z1=1.47, steps=68, around=72):
        self.z = np.linspace(z0, z1, steps)
        self.c = np.zeros((steps, 2)); self.a = np.linspace(0, TAU, around + 1)
        self.r = np.zeros((steps, around + 1))
        keep = body.arm[body.tri].max(1) < .45
        t = body.v[body.tri[keep]]
        for i, z in enumerate(self.z):
            pts = []
            for a, b in ((0, 1), (1, 2), (2, 0)):
                p, q = t[:, a], t[:, b]
                hit = (p[:, 2] - z) * (q[:, 2] - z) < 0
                s = (z - p[hit, 2]) / (q[hit, 2] - p[hit, 2])
                pts.append(p[hit, :2] + s[:, None] * (q[hit, :2] - p[hit, :2]))
            pts = np.concatenate(pts)
            c = (pts.min(0) + pts.max(0)) / 2
            # the reach of the convex outline in each direction: cloth does not follow the hollow between the legs
            d = np.stack([np.sin(self.a), -np.cos(self.a)], 1)
            h = (pts @ d.T).max(0) - c @ d.T
            fine = np.linspace(0, TAU, 361)[:-1]
            df = np.stack([np.sin(fine), -np.cos(fine)], 1)
            hf = (pts @ df.T).max(0) - c @ df.T
            r = (hf[None] / np.maximum(d @ df.T, 1e-3) + np.where(d @ df.T > .05, 0, 9)).min(1)
            self.c[i], self.r[i] = c, r
        k = np.exp(-.5 * (np.arange(-3, 4) / 1.4) ** 2); k /= k.sum()
        pad = np.concatenate([self.r[:1]] * 3 + [self.r] + [self.r[-1:]] * 3)
        self.r = np.stack([np.convolve(x, k, "valid") for x in pad.T], 1)
        pad = np.concatenate([self.c[:1]] * 3 + [self.c] + [self.c[-1:]] * 3)
        self.c = np.stack([np.convolve(x, k, "valid") for x in pad.T], 1)

    def at(self, a, z):
        """Centre (x, y) and radius at angle a (0 in front, + to the character's left) and height z."""
        a = np.asarray(a) % TAU
        i = np.clip((np.asarray(z) - self.z[0]) / (self.z[1] - self.z[0]), 0, len(self.z) - 1.001)
        j = a / TAU * (len(self.a) - 1)
        i0, j0 = i.astype(int), np.minimum(j.astype(int), len(self.a) - 2)
        u, v = i - i0, j - j0
        r = (self.r[i0, j0] * (1 - u) + self.r[i0 + 1, j0] * u) * (1 - v) + (self.r[i0, j0 + 1] * (1 - u) + self.r[i0 + 1, j0 + 1] * u) * v
        c = self.c[i0] * (1 - u)[..., None] + self.c[i0 + 1] * u[..., None]
        return c, r

    def point(self, a, z, out):
        c, r = self.at(a, z)
        r = r + out
        return np.stack([c[..., 0] + np.sin(a) * r, c[..., 1] - np.cos(a) * r, np.broadcast_to(z, r.shape)], -1)


def clip(v, tri, f, *attrs):
    """Cuts a mesh along f = 0 and keeps f > 0: the cut is a clean line through the triangles."""
    pos = f > 0
    new, table = [[] for _ in range(1 + len(attrs))], {}
    arrays = (v, *attrs)
    out = []

    def cut(a, b):
        key = (min(a, b), max(a, b))
        if key not in table:
            s = f[a] / (f[a] - f[b])
            for k, arr in enumerate(arrays):
                new[k].append(arr[a] + s * (arr[b] - arr[a]))
            table[key] = len(v) + len(new[0]) - 1
        return table[key]
    count = pos[tri].sum(1)
    out += [tuple(t) for t in tri[count == 3]]
    for t in tri[(count == 1) | (count == 2)]:
        k = pos[t]
        lone = np.flatnonzero(k == (k.sum() == 1))[0]
        a, b, c = t[lone], t[(lone + 1) % 3], t[(lone + 2) % 3]
        p, q = cut(a, b), cut(a, c)
        out += [(a, p, q)] if k.sum() == 1 else [(p, b, c), (p, c, q)]
    tri = np.array(out)
    arrays = [np.concatenate([arr, np.array(n)]) if n else arr for arr, n in zip(arrays, new)]
    used = np.unique(tri)
    remap = np.zeros(len(arrays[0]), int); remap[used] = np.arange(len(used))
    return (arrays[0][used], remap[tri], *[a[used] for a in arrays[1:]])


def edges_of(tri):
    e = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
    s = np.sort(e, 1)
    _, first, count = np.unique(s, axis=0, return_index=True, return_counts=True)
    return s[first], e[first[count == 1]]


def relax(v, tri, times=10, pin_edge=False, weight=.6):
    """Evens a surface out by drawing each vertex towards its neighbours. An edge moves only along itself."""
    e, rim = edges_of(tri)
    n = len(v)
    on_rim = np.zeros(n, bool); on_rim[rim] = True

    def average(pairs):
        A = coo_matrix((np.ones(len(pairs) * 2), (np.r_[pairs[:, 0], pairs[:, 1]], np.r_[pairs[:, 1], pairs[:, 0]])), (n, n)).tocsr()
        d = np.asarray(A.sum(1)).ravel()
        return A, np.maximum(d, 1)[:, None]
    A, da = average(e)
    B, db = average(rim) if len(rim) else (None, None)
    v = v.copy()
    for k in range(times):
        for w in (weight, -weight * .94):      # out and back again, so it does not shrink
            m = A @ v / da
            step = m - v
            if B is not None:
                step[on_rim] = 0 if pin_edge else (B @ v / db - v)[on_rim]
            v = v + w * step
    return v


def loops(tri):
    """The open edges as ordered runs of vertices; closed loops do not repeat their first."""
    _, rim = edges_of(tri)
    nxt = {a: b for a, b in rim}
    out, seen = [], set()
    starts = [a for a in nxt if a not in set(nxt.values())] + list(nxt)
    for a in starts:
        if a in seen:
            continue
        run = [a]; seen.add(a)
        while run[-1] in nxt and nxt[run[-1]] not in seen:
            run.append(nxt[run[-1]]); seen.add(run[-1])
        if len(run) > 3:
            out.append(np.array(run))
    return out


def resample(p, step, closed=False):
    p = np.asarray(p, float)
    if closed:
        p = np.concatenate([p, p[:1]])
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p[:, :3], axis=0), axis=1))]      # anything past x, y, z only comes along
    n = max(4, int(round(d[-1] / step)))
    s = np.linspace(0, d[-1], n + 1)
    if closed:
        s = s[:-1]
    return np.stack([np.interp(s, d, p[:, k]) for k in range(p.shape[1])], 1)


def soften(p, times=4, closed=False):
    p = p.copy()
    for _ in range(times):
        q = (np.roll(p, 1, 0) + 2 * p + np.roll(p, -1, 0)) / 4
        if not closed:
            q[0], q[-1] = p[0], p[-1]
        p = q
    return p


def tube(p, r, closed=False, sides=6, up=None, flat=1.0, taper=False, twist=0.0):
    """A cord along p. up: a normal at each point that the flat side faces. Returns v, tri, along."""
    p = np.asarray(p, float); n = len(p)
    t = unit(np.roll(p, -1, 0) - np.roll(p, 1, 0)) if closed else unit(np.gradient(p, axis=0))
    if up is None:
        up = np.zeros_like(p); u = np.array([0., 0., 1.]) if abs(t[0, 2]) < .9 else np.array([0., 1., 0.])
        for i in range(n):
            u = u - t[i] * (u @ t[i]); u = u / np.linalg.norm(u); up[i] = u
    up = unit(up - t * np.einsum("ij,ij->i", up, t)[:, None])
    side = np.cross(t, up)
    a = np.linspace(0, TAU, sides + 1)[:-1]
    r = np.broadcast_to(np.asarray(r, float), (n,)).copy()
    if taper:
        s = np.linspace(0, 1, n); r *= np.sqrt(np.clip(1 - np.abs(2 * s - 1) ** 6, .02, 1))
    ang = a[None] + np.linspace(0, twist, n)[:, None]
    v = p[:, None] + r[:, None, None] * (np.cos(ang)[..., None] * side[:, None] + flat * np.sin(ang)[..., None] * up[:, None])
    v = v.reshape(-1, 3)
    if closed:
        tri = grid_tris(n + 1, sides, wrap=True) % (n * sides)
    else:
        tri = grid_tris(n, sides, wrap=True)
        ends = [(0, i + 1, i) for i in range(1, sides - 1)] + [((n - 1) * sides, (n - 1) * sides + i, (n - 1) * sides + i + 1) for i in range(1, sides - 1)]
        tri = np.concatenate([tri, ends])
    return v, tri[:, ::-1], np.repeat(np.linspace(0, 1, n), sides)


def cast(v, tri, origin, direction, far=9.0):
    """First hit of rays on a mesh, by trying every triangle. Returns points, normals and a mask of hits."""
    origin, direction = np.asarray(origin, float), np.broadcast_to(np.asarray(direction, float), np.shape(origin))
    a, e1, e2 = v[tri[:, 0]], v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]]
    fn = unit(np.cross(e1, e2))
    vn = normals(v, tri)
    P, N, H = np.zeros_like(origin), np.zeros_like(origin), np.zeros(len(origin), bool)
    for i, (o, d) in enumerate(zip(origin, direction)):
        h = np.cross(d, e2); det = np.einsum("ij,ij->i", e1, h)
        with np.errstate(divide="ignore", invalid="ignore"):
            s = o - a; u = np.einsum("ij,ij->i", s, h) / det
            q = np.cross(s, e1); w = q @ d / det
            t = np.einsum("ij,ij->i", e2, q) / det
        ok = (np.abs(det) > 1e-14) & (u > -1e-6) & (w > -1e-6) & (u + w < 1 + 1e-6) & (t > 0) & (t < far)
        if ok.any():
            k = np.flatnonzero(ok)[np.argmin(t[ok])]
            P[i], H[i] = o + d * t[k], True
            nn = vn[tri[k, 0]] * (1 - u[k] - w[k]) + vn[tri[k, 1]] * u[k] + vn[tri[k, 2]] * w[k]
            N[i] = nn / np.linalg.norm(nn) * (1 if nn @ d < 0 else -1)
    return P, N, H


def strands(roots, out, length, width, rows=5, seed=0, lean=None):
    """Fringe: flat strips from `roots`, hanging down. Returns v, tri, hang(x, y, z from the root, phase), along."""
    rng = np.random.default_rng(seed)
    n = len(roots)
    t = np.linspace(0, 1, rows)
    along = unit(np.gradient(roots, axis=0))
    length = np.broadcast_to(length, (n,)) * rng.uniform(.93, 1.05, n)
    down = np.tile([0., 0., -1.], (n, 1)) if lean is None else lean
    V, H, S, T = [], [], [], []
    for i in range(n):
        d = down[i] * t[:, None] + out[i] * (.18 * np.sin(t * np.pi * .8))[:, None]
        w = width / 2 * np.where(t > .97, .45, 1.0)
        c = d * length[i]
        a = np.stack([c + along[i] * w[:, None], c - along[i] * w[:, None]], 1).reshape(-1, 3)
        V.append(roots[i] + out[i] * .0015 + a)
        # the offset from the root leaves the strand's width out, so that it stays as wide however it hangs
        H.append(np.concatenate([np.repeat(c, 2, 0), np.full((len(a), 1), rng.uniform(.02, .98))], 1))
        S.append(np.repeat(t, 2))
        T.append(grid_tris(rows, 2) + i * rows * 2)
    return np.concatenate(V), np.concatenate(T), np.concatenate(H), np.concatenate(S)
