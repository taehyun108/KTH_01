"""셀 — 원통형·각형·파우치형의 속(말기와 쌓기)과 만화용 셀 캐릭터"""
from cast import *
from parts import bumpy
CATH, ANOD, SEPA, ALU, CUP = "#4c5a78", "#33383f", "#f6f8fa", "#dfe5ec", "#d98a56"


def strip(path, z0, z1, th, m):
    """길(path: xy 점들)을 따라 두께 th 의 얇은 띠를 세운다"""
    n = len(path); vs = []
    for i, p in enumerate(path):
        a, b = path[max(0, i - 1)], path[min(n - 1, i + 1)]; d = V((b[0] - a[0], b[1] - a[1])); d = d.normalized() if d.length else V((1, 0)); nx, ny = -d.y * th / 2, d.x * th / 2
        vs += [(p[0] + nx, p[1] + ny, z0), (p[0] - nx, p[1] - ny, z0), (p[0] - nx, p[1] - ny, z1), (p[0] + nx, p[1] + ny, z1)]
    fs = [(0, 1, 2, 3), (4 * n - 4, 4 * n - 1, 4 * n - 2, 4 * n - 3)]
    for i in range(n - 1):
        for k in range(4): fs.append((i * 4 + k, (i + 1) * 4 + k, (i + 1) * 4 + (k + 1) % 4, i * 4 + (k + 1) % 4))
    return mesh(vs, fs, m)


def spiral(r0, pitch, turns, off, flat=0, tail=0, dirn=-1, n=40):
    """소용돌이 길. flat>0 이면 납작하게 눌러 만 모양. tail 은 풀려 나온 길이"""
    P = []
    for i in range(int(turns * n) + 1):
        t = 2 * math.pi * i / n; r = r0 + off + pitch * t / (2 * math.pi); x, y = math.cos(t * dirn) * r, math.sin(t * dirn) * r
        P.append((x + (flat if math.cos(t * dirn) > 1e-6 else -flat if math.cos(t * dirn) < -1e-6 else 0), y))
    if tail: (x0, y0), (x1, y1) = P[-2], P[-1]; d = V((x1 - x0, y1 - y0)).normalized(); P += [(x1 + d.x * tail * k / 8, y1 + d.y * tail * k / 8) for k in range(1, 9)]
    return P


LAY = lambda: ((0, SEPA, .035, M(SEPA, .6), 0), (.055, CATH, .05, bumpy(CATH, .6, 26, .35), .08), (.11, SEPA, .035, M(SEPA, .6), 0), (.165, ANOD, .05, bumpy(ANOD, .6, 26, .35), .05))


def jelly(z0, z1, turns=6, r0=.2, pitch=.22, flat=0, tails=(0, 0, 0, 0), dirn=-1):
    for (off, _, th, m, inset), tail in zip(LAY(), tails): strip(spiral(r0, pitch, turns, off, flat, tail, dirn), z0 + inset, z1 - inset, th, m)


def can(r, z0, z1, m, cut=(200, 330), cap=True, th=.07):
    """앞을 잘라 낸 원통 캔"""
    a0, a1 = cut; A = [rad(a1 + (360 - (a1 - a0)) * i / 72) for i in range(73)]; strip([(math.cos(a) * r, math.sin(a) * r) for a in A], z0, z1, th, m); cyl((0, 0, z0), r + th / 2, .08, m, bevel=.02)


def cellie(p=(0, 0, 0), yaw=0, s=1, eyes="dot", mouth="smile", brows=None, arms="down", look=(0, 0), legs=True, tilt=0, col="#4a78e8", top="#ffd04a", zzz=False, **kw):
    """셀이 — 갓 만들어진 원통 셀"""
    m = M(col, .3, coat=.6); g = group(p, (0, tilt, yaw), s)
    with g:
        cyl((0, 0, 0), .82, 2.1, m, bevel=.12); cyl((0, 0, .86), .835, .34, M(top, .3, coat=.6), bevel=.04); cyl((0, 0, 1.12), .36, .2, M("#d5dce4", .25, metal=.7), bevel=.05)
        class S:
            def at(self, az, el, out=0): a = rad(az * 1.25); n = V((math.sin(a), -math.cos(a), 0)); return V((n.x * (.82 + out), n.y * (.82 + out), .05 + el * .0185)), V((0, -1, 0)).rotation_difference(n)
        face(S(), eyes, mouth, brows, look, gap=18, h=6, k=.92, wide=15, **kw)
        if arms:
            for i, h in enumerate(ARMS[arms] if isinstance(arms, str) else arms): sx = -1 if i == 0 else 1; limb((sx * .78, -.05, -.1), (h[0] * .98, h[1], h[2]), m, .08, bend=(sx * .14, -.05, -.1 if h[2] < .3 else -.2), end=.14)
        if legs:
            for sx in (-1, 1): pipe([(sx * .34, 0, -1.0), (sx * .36, -.02, -1.3)], .095, m); ball((sx * .37, -.1, -1.34), .18, m, (1, 1.35, .72), seg=24)
    return g
