"""통상현황 만화 36컷 — tcN_M 은 N장(0은 첫머리)의 M번째 컷. 바뀌는 세율·날짜는 그림에 넣지 않고 말풍선(content/trade/comic.txt)에만 적는다.
  KIT_Q=0.36 python art/trade/scenes.py tc0_1      초안        python art/trade/scenes.py tc0_1      마지막 품질"""
from stagecraft import *
UP, HAPPY = dict(arms="up", mouth="open"), dict(arms="up", eyes="happy", mouth="open")


def heap_(x, y, n=26, col="#2b2f38", r=.24, seed=1, w=1.0):
    R = random.Random(seed); [ball((x + R.gauss(0, .5) * w * (1 - i / n * .75), y + R.gauss(0, .3), F + r * .8 + i / n * 1.15), r * R.uniform(.8, 1.15), M(col, .35, coat=.5), seg=20) for i in range(n)]


# ── 0. 나라마다 쓰는 무기가 다르다 ───────────────────────────────
def a1(n):
    set_("#dcebf8"); [board(s, x, 2.4, c, z=z) for s, x, c, z in (("미국", -4.2, US, 1.9), ("중국", -1.5, CN, 2.35), ("유럽", 1.3, EU, 2.35), ("한국", 4.1, KR, 1.9))]
    P(-1.5, -.6, .95, yaw=10, arms=None, eyes="wide", mouth="wavy", brows="sad"); paperx((-1.42, -1.65, -.62), 6, .84, 14); L(2.5, -.9, .72, yaw=-18, arms="wave", mouth="open"); view(n, 0, .35)
def a2(n):
    set_("#fde9b8"); board("미국", 0, 2.6, US, z=2.5, h=1.05, size=.72); [coins((-4.1 + i * .95, -.2 + (i % 2) * .5, F), k, .42, i) for i, k in enumerate((5, 8, 11))]; E_(-1.35, -1.0, .6, yaw=-20, **HAPPY)
    bar(5.2, .4, n=9, k=.5); G(3.7, -1.0, .8, yaw=-12, brows="angry", mouth="open", arms=((-1.75, -.4, .35), (1.18, -.15, -.62))); P(.95, -1.3, .52, yaw=10, eyes="wide", mouth="o", arms="chin"); view(n, 0, .35)
def a3(n):
    set_("#f7dcd6"); board("중국", -3.6, 2.4, CN, z=2.4); box((.8, 1.4, .25), (5.4, 1.9, 3.6), M("#e9d9c6", .6), r=.1); box((.8, 1.4, 2.15), (5.9, 2.3, .3), M(CN, .45, coat=.4), r=.1); tag("흑연, 희토류", .8, .36, 1.45, size=.46, w=3.0)
    for sx in (-1, 1): box((.8 + sx * .92, .42, -.35), (1.75, .12, 2.3), M("#8c5a3c", .5, coat=.2), r=.05)
    pipe([(-.7, .22, -.2), (.8, .1, -.45), (2.3, .22, -.2)], .07, M("#9aa7b5", .25, metal=.7)); lock((.8, -.05, -.62), .95); P(-3.0, -1.2, .66, yaw=24, arms=((-1.18, -.15, -.62), (1.5, -.5, .4)), mouth="sad", brows="sad"); key((4.7, -.6, .55), .8, (0, 18, 0)); L(3.9, -1.5, .5, yaw=-24, eyes="wide", mouth="o", arms=((-1.18, -.15, -.62), (1.32, -.15, .9))); view(n, .2, .35)
def a4(n):
    set_("#e6e0fb"); book((-3.0, 1.2, F), 2.8, 3.7, EU, "규칙", 1.0); board("유럽", -3.0, 1.0, EU, z=2.75, post=False, size=.5, h=.76); factory((3.0, 2.2, F), .78, wall="#f3fbf4", roof=KR); board("한국, 일본", 3.0, 1.0, KR, z=2.75, size=.5, h=.76, w=2.9, post=False)
    [coins((1.75 + i * .85, -.2, F), k, .34, i) for i, k in enumerate((2, 4, 6))]; P(-1.3, -1.4, .6, yaw=-14, arms="chin", mouth="o", look=(-6, 6)); L(.75, -1.5, .56, yaw=12, **HAPPY); view(n, 0, .45)


