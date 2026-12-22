"""The fancy wardrobe: a bought outfit, refitted to this figure.

The outfit is Romantic Oath by Zorra Arce, made for another avatar (Leefa):
a shirt, a waistcoat, trousers with their shoes, a tailcoat and a cape. Its
terms do not allow passing it on, so nothing of it is in the repository:
this module reads it where whoever holds a licence has imported its package
into the Unity project (it is found by GUID, `cass_spec.local_source`), and
what is built from it
(`blender/cass-fancy.blend`, `BlenderExports/cass-fancy.fbx`) is ignored by
git. The wardrobe can only be built on such a machine.

Unity exchanges wardrobes by mesh name on one skeleton, so the figure is
built in the western wardrobe first, which makes every bone, and then each
western garment's object is replaced by a piece of the outfit under the
same name (`PIECES`). The names mean nothing here beyond that. Two tiles
are kept as switches: the tailcoat is on the vest's and the cape on the
skirt's, and everything else is on `always`. The tail is shown with the
cape off, as there is no way out from under a cape but through it. Under the outfit there is no
body: the skin keeps only what no garment ever hides, the neck and the
hands. The neck is cut along a plane that leans as the collar does, low at
the throat where the collar opens and high at the nape where the shoulders
begin.

The fit is a change of proportions, not a simulation. The two figures stand
the same way (a T-pose, facing -Y), so:

- the trunk and whatever hangs from it is moved as a column: heights by
  `_heights`, which takes the source's joints to this figure's, and each
  level scaled across and through, about the middle of the body there, by
  how this figure's skin compares with the outfit's innermost layer at that
  level (`_stations`);
- a leg is moved the same way about the line of its joints, and an arm
  along the line of its own;
- a vertex takes each of these as far as its weights are on those bones.

The collar is the one place where that is not near enough. The levels are
measured across the whole trunk, a bow in front of the collar included, and
a collar that is a few millimetres out shows the neck through it. So the
collar is then stood clear of the neck directly, all the way round
(`collar` in `dress`), and the build fails if the neck comes through it
anyway.

The outfit's own bones for cloth (the cape's, the coat tails', the tie's)
do not exist on this skeleton. What they carried follows the trunk above
the waist, and below it the skirt's chains nearest to it, which swing.
"""

import math

import bmesh
import bpy
import numpy as np

from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

import cass_spec

from . import casual, common, rig
from .common import smoothstep

# The materials the outfit is drawn with. Unity makes them, on a machine that has the outfit's
# pictures, from the outfit's own (CassFancy in the package's Editor folder).
JACKET, SHIRT, BOTTOM = "cass-fancy-jacket", "cass-fancy-shirt", "cass-fancy-bottom"
MATERIALS = (JACKET, SHIRT, BOTTOM)

# What becomes of each mesh of the outfit: the object it replaces, the tile it is on, its material.
PIECES = {
    "shirts": ("Outfit_Sweater", "always", SHIRT),
    "best": ("Outfit_Hat", "always", SHIRT),
    "Jacket": ("Outfit_Vest", "outfit.vest.layer", JACKET),
    "Manto": ("Outfit_Skirt", "outfit.skirt.bottom", JACKET),
    "bottom": ("Outfit_Shorts", "always", BOTTOM),
}
# The trousers' mesh has a loose part (the buckle), which stands in for the last name there is.
LOOSE = ("bottom", "Outfit_Boots")

# How much of each piece the low-polygon level keeps, which Android and iOS are given. The outfit is
# fitted whole and thinned afterwards, so the layers are laid as they are at the other level.
KEEP = {"full": {}, "lite": {"shirts": 0.3, "best": 0.25, "Jacket": 0.4, "Manto": 0.4, "bottom": 0.22}}

# The source's bones that this skeleton has, by its own names for them.
BONES = {"Hips": "Hips", "Spine": "Spine", "Chest": "Chest", "Neck": "Neck"}
for _side in "LR":
    BONES.update({f"Shoulder.{_side}": f"Shoulder.{_side}", f"Upper Arm.{_side}": f"UpperArm.{_side}",
                  f"Lower Arm.{_side}": f"LowerArm.{_side}", f"Hand.{_side}": f"Hand.{_side}",
                  f"Upper Leg.{_side}": f"UpperLeg.{_side}", f"Lower Leg.{_side}": f"LowerLeg.{_side}",
                  f"Foot.{_side}": f"Foot.{_side}", f"Toes.{_side}": f"Toes.{_side}"})
# Bones of the source that move with one of this skeleton's.
RIGID = {"Breast_L": "Chest", "Breast_R": "Chest", "Tie root": "Chest", "Tie": "Chest", "Tie.001": "Chest",
         "Manto root": "Chest", "Coat root": "Hips"}
# Its bones for hanging cloth, by how their names begin.
HANGING = ("Manto ", "Coat ")

