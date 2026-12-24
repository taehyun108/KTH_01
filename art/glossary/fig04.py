from crystal import *
from cast import C
import fig01
LI = lambda: M(C["li"], .28, coat=.6)
METAL = lambda: M("#cfd6de", .22, metal=.9)


def needle(p, d, L, r=.3, seed=0):
    """리튬 가시(덴드라이트) — 마디마다 조금씩 꺾이며 가지를 친다"""
    R = random.Random(seed); q, d = V(p), V(d).normalized(); pts = [q.copy()]
    for i in range(5): d = (d + V((R.uniform(-.3, .3), R.uniform(-.3, .3), R.uniform(-.1, .2)))).normalized(); q = q + d * L / 5; pts.append(q.copy())
    pipe(pts, [r, r * .9, r * .8, r * .62, r * .42, r * .16], METAL())
    for k in (2, 3):
        e = (d + V((R.uniform(-1, 1), R.uniform(-1, 1), .2))).normalized(); b = pts[k]; pipe([b, b + e * L * .16, b + e * L * .3 + V((0, 0, L * .05))], [r * .6, r * .42, r * .12], METAL())


def gr(state):
    fig01.graphite(state in (1, 2)); top = 3 * (3.70 if state in (1, 2) else 3.354); R = random.Random(7)
    if state == 2:
        for i in range(30): ball((R.uniform(-5.2, 5.2), R.uniform(-4.6, 4.6), top + 1.1 + R.uniform(0, .35)), .86, METAL(), seg=28)
        for i, (x, y, L) in enumerate(((-3.4, -2.5, 4.4), (.2, -1.2, 5.4), (3.2, -2.8, 3.8))): needle((x, y, top + 1.4), (R.uniform(-.2, .2), 0, 1), L, .42, i)
    box((0, 0, -2.6), (13.2, 11.6, 1.1), M("#d98a56", .32, metal=.85), r=.12)
    if state == 3:
        for i in range(16): ball((R.uniform(-6.3, 6.3), -5.9 - R.uniform(0, .6), -3.4 - R.uniform(-1.0, 2.0) * .5), .42, M("#d98a56", .3, metal=.6), seg=24)
        for x, z in ((-7.6, -1.4), (7.5, -.6), (7.9, 1.6), (-7.9, 1.2), (7.3, 4.2)): ball((x, -4, z), .5, M("#d98a56", .3, metal=.6), seg=24)
    camera((0, 0, 6.0), 80, 22, 11, 100, ortho=24)


def si(state):
    """실리콘 — 원자 수는 그대로 두고 리튬이 들어가면 부피가 약 3.8배(지름 1.56배)"""
    R = random.Random(3); a = 5.431; r0 = 6.5; D = [(0, 0, 0), (0, .5, .5), (.5, 0, .5), (.5, .5, 0)]; pts = [V(((i + x + o - .4) * a, (j + y + o - .4) * a, (k + z + o - .4) * a)) for i in range(-3, 4) for j in range(-3, 4) for k in range(-3, 4) for x, y, z in D for o in (0, .25)]
    pts = [p for p in pts if p.length < r0]; S, B = M("#d2a878", .32, coat=.45), M("#b98a55", .4)
    if state in (0, 3):
        for p in pts:
            if state == 3 and any(abs(p.dot(V(n).normalized()) - k) < .85 for n, k in (((1, .2, .5), .6), ((-.3, .1, 1), -2.2))): continue
            q = p * (1.0 if state == 0 else 1.07); ball(q, 1.02, S, seg=24)
        if state == 0:
            for i, p in enumerate(pts):
                for q in pts[i + 1:]:
                    if (p - q).length < 2.5: rod(p, q, .3, B, seg=8)
    else:
        f = 1.56 if state == 1 else 1.66; big = [p * f + V([R.uniform(-.5, .5) for _ in range(3)]) for p in pts]; L = []; n = int(len(pts) * 3.75); t = 0
        while len(L) < n and t < 60000:
            t += 1; p = V([R.uniform(-1, 1) for _ in range(3)]) * r0 * f
            if p.length < r0 * f + .2 and all((p - q).length > 1.62 for q in L[-900:]) and all((p - q).length > 1.6 for q in big): L.append(p)
        cut = lambda p: state == 2 and any(abs(p.dot(V(n_).normalized()) - k) < .8 for n_, k in (((1, .1, .35), 1.2), ((-.4, .1, 1), -2.4), ((.9, 0, -1), -3.4)))
        for p in big:
            if not cut(p): ball(p, 1.05, S, seg=24)
        for p in L:
            if not cut(p): ball(p, 1.0, LI(), seg=24)
    camera((0, 0, 0), 80, 20, 12, 100, ortho=24)


