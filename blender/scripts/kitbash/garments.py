"""The outfit: sweater, denim shorts and cowboy boots, and the pieces that can be worn instead of or over them.

The sweater and the shorts are shells cut from the body (see shell.py). The
boots are lofted around the lower leg and foot, measuring the skin as they
go. Stitching, seams and pockets are laid on afterwards (detail.py). The
skirt, an alternative to the shorts, is lofted round the hips and legs and
wears the atlas's painted gingham. The vest and neckerchief are a layer over
the sweater, on a tile of their own.
All lengths are in metres on the finished, scaled figure; anything that
depends on where the body is reads the skeleton.

`detail` is 1.0 for the full level and lower for lite. Shells get their
resolution from the body level they are cut from; `detail` sets how finely
lofted parts are divided, how much a coarse shell may be relaxed, and
whether the laid-on details are made at all.
"""

import math
import types

import bmesh

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import cass_spec

from . import atlas, cloth, common, rig, sweep
from .common import smoothstep
from .detail import Applique, Surface
from .shell import Shell, around_axis, ring_scaled, ring_to_radius

SWEATER_SEGMENTS = ("Chest_01", "Chest_02", "Spine", "Shoulder", "UpperArm", "Elbow", "LowerArm")
SHORTS_SEGMENTS = ("Hips", "UpperLeg_01")

# "scoop" is an open U at the front; "crew" closes round the base of the neck.
NECKLINE = "crew"
# How steeply the neckline climbs from the middle towards the shoulders (metres per metre squared).
NECK_CLIMB = 3.2
SWEATER_HEM = 0.090        # how far below the waist the sweater ends
SWEATER_SQUARE = 2.6       # the tube's cross-section: 2 is an ellipse, more is squarer
SWEATER_HEM_RIB = 0.042    # the height of the ribbed band at the hem
SWEATER_RIB = 0.955        # how far the ribbed band draws in from the tube above it
SWEATER_EASE = 0.009       # room between the hem band and what is worn under it
# Room between the body and the tube at the waist: at the sides, in front and behind. The tube
# is drawn in to this from the chest, and opens again below it to pass round the hips.
SWEATER_NIP = (0.030, 0.020, 0.034)
SWEATER_HEM_FREE = 0.7     # how much of the thighs' pull on the hem is given to the hips instead


def _relaxed(count, detail):
    """Relaxing shrinks a coarse shell far more than a fine one."""
    return max(2, int(round(count * detail * detail)))


def _oval(x, y, half_width, half_depth, square=None):
    """How far (x, y) is from the centre of a squarish oval, as a fraction of the way to its edge."""
    n = SWEATER_SQUARE if square is None else square
    return np.maximum((np.abs(x / half_width) ** n + np.abs(y / half_depth) ** n) ** (1.0 / n), 1e-9)


def _oval_ring(co, centre_y, half_width, half_depth, z, square=None):
    """A ring's vertices set on a horizontal oval at height `z`, each keeping its bearing from the axis."""
    rho = _oval(co[:, 0], co[:, 1] - centre_y, half_width, half_depth, square)
    return np.stack([co[:, 0] / rho, centre_y + (co[:, 1] - centre_y) / rho, np.full(len(co), z)], axis=1)


def top_shell(ctx, swatch):
    """The shell every top is finished from: a tube below the arms, loose sleeves, a neckline cut and faired.

    Returns its open rims (`hem`, `cuffs` by side, `collar`) and the numbers
    the bands are grown with. What is worn with a top is fitted to this shape
    (the skirt's waistband to the tube, the layer over it to the drape and the
    neckline), so every wardrobe's top starts here and differs in its bands.
    """
    armature, detail = ctx["armature"], ctx["detail"]
    shoulder = np.array(rig.head_of(armature, "UpperArm.L"))
    wrist = np.array(rig.head_of(armature, "Hand.L"))
    chest = np.array(rig.head_of(armature, "Chest"))
    neck = np.array(rig.head_of(armature, "Neck"))
    armpit = shoulder[2] - 0.065

    shell = Shell(ctx["skin"], SWEATER_SEGMENTS, swatch)
    shell.inflate(0.010)

    # Rims: each is cut straight, just inside the saw-toothed edge of the body segment.
    hem = shell.cut_rim(shell.loop_where(lambda c: abs(c[0]) < 0.1 and c[2] < chest[2] - 0.05), (0, 0, -1))
    cuffs = {sign: shell.cut_rim(shell.loop_where(lambda c, sign=sign: c[0] * sign > 0.4), (sign, 0, 0)) for sign in (1.0, -1.0)}
    waist = float(np.mean([v.co.z for v in hem]))
    low = waist - SWEATER_HEM

    # Below the arms the sweater is a tube that owes nothing to the waist under it: an ellipse
    # at every height, a little wider than the ribcage at the top and, at the hem, as big as it
    # has to be for the ribbed band to pass round what is worn underneath. Every vertex there is
    # put on it, in or out, so the body's shape cannot show and the hem has no ledge. A tube much
    # wider than this swamps the arms and the head.
    top = np.array((0.140, chest[1] + 0.004, 0.096))                      # half-width, centre y, half-depth
    bottom = np.array((0.152, chest[1] + 0.004, 0.100))
    if ctx.get("shorts") is not None:
        under = common.coords(ctx["shorts"].data)
        under = under[(under[:, 2] > low - 0.01) & (under[:, 2] < waist + 0.01)]
        if len(under):
            front, back = under[:, 1].min(), under[:, 1].max()
            fit = np.array((np.abs(under[:, 0]).max(), (front + back) / 2.0, (back - front) / 2.0))
            rho = _oval(under[:, 0], under[:, 1] - fit[1], fit[0], fit[2]).max()
            fit[0], fit[2] = fit[0] * rho + SWEATER_EASE, fit[2] * rho + SWEATER_EASE
            # The band is drawn in from the tube by SWEATER_RIB; the tube is that much bigger than the fit.
            bottom = np.array((max(bottom[0], fit[0] / SWEATER_RIB), fit[1], max(bottom[2], fit[2] / SWEATER_RIB)))
    # At the waist the tube is the body's own outline and some room, not the hem's: a sweater as
    # wide as the hips all the way up is a box.
    skin = common.coords(ctx["skin"].data)
    girth = skin[(np.abs(skin[:, 2] - waist) < 0.015) & (np.abs(skin[:, 0]) < 0.2)]
    if ctx.get("shorts") is not None:
        worn = common.coords(ctx["shorts"].data)
        girth = np.concatenate([girth, worn[np.abs(worn[:, 2] - waist) < 0.015]])
    front, back = girth[:, 1].min() - SWEATER_NIP[1], girth[:, 1].max() + SWEATER_NIP[2]
    nip = np.array((np.abs(girth[:, 0]).max() + SWEATER_NIP[0], (front + back) / 2.0, (back - front) / 2.0))
    nip[0], nip[2] = min(nip[0], bottom[0]), min(nip[2], bottom[2])
    print(f"sweater: waist {waist:.3f}, hem {low:.3f}, tube at the waist {np.round(nip, 3)}, at the hem {np.round(bottom, 3)}")

    def tube(z):
        # 1 at the armpit, 0 at the waist.
        blend = smoothstep(waist - 0.02, armpit - 0.02, z)[:, None]
        return nip + (top - nip) * blend

    def drape(co):
        out = co.copy()
        half_width, centre_y, half_depth = tube(co[:, 2]).T
        rho = _oval(co[:, 0], co[:, 1] - centre_y, half_width, half_depth)
        # Near the armpit only what is inside the tube is pushed out to it; lower down, where
        # there is no arm to drag in, everything is put on it.
        push = 1.0 - smoothstep(armpit - 0.03, armpit + 0.05, co[:, 2])
        pull = 1.0 - smoothstep(armpit - 0.11, armpit - 0.03, co[:, 2])
        grow = 1.0 + (1.0 / rho - 1.0) * np.where(rho < 1.0, push, pull)
        out[:, 0] = co[:, 0] * grow
        out[:, 1] = centre_y + (co[:, 1] - centre_y) * grow

        # Sleeves: loose from the dropped shoulder, a little fuller towards the cuff.
        for sign in (1.0, -1.0):
            a, b = shoulder * (sign, 1, 1), wrist * (sign, 1, 1)
            t, _foot, radial = around_axis(out, a, b)
            distance = np.maximum(np.linalg.norm(radial, axis=1), 1e-6)
            loose = 0.049 + 0.011 * smoothstep(0.0, 0.85, t)
            arm = smoothstep(0.02, 0.22, t) * (out[:, 0] * sign > 0)
            push = np.maximum(loose - distance, 0.0) * arm
            out += radial / distance[:, None] * push[:, None]
        return out

    shell.reshape(drape)

    # The neckline is a plane through the nape and a point on the chest, so it is an oval, lower in front.
    crew = NECKLINE == "crew"
    nape = np.array((0.0, neck[1] + (0.056 if crew else 0.060), neck[2] + (0.054 if crew else 0.056)))
    front = np.array((0.0, neck[1] - (0.070 if crew else 0.108), neck[2] + (-0.002 if crew else -0.050)))
    slope = front - nape
    opening = np.array((0.0, slope[2], -slope[1]))
    opening = opening / np.linalg.norm(opening) * (1.0 if opening[2] > 0 else -1.0)
    middle = (nape + front) / 2.0
    # A plane low enough for the front would also slice the tops of the shoulders, so the cut is
    # made with the shell bent: sunk towards the sides beforehand and raised again after, which
    # turns the plane into a U that climbs to the shoulders.
    def bend(co, amount):
        out = co.copy()
        out[:, 2] -= amount * NECK_CLIMB * np.minimum(np.abs(co[:, 0]), 0.2) ** 2
        return out

    shell.reshape(lambda co: bend(co, 1.0))
    collar = shell.cut_within(shell.loop_where(lambda c: abs(c[0]) < 0.05 and c[2] > neck[2] - 0.05), nape, opening)
    shell.reshape(lambda co: bend(co, -1.0))
    shell.smooth_loop(collar, 6)
    shell.relax(_relaxed(16, detail))
    # Relaxing draws the sleeves and the tube in again, most of all on a coarse shell; put the room back.
    shell.reshape(drape)
    shell.clear_skin(0.008)
    # Lifting the rim clear of the skin vertex by vertex leaves it wavy, and a ribbed band grown
    # from a wavy rim is a frill. The neckline is redrawn as one even oval.
    neck_axis = shell.fair_loop(collar, clearance=0.008)
    shell.relax_near(collar, 0.035, 4)
    shell.clear_skin(0.008)
    shell.fair_loop(collar, clearance=0.008)
    # What is worn over the sweater is shaped by the same drape and laid round the same neckline.
    ctx["sweater_drape"] = drape
    ctx["sweater_collar"] = shell.faired
    # And stood off the sweater as it is now, a plain shell: the collar's ribbing, which comes
    # next, is all small faces turned every way, and a layer pushed off those is crumpled.
    ctx["sweater_plain"] = BVHTree.FromBMesh(shell.bm)
    rim = np.array([v.co[:] for v in collar])
    print(f"sweater: collar x {rim[:, 0].min():.3f}..{rim[:, 0].max():.3f}, y {rim[:, 1].min():.3f}..{rim[:, 1].max():.3f}, z {rim[:, 2].min():.3f}..{rim[:, 2].max():.3f}")
    return types.SimpleNamespace(shell=shell, hem=hem, cuffs=cuffs, collar=collar, waist=waist, low=low, top=top, bottom=bottom, nip=nip,
                                 armpit=armpit, opening=opening, middle=middle, neck_axis=neck_axis, shoulder=shoulder,
                                 wrist=wrist, crew=crew)


def lean_ring(co, opening, neck_axis, rise, inward):
    """A ring moved up out of the neckline and in towards the neck by so many metres."""
    out = co + opening * rise
    radial = out[:, :2] - neck_axis
    distance = np.maximum(np.linalg.norm(radial, axis=1, keepdims=True), 1e-9)
    out[:, :2] = neck_axis + radial * (1.0 - inward / distance)
    return out


