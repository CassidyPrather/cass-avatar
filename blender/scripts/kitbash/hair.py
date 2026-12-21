"""Where the skull is, for what sits on and around the head.

Akane's short hair, the hairstyle that could be worn in place of Cor's,
was modelled here until 2026-12-20, when the owner retired it: Cor's hair is
the one hairstyle, and the short hair's triangles were the cheapest saving
on the avatar. blender/sources/akane-hair.blend is no longer read.
"""

import numpy as np

from . import rig


def skull_centre(armature):
    joint = np.array(rig.head_of(armature, "Head"))
    crown = rig.tail_of(armature, "Head").z
    return np.array((0.0, joint[1] - 0.016, joint[2] + (crown - joint[2]) * 0.51))
