from ep05 import salt, pot, chefhat, flame
from ep03 import metal
from sets import *
import plant


def c1(n):   # 광산
    stage("#e9dcc6", z=-1.5, back=8); toy_light(.95)
    with group((1.9, 1.0, -1.5)): plant.rocks((0, 0, 0), 46, .62, ["#8c7a66", "#7d8f74", "#6f6459", "#93a68a", "#5f8f86"], 2.1, 3, 2.1)
    lio((-1.9, -.5, -.1), yaw=18, s=1.0, arms=((-1.18, -.15, -.62), (1.38, -.45, .5)), mouth="open", brows="up", plus=False); ball((-1.88, -.46, .5), 1.02, M("#ffc928", .3, coat=.7), (1.04, 1.04, .68)); cyl((-1.88, -.52, .56), 1.2, .1, M("#ffc928", .3, coat=.7), bevel=.04); ball((-1.62, -1.42, .94), .17, M("#fffbe0", .2, emit=2.0))
    with group((-.38, -1.0, .35), (0, 24, 0)): rod((0, 0, -.75), (0, 0, .95), .075, M("#a8744a", .6), caps=True); pipe([(-.62, 0, .74), (0, 0, 1.0), (.62, 0, .74)], [.04, .12, .04], M("#7c8794", .3, metal=.7))
    poni((4.35, -1.7, -.74), yaw=-22, s=.46, arms="up", eyes="wide", mouth="o"); camera((.7, 0, .3), 16.4, 0, 8, 60); render(n)


def c2(n):   # 공침 — 셋이 함께 풍덩
    stage("#cdeef0", z=-1.55, back=8); toy_light(.95)
    m = M("#ffffff", .3, coat=.6); cyl((.1, .6, -.85), 3.1, 1.4, m, bevel=.25, seg=96); cyl((.1, .6, -.17), 2.8, .08, M("#7fd0c0", .06, coat=1), bevel=0, seg=96); pipe([(.1 + math.cos(a) * 2.95, .6 + math.sin(a) * 2.95, -.14) for a in (2 * math.pi * i / 28 for i in range(28))], .17, m, cyclic=True)
    metal((-1.45, -.35, .25), C["ni"], .72, "band", arms="up", eyes="happy", mouth="open"); metal((.35, -.75, .25), C["co"], .72, "crown", arms="up", mouth="open"); metal((2.05, -.2, .25), C["mn"], .72, "helmet", arms="up", eyes="happy", mouth="open")
    for x, y in ((-1.45, -.9), (.35, -1.3), (2.05, -.75)): splash((x, y, -.1), .9, seed=int(x * 7 + 20))
    drop((-3.9, -.9, -.72), yaw=26, s=.7, arms="wave", mouth="open"); camera((-.35, 0, .2), 16.6, 0, 14, 60); render(n)


def c3(n):   # 전구체 반죽에 리튬 솔솔
    stage("#ffe6c9", z=-1.5, back=7); toy_light(.95)
    box((.2, .3, -1.38), (6.6, 3.0, .24), M("#e2b888", .6), r=.08); R = random.Random(3)
    for x, y, r in ((-1.1, .5, .62), (.3, .1, .7), (1.7, .6, .6), (-.35, -.75, .46), (1.2, -.8, .5)): ball((x, y, -1.26 + r), r, bumpy_("#8b8a52"), seg=48)
    lio((-3.0, .2, -.3), yaw=26, s=.86, arms=((-1.18, -.15, -.62), (1.42, -.5, .62)), eyes="happy", mouth="open", plus=False); chefhat((-2.98, .2, .52), .8)
    for i in range(38): ball((R.uniform(-1.75, 1.9), R.uniform(-.9, .6), R.uniform(-.25, 1.5)), R.uniform(.05, .09), M("#7be3b4", .3, emit=.2), seg=12)
    poni((3.95, -.6, -.62), yaw=-22, s=.52, arms="chin", mouth="smile"); camera((.3, 0, .1), 14.6, 0, 10, 60); render(n)


def bumpy_(c): from parts import bumpy; return bumpy(c, .6, 6, .55, "voronoi")


