"""The head: the face of Akayama Minto's Akane, cut down to what this avatar shows and re-keyed.

The source head is one mesh of many loose pieces: the head itself, lashes,
brows, irises, and a drawer of alternative eyes, marks and ears that its
shape keys slide in and out of the face. `PIECES` names the ones that are
kept, each told apart by the shape keys that move it; everything else is
deleted, the source's human ears with it (this avatar has a rabbit's).

The source carries VRChat visemes, a set of MMD shapes and some 200 of the
author's own, and no face-tracking shapes. None of its names are exported.
`RECIPES` rebuilds every name in Spec/blendshapes.json as a weighted sum of
source shapes, optionally limited to one side of the face or to one lip, or
as a shape worked out from the mesh where the source has nothing like it; so
the contract stays the spec's and the face behind it can be swapped again by
writing a new table.
"""

import bmesh
import numpy as np
from mathutils import Matrix, Vector

from . import common

# Vertex classes, stored per face so the decals and the tile layout can find the eyes again.
SKIN, IRIS, HIGHLIGHT, OVERLAY = 0, 1, 2, 3
CLASS_ATTRIBUTE = "face_part"
# Which of PIECES a face belongs to, stored per face for the build to lay out UVs by.
PIECE_ATTRIBUTE = "face_piece"

# The loose pieces that are kept: name, class, how many there are, the source shapes that all
# move it and the ones that must not. The first row that fits a piece names it. The head itself
# is the biggest piece and needs no row.
HEAD = "head"
PIECES = (
    ("highlight", HIGHLIGHT, 2, ("Highlights_off",), ()),
    ("heart", OVERLAY, 2, ("PUPIL_Heart",), ("PUPIL_off",)),
    ("star", OVERLAY, 2, ("PUPIL_star",), ()),
    ("iris", IRIS, 2, ("PUPIL_Teary", "PUPIL_white"), ()),
    ("brow", SKIN, 2, ("eyebrows_Thickly",), ()),
    ("crease", SKIN, 2, ("eyelid_Shadow_OFF",), ()),
    ("nose", SKIN, 1, ("HEAD_nose_Shadow_off",), ()),
    ("tongue", SKIN, 1, ("tongue_stick_out",), ()),
    ("teeth", SKIN, 1, ("Tooth_Off",), ()),
    ("round-eye", SKIN, 2, ("EYE_Hachu",), ("EYE_close",)),
    ("cross-eye", SKIN, 2, ("EYE_><",), ("EYE_close",)),
    ("lash", SKIN, 2, ("EYE_close",), ("PUPIL_off",)),
)
PIECE_NAMES = (HEAD,) + tuple(row[0] for row in PIECES)
PIECE_CLASS = {HEAD: SKIN, **{row[0]: row[1] for row in PIECES}}
# The source's second material slot is the cap of hair-coloured scalp under its hair. It goes to the hair.
# How far behind the front of an iris its eye turns about, in the source's units: far enough that
# the ten degrees Unity turns an eye by slide the iris to the edge of the eye and no further.
EYE_DEPTH = 0.020

SCALP_SLOT = 1

# Regions a recipe can be limited to. L and R are the character's left (+X) and right.
L, R, UP, LO = "L", "R", "UP", "LO"


def _pupils(size, *sides):
    """The irises and their highlights drawn in to `size` times as big, each about its own middle."""
    def shape(face):
        delta = np.zeros_like(face.basis)
        for side in sides or (L, R):
            eye = face.side(side)
            iris = eye & face.piece("iris")
            centre = (face.basis[iris].min(axis=0) + face.basis[iris].max(axis=0)) / 2.0
            members = eye & (face.piece("iris") | face.piece("highlight"))
            delta[members] = (face.basis[members] - centre) * (size - 1.0)
            # Across the face only: the highlight floats in front of the iris and stays there.
            delta[members, 1] = 0.0
        return delta
    return shape


def _puff(side):
    """A cheek blown out: the source has no cheek shapes."""
    def shape(face):
        sign = 1.0 if side == L else -1.0
        eye, mouth = face.eye_centre(side), face.mouth_centre()
        centre = face.on_front(sign * abs(eye[0]) * 1.12, mouth[2] + 0.30 * (eye[2] - mouth[2]))
        head = face.piece(HEAD)
        reach = np.linalg.norm(face.basis - centre, axis=1)
        swell = (1.0 - common.smoothstep(0.0, 0.034 * face.scale, reach)) * head
        outward = np.array((sign * 0.55, -0.80, -0.10))
        return swell[:, None] * outward / np.linalg.norm(outward) * 0.0075 * face.scale
    return shape


