"""The new face, made from formulas.

Why it is built this way
------------------------
The face this replaces gets its shapes from whole drawn mouths: a smile and an
"aa" each move the lips to a finished pose, and both at once move them twice.
Here a mouth is two things that never fight:

  * a *line*, c(s): where the closed lips lie from corner to corner; and
  * a *gap*, gu(s) and gl(s) >= 0: how far each lip has left that line.

An expression that says something with the shape of the mouth moves the line,
and takes both lips with it. Speech only ever adds gap (and draws the corners
in or out). Blendshapes add up, so for any mix the upper lip stands above the
lower one by the sum of gaps that are none of them negative: the lips cannot
cross, whatever is held at the same time. The skin follows by a harmonic
(Laplace) solve from the lips and lids, which is linear too. check_face.py
measures the result.

Everything is a function of a State; a blendshape is a function that edits
one, and its offsets are the difference it makes.
"""
import copy
import pathlib

import numpy as np
from scipy.interpolate import RectBivariateSpline
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import splu
from scipy.spatial import Delaunay, cKDTree

from lib import Mesh, grid_tris, join, mix, normals, rgb, smooth

C = np.array([0.0, -0.02, 1.60])          # the middle of the skull; every contour below is about it
D = np.pi / 180

# --- the design: what one face has that another has not. designs.py has the variants; lengths are metres
BASE = dict(
    # the skull: cheeks fuller by `cheek`, the chin let down by `chin`, the jaw narrowed by `jaw` (all may be negative)
    cheek=0.0, chin=0.0, jaw=0.0, nose=(1.5610, .0052),
    # an eye: its middle, half its width, how far the lids stand from the middle and how square they are, the slant from
    # the inner corner to the outer, and `skew`, which moves the highest point outwards
    eye=(.0530, 1.5770), eye_w=.0250, up=.0225, lo=.0165, up_shape=(2.6, .60), lo_shape=(2.5, .66), slant=.0020, skew=0.0,
    # the lash: thickness at the inner corner, the middle and the outer corner; the wing beyond the corner (length, angle
    # in degrees up from sideways); spikes (where, angle, length, width); the lower lash's strength; the crease's height
    lash=(.0012, .0050, .0062), wing=(.0060, -25), spikes=(), under=1.0, crease=.0085, lash_col=("#4a2415", "#a4622f"),
    # the iris and its lights: (kind, x, z, width, height, turn)
    iris=(.0172, .0225), iris_at=(-.0010, .0010), pupil_z=0.0,
    shines=(("oval", -.0052, .0080, .0046, .0058, .3), ("star", .0056, -.0080, .0034, .0040, 0), ("oval", .0020, -.0120, .0012, .0014, 0)),
    lid_shade=.0070,
    # brow: middle, half its length, thickness, arch, slope in radians (positive: outer end down)
    brow=(.0500, 1.6200), brow_len=.0180, brow_thick=.0036, brow_arch=.0036, brow_tilt=0.0, brow_col=("#9a5a24", "#c98232"),
    # mouth: height, size of everything about it, half its width before that, how far the corners rise
    mouth_z=1.5240, mouth_size=.86, mouth_w=.0138, mouth_curve=.0022, lip_line=1.0, underlip=0.0,
    blush=.42, blush_at=(.0640, 1.5480), freckles=0, mole=None, nose_mark=1.0,
)
DESIGN = dict(BASE)

# The skull is Akane's (CC0, see CREDITS.md): its distance from C by direction, with the eyes, the nose and the neck filled over.
SKULL = np.load(pathlib.Path(__file__).with_name("skull.npy")).astype(float)
NOSE = BASE["nose"]                       # height of its tip, and how far it stands out


def _radius():
    el, az = np.linspace(-90, 90, 181) * D, np.linspace(0, np.pi, 121)
    A, E = np.meshgrid(az, el, indexing="ij")
    bump = lambda a, e, sa, se: np.exp(-0.5 * ((A / D - a) / sa) ** 2 - 0.5 * ((E / D - e) / se) ** 2)
    r = SKULL + DESIGN["cheek"] * bump(48, -26, 20, 13) - DESIGN["jaw"] * bump(62, -40, 24, 16) + DESIGN["chin"] * bump(0, -48, 26, 13)
    return RectBivariateSpline(az, el, r, kx=3, ky=3)


RADIUS = _radius()


def _nose(x, z):
    dz = z - NOSE[0]
    s = np.where(dz > 0, .0115, .0042)
    return NOSE[1] * np.exp(-0.5 * (x / .0050) ** 2 - 0.5 * (dz / s) ** 2)


def on_head(az, el):
    """The head's surface in a direction: az round from the front (+ is the character's left), el up."""
    r = RADIUS.ev(np.abs(az), el)
    p = C + r[..., None] * np.stack([np.sin(az) * np.cos(el), -np.cos(az) * np.cos(el), np.sin(el)], -1)
    p[..., 1] -= _nose(p[..., 0], p[..., 2]) * (np.abs(az) < 1.2)
    return p


def _front(x, z):
    """y of the front of the head at (x, z), without the nose: found by halving along y."""
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    lo, hi = np.full(x.shape, -0.16), np.full(x.shape, C[1])
    for _ in range(34):
        y = (lo + hi) / 2
        q = np.stack([x - C[0], y - C[1], z - C[2]], -1)
        r = np.linalg.norm(q, axis=-1)
        inside = r < RADIUS.ev(np.abs(np.arctan2(q[..., 0], -q[..., 1])), np.arcsin(np.clip(q[..., 2] / r, -1, 1)))
        hi, lo = np.where(inside, y, hi), np.where(inside, lo, y)
    return (lo + hi) / 2


def _front_table():
    x, z = np.linspace(-.1125, .1125, 301), np.linspace(1.485, 1.725, 321)
    return RectBivariateSpline(x, z, _front(*np.meshgrid(x, z, indexing="ij")), kx=1, ky=1)


FRONT = _front_table()


def front(x, z):
    """y of the front of the head at (x, z)."""
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    return FRONT.ev(np.clip(x, -.1125, .1125), np.clip(z, 1.485, 1.725)) - _nose(x, z)


# --- colours -------------------------------------------------------------
SKIN = rgb("#ffe2d0")
BLUSH = rgb("#ff9c8f")
LINE = rgb("#4a1f1c")
LASH, LASH_TIP = rgb("#33160f"), rgb("#8a4322")
LIP = rgb("#6a2422")

# --- the face at rest ----------------------------------------------------
S_EYE = np.sin(np.pi / 2 * np.linspace(-1, 1, 27))      # -1 the inner corner, 1 the outer
S_LIP = np.sin(np.pi / 2 * np.linspace(-1, 1, 41))      # -1 the character's right, 1 the left
EYE, EYE_W, MOUTH_Z, SIZE, BROW_AT = np.array(BASE["eye"]), BASE["eye_w"], BASE["mouth_z"], BASE["mouth_size"], BASE["brow"]


def use(**design):
    """Makes every later State, Skin and build() that of this design: BASE with changes."""
    global RADIUS, FRONT, NOSE, EYE, EYE_W, MOUTH_Z, SIZE, BROW_AT
    unknown = set(design) - set(BASE)
    assert not unknown, unknown
    DESIGN.clear(); DESIGN.update(BASE); DESIGN.update(design)
    NOSE, EYE, EYE_W = DESIGN["nose"], np.array(DESIGN["eye"]), DESIGN["eye_w"]
    MOUTH_Z, SIZE, BROW_AT = DESIGN["mouth_z"], DESIGN["mouth_size"], DESIGN["brow"]
    RADIUS = _radius()
    FRONT = _front_table()


def _tilt():
    return DESIGN["slant"] * S_EYE


class Eye:
    def __init__(self):
        s = S_EYE
        d, tilt = DESIGN, _tilt()
        (p, q), (pl, ql) = d["up_shape"], d["lo_shape"]
        self.up = tilt + d["up"] * (1 - np.abs(s) ** p) ** q * (1 + d["skew"] * s)
        self.lo = tilt - d["lo"] * (1 - np.abs(s) ** pl) ** ql * (1 + .10 * s)
        self.x = EYE_W * s
        self.lash, self.lash_up, self.crease = 1.0, 1.0, 1.0
        self.iris = dict(scale=1.0, sx=1.0, dx=0.0, dz=0.0, shine=1.0, sparkle=0.0)
        self.show = dict(iris=1.0, heart=0.0, star=0.0, swirl=0.0, cross=0.0, dot=0.0, ex=0.0)
        self.brow = dict(dx=0.0, dz=0.0, tilt=0.0, arch=0.0, thick=1.0, inner=0.0)


class State:
    def __init__(self):
        self.eye = {"L": Eye(), "R": Eye()}
        s = S_LIP
        self.w, self.dx, self.dz = DESIGN["mouth_w"], 0.0, 0.0
        self.c = DESIGN["mouth_curve"] * s ** 2 - .0004
        self.gu, self.gl = np.zeros_like(s), np.zeros_like(s)
        self.jaw, self.teeth, self.under, self.tongue, self.lick, self.fang, self.puff = 0.0, 1.0, 0.0, 1.0, 0.0, 0.0, 0.0
        self.shade = 1.0
        self.marks = {}


