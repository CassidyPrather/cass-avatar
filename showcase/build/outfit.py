"""Moonlight Rodeo: an embroidered stage costume in the way of the western tailors.

A midnight bolero with pointed yokes and fringe over a ruffled blouse, a bolo tie
whose clasp is a ringed planet, a champion's buckle, a full skirt with an
embroidered border over two petticoats, inlaid boots with spurs, and a hat far
too small to keep the sun off.
"""
import numpy as np

from cloth import (TAU, Body, Rings, cast, clip, edges_of, loops, relax, resample, soften, strands, tube)
from lib import Mesh, grid_tris, join, mix, normals, rgb, rounder, smooth, unit, weld_normals

NIGHT, NIGHT_DEEP = rgb("#26388a"), rgb("#1a2560")
CREAM, CREAM_SHADE = rgb("#fff2dc"), rgb("#f3d9bd")
CORAL, CORAL_DEEP = rgb("#f0604f"), rgb("#c93a40")
TEAL, GOLD, WHITE = rgb("#35bfb8"), rgb("#ffffff"), rgb("#ffffff")
LEAF = rgb("#2f9c86")

WAIST = 1.148
SKIRT_CHAINS, SKIRT_FOLDS, TILES = 12, 16, 4


def make(name, v, tri, material, col, w, uv=None, n=None, hang=None, outline=True):
    # every piece goes round something: turn it if it faces in
    t = v[tri]; fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); d = t.mean(1) - (v.min(0) + v.max(0)) / 2
    if (fn * d).sum() < -.3 * (np.linalg.norm(fn, axis=1) * np.linalg.norm(d, axis=1)).sum():
        tri = tri[:, ::-1]
        n = None if n is None else -n
    m = Mesh(name, v, tri, material, n=weld_normals(v, tri) if n is None else n, uv=uv, col=col, w=w)
    m.outline, m.hang = outline, hang
    return m


def suede(along, rows=10):
    """Fringe colours: every strand its own, darker at the root."""
    n = len(along) // rows; own = np.repeat(np.random.default_rng(n).uniform(0, 1, n), rows)
    return mix(rgb("#d98f4a"), mix(rgb("#ffcf8a"), rgb("#ffe6b8"), own), smooth(-.1, .35, along))


# --- small things --------------------------------------------------------
def plate(outline, thick, bevel=.25):
    """A flat shape with thickness and a bevelled edge, facing +z, about the origin."""
    p = np.asarray(outline, float); n = len(p)
    inner = p * (1 - bevel * .5)
    v = np.concatenate([np.c_[p, np.full(n, -thick)], np.c_[p, np.zeros(n)], np.c_[inner, np.full(n, thick * .6)], [[0, 0, thick * .8]], [[0, 0, -thick]]])
    tri = [t for k in range(2) for i in range(n) for j in ((i + 1) % n,) for t in ((k * n + i, k * n + j, (k + 1) * n + j), (k * n + i, (k + 1) * n + j, (k + 1) * n + i))]
    tri += [(2 * n + i, 2 * n + (i + 1) % n, 3 * n) for i in range(n)] + [((i + 1) % n, i, 3 * n + 1) for i in range(n)]
    return v, np.array(tri)


def star(points=5, waist=.45, r=1.0, turn=0.0):
    a = np.linspace(0, TAU, points * 2 + 1)[:-1] + np.pi / 2 + turn
    k = np.where(np.arange(points * 2) % 2 == 0, 1, waist) * r
    return np.stack([k * np.cos(a), k * np.sin(a)], 1)


def ellipse(rx, ry, n=32):
    a = np.linspace(0, TAU, n + 1)[:-1]
    return np.stack([rx * np.cos(a), ry * np.sin(a)], 1)


def frame(normal, up=(0, 0, 1)):
    """Columns x, y, z with z along normal and y as near `up` as it goes."""
    z = unit(np.asarray(normal, float)); x = unit(np.cross(up, z)); y = np.cross(z, x)
    return np.stack([x, y, z], 1)


def dome(rx, ry, h, rings=6, n=32):
    r = np.linspace(0, 1, rings + 1)[1:]
    a = np.linspace(0, TAU, n + 1)[:-1]
    v = [[0, 0, h]] + [(rx * s * np.cos(t), ry * s * np.sin(t), h * (1 - s ** 2.4)) for s in r for t in a]
    tri = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    for k in range(rings - 1):
        b = 1 + k * n
        tri += [t for i in range(n) for t in ((b + i, b + n + i, b + n + (i + 1) % n), (b + i, b + n + (i + 1) % n, b + (i + 1) % n))]
    return np.array(v), np.array(tri)


def ruffle(path, out, away, width, count, amp, closed=False, rows=5, per=8, phase=0.0, droop=0.0, swing=0.0):
    """A gathered strip: sewn along `path`, standing `width` off it towards `away`, waving along `out`."""
    n = count * per + (0 if closed else 1)
    p = resample(path, 1e-9 + np.linalg.norm(np.diff(np.concatenate([path, path[:1]]) if closed else path, axis=0), axis=1).sum() / (count * per), closed)[:n]
    n = len(p)
    src = np.linspace(0, len(path) - 1, n) if not closed else np.linspace(0, len(path), n + 1)[:-1]

    def pick(a):
        a = np.asarray(a, float)
        if a.ndim == 1:
            return np.tile(a, (n, 1))
        b = np.concatenate([a, a[:1]]) if closed else a
        i = np.minimum(src.astype(int), len(b) - 2); f = (src - i)[:, None]
        return unit(b[i] * (1 - f) + b[i + 1] * f)
    out, away = pick(out), pick(away)
    s = np.arange(n) / per
    wave = np.sin(TAU * s + phase) + .25 * np.sin(TAU * s * 2 + 1.1)
    t = unit(np.gradient(p, axis=0))
    r = np.linspace(0, 1, rows)
    k = r ** .75
    v = p[None] + away[None] * (width * r[:, None] * (1 + swing * np.sin(TAU * s + phase + .9)))[..., None] + out[None] * (amp * k[:, None] * (wave[None] + .4 * r[:, None]))[..., None] + t[None] * (amp * .45 * k[:, None] * np.cos(TAU * s * 2 + phase))[..., None]
    v = v + np.array([0, 0, -droop]) * (r ** 2)[:, None, None]
    v, tri = v.reshape(-1, 3), grid_tris(rows, n, wrap=closed)
    c = v[tri]; fn = np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0])
    if (fn * out[tri[:, 0] % n]).sum() < 0:             # its face is on the side it waves towards
        tri = tri[:, ::-1]
    return v, tri, np.repeat(r, n), np.tile(s, rows)


def edging(v, w, rows, closed=True, colour=CORAL):
    """A coral thread along the free edge of a ruffle."""
    k = len(v) // rows
    tv, tt, _ = tube(v[-k:], .0010, sides=4, closed=closed)
    return [make("Edging", tv, tt, "satin", colour, np.repeat(w[-k:], 4, 0), outline=False)]


