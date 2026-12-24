from props import *
from plant import iso, base, dish, heap, rocks
from fig08 import pcell, module
GOLD, RED = "#ffc928", "#ef5a4c"


def coin(p, r=.42, h=.13, rot=(0, 0, 0)):
    """동전 하나 — 가운데에 번개 무늬(배터리 상금이라는 뜻). 실제 화폐 모양은 쓰지 않는다."""
    with group(p, rot):
        cyl((0, 0, 0), r, h, M(GOLD, .28, coat=.5, metal=.35), bevel=.035, seg=48); cyl((0, 0, h * .32), r * .78, h * .5, M("#ffdb63", .35, metal=.25), bevel=.02, seg=48)
        k = r * .62; extrude([(-.1 * k, .62 * k), (.36 * k, .62 * k), (.1 * k, .14 * k), (.44 * k, .14 * k), (-.24 * k, -.72 * k), (.0, -.1 * k), (-.38 * k, -.1 * k)], .05, M("#e29a12", .4), (0, 0, h * .62), rot=(-90, 0, 0), bevel=.008)


def coins(p, n, r=.42, seed=1):
    R = random.Random(seed); x, y, z = p; [coin((x + R.uniform(-.05, .05), y + R.uniform(-.05, .05), z + .07 + i * .135), r, rot=(0, 0, R.uniform(-40, 40))) for i in range(n)]


def cap(p, s=1, col="#2f4a8a"):
    """세관원 모자"""
    with group(p, (0, 0, 0), s):
        m = M(col, .45, coat=.3); cyl((0, 0, .12), .5, .24, m, bevel=.05); cyl((0, 0, .34), .5, .26, m, r2=.72, bevel=.06); cyl((0, 0, .5), .72, .1, m, bevel=.05)
        box((0, -.48, .06), (.74, .5, .06), M("#1c2438", .25, coat=.8), r=.03, rot=(12, 0, 0)); cyl((0, -.56, .34), .13, .06, M(GOLD, .3, metal=.5), rot=(74, 0, 0), bevel=.015)


def crate(p, s=1, yaw=0, col="#c8935a"):
    with group(p, (0, 0, yaw), s):
        w, d = M(col, .65), M("#a8744a", .65); box((0, 0, 0), (1.5, 1.2, 1.1), w, r=.04)
        for z in (-.42, 0, .42): box((0, -.61, z), (1.46, .05, .3), d if z else w, r=.02)
        for x in (-.66, .66): box((x, -.64, 0), (.16, .05, 1.08), d, r=.02)


def factory(p, s=1, yaw=0, wall="#fdf6ea", roof="#4a78e8"):
    """톱니 지붕 공장"""
    with group(p, (0, 0, yaw), s):
        w = M(wall, .6); box((0, 0, 1.1), (4.6, 2.4, 2.2), w, r=.06)
        for i in range(3): extrude([(-.76, 0), (.76, 0), (.76, .86)], 2.5, M(roof, .4, coat=.4), (-1.53 + i * 1.53, 0, 2.2), bevel=.03)
        for i in range(3): box((-1.53 + i * 1.53, -1.23, 1.62), (.95, .06, .5), M("#9fd4ef", .12, coat=1), r=.03)
        cyl((1.85, .5, 3.2), .26, 1.7, M("#e9edf2", .4), r2=.21, bevel=.04); cyl((1.85, .5, 3.86), .25, .22, M(RED, .4), bevel=.03); box((1.1, -1.24, .55), (1.5, .08, 1.1), M("#46536a", .5), r=.04)
        for q, r in (((1.95, .5, 4.45), .3), ((2.3, .5, 4.85), .4)): ball(q, r, M("#ffffff", .9))


