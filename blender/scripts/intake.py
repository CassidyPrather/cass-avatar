"""Trims the third-party source assets into the small files the build reads.

    blender -b --factory-startup --python blender/scripts/intake.py -- [--siroino ZIP] [--akane ZIP-OR-FOLDER] [--only siroino,akane]

The archives are CC0 downloads kept out of the repository (ref/*.zip); Akane's
may also be given as the folder it was unpacked to, which must be outside the
repository. This script reads them and writes only what the avatar is built
from into blender/sources/, which is committed:

    siroino-body.blend   both fidelity levels of the SiroinoSotai body on one armature
    siroino-normal-full.png, siroino-normal-lite.png   the body's normal map for each level
    akane-face.blend     the head mesh of Akane (`Body` in PC_akane.fbx) with its 267 shape keys
    akane-face.png       its colour texture (TEX/EX3_Body1.png)
    akane-face-outline.png   its outline mask (TEX/mask/EX3mask_Body1.png)
    akane-hair.blend     Akane's hair: the four meshes Hair_front, Hair_side, Hair_back and Hair_ahoge

What is left behind of Akane: its dog ears (`dog_ear`) and their bones, its
body (it stands on the same SiroinoSotai base this avatar takes from its own
archive), every garment and accessory (the `C_` meshes, the hairpin
included), the Quest and fallback editions, the VRM files, the Unity package,
the PSD sources, and every texture but the face's two: the hair is drawn in the
avatar's own flat colours and the model has no face normal map. Of its
skeleton each file keeps the bones its meshes are weighted to and the bones
those hang from.

Nothing is modelled here; the meshes, weights and shape keys are stored as
they arrive, except that each Akane mesh has its object transform applied.
Re-run it only when a source archive changes. CREDITS.md lists
where the archives come from.
"""

import sys
import pathlib

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import argparse
import shutil
import tempfile
import zipfile

import bpy
from mathutils import Matrix

import cass_spec

SIROINO_ZIP = cass_spec.REPO / "ref" / "SiroinoSotai_1.0.zip"
AKANE = cass_spec.REPO / "ref" / "akane ver1.0.zip"

SIROINO_TEXTURES = {
    "SiroinoSotai_1.0/TEX/PC/SiroinoSotaiNormal_PC_1k.png": "siroino-normal-full.png",
    "SiroinoSotai_1.0/TEX/Mobail/SiroinoSotaiNormal_Mobile_1k.png": "siroino-normal-lite.png",
}
SIROINO_MEMBERS = {
    "full": "SiroinoSotai_1.0/SiroinoSotai_PC.fbx",
    "lite": "SiroinoSotai_1.0/SiroinoSotai_Mobile.fbx",
}
# Akane's members are named from the folder the archive unpacks to ("akane ver1.0").
AKANE_FBX = "FBX/PC_akane.fbx"
# The face's colour, and the mask its author's material names for the width of an outline: white
# round the head, black on the eyes, the nose, the mouth and every loose piece.
AKANE_TEXTURES = {"TEX/EX3_Body1.png": "akane-face.png", "TEX/mask/EX3mask_Body1.png": "akane-face-outline.png"}
AKANE_FACE = "Body"
AKANE_HAIR = {"Hair_front": "akane-hair-front", "Hair_side": "akane-hair-side", "Hair_back": "akane-hair-back",
              "Hair_ahoge": "akane-hair-ahoge"}


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="intake.py", description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--siroino", default=str(SIROINO_ZIP))
    parser.add_argument("--akane", default=str(AKANE), help="the archive, or the folder it was unpacked to")
    parser.add_argument("--only", default="siroino,akane", help="which sources to take in (default: both)")
    return parser.parse_args(argv)


def extract(archive, member, folder):
    """Extracts one member by its exact name; never trusts paths stored in the archive."""
    target = pathlib.Path(folder) / pathlib.PurePosixPath(member).name
    with zipfile.ZipFile(archive) as source, source.open(member) as data, open(target, "wb") as out:
        shutil.copyfileobj(data, out)
    return target


def fetch(source, member, folder):
    """One file of a source that is an archive or an unpacked folder, by the end of its path.

    The file is copied into `folder` either way, so that nothing is opened
    from inside a download: Blender looks for textures beside the file it
    imports.
    """
    source = pathlib.Path(source)
    if source.is_dir():
        found = sorted(path for path in source.rglob(pathlib.PurePosixPath(member).name)
                       if path.as_posix().endswith("/" + member))
        if len(found) != 1:
            raise SystemExit(f"intake: expected one {member} under {source}, found {len(found)}")
        target = pathlib.Path(folder) / found[0].name
        shutil.copyfile(found[0], target)
        return target
    with zipfile.ZipFile(source) as archive:
        names = [name for name in archive.namelist() if name == member or name.endswith("/" + member)]
    if len(names) != 1:
        raise SystemExit(f"intake: expected one {member} in {source}, found {len(names)}")
    return extract(source, names[0], folder)


