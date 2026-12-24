"""공정 그림 — 설비를 같은 축척·같은 각도의 작은 모형으로 만든다."""
from cast import *
from parts import pack, bumpy
W, G1, G2, DK = "#f1f4f8", "#cdd6df", "#9aa7b5", "#3d4653"
STEEL = lambda: M("#c3ccd6", .28, metal=.75)
GLASS = lambda: M("#dff1f7", .05, coat=1, alpha=.26)


def base(r=2.5, c="#e9eef3"): cyl((0, 0, -.09), r, .18, M(c, .8), bevel=.06, seg=96)


def iso(n, w=560, h=430, z=1.05, o=6.0, az=-30, el=24): camera((0, 0, z), 40, az, el, 100, ortho=o); render(n, w, h, 48)


def rocks(p, n, r, cols, spread=1.0, seed=1, h=.9):
    R = random.Random(seed)
    for i in range(n):
        a, d = R.uniform(0, 6.28), spread * math.sqrt(R.random()); q = R.uniform(.55, 1) * r; pts = [V((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1))).normalized() * q * R.uniform(.8, 1.1) for _ in range(16)]
        bm = bmesh.new(); [bm.verts.new(v) for v in pts]; bmesh.ops.convex_hull(bm, input=bm.verts[:]); me = bpy.data.meshes.new("r"); bm.to_mesh(me); bm.free(); me.materials.append(M(cols[i % len(cols)], .7)); o = bpy.data.objects.new("r", me); bpy.context.scene.collection.objects.link(o); o.parent = _root[0]
        o.location = V(p) + V((math.cos(a) * d, math.sin(a) * d, q * .7 + max(0, h * (1 - d / spread)) * R.random()))


from kit import _root


def heap(p, r, h, c, grain=.05, n=420, seed=2, spec=.0):
    """가루 더미"""
    x, y, z = p; R = random.Random(seed); m = M(c, .75, coat=spec); N, K = 48, 10
    vs = [(x + math.cos(a) * rr * r, y + math.sin(a) * rr * r, z + h * (1 - rr) ** .9 * (1 + .04 * math.sin(a * 5))) for rr in (1 - i / K for i in range(K)) for a in (2 * math.pi * j / N for j in range(N))] + [(x, y, z + h)]
    mesh(vs, [(i * N + j, i * N + (j + 1) % N, (i + 1) * N + (j + 1) % N, (i + 1) * N + j) for i in range(K - 1) for j in range(N)] + [((K - 1) * N + j, (K - 1) * N + (j + 1) % N, K * N) for j in range(N)], m, smooth=True)
    for _ in range(n): a = R.uniform(0, 6.28); rr = math.sqrt(R.random()) * 1.04; ball((x + math.cos(a) * rr * r, y + math.sin(a) * rr * r, z + h * max(0, 1 - rr) ** .9 + grain * .2), grain * R.uniform(.6, 1.3), m, seg=12)


def dish(p, r=1.15): x, y, z = p; cyl((x, y, z + .1), r * 1.05, .2, M("#ffffff", .25, coat=.8), r2=r * 1.22, bevel=.04)


def tank(p=(0, 0, 0), r=1.15, h=2.1, liquid="#8fd0d8", level=.72, glass=True, legs=True, lid=True, motor=False, c=W, bits=None):
    with group(p):
        z0 = .45 if legs else .05
        if legs: [rod((math.cos(a) * r * .8, math.sin(a) * r * .8, 0), (math.cos(a) * r * .8, math.sin(a) * r * .8, z0 + .1), .07, M(G2, .4)) for a in (.8, 2.4, 3.9, 5.5)]
        cyl((0, 0, z0 + h / 2), r, h, GLASS() if glass else M(c, .35, coat=.3), bevel=.12)
        if glass: cyl((0, 0, z0 + h * level / 2 + .03), r * .955, h * level, M(liquid, .12, coat=.7, alpha=.72), bevel=.1); [pipe([(math.cos(a) * r, math.sin(a) * r, z0 + q) for a in (2 * math.pi * i / 20 for i in range(20))], .045, STEEL(), cyclic=True) for q in (.05, h)]
        if lid: cyl((0, 0, z0 + h + .06), r * 1.03, .14, M(c, .35, coat=.3), bevel=.05)
        if motor:
            cyl((0, 0, z0 + h + .42), .26, .6, M("#4a78e8", .35, coat=.4), bevel=.06); rod((0, 0, z0 + .32), (0, 0, z0 + h + .1), .05, STEEL())
            for a in (0, 90): box((0, 0, z0 + .42), (r * 1.15, .22, .06), STEEL(), r=.02, rot=(18, 0, a))
        if bits: bits(z0)


