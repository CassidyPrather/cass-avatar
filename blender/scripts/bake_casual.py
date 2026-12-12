"""Bakes the casual wardrobe's clothes to one picture each: art/casual/<garment>-color.png.

    blender -b --factory-startup --python-exit-code 1 --python blender/scripts/bake_casual.py

In Cor's file (blender/cass-rigged-clothes.blend, with its pictures in
blender/textures/) the sweater, the socks and the boots are drawn with Blender
materials: tiling pictures of jersey and ribbing, tinted, the sweater's under
shading that Cor painted on the mesh (its `Polypaint` colours), and the boots'
own pictures, recoloured. Unity has none of that, so this draws what those
materials give each place on a garment into one picture laid out by
`casual.lay_out`, which the generator lays the same mesh out by. The cloth is
drawn with no light on it, its paint alone. The boots are drawn under an even
light from everywhere (`LIT`), with nothing shading anything: the slate of the
laces and the pattern on the soles are in their specular, metal and relief
pictures, not their colour, and the avatar's material has no place for those.
The shorts are not here: Cor baked theirs (art/casual/shorts-color.png).

Run it again after Cor changes a garment or its materials, then
make_hair_sheets.py, which puts the pictures on the casual wardrobe's sheet, and
then build the model. Cor's file is only read, never saved.
"""

import pathlib
import sys

import bpy
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import cass_spec  # noqa: E402
from kitbash import bunny, casual  # noqa: E402

# Each picture's size: twice what it has on the sheet (make_hair_sheets.py, CASUAL) or more.
SIZES = {"Sweater High": (4096, 4096), "Boots": (1792, 1536), "Socks": (1280, 1536)}
LIT = ("Boots",)
MARGIN = 0.0035   # how far each panel is carried on past its edge, as a part of the picture; under casual.GUTTER


def check(material):
    """A material's output and the shader it draws, once it is known that every picture behind them was found."""
    tree = material.node_tree
    output = next(node for node in tree.nodes if node.type == "OUTPUT_MATERIAL" and node.is_active_output)
    shader = output.inputs["Surface"].links[0].from_node
    if shader.type != "BSDF_PRINCIPLED" or not shader.inputs["Base Color"].is_linked:
        raise SystemExit(f"bake_casual: {material.name} is not a principled shader with a painted colour; see what Cor changed")
    missing = [node.image.name if node.image else node.name for node in tree.nodes
               if node.type == "TEX_IMAGE" and not (node.image and node.image.size[0])]
    if missing:
        raise SystemExit(f"bake_casual: {material.name} is drawn from pictures that are not in the repository: {missing}")
    return output, shader


def unlit(material):
    """Has a material give off its own colour, so that a bake of what it gives off is its paint alone."""
    tree = material.node_tree
    output, shader = check(material)
    glow = tree.nodes.new("ShaderNodeEmission")
    tree.links.new(shader.inputs["Base Color"].links[0].from_socket, glow.inputs["Color"])
    tree.links.new(glow.outputs["Emission"], output.inputs["Surface"])


def even_light(stage, obj):
    """White from every side, and the garment in its own way of none of it."""
    world = bpy.data.worlds.new("even")
    if world.node_tree is None:
        world.use_nodes = True
    sky = next(node for node in world.node_tree.nodes if node.type == "BACKGROUND")
    sky.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    sky.inputs["Strength"].default_value = 1.0
    stage.world = world
    obj.visible_diffuse = obj.visible_glossy = obj.visible_shadow = False


def bake(name):
    """One of Cor's objects, alone in a scene of its own, to its picture."""
    source = bpy.data.objects[name]
    names = [slot.material.name for slot in source.material_slots]
    mesh = source.data.copy()
    obj = bpy.data.objects.new("bake", mesh)
    stage = bpy.data.scenes.new("bake")
    stage.collection.objects.link(obj)
    bpy.context.window.scene = stage
    casual.lay_out(mesh, [names[polygon.material_index] for polygon in mesh.polygons], name)
    mesh.uv_layers[casual.BAKE_UV].active = True

    width, height = SIZES[name]
    picture = bpy.data.images.new(casual.PICTURES[name], width, height, alpha=False)
    for index, material in enumerate(mesh.materials):
        mesh.materials[index] = material = material.copy()
        # A picture with no coordinates given is drawn by the layer that was marked for it, which
        # the new layer must not take the place of.
        own = material.node_tree.nodes.new("ShaderNodeUVMap")
        own.uv_map = casual.PLACES[name][0]
        for node in material.node_tree.nodes:
            if node.type == "TEX_IMAGE" and not node.inputs["Vector"].is_linked:
                material.node_tree.links.new(own.outputs["UV"], node.inputs["Vector"])
        if name in LIT:
            check(material)
        else:
            unlit(material)
        node = material.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = picture
        material.node_tree.nodes.active = node

    stage.render.engine = "CYCLES"
    stage.cycles.samples = 128 if name in LIT else 16
    stage.cycles.use_denoising = False
    stage.render.bake.margin = int(min(width, height) * MARGIN)
    stage.render.bake.margin_type = "EXTEND"
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if name in LIT:
        even_light(stage, obj)
    bpy.ops.object.bake(type="COMBINED" if name in LIT else "EMIT", use_clear=True)

    # What no panel covers is the garment's average, not black, so that the small mipmaps do not darken.
    pixels = np.empty(width * height * 4, dtype=np.float32)
    picture.pixels.foreach_get(pixels)
    pixels = pixels.reshape(-1, 4)
    bare = pixels[:, :3].max(axis=1) <= 0.0
    if bare.mean() > 0.8:
        raise SystemExit(f"bake_casual: {bare.mean():.0%} of the picture of {name} came out empty")
    pixels[bare, :3] = pixels[~bare, :3].mean(axis=0)
    pixels[:, 3] = 1.0
    picture.pixels.foreach_set(pixels.ravel())
    path = cass_spec.REPO / "art" / "casual" / f"{casual.PICTURES[name]}-color.png"
    picture.filepath_raw = str(path)
    picture.file_format = "PNG"
    picture.save()
    print(f"bake_casual: {path.relative_to(cass_spec.REPO).as_posix()}, {1.0 - bare.mean():.0%} of it painted")


def main():
    bpy.ops.wm.open_mainfile(filepath=str(bunny.SOURCE))
    for name in SIZES:
        bake(name)


main()
