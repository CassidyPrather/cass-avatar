"""Paths, names and loaders for the machine-readable avatar contracts.

Everything the generator, the validator and the exporter agree on lives in the
JSON files under Packages/net.wirenook.cass/Spec (shared with Unity), so the
three scripts read them through this one module rather than repeating names.
It has no bpy dependency and can be imported by plain Python too.
"""

import json
import pathlib

REPO = pathlib.Path(__file__).resolve().parents[2]
PACKAGE = REPO / "Packages" / "net.wirenook.cass"
SPEC_DIR = PACKAGE / "Spec"
PALETTE_JSON = PACKAGE / "Textures" / "cass-palette.json"
PALETTE_PNG = PACKAGE / "Textures" / "cass-palette.png"
# The texture the model wears: the painted face plus the palette, baked by build_cass.py.
ATLAS_JSON = PACKAGE / "Textures" / "cass-atlas.json"
ATLAS_PNG = PACKAGE / "Textures" / "cass-atlas.png"
ATLAS_NORMAL_PNG = PACKAGE / "Textures" / "cass-atlas-normal.png"
# White where the atlas glows: the palette's own emission mask, laid out as the atlas is.
PALETTE_EMISSION_PNG = PACKAGE / "Textures" / "cass-palette-emission.png"
ATLAS_EMISSION_PNG = PACKAGE / "Textures" / "cass-atlas-emission.png"
# White where the atlas is polished metal: the swatches the palette's description lists as `metal`.
PALETTE_TOML = PACKAGE / "Textures" / "cass-palette.toml"
ATLAS_METAL_PNG = PACKAGE / "Textures" / "cass-atlas-metal.png"
# The cloth's unevenness, which does not repeat (kitbash/cloth.py), and where in the atlas it is taken.
CLOTH_WEAR_PNG = PACKAGE / "Textures" / "cass-cloth-wear.png"
ATLAS_WEAR_PNG = PACKAGE / "Textures" / "cass-atlas-wear.png"
# Where the atlas is the face, which its author draws with no shadow, no rim and an outline
# only round the head: black there in the first (the face takes no shade), and the author's
# own outline mask there in the second. White everywhere else in both.
ATLAS_SHADE_PNG = PACKAGE / "Textures" / "cass-atlas-shade.png"
ATLAS_OUTLINE_PNG = PACKAGE / "Textures" / "cass-atlas-outline.png"
BLEND_PATH = REPO / "blender" / "cass.blend"
SOURCES_DIR = REPO / "blender" / "sources"
FBX_PATH = PACKAGE / "BlenderExports" / "cass.fbx"

# Fidelity levels. Both are built by the same generator from the same sources
# and share one skeleton; `lite` uses the body base's low-polygon mesh and
# coarser modelled parts, for mobile builds and the optimised PC variant.
# `max_triangles` counts the tiles that are shown at rest. `max_hidden_triangles` counts the
# rest (the alternative garments and hairstyles), where they are budgeted apart; without it
# they count towards `max_triangles` with everything else.
LEVELS = {
    # A PC build keeps every tile, so the whole mesh is held to VRChat's 70,000.
    "full": {"blend": BLEND_PATH, "fbx": FBX_PATH, "max_triangles": 70000, "max_hidden_triangles": None},
    "lite": {"blend": REPO / "blender" / "cass-lite.blend", "fbx": PACKAGE / "BlenderExports" / "cass-lite.fbx",
             # Before the build removes the skin under the outfit; VRChat's mobile Medium is 15,000 after it,
             # and `scripts/cass.sh verify <slug> android` is what holds the build to that. The mobile
             # build cuts the tiles hidden at rest out of the mesh, so they are free there; the cap on
             # them only keeps the alternatives coarse.
             "max_triangles": 17000, "max_hidden_triangles": 8000},
}
LEVEL_PROP = "wirenook_level"

