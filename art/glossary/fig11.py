from crystal import *
from cast import C
from plant import base, iso, tank, STEEL, GLASS, G1, G2, DK, W, glow, rocks
import fig01


def scap(n, on):
    """슈퍼커패시터 — 구멍투성이 활성탄 겉에 이온이 달라붙는다"""
    paper(); R = random.Random(6); c = [M(x, .5, coat=.2) for x in ("#3a3f47", "#474d57", "#2f343b")]
    for sx in (-1, 1):
        pores = [(V((sx * R.uniform(3.6, 7.6), R.uniform(-3, 3), R.uniform(-5, 5))), R.uniform(1.2, 1.75)) for _ in range(9)] + [(V((sx * x, -3.2, z)), 1.5) for x, z in ((3.8, 2.7), (6.1, .2), (4.3, -2.9), (7.0, 4.0), (7.2, -4.2))]; S = []
        for i in range(3600):
            p = V((sx * R.uniform(2.7, 8.6), R.uniform(-3.2, 3.0), R.uniform(-5.6, 5.6)))
            if all((p - q).length > r for q, r in pores) and all((p - q).length > .62 for q in S[-520:]): S.append(p)
        for i, p in enumerate(S): ball(p, .46, c[i % 3], seg=12)
        kind = (C["li"], "#b07be0")[0 if sx < 0 else 1]; m = M(kind, .28, coat=.6)
        if on:
            for q, r in pores[-5:]:
                for k in range(7): a = k * .9 + r; p = q + V((math.cos(a) * (r - .42), -.35, math.sin(a) * (r - .42))); ball(p, .4, m, seg=24)
            for k in range(8): ball((sx * 2.25, -2.6 + R.uniform(-.3, .3), -4.6 + k * 1.3), .4, m, seg=24)
    if not on:
        for i in range(34): p = (R.uniform(-1.9, 1.9), R.uniform(-3, 1), R.uniform(-5.2, 5.2)); ball(p, .4, M(C["li"] if i % 2 else "#b07be0", .28, coat=.6), seg=24)
    box((0, 1.4, 0), (.24, 3.2, 11.4), M("#f4f6f8", .7), r=.04); [box((sx * 8.95, -.1, 0), (.4, 6.4, 11.6), M("#dfe5ec", .3, metal=.75), r=.05) for sx in (-1, 1)]
    camera((0, 0, 0), 80, 0, 8, 100, ortho=20.2); render(n, 1000, 660)


def hydro(n):
    paper(); base(2.8); g, r = M("#a9d8a2", .9), M("#b9a98f", .9); mesh([(-2.4, -1.2, .02), (.2, -1.2, .02), (.2, 1.7, .02), (-2.4, 1.7, .02), (-2.3, -1.0, 2.0), (-.9, -1.0, 2.0), (-.9, 1.5, 2.0), (-2.3, 1.5, 2.0)], [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], g)
    cyl((-1.6, .25, 2.05), .72, .14, r, bevel=.03); cyl((-1.6, .25, 2.1), .62, .1, M("#5fb9d6", .08, coat=1), bevel=0); pipe([(-.95, 0, 1.95), (-.4, -.1, 1.2), (.3, -.2, .5), (.8, -.2, .42)], .1, M("#e9edf2", .3, metal=.4)); box((1.0, -.2, .42), (.75, .8, .72), M(W, .4, coat=.3), r=.05); cyl((2.0, -.3, .06), .78, .1, M("#5fb9d6", .08, coat=1), bevel=0); iso(n, z=1.05, o=6.4)


def caes(n):
    paper(); base(2.7); box((0, 0, .75), (4.0, 2.2, 1.3), M("#c9b79a", .9), r=.12); cyl((-.2, -1.12, .72), .82, .1, M("#8a7a62", .9), rot=(90, 0, 0), bevel=0); cyl((-.2, -1.16, .72), .74, .1, M("#4a4236", .9), rot=(90, 0, 0), bevel=0); [ball((-.2 + math.cos(a) * d, -1.24, .72 + math.sin(a) * d), .09, M("#bfe3ee", .2, coat=.8), seg=14) for a, d in ((k * 2.4, .1 + .045 * k) for k in range(13))]
    box((1.2, .1, 1.75), (1.1, .9, .7), M(W, .4, coat=.3), r=.06); cyl((-.2, 0, 1.75), .16, .8, STEEL(), bevel=.02); pipe([(-.2, 0, 2.1), (.1, 0, 2.35), (.7, .05, 2.2), (.95, .1, 1.95)], .1, STEEL()); iso(n, z=1.2, o=6.4)


def fly(n):
    paper(); base(); cyl((0, .1, 1.15), 1.35, .62, M("#c3ccd6", .2, metal=.85), bevel=.08, seg=96); cyl((0, .1, 1.5), 1.05, .08, M("#aab4c0", .3, metal=.7), bevel=.02, seg=96); cyl((0, .1, 1.15), .16, 2.2, STEEL(), bevel=.03); cyl((0, .1, .3), .6, .5, M("#4a78e8", .35, coat=.4), bevel=.05); cyl((0, .1, 2.2), .3, .24, M(DK, .4), bevel=.04)
    arrow((-1.75, -.7, 1.15), (.9, -1.55, 1.15), .055, M("#d8453b", .5), hl=.32, head=2.5, mid=(-.75, -2.1, 1.15)); iso(n, z=1.05, o=5.8)


def heat(n):
    paper(); base(2.6)
    for x, c, k in ((-1.05, "#ff8a3c", 1.6), (1.1, "#8fb8e8", 0)): cyl((x, .1, .98), .9, 1.8, M(c, .5, emit=k * .35), bevel=.08); cyl((x, .1, 1.98), .92, .3, M("#dfe5ec", .3, metal=.5), r2=.3, bevel=.02); [pipe([(x + math.cos(a) * .92, .1 + math.sin(a) * .92, z) for a in (2 * math.pi * i / 18 for i in range(18))], .03, STEEL(), cyclic=True) for z in (.5, 1.4)]
    pipe([(-.3, -.5, .5), (0, -.7, .5), (.35, -.5, .5)], .08, STEEL()); iso(n, z=1.05, o=6.2)


def h2(n):
    paper(); base(2.6); 
    for y in (-.75, .1, .95): cyl((.45, y, .62), .4, 2.6, M("#f4f7fa", .3, coat=.6), rot=(0, 90, 0), bevel=.16); cyl((.45, y, .62), .41, .3, M("#4fa8e0", .4), rot=(0, 90, 0), bevel=.01); cyl((-.95, y, .62), .1, .2, STEEL(), rot=(0, 90, 0), bevel=.02)
    box((-1.75, .1, .75), (.7, 1.6, 1.3), M(W, .4, coat=.3), r=.06); [pipe([(-1.4, y, 1.0), (-1.15, y, .9), (-1.0, y, .62)], .05, STEEL()) for y in (-.75, .1, .95)]
    for x, z in ((.2, 1.75), (1.0, 2.1)): [ball((x + s * .16, -.2, z), .2, M("#4fa8e0", .2, coat=.8), seg=24) for s in (-1, 1)]
    iso(n, z=1.0, o=6.2)


if __name__ == "__main__": main({"f11_s0": lambda n: scap(n, 0), "f11_s1": lambda n: scap(n, 1), "f11_hyd": hydro, "f11_caes": caes, "f11_fly": fly, "f11_heat": heat, "f11_h2": h2})