# ── 2. 같은 배터리, 어디서 만들었나 ─────────────────────────────
def b1(n):
    set_("#dff0e2")
    for x, s, c in ((-3.3, "중국", CN), (0, "한국", KR), (3.3, "미국", US)): cyl((x, .9, F + .3), 1.25, .6, M("#ffffff", .5), bevel=.08); board(s, x, 2.3, c, z=2.45); E_(x, .8, .78, z=F + .6, arms="wave" if x else "up", mouth="smile")
    P(-1.7, -1.6, .56, yaw=8, arms="chin", mouth="o", eyes="wide"); L(1.8, -1.6, .5, yaw=-10, mouth="open", arms="hips"); view(n, 0, .4)
def b2(n):
    set_("#fbe0dc"); road(); board("미국 세관", 0, 2.6, US, z=2.55, w=2.9); bar(-.35, .75, n=6, k=.5); bar(.35, .75, n=6, k=.5, left=False)
    E_(-2.9, -.7, .72, yaw=8, eyes="x", mouth="wavy", col=CN, arms="down"); coins((-4.45, -.9, F), 11, .42, 1); coins((-4.0, -1.5, F), 6, .42, 4); E_(3.0, -.7, .72, yaw=-8, eyes="sad", mouth="flat", col=KR, arms="down"); coins((4.4, -1.0, F), 4, .42, 2); G(0, -1.0, .74, mouth="flat", arms="front"); view(n, 0, .35)
def b3(n):
    set_("#fde9b8"); factory((-.2, 2.3, F), 1.25); board("미국", -4.6, 1.4, US, z=1.6); [E_(x, -.2, .62, yaw=y, **HAPPY) for x, y in ((-2.0, 10), (0, 0), (2.0, -10))]; [coins((x, -1.45, F), k, .36, i) for i, (x, k) in enumerate(((-1.1, 4), (.95, 7), (2.95, 5)))]
    [coin(q, .3, rot=r) for q, r in (((-2.9, -.8, 1.3), (62, 0, 20)), ((-1.0, -.9, 1.75), (70, 14, -20)), ((1.1, -.8, 1.45), (66, -12, 12)), ((3.1, -.7, 1.8), (72, 0, -14)))]; P(4.5, -1.2, .58, yaw=-22, eyes="wide", **UP); view(n, 0, .4)
def b4(n):
    set_("#e6e0fb"); road(); board("유럽", 0, 2.6, EU, z=2.55); bar(1.0, .9, up=62, n=7, left=False); bar(-1.0, .9, n=7); E_(3.0, -.6, .78, yaw=-6, col=KR, **HAPPY); tag("FTA", 4.4, -1.0, -.2, KR, "#ffffff", .5); car((-3.6, -.3, F + .06), 8, .92, CN); coins((-1.6, -1.4, F), 7, .38, 3); G(0, -.9, .68, mouth="smile", brows=None, arms="waveL"); view(n, 0, .35)


# ── 3. 상금(보조금)에는 조건이 있다 ──────────────────────────────
def c1_(n):
    set_("#e3f3e6")
    for i, (x, h, s) in enumerate(((-3.2, .7, "소재"), (0, 1.15, "셀"), (3.2, .85, "모듈"))): box((x, .8, F + h / 2), (2.3, 1.7, h), M("#ffffff", .5), r=.1); tag(s, x, .75, F + h + (1.65, 2.05, 1.55)[i], "#2fa873", "#ffffff", .46)
    for a, b, c, d in ((-3.7, .7, "#2b2f38", .32), (-2.75, .8, "#4a78e8", .32), (-3.25, 1.2, "#e9edf2", .32), (-3.2, .5, "#43c08a", .28)): ball((a, b, F + .7 + d), d, M(c, .35, coat=.5))
    E_(0, .8, .7, z=F + 1.15, legs=False, **HAPPY); [box((3.2 - .68 + i * .27, .8, F + .85 + .5), (.24, 1.1, 1.0), M("#4a78e8" if i % 2 else "#6f95f2", .35, coat=.5), r=.05) for i in range(6)]
    [coins((x, -1.1, F), k, .36, i) for i, (x, k) in enumerate(((-3.2, 2), (0, 8), (3.2, 4)))]; P(-1.65, -1.5, .5, yaw=8, eyes="wide", **UP); L(1.65, -1.5, .5, yaw=-8, arms="up", mouth="open"); view(n, 0, .3)
