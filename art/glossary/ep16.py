from props import *
from ep15 import solid
import plant


def paperx(p, yaw=0, s=1, tilt=0):
    with group(p, (tilt, 0, yaw), s):
        w = M("#fdfdfb", .8); [box((sx * .78, 0, 0), (1.52, .05, 1.9), w, r=.02, rot=(0, 0, sx * 10)) for sx in (-1, 1)]; g = M("#c3cad2", .8)
        for sx in (-1, 1): box((sx * .78, -.06, .62), (1.2, .03, .2), M("#5b6573", .7), r=.01, rot=(0, 0, sx * 10)); [box((sx * .78, -.06, .28 - i * .18), (1.2, .03, .06), g, r=.005, rot=(0, 0, sx * 10)) for i in range(6)]


def c1(n):   # 신문 읽는 폰이
    stage("#e4ecf6", z=-1.55, back=8); toy_light(.95); box((.1, .6, -1.15), (5.4, 1.3, .3), M("#c8935a", .6), r=.08); [box((x, .6, -1.4), (.3, 1.0, .4), M("#a8744a", .6), r=.04) for x in (-2.2, 2.4)]; box((.1, 1.25, -.2), (5.4, .2, 1.3), M("#c8935a", .6), r=.08)
    poni((-.95, .3, .12), yaw=6, s=.82, arms=None, eyes="wide", mouth="o"); paperx((-.9, -.62, -.78), 4, .8, 14); lio((1.55, .2, -.32), yaw=-16, s=.72, arms="up", mouth="open", legs=False); [spark((x, 0, z), .17) for x, z in ((.4, 1.55), (-2.4, 1.35))]
    camera((.05, 0, .1), 14.8, 0, 8, 60); render(n)


def c2(n):   # 값싼 배터리 시대
    stage("#fbe6c8", z=-1.55, back=8); toy_light(.95); from ep03 import tunnel
    box((0, .9, -1.44), (9.6, 2.3, .16), M("#ffffff", .5), r=.04)
    for i, (x, h, c) in enumerate(((-2.7, .9, "#b9c2cd"), (-.6, 1.55, "#d9a35a"), (1.5, 2.35, "#c98a3a"))): box((x, 1.0, -1.36 + h / 2), (1.5, 1.3, h), M(c, .45, coat=.3), r=.06)
    tunnel((1.5, .95, 1.02), 0, .42, n=2, riders=[(0, 0, 0), (1, 1, 0)]); sodi((3.65, .5, -.78), yaw=-18, s=.6, arms="up", mouth="open"); lio((-1.5, -1.3, -.98), yaw=10, s=.48, arms="up", mouth="open"); poni((-4.1, -1.0, -.74), yaw=22, s=.5, arms="chin", mouth="o"); arrow((-3.3, .1, .2), (.55, .1, 2.0), .07, M("#d8453b", .5), hl=.4, head=2.6); camera((0, 0, .3), 16.4, 0, 9, 60); render(n)


def c3(n):   # ESS와 AI 데이터센터
    stage("#d9dff5", z=-1.55, back=9); toy_light(.95)
    for i in range(3):
        x = -3.7 + i * 1.25; box((x, 1.3, .2), (1.05, 1.2, 3.3), M("#2c3545", .35, coat=.5), r=.06); [box((x, .68, -1.1 + k * .42), (.86, .04, .28), M("#3d4a60", .4), r=.02) for k in range(7)]; [ball((x - .3 + (k * 7 % 5) * .13, .64, -1.1 + k * .42), .04, M(("#4df0a8", "#59c8ff", "#ffd24d")[k % 3], .3, emit=3), seg=10) for k in range(7)]
    essbox((2.0, .9, -1.5), -6, .98, eyes="happy", mouth="open", arms="up"); pipe([(-.55, .6, -1.35), (-.1, .3, -1.45), (.2, .5, -1.4)], .08, M("#ffc928", .4)); poni((-2.4, -1.4, -.74), yaw=12, s=.5, arms="up", mouth="open"); lio((4.4, -1.2, -.98), yaw=-26, s=.46, arms="up", mouth="open"); camera((.1, 0, .3), 16.8, 0, 9, 60); render(n)


