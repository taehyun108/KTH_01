from crystal import *
from cast import C
LI = lambda: M(C["li"], .28, coat=.6)


def side(mid, az, u, v, w=-9):
    """사진기에서 본 오른쪽(u)·위(v)로 옮긴 자리"""
    a = rad(az); return V(mid) + V((math.cos(a), math.sin(a), 0)) * u + V((0, 0, 1)) * v + V((math.sin(a), -math.cos(a), 0)) * -w


def layered(state, ion="Li", a_=2.85, c_=14.2, nx=4, ny=3, mix=("Ni", "Ni", "Ni", "Co", "Mn"), r=.62, zo=.26):
    """층상 — 0 방전 1 충전 2 과충전 3 과방전"""
    c = Cell(a_, a_, c_, ga=120); R3 = [(0, 0, 0), (2 / 3, 1 / 3, 1 / 3), (1 / 3, 2 / 3, 2 / 3)]; rnd = random.Random(2); X, Y = nx * a_, ny * a_; ox = M(ATOM["O"][0], .3, coat=.45)
    ins = lambda p: -X / 2 - .3 <= p[0] <= X / 2 + .3 and -Y / 2 - .3 <= p[1] <= Y / 2 + .3
    def bend(p):   # 과충전 — 층 간격이 주저앉고 판이 휜다
        if state != 2: return V(p)
        k = round(p[2] / (c_ / 3) - (.02 if True else 0)); z0 = k * c_ / 3; dz = p[2] - z0; f = (p[0] + X / 2) / X
        return V((p[0] + (k - 1) * .35, p[1], z0 * .86 + dz + c_ / 3 * .14 - .85 * f * f * (k - 1)))
    S = {"M": R3, "Li": [(x, y, z + .5) for x, y, z in R3], "O": [(x, y, z + w) for x, y, z in R3 for w in (zo, -zo)]}
    at = [(e, c.xyz((p[0] + i, p[1] + j, p[2] + k))) for e, ps in S.items() for p in ps for i in range(-9, 10) for j in range(-9, 10) for k in (-1, 0, 1)]
    O = [p for e, p in at if e == "O"]; done = set()
    for p in [p for e, p in at if e == "M" and ins(p) and -.1 < p[2] < c_ * .7]:
        near = [q for q in O if np.linalg.norm(q - p) < 2.42]
        if len(near) != 6: continue
        k = (round(p[0] / a_ * 2) + round(p[1] / a_ * 1.1547) * 3) % 5; col = ATOM[mix[k]][0]; hull([bend(q) for q in near], M(col, .35, alpha=.82, coat=.25), M(col, .5), er=.03)
        for q in near:
            t = tuple(np.round(q, 2))
            if t not in done: done.add(t); ball(bend(q), .27, ox, seg=16)
    keep = {0: 1, 1: .32, 2: 0, 3: 1}[state]; lis = [p for e, p in at if e == "Li" and ins(p) and .5 < p[2] < c_ * .62]
    for p in lis:
        if rnd.random() < keep: ball(p, r, M(C["li"] if ion == "Li" else C["na"], .28, coat=.6), seg=32)
    if state == 2:
        for i, q in enumerate(((X / 2 + 2.0, -2, 10.6), (X / 2 + 2.3, -3, 5.6), (-X / 2 - 1.9, -3, 9.2), (-X / 2 - 1.4, -3, 1.2))): o2(q, 25 + i * 40)
    if state == 3:
        for i in range(26):
            x = rnd.uniform(-X / 2, X / 2); y = rnd.uniform(-Y / 2, Y / 2); ball((x, y, c_ * 2 / 3 + 1.9 + rnd.uniform(0, .5)), r, LI(), seg=28)
        for z in (2.6, 7.4): ball((X / 2 + 1.1, -Y / 2 + 1.0, z), r, LI(), seg=28); ball((X / 2 + 1.7, -Y / 2 + 2.3, z + .6), r, LI(), seg=28)
    camera((0, 0, c_ / 3 + .2), 80, 22, 11, 100, ortho=18.5 * a_ / 2.85)


