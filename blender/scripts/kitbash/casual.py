"""Cor's clothes, in two outfits: `casual` (sweater, shorts, socks, heeled boots) and `prairie` (the same sweater and boots with a tiered skirt and a hat).

Cor fitted and weighted the sweater, the socks and the boots to the body in
`blender/cass-rigged-clothes.blend` (the file the ears and tail come from;
bunny.py). The shorts are a later pair, modelled by hand, from
`blender/cass-retopo-hair-shorts.blend`. The boots are from ShimaeWorkShop's
CoatSet, which is CC0 (CREDITS.md). The vest, the bandana, the pin, the
tiered skirt and the hat were modelled for Cor over those, from a drawing of
Cor's, and are in `blender/cass-vest-and-skirt.blend` (`ELSEWHERE`). This
module puts them on a model the generator has built, in place of the western
garments, the way fancy.py puts a bought outfit on: Unity exchanges meshes by
name on one skeleton, so every garment name there is has to be some piece of
the wardrobe (`WARDROBES`).

    name             casual                                    prairie
    Outfit_Sweater   the sweater's knit                        the same, tucked into the skirt
    Outfit_Skirt     the sweater's ribbing: neck, cuffs, hem   the tiered skirt
    Outfit_Shorts    the shorts                                the sweater's ribbing: neck and cuffs
    Outfit_Boots     the boots' uppers and laces, the socks    the same
    Outfit_Hat       the boots' soles and heels                the hat
    Outfit_Vest      the vest and the bandana                  the same

The vest and the bandana come off (`outfit.vest.layer`), and in `prairie` the
hat (`outfit.default.hat`), which rests on there (uv-tiles.json,
`wardrobeRests`). There is nothing to wear in place of the shorts, the skirt
or the boots, so they are on `always`, and what skin the prairie outfit can
never bare is not in its model (`_bare`). The pin is polished brass, which
only the avatar's own material draws, and an object has one material: it goes
into the skin's object, on the vest's tile (`finish`). So does the darkness
inside the skirt.

The skirt and the hem of the vest go with the legs by constraints and not by
physics (carried.py).

What they are drawn with. Every garment has one picture. The shorts' Cor
painted, with its stitching and pockets; blender/scripts/bake_casual.py bakes
the sweater's, the boots' and the socks' from Cor's materials (the sweater's
jersey, ribbing and painted shading, the knit of the socks, the boots'
leather as Cor recoloured it). The vest's, the bandana's, the skirt's and the
hat's are finished pictures too, and their meshes are laid out by them
already (`BakeUV`). They share a sheet with the hair
(blender/scripts/make_hair_sheets.py), one sheet to a wardrobe, so neither has
more materials than any other.

A baked picture needs every face to have a place of its own, and Cor's
layouts are for cloth that repeats: the sweater is laid out as a sewing
pattern is, its back on its front, and the ribbing and the socks run past the
edge of their picture. So `lay_out` moves each panel of a garment to a place
of its own (`PLACES`). The bake and the generator both take the places from
there. The two boots lie on each other there too, and are painted alike.

The boots have a block heel and a platform, and the feet are drawn down into
them by a shape key Cor made (`High Heels`, on the skin and the socks). That
shape is this wardrobe's resting one, and the whole figure, skeleton
included, is stood up by the height of the sole (`stand`) so that it is on
the ground. A figure in heels is taller: Unity takes the skeleton's rest
from this wardrobe's own export for a variant that wears it
(CassBuildPlugin.UseModel).
"""

import itertools
import math
from collections import namedtuple

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

import cass_spec

from . import bunny, carried, common, hat, rig