def elbow(a, b, r=.07, c=G2, m=None):
    a, b = V(a), V(b); pipe([a, V((a.x, a.y, max(a.z, b.z) + .3)), V((b.x, b.y, max(a.z, b.z) + .3)), b], r, m or M(c, .4, coat=.3))


def glow(p, s, c="#ff9a3c", k=2.2): box(p, s, M(c, .5, emit=k), r=.04)


# ── 양극재 ───────────────────────────────────────────────────────
def mine(n):
    paper(); base(); rocks((-.35, .2, 0), 34, .42, ["#8c7a66", "#7d8f74", "#6f6459", "#93a68a"], 1.5, 3, 1.4); rocks((1.35, -1.0, 0), 7, .24, ["#7d8f74", "#93a68a"], .5, 5, .3)
    rod((.9, -.9, .1), (1.75, -.3, 1.75), .055, M("#a8744a", .6), caps=True); pipe([(1.2, -.55, 1.62), (1.72, -.32, 1.72), (2.15, -.05, 1.42)], [.04, .085, .03], M("#6d7886", .3, metal=.7)); iso(n)


def smelt(n):
    paper(); base(); cyl((-.5, .3, .95), 1.0, 1.9, M("#b9604a", .7), r2=.78, bevel=.05); [cyl((-.5, .3, z), 1.02 - z * .11, .09, M("#7e4133", .7), bevel=.02) for z in (.4, 1.0, 1.6)]; glow((-.62, -.62, .42), (.5, .16, .42)); cyl((-.5, .3, 2.2), .3, .8, M("#7e4133", .7), bevel=.04)
    box((1.0, -.75, .16), (1.3, .7, .24), M(DK, .5), r=.05); glow((1.0, -.75, .3), (1.12, .52, .05), "#ffb04a", 2.6); pipe([(-.2, -.6, .5), (.2, -.7, .55), (.5, -.75, .4)], .08, M("#ff9a3c", .4, emit=2.2))
    for x, z, r in ((-.45, 2.85, .2), (-.2, 3.15, .27), (.15, 3.4, .2)): ball((x, .3, z), r, M("#d6dde4", .9), seg=24)
    iso(n, z=1.45, o=6.6)


def sulf(n):
    paper(); base()
    for (x, y), c in zip(((-1.25, .2), (.05, -.65), (1.3, .25)), ("#4fb58a", "#e0608a", "#f3c9d6")):
        with group((x, y, 0)): cyl((0, 0, .75), .56, 1.4, GLASS(), bevel=.1); cyl((0, 0, .56), .53, 1.0, M(c, .12, coat=.7, alpha=.88), bevel=.09); cyl((0, 0, 1.6), .2, .36, GLASS(), bevel=.03); pipe([(math.cos(a) * .22, math.sin(a) * .22, 1.78) for a in (2 * math.pi * i / 14 for i in range(14))], .035, M("#ffffff", .3), cyclic=True)
    iso(n, z=.85)


def coprec(n):
    paper(); base(2.7); R = random.Random(4)
    def bits(z0): [ball((math.cos(a) * d, math.sin(a) * d, z0 + z), r, M("#7a7f4e", .55), seg=18) for a, d, z, r in ((R.uniform(0, 6.28), 1.0 * math.sqrt(R.random()), R.uniform(.12, 1.35), R.uniform(.05, .13)) for _ in range(90))]
    tank((0, 0, 0), 1.25, 2.1, "#7fc4a0", .74, motor=True, bits=bits)
    for x, y, c in ((-2.0, -.6, "#4fb58a"), (1.9, -.9, "#f4f6f8"), (2.0, .7, "#cfe0f4")): cyl((x, y, .55), .36, 1.1, M(c, .3, coat=.6), bevel=.08); elbow((x, y, 1.1), (x * .42, y * .3, 2.62), .05)
    iso(n, z=1.45, o=6.8)


