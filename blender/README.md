# Blender side of the cass avatar

The model is a kitbash, assembled by script: a CC0 body base, a CC0 face,
and hair, ears, tail and outfit modelled in code around them. Headless
Blender 5.0 scripts build it into `cass.blend`, validate it against the JSON
contracts in `Packages/net.wirenook.cass/Spec/`, and export it to
`Packages/net.wirenook.cass/BlenderExports/`, which Unity imports. There is
no interactive step; everything runs with `blender -b`.

It is built at two fidelity levels from the same generator, on one skeleton:

| Level | File | Export | Body mesh | Triangles |
| --- | --- | --- | --- | --- |
| `full` | `cass.blend` | `cass.fbx` | SiroinoSotai PC (16.7k) | about 61,400, of which 9,400 are on tiles hidden at rest |
| `lite` | `cass-lite.blend` | `cass-lite.fbx` | SiroinoSotai Mobile (3.5k) | about 14,000 shown at rest and 3,000 hidden |

Both have the same objects, bones, shape keys and UV tiles, which is what
lets Unity exchange one for the other at build time. The garments cut from
the body follow its level; hair, ears, tail, boots, skirt and hat are divided
more coarsely in `lite`, which also leaves out the stitched details, the
knit lines of the sweater's ribbing and the folds of the skirt's gathers.
The face is the same mesh in both. Akane's short hair is thinned for `lite`
(`SOURCE_KEEP` in `kitbash/hair.py`), which keeps 32 in 100 of its 9,900
triangles; `full` keeps them all.

## Wardrobes

The generator can dress the same figure in a second set of garments:
`--wardrobe cyber` (`kitbash/cyber.py`) builds `cass-cyber.blend` and
`cass-cyber-lite.blend` and exports `cass-cyber.fbx` and
`cass-cyber-lite.fbx`. `western`, the default, is everything described
below. A wardrobe changes what the six `Outfit_` meshes look like and
nothing else: their names, the tiles they are on, the bones and the shape
keys are the same, and the lite budgets are the level's own, so Unity can
exchange one wardrobe for another by mesh name as it exchanges the levels.

`--wardrobe fancy` (`kitbash/fancy.py`) is of another kind: a bought
outfit that is not in the repository, refitted to this figure. It builds
only where the Unity project has the outfit (found by GUID,
`cass_spec.local_source`), at the full level only, and
`cass-fancy.blend` and `cass-fancy.fbx` are ignored by git. Its garments
keep the outfit's own UVs and are drawn with three materials of their own
(`cass_spec.LOCAL_WARDROBES`), which `validate.py` allows for it alone.

| Mesh | Tile | western | cyber |
| --- | --- | --- | --- |
| `Outfit_Sweater` | `outfit.default.top` | sweater | techwear jacket with a stand collar |
| `Outfit_Shorts` | `outfit.default.bottom` | denim shorts | the same cut in dark cloth |
| `Outfit_Skirt` | `outfit.skirt.bottom` | tiered gingham skirt | short pleated skirt |
| `Outfit_Vest` | `outfit.vest.layer` | suede vest, neckerchief and MERX badge | cropped utility vest |
| `Outfit_Boots` | `outfit.default.shoes` | cowboy boots | platform boots |
| `Outfit_Hat` | `outfit.default.hat` | cowboy hat | headset, wholly below the ears' roots |

An exchanged mesh is skinned to the bones where the avatar has them, so a
wardrobe must not move a bone. That is why the cyber jacket is finished from
the sweater's own shell (`garments.top_shell`), its shorts are the denim
shorts' cut exactly (the top's tube is sized round them, and the skirt's
chains are placed by that tube), its short skirt hangs on the upper two
bones of the long skirt's chains (`build_skirt(ctx, cut)`), and its boots
close their shafts at the height the cowboy boots do, which keeps the skin's
tiles the same. `Body`, `Skin`, `Ears` and `Tail` come out identical in both
wardrobes; `Hair` differs by where its long lengths hang clear of the top.

