"""결정 구조 — 논문에 실린 격자 상수·원자 자리로 원자와 배위 다면체를 만든다."""
from kit import *
import itertools, numpy as np
ATOM = {"Li": ("#3fbf7f", .34), "Na": ("#f0a030", .44), "O": ("#e8493f", .27), "Co": ("#3563d8", .3), "Ni": ("#8fa39a", .3), "Mn": ("#8f55c7", .3), "Fe": ("#b8782a", .31), "P": ("#b99be0", .24), "C": ("#4b5058", .2), "N": ("#4f7fe0", .2), "S": ("#e6c521", .36), "F": ("#8fdc5a", .24), "Si": ("#d8b48a", .36), "Al": ("#8fbcd8", .3), "Ti": ("#9aa7b4", .3), "V": ("#c0424f", .3)}


def expand(sites, ops): return {e: sorted({tuple(round(float(c) % 1, 4) % 1 for c in f(*p)) for p in ps for f in ops}) for e, ps in sites.items()}


class Cell:
    def __init__(s, a, b, c, al=90, be=90, ga=90):
        A, B, G = map(math.radians, (al, be, ga)); cx = c * math.cos(B); cy = c * (math.cos(A) - math.cos(B) * math.cos(G)) / math.sin(G)
        s.m = np.array([[a, 0, 0], [b * math.cos(G), b * math.sin(G), 0], [cx, cy, math.sqrt(max(0, c * c - cx * cx - cy * cy))]])
    def xyz(s, f): return np.array(f) @ s.m


def fill(cell, sites, lo, hi, eps=1e-3):
    """lo~hi(격자 좌표) 안에 드는 원자를 모두 모은다."""
    out = []
    for e, ps in sites.items():
        for p in ps:
            for t in itertools.product(*[range(math.floor(l) - 1, math.ceil(h) + 1) for l, h in zip(lo, hi)]):
                q = [p[i] + t[i] for i in range(3)]
                if all(lo[i] - eps <= q[i] <= hi[i] + eps for i in range(3)): out.append((e, cell.xyz(q), tuple(q)))
    return out


def hull(pts, m, edge=None, er=.018):
    from mathutils.geometry import convex_hull_2d  # noqa: F401 (블렌더 안에 있는지 확인용)
    bm = bmesh.new(); vs = [bm.verts.new(tuple(p)) for p in pts]; r = bmesh.ops.convex_hull(bm, input=vs); bmesh.ops.dissolve_limit(bm, angle_limit=rad(3), verts=bm.verts, edges=bm.edges)
    me = bpy.data.meshes.new("h"); bm.to_mesh(me); es = [(e.verts[0].co.copy(), e.verts[1].co.copy()) for e in bm.edges]; bm.free(); _ = r
    from kit import _add
    o = _add(me, m)
    if edge:
        for a, b in es: rod(a, b, er, edge, seg=8)
    return o


def atoms(ats, k=1.0, rough=.3, only=None, scale=None, seg=32):
    for e, p, _ in ats:
        if only and e not in only: continue
        c, r = ATOM[e]; ball(p, r * k * (scale or {}).get(e, 1), M(c, rough, coat=.45), seg=seg)


def bonds(ats, a, b, dmax, r=.06, m=None):
    A = [p for e, p, _ in ats if e in a]; B = [p for e, p, _ in ats if e in b]; mm = m or M("#c9ced6", .4)
    for p in A:
        for q in B:
            d = np.linalg.norm(p - q)
            if .1 < d < dmax: rod(p, q, r, mm, seg=12)


def poly(ats, center, ligand, dmax, col, n=None, alpha=.55, edge=True, sel=None):
    L = [p for e, p, _ in ats if e in ligand]; mm = M(col, .35, alpha=alpha, coat=.2)
    for e, p, f in ats:
        if e != center or (sel and not sel(f, p)): continue
        near = [q for q in L if np.linalg.norm(p - q) < dmax]
        if n and len(near) < n: continue
        if len(near) >= 4: hull(near, mm, M(col, .5) if edge else None)


# ── 자주 쓰는 구조 ────────────────────────────────────────────────
F_ = [(0, 0, 0), (0, .5, .5), (.5, 0, .5), (.5, .5, 0)]
PNMA = [lambda x, y, z: (x, y, z), lambda x, y, z: (.5 - x, -y, z + .5), lambda x, y, z: (-x, y + .5, -z), lambda x, y, z: (x + .5, .5 - y, .5 - z), lambda x, y, z: (-x, -y, -z), lambda x, y, z: (x + .5, y, .5 - z), lambda x, y, z: (x, .5 - y, z), lambda x, y, z: (.5 - x, y + .5, z + .5)]


def olivine_sites():   # LiFePO4 — Streltsov 등(1993)의 원자 자리
    return expand({"Li": [(0, 0, 0)], "Fe": [(.28222, .25, .97472)], "P": [(.09482, .25, .4182)], "O": [(.09678, .25, .74279), (.4571, .25, .20602), (.16558, .04646, .28478)]}, PNMA)


def spinel_sites(u=.2625):   # LiMn2O4 — Fd-3m(원점 2)
    x = u; o = [(x, x, x), (.75 - x, .25 - x, x + .5), (.25 - x, x + .5, .75 - x), (x + .5, .75 - x, .25 - x), (x + .75, x + .25, .5 - x), (-x, -x, -x), (x + .25, .5 - x, x + .75), (.5 - x, x + .75, x + .25)]
    F = lambda ps: sorted({tuple(round((a + b) % 1, 4) % 1 for a, b in zip(p, f)) for p in ps for f in F_})
    return {"Li": F([(.125,) * 3, (.875, .375, .375)]), "Mn": F([(.5, .5, .5), (.25, .75, 0), (.75, 0, .25), (0, .25, .75)]), "O": F(o)}


def o2(p, rot=0, r=.42):
    """튀어나온 산소 분자"""
    with group(p, (0, rot, rot * .6)):
        for s in (-1, 1): ball((s * .6, 0, 0), r * 1.25, M("#e8493f", .3, coat=.5), seg=28)
