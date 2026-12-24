"""만화 등장인물 — 전부 이 프로젝트에서 새로 만든 캐릭터다."""
from kit import *
INK, WHITE, BLUSH = "#22252b", "#ffffff", "#ff8f8f"
C = dict(li="#43c08a", e="#ffc928", o="#f0564a", ni="#7fa07a", co="#3f6fe0", mn="#9a5fc9", fe="#c98a3a", na="#f2963a", al="#9fc3dc", p="#e8a13d", graphite="#3a3f48", cu="#cf7f45", pool="#8fd9e6")


class Ball:
    """둥근 몸 — (가로각, 세로각) 을 몸 위의 자리로 바꾼다."""
    def __init__(s, sx=1, sy=1, sz=1): s.k = (sx, sy, sz)
    def at(s, az, el, out=0):
        a, e = rad(az), rad(el); n = V((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))); p = V([n[i] * s.k[i] for i in range(3)]); n2 = V([n[i] / s.k[i] for i in range(3)]).normalized()
        return p + n2 * out, V((0, -1, 0)).rotation_difference(n2)


class Flat:
    """납작한 얼굴판 — (가로각, 세로각) 을 같은 비율의 평면 자리로 바꾼다."""
    def __init__(s, y, k=.021, z=0): s.y, s.kk, s.z = y, k, z
    def at(s, az, el, out=0): return V((az * s.kk, s.y - out, el * s.kk + s.z)), Quaternion()


def face(b, eyes="dot", mouth="smile", brows=None, look=(0, 0), gap=21, h=2, k=1.0, cheeks=True, ink=INK, white=WHITE, wide=17):
    e = M(ink, .18, coat=1); w = M(white, .3, emit=.6); lx, ly = look
    for sx in (-1, 1):
        p, q = b.at(sx * gap, h, -.02 * k)
        if eyes in ("dot", "wide"):
            g = 1.25 if eyes == "wide" else 1
            if eyes == "wide": ball(p, 1, M(white, .3), (.21 * k * g, .05 * k, .24 * k * g), q)
            c, q = b.at(sx * gap + lx * 3, h + ly * 3, (.02 if eyes == "wide" else 0) * k); ball(c, 1, e, (.125 * k, .07 * k, .175 * k), q)
            c, q = b.at(sx * gap + lx * 3 - 2.6 * k, h + ly * 3 + 4 * k, .052 * k); ball(c, .046 * k, w, seg=20)
            c, q = b.at(sx * gap + lx * 3 + 2.4 * k, h + ly * 3 - 3.6 * k, .054 * k); ball(c, .022 * k, w, seg=16)
        else:
            f = {"happy": lambda t: (t * 7.5, 5 * (1 - t * t)), "sleep": lambda t: (t * 7.5, -4 * (1 - t * t)), "flat": lambda t: (t * 7, 0), "sad": lambda t: (t * 7, -3 * (1 - t * t) - sx * t * 3)}.get(eyes)
            if f: pipe([b.at(sx * gap + f(t)[0] * k, h + f(t)[1] * k, .005)[0] for t in (-1, -.5, 0, .5, 1)], .034 * k, e)
            elif eyes == "x":
                for s in (-1, 1): pipe([b.at(sx * gap + t * 6 * k, h + s * t * 6 * k, .01)[0] for t in (-1, 0, 1)], .034 * k, e)
        if cheeks: c, q = b.at(sx * (gap + wide * k), h - 12.5 * k, -.02 * k); ball(c, 1, M(BLUSH, .6, emit=.12), (.135 * k, .035 * k, .085 * k), q)
        if brows: t0, t1 = {"up": (15, 15), "angry": (15.5, 11), "sad": (11.5, 16.5)}[brows]; pipe([b.at(sx * (gap + d * k), h + v * k, .01)[0] for d, v in ((7.5, t0), (0, (t0 + t1) / 2 + 1), (-7.5, t1))], .03 * k, e)
    y0 = h - 11.5 * k; arc = lambda wd, dp: [b.at(t * wd * k, y0 - dp * k * (1 - t * t), .006)[0] for t in (-1, -.6, -.2, .2, .6, 1)]
    if mouth == "smile": pipe(arc(8, 5.5), .03 * k, e)
    elif mouth == "sad": pipe(arc(6.5, -4.5), .03 * k, e)
    elif mouth == "flat": pipe(arc(6, 0), .03 * k, e)
    elif mouth == "wavy": pipe([b.at(t * 9 * k, y0 + 1.6 * k * math.sin(t * 8), .006)[0] for t in (i / 5 for i in range(-5, 6))], .028 * k, e)
    elif mouth == "o": c, q = b.at(0, y0 - 2 * k, -.01 * k); ball(c, 1, M("#7a2430", .4), (.075 * k, .03 * k, .095 * k), q)
    elif mouth == "open":
        n = 14; pts = [b.at(math.cos(t) * 9.5 * k, y0 + (1.5 if math.sin(t) > 0 else 12.5) * k * math.sin(t), .012 * k) for t in (2 * math.pi * i / 40 for i in range(40))]
        c = b.at(0, y0 - 4 * k, .02 * k)[0]; mesh([p for p, _ in pts] + [c], [(i, (i + 1) % 40, 40) for i in range(40)], M("#7a2430", .5), smooth=True)
        tp = [b.at(math.cos(t) * 5.6 * k, y0 - 8.3 * k + 3.2 * k * math.sin(t), .022 * k)[0] for t in (2 * math.pi * i / 30 for i in range(30))]; mesh(tp + [b.at(0, y0 - 8.3 * k, .035 * k)[0]], [(i, (i + 1) % 30, 30) for i in range(30)], M("#ff7d86", .5), smooth=True)


