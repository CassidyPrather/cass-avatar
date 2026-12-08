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

How a face is laid on its cloth:

    round   round the body: across is the bearing from the body's axis,
            a whole number of repeats to the turn, and up is up. Over the
            shoulders, where the cloth lies flat, up is towards the neck.
    top     the same, and each sleeve round the arm's own axis, which
            leaves a seam at the dropped shoulder, where a sleeve is set in.
    box     flat from whichever side the face most nearly faces. The
            pattern does not line up from one side to the next, which a
            grain does not show.
"""

import math

import numpy as np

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
    (0, 812, 196, ("sweater", "sweater-shade", "boot", "boot-shade", "hat")),
    (0, 1008, 180, ("hat-shade", "hat-band", "bandana", "bandana-shade")),
    (1024, 1024, 164, ("vest", "vest-shade", "denim", "denim-shade")),
)
FREE = ((0, 812, 1024, 1188), (1024, 1024, 2048, 1188))     # the rectangles the rows have to stay in (x0, y0, x1, y1)
SOFT, BOLD = 1.0, 2.0
TORSO = (0.140, 0.096)          # half the width and half the depth of the body's tube, where `round` takes up to be up
ROUND_BODY = 0.118              # the radius a turn round the body is counted at
ROUND_ARM = 0.052               # and round a sleeve
SLEEVE_FROM = 0.025             # how far outside the shoulder joint the sleeve is set in
ALL_OR_NOTHING = 0.10           # if more of a garment's faces than this are too big for the patch, it stays flat


def _noise(rng, shape, low, high):
    """Noise that repeats over `shape`, with between `low` and `high` cycles to the repeat, 0 to 1."""
    fy, fx = np.fft.fftfreq(shape[0]) * shape[0], np.fft.fftfreq(shape[1]) * shape[1]
    r = np.hypot(*np.meshgrid(fx, fy))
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
    nap = _noise(rng, shape, 6, 32)
    brushed = _noise(rng, shape, 1, 3)
    return 0.5 + (nap - 0.5) * 0.9, 0.5 + (brushed - 0.5) * 0.8 + (nap - 0.5) * 0.7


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
    return height, 0.5 + (height - 0.75) * 0.35 + (_noise(rng, shape, 1, 3) - 0.5) * 0.9


def _felt(rng, shape):
    fibre = _noise(rng, shape, 5, 24)
    return fibre, 0.5 + (_noise(rng, shape, 1, 3) - 0.5) * 0.5 + (fibre - 0.5) * 0.7


def _denim(rng, shape, lines=8):
    """Twill: fine diagonal ribs, and the uneven yarn showing as streaks."""
    u, v = _grid(shape)
    twill = 0.5 + 0.5 * np.sin(2.0 * math.pi * lines * (u + v))
    height = twill * 0.8 + _noise(rng, shape, 1, 12) * 0.2
    return height, 0.5 + (twill - 0.5) * 0.5 + (_noise(rng, shape, 1, 3) - 0.5) * 1.0


def _cotton(rng, shape, threads=8):
    """Plain weave: each thread over one and under the next."""
    u, v = _grid(shape)
    weave = np.clip(0.5 + 0.5 * np.sin(2.0 * math.pi * threads * u) * np.sin(2.0 * math.pi * threads * v), 0.0, 1.0)
    return weave, 0.5 + (weave - 0.5) * 0.4 + (_noise(rng, shape, 1, 3) - 0.5) * 0.8


# kind: its pattern; the size of one repeat in pixels (across, up); how much lighter and darker
# than the swatch it goes; how deep its relief is, in pixels; and how strongly it is drawn (SOFT
# or BOLD: bold doubles both).
KINDS = {
    "knit": dict(make=_knit, repeat=(32, 24), vary=0.10, depth=2.5, strength=SOFT),
    "felt": dict(make=_felt, repeat=(64, 64), vary=0.10, depth=2.0, strength=SOFT),
    "leather": dict(make=_leather, repeat=(64, 64), vary=0.10, depth=1.2, strength=SOFT),
    "suede": dict(make=_suede, repeat=(64, 64), vary=0.10, depth=2.0, strength=SOFT),
    "denim": dict(make=_denim, repeat=(48, 48), vary=0.10, depth=1.2, strength=SOFT),
    "cotton": dict(make=_cotton, repeat=(40, 40), vary=0.10, depth=0.6, strength=BOLD),
}

# What wears what: (object, swatch, kind, how it is laid on). The neckerchief is part of the
# vest's object. The badge's plate, which is the hat band's colour, is not leather.
WORN = (
    ("Outfit_Sweater", "sweater", "knit", "top"),
    ("Outfit_Sweater", "sweater-shade", "knit", "top"),
    ("Outfit_Vest", "vest", "suede", "round"),
    ("Outfit_Vest", "vest-shade", "suede", "round"),
    ("Outfit_Vest", "bandana", "cotton", "box"),
    ("Outfit_Vest", "bandana-shade", "cotton", "box"),
    ("Outfit_Boots", "boot", "leather", "box"),
    ("Outfit_Boots", "boot-shade", "leather", "box"),
    ("Outfit_Hat", "hat", "felt", "box"),
    ("Outfit_Hat", "hat-shade", "felt", "box"),
    ("Outfit_Hat", "hat-band", "leather", "box"),
    ("Outfit_Shorts", "denim", "denim", "legs"),
    ("Outfit_Shorts", "denim-shade", "denim", "legs"),
)


def _layout():
    """Where each swatch's patch is in the atlas: {swatch: (kind, x0, y0, size)}."""
    kinds = {}
    for _name, swatch, kind, _lay in WORN:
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


