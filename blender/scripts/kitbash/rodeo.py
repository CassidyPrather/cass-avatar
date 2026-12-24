"""The rodeo wardrobe: a stage costume in the way of the western tailors, embroidered with a night sky.

A midnight bolero with pointed yokes and fringe over a ruffled blouse, a bolo
tie whose clasp is a ringed planet, a champion's buckle, a full skirt with an
embroidered border over petticoats, inlaid boots with spurs, and a hat far too
small to keep the sun off. It was designed for a web page (the branch
`claude/inspiring-franklin-6g2v23`, December 2026), at 147,000 triangles; this is
the same pattern cut for the avatar at both of its levels.

It is put on a model the generator has built, in place of the western garments,
as casual.py's are, because Unity exchanges meshes by name:

    Outfit_Sweater   the bolero, its sleeves and their fringe
    Outfit_Shorts    the blouse, its frills, and the bolo tie
    Outfit_Skirt     the skirt, the petticoats, the bloomers and the bow
    Outfit_Vest      the belt and the buckle
    Outfit_Boots     the boots, the stockings and the garters
    Outfit_Hat       the hat

Only the hat comes off (`outfit.default.hat`; it rests on, uv-tiles.json,
`wardrobeRests`). The rest is on `always`, and the skin under it is not in this
model (`_bare`). The hat is pinned beside the left ear and presses nothing down,
so the hair's and the ears' shapes for a hat are made to do nothing.

Everything is cut from the body as it is (`Body`, sewing.py) and takes its
weights from the skin under it. The skirt goes with the legs by constraints and
not by physics (carried.py), as the prairie one does, on every platform.

What is embroidered has a picture (art/rodeo/, drawn by art/rodeo/draw.py), and
what is plain a strip of one (rodeo_trims.py). They share a sheet with the
hair. What is gold is the avatar's own polished brass, which only the avatar's
own material draws: it goes into the skin's object (`finish`).
"""

from collections import namedtuple

import bmesh
import bpy
import numpy as np

import cass_spec
import rodeo_trims

from . import bunny, carried, common, hat
from .sewing import (TAU, Body, Rings, cast, clip, grid, loops, monotone, normals, relax, resample, smooth, soften, strands, tube,
                     unit)

GARMENTS = ("Outfit_Sweater", "Outfit_Shorts", "Outfit_Skirt", "Outfit_Vest", "Outfit_Boots", "Outfit_Hat")
JACKET, BLOUSE, SKIRT, BELT, BOOTS, HAT = GARMENTS
GOLD = "Outfit_Gold"
HAT_TILE = "outfit.default.hat"
PICTURES = ("skirt", "jacket", "boot", "belt", "buckle", "stocking")
# Kept clear inside the edges of a picture, so that its neighbours on the sheet do not bleed in.
GUTTER = 0.003
# Edges sharper than this many degrees are shaded as edges on what is hard: metal, leather, stones.
SHARP = 42.0

WAIST = 1.148                       # where the skirt hangs from
FOLDS, REPEATS = 16, 4              # the skirt's folds, and how many times its picture goes round
# Skin between the first two heights is under the bloomers and the blouse, and below the third under the stockings and the boots.
BARE_FROM, BARE_TO, STOCKED = 0.800, 1.440, 0.640
# The boot from its rim down and out to the toe: its front edge and its back edge (y, z), and half its width.
BOOT = np.array((
    (-0.068, 0.412, 0.096, 0.412, 0.0670), (-0.058, 0.385, 0.092, 0.386, 0.0640), (-0.046, 0.345, 0.086, 0.348, 0.0590),
    (-0.036, 0.295, 0.080, 0.300, 0.0530), (-0.029, 0.245, 0.0755, 0.250, 0.0475), (-0.0245, 0.200, 0.0725, 0.205, 0.0435),
    (-0.0225, 0.168, 0.0725, 0.165, 0.0415), (-0.026, 0.143, 0.0765, 0.122, 0.0405), (-0.036, 0.121, 0.0815, 0.082, 0.0405),
    (-0.052, 0.1015, 0.0790, 0.050, 0.0400), (-0.073, 0.0845, 0.0420, 0.0395, 0.0395), (-0.097, 0.0715, -0.0200, 0.0240, 0.0410),
    (-0.122, 0.0615, -0.0660, 0.0140, 0.0440), (-0.146, 0.0525, -0.1060, 0.0115, 0.0435), (-0.168, 0.0440, -0.1420, 0.0115, 0.0385),
    (-0.188, 0.0365, -0.1720, 0.0125, 0.0300), (-0.205, 0.0300, -0.1960, 0.0145, 0.0200), (-0.2165, 0.0245, -0.2120, 0.0170, 0.0095),
    (-0.2190, 0.0212, -0.2185, 0.0204, 0.0010)))
LEG_AT = 0.0855                     # how far from the middle a boot stands
HAT_AT, HAT_RADIUS = np.array((0.052, -0.088, 1.7300)), 0.0620

# One piece as it is made: the object it ends in, what it is drawn with, the UV of every corner, its weights.
Piece = namedtuple("Piece", "garment tile look v tri uv w hard")


# --- shapes ------------------------------------------------------------------


def _plate(outline, thick, bevel=0.25):
    """A flat shape with a bevelled edge, facing +z, open behind."""
    p = np.asarray(outline, float)
    n = len(p)
    v = np.concatenate([np.c_[p, np.full(n, -thick)], np.c_[p * (1.0 - bevel * 0.5), np.full(n, thick * 0.6)], [[0.0, 0.0, thick * 0.8]]])
    rim = [t for i in range(n) for j in ((i + 1) % n,) for t in ((i, j, n + j), (i, n + j, n + i))]
    return v, np.array(rim + [(n + i, n + (i + 1) % n, 2 * n) for i in range(n)])


def _star(points, waist, r):
    a = np.linspace(0.0, TAU, points * 2 + 1)[:-1] + np.pi / 2.0
    k = np.where(np.arange(points * 2) % 2 == 0, 1.0, waist) * r
    return np.stack([k * np.cos(a), k * np.sin(a)], 1)


def _frame(normal, up=(0.0, 0.0, 1.0)):
    """Columns x, y, z, with z along `normal` and y as near `up` as it goes."""
    z = unit(np.asarray(normal, float))
    x = unit(np.cross(up, z))
    return np.stack([x, np.cross(z, x), z], 1)


def _dome(rx, ry, h, rings, n):
    a = np.linspace(0.0, TAU, n + 1)[:-1]
    v = [[0.0, 0.0, h]] + [(rx * s * np.cos(t), ry * s * np.sin(t), h * (1.0 - s ** 2.4)) for s in np.linspace(0.0, 1.0, rings + 1)[1:] for t in a]
    tri = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    for k in range(rings - 1):
        b = 1 + k * n
        tri += [t for i in range(n) for j in ((i + 1) % n,) for t in ((b + i, b + n + i, b + n + j), (b + i, b + n + j, b + j))]
    return np.array(v), np.array(tri)


def _ruffle(path, out, away, width, count, amp, per, rows, closed=False, phase=0.0, swing=0.0):
    """A gathered strip sewn along `path`, standing `width` off it towards `away` and waving along `out`.

    Returns its points, its triangles, and how far from the seam each point is.
    """
    total = np.linalg.norm(np.diff(np.concatenate([path, path[:1]]) if closed else path, axis=0), axis=1).sum()
    p = resample(np.c_[path, np.broadcast_to(out, path.shape), np.broadcast_to(away, path.shape)], total / (count * per), closed)
    n = len(p)
    p, out, away = p[:, :3], unit(p[:, 3:6]), unit(p[:, 6:9])
    s = np.arange(n) / per
    wave = np.sin(TAU * s + phase) + 0.25 * np.sin(TAU * s * 2 + 1.1)
    along = unit(np.gradient(p, axis=0))
    r = np.linspace(0.0, 1.0, rows)
    k = r ** 0.75
    v = (p[None] + away[None] * (width * r[:, None] * (1.0 + swing * np.sin(TAU * s + phase + 0.9)))[..., None]
         + out[None] * (amp * k[:, None] * (wave[None] + 0.4 * r[:, None]))[..., None]
         + along[None] * (amp * 0.45 * k[:, None] * np.cos(TAU * s * 2 + phase))[..., None]).reshape(-1, 3)
    tri = grid(rows, n, wrap=closed)
    c = v[tri]
    if (np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]) * out[tri[:, 0] % n]).sum() < 0:
        tri = tri[:, ::-1]                          # its face is on the side it waves towards
    return v, tri, np.repeat(r, n)