## Files

| Path | Purpose |
| --- | --- |
| `cass.blend`, `cass-lite.blend` | The model at each level. One collection, `Export`, holds what is exported. |
| `sources/` | The trimmed third-party assets the build starts from (see below). |
| `scripts/intake.py` | Trims the downloaded source archives into `sources/`. |
| `scripts/build_cass.py` | Builds a level from `sources/` and the modules in `scripts/kitbash/`. |
| `scripts/kitbash/` | The generator's modules; each has a docstring that says what it decides. |
| `scripts/cass_spec.py` | Paths, names and loaders for the Spec JSON files. Shared by the other scripts. |
| `scripts/validate.py` | Checks the open `.blend` against the contracts. Runnable, and importable as `validate.validate()`. |
| `scripts/export.py` | Validates, exports the FBX, reads it back and compares it with the scene. |
| `scripts/preview.py` | Renders flat-lit PNG previews for checking a headless session by eye. |
| `scripts/poke.py` | Measures, pose by pose, how far one garment comes out through the one worn over it. |

| Module | What it makes |
| --- | --- |
| `kitbash/body.py` | The skin below the neck, with the size preset baked in and each face tagged with its body segment. |
| `kitbash/face.py` | The head: its parts told apart, set on the body's head joint, re-keyed to the spec's shape key names. |
| `kitbash/decals.py` | Blush strokes, tears and the scribbled eyes, as geometry on the face. |
| `kitbash/atlas.py` | The texture, `Textures/cass-atlas.png` (the painted face, the palette and a patch of gingham), and its normal map. |
| `kitbash/cloth.py` | What the western clothes are made of: a patch of each material in the atlas and its normal map, and how each garment is cut into panels, flattened and laid on its patch. The boots' own strip of the atlas, with their painted stitching. The wear, a picture of cloth's unevenness that does not repeat, its mask, and where each panel lies on it. |
| `kitbash/rig.py` | The armature: the body base's skeleton under the spec's names, plus added bones. |
| `kitbash/shell.py`, `garments.py` | Sweater, shorts and vest cut from the body's own mesh; boots lofted around the leg; the skirt lofted round the hips, with its dark lining and the bones it hangs on; the neckerchief. |
| `kitbash/detail.py` | Stitching, seams, pockets and trims laid onto finished parts as geometry. |
| `kitbash/sweep.py`, `hair.py`, `extras.py`, `hat.py` | Swept strands; the hair, Akane's short and the long modelled under it; ears and tail; the hat. |
| `kitbash/stamp.py` | Marks a `.blend` as generator output and detects hand edits. |

## Commands

Run from the repository root. `BLENDER` overrides the `blender` found on PATH.

```bash
scripts/cass.sh build                            # both levels -> blender/cass.blend, cass-lite.blend
scripts/cass.sh export                           # validate, export and verify both FBX files, refresh Unity
scripts/blender-build.sh --level lite            # one level; --force overwrites a hand-edited file
scripts/blender-export.sh --level lite
scripts/blender-build.sh --wardrobe cyber --level full    # the other wardrobe -> blender/cass-cyber.blend (and -lite)
scripts/blender-export.sh --wardrobe cyber --level full   # -> BlenderExports/cass-cyber.fbx (and -lite)
blender -b --factory-startup blender/cass.blend --python blender/scripts/validate.py    # validate only
blender -b --factory-startup blender/cass.blend --python blender/scripts/preview.py -- --out some/dir
```

`--factory-startup` keeps user add-ons and preferences out of the run.
`validate.py` and `export.py` exit non-zero on any error. `export.py` refuses
to export a file that fails validation, and then checks the FBX it wrote in
two ways:

