"""Cor's bunny hair, ears and tail, in place of the modelled ones.

Cor modelled a hairstyle (strands swept from curves, with a cap of scalp
under them), bunny ears and a tail by hand in `blender/cass-new-hair.blend`,
and painted them all on one 4096 picture (`art/hair/hair-color.png`, copied
into the package as `Textures/cass-hair-bunny.png`). This module takes those
meshes from that file into a model the generator has already built, under
the names of the parts they replace: `Hair` (the hair and its cap), `Ears`
and `Tail`. Unity exchanges meshes by name on one skeleton, so they keep
what each replaced part has that the rest of the avatar relies on:

- the bones. Cor's file has a skeleton of its own for the hair and none
  for the ears or tail; each piece is weighted here from the part it
  replaces, sampled at its nearest surface, so the hair hangs from the same
  chains, and the ears and tail from `Ear1`-`3` and `Tail1`-`2`;
- the shape keys (`HairUnderHat`, `EarsUnderHat`), carried over the same
  way, as the replaced part's movement at the nearest point of its surface;
- the tiles. All of it is on `always`: it is one hairstyle, with nothing
  for the switch between the short and long hair to change.

They are drawn with their own material (MATERIAL), which Unity makes from
the picture (CassMaterials) and gives the renderer with the mesh
(CassBuildPlugin.UseModel). The same meshes serve both levels.
"""

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import cass_spec

from . import common

SOURCE = cass_spec.REPO / "blender" / "cass-new-hair.blend"
TEXTURE = cass_spec.PACKAGE / "Textures" / "cass-hair-bunny.png"
# The material's name, in Blender and in Unity (Materials/cass-hair-bunny.mat).
MATERIAL = "cass-hair-bunny"
# Each part it replaces, and the objects of Cor's file that are joined to make it.
PIECES = {"Hair": ("Hair", "Hair Cap"), "Ears": ("Bunny Ears",), "Tail": ("Bunny Tail Mesh",)}
TILE = "always"


def _append(names):
    """Cor's objects' meshes, as they stand in the world of Cor's file, keyed by object name.

    An object brings what it hangs from (Cor's armature) with it. Everything brought in is put
    in the scene long enough for Blender to work out where it stands, then taken out again.
    """
    before = set(bpy.data.objects)
    with bpy.data.libraries.load(str(SOURCE), link=False) as (source, target):
        missing = [name for name in names if name not in source.objects]
        if missing:
            raise RuntimeError(f"{SOURCE} has no object(s) {missing}")
        target.objects = list(names)
    pieces = dict(zip(names, target.objects))
    brought = set(bpy.data.objects) - before
    holding = bpy.data.collections.new("bunny-source")
    bpy.context.scene.collection.children.link(holding)
    for obj in brought:
        holding.objects.link(obj)
    bpy.context.view_layer.update()
    meshes = {name: _world_mesh(obj) for name, obj in pieces.items()}
    for obj in brought:
        data = obj.data
        bpy.data.objects.remove(obj)
        if data is not None and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Armature):
                bpy.data.armatures.remove(data)
    bpy.data.collections.remove(holding)
    return meshes


def _world_mesh(obj):
    """The object's mesh as it rests, in world space, with nothing of Cor's rig or look on it."""
    mesh = obj.data.copy()
    mesh.transform(obj.matrix_world)
    if mesh.shape_keys:
        holder = bpy.data.objects.new("bunny-holder", mesh)
        holder.shape_key_clear()
        bpy.data.objects.remove(holder)
    mesh.materials.clear()
    for name in [layer.name for layer in mesh.uv_layers][1:]:
        mesh.uv_layers.remove(mesh.uv_layers[name])
    mesh.uv_layers[0].name = cass_spec.UV_PALETTE
    return mesh


