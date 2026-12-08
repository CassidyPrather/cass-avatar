"""The hair: Akane's own, and long lengths that can take the place of its short ones.

The hair is the hair of Akayama Minto's Akane as it comes
(blender/sources/akane-hair.blend): the fringe, the locks at the sides, the
back with its layers and the tuft on top, together with the cap of scalp
that the face is cut loose from. It is recoloured flat, the outside in the
hair colour and the underside and the under-layer in the inner layer's
colour (the reference's is a stark blue, which is not worn for now: the
palette says), set on the head with the face, and fitted to the hat and
to the clothes. The lite level is the same mesh decimated.

Some of its tips fade to another colour (`hair-tip`): the ends of some
locks, found as the sharp low points of the mesh, and of some points of
the long hair's hem. The fade is a strip of the atlas from the one colour
to the other (atlas.TIP_RAMP), and a vertex is as far up it as it is near
such a tip.

Akane's hair is short: it ends above the shoulders. Its lengths, everything
of the back below the mouth, are on the `hair.short` tile and the rest is
on `always`. The long hair is modelled here and is on `hair.long`: curtains
of hair that come out from under the short hair where its lengths were and
hang to the middle of the back. They are not separate locks, which cut
through one another wherever they overlap, but sheets, corrugated into
locks and cut into points along the hem, with the inner layer as the
inside face. Long hair has to pass the shoulders, so there are three: one
falls down the back and one forward over each side of the chest. The two
tiles are alternatives; only one is meant to be shown at a time.

The face is small and Akane's hair stands well off it. The curtains are
therefore not hung from the face's own skull but from the larger one that
all head-wear shares (`worn_place` in the build), which is nearer the size
of the hair they come out of.

Physics: four chains under `HairRoot` (`HairSide`, three bones, and
`HairBack`, four, on each side). The curtains are weighted to them by where
they are round the head and how low; so are the parts of Akane's hair that
its own skeleton lets swing (its back and the long locks beside the face),
which end on the third bone of each chain. The fringe, the scalp and the
tuft follow the head.
"""

import heapq
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import cass_spec

from . import atlas, common, face, rig
from .common import smoothstep

STRAND_OFFSET = 0.016

# The curtains start this far round from straight ahead, just in front of the ears, on each side.
CURTAIN_FRONT = 62.0
# Each length: how far below the skull centre the tips hang, how many waves the hair makes on
# the way down and how far they swing it (degrees round the head), how far the tips flick out,
# how deeply the hem is cut into points, and its curtains: (from, to) in degrees round the
# head, clockwise seen from above from straight ahead, the number of points along the hem,
# and where the curtain goes.
LENGTHS = {
    "long": {"tile": "hair.long", "length": 0.495, "waves": 1.9, "swing": 7.0, "flick": 0.030, "notch": 0.16,
             "rows": {"full": 13, "lite": 5},
             "curtains": ((CURTAIN_FRONT, 114.0, 3, "chest"), (114.0, 246.0, 6, "back"),
                          (246.0, 360.0 - CURTAIN_FRONT, 3, "chest"))},
}
CURTAIN_THICKNESS = 0.013
CURTAIN_TOP = -0.110      # the height, from the skull centre, that the curtains hang from: just above the short hair's lengths
CURTAIN_UNDER = 0.018     # how far inside the short hair the curtains are there
CORRUGATION = 0.007       # how far the middle of each lock stands out from the grooves between them
BODY_CLEARANCE = 0.016

# The chains: the bearing of each joint and its height from the skull centre.
BONES = {
    "Side": ((82.0, -0.060), (82.0, -0.150), (72.0, -0.235), (60.0, -0.345)),
    "Back": ((150.0, -0.060), (150.0, -0.150), (150.0, -0.235), (152.0, -0.350), (155.0, -0.480)),
}
BONE_REACH = 0.135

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
# The swatches the short hair is coloured in. The tuft on top stands alone against the sky, and its
# underside is seen from behind: it takes the hair's shade there, not the inner layer's colour.
SOURCE_SWATCHES = ("hair", "hair-inner", "hair-shade")
SOURCE_TUFT_UNDERSIDE = "hair-shade"
# How much of the short hair's triangles each level keeps. The full level keeps them all. (It
# gave up an eighth for a while so that cass-shuffle, which carries two guests besides, stayed
# under VRChat's 70,000 for Medium on PC. That variant makes room at its own expense now:
# `liteParts` in Spec/variants.json.)
SOURCE_KEEP = {"full": 1.0, "lite": 0.32}
# Below this height from the skull centre the back of the short hair is its lengths, which the long hair replaces.
SOURCE_LENGTHS_BELOW = -0.124
# The short hair is drawn up below the cheeks: under SOURCE_DRAWN_FROM from the skull centre,
# every height is kept SOURCE_DRAWN times. It was drawn to end on the shoulders of a head its
# own size. This one is worn bigger (WORN_SCALE in build_cass.py), which put its ends three or
# four centimetres inside the shoulders; drawn up, they rest on them again. Every lock is moved
# the same way, so they stay whole.
SOURCE_DRAWN_FROM = -0.06
SOURCE_DRAWN = 0.85