def c1(n):   # 국경 문턱
    stage("#d6ebf7", z=-1.55, back=9); toy_light(.95)
    box((0, .5, -1.49), (15, 2.6, .1), M("#8d98a5", .8), r=.03); [box((-6 + i * 1.7, -.45, -1.43), (.85, .1, .02), M("#ffffff", .6), r=0) for i in range(8)]
    box((3.9, 1.5, -.35), (1.9, 1.5, 2.3), M("#fdf6ea", .6), r=.08); box((3.9, 1.5, .9), (2.3, 1.9, .22), M(RED, .45, coat=.4), r=.08); box((3.75, .73, .05), (1.1, .06, .85), M("#9fd4ef", .12, coat=1), r=.04)
    cyl((2.0, .1, -.85), .17, 1.3, M("#5b6573", .5), bevel=.03); [box((1.72 - (i + .5) * .52, .0, -.28), (.53, .17, .2), M(("#ffffff", RED)[i % 2], .4, coat=.4), r=.02) for i in range(8)]; ball((2.0, 0, -.12), .15, M(RED, .3, emit=1.2))
    with group((-3.6, .5, 0)):
        box((0, 0, -1.05), (2.2, 1.35, .14), M("#5b7cfa", .4, coat=.4), r=.04); [cyl((x, y, -1.27), .2, .14, M("#2c3140", .6), rot=(90, 0, 0), bevel=.03) for x in (-.7, .7) for y in (-.66, .66)]; rod((-1.1, 0, -1.0), (-1.62, 0, .15), .06, M("#8d98a5", .4)); rod((-1.62, -.45, .15), (-1.62, .45, .15), .06, M("#8d98a5", .4), caps=True)
    cellie((-3.3, .45, -.12), yaw=6, s=.72, arms="down", eyes="wide", mouth="o"); poni((-1.55, -1.15, -.6), yaw=20, s=.62, arms="up", mouth="open", brows="sad"); gate((3.0, -1.3, -.42), yaw=-14, s=.78, arms=((-1.75, -.4, .35), (1.18, -.15, -.62)), brows="angry", mouth="open"); cap((3.0, -1.26, .68), .92)
    [cloud((x, 7, z), s) for x, z, s in ((-3.8, 3.4, .9), (.2, 4.1, .8))]; camera((-.2, 0, .22), 16.4, 0, 8, 60); render(n)


def c2(n):   # 공장을 지으면 상금
    stage("#fde9b8", z=-1.55, back=9); toy_light(.95)
    factory((-1.9, 2.4, -1.55), 1.12); box((1.95, .5, -1.18), (5.6, 1.15, .24), M("#5b6573", .5), r=.06); [cyl((-.6 + i * .56, -.1, -1.2), .13, .1, M("#c9d2dc", .3, metal=.5), rot=(90, 0, 0), bevel=.02) for i in range(10)]
    for i, (x, k) in enumerate(((.35, 3), (1.95, 5), (3.55, 7))): cellie((x, .55, -.4), yaw=(-4, 0, 4)[i], s=.56, arms=("up", "wave", "up")[i], eyes="happy", mouth="open", legs=False); coins((x + .02, -.9, -1.55), k, .36, i)
    lio((-3.2, -1.25, -.96), yaw=18, s=.56, arms="up", eyes="happy", mouth="open"); poni((4.95, -1.5, -.72), yaw=-24, s=.52, arms="up", eyes="wide", mouth="open"); [coin(q, .3, rot=r) for q, r in (((-.35, -.6, 1.1), (62, 0, 20)), ((1.35, -.8, 1.75), (70, 14, -20)), ((3.0, -.6, 1.35), (66, -12, 12)), ((4.45, -.5, 2.0), (72, 0, -14)))]; [spark((x, -.4, z), .14) for x, z in ((.45, 1.9), (2.3, 2.35), (3.9, 2.6))]
    camera((.8, 0, .42), 17.8, 0, 9, 60); render(n)