# A piece of a garment: the object it is cut from, which of its faces (by the material they had in
# that file; None is all), the tile, and what the low-polygon level has of it, since the phone build
# has a quarter of the triangles to spend: how much of it is kept, or another object, made lighter.
Piece = namedtuple("Piece", "source faces tile lite")
RIBBING = ("Sweater Rib Cuff", "Sweater Rib Neck", "Sweater Rib Hem")
VEST_TILE, HAT_TILE = "outfit.vest.layer", "outfit.default.hat"
# What each garment name is, by wardrobe.
WARDROBES = {
    "casual": {
        "Outfit_Sweater": (Piece("Sweater High", ("Sweater Wool",), "outfit.default.top", 0.22),),
        "Outfit_Skirt": (Piece("Sweater High", RIBBING, "outfit.default.top", 0.3),),
        "Outfit_Shorts": (Piece("Shorts", None, "always", 0.7),),
        "Outfit_Boots": (Piece("Boots", ("Cloth",), "always", 0.19), Piece("Socks", None, "always", 1.0)),
        "Outfit_Hat": (Piece("Boots", ("Boots Rubber",), "always", 0.3),),
        "Outfit_Vest": (Piece("Vest", None, VEST_TILE, 0.16), Piece("Bandana", None, VEST_TILE, 0.16)),
    },
    "prairie": {
        "Outfit_Sweater": (Piece("Sweater High", ("Sweater Wool",), "outfit.default.top", 0.17),),
        "Outfit_Skirt": (Piece("Tiered Skirt", None, "always", "Tiered Skirt Low"),),
        "Outfit_Shorts": (Piece("Sweater High", RIBBING, "outfit.default.top", 0.3),),
        "Outfit_Boots": (Piece("Boots", ("Cloth",), "always", 0.145), Piece("Boots", ("Boots Rubber",), "always", 0.3), Piece("Socks", None, "always", 1.0)),
        "Outfit_Hat": (Piece("Western Hat", None, HAT_TILE, "Western Hat Low"),),
        "Outfit_Vest": (Piece("Vest", None, VEST_TILE, 0.08), Piece("Bandana", None, VEST_TILE, 0.09)),
    },
}
# The picture each object is drawn from: its name on the sheet (cass-hair-sheets.json), and in
# art/casual/ with "-color.png" after it.
PICTURES = {"Shorts": "shorts", "Sweater High": "sweater", "Boots": "boots", "Socks": "socks",
            "Vest": "vest", "Bandana": "bandana", "Tiered Skirt": "skirt", "Western Hat": "western-hat"}
# The UV layer each object's picture is laid out by. The shorts have theirs from Cor, and what is
# in OUTFITS has it already; `lay_out` makes the others'.
BAKE_UV = "BakeUV"
OUTFITS = cass_spec.REPO / "blender" / "cass-vest-and-skirt.blend"
PIN = "Vest Pin"
# Objects that are in another file than the rest: the file, and the UV layer there that
# their picture is laid out by. The shorts are the ones Cor modelled by hand and painted
# (art/casual/shorts-color.png); the pair cut from the body, `Pants`, is still in the first file.
ELSEWHERE = {"Shorts": (bunny.RETOPO_SOURCE, "UVMap"), PIN: (OUTFITS, None),
             **{name: (OUTFITS, BAKE_UV) for name in ("Vest", "Bandana", "Tiered Skirt", "Tiered Skirt Low", "Western Hat", "Western Hat Low")}}
# The vest's hem lies further out where there is a skirt under it.
OVER_SKIRT = "Over Skirt"
# For each object `lay_out` lays out: Cor's layer that its materials are drawn by, and where each
# panel goes on its picture, (u0, v0, u1, v1). A panel is the faces of one material in Cor's
# file, on one side of the body, that face up in Cor's layout (the front of the wool and the
# outside of the ribbing) or down; None is any.
PLACES = {
    "Sweater High": ("UVMap", {
        ("Sweater Wool", None, True): (0.0, 0.60, 1.0, 1.0),
        ("Sweater Wool", None, False): (0.0, 0.20, 1.0, 0.60),
        ("Sweater Rib Hem", None, True): (0.0, 0.14, 1.0, 0.20),
        ("Sweater Rib Hem", None, False): (0.0, 0.10, 1.0, 0.14),
        ("Sweater Rib Neck", None, True): (0.0, 0.05, 0.34, 0.10),
        ("Sweater Rib Neck", None, False): (0.0, 0.0, 0.34, 0.05),
        ("Sweater Rib Cuff", "L", True): (0.34, 0.05, 0.67, 0.10),
        ("Sweater Rib Cuff", "L", False): (0.34, 0.0, 0.67, 0.05),
        ("Sweater Rib Cuff", "R", True): (0.67, 0.05, 1.0, 0.10),
        ("Sweater Rib Cuff", "R", False): (0.67, 0.0, 1.0, 0.05),
    }),
    "Socks": ("KnitUV", {(None, "L", None): (0.0, 0.5, 1.0, 1.0), (None, "R", None): (0.0, 0.0, 1.0, 0.5)}),
    "Boots": ("UVMap", {(None, None, None): (0.0, 0.0, 1.0, 1.0)}),
}
GUTTER = 0.004   # kept clear inside each place's edges, so that panels do not bleed into one another
# Edges that turn more sharply than this many degrees are shaded as edges; the cloth has none.
SHARP = {"Boots": 50.0, PIN: 35.0}
PIN_LITE = 0.12
# Cor's garments that hang loose about the arm. Cor weighted the sleeves as the skin is weighted:
# between each arm bone and its twist helper (skeleton.json, `twist`), which turns part of the way
# with the wrist so that the forearm winds evenly. Skin is a centimetre or two from the bone, and
# a point shared between two bones that are turned apart is drawn in towards their axis by too
# little to see. The cuff is 4 to 7 cm from it and was shared about evenly: with the hand turned
# over it lost a quarter of its width, and the sleeve wound up behind it. A loose sleeve does not
# wind with the arm inside it, so what these garments had on a helper is its bone's instead. The
# cuff then goes with the hand on a bone of its own (carried.cuff_weights).
LOOSE = ("Sweater High",)
HEELS = "High Heels"
# The names of the objects that are drawn with the avatar's own material and go into the skin's.
SKIN_BOUND = ("Outfit_Pin", "Outfit_Dark")
# What is not worn on the legs, however low it hangs.
HANGS_FREE = ("Tail", "Hair", "Ears", "Body")
# The skin below the middle of the calf is hidden while boots are worn. These boots are short,
# so the skin above their socks goes with the leg instead: everything this far below the top
# of the socks and up.
SOCK_COVER = 0.02
# The skin of the arms is hidden under a sleeve, up to the wrist. These sleeves are wide enough to look into, and the
# skin ended in the opening, in teeth: this far up from the wrist it is the hand's, and never hidden. Much further
# and it comes through the crease of a sleeve whose cuff leans back (cuffs.py).
WRIST_SHOWS = 0.040
# The sweater tucked into the prairie skirt: the top of its waistband and where the sweater ends
# inside it, the waistband's half-width and half-depth and its middle, how far up the sweater is
# drawn in to it, and how much of it blouses over the band.
WAISTBAND = 1.1195
TUCKED = 0.022
WAIST = (0.128, 0.080, -0.047)
DRAWN_IN = 0.062
BLOUSE = 0.020
# Under the prairie skirt the legs go this high and no higher: what is above would come through the
# cloth of a lap, and is never seen.
LEGS_TO = 0.7795
# The dark that closes the skirt off inside: how high its rim is, and how far inside the cloth.
DARK_AT, DARK_INSIDE = 0.800, 0.024
# How the prairie hat is worn: the middle of the head inside its crown, from where the hair is drawn in under it, and
# how small the tufts at the foot of an ear are drawn together there, and how far below the ear's root.
HAT_MIDDLE = (0.0, -0.0306, 1.6635)
TUFTS_UNDER_HAT, TUFTS_DOWN = 0.15, 0.08
# The foot of an ear, which is under the hat, would lift off the hair as the ear is folded over and be seen under the brim: how far
# below the hat it is wholly drawn in, how much, and to how far below the ear's root.
FOOT_FROM, FOOT_TO, FOOT_IN, FOOT_DOWN = 0.003, 0.018, 0.85, 0.03
# How far under the hat the hair is kept, how far over the scalp, and the most it is let out for that.
HAT_CLEAR, HAIR_OVER_SCALP, HAIR_LET_OUT = 0.003, 0.0015, 0.004


