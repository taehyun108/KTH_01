from ep05 import chefhat, pot
from cells import *
from plant import film, roll, STEEL
from sets import *


def c1(n):   # 죽 쑤기
    stage("#ffe3c2", z=-1.55, back=7); toy_light(.95)
    pot((.7, .3, -1.55), 1.15, "#5b7cfa", "#2a2d33"); lio((-2.3, .1, -.25), yaw=22, s=.92, arms=((-1.18, -.15, -.62), (1.55, -.4, .62)), eyes="happy", mouth="open", plus=False); chefhat((-2.27, .1, .62), .82); rod((-.75, -.2, .42), (.75, .2, .12), .07, M("#c8935a", .6), caps=True)
    for x, c in ((3.0, "#2f3338"), (3.95, "#f4e3b0")): cyl((x, -.6, -1.05), .42, 1.0, M("#ffffff", .2, coat=.8), bevel=.06); cyl((x, -.6, -.98), .43, .5, M(c, .6), bevel=.02); cyl((x, -.6, -.48), .36, .16, M("#ff8a65", .4), bevel=.04)
    camera((.45, 0, .05), 14.8, 0, 11, 60); render(n)


def c2(n):   # 바르고 누르기
    stage("#d6e6fb", z=-1.55, back=7); toy_light(.95)
    with group((0, .4, -1.55)): roll(.35, 1.95, .72, 2.4, "#c3ccd6"); roll(.35, .48, .72, 2.4, "#c3ccd6"); film([(-5.2, 1.18), (-2.6, 1.2), (.35, 1.22), (3.2, 1.22), (5.8, 1.22)], 1.8, "#d98a56", 1); film([(-3.0, 1.27), (.35, 1.26), (3.2, 1.26), (5.8, 1.26)], 1.55, "#2b2f35", 1)
    poni((.35, .3, 2.42), yaw=0, s=.68, arms="up", eyes="happy", mouth="open"); lio((-2.9, -1.2, -.92), yaw=20, s=.52, arms="wave", mouth="open"); shine = [spark((x, -.8, z), .16) for x, z in ((2.2, .75), (-1.7, .9))]
    camera((.05, 0, .55), 15.4, 0, 10, 60); render(n)


def c3(n):   # 김밥 말기
    stage("#d9f0cf", z=-1.5, back=7); toy_light(.95)
    box((.2, .2, -1.36), (7.6, 3.4, .26), M("#e2b888", .6), r=.08); [rod((-1.9 + i * .2, -1.3, -1.2), (-1.9 + i * .2, 1.7, -1.2), .075, M("#cfe39a", .6), seg=10) for i in range(24)]
    with group((-.9, 1.25, -.08), (90, 0, 0)): jelly(-.0, 2.5, 4.75, .14, .22, tails=(3.6, 3.1, 2.6, 2.1), dirn=1)
    lio((-3.4, -.3, -.42), yaw=36, s=.78, arms=((.2, -1.25, .1), (1.5, -.4, .1)), mouth="open", brows="up"); poni((4.05, -.9, -.62), yaw=-26, s=.52, arms="up", eyes="wide", mouth="open"); camera((.2, 0, .1), 15.6, 0, 13, 60); render(n)


def c4(n):   # 샌드위치 쌓기
    stage("#ffe0ec", z=-1.5, back=7); toy_light(.95)
    cyl((0, .2, -1.4), 2.5, .16, M("#ffffff", .25, coat=.8), r2=2.8, bevel=.05)
    for i in range(11): k = i % 4; box((R_(i) * .05, .2 + R_(i + 3) * .05, -1.2 + i * .2), ((3.3, 2.3, .13), (3.05, 2.1, .17), (3.3, 2.3, .13), (3.15, 2.2, .17))[k], M((SEPA, "#5b6f9c", SEPA, "#3a3f48")[k], .5, coat=.15), r=.05)
    box((0, .2, 2.0), (3.3, 2.3, .13), M(SEPA, .5), r=.05, rot=(0, -5, 0)); lio((-3.2, -.4, -.62), yaw=24, s=.72, arms=((-1.0, -.4, .3), (1.5, -.4, .75)), mouth="open", eyes="happy"); poni((3.4, -.7, -.5), yaw=-22, s=.6, arms="up", mouth="open")
    camera((.05, 0, .3), 14.8, 0, 11, 60); render(n)