def c4(n):   # 오븐
    stage("#ffd3b8", z=-1.6, back=7); toy_light(.95)
    m = M("#ff7f6b", .32, coat=.6); box((.7, .8, .1), (4.2, 2.4, 3.3), m, r=.28); box((.7, -.42, .0), (3.3, .1, 2.1), M("#3a2320", .5), r=.18); box((.7, -.43, -.95), (3.0, .16, .1), M("#ffb347", .5, emit=2.6), r=.04); box((.7, -.43, .92), (3.0, .16, .1), M("#ffb347", .5, emit=2.6), r=.04)
    for i in range(4): ball((-.35 + i * .7, -.55, -.42 + (i % 2) * .5), .33, M("#4c5a78", .45, emit=.05), seg=36)
    box((.7, -.5, -.72), (3.1, .1, .07), M("#d9dee5", .3, metal=.7), r=.02); [cyl((-.5 + i * .6, -.44, 1.42), .15, .12, M("#ffffff", .3), rot=(90, 0, 0), bevel=.03) for i in range(5)]
    lio((-2.95, -.6, -.72), yaw=24, s=.7, arms="up", mouth="open", plus=False); chefhat((-2.93, -.6, -.06), .66); camera((-.15, 0, .15), 14.8, 0, 8, 60); render(n)


def c5(n):   # 3,000도 사우나
    stage("#ffc4a3", z=-1.6, back=7); toy_light(.95, warm="#ffd9ae")
    box((.3, 1.3, .3), (6.4, .5, 3.7), M("#c98d58", .7), r=.06); [box((-2.6 + i * .97, 1.02, .3), (.06, .04, 3.5), M("#a8713f", .8), r=0) for i in range(7)]; box((.3, .6, -1.25), (6.0, 1.4, .3), M("#e0ab75", .7), r=.06)
    shelfy((-.2, .3, .34), yaw=4, s=1.08, eyes="happy", mouth="open", arms="down"); box((-.2, -.1, 1.7), (1.2, .5, .14), M("#ffffff", .8), r=.05, rot=(0, 5, 4))
    with group((2.75, -.4, -1.45)): plant.rocks((0, 0, .25), 12, .3, ["#ff8a4a", "#e2572c", "#ffab4d"], .62, 4, .5); box((0, 0, .12), (1.5, 1.2, .3), M("#4a5260", .4), r=.06); plant.glow((0, 0, .3), (1.1, .8, .1), "#ffb347", 3.0)
    for x, z, r in ((2.4, .5, .22), (2.9, 1.0, .3), (2.5, 1.6, .24), (-2.4, .9, .24), (-2.7, 1.6, .3)): ball((x, -.2, z), r, M("#ffffff", .9, alpha=.7), seg=24)
    poni((-3.6, -1.3, -.66), yaw=24, s=.5, arms="front", eyes="dot", brows="sad", mouth="wavy"); camera((-.25, 0, .15), 15.6, 0, 8, 60); render(n)


def c6(n):   # 도시광산
    stage("#d2eed6", z=-1.55, back=8); toy_light(.95)
    with group((1.9, .8, -1.5)): plant.heap((0, 0, 0), 1.95, 1.5, "#1d2024", .07, 620, spec=.2)
    for x, y, c, s in ((-.7, -.2, "#5b7cfa", .5), (-.35, -1.0, "#ff8a65", .44), (.3, .9, "#43c08a", .5)): cyl((x, y, -1.55 + s * .95), s * .5, s * 1.8, M(c, .3, coat=.6), rot=(0, 14 if x < 0 else -10, 0), bevel=.05); cyl((x + (.18 if x < 0 else -.12) * s * 1.3, y, -1.55 + s * 1.9), s * .2, s * .2, M("#c9d2de", .3, metal=.7), rot=(0, 14 if x < 0 else -10, 0), bevel=.02)
    pts = [(1.9 + math.cos(a) * 2.75, .4, .35 + math.sin(a) * 1.9) for a in (rad(200 - i * 16) for i in range(14))]; pipe(pts, .12, M("#2fa873", .4, coat=.4)); e = V(pts[-1]); arrow(V(pts[-2]), e + V((-.12, 0, -.55)), .12, M("#2fa873", .4, coat=.4), hl=.6, head=2.7)
    lio((-2.7, -.5, -.6), yaw=20, s=.72, arms="up", eyes="happy", mouth="open"); poni((4.5, -1.2, -.72), yaw=-24, s=.46, arms="up", mouth="open"); camera((.75, 0, .25), 16.6, 0, 9, 60); render(n)


if __name__ == "__main__": main({f"ep06_{i}": f for i, f in enumerate((c1, c2, c3, c4, c5, c6), 1)})
