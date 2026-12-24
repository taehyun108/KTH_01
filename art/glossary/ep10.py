from props import *
from cast import _limbs


def lead(p, yaw=0, s=1, eyes="dot", mouth="smile", arms="down", brows=None, **kw):
    """납축 할아버지 — 네모난 자동차 배터리에 흰 수염"""
    m = M("#6d7784", .45, coat=.3); g = group(p, (0, 0, yaw), s); w = M("#ffffff", .8)
    with g:
        box((0, 0, 0), (2.7, 1.5, 1.9), m, r=.14); box((0, 0, 1.0), (2.8, 1.6, .22), M("#3d4653", .4, coat=.3), r=.06); [cyl((sx * .85, 0, 1.24), .2, .3, M(c, .35, metal=.5), bevel=.05) for sx, c in ((-1, "#4a90e2"), (1, "#ff5d5d"))]
        face(Flat(-.77, .024, .18), eyes, mouth if mouth != "beard" else "smile", None, gap=17, h=6, wide=12, **kw)
        for sx in (-1, 1): pipe([(sx * .62, -.8, .72), (sx * .4, -.84, .8), (sx * .2, -.82, .74)], .06, w)
        for x, z, r in ((-.5, -.34, .24), (-.18, -.46, .3), (.18, -.46, .3), (.5, -.34, .24), (0, -.74, .27), (-.28, -.72, .22), (.28, -.72, .22)): ball((x, -.78, z), r, w, (1, .5, 1), seg=24)
        _limbs(m, arms, True, 1.36, -.1, .7, -.94)
    return g


def nimh(p, yaw=0, s=1, **kw): return cellie(p, yaw=yaw, s=s, col="#3fa06b", top="#e9edf2", **kw)


def tanks(p, yaw=0, s=1, c1_="#f2c62e", c2_="#7a55c7", m1="open", m2="smile"):
    """바나듐 쌍둥이 — 커다란 물탱크 둘"""
    with group(p, (0, 0, yaw), s):
        for sx, c, mt in ((-1, c1_, m1), (1, c2_, m2)):
            x = sx * 1.75; cyl((x, 0, 1.3), 1.12, 2.6, M(c, .25, coat=.7), bevel=.14); cyl((x, 0, 2.66), 1.0, .16, M("#e9edf2", .3), bevel=.05); cyl((x, 0, .05), 1.2, .14, M("#9aa7b5", .4), bevel=.03)
            class S:
                def __init__(self, x): self.x = x
                def at(self, az, el, out=0): a = rad(az * 1.05); n = V((math.sin(a), -math.cos(a), 0)); return V((self.x + n.x * (1.12 + out), n.y * (1.12 + out), 1.5 + el * .024)), V((0, -1, 0)).rotation_difference(n)
            face(S(x), "happy" if sx > 0 else "dot", mt, gap=18, h=5, k=1.12, wide=14)
        box((0, 0, .9), (.95, 1.0, 1.5), M("#e9edf2", .35, coat=.3), r=.08); [box((0, -.52, .4 + i * .25), (.8, .04, .08), M("#4a78e8", .4), r=.01) for i in range(5)]
        for sx, c in ((-1, c1_), (1, c2_)): pipe([(sx * 1.5, -.75, .35), (sx * .9, -.95, .3), (sx * .42, -.6, .4)], .1, M(c, .3, coat=.5)); pipe([(sx * 1.4, 0, 2.6), (sx * 1.0, 0, 3.0), (sx * .4, 0, 2.6), (sx * .3, 0, 1.6)], .1, M(c, .3, coat=.5))


