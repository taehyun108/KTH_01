from props import *


def c1(n):   # 혼자서는 무리
    stage("#cfe6fb", z=-1.5, back=8); toy_light(.95)
    box((.9, .6, -1.44), (9.5, 2.9, .1), M("#8d98a5", .8), r=.03); [box((-3 + i * 1.6, -.55, -1.38), (.8, .1, .02), M("#ffffff", .6), r=0) for i in range(6)]
    car((1.9, .7, -1.4), 0, 1.35); cellie((-1.5, .1, -.42), yaw=66, s=.72, tilt=18, arms=((1.0, -.9, .2), (1.5, -.7, .3)), eyes="x", mouth="wavy", legs=False); [pipe([(-1.75 + k * .4, .12, -.98), (-1.95 + k * .5, .05, -1.3)], .08, M("#4a78e8", .3, coat=.6)) for k in (0, 1)]
    [ball((-2.45 + x, -.3, z), .09, M("#7fc4ff", .08, coat=1), (1, 1, 1.4)) for x, z in ((0, .5), (.35, .85), (-.3, .2))]; poni((4.6, -1.5, -.72), yaw=-24, s=.48, arms="chin", mouth="o"); camera((.85, 0, .1), 17.6, 0, 8, 60); render(n)


def c2(n):   # 손잡으면 모듈
    stage("#ffe7c4", z=-1.55, back=8); toy_light(.95)
    fr = M("#8d98a5", .3, metal=.5)
    for z in (-1.4, 1.25): box((.1, .6, z), (8.2, 1.7, .16), fr, r=.05)
    for x in (-4.0, 4.2): box((x, .6, -.08), (.16, 1.7, 2.8), fr, r=.05)
    for i in range(5): cellie((-3.0 + i * 1.55, .35, -.02), yaw=0, s=.74, arms=((-1.02, -.2, -.1), (1.02, -.2, -.1)), eyes=("dot", "happy")[i % 2], mouth=("open", "smile")[i % 2], col=("#4a78e8", "#5b88f2")[i % 2])
    for i in range(4): box((-2.22 + i * 1.55, .35, .98), (1.0, .3, .08), M("#d98a56", .3, metal=.7), r=.02)
    lio((-4.0, -2.0, -1.0), yaw=20, s=.46, arms="wave", mouth="open"); camera((-.05, 0, .1), 18, 0, 8, 60); render(n)


def c3(n):   # BMS 선생님
    stage("#d6f0e2", z=-1.55, back=8); toy_light(.95)
    box((.2, 2.2, .9), (5.4, .16, 3.2), M("#2d5a47", .7), r=.05); box((.2, 2.1, -.72), (5.6, .2, .12), M("#c8935a", .6), r=.03); pts = [(-2.0, .3), (-1.3, 1.1), (-.6, .6), (.1, 1.4), (.9, .9), (1.7, 1.7), (2.4, 1.5)]; pipe([(x, 2.08, z) for x, z in pts], .045, M("#ffffff", .8))
    bms((-1.5, .6, -.2), yaw=12, s=1.05, arms=((-1.18, -.15, -.62), (1.5, -.3, .8)), mouth="open"); rod((.05, .25, .65), (.75, .4, 1.45), .035, M("#c8935a", .6), caps=True)
    cellie((1.5, -.6, -.75), yaw=-14, s=.6, arms="up", mouth="open"); cellie((2.8, -.4, -.75), yaw=-18, s=.6, col="#ff7a5c", eyes="x", mouth="wavy", arms="front"); cellie((4.0, -.1, -.75), yaw=-22, s=.6, mouth="smile"); ball((2.9, -.45, .32), .2, M("#ffffff", .9, alpha=.8)); ball((3.12, -.45, .6), .15, M("#ffffff", .9, alpha=.8))
    camera((.55, 0, .3), 16, 0, 8, 60); render(n)