def _joined(meshes, name):
    joined = bmesh.new()
    for mesh in meshes:
        joined.from_mesh(mesh)
    # Unity fans a many-sided face from one corner; leave it nothing bigger than a quad.
    bmesh.ops.triangulate(joined, faces=[face for face in joined.faces if len(face.verts) > 4])
    mesh = bpy.data.meshes.new(name)
    joined.to_mesh(mesh)
    joined.free()
    return mesh


class _Surface:
    """A mesh's surface, for reading what it carries (weights, shape movement) at the point nearest another."""

    def __init__(self, obj):
        mesh = obj.data
        mesh.calc_loop_triangles()
        self.co = common.coords(mesh)
        self.triangles = np.array([tri.vertices[:] for tri in mesh.loop_triangles], dtype=np.int64)
        self.tree = BVHTree.FromPolygons([tuple(v) for v in self.co], [tuple(t) for t in self.triangles])

    def weights(self, points):
        """For each point, its nearest triangle's corners and how much each counts."""
        corners = np.zeros((len(points), 3), dtype=np.int64)
        shares = np.zeros((len(points), 3))
        for row, point in enumerate(points):
            location, _normal, index, _distance = self.tree.find_nearest(Vector(point))
            corners[row] = self.triangles[index]
            shares[row] = common._barycentric(np.array(location), *self.co[self.triangles[index]])
        return corners, shares


def _material():
    material = bpy.data.materials.new(MATERIAL)
    if material.node_tree is None:
        material.use_nodes = True
    # For pictures in Blender only; Unity draws it with a material of its own by this name.
    tree = material.node_tree
    shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
    picture = tree.nodes.new("ShaderNodeTexImage")
    picture.image = bpy.data.images.load(str(TEXTURE), check_existing=True)
    tree.links.new(picture.outputs["Color"], shader.inputs["Base Color"])
    return material


def apply(ctx):
    """Puts Cor's pieces in place of the hair, ears and tail of the model built so far."""
    if not TEXTURE.is_file():
        raise RuntimeError(f"{TEXTURE} is missing; it is art/hair/hair-color.png")
    collection, armature, tiles = ctx["collection"], ctx["armature"], ctx["tiles"]
    material = _material()
    pieces = _append([name for names in PIECES.values() for name in names])
    tile = cass_spec.tile_uv(tiles["by_id"][TILE])
    for part, names in PIECES.items():
        old = collection.objects[part]
        mesh = _joined([pieces[name] for name in names], part)
        for name in names:
            bpy.data.meshes.remove(pieces[name])

        # What the replaced part carries, read at the nearest point of its surface.
        points = common.coords(mesh)
        surface = _Surface(old)
        corners, shares = surface.weights(points)
        table = {group: (values[corners] * shares).sum(axis=1) for group, values in common.weights_of(old).items()}
        moves = {}
        if old.data.shape_keys:
            blocks = old.data.shape_keys.key_blocks
            basis = common.key_coords(blocks[0])
            for block in list(blocks)[1:]:
                offset = common.key_coords(block) - basis
                moves[block.name] = points + (offset[corners] * shares[..., None]).sum(axis=1)
        smooth = old.data.polygons[0].use_smooth if old.data.polygons else True

        old_data = old.data
        bpy.data.objects.remove(old)
        if old_data.users == 0:
            bpy.data.meshes.remove(old_data)

        common.ensure_uv_layers(mesh)
        common.paint_faces(mesh, cass_spec.UV_TILE, np.repeat([tile], len(mesh.polygons), axis=0))
        mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
        mesh.materials.append(material)
        mesh.polygons.foreach_set("material_index", [0] * len(mesh.polygons))
        obj = bpy.data.objects.new(part, mesh)
        collection.objects.link(obj)
        common.attach(obj, armature)
        common.set_weights(obj, table)
        for name, positions in moves.items():
            common.add_shape(obj, name, positions)
        if obj.name != part:
            raise RuntimeError(f"{part}: the new object came out named {obj.name}")