# Wardrobes: sets of garments built by the same generator onto the same body, face, hair, ears,
# tail and skeleton, each at both levels. Every wardrobe has the same mesh names, bones,
# blendshapes and UV tiles, so Unity exchanges one for another by mesh name, as it does the
# levels. The value is what a wardrobe adds to the file names: cass-cyber.blend, cass-cyber-lite.fbx.
WARDROBES = {"western": "", "cyber": "-cyber", "fancy": "-fancy", "casual": "-casual", "prairie": "-prairie", "rodeo": "-rodeo"}
# The hair, the ears and the tail are Cor's in every wardrobe (kitbash/bunny.py), and are drawn
# with a material of their own beside the shared one: Cor's picture. The casual, the prairie and
# the rodeo wardrobes' have their clothes on them as well (blender/scripts/make_hair_sheets.py).
HAIR_MATERIALS = {"casual": "cass-hair-casual", "prairie": "cass-hair-prairie", "rodeo": "cass-hair-rodeo"}
HAIR_MATERIAL = "cass-hair-bunny"


def hair_material(wardrobe):
    return HAIR_MATERIALS.get(wardrobe, HAIR_MATERIAL)


# The hair's fringe fades out towards its tips, so it is drawn with a transparent material beside
# the hair's own, on the same sheet (CassMaterials.FringeSuffix is the same).
FRINGE_SUFFIX = "-fringe"


def fringe_material(wardrobe):
    return hair_material(wardrobe) + FRINGE_SUFFIX


# Wardrobes made from a bought outfit that is only on the machine of whoever holds its licence
# (kitbash/fancy.py). They are built at the full level only, what is built is ignored by git, and
# their garments are drawn with materials of their own, named here, beside the shared one.
LOCAL_WARDROBES = {"fancy": ("cass-fancy-jacket", "cass-fancy-shirt", "cass-fancy-bottom")}
# The file each is made from, by the GUID its author shipped it with: it is found wherever the
# Unity project has it, and never named by path (variants.json lists it the same way).
LOCAL_SOURCES = {"fancy": "7b4da2c712c831b4c91a1cc08a909596"}


def local_source(wardrobe):
    """The file a local wardrobe is made from, or None where it has not been imported."""
    needle = "guid: " + LOCAL_SOURCES[wardrobe]
    for meta in sorted((REPO / "Assets").rglob("*.meta")):
        try:
            head = meta.read_text(encoding="utf-8", errors="replace")[:200]
        except OSError:
            continue
        if needle in head and meta.with_suffix("").is_file():
            return meta.with_suffix("")
    return None
WARDROBE_PROP = "wirenook_wardrobe"


def own_materials(wardrobe):
    """The materials a wardrobe draws some meshes with besides the shared one."""
    return tuple(LOCAL_WARDROBES.get(wardrobe, ())) + (hair_material(wardrobe), fringe_material(wardrobe))


def outputs(level, wardrobe="western"):
    """The .blend and the FBX of a wardrobe at a level; the budgets are the level's own (LEVELS)."""
    if wardrobe == "western":
        return {"blend": LEVELS[level]["blend"], "fbx": LEVELS[level]["fbx"]}
    stem = "cass" + WARDROBES[wardrobe] + ("" if level == "full" else f"-{level}")
    return {"blend": REPO / "blender" / f"{stem}.blend", "fbx": PACKAGE / "BlenderExports" / f"{stem}.fbx"}

EXPORT_COLLECTION = "Export"
MATERIAL_NAME = "cass"
UV_PALETTE = "UVMap"
UV_TILE = "Tile"
# Scene property marking a .blend as generator output that is safe to
# regenerate; the digest detects hand edits made without clearing the flag.
GENERATED_PROP = "wirenook_generated"
GENERATED_DIGEST_PROP = "wirenook_generated_digest"

