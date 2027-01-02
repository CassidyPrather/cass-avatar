# Post-mortem: the placeholder pipeline

What was built, what went wrong on the way, what bit more than once, and
what is still open. Written on 2026-11-15, after the pipeline had carried
placeholder builds from Blender to public VRChat avatars and the first
round of feedback from wearing them had been worked through.

The model, textures and animation art are placeholders throughout. This is
about the machinery around them.

## What exists

- **Specs first.** `Packages/net.wirenook.cass/Spec/*.json` (blendshapes,
  skeleton, UV tiles, gestures, variants, proportions) is read by both the
  Blender scripts and the Unity generators.
- **Everything in Unity is generated in place** from those specs and the
  Blender export: materials, the FX controller, menus, the root prefab and
  the variants on top of it. Generated assets keep their GUIDs, so
  references and hand edits survive a rebuild.
- **Five feature packages** as submodules (`wirenook-assets`, `locomotion`,
  `world-sync`, `avatar-stations`, `adventure-tools`), each a drop-in set
  of Modular Avatar prefabs built by code.
- **Build-time work on a copy:** Modular Avatar, the wirenook-assets
  plugin (joins hand tools to the avatar's mesh; makes the mobile build),
  then Avatar Optimizer.
- **Checks and pictures:** `verify` on the built result, contact sheets, a
  probe that re-opens the bundle the SDK built.
- **Upload automation** with soft guardrails: source link in the
  description, `ai` and `agplv3` tags plus feature tags, public
  visibility, a generated thumbnail.
- **Variants:** `cass`, `cass-adv`, and the PC-only `cass-flashlight` and
  `cass-lantern`; PC, Android and iOS builds of the first two.

All four variants are uploaded and public, for all three platforms. Section "Status" of the top-level README lists the avatar
ids and says which of this has been seen working in the client. The short
version: `cass` and `cass-adv` have been worn on PC; nothing has been
tried on Android or iOS hardware, and the real-light variants have not
been worn.

## Timeline of the things that went wrong

Roughly in the order they happened. Each is here because it cost time or
would have cost the wearer something.

| What happened | Cause | What changed |
| --- | --- | --- |
| Props and avatar arrived in Unity lying down or pointing at the floor | Stale pose-bone matrices after an in-memory axis conversion in the exporters; separately, a leftover `bakeAxisConversion` import flag made the avatar look backwards and was misreported as an export bug | Exporters assert orientation on the raw FBX; both importers set `bakeAxisConversion = false` explicitly |
| Avatar Optimizer merged nothing | It only merges renderers that match in root bone, bounds, probe anchor and animated material properties, and backs off near components it does not know | `UnifyRenderers`, the join pass, `IWirenookEditorOnly` markers stripped before it runs |
| Hand tools never hid | A prop's mesh object and its root bone share a name; a search by name found the mesh | `FeaturePrefab.Bone` looks among the skinned mesh's bones |
| Contact sheets showed no poses or expressions | Three Unity behaviours at once (see gotchas) | One combined clip per picture, plain sampling, skin every render |
| First upload came out private and failed its own policy check | The SDK uploads a first-time avatar with the record VRChat returned when it reserved the id; VRChat rewrites punctuation in descriptions | `upload` re-sends the record after a first upload; the policy check folds lookalike characters back |
| `cass-adv` nearly overwrote `cass` on VRChat | A prefab variant inherits its parent's blueprint id | Rebuild clears inherited ids, `verify` reports sharing, `upload` refuses. Caught by the upload preview before anything was sent |
| An upload failed after the build, with the reason hidden | The SDK's own validation rejected sound clips without Load In Background; the error was printed above a page of logs that `tail` cut off | Import rule for sounds; `verify` runs the SDK's validation; the bridge prints errors last |
| An upload sat for an hour | VRChat's rights confirmation appeared as a native window that blocks the editor, and nobody was at the machine | Documented. The confirmation is the uploader's to give; nothing clicks it for them |
| Every prop showed at once for anyone blocking the avatar's animations | Props rested at full size and relied on the animator to shrink them | Feature prefabs rest at their animator's default pose; `verify` compares the two |
| Re-uploading with only the bundle changed failed | VRChat refuses a file identical to the one it holds, and the SDK sends the thumbnail first | `upload` hashes the thumbnail as the SDK would send it and leaves it out when unchanged |
| A T-posed second avatar stood in the contact sheets | The SDK saves the open scene while the copy it builds from is in it; destroying the copy afterwards only removed it from memory | `upload` saves the scene again without it |
| The portal vanished at the wearer instead of where it stood | The synced anchor let go the moment it was switched off, before the pop-out played | The anchor holds its place for the length of the pop-out |
| A notice could not be dismissed | It was one clip that played to the end | Three states; switching off goes to the fade-out |
| Thumbnails were unreadable | Designed at full size: a card of text, chips and a badge, shown by VRChat a couple of hundred pixels wide | No text; a bust and one row of grouped feature icons |
| The lantern's real light was a downward spotlight | Two tools were made to share one light, and a light's type cannot be animated | Two props, one real light per variant |
| The lantern stopped swinging in the real-light build | A second child under the swinging bone: a PhysBone does not swing a bone with several children unless told how. Avatar Optimizer noticed and removed the component, which is how it was found | The light hangs under the flame bone, the only child |

## Gotchas

Things that are true of the tools and will be true again.

### Unity

- **A humanoid sampled with a clip resets everything the clip does not
  mention.** Sample one combined clip per picture.
- **Skinned meshes skin once per frame.** Several renders in one editor
  frame need `forceMatrixRecalculationPerRender`.
- **Animation preview mode holds every animator-bound property at rest,**
  blendshapes included. Use plain `SampleAnimation`.
- **A light's type is not animatable.** Colour, intensity, range, spot
  angle and enabled are.
- **Unity strips vertex channels it thinks no shader reads** when it packs
  a bundle. The outfit toggles live in the second UV channel; `cass.sh
  bundle` shows what survived.
- **Unity will not save a scene it believes unchanged,** and
  `OpenScene` on a scene that is already open does not reload it.
- **A prefab variant inherits every property of its parent,** including
  the avatar id.
- **Switching build target reimports everything** and reloads scripts. It
  is cached per target after the first time.

### VRChat SDK and service

- **The SDK signs out on every script reload** until its control panel is
  drawn again.
- **A first upload is private** whatever record it was given.
- **Descriptions come back with lookalike punctuation**
  (`github․com⁄…`): readable, not clickable, and not equal to what was
  sent.
- **An unchanged file is refused** ("This file was already uploaded"),
  thumbnail included, and the thumbnail goes first.
- **The rights confirmation can be a blocking native window.** From a
  script it looks like a hang.
- **The SDK saves the open scene during a build** with its working copy in
  it.
- **Expression parameters sync by position.** A platform build with a
  different list scrambles toggles between platforms. Mobile builds here
  keep every parameter even where the feature is gone, and `verify`
  compares the lists.
- **Any light ranks an avatar Poor on PC; a second, Very Poor.** Enabled
  or not.
- **Mobile is far stricter.** Audio sources, lights and colliders are
  disabled outright on avatars and still rank Very Poor; four material
  slots or two plain meshes is the edge of Poor; only VRChat's own mobile
  shaders are accepted, and none of them can discard UV tiles. The default
  on mobile is to hide anything worse than Medium.
- **Mobile has hard limits besides rank** (8 PhysBone components, 16
  contacts, 150 constraints). Past one, every such component is stripped,
  whatever the viewer chose to show.
- **A station without a collider gets a trigger from VRChat** when it
  loads, which is how a station survives on mobile; nothing on the avatar
  can switch that trigger off, so the station is scaled to nothing
  instead.
- **A parameter holds at most eight bits,** which is what shapes the
  synced-position encoding.
- **A station that is disabled at upload never works;** disable its
  collider instead.
- **Constraints whose source is outside the scene resolve to the world
  origin.** That is the world frame the synced anchor stands on (VRLabs'
  technique).

### Modular Avatar, NDMF, Avatar Optimizer, lilToon

- **Avatar Optimizer keeps meshes with blendshapes apart** from those
  without. That one extra skinned mesh (the face) is what stands between
  the PC builds and Excellent, and it is the better trade.
- **Avatar Optimizer removes PhysBones that would do nothing,** such as
  one on a bone with two children and multi-child type Ignore. Read its
  before-and-after counts when they change.
- **Its components are not public API.** Trace and Optimize and Remove
  Mesh By UV Tile are added by type name and configured as serialized data;
  an update can move them.
- **lilToon logs `unrecognized identifier 'CBUFFER_START'` on every
  build.** It comes from a pass that never draws. The bundles are fine.
- **lilToon's Clipping Canceller is a project setting,** not a material
  one; the rebuild switches it on.
- **Template clones share GUIDs.** The five packages needed fresh `.meta`
  files.

### Working through the editor bridge

- **"Refreshed" can arrive before compilation starts.** The bridge waits
  two idle seconds; `unity-refresh.sh` also waits for the tree to
  type-check.
- **Never refresh or recompile during an upload.** The reload kills it.
- **A failed patch can take constants with it.** More than one outage here
  was a scripted edit that removed or mangled something next to its target
  (a newline inside a string literal, a block of constants). Compile
  before trusting an edit; the offline check takes seconds.
- **Shell here-documents mangle quoted code** on this machine. Edits are
  written as files and run.
- **Read the end of the log.** The one upload failure that took longest to
  understand had printed its reason where a pipe through `tail` hid it.

## What would be done differently

- **Design the thumbnail at the size it is seen.** It was iterated at
  1200 pixels and judged there.
- **Rest pose is part of the feature.** Anything an animator hides should
  be hidden without the animator. The check for it now exists; it should
  have come with the first toggle.
- **Run the SDK's own validation before the first upload,** not after the
  first rejection.
- **Wear it sooner.** The portal and notice problems were obvious within
  minutes in the client and invisible in the editor. The editor can check
  structure; it cannot check feel.
- **Do not share what cannot be shared.** One light for two tools was
  built before checking that a light's type could be animated. The check
  took one editor call.

## Open issues

### Unverified in the client

- Everything on Android and iOS. The builds are measured, pass the SDK's
  validation and VRChat's shader rule, keep the PC parameter list, and
  uploaded without complaint. That is all that is known.
- Whether glowing geometry draws on mobile. It uses VRChat's additive
  particle shader on meshes without vertex colours. Opened in the PC
  editor, the Android bundle reports that shader as unsupported; that may
  only be a PC editor reading an Android bundle, and it may not. VRChat's
  documentation says the shader "should be used on particles". Its
  feedback board has years of reports of it misbehaving on Quest avatars
  (drawn as multiply, as boxes, or opaque white when a fallback tag is
  set), and a staff reply that avatar materials using it still render with
  transparency on Quest as of 2025.4.2. Nothing settles it for a mesh.
- The fixes from the first round of feedback: the portal's pop-out, the
  notices' early exit.
- Real lights and placing them (`cass-flashlight`, `cass-lantern`).
- Stations on mobile. That they work there without a collider, and that
  scaling one to nothing keeps it from being taken while its prop is put
  away, rests on VRChat's documentation and on other people's
  Quest-compatible seat prefabs, not on a headset.
- The sending half of synced world positions: contact readings and
  weighted constraints only run in the client. The receiving half decodes
  to within 2.7 cm in the editor.
- Face tracking handing regions over to gestures, MMD worlds, locomotion
  feel, hand poses around tools.

### Known limits

- **Mobile builds give up** the garment toggles, flight, the screen
  notices, the light in the real-light tools and all sound. `cass` is
  Medium there. The three adventure variants keep their stations and are
  Very Poor, by choice: they are worn in groups for the stations.
- **Expressions that show or hide UV tiles** (anything in `gestures.json`
  with `tiles`) do nothing on mobile for the same reason the garment
  toggles do not.
- **PC rank is Good, not Excellent,** because of the separate face mesh.
- **A placed light floats where the hand was.** It does not find the
  ground.
- **The laser's beam is not drawn in the contact sheets.** Its length
  comes from a ray the editor does not cast.
- **Stations are not pooled at run time.** VRChat allows six per avatar;
  the build only counts them.
- **The locomotion bake is generic,** not fitted to this rig
  (`LocomotionBuild.BakeFor` exists and has not been run for it).
- **No texture atlasing.** Flat palettes leave nothing to atlas; painted
  textures will.
- **The project's product name is still the template's**
  (`vpm-package-maker`), which is why built bundles land under that name
  in the temp folder.

### Fragile by construction

- Reflection into the SDK: the builder's `_builder` panel field and
  `OnGUIAvatarCheck` (for validation), `VRC_EditorTools.CropImage` (for
  the thumbnail hash). Each degrades to a note or to the old behaviour if
  the member moves.
- Avatar Optimizer components configured by name.
- lilToon's internal setting API for the Clipping Canceller.

### Housekeeping

- The seven submodule packages were released as 0.1.0 on 2026-11-18,
  each from its own repository's `main`. The root repository's v0.1.0
  has no files: its releases are immutable, the workflow attaches files
  after publication, and GitHub refuses that. The tag cannot be reused,
  so the avatar's first packaged version has to be a later one, from a
  workflow that fills a draft before publishing or with the setting off.
  None is in the VPM listing.
- `main` and `claude/setup` are the same commit in all eight
  repositories. The root repository's `main` has a rule that asks for a
  reviewed pull request; with one maintainer, pushes to it go through the
  administrator's bypass.
- `Generated/flashlight Flashlight.Beam.asset` and `lantern Lantern.Glow.asset`
  in adventure-tools are generated for the real-light builds and not used
  by them.
- Editor-written settings (`ProjectSettings.asset`, `GraphicsSettings.asset`)
  flip between two values depending on what ran last and are reverted
  rather than committed.

## Second session: the wish list

Written on 2026-11-17, after one unattended session that took a list of
some twenty wishes and worked through them: a fourth pass on the model,
three things from the original design, two new packages, eleven new
features and three new variants. Nothing from this session has been worn.
The README's Status section says what was uploaded.

### What was added

- **Model.** The sweater's fit, the boots, the hat and the hair, then a
  skirt, long hair and a vest, each on a UV tile of its own. Tile switches
  became rules, so that alternatives give way to each other.
- **adventure-tools:** a laser pointer that pings, and a beacon with a
  compass arrow.
- **party-tricks** (new): a bonk hammer, a vanishing act, a mosaic censor
  and a busy sign.
- **locomotion:** a stepladder for a lifted play space, and a nap while
  away.
- **avatar-stations:** seats in a ring or facing a screen.
- **world-sync:** the anchor bus, which places many things for the synced
  cost of one, and a check that runs it in the editor.
- **shape-collector** (new): the bus's first user.
- **cass:** the outfit shuffle, a face for being away, and the variants
  `cass-event`, `cass-party` and `cass-shuffle`.
- **Harness:** `FxProbe`, `ShownPreview` and a preview each for the beacon,
  the censor and the nap.

### What went wrong

| What happened | Cause | What changed |
| --- | --- | --- |
| The hammer's hit burst never played in a built avatar | Avatar Optimizer dropped every curve of a bone that only the hit layer scaled. The bone and its triangles were still there. The cause inside the optimiser was not tracked down | The layer that toggles the mallet scales the burst's bone too, as the megaphone's does for its waves. `FxProbe.Clips` is how it was found, and how to look for the next one |
| `cass` went from Medium to Poor on Android and iOS | The nap's Zs are a second material on the avatar's mesh, and a third material slot is past Medium there | The Zs are marked PC-only on their own object; the nap is kept |
| `cass-event` had eight stations | A variant kept a feature prefab it no longer listed, beside the one that replaced it | A rebuild takes out features a variant used to list |
| The beacon's arrow pointed up for someone behind the viewer | It pointed along the screen direction to the target, which for a target behind is mostly up or down | The further behind, the more it points sideways |
| A long edit failed with "unexpected EOF" and left a file half-changed once | Shell here-documents on this machine fail whenever their text has an apostrophe in it | Scripts with prose in them are written to a file and run |
| Twenty-five renders landed in `C:\dist` | A relative output path, resolved by Blender against the drive root | `preview.py` takes an absolute `--out`. The folder is still there: the session was not allowed to delete outside the project |
| The editor stopped answering for five minutes | The validation scene file was restored with git while the scene was open, and Unity put up "The open scene(s) have been modified externally", a native dialog that blocks everything | The dialog was answered (Reload). Do not change an open scene's file underneath the editor |
| A new package was in the manifest and Unity did not have it | Unity re-reads the manifest when it regains focus, and it never had focus | `unity-bridge.py invoke UnityEditor.PackageManager.Client.Resolve`, then refresh |

### Gotchas, added

- **Avatar Optimizer can drop a bone's animation and keep the bone.** A
  feature can verify, rank and render at rest, and not work. Read the
  curves of a built variant, not just its layers.
- **A mesh's bounds scale with the object, so a mesh at zero scale has
  none.** That is how the beacon and the shape collector carry bounds tens
  or hundreds of metres across without costing rank at rest. Whether the
  client caps a mesh's bounds on avatars is not known.
- **A constraint under a parent of no size has no answer.** Scale the
  constrained things, not what they hang from.
- **Modular Avatar merges into VRChat's default controller for a playable
  layer the avatar leaves at default**, and renumbers layer-weight
  controls to match. The nap relies on both; `FxProbe.TryPlayable` shows
  the result.
- **Later layers win, and with Write Defaults on a layer writes every
  property any of its states animates, in every state.** An "off" state
  that animates nothing is not a pass-through. The shuffle has no off
  state for that reason, and the away face lives in layers that already
  owned its shapes.
- **Android and iOS allow two material slots at Medium.** Any prop that
  joins the avatar's mesh with a material of its own is a third.
- **VRChat asks for the rights confirmation once per avatar id per editor
  session,** and a first upload has no id to agree for until the SDK
  reserves one halfway through. For this session's unattended uploads the
  owner gave the certification in writing beforehand; it was recorded
  through the SDK's own call, with ids reserved first for the new
  variants, by a helper that was not kept.
- **An FBX export is not byte-for-byte repeatable.** Rebuilding every prop
  of a package to add one touches all of them; build with `--only`.

### Open, from this session

Everything below builds, verifies and was looked at in the editor where
there was something to look at. None of it has run in the client.

- **Contact readings.** The stepladder and the anchor bus both rest on a
  contact receiver reporting a sender's position in metres along its own
  axes, as the synced anchor already did. If that is wrong they are all
  wrong together, and by the same factor.
- **Drivers on other people's clients.** The bus has every viewer's client
  copy synced parameters into unsynced ones with a parameter driver. The
  editor check stands in for that; nobody has watched VRChat do it.
- **Being seen.** The outfit shuffle needs an inner animator to stop while
  its renderer is out of view and a contact sender to follow it. That is
  how VRLabs' prefab is described as working; this build of it is untried.
- **The click.** A fist as the laser's "click" will suit some controllers
  and not others.
- **Hiding by the hips.** The vanishing act scales the hips to exactly
  zero.
- **Video.** The seats' screen draws `_Udon_VideoTex` and has only ever
  shown its test card.
- **Heights and thresholds** everywhere are first guesses: the ladder's,
  the hammer's speed, the nap's fades, the shuffle's dwell.
- **The face.** A search for other licence-compatible faces found
  candidates and tried none, because the best of them need a download
  from BOOTH that the session could not make. In order: Akane (茜犬) by
  山野重工赤山派閥独立支部, <https://booth.pm/en/items/8861598>, CC0 and
  built on the same SiroinoSotai body, about 220 expression shapes, key
  names unseen; the VRoid AvatarSample D to G models that
  <https://opengameart.org/content/vroid-studio-cc0-models> hosts as CC0,
  41 shapes and no ARKit set; and Sick (しっく) by MITUBA,
  <https://booth.pm/en/items/8664885>, CC0 on the same body with a full
  ARKit set, a poorer match in style and better as a source of shapes.
  Licences are as the pages stated them on 2026-11-16 and want reading
  again at intake.

## Third session: notes from wearing it

The avatar was worn at an event on 2026-11-19, briefly, and the session of
that night and the next morning worked through what was noticed. Most of
it is in the README; this is what does not belong there.

### What changed

- **The model.** The vest's armholes were recut and its weights taken from
  the sweater under it; the speaking shapes hide the teeth; the neck is
  thicker; the boots are closed inside and the legs go down into them. The
  skirt's front hangs from two bones that the thighs carry. The skirt and
  the vest rest on.
- **A second wardrobe**, `cyber`, and with it a variant per wardrobe, an
  emission mask for the atlas, and `cass-quickhack`, the first variant to
  carry a bought asset that is not in the repository.
- **Hands.** A feature that uses a hand as a button now says so, and the
  avatar shows no expression for that hand meanwhile. The portal is aimed
  with a raycast and set down with a fist; the laser's ping no longer
  grins.
- **Modules.** The shape collector's shapes are solids and its gate a
  portcullis skinned between its posts; every sound sits at one loudness,
  six decibels up; the carry seat turns through a pivot held in the world;
  the censor draws only where the avatar has marked the stencil.

### What went wrong

- **The editor stood blocked for a quarter of an hour** behind "The open
  scene(s) have been modified externally". The previous session had put
  the validation scene's file back with `git checkout` after an upload
  saved the build framework's hidden object into it, and the next refresh
  asked what to do. A modal dialog stops the bridge without a word. It
  was answered with "Ignore", which discards nothing, and `CassUpload.Tidy`
  now keeps that object out of the saved scene so the file has no reason
  to be put back.
- **Thickening the neck changed the face.** The step that draws the head's
  neck in works through the neck bone's weights, which reach to the mouth,
  and it also catches everything near the neck opening, which is where the
  inside of the mouth sits. Nobody had noticed because the old radius was
  almost the source's own. The jaw is now drawn in exactly as before and
  only four rings of the stub follow the new radius; the check was a
  vertex-by-vertex comparison of the head against the committed model.
- **Unity and Blender disagree about many-sided faces.** The new armhole
  cut left pentagons and worse. Blender draws them correctly; Unity
  discarded two that crossed themselves (they turned out to be older, the
  neckerchief's corners) and fanned a concave one into a pale patch on the
  vest's back. The generator now triangulates what its cuts leave.
- **The mobile build could not take the new resting outfit whole.** With
  the vest it is about 16,300 triangles against Medium's 15,000, so the
  vest is cut from mobile builds; and the skirt's physics is several times
  the mobile PhysBone limits, so there the skirt is carried by its lifts
  alone. Both are per-platform exceptions in the specs, not accidents of
  what happens to rest hidden.
- **Two sessions edited `garments.py` at once**, one of them a helper
  building the second wardrobe, which at one point restored the file from
  its own copy. Every edit was found afterwards, by looking for each.
- **The model build is not quite repeatable.** A set of faces was handed
  to the triangulator in whatever order the set had, which differs from
  run to run; the vest's triangle count moved by a dozen between builds of
  the same code. That one is sorted now. Others may remain.

### Gotchas, added

- **A PhysBone collider is not enough to keep fast limbs out of cloth.**
  It tests once a frame, and at an event's frame rate a knee crosses a
  chain's thickness between two tests; a hinged chain that is hit off its
  axis is also pushed sideways and snapped back inside. What is certain is
  only what is kinematic: a bone the limb itself turns.
- **`VRCRaycast`** (version 1.1 in SDK 3.10.6) is cast on every viewer's
  client, may not have its own transform or a parent of it as its result,
  reports a miss while disabled, and counts for rank on its own row (PC:
  one is Excellent, four Good; mobile: one and two).
- **A constraint's `SmoothingFactor` is a time in seconds**: it covers 63%
  of what is left every that long, whatever the frame rate. Whether it
  eases an object that its own parent has just moved is not documented,
  which is why the seat's pivot is held in the world.
- **lilToon exposes the stencil as material properties** on both its
  surface and its outline passes, which is all a per-avatar mask needs.
- **A stored agreement survives script reloads** (the SDK keeps it in the
  editor's session state), but it was recorded again after a reload
  anyway.
- **Booth terms differ per asset and are in the archive**, not on the
  page. The ones met so far license the purchaser alone and forbid public
  uploads and use as training data; such an asset is imported locally,
  never read into anything that leaves the machine beyond its file names
  and its terms, and referred to by GUID.

### Open, from this session

Nothing here has run in the client except as noted in the README's
status.

- **The hand lock** rests on parameter drivers that run on every viewer's
  client and on a release rule (the hand relaxes, or 1.2 s pass) that has
  never met a controller.
- **Aiming.** Whether the preview trails the hand, what "the world" means
  to a raycast in a given world, and whether a fist is a usable click on
  each kind of controller. There is no menu button to set down with.
- **The skirt's lifts** take half the thigh's turn on PC and four fifths
  on mobile; both numbers are from pictures of poses. A stride swings the
  front of the skirt with it, which may be too much.
- **The seat** trades a jolt for a turn that takes a second and a half.
- **The censor** on an avatar whose materials do not mark the stencil
  draws nothing, and anything else that marks the same bit is pixelated
  where it shows through the outline.
- **The cyber wardrobe** was judged from renders alone: the collar comes a
  centimetre through the vest's neck edge with the arms raised, and the
  tail passes through the back of the skirt, as it does through the
  gingham one.
- **Whose licence.** The bought prop was a gift. Its terms license the
  purchaser alone, so the upload is only in order if it was given through
  the shop's own gifting, or bought on the wearer's account.

## Fourth session: the backlog

Written on 2026-11-25, during one unattended session that took a written
backlog and worked through it: the outfit menu, a way of being away,
finger poses, a package about contacts, fewer variants, and, handed to
helpers running beside it, a second avatar's model and a world. The
README's Status section says what was uploaded and what has been seen.

### What was added

- **The Outfit menu** offers no switch that could leave the body bare
  where it has nothing to wear (`TileLayout.Offered`), each switch has an
  icon of its own, and the hat rests off.
- **A shader of the avatar's own**: lilToon with three hooks, as a lilToon
  custom shader in `net.wirenook.assets`. It can corrupt the mesh, draw an
  error screen on one UV tile, and unfold signs: flat artwork inside the
  avatar's mesh that faces each viewer.
- **Being away** is a crash (`Wirenook Away`, party-tricks): the body
  locks, the mesh glitches, the eyes go to error screens, a window reading
  AFK stands beside the avatar, a device comes unplugged. A helper program
  mutes the microphone over OSC, since an avatar cannot.
- **Finger poses** for whatever a hand holds, from a description on the
  grip, as a step of the build.
- **`net.wirenook.contacts`**, an eighth package: reactions to VRChat's
  standard contact tags, a tester that emits each and launches things, a
  shield that burns, targets.
- **Nine variants where there were twelve**, by a rule about what a
  variant carries; one audio source shared between features.
- **`net.wirenook.bot`**, a second avatar on the pipeline: a low-poly
  robot whose face is sprites behind shape keys, standing on a root
  prefab of its own and carrying cass's features unchanged.
- **`net.wirenook.skill-checks`**, a ninth package, written twice over:
  rules with no engine in them, UdonSharp behaviours for worlds, and a
  generator that builds the same checks into an avatar's animator. Its
  avatar demo is a campfire.
- **`modules/wirenook-world`**, the wirenook.net world, as a Unity project
  that is generated, played in ClientSim and exported without a person in
  the editor. Its own `docs/PIPELINE.md` is its post-mortem.
- **Packages for both targets.** `skill-checks` was written that way and
  `shape-collector` was made so afterwards: each side in an assembly
  fenced by version defines, the world side of the shape collector being
  the course the world used to build inline.
- **One-piece props** (`OnePieceProp`, and `_WirenookParts` in the
  shader): a prop left in the world as one mesh whose parts the material
  grows from a point, for an avatar with no slots to spare.
- **Tools that run an animator in the editor**: `LayerProbe`,
  `FeaturePlay`, and `AvatarCheckTrial`, which holds an avatar's check
  against the world's rules.

### What went wrong

| What happened | Cause | What changed |
| --- | --- | --- |
| The eye screens were plain blue, twice | First the picture was fitted to the eye's patch of the atlas, but an eye is seven discs laid over each other on different patches; then to the whole iris, most of which is under the lids | Where a vertex is on its screen is written into a UV set at import, from where the vertex is on the face, and the picture spans the middle of the eye |
| Body parts would have been drawn as signs | A mesh with no fourth UV set is given a lower one in its place, by Avatar Optimizer when it merges meshes and by the graphics API when it draws; the lower sets hold tile numbers, which read as sign numbers | A sign's number is stored negative, which no other set ever is. Found by a preview that listed sign numbers nobody had made |
| The refresh script waited five minutes and gave up, three times | It type-checks every module before refreshing, and the world had appeared under `modules/` with code this project cannot compile; then the fix read package paths that ended in a carriage return; then a `sed` meant to strip that wrote the carriage return into the script | It checks the packages `Packages/manifest.json` names. Python on Windows ends lines with CRLF, and a shell `read` keeps the CR |
| Scripted edits half-applied | A script that edits several files in turn and fails on the third has changed two | The edit helper asserts that each fragment occurs once before replacing; a file is written only after all its edits succeed. Worth doing for the set of files too |
| A dart's flight lasted a second | One curve, one second long, reused in clips meant to be an eighth of a second; a clip is as long as its longest curve | Each clip makes its own. `FxProbe.Clips` prints clip lengths, which is how it was seen |
| The shield splashed on load | The first state added to a layer is its default, and the washed state was added first | Read the layer list of a built avatar (`FxProbe.Layers`): the first name after each layer is where it starts |
| `cass-contacts` came out Poor | Seventeen material slots, one over Medium: every mesh left standing in the world has slots of its own | The moving target's burst, a mesh for itself, was dropped |
| VRChat's validation refused the robot: "please map: Chest" | Unity had made the humanoid avatar from a guess of its own, taking the projected ears for eyes and skipping the chest, although the importer was handed every bone by name on each import and said nothing | The description is saved with the model's import settings, rest poses included (given names alone there, Unity refuses outright, which at least it says). `RigProbe` prints what Unity mapped; building the avatar by hand with `AvatarBuilder` showed the names were never the problem |
| The robot ranked Medium with five skinned meshes | Its root prefab had no optimiser on it, so nothing merged; and once it had, props had nowhere to go, because the whole avatar was one mesh with blendshapes and the optimiser keeps such a mesh apart | The face became a mesh of its own. The first diagnosis (split the mesh) was right and was acted on before the larger cause (no optimiser) was found; the rank did not move until both were |
| cass's build step ran on the robot | A build plugin runs on every avatar in the project; it looked for cass's bones and hid cass's tiles on the robot's materials | It asks whether the avatar wears cass's model first |
| The editor spent ten minutes switching platforms nobody asked for | `cass.sh platform <x>` switches; the platform a build should pretend to is an argument to `verify`. A loop meant as the second did the first, three times | Nothing. It is in the usage text |
| The campfire took the robot from Good to Medium | Five parts as rigid meshes are five material slots | One mesh, with the parts folded into it and unfolded by the shader |
| Every picture of the marshmallow showed the first frame | Unity skins a mesh once a frame, and a script that steps an animator and takes eight pictures does it all within one | `forceMatrixRecalculationPerRender` on the meshes being pictured. The numbers the same run printed were right, which is what said the pictures were wrong |
| A helper's batch Unity wrote `.meta` files into a module this editor owns | It was pointed at the shared assets package to see whether a world project could use it | A package folder has one editor that writes its metas. Helpers were told to import only what they own |

### Gotchas, added

- **A layer at weight zero is a pass-through that needs no argument.**
  The hand poses, the shuffle's switch and the nap before them all work
  by holding a layer at no weight and raising it with a layer-weight
  control. Whether a state that animates nothing is one too is less
  settled than the second session's note says: `LayerProbe`, which runs
  the FX controller in Unity's own animator, shows the left hand's
  expression surviving while the right hand's layer, which comes after it
  and animates the same shapes, sits in its empty neutral state.
- **Signs and screens live in UV sets no one else uses**, and only as long
  as the optimiser keeps them: it does for a shader it does not know by
  name. `cass.sh bundle` shows which channels reached the bundle.
- **lilToon's custom shader containers** (`.lilcontainer`) import through
  lilToon's own importer; the included file with the property block has
  to come before lilToon's common code and functions after it, which is
  why there are two files.
- **VRChat writes a bool per tag for a contact receiver**
  (`advancedParameters` = collision tags), which makes one receiver do for
  a dozen traits. Untried in the client.
- **`VRCApi.CreateAvatarRecord` reserves an id** without an upload, which
  is what lets the rights agreement be recorded for a variant that has
  never been uploaded.
- **Material slots are counted per renderer**, not per material: ten
  things left in the world wearing one material are ten slots.
- **A state's speed can come from a parameter, and below zero the clip
  runs backwards.** With parameters that clips themselves animate, that
  is a number an animator keeps and changes at a rate: `skill-checks`'
  avatar side is built on it. Each hand-over (a sum, a decision, a rate)
  costs a frame.
- **An animator evaluated in the editor leaves a humanoid sunk through
  the floor** when nothing in the controller animates the body. Aim
  cameras by where things are afterwards, not where the prefab had them.
- **Avatar Optimizer folds chains of objects into one and joins their
  names with dollar signs.** A built avatar's objects are found by a
  piece of their name.
- **An assembly that needs another SDK** is fenced with a version define
  and a define constraint; `scripts/compile-check.py` now reads those,
  so a package that serves worlds and avatars type-checks here.

### Open, from this session

Everything below builds, verifies and was rendered in the editor where
there was something to render. None of it has run in the client.

- **The body lock.** Whether the pose holds against VRChat's own AFK
  handling, and how it feels to come back into in a headset.
- **The glitch** as others see it: how violent, how far the spikes reach
  in a crowd. One number each in `custom_insert.hlsl`.
- **The sign** in a headset, in mirrors and through cameras.
- **Finger poses** against real finger tracking; the thumb.
- **Every contact**: the reactions, the tester's heads and shots, the
  hopper, the shield, the targets.
- **The mic helper** against a running client.
- **Shared audio**: two cues cutting each other off, and whether that is
  ever noticed.
- **The robot**: everything about wearing it, its own way of moving
  included (added on 2026-11-26; see the README).
- **Checks on an avatar**: that VRChat writes a receiver's per-tag values
  into parameters declared as floats, and still does for a receiver that
  reports proximity. If it does not, the Senses layer needs a bool-to-
  float layer per tag, and nothing else changes.
- **The world**: a second player, a late joiner, pedestals, Quest, and
  its upload.
- **cass's two hand layers.** `LayerProbe` says the left hand's
  expression survives the right hand's idle layer. The robot was built
  with one layer for both hands before that was known, and a change that
  gives cass the same (`GestureLayers`) was written and not applied.

## Fifth session: three ways of being away, and the shuffle with guests

What was asked: keep the nap, the crash and the vanishing as three ways of
being away, one per kind of avatar, with an AFK switch on every one; and
put the robot and the cyber clothes into the outfit shuffle, saying what
that costs.

### What was added

- **`afk` in `variants.json`** (`nap`, `crash`, `vanish`), and the two
  markers in `net.wirenook.assets` that let a variant differ from the one
  it extends (`WirenookAfk` on a feature, `WirenookAfkChoice` on an
  avatar). `Wirenook Away (Vanish)` in party-tricks; the nap learned the
  menu's switch and says it is asleep; `Wirenook Away (Lite)` is gone.
- **`cass-shuffle`**, back from `deprecated` on its old avatar id, with
  `Cass Outfit Shuffle (Guests)`; `WirenookReplaces`; `CassShuffle` taken
  apart into public pieces.
- Harness: `FeaturePlay` learned `pose`, `layer` and `read @Object`;
  `BundleSize`, `ShuffleProbe`.

### What went wrong

| What happened | Why | What it cost |
| --- | --- | --- |
| The vanishing act did not hide the body in `FeaturePlay`. | It hides by scaling the hips, and the editor's animator does not apply a scale curve to a humanoid's own bone. | A detour to read the layer back from the build; the hiding itself is still unseen. |
| The robot was planned to ride cass's bones from where its own stood, scaled up by 1.4 to bring the hips together. | Modular Avatar's Merge Armature merges bones by name wherever they stand, so the robot's bones became hers and the scale did nothing but enlarge the ears and push the bounds to Medium. | One rebuild. The result is better than the plan: the pieces turn at her joints. |
| The robot's locomotion was re-baked (13 MB of controller) by a change to the nap. | Its record of what it was baked from covers the whole locomotion package. | The bake was the same but for object ids; the committed one was kept and only the record updated. |
| The first idea for the cyber garments was a build step binding bones by name. | A nested model with Merge Armature does the same with no code, because the two skeletons are the same. | Nothing; noted because the build step would have been one more thing to keep. |

### Gotchas, added

- **A layer that must sometimes write nothing cannot be a state of a
  Write Defaults layer.** The robot roll has to hide the tiles no outfit
  touches (head, hands, eyes). Writing them from the outfit layer would
  have that layer own the eyes' tiles in every outfit, over the gesture
  that changes them. They are written by a layer of their own with one
  state, and the switch layer gives it weight only for that roll.
- **Parameter drivers and layer controls do not run in the editor.**
  `FeaturePlay` stands in for them (`Name=value`, `layer Name=weight`),
  which shows what the animator does once they have run and says nothing
  about whether they do. `ShuffleProbe.LayerControls` at least says which
  layer an index landed on after Modular Avatar moved it.
- **Material property animation is per renderer, not per material.**
  Hiding cass's "always" tile hides whatever else the build put in her
  mesh on that tile. There is no hiding her head without her hammer.
- **Triangles are the limit that does not bend.** Skinned meshes and
  slots take an avatar from Good to Medium; 70,000 triangles takes it to
  Very Poor in one step. The cyber garments went in as the low-polygon
  ones for that reason alone.

### Open, from this session

- Nothing here has run in the client, as before. In particular: the
  parameter driver that vanishes an avatar while away; the nap taking the
  body from tracking on the menu's switch; the layer controls that give
  the shuffle its weight; the roll itself, which rests on a contact.
- How the robot roll looks in motion, and whether three rolls in twenty
  is the right share.
- The low-polygon cyber garments over the full body, up close.

### The same session, outside the avatar

- **Two packages were folded away.** `skill-checks` went into `contacts`
  whole. `shape-collector` went in two halves: the avatar's game into
  `party-tricks`, the world's course into `contacts`. The second was
  split that way so that `party-tricks` could stay an avatar package
  with its dependencies declared; a package for both targets can declare
  neither SDK, and one such package is enough.
- **Everything was merged to `main`, pushed and released**: 0.2.0 for
  what already had a 0.1.0, 0.1.0 for `contacts`, and the VPM listing at
  wirenook.net now carries them. The robot went public.
- **The world got VRC Light Volumes**, baked headless, after its owner
  pointed at a world of theirs where that had been done.

Gotchas from that:

- **Copying a package's files into another package while Unity can see
  both gives the copies new ids.** Unity resolves the clash by rewriting
  the newcomers' `.meta` files, and every reference to them is then
  wrong. Move the files instead of copying them, or take the old package
  out of the manifest and have the package manager resolve
  (`UnityEditor.PackageManager.Client.Resolve`, which a plain refresh
  does not do) before the copies arrive.
- **A release that is immutable takes no files once it is published.**
  The release job now runs on a `v*` tag and makes the release with its
  files in one step (`gh release create` uploads to a draft and then
  publishes). Making the release by hand first is what left this
  repository's v0.1.0 empty for good.
- **A script written on Windows is not executable in git** until
  `git update-index --chmod=+x` says so, and CI's first step fails with
  exit code 126. `contacts` was made on this machine and had that.
- **GitHub Pages: deploy from a job of its own.** Deploying in the job
  that uploaded the artifact began to fail with "no artifacts named
  github-pages" on the listing, twice running.
- **Batch renders do not see reflection probes** until
  `ReflectionProbe.UpdateCachedState()` is called; the world's chrome
  balls were black in stills over a scene that was right.
- **The rights agreement is kept per avatar id and per editor session,
  and an id that turns up mid-session has none.** `cass-shuffle` came
  back that afternoon; its upload put up the SDK's window, and the
  upload run sat behind it for six hours, every later command timing
  out in turn. `CASS_UNATTENDED=1` now makes `upload` ask first and
  pass such a variant over. A request the bridge never got to is still
  in `Temp/UnityBridge/in` when the editor comes back, and runs then
  unless it is deleted first.

Open: the `VPM_DISPATCH_TOKEN` secret, which only the account's owner can
make; until then a release does not rebuild the listing by itself.

### The same session: a third avatar

- **`net.wirenook.meta-avatar`**, the hooded game master (`meta`): one
  mesh, one material, no face, Excellent on PC, Android and iOS. Its
  humanoid head carries nothing and the hood is on a twin bone, so that
  later variants can send the head, and the voice with it, away.
- **The signature colour**, a convention in `net.wirenook.assets`: one
  synced float, one material property, a mask, and Toon Standard's hue
  shift standing in on mobile.

Gotchas from that:

- **A package folder must not end in `.meta`.** The package was
  `net.wirenook.meta` for an hour. It imported and built, and Unity
  warned on every refresh that the meta file `Packages/net.wirenook.meta`
  had lost its asset `Packages/net.wirenook`.
- **Avatar Optimizer's MMD world compatibility keeps `Body` apart.** With
  it on, the nap's Zs stayed a second skinned mesh and the avatar ranked
  Good. With it off they merge, into an object the optimiser names
  itself, so the check for a mesh called `Body` now asks only where there
  is a face to keep.
- **`scripts/test.sh`, `check-meta.sh` and `check-manifests.py` read what
  git tracks.** New files pass unseen until they are added to the index.
- **VRChat's mobile Toon Standard takes a glow's colour from its own
  texture**, not from the surface as lilToon can. With a white-on-black
  glow mask as that texture and the painted colour as the glow's colour,
  the masked hue shift turns the glow along with the paint.
- **Material curves on a stand-in were spread to skinned and static
  meshes only.** Every kind of renderer is given them now, so a trail or
  a particle system whose shader declares the property follows it.

Open: the avatar has not been in a client. Unknown there: whether the
rotation constraint keeps the hood on the head without lag, whether
`VRCHeadChop` at scale 0 on a bone that is not under `Head` hides the
hood from its wearer, how the cuffs' physics hang, and whether a synced
float turns the hue smoothly for other people.

### The same session: a kit for running a scene

- **`meta-dm`**, and under it the game master's kit of
  `net.wirenook.adventure-tools`: dice, a pause, zone markers, a pointer,
  a portal, a skeleton key and a second set of notices, as one prefab
  built from a list of tools that share a stage (one anchor bus), a
  pointer and two meshes made in code. Medium on every platform, 160
  synced bits.
- **The anchor bus reads a newly placed slot out ahead of its round**, and
  says on the wearer's client where a placement has got to, so that a
  feature can wait to show a thing until everyone can know where it
  stands.
- **`WirenookApart`**, for renderers that are not part of the wearer's
  figure.

Gotchas from that:

- **A prefab that is edited in place is found as the last build left
  it.** Bones that a layer scales rest at the scale its first state
  holds, which is usually nought, and a mesh bound to a bone of no size
  comes out as numbers that are not numbers. Put every bone back where it
  rests before binding (`GameMasterBuild.Bone`).
- **A renderer's root bone must not be of no size either.** Skinning is
  done in the root bone's space. The kit's bounds rest at a ten-thousandth
  of their size, not at nought.
- **A direct blend tree adds.** Two children that animate one property
  give it the sum of their values times their weights. That is how the
  dice show a total with no state per total, and how nineteen pips each
  follow a parameter of their own in one layer. Checked in the editor's
  animator for every pair of two d20.
- **A clip read at a parameter draws a table.** Curves with stepped keys,
  played at a motion time, make one state do for forty-one numbers.
- **Avatar Optimizer removes a blendshape whose every curve is one
  constant** and bakes the result in. The tens of a d20 never have their
  top-left stroke; nine shapes went that way and the boards are right.
- **Marks that a build strips cannot be asked for afterwards.** The check
  that the invisible switch reaches every renderer runs on the built
  avatar; which renderers stood apart is remembered by the build step
  that read the marks.
- **A stencil increment counts in the whole byte.** With a write mask on
  high bits it never shows. Inverting one bit counts parity instead, in
  any bit, and leaves the rest of the buffer alone.
- **A PC-only object takes its children with it.** Shapes that every
  platform draws were skinned to bones under one, which a mobile build
  would have removed from under the mesh.

Open: none of it has been in a client, and the adventure-tools README
lists what to try first. The megaphone was set aside by its owner. The
seat is one, where several were asked for.

### The same session: one module's game master

The last item of the list: a game master made over for one adventure,
`meta-dm-crypt`, with six kinds of thing to set down (zones of an
element, a danger zone, a barricade, a chest and its key, a pendulum, a
rift), a course that is laid out behind the scenes and made live at
once, and a start on spending fewer synced bits.

- **The bits were saved by time-division, on a channel that already
  took turns.** The anchor bus reads each thing's place out in turn; it
  now reads a byte out beside it. Fifteen sizes and headings cost eight
  bits, not 120, and `meta-dm` itself went from 160 to 136. What it
  costs is in world-sync's README: a second or two before other people
  have a change, a round before a late arrival has anything, and a
  dial that is followed in steps. A value that changes jumps the queue;
  noticing that it has changed took a blend tree that subtracts, since
  an animator cannot compare two parameters.
- **The kit needed four small things to be made over**: a value and a
  "rehearsed" mark on what a tool asks the stage for, a feature id and a
  list of what it replaces, and a colour of its own on the volume
  shader. Everything else the crypt is built from was already public.

Gotchas from that:

- **A listener that copies once can be a step of the grid out.** With
  six things nothing showed; with fifteen, a client that eases synced
  floats had one slot 3.4 cm off where 3.1 is allowed, because the
  check's places came round in a new order. The listener now copies a
  second time while the number is still up.
- **Time a thing from before the button is pressed.** The danger zone
  seemed to warn for 1.84 s and not 2: the stopwatch was started after
  the press had already reached the viewer.
- **A kit's declared parameters are not all in its controller.** The
  notices it carries have an animator of their own; a check that copies
  "every synced parameter" across has to ask the controller which it
  holds.
- **Someone else's copy of a synced check drains.** Only the wearer's
  client completes a check that spends a bit on being done; a preview
  played as a stranger showed the key coming back.
- **A window on somewhere else has to hide what is on this side of
  it.** Drawing the far side wherever the stencil is marked also draws
  whatever of it lies between the viewer and the window. The window
  writes its own depth and the far side is drawn only where it is
  farther than that.
- **A far sky is shaded by direction, not position.** It then does not
  slide as the viewer moves, which is all "far away" is; the rocks that
  do slide are real geometry.
- **A contact is three metres of radius at most**, after scaling. The
  zones that carry a trait stop there, and the abstract ones, which
  carry nothing, go to sixteen.
- **A star field by cells of direction needs small cells.** At 26 to
  the unit a "star" was a square a hand wide.
- **The rank of a demonstration is set by what it adds to.** The crypt's
  nine contacts are Poor only on top of the skeleton key's twenty.

Open: none of it has been in a client; the README lists the two minutes
that would settle each point. The pieces have no heading but a dial.
Overlapping zones of an element and plain zones cancel each other's
tint, as plain zones do.

### Giving new variants their avatar ids

- **A variant inherits its parent's avatar id until it has one of its
  own**, like any other property of a prefab variant. Reserving ids for
  a family in one go gave the parent an id and then found that every
  child "already had one": the parent's. `CassPrefabs.SeparateBlueprints`
  clears inherited ids; run it after each id is written, parents first,
  and once more before a grandchild.
- **`CASS_UNATTENDED=1` held for a whole run**: thirty-seven uploads with
  nobody there, none waiting behind a window.

### The same session: an afternoon before a demo

The owner read the report from the road and asked for fixes, the world on
VRChat and the avatars public, all before six that evening. Five hours
were allowed and three were used.

- **The mantle** half-followed the upper arm (55 % at most), and cloth
  that half-follows an arm stays put while the arm turns under it. It is
  now a bib on the chest and a cap on each upper arm, drawn as worn and
  stored in the T-pose. `meta_validate.py` poses the arms eleven ways and
  fails on a sleeve face crossing a mantle face; the old model fails
  seven of them.
- **The pendulum is in step.** A synced parameter cannot be animated, but
  a driver on a layer that runs only for the wearer can flip a synced
  bool. It flips at each end of the swing; every client swings across on
  the flip and waits at the end, so lateness is spent out of the wait and
  not carried forward.
- **The world went up from the avatar project's editor.** The world
  project only ever runs in batch mode and nobody is signed in there; the
  avatar editor is signed in and has `VRCApi`, which is all the Worlds
  SDK's builder uses after a build. `VRCApi` labels what it sends with
  the editor's own platform, so the Android and iOS bundles go through a
  copy of its two requests that names the platform
  (`WorldUpload.UpdateBundleFor`), with no platform switch. A world's
  first upload has to be for the editor's platform.
- **Publishing a world is a call of its own** (`VRCApi.PublishWorld`),
  allowed about once a week. A fork that only had the owner's "World:
  Public" relayed to it was refused the call; the main conversation,
  where the owner said it, was not. A relayed permission is not the
  permission.
- **A world's audio source without a VRC Spatial Audio Source gets one**,
  with ten decibels of gain and forty metres of range. Every source in
  the world now carries its own with a gain of nought.
- **A sky material shared a file name with a palette colour** and had
  been a flat Standard material since it was made. Nobody saw: the stills
  had a sky-coloured background.
- **A short loop is heard as a loop.** The night's crickets are one
  ten-second recording at three speeds on three sources, so the mixture
  takes minutes to come round.
- **The release script was given `CassidyPrather/assets` for
  `wirenook-assets`** and reported "CI on main: none" with exit code 0.
  It had pushed to the right place, since git goes by the remote, and
  looked for runs in the wrong one. Read the remote; do not type the name.
- **The bridge once threw `PermissionError` reading its answer file while
  the upload it was answering for had succeeded.** After a `Send` that
  errors, ask `scripts/world.sh live` before sending again.
- **Recorded sounds were chosen by name and measurement**, and levelled
  to the synthesised ones they replaced with a limiter. Nobody has heard
  them.

Open: none of the afternoon has been in a client either. The yard west
of the dungeon is where the crypt's pieces fit (a beam for the pendulum,
a gap for the barricade, a plinth, a ledge, a dark bay); a test holds
its sizes to the crypt's, read from `CryptPieces.cs` by hand, so a
change there needs the test's numbers changed with it.

### The same session: the first evening in a client

The owner wore the avatars at the weekly gathering. Some people could not
see them at all, and switching invisible on and off again hid them from
more.

- **An animator that switches off every renderer it has cannot switch
  them on again.** VRChat does not run a remote avatar's animator while
  none of its renderers is in view, and a renderer that is switched off
  is never in view. The invisible switch did exactly that, and so did the
  second of not being drawn that every avatar started with: whoever was
  looking at the wearer as the avatar loaded never saw it. This is the
  kind of fault no check in the editor finds, because the editor's
  animator always runs. Every build now has one renderer that is never
  switched off (`WirenookRenderers.KeepAwake`), and `CassChecks.Unseen`
  fails a build in which every renderer can be.
- **A renderer costs a material slot, and VRChat counts a slot for each
  part of a mesh, not for each material.** A `MeshRenderer` with no
  materials still counted one; a mesh with no triangles at all counts
  none. Mobile builds use that, since one slot there is a whole rank. PC
  builds use a real, sub-pixel triangle, because that was the version
  seen to work, at the price of a rank on the three variants that sat on
  a slot limit. Whether the slot-free one keeps the animator running is
  still to be seen in a headset.
- **`upload` does not hold a variant to its `worstRank`; `verify` does.**
  The fix went up without a verify in between and took three variants
  down a rank unnoticed until the numbers were read afterwards.
- **The rights agreements were gone by the evening**: the editor's
  session had changed, and every id needed its agreement recorded again.
- **A new variant gets its id from `CassUpload.Reserve <slug>`** before
  its first upload, so the agreement can be recorded for it.

### The next morning: hiding without switching off

The owner's answer to the keep-awake renderer: "I believe after the
reuploads, invisibility just didn't toggle on at all", on the avatars
that carry the plain switch, while presence on `meta-dm` "seems to work".

- **The uploaded bundle hides in the editor.** Its own FX controller,
  played on its own objects (`PresenceDump.PlayLatestBundle`), takes
  every renderer but the keep-awake one off for a stranger and gives
  them back. So the fault is in something only a client does, and it is
  not known which. Both paths end in the same layer; `meta-dm`'s is
  driven by a per-client float and the others' by a synced bool and
  `IsLocal`, and `meta-probe` now has a lamp for each of those alone.
- **An animator that culls writes nothing**, in the editor as in a
  client. Played with its own `CullUpdateTransforms` and no camera, the
  uploaded bundle's animator walked into "Not drawn" and left every
  renderer on. Tools that play a built avatar set `AlwaysAnimate`.
- **Hide by material, never by switch.** Switching a renderer off is the
  one way of hiding that can stop the animator that would undo it. The
  switch's clips now say how the figure is drawn (`WN/Drawn`), and after
  the optimiser the build gives every slot either the renderer's own
  material or `nothing`. Before the optimiser they still switch, so that
  it merges what it would. No renderer, no slot, no rank.
- **A switch nobody can see working looks broken.** The wearer's own
  client always drew them, so "it did not toggle" and "it toggled and I
  could not tell" were the same experience. The wearer now sees themself
  as a spectre while it is on.

### The same day: the second round of notes

The owner tested the invisible switch on desktop and found it working:
the spectre was what told them. They thought the failure the morning
answered may have been half that a switch with nothing to show for it
looks broken. Then a second list: settle the game master's roles, drop
the base avatar, replace every synthesised sound, a dozen smaller fixes
to the models, collider speed for the staff, and, once those were done,
the world. Five forks took the avatar work in parallel on the one
editor, and a sixth the tragedian's kit when the owner added four asks
from the staff.

- **Two roles, and "director" is gone.** The tragedian is the whole kit,
  for anyone behind the scenes (the full kit was never meant to be one
  person's); the audience watches, sees itself, and is not seen by
  players. Tragedians choose to see the audience (on) and to be seen by
  it (off). Every `meta` variant but the probe loads hidden. The ids
  moved with the jobs, not the names: `meta-tragedian` is the old
  director's id and `meta-audience` the old tragedian's, so a saved
  avatar keeps doing the job it did.
- **A base is not an upload.** The owner deleted `meta` on VRChat. It is
  still what four variants extend, so it became `"base": true`: built and
  checked, refused by upload, publish and reserve, skipped by
  `cass.sh upload`, and given no pedestal.
- **Which side a viewer is on is now read from beacons.** Each presence
  avatar has two beacons that exist only on its wearer's own client, and
  two proximity receivers at the world's origin; a beacon's distance
  from the origin is the wearer's role and settings. On any one client
  the only beacons are that client's own, so every presence avatar there
  reads what its viewer is. Nothing in the editor can show that a
  receiver reads another avatar's local-only object; that is the first
  thing a client has to confirm.
- **The cues had never drawn.** The signals' shapes, and the new eye and
  ear, were built with their bones already scaled to nothing, which puts
  every vertex on one point: a mesh that is there, ranked and counted,
  and invisible. Built at full size and scaled down afterwards, they
  draw. The check that played the cues looked at the animator, not at
  the pixels; the pictures now come from the built avatar.
- **The eye and the ear** over each presence wearer say whether they see
  and hear you, in three answers, because one is honestly unknowable: a
  client cannot know whom someone else chose, so "if they chose you" is
  orange, not a guess. They come from the same model as the rule and are
  held to it for all 240 pairs.
- **Block obnoxious effects** is for staff who want to take the edge off
  someone else's flashing effects without a medical claim. It copies the
  screen after the opaque world and the sky, and lays that copy, darkened
  and greyed, over the view last of all, fading in over 1.5 s. What it
  cannot reach is written down beside it: shaders drawn last after it,
  camera post-processing, blocked shaders, mobile. The owner will test it
  before handing it to staff.
- **The pause did not darken from inside, in a client, and does in the
  editor.** Built and played as a stranger inside the ring, the avatar
  darkens everything outside it, invisible or not. Nothing was changed
  without a cause; the three suspects (blocked shaders, an avatar scaled
  past the dial's radius, a stencil bit set across the screen) and the
  test that tells them apart are in the README's status.
- **A check that switches everything on finds a problem that is not
  there.** With every `meta` variant resting hidden, the check's measuring
  copy switched on every renderer, the table's cards included, and then
  found they rested differently from how the animator starts. It now
  leaves alone what is marked apart from the figure, and those cards are
  so marked, so players see a hidden tragedian's notices.
- **Dash is the collider bug on purpose.** The owner judged it needed for
  parity with the avatars the staff already use, knowing VRChat may fix
  it. A sustained push restarts itself, because being pushed is moving;
  so a dash starts on a jump, or while a button is held, and ends on its
  own. Only the wearer's copy is ever solid.
- **Every sound is a recording, chosen by ear by nobody.** Kenney's packs
  on the local mirror covered most; it had no water, air or ice, and
  OpenGameArt's CC0 recordings filled those. Each was picked by its name,
  the shape of its pitch and its loudness. Sites whose terms forbid
  passing the files on (Pixabay, Sonniss, the BBC) were left alone,
  because the sources live in the repository.
- **The robot's walk is stamped with every locomotion source file**, so
  adding `DashBuild.cs` made it look stale and a rebuild re-baked it:
  about 430,000 changed lines of controller with nothing in it changed.
  The stamp should count only what the bake reads.
- **Forks on one editor step on each other's generated files.** One fork
  ran the adventure-tools rebuild while another's code was half done,
  and the second had to regenerate everything from its finished code.
  The lock serialises the editor, not the meaning of what it writes.

Then the world, rebuilt the same day from a layout boxed out first by a
fork that only designed:

- **The first z-fighting fix only checked geometry,** and the owner still
  saw flicker in the avatar hall and at the range. Faces that are
  separate in the model can still share depth at a distance. The new
  `WorldFlicker` renders 67 to 84 views at shifted near planes and
  compares them; it found 94 fights, among them the lab's grid one lift
  step over a paved floor and the plaza's paving level with every path.
  It finds none now and runs in `world.sh check`. Look, do not only
  measure.
- **Seams and overflowing text** were the same kind of fault: nothing
  measured them. Signs, booths and pedestal bases are rebuilt without
  seams, and every text is measured and fitted to its box.
- **The sky** is a seamless procedural night with far hills and ten CC0
  KayKit clouds. The reference camera's near plane went to 0.05 m, so
  hands closer than 5 cm clip; whether that is too near is for a client.
- **The Avatar Hall** took the pedestals off the plaza: nine bays and
  sixteen pedestals, a feature table generated from the build reports
  (`CassFeatures.Write`, `tools/thumbnail/features.py`,
  `world.sh features`), twenty menu boards from `Spec/tutorials.json`,
  the presence diagram, a slow fountain for Block obnoxious effects, a
  long walk for Dash and a pillar for flight.
- **The Stanford bunny** on the plaza is the one asset that is not CC0:
  free non-commercial use with credit, given on a plaque.
- **A tool that can be carried anywhere solves everything.** The tools
  now live in places that suit them and go home after 120 seconds alone,
  and the dungeon hears tags only from the world's own objects
  (`WorldOnlyTags`, `contacts` 0.1.3), so an avatar's tester cannot
  solve it. Only the mallet breaks the wall.
- **The grill** went to a hidden clearing at (62, -58). Every world sound
  is a CC0 recording.

Open: nothing from the afternoon has been in a client. In order of what
the rest rests on: the beacons; the eye and ear in a headset; the pause's
dark from inside; Block obnoxious effects against a real effect, in a
mirror and a headset; Dash, and a wall at full speed; the sounds, by ear;
the robot's ears; the flames. In the world: an avatar's tester failing in
the dungeon, two receivers on one object, the lab's exit trigger, Respawn
for everyone, and whether the boards read from where people stand.

### The same day: notes from a session in a client

The eye and the ear worked between wearers. The rest of the session's
notes, and what each turned out to be:

- **The wearer did not see their own effect blocker.** For the wearer's
  own avatar, VRChat bounds a skinned mesh by where its vertices are and
  not by the bounds it was built with. All of the cover's corners sat on
  one point at the chest, below the wearer's view, so their own client
  never drew it. One invisible triangle now reaches 26 m out. (The same
  is likely of anything drawn from one point; worth remembering.)
- **The blocker put out the pause.** The cover lays a copy of the screen
  taken before the pause's dark over everything, dark included. The
  pause now marks what it darkens in the stencil buffer and the cover
  leaves those pixels, and the cards. Zones are drawn before the copy, so
  the blocker greys them rather than hiding them.
- **The pause was easy to miss.** A band of light round the ring at waist
  height, which Android and iOS draw too, a larger card that stays ten
  seconds, and the loudest sound VRChat lets an avatar play.
- **The button** moved from in front of the chest to over the aiming
  wrist, level whichever way the hand turns.
- **"Rotation does not take"** found no fault in the code or the checks:
  everything that could be set down was round. The door is now a ring on
  edge with an arrow through it, the way out has an arrow, and travellers
  arrive facing it.
- **The portal kept people.** Its station switches off for a quarter of a
  second every two seconds, which lets anyone in it go.
- **The key's contacts shrank** with the key as it popped in and out, and
  with a hidden tragedian's whole figure on players' clients. They sit at
  full size on the grip now and are switched on and off.
- **The contact tool's contacts stayed on when it was put away.** A
  contact scaled to nothing is a point, and a point inside a receiver
  touches it. Every prop's contacts are switched off with the prop now,
  and each shot's only while it flies.
- **A zone flickering at a distance** did not reproduce in the editor at
  any distance up to 120 m. A zone is part of the tragedian's avatar, so
  a viewer's avatar culling distance or impostors would do it.
- **Whisper and Appear silenced a tragedian for the audience.** That was
  the rule as written; the audience now hears whatever the chosen hear.
- **Cut**: presence's signals and the affliction tracker with its
  afflicting hand, as more than a scene needed. They are in the history
  of adventure-tools before `204f537`.
- **The world**: the test rooms' signs lost their captions, and the
  pedestals could not be clicked. An Udon world's pedestal only shows
  its avatar; the SDK's sample adds a collider and a program that
  changes the player into it. Every pedestal has both now.

### 2026-12-06: a night of notes, worked through unattended

Twelve notes from an evening in a client, taken while their owner slept,
with leave to commit, push and upload. What each turned out to be:

- **A chest set down was not there for someone who loaded late.** Two
  things had to hold for a late arrival to be shown anything and both
  were wrong: the placer's bounds waited for the animator to grow them,
  and a client does not run an animator none of whose renderers is in
  view, so far from the world's origin it never ran; and the round read
  out every slot in turn, so what was out could be a whole turn away.
  The bounds are whole from the moment the avatar loads, and the round
  reads out only what is on show. The cause is a reading of the symptom,
  not a reproduction (`modules/world-sync`'s README says which half is
  certain).
- **"Gate left" stood off the spot it was aimed at, and the gate was
  jagged.** The posts turned with the hand; the lattice between two of
  them only lies straight while both are turned alike. Posts keep the
  world's axes now (`Hold(..., upright: true)`).
- **The stepladder** stands under the lower foot, and under the hips of
  someone sitting with trackers on. The first build of it read fourteen
  local contacts where it had read two, and the three variants that
  carry it beside other contacts failed their Android and iOS checks
  with twenty-six, where past sixteen every dynamic is taken off. That
  was found by the full verification at the end of the night, hours
  after the commit: the feature's own check had passed, and nothing ran
  the avatars that carry it on the platforms it broke. A feature that
  adds components is not checked until a variant that carries it has
  been verified on every platform it is built for.
- **"Block obnoxious effects" left a friend's avatar in colour.** The
  cover spared any pixel carrying two stencil bits, for the pause's dark
  and the cards; lilToon materials that write the stencil carried them
  too. Reproduced in the editor (all of a red lilToon quad left, then
  0.07 of it). The cover now tests no stencil and is drawn second to
  last by sorting order, with the dark and the cards after it. That a
  client keeps an avatar renderer's sorting order is reasoned from the
  built avatar, not seen.
- **Akane's head and short hair replaced the Henge face**, recoloured,
  without the dog ears, credited. With her hair whole `cass-shuffle`
  passed 70,000 triangles; the full level thins it to 88 in 100. All 124
  shape keys are there; a few are weak (cheek puff, nose sneer, the jaw
  forward and back).
- **Masks** are whole plates with eyes and mouths painted in pixels, and
  a spectre's mask keeps them (black paint takes no light).
- **The robot has boosters** at its ankles, and **every avatar flies**
  with flight on, the meta figure on VRChat's own locomotion.
- **Calabi–Yau manifolds**: `CalabiYau` in `net.wirenook.assets`, and
  `wirenook-manifolds` to set three down.
- **"meta-" is gone from five slugs.** A slug is a file name and a name
  on VRChat; the avatar is the id in the variant prefab, which `git mv`
  keeps. No avatar was orphaned by it.
- **Obsolete avatars**: `scripts/cass.sh obsolete` asks VRChat about
  each deprecated variant. Three are still up.
- **Running out of synced bits** has a rule (the README, "How much a
  variant carries"): features take turns on the bus; places do not get
  coarser.

About the working of it:

- **The SDK asks for the rights agreement once per avatar per editor
  session, in a window that stops everything.** The owner certified in
  writing beforehand, for that night's uploads, and the certification was
  sent for each avatar id through the SDK's own call from a helper that
  was deleted afterwards. It is not kept as a tool: without the owner's
  word on the night, `CASS_UNATTENDED` passes a variant over, as before.
- **A heredoc in this shell eats a doubled backslash** even with a quoted
  delimiter: a C# `'\n'` written through one arrived as a line break in
  the middle of a string. Text with escapes goes in with the editor's
  own tool or from a script file.
- **A background agent's worktree with submodules in it** is not removed
  by `git worktree remove` without `--force`; look inside its submodules
  for commits of their own first.

### 2026-12-07: the pictures pose

The owner looked at the thumbnails after the night's uploads and asked
for poses and expressions. Three things came of it:

- **The pictures on VRChat were of the mobile builds**, for every
  variant that has one. Each platform's upload composed a picture from
  its own build and sent it when it differed from the one held, so the
  platform uploaded last won, and that is Android or iOS: the low-polygon
  model, in the list everyone sees. Nobody had looked at a thumbnail
  closely enough to notice since the lite model went in. The picture is the PC build's now, and
  `scripts/cass.sh picture` sends one without an upload.
- **A look is made of the avatar's own clips** (`CassLook`,
  `Spec/thumbnails.json`): a state per FX layer, a prop's toggle, a hand
  shape, muscles. Two things about sampling them here that were not
  obvious: a state's clip is read at its end, not its start (a mask's
  clip begins with the mask still folded away); and what a parent
  constraint carries lies at the avatar's feet in the editor, since
  constraints only solve in a client, so the lantern of the real-light
  variants has to be put in the hand for the picture.
- **The ears.** The owner finds them too far apart for Akane's face and
  wants them fatter and rounder. They root 12.8 cm either side of the
  skull's centre because the hat's crown is 10.4 cm either side and they
  were made to pass outside it; the head they were spaced for was the
  larger one before Akane's. Candidates with the roots at 9 cm and 7.6 cm
  are in `dist/model-review/ears/` (not kept in git) with the wrapper
  that built them. Brought in, they cut through the crown: closer ears
  mean a hat with holes for them in its crown, or a smaller hat between
  them.

### 2026-12-07: the ears, and a hat with no holes

The owner picked the candidate with the roots at 9 cm, and asked for more
depth, a hollow that is pink to the tip (the patch that stopped short
read as a fingernail), the pale fur as geometry, and the hat lower: it
was floating above the hair. No holes in the hat at all: the ears move
out of the crown's way while it is worn, by animation and a constraint,
and nobody looks for the hole.

- **The hat floated because it was fitted to a head that is gone.** Its
  seat was measured from the larger skull the head-wear was made for.
  Lowered onto Akane's hair, the first try flattened the curl on top with
  the hat off: the hair is one mesh, fitted under the hat for good, and
  the fit caps its height. The crown was made taller instead.
- **What is worn is not what the switch says.** The ear poses under the
  hat used to follow the hat's switch. That was wrong all along for the
  outfit shuffle, which shows the hat to one viewer and not the next
  without touching the switch, and it did not matter while the ears stood
  outside the crown either way. Now it would put ears through the crown.
  The poses follow an animator parameter that the tile's own clips
  animate (`CassFx.Worn`), which is right by construction for anything
  that shows or hides the tile by animating it.
- **The cyber wardrobe shares the animator and wears a headset on the
  hat's tile.** Its builds add a last layer holding that parameter at
  "not worn". Found by asking what else is drawn on the tile, not by a
  check.
- **An animator can be run in the editor without play mode**
  (`HatCheck`): `Animator.Update` on the built avatar. Two things it
  needs: culling set to always animate, or the parameters change and the
  bones do not; and switches set in the type the build left them in
  (Avatar Optimizer turns some booleans into numbers).
- **`cass-shuffle` went over 70,000 triangles** by 87 with the fur, and
  `verify` said so. The first answer was to take a segment off every
  short tuft, on every build. The owner's answer to that: the shuffle is
  a joke, and what has to be crammed to fit it is crammed for it alone.
  It had been done once before, too: the short hair had been thinned by
  an eighth on the full model for this variant's sake. Both are undone.
  The variant takes its shorts from the low-polygon model instead
  (`liteParts`), and has 1,227 triangles to spare with the hair whole and
  the fur three times the size.
- **The second look** asked for the hat lower and bigger, the ears
  pinched where they come through, and nothing of them under the brim.
  Lower meant the curl on top again: the hat's fit was baked into the
  hair, so every centimetre down flattened hair that is seen without the
  hat far more often than with it. The fit is a shape key now, held with
  the ear poses, and the hat goes where it looks right. The pinch is a
  shape key of the ears, held the same way. A new shape key in Blender
  5.0 starts at 1, not 0: the first renders had pinched ears with no hat.
- **The vest's star became a MERX badge** the same afternoon, at the
  owner's asking: the four-pointed star of `design/merx/MERX_design.svg`
  in the website, sheared as it is drawn there, across a dark plate, with
  the orbit as the plate's rim and the planet riding it. No lettering.
  66 triangles more on the full western vest; the shuffle has 1,161 to
  spare.
- **The skirt's waistband came through the vest**, and had since the two
  became the resting outfit: a band standing a centimetre above the waist
  and wider than the sweater, under a vest that is close on the sweater
  until its hem. The owner saw it in a picture sent for the badge. No
  check looks for one garment through another. The first fix flared the
  vest; the owner's was better: the skirt has nothing at its waist to
  show, so its top turns in under whatever is worn above it
  (`SKIRT_FOLD`), in both wardrobes, and the case cannot arise. 216
  triangles fewer.
- **The tail is 1.4 times the size** (`TAIL_SCALE`), asked for with the
  ears in mind: it was sized against the shorts and was lost against the
  skirt. Its physics radius follows. The shuffle has 1,435 to spare.
- Not seen in a client: any of it. Two ways of wearing the ears with the
  hat were drawn for the owner (up from the seam, which is what is built;
  hanging under the brim), in `dist/model-review/ears/`. Nothing is
  uploaded until the owner has looked.

### 2026-12-07: cloth, and a round of fit

The owner looked at a mock-up of cloth textures and at screenshots, and
sent a list. All of it is in renders only; nothing is uploaded.

- **The clothes are cloth** (`kitbash/cloth.py`). Each western colour has
  a patch of the atlas and of the normal map: knit, suede, leather, felt,
  denim, cotton. The mock-up used tri-planar projection in the shader;
  the shader here has none, and it would swim on a skinned mesh, so each
  face is laid on its patch at rest, moved a whole number of repeats to
  fit, as the gingham already was. The owner's taste, from the mock-up:
  patterns larger than life (real-sized stitches read poorly), knit and
  suede soft, the neckerchief bold.
- **A flat region of the atlas is not a free one.** The first layout put
  patches over the body's own square, which is one skin colour from edge
  to edge, and the neck came out boot-brown. Caught in the first lit
  picture from Unity, not by any check: the layout now has to stay inside
  rectangles named as free (`cloth.FREE`).
- **Coarser meshes lose cloth first.** A face has to fit in its patch.
  The lite model fits except for its hat. This is the cost of one atlas
  and no tiling texture, and the thing to remember if the triangle budget
  is tightened.
- **The jagged clipping round the neckerchief was three things.** The
  roll and the cloth were separate pieces with a gap that showed the vest
  and sweater between them (the cloth now comes out of the roll). The
  vest's neck edge was a corner among slivers where its two cuts met, and
  stood up through the roll (it is laid as one even line now, off the
  sweater's plain shell and not its ribbed collar, which crumpled it).
  And Akane's hair was being pushed out of the clothes vertex by vertex,
  which tore its locks into shards. Three attempts to move it better
  (neighbours together, lifted on the shoulders, locks shortened) were
  each worse than not moving it at all; it is left as drawn.
- **The sweater and vest were a box**: one tube as wide as the hips from
  hem to chest. The tube is drawn in at the waist to the body's own
  outline and some room (`SWEATER_NIP`) and opens again to pass the hips;
  the vest's hem and the skirt's top follow it. The neckline is closer.
- **The boots' heels did not meet the boots.** The heel's top was the
  outline of the boot's underside, which is rounded, so the heel was
  smaller than the boot over it; its top now stands 12 mm up into the
  boot (`HEEL_SEAT`).
- **Modelled detail a normal map could replace is 1,985 triangles** of
  `cass`'s 63,500, more than half of it the boots' stitching (1,092);
  the sweater's ribs are 386. The owner's bar was "more than a couple
  thousand", so it stays geometry.
- `cass` is 63,500 triangles and the shuffle 68,681, with 1,319 to spare.

### 2026-12-07: a closer look at home

The owner looked at the pictures at home on a bigger screen, and at the
body base's shop page.

- **The neck was a defect of long standing.** Thick at the collar, thin
  under the chin. The body base's neck had been thickened 1.3 times and
  its top drawn forward and squeezed to meet the neck stub of an earlier
  head (`fit_neck`, `lead_neck`). Akane's head has no stub and was drawn
  on this very body base, so all of that work was bending the right neck
  into the wrong one, and what reached the chin was a flat strap set
  back from it. The fix was to delete code: the neck goes up through the
  head's opening untouched and is cut off inside it. The sweater's collar
  closed up by itself, since it is cut from the neck. The owner found it
  by comparing with the author's own renders, which is the check to make
  first next time something borrowed looks wrong.
- **Deleting what is above a height is not cutting at that height.** The
  first `trim_neck` removed every neck vertex above the cut. On the
  coarse body the neck is three rings of faces, so that took the neck out
  from under the head. The full model passed, and the build of the lite
  one stopped on the new check that the opening is covered
  (`body.neck_cover`). The neck is cut through its faces now.
- **The shoulders came through the sleeves in the back view.** The caps
  of the shoulders were skin that is always shown, and a sleeve lies
  8 mm off them. They are hidden with the arms now. No picture at rest
  showed it: it needed an arm hanging down, in Unity's lighting.
- **Cloth stretched over the shoulders because of how it was laid on, and
  in what pose.** Each face had been projected onto a cylinder round the
  body or the arm at rest, arms out. That stretches wherever the surface
  turns away from the cylinder, which is the shoulder, and the pose
  nobody stands in was the one with no stretch. Garments are now cut into
  panels along seams and flattened by Blender's own unwrap (minimum
  stretch), in the shape they hang in with the arms 60 degrees down, then
  set to true size with the grain upright. The panels are found, not
  drawn: seams are the cheapest paths along edges near where a pattern
  says a seam is.
- **Unwrapping in background mode silently skipped faces.** Up to a
  quarter of a hat came back with no coordinates. Deselecting the faces
  not wanted deselects the vertices they share with wanted ones, and the
  flush that follows drops those. Deselect everything, then select.
- **The boots' seams were the same fault, and the answer was a layout of
  their own.** A boot is a loft, so it has exact coordinates already:
  how far along from the rim, and how far round. Laid on a strip of the
  atlas by those, it is one piece of leather with one seam down the back.
  The free space for the strip was found by marking every face of all
  four models on the atlas and looking for what was left.
- **With coordinates like that, stitching can be drawn.** The owner was
  "sold enough to at least try" a texture in place of the boots'
  modelled stitching (1,092 triangles). The ribbons' places were read
  off the model before the ribbons were removed, as points on the strip,
  and are drawn there in colour and relief. They are drawn from
  constants only, since all four builds write the one atlas. The lite
  model and the mobile builds get stitched boots for nothing.
- **The vest was paper at its edges.** Its armholes, fronts and neck are
  open edges of one sheet standing 7 mm off the sweater. Each is turned
  in 3 mm into the sweater now, a ring of faces in the shade colour,
  which reads as the thickness of the suede.
- **A line where two things meet should bend one way.** The owner's
  words: a seam "in which the line only curves in one direction instead
  of back and forth". The back of the vest's armhole was the worst: an
  oval tunnel in from the side, stopped by an upright plane where it met
  no wall, so a straight edge with a corner at each end and a flap of
  shoulder over it. One cone, opening outwards from a point inside the
  chest, cuts an edge that is convex from every side.
- **The short hair ends on the shoulders again.** It is worn 1.15 times
  the size it was drawn, so its ends were three or four centimetres
  inside the shoulders. Everything below the cheeks is drawn up to 0.85
  of its height. Every lock moves alike, which is what the attempts to
  clear the clothes vertex by vertex did not do.
- **Brass shines.** The badge, the hat's buckle and the button of the
  shorts shared the thread's colour. They have a swatch of their own,
  the palette says which swatches are metal, the build writes a mask,
  and the material shows lilToon's metal matcap through it. At the
  strength lilToon's own metal preset uses, brass came out olive: the
  picture is a tenth as bright as white on average and is multiplied in.
  It is three times that strength here.
- `cass` is 61,955 triangles and the shuffle 66,733, with 3,267 to
  spare. Nothing is uploaded.

### 2026-12-07: what repeats, the hair's colours, and a fringe

The owner, after a day of looking: the cloth's texture visibly repeats
(worst on the shorts and the neckerchief, bad on the boots and the vest),
the blue under the hair is too stark and does not suit the yellow, and the
vest's fringe looks like jagged teeth.

- **The patches repeated because they had something to repeat.** Each
  kind of cloth's patch had, besides its weave, a slow light-and-dark
  noise of one to three cycles: the "lived-in" part. A patch is three to
  five centimetres, so that was a grid of blotches. The usual answers are
  to paint each garment's whole surface once (no room in this atlas at
  this scale), to break the repeat up in the shader (three lookups a
  pixel, and not lilToon), or to split the picture in two: the detail
  that may repeat, and the unevenness that may not. The last is what is
  here. The patches hold only weave and grain. The unevenness is a
  256-pixel picture of clouds laid over each panel whole, read through
  the fraction of the tile coordinates, which had only ever been 0.5, and
  multiplied in by lilToon's second colour layer through a mask of how
  much each kind of cloth takes. No shader was changed and the model has
  no new coordinate set.
- **The first wear was stains.** At the strength the old blotches had,
  with marks up to 30 cm, the vest looked rained on. Marks of 3 to 16 cm
  at about half that strength read as brushed suede. The neckerchief
  takes almost none.
- **The boots needed no second layer**: their strip is theirs alone, so
  their unevenness is painted into it once, wrapped round the boot.
- **The hair: the blue is dropped, the blonde is lighter, and some tips
  fade to a faint turquoise**, on a friend's suggestion the owner wanted
  to try. Isha likes the two tones along the strands, which are the
  toon shader's light and shadow and stay. The tips are found on the
  source's mesh as sharp low points (24, of which 14 fade), and the fade
  is a strip of the atlas. Four candidates were compared in Unity by
  repainting the atlas's cells, without a model build.
- **The fringe was a triangle to a strip.** A point, a gap, a point: a
  row of teeth. A leather fringe is one piece slit, so the strips touch
  at the hem and the slits open downwards; each strip is a quad that ends
  square at its own length. And with the skirt on, all but the first few
  millimetres of the old fringe had been inside the skirt, which nobody
  had looked at. Swung out straight until its end cleared the skirt, a
  gather of the skirt still came through it near the hem, which the first
  lit picture showed and the flat previews had not. So each strip has a
  bend a third of the way down: out over the skirt's top, then straight
  down. Over the shorts, where nothing is under it, it hangs the same way
  a centimetre or two out.
- `cass` is 62,337 triangles and the shuffle 67,115, with 2,885 to
  spare: the fringe is 380 more than it was. Nothing is uploaded.

### 2026-12-07: a jaw in the hair, and the yellow comes back

The owner looked at the hair options and at the pictures that went by
with them. Nothing is uploaded.

- **The hair's back had a shelf across it, and it was a jaw.** The owner
  asked what the jagged bits were where the hair "was supposed to be
  smooth". Blender's pictures of the same mesh were smooth, the exported
  model read back into Blender was smooth, no blendshape was on, and no
  bone that is not humanoid had moved. Unity had mapped the humanoid Jaw
  to `HairRoot`: the importer was handed the spec's bones by name on
  every import and, as with the robot, used a guess of its own without a
  word, which agreed with the spec in everything but that. A pose that
  does not key the jaw holds it part open, so every pose turned the
  hair's bones ten and a half degrees back about the top of the head,
  and the short hair, whose top follows the head, broke where the two
  meet. The long hair's hem was centimetres behind where it was modelled.
  The mapping has been in the model's settings since the kitbash model,
  so the game will have shown the same; that was not checked there. The fix is
  the robot's: the description is saved with each model's import
  settings, rest poses included, and Unity is told not to guess
  (`CassModelImporter.Describe`, from `CassBuild.Rebuild`). Every picture
  from Unity until now, the fit of the long hair to the clothes among
  them, was of hair that hung ten degrees off.
- **What found it** was measuring, in the posed avatar, how far each
  vertex was from where the head alone would have carried it, by the
  vertex's first bone. Hair bones stood out at 2 to 5 cm; their
  transforms had been skipped by an earlier probe that left humanoid
  bones out of "what moved", which is exactly what `HairRoot` had become.
- **The lighter blondes were a regression** to the owner's eye, all four,
  and seeing them side by side told them what they had disliked: the blue
  inner layer, not the yellow. The reference's yellow is back, with a
  deeper yellow underneath. The faded tips are gone too: locks of this
  hair pass through one another, and a colour that changes along a lock
  drew a hard line of turquoise against yellow wherever a tip went into
  its neighbour.
- **"Are the insides of the boots still culled?"** They are not: the
  shaft has its inner wall and its dark floor. What will have looked so
  is a pull strap. It was one sheet of leather, drawn from both sides,
  and from in front it is seen edge on, as a wire loop with the floor
  showing through. It has 3 mm of thickness now.
- `cass` is 62,431 triangles and the shuffle 67,209, with 2,791 to
  spare: the straps' thickness is 94 more. Nothing is uploaded, and the
  hair's new hang has only been seen in the editor.

### 2026-12-07: someone else's suit, on this figure

`cass-fancy` wears Romantic Oath by Zorra Arce, bought years ago for
another avatar, refitted in Blender and uploaded private. None of it is
in the repository, nor is the wardrobe built from it.

- **A wardrobe was the place for it**, not a prefab stood in the variant:
  the outfit has to bend with this skeleton, swing on its physics and
  hide with its switches. So it is built as the western wardrobe, which
  makes every bone, and each garment's object is then replaced by a
  piece of the outfit under the same name. The tailcoat is on the vest's
  tile and the cape on the skirt's, and there is no body under any of it.
- **The fit is proportions, level by level**: heights from the outfit's
  joints to this figure's, and each level of the trunk scaled by how the
  skin compares there with the outfit's innermost layer. That part
  worked the first time.
- **What took the evening was a white sliver at each armhole**, which
  three fixes did not move. It was not there in Blender with the arms
  let down. It was the shirt, as taking its sleeves off showed, and it
  came through only when the upper arm turns about its own length, which
  Unity's standing pose does and a test pose made by hand did not. The
  coat's breast has some of the arm's weight and the shirt's has less,
  so the turn sinks one through the other. The author's own answer is a
  shape key that hides the shirt's sleeves under the coat; nothing here
  could switch that with the coat, so the layers are kept apart in those
  poses instead, and the inner sleeve takes the outer one's weights.
- **Two wrong guesses on the way**: the outfit's hard white rim light
  (replaced by the avatar's own, which was worth doing anyway), and a
  pass that pressed everything under the coat in every pose, which also
  pressed the sleeve against the trunk it lies along when the arm is
  down, and the cape's frill, which is meant to be outside.
- **The tail goes under the cape by not being drawn**: it is on the tile
  that shows when the skirt's does not.
- The author's listing could not be found (the shop's pages say it is
  private at the moment), so the credit gives the shop's address.
- Not seen in a client. The cape and the coat's tails hang from the
  skirt's chains and have not been watched moving; sitting and walking
  have not been looked at.

### 2026-12-08: a picture for each thing the menu says

About 210 controls across the avatars shared 85 icons: `drop` stood on
twenty-nine of them, `seen` on sixteen, `censor` on fourteen. Each new
feature had borrowed the nearest picture, which was always there and
always nearly right.

- **The rule is one icon, one meaning**, and a control shares a picture
  only with a control of the same label. 126 icons were drawn for what
  had borrowed (211 in all), in the family's own style, and `verify`
  now refuses a menu in which one of our icons stands on two labels or a
  control has none. That check is what will keep it: the reuse came from
  nothing ever saying no.
- **The check found what the rename left**. "Ghost" became "Backstage",
  and a prefab built before kept its "Ghost" switch beside the new one,
  because feature prefabs are edited where they are and nothing removed
  it. A renamed control needs its old holder taken away by name.
- **A bought asset's menu is not ours to redraw**: Quick Hack's brings
  its own pictures and repeats them. The check holds only icons from
  `net.wirenook.*` to the rule and notes a folder that has none.
- **Rebuilding the kits for their icons changed a mesh that nothing had
  touched**, differently each time. `ShapeMesh.Build` cleared a mesh but
  kept its vertex layout, so the UV set the placer's hologram tags live
  in came back unfilled, holding whatever was in memory; the crypt's
  committed mesh had old tags on the pointer's vertices, which could
  have drawn it as a hologram while one of the things was being placed.
  It clears the layout too, and two builds in a row now give the same
  file.
- **Flat things in front of a viewer stay level**: the censor's blocks,
  the notices and the beacon's pin took their up from the camera and so
  turned with a head tilted sideways. They take it from the world. The
  robot's spark and smoke squares still turn: they are VRChat's own
  mobile particle shader, which Android needs, and Unity's billboards
  roll with the camera unless they also stop facing it from above.
- Not seen in a client: the icons at the wheel's own size, and the
  level cards and blocks in a headset. Nothing was uploaded.

### 2026-12-08: the neck through the collar

Cassidy, home and looking closer at `cass-fancy`'s editor picture, asked
whether the neck went straight through the collar. It did: 2 to 7 mm of
throat through the collar's front, and a centimetre of shoulder through
its foot on each side.

- **The level-by-level fit measured the wrong thing at the neck.** It
  takes the extent of everything at a level, and at the collar's levels
  that included the bow in front of it, so the collar was centred behind
  the neck. There were also only two levels in the collar's height, one
  of them shared with the shoulders.
- **The neck was cut off face by face**, keeping any face with a vertex
  above the line. The faces there are large, and the ones left whole
  reached out over the shoulder and through the shirt.
- **The collar is now stood clear of the neck directly**: the two are
  measured from the neck's axis every ten degrees and four millimetres,
  and the shirt moved out by what is missing, the same for everything at
  a bearing and height so the collar keeps its shape. The neck is cut
  along a plane that leans as the collar does, low at the throat and
  high at the nape.
- **The build fails if the neck comes through the shirt at all.** The
  first build printed its fit and nothing checked it, and the pictures
  it was looked at in were the size of a thumbnail. A check that can be
  made by casting a ray is worth more than a picture that has to be
  looked at closely.
- With the head turned 60 degrees, tipped 40 either way and tilted 30,
  the neck stays inside the collar (posed in Blender). Not seen in a
  client.
- Seen on the way and left: with the coat off, the shirt's sleeve is
  creased about the armhole, where it was pressed under the coat.

### 2026-12-11: Very Poor on VRChat, Medium here

Cassidy found several avatars ranked Very Poor that had no business
being, and suspected the placer. Six were: `tragedian` and
`tragedian-desktop` on all three platforms, and `tragedian-crypt`,
`cass-contacts`, `wirenook-contacts` and `wirenook-manifolds` on PC.
Every one of them verified Medium or Poor here, before and after.

- **The cause was one constraint.** The placer draws its meshes with
  bounds that are the bus's whole range (1,024 m a side), measured from
  an object, `Extent`, that rests at a ten-thousandth of its size. On
  2026-12-06 a scale constraint was put on that object to hold it whole
  from the moment the avatar loads, so that a late arrival's animator
  would run without their having to look at the wearer (the entry of
  that day). VRChat ranks an upload with its constraints at work; the
  SDK and the editor do not run them. So VRChat measured bounds of
  1,024 m, Very Poor on that line alone, and the check measured a
  speck.
- **Nothing here could have seen it**, which is the finding that
  matters more than the constraint. The rank is now taken twice on every
  build, as the avatar rests and again with its constraints settled
  (`CassBuild.Settle` stands in for VRChat's parent, position and scale
  constraints), and the worse of the two is the rank. Against the
  uploads of 12-07 it gives 1,024 m and Very Poor for exactly the six,
  and for every other upload that was read the rank VRChat holds.
  `RankProbe.Live <slug>` reads the rank VRChat holds for an upload,
  which nothing read before: the README's table was the check's word.
- **The constraint is gone, and the bounds latch.** Only the animator
  grows them. Once a thing is on show (or the wearer aims) they are
  whole and stay whole until the avatar is loaded again, where before
  12-06 they shrank whenever nothing was on show. So a viewer's copy
  needs the wearer in view once after there is something to show, and
  not again for each thing set down after a clear.
- **What is given up**: a late arrival who has not yet looked at the
  wearer is shown nothing placed until they do. That is what the
  constraint was for, and it cannot be had without bounds that hold the
  world from the moment the avatar loads, which is what Very Poor means.
  Other ways were weighed and left: bounds measured from the avatar
  (they would have to reach as far as anything can be set down), a
  constraint whose weight the animator raises (an animator that does not
  run raises nothing), and renderers of kinds the rank does not measure
  (dodging the rank, and none allowed on mobile).
- Not seen in a client: the new uploads' rank (the six have to be sent
  again, and `RankProbe.Live` read afterwards), the latch, and how long
  a late arrival goes without the stage in practice. Not known either:
  whether a client that measures an avatar for itself does so with
  constraints at work and the avatar away from the world's origin; if
  it does, anything held at the origin stretches the bounds by the
  distance (`RankProbe.Bounds <slug> 300` shows what that would be).

### 2026-12-12: an evening's notes, and a face lit like a body

Twenty-odd notes from an evening in `cass-adv`, most of them about the
`cass` family, worked through overnight and uploaded on their owner's
word. What each turned out to be:

- **The face's shading was a regression, and it was the technique.**
  Friends guessed at smooth shading and ambient occlusion; it was
  neither, and not the normals. Akane's material keeps the toon shadow,
  the rim and the outline off the face with masks, and the one-atlas
  material that replaced it had no masks, so the face was shaded like a
  limb: light from the side cut it in half, and an outline was drawn
  round the lips and eyes.
  The atlas now carries a shade mask and an outline mask
  (`atlas.py`, `build_face_masks`; the outline's is Akane's own,
  `EX3mask_Body1.png`). The body was not making the same mistake: it
  is meant to take the shadow. The owner loaded Akane to compare, which
  is what told the regression from what is inherited.
- **The dark, thick lips and the gums are Akane's.** So are mouth
  shapes that fight an expression held at the same time. Left as they
  are, at low priority.
- **Wink, the stuck-out tongue and "excited" were put together from
  parts.** Each mixed a mouth shape with pieces of others, and the
  mouth creased where they met. They use the author's whole-mouth
  shapes now (`Spec/gestures.json`), and `FacePreview.Render` draws any
  expression, alone or with a viseme over it, which is how "excited"
  talking was looked at.
- **The hair's roots floated through the head at the back.** The
  crown, the one point the back and side locks all start from, stood
  33 mm above the scalp, and with the hair parted it showed, hollow, to
  anyone looking along the parting. It is let down
  (`bunny.py`, `CROWN_REST`, `CROWN_REACH`); a hairline of the blue
  under-layer still shows from straight above.
- **The shorts' hem was webbed between the legs**, like skin between
  fingers: the turn-ups are wider than the legs they finish and passed
  through each other below the crotch. Each leg's inner side is drawn
  back from the middle (`garments.py`, `_part_legs`).
- **The fancy outfit's hips were measured wrong**, which is why three
  fixes to the weights had failed. The refit scales the outfit at each
  height by how wide this figure is there, and below the waist it
  measured the trunk's skin alone, which ends where the legs begin. At
  the hips, where the figure is widest, the trousers stood 4 cm inside
  the body. The whole pelvis and the tops of the thighs are measured
  now (`fancy.py`, `PELVIS_FROM`), and the cape and the coat's tails,
  which take the same scale, hang about half as wide again.
- **The cuffs of Cor's sweater were wrung when the wrist turned.** A
  twist helper turns part of the way with the wrist, which is right
  for skin; a loose cuff weighted to one lost a quarter of its width
  at a full turn. The helpers' weights go to the arm bones they belong
  to (`casual.py`, `LOOSE`), and the hand turns inside a sleeve that
  stays round.
- **The megaphone lay on its side and the laser pointed high.** Each
  tool's model now sits on a `Hold` under its grip. The megaphone's is
  a quarter turn; the laser's tips it 35 degrees toward the palm, where
  VRChat's own menu laser leaves a controller, with a dial ("Angle",
  0 to 70 degrees) because 35 is a guess.