def rose(size, petals=(3, 5, 6), seed=0):
    """A rose facing +z. Returns v, tri and how far out each vertex is (0 the heart, 1 the outer rim)."""
    rng = np.random.default_rng(seed)
    V, T, S = [], [], []
    at = 0
    for layer, count in enumerate(petals):
        f = layer / max(1, len(petals) - 1)
        for k in range(count):
            a0 = TAU * k / count + layer * .7 + rng.uniform(-.1, .1)
            span = (2.6, 1.75, 1.5)[layer]
            u, t = np.meshgrid(np.linspace(-1, 1, 7), np.linspace(0, 1, 5))
            a = a0 + u * span / 2 * (1 - .15 * t)
            open_ = .16 + .34 * f
            rad = .10 + .05 * f + (open_ * t + (.06 + .30 * f) * t ** 3) * (1 - .10 * u ** 2)
            h = (.10 - .05 * f) + (.62 - .30 * f) * np.sin(t * (1.45 + .75 * f)) * (1 - .22 * u ** 2 * t) + .03 * u * (1 - f)
            V.append(np.stack([rad * np.cos(a), rad * np.sin(a), h], -1).reshape(-1, 3) * size)
            T.append(grid_tris(5, 7) + at); at += 35
            S.append((f * .55 + .45 * t).reshape(-1))
    return np.concatenate(V), np.concatenate(T), np.concatenate(S)


def leaf(size):
    t, u = np.meshgrid(np.linspace(0, 1, 6), np.linspace(-1, 1, 3), indexing="ij")
    w = np.sin(np.pi * t ** .8) * .32 * (1 - .2 * t)
    return np.stack([u * w, t, .10 * np.abs(u) * w * 3 + .12 * np.sin(np.pi * t)], -1).reshape(-1, 3) * size, grid_tris(6, 3)


# --- the skirt -----------------------------------------------------------
class Skirt:
    """The bell every layer of the skirt hangs in, and the bones it swings on."""
    LEVELS = (0.0, .36, .70, 1.0)

    def __init__(self, rings):
        self.rings = rings

    def point(self, a, t, hem=.760, wide=1.0, folds=SKIRT_FOLDS, depth=.034, scallop=.014, inset=0.0, turn=0.0):
        a, t = np.broadcast_arrays(np.asarray(a, float), np.asarray(t, float))
        c0, r0 = self.rings.at(a, np.full(a.shape, WAIST))
        r0 = r0 + .010 - inset
        rh = 1 / np.sqrt((np.sin(a) / (.318 * wide)) ** 2 + (np.cos(a) / (.302 * wide)) ** 2)
        ch = np.array([0, -.012])
        lobe = 1 - np.abs(((a + turn) / TAU * folds) % 1 * 2 - 1) ** 2.2 * 1.45
        swell = 1 - (1 - t) ** 1.45
        r = r0 + (rh - r0) * swell + depth * (t ** .8) * lobe + .0035 * np.cos(a * folds * 5 + 1.5 * np.sin(a * 7)) * smooth(.0, .05, t) * smooth(.34, .08, t) * (folds == SKIRT_FOLDS)
        aa = a + .30 / folds * np.sin((a + turn) * folds) * smooth(0, 1, t)
        z = WAIST + (hem - WAIST) * (t ** 1.22) - scallop * t ** 6 * lobe
        c = c0 + (ch - c0) * swell[..., None]
        return np.stack([c[..., 0] + np.sin(aa) * r, c[..., 1] - np.cos(aa) * r, z], -1)

    def bones(self):
        out = []
        for k in range(SKIRT_CHAINS):
            a = TAU * k / SKIRT_CHAINS
            pts = [self.point(a, t, depth=0, scallop=0) for t in self.LEVELS]
            for j in range(3):
                out.append({"name": f"Hem{k:02d}_{j + 1}", "parent": "Hips" if j == 0 else f"Hem{k:02d}_{j}", "head": list(pts[j]), "tail": list(pts[j + 1])})
        return out

    def weights(self, a, t, index, n):
        a, t = np.asarray(a).reshape(-1) % TAU, np.asarray(t).reshape(-1)
        w = np.zeros((len(a), n))
        at = a / TAU * SKIRT_CHAINS
        k0 = at.astype(int) % SKIRT_CHAINS; f = at - at.astype(int); f = f * f * (3 - 2 * f)
        hold = 1 - smooth(.02, .20, t)
        w[:, index["Hips"]] = hold
        share = [np.ones(len(a)), smooth(.26, .52, t), smooth(.60, .86, t)]
        level = [share[0] - share[1], share[1] - share[2], share[2]]
        for j in range(3):
            for k, g in ((k0, 1 - f), ((k0 + 1) % SKIRT_CHAINS, f)):
                np.add.at(w, (np.arange(len(a)), [index[f"Hem{x:02d}_{j + 1}"] for x in k]), level[j] * g * (1 - hold))
        return w


def build_skirt(sk, index, nb):
    out = []
    cols, rows = SKIRT_FOLDS * 16, 24
    a = np.linspace(0, TAU, cols + 1); t = np.linspace(0, 1, rows) ** .9
    A, T = np.meshgrid(a, t)
    v = sk.point(A, T).reshape(-1, 3)
    uv = np.stack([A / TAU * TILES + .5, T], -1).reshape(-1, 2)
    w = sk.weights(A, T, index, nb)
    # the gathers at the waist and the hollow of every fold are in shade
    lobe = np.abs((A / TAU * SKIRT_FOLDS) % 1 * 2 - 1); pleat = .5 + .5 * np.cos(A * SKIRT_FOLDS * 5 + 1.5 * np.sin(A * 7))
    dim = 1 - .30 * smooth(.62, 1, lobe) * smooth(.02, .30, T) - .34 * pleat * smooth(.34, .02, T) * (.75 + .25 * np.sin(A * 11))
    col = np.clip(dim.reshape(-1, 1), 0, 1) ** np.array([1.15, 1.1, .75])
    out.append(make("Skirt", v, grid_tris(rows, cols + 1), "skirt", col, w, uv=uv))
    # piping along the hem
    p = sk.point(a[:-1], np.ones(cols)); nr = weld_normals(v, grid_tris(rows, cols + 1))[-(cols + 1):-1]
    tv, tt, _ = tube(p, .0034, closed=True, up=nr)
    out.append(make("HemPiping", tv, tt, "gold", GOLD, sk.weights(np.repeat(a[:-1], 6), np.ones(cols * 6), index, nb), outline=False))
    # petticoats: gathered tiers whose edges show under the hem
    for k, (hem, wide, count, depth, tone, edge) in enumerate(((.731, .985, 34, .019, CREAM, CORAL), (.703, .955, 40, .017, rgb("#ffd9d0"), CREAM))):
        cols2, rows2 = count * 6, 10
        a2 = np.linspace(0, TAU, cols2 + 1); t2 = np.linspace(.42, 1, rows2)
        A2, T2 = np.meshgrid(a2, t2)
        ramp = smooth(.42, 1, T2)
        v2 = sk.point(A2, T2, hem=hem, wide=wide, folds=count, depth=depth, scallop=.0035, inset=.004, turn=k * .1)
        # hung inside the folds of the skirt above
        body = sk.point(A2, T2, hem=hem, wide=wide * .955, depth=.020 * .8, scallop=0, inset=.018)
        v2 = body + (v2 - sk.point(A2, T2, hem=hem, wide=wide, depth=0, scallop=0, inset=.004)) * ramp[..., None]
        col = np.tile(tone, (rows2 * (cols2 + 1), 1))
        col = mix(col, tone * rgb("#e8b9b4"), (1 - smooth(.55, .98, T2)).reshape(-1) * .8)
        out.append(make(f"Petticoat{k}", v2.reshape(-1, 3), grid_tris(rows2, cols2 + 1), "cream", col, sk.weights(A2, T2, index, nb)))
        ev, et, _ = tube(v2[-1, :-1], .0026, closed=True, sides=5)
        out.append(make(f"PetticoatEdge{k}", ev, et, "satin", edge, sk.weights(np.repeat(a2[:-1], 5), np.ones(cols2 * 5), index, nb), outline=False))
    return out