# The tips that fade to the tips' colour. A tip of the short hair is a vertex lower than all its
# neighbours where the mesh comes to a point: the angles of the faces round it add up to less
# than TIP_SHARP degrees (360 is flat). How many of the tips fade, of the short hair's and of
# the points of the long hair's hem; how far up the lock from the tip the fade reaches, in
# metres along the mesh, at least and at most; how far up a long curtain (as a part of its
# length) the fade starts; and how the fade eases in: over 1, most of its reach is faint.
TIP_SHARP = 230.0
TIP_SHARE = 0.6
TIP_REACH = (0.035, 0.070)
TIP_LONG_FROM = 0.70
TIP_EASE = 1.4


def _direction(azimuth):
    a = math.radians(azimuth)
    return np.array((math.sin(a), -math.cos(a), 0.0))


class Skull:
    """Distances from the skull's centre to the head's surface."""

    def __init__(self, head, centre, moved=None):
        """`moved` is a matrix the head is measured through, for a skull other than the face's own."""
        self.centre = np.asarray(centre, dtype=np.float64)
        mesh = head.data
        mesh.calc_loop_triangles()
        pieces = face.face_pieces(mesh)
        triangles = [tuple(tri.vertices) for tri in mesh.loop_triangles if pieces[tri.polygon_index] == face.HEAD]
        co = [vertex.co.copy() if moved is None else moved @ vertex.co for vertex in mesh.vertices]
        self.tree = BVHTree.FromPolygons([tuple(point) for point in co], triangles)

    def radius(self, direction):
        direction = np.asarray(direction, dtype=np.float64)
        direction = direction / np.linalg.norm(direction)
        hit = self.tree.ray_cast(Vector(self.centre + direction * 0.4), Vector(-direction), 0.4)
        return 0.4 - hit[3] if hit[0] is not None else 0.0

    def on_surface(self, direction, clearance):
        direction = np.asarray(direction, dtype=np.float64)
        direction = direction / np.linalg.norm(direction)
        return direction * (self.radius(direction) + clearance)


def skull_centre(armature):
    joint = np.array(rig.head_of(armature, "Head"))
    crown = rig.tail_of(armature, "Head").z
    return np.array((0.0, joint[1] - 0.016, joint[2] + (crown - joint[2]) * 0.51))


def _clear_body(point, centre, body, clearance):
    """Moves a point (relative to `centre`) out of the body and its clothes, to `clearance` off them."""
    world = np.array(point, dtype=np.float64) + centre
    for tree in body:
        location, normal, _index, _distance = tree.find_nearest(Vector(world), 0.25)
        if location is None:
            continue
        height = (Vector(world) - location).dot(normal)
        if height < clearance:
            # Sideways only, so the hair keeps its length.
            push = np.array(normal) * (clearance - height)
            push[2] = 0.0
            world = world + push * 1.2
    return world - centre


