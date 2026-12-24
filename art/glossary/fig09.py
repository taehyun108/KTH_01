from props import *
from parts import paper as _p


def plain(n, f, tgt=(0, 0, 1), o=6.0, az=-32, el=20): paper(z=0, k=1.02); f(); camera(tgt, 40, az, el, 110, ortho=o); render(n, 620, 500)


def ev(col, long=True):
    m, g_ = M(col, .22, coat=1), M("#26323d", .08, coat=1); L = 4.2 if long else 3.5
    prof = [(-L / 2, .42), (-L / 2 - .02, .78), (-L / 2 + .35, .98), (-L * .22, 1.08), (-L * .06, 1.5), (L * .16, 1.56), (L * .34, 1.18), (L / 2 - .1, 1.02), (L / 2, .74), (L / 2 - .03, .42)]
    if not long: prof = [(-L / 2, .42), (-L / 2 - .02, .8), (-L / 2 + .2, 1.05), (-L * .3, 1.12), (-L * .16, 1.62), (L * .28, 1.68), (L / 2 - .12, 1.2), (L / 2, .8), (L / 2 - .02, .42)]
    extrude(prof, 1.7, m, (0, 0, 0), bevel=.14); w = [(-L * .2, 1.12), (-L * .055, 1.44), (L * .15, 1.48), (L * .29, 1.16)] if long else [(-L * .26, 1.16), (-L * .14, 1.55), (L * .25, 1.6), (L * .36, 1.2)]; extrude(w, 1.74, g_, (0, 0, 0), bevel=.03)
    for x in (-L * .3, L * .3):
        for y in (-.78, .78): cyl((x, y, .36), .36, .24, M("#23272d", .6), rot=(90, 0, 0), bevel=.05); cyl((x, y * 1.12, .36), .22, .08, M("#cfd7df", .3, metal=.7), rot=(90, 0, 0), bevel=.02)
    box((0, 0, .34), (L * .5, 1.5, .16), M("#4a78e8", .3, coat=.5), r=.04)


def ess():
    for i, (x, y) in enumerate(((-.9, .9), (.9, -.7))): essbox((x, y, 0), 0, .82, faceon=False)


def uav(): drone((0, 0, 1.35), 24, 1.25, col="#5b6675", cargo=False, faceon=False)


def it():
    with group((-.75, .3, 0), (0, 0, 14)):
        box((0, 0, .06), (2.6, 1.8, .12), M("#c9d2dc", .28, metal=.6), r=.04); box((0, -.05, .13), (2.2, .95, .02), M("#3d4653", .6), r=.01)
        with group((0, .9, .1), (-16, 0, 0)): box((0, 0, .85), (2.6, .08, 1.7), M("#c9d2dc", .28, metal=.6), r=.03); box((0, -.05, .87), (2.42, .02, 1.5), M("#4a78e8", .2, coat=.8, emit=.25), r=.01)
    with group((1.55, -.6, 0), (0, 0, -18)): box((0, 0, .62), (.72, .1, 1.35), M("#20252d", .3, coat=.6), r=.05); box((0, -.06, .64), (.64, .01, 1.22), M("#8fd0f0", .2, coat=.8, emit=.3), r=0)


def robot():
    m, d = M("#f4f7fa", .3, coat=.6), M("#3d4653", .4); box((0, 0, 1.55), (1.0, .7, 1.1), m, r=.22); ball((0, 0, 2.55), .42, m, (1, 1, .95)); box((0, -.34, 2.57), (.62, .2, .32), M("#1d2a36", .12, coat=1), r=.1); [ball((sx * .14, -.46, 2.58), .05, M("#6ff0ff", .3, emit=3), seg=12) for sx in (-1, 1)]
    for sx in (-1, 1): pipe([(sx * .58, 0, 1.9), (sx * .82, -.05, 1.45), (sx * .74, -.35, 1.05)], .13, d); ball((sx * .74, -.35, 1.02), .17, m); pipe([(sx * .26, 0, 1.0), (sx * .3, -.04, .6), (sx * .3, 0, .2)], .15, d); box((sx * .3, -.1, .12), (.34, .6, .22), m, r=.08)
    box((0, .42, 1.6), (.7, .2, .7), M("#4a78e8", .35, coat=.5), r=.06)


if __name__ == "__main__": main({"f09_ev": lambda n: plain(n, lambda: ev("#3558c9"), (0, 0, .85), 5.6), "f09_ev2": lambda n: plain(n, lambda: ev("#f2a13a", False), (0, 0, .85), 5.0), "f09_ess": lambda n: plain(n, ess, (0, 0, 1.0), 6.4), "f09_uav": lambda n: plain(n, uav, (0, 0, 1.2), 5.4), "f09_it": lambda n: plain(n, it, (.0, .1, .85), 5.9), "f09_bot": lambda n: plain(n, robot, (0, 0, 1.5), 4.6)})
