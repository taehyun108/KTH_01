from parts import *


def particle(R=3.0, cut=True, seed=1, c="#5a6a8a", c2="#7f8fb0", grain=.3, wedge=None, crack=False, cols=None, cols2=None):
    """1차 입자가 뭉친 양극재 2차 입자 — 한쪽을 잘라 속을 보인다"""
    rnd = random.Random(seed); r = R; wedge = wedge or (lambda p: p.x > .05 and p.y < -.05 and p.z > .05)
    mo, mi = [M(x, .5, coat=.15) for x in (cols or (c, "#52617f", "#647493"))], [M(x, .5) for x in (cols2 or (c2, "#8f9fc0", "#7385a8"))]
    while r > .25:
        n = max(6, int(4 * math.pi * r * r / (grain * grain * 3.1))); g = math.pi * (3 - math.sqrt(5)); ph = rnd.uniform(0, 6)
        for i in range(n):
            z = 1 - 2 * (i + .5) / n; q = math.sqrt(1 - z * z); d = V((math.cos(g * i + ph) * q, math.sin(g * i + ph) * q, z)); p = d * r
            if cut and wedge(p): continue
            if crack:   # 알갱이 사이가 벌어진 금 — 중심에서 바깥으로
                u = p.normalized()
                if any(abs(u.dot(V(v).normalized()) + .07 * math.sin(r * 5 + k)) < .085 and u.dot(V(w)) > .1 and r > .9 for k, (v, w) in enumerate((((1, 0, -.9), (.7, 0, .7)), ((1, 0, .35), (-.3, 0, 1)), ((.25, 0, 1), (-1, 0, .2)), ((1, 0, -.35), (-.3, 0, -1)), ((.45, 0, 1), (1, 0, -.4))))): continue
            edge = cut and wedge(p + V((.42, -.42, .42)))
            s = grain * rnd.uniform(.86, 1.12); ball(p, 1, rnd.choice(mi if edge or r < R - .1 else mo), (s, s * rnd.uniform(.85, 1.1), s * 1.55), _q(d), seg=14)
        r -= grain * 2.1


def _q(d): return V((0, 0, 1)).rotation_difference(d)


def bar(p, w, c="#14171c", h=.09): box(p, (w, .05, h), M(c, .9, emit=.02), r=0)


def a(n): paper(k=1.05); particle(); camera((0, 0, 0), 40, 24, 20, 120, ortho=7.6); render(n, 760, 700)


def b(n):
    paper(k=1.05); R = random.Random(4)
    for i in range(17):
        z = -1.75 + i * .215; k = math.sqrt(max(.12, 1 - (z / 2.05) ** 2)); N = 46; ph = [R.uniform(0, 6) for _ in range(4)]
        pts = [(math.cos(a_) * 3.0 * k * (1 + .07 * math.sin(3 * a_ + ph[0]) + .05 * math.sin(5 * a_ + ph[1])), math.sin(a_) * 2.5 * k * (1 + .08 * math.sin(2 * a_ + ph[2]) + .05 * math.sin(4 * a_ + ph[3]))) for a_ in (2 * math.pi * j / N for j in range(N))]
        c = bpy.data.curves.new("g", "CURVE"); c.dimensions = "2D"; c.fill_mode = "BOTH"; c.extrude = .035; c.bevel_depth = .035; c.bevel_resolution = 2; q = c.splines.new("POLY"); q.points.add(N - 1); q.use_cyclic_u = True
        for u, v in zip(q.points, pts): u.co = (*v, 0, 1)
        c.materials.append(M(R.choice(["#3b4048", "#444a53", "#33383f"]), .36, coat=.35)); o = bpy.data.objects.new("g", c); bpy.context.scene.collection.objects.link(o); o.location = (R.uniform(-.1, .1), R.uniform(-.1, .1), z); o.rotation_euler = (rad(R.uniform(-1.6, 1.6)), rad(R.uniform(-1.6, 1.6)), R.uniform(0, 6))
    camera((0, 0, .1), 40, 20, 17, 120, ortho=7.6); render(n, 760, 700)


