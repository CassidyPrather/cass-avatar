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

from . import bunny, common, garments, rig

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
WESTERN_VEST = True
SOCKS = "Outfit_CasualSocks"
# The western vest ends just under the waist, since a skirt flares out from there. Cor's sweater goes on
# down over the shorts, and a vest that short rode up the back of it. This one hangs to the sweater's
# ribbing, which shows below the fringe (`_refit` then lays it on the sweater).
VEST_DROP = 0.185
VEST_RINGS = 7
VEST_SETTLE = 0.022      # how far round each point the move from one sweater to the other is evened out
VEST_ROUND = 0.016       # how far round each point below the arms its furthest point counts
VEST_CLEAR = 0.005       # how much room there is at least between the two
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
    holder.modifiers.remove(modifier)
    holder.data = thinned
    bpy.data.meshes.remove(mesh)
    kept = {name: share for name, share in common.weights_of(holder).items() if name != "Spare"}
    holder.vertex_groups.clear()
    bpy.data.objects.remove(holder)
    return thinned, kept


def build_vest(ctx):
    """The western vest at the length that goes with Cor's sweater, with no skirt for its fringe to lie over."""
    skirt = ctx.pop("skirt")
    obj = garments.build_vest(ctx, garments.vest_cut(drop=VEST_DROP, rings=VEST_RINGS))
    ctx["skirt"] = skirt
    return obj


