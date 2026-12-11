"""Lays out the pictures that the hair, the ears and the tail are drawn with.

    python blender/scripts/make_hair_sheets.py

Cor painted the hair, its cap, the ears and the tail on one 4096 picture
(art/hair/hair-color.png), with a few highlights on a layer of their own
(art/hair/hair-highlights.png). This writes, into the package's Textures:

    cass-hair-bunny.png     that picture with its highlights, and three flat squares in a corner
                            nothing is painted in: the colours Akane's short hair is drawn in
                            (kitbash/hair.py)
    cass-hair-casual.png    the same beside the shorts of the casual wardrobe (art/casual/
                            shorts-color.png, which Cor baked), so that wardrobe draws its hair
                            and its shorts with one material: the hair in the left three
                            quarters of the sheet, the shorts in the right quarter
    cass-hair-sheets.json   where on each sheet the hair's painting is (scale and offset of its
                            UVs) and where the flat squares are; kitbash/bunny.py and
                            kitbash/casual.py place UVs by it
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

from PIL import Image, ImageDraw

REPO = pathlib.Path(__file__).resolve().parents[2]
ART = REPO / "art"
TEXTURES = REPO / "Packages" / "net.wirenook.cass" / "Textures"
SIZE = 4096
# The short hair's colours: the hair's own yellow (the ground of Cor's picture), and the two
# darker ones its underside and its shade have always had.
SWATCHES = {"hair": (245, 210, 115), "hair-shade": (217, 169, 76), "hair-inner": (196, 145, 58)}
# The squares, in pixels of Cor's picture from its bottom-left corner: none of the hair's, the
# ears' or the tail's faces are painted there.
SWATCH_SIZE = 128
# Each half of a mobile sheet, in pixels: the atlas's own size, and half the hair's.
MOBILE_HALF = 2048
SWATCH_MARGIN = 16
SWATCH_PITCH = 160


def hair_picture():
    colour = Image.open(ART / "hair" / "hair-color.png").convert("RGBA")
    highlights = Image.open(ART / "hair" / "hair-highlights.png").convert("RGBA")
    if colour.size != (SIZE, SIZE) or highlights.size != (SIZE, SIZE):
        raise SystemExit(f"make_hair_sheets: the hair's pictures have to be {SIZE} px square")
    picture = Image.alpha_composite(colour, highlights).convert("RGB")
    draw = ImageDraw.Draw(picture)
    places = {}
    for number, (name, rgb) in enumerate(SWATCHES.items()):
        left = SWATCH_MARGIN + number * SWATCH_PITCH
        top = SIZE - SWATCH_MARGIN - SWATCH_SIZE
        draw.rectangle((left, top, left + SWATCH_SIZE - 1, top + SWATCH_SIZE - 1), fill=rgb)
        places[name] = ((left + SWATCH_SIZE / 2) / SIZE, (SWATCH_MARGIN + SWATCH_SIZE / 2) / SIZE)
    return picture, places


def placed(places, rect):
    scale_u, scale_v, left, bottom = rect
    return {name: [round(u * scale_u + left, 6), round(v * scale_v + bottom, 6)] for name, (u, v) in places.items()}


def mobile_name(sheet):
    """cass-hair-bunny -> cass-mobile-bunny.png (CassMaterials.MobileSheetPath has the same rule)."""
    return "cass-mobile-" + sheet[len("cass-hair-"):] + ".png"


def main():
    hair, places = hair_picture()
    sheets = {}

    whole = [1.0, 1.0, 0.0, 0.0]
    hair.save(TEXTURES / "cass-hair-bunny.png", optimize=True)
    sheets["cass-hair-bunny"] = {"hair": whole, "swatches": placed(places, whole)}

    shorts = Image.open(ART / "casual" / "shorts-color.png").convert("RGB")
    hair_rect, shorts_rect = [0.75, 1.0, 0.0, 0.0], [0.25, 1.0, 0.75, 0.0]
    sheet = Image.new("RGB", (SIZE, SIZE))
    sheet.paste(hair.resize((int(SIZE * hair_rect[0]), SIZE), Image.LANCZOS), (0, 0))
    sheet.paste(shorts.resize((SIZE - int(SIZE * hair_rect[0]), SIZE), Image.LANCZOS), (int(SIZE * hair_rect[0]), 0))
    sheet.save(TEXTURES / "cass-hair-casual.png", optimize=True)
    sheets["cass-hair-casual"] = {"hair": hair_rect, "shorts": shorts_rect, "swatches": placed(places, hair_rect)}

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
        print(f"make_hair_sheets: {name}.png, hair at {layout['hair']}")


if __name__ == "__main__":
    main()
