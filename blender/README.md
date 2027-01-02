# Blender side of the cass avatar

The model is a kitbash, assembled by script: a CC0 body base, a CC0 face,
the hair, ears and tail that Cor modelled by hand
(`cass-rigged-clothes.blend`), and an outfit modelled in code around them. Headless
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
the body follow its level; boots, skirt and hat are divided
more coarsely in `lite`, which also leaves out the stitched details, the
knit lines of the sweater's ribbing and the folds of the skirt's gathers.
The face is the same mesh in both, and so are Cor's hair, ears and tail
(`kitbash/bunny.py`). Akane's short hair, the other hairstyle until
2026-12-20, is retired; it was 9,900 triangles at `full`. The triangle counts in the
table were measured before the hair, ears and tail became Cor's
(2026-12-11) and have not been taken again.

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
`cass_spec.local_source`), at both levels (`KEEP` says how much of each
piece the lite one keeps), and `cass-fancy*.blend` and
`cass-fancy*.fbx` are ignored by git. Its garments
keep the outfit's own UVs and are drawn with three materials of their own
(`cass_spec.LOCAL_WARDROBES`), which `validate.py` allows for it alone.

The refit scales the outfit at each height by how wide this figure is there
against the figure the outfit was made for (`_stations`). Below the waist
that has to be measured across the whole pelvis and the tops of the thighs,
from `PELVIS_FROM` up. It was measured on the trunk's skin alone, which
ends where the legs begin, so at the hips, where this figure is widest, the
trousers were scaled by 1.11 and stood 4 cm inside the body between a
fitted waist and fitted thighs: a roll and a pinch that earlier attempts at
the hips could not move, because they did not change what was measured. The
cape and the coat tails take the same scale below the hips, about 1.5, and
hang wider than they did.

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
tiles the same. `Body`, `Skin`, `Hair`, `Ears` and `Tail` are built the
same way in both wardrobes: none of them is fitted to the clothes.

`--wardrobe casual` (`kitbash/casual.py`) is Cor's clothes: a high-necked
sweater, shorts, socks and heeled boots, which Cor fitted and weighted to
this body in `cass-rigged-clothes.blend`. The sweater, the shorts and the
socks are Cor's own; the boots are from ShimaeWorkShop's CoatSet, which is
CC0 (`CREDITS.md`). It builds `cass-casual.blend` and
`cass-casual-lite.blend` and exports `cass-casual.fbx` and
`cass-casual-lite.fbx`, which belong in the repository as the cyber
wardrobe's do: nothing in it is bought. Like `fancy` it is built as the
western wardrobe, which makes every bone, and each `Outfit_` object is then
replaced under its own name (`casual.dress`). Unity exchanges meshes by
name, so every garment name has to be some piece of it. The third column is
the `prairie` wardrobe, described below:

| Mesh | casual | prairie |
| --- | --- | --- |
| `Outfit_Sweater` | the sweater's knit | the same, tucked into the skirt |
| `Outfit_Skirt` | the sweater's ribbing: neck, cuffs and hem | the tiered skirt |
| `Outfit_Shorts` | the shorts | the sweater's ribbing: neck and cuffs |
| `Outfit_Boots` | the boots' uppers and laces, and the socks | the same, with the soles and heels |
| `Outfit_Hat` | the boots' soles and heels | the hat, on `outfit.default.hat` |
| `Outfit_Vest` | the vest and the bandana, on `outfit.vest.layer` | the same, the vest hanging over the skirt |

What each piece is cut from, its tile and how much of it the lite level
keeps are in `WARDROBES` in `casual.py`.

`--wardrobe prairie` is the second outfit of the same module, a western one
after a drawing of Cor's: Cor's sweater and boots with a tiered gingham
skirt and a hat. It builds and exports `cass-prairie` and
`cass-prairie-lite`. The vest, the bandana, the pin, the skirt and the hat
are in `cass-vest-and-skirt.blend`, each laid out for its own finished
picture in `art/casual/`; the skirt and the hat have a second, lighter mesh
there for the lite level.

Where these two differ from the wardrobes above:

- The vest and the bandana come off (`outfit.vest.layer`), and the prairie
  hat (`outfit.default.hat`). Nothing can be worn in place of the shorts,
  the skirt or the boots, so they are on `always`. The casual wardrobe has
  no hat (`plainWardrobes` in `Spec/gestures.json`). The prairie one rests
  with its hat on, and Android and iOS keep both it and the vest
  (`wardrobeRests` in `Spec/uv-tiles.json`).