def _rose(size, petals, rows, cols, seed):
    """A rose facing +z: its points, its triangles, and how far out each point is, 0 the heart and 1 the rim."""
    rng = np.random.default_rng(seed)
    V, T, S = [], [], []
    for layer, count in enumerate(petals):
        f = layer / max(1, len(petals) - 1)
        for k in range(count):
            u, t = np.meshgrid(np.linspace(-1.0, 1.0, cols), np.linspace(0.0, 1.0, rows))
            a = TAU * k / count + layer * 0.7 + rng.uniform(-0.1, 0.1) + u * (2.6, 1.75, 1.5)[layer] / 2.0 * (1.0 - 0.15 * t)
            radius = 0.10 + 0.05 * f + ((0.16 + 0.34 * f) * t + (0.06 + 0.30 * f) * t ** 3) * (1.0 - 0.10 * u ** 2)
            h = (0.10 - 0.05 * f) + (0.62 - 0.30 * f) * np.sin(t * (1.45 + 0.75 * f)) * (1.0 - 0.22 * u ** 2 * t) + 0.03 * u * (1.0 - f)
            T.append(grid(rows, cols) + sum(len(v) for v in V))
            V.append(np.stack([radius * np.cos(a), radius * np.sin(a), h], -1).reshape(-1, 3) * size)
            S.append((f * 0.55 + 0.45 * t).reshape(-1))
    v = np.concatenate(V)
    # What is seen of a rose is the inside of its petals.
    return v, _facing(v, np.concatenate(T), np.tile([0.0, 0.0, 1.0], (len(v), 1))), np.concatenate(S)


def _leaf(size, rows):
    t, u = np.meshgrid(np.linspace(0.0, 1.0, rows), np.linspace(-1.0, 1.0, 3), indexing="ij")
    w = np.sin(np.pi * t ** 0.8) * 0.32 * (1.0 - 0.2 * t)
    return np.stack([u * w, t, 0.10 * np.abs(u) * w * 3.0 + 0.12 * np.sin(np.pi * t)], -1).reshape(-1, 3) * size, grid(rows, 3)


# --- the costume -------------------------------------------------------------


class Tailor:
    """The figure being dressed, the level it is dressed at, and the pieces made so far."""

    def __init__(self, ctx):
        skin, armature = ctx["skin"], ctx["armature"]
        mesh = skin.data
        mesh.calc_loop_triangles()
        self.full = ctx["level"] == "full"
        self.body = Body(common.coords(mesh), np.array([t.vertices[:] for t in mesh.loop_triangles]), common.weights_of(skin),
                         [bone.name for bone in armature.data.bones])
        self.rings = Rings(self.body)
        self.trunk = self.body.arm < 0.2
        self.pieces = []
        # A loose sleeve does not wind with the arm inside it (casual.LOOSE has why).
        self.twists = {entry["name"]: entry["parent"] for entry in cass_spec.load_skeleton()["extra"] if "twist" in entry}

    def at(self, full, lite):
        return full if self.full else lite

    def add(self, garment, look, v, tri, w, uv=None, along=1.0, tile="always", hard=False, wrap=False, round_it=True):
        """Keeps a piece. `look` is a picture (`uv`, a point of it for each vertex), a ramp (`along` it) or gold."""
        v, tri, w = np.asarray(v, float), np.asarray(tri, int), np.array(w, float)
        if round_it:
            # Every piece goes round something: it is turned if it faces in.
            t = v[tri]
            face, out = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), t.mean(1) - (v.min(0) + v.max(0)) / 2.0
            if (face * out).sum() < -0.3 * (np.linalg.norm(face, axis=1) * np.linalg.norm(out, axis=1)).sum():
                tri = tri[:, ::-1]
        for helper, bone in self.twists.items():
            if garment in (JACKET, BLOUSE, GOLD):
                w[:, self.body.index[bone]] += w[:, self.body.index[helper]]
                w[:, self.body.index[helper]] = 0.0
        corners = None
        if look in rodeo_trims.RAMPS:
            along = np.clip(np.broadcast_to(np.asarray(along, float), (len(v),)), 0.0, 1.0)
            corners = np.stack(np.broadcast_arrays(*rodeo_trims.place(look, along[tri])), -1)
        elif look in PICTURES:
            corners = np.asarray(uv, float)[tri]
            if wrap:
                corners[..., 0] -= np.floor(corners[..., 0].mean(1, keepdims=True))
            corners = GUTTER + (1.0 - 2.0 * GUTTER) * np.clip(corners, 0.0, 1.0)
        elif look != "gold":
            raise RuntimeError(f"rodeo: nothing on the sheet is called {look}")
        self.pieces.append(Piece(GOLD if look == "gold" else garment, tile, look, v, tri, corners, w, hard or look == "gold"))
        return tri

    def cord(self, garment, look, path, radius, w, closed=False, up=None, sides=None, **more):
        """A cord with the weights `w` gives for each point of its path."""
        sides = sides or self.at(4, 3)
        v, tri = tube(path, radius, closed=closed, up=up, sides=sides, flat=more.pop("flat", 1.0), twist=more.pop("twist", 0.0))
        self.add(garment, look, v, tri, np.repeat(w, sides, 0), **more)

    def shell(self, f, offset, times, keep=None):
        """Cloth cut from the skin where f > 0 and stood off it, with the body's detail ironed out."""
        body = self.body
        tri = body.tri if keep is None else body.tri[keep[body.tri].all(1)]
        v, tri, n, w, off = clip(body.v, tri, f, body.n, body.w, np.broadcast_to(offset, (len(body.v),)).astype(float))
        times = self.at(times, max(2, times // 5))
        base, n = v.copy(), unit(n)
        v = relax(v + n * off[:, None], tri, times)
        v += n * np.maximum(off * 0.75 - np.einsum("ij,ij->i", v - base, n), 0.0)[:, None]
        return relax(v, tri, self.at(4, 1)), tri, w

    def edge(self, garment, v, tri, w, radius):
        """Gold along the open edges of a piece of cloth."""
        n = normals(v, tri)
        for run in loops(tri):
            closed = np.linalg.norm(v[run[0]] - v[run[-1]]) < 0.03
            q = resample(np.concatenate([v[run], n[run], w[run]], 1), self.at(0.012, 0.065), closed)
            self.cord(garment, "gold", soften(q[:, :3], self.at(3, 1), closed), radius, q[:, 6:], closed=closed, up=q[:, 3:6])

    def edging(self, garment, v, w, n, away, closed):
        """A line of coral along the free edge of a ruffle."""
        if not self.full:
            return
        last, inner = v[-n:], v[-2 * n:-n]
        out = unit(last - inner)
        strip = np.concatenate([last - out * 0.0004 + away * 0.0004, last + out * 0.0022 + away * 0.0004])
        self.add(garment, "coral", strip, _facing(strip, grid(2, n, wrap=closed), np.tile(away, (2, 1))), np.tile(w[-n:], (2, 1)), round_it=False)


class Skirt:
    """The bell every layer of the skirt hangs in."""

    def __init__(self, rings):
        self.rings = rings

    def point(self, a, t, hem=0.760, wide=1.0, folds=FOLDS, depth=0.034, scallop=0.014, inset=0.0, turn=0.0):
        """The point at a bearing, and a share of the way down to the hem."""
        a, t = np.broadcast_arrays(np.asarray(a, float), np.asarray(t, float))
        c0, r0 = self.rings.at(a, np.full(a.shape, WAIST))
        r0 = r0 + 0.010 - inset
        reach = 1.0 / np.sqrt((np.sin(a) / (0.318 * wide)) ** 2 + (np.cos(a) / (0.302 * wide)) ** 2)
        lobe = 1.0 - np.abs(((a + turn) / TAU * folds) % 1 * 2 - 1) ** 2.2 * 1.45
        swell = 1.0 - (1.0 - t) ** 1.45
        r = r0 + (reach - r0) * swell + depth * t ** 0.8 * lobe
        bearing = a + 0.30 / folds * np.sin((a + turn) * folds) * smooth(0.0, 1.0, t)
        c = c0 + (np.array((0.0, -0.012)) - c0) * swell[..., None]
        return np.stack([c[..., 0] + np.sin(bearing) * r, c[..., 1] - np.cos(bearing) * r,
                         WAIST + (hem - WAIST) * t ** 1.22 - scallop * t ** 6 * lobe], -1)


def _skirt(tailor):
    body, skirt, at = tailor.body, tailor.skirt, tailor.at

    def hung(v):
        return body.table(carried.skirt_weights(v), len(v))

    cols, rows = at(FOLDS * 8, FOLDS * 3), at(16, 5)
    A, T = np.meshgrid(np.linspace(0.0, TAU, cols + 1), np.linspace(0.0, 1.0, rows) ** 0.9)
    v = skirt.point(A, T).reshape(-1, 3)
    tailor.add(SKIRT, "skirt", v, grid(rows, cols + 1), hung(v), uv=np.stack([A / TAU * REPEATS + 0.5, 1.0 - T], -1).reshape(-1, 2), wrap=True)
    hem = v[-(cols + 1):-1]
    if tailor.full:
        tailor.cord(SKIRT, "gold", hem, 0.0032, hung(hem), closed=True, sides=3)
    # The petticoats: gathered tiers whose edges show under the hem.
    tiers = ((0.731, 0.985, 34, 0.019, "petticoat"), (0.703, 0.955, 40, 0.017, "blush"))
    for k, (low, wide, count, depth, look) in enumerate(tiers if tailor.full else tiers[:1]):
        cols, rows = at(count * 4, 24), at(5, 2)
        A, T = np.meshgrid(np.linspace(0.0, TAU, cols + 1), np.linspace(at(0.42, 0.70), 1.0, rows))
        # They hang inside the folds of the skirt above, and gather towards their own hem.
        frill = skirt.point(A, T, hem=low, wide=wide, folds=count if tailor.full else FOLDS, depth=depth, scallop=0.0035, inset=0.004, turn=k * 0.1)
        frill = frill - skirt.point(A, T, hem=low, wide=wide, depth=0.0, scallop=0.0, inset=0.004)
        v = skirt.point(A, T, hem=low, wide=wide * at(0.955, 0.895), depth=0.016, scallop=0.0, inset=0.018) + frill * smooth(0.42, 1.0, T)[..., None]
        v = v.reshape(-1, 3)
        tailor.add(SKIRT, look, v, grid(rows, cols + 1), hung(v), along=smooth(0.45, 0.98, T).reshape(-1))
        out = np.stack([np.sin(A[0]), -np.cos(A[0]), 0.0 * A[0]], 1)
        tailor.edging(SKIRT, v, hung(v), cols + 1, out, closed=False)
    if not tailor.full:
        # The phone's materials are not drawn from behind: the inside of the skirt is a surface of its own.
        A, T = np.meshgrid(np.linspace(0.0, TAU, 17), np.array((0.10, 0.97)))
        v = skirt.point(A, T, depth=0.0, scallop=0.0, inset=0.016, wide=0.93).reshape(-1, 3)
        tri = grid(2, 17)
        c = v[tri]
        if (np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]) * (c.mean(1) * (1.0, 1.0, 0.0))).sum() > 0:
            tri = tri[:, ::-1]
        tailor.add(SKIRT, "petticoat", v, tri, hung(v), along=0.0, round_it=False)
    # Bloomers under it all, which is what a high kick shows.
    z = body.v[:, 2]
    v, tri, w = tailor.shell(np.minimum(z - 0.775, 1.10 - z), 0.010, 12)
    tailor.add(SKIRT, "cream", v, tri, w, along=0.65)