def olivine(state):
    c = Cell(10.33, 6.01, 4.692); S = olivine_sites(); lo, hi = (-.02, -.02, -.02), (1.52, 2.02, 3.02); full = fill(c, S, [v - .3 for v in lo], [v + .3 for v in hi]); O = [p for e, p, _ in full if e == "O"]; rnd = random.Random(3)
    mid = c.xyz((.75, 1.0, 1.5)); used = set(); gone = {2: 0, 3: 3}.get(state, 0); fe = []
    for e, p, f in full:
        if e not in ("Fe", "P") or not all(l <= q <= h for l, q, h in zip(lo, f, hi)): continue
        near = [q for q in O if np.linalg.norm(q - p) < (2.45 if e == "Fe" else 1.75)]
        if len(near) != (6 if e == "Fe" else 4): continue
        if e == "Fe": fe.append(p)
        hull(near, M(ATOM[e][0], .35, alpha=.88, coat=.25), M(ATOM[e][0], .5), er=.028)
        for q in near:
            t = tuple(np.round(q, 2))
            if t not in used: used.add(t); ball(q, .24, M(ATOM["O"][0], .3, coat=.45), seg=16)
    keep = {0: 1, 1: .35, 2: 0, 3: 1}[state]
    for e, p, f in full:
        if e == "Li" and all(l <= q <= h for l, q, h in zip((-.1, lo[1], .2), f, (1.6, 2.02, 3.1))) and rnd.random() < keep: ball(p, .62, LI(), seg=32)
    if state == 3:
        for q in [side(mid, 11, *q) for q in ((9.2, -3.6), (9.4, .3), (9.1, 4.0))]: ball(q, .5, M(ATOM["Fe"][0], .3, coat=.5), seg=28)
    camera(tuple(mid), 80, 11, 7, 100, ortho=20)


def spinel(state):
    a = 8.247; c = Cell(a, a, a * (1.0 if state != 3 else 1.13)); S = spinel_sites(); lo, hi = (-.01,) * 3, (1.51, 1.01, 1.51); full = fill(c, S, [v - .3 for v in lo], [v + .3 for v in hi]); O = [p for e, p, _ in full if e == "O"]; used = set(); rnd = random.Random(5); mid = c.xyz((.75, .5, .75))
    def lean(p): return V((p[0] + (.16 * (p[2] - mid[2]) if state == 3 else 0), p[1], p[2]))
    for e, p, f in full:
        if e != "Mn" or not all(l <= q <= h for l, q, h in zip(lo, f, hi)): continue
        near = sorted(O, key=lambda q: np.linalg.norm(q - p))[:6]
        if np.linalg.norm(near[-1] - p) > 2.5: continue
        hull([lean(q) for q in near], M(ATOM["Mn"][0], .35, alpha=.85, coat=.25), M(ATOM["Mn"][0], .5), er=.028)
        for q in near:
            t = tuple(np.round(q, 2))
            if t not in used: used.add(t); ball(lean(q), .24, M(ATOM["O"][0], .3, coat=.45), seg=16)
    keep = {0: 1, 1: .3, 2: 0, 3: 1}[state]
    for e, p, f in full:
        if e == "Li" and all(l <= q <= h for l, q, h in zip(lo, f, hi)) and rnd.random() < keep: ball(lean(p), .62, LI(), seg=32)
    if state == 2:
        for i, q in enumerate([side(mid, 38, *q) for q in ((9.0, -4.5), (9.3, -.6), (8.8, 3.4), (9.6, 1.6), (-9.0, 3.2), (-9.3, -2.2))]): ball(q, (.7, .95, .8, .5, .75, .55)[i], M("#bfe0ea", .08, coat=1, alpha=.75), seg=32)
    if state == 3:
        for q in [side(mid, 38, *q) for q in ((9.2, -3.8), (9.4, .4), (9.0, 4.2))]: ball(q, .5, M(ATOM["Mn"][0], .3, coat=.5), seg=28)
    camera(tuple(lean(mid)), 80, 38, 10, 100, ortho=20.5)