def save(path):
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)
    print(f"intake: wrote {path} ({path.stat().st_size} bytes)")


def drop_materials():
    """The sources' materials point at textures on the author's disk; the build assigns its own."""
    for obj in bpy.data.objects:
        if obj.type == "MESH":
            # Slots stay (the face tells its parts apart by slot); only the links go.
            for slot in obj.material_slots:
                slot.material = None
    for block in (bpy.data.materials, bpy.data.images):
        for item in list(block):
            block.remove(item)


def drop_orphans():
    for block in (bpy.data.meshes, bpy.data.armatures):
        for item in [i for i in block if i.users == 0]:
            block.remove(item)


def prune_bones(armature, meshes):
    """Leaves an armature the bones that the meshes are weighted to, and the bones those hang from."""
    used = {group.name for mesh in meshes for group in mesh.vertex_groups}
    keep = set()
    for bone in armature.data.bones:
        if bone.name in used:
            while bone is not None:
                keep.add(bone.name)
                bone = bone.parent
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature.data.edit_bones
    dropped = [bone.name for bone in bones if bone.name not in keep]
    for name in dropped:
        bones.remove(bones[name])
    bpy.ops.object.mode_set(mode="OBJECT")
    return dropped


def intake_siroino(archive, folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    armature = None
    for level, member in SIROINO_MEMBERS.items():
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(extract(archive, member, folder)))
        new = set(bpy.data.objects) - before
        mesh = next(o for o in new if o.type == "MESH")
        rig = next(o for o in new if o.type == "ARMATURE")
        mesh.name = mesh.data.name = f"siroino-{level}"
        if armature is None:
            armature = rig
            armature.name = armature.data.name = "siroino-armature"
        else:
            # Both levels are skinned to the same skeleton; keep one copy of it.
            mesh.parent = armature
            mesh.modifiers[0].object = armature
            bpy.data.objects.remove(rig)
    drop_materials()
    save(cass_spec.SOURCES_DIR / "siroino-body.blend")
    for member, name in SIROINO_TEXTURES.items():
        shutil.copyfile(extract(archive, member, folder), cass_spec.SOURCES_DIR / name)
        print(f"intake: wrote {cass_spec.SOURCES_DIR / name}")


def _akane(source, folder, kept, rig_name, output):
    """Imports Akane's FBX (which carries no scripts, unlike its .blend) and saves the meshes in `kept` with their bones."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fetch(source, AKANE_FBX, folder)))
    left = sorted(obj.name for obj in bpy.data.objects if obj.type == "MESH" and obj.name not in kept)
    missing = sorted(set(kept) - {obj.name for obj in bpy.data.objects})
    if missing:
        raise SystemExit(f"intake: {AKANE_FBX} has no mesh {missing}; the archive has changed")
    for name in left:
        bpy.data.objects.remove(bpy.data.objects[name])
    meshes = []
    for name, stored in kept.items():
        obj = bpy.data.objects[name]
        obj.name = obj.data.name = stored
        meshes.append(obj)
    bpy.context.view_layer.update()
    for obj in meshes:
        # The FBX sets some meshes off from the skeleton with an object transform; stored, the
        # vertices are where the bones expect them and every object sits at the origin.
        obj.data.transform(obj.matrix_world, shape_keys=True)
        obj.matrix_world = Matrix.Identity(4)
    armature = meshes[0].parent
    armature.name = armature.data.name = rig_name
    dropped = prune_bones(armature, meshes)
    drop_materials()
    drop_orphans()
    print(f"intake: {output.name}: kept {', '.join(kept)}; left behind {', '.join(left)} and {len(dropped)} bones")
    save(output)


def intake_akane(source, folder):
    _akane(source, folder, {AKANE_FACE: "akane-face"}, "akane-armature", cass_spec.SOURCES_DIR / "akane-face.blend")
    _akane(source, folder, AKANE_HAIR, "akane-hair-armature", cass_spec.SOURCES_DIR / "akane-hair.blend")
    for member, name in AKANE_TEXTURES.items():
        shutil.copyfile(fetch(source, member, folder), cass_spec.SOURCES_DIR / name)
        print(f"intake: wrote {cass_spec.SOURCES_DIR / name}")


def main():
    args = parse_args()
    only = set(filter(None, args.only.split(",")))
    unknown = only - {"siroino", "akane"}
    if unknown:
        raise SystemExit(f"intake: unknown source(s) {sorted(unknown)}")
    cass_spec.SOURCES_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        if "siroino" in only:
            intake_siroino(args.siroino, folder)
        if "akane" in only:
            intake_akane(args.akane, folder)


main()