def c2_(n):
    set_("#fdeccd"); box((1.3, .6, F + .3), (6.2, 1.5, .6), M("#5b6573", .5), r=.08); [cyl((-1.4 + i * .6, -.17, F + .28), .17, .1, M("#c9d2dc", .3, metal=.5), rot=(90, 0, 0), bevel=.02) for i in range(10)]
    for x, c in ((-.9, "#43c08a"), (.5, "#43c08a"), (1.9, CN), (3.3, "#43c08a")): crate((x, .6, F + 1.0), .72, col="#e2b888"); [ball((x - .3 + k * .3, .45, F + 1.52), .24, M(c, .35, coat=.5), seg=24) for k in range(3)]
    G(-3.4, -.6, .86, yaw=18, brows="angry", mouth="flat", arms=((-1.18, -.15, -.62), (1.5, -.55, .25)), look=(8, 0)); glass(-1.95, -1.2, .15, .48); tag("중국 재료 비율", .9, 2.0, 2.2, "#ffffff", size=.52, w=3.7); L(4.4, -1.4, .56, yaw=-22, eyes="wide", mouth="wavy", brows="sad", arms="front"); view(n, .3, .35)
def c3_(n):
    set_("#e6e6fa")
    for i, k in enumerate((12, 9, 6, 3, 0)): x = -3.9 + i * 1.75; box((x, .6, F + .12), (1.45, 1.5, .24), M("#ffffff", .5), r=.06); coins((x, .6, F + .24), k, .5, i); tag(("100%", "75%", "50%", "25%", "0")[i], x, .5, F + .24 + k * .135 + .42, "#2fa873" if k else "#9aa7b5", "#ffffff", .4)
    P(4.5, -1.6, .56, yaw=-10, mouth="sad", brows="sad", arms="down"); L(-1.2, -1.6, .52, yaw=8, mouth="open", arms="waveL"); view(n, .35, .3)
def c4_(n):
    set_("#dfe6ee"); box((-2.7, 1.6, .1), (4.2, 1.8, 3.3), M("#f7f1e6", .6), r=.08); [box((-2.7, .6, 1.62 - i * .24), (3.9, .1, .2), M("#b9c2cd", .4, metal=.3), r=.03) for i in range(12)]; tag("소비자 보조금 끝", -2.7, .42, .55, RED, "#ffffff", .46, w=3.6)
    car((-2.7, -1.0, F), 6, .82, "#7fb2e8"); factory((3.1, 2.2, F), .84); tag("생산 보조금", 3.1, .7, 1.35, KR, "#ffffff", .46, w=2.7); [coins((2.1 + i * .9, -.35, F), k, .36, i) for i, k in enumerate((3, 5, 7))]; P(.35, -1.5, .6, yaw=-12, mouth="o", eyes="wide", arms="chin"); view(n, 0, .35)


# ── 4. 미국 관세 — 1년 사이에 벌어진 일 ─────────────────────────
def d1(n):
    set_("#fbe0dc")
    for i, (h, s, c) in enumerate(((1.35, "15%", "#f2a65a"), (2.4, "25%", RED), (.35, "무효", "#9aa7b5"), (1.15, "12.5%", "#f2a65a"))): x = -3.3 + i * 2.0; box((x, 1.1, F + h / 2), (1.75, 1.5, h), M(c, .4, coat=.4), r=.08); tag(s, x, .28, F + max(h / 2, .36), size=.42, w=1.45)
    P(-1.3, .95, .56, yaw=-6, arms="up", eyes="x", mouth="wavy") if 0 else None; poni((-1.3, 1.0, F + 2.4 + 1.82 * .5), s=.5, yaw=-8, arms="up", eyes="x", mouth="wavy", tilt=-10); L(4.4, -1.1, .56, yaw=-20, mouth="open", arms="up"); J(-4.7, -1.1, .4, yaw=20, eyes="wide", mouth="o", arms="up"); view(n, -.1, .4)
def d2(n):
    set_("#ece4d8"); box((0, 1.3, F + .75), (6.6, 1.8, 1.5), M("#9a5b34", .45, coat=.3), r=.1); box((0, 1.2, F + 1.56), (7.0, 2.1, .2), M("#b8743f", .4, coat=.4), r=.06); cyl((1.2, .6, F + 1.76), .7, .2, M("#7a4526", .4, coat=.4), bevel=.04); gavel((1.2, .55, F + 2.55), (0, -28, 0), .82); tag("무효", -1.8, .1, F + .85, RED, "#ffffff", .7, w=2.0, rot=(0, -8, 0))
    bar(-3.9, -1.0, n=0); [box((-3.1 + i * .62, -1.1, F + .16 + (i % 2) * .1), (.55, .17, .2), M(("#ffffff", RED)[i % 2], .4, coat=.4), r=.02, rot=(0, 20 * (-1) ** i, 12 * i)) for i in range(5)]; P(3.9, -1.0, .62, yaw=-18, eyes="wide", **UP); L(1.4, -1.6, .5, yaw=0, mouth="open", arms="hips"); view(n, 0, .35)
