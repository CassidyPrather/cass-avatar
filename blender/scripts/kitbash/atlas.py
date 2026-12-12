"""Bakes the avatar's one texture: the painted face beside the flat swatches.

Layout of Textures/cass-atlas.png (UV space, origin bottom-left):

    v 0.58 .. 1.00   the face. Two rectangles of the Akane face texture, each laid here at
                     its own scale (FACE_MAPS): the part with the skin, the mouth, the lashes
                     and the brows on the left, and the pair of irises, drawn larger, on the
                     right. `face_uv` takes a UV of the source to its place here. Irises,
                     lashes and brows are recoloured on the way.
    u, v < 0.25      the palette (Textures/cass-palette.png) at four times its size;
                     a swatch's UV here is its palette UV divided by PALETTE_SHRINK.

    u < 0.50, v 0.256 .. 0.397     a patch of blue gingham for the skirt (GINGHAM_RECT). Faces are
                                  laid on it one at a time by `gingham_uv`: the pattern repeats,
                                  so a face may be moved a whole number of checks to fit, and the
                                  patch only has to be as big as the biggest face.

The rest is filled with the skin colour and is free for painted detail later.

    u 0.50 .. 1.00, v 0 .. 0.50   skin colour; the full-level body keeps its own UVs here,
    u 0.25 .. 0.50, v 0 .. 0.25   and the lite-level body here (BODY_REGIONS). Flat in
                                  colour, but the normal atlas has the body's normal map.

A second texture, cass-atlas-normal.png, has the same layout: each body
level's normal map in its region and a flat normal everywhere else, the face
included. Akane has no normal map for its face; it is drawn to be lit as it
is modelled.
The `skin` swatch is not taken from the palette: it is the face texture's
own skin tone, so the flat-coloured body and the painted head match.
"""

import json
import tomllib

import bpy
import numpy as np

from . import cloth

SIZE = 2048
FACE_STRIP_V = 0.58
# The parts of the face texture that are used: a rectangle of the source's UV space
# (u0, v0, u1, v1), where its corner goes in the atlas, and how much smaller it is drawn there
# in UV terms. The source is 4096 px and the atlas 2048, so the face is at a third of its
# resolution and the irises at just under half of theirs.
FACE_MAPS = {
    "face": ((0.0, 0.44, 1.0, 1.0), (0.0, FACE_STRIP_V), 0.6875),
    "eyes": ((0.335, 0.022, 0.665, 0.274), (0.695, 0.585), 0.90),
}
FACE_BACKGROUND = 33.0 / 255.0   # the grey the source leaves between its islands
FACE_PADDING = 16                # how many pixels of each island's own edge colour replace that grey around it
PALETTE_SHRINK = 4.0
# The masks that say where the atlas is the face are half the atlas's size: they mark regions.
FACE_MASK_SIZE = 1024
# Where each body level's own UV square sits in the atlas: (u, v) of its corner, and its size.
BODY_REGIONS = {"full": (0.5, 0.0, 0.5), "lite": (0.25, 0.0, 0.25)}

# The skirt's gingham. The patch, in pixels (x0, y0, x1, y1; rows count up from the bottom);
# the size of one repeat (a blue stripe and a white one); how many pixels a metre of cloth
# covers; the room left round the part of the patch that faces use, so that filtering and
# mip-mapping find more of the same pattern beyond a face's edge; and the colours of a check
# that no stripe, one stripe and two stripes cross.
GINGHAM_RECT = (8, 524, 1016, 812)
GINGHAM_PERIOD = 32
GINGHAM_SCALE = 1600.0
GINGHAM_MARGIN = 16
GINGHAM_COLOURS = ((0.955, 0.968, 1.0), (0.640, 0.765, 0.940), (0.365, 0.553, 0.812))

# What the source's red eyes and dark red lashes and brows become. The irises keep their own
# drawing: every hue is mirrored about a point that puts the source's red at EYE_HUE, so its
# orange glow comes out a lighter, greener blue instead of a violet.
EYE_HUE = 0.605
EYE_SATURATION = 0.80
EYE_VALUE = 0.72                               # an exponent: under 1 lightens the source's dark reds
# In the source's UV space: the strips the lashes and the creases of the eyelids are drawn in, and the brows'.
LASH_RECTS = ((0.0, 0.52, 0.295, 0.661), (0.705, 0.52, 1.0, 0.661))
BROW_RECTS = ((0.0, 0.661, 0.295, 0.712), (0.705, 0.661, 1.0, 0.712))
BROW_COLOUR = (0.62, 0.44, 0.20)
LASH_COLOUR = (0.30, 0.18, 0.10)


