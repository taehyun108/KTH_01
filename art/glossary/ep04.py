from sets import *


def carbon(p, s=.4, yaw=0, **kw):
    """탄소 — 까만 콩알 친구"""
    with body(p, yaw, s, "#4a515d", kw.pop("arms", "down"), kw.pop("legs", True), coat=.5): face(Ball(1, 1, .97), ink="#0c0e12", **kw)


def c1(n):   # 탄소 여섯이 리튬 하나를
    stage("#d9dcef", z=-1.6, back=7); toy_light(.95)
    shelfy((3.0, 1.1, .1), yaw=-14, s=1.12, eyes="happy", mouth="smile", arms="waveL", guests=9)
    for k in range(6): a = math.pi / 3 * k + .26; x, y = -1.75 + math.cos(a) * 1.72, -.4 + math.sin(a) * 1.35; carbon((x, y, -1.02), .43, yaw=-x * 5, arms="up" if y < 0 else "hold", mouth="open" if k % 2 else "smile")
    lio((-1.75, -.3, .28), yaw=4, s=.62, eyes="sleep", mouth="smile", arms=((-1.05, -.2, .1), (1.05, -.2, .1)), legs=True); spark((-3.2, .2, 1.7), .18); spark((-.5, .4, 2.0), .22)
    camera((.15, 0, .1), 15, 0, 14, 60); render(n)


def c2(n):   # 실리의 초대
    stage("#ffe0c4", z=-1.45, back=7); toy_light(.95)
    sili((.4, .2, 0), yaw=0, s=1.18, arms="hold", mouth="open", brows="up")
    for x, y, z, s in ((-3.4, -.6, -.98, .38), (-2.45, -1.2, -.98, .38), (-2.4, .4, -.98, .36), (3.1, -.9, -.98, .38), (3.9, -.1, -.98, .36), (-.95, -.9, .95, .3), (1.85, -.9, .92, .3), (.4, -.6, 1.52, .3)): lio((x, y, z), yaw=-x * 6, s=s, arms="up", eyes="happy" if x > 0 else "dot", mouth="open")
    camera((.3, 0, .1), 14, 0, 9, 60); render(n)


def c3(n):   # 너무 부풀었다
    stage("#ffd2c4", z=-1.75, back=8); toy_light(.95)
    sili((.2, .7, .6), yaw=0, s=1.92, arms="down", eyes="x", mouth="wavy", cracks=True)
    R = random.Random(2)
    for i in range(11): a = R.uniform(0, 6.28); r = R.uniform(2.35, 3.6); x = .2 + math.cos(a) * r * 1.2; z = .5 + math.sin(a) * r * .8; box((x, -.6, max(z, -1.6)), (.2, .16, .16), M("#b58858", .7), r=.04, rot=(R.uniform(0, 90), R.uniform(0, 90), 0))
    lio((-3.5, -1.1, -1.18), yaw=22, s=.44, arms="up", eyes="wide", mouth="o"); lio((3.8, -1.1, -1.18), yaw=-22, s=.44, arms="up", eyes="wide", mouth="o")
    camera((.2, 0, .5), 16, 0, 7, 60); render(n)


def c4(n):   # 조금만 섞기
    stage("#d3ecd9", z=-1.6, back=7); toy_light(.95)
    shelfy((-2.6, .7, .05), yaw=12, s=1.0, eyes="happy", mouth="open", arms="up", guests=6); shelfy((2.8, .7, .05), yaw=-12, s=1.0, eyes="happy", mouth="open", arms="up", guests=9)
    sili((.1, -.3, -.92), yaw=0, s=.52, arms=((-1.5, -.2, .6), (1.5, -.2, .6)), mouth="open", eyes="happy"); lio((-1.25, -1.6, -1.12), yaw=8, s=.38, arms="up", mouth="open"); lio((1.5, -1.6, -1.12), yaw=-8, s=.38, arms="wave", mouth="open")
    camera((.1, 0, .05), 14.6, 0, 9, 60); render(n)


def spike(p, h, tilt=0, r=.2):
    with group(p, (0, tilt, 0)): cyl((0, 0, h / 2), r, h, M("#d5dce4", .16, metal=.85), r2=.005, bevel=0); cyl((r * 1.1, .05, h * .3), r * .7, h * .6, M("#d5dce4", .16, metal=.85), r2=.005, bevel=0, rot=(0, 16, 0))


def c5(n):   # 문 앞이 막히면 — 석출
    stage("#cfe3f5", z=-1.6, back=7); toy_light(.92, warm="#eef4ff")
    shelfy((2.9, .9, .05), yaw=-14, s=1.1, eyes="x", mouth="wavy", arms="front", guests=9)
    for i, (x, y) in enumerate(((.95, -.7), (.0, -1.25), (-.85, -.6), (-1.75, -1.2), (-2.6, -.5), (-3.5, -1.1))): lio((x, y, -1.05), yaw=48, s=.45, arms="front" if i % 2 else "up", eyes="x" if i == 0 else "dot", brows="sad", mouth="wavy" if i % 2 else "o")
    for x, y, h, t in ((1.35, .5, 2.9, -10), (.75, .9, 3.7, 6), (.15, .6, 2.4, -14), (1.9, -.6, 1.5, 12), (-.6, 1.0, 1.9, 10)): spike((x, y, -1.6), h, t)
    R = random.Random(5)
    for _ in range(26): ball((R.uniform(-5, 5), R.uniform(-1.5, 2.5), R.uniform(-.6, 3.6)), R.uniform(.04, .085), M("#ffffff", .6, emit=.4), seg=12)
    camera((-.1, 0, .1), 15.4, 0, 9, 60); render(n)


def paperhouse(p, yaw=0, s=1):
    """하드카본 집 — 구겨진 종이더미"""
    R = random.Random(6)
    with group(p, (0, 0, yaw), s):
        for i, (x, z, rx, ry, w) in enumerate(((-1.35, .85, 0, 72, 2.0), (1.4, .8, 0, -66, 2.1), (-.65, 1.85, 0, -34, 1.8), (.75, 1.9, 0, 30, 1.9), (0, 2.45, 0, 6, 1.5), (-1.9, .35, 0, -48, 1.3), (2.0, .4, 0, 52, 1.3), (0, .06, 0, 0, 3.4), (-1.5, 1.65, 0, 20, 1.2), (1.55, 1.7, 0, -16, 1.2))): box((x, R.uniform(-.15, .3), z), (w, 1.7, .11), M(R.choice(["#4a515d", "#5a6270", "#3d434d"]), .5, coat=.2), r=.04, rot=(R.uniform(-8, 8), ry, R.uniform(-14, 14)))


def c6(n):   # 소디의 집
    stage("#fbe0b8", z=-1.5, back=7); toy_light(.95)
    paperhouse((1.7, .6, -1.45), -6, 1.12); sodi((1.7, -.1, -.42), yaw=-4, s=.68, arms="up", eyes="happy", mouth="open", legs=False)
    shelfy((-3.0, 1.1, .02), yaw=16, s=.86, eyes="dot", mouth="flat", brows="sad", guests=3, legs=True); lio((-1.25, -1.2, -.98), yaw=10, s=.44, arms="wave", mouth="open"); sodi((4.35, -1.2, -.92), yaw=-24, s=.5, arms="up", mouth="open")
    camera((.55, 0, .1), 15.8, 0, 8, 60); render(n)


if __name__ == "__main__": main({f"ep04_{i}": f for i, f in enumerate((c1, c2, c3, c4, c5, c6), 1)})
