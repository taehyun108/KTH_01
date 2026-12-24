from props import *
import plant


def cap(p, yaw=0, s=1, legs=True, arms="up", eyes="dot", mouth="open", brows="up", tilt=0, **kw):
    """캡이 — 달리기 선수 슈퍼커패시터"""
    m = M("#7a5cff", .3, coat=.7); g = group(p, (0, tilt, yaw), s)
    with g:
        cyl((0, 0, 0), .8, 1.7, m, bevel=.16); cyl((0, 0, .9), .66, .1, M("#d5dce4", .25, metal=.6), bevel=.03); [cyl((sx * .3, 0, 1.08), .09, .4, M("#d5dce4", .25, metal=.7), bevel=.02) for sx in (-1, 1)]; cyl((0, 0, .62), .83, .2, M("#ffffff", .5), bevel=.04); cyl((0, 0, .62), .84, .07, M("#ff5d5d", .5), bevel=.01)
        class S:
            def at(self, az, el, out=0): a = rad(az * 1.25); n = V((math.sin(a), -math.cos(a), 0)); return V((n.x * (.8 + out), n.y * (.8 + out), -.08 + el * .0185)), V((0, -1, 0)).rotation_difference(n)
        face(S(), eyes, mouth, brows, gap=18, h=6, k=.92, wide=15, **kw)
        for i, h in enumerate(ARMS[arms] if isinstance(arms, str) else arms): sx = -1 if i == 0 else 1; limb((sx * .76, -.05, -.05), (h[0] * .98, h[1], h[2]), m, .08, bend=(sx * .14, -.05, -.1 if h[2] < .3 else -.2), end=.14)
        for sx in (-1, 1): d = 0 if legs is True else legs[0 if sx < 0 else 1]; pipe([(sx * .32, 0, -.8), (sx * .34, -d * .35, -.98), (sx * .35, -d * .7, -1.1 + abs(d) * .1)], .09, m); ball((sx * .36, -.1 - d * .78, -1.14 + abs(d) * .12), .18, M("#ffffff", .5), (1, 1.4, .72), seg=24)
    return g


def c1(n):   # 물통과 수도꼭지
    stage("#d2ecfa", z=-1.55, back=8); toy_light(.95); st = M("#c3ccd6", .3, metal=.7)
    cyl((-2.35, .9, -.1), 1.35, 2.7, plant.GLASS(), bevel=.12, seg=96); cyl((-2.35, .9, -.35), 1.3, 2.1, M(C["pool"], .1, coat=.8, alpha=.85), bevel=.1, seg=96); pipe([(-2.35, -.4, -1.0), (-2.35, -.85, -1.0), (-2.35, -.95, -1.12)], .08, st); ball((-2.35, -1.0, -1.3), .07, M(C["pool"], .08, coat=1), (1, 1, 1.5))
    cyl((2.55, .9, -.75), .72, 1.5, plant.GLASS(), bevel=.1, seg=96); cyl((2.55, .9, -.9), .68, 1.1, M(C["pool"], .1, coat=.8, alpha=.85), bevel=.08, seg=96); pipe([(2.55, .2, -.85), (2.55, -.35, -.8), (2.55, -.72, -.95)], .27, st); pipe([(2.55, -.85, -1.05), (2.55, -1.15, -1.3), (2.55, -1.7, -1.5)], .25, M(C["pool"], .06, coat=1)); splash((2.55, -1.7, -1.5), .75)
    drop((.1, .2, -.42), yaw=0, s=.92, arms="up", mouth="open"); poni((4.6, -.9, -.78), yaw=-24, s=.46, arms="up", eyes="wide", mouth="o"); camera((.45, 0, .05), 17.2, 0, 10, 60); render(n)


def c2(n):   # 단거리 선수와 마라톤 선수
    stage("#ffdcc6", z=-1.5, back=9); toy_light(.95); box((0, .4, -1.45), (14, 3.4, .1), M("#e8825a", .8), r=.02); [box((0, -.9 + k * .87, -1.39), (14, .06, .01), M("#ffffff", .6), r=0) for k in range(4)]
    cap((1.75, -.1, -.35), yaw=34, s=.96, tilt=14, legs=(1.0, -.9), arms=((-1.25, -.7, .1), (1.3, .5, .2))); [pipe([(-.55 - k * .1, -.2, -.7 + k * .42), (.35 - k * .1, -.2, -.7 + k * .42)], .045, M("#ffffff", .7)) for k in range(4)]
    cellie((-2.6, .6, -.32), yaw=28, s=.86, arms="hips", mouth="smile", eyes="happy"); lio((4.5, -.9, -.95), yaw=-28, s=.5, arms="up", mouth="open"); camera((.5, 0, .2), 17.4, 0, 9, 60); render(n)


