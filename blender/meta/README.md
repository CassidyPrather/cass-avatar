# The meta figure

A low-polygon game master in a hooded robe, in the wirenook.net style of the
robot (`blender/bot/`): flat faces, pixels painted on instead of detail
modelled. The hood is deep and there is nothing in it: no face, no visemes,
no shape keys. It also comes in two looks with theatre masks in the hood, swapped by the hands
(see [Looks](#looks)). Over the shoulders a short mantle with a sigil on the back;
under it a long robe with a stole of runes down the front, a belt with a
book and a pouch, wide sleeves, wrapped hands and boots. Every vertex and
texel is made by the scripts in this folder; nothing is modelled by hand and
no third-party asset is used. The only inputs are the wirenook palette and
the cass avatar's humanoid bone names.

| | |
| --- | --- |
| Mesh | `Body`, one skinned mesh with one material, `meta` |
| Triangles | 1,878 (limit 5,000); 2,168 in the look `comedy`, with its eight masks, and 2,072 in `tragedy` |
| Vertices | 1,003 in Blender; 1,269 and 1,219 in the looks |
| Bones | 65 (limit 75): 51 humanoid, `HeadVisual`, 4 that only sway, and 9 for the masks |
| Shape keys | none |
| Textures | `meta-atlas.png`, `meta-atlas-emission.png`, `meta-atlas-tint.png`, 256 x 256, for point filtering; 162 rows are used |
| Height | 1.75 m to the top of the hood; the view position is at 1.59 m |

## Commands

Run from the repository root. Blender 5.0 is not on PATH on this machine.

```bash
BLENDER="/c/Program Files/Blender Foundation/Blender 5.0/blender.exe"
"$BLENDER" -b --factory-startup --python-exit-code 1 --python "$PWD/blender/meta/build_meta.py"     # model, textures, Spec
"$BLENDER" -b --factory-startup --python-exit-code 1 --python "$PWD/blender/meta/export_meta.py"    # validate, export, read back
"$BLENDER" -b --factory-startup --python-exit-code 1 --python "$PWD/blender/meta/render_meta.py"    # pictures in dist/meta-review/
"$BLENDER" -b --factory-startup blender/meta/meta.blend --python "$PWD/blender/meta/meta_validate.py" # validate only
# and each look, after the plain figure: the same three with `-- --look comedy`, `-- --look tragedy`
```

Each exits non-zero on any error. `build_meta.py --force` overwrites a
`.blend` that was edited by hand; `--draft` saves one that fails validation.
`render_meta.py -- --only idle,hues` renders some of the sheets (`rest`,
`idle`, `head`, `hands`, `fists`, `far`, `point`, `walk`, `sit`, `reach`,
`arms`, `hues`); `--tag=-before` adds a suffix to their names, to keep a
sheet from before a change, and `--look` adds the look's name. `far` is the
figure as tall on the screen as it is at ten metres and at twenty, each
pixel drawn large: what a look has to be told apart by; for a look it
also draws `masks-far`, every mask in the hood at those two sizes, side
by side. `META_PACKAGE=dist/staging` in the environment sends everything
the build and the export write under the package to that folder instead,
for work in progress while Unity is busy or must not see it; a `.blend`
built that way refers to the textures there (`--output` and `--blend`
name it).

## Files

| Path | Purpose |
| --- | --- |
| `build_meta.py` | Builds everything and saves `meta.blend`. Also writes the three textures and the two Spec files. |
| `meta_model.py` | The design: bone positions, the shape of every part, how each bends and how it is painted. |
| `meta_geo.py` | What cloth needs on top of the robot's kit: mirrored halves welded into one solid, strips and fans turned outward by an interior point, paints that know the face they are painting, and parts drawn as worn and stored as they rest. |
| `meta_pose.py` | Poses of the arms as turns of bones: the ends of what a player does. The `arms` sheet and the validator share them. |
| `meta_spec.py` | Paths, names, the humanoid map, the extra bones and the signature colour. |
| `meta_validate.py` | Checks an open `.blend` against the contract below, and poses it to see that no sleeve comes through the mantle and that no two faces would flicker (`blender/bot/bot_overlap.py`). The build and the export both gate on it. |
| `export_meta.py` | Exports the FBX and verifies the file. |
| `render_meta.py` | Review sheets: views, close-ups, poses, and the signature colour turned to other hues. |
| `meta.blend`, `meta-comedy.blend`, `meta-tragedy.blend` | Generator output, stamped like `cass.blend`: the plain figure and each look. Do not edit; change the scripts. |

Everything else the build writes goes under `meta_spec.PACKAGE`, which is
the avatar's package, `Packages/net.wirenook.meta-avatar`: `Textures/`,
`Spec/skeleton.json`, `Spec/model.json`, `BlenderExports/meta.fbx`. After
exporting, `scripts/cass.sh rebuild` makes the Unity side again
(`Editor/MetaBuild.cs` there), which is also what saves the new rest poses
with the model's import settings.

The robot's kit (`blender/bot/bot_geo.py`: the pixel canvas, the atlas
packer, the PNG writer, the mesh builder) and three modules of the cass
pipeline (`cass_spec`, `kitbash/stamp.py`, `export.py`) are imported, not
copied. A change to how cass is exported, or to the robot's kit, changes
this model too.

## How it is built

One pixel is 1/128 m and one texel of the atlas covers one square pixel of
surface, as on the robot. Faces are flat-shaded and unwrapped by projection
onto their own plane.

Unlike the robot, most of this figure bends. The robe, the torso, the
mantle, the cowl and the hood are each built as their left half, from the
middle of the front round to the middle of the back, and mirrored into the
same solid, so they are welded along the middle and the right side shares
the left's texels. A solid's weights are a function of where a point is;
under the mirror, `.L` and `.R` are swapped in whatever it returns.

- **The robe below the belt** follows the legs: at the hips it is the
  hips', below them it goes over to the thighs and at the knee to the
  shins, and across the figure it goes from the left leg to the right over
  14 pixels, so the middle of the front and the back hang between the legs.
  It is pleated: every other corner of its outline stands out and the ones
  between stand in, more towards the hem. There are no legs inside it. Its
  underside is closed, dark, and the boots come out through it.
- **The mantle** is two things sewn together. The bib, front and back,
  hangs from the chest (and near the shoulders partly from the shoulder
  bone) and keeps inside x = 12.5 pixels wherever an arm could come. The
  cap on each shoulder is six points that belong to the upper arm alone:
  they turn with it rigidly, standing clear of the sleeve, so the arm can
  never come through them. The faces between bib and cap are the slack,
  and stretch. Cloth that only half follows an arm is what an arm comes
  through: before 2026-11-27 the mantle followed the upper arm by up to
  55 %, and an arm raised above the shoulder or brought forward went
  through it.
- **The mantle is drawn as it is worn**, with the arms hanging 76 degrees
  below the T-pose, because that is how it is seen. `on_arm` gives a cap
  point both as worn and at rest; the builder's `worn` turns, unwraps and
  paints the faces in the worn shape and stores the rest shape, so the
  trim keeps its width with the arms down. In the T-pose the caps stand up
  like the corners of a collar; that is the rest pose, not a look.
- **The hood** is cross-sections from its rim back to its point, with a lip
  round the opening and a dark hollow 13 pixels deep behind it, closed by a
  black back.
- **The sleeves** widen to a cuff that hangs lower than it rises, hollow
  like the hood, with the wrapped wrist coming out of the dark.
- **Each finger is one skinned tube**, from a ring inside the hand to its
  tip, with a ring at the knuckle and at each joint. A joint's ring
  follows the two bones that meet there half each, so a bent finger bends
  as one piece; the ring inside the hand follows the hand alone, so the
  knuckle bends out of the palm instead of opening a gap at it. Before
  2026-11-28 each segment was a box of its own on its own bone, and a
  curled finger came apart into them. Each ring is a step smaller than
  the one before it and no two neighbouring fingers are one thickness, so
  the backs of two fingers brought together never share a plane.
- The palm, the wrist, the boots, the belt's buckle, the book and the
  pouch are rigid solids, one bone each, as on the robot. The toe of a
  boot is a step narrower than the boot: boxes of one size hinged about
  the middle of the face they share keep their sides in one plane however
  far the hinge turns, and where they then overlap the sides flicker
  (z-fighting). Before 2026-11-27 the fingers and the toes did.

A paint is given the face it paints: where each corner lies on its canvas.
That is how the mantle's trim follows an edge that slopes, how a fold
darkens towards the corner that stands in, and how the stole and the sigil
sit exactly on the seam, half on each side. Faces that carry a seam are
placed on their island so that the seam is a texel boundary.

The build is deterministic: no randomness, no iteration over sets, and a PNG
writer without metadata.

## Looks

A look is the same figure dressed otherwise: `meta_spec.LOOKS`. Each is a
model of its own on the same skeleton, with the same one mesh `Body`, the
same material and the same atlas, saved as `meta-<look>.blend` and exported
as `BlenderExports/meta-<look>.fbx`. Every build paints every look into the
one atlas, so the three can be built in any order and the textures come
out the same. In Unity a variant names a look as its `wardrobe` in
`Spec/variants.json` and its build exchanges the mesh by name
(`MetaBuildPlugin`, as cass's does for its wardrobes); `Spec/model.json`
lists the looks. They are named for what is worn and not for who wears
it: which avatar wears which is that file's to say.

Both looks carry a theatre mask in the hood, 5.5 pixels behind the plane of
its rim and 4 in front of its black back: in fact all eight masks of
`meta_model.MASKS`, standing in the one place, each on a bone of its own
(`Mask.<name>`) under one holder (`Masks`) under `HeadVisual`. Unity shows
one at a time and swaps them as the wearer's hands make cass's gestures
(`Packages/net.wirenook.meta-avatar/Spec/masks.json`), and the holder puts
them all away (Presence ▸ Mask in the menu); a look rests in the mask it is named for (`meta_model.RESTS`).
The plain figure has the bones and nothing on them.

A mask is a thin bowed plate, and whole: nothing is cut out of it. Its
eyes and its mouth are **painted on it as holes**, in pixels, as
everything small on this figure is painted and not modelled. A hole is
the black of the hood's back, which is what showed through one that was
cut. Along the lower edge of a hole that has room for it (an open mouth,
a round eye) a pixel is the hood's cloth in the dark instead, as if a
little light fell in from above; a small or thin hole (an arched eye, a
heart, a slit) is left black, because the shade would eat its shape. An
eye that is lit round its edge has that edge painted in the signature
colour, glowing, so it turns with the wearer's hue like the trim.

Each mask is given as its left half: an outline, the columns where the
plate folds so that it bows, and its picture, rows of characters with a
texel to each, a pixel seen from in front (`meta_model.PICTURE` has the
characters every mask shares; a mask adds its own colours). The picture
is one island. A mask whose halves differ (the wink) gives a second
picture for its right half, on an island of its own; the plate is the
same on both sides. The top edge of an outline may come back down to the
middle (`crown`: the notch between the fury's horns), which is the
plate's edge and not a hole. The plate is one flat quad to a strip
between two folds, triangles from there out to the corners of the
outline, and four faces for the nose: 34 to 40 triangles a mask.

Until 2026-12-06 the eyes and the mouths were cut through the plate, at
about 270 triangles a mask. The cuts were what gave a spectre its face:
a spectre is drawn in one colour without its texture. The spectre's
shader now does that from the texture instead: paint that is black (a
hole, here and at the back of the hood) gives no light, so a spectre's
mask has its eyes and mouth (`PresencePreview` in the harness shows it).
The lighter row along a hole's lower edge is not black and is lit with
the plate. On a phone a spectre is a flat glow in another material, and
there its mask is a blank plate in its outline: which mask it is can be
told only as far as the outlines differ (round, long, horned, pointed).

| Mask | Shown by | What it is |
| --- | --- | --- |
| `comedy` | happy, excited, hungry | The laughing one: round and wide, ivory, arched eyes lit round their edges in the signature colour, a broad open crescent of a mouth, brass brows and lips, a jewel on the forehead. |
| `tragedy` | sad, sleepy sad | The weeping one: long and narrow, pale and cold, eyes drooping to the outside, a tear in the signature colour under each, the mouth drawn down. |
| `serene` | sleepy happy, sleepy content | Mint, a long calm oval, its eyes shut and drooping outward, a small closed smile, a crescent moon on the brow. |
| `fury` | angry | Red and angular, horned, its eyes slanting down to the middle and lit warm, a snarl with a white fang either side. |
| `fright` | afraid, flummoxed | Yellow and round, its eyes wide and round, a round O of a mouth, brows wavering, a drop of sweat. |
| `sly` | smug | Lavender with a pointed chin, its eyes half shut under level lids, a long thin smile. |
| `adoring` | heart eyes | Pink, its eyes hearts edged in the signature colour, a round of colour on each cheek. |
| `wink` | wink, either | Sky blue, its left eye open and round, its right shut under a pressed brow, a star on that cheek. |

The masks add 290 triangles to a look (2,168 in all for `comedy`).

| Look | Rests in | Else |
| --- | --- | --- |
| `comedy` | `comedy` | The mantle, as on the plain figure. |
| `tragedy` | `tragedy` | No mantle (`meta_model.CAPED`): the robe and the cowl alone, so that it is told from the other by its shoulders before its face can be read. |

The two are the classical pair because their difference is the one thing
that survives distance: a dark shape that turns up at its ends against one
that turns down. At ten metres (`far`) each mask is about 23 pixels tall
and the mouths still read; at twenty the masks are a pale round and a pale
long patch, and the mantle is what tells the figures apart. `render_meta.py
-- --look comedy --only masks` draws every mask, worn in turn.

## Contract

`meta_validate.py` checks all of this.

### Scene and skeleton

- Metres. The figure stands on Z = 0 facing -Y, its left side at +X, in a
  T-pose with palms down. Collection `Export` holds the armature `Armature`
  and the mesh `Body`, both at identity; the mesh is parented to the
  armature and has one Armature modifier. In the FBX both hang directly off
  the root.
- Bones: the humanoid map of `Spec/skeleton.json` (the cass names, without
  the eyes), and five more.
- **`Head` carries nothing.** A player's voice and nameplate follow the
  humanoid head bone, and this avatar moves it away on purpose, per viewer,
  to go unheard. So nothing is weighted to `Head` and it has no children.
  Everything of the head (the hood) is on `HeadVisual`, which rests exactly
  where `Head` does, under `Neck` beside it. Unity must make `HeadVisual`
  follow `Head` (a rotation constraint is enough; they share a parent and a
  position) and hide it from its wearer (`VRCHeadChop`, scale 0), because
  VRChat only shrinks `Head` itself in first person.
- `Sway.Hood`, `Sway.Hood.001` (under `HeadVisual`): the hood's point.
  `Sway.Sleeve.L`, `Sway.Sleeve.R` (under the lower arms): the lobe of each
  cuff, which should hang whichever way the arm turns. They are for physics
  and optional: left rigid, the figure still looks right. A build for
  mobile can leave the physics out; the bones cost nothing but their count.
- Knees are 0.6 pixels in front of the line from hip to ankle and elbows
  0.5 behind the line from shoulder to wrist, so that IK bends them the
  right way.

### Mesh

- One mesh, `Body`, one material slot, `meta`, no shape keys.
- Triangles and flat convex quads only; at most 5,000 triangles.
- UV layers `UVMap` and `Tile`, in that order. `UVMap` is the atlas. `Tile`
  has every corner at (0.5, 0.5), inside the tile the shared wirenook
  material never discards.
- At most four bones to a vertex, weights summing to 1. Every finger bone
  and every sway bone is followed by something.
- **A look wears every mask**, each on its own `Mask.<name>` bone alone;
  the plain figure wears none. A look has the mantle or has not, as
  `meta_model.CAPED` says.
- **No two faces lie in one plane over the same ground** (two masks
  excepted: they are never shown together), at rest or with
  the joints bent: the fingers curled and fanned, the hand, forearm, shin,
  foot and toes turned, 51 poses (`blender/bot/bot_overlap.py`, which says
  what counts). Such faces flicker.
- **No sleeve comes through the mantle** with both arms in any of eleven
  poses (`meta_pose.CHECKED`): straight up, raised, hands on the head, up
  with the shoulders shrugged, the T-pose, forward, forward and up, a hand
  before the face, crossed, hanging, and held back. The validator poses
  the armature and looks for a face of the sleeves crossing a face of the
  mantle; the mantle's dark underside is left out, since it closes the
  mantle from the middle of the body and passes through the arms by
  design. For this the `.blend` keeps, on every face, which part it is
  (the attribute `part`, with the names in the mesh's `parts`); neither is
  exported.

### The signature colour

The trim, the runes, the gems and the lit ends of the index fingers are one
colour, which the wearer changes in game.

- In the atlas they are painted in **one hue, 185 degrees (0.5139)**, at
  four strengths: `sig-hi`, `sig`, `sig-lo`, `sig-dim` (`Spec/model.json`
  has their values). Nothing else in the atlas uses those colours.
- `meta-atlas-tint.png` is white on exactly those texels. Turning the hue
  of the texels under it by (wanted hue - 0.5139) gives any other signature
  colour with its light and dark kept; `render_meta.py -- --only hues`
  does that with a Hue/Saturation node and is the picture to compare with.
- `meta-atlas-emission.png` is white on the subset that glows: the runes
  of the stole and the hem, the dots of the trim, the sigil, the gems, the
  fingertips. The build fails if anything glows that is not in the tint
  mask, so emission taken from the turned colour always follows the wearer.
- The cloth is dark and near neutral (the palette's `grey-dark` and
  `night-4` families) so that any hue sits on it.

`Spec/model.json` also gives the view position, the middle of the hood's
opening, and the ends of the index fingers in the T-pose, in Unity's frame.

## Export

`export_meta.py` refuses a file that fails validation, exports with the cass
settings (binary FBX, Y up, Z forward, unit scale declared in the file,
deform bones only, no leaf bones, no animation), and bakes the axis change
into the data so that every node is at identity. It then checks the file as
stored and re-imported, as the cass and robot exports do, and this model's
own promises: the one mesh and slot, no shape keys, both UV layers
unchanged, every bone with its parent, and nothing weighted to `Head`.

## Not checked here

- Nothing was imported into Unity. That the humanoid importer accepts the
  T-pose and a head bone without weights is for the Unity side to confirm.
- The poses in the review sheets are turns of bones, not VRChat's IK.
- The robe has no legs inside and follows the legs it hides. Walking and
  sitting look right in the sheets; a deep crouch or a high kick will
  stretch it, and the stole widens between the legs in a long stride.
- The mantle is checked against the sleeves and nothing else. With an arm
  straight up, its cap and the slack beside it fold into the cowl and the
  top of the chest, and with a hand on the head the arm is in the hood:
  cloth in cloth, not an arm through cloth.
- An upper arm twisted more than about 45 degrees about its own length
  while it hangs takes a corner of its cap round with it, and the slack
  behind that corner cuts the back of the sleeve. So does an arm brought
  across the chest far enough to be in the bib. Neither is in the checked
  poses.
- The poses turn the upper arm and, in one, the shoulder. VRChat's IK
  also turns the shoulder a little whenever the arm is raised; the bib
  follows the shoulder bone by up to 60 % for that, and it has not been
  seen in the game.
- With the cuffs' sway bones rigid, the lobe of a cuff points at the hip
  when the arm hangs, and its tip rests against the robe, the book and the
  pouch, a pixel or two into them.
- The atlas has one texel of padding round each island and is meant for
  point filtering without mip maps.
