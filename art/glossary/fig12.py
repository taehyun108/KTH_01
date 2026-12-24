from parts import *
from cells import *
from plant import base, iso, STEEL, G1


def sem(n):
    """SEM 사진처럼 그린 양극재 가루"""
    s = bpy.context.scene; world("#ffffff", .32); light((-5, -4, 12), (0, 0, 0), 900, 3); light((6, 2, 9), (0, 0, 0), 300, 4); import fig02; R = random.Random(9); m = bumpy("#a9adb2", .55, 7.5, 1.0, "voronoi", dark="#6f747a")
    mesh([(-20, -20, -1.6), (20, -20, -1.6), (20, 20, -1.6), (-20, 20, -1.6)], [(0, 1, 2, 3)], M("#4c5056", .9)); P = []
    for i in range(5200):
        r = R.uniform(.45, 1.55) if i > 60 else R.uniform(1.25, 1.75); p = V((R.uniform(-6.5, 6.5), R.uniform(-5, 5), -1.6 + r))
        if all((p - q).length > (r + t) * .93 for q, t in P): P.append((p, r))
    for i, (p, r) in enumerate(P): ball(p, r, m, rot=[R.uniform(0, 360) for _ in range(3)], seg=64)
    camera((0, 0, -.6), 40, 0, 74, 120, ortho=9.0); render(n, 760, 640)


def nail(n):
    paper(); base(); box((0, .1, .95), (2.7, .75, 1.75), M("#c9d2dc", .28, metal=.65), r=.05); box((0, -.29, .92), (2.5, .02, 1.4), M("#4a78e8", .4, coat=.4), r=.01); [box((sx * .8, .1, 1.9), (.42, .4, .14), M(c, .3, metal=.7), r=.02) for sx, c in ((-1, "#eef2f6"), (1, "#d98a56"))]
    cyl((.1, -1.15, 1.0), .1, 1.7, STEEL(), r2=.1, rot=(90, 0, 0), bevel=0); cyl((.1, -2.05, 1.0), .26, .1, STEEL(), rot=(90, 0, 0), bevel=.03); [ball((.1 + math.cos(a) * .3, -.36, 1.0 + math.sin(a) * .3), .06, M("#ffab4d", .3, emit=4), seg=12) for a in (2 * math.pi * i / 7 for i in range(7))]
    for x, z, r in ((-.15, 2.25, .2), (.2, 2.6, .27), (-.1, 3.0, .22)): ball((x, .1, z), r, M("#b9c0c8", .9), seg=24)
    iso(n, z=1.35, o=6.0)


if __name__ == "__main__": main({"f12_sem": sem, "f12_nail": nail})