- As stored, parsed straight from the file, which is how Unity reads it.
  Every non-bone node must be at identity and hang directly off the root, the
  bone nodes and the mesh vertices must be where the scene has them once the
  file is read as Y-up, and the bone nodes must agree with the skin's bind
  pose.
- Re-imported into Blender. Object names, bones and their world positions,
  shape key names and sizes, UV layers, triangle counts, vertex groups and
  bounds must match the scene.

The first check exists because the second cannot see an orientation error in
the bone nodes: Blender's importer rebuilds bones from the bind pose. Run
`preview.py` with `-- --help` for its options (views, extra shots, shape key
values, poses, tile overrides). `--pose down,walk,run,sit,kick` renders one
set of pictures per pose, which is how the clothes are checked in motion
(`reach` is where a headset wearer's arms spend their time, and `knee` a
knee brought up as high as it goes). In a pose the skirt is laid over the
legs as Unity would leave it: the two lifts are turned with the thighs by
the share `skeleton.json` gives them, and then each bone of a chain hangs
as near to how it rests as its hinge allows unless that puts it inside one
of the spec's leg colliders, and is then turned out until it is clear. It
is a stand-in for the constraints and the PhysBones, not a simulation of
them. `--stiff` shows the skirt as a mobile build holds it, with the lifts
and no physics. And
`--tiles outfit.skirt.bottom=0,outfit.default.bottom=1,hair.long=1,hair.short=0,outfit.vest.layer=0`
shows the alternatives to what rests on.

`poke.py` puts numbers on what the pictures show: for each pose, how many
vertices of one garment stand outside the garment worn over it, and how
far (`--pairs Outfit_Sweater:Outfit_Vest`, the default). Only vertices the
outer garment covers at rest are counted, so a sleeve that leaves through
an armhole is not a fault. The vest's armholes were recut by its numbers. Its cavity shading draws
faint marks around the mouth after it has deleted hidden faces; they are not
in the model.

## Source assets

Both are CC0 and credited in `CREDITS.md`. The downloads are kept out of
the repository (`ref/*.zip` is ignored); `intake.py` extracts only what the
build needs into `sources/`, which is committed, so a clone builds without
them. Akane is taken from its FBX, which carries no scripts; of the
character, only the head and the hair are taken: its dog ears and tail,
its body (the same base as this one), its clothes and its other textures
stay behind.

| File | From | Used for |
| --- | --- | --- |
| `sources/siroino-body.blend` | SiroinoSotai 1.0, both FBX files | The body at both levels, its weights and its skeleton. |
| `sources/akane-face.blend` | Akane ver1.0, `FBX/PC_akane.fbx`, the head mesh only | The head, its weights and its 267 shape keys. |
| `sources/akane-face.png` | Akane ver1.0, `TEX/EX3_Body1.png` | The painted part of the atlas. (Akane has no face normal map.) |
| `sources/akane-hair.blend` | Akane ver1.0, `FBX/PC_akane.fbx`, the four hair meshes (front, side, back, the tuft on top) | The short hair, and which of it swings. |
| `sources/siroino-normal-full.png`, `siroino-normal-lite.png` | SiroinoSotai 1.0, the 1k normal map of each level | The body's part of the normal atlas. |

To take a new version of either, replace the archive in `ref/` and run
`blender -b --factory-startup --python blender/scripts/intake.py`
(`-- --only akane --akane FOLDER-OR-ZIP` takes one of them, from anywhere).

What the build changes about them:

- **Body.** The `All_M` size preset and `Breasts_flat` are baked into the
  rest shape and every other shape key is dropped. The
  base's `<Part>_OFF` keys are read first: the vertices each one moves are a
  body segment bounded by edge loops, and those segments become the skin
  zones and the pieces garments are cut from. Its breast bones are folded
  into the chest. It keeps its own UVs, moved into a skin-coloured region
  of the atlas, so that its normal map applies.
