from crystal import *
from cast import C
import fig02, fig04
LI = lambda: M(C["li"], .28, coat=.6)


def ecm(p, R, s=1.0, hue=True):
    """전해액 용매(EC) 한 분자를 아무 방향으로"""
    at = dict(C1=(0, 0, 0), O1=(0, 1.2, 0), O2=(1.11, -.76, 0), O3=(-1.11, -.76, 0), C2=(.77, -2.16, 0), C3=(-.77, -2.16, 0)); q = Euler([R.uniform(0, 6.28) for _ in range(3)]).to_quaternion()
    P = {k: V(p) + q @ (V(v) + V((0, .8, 0))) * s for k, v in at.items()}; B = M("#c4cad3", .4)
    for k, w in P.items(): ball(w, (.5 if k[0] == "O" else .46) * s, M(C["o"] if k[0] == "O" else "#4b5058", .3, coat=.4), seg=18)
    for x, y in (("C1", "O1"), ("C1", "O2"), ("C1", "O3"), ("O2", "C2"), ("O3", "C3"), ("C2", "C3")): rod(P[x], P[y], .14 * s, B, seg=8)


def sei(state):
    """SEI — 흑연 가장자리에 생긴 얇은 보호막. 0 첫 충전 전, 1 첫 충전 뒤, 2 오래 쓴 뒤"""
    R = random.Random(9); cm, bm_ = M("#3a3f47", .35, coat=.3), M("#565d68", .4)
    for l in range(6):
        z = (l - 2.5) * 3.45; P = []
        for i in range(-9, 10):
            for j in range(-8, 9):
                for k in (0, 1):
                    x = (i + j / 2) * 2.46; y = j * 2.13 + k * 1.42
                    if -9.2 <= x <= -1.4 and abs(y) <= 6.2: P.append(V((x, y, z)))
        for p in P: ball(p, .42, cm, seg=14)
        for a, p in enumerate(P):
            for w in P[a + 1:]:
                if (p - w).length < 1.5: rod(p, w, .15, bm_, seg=8)
    if state:
        T = {1: 3.3, 2: 6.6}[state]; cols = ["#bfe3c8", "#cfe9d6", "#e6d6b4", "#d9c69c", "#f0e5c9", "#b4d8df"]; done = []
        for _ in range(5200):
            r = R.uniform(.62, 1.15); p = V((R.uniform(-.6 + r, -.6 + T), R.uniform(-6.2, 6.2), R.uniform(-10.2, 10.2)))
            if all((p - q).length > (r + s) * .8 for q, s in done): done.append((p, r)); box(p, (r * 1.7, r * 1.6, r * 1.6), M(R.choice(cols), .5, coat=.15), r=r * .34, rot=[R.uniform(0, 90) for _ in range(3)], seg=3)
    x0 = {0: .6, 1: 4.2, 2: 7.4}[state]
    for i in range({0: 12, 1: 9, 2: 6}[state]): ecm((R.uniform(x0 + 1.4, 11.5), R.uniform(-5.5, 1), -9 + i * 18 / {0: 11, 1: 8, 2: 5}[state]), R, .92)
    for x, y, z in ({0: ((3.2, -5, 6.4), (6.4, -5, -1.2), (9.6, -5, 3.0)), 1: ((8.4, -6, 5.2), (1.2, -7.2, -1.7), (-4.6, -6.9, 1.75), (-6.2, -6.9, -5.1), (6.6, -6, -5.2)), 2: ((10.4, -6, -1.6), (2.4, -7.2, 1.7), (-5.2, -6.9, -1.7))}[state]): ball((x, y, z), 1.0, LI(), seg=36)
    camera((1.2, 0, 0), 80, 14, 7, 100, ortho=24)


