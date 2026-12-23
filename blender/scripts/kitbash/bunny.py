"""Cor's hair, ears and tail: what every wardrobe wears on the head and behind.

Cor modelled a hairstyle (locks swept from curves, over a cap of scalp),
rabbit ears and a tail by hand, and painted them on one 4096 picture
(`art/hair/`). They are kept in `blender/cass-rigged-clothes.blend`, on a copy
of this generator's own skeleton, and this module takes them from there into
the model as `Hair`, `Ears` and `Tail`.

The hair is the one Cor retopologised (`HAIR`, `_retopo_hair`): one mesh, a
shell over the head with the locks that leave it, on a picture of its own
(`art/hair/retopo/`), kept in `blender/cass-retopo-hair-shorts.blend`. It
hangs from the six chains described below, as far as Cor had each vertex
swing. The fringe over the forehead is part of it, the faces with a
material of their own (`RETOPO_BANGS`), and is held by the head. What follows about locks, the parting and the crown is the hair
before it, which `HAIR = "locks"` still builds.

The first hair. Cor's locks are tubes of four-sided rings. Three of them lay
across the top of the head from one temple to the other, like bands, and
nothing parted them. Here the two that cross the top are each made two
halves that sag to the scalp over the middle and overlap there, one tucked
under the other, so that a parting runs from the front lock to the crown
with no scalp showing in it (`_locks`). The point at the crown that the
back and side locks all start from stays where Cor put it.

The locks hang from six chains of three bones under `HairRoot` (`CHAINS`):
at the front, the side and the back of each side of the head. A lock (and
each half of a parted one is a lock) belongs to the chain it hangs nearest, and each of
its rings to the bone it hangs beside: a ring is only ever given to a bone
whose joint is above it. (Cor's file has fourteen chains, which is more
PhysBone transforms than VRChat allows an avatar ranked Good. It also hung
both halves of the lock that frames the face from one chain on the right,
so the left half swung about a joint on the other side of the head.)

Cor's hair is the only hairstyle, on the tile `hair.locks`. Akane's short
hair, which one switch used to exchange for it, was retired on 2026-12-20.

The ears are Cor's later pair (`EARS`, `_new_ears`): `CassEars` from
`blender/cass-retopo-hair-shorts.blend`, one ear with tufts of fluff at its
foot, mirrored here for the other, on a picture of its own (`art/ears/`).
They are on the model's three bones a side, rooted where the first pair's
were, so the gestures and the hat's seat are as they were. `EARS = "first"` still builds the first pair, which keep Cor's shape,
bones and weights, moved the 6 mm it takes to stand them evenly about the
middle of the head, with the foot made as wide as the ear's widest all the
way down into the hair, and the tufts Cor hung from the head in their hollows
taking the weights of the ear around them (`_tufts_on_ears`). The hat has no holes for either: while it is worn Unity moves
each ear's first bone to where the crown meets the brim (hat.py, `ear_seat`;
Spec/gestures.json, `movesWhile`) and turns up the shape key `EAR_SHAPE`,
which pinches the foot to a neck where it comes through and gathers what is
below the root into that point.

The tail is Cor's as it is, on Cor's two bones.

All three are drawn with a material of their own (`sheet`), which Unity
makes from the picture (CassMaterials) and gives the renderer with the mesh
(CassBuildPlugin.UseModel). The same meshes serve both levels, but for the
ears, of which the low-polygon level keeps two fifths of the triangles
(`NEW_EARS_KEEP`), and the fringe, of which it keeps 36 in 100 (`BANGS_KEEP`), the most at the tips.
"""

import json
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import cass_spec

from . import common, hair, hat, rig
from .common import smoothstep

SOURCE = cass_spec.REPO / "blender" / "cass-rigged-clothes.blend"
# Cor's later file: the hair again, retopologised as one mesh with a picture of its own
# (art/hair/retopo/), and the new shorts (casual.py). Saved from Blender 5.2.
RETOPO_SOURCE = cass_spec.REPO / "blender" / "cass-retopo-hair-shorts.blend"
RETOPO_HAIR = "Hair Retopo"
RETOPO_PICTURE = "hair-retopo"
# The fringe Cor added to it: three strands over the forehead, on the hair's picture. They are
# the faces of the hair that have this material of Cor's.
RETOPO_BANGS = "Hair Retopo Bangs"
# How much of the fringe's triangles each level keeps.
BANGS_KEEP = {"full": 1.0, "lite": 0.36}
# Which of Cor's hair the model wears: "retopo", or "locks" for the swept locks and their cap.
HAIR = "retopo"
# Cor's later ears, in the same file, with tufts at the foot and a picture of their own (art/ears/).
NEW_EARS = "CassEars"
EARS_PICTURE = "ears"
# Which of Cor's ears the model wears: "new", or "first" for the pair that came with the first hair.
EARS = "new"
# How far along Cor's second ear bone the model's second begins (see `_new_ears`).
EAR_SECOND_FROM = 0.5
# How much of the new ears' triangles each level keeps. Two thirds of them are the tufts'.
NEW_EARS_KEEP = {"full": 1.0, "lite": 0.4}
# How much bigger than Cor made them the new ears are drawn, about the root they turn on (the
# one the first ears had, under the hair): Cor's pair read small on the head (2026-12-18).
# The bones grow with them, so the gestures bend the same ear.
NEW_EARS_SCALE = 1.2
# How far up the ear from the root the first ears had (metres, along the ear's first bone) the new
# ears turn. Turned there, the 5 cm of ear below it, between the skull and the hair's surface, swung
# out through the hair (2026-12-18); the ear now turns where it comes out of the hair, and what is
# below that is the head's and holds still.
EAR_PIVOT_UP = 0.04
# From where to where up the ear, from that same root (metres), the head lets go of it. It is the
# head's at the very bottom and all its own bones' by the end, so a pose leaves the bottom where it
# is and the lean grows up the lower ear. Cor's weights gave the head only what is far below the
# root, and the bottom slid up to 18 mm with the poses; let go over 2 cm, it stayed but bent at a
# corner (2026-12-22).
EAR_LET_GO = (-0.03, 0.075)
# What blender/scripts/make_hair_sheets.py lays out: per material, where on its picture the hair's
# own painting is (and the flat colours Akane's short hair was drawn in, until it was retired).
SHEETS = cass_spec.PACKAGE / "Textures" / "cass-hair-sheets.json"
LOCKS_TILE = "hair.locks"
CAP_SWATCH = "hair-inner"

# Where the Head and Hips joints are in Cor's file. The pieces are placed by them, so they stay
# on the head and the hips if the figure's proportions change.
SOURCE_JOINTS = {"Head": np.array((0.0, -0.0145, 1.5269)), "Hips": np.array((0.0, -0.053, 1.0162))}
# Cor's ears stand this far to the right of the middle of the head.
EAR_OFFSET = 0.00565

# The hair's chains on the left side, in Cor's file's own coordinates: the joints of the three
# bones and the tip of the last. The right side mirrors them.
CHAINS = {
    "Front": ((0.112, -0.050, 1.600), (0.120, -0.070, 1.500), (0.128, -0.092, 1.410), (0.135, -0.105, 1.310)),
    "Side": ((0.122, 0.010, 1.640), (0.135, 0.030, 1.560), (0.145, 0.045, 1.480), (0.150, 0.055, 1.385)),
    "Back": ((0.055, 0.085, 1.640), (0.058, 0.098, 1.555), (0.058, 0.106, 1.470), (0.055, 0.110, 1.345)),
}
# How far below a chain's first joint a lock is all the chain's, and half the length of the
# blend between one bone and the next.
SWING_FROM = 0.05
JOINT_BLEND = 0.03