# --- the shapes ----------------------------------------------------------
def dome(s, p=2.0, q=.6):
    return (1 - np.abs(s) ** p) ** q


def mouth(w=0.0, c=None, up=0.0, lo=0.0, p=2.0, q=.6, jaw=None, dz=0.0, dx=0.0, **more):
    """A mouth shape: lips parted by `up` and `lo` metres, corners out by w, the line moved by c(s)."""
    def edit(st):
        st.w += w * (DESIGN["mouth_w"] / .0152 if w < 0 else 1)      # a small mouth has less to draw in
        st.dx += dx; st.dz += dz
        if c is not None:
            st.c = st.c + c(S_LIP)
        st.gu = st.gu + up * dome(S_LIP, p, q)
        st.gl = st.gl + lo * dome(S_LIP, p, q)
        st.jaw += lo * .62 if jaw is None else jaw
        for k, v in more.items():
            setattr(st, k, getattr(st, k) + v)
    return edit


def eyes(fn, sides="LR"):
    def edit(st):
        for side in sides:
            fn(st.eye[side])
    return edit


def _close(e, line, lo_share, lash_up):
    """Both lids to one line: the lower comes `lo_share` of the way to where it is, the upper all the way."""
    e.up = line.copy()
    e.lo = line.copy() if lo_share else e.lo
    e.lash_up += lash_up


def blink(e):
    line = _tilt() - DESIGN["lo"] * .70 * (1 - np.abs(S_EYE) ** 2.2) ** .9
    e.up, e.lo = line.copy(), line - .0002
    e.lash_up, e.crease = -.55, 1.5
    e.iris["shine"] = 0.0


def happy(e):
    line = _tilt() * .6 - .0030 + DESIGN["up"] * .60 * (1 - np.abs(S_EYE) ** 1.9) ** .85
    e.up, e.lo = line.copy(), line - .0002
    e.lash_up, e.crease = 1.0, .2


def lids(up=1.0, lo=1.0, slope=0.0, flat=None):
    """Lids moved by a share of where they rest. slope > 0 lowers the outer end of the upper lid."""
    def fn(e):
        tilt = _tilt()
        u = tilt + (e.up - tilt) * up - slope * (S_EYE * .5 + .1) * (1 - np.abs(S_EYE) ** 4)
        if flat is not None:
            u = np.minimum(u, u * .12 + (tilt + flat) * .88) if up == 1.0 else u
        e.lo = tilt + (e.lo - tilt) * lo
        e.up = np.maximum(u, e.lo + .0004)
    return fn


def set_iris(**kw):
    def fn(e):
        for k, v in kw.items():
            e.iris[k] = v
    return fn


def instead(name, shut=False):
    """Another drawing in place of the iris, or of the whole eye."""
    def fn(e):
        e.show["iris"] = 0.0
        e.show[name] = 1.0
        if shut:
            mid = (e.up + e.lo) / 2 * .4
            e.up, e.lo = mid, mid.copy()
            e.lash, e.crease = 0.0, 0.0
            e.iris["shine"] = 0.0
    return fn


def brow(**kw):
    def fn(e):
        for k, v in kw.items():
            e.brow[k] += v
    return fn


def mark(name):
    def edit(st):
        st.marks[name] = 1.0
    return edit


def look(dx, dz):
    def edit(st):
        for side in "LR":
            st.eye[side].iris["dx"] += dx
            st.eye[side].iris["dz"] += dz
    return edit


def _bump(s, at, width):
    return np.exp(-0.5 * ((s - at) / width) ** 2)


MORPHS = {
    # Speech. Gap and width only; the line is the expression's.
    "vrc.v_pp": mouth(w=-.0022, c=lambda s: -.0012 * s ** 2, dz=.0002),
    "vrc.v_ff": mouth(w=-.0010, up=.0016, lo=.0010, q=.5),
    "vrc.v_th": mouth(w=-.0010, up=.0012, lo=.0040),
    "vrc.v_dd": mouth(w=.0000, up=.0014, lo=.0044, q=.55),
    "vrc.v_kk": mouth(w=-.0006, up=.0014, lo=.0058, q=.55),
    "vrc.v_ch": mouth(w=-.0046, up=.0024, lo=.0044, q=.5),
    "vrc.v_ss": mouth(w=.0010, up=.0012, lo=.0020, p=3, q=.5),
    "vrc.v_nn": mouth(w=-.0008, up=.0010, lo=.0026),
    "vrc.v_rr": mouth(w=-.0050, up=.0016, lo=.0046, q=.5),
    "vrc.v_aa": mouth(w=-.0008, up=.0028, lo=.0138, p=2.2, q=.62),
    "vrc.v_e": mouth(w=.0018, up=.0018, lo=.0074, p=2.6, q=.6),
    "vrc.v_ih": mouth(w=.0026, up=.0016, lo=.0046, p=3, q=.55),
    "vrc.v_oh": mouth(w=-.0056, up=.0036, lo=.0106, q=.5, teeth=-.45),
    "vrc.v_ou": mouth(w=-.0074, up=.0026, lo=.0048, q=.5, teeth=-.6),
    # What a mouth can say without words. Each moves the line; those that are open bring their own gap.
    "mouth_smile_L": mouth(w=.0008, c=lambda s: .0040 * np.clip(s, 0, 1) ** 1.8 - .0005),
    "mouth_smile_R": mouth(w=.0008, c=lambda s: .0040 * np.clip(-s, 0, 1) ** 1.8 - .0005),
    "mouth_grin": mouth(w=.0098, c=lambda s: .0072 * s ** 2 - .0030, up=.0024, lo=.0066, p=2.8, q=.62, jaw=.0022, teeth=1.15),
    "mouth_happy": mouth(w=.0030, c=lambda s: .0030 * s ** 2 - .0006, up=.0014, lo=.0108, p=2.6, q=.62),
    "mouth_laugh": mouth(w=.0090, c=lambda s: .0070 * s ** 2 - .0016, up=.0034, lo=.0155, p=2.8, q=.62, teeth=.35),
    "mouth_frown": mouth(w=-.0014, c=lambda s: -.0062 * s ** 2 + .0024),
    "mouth_pout": mouth(w=-.0052, c=lambda s: -.0046 * s ** 2 + .0020, dz=.0006),
    "mouth_flat": mouth(w=.0030, c=lambda s: -.0021 * s ** 2 + .0004),
    "mouth_wavy": mouth(w=.0024, c=lambda s: -.0021 * s ** 2 + .0024 * np.sin(s * 9.4) * (1 - s ** 6)),
    "mouth_cat": mouth(w=.0004, c=lambda s: .0004 - .0050 * np.abs(np.sin(np.pi * s)) ** .85 + .0012 * s ** 2),
    "mouth_grit": mouth(w=.0060, c=lambda s: -.0040 * s ** 2 + .0012, up=.0034, lo=.0046, p=5, q=.5, jaw=.001, teeth=.35, under=1.0),
    "mouth_shout": mouth(w=.0040, c=lambda s: -.0090 * s ** 2 + .0042, up=.0040, lo=.0112, p=3, q=.6, teeth=.3),
    "mouth_gasp": mouth(w=-.0048, up=.0034, lo=.0080, q=.5, teeth=-.75),
    "mouth_tongue": mouth(lick=1.0),
    "mouth_fang": mouth(fang=1.0),
    "mouth_side_L": mouth(dx=.0062, w=-.0014),
    "mouth_side_R": mouth(dx=-.0062, w=-.0014),
    "cheek_puff": mouth(puff=1.0),
    "look_L": look(.0066, 0), "look_R": look(-.0066, 0), "look_U": look(0, .0050), "look_D": look(0, -.0050),
}
for _side in "LR":
    _in = {"L": -1, "R": 1}[_side]
    for _name, _fn in {
        "eye_blink": blink, "eye_happy": happy,
        "eye_half": lids(up=.52), "eye_squint": lids(up=.90, lo=.42), "eye_wide": lambda e: (lids(up=1.17, lo=1.08)(e), set_iris(scale=.90)(e)),
        "eye_angry": lids(up=.92, lo=.82, slope=-.0105), "eye_sad": lids(up=.86, lo=1.0, slope=.0100),
        "eye_smug": lids(flat=.0052, lo=.86),
        "iris_small": set_iris(scale=.62), "iris_big": set_iris(scale=1.13), "iris_dull": set_iris(shine=0.0), "iris_sparkle": set_iris(sparkle=1.0, scale=1.08),
        "eye_heart": instead("heart"), "eye_star": instead("star"), "eye_swirl": instead("swirl"),
        "eye_cross": instead("cross", True), "eye_dot": instead("dot", True), "eye_ex": instead("ex", True),
        "brow_up": brow(dz=.0062, arch=.0012), "brow_down": brow(dz=-.0062, arch=-.0006),
        "brow_angry": brow(dz=-.0042, tilt=-.46, dx=-.0030, arch=-.0006, thick=.12), "brow_sad": brow(dz=.0014, tilt=.40, dx=-.0014, arch=-.0010),
        "brow_worry": brow(dz=.0030, inner=.0050), "brow_flat": brow(arch=-.0032, dz=-.0012),
    }.items():
        MORPHS[f"{_name}_{_side}"] = eyes(_fn, _side)