def precursor(n):
    import fig02
    paper(); base(); dish((-.55, .35, 0), 1.2); heap((-.55, .35, .16), 1.2, .95, "#6b6a3c"); 
    with group((1.25, -.9, .78), (0, 0, 0), .25): fig02.particle(R=3.0, seed=2, grain=.5, cut=False, cols=("#77764a", "#6b6a3c", "#858452"))
    iso(n, z=.85)


def limix(n):
    paper(); base(); m = M(W, .32, coat=.4)
    with group((0, .1, 1.55), (0, 0, 8)):   # V 자 혼합기
        for sx in (-1, 1): cyl((sx * .56, 0, .22), .58, 1.75, m, bevel=.08, rot=(0, sx * 34, 0)); cyl((sx * 1.08, 0, .98), .62, .16, M("#4a78e8", .35, coat=.4), bevel=.04, rot=(0, sx * 34, 0))
        for sx in (-1, 1): rod((sx * .9, 0, -.05), (sx * 1.75, 0, -.05), .1, STEEL()); box((sx * 1.75, 0, -.78), (.22, .7, 1.55), M(G1, .45), r=.05)
    heap((-1.5, -1.45, 0), .48, .4, "#fbfcfd", .035, 160); heap((1.55, -1.45, 0), .48, .4, "#6b6a3c", .035, 160); iso(n, z=1.3)


def kiln(n, gas=None):
    paper(); base(2.75); box((.15, .35, .98), (4.2, 1.5, 1.3), M(W, .4, coat=.3), r=.12); box((.15, .35, 1.72), (3.5, .9, .24), M(G1, .45), r=.05); [cyl((x, .35, 2.0), .13, .5, M(G2, .4), bevel=.03) for x in (-.9, .3, 1.5)]
    glow((-1.98, .35, .82), (.08, .92, .56), "#ff8a2e", 3.0); [glow((x, -.42, 1.05), (.5, .05, .3), "#ffab4d", 2.0) for x in (-.9, .15, 1.2)]
    for i in range(9): rod((-2.75 + i * .26, -.25, .42), (-2.75 + i * .26, .95, .42), .06, STEEL())
    box((-2.35, .35, .6), (.62, .72, .24), M("#d9c9a8", .8), r=.04); heap((-2.35, .35, .68), .27, .2, "#33373d", .025, 60)
    if gas: cyl((1.75, -1.25, .75), .3, 1.4, M(gas, .3, coat=.6), bevel=.14); cyl((1.75, -1.25, 1.52), .1, .18, STEEL(), bevel=.02); elbow((1.75, -1.25, 1.6), (1.5, .1, 1.85), .045)
    iso(n, z=1.05, o=7.0)


def cathode_done(n):
    import fig02
    paper(); base(); dish((-.55, .35, 0), 1.2); heap((-.55, .35, .16), 1.2, .95, "#2f3338")
    with group((1.25, -.9, .82), (0, 0, 0), .25): fig02.particle(R=2.9, seed=2, grain=.5, c="#4f5d7c", c2="#7788aa"); 
    iso(n, z=.85)


# ── LFP·음극재 ───────────────────────────────────────────────────
def raws(n):
    paper(); base()
    for (x, y), c in zip(((-1.2, .5), (.15, -.85), (1.3, .55)), ("#c98a4a", "#fbfcfd", "#efe9dc")): dish((x, y, 0), .62); heap((x, y, .14), .62, .52, c, .035, 200)
    iso(n, z=.6)


def mill(n):
    paper(); base(); g = GLASS()
    with group((0, .1, 1.25), (0, 90, 12)):
        cyl((0, 0, 0), 1.0, 2.6, g, bevel=.06); [cyl((0, 0, s * 1.32), 1.05, .14, M("#4a78e8", .35, coat=.4), bevel=.04) for s in (-1, 1)]; R = random.Random(3)
        for i, (p, r) in enumerate(pack((-.98, -.95, -1.2), (.15, .95, 1.2), .13, .24, 2600, .98, seed=6)):
            if math.hypot(p.x, p.y) < .84: ball((p.x * -1 if False else p.x, p.y, p.z), r, M(("#eef2f6", "#d5dde6", "#8a6a48")[i % 3], .3, coat=.5), seg=20)
    for y in (-.62, .82): rod((-1.5, y, .16), (1.5, y, .16), .17, M(G2, .45))
    [box((x, .1, .1), (.24, 2.1, .2), M(G1, .5), r=.04) for x in (-1.55, 1.55)]; iso(n, z=1.05)


