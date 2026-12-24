"""Tools for cutting and sewing in numpy: shells off the body, tubes, ruffles, strands.

What kitbash/rodeo.py makes its costume with. A surface here is an array of points
and an array of triangles; heights are up Z and the figure faces -Y, as in
the model.
"""

import numpy as np
from mathutils.kdtree import KDTree

TAU = 2.0 * np.pi


def smooth(a, b, x):
    """0 at a and 1 at b, whichever is the greater."""
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def normals(v, tri):
    n = np.zeros_like(v)
    f = np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]])
    for k in range(3):
        np.add.at(n, tri[:, k], f)
    return unit(n)


def grid(rows, cols, wrap=False):
    """Triangles of a rows x cols grid of points, row by row; wrap joins the last column to the first."""
    out = []
    for r in range(rows - 1):
        for c in range(cols if wrap else cols - 1):
            a, b = r * cols + c, r * cols + (c + 1) % cols
            out += [(a, b, b + cols), (a, b + cols, a + cols)]
    return np.array(out)


class Body:
    """The skin, as the thing clothes are cut from and weighted by."""

    def __init__(self, co, tri, table, bones):
        self.v, self.tri, self.bones = co, tri, list(bones)
        self.index = {name: i for i, name in enumerate(self.bones)}
        self.w = np.zeros((len(co), len(self.bones)))
        for name, values in table.items():
            self.w[:, self.index[name]] = values
        self.n = normals(co, tri)
        limb = [i for name, i in self.index.items() if any(part in name for part in ("Arm", "Hand", "Index", "Middle", "Ring", "Little", "Thumb"))]
        self.arm = self.w[:, limb].sum(1)
        self._trees = {}

    def weights(self, p, only=None, k=6, blur=1.0):
        """Bone weights for points, from the skin nearest them. `only` is a mask of the skin to ask."""
        key = None if only is None else only.tobytes()
        if key not in self._trees:
            ids = np.arange(len(self.v)) if only is None else np.flatnonzero(only)
            tree = KDTree(len(ids))
            for row, i in enumerate(ids):
                tree.insert(self.v[i], row)
            tree.balance()
            self._trees[key] = ids, tree
        ids, tree = self._trees[key]
        k = min(k, len(ids))
        out = np.zeros((len(p), self.w.shape[1]))
        for row, point in enumerate(p):
            found = tree.find_n(point, k)
            share = np.array([1.0 / (distance + 0.004 * blur) ** 2 for _co, _i, distance in found])
            out[row] = share @ self.w[ids[[i for _co, i, _distance in found]]]
        return out / out.sum(1, keepdims=True)

    def on(self, shares, n):
        """n points that all hang on the same bones: {name: share}."""
        w = np.zeros((n, self.w.shape[1]))
        for name, share in shares.items():
            w[:, self.index[name]] = share
        return w

    def table(self, table, n):
        """Weights given by bone name, as a matrix."""
        w = np.zeros((n, self.w.shape[1]))
        for name, values in table.items():
            w[:, self.index[name]] = values
        return w


class Rings:
    """How far the trunk stands out from its middle at each height and bearing, with the arms left off.

    It is the reach of the convex outline: cloth does not follow the hollow between the legs.
    """

    def __init__(self, body, z0=0.80, z1=1.47, steps=68, around=72):
        self.z, self.a = np.linspace(z0, z1, steps), np.linspace(0.0, TAU, around + 1)
        self.c, self.r = np.zeros((steps, 2)), np.zeros((steps, around + 1))
        t = body.v[body.tri[body.arm[body.tri].max(1) < 0.45]]
        fine = np.linspace(0.0, TAU, 361)[:-1]
        d, df = (np.stack([np.sin(a), -np.cos(a)], 1) for a in (self.a, fine))
        for i, z in enumerate(self.z):
            points = []
            for a, b in ((0, 1), (1, 2), (2, 0)):
                p, q = t[:, a], t[:, b]
                hit = (p[:, 2] - z) * (q[:, 2] - z) < 0
                s = (z - p[hit, 2]) / (q[hit, 2] - p[hit, 2])
                points.append(p[hit, :2] + s[:, None] * (q[hit, :2] - p[hit, :2]))
            points = np.concatenate(points)
            c = (points.min(0) + points.max(0)) / 2.0
            reach = (points @ df.T).max(0) - c @ df.T
            self.c[i] = c
            self.r[i] = (reach[None] / np.maximum(d @ df.T, 1e-3) + np.where(d @ df.T > 0.05, 0.0, 9.0)).min(1)
        kernel = np.exp(-0.5 * (np.arange(-3, 4) / 1.4) ** 2)
        kernel /= kernel.sum()
        for name in ("r", "c"):
            field = getattr(self, name)
            padded = np.concatenate([field[:1]] * 3 + [field] + [field[-1:]] * 3)
            setattr(self, name, np.stack([np.convolve(line, kernel, "valid") for line in padded.T], 1))

    def at(self, a, z):
        """The middle (x, y) and the reach at a bearing (0 ahead, + to her left) and a height."""
        a = np.asarray(a) % TAU
        i = np.clip((np.asarray(z) - self.z[0]) / (self.z[1] - self.z[0]), 0.0, len(self.z) - 1.001)
        j = a / TAU * (len(self.a) - 1)
        i0, j0 = i.astype(int), np.minimum(j.astype(int), len(self.a) - 2)
        u, v = i - i0, j - j0
        r = (self.r[i0, j0] * (1 - u) + self.r[i0 + 1, j0] * u) * (1 - v) + (self.r[i0, j0 + 1] * (1 - u) + self.r[i0 + 1, j0 + 1] * u) * v
        return self.c[i0] * (1 - u)[..., None] + self.c[i0 + 1] * u[..., None], r

    def point(self, a, z, out):
        c, r = self.at(a, z)
        r = r + out
        return np.stack([c[..., 0] + np.sin(a) * r, c[..., 1] - np.cos(a) * r, np.broadcast_to(z, r.shape)], -1)