def limb(a, b, m, r=.085, bend=(0, 0, 0), end=.15):
    a, b = V(a), V(b); pipe([a, (a + b) / 2 + V(bend), b], r, m)
    if end: ball(b, end, m, seg=24)


def sign(kind, p, k, m, rot=None):
    """+ / − 표지"""
    with group(p, rot or (0, 0, 0)):
        box((0, 0, 0), (k, k * .34, k * .34), m, r=k * .12)
        if kind == "+": box((0, 0, 0), (k * .335, k * .36, k), m, r=k * .12)


ARMS = {"down": ((-1.18, -.15, -.62), (1.18, -.15, -.62)), "wave": ((-1.18, -.15, -.62), (1.42, -.2, .72)), "up": ((-1.32, -.15, .78), (1.32, -.15, .78)), "point": ((-1.18, -.15, -.62), (1.62, -.45, .12)),
        "hips": ((-.98, -.42, -.38), (.98, -.42, -.38)), "front": ((-.55, -1.18, -.42), (.55, -1.18, -.42)), "pointL": ((-1.62, -.45, .12), (1.18, -.15, -.62)), "waveL": ((-1.42, -.2, .72), (1.18, -.15, -.62)), "chin": ((-.98, -.42, -.42), (.5, -1.06, -.5)), "hold": ((-1.05, -.7, -.1), (1.05, -.7, -.1))}


def body(p, yaw, s, col, arms="down", legs=True, k=(1, 1, .97), tilt=0, pitch=0, dark=None, coat=.35, sss=0, rough=.38):
    """둥근 몸 하나를 만들고 묶음을 돌려준다(안에서 얼굴을 그린다)."""
    m = M(col, rough, coat=coat, sss=sss); g = group(p, (pitch, tilt, yaw), s)
    with g:
        ball((0, 0, 0), 1, m, k, seg=64)
        if arms:
            for i, h in enumerate(ARMS[arms] if isinstance(arms, str) else arms):
                sx = -1 if i == 0 else 1; limb((sx * .9 * k[0], -.1, -.12), h, m, bend=(sx * .16, -.05, -.1 if h[2] < .3 else -.22))
        if legs:
            for sx in (-1, 1): d = 0 if legs is True else legs[0 if sx < 0 else 1]; pipe([(sx * .36, 0, -.85 * k[2]), (sx * .38, -.02 - d * .5, -1.22)], .1, m); ball((sx * .39, -.1 - d * .55, -1.27), .19, m, (1, 1.35, .72), seg=24)
    return g