FACE_MARKS = ("blush", "hatch", "flush", "gloom", "well", "stream", "drool")
for _m in FACE_MARKS:
    MORPHS["mark_" + _m] = mark(_m)


# --- parts ---------------------------------------------------------------
class Part:
    """Vertices given by place(state) -> x, z and how far in front of (-) or behind (+) the skin."""

    def __init__(self, name, material, place, tri, col, uv=None, only=None):
        self.name, self.material, self.place, self.tri, self.col, self.uv = name, material, place, np.asarray(tri), np.asarray(col, float), uv

    def at(self, st):
        x, z, d = (np.asarray(a, float).reshape(-1) for a in self.place(st))
        return np.stack([x, front(x, z) + d, z], 1)


def eye_curve(st, side, which, s=None):
    """x, z along a lid, s from the inner corner to the outer; s may run a little past the corners."""
    e, sign = st.eye[side], 1.0 if side == "L" else -1.0
    v = getattr(e, which)
    if s is None:
        s, z = S_EYE, v
    else:
        z = np.interp(s, S_EYE, v)
    return sign * (EYE[0] + EYE_W * s), EYE[1] + z


def lip_curve(st, which, s=None):
    s0 = S_LIP
    z = SIZE * (st.c + (st.gu if which == "up" else -st.gl))
    if s is not None:
        z = np.interp(np.clip(s, -1, 1), s0, z)
    else:
        s = s0
    return st.dx + SIZE * st.w * s, MOUTH_Z + st.dz + z


def even_curve(st, which, s):
    """The lip without its wiggles, for what sits behind it: a parabola through the lip's middle and corners' height."""
    z = SIZE * (st.c + (st.gu if which == "up" else -st.gl))
    k = np.polyfit(S_LIP ** 2, z, 1)
    return MOUTH_Z + st.dz + np.polyval(k, s ** 2)


def strip(cols, rows=2):
    return grid_tris(rows, cols)


def lash_parts(side):
    out, d0 = [], DESIGN
    sign = 1.0 if side == "L" else -1.0
    LASH, LASH_TIP = rgb(d0["lash_col"][0]), rgb(d0["lash_col"][1])
    # One band along the lid, thick as the design says, running on past the outer corner as the wing.
    n, m = 40, 9
    s = np.linspace(-1.0, 1.0, n)
    a, b, c = d0["lash"]
    thick = np.interp(s, [-1, 0, .7, 1], [a, b, c, c]) * smooth(-1.06, -.86, s)
    length, angle = d0["wing"]
    w = np.linspace(0, 1, m + 1)[1:]
    total = n + m
    along = np.r_[s, 1 + .3 * w]
    col = mix(LASH_TIP, LASH, smooth(-1.0, -.45, along) * (1 - .5 * smooth(.9, 1.3, along)))

    def band(st):
        e = st.eye[side]
        x, z = eye_curve(st, side, "up", s)
        x = np.abs(x)
        # Thickness lies across the lid, so the band goes round the corner instead of thinning there.
        k = np.exp(-0.5 * (np.arange(-4, 5) / 2) ** 2); k /= k.sum()
        blur = lambda v: np.convolve(np.pad(v, 4, mode="reflect", reflect_type="odd"), k, "valid")
        tx, tz = np.gradient(blur(x)), np.gradient(blur(z))
        h = np.hypot(tx, tz) + 1e-9
        nx, nz = -tz / h, tx / h
        nx, nz = nx * .55, np.maximum(nz, .25)
        open_ = np.clip(e.lash_up, -1, 1)
        up_share, down = .80 + .20 * open_, .0007 + .30 * thick * np.clip(-open_, 0, 1)
        g = thick * e.lash
        # the wing: from the corner, out and to its angle; a closed eye's points down
        ang = angle * D if open_ > 0 else -abs(angle) * D * .4 - .35
        wx, wz = x[-1] + np.cos(ang) * length * w, z[-1] + np.sin(ang) * length * w + (c * .35) * (1 - w) * np.sign(open_)
        taper = (1 - w) ** .75
        lx, lz = np.r_[x - nx * down * e.lash, wx - np.sin(-ang) * 0], np.r_[z - nz * down * e.lash, wz - c * .45 * taper * e.lash]
        hx, hz = np.r_[x + nx * g * up_share, wx], np.r_[z + nz * g * up_share, wz + c * .55 * taper * e.lash]
        mx, mz = (lx + hx) / 2, (lz + hz) / 2
        back = (1 - e.lash) * .006
        return sign * np.stack([lx, mx, hx]), np.stack([lz, mz, hz]), np.stack([np.full(total, -.0006), np.full(total, -.0018), np.full(total, -.0006)]) + back
    out.append(Part("lash", "line", band, strip(total, 3), np.concatenate([LASH + 0 * col, mix(col, LASH, .45), mix(col, LASH_TIP, .55)])))

    for at, angle_, length_, width in d0["spikes"]:
        t = np.linspace(0, 1, 7)
        ox, oz = np.cos(angle_ * D), np.sin(angle_ * D)

        def spike(st, at=at, ox=ox, oz=oz, length=length_, width=width, t=t):
            e = st.eye[side]
            x, z = eye_curve(st, side, "up", np.array([at]))
            lift = np.clip(e.lash_up, -1, 1)
            base = z[0] + np.interp(at, s, thick) * .45 * lift
            cx = np.abs(x[0]) + ox * length * t
            cz = base + length * oz * lift * t ** 1.3
            half = width / 2 * (1 - t) ** .8 * e.lash
            nx, nz = -oz * lift, ox
            n_ = np.hypot(nx, nz) + 1e-9
            nx, nz = nx / n_, nz / n_
            return sign * np.stack([cx - nx * half, cx + nx * half]), np.stack([cz - nz * half, cz + nz * half]), np.full((2, 7), -.0011) + (1 - e.lash) * .006
        out.append(Part("spike", "line", spike, strip(7), np.tile(mix(LASH, LASH_TIP, smooth(.3, 1, t) * .8), (2, 1))))

    # The lower lash: a fine line that fades in towards the outer corner.
    s2 = np.linspace(-.35, 1.0, 26)
    t2 = (.0010 * smooth(-.35, .6, s2) + .0001) * d0["under"]

    def lower(st):
        e = st.eye[side]
        x, z = eye_curve(st, side, "lo", s2)
        return np.stack([x, x]), np.stack([z + .0003, z - t2 * e.lash]), np.full((2, 26), -.0006) + (1 - e.lash) * .006
    out.append(Part("under", "line", lower, strip(26), np.tile(mix(rgb("#c9785f"), LASH, smooth(-.1, .95, s2) * .8), (2, 1))))

    # The crease of the lid.
    s3 = np.linspace(-.62, .80, 20)
    t3 = .0009 * np.sin(np.pi * np.linspace(0, 1, 20)) ** .6 * (d0["crease"] > 0)

    def crease(st):
        e, rest = st.eye[side], Eye()
        x, _ = eye_curve(st, side, "up", s3)
        r = np.interp(s3, S_EYE, rest.up)
        z = EYE[1] + r * .72 + .28 * d0["up"] + d0["crease"] + .30 * (np.interp(s3, S_EYE, e.up) - r) * min(1.0, e.crease)
        k = np.clip(e.crease, 0, 1)
        return np.stack([x, x]), np.stack([z - t3 * .5 * k, z + t3 * .5 * k]), np.full((2, 20), -.0005) + (1 - k) * .005
    out.append(Part("crease", "line", crease, strip(20), np.tile(rgb("#d08a70"), (40, 1))))
    return out


def brow_part(side):
    t = np.linspace(-1, 1, 24)
    sign = 1.0 if side == "L" else -1.0
    thick = DESIGN["brow_thick"] * (1 - .60 * smooth(-.2, 1.0, t)) * np.clip((1 - np.abs(t) ** 8), 0, 1) ** .7

    def place(st):
        b = st.eye[side].brow
        half = DESIGN["brow_len"]
        x = t * half
        z = (DESIGN["brow_arch"] + b["arch"]) * (1 - (t - .15) ** 2) + b["inner"] * smooth(.5, -1, t)
        # turned about its middle; the slope is small enough for a shear to do
        z = z - np.tan(b["tilt"] + DESIGN["brow_tilt"]) * x * .9
        k = thick * b["thick"]
        cx = BROW_AT[0] + x + b["dx"]
        cz = BROW_AT[1] + z + b["dz"]
        return sign * np.stack([cx, cx, cx]), np.stack([cz - k / 2, cz, cz + k / 2]), np.stack([t * 0 - .0008, t * 0 - .0020, t * 0 - .0008])
    col = mix(rgb(DESIGN["brow_col"][0]), rgb(DESIGN["brow_col"][1]), smooth(.2, 1, t) * .7)
    return Part("brow", "brow", place, strip(24, 3), np.concatenate([col * .86, col, col]))


