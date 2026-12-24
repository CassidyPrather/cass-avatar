"""Lays out the pictures that the hair, the ears and the tail are drawn with.

    python blender/scripts/make_hair_sheets.py

Cor painted the first hair, its cap, the ears and the tail on one 4096 picture
(art/hair/hair-color.png), with a few highlights on a layer of their own
(art/hair/hair-highlights.png). The tail is still drawn from it, and the
first ears if they are built. The hair is Cor's retopologised one now, which
has a 4096 picture of its own (art/hair/retopo/hair-retopo-color.png), and
the ears are Cor's later pair, which have a 2048 one
(art/ears/cass-ears-color.png). This writes, into the package's
Textures:

    cass-hair-bunny.png     the hair's picture in the left five eighths, the ears' and tail's
                            beside it (BUNNY), and three flat squares where nothing else is: the
                            colours Akane's short hair is drawn in (kitbash/hair.py)
    cass-hair-casual.png    the same two pictures beside the clothes of the casual wardrobe
                            (art/casual/: the shorts' picture, which Cor painted, and the
                            sweater's, the boots' and the socks', which bake_casual.py bakes from
                            Cor's materials), so that wardrobe draws them all with one material:
                            hair, ears and tail in the left five eighths of the sheet, the
                            clothes in the rest (CASUAL)
    cass-hair-prairie.png   the same with the prairie wardrobe's clothes: the skirt in place of the
                            shorts, and the hat (PRAIRIE). The vest's and the bandana's pictures are on both.
    cass-hair-rodeo.png     the hair, the ears and the tail with the rodeo wardrobe's pictures (art/rodeo/, drawn by
                            art/rodeo/draw.py) and the strip of plain colours its trimmings are drawn in
                            (rodeo_trims.py) (RODEO)
    cass-hair-<sheet>-fringe.png  for each sheet, how opaque the hair's fringe is (white: wholly;
                            art/hair/retopo/layers-fade.png, which is Cor's), laid out as the sheet
                            is: the mask of the fringe's transparent material on PC
    cass-hair-sheets.json   where on each sheet each picture is (scale and offset of its UVs:
                            `hair` is the tail's, `hair-retopo` the hair's, `ears` the ears') and where
                            the flat squares are; kitbash/bunny.py and kitbash/casual.py place
                            UVs by it
    cass-mobile-<sheet>.png for each sheet, the avatar's atlas (cass-atlas.png, which the model
                            build paints) and the sheet side by side, the atlas in the left half:
                            what an Android or iOS build draws the whole figure with, since a
                            material slot is the dearest thing there (two for Medium) and the
                            hair's sheet would be a third (CassBuildPlugin.ShareOneSheet moves
                            the UVs). Left out, with a note, where the atlas has not been built.

Plain Python with Pillow; no Blender. Run it again when one of the pictures in art/ changes, and
after a model build that repaints the atlas (scripts/cass.sh build does).
"""

import json
import pathlib

import numpy as np
from PIL import Image, ImageDraw

import rodeo_trims

REPO = pathlib.Path(__file__).resolve().parents[2]
ART = REPO / "art"
TEXTURES = REPO / "Packages" / "net.wirenook.cass" / "Textures"
SIZE = 4096
# The short hair's colours: the hair's own yellow (the ground of Cor's picture), and the two
# darker ones its underside and its shade have always had.
SWATCHES = {"hair": (245, 210, 115), "hair-shade": (217, 169, 76), "hair-inner": (196, 145, 58)}
# The squares, in pixels of a sheet from the bottom-left corner of the part of it no picture is
# on (BUNNY_FREE, CASUAL_FREE).
SWATCH_SIZE = 128
# Each half of a mobile sheet, in pixels: the atlas's own size, and half the hair's.
MOBILE_HALF = 2048
SWATCH_MARGIN = 16
# Where each picture is on the sheet every other wardrobe wears: the scale and offset of its UVs.
# The ears and the tail are a small part of their picture, so it is the narrower.
# The ears' own picture is above it, clear of the flat squares.
BUNNY = {
    "hair-retopo": [0.625, 1.0, 0.0, 0.0],
    "hair": [0.375, 0.75, 0.625, 0.0],
    "ears": [0.25, 0.25, 0.75, 0.75],
}
BUNNY_FREE = (0.625, 0.75)
# And on the casual wardrobe's sheet.
CASUAL = {
    "hair-retopo": [0.40625, 1.0, 0.0, 0.0],
    "hair": [0.21875, 0.75, 0.40625, 0.0],
    "ears": [0.21875, 0.203125, 0.40625, 0.796875],
    "sweater": [0.375, 0.3125, 0.625, 0.6875],
    "boots": [0.21875, 0.1875, 0.625, 0.5],
    "socks": [0.15625, 0.1875, 0.84375, 0.5],
    "shorts": [0.375, 0.5, 0.625, 0.0],
    # Of the tail's picture only the foot is worn (TAIL_ENDS); the rest of its column is these'.
    "vest": [0.21875, 0.2353515625, 0.40625, 0.0625],
    "bandana": [0.21875, 0.21875, 0.40625, 0.3017578125],
}
CASUAL_FREE = (0.40625, 0.75)
# And on the prairie wardrobe's, which is the casual one's with the skirt where the shorts are, and the hat.
PRAIRIE = {**{name: rect for name, rect in CASUAL.items() if name != "shorts"},
           "skirt": [0.375, 0.5, 0.625, 0.0], "western-hat": [0.21875, 0.18359375, 0.40625, 0.5244140625]}
