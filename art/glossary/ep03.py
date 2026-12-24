from sets import *


def tunnel(p=(0, 0, 0), yaw=0, s=1, n=3, riders=(), col="#c98a3a", nx=2):
    """올리빈 집 — 바위에 난 좁은 외길 터널"""
    g = group(p, (0, 0, yaw), s); m, d = M(col, .55, coat=.12), M("#4a2f12", .8)
    with g:
        W, H, D, r = 3.0, 3.0, 2.2, .36; xs = [(-W / 2 + W * (i + .5) / nx) for i in range(nx)]; zs = [H * (k + .5) / n for k in range(n)]
        for k in range(n):   # 구멍 둘레를 블록으로 쌓아 터널을 낸다
            z = zs[k]
            box((0, 0, z + r + (H / n - 2 * r) / 2), (W, D, H / n - 2 * r + .02), m, r=.05); edges = [-W / 2] + [v for x in xs for v in (x - r, x + r)] + [W / 2]
            for a, b in zip(edges[::2], edges[1::2]): box(((a + b) / 2, 0, z), (b - a, D, 2 * r + .04), m, r=.05)
            for x in xs: box((x, D / 2 - .1, z), (2 * r, .1, 2 * r), d, r=0)
        box((0, 0, -.06), (W + .1, D + .1, H / n - 2 * r), m, r=.08)
        for k, i, t in riders: li_ball((xs[i], -D / 2 + .1 - t * .55, zs[k] - r + .3), .3)
        for i, (x, z, q) in enumerate(((-1.62, .5, .3), (1.6, 2.2, .26), (.2, 3.1, .3), (-1.0, 3.05, .2))): ball((x, .1, z), q, M("#b57930", .7), (1, .9, .8))
    return g


def jungle(p=(0, 0, 0), yaw=0, s=1, n=3, riders=(), col="#9a5fc9"):
    """스피넬 집 — 사방이 뚫린 정글짐"""
    g = group(p, (0, 0, yaw), s); m = M(col, .38, coat=.35)
    with g:
        h = 1.02
        for i in range(n + 1):
            for j in range(3):
                for k in range(n + 1):
                    q = V((-n * h / 2 + i * h, -h + j * h, k * h)); ball(q, .15, m, seg=20)
                    for dx in ((h, 0, 0), (0, h, 0), (0, 0, h)):
                        e = q + V(dx)
                        if e.x <= n * h / 2 + .01 and e.y <= h + .01 and e.z <= n * h + .01: rod(q, e, .075, m, seg=14)
        for x, y, z in riders: li_ball((x, y, z), .3)
    return g


def c1(n):   # 모델하우스 세 채
    stage("#cdeac4", z=-1.5, back=8); toy_light(.95)
    for x in (-3.3, .2, 3.7): cyl((x, 1.6, -1.35), 1.55, .3, M("#ffffff", .5), bevel=.08)
    flat((-3.3, 1.6, -1.1), (0, 0, 10), .62, filled=[(0, 1), (1, 0), (1, 3), (2, 2), (3, 0)], roof=False); tunnel((.2, 1.6, -1.2), 0, .66, riders=[(0, 0, 0), (1, 1, 0), (2, 0, 0)]); jungle((3.7, 1.6, -1.12), -10, .66, riders=[(0, -1.02, .5), (.9, -1.02, 1.6), (-1, -1.02, 2.4)])
    lio((-1.45, -1.9, -.62), yaw=12, s=.68, arms="wave", mouth="open"); poni((1.5, -1.9, -.4), yaw=-14, s=.64, arms="chin", mouth="o", bat=.7)
    camera((.2, 0, .25), 16.5, 0, 9, 60); render(n, 1280, 860)


def c2(n):   # 층상 아파트
    stage("#cfe0ff", z=-1.8, back=8); toy_light(.95); m, w_ = M("#4a78e8", .36, coat=.35), 7.2
    for i, z in enumerate((-1.55, .55, 2.65)):
        box((0, .6, z), (w_, 3.4, .36), m, r=.12)
        for k in range(11): ball((-w_ / 2 + .4 + k * .64, -1.12, z), .1, M(C["o"], .4, coat=.4), seg=20)
    box((0, 2.2, .55), (w_ - .3, .1, 4.2), M("#dbe7ff", .6), r=0)
    lio((-2.2, -.2, -.62), yaw=10, s=.56, arms="up", eyes="happy", mouth="open", legs=(.4, -.3)); lio((.1, .3, -.62), yaw=0, s=.56, arms="hips"); lio((2.3, -.1, -.62), yaw=-14, s=.56, arms="wave", mouth="open")
    lio((-1.2, .1, 1.18), yaw=0, s=.52, tilt=-82, arms=((-.7, -.5, .7), (1.2, .1, .3)), eyes="sleep", legs=True); lio((1.5, 0, 1.44), yaw=-10, s=.56, arms="up", mouth="open"); lio((3.0, .5, 1.44), yaw=-22, s=.5, mouth="smile")
    camera((0, 0, .55), 15.5, 0, 6, 60); render(n)


