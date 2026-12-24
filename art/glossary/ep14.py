from props import *
from ep05 import flame
from ep04 import spike


def c1(n):   # 해마다 두꺼워지는 겉옷
    stage("#e3e0f4", z=-1.62, back=8); toy_light(.95); shelfy((-.6, .5, .0), yaw=4, s=1.06, eyes="sleep", mouth="smile", arms="down", guests=3)
    for k, c in enumerate(("#8fe0c4", "#ffcf8a", "#ff9fb0")): w = 1.28 + k * .2; pipe([(-.6 + math.cos(a) * w, .5 + math.sin(a) * (w * .78), .92 - k * .17) for a in (2 * math.pi * i / 28 for i in range(28))], .19, M(c, .8), cyclic=True)
    for k, c in enumerate(("#8fe0c4", "#ffcf8a", "#ff9fb0")): box((-.6 + .62 + k * .16, .5 - .92 - k * .15, .3 - k * .1), (.24, .1, 1.0), M(c, .8), r=.04, rot=(0, -6, 0))
    cellie((-3.75, .6, -.55), yaw=16, s=.72, eyes="sleep", mouth="smile", col="#8d99a6", arms="down"); rod((-2.85, -.05, -.4), (-2.85, -.05, -1.55), .045, M("#a8744a", .6), caps=True)
    lio((1.9, -1.0, -1.02), yaw=-22, s=.48, arms="up", brows="sad", mouth="o"); lio((3.0, -.6, -1.02), yaw=-26, s=.48, arms="front", brows="sad", mouth="sad"); camera((-.2, 0, .1), 15.8, 0, 8, 60); render(n)


def c2(n):   # 금 간 양극
    stage("#d8e4fb", z=-1.62, back=8); toy_light(.95); building((-.4, .3, .02), yaw=6, s=1.16, arms="hips" if False else "front", eyes="dot", brows="sad", mouth="wavy")
    d = M("#1d2b55", .7)
    for pts in ([(-1.12, 1.15), (-.87, .86), (-1.04, .6), (-.84, .36)], [(.75, 1.2), (.55, .92), (.8, .66)], [(.85, -.75), (.62, -.98), (.82, -1.2)]): pipe([(-.4 + x, -.62, z) for x, z in pts], .04, d)
    with group((.62, -.66, .95), (0, 28, 0)): box((0, 0, 0), (.95, .1, .32), M("#f3c9a0", .7), r=.05); box((0, -.04, 0), (.32, .08, .3), M("#ffe3c8", .7), r=.03)
    R = random.Random(6); [box((R.uniform(-2.6, 1.9), R.uniform(-1.6, -.9), -1.52), (.2, .16, .14), M("#4a78e8", .5), r=.03, rot=[R.uniform(0, 90) for _ in range(3)]) for _ in range(12)]; bms((3.1, -.6, -.72), yaw=-24, s=.66, arms="point" if False else "chin", mouth="o"); lio((-3.5, -.9, -.96), yaw=22, s=.5, arms="up", brows="sad", mouth="o"); camera((-.1, 0, .1), 15.6, 0, 8, 60); render(n)


def c3(n):   # 추우면 끈적
    stage("#cfe2f6", z=-1.55, back=8); toy_light(.92, warm="#eef4ff"); R = random.Random(8); [ball((R.uniform(-5.2, 5.2), R.uniform(-1.4, 3), R.uniform(-1, 3.8)), R.uniform(.04, .09), M("#ffffff", .6, emit=.4), seg=12) for _ in range(44)]
    jl = M("#7fc3dc", .22, coat=1, alpha=.88); ball((.9, .3, -1.72), 1, jl, (3.7, 2.0, .62)); drop((-2.6, .3, -.42), yaw=18, s=.98, arms="front", eyes="dot", brows="sad", mouth="wavy"); pipe([(-2.6 + math.cos(a) * .72, .3 + math.sin(a) * .74, .26) for a in (2 * math.pi * i / 22 for i in range(22))], .15, M("#ff7a6b", .8), cyclic=True); box((-2.2, -.52, -.12), (.26, .1, .72), M("#ff7a6b", .8), r=.05, rot=(0, 10, 0))
    for x, a in ((.0, "up"), (1.5, "front"), (3.0, "up")): lio((x, -.1 - (x % 2) * .3, -.72), yaw=40, s=.52, tilt=10, arms=a, eyes="x" if x == 1.5 else "dot", brows=None if x == 1.5 else "sad", mouth="wavy", legs=False)
    camera((.1, 0, .15), 15.8, 0, 10, 60); render(n)