def ec(d, roll):
    """에틸렌 카보네이트(EC) 한 분자를 방향 d 로 붙인다 — 카보닐 산소가 리튬을 본다"""
    C_, O_, H_ = M("#4b5058", .3, coat=.4), M(C["o"], .3, coat=.4), M("#f2f4f7", .3, coat=.4); B = M("#c4cad3", .4)
    at = dict(C1=(0, 0, 0), O1=(0, 1.2, 0), O2=(1.11, -.76, 0), O3=(-1.11, -.76, 0), C2=(.77, -2.16, 0), C3=(-.77, -2.16, 0), Ha=(1.17, -2.62, .89), Hb=(1.17, -2.62, -.89), Hc=(-1.17, -2.62, .89), Hd=(-1.17, -2.62, -.89))
    q = V((0, 1, 0)).rotation_difference(-d) ; q = Quaternion(d, rad(roll)) @ q; P = {k: d * (1.95 + 1.2) + q @ V(v) for k, v in at.items()}
    for k, p in P.items(): ball(p, {"C": .46, "O": .5, "H": .3}[k[0]], {"C": C_, "O": O_, "H": H_}[k[0]], seg=28)
    for x, y in (("C1", "O2"), ("C1", "O3"), ("O2", "C2"), ("O3", "C3"), ("C2", "C3"), ("C2", "Ha"), ("C2", "Hb"), ("C3", "Hc"), ("C3", "Hd")): rod(P[x], P[y], .13, B, seg=12)
    u = (P["O2"] - P["O3"]).normalized() * .16
    for s in (-1, 1): rod(P["C1"] + u * s, P["O1"] + u * s, .09, B, seg=12)
    return P


def c(n):
    paper(k=1.05); ball((0, 0, 0), .86, M(C["li"], .28, coat=.6), seg=48); T = [V(v).normalized() for v in ((1, -.35, .62), (-1, -.55, .5), (.15, .9, .35), (.05, -.45, -1.05))]
    for i, d in enumerate(T):
        P = ec(d, (20, 70, 10, 50)[i]); a_, b_ = d * .84, P["O1"] - d * .5
        for k in range(4): f = (k + .5) / 4; ball(a_ + (b_ - a_) * f, .045, M("#7c8794", .5), seg=10)
        if i == 1: mark("ec", P["C1"]); mark("o", P["O1"])
    mark("li", (0, 0, 0)); camera((0, 0, -.35), 60, 12, 14, 120, ortho=12.4); render(n, 760, 700)


def d(n):   # 분리막 — 제멋대로 얽힌 폴리에틸렌 섬유
    paper(k=1.0); R = random.Random(8); m = [M(x, .6) for x in ("#f8f9fb", "#e9edf2", "#ffffff")]
    for l in range(6):
        y = l * .36
        for i in range(26):
            a_ = R.gauss(0, .3) if R.random() < .68 else R.uniform(-1.5, 1.5); cx, cz = R.uniform(-3.4, 3.4), R.uniform(-3.2, 3.2); dx, dz = math.sin(a_), math.cos(a_)
            pipe([(cx + dx * t + dz * R.uniform(-.17, .17), y + R.uniform(-.12, .12), cz + dz * t - dx * R.uniform(-.17, .17)) for t in (-7, -5, -3, -1.5, 0, 1.5, 3, 5, 7)], R.choice((.04, .05, .06, .08, .11)), R.choice(m), caps=False)
    box((0, 2.5, 0), (9, .05, 9), M("#7f95a8", .9), r=0)
    camera((0, 0, 0), 40, 8, 6, 120, ortho=6.2); render(n, 760, 700)


if __name__ == "__main__": main({"f02_a": a, "f02_b": b, "f02_c": c, "f02_d": d})