def d3(n):
    set_("#dcebf8")
    for x, s, k, c in ((-2.7, "301조", "나라", US), (2.7, "232조", "품목", "#e08a2e")):
        [cyl((x, 1.6 - i * .05, .55), r, .1, M(q, .5, coat=.2), rot=(90, 0, 0), bevel=.01) for i, (r, q) in enumerate(((1.6, "#ffffff"), (1.25, c), (.88, "#ffffff"), (.5, c)))]; tag(s, x, 1.2, 2.62, c, "#ffffff", .56); [rod((x + a * .7, 1.7, -.6), (x + a * 1.1, 1.9, F), .08, M(WOOD, .6)) for a in (-1, 1)]; tag(k, x, .1, F + .4, size=.5)
    board("한국", -2.7, 1.2, KR, z=.55, post=False, size=.44, h=.66, w=1.3); cellie((2.7, 1.1, .5), s=.42, legs=False, arms=None, eyes="wide", mouth="o"); arrow((-.7, -.6, -.5), (-1.9, .8, .35), .07, M(RED, .4), hl=.4); arrow((.7, -.6, -.5), (1.95, .8, .35), .07, M(RED, .4), hl=.4); L(0, -1.3, .62, mouth="open", arms="up"); view(n, 0, .3)
def d4(n):
    set_("#fdeccd"); road(); calendar(-3.0, 1.6, "다음 고비", "?", 1.05, z=.9, size=1.5); bar(4.6, .8, n=9, k=.56, up=0, z=.35); E_(1.2, -.7, .72, yaw=0, eyes="wide", mouth="wavy", brows="sad", arms="front"); P(-1.1, -1.2, .64, yaw=-8, mouth="flat", arms="chin"); G(3.9, -1.0, .74, yaw=-14, mouth="flat", arms="hips"); view(n, .2, .35)


# ── 5. 중국 — 원료를 쥐고 있다 ───────────────────────────────────
def e1(n):
    set_("#ece8e2"); heap_(-2.6, 1.0, 60, r=.3, w=1.9); board("중국", -4.4, 2.2, CN, z=2.0); box((3.1, 1.2, F + .1), (3.6, 2.0, .2), M("#ffffff", .5), r=.05); heap_(2.4, .9, 5, r=.24, w=.5, seed=4); board("한국", 4.5, 2.2, KR, z=2.0); arrow((-.6, -.1, .2), (1.6, -.1, .2), .09, M(RED, .4), hl=.5, mid=(.5, -.1, 1.2)); S(.6, -1.0, .66, mouth="flat", brows="sad", arms="front"); P(4.4, -1.4, .56, yaw=-16, eyes="wide", mouth="o", arms="up"); view(n, 0, .35)
def e2(n):
    set_("#f7dcd6"); box((-2.6, .3, F + .55), (3.2, 1.4, 1.1), M(WOOD, .55), r=.07); G(-2.7, .9, .84, yaw=8, mouth="flat", brows=None, arms="front", legs=False); paper1((-2.3, -.1, F + 1.12), .5, (-80, 0, 0)); cyl((-1.35, .0, F + 1.4), .16, .5, M(RED, .4, coat=.4), bevel=.04); cyl((-1.35, 0, F + 1.16), .26, .1, M("#5b1f1a", .5), bevel=.02); board("수출 허가", -2.6, 2.1, CN, z=2.55, w=2.9)
    [E_(x, y, s, yaw=-14, mouth=m, eyes=e, arms="down") for x, y, s, m, e in ((.5, -.5, .62, "flat", "dot"), (2.1, -.1, .62, "sad", "sad"), (3.6, .4, .62, "flat", "sleep"), (5.0, .9, .62, "flat", "sleep"))]; L(-4.6, -1.4, .5, yaw=20, mouth="open", arms="wave"); view(n, .1, .35)
def e3(n):
    set_("#dcebf8"); sand(-2.5, 1.0, 1.1, .25); cyl((2.4, 1.3, .55), 1.55, .4, M("#ffffff", .4, coat=.4), rot=(90, 0, 0), bevel=.08); cyl((2.4, 1.12, .55), 1.32, .2, M("#f2963a", .4, coat=.5), rot=(90, 0, 0), bevel=.05); [box((2.4 + a, .95, .55), (.36, .2, 1.25), M("#ffffff", .4, coat=.4), r=.08) for a in (-.33, .33)]; tag("멈춤", 2.4, .9, F + .42, "#f2963a", "#ffffff", .5)
    P(-.1, -1.2, .64, yaw=6, mouth="wavy", brows="sad", arms="front", look=(-6, 4)); L(4.4, -1.3, .54, yaw=-22, mouth="open", arms="wave"); view(n, 0, .3)