def lay_out(mesh, face_materials, name):
    """Gives the mesh of one of Cor's objects the UV layer its picture is laid out by: each panel in its place.

    `face_materials` is the name of each face's material in Cor's file.
    """
    layer, places = PLACES[name]
    uv = common.get_uv(mesh, layer)
    co = common.coords(mesh)
    panels = {}
    for polygon, material in zip(mesh.polygons, face_materials):
        loops = list(polygon.loop_indices)
        corners = uv[loops]
        after = np.roll(corners, -1, axis=0)
        up = float((corners[:, 0] * after[:, 1] - corners[:, 1] * after[:, 0]).sum()) > 0.0
        face = (material, "L" if co[list(polygon.vertices), 0].mean() > 0.0 else "R", up)
        panel = [key for key in places if all(wanted is None or wanted == has for wanted, has in zip(key, face))]
        if len(panel) != 1:
            raise RuntimeError(f"casual: {len(panel)} places on the picture of {name} for a face of {face}; see what Cor changed")
        panels.setdefault(panel[0], []).extend(loops)
    if set(panels) != set(places):
        raise RuntimeError(f"casual: {name} has nothing to go in {sorted(map(str, set(places) - set(panels)))}; see what Cor changed")
    placed = np.empty_like(uv)
    for panel, loops in panels.items():
        corners = uv[loops]
        low, high = corners.min(axis=0), corners.max(axis=0)
        place = np.array(places[panel])
        start, end = place[:2] + GUTTER, place[2:] - GUTTER
        placed[loops] = start + (corners - low) / (high - low) * (end - start)
    mesh.uv_layers.new(name=BAKE_UV, do_init=False)
    common.set_uv(mesh, BAKE_UV, placed)


def _cut(piece, materials):
    """The faces of a piece that had one of `materials`, as a mesh of their own, with the weights of its vertices."""
    mesh = piece.mesh.copy()
    if materials is None:
        return mesh, piece.weights
    work = bmesh.new()
    work.from_mesh(mesh)
    work.faces.ensure_lookup_table()
    marked = work.verts.layers.int.new("was")
    for vertex in work.verts:
        vertex[marked] = vertex.index
    doomed = [face for face, name in zip(work.faces, piece.face_materials) if name not in materials]
    if len(doomed) == len(work.faces):
        raise RuntimeError(f"casual: nothing of {mesh.name} is drawn with {materials}")
    bmesh.ops.delete(work, geom=doomed, context="FACES")
    work.verts.ensure_lookup_table()
    kept = [vertex[marked] for vertex in work.verts]
    work.verts.layers.int.remove(marked)
    work.to_mesh(mesh)
    work.free()
    return mesh, {name: values[kept] for name, values in piece.weights.items()}


