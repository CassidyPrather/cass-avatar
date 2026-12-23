# Showcase

A web page that shows Cass in 3D, made for a phone. It has a new face, a new
costume and its own renderer. It is not a VRChat avatar: it does not touch
Unity, the packages, or the model contract in the main README.

`site/` is the page. It is static, with no build step; three.js, its only
library, comes from a CDN. To run it:

    python3 -m http.server -d showcase/site

## The face

The old face's shapes were sculpted one at a time, so a smile plus an "aa" adds
two finished mouths together and the skin folds. Here every mouth is described
by the same few things: the line where the lips meet, and how far each lip is
from that line. Lip distances are never negative, so no sum of shapes can push
one lip through the other.

`build/head.py` makes the whole head from formulas. `site/expressions.js` mixes
its shapes into 29 expressions. `site/life.js` combines those with speech,
blinking and gaze.

`build/check_face.py` adds every mouth shape for speech to every expression and
measures the skin near the mouth that ends up folded over. It leaves out the
underside of the jaw, which turns from sight when the mouth opens. A fold under
0.2 mm² is not counted.

| Face | Mixes | With folds | Worst |
| --- | --- | --- | --- |
| Old (Akane's) | 154 | 151 | 246 mm² |
| `head.py` as it stands | 406 | 0 | 0.2 mm² |

Each candidate below has its own mouth, so the one that is picked needs its own
run. The worst mix so far is 5.6 mm², on F, the one with the smallest mouth.

### The next face

The face on the page was turned down on its looks. `build/head.py` now makes its
replacement: the skull is the CC0 head's (`skull.py`), and the eyes, lashes, brows
and mouth are settings. `build/designs.py` has eight candidates, A to H, and
`build/variants.py` builds a page for each. Until one is picked, `site/cass.glb`
is still the old prototype, last built at commit 22e3a1d; running `make.py` replaces it.
`head.fringe` makes optional inner bangs.

## The costume

`build/outfit.py` makes the geometry and `build/art.py` draws the embroidery.
Each picture has a second one beside it (`*-detail.webp`) that holds the height
of the needlework, the gold, the stones and the shadow under each motif, which
`site/toon.js` uses for lighting.

## Building it again

You need Blender 5, Python with numpy, scipy and Pillow, and Node with
Playwright. `build/serve.mjs` says where Playwright is expected. From `showcase/`:

    blender -b --factory-startup ../blender/cass.blend --python build/extract.py -- /tmp/base.npz
    python3 build/make.py /tmp/base.npz       # site/cass.glb
    python3 build/art.py                      # the cloth, the belt, the deck
    node build/svg.mjs art/iris.svg site/iris.webp
    node build/svg.mjs art/marks.svg site/marks.webp
    node build/thumbs.mjs                     # the pictures on the buttons
    python3 build/check_face.py && node build/check_viewer.mjs

The hair, ears and `site/hair.webp` came from the branch `feat/hair-less-squashed`
(pull request #6), where the hair sits higher on the head. Built from the
`cass.blend` on `main`, she gets the hair as it was before that.

`site/index.html?still` opens the page with nothing moving and puts the parts on
`window.cass`, which is how the scripts photograph and test it.