# The parting. A lock that crosses the middle of the head above PART_ABOVE (from the head joint)
# is parted into two halves that overlap over the middle (`_part_and_overlap`). PART_CUTS new rings
# are put between each pair of the lock's own there, so the dip is a curve. The front lock, whose
# two halves curve down either side of the face from the middle of the hairline, crosses lower and
# is left as Cor drew it: it starts where the parting starts.
PART_ABOVE = 0.19
PART_WIDTH = 0.040
PART_CUTS = 2
# How far a half goes on past the middle, how far either side of the middle the lock sags to the
# scalp, how far above the scalp its underside comes to rest there, how far before the middle the
# half that lies underneath starts to tuck under, and how much of its thickness a half keeps at its end.
PART_OVER = 0.025
PART_REACH = 0.045
PART_REST = 0.006
PART_LEAD = 0.008
PART_FLAT = 0.4
# Whoever looks down at the head from anywhere above (SCALP_VIEWS: heights above the horizon, in
# degrees, each from every SCALP_TURN degrees round) sees the scalp through the locks over no more
# than SCALP_SHOWS_MOST square centimetres in all (`_scalp_showing`). Cor's locks as drawn show
# 13.6, the overlapping parting 11.3, and the trench that the second parting cut 296.
SCALP_VIEWS = (90, 70, 55, 40, 25)
SCALP_TURN = 30
SCALP_SHOWS_MOST = 16.0

# The ears. Below the height where the ear is widest it keeps that width, down into the hair;
# no part of it is widened by more than EAR_WIDEN_MOST.
EAR_SHAPE = "EarsUnderHat"
EAR_FRONT = np.array((0.30, -0.95, 0.0))
EAR_WIDEN_MOST = 1.8
EAR_BAND = 0.02        # the heights the ear's width is measured over
# The pinch of the ears' shape key for the hat: how much of its width and of its depth the ear
# keeps at the root, and how far along the ear (as a fraction) it is before it has all of both.
EAR_PINCH = (0.24, 0.50, 0.24)
HAT_TILE = "outfit.default.hat"


def sheet(wardrobe):
    """The material a wardrobe draws the hair, ears and tail with, and how its picture is laid out."""
    name = cass_spec.hair_material(wardrobe)
    if not SHEETS.is_file():
        raise RuntimeError(f"{SHEETS} is missing; run blender/scripts/make_hair_sheets.py")
    layout = json.loads(SHEETS.read_text(encoding="utf-8"))[name]
    picture = cass_spec.PACKAGE / "Textures" / f"{name}.png"
    if not picture.is_file():
        raise RuntimeError(f"{picture} is missing; run blender/scripts/make_hair_sheets.py")
    return {"name": name, "picture": picture, "hair": layout["hair"], "swatches": {key: tuple(uv) for key, uv in layout["swatches"].items()},
            "layout": layout}


def material(ctx):
    """The hair's material, made once for a build."""
    if "hair_material" not in ctx:
        layout = sheet(ctx["wardrobe"])
        made = bpy.data.materials.new(layout["name"])
        if made.node_tree is None:
            made.use_nodes = True
        # For pictures in Blender only; Unity draws it with a material of its own by this name.
        tree = made.node_tree
        shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
        picture = tree.nodes.new("ShaderNodeTexImage")
        picture.image = bpy.data.images.load(str(layout["picture"]), check_existing=True)
        tree.links.new(picture.outputs["Color"], shader.inputs["Base Color"])
        shader.inputs["Roughness"].default_value = 1.0
        tree.nodes.active = picture
        ctx["hair_material"], ctx["hair_sheet"] = made, layout
    return ctx["hair_material"]


def fringe_material(ctx):
    """The fringe's: the hair's sheet, seen through as far as the sheet's mask says. Unity has a transparent one by this name."""
    if "fringe_material" not in ctx:
        made = material(ctx).copy()
        made.name = cass_spec.fringe_material(ctx["wardrobe"])
        tree = made.node_tree
        shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
        fade = tree.nodes.new("ShaderNodeTexImage")
        fade.image = bpy.data.images.load(str(cass_spec.PACKAGE / "Textures" / f"{made.name}.png"), check_existing=True)
        fade.image.colorspace_settings.name = "Non-Color"
        tree.links.new(fade.outputs["Color"], shader.inputs["Alpha"])
        ctx["fringe_material"] = made
    return ctx["fringe_material"]


class _Piece:
    """One of Cor's meshes in the model's own space, with the weights Cor gave it.

    `face_materials` is the name of the material each face had in Cor's file, and
    `keys` the positions of each of its shape keys but the first.
    """

    def __init__(self, mesh, weights, face_materials, keys):
        self.mesh, self.weights, self.face_materials, self.keys = mesh, weights, face_materials, keys


# The kinds of data an object of Cor's file brings with it besides itself, in the order they are let go.
_BROUGHT_ALONG = ("materials", "node_groups", "textures", "images", "actions")


def take(names, source_file=SOURCE):
    """Cor's objects as (pieces by name, bones): meshes in the space of Cor's skeleton, and its bones' (head, tail).

    `source_file` is the file of Cor's they are in.

    An object brings what it hangs from (Cor's armature) and what it is drawn with. Everything
    brought in is put in the scene long enough for Blender to work out where it stands, then
    taken out again.
    """
    before = set(bpy.data.objects)
    had = {kind: set(getattr(bpy.data, kind)) for kind in _BROUGHT_ALONG}
    with bpy.data.libraries.load(str(source_file), link=False) as (source, target):
        missing = [name for name in names if name not in source.objects]
        if missing:
            raise RuntimeError(f"{source_file} has no object(s) {missing}")
        target.objects = list(names)
    found = dict(zip(names, target.objects))
    brought = set(bpy.data.objects) - before
    holding = bpy.data.collections.new("bunny-source")
    bpy.context.scene.collection.children.link(holding)
    for obj in brought:
        holding.objects.link(obj)
    bpy.context.view_layer.update()
    pieces, bones = {}, {}
    for name, obj in found.items():
        skeleton = obj.parent
        if skeleton is None or skeleton.type != "ARMATURE":
            raise RuntimeError(f"{source_file}: {name} does not hang from a skeleton")
        place = skeleton.matrix_world.inverted() @ obj.matrix_world
        # A mesh of its own with none of the shape keys: a copy would bring its keys along, and
        # they cannot be taken off it again without leaving Blender a key that belongs to nothing.
        mesh = bpy.data.meshes.new(name)
        work = bmesh.new()
        work.from_mesh(obj.data)
        work.to_mesh(mesh)
        work.free()
        # Cor's paint layers (colour, occlusion, polypaint) stay behind: they would be exported as
        # vertex colours, and the mobile shaders multiply those into the picture.
        while mesh.color_attributes:
            mesh.color_attributes.remove(mesh.color_attributes[0])
        keys = {}
        if obj.data.shape_keys:
            blocks = obj.data.shape_keys.key_blocks
            for block in list(blocks)[1:]:
                keys[block.name] = np.array([place @ point.co for point in block.data])
            # The mesh rests as its first key has it, whatever the keys were set to when the file was saved.
            common.set_coords(mesh, np.array([point.co[:] for point in blocks[0].data]))
        mesh.transform(place)
        if place.determinant() < 0.0:
            # A mirrored object is drawn inside out once its place is the mesh's own.
            mesh.flip_normals()
        slots = [slot.name if slot is not None else None for slot in obj.data.materials]
        face_materials = [slots[polygon.material_index] if slots else None for polygon in mesh.polygons]
        mesh.materials.clear()
        pieces[name] = _Piece(mesh, common.weights_of(obj), face_materials, keys)
        for bone in skeleton.data.bones:
            bones[bone.name] = (np.array(bone.head_local), np.array(bone.tail_local))
    for obj in brought:
        data = obj.data
        bpy.data.objects.remove(obj)
        if data is not None and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Armature):
                bpy.data.armatures.remove(data)
    bpy.data.collections.remove(holding)
    # What the objects were drawn with came too: Cor's materials and the pictures packed into
    # Cor's file, tens of megabytes that a saved model would carry and never use. The materials
    # go, then whatever nothing uses once they are gone.
    for kind in _BROUGHT_ALONG:
        blocks = getattr(bpy.data, kind)
        for block in [block for block in blocks if block not in had[kind]]:
            if kind == "materials" or block.users == 0:
                blocks.remove(block)
    return pieces, bones


