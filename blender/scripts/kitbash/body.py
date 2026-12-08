"""The skin below the neck: the SiroinoSotai body base, at either fidelity level.

The base ships with shape keys instead of textures: body-size presets, and
one `<Part>_OFF` key per body segment that shrinks that segment away under
clothing. The presets are baked into the rest shape here. The `_OFF` keys are
not exported, but they are read first, because the vertices each one moves
are exactly a segment bounded by closed edge loops, which is what the skin
zones of Spec/uv-tiles.json need.
"""

import bmesh
import numpy as np
from mathutils import Vector

from . import common

# The base's size preset, and how much of its flat-chest key is mixed in (the design is flat-chested).
SIZE_KEY = "All_M"
FLATTEN_KEY = "Breasts_flat"
FLATTEN = 1.0

# Body segment (the stem of its _OFF key) -> skin zone. Garments are cut from the same segments.
SEGMENT_ZONE = {
    "Neck": "always", "Hand": "always", "Wrist": "always",
    # The collarbones show in a neckline, so they are never hidden.
    "Chest_01": "always",
    "Chest_02": "body.torso", "Spine": "body.torso",
    # The caps of the shoulders go with the arms. They begin outside any neckline here, and a
    # sleeve lies close on them: left showing, they came through it as soon as an arm hung down.
    "Shoulder": "body.arms",
    "UpperArm": "body.arms", "Elbow": "body.arms", "LowerArm": "body.arms",
    "Hips": "body.hips",
    "UpperLeg_01": "body.legs", "UpperLeg_02": "body.legs", "Knee": "body.legs", "LowerLeg_01": "body.legs",
    "LowerLeg_02": "body.feet", "Foot": "body.feet", "Toe": "body.feet",
}
SEGMENTS = list(SEGMENT_ZONE)
SEGMENT_ATTRIBUTE = "segment"


def prepare(obj):
    """Bakes the presets, drops the shape keys and records each face's body segment."""
    mesh = obj.data
    blocks = mesh.shape_keys.key_blocks
    basis = common.key_coords(blocks["Basis"])
    moved = np.stack([np.linalg.norm(common.key_coords(blocks[f"{name}_OFF"]) - basis, axis=1) for name in SEGMENTS], axis=1)
    vertex_segment = moved.argmax(axis=1)
    # A vertex that no key really moves (one sits on the sternum) belongs to no segment;
    # faces decide by their other corners.
    vertex_segment[moved.max(axis=1) < 1e-5] = -1

    rest = basis + (common.key_coords(blocks[SIZE_KEY]) - basis) + FLATTEN * (common.key_coords(blocks[FLATTEN_KEY]) - basis)
    obj.shape_key_clear()
    common.set_coords(mesh, rest)

    for attribute in list(mesh.color_attributes):
        mesh.color_attributes.remove(attribute)

    # A face belongs to the segment most of its corners are in; ties go to the lower index,
    # which keeps the result symmetric.
    face_segment = np.empty(len(mesh.polygons), dtype=np.int32)
    for polygon in mesh.polygons:
        corners = vertex_segment[list(polygon.vertices)]
        face_segment[polygon.index] = np.bincount(corners[corners >= 0]).argmax()
    attribute = mesh.attributes.new(SEGMENT_ATTRIBUTE, "INT", "FACE")
    attribute.data.foreach_set("value", face_segment)


def face_segments(mesh):
    values = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.attributes[SEGMENT_ATTRIBUTE].data.foreach_get("value", values)
    return values


def zones(mesh):
    return [SEGMENT_ZONE[SEGMENTS[index]] for index in face_segments(mesh)]


def _neck(mesh):
    """Which vertices are the neck's."""
    neck = np.zeros(len(mesh.vertices), dtype=bool)
    for index in np.flatnonzero(face_segments(mesh) == SEGMENTS.index("Neck")):
        neck[list(mesh.polygons[index].vertices)] = True
    return neck


def trim_neck(obj, top):
    """Cuts off the top of the neck above the height `top`, which is well inside the head.

    Nothing else is done to the neck. The head is drawn on this body base
    and set on its own joint, so the base's neck is the neck its author
    drew for it. An earlier head here had another neck, and the base's was
    thickened and drawn forward to meet that; under this head that left a
    neck as thick as before at the collar and a flat strap under the chin.
    """
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    # Cut through the faces, not between them: on the coarse body the neck is a few rings of
    # faces, and taking away every face that reaches above `top` took the neck from under the head.
    faces = [bm.faces[index] for index in np.flatnonzero(face_segments(mesh) == SEGMENTS.index("Neck"))]
    geometry = list({v for f in faces for v in f.verts}) + list({e for f in faces for e in f.edges}) + faces
    bmesh.ops.bisect_plane(bm, geom=geometry, dist=1e-6, plane_co=(0.0, 0.0, top), plane_no=(0.0, 0.0, 1.0),
                           clear_outer=True, clear_inner=False)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def neck_cover(obj, axis, points):
    """How far inside the neck's surface the least covered of `points` is (metres; negative if one is outside it).

    Each is measured level, along the line from the upright `axis` (x, y) through it.
    """
    tree = common.bvh_of(obj)
    least = np.inf
    for point in np.asarray(points, dtype=np.float64):
        out = np.array((point[0] - axis[0], point[1] - axis[1], 0.0))
        reach = np.linalg.norm(out)
        if reach < 1e-9:
            continue
        found = tree.ray_cast(Vector((axis[0], axis[1], point[2])), Vector(out / reach), 1.0)
        least = min(least, (found[3] if found[0] is not None else -np.inf) - reach)
    return least
