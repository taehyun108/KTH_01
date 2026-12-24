from sets import *


def c1(n):   # 네 식구 가족사진
    stage("#fbe3b0", z=-1.62, back=6); toy_light(.95)
    building((-3.35, .3, 0), yaw=14, s=1.02, arms="hips"); shelfy((-1.05, .5, -.02), yaw=6, s=1.0, eyes="happy", arms="down", guests=6); drop((1.15, .15, -.36), yaw=-8, s=1.0, arms="wave", mouth="open"); gate((3.45, .4, .1), yaw=-16, s=1.0)
    lio((-2.15, -2.1, -1.12), yaw=10, s=.4, arms="up", mouth="open"); jjirit((2.3, -2.1, -1.2), yaw=-10, s=.33, arms="up", mouth="open")
    camera((.05, 0, .1), 17.2, 0, 7, 60); render(n, 1280, 800)


def coin(p, r=.42, rot=(0, 0, 0)):
    with group(p, rot): cyl((0, 0, 0), r, .15, M("#ffc93c", .28, metal=.35, coat=.6), bevel=.03); cyl((0, 0, .055), r * .74, .06, M("#ffdf7e", .3, metal=.3, coat=.5), bevel=.02)


def c2(n):   # 양극재 — 제일 비싼 몸
    stage("#cfe0ff", z=-1.62, back=7); toy_light(.95)
    building((-.35, .2, 0), yaw=8, s=1.12, arms=((-1.5, -.3, .75), (1.5, -.3, .75)), mouth="open", brows="up")
    for x, y, k in ((-3.2, -.2, 5), (-2.45, -.75, 3), (2.6, -.4, 7), (3.4, .3, 4)):
        for i in range(k): coin((x + .04 * math.sin(i * 2), y, -1.53 + i * .16))
    poni((3.95, -1.9, -.86), yaw=-24, s=.44, arms="up", eyes="wide", mouth="o", bat=.9)
    for p in ((-3.3, 0, 1.4), (2.6, .2, 1.75), (-2.2, .4, 2.1)): spark(p, .22)
    camera((.35, 0, .1), 14.5, 0, 8, 60); render(n)


def cup(p, h, fill, r=.95, col="#4a78e8", water_="#43c08a"):
    x, y, z = p; m = M("#eaf4ff", .06, coat=1, alpha=.24); rim = M(col, .4, coat=.4)
    cyl((x, y, z + h / 2), r, h, m, bevel=.05); cyl((x, y, z + .06), r + .02, .12, rim, bevel=.05)
    for t in (h,): pipe([(x + math.cos(a) * r, y + math.sin(a) * r, z + t) for a in (2 * math.pi * i / 16 for i in range(16))], .055, rim, cyclic=True)
    R = random.Random(3); lay = int(fill / .36)
    for l in range(lay):
        for k in range(8): a = 2 * math.pi * k / 8 + l * .4; ball((x + math.cos(a) * (r - .27), y + math.sin(a) * (r - .27), z + .32 + l * .36), .215, M(water_, .32, coat=.5), seg=24)
        ball((x, y - .1, z + .32 + l * .36), .215, M(water_, .32, coat=.5), seg=24)


def c3(n):   # 음극재 — 적게 담는 쪽에 맞춰진다
    stage("#d9d6f2", z=-1.62, back=7); toy_light(.95)
    shelfy((-2.7, .5, -.06), yaw=16, s=1.0, arms=((-1.2, -.3, -.5), (1.55, -.5, .1)), mouth="open", guests=6)
    cup((.55, 0, -1.62), 2.9, 1.9); cup((3.05, 0, -1.62), 1.95, 1.9, col="#3a3f48")
    pipe([(-.6, -.98, .22), (.55, -1.06, .22), (1.8, -.98, .22), (3.05, -1.06, .22), (4.2, -.98, .22)], .035, M("#ff5d5d", .5, emit=.3))
    sign("+", (.55, -.4, 1.72), .42, M("#ff5d5d", .4)); sign("-", (3.05, -.4, .84), .42, M("#3a3f48", .4))
    camera((.35, 0, .2), 15.6, 0, 9, 60); render(n)


def c4(n):   # 전해액 — 추우면 걸쭉해진다
    stage("#cdeef5", z=-1.45, back=7); toy_light(.92)
    ball((0, .4, -1.62), 1, M(C["pool"], .06, coat=1), (4.6, 2.6, .34), seg=64); pipe([(math.cos(a) * 4.65, .4 + math.sin(a) * 2.65, -1.45) for a in (2 * math.pi * i / 24 for i in range(24))], .14, M("#ffffff", .4, coat=.5), cyclic=True)
    drop((-1.5, .5, .1), yaw=12, s=1.12, arms="pointL", mouth="open", legs=False); lio((1.35, -.4, -.65), yaw=-22, s=.6, arms="up", mouth="open", legs=False); lio((2.9, .4, -.85), yaw=-34, s=.52, arms="up", eyes="happy", mouth="smile", legs=False)
    splash((1.35, -.6, -1.2), .9); splash((2.9, .2, -1.25), .8, seed=6); splash((-1.5, .1, -1.1), 1.2, seed=9)
    camera((.2, 0, .1), 14, 0, 12, 60); render(n)


def c5(n):   # 분리막 — 리튬만 통과
    stage("#ffd9e3", z=-1.65, back=7); toy_light(.95)
    gate((.35, .3, .02), yaw=0, s=1.12, arms=((-1.35, -.9, -.1), (1.35, -.3, -.6)), mouth="flat")
    lio((-.55, -1.5, -1.02), yaw=24, s=.5, arms="up", eyes="happy", mouth="open"); lio((2.75, -.6, -1.02), yaw=24, s=.5, arms="wave", mouth="open")
    jjirit((-3.35, -1.2, -1.12), yaw=24, s=.42, arms="hips", eyes="dot", mouth="sad", brows="sad")
    with group((-1.62, -1.0, .1), (0, 0, 0), .62): cyl((0, 0, 0), .62, .12, M("#ff4d4d", .4, coat=.5), rot=(90, 0, 0), bevel=.03); box((0, -.09, 0), (.8, .06, .2), M("#ffffff", .5), r=.03)
    camera((-.2, 0, .1), 14, 0, 8, 60); render(n)


def c6(n):   # 손발이 맞아야 100%
    stage("#c9f0dd", z=-1.62, back=6); toy_light(.95)
    kw = dict(eyes="happy", mouth="open", arms="up")
    building((-3.5, .6, .1), yaw=12, s=.86, **kw); shelfy((-1.55, .9, .05), yaw=6, s=.84, guests=9, **kw); drop((1.75, .8, -.25), yaw=-6, s=.84, **kw); gate((3.75, .7, .1), yaw=-12, s=.82, brows=None, **kw)
    poni((.1, -.9, -.1), yaw=0, s=.9, bat=.97, **kw); lio((-2.35, -1.7, -1.02), yaw=12, s=.48, **kw); jjirit((2.5, -1.7, -1.12), yaw=-12, s=.4, **kw)
    R = random.Random(4)
    for i in range(34): box((R.uniform(-5, 5), R.uniform(-1, 2.5), R.uniform(.9, 3.6)), (.16, .03, .1), M(R.choice(["#ff6b6b", "#ffc928", "#4a78e8", "#43c08a", "#c08aff"]), .5), r=.01, rot=[R.uniform(0, 180) for _ in range(3)])
    camera((.05, 0, .5), 16, 0, 8, 59); render(n, 1280, 860)


if __name__ == "__main__": main({f"ep02_{i}": f for i, f in enumerate((c1, c2, c3, c4, c5, c6), 1)})
