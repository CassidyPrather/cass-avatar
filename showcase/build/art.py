"""Draws the costume's cloth: python3 build/art.py [skirt jacket boot belt buckle stocking deck]

Writes site/NAME.webp and site/NAME-detail.webp. Lengths are centimetres on the finished garment.
"""
import pathlib
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from stitch import (BLUSH, BUTTER, CORAL, CREAM, DUSK, FOREST, GOLD, MINT, NIGHT, PINK, RED, TAU, TEAL, WINE, Sheet, bud, curve, leaf, mix, moon, rabbit, rgb, rose,
                    smooth, spark, star, swirl)

SITE = pathlib.Path(__file__).resolve().parents[1] / "site"
WARM = (WINE, RED, CORAL, PINK, BLUSH)
PALE = tuple(map(rgb, ("#b5762c", "#e8a33c", "#ffe0a0", "#fff4de", "#fffaf0")))
ROSY = tuple(map(rgb, ("#b03a5c", "#ef7f86", "#ffb9ad", "#ffe0d2", "#fff4ea")))


def sprinkle(s, box, count, seed, keep=lambda x, y: True, gap=2.0, sizes=(.35, 1.0)):
    """Stars and stones over a stretch of sky, none too near another."""
    rng = np.random.default_rng(seed); got = []
    for _ in range(count * 40):
        if len(got) == count: break
        x, y = rng.uniform(box[0], box[2]), rng.uniform(box[1], box[3])
        if not keep(x, y) or any(np.hypot(x - a, y - b) < gap for a, b in got): continue
        got.append((x, y)); k = rng.random(); size = rng.uniform(*sizes)
        if k < .40: s.stone((x, y), .13 + .07 * rng.random(), CREAM if rng.random() < .7 else rgb("#9fe8ff"), ring=False)
        elif k < .75: star(s, (x, y), size * .75, rng.uniform(-.3, .3))
        else: spark(s, (x, y), size * .95, 0, CREAM if rng.random() < .6 else BUTTER)


def spray(s, at, turn, n=3, size=2.4, spread=.62):
    for k in range(n):
        leaf(s, at, size * (1 - .12 * abs(k - (n - 1) / 2)), turn + (k - (n - 1) / 2) * spread, bend=.12 * (1 if k % 2 else -1))