def _bow(tailor):
    """A satin bow at the back of the belt, and its two ends down over the skirt, one to each side of the tail."""
    body, skirt, at = tailor.body, tailor.skirt, tailor.at
    c = tailor.rings.point(np.array([np.pi]), np.array([1.160]), 0.022)[0]
    hold = body.weights(c[None], only=tailor.trunk)
    n, m = at(20, 9), at(7, 3)
    for sign in (1.0, -1.0):
        s, u = np.linspace(0.0, 1.0, n), np.linspace(-1.0, 1.0, m)
        angle = s * TAU
        cx = sign * (0.006 + 0.094 * (1.0 - np.cos(angle)) / 2.0)
        cy = 0.026 * np.sin(angle) * (1.0 - 0.3 * np.cos(angle)) + 0.012
        half = 0.009 + 0.040 * np.abs(np.sin(angle / 2.0)) ** 0.8
        S, U = np.meshgrid(np.arange(n), u, indexing="ij")
        near = np.minimum(s, 1.0 - s)[S]
        v = np.stack([cx[S], cy[S] + 0.0035 * np.cos(U * 7) * np.exp(-(near / 0.22) ** 2),
                      U * half[S] + 0.014 * (np.abs(cx[S]) / 0.10) ** 1.5], -1).reshape(-1, 3) + c
        tailor.add(SKIRT, "coral", v, grid(n, m), np.repeat(hold, len(v), 0),
                   along=(1.0 - np.abs(np.cos(U * 7)) * np.exp(-(near / 0.16) ** 2) * 0.6).reshape(-1))
        n2, m2 = at(16, 6), at(5, 2)
        t, bearing = np.linspace(0.0, 0.80, n2), np.pi + sign * np.linspace(0.05, 0.40, n2)
        U, R = np.meshgrid(np.linspace(-1.0, 1.0, m2), np.arange(n2))
        a = bearing[R] + U * (0.012 + 0.024 * smooth(0.0, 0.5, t))[R] / (0.10 + 0.24 * t[R])
        down = np.clip(t[R] + np.where(R == n2 - 1, (1.0 - np.abs(U)) * -0.055, 0.0), 0.0, 1.0)
        out = unit(np.stack([np.sin(a), -np.cos(a), 0.25 + 0.0 * a], -1))
        v = (skirt.point(a, down, depth=0.012) + out * (0.022 + 0.006 * np.sin(U * 3 + t[R] * 9))[..., None]).reshape(-1, 3)
        tri = grid(n2, m2)
        f = v[tri]
        if (np.cross(f[:, 1] - f[:, 0], f[:, 2] - f[:, 0]) * out.reshape(-1, 3)[tri[:, 0]]).sum() < 0:
            tri = tri[:, ::-1]
        tailor.add(SKIRT, "coral", v, tri, body.table(carried.skirt_weights(v), len(v)), along=1.0 - 0.5 * smooth(0.4, 0.0, t)[R].reshape(-1), round_it=False)
    n, m = at(5, 3), at(12, 6)
    U, A = np.meshgrid(np.linspace(-1.0, 1.0, n), np.linspace(0.0, TAU, m + 1)[:-1], indexing="ij")
    v = np.stack([np.sin(A) * 0.013 * (1.0 + 0.25 * U ** 2), 0.016 + np.cos(A) * 0.014, U * 0.017], -1).reshape(-1, 3) + c
    tailor.add(SKIRT, "coral", v, grid(n, m, wrap=True), np.repeat(hold, len(v), 0), along=(1.0 - np.abs(U) * 0.4).reshape(-1))