def pba(n):
    """프러시안 블루 — Fe-C≡N-Fe 로 짠 상자 안에 나트륨이 든다(a = 10.4 Å, 4분의 1 칸이 한 상자)"""
    paper(); h = 5.2; N = 2; Fe1, Fe2, Cc, Nn, B = M("#b8782a", .32, coat=.45), M("#d9a14e", .32, coat=.45), M("#4b5058", .3, coat=.4), M("#4f7fe0", .3, coat=.4), M("#c4cad3", .4)
    for i in range(N + 1):
        for j in range(N + 1):
            for k in range(N + 1):
                p = V((i, j, k)) * h; low = (i + j + k) % 2 == 0; ball(p, .74, Fe1 if low else Fe2, seg=32)
                for d in (V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))):
                    if max((V((i, j, k)) + d)[:]) > N: continue
                    a_, b_ = (1.92, 3.07) if low else (h - 3.07, h - 1.92); A, B_ = p + d * a_, p + d * b_; rod(p, p + d * h, .1, B, seg=12); ball(A, .4, Cc if low else Nn, seg=24); ball(B_, .4, Nn if low else Cc, seg=24)
    for i in range(N):
        for j in range(N):
            for k in range(N): ball(V((i + .5, j + .5, k + .5)) * h, 1.05, M(C["na"], .28, coat=.6), seg=40)
    camera((h, h, h), 80, 24, 16, 100, ortho=19.5); render(n, 760, 720)


def nfpp(n):
    """NFPP 모식도 — FeO6·PO4 판을 P2O7 기둥이 잇고, 그 사이 넓은 길에 나트륨이 산다"""
    paper(); c = Cell(10.33, 6.01, 4.692); S = olivine_sites(); lo, hi = (.0, -.02, -.02), (.5, 2.02, 3.02); full = fill(c, S, [v - .3 for v in lo], [v + .3 for v in hi]); O = [p for e, p, _ in full if e == "O"]; o_ = M(ATOM["O"][0], .3, coat=.45)
    for sh in (0, 9.4):
        used = set()
        for e, p, f in full:
            if e not in ("Fe", "P") or not all(l <= q <= h for l, q, h in zip(lo, f, hi)): continue
            near = [q for q in O if np.linalg.norm(q - p) < (2.45 if e == "Fe" else 1.75)]
            if len(near) != (6 if e == "Fe" else 4): continue
            t = V((sh, 0, 0)); hull([V(q) + t for q in near], M(ATOM[e][0], .35, alpha=.9, coat=.25), M(ATOM[e][0], .5), er=.028)
            for q in near:
                k = tuple(np.round(q, 2))
                if k not in used: used.add(k); ball(V(q) + t, .24, o_, seg=16)
    for z in (2.4, 7.1, 11.8):   # P2O7 = 모서리를 맞댄 사면체 둘
        for y in (3.0, 9.2):
            m = V((7.05, y, z))
            for sx in (-1, 1):
                P = m + V((sx * 1.45, 0, .35)); T = [m, P + V((sx * .5, 0, 1.42)), P + V((sx * .85, 1.2, -.55)), P + V((sx * .85, -1.2, -.55))]; hull(T, M("#8a63c9", .35, alpha=.92, coat=.25), M("#8a63c9", .5), er=.028); [ball(q, .24, o_, seg=16) for q in T]
    for z in (.2, 4.8, 9.5, 14.0):
        for y in (.4, 6.1, 11.4):
            for x in (5.9, 8.2): ball((x, y, z), .85, M(C["na"], .28, coat=.6), seg=36)
    camera((7.1, 6, 7.05), 80, 13, 9, 100, ortho=20); render(n, 760, 720)


def nfm(n): paper(); layered(0, "Na", 2.98, 16.1, mix=("Fe", "Mn", "Ni", "Fe", "Mn"), r=.8, zo=.265); render(n, 760, 720)