def mouth_line_parts():
    out = []
    s = np.linspace(-1.0, 1.0, 61)
    end = 1 - np.abs(s) ** 10
    tu = (.00062 + .00030 * (1 - s ** 2)) * (.35 + .65 * end) * DESIGN["lip_line"]
    tl = (.00030 + .00026 * np.exp(-(s / .5) ** 2)) * (.35 + .65 * end)
    s_ext = s * (1 + .05 * np.abs(s) ** 24)

    def upper(st):
        x, z = lip_curve(st, "up", s)
        x = st.dx + SIZE * st.w * s_ext
        return np.stack([x, x]), np.stack([z - .0002, z + tu]), np.full((2, 61), -.0005)

    def lower(st):
        x, z = lip_curve(st, "lo", s)
        x = st.dx + SIZE * st.w * s_ext
        return np.stack([x, x]), np.stack([z + .0002, z - tl]), np.full((2, 61), -.0005)
    out.append(Part("lipline", "line", upper, strip(61), np.tile(LIP, (122, 1))))
    out.append(Part("lipline2", "line", lower, strip(61), np.tile(mix(LIP, rgb("#b8574c"), .35), (122, 1))))

    # A short stroke of shade under the lower lip.
    t = np.linspace(-1, 1, 13)

    def under(st):
        x = st.dx + t * .0046
        z = MOUTH_Z + st.dz + np.interp(0, S_LIP, st.c - st.gl) - .0068 + .0008 * t ** 2
        k = .0006 * (1 - t ** 2) ** .6 * DESIGN["underlip"]
        return np.stack([x, x]), np.stack([z - k, z + k]), np.full((2, 13), -.0004)
    out.append(Part("underlip", "line", under, strip(13), np.tile(rgb("#eeb09a"), (26, 1))))

    # The nose: one small mark just under its tip.
    def nose(st):
        x = np.array([-.0013, .0013, .0007, -.0007]) * DESIGN["nose_mark"]
        z = NOSE[0] - np.array([.0014, .0014, .0030, .0030])
        return x, z, np.full(4, -.0005)
    out.append(Part("nose", "line", nose, [(0, 1, 2), (0, 2, 3)], np.tile(rgb("#cf7f6b"), (4, 1))))
    return out


def fang_part():
    out = []
    for sign in (1,):
        def fang(st, sign=sign):
            at = sign * .42
            x, z = lip_curve(st, "up", np.array([at]))
            k = st.fang
            return (x[0] + np.array([-.0016, .0016, sign * .0002]), z[0] + np.array([.0002, .0002, .0002 - .0038 * k]),
                    np.full(3, -.0008) + (1 - k) * .0045)
        out.append(Part("fang", "mouth", fang, [(0, 1, 2)], np.tile(rgb("#fffdf8"), (3, 1))))

        def edge(st, sign=sign):
            at = sign * .42
            x, z = lip_curve(st, "up", np.array([at]))
            k = st.fang
            return (x[0] + np.array([-.0022, .0022, sign * .0002]), z[0] + np.array([.0002, .0002, .0002 - .0050 * k]), np.full(3, -.0006) + (1 - k) * .0045)
        out.append(Part("fangedge", "line", edge, [(0, 1, 2)], np.tile(LIP, (3, 1))))
    return out


def inside_parts():
    out = []
    n = len(S_LIP)

    def loop(st):
        xu, zu = lip_curve(st, "up")
        xl, zl = lip_curve(st, "lo")
        return np.concatenate([xu, xl[::-1][1:-1]]), np.concatenate([zu, zl[::-1][1:-1]])
    m = 2 * n - 2

    def cavity(st):
        x, z = loop(st)
        cx, cz = x.mean(), z.mean()
        X = np.concatenate([x, cx + (x - cx) * 1.02, cx + (x - cx) * .9, [cx]])
        Z = np.concatenate([z, cz + (z - cz) * 1.02, cz + (z - cz) * .9, [cz]])
        return X, Z, np.concatenate([np.zeros(m), np.full(m, .004), np.full(m, .013), [.015]])
    tri = np.concatenate([grid_tris(3, m, wrap=True), [(2 * m + i, 2 * m + (i + 1) % m, 3 * m) for i in range(m)]])
    col = np.concatenate([np.tile(rgb("#7c2a33"), (m, 1)), np.tile(rgb("#8f2f3c"), (m, 1)), np.tile(rgb("#a53a48"), (m, 1)), [rgb("#8a2838")]])
    out.append(Part("cavity", "mouth", cavity, tri, col))

    s = np.linspace(-.93, .93, 25)
    prof = (1 - np.abs(s) ** 6 * .6)

    def teeth(st):
        x, z = lip_curve(st, "up", s)
        h = .0042 * st.teeth * prof
        return np.stack([x, x]), np.stack([z + .0022, np.minimum(even_curve(st, "up", s), z) - h]), np.full((2, 25), .0030)
    out.append(Part("teeth", "mouth", teeth, strip(25), np.concatenate([np.tile(rgb("#efe3e6"), (25, 1)), np.tile(rgb("#ffffff"), (25, 1))])))

    def lower_teeth(st):
        x, z = lip_curve(st, "lo", s)
        h = -.0006 + .0054 * st.under * prof
        return np.stack([x, x]), np.stack([z - .0022, z + h]), np.full((2, 25), .0036)
    out.append(Part("teeth2", "mouth", lower_teeth, strip(25), np.concatenate([np.tile(rgb("#efe3e6"), (25, 1)), np.tile(rgb("#f6eef0"), (25, 1))])))

    def bite(st):
        # the line where the two rows meet; it only exists while the lower row is up
        xu, zu = lip_curve(st, "up", s)
        z = np.minimum(even_curve(st, "up", s), zu) - .0042 * st.teeth * prof
        k = .00035 * np.clip(st.under, 0, 1)
        return np.stack([xu, xu]), np.stack([z - k, z + k]), np.full((2, 25), .0026)
    out.append(Part("bite", "mouth", bite, strip(25), np.tile(rgb("#c9a7ab"), (50, 1))))

    r, c = 5, 17
    v = np.linspace(0, 1, r)[:, None]
    u = np.linspace(-1, 1, c)[None]

    def tongue(st):
        x, z = lip_curve(st, "lo", u[0] * .66)
        z = np.maximum(z, even_curve(st, "lo", u[0] * .66) - .001)
        top = .0058 * np.sqrt(1 - .96 * u ** 2)
        dip = .0010 * np.exp(-(u / .16) ** 2)
        Z = z[None] - .003 + v * (top - dip * v + .003)
        return np.broadcast_to(x, (r, c)), Z, .0052 + .004 * v ** 2 + .003 * u ** 2
    tc = mix(rgb("#e0606c"), rgb("#f58c90"), np.broadcast_to(v, (r, c)).reshape(-1))
    out.append(Part("tongue", "mouth", tongue, grid_tris(r, c), tc))

    # The tongue put out over the lower lip. In: folded flat behind it.
    r2, c2 = 9, 11
    v2 = np.linspace(0, 1, r2)[:, None]
    u2 = np.linspace(-1, 1, c2)[None]

    def lick(st):
        k = st.lick
        x0, z0 = lip_curve(st, "lo", np.array([.18]))
        half = .0056 * np.sqrt(np.clip(1 - np.clip((v2 - .45) / .56, 0, 1) ** 2, 0, 1)) + .0002
        X = x0[0] + u2 * half
        Z = z0[0] + .0006 - v2 * .0100 * k - .0010 * u2 ** 2 * (1 - v2) * k
        out_ = -(.0016 + .0030 * np.sin(np.pi * np.clip(v2 * 1.1, 0, 1)) + .0014 * (1 - u2 ** 2)) * k
        return X, Z, out_ + (1 - k) * .0062 + 0 * u2
    lc = mix(rgb("#ee7680"), rgb("#ff9a9c"), (np.broadcast_to(v2, (r2, c2)) * .8).reshape(-1))
    lc = mix(lc, rgb("#c9505c"), (np.exp(-(np.broadcast_to(u2, (r2, c2)) / .10) ** 2) * (np.broadcast_to(v2, (r2, c2)) < .8) * .55).reshape(-1))
    out.append(Part("lick", "mouth", lick, grid_tris(r2, c2), lc))
    return out