def _jut(amount):
    """The chin and the mouth moved forward (or, negative, back)."""
    def shape(face):
        mouth = face.mouth_centre()
        centre = face.on_front(0.0, mouth[2] - 0.010 * face.scale)
        reach = np.linalg.norm(face.basis - centre, axis=1)
        carried = 1.0 - common.smoothstep(0.012 * face.scale, 0.036 * face.scale, reach)
        return carried[:, None] * np.array((0.0, -0.0042 * face.scale * amount, 0.0))
    return shape


def _both(key, weight=1.0):
    """A shape the source has once for each side, for both sides at once."""
    return {f"{key}.L": weight, f"{key}.R": weight}


def _each(name, recipe):
    """A Left and a Right key from one recipe written for the left, `{side}` standing for L or R."""
    out = {}
    for word, side in (("Left", L), ("Right", R)):
        if isinstance(recipe, tuple):
            out[name + word] = (recipe[0], side, *recipe[1:])
        else:
            out[name + word] = {key.format(side=side): weight for key, weight in recipe.items()}
    return out


_SAME = ("まばたき", "笑い", "なごみ", "はぅ", "びっくり", "じと目", "はちゅ目", "はぁと", "星目", "ハイライト消",
         "あ", "い", "う", "え", "お", "ん", "▲", "∧", "□", "ワ", "ω", "ω□", "にやり", "ぺろっ",
         "真面目", "困る", "にこり", "怒り", "上", "下")

RECIPES = {
    # --- visemes: the source's own, under the spec's spelling ---
    **{f"vrc.v_{v}": {f"vrc.v.{v}": 1.0} for v in
       ("pp", "ff", "th", "dd", "kk", "ch", "ss", "nn", "rr", "aa", "e", "ih", "oh", "ou")},
    # The source's silence is the face at rest, a shape that moves nothing, which the contract
    # does not take for a shape. A trace of the closed mouth stands in for it.
    "vrc.v_sil": {"N": 0.25},

    # --- face tracking (Unified Expressions). The source has none of these; each is put together
    # from the author's own eye, brow and mouth shapes, which are whole expressions or sliders. ---
    **_each("EyeClosed", {"EYE_Narrow.{side}": 1.0}),
    **_each("EyeSquint", {"EYE_smile.{side}": 0.3}),
    **_each("EyeWide", {"EYE_surprised.{side}": 1.0}),
    "EyeConstrictLeft": _pupils(0.72, L), "EyeConstrictRight": _pupils(0.72, R),
    **_each("BrowLowerer", {"eyebrows_under.{side}": 0.7}),
    **_each("BrowPinch", {"eyebrows_Bring.{side}": 0.8}),
    **_each("BrowInnerUp", {"eyebrows_Sorrow.{side}": 0.6, "eyebrows_top.{side}": 0.2}),
    **_each("BrowOuterUp", {"eyebrows_anger.{side}": 0.5, "eyebrows_top.{side}": 0.3}),
    # A drawn face has no nose to wrinkle: a sneer is read from the lip and the brow it drags along.
    "NoseSneerLeft": [({"mouth_position_top": 0.12}, L, UP), {"eyebrows_under.L": 0.2}],
    "NoseSneerRight": [({"mouth_position_top": 0.12}, R, UP), {"eyebrows_under.R": 0.2}],
    **_each("CheekSquint", {"EYE_smile.{side}": 0.12}),
    "CheekPuffLeft": _puff(L), "CheekPuffRight": _puff(R),
    "JawOpen": {"あ2": 1.0}, "JawLeft": {"mouth_position_left": 0.3}, "JawRight": {"mouth_position_right": 0.3},
    "JawForward": _jut(1.0), "JawBackward": _jut(-0.6),
    # Tracking sends this along with JawOpen for a jaw that drops behind closed lips. The mouth is a
    # drawn line with no jaw behind it, so closed lips are JawOpen undone.
    "MouthClosed": {"あ2": -1.0},
    **_each("LipSuckUpper", ({"mouth_position_close": 1.0}, UP)), **_each("LipSuckLower", ({"mouth_position_close": 1.0}, LO)),
    **_each("LipFunnelUpper", ({"O": 0.8}, UP)), **_each("LipFunnelLower", ({"O": 0.8}, LO)),
    **_each("LipPuckerUpper", ({"U": 1.0}, UP)), **_each("LipPuckerLower", ({"U": 1.0}, LO)),
    **_each("MouthUpperUp", ({"mouth_position_top": 0.25}, UP)),
    **_each("MouthLowerDown", ({"mouth_position_bottom": 0.25}, LO)),
    "MouthUpperLeft": ({"mouth_position_left": 0.3}, UP), "MouthUpperRight": ({"mouth_position_right": 0.3}, UP),
    "MouthLowerLeft": ({"mouth_position_left": 0.3}, LO), "MouthLowerRight": ({"mouth_position_right": 0.3}, LO),
    **_each("MouthCornerPull", ({"smile": 1.0},)), **_each("MouthCornerSlant", ({"smile": 0.3},)),
    **_each("MouthFrown", ({"∧_normal": 1.0},)),
    **_each("MouthStretch", ({"mouth_position_big": 0.45},)),
    **_each("MouthDimple", ({"mouth_position_big": 0.2, "smile": 0.2},)),
    "MouthRaiserUpper": ({"mouth_position_top": 0.15}, UP), "MouthRaiserLower": ({"mouth_position_top": 0.15}, LO),
    **_each("MouthPress", ({"N": 1.0},)),
    **_each("MouthTightener", ({"mouth_position_smol": 0.5},)),
    "TongueOut": {"tongue_stick_out": 1.0},

    # --- MMD: the source's own shape of the same name, where it has one ---
    **{name: {name: 1.0} for name in _SAME},
    "あ２": {"あ2": 1.0},
    # MMD's first wink is the smiling one and its second the plain one; the source numbers them the other way.
    "ウィンク": {"EYE_smile.L": 1.0}, "ウィンク右": {"EYE_smile.R": 1.0},
    "ウィンク２": {"EYE_Narrow.L": 1.0}, "ｳｨﾝｸ２右": {"EYE_Narrow.R": 1.0},
    # --- MMD: names the source lacks ---
    "ｷﾘｯ": {"EYE_Angry": 1.0},
    "瞳小": _pupils(0.55),
    "にっこり": {"smile": 1.0, "mouth_position_big": 0.12},
    "てへぺろ": {"ぺろっ": 1.0, "smile": 0.4, "mouth_position_left": 0.2},
    "口角上げ": {"smile": 0.7},
    "口角下げ": {"∧_normal": 0.8},
    "口横広げ": {"mouth_position_big": 0.45},
}