def ccoat(n):
    paper(); base(); import fig03
    with group((0, 0, 1.35), (0, 0, 0), .4): ball((0, 0, 0), 2.45, bumpy("#b98a4d", .55, 4.5, .6, "voronoi"), seg=64); _shell(2.95, "#3a3f47", .3, .98)
    iso(n, z=1.3, o=4.6)


def _shell(r, c, rough=.3, a=1, th=.22, cutx=-.1):
    N, vs, fs = 80, [], []
    for i in range(N + 1):
        for j in range(N + 1): t, p = math.pi * i / N, 2 * math.pi * j / N; vs.append((math.sin(t) * math.cos(p) * r, math.sin(t) * math.sin(p) * r, math.cos(t) * r))
    for i in range(N):
        for j in range(N):
            k = i * (N + 1) + j; v = V(vs[k])
            if v.x < cutx and v.y < .4 and v.z > -.9 + .14 * math.sin(v.x * 5): continue
            fs.append((k, k + 1, k + N + 2, k + N + 1))
    o = mesh(vs, fs, M(c, rough, coat=.5, alpha=a), smooth=True); m = o.modifiers.new("s", "SOLIDIFY"); m.thickness = th; m.offset = -1


def gore(n): paper(); base(); rocks((0, .1, 0), 40, .44, ["#454b55", "#585f6a", "#33383f", "#6d747f"], 1.6, 8, 1.3); iso(n)


def flot(n):
    paper(); base(); R = random.Random(6)
    def bits(z0):
        for _ in range(60): a, d = R.uniform(0, 6.28), 1.2 * math.sqrt(R.random()); ball((math.cos(a) * d, math.sin(a) * d, z0 + R.uniform(.1, 1.35)), R.uniform(.05, .11), M("#ffffff", .1, coat=1, alpha=.6), seg=14)
        for _ in range(110): a, d = R.uniform(0, 6.28), 1.22 * math.sqrt(R.random()); ball((math.cos(a) * d, math.sin(a) * d, z0 + 1.5 + R.uniform(0, .12)), R.uniform(.06, .12), M("#33383f", .4, coat=.4), (1, 1, .5), seg=12)
        [ball((math.cos(a) * d, math.sin(a) * d, z0 + .12), .1, M("#a08a6c", .7), seg=12) for a, d in ((R.uniform(0, 6.28), 1.15 * math.sqrt(R.random())) for _ in range(40))]
    tank((0, 0, 0), 1.4, 1.9, "#9ed6e2", .8, lid=False, bits=bits); iso(n, z=1.2, o=6.2)


def rounder(n):
    paper(); base(); R = random.Random(2); m = M("#3b4048", .42, coat=.35)
    for i in range(7): a = i * .9; q = ((-1.55 + math.cos(a) * .5, .1 + math.sin(a) * .9, .32 + (i % 3) * .28)); box(q, (.75, .52, .14), m, r=.03, rot=(R.uniform(-30, 30), R.uniform(-30, 30), R.uniform(0, 180)))
    arrow((-.55, 0, .7), (.45, 0, .7), .055, M("#262b33", .5), hl=.34, head=2.4)
    for x, y, z, r in ((1.15, .5, .4, .4), (1.95, .2, .38, .38), (1.35, -.5, .42, .42), (1.6, .05, 1.02, .4), (2.1, -.55, .3, .3)): ball((x, y, z), r, bumpy("#3b4048", .42, 4, .3, "noise", coat=.3), (1, 1, .94))
    iso(n, z=.75)


def purify(n):
    paper(); base(); tank((-.6, .2, 0), 1.0, 1.9, "#d9efc7", .7, motor=True); heap((1.45, -.75, 0), .7, .55, "#2b2f35", .035, 260, spec=.4); iso(n, z=1.35, o=6.4)