def _settle(points, target, what, exact):
    """For each point, the vertex of `target` it is (the two files number their vertices their own way).

    The low-polygon skin is not Cor's skin vertex for vertex, only the same surface: there
    (`exact` false) a point takes after the nearest vertex, however near that is.
    """
    tree = KDTree(len(target))
    for index, point in enumerate(target):
        tree.insert(point, index)
    tree.balance()
    found = [tree.find(point) for point in points]
    worst = max(distance for _co, _index, distance in found)
    if exact and worst > 0.002:
        raise RuntimeError(f"casual: {what} in Cor's file is not the generator's ({worst * 1000:.1f} mm apart at worst); "
                           "the shape for the heels cannot be carried over")
    return np.array([index for _co, index, _distance in found])


def _thin(mesh, weights, keep, spare=None):
    """The mesh with `keep` of its triangles, and the weights its remaining vertices then have.

    `spare` is, for each vertex, how much of it is to be spared: 1 where the shape matters most.
    """
    holder = bpy.data.objects.new("casual-thin", mesh)
    bpy.context.scene.collection.objects.link(holder)
    common.set_weights(holder, weights)
    modifier = holder.modifiers.new("Thin", "DECIMATE")
    modifier.decimate_type = "COLLAPSE"
    modifier.ratio = keep
    if spare is not None:
        group = holder.vertex_groups.new(name="Spare")
        for number, share in enumerate(spare):
            group.add([number], float(share), "REPLACE")
        modifier.vertex_group = group.name
        modifier.invert_vertex_group = True
        modifier.vertex_group_factor = 4.0
    depsgraph = bpy.context.evaluated_depsgraph_get()
    thinned = bpy.data.meshes.new_from_object(holder.evaluated_get(depsgraph), preserve_all_data_layers=True, depsgraph=depsgraph)
    # Two sides of a thin strip can come to be one face twice, which the FBX would lose.
    thinned.validate()
    holder.modifiers.remove(modifier)
    holder.data = thinned
    bpy.data.meshes.remove(mesh)
    kept = {name: share for name, share in common.weights_of(holder).items() if name != "Spare"}
    holder.vertex_groups.clear()
    bpy.data.objects.remove(holder)
    return thinned, kept


def _tuck(mesh, weights):
    """The sweater as it is worn inside a skirt: it ends under the waistband, is drawn in to it, and blouses a little over it."""
    co = common.coords(mesh)
    gone = (co[:, 2] < WAISTBAND - TUCKED) & (np.abs(co[:, 0]) < 0.27)
    bunny._without(mesh, gone)
    co = co[~gone]
    wide, deep, middle = WAIST
    near = (np.abs(co[:, 0]) < 0.2) & (co[:, 2] < WAISTBAND + 0.075)
    x, y, z = co[:, 0], co[:, 1] - middle, co[:, 2]
    drawn = np.where(near, (1.0 - common.smoothstep(WAISTBAND - 0.004, WAISTBAND + DRAWN_IN, z)) ** 1.35, 0.0)
    scale = (1.0 - drawn) + drawn / np.maximum(np.hypot(x / wide, y / deep), 1e-6)
    falls = BLOUSE * common.smoothstep(WAISTBAND, WAISTBAND + 0.045, z) * (1.0 - common.smoothstep(WAISTBAND + 0.045, WAISTBAND + 0.09, z))
    common.set_coords(mesh, np.column_stack((x * scale, middle + y * scale, z - np.where(near, falls, 0.0))))
    mesh.update()
    return {name: values[~gone] for name, values in weights.items()}


def _show_wrists(ctx):
    """Gives the skin of the forearm next to the wrist to the hand, which nothing hides, cut square where that ends."""
    skin, tiles, armature = ctx["skin"], ctx["tiles"], ctx["armature"]
    arms, always = (cass_spec.tile_uv(tiles["by_id"][zone]) for zone in ("body.arms", "always"))
    work = bmesh.new()
    work.from_mesh(skin.data)
    layer = work.loops.layers.uv[cass_spec.UV_TILE]
    moved = 0
    for side in "LR":
        elbow, wrist = (rig.head_of(armature, f"{name}.{side}") for name in ("LowerArm", "Hand"))
        along = (wrist - elbow).normalized()
        edge = wrist - along * WRIST_SHOWS

        def on_arm(face):
            at = face.loops[0][layer].uv
            return (math.floor(at.x), math.floor(at.y)) == (math.floor(arms[0]), math.floor(arms[1])) and face.calc_center_median().x * wrist.x > 0.0

        near = [face for face in work.faces if on_arm(face)]
        geometry = list({element for face in near for element in (face, *face.edges, *face.verts)})
        bmesh.ops.bisect_plane(work, geom=geometry, plane_co=edge, plane_no=along, dist=1e-5)
        for face in work.faces:
            if on_arm(face) and (face.calc_center_median() - edge).dot(along) > 0.0:
                for loop in face.loops:
                    loop[layer].uv = always
                moved += 1
    work.to_mesh(skin.data)
    work.free()
    skin.data.update()
    print(f"casual: {moved} faces of the forearms next to the wrists show in the sleeves")