def hem_oval(nip, bottom, scale, drop):
    """The top's oval `drop` below the waist: half-width, centre y, half-depth.

    The hem's own oval, scaled, from the top of the ribbed band down; above
    that it is drawn in towards the waist's, most of the way at first.
    """
    opened = min(1.0, max(0.0, drop / (SWEATER_HEM - SWEATER_HEM_RIB))) ** 1.5
    return nip + (bottom * (scale, 1.0, scale) - nip) * opened


def hem_ring(tube, scale, drop):
    """A ring set on the hem's oval (hem_oval), `drop` below the waist."""
    half_width, centre_y, half_depth = hem_oval(tube.nip, tube.bottom, scale, drop)
    return lambda co: _oval_ring(co, centre_y, half_width, half_depth, tube.waist - drop)


def finish_top(ctx, tube, name="Outfit_Sweater"):
    """Makes the object, hangs its hem from the waist and leaves what the skirt and the layer over it are fitted to."""
    obj = tube.shell.to_object(name, "outfit.default.top", ctx["collection"], ctx["armature"], ctx["material"],
                               ctx["palette"], ctx["tiles"])

    # The hem hangs from the waist. Skin weights sampled from the hips under it would have each
    # thigh drag its side of the band along; most of that is given back to the hips.
    table = common.weights_of(obj)
    co = common.coords(obj.data)
    hanging = smoothstep(tube.waist + 0.02, tube.waist - 0.03, co[:, 2])
    table.setdefault("Hips", np.zeros(len(co)))
    for side in "LR":
        name = f"UpperLeg.{side}"
        if name in table:
            given = table[name] * hanging * SWEATER_HEM_FREE
            table[name] = table[name] - given
            table["Hips"] = table["Hips"] + given
    common.set_weights(obj, table)
    ctx["sweater"] = obj
    ctx["sweater_tube"] = {"waist": tube.waist, "low": tube.low, "bottom": tube.bottom, "nip": tube.nip, "rib": SWEATER_RIB,
                           "top": tube.top, "armpit": tube.armpit}
    return obj


def build_sweater(ctx):
    """An oversized crew-neck sweater: a plain tube below the arms, bloused into ribbed bands at hem, cuffs and neck."""
    detail = ctx["detail"]
    tube = top_shell(ctx, "sweater")
    shell, hem, cuffs, collar, crew = tube.shell, tube.hem, tube.cuffs, tube.collar, tube.crew
    shoulder, wrist, waist, bottom = tube.shoulder, tube.wrist, tube.waist, tube.bottom
    opening, middle, neck_axis = tube.opening, tube.middle, tube.neck_axis

    for sign, cuff in cuffs.items():
        a, b = shoulder * (sign, 1, 1), wrist * (sign, 1, 1)
        # The sleeve blouses over the cuff, which is a ribbed band close round the wrist.
        steps = [
            (lambda co, a=a, b=b: ring_to_radius(co, a, b, 0.057, 0.016), "sweater"),
            (lambda co, a=a, b=b: ring_to_radius(co, a, b, 0.041, 0.012), "sweater"),
            (lambda co, a=a, b=b: ring_to_radius(co, a, b, 0.039, 0.034), "sweater-shade"),
        ]
        if detail >= 1.0:
            steps.append((lambda co, a=a, b=b: ring_to_radius(co, a, b, 0.033, -0.003), "sweater-shade"))
        made = []
        shell.band(cuff, steps, made)
        if detail >= 1.0:
            shell.ribs(made[1], made[2], "sweater", spacing=0.010)

    rib_top = SWEATER_HEM - SWEATER_HEM_RIB
    steps = [
        (hem_ring(tube, 1.012, rib_top * 0.50), "sweater"),
        (hem_ring(tube, 1.000, rib_top - 0.008), "sweater"),
        (hem_ring(tube, SWEATER_RIB + 0.008, rib_top), "sweater"),
        (hem_ring(tube, SWEATER_RIB, SWEATER_HEM), "sweater-shade"),
    ]
    if detail >= 1.0:
        steps.append((hem_ring(tube, SWEATER_RIB - 0.045, SWEATER_HEM - 0.003), "sweater-shade"))
    made = []
    shell.band(hem, steps, made)
    if detail >= 1.0:
        shell.ribs(made[2], made[3], "sweater", spacing=0.011)

    def rib(co, rise, draw):
        out = co + opening * rise
        out[:, :2] = middle[:2] + (out[:, :2] - middle[:2]) * draw
        return out

    def lean(co, rise, inward):
        return lean_ring(co, opening, neck_axis, rise, inward)

    if crew:
        # A ribbed band that stands a little proud of the cloth and leans in towards the neck,
        # with an edge that turns under.
        ribbing = [
            (lambda co: lean(co, 0.005, -0.003), "sweater-shade"),
            (lambda co: lean(co, 0.014, 0.016), "sweater-shade"),
        ]
        if detail >= 1.0:
            ribbing.append((lambda co: lean(co, -0.005, 0.006), "sweater-shade"))
    else:
        ribbing = [
            (lambda co: rib(co, 0.008, 0.99), "sweater-shade"),
            (lambda co: rib(co, 0.008, 0.98), "sweater-shade"),
        ]
        if detail >= 1.0:
            # Rolled over: the rib turns in and down, so the neckline has an edge with some depth to it.
            ribbing += [
                (lambda co: rib(co, 0.000, 0.955), "sweater-shade"),
                (lambda co: rib(co, -0.012, 0.975), "sweater-shade"),
            ]
    made = []
    shell.band(collar, ribbing, made)
    if detail >= 1.0 and crew:
        shell.ribs(made[0], made[1], "sweater", spacing=0.008, width=0.002, inset=0.2)
    return finish_top(ctx, tube)


# The shorts' legs between the thighs. The cloth stands 9 mm off each thigh and the turn-ups stand
# off the cloth, which is more than the room the thighs leave: the two turn-ups passed through each
# other across the middle, under a slit of daylight that ran up to the crotch. Below the crotch each
# leg is kept to its own side instead. What was within SHORTS_PART_REACH of the middle is moved
# away from it, most where it was nearest and nothing at the reach, in the order it was in, so that
# what had come SHORTS_PART_PAST over the middle ends SHORTS_PART_GAP short of it. The move comes
# in over SHORTS_PART_FADE below the crotch, where the legs are still one cloth.
SHORTS_PART_GAP = 0.004
SHORTS_PART_PAST = 0.003
SHORTS_PART_REACH = 0.020
SHORTS_PART_FADE = 0.030


def _part_legs(shell, side, crotch):
    """Keeps each leg of the shorts to its own side of the middle. `side` gives the leg (1 or -1) of each vertex below the crotch."""
    for vertex, sign in side.items():
        off = vertex.co.x * sign
        near = 1.0 - smoothstep(-SHORTS_PART_PAST, SHORTS_PART_REACH, off)
        below = smoothstep(0.0, SHORTS_PART_FADE, crotch - vertex.co.z)
        vertex.co.x = sign * (off + (SHORTS_PART_GAP + SHORTS_PART_PAST) * near * below)
    shell.bm.normal_update()


def build_shorts(ctx, swatches=None):
    """Denim short-shorts: waistband with belt loops, pockets, fly and seams stitched on, turned-up hems.

    `swatches` renames the colours, so another wardrobe wears the same cut in its own cloth. The
    cut and everything laid on it stay as they are: the top's tube is sized to pass round these
    shorts, loops and pockets included, and the skirt's waistband and chains are placed by that tube.
    `denim-seam` is the stitching of the laid-on details, which is otherwise `denim-stitch` too.
    """
    table = {"denim-seam": "denim-stitch", **(swatches or {})}
    cloth = lambda name: table.get(name, name)
    armature, detail = ctx["armature"], ctx["detail"]
    hip = np.array(rig.head_of(armature, "UpperLeg.L"))
    hips = np.array(rig.head_of(armature, "Hips"))
    shell = Shell(ctx["skin"], SHORTS_SEGMENTS, cloth("denim"))
    shell.inflate(0.009)

    waist = shell.cut_rim(shell.loop_where(lambda c: abs(c[0]) < 0.05 and c[2] > hip[2] + 0.05), (0, 0, 1))
    # The legs are cut level a hand's width below the hip joint, well inside the thigh segment,
    # so the cloth runs smoothly over the crease of the leg instead of starting at it.
    hem_height = hip[2] - 0.135
    rim = shell.cut((0.0, hip[1], hem_height), (0, 0, -1))
    legs = {sign: [v for v in rim if v.co.x * sign > 0] for sign in (1.0, -1.0)}
    shell.relax(_relaxed(10, detail))
    shell.clear_skin(0.008)
    # The crotch is the lowest the cloth is on the middle. Everything below it is one leg's or the other's.
    crotch = min(v.co.z for v in shell.bm.verts if abs(v.co.x) < 0.001)
    side = {v: (1.0 if v.co.x > 0.0 else -1.0) for v in shell.bm.verts if v.co.z < crotch}
    if crotch - hem_height < 0.02:
        raise RuntimeError(f"shorts: the legs are cut {crotch - hem_height:.3f} m below the crotch, too near it to have hems of their own")

    for sign, loop in legs.items():
        centre = np.mean([v.co[:] for v in loop], axis=0)[:2]
        hem = [
            (lambda co, centre=centre: ring_scaled(co, centre, 1.035, -0.012), cloth("denim")),
            (lambda co, centre=centre: ring_scaled(co, centre, 1.0, -0.004), cloth("denim-stitch")),
            (lambda co, centre=centre: ring_scaled(co, centre, 1.02, -0.022), cloth("denim-shade")),
        ]
        if detail >= 1.0:
            # The turn-up has an underside.
            hem += [
                (lambda co, centre=centre: ring_scaled(co, centre, 0.955, -0.002), cloth("denim-shade")),
                (lambda co, centre=centre: ring_scaled(co, centre, 0.99, 0.020), cloth("denim-shade")),
            ]
        rings = []
        shell.band(loop, hem, rings)
        side.update({v: sign for ring in rings for v in ring})
    _part_legs(shell, side, crotch)

    centre = np.mean([v.co[:] for v in waist], axis=0)[:2]
    top = shell.band(waist, [
        (lambda co: ring_scaled(co, centre, 1.0, 0.004), cloth("denim-stitch")),
        (lambda co: ring_scaled(co, centre, 1.0, 0.034), cloth("denim-shade")),
    ])
    band_top = float(np.mean([v.co.z for v in top]))
    # The waistband is a folded strip: it turns over at the top and comes back down inside.
    # The lite level makes do with the turn.
    fold = [(lambda co: ring_scaled(co, centre, 0.955, -0.003), cloth("denim-shade"))]
    if detail >= 1.0:
        fold = [(lambda co: ring_scaled(co, centre, 0.985, 0.004), cloth("denim-shade"))] + fold + [
            (lambda co: ring_scaled(co, centre, 0.985, -0.026), cloth("denim-shade"))]
    shell.band(top, fold)
    obj = shell.to_object("Outfit_Shorts", "outfit.default.bottom", ctx["collection"], armature, ctx["material"],
                          ctx["palette"], ctx["tiles"])
    # What is worn over the shorts keeps clear of the cloth itself, not of the stitching on it.
    ctx["shorts_tree"] = common.bvh_of(obj)
    ctx["shorts"] = obj

    if detail >= 1.0:
        surface = Surface(obj)
        applique = Applique(surface)
        axis = (0.0, hips[1] + 0.02)
        stitch = 0.0034
        band_low = band_top - 0.036
        seat = band_low - 0.012

        def line(points, swatch=cloth("denim-seam"), width=stitch):
            applique.ribbon([surface.around(axis, a, z) for a, z in points], width, swatch)

        for sign in (1.0, -1.0):
            # Back pocket: a stitched shield, and a second line across its top.
            at = 180.0 - 30.0 * sign
            w, h = 13.0, 0.085
            outline = [(at - w, seat), (at + w, seat), (at + w, seat - h * 0.62), (at, seat - h), (at - w, seat - h * 0.62), (at - w, seat)]
            dense = []
            for (a0, z0), (a1, z1) in zip(outline, outline[1:]):
                dense += [(a0 + (a1 - a0) * t, z0 + (z1 - z0) * t) for t in np.linspace(0, 1, 4, endpoint=False)]
            line(dense + [outline[-1]])
            line([(at - w + 1.5, seat - 0.012), (at, seat - 0.012), (at + w - 1.5, seat - 0.012)])
            # Front pocket: a curve from the waistband out to the side seam.
            line([(sign * (26.0 + 46.0 * t), band_low - 0.004 - 0.052 * t ** 1.8) for t in np.linspace(0, 1, 8)])
            # Side seam, waistband to hem.
            line([(sign * 90.0, z) for z in np.linspace(band_low - 0.004, hem_height - 0.008, 10)], width=0.003)
            # Yoke across the back, dipping to the centre.
            line([(180.0 - sign * a, seat + 0.006 - 0.016 * (1.0 - a / 78.0)) for a in np.linspace(2.0, 78.0, 8)], width=0.003)
        # Fly: a J of stitching left of centre, and a brass button on the waistband.
        line([(7.0, band_low - 0.004), (7.5, band_low - 0.045), (6.5, band_low - 0.075), (3.0, band_low - 0.092), (0.5, band_low - 0.098)])
        line([(0.0, z) for z in np.linspace(band_low - 0.004, band_low - 0.100, 6)], width=0.003)
        button = [surface.around(axis, 3.0 * math.cos(k * math.pi / 3), band_low + 0.018 + 0.008 * math.sin(k * math.pi / 3)) for k in range(6)]
        applique.patch(button, cloth("brass"), lift=0.004)
        # Belt loops stand over the waistband.
        for at in (-152.0, -90.0, -28.0, 28.0, 90.0, 152.0, 180.0):
            loop = [surface.around(axis, at + da, z) for da, z in ((-2.6, band_low - 0.004), (2.6, band_low - 0.004), (2.6, band_top + 0.002), (-2.6, band_top + 0.002))]
            applique.patch(loop, cloth("denim"), lift=0.0045)
        applique.apply(ctx["palette"], ctx["tiles"], "outfit.default.bottom")
    return obj