def coke(n): paper(); base(); rocks((0, 0, 0), 60, .3, ["#1f2226", "#2c3035", "#3a3f46"], 1.6, 12, 1.2); iso(n)


def grind(n):
    paper(); base(); m = M(W, .35, coat=.4); cyl((0, .2, 2.35), 1.0, .8, m, r2=1.25, bevel=.05); cyl((0, .2, 2.72), 1.16, .06, M("#2c3035", .8), bevel=0); box((0, .2, 1.45), (2.1, 1.4, 1.1), m, r=.1)
    for sx in (-1, 1): cyl((sx * .42, -.52, 1.45), .38, .1, STEEL(), rot=(90, 0, 0), bevel=.03); [box((sx * .42 + math.cos(a) * .4, -.55, 1.45 + math.sin(a) * .4), (.16, .08, .12), STEEL(), r=.02, rot=(0, -math.degrees(a), 0)) for a in (2 * math.pi * i / 10 for i in range(10))]
    [rod((sx * .85, .2 + sy * .5, 0), (sx * .85, .2 + sy * .5, 1.0), .08, M(G2, .4)) for sx in (-1, 1) for sy in (-1, 1)]; heap((0, .1, 0), .72, .55, "#2c3035", .04, 240); iso(n, z=1.45, o=6.4)


def graphitize(n):
    paper(); base(2.7); box((0, .3, .85), (3.9, 1.7, 1.5), M("#8f98a3", .7), r=.08); box((0, .3, 1.62), (3.5, 1.3, .1), M(DK, .7), r=.03); glow((0, .3, 1.66), (3.1, .95, .08), "#ffd27a", 4.0)
    [cyl((x, .3, 1.72), .3, .5, M("#ffb347", .5, emit=2.6), bevel=.05) for x in (-1.1, -.37, .37, 1.1)]
    for sx in (-1, 1): cyl((sx * 2.2, .3, .95), .28, .9, M("#cf7f45", .3, metal=.8), rot=(0, 90, 0), bevel=.04); pipe([(sx * 2.6, .3, .95), (sx * 2.75, -.4, .7), (sx * 2.5, -1.2, .12), (sx * 1.6, -1.5, .1)], .09, M("#2b2f36", .5))
    iso(n, z=1.05, o=6.9)


def pitch(n): paper(); base(); [None for _ in ()]; _pp(); iso(n, z=1.3, o=4.6)


def _pp():
    with group((0, 0, 1.35), (0, 0, 0), .4): ball((0, 0, 0), 2.45, bumpy("#4a515c", .45, 3.4, .35, "noise", coat=.3), seg=64); _shell(2.95, "#23262b", .14, 1)


# ── 전해액·분리막·재활용 ───────────────────────────────────────────
def column(n):
    paper(); base(); cyl((-.5, .2, 1.65), .5, 3.1, GLASS(), bevel=.12); [cyl((-.5, .2, .5 + i * .46), .48, .06, STEEL(), bevel=.01) for i in range(6)]; cyl((-.5, .2, .9), .46, 1.5, M("#a8dbe6", .12, coat=.7, alpha=.7), bevel=.08); elbow((-.5, .2, 3.2), (1.2, -.4, 1.35), .07); cyl((1.2, -.4, .65), .55, 1.3, GLASS(), bevel=.1); cyl((1.2, -.4, .45), .52, .8, M("#c9ecf4", .1, coat=.7, alpha=.75), bevel=.08); iso(n, z=1.75, o=6.8)


def dissolve(n):
    paper(); base(); tank((0, .1, 0), 1.25, 1.9, "#a8dbe6", .72, lid=False, motor=False); R = random.Random(5); [box((R.uniform(-.75, .75), R.uniform(-.6, .7), R.uniform(.7, 1.6)), (.17,) * 3, M("#ffffff", .3, coat=.6), r=.03, rot=[R.uniform(0, 90) for _ in range(3)]) for _ in range(16)]
    with group((1.1, -.1, 2.95), (0, -48, 0)): cyl((0, 0, 0), .45, .9, M("#ffffff", .4, coat=.3), bevel=.06); cyl((0, 0, .46), .4, .04, M("#eef2f6", .7), bevel=0)
    [box((R.uniform(.25, .65), R.uniform(-.2, .3), 2.0 + i * .13), (.12,) * 3, M("#ffffff", .3, coat=.6), r=.02, rot=[R.uniform(0, 90) for _ in range(3)]) for i in range(7)]; iso(n, z=1.6, o=6.4)


