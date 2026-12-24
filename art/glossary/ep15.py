from props import *
from ep05 import flame
from ep04 import spike


def solid(p, yaw=0, s=1, eyes="dot", mouth="smile", brows=None, arms="down", legs=True, col="#8fd3f2", **kw):
    """단단이 — 수정처럼 각진 고체 전해질"""
    m = M(col, .08, coat=1, alpha=.93); g = group(p, (0, 0, yaw), s)
    with g:
        for x, y, z, w, h, r in ((0, .1, 0, .92, 2.1, 0), (-.78, .2, -.32, .5, 1.35, -10), (.8, .22, -.22, .52, 1.6, 9)):
            n = 6; top = h / 2; vs = [(x + math.cos(2 * math.pi * k / n + .52) * w, y + math.sin(2 * math.pi * k / n + .52) * w * .82, z + q) for q in (-h / 2, top * .52) for k in range(n)] + [(x + rad(r) * .6, y, z + top)]
            mesh(vs, [tuple(range(n))[::-1]] + [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)] + [(n + k, n + (k + 1) % n, 2 * n) for k in range(n)], m)
        face(Flat(-.68, .021, -.18), eyes, mouth, brows, gap=17, h=5, wide=11, **kw)
        for i, h in enumerate(ARMS[arms] if isinstance(arms, str) else arms): sx = -1 if i == 0 else 1; limb((sx * 1.05, -.05, -.32), (h[0] + sx * .22, h[1] - .1, h[2] - .1), m, bend=(sx * .14, -.05, -.1 if h[2] < .3 else -.2))
        for sx in (-1, 1): pipe([(sx * .4, 0, -1.0), (sx * .42, 0, -1.26)], .11, m); ball((sx * .42, -.1, -1.3), .19, m, (1, 1.35, .7), seg=24)
    return g


def c1(n):
    stage("#dfe7fb", z=-1.55, back=8); toy_light(.95); solid((.7, .3, -.18), yaw=-4, s=1.12, arms="hips", mouth="open", brows="up"); drop((-2.35, .3, -.55), yaw=18, s=.82, arms="chin", mouth="flat", brows="angry"); lio((3.35, -.6, -.92), yaw=-26, s=.54, arms="up", mouth="open"); poni((-4.1, -1.2, -.78), yaw=24, s=.46, arms="up", eyes="wide", mouth="o"); [spark((x, .2, z), .18) for x, z in ((2.35, 1.35), (-.9, 1.6))]
    camera((-.15, 0, .15), 16, 0, 8, 60); render(n)


def c2(n):   # 점으로만 닿는다
    stage("#fbe0d4", z=-1.55, back=8); toy_light(.95)
    b = M("#5b6f9c", .45, coat=.3); r = M("#8fd3f2", .1, coat=1, alpha=.94)
    [ball((-3.4 + i * 1.15, .3, -.95), .56, b, seg=40) for i in range(3)]; box((-2.25, .3, .02), (3.9, 1.6, .75), r, r=.06); box((-2.25, .3, 1.55), (3.9, 1.6, .3), M("#8d98a5", .3, metal=.6), r=.04); arrow((-2.25, .3, 2.75), (-2.25, .3, 1.85), .1, M("#d8453b", .5), hl=.42, head=2.5)
    [ball((1.3 + i * 1.15, .3, -.95), .56, b, seg=40) for i in range(3)]; box((2.45, .3, -.72), (3.9, 1.6, 1.6), M(C["pool"], .08, coat=1, alpha=.5), r=.18)
    lio((-4.5, -1.3, -.98), yaw=24, s=.46, arms="chin", brows="sad", mouth="flat"); lio((2.45, -1.6, -.98), yaw=0, s=.46, arms="up", eyes="happy", mouth="open"); poni((.12, -1.6, -.8), yaw=0, s=.46, arms="chin", mouth="o"); camera((-.1, 0, .25), 17.8, 0, 9, 60); render(n)


def c3(n):   # 후보 선수들
    stage("#d9f0e0", z=-1.55, back=8); toy_light(.95); box((0, .8, -1.44), (10.4, 2.4, .16), M("#ffffff", .5), r=.04)
    solid((-3.6, .8, -.28), yaw=10, s=.84, arms="up", mouth="open", eyes="happy"); 
    with body((-1.25, .8, -.42), 4, .84, "#f2d544", "hips", True): face(Ball(1, 1, .97), "dot", "smile"); [ball((sx * .3, 0, 1.0), .18, M("#f2d544", .4, coat=.4), seg=24) for sx in (-1, 0, 1)]
    sodi((1.2, .8, -.32), yaw=-4, s=.86, arms="up", mouth="open"); 
    with body((3.6, .8, -.42), -10, .84, "#e9f3fb", "wave", True, coat=.8): face(Ball(1, 1, .97), "happy", "open"); [ball((x, -.1, z), r, M("#e9f3fb", .3, coat=.6), seg=24) for x, z, r in ((-.4, .95, .3), (.05, 1.12, .36), (.46, .95, .28))]
    for x, k in ((-3.6, 1), (-1.25, 2), (1.2, 3), (3.6, 4)): cyl((x, -.36, -1.3), .3, .07, M("#262b33", .5), rot=(90, 0, 0), bevel=.02); [ball((x - .11 * (k - 1) / 1 + i * .15 - .0, -.41, -1.3), .045, M("#ffffff", .5), seg=12) for i in range(k)] if k < 4 else [ball((x - .08 + (i % 2) * .16, -.41, -1.38 + (i // 2) * .16), .045, M("#ffffff", .5), seg=12) for i in range(4)]
    poni((0, -1.8, -.76), yaw=0, s=.46, arms="up", mouth="open"); camera((0, 0, .15), 16.6, 0, 8, 60); render(n, 1280, 840)


def c4(n):   # 개발과 양산
    stage("#e6e0f6", z=-1.6, back=8); toy_light(.95); st = (("#f2ecff", .5), ("#dccff9", 1.35), ("#c3aef2", 2.3))
    for i, (c, h) in enumerate(st): box((-2.9 + i * 2.75, .9, -1.6 + h / 2), (2.55, 2.0, h), M(c, .6), r=.06)
    cyl((-2.9, .7, -1.05), .3, .1, M("#c9d2dc", .25, metal=.7), bevel=.02); box((-.15, .7, .1), (1.1, .12, .8), M("#4a78e8", .35, coat=.4), r=.04); [box((2.6 - .62 + (i % 3) * .62, .7 + (i // 3) * .45, .95 + 0), (.5, .3, .55), M("#4a78e8", .35, coat=.4), r=.04) for i in range(6)]
    lio((-3.9, -1.2, -1.02), yaw=26, s=.48, arms="up", mouth="open"); solid((-1.5, -.9, -.9), yaw=8, s=.5, arms="up", mouth="open", eyes="happy"); poni((4.45, -1.2, -.84), yaw=-26, s=.46, arms="up", eyes="wide", mouth="o"); arrow((-3.6, 1.0, .35), (2.2, 1.0, 2.35), .06, M("#7a5cff", .5), hl=.4, head=2.8, mid=(-1.4, 1.0, 2.1)); camera((.2, 0, .2), 17.8, 0, 9, 60); render(n)


if __name__ == "__main__": main({f"ep15_{i}": f for i, f in enumerate((c1, c2, c3, c4), 1)})
