from parts import *


def ssb(n):
    """전고체 — 리튬 금속 / 고체 전해질 / 양극 복합체"""
    paper(z=None, k=1.0); D, H = 3.0, 4.0; R = random.Random(5); box((-3.7, 0, 0), (.3, D, H + .3), M("#d98a56", .32, metal=.85), r=.03); box((3.9, 0, 0), (.3, D, H + .3), M("#e4e9ef", .3, metal=.8), r=.03); box((-3.0, 0, 0), (1.05, D, H), M("#cfd6de", .22, metal=.9), r=.04)
    cs = [M(c, .45, coat=.3) for c in ("#e8cf6a", "#dfc254", "#f0dc8a", "#d6b742")]; G = pack((-2.45, -D / 2, -H / 2), (-.55, D / 2, H / 2), .17, .42, 6000, .84, seed=7)
    for i, (p, r) in enumerate(G): box(p, (r * 1.85, r * 1.75, r * 1.8), cs[i % 4], r=r * .32, rot=[R.uniform(0, 90) for _ in range(3)], seg=3)
    P = pack((-.5, -D / 2, -H / 2), (3.7, D / 2, H / 2), .3, .62, 2500, 1.06, seed=8)
    for i, (p, r) in enumerate(P): ncm(p, r, i)
    k = 0
    for i in range(5200):
        r = R.uniform(.1, .24); p = V((R.uniform(-.45, 3.65), R.uniform(-D / 2 + .1, D / 2), R.uniform(-H / 2 + .1, H / 2 - .1)))
        if all((p - q).length > (r + s) * .96 for q, s in P): P.append((p, r)); box(p, (r * 1.8,) * 3, cs[k % 4], r=r * .3, rot=[R.uniform(0, 90) for _ in range(3)], seg=2); k += 1
    for x, z in ((-1.9, 1.2), (-1.0, .2), (.4, -.8), (-1.5, -1.3), (1.7, .9)): ball((x, -D / 2 - .22, z), .17, M(C["li"], .28, coat=.6), seg=32)
    mark("li", (-3.0, -D / 2, -1.8)); mark("se", (-1.5, -D / 2, -1.9)); mark("ca", (1.8, -D / 2, -1.9)); camera((.1, 0, 0), 40, 14, 13, 122, ortho=9.6); render(n, 1000, 640)


def liq(n):
    paper(z=None, k=1.0); D, H = 3.0, 4.0; box((-4.15, 0, 0), (.3, D, H + .3), M("#d98a56", .32, metal=.85), r=.03); box((4.15, 0, 0), (.3, D, H + .3), M("#e4e9ef", .3, metal=.8), r=.03)
    for i, (p, r) in enumerate(pack((-4.0, -D / 2, -H / 2), (-.8, D / 2, H / 2), .24, .58, 5000, .8, seed=4)): flake(p, r, i)
    for i, (p, r) in enumerate(pack((.8, -D / 2, -H / 2), (4.0, D / 2, H / 2), .17, .62, 7000, .97, seed=8)): ncm(p, r, i)
    porous((-.38, -D / 2, -H / 2 - .1), (.38, D / 2, H / 2 + .1)); box((0, D / 2 + .06, 0), (8.0, .08, H), M("#c4ebf3", .3, emit=.15), r=.01); box((0, 0, -H / 2 - .03), (8.0, D, .05), M("#c4ebf3", .3, emit=.15), r=.01)
    for x, z in ((-.75, 1.2), (.05, .2), (.8, -.8), (-.6, -1.3)): ball((x, -D / 2 - .22, z), .17, M(C["li"], .28, coat=.6), seg=32)
    mark("an", (-2.6, -D / 2, -1.8)); mark("sep", (0, -D / 2, -2.0)); mark("ca", (2.6, -D / 2, -1.8)); mark("el", (-.62, D / 2, 1.6)); camera((.0, 0, 0), 40, 14, 13, 122, ortho=9.6); render(n, 1000, 640)


def contact(n, wet):
    """닿는 면 — 액체는 다 적시고, 고체는 점으로만 닿는다"""
    paper(z=None, k=1.0); b = bumpy("#5d6b84", .5, 5.5, .6, "voronoi", dark="#39445a")
    for x, y, z, r in ((-1.9, 0, -1.0, 1.0), (.15, .1, -1.05, 1.02), (2.1, 0, -.95, .98), (-.9, .2, .7, .98), (1.15, .15, .72, 1.0)): ball((x, y, z), r, b, seg=72)
    if wet: box((.1, 0, -.1), (6.4, 2.7, 4.6), M("#8fdcee", .06, coat=1, alpha=.3), r=.2)
    else:
        cs = [M(c, .45, coat=.3) for c in ("#e8cf6a", "#dfc254", "#f0dc8a")]; R = random.Random(4)
        for i, (x, z, w, h, a) in enumerate(((-1.0, -2.35, 1.5, .8, 6), (1.05, -2.35, 1.6, .8, -8), (-2.95, .5, 1.1, 1.3, 14), (3.2, .5, 1.1, 1.3, -12), (.12, 2.05, 1.7, .9, 8), (-2.0, 2.05, 1.3, .9, -10), (2.3, 2.05, 1.4, .9, 6), (-3.0, -1.5, .9, 1.0, -8), (3.25, -1.4, .9, 1.0, 10))): box((x, -.1, z), (w, 1.7, h), cs[i % 3], r=.1, rot=(0, a, 0))
        d = M("#d8453b", .4, emit=.6); [ball((x, -.98, z), .1, d, seg=16) for x, z in ((-1.42, -1.93), (.72, -1.95), (1.6, -1.94), (-2.48, .9), (2.7, .95), (-.4, 1.62), (.7, 1.62))]
    camera((.1, 0, -.12), 40, 0, 6, 120, ortho=7.2); render(n, 760, 560)


if __name__ == "__main__": main({"f15_liq": liq, "f15_ssb": ssb, "f15_wet": lambda n: contact(n, True), "f15_dry": lambda n: contact(n, False)})