def c4(n):   # 불씨 — 두 집이 닿는 순간
    stage("#ffd9c2", z=-1.62, back=8); toy_light(.95); shelfy((-2.55, .5, .02), yaw=24, s=.98, eyes="wide", mouth="o", arms=((-1.2, -.2, .5), (1.35, -.3, .1)), guests=6); building((2.65, .5, .02), yaw=-24, s=.98, eyes="wide", mouth="o", arms=((-1.35, -.3, .1), (1.2, -.2, .5)))
    gate((.1, 1.6, -.1), yaw=0, s=.86, eyes="x", mouth="wavy", brows=None, arms=None); 
    with group((.05, .1, -.05), (0, 78, 0)): spike((0, 0, -1.3), 2.5, 0, .2)
    ball((.45, -.1, .02), .34, M("#fff2b0", .3, emit=6)); [rod((.45 + math.cos(a) * .5, -.15, .02 + math.sin(a) * .5), (.45 + math.cos(a) * .95, -.15, .02 + math.sin(a) * .95), .05, M("#ff9a3c", .4, emit=2.5), caps=True) for a in (2 * math.pi * i / 9 for i in range(9))]
    poni((0, -2.0, -.84), yaw=0, s=.44, arms="up", eyes="dot", brows="sad", mouth="wavy"); camera((.05, 0, .1), 15.4, 0, 8, 60); render(n)


def c5(n):   # 도미노
    stage("#ffcdb5", z=-1.55, back=8); toy_light(.95)
    for i, (x, a, c) in enumerate(((-3.5, 62, "#ffe08a"), (-2.35, 48, "#ffc45c"), (-1.15, 34, "#ff9d4a"), (.15, 16, "#ff7a45"), (1.5, 0, "#f4553d"), (2.8, 0, "#d93a35"))): 
        with group((x, .4, -1.52), (0, a, 0)): box((0, 0, 1.15), (.3, 1.5, 2.3), M(c, .35, coat=.5), r=.08)
    [flame((x, .1, -1.55), s) for x, s in ((3.65, 1.35), (4.4, 1.0), (3.2, .8))]; lio((-4.4, -1.2, -.96), yaw=30, s=.48, arms="up", eyes="wide", mouth="o"); poni((-.4, -1.9, -.8), yaw=6, s=.46, arms="up", eyes="dot", mouth="wavy", brows="sad"); camera((-.05, 0, .3), 17.8, 0, 9, 60); render(n)


def c6(n):   # BMS 가 지킨다
    stage("#d2efdc", z=-1.62, back=8); toy_light(.95); bms((.1, .3, -.02), yaw=0, s=1.24, arms=((-1.35, -.9, .4), (1.35, -.9, .4)), mouth="open", brows="angry"); 
    for x, c in ((-3.2, "#ef4b43"), (3.4, "#ef4b43")): 
        cyl((x, .9, .1), .1, 3.2, M("#8d98a5", .3, metal=.5), bevel=.02); box((x, .8, 1.45), (.8, .4, 1.3), M("#262b33", .4), r=.1); ball((x, .58, 1.8), .24, M(c, .3, emit=2.4), (1, .5, 1)); ball((x, .58, 1.15), .24, M("#3a4a3f", .4), (1, .5, 1))
    cellie((-2.4, -1.0, -.95), yaw=16, s=.46, arms="up", eyes="happy", mouth="open"); cellie((2.6, -1.0, -.95), yaw=-16, s=.46, arms="up", eyes="happy", mouth="open", col="#5b88f2"); lio((3.7, -1.3, -1.06), yaw=-24, s=.42, arms="up", mouth="open"); camera((.1, 0, .2), 15.6, 0, 8, 60); render(n)


if __name__ == "__main__": main({f"ep14_{i}": f for i, f in enumerate((c1, c2, c3, c4, c5, c6), 1)})