# And on the rodeo wardrobe's: its pictures on the right, and the buckle and the plain colours over the tail.
RODEO = {**{name: CASUAL[name] for name in ("hair-retopo", "hair", "ears")},
         "skirt": [0.375, 0.375, 0.625, 0.0], "jacket": [0.375, 0.375, 0.625, 0.375], "boot": [0.1875, 0.25, 0.625, 0.75],
         "stocking": [0.125, 0.125, 0.8125, 0.75], "belt": [0.1875, 0.09375, 0.8125, 0.890625],
         "buckle": [0.1875, 0.140625, 0.40625, 0.0625], "trims": [0.21875, 0.234375, 0.40625, 0.25]}
# How far up its picture the tail comes. Pictures laid over the rest of it may not go below that.
TAIL_ENDS = 0.0725
SWATCH_PITCH = 160
# The fringe's fade is a slow one, so its mask is small. White is wholly opaque.
FADE_SIZE = 1024


def hair_pictures():
    """Cor's three pictures: the first hair's with its highlights (the tail is drawn from it), the retopologised hair's, and the new ears'."""
    colour = Image.open(ART / "hair" / "hair-color.png").convert("RGBA")
    highlights = Image.open(ART / "hair" / "hair-highlights.png").convert("RGBA")
    retopo = Image.open(ART / "hair" / "retopo" / "hair-retopo-color.png").convert("RGB")
    if colour.size != (SIZE, SIZE) or highlights.size != (SIZE, SIZE) or retopo.size != (SIZE, SIZE):
        raise SystemExit(f"make_hair_sheets: the hair's pictures have to be {SIZE} px square")
    # The ears' is 2048; it is on the sheets at half that or less.
    ears = Image.open(ART / "ears" / "cass-ears-color.png").convert("RGB")
    return {"hair": Image.alpha_composite(colour, highlights).convert("RGB"), "hair-retopo": retopo, "ears": ears}