def _keep_layer(mesh, layer):
    """Leaves the mesh the one UV layer, under the contract's name for the layer that says what a face looks like."""
    for name in [entry.name for entry in mesh.uv_layers if entry.name != layer]:
        mesh.uv_layers.remove(mesh.uv_layers[name])
    mesh.uv_layers[0].name = cass_spec.UV_PALETTE


def _on_sheet(mesh, rect):
    """Moves a mesh's UVs from the whole of Cor's picture to the part of the sheet it is on."""
    scale_u, scale_v, left, bottom = rect
    uv = common.get_uv(mesh, cass_spec.UV_PALETTE)
    common.set_uv(mesh, cass_spec.UV_PALETTE, uv * (scale_u, scale_v) + (left, bottom))


def _finish(ctx, mesh, name, tile, weights, smooth=True, drawn=None):
    """A piece as an object of the model: tiles, the hair's material, the skeleton and its weights."""
    common.ensure_uv_layers(mesh)
    obj = common.finish_object(mesh, name, ctx["collection"], ctx["armature"], drawn or material(ctx), None, ctx["tiles"], None,
                               [tile] * len(mesh.polygons), smooth=smooth)
    common.set_weights(obj, weights)
    return obj


def _quads(mesh):
    """Unity fans a many-sided face from one corner; leave it nothing bigger than a quad."""
    work = bmesh.new()
    work.from_mesh(mesh)
    many = [face for face in work.faces if len(face.verts) > 4]
    if many:
        bmesh.ops.triangulate(work, faces=many)
        work.to_mesh(mesh)
    work.free()


# --- the hair ----------------------------------------------------------------


def chains(shift):
    """The chains' joints by name ("Front.L"), in the model's space."""
    out = {}
    for stem, joints in CHAINS.items():
        for side, sign in (("L", 1.0), ("R", -1.0)):
            out[f"{stem}.{side}"] = np.array(joints) * (sign, 1.0, 1.0) + shift
    return out


def bone_table(armature, shift):
    """The hair bones as rig.add_bones rows: HairRoot under Head, then the chains."""
    centre = hair.skull_centre(armature)
    rows = [("HairRoot", centre, centre + (0.0, 0.0, 0.05), "Head", (0.0, -1.0, 0.0))]
    for name, joints in chains(shift).items():
        stem, side = name.split(".")
        # Each bone's Z axis points out from the head, so a limit can be leant that way.
        out = joints[0] - centre
        out[2] = 0.0
        out = out / np.linalg.norm(out)
        for number in range(1, len(joints)):
            parent = "HairRoot" if number == 1 else f"Hair{stem}{number - 1}.{side}"
            rows.append((f"Hair{stem}{number}.{side}", joints[number - 1], joints[number], parent, tuple(out)))
    return rows


def _along(points, joints):
    """How far along a chain each point hangs: the length down the chain of the nearest place on it, and how far off it is."""
    points = np.asarray(points, dtype=np.float64)
    best = np.full(len(points), np.inf)
    along = np.zeros(len(points))
    start = 0.0
    for a, b in zip(joints[:-1], joints[1:]):
        length = np.linalg.norm(b - a)
        share = np.clip((points - a) @ (b - a) / (length * length), 0.0, 1.0)
        distance = np.linalg.norm(points - (a + np.outer(share, b - a)), axis=1)
        nearer = distance < best
        best[nearer] = distance[nearer]
        along[nearer] = start + share[nearer] * length
        start += length
    return along, best


def _chain_weights(along, joints):
    """The head's share and each bone's, for points that hang `along` a chain."""
    lengths = np.cumsum([np.linalg.norm(b - a) for a, b in zip(joints[:-1], joints[1:])])
    swing = smoothstep(0.0, SWING_FROM, along)
    shares = [np.asarray(swing, dtype=np.float64)]
    for joint in lengths[:-1]:
        # Each bone takes over from the one above it across a short blend round its joint.
        take_over = smoothstep(joint - JOINT_BLEND, joint + JOINT_BLEND, along)
        shares.append(shares[-1] * take_over)
        shares[-2] = shares[-2] * (1.0 - take_over)
    return 1.0 - swing, shares


def _islands(work):
    """The mesh's loose parts, each a sorted list of vertex indices, in the order of their first vertex."""
    seen, parts = set(), []
    for vertex in work.verts:
        if vertex.index in seen:
            continue
        seen.add(vertex.index)
        stack, part = [vertex], []
        while stack:
            current = stack.pop()
            part.append(current.index)
            for edge in current.link_edges:
                other = edge.other_vert(current)
                if other.index not in seen:
                    seen.add(other.index)
                    stack.append(other)
        parts.append(sorted(part))
    return parts


def _locks(mesh, shift, skull, scalp):
    """Cor's locks, parted, as (mesh, per-vertex lock number, per-vertex centre of the ring it is on).

    A lock is a loose part of the mesh, made of rings of four vertices that
    were numbered in order as it was swept. Each vertex is given the middle of
    its ring. The mesh is moved by `shift` first; `skull` is the middle of the
    head, and `scalp` the cap of scalp under the locks (a BVH tree, where it is
    after the move), which the parting sags to.
    """
    work = bmesh.new()
    work.from_mesh(mesh)
    work.verts.ensure_lookup_table()
    for vertex in work.verts:
        vertex.co += Vector(shift)
    lock_of = work.verts.layers.float.new("lock")
    cx, cy, cz = (work.verts.layers.float.new(name) for name in ("ring-x", "ring-y", "ring-z"))
    radius = work.verts.layers.float.new("ring-radius")
    head = SOURCE_JOINTS["Head"] + shift
    parted = []
    for number, part in enumerate(_islands(work)):
        if len(part) % 4:
            raise RuntimeError(f"hair: lock {number} has {len(part)} vertices, which is not whole rings of four")
        rings = [part[start:start + 4] for start in range(0, len(part), 4)]
        centres = []
        for ring in rings:
            inside = set(ring)
            sides = sum(1 for index in ring for edge in work.verts[index].link_edges if edge.other_vert(work.verts[index]).index in inside)
            if sides != 8:
                raise RuntimeError(f"hair: lock {number} is not made of rings of four vertices in order")
            centre = np.mean([work.verts[index].co for index in ring], axis=0)
            reach = max(np.linalg.norm(np.array(work.verts[index].co) - centre) for index in ring)
            centres.append(centre)
            for index in ring:
                vertex = work.verts[index]
                vertex[lock_of] = float(number)
                vertex[cx], vertex[cy], vertex[cz] = centre
                vertex[radius] = reach
        centres = np.array(centres)
        across = centres[:, 0]
        high = centres[np.abs(across) < PART_WIDTH]
        if across.min() < -0.06 and across.max() > 0.06 and len(high) and high[:, 2].min() > head[2] + PART_ABOVE:
            parted.append((number, rings, centres))

    # More rings where a parted lock crosses the middle: the edges that run along it there are cut.
    cut = []
    for number, rings, centres in parted:
        near = {index for ring, centre in zip(rings, centres) if abs(centre[0]) < PART_WIDTH + 0.035 for index in ring}
        ring_of = {index: place for place, ring in enumerate(rings) for index in ring}
        for index in near:
            for edge in work.verts[index].link_edges:
                other = edge.other_vert(work.verts[index]).index
                if other in near and ring_of[other] != ring_of[index] and edge not in cut:
                    cut.append(edge)
    if cut:
        bmesh.ops.subdivide_edges(work, edges=cut, cuts=PART_CUTS, use_grid_fill=False)
    work.verts.ensure_lookup_table()

    # The parting itself. A new vertex has, like everything it carries, the middle of its ring
    # as a mix of the rings it lies between.
    numbers = {number for number, _rings, _centres in parted}
    halves = _part_and_overlap(work, numbers, lock_of, (cx, cy, cz), radius, skull, scalp)

    made = bpy.data.meshes.new("HairLocks")
    work.to_mesh(made)
    work.verts.ensure_lookup_table()
    locks = np.array([int(round(vertex[lock_of])) for vertex in work.verts])
    centres = np.array([(vertex[cx], vertex[cy], vertex[cz]) for vertex in work.verts])
    work.free()
    print(f"hair: {len(set(locks))} locks, {len(halves)} of them the halves of locks parted down the middle of the head")
    return made, locks, centres