def additive(n):
    paper(); base(); tank((0, .1, 0), 1.25, 1.9, "#a8dbe6", .72, lid=False); 
    with group((.25, -.1, 3.0)): cyl((0, 0, .35), .13, .9, GLASS(), bevel=.03); cyl((0, 0, .2), .11, .55, M("#9a7bea", .15, coat=.6, alpha=.9), bevel=.02); cyl((0, 0, -.2), .05, .3, GLASS(), r2=.11, bevel=0); ball((0, 0, 1.0), .22, M("#e0608a", .5), (1, 1, 1.4))
    [ball((.25, -.1, z), r, M("#9a7bea", .12, coat=1), (1, 1, 1.3), seg=20) for z, r in ((2.5, .09), (2.1, .08))]; ball((.25, -.1, 1.72), .42, M("#b8a0f2", .3, alpha=.55), (1, 1, .28)); iso(n, z=1.75, o=6.6)


def moisture(n):
    paper(); base(); box((-.55, .3, .85), (2.0, 1.2, 1.5), M(W, .35, coat=.4), r=.1); box((-.55, -.32, 1.05), (1.35, .05, .62), M("#1f3b46", .2, coat=.8), r=.03); [box((-1.0 + i * .22, -.36, .9 + .12 * k), (.13, .03, .07), M("#6ff0c2", .4, emit=1.4), r=.01) for i in range(5) for k in range(1 + (i * 2) % 4)]
    cyl((1.35, -.45, .62), .34, 1.15, GLASS(), bevel=.05); cyl((1.35, -.45, .42), .31, .7, M("#a8dbe6", .1, coat=.7, alpha=.78), bevel=.04); pipe([(1.35, -.45, 1.1), (1.3, -.3, 1.75), (.7, .1, 1.8), (.35, .3, 1.62)], .04, M(G2, .4)); iso(n, z=.95)


def drums(n):
    paper(); base()
    for x, y in ((-1.05, .5), (.35, .75), (-.3, -.7), (1.25, -.35)):
        cyl((x, y, .78), .6, 1.5, M("#b9c4cf", .25, metal=.7), bevel=.05); [pipe([(x + math.cos(a) * .61, y + math.sin(a) * .61, z) for a in (2 * math.pi * i / 18 for i in range(18))], .035, M("#9aa7b5", .3, metal=.7), cyclic=True) for z in (.5, 1.05)]; cyl((x + .25, y - .2, 1.56), .1, .09, M("#e0608a", .4), bevel=.02)
    iso(n, z=.9)


def film(pts, w, c="#f4f7fa", a=.95, y=0):
    """얇은 필름 — xz 평면의 길(pts)을 y 방향으로 넓힌다. w 는 숫자나 점마다의 폭"""
    ws = w if isinstance(w, list) else [w] * len(pts); vs = [(p[0], y + s * k / 2, p[1]) for p, k in zip(pts, ws) for s in (-1, 1)]
    o = mesh(vs, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(pts) - 1)], M(c, .3, coat=.4, alpha=a), smooth=True); m = o.modifiers.new("s", "SOLIDIFY"); m.thickness = .03


def roll(x, z, r, w, c="#c3ccd6", y=0, metal_=.7): cyl((x, y, z), r, w, M(c, .25, metal=metal_), rot=(90, 0, 0), bevel=.03)


def extrude_film(n):
    paper(); base(2.6); box((-1.5, .1, 1.95), (1.1, 1.5, .6), M(W, .35, coat=.4), r=.08); cyl((-1.65, .1, 2.6), .3, .8, M("#e8c65a", .4, coat=.3), r2=.55, bevel=.04); box((-1.2, .1, 1.55), (.24, 1.7, .3), STEEL(), r=.04)
    film([(-1.2, 1.4), (-1.15, .95), (-.95, .62), (-.6, .5), (.2, .5), (1.0, .5), (1.9, .5)], 1.45, "#f6e7ae", .92, .1); roll(-.75, .24, .26, 1.8, y=.1); roll(.4, .24, .24, 1.8, y=.1); roll(1.6, .24, .24, 1.8, y=.1); iso(n, z=1.25, o=6.4)