def e4(n):
    set_("#fde9b8"); board("중국", -3.4, 2.3, CN, z=3.15); m = M(STEEL, .3, metal=.5); pipe([(-4.8, 1.0, 1.7), (-1.2, 1.0, 1.7), (-.4, 1.0, 1.5), (-.3, 1.0, .9)], .34, m); cyl((-.3, 1.0, .78), .46, .24, m, bevel=.05); cyl((-2.2, .95, 2.2), .1, .6, m, bevel=.02); pipe([(-2.2 + math.cos(t) * .5, .95 + math.sin(t) * .5, 2.5) for t in (2 * math.pi * i / 20 for i in range(20))], .1, M(RED, .4, coat=.5), cyclic=True)
    coins((-.3, 1.0, F), 2, .4, 1); tag("수출 환급", -2.6, .5, .85, "#ffffff", size=.44, w=2.2); E_(1.2, -.6, .7, yaw=-12, col=CN, mouth="sad", eyes="sad", arms="front"); E_(3.6, -.5, .74, yaw=-14, col=KR, mouth="smile", arms="wave"); P(-2.6, -1.4, .56, yaw=16, mouth="o", eyes="wide", arms="pointL"); view(n, -.2, .4)


# ── 6. 유럽 — 규칙으로 문턱을 만든다 ────────────────────────────
def f1(n):
    set_("#e6e0fb"); [book((x, 1.8, F), 1.9, h, c, s, .9, size=.52) for x, h, c, s in ((-3.7, 3.0, "#6a62d6", "탄소"), (-1.6, 3.9, "#4a78e8", "여권"), (.5, 3.4, "#8a5fd0", "실사"), (2.6, 4.3, "#5868c8", "원산지"))]; E_(-.6, -.8, .62, yaw=0, eyes="wide", mouth="o", brows="sad", arms="up"); P(-2.6, -1.3, .54, yaw=12, eyes="wide", mouth="wavy", arms="chin"); L(3.9, -1.3, .56, yaw=-18, mouth="open", arms="hips"); view(n, 0, .55)
def f2(n):
    set_("#dcebf8"); bar(3.9, .8, n=9, k=.5); E_(-1.3, -.7, .84, yaw=12, arms=((-1.18, -.15, -.62), (1.45, -.7, .45)), mouth="open")
    with group((.35, -1.5, .1), (0, 6, -4)):
        box((0, 0, 0), (1.35, .14, 1.8), M("#3b4fa8", .45, coat=.4), r=.08); txt("여권", (0, -.09, .62), .32, "#ffd75a"); box((0, -.07, -.18), (.96, .04, .96), M("#ffffff", .5), r=.02); R = random.Random(7)
        [box((-.36 + i * .12, -.1, .18 - j * .12), (.115, .02, .115), M("#1c2438", .5), r=0) for i in range(7) for j in range(7) if R.random() < .5 or (i in (0, 6) and j == 0)]
    G(3.2, -.9, .84, yaw=-16, mouth="smile", brows=None, arms="wave"); board("유럽", 1.4, 2.4, EU, z=2.45); P(-4.0, -1.2, .58, yaw=20, eyes="wide", **UP); view(n, 0, .35)
def f3(n):
    set_("#dff0e2"); cyl((0, .9, F + .16), 1.9, .3, M("#ffffff", .4, coat=.4), bevel=.08); cyl((0, .9, F + .34), 1.6, .1, M("#c9d2dc", .4), bevel=.03); E_(-.35, .85, .66, z=F + .4, eyes="wide", mouth="wavy", arms="front"); cloud((1.0, 1.1, 1.0), .72, "#7d8794"); txt("CO2", (1.05, .5, 1.02), .42, "#ffffff"); factory((-3.8, 2.6, F), .72, wall="#eef1f4", roof="#8d98a5")
    [cloud((x, 2.9, z), k, "#9aa3ae") for x, z, k in ((-2.4, 2.1, .5), (-1.5, 2.9, .62))]; B(3.5, -.9, .72, yaw=-16, mouth="open", arms="point"); P(-2.9, -1.4, .56, yaw=14, mouth="o", arms="chin"); view(n, 0, .4)