def metal(p, col, s=.5, hat=None, **kw):
    """기둥을 맡은 금속 친구들(니켈·코발트·망간)"""
    with body(p, kw.pop("yaw", 0), s, col, kw.pop("arms", "down"), True):
        face(Ball(1, 1, .97), **kw)
        if hat == "band": pipe([(math.cos(a) * 1.0, math.sin(a) * 1.0, .42) for a in (2 * math.pi * i / 20 for i in range(20))], .09, M("#ff5d5d", .5), cyclic=True)
        if hat == "crown": extrude([(-.42, 0), (-.5, .5), (-.22, .24), (0, .6), (.22, .24), (.5, .5), (.42, 0)], .16, M("#ffd04a", .3, coat=.6, metal=.2), (0, -.1, .92), bevel=.03)
        if hat == "helmet": ball((0, 0, .32), 1, M("#ffd8f0", .4, coat=.4), (1.05, 1.05, .76)); cyl((0, -.05, .36), 1.16, .1, M("#ffd8f0", .4, coat=.4), bevel=.04)


def c3(n):   # NCM811 = 니켈 8, 코발트 1, 망간 1
    stage("#ffe3b3", z=-1.6, back=7); toy_light(.95)
    P = [(-4.1 + i * 1.12, .8) for i in range(4)] + [(-3.6 + i * 1.12, -.75) for i in range(4)]
    for i, (x, y) in enumerate(P): metal((x, y, -.98), C["ni"], .47, "band", arms="up" if i % 2 else "hips", mouth="open" if i % 3 == 0 else "smile", brows="angry" if i % 3 == 0 else None)
    metal((1.55, .2, -.98), C["co"], .5, "crown", arms="hips", mouth="smile"); metal((2.95, .1, -.98), C["mn"], .5, "helmet", arms="wave", mouth="open")
    poni((4.25, -.9, -.78), yaw=-24, s=.46, arms="chin", eyes="wide", mouth="o", bat=.7)
    camera((.1, 0, .05), 18.6, 0, 10, 60); render(n, 1280, 720)


def c4(n):   # 올리빈 — 외길 터널
    stage("#f3dcbc", z=-1.6, back=8); toy_light(.95)
    tunnel((.9, 1.2, -1.45), -16, 1.24, riders=[(1, 0, .1), (2, 1, .05), (0, 1, .0), (2, 0, 0)])
    for i, x in enumerate((-3.5, -2.35, -1.2)): lio((x, -1.35 + i * .1, -.92), yaw=52, s=.5, arms="down", mouth="smile" if i else "flat", legs=(.4, -.3))
    camera((-.2, 0, .25), 15, 0, 8, 60); render(n)


def c5(n):   # 스피넬 — 정글짐
    stage("#e6d6f7", z=-1.6, back=8); toy_light(.95)
    jungle((0, .8, -1.45), 14, 1.3)
    for x, y, z, a, e in ((-1.5, -1.5, -.1, "up", "dot"), (.5, -1.55, .9, "waveL", "happy"), (1.75, -1.35, 1.95, "up", "dot"), (-.6, -.9, 2.95, "wave", "happy"), (1.7, -1.6, -.75, "up", "happy")): lio((x, y, z), yaw=-x * 6, s=.46, arms=a, eyes=e, mouth="open")
    camera((.3, 0, .65), 15.5, 0, 8, 60); render(n)


def car(p, yaw=0, s=1, col="#ff6b5e", load=None):
    with group(p, (0, 0, yaw), s):
        m, g = M(col, .25, coat=.9), M("#cfe8f5", .08, coat=1); box((0, 0, .62), (3.3, 1.5, .62), m, r=.26, seg=7); box((-.1, 0, 1.12), (1.85, 1.3, .72), m, r=.3, seg=7); box((-.1, -.02, 1.16), (1.62, 1.34, .42), g, r=.14)
        for x in (-1.0, 1.0):
            for y in (-.68, .68): cyl((x, y, .36), .36, .28, M("#2b2f36", .6), rot=(90, 0, 0), bevel=.06); cyl((x, y * 1.16, .36), .17, .12, M("#dfe5ec", .3, metal=.6), rot=(90, 0, 0), bevel=.03)
        ball((1.6, -.45, .7), .13, M("#fff3c4", .2, emit=.8), (.5, 1, 1)); e = M(INK, .2, coat=1)
        for x in (-.55, .15): ball((x, -.72, 1.2), 1, e, (.09, .05, .13)); ball((x - .03, -.76, 1.25), .032, M("#ffffff", .3, emit=.6), seg=12)
        pipe([(-.2 + t * .13, -.72, 1.0 - .06 * (1 - t * t)) for t in (-1, 0, 1)], .022, e)


def c6(n):   # 무엇을 고를까
    stage("#c9ecfb", z=-1.6, back=9); toy_light(.95)
    box((-2.55, .8, -1.5), (4.9, 3.6, .16), M("#7d8896", .8), r=.04); [box((-4.2 + i * 1.1, .1, -1.41), (.6, .1, .02), M("#ffffff", .6), r=0) for i in range(4)]
    car((-2.6, 1.2, -1.42), 0, 1.05); flat((-2.7, 1.2, .2), (0, 0, 0), .34, n=2, roof=False)
    box((2.9, 1.2, -.2), (3.1, 1.7, 2.5), M("#f4f7fa", .4, coat=.3), r=.12); [box((1.9 + i * 1.0, .34, -.2), (.8, .06, 2.0), M("#dbe3ea", .5), r=.04) for i in range(3)]; tunnel((2.9, 1.2, 1.12), 0, .36, n=2)
    lio((-.35, -2.0, -.9), yaw=-6, s=.52, arms="up", mouth="open"); poni((1.05, -2.1, -.72), yaw=-6, s=.5, arms="up", eyes="happy", mouth="open", bat=.7)
    camera((0, 0, .1), 15.8, 0, 9, 60); render(n)


if __name__ == "__main__": main({f"ep03_{i}": f for i, f in enumerate((c1, c2, c3, c4, c5, c6), 1)})