- **Seats.** Switching a seat off did not put its rider down, the
  carry seat's rider sat on top of the cloud like a hat, and someone
  sitting was still offered the seat. Putting a seat away now switches
  its station off for a quarter of a second, the rider sits 12 cm into
  the cloud, and the seats cannot be taken from another station, which
  should hide the prompt. The depth and the last are guesses.
- **Locomotion.** Jumping and falling put the camera inside the body:
  the falling and landing clips took the head from tracking, and they
  leave it now. Lifted off the floor in the playspace and moving, with
  the stepladder off, the avatar flies; with the stepladder on, nothing
  walks. Sitting on something real, which only trackers on the hips and feet
  can tell, is a state of its own and slides in a seat's pose, a
  crouch in a headset holds still and so does lying down: a nudge of
  the stick down there is an adjustment, not a crawl. The hips and the
  upper body move more in a headset: the tracked profile had quietened
  the pelvis along with the chest, to follow the hands and head, and
  that was a good part of why it looked stiff. A stronger run bounce
  with it slid the Light style's sprint past its limit and was taken
  back.
- **The catch-up portal was not broken; nobody could tell how to place
  it.** It was the last thing aimed by switching it on and set down
  with a fist, and someone who knew the button over the wrist looked
  for it and found nothing. It is on the placer now. That put three
  more contacts on the hands, and `cass-adv`, `cass-flashlight` and
  `cass-lantern` stood at exactly sixteen on Android and iOS, the
  number past which every dynamic is taken off. The check of 12-06
  (verify every variant that carries a changed feature, on every
  platform it is built for) caught it before anything went up. The
  three contacts are left out of mobile builds, so a wearer there sets
  the portal down from the menu and has a button that does nothing.
  Moving the seats onto the portal's bus would give the contacts back.