def skirt():
    W, H = 2048, 2048
    s = Sheet(W, H, (41, 44), (W / 2, H - 1), wrap=True)
    y = np.linspace(1, 0, H)[:, None, None]
    s.rgb[:] = mix(rgb("#24358a"), rgb("#1b2873"), smooth(.75, .05, y[..., 0]) * np.ones((1, W)))
    span = 2048 / 41
    x = np.linspace(-span / 2, span / 2, 241)
    # the hem: a rope, a row of stones, and swags caught up at each fold
    s.cord(np.c_[np.linspace(-span / 2 - .5, span / 2 + .5, 200), np.full(200, 1.55)], .26)
    for k in range(24): s.stone((-span / 2 + (k + .5) * span / 24, .85), .19, CREAM if k % 2 else TEAL)
    swags = 8
    s.cord(np.c_[x, 2.05 + 1.15 * np.abs(np.sin(np.pi * x / span * swags))], .15)
    # the vine the garland grows on
    vine = lambda t: 6.6 + 1.7 * np.cos(TAU * t / span * 2)
    s.cord(np.c_[x, vine(x)], .24, FOREST, gold=False, twist=.3)
    for m in (1, -1):
        for x0, size, hand, st in ((4.6, 2.3, 1, 3.6), (13.3, 2.5, -1, 2.2), (20.8, 2.2, 1, 3.9)):
            c = np.array([x0, vine(x0) + 3.2 + .12 * x0 / 5]); q = swirl((c[0], c[1]), size, 1.7, st, hand) * [m, 1]
            s.cord(q, .17, taper=[1, 1, .6]); s.stone((c[0] * m, c[1]), .24, TEAL)
        for x0, st in ((2.2, .2), (10.6, 2.6), (19.0, .5)):
            s.cord(swirl((x0, 3.9), 1.25, 1.4, st, -1) * [m, 1], .13, taper=[1, .6])
        spray(s, (2.0 * m, 7.0), np.pi / 2 - m * .95, 3, 4.4); spray(s, (2.4 * m, 6.0), np.pi / 2 - m * 2.1, 2, 3.2)
        spray(s, (8.6 * m, 5.6), np.pi / 2 - m * 1.35, 2, 3.4); spray(s, (8.2 * m, 6.4), np.pi / 2 + m * 1.0, 2, 3.2); spray(s, (8.6 * m, 7), np.pi / 2 - m * .1, 2, 3.4)
        spray(s, (16.6 * m, 7.6), np.pi / 2 - m * .7, 3, 3.6); spray(s, (16.4 * m, 7.0), np.pi / 2 + m * 1.3, 2, 3.4); spray(s, (16.8 * m, 6.4), np.pi / 2 - m * 2.2, 2, 3.0)
        spray(s, (span / 2 * m, 7.2), np.pi / 2 + m * .85, 3, 4.6); spray(s, (span / 2 * m, 6.4), np.pi / 2 + m * 2.1, 2, 3.2)
        for x0, y0, sz, tn in ((5.9, 9.9, 1.7, -.35), (12.9, 11.6, 1.8, .15), (21.4, 11.9, 1.7, .25)):
            s.cord(np.array([(x0 * m, y0), ((x0 + (.4 if x0 < 9 else -.2)) * m, y0 - 2.6)]), .13, FOREST, gold=False); bud(s, (x0 * m, y0), sz, tn * m)
    rose(s, (0, 7.4), 3.7, .3, WARM); rose(s, (span / 2, 7.6), 3.7, .1, ROSY)
    for m in (1, -1):
        rose(s, (8.3 * m, 5.5), 2.55, .5 * m, PALE); rose(s, (16.6 * m, 7.2), 3.0, .2 * m, WARM)
        rose(s, (4.9 * m, 4.9), 1.45, .9 * m, ROSY); rose(s, (20.6 * m, 5.3), 1.5, .4 * m, PALE); rose(s, (12.4 * m, 7.9), 1.35, .1, ROSY)
    # the moon, and what is going over it
    moon(s, (-1.2, 22.4), 7.0, .95)
    for a, r, z in ((.35, 8.6, 1.5), (1.05, 9.0, 1.0), (-.35, 9.2, .9), (2.5, 9.0, 1.1), (3.5, 8.8, .8)):
        star(s, (-1.2 + r * np.cos(a), 22.4 + r * np.sin(a)), z, .1, stone=CORAL if z > 1.2 else None)
    rabbit(s, (.6, 22.6), 1.02, .20)
    # on the other side of each seam, a ringed planet
    with s.at((span / 2, 22.5), 1.0, .38):
        a = np.linspace(0, TAU, 90)
        ring = np.stack([5.4 * np.cos(a), 1.55 * np.sin(a)], 1)
        s.cord(ring[:46], .34); s.cord(ring[:46] * .84, .16)
        c = np.linspace(0, TAU, 60)[:-1]
        s.shape(np.stack([3.1 * np.cos(c), 3.1 * np.sin(c)], 1), rgb("#1f8f95"), MINT, 12, (1.4, -2.2, -1.4, 2.2), throw=.9, puff=12)
        for y0, w in ((1.2, .5), (-.1, .42), (-1.5, .5)):
            xx = np.sqrt(max(0, 3.0 ** 2 - y0 ** 2)); t = np.linspace(-1, 1, 24)
            up = np.stack([t * xx, y0 - .5 * (1 - t ** 2) + w * .5 * (1 - t ** 4)], 1); dn = np.stack([t * xx, y0 - .5 * (1 - t ** 2) - w * .5 * (1 - t ** 4)], 1)
            s.shape(np.concatenate([up, dn[::-1]]), CREAM, BUTTER, 12, (-3, 0, 3, 0), throw=.2, puff=4)
        s.cord(ring[45:], .34); s.cord(ring[45:] * .84, .16)
    for m in (1, -1):
        star(s, (12.6 * m, 17.4), 2.0, .12 * m, stone=TEAL)
    busy = lambda x, y: (np.hypot((x + 1.2) / 10.8, (y - 22.6) / 8.6) > 1) and (np.hypot((abs(x) - span / 2) / 6.6, (y - 22.5) / 5) > 1) and np.hypot(abs(x) - 12.6, y - 17.4) > 3 and y > 14.2
    sprinkle(s, (-span / 2, 14, span / 2, 29), 46, 5, busy, 2.3)
    sprinkle(s, (-span / 2, 29, span / 2, 38), 26, 8, busy, 3.4, (.3, .7)); sprinkle(s, (-span / 2, 38, span / 2, 45), 9, 9, busy, 4.2, (.25, .45))
    s.weave(); s.save(SITE / "skirt")


