"""Cloth: what the clothes are made of, painted into the atlas, and the coordinates that lay it on them.

A swatch is one flat colour, and a garment painted with it is flat. Here a
swatch can have a patch of the atlas as well: its colour, lighter and
darker the way knitting, suede, leather, felt, denim or woven cotton is,
with a matching patch of the normal map. A face wears the patch instead of
the swatch by having real coordinates on it (`wear`), worked out from where
the face is on the garment at rest, so the cloth stays put on the mesh
however it is posed.

Every pattern repeats, and a patch holds one face's worth of it and a
repeat more. Each face is moved a whole number of repeats so that it starts
in the patch's first one (as the skirt's gingham is, atlas.gingham_uv), so
neighbouring faces land on different parts of the patch and still meet on
the same line of the pattern. The cost is that a face has to be smaller
than its patch, less the margins and one repeat. A face that is not keeps
its swatch, and a garment with many such keeps its swatches throughout
(ALL_OR_NOTHING): the lite model's hat does.

The patterns are drawn larger than life (a stitch of the knit is 12 mm
wide): at their real size they are a shimmer on a figure this small.

How a garment is laid on its cloth (`wear`): the way it would be cut out.
It is divided into panels where it would have seams (a sleeve is set in;
a tube is slit down a side or the back), each panel is flattened with as
little stretching as it allows (Blender's unwrap), and the flat panel is
turned so the cloth's grain runs up the body or along the arm. So the
pattern is the same size everywhere on a panel and runs straight across
it, and it only breaks at a seam, where two pieces of cloth would meet
anyway.

The garment is flattened as it hangs with the arms let down (LAID_ARMS),
not as it is modelled with them out: a sleeve's cloth is stretched over
the shoulder when the arm is out and gathered under it, and which of the
two poses the pattern is even in is a choice. It is even in the one the
avatar stands in.

A panel that cannot be flattened (a closed one: the neckerchief's roll) is
laid on flat from whichever side each face most nearly faces.

What repeats and what does not. A patch repeats every few centimetres, and
the eye finds anything in it that it can tell from its neighbours: one
darker blotch becomes a grid of blotches. So a patch holds only what is
the same everywhere, the weave or the grain, and nothing larger than a
thread or a pebble. The unevenness of real cloth, which is what larger
than a thread is, is a second picture (`build_wear`): cloudy, a metre and
a quarter to a side, and not repeated. Each panel is laid on it whole,
somewhere of its own, through the fraction of the tile coordinates (which
only ever used the whole part, to say which tile a face is on), and the
avatar's material multiplies it in where a mask (`build_wear_mask`) says
the atlas is cloth, as strongly as it says. The boots, which have a part
of the atlas to themselves, have theirs painted straight into it.
"""

import heapq
import math
import os
import zlib

import bmesh
import bpy
import numpy as np
from mathutils import Matrix

import cass_spec

from . import common, rig

SCALE = 1280.0                  # pixels to a metre of cloth
MARGIN = 16                     # pixels of the same pattern round the part of a patch that faces use, for filtering and mip-maps
ATLAS = 2048                    # the atlas's size in pixels, which atlas.SIZE has to be
# Where the patches are: rows of square patches, each row (x0, y0, the patches' size, the swatches
# from the left), in pixels, rows counting up from the bottom. They fill what the atlas has left
# between the gingham below and the face above, to the left of and above the full body's own
# square (atlas.BODY_REGIONS), which is skin-coloured and looks free, and is not.
ROWS = (
    (0, 812, 196, ("sweater", "sweater-shade", "hat", "hat-shade", "hat-band")),
    (0, 1008, 180, ("bandana", "bandana-shade", "denim", "denim-shade")),
    (1024, 1024, 164, ("vest", "vest-shade")),
)
FREE = ((0, 812, 1024, 1188), (1024, 1024, 2048, 1188))     # the rectangles the rows have to stay in (x0, y0, x1, y1)
SOFT, BOLD = 1.0, 2.0

# The boots have a part of the atlas to themselves, because their stitching is drawn there and
# not modelled: a strip, the boot's leather slit down the back and laid out from the rim (left)
# to the tip of the toe (right), the back of the shaft and the sole at its bottom and top edges
# and the front of the shaft and the top of the foot along its middle. Where it is (x, y of its
# corner, in the face's strip, right of the face and above the irises, where no UV goes); pixels
# to a metre along the boot; pixels once round it; how much of a turn is painted again beyond
# each edge, for the faces that span the slit and for filtering; and its length in metres.
BOOT_AT = (1048, 1688)
BOOT_ALONG = 1000.0
BOOT_AROUND = 300
BOOT_PAD = 0.08
BOOT_LENGTH = 0.570
# How far round the boot is at each distance from the rim (metres, metres), measured from the
# full model. Only the size of the leather's grain and the width of a line depend on it.
BOOT_GIRTH = ((0.000, 0.478), (0.019, 0.466), (0.039, 0.440), (0.073, 0.388), (0.124, 0.340), (0.175, 0.316), (0.220, 0.296),
              (0.259, 0.283), (0.297, 0.319), (0.336, 0.356), (0.355, 0.298), (0.374, 0.278), (0.413, 0.298), (0.452, 0.279),
              (0.490, 0.244), (0.509, 0.210), (0.529, 0.167), (0.548, 0.102), (0.570, 0.060))
SLEEVE_FROM = 0.025             # how far outside the shoulder joint the sleeve is set in
ALL_OR_NOTHING = 0.10           # if more of a garment's faces than this are too big for the patch, it stays flat
LAID_ARMS = 60.0                # how far the arms are let down from the T-pose (degrees) for the cloth to be laid on
SEAM_STRAY = 0.008              # how far from its line a seam may wander before that costs as much as its length again
SHARP = 50.0                    # an edge turning more than this (degrees) is a seam where no other is given

# The wear: the picture of cloth's unevenness, which does not repeat. Its size in pixels; the
# metres of cloth across it; how near the edge of it (as a part of the whole) a panel may be
# laid, which is also how near the edge of a tile its coordinates come (validate.TILE_MARGIN);
# and the size of the mask that says where the atlas takes it, a part of the atlas's own.
WEAR_SIZE = 256
WEAR_SPAN = 1.25
WEAR_EDGE = 0.07
WEAR_MASK = 4