def metal(state):
    """리튬 금속 — 겉에 그대로 쌓인다"""
    box((0, 0, -2.6), (13.2, 11.6, 1.1), M("#d98a56", .32, metal=.85), r=.12); R = random.Random(11)
    if state: box((0, 0, -2.05 + {1: 1.7, 2: 1.5, 3: .35}[state] / 2), (12.4, 10.8, {1: 1.7, 2: 1.5, 3: .35}[state]), METAL(), r=.16)
    if state == 1:
        for i in range(26): ball((R.uniform(-5.6, 5.6), R.uniform(-5, 4.6), -.36), R.uniform(.5, .95), METAL(), (1, 1, .34), seg=32)
    if state == 2:
        for i, (x, y, L) in enumerate(((-4.6, -3, 7.5), (-2.4, 1, 6), (-.4, -2.6, 9.4), (1.9, .8, 6.8), (3.6, -3, 8), (5, 1.6, 5.4), (-5.2, 2.6, 5))): needle((x, y, -.6), (R.uniform(-.16, .16), 0, 1), L, .46, i + 3)
    if state == 3:
        for i in range(12): x, y, z = R.uniform(-5.6, 5.6), R.uniform(-4.4, 3), R.uniform(-.6, 3.0); pipe([(x, y, z), (x + R.uniform(-.7, .7), y, z + .6), (x + R.uniform(-1, 1), y, z + 1.1)], [.3, .24, .1], M("#9aa3ad", .5, metal=.4))
    camera((0, 0, 2.2), 80, 22, 11, 100, ortho=19)


def flake_sheet(c, n, u, size, R, bend=.03, cm=None, bm_=None):
    """그래핀 조각 하나 — 중심 c, 법선 n, 크기 size(Å)"""
    n = V(n).normalized(); q = V((0, 0, 1)).rotation_difference(n) @ Quaternion((0, 0, 1), u); cc = 1.42; P = []; ph = R.uniform(0, 6)
    for i in range(-9, 10):
        for j in range(-9, 10):
            for k in (0, 1):
                x = (i + j / 2) * cc * math.sqrt(3); y = j * cc * 1.5 + k * cc; rr = math.hypot(x, y)
                if rr < size * (1 + .18 * math.sin(3 * math.atan2(y, x) + ph)): P.append(V(c) + q @ V((x, y, bend * (x * x - y * y * .4))))
    for p in P: ball(p, .3, cm, seg=12)
    for i, p in enumerate(P):
        for w in P[i + 1:]:
            if (p - w).length < 1.56: rod(p, w, .12, bm_, seg=6)
    return P


def hard(n):
    """하드카본 — 작은 그래핀 조각이 제멋대로 얽혀 생긴 빈 구멍에 나트륨이 모인다"""
    paper(); R = random.Random(21); cm, bm_ = M("#3a3f47", .35, coat=.3), M("#565d68", .4); A = []
    seeds = [((-8, 1, 6), (.5, -.9, .5), 6.2, 2), ((.5, 3, 8.6), (.1, -.7, 1), 6.4, 2), ((8.4, 1, 6.2), (-.7, -.8, .4), 6.0, 2), ((9.4, 0, -2), (1, -.6, .1), 5.6, 2), ((-9.6, 0, -2.4), (-1, -.7, -.1), 5.8, 2), ((-5.6, 1, -8.4), (.4, -.8, -.9), 6.0, 2), ((3.4, 1, -8.8), (-.3, -.7, 1), 6.4, 2),
             ((-1.8, 5.5, .4), (.25, -1, .15), 7.2, 1), ((4.6, 4.6, -1.4), (-.5, -1, -.3), 6.0, 1), ((-.6, -1, -3.0), (.9, -.45, .5), 3.8, 1), ((3.6, -.5, 2.8), (-.6, -.5, 1), 3.9, 1)]
    for i, (c, nn, s, k) in enumerate(seeds):
        nn = V(nn).normalized(); u = R.uniform(0, 6)
        for l in range(k): A += flake_sheet(V(c) + nn * 3.7 * (l - (k - 1) / 2), nn, u + .2 * l, s * (1 - .12 * l), R, R.uniform(-.022, .022), cm, bm_)
    N = []; na = M(C["na"], .28, coat=.6)
    for c, m in (((-4.6, -1.5, 1.2), 9), ((-.2, -.5, 4.6), 6), ((4.4, -1.5, -3.6), 8), ((-4.4, -1.5, -4.0), 6), ((7.0, -1.5, 2.0), 4)):
        t = 0; g = []
        while len(g) < m and t < 3000:
            t += 1; p = V(c) + V((R.gauss(0, 1.5), R.gauss(0, 1.1), R.gauss(0, 1.5)))
            if all((p - q).length > 2.0 for q in g + N) and all((p - q).length > 1.7 for q in A): g.append(p)
        N += g
    for p in N: ball(p, .95, na, seg=32)
    print("탄소", len(A), "나트륨", len(N)); camera((0, 0, 0), 80, 8, 8, 100, ortho=29); render(n, 860, 780)


J = {"f04_hc": hard}
for s in range(4):
    for k, f in (("a", gr), ("b", si), ("c", metal)): J[f"f04_{k}{s}"] = (lambda f, s: lambda n: (paper(), f(s), render(n, 760, 720)))(f, s)
if __name__ == "__main__": main(J)
