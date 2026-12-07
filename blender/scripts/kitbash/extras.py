"""Rabbit ears and tail.

The ears are long, upright and cupped, with a broad rounded tip: a thick
rounded back in the hair's colour, a rolled rim, and a hollow that is pink
from the root to the tip. A tuft of pale fur stands in the hollow at its
foot, and a ring of tufts in the hair's colour hides where each ear roots.
They sit on three-bone chains that physics and the gesture expressions both
move, and root on top of the head, nearer each other than the hat's crown
is wide. The hat has no holes for them. While it is worn Unity moves each
ear's first bone to where the crown meets the brim (hat.py, `ear_seat`;
Spec/gestures.json, `movesWhile`), holds the ears in poses of their own
(`posesWhile`) and turns up the shape key `EAR_SHAPE`, which pinches the
foot of the ear to a narrow neck where it comes through and gathers what is
below the root, and the collar of tufts, into that point: an ear squeezed
through a gap too small for it, with nothing of it under the brim.

The tail is a scut: short, tapered and turned up, darker on top and pale
underneath, with tufts breaking its outline. Not a pom-pom.
"""

import math

import numpy as np
from mathutils import Vector

from . import common, hair, rig, sweep
from .common import smoothstep

# Left ear, in metres from the skull's centre: where it roots, and the path to its tip.
EAR_ROOT = np.array((0.090, 0.012, 0.108))
EAR_GUIDE = np.array(((-0.012, -0.002, -0.030), (0.0, 0.0, 0.0), (0.014, 0.006, 0.105), (0.040, 0.020, 0.222), (0.070, 0.040, 0.325)))
EAR_HALF_WIDTH = 0.064
EAR_DEPTH = 0.74            # how thick the ear is front to back, as a fraction of its half-width
# The ear's open side faces this way (left ear); the right ear mirrors it.
EAR_FRONT = np.array((0.30, -0.95, 0.0))
EAR_JOINTS = (0.085, 0.36, 0.66, 1.0)     # fractions of the path where Ear1, Ear2, Ear3 start, and the tip
# The ears' shape key for while the hat is worn, and its pinch: how much of its width and of its depth
# the ear keeps at the root, and how far along the ear (as a fraction) it is before it has all of both.
EAR_SHAPE = "EarsUnderHat"
EAR_PINCH = (0.24, 0.50, 0.24)
HAT_TILE = "outfit.default.hat"

# Cross-sections as (across, towards the back) on a unit half-width. The back is a dome,
# the front has a rolled rim at each edge and is hollow between them.
EAR_PROFILES = {
    # The rim rolls forward past the edge, then steps down a wall into the hollow: that step is
    # the crease that keeps the front from reading as a flat card.
    "full": [(-1.0, 0.10), (-0.80, 0.62), (-0.36, 0.94), (0.36, 0.94), (0.80, 0.62), (1.0, 0.10),
             (0.93, -0.20), (0.70, -0.16), (0.56, 0.26), (0.0, 0.48), (-0.56, 0.26), (-0.70, -0.16), (-0.93, -0.20)],
    "lite": [(-1.0, 0.10), (-0.55, 0.85), (0.55, 0.85), (1.0, 0.10), (0.80, -0.14), (0.0, 0.50), (-0.80, -0.14)],
}
# Sides of each profile (by the index of their first point): the hollow inside, and the walls down into it.
EAR_INSIDE = {"full": (8, 9), "lite": (4, 5)}
EAR_WALLS = {"full": (7, 10), "lite": ()}
# The pale fur in the hollow at the ear's foot: (fraction along the ear where a lock roots, how far across
# the hollow from -1 to 1, its length as a fraction of the ear's, its half-width in metres).
EAR_FUR = {
    "full": ((0.07, -0.52, 0.30, 0.016), (0.06, -0.19, 0.40, 0.020), (0.06, 0.17, 0.43, 0.021), (0.07, 0.50, 0.32, 0.016),
             (0.13, -0.36, 0.25, 0.013), (0.13, 0.0, 0.31, 0.015), (0.13, 0.36, 0.26, 0.013)),
    "lite": ((0.06, -0.30, 0.37, 0.023), (0.06, 0.30, 0.40, 0.023), (0.12, 0.0, 0.29, 0.017)),
}

