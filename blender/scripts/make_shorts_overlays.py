import math, sys
from PIL import Image, ImageDraw

OUT = sys.argv[1]
X0, X1 = -0.1817, 0.1816          # world x range of the shorts
Z0, Z1 = 0.7542, 1.0304           # hem .. waist top
Y0, Y1 = -0.1206, 0.0928          # world y range (front = Y0)
YC = -0.0275                      # leg centre in y
PPM = 4000                        # pixels per metre
SS = 2                            # supersample
THREAD = (214, 156, 58, 255)
COPPER = (196, 112, 52, 255)
STEEL = (178, 180, 186, 255)
STEEL_D = (96, 98, 104, 255)
DARK = (10, 20, 45)

TOP = Z1
HEM = Z0


def canvas(w_m):
    W = int(round(w_m * PPM)) * SS
    H = int(round((Z1 - Z0) * PPM)) * SS
    return Image.new("RGBA", (W, H), (0, 0, 0, 0)), W, H


class Ctx:
    def __init__(self, a0, a1):
        self.a0, self.a1 = a0, a1
        self.img, self.W, self.H = canvas(a1 - a0)
        self.d = ImageDraw.Draw(self.img, "RGBA")

    def px(self, a):
        return (a - self.a0) / (self.a1 - self.a0) * self.W

    def py(self, z):
        return (1 - (z - Z0) / (Z1 - Z0)) * self.H

    def P(self, a, z):
        return (self.px(a), self.py(z))

    def m(self, v):
        return v * PPM * SS

    def rect(self, a0, z0, a1, z1, fill):
        x0, y0 = self.P(a0, z1)
        x1, y1 = self.P(a1, z0)
        self.d.rectangle([x0, y0, x1, y1], fill=fill)

    def poly(self, pts, fill):
        self.d.polygon([self.P(a, z) for a, z in pts], fill=fill)

    def dashed(self, pts, color=THREAD, w=0.0016, dash=0.0042, gap=0.0021):
        # pts: list of (a, z) in metres, drawn as dashed polyline
        seg = []
        for i in range(len(pts) - 1):
            seg.append((pts[i], pts[i + 1]))
        carry = 0.0
        on = True
        for (p, q) in seg:
            L = math.hypot(q[0] - p[0], q[1] - p[1])
            if L == 0:
                continue
            t = 0.0
            while t < L:
                run = (dash if on else gap) - carry
                step = min(run, L - t)
                if on:
                    a = p[0] + (q[0] - p[0]) * t / L
                    b = p[1] + (q[1] - p[1]) * t / L
                    a2 = p[0] + (q[0] - p[0]) * (t + step) / L
                    b2 = p[1] + (q[1] - p[1]) * (t + step) / L
                    self.d.line([self.P(a, b), self.P(a2, b2)], fill=color, width=max(1, int(self.m(w))))
                t += step
                carry += step
                if carry >= (dash if on else gap) - 1e-9:
                    carry = 0.0
                    on = not on

    def solid(self, pts, color, w=0.0012):
        self.d.line([self.P(a, z) for a, z in pts], fill=color, width=max(1, int(self.m(w))))

    def circle(self, a, z, r, fill, outline=None, ow=0.0008):
        x, y = self.P(a, z)
        R = self.m(r)
        self.d.ellipse([x - R, y - R, x + R, y + R], fill=fill, outline=outline, width=max(1, int(self.m(ow))))