# --- off the body --------------------------------------------------------
def shell(body, f, offset, times=14, keep=None):
    """A piece of cloth cut from the skin where f > 0, stood off it, with the body's detail ironed out."""
    tri = body.tri if keep is None else body.tri[keep[body.tri].all(1)]
    v, tri, n, w, off = clip(body.v, tri, f, body.n, body.w, np.broadcast_to(offset, (len(body.v),)).astype(float))
    base = v.copy()
    v = relax(v + unit(n) * off[:, None], tri, times)
    inside = np.einsum("ij,ij->i", v - base, unit(n))
    v += unit(n) * np.maximum(off * .75 - inside, 0)[:, None]
    v = relax(v, tri, 4)
    return v, tri, w


def piping(v, tri, w, radius, pick=None, material="gold", colour=GOLD, name="Piping", sides=6):
    out = []
    n = normals(v, tri)
    for run in loops(tri):
        if pick is not None and not pick(v[run]):
            continue
        closed = np.linalg.norm(v[run[0]] - v[run[-1]]) < .03
        order = np.concatenate([v[run], n[run], w[run]], 1)
        q = resample(order, .006, closed)
        p = soften(q[:, :3], 3, closed)
        tv, tt, _ = tube(p, radius, closed=closed, up=q[:, 3:6], sides=sides)
        out.append(make(name, tv, tt, material, colour, np.repeat(q[:, 6:], sides, 0), outline=False))
    return out


FRONT_YOKE = [(.150, 1.338), (.118, 1.318), (.092, 1.288), (.068, 1.318), (.030, 1.336)]
BACK_YOKE = [(.152, 1.330), (.112, 1.322), (.078, 1.292), (.042, 1.302), (0, 1.262)]


def jacket_front_edge(z):
    """How far from the middle the bolero's front stands open at a height."""
    return .040 + .018 * smooth(1.43, 1.30, z) + .070 * smooth(1.310, 1.223, z) ** 2


def build_jacket(body):
    out = []
    x, y, z = body.v.T
    ax = np.abs(x)
    front = y < -.018 - .02 * smooth(1.36, 1.44, z)
    neck = np.where(y < -.02, 1.462 - .0 * z, 1.452) - z
    neck = np.minimum(neck, np.hypot(x / .062, (y + .010) / .062) * .062 - .056 + np.maximum(0, 1.405 - z))
    hem = z - (1.226 + .012 * smooth(.02, .10, ax) * (y > -.03))
    f = np.minimum.reduce([hem, neck, .150 - ax])
    f = np.where(y < -.030, np.minimum(f, ax - jacket_front_edge(z)), f)
    flare = .0125 + .010 * smooth(1.30, 1.21, z)
    v, tri, w = shell(body, f, flare, times=18)
    uv_front = v[:, 1] < -.028 + .0 * v[:, 0]
    m = make("Jacket", v, tri, "jacket", WHITE, w)
    # Laid flat from the front and from the back, as it would be cut: the sheet's left half is the front, its right the back.
    side = v[tri].mean(1)[:, 1] < -.030
    v2, tri2, w2, n2 = v[tri].reshape(-1, 3), np.arange(len(tri) * 3).reshape(-1, 3), w[tri].reshape(-1, w.shape[1]), m.n[tri].reshape(-1, 3)
    s = np.repeat(side, 3)
    u = np.where(s, .25 + v2[:, 0] / .36 * .5, .75 - v2[:, 0] / .36 * .5)
    uv = np.stack([u, (1.47 - v2[:, 2]) / .36 * .5], 1)
    key = np.round(np.c_[v2 * 1e5, s]).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    m2 = make("Jacket", v2[first], inv.reshape(-1)[tri2], "jacket", WHITE, w2[first], uv=uv[first], n=n2[first])
    out.append(rounder(m2))
    out += piping(v, tri, w, .0036)
    jv, jt, jn = v, tri, m.n
    # yokes: a cord on the cloth, and fringe from under it
    for sign in (1, -1):
        for name, pts, d, lengthen in (("front", FRONT_YOKE, 1, .072), ("back", BACK_YOKE, -1, .092)):
            q = soften(resample(np.array(pts), .004), 2)
            o = np.c_[q[:, 0] * sign, np.full(len(q), -.4 if d == 1 else .4), q[:, 1]]
            P, N, H = cast(jv, jt, o, np.array([0, d, 0]))
            P, N = soften(P[H], 3), unit(soften(N[H], 3))
            wt = body.weights(P)
            tv, tt, _ = tube(P + N * .001, .0032, up=N)
            out.append(make("YokeCord", tv, tt, "gold", GOLD, np.repeat(wt, 6, 0), outline=False))
            r = resample(np.c_[P, N, wt], .0082)
            fv, ft, fh, fs = strands(r[:, :3], unit(r[:, 3:6]), lengthen, .0064, seed=len(out))
            out.append(make("Fringe", fv, ft, "fringe", suede(fs), np.repeat(r[:, 6:], 10, 0), hang=fh))
    return out, (jv, jt)


def arm_ring(x, a, r, squash=1.0):
    """Round the arm at x: a = 0 on top, + towards the back."""
    yc = .0085 + 0 * x
    zc = 1.4065 - .006 * smooth(.30, .15, x)
    return np.stack([x, yc + np.sin(a) * r, zc + np.cos(a) * r * squash], -1)