def _noise(rng, shape, low, high, tall=1.0):
    """Noise that repeats over `shape`, with between `low` and `high` cycles to the repeat, 0 to 1.

    `tall` is how many times as far a cycle reaches up the repeat as across it.
    """
    fy, fx = np.fft.fftfreq(shape[0]) * shape[0], np.fft.fftfreq(shape[1]) * shape[1]
    across, up = np.meshgrid(fx, fy)
    r = np.hypot(across, up * tall)
    spectrum = np.fft.fft2(rng.standard_normal(shape)) * ((r >= low) & (r <= high)) / np.maximum(r, 1.0)
    out = np.real(np.fft.ifft2(spectrum))
    out = (out - out.mean()) / (out.std() + 1e-9)
    return np.clip(0.5 + out * 0.22, 0.0, 1.0)


def _grid(shape):
    """Each pixel's place in the repeat, 0 to 1 across and up."""
    v, u = np.meshgrid((np.arange(shape[0]) + 0.5) / shape[0], (np.arange(shape[1]) + 0.5) / shape[1], indexing="ij")
    return u, v


def _knit(rng, shape):
    """Stocking stitch: columns of Vs, two wales and two courses to the repeat."""
    u, v = _grid(shape)
    a, b = (u * 2.0) % 1.0, v * 2.0
    s = np.abs(a - 0.5) * 2.0                       # 0 on a wale's middle, 1 between wales
    strand = 0.5 + 0.5 * np.cos(2.0 * math.pi * (b - s * 0.55))
    height = strand ** 0.8 * (1.0 - 0.75 * s ** 3) * (0.82 + 0.18 * (1.0 - np.exp(-(s / 0.12) ** 2)))
    return height, 0.5 + (height - 0.5) * 0.7


def _suede(rng, shape):
    nap = _noise(rng, shape, 8, 32)
    return 0.5 + (nap - 0.5) * 0.9, 0.5 + (nap - 0.5) * 0.7


def _leather(rng, shape, cells=8):
    """Pebbled grain: a crease between each pebble and the next."""
    u, v = _grid(shape)
    points = rng.random((cells * cells, 2))
    points = (points * 0.8 + np.stack(np.meshgrid(np.arange(cells), np.arange(cells)), -1).reshape(-1, 2)) / cells
    first, second = np.full(shape, 9.0), np.full(shape, 9.0)
    for px, py in points:
        dx = np.abs(u - px)
        dx = np.minimum(dx, 1.0 - dx)
        dy = np.abs(v - py)
        dy = np.minimum(dy, 1.0 - dy)
        d = np.hypot(dx, dy)
        second = np.where(d < first, first, np.minimum(second, d))
        first = np.minimum(first, d)
    height = np.clip((second - first) * cells * 2.2, 0.0, 1.0) ** 0.6
    return height, 0.5 + (height - 0.75) * 0.35


def _felt(rng, shape):
    fibre = _noise(rng, shape, 8, 28)
    return fibre, 0.5 + (fibre - 0.5) * 0.7


def _denim(rng, shape, lines=8):
    """Twill: fine diagonal ribs. (Its uneven yarn, which shows as streaks down the cloth, is wear: see KINDS.)"""
    u, v = _grid(shape)
    twill = 0.5 + 0.5 * np.sin(2.0 * math.pi * lines * (u + v))
    return twill, 0.5 + (twill - 0.5) * 0.5


def _cotton(rng, shape, threads=8):
    """Plain weave: each thread over one and under the next."""
    u, v = _grid(shape)
    weave = np.clip(0.5 + 0.5 * np.sin(2.0 * math.pi * threads * u) * np.sin(2.0 * math.pi * threads * v), 0.0, 1.0)
    return weave, 0.5 + (weave - 0.5) * 0.4


# kind: its pattern; the size of one repeat in pixels (across, up); how much lighter and darker
# than the swatch it goes; how deep its relief is, in pixels; how strongly it is drawn (SOFT
# or BOLD: bold doubles both); and its wear: how much of the wear it takes (0 to 1), and how
# many times longer along the grain than across it the wear's marks are on it. Knitting is
# even; suede is brushed this way and that; denim's uneven yarn runs in streaks down it.
KINDS = {
    "knit": dict(make=_knit, repeat=(32, 24), vary=0.10, depth=2.5, strength=SOFT, wear=(0.0, 1.0)),
    "felt": dict(make=_felt, repeat=(64, 64), vary=0.10, depth=2.0, strength=SOFT, wear=(0.14, 1.0)),
    "leather": dict(make=_leather, repeat=(64, 64), vary=0.10, depth=1.2, strength=SOFT, wear=(0.20, 1.0)),
    "suede": dict(make=_suede, repeat=(64, 64), vary=0.10, depth=2.0, strength=SOFT, wear=(0.16, 1.0)),
    "denim": dict(make=_denim, repeat=(48, 48), vary=0.10, depth=1.2, strength=SOFT, wear=(0.24, 3.5)),
    "cotton": dict(make=_cotton, repeat=(40, 40), vary=0.10, depth=0.6, strength=BOLD, wear=(0.10, 1.0)),
}

# What wears what: (object, swatch, kind). The neckerchief is part of the vest's object. The
# badge's plate, which is the hat band's colour, is not leather. The boots are not here: they
# have a part of the atlas of their own (boots.py), with their stitching in it.
WORN = (
    ("Outfit_Sweater", "sweater", "knit"),
    ("Outfit_Sweater", "sweater-shade", "knit"),
    ("Outfit_Vest", "vest", "suede"),
    ("Outfit_Vest", "vest-shade", "suede"),
    ("Outfit_Vest", "bandana", "cotton"),
    ("Outfit_Vest", "bandana-shade", "cotton"),
    ("Outfit_Hat", "hat", "felt"),
    ("Outfit_Hat", "hat-shade", "felt"),
    ("Outfit_Hat", "hat-band", "leather"),
    ("Outfit_Shorts", "denim", "denim"),
    ("Outfit_Shorts", "denim-shade", "denim"),
)


def _layout():
    """Where each swatch's patch is in the atlas: {swatch: (kind, x0, y0, size)}."""
    kinds = {}
    for _name, swatch, kind in WORN:
        if kinds.setdefault(swatch, kind) != kind:
            raise RuntimeError(f"cloth: the swatch {swatch} is given two kinds of cloth")
    patches = {}
    for x, y, size, swatches in ROWS:
        if not any(x0 <= x and y0 <= y and x + size * len(swatches) <= x1 and y + size <= y1 for x0, y0, x1, y1 in FREE):
            raise RuntimeError(f"cloth: the row of patches at ({x}, {y}) does not fit in what the atlas has free")
        for swatch in swatches:
            patches[swatch] = (kinds[swatch], x, y, size)
            x += size
    if set(patches) != set(kinds):
        raise RuntimeError(f"cloth: {sorted(set(patches) ^ set(kinds))} are worn without a patch, or have a patch and are not worn")
    return patches


