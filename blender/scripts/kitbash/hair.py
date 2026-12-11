"""Akane's short hair: the hairstyle that can be worn in place of Cor's.

The hair is the hair of Akayama Minto's Akane as it comes
(blender/sources/akane-hair.blend): the fringe, the locks at the sides, the
back with its layers and the tuft on top, together with the cap of scalp
that the face is cut loose from. It is recoloured flat, the outside in the
hair colour and the underside and the under-layer in the inner layer's
colour, set on the head with the face, and fitted to the hat. The lite level
is the same mesh decimated.

It is the alternative to Cor's hair (bunny.py), which is what the avatar
rests in: all of it is on one tile that is hidden at rest, it hangs from the
chains Cor's hair hangs from, and it is drawn with the material Cor's hair
has, in flat colours taken from Cor's picture, so it goes with Cor's ears
and tail. The parts of it that its own skeleton lets swing (its back and the
long locks beside the face) are given to the chains by where they are. The
fringe, the scalp and the tuft follow the head.

Akane's hair is short: it ends above the shoulders. The long hair that this
module used to model, curtains that came out from under it to the middle of
the back, is retired.
"""

import bpy
import numpy as np
from mathutils import Vector

import cass_spec

from . import common, rig

# Akane's hair: the meshes of blender/sources/akane-hair.blend, and the groups of its own
# skeleton whose weight is taken as how much of a vertex swings. The middle of the fringe
# (`hair_front`) and the tuft (`ahoge`) have bones there too, and are held still here: the
# chains this avatar has hang at the sides and the back.
SOURCE = cass_spec.SOURCES_DIR / "akane-hair.blend"
SOURCE_MESHES = ("akane-hair-front", "akane-hair-side", "akane-hair-back", "akane-hair-ahoge")
SOURCE_SWINGING = ("back", "front_")
# The source paints the outside of the hair in the upper half of its texture and the underside in the lower.
SOURCE_UNDERSIDE_V = 0.5
# Above this height from the skull centre no face of the short hair is its underside: over the top
# of the head the layers lie on one another, and an underside there is only ever seen as a sliver.
SOURCE_UNDERSIDE_BELOW = 0.05
# The colours the short hair is drawn in. The tuft on top stands alone against the sky, and its
# underside is seen from behind: it takes the hair's shade there, not the inner layer's colour.
SOURCE_SWATCHES = ("hair", "hair-inner", "hair-shade")
SOURCE_TUFT_UNDERSIDE = "hair-shade"
# How much of the short hair's triangles each level keeps.
SOURCE_KEEP = {"full": 1.0, "lite": 0.32}
# The short hair is drawn up below the cheeks: under SOURCE_DRAWN_FROM from the skull centre,
# every height is kept SOURCE_DRAWN times. It was drawn to end on the shoulders of a head its
# own size. This one is worn bigger (WORN_SCALE in build_cass.py), which put its ends three or
# four centimetres inside the shoulders; drawn up, they rest on them again. Every lock is moved
# the same way, so they stay whole.
SOURCE_DRAWN_FROM = -0.06
SOURCE_DRAWN = 0.85


def skull_centre(armature):
    joint = np.array(rig.head_of(armature, "Head"))
    crown = rig.tail_of(armature, "Head").z
    return np.array((0.0, joint[1] - 0.016, joint[2] + (crown - joint[2]) * 0.51))


