# Thumbnail generator

Draws the 1200x900 (4:3) picture VRChat shows for an avatar, from a small
JSON manifest.

VRChat shows the picture a couple of hundred pixels wide, next to the
avatar's name, description, tags and performance rank. So the picture has no
text and repeats none of those: it is the avatar's head and shoulders over
a wirenook.net backdrop, with one icon per kind of feature the variant has,
in columns down the left and right edges.

```bash
python tools/thumbnail/make_thumbnail.py --manifest tools/thumbnail/sample-manifest.json --out thumbnail.png
python tools/thumbnail/test_thumbnail.py
```

Needs Python 3.10+ and Pillow 10. Nothing else: no network, no Inkscape.

## Manifest

```json
{
  "icons": ["flight", "megaphone", "flashlight"],
  "cutout": "cass-adv-cutout.png"
}
```

| Key | Type | |
| --- | --- | --- |
| `icons` | list of strings | One tile each, in columns down the left and right edges |
| `cutout` | string or null | Path to the avatar render, relative to the manifest |

Both may be left out. Keys the tool does not know are ignored, so the Unity
build passes its whole build report as the manifest. The one exception is a
known key in the wrong case (`Icons`), which is an error rather than a
picture that silently loses its icons.

An icon is the stem of a PNG in the icons directory (`flight` for
`flight.png`), kebab-case, no path and no extension. A name listed twice is
drawn once. The build lists each feature's *summary icon*, which like
features share, so a flashlight and a lantern show as one light and the
pointer, megaphone and notices as one megaphone.

Some icons are never drawn, because nearly every avatar has what they
stand for: `locomotion` (a walk of its own, the footsteps), `nap` and
`away` (how it looks while its wearer is away), `unseen` (the invisible
switch), `outfit` and `signature`. Others are drawn as one: `tester` and
`shield` both as `contact-kit`. The rest are drawn in one order whatever
order the manifest lists them in: what the avatar is for (a game master's
kit, presence, the contact toys, something to set down), then what it
takes out with it (flight, seats, a ladder, a megaphone, a light), then
the everyday tricks; an icon the order does not name comes last. The
three lists are at the top of `manifest.py`.

The cut-out is an RGBA PNG of the avatar from the chest up on a transparent
background. Its transparent margin is trimmed, then it is scaled, up or
down, to fit the picture whole and stood on the bottom edge. It is never
cropped. A render that runs off its own top edge (a bust framed closer
than its ears are tall) is stood against the picture's top edge as well,
so that the cut is the picture's own. A `cutout` that names a missing or unreadable file is an error;
null leaves the avatar out.

## Options

| Option | Default | |
| --- | --- | --- |
| `--manifest` | required | Manifest JSON |
| `--out` | required | PNG to write; parent directories are created |
| `--icons` | `modules/wirenook-assets/Packages/net.wirenook.assets/Icons` | Directory of `<icon>.png` |

Exit status is 0 on success and 1 on a bad manifest or cut-out, with the
reason on stderr. An icon that is named but not found keeps its tile, gets
a placeholder, and is reported as a warning on stderr; the exit status is
still 0.

## How it holds together

- The icons stand in columns down the left and right edges, filled from
  the top and from side to side: the first icon is top left, the second
  top right, the third under the first. So the icon that says most is
  always in the top left corner, the two sides never differ by more than
  one, and an icon is in the same place on every avatar that has the same
  icons before it.
- One column a side holds ten icons at full size (156 px, an eighth of the
  picture's width) and twelve at 128 px. Past twelve there are two columns
  a side, the outer pair of each row filled before the inner, in tiles of
  the same 128 px, which hold twenty-four; past that the tiles shrink, and
  there is never a fifth column. More icons never make larger tiles. If
  the tiles are getting too small to read, group more features under one
  summary icon. No variant has more than twelve today.
- No icon reaches into the middle third of the picture, where the avatar
  is; up to twenty-four, none reaches into the middle half. The bust is
  fitted between the outer columns, so one wide enough to reach them is
  drawn smaller and no icon stands on it; the inner columns of a picture
  with four may stand on a shoulder or the tip of an ear.
- A picture with no icons is the bust alone, and one icon stands top left.

`compose()` returns the image together with the box of every stamp it drew,
and `icon_layout()` gives the tiles for a number of icons without drawing
anything. The tests use those boxes to assert that nothing leaves the
canvas, that no two icons overlap and none is in the middle third, that
the sides mirror each other, that more icons never make larger tiles, and
that the tiles stay a tenth of the picture's width up to twenty-four icons.

## Files

| File | |
| --- | --- |
| `make_thumbnail.py` | Command line, the stamps, and the layout |
| `manifest.py` | Manifest loading and validation |
| `features.py` | `docs/features.json` for the wirenook.net world's feature table: which public variant has which feature, under the same rules for which icons are worth showing. Run by `Wirenook.Cass.Editor.CassFeatures.Write`, which also writes `docs/menus.json`, every public variant's expressions menu as built |
| `paint.py` | Colours and the supersampled canvas |
| `sample-manifest.json` | A five-icon example without a cut-out |
| `test_thumbnail.py` | `unittest` suite; renders into a temporary directory |