SHOE = 1.25                # how much larger the shoes are than the source's
LEG = 1.45                 # how much thicker a trouser leg is
# The top of the thigh is moved as the trunk is, and the rest of the leg about its own line, with
# the one giving way to the other over this much of the source's height below the hip joint. Taken
# by the skin's weights instead, which change from the hips to the thigh within a centimetre or two
# of the crease, the two moves met in a step there: the trunk is widened more than a leg is.
THIGH_BLEND = 0.14
SLEEVE = (1.32, 1.18)      # and a sleeve, at the shoulder and at the cuff
# The skirt's chains, which carry what hangs below the waist: (row, side).
CHAINS = tuple((row, side) for row in ("Front", "Thigh", "Side", "Rear", "Back") for side in "LR")
EASE = 0.008               # room between the skin and the innermost layer, on the trunk
COLLAR_EASE = 0.004        # and at the collar
COLLAR_FROM = 1.04         # the source height the collar starts at
STATION = 0.025            # the spacing of the levels the trunk is measured at, in the source's metres
# The lowest of those levels, which is below the outfit's crotch. From there up to the hips' joint
# the figure is measured whole, thighs and all, and the trousers likewise. Measured by what is
# weighted to the trunk, as the levels above are, this figure had next to no hips: its skin is the
# thighs' from the joint down, the outfit's trousers are the hips' well below theirs, and so the
# trousers were made hardly wider than they came (x1.11) where the figure is widest, 4 cm inside
# the skin at each side, between a waist and thighs that were both made to fit.
PELVIS_FROM = 0.60
SHARP = 60.0               # edges sharper than this many degrees are creases
TUCK = 0.004               # how far under the layer over it a layer is kept
SLEEVE_TUCK = 0.012        # and a sleeve under a sleeve, which folds over it at the shoulder as the arm comes down
TUCK_REACH = 0.03          # how far through that layer a vertex is looked for
# Which layer is worn under which, innermost first, and how far under it its sleeves are kept.
LAYERS = (("shirts", "best", TUCK), ("shirts", "Jacket", SLEEVE_TUCK), ("best", "Jacket", TUCK))
# Which sleeve is worn in which. The two were weighted apart, and the inner one comes through
# the outer at the shoulder when the arm is let down (the outfit's own answer is a shape key
# that takes the inner sleeve away, which nothing here could switch with the coat).
SLEEVES = (("shirts", "Jacket"),)
FOLLOW_REACH = (0.06, 0.09)    # the inner sleeve follows wholly this near the outer, and not at all this far
FOLLOW_FROM = (0.02, 0.15)     # and from this much of a vertex's weight being on the arm and shoulder
# The poses the layers are kept apart in, beside the one they are modelled in: how far the arms
# are let down and how far turned about their length, in degrees.
POSES = ((70.0, 0.0), (70.0, 40.0), (70.0, -40.0), (35.0, 0.0))
# In those poses only what is about the armhole is moved: from and to this far from the middle,
# and from this far below the shoulder joint to this far above it.
ARMHOLE = (0.10, 0.22, -0.18, 0.02)
POSED_MOST = 0.012
TAIL_TILE = "outfit.default.bottom"
NECK_WIDTH = 0.3           # what of the skin is the neck: within this of the middle
NECK_REACH = 0.12          # how far from the neck's axis the neck and the collar are looked for
# Where the neck is cut under the collar: a plane through a point this far in front of the neck's
# axis and this far below the foot of the collar's opening, and one this far behind the axis and
# this far below the collar's top.
THROAT = (0.03, 0.014)
NAPE = (0.045, 0.023)
COLLAR_GRID = (10.0, 0.004)    # the collar is measured against the neck every so many degrees and metres
COLLAR_FADE = 0.03             # below the cut, what the collar was moved by dies away over this height
COLLAR_AROUND = (0.07, 0.11)   # the shirt moves with its collar wholly this near the axis, and not at all this far
THROUGH_MOST = 0.0005          # the neck may be this far through the collar before the build fails


def _groups(table, names, count):
    return sum((table[name] for name in names if name in table), np.zeros(count))


def _load():
    """The outfit as it comes: per mesh, world coordinates, faces, UVs by corner and weights; and where its joints are."""
    source = cass_spec.local_source("fancy")
    if source is None:
        raise RuntimeError("fancy: the outfit is not on this machine (no asset in the Unity project has the GUID "
                           f"{cass_spec.LOCAL_SOURCES['fancy']}). It is a bought asset and is not in the repository; "
                           "import its package into the Unity project to build this wardrobe.")
    before = set(bpy.data.objects)
    kept = {kind: set(getattr(bpy.data, kind)) for kind in ("meshes", "armatures", "materials", "images", "actions")}
    bpy.ops.import_scene.fbx(filepath=str(source))
    imported = [obj for obj in bpy.data.objects if obj not in before]
    source_rig = next(obj for obj in imported if obj.type == "ARMATURE")
    joints = {bone.name: np.array(source_rig.matrix_world @ bone.head_local) for bone in source_rig.data.bones}
    pieces = {}
    for obj in imported:
        if obj.type != "MESH":
            continue
        mesh = obj.data
        world = np.array(obj.matrix_world)
        pieces[obj.name] = {
            "co": common.coords(mesh) @ world[:3, :3].T + world[:3, 3],
            "faces": [tuple(polygon.vertices) for polygon in mesh.polygons],
            "uv": common.get_uv(mesh, mesh.uv_layers[0].name),
            "weights": common.weights_of(obj),
        }
    for obj in imported:
        bpy.data.objects.remove(obj)
    for kind, had in kept.items():
        for block in [block for block in getattr(bpy.data, kind) if block not in had]:
            getattr(bpy.data, kind).remove(block)
    missing = [name for name in list(PIECES) if name not in pieces]
    if missing:
        raise RuntimeError(f"fancy: the outfit has no mesh named {missing}")
    return pieces, joints