def spot_parts():
    """Freckles over the nose and cheeks, and a beauty mark: always there."""
    out, dots = [], []
    if DESIGN["freckles"]:
        rng = np.random.default_rng(4)
        while len(dots) < DESIGN["freckles"]:
            x, z = rng.normal(0, .034), DESIGN["blush_at"][1] + .009 + rng.normal(0, .0048)
            if .008 < abs(x) < .072 and z < EYE[1] - DESIGN["lo"] - .003 and all(np.hypot(x - a, z - b) > .0046 for a, b, _, _ in dots):
                dots.append((x, z, rng.uniform(.0007, .0013), rgb("#d98a62")))
    if DESIGN["mole"]:
        dots.append((*DESIGN["mole"], .0013, rgb("#5a2c22")))
    ux, uz, tri = disc(10)
    for x, z, r, colour in dots:
        out.append(Part("spot", "line", lambda st, x=x, z=z, r=r: (x + ux * r, z + uz * r, np.full(len(ux), -.0004)), tri, np.tile(colour, (len(ux), 1))))
    return out


# The iris texture is an atlas of four square pictures, left to right: iris, heart, star, swirl.
def iris_parts(side):
    out = []
    sign = 1.0 if side == "L" else -1.0
    a = np.linspace(0, 2 * np.pi, 41)[:-1]
    rings = np.array([0, .4, .75, 1.0])
    ux = np.concatenate([[0]] + [r * np.cos(a) for r in rings[1:]])
    uz = np.concatenate([[0]] + [r * np.sin(a) for r in rings[1:]])
    rr = np.hypot(ux, uz)
    tri = [(0, 1 + i, 1 + (i + 1) % 40) for i in range(40)]
    for k in range(2):
        b0 = 1 + 40 * k
        tri += [t for i in range(40) for t in ((b0 + i, b0 + 40 + i, b0 + 40 + (i + 1) % 40), (b0 + i, b0 + 40 + (i + 1) % 40, b0 + (i + 1) % 40))]
    for cell, (name, w, h) in enumerate((("iris", *DESIGN["iris"]), ("heart", .0172, .0172), ("star", .0184, .0184), ("swirl", .0178, .0178))):
        def iris(st, name=name, w=w, h=h):
            i, show = st.eye[side].iris, st.eye[side].show[name]
            k = i["scale"] * show if name == "iris" else show
            cx, cz = sign * (EYE[0] + DESIGN["iris_at"][0]) + i["dx"], EYE[1] + DESIGN["iris_at"][1] + i["dz"]
            return cx + ux * w * k, cz + uz * h * k, .0042 + .0030 * (1 - rr ** 2) + (1 - show) * .004 + cell * .0001
        uv = np.stack([(cell + .5 + ux * .485) / 4, .5 - uz * .485], 1)
        out.append(Part("iris_" + name, "iris", iris, tri, np.ones((len(ux), 3)), uv))
    return out


def disc(n=24):
    a = np.linspace(0, 2 * np.pi, n + 1)[:-1]
    return np.concatenate([[0], np.cos(a)]), np.concatenate([[0], np.sin(a)]), [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]


def twinkle(points=4, waist=.28):
    a = np.linspace(0, 2 * np.pi, points * 2 + 1)[:-1] + np.pi / 2
    r = np.where(np.arange(points * 2) % 2 == 0, 1, waist)
    n = points * 2
    return np.concatenate([[0], r * np.cos(a)]), np.concatenate([[0], r * np.sin(a)]), [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]


def white_parts(side):
    """The white of the eye, its shadow under the lid, and the lights in the iris."""
    out = []
    sign = 1.0 if side == "L" else -1.0
    r, c = 9, 15
    u, v = np.meshgrid(np.linspace(-1.05, 1.05, c), np.linspace(-1.12, 1.12, r))
    X, Z = sign * (EYE[0] + EYE_W * u), EYE[1] + np.where(v > 0, v * (DESIGN["up"] + abs(DESIGN["slant"])), v * (DESIGN["lo"] + abs(DESIGN["slant"])))
    top = smooth(-.1, .95, v.reshape(-1))
    out.append(Part("white", "eyewhite", lambda st: (X, Z, np.full(X.shape, .0088)), grid_tris(r, c), mix(rgb("#ffffff"), rgb("#d9dcf2"), top)))
    s = np.linspace(-1, 1, 27)

    def shade(st):
        x, z = eye_curve(st, side, "up", s)
        zl = eye_curve(st, side, "lo", s)[1]
        d = DESIGN["lid_shade"] * (1 - s ** 4 * .7)
        low = np.maximum(z - d, np.minimum(zl, z))
        return np.stack([x, x]), np.stack([z + .0010, low]), np.full((2, 27), .0026)
    col = np.concatenate([np.tile([*rgb("#2c2358"), .55], (27, 1)), np.tile([*rgb("#2c2358"), 0.0], (27, 1))])
    out.append(Part("lidshade", "alpha", shade, strip(27), col))

    def shine(shape, cx, cz, w, h, key, d=.0024, rot=0.0):
        ux, uz, tri = shape
        ca, sa = np.cos(rot), np.sin(rot)
        x1, z1 = (ux * ca - uz * sa) * w, (ux * sa + uz * ca) * h

        def place(st):
            i = st.eye[side].iris
            k = np.clip(i["shine"], 0, 1) * (st.eye[side].show["iris"]) if key == "shine" else i["sparkle"]
            g = i["scale"] ** .5
            return (sign * (EYE[0] + DESIGN["iris_at"][0]) + i["dx"] * .82 + (cx * g + x1 * k * g), EYE[1] + DESIGN["iris_at"][1] + i["dz"] * .82 + cz * g + z1 * k * g, np.full(len(ux), d) + (1 - k) * .004)
        out.append(Part("shine", "shine", place, tri, np.ones((len(ux), 3))))
    # Light comes from the character's right and above, on both eyes alike.
    kinds = {"oval": disc(), "star": twinkle(4, .34), "spark": twinkle(4, .20), "ring": disc(12)}
    for kind, cx, cz, w, h, rot in DESIGN["shines"]:
        shine(kinds[kind], cx, cz, w, h, "shine", rot=rot)
    shine(twinkle(4, .3), .0056, .0040, .0052, .0062, "sparkle", d=.0022)
    shine(disc(), -.0066, -.0066, .0026, .0030, "sparkle", d=.0022)
    shine(disc(12), -.0014, .0118, .0013, .0015, "sparkle", d=.0022)
    return out


def stroke(points, width, taper=(.3, .3)):
    """A pen stroke through points: x, z rows of a two-sided ribbon."""
    p = np.asarray(points, float)
    t = np.linspace(0, 1, len(p))
    d = np.gradient(p, axis=0)
    n = np.stack([-d[:, 1], d[:, 0]], 1) / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
    k = width / 2 * np.minimum(1, taper[0] + (1 - taper[0]) * smooth(0, .25, t)) * np.minimum(1, taper[1] + (1 - taper[1]) * smooth(1, .75, t))
    return np.stack([p + n * k[:, None], p - n * k[:, None]])


def symbol_parts(side):
    """Eyes drawn as signs: >, a white ring, an x."""
    out = []
    sign = 1.0 if side == "L" else -1.0

    def add(rows, colour, key, d, material="line"):
        shape = rows.reshape(-1, 2)

        def place(st, shape=shape):
            k = st.eye[side].show[key]
            return sign * (EYE[0] + shape[:, 0] * k), EYE[1] + shape[:, 1] * k, np.full(len(shape), d) + (1 - k) * .008
        out.append(Part("sign_" + key, material, place, strip(rows.shape[1]), np.tile(colour, (len(shape), 1))))

    def line(a, b, bend=0.0, n=12):
        t = np.linspace(0, 1, n)[:, None]
        a, b = np.array(a), np.array(b)
        d = b - a
        return a + d * t + np.array([-d[1], d[0]]) * bend * np.sin(np.pi * t)
    # > on the character's right, < on the left: both points towards the nose
    add(stroke(np.concatenate([line((.0185, .0125), (-.0165, 0), .05), line((-.0165, 0), (.0185, -.0115), .05)[1:]]), .0040, (.25, .25)), LASH, "cross", -.0010)
    add(stroke(line((-.0140, .0130), (.0140, -.0130)), .0044, (.5, .5)), LASH, "ex", -.0010)
    add(stroke(line((-.0140, -.0130), (.0140, .0130)), .0044, (.5, .5)), LASH, "ex", -.0012)
    a = np.linspace(0, 2 * np.pi, 41)
    ring = np.stack([.0168 * np.cos(a), .0182 * np.sin(a)], 1)
    ux, uz, tri = disc(40)

    def plate(st):
        k = st.eye[side].show["dot"]
        return sign * (EYE[0] + ux * .0168 * k), EYE[1] + uz * .0182 * k, np.full(len(ux), -.0010) + (1 - k) * .008
    out.append(Part("sign_plate", "eyewhite", plate, tri, np.ones((len(ux), 3))))
    add(stroke(ring, .0022, (1, 1)), LASH, "dot", -.0014)
    return out