def build_sleeves(body):
    out = []
    only = body.arm > .02
    for sign in (1, -1):
        mirror = np.array([sign, 1, 1])
        # the bolero's sleeve: gathered into the shoulder, easy at the elbow, belled at the wrist
        x = np.array([.112, .126, .142, .160, .182, .206, .235, .27, .31, .35, .39, .43, .465, .490, .505])
        r = np.array([.036, .046, .056, .063, .064, .059, .052, .0475, .0455, .0460, .0490, .0545, .0620, .0705, .0770])
        fine = np.linspace(0, 1, 44)
        xs = np.interp(fine, np.linspace(0, 1, len(x)), x); rs = soften(np.interp(fine, np.linspace(0, 1, len(r)), r)[:, None], 6)[:, 0]
        cols = 60
        a = np.linspace(0, TAU, cols + 1)
        X, A = np.meshgrid(xs, a, indexing="ij"); R = np.repeat(rs[:, None], cols + 1, 1)
        gather = np.exp(-((X - .150) / .040) ** 2) * (.5 + .5 * np.cos(A))
        R = R + gather * .0060 * np.sin(A * 15)
        crumple = .0030 * np.sin(X * 95 + 2.2 * np.sin(A + .7)) * np.exp(-((X - .385) / .055) ** 2) * (.6 + .4 * np.cos(A - 2.6))
        R = R + crumple
        # the bell hangs lower at its underside
        X = X + .020 * smooth(.40, .505, X) * (np.cos(A) * -.5 + .5)
        p = arm_ring(X, A, R).reshape(-1, 3)
        uv = np.stack([A / TAU, .5 + (X - .112) / .42 * .5], -1).reshape(-1, 2)
        w = body.weights(p * mirror, only=only & (body.v[:, 0] * sign > 0), k=10, blur=4)
        tri = grid_tris(len(xs), cols + 1, flip=sign > 0)
        out.append(make("Sleeve", p * mirror, tri, "jacket", WHITE, w, uv=uv))
        for row, rad in ((len(xs) - 1, .0040),):
            ring = (p * mirror).reshape(len(xs), cols + 1, 3)[row, :-1]
            tv, tt, _ = tube(ring, rad, closed=True)
            out.append(make("SleevePiping", tv, tt, "gold", GOLD, np.repeat(w.reshape(len(xs), cols + 1, -1)[row, :-1], 6, 0), outline=False))
        # fringe down the back seam
        line = np.linspace(.175, .492, 40)
        rr = np.interp(line, xs, rs)
        root = arm_ring(line, np.full(len(line), 1.75), rr + .001) * mirror
        nrm = unit(np.stack([0 * line, np.full(len(line), np.sin(1.75)), np.full(len(line), np.cos(1.75))], 1))
        ln = .060 + .050 * smooth(.175, .492, line)
        fv, ft, fh, fs = strands(root, nrm, ln, .0064, seed=7 + sign)
        wr = body.weights(root, only=only & (body.v[:, 0] * sign > 0), k=10, blur=4)
        out.append(make("SleeveFringe", fv, ft, "fringe", suede(fs), np.repeat(wr, 10, 0), hang=fh))
        tv, tt, _ = tube(root + nrm * .001, .0030, up=nrm)
        out.append(make("SleeveCord", tv, tt, "gold", GOLD, np.repeat(wr, 6, 0), outline=False))
        # the blouse's sleeve, full above a tight cuff, and the cuff's frill
        x = np.array([.40, .45, .50, .54, .575, .602, .618, .626, .640])
        r = np.array([.036, .040, .047, .0535, .055, .047, .035, .0315, .0315])
        fine = np.linspace(0, 1, 26)
        xs = np.interp(fine, np.linspace(0, 1, len(x)), x); rs = soften(np.interp(fine, np.linspace(0, 1, len(r)), r)[:, None], 3)[:, 0]
        a = np.linspace(0, TAU, 97)
        X, A = np.meshgrid(xs, a, indexing="ij"); R = np.repeat(rs[:, None], 97, 1)
        R = R + .0032 * np.sin(A * 13 + 1.2 * np.sin(A * 2)) * smooth(.50, .60, X) * smooth(.632, .615, X)
        p = arm_ring(X, A, R).reshape(-1, 3)
        w = body.weights(p * mirror, only=only & (body.v[:, 0] * sign > 0), k=10, blur=3)
        # a loose sleeve does not turn with the hand
        h = body.index["Hand." + "LR"[sign < 0]]; lo = body.index["LowerArm." + "LR"[sign < 0]]
        w[:, lo] += w[:, h] * .8; w[:, h] *= .2
        shade = mix(CREAM, CREAM_SHADE, (smooth(.60, .622, X) * .8).reshape(-1))
        out.append(make("BlouseSleeve", p * mirror, grid_tris(len(xs), 97, flip=sign > 0), "cream", shade, w))
        a = np.linspace(0, TAU, 65)[:-1]
        ring = arm_ring(np.full(64, .638), a, np.full(64, .0315)) * mirror
        nr = np.stack([0 * a, np.sin(a), np.cos(a)], 1)
        fv, ft, fr, _ = ruffle(ring, nr, np.array([sign, 0, 0]) * 1.0 + 0 * nr + nr * .55, .034, 15, .0060, closed=True)
        wt = body.weights(fv, only=only & (body.v[:, 0] * sign > 0), k=6)
        wt[:, h] = .75; wt[:, :h] *= 0; wt[:, h + 1:] *= 0; wt[:, lo] = .25
        out.append(make("CuffFrill", fv, ft, "cream", mix(CREAM_SHADE, CREAM, smooth(0, .5, fr)), wt, outline=False))
        out += edging(fv, wt, 5)
        tv, tt, _ = tube(ring + nr * .0015, .0042, closed=True)
        out.append(make("CuffBand", tv, tt, "satin", CORAL, np.repeat(np.eye(body.w.shape[1])[[lo]] * .6 + np.eye(body.w.shape[1])[[h]] * .4, len(tv), 0), outline=False))
    return out


def build_blouse(body, rings):
    out = []
    x, y, z = body.v.T
    f = np.minimum.reduce([z - 1.06, 1.462 - z, .215 - np.abs(x)])
    v, tri, w = shell(body, f, .0050 + .004 * smooth(1.31, 1.235, z) * smooth(1.18, 1.215, z), times=16)
    col = np.tile(CREAM, (len(v), 1))
    out.append(rounder(make("Blouse", v, tri, "cream", col, w)))
    # a standing collar and its frill
    a = np.linspace(0, TAU, 65)[:-1]
    c = np.array([0, -.0085])
    base = np.stack([c[0] + np.sin(a) * .0400, c[1] - np.cos(a) * .0425, 1.446 - .012 * np.cos(a) * (np.cos(a) > 0) + .006 * (np.cos(a) < 0) * -np.cos(a)], 1)
    top = np.stack([c[0] + np.sin(a) * .0368, c[1] + .001 - np.cos(a) * .0385, 1.476 - .010 * np.cos(a) * (np.cos(a) > 0)], 1)
    band = np.concatenate([base, (base + top) / 2 + np.stack([np.sin(a), -np.cos(a), 0 * a], 1) * .001, top])
    neck = body.weights(band, only=(body.v[:, 2] > 1.38) & (np.abs(body.v[:, 0]) < .08))
    out.append(make("Collar", band, grid_tris(3, 64, wrap=True), "cream", CREAM, neck))
    nr = np.stack([np.sin(a), -np.cos(a), 0 * a], 1)
    fv, ft, fr, _ = ruffle(top, nr, nr * .75 + np.array([0, 0, .8]), .017, 17, .0045, closed=True)
    wc = body.weights(fv, only=(body.v[:, 2] > 1.42) & (np.abs(body.v[:, 0]) < .05))
    out.append(make("CollarFrill", fv, ft, "cream", mix(CREAM_SHADE, CREAM, smooth(0, .5, fr)), wc, outline=False))
    out += edging(fv, wc, 5)
    # frills down the front, two to a side, and snaps between them
    for sign in (1, -1):
        for x0, width, count in ((.010, .021, 9), (.026, .019, 9)):
            zz = np.linspace(1.425, 1.200, 40)
            o = np.c_[np.full(40, sign * x0), np.full(40, -.4), zz]
            P, N, H = cast(v, tri, o, np.array([0, 1, 0]))
            P, N = soften(P[H], 6), unit(soften(N[H], 6))
            fv, ft, fr, _ = ruffle(P + N * .001, N, unit(np.array([sign, 0, 0]) + N * .7), width, count, .0050, rows=4, phase=x0 * 90, swing=.20)
            wj = body.weights(fv, only=body.arm < .2)
            out.append(make("Jabot", fv, ft, "cream", mix(rgb("#dba994"), CREAM, smooth(0, .75, fr)), wj))
            out += edging(fv, wj, 4, closed=False)
    zz = np.linspace(1.395, 1.18, 7)
    P, N, H = cast(v, tri, np.c_[np.zeros(7), np.full(7, -.4), zz], np.array([0, 1, 0]))
    for p, n in zip(P, N):
        dv, dt = dome(.0042, .0042, .0026, 3, 12)
        q = dv @ frame(n).T + p + n * .001
        out.append(make("Snap", q, dt, "gem", TEAL, np.repeat(body.weights(p[None], only=body.arm < .2), len(q), 0), outline=False))
    return out, (v, tri)


