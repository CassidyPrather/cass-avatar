# Credits

Contents, unless otherwise specified, AGPLv3: [LICENSE](LICENSE).
VRChat/Unity linking exception: [LICENSE_ADDENDUM](LICENSE_ADDENDUM).

| Asset | Source | Author | License |
| --- | --- | --- | --- |
| `Packages/com.vrchat.core.bootstrap/` | VRChat's package bootstrapper, vendored unmodified from <https://github.com/vrchat-community/template-package> | VRChat | [VRCHAT DISTRO LICENSE FILE](Packages/com.vrchat.core.bootstrap/License.md) |
| `tools/thumbnail/fonts/AtkinsonHyperlegible-Regular.ttf`, `AtkinsonHyperlegible-Bold.ttf` | Atkinson Hyperlegible 1.006, copied unmodified from `static/fonts/` in <https://github.com/CassidyPrather/cassidyprather.github.io>; upstream <https://www.brailleinstitute.org/freefont/> | Braille Institute of America, Inc. | [SIL Open Font License 1.1](tools/thumbnail/fonts/OFL.txt) |
| `art/banner/banner.svg`, `banner.png` | Rabbit mark scaled from `design/wirenook/logo/wirenook-tri.svg`, and the backdrop (sky gradient, sparkle field) from `assets/themes/wirenook/`, both in <https://github.com/CassidyPrather/cassidyprather.github.io>. Lettering is Atkinson Hyperlegible (see the row above) converted to outlines | Cassidy Prather; the site credits [Ron Kyle Almira (Pixel20012)](https://pixel20012.github.io/) for commissioned artwork | AGPLv3; lettering outlines [SIL Open Font License 1.1](tools/thumbnail/fonts/OFL.txt) |
| `tools/thumbnail/` backdrop and card styling | Colours, gradients, stripes and sparkle field re-drawn in code from `assets/themes/wirenook/*.css` in <https://github.com/CassidyPrather/cassidyprather.github.io> | Cassidy Prather | AGPLv3 |
| The badge on the vest (`_badge` in `blender/scripts/kitbash/garments.py`, and `Outfit_Vest` in `blender/cass.blend` and `BlenderExports/cass.fbx`) | The MERX mark's star, orbit and planet, redrawn as flat polygons after `design/merx/MERX_design.svg` in <https://github.com/CassidyPrather/cassidyprather.github.io>; no lettering | Cassidy Prather | AGPLv3 for the model; the site files the mark itself under `static/images/no-relicensing/` |
| `blender/sources/siroino-body.blend`, `siroino-normal-full.png`, `siroino-normal-lite.png`, and the body (and its part of `Textures/cass-atlas-normal.png`) in everything built from it (`blender/cass.blend`, `cass-lite.blend`, `BlenderExports/cass.fbx`, `cass-lite.fbx`) | SiroinoSotai (しろいの素体) 1.0: the PC and Mobile FBX files and their 1k normal maps, trimmed by `blender/scripts/intake.py`; <https://siroinoworks.booth.pm/items/8268676> | しろいの (Siroino Works); weight painting by せらすずな, with ちゃかぽ | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `blender/sources/akane-face.blend`, `akane-face.png`, `akane-hair.blend`, and the head, the short hair and the painted parts of `Textures/cass-atlas.png` in everything built from them | 茜犬 -Akane- (「【無料】茜犬-Akane-【CC0】」) ver1.0: the head mesh and the four hair meshes from `FBX/PC_akane.fbx` and the face texture `TEX/EX3_Body1.png`, trimmed by `blender/scripts/intake.py` and recoloured by the build; its dog ears, tail, body, clothes and other textures are not taken. Akane is itself built on SiroinoSotai 1.0 (the row above); <https://minto-akayama.booth.pm/items/8861598> | 赤山みんと (Akayama Minto, @minto_akayama); shop 山野重工赤山派閥独立支部 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |

## Used by a variant, not in this repository

These are never committed, copied in part, or redistributed. A variant refers to each by GUID alone (`Spec/variants.json`, `local`); whoever holds a licence imports the author's own package into a git-ignored folder.

| Asset | Source | Author | License |
| --- | --- | --- | --- |
| Quick Hack 2.0.2, carried by the `cass-quickhack` variant; imports to `Assets/_DiNe_Shop_/` | <https://dineshop.booth.pm/items/9153292> | DiNe Shop | Proprietary; the terms ship with the package (`Terms_of_Use.txt`). Licensed to the purchaser alone for use on their own avatars; no redistribution, no public or cloneable upload, no use as machine-learning training data. |
| Portable Onsen, its geometry only (the model and its two shape keys; not its prefab, animator, menu or materials), carried by the `wirenook-bot-priv` variant inside `Wirenook Onsen`; imports to `Assets/1 Dinny's Emporium/` | <https://jinxxy.com/DinnysEmporium/DinnyOnsen> | Dinny's Emporium | Proprietary; the package's readme forbids reselling or distributing it. |
