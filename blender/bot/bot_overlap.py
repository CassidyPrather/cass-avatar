"""Looks for faces that would flicker: two faces in one plane, facing the same way, over the same ground.

A depth buffer cannot say which of two such faces is in front, so the answer changes from pixel to
pixel and frame to frame (z-fighting). At rest a model made of boxes has none: where one box ends
the next begins. It gets them when a joint bends. Two boxes of one width, hinged about the middle of
the face they share, keep their sides in one plane however far the hinge turns, and where the boxes
then overlap, so do the sides. So the check bends the joints first.

Faces that are very nearly in one plane count too: at a degree or so apart they are closer than a
depth buffer resolves over a strip centimetres wide.

Needs bpy only in `posed` and `hinges`; `coplanar` is numpy alone. Shared by the robot's validator
and the meta figure's.
"""

import math

import numpy as np

# Faces nearer each other than this, in metres, are taken to fight. A 24-bit depth buffer with a
# near plane of 1 cm resolves about 0.6 mm at ten metres.
DISTANCE = 0.00075
# How far from parallel two faces may be and still count, in degrees.
ANGLE = 3.0
# The least ground two faces have to share, in square metres: a quarter of a square pixel of the
# model (1/128 m), which is less than the smallest fold of a bent finger.
AREA = 0.25 / (128.0 * 128.0)

# The joints, and how far a player's tracking or a hand pose turns them: (bones, [(axis, degrees)]),
# each bone about its own axes. A bone lies along its Y; for a finger X is the knuckle's axis
# (curling) and Z stands on the back of the hand (spreading). Both signs, because a mirrored bone's
# axes are mirrored too. Every group is tried on its own, both sides at once.
FINGERS = ("Thumb", "Index", "Middle", "Ring", "Little")
JOINTS = (
    ("fingers curled", tuple(f"{finger}{number}" for finger in FINGERS for number in (1, 2, 3)),
     (("X", 35.0), ("X", 80.0), ("X", -35.0), ("X", -80.0))),
    ("fingers swung", tuple(f"{finger}1" for finger in FINGERS), (("Z", 20.0), ("Z", -20.0))),
    ("hand", ("Hand",), (("X", 40.0), ("X", 80.0), ("X", -40.0), ("X", -80.0), ("Z", 40.0), ("Z", -40.0))),
    ("forearm", ("LowerArm",), (("X", 70.0), ("X", 140.0), ("X", -70.0), ("X", -140.0), ("Z", 70.0), ("Z", 140.0), ("Z", -70.0),
                                ("Z", -140.0), ("Y", 45.0), ("Y", 90.0), ("Y", -45.0), ("Y", -90.0))),
    ("shin", ("LowerLeg",), (("X", 70.0), ("X", 140.0), ("X", -70.0), ("X", -140.0), ("Y", 45.0), ("Y", -45.0))),
    ("foot", ("Foot",), (("X", 25.0), ("X", 50.0), ("X", -25.0), ("X", -50.0), ("Z", 30.0), ("Z", -30.0), ("Y", 30.0), ("Y", -30.0))),
    ("toes", ("Toes",), (("X", 25.0), ("X", 50.0), ("X", -25.0), ("X", -50.0))),
)
# Fingers brought together and apart: each first joint about Z, neighbours opposite ways, this far.
FANS = (8.0, 15.0)


def _clip(subject, a, b, c):
    """The part of a convex polygon (2D points) where a*x + b*y + c >= 0."""
    result = []
    count = len(subject)
    for index in range(count):
        p, q = subject[index], subject[(index + 1) % count]
        sp, sq = a * p[0] + b * p[1] + c, a * q[0] + b * q[1] + c
        if sp >= 0.0:
            result.append(p)
        if (sp >= 0.0) != (sq >= 0.0):
            t = sp / (sp - sq)
            result.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return result


def _area(polygon):
    total = 0.0
    for index in range(len(polygon)):
        p, q = polygon[index], polygon[(index + 1) % len(polygon)]
        total += p[0] * q[1] - q[0] * p[1]
    return abs(total) / 2.0


def coplanar(co, polygons, distance=DISTANCE, angle=ANGLE, area=AREA):
    """[(i, j, shared area)] for pairs of faces that face the same way, lie within `distance` of each
    other over at least `area` of ground, and are within `angle` degrees of parallel.

    `co` is an (n, 3) array of positions and `polygons` a list of index tuples, each a triangle or a
    flat convex polygon wound counter-clockwise seen from its front."""
    co = np.asarray(co, dtype=np.float64)
    points = [co[list(polygon)] for polygon in polygons]
    centres = np.array([p.mean(axis=0) for p in points])
    normals = np.zeros((len(points), 3))
    for index, p in enumerate(points):
        normal = np.zeros(3)
        for k in range(len(p)):  # Newell: right for any flat polygon, whichever corner it starts at
            a, b = p[k], p[(k + 1) % len(p)]
            normal += np.cross(a, b)
        length = np.linalg.norm(normal)
        normals[index] = normal / length if length > 1e-18 else 0.0
    radii = np.array([np.linalg.norm(p - c, axis=1).max() for p, c in zip(points, centres)])

    limit = math.cos(math.radians(angle))
    sine = math.sin(math.radians(angle))
    found = []
    block = 512
    for start in range(0, len(points), block):
        stop = min(len(points), start + block)
        dots = normals[start:stop] @ normals.T
        between = centres[None, :, :] - centres[start:stop, None, :]
        apart = np.linalg.norm(between, axis=2)
        off = np.abs(np.einsum("ijk,ik->ij", between, normals[start:stop]))
        near = (dots > limit) & (apart < radii[start:stop, None] + radii[None, :]) & (off < distance + radii[None, :] * sine)
        for i, j in np.argwhere(near):
            i += start
            if j <= i:
                continue
            shared = _shared(points[i], normals[i], points[j], distance)
            if shared >= area:
                found.append((int(i), int(j), shared))
    return found