def short_hair(ctx, centre, material, swatch_uv, tile, weights):
    """Akane's hair as an object of its own: placed, thinned for the level, coloured and weighted.

    `swatch_uv` gives where on the material's picture each of SOURCE_SWATCHES
    is. `weights` turns (positions, how much of each vertex swings) into a
    table of bone weights.

    Its lengths are drawn up to end on the shoulders (SOURCE_DRAWN), and
    beyond that it is not kept clear of them. Moved out of the clothes
    vertex by vertex its locks came apart in shards that lay on the
    shoulders and stuck through the neckerchief; moved all together, it
    meets the cloth along one smooth line.
    """
    level = ctx["level"]
    objects = common.append_objects(SOURCE, list(SOURCE_MESHES) + ["akane-hair-armature"])
    place = ctx["hair_place"]
    co, faces, swatches, swing = [], [], [], []
    for name in SOURCE_MESHES:
        obj = objects[name]
        mesh = obj.data
        first = len(co)
        co.extend(place @ (obj.matrix_world @ vertex.co) for vertex in mesh.vertices)
        for point in co[first:]:
            below = point.z - (centre[2] + SOURCE_DRAWN_FROM)
            if below < 0.0:
                point.z -= below * (1.0 - SOURCE_DRAWN)
        uv = common.get_uv(mesh, mesh.uv_layers[0].name)
        for polygon in mesh.polygons:
            faces.append(tuple(first + v for v in polygon.vertices))
            # The underside is where the source paints it, as long as the face does look towards the
            # head: the source wraps its dark paint a little way round the tips onto the outside,
            # and paints some whole locks dark, which in this hair's two colours would be a dark
            # hem and dark locks.
            middle = sum((co[first + v] for v in polygon.vertices), Vector()) / len(polygon.vertices)
            under = (uv[polygon.loop_start:polygon.loop_start + polygon.loop_total, 1].mean() < SOURCE_UNDERSIDE_V
                     and (name.endswith("ahoge") or polygon.normal.dot(middle - Vector(centre)) < 0.0)
                     and middle.z < centre[2] + SOURCE_UNDERSIDE_BELOW)
            swatches.append(SOURCE_SWATCHES.index(SOURCE_TUFT_UNDERSIDE if under and name.endswith("ahoge") else
                                                  "hair-inner" if under else "hair"))
        table = common.weights_of(obj)
        swing.extend(sum((values for group, values in table.items() if group.startswith(SOURCE_SWINGING)), np.zeros(len(mesh.vertices))))
    scalp_co, scalp_faces = ctx["scalp"]
    first = len(co)
    co.extend(Vector(point) for point in scalp_co)
    faces.extend(tuple(first + v for v in corners) for corners in scalp_faces)
    swatches.extend([SOURCE_SWATCHES.index("hair")] * len(scalp_faces))
    swing.extend([0.0] * len(scalp_co))
    for obj in objects.values():
        data = obj.data
        bpy.data.objects.remove(obj)
        if data.users == 0:
            (bpy.data.armatures if isinstance(data, bpy.types.Armature) else bpy.data.meshes).remove(data)

    # A scratch mesh carries which colour a face is (as its material slot), and how much a vertex
    # swings (as a vertex group), through the thinning.
    mesh = bpy.data.meshes.new("HairShort")
    mesh.from_pydata([tuple(point) for point in co], [], faces)
    mesh.update()
    for _ in SOURCE_SWATCHES:
        mesh.materials.append(None)
    mesh.polygons.foreach_set("material_index", swatches)
    obj = bpy.data.objects.new("HairShort", mesh)
    ctx["collection"].objects.link(obj)
    group = obj.vertex_groups.new(name="swing")
    for index, value in enumerate(swing):
        group.add([index], float(min(max(value, 0.0), 1.0)), "REPLACE")
    before = common.triangle_count(mesh)
    if SOURCE_KEEP[level] < 1.0:
        modifier = obj.modifiers.new("Thin", "DECIMATE")
        modifier.decimate_type = "COLLAPSE"
        modifier.ratio = SOURCE_KEEP[level]
        modifier.use_collapse_triangulate = True
        thinned = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()),
                                                  preserve_all_data_layers=True, depsgraph=bpy.context.evaluated_depsgraph_get())
        obj.modifiers.remove(modifier)
        obj.data = thinned
        bpy.data.meshes.remove(mesh)
        mesh = thinned
        mesh.name = "HairShort"
    swinging = np.zeros(len(mesh.vertices))
    for vertex in mesh.vertices:
        for element in vertex.groups:
            swinging[vertex.index] = element.weight
    swatches = [SOURCE_SWATCHES[polygon.material_index] for polygon in mesh.polygons]
    obj.vertex_groups.clear()
    bpy.data.objects.remove(obj)

    # How the hat presses it down is a shape key, added once the mesh is an object.
    from . import hat
    fitted = np.array(common.coords(mesh))
    obj = common.finish_object(mesh, "HairShort", ctx["collection"], ctx["armature"], material, swatch_uv, ctx["tiles"],
                               swatches, [tile] * len(mesh.polygons), sharp_angle=40.0)
    common.set_weights(obj, weights(fitted, swinging))
    common.add_shape(obj, hat.HAIR_SHAPE, hat.tuck(fitted, centre))
    print(f"hair: Akane's short hair, {common.triangle_count(mesh)} triangles of {before}, on {tile}")
    return obj