def _part_and_overlap(work, numbers, lock_of, centre_layers, radius, skull, scalp):
    """Parts each lock that crosses the middle of the head into two halves that overlap there.

    Each lock is made two: one keeps what lies left of PART_OVER past the
    middle, the other what lies right of it, and each is a lock of its own
    (the new one numbered after the last), hung on its own side's chains.
    Within PART_REACH of the middle both halves sag together until the
    underside of the lock rests PART_REST above the scalp: the parting is a
    dip, not a trench, and the lock keeps its whole width and thickness, so
    it still lies against the locks in front of and behind it. Past the middle
    each half tucks under the other and its end goes into the scalp. Which half
    lies on top changes from one lock to the next, the way hair falls either
    side of a parting. Returns the new locks' numbers.
    (Cut ends let down into the scalp, the second parting, opened a trench as
    wide as the dive; pinching each lock where it crossed, the first, drew it in
    on every side, and both showed the scalp between the locks.)
    """
    cx, cy, cz = centre_layers
    centre_of = lambda vertex: np.array((vertex[cx], vertex[cy], vertex[cz]))
    last = max(int(round(vertex[lock_of])) for vertex in work.verts)
    halves = []
    for place, number in enumerate(sorted(numbers)):
        verts = [vertex for vertex in work.verts if int(round(vertex[lock_of])) == number]
        faces = {face for vertex in verts for face in vertex.link_faces}
        edges = {edge for vertex in verts for edge in vertex.link_edges}
        copy = bmesh.ops.duplicate(work, geom=verts + list(edges) + list(faces))
        last += 1
        for vertex in (item for item in copy["geom"] if isinstance(item, bmesh.types.BMVert)):
            vertex[lock_of] = float(last)
        # (lock, its side, whether it lies on top at the middle)
        on_top = place % 2 == 0
        halves += [(number, 1.0, on_top), (last, -1.0, not on_top)]
    side_of = {number: (sign, top) for number, sign, top in halves}
    gone = [vertex for vertex in work.verts if int(round(vertex[lock_of])) in side_of
            and -side_of[int(round(vertex[lock_of]))][0] * vertex[cx] > PART_OVER]
    bmesh.ops.delete(work, geom=gone, context="VERTS")
    ends = [edge for edge in work.edges if edge.is_boundary and int(round(edge.verts[0][lock_of])) in side_of]
    bmesh.ops.holes_fill(work, edges=ends, sides=4)
    work.verts.ensure_lookup_table()

    # How far the underside of each ring stands off the scalp, ring by ring.
    def up_at(centre):
        up = centre - skull
        return up / np.linalg.norm(up)
    clearance = {}
    for vertex in work.verts:
        number = int(round(vertex[lock_of]))
        if number not in side_of:
            continue
        centre = centre_of(vertex)
        key = (number, tuple(np.round(centre, 5)))
        place, _normal, _index, _distance = scalp.find_nearest(Vector(centre))
        height = float((np.array(vertex.co) - np.array(place)) @ up_at(centre))
        clearance[key] = min(clearance.get(key, np.inf), height)
    for vertex in work.verts:
        number = int(round(vertex[lock_of]))
        if number not in side_of:
            continue
        sign, top = side_of[number]
        centre = centre_of(vertex)
        up = up_at(centre)
        sag = max(clearance[(number, tuple(np.round(centre, 5)))] - PART_REST, 0.0) * (1.0 - smoothstep(0.0, PART_REACH, abs(centre[0])))
        # How far this half has come past the middle; below zero on its own side.
        past = -sign * centre[0]
        offset = np.array(vertex.co) - centre
        across = offset @ up
        thick = abs(across)
        tuck = float(smoothstep(0.0 if top else -PART_LEAD, PART_OVER, past))
        flat = 1.0 - (1.0 - PART_FLAT) * tuck
        drop = sag + tuck * (vertex[radius] + PART_REST)
        lowered = centre - up * drop
        vertex.co = Vector(lowered + offset - up * across * (1.0 - flat))
        vertex[cx], vertex[cy], vertex[cz] = lowered
    print(f"hair: {len(numbers)} locks parted into halves that overlap {PART_OVER * 1000:.0f} mm past the middle")
    return {number for number, _sign, _top in halves}


def _scalp_showing(locks_mesh, scalp, skull):
    """How much of the scalp shows through the locks from above: (cm² in all, (the view it shows most from, its cm²)).

    From each of the SCALP_VIEWS, parallel lines 2 mm apart are sent down at
    the head over the whole of the top of it; a line that meets the scalp
    above the middle of the skull before any lock is 4 mm² of scalp showing.
    """
    locks_mesh.calc_loop_triangles()
    locks = BVHTree.FromPolygons([tuple(point) for point in common.coords(locks_mesh)],
                                 [tuple(triangle.vertices) for triangle in locks_mesh.loop_triangles])
    skull = Vector(skull)
    step = 0.002
    grid = np.arange(-0.13, 0.13 + step / 2, step)
    total, worst = 0.0, ("", 0.0)
    for height in SCALP_VIEWS:
        for turn in range(0, 360, SCALP_TURN if height < 90 else 360):
            up, round_ = math.radians(height), math.radians(turn)
            # Towards the one looking; a turn of 0 is from in front.
            towards = Vector((math.cos(up) * math.sin(round_), -math.cos(up) * math.cos(round_), math.sin(up)))
            across = towards.orthogonal().normalized()
            along = towards.cross(across).normalized()
            seen = 0
            for s in grid:
                for t in grid:
                    start = skull + across * s + along * t + towards
                    on_scalp = scalp.ray_cast(start, -towards, 3.0)
                    if on_scalp[0] is None or on_scalp[0].z < skull.z:
                        continue
                    on_lock = locks.ray_cast(start, -towards, 3.0)
                    if on_lock[0] is None or on_lock[3] > on_scalp[3]:
                        seen += 1
            area = seen * step * step * 1e4
            total += area
            if area > worst[1]:
                worst = (f"{height}° up, {turn}° round from the front", area)
    return total, worst