def rodeo_pictures():
    """The costume's pictures, with the shade its folds had as it was designed put into the skirt's, and the plain colours."""
    pictures = {name: Image.open(ART / "rodeo" / f"{name}-color.webp").convert("RGB") for name in ("skirt", "jacket", "boot", "stocking", "belt", "buckle")}
    skirt = np.asarray(pictures["skirt"], float)
    rows, cols = skirt.shape[:2]
    down, across = np.mgrid[0:rows, 0:cols]
    down, across = (down + 0.5) / rows, (across + 0.5) / cols - 0.5

    def smooth(a, b, x):
        t = np.clip((x - a) / (b - a), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    # The picture goes round the skirt four times and there are sixteen folds: four to a picture, and five gathers to a fold.
    fold = np.abs((across * 4.0) % 1.0 * 2.0 - 1.0)
    gather = 0.5 + 0.5 * np.cos(across * 40.0 * np.pi)
    dim = 1.0 - 0.30 * smooth(0.62, 1.0, fold) * smooth(0.02, 0.30, down) - 0.34 * gather * smooth(0.34, 0.02, down) * 0.75
    pictures["skirt"] = Image.fromarray(np.uint8(np.clip(skirt * dim[..., None] ** np.array((1.15, 1.1, 0.75)), 0.0, 255.0)))
    strips = []
    for low, high in rodeo_trims.RAMPS.values():
        along = np.clip((np.linspace(0.0, 1.0, 512) - rodeo_trims.MARGIN) / (1.0 - 2.0 * rodeo_trims.MARGIN), 0.0, 1.0)[:, None]
        strips.append(np.repeat((np.array(rodeo_trims.rgb(low)) * (1.0 - along) + np.array(rodeo_trims.rgb(high)) * along)[None], 32, 0))
    pictures["trims"] = Image.fromarray(np.uint8(np.round(np.concatenate(strips))))
    return pictures


def check(rects):
    """Stops if two pictures share a part of the sheet, but for the part of the tail's picture that nothing wears."""
    worn = dict(rects)
    scale_u, scale_v, left, bottom = worn["hair"]
    worn["hair"] = [scale_u, scale_v * TAIL_ENDS, left, bottom]
    names = sorted(worn)
    for index, one in enumerate(names):
        for other in names[index + 1:]:
            a, b = worn[one], worn[other]
            if all(max(a[axis + 2], b[axis + 2]) < min(a[axis + 2] + a[axis], b[axis + 2] + b[axis]) - 1e-9 for axis in (0, 1)):
                raise SystemExit(f"make_hair_sheets: {one} and {other} are laid over each other")


def lay_out(rects, pictures, free):
    """A sheet with each picture where `rects` has it and the flat squares at `free`, and where those squares are."""
    sheet = Image.new("RGB", (SIZE, SIZE))
    for name, (scale_u, scale_v, left, bottom) in rects.items():
        size = (round(SIZE * scale_u), round(SIZE * scale_v))
        # Pictures count rows down and UVs up.
        sheet.paste(pictures[name].resize(size, Image.LANCZOS), (round(SIZE * left), round(SIZE * (1.0 - bottom - scale_v))))
    draw = ImageDraw.Draw(sheet)
    places = {}
    for number, (name, rgb) in enumerate(SWATCHES.items()):
        left = round(SIZE * free[0]) + SWATCH_MARGIN + number * SWATCH_PITCH
        low = round(SIZE * free[1]) + SWATCH_MARGIN
        top = SIZE - low - SWATCH_SIZE
        draw.rectangle((left, top, left + SWATCH_SIZE - 1, top + SWATCH_SIZE - 1), fill=rgb)
        places[name] = [round((left + SWATCH_SIZE / 2) / SIZE, 6), round((low + SWATCH_SIZE / 2) / SIZE, 6)]
    return sheet, places


def fade_mask(rects):
    """How opaque the fringe is, where the hair's picture is on a sheet; white wherever nothing fades."""
    fade = Image.open(ART / "hair" / "retopo" / "layers-fade.png").convert("L")
    scale_u, scale_v, left, bottom = rects["hair-retopo"]
    mask = Image.new("L", (FADE_SIZE, FADE_SIZE), 255)
    mask.paste(fade.resize((round(FADE_SIZE * scale_u), round(FADE_SIZE * scale_v)), Image.LANCZOS),
               (round(FADE_SIZE * left), round(FADE_SIZE * (1.0 - bottom - scale_v))))
    return mask


def mobile_name(sheet):
    """cass-hair-bunny -> cass-mobile-bunny.png (CassMaterials.MobileSheetPath has the same rule)."""
    return "cass-mobile-" + sheet[len("cass-hair-"):] + ".png"


def main():
    pictures = hair_pictures()
    sheets = {}

    sheet, places = lay_out(BUNNY, pictures, BUNNY_FREE)
    sheet.save(TEXTURES / "cass-hair-bunny.png", optimize=True)
    sheets["cass-hair-bunny"] = {**BUNNY, "swatches": places}

    for name in (CASUAL.keys() | PRAIRIE.keys()) - pictures.keys():
        pictures[name] = Image.open(ART / "casual" / f"{name}-color.png").convert("RGB")
    for material, rects, own in (("cass-hair-casual", CASUAL, {}), ("cass-hair-prairie", PRAIRIE, {}), ("cass-hair-rodeo", RODEO, rodeo_pictures())):
        check(rects)
        sheet, places = lay_out(rects, {**pictures, **own}, CASUAL_FREE)
        sheet.save(TEXTURES / f"{material}.png", optimize=True)
        sheets[material] = {**rects, "swatches": places}

    for name, rects in (("cass-hair-bunny", BUNNY), ("cass-hair-casual", CASUAL), ("cass-hair-prairie", PRAIRIE), ("cass-hair-rodeo", RODEO)):
        fade_mask(rects).save(TEXTURES / f"{name}-fringe.png", optimize=True)

    (TEXTURES / "cass-hair-sheets.json").write_text(json.dumps(sheets, indent=2) + "\n", encoding="utf-8")

    atlas_path = TEXTURES / "cass-atlas.png"
    if atlas_path.exists():
        atlas = Image.open(atlas_path).convert("RGB").resize((MOBILE_HALF, MOBILE_HALF), Image.LANCZOS)
        for name in sheets:
            picture = Image.open(TEXTURES / f"{name}.png").convert("RGB").resize((MOBILE_HALF, MOBILE_HALF), Image.LANCZOS)
            both = Image.new("RGB", (2 * MOBILE_HALF, MOBILE_HALF))
            both.paste(atlas, (0, 0))
            both.paste(picture, (MOBILE_HALF, 0))
            both.save(TEXTURES / mobile_name(name), optimize=True)
            print(f"make_hair_sheets: {mobile_name(name)}, the atlas beside {name}.png")
    else:
        print(f"make_hair_sheets: {atlas_path.name} is not built yet; the mobile sheets are left as they are")
    for name, layout in sheets.items():
        print(f"make_hair_sheets: {name}.png, the hair at {layout['hair-retopo']}, the ears at {layout['ears']}, the tail at {layout['hair']}")


if __name__ == "__main__":
    main()