# --- skirt -------------------------------------------------------------------

SKIRT_SEAM = 0.034                # how far below the sweater's waist the skirt's cloth starts: the seam its top tier is gathered into
# The top of the skirt, above that seam: its height, and how far it is drawn in (as a part of
# the waist). It has no waistband to show, so it turns in under whatever is worn on top and
# cannot come through that.
SKIRT_FOLD = (0.014, 0.88)
SKIRT_HEM = 0.470                 # height of the hem above the ground: mid-calf, clear of the boots
SKIRT_WAIST = (0.176, 0.122)      # half-width and half-depth of the waistband, when no sweater says otherwise
SKIRT_SWEEP = (0.350, 0.330)      # the same at the hem
SKIRT_TIERS = (0.31, 0.65, 1.0)   # where each tier ends, as a fraction of the way from waistband to hem
SKIRT_GATHER = 0.010              # how far each tier stands out from the seam it is gathered into
SKIRT_FOLDS = (12, 18, 24)        # folds round each tier (full level)
SKIRT_LINING = 0.014              # how far inside the cloth its dark lining hangs
# The chains the cloth hangs on: a name and a bearing round the skirt, in degrees from straight
# ahead, mirrored onto both sides. Two stand in front of each thigh, so that a raised leg takes
# both up and with them the cloth that lies over it; round the sides and the back they are sparser.
SKIRT_CHAINS = (("Front", 10.0), ("Thigh", 34.0), ("Side", 75.0), ("Rear", 118.0), ("Back", 158.0))
SKIRT_LIFTED = ("Front", "Thigh")  # the chains a thigh carries with it (see _skirt_bones)
# Where each chain's bones start, as fractions of the way from waistband to hem: at the seams.
SKIRT_JOINTS = (0.0,) + SKIRT_TIERS[:-1]
SKIRT_HANG = 0.07                 # the height below the waistband over which the cloth passes from the hips to its chains
SKIRT_JOINT_BLEND = 0.04          # half the height over which one bone of a chain takes over from the one above


def _skirt_bones(point_at, root, hip):
    """The skirt bones as rig.add_bones rows: the bones the chains hang from, then the chains down the cloth.

    The chains at the sides and the back hang from SkirtRoot, which stays
    with the hips. Those in front of a thigh hang from that leg's SkirtLift,
    a bone at the hip joint that Unity turns part of the way with the thigh
    (skeleton.json, `follow`), so a knee that comes up carries its cloth with
    it however fast it comes; physics alone let a quick knee through.

    Each chain bone's Z axis points out from the body, so its X axis lies
    along the cloth and a turn about X swings the chain straight out or in.
    That is the axis a PhysBone's hinge limit turns about (CassPrefabs, "skirt").
    """
    up = np.array((0.0, 0.0, 0.05))
    rows = [("SkirtRoot", root, root + up, "Hips", (0.0, -1.0, 0.0))]
    for side, sign in (("L", 1.0), ("R", -1.0)):
        joint = hip * (sign, 1.0, 1.0)
        rows.append((f"SkirtLift.{side}", joint, joint + up, "Hips", (0.0, -1.0, 0.0)))
    for stem, bearing in SKIRT_CHAINS:
        theta = math.radians(bearing)
        for side, sign in (("L", 1.0), ("R", -1.0)):
            joints = [point_at(f, theta) * (sign, 1.0, 1.0) for f in SKIRT_JOINTS + (1.0,)]
            out = (sign * math.sin(theta), -math.cos(theta), 0.0)
            hangs_from = f"SkirtLift.{side}" if stem in SKIRT_LIFTED else "SkirtRoot"
            for number in range(1, len(joints)):
                parent = hangs_from if number == 1 else f"Skirt{stem}{number - 1}.{side}"
                rows.append((f"Skirt{stem}{number}.{side}", joints[number - 1], joints[number], parent, out))
    return rows


def _skirt_weights(obj, oval, band_low, drop, chain_drop=None):
    """Hangs the skirt on its chains: the waistband stays with the hips, and below it the cloth goes with the chains.

    Every vertex is shared between the two chains it lies between round the
    skirt, and down each chain between the bones on either side of a joint,
    so at most four bones hold it. Only what lies near the cloth hangs: the
    lining does, the shell over the hips and the middle of the floor keep
    the weights they have. `chain_drop` is the length the chains are jointed
    along, where that is not the cloth's own (a shorter skirt on the same chains).
    """
    co = common.coords(obj.data)
    f = np.clip((band_low - co[:, 2]) / drop, 0.0, 1.0)
    half_width, half_depth, centre_y, square = oval(f)[:4]
    rho = _oval(co[:, 0], co[:, 1] - centre_y, half_width, half_depth, square)
    hanging = smoothstep(band_low, band_low - SKIRT_HANG, co[:, 2]) * smoothstep(0.60, 0.85, rho)
    bearing = np.degrees(np.arctan2(co[:, 0], -(co[:, 1] - centre_y)))

    table = {name: values * (1.0 - hanging) for name, values in common.weights_of(obj).items()}
    seams = [band_low - (drop if chain_drop is None else chain_drop) * joint for joint in SKIRT_JOINTS[1:]]
    # How much of what a bone would hold is handed on to the bones below its lower joint.
    passed = [smoothstep(seam + SKIRT_JOINT_BLEND, seam - SKIRT_JOINT_BLEND, co[:, 2]) for seam in seams]
    chains = sorted([(sign * at, stem, side) for stem, at in SKIRT_CHAINS for side, sign in (("L", 1.0), ("R", -1.0))])
    for index, (at, stem, side) in enumerate(chains):
        before = (at - chains[index - 1][0]) % 360.0
        after = (chains[(index + 1) % len(chains)][0] - at) % 360.0
        away = (bearing - at + 180.0) % 360.0 - 180.0
        share = hanging * np.clip(np.where(away >= 0.0, 1.0 - away / after, 1.0 + away / before), 0.0, 1.0)
        for number in range(1, len(SKIRT_JOINTS) + 1):
            held = share.copy()
            for joint in range(number - 1):
                held = held * passed[joint]
            if number - 1 < len(passed):
                held = held * (1.0 - passed[number - 1])
            table[f"Skirt{stem}{number}.{side}"] = held
    return table