- **`tragedian-probe` would not upload**: VRChat no longer returns the
  avatar its id names. Its owner retired it; the probe is still a
  prefab of `net.wirenook.selective-animation`.
- Not seen in a client: all of it. The numbers that are guesses are
  the laser's 35 degrees, the cloud's 12 cm, how far and how fast a
  lifted wearer must move before they fly, and how much the hips move.
  `canUseStationFromStation` hiding the prompt is a reading of the
  SDK, not a test.

## 2026-12-28: maintenance

Worked out in Blender and in code, then built and verified in Unity for
every variant and platform. All twenty avatars were uploaded that day.
**None of it has been seen in a client yet.**

- **Hair through the chest when looking down.** One capsule across the
  shoulders pushed only the side locks, and VRChat never turns the last
  bone of a chain, so the ends went wherever the head pointed them. There
  are two capsules now, more gravity, and an end point on every
  chain. In the casual wardrobe, looking down 22 degrees put 28% of
  the front locks' vertices inside the sweater before and 4% after
  (`preview.py --pose look`, a still settling of the chains and not the
  client's physics). Hanging the hair from the chest by a constraint was
  tried and dropped: it breaks when looking up.
  The cyber wardrobe first went without the shoulder capsule for want of
  collision checks, and its side locks clipped more than before. The
  lowest bones of its skirt's chains carry nothing, since the skirt is
  short, and were costing 40 checks: its chains now end above them.
  The settling was checked against the solver in the SDK (3.10.6), stepped
  at 60 frames a second: the locks come to rest where `settle_hair` puts
  them, to within 4 cm at a tip, the same place however the head got
  there, and do not jitter.
- **The skirt's crease** at the front and back centre was a hard change
  from one leg's bones to the other's. The middle is now a wide band that
  both sides share, wider at the back (`MIDDLE`, `BACK_MIDDLE` in
  `carried.py`). A shallow fold is left at the back when seated.
- **The neckerchief** stood off the neck like a collar. `common.snug`
  draws it, and the casual sweater's collar, in to a few millimetres.
  Moved cloth has to be weighted again: the collar kept a share of the
  shoulders' turn from where it had lain, went 21 mm into the neck with
  the arms up and stretched its ribs five times over with them down.
  `common.rehang` gives it the shoulders' share of the skin it now lies
  on and leaves the head's and the neck's as the maker had them.
- **Sitting too high.** The base layer's "Sitting" state played VRChat's
  `proxy_sit`, which is a pose for a chair: its body centre is at 0.69
  where standing is 0.95 and the crouch 0.50, with nothing under it. The
  state holds the crouch instead.
- **Portals let go.** The portal's station ejects its traveller by itself.
- **Invisible on load, for some people.** Not reproduced; the cause is an
  inference. The invisible switch's layer began undrawn for a tenth of a
  second, so a client that stopped the animator there (they do for avatars
  they cull) never drew the figure. It now begins drawn, except on an
  avatar with presence, which must not flash into view, and `verify` fails
  one that does not. An avatar on `afk: vanish` still hides while its
  wearer is away, as designed.
- **`cass` is dressed by Cor.** The casual wardrobe is what every `cass`
  wears unless it is there to wear something else; `cass-casual` and
  `cass-cor-test` are deprecated.
- **Ears and hair with the middle missing**, seen by several friends at once
  on `cass-adv`, and cured by a reset. It is the PhysBones locking up.
  VRChat's solver (`SolveChain`, SDK 3.10.6) works each frame out from the
  last and passes over a bone shorter than 8 micrometres. A figure that is
  a few thousand kilometres off for one frame, or at a position that is
  not a number, gets bones of no length, and they are never looked at
  again: the first bone of each chain follows the head and the rest lie
  in a heap at its end, or nowhere. Shown in the editor on the live build
  with the SDK's own solver, down to the picture. **What put the avatar
  out of place for a frame that night is not known**: the log shows no
  error, only the reset nine minutes later. So the build does not prevent
  it, it recovers: `CassMend` watches a few unseen bones that lock up
  under the same conditions and switches every PhysBone off and on. In the
  editor every shock tried was mended, in 0.2 s where the build noticed at
  once. By how the angle is read, it can take a little over a second.
  - The angle parameter of the hair itself does not give a lock-up away:
    a bone that is passed over adds nothing to it. The watched bones
    tick their resting pose back and forth instead, and one that is
    locked up stays behind.
  - A bone locks up only if it lags: the first watched bones were stiff,
    and went on working while the hair broke.
  - Of 106 jumps that broke something, by distance and direction, the
    watched bones missed eight, all of them at a slant to the axes and
    breaking only the ears or the tail. None that broke the hair was missed.
    For those eight the ears and the tail are switched off and on every
    30 s, unless held or posed.
  - Switching them off and on was not enough by itself. An animated
    PhysBone takes its rest from where its bones are each frame. No clip
    placed `Ear3` or `Tail2`, so after a lock-up of a few seconds their
    rest was the heap. The trial on the live code never left one broken
    for long enough to show it; `StuckCheck` on the finished `cass` did. A
    layer now holds the bones no other clip places.
  - That layer first held nothing: Unity leaves out a property that no
    clip ever moves from where it starts. Its curves drift by 0.05 mm.
  - An animated chain set to reset when it is switched off shows for a
    frame as it was built. For a posed ear that was a flash of up to 100
    degrees at every restart (`EarPlay`), so those chains do not reset.
  - An animation can switch only the first component of a kind on an
    object. The hair has two, so the build gives each its own.
  - The other avatars' PhysBones (the bot's, the meta-avatar's) are not
    mended.

## 2027-01-02: notes from wearing it

- **Cuffs the hand came out of.** Cor's sweater has wide cuffs, and they
  were held to the forearm alone so that turning the hand would not wring
  them. So they stood still while the hand bent: at 80 degrees up to 75 of
  the hand's faces crossed the cuff. They were given a share of the hand's
  turn first, and that brought the wringing back (the sleeve behind the
  cuff at 0.65 of its width with the hand turned over), because a share of
  a turn has the twist in it. A bone that is aimed has none. Of 28 poses of
  the wrist the worst now has 8 faces crossing, and the sleeve keeps nine
  tenths of its width.
- **Legs too short for their wearer.** "I could bend my knee a lot but the
  avatar's leg would barely move." It was not the wearer. The heels raised
  the eyes by 81 mm, VRChat scales by the eyes, and the legs had stayed as
  they were: see the casual wardrobe in the README for the numbers. The
  average they are held against is from memory of a published table of body
  proportions and was not looked up, and the fit has not been felt in a
  headset.
- **The laser's 35 degrees** were a guess, with a dial to correct it. The
  dial's zero lined up with VRChat's own pointer, so zero is built in. The
  first rebuild left the old, tilted pointer in the prefab beside the
  straight one: the generator edits a prefab in place, and what it no
  longer makes it does not take away by itself. Found by comparing the
  prefab's tree with the committed one; every check had passed.
- **The launcher is not the tester.** They were one tool because both are
  about contacts; one is for finding out and the other for playing. The
  darts always had contacts. A ball 16 cm across at 18 m a second is past a
  small receiver between two frames, so from the receiving end they seemed
  not to. Theirs is now as long as the step between frames.
- **Nothing on `cass-contacts` glowed.** The charge in the launcher's
  muzzle was not in the picture of it, and neither was the flash, which had
  been there for months. The contact reactions tint the avatar by animating
  red, green and blue of `_Color` on every material, and Unity leaves the
  channel that no clip names at 0. Solid surfaces do not use their alpha;
  the additive material for light is nothing but. So on both contact
  avatars no muzzle flash and no clonk of the shield had been seen since
  the reactions became a tint. The layer now holds the alpha too. Found by
  looking at a picture of a feature whose parameters all read right.