- The pin is polished brass, which only the avatar's own material draws, so
  it is joined into the skin's object, on the vest's tile
  (`casual.finish`).
- The tiered skirt and the hem of the vest are carried by the legs with
  constraints and not by physics (`kitbash/carried.py`), so they go with
  the legs in the same frame and on every platform. On PC the lowest part
  of the skirt swings a little besides (`hem` in `Spec/physics.json`). The
  bones for it are in every wardrobe's skeleton; the build drops those
  nothing hangs on.
- Skin the prairie outfit can never bare is left out of its model
  (`casual._bare`), and a dark cover closes the skirt off inside.
- The ears come up through the crown of the prairie hat where they grow,
  and are not moved or pinched. The shape keys the western hat uses are
  made again for it (`casual._under_hat`): `EarsUnderHat` draws the tufts
  together inside the crown, and `HairUnderHat` keeps the hair under the
  hat and over the scalp. Its poses and what Unity does with them are under
  `inWardrobe` in `Spec/gestures.json`.
- The sweater does not follow the arms' twist helpers (`LOOSE` in
  `casual.py`): what Cor painted on `UpperArmTwist` and `LowerArmTwist` is
  given to the arm bones they belong to. A helper turns part of the way
  with the wrist, which keeps skin from wringing; a loose cuff weighted
  between a bone that turns and one that does not is wrung instead, and
  lost a quarter of its width at a full turn of the wrist. A sleeve stays
  round the forearm and the hand turns inside it. The cuff itself leans the
  way the hand is bent, on a bone that only leans (`Cuff`, `tilt` in
  `skeleton.json`; `carried.cuff_weights`). `cuffs.py` measures both
  faults, and `preview.py --pose wrist,wrist2,wrist3` shows them.
- The forearm's skin is hidden under a sleeve, but for the last 40 mm
  before the wrist (`WRIST_SHOWS`): a cuff that leans can be looked into.
- The boots are short, so the skin from just under the top of the socks
  upward is moved from `body.feet` to the leg's tile (`SOCK_COVER`).
- Nothing of it is on the palette. Each garment is drawn from a picture of
  its own in `art/casual/`: the shorts' is Cor's bake, and
  `scripts/bake_casual.py` bakes the sweater's, the socks' and the boots'
  from the materials in Cor's file. The pictures share a sheet with the
  hair (`cass-hair-casual` and `cass-hair-prairie`, below), so these
  wardrobes have no more materials than any other. Cor's own layouts overlap and repeat, so the bake and the
  build both move each panel to a place of its own (`casual.lay_out`,
  `PLACES`).
- The garments are modelled once, finely. The lite level keeps a part of
  each (about a tenth to a third of the triangles), but for the socks,
  which are a few faces as they are.
- The boots have a block heel and a platform. The feet are drawn down into
  them by Cor's shape key `High Heels`, which is these wardrobes' resting
  shape, and the whole figure, skeleton included, is stood up by the height
  of the sole (`casual.stand`): 81 mm. Before that the thighs are made
  35 mm longer (`casual.lengthen`, `heeledThigh` in
  `Spec/proportions.json`), since heels raise the eyes, which VRChat sizes
  an avatar by, and not the legs. These are the wardrobes that move
  bones. Unity takes the skeleton's rest, the Avatar description and a
  raised viewpoint from the wardrobe's own export for a variant that wears
  it (`CassBuildPlugin.Stand`).

## Files