def c1(n):
    stage("#e2dccb", z=-1.5, back=8); toy_light(.95); lead((-1.0, .3, -.18), yaw=12, s=1.02, arms="wave", eyes="happy"); car((3.3, 1.6, -1.45), -10, 1.0, "#5fa8e8"); pipe([(-.1, -.1, 1.12), (.7, -.1, 1.6), (1.7, .6, .9), (2.0, .9, -.2)], .06, M("#ff5d5d", .4, coat=.4)); spark((2.05, .5, .15), .3)
    lio((-4.0, -1.1, -.95), yaw=24, s=.48, arms="up", mouth="open"); poni((1.0, -1.7, -.78), yaw=-6, s=.46, arms="chin", mouth="o"); camera((.15, 0, .2), 16.2, 0, 8, 60); render(n)


def c2(n):
    stage("#d8f0da", z=-1.5, back=8); toy_light(.95); nimh((-1.6, .2, -.12), yaw=12, s=1.02, arms="hips", mouth="open"); car((2.7, 1.2, -1.45), -8, 1.12, "#7bc99a"); [spark((x, .2, z), .15) for x, z in ((1.6, 1.0), (3.9, 1.05))]
    for k, (x, z) in enumerate(((-.5, -.7), (-.35, -1.0), (-.52, -1.25))): ball((x, -.55, z), .1, M("#ffe27a", .2, coat=1, emit=.4), (1, 1, 1.4))
    poni((-4.1, -1.3, -.78), yaw=24, s=.46, arms="chin", mouth="smile"); camera((-.25, 0, .15), 17, 0, 8, 60); render(n)


def c3(n):
    stage("#d3e4f8", z=-1.5, back=8); toy_light(.92, warm="#eef4ff"); sodi((.9, .2, .1), yaw=-6, s=1.12, arms="hips", mouth="open", brows="up"); lio((-2.3, -.3, -.55), yaw=20, s=.78, arms="front", eyes="dot", brows="sad", mouth="wavy")
    R = random.Random(8); [ball((R.uniform(-5.2, 5.2), R.uniform(-1.5, 3), R.uniform(-1.2, 3.8)), R.uniform(.04, .09), M("#ffffff", .6, emit=.4), seg=12) for _ in range(44)]; ball((-4.6, 2.5, -1.9), 1, M("#ffffff", .8), (2.2, 1.6, .9)); ball((4.6, 2.8, -1.9), 1, M("#ffffff", .8), (2.6, 1.6, 1.1)); poni((3.9, -1.3, -.76), yaw=-24, s=.48, arms="front", mouth="o"); camera((.15, 0, .2), 16.8, 0, 8, 60); render(n)


def c4(n):
    stage("#ead9f7", z=-1.55, back=9); toy_light(.95); tanks((.1, 1.0, -1.5), 0, 1.02); lio((-3.95, -1.0, -.96), yaw=22, s=.5, arms="up", mouth="open"); poni((3.95, -1.0, -.78), yaw=-22, s=.5, arms="up", mouth="open", eyes="wide"); camera((0, 0, .45), 16.4, 0, 9, 60); render(n)


def c5(n):
    stage("#ffe3b3", z=-1.55, back=8); toy_light(.95); lead((-3.55, 1.1, -.3), yaw=16, s=.86, eyes="happy"); nimh((-1.35, 1.0, -.38), yaw=6, s=.8, arms="up", mouth="open"); tanks((3.4, 1.9, -1.5), -10, .74); sodi((.55, .7, -.42), yaw=0, s=.78, arms="up", mouth="open", eyes="happy")
    lio((-2.4, -1.1, -.98), yaw=10, s=.48, arms="up", mouth="open", eyes="happy"); cellie((-.6, -1.2, -1.0), yaw=2, s=.42, arms="up", mouth="open", col="#c98a3a"); poni((1.55, -1.3, -.72), yaw=-10, s=.52, arms="up", mouth="open", eyes="happy", bat=.95)
    camera((.1, 0, .25), 17, 0, 9, 60); render(n, 1280, 860)


if __name__ == "__main__": main({f"ep10_{i}": f for i, f in enumerate((c1, c2, c3, c4, c5), 1)})
