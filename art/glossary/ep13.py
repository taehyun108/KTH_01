from props import *
from ep11 import cap
import plant


def ladder(x, y, z0, z1, m):
    [rod((x + s * .32, y, z0), (x + s * .32, y, z1), .055, m, seg=12) for s in (-1, 1)]; [rod((x - .32, y, z0 + .3 + i * .42), (x + .32, y, z0 + .3 + i * .42), .045, m, seg=10) for i in range(int((z1 - z0 - .3) / .42) + 1)]


def c1(n):   # 용량 × 높이 = 에너지
    stage("#d2ecfa", z=-1.55, back=9); toy_light(.95); wd = M("#c8935a", .6); wt = M(C["pool"], .06, coat=1)
    for x, h, c in ((-2.75, .95, "#c98a3a"), (1.55, 2.05, "#4a78e8")):
        ladder(x, 1.0, -1.55, h - .1, wd); box((x, .8, h), (1.7, 1.3, .14), wd, r=.04); cyl((x, .75, h + .52), .6, .9, M(c, .35, coat=.5), bevel=.06); cyl((x, .75, h + .96), .54, .05, wt, bevel=0)
        pipe([(x + .55, .5, h + .55), (x + .95, .3, h + .5), (x + 1.1, .2, h - .2), (x + 1.12, .15, -1.3)], .13, wt); splash((x + 1.12, .0, -1.45), .7 if h < 1.5 else 1.15, 10, seed=int(h * 10))
        g_ = (x + 1.12, .1, -.55 if h < 1.5 else -.35); r = .5 if h < 1.5 else .72; pipe([(g_[0] + math.cos(a) * r, g_[1] - .25, g_[2] + math.sin(a) * r) for a in (2 * math.pi * i / 20 for i in range(20))], .06, M("#8d98a5", .3, metal=.6), cyclic=True); [box((g_[0] + math.cos(a) * r, g_[1] - .25, g_[2] + math.sin(a) * r), (.12, .3, .22), M("#ffc928", .4), r=.02, rot=(0, -math.degrees(a), 0)) for a in (2 * math.pi * i / 8 for i in range(8))]
    drop((-.55, -1.0, -.92), yaw=0, s=.56, arms="up", mouth="open"); poni((4.25, -.9, -.72), yaw=-24, s=.52, arms="up", eyes="wide", mouth="o"); camera((.35, 0, .65), 17.4, 0, 8, 60); render(n)


def c2(n):   # C-rate — 빨대
    stage("#ffe1cf", z=-1.55, back=8); toy_light(.95); gl = M("#eaf6fb", .05, coat=1, alpha=.28); ju = M("#ffb347", .15, coat=.8, alpha=.92)
    for x, r, c in ((-1.95, .05, "#5b88f2"), (2.0, .15, "#4a78e8")): cyl((x, -.7, -.85), .55, 1.35, gl, r2=.66, bevel=.05); lv = .95 if r < .1 else .35; cyl((x, -.7, -1.5 + lv / 2), .52, lv, ju, bevel=.04); pipe([(x - .1, -.7, -1.3), (x + .02, -.62, -.1), (x + .1, -.42, .42), (x + .12, -.1, .5)], r, M("#ff5d7a", .4, coat=.4))
    cellie((-1.85, .85, .02), yaw=2, s=1.0, arms="front", eyes="dot", mouth="o"); cellie((2.12, .85, .02), yaw=-2, s=1.0, arms="hips", eyes="happy", mouth="o"); [spark((x, .6, z), .18) for x, z in ((3.45, 1.0), (.85, 1.15))]
    lio((-4.1, -.9, -.95), yaw=22, s=.5, arms="chin", mouth="o"); cyl((.1, 2.2, 1.55), .62, .12, M("#ffffff", .4), rot=(90, 0, 0), bevel=.03); rod((.1, 2.1, 1.55), (.1, 2.1, 1.98), .04, M(INK, .4)); rod((.1, 2.1, 1.55), (.4, 2.1, 1.42), .04, M(INK, .4)); camera((-.15, 0, .15), 16, 0, 9, 60); render(n)


def c3(n):   # 내부저항
    stage("#cfdff2", z=-1.55, back=8); toy_light(.92, warm="#eef4ff"); R = random.Random(3); [ball((R.uniform(-5, 5), R.uniform(-1, 3), R.uniform(-1, 3.6)), R.uniform(.04, .08), M("#ffffff", .6, emit=.4), seg=12) for _ in range(34)]
    ball((.2, .3, -1.72), 1, M("#8a6f55", .35, coat=.6), (3.6, 1.7, .42)); [ball((.2 + math.cos(a) * 2.5, .3 + math.sin(a) * 1.05, -1.36), r, M("#8a6f55", .35, coat=.6), (1.2, 1, .6)) for a, r in ((.4, .3), (2.2, .35), (3.9, .28), (5.2, .33))]
    cellie((.2, .2, -.32), yaw=30, s=.96, tilt=10, arms=((-1.2, -.6, .3), (1.35, -.2, .5)), eyes="x", mouth="wavy", legs=False); [ball((-.75 - k * .2, -.4, .95 + (k % 2) * .3), .09, M("#7fc4ff", .08, coat=1), (1, 1, 1.4)) for k in range(3)]; [pipe([(x, -.2, 1.35), (x + .1, -.2, 1.6), (x - .05, -.2, 1.85), (x + .08, -.2, 2.1)], .04, M("#ff7a4d", .5, emit=.4)) for x in (-.1, .3, .7)]
    lio((-3.3, -.9, -.92), yaw=24, s=.54, arms="up", brows="sad", mouth="o"); poni((3.6, -.9, -.68), yaw=-24, s=.56, arms="front", brows="sad", mouth="wavy"); camera((.1, 0, .2), 15.6, 0, 9, 60); render(n)


