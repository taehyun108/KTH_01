from parts import *


def electrode(n, thick):
    """얇은 전극과 두꺼운 전극 — 리튬이 다니는 길이가 다르다"""
    paper(z=None, k=1.0); H = 2.0 if thick == 0 else 4.6; D = 2.6; box((0, 0, -.16), (6.2, D, .28), M("#e4e9ef", .3, metal=.8), r=.02)
    for i, (p, r) in enumerate(pack((-3.0, -D / 2, 0), (3.0, D / 2, H), .16, .52, 7000, .96, seed=21 + thick)): ncm(p, r, i)
    li = M(C["li"], .28, coat=.6); R = random.Random(5); xs = (-2.1, -.2, 1.7)
    for k, x in enumerate(xs):
        pts = [(x + math.sin(z * 2.1 + k) * .2, -D / 2 - .16, z) for z in [H + .75 - i * (H + .45) / 7 for i in range(8)]]; pipe(pts, .035, M("#2fa873", .5)); arrow(pts[-2], pts[-1], .035, M("#2fa873", .5), hl=.24, head=3); ball(pts[0], .19, li, seg=32); 
        if thick: ball(pts[3], .19, li, seg=32)
    mark("foil", (2.8, -D / 2, -.2)); mark("top", (2.9, -D / 2, H)); mark("li", (xs[0] + .1, -D / 2 - .16, H + .7)); camera((0, 0, 2.05), 40, 16, 10, 122, ortho=7.6); render(n, 760, 700)


if __name__ == "__main__": main({"f13_thin": lambda n: electrode(n, 0), "f13_thick": lambda n: electrode(n, 1)})