def _islands(mesh):
    """Connected component id per vertex."""
    parent = np.arange(len(mesh.vertices))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for edge in mesh.edges:
        a, b = find(edge.vertices[0]), find(edge.vertices[1])
        if a != b:
            parent[b] = a
    return np.array([find(i) for i in range(len(parent))])


def _moved(mesh, name):
    blocks = mesh.shape_keys.key_blocks
    if name not in blocks:
        raise RuntimeError(f"the face has no source shape {name!r}; the source mesh has changed")
    return np.linalg.norm(common.key_coords(blocks[name]) - common.key_coords(blocks[0]), axis=1) > 1e-6


def _sort(mesh):
    """Per vertex: the index into PIECE_NAMES of the piece it belongs to, -1 for a piece that is not kept, -2 for the scalp."""
    island = _islands(mesh)
    scalp = np.zeros(len(mesh.vertices), dtype=bool)
    for polygon in mesh.polygons:
        if polygon.material_index == SCALP_SLOT:
            scalp[list(polygon.vertices)] = True
    moved = {key: _moved(mesh, key) for row in PIECES for key in row[3] + row[4]}
    identifiers, sizes = np.unique(island, return_counts=True)
    piece = np.full(len(mesh.vertices), -1, dtype=np.int32)
    found = {name: 0 for name in PIECE_NAMES}
    for identifier in identifiers:
        members = island == identifier
        if identifier == identifiers[np.argmax(sizes)]:
            name = HEAD
        elif scalp[members].all():
            piece[members] = -2
            continue
        else:
            name = next((row[0] for row in PIECES
                         if all(moved[key][members].any() for key in row[3]) and not any(moved[key][members].any() for key in row[4])),
                        None)
            if name is None:
                continue
        piece[members] = PIECE_NAMES.index(name)
        found[name] += 1
    wanted = {HEAD: 1, **{row[0]: row[2] for row in PIECES}}
    if found != wanted:
        odd = {name: (found[name], wanted[name]) for name in wanted if found[name] != wanted[name]}
        raise RuntimeError(f"the face's loose pieces are not the ones expected (found, expected): {odd}; the source mesh has changed")
    return piece


