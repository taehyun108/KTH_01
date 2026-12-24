"""만화 무대 — 셀 마을(음극 책장집·양극 아파트·전해액 미끄럼틀·분리막 그물·전선 길)."""
from cast import *


def shelf(p=(0, 0, 0), rot=(0, 0, 0), s=1, w=3.0, d=2.0, n=5, gap=.62, filled=(), roof=True, lit=()):
    """음극 = 흑연 책장집. 층과 층 사이에 리튬이 눕는다. filled: (층, 칸 0~3) 목록"""
    g = group(p, rot, s); g_m = M(C["graphite"], .42, coat=.25)
    with g:
        for i in range(n + 1): box((0, 0, i * gap), (w, d, .15), g_m, r=.06)
        for x in (-w / 2 + .09, w / 2 - .09): box((x, d / 2 - .1, n * gap / 2), (.16, .16, n * gap), g_m, r=.05); box((x, -d / 2 + .1, n * gap / 2), (.16, .16, n * gap), g_m, r=.05)
        box((0, d / 2 - .04, n * gap / 2), (w - .1, .06, n * gap), M("#59616e", .6), r=.02)
        for i, k in filled: li_ball((-w / 2 + .52 + k * (w - 1.04) / 3, -d / 2 + .48, i * gap + .075 + .235), .235)
        if roof: extrude([(-w / 2 - .22, 0), (0, .85), (w / 2 + .22, 0)], d + .3, M("#2c3038", .45, coat=.2), (0, 0, n * gap + .1), bevel=.06)
    return g


def li_ball(p, r, happy=True, yaw=0):
    """작은 리튬 이온 — 멀리 있을 때 쓰는 간단한 리오"""
    with group(p, (0, 0, yaw), r):
        ball((0, 0, 0), 1, M(C["li"], .38, coat=.35, sss=0), seg=32); e = M(INK, .2, coat=1)
        for sx in (-1, 1): c, q = Ball().at(sx * 20, 6); ball(c, 1, e, (.12, .06, .17), q, seg=16)
        if happy: pipe([Ball().at(t * 10, -8 - 5 * (1 - t * t), .004)[0] for t in (-1, -.5, 0, .5, 1)], .04, e, caps=False)
        rod((0, 0, .9), (0, 0, 1.2), .07, M("#2c8f64", .5)); sign("+", (0, 0, 1.45), .5, M("#fff3c4", .35))


def flat(p=(0, 0, 0), rot=(0, 0, 0), s=1, w=3.2, d=2.0, n=4, h=.84, filled=(), col="#4a78e8", roof=True, open_=True):
    """양극 = 층층 아파트. 파란 판(금속·산소)이 층이고, 그 사이가 리튬의 방이다."""
    g = group(p, rot, s); a, b = M(col, .4, coat=.3), M("#dce8ff", .5)
    with g:
        for i in range(n + 1):
            box((0, 0, i * h), (w, d, .3), a, r=.09)
            for k in range(8): ball((-w / 2 + .3 + k * (w - .6) / 7, -d / 2 + .02, i * h), .075, M(C["o"], .4, coat=.4), seg=20)
        for x in (-w / 2 + .1, w / 2 - .1): box((x, d / 2 - .12, n * h / 2), (.14, .14, n * h), b, r=.05)
        box((0, d / 2 - .05, n * h / 2), (w - .16, .06, n * h), M("#c8d9fb", .6), r=.02)
        for i in range(n):
            for k in range(1, 4): box((-w / 2 + k * w / 4, d / 4, i * h + h / 2), (.06, d / 2, h - .3), b, r=.02)
        for i, k in filled: li_ball((-w / 2 + (k + .5) * w / 4, -d / 2 + .45, i * h + .15 + .24), .24)
        if roof: box((0, 0, n * h + .3), (w * .3, d * .5, .4), M("#ff8a5c", .5), r=.08); rod((w * .32, 0, n * h), (w * .32, 0, n * h + .9), .035, M("#8a94a6", .4)); ball((w * .32, 0, n * h + .95), .09, M("#ff5d5d", .3, emit=.6))
    return g


def net(p=(0, 0, 0), w=2.4, h=2.6, rot=(0, 0, 0), holes=6, col="#ffffff", frame="#f3b6c9"):
    """분리막 = 작은 구멍이 숭숭 뚫린 그물 문"""
    g = group(p, rot); m = M(col, .55); f = M(frame, .4, coat=.4)
    with g:
        for x in (-w / 2, w / 2): rod((x, 0, 0), (x, 0, h), .09, f, caps=True)
        rod((-w / 2, 0, h), (w / 2, 0, h), .09, f)
        nx, nz = holes, max(3, round(holes * h / w))
        for i in range(1, nx): rod((-w / 2 + i * w / nx, 0, 0), (-w / 2 + i * w / nx, 0, h), .032, m, seg=10)
        for i in range(1, nz): rod((-w / 2, 0, i * h / nz), (w / 2, 0, i * h / nz), .032, m, seg=10)
    return g