def _jacket(tailor):
    body, at = tailor.body, tailor.at
    x, y, z = body.v.T
    ax = np.abs(x)
    neck = np.where(y < -0.02, 1.462, 1.452) - z
    neck = np.minimum(neck, np.hypot(x, y + 0.010) - 0.056 + np.maximum(0.0, 1.405 - z))
    f = np.minimum.reduce([z - (1.226 + 0.012 * smooth(0.02, 0.10, ax) * (y > -0.03)), neck, 0.150 - ax])
    # It stands open in front, wider towards the bottom.
    opening = 0.040 + 0.018 * smooth(1.43, 1.30, z) + 0.070 * smooth(1.310, 1.223, z) ** 2
    f = np.where(y < -0.030, np.minimum(f, ax - opening), f)
    v, tri, w = tailor.shell(f, 0.0125 + 0.010 * smooth(1.30, 1.21, z), 18)
    # Laid flat from the front and from the back, as it would be cut: the picture's left half is the front.
    front = np.repeat(v[tri].mean(1)[:, 1] < -0.030, 3)
    split = v[tri].reshape(-1, 3)
    u = np.where(front, 0.25, 0.75) + np.where(front, 1.0, -1.0) * split[:, 0] / 0.36 * 0.5
    uv = np.stack([u, 1.0 - (1.47 - split[:, 2]) / 0.36 * 0.5], 1)
    tailor.add(JACKET, "jacket", split, np.arange(len(split)).reshape(-1, 3), w[tri].reshape(-1, w.shape[1]), uv=uv)
    tailor.edge(JACKET, v, tri, w, 0.0036)
    # The yokes: a cord on the cloth, and fringe from under it.
    for sign in (1.0, -1.0):
        for points, d, length in ((rodeo_trims.FRONT_YOKE, 1.0, 0.072), (rodeo_trims.BACK_YOKE, -1.0, 0.092)):
            q = soften(_along(points, 0.008), 1)
            hit, n, met = cast(v, tri, np.c_[q[:, 0] * sign, np.full(len(q), -0.4 * d), q[:, 1]], (0.0, d, 0.0))
            hit, n = soften(hit[met], 2), unit(soften(n[met], 2))
            hold = body.weights(hit)
            if tailor.full:
                tailor.cord(JACKET, "gold", hit + n * 0.001, 0.0032, hold, up=n)
            r = resample(np.c_[hit, n, hold], at(0.0082, 0.026))
            n = unit(r[:, 3:6])
            fv, ft, down = strands(r[:, :3], n, length, at(0.0064, 0.022), (0.0, 0.0, -1.0), rows=at(3, 2), seed=int(points[0][0] * 1000) + int(sign > 0))
            per = len(fv) // len(r)
            tailor.add(JACKET, "suede", fv, _facing(fv, ft, np.repeat(n, per, 0)), np.repeat(r[:, 6:], per, 0), along=smooth(-0.1, 0.45, down), round_it=False)


def _along(points, step):
    """The flat line through `points`, evenly."""
    p = np.array(points)
    q = resample(np.c_[p, np.zeros(len(p))], step)
    return q[:, :2]


def _solid(v, tri):
    """The triangles of a closed shape, all turned to face out of it: `tri` is first turned one way throughout."""
    work = bmesh.new()
    points = [work.verts.new(p) for p in v]
    faces = [work.faces.new([points[i] for i in t]) for t in tri]
    bmesh.ops.recalc_face_normals(work, faces=faces)
    work.verts.index_update()
    tri = np.array([[vertex.index for vertex in face.verts] for face in faces])
    work.free()
    c = v[tri] - v.mean(0)
    return tri[:, ::-1] if np.einsum("ij,ij->", c[:, 0], np.cross(c[:, 1], c[:, 2])) < 0 else tri


def _facing(v, tri, out):
    """The triangles, each turned to face the way `out` points at its first corner."""
    c = v[tri]
    back = np.einsum("ij,ij->i", np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]), out[tri[:, 0]]) < 0
    tri = tri.copy()
    tri[back] = tri[back][:, ::-1]
    return tri


def _arm_ring(x, a, r):
    """Round the arm at x, as it is held straight out: a is 0 on top, and more towards the back."""
    return np.stack([x, 0.0085 + np.sin(a) * r, 1.4065 - 0.006 * smooth(0.30, 0.15, x) + np.cos(a) * r], -1)


def _sleeves(tailor):
    body, at = tailor.body, tailor.at

    def drawn(x, r, count, times):
        fine, given = np.linspace(0.0, 1.0, count), np.linspace(0.0, 1.0, len(x))
        return np.interp(fine, given, x), soften(np.interp(fine, given, r)[:, None], times)[:, 0]

    for sign in (1.0, -1.0):
        mirror = np.array([sign, 1.0, 1.0])
        side = "L" if sign > 0 else "R"
        only = (body.arm > 0.02) & (body.v[:, 0] * sign > 0)

        def hold(p, k=10, blur=4.0):
            return body.weights(p, only=only, k=k, blur=blur)

        # The bolero's sleeve: gathered into the shoulder, easy at the elbow, belled at the wrist.
        x = (0.112, 0.126, 0.142, 0.160, 0.182, 0.206, 0.235, 0.27, 0.31, 0.35, 0.39, 0.43, 0.465, 0.490, 0.505)
        r = (0.036, 0.046, 0.056, 0.063, 0.064, 0.059, 0.052, 0.0475, 0.0455, 0.0460, 0.0490, 0.0545, 0.0620, 0.0705, 0.0770)
        cols = at(32, 9)
        xs, rs = drawn(x, r, at(26, 6), at(2, 0))
        X, A = np.meshgrid(xs, np.linspace(0.0, TAU, cols + 1), indexing="ij")
        R = np.repeat(rs[:, None], cols + 1, 1)
        if tailor.full:
            R = R + np.exp(-((X - 0.150) / 0.040) ** 2) * (0.5 + 0.5 * np.cos(A)) * 0.0050 * np.sin(A * 8)
            R = R + 0.0030 * np.sin(X * 95 + 2.2 * np.sin(A + 0.7)) * np.exp(-((X - 0.385) / 0.055) ** 2) * (0.6 + 0.4 * np.cos(A - 2.6))
        X = X + 0.020 * smooth(0.40, 0.505, X) * (0.5 - 0.5 * np.cos(A))      # the bell hangs lower at its underside
        p = _arm_ring(X, A, R).reshape(-1, 3) * mirror
        w = hold(p)
        tailor.add(JACKET, "jacket", p, grid(len(xs), cols + 1), w, uv=np.stack([A / TAU, 0.5 - (X - 0.112) / 0.42 * 0.5], -1).reshape(-1, 2))
        ring = p.reshape(len(xs), cols + 1, 3)[-1, :-1]
        if tailor.full:
            tailor.cord(JACKET, "gold", ring, 0.0040, w.reshape(len(xs), cols + 1, -1)[-1, :-1], closed=True)
        # Fringe down the back seam. It is one with the sleeve, so it is given a fall that does for an arm held out and one that hangs:
        # back, a little down, and a little towards the hand.
        line = np.linspace(0.175, 0.492, at(36, 12))
        root = _arm_ring(line, np.full(len(line), 1.75), np.interp(line, xs, rs) + 0.001) * mirror
        out = np.tile([0.0, np.sin(1.75), np.cos(1.75)], (len(line), 1))
        fv, ft, down = strands(root, out, 0.055 + 0.040 * smooth(0.175, 0.492, line), at(0.0070, 0.026), unit(np.array([0.45 * sign, 0.62, -0.64])),
                               rows=at(3, 2), seed=7 + int(sign))
        per = len(fv) // len(line)
        hung = hold(root)
        tailor.add(JACKET, "suede", fv, _facing(fv, ft, np.tile([0.0, 0.6, 0.8], (len(fv), 1))), np.repeat(hung, per, 0), along=smooth(-0.1, 0.45, down), round_it=False)
        if tailor.full:
            tailor.cord(JACKET, "gold", root + out * 0.001, 0.0030, hung, up=out)

        # The blouse's sleeve, full above a tight cuff, and the cuff's frill.
        x = (0.40, 0.45, 0.50, 0.54, 0.575, 0.602, 0.618, 0.626, 0.640)
        r = (0.036, 0.040, 0.047, 0.0535, 0.055, 0.047, 0.035, 0.0315, 0.0315)
        cols = at(39, 8)
        xs, rs = drawn(x, r, at(14, 4), at(1, 0))
        X, A = np.meshgrid(xs, np.linspace(0.0, TAU, cols + 1), indexing="ij")
        R = np.repeat(rs[:, None], cols + 1, 1)
        if tailor.full:
            R = R + 0.0028 * np.sin(A * 13) * smooth(0.50, 0.60, X) * smooth(0.632, 0.615, X)
        p = _arm_ring(X, A, R).reshape(-1, 3) * mirror
        w = hold(p, blur=3.0)
        hand, arm = body.index[f"Hand.{side}"], body.index[f"LowerArm.{side}"]
        w[:, arm] += w[:, hand] * 0.8          # a loose sleeve does not turn with the hand
        w[:, hand] *= 0.2
        tailor.add(BLOUSE, "cream", p, grid(len(xs), cols + 1), w, along=1.0 - 0.8 * smooth(0.60, 0.622, X).reshape(-1))
        a = np.linspace(0.0, TAU, at(32, 8) + 1)[:-1]
        out = np.stack([0.0 * a, np.sin(a), np.cos(a)], 1)
        ring = _arm_ring(np.full(len(a), 0.638), a, np.full(len(a), 0.0315)) * mirror
        frill, ft, far = _ruffle(ring, out, unit(np.array([sign, 0.0, 0.0]) + out * 0.55), 0.034, at(13, 4), at(0.0060, 0.004), at(5, 2), at(3, 2), closed=True)
        cuff = {f"Hand.{side}": 0.75, f"LowerArm.{side}": 0.25}
        tailor.add(BLOUSE, "cream", frill, ft, body.on(cuff, len(frill)), along=smooth(0.0, 0.5, far))
        n = len(frill) // at(3, 2)
        tailor.edging(BLOUSE, frill, body.on(cuff, len(frill)), n, np.tile([-sign, 0.0, 0.0], (n, 1)), closed=True)
        if tailor.full:
            tailor.cord(BLOUSE, "coral", ring + out * 0.0015, 0.0042, body.on({f"Hand.{side}": 0.4, f"LowerArm.{side}": 0.6}, len(ring)), closed=True)


