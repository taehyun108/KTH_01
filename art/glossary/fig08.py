from cells import *
from plant import STEEL, G1, G2, DK, W
BLUE, CU = "#3f6fd8", "#d98a56"


def pcell(p, s=(.5, 1.5, 1.05), col="#c9d2dc", term=True):
    """각형 셀 하나"""
    x, y, z = p; w, d, h = s; box((x, y, z), s, M(col, .28, metal=.65), r=.03); box((x, y, z - h * .04), (w * 1.015, d * .96, h * .82), M(BLUE, .4, coat=.4), r=.02)
    if term: [box((x, y + t * d * .32, z + h / 2 + .03), (w * .55, d * .15, .07), M(c, .3, metal=.7), r=.01) for t, c in ((-1, "#eef2f6"), (1, CU))]


def module(p, n=8, s=(.3, 1.5, .95), bus=True, wires=True):
    x0, y0, z0 = p; w, d, h = s; L = n * (w + .03)
    for i in range(n): pcell((x0 - L / 2 + (i + .5) * (w + .03), y0, z0), s, term=False)
    for sx in (-1, 1): box((x0 + sx * (L / 2 + .07), y0, z0), (.1, d + .1, h + .06), M("#aab4c0", .35, metal=.5), r=.02)
    for sy in (-1, 1): box((x0, y0 + sy * (d / 2 + .05), z0 - h * .3), (L + .1, .05, .16), M("#aab4c0", .35, metal=.5), r=.01)
    if bus:
        for i in range(n - 1): box((x0 - L / 2 + (i + 1) * (w + .03), y0 + (.32 if i % 2 else -.32) * d, z0 + h / 2 + .05), (w * 1.35, d * .16, .06), M(CU, .28, metal=.75), r=.01)
    if wires: pipe([(x0 - L / 2, y0, z0 + h / 2 + .06), (x0, y0 + .04, z0 + h / 2 + .08), (x0 + L / 2, y0, z0 + h / 2 + .06)], .022, M("#e6b422", .4))


def cell_(n): paper(z=-1.3, k=1.02); pcell((0, 0, 0), (.95, 3.2, 2.2)); camera((0, 0, .1), 40, -38, 22, 110, ortho=5.6); render(n, 620, 520)
def mod_(n): paper(z=-.85, k=1.02); module((0, 0, 0), 12, (.36, 2.2, 1.4)); camera((0, 0, .05), 40, -34, 26, 110, ortho=6.8); render(n, 620, 520)


def tray(L, D, z, h=.55, col="#7b8794"):
    m = M(col, .35, metal=.55); box((0, 0, z), (L, D, .12), m, r=.03)
    for s in (-1, 1): box((s * (L / 2 - .06), 0, z + h / 2), (.12, D, h), m, r=.03); box((0, s * (D / 2 - .06), z + h / 2), (L, .12, h), m, r=.03)


def pack_(n):
    paper(z=-.5, k=1.02); tray(8.2, 5.2, -.4, .8)
    for i in range(3):
        for j in range(2): module((-2.45 + i * 2.3, -1.12 + j * 2.26, .12), 6, (.28, 1.85, .62), wires=False)
    box((3.55, 0, .05), (.75, 3.9, .5), M("#2f9d6e", .4, coat=.4), r=.05); [box((3.55, -1.3 + k * .65, .34), (.4, .36, .1), M(DK, .4), r=.03) for k in range(5)]
    camera((0, 0, -.1), 40, -32, 34, 110, ortho=10.4); render(n, 620, 520)


def ctp_(n):
    paper(z=-.5, k=1.02); tray(8.2, 5.2, -.4, .8)
    for i in range(21): pcell((-3.62 + i * .325, 0, .12), (.28, 4.6, .66), term=False); [box((-3.62 + i * .325, t * 2.0, .48), (.16, .24, .05), M(c, .3, metal=.7), r=.01) for t, c in ((-1, "#eef2f6"), (1, CU))]
    box((3.62, 0, .05), (.6, 3.9, .5), M("#2f9d6e", .4, coat=.4), r=.05); [box((3.62, -1.3 + k * .65, .34), (.34, .36, .1), M(DK, .4), r=.03) for k in range(5)]
    camera((0, 0, -.1), 40, -32, 34, 110, ortho=10.4); render(n, 620, 520)