def c4(n):   # AI 로 소재 찾기
    stage("#e8dcf7", z=-1.55, back=8); toy_light(.95); m = M("#f4f7fa", .3, coat=.6)
    box((-1.6, .4, .05), (1.7, 1.2, 1.7), m, r=.3, seg=7); box((-1.6, -.22, .15), (1.3, .1, .95), M("#22303f", .15, coat=1), r=.16); [ball((-1.6 + sx * .28, -.3, .22), .1, M("#6ff0ff", .3, emit=3), (1, .5, 1.25), seg=20) for sx in (-1, 1)]; pipe([(-1.6 + t_ * .2, -.3, -.08 - .07 * (1 - t_ * t_)) for t_ in (-1, -.5, 0, .5, 1)], .025, M("#6ff0ff", .3, emit=3)); rod((-1.6, .4, .9), (-1.6, .4, 1.25), .05, M("#8d98a5", .3)); ball((-1.6, .4, 1.32), .13, M("#ff5d7a", .3, emit=.8)); limb((-2.42, .2, -.1), (-2.75, -.3, -.6), M("#8d98a5", .3), .08, (0, 0, -.1)); limb((-.78, .2, .0), (.1, -.35, .35), M("#8d98a5", .3), .08, (0, 0, .2)); [cyl((-1.6 + sx * .42, .3, -1.18), .16, .75, M("#8d98a5", .3), bevel=.03) for sx in (-1, 1)]
    R = random.Random(5); cs = ["#ff8a65", "#4a78e8", "#ffc928", "#43c08a", "#b07be0", "#8d99a6"]; [ball((1.1 + (i % 5) * .72, .4 + (i // 5) * .1, -1.2 + (i // 5) * .72), .28, M(cs[(i * 5 + i // 5) % 6], .3, coat=.6), seg=28) for i in range(20)]
    pipe([(1.82 + math.cos(a) * .48, .0, -.48 + math.sin(a) * .48) for a in (2 * math.pi * i / 24 for i in range(24))], .07, M("#262b33", .4), cyclic=True); rod((1.48, -.05, -.82), (.98, -.1, -1.3), .08, M("#262b33", .4), caps=True); [spark((1.82 + dx, -.2, -.48 + dz), .15) for dx, dz in ((.62, .55), (-.1, .72))]
    lio((-3.9, -1.0, -.96), yaw=24, s=.5, arms="up", mouth="open"); camera((.2, 0, .1), 15.8, 0, 8, 60); render(n)


def c5(n):   # 100% — 작별
    stage("#ffe2b8", z=-1.5, back=9); toy_light(.95); ball((-4.6, 3.5, -3.7), 1, M("#a9dfa0", .9), (5, 3, 3.3)); ball((5, 4, -4), 1, M("#93d394", .9), (5.5, 3, 3.8))
    poni((-.35, .1, .12), yaw=8, s=1.02, arms="up", eyes="happy", mouth="open", bat=1.0); lio((2.15, -.2, -.4), yaw=-18, s=.86, arms="up", eyes="happy", mouth="open"); jjirit((-2.5, -.3, -.75), yaw=18, s=.56, arms="up", eyes="happy", mouth="open"); drop((-4.0, .8, -.7), yaw=20, s=.62, arms="up", mouth="open", eyes="happy"); shelfy((4.0, 1.2, -.5), yaw=-20, s=.7, arms="up", mouth="open", eyes="happy", guests=9)
    R = random.Random(9); [box((R.uniform(-5, 5), R.uniform(-1, 2.5), R.uniform(1.6, 3.9)), (.16, .03, .1), M(R.choice(["#ff6b6b", "#ffc928", "#4a78e8", "#43c08a", "#c08aff"]), .5), r=.01, rot=[R.uniform(0, 180) for _ in range(3)]) for _ in range(40)]; camera((.05, 0, .3), 15.6, 0, 8, 60); render(n)


def w1(n):   # 부록: 경제 말
    stage("#d8eee6", z=-1.55, back=8); toy_light(.95)
    for i, (h, c) in enumerate(((.7, "#43c08a"), (1.15, "#43c08a"), (.85, "#ef6a5f"), (1.6, "#43c08a"), (2.2, "#43c08a"))): box((.6 + i * .78, 1.3, -1.52 + h / 2), (.52, .52, h), M(c, .4, coat=.4), r=.06)
    pipe([(.4, 1.0, -.4), (1.3, 1.0, .1), (2.1, 1.0, -.2), (2.9, 1.0, .6), (3.9, 1.0, 1.35)], .06, M("#262b33", .4)); poni((-1.7, .2, -.02), yaw=12, s=.92, arms=None, eyes="wide", mouth="wavy", brows="sad"); paperx((-1.62, -.8, -.98), 8, .82, 14); lio((4.0, -.9, -.95), yaw=-26, s=.52, arms="wave", mouth="open"); [spark((x, .2, z), .16, "#ff8a5c") for x, z in ((-3.1, 1.2), (-.4, 1.5))]
    camera((.35, 0, .15), 15.8, 0, 8, 60); render(n)


def hero(n):   # 첫 화면
    stage("#c9ecfb", z=-2.2, back=12); toy_light(.95); road = village(anode=[(0, 1), (1, 0), (1, 2), (2, 1), (2, 3), (3, 0)], cathode=[(0, 1), (1, 2), (2, 0), (3, 3)]); bulb((0, .9, 4.98), .9, on=True)
    poni((-1.35, -2.9, -.72), yaw=10, s=.78, arms="up", eyes="happy", mouth="open", bat=.9); lio((.75, -3.0, -.98), yaw=-4, s=.74, arms="wave", mouth="open"); jjirit((2.3, -3.1, -1.28), yaw=-14, s=.48, arms="up", mouth="open"); drop((-4.2, -2.6, -1.2), yaw=18, s=.62, arms="wave", mouth="open"); gate((-6.1, -1.6, -1.0), yaw=22, s=.66, brows=None, mouth="smile"); sodi((4.2, -2.8, -1.1), yaw=-18, s=.66, arms="up", mouth="open"); bms((6.1, -2.3, -1.2), yaw=-24, s=.64, arms="wave", mouth="open")
    lio((-.95, -.75, .36), yaw=62, tilt=24, s=.46, arms=((-1.3, -.7, .75), (1.3, -.7, .75)), mouth="open", legs=False); jjirit((2.45, .75, 4.86), yaw=52, s=.4, arms=((-1.2, -.7, .1), (1.3, .5, .2)), legs=(-.6, .9), mouth="smile", tilt=8)
    for p, s in (((-7.6, 6, 6.2), 1.0), ((7.2, 6, 6.4), 1.1)): cloud(p, s)
    tree((-7.9, 2.6, -.3), 1.0); tree((8.0, 1.5, -1.5), 1.0, "#6cc596"); camera((0, 0, 1.42), 27.5, 0, 13, 50); render(n, 1700, 900, 56)


def who(f):
    def g(n): paper(z=None, k=1.0); f(); camera((0, 0, .08), 14, 0, 5, 90, ortho=3.7); render(n, 420, 420)
    return g


W_ = {"who_poni": lambda: poni((0, 0, .15), yaw=10, s=.92, arms="wave", mouth="open"), "who_lio": lambda: lio((0, 0, -.1), yaw=8, s=.98, arms="wave", mouth="open"), "who_jj": lambda: jjirit((0, 0, -.2), yaw=-8, s=.95, arms="up", mouth="open"), "who_building": lambda: building((0, 0, 0), yaw=12, s=.9, arms="hips"), "who_shelfy": lambda: shelfy((0, 0, 0), yaw=12, s=.98, eyes="happy", arms="down", guests=6),
      "who_drop": lambda: drop((0, 0, -.2), yaw=10, s=1.02, arms="wave", mouth="open"), "who_gate": lambda: gate((0, 0, .1), yaw=12, s=.96), "who_sodi": lambda: sodi((0, 0, -.15), yaw=-8, s=1.0, arms="hips", mouth="open"), "who_bms": lambda: bms((0, 0, .1), yaw=10, s=.98, arms="wave", mouth="open")}
if __name__ == "__main__": main({**{f"ep16_{i}": f for i, f in enumerate((c1, c2, c3, c4, c5), 1)}, "ep17_1": w1, "hero": hero, **{k: who(f) for k, f in W_.items()}})
