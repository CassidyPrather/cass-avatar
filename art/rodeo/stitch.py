"""An embroidery machine: paints shapes as thread, gold cord and stones on a sheet of cloth.

A sheet has two pictures. The colour one is what it says. The other says how the work
stands up from the cloth: red is height, green is gold, blue is stones, alpha is the
shadow the work throws on what it is sewn to. That one lights the colour (weave), and
is not written out.
Shapes are given in centimetres, y up; the sheet knows how many pixels that is.
"""
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter
from scipy.spatial import cKDTree


TAU = 2 * np.pi


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def mix(a, b, t):
    t = np.asarray(t, float)[..., None]
    return np.asarray(a) * (1 - t) + np.asarray(b) * t


def curve(points, closed=True, n=14, tension=.5):
    """Catmull-Rom through points. A point given as (x, y, 0) is a corner."""
    pts = [tuple(p) for p in points]
    p = np.array([q[:2] for q in pts], float); sharp = [len(q) > 2 for q in pts]
    m = len(p); out = []
    for i in range(m if closed else m - 1):
        a, b = p[i], p[(i + 1) % m]
        before = p[(i - 1) % m] if closed or i else a
        after = p[(i + 2) % m] if closed or i + 2 < m else b
        ta = np.zeros(2) if sharp[i] else (b - before) * tension
        tb = np.zeros(2) if sharp[(i + 1) % m] else (after - a) * tension
        if sharp[i]: ta = (b - a) * .6
        if sharp[(i + 1) % m]: tb = (b - a) * .6
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append((2 * t ** 3 - 3 * t ** 2 + 1) * a + (t ** 3 - 2 * t ** 2 + t) * ta + (-2 * t ** 3 + 3 * t ** 2) * b + (t ** 3 - t ** 2) * tb)
    if not closed:
        out.append(p[-1:])
    return np.concatenate(out)


def place(p, at=(0, 0), size=1.0, turn=0.0, flip=False):
    p = np.asarray(p, float)[..., :2] * [(-1 if flip else 1), 1]
    c, s = np.cos(turn), np.sin(turn)
    return p @ np.array([[c, s], [-s, c]]) * size + np.asarray(at)


