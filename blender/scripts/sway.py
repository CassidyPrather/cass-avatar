"""Poses every PhysBone chain as far as its limit lets it go, blown each way, and shows and counts what it then goes through.

    blender -b --factory-startup blender/cass.blend --python blender/scripts/sway.py -- --out DIR [--size N] [--tiles ID=1,...]

PhysBones cannot be run outside VRChat. What can be known beforehand is the
worst they can do: a chain that lags behind a wearer running flat out, or is
thrown by a turn of the head, comes to rest against its angle limit. This
script holds every bone of every chain listed in Spec/physics.json at that
limit, leant the way the spec leans it, blown towards the back, the front,
the left and the right in turn (running forwards, backwards and to each
side), and for each:

- renders the figure from the front, the side and the back (`sway_<way>_<view>.png`);
- counts the vertices of the chains' meshes that are then inside the head,
  the body or a garment by more than DEEP, and how deep the deepest is.

The count at rest is printed first. What matters is how much worse a
direction is than rest: Cor's hair lies on the head and its ends on the
chest, so some of it is inside something as it rests.

It is not a simulation: colliders are not applied, so where a chain has
one (skeleton.json) the game stops it sooner than the picture shows.
"""

import sys
import pathlib

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import argparse
import json
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import cass_spec
import preview

WAYS = {"rest": None, "back": Vector((0.0, 1.0, 0.0)), "forward": Vector((0.0, -1.0, 0.0)),
        "left": Vector((1.0, 0.0, 0.0)), "right": Vector((-1.0, 0.0, 0.0))}
VIEWS = {"front": Vector((0.0, -1.0, 0.12)), "side": Vector((1.0, 0.0, 0.08)), "back": Vector((0.0, 1.0, 0.12))}
# A chain that is blown does not stand straight out: it hangs between the way it is blown and down.
DROOP = 0.35
DEEP = 0.004
# What a chain may not go through, and the meshes that are chains.
SOLID = ("Body", "Skin", "Outfit_Sweater", "Outfit_Vest", "Outfit_Skirt", "Outfit_Boots")
SWUNG = ("Hair", "Ears", "Tail")


def physics():
    return {name: entry for name, entry in json.loads((cass_spec.SPEC_DIR / "physics.json").read_text(encoding="utf-8")).items()
            if not name.startswith("$")}


def chains(armature, skeleton, spec):
    """(settings, bones from the first that swings down to the tip) for every chain the spec gives numbers for."""
    found = []
    for entry in skeleton["extra"]:
        kind = entry.get("physics")
        if kind not in spec or entry["name"] not in armature.pose.bones:
            continue
        root = armature.pose.bones[entry["name"]]
        # A root with several children does not swing itself; each child is a chain of its own.
        starts = list(root.children) if len(root.children) > 1 else [root]
        for start in starts:
            bones, bone = [], start
            while bone is not None:
                bones.append(bone)
                bone = bone.children[0] if bone.children else None
            found.append((spec[kind], bones))
    return found


def blow(armature, found, way):
    for pose_bone in armature.pose.bones:
        pose_bone.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    if way is None:
        return
    wanted = (way + Vector((0.0, 0.0, -DROOP))).normalized()
    for settings, bones in found:
        for number, bone in enumerate(bones):
            if "tip" in settings and number == len(bones) - 1 and not bones[0].name.startswith(tuple(settings["tip"]["chains"])):
                continue  # VRChat leaves the last bone as it rests unless the PhysBone is told its length.
            share = number / (len(bones) - 1) if len(bones) > 1 else 0.0
            limit = math.radians(settings["maxAngle"] * (1.0 + (settings.get("tipAngle", 1.0) - 1.0) * share))
            # Where the bone points if physics leaves it alone: as it rests on its parent, carried with the parent.
            parent = bone.parent
            carried = parent.matrix @ parent.bone.matrix_local.inverted() @ bone.bone.matrix_local
            axis = carried.to_3x3() @ (Matrix.Rotation(math.radians(settings.get("lean", 0.0)), 3, "X") @ Vector((0.0, 1.0, 0.0)))
            rest = carried.to_3x3() @ Vector((0.0, 1.0, 0.0))
            # The nearest the limit lets it come to the way it is blown.
            off = axis.angle(wanted)
            target = wanted if off <= limit else axis.slerp(wanted, limit / off) if hasattr(axis, "slerp") else wanted
            turn = rest.rotation_difference(target).to_matrix().to_4x4()
            pivot = Matrix.Translation(carried.translation)
            bone.matrix = pivot @ turn @ pivot.inverted() @ carried
            bpy.context.view_layer.update()