def lio(p=(0, 0, 0), yaw=0, s=1, eyes="dot", mouth="smile", brows=None, arms="down", look=(0, 0), legs=True, tilt=0, pitch=0, plus=True, **kw):
    """리오 — 리튬 이온(Li⁺). 머리에 + 새싹이 있다."""
    with body(p, yaw, s, C["li"], arms, legs, tilt=tilt, pitch=pitch):
        face(Ball(1, 1, .97), eyes, mouth, brows, look, **kw)
        pipe([(0, 0, .9), (.03, 0, 1.1), (.0, 0, 1.24)], .055, M("#2c8f64", .5))
        if plus: sign("+", (0, 0, 1.46), .46, M("#fff3c4", .35, coat=.5), (0, 0, 0))


def jjirit(p=(0, 0, 0), yaw=0, s=.62, eyes="dot", mouth="smile", brows=None, arms="down", look=(0, 0), legs=True, tilt=0, pitch=0, **kw):
    """찌릿 — 전자(e⁻). 작고 노랗고, 머리에 번개 두 가닥."""
    with body(p, yaw, s, C["e"], arms, legs, tilt=tilt, pitch=pitch):
        face(Ball(1, 1, .97), eyes, mouth, brows, look, **kw); m = M("#ff9f1c", .35, coat=.5)
        bolt = [(0, 0), (.2, .34), (.07, .34), (.26, .78), (-.12, .28), (.02, .28), (-.14, 0)]
        for sx in (-1, 1): extrude([(sx * x * 1.15, z * 1.05) for x, z in bolt], .13, m, (sx * .34, 0, .86), (0, sx * 16, 0))
        sign("-", (0, -.99, .56), .3, M("#ffffff", .4), (-32, 0, 0))


def poni(p=(0, 0, 0), yaw=0, s=1, eyes="dot", mouth="smile", brows=None, arms="down", look=(0, 0), legs=True, tilt=0, pitch=0, bat=.8, shell="#5b7cfa", **kw):
    """폰이 — 묻기 좋아하는 휴대폰. 화면이 얼굴이고 배터리 눈금이 보인다."""
    m = M(shell, .3, coat=.6); g = group(p, (pitch, tilt, yaw), s)
    with g:
        box((0, 0, 0), (1.72, .42, 2.7), m, r=.2, seg=7); box((0, -.2, 0), (1.5, .06, 2.46), M("#fdfefe" if bat > .15 else "#eef2f7", .16, coat=.8, emit=.32), r=.028)
        box((0, .24, .92), (.62, .1, .5), M("#33406b", .3), r=.05); ball((-.14, .3, .98), .1, M("#101420", .1, coat=1), (1, .5, 1)); ball((.14, .3, .98), .1, M("#101420", .1, coat=1), (1, .5, 1))
        face(Flat(-.232, .0225, .1), eyes, mouth, brows, look, gap=16, h=6, k=1.0, wide=10, **kw)
        c = "#37b679" if bat > .5 else "#ffb020" if bat > .15 else "#ef4b43"
        box((0, -.235, -.86), (.86, .03, .3), M("#c3ccd8", .5), r=.012); box((0, -.245, -.86), (.8, .03, .24), M("#ffffff", .5), r=.012); box((.46, -.235, -.86), (.07, .03, .13), M("#c3ccd8", .5), r=.012)
        w = max(.05, .74 * bat); box((-.37 + w / 2, -.258, -.86), (w, .03, .18), M(c, .4, emit=.25), r=.012)
        if arms:
            for i, h in enumerate(ARMS[arms] if isinstance(arms, str) else arms):
                sx = -1 if i == 0 else 1; limb((sx * .84, 0, -.1), (h[0] * 1.02, h[1], h[2] + .05), m, bend=(sx * .16, -.05, -.12 if h[2] < .3 else -.22))
        if legs:
            for sx in (-1, 1): d = 0 if legs is True else legs[0 if sx < 0 else 1]; pipe([(sx * .42, 0, -1.3), (sx * .44, -.02 - d * .5, -1.62)], .105, m); ball((sx * .45, -.1 - d * .55, -1.68), .2, m, (1, 1.35, .72), seg=24)
    return g