def _lock_weights(locks, centres, shift):
    """Weights for Cor's locks: each lock on the chain it hangs nearest.

    A lock is all on one side's chains, the side most of it hangs on, although
    it may cross the middle on its way down (the back locks, and the halves of
    a parted lock where they overlap).
    """
    count = len(locks)
    table = {"Head": np.ones(count)}
    every = chains(shift)
    for name, joints in every.items():
        stem, side = name.split(".")
        for number in range(1, len(joints)):
            table[f"Hair{stem}{number}.{side}"] = np.zeros(count)
    hung = {}
    for lock in sorted(set(locks)):
        whole = np.flatnonzero(locks == lock)
        leans = 1.0 if centres[whole, 0].mean() >= 0.0 else -1.0
        for side, sign in (("L", 1.0), ("R", -1.0)):
            chosen = whole if sign == leans else whole[:0]
            if chosen.size == 0:
                continue
            best, best_score = None, np.inf
            for name, joints in every.items():
                if not name.endswith(side):
                    continue
                along, off = _along(centres[chosen], joints)
                hanging = along > 1e-4
                if not hanging.any():
                    continue
                score = off[hanging].mean()
                if score < best_score:
                    best, best_score = name, score
            if best is None:
                continue
            joints = every[best]
            along, _off = _along(centres[chosen], joints)
            still, shares = _chain_weights(along, joints)
            stem = best.split(".")[0]
            table["Head"][chosen] = still
            for number, share in enumerate(shares, start=1):
                table[f"Hair{stem}{number}.{side}"][chosen] = share
            hung.setdefault(best, []).append(int(lock))
    for name in sorted(hung):
        print(f"hair: {name} carries locks {hung[name]}")
    return table


def place_weights(points, swinging, shift):
    """Weights for hair that is not made of locks: each point on the chains it is nearest, as far as it swings."""
    points = np.asarray(points, dtype=np.float64)
    count = len(points)
    table = {"Head": np.ones(count) - swinging}
    every = chains(shift)
    offs, parts = {}, {}
    for name, joints in every.items():
        along, off = _along(points, joints)
        offs[name] = off
        parts[name] = _chain_weights(np.maximum(along, SWING_FROM), joints)[1]
    # The two nearest chains share a point, the nearer taking more: hair between two chains goes with both.
    names = list(every)
    stacked = np.stack([offs[name] for name in names], axis=1)
    order = np.argsort(stacked, axis=1)
    first, second = order[:, 0], order[:, 1]
    d1, d2 = stacked[np.arange(count), first], stacked[np.arange(count), second]
    nearer = smoothstep(0.0, 1.0, np.clip(0.5 + (d2 - d1) / 0.08, 0.0, 1.0))
    for column, name in enumerate(names):
        share = np.where(first == column, nearer, 0.0) + np.where(second == column, 1.0 - nearer, 0.0)
        stem, side = name.split(".")
        for number, part in enumerate(parts[name], start=1):
            table[f"Hair{stem}{number}.{side}"] = part * share * swinging
    return table


def _swept_hair(ctx, shift, centre, layout):
    """Cor's first hair: the swept locks, parted, over their cap of scalp."""
    pieces, _bones = take(["Hair", "Hair Cap"])
    for piece in pieces.values():
        _keep_layer(piece.mesh, "UVMap")
        _on_sheet(piece.mesh, layout["hair"])
    cap = pieces["Hair Cap"].mesh
    cap.transform(Matrix.Translation(shift))
    cap.calc_loop_triangles()
    scalp = BVHTree.FromPolygons([tuple(point) for point in common.coords(cap)], [tuple(triangle.vertices) for triangle in cap.loop_triangles])
    locks_mesh, locks, centres = _locks(pieces["Hair"].mesh, shift, centre, scalp)
    bpy.data.meshes.remove(pieces["Hair"].mesh)
    shows, worst = _scalp_showing(locks_mesh, scalp, centre)
    print(f"hair: the scalp shows through the locks over {shows:.1f} cm² from above in all, {worst[1]:.1f} of it from {worst[0]}")
    if shows > SCALP_SHOWS_MOST:
        raise RuntimeError(f"hair: the scalp shows through the locks over {shows:.1f} cm² from above, more than {SCALP_SHOWS_MOST}; "
                           f"most from {worst[0]} ({worst[1]:.1f} cm²)")
    obj = _finish(ctx, locks_mesh, "Hair", LOCKS_TILE, _lock_weights(locks, centres, shift))

    # The cap of scalp shows in the parting. Cor painted it the orange the locks end in, which made
    # a row of orange diamonds of it there; it is the hair's own darker gold instead.
    _quads(cap)
    common.paint_faces(cap, cass_spec.UV_PALETTE, np.repeat([layout["swatches"][CAP_SWATCH]], len(cap.polygons), axis=0))
    cap_obj = _finish(ctx, cap, "HairCap", LOCKS_TILE, {"Head": np.ones(len(cap.vertices))})
    common.join(obj, cap_obj)
    return obj


def _without(mesh, gone):
    """Takes the vertices marked in `gone` off the mesh, with the faces they are in. The rest keep their order."""
    work = bmesh.new()
    work.from_mesh(mesh)
    work.verts.ensure_lookup_table()
    bmesh.ops.delete(work, geom=[work.verts[index] for index in np.nonzero(gone)[0]], context="VERTS")
    work.to_mesh(mesh)
    work.free()
    mesh.update()


