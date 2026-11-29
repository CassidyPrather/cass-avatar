"""The meta figure itself: where its bones are, what its parts look like and how they are painted.

A game master in a hooded robe. The hood is deep and there is nothing in it. Over the shoulders a
short mantle; under it a long robe with a belt, wide sleeves, wrapped hands and boots. The trim,
the runes and the gems are one colour, the wearer's signature, which the game changes.

All positions are in pixels (PX metres each), Blender axes: +Z up, the figure faces -Y and its
left side is +X. Cloth is built as its left half and mirrored into the same solid.

Plain Python on top of meta_geo and the robot's kit; nothing here needs bpy.
"""

import math

import numpy as np

from bot_geo import BAYER4, frame, ngon, place, rrect
from meta_spec import MANTLE_UNDER, MASK_HOLDER, mask_bone
from meta_geo import edge_along, edge_distance, facepaint, sides, swatch, unit, vec

X, Y, Z = vec(1, 0, 0), vec(0, 1, 0), vec(0, 0, 1)
FRONT = vec(0, -1, 0)

# --- measurements ---------------------------------------------------------------------------------

HIP_Z, KNEE_Z, ANKLE_Z = 114.0, 62.0, 10.0
LEG_X = 11.0
SHOULDER = vec(20.0, 0.0, 174.0)
ELBOW_X, WRIST_X, KNUCKLE_X = 54.0, 86.0, 96.0
ARM_Z = 174.0
HEAD_Z = 190.0
HOOD_TOP = 224.0

FINGERS = {  # name -> (y of the knuckle, segment lengths)
    "Index": (-4.65, (5.0, 3.5, 3.0)),
    "Middle": (-1.55, (5.5, 4.0, 3.0)),
    "Ring": (1.55, (5.0, 3.5, 3.0)),
    "Little": (4.65, (4.0, 3.0, 2.5)),
}
THUMB_ROOT, THUMB_DIRECTION, THUMB_LENGTHS = vec(89.0, -6.5, 173.5), unit(vec(0.55, -0.8, -0.22)), (4.5, 3.5, 3.0)
# Half of how thick each finger is at its knuckle. No two neighbours alike: the backs of two fingers
# of one thickness lie in one plane, and flicker where the fingers are brought together.
FINGER_THICK = {"Index": 1.7, "Middle": 1.8, "Ring": 1.7, "Little": 1.6}
# How much thinner and narrower each segment of a finger is than the one before, on every side. A
# joint turns about the middle of the face two segments share, so segments of one size keep their
# sides in one plane however far it bends, and where they then overlap the sides flicker. A smaller
# segment's sides stay inside the larger one's instead. More than a depth buffer resolves at ten
# metres (bot_overlap.DISTANCE, 0.1 px).
FINGER_STEP_THICK, FINGER_STEP_WIDE = 0.2, 0.15
# How far a finger reaches back into the hand, past its knuckle: the ring there follows the hand alone.
FINGER_SINK = 1.0

# The robe below the belt: (z, half width, half depth, centre y, depth of the pleats).
SKIRT = ((11.0, 30.0, 27.0, 1.5, 2.8), (36.0, 26.0, 23.5, 1.0, 2.3), (62.0, 22.5, 20.0, 0.5, 1.6),
         (90.0, 20.0, 17.0, 0.3, 0.8), (112.0, 18.5, 14.5, 0.0, 0.0), (121.0, 15.5, 12.5, 0.0, 0.0))
SKIRT_SIDES = 14
TORSO = ((117.0, 15.0, 12.0), (126.0, 15.5, 12.3), (142.0, 17.5, 13.2), (160.0, 19.0, 13.8), (172.0, 17.5, 12.5), (181.0, 10.0, 8.5))
TORSO_SIDES = 10
BELT_Z0, BELT_Z1 = 116.0, 123.0

# How far down the arms hang when the figure is worn, in degrees from the T-pose. What lies on an
# arm is drawn with the arm there.
ARM_HANGS = 76.0


def on_arm(along, front, out):
    """A point that rides the left upper arm, with the arm hanging: `along` it from the shoulder,
    `front` of it, and `out` from it (which is up in the T-pose). Returns (as worn, at rest)."""
    c, s_ = math.cos(math.radians(ARM_HANGS)), math.sin(math.radians(ARM_HANGS))
    worn = SHOULDER + along * vec(c, 0.0, -s_) + out * vec(s_, 0.0, c) + front * FRONT
    return tuple(float(v) for v in worn), tuple(float(v) for v in SHOULDER + vec(along, -front, out))


# The mantle, as rows of points from the middle of the front, round the left shoulder, to the
# middle of the back: its edge, the line of the shoulders, and the collar it hangs from. As worn,
# with the arms down. It is two things sewn together. The bib, front and back, hangs from the chest
# and keeps inside x = 12.5 wherever an arm could come: nearer the shoulder than that, an arm that is
# raised or brought forward would pass through it. The cap lies on the upper arm and is the arm's
# alone, so the arm can never come through it; its points are given by on_arm and stand clear of the
# sleeve. The faces between the two are the slack.
CAP_FRONT, CAP_EDGE, CAP_BACK = on_arm(8.0, 10.0, 3.5), on_arm(12.0, 0.0, 10.5), on_arm(8.0, -10.5, 3.5)
CAP_RIM_FRONT, CAP_TOP, CAP_RIM_BACK = on_arm(-4.0, 8.0, 7.0), on_arm(-4.0, 0.0, 9.35), on_arm(-4.0, -8.0, 7.0)
CAP = {worn: rest for worn, rest in (CAP_FRONT, CAP_EDGE, CAP_BACK, CAP_RIM_FRONT, CAP_TOP, CAP_RIM_BACK)}
MANTLE_EDGE = ((0.0, -17.5, 150.0), (10.5, -16.5, 156.0), (12.5, -15.7, 157.3), CAP_FRONT[0], CAP_EDGE[0],
               CAP_BACK[0], (12.5, 16.4, 155.2), (11.0, 17.0, 154.0), (0.0, 18.0, 145.0))
MANTLE_MID = ((0.0, -14.5, 173.0), (7.5, -13.8, 174.5), (12.5, -11.5, 180.5), CAP_RIM_FRONT[0], CAP_TOP[0],
              CAP_RIM_BACK[0], (12.5, 12.0, 180.5), (7.5, 14.0, 174.5), (0.0, 14.8, 173.0))
MANTLE_TOP = ((0.0, -10.5, 184.0), (5.0, -9.5, 184.0), (9.5, -5.5, 184.0), (10.6, -2.8, 184.0), (11.0, 0.0, 184.0),
              (10.6, 2.8, 184.0), (9.5, 5.5, 184.0), (5.0, 9.5, 184.0), (0.0, 10.5, 184.0))

# The hood, as cross-sections from its rim back to its tip:
# (y at the bottom, y at the top, half width, bottom, height of the widest point, top).
HOOD_RIM_OUTER = (-11.0, -22.0, 16.5, 188.5, 202.0, 221.0)
# The inner edge of the lip lies in the plane of the rim, and the back of the dark inside in a
# plane parallel to it, VOID_DEPTH behind: (half width, bottom, height of the widest point, top).
HOOD_RIM_INNER = (15.2, 189.8, 202.0, 219.5)
HOOD_VOID = (13.5, 191.5, 202.0, 217.5)
VOID_DEPTH = 13.0
HOOD_SHELL = ((-8.0, -13.0, 18.5, 187.0, 203.0, 223.0), (2.0, 2.0, 19.5, 185.5, 203.5, HOOD_TOP),
              (12.0, 12.0, 18.0, 187.0, 204.5, 222.5), (20.0, 20.0, 14.0, 191.5, 206.0, 218.0),
              (26.5, 26.5, 8.5, 195.5, 204.0, 211.5))
# The hood ends in a point that droops a little.
HOOD_TIP = vec(0.0, 34.0, 197.0)
# Where the bone that carries the hanging lobe of the left cuff ends.
SLEEVE_SWAY_END = (84, 0, 154)
VOID_CENTRE = vec(0.0, -8.0, 204.0)

# The sleeve, as sections along the arm: (x, centre y, centre z, half depth, up, down).
SLEEVE = ((16.0, 0.0, 174.0, 6.5, 4.5, 7.0), (30.0, 0.0, 173.5, 7.0, 6.2, 8.5), (46.0, 0.3, 173.2, 7.8, 7.0, 9.5),
          (54.0, 0.5, 173.0, 8.0, 7.0, 10.5), (62.0, 0.4, 172.5, 8.6, 7.4, 12.0), (70.0, 0.2, 172.0, 9.5, 8.0, 14.0),
          (84.0, 0.0, 171.0, 11.0, 9.0, 17.0))
SLEEVE_LIP = (84.0, 0.0, 171.0, 9.3, 7.3, 15.2)
SLEEVE_INNER = (74.0, 0.0, 172.5, 7.5, 6.0, 10.0)

# Where a rune of the stole stands, by height, clear of every seam between faces.
STOLE_RUNES = (166.0, 150.0, 134.0, 101.0, 76.0, 49.0)
STOLE_END = 38.0
STOLE_HALF = 4