# ── 네 식구와 이웃들 ───────────────────────────────────────────────
def building(p=(0, 0, 0), yaw=0, s=1, eyes="dot", mouth="smile", brows=None, arms="down", look=(0, 0), tilt=0, legs=True, **kw):
    """양극이 — 파란 층층 아파트에 얼굴이 달린 양극재"""
    m = M("#4a78e8", .36, coat=.35); lite = M("#cfe0ff", .5); g = group(p, (0, tilt, yaw), s)
    with g:
        for i in range(4): box((0, 0, -1.02 + i * .68), (2.2, 1.3, .34), m, r=.1)
        box((0, .02, 0), (2.02, 1.12, 2.1), lite, r=.06)
        for i in range(4):
            for k in range(6): ball((-.9 + k * .36, -.655, -1.02 + i * .68), .055, M(C["o"], .4, coat=.4), seg=16)
        box((0, -.62, .02), (1.62, .14, 1.12), m, r=.1); face(Flat(-.695, .021, -.02), eyes, mouth, brows, look, gap=17, h=5, wide=11, **kw)
        sign("+", (0, 0, 1.5), .5, M("#ff5d5d", .4, coat=.4)); _limbs(m, arms, legs, 1.1, -.05, .42, -1.2)
    return g


def shelfy(p=(0, 0, 0), yaw=0, s=1, eyes="dot", mouth="smile", brows=None, arms="down", look=(0, 0), tilt=0, legs=True, guests=0, **kw):
    """흑연 할머니 — 까만 책장에 얼굴이 달린 음극재"""
    m = M(C["graphite"], .42, coat=.3); g = group(p, (0, tilt, yaw), s)
    with g:
        for i in range(6): box((0, 0, -1.15 + i * .46), (2.0, 1.2, .16), m, r=.06)
        for x in (-.92, .92): box((x, 0, 0), (.16, 1.2, 2.4), m, r=.05)
        box((0, .5, 0), (1.9, .1, 2.3), M("#59616e", .6), r=.02)
        for i in range(guests): k = i % 3; l = [0, 3, 4][i // 3 % 3]; ball((-.5 + k * .5, -.35, -.95 + l * .46), .15, M(C["li"], .38, coat=.35), seg=24)
        box((0, -.58, .06), (1.7, .16, .98), M("#4b5260", .45, coat=.2), r=.09); face(Flat(-.665, .021, .0), eyes, mouth, brows, look, gap=17, h=5, wide=11, ink="#101318", **kw)
        sign("-", (0, 0, 1.42), .5, M("#ffffff", .4, coat=.4)); _limbs(m, arms, legs, 1.0, -.05, .4, -1.2)
    return g


def _limbs(m, arms, legs, x, z, lx, lz, r=.095):
    if arms:
        for i, h in enumerate(ARMS[arms] if isinstance(arms, str) else arms): sx = -1 if i == 0 else 1; limb((sx * x, -.1, z), (h[0] + sx * (x - .9), h[1] - .1, h[2] + .05), m, r, bend=(sx * .16, -.05, -.12 if h[2] < .3 else -.22))
    if legs:
        for sx in (-1, 1): pipe([(sx * lx, 0, lz), (sx * (lx + .02), -.02, lz - .32)], r + .01, m); ball((sx * (lx + .03), -.1, lz - .38), .2, m, (1, 1.35, .72), seg=24)


def drop(p=(0, 0, 0), yaw=0, s=1, eyes="dot", mouth="smile", brows=None, arms="down", look=(0, 0), tilt=0, legs=True, col="#62c9de", **kw):
    """방울이 — 물방울 모양 전해액"""
    m = M(col, .12, coat=1); g = group(p, (0, tilt, yaw), s)
    with g:
        ball((0, 0, 0), 1, m, (1, 1, .97), seg=64)
        n, k = 40, 14; vs = [(math.cos(a) * r, math.sin(a) * r, z) for r, z in ((.93 * (1 - t) ** .82 * (1 + .1 * math.sin(t * 3.1)), .36 + 1.22 * t) for t in (i / k for i in range(k + 1))) for a in (2 * math.pi * j / n for j in range(n))]
        mesh(vs, [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(k) for j in range(n)], m, smooth=True)
        face(Ball(1, 1, .97), eyes, mouth, brows, look, h=-4, **kw); _limbs(m, arms, legs, .9, -.12, .36, -.84)
    return g


def gate(p=(0, 0, 0), yaw=0, s=1, eyes="dot", mouth="flat", brows="angry", arms="down", look=(0, 0), tilt=0, legs=True, shut=False, col="#fff7fa", **kw):
    """막이 — 구멍이 송송 난 흰 문, 분리막"""
    f, m = M("#f29ab5", .4, coat=.4), M(col, .5); g = group(p, (0, tilt, yaw), s)
    with g:
        box((0, .06, 0), (1.9, .12, 2.5), m, r=.05)
        for x in (-1, 1): rod((x, 0, -1.28), (x, 0, 1.28), .13, f, caps=True)
        for z in (-1.28, 1.28): rod((-1, 0, z), (1, 0, z), .13, f, caps=True)
        for i in range(6):
            for j in range(8):
                x, z = -.75 + i * .3, -1.05 + j * .3
                if abs(z - .16) < .52 and abs(x) < .78: continue
                ball((x, .0, z), .085 if not shut else .03, M("#7d5a68" if not shut else "#d9b9c4", .6), (1, .3, 1), seg=16)
        box((0, -.05, .16), (1.62, .14, 1.0), m, r=.07); face(Flat(-.13, .021, .1), eyes, mouth, brows, look, gap=17, h=5, wide=11, **kw); _limbs(f, arms, legs, 1.08, -.05, .5, -1.3)
    return g


def sodi(p=(0, 0, 0), yaw=0, s=1.25, eyes="dot", mouth="smile", brows=None, arms="down", look=(0, 0), legs=True, tilt=0, pitch=0, **kw):
    """소디 — 리오보다 덩치 큰 나트륨 이온(Na⁺). 소금 알갱이 모자를 썼다."""
    with body(p, yaw, s, C["na"], arms, legs, tilt=tilt, pitch=pitch):
        face(Ball(1, 1, .97), eyes, mouth, brows, look, **kw); w = M("#ffffff", .25, coat=.8)
        for x, z, r, k in ((-.24, 1.0, 18, .4), (.24, 1.02, -14, .44), (.0, 1.3, 30, .38)): box((x, -.05, z), (k, k, k), w, r=.05, rot=(8, r, r))


def sili(p=(0, 0, 0), yaw=0, s=1, eyes="dot", mouth="smile", brows=None, arms="down", look=(0, 0), legs=True, tilt=0, cracks=False, col="#cfa678", **kw):
    """실리 — 많이 먹으면 부풀어 오르는 실리콘"""
    with body(p, yaw, s, col, arms, legs, tilt=tilt, rough=.5):
        face(Ball(1, 1, .97), eyes, mouth, brows, look, **kw)
        for az, el, r in ((-46, 42, .09), (30, 52, .12), (58, 22, .07), (-62, -18, .1), (50, -34, .11)): q, o = Ball(1, 1, .97).at(az, el, -.02); ball(q, 1, M("#b58858", .6), (r, .03, r), o, seg=20)
        if cracks:
            for az, el in ((-28, 40), (34, 34), (58, -6), (-60, 6)):
                pts = [Ball(1, 1, .97).at(az + dx * 7, el - k * 7, .004)[0] for k, dx in enumerate((0, 1, -.6, .9, -.2))]
                for a, b in zip(pts, pts[1:]): rod(a, b, .028, M("#4a3018", .7), caps=True, seg=10)