def jacket():
    s = Sheet(2048, 2048, 28.4, (0, 0), cloth=NIGHT, wrap=True)
    from outfit import BACK_YOKE, FRONT_YOKE
    for back, pts, cx in ((False, FRONT_YOKE, 512), (True, BACK_YOKE, 1536)):
        s.origin = np.array([cx, 1.47 * 100 * 28.4])
        for m in (1, -1):
            q = np.array(pts) * 100
            top = np.concatenate([q, [(q[-1, 0], 148), (q[0, 0], 148)]]) * [m, 1]
            s.flat(top, DUSK * .92)
        if back:
            moon(s, (0, 134.5), 3.2, .9); star(s, (.7, 135.5), 1.3)
        for m in (1, -1):
            spray(s, (9.6 * m, 136.6), np.pi / 2 - m * .5, 2, 2.6); spray(s, (9.4 * m, 135.6), np.pi / 2 + m * 1.7, 2, 2.4)
            rose(s, (9.4 * m, 136.0), 1.75, .3, WARM); rose(s, (7.2 * m, 137.9), 1.0, .3, PALE); bud(s, (11.6 * m, 137.5), 1.2, -.5 * m)
            star(s, (6.2 * m, 134.6), .75); star(s, (12.6 * m, 134.6), .6)
            for k in range(6): s.stone(((5.6 + k * 1.75) * m, 124.4 + .15 * k), .16, CREAM if k % 2 else TEAL)
    # the sleeves share a sheet: down the arm is down the page, and the outside of the arm is where the page's edges meet
    s.scale = np.array([60.0, 24.4]); s.origin = np.array([0.0, 1024.0])
    y = np.arange(1024)[:, None] / 1024
    s.rgb[1024:] = mix(NIGHT, rgb("#1b2873"), smooth(.55, 1, y) * np.ones((1, 2048)))
    span = 2048 / 60
    t = np.linspace(-2.5, -33, 120)
    s.cord(np.c_[1.0 * np.sin((t + 3) * .42), t], .22, FOREST, gold=False, twist=.3)
    for k, (y0, m) in enumerate(((-6, 1), (-10.5, -1), (-16, 1), (-20.5, -1), (-25, 1))):
        spray(s, (.2 * m, y0), -np.pi / 2 + m * 1.35, 2, 2.6); s.cord(swirl((-2.6 * m, y0 - .5), 1.1, 1.4, 0 if m > 0 else np.pi, m), .13, taper=[1, .6])
    rose(s, (.5, -7.6), 1.9, .2, WARM); rose(s, (-.6, -13.4), 1.5, .6, PALE); rose(s, (.6, -18.6), 1.7, .1, ROSY)
    for m in (1, -1):
        star(s, (3.8 * m, -11.5), .8); star(s, (3.6 * m, -21.4), .9, .2)
        spark(s, (5.8 * m, -16), .9); s.stone((5.0 * m, -7.8), .17)
    # the bell: moon and roses over a rope and a row of stones
    top = -38.2
    s.cord(np.c_[np.linspace(-span / 2 - .5, span / 2 + .5, 160), np.full(160, top)], .24)
    for k in range(22): s.stone((-span / 2 + (k + .5) * span / 22, top - .95), .20, CREAM if k % 2 else TEAL)
    x = np.linspace(-span / 2, span / 2, 200)
    s.cord(np.c_[x, top + .5 + 1.0 * np.abs(np.sin(np.pi * x / span * 10))], .14)
    for m in (1, -1):
        spray(s, (1.6 * m, -32.6), np.pi / 2 - m * 1.25, 3, 3.6); spray(s, (9 * m, -33.2), np.pi / 2 - m * 1.4, 2, 3.0); spray(s, (8.6 * m, -33.2), np.pi / 2 + m * 1.2, 2, 3.0)
        s.cord(swirl((5.4 * m, -30.0), 1.7, 1.6, np.pi / 2, -m), .16, taper=[1, .6]); s.stone((5.4 * m, -30), .2, TEAL)
        rose(s, (8.8 * m, -33.2), 1.75, .4, PALE); star(s, (13.4 * m, -32), 1.3, .1 * m, stone=CORAL); bud(s, (4.6 * m, -34.6), 1.2, -1.4 * m)
        star(s, (9.0 * m, -27.4), .8); s.stone((12.0 * m, -28.6), .16); spark(s, (6.8 * m, -25.0), .8)
    rose(s, (0, -32.8), 2.7, .3, WARM)
    sprinkle(s, (6, -28, span - 6, -3), 26, 3, gap=3.0, sizes=(.4, .8))
    s.weave(); s.save(SITE / "jacket")