def c4(n):   # 냉각판과 방염판
    stage("#c9ecfb", z=-1.6, back=8); toy_light(.95)
    box((.1, .3, -1.36), (7.8, 2.6, .34), M("#a9dcf5", .15, coat=1), r=.1); [pipe([(-3.6, -.6 + k * .62, -1.17), (-1.8, -.6 + k * .62, -1.13), (0, -.6 + k * .62, -1.17), (1.8, -.6 + k * .62, -1.13), (3.8, -.6 + k * .62, -1.17)], .08, M("#4fa8e0", .1, coat=1)) for k in range(4)]
    cellie((-2.7, .2, -.12), yaw=8, s=.74, eyes="happy", mouth="smile", arms="down"); cellie((-1.1, .2, -.12), yaw=4, s=.74, eyes="happy", mouth="open", arms="up")
    box((.55, .3, .0), (.22, 2.2, 2.6), M("#f2f4f7", .7), r=.06); [box((.42, -.3 + k * .6, .0), (.03, .1, 2.2), M("#c5ccd5", .7), r=0) for k in range(3)]
    cellie((2.2, .2, -.12), yaw=-6, s=.74, col="#ff6a4d", eyes="x", mouth="wavy", arms="up")
    from ep05 import flame
    flame((3.4, .3, -1.2), .95); flame((1.3, .75, -1.2), .7); flame((2.4, 1.0, .3), .8); poni((-4.3, -1.5, -.78), yaw=24, s=.46, arms="up", eyes="wide", mouth="o"); camera((-.3, 0, .1), 17.4, 0, 11, 60); render(n)


def c5(n):   # CTP
    stage("#e8dcfa", z=-1.55, back=8); toy_light(.95)
    def tray(x): box((x, .4, -1.35), (3.9, 2.9, .3), M("#6c7886", .4), r=.08)
    tray(-2.35); tray(2.55); b = M("#4a78e8", .3, coat=.6)
    for i in range(2):
        for j in range(2):
            cx, cy = -3.2 + i * 1.75, -.25 + j * 1.35; box((cx, cy, -1.12), (1.45, 1.1, .12), M("#aab4c0", .4, metal=.3), r=.03); [box((cx + s * .72, cy, -.72), (.09, 1.1, .8), M("#aab4c0", .4, metal=.3), r=.02) for s in (-1, 1)]; [box((cx - .45 + k * .3, cy, -.72), (.24, .86, .66), b, r=.04) for k in range(4)]
    for k in range(11): box((.86 + k * .335, .4, -.72), (.28, 2.5, .82), b, r=.05)
    arrow((-.2, -.2, .3), (.5, -.2, .3), .08, M("#262b33", .5), hl=.4, head=2.4); lio((-.1, -2.0, -.98), yaw=6, s=.5, arms="up", mouth="open", eyes="happy"); poni((4.6, -1.8, -.74), yaw=-22, s=.48, arms="up", mouth="open")
    camera((.4, 0, -.1), 17.8, 0, 22, 60); render(n)


def c6(n):   # 부릉
    stage("#cdeac4", z=-1.5, back=9); toy_light(.95)
    box((0, .6, -1.44), (14, 2.9, .1), M("#8d98a5", .8), r=.03); [box((-5.5 + i * 1.7, -.55, -1.38), (.85, .1, .02), M("#ffffff", .6), r=0) for i in range(8)]
    car((0, .7, -1.2), 0, 1.75); box((0, .7, -.98), (4.1, 2.0, .26), M("#4a78e8", .3, coat=.6), r=.08); [box((-1.75 + i * .5, -.31, -.98), (.38, .05, .16), M("#8fb0ff", .4), r=.02) for i in range(8)]
    lio((-.75, .75, 1.74), yaw=0, s=.42, arms="up", mouth="open", eyes="happy", legs=False); poni((.6, .75, 1.9), yaw=-6, s=.42, arms="up", mouth="open", eyes="happy", legs=False, bat=.95)
    for i, x in enumerate((-4.6, 4.7)): tree((x, 2.8, -1.5), 1.25); [cloud((x, 6, 3.6), .8) for x in (-3.6, 3.2)]; [pipe([(-4.6 - k * .2, -.3, -.6 + k * .4), (-3.6 - k * .2, -.3, -.6 + k * .4)], .04, M("#ffffff", .7)) for k in range(3)]
    camera((0, 0, .4), 15.6, 0, 7, 60); render(n)


if __name__ == "__main__": main({f"ep08_{i}": f for i, f in enumerate((c1, c2, c3, c4, c5, c6), 1)})