# Unity lets these humanoid bones be absent; a child then hangs off the
# nearest mapped ancestor. Order is child -> canonical parent.
HUMANOID_PARENT = {
    "Spine": "Hips", "Chest": "Spine", "UpperChest": "Chest", "Neck": "UpperChest", "Head": "Neck",
    "LeftEye": "Head", "RightEye": "Head", "Jaw": "Head",
    "LeftShoulder": "UpperChest", "LeftUpperArm": "LeftShoulder", "LeftLowerArm": "LeftUpperArm",
    "LeftHand": "LeftLowerArm",
    "RightShoulder": "UpperChest", "RightUpperArm": "RightShoulder", "RightLowerArm": "RightUpperArm",
    "RightHand": "RightLowerArm",
    "LeftUpperLeg": "Hips", "LeftLowerLeg": "LeftUpperLeg", "LeftFoot": "LeftLowerLeg", "LeftToes": "LeftFoot",
    "RightUpperLeg": "Hips", "RightLowerLeg": "RightUpperLeg", "RightFoot": "RightLowerLeg",
    "RightToes": "RightFoot",
}
for _side in ("Left", "Right"):
    for _finger in ("Thumb", "Index", "Middle", "Ring", "Little"):
        HUMANOID_PARENT[f"{_side}{_finger}Proximal"] = f"{_side}Hand"
        HUMANOID_PARENT[f"{_side}{_finger}Intermediate"] = f"{_side}{_finger}Proximal"
        HUMANOID_PARENT[f"{_side}{_finger}Distal"] = f"{_side}{_finger}Intermediate"

# The bones Unity refuses to build a humanoid avatar without.
HUMANOID_REQUIRED = (
    "Hips", "Spine", "Head",
    "LeftUpperArm", "LeftLowerArm", "LeftHand", "RightUpperArm", "RightLowerArm", "RightHand",
    "LeftUpperLeg", "LeftLowerLeg", "LeftFoot", "RightUpperLeg", "RightLowerLeg", "RightFoot",
)

# VRChat ranks an avatar Good on PC, and Medium on mobile, up to 150 bones. The mobile build does
# not carry them all: it cuts out what is hidden at rest, and the bones only that hangs on go with it.
MAX_BONES = 150
MAX_INFLUENCES = 4


def _load(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def load_palette():
    """Swatch name -> (u, v) of the cell centre."""
    return {name: tuple(entry["uv"]) for name, entry in _load(ATLAS_JSON)["swatches"].items()}


def load_tiles():
    """The uv-tiles spec with an added `by_id` lookup of tile id -> entry."""
    spec = _load(SPEC_DIR / "uv-tiles.json")
    spec["by_id"] = {tile["id"]: tile for tile in spec["tiles"]}
    return spec


def tile_uv(tile):
    return (tile["column"] + 0.5, tile["row"] + 0.5)


def load_blendshapes():
    """Returns the spec plus flat name lists: `required`, `optional`, `all` (in file order)."""
    spec = _load(SPEC_DIR / "blendshapes.json")
    tracking = spec["faceTracking"]
    mmd = [entry["name"] for entry in spec["mmd"]]
    spec["required"] = (
        list(spec["visemes"]) + [e["key"] for e in tracking if e["tier"] == "core"] + mmd
    )
    spec["optional"] = [e["key"] for e in tracking if e["tier"] != "core"]
    spec["all"] = list(spec["visemes"]) + [e["key"] for e in tracking] + mmd
    return spec


def load_proportions():
    return _load(SPEC_DIR / "proportions.json")


def load_gestures(wardrobe=None):
    """The pose table, or as a wardrobe has it whose garments on the tiles the poses follow are others (`inWardrobe`)."""
    gestures = _load(SPEC_DIR / "gestures.json")
    for table, own in gestures.get("inWardrobe", {}).get(wardrobe, {}).items():
        gestures[table] = {**gestures.get(table, {}), **own}  # a garment that is there with nothing asks for nothing
    return gestures


def load_skeleton():
    return _load(SPEC_DIR / "skeleton.json")


def humanoid_parent_bone(skeleton, humanoid_name):
    """Armature bone that must parent `humanoid_name`'s bone, skipping unmapped optional bones."""
    mapping = skeleton["humanoid"]
    parent = HUMANOID_PARENT.get(humanoid_name)
    while parent is not None and parent not in mapping:
        parent = HUMANOID_PARENT.get(parent)
    return mapping[parent] if parent is not None else None