def _retopo_hair(ctx, shift, layout):
    """Cor's retopologised hair: one mesh, a shell over the head with the locks that leave it, drawn from its own picture.

    In Cor's file it hangs from the model's own six chains (`CHAINS`). The
    weights are made here all the same, as for hair that is not made of locks
    (`place_weights`), so that they follow the chains if those are moved: each
    vertex swings as much as Cor had it swing, which is all that the head does
    not hold of it, on the chains it hangs nearest.

    The fringe over the forehead is three strands of the same mesh that touch
    nothing else of it, with a material of their own in Cor's file
    (`RETOPO_BANGS`), which fades out towards the tips. They have a second
    material here too (`fringe_material`), which Unity draws transparent on PC
    and as the rest of the hair on Android and iOS. Cor hung them from a chain of two
    bones (`HairBang1` and `2`), which the model does not have: the head holds
    all of them. They are taken off the hair here, thinned for the low-polygon
    level, and joined on again.
    """
    pieces, bones = take([RETOPO_HAIR], RETOPO_SOURCE)
    piece = pieces[RETOPO_HAIR]
    off = float(np.linalg.norm(bones["Head"][0] - SOURCE_JOINTS["Head"]))
    if off > 0.001:
        raise RuntimeError(f"hair: the head joint in {RETOPO_SOURCE.name} is {off * 1000:.1f} mm from where Cor's first file has it; "
                           "the hair cannot be placed by it")
    mesh = piece.mesh
    of_fringe = np.zeros(len(mesh.vertices), dtype=bool)
    for polygon, name in zip(mesh.polygons, piece.face_materials):
        if name == RETOPO_BANGS:
            of_fringe[list(polygon.vertices)] = True
    if not of_fringe.any():
        raise RuntimeError(f"hair: none of {RETOPO_HAIR} in {RETOPO_SOURCE.name} has the material {RETOPO_BANGS}; the fringe cannot be told from the rest")
    if any(name != RETOPO_BANGS and of_fringe[list(polygon.vertices)].any() for polygon, name in zip(mesh.polygons, piece.face_materials)):
        raise RuntimeError(f"hair: the fringe ({RETOPO_BANGS}) shares vertices with the rest of the hair; it cannot be taken off it")
    fringe = mesh.copy()
    _without(fringe, ~of_fringe)
    _without(mesh, of_fringe)
    _keep_layer(fringe, "UVMap")
    _on_sheet(fringe, layout["layout"][RETOPO_PICTURE])
    _quads(fringe)
    for name in [entry.name for entry in fringe.attributes
                 if not entry.is_internal and not entry.is_required and entry.data_type in ("FLOAT", "INT", "BOOLEAN")
                 and entry.name not in ("sharp_edge", "sharp_face", "uv_seam", "crease_edge", "material_index")]:
        fringe.attributes.remove(fringe.attributes[name])
    _keep_layer(mesh, "UVMap")
    _on_sheet(mesh, layout["layout"][RETOPO_PICTURE])
    _quads(mesh)
    # What Cor marked the faces and vertices with to paint them is not the model's to carry.
    for name in [entry.name for entry in mesh.attributes
                 if not entry.is_internal and not entry.is_required and entry.data_type in ("FLOAT", "INT", "BOOLEAN")
                 and entry.name not in ("sharp_edge", "sharp_face", "uv_seam", "crease_edge", "material_index")]:
        mesh.attributes.remove(mesh.attributes[name])
    mesh.transform(Matrix.Translation(shift))
    mesh.update()
    held = piece.weights.get("Head", np.zeros(len(of_fringe)))[~of_fringe]
    swinging = np.clip(1.0 - held, 0.0, 1.0)
    obj = _finish(ctx, mesh, "Hair", LOCKS_TILE, place_weights(common.coords(mesh), swinging, shift))
    print(f"hair: Cor's retopologised hair, {common.triangle_count(mesh)} triangles, {int((swinging > 0.5).sum())} of its "
          f"{len(mesh.vertices)} vertices more the chains' than the head's")
    keep = BANGS_KEEP[ctx["level"]]
    if keep < 1.0:
        from . import casual      # casual.py reads this module, so it is not read at the top of it
        # The tips are what is seen of it, so the triangles go from the roots, which lie under the swoops.
        height = common.coords(fringe)[:, 2]
        tip = (height.max() - height) / (height.max() - height.min())
        fringe, _held = casual._thin(fringe, {"Head": np.ones(len(fringe.vertices))}, keep, tip)
    fringe.transform(Matrix.Translation(shift))
    fringe.update()
    print(f"hair: Cor's fringe, {common.triangle_count(fringe)} triangles, all the head's")
    common.join(obj, _finish(ctx, fringe, "HairBangs", LOCKS_TILE, {"Head": np.ones(len(fringe.vertices))},
                             drawn=fringe_material(ctx)))
    return obj


def build_hair(ctx):
    armature = ctx["armature"]
    shift = np.array(rig.head_of(armature, "Head")) - SOURCE_JOINTS["Head"]
    ctx["hair_shift"] = shift
    rig.add_bones(armature, bone_table(armature, shift))
    centre = hair.skull_centre(armature)
    layout = sheet(ctx["wardrobe"])
    if HAIR == "retopo":
        obj = _retopo_hair(ctx, shift, layout)
    elif HAIR == "locks":
        obj = _swept_hair(ctx, shift, centre, layout)
    else:
        raise RuntimeError(f"hair: HAIR is {HAIR!r}, which is neither of Cor's")
    # Under the hat nothing may stand through the crown or the brim.
    common.add_shape(obj, hat.HAIR_SHAPE, hat.tuck(common.coords(obj.data), centre))
    print(f"hair: Cor's hair, {common.triangle_count(obj.data)} triangles")
    return obj


# --- the ears ----------------------------------------------------------------


def _ear_joints(bones, shift, sign):
    """An ear's three joints and its tip. The right ear mirrors the left one."""
    joints = [bones[f"Ear{number}.L"][0] for number in (1, 2, 3)] + [bones["Ear3.L"][1]]
    return (np.array(joints) + (EAR_OFFSET, 0.0, 0.0)) * (sign, 1.0, 1.0) + shift


def _ear_frame(joints, sign):
    """Across the ear and through it (towards its back), for an ear that stands along its first bone."""
    up = joints[1] - joints[0]
    up = up / np.linalg.norm(up)
    front = EAR_FRONT * (sign, 1.0, 1.0)
    through = -(front - up * (front @ up))
    through = through / np.linalg.norm(through)
    return np.cross(up, through), through


def _ear_place(points, joints):
    """Each point's height up the ear (in metres along its bones, below zero under the root) and the place on its centre line there."""
    points = np.asarray(points, dtype=np.float64)
    best = np.full(len(points), np.inf)
    height = np.zeros(len(points))
    nearest = np.zeros((len(points), 3))
    start = 0.0
    last = len(joints) - 2
    for number, (a, b) in enumerate(zip(joints[:-1], joints[1:])):
        length = np.linalg.norm(b - a)
        share = (points - a) @ (b - a) / (length * length)
        # The first bone's line goes on below the root, and the last one's past the tip.
        share = np.clip(share, -np.inf if number == 0 else 0.0, np.inf if number == last else 1.0)
        on = a + np.outer(share, b - a)
        distance = np.linalg.norm(points - on, axis=1)
        nearer = distance < best
        best[nearer], height[nearer], nearest[nearer] = distance[nearer], start + share[nearer] * length, on[nearer]
        start += length
    return height, nearest


def _widen(co, joints, sign):
    """Makes the foot of an ear as wide as the ear's widest, all the way down. Returns the new positions and what was done.

    The ear's two edges are measured at every height, and below the widest
    height each is put where it is there. Between its edges the ear is
    stretched evenly, so its rim and its hollow keep their shares of it. The
    edges are measured as smooth curves (a parabola through the heights below
    the widest): measured ring by ring, the unevenness of the rings came out
    as steps in the outline.
    """
    height, on = _ear_place(co, joints)
    across, _through = _ear_frame(joints, sign)
    wide = (co - on) @ across
    length = sum(np.linalg.norm(b - a) for a, b in zip(joints[:-1], joints[1:]))
    edges = np.arange(height.min() - 1e-6, length + EAR_BAND, EAR_BAND)
    middles, lows, highs = [], [], []
    for low, high in zip(edges[:-1], edges[1:]):
        inside = (height >= low) & (height < high)
        if inside.sum() >= 6:
            middles.append((low + high) / 2.0)
            lows.append(wide[inside].min())
            highs.append(wide[inside].max())
    middles, lows, highs = np.array(middles), np.array(lows), np.array(highs)
    widest = int(np.argmax(highs - lows))
    top = middles[widest]
    below = middles <= top + 1e-9
    if below.sum() < 3:
        return co, (highs[0] - lows[0]) / 2.0, (highs[widest] - lows[widest]) / 2.0, top
    low_fit = np.polynomial.Polynomial.fit(middles[below], lows[below], 2)
    high_fit = np.polynomial.Polynomial.fit(middles[below], highs[below], 2)
    out = co.copy()
    under = height < top
    was_low, was_high = low_fit(height[under]), high_fit(height[under])
    span = np.maximum(was_high - was_low, 1e-4)
    # No part is widened by more than EAR_WIDEN_MOST, and the widening comes in over the last of the way up.
    grow = np.clip((high_fit(top) - low_fit(top)) / span, 1.0, EAR_WIDEN_MOST)
    grow = 1.0 + (grow - 1.0) * smoothstep(0.0, EAR_BAND * 1.5, top - height[under])
    middle_was, middle_now = (was_low + was_high) / 2.0, (low_fit(top) + high_fit(top)) / 2.0
    eased = smoothstep(0.0, EAR_BAND * 1.5, top - height[under])
    target = (middle_was + (middle_now - middle_was) * eased) + (wide[under] - middle_was) * grow
    out[under] = co[under] + np.outer(target - wide[under], across)
    return out, (highs[0] - lows[0]) / 2.0, (highs[widest] - lows[widest]) / 2.0, top


