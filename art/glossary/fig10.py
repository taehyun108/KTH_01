from cells import *
from crystal import *
from plant import STEEL, GLASS, G1, G2, DK, W
from parts import porous, pack, flake, ncm
import fig01


def vrfb(n, st):
    paper(z=-.05, k=1.0); pos, neg = (("#f2c62e", "#7a55c7"), ("#3f86d8", "#3fae7a"))[st]
    for sx, c in ((-1, neg), (1, pos)):
        x = sx * 3.4; cyl((x, 0, 1.75), 1.35, 3.3, GLASS(), bevel=.12, seg=96); cyl((x, 0, 1.42), 1.3, 2.6, M(c, .14, coat=.7, alpha=.86), bevel=.1, seg=96); cyl((x, 0, 3.46), 1.4, .14, M(W, .35), bevel=.05); cyl((x, 0, .07), 1.45, .14, M(G1, .4), bevel=.04)
        m = M(c, .3, coat=.5); pipe([(sx * 2.2, -.5, .5), (sx * 1.75, -.62, .5), (sx * 1.35, -.62, .62), (sx * .7, -.45, .75)], .11, m); cyl((sx * 1.55, -.62, .5), .3, .42, M("#4a5260", .35, coat=.4), rot=(90, 0, 0), bevel=.05); pipe([(sx * .7, -.2, 2.75), (sx * 1.0, -.2, 3.5), (sx * 2.2, -.1, 4.0), (sx * 3.3, 0, 3.9), (sx * 3.4, 0, 3.3)], .11, m)
        mark("tn" if sx < 0 else "tp", (x, -1.3, 1.6)); mark("pn" if sx < 0 else "pp", (sx * 1.55, -.85, .5))
    for i in range(9): z = .55 + i * .27; box((0, 0, z), (1.7, 1.5, .1), M("#3a3f47", .5), r=.02); (box((0, 0, z + .13), (1.55, 1.36, .12), M(neg if i % 2 else pos, .3, coat=.4, alpha=.95), r=.02) if i < 8 else None)
    [box((0, 0, z), (1.95, 1.75, .16), M(G2, .35, metal=.5), r=.03) for z in (.38, 2.86)]; mark("stack", (.3, -.8, 1.9)); camera((0, 0, 1.95), 50, 0, 13, 110, ortho=10.6); render(n, 1100, 620)


def leadacid(n, st):
    paper(z=-.02, k=1.02); cyl((0, 0, 0), .01, .01, M(W)); 
    box((0, .95, 1.5), (4.6, .08, 3.0), M("#8b95a1", .5), r=.02); box((0, 0, .04), (4.6, 1.95, .1), M("#8b95a1", .5), r=.02); [box((sx * 2.3, 0, 1.5), (.09, 1.95, 3.0), M("#8b95a1", .5), r=.02) for sx in (-1, 1)]
    box((0, .0, 1.3), (4.45, 1.8, 2.45), M("#d9eef2" if st == 0 else "#eef6f8", .08, coat=.6, alpha=.32), r=.02); R = random.Random(4)
    for i in range(6):
        x = -1.85 + i * .74; k = i % 2; c = "#9aa3ad" if k == 0 else "#5b3a2a"; box((x, .02, 1.45), (.26, 1.5, 2.2), bumpy(c, .6, 14, .3), r=.03); box((x, .5 if k else -.3, 2.75), (.16, .3, .5), M("#9aa3ad", .35, metal=.6), r=.02)
        if st: [box((x + s * .15, -.72 + R.random() * 1.45, .45 + R.random() * 2.0), (.09, .13, .13), M("#ffffff", .4, coat=.3), r=.015, rot=[R.uniform(0, 90) for _ in range(3)]) for s in (-1, 1) for _ in range(34)]; [box((x + R.uniform(-.12, .12), -.76, .42 + R.random() * 2.05), (.12, .06, .12), M("#ffffff", .4, coat=.3), r=.015, rot=[R.uniform(0, 90) for _ in range(3)]) for _ in range(20)]
    for i in range(5): box((-1.48 + i * .74, .02, 1.45), (.05, 1.6, 2.4), M("#f6f0d8", .7, alpha=.95), r=.01)
    box((-.35, -.3, 3.0), (3.5, .3, .14), M("#9aa3ad", .35, metal=.6), r=.03); box((.4, .5, 3.0), (3.5, .3, .14), M("#9aa3ad", .35, metal=.6), r=.03); cyl((-2.0, -.3, 3.3), .2, .5, M("#4a78e8", .35, metal=.3), bevel=.04); cyl((2.05, .5, 3.3), .2, .5, M("#e0483d", .35, metal=.3), bevel=.04)
    mark("pb", (-1.85, -.75, 1.0)); mark("pbo2", (-1.11, -.75, 1.0)); mark("acid", (1.95, -.8, .5)); mark("neg", (-2.0, -.3, 3.5)); mark("pos", (2.05, .5, 3.5)); camera((0, 0, 1.75), 50, 20, 15, 110, ortho=6.6); render(n, 820, 760)