def boot():
    W, H = 1024, 1536
    s = Sheet(W, H, 30, (W / 2, 0), cloth=rgb("#d9453d"), wrap=True)
    yy = np.linspace(0, 1, H)[:, None] * np.ones((1, W))
    s.rgb[:] = mix(rgb("#e0503f"), rgb("#c23340"), smooth(.45, .8, yy))
    span = W / 30; x = np.linspace(-span / 2, span / 2, 240)
    # a midnight collar, cut in points, with stars let into it
    dip = lambda x: -4.6 - 2.6 * np.abs(((x / span * 2) % 1) * 2 - 1) ** 1.5
    s.flat(np.concatenate([np.c_[x, 0 * x + 1], np.c_[x, dip(x)][::-1]]), rgb("#24358a"), throw=.6, height=.4)
    s.cord(np.c_[x, dip(x)], .24)
    for q in (0, span / 2): star(s, (q, -4.0), 1.5, stone=None)
    for m in (1, -1):
        for k in range(2): s.stone(((3.4 + k * 2.1) * m, -3.0 - .3 * k), .2); s.stone(((span / 2 - 3.4 - k * 2.1) * m, -3.0 - .3 * k), .2)
        # the side seams
        s.cord(np.c_[np.full(60, span / 4 * m), np.linspace(-4, -30, 60)], .22)
    # rows of flame stitching up the front and the back, with the moon let in between
    for cx in (0, span / 2):
        for k, (tone, wd) in enumerate(((CREAM, .16), (BUTTER, .13), (rgb("#24358a"), .16), (CREAM, .13))):
            g = k * .62
            for m in (1, -1):
                q = curve([(0, -10.2 - g * 1.3, 0), (1.5 + g * .4, -13.2 - g), (3.4 + g * .55, -12.2 - g * .6), (4.4 + g * .5, -14.6 - g * .4), (2.6 + g * .8, -18.2 + g * .1), (4.0 + g * .6, -21.0 + g * .1), (2.0 + g * .6, -24.6 - g * .3), (0, -28.2 - g, 0)], closed=False)
                s.cord(q * [m, 1] + [cx, 0], wd, tone, gold=False, twist=.22, throw=.35)
    moon(s, (-.2, -17.8), 2.7, .5); star(s, (1.0, -17.2), 1.35, .1, stone=TEAL)
    rose(s, (span / 2, -17.6), 2.2, .2, PALE); spray(s, (span / 2 + .8, -19.2), -1.1, 2, 2.4); spray(s, (span / 2 - .8, -19.2), -2.0, 2, 2.4)
    star(s, (0, -23.6), .9); star(s, (0, -12.9), .0001 + .9)
    # over the foot: a toe flower in cord
    for k, tone in enumerate((CREAM, BUTTER, CREAM)):
        g = k * .55
        for m in (1, -1):
            q = curve([(0, -35.2 + g, 0), (1.4 + g, -36.4), (2.6 + g, -38.6), (1.5 + g * .8, -40.2), (.5 + g * .3, -41.8), (0, -43.4 - g * .8, 0)], closed=False)
            s.cord(q * [m, 1], .15, tone, gold=False, twist=.22, throw=.3)
    star(s, (0, -38.6), 1.15)
    s.save(SITE / "boot", quality=86)