def mixoil(n): paper(); base(); tank((0, .1, 0), 1.25, 1.9, "#f2d777", .72, motor=True); iso(n, z=1.45, o=6.4)


def stretch(n):
    paper(); base(2.75); film([(-2.2, .7), (-1.2, .7), (.6, .7), (2.2, .7)], [1.0, 1.05, 2.7, 2.7], "#f4f7fa", .95)
    for s in (-1, 1): arrow((1.4, s * 1.45, .74), (1.4, s * 2.15, .74), .05, M("#d8453b", .5), hl=.3, head=2.6); [box((x, s * (.55 + (x + 1.2) / 1.8 * .82 if x < .6 else 1.37), .76), (.14, .2, .16), M("#4a78e8", .4), r=.03) for x in (-1.1, -.55, 0, .6, 1.2, 1.8)]
    arrow((2.1, 0, .82), (2.75, 0, .82), .05, M("#d8453b", .5), hl=.3, head=2.6); iso(n, z=.6, o=6.6, el=36)


def bath(n):
    paper(); base(2.6); b = GLASS(); box((0, .1, .6), (2.7, 1.9, 1.1), b, r=.06); box((0, .1, .45), (2.6, 1.8, .78), M("#a8dbe6", .1, coat=.7, alpha=.6), r=.05)
    film([(-2.3, 1.5), (-1.45, 1.5), (-1.1, 1.3), (-.9, .55), (-.6, .32), (.6, .32), (.9, .55), (1.1, 1.3), (1.45, 1.5), (2.3, 1.5)], 1.4, "#f4f7fa", .96, .1); roll(-1.25, 1.34, .16, 1.7, y=.1); roll(1.25, 1.34, .16, 1.7, y=.1); roll(-.72, .46, .15, 1.6, y=.1); roll(.72, .46, .15, 1.6, y=.1)
    R = random.Random(8); [ball((R.uniform(-1, 1), R.uniform(-.7, .9), R.uniform(.4, .85)), R.uniform(.05, .1), M("#f2c94c", .15, coat=1), seg=16) for _ in range(26)]; iso(n, z=1.0, o=6.2)


def ccs_roll(n): paper(); base(); roll(0, 1.05, .95, 1.9, "#f7f9fb", .1, 0); roll(0, 1.05, .28, 2.1, "#8a94a0", .1, .3); film([(.0, .1), (.9, .08), (2.1, .06)], 1.86, "#f7f9fb", 1, .1); box((-.0, .1, .06), (1.6, 2.2, .1), M(G1, .5), r=.03); iso(n, z=.85)


def dryfilm(n): paper(); base(2.7); film([(-2.3, .7), (-.9, .7), (.4, .7), (2.3, .7)], [1.7, 1.7, 1.55, 1.5], "#eef2f6", .96); [box((x, 0, .72), (.02 + .02 * i, 1.4, .02), M("#7f95a8", .8), r=0) for i, x in enumerate((.35, .62, .9, 1.2, 1.52, 1.86, 2.2))]; roll(-2.0, .95, .2, 2.0); roll(-2.0, .44, .2, 2.0); arrow((2.2, 0, .85), (2.95, 0, .85), .05, M("#d8453b", .5), hl=.3, head=2.6); arrow((-2.2, -1.25, .85), (-2.95, -1.25, .85), .05, M("#d8453b", .5), hl=.3, head=2.6); iso(n, z=.55, o=6.8, el=36)


def anneal(n): paper(); base(2.7); box((0, .1, 1.0), (2.6, 2.0, 1.3), M(W, .4, coat=.3), r=.1); glow((-1.31, .1, .82), (.05, 1.5, .26), "#ffab4d", 2.4); film([(-2.6, .82), (-1.3, .82), (1.3, .82), (2.6, .82)], 1.4, "#eef2f6", .96, .1); iso(n, z=.95, o=6.6)