def build_skirt(ctx, cut=None):
    """A tiered gingham skirt to mid-calf, as an alternative to the shorts: a top turned in under the sweater, three gathered tiers, a ruffled hem.

    The cloth is painted, not flat: every face is laid on the atlas's patch
    of gingham at one scale (atlas.gingham_uv), each tier as a straight strip
    of cloth would be, so the checks are true along a tier's hem and crowd
    together where it is gathered into the seam above.

    Nothing is worn under it and the hips are hidden while it is on, so it
    carries its own darkness: a lining a little inside the cloth, a loose
    dark shell over the hidden hips that moves with the legs, a membrane
    joining the two and a floor under the sweater's hem, all in the `void`
    swatch. Looking up the skirt shows
    legs coming out of the dark, not a hollow body.

    The cloth hangs on its own bones (`_skirt_bones`): ten chains of three
    round the skirt, jointed at the seams between the tiers, which Unity
    swings with PhysBones and keeps off the legs with colliders. The legs do
    not move it by weight; the four chains in front of the thighs are
    carried part of the way with them by a constraint.

    `cut` gives another skirt on the same waistband, lining and chains: its
    `hem` height, its `sweep` at the hem, and `cloth(frame)`, which makes the
    outside of it in place of the gingham. The chains do not follow the cut:
    they are where this skirt's are, whatever hangs on them, because one
    skeleton carries every wardrobe.
    """
    armature, detail, level = ctx["armature"], ctx["detail"], ctx["level"]
    full = detail >= 1.0
    hip = np.array(rig.head_of(armature, "UpperLeg.L"))
    tube = ctx.get("sweater_tube")
    if tube is not None:
        # Outside the sweater, which hangs on down inside the skirt.
        under = hem_oval(tube["nip"], tube["bottom"], 1.0, SKIRT_SEAM)
        waist_size = (under[0] * 1.03 + 0.005, under[2] * 1.03 + 0.005)
        waist_y, band_low = under[1], tube["waist"] - SKIRT_SEAM
    else:
        waist_size, waist_y, band_low = SKIRT_WAIST, hip[1] - 0.02, hip[2] + 0.171
    hem_y = hip[1] - 0.008
    top = band_low + SKIRT_FOLD[0]
    hem_height = SKIRT_HEM if cut is None else cut.hem
    # The chains run down the gingham skirt's own shape, to its hem.
    chain_drop = band_low - SKIRT_HEM
    chain_hem_y = hem_y
    if cut is not None:
        # A shorter skirt ends where the long one is at that height, not out at the long one's hem.
        hem_y = waist_y + (hem_y - waist_y) * ((band_low - hem_height) / chain_drop) ** 0.85
    columns = 72 if full else 16
    per_tier = 5 if full else 2
    thetas = np.arange(columns + 1) * (2.0 * math.pi / columns)
    period = atlas.GINGHAM_PERIOD / atlas.GINGHAM_SCALE

    def oval_to(sweep, hem_y):
        def oval(f, scale=1.0, extra=0.0):
            """Half-width, half-depth, centre and squareness of the skirt, `f` of the way from waistband to hem."""
            spread = f ** 0.85
            return (waist_size[0] + (sweep[0] - waist_size[0]) * spread, waist_size[1] + (sweep[1] - waist_size[1]) * spread,
                    waist_y + (hem_y - waist_y) * spread, SWEATER_SQUARE + (2.0 - SWEATER_SQUARE) * np.minimum(1.0, f * 2.5), scale, extra)
        return oval

    chain_oval = oval_to(SKIRT_SWEEP, chain_hem_y)
    oval = chain_oval if cut is None else oval_to(cut.sweep, hem_y)

    def ring(z, shape, wave=None):
        half_width, half_depth, centre_y, square, scale, extra = shape
        points = []
        for theta in thetas[:-1]:
            x, y = math.sin(theta), -math.cos(theta)
            rho = float(_oval(x, y, half_width, half_depth, square))
            radius = scale / rho + extra + (wave[0] * math.cos(wave[1] * theta + wave[2]) if wave else 0.0)
            lift = wave[3] * math.cos(wave[1] * theta + wave[2] + 1.2) if wave else 0.0
            points.append((x * radius, centre_y + y * radius, z + lift))
        return points

    def girth(shape):
        points = np.array(ring(0.0, shape))
        return float(np.linalg.norm(points - np.roll(points, 1, axis=0), axis=1).sum())

    part = common.Part("Outfit_Skirt", "outfit.skirt.bottom")
    painted = {}        # face index -> {vertex index: (s, t) in metres of cloth}

    def strip(rows, repeats):
        """Lofts rings of (vertex ids, t) into gingham; `repeats` is how many checks go round."""
        for (upper, t0), (lower, t1) in zip(rows, rows[1:]):
            for j in range(columns):
                k = (j + 1) % columns
                s0, s1 = j / columns * repeats * period, (j + 1) / columns * repeats * period
                part.face((upper[j], lower[j], lower[k], upper[k]), "sweater-stripe")
                painted[len(part.faces) - 1] = {upper[j]: (s0, t0), lower[j]: (s0, t1), lower[k]: (s1, t1), upper[k]: (s1, t0)}

    drop = band_low - hem_height
    if cut is not None:
        cut.cloth(types.SimpleNamespace(part=part, oval=oval, top=top, band_low=band_low, drop=drop, full=full))
    else:
        # The top: from the seam the cloth turns in, through the sweater and out of sight.
        band = oval(0.0)
        repeats = max(1, int(round(girth(band) / period)))
        rim = part.verts(ring(top, oval(0.0, scale=SKIRT_FOLD[1])))
        seam = part.verts(ring(band_low, band))
        strip([(rim, 0.0), (seam, math.hypot(SKIRT_FOLD[0], 0.5 * (band[0] + band[1]) * (1.0 - SKIRT_FOLD[1])))], repeats)

        # The tiers: each a strip of cloth gathered into the seam above it and fuller than the last.
        previous, start = seam, 0.0
        for tier, end in enumerate(SKIRT_TIERS):
            last = tier == len(SKIRT_TIERS) - 1
            repeats = max(1, int(round(girth(oval(end)) / period)))
            folds, phase = SKIRT_FOLDS[tier], tier * 1.3
            rows, t, before = [(previous, -0.004)], 0.0, None
            for row in range(per_tier + 1):
                g = row / per_tier
                f = start + (end - start) * g
                z = band_low - drop * f - (0.005 if row == 0 else 0.0)
                # Out from the seam at once, a belly below it, and back in to where the next seam will be.
                puff = SKIRT_GATHER * (1.0 - g) + 0.007 * 4.0 * g * (1.0 - g)
                if last:
                    puff += 0.010 * g
                wave = None
                if full:
                    depth = (0.004 + 0.018 * g) if last else (0.003 + 0.011 * g)
                    wave = (depth, folds, phase, 0.007 * g if last and row == per_tier else 0.0)
                shape = oval(f, extra=puff)
                mean = 0.5 * (shape[0] + shape[1])
                if before is not None:
                    t += math.hypot(before[0] - z, before[1] - mean)
                before = (z, mean)
                rows.append((part.verts(ring(z, shape, wave)), t))
            strip(rows, repeats)
            previous, start = rows[-1][0], end

    # The lining: the inside of the skirt, dark, a little way in from the cloth and not gathered.
    lining = []
    inner_columns = slice(None, None, 2) if full else slice(None)
    for f in (0.0, 0.33, 0.66, 1.0) if full else (0.0, 0.5, 1.0):
        shape = oval(max(f, 0.0))
        z = band_low - drop * f + (0.012 if f >= 1.0 else 0.0)
        shrink = 1.0 - SKIRT_LINING / (0.5 * (shape[0] + shape[1]))
        lining.append(part.verts(ring(z, oval(max(f, 0.0), scale=shrink))[inner_columns]))
    part.loft(lining, "void", flip=False)
    # A lid under the skirt's top, seen from above when nothing is tucked into the skirt: from the
    # lining in to an oval that lies inside the waist itself.
    lid = part.verts(ring(band_low + SKIRT_FOLD[0] * 0.5, (0.085, 0.052, waist_y - 0.012, 2.0, 1.0, 0.0))[inner_columns])
    part.loft([lining[0], lid], "void", flip=False)
    # A floor across the skirt under the sweater's hem, seen from below: from the lining in to an
    # oval that lies inside the hips. Without it the hem of what is tucked in shows up the skirt.
    if tube is not None:
        z = tube["low"] - 0.014
        shape = oval((band_low - z) / drop)
        shrink = 1.0 - SKIRT_LINING / (0.5 * (shape[0] + shape[1]))
        outer = part.verts(ring(z, oval((band_low - z) / drop, scale=shrink))[inner_columns])
        inner = part.verts(ring(z, (0.105, 0.065, hip[1] - 0.010, 2.0, 1.0, 0.0))[inner_columns])
        part.loft([outer, inner], "void", flip=True)

    obj = part.to_object(ctx["collection"], armature, ctx["material"], ctx["palette"], ctx["tiles"], sharp_angle=55.0, recalc=False)
    mesh = obj.data
    uv = common.get_uv(mesh, cass_spec.UV_PALETTE)
    for index, corners in painted.items():
        polygon = mesh.polygons[index]
        loops = list(polygon.loop_indices)
        cloth = np.array([corners[mesh.loops[loop].vertex_index] for loop in loops])
        uv[loops] = atlas.gingham_uv(cloth)
    common.set_uv(mesh, cass_spec.UV_PALETTE, uv)
    # The top goes with the hips and, towards its rim, the spine; what hangs is settled below, once the shell is joined on.
    spine = smoothstep(hip[2] + 0.14, hip[2] + 0.21, common.coords(mesh)[:, 2]) * 0.5
    common.set_weights(obj, {"Hips": 1.0 - spine, "Spine": spine})

    # The dark shell over the hips, cut from the body like the shorts but loose and shapeless,
    # and a membrane from its waist out to the lining. It moves with the legs.
    shell = Shell(ctx["skin"], SHORTS_SEGMENTS, "void")
    shell.inflate(0.014)
    waist = shell.cut_rim(shell.loop_where(lambda c: abs(c[0]) < 0.05 and c[2] > hip[2] + 0.05), (0, 0, 1))
    shell.cut((0.0, hip[1], hip[2] - 0.135), (0, 0, -1))
    shell.relax(_relaxed(14, detail))
    shell.clear_skin(0.008)
    level_z = float(np.mean([v.co.z for v in waist]))
    f = (band_low - level_z) / drop
    shape = oval(max(f, 0.0))
    shrink = 1.0 - (SKIRT_LINING - 0.003) / (0.5 * (shape[0] + shape[1]))
    shell.band(waist, [(lambda co: _oval_ring(co, shape[2], shape[0] * shrink, shape[1] * shrink, level_z, shape[3]), "void")])
    void = shell.to_object("Outfit_SkirtVoid", "outfit.skirt.bottom", ctx["collection"], armature, ctx["material"],
                           ctx["palette"], ctx["tiles"])
    common.join(obj, void)

    def point_at(f, theta):
        """Where the gingham skirt's cloth is at a bearing round it, `f` of the way down, before any gathering."""
        half_width, half_depth, centre_y, square = chain_oval(f)[:4]
        x, y = math.sin(theta), -math.cos(theta)
        radius = 1.0 / float(_oval(x, y, half_width, half_depth, square))
        return np.array((x * radius, centre_y + y * radius, band_low - chain_drop * f))

    rig.add_bones(armature, _skirt_bones(point_at, np.array((0.0, waist_y, band_low)), hip))
    common.set_weights(obj, _skirt_weights(obj, oval, band_low, drop, chain_drop))
    print(f"skirt: waist {np.round(waist_size, 3)}, seam at {band_low:.3f}, hem at {hem_height:.3f}, "
          f"{len(SKIRT_CHAINS) * 2} chains jointed at {[round(band_low - chain_drop * joint, 3) for joint in SKIRT_JOINTS]}")
    ctx["skirt"] = obj
    return obj


# --- the layer worn over the sweater: a suede vest and a neckerchief -------------

VEST_SEGMENTS = ("Chest_01", "Chest_02", "Spine", "Shoulder")
VEST_EASE = 0.007                 # room between the vest and the sweater under it
VEST_STRAP_EASE = 0.006           # how much more room than that there is over the tops of the shoulders
VEST_GAP = 0.034                  # half the width of the open front
VEST_NECK = 0.078                 # half the width of the front opening where it reaches the shoulders
VEST_NECK_OUT = 0.010             # how far outside the sweater's neckline the vest's neck edge lies
VEST_TUCK = 0.003                 # how far into the sweater the vest's open edges are turned
VEST_DROP = 0.034                 # how far below the waist the vest's hem hangs
VEST_FRINGE = 0.046               # the length of the fringe on the hem
VEST_FRINGE_STRIP = 0.0075        # the width of one strip of it (the lite model's are three times as wide)
# The armhole is cut by a cone that opens outwards along the arm. Seen from the side, where it
# passes the shoulder joint: half its depth front to back, half its height, and how far its
# centre lies below the joint. Then how far inboard of the joint its point is, inside the chest.
VEST_ARMHOLE = (0.060, 0.078, 0.035, 0.073)
BANDANA_ROLL = 0.014              # the radius of the neckerchief where it is rolled round the neck
# Where the roll's middle is from the sweater's neckline: out from it, and up. It sits on the
# vest's neck edge as much as on the sweater's, so that neither shows as a ring of its own.
BANDANA_SEAT = (0.008, 0.005)
BANDANA_POINT = 0.125             # how far below the neckline its point hangs on the chest


# The MERX star: a four-pointed star (points at 1, hollows at BADGE_STAR_WAIST of that) sheared by
# this matrix, as it is drawn in design/merx/MERX_design.svg of the website. Columns are where
# the star's own right and up go on the badge; its long points lean up to the wearer's left.
BADGE_STAR = ((0.827, 0.117), (0.453, 0.891))
BADGE_STAR_WAIST = 0.2443
BADGE_ORBIT = 0.68                # the orbit's radius, as a part of the star's longest point
BADGE_PLANET = (128.0, 0.21)      # where the planet rides the orbit (degrees from the badge's right), and its radius


