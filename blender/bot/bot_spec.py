"""Paths, names and loaders the bot scripts share. Plain Python, no bpy."""

import json
import os
import pathlib
import sys
import tomllib

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "blender" / "scripts"))

import cass_spec  # noqa: E402  (the humanoid bone names and the blendshape names are the cass avatar's)

PACKAGE = REPO / "Packages" / "net.wirenook.bot"
# Work in progress goes somewhere Unity is not watching: BOT_PACKAGE=dist/staging sends the textures,
# Spec/face.json and the FBX there instead. A .blend built that way refers to those textures.
if os.environ.get("BOT_PACKAGE"):
    PACKAGE = (REPO / os.environ["BOT_PACKAGE"]).resolve()
TEXTURES = PACKAGE / "Textures"
ATLAS_PNG = TEXTURES / "bot-atlas.png"
EMISSION_PNG = TEXTURES / "bot-atlas-emission.png"
FACE_JSON = PACKAGE / "Spec" / "face.json"
FBX_PATH = PACKAGE / "BlenderExports" / "bot.fbx"
BLEND_PATH = REPO / "blender" / "bot" / "bot.blend"
PALETTE_TOML = REPO / "modules" / "wirenook-assets" / "Packages" / "net.wirenook.assets" / "Textures" / "wirenook-palette.toml"
REVIEW_DIR = REPO / "dist" / "bot-review"

EXPORT_COLLECTION = cass_spec.EXPORT_COLLECTION
ARMATURE = "Armature"
# Two skinned meshes. `Body` is the face alone: the sprites, the hidden anchor and every shape
# key. `Shell` is everything else and has no shape keys, so that Unity's optimiser, which keeps a
# mesh with blendshapes apart, can merge props into it.
MESH = "Body"
SHELL = "Shell"
MATERIALS = ("bot", "bot-holo")
MESH_MATERIALS = {MESH: ("bot",), SHELL: MATERIALS}
UV_ATLAS = cass_spec.UV_PALETTE
UV_TILE = cass_spec.UV_TILE
# The attribute on `Body` that marks the vertices shape keys may move: the sprites and the anchor.
SPRITE_ATTRIBUTE = "bot_sprite"
# In the .blend only: an integer on each face saying which solid of the model it is, and the solids'
# names, so that the validator can say what it found between which parts.
PART_ATTRIBUTE = "part"
PART_NAMES = "parts"

ATLAS_SIZE = 256
# Flat swatches of the wirenook palette painted into the atlas whether the model uses them or not,
# for props that other packages draw in the palette (the affliction tracker of
# net.wirenook.adventure-tools): Unity's build moves such a prop onto these texels and the bot's own
# material, so that it costs no material slot (face.json lists where each is, under "swatches").
# (palette name, glows)
PROP_SWATCHES = (("ink", False), ("grey-light", False), ("glow-red", True))
MAX_TRIANGLES = 5000
MAX_INFLUENCES = 4
HEIGHT = 1.5

# Bones beyond the humanoid ones, with their parents: the hologram ears and tail, for physics, and
# one for the flame of each ankle's booster, which Unity scales to light it, put it out and make it
# flicker.
EXTRA_BONES = (("Ear.L", "Head"), ("Ear.L.001", "Ear.L"), ("Ear.R", "Head"), ("Ear.R.001", "Ear.R"),
               ("Tail", "Hips"), ("Tail.001", "Tail"),
               ("Booster.L", "LowerLeg.L"), ("Booster.R", "LowerLeg.R"))
# The flame bones. Everything weighted to one is its flame and follows nothing else; the bone's
# head is where the flame begins, inside the nozzle, and its tail is the flame's tip.
FLAME_BONES = ("Booster.L", "Booster.R")


def load_palette():
    """The wirenook palette: swatch name -> (r, g, b) in 0..255, plus black for what a hologram leaves dark."""
    data = tomllib.loads(PALETTE_TOML.read_text(encoding="utf-8"))
    palette = {}
    for row in data["row"]:
        for name, colour in row["swatches"]:
            value = colour.lstrip("#")
            palette.setdefault(name, tuple(int(value[i:i + 2], 16) for i in (0, 2, 4)))
    palette["black"] = (0, 0, 0)
    return palette


def humanoid_bones():
    """Bone name -> parent bone name for every humanoid bone of Spec/skeleton.json, in its order."""
    skeleton = cass_spec.load_skeleton()
    return {bone: cass_spec.humanoid_parent_bone(skeleton, name) for name, bone in skeleton["humanoid"].items()}


def expected_bones():
    bones = humanoid_bones()
    bones.update(dict(EXTRA_BONES))
    return bones


def spec_shape_names():
    """(visemes, mmd names) from the cass blendshape contract, in file order."""
    spec = cass_spec.load_blendshapes()
    return list(spec["visemes"]), [entry["name"] for entry in spec["mmd"]]


def load_face():
    return json.loads(FACE_JSON.read_text(encoding="utf-8"))