def _load(path):
    image = bpy.data.images.load(str(path), check_existing=False)
    width, height = image.size
    pixels = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    bpy.data.images.remove(image)
    return pixels.reshape(height, width, 4).astype(np.float64)


def _rgb_to_hsv(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    high, low = rgb.max(axis=-1), rgb.min(axis=-1)
    span = high - low
    safe = np.where(span == 0, 1.0, span)
    hue = np.where(high == r, ((g - b) / safe) % 6.0, np.where(high == g, (b - r) / safe + 2.0, (r - g) / safe + 4.0)) / 6.0
    hue = np.where(span == 0, 0.0, hue)
    saturation = np.where(high == 0, 0.0, span / np.where(high == 0, 1.0, high))
    return np.stack([hue, saturation, high], axis=-1)


def _hsv_to_rgb(hsv):
    h, s, v = hsv[..., 0] * 6.0, hsv[..., 1], hsv[..., 2]
    i = np.floor(h).astype(int) % 6
    f = h - np.floor(h)
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    choices = [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)]
    out = np.zeros(hsv.shape)
    for index, (r, g, b) in enumerate(choices):
        mask = i == index
        out[..., 0][mask], out[..., 1][mask], out[..., 2][mask] = r[mask], g[mask], b[mask]
    return out


def _rows(v0, v1):
    return slice(int(round(v0 * SIZE)), int(round(v1 * SIZE)))


def _window(rect):
    u0, v0, u1, v1 = rect
    return _rows(v0, v1), slice(int(round(u0 * SIZE)), int(round(u1 * SIZE)))


def _blue_eyes(rgb):
    hsv = _rgb_to_hsv(rgb)
    hue = np.where(hsv[..., 0] > 0.5, hsv[..., 0] - 1.0, hsv[..., 0])
    hsv[..., 0] = (EYE_HUE - hue) % 1.0
    hsv[..., 1] = np.clip(hsv[..., 1] * EYE_SATURATION, 0.0, 1.0)
    hsv[..., 2] = np.clip(hsv[..., 2], 0.0, 1.0) ** EYE_VALUE
    return _hsv_to_rgb(hsv)


def _retint(rgb, colour):
    """Recolours the red-brown line art in a window, keeping its own light and dark."""
    hsv = _rgb_to_hsv(rgb)
    line = (hsv[..., 1] > 0.35) & ((hsv[..., 0] < 0.09) | (hsv[..., 0] > 0.95))
    if not line.any():
        return rgb
    luminance = rgb @ np.array([0.299, 0.587, 0.114])
    reference = np.median(luminance[line])
    shade = np.clip(luminance / reference, 0.0, 1.6)[..., None]
    out = rgb.copy()
    out[line] = np.clip(np.array(colour) * shade, 0.0, 1.0)[line]
    return out