def _bare(ctx):
    """Takes away the skin that the prairie outfit covers and has no switch to uncover."""
    skin, tiles = ctx["skin"], ctx["tiles"]
    zones = {tuple(np.floor(cass_spec.tile_uv(tiles["by_id"][zone])).astype(int)) for zone in ("body.torso", "body.arms", "body.hips", "body.feet")}
    legs = tuple(np.floor(cass_spec.tile_uv(tiles["by_id"]["body.legs"])).astype(int))
    work = bmesh.new()
    work.from_mesh(skin.data)
    layer = work.loops.layers.uv[cass_spec.UV_TILE]
    before = len(work.faces)
    doomed = []
    for face in work.faces:
        at = tuple(math.floor(value) for value in face.loops[0][layer].uv)
        if at in zones or (at == legs and max(vertex.co.z for vertex in face.verts) > LEGS_TO):
            doomed.append(face)
    bmesh.ops.delete(work, geom=doomed, context="FACES")
    work.to_mesh(skin.data)
    work.free()
    skin.data.update()
    print(f"casual: {len(doomed)} of the skin's {before} faces are under the skirt, the sweater and the boots for good, and are left out")


def _dark(ctx):
    """What is seen looking up the skirt: a dark cover from the cloth in over the ends of the legs, and on the low-polygon level,
    whose material is not drawn from behind, the inside of the cloth."""
    full = ctx["level"] == "full"
    part = common.Part("Outfit_Dark", "always")
    around = 36 if full else 12
    bearings = [360.0 * step / around for step in range(around)]
    rim = part.verts([carried.on_cloth(bearing, DARK_AT, DARK_INSIDE) for bearing in bearings])
    if not full:
        hem = part.verts([carried.on_cloth(bearing, carried.BOTTOM + 0.02, DARK_INSIDE) for bearing in bearings])
        part.loft([rim, hem], "void", flip=False)
    middle = part.verts([carried.on_cloth(bearing, DARK_AT, DARK_INSIDE) * (0.5, 0.5, 1.0) + (0.0, -0.012, 0.055) for bearing in bearings])
    part.loft([middle, rim], "void", flip=False)
    part.fan(middle, (0.0, -0.030, DARK_AT + 0.075), "void", flip=True)
    obj = part.to_object(ctx["collection"], ctx["armature"], ctx["material"], ctx["palette"], ctx["tiles"], recalc=False)
    common.set_weights(obj, carried.skirt_weights(common.coords(obj.data)))
    return obj