def clip(v, tri, f, *others):
    """Cuts a surface along f = 0 and keeps f > 0; the cut is a clean line through the triangles."""
    arrays, new, table, out = (v, *others), [[] for _ in range(1 + len(others))], {}, []
    inside = f > 0

    def cut(a, b):
        key = (min(a, b), max(a, b))
        if key not in table:
            s = f[a] / (f[a] - f[b])
            for k, array in enumerate(arrays):
                new[k].append(array[a] + s * (array[b] - array[a]))
            table[key] = len(v) + len(new[0]) - 1
        return table[key]

    count = inside[tri].sum(1)
    out += [tuple(t) for t in tri[count == 3]]
    for t in tri[(count == 1) | (count == 2)]:
        k = inside[t]
        lone = np.flatnonzero(k == (k.sum() == 1))[0]
        a, b, c = t[lone], t[(lone + 1) % 3], t[(lone + 2) % 3]
        p, q = cut(a, b), cut(a, c)
        out += [(a, p, q)] if k.sum() == 1 else [(p, b, c), (p, c, q)]
    tri = np.array(out)
    arrays = [np.concatenate([array, np.array(added)]) if added else array for array, added in zip(arrays, new)]
    used = np.unique(tri)
    renumber = np.zeros(len(arrays[0]), int)
    renumber[used] = np.arange(len(used))
    return (arrays[0][used], renumber[tri], *[array[used] for array in arrays[1:]])


def edges_of(tri):
    """Every edge once, and the open ones as they run round the surface."""
    e = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
    s = np.sort(e, 1)
    _, first, count = np.unique(s, axis=0, return_index=True, return_counts=True)
    return s[first], e[first[count == 1]]


def relax(v, tri, times=10, weight=0.6):
    """Evens a surface out by drawing each point towards its neighbours. An edge moves only along itself."""
    e, rim = edges_of(tri)
    on_rim = np.zeros(len(v), bool)
    on_rim[rim] = True

    def average(pairs):
        ends, others = np.r_[pairs[:, 0], pairs[:, 1]], np.r_[pairs[:, 1], pairs[:, 0]]
        count = np.maximum(np.bincount(ends, minlength=len(v)), 1)[:, None]

        def of(points):
            total = np.zeros_like(points)
            np.add.at(total, ends, points[others])
            return total / count
        return of

    everywhere, along = average(e), average(rim) if len(rim) else None
    v = v.copy()
    for _ in range(times):
        for w in (weight, -weight * 0.94):      # out and back again, so that it does not shrink
            step = everywhere(v) - v
            if along is not None:
                step[on_rim] = (along(v) - v)[on_rim]
            v = v + w * step
    return v


def loops(tri):
    """The open edges as ordered runs of points; a closed loop does not repeat its first."""
    _, rim = edges_of(tri)
    after = {a: b for a, b in rim}
    out, seen = [], set()
    ends = set(after.values())
    for a in [a for a in after if a not in ends] + list(after):
        if a in seen:
            continue
        run = [a]
        seen.add(a)
        while run[-1] in after and after[run[-1]] not in seen:
            run.append(after[run[-1]])
            seen.add(run[-1])
        if len(run) > 3:
            out.append(np.array(run))
    return out


def resample(p, step, closed=False):
    """Points evenly along a line; whatever a row has past x, y, z only comes along."""
    p = np.asarray(p, float)
    if closed:
        p = np.concatenate([p, p[:1]])
    d = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(p[:, :3], axis=0), axis=1))]
    s = np.linspace(0.0, d[-1], max(4, int(round(d[-1] / step))) + 1)
    if closed:
        s = s[:-1]
    return np.stack([np.interp(s, d, p[:, k]) for k in range(p.shape[1])], 1)


def soften(p, times=4, closed=False):
    p = p.copy()
    for _ in range(times):
        q = (np.roll(p, 1, 0) + 2.0 * p + np.roll(p, -1, 0)) / 4.0
        if not closed:
            q[0], q[-1] = p[0], p[-1]
        p = q
    return p