def build_bolo(body, blouse):
    out = []
    bv, bt = blouse
    only = body.arm < .2

    def lay(points, lift):
        q = np.array(points, float)
        P, N, H = cast(bv, bt, np.c_[q[:, 0], np.full(len(q), -.4), q[:, 1]], np.array([0, 1, 0]))
        return P + N * lift, N
    for sign in (1, -1):
        t = np.linspace(0, 1, 26)
        # from the collar to the clasp, then hanging free to a tip
        up = np.c_[sign * (.034 * (1 - t) ** 1.3 + .003 * t), 1.430 - .068 * t]
        P, N = lay(up, .0095)
        tv, tt, along = tube(soften(P, 4), .0026, up=N, twist=22)
        out.append(make("BoloCord", tv, tt, "leather", mix(rgb("#3a2320"), rgb("#8d5a34"), np.tile([0, 1, 0, 1, 0, 1], len(P))), np.repeat(body.weights(P, only=only), 6, 0), outline=False))
        s = np.linspace(0, 1, 16)
        low = np.c_[sign * (.004 + .011 * s ** .8), 1.356 - (.120 if sign > 0 else .108) * s]
        P, N = lay(low, .0105)
        P = soften(P, 5)
        w = np.repeat(body.weights(P, only=only), 6, 0)
        tv, tt, along = tube(P, .0026, up=N, twist=14)
        out.append(make("BoloCord", tv, tt, "leather", mix(rgb("#3a2320"), rgb("#8d5a34"), np.tile([0, 1, 0, 1, 0, 1], len(P))), w, outline=False))
        e = P[-1]
        tip = np.stack([e + np.array([0, 0, -.026]) * k for k in np.linspace(-.15, 1, 7)])
        tv, tt, _ = tube(tip, np.array([.0030, .0044, .0046, .0042, .0036, .0028, .0010]), sides=8)
        out.append(make("BoloTip", tv, tt, "gold", GOLD, np.repeat(body.weights(e[None], only=only), len(tv), 0), outline=False))
    # The clasp: a planet with a ring round it and one star.
    P, N = lay([(0, 1.362)], .0160)
    M = frame(unit(N[0] * [0, 1, 1])); w1 = body.weights(P, only=only)

    def put(v, tri, material, col, at=(0, 0, 0), turn=None):
        q = v if turn is None else v @ turn.T
        out.append(make("Clasp", (q + np.array(at)) @ M.T + P[0], tri, material, col, np.repeat(w1, len(v), 0), outline=material != "gold"))
    dv, dt = dome(.0155, .0155, .0120, 6, 28)
    put(dv, dt, "gem", TEAL)
    a = np.linspace(0, TAU, 49)[:-1]
    ring = np.stack([.0265 * np.cos(a), .0085 * np.sin(a), .0075 - .0110 * np.sin(a)], 1)
    c, s = np.cos(.42), np.sin(.42)
    ring = ring @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]).T
    tv, tt, _ = tube(ring, .0023, closed=True, sides=8, up=np.tile([0, 0, 1.], (48, 1)), flat=.6)
    put(tv, tt, "gold", GOLD)
    tv, tt, _ = tube(np.stack([.0160 * np.cos(a), .0160 * np.sin(a), 0 * a], 1), .0021, closed=True, sides=8)
    put(tv, tt, "gold", GOLD)
    sv, st = plate(star(4, .34, .0085), .0016)
    put(sv, st, "gold", GOLD, at=(.0175, .0165, .0060))
    return out


def build_belt(body, rings):
    out = []
    rows, cols = 9, 96
    a = np.linspace(0, TAU, cols + 1); t = np.linspace(0, 1, rows)
    A, T = np.meshgrid(a, t)
    dip = .016 * np.exp(-(np.sin(A / 2) / .28) ** 2)      # it drops to a point under the buckle
    z = 1.180 - (.052 + dip) * T
    p = rings.point(A, z, .0125 + .003 * np.sin(np.pi * T) + .003 * T)
    w = body.weights(p.reshape(-1, 3), only=body.arm < .2, blur=3)
    uv = np.stack([A / TAU * 6, T], -1).reshape(-1, 2)
    out.append(make("Belt", p.reshape(-1, 3), grid_tris(rows, cols + 1), "belt", WHITE, w, uv=uv))
    for row in (0, rows - 1):
        tv, tt, _ = tube(p[row, :-1], .0032, closed=True)
        out.append(make("BeltPiping", tv, tt, "gold", GOLD, np.repeat(w.reshape(rows, cols + 1, -1)[row, :-1], 6, 0), outline=False))
    c = rings.point(np.array([0.]), np.array([1.156]), .030)[0]
    M = frame((0, -1, .42)); wb = np.repeat(body.weights(c[None], only=body.arm < .2), 1, 0)

    def put(v, tri, material, col, uv=None, at=(0, 0, 0), outline=False):
        out.append(make("Buckle", (v + np.array(at)) @ M.T + c, tri, material, col, np.repeat(wb, len(v), 0), uv=uv, outline=outline))
    dv, dt = dome(.0450, .0335, .0070, 8, 48)
    # curved to the waist behind it
    bend = lambda v: v - np.c_[0 * v[:, 0], 0 * v[:, 0], v[:, 0] ** 2 * 5.5]
    put(bend(dv), dt, "buckle", WHITE, uv=np.c_[.5 + dv[:, 0] / .094, .5 - dv[:, 1] / .070])
    aa = np.linspace(0, TAU, 85)[:-1]
    rope = np.stack([.0455 * np.cos(aa), .0340 * np.sin(aa), .0005 + 0 * aa], 1)
    k = np.arange(84)
    tv, tt, _ = tube(bend(rope), .0036 + .0010 * (k % 3 == 0), closed=True, sides=8, twist=30)
    put(tv, tt, "gold", GOLD)
    for i in range(12):
        t0 = TAU * i / 12 + .26
        g, gt = dome(.0026, .0026, .0022, 2, 8)
        put(bend(g + np.array([.0395 * np.cos(t0), .0285 * np.sin(t0), .0022])), gt, "gem", CORAL if i % 3 else TEAL)
    return out