def water(verts_fn, nx=60, ny=16, m=None):
    """물결 표면"""
    vs = [verts_fn(i / nx, j / ny) for i in range(nx + 1) for j in range(ny + 1)]; k = ny + 1
    return mesh(vs, [(i * k + j, i * k + j + 1, (i + 1) * k + j + 1, (i + 1) * k + j) for i in range(nx) for j in range(ny)], m or M(C["pool"], .08, coat=1, alpha=.86), smooth=True)


def bulb(p, s=1, on=True, face_=False):
    with group(p, (0, 0, 0), s):
        ball((0, 0, .62), .5, M("#ffe27a" if on else "#e8edf2", .12, coat=1, emit=2.2 if on else 0), (1, 1, 1.08)); cyl((0, 0, .12), .24, .3, M("#aeb7c4", .3, metal=.7)); cyl((0, 0, -.05), .17, .12, M("#4a5260", .5))
        if on:
            for k in range(8): a = math.pi * 2 * k / 8 + .2; rod((math.cos(a) * .72, 0, .64 + math.sin(a) * .72), (math.cos(a) * .92, 0, .64 + math.sin(a) * .92), .04, M("#ffb800", .4, emit=.6), caps=True)
        if face_:
            with group((0, 0, .62), (0, 0, 0), .5): face(Ball(), eyes="happy", mouth="open")


def tree(p, s=1, c="#57b98a"):
    with group(p, (0, 0, 0), s): cyl((0, 0, .35), .1, .7, M("#a8744a", .7)); ball((0, 0, 1.05), .55, M(c, .7), (1, 1, 1.15)); ball((.3, -.1, .8), .32, M(c, .7)); ball((-.28, .05, .84), .3, M(c, .7))


def cloud(p, s=1, c="#ffffff"):
    with group(p, (0, 0, 0), s):
        for x, z, r in ((-.7, 0, .42), (-.15, .22, .58), (.5, .08, .48), (.95, -.05, .3)): ball((x, 0, z), r, M(c, .8, emit=.15), (1, .7, .86)).visible_shadow = False   # 하늘 배경에 얼룩이 지지 않게


def spark(p, r=.12, c="#ffd43b", rot=0):
    pts = [(math.cos(math.pi * i / 4 + rot) * (r if i % 2 == 0 else r * .38), math.sin(math.pi * i / 4 + rot) * (r if i % 2 == 0 else r * .38)) for i in range(8)]
    extrude(pts, .05, M(c, .4, emit=.7), p, bevel=.01)


def village(anode=(), cathode=(), bulb_on=True, slide=True):
    """셀 마을 — 왼쪽 언덕 위가 음극(흑연 책장집), 오른쪽 아래가 양극(층층 아파트)."""
    grass, soil = M("#a9dfa0", .9), M("#8ccf8d", .9)
    ball((-4.6, 1.2, -3.4), 1, grass, (3.7, 3.0, 3.9)); ball((-7.4, 4, -3.8), 1, soil, (4, 3, 3.6)); ball((5.2, 3.6, -4.2), 1, soil, (4.2, 3, 3.2))
    shelf((-5.0, .9, .42), (0, 0, 14), .74, filled=anode); flat((4.75, .7, -1.25), (0, 0, -14), .92, filled=cathode)
    if slide:
        prof = lambda t: (-2.9 + 6.0 * t, 1.55 * (1 - t) ** 1.7 * (1 + .35 * t) - 1.02 + .0 * t)
        w = 1.15; rim = M("#ffffff", .35, coat=.5)
        for sy in (-1, 1): pipe([(prof(t)[0], sy * w - .3, prof(t)[1] + .16) for t in (i / 12 for i in range(13))], .11, rim)
        water(lambda u, v: (prof(u)[0], (-1 + 2 * v) * w - .3, prof(u)[1] + .07 * math.sin(u * 26 + v * 3) * (.4 + v * .6)))
        mesh([(prof(i / 20)[0], y, prof(i / 20)[1] - .16) for i in range(21) for y in (-w - .3, w - .3)], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(20)], M("#5fbccd", .5), smooth=True)
        x, z = prof(.52); net((x, -.3, z - .1), 2.5, 1.55, (0, 0, 90), holes=5)
    road = [(-4.95, .9, 3.0), (-4.9, .9, 4.2), (-3.7, .9, 4.8), (-1.4, .9, 4.9), (1.4, .9, 4.75), (3.6, .9, 4.2), (4.75, .9, 3.3), (4.95, .9, 2.3)]
    pipe(road, .1, M("#4a5260", .4, coat=.5))
    sign("-", (-5.12, -.35, 3.18), .52, M("#ffffff", .4, emit=.25), (0, 0, 14)); sign("+", (4.55, -.25, 2.55), .62, M("#ff5d5d", .4, emit=.2), (0, 0, -14))
    return road


def splash(p, s=1, n=9, c="#d8f5fa", seed=1):
    r = random.Random(seed)
    for _ in range(n): a = r.uniform(0, 6.28); d = r.uniform(.5, 1.1) * s; ball((p[0] + math.cos(a) * d, p[1] + math.sin(a) * d * .5, p[2] + r.uniform(.05, .6) * s), r.uniform(.05, .13) * s, M(c, .1, coat=1), seg=16)