def sizes(n):   # 이온 반지름 비교 — Li⁺ 0.76 Å, Na⁺ 1.02 Å
    paper(z=0); ball((-1.0, 0, .76), .76, M(C["li"], .28, coat=.6), seg=64); ball((1.0, 0, 1.02), 1.02, M(C["na"], .28, coat=.6), seg=64); camera((0, 0, .8), 40, 0, 9, 120, ortho=5.2); render(n, 760, 420)


def poly(n):   # 자른 면을 정면에서 — 방사형 1차 입자와 그 사이의 금
    import fig02
    paper(k=1.05); fig02.particle(R=3.0, seed=3, grain=.34, wedge=lambda p: p.y < -.12, crack=True); camera((0, 0, 0), 40, 0, 4, 120, ortho=7.9); render(n, 760, 700)


def single(n):
    paper(z=-2.1, k=1.05); R = random.Random(12)
    for i, (x, y, z, r, a_) in enumerate(((-1.15, .3, -.75, 1.5, 12), (1.55, -.2, -.95, 1.3, 40), (.35, .9, .85, 1.35, 70), (-2.5, -.9, -1.5, .75, 20), (.2, -1.5, -1.5, .72, 55))):
        pts = [V((math.cos(rad(60 * k + a_)) * r, math.sin(rad(60 * k + a_)) * r, s * r * .52)) for k in range(6) for s in (-1, 1)] + [V((math.cos(rad(60 * k + a_)) * r * .62, math.sin(rad(60 * k + a_)) * r * .62, s * r * .86)) for k in range(6) for s in (-1, 1)]
        q = Euler((R.uniform(-.5, .5), R.uniform(-.5, .5), 0)).to_quaternion(); bm = bmesh.new(); [bm.verts.new(q @ p + V((x, y, z))) for p in pts]; bmesh.ops.convex_hull(bm, input=bm.verts[:]); bmesh.ops.dissolve_limit(bm, angle_limit=rad(4), verts=bm.verts, edges=bm.edges); bmesh.ops.bevel(bm, geom=bm.edges[:], offset=.05, segments=3, profile=.5, affect="EDGES")
        me = bpy.data.meshes.new("s"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("s", me); bpy.context.scene.collection.objects.link(o); me.materials.append(M(["#5a6a8a", "#667797", "#52617f"][i % 3], .34, coat=.35))
    camera((0, 0, -.35), 40, 14, 16, 120, ortho=7.6); render(n, 760, 700)


def coat(n):
    import fig02
    paper(k=1.05); fig02.particle(R=2.62, seed=5, grain=.33, cut=False)
    N = 90; vs, fs = [], []
    for i in range(N + 1):
        for j in range(N + 1):
            th, ph = math.pi * i / N, 2 * math.pi * j / N; vs.append((math.sin(th) * math.cos(ph) * 3.0, math.sin(th) * math.sin(ph) * 3.0, math.cos(th) * 3.0))
    for i in range(N):
        for j in range(N):
            a_ = i * (N + 1) + j; c_ = V(vs[a_]); 
            if c_.x > -.2 and c_.y < .3 and c_.z > -1.1 + .16 * math.sin(c_.x * 5): continue
            fs.append((a_, a_ + 1, a_ + N + 2, a_ + N + 1))
    o = mesh(vs, fs, M("#a9d9ea", .16, coat=1, alpha=.96), smooth=True); m = o.modifiers.new("s", "SOLIDIFY"); m.thickness = .2; m.offset = -1
    camera((0, 0, 0), 40, 24, 20, 120, ortho=7.6); render(n, 760, 700)


J = {"f03_nfpp": nfpp, "f03_pba": pba, "f03_nfm": nfm, "f03_ion": sizes, "f03_poly": poly, "f03_single": single, "f03_coat": coat}
for s in range(4):
    for k, f in (("a", layered), ("b", olivine), ("c", spinel)):
        J[f"f03_{k}{s}"] = (lambda f, s: lambda n: (paper(), f(s), render(n, 760, 720)))(f, s)
if __name__ == "__main__": main(J)