def _ears_under_hat(armature, positions, joints_of, of_head):
    """Where the ears' vertices are while the hat is worn, before the bones move them.

    From the root up the ear is pinched about its centre line, most at the
    root. Whatever is below the root is gathered into the root: the head's
    share of each vertex stays where the head is while the ear's first bone
    goes to its seat on the hat, so each is put where the two shares will
    meet at that seat.
    """
    centre = hair.skull_centre(armature)
    keep_width, keep_depth, reach = EAR_PINCH
    worn = np.array(positions, dtype=np.float64)
    for sign, joints in joints_of.items():
        mine = np.flatnonzero(worn[:, 0] * sign > 0.0)
        height, on = _ear_place(worn[mine], joints)
        across, through = _ear_frame(joints, sign)
        length = sum(np.linalg.norm(b - a) for a, b in zip(joints[:-1], joints[1:]))
        root = joints[0]
        move = hat.ear_seat(centre, sign) - root
        if sign > 0:
            _check_move(move)
        for row, index in enumerate(mine):
            if height[row] <= 0.0:
                worn[index] = root + of_head[index] * move
                continue
            eased = float(smoothstep(0.0, reach * length, height[row]))
            offset = worn[index] - on[row]
            wide, deep = offset @ across, offset @ through
            worn[index] = (worn[index] - across * wide * (1.0 - keep_width) * (1.0 - eased)
                           - through * deep * (1.0 - keep_depth) * (1.0 - eased))
    return worn


def _tufts_on_ears(mesh, co, weights):
    """Gives the tufts of fur in each ear's hollow the weights of the ear around them.

    Cor weighted them wholly to the head, so a bent or swinging ear left them
    behind (and under the hat they stayed where the ear had been). Each of
    their points now takes the weights of the nearest points of its own
    ear's skin, so it moves exactly as the base of the ear it sits in does,
    and cannot come out through the back of the hollow when the ear bends.
    """
    work = bmesh.new()
    work.from_mesh(mesh)
    parts = _islands(work)
    work.free()
    head = weights.get("Head", np.zeros(len(co)))
    tufts = [part for part in parts if np.all(head[part] > 0.999)]
    if len(tufts) != 2:
        raise RuntimeError(f"ears: expected a tuft of fur in each ear, all on the head; found {len(tufts)}")
    in_tuft = np.zeros(len(co), dtype=bool)
    for part in tufts:
        in_tuft[part] = True
    names = sorted(weights)
    table = np.array([weights[name] for name in names])
    for part in tufts:
        sign = np.sign(co[part, 0].mean())
        skin = np.flatnonzero(~in_tuft & (co[:, 0] * sign > 0.0))
        for index in part:
            distance = np.linalg.norm(co[skin] - co[index], axis=1)
            nearest = np.argsort(distance)[:4]
            share = 1.0 / np.maximum(distance[nearest], 1e-5)
            table[:, index] = table[:, skin[nearest]] @ (share / share.sum())
    for row, name in enumerate(names):
        weights[name] = table[row]
    moved = np.concatenate(tufts)
    print(f"ears: the two tufts ({len(moved)} points) follow their ears, {float(head[moved].mean()):.0%} on the head before, "
          f"{float(weights['Head'][moved].mean()):.0%} after")


def _check_move(move):
    """Unity moves the ear's root by the numbers in gestures.json; they have to be the ones the hat was made with."""
    given = cass_spec.load_gestures().get("movesWhile", {}).get(HAT_TILE, {}).get("Ear1")
    # [out, forward, up] of the left ear: +x is its out, -y the way the avatar faces.
    made = [round(float(move[0]), 3), round(float(-move[1]), 3), round(float(move[2]), 3)]
    if given is None or any(abs(a - b) > 0.0006 for a, b in zip(given, made)):
        raise RuntimeError(f"ears: the hat seats the ears at {made} from their roots, but Spec/gestures.json moves them by {given}; "
                           f"set movesWhile.\"{HAT_TILE}\".Ear1 to {made}")


def _ear_rows(joints_of):
    """The ears' bones as rig.add_bones rows: three a side, the first under Head."""
    rows = []
    for side, sign in (("L", 1.0), ("R", -1.0)):
        joints = joints_of[sign]
        for number in range(3):
            rows.append((f"Ear{number + 1}.{side}", joints[number], joints[number + 1], "Head" if number == 0 else f"Ear{number}.{side}",
                         tuple(EAR_FRONT * (sign, 1.0, 1.0))))
    return rows