def solid_trees():
    depsgraph = bpy.context.evaluated_depsgraph_get()
    trees = []
    for name in SOLID:
        obj = bpy.data.objects.get(name)
        if obj is None or len(obj.data.polygons) == 0:
            continue
        mesh = obj.evaluated_get(depsgraph).to_mesh()
        mesh.calc_loop_triangles()
        trees.append((name, BVHTree.FromPolygons([tuple(v.co) for v in mesh.vertices], [tuple(t.vertices) for t in mesh.loop_triangles])))
    return trees


def inside(trees, swinging):
    """Per swung mesh: how many of its swinging vertices are inside something solid, and the deepest."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    out = {}
    for name, chosen in swinging.items():
        mesh = bpy.data.objects[name].evaluated_get(depsgraph).to_mesh()
        count, deepest, where = 0, 0.0, ""
        for index in chosen:
            point = mesh.vertices[index].co
            for solid, tree in trees:
                location, normal, _face, distance = tree.find_nearest(point, 0.08)
                if location is None:
                    continue
                depth = -(point - location).dot(normal)
                if depth > DEEP and distance > DEEP:
                    count += 1
                    if depth > deepest:
                        deepest, where = depth, solid
                    break
        out[name] = (count, deepest, where)
    return out


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="sway.py", description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--out", required=True)
    parser.add_argument("--size", type=int, default=800)
    parser.add_argument("--tiles", default="")
    parser.add_argument("--ways", default=",".join(WAYS))
    args = parser.parse_args(argv)
    out = pathlib.Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    skeleton = cass_spec.load_skeleton()
    armature = next(obj for obj in preview.export_objects() if obj.type == "ARMATURE")
    preview.apply_discards(False, args.tiles)
    camera = preview.setup_render(args.size)
    found = chains(armature, skeleton, physics())
    moving = {bone.name for _settings, bones in found for bone in bones}
    swinging = {}
    for name in SWUNG:
        obj = bpy.data.objects.get(name)
        if obj is None:
            continue
        groups = {group.index for group in obj.vertex_groups if group.name in moving}
        swinging[name] = [v.index for v in obj.data.vertices if any(e.group in groups and e.weight > 0.3 for e in v.groups)]

    head = armature.data.bones[skeleton["humanoid"]["Head"]].head_local
    worst = {}
    for way in filter(None, args.ways.split(",")):
        blow(armature, found, WAYS[way])
        counts = inside(solid_trees(), swinging)
        worst[way] = counts
        print(f"sway: {way:8s} " + "; ".join(f"{name} {count} inside" + (f" (deepest {deep * 1000:.0f} mm, in {where})" if count else "")
                                             for name, (count, deep, where) in counts.items()))
        for view, direction in VIEWS.items():
            preview.aim(camera, direction, Vector((0.0, 0.0, head.z - 0.02)), 1.05, 1.0, args.size)
            preview.render(out / f"sway_{way}_{view}.png")
        if "Tail" in swinging and way != "rest":
            hips = armature.data.bones[skeleton["humanoid"]["Hips"]].head_local
            preview.aim(camera, Vector((1.0, 0.6, 0.1)), Vector((0.0, 0.05, hips.z)), 0.7, 1.0, args.size)
            preview.render(out / f"sway_{way}_tail.png")
    blow(armature, found, None)


if __name__ == "__main__":
    main()
