![cass, a VRChat avatar from wirenook.net](art/banner/banner.png)

# cass

Cassidy's VRChat avatar, built as a pipeline rather than a scene: the model
comes out of Blender, everything Unity needs is generated from it and from a
handful of spec files, the optimising happens at build time on a throwaway
copy, and uploads fill in their own metadata.

The model is a kitbash, and is itself generated: a CC0 body base
(SiroinoSotai), the face of a CC0 avatar made on that base (Akayama
Minto's Akane), recoloured, the hair, rabbit ears and tail that Cor
modelled and painted by hand, and an outfit modelled in code around them.
See [Credits](#credits).

## How it fits together

```
blender/sources/ (body base, face) ─┐
blender/scripts/kitbash/ (hair,     ├─build─▶ blender/cass.blend, cass-lite.blend
  ears, tail, outfit, texture)     ─┘                 │ export, verified
                                                      ▼
                         Packages/net.wirenook.cass/BlenderExports/cass.fbx, cass-lite.fbx
                                        │  import rules applied in code
Spec/*.json ───────────────────────────▶│
                                        ▼
                         generated materials, FX animator, menus
                                        ▼
        Prefabs/cass-root.prefab        the one root avatar prefab (a variant of the model)
                    ▼
        Prefabs/Variants/cass-lite.prefab   the one for tight performance (on the root, not on cass)
        Prefabs/Variants/cass.prefab        everyday upload
                    ▼
        Prefabs/Variants/cass-adv.prefab    adds flight, stations, hand tools and what a group needs
        Prefabs/Variants/cass-flashlight.prefab, cass-lantern.prefab   one real light each (extend cass)
        Prefabs/Variants/cass-contacts.prefab   the contact toys and the shape collector (extends cass)
        Prefabs/Variants/wirenook-bot.prefab    another avatar altogether, on a root of its own (net.wirenook.bot)
        Prefabs/Variants/wirenook-bot-priv.prefab   the robot with a hot spring whose model is not in the repository (private)
        Prefabs/Variants/meta.prefab            a third, the hooded game master (net.wirenook.meta-avatar)
                    ▼  at build time, on a copy
        lite model where asked ▶ Modular Avatar ▶ wirenook-assets ▶ Avatar Optimizer ▶ measured, checked, uploaded
```

| Path | What it is |
| --- | --- |
| `blender/` | The source assets, the generator that builds `cass.blend` and `cass-lite.blend` from them, and the headless scripts that validate and export those. |
| `Packages/net.wirenook.cass/` | The avatar, as a VPM package. `Spec/` holds the contracts, `BlenderExports/` the one place exports land, `Editor/` the generators, `Generated/`, `Materials/` and `Prefabs/` their output. |
| `Packages/net.wirenook.bot/`, `blender/bot/` | A second avatar on the same pipeline, and the generator of its model. See [The robot](#the-robot). |
| `Packages/net.wirenook.meta-avatar/`, `blender/meta/` | A third: a hooded game master with nothing in the hood, the base of the avatars that run a game or watch one, and the generator of its model. See [The game master](#the-game-master). |
| `modules/` | Nine standalone packages the avatars build on, as git submodules, each with its own repository, version and README; and beside them the world, a Unity project of its own. |
| `Assets/` | The validation scene and development tools. Not shipped. |
| `tools/`, `art/` | The thumbnail composer, contact-sheet composer and banner. |

### The standalone packages

| Submodule | Package | What it provides |
| --- | --- | --- |
| [`wirenook-assets`](https://github.com/CassidyPrather/wirenook-assets) | `net.wirenook.assets` | The shared palette, materials, menu icons, sounds and the editor helpers the others build with. |
| [`locomotion`](https://github.com/CassidyPrather/locomotion) | `net.wirenook.locomotion` | Procedural locomotion generated from a gait model, collider flight, a collider dash, a stepladder for a lifted play space, and a standing nap while away. |
| [`world-sync`](https://github.com/CassidyPrather/world-sync) | `net.wirenook.world-sync` | Leaving props in the world, with their position synced for late joiners: one at a time, or many on a shared bus. |
| [`avatar-stations`](https://github.com/CassidyPrather/avatar-stations) | `net.wirenook.avatar-stations` | A carry seat, a catch-up portal, and seats for a group in a ring or facing a screen. |
| [`adventure-tools`](https://github.com/CassidyPrather/adventure-tools) | `net.wirenook.adventure-tools` | Laser pointer (with a ping), megaphone, flashlight, lantern, screen notices, a beacon; an invisible switch; presence: who sees you and who hears you, decided for each person in the room, for tragedians and an audience; and a game master's kit: dice, a pause, zone markers, a pointer, a portal, a skeleton key and Block obnoxious effects. |
| [`party-tricks`](https://github.com/CassidyPrather/party-tricks) | `net.wirenook.party-tricks` | A bonk hammer, a vanishing act, a mosaic censor, a busy sign, the crash and the vanish for when you are away, and the shape collector: a collect-the-shapes course laid out in any world from the avatar (the pilot for world-sync's bus). |
| [`contacts`](https://github.com/CassidyPrather/contacts) | `net.wirenook.contacts` | VRChat contacts put to use. A kit on the standard contact tags: reactions to each, a tester that emits each and launches things, a shield that burns, targets to set down. And skill checks, one set of rules for worlds and avatars: the right tags touch a thing for long enough and it happens. Their avatar demo is a campfire, a match and a marshmallow. |
| [`selective-animation`](https://github.com/CassidyPrather/selective-animation) | `net.wirenook.selective-animation` | Things an avatar does for only some of the people looking at it: whoever its wearer points at and marks (one raycast against the viewer's own collider, after VRLabs' Selective Animation), or whoever carries the same circle. With a reticle, a latch, and a probe for testing it in a client. No variant carries it yet. |


[`wirenook-world`](https://github.com/CassidyPrather/wirenook-world) is
mounted beside them and is not a package: it is the wirenook.net world, a
Unity project of its own with the Worlds SDK, generated, played and checked
from the command line. A plaza with the Stanford bunny; the Avatar Hall to
the west, with a pedestal for each avatar, a feature table, a menu board
for what each one does and places to try it; a stall for each package
here, a contact lab, light rooms, a render-queue gallery, Cassidy's grill
in a clearing off the paths, and a puzzle dungeon built on the skill
checks of `contacts`. Its README says what is in it and how to build it;
nothing here opens it.

**A package for both targets.** `contacts` serves worlds as well as
avatars. Each side of it is an assembly that only compiles where what it
needs is installed (a version define and a define constraint on the SDK
and on the packages it builds with), so the one package imports cleanly
into an avatar project and into a world project. The price is that it can
name neither SDK as a dependency: its README says what each side needs,
and whoever installs it adds those. `scripts/compile-check.py` reads the
same fences. Two packages were folded away on 2026-11-26 rather than keep
more of them that way: `skill-checks` into `contacts`, and
`shape-collector` in two halves, the avatar's game into `party-tricks`
(which stays an avatar package, with its dependencies declared) and the
world's course into `contacts`, since it is made of nothing but skill
checks.

They are mounted as submodules and referenced in place
(`Packages/manifest.json` points at `modules/<repo>/Packages/<id>`), so one
checkout edits everything in one Unity project. Someone installing the
avatar from a VPM listing gets them as ordinary dependencies instead.

## Getting started

```bash
git clone --recurse-submodules https://github.com/CassidyPrather/cass-avatar
```

Requires Unity 2022.3.22f1 through a VPM client (prefer
[ALCOM](https://vrc-get.anatawa12.com/en/alcom/)), Blender 5.0, Python
3.11+ with Pillow and numpy, and the [.NET SDK](https://dotnet.microsoft.com/download)
11 for the headless checks.

Add these listings to your VPM client once, then add this folder as a
project and open it in Unity:

| Listing | For |
| --- | --- |
| `https://vpm.nadena.dev/vpm.json` | Modular Avatar, NDMF |
| `https://lilxyzw.github.io/vpm-repos/vpm.json` | lilToon |
| `https://vpm.anatawa12.com/vpm.json` | Avatar Optimizer |

## Everyday commands

These talk to the Unity editor you already have open; nothing needs to be
closed or restarted.

```bash
scripts/cass.sh build             # sources + modelled parts -> blender/cass.blend, cass-lite.blend, and each other wardrobe's
scripts/cass.sh export            # Blender -> BlenderExports/cass.fbx, cass-lite.fbx, and each other wardrobe's, validated
scripts/cass.sh rebuild           # regenerate materials, animators, menus, prefabs
scripts/cass.sh sway [DIR]        # Blender: every PhysBone chain at its limit, blown four ways, and every ear pose, as pictures in dist/validation/sway/
scripts/cass.sh verify cass       # build the variant as an upload would, and check it
scripts/cass.sh verify cass android   # the same for another platform's build
scripts/cass.sh sheets cass       # contact sheets in dist/validation/cass/
scripts/cass.sh preview cass      # what an upload would send to VRChat
scripts/cass.sh platform android  # switch the editor to pc, android or ios
scripts/cass.sh upload cass       # build and upload for the editor's platform
scripts/cass.sh upload '.*' all   # every variant (a regex over slugs) for every platform
scripts/cass.sh live cass         # what VRChat holds for the uploaded variant
scripts/cass.sh publish cass      # send name, description, tags, visibility only
scripts/cass.sh picture 'cass.*'  # send the thumbnail only (a regex over slugs); no build goes up
scripts/cass.sh obsolete          # the deprecated variants, and whether VRChat still holds each
scripts/cass.sh retire cass-party # delete a deprecated variant's avatar from VRChat, for good
scripts/cass.sh bundle            # inspect the bundle the SDK built last
scripts/cass.sh all               # export, rebuild, verify every variant on every platform
```

The same things are in Unity's menu under `Tools > Wirenook`.

`sway` runs Blender and not the editor. It is the check to run whenever
`Spec/physics.json`, the ear poses in `Spec/gestures.json`, a chain's
bones or a collider change, before the change is tried in game; see
[Checking the work](#checking-the-work).

## The model contract

Blender validates these on export and Unity builds from them, so each name
is written down once, in `Packages/net.wirenook.cass/Spec/`.

- **`skeleton.json`**: one armature shared by every outfit, variant and
  fidelity level, mapped to Unity's humanoid bones by name. Its extra
  bones say what they are for: the body base's arm twist helpers name the
  bone they follow, and the first bone of each physics chain (ears, tail,
  hair, skirt) names its PhysBone settings. The hair is six chains of
  three bones under `HairRoot`: `HairFront1` to `3`, `HairSide1` to `3`
  and `HairBack1` to `3`, each `.L` and `.R`. A chain that carries one
  garment also names that garment's UV tile, and `colliders` lists the
  capsules along the legs that keep the skirt's chains off them, the hat's
  crown, which the ears stop at, and two on `Chest` that keep the hair out of the
  body: a thick one down the breast for the front locks and a thinner one
  across the shoulders for the side and back locks (`chains` says which
  locks a capsule pushes). A bone of a chain may name, under `notIn`, the
  wardrobes whose garment does not reach it; their builds end the chain
  above it. A bone
  with `follow` is turned part of the way with a limb by a constraint (the
  skirt's two lifts, with the thighs), one with `tilt` leans the way a limb
  is bent and does not turn with it (a loose cuff, with the hand), and a chain marked `pcOnly` has
  physics that Android and iOS builds leave out.
- **`blendshapes.json`**: the shapes the `Body` mesh (the head) carries.
  - the 15 VRChat visemes (`vrc.v_*`);
  - VRChat's native face-tracking keys (Unified Expressions names, 102 in
    SDK 3.10.6), each tagged with a face region and whether it is required;
  - 44 MMD shapes under their Japanese names. MMD worlds find them on a
    mesh that must itself be called `Body`, directly under the avatar root.
- **`uv-tiles.json`**: toggles as UV tile discard. Every face carries a
  second UV set that only says which toggle group it belongs to, and the
  shader drops whole groups. A garment lists the body zones it covers, and
  a zone is drawn only while nothing covers it, so skin cannot clip through
  clothing and a hidden zone costs nothing to draw. A tile's switch is a
  rule: the value of its parameter that shows it, what else it needs and
  what it gives way to. The shorts give way to the skirt, the vest is only
  shown over the sweater it is fitted to. (Akane's short hair and Cor's
  were one switch, `Hair/Short`, until the short hair was retired on
  2026-12-20.) A switch can name the value it `rests` at where its
  tile's resting state does not say (the shorts rest hidden under the
  skirt with their switch on), and a tile marked `"mobile": false` rests
  shown on PC and is cut from Android and iOS builds, which have no room
  for it. The grid is four by four, the most the shader has, and
  every tile is now in use. It is one float per
  group on the material rather than a renderer per toggle, which is what
  lets the body and the clothes be one mesh and one material slot. The
  hair, the ears and the tail wear a second material, their own sheet
  (see [Textures](#textures)), and a tile's switch is animated on every
  renderer that wears the body's material or a hair sheet
  (`CassMaterials.HasTiles`).
- **`proportions.json`**: the figure is scaled to its `height` and stands
  `bootHeelHeight` off the ground. The other measurements described the
  placeholder; the body base's own proportions now stand in for them.
- **`physics.json`**: the PhysBone numbers of the hair, the ears and the
  tail, by the name a chain's first bone carries in `skeleton.json`. Unity
  sets the components from them (`CassPrefabs.ConfigurePhysBone`) and
  Blender poses every chain as far as they let it go
  (`blender/scripts/sway.py`). `pull`, `spring`, `gravity`, `immobile` and
  `radius` are the component's own. `world` makes `immobile` leave out
  only the wearer's travel through the world (VRChat's World immobile
  type) and not the body's own movement: a run does not hold a chain
  against its limit, and a turn of the head still swings it. `maxAngle` is
  the most a bone may turn from how it rests, and `tipAngle` the share of
  that the last bone of a chain has. `lean` turns the middle of that limit
  outward from the head or the body, so a bone may swing further out than
  in; Unity finds which way round that is on the exported bones
  (`CassPrefabs.Outward`). The hair's limit is 14° leant 9° out, the
  ears' 20° at the base and 7° at the tip, the tail's 40°. The skirt's
  hinge and colliders are not there; they are set up in `CassPrefabs`.

The model exists at two fidelity levels with the same objects, bones,
blendshapes and UV tiles: `cass.fbx` (about 61,400 triangles) and
`cass-lite.fbx` (about 17,000, of which 14,000 are shown at rest), which
uses the body base's low-polygon mesh and coarser modelled parts. The prefabs hold the full one; a build takes the
lite meshes instead for Android and iOS, and for any variant that asks.

How the model is built, what was changed about the source assets and the
contracts a hand-made replacement has to keep are in
[`blender/README.md`](blender/README.md).

### Textures

The face, the body and the clothes share one texture,
`Textures/cass-atlas.png`, baked by the model build; the hair, the ears
and the tail have a sheet of their own (below).
It holds the face's painted texture (recoloured: blue eyes, brown lashes
and brows) and, beside it, the flat colours of
`Textures/cass-palette.toml` as solid cells. A flat-coloured face maps to
the centre of one cell, so nothing is mirrored and mip-mapping cannot
bleed. The body's skin cell is sampled from
the face texture, so the two match. The body keeps its own UVs in a
skin-coloured corner of the atlas. The skirt's gingham is a painted patch
that repeats every two centimetres, and each of the skirt's faces is laid on
it at one scale.

The western clothes are cloth in the same way. Each of their colours has a
patch of the atlas as well as its cell: the colour, lighter and darker as
its material is. The sweater is knitted, the vest suede, the hat's band
leather, the hat felt, the shorts denim and the neckerchief woven cotton.
A garment is laid on its cloth the way it would be cut out. It is divided
into panels along seams: a body and two set-in sleeves for the sweater, a
front and a back for the vest, the shorts opened up the inside of the legs.
Each panel is flattened with as little stretch as it allows, in the shape
it hangs in when the arms are down, and laid on the patch at its true size
with the grain upright. So the knit runs evenly over the chest, the
shoulder and down the sleeve, turns only where a sleeve is set in, and is
least stretched in the pose the avatar is mostly seen in. A part that will
not flatten is laid flat from its nearest side instead. The patterns are
larger than life, a stitch of the knit 12 mm wide: at their real size they
shimmered. All are drawn softly but the neckerchief's weave, which is
bold. A face has to be smaller than its patch: the few that are not keep
their flat colour, and the lite model's hat, most of whose faces are too
big, is flat all over. The cyber wardrobe is flat.

A patch repeats every three to five centimetres, and anything in it that
the eye can tell from what is beside it comes back as a grid: one darker
blotch is a row of blotches. So a patch holds only what is the same
everywhere, the weave or the grain. What is uneven about real cloth is a
second, small picture that does not repeat, `Textures/cass-cloth-wear.png`:
grey clouds, a metre and a quarter of cloth to a side. Each panel of a
garment is laid on it whole, somewhere of its own, and the material
multiplies it into the colour (lilToon's second colour layer), as strongly
as `Textures/cass-atlas-wear.png` says for that place in the atlas: suede
is brushed this way and that, denim is streaked down its length, cotton
and felt are nearly even and knitting is even. The coordinates for it are
the fraction of the tile coordinates, whose whole part alone says which
tile a face is on, so the model carries no third set. PC only: on mobile
the cloth is its weave and no more. The boots have their unevenness painted
straight into their strip, on every platform.

The western boots have a strip of the atlas to themselves, and are unrolled
onto it: from the rim to the toe one way, round the boot the other. The
leather's grain and the stitching are painted there: the piping under the
rim, a flame and a leaf on each side of the shaft, the seams down the front
and the back, the heel counter and the wings across the vamp. Each boot is
one piece of leather with one seam, down the back where a boot has one.

The hair, the ears and the tail are not on the atlas. Cor painted them on
one 4096 picture (`art/hair/hair-color.png`, with a few highlights on a
layer of their own, `hair-highlights.png`), their shadow painted in, and
they are drawn from a sheet made of it, `Textures/cass-hair-bunny.png`,
with a material of its own (`cass-hair-bunny`).
`blender/scripts/make_hair_sheets.py` (plain Python with Pillow; no
Blender) writes the sheet, with three flat squares in a corner nothing is
painted in. Those were the colours of Akane's short hair, the other
hairstyle until 2026-12-20: the hair's own strong yellow, and a deeper
yellow each for its underside and its shade. Nothing is drawn from them
now, and they are left where they are so that no picture changes. The casual wardrobe has a sheet of its own,
`cass-hair-casual.png`: the same picture in the left five eighths and the
pictures of its clothes (`art/casual/`) in the rest, so that wardrobe
draws its hair and its clothes with one material. Cor baked the shorts';
`blender/scripts/bake_casual.py` bakes the sweater's, the socks' and the
boots' from the materials in Cor's Blender file. Where each part lies on each sheet is
`Textures/cass-hair-sheets.json`, which the model build places UVs by. Run
the script again when a picture in `art/` changes. Unity makes one
material per sheet (`CassMaterials.HairMaterials`), with what every
surface of the avatar has (tiles that can be hidden, the shared shading,
an outline) and none of the atlas's masks, and a model brings the one it
is painted for with its meshes. The sheets are shown at 4096 on PC and at
2048 on Android and iOS.

The hair's fringe fades out towards its tips, which takes a transparent
material and would be a slot more. So a PC build draws the whole sheet
with one: the fringe's (`cass-hair-*-fringe`, whose mask says how opaque
each place is, white everywhere else), given the hair's outline
(`CassMaterials.WithFringe`, `CassBuildPlugin.DrawHairWithFringe`). It
writes depth and is drawn before the sky, so what is opaque looks as it
did. The fringe has no outline of its own: the width goes by the vertex
colours, which are black there. The shader is the shared toon shader's
transparent passes with an outline, `Shaders/Toon/lts_trans_o.lilcontainer`
in this package. On Android and iOS the fringe is opaque.

The short hair was flat on purpose: its locks passed through one another,
and a colour that changes along a lock shows every line where they do. The
two tones along each of its strands were the shader's light and shadow,
not paint. (The reference's inner layer is a stark blue, which the short
hair left out; the palette's comments keep it, and the lighter blonde with
turquoise tips that was tried in its place.)

A second texture with the same layout, `Textures/cass-atlas-normal.png`,
carries the body base's own normal map, the relief of each patch of
cloth and of the boots' stitching, and is flat elsewhere. The face has
none: its source ships no normal map, and its region of the atlas is flat.

Most detail that a texture could carry is geometry instead: stitching,
seams, pockets, belt loops, lacing and trims are thin strips and patches
laid a couple of millimetres above the surface (`kitbash/detail.py`), at
the full level only. The boots' stitching is the exception. It was 1,092
triangles of ribbon, more than half of all such detail, and is paint and
relief now, which the lite model and the mobile builds have too.

Materials are lilToon with no minimum brightness (in a dark world the
avatar is dark), and lilToon's Clipping Canceller is switched on for the
project so a face seen from very close is pushed back rather than cut open.
The avatar's material adds, in `CassMaterials.Look`: an outline coloured
from the texture under it (darker and a little more saturated, never plain
black), a faint rim light with a matching rim shade, and a softer, shorter
shadow than the props use.

The face takes none of the three as the clothes do. Its author paints the
face's shading into the texture and draws it with no shadow and no rim
light, and with an outline only round the head; her material says so with
masks, and until 2026-12-11 this one left them out. Shaded like the
clothes, the cheeks and the corners of the mouth blotched, a light from the
side cut the face in half, and an outline was drawn round the lips and the
inside of the mouth, which was worst in a frown. It was the wrong
technique and not the mesh's normals, which are its author's. Two more
textures with the atlas's layout carry the fix, and the model build writes
both. `Textures/cass-atlas-shade.png` is black on the face (its painted
islands, and the swatches `cass-palette.toml` lists as `face`) and masks
the rim light, the rim shade and the shadow; the shadow reads it as
lilToon's flat mask, so the face is lit as one plane that faces the way the
avatar does, and goes into shade all at once, with the neck and the hair,
only when the light is well behind. `Textures/cass-atlas-outline.png` is
the same with the author's own outline mask on the painted face: the jaw
keeps its line, and the eyes, the nose and the mouth have none. Where that
mask is black the outline is left out (`_OutlineDeleteMesh`) and not only
drawn with no width, which left a thin line at each corner of a frown,
where the skin folds. The body's
skin keeps its shadow: it is modelled to be lit. `FacePreview` (below)
shows the face large, under each light, with expressions held.

Brass is polished: the swatches that
`cass-palette.toml` lists as `metal` (the vest's badge, the hat's buckle,
the button of the shorts) are shown through lilToon's own matcap of metal,
a picture of a lit ball that is looked up by which way a surface faces the
eye, so a flat colour gets a highlight that moves. The model build writes
the mask for it, `Textures/cass-atlas-metal.png`. PC only: the mobile
shader has no such thing.

## Gestures and face tracking

`Spec/gestures.json` is Cassidy's learned layout, one expression per
gesture per hand:

| Gesture | Left hand | Right hand |
| --- | --- | --- |
| Fist | Sleepy Content | Happy |
| Open | Sleepy Sad | Sleepy Happy |
| Thumbs up | Flummoxed | Excited |
| Finger gun | Afraid | Sad |
| Point | Angry | Smug |
| Peace | Hungry | Wink 1 |
| Rock | Heart Eyes | Wink 2 |

One expression shows at a time: while the right hand holds one, the left
hand's layer rests, so two recipes are never laid over each other.
Expressions are recipes over the shapes above, not extra blendshapes.

Where the face's author made a whole mouth for a look (`ω□`, `▲`,
`ぺろっ`, `てへぺろ`, `にっこり`), the recipe uses it and leaves the
face-tracking keys of the mouth alone. The winks, the tongue and Excited
were once assembled from those keys (a corner pulled here, a jaw dropped
there), and they tore the mouth: the head's lips are thick and its mouth
dark a long way in, so a mouth opened by parts shows gums and a black band
that its author's own shapes are drawn to hide. Talking over an expression
is still the author's visemes laid on her mouth shape, and where two of
them open the mouth twice it shows; that is the source's, and
`FacePreview` with `vrc.v_aa=100` beside a clip shows any pair.

**With a face tracker.** The tracking keys are split into three blendshape
sets, eyes, brows and mouth, and each expression says which of those it
*owns*. While a tracker is live, holding a gesture fades out only the sets
it owns and animates only those regions; the tracker keeps the rest. Sleepy
Content closes your eyes while your tracked mouth goes on talking. Heart
Eyes and the scribbled Afraid eyes work the same way.

**Without one**, or with the menu's Face Tracking switch off, the sets stay
at zero, gestures animate the whole face, and an animated blink runs. It
pauses while a gesture owns the eyes, so a wink is never blinked through.

The gesture layers are FX layers 1 and 2, the two MMD worlds silence, and
they are the only layers that touch the MMD-named shapes.

**Ears and tail.** An expression can also name a `pose` from the same file:
perked, spread, relaxed, drooping, pinned back, or one ear cocked for a
wink. A pose turns the ear and tail bones, given per bone as degrees
forward, outward and of twist about the avatar's own axes, and may move
them too (`moves`, in metres along the same axes). A layer of its
own reads both hands (the right hand wins when its expression has a pose),
so it keeps working in MMD worlds and with a face tracker. The ears bend
from the base: the first bone takes most of each turn. Their PhysBones
swing around whatever pose is held, and may swing furthest at the base
too.

The ears and the tail are Cor's, on Cor's bones (three to an ear, two in
the tail). The bottom of each ear belongs to the head and stays where it
is in every pose; the ear lets go of it over the next 10 cm
(`EAR_LET_GO` in `kitbash/bunny.py`). Bare-headed, Cor posed the ears by
hand in Unity (2026-12-22), moving their roots as well as turning them:
relaxed and drooping, they lie folded over the top of the head. Perked,
and every pose under the hat, are the older ones, which were dialled down
on 2026-12-11 to roughly half their angles because folds of 108° and more
over two or three bones crumpled the tip.
`blender/scripts/gesture_poses.py` renders every pose on the built model,
bare-headed and under the hat, so one that folds an ear over itself or
puts it through the head or the hat is seen before it is tried in game;
`scripts/cass.sh sway` runs it.

**The ears and the hat** (since 2026-12-07). The ears grow on top of the
head, either side of the middle, which is under the hat's crown, and
the hat has no holes. While it is worn the ears' roots are moved out to
where the crown meets the brim at the sides (`movesWhile`), as if they had
been pulled through there, and every pose, rest included, is given a
second time for ears that stand in that place (`posesWhile`): leaning out
clear of the crown and held above the brim. Two blendshapes are held with
them (`shapesWhile`). One pinches each ear to a narrow neck where it comes
through and gathers what is below its root, and its collar of tufts, into
that point, so that nothing of an ear is under the brim. The other
presses the hair down under the hat: the hair is modelled as it grows,
curl on top and all, and is no longer flattened for a hat that is mostly
off. A capsule the size of the crown (`colliders` in
`Spec/skeleton.json`, with a `tile`) is switched on with the hat and
keeps their physics off it. Blender checks the ears' move against the hat
it built, and stops if `gestures.json` has other numbers.

The hat of the prairie wardrobe is seated further back and is made to have
the ears come up through it where they grow: they are not moved, hold the
same poses as bare-headed, and have no capsule to keep clear of. The two
that fold an ear over the head stop above the brim, 30 and 42 degrees
sooner, and those and the one that spreads the ears leave out the drop
they have bare-headed (`poseMovesWhile`), which would show the feet of the
ears under the brim. What of an ear is under the hat is drawn in while the
hat is on, for the same reason (`casual.py`, `_under_hat`).
Its differences are under `inWardrobe` in `Spec/gestures.json`; the build
lays a pose layer made from them over the shared one
(`CassBuildPlugin.HoldOwnPoses`).

The layer does not follow the hat's switch. It follows an animator
parameter that the clips showing and hiding the hat's tile animate
(`CassFx.Worn`), so it is true of what each viewer sees: the outfit
shuffle puts the hat on for one viewer and not the next, over the wearer's
own switches, and its clips animate the same parameter and the same
capsule. The cyber wardrobe wears a headset on the hat's tile, which the
ears are clear of where they grow, and the fancy and the casual ones have
no hat; their builds lay one more layer over the
rest that holds the parameter at "not worn" (`plainWardrobes`,
`CassBuildPlugin.WearPlainly`). `HatCheck.Run` (in `Assets/Validation`)
runs a built variant's animator in the editor, without play mode, and
says where the ears' roots are with the hat off, on, and shuffled.

**A hand that is busy makes no face.** A feature that uses a hand's
gesture as a button says so with a `WirenookHandClaim`
(`net.wirenook.assets`): the laser pointer that pings on a fist, and
anything that is aimed before it is set down (below). While such a
feature's parameter is on, and afterwards until that hand has relaxed or
1.2 s have passed, the expressions, the blink, the tracking hand-over and
the ear poses all read that hand as making no gesture, so a trigger pull
that places a portal is not also a grin. The other hand's expressions go
on working. The generator finds the claims on every feature a variant
lists and gives the avatar one small layer per claimed hand, after the two
gesture layers.

**Away.** Every avatar shows that its wearer is away, and has an "AFK"
switch at the top of its menu to say so by hand (`WN/Away`); VRChat's own
AFK (a headset taken off, the system menu, the End key) does the same.
There are three ways of showing it, and a variant has one, named by `afk`
in `Spec/variants.json`:

| `afk` | What the avatar does | Feature | Which variants |
| --- | --- | --- | --- |
| `nap` | Stands asleep, nodding off, eyes shut, ears hanging, Zs rising from the head. | `Wirenook Nap` (`net.wirenook.locomotion`) | The ones with nothing to spare: `cass-lite`, `cass-gaits`, `meta` and the variants on it, `wirenook-contacts`. And the Android and iOS builds of every variant that vanishes. |
| `crash` | Locks where it stands, tears and glitches, its eyes small blue error screens, an error window reading AFK beside it, a device-unplugged cue and a buzz. | `Wirenook Away` (`net.wirenook.party-tricks`) | The machine and the cyber wardrobe: `wirenook-bot`, `wirenook-bot-priv`, `cass-cyber`, `cass-quickhack`. |
| `vanish` | Goes up in a swirling puff of smoke, and with Leave a Log leaves a log standing where it was; comes back in another puff. | `Wirenook Away (Vanish)`, which works the vanishing act of the party tricks | Everything else: `cass`, `cass-adv`, `cass-flashlight`, `cass-lantern`, `cass-contacts`. |

The packages' READMEs have the whole of each. The avatar adds things of
its own to all three, in layers that already owned those shapes and bones
(the blink and the poses) and are outside the two that MMD worlds
silence: the ears hang; the eyes stop blinking and, for the crash, each
becomes a small blue error screen with a sad face, or shut for the nap,
which says it is napping through an animated parameter
(`WirenookSignals.Asleep`). While cass naps, both expression layers fall
back to neutral, so the nap's closed eyes are the only eyelids; before
2026-11-28 an expression held through a nap closed them a second time
over the first. The screen is the toon shader's
(`net.wirenook.assets`), drawn on the faces of the eyes' UV tile; where on
an eye its picture goes is written into the model's third UV set as it is
imported (`CassModelImporter`).

A variant cannot take off a feature of the variant it extends, and
`cass-cyber` extends `cass`. So the features of every flavour a variant's
line has named stay on its prefab, the variant's root says which one it
wants (`WirenookAfkChoice`, with a second choice for Android and iOS), and
the build leaves the others out, keeping their expression parameters in
place so that the list is the same everywhere (`net.wirenook.assets`). The
checks fail a variant that builds with no way of being away, with two, with
another than its `afk` says, or without exactly one "AFK" switch at the top
of its menu.

The switch cannot mute the microphone, because VRChat gives an avatar no
way to. `modules/party-tricks/tools/away_mic.py`, run beside VRChat with
OSC enabled, does it from outside for all three flavours (it listens for
`WN/Away`), and unmutes on return only if the mute was its own and nothing
has touched the microphone since.

## Variants and uploads

`Spec/variants.json` lists the upload variants. Each is a prefab variant of
the root prefab, or of another variant, with feature prefabs added as
children.

| Variant | Rank on PC | What it is |
| --- | --- | --- |
| `cass-lite` | Good | The one for where performance is tight: the low-polygon model on PC too, in the casual wardrobe, locomotion, the Face Tracking switch, the Outfit menu, and the nap while away. Nothing else, and nothing is to be added. |
| `cass` | Good | Everyday, and what the rest start from: the full model in the casual wardrobe, which is Cor's (a high-necked knitted sweater, denim shorts, socks and heeled lace-up boots, with an open brown vest, a brass pin and a red bandana; the vest and the bandana come off, and the boots' heel makes the figure stand 8 cm taller, on a skeleton raised to match; see [Wardrobes](#wardrobes)), locomotion baked for this avatar's own skeleton, vanishing while away (a nap on Android and iOS), the party tricks (a bonk hammer, a vanishing act in a puff of smoke, with or without a log left behind, a mosaic censor for the head or the whole body, a busy sign) and the outfit shuffle. |
| `cass-adv` | Medium | For going out and for leading a group: everything `cass` has, and flight, a stepladder for a lifted play space, a carry seat, a catch-up portal, four seats to put down in a ring or facing a screen, a laser pointer that can ping the spot it points at, a megaphone, a flashlight and a lantern, screen notices, and a beacon that shows where the wearer is through walls. |
| `cass-flashlight`, `cass-lantern` | Poor | `cass` with the adventure kit and one real light: a spotlight in the flashlight, or a point light in the lantern, which can be placed in the world. They carry that one tool and not the other. A light ranks an avatar Poor and a second Very Poor, hence one each. On mobile the tool is there without its light. |
| `cass-contacts` | Medium | For playing with contacts: everything `cass` has, everything in `net.wirenook.contacts` (it reacts to VRChat's standard contact traits, and carries the tester, the launcher, the shield that burns and the targets), and the shape collector. One avatar to clone for both halves of a test. On Android and iOS it is `cass`: what it is for is PC only. |
| `cass-shuffle` | Medium | `cass` with the outfit shuffle taken as far as it goes. It wears the western wardrobe, whose hat, skirt, vest and boots are what there is to shuffle, and each viewer's roll can also dress her from the cyber wardrobe, or stand the robot in her place. On Android and iOS it is `cass`. See [The shuffle, with guests](#the-shuffle-with-guests). |
| `cass-gaits` | Good | A sampler for choosing how the avatar walks: every walk style of the locomotion package, with a Walk style menu to switch between them in game. Not a variant of `cass`. See below. |
| `cass-cyber` | Good | `cass` in the cyber wardrobe: a techwear jacket with lit seams, a utility vest, a pleated skirt with a lit hem, chunky boots and a headset in place of the hat. It crashes while away where `cass` vanishes. See [Wardrobes](#wardrobes). |
| `cass-prairie` | Medium | The one with a skirt: `cass` in the prairie wardrobe, a western outfit after a drawing of Cor's: a hat the ears come up through, Cor's sweater tucked into a tiered gingham skirt, the heeled lace-up boots, and the casual wardrobe's vest, pin and bandana. The hat is on to begin with; the hat, the vest and the bandana come off. The skirt goes with the legs on every platform. It carries the whiteboard on PC. See [Wardrobes](#wardrobes). |
| `cass-rodeo` | Good | `cass` in the rodeo wardrobe, a stage costume embroidered with a night sky: a midnight bolero with fringed yokes and sleeves, a ruffled blouse and a bolo tie, a champion's buckle, a full skirt over petticoats, inlaid boots with spurs, and a very small hat pinned beside the left ear. The hat is on to begin with, and is all that comes off. Uploaded private until it has been seen in a client. See [Wardrobes](#wardrobes). |
| `cass-quickhack` | Very Poor | The cyber build carrying Quick Hack by DiNe Shop, a bought prop that is not in this repository. Uploaded private, and only made where the prop has been imported. The prop is made for PC alone, so Android and iOS get `cass-cyber`. See [Assets that are not in the repository](#assets-that-are-not-in-the-repository). |
| `cass-fancy` | Medium | `cass` in the fancy wardrobe: Romantic Oath by Zorra Arce, a bought outfit refitted to this figure (a shirt and waistcoat, shorts over tights, a tailcoat and a cape), which is not in this repository. The Vest switch takes the tailcoat off and the Skirt switch the cape. Android and iOS get a thinned copy without the tailcoat. Uploaded private, and only made where the outfit has been imported and the wardrobe built from it. See [Wardrobes](#wardrobes). |
| `wirenook-bot` | Good | Not cass at all: a low-poly robot with a sprite face, carrying the same drop-in features. See [The robot](#the-robot). |
| `wirenook-bot-priv` | Medium | The robot with a hot spring to set down in the world, whose water gives off VRChat's standard Water tag, and the sparks and smoke the robot gives off in water; flight, the stepladder and the hand tools beside them. The spring's model is a bought asset that is not in this repository: uploaded private, and only made where it has been imported. Android and iOS get the robot with flight. See [Assets that are not in the repository](#assets-that-are-not-in-the-repository). |
| `wirenook-contacts` | Medium | The robot as the build for playing with contacts, for whoever would sooner not wear cass to do it: the contact kit and the shape collector that `cass-contacts` carries, on the robot (the robot alone on Android and iOS). It stands on the robot's root and leaves `wirenook-bot`'s party tricks and campfire behind to fit in 256 synced bits (it uses 170), and naps when its wearer is away. |
| `wirenook-manifolds` | Medium | The robot with three Calabi–Yau manifolds to set down in the world: the pictures of z1^n + z2^n = 1 for n = 3, 4 and 5, a metre across, hung at chest height and turning slowly, held in place for everyone by world-sync's placer. It carries what `wirenook-bot` carries, and flight; Android and iOS get that without the manifolds. See [The robot](#the-robot). |
| `meta` | Excellent | Not cass either: a low-poly game master in a hooded robe with nothing in the hood, and trim in a colour its wearer chooses. The base for the avatars that run a game or watch one, kept light enough to rank Excellent on every platform. A base only (`"base": true`): built and checked, never uploaded; its own avatar was deleted on 2026-11-28. See [The game master](#the-game-master). |
| `audience` | Good | `meta` in the tragedy mask, for watching a game (the hands change the mask, as they change cass's face, and Presence ▸ Mask puts it away): it loads seen and heard by the rest of the audience and by the tragedians who choose to watch it, and by no player. Its wearer can show themself to everyone and be heard by everyone instead; that is all it can do. No game-master kit. Flight on PC. Excellent on Android and iOS. See [Presence](#presence). |
| `tragedian` | Medium | `meta` in the comedy mask, which the hands change and Presence ▸ Mask puts away, for anyone behind the scenes, with no part of the kit held back: it loads unseen, and carries what it takes to run a scene behind one menu entry: dice rolled for everyone or in secret, a pause, three zone markers and a two-ended portal set down in the world, a light and a laser on the fingertip, a skeleton key for contacts, notices for a table, and Block obnoxious effects. It serves a wearer in VR and one at a desk alike (things are aimed with the finger or the head). With presence as a tragedian, flight, Dash and a seat to carry someone on. Medium on Android and iOS too. See [Running a scene](#running-a-scene). |
| `tragedian-crypt` | Poor | `tragedian` made over for one adventure, as an example of doing that: zones that are hot, cold or windy, a danger zone that warns before it strikes, a barricade that hands take apart or fire burns, a chest that opens once its key is found, a swinging blade and a rift that hands seal, all laid out behind the scenes and made live with one switch. On Android and iOS it is `tragedian`, with its kit. See [One module's game master](#one-modules-game-master). |

### How much a variant carries

There were twelve variants, most of them `cass` with one more thing, and
which one to wear was a question with too many answers. The rule now:

- **Every `cass` wears the casual wardrobe unless it is there to wear
  something else** (the owner's rule, 2026-12-28). The hair, the sweater
  and the face are the same on all of them, and another outfit needs a
  variant that is about that outfit: `cass-prairie` for a skirt,
  `cass-shuffle` for changing clothes, and `cass-cyber`, `cass-rodeo` and
  `cass-fancy` for theirs. A wardrobe is not inherited: a variant that
  names none wears the first one, western.
- **What a variant carries goes by the rank it is held to and what it is
  for.** `cass-lite` carries nothing it can do without. A variant held to
  Good carries every reusable feature that fits at Good. A variant that is
  Medium anyway (the placed props of `cass-adv` are meshes of their own,
  which nothing can help) carries everything that is of use to it, and
  does not try to stay at Good.
- **A feature that costs a platform its rank is left out there, not
  everywhere.** A feature in `variants.json` can be marked `pcOnly` for
  one variant: `cass` leaves the tricks and the shuffle out of its Android
  and iOS builds, where they would take it from Medium to Very Poor, and
  keeps their parameters so that the list is the same on every platform.
  On mobile, `cass` is therefore `cass-lite`.
- **Two things are on every variant, by rule.** The "AFK" switch, with
  whichever of the three ways of being away the variant names, and the
  "Invisible" switch (`Wirenook Unseen`, `net.wirenook.adventure-tools`):
  one synced bit, one animator layer and one constraint (which takes the
  nameplate away), so it costs no variant its rank, `cass-lite` included. Neither is listed under a
  variant's `features`; the spec adds them, and `verify` fails a build
  without them. A variant with presence keeps the invisible switch's
  layer, which presence draws the avatar through, but not its entry in
  the menu: presence is how its wearer hides, and a second way to vanish
  beside it was one switch too many on a crowded top page. What a wearer
  has set down in the world (a campfire, seats, a portal, a course of
  shapes, a lamp left standing) is not part of their figure and stays
  drawn for everyone while they are invisible: world-sync's anchors and
  placers mark it `WirenookApart`. A spectre has one of three looks, and
  a variant names its own with `invisibleLook` in `Spec/variants.json`
  ("hologram", which is what a variant gets when none is named,
  "utility" or "mist"; `meta` names "utility", so `audience` and the
  tragedians have it, and taking that one line out puts them back).
  `SpectrePreview.Looks <slug> <tag> <hues>` renders a variant in all
  three to `dist/validation/spectre/<slug>/<tag>/`.
- **Features share what they can.** The build keeps one audio source for
  every feature whose sounds are short cues from the avatar itself
  (`WirenookSharedSound`), where each used to bring its own; signs (the
  AFK window, the contact reactions) are geometry in the avatar's own
  mesh and material and take turns in it; hand-held props join the
  avatar's mesh as before. What cannot be shared is a thing left standing
  in the world, which has to be a mesh of its own with its own slots.
- **When the 256 synced bits run out, features take turns; the places
  of things in the world do not get coarser.** Three variants are within
  twelve bits of the limit (`cass-contacts` 254, `cass-adv` 245,
  `wirenook-bot-priv` 244). On a variant that sets things down,
  world-sync's bus is 57 of them for where things stand (two bytes an
  axis), and 8 more each for a value and a heading. The owner's rule, of
  2026-12-06: that precision and that round time are not what gives. What
  gives is that a setting which changes rarely is sent in turns over
  several sync updates, not held in a synced parameter of its own. The
  mechanism is the bus's own and is built and in use: its channel reads
  out one slot at a time, and with `values` every slot has a byte that
  every client holds under one unsynced name, for eight synced bits in
  all however many slots there are (`modules/world-sync`'s README, "A
  value for each slot"). A slot need not be a place, so a feature's dial
  or choice can ride it today as `bus.Value(slot)`. What it costs is
  time: a change reaches the people present a second or two later, and a
  late arrival waits a round, which the `wanted` bools keep as short as
  what is in use. So the first things to move are the ones nobody
  watches change: saved choices (the hot spring's canopy and rock, the
  manifolds' turning, an outfit, a light's colour), never a hand, a
  hit or anything a viewer follows with their eyes. Not built yet, and
  wanted before the first variant needs it: a byte unpacked into eight
  switches on every client (a value is one float; eight toggles in it
  need a decoding layer), and a check that plays a late arrival through
  a round with such a slot in it.
- **Every sound is a recording.** Since 2026-11-28 each sound a feature
  plays is cut by `tools/sfx.py` in `net.wirenook.assets` from CC0
  recordings: Kenney's packs, and OpenGameArt for fire, air, water and
  ice. Nothing is synthesised any more; that package's `CREDITS.md` names
  the source of each.
- **Flames flicker.** The match, the burning marshmallow, the lantern's
  glow and the crypt's barricade leap by the scale of the flame's own bone
  (`Flicker` in `net.wirenook.assets`), which works on Android and iOS and
  costs no slot; the campfire's toon shader moves each tongue on its own.

| Was | Is now | Why |
| --- | --- | --- |
| `cass-party` | `cass` | The tricks fit beside the everyday build at Good. |
| `cass-event` | `cass-adv` | It was `cass-adv` with more; `cass-adv` now has all of it and is Medium, as this was. |
| `cass-shapes` | `cass-contacts` | The shape collector is a contact game, and lives with the others. |
| `tragedian-desktop` | `tragedian` | The one kit serves a desk and a headset, told apart by VRChat's `VRMode` (2026-12-11). |
| `cass-bunny-test` | `cass` | It was a private trial of Cor's hair, ears and tail. Every cass variant wears them now (2026-12-11). |
| `cass-fancy-bunny-test` | `cass-fancy` | It was `cass-fancy` with Cor's hair, ears and tail, which `cass-fancy` now has. |
| `tragedian-probe` | nothing | It was a test rig, `meta` wearing the probe of `net.wirenook.selective-animation`. VRChat stopped returning its avatar and it was not given another (2026-12-12). |
| `cass-casual` | `cass` | It was `cass` in Cor's clothes, which `cass` now wears (2026-12-28). The whiteboard went to `cass-prairie`. |
| `cass-cor-test` | `cass` | It was a private trial of Cor's hair, ears and shorts, which `cass` has (2026-12-28). |

Those nine are listed under `deprecated` in `Spec/variants.json`, with
the avatar ids they were uploaded under. Their prefabs are gone from the
repository. `scripts/cass.sh retire <slug>` takes a deprecated variant's
avatar down from VRChat; it refuses anything that is not on that list.

`cass-shuffle` was a fourth, folded into `cass` when the shuffle became a
switch in the Outfit menu. It is back, on the avatar id it always had,
because the shuffle grew past what `cass` can carry at Good; `cass` keeps
the shuffle it had.

**The Outfit menu** of the western wardrobe has four switches (a wardrobe
with less to take off offers fewer: the casual one, on `cass`, has the
vest alone), each with an icon of its own: the
boots, the hat, a tiered gingham skirt, and an open vest with a
neckerchief worn over the sweater. ("Short Hair", Akane's short hair in
place of Cor's, was retired on 2026-12-20: Cor's hair is the one
hairstyle, and its triangles were the cheapest saving on the avatar.)
The skirt and
the vest rest on and the hat rests off, so the avatar as it loads is the
outfit of the reference art, in Cor's hair. The vest carries a MERX
badge on PC: its star across a dark plate, an orbit and a planet, with no
lettering.

A garment with nothing under it has no switch. The body base is a doll
body with no underwear layer, so `uv-tiles.json` marks the torso and the
hips as zones that have to stay covered (`cover`), and the menu offers a
switch only where no combination of the offered switches could bare one
(`TileLayout.Offered`). The sweater is all there is over the torso, so it
stays on. Two garments cover the hips; the shorts give way to the skirt,
so they are the layer that stays, and the skirt's switch chooses between
the two. Boots come off, because bare feet are just bare feet. The rule is
worked out from the tiles, so a wardrobe that gains something to wear
underneath (a swimsuit over the same zones) gets its sweater and shorts
switches back without anything else changing. A switch that is not offered
is not synced either.

**Shuffle**, the menu's last entry on `cass` and what builds on it, makes
the avatar change its outfit whenever a viewer looks away from it and
back. Each viewer's client rolls for itself; nothing but the switch is
synced, and no two people need see the same outfit. It lays its outfit
over the wearer's own choices through a layer whose weight the switch
sets, so switched off it changes nothing. In the casual wardrobe all it
can change is the vest; `cass-shuffle` has the outfits. PC only: the outfits are UV
tiles.

#### The shuffle, with guests

`cass-shuffle` is `cass` in the western wardrobe with a fuller shuffle
(`Cass Outfit Shuffle (Guests)`, generated by `BotShuffle` in
`net.wirenook.bot`, the package that knows both avatars). It is a joke,
and is priced like one. Besides the outfits of the western wardrobe, a
viewer's roll can be:

- **Something from the cyber wardrobe**, in seven outfits: all of it, with
  and without the headset, the jacket over the gingham skirt, the sweater
  over the cyber skirt and boots, and so on. A wardrobe is otherwise a
  different avatar, its garments the same meshes on the same UV tiles;
  here the cyber garments ride along as a mesh of their own, so that an
  outfit can take each garment from either. They are the low-polygon
  ones: with the full ones the avatar would pass 70,000 triangles and be
  Very Poor.
- **The robot**, three rolls in twenty. Cass is gone altogether, hidden
  tile by tile like any garment, and `wirenook-bot` stands in her place.
  The two skeletons name their bones alike and Modular Avatar merges an
  armature by name, so each of the robot's bones becomes hers: every
  rigid piece of it sits at her joint and turns as her limb turns. It is
  the robot drawn out to her build, with gaps where her limbs are longer
  than its own and a tangle where her fingers are, and it walks, sits and
  waves exactly as she does. Its face works: the expressions follow the
  hands, it blinks, and its mouth follows speech, from an FX layer on
  VRChat's `Viseme` parameter, since VRChat itself only moves an avatar's
  own face.

Both guests are on the avatar all the time and hidden the way outfits
are: their materials are copies that rest with the tiles hidden, and a
layer of the feature's own shows what a roll wears. With the switch off
that layer shows nobody, and the Outfit menu rules as it does on `cass`.
Nothing more is synced than `cass` syncs. A variant cannot take off the
shuffle `cass` carries, so the feature says it replaces it
(`WirenookReplaces`) and the build leaves the plain one out.

What it costs, `cass-shuffle` against `cass`, both built for PC:

| | `cass` | `cass-shuffle` | Limit for Good |
| --- | --- | --- | --- |
| Performance rank | Good | Medium | |
| Skinned meshes | 2 | 5 | 2 |
| Material slots | 7 | 11 | 8 |
| Triangles | 62,431 | 67,209 | 70,000 |
| Bones | 113 | 119 | 150 |
| Texture memory | 8.3 MB | 8.8 MB | 75 MB |
| Download (packed here, see below) | 2.91 MB | 3.34 MB | |
| Synced bits | 86 | 86 | 256 |

As measured on 2026-12-07, with Akane's head and hair and the robot's
boosters (the texture memory and the download are earlier figures, not
measured again).
Nothing else that is ranked moves (phys bones, colliders, contacts,
animators). Two things make it Medium: three more skinned meshes (the
cyber garments, the robot's face, and its shell, which since it carries
booster flames in the hologram's material no longer joins the garments)
and four more material slots (one on each of the first two and two on the
shell). Neither can be had for less while the guests are
meshes of their own, which is why this is a variant and not a part of
`cass`. The triangles are the tight one: 2,791 are left before Very Poor,
and the party tricks it inherits from `cass` are counted in that.

**It makes room at its own expense.** The shuffle is a joke, and nothing
else is to be thinned so that it fits. For a while Akane's short hair kept
88 in 100 of its triangles on every full build, because with the hair
whole this variant built to 70,823; since 2026-12-07 the hair is whole
again, and this variant alone takes its shorts from the low-polygon model
(`liteParts` in `Spec/variants.json`, 972 triangles for 3,640). They fit
the full body, without the stitching. The next thing it needs room for
comes out of this variant the same way.

The download grows by
0.43 MB; the sizes are from packing each build into an asset bundle here
(`BundleSize` in the harness: Unity's packing, not the SDK's), so they
are for comparing, and the upload's own may differ.

What is fragile about it:

- While a viewer has the robot, anything the build joined to cass's own
  mesh is hidden from that viewer with her: the bonk hammer, the busy
  sign, They sit on the UV tile that is never otherwise hidden. The smoke
  of the vanishing act is a mesh of its own and stays.
- The robot roll hides cass by giving weight to a second layer
  (`Shuffle Bare`) one frame after the outfit layer has changed, so for
  that frame her head and hands may show beside the robot.
- Avatar Optimizer merges the robot's shell with the cyber garments. That
  is harmless only because the two are hidden through different tiles;
  a guest that used a tile the other uses would show and hide with it.
- The cyber garments are the low-polygon ones over the full body. They
  were looked at standing; where they do not quite meet the skin has not
  been hunted for.

**The skirt** is cloth on physics, carried by the legs. It hangs on ten
chains of three bones, jointed at the seams between its tiers. The four
chains in front of the thighs hang from two lifts, one at each hip joint,
that a rotation constraint turns half of the way with its thigh; the six
round the sides and back hang from a root that stays with the hips. A knee
that comes up therefore takes its cloth with it at once, however fast it
comes: left to physics alone, a quick knee went straight through. Three
PhysBones do the rest, each chain on a hinge that lets it swing straight
out from the body or back in, with capsules along the upper and lower legs
to push them: sitting lays the cloth over the thighs, and a heel kicked
back lifts the hem behind. A stride swings the front of the skirt with it,
by half the thigh's angle. The PhysBones are switched with the skirt and
are not simulated while the shorts are worn.

### The robot

`wirenook-bot` is a second avatar built by the same pipeline, there to
show that what cass carries is not cass's: the features are dropped onto
it unchanged. It also turns up on cass's own skeleton, as a guest in
`cass-shuffle` (see [The shuffle, with guests](#the-shuffle-with-guests)).

It is a low-poly humanoid, 2,325 triangles, with blocky pixel textures on
one atlas, five jointed fingers on each hand, a rocket motor on each
ankle, and rabbit ears and a tail projected in light from emitters on its
head and back. Its model is
generated by `blender/bot/` (its README has the contract) and lands in
`Packages/net.wirenook.bot/BlenderExports/bot.fbx`.

**The face is sprites.** The head is a monitor, and each eye shape, mouth
shape and overlay is a quad that rests hidden inside the head and is
brought to the screen by a shape key (`Spec/face.json` lists the 96). So
the things VRChat and MMD worlds animate by name still work: the fifteen
visemes are mouth sprites, each MMD shape shows the sprite nearest to
what it means, and a blink is a sprite. `Spec/expressions.json` says
which sprites make each of the expressions the hands choose; the gestures
are cass's own, so the same hand makes the same face on either avatar. While the wearer is
away the screen shows a bluescreen.

**The ears and tail follow the face** (since 2026-11-28). Each expression
in `Spec/expressions.json` also names a mood for them: a pose on every
platform, and on PC a tint as well, with the ears glitching for angry,
afraid and flummoxed; while away they droop and dim. The light they are
drawn in is a transparent pass of the toon shader whose accent properties
act only on a material marked as an accent, so animating them leaves the
body alone and costs no slot (`BotEars`). On Android and iOS the ears are
drawn with the body's material and only take the pose. The robot guest of
`cass-shuffle` has the same layer.

**It shorts out in water** (since 2026-12-04). A contact receiver from its
feet to its chin feels VRChat's standard `Water` tag, the wearer's own and
everyone else's, and while it does the screen goes to the error screen for
a fraction of a second at uneven intervals, mostly calm in between (a
short every three seconds or so); out of the water it dries off for a few
seconds with one last flicker (`BotWater`). The screen is the face's own
layer, so this is on every variant of the robot and costs nothing. Sparks
spat from the rim of the monitor, a little grey smoke off the top and a
quiet crackle with each short are a feature of their own, `Bot Water
Sparks`, timed by the same cycle: two particle systems are two material
slots, which `wirenook-bot` does not have at Good, so `wirenook-bot-priv`
carries them. Nothing is synced; every client feels the water and runs
the cycle for itself.

**How it joins the pipeline.** `BotBuild` generates the robot's own
materials, FX controller, menu and root prefab, and is marked
`[AvatarRootBuilder]`, which is all `scripts/cass.sh rebuild` needs to
call it. Its variant in `Spec/variants.json` names that prefab as its
`root`, and from there it is built, checked, pictured and uploaded like
any other; the checks that are about cass's model (its blendshapes, the
MMD contract of its mesh) are skipped for it. Its humanoid bones go by
cass's `skeleton.json`, whose bone names it shares.

**What it carries**: a way of moving of its own (below), the crash while
away with its AFK window and sounds, the party tricks, and the campfire
from the skill checks of
[`contacts`](https://github.com/CassidyPrather/contacts): a fire
to set down that a match lights and water puts out, and a marshmallow
that toasts over it, burns if it is left, and can be eaten. The features
that were there before it were not changed to fit it.

The face is a mesh of its own (`Body`) and everything else is another
(`Shell`): Avatar Optimizer keeps a mesh with blendshapes apart from the
rest, so props and signs join the shell. On Android and iOS the hologram
is drawn with the body's material, solid where on PC it glows, which
keeps the avatar at two material slots; the tricks and the campfire are
left out there.

**How it moves.** Not like a person: `Prefabs/Bot Locomotion.prefab`
replaces the Base and Additive layers with the robot's own, and the
package's walk is not on it. The motions are written in
`Editor/BotMotion.cs` and laid out over velocity by
`Editor/BotLocomotion.cs`; `net.wirenook.locomotion` bakes them on the
robot's skeleton and supplies the state machine, which is VRChat's default
one (`CustomLocomotion` there).

- **Standing**, it does not move at all. At a desktop a forearm ticks up
  and back now and then, one after the other, and the knees take up their
  slack: each at one speed, stopping dead.
- **Walking**, it has one clock. A cycle of two steps takes half a second
  at every speed and only the length of the step changes. A foot holds the
  ground for half the cycle, then goes straight up, straight across and
  straight down. The body rides level, lower the longer the steps; the
  arms are bent square and change places at each footfall. It steps ahead
  and back up to 2.2 m/s, and sideways up to 0.6 m/s, which is as far as
  one foot clears the other.
- **Sliding** is what it does where its legs cannot keep up: sideways from
  1.4 m/s and ahead or back from 3.1 m/s it is off the ground, legs
  locked and toes down, the whole body tipped as one piece toward where it
  is going, arms swept back (or out, sideways). VRChat's walk, strafe and
  run are 2, 2 and 4 m/s, so on a keyboard it walks ahead and back, slides
  sideways and slides when it runs. A thumbstick passes through the
  mixtures between.
- **Crouched**, the same two at a squat. **Lying down**, it holds VRChat's
  own still pose and slides: it has no crawl.
- **In the air**: going up it is straight as a rocket, toes pointed; coming
  down the knees bend and the arms go out; a long drop spreads everything.
  **Landing**, the knees take it at once and it comes back up in two
  notches.
- **Flying** (with `Wirenook Flight` on, as `wirenook-bot-priv` has it) is
  sliding with nothing under it: the same rigid tip, at every speed from
  hanging in place.
- **What it does all that on** is the rocket motor on each ankle. The
  model has a flame on a bone of its own under each shin, in the
  palette's blues and violets, and a layer of the robot's FX controller
  sizes them (`BotBoosters`): out while it stands or steps, lit and short
  while it slides (the ground is near), lit going up in a jump, and with
  flight on lit throughout, as long as the model made them hanging in
  place and up to 1.8 times that at 7 m/s. They flicker, out of step with
  each other. The layer reads what VRChat gives every animator on every
  client (velocity, Upright, Grounded, Seated, AFK) and the flight
  switch, so it syncs nothing and is told when the body slides by the
  same numbers the body is. The glow round each flame is the hologram's
  material, so it takes the ears' mood and their glitch, and on Android
  and iOS it is solid. `Tools > Wirenook > Bot > Verify Boosters` plays
  the layer and reads the flames' lengths back in twenty situations.

The way it moves costs nothing in rank and is the same on every platform: there are no
objects, parameters or sounds in it (the motors are part of the model: 220 triangles and two bones). `LocomotionPlay` in the harness
plays it on the built variant and measures the feet. The Base controller
is 13 MB of keys, so a rebuild bakes it only when the model, the motions
or the locomotion package have changed (`Generated/Locomotion/baked-from.txt`).

**Manifolds.** `wirenook-manifolds` is `wirenook-bot` with three
Calabi–Yau manifolds to set down (`Prefabs/Wirenook Manifolds.prefab`,
`Editor/BotManifolds.cs`): the pictures of z1^n + z2^n = 1 for n = 3, 4
and 5, which are two-dimensional slices of a torus, a K3 surface and the
quintic threefold (the last is the one in every book). The graphics are
`net.wirenook.assets`' (`CalabiYau`, which also keeps them as mesh assets
for a world or a prop), in the palette's cyan, blues, magenta and
lavender, a colour to a patch.

Each is a metre across, hangs with its middle 1.3 m over the spot it was
set down on, over a ring of light on the ground, leans 20 degrees, and
turns two ways at once. The picture is the shadow in three dimensions of
a surface that lives in four, so turning it about the vertical (once in
80 seconds, the quartic the other way from the other two) shows one
shadow from every side and nothing more. The other turn is in the plane
of the picture's up and the direction the picture leaves out: what was
hidden comes into view and what was seen goes out of it, every point
rising and falling where it stands, and the surface flows through itself
until, half a turn on, it is the picture it was the other way up. That
turn takes the cubic 40 seconds, the quartic 48 (the other way) and the
quintic 60, so no two keep step, and all of it comes round every four
minutes. A point under such a turn is at still + cos(angle) one way +
sin(angle) another, so it is two blendshapes for each manifold, their
weights going round a circle (`CalabiYau.Moving` and `Curves` in
`net.wirenook.assets`, where any other plane of the four dimensions can
be asked for): exact at every angle, the shading with it, with no
shader, no parameter and nothing more in rank.

They are set down as everything left in the world is, by world-sync's
`Placer`: `Manifolds` in the menu has one entry for each to aim it (the
right hand in VR, the head at a desk; it is a hologram while it is in
hand), the button over the wrist or `Set down` leaves it, `Facing` turns
it, and `Clear All` takes all three away. Where each stands and how it
was turned are synced and kept for latecomers. How far round it has
turned since, either way, is not: every viewer's copy turns in its own
time, and `Turning` off (synced, saved) settles all three, in a second
and a half, to the picture in the books, standing the way they were set
down. Switched on again they set out from there.

All three are one skinned mesh in the shared `wirenook` material with a
bone and two blendshapes each: 9,888 triangles (96 a patch a side, both
sides being geometry), one material slot, and a third skinned mesh,
which is what makes the variant Medium. With flight (the boosters burn for it) it
builds to 16,142 triangles and 221 of the 256 synced bits. Android and iOS
builds leave the manifolds out: the mesh is one more than a robot there
has room for at its rank, and their shader is not allowed.
`Tools > Wirenook > Bot > Rebuild Manifolds` generates the prefab and
`Verify Manifolds` checks the mesh's size, that every vertex is tagged
with its own thing (which is what makes the one in hand a hologram) and
that the renderer reaches everywhere the placer does; and of the turn
through the hidden dimension, read from the mesh and the clip
themselves, that each has its two shapes, rests as a picture of itself,
keeps its weights between 0 and 100 and on their circle at an even pace
all the way round, ends the clip where and as it began, never comes
farther than half a metre from its middle, and keeps every patch joined
to its neighbours. `PlacerProbe.Render` in the harness draws them
standing on their spots, `ManifoldPreview.Motion` each at eight angles
of that turn and all three through forty seconds of the clip, and
`ManifoldPreview.Planes` one of them turning in each plane that holds
the hidden direction.
Not seen in a client yet, so it goes up private (`unreleased` in its
variant): take that line out, `scripts/cass.sh rebuild`, then
`scripts/cass.sh publish wirenook-manifolds` makes it public.

It went up private at first (`unreleased` in its variant) and was made
public on 2026-11-26: that line taken out, `scripts/cass.sh rebuild`,
then `scripts/cass.sh publish wirenook-bot`. The `meta` variants went
the same way a day later.

### The game master

`meta` is a third avatar on the pipeline, and the base of the ones that
run a game or watch one: a low-poly figure in a hooded robe, 1.75 m, with
nothing in the hood. No face, no visemes, no shape keys; one mesh, one
material, one 256 px atlas, 1,878 triangles. Its model is generated by
`blender/meta/` (its README has the contract) and lands in
`Packages/net.wirenook.meta-avatar/`, where `MetaBuild` makes the rest
and is marked `[AvatarRootBuilder]` like the robot's. The package is not
called `net.wirenook.meta`: Unity takes a folder whose name ends in
`.meta` for the meta file of a folder that is not there, and says so on
every refresh.

It is kept as light as an avatar gets, so that the performance filters of
people who have never seen it let it through. Built, it ranks
**Excellent on PC, Android and iOS**, and costs 10 synced bits. All it
carries is the dial for its colour, the nap while its wearer is away and
the invisible switch every avatar has.
Variants for particular jobs extend it; what they add is theirs to
account for.

**The head that is heard is not the head that is seen.** A player's voice
and nameplate follow the humanoid head bone, and avatars built on this
one will move that bone away on purpose, for some viewers, to go unheard
by them. So the humanoid `Head` carries no weights and nothing hangs off
it in the model. The hood is on `HeadVisual`, a bone beside it under the
neck in the same place, which a rotation constraint makes turn as `Head`
turns (the turn, not the place) and a `VRCHeadChop` hides from its own
wearer, since VRChat only shrinks `Head` itself in first person. Its root says so (`WirenookFreeHead`,
`net.wirenook.assets`), and the build then sends whatever a feature
mounts on the head bone (the nap's Zs) to `HeadVisual` instead, so that
it stays where the head is seen. `meta` itself never moves `Head`;
[presence](#presence) does.

**The signature colour.** The trim, the runes, the gems and the tips of
the index fingers are painted in one cyan, and the wearer turns a dial
("Colour", in the menu) to turn its hue. The convention is not this
avatar's but `net.wirenook.assets`'s, so that tools from other packages
can follow the same colour: one synced, saved float (`WN/Signature`, 8
bits), one material property (`_WirenookSignature`) that the build drives
on every renderer whose material has it, and a mask on `Wirenook/lilToon`
that says which texels are painted so. On Android and iOS the build draws
such a material with VRChat's Toon Standard, whose masked hue shift is the
same arithmetic, and drives that; the two come out alike
(`SignaturePreview`). The package's README has the whole of it.

**What else is its own.**

- The hood's point and the lobe of each cuff sway on PhysBones, three
  components over four bones, with no collision and no grabbing. They sit
  under one object marked PC-only; Android and iOS leave it out and the
  figure is rigid there.
- Each finger and thumb is one welded tube, from a ring inside the hand
  to the tip, whose joint rings follow the two bones either side half
  each; a curled finger bends as one piece and the knuckle leaves the
  palm without a gap (since 2026-11-28; before, they were separate boxes).
  The model's validator poses the joints 51 ways and fails on faces that
  would flicker against each other.
- It naps while away. The nap is a humanoid pose, so the hood nods.
- It has no hand expressions, and its FX controller is three empty
  layers: the two that MMD worlds silence are kept in their places so
  that features are merged in after them, as on every avatar here.
- Avatar Optimizer's MMD world compatibility is off for it. That setting
  keeps a mesh called `Body` apart from everything else, for worlds that
  animate a face by that name; here there is no face, and it would cost
  the rank a second skinned mesh as soon as a prop joined the avatar (the
  nap's Zs). The checks only ask that a mesh called `Body` survives a
  build where the variant's own `Body` has shape keys.
- VRChat still writes `Viseme` and `Voice` for it (lip sync is set to
  parameters only), for a feature that wants to answer to the wearer's
  voice.

The mantle is a bib that hangs from the chest and a cap on each shoulder
that belongs to the upper arm alone, so a raised arm lifts its cap and
does not come through it (before 2026-11-27 it did; the model's validator
now poses the arms eleven ways and fails on a sleeve through the mantle).
Weak, and seen in pictures only: an upper arm twisted more than about 45
degrees while it hangs pulls a corner of its cap through the back of the
sleeve; the robe is joined trouser legs, which widens in a long stride
and stretches in a deep crouch.

### Presence

Every `meta` variant but the probe carries **presence**
(`net.wirenook.adventure-tools`, on `net.wirenook.selective-animation`):
its wearer chooses who sees them and who hears them, and each viewer's
own client works out which side of each choice it is on. Since
2026-11-28 it has two roles, and every `meta` variant but the probe
loads hidden from players.

- **Tragedians** (`tragedian` and its crypt variant)
  are everyone working behind the scenes, with the whole kit. They
  always see and hear each other, whatever anyone has chosen, and the
  invisible switch does not hide them from each other either. They first
  load Backstage: seen and heard by no player. Under Presence ▸ Settings,
  two switches face the audience: **See the audience** (on at first) and
  **Seen by the audience** (off at first).
- **The audience** (`audience`) is for watching. It first loads seen and
  heard by the rest of the audience and by the tragedians watching it,
  and by no player. Its only controls are Shown to everyone or to the
  audience, and Heard by everyone or by the audience: no selector, no
  cues, no audio source of its own.
- **Shown to** and **Heard by**, for a tragedian, are each one of
  everyone, no one, or the chosen. Five pairs are presets: Everyone,
  Backstage (no one for both), Narrate (heard by all, seen by no one),
  Whisper (heard by the chosen) and Appear (seen and heard by the
  chosen). The menu's switches stay lit for whichever is in force.
- **Presence loads as it was left, unless that was shown to everyone**,
  when it loads as it first did, so that changing into the avatar never
  shows anyone to the players by surprise. Who was chosen is not kept.
- **The chosen** are whoever the wearer points at and marks (aim with
  the head, hold Mark until the reticle shows a green disc). While the
  wearer is shown to or heard by the chosen only, the chosen see them as
  an apparition, with the spectre's light climbing over them, so they
  know the rest of the room does not see or hear what they do (PC only).
- **How the others look backstage.** Someone hidden from the room is
  drawn, for the people backstage and for themself, as a see-through
  spectre in their own signature colour. Someone shown to their chosen
  only is drawn for their own side as the solid apparition instead, so a
  tragedian who is partly visible stands out from one who is fully
  hidden, and one visible by accident is easy to spot. On Android and
  iOS the apparition looks the same as being seen.
- **An eye and an ear over each head.** Every presence wearer sees,
  over every other presence wearer, whether that person sees them and
  whether they hear them: green for yes, orange for "if they chose you"
  (a client cannot know whom someone else chose), red and struck through
  for no. Players see neither. They are made from the same model as the
  visibility rule, and the checks hold them to it for all 240 pairs of
  settings and viewers. PC only, like the reticle; on mobile they would
  need swatches on `meta`'s atlas.
- **Speaking to the chosen** (Whisper, Appear) is heard by the audience
  too, so stepping out to one player never silences a tragedian for the
  people watching.
- **How each client knows what the others are.** Each presence avatar
  carries two beacons that exist only on its wearer's own client, and
  two proximity receivers at the world's origin. How far a beacon stands
  from the origin says the wearer's role and settings, in levels 0.08
  apart. On any one client the only beacons are that client's own, so
  every other presence avatar there reads what this viewer is. This
  replaced the circle backstage used to be told by.
- **Not shown** is the invisible switch's layer, told by presence:
  nothing of the avatar is drawn on that client, by materials that draw
  nothing (see [Status](#status) for why it is never by switching a
  renderer off). **Not heard** moves the
  humanoid head bone two thousand kilometres up on that client, and the
  nameplate goes with the voice; this is what `meta`'s empty head bone is
  for. The avatar's root is marked `WirenookFreeHead`, the build sends
  what features mount on the head (the nap's Zs, the selector's eye) to
  `HeadVisual`, and nothing is left under `Head` to be carried off.
- **It rests undrawn.** Where its animations do not run (a viewer's safety
  settings), and for a tenth of a second after it loads, nobody sees it.
  Pictures of it here are of a copy with the renderers switched back on.

`modules/adventure-tools/Documentation~/presence-diagram.png` draws who
sees and hears whom for each role and switch.

`audience` ranks **Good on PC** (the flight's collider keeps it from
Excellent) and **Excellent on Android and iOS**, and costs 13 synced
bits. A tragedian's presence costs 12 bits and one contact more than
the plain presence did. Flight is PC only, as
everywhere.

`net.wirenook.selective-animation` has a probe for the mechanisms
under presence: seven lamps over the head, each lit separately on each
viewer's client. Two people wearing it find out in two minutes whether
the pointer finds one viewer, the latch keeps them, the circle knows its
own, parameter drivers run on other people's copies, a synced bool
arrives and `IsLocal` is what it should be; and with its one experiment,
"Strand me", whether VRChat stops the animator of an avatar that has
nothing drawn (that package's README has the steps). Until 2026-12-12 a
variant, `tragedian-probe`, was `meta` wearing it. VRChat stopped
returning that avatar and the owner retired it; no variant carries the
probe now, and wearing it means dropping `Wirenook Selective Probe` onto
a variant and uploading that.

The package's README has presence in full, including what it costs to be
unheard this way: it leans on where VRChat happens to put a voice, which
VRChat may change, and hiding a nameplate is something to check against
VRChat's rules before doing it anywhere people have not agreed to it.

`PresencePreview.Render <slug>` (through `scripts/unity-bridge.py invoke
Wirenook.Validation.Editor.PresencePreview.Render`) writes what each kind
of viewer is drawn to `dist/validation/presence/<slug>/`.

### Running a scene

`tragedian` is `meta` carrying **the game master's kit** of
`net.wirenook.adventure-tools`, for anyone working behind the scenes:
nothing in it is held back for one person running the game. With it come
presence as a tragedian (it loads unseen; see [Presence](#presence)),
flight and Dash (`net.wirenook.locomotion`), and the carry seat of
`net.wirenook.avatar-stations`. Everything below is behind one
"Tragedian" entry in the menu and in the wearer's signature colour.

- **Dice.** A coin, 1d6, 2d6, 1d20, 2d20. The wearer's client draws the
  numbers and syncs them; everyone near is shown them on a board over the
  wearer's head that reads from both sides, or, rolled in secret, the
  wearer alone on a board of their own (and the people backstage, if the
  wearer says so). A public roll shows whether or not the wearer does.
- **Pause.** One press drops a ring where the wearer stands, sized by a
  dial (other people see a turn of it a second or two later: the sizes
  ride the bus, below), and a sound. On PC everything outside the ring
  darkens for whoever is inside it, fading in over 1.5 s; everyone whose
  eyes are inside has a card on their screen reading "paused", which
  fades after a few seconds; and anyone outside sees a "paused" sign
  standing over the ring, turned to them and larger with distance (on
  Android and iOS, only the sign). The ring reaches 64 m and rests at 12.
  In a client, from inside the ring, nothing outside it darkened, and the
  editor, playing the built avatar as a stranger, shows it darkening: see
  [Status](#status).
- **Zones.** Three spheres to aim and set down, each sized by a dial and
  shown to everyone or to backstage only: a ring of dashes and two
  arches everywhere, and on PC a dashed line lying on whatever the
  sphere's edge crosses and a faint tint inside, drawn with stencil
  volumes, so with no depth texture and no light on the avatar.
- **Pointer.** A glow on the index fingertip, on with the pointing
  gesture or a switch, and a laser from it. It is also what things are
  aimed with.
- **Portal.** A door anyone can click and, set down separately, where it
  leads; with no second end it leads to the wearer, for whoever was left
  behind.
- **Skeleton key.** Sends any one of VRChat's nineteen trait tags by
  touch and shows which it feels. PC only: it is twenty contacts.
- **Notices** for a table ("Cards up", ...), seven of them; "Roll for
  initiative" went on 2026-11-28, since nobody at a larp rolls it. PC
  only, as the everyday ones are.
- **Block obnoxious effects.** A synced switch that covers everything
  within 25 m of the wearer with a darkened, greyed copy of the world,
  fading in and out over 1.5 s the same on every client. The copy is taken
  just after the opaque world and the sky and laid over the view last of
  all, so particles, see-through effects and other avatars' screen
  shaders in range are painted over; it stays on while the wearer is
  invisible. It is a way to take the edge off someone else's flashing
  effects, nothing more. It cannot reach: shaders also drawn last (queue
  5000) that land after it, opaque effects and ones that copy the screen
  earlier (those are only darkened and greyed), camera post-processing,
  viewers who have the wearer's shaders blocked, and Android and iOS
  viewers. Glass, water and see-through avatar parts are covered with
  everything else. PC only. The package's README has the client test.
- **Dash.** Jump while moving and an invisible wall behind the wearer
  sweeps them forward for 0.4 s at a speed set by a dial (6 to 24 m/s;
  running is 4), or keep a menu button held to keep going. It rests on
  the same collider behaviour as flight, which VRChat has called a bug it
  means to fix one day; when it does, the dash will simply stop doing
  anything. Only the wearer's own copy is ever solid. PC only, with no
  synced bits. `modules/locomotion`'s README has the client test.

What stands in the world (the pause, the zones, both ends of the portal)
rides one anchor bus of `net.wirenook.world-sync`, so six things sync
what one position costs, and a late arrival has them all within one round
of it. The bus also carries a value for each thing, which is where the
four sizes travel: eight synced bits between them, where a synced float
each was thirty-two. A thing is aimed with one hand and set down with a
red button that only the wearer sees, turned by the aiming hand,
measured, read out ahead of the bus's round and only then switched on,
about two seconds after the click: nobody is shown it where it used to
stand, and it arrives facing the same way for everyone. The kit's meshes
are made in code and stand apart from the wearer's figure, so a
tragedian who has gone unseen keeps their zones, and players still see
the table's notices.

**At a desk it is the same avatar** (since 2026-12-11; `tragedian-desktop`
was a variant of its own until then). The kit reads VRChat's `VRMode`,
which every copy of an avatar is told about its wearer. At a desk the
ray leaves from between the eyes and runs the way the wearer looks, for
them and for whoever watches the laser; there is no button and no hand
is read; the thing being aimed faces the wearer; and the last entries of
each page a thing is aimed from are "Set down", which places it, and for
the portal "Turn it", which turns it (a zone is round and has none). In
VR nothing is different or has moved, and those two entries work there
too: a second way to press, and a turn on top of the wrist's. It costs
one constraint, no synced bit and no rank.

It ranks **Medium on PC, Android and iOS**, and has to stay clear of Very
Poor: a game master hidden by someone's performance filter spoils the
scene.

| | PC | Android, iOS |
| --- | --- | --- |
| Triangles | 14,308 | 7,440 |
| Skinned meshes | 3 (Medium) | 2 (Medium) |
| Material slots | 12 (Medium) | 2 (Medium) |
| Contacts | 23 (Medium) | 3 |
| Raycasts | 3 | 3 (Medium) |
| Bones | 79 | 66 |
| Synced bits | 149 | 149 |

The triangles, skinned meshes, raycasts and bones are as measured on
2026-11-26; the slots, contacts and bits on 2026-11-28, with the blocker
(two slots on PC) and the tragedian's presence (a contact more). On PC
three things each hold it at Medium, so none is worth giving up
alone: the skinned meshes for the shapes that need the kit's own
shaders, the material slots, and the key's contacts. On mobile it is two
skinned meshes in two materials, which is all Android and iOS allow
before Very Poor: nothing more that is a mesh of its own can be added
there, which is why the carry seat is left out of those builds. The 149
synced bits are the kit's 125 (the bus is 65 of them), `meta`'s 10,
presence's 12, flight's 1 and the seat's 1, and Dash adds none; 107 are
left for a kit made for one module, which is the same kit built with
more tools in its list (the package's README has how, and
[the next section](#one-modules-game-master) is one).

Not done: the megaphone, set aside for now; and the seat is the one cloud
of `avatar-stations`, not several.

### One module's game master

`tragedian-crypt` is `tragedian` made over for one adventure, a module called
The Sunken Crypt that exists only to be an example. Its kit is the plain
kit with one more tool in the list (`CryptTool`, in
`Packages/net.wirenook.meta-avatar/Editor/Crypt`), built with nothing but
the kit's public parts, the skill checks of `net.wirenook.contacts` and
VRChat's standard contact tags. The prefab names the plain kit as what it
replaces, so the variant can extend `tragedian`. It serves a desk as
`tragedian` does: each piece's page ends with "Set down", and with "Turn
it" for the four pieces that have a front. Under "Tragedian ▸
Crypt":

- **Zones that are hot, cold or windy.** A ring of dashes in the
  element's colour, with embers rising, flakes falling or streaks of air
  going round inside it, a faint tint over everything in it, and a
  contact sender with the trait (`Hot`, `Cold`, `Wind`) filling it. An
  avatar with the contact reactions of `net.wirenook.contacts` says HOT!
  in one; anything of anybody's that listens for those tags does what it
  does. 0.75 to 3 m: VRChat allows a contact three metres of radius, and
  a zone that looked bigger than it acts would be a lie.
- **A danger zone** that shows where it will strike before it does: a
  dark disc spreads from the middle for two seconds, and when it fills
  the ring the ground jabs up and the zone carries `Damage` and
  `DamageBlunt` for a third of a second. Once, or over and over. Nothing
  in it glows, flashes or is red.
- **A barricade** of five planks. Ten seconds of hands on it take it
  apart from the top, a plank at a time, and it keeps what has been done
  when it is let go; fire does the same and it burns meanwhile. It stays
  down for everyone once it is down.
- **A chest with a padlock, and its key**, set down separately wherever
  it is to be found. A hand on the key takes it, for the whole party.
  Until then the padlock rattles under a hand; after, it gives and the
  lid goes back.
- **A pendulum**: a blade on a long arm, hung from a pivot wherever the
  game master sets it (it has no frame of its own), carrying `Damage`
  and `DamageSharp` through its swing. Everyone sees it swing in step.
- **A rift**: a tear in the air, the way paper tears. A tall ragged gash
  hangs there with the torn edge of the world curled back round it in
  flaps, white on the side that was hidden, and scraps of the sheet
  drifting about it. It is not a flat cut-out: the gash is a crumpled
  body with two faces and an edge, so it has a shape from the side, and
  it is a window from behind as well. Through it are a violet sky with
  an eye in it, a broken skyline, and rocks adrift that slide against
  the sky as the viewer moves. Hands on it draw its sides together to a
  seam, and the seam shut, over eight seconds; left half shut it creeps
  open again; shut, it stays shut. It hums until then.

Four things are worth taking from it.

**The course is laid out behind the scenes.** Every piece is marked as
rehearsed: set down, it is seen only by the game master and the people
backstage, as a spectre in the game master's signature colour, and none
of its contacts is on. "Course is live" is one synced bit that shows the
whole of it to everyone at once, solid, and switches its contacts on.
"Clear all" takes it back.

**Values ride the bus.** The stage's anchor bus now carries one byte for
each thing beside its place, sent in the thing's turn and ahead of it
when the wearer has just changed it. Fifteen things use eight synced
bits for that, where a synced float each would be 120: the sizes of the
zones, and the headings of the four pieces that have a front. (The bus
syncs no heading, so the barricade, the chest, the pendulum and the rift
each have a "Turn" dial, which is their value.) The price is a second or two of
delay and no smooth following; `net.wirenook.world-sync`'s README has the
whole account. It took 24 bits off `tragedian` as well.

**The pieces that react are skill checks.** The barricade, the key, the
padlock and the rift are each a `CheckSpec` from `net.wirenook.contacts`
built into the animator: what must touch it, how fast it goes, whether
it stays done. The padlock's check needs a hand and the key's check
complete, one check reading another. Each spends one synced bit, on
whether it is done as the wearer's client sees it, which is what makes
"the barricade is down" true for someone who was not near enough to be
shown the hands on it.

**The pendulum keeps one time for everyone, for one synced bit.** The
wearer's client is the clock: while the pendulum is set out, a layer
that only runs there turns the bit over every 1.3 seconds, and the bit
says which end of the swing the blade is going to. Every client, the
wearer's too, swings the blade across when the bit turns over and holds
it at the end until it turns again. The crossing takes 0.14 s less than
the time between two turns, so the blade waits a moment where a pendulum
is still anyway, and an update that comes late eats into the wait and is
not carried into the next swing. Someone who arrives part way through is
shown the blade at the end it is going to and is in step from the next
turn. What is left is the time an update takes to cross the network: a
viewer's blade is that far behind the wearer's, and each is cut by the
blade they see. (A synced parameter cannot be animated, so no curve can
be shared; the edges of one bit can.)

**The rift is stencil work**, in one small shader
(`Shaders/WirenookRift.shader`) used by three materials in queue order:
the tear's body marks its pixels and writes its depth, the far side is
drawn only on marked pixels and only behind the body's surface, and the
body is drawn again, from the same points, to take the mark off and to
light the torn edge in two stepped bands. The far sky is shaded by the
direction it is seen in, which is what makes it look far away; that
direction is taken in the tear's own frame (the build animates the
tear's heading into the material), so the eye stays behind the same
face however the tear is turned. The torn flaps and the scraps are
solid shapes in the crypt's ordinary mesh.

**The pieces wear the figure's pixels.** They are flat-coloured shapes
that take each colour from one point of the wirenook palette, so their
own UV set has no room for a drawing. `CryptDetail` lays the detail over
instead, with the two extra layers lilToon has: a 64 by 64 tile of wood
grain and one of grit, see-through but for pixels a little darker or
lighter than what is under them, repeated over every face at the meta
figure's 128 pixels to the metre and masked to the swatches each suits.
Where a point falls on the tiles is the mesh's fourth UV set, worked out
after the mesh is built: every face flat, its longest edge along the
grain (so grain runs along a plank and up a post), measured from its own
corner so that nothing goes below zero, which the toon shader's signs
need of that set. It costs four small textures and no slot, mesh or
triangle. The chest also carries two of the figure's runes, and nails,
studs and stepped tops are a few more boxes.

It ranks **Poor on PC**, the only platform it is built for, and is
priced like the demonstration it is:

| | `tragedian` | `tragedian-crypt` |
| --- | --- | --- |
| Triangles | 14,308 | 20,010 |
| Skinned meshes | 3 | 5 (Medium) |
| Material slots | 10 | 17 (Poor) |
| Contacts | 23 | 32 (Poor) |
| Audio sources | 3 | 7 (Medium) |
| Synced bits | 149 | 165 |

The contacts and bits are as built on 2026-11-28; the rest as measured on
2026-11-27, before Block obnoxious effects added two material slots to
both. Thirty-two contacts and eight audio sources are as far as Poor
goes, so the crypt has no contact to spare (the presence of 2026-11-28
took the last two) and room for one more sound, and not for another
piece with a contact or a sound of its own. Leaving the skeleton key out of
the tool list (twenty contacts) and giving the three tints one material
would bring it back to Medium; the key stayed because a game master
wants it here, to light the barricade or try a zone.

An avatar cannot stop anyone walking and cannot hurt anyone: the
barricade bars the way, and the blade and the danger zone do harm, by
whatever the people at the table have agreed those contact tags mean.

`CryptPreview.Render` (through `scripts/unity-bridge.py invoke
Wirenook.Validation.Editor.CryptPreview.Render`) writes pictures of every
piece to `dist/validation/crypt/`; `Tools > Wirenook > Meta > Verify
Crypt` plays the kit as a wearer, someone backstage and a stranger; and
`Tools > Wirenook > Meta > Rebuild Crypt` generates it (it is not part of
`scripts/cass.sh rebuild`, as no package's features are).

`GameMasterPreview.Render` (through `scripts/unity-bridge.py invoke
Wirenook.Validation.Editor.GameMasterPreview.Render`) writes pictures of
every tool to `dist/validation/dm/`, and `Tools > Wirenook > Adventure
Tools > Verify Game Master` plays the kit as a wearer and a viewer. The
package's README lists what only a client can answer, and how to ask.

### Wardrobes

The outfit above is the `western` wardrobe. The generator can dress the
same figure in others: `cyber`, in the Wirenook palette pushed
towards cyberpunk, and `casual`, which is Cor's clothes (below). The hair,
the ears and the tail are Cor's in every wardrobe; there is no wardrobe
for them any more. Blender exports each wardrobe as a model of its own
(`cass-cyber.fbx`, `cass-cyber-lite.fbx`) on the same skeleton, with the
same mesh names, blendshapes and UV tiles, and a variant that names a
`wardrobe` in `variants.json` has its meshes exchanged by name at build
time, the way the low-polygon model is exchanged for the full one. So a
wardrobe is not a toggle and costs nothing in the menu, the material or
the rank: it is a different avatar to upload, with every switch, physics
chain, expression and feature of the first. The Outfit menu's labels stay
"Sweater", "Hat" and so on, which in the cyber wardrobe are the jacket and
the headset.

A wardrobe can also be someone else's outfit. `fancy` (`cass-fancy`) is
[Romantic Oath by Zorra Arce](https://rytshop.booth.pm/), bought, made for
another avatar, and not in this repository: `blender/scripts/kitbash/fancy.py`
reads it out of the Unity project of whoever holds it (by GUID), changes
its proportions to this figure's, and puts each of its pieces where a
western garment was, under that garment's name. What is built
(`blender/cass-fancy.blend`, `BlenderExports/cass-fancy.fbx`, and the
materials in `Assets/Local/cass-fancy/`, which are the outfit's own moved
to this repository's shader) is ignored by git, and `scripts/cass.sh build`
and `export` make it only where the outfit is. Four things about it
differ from the other wardrobes:

- There is no body under it. The skin keeps its neck and hands, and the
  outfit does not come off: the Vest switch is the tailcoat and the Skirt
  switch the cape, and Hat and Boots do nothing.
- The tail is shown with the cape off. A tail has no way out from under a
  cape but through it, so it is on the tile that is shown when the skirt's
  is not.
- Android and iOS are given a thinned copy of it without the coat
  (`KEEP` in the module), and one picture that holds the figure's sheet
  and the outfit's three (`CassFancy.ShareOneSheet`), made beside its
  materials: with three of their own it would be Very Poor there.
- The cape and the coat's tails hang from the skirt's chains, as that is
  the physics this skeleton has there.

The fit is a change of proportions and not a simulation, and its layers
were weighted apart by their author, who hides the shirt's sleeves with a
shape key while the coat is on. Here the inner sleeve takes the outer
one's weights, and the layers are kept apart with the arms let down and
turned as well as in the pose they are modelled in (see the module's
docstring). It has only been looked at in editor pictures.

`casual` (`cass`, and what does not say otherwise) is Cor's: a high-necked knitted sweater, denim
shorts, socks and heeled lace-up boots, which Cor fitted and weighted to
this body in `blender/cass-rigged-clothes.blend`, the file the hair, the
ears and the tail come from. The sweater, the shorts and the socks are
Cor's own, and the boots are from ShimaeWorkShop's CoatSet, which is CC0
(see [CREDITS.md](CREDITS.md)). `blender/scripts/kitbash/casual.py` puts
them on the built model in place of the western garments, under those
garments' names, the way `fancy.py` puts a bought outfit on; unlike
`fancy` it is in the repository, is built at both levels (the
low-polygon one keeps a fifth to a third of each garment's triangles),
and `scripts/cass.sh build` and `export` make it with the others. What
differs about it:

- An open dark brown vest to the hips, with a brass pin on the chest, and
  a deep red bandana are worn over the sweater, and are the one thing the
  Outfit menu takes off. The hem of the vest goes with the thighs
  (`blender/scripts/kitbash/carried.py`).
- Nothing can be worn in place of the shorts or the boots, so they are
  always shown, and the Skirt, Hat and Boots switches change nothing. There is no hat for
  the ears to make way for (`plainWardrobes`).
- The clothes are drawn as Cor painted them and not with the palette: the
  shorts from the picture Cor baked, stitching and pockets included, and
  the sweater, the socks and the boots from pictures baked here from Cor's
  Blender materials. The sweater's folds are shaded in its paint, darker
  at the back. All of it shares a sheet with the hair (`cass-hair-casual`;
  see [Textures](#textures)), so this wardrobe has no more materials than
  any other.
- The cuffs of the sweater are rings on bones of their own (`Cuff.L`,
  `Cuff.R`), which an aim constraint leans three quarters of the way with a
  bent hand and never turns with a turned one. Held to the forearm alone,
  as they were, a wide cuff stands still while the hand bends and the palm
  comes out through it. `blender/scripts/cuffs.py` counts what of the hand
  crosses them over 28 poses of the wrist.
- The boots have a block heel and a platform, and the figure stands 81 mm
  taller in them. The whole model, skeleton included, is stood up by that
  much. Exchanging the meshes alone would leave the avatar's soles under
  the floor, so a build that wears this wardrobe also takes that model's
  hips height, its Avatar description (where VRChat and the animator have
  the height of the hips and the feet from) and a viewpoint raised as far
  (`CassBuildPlugin.Stand`).
- Its thighs are 35 mm longer than the western wardrobe's (`heeledThigh` in
  `Spec/proportions.json`), 116 mm taller in all. VRChat sizes an avatar to
  its wearer by the height of the eyes. Heels raise the eyes and leave the
  legs as they were, so scaled to the wearer the legs came out short: hip
  to ankle was 0.517 of the height of the eyes, where a person's is about
  0.524. A leg too short for its wearer is pulled straight while theirs is
  still bent, and close to straight a small difference in reach is a large
  one in the knee, so a real bend of the knee hardly showed. It is 0.527
  now. That is worked out from averages and not from any one wearer, and
  nobody has tried it in a client yet: for a person's own fit, set
  `heeledThigh` so that the two shares agree.

It is on VRChat. Nobody has yet said how it looks in a client.

`prairie` (`cass-prairie`) is a western outfit after a drawing of Cor's:
Cor's sweater tucked into a tiered gingham skirt to mid-calf, the same
heeled boots, a hat, and the casual wardrobe's vest, pin and bandana. The
skirt is carried by the legs with constraints, so it goes with them on
Android and iOS too, where the western skirt has no physics to do it; on PC
its hem swings a little besides
(`blender/scripts/kitbash/carried.py`). Tried on some thousand poses of
the legs in Blender, a leg comes through in a few extreme ones: a deep
curtsy, an ankle laid on the other knee. The hat is on to begin with
(`wardrobeRests` in `Spec/uv-tiles.json`), and the Hat and Vest switches
are the ones its menu offers. It has not been looked at in a client.

`rodeo` (`cass-rodeo`) is a stage costume in the way of the western tailors,
embroidered with a night sky: a midnight bolero with pointed yokes and
fringe, a ruffled blouse, a bolo tie whose clasp is a ringed planet, a
champion's buckle, a full skirt with an embroidered border over petticoats,
inlaid boots with spurs, and a hat far too small to keep the sun off. It was
designed for a web page, on the branch `claude/inspiring-franklin-6g2v23`,
together with new faces that were turned down; here it is worn with the
face, hair, ears and tail every variant has. `blender/scripts/kitbash/rodeo.py`
cuts it from the body at both levels, and `art/rodeo/draw.py` draws its
embroidery. The skirt goes with the legs by the prairie skirt's constraints,
on every platform, and does not swing. The hat is on to begin with and
presses nothing down: the ears hold their bare-headed poses beside it, but
for the two that fold them over, where the left one is kept behind the brim
(`inWardrobe` in `Spec/gestures.json`). Its Outfit menu offers the Hat and
the shuffle. It has not been looked at in a client.

The cyber wardrobe's cyan and magenta lines are the palette's two glowing
swatches, and they do glow: the build bakes an emission mask for the atlas
(`cass-atlas-emission.png`, the palette's own mask in the atlas's layout)
and the material uses it. Nothing in the western wardrobe is on a glowing
swatch. Mobile shaders have no emission, so there the lines are only
bright.

**The walk** comes from `net.wirenook.locomotion`, baked on this avatar's
own skeleton: `scripts/cass.sh gaits` measures the legs, hips and feet of
`cass.fbx` and writes the clips, the two controllers and the prefab that
installs them to `Generated/Locomotion/`, which every variant of `cass`
carries. Run it again when the model's legs or feet change. Standing,
walking and running, crouching, jumping, falling and landing are all the
package's own; only lying prone is still VRChat's.

How it walks is a style, kept in `Generated/Locomotion/Gait Profile.asset`.
The package names six (Weighty, Light, Sway, Bouncy, Swagger, Dainty), and
`cass-gaits` is for telling them apart on the avatar itself:

```bash
scripts/cass.sh gaits styles          # bake all six for the sampler (minutes; about 90 MB, not committed)
scripts/cass.sh gaits menu            # lay the sampler's menu out again without baking (a label or an icon changed)
scripts/cass.sh upload cass-gaits     # then try them in game: Walk style in the menu
scripts/cass.sh gaits Sway            # make the one you chose the avatar's own, and bake it
scripts/cass.sh verify cass           # the variants pick the new bake up as they are
```

After that the profile can be tuned by hand and baked again with
`scripts/cass.sh gaits`; the package's README says what each number does.

**cass walks Dainty.** The owner tried the six in `cass-gaits` and chose
it on 2026-11-28 (finding the differences subtle), and every variant of
`cass` takes that bake; `cass-gaits` keeps its menu.

`scripts/cass.sh upload <slug>` builds the variant and sends it with:

- the **name**, which is the variant's slug;
- a **description** that is the licence and the credits and nothing else
  (since 2026-12-11): `AGPLv3.`, the address of this repository, and the
  body base, the face, and Cor's hair, ears and tail, each
  by name and author (`credits` in
  `Spec/variants.json`). It is made of those (`UploadPolicy.Description`)
  and there is nowhere to write a sentence about the avatar: what an
  avatar is and does is said by its slug, its tags and its picture;
- the tags **`ai`** and **`agplv3`**, then the variant's own `tags` from
  the spec, which say what no feature does (`robot`, `tragedian`, `sunken
  crypt`), then a tag for each feature the variant actually contains,
  highest priority first, within VRChat's limit of ten (VRChat lower-cases
  tags and stores them as `author_tag_*`; they are free text);
- visibility **public**;
- a **thumbnail** with no text: a cut-out render of the built avatar's
  head and shoulders, and one icon per kind of feature in columns down the
  left and right edges, clear of the middle third where the avatar is
  (`tools/thumbnail/`; one column a side up to twelve icons, two a side
  past that). The icon that says most is top left, and the order is the
  same on every avatar. It repeats nothing VRChat already shows beside it,
  and leaves out what nearly every avatar here has: a walk of its own (the
  footsteps, since 2026-12-11), the ways of being away, the invisible
  switch, the outfit menu and the colour dial. The contact tester and
  the shield share one icon (since 2026-11-28).

**Each variant poses for its picture** (since 2026-12-07), so that a row
of them in the avatar list can be told apart at a glance and none stands
at attention with a blank face. `Spec/thumbnails.json` names the looks
and says which variant wears which:

| Variant | Look |
| --- | --- |
| `cass` | a wink, one ear cocked, a peace sign beside the cheek |
| `cass-lite` | dozing, ears relaxed |
| `cass-adv` | excited, ears spread, both fists up |
| `cass-flashlight` | tongue out, the flashlight held up beside the face |
| `cass-lantern` | happy, the lantern held up beside the face |
| `cass-contacts` | flummoxed, hands up, ears back |
| `cass-shuffle` | the hat on, tongue out |
| `cass-gaits` | happy, ears perked |
| `cass-cyber` | smug, one ear cocked |
| `cass-quickhack` | smug, pointing |
| `cass-fancy` | smug, one ear cocked |
| `wirenook-bot` | a wink and a wave |
| `wirenook-bot-priv` | smug |
| `wirenook-contacts` | flummoxed, hands at its head |
| `wirenook-manifolds` | stars for eyes |
| `tragedian` | the comedy mask and a raised hand |
| `tragedian-crypt` | the fury mask |
| `audience` | the adoring mask |

A look is made only of what the built avatar can do in a client
(`CassLook`): states of its own FX layers by name (a gesture's expression,
the ear pose that goes with it, a mask, an outfit the shuffle deals),
props taken out by their toggle, a hand shape from the SDK's sample
clips, and humanoid muscles for the head and arms. Something a parent
constraint holds wholly in one place (the lantern that goes with the hand
until it is set down) is put there for the picture, since constraints only
solve in a client. `LookPreview.Render <slug> "<look>,<look>"` in the
validation harness draws looks side by side into `dist/thumbnail/looks/`
without composing or sending anything. A look whose `height` is under 1
comes in closer than tall ears allow; the ears then run off the top of
the picture.

**The picture is of the PC build** wherever a variant has one. Until
2026-12-07 every platform's upload sent a picture of its own build, so the
platform uploaded last decided what everyone saw, and that was a mobile
one: the low-polygon model. An upload for Android or iOS now leaves the picture
alone. `scripts/cass.sh picture <slugs>` sends the picture and nothing
else (the editor on PC, signed in), which is how a new look goes out
without an upload.

It refuses to upload if the description does not mention
`github.com/CassidyPrather/cass-avatar`, name the licence and give every
credit, if it says anything besides those (a sentence about what the
avatar is or does), if a required tag is missing, or if
the avatar would not be public. A hook applies the same check to uploads
made by hand from the SDK panel. These are guardrails against forgetting,
not locks: the policy is `Runtime/Core/UploadGuard.cs`, and removing the
upload profile from an avatar switches the check off. A variant that
carries someone else's asset is held to the opposite on one point: it must
be private (next section).

### Assets that are not in the repository

A variant can carry a prefab that this repository does not contain: a
bought asset whose terms forbid passing it on. `Spec/variants.json` lists
such a thing under `local`, by the GUID its author shipped it with, and
with the name, author and address it is credited by. That GUID is all the
repository holds of it. Whoever holds a licence imports the author's own
package into their checkout, where it lands in a folder that `.gitignore`
names, and the generator finds the prefab by GUID and stands it in the
variant.

- Where the asset is absent, every command skips the variant and says
  why: `rebuild` leaves its prefab exactly as committed, `verify` reports
  "not checked" and passes, and `upload` refuses.
- The description credits it ("Carries, not from that source or under its
  licence: name by author (address)") after the usual link to this source
  and the model's credits, and does not name the licence, which the policy
  refuses there.
- It uploads **private** and without the `agplv3` tag, and the policy
  refuses to send it public: such terms as a rule forbid an upload others
  can clone, and the avatar as a whole is no longer under this
  repository's licence.

```bash
scripts/unity-bridge.py invoke Wirenook.Validation.Editor.LocalAssets.Import <path to the author's .unitypackage>
scripts/unity-bridge.py invoke Wirenook.Validation.Editor.LocalAssets.List     # what is needed, and whether it is here
scripts/cass.sh rebuild && scripts/cass.sh verify cass-quickhack
```

An asset can also be wanted for its geometry alone. The spec then says
which object of the variant to put it `into` (a slot one of the variant's
features has) and which of this repository's `materials` to draw it in,
one for each of its material slots; the feature does everything else.

`wirenook-bot-priv` carries the model of
[Portable Onsen by Dinny's Emporium](https://jinxxy.com/DinnysEmporium/DinnyOnsen),
whose readme forbids reselling or distributing it. Only its geometry is
used: it goes into the slot of `Wirenook Onsen` (`BotOnsen`, net.wirenook.bot),
which sets it down in the world with world-sync's aimed carry and synced
anchor, folds its canopy and its rock base away with the model's two shape
keys, draws it in two materials of Unity's lit particle shader (which
colours it by its vertex colours, as it is painted), puts faint steam over
the water, and lays four capsules across the pool that send the standard
`Water` contact tag once it is down. The author's prefab, animator, menu,
world-sync setup and Poiyomi materials are not used. Its package imports
to `Assets/1 Dinny's Emporium/`.

An asset can be what a variant's wardrobe is made from instead of
something it carries about (`"source": true`). It is then not stood in the
variant at all; listing it is what makes the variant skipped where it is
absent, credit it, and upload private. `cass-fancy` lists
[Romantic Oath by Zorra Arce](https://rytshop.booth.pm/) this way (see
[Wardrobes](#wardrobes)); its package imports to `Assets/Zorra Arce/`. The
shop's listing could not be found when this was written, so the credit
gives the shop's address.

`cass-quickhack` carries [Quick Hack by DiNe Shop](https://dineshop.booth.pm/items/9153292).
Its terms license it to the purchaser alone, allow use on that person's own
avatars, and forbid redistribution, public or cloneable uploads, and use as
training data for machine learning; read them before adding it anywhere.
The prop draws effects over the view of whoever it is aimed at, for those
who have the avatar's shaders shown.

A bought prop can be left out of Android and iOS builds with
`"pcOnly": true` on its `local` entry, as a feature can; `cass-quickhack`
does that.

VRChat asks whoever uploads to confirm they hold the rights to the
content. That dialog is left to you. It can come up as a window of its
own ("Copyright ownership agreement") that blocks the whole editor, and
`upload` waits behind it without saying so; if an upload seems stuck,
look at Unity. A run nobody is watching sets `CASS_UNATTENDED=1`: `upload`
then asks first whether Unity would stop for a variant
(`CassUpload.Asks`) and passes it over, saying so, instead of waiting.

Each variant uploads to its own avatar id, kept on its prefab once the
first upload has reserved one. A variant that extends another would
inherit its parent's id like any other property and replace the parent's
avatar on upload, so the rebuild clears inherited ids, `verify` reports
any two variants that share one, and `upload` refuses.

Four things about VRChat's side that the scripts allow for:

- **A first upload comes out private.** The SDK reserves an id, then
  uploads with the record VRChat returned for the reservation rather than
  the one it was given. `upload` reads the record back afterwards and sends
  it again if it does not pass the policy; `publish` does only that step.
- **Descriptions are stored with lookalike punctuation**
  (`github․com⁄CassidyPrather⁄…`), so the link is there to read but not to
  click, and the policy check folds those characters back before it looks
  for the link.
- **The SDK signs itself out on every script reload** and back in only
  once its control panel is drawn. The commands open the panel and wait.
- **An unchanged thumbnail stops an update.** VRChat refuses a file
  identical to the one it holds, and the SDK sends the picture before the
  bundle, so the avatar itself never goes out. `upload` compares the
  picture it would send against VRChat's and leaves it out when they match.

`scripts/cass.sh bundle` opens the file the SDK built last and reports
which vertex data each mesh kept, which shaders it carries, and a picture
(`dist/validation/bundle.png`). Unity strips vertex channels it believes
no shader reads when it packs a bundle, and the outfit toggles live in the
second UV channel, so this is worth a look after anything changes in the
materials. The picture is taken without the avatar's animator running, so
it shows the avatar as it rests, which is also what someone whose safety
settings block its animations sees. The build logs a shader error from lilToon
(`unrecognized identifier 'CBUFFER_START'`); it comes from a pass that
never draws, and the uploaded bundle renders correctly.

## Platforms

A variant is built for PC, Android and iOS from the same prefab; the
differences are made at build time, on the copy. `Spec/variants.json`
gives each variant a mobile rank target beside its PC one, and can narrow
its `platforms`.

`verify`, `report` and `sheets` take a platform and build as that
platform's would without touching the editor's build target, so the mobile
result can be measured and looked at in seconds. An upload is different:
the SDK builds for the editor's active target, so switch first with
`scripts/cass.sh platform android` (Unity reimports the project the first
time), upload, and switch back. All platforms of a variant upload to the
same avatar id.

A mobile build first takes its meshes from the lite model
(`CassBuildPlugin`). Then, in `net.wirenook.assets`' build plugin, it:

- **leaves out everything marked PC-only** (`WirenookPcOnly`), but keeps
  the expression parameters those things declare. VRChat syncs parameters
  by position in the list, so the list must be identical on every
  platform; `verify` compares it against the PC build's.
- **cuts hidden UV tiles out of the mesh.** No mobile shader can discard
  them, so what the PC build hides at rest (skin under clothing) is
  removed for good, through Avatar Optimizer.
- **swaps every material for a VRChat mobile shader:** Toon Lit, or the
  additive particle shader for glows. `verify` fails on any other shader.
- **removes what VRChat disables there:** audio sources, lights and
  colliders. They would do nothing and each ranks a mobile avatar Very
  Poor. A station keeps working without its collider, because VRChat gives
  a station that has none a trigger of its own.

What that costs on Android and iOS:

| Left out | Why |
| --- | --- |
| Garment toggles (the Outfit menu), and with them the shorts; expressions that swap UV tiles | They work by discarding UV tiles |
| The vest | It rests on, but with it the avatar is about 16,300 triangles and Medium ends at 15,000 (`"mobile": false` in `uv-tiles.json`) |
| The skirt's physics | Thirty bones against four colliders are several times the PhysBone limits. The skirt is worn, and its lifts still carry the front of it with the thighs (by four fifths there, with no collider to do the rest), but the cloth does not swing or drape |
| The outfit shuffle | The same |
| The party tricks, on `cass` and what builds on it | They would take `cass` from Medium to Very Poor there; `cass-adv` is Very Poor anyway and does without them too, being built on `cass` |
| The AFK window, and the glitch and eye screens of the crash while away | Drawn by the avatar's PC shader; the body still locks |
| Everything in `net.wirenook.contacts`, and the shape collector | More contacts than mobile allows, one skinned mesh more, and reactions that are the PC shader's |
| The prop of `cass-quickhack`, the spring, sparks and hand tools of `wirenook-bot-priv`, the manifolds, the crypt's own kit (`tragedian`'s stands in) | Shaders, particles, contacts or meshes past what mobile allows |
| The beacon, the censor, the picture on the seats' screen | Drawn by custom shaders |
| The nap's Zs | A third material slot is past Medium there; the nap itself is kept |
| Flight | It is a collider to stand on, and avatar colliders are disabled |
| Screen notices | Drawn by a custom shader |
| The light in `cass-flashlight` and `cass-lantern` | Avatar lights are disabled; the tool is still there and can still be placed, unlit |
| All sound | Audio sources are disabled |

| Variant | Mobile rank | Triangles | Skinned + static meshes | Material slots |
| --- | --- | --- | --- | --- |
| `cass-shuffle` | Medium | 13,428 | 2 + 0 | 2 |
| `cass-cyber`, `cass-quickhack` | Medium | 13,374 | 2 + 0 | 2 |
| `cass`, `cass-lite`, `cass-gaits`, `cass-contacts` | Medium | 14,955 | 2 + 0 | 2 |
| `cass-prairie` | Medium | 14,929 | 2 + 0 | 2 |
| `cass-rodeo` | Medium | 14,976 | 2 + 0 | 2 |
| `cass-fancy` | Medium | 14,774 | 2 + 0 | 2 |
| `cass-adv` | Very Poor | 19,891 | 2 + 6 | 10 |
| `cass-flashlight` | Very Poor | 18,319 | 2 + 4 | 8 |
| `cass-lantern` | Very Poor | 18,465 | 2 + 5 | 9 |
| `wirenook-bot`, `wirenook-bot-priv`, `wirenook-contacts`, `wirenook-manifolds` | Medium | 2,325 | 2 + 0 | 2 |
| `tragedian`, `tragedian-crypt` | Medium | 8,354 | 2 + 0 | 2 |

`cass` is 45 triangles short of Medium's limit of 15,000, so anything added to
what the lite level shows at rest has to be paid for there; that is what
keeps the vest off mobile. What rests hidden (the shorts, the hat) or
is marked as too much for mobile (the vest) is cut out of the mobile build
and costs it nothing. The face is 3,800 of them, because
it is the same mesh at both levels; the stitched details are left out of
the lite level altogether, as are the folded edges of the waistband,
hems and collar.

The adventure variants keep the carry seat and the catch-up portal
on mobile, which is what they are worn for, and pay for it in rank: the
props that are left in the world are separate meshes with their own
material slots, and mobile allows two of each before Very Poor. Mobile
users see a Very Poor avatar only when they choose to show it. The mobile
build of `cass-flashlight` or `cass-lantern` is the same avatar with the
tool dark.

VRChat also has hard limits on mobile (8 PhysBone components, 16
contacts, 150 constraints, among others) past which it strips every such
component whatever the viewer chose. `verify` checks those; the fullest
variant uses 12 of the 16 contacts.

## Checking the work

`scripts/cass.sh verify <slug>` runs the real build on a copy and checks
what came out: the performance rank against the variant's target, that
`Body` and the gesture layers are still where MMD worlds expect them, that
the optimiser kept every viseme, tracking and MMD shape, the synced
parameter and station budgets, that no material has a brightness floor,
and that everything the FX layers scale or switch rests the way they start
it (a prop that relies on the animator to hide it shows permanently for
anyone who has the avatar's animations blocked). It checks that the
"AFK" switch is there once and the "Invisible" one once (none on a
variant with presence), that the invisible
switch reaches every renderer the optimiser left, and, on a variant with
presence, that the head's mover found the humanoid head bone, that
nothing hangs under that bone, and that no animation swaps in a material
a mobile build may not use.
It checks the menu's pictures too: every control has an icon, and no icon
stands on two different labels in one avatar's menu ("Aim" may look the
same in every folder; "Aim" and "Set down" may not look alike). A folder
that came with no icons at all is taken for a bought asset's own menu and
only noted. The rule and the icons' vocabulary are in `net.wirenook.assets`,
`Icons/README.md`.
The rank is taken twice, of the build as it rests and of a copy with its
constraints settled (`CassBuild.Settle`), and is the worse of the two:
VRChat ranks an upload with its constraints at work, and the SDK's count
in the editor does not run them. Six variants that set things down with
the placer verified Medium or Poor from 2026-12-06 and were Very Poor on
VRChat, because a constraint grew their bounds to hold the world.
`unity-bridge.py invoke Wirenook.Validation.Editor.RankProbe.Live <slug>`
reads the rank VRChat itself holds for an upload, platform by platform.
With the SDK control panel open it also runs the SDK's own upload
validation on the result. Anything that fails stops an upload after the
build, so it is cheaper to hear about it here (it is how sound effects
that did not load in the background were found).

`StuckCheck` is the check that physics comes back. A PhysBone whose bone
comes out with no length for a single frame is passed over by VRChat from
then on, and the ears and the hair lose their middle until the avatar is
reset. Every build of cass's figure therefore carries a few unseen bones
that lock up when the hair does, and a "Mend" layer that switches the
PhysBones off and on when they have (`CassMend`; nothing is synced, and
each viewer's client mends its own view). It costs a PC build two PhysBone
components (one for what others see, one for the wearer's own view) and a
mobile one one, which leaves a mobile build of `cass`
exactly at Medium's limits of 6 components and 32 bones: a new chain there
has to take another's place. The cyber wardrobe's skirt already fills
Good's eight components on PC, so there the ears share one and the
wearer's own view is not watched. The ears and the tail can lock up when
the watched bones do not, so they are also started afresh every 30 s,
unless somebody holds one or has posed it. `verify` fails a PhysBone the
layer does not reach. To see it work, in play mode (a few minutes):

```bash
python3 scripts/unity-bridge.py invoke Wirenook.Validation.Editor.StuckCheck.Start cass others
python3 scripts/unity-bridge.py invoke Wirenook.Validation.Editor.StuckCheck.Report
```

`own` in place of `others` is the wearer's view, and `off` shows what
stays broken without the mending.

`scripts/cass.sh sway [DIR]` is the check for what swings and what the
ear poses do, and it runs in Blender on `blender/cass.blend`, not on a
build. PhysBones cannot be run outside VRChat, but the worst they can do
is known beforehand: a chain that lags behind a wearer running flat out,
or is thrown by a turn of the head, comes to rest against its angle
limit. `blender/scripts/sway.py` holds every bone of the hair, the ears
and the tail at the limit `Spec/physics.json` gives it, blown towards the
back, the front, the left and the right in turn (running forwards,
backwards and to each side). For each it renders the figure from the
front, the side and the back, and counts the vertices of those chains
that are then inside the head, the body or a garment by more than 4 mm,
and how deep the deepest is. The count at rest is printed first; what
matters is how much worse a direction is than rest. It applies no
colliders, so where a chain has one the game stops it sooner than the
picture shows. `blender/scripts/gesture_poses.py` then renders every ear
and tail pose of `Spec/gestures.json`, bare-headed and with the hat on
(the ears moved and the shapes held as they are while it is worn). The
pictures go to `dist/validation/sway/` unless a directory is given. Run
it whenever `physics.json`, the poses, a chain's bones or a collider
change, and look at the pictures before the change is tried in game.

`scripts/cass.sh sheets <slug>` photographs the built avatar in
`Assets/Scenes/Validation.unity` and writes eight labelled contact sheets to
`dist/validation/<slug>/`:

1. **Cameras**: sixteen fixed views, from full body to nose-to-nose (for
   near-plane clipping), including from above and below.
2. **Lighting**: seven conditions, including no light at all (the avatar
   should go black), far too bright (it should not blow out) and saturated
   coloured lights.
3. **Animations**: VRChat's own walk, run, crouch, crawl, sit, fall, AFK
   and emotes.
4. **Range of motion**: each joint group pushed to both ends of its
   humanoid range, plus a squat, a high kick and a hug. This is where
   clothing and skin intersect.
5. **Expressions**: every gesture expression.
6. **Visemes**.
7. **Outfit**: each garment taken off in turn, then all of them, to check
   the skin underneath comes back whole.
8. **Features**: each optional feature switched on by itself.

Some things no sheet shows, because at rest they are nothing, and each has
a preview of its own (run with `scripts/unity-bridge.py invoke
Wirenook.Validation.Editor.<Name>.Render <slug>`, pictures in
`dist/validation/`):

- `FacePreview` (`Render <slug> <name> <faces> <conditions> <overrides>
  [shots]`): the built face at 900 px from in front, three-quarters and the
  side, under named lights of the validation scene, with expressions held
  (`"rest:|wink:wink_1|aa:excited;vrc.v_aa=100"`: FX clips by name, or
  `Shape=weight`), and material properties overridden for the pictures
  alone. Given shots (`"label:x,y,z:yaw,pitch:distance"`), it looks at
  anything else on the avatar instead. Pictures in
  `dist/validation/face/<slug> <name>/`.
- `AwayPreview`: the crash while away, with the shader's properties set by
  hand: the eye screens, the AFK window from every camera, the glitch at a
  simmer and at its worst.
- `SignPreview`: every sign the built avatar carries, unfolded one at a
  time, read back from the built mesh.
- `GripPreview`: each held prop in its hand with the finger pose the
  build gave it, from five sides.
- `SelectivePreview` (no slug): the selective-animation probe's lamps
  and reticle, its animator played with what one viewer's client, and
  then the wearer's, would hold.
- `PartsPreview`: a one-piece prop (`OnePieceProp`) with its parts at
  chosen sizes.
- `SignaturePreview`: the signature colour turned to six amounts,
  through the clip the build left; made for the platform builds are
  pretending to be, so a mobile build's stand-in can be compared.
- `PosePreview <slug> <clip path>`: the built avatar standing with one
  more clip laid over the stand, a hand pose from the SDK's samples say.

Two more run an animator instead of posing a clip, for what only shows
when layers work on each other or over time:

- `LayerProbe.Face <prefab> "GestureLeft=3;AFK=1"` runs a root prefab's FX
  controller with those parameters and says which of the face's shapes
  came out raised, with a picture.
- `BundleSize.Measure <slug>` packs a built variant into an asset bundle
  and says how large it is, without an upload: for comparing what a
  feature adds to the download. `ShuffleProbe` says what a model's meshes
  hold tile by tile, which bones two models share by name, and which
  layers a build's layer-control behaviours ended up pointing at.
- `FeaturePlay.Run <slug> "<script>"` plays a built variant's FX
  controller through a script of parameters set, seconds waited and
  pictures taken (the file's header has the grammar). It stands in for
  contacts by setting what a receiver would. Parameter drivers do nothing
  in the editor, so a script that depends on them starts with `drivers`,
  which has the harness do what they would.
- `CuffCheck.Run <slug>` bends and turns the hand of a built variant and
  has VRChat's own constraint solver lean its cuff, for whether the
  constraint does what `blender/scripts/cuffs.py` assumes of it.

`RigProbe.Human <model>` says what Unity made of a model's humanoid rig.

`UvProbe.Built <slug>` lists what each built mesh has in each UV set, and
`ShaderProbe.Check "<shader names>"` says whether a shader compiled.
`BuildProbe.Build <slug>` builds a variant's bundle as an upload would,
with every build-time step (lilToon's shader optimisation among them),
and uploads nothing; it needs the SDK's control panel open. Since
2026-12-20 every build reports `unrecognized identifier 'CBUFFER_START'`
for lilToon's wrapper shaders (`Wirenook/lilToon` and the like) in their
stereo variants: the pass it names compiles to no programs, the passes
that draw (`ltspass_*`) compile clean, and the shader before the light
dial gives the same.

The sheets show the avatar after the build, so what you review is what
would be uploaded. Open the scene to look around by hand; the cameras and
lighting conditions are ordinary objects in it.

## Build-time optimisation

Nothing is merged or baked in the project. The prefabs stay modular (nine
meshes, a feature prefab per gadget) and the build does the work on a
copy:

- **Avatar Optimizer** merges the meshes, merges identical material slots,
  drops blendshapes and bones nothing uses, and trims the animator.
- **`net.wirenook.assets`** adds two steps before it. Optimisers only merge
  renderers that are alike in every way they can see, so the build makes
  hand-held props agree with the body (same root bone, bounds, probe
  anchor, and the same animated material properties) and removes the
  editor-only marker components that would otherwise make an optimiser
  give up.
- Props that can be left in the world (the seat, the portal) are built as
  plain rigid meshes instead. Merged into the avatar they would be culled
  with it, and vanish whenever the avatar itself was out of view.
- Every toggle is something a merged mesh can still do: UV tile discard
  for the outfit, scaling a bone to nothing for props.
- **`net.wirenook.assets`** also closes each hand round what it holds
  (finger poses in the Gesture layer, made from the grips on the avatar),
  spreads a feature's whole-avatar material animation to every renderer,
  and keeps one audio source for all the features that can share one.

| Variant | Rank | Triangles | Skinned + static meshes | Material slots | Bones | Synced bits |
| --- | --- | --- | --- | --- | --- | --- |
| `cass-lite` | Good | 18,122 | 2 + 0 | 4 | 90 | 7 of 256 |
| `cass` | Good | 54,976 | 2 + 3 | 7 | 91 | 86 of 256 |
| `cass-adv` | Medium | 60,252 | 2 + 12 | 16 | 115 | 245 of 256 |
| `cass-flashlight` | Poor (one light) | 58,674 | 2 + 8 | 12 | 110 | 242 of 256 |
| `cass-lantern` | Poor (one light) | 58,820 | 2 + 9 | 13 | 110 | 242 of 256 |
| `cass-contacts` | Medium | 62,711 | 3 + 11 | 16 | 146 | 254 of 256 |
| `cass-gaits` | Good | 53,702 | 2 + 0 | 4 | 90 | 15 of 256 |
| `cass-cyber` | Good | 50,100 | 2 + 3 | 7 | 107 | 86 of 256 |
| `cass-prairie` | Medium | 63,432 | 2 + 4 | 8 | 99 | 94 of 256 |
| `cass-rodeo` | Good | 60,900 | 2 + 3 | 7 | 89 | 86 of 256 |
| `cass-quickhack` | Very Poor (the prop's 38 meshes and 56 material slots) | 53,020 | 3 + 41 | 63 | 109 | 98 of 256 |
| `cass-fancy` | Medium (ten material slots: the outfit's three beside the avatar's own) | 43,896 | 2 + 3 | 10 | 103 | 86 of 256 |

(As `verify` measured them on 2027-01-02.)

Three of these are close to an edge. `cass-adv` and `cass-contacts` are at
Medium's sixteen material slots exactly: one more thing left standing in
the world takes either to Poor. (Cor's hair has a material of its own,
which is a slot; it was paid for with the slot the outfit shuffle's
watcher used to take for a triangle of no size, so the counts are what
they were.) `cass-contacts` is 7,000 triangles under the 70,000 past
which an avatar is Very Poor since the short hair was retired
(2026-12-20; it was 174 under), and has two synced bits left of the 256
an avatar may sync, which splitting the launcher from the tester gave
back. `cass-adv` has eleven since the laser lost its angle dial, and the
two with a light fourteen.
Most of it is the 66 bits each synced position costs; things that are
never out at once could share one such position, which nothing does yet.
Good allows 128 PhysBone collision checks. The hair takes 18 and the ears
4 against the hat. The cyber wardrobe's chain skirt takes 80, since its
chains end where the skirt does (`notIn` in `skeleton.json`); all thirty
bones would take 120. The western wardrobe's skirt does take 120, which
is past Good, and only `cass-shuffle`, at Medium, wears it. The other
wardrobes have no chain skirt, and room. These are counted by hand from
the SDK's rule; `cass.sh verify` measures the build.

Thirty of the bones are the skirt's chains, except in the casual wardrobe, which has no skirt. Good allows 150.

The second skinned mesh is what stands between this and Excellent. It is
the head: Avatar Optimizer keeps meshes with blendshapes apart, because
every vertex added to such a mesh makes each expression cost more. That
is the better trade for real performance, so it is left alone. Only the
head (named `Body`, for MMD worlds) carries blendshapes; the body's skin
merges with the clothes.

On PC the skin under a garment is still in the mesh, discarded by the
shader, so that garments can be taken off. On mobile it is cut out.

No atlasing happens at build time: the model is built with its one atlas,
and the hair's sheet beside it.

## Status

**Twenty variants are uploaded**, each for every platform it is built
for, as this page describes them. Sixteen are public. `cass-quickhack`,
`cass-fancy` and `wirenook-bot-priv`, which carry bought assets, are
private (`wirenook-bot-priv` since 2026-12-04), and so is
`wirenook-manifolds` until it has been seen in a client. `meta` is a base the others are
built on and is not uploaded; its avatar was deleted by its owner on
2026-11-28.

**Every variant went up again in the small hours of 2026-12-07**, for PC,
Android and iOS, with the notes of the evening before answered and
**none of it seen in a client yet**: Akane's head and short hair on cass,
masks with painted eyes and mouths, the robot's boosters, flight on
every avatar, the stepladder under the lower foot or a sitter's hips,
things set down that are there for a late arrival, the gate's straight
lattice, an effect blocker no stencil escapes, the names without
"meta-", and `wirenook-manifolds`. What to look at first is in
`docs/POSTMORTEM.md` under that date; what each change could not have
checked without a client is in its own section here and in its module's
README. The owner was asleep and had certified the rights to the content
in writing beforehand, for that run.

**Their pictures were sent again later that day**, each variant posed
(see [Variants and uploads](#variants-and-uploads)): the pictures alone, with no build.

**The ears and the hat were remade on 2026-12-07 and are not uploaded.**
The ears root closer together and are wider, deeper and rounder, pink all
the way up the hollow, with a large modelled tuft of pale fur at its foot;
the hat is bigger, sits down over the hair and has no holes, and the ears
are held out of its way while it is worn (see "The ears and the hat" under
[Gestures and face tracking](#gestures-and-face-tracking)). The owner is looking at pictures of it first. Until the cass
variants go up again, VRChat has the old ears, and so do the pictures
there. The short hair has all its triangles again. The tables of
triangles and ranks below are as of the last upload, except the shuffle's.

**The hair, the ears and the tail are Cor's since 2026-12-11, and went up
that afternoon.** Cor modelled, rigged and painted them by hand (pull
requests #1 and #2), and every wardrobe wears them: the ears modelled in
code that the paragraph above describes are gone, and so is the long
hair, for good. Cor's hair is what the avatar rests in, with a parting
the generator makes, on six chains of three bones; Akane's short hair is
the other hairstyle, behind the one "Short Hair" switch. The ears are
wider at the foot than Cor drew them and still pinch to a neck under the
hat. The ear poses are about half what they were. The PhysBone numbers
are in `Spec/physics.json` and are checked in pictures before a client
sees them (`scripts/cass.sh sway`). `cass-casual`, Cor's clothes, is new
and has an avatar of its own. The two private trials, `cass-bunny-test`
and `cass-fancy-bunny-test`, are deprecated. The owner retired both from
VRChat that evening, with `tragedian-desktop` and `cass-shapes`; nothing
deprecated is left there (`scripts/cass.sh obsolete` lists what is).

Every variant went up on 2026-12-11 for every platform it is built for,
thirty-nine uploads, with descriptions that are the licence, this
repository's address and the credits and nothing else. The ranks VRChat
holds afterwards (`RankProbe.Live`) are the ones measured here:
`tragedian` Medium on all three platforms, `tragedian-crypt` Poor, and
`cass-contacts`, `wirenook-contacts` and `wirenook-manifolds` Medium,
where the placer's bounds had made them Very Poor. The one that did not
go up is `tragedian-probe`: VRChat cannot read the avatar its id names
(`scripts/cass.sh live tragedian-probe` failed as it does for an avatar
that is gone), so there was nothing to upload onto. The owner retired it
on 2026-12-12 instead of giving it a new avatar.

**Every variant went up again in the night of 2026-12-11 to 12**, with
an evening's notes from a client answered and **none of it seen in a
client yet**: the face without the toon shadow and outline it was never
meant to take, three expressions remade, the hair's crown on the scalp,
the shorts' hem, the fancy coat's fit over the hips, the sweater's cuffs,
the megaphone upright and the laser pointer tipped to where the hand
points, seats that let go and sit lower, and a base layer that flies when
the wearer is lifted off the floor and sits still when they sit down.
`cass-adv`, `cass-flashlight`, `cass-lantern` and `tragedian` went up
once more that morning with the catch-up portal set down by the button
over the wrist, as everything else is. The ranks are the ones in the
tables here. `docs/POSTMORTEM.md` has each note under that date, and
which of the answers are guesses. The owner certified the rights in
words, in the message that asked for the upload. `tragedian-probe`,
which VRChat could no longer read, was retired the same morning.

`cass-casual` went up again on the evening of 2026-12-11 for all three
platforms, with the same ranks. The first upload had its sweater, socks and boots painted over
with the palette; this one has them as Cor made them (pull request #3
brought the boots' pictures, which #2 had only named).

**Every variant went up again on 2026-12-19, and for the first time every
one of them for PC, Android and iOS**: fifty-seven uploads of nineteen
variants, with the ranks in the tables here, which VRChat holds too
(`RankProbe.Live`). New in them: ears that hold still under a held
gesture, the western vest at the length of Cor's sweater, the casual
wardrobe on `cass-adv`, `cass-flashlight`, `cass-lantern` and
`cass-contacts`, the nameplate and voice going with the invisible switch
and the vanishing act, a puff that covers the figure both ways, and the
whiteboard beside its wearer. None of it has been seen in a client yet.
`cass-cor-test` was left as it was.

**And again on 2026-12-20**, the same fifty-seven, with the ranks VRChat
holds matching the tables: Akane's short hair retired (about 9,900
triangles off every PC build of the cass wardrobes) and the light dial
for things set down by the game master's kit and the shape course. The
rights agreement was the owner's, given in words for that run, and
recorded per avatar id through the SDK's own call. Not yet seen in a
client.

**The thirteen cass variants went up on 2026-12-23**, for PC, Android and
iOS, thirty-nine uploads, with Cor's fringe, ears, vest, bandana and pin
(pull request #7). `cass-prairie` is new and has an avatar of its own,
public. The ranks VRChat holds (`RankProbe.Live`) match the tables here.
`cass-fancy` was built again from the outfit, for the skeleton's new
bones, and looks as it did. The robots and the game master's variants
were left as they were: nothing they are made of had changed.
The rights agreement was the owner's, given in words for that run, and
recorded per avatar id through the SDK's own call. Not yet seen in a
client. Worth looking at first: `cass-prairie`'s skirt from behind at a
sprint, where the raised heel lifts the back of it high.

**`cass-rodeo` went up later that day**, for PC, Android and iOS, private
(`unreleased` in `Spec/variants.json`), with an avatar of its own. Nothing the
other variants are built from had changed, and they were left as they were.
The rights agreement was the owner's, given in words for that run, and
recorded for that one id. A bundle built the same way draws as it should in
the editor. Not yet seen in a client; to make it public afterwards, take
`unreleased` away, rebuild and run `scripts/cass.sh publish cass-rodeo`.

**Ten variants went up on 2027-01-02**, for PC, Android and iOS, thirty
uploads, with the notes from wearing it (`docs/POSTMORTEM.md`): `cass`,
`cass-lite`, `cass-adv`, `cass-flashlight`, `cass-lantern`,
`cass-contacts`, `cass-gaits`, `cass-prairie`, `wirenook-contacts` and
`wirenook-bot-priv`. The ranks VRChat holds match the tables here. The
rest did not change. The rights agreement was the owner's, given in words
for the run. Not yet seen in a client.

**The thirteen cass variants went up on 2026-12-28**, for PC, Android and
iOS, thirty-nine uploads, with that day's maintenance
(`docs/POSTMORTEM.md`): `cass` and `cass-adv` first, the rest that
evening. The ranks VRChat holds (`RankProbe.Live`) match the tables here.
The robots, `audience` and the tragedians followed that night, twenty-one
uploads more, for the sitting pose and the figure that starts drawn; they
do not have the mending of PhysBones. The rights agreement was the
owner's, given in words for each run, and recorded per avatar id through
the SDK's own call. Not yet seen in a client.

The rights agreement on 2026-12-11 was the owner's, given in words for every
avatar as configured, and recorded for them through the SDK's own call
(`VRC.SDKBase.VRCCopyrightAgreement.Agree`); that was for the one run.
The SDK no longer asks in a window of its own: the question is drawn
inside its control panel's Builder tab, and is lost, with the upload left
waiting, if the panel is hidden or its tabs are clicked meanwhile. The
build framework's console used to take that panel's tab at the end of
every build, which is why an upload now keeps the console shut
(`CassUpload.ConsoleKeptShut`). None of the tables of triangles,
bones, material slots and ranks on this page had been measured since;
those under [Platforms](#platforms) and the one of every `cass` variant on PC
were measured again on 2026-12-11, with Cor's hair, from
`scripts/cass.sh verify`.

Before that, every variant went up twice on 2026-11-28: in the morning
with the notes from the first evening in a client answered (hiding that
switches nothing off, two-handed placing and the dark pause, the masks,
the fingers that no longer flicker, the toys and the censor), and later
that day with the second round of notes: the tragedian and the audience,
the eye and ear over each head, Block obnoxious effects, Dash, the
"paused" sign, the skinned fingers, flickering flames, every sound a
recording, the robot's ears following its face, cass's nap eyes and the
Dainty walk.

The game master's variants were renamed twice that day, each time under
the same avatar ids. In the morning `meta-dm` became `meta-director`,
`meta-dm-crypt` `meta-director-crypt` and `meta-spectator`
`meta-tragedian`. In the afternoon the owner settled the names: the full
kit is for anyone behind the scenes and is `meta-tragedian`
(`avtr_94f7…`, once `meta-dm`), with `meta-tragedian-crypt` and
`meta-tragedian-desktop`; the watcher is `meta-audience` (`avtr_93dc…`,
once `meta-spectator`). "Director" is gone. On 2026-12-06 all five lost
the prefix, again under the same ids: `tragedian`, `tragedian-crypt`,
`tragedian-desktop`, `audience`, and `tragedian-probe`, which was
`meta-probe`. The base they extend is still `meta`.

**The invisible switch stranded people, and the first evening found it.**
VRChat does not run the animator of somebody else's avatar while none of
its renderers is in view, and the switch (and the moment of not being
drawn that every avatar began with) switched all of them off: on any
client where that happened the animator stopped and could not switch
them on again. The uploads of that evening added a renderer nothing
switched off, a triangle too small to see; after them the owner found
the switch "just didn't toggle on at all", and that renderer cost
`cass-adv` and `cass-contacts` a rank on PC and `wirenook-bot` one.

**Since 2026-11-28 nothing is switched off** (`WirenookRenderers.StayOn`
in `net.wirenook.assets`): every renderer stays on in its place, and
hiding gives each slot a material that draws nothing. No renderer and no
slot are added, so every variant is back at its rank. While the switch
is on the wearer sees themself as a spectre, which is how they know.
**The owner wore these builds and the switch works** (2026-11-28, on
desktop): it hides and shows as it should, and the spectre is what told
them so. What the evening's builds did in the client was never pinned
down; the probe of `net.wirenook.selective-animation` keeps the switches
that would tell the explanations apart.

| Variant | Avatar id | Platforms uploaded |
| --- | --- | --- |
| `cass` | `avtr_83eafc89-950e-4553-bb36-c37238333069` | PC, Android, iOS |
| `cass-lite` | `avtr_df376716-743f-4bde-a5cc-98ddec85a313` | PC, Android, iOS |
| `cass-adv` | `avtr_5b291f6b-6058-4b39-83b2-382596f7b6d9` | PC, Android, iOS |
| `cass-flashlight` | `avtr_a22b0123-710f-49f9-a2a5-01870c26a4e9` | PC, Android, iOS |
| `cass-lantern` | `avtr_411ef326-6e48-4d16-ba22-48299840102c` | PC, Android, iOS |
| `cass-contacts` | `avtr_822ccdd3-dfe2-4223-a463-3a9efa50c918` | PC, Android, iOS |
| `cass-shuffle` | `avtr_3c5130fb-ca48-4958-81ae-1c1087e9eff0` | PC, Android, iOS |
| `cass-gaits` | `avtr_05927e20-4f35-4d3f-a94a-bacbef962f89` | PC, Android, iOS |
| `cass-cyber` | `avtr_6e4d8fa5-248c-49c2-ab94-f95251452992` | PC, Android, iOS |
| `cass-prairie` | `avtr_d017da0c-f6e0-4575-b57d-2dfe41abcb52` | PC, Android, iOS |
| `cass-rodeo` (private) | `avtr_5b9184ac-405f-407c-8689-b9db3b31cbed` | PC, Android, iOS |
| `cass-quickhack` (private) | `avtr_03ae9d5a-620a-4000-a0a0-8ad4dae77823` | PC, Android, iOS |
| `wirenook-bot` | `avtr_bf5b646b-a4a3-4ea7-85e4-e8985c7e8dd0` | PC, Android, iOS |
| `wirenook-bot-priv` (private) | `avtr_076d1071-d8e9-44b1-8f4e-06cc024ab217` | PC, Android, iOS |
| `wirenook-contacts` | `avtr_9b9a2c67-0e43-4e29-b752-e10c5f7f6292` | PC, Android, iOS |
| `wirenook-manifolds` (private) | `avtr_092cd129-2a12-495a-8a7d-346621fb411a` | PC |
| `audience` | `avtr_93dc487a-4fa4-4e4e-a672-95bfc3f15673` | PC, Android, iOS |
| `tragedian` | `avtr_94f7f812-36b3-4923-82be-c684d4e14d71` | PC, Android, iOS |
| `tragedian-crypt` | `avtr_c79c13b2-b311-4857-ae25-4d19fde60b2b` | PC |

**The `meta` variants have been worn, a little.** At the gathering of
2026-11-27 and the day after, the owner found that presence hid and
showed as it should, and that the pause did not darken what was outside
it for the people inside it. The editor, playing the fully built
tragedian as a stranger standing inside the ring, shows it darkening
(`dist/validation/gmkit/`), so the cause is something only a client
does. Three are left: the viewer had the wearer's shaders blocked (the
shader falls back to drawing nothing); the avatar was scaled to twice
its size or more (the inside test compares against the dial's radius,
not the scaled one); or something in the client set stencil bit 128,
which the dark leaves alone, across the screen. If the "paused" card
shows and the world does not darken, it is one of the last two; if
neither shows, the shaders are blocked.

The builds of the afternoon of 2026-11-28 have not been worn: the two
roles, the beacons every client reads them by, the eye and ear, Block
obnoxious effects and Dash. Everything they do that depends on what
another person's client does (who is pointed at, who is chosen, which
role each viewer is, who hears, where a thing set down arrives, whether
two people see the pendulum in the same place) is checked here against
models and not in VRChat. The probe of
`net.wirenook.selective-animation` is the two-minute test for the
mechanisms underneath, and no variant wears it since `tragedian-probe`
was retired; it, `tragedian` and `audience` each need a second person in
a presence avatar.

**Seven avatars are no longer built, and none of them is on VRChat**
(`scripts/cass.sh obsolete`, read on 2026-12-12): `cass-party`,
`cass-event`, `cass-shapes`, `tragedian-desktop`, `cass-bunny-test`,
`cass-fancy-bunny-test` and `tragedian-probe`. What the first six
carried is in the variants above (see
[How much a variant carries](#how-much-a-variant-carries)); their owner
took them down. `tragedian-probe` was found gone when an upload to it
failed, and was retired without a successor.

**Everything is pushed; the last night's work is not released.** Every
repository's `main` holds what is described here. Six modules are ahead
of their last version (adventure-tools past 0.3.5, assets past 0.2.6,
world-sync and party-tricks past 0.2.3, locomotion past 0.2.2,
avatar-stations past 0.2.1), and so
are this repository's three packages: the avatars above were built from
`main`, and the listing still serves the versions named below until
someone ships. The packages are on the VPM listing at
<https://wirenook.net/vpm/listing.json>, each with its `.zip` and
`.unitypackage` on GitHub: `net.wirenook.adventure-tools` 0.3.5;
`assets` 0.2.6; `world-sync` and `party-tricks` 0.2.3; `locomotion` 0.2.2;
`avatar-stations` 0.2.1; `contacts` 0.1.5; `selective-animation` 0.1.3.
This repository's three packages, `net.wirenook.cass`,
`net.wirenook.meta-avatar` and `net.wirenook.bot`, are 0.3.10 (see
[Releasing](#releasing)). Earlier versions stay listed beside them.

**A release rebuilds the listing.** Every package repository has the
`VPM_DISPATCH_TOKEN` secret (since 2026-12-06), so its release job asks
[CassidyPrather/vpm](https://github.com/CassidyPrather/vpm) to rebuild once
its files are up; nothing is run by hand. `issue-dispatch-token.sh` there
sets the secret again when the token is replaced or a repository added.

**The world is uploaded and public** (Community Labs), for PC, Android
and iOS, since 2026-11-27:
`wrld_fb7e84be-3276-443d-bcb1-104d031144d5`. Its own project builds it in
batch mode, where nobody is signed in, and this project's editor, which
is, sends the build (`Assets/DevTools/WorldUpload`;
`scripts/world.sh upload|live|publish` in `modules/wirenook-world`).
The owner has walked it; its notes were answered by a rebuild on
2026-11-28, uploaded that day, and the world's README has the whole of
it:

- **Z-fighting, found by looking.** The first fix only checked geometry.
  `WorldFlicker` renders 67 to 84 views at shifted near planes and
  compares them, and found 94 fights, among them the lab's grid one lift
  step over a paved floor at the shooting range and the plaza's paving
  level with every path. It finds none now, and is part of
  `world.sh check`.
- **Signs, booths and pedestal bases** are rebuilt without the seams
  that showed from behind, and every text is measured and fitted to its
  box.
- **The sky** is a seamless procedural night with far hills and ten CC0
  KayKit clouds, in place of the skybox's seam and pinch. The reference
  camera's near plane is 0.05 m, so hands closer than 5 cm are clipped;
  a client should judge whether that is too near.
- **The Avatar Hall**, west of the plaza, has nine bays and sixteen
  pedestals (the centre has none now), a feature table generated from
  the avatars' build reports (`CassFeatures.Write`, then
  `tools/thumbnail/features.py` writes `docs/features.json`, then
  `world.sh features`), twenty menu boards from `Spec/tutorials.json`,
  the presence diagram, a slow fountain to try Block obnoxious effects
  on, a long walk for Dash, and a pillar for flight.
- **The plaza** holds the Stanford bunny. It is the world's one asset that
  is not CC0: free for non-commercial use with credit, which a plaque
  gives.
- **The tools live in places that suit them** and go home after 120
  seconds left alone. The dungeon hears contact tags only from the
  world's own objects (`WorldOnlyTags`, `contacts` 0.1.3), so an avatar's
  tester cannot solve it and the world's tools do; only the mallet breaks
  the cracked wall.
- **The grill** is in a hidden clearing at (62, -58). Every sound in the
  world is a CC0 recording.

Untried, and for a client: an avatar's tester failing in the dungeon,
two receivers on one object, the lab's exit trigger, Respawn for
everyone, and whether the boards read at the distance people stand.

The build before this one was worn at an event on 2026-11-19, briefly.
What was noticed there is what the uploads of 2026-11-20 changed: the
vest's armholes, the teeth in the speaking shapes, ears that bent in the
middle, a knee coming through the skirt, the thin neck, the open boots,
the shape collector's shapes and gate, how loud the sounds are, the carry
seat in a turn, and a censor that blurred the room as well. **None of
those changes has itself been worn.** Neither have the things added
alongside them (the skirt and vest as the resting outfit, the hand lock,
the aimed portal, the cyber wardrobe and `cass-quickhack`), nor anything
from 2026-11-25: the crash while away, the finger poses, the outfit
menu's new rule and icons, the contact toys, the regrouped variants, the
robot, the campfire; nor from 2026-11-26: the three ways of being away,
the shuffle with guests, the robot's own way of moving. The walk styles
of `cass-gaits` were tried on 2026-11-28 and Dainty chosen, and the
robot's sideways strafe was liked.

The first pass of the model, as `cass` and `cass-adv`, was worn in the
client on PC. That is where the portal's pop-out, the notices' early exit
and the thumbnails were found wanting, and the fixes for those have still
not been tried there. Everything since was checked in Blender, in the
Unity editor, against VRChat's API, or headless. `docs/POSTMORTEM.md` has
the history, the gotchas and the open issues, in five parts: the
pipeline, the session of 2026-11-16 and 17 that added most of what is
listed below as unchecked, the session of 2026-11-19 and 20 that answered
the notes from wearing it, the session of 2026-11-25 that worked
through a written backlog, and the one from 2026-11-26 on that added the
robot's ways, the game master and the world, and answered two rounds of
notes from a client.

Each of those sessions after the first ran unattended. The uploads were
made with the owner's written certification that they hold the rights to
the content, given beforehand for the purpose; it was recorded for each
avatar id through the SDK's own agreement call, not by anyone answering
the SDK's dialog.

Checked:

- Both Blender exports validate against the specs with no errors, and each
  exported file is read back and compared (names, bones, shape keys, UVs,
  orientation).
- All eleven variants build through Modular Avatar and Avatar Optimizer for
  the platforms they are built for (25 builds), and pass
  `scripts/cass.sh verify`: the rank each is held to, the MMD mesh name
  and layer order intact after the build, every viseme, required tracking
  key and MMD shape still present, budgets respected, no brightness floor.
- The robot's contact sheets were rendered and looked at: every camera,
  its visemes and the faces its MMD shapes make; and its own FX controller
  was run in the editor (`LayerProbe`) for the faces its gestures make and
  the bluescreen while away. The AFK window was rendered on it as on cass.
- The campfire was played on the built robot (`FeaturePlay`): the fire
  catching, burning, doused and smoking, and the marshmallow through its
  five looks, eaten and fresh again. Its rules were compared with the
  world's (`AvatarCheckTrial` in `contacts`).
- The contact sheets for `cass` were rendered with the new model, and the
  cameras and the outfit sheet looked at: each switch flipped in turn,
  everything on (the original design) and everything off, with whole skin
  underneath. The model's own review renders, in more poses, are from
  Blender.
- Each new feature was built onto a variant and read back with `FxProbe`:
  its layers are there and every curve of its clips arrives at an object
  that exists. Where there was something to see it was rendered in the
  editor: the beacon's pin and arrow from nine camera positions, the censor
  over the avatar under each of its modes, the nap's pose at four moments,
  the seats in both arrangements, the party tricks in the feature sheet.
- world-sync's anchor bus was run in the editor by a check that stands in
  for VRChat's parameter drivers, contacts and network; a viewer who
  arrives after six things are placed has all six, to within 2.9 cm, after
  one turn of the broadcast.
- All uploads went through `scripts/cass.sh upload`, and VRChat's records
  read back matching the upload policy (source link, required tags, and
  public or private as the variant says). `scripts/cass.sh live <slug>`
  lists the platforms VRChat holds a build for.
- Headless tests: 36 for the avatar's core logic, 11 for the thumbnail
  composer, and each submodule's own suite (56 in locomotion).

Not checked, because only the client can:

- **Face tracking hand-over.** The design follows VRChat's documentation
  for SDK 3.10.6, but that documentation does not say what happens when an
  animation and a tracker drive the same blendshape, which is why gestures
  only animate shapes the tracker is not mapped to while one is live.
- **MMD worlds**, beyond the mesh name and layer order.
- **Every gadget in use.** The older ones: collider flight, the carry
  seat, the portal's station, the laser's raycast, the screen notice in a
  headset. And every new one: the ping, the beacon, the hammer, the
  vanishing act, the censor, the stepladder, the nap, the seats and their
  screen, the outfit shuffle, the shape collector. Each submodule's README
  says what its own unknowns are.
- **Synced world positions.** The receiving half, and now the bus's whole
  protocol, are checked in the editor; the half that measures a position
  on the wearer's client only runs in game, and the stepladder now rests on
  the same kind of reading.
- **How the locomotion feels**, and how it sits with real tracking. That
  goes for all six styles, for the crouch, and for the jump, fall and
  landing poses, which were looked at on the avatar in the editor and
  nowhere else. `cass-gaits` exists so that the styles can be judged in
  the client.
- **Hand poses.** Props sit in the hand pointing where the fingers point,
  and the fingers now close round them: each grip says when its prop is
  held and how far the fingers, the index finger and the thumb close, and
  the build gives each hand a pose layer for it (`HandPoses` in
  `net.wirenook.assets`). `GripPreview.Render <slug>` shows every held
  prop in its hand from four sides, read back from the built avatar. The
  fingers were fitted from those pictures; the thumb still stands off the
  megaphone and the laser pointer more than it should. Whether the hand
  keeps its pose against finger tracking, as the tracking control it sets
  should make it, only a client shows.
- **The model in motion.** The ear and tail poses, the arm twist
  constraints, the hair, ear and tail physics and the eye-look limits are
  generated and build cleanly, but nothing has seen them move. The hair,
  the ears and the tail are Cor's since 2026-12-11, and none of that has
  been in a client: the hair's six chains and their one PhysBone, its
  limit leant outward, the collider across the shoulders, `world` on all
  three (`Spec/physics.json`), and the ear poses at half their old angles.
  What Blender can show of them is the worst case: `scripts/cass.sh sway`
  holds every chain at its limit, blown each way, and renders every ear
  pose (see [Checking the work](#checking-the-work)). It applies no
  colliders and says nothing of feel. The older ears were stiffened after
  a note from wearing them (more pull, less spring), and after a second
  note bent from the base, in their poses and in their swing; the limit
  is now 20° at the base and about a third of that at the tip. On
  2026-12-22 they were let swing a little more at Cor's wish (pull 0.6,
  spring 0.2, immobile 0.8, from 0.85, 0.08 and 0.95): in the editor they
  sway about two degrees in a run and lie still while a pose is held. That
  has not been felt in a client.
- **The skirt.** Worn once on physics alone, where a quick knee came
  straight through it. The lifts that now carry its front with the thighs,
  and the mobile build's skirt that has only those, are checked in Blender,
  where `preview.py` turns the lifts, lays the chains over posed legs and
  the cloth covers them sitting, running, kicking and with a knee raised
  high. That is geometry, not a simulation: how much a stride swings the
  skirt, and how the PhysBones' pull, spring, gravity and hinge feel, only
  a client shows. The numbers are in `skeleton.json` (`follow`,
  `colliders`) and `CassPrefabs` (`"skirt"`).
- **Being away.** The crash was rendered in the editor with the shader's
  properties set by hand. Whether the body lock holds against VRChat's own
  AFK handling, how the glitch and the window look to others and in a
  headset, the sounds, and the helper that mutes the microphone
  (`tools/away_mic.py` in `party-tricks`, which has to be running) have
  not met a client.
- **Contacts**, all of them: cass's reactions to each standard tag, the
  tester and what it launches, the shield, the targets, and the
  campfire's checks. They rest on VRChat keeping a value for each tag of a
  contact receiver, which is documented and has not been seen working
  here.
- **The robot**, as a thing to wear: its proportions in a headset, where
  it sees from, how the sprites read at a distance, the projected ears in
  motion, its fingers under finger tracking, and MMD worlds, where its
  face mesh has the names they look for and nothing has danced.
- **Hands, aiming and the wardrobe.** The hand lock's layer, the portal's
  placer and the cyber wardrobe's meshes are in the built avatars
  (read back with `FxProbe`, rendered in the editor, ranked by `verify`).
  The portal is set down with the button over the wrist since 2026-12-12,
  as everything else is, and not with a fist; that it is, and how the
  outfit sits in motion, nobody has seen.
- **Who sees and who hears.** The invisible switch and presence were
  played in the editor against the rule they implement (every pair of
  settings for every kind of viewer, and since 2026-11-28 the eye and
  ear for all 240 pairs of settings and viewers), read back from the
  built avatars and rendered (`PresencePreview`, `RolesPreview`). A
  client draws nothing where an animation gives every slot the `nothing`
  material: the owner saw the invisible switch work. The rest is untried:
  that a pointer against the viewer's own collider finds one client and
  no other; that a proximity receiver reads another avatar's beacon, one
  that exists only on its own wearer's client, at the right level (they
  are 0.08 apart, with half that to spare either side), which is how
  every client tells tragedian, audience and player apart; the eye and
  ear in a headset; the Settings switches staying lit; and that a voice
  and a nameplate go where the head bone goes and are gone at that
  distance. The selective-animation probe, on a variant made for the
  purpose, answers the first in two minutes with one friend; wearing `tragedian` and `audience` beside someone in
  any other avatar answers the rest (the third should neither see nor
  hear either of you until you choose "Everyone").
- The game master's kit of `tragedian` (2026-11-26) is checked the same
  way and no further: its animator is played as a wearer and a viewer
  with VRChat's part stood in for (setting a thing down, all four
  hundred pairs of two d20, who is shown what, the key's nineteen
  senders), its shaders compile and are rendered, and the built avatar's
  own controller shows the same boards and markers. Untried: whether the
  stencil volumes draw in a client and a headset, whether things arrive
  where they were put (which rests on everything the anchor bus rests
  on), whether a driver draws whole numbers at random, the pause's card,
  the portal's station, and a contact switched on by animation. The
  package's README says what to do to find each out.
- **Block obnoxious effects and the pause's sign** (2026-11-28) are played
  in the editor on the built avatar and rendered over a test scene with a
  garish particle system and a flashing screen shader
  (`GameMasterKitPreview`): the stripes and particles are gone at 3 m and
  20 m and still there at 40 m, and the sign faces each outside viewer.
  Untried: a headset (an uncovered edge), a mirror (which also tests that
  the screen copy is taken for each camera), and a viewer who has the
  wearer's shaders blocked. The adventure-tools README has the test.
- **Dash** (2026-11-28) is played frame by frame in the editor
  (`DashCheck`): someone else's copy is never solid; a running jump dashes
  once, straight, at the dial's speed, and not again until landing;
  crouching, sitting and switching it off stop it. Whether the push
  carries a player at all, and whether a wall stops them at full speed,
  only a client shows; the locomotion README has the eight steps.
- The crypt of `tragedian-crypt` (2026-11-27) is checked the same way:
  its animator is played as a wearer, someone backstage and a stranger
  (who is shown the course before and after it goes live, as a spectre
  or solid, and where its contacts are on; the barricade under hands and
  fire against the check's own rules; the chest with and without its
  key; the danger zone's two seconds of warning and third of a second of
  blow; the pendulum in step for a stranger and for someone who arrives
  part way through with updates at uneven intervals; the rift sealing,
  creeping open and staying shut; a size and a heading reaching a
  stranger by the bus), with what a contact would
  report written into the animator, and its shaders compile and are
  rendered. Untried, each with the two minutes that would settle it:
  - *Whether a zone's trait reaches people.* Stand in the hot zone
    wearing `cass-contacts`: HOT! should come up, and stop on stepping
    out. That needs a contact switched on by animation, scaled by its
    bone, to send.
  - *Whether the checks feel hands.* Put a hand on the barricade for
    ten seconds, with a friend watching from across the room: planks
    should come off for both, and stay off. The checks listen for the
    `Hand` and `Finger` tags VRChat puts on every avatar.
  - *The rift in a client and a headset.* Look into it and walk round
    it: the sky should hold still and the rocks slide, from both faces.
    If the gash is grey or empty between its flaps, the stencil or the
    depth trick is not surviving VRChat's rendering; in a mirror it may
    differ again. Turn its dial: the eye should stay behind the same
    face.
  - *The course going live.* Lay it out with a friend backstage (in
    `tragedian`) and one not: spectres for the first, nothing for
    the second, until the switch.
  - *A size by the bus.* Turn a zone's dial with a friend watching: it
    should follow within about two seconds, in steps.
  - *The danger zone's timing* for two people at once, and whether its
    third of a second of `Damage` is long enough for a receiver to see.
  - *The pendulum in step.* Set it out with a friend watching and call
    out each time the blade reaches an end: they should agree to within
    a beat, and still agree after five minutes. If their blade stutters
    at the ends, updates are arriving more than 0.14 s late as a rule
    and `PendulumPiece.HoldSeconds` wants raising. A parameter driver
    on a layer that only the wearer runs is what turns the bit over.

Known gaps:

- The model is a fourth pass, modelled by script and judged from renders
  and one round of notes from wearing the first. The face and the short hair
  are another avatar's, recoloured, and the head is the size its author
  drew it for this body base. The tracking shapes its author did not make
  are put together from the ones it has; of those the cheek puff, the nose
  sneer and the jaw's thrust are faint. There are no socks. Garment openings are hollow and rely on
  the double-sided material.
- With the sweater off and neither the shorts nor the skirt on, the body
  is bare: the base is a smooth doll body with no underwear layer. The
  skirt needs none: it hides the hips and is closed off inside by a dark
  lining, so from below there is only dark.
- The skirt collides with the wearer's legs and nothing else: it hangs
  straight through a chair, the floor and other people. A high kick opens
  it onto its dark lining, since a chain cannot fold round a leg. It
  goes round the untucked sweater, so the waist is wide, and it has no
  waistband: its top turns in under whatever is worn above it, so that
  nothing worn over it can have it come through. With the sweater off the
  lining shows in the gap.
- The vest is fitted to the sweater and is only shown over it. Its fringe
  is shaped for the skirt: each strip goes out over the skirt's top, which
  is wider than the hem, and hangs from there. With the shorts on instead
  there is nothing under it, and it hangs the same way a centimetre or two
  out in the air. The sweater still
  comes a few millimetres through the tops of its shoulder straps when
  the arms are raised high. Mobile builds do not have the vest at all.
- The tail passes through the back of the skirt, which rests on now.
- The open vowels show the upper row of teeth as one pale band.
- Cor's hair hangs from the head and knows nothing of the body but one
  capsule across the shoulders. It lies on the head and its ends on the
  chest, so some of it is inside something as it rests;
  `scripts/cass.sh sway` prints how much, at rest and blown each way.
- The short hair's lengths are drawn up to rest on the shoulders. Where a
  lock still meets the sweater or the vest it goes in whole: moved out of
  the cloth one vertex at a time it came apart in shards.
- The cloth is laid for arms that hang. With the arms straight out the
  knit under each arm is drawn out, and it changes direction along the
  seam where each sleeve is set in. The hat's felt is the most stretched,
  between 0.81 and 1.39 times.
- The boots' stitching is painted. It has relief in the light, and none
  against the sky: the outline of a boot is smooth where ribbons stood.
- The sweater's collar stands a little, and a twist wrinkles its front.
- With the hat on, the ears come out of the seam between crown and brim
  with no hole drawn. The poses under the hat were set from renders and
  have not been seen in a client, nor has the capsule that keeps the
  ears' physics off the crown. Every pose is about half what it was
  since 2026-12-11, the drooping one too, which used to lay the ears over
  the brim's rolled edge; `blender/scripts/gesture_poses.py` renders them
  all, bare-headed and under the hat.
- `cass-shuffle` wears the low-polygon shorts, and two specks of thigh
  show through their front.
- The head has no neck of its own: the body's neck goes up into an opening
  under the jaw. The face texture's shadow under the jaw ends there, and
  the neck below it is the plain skin colour.
- Nothing fades or dithers out as a viewer comes close; lilToon's Clipping
  Canceller pushes near geometry back instead.
- The nap is baked on a generic rig and retargeted, not fitted to this
  avatar as the gaits now are.
- Lying prone still plays VRChat's own crawl; the gait model has nothing
  to say about it.
- VRChat's ten tags do not hold every feature of `cass-adv`: eight are
  left out, the least important by each feature's own ranking.
- Vanishing while away is the vanishing act's parameter set by a
  parameter driver on the wearer's client. Nothing in the editor runs a
  driver, so the two were looked at one at a time: the layer that sets
  the parameter was read back from a build, and the act was played by
  setting the parameter by hand. Until 2026-12-11 the act hid the body
  by scaling the hips to nothing, which no humanoid's animator does to
  one of its bones, in the editor or in VRChat: the smoke
  came and the wearer stood there. It now says that the wearer has
  vanished (`WN/Vanished`) and the invisible switch's layer hides them;
  played by hand (`FeaturePlay`, with `read #*` for what every renderer
  is drawn with), a stranger's client is given `nothing` in every slot of
  the figure and the wearer's own the mist. Not seen in a client since.
- The robot's way of moving has been looked at in the editor's pictures
  and nowhere else. What that cannot show: how it reads at speed, with a
  tracked head and hands (it is given a third of each lean), in full-body
  tracking, and between walking and sliding on a thumbstick, where it is
  both at once for as long as the stick is held there. Lying down it
  slides in VRChat's still pose. What it slides on is lit (the flames
  at its ankles) and silent: there is no sound. The flames have been
  seen in the editor's pictures only, at the sizes the layer gives them
  and not driven by it: whether they read at a distance, and in daylight,
  where the glow all but goes and the core is left, is for a client.
- The robot has no eye tracking (its eyes are pictures) and no outfit, and
  its hologram is solid on mobile. `wirenook-contacts` naps while away
  and still shows the crash's bluescreen on its face.
- **TODO: the hot spring of `wirenook-bot-priv` on mobile**, someday. Its
  Android and iOS builds are the robot without it.
  What stands in the way: the hot spring is drawn in Unity's lit particle
  shader, which mobile does not allow (one of VRChat's mobile shaders
  that takes vertex colour, or a baked texture, would do); mobile allows
  no particle systems at Medium or better and two at Poor, so the steam,
  sparks and smoke would go or be cut to two; and the spring and its water
  are more contacts than the 16 allowed there.
- A spectre still casts a shadow on PC, and is made by leaving out every
  other pixel, which may shimmer in a headset. On Android and iOS it is a
  flat shape of coloured light. The wearer has no list of whom they have
  chosen; the reticle's disc is the only receipt.
- The invisible switch leaves a real light's fixture dark for other
  people but not sounds: a tool that chirps still chirps.
- The world's light volumes (VRC Light Volumes 3.0.1, baked headless) have
  been seen lighting a beam in the editor's stills and nowhere else: not
  an avatar standing in one, not the fade at a volume's edge.

## Development

```bash
scripts/check-meta.sh          # every visible file has a committed .meta
scripts/check-manifests.py     # package.json sanity across Packages/
scripts/format.sh --check      # dotnet-format over the CI-visible C#
scripts/test.sh                # headless NUnit run of Runtime/Core + Tests
python tools/thumbnail/test_thumbnail.py
scripts/compile-check.py Packages/net.wirenook.cass   # type-check without the editor
scripts/unity-refresh.sh       # recompile the open editor once everything type-checks
```

Once per clone: `scripts/setup-git.sh` (the pre-commit hook, and a filter that keeps one setting the editor flips on its own out of `ProjectSettings.asset` diffs).

[`SKILL.md`](SKILL.md) has the rules that are easy to break and how to
drive the open editor from scripts.

### Releasing

The avatar is versioned in `Packages/net.wirenook.cass/package.json`.

1. Bump `version`, commit and push.
2. Push a tag named for that version (`v` and the number). CI makes the GitHub release and attaches the `.zip`
   and `.unitypackage`.
3. Each submodule releases the same way from its own repository.
4. Add the repositories to the listing's `githubRepos`
   ([CassidyPrather/vpm](https://github.com/CassidyPrather/vpm)) once.

This repository's releases are immutable, which GitHub only lets take
files while they are still drafts. That is why the release is made by CI
from the tag, files and all, and not by hand first: v0.1.0 was published
by hand on 2026-11-18, has no files, and its tag cannot be used again.
v0.2.0 was the first made this way. One tag publishes every package
here whose version matches it, so the three move together.

## Legal

Copyright 2026 Cassidy Prather <cassidy@wirenook.net>

Everything in this repository henceforth is licensed under
[AGPLv3](https://www.gnu.org/licenses/agpl-3.0.html) (See `LICENSE`) unless
otherwise specified.

As a special exception, the copyright holders give permission to link this
Program with the VRChat SDK and with Unity Technologies' proprietary engine
components, and to convey the resulting work under terms of your choice,
provided that you also convey the Corresponding Source of this Program under
the terms of the GNU Affero General Public License version 3 in all other
respects. (This exception also in `LICENSE_ADDENDUM`.)

## Credits

The body is [SiroinoSotai](https://siroinoworks.booth.pm/items/8268676) by
しろいの (Siroino Works), and the face is from
[茜犬 -Akane-](https://minto-akayama.booth.pm/items/8861598) by
赤山みんと (Akayama Minto), which is itself made on SiroinoSotai. Both are
CC0. Neither author was involved in or endorses this avatar.

The hair the avatar rests in, the ears and the tail, and the sweater,
shorts and socks of the casual wardrobe, are by Cor
([CorVous](https://github.com/CorVous) on GitHub), who modelled, rigged
and painted them for this avatar and contributed them to this repository
(pull requests #1, #2 and #3). The casual wardrobe's boots
are from 「【CC0】コート＋素体【3Dモデル】」 by ShimaeWorkShop
(<https://booth.pm/ja/items/2083525>), CC0, recoloured by Cor; the denim of
its shorts and the knit of its sweater and socks are baked from
[Poly Haven](https://polyhaven.com) fabric textures, CC0. Neither was involved in or endorses this avatar.

The outfit shuffle notices when it is not being drawn by the method of VRLabs'
[IsRendering Detection](https://github.com/VRLabs/IsRendering-Detection) (MIT), and the world frame of
`net.wirenook.world-sync` is the technique of VRLabs' World Constraint. Both are built here from their
descriptions; no file of either is in this repository.

Descended from https://github.com/vrchat-community/template-package
([VRCHAT DISTRO LICENSE FILE](https://github.com/vrchat-community/template-package/blob/d9cf13fe9f56867cbf7315a4dbbf1901bc1537ec/Packages/com.vrchat.core.bootstrap/License.md))

Third-party material is inventoried in [CREDITS.md](CREDITS.md).