def _new_ears(ctx, shift):
    """Cor's later ears: one ear with tufts of fluff at its foot, mirrored for the other, drawn from its own picture.

    Cor gave them four bones a side, the first from inside the head to just
    over the ear's foot, which is some 8 cm under the hair. The model's ears
    have three, which the gestures turn and the hat moves by name, and the
    hat seats each ear by the root of the first (`_check_move`). So the root
    stays where the first ears had it: that is 4 cm up from the foot of
    these, still under the hair, and a centimetre from where Cor's second
    bone begins. The second bone begins `EAR_SECOND_FROM` of the way along
    Cor's second, about where Cor's weights pass from the first bone to the
    second, and the third and the tip are Cor's. The third bone's weights are
    Cor's; below them the first two share the ear at their joint, and the head
    holds the bottom of it (`EAR_LET_GO`).
    """
    pieces, bones = take([NEW_EARS], RETOPO_SOURCE)
    piece = pieces[NEW_EARS]
    off = float(np.linalg.norm(bones["Head"][0] - SOURCE_JOINTS["Head"]))
    if off > 0.001:
        raise RuntimeError(f"ears: the head joint in {RETOPO_SOURCE.name} is {off * 1000:.1f} mm from where Cor's first file has it; "
                           "the ears cannot be placed by it")
    first, first_bones = take(["Bunny Ears"])
    bpy.data.meshes.remove(first["Bunny Ears"].mesh)
    root = first_bones["Ear1.L"][0] + (EAR_OFFSET, 0.0, 0.0)
    second, third, tip = bones["Ear2.L"][0], bones["Ear3.L"][0], bones["Ear3.L"][1]
    left = np.array([root, second + (third - second) * EAR_SECOND_FROM, third, tip])
    left = root + (left - root) * NEW_EARS_SCALE
    axis = (left[1] - left[0]) / np.linalg.norm(left[1] - left[0])
    pivot = left[0] + axis * EAR_PIVOT_UP
    left = np.array([pivot, pivot + (left[2] - pivot) * 0.5, left[2], left[3]])
    joints_of = {sign: left * (sign, 1.0, 1.0) + shift for sign in (1.0, -1.0)}
    rows = _ear_rows(joints_of)
    rig.add_bones(ctx["armature"], rows)

    mesh = piece.mesh
    _keep_layer(mesh, "UVMap")
    _on_sheet(mesh, sheet(ctx["wardrobe"])["layout"][EARS_PICTURE])
    _quads(mesh)
    # Grown about the root, the foot inside the head reaches across the middle: it is held at the
    # inner edge Cor gave it, out of sight in the skull.
    given = common.coords(mesh)
    grown = root + (given - root) * NEW_EARS_SCALE
    grown[:, 0] = np.maximum(grown[:, 0], given[:, 0].min())
    common.set_coords(mesh, grown)
    mesh.update()
    for name in [entry.name for entry in mesh.attributes
                 if not entry.is_internal and not entry.is_required and entry.data_type in ("FLOAT", "INT", "BOOLEAN")
                 and entry.name not in ("sharp_edge", "sharp_face", "uv_seam", "crease_edge", "material_index")]:
        mesh.attributes.remove(mesh.attributes[name])
    one = common.coords(mesh)
    if one[:, 0].min() <= 0.0:
        raise RuntimeError(f"ears: {NEW_EARS} is the left ear, which Cor's file mirrors; it reaches {one[:, 0].min() * 1000:.1f} mm across the middle")
    stray = sorted(name for name, values in piece.weights.items()
                   if name not in ("Ear1.L", "Ear2.L", "Ear3.L") and np.any(values > 1e-6))
    if stray:
        raise RuntimeError(f"ears: {NEW_EARS} is weighted to bones that are not its own: {stray}")
    mine = {name: piece.weights.get(name, np.zeros(len(one))) for name in ("Ear1.L", "Ear2.L", "Ear3.L")}
    keep = NEW_EARS_KEEP[ctx["level"]]
    if keep < 1.0:
        from . import casual      # casual.py reads this module, so it is not read at the top of it
        mesh, mine = casual._thin(mesh, mine, keep)
        one = common.coords(mesh)
    # The third bone's share is as Cor painted it; the rest is split between the first two at the
    # joint between them. Of all of it, the head keeps the bottom (`EAR_LET_GO`).
    along = (one - left[0]) @ axis
    split = np.clip(((one - left[1]) @ axis + 0.01) / 0.02, 0.0, 1.0)
    split = split * split * (3.0 - 2.0 * split)
    third = mine["Ear3.L"]
    free = smoothstep(*EAR_LET_GO, (one - root) @ axis)
    mine = {"Ear1.L": (1.0 - third) * (1.0 - split) * free, "Ear2.L": (1.0 - third) * split * free, "Ear3.L": third * free}
    held = 1.0 - free
    print(f"ears: turned {EAR_PIVOT_UP * 1000:.0f} mm further up; {int(np.sum((held > 0.5) & (along < 0)))} vertices below it held by the head")
    # The other ear is the mirror modifier's in Cor's file, which is not the mesh's own: it is made here.
    count = len(one)
    work = bmesh.new()
    work.from_mesh(mesh)
    copy = bmesh.ops.duplicate(work, geom=work.verts[:] + work.edges[:] + work.faces[:])["geom"]
    for vertex in (item for item in copy if isinstance(item, bmesh.types.BMVert)):
        vertex.co.x = -vertex.co.x
    bmesh.ops.reverse_faces(work, faces=[item for item in copy if isinstance(item, bmesh.types.BMFace)])
    work.to_mesh(mesh)
    work.free()
    co = common.coords(mesh)
    if len(co) != 2 * count or not np.allclose(co[count:], one * (-1.0, 1.0, 1.0), atol=1e-6):
        raise RuntimeError("ears: the mirrored ear's vertices are not in the order of the first one's")
    co = co + shift
    common.set_coords(mesh, co)
    mesh.update()
    none = np.zeros(count)
    weights = {"Head": np.concatenate([held, held])}
    for number in (1, 2, 3):
        given = mine.get(f"Ear{number}.L", none)
        weights[f"Ear{number}.L"] = np.concatenate([given, none])
        weights[f"Ear{number}.R"] = np.concatenate([none, given])
    obj = _finish(ctx, mesh, "Ears", "always", weights)
    print(f"ears: Cor's new ears, {common.triangle_count(mesh)} triangles; the first bone is {np.linalg.norm(left[1] - left[0]) * 1000:.0f} mm, "
          f"from the root the first ears had")
    return obj, co, joints_of


def _first_ears(ctx, shift):
    """The ears that came with Cor's first hair, their foot widened."""
    pieces, bones = take(["Bunny Ears"])
    piece = pieces["Bunny Ears"]
    joints_of = {sign: _ear_joints(bones, shift, sign) for sign in (1.0, -1.0)}
    rows = _ear_rows(joints_of)
    rig.add_bones(ctx["armature"], rows)

    mesh = piece.mesh
    _keep_layer(mesh, "UVMap")
    _on_sheet(mesh, sheet(ctx["wardrobe"])["hair"])
    _quads(mesh)
    co = common.coords(mesh) + (EAR_OFFSET, 0.0, 0.0) + shift
    for sign, joints in joints_of.items():
        mine = np.flatnonzero(co[:, 0] * sign > 0.0)
        co[mine], foot, widest, at = _widen(co[mine], joints, sign)
        if sign > 0:
            print(f"ears: the foot was {foot * 2000:.0f} mm wide and the ear {widest * 2000:.0f} mm at its widest, "
                  f"{at * 1000:.0f} mm up; the foot is that wide now")
    common.set_coords(mesh, co)
    mesh.update()
    _tufts_on_ears(mesh, co, piece.weights)
    known = {"Head"} | {row[0] for row in rows}
    stray = sorted(name for name, values in piece.weights.items() if name not in known and np.any(values > 1e-6))
    if stray:
        raise RuntimeError(f"ears: Cor's ears are weighted to bones the model does not have: {stray}")
    return _finish(ctx, mesh, "Ears", "always", piece.weights), co, joints_of


def build_ears(ctx):
    armature = ctx["armature"]
    shift = np.array(rig.head_of(armature, "Head")) - SOURCE_JOINTS["Head"]
    if EARS == "new":
        obj, co, joints_of = _new_ears(ctx, shift)
    elif EARS == "first":
        obj, co, joints_of = _first_ears(ctx, shift)
    else:
        raise RuntimeError(f"ears: EARS is {EARS!r}, which is neither of Cor's")
    of_head = common.weights_of(obj).get("Head", np.zeros(len(co)))
    common.add_shape(obj, EAR_SHAPE, _ears_under_hat(armature, co, joints_of, of_head))
    return obj


# --- the tail ----------------------------------------------------------------


def build_tail(ctx):
    armature = ctx["armature"]
    shift = np.array(rig.head_of(armature, "Hips")) - SOURCE_JOINTS["Hips"]
    pieces, bones = take(["Bunny Tail Mesh"])
    piece = pieces["Bunny Tail Mesh"]
    rig.add_bones(armature, [
        ("Tail1", bones["Tail1"][0] + shift, bones["Tail1"][1] + shift, "Hips", (0.0, 0.0, 1.0)),
        ("Tail2", bones["Tail2"][0] + shift, bones["Tail2"][1] + shift, "Tail1", (0.0, 0.0, 1.0)),
    ])
    mesh = piece.mesh
    _keep_layer(mesh, "UVMap")
    _on_sheet(mesh, sheet(ctx["wardrobe"])["hair"])
    _quads(mesh)
    common.set_coords(mesh, common.coords(mesh) + shift)
    mesh.update()
    stray = sorted(name for name, values in piece.weights.items() if name not in ("Hips", "Tail1", "Tail2") and np.any(values > 1e-6))
    if stray:
        raise RuntimeError(f"tail: Cor's tail is weighted to bones the model does not have: {stray}")
    return _finish(ctx, mesh, "Tail", "always", piece.weights)