def _blouse(tailor):
    body, at = tailor.body, tailor.at
    x, y, z = body.v.T
    f = np.minimum.reduce([z - 1.120, 1.462 - z, 0.205 - np.abs(x)])
    v, tri, w = tailor.shell(f, 0.0050 + 0.004 * smooth(1.31, 1.235, z) * smooth(1.18, 1.215, z), 16)
    tailor.add(BLOUSE, "cream", v, tri, w)
    # A standing collar and its frill.
    a = np.linspace(0.0, TAU, at(32, 10) + 1)[:-1]
    ahead = np.maximum(np.cos(a), 0.0)
    out = np.stack([np.sin(a), -np.cos(a), 0.0 * a], 1)
    base = np.stack([np.sin(a) * 0.0400, -0.0085 - np.cos(a) * 0.0425, 1.446 - 0.012 * ahead ** 2 + 0.006 * np.maximum(-np.cos(a), 0.0)], 1)
    top = np.stack([np.sin(a) * 0.0368, -0.0075 - np.cos(a) * 0.0385, 1.476 - 0.010 * ahead], 1)
    band = np.concatenate([base, top])
    tailor.add(BLOUSE, "cream", band, grid(2, len(a), wrap=True), body.weights(band, only=(z > 1.38) & (np.abs(x) < 0.08)))
    frill, ft, far = _ruffle(top, out, unit(out * 0.75 + np.array([0.0, 0.0, 0.8])), 0.017, at(15, 5), at(0.0045, 0.003), at(4, 2), at(3, 2), closed=True)
    hold = body.weights(frill, only=(z > 1.42) & (np.abs(x) < 0.05))
    tailor.add(BLOUSE, "cream", frill, ft, hold, along=smooth(0.0, 0.5, far))
    n = len(frill) // at(3, 2)
    tailor.edging(BLOUSE, frill, hold, n, np.tile([0.0, 0.0, 1.0], (n, 1)), closed=True)

    def lay(across, heights, turns=6):
        """Points of the blouse's front, and the way it faces there."""
        hit, n, met = cast(v, tri, np.c_[across, np.full(len(heights), -0.4), heights], (0.0, 1.0, 0.0))
        return soften(hit[met], turns), unit(soften(n[met], turns))

    # Frills down the front, two to a side, and snaps between them.
    for sign in (1.0, -1.0):
        for x0, width in ((0.010, 0.021), (0.026, 0.019))[at(0, 1):]:
            count = at(24, 9)
            p, n = lay(np.full(count, sign * x0), np.linspace(1.425, 1.200, count), at(6, 2))
            frill, ft, far = _ruffle(p + n * 0.001, n, unit(np.array([sign, 0.0, 0.0]) + n * 0.7), width, at(9, 4), at(0.0050, 0.003), at(5, 2), at(3, 2),
                                     phase=x0 * 90, swing=0.20)
            hold = body.weights(frill, only=tailor.trunk)
            tailor.add(BLOUSE, "jabot", frill, ft, hold, along=smooth(0.0, 0.75, far), round_it=False)
            n = len(frill) // at(3, 2)
            tailor.edging(BLOUSE, frill, hold, n, np.tile([0.0, -1.0, 0.0], (n, 1)), closed=False)
    if tailor.full:
        p, n = lay(np.zeros(7), np.linspace(1.395, 1.18, 7), 0)
        for point, facing in zip(p, n):
            dome, dt = _dome(0.0042, 0.0042, 0.0026, 2, 8)
            tailor.add(BLOUSE, "teal", dome @ _frame(facing).T + point + facing * 0.001, dt, np.repeat(body.weights(point[None], only=tailor.trunk), len(dome), 0))

    # The bolo tie: from the collar to the clasp, then hanging free to two gold tips.
    for sign in (1.0, -1.0):
        t = np.linspace(0.0, 1.0, at(16, 5))
        p, n = lay(sign * (0.034 * (1.0 - t) ** 1.3 + 0.003 * t), 1.430 - 0.068 * t, at(4, 1))
        braid = np.tile([0.0, 1.0, 0.35, 1.0][:at(4, 3)], len(p))
        tailor.cord(BLOUSE, "cord", p + n * 0.0095, 0.0026, body.weights(p, only=tailor.trunk), up=n, along=braid)
        s = np.linspace(0.0, 1.0, at(12, 4))
        p, n = lay(sign * (0.004 + 0.011 * s ** 0.8), 1.356 - (0.120 if sign > 0 else 0.108) * s, at(5, 1))
        p = p + n * 0.0105
        tailor.cord(BLOUSE, "cord", p, 0.0026, body.weights(p, only=tailor.trunk), up=n, along=np.tile([0.0, 1.0, 0.35, 1.0][:at(4, 3)], len(p)))
        if tailor.full:
            tip = np.stack([p[-1] + np.array([0.0, 0.0, -0.026]) * k for k in np.linspace(-0.15, 1.0, 5)])
            tailor.cord(BLOUSE, "gold", tip, np.array([0.0030, 0.0046, 0.0044, 0.0032, 0.0010]), np.repeat(body.weights(p[-1:], only=tailor.trunk), 5, 0), sides=6)
    # The clasp: a planet, its ring, and one star.
    p, n = lay(np.zeros(1), np.array([1.362]), 0)
    centre, turn = p[0] + n[0] * 0.0160, _frame(unit(n[0] * (0.0, 1.0, 1.0)))
    hold = body.weights(p, only=tailor.trunk)

    def put(v, tri, look, at_=(0.0, 0.0, 0.0), **more):
        tailor.add(BLOUSE, look, (v + np.array(at_)) @ turn.T + centre, tri, np.repeat(hold, len(v), 0), hard=True, **more)

    dome, dt = _dome(0.0155, 0.0155, 0.0120, at(4, 2), at(18, 8))
    put(dome, dt, "teal", along=0.4 + 0.6 * smooth(0.0, 0.010, dome[:, 2]))
    a = np.linspace(0.0, TAU, at(28, 9) + 1)[:-1]
    c, s = np.cos(0.42), np.sin(0.42)
    ring = np.stack([0.0265 * np.cos(a), 0.0085 * np.sin(a), 0.0075 - 0.0110 * np.sin(a)], 1) @ np.array([[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]])
    rv, rt = tube(ring, 0.0023, closed=True, sides=at(4, 3), up=np.tile([0.0, 0.0, 1.0], (len(a), 1)), flat=0.6)
    put(rv, rt, "gold")
    if tailor.full:
        rv, rt = tube(np.stack([0.0160 * np.cos(a), 0.0160 * np.sin(a), 0.0 * a], 1), 0.0021, closed=True, sides=4)
        put(rv, rt, "gold")
        sv, st = _plate(_star(4, 0.34, 0.0085), 0.0016)
        put(sv, st, "gold", (0.0175, 0.0165, 0.0060))


