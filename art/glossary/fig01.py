from parts import *
from crystal import *


def a(n, ions=False):
    paper(z=None, k=1.0); D, H = 3.0, 4.0
    cu, al = M("#d98a56", .32, metal=.85), M("#e4e9ef", .3, metal=.8)
    box((-5.15, 0, 0), (.3, D, H + .3), cu, r=.03); box((5.15, 0, 0), (.3, D, H + .3), al, r=.03)
    for i, (p, r) in enumerate(pack((-5.0, -D / 2, -H / 2), (-.95, D / 2, H / 2), .24, .6, 6000, .8, seed=4)): flake(p, r, i)
    for i, (p, r) in enumerate(pack((.95, -D / 2, -H / 2), (5.0, D / 2, H / 2), .17, .64, 8000, .97, seed=8)): ncm(p, r, i)
    porous((-.42, -D / 2, -H / 2 - .1), (.42, D / 2, H / 2 + .1))
    box((0, D / 2 + .06, 0), (10.0, .08, H), M("#c4ebf3", .3, emit=.15), r=.01); box((0, 0, -H / 2 - .03), (10.0, D, .05), M("#c4ebf3", .3, emit=.15), r=.01)
    w = M("#2f3540", .4, coat=.4); z = H / 2 + 1.35
    for sx in (-1, 1): pipe([(sx * 5.15, 0, H / 2 + .1), (sx * 5.15, 0, H / 2 + .75), (sx * 4.95, 0, z - .22), (sx * 4.4, 0, z), (sx * 3.4, 0, z), (sx * 2, 0, z), (sx * .5, 0, z)], .055, w)
    bulb((0, 0, z - .05), .78, on=True)
    if ions:
        for p in ((-1.0, -1.7, 1.2), (-.05, -1.62, .55), (1.0, -1.72, -.2)): ion(p, .17)
    for k, p in dict(cu=(-5.15, -D / 2, -1.2), al=(5.15, -D / 2, -1.2), an=(-3.2, -D / 2, -1.7), ca=(3.2, -D / 2, -1.7), sep=(0, -D / 2, -1.9), wl=(-5.0, 0, z - .2), wr=(5.0, 0, z - .2), wl0=(-5.15, 0, H / 2 + .1), wr0=(5.15, 0, H / 2 + .1), wl1=(-4.4, 0, z), wr1=(4.4, 0, z), **{f"l{i}": (-2.6, -D / 2 - .15, q) for i, q in enumerate((1.35, .3, -.85))}, **{f"r{i}": (2.6, -D / 2 - .15, q) for i, q in enumerate((1.35, .3, -.85))}).items(): mark(k, p)
    camera((0, 0, .85), 40, 14, 13, 122); render(n, 1500, 1080)


def graphite(li, layers=4, nx=5, ny=4):
    """흑연 — 빈 흑연은 AB 적층(3.35 Å), 리튬이 차면 AA 적층(3.70 Å) LiC6"""
    d = 3.70 if li else 3.354; cc = 1.42; ats = []; M_, B = M("#3a3f47", .35, coat=.3), M("#565d68", .4)
    for l in range(layers):
        sh = 0 if li or l % 2 == 0 else cc; P = []
        for i in range(-nx * 2, nx * 2 + 1):
            for j in range(-ny * 2, ny * 2 + 1):
                for k in (0, 1):
                    x = (i + j / 2) * cc * math.sqrt(3); y = j * cc * 1.5 + k * cc + sh
                    if abs(x) <= nx * 1.23 + .1 and -ny * 1.42 - .1 <= y <= ny * 1.42 + .1: P.append(V((x, y, l * d)))
        for p in P: ball(p, .3, M_, seg=20)
        for i, p in enumerate(P):
            for q in P[i + 1:]:
                if (p - q).length < 1.5: rod(p, q, .1, B, seg=10)
        if li and l < layers - 1:
            s = cc * 3; n = 0
            for i in range(-6, 7):
                for j in range(-6, 7):
                    x = i * s * math.sqrt(3) / 2; y = (j + (i % 2) / 2) * s + cc / 2 + cc * .0 - cc * 1.5
                    if abs(x) <= nx * 1.23 - .4 and abs(y) <= ny * 1.42 - .4: ball((x, y, (l + .5) * d), .78, M(C["li"], .28, coat=.6), seg=36); mark("li", (x, y, (l + .5) * d))
    mark("top", (0, 0, (layers - 1) * d)); return (0, 0, (layers - 1) * d / 2)


def b1(n): paper(); c = graphite(False); camera(c, 80, 22, 11, 100, ortho=18.5); render(n, 900, 760)
def b2(n): paper(); c = graphite(True); camera((0, 0, 5.03), 80, 22, 11, 100, ortho=18.5); render(n, 900, 760)


def layered(keep=1.0, seed=2, nx=4, ny=3):
    c = Cell(2.85, 2.85, 14.2, ga=120); R3 = [(0, 0, 0), (2 / 3, 1 / 3, 1 / 3), (1 / 3, 2 / 3, 2 / 3)]; rnd = random.Random(seed)
    a_ = 2.85; X, Y = nx * a_, ny * a_; mats = [ATOM["Ni"][0], ATOM["Co"][0], ATOM["Mn"][0]]; ox = M(ATOM["O"][0], .3, coat=.45)
    def inside(p): return -X / 2 - .3 <= p[0] <= X / 2 + .3 and -Y / 2 - .3 <= p[1] <= Y / 2 + .3
    S = {"M": R3, "Li": [(x, y, z + .5) for x, y, z in R3], "O": [(x, y, z + w) for x, y, z in R3 for w in (.26, -.26)]}
    at = [(e, c.xyz(q) , q) for e, ps in S.items() for p in ps for i in range(-9, 10) for j in range(-9, 10) for k in (-1, 0, 1) for q in [(p[0] + i, p[1] + j, p[2] + k)]]
    O = [p for e, p, _ in at if e == "O"]
    ms = [p for e, p, _ in at if e == "M" and inside(p) and -.1 < p[2] < 14.2 * .7]
    for p in ms:
        near = [q for q in O if np.linalg.norm(q - p) < 2.25]
        if len(near) != 6: continue
        k = ((round(p[0] / a_ * 2) + round(p[1] / a_ * 1.1547) * 3) % 5); col = mats[0] if k < 3 else mats[1] if k == 3 else mats[2]
        hull(near, M(col, .35, alpha=.82, coat=.25), M(col, .5), er=.03)
        for q in near: ball(q, .27, ox, seg=16)
    lis = [p for e, p, _ in at if e == "Li" and inside(p) and .5 < p[2] < 14.2 * .62]
    for p in lis:
        if rnd.random() < keep: ball(p, .62, M(C["li"], .28, coat=.6), seg=32); mark("li", p)
    mark("m", ms[len(ms) // 2]); return (0, 0, 14.2 / 3)


def c1(n): paper(); c = layered(1.0); camera(c, 80, 22, 11, 100, ortho=18.5); render(n, 900, 760)
def c2(n): paper(); c = layered(.3); camera(c, 80, 22, 11, 100, ortho=18.5); render(n, 900, 760)


def sp(kind):
    def f(n): paper(); ball((0, 0, 0), 1, M(C[kind], .28, coat=.6), seg=64); camera((0, 0, 0), 12, 0, 8, 100, ortho=2.12); render(n, 160, 160)
    return f


if __name__ == "__main__": main({"sp_li": sp("li"), "sp_e": sp("e"), "sp_na": sp("na"), "f01_a": a, "f01_b1": b1, "f01_b2": b2, "f01_c1": c1, "f01_c2": c2})