def R_(i): return math.sin(i * 12.9898) * 1.7 % 1 - .5


def c5(n):   # 첫 충전 — 깨어나기
    stage("#cfd4f2", z=-1.5, back=7); toy_light(.8, warm="#e8e6ff", cool="#cfd6ff")
    box((.2, .3, -1.0), (4.4, 2.0, .5), M("#c8935a", .6), r=.16); box((.2, .3, -.68), (4.1, 1.8, .34), M("#ffffff", .8), r=.14); box((-1.75, .3, -.36), (.9, 1.3, .32), M("#ffffff", .85), r=.14)
    with group((-.35, .15, -.05), (0, -78, 0)): cellie((0, 0, 0), s=.92, eyes="sleep", mouth="smile", arms=None, legs=False)
    box((1.25, .28, -.12), (2.3, 1.75, .8), M("#8fb8ff", .8), r=.3, seg=7); box((-1.94, .17, .29), (.3, .34, .34), M("#7d8794", .4), r=.07, rot=(0, 12, 0)); pipe([(-2.05, .2, .32), (-2.3, .35, .55), (-2.75, .7, 1.05), (-3.45, .85, .95), (-3.8, .8, .0), (-3.8, .8, -1.3)], .07, M("#ffffff", .4)); box((-3.8, .7, -1.05), (.8, .6, .9), M("#ffffff", .3, coat=.5), r=.12); ball((-3.8, .36, -.9), .09, M("#3fd68a", .3, emit=3))
    lio((3.35, -.9, -.95), yaw=-26, s=.5, arms="front", eyes="happy", mouth="smile"); ball((3.5, 5, 3.0), .75, M("#ffeeb0", .4, emit=1.4)); ball((3.85, 4.4, 3.15), .66, M("#cfd4f2", .9)); [spark((x, 3, z), .13, "#fff3b0") for x, z in ((-3.2, 2.9), (-.8, 3.2), (1.6, 2.7))]
    camera((-.05, 0, .25), 14.8, 0, 10, 60); render(n)


def c6(n):   # 비슷한 친구끼리
    stage("#cbeee0", z=-1.5, back=7); toy_light(.95)
    for i, (x, c, m_, k) in enumerate(((-3.1, "#4a78e8", "open", 1.0), (-1.5, "#4a78e8", "smile", 1.0), (.1, "#4a78e8", "open", 1.0))): cellie((x, .3, -.3), yaw=-x * 3, s=.86, arms="up" if i % 2 == 0 else "hips", mouth=m_, eyes="happy" if i == 1 else "dot")
    cellie((2.15, .3, -.5), yaw=-10, s=.7, col="#f2a13a", arms="down", mouth="flat", brows="sad"); box((-1.5, .4, -1.44), (5.3, 1.9, .1), M("#ffffff", .5), r=.04)
    lio((4.0, -.8, -.92), yaw=-28, s=.52, arms="chin", mouth="o"); rod((3.05, .6, -1.5), (3.05, .6, 1.6), .06, M("#8a94a6", .4)); [box((2.95, .6, -1.2 + i * .45), (.26, .05, .05), M("#8a94a6", .4), r=0) for i in range(6)]
    camera((.25, 0, .1), 15.2, 0, 8, 60); render(n)


if __name__ == "__main__": main({f"ep07_{i}": f for i, f in enumerate((c1, c2, c3, c4, c5, c6), 1)})