# The tail's centre line from where it roots on the back (x left, y back, z up), and its radius along it.
TAIL_GUIDE = np.array(((0.0, -0.024, -0.010), (0.0, 0.040, 0.000), (0.0, 0.088, 0.026), (0.0, 0.122, 0.066), (0.0, 0.138, 0.110)))
TAIL_RADII = (0.020, 0.037, 0.042, 0.030, 0.008)
TAIL_FLATTEN = (1.25, 0.66)     # wider than it is thick
TAIL_SCALE = 1.4                # the whole tail, tufts and all, about its root: big enough to show over the skirt
# Tufts that break up the outline: (fraction along the tail, sideways lean, half-width).
TAIL_TUFTS = ((0.46, 1.0, 0.021), (0.46, -1.0, 0.021), (0.72, 0.8, 0.019), (0.72, -0.8, 0.019), (0.60, 0.0, 0.020))


def _mirror(points, sign):
    return np.asarray(points, dtype=np.float64) * (sign, 1.0, 1.0)


def ear_guide(armature, sign):
    return hair.skull_centre(armature) + _mirror(EAR_ROOT, sign) + _mirror(EAR_GUIDE, sign)


def _ear_width(fraction):
    """Half-width along the ear, as a fraction of its widest: narrow at the root, a rounded tip."""
    rise = 0.52 + 0.48 * smoothstep(0.0, 0.40, fraction)
    fall = np.sqrt(np.clip(1.0 - (np.clip(fraction - 0.55, 0.0, None) / 0.45) ** 2.6, 0.0, 1.0))
    return rise * fall


def _ear_bones(armature):
    rows = []
    for side, sign in (("L", 1.0), ("R", -1.0)):
        path = sweep.spline(ear_guide(armature, sign), 40)
        joints = [path[int(round(f * 40))] for f in EAR_JOINTS]
        front = _mirror(EAR_FRONT, sign)
        for i in range(3):
            rows.append((f"Ear{i + 1}.{side}", joints[i], joints[i + 1], "Head" if i == 0 else f"Ear{i}.{side}", tuple(front)))
    return rows