def prepare(obj, source_armature, joint, head_scale, worn_scale, crown_rise):
    """Sets the face on the body's head joint, deletes the pieces that are not kept and tags the rest.

    The head is `head_scale` times its own size, its own head joint on
    `joint`. Returns the points the eyes turn about, behind the irises;
    the scalp cap that was cut off for the hair, as (vertices, faces);
    the matrix that did the move, for the source's hair to follow; and the
    matrix that would instead make the head `worn_scale` times its own size
    with the top of its skull `crown_rise` above `joint`, which is the skull
    that head-wear is modelled round.
    """
    mesh = obj.data
    piece = _sort(mesh)
    pivot = source_armature.matrix_world @ source_armature.data.bones["Head"].head_local
    world = obj.matrix_world.copy()
    skull = max((world @ mesh.vertices[i].co).z for i in np.flatnonzero(piece == 0))
    place = Matrix.Translation(Vector(joint)) @ Matrix.Scale(head_scale, 4) @ Matrix.Translation(-pivot)
    worn = Vector((joint.x, joint.y, joint.z + crown_rise - worn_scale * (skull - pivot.z)))
    worn_place = Matrix.Translation(worn) @ Matrix.Scale(worn_scale, 4) @ Matrix.Translation(-pivot)
    mesh.transform(place @ world, shape_keys=True)
    obj.matrix_world = Matrix.Identity(4)

    co = common.coords(mesh)
    cap_vertices = np.flatnonzero(piece == -2)
    renumber = {int(v): i for i, v in enumerate(cap_vertices)}
    cap_faces = [tuple(renumber[v] for v in polygon.vertices) for polygon in mesh.polygons
                 if polygon.material_index == SCALP_SLOT]
    cap = (co[cap_vertices], cap_faces)

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.flatnonzero(piece < 0)], context="VERTS")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    piece = _sort(mesh)
    # The source's eye bones are at the front of the eyes, where a turn only tips an iris over.
    # The pivots are set behind the middle of each iris instead, so that a turn slides it across
    # the eye.
    co = common.coords(mesh)
    eyes = {}
    for side, sign in (("L", 1.0), ("R", -1.0)):
        iris = co[(piece == PIECE_NAMES.index("iris")) & (co[:, 0] * sign > 0.0)]
        low, high = iris.min(axis=0), iris.max(axis=0)
        eyes[side] = Vector(((low[0] + high[0]) / 2.0, low[1] + EYE_DEPTH * head_scale, (low[2] + high[2]) / 2.0))
    face_piece = np.array([piece[polygon.vertices[0]] for polygon in mesh.polygons], dtype=np.int32)
    classes = np.array([PIECE_CLASS[name] for name in PIECE_NAMES], dtype=np.int32)
    mesh.attributes.new(PIECE_ATTRIBUTE, "INT", "FACE").data.foreach_set("value", face_piece)
    mesh.attributes.new(CLASS_ATTRIBUTE, "INT", "FACE").data.foreach_set("value", classes[face_piece])

    table = common.weights_of(obj)
    common.set_weights(obj, {name: table[name] for name in ("Neck", "Head", "Eye.L", "Eye.R")})
    return eyes, cap, place, worn_place


def face_classes(mesh):
    values = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.attributes[CLASS_ATTRIBUTE].data.foreach_get("value", values)
    return values


def face_pieces(mesh):
    """The name of the piece each face belongs to."""
    values = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.attributes[PIECE_ATTRIBUTE].data.foreach_get("value", values)
    return [PIECE_NAMES[value] for value in values]


def neck_hole(obj):
    """The vertices round the opening in the underside of the head, which the body's neck comes up through."""
    mesh = obj.data
    pieces = face_pieces(mesh)
    head = {v for polygon in mesh.polygons if pieces[polygon.index] == HEAD for v in polygon.vertices}
    bm = bmesh.new()
    bm.from_mesh(mesh)
    rim = sorted({v.index for e in bm.edges if e.is_boundary for v in e.verts if v.index in head})
    bm.free()
    if not rim:
        raise RuntimeError("the head has no opening for the neck; the source mesh has changed")
    return rim