def build_bow(body, rings, sk, index, nb):
    """A satin bow at the back of the belt, above the tail."""
    out = []
    c = rings.point(np.array([np.pi]), np.array([1.160]), .022)[0]
    wb = body.weights(c[None], only=body.arm < .2)
    for sign in (1, -1):
        s = np.linspace(0, 1, 26); u = np.linspace(-1, 1, 9)
        ang = s * TAU
        # a loop seen from behind: out along x and back, wide in the middle
        cx = sign * (.006 + .094 * (1 - np.cos(ang)) / 2)
        cy = .026 * np.sin(ang) * (1 - .3 * np.cos(ang)) + .012
        half = .009 + .040 * np.sin(ang / 2) ** .8
        S, U = np.meshgrid(np.arange(26), u, indexing="ij")
        fold = .0035 * np.cos(U * 7) * np.exp(-(np.minimum(s, 1 - s)[S] / .22) ** 2)
        v = np.stack([cx[S], cy[S] + fold, U * half[S] + .020 * (np.abs(cx[S]) / .10) ** 1.5 * .7], -1).reshape(-1, 3) + c
        col = mix(CORAL, CORAL_DEEP, (np.abs(np.cos(U * 7)) * np.exp(-(np.minimum(s, 1 - s)[S] / .16) ** 2) * .6).reshape(-1))
        out.append(make("Bow", v, grid_tris(26, 9), "satin", col, np.repeat(wb, len(v), 0)))
        # a tail down over the skirt
        a0 = np.pi + sign * np.linspace(.05, .40, 24)
        t = np.linspace(.0, .80, 24)
        U, Tt = np.meshgrid(np.linspace(-1, 1, 7), np.arange(24))
        wide = (.012 + .024 * smooth(0, .5, t))[Tt]
        notch = np.where(Tt == 23, (1 - np.abs(U)) * -.055, 0)
        ang = a0[Tt] + U * wide / (.10 + .24 * t[Tt])
        tt_ = np.clip(t[Tt] + notch, 0, 1)
        p = sk.point(ang, tt_, depth=.012)
        nout = np.stack([np.sin(ang), -np.cos(ang), .25 + 0 * ang], -1)
        p = p + unit(nout) * (.022 + .006 * np.sin(U * 3 + t[Tt] * 9))[..., None]
        out.append(make("BowTail", p.reshape(-1, 3), grid_tris(24, 7, flip=False), "satin", mix(CORAL, CORAL_DEEP, (smooth(.4, 0, t[Tt]) * .5).reshape(-1)), sk.weights(ang, tt_, index, nb)))
    a = np.linspace(0, TAU, 17)[:-1]; u = np.linspace(-1, 1, 7)
    U, A = np.meshgrid(u, a, indexing="ij")
    v = np.stack([np.sin(A) * .013 * (1 + .25 * U ** 2), .016 + np.cos(A) * .014, U * .017], -1).reshape(-1, 3) + c
    out.append(make("BowKnot", v, grid_tris(7, 16, wrap=True), "satin", mix(CORAL, CORAL_DEEP, (np.abs(U) * .4).reshape(-1)), np.repeat(wb, len(v), 0)))
    return out


def build_legs(body):
    out = []
    x, y, z = body.v.T
    # bloomers under it all
    f = np.minimum(z - (.775 + .0 * x), 1.10 - z)
    v, tri, w = shell(body, f, .010, times=12)
    out.append(make("Bloomers", v, tri, "cream", mix(CREAM, CREAM_SHADE, .35 + 0 * v[:, 0]), w))
    for sign in (1, -1):
        leg = (x * sign > .004) & (z < .85)
        f = np.minimum(np.minimum(z - .30, .655 - z), 1.0)
        v, tri, w = shell(body, f, .0028, times=6, keep=leg)
        # The knit's clock runs up the outside, at u = .5; the seam is inside. Triangles over the seam get their own corners.
        a = np.arctan2(-(v[:, 1] + .018), (v[:, 0] - .0815 * sign) * sign) / TAU + .5
        ta = a[tri]; ta = np.where((ta.max(1) - ta.min(1) > .5)[:, None] & (ta < .5), ta + 1, ta)
        key, first, inv = np.unique(np.c_[tri.reshape(-1), np.round(ta.reshape(-1) * 1e5)].astype(np.int64), axis=0, return_index=True, return_inverse=True)
        k = key[:, 0]
        out.append(rounder(make("Stocking", v[k], inv.reshape(-1, 3), "stocking", WHITE, w[k], uv=np.c_[ta.reshape(-1)[first], 1 - v[k, 2] / .36], n=weld_normals(v, tri)[k])))
        rim = [r for r in loops(tri) if v[r][:, 2].mean() > .6]
        ring = soften(resample(v[rim[0]], .005, True), 6, True)
        m = ring.mean(0)
        nr = unit((ring - m) * [1, 1, 0])
        only = leg & (z > .5)
        fv, ft, fr, _ = ruffle(ring + nr * .001, nr, nr * .45 + np.array([0, 0, 1.]), .021, 26, .0042, closed=True, rows=4)
        out.append(make("GarterFrill", fv, ft, "cream", mix(CREAM_SHADE, CREAM, smooth(0, .5, fr)), body.weights(fv, only=only)))
        for dz, rad, col, mat in ((-.004, .0050, CORAL, "satin"), (-.013, .0030, NIGHT, "satin")):
            tv, tt, _ = tube(ring + nr * .002 + [0, 0, dz], rad, closed=True)
            out.append(make("Garter", tv, tt, mat, col, body.weights(tv, only=only), outline=False))
        # a star on the outside of each leg
        k = np.argmax(nr @ unit(np.array([sign * .8, -.6, 0])))
        M = frame(nr[k]); at = ring[k] + nr[k] * .0065 + [0, 0, -.006]
        sv, st = plate(star(5, .46, .0150), .0026)
        out.append(make("GarterStar", sv @ M.T + at, st, "gold", GOLD, np.repeat(body.weights(at[None], only=only), len(sv), 0), outline=False))
    return out


# --- the boots -----------------------------------------------------------
# front edge, back edge (both as y, z in the boot's side view), half width: from the rim down and out to the toe
BOOT = np.array([
    (-.068, .412, .096, .412, .0670), (-.058, .385, .092, .386, .0640), (-.046, .345, .086, .348, .0590), (-.036, .295, .080, .300, .0530), (-.029, .245, .0755, .250, .0475),
    (-.0245, .200, .0725, .205, .0435), (-.0225, .168, .0725, .165, .0415), (-.026, .143, .0765, .122, .0405), (-.036, .121, .0815, .082, .0405), (-.052, .1015, .0790, .050, .0400),
    (-.073, .0845, .0420, .0395, .0395), (-.097, .0715, -.0200, .0240, .0410), (-.122, .0615, -.0660, .0140, .0440), (-.146, .0525, -.1060, .0115, .0435),
    (-.168, .0440, -.1420, .0115, .0385), (-.188, .0365, -.1720, .0125, .0300), (-.205, .0300, -.1960, .0145, .0200), (-.2165, .0245, -.2120, .0170, .0095), (-.2190, .0212, -.2185, .0204, .0010)])


