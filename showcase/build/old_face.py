"""Takes the previous face's lips and shape keys out of a built cass.blend, for check_face.py to compare with.

    blender -b --factory-startup FILE.blend --python old_face.py -- OUT.npz
"""
import sys
import bpy
import numpy as np
mesh = bpy.data.objects["Body"].data
get = lambda b: np.array([p.co[:] for p in b.data])
blocks = mesh.shape_keys.key_blocks
piece = np.empty(len(mesh.polygons), int); mesh.attributes["face_piece"].data.foreach_get("value", piece)
mesh.calc_loop_triangles()
tri = np.array([t.vertices[:] for t in mesh.loop_triangles if piece[t.polygon_index] == 0])
np.savez_compressed(sys.argv[sys.argv.index("--") + 1], base=get(blocks[0]), tri=tri, names=np.array([b.name for b in blocks[1:]]), keys=np.array([get(b) for b in blocks[1:]], dtype=np.float32))
