# The wirenook bot

A low-polygon robot avatar in the wirenook.net style: a toy with a monitor
for a head, ball joints, checkered cuffs, a rocket motor on each ankle, and
rabbit ears and a tail that are projected as holograms. Its face is a
screen of chunky pixels. Every
vertex and texel is made by the scripts in this folder; nothing is modelled
by hand and no third-party asset is used. The only inputs are the wirenook
palette and the cass avatar's bone and blendshape names.

| | |
| --- | --- |
| Meshes | `Body`, the face alone, and `Shell`, everything else |
| Triangles | 2,325 (limit 5,000): `Body` 185, `Shell` 2,140 (1,964 on `bot`, 176 on `bot-holo`). The boosters are 220 of them: 92 the two motors, 128 their flames |
| Vertices | `Body` 371, `Shell` 1,226 in Blender |
| Bones | 61: the 53 humanoid bones of `Spec/skeleton.json`, 6 for the ears and tail and 2 for the boosters' flames |
| Shape keys | 96, all on `Body`, all sprite moves; `Shell` has none |
| Textures | `bot-atlas.png` and `bot-atlas-emission.png`, 256 x 256, for point filtering |
| Height | 1.5 m to the top of the head, 1.86 m to the tips of the ears. The flames are modelled lit and reach 0.15 m under the ground it stands on |

## Commands

Run from the repository root. Blender 5.0 is not on PATH on this machine.

```bash
BLENDER="/c/Program Files/Blender Foundation/Blender 5.0/blender.exe"
"$BLENDER" -b --factory-startup --python-exit-code 1 --python "$PWD/blender/bot/build_bot.py"     # model, textures, face.json
"$BLENDER" -b --factory-startup --python-exit-code 1 --python "$PWD/blender/bot/export_bot.py"    # validate, export, read back
"$BLENDER" -b --factory-startup --python-exit-code 1 --python "$PWD/blender/bot/render_bot.py"    # pictures in dist/bot-review/
"$BLENDER" -b --factory-startup blender/bot/bot.blend --python "$PWD/blender/bot/bot_validate.py" # validate only
```