def f4(n):
    set_("#e6e0fb"); box((0, 1.6, .55), (6.6, .5, 4.2), M("#f4f0ff", .6), r=.08); box((-1.0, 1.32, -.35), (2.7, .12, 2.4), M("#fff3c4", .5, emit=.5), r=.04); board("Made in EU", 0, 1.2, EU, z=2.15, w=4.2, size=.6, h=.9, post=False); m = M("#c9d2dc", .3, metal=.6)
    for x, z, r in ((-1.7, -.7, .52), (-.6, -.55, .4)): cyl((x, .95, z), r, .24, m, rot=(90, 0, 0), bevel=.04); [box((x + math.cos(t) * r, .95, z + math.sin(t) * r), (.2, .24, .2), m, r=.03, rot=(0, -math.degrees(t), 0)) for t in (2 * math.pi * i / 9 for i in range(9))]; cyl((x, .8, z), r * .35, .06, M("#5b6573", .5), rot=(90, 0, 0), bevel=.01)
    G(1.35, -.2, .8, yaw=-6, mouth="flat", arms="front"); E_(3.5, -1.0, .72, yaw=-20, col=KR, eyes="sad", mouth="sad", arms="down"); P(-3.6, -1.2, .58, yaw=18, mouth="o", eyes="wide", arms="chin"); view(n, 0, .4)


# ── 7. 일본과 한국 — 만든 만큼 깎아 준다 ─────────────────────────
def g1(n):
    set_("#dff0e2"); factory((-2.0, 2.4, F), 1.05, wall="#f3fbf4", roof=KR); board("한국", 2.4, 2.3, KR, z=2.2); box((1.6, .5, F + .28), (6.2, 1.3, .56), M("#5b6573", .5), r=.07); [E_(x, .5, .54, z=F + .56, legs=False, **HAPPY) for x in (-.6, 1.1, 2.8)]; [coins((x, -.75, F), k, .32, i) for i, (x, k) in enumerate(((-.6, 2), (1.1, 4), (2.8, 6)))]; L(-3.2, -1.3, .56, yaw=16, **HAPPY); P(4.7, -1.2, .56, yaw=-22, **UP); view(n, .2, .4)
def g2(n):
    set_("#fdeccd")
    for i, (h, s, c) in enumerate(((3.0, "100%", KR), (2.25, "75%", "#54bd8b"), (1.5, "50%", "#8fd3b1"), (.75, "25%", "#c3e6d3"))): x = -3.1 + i * 1.95; box((x, 1.2, F + h / 2), (1.6, 1.2, h), M(c, .4, coat=.4), r=.08); tag(s, x, .52, F + max(h - .36, .4), size=.4, w=1.25)
    pipe([(-3.1, 1.0, 1.85), (-1.1, 1.0, 1.1), (.8, 1.0, .35), (2.75, 1.0, -.4)], .05, M(RED, .4)); P(3.9, -1.2, .64, yaw=-18, mouth="wavy", brows="sad", arms="chin"); L(-1.2, -1.6, .5, yaw=0, mouth="open", arms="point"); view(n, 0, .35)
def g3(n):
    set_("#dfe6ee"); box((1.7, 1.2, .1), (3.3, 1.7, 3.2), M("#7d8b9c", .35, metal=.4, coat=.3), r=.14); box((1.7, .32, .1), (2.8, .12, 2.7), M("#9aa9ba", .35, metal=.4), r=.1); cyl((2.4, .2, .1), .42, .16, M("#e9edf2", .3, metal=.5), rot=(90, 0, 0), bevel=.03); [rod((2.4, .08, .1), (2.4 + math.cos(t) * .36, .08, .1 + math.sin(t) * .36), .05, M("#5b6573", .4), caps=True) for t in (.5, 2.6, 4.7)]; tag("10년", 1.1, .2, .75, "#ffffff", size=.5); [coins((4.1 + i * .7, .7 - i * .5, F), k, .34, i) for i, k in enumerate((5, 3))]
    E_(-1.5, -.8, .76, yaw=10, eyes="sad", mouth="sad", arms=((-1.35, -.4, -.05), (1.35, -.4, -.05))); L(-4.0, -1.2, .58, yaw=18, mouth="open", arms="point"); tag("적자", -1.5, -1.1, 1.05, RED, "#ffffff", .42); view(n, .2, .3)