- **Head.** Akane was made on this body base at 1.1 times its size, so the
  head is scaled by 1 / 1.1 (`HEAD_SCALE`) and set joint on joint: it is
  the size and in the place its author drew it for this neck. It has no
  neck of its own, only an opening under the jaw, and the body's own neck
  goes up through that and is cut off inside the head (`body.trim_neck`).
  The neck is not reshaped to meet the head: it is the one the head was
  drawn for. The build stops if the opening's edge is not inside the
  neck's surface all the way round (`body.neck_cover`). The parts of the mesh are told apart by which of the
  source's shape keys move them (`PIECES` in `face.py`). The human ears,
  the blush and pallor cards and the joke eyes nothing here uses are
  deleted; the cap of scalp goes to the hair. The source's red eyes are
  recoloured blue and its lashes and brows brown in the atlas; its heart
  and star pupils, its highlights and its crossed eyes are flat-coloured
  from the palette.
- **Head-wear.** The face is small and Akane's hair stands well off it.
  The rabbit ears and the long hair are fitted to a larger skull that is
  not in the model: the same head at `WORN_SCALE`, its top `CROWN_RISE`
  above the head joint. That is where the head they were made for was.
  The hat was fitted to it too and floated above Akane's hair; since
  2026-12-07 it is seated down over the hair itself (`SEAT` and `CROWN`
  in `hat.py`, measured against the hair). The hair is modelled as it
  grows, and how the hat presses it down is a shape key of `Hair`
  (`HairUnderHat`, from `hat.tuck`). The ears root under the crown. The
  hat has no holes for them: Unity moves their roots to `hat.ear_seat`
  while it is worn (`Spec/gestures.json`, `movesWhile`; `build_ears`
  stops if those numbers are not the hat's), and a shape key of `Ears`
  (`EarsUnderHat`) pinches each to a neck there. Both keys rest at 0 and
  are in every wardrobe and level. The capsule in `Spec/skeleton.json`
  that stands for the crown follows `SEAT`, `TILT` and `CROWN` by hand.
- **Figure.** Body and head together are scaled so that the top of that
  larger skull, which is about where the top of the hair is, is at
  `height` in `Spec/proportions.json`, standing `bootHeelHeight` above
  the ground for the boot soles. The face's own skull ends about 8 cm
  lower, under the hair.

The other body-size and nail shape keys of the base are not carried over.
A garment made here fits the baked shape only.

## Editing by hand

`build_cass.py` stamps the scene with the custom property
`wirenook_generated = True` and a digest of the `Export` collection's
content. It overwrites an existing `.blend` only if the stamp is present and
the content still matches the digest. Once a file has been edited by hand it
no longer matches, and the generator refuses unless `--force` is passed.
Validation and export do not depend on the generator, only on the contracts
below, so a hand-edited or hand-made file exports the same way.

The generator is deterministic: what looks random in it (the grain of a
cloth, which tips of the hair fade, how each strip of the fringe hangs) is
drawn from a fixed seed, so the same sources and Spec files give the same
model.

To change how something looks, the numbers are at the top of its module:
the long hair is the `LENGTHS` table in `hair.py` and how the short hair is coloured, thinned and cut is the `SOURCE_` constants there,
the ears and tail are the guides and profiles in `extras.py`, the hat's
dimensions are in `hat.py`, and each garment's cut and its stitched details
are its function in `garments.py`, under the constants named for it
(`NECKLINE` switches the sweater between a crew neck and a scoop). A new
garment is a new function there, on a discard tile of its own; the 4 x 4
grid of tiles is now full.

What the garments owe each other: the sweater is a tube below the arms that
is made wide enough at the hem for its ribbed band to pass round the shorts;
the skirt's top is fitted round that tube and turns in through it
(`SKIRT_FOLD`: it has no waistband, so nothing worn over it can have one
come through), and the vest is the sweater's own shape stood off its
surface, with a hem that hangs outside the top of the skirt. So the
shorts are built first, then the sweater, then
the skirt and the vest (`PARTS` in `build_cass.py`).

## Modelling contracts

`validate.py` checks these, except where noted.

### Scene

- Metres, unit scale 1. The character stands on Z = 0, centred on the origin,
  facing -Y. Its left side is +X.
- The rest pose is a T-pose: arms along X with palms down, legs straight.
  Unity takes the exported pose as its T-pose reference, so the armature must
  not be left posed.
- The collection `Export` contains one armature object named `Armature` and
  the mesh objects, nothing else.
- Every object is at identity (transforms applied). Every mesh is parented to
  `Armature` and has an Armature modifier pointing at it, and no other
  modifier. Export does not apply modifiers, because that would drop shape
  keys.

### Skeleton

- `Spec/skeleton.json` is the source of truth. Its `humanoid` map gives the
  bone name for each Unity `HumanBodyBones` entry, and `extra` lists every
  other bone with its parent. The armature must contain exactly those bones,
  with those parents, all with Deform enabled.
- At most 150 bones (VRChat's Good on PC and Medium on mobile). The model
  has 111, of which 31 are the skirt's; a mobile build cuts the skirt out
  and is left with 77. No leaf or helper bones.
- To add or rename a bone, change `skeleton.json` first. Unity configures the
  humanoid rig from the same file.
- The extra bones:
  - `UpperArmTwist`, `LowerArmTwist` (both sides): the body base's twist
    helpers. They carry weights; Unity gives each a rotation constraint
    from the `twist` entry beside it in the spec.
  - `Ear1` to `Ear3` (both sides), `Tail1`, `Tail2`: physics chains that
    the gesture poses also turn.
  - `HairRoot` and four chains under it, `HairSide1` to `3` and `HairBack1`
    to `4` on each side: one PhysBone on the root swings all four. Of the
    short hair, what its own skeleton lets swing (the back and the long
    locks beside the face) ends on the third bone of each chain, and the
    fringe, the crown and the tuft follow the head; the long hair uses
    them all, the side chains for what falls forward over the chest and
    the back chains for what hangs down the back.
  - `SkirtRoot` under the hips, and five chains of three under it on each
    side: `SkirtFront` and `SkirtThigh` in front of the leg, then
    `SkirtSide`, `SkirtRear` and `SkirtBack` round to behind it
    (`SKIRT_CHAINS` in `garments.py` has the bearings). The bones lie on
    the cloth and are jointed at the seams between the tiers. Each has its
    Y axis down the cloth and its Z axis pointing out from the body, so
    that its X axis lies along the cloth: Unity's PhysBone hinges a bone
    about X, and the skirt has to swing outward. Unity refuses a skirt
    bone rolled any other way. The cloth is shared between the two chains
    it lies between and the two bones either side of a joint; the legs
    carry none of it. The spec's `colliders` are the capsules along the
    legs that push the chains.
- The `Eye.L` / `Eye.R` bones sit deep inside the head, not behind the eyes:
  the irises are shells that slide across the eye whites when the bone
  turns. They point up with Z forward, so in Unity a turn about X is the
  gaze going up or down and about Y sideways. They are behind the
  middle of each iris (`EYE_DEPTH` in `face.py`), not where the source has
  its eye bones, which are at the front of the eyes. The irises stay inside the eye opening at the
  angles Unity uses: 10 sideways, 8 up and 10 down.

### Meshes

- The mesh carrying the face must be named `Body`. MMD worlds look it up by
  that name, and all shape keys live on it. Here it is the head only.
- Other meshes are free to name. The model has `Skin` (the body), `Hair`,
  `Ears`, `Tail`, `Outfit_Sweater`, `Outfit_Shorts`, `Outfit_Skirt`,
  `Outfit_Vest`, `Outfit_Boots` and `Outfit_Hat`; `preview.py --bare` treats
  the `Outfit_` prefix as "garment". Both levels must have the same mesh
  names.
- One material slot per mesh, the same material everywhere, named `cass`. Its
  base colour is `Textures/cass-atlas.png`.
- At most 70,000 triangles at the full level, everything counted, before the
  build removes anything. At lite the tiles that are shown at rest may have
  17,000 between them and the tiles hidden at rest (the alternative skirt,
  long hair and vest) 8,000: the mobile build cuts hidden tiles out of the
  mesh, so an alternative costs it nothing, and the second limit is only
  there to keep the alternatives coarse. What binds the lite level is
  VRChat's 15,000 for Medium on mobile after the build, which
  `scripts/cass.sh verify cass android` checks. Whatever is shown at rest
  counts towards it, so that must not grow at lite; counted from the tiles,
  the model is now about 14,650 after that build.
- Each vertex has one to four bone weights that sum to 1.

### UV layers

Every mesh has exactly two UV layers, in this order.

1. `UVMap` selects the colour from the atlas and must stay inside the unit
   square. A flat-coloured face has all its loops on the centre of one
   swatch (`common.set_swatches`); the head keeps the face texture's own
   UVs, and the body its own, moved into its skin-coloured region. The
   skirt's cloth is the one painted pattern: each of its faces is laid on
   the atlas's patch of gingham by `atlas.gingham_uv`, at one scale, moved a
   whole number of checks so that it fits the patch. A garment
   in `cloth.WORN` is laid on its swatches' patches of cloth by
   `cloth.wear`: cut into panels along the seams its pattern names
   (`cloth.PATTERNS`), flattened as it hangs with the arms let down, each
   panel set to its true size with its grain upright, and each face then
   moved a whole number of repeats onto the patch (`cloth.patch_uv`). A
   face too big for the patch keeps the swatch; a garment with more than a
   tenth of its faces too big keeps its swatches throughout, as the lite
   model's hat does. The western boots are laid on a strip of their own
   (`cloth.boot_uv`): metres along the boot from the rim, and parts of a
   turn round it from the back. Their stitching is `cloth.BOOT_STITCHING`,
   lines in those two measures; build with `CASS_BOOT_GRID=1` set to have
   a ruled grid painted on the strip, which shows on the boot where any
   place on the strip is. Swatch UVs are in `Textures/cass-atlas.json`. To add a colour,
   append a swatch to `cass-palette.toml` (and name it in `metal` there if it is polished metal), re-bake with
   `python modules/wirenook-assets/tools/palette.py Packages/net.wirenook.cass/Textures/cass-palette.toml`
   and rebuild; the build bakes the palette into the atlas and reassigns
   every swatch UV. The `skin` swatch is not the palette's: it is the
   median skin tone of the face texture, so head and body match.
2. `Tile` selects the toggle group. All loops of a face sit inside one tile of
   `Spec/uv-tiles.json`, clear of the tile borders: the whole part of the
   coordinates is (column, row). The fraction is (0.5, 0.5), except on a
   face that wears a patch of cloth, where it is the face's place on the
   wear (`cloth.wear`, `Textures/cass-cloth-wear.png`). Anything that reads
   a tile takes the floor.

Tile assignment (the tile must be valid; which tile a face should use is not
checked):

| Faces | Tile |
| --- | --- |
| Head, neck and collarbones (`Chest_01`), wrists, hands, the short hair's scalp, fringe, crown, tuft and the locks beside the face, ears, tail, blush and tear marks | `always` |
| Skin of the chest and waist (segments `Chest_02`, `Spine`) | `body.torso` |
| Skin from the caps of the shoulders to the forearms (`Shoulder`, `UpperArm` to `LowerArm`) | `body.arms` |
| Skin of the pelvis (`Hips`) | `body.hips` |
| Skin from the top of the thigh to mid-calf (`UpperLeg_01` to `LowerLeg_01`) | `body.legs` |
| Skin from mid-calf down (`LowerLeg_02`, `Foot`, `Toe`) | `body.feet` |
| Irises, highlights, heart and star pupils, the round and the crossed eyes | `face.eyes` |
| Scribbled eyes | `face.eyes_scribble` |
| Sweater, shorts, boots, hat | `outfit.default.top`, `.bottom`, `.shoes`, `.hat` |
| The lengths of the short hair: its back, below the mouth | `hair.short` |
| The long hair, which comes out from under the short hair to the middle of the back (hidden at rest; instead of `hair.short`) | `hair.long` |
| Tiered gingham skirt and its dark lining (hidden at rest; instead of `outfit.default.bottom`) | `outfit.skirt.bottom` |
| Suede vest and neckerchief (hidden at rest; over `outfit.default.top`) | `outfit.vest.layer` |

Which tiles exclude each other is Unity's business; the model only puts
each alternative on a tile of its own. The skirt hides `body.hips` like the
shorts, and nothing is worn under it, so it carries its own darkness: a
lining just inside the cloth, a loose dark shell over the hidden hips that
moves with the legs, and a membrane joining the two.

Unity discards the zones listed under a garment's `hides` while the garment
is worn, so the garment has to reach past the border of those zones. The
body is triangulated, so those borders are saw-toothed by a centimetre or
two. A garment's own rims are never those edges: each is cut straight with
a plane (`Shell.cut`), and bands are grown from the cut. Cloth that has
been relaxed is lifted clear of the skin again (`Shell.clear_skin`), since
skin that is not hidden (collarbones, thighs) would otherwise show through.

Blender shows all tiles at once, so the scribbled eyes cover the normal eyes
in the viewport. `preview.py` deletes the faces Unity would discard before it
renders.

### Shape keys

- `Body` carries a `Basis` key first, then every name in
  `Spec/blendshapes.json`: the visemes, the face-tracking keys and the MMD
  names, spelled exactly (the MMD names include half-width katakana).
- A missing viseme, `core` face-tracking key or MMD name is an error. A
  missing `extended` key, or a key the spec does not list, is a warning. The
  model has all the core keys and five of the extended ones; it has no
  gaze, tongue-direction or throat keys.
- A key that moves no vertex is an error. Keys are relative to `Basis` and
  left at value 0.
- `Left` and `Right` in a key name are the character's left (+X) and right.
- None of the source face's key names are exported. `RECIPES` in
  `kitbash/face.py` rebuilds each spec name as a weighted sum of source
  keys, optionally limited to one side of the face or to one lip. The
  visemes and nearly all the MMD keys are the source's own shapes of the
  same meaning. The source has no tracking shapes: those are put together
  from its expression keys and its mouth and eyebrow sliders, the split
  ones (`LipFunnelUpperLeft` and the like) being one source shape masked
  four ways, and a few are computed (the pupil sizes, the cheek puff, the
  jaw's thrust). To swap the face, write a new table.
- `MouthClosed` follows the ARKit convention: it is the difference between
  "jaw open" and "jaw open with sealed lips", so on its own it pushes the
  lower lip through the upper one.
- `照れ` and `涙` unfold blush strokes and tears that rest collapsed to a
  point inside the head.

## FBX settings

`export.py` exports only the `Export` collection, as binary FBX with Y up and
Z forward, unit scale declared in the file (`FBX_SCALE_ALL`), deform bones
only, no leaf bones, primary bone axis Y and secondary X, no animation, shape
keys included, modifiers not applied, textures not embedded.

Blender's exporter normally expresses the axis change as a -90 degree X
rotation on the armature object. `export.py` rotates the mesh and bone data
into Y-up instead, in memory, so every node in the FBX is at identity and
Unity imports `Armature` with no rotation and scale 1. The exporter writes
bone nodes from the pose, so the pose is refreshed after the rest bones are
rotated; skipping that exports a character lying on its back. The `.blend`
itself is not modified.
