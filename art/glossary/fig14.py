from parts import *
from fig04 import needle, METAL


def dend(n, st):
    """덴드라이트가 분리막을 뚫는 과정 — 0 정상, 1 쌓이기 시작, 2 관통"""
    paper(z=None, k=1.0); D, H = 2.6, 4.2; R = random.Random(3); box((-4.3, 0, 0), (.3, D, H + .2), M("#d98a56", .32, metal=.85), r=.03); box((4.3, 0, 0), (.3, D, H + .2), M("#e4e9ef", .3, metal=.8), r=.03)
    for i, (p, r) in enumerate(pack((-4.15, -D / 2, -H / 2), (-1.35, D / 2, H / 2), .22, .55, 5000, .82, seed=4)): flake(p, r, i)
    for i, (p, r) in enumerate(pack((1.35, -D / 2, -H / 2), (4.15, D / 2, H / 2), .17, .6, 6000, .97, seed=8)): ncm(p, r, i)
    porous((.1, -D / 2, -H / 2 - .1), (.72, D / 2, H / 2 + .1), n=4); box((0, D / 2 + .06, 0), (8.4, .08, H), M("#c4ebf3" if st < 2 else "#f8dccb", .3, emit=.15), r=.01)
    if st == 0:
        for x, z in ((-1.0, 1.4), (-.6, .3), (1.05, -.3), (-.9, -1.1), (1.0, 1.0), (.4, -1.6)): ball((x, -D / 2 - .2, z), .17, M(C["li"], .28, coat=.6), seg=32)
    if st >= 1:
        for i in range(22): ball((-1.32 + R.uniform(-.1, .2), R.uniform(-D / 2, .6), R.uniform(-H / 2 + .2, H / 2 - .2)), R.uniform(.14, .26), METAL(), (.7, 1, 1), seg=24)
        for i, (y, z, L) in enumerate(((-1.25, 1.1, 1.0), (-1.3, -.2, 1.35), (-1.2, -1.3, .9), (-.6, .5, 1.0)) if st == 1 else ((-1.25, 1.2, 1.3), (-1.36, -.1, 3.1), (-1.2, -1.35, 1.2), (-.6, .6, 1.3))): needle((-1.25, y, z), (1, -.02, R.uniform(-.08, .08)), L, .15, i + 2)
    if st == 2: ball((1.75, -1.42, -.12), .24, M("#fff0b0", .3, emit=7)); [rod((1.75 + math.cos(a) * .34, -1.5, -.12 + math.sin(a) * .34), (1.75 + math.cos(a) * .62, -1.5, -.12 + math.sin(a) * .62), .03, M("#ff8a3c", .4, emit=3), caps=True) for a in (2 * math.pi * i / 9 for i in range(9))]
    mark("an", (-2.8, -D / 2, -1.9)); mark("sep", (.4, -D / 2, -2.0)); mark("ca", (2.8, -D / 2, -1.9)); camera((0, 0, 0), 40, 12, 10, 122, ortho=9.8); render(n, 1000, 620)


if __name__ == "__main__": main({f"f14_d{i}": (lambda i: lambda n: dend(n, i))(i) for i in range(3)})
