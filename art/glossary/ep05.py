from sets import *


def salt(p, s=1, yaw=0, col="#fbfcff", shades=False, melt=0, arms="down", **kw):
    """염이 — 소금 결정처럼 네모난 리튬염"""
    m = M(col, .16, coat=.9)
    with group(p, (0, kw.pop("tilt", 0), yaw), s):
        box((0, 0, 0), (1.7, 1.5, 1.7), m, r=.2, seg=6)
        if melt: ball((0, 0, -.86), 1, m, (1.5, 1.25, .16), seg=40); [ball((x, -.76, z), r, m, (1, .6, 1.5), seg=20) for x, z, r in ((-.5, -.35, .13), (.55, -.2, .16), (.1, -.5, .1))]
        face(Flat(-.755, .021, .05), wide=10, gap=kw.pop("gap", 16), h=5, **kw)
        if shades:
            for sx in (-1, 1): box((sx * .36, -.83, .2), (.52, .08, .34), M("#1d2128", .12, coat=1), r=.1)
            box((0, -.83, .27), (.3, .06, .07), M("#1d2128", .2), r=.02)
        for i, h in enumerate(ARMS[arms] if isinstance(arms, str) else arms): sx = -1 if i == 0 else 1; limb((sx * .84, 0, -.12), (h[0] * .98, h[1], h[2]), m, bend=(sx * .14, -.05, -.1 if h[2] < .3 else -.2))
        for sx in (-1, 1): pipe([(sx * .4, 0, -.84), (sx * .42, 0, -1.1)], .11, m); ball((sx * .42, -.1, -1.14), .19, m, (1, 1.35, .7), seg=24)


def pot(p, s=1, col="#ff8a65", liquid=None):
    with group(p, (0, 0, 0), s):
        m = M(col, .3, coat=.7); cyl((0, 0, .7), 1.35, 1.4, m, bevel=.16); cyl((0, 0, 1.38), 1.45, .14, M("#ffffff", .3, coat=.6), bevel=.06); cyl((0, 0, 1.43), 1.26, .06, M(liquid or C["pool"], .06, coat=1), bevel=0)
        for sx in (-1, 1): pipe([(sx * 1.3, 0, .8), (sx * 1.72, 0, .86), (sx * 1.72, 0, 1.12), (sx * 1.3, 0, 1.14)], .09, M("#4a5260", .4))


def chefhat(p, s=1):
    with group(p, (0, -8, 0), s): w = M("#ffffff", .7); cyl((0, 0, .2), .5, .5, w, bevel=.05); [ball((math.cos(a) * .34, math.sin(a) * .3, .62), .36, w) for a in (2 * math.pi * i / 6 for i in range(6))]; ball((0, 0, .8), .42, w)


def flame(p, s=1):
    for k, c, e in ((1, "#ff7a3c", .9), (.62, "#ffc53d", 1.4)):
        n, kk = 24, 12; prof = [(.5 * math.sin(math.pi * min(1, (t * .92 + .08)) ** .72) * (1 - t * .28), 1.35 * t) for t in (i / kk for i in range(kk + 1))]
        vs = [(math.cos(a) * r * k * s + p[0] + math.sin(z * 4) * .07 * s, math.sin(a) * r * k * s + p[1] - (.12 * s if k < 1 else 0), z * k * s + p[2]) for r, z in prof for a in (2 * math.pi * j / n for j in range(n))]
        mesh(vs, [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(kk) for j in range(n)], M(c, .5, emit=e), smooth=True)


def c1(n):   # 전해액 요리법
    stage("#cdeef0", z=-1.6, back=7); toy_light(.95)
    pot((.2, .2, -1.6), 1.05); drop((-2.75, .3, -.28), yaw=20, s=1.0, arms=((-1.18, -.15, -.62), (1.5, -.3, .5)), mouth="open", eyes="happy"); chefhat((-2.72, .3, 1.02), .82); rod((-1.15, 0, .12), (.35, .1, -.05), .06, M("#c8935a", .6), caps=True)
    salt((3.25, .1, -.72), .74, -16, arms="wave", mouth="open")
    with group((1.75, -1.6, -1.6), (0, 0, 0), .8): cyl((0, 0, .5), .36, 1.0, M("#b79bf0", .15, coat=1, alpha=.85), bevel=.08); cyl((0, 0, 1.12), .2, .28, M("#6b4fb3", .4), bevel=.05); box((0, -.36, .5), (.44, .04, .34), M("#ffffff", .6), r=.02)
    for x, z in ((-.1, 1.0), (.5, 1.35), (.15, 1.75)): ball((x, .1, z), .13 + z * .05, M("#ffffff", .8, alpha=.75), seg=20)
    camera((.15, 0, -.05), 14.4, 0, 10, 60); render(n)