PATCHES = _layout()


def _tiles():
    """Each kind's repeat: {kind: (height, tint)}, both (rows, columns), rows counting up."""
    made = {}
    for seed, (kind, spec) in enumerate(KINDS.items()):
        across, up = spec["repeat"]
        height, tint = spec["make"](np.random.default_rng(1207 + seed), (up, across))
        made[kind] = (height, tint - tint.mean())
    return made


def _spread(tile, size):
    """A square patch of a repeating tile: the tile starts `MARGIN` in from the patch's corner."""
    rows = (np.arange(size) - MARGIN) % tile.shape[0]
    columns = (np.arange(size) - MARGIN) % tile.shape[1]
    return tile[rows][:, columns]


def paint(atlas, swatches):
    """Paints each patch into the colour atlas (rows up, RGB 0..1). `swatches` is {name: (u, v)}, as atlas.build has them."""
    if atlas.shape[0] != ATLAS:
        raise RuntimeError(f"cloth: the atlas is {atlas.shape[0]} px; the patches are laid out for {ATLAS}")
    tiles = _tiles()
    for swatch, (kind, x, y, size) in PATCHES.items():
        spec = KINDS[kind]
        u, v = swatches[swatch]
        colour = atlas[int(v * ATLAS), int(u * ATLAS)].copy()
        tint = _spread(tiles[kind][1], size)
        atlas[y:y + size, x:x + size] = np.clip(colour * (1.0 + 2.0 * spec["vary"] * spec["strength"] * tint[..., None]), 0.0, 1.0)
    _paint_boots(atlas, swatches)


def emboss(atlas):
    """Paints each patch's relief into the normal atlas (rows up, RGB 0..1, +u red and +v green)."""
    tiles = _tiles()
    for swatch, (kind, x, y, size) in PATCHES.items():
        spec = KINDS[kind]
        height = tiles[kind][0]
        across = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) / 2.0
        up = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) / 2.0
        slope = np.stack([-across, -up], axis=-1) * spec["depth"] * spec["strength"]
        steep = np.linalg.norm(slope, axis=-1, keepdims=True)
        slope = slope * np.minimum(1.0, 1.5 / np.maximum(steep, 1e-9))
        normal = np.concatenate([slope, np.ones_like(steep)], axis=-1)
        normal = normal / np.linalg.norm(normal, axis=-1, keepdims=True)
        tile = 0.5 + 0.5 * normal
        atlas[y:y + size, x:x + size] = np.stack([_spread(tile[..., c], size) for c in range(3)], axis=-1)
    _emboss_boots(atlas)


# The boots' stitching, as lines on that strip: (points, width in metres, closed), each point
# (metres from the rim, parts of a turn from the back). `BOOT_GRID` draws a ruled grid there
# instead, to see where on the boot a place on the strip is.
#
# They were modelled first, as ribbons laid on the boot by bearing and height, and these are
# the places those ribbons had (the flames by the same rule from their motifs). The thinnest are
# drawn a little wider than they were modelled: a line under three pixels wide is a smear.
def _both_ways(half, about):
    """A line drawn for half its length, and the rest of it: the same again on the other side of the turn `about`."""
    return list(half) + [(s, 2.0 * about - u) for s, u in list(half)[-2::-1]]


# The stitched pattern on each side of the shaft, as (bearing, height) on a unit square, one
# half; the other half mirrors it. A flame with a waved edge, and a leaf inside it.
BOOT_FLAME = ((0.0, 1.0), (0.16, 0.84), (0.46, 0.74), (0.40, 0.60), (0.80, 0.44), (0.62, 0.28), (0.30, 0.13), (0.0, 0.0))
BOOT_LEAF = ((0.0, 0.80), (0.20, 0.60), (0.24, 0.44), (0.14, 0.30), (0.0, 0.20))


def _motif(motif, side):
    """A motif on the side of the shaft, a quarter (or three quarters) of a turn from the back: from 45 mm below the rim to 221 mm."""
    half = [(0.221 - 0.176 * v, side - 0.074 * u) for u, v in motif]
    return half + [(s, 2.0 * side - u) for s, u in half[-2:0:-1]]


BOOT_STITCHING = (
    # Piping under the scalloped rim, and a second row of stitching under that.
    (_both_ways(((0.031, 0.0), (0.025, 0.083), (0.017, 0.167), (0.014, 0.25), (0.012, 0.333), (0.013, 0.414), (0.013, 0.5)), 0.5)[:-1], 0.0055, True),
    (_both_ways(((0.063, 0.0), (0.048, 0.083), (0.034, 0.168), (0.029, 0.25), (0.028, 0.333), (0.034, 0.414), (0.039, 0.5)), 0.5)[:-1], 0.0032, True),
    # The shaft's stitched flames, one on each side, a leaf inside each.
    (_motif(BOOT_FLAME, 0.25), 0.0036, True), (_motif(BOOT_LEAF, 0.25), 0.0032, True),
    (_motif(BOOT_FLAME, 0.75), 0.0036, True), (_motif(BOOT_LEAF, 0.75), 0.0032, True),
    # A seam down the front, and one down the back that runs on to the heel.
    (((0.049, 0.5), (0.241, 0.5)), 0.0032, False),
    (((0.072, 0.0), (0.324, 0.0)), 0.0032, False),
    # The heel counter: a stitched cup round the back of the heel, from one side of the ankle to the other.
    (_both_ways(((0.294, 0.247), (0.304, 0.195), (0.311, 0.152), (0.316, 0.120), (0.318, 0.088), (0.319, 0.058), (0.320, 0.029), (0.320, 0.0)), 0.0), 0.0036, False),
    (_both_ways(((0.289, 0.233), (0.298, 0.189), (0.304, 0.148), (0.308, 0.117), (0.311, 0.086), (0.311, 0.057), (0.313, 0.028), (0.313, 0.0)), 0.0), 0.0032, False),
    # The vamp: a stitched wing across the top of the foot, and a smaller one on the toe.
    (_both_ways(((0.434, 0.674), (0.450, 0.625), (0.464, 0.590), (0.475, 0.563), (0.484, 0.540), (0.491, 0.520), (0.494, 0.5)), 0.5), 0.0036, False),
    (_both_ways(((0.478, 0.596), (0.488, 0.578), (0.497, 0.561), (0.505, 0.544), (0.511, 0.531), (0.516, 0.516), (0.518, 0.5)), 0.5), 0.0032, False),
)
BOOT_GRID = bool(os.environ.get("CASS_BOOT_GRID"))
BOOT_THREAD = 0.0007            # how far the thread stands out of the leather (metres)