RUNES = (
    (".#.", "#.#", ".#.", "#.#", ".#."),
    ("#.#", ".#.", "###", ".#.", ".#."),
    (".#.", "###", "#.#", "###", ".#."),
    ("#..", "##.", "#.#", ".##", "..#"),
    (".#.", ".#.", "###", "#.#", "#.#"),
    ("#.#", "#.#", ".#.", "#.#", "#.#"),
    ("###", "#.#", "#.#", ".#.", ".#."),
)
# Runes that stand on a seam: the half to the right of it, the other half being its mirror.
SEAM_RUNES = (
    ("#.", "##", "#.", "#.", "#."),
    (".#", ".#", "#.", "#.", "#."),
    ("##", ".#", ".#", ".#", ".#"),
    ("#.", "##", "##", "#.", ".#"),
    ("#.", ".#", ".#", "#.", "#."),
    ("##", "#.", "##", "#.", "#."),
)
# The sigil on the back of the mantle, the half to the left of the seam (the seam is its right edge).
SIGIL = (
    "....#",
    "...##",
    "..#.#",
    ".#..#",
    "#..##",
    "#.#.#",
    "#..##",
    ".#..#",
    "..#.#",
    "...##",
    "....#",
    "....#",
)


# --- bones ----------------------------------------------------------------------------------------


def bones():
    """[(name, head, tail, roll axis)] in pixels for the left side and the middle; `.R` bones are mirrored by the build."""
    table = [
        ("Hips", (0, 0, 118), (0, 0, 128), FRONT),
        ("Spine", (0, 0, 128), (0, 0, 142), FRONT),
        ("Chest", (0, 0, 142), (0, 0, 178), FRONT),
        ("Neck", (0, 0, 178), (0, 0, HEAD_Z), FRONT),
        ("Head", (0, 0, HEAD_Z), (0, 0, 218), FRONT),
        # The head that is seen. Same place as Head, under the neck beside it.
        ("HeadVisual", (0, 0, HEAD_Z), (0, 0, 218), FRONT),
        ("Sway.Hood", (0, 21, 207), (0, 27.5, 203.5), Z),
        ("Sway.Hood.001", (0, 27.5, 203.5), tuple(HOOD_TIP), Z),
        # The masks gather to these points when they are put away: inside the hood, behind each one's middle.
        (MASK_HOLDER, MASK_POINT, tuple(vec(*MASK_POINT) + Z * 8.0), FRONT),
        *((mask_bone(name), mask.centre(), tuple(vec(*mask.centre()) + Z * 6.0), FRONT) for name, mask in MASKS.items()),
        ("Shoulder.L", (3, 0, 172), tuple(SHOULDER), Z),
        ("UpperArm.L", tuple(SHOULDER), (ELBOW_X, 0.5, ARM_Z), Z),
        ("LowerArm.L", (ELBOW_X, 0.5, ARM_Z), (WRIST_X, 0, ARM_Z), Z),
        ("Hand.L", (WRIST_X, 0, ARM_Z), (KNUCKLE_X, 0, ARM_Z), Z),
        ("Sway.Sleeve.L", (64, 0, 166), SLEEVE_SWAY_END, Z),
        ("UpperLeg.L", (LEG_X, 0, HIP_Z), (LEG_X, -0.6, KNEE_Z), FRONT),
        ("LowerLeg.L", (LEG_X, -0.6, KNEE_Z), (LEG_X, 1, ANKLE_Z), FRONT),
        ("Foot.L", (LEG_X, 1, ANKLE_Z), (LEG_X, -10, 3), Z),
        ("Toes.L", (LEG_X, -10, 3), (LEG_X, -22, 3), Z),
    ]
    for finger, (y, lengths) in FINGERS.items():
        x = KNUCKLE_X
        for number, length in enumerate(lengths, start=1):
            table.append((f"{finger}{number}.L", (x, y, ARM_Z), (x + length, y, ARM_Z), Z))
            x += length
    point = THUMB_ROOT
    for number, length in enumerate(THUMB_LENGTHS, start=1):
        table.append((f"Thumb{number}.L", tuple(point), tuple(point + THUMB_DIRECTION * length), Z))
        point = point + THUMB_DIRECTION * length
    return table


def index_tip():
    """The end of the left index finger, where a light would sit."""
    y, lengths = FINGERS["Index"]
    return vec(KNUCKLE_X + sum(lengths), y, ARM_Z)


# --- outlines -------------------------------------------------------------------------------------