def _badge(applique, surface, axis, azimuth, z, size):
    """The MERX badge on a part's surface: its star across a dark plate, the orbit round the plate's rim, a planet on the orbit.

    No lettering. `size` is the length of the star's longest points, which
    reach past the plate as they cross the orbit in the mark. Each layer
    stands a little prouder than the one under it.
    """
    def lay(points, lift):
        """Badge coordinates (right as it is looked at, up; in units of `size`) as points standing off the surface."""
        hits = [surface.around(axis, azimuth + math.degrees(x * size / 0.14), z + y * size) for x, y in points]
        return None if any(hit is None for hit in hits) else [point + normal * lift for point, normal in hits]

    def fan(points, swatch):
        """A filled shape: the first point is its middle, the rest go round it anticlockwise."""
        if points is not None:
            count = len(points) - 1
            applique.solid(points, [(1 + i, 1 + (i + 1) % count, 0) for i in range(count)], swatch)

    def circle(radius, count, middle=(0.0, 0.0)):
        return [(middle[0] + radius * math.cos(2.0 * math.pi * k / count), middle[1] + radius * math.sin(2.0 * math.pi * k / count))
                for k in range(count)]

    fan(lay([(0.0, 0.0)] + circle(BADGE_ORBIT, 20), 0.0030), "hat-band")
    rim = [surface.around(axis, azimuth + math.degrees(x * size / 0.14), z + y * size) for x, y in circle(BADGE_ORBIT, 20)]
    applique.ribbon(rim, 0.11 * size, "brass", closed=True, lift=0.0040)
    star = []
    for k in range(8):
        radius = 1.0 if k % 2 == 0 else BADGE_STAR_WAIST
        u, v = radius * math.cos(math.pi * k / 4.0), radius * math.sin(math.pi * k / 4.0)
        star.append((BADGE_STAR[0][0] * u + BADGE_STAR[1][0] * v, BADGE_STAR[0][1] * u + BADGE_STAR[1][1] * v))
    fan(lay([(0.0, 0.0)] + star, 0.0055), "brass")
    bearing, radius = BADGE_PLANET
    planet = (BADGE_ORBIT * math.cos(math.radians(bearing)), BADGE_ORBIT * math.sin(math.radians(bearing)))
    fan(lay([planet] + circle(radius, 8, planet), 0.0055), "brass")