def g4(n):
    set_("#dcebf8"); road(); bar(3.6, 1.0, up=66, n=8, k=.52); tag("0%", 3.6, .6, 1.1, KR, "#ffffff", .64, w=1.7); cart(-.6, .2, 4.2); [(crate((-1.95 + i * 1.35, .2, F + 1.05), .78, col="#d9a870"), tag(s, -1.95 + i * 1.35, -.42, F + 1.05, size=.36, w=1.05)) for i, s in enumerate(("리튬", "흑연", "전극"))]; board("한국", 4.6, 2.2, KR, z=2.3); P(-3.9, -.6, .62, yaw=26, arms=((-1.0, -.6, .1), (1.4, -.4, .2)), mouth="open"); G(2.2, -1.3, .68, yaw=-14, brows=None, mouth="open", eyes="happy", arms="wave"); view(n, 0, .35)


# ── 8. 한국에 들어오는 네 갈래 ───────────────────────────────────
def h1(n):
    set_("#e3f3e6"); box((0, 1.9, .55), (10.6, .4, 4.2), M("#f7f1e6", .6), r=.06); [door(-3.75 + i * 2.5, 1.5, s, c, ajar=(18, 26, 12, 30)[i]) for i, (s, c) in enumerate((("원료", CN), ("관세", US), ("규격", EU), ("보조금", KR)))]; P(-1.4, -1.2, .64, yaw=0, eyes="wide", mouth="o", arms="up"); L(1.7, -1.3, .58, yaw=-10, mouth="open", arms="hips"); view(n, 0, .5)
def h2(n):
    set_("#fbe0dc"); board("중국", -4.2, 1.2, CN, z=1.2); board("미국, 유럽", 4.0, 1.2, US, z=1.2, w=2.9); E_(0, -.3, .95, eyes="x", mouth="wavy", col=KR, arms=((-1.5, -.2, .1), (1.5, -.2, .1))); rope = M("#d9a870", .8); pipe([(-1.35, -.5, .0), (-2.6, .1, .1), (-4.2, 1.0, .5)], .09, rope); pipe([(1.35, -.5, .0), (2.6, .1, .1), (4.0, 1.0, .5)], .09, rope)
    tag("원료", -2.7, -.5, .75, size=.42); tag("시장", 2.6, -.5, .75, size=.42); L(-3.3, -1.5, .5, yaw=16, mouth="wavy", eyes="wide", brows="sad", arms="front"); P(3.4, -1.5, .52, yaw=-16, mouth="sad", brows="sad", arms="front"); view(n, 0, .3)
def h3(n):
    set_("#dcebf8"); road(y=.9, w=3.4); cart(.2, .8, 4.6, KR); factory((.2, .8, F + .6), .82, wall="#f3fbf4", roof=KR); board("미국", 4.7, 2.2, US, z=2.3); [coins((4.4 + i * .6, -.4 - i * .3, F), k, .3, i) for i, k in enumerate((6, 4))]; arrow((2.6, -.1, 1.5), (3.8, .6, 1.5), .08, M(RED, .4), hl=.4); board("한국", -4.6, 2.2, KR, z=1.8); P(-3.6, -1.2, .62, yaw=16, mouth="sad", eyes="sad", arms="wave"); L(1.7, -1.6, .5, yaw=-8, mouth="wavy", brows="sad", arms="chin"); view(n, 0, .45)
def h4(n):
    set_("#fde9b8"); w = M(WOOD, .55); box((-.2, 1.3, F + 1.75), (7.4, 1.3, .16), w, r=.04); box((-.2, 1.3, F + .3), (7.4, 1.3, .16), w, r=.04); [box((-.2 + a * 3.65, 1.3, F + 1.55), (.16, 1.3, 3.1), w, r=.04) for a in (-1, 1)]; [cellie((x, 1.2, F + .38 + 1.12 * .62), s=.62, legs=False, arms=None, mouth="smile", col=c) for x, c in ((-3.0, "#4a78e8"), (-1.5, "#4a78e8"), (2.6, "#4a78e8"))]; box((.6, 1.15, F + 1.0), (1.4, .04, 1.2), M("#ffe9a8", .5, emit=.5), r=.04); txt("?", (.6, 1.05, F + 1.0), .9, "#d98a1f")
    essbox((-2.2, .95, F + 1.86), 0, .42, eyes="happy", mouth="open"); essbox((1.6, .95, F + 1.86), 0, .42, eyes="happy", mouth="open"); E_(2.7, -1.3, .7, yaw=-14, col=KR, eyes="happy", mouth="open", arms=((-1.42, -.4, .6), (1.18, -.15, -.62))); P(-2.9, -1.4, .58, yaw=14, eyes="wide", **UP); L(4.5, -1.3, .54, yaw=-20, **HAPPY); view(n, .1, .4)