def _belt(tailor):
    body, rings, at = tailor.body, tailor.rings, tailor.at
    rows, cols = at(4, 2), at(48, 18)
    A, T = np.meshgrid(np.linspace(0.0, TAU, cols + 1), np.linspace(0.0, 1.0, rows))
    drop = 0.016 * np.exp(-(np.sin(A / 2.0) / 0.28) ** 2)            # it drops to a point under the buckle
    p = rings.point(A, 1.180 - (0.052 + drop) * T, 0.0125 + 0.003 * np.sin(np.pi * T) + 0.003 * T)
    w = body.weights(p.reshape(-1, 3), only=tailor.trunk, blur=3.0)
    tailor.add(BELT, "belt", p.reshape(-1, 3), grid(rows, cols + 1), w, uv=np.stack([A / TAU * 6.0, 1.0 - T], -1).reshape(-1, 2), wrap=True)
    if tailor.full:
        for row in (0, rows - 1):
            tailor.cord(BELT, "gold", p[row, :-1], 0.0032, w.reshape(rows, cols + 1, -1)[row, :-1], closed=True)
    centre, turn = rings.point(np.array([0.0]), np.array([1.156]), 0.030)[0], _frame((0.0, -1.0, 0.42))
    hold = body.weights(centre[None], only=tailor.trunk)

    def put(v, tri, look, **more):
        v = v - np.c_[0.0 * v[:, 0], 0.0 * v[:, 0], v[:, 0] ** 2 * 5.5]     # curved to the waist behind it
        tailor.add(BELT, look, v @ turn.T + centre, tri, np.repeat(hold, len(v), 0), **more)

    dome, dt = _dome(0.0450, 0.0335, 0.0070, at(4, 2), at(28, 12))
    put(dome, dt, "buckle", uv=np.c_[0.5 + dome[:, 0] / 0.094, 0.5 + dome[:, 1] / 0.070])
    n = at(42, 12)
    a = np.linspace(0.0, TAU, n + 1)[:-1]
    rv, rt = tube(np.stack([0.0455 * np.cos(a), 0.0340 * np.sin(a), 0.0005 + 0.0 * a], 1), 0.0036 + at(0.0010, 0.0) * (np.arange(n) % 2 == 0), closed=True, sides=at(5, 3))
    put(rv, rt, "gold")
    if tailor.full:
        for i in range(12):
            stone, st = _dome(0.0026, 0.0026, 0.0022, 1, 6)
            put(stone + np.array([0.0395 * np.cos(TAU * i / 12 + 0.26), 0.0285 * np.sin(TAU * i / 12 + 0.26), 0.0022]), st, "coral" if i % 3 else "teal", hard=True)


def _legs(tailor):
    """The stockings, and the garters that hold them up."""
    body, at = tailor.body, tailor.at
    x, y, z = body.v.T
    for sign in (1.0, -1.0):
        leg = (x * sign > 0.004) & (z < 0.85)
        v, tri, w = tailor.shell(np.minimum(z - 0.30, 0.655 - z), at(0.0028, 0.0010 + 0.0060 * smooth(0.40, 0.46, z)), 6, keep=leg)
        # The knit's clock runs up the outside, at u = 0.5; the seam is inside.
        a = np.arctan2(-(v[:, 1] + 0.018), (v[:, 0] - 0.0815 * sign) * sign) / TAU + 0.5
        ta = a[tri]
        ta = np.where((ta.max(1) - ta.min(1) > 0.5)[:, None] & (ta < 0.5), ta + 1.0, ta).reshape(-1)
        split = v[tri].reshape(-1, 3)
        tailor.add(BOOTS, "stocking", split, np.arange(len(split)).reshape(-1, 3), w[tri].reshape(-1, w.shape[1]), uv=np.c_[ta, (split[:, 2] - 0.30) / 0.36])
        rim = max(loops(tri), key=lambda run: v[run][:, 2].mean())
        ring = soften(resample(v[rim], at(0.012, 0.045), True), at(4, 0), True)
        out = unit((ring - ring.mean(0)) * (1.0, 1.0, 0.0))
        only = leg & (z > 0.5)
        frill, ft, far = _ruffle(ring + out * 0.001, out, unit(out * 0.45 + np.array([0.0, 0.0, 1.0])), 0.021, at(18, 5), at(0.0042, 0.003), at(4, 2), at(3, 2), closed=True)
        tailor.add(BOOTS, "cream", frill, ft, body.weights(frill, only=only), along=smooth(0.0, 0.5, far))
        for drop, radius, look in ((-0.004, 0.0050, "coral"), (-0.013, 0.0030, "night"))[:at(2, 1)]:
            path = ring + out * 0.0025 + (0.0, 0.0, drop)
            tailor.cord(BOOTS, look, path, radius, body.weights(path, only=only), closed=True)
        if tailor.full:
            k = np.argmax(out @ unit(np.array([sign * 0.8, -0.6, 0.0])))
            star, st = _plate(_star(5, 0.46, 0.0150), 0.0026)
            centre = ring[k] + out[k] * 0.0075 + (0.0, 0.0, -0.006)
            tailor.add(BOOTS, "gold", star @ _frame(out[k]).T + centre, st, np.repeat(body.weights(centre[None], only=only), len(star), 0))