def _build_bandana(ctx, under):
    """A neckerchief: rolled round the neck over the sweater's collar, its point hanging on the chest, tied behind."""
    full = ctx["detail"] >= 1.0
    axis, radius, height = ctx["sweater_collar"]
    part = common.Part("Outfit_VestBandana", "outfit.vest.layer")

    def collar(bearing, out=0.0, up=0.0):
        """A point on the sweater's neckline (bearing in degrees, 0 at the front), moved out and up."""
        b = math.radians(bearing)
        r = radius(b) + out
        return np.array((r * math.sin(b), axis[1] - r * math.cos(b), height(b) + up))

    # The roll: a ring round the neck, fatter at the front where the cloth is bunched.
    turns = 20 if full else 10
    sides = 8 if full else 4
    rings = []
    for k in range(turns):
        bearing = 360.0 * k / turns
        middle = collar(bearing, *BANDANA_SEAT)
        outward = np.array((math.sin(math.radians(bearing)), -math.cos(math.radians(bearing)), 0.0))
        fat = BANDANA_ROLL * (0.85 + 0.25 * (0.5 + 0.5 * math.cos(math.radians(bearing))))
        # A flat of the roll faces outwards, not a ridge: a ridge lay along the vest's surface, in
        # and out of it from one face to the next.
        rings.append(part.verts([middle + outward * (fat * math.cos(a)) + np.array((0.0, 0.0, fat * 0.8 * math.sin(a)))
                                 for a in (np.arange(sides) + 0.5) * (2.0 * math.pi / sides)]))
    part.loft(rings + [rings[0]], lambda r, s: "bandana-shade" if s >= sides // 2 else "bandana", flip=True)

    # The point: a triangle of cloth from the roll down the chest, lying on the sweater.
    spread = 74.0
    columns = 9 if full else 5
    rows = 5 if full else 2
    tip = collar(0.0, 0.0, -BANDANA_POINT)
    laid = []           # per row, per column: (the point's height, its bearing from the axis, its distance from it)
    for row in range(rows + 1):
        t = row / rows
        line = []
        for column in range(columns):
            bearing = -spread + 2.0 * spread * column / (columns - 1)
            start = collar(bearing, 0.012, 0.002)
            corner = collar(math.copysign(spread, bearing) if bearing else 0.0, 0.012, 0.002)
            end = tip + (corner - tip) * (abs(bearing) / spread)
            point = start + (end - start) * t
            # Laid on what is under it, the sweater or the vest over that: found from in front,
            # along the line out from the neck's axis.
            outward = np.array((point[0], point[1] - axis[1], 0.0))
            outward = outward / max(np.linalg.norm(outward), 1e-9)
            hits = [tree.ray_cast(Vector(point + outward * 0.25), Vector(-outward), 0.5) for tree in under]
            hits = [found for found in hits if found[0] is not None]
            if hits:
                point = np.array(min(hits, key=lambda found: found[3])[0])
            line.append((point[2], outward, float(np.hypot(point[0], point[1] - axis[1]))))
        laid.append(line)
    # The cloth comes out of the roll: its first row is the roll's own middle, so there is no
    # gap between the two for the vest and the sweater to show through.
    grid = [[part.vert(collar(-spread + 2.0 * spread * column / (columns - 1), *BANDANA_SEAT)) for column in range(columns)]]
    # The cloth cannot follow a step in what it lies on (the vest's edge over the sweater), so
    # each point stands as far out as the furthest of its neighbours, and a little more.
    for row in range(rows + 1):
        line = []
        for column in range(columns):
            near = [laid[r][c][2] for r in range(max(0, row - 1), min(rows, row + 1) + 1)
                    for c in range(max(0, column - 1), min(columns - 1, column + 1) + 1)]
            z, outward, _distance = laid[row][column]
            reach = max(near) + 0.008
            line.append(part.vert((outward[0] * reach, axis[1] + outward[1] * reach, z)))
        grid.append(line)
    for row in range(len(grid) - 1):
        for column in range(columns - 1):
            quad = (grid[row][column], grid[row + 1][column], grid[row + 1][column + 1], grid[row][column + 1])
            # At the cloth's corners two of the four points are one place. Left as a quad that is a
            # polygon folded onto itself, which Unity throws away on import; it is a triangle.
            distinct = [index for at, index in enumerate(quad)
                        if all(np.linalg.norm(np.array(part.co[index]) - np.array(part.co[other])) > 1e-6 for other in quad[:at])]
            swatch = "bandana-shade" if row == len(grid) - 2 and full else "bandana"
            if len(distinct) == 4 and row == 0:
                # Out of the roll the cloth turns down over a step, and a quad there is far from
                # flat: two triangles, which Unity cannot find fault with.
                part.face((distinct[0], distinct[1], distinct[2]), swatch)
                part.face((distinct[0], distinct[2], distinct[3]), swatch)
            elif len(distinct) >= 3:
                part.face(tuple(distinct), swatch)

    # The knot behind: two short ends hanging from the roll.
    for sign in (1.0, -1.0):
        root = collar(180.0, 0.010, 0.006)
        guide = [root, root + (sign * 0.018, 0.016, -0.022), root + (sign * 0.030, 0.020, -0.062)]
        sweep.strand(part, guide, [0.012, 0.014, 0.003], 0.30, 3 if full else 2, ctx["level"], "bandana", "bandana-shade",
                     facing=(0.0, 1.0, 0.2))
    obj = part.to_object(ctx["collection"], ctx["armature"], ctx["material"], ctx["palette"], ctx["tiles"], sharp_angle=50.0,
                         recalc=False)
    ends = tuple(np.array(rig.head_of(ctx["armature"], bone)) for bone in ("Neck", "Head"))
    common.set_coords(obj.data, common.snug(common.coords(obj.data), common.bvh_of(ctx["skin"]), ends)[0])
    obj.data.update()
    common.set_weights(obj, common.SkinSource(ctx["skin"]).sample(common.coords(obj.data)))
    return obj


def vest_cut(**changes):
    """What a layer over the top is made from; the defaults are the suede vest. See build_vest."""
    cut = types.SimpleNamespace(swatch="vest", shade="vest-shade", gap=VEST_GAP, neck=VEST_NECK, drop=VEST_DROP,
                                fringe=VEST_FRINGE, crop=0.0, rings=1, details=None, bandana=True)
    cut.__dict__.update(changes)
    return cut


def build_vest(ctx, cut=None):
    """A layer over the sweater, on one tile: an open suede vest with a fringed hem, and a red neckerchief.

    The vest is cut from the body like the sweater, shaped by the sweater's
    own drape and then stood off the sweater's surface, so it moves with it
    vertex for vertex. Its front is cut open down the middle and into a V up
    to the shoulders.

    `cut` (vest_cut) gives another wardrobe's layer of the same construction:
    its colours, how wide it stands open, how far above the waist it is
    cropped or below it it hangs (and in how many `rings` of faces, above
    the turned edge), whether it has the fringe and the neckerchief, and `details(ctx,
    obj, where)`, which lays its own details on in place of the stitching.
    """
    look = cut or vest_cut()
    armature, detail = ctx["armature"], ctx["detail"]
    full = detail >= 1.0
    shoulder = np.array(rig.head_of(armature, "UpperArm.L"))
    chest = np.array(rig.head_of(armature, "Chest"))
    neck = np.array(rig.head_of(armature, "Neck"))
    armpit = shoulder[2] - 0.065
    sweater_tree = common.bvh_of(ctx["sweater"])
    tube = ctx["sweater_tube"]

    shell = Shell(ctx["skin"], VEST_SEGMENTS, look.swatch)
    shell.inflate(0.010)
    shell.reshape(ctx["sweater_drape"])
    hem = shell.cut_rim(shell.loop_where(lambda c: abs(c[0]) < 0.1 and c[2] < chest[2] - 0.05), (0, 0, -1))
    # The armholes are cut clean where the body is fine enough to be cut there. On the coarse
    # body the shoulder is a few faces wide, and a plane clear of its saw teeth would take the
    # shoulder with them; there the armhole keeps the edge of the body's segment.
    for sign in (1.0, -1.0) if full else ():
        shell.cut_fitted(shell.loop_where(lambda c, sign=sign: c[0] * sign > 0.08 and c[2] > armpit - 0.02), (sign, 0, 0), margin=0.008)
    # The neck: a plane through the nape, lower than the sweater's own, so its collar shows.
    nape = np.array((0.0, neck[1] + 0.066, neck[2] + 0.044))
    front = np.array((0.0, neck[1] - 0.100, neck[2] - 0.030))
    slope = front - nape
    opening = np.array((0.0, slope[2], -slope[1]))
    opening = opening / np.linalg.norm(opening) * (1.0 if opening[2] > 0 else -1.0)

    def bend(co, amount):
        out = co.copy()
        out[:, 2] -= amount * NECK_CLIMB * np.minimum(np.abs(co[:, 0]), 0.2) ** 2
        return out

    shell.reshape(lambda co: bend(co, 1.0))
    collar = shell.cut_within(shell.loop_where(lambda c: abs(c[0]) < 0.05 and c[2] > neck[2] - 0.05), nape, opening)
    shell.reshape(lambda co: bend(co, -1.0))
    shell.smooth_loop(collar, 6)
    shell.relax(_relaxed(16, detail))
    shell.reshape(ctx["sweater_drape"])
    shell.clear_skin(0.008)
    # Now it is the sweater's shape; stand it off the sweater.
    shell.inflate(VEST_EASE * 0.6)
    plain = ctx.get("sweater_plain", sweater_tree)
    for _ in range(2):
        shell.clear_of(plain, VEST_EASE)
    # Over the tops of the shoulders the two layers are drawn together whenever an arm moves, and
    # the usual room was a few millimetres short there. The straps stand a little further off.
    for vertex in shell.bm.verts:
        if vertex.co.z < shoulder[2] + 0.015:
            continue
        location, normal, _index, _distance = plain.find_nearest(vertex.co)
        height = (vertex.co - location).dot(normal)
        if height < VEST_EASE + VEST_STRAP_EASE:
            vertex.co = vertex.co + normal * (VEST_EASE + VEST_STRAP_EASE - height)
    shell.bm.normal_update()

    # The armholes again: cut where the body's segment ends, they hug the armpit, and a sleeve
    # bunches there as soon as the arm comes down. A vest's armhole is deeper than the arm it
    # goes round. Each is cut by one cone, which opens outwards along the arm from a point inside
    # the chest. A cone is convex, so the edge it leaves bends one way all the way round: over
    # the shoulder, down the back and round under the arm in a single curve, from any side.
    # (It was an oval tunnel straight in from the side, stopped by an upright plane. The arm is
    # set at the back of the chest, where the tunnel met no wall to end on, so the back of each
    # armhole was that plane's straight line with a corner at each end, and a flap of the
    # shoulder left standing over it.)
    for sign in (1.0, -1.0):
        apex = np.array((sign * (shoulder[0] - VEST_ARMHOLE[3]), shoulder[1], shoulder[2] - VEST_ARMHOLE[2]))
        # The cone as the planes that touch it: every one passes through its point. Each splits
        # the faces it crosses, which the coarse level cannot afford many of.
        normals = np.array([(-sign / VEST_ARMHOLE[3], np.cos(turn) / VEST_ARMHOLE[0], np.sin(turn) / VEST_ARMHOLE[1])
                            for turn in np.linspace(0.0, 2.0 * np.pi, 16 if full else 8, endpoint=False)])

        def near(c, sign=sign, apex=apex):
            """Inside a wider cone: only the faces round the opening are split."""
            along = (c[0] - apex[0]) * sign / VEST_ARMHOLE[3]
            return along > 0.0 and (((c[1] - apex[1]) / VEST_ARMHOLE[0]) ** 2 + ((c[2] - apex[2]) / VEST_ARMHOLE[1]) ** 2
                                    < (1.25 * along + 0.2) ** 2)

        def scooped(c, apex=apex, normals=normals):
            return bool(((c - apex) @ normals.T < 0.0).all())

        shell.cut_out([(tuple(apex), tuple(normal)) for normal in normals], where=near, inside=scooped)
        rim = shell.loop_where(lambda c, sign=sign: c[0] * sign > 0.06 and c[2] > armpit - 0.09)
        shell.smooth_loop(rim, 4)
        # The cuts leave many-sided faces along the rim, and easing the rim can fold one over
        # itself; Unity throws such a polygon away on import, which is a hole. Triangles cannot fold.
        # In the order the faces have: a set of them comes out in a different order every run.
        shell.bm.faces.index_update()
        bmesh.ops.triangulate(shell.bm, faces=sorted({face for vertex in rim for face in vertex.link_faces}, key=lambda face: face.index))
        shell.bm.normal_update()
    # The cutting planes leave five- to eight-sided faces further in as well. Blender draws those
    # correctly whatever their shape; Unity fans them from one corner, and a face that is not
    # convex then shows a patch of whatever is under it.
    bmesh.ops.triangulate(shell.bm, faces=[face for face in shell.bm.faces if len(face.verts) > 4])
    shell.bm.normal_update()

    # The front: open down the middle, and widening from the chest up to the shoulders.
    waist = tube["waist"]
    if look.crop:
        # Cropped: cut level above the waist, where the tube is somewhere between its top and its hem.
        waist = waist + look.crop
        shell.cut((0.0, 0.0, waist), (0.0, 0.0, -1.0))
        blend = float(smoothstep(tube["waist"] - 0.02, tube["armpit"] - 0.02, waist))
        half_width, tube_y, half_depth = tube["nip"] + (tube["top"] - tube["nip"]) * blend
    else:
        for vertex in hem:
            vertex.co.z = waist
        half_width, tube_y, half_depth = tube["bottom"]
    low, high = armpit - 0.030, neck[2] + 0.030
    lean = (look.neck - look.gap) / (high - low)
    centre_y = tube["bottom"][1]

    def gap(z):
        return look.gap + max(0.0, z - low) * lean

    planes = []
    for sign in (1.0, -1.0):
        planes.append(((sign * look.gap, 0.0, low), (sign, 0.0, 0.0)))
        planes.append(((sign * look.gap, 0.0, low), (sign, 0.0, -lean)))
    shell.cut_out(planes, where=lambda c: c[1] < centre_y, inside=lambda c: abs(c[0]) < gap(c[2]))

    # The neck edge again. Where the front's edges come up to the shoulders they meet the neck's
    # cut at a corner, among the slivers the two cuts left, and that corner stood up through
    # whatever was tied round the neck. The edge is laid as one even line round the sweater's own
    # neckline, a little outside it, and the cloth next to it is settled.
    collar_axis, collar_radius, collar_height = ctx["sweater_collar"]
    opening = min(shell.open_loops(), key=lambda loop: min((v.co - Vector(nape)).length for v in loop))
    laid = []
    for vertex in opening:
        bearing = math.atan2(vertex.co.x, -(vertex.co.y - collar_axis[1]))
        below = collar_height(bearing) - vertex.co.z
        beyond = math.hypot(vertex.co.x, vertex.co.y - collar_axis[1]) - collar_radius(bearing)
        near = float((1.0 - smoothstep(0.012, 0.035, below)) * (1.0 - smoothstep(0.020, 0.045, abs(beyond))))
        if near <= 0.0:
            continue
        reach = collar_radius(bearing) + VEST_NECK_OUT
        location, normal, _index, _distance = plain.find_nearest(
            Vector((reach * math.sin(bearing), collar_axis[1] - reach * math.cos(bearing), collar_height(bearing))))
        vertex.co = vertex.co.lerp(location + normal * VEST_EASE, near)
        laid.append(vertex)
    shell.relax_near(laid, 0.030, 6)
    shell.clear_of(plain, VEST_EASE)
    # Moving the edge can fold a many-sided face next to it over itself, which Unity throws away
    # on import; triangles cannot fold.
    shell.bm.faces.index_update()
    bmesh.ops.triangulate(shell.bm, faces=sorted({face for vertex in laid for face in vertex.link_faces}, key=lambda face: face.index))
    shell.bm.normal_update()

    # The hem hangs a little below the waist, following the sweater's tube, and ends in fringe.
    edge = [v for v in shell.bm.verts if v.is_boundary and abs(v.co.z - waist) < 1e-4]
    # The other open edges (the armholes, the fronts, the neck) are turned in to the sweater and
    # a little way into it. The vest is a sheet with no thickness, standing off the sweater: seen
    # along its surface an edge was a line in the air with a gap behind it. Turned in, the edge
    # has a side, and the vest ends on the sweater.
    def tucked(co):
        out = np.empty_like(co)
        for index, point in enumerate(co):
            location, normal, _index, _distance = plain.find_nearest(Vector(point))
            out[index] = np.array(location) - np.array(normal) * VEST_TUCK
        return out

    if full:
        for loop in shell.open_loops():
            shell.band([v for v in loop if v.co.z > waist + 0.002], [(tucked, look.shade)])
    # Wide enough to hang outside the top of the skirt as well, when that is worn.
    def hang(drop, less=0.0):
        """A ring of the hem `drop` below the vest's edge: the sweater's own oval there, and room."""
        width, y, depth = (half_width, tube_y, half_depth) if look.crop else hem_oval(tube["nip"], tube["bottom"], 1.0, drop)
        scale = 1.012 - less + (VEST_EASE + 0.007) / width
        return lambda co: _oval_ring(co, y, width * scale, depth * scale, waist - drop)

    made = []
    turned = max(look.drop * 0.5, look.drop - VEST_DROP * 0.5)
    shell.band(edge, [(hang(turned * (ring + 1) / look.rings), look.swatch) for ring in range(look.rings)] + [(hang(look.drop, 0.004), look.shade)], made)
    if look.fringe:
        # The fringe hangs lower than the top of the skirt, which is wider than the hem there: hung
        # straight, all but its first few millimetres was inside the skirt. It lies over it.
        skirt = ctx.get("skirt")
        under = common.bvh_of(skirt) if skirt is not None else None

        def over(point):
            location, normal, _index, _distance = under.find_nearest(point)
            return (point - location).dot(normal)

        shell.fringe(made[-1], look.swatch, look.fringe, VEST_FRINGE_STRIP if full else 3.0 * VEST_FRINGE_STRIP,
                     over=over if under is not None else None)
    obj = shell.to_object("Outfit_Vest", "outfit.vest.layer", ctx["collection"], armature, ctx["material"],
                          ctx["palette"], ctx["tiles"])
    # The vest has the body's weights vertex for vertex, and so has the sweater, but each was
    # relaxed and draped its own way since, so a vertex of one no longer lies over the vertex of
    # the other that moves like it. Round the shoulder, where the weights change within a
    # centimetre, that put the sweater through the vest as soon as an arm moved. The vest takes
    # the weights of the sweater right under it instead.
    common.set_weights(obj, common.SkinSource(ctx["sweater"]).sample(common.coords(obj.data)))

    if look.details is not None:
        look.details(ctx, obj, types.SimpleNamespace(axis=(0.0, centre_y), armpit=armpit, hem=waist - look.drop, gap=gap))
    elif full:
        surface = Surface(obj)
        applique = Applique(surface)
        axis = (0.0, centre_y)
        # Yokes: a stitched line across the back that dips to the middle, and one down each front.
        back = [surface.around(axis, 180.0 + a, armpit + 0.060 - 0.050 * (1.0 - abs(a) / 78.0) ** 1.5) for a in np.linspace(-78.0, 78.0, 15)]
        applique.ribbon(back, 0.004, "boot-stitch")
        for sign in (1.0, -1.0):
            # It stops short of the armhole: laid to the hole's edge, its last piece folded over the rim.
            line = [surface.around(axis, sign * (26.0 + 34.0 * t), armpit - 0.020 + 0.085 * t ** 1.3) for t in np.linspace(0.0, 1.0, 8)]
            applique.ribbon(line, 0.004, "boot-stitch")
        # A badge on the left front: MERX's.
        _badge(applique, surface, axis, 34.0, armpit - 0.055, 0.036)
        applique.apply(ctx["palette"], ctx["tiles"], "outfit.vest.layer")

    if look.bandana:
        common.join(obj, _build_bandana(ctx, [sweater_tree, common.bvh_of(obj)]))
    return obj


# --- boots -------------------------------------------------------------------

BOOT_TOP = 0.425          # height of the shaft's rim at the sides, where the pull straps are
BOOT_DIP = 0.040          # how far the rim dips at the front and the back
BOOT_OFFSET = 0.012       # leather thickness over the skin
BOOT_TOE = 0.034          # how far the toe reaches past the toes
HEEL_HEIGHT = 0.040       # the stacked heel
HEEL_UNDERCUT = 0.016     # how far the heel's back slopes forward on its way to the ground
HEEL_SEAT = 0.012         # how far up into the boot the heel's top stands
FOOT = (0.050, 0.066)     # half-width of the boot at the ball of the foot, and the height of the vamp there
TOE_HEIGHT = 0.030        # the height of the toe box near its tip
HEEL_CUP = (0.041, 0.009)  # half-width of the boot round the heel, and how far its back stands behind the skin's
TOE_SPRING = 0.007        # how far the tip of the sole lifts off the ground
WELT = 0.011              # the thickness of the sole's edge
BOOT_FLOOR = 0.024        # how far below the lowest point of the rim the shaft is closed off inside
BOOT_STRAP_WIDTH = 0.028  # a pull strap, across
BOOT_STRAP_THICK = 0.003  # and through its leather


def _shin(armature, z):
    """The point on the shin bone's line at a height."""
    knee = np.array(rig.head_of(armature, "LowerLeg.L"))
    ankle = np.array(rig.head_of(armature, "Foot.L"))
    return knee + (ankle - knee) * ((knee[2] - z) / (knee[2] - ankle[2]))


def _boot_path(armature, toe, count, top=BOOT_TOP):
    """Centre line from the shaft's rim down the shin, round the ankle in a wide bend, and out along the foot.

    `toe` is the y of the boot's tip. Stations are spread along it by length, but only thinly
    down the straight of the shaft, which needs few.
    """
    ankle = np.array(rig.head_of(armature, "Foot.L"))
    ball = np.array(rig.head_of(armature, "Toes.L"))
    knots = np.array([
        _shin(armature, top), _shin(armature, top - 0.09), _shin(armature, ankle[2] + 0.15),
        _shin(armature, ankle[2] + 0.085),
        _shin(armature, ankle[2] + 0.035) + (0.0, -0.006, 0.0),
        ankle + (0.0, -0.030, -0.012),
        (ankle[0], ankle[1] + (ball[1] - ankle[1]) * 0.52, 0.068),
        (ankle[0], ball[1], 0.036),
        (ankle[0], (ball[1] + toe) / 2.0, 0.028),
        (ankle[0], toe + 0.006, 0.022),
    ])
    dense = []
    padded = np.vstack([knots[0], knots, knots[-1]])
    for i in range(len(knots) - 1):
        p0, p1, p2, p3 = padded[i], padded[i + 1], padded[i + 2], padded[i + 3]
        for t in np.linspace(0.0, 1.0, 12, endpoint=False):
            dense.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                                + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    dense.append(knots[-1])
    dense = np.array(dense)
    steps = np.linalg.norm(np.diff(dense, axis=0), axis=1)
    middle = (dense[:-1, 2] + dense[1:, 2]) / 2.0
    # The first few centimetres keep their full share, for the scalloped rim.
    straight = (middle > ankle[2] + 0.11) & (middle < top - 0.05)
    lengths = np.concatenate([[0.0], np.cumsum(steps * np.where(straight, 0.38, 1.0))])
    targets = np.linspace(0.0, 1.0, count) * lengths[-1]
    points = np.stack([np.interp(targets, lengths, dense[:, k]) for k in range(3)], axis=1)
    tangents = np.stack([np.interp(targets, lengths, np.gradient(dense[:, k])) for k in range(3)], axis=1)
    tangents /= np.linalg.norm(tangents, axis=1, keepdims=True)
    return points, tangents, ankle, ball


def _hull(points):
    """Convex hull of 2D points, counter-clockwise."""
    points = sorted(map(tuple, np.round(points, 5)))
    def half(sequence):
        chain = []
        for p in sequence:
            while len(chain) >= 2 and (chain[-1][0] - chain[-2][0]) * (p[1] - chain[-2][1]) - (chain[-1][1] - chain[-2][1]) * (p[0] - chain[-2][0]) <= 0:
                chain.pop()
            chain.append(p)
        return chain[:-1]
    return np.array(half(points) + half(reversed(points)))


def _outline(hull, count):
    """`count` points round a convex outline, evenly spaced by bearing from its middle."""
    middle = (hull.min(axis=0) + hull.max(axis=0)) / 2.0
    out = []
    for k in range(count):
        angle = 2.0 * math.pi * (k + 0.5) / count
        direction = np.array((math.cos(angle), math.sin(angle)))
        reach = 0.0
        for a, b in zip(hull, np.roll(hull, -1, axis=0)):
            edge = b - a
            denominator = direction[0] * edge[1] - direction[1] * edge[0]
            if abs(denominator) < 1e-12:
                continue
            offset = a - middle
            along = (offset[0] * edge[1] - offset[1] * edge[0]) / denominator
            across = (offset[0] * direction[1] - offset[1] * direction[0]) / denominator
            if along > 0.0 and -1e-9 <= across <= 1.0 + 1e-9:
                reach = max(reach, along)
        out.append(middle + direction * reach)
    return np.array(out)


def _rim(azimuth, top=BOOT_TOP, dip=BOOT_DIP):
    """Height of the shaft's rim by bearing (degrees, 0 at the front): high at the sides, a dip front and back."""
    return top - dip * abs(math.cos(math.radians(azimuth))) ** 2.4


def _legs_into_boots(skin, tiles, line):
    """Keeps the leg above `line` out of the zone the boots hide.

    The boots hide the skin's `body.feet` zone, which is whole segments of
    the body, and the top one ends in a saw-toothed edge about level with the
    rim. Looking down into a boot showed that edge and nothing under it.
    What lies above the line is drawn with the legs instead, so a leg goes
    down into its boot, and the edge is lower, under the floor the shaft
    has inside.
    """
    mesh = skin.data
    by_cell = {(tile["column"], tile["row"]): tile["id"] for tile in tiles["tiles"]}
    uv = common.get_uv(mesh, cass_spec.UV_TILE)
    co = common.coords(mesh)
    ids = []
    for polygon in mesh.polygons:
        tile = by_cell[tuple(int(math.floor(c)) for c in uv[polygon.loop_start])]
        if tile == "body.feet" and co[list(polygon.vertices)][:, 2].mean() > line:
            tile = "body.legs"
        ids.append(tile)
    common.set_tiles(mesh, tiles, ids)


def boot_cut(**changes):
    """The numbers and colours a pair of boots is made from; the defaults are the cowboy boots. See build_boots."""
    cut = types.SimpleNamespace(
        top=BOOT_TOP, dip=BOOT_DIP, offset=BOOT_OFFSET, toe=BOOT_TOE, heel=HEEL_HEIGHT, undercut=HEEL_UNDERCUT, foot=FOOT,
        toe_height=TOE_HEIGHT, heel_cup=HEEL_CUP, spring=TOE_SPRING, welt=WELT, floor=BOOT_FLOOR,
        point=(0.985, 2.6),     # how far the toe is drawn in towards its tip, and how late
        sole=0.0,               # the thickness of a slab under the whole boot, in place of the stacked heel
        body="boot", shade="boot-shade", under="boot-sole", edge="boot-sole",
        paint=None,             # (corners of a face of the upper) -> a swatch for it, or None for `body`
        details="western")      # the stitched cowboy details, or a function (ctx, obj, cut) that lays on others
    cut.__dict__.update(changes)
    return cut


def boot_wall(surface, armature, sign, azimuth, z):
    """The shaft's surface at a bearing and height, found from inside: a ray from outside could start beyond the other boot."""
    a = math.radians(azimuth)
    outward = np.array((math.sin(a), -math.cos(a), 0.0))
    at = _shin(armature, z)
    origin = Vector((at[0] * sign, at[1], z)) + Vector(outward) * 0.012
    for _ in range(3):
        location, normal, _index, _distance = surface.tree.ray_cast(origin, Vector(outward), 0.14)
        if location is None:
            return None
        # The turned-over edge of the rim faces the axis; the wall behind it is the one wanted.
        if normal.dot(Vector(outward)) > 0.0:
            return np.array(location), np.array(normal)
        origin = location + Vector(outward) * 0.0005
    return None


def _sole_slab(part, shape, sign, floor, cut, full):
    """A thick outsole under the whole boot: the outline of its underside, stood out a little and carried to the ground."""
    seat = shape[shape[..., 2] <= floor(shape[..., 1]) + 0.003]
    outline = _outline(_hull(seat[:, :2] * (sign, 1.0)), 20 if full else 8)
    middle = (outline.min(axis=0) + outline.max(axis=0)) / 2.0
    away = outline - middle
    away /= np.maximum(np.linalg.norm(away, axis=1, keepdims=True), 1e-9)
    rings = []
    # A ledge in under the upper, the slab's edge, a bulge half-way down, and the tread. The
    # coarse level has the edge and the tread only.
    profile = ((-0.014, cut.sole + 0.002), (0.005, cut.sole + 0.002), (0.008, cut.sole * 0.5), (0.004, 0.0))
    for out, z in profile if full else (profile[1], profile[3]):
        rings.append(part.verts([(x, y, z) for x, y in outline + away * out]))
    part.loft(rings, cut.under)
    part.face(rings[-1], cut.under)


def build_boots(ctx, cut=None):
    """Mid-calf cowboy boots: a scalloped shaft with pull straps and stitched flames, a pointed toe, an underslung stacked heel.

    The shaft has a dark floor inside, a little below the rim, and the legs
    are drawn down to under it (`_legs_into_boots`), so looking into a boot
    shows a leg standing in it and not the end of one.

    `cut` (boot_cut) makes another pair on the same last: its heights, the
    shape of its toe, a slab sole in place of the heel, its colours and its
    own details.
    """
    cut = cut or boot_cut()
    armature, skin, detail = ctx["armature"], ctx["skin"], ctx["detail"]
    full = detail >= 1.0
    rings = 24 if full else 11
    around = 20 if full else 10
    tree = common.bvh_of(skin)
    feet = common.coords(skin.data)
    toe = feet[feet[:, 2] < 0.08][:, 1].min() - cut.toe
    points, tangents, ankle, ball = _boot_path(armature, toe, rings, cut.top)
    centre_x = ankle[0]
    heel_front = ankle[1] - 0.024

    def floor(y):
        """The underside: on the ground under the ball, lifting a little to the tip, and rising over the arch to the heel."""
        spring = cut.spring * np.clip((ball[1] - y) / (ball[1] - toe), 0.0, 1.0) ** 2
        return cut.sole + spring + cut.heel * smoothstep(ball[1] + 0.030, heel_front, y)

    def last(y, angle):
        """A point of the boot's own cross-section along the foot: a flat sole with a welt, a domed vamp."""
        u = float(np.clip((ball[1] - y) / (ball[1] - toe), 0.0, 1.0))
        # Drawn in from the ball to a blunt point.
        half = cut.foot[0] * math.sqrt(max(1.0 - (u * cut.point[0]) ** cut.point[1], 0.0))
        low = float(floor(y))
        top = cut.foot[1] + (cut.toe_height - cut.foot[1]) * float(smoothstep(0.0, 0.9, u))
        # The toe box comes down as it narrows, so the tip is not a blunt end.
        top = low + cut.welt + (top - cut.welt) * (0.60 + 0.40 * half / cut.foot[0])
        middle = low + (top - low) * 0.42
        c, s = math.cos(angle), math.sin(angle)
        side = half * math.copysign(abs(c) ** 0.8, c)
        if s >= 0.0:
            return side, middle + (top - middle) * s ** 0.9
        if s <= -0.55:
            return half * 1.03 * float(np.clip(c / 0.835, -1.0, 1.0)), low
        # Between the side of the upper and the sole: the welt, standing out a little.
        down = min(1.0, -s / 0.30)
        return side + (math.copysign(half * 1.03, c) - side) * down, middle + (low + cut.welt - middle) * down

    side = np.array((1.0, 0.0, 0.0))
    angles = np.arange(around) * (2.0 * math.pi / around)
    radii = np.empty((rings, around))
    for index, (centre, tangent) in enumerate(zip(points, tangents)):
        front = np.cross(tangent, side)
        row = np.empty(around)
        for k, angle in enumerate(angles):
            direction = math.cos(angle) * side + math.sin(angle) * front
            found = tree.ray_cast(Vector(centre), Vector(direction), 0.14)
            row[k] = found[3] if found[0] is not None else np.nan
        fallback = np.nanmedian(row) if np.isfinite(row).any() else 0.04
        radii[index] = np.clip(np.where(np.isfinite(row), row, fallback), 0.015, 0.075) + cut.offset
    # Even the shape out along the boot and round it, so no ring stands out as a crease or a band.
    def even(radii):
        radii[1:-1] = (radii[:-2] + 2.0 * radii[1:-1] + radii[2:]) / 4.0
        return (np.roll(radii, 1, axis=1) + 2.0 * radii + np.roll(radii, -1, axis=1)) / 4.0

    radii = even(even(radii))
    # The heel is a cup of the boot's own, not the shape of the skin's heel (which the rays, cast
    # from in front of it, mostly miss): behind the ankle the rings reach out to a box, flat at the
    # back and underneath, and the evening-out afterwards rounds its corners.
    back = feet[feet[:, 2] < 0.10][:, 1].max() + cut.heel_cup[1]
    for index, (centre, tangent) in enumerate(zip(points, tangents)):
        near = 1.0 - float(smoothstep(ankle[2] + 0.015, ankle[2] + 0.085, centre[2]))
        if near <= 0.0:
            continue
        front = np.cross(tangent, side)
        for k, angle in enumerate(angles):
            direction = math.cos(angle) * side + math.sin(angle) * front
            if direction[1] <= 0.05:
                continue
            reach = (back - centre[1]) / direction[1]
            if direction[2] < -1e-6:
                # Aimed a little under the heel's height: what is left below it after the rounding is cut off flat.
                reach = min(reach, (cut.sole + cut.heel - 0.008 - centre[2]) / direction[2])
            if abs(direction[0]) > 1e-6:
                reach = min(reach, cut.heel_cup[0] / abs(direction[0]))
            share = near * float(smoothstep(0.05, 0.35, direction[1]))
            radii[index, k] += max(reach - radii[index, k], 0.0) * share
    radii = even(radii)

    shape = np.empty((rings, around, 3))
    for index, (centre, tangent) in enumerate(zip(points, tangents)):
        front = np.cross(tangent, side)
        # A coarse shaft is a prism, whose flat sides pass inside the round calf; it stands off further.
        flare = (0.008 if full else 0.017) * (1.0 - smoothstep(0.0, 0.14, cut.top - centre[2])) + (0.0 if full else 0.004)
        # Down the leg the boot is the leg's shape; from the instep on it turns into its own.
        own = float(smoothstep(ankle[1] - 0.040, ball[1] + 0.030, centre[1])) if centre[2] < ankle[2] + 0.02 else 0.0
        # The rim is scalloped, and the rings under it are drawn down with it, less and less, so
        # the leather does not fold. Where it dips it also stands off the leg a little more: the
        # radii were measured higher up, and the calf is fuller below.
        scallop = 1.0 - float(smoothstep(0.0, 0.10, cut.top - centre[2]))
        for k, angle in enumerate(angles):
            direction = math.cos(angle) * side + math.sin(angle) * front
            dip = (cut.top - _rim(math.degrees(math.atan2(math.cos(angle), math.sin(angle))), cut.top, cut.dip)) * scallop
            measured = centre + direction * (radii[index, k] + flare + 0.35 * dip) - (0.0, 0.0, dip)
            if own > 0.0:
                x, z = last(centre[1], angle)
                measured = measured * (1.0 - own) + np.array((centre[0] + x, centre[1], z)) * own
            shape[index, k] = measured
    shape[..., 2] = np.maximum(shape[..., 2], floor(shape[..., 1]))

    tip = np.array((centre_x, toe, float(floor(toe)) + cut.toe_height * 0.42))
    floor_height = cut.top - cut.dip - cut.floor
    # The legs end under the floor by more than a face of the skin is tall, so no tooth of their edge shows above it.
    _legs_into_boots(skin, ctx["tiles"], floor_height - (0.03 if full else 0.05))
    part = common.Part("Outfit_Boots", "outfit.default.shoes")
    # Where each ring is along the boot, from the rim.
    along = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
    reach = along[-1] + float(np.linalg.norm(tip - points[-1]))
    laid = {}
    for sign in (1.0, -1.0):
        mirror = np.array((sign, 1.0, 1.0))
        ring_ids = [part.verts(ring * mirror) for ring in shape]
        if full:
            # The rim has an edge: the leather turns over and a little way down inside.
            inner = shape[0].copy()
            inner[:, :2] = points[0][:2] + (inner[:, :2] - points[0][:2]) * 0.90
            inner[:, 2] -= 0.007
            ring_ids = [part.verts(inner * mirror)] + ring_ids
        first = len(ring_ids) - rings

        def upper(corners):
            """The swatch of a face of the upper, or of the sole where the face is its edge or its underside."""
            if all(c[2] <= floor(c[1]) + 0.0015 for c in corners):
                return cut.under
            if all(c[2] <= floor(c[1]) + cut.welt + 0.0015 for c in corners):
                return cut.edge
            return (cut.paint(corners) if cut.paint else None) or cut.body

        def swatch(r, i):
            if r < first:
                return cut.shade
            r -= first
            return upper((shape[r][i], shape[r][(i + 1) % around], shape[r + 1][i], shape[r + 1][(i + 1) % around]))

        base = len(part.faces)
        part.loft(ring_ids, swatch, flip=sign < 0)
        # The leather's own faces go on the boots' part of the atlas: each corner by how far
        # along the boot its ring is and how far round from the back it is. A quarter of a turn
        # is added because the rings start at the boot's outer side.
        for r in range(rings - 1):
            for i in range(around):
                index = base + (first + r) * around + i
                if part.swatches[index] != cut.body:
                    continue
                turn = 0.25 + i / around
                turn -= 1.0 if turn >= 1.0 - 1e-9 else 0.0
                j = (i + 1) % around
                laid[index] = {ring_ids[first + r][i]: (along[r], turn), ring_ids[first + r][j]: (along[r], turn + 1.0 / around),
                               ring_ids[first + r + 1][i]: (along[r + 1], turn), ring_ids[first + r + 1][j]: (along[r + 1], turn + 1.0 / around)}
        # The floor inside the shaft: across the first ring that is wholly below where it should be.
        closed = next(r for r in range(rings) if shape[r][:, 2].max() < floor_height)
        part.fan(ring_ids[first + closed], shape[closed].mean(axis=0) * mirror, "void", flip=sign > 0)
        cap = part.fan(ring_ids[-1], tip * mirror, cut.body, flip=sign < 0)
        # The fan's lower faces are the tip of the sole.
        for index in range(len(part.faces) - around, len(part.faces)):
            k = index - (len(part.faces) - around)
            part.swatches[index] = upper((shape[-1][k], shape[-1][(k + 1) % around]))
            if part.swatches[index] == cut.body:
                turn = 0.25 + k / around
                turn -= 1.0 if turn >= 1.0 - 1e-9 else 0.0
                laid[index] = {ring_ids[-1][k]: (along[-1], turn), ring_ids[-1][(k + 1) % around]: (along[-1], turn + 1.0 / around),
                               cap: (reach, turn + 0.5 / around)}

        if cut.sole:
            _sole_slab(part, shape, sign, floor, cut, full)
            continue
        # The stacked heel. Its top is the outline of the boot's own heel, so the two meet edge to
        # edge; it tapers to the ground, its back sloping forward under the boot, in layers of
        # leather that show as bands. It is cut square at the front.
        # The outline is taken a little way up the boot, above where its underside is rounded,
        # and the heel's top stands in the boot that far: taken at the underside itself the heel
        # was smaller than the boot over it, with a wedge of air round its top.
        seat = shape[(shape[..., 1] > heel_front) & (shape[..., 2] <= floor(shape[..., 1]) + HEEL_SEAT)]
        hull = _hull(seat[:, :2] * (sign, 1.0)) if len(seat) >= 3 else np.zeros((0, 2))
        if len(hull) < 5:
            # A coarse boot has too few points under the heel to give an outline; use a plain one.
            cx, back = centre_x * sign, ankle[1] + 0.060
            hull = np.array([(cx - 0.034, heel_front), (cx + 0.034, heel_front), (cx + 0.037, back - 0.016),
                             (cx + 0.020, back), (cx - 0.020, back), (cx - 0.037, back - 0.016)])
        outline = _outline(hull, 14 if full else 6)
        middle = (outline.min(axis=0) + outline.max(axis=0)) / 2.0
        layers = []
        bands = (1.0, 0.70, 0.66, 0.36, 0.32, 0.0) if full else (1.0, 0.0)
        for fraction in bands:
            taper = 1.0 - fraction
            ring = middle + (outline - middle) * (1.0 - 0.20 * taper) + (0.0, -cut.undercut * taper)
            ring[:, 1] = np.maximum(ring[:, 1], heel_front + 0.004 - cut.undercut * 0.35 * taper)
            layers.append(part.verts([(x, y, cut.heel * fraction + (HEEL_SEAT if fraction == 1.0 else 0.0)) for x, y in ring]))
        part.loft(layers, lambda r, i: "boot-shade" if r in (1, 3) else "boot-sole")
        part.face(layers[-1], "boot-sole")
    obj = part.to_object(ctx["collection"], armature, ctx["material"], ctx["palette"], ctx["tiles"], sharp_angle=50.0)
    common.set_weights(obj, common.SkinSource(skin).sample(common.coords(obj.data)))
    if cut.details == "western":
        if reach > cloth.BOOT_LENGTH:
            raise RuntimeError(f"boots: {reach:.3f} m from rim to toe is more than their part of the atlas holds ({cloth.BOOT_LENGTH} m)")
        uv = common.get_uv(obj.data, cass_spec.UV_PALETTE)
        for index, corners in laid.items():
            for loop in obj.data.polygons[index].loop_indices:
                uv[loop] = cloth.boot_uv(*corners[obj.data.loops[loop].vertex_index])
        common.set_uv(obj.data, cass_spec.UV_PALETTE, uv)

    if callable(cut.details):
        cut.details(ctx, obj, cut)
    elif full and cut.details == "western":
        surface = Surface(obj)
        applique = Applique(surface)
        for sign in (1.0, -1.0):
            def wall(azimuth, z, sign=sign):
                return boot_wall(surface, armature, sign, azimuth, z)

            # The stitching is drawn on the leather (cloth.BOOT_STITCHING), not modelled.
            # Pull straps: a loop of leather standing over the rim at each side.
            for at in (90.0, -90.0):
                a = math.radians(at)
                out = np.array((math.sin(a), -math.cos(a), 0.0))
                along = np.array((-out[1], out[0], 0.0))
                found = wall(at, cut.top - 0.02)
                if found is None:
                    continue
                base = np.array(found[0])
                # The middle of the leather, as (how proud of the wall, how high over the rim): up
                # the outside, over, and down inside. It has a thickness: a strap that is one
                # sheet is a wire loop when it is seen edge on, which is how one sees it from in
                # front.
                profile = np.array(((0.003, -0.030), (0.005, 0.016), (0.002, 0.038), (-0.006, 0.038), (-0.011, 0.014), (-0.010, -0.004)))
                run = np.gradient(profile, axis=0)
                run /= np.linalg.norm(run, axis=1)[:, None]
                # The loop's outside: to the right of the way the profile runs.
                proud_of = np.stack((run[:, 1], -run[:, 0]), axis=1)

                def at_strap(station, side, edge):
                    proud, rise = profile[station] + proud_of[station] * (BOOT_STRAP_THICK / 2.0 * side)
                    return base + out * proud + along * (BOOT_STRAP_WIDTH / 2.0 * edge) + np.array((0.0, 0.0, rise))

                def strap_sheet(corners, facing):
                    """Quads between pairs of points, each turned to face the way `facing` says for its middle."""
                    points = [at_strap(*corner) for pair in corners for corner in pair]
                    quads = []
                    for i in range(len(corners) - 1):
                        quad = (2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2)
                        p = [points[k] for k in quad]
                        normal = np.cross(p[1] - p[0], p[2] - p[0]) + np.cross(p[2] - p[0], p[3] - p[0])
                        quads.append(quad if float(np.dot(normal, facing(i))) > 0.0 else quad[::-1])
                    applique.solid(points, quads, "boot-shade")

                def in_space(direction):
                    return out * direction[0] + np.array((0.0, 0.0, direction[1]))

                stations = range(len(profile))
                # Its two faces, its two edges and its two ends, each with corners of its own.
                for side in (1.0, -1.0):
                    strap_sheet([((i, side, -1.0), (i, side, 1.0)) for i in stations],
                                lambda i, side=side: in_space(proud_of[i] + proud_of[i + 1]) * side)
                for edge in (1.0, -1.0):
                    strap_sheet([((i, 1.0, edge), (i, -1.0, edge)) for i in stations], lambda i, edge=edge: along * edge)
                for station, way in ((0, -1.0), (len(profile) - 1, 1.0)):
                    strap_sheet([((station, 1.0, -1.0), (station, 1.0, 1.0)), ((station, -1.0, -1.0), (station, -1.0, 1.0))],
                                lambda i, station=station, way=way: in_space(run[station]) * way)
        applique.apply(ctx["palette"], ctx["tiles"], "outfit.default.shoes")
    return obj