def _sample(tile, x, y):
    """A repeating tile (rows up) at pixel coordinates that need not be whole."""
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    rows, columns = tile.shape
    a, b = tile[y0 % rows, x0 % columns], tile[y0 % rows, (x0 + 1) % columns]
    c, d = tile[(y0 + 1) % rows, x0 % columns], tile[(y0 + 1) % rows, (x0 + 1) % columns]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def _boots():
    """The boots' strip: how much lighter or darker the leather is at each pixel, its relief in metres, how much of each
    pixel is thread and how much is in a seam's shadow, and the size of a pixel across and up, in metres."""
    width = int(round(BOOT_LENGTH * BOOT_ALONG)) + 2 * MARGIN
    height = int(round(BOOT_AROUND * (1.0 + 2.0 * BOOT_PAD)))
    along = (np.arange(width) + 0.5 - MARGIN) / BOOT_ALONG
    around = (np.arange(height) + 0.5) / BOOT_AROUND - BOOT_PAD
    table = np.array(BOOT_GIRTH)
    girth = np.interp(along, table[:, 0], table[:, 1])
    # The strip pulled to its real shape: metres along, and metres round from the front.
    x = np.broadcast_to(along[None, :], (height, width))
    y = (around[:, None] - 0.5) * girth[None, :]
    relief, tint = _tiles()["leather"]
    spec = KINDS["leather"]
    tint = _sample(tint, x * SCALE, y * SCALE) * 2.0 * spec["vary"] * spec["strength"]
    # The leather's wear, which the garments take from a picture of its own (build_wear): here
    # it is painted in, once round the boot and from end to end, so it meets itself at the slit.
    turn = (np.arange(height) - int(round(BOOT_PAD * BOOT_AROUND))) % BOOT_AROUND
    worn = _wear_noise(np.random.default_rng(1811), (BOOT_AROUND, width), width / BOOT_ALONG,
                       (width / BOOT_ALONG) / float(np.mean(table[:, 1])))[turn]
    tint = tint + (worn - 0.5) * 1.5 * spec["wear"][0]
    relief = _sample(relief, x * SCALE, y * SCALE) * spec["depth"] * spec["strength"] / SCALE
    thread, shadow = np.zeros((height, width)), np.zeros((height, width))
    lines = list(BOOT_STITCHING)
    if BOOT_GRID:
        lines = [([(s, u) for u in np.linspace(-BOOT_PAD, 1.0 + BOOT_PAD, 40)], 0.004 if abs(s * 10 - round(s * 10)) < 1e-6 else 0.0015, False)
                 for s in np.arange(0.0, BOOT_LENGTH, 0.02)]
        lines += [([(s, u) for s in np.linspace(0.0, BOOT_LENGTH, 60)], 0.004 if abs(u - 0.5) < 1e-6 else 0.0015, False)
                  for u in np.arange(0.0, 1.0, 0.125)]
    for points, thick, closed in lines:
        points = np.asarray(points, dtype=np.float64)
        if closed:
            points = np.vstack([points, points[:1]])
        # Finely enough that a line is straight between two points wherever the boot's girth changes.
        steps = np.maximum(1, np.ceil(np.linalg.norm(np.diff(points, axis=0) * (1.0, 0.3), axis=1) / 0.004).astype(int))
        dense = np.vstack([np.linspace(a, b, n, endpoint=False) for a, b, n in zip(points[:-1], points[1:], steps)] + [points[-1:]])
        for turn in (-1.0, 0.0, 1.0):
            px = dense[:, 0]
            py = (dense[:, 1] + turn - 0.5) * np.interp(px, table[:, 0], table[:, 1])
            reach = thick / 2.0 + 0.004
            columns = np.flatnonzero((along > px.min() - reach) & (along < px.max() + reach))
            if not len(columns):
                continue
            window = slice(columns[0], columns[-1] + 1)
            rows = np.flatnonzero((y[:, window].max(axis=1) > py.min() - reach) & (y[:, window].min(axis=1) < py.max() + reach))
            if not len(rows):
                continue
            strip = slice(rows[0], rows[-1] + 1)
            gx, gy = x[strip, window], y[strip, window]
            near = np.full(gx.shape, 9.0)
            for (ax, ay), (bx, by) in zip(zip(px[:-1], py[:-1]), zip(px[1:], py[1:])):
                ex, ey = bx - ax, by - ay
                t = np.clip(((gx - ax) * ex + (gy - ay) * ey) / max(ex * ex + ey * ey, 1e-12), 0.0, 1.0)
                near = np.minimum(near, np.hypot(gx - ax - ex * t, gy - ay - ey * t))
            soft = 0.6 / BOOT_ALONG
            thread[strip, window] = np.maximum(thread[strip, window], np.clip((thick / 2.0 - near) / (2.0 * soft) + 0.5, 0.0, 1.0)
                                               * np.sqrt(np.clip(1.0 - (near / (thick / 2.0 + soft)) ** 2, 0.0, 1.0)) ** 0.5)
            shadow[strip, window] = np.maximum(shadow[strip, window], np.clip(1.0 - (near - thick / 2.0) / 0.0025, 0.0, 1.0))
    relief = relief * (1.0 - thread) + thread * (relief.max() + BOOT_THREAD)
    return tint, relief, thread, shadow * (1.0 - thread), (1.0 / BOOT_ALONG, girth / BOOT_AROUND)


def _paint_boots(atlas, swatches):
    tint, _relief, thread, shadow, _size = _boots()
    colours = [atlas[int(swatches[name][1] * ATLAS), int(swatches[name][0] * ATLAS)].copy() for name in ("boot", "boot-stitch")]
    leather = colours[0] * (1.0 + tint[..., None]) * (1.0 - 0.22 * shadow[..., None])
    x, y = BOOT_AT
    atlas[y:y + tint.shape[0], x:x + tint.shape[1]] = np.clip(leather * (1.0 - thread[..., None]) + colours[1] * thread[..., None], 0.0, 1.0)