def _under_hat(ctx, worn):
    """The hair's and the ears' shapes for the hat: made for the western one, they are made again for this one."""
    collection, armature = ctx["collection"], ctx["armature"]
    tree, head = common.bvh_of(worn), common.bvh_of(collection.objects["Body"])
    middle = np.array(HAT_MIDDLE)

    def beyond(point):
        """How far out through the hat a point is, seen from the middle of the head."""
        away = point - middle
        far = np.linalg.norm(away)
        at, _normal, _face, reach = tree.ray_cast(Vector(middle), Vector(away / far), 0.5)
        return 0.0 if at is None else max(0.0, far - (reach - HAT_CLEAR))

    def draw_in(index, by):
        """Draws a point in towards the middle of the head, but not under the scalp, which would then show."""
        away = under[index] - middle
        far = np.linalg.norm(away)
        scalp = head.ray_cast(Vector(middle), Vector(away / far), 0.5)[3] or 0.0
        under[index] = middle + away / far * min(far, max(0.3 * far, far - by, scalp + HAIR_OVER_SCALP))

    locks = collection.objects["Hair"]
    keys = locks.data.shape_keys.key_blocks
    bare = common.key_coords(keys["Basis"])
    under = bare.copy()
    for index in range(len(under)):
        out = beyond(under[index])
        if out:
            draw_in(index, out)
    # A face between points that are inside can still come through where the hat is narrower.
    faces = [tuple(face.vertices) for face in locks.data.polygons]
    for _round in range(6):
        for corners in faces:
            if np.linalg.norm(under[list(corners)] - middle, axis=1).min() > 0.26:
                continue
            spots = [under[list(corners)].mean(axis=0)] + [(under[a] + under[b]) / 2 for a, b in zip(corners, corners[1:] + corners[:1])]
            out = max(beyond(spot) for spot in spots)
            if out > 0.001:
                for index in corners:
                    draw_in(index, out)
    # And one between points that are over the scalp can still pass under a curve of it, and there are gaps in the hair that
    # the tufts cover without the hat: under the hat, the hair is let out over both.
    before = under.copy()
    let_out = np.zeros(len(under))
    room = np.full(len(under), HAIR_LET_OUT)
    for index in np.flatnonzero(np.linalg.norm(under - middle, axis=1) < 0.17):
        away = under[index] - middle
        far = np.linalg.norm(away)
        reach = tree.ray_cast(Vector(middle), Vector(away / far), 0.5)[3]
        if reach is not None:
            room[index] = np.clip(reach - 0.001 - far, 0.0, HAIR_LET_OUT)
    for _round in range(8):
        for corners in faces:
            corners = list(corners)
            points = under[corners]
            if np.linalg.norm(points - middle, axis=1).max() > 0.17 or points[:, 2].min() < middle[2]:
                continue
            each = np.eye(len(corners))
            short = 0.0
            # Its middle, towards each corner, across from each, and the middle of every line between two: a face of four may be folded.
            for share in (np.ones(len(corners)), *(each * 2 + 1), *(1.0 - each), *(a + b for a, b in itertools.combinations(each, 2))):
                away = (points * share[:, None]).sum(axis=0) / share.sum() - middle
                far = np.linalg.norm(away)
                scalp = head.ray_cast(Vector(middle), Vector(away / far), 0.5)[3]
                if scalp is not None and scalp - far < 0.004:
                    short = max(short, scalp + HAIR_OVER_SCALP - far)
            let_out[corners] = np.minimum(room[corners], let_out[corners] + short)
            outward = before[corners] - middle
            under[corners] = before[corners] + outward / np.linalg.norm(outward, axis=1)[:, None] * let_out[corners][:, None]
    pressed = int((np.abs(under - bare).max(axis=1) > 1e-6).sum())
    common.set_key_coords(keys[hat.HAIR_SHAPE], under)

    # The ears come up through the hat where they grow, and what is above it is as it was. The tufts at their feet would show
    # as specks on the felt, and are drawn together inside, and so are the feet themselves.
    ears = collection.objects["Ears"]
    keys = ears.data.shape_keys.key_blocks
    result = common.key_coords(keys["Basis"])
    work = bmesh.new()
    work.from_mesh(ears.data)
    parts = sorted(bunny._islands(work), key=len)
    work.free()
    for part in parts[:-2]:
        side = "L" if result[part, 0].mean() > 0.0 else "R"
        root = np.array(rig.head_of(armature, f"Ear1.{side}"))
        result[part] = root - (0.0, 0.0, TUFTS_DOWN) + (result[part] - root) * TUFTS_UNDER_HAT
    for part in parts[-2:]:
        side = "L" if result[part, 0].mean() > 0.0 else "R"
        foot = np.array(rig.head_of(armature, f"Ear1.{side}")) - (0.0, 0.0, FOOT_DOWN)
        for index in part:
            below = tree.ray_cast(Vector(result[index]), Vector((0.0, 0.0, 1.0)), 0.2)[3]
            if below is not None:
                share = np.clip((below - FOOT_FROM) / (FOOT_TO - FOOT_FROM), 0.0, 1.0)
                result[index] += (foot - result[index]) * FOOT_IN * share * share * (3.0 - 2.0 * share)
    common.set_key_coords(keys[bunny.EAR_SHAPE], result)
    print(f"casual: {pressed} of the hair's points are drawn in under the hat, and the ears come up through its crown")


def _at_level(piece, level):
    """The piece as a level has it: `lite` is then how much of the object is kept."""
    if level != "lite":
        return piece._replace(lite=1.0)
    return piece._replace(source=piece.lite, lite=1.0) if isinstance(piece.lite, str) else piece


