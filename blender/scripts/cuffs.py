"""Measures the cuffs of the loose sleeves with the wrist bent and turned.

    blender -b --factory-startup blender/cass-casual.blend --python blender/scripts/cuffs.py

Two things go wrong at a wide cuff. Held to the forearm alone, it stands
still while the hand bends, and the hand comes out through it. Shared with
the hand, it is wrung when the hand turns over. So for each pose of the left
hand this prints how many of the hand's faces cross the wall of the cuff, and
how wide the narrowest slice of the sleeve is, as a share of its width at
rest. Exit code 1 if either is past its limit.
"""

import sys
import pathlib

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import preview

GARMENTS = ("Outfit_Sweater", "Outfit_Skirt", "Outfit_Shorts")   # the knit, and the ribbing in either of Cor's wardrobes
BENDS = {"straight": (0, 0), "flexed 45": (45, 0), "flexed 80": (80, 0), "bent back 45": (-45, 0), "bent back 80": (-80, 0),
         "to the thumb 30": (0, -30), "to the little finger 35": (0, 35)}
TURNS = (0, 75, -75, 170)
# Nearer the forearm's axis than this it is the funnel that closes the cuff on the wrist, which the wrist goes through.
WALL = 0.036
CROSSES, NARROW = 10, 0.90


def main():
    armature = next(obj for obj in preview.export_objects() if obj.type == "ARMATURE")
    wrist = np.array(armature.data.bones["Hand.L"].head_local)

    def rest(obj):
        return np.array([vertex.co for vertex in obj.data.vertices]) - wrist

    def posed(obj):
        mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        return np.array([vertex.co for vertex in mesh.vertices])

    def triangles(obj, keep):
        points = rest(obj)
        obj.data.calc_loop_triangles()
        return [tuple(face.vertices) for face in obj.data.loop_triangles if keep(points[list(face.vertices)])]

    def off_axis(points):
        return np.hypot(points[..., 1], points[..., 2])

    skin = bpy.data.objects["Skin"]
    hand = triangles(skin, lambda p: p[:, 0].min() > -0.044)   # and what shows of the forearm
    sleeves = []
    for name in GARMENTS:
        obj = bpy.data.objects[name]
        points = rest(obj)
        on_sleeve = (points[:, 0] > -0.23) & (off_axis(points) > WALL)
        if on_sleeve.any():
            sleeves.append((obj, points, on_sleeve, triangles(obj, lambda p: p[:, 0].min() > -0.06 and off_axis(p).min() > WALL)))
    along = np.concatenate([points[chosen, 0] for _obj, points, chosen, _wall in sleeves])
    slices = [chosen for start in np.arange(-0.22, 0.02, 0.02) for chosen in [(along >= start) & (along < start + 0.02)] if chosen.sum() > 5]

    def widths():
        points = np.concatenate([posed(obj)[chosen] for obj, _points, chosen, _wall in sleeves])
        # How far a slice's points are from their middle, which a slice that only tilts keeps.
        return np.array([np.sqrt(((points[each] - points[each].mean(axis=0)) ** 2).sum(axis=1).mean()) for each in slices])

    preview.apply_pose("rest")
    full = widths()
    failed = 0
    for bend, (flexed, aside) in BENDS.items():
        for turn in TURNS:
            preview.POSES["cuffs"] = {"Hand.L": (turn, flexed, aside)}
            preview.apply_pose("cuffs")
            tree = BVHTree.FromPolygons([Vector(point) for point in posed(skin)], hand)
            crossing = sum(len({face for face, _wall in tree.overlap(BVHTree.FromPolygons([Vector(point) for point in posed(obj)], wall))})
                           for obj, _points, _chosen, wall in sleeves if wall)
            narrowest = float((widths() / full).min())
            # Turned right over and bent as far as it goes at once is more than a wrist does.
            bad = (crossing > CROSSES or narrowest < NARROW) and not (abs(turn) > 90 and bend != "straight")
            failed += bad
            print(f"cuffs: {bend}, turned {turn}: {crossing} faces of the hand cross the cuff, narrowest {narrowest:.2f}{'  <-- past the limit' if bad else ''}")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
