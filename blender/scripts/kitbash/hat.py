"""The cowboy hat: a crown pinched at the front and creased along the top, and a wide brim rolled up at the sides.

It is drawn a size too big, as head-wear on this kind of character is, and
sits down over the top of the hair: the band is below where the hair starts
to round over, and the crown is wide enough to go over it. The hair is
modelled as it grows; what the hat presses down is a shape key of the hair
(`HAIR_SHAPE`), which Unity turns up while the hat is worn.

It has no holes for the ears. They root under the crown, and while the hat
is worn Unity moves their roots to where the crown meets the brim
(`ear_seat`; Spec/gestures.json, `movesWhile`), holds them in poses of
their own, and turns up a shape key of the ears that pinches them where
they come through (extras.py). Nobody looks for the hole. At the full
level the brim has an underside of its own, a bound edge and a line of
stitching, and the band carries a buckle; at lite the brim is a single
sheet. The hat follows the head rigidly.
"""

import math

import numpy as np

from . import common, hair

# Where the brim meets the crown, from the skull's centre, and how far the hat tips back.
SEAT = np.array((0.0, 0.002, 0.044))
TILT = math.radians(11.0)
CROWN = (0.140, 0.146)          # half-width, half-depth at the band
CROWN_HEIGHT = 0.168
CROWN_PINCH = 0.44              # how much narrower the top of the crown is at the front
CROWN_DIP = 0.024               # how far the ends of the crease sit below the ridges beside it
BAND_HEIGHT = 0.028
BRIM = (0.335, 0.306)           # half-width, half-depth at the edge
BRIM_CURL = 0.104               # how high the sides of the brim roll up
BRIM_DROOP = 0.020              # how far the front and back dip
BRIM_THICKNESS = 0.006
# The hair's shape key for while the hat is worn.
HAIR_SHAPE = "HairUnderHat"
# Where an ear comes out while the hat is worn: at the seam of crown and brim, this far round from
# the front, this far out from the crown's wall and this far above the brim.
EAR_SEAT = (math.radians(100.0), 0.010, 0.004)


def _place(local, centre):
    """Hat-local coordinates (z up from the band) to the model's."""
    x, y, z = local
    c, s = math.cos(-TILT), math.sin(-TILT)
    return centre + SEAT + np.array((x, y * c - z * s, y * s + z * c))


def _unplace(point, centre):
    x, y, z = np.asarray(point, dtype=np.float64) - centre - SEAT
    c, s = math.cos(-TILT), math.sin(-TILT)
    return np.array((x, y * c + z * s, -y * s + z * c))


def _brim_lift(q, angle):
    return BRIM_CURL * q ** 1.7 * math.sin(angle) ** 2 - BRIM_DROOP * q * math.cos(angle) ** 2


def ear_seat(centre, sign):
    """Where the ear of one side (1 left, -1 right) roots while the hat is worn."""
    angle, out, up = EAR_SEAT
    return _place((sign * (CROWN[0] + out) * math.sin(angle), -(CROWN[1] + out) * math.cos(angle), up), centre)


def tuck(points, centre):
    """Where points that would poke through the hat go while it is worn: just inside it.

    Hair is modelled as it grows; this is how the hat presses it down, the
    way a hat does: whatever stands above the brim outside the crown is
    laid down under the brim, and whatever is inside the crown is drawn in
    clear of its wall and its lid.
    """
    w, d = CROWN
    out = np.array(points, dtype=np.float64)
    for index, point in enumerate(out):
        x, y, z = _unplace(point, centre)
        angle = math.atan2(x, -y)
        crown = math.hypot(x / w, y / d)
        if crown < 1.0:
            # Inside the crown's footprint: fine below the band, drawn in above it to just inside
            # the crown's wall, which leans in as it rises and is pinched at the front.
            rise = min(1.0, max(0.0, z) / CROWN_HEIGHT)
            limit = 0.93 - 0.16 * rise - 0.16 * max(0.0, math.cos(angle)) * min(1.0, rise / 0.6)
            if z > -0.004 and crown > limit:
                x, y = x * limit / crown, y * limit / crown
            # The crease along the top is the lowest the crown's lid comes.
            z = min(z, CROWN_HEIGHT * 0.72)
        elif math.hypot(x / BRIM[0], y / BRIM[1]) < 1.03:
            low, high = 0.0, 1.0
            for _ in range(14):
                q = (low + high) / 2.0
                if math.hypot(x / (w + (BRIM[0] - w) * q), y / (d + (BRIM[1] - d) * q)) > 1.0:
                    low = q
                else:
                    high = q
            ceiling = _brim_lift(q, angle) - BRIM_THICKNESS - 0.006
            z = min(z, ceiling)
        else:
            continue
        out[index] = _place((x, y, z), centre)
    return out