def _extent(points):
    """Half the width of a slice of points, and its front and its back."""
    return np.percentile(np.abs(points[:, 0]), 97), np.percentile(points[:, 1], 3), np.percentile(points[:, 1], 97)


def _stations(pieces, skin, heights):
    """How the trunk compares, level by level: source heights, scale across, scale through, and the middle of each figure there."""
    inner = []
    for name, choose in (("best", lambda co, w: np.ones(len(co), dtype=bool)),
                         ("bottom", lambda co, w: (_groups(w, ("Hips", "Spine", "Chest"), len(co)) >= 0.5) | (co[:, 2] >= PELVIS_FROM - STATION)),
                         ("shirts", lambda co, w: (np.abs(co[:, 0]) < 0.055) & (co[:, 2] > COLLAR_FROM - 0.005))):
        co = pieces[name]["co"]
        inner.append(co[choose(co, pieces[name]["weights"])])
    inner = np.concatenate(inner)
    body = common.coords(skin.data)
    table = common.weights_of(skin)
    trunk = _groups(table, ("Hips", "Spine", "Chest", "Neck", "Head", "Shoulder.L", "Shoulder.R"), len(body)) >= 0.7
    neck_from = rig.head_of(skin.parent, "Neck")[2] + 0.01
    # Below the hips' joint the whole figure is the pelvis and the thighs: the arms are held out, far above.
    trunk |= (body[:, 2] < rig.head_of(skin.parent, "Hips")[2]) & (np.abs(body[:, 0]) < 0.3)
    levels = np.arange(PELVIS_FROM, 1.09 + 1e-6, STATION)
    rows = []
    for level in levels:
        theirs = inner[np.abs(inner[:, 2] - level) < STATION / 2.0]
        at = heights(level)
        ours = body[trunk & (np.abs(body[:, 2] - at) < STATION * 0.7) & ((body[:, 2] < neck_from) | (np.abs(body[:, 0]) < 0.07))]
        if len(theirs) < 12 or len(ours) < 12:
            rows.append(None)
            continue
        ease = COLLAR_EASE if level >= COLLAR_FROM else EASE
        (their_half, their_front, their_back), (our_half, our_front, our_back) = _extent(theirs), _extent(ours)
        rows.append((np.clip((our_half + ease) / their_half, 1.0, 1.8),
                     np.clip((our_back - our_front + 2.0 * ease) / (their_back - their_front), 0.9, 1.8),
                     (their_front + their_back) / 2.0, (our_front + our_back) / 2.0))
    known = [index for index, row in enumerate(rows) if row is not None]
    if len(known) < 4:
        raise RuntimeError("fancy: the trunk could be measured at too few levels to fit the outfit to it")
    columns = [np.interp(levels, levels[known], [rows[index][column] for index in known]) for column in range(4)]
    # A level's measure is noisy; its neighbours' steady it.
    for column in columns:
        column[1:-1] = (column[:-2] + 2.0 * column[1:-1] + column[2:]) / 4.0
    for level, across, through, theirs, ours in zip(levels, *columns):
        print(f"fancy: at {level:.3f} -> {heights(level):.3f} x{across:.2f} across, x{through:.2f} through, middle {theirs:+.3f} -> {ours:+.3f}")
    return (levels, *columns)


def _line(joints, names, axis):
    """A polyline through joints as a function of one coordinate of the source: returns (coordinates, points), ascending."""
    points = np.array([joints[name] for name in names])
    order = np.argsort(points[:, axis])
    return points[order, axis], points[order]


