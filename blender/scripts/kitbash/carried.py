"""The bones that carry the tiered skirt and the vest's hem with the legs and a loose cuff with the hand, and what hangs on them.

The western skirt hangs on chains that physics swings and colliders keep off
the legs (garments._skirt_bones). Physics comes after the leg: in a quick
step the leg is through the cloth before the chain is pushed out, and Android
and iOS have no such chains at all. The tiered skirt (casual.py, `prairie`)
goes with the legs by constraints instead, which Unity works out in the same
frame, on every platform (skeleton.json, `follow`; the cuff's is `tilt`):

    SkirtLap    hangs from the hips and turns as the thigh turns, nearly all the way: the front, down to the knee
    SkirtShin   hangs from the lap at the knee and bends with it a little over half as far: the front, below the knee
    SkirtSeat   hangs from the thigh and swings back with the knee: the back, which a heel would come through
    SkirtHem    under the shin, and SkirtTrail under the seat: the lowest part of the cloth, which physics swings on PC
    VestFlap    hangs from the hips and takes a share of the thigh's turn: the hem of the vest, over the skirt or the thighs
    Cuff        hangs from the forearm at the wrist and leans the way the hand is bent: the cuff of a loose sleeve

What each takes was tried on some thousand poses of the legs: walking,
sitting, kneeling, dancing, and at random.

The cuff is a ring, and is carried as one. On the forearm alone it stood
still while the hand bent, and the heel of the thumb came out through it at
45 degrees; shared between the hand and the forearm point by point it is
wrung when the hand turns over (casual.LOOSE), and so is the sleeve behind a
cuff that takes any of that turn. A bone of its own tilts it whole, and only
tilts it (skeleton.json, `tilt`). blender/scripts/cuffs.py measures both.

Each bone lies as the bone it follows does, so that a turn of the one is
the same turn of the other whatever each hangs from. All heights here are
those of the skeleton as the generator makes it, before a figure in heels is
stood up.
"""

import math

import numpy as np

from . import common, rig

LAP = (0.078, -0.080, 0.9795)
SEAT = (0.078, 0.030, 1.0095)
FLAP = (0.100, -0.130, 1.0895)
SHIN_AT = (0.078, -0.021)          # at the height of the knee
LENGTH = 0.12
# The swinging bones lie along the cloth: bearing from straight ahead, and where they start and end.
HEM = (40.0, 0.560, 0.320)
TRAIL = (140.0, 0.560, 0.320)

# The skirt's own shape, without its folds: half-width, half-depth and centre at a height.
WAIST, BOTTOM = 1.0835, 0.3195

# Where the front of the skirt lets go of the hips, and the back; the knee, and how far above and
# below it one bone takes over from the next; the bearings between which the front becomes the back.
FRONT, BACK = (0.9495, 1.0845), (0.9695, 1.0795)
KNEE, KNEE_BLEND = 0.5745, 0.09
SIDES = (55.0, 125.0)
SWING = (0.340, 0.485)             # what physics may swing: all of it at the first height, none at the second
# Half the width over which one leg's cloth becomes the other's, at the top and at the hem. At the hem it is wider than
# the skirt is, so the cloth between the legs is always shared: changed over in 7 cm it folded into a crease down the
# middle, front and back, as soon as one leg went ahead of the other (69 degrees across an edge at a run, now under 40).
MIDDLE = (0.100, 0.240)
# The back's is wider still: it goes with the thighs whole, and with the knees apart on a chair or the floor what was
# one leg's pulled away from what was the other's (48 degrees across an edge down the middle of the seat, now 15).
BACK_MIDDLE = (0.220, 0.300)
# The vest: where its hem lets go of the hips, how much of that its back takes, and where it is still the body's.
VEST_HEM, VEST_BACK, VEST_BODY = (1.0195, 1.1095), 0.3, (1.0875, 1.1545)
MIDDLE_Y = -0.045
# A loose sleeve: how far up the forearm from the wrist the cuff's turn has faded out, and from where on it has all of it.
CUFF = (0.090, 0.015)


def oval(z):
    """Half-width, half-depth and centre (front to back) of the skirt at a height."""
    t = np.clip((WAIST - z) / (WAIST - BOTTOM), 0.0, 1.0)
    grow = common.smoothstep(0.0, 0.22, t) * 0.036 + 0.165 * t + 0.105 * t ** 2.1
    return 0.1375 + grow, 0.0895 + grow + 0.012 * common.smoothstep(0.0, 0.22, t), -0.047 + 0.030 * t


def on_cloth(bearing, z, inside=0.0):
    """A point of the skirt's shape, `bearing` degrees from straight ahead towards the left."""
    wide, deep, middle = oval(z)
    angle = math.radians(bearing)
    return np.array(((wide - inside) * math.sin(angle), middle - (deep - inside) * math.cos(angle), z))