def surface_marks():
    out = []

    def patch(key, cx, cz, w, h, colour, alpha, d=-.0007, n=28, soft=2.0):
        rings = np.linspace(0, 1, 6)
        a = np.linspace(0, 2 * np.pi, n + 1)[:-1]
        ux = np.concatenate([[0]] + [r * np.cos(a) for r in rings[1:]])
        uz = np.concatenate([[0]] + [r * np.sin(a) for r in rings[1:]])
        tri = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
        for k in range(len(rings) - 2):
            b0 = 1 + n * k
            tri += [t for i in range(n) for t in ((b0 + i, b0 + n + i, b0 + n + (i + 1) % n), (b0 + i, b0 + n + (i + 1) % n, b0 + (i + 1) % n))]
        fade = np.clip(1 - np.hypot(ux, uz) ** soft, 0, 1)
        col = np.concatenate([np.tile(colour, (len(ux), 1)), (fade * alpha)[:, None]], 1)

        def place(st):
            k = st.marks.get(key, 0.0)
            return cx + ux * w * (k * .999 + .001), cz + uz * h * (k * .999 + .001), np.full(len(ux), d) + (1 - k) * .012
        out.append(Part("mark_" + key, "alpha", place, tri, col))

    def ribbon(key, pts, width, colour, alpha=1.0, d=-.0009, taper=(.3, .3), material="alpha", centre=None):
        rows = stroke(pts, width, taper)
        shape = rows.reshape(-1, 2)
        centre = np.asarray(pts).mean(0) if centre is None else np.array(centre)
        col = np.concatenate([np.tile(colour, (len(shape), 1)), np.full((len(shape), 1), alpha)], 1)

        def place(st):
            k = st.marks.get(key, 0.0)
            q = centre + (shape - centre) * k
            return q[:, 0], q[:, 1], np.full(len(shape), d) + (1 - k) * .012
        out.append(Part("mark_" + key, material, place, strip(rows.shape[1]), col))

    line = lambda a, b, n=8: np.array(a) + (np.array(b) - np.array(a)) * np.linspace(0, 1, n)[:, None]
    for sign in (1, -1):
        patch("blush", sign * DESIGN["blush_at"][0], DESIGN["blush_at"][1], .0190, .0110, rgb("#ff6f6a"), .62)
        for i in range(3):
            x = DESIGN["blush_at"][0] - .0080 + i * .0066
            ribbon("hatch", line((sign * (x + .0024) if sign > 0 else -(x - .0024), DESIGN["blush_at"][1] + .0050), (sign * (x - .0024) if sign > 0 else -(x + .0024), DESIGN["blush_at"][1] - .0050)), .0013, rgb("#f0564f"))
        # tears standing on the lower lid
        lid = EYE[1] - DESIGN["lo"] + .0017
        for dx, dz in ((-.009, 0), (.009, .0003)):
            patch("well", sign * (EYE[0] + dx), lid + dz, .0085, .0042, rgb("#bfe9ff"), 1.0, d=-.0009, soft=14)
            patch("well", sign * (EYE[0] + dx) - .003, lid + dz + .001, .0022, .0014, rgb("#ffffff"), 1.0, d=-.0012, soft=14)
        t = np.linspace(0, 1, 16)
        x0, w = EYE[0] + .003, .0080
        run = np.stack([sign * (x0 + .001 * t - .017 * t ** 2.4), lid - (lid - 1.5190) * t], 1)
        ribbon("stream", run, w, rgb("#9fdcff"), .92, taper=(.75, 1.0), centre=(sign * x0, lid))
        ribbon("stream", run + [sign * -.0012 - .0012, 0], w * .22, rgb("#ffffff"), .95, d=-.0013, taper=(.75, .3), centre=(sign * x0, lid))
    patch("flush", 0, DESIGN["blush_at"][1] + .006, .0800, .0125, rgb("#ff5a52"), .66)
    ribbon("drool", np.stack([np.full(12, .0125) + .0006 * np.sin(np.linspace(0, 3, 12)), MOUTH_Z - .0013 - np.linspace(0, .0190, 12)], 1), .0040, rgb("#bfe6ff"), .95, taper=(.5, 1.0), centre=(.0125, MOUTH_Z - .0013))
    # Gloom: the upper face goes dark blue, with pen lines hanging in it.
    r, c = 7, 21
    u, v = np.meshgrid(np.linspace(-1, 1, c), np.linspace(0, 1, r))
    X, Z = u * (.092 - .006 * v), 1.668 - v * (.086 - .010 * u ** 2)

    def gloom(st):
        k = st.marks.get("gloom", 0.0)
        return X, 1.668 + (Z - 1.668) * k, np.full(X.shape, -.0010) + (1 - k) * .012
    fade = (1 - smooth(.25, 1, v)) * .62
    out.append(Part("mark_gloom", "alpha", gloom, grid_tris(r, c), np.concatenate([np.tile(rgb("#3b3f8f"), (r * c, 1)), fade.reshape(-1, 1)], 1)))
    for i, x in enumerate(np.linspace(-.066, .066, 11)):
        length = (.040, .026, .034)[i % 3]
        ribbon("gloom", line((x, 1.650), (x, 1.650 - length), 8), .0010, rgb("#23245e"), .8, d=-.0014, taper=(1, .1), centre=(x, 1.65))
    return out


# --- the skin ------------------------------------------------------------
def _loops(st):
    """Lip and lid loops as (x, z), each a closed run of points without a repeat."""
    out = {}
    for side in "LR":
        xu, zu = eye_curve(st, side, "up")
        xl, zl = eye_curve(st, side, "lo")
        out[side] = np.stack([np.concatenate([xu, xl[::-1][1:-1]]), np.concatenate([zu, zl[::-1][1:-1]])], 1)
    xu, zu = lip_curve(st, "up")
    xl, zl = lip_curve(st, "lo")
    out["M"] = np.stack([np.concatenate([xu, xl[::-1][1:-1]]), np.concatenate([zu, zl[::-1][1:-1]])], 1)
    return out