def build_ears(ctx):
    armature, level, detail = ctx["armature"], ctx["level"], ctx["detail"]
    rig.add_bones(armature, _ear_bones(armature))
    segments = max(8, int(round(18 * detail)))
    part = common.Part("Ears", "always")
    profile = EAR_PROFILES[level]
    inside = EAR_INSIDE[level]
    n = len(profile)
    fractions = []
    for side, sign in (("L", 1.0), ("R", -1.0)):
        path = sweep.spline(ear_guide(armature, sign), segments)
        # Stations bunch towards the tip, where the outline curves fastest.
        stations = [1.0 - (1.0 - i / segments) ** 1.5 for i in range(segments)]
        back = -_mirror(EAR_FRONT, sign)
        _tangent, across, outward = sweep.frames(path, facing=back)
        rings = []
        for t in stations:
            at = t * segments
            i, f = min(int(at), segments - 1), at - min(int(at), segments - 1)
            centre = path[i] * (1 - f) + path[i + 1] * f
            a = across[i] * (1 - f) + across[i + 1] * f
            o = outward[i] * (1 - f) + outward[i + 1] * f
            half = EAR_HALF_WIDTH * float(_ear_width(t))
            rings.append(part.verts([centre + a * (x * half * sign) + o * (y * half * EAR_DEPTH) for x, y in profile]))
            fractions.append([(side, t)] * n)

        def swatch(_r, s):
            # The whole hollow is pink, from the root to the tip: a patch of it that stopped short would
            # read as paint on the ear and not as its inside.
            if s in inside:
                return "ear-inner"
            return "hair-shade" if s in EAR_WALLS[level] else "hair"

        part.loft(rings, swatch, flip=sign < 0)
        tip = part.vert(path[-1])
        fractions.append([(side, 1.0)])
        for s in range(n):
            triangle = (rings[-1][s], rings[-1][(s + 1) % n], tip)
            part.face(triangle[::-1] if sign < 0 else triangle, swatch(0, s))

        # Fur in the hollow at the foot of the ear: pale locks that root on its floor and lie up it,
        # modelled and not painted, so that they catch the light and the eye as fur does.
        floor = EAR_DEPTH * 0.40        # the hollow's floor in the profile, short of its deepest
        for at, aside, length, width in EAR_FUR[level]:
            points = []
            for step, proud in ((0.0, 0.0), (0.45, 0.016), (1.0, 0.030)):
                t = at + length * step
                position = t * segments
                i, f = min(int(position), segments - 1), position - min(int(position), segments - 1)
                centre = path[i] * (1 - f) + path[i + 1] * f
                a = across[i] * (1 - f) + across[i + 1] * f
                o = outward[i] * (1 - f) + outward[i + 1] * f
                half = EAR_HALF_WIDTH * float(_ear_width(t))
                # Locks fan a little as they rise, and their tips stand off the floor towards the front.
                points.append(centre + a * (aside * (1.0 + 0.35 * step) * half * 0.56 * sign) + o * (half * floor - proud))
            before = len(part.co)
            sweep.strand(part, points, [width, width * 0.85, 0.002], 0.6, 3 if level == "full" else 2, level,
                         "ear-fur", "ear-fur", facing=-outward[0])
            fractions.append([(side, at + length * 0.5)] * (len(part.co) - before))

        # Fur at the root: a ring of short tufts leaning out from the base of the ear.
        root, lean = path[0], path[2] - path[0]
        lean = lean / np.linalg.norm(lean)
        tufts = 7 if level == "full" else 3
        for k in range(tufts):
            angle = 2.0 * math.pi * (k + 0.5) / tufts
            out = across[0] * math.cos(angle) + outward[0] * math.sin(angle)
            # Kept short and leaning out: a collar round the foot of the ear, not a mane.
            start = root + lean * 0.004 + out * 0.016
            end = start + lean * (0.018 + 0.006 * math.sin(k * 2.4)) + out * 0.026
            before = len(part.co)
            sweep.strand(part, [start, (start + end) / 2 + out * 0.006, end], [0.011, 0.010, 0.002], 0.7,
                         3 if level == "full" else 2, level, "hair", "hair-shade", facing=out)
            fractions.append([(side, 0.0)] * (len(part.co) - before))
    obj = part.to_object(ctx["collection"], armature, ctx["material"], ctx["palette"], ctx["tiles"], sharp_angle=42.0)

    flat = [entry for group in fractions for entry in group]
    count = len(obj.data.vertices)
    if len(flat) != count:
        raise RuntimeError(f"ears: {count} vertices but {len(flat)} weights")
    table = {"Head": np.zeros(count)}
    for side in "LR":
        for i in range(3):
            table[f"Ear{i + 1}.{side}"] = np.zeros(count)
    for index, (side, fraction) in enumerate(flat):
        # Each bone takes over from the one below it across a short blend around its joint. The
        # first has taken over by the root: from there up the ear is its bones' alone, so that it
        # can be moved whole (the hat does), and the blend is in the foot that is inside the head.
        take = [float(smoothstep(joint - 0.07, joint + (0.0 if number == 0 else 0.07), fraction))
                for number, joint in enumerate(EAR_JOINTS[:3])]
        table["Head"][index] = 1.0 - take[0]
        table[f"Ear1.{side}"][index] = take[0] * (1.0 - take[1])
        table[f"Ear2.{side}"][index] = take[1] * (1.0 - take[2])
        table[f"Ear3.{side}"][index] = take[2]
    common.set_weights(obj, table)
    common.add_shape(obj, EAR_SHAPE, _ears_under_hat(armature, common.coords(obj.data), flat, table["Head"]))
    return obj


def _ears_under_hat(armature, positions, flat, of_head):
    """Where the ears' vertices are while the hat is worn, before the bones move them.

    From the root up the ear is pinched about its centre line, most at the
    root. Whatever is below the root, and the collar of tufts round it, is
    gathered into the root: the head's share of each vertex stays where the
    head is while the ear's first bone goes to its seat on the hat, so each
    is put where the two shares will meet at that seat.
    """
    from . import hat
    centre = hair.skull_centre(armature)
    keep_width, keep_depth, reach = EAR_PINCH
    worn = np.array(positions, dtype=np.float64)
    count = 240
    for side, sign in (("L", 1.0), ("R", -1.0)):
        dense = sweep.spline(ear_guide(armature, sign), count)
        _tangent, across, outward = sweep.frames(dense, facing=-_mirror(EAR_FRONT, sign))
        root = dense[int(round(EAR_JOINTS[0] * count))]
        move = hat.ear_seat(centre, sign) - root
        if side == "L":
            _check_move(move)
        for index, (owner, fraction) in enumerate(flat):
            if owner != side:
                continue
            nearest = int(np.argmin(np.linalg.norm(dense - worn[index], axis=1)))
            along = nearest / count
            if fraction == 0.0 or along <= EAR_JOINTS[0]:
                worn[index] = root + of_head[index] * move
                continue
            eased = float(smoothstep(EAR_JOINTS[0], EAR_JOINTS[0] + reach, along))
            offset = worn[index] - dense[nearest]
            wide, deep = offset @ across[nearest], offset @ outward[nearest]
            worn[index] = (worn[index] - across[nearest] * wide * (1.0 - keep_width) * (1.0 - eased)
                           - outward[nearest] * deep * (1.0 - keep_depth) * (1.0 - eased))
    return worn