def build_hat(ctx):
    armature, detail = ctx["armature"], ctx["detail"]
    centre = hair.skull_centre(armature)
    around = max(12, int(round(28 * detail * detail / 4)) * 4) if detail < 1.0 else 40
    part = common.Part("Outfit_Hat", "outfit.default.hat")

    def ring(half_width, half_depth, height, pinch=0.0, dip=0.0):
        points = []
        for k in range(around):
            angle = 2.0 * math.pi * k / around
            narrow = 1.0 - pinch * max(0.0, math.cos(angle)) ** 0.5
            z = height(angle) if callable(height) else height
            points.append(_place((half_width * narrow * math.sin(angle), -half_depth * math.cos(angle),
                                  z - CROWN_DIP * dip * math.cos(angle) ** 2), centre))
        return part.verts(points)

    # Crown: band, sides drawing in to a pinched front, a ridge down each side of the top and a
    # crease between them that runs front to back and dips at both ends, so that from the front
    # the top of the crown is an M and not a flat lid.
    w, d = CROWN
    crown = [
        (ring(w, d, 0.0), None),
        (ring(w * 1.01, d * 1.01, BAND_HEIGHT), "hat-band"),
        (ring(w * 0.97, d * 0.98, BAND_HEIGHT + 0.004), "hat"),
        (ring(w * 0.94, d * 0.97, CROWN_HEIGHT * 0.56, CROWN_PINCH * 0.45), "hat"),
        (ring(w * 0.87, d * 0.94, CROWN_HEIGHT * 0.87, CROWN_PINCH, 0.35), "hat"),
        (ring(w * 0.74, d * 0.88, CROWN_HEIGHT, CROWN_PINCH, 1.0), "hat"),
        (ring(w * 0.50, d * 0.78, CROWN_HEIGHT * 0.95, CROWN_PINCH, 1.0), "hat"),
        (ring(w * 0.20, d * 0.68, CROWN_HEIGHT * 0.82, CROWN_PINCH, 1.0), "hat-shade"),
    ]
    for (lower, _), (upper, swatch) in zip(crown, crown[1:]):
        part.loft([lower, upper], swatch)
    part.fan(crown[-1][0], _place((0.0, 0.0, CROWN_HEIGHT * 0.78), centre), "hat-shade")

    # Brim: out from the band, rolled up at the sides and dipped front and back. It has a top
    # and an underside, joined round the edge by a binding, so it is solid from every angle.
    steps = max(3, int(round(7 * detail)))

    def lift(q):
        return lambda angle: _brim_lift(q, angle)

    top = [crown[0][0]]
    for step in range(1, steps + 1):
        q = step / steps
        top.append(ring(w + (BRIM[0] - w) * q, d + (BRIM[1] - d) * q, lift(q)))
    for index in range(steps):
        q = (index + 1) / steps
        # A line of stitching near the edge, where the brim is wide enough to show one.
        part.loft([top[index], top[index + 1]], "hat-shade" if detail >= 1.0 and index == steps - 2 else "hat")
    if detail >= 1.0:
        under = []
        for step in range(0, steps + 1):
            q = step / steps
            under.append(ring(w * 0.98 + (BRIM[0] - w * 0.98) * q, d * 0.98 + (BRIM[1] - d * 0.98) * q,
                              lambda angle, q=q: lift(q)(angle) - BRIM_THICKNESS))
        part.loft(under, "hat-shade", flip=True)
        part.loft([top[-1], under[-1]], "hat-band")

    if detail >= 1.0:
        # A buckle on the band, front left: a brass frame with the band showing through it.
        for scale, swatch, proud in ((1.0, "boot-stitch", 0.004), (0.55, "hat-band", 0.006)):
            corners = []
            for dx, dz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                angle = math.radians(38.0) + dx * scale * 0.16
                corners.append(_place(((w + proud) * math.sin(angle), -(d + proud) * math.cos(angle),
                                       BAND_HEIGHT / 2 + dz * scale * BAND_HEIGHT * 0.62), centre))
            part.face(part.verts(corners), swatch)

    obj = part.to_object(ctx["collection"], armature, ctx["material"], ctx["palette"], ctx["tiles"], sharp_angle=55.0)
    common.rigid_weights(obj, "Head")
    return obj
