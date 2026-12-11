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

These lists are for Cor's working file, `blender/cass-rigged-clothes.blend`,
which is where the generator takes the hair, the ears, the tail and the
casual wardrobe from (`blender/scripts/kitbash/bunny.py`, `casual.py`).
`body.json` and `ears.json` name bones the generated model has too.
`hair.json` does not: it names the 42 deforming hair bones of that file
(fourteen chains of three, `Hair_Back1_1.L` and so on). The generated model
hangs the same hair from six chains of three under `HairRoot`
(`HairFront1` to `3`, `HairSide1` to `3` and `HairBack1` to `3`, each `.L`
and `.R`; `Spec/skeleton.json`), so `hair.json` poses nothing there. No
script in this repository reads these lists; the generated model's chains
are checked with `scripts/cass.sh sway`.