def packopen(n):
    paper(); base(2.7); box((0, .1, .3), (3.4, 2.1, .5), M("#5c6775", .5), r=.08); [box((-1.15 + i * .77, .1 + s * .48, .66), (.66, .84, .36), M("#4a78e8" if (i + s) % 2 else "#5b88f2", .4, coat=.4), r=.05) for i in range(4) for s in (-1, 1)]
    with group((.9, -.6, 2.1), (0, -24, 20)): cyl((0, 0, .5), .17, .8, M("#ffb020", .4, coat=.4), bevel=.06); cyl((0, 0, -.35), .05, 1.1, STEEL(), bevel=.01)
    with group((-.7, .6, 1.6), (0, 14, 0)): box((0, 0, 0), (3.0, 1.9, .08), M("#c3ccd6", .3, metal=.6), r=.03)
    iso(n, z=1.05, o=6.6)


def shred(n):
    paper(); base(2.6); m = M(W, .35, coat=.4); box((0, .2, 2.5), (2.2, 1.6, .7), m, r=.06); box((0, .2, 2.82), (1.95, 1.35, .1), M(DK, .6), r=.02)
    for y in (-.15, .55): cyl((0, y, 1.75), .3, 2.2, STEEL(), rot=(0, 90, 0), bevel=.03); [box((-.95 + i * .27, y + math.cos(i) * .32, 1.75 + math.sin(i) * .32), (.12, .2, .2), STEEL(), r=.02, rot=(i * 40, 0, 0)) for i in range(8)]
    [box((x, .2, 1.3), (.14, 1.6, 2.4), M(G1, .5), r=.03) for x in (-1.2, 1.2)]; R = random.Random(9); [box((R.uniform(-.9, .9), R.uniform(-.6, .9), .1 + R.uniform(0, .5) * R.random()), (.24, .15, .05), M(R.choice(["#d98a56", "#dfe5ec", "#33383f", "#4a78e8", "#f4f7fa"]), .4, metal=.2), r=.01, rot=[R.uniform(0, 90) for _ in range(3)]) for _ in range(80)]
    [box((R.uniform(-.7, .7), R.uniform(-.2, .6), 2.95 + R.uniform(0, .3)), (.55, .3, .2), M("#4a78e8", .4, coat=.4), r=.04, rot=[R.uniform(0, 60) for _ in range(3)]) for _ in range(4)]; iso(n, z=1.55, o=6.8)


def blackmass(n): paper(); base(); dish((0, .1, 0), 1.6); heap((0, .1, .16), 1.6, 1.15, "#17191c", .055, 700); iso(n, z=.85)


def acid(n):
    paper(); base(2.6)
    for x, c in ((-1.45, "#7ab8e8"), (0, "#e0608a"), (1.45, "#4fb58a")): tank((x, .1, 0), .62, 1.7, c, .75)
    [elbow((x, .1, 2.2), (x + 1.45, .1, 2.2), .055) for x in (-1.45, 0)]; iso(n, z=1.3, o=6.6)


def newraw(n):
    paper(); base()
    for (x, y), c in zip(((-1.2, .5), (.15, -.85), (1.3, .55)), ("#4fb58a", "#e0608a", "#fbfcfd")): dish((x, y, 0), .62); heap((x, y, .14), .62, .52, c, .035, 200, spec=.3)
    iso(n, z=.6)


ALL = dict(mine=mine, smelt=smelt, sulf=sulf, coprec=coprec, precursor=precursor, limix=limix, kiln=lambda n: kiln(n, "#5fa8e8"), kiln_n2=lambda n: kiln(n, "#8f98a3"), cathode=cathode_done, raws=raws, mill=mill, ccoat=ccoat, gore=gore, flot=flot, rounder=rounder, purify=purify, coke=coke, grind=grind, graphitize=graphitize, pitch=pitch,
           column=column, dissolve=dissolve, additive=additive, moisture=moisture, drums=drums, mixoil=mixoil, exfilm=extrude_film, stretch=stretch, bath=bath, ccs=ccs_roll, anneal=anneal, dryfilm=dryfilm, packopen=packopen, shred=shred, blackmass=blackmass, acid=acid, newraw=newraw)
if __name__ == "__main__": main({f"p_{k}": f for k, f in ALL.items()})