class Sheet:
    def __init__(self, w, h, scale, origin=(0, 0), cloth=(1, 1, 1), wrap=False, seed=1):
        """scale: pixels to the centimetre, across and down. origin: the pixel where (0, 0) falls."""
        self.w, self.h, self.scale, self.origin, self.wrap = w, h, np.broadcast_to(np.asarray(scale, float), (2,)), np.asarray(origin, float), wrap
        self.rgb = np.tile(np.asarray(cloth, float), (h, w, 1))
        self.d = np.zeros((h, w, 4)); self.d[..., 3] = 1
        self.rng = np.random.default_rng(seed)
        self.T = [(np.zeros(2), 1.0, 0.0, False)]

    # where the next motifs go; nested
    def at(self, at=(0, 0), size=1.0, turn=0.0, flip=False):
        self.T.append((np.asarray(at, float), size, turn, flip)); return self

    def __enter__(self): return self
    def __exit__(self, *a): self.T.pop()

    def world(self, p):
        for at, size, turn, flip in reversed(self.T):
            p = place(p, at, size, turn, flip)
        return p

    @property
    def size(self):
        return float(np.prod([t[1] for t in self.T]))

    def pixels(self, p):
        return self.world(np.asarray(p, float)) * self.scale * [1, -1] + self.origin

    def _paint(self, poly, fill, pad=14):
        """Rasters one polygon (in pixels) with soft edges; `fill` gives colour, height, gold and stone for its crop."""
        lo = np.floor(poly.min(0)).astype(int) - pad; hi = np.ceil(poly.max(0)).astype(int) + pad
        if not self.wrap:
            lo = np.maximum(lo, 0)
        elif hi[0] - lo[0] > self.w:
            lo[0], hi[0] = 0, self.w
        lo[1] = max(lo[1], 0); hi[1] = min(hi[1], self.h)
        if not self.wrap: hi[0] = min(hi[0], self.w)
        w, h = hi - lo
        if w < 2 or h < 2:
            return
        k = 4
        im = Image.new("L", (w * k, h * k)); ImageDraw.Draw(im).polygon([tuple(q) for q in (poly - lo) * k], fill=255)
        a = np.asarray(im.resize((w, h), Image.BOX), float) / 255
        yy, xx = np.mgrid[0:h, 0:w]
        P = np.stack([xx + .5 + lo[0], yy + .5 + lo[1]], -1)
        dist = distance_transform_edt(np.pad(a > .5, 1))[1:-1, 1:-1]
        col, height, gold, stone, throw = fill(P, dist, a)
        ys = np.arange(lo[1], hi[1]); xs = np.arange(lo[0], hi[0]) % self.w
        ix = np.ix_(ys, xs)
        if throw:
            sh = gaussian_filter(np.roll(a, (3, 2), (0, 1)), 4.0) * throw
            self.d[..., 3][ix] = self.d[..., 3][ix] * (1 - sh * (1 - a))
            self.rgb[ix] = self.rgb[ix] * (1 - .45 * sh * (1 - a))[..., None]
        A = a[..., None]
        self.rgb[ix] = self.rgb[ix] * (1 - A) + np.clip(col, 0, 1) * A
        D = self.d[ix]
        new = np.stack(np.broadcast_arrays(height, gold, stone, np.ones_like(a)), -1)
        self.d[ix] = D * (1 - A) + new * A

    def shape(self, poly, colour, to=None, stitch=0.0, grad=None, pitch=.085, gold=False, puff=6.0, throw=.55, sheen=.12, line=None, long=1.1):
        """stitch: the threads' angle in degrees, or ("fan", x, y) for threads that spread from a point.
        grad: (x0, y0, x1, y1), from `colour` to `to`; for a fan it is (r0, r1) from its middle."""
        px = self.pixels(poly)
        colour = np.asarray(colour, float); to = colour if to is None else np.asarray(to, float)
        rng = self.rng; seed = rng.integers(1 << 30)
        jig = np.random.default_rng(seed).uniform(-1, 1, 4096)
        unit = self.size                                      # threads stay the same thickness whatever the motif's size
        inv = self._inverse()

        def fill(P, dist, a):
            q = inv(P)
            if isinstance(stitch, tuple):
                d = q - np.array(stitch[1:3]); r = np.linalg.norm(d, axis=-1)
                span = max(r[a > .5].max() if (a > .5).any() else 1, 1e-3)
                across, along = np.arctan2(d[..., 1], d[..., 0]) * span * .7, r
                t = (r - grad[0]) / (grad[1] - grad[0]) if grad else 0 * r
            else:
                c, s = np.cos(np.radians(stitch)), np.sin(np.radians(stitch))
                along, across = q[..., 0] * c + q[..., 1] * s, -q[..., 0] * s + q[..., 1] * c
                if grad:
                    g = np.array(grad, float); v = g[2:] - g[:2]; t = ((q - g[:2]) @ v) / (v @ v)
                else:
                    t = 0 * along
            p = across * unit / pitch; i = np.floor(p).astype(int); f = p - i
            j = jig[i % 4096]
            # long fields are filled in runs, each row starting a little on from the last
            run = along * unit / long + (i % 3) / 3 + j * .12; tip = np.abs(run - np.round(run))
            thread = np.sqrt(np.clip(1 - (2 * f - 1) ** 2, 0, 1))
            dip = smooth(.0, .10, tip)
            edge = smooth(0, puff, dist)
            t = np.clip(t + j * .13, 0, 1)
            col = mix(colour, to, t)
            col = col * (1 + sheen * (thread - .6) * 1.5 + .05 * j)[..., None] * (.80 + .20 * edge)[..., None] * (.93 + .07 * dip)[..., None]
            height = .25 + .55 * edge + .20 * thread * dip
            return col, height, float(gold), 0.0, throw
        if line is not None:
            self.shape_line(poly, line)
        self._paint(px, fill)

    def _inverse(self):
        T = list(self.T)

        def inv(P):
            q = (P - self.origin) / self.scale * [1, -1]
            for at, size, turn, flip in T:
                q = place((q - at) / size, turn=-turn)
                if flip: q = q * [-1, 1]
            return q
        return inv

    def cord(self, line, width=.12, colour=None, gold=True, closed=False, twist=.16, taper=None, throw=.5):
        """A rope laid along a line and sewn down."""
        p = self.world(np.asarray(line, float))
        if closed: p = np.concatenate([p, p[:1]])
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        n = max(6, int(d[-1] / .04)); s = np.linspace(0, d[-1], n)
        c = np.stack([np.interp(s, d, p[:, 0]), np.interp(s, d, p[:, 1])], 1)
        t = np.gradient(c, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
        nrm = np.stack([-t[:, 1], t[:, 0]], 1)
        half = np.full(n, width / 2)
        if taper is not None: half = half * np.interp(s / d[-1], np.linspace(0, 1, len(taper)), taper)
        poly = np.concatenate([c + nrm * half[:, None], (c - nrm * half[:, None])[::-1]]) * self.scale * [1, -1] + self.origin
        tree = cKDTree(c); colour = GOLD if colour is None else np.asarray(colour, float)

        def fill(P, dist, a):
            q = (P - self.origin) / self.scale * [1, -1]
            _, k = tree.query(q)
            off = np.einsum("...i,...i->...", q - c[k], nrm[k]); u = np.clip(off / (half[k] + 1e-6), -1, 1)
            ph = s[k] / twist + u * .55
            rope = np.abs(np.sin(np.pi * ph)) ** .6
            round_ = np.sqrt(np.clip(1 - u ** 2, 0, 1))
            return colour * (.72 + .30 * rope * round_)[..., None], round_ * (.45 + .55 * rope), float(gold), 0.0, throw
        self._paint(poly, fill)

    def stone(self, at, r=.16, colour=(1, 1, 1), ring=True):
        a = np.linspace(0, TAU, 33)[:-1]
        if ring:
            q = np.stack([np.cos(a), np.sin(a)], 1) * (r * 1.32) + np.asarray(at)
            self._paint(self.pixels(q), lambda P, dist, m: (np.broadcast_to(rgb("#ffd36b"), P.shape[:-1] + (3,)), smooth(0, 3, dist), 1.0, 0.0, .5))
        q = np.stack([np.cos(a), np.sin(a)], 1) * r + np.asarray(at)
        c = self.pixels(np.asarray([at], float))[0]
        colour = np.asarray(colour, float)

        def fill(P, dist, m):
            d = (P - c) / (r * self.size * self.scale); ang = np.arctan2(d[..., 1], d[..., 0]); rr = np.linalg.norm(d, axis=-1)
            facet = np.floor(ang / TAU * 8 + .5) % 2
            table = rr < .5
            v = np.where(table, 1.10, .80 + .30 * facet) + .25 * np.exp(-((d[..., 0] + .3) ** 2 + (d[..., 1] + .35) ** 2) / .03)
            return colour * v[..., None], np.where(table, .9, .5 + .3 * facet), 0.0, 1.0, .4
        self._paint(self.pixels(q), fill, pad=6)

    def flat(self, poly, colour, gold=False, height=0.0, throw=0.0):
        self._paint(self.pixels(poly), lambda P, dist, a: (np.broadcast_to(np.asarray(colour, float), P.shape[:-1] + (3,)), height * smooth(0, 4, dist), float(gold), 0.0, throw))

    def weave(self, amount=.02, pitch=3):
        """The cloth's own grain, only where nothing is sewn on it."""
        y, x = np.mgrid[0:self.h, 0:self.w]
        g = (((x + y) // pitch) % 2) * amount - amount / 2
        self.rgb *= (1 + g * (self.d[..., 0] < .02))[..., None]

    def save(self, name, size=None, quality=88):
        picture = Image.fromarray((np.clip(self.rgb, 0, 1) * 255 + .5).astype(np.uint8))
        if size: picture = picture.resize(size, Image.LANCZOS)
        picture.save(f"{name}-color.webp", quality=quality, method=5)


# --- motifs, each about the origin and a few centimetres across ----------
CREAM, BUTTER, CORAL, RED, WINE, PINK, BLUSH = map(rgb, ("#fff4de", "#ffe0a0", "#f4705a", "#d63a3e", "#8f1f3c", "#ff9f8c", "#ffd2c2"))
TEAL, MINT, FOREST, GOLD, SKY, NIGHT, DUSK = map(rgb, ("#2fb5ac", "#a8ead2", "#157068", "#ffd36b", "#8fc6ff", "#26388a", "#1b2766"))


def petal(a, r, wide, seed=0, lip=.10):
    """One petal from the middle outwards: narrow at the heart, broad and dented at the lip."""
    u = np.linspace(-1, 1, 25)
    rim = r * (1 - .16 * u ** 4 - lip * np.exp(-(u / .28) ** 2)) * (1 + .035 * np.sin(u * 7 + seed))
    ang = a + u * wide / 2
    out = np.stack([rim * np.cos(ang), rim * np.sin(ang)], 1)
    base = np.stack([.12 * r * np.cos(ang[::-1]), .12 * r * np.sin(ang[::-1])], 1)
    return np.concatenate([out, base])


def rose(s, at=(0, 0), size=1.0, turn=0.0, tones=(WINE, RED, CORAL, PINK, BLUSH)):
    """Three rings of petals round a curled heart; about 2 across."""
    deep, dark, body, light, lip = tones
    with s.at(at, size, turn):
        for ring, (n, r, wide, c0, c1) in enumerate(((5, 1.0, 1.55, dark, lip), (5, .76, 1.60, deep, light), (3, .52, 2.35, deep, body))):
            for k in range(n):
                a = TAU * k / n + ring * .63
                s.shape(petal(a, r, wide, k + ring), c0, c1, ("fan", 0, 0), (r * .42, r * .98), throw=.9, puff=5)
        a = np.linspace(0, TAU * 1.6, 60); r = np.linspace(.03, .27, 60)
        c = np.linspace(0, TAU, 25)[:-1]
        s.shape(np.stack([.31 * np.cos(c), .31 * np.sin(c)], 1), dark, deep, ("fan", 0, 0), (.05, .3), throw=.8)
        s.cord(np.stack([r * np.cos(a), r * np.sin(a)], 1), .10 * s.size, light, gold=False, twist=.09, throw=.3)


def bud(s, at=(0, 0), size=1.0, turn=0.0):
    with s.at(at, size, turn):
        s.shape(curve([(0, -.1), (.34, .25), (.22, .75), (0, 1.02, 0), (-.22, .75), (-.34, .25)]), RED, PINK, 90, (0, .1, 0, 1))
        s.shape(curve([(-.02, 0), (.12, .5), (-.02, .95, 0), (-.24, .6), (-.27, .25)]), CORAL, BLUSH, 80, (0, .1, 0, 1), throw=.6)
        for m in (1, -1):
            s.shape(curve([(0, -.14), (.20 * m, .0), (.42 * m, .52, 0), (.12 * m, .32)]), FOREST, MINT, 60 * m, (0, 0, .3 * m, .5))


def leaf(s, at=(0, 0), size=1.0, turn=0.0, tones=(FOREST, TEAL, MINT), bend=.12):
    """Points along +x, 1 long: two halves sewn on the slant, and a gold vein."""
    with s.at(at, size, turn):
        t = np.linspace(0, 1, 18); mid = np.stack([t, bend * np.sin(np.pi * t)], 1); w = .30 * np.sin(np.pi * t ** .75) * (1 - .15 * t)
        for m, c0, c1 in ((1, tones[1], tones[2]), (-1, tones[0], tones[1])):
            edge = mid + np.stack([0 * t, w * m], 1)
            s.shape(np.concatenate([mid, edge[::-1]]), c0, c1, 42 * m, (0, 0, .9, w.max() * m), throw=.7)
        s.cord(mid[1:-2], .055, taper=[1, .4], twist=.10)


def star(s, at=(0, 0), size=1.0, turn=0.0, points=5, waist=.44, tones=(GOLD, CREAM), stone=None):
    """Each arm in two halves, one lit and one in shade, as a cut stone is."""
    with s.at(at, size, turn):
        for k in range(points):
            a = TAU * k / points + np.pi / 2; h = np.pi / points
            tip = np.array([np.cos(a), np.sin(a)])
            for m in (1, -1):
                dent = waist * np.array([np.cos(a + h * m), np.sin(a + h * m)])
                s.shape(np.array([(0, 0), tip, dent]), tones[0] if m > 0 else tones[1], stitch=np.degrees(a + h * m * 1.6), puff=4, throw=.6, sheen=.16)
        if stone is not None:
            s.stone((0, 0), .20, stone)


def spark(s, at, size, turn=0.0, colour=CREAM):
    """A four-pointed glint."""
    with s.at(at, size, turn):
        a = np.linspace(0, TAU, 65)[:-1]; r = .10 + .90 * np.abs(np.cos(2 * a)) ** 7
        r = r * np.where(np.abs(np.sin(a)) > .7, 1.0, .72)
        s.shape(np.stack([r * np.cos(a), r * np.sin(a)], 1), colour, stitch=45, puff=3, throw=.5)


def moon(s, at=(0, 0), size=1.0, turn=0.0):
    """A crescent opening to the right, unit radius, with a face of craters and a rope round it."""
    with s.at(at, size, turn):
        a = np.linspace(.62, TAU - .62, 60); b = np.linspace(TAU - 1.02, 1.02, 50)
        inner = np.stack([.42 + .74 * np.cos(b), .74 * np.sin(b)], 1)
        outer = np.stack([np.cos(a), np.sin(a)], 1)
        s.shape(np.concatenate([outer, inner]), GOLD, CREAM, 28, (-1, -.7, .3, .8), throw=.9, puff=9, long=.9)
        for x, y, r in ((-.68, .30, .10), (-.76, -.10, .065), (-.52, -.52, .085), (-.40, .70, .055)):
            c = np.linspace(0, TAU, 21)[:-1]
            s.shape(np.stack([x + r * np.cos(c), y + r * np.sin(c)], 1), rgb("#f2b85c"), BUTTER, 28, (x - r, y - r, x + r, y + r), throw=.25, puff=3)
        s.cord(np.concatenate([outer, inner]) * 1.0, .11, closed=True)


def rabbit(s, at=(0, 0), size=1.0, turn=0.0, flip=False, scarf=(CORAL, RED), outline=True):
    """A rabbit at full stretch, going right, in a bandana. About 15 long at size 1."""
    W, G, D = CREAM, rgb("#f3cfae"), rgb("#d99f86")
    parts = dict(
        ear2=[(3.3, 2.3), (1.7, 3.5), (-.3, 4.1), (-1.2, 3.9, 0), (.2, 2.9), (2.3, 1.7)],
        fore2=[(2.2, .2), (3.9, -.2), (5.7, -.1), (7.2, .5), (7.5, .1), (6.0, -.95), (4.0, -1.3), (2.2, -1.0)],
        hind2=[(-3.2, -.2), (-4.6, -1.1), (-6.3, -1.3), (-7.8, -.9), (-8.2, -1.35), (-7.0, -2.1), (-5.0, -2.3), (-2.8, -1.6)],
        tail=[(-4.7, .6), (-5.5, .5), (-6.1, 1.0), (-6.0, 1.7), (-5.3, 2.0), (-4.5, 1.7), (-4.1, 1.1)],
        body=[(3.6, 1.3), (2.0, 1.85), (-.2, 2.15), (-2.6, 2.0), (-4.4, 1.2), (-5.0, -.1), (-4.2, -1.4), (-2.4, -1.5), (-.2, -1.0), (1.8, -1.25), (3.3, -.7), (4.0, .4)],
        haunch=[(-1.6, .9), (-3.2, 1.25), (-4.7, .5), (-5.0, -.8), (-6.2, -2.0), (-8.1, -2.4), (-8.7, -2.95), (-7.9, -3.45), (-5.6, -3.0), (-3.4, -2.1), (-1.7, -1.4), (-1.0, -.2)],
        fore=[(1.6, .6), (3.0, .3), (4.6, -.9), (6.3, -1.25), (6.9, -1.75), (6.2, -2.25), (4.2, -2.15), (2.3, -1.35), (1.2, -.5)],
        head=[(3.0, 2.2), (4.0, 2.95), (5.2, 2.75), (6.2, 2.0), (6.65, 1.35), (6.2, .75), (5.0, .45), (3.6, .55), (2.8, 1.2)],
        ear=[(4.1, 2.5), (3.1, 4.0), (1.3, 5.0), (.2, 5.2, 0), (1.0, 4.0), (2.6, 2.6), (3.4, 2.0)],
        inner=[(3.55, 2.75), (2.8, 3.8), (1.5, 4.55), (.85, 4.75, 0), (1.6, 3.85), (2.9, 2.7)],
    )
    c = {k: curve(v) for k, v in parts.items()}
    with s.at(at, size, turn, flip):
        if outline:            # one dark edge behind the lot, so it reads against anything
            for k in ("ear2", "fore2", "hind2", "tail", "body", "haunch", "fore", "head", "ear"):
                m = c[k].mean(0); q = c[k]; t = np.roll(q, -1, 0) - np.roll(q, 1, 0); n = np.stack([t[:, 1], -t[:, 0]], 1); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
                area = np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])
                s.flat(q + n * np.sign(area) * .30, rgb("#151d4f"), throw=.6)
        s.shape(c["ear2"], D, G, 155, (2, 2, 0, 4), throw=.3)
        s.shape(c["fore2"], G, D, 5, (3, 0, 7, 0), throw=.3)
        s.shape(c["hind2"], D, G, 10, (-3, 0, -8, 0), throw=.3)
        s.shape(c["tail"], W, G, ("fan", -4.6, 1.0), (.4, 1.8), throw=.3)
        s.shape(c["body"], G, W, 8, (0, -1.4, 0, 1.0), throw=.4, puff=10)
        s.shape(c["haunch"], W, G, 30, (-3, 1, -5.5, -2.6), throw=.8, puff=9)
        s.shape(c["fore"], W, G, -25, (2, .5, 5, -2), throw=.7, puff=8)
        s.shape(c["head"], G, W, 12, (4.4, .4, 4.6, 2.0), throw=.7, puff=9)
        s.shape(c["ear"], W, G, 145, (4, 2.4, .6, 5), throw=.7)
        s.shape(c["inner"], PINK, BLUSH, 145, (3.5, 2.6, 1, 4.6), throw=.1, puff=4)
        # bandana: a band at the neck and two ends blown back
        s.shape(curve([(1.9, 1.75), (.4, 2.25), (-1.0, 2.0, 0), (-.2, 1.35), (1.5, 1.0)]), scarf[1], scarf[0], 170, (1.8, 1.4, -.8, 1.8))
        s.shape(curve([(1.9, 1.5), (.6, 1.25), (-.7, .55, 0), (.5, .35), (1.9, .8)]), scarf[0], PINK, 200, (1.8, 1.2, -.6, .5))
        s.shape(curve([(3.05, 2.25), (3.35, 1.5), (3.3, .7), (2.9, -.55, 0), (2.0, .3), (1.65, 1.2), (2.2, 2.0)]), scarf[0], scarf[1], 100, (3, 2, 2.4, -.4), throw=.7)
        for x, y in ((2.55, 1.35), (2.9, .75), (2.2, .75), (2.7, .15)):
            s.stone((x, y), .13, CREAM, ring=False)
        e = np.linspace(0, TAU, 21)[:-1]
        s.flat(np.stack([5.05 + .27 * np.cos(e), 1.95 + .36 * np.sin(e)], 1), rgb("#1a1f45"), height=.5)
        s.flat(np.stack([5.13 + .09 * np.cos(e), 2.07 + .11 * np.sin(e)], 1), (1, 1, 1), height=.6)
        s.shape(np.stack([4.75 + .38 * np.cos(e), 1.22 + .24 * np.sin(e)], 1), PINK, stitch=0, throw=0, puff=3)
        s.flat(np.stack([6.5 + .17 * np.cos(e), 1.52 + .13 * np.sin(e)], 1), rgb("#e06a6a"), height=.5)
        s.cord([(6.35, 1.2), (6.1, 1.0), (5.8, 1.02)], .07, rgb("#8a4a50"), gold=False, throw=0)


def swirl(at, size, turns=1.6, start=0.0, hand=1):
    """A line that rolls up to a point."""
    t = np.linspace(0, 1, 60); r = size * (1 - t) ** 1.1 + .02 * size
    a = start + hand * TAU * turns * t
    return np.stack([at[0] + r * np.cos(a), at[1] + r * np.sin(a)], 1)