def c3(n):   # 양수발전
    stage("#cfeaf8", z=-1.6, back=11); toy_light(.95); gr, rk = M("#9fd79a", .9), M("#b9a98f", .9)
    ball((-3.2, 2.2, -2.6), 1, gr, (3.6, 2.8, 4.3)); cyl((-3.2, 1.6, 1.62), 1.65, .22, rk, bevel=.08, seg=64); cyl((-3.2, 1.6, 1.7), 1.45, .16, M(C["pool"], .06, coat=1), bevel=.02, seg=64)
    pts = [(-1.75, 1.2, 1.62), (-1.1, .8, 1.3), (-.5, .4, .2), (-.1, .1, -.9), (.4, -.2, -1.35)]; pipe(pts, .34, M(C["pool"], .06, coat=1, alpha=.95)); splash((.5, -.4, -1.4), 1.0, 12)
    cyl((2.5, .4, -1.5), 2.6, .12, M(C["pool"], .06, coat=1), bevel=.02, seg=96); box((3.6, 1.9, -.7), (1.7, 1.2, 1.5), M("#f4f7fa", .4, coat=.3), r=.1); extrude([(0, 0), (.2, .34), (.07, .34), (.26, .78), (-.12, .28), (.02, .28), (-.14, 0)], .1, M("#ffc928", .4, coat=.5), (3.55, 1.25, -1.0), s=.9, bevel=.02)
    lio((-3.3, .6, 2.42), yaw=8, s=.5, arms="up", mouth="open", eyes="happy"); drop((2.0, -.6, -.85), yaw=-12, s=.6, arms="up", mouth="open", legs=False); poni((4.6, -1.3, -.78), yaw=-24, s=.48, arms="up", mouth="open"); camera((.35, 0, .85), 19.4, 0, 9, 60); render(n)


def c4(n):   # 플라이휠
    stage("#e4dcf8", z=-1.55, back=8); toy_light(.95); st, d = M("#c3ccd6", .22, metal=.85), M("#4a5260", .4, coat=.3)
    with group((.6, .8, .45), (0, 0, -18)):
        cyl((0, 0, 0), 1.9, .55, st, rot=(90, 0, 0), bevel=.1, seg=96); cyl((0, -.3, 0), 1.45, .1, M("#aab4c0", .3, metal=.7), rot=(90, 0, 0), bevel=.03, seg=96); cyl((0, -.36, 0), .4, .3, d, rot=(90, 0, 0), bevel=.05); [ball((math.cos(a) * 1.68, -.3, math.sin(a) * 1.68), .1, M("#ff8a5c", .4), seg=16) for a in (2 * math.pi * i / 8 for i in range(8))]
    [box((.6 + sx * .3, 1.0 + sx * -.1, -.95), (.4, 1.2, 1.3), d, r=.06) for sx in (-1, 1)]
    for r in (2.25, 2.5): pipe([(.6 + math.cos(a) * r, .1, .45 + math.sin(a) * r) for a in (rad(110 + i * 9) for i in range(9))], .05, M("#ffffff", .7)); pipe([(.6 + math.cos(a) * r, .1, .45 + math.sin(a) * r) for a in (rad(-70 + i * 9) for i in range(9))], .05, M("#ffffff", .7))
    poni((-3.0, -.6, -.42), yaw=20, s=.72, tilt=-10, arms="front", eyes="x", mouth="wavy"); lio((4.3, -.9, -.92), yaw=-26, s=.52, arms="up", mouth="open"); camera((.35, 0, .35), 16, 0, 8, 60); render(n)


def c5(n):   # 얼마나 오래?
    stage("#fff0c4", z=-1.55, back=8); toy_light(.95)
    for i, (x, c) in enumerate(((-3.75, "#ffd9e3"), (-1.3, "#d6e6fb"), (1.2, "#d9f0cf"), (3.75, "#e4dcf8"))): cyl((x, .7, -1.42), 1.08, .26, M(c, .5), bevel=.06, seg=64)
    cap((-3.75, .6, -.5), yaw=12, s=.68, mouth="open"); cellie((-1.3, .6, -.42), yaw=4, s=.68, arms="up", mouth="open"); drop((1.2, .6, -.62), yaw=-4, s=.66, arms="up", mouth="open", eyes="happy")
    ball((3.75, .6, -.45), .82, M("#f4f7fa", .2, coat=.8), seg=48)
    with group((3.75, .6, -.45), (0, 0, -10), .82): face(Ball(), "happy", "smile"); sign("+", (0, -.1, 1.35), .01, M("#ffffff"))
    cyl((3.75, .6, .48), .2, .28, M("#8fb8e8", .3, metal=.4), bevel=.04)
    poni((-.05, -1.7, -.72), yaw=0, s=.5, arms="up", mouth="open", eyes="happy"); [box((x, -.55, -1.3), (.62, .05, .3), M("#ffffff", .5), r=.04) for x in (-3.75, -1.3, 1.2, 3.75)]; camera((0, 0, .1), 17, 0, 10, 60); render(n, 1280, 820)


if __name__ == "__main__": main({f"ep11_{i}": f for i, f in enumerate((c1, c2, c3, c4, c5), 1)})