def dress(ctx):
    """Puts the wardrobe's garments in place of the western ones on the model built so far."""
    collection, armature, tiles, level = ctx["collection"], ctx["armature"], ctx["tiles"], ctx["level"]
    wardrobe = {name: [_at_level(piece, level) for piece in parts] for name, parts in WARDROBES[ctx["wardrobe"]].items()}
    skirted = ctx["wardrobe"] == "prairie"
    layout = bunny.sheet(ctx["wardrobe"])
    sources = {piece.source for parts in wardrobe.values() for piece in parts} | {"Skin", PIN}
    pieces, _bones = bunny.take(sorted(sources - set(ELSEWHERE)))
    for file in {ELSEWHERE[name][0] for name in sources & set(ELSEWHERE)}:
        found, _bones = bunny.take(sorted(name for name in sources & set(ELSEWHERE) if ELSEWHERE[name][0] == file), file)
        pieces.update(found)
    for name in sources & set(ELSEWHERE):
        layer = ELSEWHERE[name][1]
        if layer is not None:
            mesh = pieces[name].mesh
            for other in [entry.name for entry in mesh.uv_layers if entry.name != layer]:
                mesh.uv_layers.remove(mesh.uv_layers[other])
            mesh.uv_layers[layer].name = BAKE_UV
    known = {bone.name for bone in armature.data.bones}
    twists = {entry["name"]: entry["parent"] for entry in cass_spec.load_skeleton()["extra"] if "twist" in entry}

    # The feet as the boots hold them. Cor's skin is this generator's own, numbered differently.
    skin = ctx["skin"]
    theirs = pieces["Skin"]
    mine = common.coords(skin.data)
    match = _settle(mine, common.coords(theirs.mesh), "the skin", level == "full")
    common.set_coords(skin.data, mine + (theirs.keys[HEELS] - common.coords(theirs.mesh))[match])
    skin.data.update()
    for source in PLACES:
        lay_out(pieces[source].mesh, pieces[source].face_materials, source)
    socks = pieces["Socks"]
    common.set_coords(socks.mesh, socks.keys[HEELS])
    top = common.coords(socks.mesh)[:, 2].max() - SOCK_COVER

    # What was made over the sweater hangs where the outfit wants it.
    for name in ("Vest", PIN):
        if skirted:
            common.set_coords(pieces[name].mesh, pieces[name].keys[OVER_SKIRT])
    pieces["Vest"].weights = carried.vest_weights(common.coords(pieces["Vest"].mesh), pieces["Vest"].weights)
    for name in sources & {"Tiered Skirt", "Tiered Skirt Low"}:
        pieces[name].weights = carried.skirt_weights(common.coords(pieces[name].mesh))

    # What goes round the neck, taken in before anything is thinned, so both levels wear it alike.
    neck, hung = common.bvh_of(skin), common.SkinSource(skin)
    axis = tuple(np.array(rig.head_of(armature, bone)) for bone in ("Neck", "Head"))
    for name in ("Sweater High", "Bandana"):
        before = common.coords(pieces[name].mesh)
        after, taken = common.snug(before, neck, axis)
        common.set_coords(pieces[name].mesh, after)
        pieces[name].mesh.update()
        pieces[name].weights = common.rehang(pieces[name].weights, hung, after, taken)
        print(f"casual: {name} is drawn in to the neck, by {np.linalg.norm(after - before, axis=1).max() * 1000:.0f} mm at most")

    for name in wardrobe:
        old = collection.objects[name]
        if old.data.shape_keys:
            raise RuntimeError(f"casual: {name} has shape keys, which its stand-in would have to have too")
        old_data = old.data
        bpy.data.objects.remove(old)
        if old_data.users == 0:
            bpy.data.meshes.remove(old_data)
    for name, parts in wardrobe.items():
        made = []
        for piece in parts:
            source = piece.source
            mesh, weights = _cut(pieces[source], piece.faces)
            if skirted and source == "Sweater High":
                weights = _tuck(mesh, weights)
            if piece.lite < 1.0:
                mesh, weights = _thin(mesh, weights, piece.lite)
            if source in LOOSE:
                for helper, bone in twists.items():
                    if helper in weights:
                        weights[bone] = weights.get(bone, 0.0) + weights.pop(helper)
                weights = carried.cuff_weights(common.coords(mesh), weights, armature)
            mesh.name = name
            stray = sorted(group for group, values in weights.items() if group not in known and np.any(values > 1e-6))
            if stray:
                raise RuntimeError(f"casual: {source} is weighted to bones the model does not have: {stray}")
            # Unity fans a many-sided face from one corner; leave it nothing bigger than a quad.
            bunny._quads(mesh)
            bunny._keep_layer(mesh, BAKE_UV)
            bunny._on_sheet(mesh, layout["layout"][PICTURES[source.removesuffix(" Low")]])
            obj = common.finish_object(mesh, name if not made else f"{name}_{source}", collection, armature, bunny.material(ctx), None, tiles, None,
                                       [piece.tile] * len(mesh.polygons), sharp_angle=SHARP.get(source))
            common.set_weights(obj, weights)
            print(f"casual: {name} is {source}" + (f" ({', '.join(piece.faces)})" if piece.faces else "")
                  + f", {common.triangle_count(mesh)} triangles, on {piece.tile}")
            made.append(obj)
        if made[0].name != name:
            raise RuntimeError(f"casual: the new object came out named {made[0].name}, not {name}")
        for other in made[1:]:
            common.join(made[0], other)

    # The pin, in the avatar's own brass.
    mesh, weights = pieces[PIN].mesh.copy(), pieces[PIN].weights
    if level == "lite":
        mesh, weights = _thin(mesh, weights, PIN_LITE)
    bunny._quads(mesh)
    pin = common.finish_object(mesh, "Outfit_Pin", collection, armature, ctx["material"], ctx["palette"], tiles, ["brass"] * len(mesh.polygons),
                               [VEST_TILE] * len(mesh.polygons), sharp_angle=SHARP[PIN])
    common.set_weights(pin, weights)
    for piece in pieces.values():
        bpy.data.meshes.remove(piece.mesh)

    _show_wrists(ctx)

    # Short boots: the skin above the socks is the leg's, and is not hidden with the feet. The
    # skin is cut along that line first, since a face of the low-polygon leg runs from the ankle to
    # the middle of the calf and is on one side of it or the other only once it is two.
    feet, legs = (cass_spec.tile_uv(tiles["by_id"][zone]) for zone in ("body.feet", "body.legs"))
    work = bmesh.new()
    work.from_mesh(skin.data)
    zone = work.loops.layers.uv[cass_spec.UV_TILE]

    def on_feet(face):
        return all(math.floor(loop[zone].uv.x) == math.floor(feet[0]) and math.floor(loop[zone].uv.y) == math.floor(feet[1]) for loop in face.loops)

    below = [face for face in work.faces if on_feet(face)]
    geometry = list({element for face in below for element in (face, *face.edges, *face.verts)})
    bmesh.ops.bisect_plane(work, geom=geometry, plane_co=(0.0, 0.0, top), plane_no=(0.0, 0.0, 1.0), dist=1e-5)
    moved = 0
    for face in work.faces:
        if on_feet(face) and face.calc_center_median().z > top:
            for loop in face.loops:
                loop[zone].uv = legs
            moved += 1
    work.to_mesh(skin.data)
    work.free()
    skin.data.update()
    print(f"casual: {moved} faces of the skin above the socks (over {top:.3f} m) go with the leg, not the feet")
    if skirted:
        _bare(ctx)
        _dark(ctx)
        _under_hat(ctx, collection.objects["Outfit_Hat"])