class _Face:
    """What a worked-out shape needs to know about the face."""

    def __init__(self, mesh, basis, deltas, scale):
        self.mesh, self.basis, self.deltas, self.scale = mesh, basis, deltas, scale
        polygon_piece = face_pieces(mesh)
        self.vertex_piece = np.empty(len(mesh.vertices), dtype=object)
        for polygon in mesh.polygons:
            for vertex in polygon.vertices:
                self.vertex_piece[vertex] = polygon_piece[polygon.index]
        mesh.calc_loop_triangles()
        head = [tri for tri in mesh.loop_triangles if polygon_piece[tri.polygon_index] == HEAD]
        from mathutils.bvhtree import BVHTree
        self.front = BVHTree.FromPolygons([tuple(v) for v in basis], [tuple(tri.vertices) for tri in head])

    def piece(self, name):
        return self.vertex_piece == name

    def side(self, side):
        return self.basis[:, 0] > 0.0 if side == L else self.basis[:, 0] < 0.0

    def eye_centre(self, side):
        points = self.basis[self.side(side) & self.piece("iris")]
        return (points.min(axis=0) + points.max(axis=0)) / 2.0

    def mouth_centre(self):
        lips = np.linalg.norm(self.deltas["vrc.v.pp"], axis=1) > 1e-6
        return (self.basis[lips].min(axis=0) + self.basis[lips].max(axis=0)) / 2.0

    def on_front(self, x, z):
        """The point of the head's surface that is seen at (x, z) from straight ahead."""
        hit = self.front.ray_cast(Vector((x, self.basis[:, 1].min() - 0.1, z)), Vector((0.0, 1.0, 0.0)), 1.0)
        if hit[0] is None:
            raise RuntimeError(f"face: nothing at ({x:.3f}, {z:.3f}) on the front of the head")
        return np.array(hit[0])


def _masks(basis, deltas, blend_width, scale):
    """How much of a shape each vertex takes for the regions a recipe can name."""
    left = common.smoothstep(-blend_width, blend_width, basis[:, 0])
    # The mouth is a drawn line: two rows of vertices a couple of millimetres apart. Closing the
    # lips moves the upper row down and the lower row up, which tells them apart exactly; what
    # is around them goes by which side of the line it is on.
    press = deltas["vrc.v.pp"]
    upper_lip, lower_lip = press[:, 2] < -1e-6, press[:, 2] > 1e-6
    if not upper_lip.any() or not lower_lip.any():
        raise RuntimeError("face: could not tell the lips apart; the source mesh has changed")
    line = (basis[upper_lip][:, 2].mean() + basis[lower_lip][:, 2].mean()) / 2.0
    edge = 0.0003 * scale
    upper = common.smoothstep(line - edge, line + edge, basis[:, 2])
    upper[upper_lip], upper[lower_lip] = 1.0, 0.0
    return {L: left, R: 1.0 - left, UP: upper, LO: 1.0 - upper}


def rebuild_shape_keys(obj, wanted, blend_width, scale):
    """Replaces the source's shape keys with the spec's names. Returns the names that have no recipe."""
    mesh = obj.data
    blocks = mesh.shape_keys.key_blocks
    basis = common.key_coords(blocks[0])
    deltas = {block.name: common.key_coords(block) - basis for block in blocks[1:]}
    masks = _masks(basis, deltas, blend_width, scale)
    face = _Face(mesh, basis, deltas, scale)

    def mix(parts, regions):
        delta = np.zeros_like(basis)
        for source, weight in parts.items():
            if source not in deltas:
                raise RuntimeError(f"recipe for {name!r} names a source shape the face does not have: {source!r}")
            delta += deltas[source] * weight
        for region in regions:
            delta *= masks[region][:, None]
        return delta

    built, missing = {}, []
    for name in wanted:
        recipe = RECIPES.get(name)
        if recipe is None:
            missing.append(name)
            continue
        if callable(recipe):
            built[name] = recipe(face)
            continue
        delta = np.zeros_like(basis)
        for part in recipe if isinstance(recipe, list) else [recipe]:
            delta += mix(part[0], part[1:]) if isinstance(part, tuple) else mix(part, ())
        built[name] = delta

    # The source says left and right as the character's own; a recipe that got them wrong would cross the face.
    for name, sign in (("EyeClosedLeft", 1.0), ("EyeClosedRight", -1.0), ("JawLeft", 1.0), ("JawRight", -1.0)):
        if name not in built:
            continue
        delta = built[name]
        moved = np.linalg.norm(delta, axis=1) > 1e-6
        measure = delta[moved][:, 0].mean() if name.startswith("Jaw") else basis[moved][:, 0].mean()
        if measure * sign <= 0.0:
            raise RuntimeError(f"face: {name} moves the other side of the face")

    obj.shape_key_clear()
    obj.shape_key_add(name="Basis", from_mix=False)
    for name, delta in built.items():
        block = obj.shape_key_add(name=name, from_mix=False)
        common.set_key_coords(block, basis + delta)
        block.value = 0.0
        if block.name != name:
            raise RuntimeError(f"Blender renamed shape key {name!r} to {block.name!r}")
    return missing


def add_key(obj, name, delta):
    """Adds or replaces one shape key given as offsets from the basis."""
    blocks = obj.data.shape_keys.key_blocks
    basis = common.key_coords(blocks["Basis"])
    block = blocks.get(name) or obj.shape_key_add(name=name, from_mix=False)
    common.set_key_coords(block, basis + delta)
    block.value = 0.0