def c2(n):   # LiPF6 는 더위와 물에 약하다
    stage("#ffd9a8", z=-1.5, back=8); toy_light(1.0, warm="#ffe3b8")
    ball((-3.1, 3.5, 2.6), .8, M("#ffb52e", .4, emit=1.3)); [rod((-3.1 + math.cos(a) * 1.08, 3.5, 2.6 + math.sin(a) * 1.08), (-3.1 + math.cos(a) * 1.42, 3.5, 2.6 + math.sin(a) * 1.42), .09, M("#ffb52e", .4, emit=1.0), caps=True) for a in (2 * math.pi * i / 10 for i in range(10))]
    salt((-1.75, 0, -.42), .92, 10, melt=1, eyes="x", mouth="wavy", arms="down"); salt((2.15, 0, -.42), .92, -12, col="#d7f0c2", shades=True, eyes="dot", mouth="smile", arms="hips")
    for x, z in ((-2.9, .7), (-.75, .95), (-.6, .2)): ball((x, -.4, z), .11, M("#7fc4ff", .08, coat=1), (1, 1, 1.4))
    camera((.15, 0, .25), 14.2, 0, 8, 60); render(n)


def c3(n):   # 첫 충전 때 생기는 속싸개, SEI
    stage("#e2dcf7", z=-1.62, back=7); toy_light(.95)
    shelfy((-.9, .5, .02), yaw=6, s=1.12, eyes="happy", mouth="smile", arms=None, guests=9)
    c = M("#8fe0c4", .3, coat=.6, alpha=.17); box((-.9, .5, -.02), (2.62, 1.72, 2.94), c, r=.3, seg=7)
    for i in (0, 1, 5, 6): pipe([(-.9 - 1.33 + .0, .5 - .87, -1.3 + i * .43), (-.9, .5 - .9, -1.24 + i * .43), (-.9 + 1.33, .5 - .87, -1.3 + i * .43)], .028, M("#4fbf98", .5))
    lio((2.05, -.9, -1.0), yaw=-34, s=.5, arms="front", mouth="open"); lio((3.3, -.4, -1.0), yaw=-30, s=.5, arms="up", eyes="happy", mouth="open"); drop((-3.95, -.4, -.95), yaw=24, s=.56, arms="front", eyes="dot", mouth="o", brows="sad")
    camera((-.15, 0, .02), 14.4, 0, 8, 60); render(n)


def c4(n):   # 셧다운
    stage("#ffc7b5", z=-1.65, back=7); toy_light(.95, warm="#ffe0c0")
    gate((.1, .3, .02), yaw=0, s=1.14, arms=((-1.35, -.9, .1), (1.35, -.9, .1)), mouth="open", shut=True)
    lio((-2.7, -.9, -1.02), yaw=34, s=.5, arms="up", eyes="wide", mouth="o"); lio((-3.75, -.3, -1.02), yaw=34, s=.5, arms="front", brows="sad", mouth="o")
    for x, y, s in ((2.7, .6, 1.2), (3.6, .1, .95), (2.35, -.6, .75)): flame((x, y, -1.62), s)
    with group((4.55, .2, -1.4), (0, 0, 0), .9): cyl((0, 0, 1.6), .17, 3.0, M("#ffffff", .15, coat=1), bevel=.1); ball((0, 0, .1), .36, M("#ff4d4d", .2, coat=1)); cyl((0, -.05, 1.25), .1, 2.2, M("#ff4d4d", .3), bevel=.04)
    camera((.45, 0, .1), 16, 0, 8, 60); render(n)


def c5(n):   # 고체 전해질 — 단단한 길
    stage("#d5e8ff", z=-1.6, back=8); toy_light(.95)
    shelfy((-3.7, 1.0, .1), yaw=16, s=.96, guests=6, eyes="happy", arms="down"); building((3.9, 1.0, .06), yaw=-16, s=.92, eyes="happy", arms="down")
    ice = M("#a9dcf5", .1, coat=1, alpha=.9); box((.1, .1, -1.32), (5.4, 2.4, .56), ice, r=.1)
    for i in range(3): box((.1, -.65 + i * .7, -1.03), (5.3, .1, .03), M("#ffffff", .3), r=0)
    lio((-1.3, -.5, -.42), yaw=46, s=.5, tilt=12, arms=((-1.4, .3, .4), (1.4, -.3, .3)), legs=(-.9, .7), mouth="open"); lio((1.1, .3, -.42), yaw=46, s=.5, tilt=10, arms="up", legs=(.8, -.8), eyes="happy", mouth="open"); drop((.3, -2.4, -1.02), yaw=0, s=.46, arms="hips", mouth="flat", brows="angry")
    camera((.1, 0, .05), 17, 0, 12, 60); render(n)


if __name__ == "__main__": main({f"ep05_{i}": f for i, f in enumerate((c1, c2, c3, c4, c5), 1)})
