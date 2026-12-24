"""The plain colours of the rodeo wardrobe's trimmings, as ramps on its sheet.

What the costume has a picture for (the skirt, the bolero, the boots, the belt, the
buckle, the stockings; art/rodeo/) is drawn with it. The rest, the ruffles, the
satin, the fringe, the leather, is one colour that deepens to another where it
is gathered or tucked under. Each such pair is a strip of one picture,
`trims`: make_hair_sheets.py paints it and kitbash/rodeo.py places UVs along it,
both from this table. No bpy here, so that plain Python can read it.
"""

# Name: the colour in the fold, the colour in the open.
RAMPS = {
    "cream": ("#f3d9bd", "#fff2dc"),
    "petticoat": ("#e8b0a1", "#fff2dc"),
    "blush": ("#e89d93", "#ffd9d0"),
    "jabot": ("#dba994", "#fff2dc"),
    "coral": ("#c93a40", "#f0604f"),
    "teal": ("#1f8f8a", "#35bfb8"),
    "night": ("#1a2560", "#26388a"),
    "suede": ("#d98f4a", "#ffe0a8"),
    "cord": ("#3a2320", "#8d5a34"),
    "welt": ("#4b2b1e", "#d8a765"),
    "heel": ("#5a3423", "#7d4c30"),
    "rose": ("#953c31", "#f0604f"),
    "rose-cream": ("#f0b795", "#fff0dc"),
    "rose-teal": ("#217672", "#35bfb8"),
    "leaf": ("#24796a", "#2f9c86"),
}
# How much of a strip is flat at each end, so that a neighbour or a smaller mip map never shows.
MARGIN = 0.06
# The points of the bolero's yokes, which art/rodeo/draw.py stitches along and rodeo.py hangs fringe from: how far from the middle, and how high.
FRONT_YOKE = ((0.150, 1.338), (0.118, 1.318), (0.092, 1.288), (0.068, 1.318), (0.030, 1.336))
BACK_YOKE = ((0.152, 1.330), (0.112, 1.322), (0.078, 1.292), (0.042, 1.302), (0.0, 1.262))


def rgb(text):
    return tuple(int(text[at:at + 2], 16) for at in (1, 3, 5))


def place(name, along):
    """Where on the picture a ramp has the colour `along` it (0 the fold, 1 the open), as (u, v) with v up."""
    row = list(RAMPS).index(name)
    return MARGIN + (1.0 - 2.0 * MARGIN) * along, 1.0 - (row + 0.5) / len(RAMPS)
