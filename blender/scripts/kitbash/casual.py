"""The casual wardrobe: Cor's high-necked sweater, shorts, socks and heeled boots.

Cor fitted and weighted these to the body in `blender/cass-rigged-clothes.blend`
(the file the hair, ears and tail come from; bunny.py). The sweater, the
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

Only the sweater comes off. There is nothing to wear in place of the shorts
or the boots, so they are on `always` and the menu's other switches change
nothing here. The ears have no hat to make way for (Spec/gestures.json,
`plainWardrobes`).

What they are drawn with. The sweater, the socks and the boots are painted
with the palette's swatches and wear its cloth, as the western clothes do
(cloth.py): Cor's own materials are Blender ones, built on tiling pictures
that the avatar's one atlas has no room for, and the boots' picture is not in
Cor's file at all. The shorts keep the picture Cor baked for them, with its
stitching and pockets. It shares a sheet with the hair
(blender/scripts/make_hair_sheets.py), so this wardrobe has no more
materials than any other.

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
# material they had there; None is all), the swatch they are painted (None: Cor's own picture,
# on the hair's sheet) and the tile.
PIECES = {
    "Outfit_Sweater": ("Sweater High", ("Sweater Wool",), "sweater", "outfit.default.top"),
    "Outfit_Skirt": ("Sweater High", ("Sweater Rib Cuff", "Sweater Rib Neck", "Sweater Rib Hem"), "sweater-shade", "outfit.default.top"),
    "Outfit_Shorts": ("Pants", None, None, "always"),
    "Outfit_Boots": ("Boots", ("Cloth",), "boot", "always"),
    "Outfit_Hat": ("Boots", ("Boots Rubber",), "boot-sole", "always"),
    "Outfit_Vest": ("Socks", None, "ear-fur", "always"),
}
SHORTS_UV = "BakeUV"
# How much of each of Cor's garments the low-polygon level keeps: they are modelled once, finely,
# and the phone build has a quarter of the triangles to spend. The socks are a few faces as they are.
KEEP = {"full": {}, "lite": {"Outfit_Sweater": 0.22, "Outfit_Skirt": 0.3, "Outfit_Shorts": 0.22, "Outfit_Boots": 0.2, "Outfit_Hat": 0.3}}
HEELS = "High Heels"
# The skin below the middle of the calf is hidden while boots are worn. These boots are short,
# so the skin above their socks goes with the leg instead: everything this far below the top
# of the socks and up.
SOCK_COVER = 0.02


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
    collection, armature, tiles, palette = ctx["collection"], ctx["armature"], ctx["tiles"], ctx["palette"]
    layout = bunny.sheet(ctx["wardrobe"])
    pieces, _bones = bunny.take(sorted({source for source, _faces, _swatch, _tile in PIECES.values()} | {"Skin"}))
    known = {bone.name for bone in armature.data.bones}

    # The feet as the boots hold them. Cor's skin is this generator's own, numbered differently.
    skin = ctx["skin"]
    theirs = pieces["Skin"]
    mine = common.coords(skin.data)
    match = _settle(mine, common.coords(theirs.mesh), "the skin", ctx["level"] == "full")
    common.set_coords(skin.data, mine + (theirs.keys[HEELS] - common.coords(theirs.mesh))[match])
    skin.data.update()
    socks = pieces["Socks"]
    common.set_coords(socks.mesh, socks.keys[HEELS])

    for name, (source, faces, swatch, tile) in PIECES.items():
        old = collection.objects[name]
        if old.data.shape_keys:
            raise RuntimeError(f"casual: {name} has shape keys, which its stand-in would have to have too")
        old_data = old.data
        bpy.data.objects.remove(old)
        if old_data.users == 0:
            bpy.data.meshes.remove(old_data)

        mesh, weights = _cut(pieces[source], faces)
        if name in KEEP[ctx["level"]]:
            mesh, weights = _thin(mesh, weights, KEEP[ctx["level"]][name])
        mesh.name = name
        stray = sorted(group for group, values in weights.items() if group not in known and np.any(values > 1e-6))
        if stray:
            raise RuntimeError(f"casual: {source} is weighted to bones the model does not have: {stray}")
        # Unity fans a many-sided face from one corner; leave it nothing bigger than a quad.
        bunny._quads(mesh)
        if swatch is None:
            bunny._keep_layer(mesh, SHORTS_UV)
            scale_u, scale_v, left, bottom = layout["layout"]["shorts"]
            common.set_uv(mesh, cass_spec.UV_PALETTE, common.get_uv(mesh, cass_spec.UV_PALETTE) * (scale_u, scale_v) + (left, bottom))
            obj = common.finish_object(mesh, name, collection, armature, bunny.material(ctx), None, tiles, None, [tile] * len(mesh.polygons))
        else:
            bunny._keep_layer(mesh, mesh.uv_layers[0].name)
            obj = common.finish_object(mesh, name, collection, armature, ctx["material"], palette, tiles,
                                       [swatch] * len(mesh.polygons), [tile] * len(mesh.polygons), sharp_angle=50.0)
        common.set_weights(obj, weights)
        if obj.name != name:
            raise RuntimeError(f"casual: the new object came out named {obj.name}, not {name}")
        print(f"casual: {name} is {source}" + (f" ({', '.join(faces)})" if faces else "") + f", {common.triangle_count(mesh)} triangles, on {tile}")
    for piece in pieces.values():
        bpy.data.meshes.remove(piece.mesh)

    # Short boots: the skin above the socks is the leg's, and is not hidden with the feet. The
    # skin is cut along that line first, since a face of the low-polygon leg runs from the ankle to
    # the middle of the calf and is on one side of it or the other only once it is two.
    top = common.coords(collection.objects["Outfit_Vest"].data)[:, 2].max() - SOCK_COVER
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