def build_boots(body):
    out = []
    n, cols = 60, 48
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff((BOOT[:, :2] + BOOT[:, 2:4]) / 2, axis=0), axis=1))]; s /= s[-1]
    from scipy.interpolate import PchipInterpolator
    t = np.linspace(0, 1, n)
    sec = PchipInterpolator(s, BOOT)(t)
    a = np.linspace(0, TAU, cols + 1) - np.pi            # -pi and pi behind, 0 in front
    for sign in (1, -1):
        F, B, half = sec[:, 0:2], sec[:, 2:4], sec[:, 4]
        mid, ax = (F + B) / 2, (F - B) / 2
        ca, sa = np.cos(a), np.sin(a)
        square = 1 + .05 * np.sin(2 * a) ** 2
        flat = smooth(.60, .72, t)[:, None]               # the foot is flat underneath
        ca2 = ca[None] * (1 - flat) + np.where(ca < -.35, -1 + (ca + 1) * .15, ca)[None] * flat
        yz = mid[:, None] + ax[:, None] * (ca2 * square)[..., None]
        x = half[:, None] * sa[None] * square * (1 + .10 * flat * np.where(ca[None] < 0, 1, 0))
        # toes turn out a little and the foot is fuller on its outer side
        x = x + .010 * smooth(.62, .85, t)[:, None] * 1 - .004 * smooth(.88, 1, t)[:, None]
        # the rim: two deep dips, front and back, and a rise at each side
        rim = (.030 * np.abs(sa) ** 1.6 - .028 * np.abs(ca) ** 5)[None] * (1 - smooth(0, .16, t))[:, None]
        v = np.stack([(.0855 + x) * sign, yz[..., 0], yz[..., 1] + rim], -1)
        leg = (body.v[:, 0] * sign > .004) & (body.v[:, 2] < .58)
        w = body.weights(v.reshape(-1, 3), only=leg, k=12, blur=5)
        uv = np.stack(np.broadcast_arrays((a / TAU + .5)[None], t[:, None]), -1).reshape(-1, 2)
        if sign < 0:
            uv[:, 0] = uv[:, 0]
        out.append(make("Boot", v.reshape(-1, 3), grid_tris(n, cols + 1, flip=sign < 0), "boot", WHITE, w, uv=uv))
        tv, tt, _ = tube(v[0, :-1], .0036, closed=True)
        out.append(make("BootPiping", tv, tt, "gold", GOLD, np.repeat(w.reshape(n, cols + 1, -1)[0, :-1], 6, 0), outline=False))
        # pull straps
        for side in (1, -1):
            k = np.argmin(np.abs(a - side * np.pi / 2))
            p0 = v[3, k]; top = v[0, k] + [0, 0, .026]
            o = np.array([side * sign, 0, 0.])
            q = np.stack([p0 + o * .004, (p0 + top) / 2 + o * .006, top + o * .004, top - o * .004, v[0, k] - o * .004, v[2, k] - o * .005])
            q = soften(resample(q, .004), 5)
            nr = unit(np.cross(np.gradient(q, axis=0), [0, 1, 0]))
            strip = np.concatenate([q + [0, .0105, 0], q - [0, .0105, 0]])
            out.append(make("PullStrap", strip, grid_tris(2, len(q)), "leather", NIGHT_DEEP * 1.0, np.repeat(w.reshape(n, cols + 1, -1)[1, k][None], len(strip), 0)))
        foot = body.weights(np.array([[.085 * sign, -.02, .07]]), only=leg)[0]
        # the sole: the foot's outline seen from above, as a welt with thickness
        lo = np.flatnonzero(t > .605)
        yy, zz, hh = B[lo, 0], B[lo, 1], half[lo] * 1.10 + .003
        off = .010 * smooth(.62, .85, t[lo]) - .004 * smooth(.88, 1, t[lo])
        yy = np.r_[yy, F[-1, 0] - .004]; zz = np.r_[zz, .0165]; hh = np.r_[hh, .002]; off = np.r_[off, off[-1]]
        m = len(yy); rows = []
        for dz, k in ((.0045, 1.0), (-.0035, 1.0), (-.0085, .94)):
            rows += [np.c_[off + hh * k, yy, zz + dz], np.c_[off - hh * k, yy, zz + dz]]
        R = np.stack(rows)                                  # 6 x m x 3
        # cross-section order: top right, mid right, low right, low left, mid left, top left
        R = R[[0, 2, 4, 5, 3, 1]].transpose(1, 0, 2)
        sv = R.reshape(-1, 3) * [1, 1, 1] + [.0855, 0, 0]
        sv[:, 0] *= sign
        ws = body.weights(sv, only=leg, k=12, blur=5)
        col = np.tile(np.array([rgb("#d8a765"), rgb("#8a5530"), rgb("#4b2b1e"), rgb("#4b2b1e"), rgb("#8a5530"), rgb("#d8a765")]), (m, 1))
        out.append(make("Sole", sv, grid_tris(m, 6, wrap=True, flip=sign > 0), "leather", col, ws))
        # the heel: stacked, raked forward
        h = np.linspace(0, 1, 6); b = np.linspace(0, TAU, 25)
        H, Bb = np.meshgrid(h, b, indexing="ij")
        front_y, back_y = .030 + .004 * H, .0885 - .0140 * H
        yc, yr = (front_y + back_y) / 2, (back_y - front_y) / 2
        cb = np.cos(Bb); prof = np.where(cb < -.5, -.5 - (np.abs(cb) - .5) * .25, cb)
        top_z = .0435 + .010 * smooth(.02, .085, yc + yr * prof)
        hv = np.stack([(.0855 + (.0350 - .0045 * H) * np.sin(Bb)) * sign, yc + yr * prof * 1.0, top_z * (1 - H)], -1)
        stripes = mix(rgb("#5a3423"), rgb("#7d4c30"), (np.arange(6) % 2)[:, None].repeat(25, 1).reshape(-1) * 1.0)
        out.append(make("Heel", hv.reshape(-1, 3), grid_tris(6, 25, flip=sign < 0), "leather", stripes, np.repeat(foot[None], 150, 0)))
        cap = np.concatenate([hv[-1, :-1], [hv[-1, :-1].mean(0)]])
        out.append(make("HeelCap", cap, np.array([(i, (i + 1) % 24, 24) for i in range(24)]), "leather", rgb("#3a2219"), np.repeat(foot[None], 25, 0)))
        # gold at the toe and the spur
        i0 = int(.885 * n)
        tv = v[i0:].copy(); cen = tv.mean(1, keepdims=True); tv = cen + (tv - cen) * 1.055 + [0, -.0012, 0]
        out.append(make("ToeCap", tv.reshape(-1, 3), grid_tris(n - i0, cols + 1, flip=sign < 0), "gold", GOLD, w.reshape(n, cols + 1, -1)[i0:].reshape(-1, w.shape[1]), outline=False))
        k = int(.50 * n)
        ring = v[k, :-1]; cen = ring.mean(0); ring = soften(cen + (ring - cen) * 1.05, 2, True)
        tv, tt, _ = tube(ring, .0040, closed=True, up=unit(ring - cen), flat=.55, sides=8)
        out.append(make("SpurBand", tv, tt, "gold", GOLD, np.repeat(foot[None], len(tv), 0), outline=False))
        back = ring[np.argmax(ring[:, 1])]
        shank = np.stack([back + np.array([0, .030 * q, .006 * np.sin(q * np.pi) + .002 * q]) for q in np.linspace(0, 1, 8)])
        tv, tt, _ = tube(shank, np.linspace(.0045, .0028, 8), sides=8)
        out.append(make("Spur", tv, tt, "gold", GOLD, np.repeat(foot[None], len(tv), 0), outline=False))
        sv, st = plate(star(8, .50, .0165), .0017)
        out.append(make("Rowel", sv @ frame((sign, 0, 0)).T + shank[-1] + [0, .006, 0], st, "gold", GOLD, np.repeat(foot[None], len(sv), 0), outline=False))
    return out


# --- the hat -------------------------------------------------------------
HAT_AT, HAT_R = np.array([.052, -.088, 1.7300]), .0620