def belt():
    W, H = 1024, 512
    s = Sheet(W, H, 82, (W / 2, H / 2), cloth=rgb("#8a4a2a"), wrap=True)
    span = W / 82
    n = s.rng.normal(0, 1, (H, W)); from scipy.ndimage import gaussian_filter
    s.rgb *= (1 + .10 * gaussian_filter(n, 3, mode="wrap") * 3)[..., None]
    x = np.linspace(-span / 2, span / 2, 100)
    dk, lt = rgb("#5e2c1a"), rgb("#a8623a")
    for y in (2.35, -2.35): s.cord(np.c_[x, 0 * x + y], .16, BUTTER, gold=False, twist=.3)
    for m in (1, -1):
        for f in (1, -1):
            s.cord(swirl((3.9 * m, .95 * f), 1.05, 1.5, 0 if m < 0 else np.pi, m * f), .20, lt, gold=False, twist=9, taper=[1, 1, .5], throw=.9)
        s.shape(curve([(1.8 * m, 0, 0), (2.8 * m, .55), (5.6 * m, .0, 0), (2.8 * m, -.55)]), lt, dk, 0, (1.8 * m, 0, 5.6 * m, 0), throw=.9, pitch=.3)
    a = np.linspace(0, TAU, 49)[:-1]
    r = 1.75 * (1 + .06 * np.cos(12 * a))
    s.shape(np.stack([r * np.cos(a), r * np.sin(a)], 1), GOLD, GOLD, ("fan", 0, 0), gold=True, pitch=.2, throw=.9, puff=12)
    s.cord(np.stack([1.25 * np.cos(a), 1.25 * np.sin(a)], 1), .22, closed=True); s.stone((0, 0), .86, TEAL)
    star(s, (span / 2, 0), 1.35)
    s.save(SITE / "belt", size=(768, 384))


def buckle():
    W, H = 1024, 768
    s = Sheet(W, H, W / 9.4, (W / 2, H / 2), cloth=GOLD)
    s.d[..., 1] = 1; s.d[..., 0] = .3
    e = np.linspace(0, TAU, 80)[:-1]
    oval = lambda a, b: np.stack([a * np.cos(e), b * np.sin(e)], 1)
    # rays behind, then a midnight enamel sky with a gold rabbit across the moon
    for k in range(48):
        a0, a1 = TAU * k / 48, TAU * (k + .5) / 48
        s.flat(np.array([(3.0 * np.cos(a0), 2.2 * np.sin(a0)), (4.3 * np.cos(a0), 3.2 * np.sin(a0)), (4.3 * np.cos(a1), 3.2 * np.sin(a1)), (3.0 * np.cos(a1), 2.2 * np.sin(a1))]), GOLD, gold=True, height=.8)
    s.flat(oval(3.25, 2.3), rgb("#22338c"), height=.1, throw=0)
    s.cord(oval(3.25, 2.3), .20, closed=True)
    c = np.linspace(0, TAU, 60)[:-1]
    s.flat(np.stack([.2 + 1.35 * np.cos(c), .55 + 1.35 * np.sin(c)], 1), rgb("#fff0c4"), height=.4, throw=.6)
    with s.at((-.05, .42), .315, .16):
        rabbit(s, outline=True)
    for x0, y0, z in ((-2.2, 1.0, .30), (2.3, .9, .24), (-1.7, 1.55, .16), (2.0, 1.45, .18), (-2.6, .2, .16), (2.75, .1, .16)): star(s, (x0, y0), z)
    # her name on a ribbon
    rib = np.concatenate([np.c_[np.linspace(-2.75, 2.75, 30), -1.02 - .16 * np.cos(np.linspace(-1.4, 1.4, 30))], np.c_[np.linspace(2.75, -2.75, 30), -1.98 - .16 * np.cos(np.linspace(1.4, -1.4, 30))]])
    for m in (1, -1): s.flat(np.array([(2.3, -1.2), (3.5, -1.0), (3.15, -1.45), (3.5, -1.95), (2.3, -2.1)]) * [m, 1], rgb("#a82c36"), height=.3, throw=.6)
    s.flat(rib, rgb("#d9453d"), height=.5, throw=.8)
    s.cord(np.concatenate([rib, rib[:1]]), .09)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 112)
    im = Image.new("L", (W, H)); d = ImageDraw.Draw(im); wide = [d.textlength(ch, font=font) + 16 for ch in "CASS"]; x = W / 2 - sum(wide) / 2 + 8
    for ch, w in zip("CASS", wide): d.text((x, H / 2 + 1.67 * W / 9.4), ch, font=font, fill=255, anchor="lm"); x += w
    m = np.asarray(im, float)[..., None] / 255
    s.rgb = s.rgb * (1 - m) + GOLD * m; s.d = s.d * (1 - m) + np.array([1, 1, 0, 1]) * m
    s.save(SITE / "buckle", size=(768, 576))


