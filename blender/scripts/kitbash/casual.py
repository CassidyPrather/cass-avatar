"""The casual wardrobe: Cor's high-necked sweater, shorts, socks and heeled boots.

Cor fitted and weighted these to the body in `blender/cass-rigged-clothes.blend`
(the file the ears and tail come from; bunny.py). The shorts are a later pair,
modelled by hand, from `blender/cass-retopo-hair-shorts.blend` (`ELSEWHERE`). The sweater, the
socks and the shorts are Cor's own. The boots are from ShimaeWorkShop's
CoatSet, which is CC0 (CREDITS.md). This module puts them on a model the
generator has built, in place of the western garments, the way fancy.py
puts a bought outfit on: Unity exchanges meshes by name on one skeleton, so
every garment name there is has to be some piece of this wardrobe.

    Outfit_Sweater   the sweater's knit                        outfit.default.top
    Outfit_Skirt     the sweater's ribbing: neck, cuffs, hem   outfit.default.top
    Outfit_Shorts    the shorts                                always
    Outfit_Boots     the boots' uppers and laces               always
    Outfit_Hat       the boots' soles and heels                always
    Outfit_Vest      the socks                                 always

Only the sweater and the vest come off. The vest is the western wardrobe's
layer (its suede vest, the neckerchief and the MERX badge), kept over Cor's
sweater (`WESTERN_VEST`): once the cloth has been worn, which goes by the
garment's name, it is joined into the skin's object, which has its material,
and the socks take its name (`keep_vest`). It stays on its own tile, so the menu's Vest switch takes it off. There is nothing to wear in
place of the shorts or the boots, so they are on `always`. The ears have no hat to make way for (Spec/gestures.json,
`plainWardrobes`).

What they are drawn with. Every garment is drawn as Cor painted it, each from
one picture: the shorts' Cor painted, with its stitching and pockets, and
blender/scripts/bake_casual.py bakes the others' from Cor's materials (the
sweater's jersey, ribbing and painted shading, the knit of the socks, the
boots' leather as Cor recoloured it). They share a sheet with the hair
(blender/scripts/make_hair_sheets.py), so this wardrobe has no more materials
than any other.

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

import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix
from mathutils.kdtree import KDTree

import cass_spec

from . import bunny, common

# Each garment name: the object of Cor's file it is cut from, which of its faces (by the
# material they had there; None is all) and the tile.
PIECES = {
    "Outfit_Sweater": ("Sweater High", ("Sweater Wool",), "outfit.default.top"),
    "Outfit_Skirt": ("Sweater High", ("Sweater Rib Cuff", "Sweater Rib Neck", "Sweater Rib Hem"), "outfit.default.top"),
    "Outfit_Shorts": ("Shorts", None, "always"),
    "Outfit_Boots": ("Boots", ("Cloth",), "always"),
    "Outfit_Hat": ("Boots", ("Boots Rubber",), "always"),
    "Outfit_Vest": ("Socks", None, "always"),
}
# The picture each object is drawn from: its name on the sheet (cass-hair-sheets.json), and in
# art/casual/ with "-color.png" after it.
PICTURES = {"Shorts": "shorts", "Sweater High": "sweater", "Boots": "boots", "Socks": "socks"}
# The UV layer each object's picture is laid out by. The shorts have theirs from Cor; `lay_out`
# makes the others'.
BAKE_UV = "BakeUV"
# Objects that are in another file of Cor's than the rest: the file, and the UV layer there that
# their picture is laid out by. The shorts are the ones Cor modelled by hand and painted
# (art/casual/shorts-color.png); the pair cut from the body, `Pants`, is still in the first file.
ELSEWHERE = {"Shorts": (bunny.RETOPO_SOURCE, "UVMap")}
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
SHARP = {"Boots": 50.0}
# How much of each of Cor's garments the low-polygon level keeps: they are modelled once, finely,
# and the phone build has a quarter of the triangles to spend. The socks are a few faces as they are.
KEEP = {"full": {}, "lite": {"Outfit_Sweater": 0.22, "Outfit_Skirt": 0.3, "Outfit_Shorts": 0.7, "Outfit_Boots": 0.2, "Outfit_Hat": 0.3}}
# Cor's garments that hang loose about the arm. Cor weighted the sleeves as the skin is weighted:
# between each arm bone and its twist helper (skeleton.json, `twist`), which turns part of the way
# with the wrist so that the forearm winds evenly. Skin is a centimetre or two from the bone, and
# a point shared between two bones that are turned apart is drawn in towards their axis by too
# little to see. The cuff is 4 to 7 cm from it and was shared about evenly: with the hand turned
# over it lost a quarter of its width, and the sleeve wound up behind it. A loose sleeve does not
# wind with the arm inside it, so what these garments had on a helper is its bone's instead.
LOOSE = ("Sweater High",)
HEELS = "High Heels"
# The western vest, neckerchief and badge worn over Cor's sweater (asked for 2026-12-18, to tie the
# two looks together). The socks are made as SOCKS, and take the name `Outfit_Vest` once cloth.wear
# has given the vest its suede and the vest has gone into the skin's object.
WESTERN_VEST = False
SOCKS = "Outfit_CasualSocks"
# The skin below the middle of the calf is hidden while boots are worn. These boots are short,
# so the skin above their socks goes with the leg instead: everything this far below the top
# of the socks and up.
SOCK_COVER = 0.02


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


def _thin(mesh, weights, keep):
    """The mesh with `keep` of its triangles, and the weights its remaining vertices then have."""
    holder = bpy.data.objects.new("casual-thin", mesh)
    bpy.context.scene.collection.objects.link(holder)
    common.set_weights(holder, weights)
    modifier = holder.modifiers.new("Thin", "DECIMATE")
    modifier.decimate_type = "COLLAPSE"
    modifier.ratio = keep
    depsgraph = bpy.context.evaluated_depsgraph_get()
    thinned = bpy.data.meshes.new_from_object(holder.evaluated_get(depsgraph), preserve_all_data_layers=True, depsgraph=depsgraph)
    holder.modifiers.remove(modifier)
    holder.data = thinned
    bpy.data.meshes.remove(mesh)
    kept = common.weights_of(holder)
    holder.vertex_groups.clear()
    bpy.data.objects.remove(holder)
    return thinned, kept


def dress(ctx):
    """Puts Cor's garments in place of the western ones on the model built so far."""
    collection, armature, tiles = ctx["collection"], ctx["armature"], ctx["tiles"]
    layout = bunny.sheet(ctx["wardrobe"])
    wanted = {source for source, _faces, _tile in PIECES.values()} | {"Skin"}
    pieces, _bones = bunny.take(sorted(wanted - set(ELSEWHERE)))
    for source, (file, layer) in ELSEWHERE.items():
        found, _bones = bunny.take([source], file)
        mesh = found[source].mesh
        for other in [entry.name for entry in mesh.uv_layers if entry.name != layer]:
            mesh.uv_layers.remove(mesh.uv_layers[other])
        mesh.uv_layers[layer].name = BAKE_UV
        pieces[source] = found[source]
    known = {bone.name for bone in armature.data.bones}
    twists = {entry["name"]: entry["parent"] for entry in cass_spec.load_skeleton()["extra"] if "twist" in entry}

    # The feet as the boots hold them. Cor's skin is this generator's own, numbered differently.
    skin = ctx["skin"]
    theirs = pieces["Skin"]
    mine = common.coords(skin.data)
    match = _settle(mine, common.coords(theirs.mesh), "the skin", ctx["level"] == "full")
    common.set_coords(skin.data, mine + (theirs.keys[HEELS] - common.coords(theirs.mesh))[match])
    skin.data.update()
    for source in PLACES:
        lay_out(pieces[source].mesh, pieces[source].face_materials, source)
    socks = pieces["Socks"]
    common.set_coords(socks.mesh, socks.keys[HEELS])

    for name, (source, faces, tile) in PIECES.items():
        if WESTERN_VEST and name == "Outfit_Vest":
            name = SOCKS
            old = None
        else:
            old = collection.objects[name]
        if old is not None and old.data.shape_keys:
            raise RuntimeError(f"casual: {name} has shape keys, which its stand-in would have to have too")
        if old is not None:
            old_data = old.data
            bpy.data.objects.remove(old)
            if old_data.users == 0:
                bpy.data.meshes.remove(old_data)

        mesh, weights = _cut(pieces[source], faces)
        if name in KEEP[ctx["level"]]:
            mesh, weights = _thin(mesh, weights, KEEP[ctx["level"]][name])
        if source in LOOSE:
            for helper, bone in twists.items():
                if helper in weights:
                    weights[bone] = weights.get(bone, 0.0) + weights.pop(helper)
        mesh.name = name
        stray = sorted(group for group, values in weights.items() if group not in known and np.any(values > 1e-6))
        if stray:
            raise RuntimeError(f"casual: {source} is weighted to bones the model does not have: {stray}")
        # Unity fans a many-sided face from one corner; leave it nothing bigger than a quad.
        bunny._quads(mesh)
        bunny._keep_layer(mesh, BAKE_UV)
        bunny._on_sheet(mesh, layout["layout"][PICTURES[source]])
        obj = common.finish_object(mesh, name, collection, armature, bunny.material(ctx), None, tiles, None,
                                   [tile] * len(mesh.polygons), sharp_angle=SHARP.get(source))
        common.set_weights(obj, weights)
        if obj.name != name:
            raise RuntimeError(f"casual: the new object came out named {obj.name}, not {name}")
        print(f"casual: {name} is {source}" + (f" ({', '.join(faces)})" if faces else "") + f", {common.triangle_count(mesh)} triangles, on {tile}")
    for piece in pieces.values():
        bpy.data.meshes.remove(piece.mesh)

    # Short boots: the skin above the socks is the leg's, and is not hidden with the feet. The
    # skin is cut along that line first, since a face of the low-polygon leg runs from the ankle to
    # the middle of the calf and is on one side of it or the other only once it is two.
    top = common.coords(collection.objects[SOCKS if WESTERN_VEST else "Outfit_Vest"].data)[:, 2].max() - SOCK_COVER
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


def keep_vest(ctx):
    """Joins the socks into the western vest, so that every garment name is the western model's (see the top)."""
    if not WESTERN_VEST:
        return
    collection = ctx["collection"]
    vest, socks, skin = collection.objects["Outfit_Vest"], collection.objects[SOCKS], ctx["skin"]
    triangles = common.triangle_count(vest.data)
    # An object has one material: the vest is drawn with the skin's, and goes into the skin's object.
    common.join(skin, vest)
    socks.name = socks.data.name = "Outfit_Vest"
    print(f"casual: the western vest ({triangles} triangles) is worn over the sweater, in the skin's object on its own tile")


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