def build_hat(nb, head):
    out = []
    cols = 56
    a = np.linspace(0, TAU, cols + 1)
    prof = [(1.0, 0, 1), (.94, .004, 1), (.84, .004, 1), (.72, 0, 1), (.60, 0, 1), (.505, .02, 1), (.475, .08, 0), (.465, .20, 0), (.455, .36, 0), (.435, .50, 0), (.385, .60, 0), (.300, .625, 0), (.18, .60, 0), (.06, .57, 0), (.0, .565, 0)]
    V = []
    for r, h, brim in prof:
        x, y = r * np.sin(a), -r * np.cos(a) * 1.10
        if brim:
            k = smooth(.46, 1.0, r)
            curl = np.abs(np.sin(a)) ** 1.7
            z = h + k * (.46 * curl * r - .13 * np.abs(np.cos(a)) ** 2)
            x = x * (1 - .24 * k * curl)
        else:
            up = smooth(.05, .6, h)
            z = h + up * (.05 * np.cos(a) - .10 * np.exp(-(x / .15) ** 2) * smooth(.40, .62, h))
            pinch = np.exp(-((np.abs(x) - .20) / .13) ** 2) * smooth(.0, 1, np.cos(a)) * up
            y = y + .10 * pinch
            x = x * (1 - .16 * smooth(-.2, 1, np.cos(a)) * up)
        V.append(np.stack([x, y, np.broadcast_to(z, x.shape)], -1))
    V = np.stack(V) * HAT_R
    ty, tx = -.40, -.20                               # leaning out over her left ear, and a little forward
    Ry = np.array([[np.cos(ty), 0, -np.sin(ty)], [0, 1, 0], [np.sin(ty), 0, np.cos(ty)]])
    Rx = np.array([[1, 0, 0], [0, np.cos(tx), np.sin(tx)], [0, -np.sin(tx), np.cos(tx)]])
    M = Ry @ Rx
    put = lambda p: p @ M.T + HAT_AT
    w = lambda n: np.eye(nb)[[head]].repeat(n, 0)
    rows = len(prof)
    v = put(V.reshape(-1, 3))
    uv = np.stack(np.meshgrid(np.linspace(0, 1, rows), a / TAU, indexing="ij")[::-1], -1).reshape(-1, 2)
    out.append(rounder(make("Hat", v, grid_tris(rows, cols + 1), "felt", NIGHT, w(len(v)))))
    tv, tt, _ = tube(put(V[0, :-1]), .0021, closed=True)
    out.append(make("HatEdge", tv, tt, "gold", GOLD, w(len(tv)), outline=False))
    band = np.stack([V[6] * [1.05, 1.05, 1] + [0, 0, .0], V[7] * [1.05, 1.05, 1]])
    out.append(make("HatBand", put(band.reshape(-1, 3)), grid_tris(2, cols + 1, flip=True), "satin", CORAL, w(2 * (cols + 1)), outline=False))
    for ring in band:
        tv, tt, _ = tube(put(ring[:-1]), .0011, closed=True, sides=5)
        out.append(make("HatCord", tv, tt, "gold", GOLD, w(len(tv)), outline=False))
    # a star in front, roses and a feather at the side
    sv, st = plate(star(5, .46, .0110), .0018)
    out.append(make("HatStar", put(sv @ frame((0, -1, .12)).T + np.array([0, -.0345, .0110])), st, "gold", GOLD, w(len(sv)), outline=False))
    for k, (at, d, size, tone) in enumerate((((.034, -.012, .008), (.9, -.45, .45), .0300, CORAL), ((.031, .013, .010), (.8, .5, .5), .0235, rgb("#fff0dc")), ((.029, -.031, .007), (.6, -.8, .35), .0190, TEAL))):
        rv, rt, rs = rose(size, seed=k)
        deep = tone * .62 if k != 1 else rgb("#f0b795")
        out.append(make("Rose", put(rv @ frame(d).T + np.array(at)), rt, "petal", mix(deep, tone, smooth(.05, .85, rs)), w(len(rv))))
    for k, (at, d) in enumerate((((.036, -.024, .004), (.6, -.85, -.35)), ((.038, .004, .003), (1, .2, -.4)), ((.030, .026, .006), (.4, 1, -.1)))):
        lv, lt = leaf(.026)
        f = frame((.3, 0, 1), up=d)
        out.append(make("Leaf", put(lv @ f.T + np.array(at)), lt, "petal", LEAF, w(len(lv))))
    return out


def cotton_tail(at, r, weight):
    """A puff of tufts, each a curl lying on the last."""
    n = 150; i = np.arange(n) + .5
    z = 1 - 2 * i / n; a = np.pi * (1 + 5 ** .5) * i
    d = np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], 1)
    d = d[d[:, 1] > -.55]
    rng = np.random.default_rng(4); V, T, C = [], [], []
    t, u = np.meshgrid(np.linspace(0, 1, 7), np.linspace(-1, 1, 5), indexing="ij")
    for k, q in enumerate(d):
        fall = unit(np.array([0, .55, -1.]) - q * (np.array([0, .55, -1.]) @ q) + rng.normal(0, .22, 3)); side = np.cross(fall, q)
        size = r * rng.uniform(.62, .85)
        w = np.sin(np.pi * np.clip(t * .82 + .18, 0, 1)) ** .8 * .42 * (1 - .25 * t)
        lift = .16 * np.sin(np.pi * t) + .10 * t ** 2 - .22 * u ** 2 * w
        p = q * (r * .84) + ((t * .95 - .32)[..., None] * fall + (u * w)[..., None] * side + lift[..., None] * q) * size
        V.append(p.reshape(-1, 3)); T.append(grid_tris(7, 5) + 35 * k); C.append(t.reshape(-1))
    v, t = np.concatenate(V) * [1.08, .95, 1.0] + at, np.concatenate(C)
    away = unit(v - at)
    core, ct = dome(r * .95, r * .95, 0, 2, 8)
    return make("CottonTail", v, np.concatenate(T), "fluff", mix(rgb("#f2b070"), rgb("#fffaf0"), smooth(-.05, .6, t)), np.repeat(weight, len(v), 0), n=unit(away + .35 * weld_normals(v, np.concatenate(T)) * np.sign(np.einsum("ij,ij->i", weld_normals(v, np.concatenate(T)), away))[:, None]))


def build(data, bones):
    body = Body(data, bones)
    rings = Rings(body)
    sk = Skirt(rings)
    bones = bones + sk.bones()
    nb = len(bones)
    body.w = np.concatenate([body.w, np.zeros((len(body.w), nb - body.w.shape[1]))], 1)
    body.index = index = {b["name"]: i for i, b in enumerate(bones)}
    parts = build_skirt(sk, index, nb)
    jacket, _ = build_jacket(body)
    blouse, surface = build_blouse(body, rings)
    parts += jacket + blouse + build_sleeves(body) + build_bolo(body, surface) + build_belt(body, rings) + build_bow(body, rings, sk, index, nb)
    parts += build_legs(body) + build_boots(body) + build_hat(nb, index["Head"])
    # one mesh to a material, so that a phone has little to draw
    groups = {}
    for p in parts:
        groups.setdefault((p.material, p.outline), []).append(p)
    out = []
    for (material, outline), ms in groups.items():
        m = join("Outfit_" + material + ("" if outline else "_fine"), ms)
        m.outline = outline
        m.hang = None if all(p.hang is None for p in ms) else np.concatenate([p.hang if p.hang is not None else np.zeros((len(p.v), 4)) for p in ms])
        out.append(m)
    # skin that nothing can see
    x, y, z = body.v.T
    ax = np.abs(x)
    hide = ((z < 1.440) & (z > .70) & (ax < .62)) | (z < .60) | ((ax > .1) & (ax < .600) & (z > 1.2))
    # the tail comes through the placket at the back and sits on the skirt, under the bow
    sit = sk.point(np.array([np.pi]), np.array([.20]))[0] + [0, .034, 0]
    return out, bones, hide, sit