def _tips(mesh, eligible, rng):
    """How far towards its tips' colour each vertex of the short hair is, 0 to 1. `eligible` says which vertices may be a tip."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    amount = np.zeros(len(bm.verts))
    found = 0
    for vertex in bm.verts:
        if not eligible[vertex.index] or vertex.is_boundary or len(vertex.link_faces) < 3:
            continue
        if any(edge.other_vert(vertex).co.z <= vertex.co.z for edge in vertex.link_edges):
            continue
        if sum(loop.calc_angle() for loop in vertex.link_loops) > math.radians(TIP_SHARP):
            continue
        found += 1
        reach = TIP_REACH[0] + (TIP_REACH[1] - TIP_REACH[0]) * rng.random()
        if rng.random() > TIP_SHARE:
            continue
        # Up the lock from the tip, as far as the fade reaches, by the mesh's own edges.
        best = {vertex.index: 0.0}
        heap = [(0.0, vertex.index)]
        while heap:
            distance, index = heapq.heappop(heap)
            if distance > best.get(index, math.inf):
                continue
            amount[index] = max(amount[index], (1.0 - distance / reach) ** TIP_EASE)
            for edge in bm.verts[index].link_edges:
                other = edge.other_vert(bm.verts[index])
                further = distance + edge.calc_length()
                if further < reach and further < best.get(other.index, math.inf):
                    best[other.index] = further
                    heapq.heappush(heap, (further, other.index))
    bm.free()
    print(f"hair: {found} tips of the short hair, and {int((amount >= 1.0).sum())} of them fade")
    return amount


def _tint_tips(mesh, amount, palette):
    """Moves the faces in the hair's colour whose vertices are some way to a tip's colour (`amount`, per vertex) onto the fade."""
    uv = common.get_uv(mesh, cass_spec.UV_PALETTE)
    hair = np.array(palette["hair"])
    for polygon in mesh.polygons:
        near = [amount[v] for v in polygon.vertices]
        if max(near) > 1e-3 and np.abs(uv[polygon.loop_start] - hair).max() < 1e-5:
            uv[polygon.loop_start:polygon.loop_start + polygon.loop_total] = [atlas.tip_uv(a) for a in near]
    common.set_uv(mesh, cass_spec.UV_PALETTE, uv)


def _curtain(part, skull, level, spec, start, end, teeth, course, body, cover, rng):
    """One sheet of hanging hair between two bearings. Returns the bearing of each vertex it adds, and how far to its tips' colour each is."""
    full = level == "full"
    per_tooth = 6 if full else 2
    columns = teeth * per_tooth + 1
    rows = spec["rows"][level]
    bearings = np.linspace(start, end, columns)

    # The skull's outline at ear height, evened out round the head.
    # It has to pass outside them, so the widest point between the temple and the jaw counts,
    # and what its neighbours measure counts for each bearing too.
    measured = np.array([max(np.linalg.norm(skull.on_surface(_direction(b) + np.array((0.0, 0.0, tilt)), STRAND_OFFSET)[:2])
                             for tilt in (0.05, -0.12, -0.28, -0.45)) for b in bearings])
    spread = 2 if full else 1
    reach = np.array([measured[max(0, i - spread):i + spread + 1].max() for i in range(columns)])
    for _ in range(2 if full else 1):
        reach[1:-1] = (reach[:-2] + 2.0 * reach[1:-1] + reach[2:]) / 4.0
    # A coarse curtain is flat between its few columns, and passes inside what a round one clears.
    reach = np.maximum(reach, measured) + (0.0 if full else 0.007)
    # They come out from under the short hair, so they start inside it wherever it is narrower than the skull allows.
    for column, bearing in enumerate(bearings):
        outward = _direction(bearing)
        origin = skull.centre + outward * 0.5 + np.array((0.0, 0.0, CURTAIN_TOP + 0.012))
        hit = cover.ray_cast(Vector(origin), Vector(-outward), 0.5)
        if hit[0] is not None:
            reach[column] = min(reach[column], 0.5 - hit[3] - CURTAIN_UNDER)
    reach[1:-1] = np.minimum(reach[1:-1], (reach[:-2] + 2.0 * reach[1:-1] + reach[2:]) / 4.0)

    # Rows of points, top to hem. The top row is out of sight under the short hair.
    outer = [[np.array((*(_direction(b)[:2] * r), CURTAIN_TOP)) for b, r in zip(bearings, reach)]]
    hanging = 0
    # Which of the hem's points fade to the tips' colour. A column between two points is of both.
    fades = rng.random(teeth) < TIP_SHARE
    fading = [float(fades[min(column // per_tooth, teeth - 1)] or (column % per_tooth == 0 and column and fades[column // per_tooth - 1]))
              for column in range(columns)]

    for row in range(1, rows + 1):
        f = row / rows
        ring = []
        for column, (bearing, radius) in enumerate(zip(bearings, reach)):
            tooth = column // per_tooth
            # 0 in the middle of a lock, 1 in the groove between two.
            groove = abs(2.0 * ((column % per_tooth) / per_tooth) - 1.0)
            length = spec["length"] * (1.0 + 0.05 * math.sin(tooth * 2.4 + start)) * (1.0 - spec["notch"] * groove ** 0.7)
            if course == "chest":
                length *= 0.86
            z = CURTAIN_TOP - (length + CURTAIN_TOP) * f
            # Waves: the whole curtain swings a little one way and then the other on its way down.
            swing = spec["swing"] * math.sin(2.0 * math.pi * spec["waves"] * f + math.radians(bearing) * 1.3) * min(1.0, f * 2.5)
            turned = bearing
            if course == "chest":
                # Round to the front of the shoulder, to fall on the chest.
                side = 1.0 if bearing < 180.0 else -1.0
                home = bearing if side > 0 else 360.0 - bearing
                goal = home * 0.45 + 26.0
                # The curtains part below the ear and are apart by the shoulder.
                turned = home + (goal - home) * float(smoothstep(0.17, 0.46, f))
                turned = turned if side > 0 else 360.0 - turned
                radius = radius * (1.0 - 0.06 * float(smoothstep(0.1, 0.5, f)))
            elif course == "back":
                # Behind the shoulders, spreading as it falls.
                goal = 180.0 + (bearing - 180.0) * 0.80
                goal = min(max(goal, 126.0), 234.0)
                turned = bearing + (goal - bearing) * float(smoothstep(0.17, 0.46, f))
                radius = radius * (1.0 + 0.30 * f)
            tip = float(smoothstep(0.72, 1.0, f))
            radius += CORRUGATION * (1.0 - 2.0 * groove) * min(1.0, f * 2.0 + 0.25)
            radius += spec["flick"] * tip ** 1.6 * (1.0 - 0.6 * groove)
            direction = _direction(turned + swing)
            point = np.array((direction[0] * radius, direction[1] * radius, z + 0.012 * tip ** 2))
            if body is not None:
                point = _clear_body(point, skull.centre, body, BODY_CLEARANCE)
            ring.append(point)
        outer.append(ring)

    # The inside face, in the inner colour: the same sheet a thickness nearer the head, thinning to nothing at the hem.
    inner = []
    for row in range(hanging, len(outer) - 1):
        f = (row - hanging) / rows
        thickness = CURTAIN_THICKNESS * (1.0 - 0.75 * f)
        ring = []
        for point in outer[row]:
            flat = np.array((point[0], point[1], 0.0))
            inward = point - flat / max(np.linalg.norm(flat), 1e-9) * thickness
            if body is not None and row > hanging:
                inward = _clear_body(inward, skull.centre, body, 0.004)
            ring.append(inward)
        inner.append(ring)

    first = len(part.co)
    centre = skull.centre
    outer_ids = [part.verts([centre + q for q in ring]) for ring in outer]
    inner_ids = [part.verts([centre + q for q in ring]) for ring in inner] + [outer_ids[-1]]
    tile = spec["tile"]
    part.loft(outer_ids, "hair", closed=False, tile=tile)
    part.loft(inner_ids, "hair-inner", closed=False, flip=True, tile=tile)
    # Its two edges, where it has a thickness.
    for column, flip in ((0, True), (columns - 1, False)):
        for row in range(len(inner_ids) - 1):
            quad = (outer_ids[hanging + row][column], outer_ids[hanging + row + 1][column],
                    inner_ids[row + 1][column], inner_ids[row][column])
            if len(set(quad)) == 4:
                part.face(quad[::-1] if flip else quad, "hair-shade", tile)
            else:
                part.face(tuple(dict.fromkeys(quad[::-1] if flip else quad)), "hair-shade", tile)
    per_vertex = [float(b) for _ring in outer for b in bearings] + [float(b) for _ring in inner for b in bearings]
    if len(per_vertex) != len(part.co) - first:
        raise RuntimeError("hair: a curtain's vertices and bearings are out of step")
    tips = [fade * float(smoothstep(TIP_LONG_FROM, 1.0, row / rows)) ** TIP_EASE for row in range(len(outer)) for fade in fading]
    return per_vertex, tips + [0.0] * (len(per_vertex) - len(tips))


def bone_table(armature):
    """The hair bones as rig.add_bones rows: HairRoot under Head, then the chains."""
    centre = skull_centre(armature)
    rows = [("HairRoot", centre, centre + (0.0, 0.0, 0.05), "Head", (0.0, -1.0, 0.0))]
    for stem, joints in BONES.items():
        for side, sign in (("L", 1.0), ("R", -1.0)):
            places = [centre + _direction(azimuth) * (sign, 1.0, 1.0) * BONE_REACH + (0.0, 0.0, z) for azimuth, z in joints]
            roll = tuple(-_direction(joints[0][0]) * (sign, 1.0, 1.0))
            for number in range(1, len(joints)):
                parent = "HairRoot" if number == 1 else f"Hair{stem}{number - 1}.{side}"
                rows.append((f"Hair{stem}{number}.{side}", places[number - 1], places[number], parent, roll))
    return rows


def _weights(co, centre, owners, swinging=None):
    """Hair weights: the head above the ears, and below them the chains nearest the vertex's place round the head.

    `owners` holds, per vertex, its bearing round the head as the hair grows
    (not where a long curtain has since swung it to), or None for the cap
    and the fringe. `swinging`, where given, says per vertex how much of it
    the chains carry, instead of that going by height.
    """
    relative = co - centre
    table = {"Head": np.ones(len(co))}
    for stem, joints in BONES.items():
        for side in "LR":
            for number in range(1, len(joints)):
                table[f"Hair{stem}{number}.{side}"] = np.zeros(len(co))
    for index, bearing in enumerate(owners):
        if bearing is None:
            continue
        z = relative[index, 2]
        # Left and right meet down the middle of the back across a blend, so the curtain does not tear there.
        left = float(smoothstep(200.0, 160.0, bearing))
        from_front = bearing if bearing <= 180.0 else 360.0 - bearing
        back = float(smoothstep(108.0, 124.0, from_front))
        hanging = 1.0 - float(smoothstep(BONES["Side"][0][1] - 0.035, BONES["Side"][0][1] + 0.025, z))
        if swinging is not None:
            hanging = float(swinging[index])
        table["Head"][index] = 1.0 - hanging
        for stem, share in (("Side", 1.0 - back), ("Back", back)):
            if share <= 0.0:
                continue
            joints = BONES[stem]
            count = len(joints) - 1
            # Each bone takes over from the one above it across a short blend round its joint.
            take = [1.0 - float(smoothstep(joints[k][1] - 0.03, joints[k][1] + 0.03, z)) for k in range(1, count)]
            carried = hanging * share
            for number in range(1, count + 1):
                passed = take[number - 1] if number <= len(take) else 0.0
                for side, part in (("L", left), ("R", 1.0 - left)):
                    table[f"Hair{stem}{number}.{side}"][index] += carried * (1.0 - passed) * part
                carried *= passed
    return table


def _source_hair(ctx, centre):
    """Akane's hair as an object of its own: placed, thinned for the level, coloured and weighted.

    Its lengths are drawn up to end on the shoulders (SOURCE_DRAWN), and
    beyond that it is not kept clear of them. Moved out of the clothes
    vertex by vertex, as the long hair's sheets are, its locks came apart
    in shards that lay on the shoulders and stuck through the neckerchief;
    moved all together, it meets the cloth along one smooth line.
    """
    level = ctx["level"]
    objects = common.append_objects(SOURCE, list(SOURCE_MESHES) + ["akane-hair-armature"])
    place = ctx["hair_place"]
    co, faces, swatches, swing, back, tipped = [], [], [], [], [], []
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
            # and paints some whole locks dark, which in this hair's two colours would be a blue
            # hem and blue locks.
            middle = sum((co[first + v] for v in polygon.vertices), Vector()) / len(polygon.vertices)
            under = (uv[polygon.loop_start:polygon.loop_start + polygon.loop_total, 1].mean() < SOURCE_UNDERSIDE_V
                     and (name.endswith("ahoge") or polygon.normal.dot(middle - Vector(centre)) < 0.0)
                     and middle.z < centre[2] + SOURCE_UNDERSIDE_BELOW)
            swatches.append(SOURCE_SWATCHES.index(SOURCE_TUFT_UNDERSIDE if under and name.endswith("ahoge") else
                                                  "hair-inner" if under else "hair"))
        table = common.weights_of(obj)
        swing.extend(sum((values for group, values in table.items() if group.startswith(SOURCE_SWINGING)), np.zeros(len(mesh.vertices))))
        back.extend([1.0 if name.endswith("back") else 0.0] * len(mesh.vertices))
        tipped.extend([not name.endswith("ahoge")] * len(mesh.vertices))
    scalp_co, scalp_faces = ctx["scalp"]
    first = len(co)
    co.extend(Vector(point) for point in scalp_co)
    faces.extend(tuple(first + v for v in corners) for corners in scalp_faces)
    swatches.extend([SOURCE_SWATCHES.index("hair")] * len(scalp_faces))
    swing.extend([0.0] * len(scalp_co))
    back.extend([0.0] * len(scalp_co))
    tipped.extend([False] * len(scalp_co))
    for obj in objects.values():
        data = obj.data
        bpy.data.objects.remove(obj)
        if data.users == 0:
            (bpy.data.armatures if isinstance(data, bpy.types.Armature) else bpy.data.meshes).remove(data)

    # A scratch mesh carries which colour a face is (as its material slot), and how much a vertex
    # swings, whether it is of the back and how near a fading tip it is (as vertex groups),
    # through the thinning.
    mesh = bpy.data.meshes.new("HairShort")
    mesh.from_pydata([tuple(point) for point in co], [], faces)
    mesh.update()
    for _ in SOURCE_SWATCHES:
        mesh.materials.append(None)
    mesh.polygons.foreach_set("material_index", swatches)
    obj = bpy.data.objects.new("HairShort", mesh)
    ctx["collection"].objects.link(obj)
    for name, values in (("swing", swing), ("back", back), ("tip", _tips(mesh, tipped, np.random.default_rng(402)))):
        group = obj.vertex_groups.new(name=name)
        for index, value in enumerate(values):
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
    swinging, of_back, to_tip = np.zeros(len(mesh.vertices)), np.zeros(len(mesh.vertices)), np.zeros(len(mesh.vertices))
    for vertex in mesh.vertices:
        for element in vertex.groups:
            (swinging, of_back, to_tip)[element.group][vertex.index] = element.weight
    swatches = [SOURCE_SWATCHES[polygon.material_index] for polygon in mesh.polygons]
    obj.vertex_groups.clear()
    bpy.data.objects.remove(obj)

    # How the hat presses it down is a shape key, added once the mesh is an object.
    from . import hat
    fitted = np.array(common.coords(mesh))

    relative = fitted - centre
    bearings = np.degrees(np.arctan2(relative[:, 0], -relative[:, 1])) % 360.0
    owners = [float(bearing) if amount > 1e-4 else None for bearing, amount in zip(bearings, swinging)]
    tile_ids = ["hair.short" if all(of_back[v] > 0.5 for v in polygon.vertices)
                and np.mean([relative[v, 2] for v in polygon.vertices]) < SOURCE_LENGTHS_BELOW else "always" for polygon in mesh.polygons]
    obj = common.finish_object(mesh, "HairShort", ctx["collection"], ctx["armature"], ctx["material"], ctx["palette"], ctx["tiles"],
                               swatches, tile_ids, sharp_angle=40.0)
    _tint_tips(mesh, to_tip, ctx["palette"])
    common.set_weights(obj, _weights(fitted, centre, owners, swinging))
    common.add_shape(obj, hat.HAIR_SHAPE, hat.tuck(fitted, centre))
    print(f"hair: Akane's hair, {common.triangle_count(mesh)} triangles of {before}, {tile_ids.count('hair.short')} faces of them its lengths")
    return obj


def build_hair(ctx):
    armature, level = ctx["armature"], ctx["level"]
    centre = skull_centre(armature)
    # The long hair hangs from the skull that head-wear shares, not from the face's own.
    skull = Skull(ctx["head"], centre, ctx["worn_place"] @ ctx["hair_place"].inverted())
    rig.add_bones(armature, bone_table(armature))
    # What hair has to hang clear of: the body, and the sweater over it.
    body = [common.bvh_of(ctx["skin"])] + ([common.bvh_of(ctx["sweater"])] if ctx.get("sweater") is not None else [])

    short = _source_hair(ctx, centre)
    cover = common.bvh_of(short)
    part = common.Part("Hair", "hair.long")
    owners, tips = [], []
    rng = np.random.default_rng(403)
    for spec in LENGTHS.values():
        for start, end, teeth, course in spec["curtains"]:
            bearings, fade = _curtain(part, skull, level, spec, start, end, teeth, course, body, cover, rng)
            owners.extend(bearings)
            tips.extend(fade)

    obj = part.to_object(ctx["collection"], armature, ctx["material"], ctx["palette"], ctx["tiles"], sharp_angle=40.0)
    if len(owners) != len(obj.data.vertices):
        raise RuntimeError(f"hair: {len(obj.data.vertices)} vertices but {len(owners)} weights")
    _tint_tips(obj.data, tips, ctx["palette"])
    common.set_weights(obj, _weights(common.coords(obj.data), centre, owners))
    # Under the hat nothing may stand through the crown or the brim: a shape key, as for the short hair.
    from . import hat
    common.add_shape(obj, hat.HAIR_SHAPE, hat.tuck(common.coords(obj.data), centre))
    common.join(obj, short)
    return obj