| Path | Purpose |
| --- | --- |
| `cass.blend`, `cass-lite.blend` | The model at each level. One collection, `Export`, holds what is exported. |
| `sources/` | The trimmed third-party assets the build starts from (see below). |
| `cass-rigged-clothes.blend` | Cor's working file: the hair and its cap, the ears, the tail and the casual wardrobe, modelled by hand on a copy of this generator's skeleton. `kitbash/bunny.py` and `casual.py` take their meshes from it. Not generator output; never overwritten by a build. |
| `cass-vest-and-skirt.blend` | The vest, its pin, the bandana, the tiered skirt and the western hat of the casual and prairie wardrobes, on this generator's skeleton before it is stood up on heels. `casual.py` takes its meshes from it. Not generator output; never overwritten by a build. |
| `textures/` | The pictures `cass-rigged-clothes.blend`'s materials are drawn from, which it links by relative path (`textures/README.md`). |
| `cass-new-hair.blend` | Cor's earlier working file for the hair, ears and tail. The generator no longer reads it; it is kept as their source. |
| `poses/` | Cor's lists of bone rotations for testing that file by hand (`poses/README.md`). |
| `scripts/intake.py` | Trims the downloaded source archives into `sources/`. |
| `scripts/build_cass.py` | Builds a level from `sources/` and the modules in `scripts/kitbash/`. |
| `scripts/kitbash/` | The generator's modules; each has a docstring that says what it decides. |
| `scripts/cass_spec.py` | Paths, names and loaders for the Spec JSON files. Shared by the other scripts. |
| `scripts/validate.py` | Checks the open `.blend` against the contracts. Runnable, and importable as `validate.validate()`. |
| `scripts/export.py` | Validates, exports the FBX, reads it back and compares it with the scene. |
| `scripts/preview.py` | Renders flat-lit PNG previews for checking a headless session by eye. |
| `scripts/poke.py` | Measures, pose by pose, how far one garment comes out through the one worn over it. |
| `scripts/sway.py` | Holds every PhysBone chain of `Spec/physics.json` at its limit, blown each of the four ways a run can blow it, renders each and counts what the chains then go through. |
| `scripts/gesture_poses.py` | Renders every ear and tail pose of `Spec/gestures.json` on a built model, bare-headed, and with `--worn outfit.default.hat` under the hat. |
| `scripts/bake_casual.py` | Bakes the casual wardrobe's sweater, socks and boots from Cor's materials to one picture each in `art/casual/`. Run it after Cor changes one of them, then `make_hair_sheets.py`, then build. |
| `scripts/make_hair_sheets.py` | Lays out the pictures the hair, ears and tail are drawn with, from `art/hair/` and `art/casual/`. Plain Python with Pillow; no Blender. |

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
| `kitbash/bunny.py` | Cor's hair, ears and tail, taken from `cass-rigged-clothes.blend` into every wardrobe as `Hair`, `Ears` and `Tail`: the hair's parting, its six chains and their weights, the ears widened at the foot, their shape key for the hat, and the material of their own they are drawn with. |
| `kitbash/hair.py` | The middle of the skull that head-wear is placed by (`skull_centre`). It made Akane's short hair until that was retired. |
| `kitbash/sweep.py`, `hat.py` | Swept strands (the neckerchief's ends); the hat. |
| `kitbash/casual.py` | The casual and prairie wardrobes: Cor's sweater, shorts, socks and heeled boots, and the vest, bandana, tiered skirt and hat made to go with them, put in place of the western garments, thinned for `lite`, and the figure given longer thighs and stood up on its heels. |
| `kitbash/carried.py` | The bones that carry the tiered skirt, the rodeo skirt and the vest's hem with the legs, and the sweater's cuffs with the hands, and their weights. |
| `cuffs.py` | Counts what of the hand crosses the sweater's cuffs, and how far the sleeve is wrung, over 28 poses of the wrist. Fails past its limits. |
| `kitbash/rodeo.py`, `sewing.py`, `../rodeo_trims.py` | The rodeo wardrobe: the stage costume, cut from the body and lofted round it at either level; what cuts, gathers, pipes and fringes it; and the plain colours of its trimmings. |
| `kitbash/stamp.py` | Marks a `.blend` as generator output and detects hand edits. |

## Commands

Run from the repository root. `BLENDER` overrides the `blender` found on PATH.

```bash
scripts/cass.sh build                            # every wardrobe (western, cyber, casual, prairie, rodeo; fancy where its outfit is) at both levels
scripts/cass.sh export                           # validate, export and verify every FBX file, refresh Unity
scripts/cass.sh sway [DIR]                       # every chain at its limit and every ear pose, in pictures (default dist/validation/sway)
python blender/scripts/make_hair_sheets.py       # the hair's sheets again, after a picture in art/hair/ or art/casual/ changes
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
(`reach` is where a headset wearer's arms spend their time, `knee` a
knee brought up as high as it goes, and `wrist`, `wrist2` and `wrist3` are
`reach` with the hands turned a quarter and a half turn and bent, the
twist helpers turned as Unity's constraints turn them). In a pose the skirt is laid over the
legs as Unity would leave it: the two lifts are turned with the thighs by
the share `skeleton.json` gives them, and then each bone of a chain hangs
as near to how it rests as its hinge allows unless that puts it inside one
of the spec's leg colliders, and is then turned out until it is clear. It
is a stand-in for the constraints and the PhysBones, not a simulation of
them. `--stiff` shows the skirt as a mobile build holds it, with the lifts
and no physics. And
`--tiles outfit.skirt.bottom=0,outfit.default.bottom=1,outfit.vest.layer=0`
shows the alternatives to what rests on.

What swings on PhysBones (the hair, the ears, the tail) cannot be run
outside VRChat either, but the worst it can do can be seen. A chain that
lags behind a wearer running flat out, or is thrown by a turn of the head,
comes to rest against its angle limit. `sway.py` holds every bone of every
chain that `Spec/physics.json` gives numbers for at that limit, leant the
way the spec leans it, blown towards the back, the front, the left and the
right in turn (running forwards, backwards and to each side). For each it
renders the figure from the front, the side and the back
(`sway_<way>_<view>.png`, and the tail close up in `sway_<way>_tail.png`)
and prints how many of the vertices of `Hair`, `Ears` and `Tail` that
swing are then more than 4 mm inside the head, the body or a garment, and
how deep the deepest is. The count at rest is printed first, and what
matters is how much worse a direction is than rest: Cor's hair lies on the
head and its ends on the chest, so some of it is inside something as it
rests. It is not a simulation. Colliders are not applied, so where a chain
has one the game stops it sooner than the picture shows.

`gesture_poses.py` turns and moves the ear and tail bones as Unity's animator does
(`CassFx.PoseLayer`) for every pose of `Spec/gestures.json` and writes
`pose_<name>_<view>.png`, or with `--worn outfit.default.hat`
`pose_<name>_worn_<view>.png`: the hat on, the ears moved and the shapes
held as `posesWhile`, `movesWhile` and `shapesWhile` have them. A pose that
folds an ear over itself, twists its tip or puts it through the head or
the hat is seen there before it is seen in game.
`--wardrobe prairie`, on `blender/cass-prairie.blend`, takes the poses that
wardrobe has of its own, and `--wardrobe rodeo` does on `cass-rodeo.blend`.

`scripts/cass.sh sway [DIR]` runs `sway.py` and then `gesture_poses.py`
bare-headed and under the hat, on `blender/cass.blend`. Run it whenever
`Spec/physics.json`, the poses, a chain's bones or a collider change, and
look at the pictures before the change is tried in game.

`poke.py` puts numbers on what the pictures show: for each pose, how many
vertices of one garment stand outside the garment worn over it, and how
far (`--pairs Outfit_Sweater:Outfit_Vest`, the default). Only vertices the
outer garment covers at rest are counted, so a sleeve that leaves through
an armhole is not a fault. The vest's armholes were recut by its numbers. Its cavity shading draws
faint marks around the mouth after it has deleted hidden faces; they are not
in the model.

## Source assets

The body base and Akane are CC0 and credited in `CREDITS.md`. The downloads are kept out of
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
| `sources/akane-face-outline.png` | Akane ver1.0, `TEX/mask/EX3mask_Body1.png` | Where its author's material draws an outline on the head: round the skull and jaw, and not on the eyes, nose, mouth or any loose piece. The atlas's outline mask is made from it (`kitbash/atlas.py`, `build_face_masks`). |
| `sources/akane-hair.blend` | Akane ver1.0, `FBX/PC_akane.fbx`, the four hair meshes (front, side, back, the tuft on top) | Nothing now: it was the short hair, retired on 2026-12-20. `intake.py` still takes it in. |
| `sources/siroino-normal-full.png`, `siroino-normal-lite.png` | SiroinoSotai 1.0, the 1k normal map of each level | The body's part of the normal atlas. |

To take a new version of either, replace the archive in `ref/` and run
`blender -b --factory-startup --python blender/scripts/intake.py`
(`-- --only akane --akane FOLDER-OR-ZIP` takes one of them, from anywhere).

Cor's hair, ears, tail and clothes are not trimmed into `sources/`.
`bunny.py` and `casual.py` read `cass-rigged-clothes.blend` itself, by
object name (`Hair`, `Hair Cap`, `Bunny Ears`, `Bunny Tail Mesh`; `Sweater
High`, `Pants`, `Boots`, `Socks`, `Skin`), and place the pieces by where
the Head and Hips joints are in that file (`SOURCE_JOINTS`), so they stay
on the head and the hips if the figure's proportions change. Cor painted
the hair, its cap, the ears and the tail on one 4096 picture
(`art/hair/hair-color.png`, with highlights on a layer of their own). To
take a new version of the meshes, replace the file and build; after a
repaint, run `make_hair_sheets.py` first, and before that `bake_casual.py`
if it was the sweater, the socks or the boots.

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
  deleted, and so is the cap of scalp, which went to the short hair. The source's red eyes are
  recoloured blue and its lashes and brows brown in the atlas; its heart
  and star pupils, its highlights and its crossed eyes are flat-coloured
  from the palette.
- **Hair.** The hair the avatar rests in is Cor's (`bunny.build_hair`):
  locks swept from curves, tubes of four-sided rings, over a cap of scalp.
  Three of the locks lay across the top of the head from temple to temple,
  like bands, and nothing parted them. The generator presses each down to
  the scalp where it crosses the middle (the `PART_` constants: drawn in
  to `PART_KEEP` of its thickness and let down `PART_DROP` of it, within
  `PART_WIDTH` of the middle, with `PART_CUTS` new rings between its own
  there), so a parting runs from the forehead to the crown. The cap shows
  in the parting and is painted the hair's darker gold, not the orange
  Cor's picture has there. The crown itself, the one point the twelve
  locks of the back and sides all start from, stood 33 mm above the scalp
  under those bands, and with them parted it showed, hollow, to anyone
  looking along the parting, a face mirror most of all. It is let down to
  `CROWN_REST` above the scalp, and the locks' first `CROWN_REACH` with it. Cor's file hangs the hair from fourteen chains;
  here it hangs from six (`CHAINS`; see Skeleton below). Akane's short
  hair, joined to the same mesh on a tile of its own as the other
  hairstyle, was retired on 2026-12-20. The long hair that `hair.py` used
  to model under it is retired.
- **Ears.** Cor's later pair now (`CassEars`; see "Cor's retopologised hair
  and new shorts" below). What follows is the first pair, which
  `EARS = "first"` builds: Cor's, with Cor's bones and weights
  (`bunny.build_ears`), moved the 6 mm it takes to stand them evenly about the middle of the
  head (`EAR_OFFSET`). Cor's ears narrowed towards the foot. Here the foot
  is as wide as the ear's widest, all the way down into the hair
  (`_widen`; no part is widened by more than `EAR_WIDEN_MOST`), so
  bare-headed an ear is at its widest where it goes into the hair. The
  build stops if the ears are weighted to a bone the model does not have.
- **Tail.** Cor's as it is, on Cor's two bones (`bunny.build_tail`).
- **Head-wear.** The face is small and the hair stands well off it. The
  hat is placed by a larger skull that is not in the model: the same head
  at `WORN_SCALE`, its top `CROWN_RISE` above the head joint
  (`hair.skull_centre` is its middle). Since 2026-12-07 the hat is seated
  down over the hair (`SEAT` and `CROWN` in `hat.py`). The hair is
  modelled as it grows, and how the hat presses it down is a shape key of
  `Hair` (`HairUnderHat`, from `hat.tuck`). The ears root under the crown.
  The hat has no holes for them: Unity moves their roots to `hat.ear_seat`
  while it is worn (`Spec/gestures.json`, `movesWhile`; `build_ears`
  stops if those numbers are not the hat's), and a shape key of `Ears`
  (`EarsUnderHat`, `EAR_PINCH`) pinches each to a neck there and gathers
  what is below the root into that point. Both keys rest at 0 and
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
cloth, how each strip of the vest's fringe hangs) is
drawn from a fixed seed, so the same sources and Spec files give the same
model.

To change how something looks, the numbers are at the top of its module:
the hair's parting, its chains and the ears' width are the `PART_`, `CHAINS` and `EAR_` constants in `bunny.py`
(the shapes themselves are Cor's, and are changed in `cass-rigged-clothes.blend`),
the hat's
dimensions are in `hat.py`, and each garment's cut and its stitched details
are its function in `garments.py`, under the constants named for it
(`NECKLINE` switches the sweater between a crew neck and a scoop). A new
garment is a new function there, on a discard tile of its own; the 4 x 4
grid of tiles is now full.

The shorts' two legs part below the crotch (`_part_legs`): the cut leaves
the inner thighs' cloth touching at the middle, and the turn-ups, which are
wider than the legs they finish, passed through each other there below a
slit the leg showed through. Each leg's inner side is drawn `SHORTS_PART_GAP`
back from the middle, fading out over `SHORTS_PART_REACH` sideways and
toward the crotch.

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
- At most 150 bones (VRChat's Good on PC and Medium on mobile). The spec
  lists 117, of which 33 are the skirt's (its root, its two lifts and the
  thirty in its chains) and 19 the hair's. A mobile build cuts the skirt
  out; it was left with 77 before the hair gained four bones (2026-12-11),
  and has not been counted since. No leaf or helper bones.
- To add or rename a bone, change `skeleton.json` first. Unity configures the
  humanoid rig from the same file.
- The extra bones:
  - `UpperArmTwist`, `LowerArmTwist` (both sides): the body base's twist
    helpers. They carry weights; Unity gives each a rotation constraint
    from the `twist` entry beside it in the spec.
  - `Cuff` (both sides): the cuff of a loose sleeve, leaned with the hand
    by an aim constraint (`tilt`). In every model, and weighted only in the
    wardrobes with such a sleeve.
  - `Ear1` to `Ear3` (both sides), `Tail1`, `Tail2`: physics chains that
    the gesture poses also turn. They are Cor's bones, where Cor's file
    has them, and the ears and the tail keep Cor's weights.
  - `HairRoot` under the head, and six chains of three bones under it:
    `HairFront1` to `3`, `HairSide1` to `3` and `HairBack1` to `3`, each
    `.L` and `.R` (`CHAINS` in `bunny.py`), at the front, the side and
    the back of each side of the parting. One PhysBone on the root swings
    all six. A lock of Cor's hair is weighted wholly to the chains on the
    side it hangs on, to the one it hangs nearest; a parted lock is split
    down the middle, a half to each side. Each ring of a lock goes to the
    bone it hangs beside, and only ever to a bone whose joint is above it.
    (Cor's file has fourteen chains, which is more PhysBone transforms
    than VRChat allows an avatar ranked Good. It also hung both halves of
    the lock that frames the face from one chain on the right, so the left
    half swung about a joint on the other side of the head.) Each bone's Z
    axis points out from the head, so that its limit can be leant that
  - How far a chain of the hair, the ears or the tail may swing is in
    `Spec/physics.json`, by the name its root carries here (`physics`).
    Unity sets the PhysBones from it (`CassPrefabs.ConfigurePhysBone`) and
    `sway.py` poses every chain as far as it lets it go. `pull`, `spring`,
    `gravity`, `immobile` and `radius` are the component's own. `world`
    makes `immobile` leave out only the wearer's travel through the world
    (VRChat's World immobile type): a run does not hold the chain against
    its limit, and a turn of the head still swings it. `maxAngle` is the
    most a bone may turn from how it rests on its parent, and `tipAngle`
    the share of that the last bone has. `lean` turns the middle of the
    limit away from the head by so many degrees, about the bone's X axis
    towards its Z axis, so a bone may swing further out than in; Unity
    finds which hand the export leaves that on (`CassPrefabs.Outward`).
    The skirt's numbers are not there. Two of the spec's `colliders` are
    capsules on `Chest`, for the hair: a head looking down, up or aside
    would otherwise push the locks into the chest and the shoulders.
    `chains` says which locks each one pushes. `tip` names the chains
    whose last bone swings and collides too, by giving the chain an end
    point `length` metres past it; VRChat leaves the last bone still
    otherwise. `preview.py --pose look` (and `lookdown`, `lookside`,
    `lookup`) lays the hair on the capsules as gravity would.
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
- One material slot per mesh. The material is the same one everywhere,
  named `cass`, with `Textures/cass-atlas.png` as its base colour, except
  on `Hair`, `Ears` and `Tail`, which are drawn with the wardrobe's hair
  sheet (`cass_spec.hair_material`): `cass-hair-bunny`, or
  `cass-hair-casual`, `cass-hair-prairie` and `cass-hair-rodeo` in those wardrobes, whose
  clothes are on that sheet too. `validate.py` allows a wardrobe those and, for `fancy`, the
  bought outfit's three (`cass_spec.own_materials`).
- At most 70,000 triangles at the full level, everything counted, before the
  build removes anything. At lite the tiles that are shown at rest may have
  17,000 between them and the tiles hidden at rest (the shorts, the hat,
  and the vest, which mobile leaves out) 8,000: the mobile build cuts hidden tiles out of the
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
   `Hair`, `Ears` and `Tail` are not on the atlas. Their `UVMap` is Cor's
   own, moved onto the part of the wardrobe's hair sheet that holds Cor's
   picture (`bunny._on_sheet`), and the faces of the
   cap of scalp sit on flat squares in a corner of it (`hair`,
   `hair-shade`, `hair-inner`). `make_hair_sheets.py` makes the sheets
   from `art/hair/hair-color.png` and `hair-highlights.png`:
   `Textures/cass-hair-bunny.png` is that picture with the squares, and
   `cass-hair-casual.png` has it in the left five eighths and the casual
   clothes' pictures (`art/casual/`) in the rest and in the part of the
   tail's picture that nothing wears; `cass-hair-prairie.png` is the same
   with the skirt in place of the shorts, and the hat; `cass-hair-rodeo.png`
   has the rodeo costume's pictures (`art/rodeo/`) and its plain colours
   there. Where each part is on each sheet is
   `Textures/cass-hair-sheets.json`, which `bunny.py`, `casual.py` and `rodeo.py`
   place UVs by. Unity makes a material for each sheet
   (`CassMaterials.HairMaterials`).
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
| Head, neck and collarbones (`Chest_01`), wrists, hands, ears, tail, blush and tear marks | `always` |
| Skin of the chest and waist (segments `Chest_02`, `Spine`) | `body.torso` |
| Skin from the caps of the shoulders to the forearms (`Shoulder`, `UpperArm` to `LowerArm`) | `body.arms` |
| Skin of the pelvis (`Hips`) | `body.hips` |
| Skin from the top of the thigh to mid-calf (`UpperLeg_01` to `LowerLeg_01`) | `body.legs` |
| Skin from mid-calf down (`LowerLeg_02`, `Foot`, `Toe`) | `body.feet` |
| Irises, highlights, heart and star pupils, the round and the crossed eyes | `face.eyes` |
| Scribbled eyes | `face.eyes_scribble` |
| Sweater, shorts, boots, hat | `outfit.default.top`, `.bottom`, `.shoes`, `.hat` |
| Cor's hair: the locks and the cap of scalp under them | `hair.locks` |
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

## Cor's retopologised hair and new shorts

`cass-retopo-hair-shorts.blend` is Cor's hand-made work from 2026-12-17,
saved from Blender 5.2 (Blender 5.0 reads it). It is the hair and the ears of
every wardrobe and the shorts of the casual one: `kitbash/bunny.py` takes
`Hair Retopo` from it (`RETOPO_SOURCE`; `HAIR = "locks"` there builds the
earlier swept locks and their cap from `cass-rigged-clothes.blend` instead),
`CassEars` too (`NEW_EARS`; `EARS = "first"` builds the first pair instead),
and `kitbash/casual.py` takes `Shorts` (`ELSEWHERE`). The tail and the other
garments are still from `cass-rigged-clothes.blend`.

| Object | What it is |
| --- | --- |
| `Hair Retopo` | The whole hair as one mesh of 1,896 vertices (3,508 triangles): a shell over the head and the locks that leave it, which needs no cap of scalp, and a fringe over the forehead. The fringe is three open strands of 385 vertices (582 triangles) that touch nothing else of the mesh, on the hair's picture, with a material of their own (`Hair Retopo Bangs`, the hair's, fading to an alpha of 0.35 at the tips). They are weighted to `Head` at the roots and to `HairBang1` and `2` below. The low-polygon level keeps 36 in 100 of the fringe's triangles (`BANGS_KEEP`), taken from the roots, under the swoops, so that the tips keep their shape. The build gives the fringe a material of its own too (`cass-hair-<sheet>-fringe`), which Unity draws transparent on PC by the mask `make_hair_sheets.py` lays out from `art/hair/retopo/layers-fade.png`; on Android and iOS it is drawn opaque with the rest of the hair, which saves the slot. |
| `Shorts` | Denim shorts with a rolled hem, 611 vertices (1,168 triangles), weighted to `Hips` and the two upper legs. The low-polygon level keeps 7 in 10 of its triangles. |
| `Armature` | Cor's rig. Its hair hangs from six chains of three under `HairRoot`: `HairFront` and `HairSide` where the model has them, and `HairSwoop` along the lock that sweeps out from each temple, where the model has `HairBack`. The ears' bones are `Ear1`-`3` and `EarEnd`, `.L` and `.R`, under `Head`: the new ears', which took the names of the first ears' when those were removed. |
| `CassEars` | New rabbit ears with tufts of fluff at the foot. One ear of 1,133 vertices (1,048 quads) and a Mirror modifier for the other; weighted to `Ear1`-`3`. |
| `Skin`, `Body` | The figure these were fitted to, for reference. |

Cor first hung this hair from thirteen chains, which is more PhysBone
transforms than the avatar has to spend, and then from six. Cor's six are
not quite the model's: the two at the back were given to the two swoops at
the temples, so in Cor's file the back hair swings with the side chains.
The model still has `HairBack` and no `HairSwoop`, because the chains' names
are in `Spec/skeleton.json` and in what Unity generates from it. The
generator makes the weights itself either way: it takes from Cor's only how
much of each vertex the head holds, and shares the rest among the model's
chains the vertex hangs nearest (`bunny.place_weights`, as for the short
hair).

Cor's rig also has a chain of two bones for the fringe, `HairBang1` and `2`
under `HairRoot`, down the middle of the forehead. The model has no such
chain yet, for the same reason it has no `HairSwoop`, so the head holds the
whole fringe and it does not swing. Its weights in Cor's file are ready for
the chain when the model has one.

The fringe's material is Cor's mark for where the hair is to fade out
towards its tips, as on the avatar the ears were modelled after. The generator
tells the fringe from the rest of the hair by it (`RETOPO_BANGS`) and then
gives it a second material on the hair's sheet, `cass-hair-*-fringe`, which
Unity makes transparent (`CassMaterials`). A PC build then draws all of the
sheet with that one, so it is no slot more, and an Android or iOS build
draws the fringe opaque.

In Cor's file the hair's material is layered (`art/hair/retopo/layers-*.png`:
gradient, painted colour, shading, outlines); `Hair Retopo Flat` is the same
thing flattened to one picture, `art/hair/retopo/hair-retopo-color.png`,
which is what `make_hair_sheets.py` puts on the sheets as `hair-retopo`,
beside the first hair's picture, which the tail is still drawn from (`hair`),
and the ears' (`ears`). The shorts' picture is `art/casual/shorts-color.png`, which
Cor painted on denim; it took the place of the picture baked for the pair cut
from the body.

`CassEars` is one ear; the other is its Mirror modifier's, which the
generator makes itself (`bunny._new_ears`). Cor gave each ear four bones,
laid out as on the ears they were modelled after: `Ear1` from inside the
head to just over the ear's foot, `Ear2` to a little past half way, `Ear3`
to the tip, and `EarEnd`, which deforms nothing. The weights go by height,
tufts included. The model's ears have the same three names, which the
gestures turn and the hat moves, but not Cor's joints: it keeps its `Ear1`'s
root where the first ears had it, so `Spec/gestures.json` and the hat's seat
are unchanged. That root is 4 cm up from the new ears' foot, under the
hair. The model's `Ear2` begins half way along Cor's, and `Ear3` and the tip
are Cor's.
The third bone's weights are Cor's. Below them the first two bones share the
ear at their joint, and the head holds the bottom of it and lets go over the
next 10 cm (`EAR_LET_GO`), so that no pose slides the bottom about under the
hair. The low-polygon level keeps two
fifths of the ears' triangles (`NEW_EARS_KEEP`): 1,676 of 4,192, two thirds
of which are the tufts'. Their picture is `art/ears/cass-ears-color.png`
(2048): the hair's yellow going to orange at the tip, pink in the hollow,
cream tufts, with no outlines or shading yet. Under the hat the shape key
gathers what is below the root into it, which is the foot and most of the
tufts.