def half_ring(z, rx, ry, n, cy=0.0, pleat=0.0):
    """Half of an n-sided outline about the vertical axis whose front and back are flat: from the
    middle of the front, round the left side, to the middle of the back. Every other corner stands
    `pleat` further out and the ones between as far in, beginning and ending with one that stands out."""
    corners = []
    for k in range(1, n // 2 + 1):
        theta = -math.pi / 2.0 + (2 * k - 1) * math.pi / n
        f = 1.0 + (pleat if k % 2 == 1 else -pleat) / max(rx, ry)
        corners.append(vec(rx * f * math.cos(theta), cy + ry * f * math.sin(theta), z))
    return [vec(0.0, corners[0][1], z)] + corners + [vec(0.0, corners[-1][1], z)]


def rim_y(z, depth=0.0):
    """Where the plane of the hood's rim is at a height, or a plane `depth` behind it."""
    y0, y1, _w, zb, _zm, zt = HOOD_RIM_OUTER
    return y0 + (y1 - y0) * (z - zb) / (zt - zb) + depth


def arch(section, depth=None):
    """Half of a hood's cross-section, from the middle of its underside up the left to its point.
    A section of four numbers lies in the plane of the rim, `depth` behind it."""
    if depth is None:
        y0, y1, w, zb, zm, zt = section

        def y(z):
            return y0 + (y1 - y0) * (z - zb) / (zt - zb)
    else:
        w, zb, zm, zt = section

        def y(z):
            return rim_y(z, depth)

    points = [(0.0, zb)]
    for a in (40.0, 75.0):
        r = math.radians(a)
        points.append((w * math.sin(r), zm - (zm - zb) * math.cos(r)))
    for a in (15.0, 42.0, 68.0):
        r = math.radians(a)
        points.append((w * math.cos(r) ** 1.3, zm + (zt - zm) * math.sin(r)))
    points.append((0.0, zt))
    return [vec(x, y(z), z) for x, z in points]


def sleeve_ring(section):
    """A sleeve's cross-section, eight corners from the lowest round by the front."""
    x, cy, cz, ry, up, down = section
    k = 0.72
    return [vec(x, cy, cz - down), vec(x, cy - ry * k, cz - down * k), vec(x, cy - ry, cz), vec(x, cy - ry * k, cz + up * k),
            vec(x, cy, cz + up), vec(x, cy + ry * k, cz + up * k), vec(x, cy + ry, cz), vec(x, cy + ry * k, cz - down * k)]


# --- paints ---------------------------------------------------------------------------------------


def weave(c, base, dark, light, phase=0):
    """Cloth: a flat colour with a few threads standing out, the same wherever it is painted."""
    c.fill(base)
    for y in range(c.h):
        for x in range(c.w):
            n = ((x * 73856093) ^ (y * 19349663) ^ ((phase + 1) * 83492791)) % 41
            if n == 0:
                c.px(x, y, light)
            elif n == 1:
                c.px(x, y, dark)


def rune(c, x, y, rows, colour="sig", glow=True):
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch == "#":
                c.px(x + i, y + j, colour, glow)


def shade_edges(c, f, tones, ridge):
    """Folds: the cloth darkens towards the edge that lies in a fold and catches light on the one that stands out.
    `ridge` is 'left', 'right', 'both' or None; the other edge is a fold."""
    base, dark, deep, light = tones
    from bot_geo import BAYER4
    for y in range(c.h):
        for x in range(c.w):
            px, py = x + 0.5, y + 0.5
            dl = abs(edge_distance(f.a0, f.b0, px, py))
            dr = abs(edge_distance(f.a1, f.b1, px, py))
            for side, d in (("left", dl), ("right", dr)):
                stands_out = ridge in (side, "both")
                if stands_out:
                    if d < 1.0 or (d < 2.5 and BAYER4[y % 4, x % 4] < 0.3):
                        c.px(x, y, light)
                elif ridge is not None:
                    if d < 1.2:
                        c.px(x, y, deep)
                    elif d < 3.4 and BAYER4[y % 4, x % 4] < 0.55:
                        c.px(x, y, dark)
                    elif d < 5.5 and BAYER4[y % 4, x % 4] < 0.2:
                        c.px(x, y, dark)


ROBE = ("cloth", "cloth-dark", "cloth-deep", "cloth-light")
MANTLE = ("mantle", "mantle-dark", "night-1", "mantle-light")


def stole(c, f, z_top, z_bottom, seam):
    """The band down the front, on the half of it this face carries. `seam` is 'left' or 'right': the side
    of the canvas the middle of the figure is on."""
    h = c.h

    def row(z):
        return (z_top - z) / max(1e-6, z_top - z_bottom) * h

    end = row(STOLE_END)

    def column(i):
        return i if seam == "left" else c.w - 1 - i

    for y in range(c.h):
        # The stole ends in a point above the hem.
        reach = STOLE_HALF if y + 0.5 < end - 4 else max(0.0, end - (y + 0.5))
        for i in range(STOLE_HALF + 1):
            if i < reach - 1:
                c.px(column(i), y, "night-1")
            elif i < reach:
                c.px(column(i), y, "sig-dim")
    for index, z in enumerate(STOLE_RUNES):
        y = row(z)
        if 3.0 <= y <= h - 3.0 and y < end - 8:
            rows = SEAM_RUNES[index % len(SEAM_RUNES)]
            for j, line in enumerate(rows):
                for i, ch in enumerate(line):
                    if ch == "#":
                        c.px(column(i), int(round(y)) - 2 + j, "sig", True)


def robe_wall(ridge, z_top, z_bottom, seam=None, hem=False, glyph=None, phase=0):
    @facepaint
    def paint(c, f):
        weave(c, "cloth", "cloth-dark", "cloth-light", phase)
        shade_edges(c, f, ROBE, ridge)
        # The robe is a little darker where the belt and the mantle shade it.
        if hem:
            h = c.h
            c.hline(h - 1, "night-1")
            c.hline(h - 2, "sig-lo")
            c.rect(0, h - 9, c.w, h - 2, "night-1")
            c.hline(h - 10, "sig-dim")
            middle = (f.a0[0] + f.a1[0]) / 2.0
            if glyph is not None and seam is None:
                rune(c, int(round(middle - 1.5)), h - 8, RUNES[glyph % len(RUNES)])
            elif seam is None:
                c.px(int(round(middle - 0.5)), h - 6, "sig-lo", True)
        if seam is not None:
            stole(c, f, z_top, z_bottom, seam)
    return paint


def torso_wall(z_top, z_bottom, seam=None, phase=0, shadow=False):
    @facepaint
    def paint(c, f):
        weave(c, "cloth", "cloth-dark", "cloth-light", phase)
        if shadow:
            c.fade(0, 0, c.w, min(c.h, 9), "cloth-deep", 0.9, 0.0)
        if seam is not None:
            stole(c, f, z_top, z_bottom, seam)
    return paint


def belt_wall(c):
    c.fill("leather")
    c.hline(0, "leather-dark")
    c.hline(c.h - 1, "leather-dark")
    for x in range(1, c.w, 3):
        c.px(x, c.h // 2, "leather-light")


def buckle_front(c):
    c.fill("brass")
    c.frame(0, 0, c.w, c.h, "wood")
    c.rect(2, 2, c.w - 2, c.h - 2, "night-1")
    c.rect(3, 3, c.w - 3, c.h - 3, "sig", True)
    c.px(3, 3, "sig-hi", True)


def mantle_wall(trim, seam=None, phase=0, dots=True):
    """The mantle's cloth. With `trim`, the band along its lower edge; with `seam` = 'right', the half sigil."""
    @facepaint
    def paint(c, f):
        weave(c, "mantle", "mantle-dark", "mantle-light", phase)
        if trim:
            for y in range(c.h):
                for x in range(c.w):
                    d = abs(edge_distance(f.a0, f.a1, x + 0.5, y + 0.5))
                    along = edge_along(f.a0, f.a1, x + 0.5, y + 0.5)
                    if d < 1.0:
                        c.px(x, y, "night-1")
                    elif d < 2.0:
                        c.px(x, y, "sig-lo")
                    elif d < 5.0:
                        c.px(x, y, "night-1")
                        if dots and 3.0 <= d < 4.0 and (along % 5.0) < 1.0:
                            c.px(x, y, "sig", True)
                    elif d < 6.0:
                        c.px(x, y, "sig-dim")
        if seam == "right":
            # The sigil hangs below the collar, in the middle of the back.
            top = int(round(max(f.b0[1], f.b1[1]))) + 5
            for j, row in enumerate(SIGIL):
                for i, ch in enumerate(row):
                    if ch == "#":
                        c.px(c.w - len(row) + i, top + j, "sig", True)
    return paint


def cowl_wall(phase=0):
    def paint(c):
        weave(c, "mantle", "mantle-dark", "mantle-light", phase)
        c.hline(c.h - 1, "mantle-dark")
        c.dither(0, c.h - 3, c.w, c.h - 1, "mantle-dark", 0.5)
        c.hline(0, "mantle-light")
    return paint


def hood_wall(rim=False, crest=False, phase=0):
    """The hood's cloth. With `rim`, the band behind its opening. With `crest`, the seam along the top
    of the hood, which is the edge of the face's second corners."""
    @facepaint
    def paint(c, f):
        weave(c, "mantle", "mantle-dark", "mantle-light", phase)
        if rim:
            for y in range(c.h):
                for x in range(c.w):
                    d = abs(edge_distance(f.a0, f.a1, x + 0.5, y + 0.5))
                    along = edge_along(f.a0, f.a1, x + 0.5, y + 0.5)
                    if d < 1.0:
                        c.px(x, y, "night-1")
                    elif d < 2.0:
                        c.px(x, y, "sig-dim")
                    elif 3.0 <= d < 4.0 and (along % 4.0) < 1.0:
                        c.px(x, y, "sig-lo")
        if crest:
            for y in range(c.h):
                for x in range(c.w):
                    if abs(edge_distance(f.a1, f.b1, x + 0.5, y + 0.5)) < 1.0:
                        c.px(x, y, "mantle-dark")
    return paint


def sleeve_wall(under, cuff=False, phase=0):
    def paint(c):
        if under:
            weave(c, "cloth-dark", "cloth-deep", "cloth", phase)
        else:
            weave(c, "cloth", "cloth-dark", "cloth-light", phase)
        if cuff:
            c.hline(0, "night-1")
            c.hline(1, "sig-lo")
            c.rect(0, 2, c.w, 6, "night-1")
            for x in range(c.w // 2 % 4, c.w, 4):
                c.px(x, 3, "sig", True)
                c.px(x, 4, "sig", True)
            c.hline(6, "sig-dim")
    return paint


def wrap(under=False, tip=False):
    def paint(c):
        c.fill("wrap-mid" if under else "wrap")
        for y in range(1, c.h, 3):
            c.hline(y, "wrap-dark")
        if tip:
            c.hline(0, "wrap-dark")
    return paint


def hand_back(c):
    c.fill("wrap")
    for y in range(2, c.h, 3):
        c.hline(y, "wrap-dark")
    c.px(c.w // 2, c.h // 2, "sig-lo", True)


def hand_palm(c):
    c.fill("wrap-mid")
    for y in range(1, c.h, 3):
        c.hline(y, "wrap-dark")


def digit(tip, under):
    def paint(c):
        c.fill("wrap-mid" if under else "wrap")
        c.hline(c.h - 1, "wrap-dark")
        if tip and not under:
            c.hline(0, "wrap-mid")
    return paint


def boot_side(c):
    c.fill("leather")
    c.hline(c.h - 1, "leather-dark")
    c.hline(c.h - 2, "soot")
    c.hline(0, "leather-light")


def boot_top(c):
    c.fill("leather")
    c.vline(c.w // 2, "leather-dark")
    for y in range(2, c.h - 1, 3):
        c.px(c.w // 2 - 1, y, "leather-light")
        c.px(c.w // 2 + 1, y, "leather-light")


def toe_cap(c):
    c.fill("leather-dark")
    c.hline(0, "leather-light")
    c.hline(c.h - 1, "soot")


def boot_shaft(c):
    c.fill("leather")
    c.hline(c.h - 1, "leather-dark")
    for y in range(3, c.h - 2, 4):
        c.hline(y, "leather-dark")
    c.hline(0, "leather-light")


def sole(c):
    c.fill("soot")
    for x in range(1, c.w, 3):
        c.vline(x, "leather-dark")


def tome_cover(c):
    c.fill("leather")
    c.frame(0, 0, c.w, c.h, "leather-dark")
    for x, y in ((1, 1), (c.w - 2, 1), (1, c.h - 2), (c.w - 2, c.h - 2)):
        c.px(x, y, "brass")
    rune(c, c.w // 2 - 1, c.h // 2 - 2, RUNES[2])


def tome_pages(c):
    c.fill("cream")
    for y in range(1, c.h, 2):
        c.hline(y, "wrap-mid")
    c.vline(0, "leather-dark")
    c.vline(c.w - 1, "leather-dark")


def tome_spine(c):
    c.fill("leather-dark")
    for y in (2, c.h - 3):
        c.hline(y, "brass")


def pouch_front(c):
    c.fill("leather")
    c.rect(0, 0, c.w, c.h // 2, "leather-light")
    c.hline(c.h // 2, "leather-dark")
    c.px(c.w // 2, c.h // 2 + 1, "brass")
    c.hline(c.h - 1, "leather-dark")


# --- parts ----------------------------------------------------------------------------------------


def box(b, low, high, paint):
    """An upright box. `paint(face)` gives the paint of 'front', 'back', 'left', 'right', 'top' and 'bottom'."""
    x0, y0, z0 = low
    x1, y1, z1 = high
    b.poly([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], Z, paint("front"))
    b.poly([(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)], Z, paint("back"))
    b.poly([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], Z, paint("left"))
    b.poly([(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)], Z, paint("right"))
    b.poly([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], Y, paint("top"))
    b.poly([(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)], Y, paint("bottom"))


def blend(*pairs):
    """{bone: weight} from (bone, weight) pairs, leaving out what weighs nothing."""
    weights = {}
    for bone, weight in pairs:
        if weight > 1e-6:
            weights[bone] = weights.get(bone, 0.0) + weight
    return weights


def clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


def skirt_weights(p):
    x, _y, z = (float(c) for c in p)
    left = clamp(0.5 + x / 14.0)
    if z >= 112.0:
        return {"Hips": 1.0}
    if z >= KNEE_Z:
        legs = clamp((112.0 - z) / (112.0 - KNEE_Z) * 1.6)
        upper = legs if z > KNEE_Z + 0.5 else 0.5
        lower = 0.0 if z > KNEE_Z + 0.5 else 0.5
        return blend(("Hips", 1.0 - legs), ("UpperLeg.L", upper * left), ("UpperLeg.R", upper * (1.0 - left)),
                     ("LowerLeg.L", lower * left), ("LowerLeg.R", lower * (1.0 - left)))
    lower = 0.5 + 0.5 * clamp((KNEE_Z - z) / 26.0)
    return blend(("UpperLeg.L", (1.0 - lower) * left), ("UpperLeg.R", (1.0 - lower) * (1.0 - left)),
                 ("LowerLeg.L", lower * left), ("LowerLeg.R", lower * (1.0 - left)))


def build_skirt(b):
    rings = [half_ring(z, rx, ry, SKIRT_SIDES, cy, pleat) for z, rx, ry, cy, pleat in SKIRT]
    last = len(rings[0]) - 2

    @sides
    def wall(k, i):
        z0, z1 = SKIRT[k][0], SKIRT[k + 1][0]
        pleated = SKIRT[k][4] > 0.0 or SKIRT[k + 1][4] > 0.0
        if i == 0:
            return robe_wall("right" if pleated else None, z1, z0, seam="left", hem=k == 0, phase=k)
        if i == last:
            return robe_wall("left" if pleated else None, z1, z0, hem=k == 0, glyph=None, phase=k + i)
        ridge = ("left" if i % 2 == 1 else "right") if pleated else None
        return robe_wall(ridge, z1, z0, hem=k == 0, glyph=(i + 1) // 2 if i % 2 == 1 else None, phase=k + i)

    def anchor(k, i):
        return (0.0, 1.0) if i == 0 else (1.0, 1.0) if i == last else (0.5, 1.0)

    def half():
        b.strip(rings, wall, key="skirt", inside=lambda k, i: (0.0, 0.0, (SKIRT[k][0] + SKIRT[k + 1][0]) / 2.0), anchor=anchor)
        b.fan((0.0, 1.0, 15.0), rings[0], swatch("night-0"), key="skirt/under", inside=(0.0, 0.0, 40.0))
        b.fan((0.0, 0.0, 121.0), rings[-1], swatch("cloth-deep"), key="skirt/top", inside=(0.0, 0.0, 100.0))

    with b.solid("skirt", weights=skirt_weights):
        half()
        with b.mirrored():
            half()


def torso_weights(p):
    z = float(p[2])
    if z <= 118.0:
        return {"Hips": 1.0}
    if z <= 127.0:
        return {"Hips": 0.5, "Spine": 0.5}
    if z <= 143.0:
        return {"Spine": 0.5, "Chest": 0.5}
    return {"Chest": 1.0}


def build_torso(b):
    rings = [half_ring(z, rx, ry, TORSO_SIDES) for z, rx, ry in TORSO]
    last = len(rings[0]) - 2

    @sides
    def wall(k, i):
        z0, z1 = TORSO[k][0], TORSO[k + 1][0]
        return torso_wall(z1, z0, seam="left" if i == 0 else None, phase=k * 3 + i, shadow=k == 3)

    def anchor(k, i):
        return (0.0, 1.0) if i == 0 else (1.0, 1.0) if i == last else (0.5, 1.0)

    def half():
        b.strip(rings, wall, key="torso", inside=lambda k, i: (0.0, 0.0, (TORSO[k][0] + TORSO[k + 1][0]) / 2.0), anchor=anchor)
        b.fan((0.0, 0.0, TORSO[0][0]), rings[0], swatch("cloth-deep"), key="torso/under", inside=(0.0, 0.0, 140.0))
        b.fan((0.0, 0.0, 183.0), rings[-1], swatch("cloth-deep"), key="torso/top", inside=(0.0, 0.0, 140.0))

    with b.solid("torso", weights=torso_weights):
        half()
        with b.mirrored():
            half()


def build_belt(b):
    rings = [half_ring(z, 18.3, 14.8, SKIRT_SIDES) for z in (BELT_Z0, BELT_Z1)]

    def half():
        b.strip(rings, (belt_wall, "wall"), key="belt", inside=(0.0, 0.0, 119.5))
        b.fan((0.0, 0.0, BELT_Z0), rings[0], swatch("leather-dark"), key="belt/under", inside=(0.0, 0.0, 119.5))
        b.fan((0.0, 0.0, BELT_Z1), rings[1], swatch("leather-dark"), key="belt/top", inside=(0.0, 0.0, 119.5))

    with b.solid("belt", bone="Hips"):
        half()
        with b.mirrored():
            half()

    front = rings[0][0][1]
    with b.solid("buckle", bone="Hips"):
        box(b, (-4.0, front - 1.5, BELT_Z0 - 0.5), (4.0, front + 1.0, BELT_Z1 + 0.5),
            lambda face: buckle_front if face == "front" else swatch("brass"))

    # A book at the left hip, hung from the belt by a strap, and a pouch at the right.
    with b.solid("tome", bone="Hips"):
        def tome(face):
            if face == "left":
                return tome_cover
            if face in ("front", "bottom"):
                return tome_pages
            if face == "back":
                return tome_spine
            return swatch("leather-dark") if face == "right" else tome_pages
        box(b, (17.0, -6.0, 98.0), (22.5, 4.0, 111.0), tome)
    with b.solid("tome-strap", bone="Hips"):
        box(b, (18.5, -2.0, 110.5), (20.5, 0.0, BELT_Z0 + 2.0), lambda face: swatch("leather-dark"))
    with b.solid("pouch", bone="Hips"):
        box(b, (-23.0, -5.0, 103.0), (-17.5, 3.0, 114.0), lambda face: pouch_front if face == "right" else swatch("leather" if face != "bottom" else "leather-dark"))


def _cap_key(p):
    return tuple(round(float(c), 4) for c in p)


_CAP_REST = {_cap_key(worn): rest for worn, rest in CAP.items()}


def mantle_rest(p):
    """Where a point of the mantle as worn is in the T-pose: the cap goes up with the arm."""
    return _CAP_REST.get(_cap_key(p), p)


def mantle_weights(p):
    if _cap_key(p) in _CAP_REST:
        return {"UpperArm.L": 1.0}
    # The bib is the chest's, and towards the shoulder, at its height, more and more the shoulder's:
    # a shoulder that is shrugged takes the root of the sleeve up with it, under the bib.
    x, z = abs(float(p[0])), float(p[2])
    shoulder = clamp((x - 4.0) / 9.0) * clamp((z - 160.0) / 15.0) * 0.6
    return blend(("Shoulder.L", shoulder), ("Chest", 1.0 - shoulder))


def build_mantle(b, cape=True):
    """The mantle over the shoulders and the cowl the hood sits in. Without `cape`, the cowl alone."""
    if cape:
        build_cape(b)
    build_cowl(b)


def build_cape(b):
    rings = [[vec(*p) for p in row] for row in (MANTLE_EDGE, MANTLE_MID, MANTLE_TOP)]
    last = len(rings[0]) - 2
    inside = (0.0, 0.0, 178.0)

    @sides
    def wall(k, i):
        return mantle_wall(trim=k == 0, seam="right" if (k == 0 and i == last) else None, phase=k * 5 + i)

    def anchor(k, i):
        return (0.0, 1.0) if i == 0 else (1.0, 1.0) if i == last else (0.5, 1.0)

    def half():
        b.strip(rings, wall, key="mantle", inside=inside, anchor=anchor)
        b.fan(MANTLE_UNDER, rings[0], swatch("night-0"), key="mantle/under", inside=inside)
        b.fan((0.0, 0.0, 185.0), rings[-1], swatch("mantle-dark"), key="mantle/top", inside=inside)

    with b.solid("mantle", weights=mantle_weights), b.worn(mantle_rest):
        half()
        with b.mirrored():
            half()


def build_cowl(b):
    # The cowl: the roll of cloth the hood sits in.
    cowl = [half_ring(181.0, 13.5, 13.5, 12, 2.0), half_ring(184.5, 17.0, 16.5, 12, 2.5), half_ring(189.0, 17.0, 16.5, 12, 2.5),
            half_ring(191.5, 14.5, 14.0, 12, 2.5), half_ring(190.0, 11.5, 11.0, 12, 2.5)]

    @sides
    def roll(k, i):
        if k == 3:
            return swatch("night-1")
        return cowl_wall(k), f"roll{k}"

    def within(k, i):
        # A point inside the roll, behind the middle of its outer wall.
        middle = (cowl[1][i] + cowl[1][i + 1] + cowl[2][i] + cowl[2][i + 1]) / 4.0
        return (middle[0] * 0.85, 2.5 + (middle[1] - 2.5) * 0.85, middle[2])

    def cowl_half():
        b.strip(cowl, roll, key="cowl", inside=within)
        b.fan((0.0, 2.0, 181.0), cowl[0], swatch("mantle-dark"), key="cowl/under", inside=(0.0, 2.5, 187.0))
        b.fan((0.0, 2.5, 187.5), cowl[-1], swatch("night-0"), key="cowl/dish", inside=(0.0, 2.5, 184.0))

    with b.solid("cowl", weights=lambda p: {"Chest": 0.5, "Neck": 0.5}):
        cowl_half()
        with b.mirrored():
            cowl_half()


def hood_weights(p):
    y = float(p[1])
    if y >= 33.0:
        return {"Sway.Hood.001": 1.0}
    if y >= 26.0:
        return {"HeadVisual": 0.35, "Sway.Hood": 0.65}
    return {"HeadVisual": 1.0}


def build_hood(b):
    outer, inner, void = arch(HOOD_RIM_OUTER), arch(HOOD_RIM_INNER, 0.0), arch(HOOD_VOID, VOID_DEPTH)
    shell = [outer] + [arch(section) for section in HOOD_SHELL]
    top = len(outer) - 2

    @sides
    def wall(k, i):
        return hood_wall(rim=k == 0, crest=i == top, phase=k * 3 + i)

    def anchor(k, i):
        # Seen from outside with the back of the hood up, the top of the hood is to the left.
        return (0.0, 1.0) if i == top else (1.0, 1.0) if i == 0 else (0.5, 1.0)

    # The middle of each section, on the plane the hood is mirrored in: between two of them is inside the hood.
    middles = [np.mean(section, axis=0) * vec(0, 1, 1) for section in shell]

    def half():
        b.strip(shell, wall, key="hood", inside=lambda k, i: tuple((middles[k] + middles[k + 1]) / 2.0), anchor=anchor)
        b.fan(HOOD_TIP, shell[-1], sides(lambda i: (hood_wall(phase=i), "tip")), key="hood/tip",
              inside=tuple(middles[-1] * 0.7 + HOOD_TIP * 0.3))
        # The lip of the opening, the walls of the dark inside, and its back.
        b.strip([outer, inner], swatch("sig-lo"), key="hood/lip", inside=tuple(middles[1]))
        b.strip([inner, void], sides(lambda k, i: swatch("night-0")), key="hood/void", inside=tuple(VOID_CENTRE), inward=True)
        b.wall(void, Z, swatch("black"), key="hood/back", inside=tuple(VOID_CENTRE), inward=True)

    with b.solid("hood", weights=hood_weights):
        half()
        with b.mirrored():
            half()


# --- masks ----------------------------------------------------------------------------------------
#
# A theatre mask in the hood: a thin plate, bowed, with the eyes and the mouth cut out of it so that
# the dark of the hood shows through. Cut out and not painted, because a spectre is drawn in one
# colour (and on a phone as a flat glow): there the holes are all that is left of a face.
#
# A mask is given as its left half, in the plane of the hood's rim: x from the middle, z up. Its
# outline is (z, x) from chin to crown; a hole is (z, x left, x right) from its lowest point to its
# highest, straight between. `columns` are x where the plate is given a fold, so that it bows, and
# `levels` heights where it is given one.


def _between(knots, z):
    """The numbers after z in the row of `knots` at height z, straight between the rows on either side."""
    for (z0, *a), (z1, *b) in zip(knots, knots[1:]):
        if z0 - 1e-9 <= z <= z1 + 1e-9:
            t = 0.0 if z1 - z0 < 1e-12 else (z - z0) / (z1 - z0)
            # To a millionth of a pixel, so that two edges that meet at a point meet at one number.
            return [round(p + (q - p) * t, 6) for p, q in zip(a, b)]
    raise ValueError(f"{z} is outside {knots[0][0]}..{knots[-1][0]}")


class Mask:
    """`right`, if given, is the holes and the marks of the mask's right half where they differ from
    its left's (a wink): the plate, its bow and its outline are the same, so the halves meet."""

    def __init__(self, name, outline, holes, columns, levels, depth, bow, nose, paint, right=None):
        self.name, self.outline, self.holes, self.columns, self.paint = name, outline, holes, columns, paint
        self.depth, self.bow, self.nose = depth, bow, nose
        self.bottom, self.top = outline[0][0], outline[-1][0]
        self.width = max(x for _z, x in outline)
        heights = {z for z, _x in outline} | {z for hole in holes.values() for z, _l, _r in hole} | set(levels)
        self.right = None
        if right is not None:
            holes_right, paint_right = right
            self.right = Mask(name + "-right", outline, holes_right, columns, levels, depth, bow, nose, paint_right)
            heights |= set(self.right.heights)
        self.heights = sorted(z for z in heights if self.bottom - 1e-9 <= z <= self.top + 1e-9)
        if self.right is not None:
            # Every height either half turns a corner at, in both: the middle seam meets point for point.
            self.right.heights = self.heights

    def centre(self):
        """Where the mask gathers to when it is put away: its middle, a little behind the plate."""
        z = (self.bottom + self.top) / 2.0
        return (0.0, round(rim_y(z, self.depth + self.bow + 1.0), 4), round(z, 4))

    def edge(self, z):
        return _between(self.outline, z)[0]

    def open_at(self, z):
        """[(name, left, right)] of the holes at a height, from the middle outward."""
        found = []
        for name, hole in self.holes.items():
            if hole[0][0] - 1e-9 <= z <= hole[-1][0] + 1e-9:
                left, right = _between(hole, z)
                found.append((name, left, right))
        return sorted(found, key=lambda item: item[1])

    def spans(self, z0, z1):
        """The plate between two neighbouring heights: [((left, right) below, (left, right) above)]."""
        below = {name: (left, right) for name, left, right in self.open_at(z0)}
        above = {name: (left, right) for name, left, right in self.open_at(z1)}
        spans, start = [], (0.0, 0.0)
        for name in below:  # in order from the middle outward
            if name not in above:
                continue
            spans.append(((start[0], below[name][0]), (start[1], above[name][0])))
            start = (below[name][1], above[name][1])
        spans.append(((start[0], self.edge(z0)), (start[1], self.edge(z1))))
        return [span for span in spans if span[0][1] - span[0][0] > 1e-6 or span[1][1] - span[1][0] > 1e-6]

    def solid(self, x, z):
        """(whether the plate is there, the name of the hole that is there instead)."""
        if not (self.bottom <= z <= self.top) or x > self.edge(z):
            return False, None
        for name, left, right in self.open_at(z):
            if left <= x <= right:
                return False, name
        return True, None

    def behind(self, x, z):
        """How far behind the plane of the hood's rim the plate is at a point."""
        along = clamp(abs(x) / self.width)
        back = self.depth + self.bow * along * along
        z0, z1, z2, height, half = self.nose
        if z0 < z < z2 and abs(x) < half:
            rise = (z - z0) / (z1 - z0) if z <= z1 else (z2 - z) / (z2 - z1)
            back -= height * rise * (1.0 - abs(x) / half)
        return back

    def point(self, x, z):
        return vec(x, rim_y(z, self.behind(x, z)), z)


def build_mask(b, mask):
    """The plate, as triangles between the heights where its outline or a hole turns a corner. Every
    corner on a height is shared by the triangles above and below, so the plate has no cracks
    however it bows. One island for the half (two for a mask whose halves differ), a texel to a
    pixel seen from in front. It follows a bone of its own, which Unity scales to nothing while
    another mask is worn."""
    with b.solid(f"mask-{mask.name}", bone=mask_bone(mask.name), closed=False):
        _mask_half(b, mask)
        with b.mirrored():
            _mask_half(b, mask.right or mask)


def _mask_half(b, mask):
    width, height = math.ceil(mask.width - 1e-6), math.ceil(mask.top - mask.bottom - 1e-6)
    island = b.atlas.island(f"mask/{mask.name}", width, height, lambda c: mask.paint(c, mask))

    def texel(x, z):
        return (x, mask.top - z)

    rows = [(z0, z1, mask.spans(z0, z1)) for z0, z1 in zip(mask.heights, mask.heights[1:])]
    # Every x at which something begins or ends on a height, from the row below it and the row above.
    marks = {z: set() for z in mask.heights}
    for z0, z1, spans in rows:
        for (l0, r0), (l1, r1) in spans:
            marks[z0].update((l0, r0))
            marks[z1].update((l1, r1))
            for column in mask.columns:
                if l0 < column < r0:
                    marks[z0].add(column)
                if l1 < column < r1:
                    marks[z1].add(column)

    def chain(z, left, right):
        return sorted({x for x in marks[z] if left - 1e-9 <= x <= right + 1e-9} | {left, right})

    for z0, z1, spans in rows:
        for (l0, r0), (l1, r1) in spans:
            low, high = chain(z0, l0, r0), chain(z1, l1, r1)
            i = j = 0
            while i < len(low) - 1 or j < len(high) - 1:
                # Whichever chain is behind takes the next step. A span of no width (the foot of a
                # notch between two holes) is walked as if it were all at its start.
                a = (low[i + 1] - l0) / (r0 - l0) if i < len(low) - 1 and r0 - l0 > 1e-9 else (0.0 if i < len(low) - 1 else 2.0)
                c = (high[j + 1] - l1) / (r1 - l1) if j < len(high) - 1 and r1 - l1 > 1e-9 else (0.0 if j < len(high) - 1 else 2.0)
                if a <= c:
                    corners = [(low[i], z0), (low[i + 1], z0), (high[j], z1)]
                    i += 1
                else:
                    corners = [(low[i], z0), (high[j + 1], z1), (high[j], z1)]
                    j += 1
                b.face_uv([mask.point(x, z) for x, z in corners], [texel(x, z) for x, z in corners], island)


def mask_paint(base, shade, rims, marks):
    """A mask's picture. `rims` gives the colour (and whether it glows) of the plate's edge round each
    hole by name, and round its outline under None. `marks(c, at, mask)` draws what is particular
    to the mask, after the shading and before the edges; `at(x, z)` is the texel of a point."""
    def paint(c, mask):
        def place(i, j):
            return i + 0.5, mask.top - (j + 0.5)

        def at(x, z):
            return int(math.floor(x)), int(math.floor(mask.top - z))

        c.fill(base)
        for j in range(c.h):
            for i in range(c.w):
                x, z = place(i, j)
                # The plate bows away to the sides and darkens there.
                edge = mask.edge(min(max(z, mask.bottom), mask.top)) - x
                if edge < 3.5 and BAYER4[j % 4, i % 4] < (0.75 if edge < 2.0 else 0.35):
                    c.px(i, j, shade)
        marks(c, at, mask)
        for j in range(c.h):
            for i in range(c.w):
                x, z = place(i, j)
                if not mask.solid(x, z)[0]:
                    continue
                for dx, dz in ((1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0)):
                    if x + dx < 0.0:
                        continue  # the other half is beyond the middle
                    there, hole = mask.solid(x + dx, z + dz)
                    if not there:
                        colour, glow = rims.get(hole, rims[None])
                        c.px(i, j, colour, glow)
                        break
    return paint


def _comedy_marks(c, at, mask):
    # Brows arched high over the eyes, a jewel on the forehead, a round of colour on each cheek.
    for tenth in range(15, 96):
        x = tenth / 10.0
        c.px(*at(x, 211.6 - 0.07 * (x - 5.5) ** 2), "brass")
    for x, z in ((0.5, 213.5), (0.5, 212.5), (1.5, 213.0)):
        c.px(*at(x, z), "sig", True)
    for x, z in ((9.5, 202.5), (10.5, 202.5), (9.5, 201.5), (10.5, 201.5)):
        c.px(*at(x, z), "brass")
    # The ridge of the nose.
    for z in (201.5, 202.5, 203.5):
        c.px(*at(0.5, z), "wrap-mid")


def _tragedy_marks(c, at, mask):
    # Brows drawn up in the middle, and a tear from the outer corner of each eye.
    for tenth in range(15, 91):
        x = tenth / 10.0
        c.px(*at(x, 211.2 - 0.42 * (x - 1.5)), "lilac-3")
    for z in (202.5, 201.5, 200.5, 199.5):
        c.px(*at(7.5, z), "sig", True)
    for x, z in ((6.5, 198.5), (7.5, 198.5), (8.5, 198.5), (7.5, 197.5)):
        c.px(*at(x, z), "sig-hi" if (x, z) == (7.5, 198.5) else "sig", True)
    # The ridge of the nose, and a crack up from the chin.
    for z in (200.5, 201.5, 202.5, 203.5):
        c.px(*at(0.5, z), "lilac-0")
    for x, z in ((2.5, 193.5), (2.5, 194.5), (3.5, 194.5)):
        c.px(*at(x, z), "lilac-1")


def _smile(x_end, z_end, lip, floor, heights):
    """A mouth open in a laugh: under a lip that rises to the corners, over a floor that rises faster."""
    k_lip, k_floor = (z_end - lip) / x_end ** 2, (z_end - floor) / x_end ** 2
    rows = []
    for z in heights:
        right = math.sqrt(max(0.0, z - floor) / k_floor)
        left = math.sqrt(max(0.0, z - lip) / k_lip) if z > lip else 0.0
        rows.append((z, min(left, right), right))
    return tuple(rows)


def _wail(x_end, z_end, lip, floor, heights):
    """A mouth open in a wail: its corners drawn down, the lip over it falling to them faster than its floor."""
    k_lip, k_floor = (lip - z_end) / x_end ** 2, (floor - z_end) / x_end ** 2
    rows = []
    for z in heights:
        right = math.sqrt(max(0.0, lip - z) / k_lip)
        left = math.sqrt(max(0.0, floor - z) / k_floor) if z < floor else 0.0
        rows.append((z, min(left, right), right))
    return tuple(rows)


MASKS = {
    # The laughing one: round and wide, ivory, its eyes arched and lit round their edges in the
    # wearer's colour, its mouth a broad open crescent.
    "comedy": Mask(
        "comedy",
        outline=((191.8, 2.5), (193.0, 5.5), (195.5, 9.0), (199.0, 11.5), (204.0, 12.0), (209.0, 11.0), (213.0, 8.5), (215.5, 4.5)),
        holes={
            "eye-in": ((204.4, 2.2, 3.6), (206.4, 3.2, 5.6)),
            "eye-out": ((204.4, 7.6, 9.0), (206.4, 5.6, 8.0)),
            "eye": ((206.4, 3.2, 8.0), (208.8, 5.1, 6.1)),
            "mouth": _smile(8.6, 201.9, 199.2, 195.0, (195.0, 196.4, 197.8, 199.2, 200.5, 201.9)),
        },
        columns=(2.0, 6.0, 9.5), levels=(202.8, 211.0),
        depth=5.5, bow=3.6, nose=(200.0, 201.9, 205.0, 2.2, 2.0),
        paint=mask_paint("cream", "wrap-mid",
                         {None: ("wrap-dark", False), "eye-in": ("sig", True), "eye-out": ("sig", True), "eye": ("sig", True),
                          "mouth": ("brass", False)}, _comedy_marks)),
    # The weeping one: long and narrow, pale and cold, its eyes drooping to the outside with a tear
    # in the wearer's colour under each, its mouth drawn down.
    "tragedy": Mask(
        "tragedy",
        outline=((191.6, 2.2), (194.5, 6.0), (198.0, 8.5), (203.0, 9.5), (209.0, 9.0), (213.5, 7.0), (216.0, 3.5)),
        holes={
            "eye": ((203.0, 8.3, 8.3), (204.2, 4.5, 8.3), (205.2, 2.57, 8.3), (205.6, 1.8, 7.3), (207.8, 1.8, 1.8)),
            "mouth": _wail(6.6, 194.9, 199.6, 196.3, (194.9, 196.3, 197.4, 198.5, 199.6)),
        },
        columns=(2.0, 5.0, 7.5), levels=(201.0, 210.5),
        depth=5.5, bow=3.4, nose=(199.9, 201.0, 205.0, 2.4, 2.0),
        paint=mask_paint("lilac-4", "lilac-0",
                         {None: ("lilac-3", False), "eye": ("lilac-1", False), "mouth": ("lilac-3", False)}, _tragedy_marks)),
}

def _oval(cx, cz, rx, rz, steps=6):
    """An oval hole about (cx, cz). One about the middle (cx 0) is given as its left half, which the
    mirror completes."""
    rows = []
    for k in range(steps + 1):
        z = cz - rz + 2.0 * rz * k / steps
        half = rx * math.sqrt(max(0.0, 1.0 - ((z - cz) / rz) ** 2))
        rows.append((round(z, 4), round(max(0.0, cx - half), 4) if cx > 0.0 else 0.0, round(cx + half, 4)))
    return tuple(rows)


def _heart(cx, tip, waist, top, half):
    """A heart as three holes: from its point up to its widest, and a lobe either side above that,
    with a notch of plate rising between them."""
    lobe = top - waist
    return {
        "heart": ((tip, cx, cx), (tip + (waist - tip) * 0.45, cx - half * 0.62, cx + half * 0.62), (waist, cx - half, cx + half)),
        "heart-in": ((waist, cx - half, cx), (waist + lobe * 0.6, cx - half * 0.92, cx - half * 0.18), (top, cx - half * 0.72, cx - half * 0.36)),
        "heart-out": ((waist, cx, cx + half), (waist + lobe * 0.6, cx + half * 0.18, cx + half * 0.92), (top, cx + half * 0.36, cx + half * 0.72)),
    }


def _serene_marks(c, at, mask):
    # Brows lifted and soft, a crescent moon in the wearer's colour on the brow.
    for tenth in range(25, 90):
        x = tenth / 10.0
        c.px(*at(x, 208.6 + 0.05 * (x - 5.5) ** 2 * -1 + 0.6), "teal")
    for x, z in ((0.5, 212.5), (1.5, 213.5), (1.5, 211.5)):
        c.px(*at(x, z), "sig", True)
    for x, z in ((9.5, 201.5), (10.5, 201.5)):
        c.px(*at(x, z), "pink")


def _fury_marks(c, at, mask):
    # Brows driven down to the middle, and a fang either side of the middle of the mouth.
    for tenth in range(15, 100):
        x = tenth / 10.0
        c.px(*at(x, 206.4 + 0.42 * (x - 1.5)), "soot")
        c.px(*at(x, 206.4 + 0.42 * (x - 1.5) + 1.0), "soot")
    for x, z in ((2.5, 197.5), (2.5, 196.5), (3.5, 197.5)):
        c.px(*at(x, z), "white")
    for x, z in ((0.5, 202.5), (0.5, 203.5)):
        c.px(*at(x, z), "wood-dark")


def _fright_marks(c, at, mask):
    # Brows flung up and wavering, and a drop of sweat at the temple.
    for tenth in range(20, 95):
        x = tenth / 10.0
        c.px(*at(x, 211.0 + 0.6 * math.sin(x * 1.4)), "wood-dark")
    for x, z in ((10.5, 208.5), (10.5, 207.5), (9.5, 207.5)):
        c.px(*at(x, z), "sky")


def _sly_marks(c, at, mask):
    # Low level brows, a jewel on the brow, a whisker of a line at the corner of the smile.
    for tenth in range(20, 100):
        x = tenth / 10.0
        c.px(*at(x, 207.4 + 0.18 * (x - 2.0)), "indigo")
    for x, z in ((0.5, 211.5), (0.5, 210.5), (1.5, 211.0)):
        c.px(*at(x, z), "sig", True)
    for x, z in ((7.5, 199.5), (8.5, 200.5)):
        c.px(*at(x, z), "indigo")


def _adoring_marks(c, at, mask):
    # A round of colour on each cheek and small brows lifted in the middle.
    for x, z in ((8.5, 201.5), (9.5, 201.5), (10.5, 201.5), (8.5, 200.5), (9.5, 200.5), (10.5, 200.5)):
        c.px(*at(x, z), "magenta")
    for tenth in range(25, 85):
        x = tenth / 10.0
        c.px(*at(x, 210.4 - 0.2 * (x - 2.5)), "lilac-2")


def _wink_marks(open_eye):
    def marks(c, at, mask):
        # A brow over each eye: arched over the open one, pressed down over the one shut.
        for tenth in range(20, 90):
            x = tenth / 10.0
            c.px(*at(x, (209.8 - 0.06 * (x - 5.5) ** 2) if open_eye else 207.4), "blue")
        if not open_eye:
            # A star on the cheek below the wink.
            for x, z in ((8.5, 201.5), (7.5, 201.5), (9.5, 201.5), (8.5, 200.5), (8.5, 202.5)):
                c.px(*at(x, z), "sig-hi" if (x, z) == (8.5, 201.5) else "sig", True)
    return marks


MASKS.update({
    # Content: a long calm oval, mint, its eyes shut and drooping outward, a small closed smile.
    "serene": Mask(
        "serene",
        outline=((192.0, 3.0), (194.0, 6.5), (197.5, 9.5), (202.0, 10.8), (207.0, 10.5), (211.5, 8.8), (214.5, 5.5), (215.8, 2.0)),
        holes={
            "eye": ((204.7, 4.8, 8.2), (205.3, 2.8, 8.4), (205.9, 2.8, 6.2)),
            "mouth": _smile(4.4, 198.6, 197.7, 196.6, (196.6, 197.2, 197.7, 198.1, 198.6)),
        },
        columns=(2.0, 5.5, 8.5), levels=(201.0, 210.0),
        depth=5.5, bow=3.4, nose=(199.6, 201.0, 204.5, 2.0, 1.8),
        paint=mask_paint("mint", "teal", {None: ("harbour", False), "eye": ("ink", False), "mouth": ("harbour", False)}, _serene_marks)),
    # Fury: red and angular, horned, its eyes slanting down to the middle, its mouth a snarl.
    "fury": Mask(
        "fury",
        outline=((190.8, 1.0), (192.5, 4.5), (196.5, 8.5), (201.0, 11.0), (206.0, 11.8), (211.0, 11.0), (216.0, 10.2)),
        holes={
            "eye": ((203.8, 3.2, 8.4), (205.0, 4.0, 9.0), (206.2, 6.6, 9.0)),
            "mouth": _wail(7.0, 195.0, 198.6, 196.6, (195.0, 195.8, 196.6, 197.6, 198.6)),
            # Between the horns: the plate is cut away from the middle of the crown.
            "notch": ((212.2, 0.0, 0.0), (214.2, 0.0, 4.6), (216.0, 0.0, 7.4)),
        },
        columns=(2.0, 6.0, 9.5), levels=(202.5, 210.0),
        depth=5.5, bow=3.6, nose=(199.8, 201.5, 205.0, 2.4, 2.0),
        paint=mask_paint("glow-red", "wood-dark",
                         {None: ("soot", False), "eye": ("glow-warm", False), "mouth": ("soot", False), "notch": ("soot", False)}, _fury_marks)),
    # Fright: round and yellow, its eyes wide and round, its mouth a round O.
    "fright": Mask(
        "fright",
        outline=((192.5, 2.5), (194.0, 6.0), (197.0, 9.5), (202.0, 11.5), (207.0, 11.5), (211.5, 9.8), (214.5, 6.8), (216.0, 3.0)),
        holes={
            "eye": _oval(5.6, 206.0, 2.7, 2.3),
            "mouth": _oval(0.0, 197.0, 2.1, 2.3),
        },
        columns=(2.0, 6.0, 9.5), levels=(201.5, 210.5),
        depth=5.5, bow=3.6, nose=(200.0, 201.5, 203.4, 1.8, 1.6),
        paint=mask_paint("banana", "brass", {None: ("wood-dark", False), "eye": ("sig", True), "mouth": ("wood-dark", False)}, _fright_marks)),
    # Sly: violet, with a pointed chin, its eyes half shut under level lids, a long thin smile.
    "sly": Mask(
        "sly",
        outline=((190.5, 0.8), (193.0, 4.0), (197.0, 7.5), (202.0, 10.0), (207.0, 11.0), (211.0, 10.5), (214.0, 8.0), (216.0, 4.0)),
        holes={
            "eye": ((204.3, 4.8, 7.4), (205.0, 3.2, 8.8), (205.7, 3.0, 9.4)),
            "mouth": _smile(7.0, 199.2, 198.2, 197.3, (197.3, 197.7, 198.2, 198.7, 199.2)),
        },
        columns=(2.0, 5.5, 8.5), levels=(201.5, 210.0),
        depth=5.5, bow=3.4, nose=(199.8, 201.2, 204.0, 2.2, 1.8),
        paint=mask_paint("lavender", "lilac-2", {None: ("indigo", False), "eye": ("sig", True), "mouth": ("indigo", False)}, _sly_marks)),
    # Adoring: pink, its eyes cut as hearts edged in the wearer's colour, a small open smile.
    "adoring": Mask(
        "adoring",
        outline=((192.0, 2.5), (193.5, 6.0), (196.5, 9.5), (201.5, 11.5), (207.0, 11.5), (211.5, 10.0), (214.8, 6.5), (216.0, 2.5)),
        holes={
            **_heart(5.6, 203.2, 206.0, 207.8, 2.9),
            "mouth": _smile(5.2, 199.2, 197.9, 195.9, (195.9, 196.9, 197.9, 198.6, 199.2)),
        },
        columns=(2.0, 6.0, 9.5), levels=(201.0, 210.5),
        depth=5.5, bow=3.6, nose=(199.4, 201.0, 202.8, 1.8, 1.6),
        paint=mask_paint("pink", "lavender",
                         {None: ("lilac-2", False), "heart": ("sig", True), "heart-in": ("sig", True), "heart-out": ("sig", True),
                          "mouth": ("lilac-2", False)}, _adoring_marks)),
    # The wink: sky blue, its left eye open and round, its right shut, a lopsided grin's worth of smile.
    "wink": Mask(
        "wink",
        outline=((192.0, 2.8), (193.5, 6.0), (196.5, 9.2), (201.0, 11.2), (206.5, 11.5), (211.0, 10.2), (214.5, 6.8), (215.8, 2.8)),
        holes={
            "eye": _oval(5.6, 206.0, 2.3, 2.0),
            "mouth": _smile(6.4, 199.6, 198.2, 196.0, (196.0, 197.1, 198.2, 198.9, 199.6)),
        },
        columns=(2.0, 6.0, 9.5), levels=(201.0, 210.5),
        depth=5.5, bow=3.6, nose=(199.6, 201.2, 203.6, 2.0, 1.8),
        paint=mask_paint("sky", "harbour", {None: ("blue", False), "eye": ("sig", True), "mouth": ("blue", False)}, _wink_marks(True)),
        right=({
            "eye": ((205.4, 4.4, 7.4), (206.0, 3.0, 8.4), (206.5, 3.6, 7.6)),
            "mouth": _smile(6.4, 199.6, 198.2, 196.0, (196.0, 197.1, 198.2, 198.9, 199.6)),
        }, mask_paint("sky", "harbour", {None: ("blue", False), "eye": ("blue", False), "mouth": ("blue", False)}, _wink_marks(False)))),
})

# Where the masks' holder gathers them all when the wearer puts the mask away: the middle of the hollow.
MASK_POINT = (0.0, round(rim_y(204.0, 10.0), 4), 204.0)

# Which mask each look rests in: the one it is named for.
RESTS = {look: look for look in ("comedy", "tragedy")}

# What else a look changes: whether it wears the mantle over the shoulders.
CAPED = {None: True, "comedy": True, "tragedy": False}


def sleeve_weights(p):
    x, _y, z = (float(c) for c in p)
    if x <= 16.5:
        return {"Shoulder.L": 1.0}
    if x <= 30.5:
        return {"Shoulder.L": 0.25, "UpperArm.L": 0.75}
    if x <= 46.5:
        return {"UpperArm.L": 1.0}
    if x <= 54.5:
        return {"UpperArm.L": 0.5, "LowerArm.L": 0.5}
    if x <= 62.5:
        return {"LowerArm.L": 1.0}
    # The hanging lobe of the cuff sways.
    centre = 172.0 if x <= 70.5 else 172.5 if x <= 74.5 else 171.0
    hang = clamp((centre - z) / (14.0 if x <= 70.5 else 10.0 if x <= 74.5 else 17.0))
    sway = hang ** 1.5 * (0.45 if x <= 70.5 else 0.8)
    return blend(("LowerArm.L", 1.0 - sway), ("Sway.Sleeve.L", sway))


def build_arm(b):
    rings = [sleeve_ring(section) for section in SLEEVE]
    lip, inner = sleeve_ring(SLEEVE_LIP), sleeve_ring(SLEEVE_INNER)
    centres = [vec(s[0], s[1], s[2]) for s in SLEEVE]

    @sides
    def wall(k, i):
        under = i in (0, 7)
        return sleeve_wall(under, cuff=k == len(rings) - 2, phase=k + min(i, 7 - i)), f"{k}.{min(i, 7 - i)}"

    with b.solid("sleeve", weights=sleeve_weights):
        b.strip(rings, wall, key="sleeve", closed=True, inside=lambda k, i: tuple((centres[k] + centres[k + 1]) / 2.0),
                anchor=(0.5, 0.0))
        b.fan(centres[0], rings[0], swatch("cloth-deep"), key="sleeve/root", closed=True, inside=tuple(centres[1]))
        b.strip([rings[-1], lip], swatch("sig-lo"), key="sleeve/lip", closed=True, inside=tuple(centres[-2]))
        hollow = (79.0, 0.0, 171.5)
        b.strip([lip, inner], sides(lambda k, i: swatch("night-0")), key="sleeve/inside", closed=True, inside=hollow, inward=True)
        b.wall(inner, Z, swatch("black"), key="sleeve/back", inside=hollow, inward=True)

    ea, eb = frame(X, FRONT)  # ea is down, eb is back: sides 1..3 of a tube face the ground
    with b.solid("wrist", bone="LowerArm.L"):
        outline = ngon(6, 3.4)
        b.loft([place(outline, (72.0, 0, ARM_Z), ea, eb), place(outline, (WRIST_X + 1.0, 0, ARM_Z), ea, eb)],
               (wrap(), "wrap"), cap0=swatch("black"), cap1=swatch("wrap-dark"), key="wrist")

    with b.solid("palm", bone="Hand.L"):
        @sides
        def palm(k, i):
            if k == 1 and i == 6:
                return hand_back
            if k == 1 and i == 2:
                return hand_palm
            return swatch("wrap-mid") if i in (1, 2, 3) or k == 0 else swatch("wrap")

        b.loft([place(rrect(1.8, 5.5, 1.0), (WRIST_X + 0.5, 0, ARM_Z), ea, eb), place(rrect(2.5, 6.5, 1.0), (WRIST_X + 2.5, 0, ARM_Z), ea, eb),
                place(rrect(2.5, 6.5, 1.0), (KNUCKLE_X, 0, ARM_Z), ea, eb)], palm, cap0=swatch("wrap-dark"), cap1=swatch("wrap-dark"), key="palm")

    def finger(name, root, direction, lengths, da, db, half_a, half_b, under, lit=False):
        """One finger, one welded solid: a tube from inside the hand to the tip, with a ring at the
        knuckle and at each joint. A joint's ring follows the two bones that meet there half each,
        so a bent finger stays one piece; before 2026-11-28 each segment was a box of its own, and
        a bent finger came apart into them. The ring inside the hand follows the hand alone, so the
        knuckle bends out of the palm instead of leaving a gap at it. Each ring a step smaller than
        the one before (FINGER_STEP_*), so that the backs of neighbouring fingers never share a plane."""
        root = np.asarray(root, dtype=np.float64)
        direction = np.asarray(direction, dtype=np.float64)
        stations = [-FINGER_SINK, 0.0]
        for length in lengths:
            stations.append(stations[-1] + length)
        bones = ["Hand.L"] + [f"{name}{number}.L" for number in range(1, len(lengths) + 1)]
        # Station k is followed by bones[k - 1] and bones[k] half each; the first by the hand alone, the last by the tip alone.
        follow = [{"Hand.L": 1.0}] + [{bones[k - 1]: 0.5, bones[k]: 0.5} for k in range(1, len(lengths) + 1)] + [{bones[-1]: 1.0}]

        def weights(p):
            s = float((np.asarray(p, dtype=np.float64) - root) @ direction)
            k = int(np.argmin([abs(s - station) for station in stations]))
            return follow[k]

        rings = []
        for k, s in enumerate(stations):
            step = max(k - 1, 0)
            a, w = half_a - FINGER_STEP_THICK * step, half_b - FINGER_STEP_WIDE * step
            if k == len(stations) - 1:
                a, w = (half_a - FINGER_STEP_THICK * (step - 1)) * 0.8, (half_b - FINGER_STEP_WIDE * (step - 1)) * 0.85
            rings.append(place(rrect(a, w), root + direction * s, da, db))

        last = len(stations) - 2

        @sides
        def wall(k, i):
            if k == 0:
                return swatch("wrap-dark")  # inside the hand
            tip = k == last
            return digit(tip, i == under), ("tip-" if tip else "") + ("under" if i == under else "over")

        with b.solid(name, weights=weights):
            b.loft(rings, wall, cap0=swatch("wrap-dark"), cap1=swatch("sig", True) if lit else swatch("wrap-mid"), key="digit")

    # A finger is about 3.4 thick and 2.6 wide at the knuckle, so that there is a gap between it and the next.
    for name, (y, lengths) in FINGERS.items():
        finger(name, (KNUCKLE_X, y, ARM_Z), X, lengths, ea, eb, FINGER_THICK[name], 1.3, under=1, lit=name == "Index")
    ta, tb = frame(THUMB_DIRECTION, -Z)
    finger("Thumb", THUMB_ROOT, THUMB_DIRECTION, THUMB_LENGTHS, ta, tb, 1.5, 1.7, under=0)


def build_boot(b):
    ea, eb = frame(Z, FRONT)
    with b.solid("boot-shaft", bone="LowerLeg.L"):
        b.loft([place(ngon(8, 6.3), (LEG_X, 1.5, 6.0), ea, eb), place(ngon(8, 6.8), (LEG_X, 1.5, 24.0), ea, eb)], (boot_shaft, "shaft"),
               cap0=swatch("soot"), cap1=swatch("leather-dark"), key="boot-shaft")

    fa, fb = frame(-Y, -Z)
    with b.solid("boot", bone="Foot.L"):
        @sides
        def wall(k, i):
            if i in (0, 1, 7):
                return (sole, "sole") if (k == 1 and i == 0) else swatch("soot")
            if k == 0:
                return swatch("leather-dark")
            return (boot_side, "side") if i in (2, 6) else (boot_top, "top") if i == 4 else swatch("leather")

        b.loft([place(rrect(5.5, 3.5, 1.5, cx=LEG_X, cy=3.5), (0, 9.5, 0), fa, fb), place(rrect(6.8, 5.0, 1.5, cx=LEG_X, cy=5.0), (0, 7.5, 0), fa, fb),
                place(rrect(6.8, 5.0, 1.5, cx=LEG_X, cy=5.0), (0, -10.0, 0), fa, fb)], wall, cap0=swatch("leather-dark"), cap1=swatch("soot"),
               up=lambda k, i: Z if i in (2, 6) else None, key="boot")
    with b.solid("boot-toes", bone="Toes.L"):
        @sides
        def wall(k, i):
            if i in (0, 1, 7):
                return (sole, "sole") if (k == 0 and i == 0) else swatch("soot")
            if k == 1:
                return swatch("leather-dark")
            return (toe_cap, "top") if i == 4 else (boot_side, "side") if i in (2, 6) else swatch("leather-dark")

        # A step narrower than the boot it hinges on, for the reason a finger's segments step down.
        b.loft([place(rrect(6.6, 5.0, 1.5, cx=LEG_X, cy=5.0), (0, -10.0, 0), fa, fb), place(rrect(6.6, 4.4, 1.5, cx=LEG_X, cy=4.4), (0, -21.0, 0), fa, fb),
                place(rrect(5.2, 3.0, 1.5, cx=LEG_X, cy=3.0), (0, -25.5, 0), fa, fb)], wall, cap0=swatch("soot"), cap1=swatch("leather-dark"),
               up=lambda k, i: Z if i in (2, 6) else None, key="boot-toes")


def build(b, look=None):
    """The figure, plain or in a look (meta_spec.LOOKS): every mask in the hood, each on its own
    bone, and what CAPED says. Which mask is worn is Unity's to say; the look rests in RESTS's."""
    build_skirt(b)
    build_torso(b)
    build_belt(b)
    build_mantle(b, cape=CAPED[look])
    build_hood(b)
    if look is not None:
        for mask in MASKS.values():
            build_mask(b, mask)
    build_arm(b)
    build_boot(b)
    with b.mirrored():
        build_arm(b)
        build_boot(b)