Each exits non-zero on any error. `build_bot.py --force` overwrites a
`.blend` that was edited by hand; `--draft` saves one that fails validation.
`render_bot.py -- --only front,faces` renders some of the pictures
(`boosters`, `hover` and `legs` are the ones of the ankles' motors).
`BOT_PACKAGE=dist/staging` in the environment sends everything the build
and the export write under the package to that folder instead, for work in
progress while Unity is busy or must not see it.

## Files

| Path | Purpose |
| --- | --- |
| `build_bot.py` | Builds everything and saves `bot.blend`. Also writes the two textures and `face.json`. |
| `bot_model.py` | The design: bone positions, the shape of every part and how it is painted. |
| `bot_face.py` | The sprite face: the pictures as rows of characters, the depth order, and which shape key shows which sprite. |
| `bot_geo.py` | The kit: pixel canvas, atlas packer, PNG writer, and the mesh builder with its checks. |
| `bot_spec.py` | Paths, names and loaders. |
| `bot_validate.py` | Checks an open `.blend` against the contract below. The build and the export both gate on it. |
| `bot_overlap.py` | Bends the joints and looks for faces that would flicker: two in one plane, facing the same way, over the same ground. The meta figure's validator uses it too. |
| `export_bot.py` | Exports `Packages/net.wirenook.bot/BlenderExports/bot.fbx` and verifies the file. |
| `render_bot.py` | Review pictures: views, face close-ups, a contact sheet of expressions, hands, two poses, the boosters with their flames out and lit, hovering on them, and the legs sitting, crouched and mid-stride. |
| `bot.blend` | Generator output, stamped like `cass.blend`. Do not edit; change the scripts. |

Outside this folder the build writes
`Packages/net.wirenook.bot/Textures/bot-atlas.png`, `bot-atlas-emission.png`
and `Packages/net.wirenook.bot/Spec/face.json`.

Three modules of the cass pipeline are imported from `blender/scripts/`
rather than copied: `cass_spec` (the Spec loaders), `kitbash/stamp.py` (the
generator stamp) and `export.py` (FBX settings, axis baking and the checks
of the written file). A change to how cass is exported therefore changes
the bot's export too.

## How it is built

Everything is authored in pixels: one pixel is 1/128 m, and one texel of the
atlas covers one square pixel of surface. Parts are convex solids (boxes
with cut corners, eight-sided tubes, low-polygon balls) that overlap at the
joints, each following one bone at full weight, like a toy. Only the
hologram ears and tail are weighted to two bones. A booster's flame is
two such solids on a bone of their own. `Builder.solid` checks
every solid for being closed and facing outward, and the build fails
otherwise.

The solids are then dealt into two meshes. The sprites and the hidden
anchor triangle become `Body`, which carries every shape key; everything
else becomes `Shell`, which carries none. Unity's Avatar Optimizer keeps a
mesh that has blendshapes apart from all others, so with one mesh no
hand-held prop could be merged into the avatar; with the face apart, props
merge into `Shell` and the avatar has two skinned meshes.

A flat face is unwrapped by projection onto its own plane, so texels are
square on the model. Its island is a rectangle of whole texels with one
texel of its own edge colour repeated all round, so a sample that lands a
hair outside an island finds the colour it would have found inside. Faces
of one flat colour share a single texel. The right limbs mirror the left
and use the same texels. The pictures are drawn by the small paint functions
in `bot_model.py`; the palette is read from
`modules/wirenook-assets/.../wirenook-palette.toml` at build time.

The build is deterministic: no randomness, no iteration over sets, and a PNG
writer without metadata. Two runs give identical textures, `face.json` and
content digest.

## Contract

`bot_validate.py` checks all of this.

### Scene and skeleton

- Metres. The bot stands on Z = 0 facing -Y, its left side at +X, in a
  T-pose with palms down. Collection `Export` holds the armature `Armature`
  and the meshes `Body` and `Shell`, all at identity; each mesh is parented
  to `Armature` and has one Armature modifier. In the FBX all three hang
  directly off the root. Only the boosters' flames, which are modelled lit,
  reach under Z = 0.
- Bones: every value of `humanoid` in
  `Packages/net.wirenook.cass/Spec/skeleton.json` with the same parents, and
  `Ear.L`, `Ear.L.001`, `Ear.R`, `Ear.R.001` (under `Head`), `Tail`,
  `Tail.001` (under `Hips`) and `Booster.L`, `Booster.R` (under
  `LowerLeg.L`, `LowerLeg.R`; see [The boosters](#the-boosters)). The cass
  twist, hair and skirt bones are not here.
- `Eye.L` and `Eye.R` exist because the humanoid map lists them. They sit
  behind the eyes of the neutral face and carry no weights: the eyes are
  pictures.
- Knees are 0.6 pixels in front of the line from hip to ankle and elbows
  0.5 behind the line from shoulder to wrist, so that IK bends them the
  right way.

### Meshes

- `Body` is the face and nothing else: every sprite quad and the hidden
  anchor triangle, all following `Head`, with all 96 shape keys and one
  material slot, `bot`. MMD worlds animate it by that name.
- `Shell` is the rest: the head with its opening and backing plate, torso,
  limbs, hands, emitters, the boosters, and the hologram ears and tail. It
  has no shape keys, and two material slots in this order: `bot` (opaque,
  everything solid, the core of each flame included) and `bot-holo` (the
  ears, the tail and the glow round each flame, meant to be drawn
  additively; black in the atlas adds nothing).
- Triangles and flat convex quads only. At most 5,000 triangles between
  the two.
- Both meshes have the UV layers `UVMap` and `Tile`, in that order.
  `UVMap` is the atlas. `Tile` has every corner at (0.5, 0.5), inside the
  tile the shared material never discards.
- The atlas also has a texel of each palette swatch in
  `bot_spec.PROP_SWATCHES` (`ink`, `grey-light`, and `glow-red`, glowing),
  used by the model or not, and `face.json` says where each is under
  `swatches`. The bot's root prefab passes that on (`WirenookSwatches`), so
  that a prop drawn in those swatches, the affliction tracker of
  net.wirenook.adventure-tools, is drawn from this atlas in `bot` and
  costs no material slot. Add a swatch there when a prop needs one.
- Each finger has three boxes, one per bone. They abut at rest and hinge
  apart when the finger bends, showing their dark end caps like the joints
  of a toy. Each box is a step smaller than the one before it (0.2 pixels
  thinner, 0.15 narrower, on every side), and no two neighbouring fingers
  are one thickness; the toes are a step narrower than the foot.
- **No two faces of `Shell` lie in one plane over the same ground**, at
  rest or with the joints bent (`bot_overlap.py`): the fingers curled and
  fanned, the hand, forearm, shin, foot and toes turned, 51 poses in all.
  Such faces flicker, because a depth buffer cannot say which is in front
  (z-fighting). Boxes of one size hinged about the middle of the face they
  share keep their sides in one plane however far the hinge turns, which
  is what the fingers and the toes did before 2026-11-27. Two faces count
  when they are within 0.75 mm and 3 degrees of each other over a quarter
  of a square pixel, at rest or in two poses or more; faces that merely
  cross pass through parallel at one angle and are let be. `Body` is left
  out: its sprites are stacked in depth on purpose, behind a plate.
- The point attribute `bot_sprite` on `Body` marks the vertices shape keys
  may move. It is 1 on all of them; a vertex without it does not belong on
  `Body`.

### The boosters

A rocket motor on the outside of each ankle, for the bot to stand on while
it hovers: a six-sided casing 0.14 m long with a nose, a neck and a bell
with the trim's orange round its lip, laid along the flare of the boot. It
is part of `Shell`, painted in `bot` and follows `LowerLeg.L` or
`LowerLeg.R` rigidly, so it is always there. The motor leans 14 degrees out
from straight down (`BOOSTER_CANT` in `bot_model.py`), nose on the shin and
bell kicked out, so the flames go down the shins and a little apart.

Each motor has a flame, and each flame a bone, `Booster.L` and
`Booster.R`, children of `LowerLeg.L` and `LowerLeg.R`:

- The bone's head is where the flame begins, 8 mm up inside the bell, and
  the bone runs along the flame to its tip: 0.25 m, about the length of
  the foot. In Unity that is the bone's local +Y, as for every bone of this
  export; its local Z is the way the avatar faces.
- Everything weighted to the bone is its flame, at full weight, and
  nothing else is. So scaling the bone to 0 draws the flame up into the
  nozzle and leaves nothing showing, scaling its Y makes the flame longer
  or shorter, and scaling its X and Z makes it wider. That is how it is
  meant to be lit, put out and made to flicker.
- **The model rests with the flames lit**, at the length they have
  hovering, which is why they reach under the ground at rest. Whatever
  uses the model has to put them out (scale 0) when it is not hovering or
  flying. `render_bot.py` does, in every picture but `boosters` and
  `hover`.
- A flame is two solids. The glow round it is six-sided, 0.10 m across at
  its widest, on `bot-holo`: signal blue at the nozzle through blue,
  indigo and violet to a tip that dithers out. Inside it is the hot core,
  four-sided with two shock diamonds, on `bot`: white and ice at the
  nozzle through cyan, sky and blue to indigo. Every texel of both glows
  (`bot-atlas-emission.png`). Two materials because light added to what is
  behind it all but goes against a bright sky: the core is solid and
  glows, so the flame reads by day, and the glow is what it looks like in
  the dark. No colour is new; all are the palette's.
- Being on `bot-holo`, the glow takes whatever that material is given: on
  Android and iOS it is drawn solid with the body's material and hides the
  core, and on PC it takes the tint and the glitch the ears take with a
  mood.

`face.json` lists the two bones under `boosters`, with their parents, where
their heads and tips are, and the length.

The validator checks that each flame follows its own bone alone, begins at
the bone's head and ends at its tail, that the head is shut inside the
nozzle, that the bone points down, and that a flame touches nothing but
what its own shin carries, at rest and with the feet turned up and down by
25 and 50 degrees. Measured once more widely, when they were made
(2026-12-06), by counting crossing faces pose by pose: motors and flames
touch nothing but their own shins sitting, crouched, kneeling,
cross-legged, mid-stride, with the knees brought together, or with the
shin and the toes turned as far as the flicker check turns them, and the
flames pass beside the feet hovering with the toes down 26 and 60 degrees
(`dist/bot-review/legs-*.png`, `hover-feet.png`). A foot turned out or
rolled by 10 degrees touches the glow, and by 23 the motor. The glow may be
scaled a fifth wider before it reaches the side of the foot.

### The sprite face

`Packages/net.wirenook.bot/Spec/face.json` is the machine-readable form of
this section; `bot_face.py` is its source.

The front of the head has an opening 40 x 28 pixels (0.3125 x 0.21875 m)
with a backing plate 17.6 mm behind it. The opening and the plate are part
of `Shell`; the sprites that stand before and behind the plate are `Body`. The upper 16 rows are the `eyes`
layer and the lower 12 the `mouth` layer. A sprite is an opaque quad the
size of its layer, with the screen's background colour painted in, so
nothing needs alpha.

- Each layer has a neutral sprite (`eyes.open`, `mouth.flat`) that rests
  2 mm in front of the plate.
- Every other sprite rests behind the plate, inside the closed head, where
  nothing can see it. Hiding `Shell` on its own would bare them.
- A shape key at 1 brings its sprite forward to its own `shownDepth`
  (3.5 mm to 12.5 mm, 0.6 mm apart) and sends the layer's neutral sprite
  back to 3.7 mm behind the plate. Both cross the plate at weight 0.35.
- Where several keys of a layer are on, the sprite standing furthest
  forward covers the others. The order runs from expressions to the blink
  for the eyes, and from expressions to speech for the mouth, so a blink
  covers a happy face and a viseme covers a smile. At silence the smile
  shows again.
- **Every key has a quad of its own**, even where several keys show the
  same picture (`mouth.open-big`, `vrc.v_aa`, `あ`, `あ２`, `□`). A shared
  quad would be pushed out through the front of the head by two such keys
  at once; with a quad each, no combination of weights between 0 and 1 can
  move a sprite past its shown depth. Copies rest 0.1 mm apart so no two
  faces coincide.
- Three overlays lie over the layers and hide nothing: `EyeClosedLeft` and
  `EyeClosedRight` each bring a closed eye over their half of the eyes
  layer, `face.blush` (and `照れ`) two blush marks, and `face.bluescreen`
  the full-screen blue picture for an away state. Drive the bluescreen to 1;
  below that it shows as soon as it stands in front of whatever is shown.
- A key with nothing to show (`vrc.v_sil`, `ハイライト消`, `真面目`, `にこり`,
  `上`, `下`, and the two neutral names `eyes.open` and `mouth.flat`) moves a
  hidden triangle in the middle of the head by 0.1 mm. Blender's exporter
  keeps a key that moves nothing, but what Unity's importer and the
  optimisers downstream do with one was not verified, so none is left
  empty.
- Left and right are the avatar's own: `eyes.wink-left` closes its left
  eye, which is on the right of the screen for someone facing it.

Sprites, back to front:

| Layer | Sprites |
| --- | --- |
| `eyes` | `open` (neutral), `dot`, `sleepy`, `smug`, `sad`, `angry`, `wide`, `happy`, `hearts`, `stars`, `dizzy`, `crossed`, `cry`, `squeeze`, `wink-left`, `wink-right`, `closed` |
| `mouth` | `flat` (neutral), `smile`, `smirk`, `frown`, `wavy`, `cat`, `triangle`, `tongue`, `big-smile`, `pressed`, `narrow`, `wide`, `open-mid`, `small-o`, `medium-o`, `open-big` |
| `overlay` | `lid-left`, `lid-right`, `blush`, `bluescreen` |

Shape keys, in export order after `Basis`:

| Group | Keys | Shows |
| --- | --- | --- |
| Visemes (15) | `vrc.v_sil` | nothing |
| | `vrc.v_pp` | `pressed` |
| | `vrc.v_ff`, `vrc.v_th`, `vrc.v_dd`, `vrc.v_nn` | `narrow` |
| | `vrc.v_kk`, `vrc.v_e` | `open-mid` |
| | `vrc.v_ch`, `vrc.v_ss`, `vrc.v_ih` | `wide` |
| | `vrc.v_rr`, `vrc.v_ou` | `small-o` |
| | `vrc.v_aa` | `open-big` |
| | `vrc.v_oh` | `medium-o` |
| Blink (2) | `EyeClosedLeft`, `EyeClosedRight` | `lid-left`, `lid-right` |
| MMD eyes | `まばたき`, `なごみ` | `closed` |
| | `笑い` | `happy` |
| | `ウィンク`, `ウィンク２` / `ウィンク右`, `ｳｨﾝｸ２右` | `wink-left` / `wink-right` |
| | `はぅ`, `びっくり`, `はちゅ目`, `じと目`, `ｷﾘｯ` | `squeeze`, `wide`, `wide`, `sleepy`, `angry` |
| | `はぁと`, `星目`, `瞳小`, `涙` | `hearts`, `stars`, `dot`, `cry` |
| | `困る`, `怒り` (brows) | `sad`, `angry` |
| | `ハイライト消`, `真面目`, `にこり`, `上`, `下` | nothing |
| MMD mouth | `あ`, `あ２`, `□` | `open-big` |
| | `い`, `口横広げ` | `wide` |
| | `う`, `え`, `お`, `ん` | `small-o`, `open-mid`, `medium-o`, `pressed` |
| | `▲`, `∧`, `口角下げ` | `triangle`, `frown`, `frown` |
| | `ワ`, `ω`, `ω□`, `にやり` | `big-smile`, `cat`, `cat`, `smirk` |
| | `にっこり`, `口角上げ`, `ぺろっ`, `てへぺろ` | `smile`, `smile`, `tongue`, `tongue` |
| MMD other | `照れ` | `blush` |
| By sprite (35) | `eyes.<sprite>` for all 17, `mouth.<sprite>` for all 16, `face.blush`, `face.bluescreen` | that sprite |

The MMD names are all 44 of `Spec/blendshapes.json`. The face-tracking
names of that file, other than the two blink keys, are not on this model.

To add a sprite: draw it in `bot_face.py`, put it in `ORDER` where it
should stand, and name the keys that show it. The opening is deep enough
for the present 16 eye sprites, the overlays and 2 mm to spare; `RECESS` in
`bot_model.py` is the depth.

## Export

`export_bot.py` refuses a file that fails validation, exports with the cass
settings (binary FBX, Y up, Z forward, unit scale declared in the file,
deform bones only, no leaf bones, shape keys, no animation), and bakes the
axis change into the data so that every node is at identity. It then checks
the file three ways and fails on any difference:

- as stored: axes, node transforms, bone nodes against the scene and
  against the skin's bind pose, and the orientation stated on its own terms
  (head above hips, toes ahead of ankles, left arm at FBX +X);
- re-imported: object names, bones and parents, bone positions, triangle
  count, UV layer names, shape key names and sizes, weighted groups, bounds;
- the bot's own promises: exactly the meshes `Body` and `Shell`, the
  material slots of each in order with the triangles each slot carries,
  every shape key of `Body` present and none empty with the distance it
  moves to 0.01 mm, no shape key on `Shell`, and both UV layers of both
  meshes unchanged.

## Not checked here

- Nothing was imported into Unity. That the humanoid importer accepts the
  T-pose, that Unity keeps all 96 blendshapes, and how the hologram and the
  flames look drawn additively are for the Unity side to confirm. So is
  everything about when the flames are lit: here they are only modelled.
- The atlas has one texel of padding round each island and is meant for
  point filtering without mip maps. With mip maps, neighbouring islands
  blend from the second level on.
- Two sprites of one layer both at exactly half weight stand 0.14 mm
  apart. That is enough at conversation distance and may flicker for the
  frames of a blend when seen from many metres.