def dress(ctx):
    """Replaces the western garments with the outfit, and takes the body out from under it."""
    armature, collection, tiles, skin = ctx["armature"], ctx["collection"], ctx["tiles"], ctx["skin"]
    pieces, theirs = _load()
    ours = {bone.name: np.array(bone.head_local) for bone in armature.data.bones}

    # Heights: the soles stay on the ground and the shoes are the size they are; the knees, the
    # hips and the shoulders go to this figure's, and above the shoulders the trunk's scale goes on.
    their_heights = np.array((0.0, theirs["Foot.L"][2], theirs["Lower Leg.L"][2], theirs["Hips"][2], theirs["Upper Arm.L"][2]))
    our_heights = np.array((0.0, theirs["Foot.L"][2] * SHOE, ours["LowerLeg.L"][2], ours["Hips"][2], ours["UpperArm.L"][2] - 0.006))
    above = (ours["Neck"][2] - ours["Hips"][2]) / (theirs["Neck"][2] - theirs["Hips"][2])

    def heights(z):
        z = np.asarray(z, dtype=np.float64)
        return np.where(z <= their_heights[-1], np.interp(z, their_heights, our_heights), our_heights[-1] + above * (z - their_heights[-1]))

    levels, across, through, their_middle, our_middle = _stations(pieces, skin, heights)
    our_levels = heights(levels)

    def column(co):
        z = co[:, 2]
        return np.stack((np.interp(z, levels, across) * co[:, 0],
                         np.interp(z, levels, our_middle) + np.interp(z, levels, through) * (co[:, 1] - np.interp(z, levels, their_middle)),
                         heights(z)), axis=1)

    def leg(co, side):
        z = co[:, 2]
        at, their_line = _line(theirs, (f"Foot.{side}", f"Lower Leg.{side}", f"Upper Leg.{side}"), 2)
        our_line = np.array([ours[f"Foot.{side}"], ours[f"LowerLeg.{side}"], ours[f"UpperLeg.{side}"]])
        scale = SHOE + (LEG - SHOE) * smoothstep(theirs["Foot.L"][2], theirs["Foot.L"][2] + 0.10, z)
        return np.stack([np.interp(z, at, our_line[:, axis]) + scale * (co[:, axis] - np.interp(z, at, their_line[:, axis])) for axis in (0, 1)]
                        + [heights(z)], axis=1)

    their_hip = (theirs["Upper Leg.L"][2] + theirs["Upper Leg.R"][2]) / 2.0

    def thigh(co, side):
        """The leg's move, given way to the trunk's at the top of the thigh (THIGH_BLEND)."""
        into = smoothstep(their_hip, their_hip - THIGH_BLEND, co[:, 2])[:, None]
        return column(co) * (1.0 - into) + leg(co, side) * into

    def arm(co, side):
        sign = 1.0 if side == "L" else -1.0
        x = co[:, 0] * sign
        their_line = np.array([theirs[f"Upper Arm.{side}"], theirs[f"Lower Arm.{side}"], theirs[f"Hand.{side}"]])
        our_line = np.array([ours[f"UpperArm.{side}"], ours[f"LowerArm.{side}"], ours[f"Hand.{side}"]])
        at, to = their_line[:, 0] * sign, our_line[:, 0] * sign
        inner, outer = (to[1] - to[0]) / (at[1] - at[0]), (to[2] - to[1]) / (at[2] - at[1])
        along = np.where(x < at[0], to[0] + inner * (x - at[0]), np.where(x > at[2], to[2] + outer * (x - at[2]), np.interp(x, at, to)))
        scale = np.interp(x, (at[0], at[2]), SLEEVE)
        return np.stack([along * sign] + [np.interp(x, at, our_line[:, axis]) + scale * (co[:, axis] - np.interp(x, at, their_line[:, axis]))
                                          for axis in (1, 2)], axis=1)

    material = {name: bpy.data.materials.new(name) for name in MATERIALS}
    waist, chest = ours["SkirtRoot"][2], ours["Chest"][2]

    def hanging(co):
        """Weights for what the outfit's cloth bones carried: the trunk above the waist, the skirt's chains below."""
        z = co[:, 2]
        on_trunk = smoothstep(waist - 0.12, chest, z)
        table = {"Chest": on_trunk * (z >= chest), "Spine": on_trunk * (z < chest)}
        # How far down a chain a height is: bone 1 to the first joint, 2 to the second, 3 below.
        first, second = ours["SkirtBack2.L"][2], ours["SkirtBack3.L"][2]
        past_first = smoothstep(first + 0.05, first - 0.05, z)
        past_second = smoothstep(second + 0.05, second - 0.05, z)
        along = {1: 1.0 - past_first, 2: past_first - past_second, 3: past_second}
        # Which chains: the two nearest at that height, each as much as it is nearer than the third,
        # so that the share changes hands without a step as the nearest ones change.
        away = []
        for chain in CHAINS:
            points = np.array([ours[f"Skirt{chain[0]}{number}.{chain[1]}"] for number in (3, 2, 1)])
            # Below its last joint a chain goes on the way it was going.
            points = np.vstack((2.0 * points[0] - points[1], points))
            away.append(np.hypot(co[:, 0] - np.interp(z, points[:, 2], points[:, 0]), co[:, 1] - np.interp(z, points[:, 2], points[:, 1])))
        away = np.array(away)
        third = np.sort(away, axis=0)[2]
        share = np.clip(1.0 - away / np.maximum(third, 1e-6), 0.0, None)
        share[away.argmin(axis=0), np.arange(len(z))] += 1e-6
        share /= share.sum(axis=0)
        for chain, part in zip(CHAINS, share):
            for number in (1, 2, 3):
                table[f"Skirt{chain[0]}{number}.{chain[1]}"] = (1.0 - on_trunk) * part * along[number]
        return table

    def inside(source, co):
        """For each vertex, a point within the body near it: on the line of the arm as far as it is the arm's, in the middle of the trunk otherwise."""
        table = pieces[source]["weights"]
        within = np.stack((np.zeros(len(co)), np.interp(co[:, 2], our_levels, our_middle), co[:, 2]), axis=1)
        for side in "LR":
            line = np.array([ours[f"UpperArm.{side}"], ours[f"LowerArm.{side}"], ours[f"Hand.{side}"]])
            order = np.argsort(line[:, 0])
            on_arm = np.stack([co[:, 0]] + [np.interp(co[:, 0], line[order, 0], line[order, axis]) for axis in (1, 2)], axis=1)
            share = _groups(table, [f"{part}.{side}" for part in ("Upper Arm", "Lower Arm", "Hand")], len(co))[:, None]
            within = within * (1.0 - share) + on_arm * share
        return within

    def posed(co, weights, pose):
        """Where vertices go as the arms are let down and turned (`pose`: degrees down, degrees about the arm), skinned
        as Unity skins them: the places, and each vertex's blend of its bones' turns, by which a move there is one here."""
        down, twist = pose
        count = len(co)
        total = np.maximum(sum(weights.values()), 1e-9)
        linear = np.zeros((count, 3, 3))
        shift = np.zeros((count, 3))
        still = np.ones(count)
        for side, sign in (("L", 1.0), ("R", -1.0)):
            pivot = ours[f"UpperArm.{side}"]
            turn = np.array(Matrix.Rotation(math.radians(down * sign), 3, "Y") @ Matrix.Rotation(math.radians(twist * sign), 3, "X"))
            share = _groups(weights, [f"{bone}.{side}" for bone in ("UpperArm", "LowerArm", "Hand")], count) / total
            linear += share[:, None, None] * turn
            shift += share[:, None] * (pivot - turn @ pivot)
            still -= share
        linear += still[:, None, None] * np.eye(3)
        return (lambda points: np.einsum("nij,nj->ni", linear, points) + shift), np.linalg.inv(linear)

    def tuck(under, over, deep, pose=(0.0, 0.0)):
        """Moves what of one piece comes through another, or lies closer under it than it may, back under it.

        How close it may lie is `TUCK`, and `deep` as far as a vertex is the arm's or the shoulder's.
        The two are looked at in a pose, and what has to move there is moved here by as much as
        makes it so.
        """
        rest, weights = fitted[under]
        faces = pieces[under]["faces"]
        table = pieces[under]["weights"]
        limb = _groups(table, [f"{bone}.{side}" for bone in ("Shoulder", "Upper Arm", "Lower Arm", "Hand") for side in "LR"], len(rest))
        room = TUCK + (deep - TUCK) * smoothstep(*FOLLOW_FROM, limb)
        place, back = posed(rest, weights, pose)
        co = place(rest)
        cover_place, _ = posed(*fitted[over], pose)
        cover_co = cover_place(fitted[over][0])
        cover = BVHTree.FromPolygons([tuple(point) for point in cover_co], pieces[over]["faces"])
        out = co - place(inside(under, rest))
        out /= np.maximum(np.linalg.norm(out, axis=1), 1e-9)[:, None]
        start = co.copy()
        moved = 0
        for index, (point, way) in enumerate(zip(co, out)):
            # The cover within reach below a vertex: the vertex has come through it. Above and near: it is about to.
            hit = cover.ray_cast(Vector(point), Vector(-way), TUCK_REACH)[0] or cover.ray_cast(Vector(point), Vector(way), room[index])[0]
            if hit is not None:
                co[index] = np.array(hit) - room[index] * way
                moved += 1
        # A face can come through between its vertices, where it is a ridge or the cover folds
        # in. So the middle of each face and of each of its edges is looked at as well, and the
        # face pressed in by as much as the deepest of them is through.
        sunk = 0
        press = np.zeros((len(co), 3))
        depth = np.zeros(len(co))
        for face in faces:
            face = list(face)
            corners, ways, most = co[face], out[face], room[face].max()
            by, along = 0.0, None
            for sample, way in [(corners.mean(axis=0), ways.mean(axis=0))] + [
                    ((corners[i] + corners[i - 1]) / 2.0, (ways[i] + ways[i - 1]) / 2.0) for i in range(len(face))]:
                way = way / max(np.linalg.norm(way), 1e-9)
                hit, _normal, _index, distance = cover.ray_cast(Vector(sample), Vector(-way), TUCK_REACH)
                if hit is not None and distance + most > by:
                    by, along = distance + most, way
            if along is not None:
                sunk += 1
                # A vertex is pressed once, by the most that any face it is in asks for.
                for vertex in face:
                    if by > depth[vertex]:
                        depth[vertex], press[vertex] = by, -by * along
        co += press
        # And the other way about: what lies over a vertex of the cover, or closer under it than
        # it may, is pressed in as far as it takes.
        # (Only as they are modelled: with an arm let down, the sleeve lies along the trunk, and
        # what is over a vertex of the one may well be the other.)
        lower = BVHTree.FromPolygons([tuple(point) for point in co], faces)
        out = cover_co - cover_place(inside(over, fitted[over][0]))
        out /= np.maximum(np.linalg.norm(out, axis=1), 1e-9)[:, None]
        press = np.zeros((len(co), 3))
        depth = np.zeros(len(co))
        for point, way in zip(cover_co, out) if pose == (0.0, 0.0) else ():
            hit, _normal, face, distance = lower.ray_cast(Vector(point), Vector(way), TUCK_REACH)
            through = hit is not None
            if not through:
                hit, _normal, face, distance = lower.ray_cast(Vector(point), Vector(-way), deep)
            if hit is None:
                continue
            for vertex in faces[face]:
                by = distance + room[vertex] if through else room[vertex] - distance
                if by > depth[vertex]:
                    depth[vertex], press[vertex] = by, -by * way
        co += press
        change = co - start
        if pose != (0.0, 0.0):
            # Only where the sleeve is set in, which is where the layers shear as the arm turns.
            joint = ours["UpperArm.L"]
            across, up = np.abs(rest[:, 0]), rest[:, 2] - joint[2]
            change[(across < ARMHOLE[0]) | (across > ARMHOLE[1]) | (up < ARMHOLE[2]) | (up > ARMHOLE[3])] = 0.0
            # And by no more than a little: a vertex that would have to go far is one the pose
            # has folded onto something else, and moving it here would only show elsewhere.
            far = np.linalg.norm(change, axis=1)
            print(f"fancy:   the most a vertex is asked to move is {far.max() * 1000.0:.0f} mm; {np.count_nonzero(far > POSED_MOST)} are held to {POSED_MOST * 1000.0:.0f}")
            change *= np.minimum(1.0, POSED_MOST / np.maximum(far, 1e-9))[:, None]
        rest += np.einsum("nij,nj->ni", back, change)
        print(f"fancy: arms {pose[0]:.0f} down and {pose[1]:+.0f} about: {moved} of {len(co)} vertices of {under} are tucked under {over}, "
              f"and {sunk} faces and {np.count_nonzero(depth)} vertices pressed under it")

    def follow(under, over):
        """Gives a sleeve the weights of the sleeve worn over it, so that the two bend as one and stay as they were laid."""
        co, weights = fitted[under]
        cover_co, cover_weights = fitted[over]
        count = len(co)
        tree = KDTree(len(cover_co))
        for index, point in enumerate(cover_co):
            tree.insert(Vector(point), index)
        tree.balance()
        total = sum(weights.values())
        limbs = [f"{bone}.{side}" for bone in ("Shoulder", "UpperArm", "LowerArm", "Hand") for side in "LR"]
        limb = _groups(weights, limbs, count) / np.maximum(total, 1e-9)
        bones = sorted(cover_weights)
        theirs = np.stack([cover_weights[bone] for bone in bones], axis=1)
        theirs /= np.maximum(theirs.sum(axis=1), 1e-9)[:, None]
        of_limb = np.array([bone in limbs for bone in bones])
        taken = np.zeros((count, len(bones)))
        share = np.zeros(count)
        for index in range(count):
            near = tree.find_n(Vector(co[index]), 4)
            pull = np.array([1.0 / (distance * distance + 1e-8) for _point, _vertex, distance in near])
            taken[index] = (theirs[[vertex for _point, vertex, _distance in near]] * pull[:, None]).sum(axis=0) / pull.sum()
            # As far as either is the arm's there: the outer sleeve's weights reach further into
            # the trunk than the inner one's, and where only the outer one turns with the arm it
            # sinks through the other.
            share[index] = smoothstep(FOLLOW_REACH[1], FOLLOW_REACH[0], near[0][2]) * smoothstep(*FOLLOW_FROM, max(limb[index], taken[index, of_limb].sum()))
        mixed = {bone: values / np.maximum(total, 1e-9) * (1.0 - share) for bone, values in weights.items()}
        for column_index, bone in enumerate(bones):
            mixed[bone] = mixed.get(bone, np.zeros(count)) + taken[:, column_index] * share
        fitted[under] = (co, mixed)
        print(f"fancy: {np.count_nonzero(share > 0.5)} of {count} vertices of {under} bend as {over} does")

    def fit(source):
        data = pieces[source]
        co, table = data["co"], data["weights"]
        count = len(co)
        legs = {side: _groups(table, [f"{part}.{side}" for part in ("Upper Leg", "Lower Leg", "Foot", "Toes")], count) for side in "LR"}
        arms = {side: _groups(table, [f"{part}.{side}" for part in ("Upper Arm", "Lower Arm", "Hand")], count) for side in "LR"}
        rest = np.clip(1.0 - sum(legs.values()) - sum(arms.values()), 0.0, 1.0)
        total = (rest + sum(legs.values()) + sum(arms.values()))[:, None]
        moved = (column(co) * rest[:, None] + sum(thigh(co, side) * legs[side][:, None] for side in "LR")
                 + sum(arm(co, side) * arms[side][:, None] for side in "LR")) / total

        weights = {}
        for theirs_name, values in table.items():
            target = BONES.get(theirs_name) or RIGID.get(theirs_name)
            if target is not None:
                weights[target] = weights.get(target, np.zeros(count)) + values
        hung = _groups(table, [bone for bone in table if bone.startswith(HANGING) and bone not in RIGID], count)
        if np.any(hung > 0.0):
            for bone, values in hanging(moved).items():
                weights[bone] = weights.get(bone, np.zeros(count)) + values * hung
        unknown = [bone for bone in table if bone not in BONES and bone not in RIGID and not bone.startswith(HANGING)]
        if unknown:
            raise RuntimeError(f"fancy: {source} is weighted to bones this fit does not know: {unknown}")
        return moved, weights

    def make(source, name, tile, look, keep=None):
        data = pieces[source]
        moved, weights = fitted[source]
        count = len(moved)
        faces, uv = data["faces"], data["uv"]
        if keep is not None:
            chosen = [index for index, face in enumerate(faces) if all(keep[v] for v in face)]
            corner = np.concatenate(([0], np.cumsum([len(face) for face in faces])))
            uv = np.concatenate([uv[corner[index]:corner[index + 1]] for index in chosen])
            used = np.flatnonzero(keep)
            renumber = {int(old): new for new, old in enumerate(used)}
            faces = [tuple(renumber[v] for v in faces[index]) for index in chosen]
            moved = moved[used]
            weights = {bone: values[used] for bone, values in weights.items()}

        old = bpy.data.objects[name]
        old_mesh = old.data
        bpy.data.objects.remove(old)
        bpy.data.meshes.remove(old_mesh)
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([tuple(point) for point in moved], [], faces)
        mesh.update()
        obj = common.finish_object(mesh, name, collection, armature, material[look], None, tiles, None, [tile] * len(faces),
                                   sharp_angle=SHARP)
        common.set_uv(mesh, cass_spec.UV_PALETTE, np.clip(uv, 0.0, 1.0))
        common.set_weights(obj, weights)
        print(f"fancy: {source} is {name}, {common.triangle_count(mesh)} triangles, from {moved[:, 2].min():.3f} to {moved[:, 2].max():.3f} m")
        return obj

    neck_line = np.array([ours["Neck"], ours["Head"]])

    def neck_axis(z):
        """Where the neck's axis is at a height."""
        return Vector((0.0, float(np.interp(z, neck_line[:, 2], neck_line[:, 1])), float(z)))

    def collar():
        """Stands the shirt's collar clear of the neck, and returns the plane the neck is cut along under it.

        The neck and the collar are measured from the neck's axis, every few degrees about it and
        every few millimetres up it. Where the collar is nearer the neck than `COLLAR_EASE`, or
        inside it, the shirt is moved out from the axis by what is missing: everything at that
        bearing and height by the same, so that the collar keeps its thickness and its wings their
        shape, and less the further from the neck it is.
        """
        co = fitted["shirts"][0]
        cloth = BVHTree.FromPolygons([tuple(point) for point in co], pieces["shirts"]["faces"])
        body = BVHTree.FromPolygons([tuple(point) for point in common.coords(skin.data)],
                                    [tuple(polygon.vertices) for polygon in skin.data.polygons])
        top = co[np.abs(co[:, 0]) < NECK_WIDTH][:, 2].max()
        # The foot of the collar's opening: going down the front, the first height the shirt is closed at.
        foot = top
        for z in np.arange(top - 0.001, ours["Neck"][2], -0.001):
            foot = z
            if cloth.ray_cast(neck_axis(z) + Vector((0.002, 0.0, 0.0)), Vector((0.0, -1.0, 0.0)), NECK_REACH)[0] is not None:
                break
        low = np.array((0.0, neck_axis(foot)[1] - THROAT[0], foot - THROAT[1]))
        high = np.array((0.0, neck_axis(top)[1] + NAPE[0], top - NAPE[1]))
        slope = (high[2] - low[2]) / (high[1] - low[1])

        def cut(y):
            return low[2] + slope * (y - low[1])

        step, rise = COLLAR_GRID
        bearings = np.arange(0.0, 360.0, step)
        rows = np.arange(low[2] - COLLAR_FADE, top + rise, rise)
        need = np.full((len(rows), len(bearings)), np.nan)
        opening = np.zeros(need.shape, dtype=bool)
        for row, z in enumerate(rows):
            origin = neck_axis(z)
            for column_index, bearing in enumerate(np.radians(bearings)):
                way = Vector((math.sin(bearing), -math.cos(bearing), 0.0))
                hit, _normal, _index, distance = body.ray_cast(origin + NECK_REACH * way, -way, NECK_REACH)
                if hit is None or z < cut(hit[1]):
                    continue
                neck = NECK_REACH - distance
                hit, _normal, _index, distance = cloth.ray_cast(origin, way, NECK_REACH)
                if hit is None:
                    opening[row, column_index] = True
                else:
                    need[row, column_index] = max(0.0, neck + COLLAR_EASE - distance)
        # Where the collar is open, its edges are moved as the collar is on either side of the opening.
        for row in range(len(rows)):
            known = ~np.isnan(need[row])
            if known.any() and opening[row].any():
                need[row, opening[row]] = np.interp(bearings[opening[row]], bearings[known], need[row, known], period=360.0)
        # Below the cut there is no neck to clear: what was moved above dies away. Above the neck's last, it goes on.
        for column_index in range(len(bearings)):
            known = np.flatnonzero(~np.isnan(need[:, column_index]))
            if len(known) == 0:
                need[:, column_index] = 0.0
                continue
            values = np.interp(rows, rows[known], need[known, column_index])
            first = rows[known[0]]
            need[:, column_index] = values * smoothstep(first - COLLAR_FADE, first, rows)
        # Each measure stands for what is about it, and the whole is then smoothed, which takes none of them below itself.
        def beside(grid):
            """A grid's neighbours and itself: about the neck, where the last bearing is beside the first, and then up it."""
            yield np.stack([np.roll(grid, shift, axis=1) for shift in (-1, 0, 1)])
            padded = np.pad(grid, ((1, 1), (0, 0)), mode="edge")
            yield np.stack((padded[:-2], padded[1:-1], padded[2:]))

        for about in (1, 2):
            need = list(beside(need))[about - 1].max(axis=0)
        for about in (1, 2):
            need = np.tensordot((0.25, 0.5, 0.25), list(beside(need))[about - 1], axes=1)

        middle = np.interp(co[:, 2], neck_line[:, 2], neck_line[:, 1])
        out = np.stack((co[:, 0], co[:, 1] - middle), axis=1)
        far = np.maximum(np.hypot(out[:, 0], out[:, 1]), 1e-9)
        out /= far[:, None]
        across = (np.degrees(np.arctan2(out[:, 0], -out[:, 1])) % 360.0) / step
        up = np.clip((co[:, 2] - rows[0]) / rise, 0.0, len(rows) - 1.0)
        left, below = np.floor(across).astype(int) % len(bearings), np.floor(up).astype(int)
        right, above = (left + 1) % len(bearings), np.minimum(below + 1, len(rows) - 1)
        along, higher = across - np.floor(across), up - below
        move = ((need[below, left] * (1.0 - along) + need[below, right] * along) * (1.0 - higher)
                + (need[above, left] * (1.0 - along) + need[above, right] * along) * higher)
        move *= smoothstep(COLLAR_AROUND[1], COLLAR_AROUND[0], far) * (co[:, 2] >= rows[0])
        co[:, :2] += move[:, None] * out
        print(f"fancy: the collar opens down to {foot:.3f} m and stands to {top:.3f}; {np.count_nonzero(move > 1e-4)} vertices of the shirt "
              f"are moved clear of the neck, by {move.max() * 1000.0:.1f} mm at the most")
        return low, high

    def comes_through():
        """How far the neck that is kept comes through the shirt, at the most, and how near the shirt is to it at the least."""
        co = fitted["shirts"][0]
        cloth = BVHTree.FromPolygons([tuple(point) for point in co], pieces["shirts"]["faces"])
        body = common.coords(skin.data)
        points = [body[list(polygon.vertices)].mean(axis=0) for polygon in skin.data.polygons] + list(body)
        worst, nearest = 0.0, NECK_REACH
        for point in points:
            origin = neck_axis(point[2])
            way = Vector(point) - origin
            far = way.length
            if abs(point[0]) > NECK_WIDTH or far > NECK_REACH or far < 1e-6:
                continue
            way.normalize()
            hit, _normal, _index, distance = cloth.ray_cast(origin, way, far)
            if hit is not None:
                worst = max(worst, far - distance)
            hit, _normal, _index, distance = cloth.ray_cast(Vector(point), way, NECK_REACH)
            if hit is not None:
                nearest = min(nearest, distance)
        return worst, nearest

    fitted = {source: fit(source) for source in PIECES}
    # The collar first, as the layers over the shirt are then laid on it where it stands.
    for _ in range(2):
        neck_low, neck_high = collar()
    # The layers took the fit each by its own weights, which leaves them a little out of step
    # where a sleeve leaves the trunk: each is put back under what is worn over it, twice, as
    # moving one vertex can bring the face beside it through.
    for _ in range(2):
        for under, over, deep in LAYERS:
            tuck(under, over, deep)
    for under, over in SLEEVES:
        follow(under, over)
    # And again with the arms let down and turned, where a coat's breast, which turns a little
    # with the arm, sinks into what is under it.
    for _ in range(2):
        for pose in POSES:
            for under, over, deep in LAYERS:
                tuck(under, over, deep, pose)

    for source, (name, tile, look) in PIECES.items():
        keep = None
        if source == LOOSE[0]:
            # The largest connected part is the garment; the rest is the loose part.
            parent = list(range(len(pieces[source]["co"])))

            def find(a):
                while parent[a] != a:
                    parent[a] = parent[parent[a]]
                    a = parent[a]
                return a
            for face in pieces[source]["faces"]:
                for a, b in zip(face, face[1:]):
                    parent[find(a)] = find(b)
            roots = np.array([find(index) for index in range(len(parent))])
            largest = np.bincount(roots).argmax()
            keep = roots == largest
            make(source, LOOSE[1], tile, look, ~keep)
        make(source, name, tile, look, keep)

    # The tail has nowhere to go under a cape but through it, so it is worn with the cape off:
    # it is on the tile that is shown when the skirt's is not.
    tail = bpy.data.objects["Tail"]
    common.set_tiles(tail.data, tiles, [TAIL_TILE] * len(tail.data.polygons))

    # No body under the clothes: the skin keeps what no garment hides.
    always = next(tile for tile in tiles["tiles"] if tile["id"] == "always")
    mesh = skin.data
    tile_of = np.floor(common.get_uv(mesh, cass_spec.UV_TILE)).astype(int)
    starts = np.array([polygon.loop_start for polygon in mesh.polygons])
    gone = (tile_of[starts, 0] != always["column"]) | (tile_of[starts, 1] != always["row"])
    gone = np.flatnonzero(gone)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[int(index)] for index in gone], context="FACES")
    # Nor the foot of the neck, which the collar stands around. It is cut where the plane goes
    # and not face by face: a face left whole reaches out over the shoulder, through the shirt.
    neck = [face for face in bm.faces if all(abs(vertex.co.x) < NECK_WIDTH for vertex in face.verts)]
    parts = set(neck) | {edge for face in neck for edge in face.edges} | {vertex for face in neck for vertex in face.verts}
    lean = neck_high - neck_low
    bmesh.ops.bisect_plane(bm, geom=list(parts), dist=1e-6, plane_co=Vector(neck_low),
                           plane_no=Vector((0.0, -lean[2], lean[1])).normalized(), clear_inner=True)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    print(f"fancy: the skin keeps {common.triangle_count(mesh)} triangles: its hands, and its neck above {neck_low[2]:.3f} m "
          f"at the throat and {neck_high[2]:.3f} at the nape")
    worst, nearest = comes_through()
    print(f"fancy: the neck is {worst * 1000.0:.1f} mm through the collar at the most, and the collar {nearest * 1000.0:.1f} mm from it at the least")
    if worst > THROUGH_MOST:
        raise RuntimeError(f"fancy: the neck comes {worst * 1000.0:.1f} mm through the shirt's collar")

    for source, keep in KEEP[ctx["level"]].items():
        obj = collection.objects[PIECES[source][0]]
        before = common.triangle_count(obj.data)
        fine = obj.data
        # A copy, as what is thinned is deleted, and an object goes with its mesh.
        mesh, weights = casual._thin(fine.copy(), common.weights_of(obj), keep)
        # Two folds that collapse onto each other are the same face twice, which an FBX loses.
        mesh.validate()
        obj.data = mesh
        bpy.data.meshes.remove(fine)
        mesh.name = obj.name
        obj.vertex_groups.clear()
        common.set_weights(obj, weights)
        print(f"fancy: {source} is thinned from {before} triangles to {common.triangle_count(mesh)}")