# ── 9. 무엇을 지켜볼까 ───────────────────────────────────────────
def i1(n):
    set_("#ece4fb"); [paper1((x, 1.6, z), 1.05, (0, r, 0), head=s) for x, z, r, s in ((-3.6, 1.0, -8, "232조 조사"), (-1.2, 1.5, 4, "허가 지연"), (1.3, 1.1, -5, "역외적용"), (3.7, 1.5, 7, "직접 환급"))]; P(-1.0, -1.0, .78, yaw=-6, arms=((-1.18, -.15, -.62), (1.4, -.6, .5)), mouth="open", look=(5, 5)); glass(.65, -1.6, .55, .52, hand=(-.4, -.8)); L(3.4, -1.2, .6, yaw=-18, mouth="open", arms="hips"); view(n, 0, .4)
def i2(n):
    set_("#dcebf8"); cyl((-1.8, 1.2, F + .4), .16, 1.0, M("#3d4653", .5), bevel=.02); box((-1.8, 1.2, .85), (1.6, .8, 3.9), M("#3d4653", .45, coat=.3), r=.2)
    for z, c, s, on in ((2.05, "#ef4b43", "시행", 0), (.85, "#ffc928", "조사", 1), (-.35, "#43c08a", "검토", 0)): cyl((-1.8, .78, z), .52, .14, M(c, .35, coat=.6, emit=1.1 if on else .05), rot=(90, 0, 0), bevel=.03); tag(s, .1, .9, z, size=.5, w=1.6)
    E_(2.5, -.6, .74, yaw=-14, eyes="wide", mouth="o", arms="front"); P(4.3, -1.2, .56, yaw=-22, mouth="wavy", arms="chin", look=(-6, 6)); L(-3.9, -1.2, .56, yaw=20, mouth="open", arms="point"); view(n, 0, .5)
def i3(n):
    set_("#ece8e2"); box((0, .6, F + .5), (6.4, 1.8, 1.0), M(WOOD, .55), r=.08); [box((-1.4 + (i % 2) * .08, .6, F + 1.08 + i * .16), (2.0, 1.4, .14), M(("#ffffff", "#f1ece0")[i % 2], .7), r=.02, rot=(0, 0, (i * 7) % 9 - 4)) for i in range(9)]; tag("원문", -1.4, -.35, F + 1.6, KR, "#ffffff", .5); paper1((1.7, .5, F + 1.75), .74, (-14, 6, 0), head="속보!", col="#fff3c4"); P(-3.9, -.9, .64, yaw=20, mouth="open", arms="point"); B(3.9, -1.0, .8, yaw=-16, mouth="open", arms="hips"); L(.4, -1.6, .5, mouth="smile", arms="up"); view(n, 0, .35)
def i4(n):
    set_("#ffe2b8"); ball((-4.6, 3.5, -3.9), 1, M("#a9dfa0", .9), (5, 3, 3.3)); ball((5, 4, -4.2), 1, M("#93d394", .9), (5.5, 3, 3.8)); calendar(0, 1.5, "기준일", "확인", 1.1, z=1.0, size=.86); P(-1.9, -.8, .74, yaw=10, bat=1.0, **HAPPY); L(1.9, -.9, .7, yaw=-10, **HAPPY); G(-4.2, -.3, .64, yaw=18, brows=None, eyes="happy", mouth="open", arms="up"); E_(4.1, -.4, .66, yaw=-18, **HAPPY); R = random.Random(9)
    [box((R.uniform(-5, 5), R.uniform(-1, 2.5), R.uniform(2.1, 4.1)), (.16, .03, .1), M(R.choice(["#ff6b6b", "#ffc928", "#4a78e8", "#43c08a", "#c08aff"]), .5), r=.01, rot=[R.uniform(0, 180) for _ in range(3)]) for _ in range(36)]; view(n, 0, .5)


SC = {0: (a1, a2, a3, a4), 2: (b1, b2, b3, b4), 3: (c1_, c2_, c3_, c4_), 4: (d1, d2, d3, d4), 5: (e1, e2, e3, e4), 6: (f1, f2, f3, f4), 7: (g1, g2, g3, g4), 8: (h1, h2, h3, h4), 9: (i1, i2, i3, i4)}
if __name__ == "__main__": main({f"tc{k}_{i}": f for k, v in SC.items() for i, f in enumerate(v, 1)})
