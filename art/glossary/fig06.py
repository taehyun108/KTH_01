from crystal import *
from parts import *
import plant
from cast import C


def grow(n):
    """전구체가 자라는 과정 — 씨앗에서 층층이 커진다(왼쪽에서 오른쪽)"""
    import fig02
    paper(z=0)
    for x, R, g in ((-5.1, .42, .17), (-3.2, .82, .2), (-.35, 1.28, .22), (3.6, 1.75, .24)):
        with group((x, 0, R + .1)): fig02.particle(R=R, seed=4, grain=g, cols=("#77764a", "#6b6a3c", "#858452"), cut=R > 1, cols2=("#a3a06a", "#b4b27c", "#92905c"))
    for a, b in ((-3.35, -3.25), (-1.45, -1.45), (1.28, 1.2)): pass
    camera((-.1, 0, 1.75), 40, 0, 12, 120, ortho=11.8); render(n, 1100, 430)


def _cut(p): return p.x < .02 and p.y < .02 and p.z > -.02


def siox(n):
    """SiOx — 산화규소 바탕에 실리콘 알갱이가 박혀 있다"""
    paper(z=-2.55, k=1.02); R = random.Random(3); m = bumpy("#bcd3d6", .5, 5, .3, "noise", coat=.2); N, vs, fs = 90, [], []
    ball((0, 0, 0), 2.5, m, seg=96)
    # 앞쪽 4분의 1을 잘라 낸 듯 보이도록 단면 판을 겹친다
    pts = pack((-2.4, -2.4, -2.4), (2.4, 2.4, 2.4), .14, .3, 5000, 1.12, seed=9); si_ = M("#c08a4e", .4, coat=.35)
    for p, r in pts:
        d = p.length
        if d > 2.36: continue
        if d > 2.18: ball(p * (2.5 / d), r, si_, (1, 1, 1), seg=20)
    camera((0, 0, 0), 40, -20, 14, 120, ortho=6.4); render(n, 760, 700)


def _sphere_cut(r, m, seg=96, thick=None):
    """8분의 1을 잘라 낸 공(껍데기)"""
    vs, fs = [], []
    for i in range(seg + 1):
        for j in range(seg * 2 + 1): t, a = math.pi * i / seg, math.pi * j / seg; vs.append((math.sin(t) * math.cos(a) * r, math.sin(t) * math.sin(a) * r, math.cos(t) * r))
    W_ = seg * 2 + 1
    for i in range(seg):
        for j in range(seg * 2):
            t, a = math.pi * (i + .5) / seg, math.pi * (j + .5) / seg
            if t < math.pi / 2 and math.pi < a < math.pi * 1.5: continue
            k = i * W_ + j; fs.append((k, k + 1, k + W_ + 1, k + W_))
    o = mesh(vs, fs, m, smooth=True)
    if thick: q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = thick; q.offset = -1
    return o


def _faces(r, m, r0=0):
    """잘린 세 면"""
    n = 40
    for ax in range(3):
        vs = [V((0, 0, 0))]; arc = [math.pi / 2 * i / n for i in range(n + 1)]
        f = {0: lambda a: (0, -math.sin(a) * r, math.cos(a) * r), 1: lambda a: (-math.sin(a) * r, 0, math.cos(a) * r), 2: lambda a: (-math.cos(a) * r, -math.sin(a) * r, 0)}[ax]
        vs += [V(f(a)) for a in arc]; mesh(vs, [(0, i + 1, i + 2) for i in range(n)], m)


def cutball(n, kind):
    paper(z=-2.55, k=1.02); R = random.Random(5); si_ = M("#c08a4e", .4, coat=.35)
    if kind == "siox":
        m = M("#c4d8db", .5, coat=.2); _sphere_cut(2.5, m); _faces(2.5, M("#d4e4e6", .6)); spots = [(R.uniform(.12, 2.3), R.uniform(.12, 2.3), R.uniform(.09, .2)) for _ in range(900)]
    else:
        m = bumpy("#3b4048", .45, 5, .3, "noise", coat=.3); _sphere_cut(2.5, m); _faces(2.5, M("#4a515c", .7)); spots = [(R.uniform(.15, 2.3), R.uniform(.15, 2.3), R.uniform(.14, .26)) for _ in range(900)]
    for ax in range(3):
        done = []
        for u, v, r in spots:
            if math.hypot(u, v) + r > 2.36 or min(u, v) < r + .04 or any(math.hypot(u - a, v - b) < (r + c) * (1.25 if kind == "siox" else 1.5) for a, b, c in done): continue
            done.append((u, v, r)); p = {0: V((0, -u, v)), 1: V((-u, 0, v)), 2: V((-u, -v, 0))}[ax]; nrm = {0: V((-1, 0, 0)), 1: V((0, -1, 0)), 2: V((0, 0, 1))}[ax]
            if kind == "sic": q = V((0, 0, 1)).rotation_difference(nrm); cyl(p, r * 1.32, .03, M("#1d2025", .9), rot=q, bevel=0); ball(p + nrm * .02, r * .92, si_, seg=24)
            else: ball(p, r, si_, seg=24)
        spots = [(R.uniform(.12, 2.3), R.uniform(.12, 2.3), R.uniform(*((.09, .2) if kind == "siox" else (.14, .26)))) for _ in range(900)]
    if kind == "sic": _sphere_cut(2.66, M("#1f2227", .16, coat=.7), thick=.14)
    camera((0, 0, 0), 40, -38, 26, 120, ortho=6.4); render(n, 760, 700)


def broken(n):
    paper(z=-2.55, k=1.02); R = random.Random(13); m, m2 = M("#c08a4e", .45, coat=.3), M("#d8a870", .55)
    for i in range(30):
        d = V((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1))).normalized(); q = d * R.uniform(.5, 2.0); k = R.uniform(.55, .95); pts = [V((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1))).normalized() * k * R.uniform(.75, 1.05) for _ in range(13)]
        bm = bmesh.new(); [bm.verts.new(p) for p in pts]; bmesh.ops.convex_hull(bm, input=bm.verts[:]); bmesh.ops.bevel(bm, geom=bm.edges[:], offset=.03, segments=2, affect="EDGES"); me = bpy.data.meshes.new("k"); bm.to_mesh(me); bm.free(); me.materials.append(m if i % 3 else m2); o = bpy.data.objects.new("k", me); bpy.context.scene.collection.objects.link(o); o.location = q
    for i in range(24): a = R.uniform(0, 6.28); r = R.uniform(2.6, 3.4); box((math.cos(a) * r, R.uniform(-1.6, 1), math.sin(a) * r * .74), (.26, .2, .16), m2, r=.03, rot=[R.uniform(0, 90) for _ in range(3)])
    camera((0, 0, 0), 40, -20, 14, 120, ortho=7.4); render(n, 760, 700)


if __name__ == "__main__": main({"f06_grow": grow, "f06_siox": lambda n: cutball(n, "siox"), "f06_sic": lambda n: cutball(n, "sic"), "f06_si": broken})
