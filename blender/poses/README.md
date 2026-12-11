# Pose lists for checking the rig

Lists of bone rotations used to test how the clothes, ears, tail and hair
deform. Each file is a JSON object: pose name -> list of
`[bone, axis, degrees]`.

Each rotation is about a world axis (`X`, `Y` or `Z`) through the bone's head,
applied from the rest pose in the order listed. Left-hand bones are `.L`;
for a mirrored pose the Y and Z angles change sign, X does not.

| File | Poses | Covers |
| --- | --- | --- |
| `body.json` | 43 | arms, elbows, spine, legs, feet and combined poses (kicks, splits, squats, sits, lunges, dances) |
| `ears.json` | 20 | ear flops, droops and folds, with head nods, tilts and turns |
| `hair.json` | 21 | hair swing, sway and twist, with head and body motion |

Directions that read naturally for the left side: arms forward is `Z` negative
on `UpperArm.L`, arms up is `Y` negative, an elbow bends with `Z` negative on
`LowerArm.L`, a leg kicks forward with `X` negative on `UpperLeg.L`, a knee
bends with `X` positive on `LowerLeg.L`, and the spine bows forward with `X`
positive.

`hair.json` names the 42 deforming hair bones as they are in
`blender/cass-rigged-clothes.blend`.