def _check_move(move):
    """Unity moves the ear's root by the numbers in gestures.json; they have to be the ones the hat was made with."""
    import cass_spec
    given = cass_spec.load_gestures().get("movesWhile", {}).get(HAT_TILE, {}).get("Ear1")
    # [out, forward, up] of the left ear: +x is its out, -y the way the avatar faces.
    made = [round(float(move[0]), 3), round(float(-move[1]), 3), round(float(move[2]), 3)]
    if given is None or any(abs(a - b) > 0.0006 for a, b in zip(given, made)):
        raise RuntimeError(f"ears: the hat seats the ears at {made} from their roots, but Spec/gestures.json moves them by {given}; "
                           f"set movesWhile.\"{HAT_TILE}\".Ear1 to {made}")


def build_tail(ctx):
    armature, level, detail = ctx["armature"], ctx["level"], ctx["detail"]
    hips = np.array(rig.head_of(armature, "Hips"))
    # Root on the small of the back, where the shorts' seat is.
    tree = common.bvh_of(ctx["skin"])
    height = hips[2] - 0.020
    hit = tree.ray_cast(Vector((0.0, 0.5, height)), Vector((0.0, -1.0, 0.0)), 1.0)
    if hit[0] is None:
        raise RuntimeError("tail: could not find the back of the hips")
    root = np.array(hit[0])
    guide = root + TAIL_GUIDE * TAIL_SCALE
    segments = max(5, int(round(9 * detail)))
    around = max(6, int(round(12 * detail / 2)) * 2)
    path = sweep.spline(guide, segments)
    radii = np.asarray(sweep.resample(TAIL_RADII, segments)) * TAIL_SCALE
    # "Outward" is the tail's upper side.
    tangent, across, outward = sweep.frames(path, facing=(0.0, -0.45, 1.0))

    part = common.Part("Tail", "always")
    rings = []
    for i in range(segments + 1):
        ring = []
        for k in range(around):
            angle = 2.0 * math.pi * k / around
            ring.append(path[i] + across[i] * (math.cos(angle) * radii[i] * TAIL_FLATTEN[0])
                        + outward[i] * (math.sin(angle) * radii[i] * TAIL_FLATTEN[1]))
        rings.append(part.verts(ring))
    # Darker on top, in the hair's shade; pale underneath, as on a rabbit.
    part.loft(rings, lambda r, k: "hair-shade" if k < around // 2 else "ear-fur")
    tip = path[-1] + (path[-1] - path[-2]) * 0.6
    part.fan(rings[-1], tip, "ear-fur")
    for fraction, lean, width in TAIL_TUFTS:
        i = min(segments - 1, int(round(fraction * segments)))
        sideways = across[i] * lean if lean else outward[i]
        # Every tuft roots inside the tail. The tail is thinner than it is wide, so the one on
        # top starts much nearer the centre line than the ones at the sides, and lies flatter.
        start = path[i] + sideways * (radii[i] * (0.7 if lean else 0.25))
        width = width * TAIL_SCALE
        reach = (sideways * (0.022 if lean else 0.010) + tangent[i] * 0.036) * TAIL_SCALE
        sweep.strand(part, [start, start + reach * 0.55 + tangent[i] * (0.006 * TAIL_SCALE), start + reach], [width, width * 0.75, 0.002], 0.7,
                     2, level, "hair-shade" if not lean else "hair", "ear-fur", facing=outward[i])
    obj = part.to_object(ctx["collection"], armature, ctx["material"], ctx["palette"], ctx["tiles"], sharp_angle=50.0)

    middle = path[len(path) // 2]
    rig.add_bones(armature, [
        ("Tail1", path[0] + (path[1] - path[0]) * 0.3, middle, "Hips", (0.0, 0.0, 1.0)),
        ("Tail2", middle, tip, "Tail1", (0.0, 0.0, 1.0)),
    ])
    co = common.coords(obj.data)
    along = (co - path[0]) @ ((tip - path[0]) / np.linalg.norm(tip - path[0])) / np.linalg.norm(tip - path[0])
    first = smoothstep(0.0, 0.22, along)
    second = smoothstep(0.42, 0.62, along)
    common.set_weights(obj, {"Hips": 1.0 - first, "Tail1": first * (1.0 - second), "Tail2": first * second})
    return obj