def monotone(x, y, at):
    """A smooth curve through points that never overshoots them (Fritsch and Carlson's)."""
    h, d = np.diff(x)[:, None], np.diff(y, axis=0) / np.diff(x)[:, None]
    slope = np.zeros_like(y)
    a, b = 2.0 * h[1:] + h[:-1], h[1:] + 2.0 * h[:-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        slope[1:-1] = np.where(d[:-1] * d[1:] > 0.0, (a + b) / (a / d[:-1] + b / d[1:]), 0.0)
    slope[0], slope[-1] = d[0], d[-1]
    i = np.clip(np.searchsorted(x, at, side="right") - 1, 0, len(x) - 2)
    t = ((at - x[i]) / h[i, 0])[:, None]
    return ((2 * t ** 3 - 3 * t ** 2 + 1) * y[i] + (t ** 3 - 2 * t ** 2 + t) * h[i] * slope[i]
            + (3 * t ** 2 - 2 * t ** 3) * y[i + 1] + (t ** 3 - t ** 2) * h[i] * slope[i + 1])


def tube(p, r, closed=False, sides=6, up=None, flat=1.0, twist=0.0):
    """A cord along p. `up` is a normal at each point that its flat side faces."""
    p = np.asarray(p, float)
    n = len(p)
    t = unit(np.roll(p, -1, 0) - np.roll(p, 1, 0)) if closed else unit(np.gradient(p, axis=0))
    if up is None:
        up = np.zeros_like(p)
        u = np.array([0.0, 0.0, 1.0]) if abs(t[0, 2]) < 0.9 else np.array([0.0, 1.0, 0.0])
        for i in range(n):
            u = u - t[i] * (u @ t[i])
            up[i] = u = u / np.linalg.norm(u)
    up = unit(up - t * np.einsum("ij,ij->i", up, t)[:, None])
    side = np.cross(t, up)
    a = np.linspace(0.0, TAU, sides + 1)[:-1] + np.pi / 2.0      # a corner on top, whatever the count
    turn = a[None] + np.linspace(0.0, twist, n)[:, None]
    r = np.broadcast_to(np.asarray(r, float), (n,))
    v = (p[:, None] + r[:, None, None] * (np.cos(turn)[..., None] * side[:, None] + flat * np.sin(turn)[..., None] * up[:, None])).reshape(-1, 3)
    if closed:
        return v, (grid(n + 1, sides, wrap=True) % (n * sides))[:, ::-1]
    last = (n - 1) * sides
    ends = [(0, i + 1, i) for i in range(1, sides - 1)] + [(last, last + i, last + i + 1) for i in range(1, sides - 1)]
    return v, np.concatenate([grid(n, sides, wrap=True), ends])[:, ::-1]


def cast(v, tri, origin, direction):
    """Where rays first meet a surface: points, normals that face the ray, and which of them met it."""
    origin = np.asarray(origin, float)
    d = np.asarray(direction, float)
    a, e1, e2 = v[tri[:, 0]], v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]]
    vn = normals(v, tri)
    points, facing, met = np.zeros_like(origin), np.zeros_like(origin), np.zeros(len(origin), bool)
    h = np.cross(d, e2)
    det = np.einsum("ij,ij->i", e1, h)
    for i, o in enumerate(origin):
        with np.errstate(divide="ignore", invalid="ignore"):
            s = o - a
            u = np.einsum("ij,ij->i", s, h) / det
            q = np.cross(s, e1)
            w = q @ d / det
            t = np.einsum("ij,ij->i", e2, q) / det
        ok = (np.abs(det) > 1e-14) & (u > -1e-6) & (w > -1e-6) & (u + w < 1 + 1e-6) & (t > 0)
        if ok.any():
            k = np.flatnonzero(ok)[np.argmin(t[ok])]
            n = vn[tri[k, 0]] * (1 - u[k] - w[k]) + vn[tri[k, 1]] * u[k] + vn[tri[k, 2]] * w[k]
            points[i], met[i] = o + d * t[k], True
            facing[i] = n / np.linalg.norm(n) * (1 if n @ d < 0 else -1)
    return points, facing, met


def strands(roots, out, length, width, fall, rows=3, seed=0):
    """Fringe: flat strips from `roots`, hanging the way `fall` points. Returns points, triangles and how far down each point is."""
    rng = np.random.default_rng(seed)
    n = len(roots)
    t = np.linspace(0.0, 1.0, rows)
    along = unit(np.gradient(roots, axis=0))
    length = np.broadcast_to(length, (n,)) * rng.uniform(0.93, 1.05, n)
    fall = np.broadcast_to(fall, (n, 3))
    V, T, S = [], [], []
    for i in range(n):
        centre = (fall[i] * t[:, None] + out[i] * (0.18 * np.sin(t * np.pi * 0.8))[:, None]) * length[i]
        half = width / 2.0 * np.where(t > 0.97, 0.55, 1.0)
        V.append(roots[i] + out[i] * 0.0015 + np.stack([centre + along[i] * half[:, None], centre - along[i] * half[:, None]], 1).reshape(-1, 3))
        T.append(grid(rows, 2) + i * rows * 2)
        S.append(np.repeat(t, 2) * rng.uniform(0.78, 1.0))
    return np.concatenate(V), np.concatenate(T), np.concatenate(S)