def _emboss_boots(atlas):
    _tint, relief, _thread, _shadow, (across, up) = _boots()
    slope = np.stack([-np.gradient(relief, axis=1) / across, -np.gradient(relief, axis=0) / up[None, :]], axis=-1)
    steep = np.linalg.norm(slope, axis=-1, keepdims=True)
    slope = slope * np.minimum(1.0, 1.5 / np.maximum(steep, 1e-9))
    normal = np.concatenate([slope, np.ones_like(steep)], axis=-1)
    normal = normal / np.linalg.norm(normal, axis=-1, keepdims=True)
    x, y = BOOT_AT
    atlas[y:y + relief.shape[0], x:x + relief.shape[1]] = 0.5 + 0.5 * normal


def _wear_noise(rng, shape, span, tall=1.0):
    """Cloudy unevenness, 0 to 1 about a half, over `shape` pixels that are `span` metres across: marks from 3 to 16 cm across.

    Nothing broader: a mark a hand wide on a garment a foot wide is a stain.
    """
    broad = _noise(rng, shape, span / 0.16, span / 0.07, tall)
    close = _noise(rng, shape, span / 0.07, span / 0.03, tall)
    return np.clip(0.5 + (broad - 0.5) * 0.6 + (close - 0.5) * 0.5, 0.0, 1.0)


def _save(pixels, name, path):
    """Writes (rows up, grey 0..1) as a picture."""
    rgba = np.ones(pixels.shape + (4,), dtype=np.float32)
    rgba[..., :3] = pixels[..., None]
    image = bpy.data.images.new(name, pixels.shape[1], pixels.shape[0], alpha=False)
    image.pixels.foreach_set(rgba.ravel())
    image.filepath_raw = str(path)
    image.file_format = "PNG"
    image.save()
    bpy.data.images.remove(image)


def build_wear(out_png):
    """Writes the wear: the picture of unevenness that cloth is multiplied by, grey about a half, which is no change."""
    _save(_wear_noise(np.random.default_rng(1777), (WEAR_SIZE, WEAR_SIZE), WEAR_SPAN), "cass-cloth-wear-bake", out_png)


