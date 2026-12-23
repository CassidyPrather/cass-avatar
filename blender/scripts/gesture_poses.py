"""Renders every ear and tail pose of Spec/gestures.json on a built model, bare-headed and under the hat.

    blender -b --factory-startup blender/cass.blend --python blender/scripts/gesture_poses.py -- --out DIR [--worn TILE] [--size N]

The poses are held by the animator in Unity (CassFx.PoseLayer), which turns
each bone about the avatar's own axes: [forward, out, twist] in degrees,
the turn of a bone carried by the turns of the bones under it, and moves
its joint along them where `moves` says so. This script
turns the bones the same way, so a pose that folds an ear over itself,
twists its tip or puts it through the head or the hat is seen in a picture
before it is seen in game. For each pose it writes `pose_<name>_<view>.png`,
or with `--worn outfit.default.hat` `pose_<name>_worn_<view>.png`: the hat
on, the ears moved and the shapes held as gestures.json has them while it
is worn.
"""

import sys
import pathlib

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import argparse
import math

import bpy
from mathutils import Matrix, Vector

import cass_spec
import preview


def _side(bone):
    """+1 for a bone on the figure's left (and the middle), -1 on its right."""
    return -1.0 if bone.bone.head_local.x < -1e-4 else 1.0


def _turn(bone, turn):
    """The turn about the armature's axes: tipped forward, then leant out, then twisted about the vertical."""
    forward, out, twist = turn
    side = _side(bone)
    return (Matrix.Rotation(math.radians(-twist * side), 4, "Z") @ Matrix.Rotation(math.radians(out * side), 4, "Y") @
            Matrix.Rotation(math.radians(forward), 4, "X"))


def expand(pose, bones):
    """{bone name: its three numbers}: a name without .L or .R stands for both sides, and a sided one overrides it."""
    turns = {}
    for name, turn in pose.items():
        if name in bones:
            turns[name] = turn
    for name, turn in pose.items():
        if name not in bones:
            for sided in (name + ".L", name + ".R"):
                if sided in bones and sided not in pose:
                    turns[sided] = turn
    return turns


def hold(armature, turns, moves):
    for pose_bone in armature.pose.bones:
        pose_bone.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    # Parents before children: a bone's turn is carried by the turns under it.
    carried_turn = {}
    for pose_bone in armature.pose.bones:
        if pose_bone.name not in turns and pose_bone.name not in moves and pose_bone.parent not in carried_turn:
            continue
        parent = pose_bone.parent
        carried = parent.matrix @ parent.bone.matrix_local.inverted() @ pose_bone.bone.matrix_local
        under = carried_turn.get(parent, Matrix.Identity(4))
        own = _turn(pose_bone, turns[pose_bone.name]) if pose_bone.name in turns else Matrix.Identity(4)
        out, forward, up = moves.get(pose_bone.name, (0.0, 0.0, 0.0))
        # A move is carried by the turns under the bone, as a local position is in Unity.
        shift = Matrix.Translation(under.to_3x3() @ Vector((out * _side(pose_bone), -forward, up)))
        pivot = Matrix.Translation(carried.translation)
        pose_bone.matrix = shift @ pivot @ under @ own @ under.inverted() @ pivot.inverted() @ carried
        carried_turn[pose_bone] = under @ own
        bpy.context.view_layer.update()


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="gesture_poses.py", description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--out", required=True)
    parser.add_argument("--size", type=int, default=600)
    parser.add_argument("--worn", default="", help="a tile of gestures.json's posesWhile: render the poses as held while it is worn")
    parser.add_argument("--wardrobe", default="", help="the wardrobe the open model wears, where gestures.json has poses of its own for it (inWardrobe)")
    args = parser.parse_args(argv)
    out = pathlib.Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    gestures = cass_spec.load_gestures(args.wardrobe or None)
    skeleton = cass_spec.load_skeleton()
    armature = next(obj for obj in preview.export_objects() if obj.type == "ARMATURE")
    bones = {bone.name for bone in armature.pose.bones}
    head = armature.data.bones[skeleton["humanoid"]["Head"]].head_local
    views = {"front": Vector((0.0, -1.0, 0.1)), "side": Vector((1.0, -0.25, 0.1)), "back": Vector((-0.5, 1.0, 0.25))}
    garment = args.worn or None
    if garment is not None and garment not in gestures.get("posesWhile", {}):
        raise SystemExit(f"gesture_poses: gestures.json gives no poses for {garment}")
    preview.apply_discards(False, f"{garment}=1" if garment else "")
    camera = preview.setup_render(args.size)
    # A pose the garment does not give is held under it as it is without it.
    table = {**gestures["poses"], **(gestures["posesWhile"][garment] if garment else {})}
    names = list(dict.fromkeys(["rest"] + list(table)))
    moves = {}
    if garment is not None:
        for name, move in gestures.get("movesWhile", {}).get(garment, {}).items():
            for sided in ([name] if name in bones else [name + ".L", name + ".R"]):
                moves[sided] = move
        for mesh, shapes in gestures.get("shapesWhile", {}).get(garment, {}).items():
            for shape, weight in shapes.items():
                bpy.data.objects[mesh].data.shape_keys.key_blocks[shape].value = weight / 100.0
    for name in names:
        under = gestures.get("poseMovesWhile", {}).get(garment, {})
        own = expand(under.get(name, gestures.get("moves", {}).get(name, {})), bones)
        hold(armature, expand(table.get(name, {}), bones), moves or own)
        for view, direction in views.items():
            preview.aim(camera, direction, Vector((0.0, 0.0, head.z + 0.16)), 0.75, 1.0, args.size)
            preview.render(out / f"pose_{name}{'_worn' if garment else ''}_{view}.png")
    hold(armature, {}, {})


if __name__ == "__main__":
    main()
