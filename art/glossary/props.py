"""만화 소품과 새 친구들 — 자동차·드론·ESS·BMS 선생님·태양광·풍력"""
from ep03 import car
from cells import *
from sets import *


def bms(p=(0, 0, 0), yaw=0, s=1, eyes="dot", mouth="smile", brows=None, arms="down", look=(0, 0), legs=True, tilt=0, **kw):
    """BMS 선생님 — 초록 회로판에 안경"""
    m = M("#2f9d6e", .4, coat=.4); g = group(p, (0, tilt, yaw), s)
    with g:
        box((0, 0, 0), (2.1, .26, 1.7), m, r=.12); gold = M("#ffd04a", .3, metal=.5)
        for i in range(7): [box((-.84 + i * .28, -.02, z), (.12, .3, .12), gold, r=.02) for z in (-.86, .86)]
        for x, z, w, h in ((-.72, .58, .34, .2), (.74, .6, .26, .22), (.78, -.55, .3, .3), (-.8, -.52, .24, .34)): box((x, -.17, z), (w, .1, h), M("#22303a", .3, coat=.6), r=.03)
        for a, b in (((-.5, .58), (.55, .58)), ((-.62, -.6), (.58, -.6))): rod((a[0], -.135, a[1]), (b[0], -.135, b[1]), .018, gold)
        face(Flat(-.14, .021, -.03), eyes, mouth, brows, look, gap=16, h=5, wide=10, **kw)
        for sx in (-1, 1): pipe([(sx * .336 + math.cos(a) * .25, -.3, .075 + math.sin(a) * .27) for a in (2 * math.pi * i / 16 for i in range(16))], .028, M("#20252d", .3, coat=.6), cyclic=True)
        rod((-.09, -.3, .1), (.09, -.3, .1), .025, M("#20252d", .3)); _limbs(m, arms, legs, 1.05, -.1, .42, -.82)
    return g


from cast import _limbs


def essbox(p, yaw=0, s=1, eyes="dot", mouth="smile", brows=None, arms=None, faceon=True, n=3, col="#f4f7fa", legs=False, **kw):
    """ESS — 커다란 저장 상자"""
    g = group(p, (0, 0, yaw), s); m = M(col, .4, coat=.3)
    with g:
        box((0, 0, 1.25), (3.6, 1.6, 2.4), m, r=.12); box((0, 0, .02), (3.7, 1.7, .16), M("#9aa7b5", .5), r=.04); box((0, 0, 2.5), (3.7, 1.7, .12), M("#43c08a", .4, coat=.3), r=.04)
        for i in range(n): box((-1.2 + i * 1.2, -.8, 1.22), (1.06, .06, 2.05), M("#e2e9f0", .5), r=.05); [box((-1.2 + i * 1.2, -.84, .42 + k * .1), (.72, .03, .04), M("#9aa7b5", .5), r=0) for k in range(4)]
        bolt = [(0, 0), (.2, .34), (.07, .34), (.26, .78), (-.12, .28), (.02, .28), (-.14, 0)]; extrude(bolt, .06, M("#ffc928", .4, coat=.5), (1.2, -.86, 1.55), s=.62, bevel=.01)
        if faceon:
            class S:
                def at(self, az, el, out=0): return V((az * .026, -.835 - out, 1.42 + el * .026)), Quaternion()
            face(S(), eyes, mouth, brows, gap=15, h=5, wide=11, k=1.15, **kw)
        if arms:
            for i, h in enumerate(ARMS[arms]): sx = -1 if i == 0 else 1; limb((sx * 1.78, -.1, 1.1), (h[0] + sx * .85, h[1], h[2] + 1.25), m, .11, bend=(sx * .16, -.05, -.12 if h[2] < .3 else -.22), end=.18)
    return g


def drone(p, yaw=0, s=1, col="#7a5cff", eyes="dot", mouth="open", brows=None, cargo=False, faceon=True, **kw):
    g = group(p, (0, 0, yaw), s); m = M(col, .3, coat=.7)
    with g:
        ball((0, 0, 0), .72, m, (1.1, 1, .78), seg=48);
        if faceon:
          with group((0, 0, 0), (0, 0, 0), .72): face(Ball(1.1, 1, .78), eyes, mouth, brows, gap=20, h=3, k=1.0, **kw)
        for sx, sy in ((-1, -.55), (1, -.55), (-1, .75), (1, .75)):
            e = V((sx * 1.45, sy * 1.1, .32)); rod((sx * .55, sy * .4, .1), e, .075, M("#dfe5ec", .3)); cyl(e, .13, .26, M("#3d4653", .4), bevel=.03); cyl(e + V((0, 0, .17)), .62, .025, M("#cfe6f5", .1, alpha=.45), bevel=0); box(e + V((0, 0, .17)), (1.16, .09, .03), M("#3d4653", .4), r=.01, rot=(0, 0, 30 * sx + 20 * sy))
        for sx in (-1, 1): pipe([(sx * .4, 0, -.45), (sx * .52, 0, -.8), (sx * .52, -.35, -.86)], .045, M("#dfe5ec", .3)); pipe([(sx * .52, .35, -.86), (sx * .52, -.35, -.86)], .045, M("#dfe5ec", .3))
        if cargo: box((0, 0, -1.12), (.8, .6, .55), M("#e2b888", .6), r=.05); [rod((sx * .3, 0, -.5), (sx * .3, 0, -.9), .03, M('#dfe5ec', .3)) for sx in (-1, 1)]; box((0, 0, -1.12), (.82, .12, .56), M("#ffcf5c", .5), r=.02)
    return g


def solar(p, yaw=0, s=1):
    with group(p, (0, 0, yaw), s):
        with group((0, 0, 1.0), (34, 0, 0)):
            box((0, 0, 0), (2.6, 1.7, .1), M("#e8edf3", .3, metal=.3), r=.03)
            for i in range(4):
                for j in range(3): box((-.94 + i * .63, -.53 + j * .53, .06), (.57, .47, .04), M("#2f56b0", .12, coat=1), r=.01)
        [rod((sx * .8, .35, 0), (sx * .8, .3, 1.15), .06, M("#9aa7b5", .4)) for sx in (-1, 1)]; [rod((sx * .8, -.45, 0), (sx * .8, -.45, .66), .06, M("#9aa7b5", .4)) for sx in (-1, 1)]


def turbine(p, s=1, rot=12):
    with group(p, (0, 0, 0), s):
        w = M("#f7f9fb", .35, coat=.4); cyl((0, 0, 1.9), .14, 3.8, w, r2=.07, bevel=0); ball((0, -.12, 3.85), .16, w)
        for k in range(3): a = rad(rot + 120 * k); d = V((math.sin(a), 0, math.cos(a))); pipe([V((0, -.2, 3.85)) + d * .1, V((0, -.2, 3.85)) + d * .6, V((0, -.2, 3.85)) + d * 1.7], [.06, .11, .025], w)