def _boots(tailor):
    body, at = tailor.body, tailor.at
    n, cols = at(34, 12), at(28, 10)
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff((BOOT[:, :2] + BOOT[:, 2:4]) / 2.0, axis=0), axis=1))]
    s /= s[-1]
    t = np.linspace(0.0, 1.0, n)
    section = monotone(s, BOOT, t)
    a = np.linspace(0.0, TAU, cols + 1) - np.pi            # 0 in front; the seam is behind
    ca, sa = np.cos(a), np.sin(a)
    for sign in (1.0, -1.0):
        F, B, half = section[:, 0:2], section[:, 2:4], section[:, 4]
        square = 1.0 + 0.05 * np.sin(2.0 * a) ** 2
        flat = smooth(0.60, 0.72, t)[:, None]               # the foot is flat underneath
        round_ = ca[None] * (1.0 - flat) + np.where(ca < -0.35, -1.0 + (ca + 1.0) * 0.15, ca)[None] * flat
        yz = ((F + B) / 2.0)[:, None] + ((F - B) / 2.0)[:, None] * (round_ * square)[..., None]
        wide = half[:, None] * sa[None] * square * (1.0 + 0.10 * flat * np.where(ca[None] < 0, 1.0, 0.0))
        wide = wide + (0.010 * smooth(0.62, 0.85, t) - 0.004 * smooth(0.88, 1.0, t))[:, None]      # the toes turn out a little
        # The rim: two deep dips, front and back, and a rise at each side.
        rim = (0.030 * np.abs(sa) ** 1.6 - 0.028 * np.abs(ca) ** 5)[None] * (1.0 - smooth(0.0, 0.16, t))[:, None]
        v = np.stack([(LEG_AT + wide) * sign, yz[..., 0], yz[..., 1] + rim], -1)
        leg = (body.v[:, 0] * sign > 0.004) & (body.v[:, 2] < 0.58)
        w = body.weights(v.reshape(-1, 3), only=leg, k=12, blur=5.0).reshape(n, cols + 1, -1)
        tailor.add(BOOTS, "boot", v.reshape(-1, 3), grid(n, cols + 1), w.reshape(n * (cols + 1), -1),
                   uv=np.stack(np.broadcast_arrays((a / TAU + 0.5)[None], 1.0 - t[:, None]), -1).reshape(-1, 2))
        foot = body.weights(np.array([[LEG_AT * sign, -0.02, 0.07]]), only=leg)
        if tailor.full:
            tailor.cord(BOOTS, "gold", v[0, :-1], 0.0036, w[0, :-1], closed=True)
            for side in (1.0, -1.0):                         # the pull straps
                k = np.argmin(np.abs(a - side * np.pi / 2.0))
                o, top = np.array([side * sign, 0.0, 0.0]), v[0, k] + (0.0, 0.0, 0.026)
                q = np.stack([v[2, k] + o * 0.004, (v[2, k] + top) / 2.0 + o * 0.006, top + o * 0.004, top - o * 0.004, v[0, k] - o * 0.004, v[1, k] - o * 0.005])
                q = soften(resample(q, 0.007), 2)
                strip = np.concatenate([q + (0.0, 0.0105, 0.0), q - (0.0, 0.0105, 0.0)])
                tailor.add(BOOTS, "night", strip, grid(2, len(q)), np.repeat(w[1, k][None], len(strip), 0), along=0.0)
        # The sole: the foot's outline seen from above, as a welt with thickness. It starts inside the heel, narrowed to it,
        # and stands as high as the foot is rounded away above it.
        run = np.linspace((s[9] + s[10]) / 2.0, 1.0, at(14, 6))
        sole = monotone(s, BOOT, run)
        sole = np.concatenate([sole, sole[-1:]])
        y, z = np.r_[sole[:-1, 2], sole[-1, 0] - 0.004], np.r_[sole[:-1, 3], 0.0165]
        h = np.r_[sole[:-1, 4] * 1.10 + 0.003, 0.002] * (1.0 - 0.40 * smooth(0.028, 0.052, y))
        lift = np.maximum(0.0045, 0.075 * np.linalg.norm(sole[:, 0:2] - sole[:, 2:4], axis=1))
        off = 0.010 * smooth(0.62, 0.85, run) - 0.004 * smooth(0.88, 1.0, run)
        off = np.r_[off, off[-1]]
        ring = [np.c_[off + hand * h * k, y, z + dz] for hand, k, dz in ((1, 1.0, lift), (1, 1.0, -0.0035), (1, 0.94, -0.0085), (-1, 0.94, -0.0085), (-1, 1.0, -0.0035), (-1, 1.0, lift))]
        welt = np.stack(ring, 1).reshape(-1, 3) + (LEG_AT, 0.0, 0.0)
        welt[:, 0] *= sign
        tailor.add(BOOTS, "welt", welt, _solid(welt, grid(len(y), 6, wrap=True)), body.weights(welt, only=leg, k=12, blur=5.0), along=np.tile([1.0, 0.45, 0.0, 0.0, 0.45, 1.0], len(y)), hard=True)
        # The heel: stacked, and raked forward.
        layers, turns = at(5, 2), at(16, 8)
        H, A = np.meshgrid(np.linspace(0.0, 1.0, layers), np.linspace(0.0, TAU, turns + 1)[:-1], indexing="ij")
        front, back = 0.030 + 0.004 * H, 0.0885 - 0.0140 * H
        c = np.cos(A)
        c = np.where(c < -0.5, -0.5 - (np.abs(c) - 0.5) * 0.25, c)
        y = (front + back) / 2.0 + (back - front) / 2.0 * c
        heel = np.stack([(LEG_AT + (0.0350 - 0.0045 * H) * np.sin(A)) * sign, y, (0.0435 + 0.010 * smooth(0.02, 0.085, y)) * (1.0 - H)], -1).reshape(-1, 3)
        heel = np.concatenate([heel, [heel[-turns:].mean(0)]])
        cap = [((layers - 1) * turns + i, (layers - 1) * turns + (i + 1) % turns, len(heel) - 1) for i in range(turns)]
        tailor.add(BOOTS, "heel", heel, _solid(heel, np.concatenate([grid(layers, turns, wrap=True), cap])), np.repeat(foot, len(heel), 0), along=np.r_[np.repeat(np.arange(layers) % 2, turns), 0.0], hard=True)
        # Gold at the toe, and the spur.
        i0 = int(0.885 * n) if tailor.full else n - 3
        toe = v[i0:]
        middle = toe.mean(1, keepdims=True)
        toe = (middle + (toe - middle) * at(1.055, 1.08) + (0.0, -0.0012, 0.0)).reshape(-1, 3)
        tailor.add(BOOTS, "gold", toe, grid(n - i0, cols + 1), w[i0:].reshape(len(toe), -1))
        if tailor.full:
            ring = v[int(0.50 * n), :-1]
            ring = soften(ring.mean(0) + (ring - ring.mean(0)) * 1.05, 2, True)
            tailor.cord(BOOTS, "gold", ring, 0.0040, np.repeat(foot, len(ring), 0), closed=True, up=unit(ring - ring.mean(0)), flat=0.55)
            back = ring[np.argmax(ring[:, 1])]
            shank = np.stack([back + (0.0, 0.030 * q, 0.006 * np.sin(q * np.pi) + 0.002 * q) for q in np.linspace(0.0, 1.0, 5)])
            tailor.cord(BOOTS, "gold", shank, np.linspace(0.0045, 0.0028, 5), np.repeat(foot, 5, 0), sides=5)
            star, st = _plate(_star(8, 0.50, 0.0165), 0.0017)
            for face in (1.0, -1.0):
                tailor.add(BOOTS, "gold", star @ _frame((face, 0.0, 0.0)).T + shank[-1] + (0.0, 0.006, 0.0), st, np.repeat(foot, len(star), 0), round_it=False)