def _resample(image, rect, height, width):
    """Bilinear sample of `image` (rows bottom-up) over a UV rect, onto a height x width grid."""
    u0, v0, u1, v1 = rect
    xs = (u0 + (np.arange(width) + 0.5) / width * (u1 - u0)) * image.shape[1] - 0.5
    ys = (v0 + (np.arange(height) + 0.5) / height * (v1 - v0)) * image.shape[0] - 0.5
    x0 = np.clip(np.floor(xs).astype(int), 0, image.shape[1] - 2)
    y0 = np.clip(np.floor(ys).astype(int), 0, image.shape[0] - 2)
    fx = np.clip(xs - x0, 0.0, 1.0)[None, :, None]
    fy = np.clip(ys - y0, 0.0, 1.0)[:, None, None]
    a = image[y0][:, x0]
    b = image[y0][:, x0 + 1]
    c = image[y0 + 1][:, x0]
    d = image[y0 + 1][:, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def load_face(path):
    """The face texture at half its size, the grey between its islands replaced by the islands' own edges.

    Halving is by averaging, counting only painted pixels, so no island gets
    a grey rim; the padding keeps filtering and mip-mapping from finding
    grey beyond an island's edge either. Further out than the padding the
    picture is not a number, and `build` puts the skin colour there.
    """
    full = _load(path)[..., :3]
    if full.shape[0] % 2 or full.shape[0] != full.shape[1]:
        raise RuntimeError("the face texture is expected to be square and even in size")
    half = full.shape[0] // 2
    painted = (np.abs(full - FACE_BACKGROUND) > 0.6 / 255.0).any(axis=-1)
    blocks = full.reshape(half, 2, half, 2, 3)
    weights = painted.reshape(half, 2, half, 2, 1).astype(np.float64)
    count = weights.sum(axis=(1, 3))
    image = (blocks * weights).sum(axis=(1, 3)) / np.maximum(count, 1.0)
    known = count[..., 0] > 0
    for _ in range(FACE_PADDING):
        total = np.zeros_like(image)
        near = np.zeros(known.shape)
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            total += np.roll(image * known[..., None], step, axis=axis)
            near += np.roll(known, step, axis=axis)
        fill = ~known & (near > 0)
        image[fill] = total[fill] / near[fill][:, None]
        known |= fill
    image[~known] = np.nan
    return image


def face_uv(uv, part):
    """Source UVs of the face texture to where that part of it is in the atlas."""
    (u0, v0, _u1, _v1), corner, scale = FACE_MAPS[part]
    return np.array(corner) + (np.asarray(uv, dtype=np.float64) - np.array((u0, v0))) * scale


def tone(face, uv):
    """The face texture's colour at each of some source UVs."""
    uv = np.asarray(uv, dtype=np.float64)
    size = face.shape[0]
    rows = np.clip((uv[:, 1] * size).astype(int), 0, size - 1)
    columns = np.clip((uv[:, 0] % 1.0 * size).astype(int), 0, size - 1)
    return face[rows, columns]


def _map_window(rect, part):
    """The atlas window that a rectangle of the source lands on."""
    (u0, v0), (u1, v1) = face_uv(rect[:2], part), face_uv(rect[2:], part)
    return _window((u0, v0, u1, v1))


def _gingham(atlas):
    """Paints the gingham patch: woven stripes both ways, darker where they cross."""
    x0, y0, x1, y1 = GINGHAM_RECT
    across = (np.arange(x0, x1) - x0 - GINGHAM_MARGIN) % GINGHAM_PERIOD < GINGHAM_PERIOD // 2
    up = (np.arange(y0, y1) - y0 - GINGHAM_MARGIN) % GINGHAM_PERIOD < GINGHAM_PERIOD // 2
    atlas[y0:y1, x0:x1] = np.array(GINGHAM_COLOURS)[up[:, None].astype(int) + across[None, :].astype(int)]


def gingham_uv(cloth):
    """UVs for one face on the gingham patch. `cloth` is (n, 2): where each corner is on the cloth, in metres.

    The face is moved a whole number of repeats so that it starts in the
    patch's first one; neighbouring faces land on different parts of the
    patch and still meet on the same line of the pattern.
    """
    cloth = np.asarray(cloth, dtype=np.float64)
    period = GINGHAM_PERIOD / GINGHAM_SCALE
    pixels = (cloth - np.floor(cloth.min(axis=0) / period + 1e-9) * period) * GINGHAM_SCALE
    x0, y0, x1, y1 = GINGHAM_RECT
    room = np.array((x1 - x0, y1 - y0)) - 2 * GINGHAM_MARGIN
    if (pixels.max(axis=0) > room).any():
        raise RuntimeError(f"a face of {np.round(np.ptp(cloth, axis=0), 3)} m is too big for the gingham patch "
                           f"({np.round(room / GINGHAM_SCALE - period, 3)} m); divide the cloth more finely")
    return (np.array((x0, y0)) + GINGHAM_MARGIN + pixels) / SIZE


def body_uv(uv, level):
    """A body level's own UVs moved into its region of the atlas."""
    u, v, size = BODY_REGIONS[level]
    return np.array((u, v)) + np.asarray(uv) * size


def build_normal(body_normal_pngs, out_png):
    """Writes the normal atlas: flat, except under each body level's UVs and on the patches of cloth."""
    atlas = np.empty((SIZE, SIZE, 3))
    atlas[:] = (0.5, 0.5, 1.0)
    for level, path in body_normal_pngs.items():
        u, v, size = BODY_REGIONS[level]
        pixels = int(round(size * SIZE))
        body = _load(path)[..., :3]
        if body.shape[0] % pixels:
            raise RuntimeError(f"{path} is {body.shape[0]} px, which does not divide into its {pixels} px region")
        factor = body.shape[0] // pixels
        body = body.reshape(pixels, factor, pixels, factor, 3).mean(axis=(1, 3))
        y, x = int(round(v * SIZE)), int(round(u * SIZE))
        atlas[y:y + pixels, x:x + pixels] = body
    cloth.emboss(atlas)
    image = bpy.data.images.new("cass-atlas-normal-bake", SIZE, SIZE, alpha=False)
    image.colorspace_settings.name = "Non-Color"
    rgba = np.ones((SIZE, SIZE, 4), dtype=np.float32)
    rgba[..., :3] = atlas
    image.pixels.foreach_set(rgba.ravel())
    image.filepath_raw = str(out_png)
    image.file_format = "PNG"
    image.save()
    bpy.data.images.remove(image)


def build_emission(palette_emission_png, out_png):
    """Writes the atlas's emission mask: white where a swatch glows, black everywhere else.

    Only swatches glow, and the palette is the atlas's bottom-left quarter of
    each axis, so the mask is the palette's own at its own size, in that
    corner of a picture four times as wide. It need be no finer: the face
    and the gingham, which fill the rest of the atlas, do not glow.
    """
    mask = _load(palette_emission_png)[..., :3]
    size = mask.shape[0] * int(PALETTE_SHRINK)
    whole = np.zeros((size, size, 4), dtype=np.float32)
    whole[..., 3] = 1.0
    whole[:mask.shape[0], :mask.shape[1], :3] = mask
    image = bpy.data.images.new("cass-atlas-emission-bake", size, size, alpha=False)
    image.pixels.foreach_set(whole.ravel())
    image.filepath_raw = str(out_png)
    image.file_format = "PNG"
    image.save()
    bpy.data.images.remove(image)


def build_metal(palette_toml, palette_json, out_png):
    """Writes the atlas's metal mask: white on the swatches the palette's description lists as `metal`, black everywhere else.

    Laid out as the emission mask is, and as small: only swatches are metal.
    The avatar's material shows a matcap of polished metal through it.
    """
    with open(palette_toml, "rb") as handle:
        metal = tomllib.load(handle).get("metal", [])
    spec = json.loads(open(palette_json, encoding="utf-8").read())
    width, height = spec["size"]
    cell = spec["cell"]
    size = width * int(PALETTE_SHRINK)
    whole = np.zeros((size, size, 4), dtype=np.float32)
    whole[..., 3] = 1.0
    for name in metal:
        if name not in spec["swatches"]:
            raise RuntimeError(f"atlas: the palette lists {name} as metal and has no such swatch")
        u, v = spec["swatches"][name]["uv"]
        x, y = int(u * width) // cell * cell, int(v * height) // cell * cell
        whole[y:y + cell, x:x + cell, :3] = 1.0
    image = bpy.data.images.new("cass-atlas-metal-bake", size, size, alpha=False)
    image.pixels.foreach_set(whole.ravel())
    image.filepath_raw = str(out_png)
    image.file_format = "PNG"
    image.save()
    bpy.data.images.remove(image)


def build_face_masks(face, palette_toml, palette_json, outline_png, out_shade_png, out_outline_png):
    """Writes the two masks that keep the toon shading off the face.

    Akane's author draws the face with no shadow, no rim light and no
    outline: its shading is painted, and its mesh is not modelled to be lit
    (lit, the cheeks and the corners of the mouth blotch, and a side light
    cuts the face in half). The avatar's one material shades everything
    else, so the face is taken out of it by mask: Unity shades it as one
    flat plane where the shade mask is black (CassMaterials.ShadePath).

    The shade mask is black where the atlas holds a painted island of the
    face texture (`face`, as `load_face` gives it: a number wherever an
    island or its padding is) and on the swatches the palette's description
    lists as `face`, and white everywhere else. The corners of the face's
    strip that the texture leaves empty stay white: cloth is painted there.
    The outline mask is the same, except that on the painted face it is the
    author's own outline mask (`outline_png`, laid out as the face texture
    is): white round the head, so the jaw keeps its line, and black on the
    eyes, the nose and the mouth.
    """
    with open(palette_toml, "rb") as handle:
        flat = tomllib.load(handle).get("face", [])
    spec = json.loads(open(palette_json, encoding="utf-8").read())
    size = FACE_MASK_SIZE
    shade = np.ones((size, size))
    outline = np.ones((size, size))
    source = _load(outline_png)[..., :1]
    painted = (~np.isnan(face).any(axis=-1)).astype(np.float64)[..., None]
    for part, (rect, _corner, _scale) in FACE_MAPS.items():
        (u0, v0), (u1, v1) = face_uv(rect[:2], part), face_uv(rect[2:], part)
        rows = slice(int(round(v0 * size)), int(round(v1 * size)))
        columns = slice(int(round(u0 * size)), int(round(u1 * size)))
        shape = (rows.stop - rows.start, columns.stop - columns.start)
        island = _resample(painted, rect, *shape)[..., 0] > 0.0
        shade[rows, columns] = np.where(island, 0.0, shade[rows, columns])
        outline[rows, columns] = np.where(island, _resample(source, rect, *shape)[..., 0], outline[rows, columns])
    width, height = spec["size"]
    # The palette is a quarter of the atlas each way, whatever size the mask is.
    grow = size / PALETTE_SHRINK / width
    cell = spec["cell"]
    for name in flat:
        if name not in spec["swatches"]:
            raise RuntimeError(f"atlas: the palette lists {name} as a swatch of the face and has no such swatch")
        u, v = spec["swatches"][name]["uv"]
        x, y = int(u * width) // cell * cell, int(v * height) // cell * cell
        window = (slice(int(round(y * grow)), int(round((y + cell) * grow))), slice(int(round(x * grow)), int(round((x + cell) * grow))))
        shade[window] = 0.0
        outline[window] = 0.0
    for mask, path in ((shade, out_shade_png), (outline, out_outline_png)):
        image = bpy.data.images.new("cass-atlas-mask-bake", size, size, alpha=False)
        rgba = np.ones((size, size, 4), dtype=np.float32)
        rgba[..., :3] = np.clip(mask, 0.0, 1.0)[..., None]
        image.pixels.foreach_set(rgba.ravel())
        image.filepath_raw = str(path)
        image.file_format = "PNG"
        image.save()
        bpy.data.images.remove(image)


def build(face, palette_png, palette_json, out_png, out_json, skin_uvs):
    """Writes the atlas and returns {swatch name: (u, v)}.

    `face` is the face texture as `load_face` gives it. `skin_uvs` are face
    texture UVs of the head's skin; their median is the body's colour.
    """
    palette = _load(palette_png)[..., :3]
    skin = np.median(tone(face, skin_uvs), axis=0)
    print(f"atlas: skin colour {tuple(int(round(c * 255)) for c in skin)} from {len(skin_uvs)} samples")
    atlas = np.empty((SIZE, SIZE, 3))
    atlas[:] = skin

    for part, (rect, _corner, _scale) in FACE_MAPS.items():
        rows, columns = _map_window(rect, part)
        if rows.start < int(round(FACE_STRIP_V * SIZE)) or rows.stop > SIZE or columns.stop > SIZE:
            raise RuntimeError(f"atlas: the {part} part of the face texture does not fit in the face's strip")
        window = _resample(face, rect, rows.stop - rows.start, columns.stop - columns.start)
        atlas[rows, columns] = np.where(np.isnan(window), skin, window)
    rows, columns = _map_window(FACE_MAPS["eyes"][0], "eyes")
    atlas[rows, columns] = _blue_eyes(atlas[rows, columns])
    for rects, colour in ((BROW_RECTS, BROW_COLOUR), (LASH_RECTS, LASH_COLOUR)):
        for rect in rects:
            rows, columns = _map_window(rect, "face")
            atlas[rows, columns] = _retint(atlas[rows, columns], colour)

    _gingham(atlas)

    scale = int(PALETTE_SHRINK)
    big = np.repeat(np.repeat(palette, scale, axis=0), scale, axis=1)
    if big.shape[0] * PALETTE_SHRINK != SIZE:
        # The palette occupies exactly a quarter of each axis only at 512 px.
        raise RuntimeError(f"the palette is {palette.shape[0]} px; the atlas expects {SIZE // scale // scale} px")
    atlas[:big.shape[0], :big.shape[1]] = big

    spec = json.loads(open(palette_json, encoding="utf-8").read())
    swatches = {name: (entry["uv"][0] / PALETTE_SHRINK, entry["uv"][1] / PALETTE_SHRINK) for name, entry in spec["swatches"].items()}
    cell = spec["cell"] * scale
    u, v = swatches["skin"]
    x, y = int(u * SIZE) - cell // 2, int(v * SIZE) - cell // 2
    atlas[y:y + cell, x:x + cell] = skin

    # The swatches that are a kind of cloth, each as a patch of its pattern.
    cloth.paint(atlas, swatches)

    image = bpy.data.images.new("cass-atlas-bake", SIZE, SIZE, alpha=False)
    rgba = np.ones((SIZE, SIZE, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(atlas, 0.0, 1.0)
    image.pixels.foreach_set(rgba.ravel())
    image.filepath_raw = str(out_png)
    image.file_format = "PNG"
    image.save()
    bpy.data.images.remove(image)

    skin_hex = "#" + "".join(f"{int(round(c * 255)):02x}" for c in skin)
    document = {
        "$comment": "Written by blender/scripts/build_cass.py. Swatch UVs into cass-atlas.png; `skin` is sampled from the face texture.",
        "size": [SIZE, SIZE],
        "swatches": {name: {"uv": [round(u, 6), round(v, 6)],
                            "color": skin_hex if name == "skin" else spec["swatches"][name]["color"]}
                     for name, (u, v) in swatches.items()},
    }
    with open(out_json, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(document, indent=2) + "\n")
    return swatches
