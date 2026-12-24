from props import *
from cast import _limbs
import plant


def doc(p, yaw=0, s=1, **kw):
    """의사 가운을 두른 BMS 선생님"""
    g = bms(p, yaw, s, **kw)
    with g:
        w = M("#ffffff", .7); box((0, .02, -.5), (2.3, .42, .98), w, r=.12); box((0, -.2, -.42), (.05, .05, .7), M("#cfd7df", .6), r=.01); pipe([(-.62, -.22, -.2), (-.35, -.36, -.62), (0, -.38, -.72), (.35, -.36, -.62), (.62, -.22, -.2)], .035, M("#4a5260", .4)); cyl((0, -.42, -.78), .14, .08, M("#c9d2dc", .25, metal=.8), rot=(90, 0, 0), bevel=.02)
        cyl((0, -.18, .98), .24, .07, M("#dfe5ec", .15, metal=.9), rot=(80, 0, 0), bevel=.02); pipe([(-1.0, 0, .72), (-.5, -.1, .92), (0, -.14, .96), (.5, -.1, .92), (1.0, 0, .72)], .04, M("#3d4653", .5))
    return g


def cross(p, s=1): sign("+", p, .7 * s, M("#ff5d5d", .4, coat=.4))


def c1(n):
    stage("#d5eef0", z=-1.55, back=8); toy_light(.95); box((.2, 2.6, 1.0), (7.4, .3, 4.6), M("#f7fafc", .6), r=.1); cross((.2, 2.36, 2.55), 1.2); [box((x, 2.4, .9), (1.3, .08, 1.3), M("#a9d8f0", .15, coat=.8), r=.05) for x in (-2.5, 2.9)]
    doc((-1.45, .2, -.2), yaw=16, s=1.0, arms="point", mouth="open"); cellie((1.75, .1, -.45), yaw=-20, s=.86, arms="front", eyes="dot", brows="sad", mouth="wavy"); rod((2.15, -.75, -.3), (2.75, -.95, .05), .045, M("#ffffff", .2, coat=1), caps=True); ball((2.15, -.75, -.3), .07, M("#ff4d4d", .3)); poni((3.9, -.9, -.72), yaw=-24, s=.52, arms="chin", brows="sad", mouth="o")
    camera((.2, 0, .3), 16, 0, 8, 60); render(n)


def c2(n):
    stage("#dbe3f7", z=-1.55, back=8); toy_light(.95); w = M("#f7fafc", .3, coat=.6)
    pipe([(.5 + math.cos(a) * 1.55, .9, .35 + math.sin(a) * 1.55) for a in (2 * math.pi * i / 32 for i in range(32))], .55, w, cyclic=True); pipe([(.5 + math.cos(a) * 1.05, .42, .35 + math.sin(a) * 1.05) for a in (2 * math.pi * i / 32 for i in range(32))], .05, M("#6fd0f0", .3, emit=2.2), cyclic=True); box((.5, .9, -1.35), (3.0, 1.3, .4), w, r=.1)
    box((-.2, .1, -.62), (5.0, 1.1, .16), M("#a9c8ea", .4, coat=.3), r=.05); box((-2.2, .1, -1.1), (.4, .8, .9), w, r=.06)
    with group((.35, .1, -.0), (0, -90, 0)): cellie((0, 0, 0), s=.62, eyes="dot", mouth="o", arms=None, legs=False)
    doc((-3.1, -1.4, -.72), yaw=26, s=.62, arms="point", mouth="open"); box((3.75, .8, .1), (1.5, .3, 1.5), M("#2a3440", .3, coat=.5), r=.08); box((3.75, .62, .1), (1.28, .04, 1.28), M("#14303c", .3, emit=.1), r=.02); [[ball((3.32 + i * .29, .58, -.32 + j * .28), .07, M("#7fe3ff", .3, emit=1.6), seg=12) for i in range(4)] for j in range(4)]; rod((3.75, .8, -.6), (3.75, .8, -1.5), .1, w)
    camera((.25, 0, .15), 16.4, 0, 9, 60); render(n)


def c3(n):
    stage("#e3f1d6", z=-1.55, back=8); toy_light(.95); m, d = M("#4a5a78", .35, coat=.5), M("#c9d2dc", .25, metal=.7)
    box((.4, .5, -1.35), (3.0, 2.2, .36), m, r=.1); pipe([(1.5, .9, -1.2), (1.75, .9, .2), (1.5, .9, 1.6), (.75, .7, 2.1)], .3, m); cyl((.35, .45, 1.45), .42, 1.9, m, bevel=.08, rot=(0, 0, 0)); cyl((.35, .45, 2.55), .3, .5, d, bevel=.05); cyl((.35, .45, .3), .26, .5, d, r2=.34, bevel=.04); box((.35, .3, -.62), (2.3, 1.7, .14), d, r=.04); cyl((.35, .45, -.9), .3, .35, M("#fff3b8", .3, emit=2.0), bevel=.03)
    lio((.35, .1, -.32), yaw=0, s=.2, arms="up", mouth="open"); cyl((.35, .1, -.54), .5, .03, M("#e8f6ff", .1, coat=1), bevel=0)
    cyl((-2.75, .9, .75), 1.35, .12, M("#ffffff", .4), rot=(90, 0, 0), bevel=.04, seg=64); cyl((-2.75, .82, .75), 1.24, .04, M("#3a434f", .7), rot=(90, 0, 0), bevel=0, seg=64)
    with group((-2.75, .5, .75), (0, 0, 0), .32): __import__("fig02").particle(R=2.9, seed=2, grain=.42, cut=False, cols=("#9aa2ab", "#8a929c", "#aab1b9"))
    poni((3.6, -.7, -.62), yaw=-24, s=.62, arms="point" if False else "up", eyes="wide", mouth="o"); camera((.25, 0, .4), 16, 0, 8, 60); render(n)