def _refit(vest, was, hem, armpit, sweater):
    """Moves the vest from the western sweater it was cut on (`was`, a BVH) to Cor's, which is fuller, most of all at the back.

    `hem` is how low the western sweater reached, and `armpit` where the sleeves begin.

    Each point of the vest keeps the height it had over the one over the
    other. The move is evened out over the vest so that it keeps its own
    shape rather than taking on the sweater's folds, and what lies on the
    vest (the stitching, the badge, the fringe, the neckerchief) goes where
    the vest under it goes. The vest is then weighted like the new sweater.
    """
    mesh = vest.data
    start = common.coords(mesh)
    edges = np.array([tuple(edge.vertices) for edge in mesh.edges])
    part = np.arange(len(start))
    while True:
        low = np.minimum(part[edges[:, 0]], part[edges[:, 1]])
        after = part.copy()
        np.minimum.at(after, edges[:, 0], low)
        np.minimum.at(after, edges[:, 1], low)
        if (after == part).all():
            break
        part = after
    height = {name: np.ptp(start[part == name, 2]) for name in np.unique(part)}
    shell = part == max(height, key=height.get)
    mine = np.flatnonzero(shell)

    def over(tree, points):
        found = [tree.find_nearest(point) for point in points]
        normals = np.array([tuple(normal) for _at, normal, _face, _far in found])
        away = points - np.array([tuple(at) for at, _normal, _face, _far in found])
        return (away * normals).sum(axis=1), normals

    new = common.bvh_of(sweater)
    cut = start[mine]
    had, facing = over(was, cut)
    # Below the western sweater's hem there was nothing for it to lie on; nor is a height taken from far off.
    wanted = np.where((np.abs(had) < 0.02) & (cut[:, 2] > hem), had, garments.VEST_EASE)
    # The move is one smooth field through space, not a matter of each vertex: the turned-in edges
    # have two rows of them a few millimetres apart, which frayed when each went its own way.
    weight = np.zeros(len(start))
    for polygon in mesh.polygons:
        weight[list(polygon.vertices)] += polygon.area / len(polygon.vertices)
    apart = ((cut[:, None] - cut[None]) ** 2).sum(axis=2)
    close = np.exp(-apart / (2.0 * VEST_SETTLE ** 2))
    share = close * (weight[mine] + 1e-9)
    share /= share.sum(axis=1)[:, None]
    tucked = (had < 0.0) & (cut[:, 2] > hem)

    # About the shoulders: out from the old sweater's surface.
    out = share @ facing
    out /= np.linalg.norm(out, axis=1)[:, None]

    def short(far, least):
        """How much further out each point has to go to be `least` over the new sweater."""
        has, faces = over(new, cut + out * far[:, None])
        return np.clip((least - has) / np.maximum((faces * out).sum(axis=1), 0.5), -0.02, 0.02)

    far = np.zeros(len(cut))
    for _ in range(8):
        far = share @ (far + short(far, wanted))
    # Evened out, it is a little inside where the sweater bulges. There it is lifted clear, and what is round the bulge with it.
    for _ in range(6):
        far = share @ (far + (np.maximum(0.0, short(far, np.minimum(wanted, VEST_CLEAR))) * close).max(axis=1))
    far[tucked] += short(far, had)[tucked]

    # Below the arms the body is a tube, and the old sweater ended long before this one does: level and
    # straight out from the middle, to the furthest the new sweater comes round about there. Its seams
    # lap over each other, so which surface of it is nearest says little.
    middle = 0.5 * (cut[:, 1].min() + cut[:, 1].max())

    def polar(points):
        return np.arctan2(points[:, 0], middle - points[:, 1]), np.hypot(points[:, 0], points[:, 1] - middle)

    cloth = common.coords(sweater.data)
    cloth = np.concatenate([cloth] + [np.array([cloth[list(polygon.vertices)].mean(axis=0) for polygon in sweater.data.polygons])])
    cloth = cloth[(np.abs(cloth[:, 0]) < 0.2) & (cloth[:, 2] < armpit - 0.06)]
    cloth_bearing, cloth_reach = polar(cloth)

    def short_of(points):
        """How much further out the sweater comes, round about each point, than the point is."""
        bearing, reach = polar(points)
        round_about = np.abs(np.angle(np.exp(1j * (bearing[:, None] - cloth_bearing[None])))) * reach[:, None] < VEST_ROUND
        near = round_about & (np.abs(points[:, 2, None] - cloth[None, :, 2]) < VEST_ROUND)
        furthest = np.where(near, cloth_reach[None], 0.0).max(axis=1)
        return np.where(furthest > 0.0, furthest - reach, -1.0)

    needed = short_of(cut)
    needed = np.where(needed > -1.0, needed + VEST_CLEAR, 0.0)
    level = share @ needed
    for _ in range(3):
        level += (np.maximum(0.0, needed - 0.001 - level) * close ** 2).max(axis=1)
    level[tucked] -= 2.0 * VEST_CLEAR
    bearing, _reach = polar(cut)
    straight = np.column_stack((np.sin(bearing), -np.cos(bearing), np.zeros(len(cut))))

    above = common.smoothstep(armpit - 0.13, armpit - 0.07, cut[:, 2])[:, None]
    move = out * far[:, None] * above + straight * level[:, None] * (1.0 - above)

    tree = KDTree(len(cut))
    for index, point in enumerate(cut):
        tree.insert(point, index)
    tree.balance()
    end = start.copy()
    end[mine] = cut + move
    for index in np.flatnonzero(~shell):
        near = tree.find_n(start[index], 6)
        share = np.array([1.0 / (distance + 0.002) for _at, _index, distance in near])
        end[index] += (move[[at for _at, at, _distance in near]] * share[:, None]).sum(axis=0) / share.sum()
    # The fringe hangs free below the hem, where the sweater's ribbing comes out again.
    fringe = np.flatnonzero(~shell & (start[:, 2] < cut[:, 2].min() + 0.002))
    bearing, _reach = polar(end[fringe])
    out = np.maximum(0.0, short_of(end[fringe]) + 0.6 * VEST_CLEAR)
    end[fringe] += np.column_stack((np.sin(bearing), -np.cos(bearing), np.zeros(len(fringe)))) * out[:, None]
    common.set_coords(mesh, end)
    mesh.update()
    common.set_weights(vest, common.SkinSource(sweater).sample(end))
    print(f"casual: the vest, from {end[:, 2].min():.3f} m up, moved onto Cor's sweater by up to {np.linalg.norm(move, axis=1).max() * 1000:.0f} mm")


def dress(ctx):
    """Puts Cor's garments in place of the western ones on the model built so far."""
    collection, armature, tiles = ctx["collection"], ctx["armature"], ctx["tiles"]
    was, hem = common.bvh_of(ctx["sweater"]), common.coords(ctx["sweater"].data)[:, 2].min() + 0.005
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

    if WESTERN_VEST:
        # On the wool and the ribbing both: they are one sweater, and two objects.
        both = []
        for name in ("Outfit_Sweater", "Outfit_Skirt"):
            both.append(collection.objects[name].copy())
            both[-1].data = both[-1].data.copy()
            collection.objects.link(both[-1])
        whole = both[0]
        common.join(whole, both[1])
        _refit(collection.objects["Outfit_Vest"], was, hem, rig.head_of(armature, "UpperArm.L")[2] - 0.065, whole)
        data = whole.data
        bpy.data.objects.remove(whole)
        bpy.data.meshes.remove(data)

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
