from props import *


def c1(n):   # 저마다 다른 부탁
    stage("#fde7bd", z=-1.55, back=8); toy_light(.95)
    car((-3.6, 1.0, -1.45), 8, 1.0); essbox((3.6, 1.6, -1.5), -10, .92, eyes="dot", mouth="open"); drone((.2, 1.2, 1.55), 0, .82)
    poni((.1, -1.0, -.42), yaw=0, s=.78, arms="chin", eyes="wide", mouth="wavy", brows="sad"); [pipe([(x, -.9, z), (x + .12, -.9, z + .22), (x - .04, -.9, z + .4), (x + .1, -.9, z + .6)], .035, M("#ff8a3c", .5)) for x, z in ((-1.15, .3), (1.25, .3))]
    camera((.1, 0, .45), 16.4, 0, 8, 60); render(n)


def c2(n):   # 전기차 — 멀리
    stage("#cfe9fb", z=-1.5, back=9); toy_light(.95)
    ball((-5, 6, -3.6), 1, M("#a9dfa0", .9), (5, 3, 3.4)); ball((4.5, 7, -4), 1, M("#93d394", .9), (6, 3, 4.2)); box((0, .6, -1.44), (14, 2.7, .1), M("#8d98a5", .8), r=.03); [box((-5.5 + i * 1.7, -.4, -1.38), (.85, .1, .02), M("#ffffff", .6), r=0) for i in range(8)]
    car((-.4, .7, -1.4), 0, 1.6); flat((-.55, .75, .98), (0, 0, 0), .32, n=2, roof=False); rod((4.0, 1.6, -1.45), (4.0, 1.6, .9), .07, M("#9aa7b5", .4)); box((4.0, 1.5, .9), (1.7, .1, .8), M("#2f9d6e", .4), r=.06); extrude([(-.5, -.1), (.15, -.1), (.15, -.3), (.55, .02), (.15, .34), (.15, .14), (-.5, .14)], .06, M("#ffffff", .5), (4.0, 1.42, .88), bevel=.01)
    lio((-4.0, -1.6, -.95), yaw=20, s=.5, arms="wave", mouth="open"); [cloud((x, 7, z), s) for x, z, s in ((-3.0, 4.0, .9), (3.2, 4.4, 1.0))]; camera((0, 0, .35), 16.4, 0, 7, 60); render(n)


def c3(n):   # ESS — 가만히 오래
    stage("#d9f0d2", z=-1.55, back=9); toy_light(.95)
    essbox((.9, .8, -1.5), -4, 1.18, eyes="happy", mouth="smile", arms="down"); solar((-3.2, 1.6, -1.55), 14, 1.05); turbine((-5.0, 4.0, -1.5), 1.15); turbine((4.9, 4.4, -1.5), 1.0, 50); lio((-1.75, -1.4, -.95), yaw=20, s=.5, arms="wave", mouth="open"); poni((4.1, -1.2, -.78), yaw=-22, s=.5, arms="up", mouth="open")
    camera((.1, 0, .55), 17, 0, 8, 60); render(n)


def c4(n):   # 드론 — 가볍고 힘세게
    stage("#dcd8fb", z=-1.9, back=9); toy_light(.95)
    drone((.3, .4, .95), 0, 1.5, mouth="open", brows="up", cargo=True); [cloud((x, 5, z), s) for x, z, s in ((-3.6, 2.6, .9), (4.0, 3.2, 1.0), (-1.8, 4.2, .7))]
    lio((-3.2, -.9, -1.3), yaw=22, s=.54, arms="up", mouth="open", eyes="happy"); poni((3.7, -.9, -1.12), yaw=-22, s=.52, arms="up", mouth="open"); [pipe([(x, .4, -1.0), (x + .06, .4, -.6), (x - .04, .4, -.2)], .04, M("#ffffff", .7)) for x in (-1.0, 1.65)]
    camera((.1, 0, .3), 16.6, 0, 7, 60); render(n)


def c5(n):   # 네 가지 줄다리기
    stage("#ffdcd2", z=-1.55, back=8); toy_light(.95)
    r = M("#c8935a", .7); ball((0, 0, -.55), .3, M("#ff5d5d", .4, coat=.4)); E = [(-3.3, .9), (3.3, .9), (-2.5, -1.6), (2.5, -1.6)]
    for x, y in E: pipe([(0, 0, -.55), (x * .5, y * .5, -.62), (x * .82, y * .82, -.55)], .06, r)
    sili((-3.75, 1.1, -.55), yaw=30, s=.72, arms=((.2, -1.15, .1), (1.2, -.6, .1)), mouth="open", brows="angry"); jjirit((3.75, 1.1, -.72), yaw=-30, s=.62, arms=((-1.2, -.6, .1), (-.2, -1.15, .1)), mouth="open", brows="angry")
    shelfy((-3.1, -1.9, -.72), yaw=34, s=.62, arms="front", eyes="x", mouth="wavy"); building((3.1, -1.9, -.72), yaw=-34, s=.62, arms="front", brows="angry", mouth="flat")
    poni((0, 2.2, -.3), yaw=0, s=.72, arms="up", eyes="wide", mouth="o"); camera((0, 0, -.05), 16.2, 0, 17, 60); render(n)


if __name__ == "__main__": main({f"ep09_{i}": f for i, f in enumerate((c1, c2, c3, c4, c5), 1)})