def _shared(first, normal, second, distance):
    """The ground two faces share while nearer each other than `distance`, measured in the first one's plane."""
    helper = np.array([1.0, 0.0, 0.0]) if abs(normal[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(normal, helper)
    u /= np.linalg.norm(u)
    v = np.cross(normal, u)
    origin = first[0]

    def flat(p):
        return [(float((q - origin) @ u), float((q - origin) @ v)) for q in p]

    clip, subject = flat(first), flat(second)
    # Keep the part of the second face that is inside every edge of the first.
    for index in range(len(clip)):
        p, q = clip[index], clip[(index + 1) % len(clip)]
        a, b = -(q[1] - p[1]), q[0] - p[0]
        subject = _clip(subject, a, b, -(a * p[0] + b * p[1]))
        if len(subject) < 3:
            return 0.0
    # How far the second face stands off the first is linear across it: fit it to three of its corners.
    heights = [float((q - origin) @ normal) for q in second]
    corners = flat(second)
    system = np.array([[corners[k][0], corners[k][1], 1.0] for k in range(3)])
    try:
        a, b, c = np.linalg.solve(system, np.array(heights[:3]))
    except np.linalg.LinAlgError:
        return 0.0
    subject = _clip(subject, -a, -b, distance - c)
    if len(subject) >= 3:
        subject = _clip(subject, a, b, distance + c)
    return _area(subject) if len(subject) >= 3 else 0.0


def hinges(armature):
    """[(name, [(bone, axis, degrees)])]: the poses to look in. The first is the rest pose."""
    bones = armature.data.bones
    poses = [("at rest", [])]
    for group, names, turns in JOINTS:
        present = [name + side for name in names for side in (".L", ".R") if name + side in bones]
        if not present:
            continue
        for axis, degrees in turns:
            poses.append((f"{group} {degrees:+.0f} about {axis}", [(name, axis, degrees) for name in present]))
    for sign in (1.0, -1.0):
        for degrees in FANS:
            fan = [(f"{finger}1{side}", "Z", sign * degrees * (1.0 if index % 2 == 0 else -1.0))
                   for index, finger in enumerate(FINGERS) for side in (".L", ".R") if f"{finger}1{side}" in bones]
            if not fan:
                continue
            poses.append((f"fingers fanned {sign * degrees:+.0f}", fan))
            # And the same with the fingers half curled, which is how a relaxed hand is held.
            curl = [(f"{finger}{number}{side}", "X", 35.0) for finger in FINGERS for number in (2, 3) for side in (".L", ".R")
                    if f"{finger}{number}{side}" in bones]
            poses.append((f"fingers fanned {sign * degrees:+.0f} and bent", fan + curl))
    return poses


def posed(armature, body, turns):
    """The body's corners with the bones turned: each bone about one of its own axes, in degrees."""
    import bpy
    from mathutils import Matrix

    saved = [(bone, bone.matrix_basis.copy()) for bone in armature.pose.bones]
    position, armature.data.pose_position = armature.data.pose_position, "POSE"
    try:
        for bone in armature.pose.bones:
            bone.matrix_basis = Matrix.Identity(4)
        for name, axis, degrees in turns:
            armature.pose.bones[name].matrix_basis = Matrix.Rotation(math.radians(degrees), 4, axis)
        bpy.context.view_layer.update()
        evaluated = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = evaluated.to_mesh()
        co = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
        mesh.vertices.foreach_get("co", co)
        evaluated.to_mesh_clear()
        return co.reshape(-1, 3).astype(np.float64)
    finally:
        for bone, basis in saved:
            bone.matrix_basis = basis
        armature.data.pose_position = position
        bpy.context.view_layer.update()


def check(armature, body):
    """[(pose, pairs)] for every pose of `hinges` in which faces fight; `pairs` is [(i, j, area)].

    Two faces count when they are found together at rest, or in two poses or more. Faces that share
    a plane because of how a joint is made share it however far the joint turns, and every joint is
    turned at least two ways; faces that only cross each other pass through parallel once, at one
    angle, and that is a crossing, not a flicker."""
    polygons = [tuple(polygon.vertices) for polygon in body.data.polygons]
    seen, times = [], {}
    for name, turns in hinges(armature):
        pairs = coplanar(posed(armature, body, turns), polygons)
        seen.append((name, pairs))
        for i, j, _area in pairs:
            times[(i, j)] = times.get((i, j), 0) + (2 if not turns else 1)
    found = []
    for name, pairs in seen:
        kept = [pair for pair in pairs if times[(pair[0], pair[1])] >= 2]
        if kept:
            found.append((name, kept))
    return found


def describe(pairs, part, limit=5):
    """'Index1.L / Index2.L (4 pairs, 3.1 px2), ...' for a list of pairs, largest first."""
    by_parts = {}
    for i, j, area in pairs:
        key = tuple(sorted((part(i), part(j))))
        count, total = by_parts.get(key, (0, 0.0))
        by_parts[key] = (count + 1, total + area)
    ranked = sorted(by_parts.items(), key=lambda item: -item[1][1])
    text = ", ".join(f"{a} / {b} ({count} pairs, {total * 128.0 * 128.0:.1f} px2)" for (a, b), (count, total) in ranked[:limit])
    return text + (f", ... ({len(ranked)} pairs of parts in all)" if len(ranked) > limit else "")