def lani5(n, st):
    """LaNi5 — 수소를 머금는 합금(P6/mmm, a 5.02, c 3.98 Å)"""
    paper(); a, c = (5.02, 3.98) if st else (5.40, 4.29); cl = Cell(a, a, c, ga=120); S = {"La": [(0, 0, 0)], "Ni": [(1 / 3, 2 / 3, 0), (2 / 3, 1 / 3, 0), (.5, 0, .5), (0, .5, .5), (.5, .5, .5)]}; at = fill(cl, S, (0, 0, 0), (2, 2, 3)); R = random.Random(2); mid = np.mean([p for _, p, _ in at], axis=0)
    for e, p, _ in at: ball(p, .98 if e == "La" else .62, M("#7fb8a4" if e == "La" else "#aeb8c2", .28, metal=.15, coat=.45), seg=32)
    Ni = [p for e, p, _ in at if e == "Ni"]
    for i, p in enumerate(Ni):
        for q in Ni[i + 1:]:
            if np.linalg.norm(p - q) < 2.75: rod(p, q, .07, M("#c9d1d9", .4), seg=8)
    if not st:
        H = []
        for i in range(2):
            for j in range(2):
                for k in range(3):
                    for f in ((.46, .92, .11), (.14, .57, .46), (.92, .46, .11), (.57, .14, .46), (.46, .54, .89), (.86, .43, .54)): H.append(cl.xyz((i + f[0], j + f[1], k + f[2])))
        for p in H: ball(p, .46, M("#ff8fa6", .25, coat=.7), seg=20)
    camera(tuple(mid), 80, 20, 14, 100, ortho=20.5); render(n, 760, 720)


def sodium(n):
    """나트륨이온 셀 단면 — 양쪽 모두 알루미늄 박"""
    paper(z=None, k=1.0); D, H = 3.0, 4.0; al = M("#e4e9ef", .3, metal=.8); box((-5.15, 0, 0), (.3, D, H + .3), al, r=.03); box((5.15, 0, 0), (.3, D, H + .3), al, r=.03); R = random.Random(3)
    for i, (p, r) in enumerate(pack((-5.0, -D / 2, -H / 2), (-.95, D / 2, H / 2), .22, .58, 6000, .86, seed=14)):
        bm = bmesh.new(); [bm.verts.new(V((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1))).normalized() * r * R.uniform(.85, 1.12)) for _ in range(16)]; bmesh.ops.convex_hull(bm, input=bm.verts[:]); me = bpy.data.meshes.new("h"); bm.to_mesh(me); bm.free(); me.materials.append(M(("#3a3f47", "#474d57", "#2f343b")[i % 3], .45, coat=.25)); o = bpy.data.objects.new("h", me); bpy.context.scene.collection.objects.link(o); o.location = p
    for i, (p, r) in enumerate(pack((.95, -D / 2, -H / 2), (5.0, D / 2, H / 2), .17, .6, 8000, .97, seed=18)): ncm(p, r, i, c="#a8794a")
    porous((-.42, -D / 2, -H / 2 - .1), (.42, D / 2, H / 2 + .1)); box((0, D / 2 + .06, 0), (10.0, .08, H), M("#c4ebf3", .3, emit=.15), r=.01); box((0, 0, -H / 2 - .03), (10.0, D, .05), M("#c4ebf3", .3, emit=.15), r=.01)
    for k, p in dict(cu=(-5.15, -D / 2, -1.2), al=(5.15, -D / 2, -1.2), an=(-3.2, -D / 2, -1.7), ca=(3.2, -D / 2, -1.7), sep=(0, -D / 2, -1.9), **{f"l{i}": (-2.6, -D / 2 - .15, q) for i, q in enumerate((1.35, .3, -.85))}, **{f"r{i}": (2.6, -D / 2 - .15, q) for i, q in enumerate((1.35, .3, -.85))}).items(): mark(k, p)
    camera((0, 0, 0), 40, 14, 13, 122); render(n, 1500, 800)


if __name__ == "__main__": main({"f10_v0": lambda n: vrfb(n, 0), "f10_v1": lambda n: vrfb(n, 1), "f10_l0": lambda n: leadacid(n, 0), "f10_l1": lambda n: leadacid(n, 1), "f10_h0": lambda n: lani5(n, 0), "f10_h1": lambda n: lani5(n, 1), "f10_na": sodium})