def anions(n):
    """PF6⁻ 와 FSI⁻ — 실제 결합 길이로"""
    paper(); F_c, P_c, S_c, N_c, O_c = M("#8fdc5a", .3, coat=.45), M("#e8a13d", .3, coat=.45), M("#e6c521", .3, coat=.45), M("#4f7fe0", .3, coat=.45), M(C["o"], .3, coat=.45); B = M("#c4cad3", .4)
    with group((-3.6, 0, .4), (12, 0, 20)):
        ball((0, 0, 0), .74, P_c)
        for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)): q = V(d) * 1.6; rod((0, 0, 0), q, .13, B); ball(q, .52, F_c)
    with group((3.0, 0, .1), (6, 0, 8)):
        th = rad(60.5); S1, S2 = V((-math.sin(th) * 1.58, 0, -math.cos(th) * 1.58)), V((math.sin(th) * 1.58, 0, -math.cos(th) * 1.58)); ball((0, 0, 0), .56, N_c)
        for k, S in ((-1, S1), (1, S2)):
            rod((0, 0, 0), S, .13, B); ball(S, .76, S_c); u = S.normalized(); f = (u + V((k * .3, 0, -.9))).normalized()
            for d, L, m_, r in ((f, 1.56, F_c, .52), ((u * .55 + V((k * .25, .95, .35))).normalized(), 1.42, O_c, .52), ((u * .55 + V((k * .25, -.95, .35))).normalized(), 1.42, O_c, .52)): rod(S, S + d * L, .13, B); ball(S + d * L, r, m_)
    camera((0, 0, .1), 60, 0, 8, 110, ortho=12.5); render(n, 900, 520)


def dry(n):
    """건식 분리막 — 늘려서 벌린 가늘고 긴 틈"""
    paper(k=1.0); R = random.Random(4); m = [M(x, .6) for x in ("#f8f9fb", "#e9edf2", "#ffffff")]
    for l in range(3):
        y = l * .5
        for i in range(12):
            x = -3.6 + i * .66 + R.uniform(-.05, .05) + l * .22; pipe([(x + R.uniform(-.07, .07), y, z) for z in (-3.4, -2, -.7, .7, 2, 3.4)], .15, R.choice(m), caps=False)
            for k in range(26):
                z = -3.2 + k * .26 + R.uniform(-.06, .06)
                if R.random() < .86: pipe([(x, y, z), (x + .33, y + R.uniform(-.05, .05), z + R.uniform(-.05, .05)), (x + .66, y, z + R.uniform(-.05, .05))], .033, R.choice(m), caps=False)
    box((0, 2.2, 0), (9, .05, 9), M("#7f95a8", .9), r=0); camera((0, 0, 0), 40, 8, 6, 120, ortho=6.2); render(n, 760, 700)


def ceramic(n):
    """세라믹 코팅 분리막의 옆면"""
    paper(k=1.0); from parts import porous, pack
    with group((0, 0, 0), (0, 90, 0)): porous((-.9, -1.5, -3.3), (.9, 1.5, 3.3), n=5, seed=7)
    al = [M(c, .45, coat=.2) for c in ("#dfe9f2", "#c9d8e6", "#eef4f9")]
    for sgn in (1, -1):
        for i, (p, r) in enumerate(pack((-3.3, -1.5, .95), (3.3, 1.5, 1.75), .14, .34, 5000, .95, seed=5 + sgn)): q = V((p.x, p.y, p.z * sgn)); box(q, (r * 1.7, r * 1.5, r * 1.5), al[i % 3], r=r * .3, rot=(i * 37 % 90, i * 53 % 90, i * 71 % 90), seg=2)
    mark("cer", (-1.6, -1.5, 1.4)); mark("pe", (1.4, -1.5, -.2)); camera((0, 0, 0), 40, 16, 13, 120, ortho=7.8); render(n, 760, 560)


J = {"f05_ion": anions, "f05_dry": dry, "f05_cer": ceramic}
for s in range(3): J[f"f05_s{s}"] = (lambda s: lambda n: (paper(), sei(s), render(n, 860, 760)))(s)
if __name__ == "__main__": main(J)