def c4(n):
    stage("#ffe3c8", z=-1.55, back=8); toy_light(.95); d = M("#4a5260", .4, coat=.3)
    box((.3, .3, -1.22), (4.4, 1.7, .4), d, r=.12); box((.3, .3, -1.0), (4.2, 1.3, .05), M("#23272d", .8), r=.02); [box((-1.6 + i * .55, .3, -.96), (.06, 1.28, .01), M("#5b6573", .8), r=0) for i in range(8)]; [rod((2.3, .3 + s * .75, -1.1), (2.0, .3 + s * .75, 1.0), .08, M("#c9d2dc", .3, metal=.7)) for s in (-1, 1)]; box((2.0, .3, 1.15), (.3, 1.7, .5), M("#f7fafc", .4), r=.06)
    cellie((-.1, .2, .02), yaw=42, s=.8, tilt=10, arms=((-1.1, -.8, .2), (1.2, .4, .1)), eyes="dot", mouth="open"); [ball((-.95 - k * .22, -.3, .95 + (k % 2) * .28), .08, M("#7fc4ff", .08, coat=1), (1, 1, 1.4)) for k in range(3)]
    box((-3.5, 1.4, .9), (2.0, .2, 1.3), M("#2d5a47", .7), r=.05); [pipe([(-4.15 + i * .28, 1.26, .55), (-4.15 + i * .28, 1.26, 1.15)], .035, M("#ffffff", .8)) for i in range(4)]; pipe([(-4.25, 1.24, .62), (-3.2, 1.24, 1.1)], .035, M("#ffffff", .8)); [pipe([(-2.95 + i * .2, 1.26, .6), (-2.95 + i * .2, 1.26, 1.1)], .035, M("#ffffff", .8)) for i in range(2)]
    doc((3.7, -1.0, -.72), yaw=-26, s=.62, arms="chin", mouth="smile"); camera((.05, 0, .1), 16.4, 0, 9, 60); render(n)


def c5(n):
    stage("#d9ecfb", z=-1.55, back=8); toy_light(.95); box((-1.2, .5, -1.12), (3.9, 1.8, .5), M("#f7fafc", .5), r=.12); box((-1.2, .5, -.8), (3.7, 1.6, .2), M("#a9c8ea", .7), r=.08); box((-2.75, .5, -.55), (.8, 1.2, .3), M("#ffffff", .8), r=.12)
    with group((-1.5, .35, -.1), (0, -80, 0)): cellie((0, 0, 0), s=.78, eyes="dot", mouth="smile", arms=None, legs=False)
    box((2.65, .9, .55), (2.7, .4, 2.1), M("#f7fafc", .35, coat=.5), r=.12); box((2.65, .68, .62), (2.3, .06, 1.6), M("#122a33", .25, coat=.6), r=.05); rod((2.65, .9, -.5), (2.65, .9, -1.5), .12, M("#c9d2dc", .3, metal=.6))
    pts = [(1.72, .1)] + [(2.3 - math.cos(a) * .55, .1 + math.sin(a) * .6) for a in (math.pi * i / 10 for i in range(11))] + [(3.15, .45), (3.6, 1.15)]; pipe([(x, .62, z) for x, z in pts], .045, M("#6ff0c2", .3, emit=2.4))
    for a, b in (((-.7, -.35, .15), (1.6, .5, -.05)), ((-1.6, -.4, .2), (1.6, .5, .2))): pipe([a, (a[0] + .5, a[1] - .2, a[2] + .55), (b[0] - .7, b[1] - .3, b[2] + .4), b], .035, M("#ff8a5c", .4))
    doc((.55, -1.5, -.74), yaw=6, s=.58, arms="up", mouth="open"); camera((.35, 0, .1), 16, 0, 9, 60); render(n)


def c6(n):
    stage("#ffd2c4", z=-1.55, back=8); toy_light(.95)
    cellie((.2, .3, -.36), yaw=0, s=.9, arms="front", eyes="dot", brows="sad", mouth="wavy"); ball((.2, .3, .68), .9, M("#ffc928", .3, coat=.8), (1, 1, .55)); cyl((.2, .28, .66), 1.02, .08, M("#ffc928", .3, coat=.8), bevel=.03)
    st = M("#aab4c0", .2, metal=.9); cyl((-1.75, .3, -.35), .14, 1.9, st, r2=.01, rot=(0, 90, 0), bevel=0); cyl((-2.75, .3, -.35), .42, .16, st, rot=(0, 90, 0), bevel=.04); box((-3.35, .3, -.35), (1.0, .8, .8), M("#ff6b5e", .35, coat=.5), r=.1)
    from ep05 import flame
    [flame((2.0 + k * .5, .3 + (k % 2) * .4, -1.5), .7 + .2 * (k % 2)) for k in range(4)]; box((2.8, .4, 1.55), (1.9, 1.2, .24), M("#8d98a5", .3, metal=.6), r=.04); arrow((2.8, .4, 2.75), (2.8, .4, 1.95), .09, M("#d8453b", .5), hl=.4, head=2.5)
    doc((-2.2, -1.7, -.78), yaw=18, s=.54, arms="wave", mouth="open"); poni((4.4, -1.4, -.78), yaw=-24, s=.48, arms="up", eyes="wide", mouth="o"); camera((.45, 0, .25), 17.2, 0, 8, 60); render(n)


if __name__ == "__main__": main({f"ep12_{i}": f for i, f in enumerate((c1, c2, c3, c4, c5, c6), 1)})