def _hat(tailor):
    """A hat for a doll, pinned on beside the left ear."""
    at = tailor.at
    cols = at(32, 12)
    a = np.linspace(0.0, TAU, cols + 1)
    outline = [(1.0, 0.0, 1), (0.84, 0.004, 1), (0.72, 0.0, 1), (0.60, 0.0, 1), (0.505, 0.02, 1), (0.475, 0.08, 0), (0.465, 0.20, 0),
               (0.455, 0.36, 0), (0.435, 0.50, 0), (0.385, 0.60, 0), (0.300, 0.625, 0), (0.18, 0.60, 0), (0.0, 0.565, 0)]
    if not tailor.full:
        outline = [outline[k] for k in (0, 2, 4, 7, 9, 12)]
    rows = []
    for r, h, brim in outline:
        x, y = r * np.sin(a), -r * np.cos(a) * 1.10
        if brim:
            k, curl = smooth(0.46, 1.0, r), np.abs(np.sin(a)) ** 1.7
            z = h + k * (0.46 * curl * r - 0.13 * np.cos(a) ** 2)
            x = x * (1.0 - 0.24 * k * curl)
        else:
            up = smooth(0.05, 0.6, h)
            z = h + up * (0.05 * np.cos(a) - 0.10 * np.exp(-(x / 0.15) ** 2) * smooth(0.40, 0.62, h))
            y = y + 0.10 * np.exp(-((np.abs(x) - 0.20) / 0.13) ** 2) * smooth(0.0, 1.0, np.cos(a)) * up
            x = x * (1.0 - 0.16 * smooth(-0.2, 1.0, np.cos(a)) * up)
        rows.append(np.stack([x, y, np.broadcast_to(z, x.shape)], -1))
    rows = np.stack(rows) * HAT_RADIUS
    # Leaning out over the ear, and a little forward.
    cy, sy, cx, sx = np.cos(-0.40), np.sin(-0.40), np.cos(-0.20), np.sin(-0.20)
    turn = np.array([[cy, 0.0, -sy], [0.0, 1.0, 0.0], [sy, 0.0, cy]]) @ np.array([[1.0, 0.0, 0.0], [0.0, cx, sx], [0.0, -sx, cx]])

    def put(look, v, tri, **more):
        tailor.add(HAT, look, v @ turn.T + HAT_AT, tri, tailor.body.on({"Head": 1.0}, len(v)), tile=HAT_TILE, **more)

    put("night", rows.reshape(-1, 3), grid(len(rows), cols + 1))
    if not tailor.full:
        # The brim from below, for a material that is not drawn from behind.
        put("night", rows[:3].reshape(-1, 3) - (0.0, 0.0, 0.0006), grid(3, cols + 1)[:, ::-1], along=0.0, round_it=False)
    ev, et = tube(rows[0, :-1], 0.0021, closed=True, sides=at(4, 3))
    put("gold", ev, et)
    low, high = (rows[5], rows[6]) if tailor.full else (rows[2] * (0.98, 0.98, 1.0) + (0.0, 0.0, 0.003), rows[2] * (0.93, 0.93, 1.0) + (0.0, 0.0, 0.011))
    band = np.concatenate([low, high]) * (1.05, 1.05, 1.0)
    put("coral", band, grid(2, cols + 1))
    if tailor.full:
        for ring in (low, high):
            cv, ct = tube(ring[:-1] * (1.05, 1.05, 1.0), 0.0011, closed=True, sides=3)
            put("gold", cv, ct)
        star, st = _plate(_star(5, 0.46, 0.0110), 0.0018)
        put("gold", star @ _frame((0.0, -1.0, 0.12)).T + (0.0, -0.0345, 0.0110), st)
        for at_, d in (((0.036, -0.024, 0.004), (0.6, -0.85, -0.35)), ((0.038, 0.004, 0.003), (1.0, 0.2, -0.4)), ((0.030, 0.026, 0.006), (0.4, 1.0, -0.1))):
            leaf, lt = _leaf(0.026, 5)
            put("leaf", leaf @ _frame((0.3, 0.0, 1.0), up=d).T + np.array(at_), lt, round_it=False)
    for k, (at_, d, size, look) in enumerate((((0.034, -0.012, 0.008), (0.9, -0.45, 0.45), 0.0300, "rose"), ((0.031, 0.013, 0.010), (0.8, 0.5, 0.5), 0.0235, "rose-cream"),
                                              ((0.029, -0.031, 0.007), (0.6, -0.8, 0.35), 0.0190, "rose-teal"))):
        if tailor.full:
            rose, rt, far = _rose(size, (3, 5, 6), 4, 5, k)
        else:
            rose, rt = _dome(size * 0.62, size * 0.62, size * 0.62, 2, 6)
            far = 1.0 - rose[:, 2] / (size * 0.62)
        put(look, rose @ _frame(d).T + np.array(at_), rt, along=smooth(0.05, 0.85, far), round_it=False)


# --- on the model ------------------------------------------------------------


def _object(ctx, tailor, name, pieces, layout):
    """The pieces of one garment that are drawn and shaded alike, as an object."""
    count = np.cumsum([0] + [len(piece.v) for piece in pieces])
    mesh = bpy.data.meshes.new(name)
    faces = np.concatenate([piece.tri + start for piece, start in zip(pieces, count)])
    mesh.from_pydata(np.concatenate([piece.v for piece in pieces]).tolist(), [], faces.tolist())
    mesh.uv_layers.new(name=cass_spec.UV_PALETTE, do_init=False)
    gold = pieces[0].look == "gold"
    if not gold:
        placed = []
        for piece in pieces:
            wide, tall, left, bottom = layout[piece.look if piece.look in PICTURES else "trims"]
            placed.append(piece.uv.reshape(-1, 2) * (wide, tall) + (left, bottom))
        common.set_uv(mesh, cass_spec.UV_PALETTE, np.concatenate(placed))
    obj = common.finish_object(mesh, name, ctx["collection"], ctx["armature"], ctx["material"] if gold else bunny.material(ctx), ctx["palette"], ctx["tiles"],
                               ["brass"] * len(faces) if gold else None, [piece.tile for piece in pieces for _ in piece.tri],
                               sharp_angle=SHARP if pieces[0].hard else None)
    w = np.concatenate([piece.w for piece in pieces])
    common.set_weights(obj, {bone: w[:, i] for i, bone in enumerate(tailor.body.bones) if w[:, i].any()})
    # Where a piece was split for its picture, its halves are one surface.
    work = bmesh.new()
    work.from_mesh(mesh)
    bmesh.ops.remove_doubles(work, verts=work.verts[:], dist=1e-6)
    bmesh.ops.dissolve_degenerate(work, edges=work.edges[:], dist=1e-6)
    work.to_mesh(mesh)
    work.free()
    mesh.validate()
    mesh.update()
    return obj


def _bare(ctx):
    """Takes away the skin that the costume covers and has no switch to uncover."""
    work = bmesh.new()
    work.from_mesh(ctx["skin"].data)
    before = len(work.faces)

    def covered(co):
        x = abs(co.x)
        return (BARE_FROM < co.z < BARE_TO and x < 0.62) or co.z < STOCKED or (0.1 < x < 0.600 and co.z > 1.2)

    doomed = [face for face in work.faces if all(covered(vertex.co) for vertex in face.verts)]
    bmesh.ops.delete(work, geom=doomed, context="FACES")
    work.to_mesh(ctx["skin"].data)
    work.free()
    ctx["skin"].data.update()
    print(f"rodeo: {len(doomed)} of the skin's {before} faces are under the costume for good, and are left out")


def dress(ctx):
    """Puts the costume in place of the western garments on the model built so far."""
    collection = ctx["collection"]
    layout = bunny.sheet(ctx["wardrobe"])["layout"]
    tailor = Tailor(ctx)
    tailor.skirt = Skirt(tailor.rings)
    for make in (_skirt, _bow, _jacket, _sleeves, _blouse, _belt, _legs, _boots, _hat):
        make(tailor)
    for name in GARMENTS:
        old = collection.objects[name]
        if old.data.shape_keys:
            raise RuntimeError(f"rodeo: {name} has shape keys, which its stand-in would have to have too")
        old_data = old.data
        bpy.data.objects.remove(old)
        if old_data.users == 0:
            bpy.data.meshes.remove(old_data)
    for name in (*GARMENTS, GOLD):
        made = [_object(ctx, tailor, name if not k else f"{name}_{k}", pieces, layout)
                for k, pieces in enumerate(group for group in ([piece for piece in tailor.pieces if piece.garment == name and piece.hard == hard]
                                                              for hard in (False, True)) if group)]
        for other in made[1:]:
            common.join(made[0], other)
        print(f"rodeo: {name}, {common.triangle_count(made[0].data)} triangles")
    # The little hat presses nothing down.
    for name, shape in (("Hair", hat.HAIR_SHAPE), ("Ears", bunny.EAR_SHAPE)):
        keys = collection.objects[name].data.shape_keys.key_blocks
        common.set_key_coords(keys[shape], common.key_coords(keys["Basis"]))
    _bare(ctx)


def finish(ctx):
    """Joins the gold into the skin's object, once the cloth has been worn (cloth.wear goes by the garments' names)."""
    common.join(ctx["skin"], ctx["collection"].objects[GOLD])