def add_bones(armature):
    """Every wardrobe has them, since one skeleton carries them all; what hangs on none of them loses them in the build."""
    rows = []
    knee = rig.head_of(armature, "LowerLeg.L").z
    for side, sign in (("L", 1.0), ("R", -1.0)):
        thigh, shank = (armature.data.bones[f"{name}.{side}"] for name in ("UpperLeg", "LowerLeg"))

        def along(bone, name, at, parent):
            head = np.array(at) * (sign, 1.0, 1.0)
            way = np.array((bone.tail_local - bone.head_local).normalized())
            rows.append((name, head, head + way * LENGTH, parent, tuple(bone.matrix_local.to_3x3().col[2])))

        along(thigh, f"VestFlap.{side}", FLAP, "Hips")
        along(thigh, f"SkirtLap.{side}", LAP, "Hips")
        along(shank, f"SkirtShin.{side}", (*SHIN_AT, knee), f"SkirtLap.{side}")
        along(shank, f"SkirtSeat.{side}", SEAT, f"UpperLeg.{side}")
        for name, (bearing, top, bottom), parent in (("SkirtHem", HEM, "SkirtShin"), ("SkirtTrail", TRAIL, "SkirtSeat")):
            out = (sign * math.sin(math.radians(bearing)), -math.cos(math.radians(bearing)), 0.0)
            rows.append((f"{name}.{side}", on_cloth(sign * bearing, top), on_cloth(sign * bearing, bottom), f"{parent}.{side}", out))
        hand = armature.data.bones[f"Hand.{side}"]
        along(hand, f"Cuff.{side}", np.array(hand.head_local) * (sign, 1.0, 1.0), f"LowerArm.{side}")
    rig.add_bones(armature, rows)


def _bearing(co, middle):
    return np.degrees(np.arctan2(np.abs(co[:, 0]), -(co[:, 1] - middle)))


def skirt_weights(co):
    """What each point of the tiered skirt hangs on."""
    smoothstep = common.smoothstep
    z = co[:, 2]
    back = smoothstep(*SIDES, _bearing(co, MIDDLE_Y + 0.02 * np.clip((WAIST - z) / 0.76, 0.0, 1.0)))
    hips = (1.0 - back) * smoothstep(*FRONT, z) + back * smoothstep(*BACK, z)
    # Which leg's it is. It changes over in the middle, softly.
    top, hem = ((1.0 - back) * front + back * rear for front, rear in zip(MIDDLE, BACK_MIDDLE))
    half = top + (hem - top) * (1.0 - smoothstep(0.3695, 0.9195, z))
    left = smoothstep(-1.0, 1.0, co[:, 0] / half)
    below = 1.0 - smoothstep(KNEE - KNEE_BLEND, KNEE + KNEE_BLEND, z)
    swings = 1.0 - smoothstep(*SWING, z)
    table = {"Hips": hips}
    for side, mine in (("L", left), ("R", 1.0 - left)):
        mine = mine * (1.0 - hips)
        table[f"SkirtLap.{side}"] = mine * (1.0 - back) * (1.0 - below)
        table[f"SkirtShin.{side}"] = mine * (1.0 - back) * below * (1.0 - swings)
        table[f"SkirtHem.{side}"] = mine * (1.0 - back) * below * swings
        table[f"SkirtSeat.{side}"] = mine * back * (1.0 - swings)
        table[f"SkirtTrail.{side}"] = mine * back * swings
    return table


def cuff_weights(co, table, armature):
    """The weights of a loose sleeve (`table`), with the end of it given from the forearm to the cuff's own bone."""
    out = dict(table)
    for side in "LR":
        arm = f"LowerArm.{side}"
        if arm not in out:
            continue
        elbow, wrist = (np.array(rig.head_of(armature, name)) for name in (arm, f"Hand.{side}"))
        along = (wrist - elbow) / np.linalg.norm(wrist - elbow)
        cuff = common.smoothstep(-CUFF[0], -CUFF[1], (co - wrist) @ along)
        out[f"Cuff.{side}"] = out[arm] * cuff
        out[arm] = out[arm] * (1.0 - cuff)
    return out


def vest_weights(co, table):
    """The weights of the vest (`table`, the sweater's under it), with its hem given to the flaps."""
    smoothstep = common.smoothstep
    z = co[:, 2]
    front = 1.0 - smoothstep(50.0, 115.0, _bearing(co, MIDDLE_Y))
    flaps = (1.0 - smoothstep(*VEST_HEM, z)) * (front + (1.0 - front) * VEST_BACK)
    hem = 1.0 - smoothstep(*VEST_BODY, z)
    out = {name: values * (1.0 - hem) for name, values in table.items()}
    out["Hips"] = out.get("Hips", 0.0) + hem * (1.0 - flaps)
    out["VestFlap.L"] = hem * flaps * (co[:, 0] > 0.0)
    out["VestFlap.R"] = hem * flaps * (co[:, 0] <= 0.0)
    return out