def patch_uv(swatch, cloth):
    """UVs for one face on a swatch's patch, or None if the face is too big for it. `cloth` is (n, 2): where each corner is on the cloth, in metres."""
    kind, x, y, size = PATCHES[swatch]
    repeat = np.array(KINDS[kind]["repeat"], dtype=np.float64)
    pixels = np.asarray(cloth, dtype=np.float64) * SCALE
    pixels = pixels - np.floor(pixels.min(axis=0) / repeat + 1e-9) * repeat
    if (pixels.max(axis=0) > size - 2 * MARGIN).any():
        return None
    return (np.array((x, y)) + MARGIN + pixels) / ATLAS


def _turns(radius, kind):
    """How many repeats of a kind go round a turn of that radius: a whole number, so the cloth has no seam."""
    return max(1, round(2.0 * math.pi * radius * SCALE / KINDS[kind]["repeat"][0]))


def _unwound(angles):
    """Angles (radians) of one face's corners, each within half a turn of the first."""
    return angles[0] + (angles - angles[0] + math.pi) % (2.0 * math.pi) - math.pi


def _round(corners, kind, axis_y, shoulders):
    bearing = _unwound(np.arctan2(corners[:, 0], -(corners[:, 1] - axis_y)))
    across = bearing / (2.0 * math.pi) * _turns(ROUND_BODY, kind) * KINDS[kind]["repeat"][0] / SCALE
    up = corners[:, 2].copy()
    if shoulders:
        inside = np.hypot(corners[:, 0] / TORSO[0], (corners[:, 1] - axis_y) / TORSO[1])
        up += (1.0 - np.minimum(inside, 1.0)) * ROUND_BODY
    return np.stack([across, up], axis=1)


def _sleeve(corners, kind, shoulder, wrist):
    along = (wrist - shoulder) / np.linalg.norm(wrist - shoulder)
    out = corners - shoulder
    reach = out @ along
    radial = out - reach[:, None] * along
    fore = np.cross(along, (0.0, 0.0, 1.0))
    angle = _unwound(np.arctan2(radial @ fore, radial[:, 2]))
    across = angle / (2.0 * math.pi) * _turns(ROUND_ARM, kind) * KINDS[kind]["repeat"][0] / SCALE
    return np.stack([across, -reach], axis=1)


def _box(corners, normal):
    facing = int(np.argmax(np.abs(normal)))
    return corners[:, [(1, 2), (0, 2), (0, 1)][facing]]


def wear(objects, swatches, armature):
    """Gives the faces of each garment in WORN coordinates on their cloth's patch. `swatches` is {name: (u, v)}."""
    shoulder = np.array(rig.head_of(armature, "UpperArm.L"))
    wrist = np.array(rig.head_of(armature, "Hand.L"))
    axis_y = rig.head_of(armature, "Chest")[1] + 0.004
    by_name = {obj.name: obj for obj in objects}
    for name, swatch, kind, lay in WORN:
        obj = by_name.get(name)
        if obj is None:
            continue
        mesh = obj.data
        uv = common.get_uv(mesh, cass_spec.UV_PALETTE)
        co = common.coords(mesh)
        laid, flat = {}, 0
        for polygon in mesh.polygons:
            loops = list(polygon.loop_indices)
            if np.abs(uv[loops[0]] - swatches[swatch]).max() > 1e-5:
                continue
            corners = co[list(polygon.vertices)]
            middle = corners.mean(axis=0)
            if lay == "box":
                cloth = _box(corners, np.array(polygon.normal))
            elif lay == "top" and abs(middle[0]) > shoulder[0] + SLEEVE_FROM:
                side = np.array((math.copysign(1.0, middle[0]), 1.0, 1.0))
                cloth = _sleeve(corners, kind, shoulder * side, wrist * side)
            else:
                cloth = _round(corners, kind, axis_y, shoulders=lay != "legs")
            found = patch_uv(swatch, cloth)
            if found is None:
                flat += 1
            else:
                laid[polygon.index] = (loops, found)
        if not laid and not flat:
            continue
        if flat > ALL_OR_NOTHING * (len(laid) + flat):
            print(f"cloth: {name} stays flat {swatch}: {flat} of its {len(laid) + flat} faces are too big for a patch of {kind}")
            continue
        for loops, found in laid.values():
            uv[loops] = found
        common.set_uv(mesh, cass_spec.UV_PALETTE, uv)
        print(f"cloth: {name} wears {kind} on {len(laid)} faces of {swatch}" + (f", {flat} too big and left flat" if flat else ""))