def stocking():
    """Fine ribs, with a clock of stars and diamonds that runs up the outside of the leg."""
    W, H = 1024, 1024
    s = Sheet(W, H, (32, 28), (W / 2, H), cloth=CREAM, wrap=True)
    x = np.arange(W)
    s.rgb *= (1 - .045 * (np.cos(TAU * x / 16) > .55))[None, :, None]
    for k in range(9):
        y = 3 + k * 4
        for f in (1, -1):
            s.cord(np.array([(-1.2 * f, y - 2), (1.2 * f, y), (-1.2 * f, y + 2)]), .13, rgb("#24358a"), gold=False, twist=.3, throw=.1)
        star(s, (0, y), .85, tones=(CORAL, RED)) if k % 2 == 0 else s.stone((0, y), .22, TEAL)
    s.save(SITE / "stocking", size=(512, 512))


def deck():
    """The round stage: planks, with a compass star let into them."""
    N = 1024; s = Sheet(N, N, N / 240, (N / 2, N / 2), cloth=rgb("#c98a5a"))
    from scipy.ndimage import gaussian_filter
    rng = np.random.default_rng(3); yy, xx = np.mgrid[0:N, 0:N]
    row = yy // 64; joint = (xx + (row * 397) % N) // 512
    tone = rng.uniform(-1, 1, 4096)[(row * 7 + joint * 131) % 4096]
    grain = gaussian_filter(rng.normal(0, 1, (N, N)), (1.0, 26), mode="wrap") * 5
    s.rgb = mix(rgb("#b87447"), rgb("#dca06a"), np.clip(.5 + .32 * tone + .22 * grain, 0, 1))
    gap = np.minimum(yy % 64, 63 - yy % 64) < 1.6; end = (np.abs((xx + (row * 397) % N) % 512 - 1) < 2)
    s.rgb[gap | end] *= .58
    wood = s.rgb.copy()
    a = np.linspace(0, TAU, 129)[:-1]; ring = lambda r: np.stack([r * np.cos(a), r * np.sin(a)], 1)
    band = lambda r0, r1, c: s.flat(np.concatenate([ring(r1), ring(r1)[:1], ring(r0)[:1], ring(r0)[::-1]]), c)
    band(100, 117, rgb("#27408f")); band(97.5, 100, rgb("#ffd98a")); band(117, 119, rgb("#ffd98a"))
    for k in range(24):
        q = TAU * k / 24; at = (108.5 * np.cos(q), 108.5 * np.sin(q))
        if k % 2: s.flat(np.stack([at[0] + 1.8 * np.cos(a), at[1] + 1.8 * np.sin(a)], 1), rgb("#fff0cf"))
        else:
            b = np.linspace(0, TAU, 11)[:-1] + q; r = np.where(np.arange(10) % 2 == 0, 6.4, 2.8)
            s.flat(np.stack([at[0] + r * np.cos(b), at[1] + r * np.sin(b)], 1), rgb("#ffd98a"))
    for n, r, c0, c1, off in ((8, 60, "#2f9f9a", "#1f7c80", TAU / 16), (8, 86, "#fff0cf", "#f0c98c", 0), (8, 46, "#e2574a", "#b8343c", TAU / 16)):
        for k in range(n):
            q = TAU * k / n + off
            for m, c in ((1, c0), (-1, c1)):
                h = q + m * np.pi / n; s.flat(np.array([(0, 0), (r * np.cos(q), r * np.sin(q)), (r * .42 * np.cos(h), r * .42 * np.sin(h))]), rgb(c))
    s.flat(ring(11), rgb("#ffd98a")); s.flat(ring(8.5), rgb("#27408f"))
    # paint on old boards: worn, and split where they are
    wear = np.clip(gaussian_filter(rng.normal(0, 1, (N, N)), (1.6, 9)) * 3.2 - .75, 0, .75)[..., None]
    s.rgb = s.rgb * (1 - wear) + wood * wear; s.rgb[gap] *= .8
    Image.fromarray((np.clip(s.rgb, 0, 1) * 255).astype(np.uint8)).save(SITE / "deck.webp", quality=84, method=5)


if __name__ == "__main__":
    for name in sys.argv[1:] or ("skirt", "jacket", "boot", "belt", "buckle", "stocking", "deck"):
        globals()[name]()
        print(name, *((SITE / f"{name}{k}.webp").stat().st_size // 1024 for k in ("", "-detail") if (SITE / f"{name}{k}.webp").exists()), "KB")