def build_wear_mask(out_png):
    """Writes the mask of the wear: how much of it each place in the atlas takes, which is its kind of cloth's share on a patch and nothing anywhere else."""
    size = ATLAS // WEAR_MASK
    mask = np.zeros((size, size))
    for _swatch, (kind, x, y, patch) in PATCHES.items():
        mask[y // WEAR_MASK:-(-(y + patch) // WEAR_MASK), x // WEAR_MASK:-(-(x + patch) // WEAR_MASK)] = KINDS[kind]["wear"][0]
    _save(mask, "cass-atlas-wear-bake", out_png)


def _wear_uv(name, cloth, tall):
    """Where on the wear each face of a panel is: {`cloth`: [(n, 2) in metres]} laid whole, somewhere of its own, as parts of the picture."""
    points = np.vstack(cloth) / WEAR_SPAN * (1.0, 1.0 / tall)
    low, high = points.min(axis=0), points.max(axis=0)
    room = 1.0 - 2.0 * WEAR_EDGE
    scale = min(1.0, room / max(float((high - low).max()), 1e-9))
    if scale < 1.0:
        print(f"cloth: {name} is {(high - low).max() * WEAR_SPAN:.2f} m of cloth, more than the wear is across; it is laid on it {scale:.2f} times the size")
    rng = np.random.default_rng(zlib.crc32(name.encode("utf-8")))
    corner = WEAR_EDGE + rng.random(2) * (room - (high - low) * scale)
    return [corner + (np.asarray(face) / WEAR_SPAN * (1.0, 1.0 / tall) - low) * scale for face in cloth]


def boot_uv(along, around):
    """Where a point of a boot is in the atlas: `along` metres from the rim, `around` parts of a turn from the back (0.5 is the front)."""
    return ((BOOT_AT[0] + MARGIN + along * BOOT_ALONG) / ATLAS, (BOOT_AT[1] + (around + BOOT_PAD) * BOOT_AROUND) / ATLAS)


def patch_uv(swatch, cloth):
    """UVs for one face on a swatch's patch, or None if the face is too big for it. `cloth` is (n, 2): where each corner is on the cloth, in metres."""
    kind, x, y, size = PATCHES[swatch]
    repeat = np.array(KINDS[kind]["repeat"], dtype=np.float64)
    pixels = np.asarray(cloth, dtype=np.float64) * SCALE
    pixels = pixels - np.floor(pixels.min(axis=0) / repeat + 1e-9) * repeat
    if (pixels.max(axis=0) > size - 2 * MARGIN).any():
        return None
    return (np.array((x, y)) + MARGIN + pixels) / ATLAS


def _box(corners, normal):
    facing = int(np.argmax(np.abs(normal)))
    return corners[:, [(1, 2), (0, 2), (0, 1)][facing]]


# --- cutting out -------------------------------------------------------------------
#
# A pattern says how one garment's cloth of one kind is cut: `pieces(rest)` gives each face the
# number of the piece it belongs to (faces are also kept apart wherever the mesh is), `seams`
# is the slits, and `grain(piece)` is the direction, as the garment hangs, that is up on that
# piece's cloth. A slit is (piece, from, to, off): it runs through the biggest part of that
# piece, from the open edge whose middle `from(middle)` accepts to the one `to(middle)`
# accepts, by the shortest way that stays near where `off(points)` is 0 (metres off the line
# wanted). Everything is asked about the garment at rest, arms out; `grain` alone is as it hangs.

UP = np.array((0.0, 0.0, 1.0))


def _one_piece(rest):
    return np.zeros(len(rest.middles), dtype=np.int32)


def _top(rest, hung):
    """A top: the body, slit down each side from the armhole to the hem, and two sleeves, slit along the underside."""
    reach = rest.shoulder[0] + SLEEVE_FROM

    def pieces(rest):
        return np.where(rest.middles[:, 0] > reach, 1, np.where(rest.middles[:, 0] < -reach, 2, 0)).astype(np.int32)

    seams = []
    for piece, sign in ((1, 1.0), (2, -1.0)):
        def side(points, sign=sign):
            return np.abs(points[:, 1] - rest.axis_y) + np.where(points[:, 0] * sign > 0.0, 0.0, 1.0)

        def under(points, sign=sign):
            # Straight below the arm's axis.
            return np.abs(points[:, 1] - rest.shoulder[1]) + np.maximum(points[:, 2] - rest.shoulder[2], 0.0) * 4.0

        seams.append((0, lambda m, sign=sign: m[0] * sign > rest.shoulder[0] * 0.7, lambda m: abs(m[0]) < 0.05 and m[2] < rest.shoulder[2] - 0.15, side))
        seams.append((piece, lambda m, sign=sign: abs(m[0]) < reach + 0.08, lambda m, sign=sign: abs(m[0]) > reach + 0.15, under))
    along = hung.shoulder - hung.wrist
    along = along / np.linalg.norm(along)
    return pieces, seams, lambda piece: UP if piece == 0 else along * ((1.0, 1.0, 1.0) if piece == 1 else (-1.0, 1.0, 1.0))


def _layer(rest, hung):
    """An open vest: slit over the top of each shoulder, from the armhole to the neck, and it lies flat."""
    def strap(points):
        return np.abs(points[:, 1] - rest.shoulder[1]) * 0.5

    seams = [(0, lambda m, sign=sign: m[0] * sign > 0.07 and abs(m[2] - rest.shoulder[2]) < 0.09, lambda m: abs(m[0]) < 0.05, strap)
             for sign in (1.0, -1.0)]
    return _one_piece, seams, lambda piece: UP


def _legs(rest, hung):
    """Shorts: slit up the inside of one leg and down the other. What is left goes all the way round, and is slit down the back like anything that does."""
    def inside(points):
        return np.abs(points[:, 1] - rest.hips_y) * 0.3

    return _one_piece, [(0, lambda m: m[0] > 0.03 and m[2] < rest.hips_z, lambda m: m[0] < -0.03 and m[2] < rest.hips_z, inside)], lambda piece: UP


def _formed(rest, hung):
    """Something stiff with edges (the hat): a piece to each smooth side, and one that goes all the way round is slit down the back."""
    return _one_piece, "back", lambda piece: UP


PATTERNS = {
    ("Outfit_Sweater", "knit"): _top,
    ("Outfit_Vest", "suede"): _layer,
    ("Outfit_Vest", "cotton"): _formed,
    ("Outfit_Hat", "felt"): _formed,
    ("Outfit_Hat", "leather"): _formed,
    ("Outfit_Shorts", "denim"): _legs,
}


class _Garment:
    """The faces of one object that are one kind of cloth, and how they are joined."""

    def __init__(self, mesh, faces, co):
        self.faces = list(faces)
        self.index = {face: number for number, face in enumerate(self.faces)}
        self.corners = [list(mesh.polygons[face].vertices) for face in self.faces]
        self.middles = np.array([co[c].mean(axis=0) for c in self.corners])
        self.co = co
        # Each edge of the cloth, by its two vertices, and the faces (numbered within the cloth) on it.
        self.edges = {}
        for number, corners in enumerate(self.corners):
            for a, b in zip(corners, corners[1:] + corners[:1]):
                self.edges.setdefault((min(a, b), max(a, b)), []).append(number)

    def parts(self, pieces, seams):
        """Splits the faces into connected parts: joined across an edge two of them share, unless it is a seam or they are of different pieces."""
        parent = list(range(len(self.faces)))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for edge, faces in self.edges.items():
            if len(faces) == 2 and edge not in seams and pieces[faces[0]] == pieces[faces[1]]:
                parent[find(faces[0])] = find(faces[1])
        return np.array([find(i) for i in range(len(self.faces))])

    def rims(self, members, seams=()):
        """The open edges of a set of faces (numbered within the cloth), as loops of vertices. A slit joins the edges it runs between into one."""
        inside = set(members)
        near = {}
        for (a, b), faces in self.edges.items():
            count = sum(face in inside for face in faces)
            if count == 1 or (count == 2 and (a, b) in seams):
                near.setdefault(a, []).append(b)
                near.setdefault(b, []).append(a)
        seen, loops = set(), []
        for start in near:
            if start in seen:
                continue
            stack, loop = [start], []
            seen.add(start)
            while stack:
                vertex = stack.pop()
                loop.append(vertex)
                for other in near[vertex]:
                    if other not in seen:
                        seen.add(other)
                        stack.append(other)
            loops.append(loop)
        return loops

    def slit(self, members, start, end, off):
        """The edges of the cheapest way from the vertices `start` to any of `end`, through the faces `members`."""
        inside = set(members)
        near = {}
        for (a, b), faces in self.edges.items():
            if any(face in inside for face in faces):
                middle = (self.co[a] + self.co[b]) / 2.0
                cost = float(np.linalg.norm(self.co[a] - self.co[b]) * (1.0 + (off(middle[None, :])[0] / SEAM_STRAY) ** 2))
                near.setdefault(a, []).append((b, cost))
                near.setdefault(b, []).append((a, cost))
        end = set(end)
        # Starting or ending off the line costs as much as wandering that far along it would.
        stray = lambda vertex: float(off(self.co[vertex][None, :])[0]) * 4.0
        best = {vertex: stray(vertex) for vertex in start if vertex in near}
        came = {}
        heap = [(cost, vertex) for vertex, cost in best.items()]
        heapq.heapify(heap)
        found, found_cost = None, math.inf
        while heap:
            cost, vertex = heapq.heappop(heap)
            if cost > best.get(vertex, math.inf) or cost >= found_cost:
                continue
            if vertex in end and cost + stray(vertex) < found_cost:
                found, found_cost = vertex, cost + stray(vertex)
            for other, step in near[vertex]:
                if cost + step < best.get(other, math.inf):
                    best[other] = cost + step
                    came[other] = vertex
                    heapq.heappush(heap, (cost + step, other))
        if found is None:
            return set()
        edges = set()
        while found in came:
            edges.add((min(found, came[found]), max(found, came[found])))
            found = came[found]
        return edges


def _hung(objects, armature):
    """Each object's vertices with the arms let down, and where the left shoulder and wrist are then."""
    for side, sign in (("L", 1.0), ("R", -1.0)):
        bone = armature.pose.bones[f"UpperArm.{side}"]
        rest = bone.bone.matrix_local
        pivot = Matrix.Translation(rest.translation)
        bone.matrix_basis = rest.inverted() @ pivot @ Matrix.Rotation(math.radians(sign * LAID_ARMS), 4, "Y") @ pivot.inverted() @ rest
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    hung = {}
    for obj in objects:
        evaluated = obj.evaluated_get(graph)
        mesh = evaluated.to_mesh()
        if len(mesh.vertices) != len(obj.data.vertices):
            raise RuntimeError(f"cloth: {obj.name} has a modifier that changes its mesh; it cannot be laid on its cloth as it hangs")
        hung[obj.name] = common.coords(mesh)
        evaluated.to_mesh_clear()
    joints = {name: np.array(armature.pose.bones[name].head) for name in ("UpperArm.L", "Hand.L")}
    for side in "LR":
        armature.pose.bones[f"UpperArm.{side}"].matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    return hung, joints


def _flatten(obj, co, faces, seams):
    """Blender's unwrap of some faces of an object, with its vertices at `co` and the edges in `seams` cut. Returns each corner's place, (loops, 2)."""
    mesh = obj.data.copy()
    mesh.vertices.foreach_set("co", np.asarray(co, dtype=np.float32).ravel())
    layer = mesh.uv_layers.new(name="flat", do_init=False)
    mesh.uv_layers.active = layer
    work = bpy.data.objects.new("cloth-flat", mesh)
    bpy.context.scene.collection.objects.link(work)
    try:
        common.activate(work)
        bpy.ops.object.mode_set(mode="EDIT")
        bm = bmesh.from_edit_mesh(mesh)
        bm.faces.ensure_lookup_table()
        chosen = set(faces)
        # Everything off first: turning a face off turns its corners off, and a chosen face next
        # to it would go with them.
        for face in bm.faces:
            face.hide_set(False)
            face.select_set(False)
        for face in bm.faces:
            if face.index in chosen:
                face.select_set(True)
        for edge in bm.edges:
            a, b = edge.verts[0].index, edge.verts[1].index
            edge.seam = (min(a, b), max(a, b)) in seams
        bmesh.update_edit_mesh(mesh)
        try:
            bpy.ops.uv.unwrap(method="MINIMUM_STRETCH", fill_holes=False, correct_aspect=False, margin=0.0)
        except TypeError:
            bpy.ops.uv.unwrap(method="ANGLE_BASED", fill_holes=False, correct_aspect=False, margin=0.0)
        bpy.ops.object.mode_set(mode="OBJECT")
        return common.get_uv(mesh, "flat")
    finally:
        if bpy.context.object is work and work.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        bpy.data.objects.remove(work)
        bpy.data.meshes.remove(mesh)


def _true(corners, flat, grain):
    """A flattened part brought to its real size and turned so `grain` is up. `corners` is each face's (n, 3) as it hangs, `flat` its (n, 2).

    Returns the faces' new (n, 2)s, in metres, and how much the flattening
    stretched the cloth: the 5th and 95th percentile of flat length over
    real length, over the faces' edges.
    """
    real = flat_area = 0.0
    turn = np.zeros(2)
    ratios = []
    for points, uv in zip(corners, flat):
        for k in range(1, len(points) - 1):
            e1, e2 = points[k] - points[0], points[k + 1] - points[0]
            d1, d2 = uv[k] - uv[0], uv[k + 1] - uv[0]
            normal = np.cross(e1, e2)
            area = np.linalg.norm(normal) / 2.0
            if area < 1e-12:
                continue
            real += area
            flat_area += abs(d1[0] * d2[1] - d1[1] * d2[0]) / 2.0
            # The grain, laid in the face's plane, as a sum of the face's two edges, and what that sum is when flat.
            lying = grain - normal * (grain @ normal) / (normal @ normal)
            if np.linalg.norm(lying) < 0.2:
                continue
            a, b = np.linalg.lstsq(np.stack([e1, e2], axis=1), lying, rcond=None)[0]
            drawn = a * d1 + b * d2
            if np.linalg.norm(drawn) > 1e-12:
                turn += drawn / np.linalg.norm(drawn) * area
        ring = np.roll(np.arange(len(points)), -1)
        ratios.append((np.linalg.norm(uv[ring] - uv, axis=1), np.linalg.norm(points[ring] - points, axis=1)))
    if flat_area < 1e-15 or real < 1e-12:
        return None, (0.0, 0.0)
    size = math.sqrt(real / flat_area)
    angle = math.atan2(turn[0], turn[1]) if np.linalg.norm(turn) > 1e-9 else 0.0
    c, s = math.cos(angle), math.sin(angle)
    rotation = np.array(((c, -s), (s, c))) * size
    drawn, actual = np.concatenate([d for d, _ in ratios]) * size, np.concatenate([a for _, a in ratios])
    kept = actual > 1e-6
    stretch = np.percentile(drawn[kept] / actual[kept], (5, 95)) if kept.any() else (0.0, 0.0)
    return [uv @ rotation.T for uv in flat], tuple(stretch)


def _wears(uv, swatch, centre):
    """Whether a face whose first corner's UV is `uv` is of a swatch: on its flat colour, or already on its patch."""
    if np.abs(uv - centre).max() < 1e-5:
        return True
    _kind, x, y, size = PATCHES[swatch]
    return x <= uv[0] * ATLAS <= x + size and y <= uv[1] * ATLAS <= y + size


def wear(objects, swatches, armature):
    """Gives the faces of each garment in WORN coordinates on their cloth's patch. `swatches` is {name: (u, v)}."""
    by_name = {obj.name: obj for obj in objects}
    worn = [by_name[name] for name in dict.fromkeys(name for name, _swatch, _kind in WORN) if name in by_name]
    if not worn:
        return
    hung, joints = _hung(worn, armature)
    hips = np.array(rig.head_of(armature, "Hips"))
    at_rest = dict(shoulder=np.array(rig.head_of(armature, "UpperArm.L")), wrist=np.array(rig.head_of(armature, "Hand.L")),
                   axis_y=rig.head_of(armature, "Chest")[1] + 0.004, hips_y=hips[1], hips_z=hips[2])
    as_hung = dict(shoulder=joints["UpperArm.L"], wrist=joints["Hand.L"])

    for obj in worn:
        mesh = obj.data
        uv = common.get_uv(mesh, cass_spec.UV_PALETTE)
        tile_uv = common.get_uv(mesh, cass_spec.UV_TILE)
        co = common.coords(mesh)
        for kind in dict.fromkeys(kind for name, _swatch, kind in WORN if name == obj.name):
            names = [swatch for name, swatch, k in WORN if name == obj.name and k == kind]
            of = {}
            for polygon in mesh.polygons:
                for swatch in names:
                    if _wears(uv[polygon.loop_start], swatch, swatches[swatch]):
                        of[polygon.index] = swatch
                        break
            if not of:
                continue
            rest = _Garment(mesh, of, co)
            rest.__dict__.update(at_rest)
            hanging = _Garment(mesh, of, hung[obj.name])
            hanging.__dict__.update(as_hung)
            pieces_of, slits, grain = PATTERNS[(obj.name, kind)](rest, hanging)
            pieces = pieces_of(rest)

            # Seams: where the cloth turns sharply, if the pattern is of a formed thing, and its slits.
            seams = set()
            if slits == "back":
                normals = np.array([np.array(mesh.polygons[face].normal) for face in rest.faces])
                for edge, faces in rest.edges.items():
                    if len(faces) == 2 and normals[faces[0]] @ normals[faces[1]] < math.cos(math.radians(SHARP)):
                        seams.add(edge)
            parts = rest.parts(pieces, seams)
            biggest = {}
            for part in np.unique(parts):
                members = np.flatnonzero(parts == part)
                piece = int(pieces[members[0]])
                if len(members) > len(biggest.get(piece, ())):
                    biggest[piece] = members
            if slits == "back":
                # Whatever goes all the way round has two open edges: slit it from one to the other, behind.
                middle_x = float(co[:, 0].mean())
                behind = lambda points: np.abs(points[:, 0] - middle_x) + np.where(points[:, 1] > co[:, 1].mean(), 0.0, 1.0)
                for part in np.unique(parts):
                    members = np.flatnonzero(parts == part)
                    loops = sorted(rest.rims(members), key=len, reverse=True)
                    if len(loops) == 2:
                        seams |= rest.slit(members, loops[0], loops[1], behind)
            else:
                for piece, start, end, off in slits:
                    members = biggest.get(piece)
                    if members is None:
                        continue
                    loops = rest.rims(members)
                    middles = [co[loop].mean(axis=0) for loop in loops]
                    begin = [v for loop, m in zip(loops, middles) if start(m) for v in loop]
                    finish = [v for loop, m in zip(loops, middles) if end(m) and not start(m) for v in loop]
                    made = rest.slit(members, begin, finish, off) if begin and finish else set()
                    if not made:
                        print(f"cloth: {obj.name}: a seam of the {kind} found no way from one edge to the other; that piece is laid uncut")
                    seams |= made
            # Different pieces are kept apart whatever joins them.
            for edge, faces in rest.edges.items():
                if len(faces) == 2 and pieces[faces[0]] != pieces[faces[1]]:
                    seams.add(edge)
            parts = rest.parts(pieces, seams)
            # Whatever still goes all the way round (a band, a turned-up hem) is slit too, behind
            # or on the inside, wherever that is shortest.
            for part in np.unique(parts):
                members = np.flatnonzero(parts == part)
                loops = sorted(rest.rims(members, seams), key=len, reverse=True)
                if len(members) > 2 and len(loops) == 2:
                    seams |= rest.slit(members, loops[0], loops[1], lambda points: np.maximum(co[:, 1].mean() - points[:, 1], 0.0) * 0.2)

            flat = _flatten(obj, hung[obj.name], rest.faces, seams)
            laid, too_big, low, high = {}, {swatch: 0 for swatch in names}, 9.0, 0.0
            worn_at = {}
            for part in np.unique(parts):
                members = np.flatnonzero(parts == part)
                loops = [list(mesh.polygons[rest.faces[m]].loop_indices) for m in members]
                closed = len(members) > 2 and not rest.rims(members, seams)
                trued = None
                if not closed:
                    trued, stretch = _true([hanging.co[hanging.corners[m]] for m in members], [flat[l] for l in loops],
                                           np.asarray(grain(int(pieces[members[0]])), dtype=np.float64))
                    if trued is not None and len(members) > 2 and (stretch[0] < 0.4 or stretch[1] > 2.5):
                        print(f"cloth: {obj.name}: a part of the {kind} ({len(members)} faces, {len(rest.rims(members, seams))} open edge(s)) "
                              f"would not flatten (stretched {stretch[0]:.2f} to {stretch[1]:.2f} times); it is laid on from its sides")
                        trued = None
                if trued is None:
                    trued = [_box(co[rest.corners[m]], np.array(mesh.polygons[rest.faces[m]].normal)) for m in members]
                elif len(members) > 20:
                    low, high = min(low, stretch[0]), max(high, stretch[1])
                on_wear = _wear_uv(f"{obj.name}/{kind}/{int(part)}", trued, KINDS[kind]["wear"][1])
                for m, face_loops, cloth, place in zip(members, loops, trued, on_wear):
                    swatch = of[rest.faces[m]]
                    found = patch_uv(swatch, cloth)
                    if found is None:
                        too_big[swatch] += 1
                    else:
                        laid[rest.faces[m]] = (face_loops, found)
                        worn_at[rest.faces[m]] = place
            for swatch in names:
                faces = [face for face in laid if of[face] == swatch]
                count = len(faces) + too_big[swatch]
                if not count:
                    continue
                if too_big[swatch] > ALL_OR_NOTHING * count:
                    print(f"cloth: {obj.name} stays flat {swatch}: {too_big[swatch]} of its {count} faces are too big for a patch of {kind}")
                    for face in faces:
                        del laid[face]
                        del worn_at[face]
                    continue
                print(f"cloth: {obj.name} wears {kind} on {len(faces)} faces of {swatch}"
                      + (f", {too_big[swatch]} too big and left flat" if too_big[swatch] else ""))
            for face, (face_loops, found) in laid.items():
                uv[face_loops] = found
                # Which tile a face is on is the whole part of these, and stays.
                tile_uv[face_loops] = np.floor(tile_uv[face_loops]) + worn_at[face]
            print(f"cloth: {obj.name}: the {kind} is cut in {len(np.unique(parts))} parts with {len(seams)} edges of seam; "
                  + (f"flattening stretches it between {low:.2f} and {high:.2f} times" if low <= high
                     else "none of them flattens, and all are laid flat from their sides"))
        common.set_uv(mesh, cass_spec.UV_PALETTE, uv)
        common.set_uv(mesh, cass_spec.UV_TILE, tile_uv)