def exploded(n, open_=True):
    paper(k=1.0); g = 1.0 if open_ else 0; L, D = 8.6, 5.0
    z = {k: a + g * b for k, a, b in (("tray", 0, -3.35), ("cool", .16, -2.05), ("mod", .78, -.35), ("bms", 1.42, 1.75), ("lid", 1.75, 3.35))}
    tray(L, D, z["tray"], 1.05, "#7b8794"); mark("tray", (-4.3, -2.5, z["tray"] + .3)); pts = [(-4.2, -2.4), (4.2, -2.4), (4.2, 2.4), (-4.2, 2.4)]; [rod((*a, z["tray"] + 1.07), (*b, z["tray"] + 1.07), .055, M("#20252d", .5), caps=True) for a, b in zip(pts, pts[1:] + pts[:1])]; mark("gasket", (-1.6, -2.4, z["tray"] + 1.07))
    box((-.45, 0, z["cool"]), (6.9, 4.3, .14), M("#cfe3ee", .25, metal=.5), r=.04); [pipe([(-3.7, -1.7 + k * .68, z["cool"] + .08), (2.8, -1.7 + k * .68, z["cool"] + .08)], .07, M("#4fa8e0", .15, coat=1)) for k in range(6)]; mark("cool", (-1.0, -1.72, z["cool"] + .1))
    for sy in (-1, 1): pipe([(3.0, sy * .5, z["cool"] + .02), (3.5, sy * .5, z["cool"]), (3.95, sy * .5, z["cool"])], .11, M("#4fa8e0" if sy < 0 else "#ff8a5c", .3, coat=.5))
    for i in range(3):
        for j in range(2):
            c = (-2.75 + i * 2.32, -1.1 + j * 2.2, z["mod"]); module(c, 6, (.29, 1.85, .82))
            if j == 0 and i < 2: box((c[0] + 1.16, 0, z["mod"] + .02), (.07, 4.2, 1.12), M("#f4ead2", .7), r=.02)
    mark("mod", (-3.4, -2.05, z["mod"] - .1)); mark("bus", (-2.6, -1.7, z["mod"] + .47)); mark("fire", (.72, -2.1, z["mod"] + .4)); mark("wire", (-.1, -1.08, z["mod"] + .5)); mark("pad", (1.9, -2.03, z["mod"] + .1))
    box((3.3, 0, z["mod"] - .1), (1.05, 3.9, .7), M("#e9edf2", .4, coat=.3), r=.06); [cyl((3.3, y, z["mod"] + .33), .24, .26, M(c, .4, coat=.4), bevel=.04) for y, c in ((-1.3, "#ff8a3c"), (-.6, "#ff8a3c"), (.5, "#3d4653"), (1.2, "#3d4653"))]; mark("fuse", (3.3, -1.3, z["mod"] + .45)); mark("relay", (3.3, 1.2, z["mod"] + .45))
    box((-1.2, 0, z["bms"]), (3.0, 1.9, .12), M("#2f9d6e", .4, coat=.4), r=.04); R = random.Random(3); [box((-1.2 + R.uniform(-1.25, 1.25), R.uniform(-.75, .75), z["bms"] + .12), (R.uniform(.2, .5), R.uniform(.18, .36), .14), M(R.choice([DK, "#20252d", "#56616e"]), .35, coat=.4), r=.02) for _ in range(16)]; mark("bms", (-2.6, -.85, z["bms"] + .06))
    m = M("#d9e0e7", .3, metal=.35); 
    if open_: box((0, 0, z["lid"]), (L, D, .13), m, r=.05); [box((x, 0, z["lid"] + .1), (.12, D * .86, .09), m, r=.03) for x in (-3.2, -1.6, 0, 1.6)]; cyl((3.35, -1.5, z["lid"] + .13), .3, .16, M("#ff8a5c", .4, coat=.4), bevel=.04); mark("vent", (3.35, -1.5, z["lid"] + .22)); mark("lid", (-4.2, -2.4, z["lid"]))
    camera((0, 0, .68 if open_ else .55), 60, -30, 27, 110, ortho=12.7); render(n, 1300, 1240 if open_ else 760)


if __name__ == "__main__": main({"f08_cell": cell_, "f08_mod": mod_, "f08_pack": pack_, "f08_ctp": ctp_, "f08_ex": exploded})