def _inside(p, loop):
    a, b = loop, np.roll(loop, -1, 0)
    x, y = p[:, None, 0], p[:, None, 1]
    cross = (a[None, :, 1] > y) != (b[None, :, 1] > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        at = (b[None, :, 0] - a[None, :, 0]) * (y - a[None, :, 1]) / (b[None, :, 1] - a[None, :, 1]) + a[None, :, 0]
    return (cross & (x < at)).sum(1) % 2 == 1


def _offset(loop, d):
    """A ring of points `d` outside a loop."""
    seg = np.roll(loop, -1, 0) - np.roll(loop, 1, 0)
    n = np.stack([seg[:, 1], -seg[:, 0]], 1)
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    area = np.sum(loop[:, 0] * np.roll(loop[:, 1], -1) - np.roll(loop[:, 0], -1) * loop[:, 1])
    return loop + n * d * np.sign(area)


def _angles(p):
    q = p - C
    return np.arctan2(q[:, 0], -q[:, 1]), np.arcsin(np.clip(q[:, 2] / np.linalg.norm(q, axis=1), -1, 1))


class Skin:
    """The head's surface with holes for the eyes and the mouth, and how it follows them."""

    def __init__(self):
        # Triangulated with the mouth ajar, so that the closed lips are two rows and not one.
        ajar = State()
        ajar.gu, ajar.gl = .0016 * dome(S_LIP, 2, .5), .0026 * dome(S_LIP, 2, .5)
        ajar.c = ajar.c * 0
        loops = _loops(ajar)
        rest = _loops(State())
        pts, spacing = [], []
        self.loop_index, at = {}, 0
        for key in "LRM":
            self.loop_index[key] = np.arange(at, at + len(loops[key]))
            pts.append(loops[key]); at += len(loops[key])
        fixed = np.concatenate(pts)
        rings = []
        for key, ds in (("L", (.0014, .0032, .0056)), ("R", (.0014, .0032, .0056)), ("M", (.0011, .0025, .0044, .0070))):
            for k, d in enumerate(ds):
                ring = _offset(loops[key], d)
                rings.append(ring[::1 if k < 2 else 2])
        rings = np.concatenate(rings)
        # a triangular net over the rest of the front, finer round the mouth and the nose
        nets = []
        for step, zone in ((.0030, lambda x, z: (np.abs(x) < .036) & (z < 1.576) & (z > 1.497)), (.0056, lambda x, z: ~((np.abs(x) < .036) & (z < 1.576) & (z > 1.497)))):
            gx, gz = np.meshgrid(np.arange(-.105, .1051, step), np.arange(1.488, 1.680, step * .866))
            gx = gx + (np.arange(gx.shape[0]) % 2)[:, None] * step / 2
            keep = zone(gx, gz)
            nets.append(np.stack([gx[keep], gz[keep]], 1))
        net = np.concatenate(nets)
        p2 = np.concatenate([rings, net])
        ok = np.ones(len(p2), bool)
        for key in "LRM":
            ok &= ~_inside(p2, loops[key])
        # only where the surface still faces forward
        y = front(p2[:, 0], p2[:, 1])
        eps = 5e-4
        slope = np.hypot((front(p2[:, 0] + eps, p2[:, 1]) - front(p2[:, 0] - eps, p2[:, 1])) / (2 * eps), (front(p2[:, 0], p2[:, 1] + eps) - front(p2[:, 0], p2[:, 1] - eps)) / (2 * eps))
        q = np.stack([p2[:, 0], y, p2[:, 1]], 1)
        az, el = _angles(q)
        ok &= (np.abs(az) < 62 * D) & (el < 38 * D) & (el > -47 * D) & (slope < 2.2)
        p2 = p2[ok]
        # thin out points that crowd each other; the first come first
        kept = list(fixed)
        cell = {}
        def far(p, d):
            i, j = int(p[0] // .004), int(p[1] // .004)
            return all((p[0] - o[0]) ** 2 + (p[1] - o[1]) ** 2 > d * d for a in (-1, 0, 1) for b in (-1, 0, 1) for o in cell.get((i + a, j + b), ()))
        for p in fixed:
            cell.setdefault((int(p[0] // .004), int(p[1] // .004)), []).append(p)
        for p in p2:
            if far(p, .00085 if abs(p[0]) < .03 and p[1] < 1.545 else .0011 if len(cell) < 400 else .0019):
                kept.append(p); cell.setdefault((int(p[0] // .004), int(p[1] // .004)), []).append(p)
        kept = np.array(kept)
        v = np.stack([kept[:, 0], front(kept[:, 0], kept[:, 1]), kept[:, 1]], 1)
        # the rest of the head, by direction
        extra = []
        for e in np.arange(-88, 89, 3.0):
            k = max(1, int(round(330 * np.cos(e * D) / 3.6)))
            a = (np.arange(k) + .5 * (int(e) // 3 % 2)) / k * 330 - 165
            extra.append(np.stack([a, np.full(k, e)], 1))
        extra = np.concatenate(extra) * D
        # wherever the front's own points leave room
        gap = cKDTree(v).query(on_head(extra[:, 0], extra[:, 1]))[0]
        hole = np.zeros(len(extra), bool)
        there = on_head(extra[:, 0], extra[:, 1])
        for key in "LRM":
            hole |= _inside(there[:, [0, 2]], loops[key]) & (there[:, 1] < -.05)
        extra = extra[(gap > .0042) & ~hole]
        v = np.concatenate([v, on_head(extra[:, 0], extra[:, 1])])
        self.n_front = len(kept)
        # flatten the sphere about the face and join the dots
        az, el = _angles(v)
        d = np.stack([np.sin(az) * np.cos(el), np.sin(el)], 1)
        ang = np.arccos(np.clip(np.cos(az) * np.cos(el), -1, 1))
        flat = d / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None] * ang[:, None]
        tri = Delaunay(flat).simplices
        mid = v[tri].mean(1)
        for key in "LRM":
            # a triangle lies in a hole when all its corners are on the loop and its middle is inside it
            on = np.isin(tri, self.loop_index[key]).all(1)
            tri, mid = tri[~(on & _inside(mid[:, [0, 2]], loops[key]))], None
            mid = v[tri].mean(1)
        n = np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]])
        out = np.einsum("ij,ij->i", n, mid - C) < 0
        tri[out] = tri[out][:, ::-1]
        area = np.linalg.norm(n, axis=1)
        self.tri = tri[area > 1e-11]
        self.ajar = v
        self.loop_rest = rest["M"]
        self._weights()
        self.rest = self.pose(State(), base=True)

    def _weights(self):
        v, tri = self.ajar, self.tri
        e = np.unique(np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), 1), axis=0)
        # cotangent weights, kept positive
        i, j, w = [], [], []
        for a, b, c in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
            p, q, r = v[tri[:, a]], v[tri[:, b]], v[tri[:, c]]
            u1, u2 = p - r, q - r
            cot = np.einsum("ij,ij->i", u1, u2) / np.maximum(np.linalg.norm(np.cross(u1, u2), axis=1), 1e-12)
            i.append(tri[:, a]); j.append(tri[:, b]); w.append(np.clip(cot, .05, 20) / 2)
        i, j, w = map(np.concatenate, (i, j, w))
        n = len(v)
        A = coo_matrix((np.r_[w, w], (np.r_[i, j], np.r_[j, i])), (n, n)).tocsr()
        L = diags(np.asarray(A.sum(1)).ravel()) - A
        az, el = _angles(v)
        self.az, self.el = az, el
        still = (np.abs(az) > 63 * D) | (el > 24 * D) | (el < -58 * D) | (np.hypot(v[:, 0], (v[:, 2] - NOSE[0]) * 1.0) < .0050)
        handles = np.concatenate([self.loop_index[k] for k in "LRM"])
        still[handles] = False
        bound = np.concatenate([handles, np.flatnonzero(still)])
        free = np.setdiff1d(np.arange(n), bound)
        self.handles, self.free, self.nh = handles, free, len(handles)
        self.Lfb = L[free][:, handles]
        self.lu = splu(L[free][:, free].tocsc())
        z = v[:, 2]
        self.jaw = (1 - smooth(MOUTH_Z - .0155, MOUTH_Z + .0015, z)) * (1 - smooth(28 * D, 66 * D, np.abs(az))) * (1 - smooth(-.098, -.045, v[:, 1]))
        # The skin about the mouth is carried along with the line of the lips, less and less out to 32 mm. What is
        # left for the harmonic solve is the parting of the lips, which is nothing at the corners: a corner pulled
        # out by itself would drag a point through the skin in front of it.
        rest = _loops(State())["M"]
        half = rest[:, 0].max()
        dist = np.hypot(np.maximum(np.abs(v[:, 0]) - half, 0), v[:, 2] - MOUTH_Z)
        self.carry = 1 - smooth(0, .032, dist)
        self.along = np.clip(v[:, 0] / half, -1, 1)
        # how far the depth follows the surface: not at all where the head turns away from the front
        self.forward = (1 - smooth(48 * D, 64 * D, np.abs(az))) * smooth(-44 * D, -36 * D, el) * (1 - smooth(30 * D, 38 * D, el))
        e = 1e-3                              # nor where it is steep, where a small slide would be a large step back
        steep = np.hypot(front(v[:, 0] + e, z) - front(v[:, 0] - e, z), front(v[:, 0], z + e) - front(v[:, 0], z - e)) / (2 * e)
        lips = np.isin(np.arange(n), handles)
        self.forward *= np.where(lips, 1, 1 - smooth(.9, 1.6, steep))

    def pose(self, st, base=False):
        v = self.ajar
        loops = _loops(st)
        target = np.concatenate([loops[k] for k in "LRM"])
        jaw = st.jaw * self.jaw
        a, b = _loops(st)["M"], self.loop_rest
        move = a - b
        n = len(S_LIP)
        up, lo = move[:n], np.concatenate([[move[0]], move[n:][::-1], [move[n - 1]]])
        line = (up + lo) / 2
        ride = np.stack([np.interp(self.along, S_LIP, line[:, k]) for k in (0, 1)], 1) * self.carry[:, None]
        d = np.zeros((len(v), 2))
        d[self.handles] = target - v[self.handles][:, [0, 2]] + np.stack([0 * jaw, jaw], 1)[self.handles] - ride[self.handles]
        d[self.free] = self.lu.solve(-(self.Lfb @ d[self.handles]))
        d += ride
        p = v.copy()
        p[:, 0] += d[:, 0]; p[:, 2] += d[:, 1]
        slide = np.linalg.norm(d, axis=1) * 1.6                         # past the edge of the face there is no surface to follow
        p[:, 1] += self.forward * np.clip(front(p[:, 0], p[:, 2]) - front(v[:, 0], v[:, 2]), -slide, slide)
        p[:, 2] -= jaw
        p[:, 1] += jaw * .22
        if st.puff:
            for sign in (1, -1):
                c = np.array([sign * .058, front(sign * .058, 1.541), 1.541])
                r = np.linalg.norm(v - c, axis=1)
                k = 1 - smooth(0, .034, r)
                k[self.handles] = 0
                p += k[:, None] * np.array([sign * .62, -.78, 0]) * .0085 * st.puff
        return p


def _cover(hair):
    """y of the frontmost hair at (x, z), and whether there is any: what the inner bangs must stay behind."""
    v = hair.v[hair.tri]
    v = v[(v[..., 1].mean(1) < -.07) & (v[..., 2].max(1) > 1.58) & (np.abs(v[..., 0]).min(1) < .12)]
    a, b, c = v[:, 0], v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]
    det = b[:, 0] * c[:, 2] - b[:, 2] * c[:, 0]
    keep = np.abs(det) > 1e-12
    a, b, c, det = a[keep], b[keep], c[keep], det[keep]

    def at(x, z):
        dx, dz = x[:, None] - a[None, :, 0], z[:, None] - a[None, :, 2]
        u, w = (dx * c[:, 2] - dz * c[:, 0]) / det, (dz * b[:, 0] - dx * b[:, 2]) / det
        y = np.where((u >= -.01) & (w >= -.01) & (u + w <= 1.01), a[None, :, 1] + u * b[:, 1] + w * c[:, 1], np.inf)
        return y.min(1)
    return at


def fringe(head_index, bone_count, hair=None, locks=None):
    """Inner bangs: flat tapering locks from under the parting, lying over the forehead."""
    locks = locks or [  # root x, tip x, tip height, width, sideways bow, how far in front
        (-.044, -.084, 1.594, .036, -.012, 0), (-.030, -.060, 1.606, .040, -.010, 1), (-.010, -.031, 1.603, .044, -.010, 2),
        (-.004, -.005, 1.612, .036, .003, 0), (.010, .025, 1.604, .042, .008, 1), (.026, .054, 1.612, .036, .010, 2), (.044, .085, 1.594, .034, .012, 0)]
    cover = _cover(hair) if hair is not None else None
    n, m = 18, 9
    out = []
    for x0, x1, z1, wide, bow, layer in locks:
        t = np.linspace(0, 1, n)[:, None]
        u = np.linspace(-1, 1, m)[None]
        cx = x0 + (x1 - x0) * t ** 1.25 + bow * np.sin(np.pi * t)
        cz = 1.716 + (z1 - 1.716) * t
        half = wide / 2 * np.clip(1 - t ** 2.5, 0, 1) ** .78 * (.66 + .34 * np.sin(np.pi * np.clip(t + .05, 0, 1))) + 2e-4
        x = cx + u * half
        z = cz + .10 * half * u * np.sign(x1 - x0)
        off = -.0040 + .0165 * np.sin(np.pi * np.clip(t * .80, 0, 1)) ** .8 * (.55 + .45 * t) + .0014 * layer
        y = front(np.clip(cx, -.09, .09) + 0 * u, cz + 0 * u) - off - .0055 * (1 - u ** 2) * (half / wide * 2) + .10 * np.abs(x - cx)
        if cover is not None:
            # behind the outer hair: how far each row must go back, eased from row to row
            limit = cover(x.ravel(), z.ravel()).reshape(x.shape)
            push = np.where(np.isfinite(limit), np.maximum(limit + .0060 - y, 0), 0).max(1)
            reach = np.abs(np.arange(n)[:, None] - np.arange(n)[None])
            y = y + np.max(push[None] * np.clip(1 - reach / 6, 0, 1) ** 1.5, 1)[:, None]
            # but never into the forehead
            y = np.minimum(y, front(np.clip(x, -.1, .1), z) - .0012 - .0022 * layer - .0040 * (1 - u ** 2) * smooth(0, .3, t))
            y = np.where(np.isfinite(limit), np.maximum(y, limit + .0045), y)      # where hair hides them, behind it at any price
        front_ = np.stack([x, y, z], -1).reshape(-1, 3)
        back = front_ + [0, .0010, 0]
        gold = mix(rgb("#ffc552"), rgb("#ff9e3d"), smooth(.45, 1.0, t))
        strand = 1 - .10 * np.exp(-((u - .35) / .10) ** 2) * smooth(.1, .5, t) - .08 * np.exp(-((u + .45) / .08) ** 2) * smooth(.3, .7, t)
        col = (np.broadcast_to(gold.reshape(n, 1, 3), (n, m, 3)) * strand[..., None] * (1 - .16 * (1 - smooth(0, .35, t)))[..., None]).reshape(-1, 3)
        tri = np.array(grid_tris(n, m))
        if cover is not None:
            # what lies well under the outer hair is never seen, and would come through it
            under = np.isfinite(cover(x.ravel(), z.ravel())) & np.isfinite(cover(x.ravel(), z.ravel() - .004))
            tri = tri[~under[tri].all(1)]
        f = Mesh("lock", np.concatenate([front_, back]), np.concatenate([tri, tri[:, ::-1] + n * m]), "bangs", col=np.concatenate([col, col * .8]))
        c = np.cross(f.v[tri[:, 1]] - f.v[tri[:, 0]], f.v[tri[:, 2]] - f.v[tri[:, 0]])
        if c[:, 1].sum() > 0:
            f.tri = f.tri[:, ::-1]
        f.n = normals(f.v, f.tri)
        f.w = np.zeros((len(f.v), bone_count)); f.w[:, head_index] = 1
        out.append(f)
    mesh = join("Bangs", out)
    mesh.outline = True
    return mesh


def skin_colour(v):
    x, y, z = v.T
    col = np.tile(SKIN, (len(v), 1))
    f = y < -.05
    cheek = np.exp(-0.5 * (((np.abs(x) - DESIGN["blush_at"][0]) / .0150) ** 2 + ((z - DESIGN["blush_at"][1]) / .0100) ** 2)) * f
    col = mix(col, BLUSH, cheek * DESIGN["blush"])
    nose = np.exp(-0.5 * ((x / .0050) ** 2 + ((z - NOSE[0] + .001) / .0042) ** 2)) * f
    col = mix(col, rgb("#ffb9a4"), nose * .55)
    lid = np.exp(-0.5 * (((np.abs(x) - EYE[0]) / .020) ** 2 + ((z - EYE[1] - DESIGN["up"] - .006) / .0050) ** 2)) * f
    col = mix(col, rgb("#ffb8a2"), lid * .40)
    lip = np.exp(-0.5 * ((x / .011) ** 2 + ((z - MOUTH_Z + .0015) / .0036) ** 2)) * f
    col = mix(col, rgb("#ffb0a2"), lip * .30)
    # the forehead under the hair, and the sides, fall into shade
    col = mix(col, rgb("#f7b69c"), smooth(1.648, 1.690, z) * .55)
    col = mix(col, rgb("#f7b69c"), smooth(.088, .108, np.abs(x)) * smooth(-.10, -.03, y) * .6)
    return col


def build(head_index, bone_count):
    """Every mesh of the head, with its shapes. Returns {name: Mesh}."""
    rest = State()
    states = {}
    for name, edit in MORPHS.items():
        st = copy.deepcopy(rest)
        edit(st)
        states[name] = st

    def weights(n):
        w = np.zeros((n, bone_count)); w[:, head_index] = 1
        return w
    skin = Skin()
    v = skin.rest
    # Normals from the head without its features: the light falls on a face, not on a drawing's creases.
    az, el = skin.az, skin.el
    e = 2e-3
    full = Mesh("FaceSkin", v, skin.tri, "skin", col=skin_colour(v), w=weights(len(v)))
    a = on_head(az + e, el) - on_head(az - e, el)
    b = on_head(az, np.clip(el + e, -1.55, 1.55)) - on_head(az, np.clip(el - e, -1.55, 1.55))
    n = np.cross(a, b)
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    n *= np.sign(np.einsum("ij,ij->i", n, v - C))[:, None]
    ball = (v - C) / np.linalg.norm(v - C, axis=1)[:, None]
    k = (.80 * smooth(-.04, -.085, v[:, 1]))[:, None]
    full.n = n * (1 - k) + ball * k
    for name, st in states.items():
        d = skin.pose(st) - v
        if np.abs(d).max() > 1e-6:
            full.morphs[name] = d
    # The thickness of the lids: a rim turned in from each eye's edge.
    rims = []
    for side in "LR":
        idx = skin.loop_index[side]
        m = len(idx)
        rv = np.concatenate([v[idx], v[idx] + [0, .0050, 0]])
        rim = Mesh("rim", rv, grid_tris(2, m, wrap=True), "skin", n=np.tile(full.n[idx], (2, 1)), col=np.concatenate([full.col[idx, :3], np.tile(rgb("#f3b8a2"), (m, 1))]), w=weights(2 * m))
        for name, d in full.morphs.items():
            if np.abs(d[idx]).max() > 1e-6:
                rim.morphs[name] = np.concatenate([d[idx], d[idx]])
        rims.append(rim)
    out = {"FaceSkin": join("FaceSkin", [full] + rims)}
    parts = [p for side in "LR" for p in lash_parts(side)] + mouth_line_parts() + fang_part() + inside_parts()
    parts += [brow_part(side) for side in "LR"]
    parts += [p for side in "LR" for f in (iris_parts, white_parts, symbol_parts) for p in f(side)] + surface_marks() + spot_parts()
    groups = {}
    for p in parts:
        base = p.at(rest)
        m = Mesh(p.name, base, p.tri, p.material, n=np.tile([0, -1.0, 0], (len(base), 1)), uv=p.uv, col=p.col, w=weights(len(base)))
        for name, st in states.items():
            d = p.at(st) - base
            if np.abs(d).max() > 1e-6:
                m.morphs[name] = d
        groups.setdefault(p.material, []).append(m)
    names = {"line": "FaceLines", "mouth": "FaceMouth", "brow": "FaceBrows", "iris": "FaceIris", "eyewhite": "FaceWhites", "alpha": "FaceAlpha", "shine": "FaceShine"}
    for material, meshes in groups.items():
        out[names[material]] = join(names[material], meshes)
    return out, skin, states