def bezier(p0, c, p1, n=40):
    out = []
    for i in range(n + 1):
        t = i / n
        out.append(((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p1[0],
                    (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p1[1]))
    return out


def offset_poly(pts, d):
    # crude inward offset for a closed convex-ish polygon around its centroid
    cx = sum(p[0] for p in pts) / len(pts)
    cz = sum(p[1] for p in pts) / len(pts)
    out = []
    for a, z in pts:
        dx, dz = a - cx, z - cz
        L = math.hypot(dx, dz)
        out.append((a - dx / L * d, z - dz / L * d))
    return out


def common(c, a_range, loops_at, horizontal_only=False):
    WB = 0.045                                        # waistband height
    # waistband darker overlay + hem lightening
    c.rect(c.a0, TOP - WB, c.a1, TOP, (*DARK, 46))
    c.rect(c.a0, HEM, c.a1, HEM + 0.032, (190, 210, 240, 30))
    # horizontal stitch lines
    c.dashed([(c.a0, TOP - 0.0045), (c.a1, TOP - 0.0045)])
    c.dashed([(c.a0, TOP - WB), (c.a1, TOP - WB)])
    c.dashed([(c.a0, TOP - WB - 0.0045), (c.a1, TOP - WB - 0.0045)])
    c.dashed([(c.a0, HEM + 0.030), (c.a1, HEM + 0.030)])
    c.solid([(c.a0, HEM + 0.0004), (c.a1, HEM + 0.0004)], (230, 238, 248, 100), 0.0008)   # frayed edge
    c.solid([(c.a0, HEM + 0.032), (c.a1, HEM + 0.032)], (*DARK, 70), 0.0008)              # fold edge shadow
    # belt loops
    for x in loops_at:
        c.rect(x - 0.0075, TOP - WB - 0.006, x + 0.0075, TOP - 0.0, (*DARK, 70))
        for z in (TOP - WB - 0.003, TOP - 0.006):
            c.dashed([(x - 0.0072, z), (x + 0.0072, z)], w=0.0013, dash=0.0030, gap=0.0014)
        c.solid([(x - 0.0075, TOP - WB - 0.006), (x - 0.0075, TOP)], (*DARK, 150), 0.0006)
        c.solid([(x + 0.0075, TOP - WB - 0.006), (x + 0.0075, TOP)], (*DARK, 150), 0.0006)


def front():
    c = Ctx(X0, X1)
    common(c, (X0, X1), loops_at=[-0.140, -0.072, 0.072, 0.140])
    # centre seam + J-stitch fly
    zf = TOP - 0.045
    zb = zf - 0.072
    c.dashed([(0.0165, zf - 0.0045), (0.0165, zb)])
    arc = [(0.0165 - 0.0165 * (1 - math.cos(math.radians(t))), zb - 0.0165 * math.sin(math.radians(t)))
           for t in range(0, 91, 6)]
    c.dashed([(0.0165, zb)] + arc)
    ZA = 0.862                                           # crotch point where the legs split
    c.solid([(0.0, zf - 0.0045), (0.0, ZA)], (*DARK, 70), 0.0007)
    c.dashed([(0.0, zf - 0.0045), (0.0, ZA)])                # stem runs unbroken from the waistband down to the fork
    # button + rivets
    c.circle(0.0, TOP - 0.0225, 0.0095, STEEL, STEEL_D, 0.0010)
    c.circle(0.0, TOP - 0.0225, 0.0045, STEEL_D)
    c.circle(0.0, TOP - 0.0225, 0.0033, (205, 207, 212, 255))
    # front pockets (scoop)
    for s in (1, -1):
        p0 = (s * 0.060, TOP - 0.050)
        p1 = (s * 0.171, TOP - 0.118)
        cp = (s * 0.099, TOP - 0.126)
        curve = bezier(p0, cp, p1)
        c.solid(curve, (*DARK, 110), 0.0008)
        c.dashed(curve)
        cp2 = (cp[0] - s * 0.0, cp[1] + 0.0)
        curve2 = bezier((p0[0] + s * 0.001, p0[1] - 0.0075), (cp[0], cp[1] - 0.0075), (p1[0] - s * 0.0, p1[1] - 0.0075))
        c.dashed(curve2)
        c.circle(p0[0], p0[1] - 0.0025, 0.0042, COPPER, (120, 66, 30, 255), 0.0006)
        c.circle(p1[0] - s * 0.002, p1[1] + 0.0, 0.0042, COPPER, (120, 66, 30, 255), 0.0006)
        # small coin pocket on the right
    cx0, cx1 = 0.083, 0.128
    c.dashed([(cx0, TOP - 0.052), (cx0, TOP - 0.088), (cx1, TOP - 0.088), (cx1, TOP - 0.052)], w=0.0012, dash=0.003, gap=0.0016)
    return c.img.resize((c.W // SS, c.H // SS), Image.LANCZOS)


def back():
    c = Ctx(X0, X1)
    common(c, (X0, X1), loops_at=[-0.110, 0.0, 0.110])
    zf = TOP - 0.045
    ZA = 0.858
    c.solid([(0.0, zf), (0.0, ZA)], (*DARK, 70), 0.0007)
    c.dashed([(-0.0035, zf - 0.0045), (-0.0035, ZA)])
    c.dashed([(0.0035, zf - 0.0045), (0.0035, ZA)])
    # yoke V seam
    c.dashed([(-0.172, TOP - 0.058), (0.0, TOP - 0.080), (0.172, TOP - 0.058)])
    c.dashed([(-0.172, TOP - 0.0655), (0.0, TOP - 0.0875), (0.172, TOP - 0.0655)])
    # pentagon back pockets
    for s in (-1, 1):
        cx = s * 0.082
        pts = [(cx - 0.044, TOP - 0.094), (cx + 0.044, TOP - 0.094), (cx + 0.044, TOP - 0.158),
               (cx, TOP - 0.186), (cx - 0.044, TOP - 0.158), (cx - 0.044, TOP - 0.094)]
        c.solid(pts, (*DARK, 120), 0.0008)
        c.dashed(pts)
        inner = offset_poly(pts[:-1], 0.0075) + [offset_poly(pts[:-1], 0.0075)[0]]
        c.dashed(inner, w=0.0012, dash=0.003, gap=0.0016)
        # decorative arc stitch
        arc = bezier((cx - 0.030, TOP - 0.118), (cx, TOP - 0.160), (cx + 0.030, TOP - 0.118), 30)
        c.dashed(arc, w=0.0013, dash=0.0036, gap=0.0018)
        c.circle(cx - 0.044, TOP - 0.094, 0.0035, COPPER, (120, 66, 30, 255), 0.0005)
        c.circle(cx + 0.044, TOP - 0.094, 0.0035, COPPER, (120, 66, 30, 255), 0.0005)
    return c.img.resize((c.W // SS, c.H // SS), Image.LANCZOS)


def side():
    # columns map to Blender generated Z (0 at y=Y1 .. 1 at y=Y0)
    c = Ctx(0.0, 1.0)
    # re-make canvas with real width
    c.img, c.W, c.H = canvas(Y1 - Y0)
    c.d = ImageDraw.Draw(c.img, "RGBA")

    def col(y):
        return (Y1 - y) / (Y1 - Y0)

    # emulate Ctx.px for fractional coordinates
    c.a0, c.a1 = 0.0, 1.0
    yc = col(YC)
    d = 0.0035 / (Y1 - Y0)
    WB = 0.045
    # waistband / hem overlays across the full width
    c.rect(0, TOP - WB, 1, TOP, (*DARK, 46))
    c.rect(0, HEM, 1, HEM + 0.032, (190, 210, 240, 30))
    for z in (TOP - 0.0045, TOP - WB, TOP - WB - 0.0045, HEM + 0.030):
        c.dashed([(0, z), (1, z)], dash=0.0042 / (Y1 - Y0), gap=0.0021 / (Y1 - Y0))
    c.solid([(0, HEM + 0.0004), (1, HEM + 0.0004)], (230, 238, 248, 100), 0.0008)
    # side / inseam seam: flat-felled look = darker strip + two stitch lines
    c.rect(yc - 0.0075 / (Y1 - Y0), HEM, yc + 0.0075 / (Y1 - Y0), TOP - WB - 0.0045, (*DARK, 38))
    for s in (-1, 1):
        c.dashed([(yc + s * d, HEM + 0.030), (yc + s * d, TOP - WB - 0.0045)], dash=0.0042, gap=0.0021)
    # belt loops at the side
    c.rect(yc - 0.0075 / (Y1 - Y0), TOP - WB - 0.006, yc + 0.0075 / (Y1 - Y0), TOP, (*DARK, 70))
    return c.img.resize((c.W // SS, c.H // SS), Image.LANCZOS)


# the generic dashed() converts distances in "a" units; for the side canvas a-units are 0..1 so tweak dash lengths there.
if __name__ == "__main__":
    front().save(OUT + "/shorts_front.png")
    back().save(OUT + "/shorts_back.png")
    side().save(OUT + "/shorts_side.png")
    print("ok")