def c4(n):   # 수명 — 80%면 합격
    stage("#d8efd2", z=-1.55, back=8); toy_light(.95); box((.2, .5, -1.46), (12, 3.2, .1), M("#e2a06b", .8), r=.02); [box((.2, -.55 + k * 1.05, -1.4), (12, .06, .01), M("#ffffff", .6), r=0) for k in range(3)]
    for sx in (-1, 1): rod((1.7 + sx * 1.6, .9, -1.5), (1.7 + sx * 1.6, .9, 2.0), .08, M("#8d98a5", .3, metal=.5))
    box((1.7, .9, 1.75), (3.4, .12, .72), M("#ffffff", .5), r=.04); [box((.25 + i * .32, .82, 1.6 + (i % 2) * .3), (.3, .04, .28), M("#262b33", .5), r=0) for i in range(10)]
    cellie((1.35, .1, -.36), yaw=24, s=.9, tilt=6, arms="up", eyes="happy", mouth="open"); pipe([(.65, -.65, .6), (1.3, -.78, .5), (2.05, -.6, .62)], .05, M("#ff5d5d", .5)); g = M("#f3f5f8", .8)
    with group((-2.7, .3, -.4), (0, 0, 14)): cellie((0, 0, 0), s=.84, eyes="sleep", mouth="smile", arms="down", col="#8d99a6"); [ball((x, -.76, -.22 + z), r, g, (1, .5, 1), seg=20) for x, z, r in ((-.22, 0, .16), (.0, -.08, .2), (.22, 0, .16), (0, -.3, .15))]; rod((1.02, -.4, -.2), (1.05, -.4, -1.1), .05, M("#a8744a", .6), caps=True)
    lio((4.2, -.9, -.95), yaw=-26, s=.5, arms="up", mouth="open"); camera((.4, 0, .25), 16.4, 0, 8, 60); render(n)


def c5(n):   # 20~80%
    stage("#fff0cc", z=-1.55, back=8); toy_light(.95); poni((-.9, .2, .12), yaw=6, s=1.05, arms="up", eyes="happy", mouth="open", bat=.72)
    box((2.2, .8, .3), (.95, .5, 3.1), M("#f7fafc", .35, coat=.5), r=.18); [box((2.2, .52, -.95 + i * .32), (.62, .06, .24), M("#ef4b43" if i in (0, 1) else "#ffb020" if i in (7, 8) else "#37b679", .4, emit=.25), r=.03) for i in range(9)]
    for z in (-.47, 1.13): rod((1.55, .4, z), (2.85, .4, z), .035, M(INK, .4)); 
    pipe([(3.2, .5, -.4), (3.45, .5, .3), (3.2, .5, 1.05)], .06, M("#37b679", .4)); lio((-3.6, -.9, -.93), yaw=22, s=.52, arms="wave", mouth="open"); lio((4.35, -.9, -.95), yaw=-26, s=.5, arms="up", eyes="happy", mouth="open"); camera((.3, 0, .15), 16, 0, 8, 60); render(n)


def c6(n):   # 다 1등은 없다
    stage("#ffd9e3", z=-1.6, back=8); toy_light(.95)
    for x, h, c in ((0, 1.35, "#ffd04a"), (-1.9, .95, "#d5dce4"), (1.9, .7, "#d98a56")): box((x, .7, -1.6 + h / 2), (1.8, 1.6, h), M("#ffffff", .5), r=.06); box((x, -.12, -1.6 + h / 2), (1.0, .05, h * .45), M(c, .4, metal=.3), r=.03)
    cellie((0, .7, .72), yaw=0, s=.7, arms="up", eyes="happy", mouth="open", col="#4a78e8"); cap((-1.9, .7, .1), yaw=6, s=.64, arms="hips", mouth="smile", brows=None); cellie((1.9, .7, .06), yaw=-6, s=.7, arms="hips", mouth="smile", col="#c98a3a")
    for x, z, c in ((0, .28, "#ffd04a"), (-1.9, -.32, "#d5dce4"), (1.9, -.36, "#d98a56")): cyl((x, .06, z + .1), .17, .05, M(c, .25, metal=.7), rot=(90, 0, 0), bevel=.01)
    poni((3.9, -1.0, -.74), yaw=-24, s=.52, arms="up", mouth="open"); lio((-3.9, -1.0, -.98), yaw=24, s=.5, arms="up", mouth="open"); R = random.Random(4); [box((R.uniform(-5, 5), R.uniform(-1, 2.5), R.uniform(1.4, 3.8)), (.16, .03, .1), M(R.choice(["#ff6b6b", "#ffc928", "#4a78e8", "#43c08a", "#c08aff"]), .5), r=.01, rot=[R.uniform(0, 180) for _ in range(3)]) for _ in range(30)]
    camera((0, 0, .25), 16.4, 0, 9, 60); render(n)


if __name__ == "__main__": main({f"ep13_{i}": f for i, f in enumerate((c1, c2, c3, c4, c5, c6), 1)})