def finish(ctx):
    """Joins what is drawn with the avatar's own material into the skin's object, so that every garment name is the western model's.

    It waits until the cloth has been worn (cloth.wear), which goes by the garments' names.
    """
    for name in SKIN_BOUND:
        obj = ctx["collection"].objects.get(name)
        if obj is not None:
            common.join(ctx["skin"], obj)


def lengthen(ctx):
    """Lengthens the thighs by `heeledThigh` (Spec/proportions.json): all that is below the knee goes down by it, and what is
    between the knee and the hip is stretched. The skeleton goes with it, and so does whatever is worn there; what hangs behind
    (the tail) is left as it is."""
    collection, armature = ctx["collection"], ctx["armature"]
    by = cass_spec.load_proportions()["heeledThigh"]
    hip, knee = (rig.head_of(armature, f"{name}.L").z for name in ("UpperLeg", "LowerLeg"))

    def lowered(z):
        return z - by * np.clip((hip - z) / (hip - knee), 0.0, 1.0)

    for obj in collection.objects:
        if obj.type != "MESH" or obj.name in HANGS_FREE:
            continue
        keys = obj.data.shape_keys
        for points in ([block.data for block in keys.key_blocks] if keys else []) + [obj.data.vertices]:
            co = np.empty(len(points) * 3, dtype=np.float32)
            points.foreach_get("co", co)
            co[2::3] = lowered(co[2::3])
            points.foreach_set("co", co)
        obj.data.update()
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    for bone in armature.data.edit_bones:
        if bone.name.startswith("Tail") or min(bone.head.z, bone.tail.z) >= hip:
            continue
        roll = bone.z_axis.copy()
        bone.head.z, bone.tail.z = lowered(bone.head.z), lowered(bone.tail.z)
        bone.align_roll(roll)
    bpy.ops.object.mode_set(mode="OBJECT")
    shank = (rig.head_of(armature, "LowerLeg.L") - rig.head_of(armature, "Foot.L")).length
    print(f"casual: the thighs are {by * 1000:.0f} mm longer, {hip - knee + by:.3f} m to a shank of {shank:.3f} m")


def stand(ctx):
    """Stands the figure on its soles: everything, the skeleton included, up by how far the boots reach below the ground."""
    collection, armature = ctx["collection"], ctx["armature"]
    lowest = min(common.coords(obj.data)[:, 2].min() for obj in collection.objects if obj.type == "MESH")
    lift = Matrix.Translation((0.0, 0.0, -lowest))
    for obj in collection.objects:
        if obj.type == "MESH":
            obj.data.transform(lift, shape_keys=True)
            obj.data.update()
    armature.data.transform(lift)
    bpy.context.view_layer.update()
    print(f"casual: the figure stands {-lowest * 1000:.0f} mm taller, on its heels")
    return -lowest