def c3(n):   # 재료 저울
    stage("#d9efdc", z=-1.55, back=8); toy_light(.95); m = M("#8d98a5", .3, metal=.6)
    cyl((.8, .8, -1.45), .95, .2, m, bevel=.05); cyl((.8, .8, -.2), .13, 2.5, m, bevel=.03); ball((.8, .8, 1.12), .2, M(GOLD, .3, metal=.5)); a, b = (-1.3, .8, .72), (2.9, .8, 1.4); rod(a, b, .1, m, caps=True)
    for (x, y, z), cs, k, sd in ((a, ("#43c08a", "#4a78e8", "#5fd0a0"), 12, 3), (b, ("#ef5a4c", "#ff8a65"), 4, 5)):
        [rod((x, y, z), (x + math.cos(t) * .82, y + math.sin(t) * .6, z - 1.18), .022, M("#5b6573", .5)) for t in (.4, 2.6, 4.7)]; cyl((x, y, z - 1.25), .95, .13, M("#e9edf2", .3, metal=.4), r2=1.05, bevel=.04); R = random.Random(sd)
        for i in range(k): u = i / k * 6.28 * 2.2; rr = .22 + .42 * (i % 3) / 2; ball((x + math.cos(u) * rr, y + math.sin(u) * rr * .7, z - 1.0 + .3 * (i // 5)), .2, M(cs[i % len(cs)], .3, coat=.6), seg=24)
    gate((-3.45, -.9, -.4), yaw=20, s=.78, arms=((-1.18, -.15, -.62), (1.5, -.55, .25)), brows="angry", mouth="flat", look=(8, 0)); cap((-3.45, -.86, .7), .93); hx, hz = -2.12, -.12
    pipe([(hx + math.cos(t) * .4, -1.45, hz + math.sin(t) * .4) for t in (2 * math.pi * i / 28 for i in range(28))], .06, M("#262b33", .4), cyclic=True); cyl((hx, -1.45, hz), .38, .03, M("#cfeaf7", .05, coat=1, alpha=.35), rot=(90, 0, 0)); rod((hx - .28, -1.45, hz - .3), (hx - .55, -1.4, hz - .72), .07, M("#262b33", .4), caps=True)
    lio((3.95, -1.4, -.94), yaw=-22, s=.58, arms="front", eyes="wide", mouth="wavy", brows="sad"); camera((.2, 0, .12), 16.4, 0, 8, 60); render(n)


def c4(n):   # 내는 돈, 받는 돈
    stage("#e9e0fa", z=-1.55, back=8); toy_light(.95)
    box((.3, 1.9, .75), (6.6, .18, 3.9), M("#ffffff", .5), r=.06); box((.3, 1.98, .75), (6.95, .16, 4.25), M("#c8935a", .6), r=.08); box((.3, 1.78, .75), (.05, .03, 3.3), M("#c5ccd5", .7), r=0)
    with group((-1.45, 1.68, 1.15)): [box((-1.05 + (i + .5) * .42, 0, .12), (.43, .12, .22), M(("#dfe5ec", RED)[i % 2], .4, coat=.4), r=.02) for i in range(5)]; cyl((1.22, 0, -.35), .11, 1.2, M("#5b6573", .5), bevel=.02); ball((1.22, 0, .36), .12, M(RED, .3, emit=.8))
    for i, (x, k) in enumerate(((1.25, 2), (2.05, 4), (2.85, 6))): [cyl((x, 1.62, .35 + j * .17), .3, .15, M(GOLD, .3, coat=.5, metal=.3), bevel=.03) for j in range(k)]
    for sx, c, w in ((-1.45, RED, 2.2), (2.05, "#2fa873", 2.4)): [box((sx - w / 2 + ww / 2, 1.76, -.35 - i * .32), (ww, .03, .1), M("#c3cad2" if i else c, .7), r=.01) for i, ww in enumerate((w, w * .8, w * .62))]
    poni((-2.6, -1.1, -.55), yaw=16, s=.68, arms=((-1.18, -.15, -.62), (1.3, -.3, .75)), eyes="happy", mouth="open"); rod((-1.62, -1.35, -.02), (-1.2, -1.3, .55), .05, M(GOLD, .5), caps=True); lio((2.95, -1.25, -.86), yaw=-18, s=.64, arms="up", eyes="happy", mouth="open"); gate((5.0, -.5, -.66), yaw=-22, s=.58, arms="up", brows=None, mouth="smile", eyes="happy"); cap((5.0, -.46, .16), .7)
    camera((.95, 0, .42), 17.0, 0, 8, 60); render(n)


# ── 그림: AMPC 는 단계마다 따로 붙는다 ─────────────────────────────
def mineral(n): paper(); base(); rocks((-.75, .35, 0), 15, .3, ["#8d9aa8", "#a7b3bf", "#77838f", "#c2a27c"], 1.0, 4, .9); cyl((1.05, -.75, .1), 1.0, .2, M("#8ea2b6", .3, coat=.6), r2=1.16, bevel=.04); heap((1.05, -.75, .14), .96, .8, "#f7f9fb", .04, 420, 2); iso(n, z=.55)


def active(n): paper(); base(); dish((-1.16, .5, 0), .95); heap((-1.16, .5, .14), .93, .78, "#4b5468", .045, 460, 3); dish((1.16, -.6, 0), .95); heap((1.16, -.6, .14), .93, .78, "#22252a", .045, 460, 5); iso(n, z=.55)


def cells3(n): paper(); base(2.6); [pcell((-1.15 + i * 1.15, .1, .88), (.72, 2.5, 1.55)) for i in range(3)]; iso(n, z=.8, o=6.2)


def mod1(n): paper(); base(2.7); module((0, 0, .78), 10, (.32, 2.1, 1.25)); iso(n, z=.75, o=6.4)


if __name__ == "__main__": main({**{f"ep18_{i}": f for i, f in enumerate((c1, c2, c3, c4), 1)}, "p_t_min": mineral, "p_t_act": active, "p_t_cell": cells3, "p_t_mod": mod1})
