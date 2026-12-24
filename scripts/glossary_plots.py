"""용어집 논문 그림 가운데 그래프 — 학술지 그림처럼 가는 축, 바깥 눈금, 선 옆 이름표. 전부 SVG 글자라 확대해도 또렷하다."""
from __future__ import annotations

import html
import math

INK, DIM = "#262b33", "#5b6573"
COL = dict(li="#2fa873", ncm="#3563d8", lfp="#b8782a", gr="#3a3f47", si="#b98a55", na="#e07f1f", mn="#8f55c7", red="#d8453b", e="#e0a800", aq="#2f9fb3", pink="#d9628a", lit="#b9c2cd")


# 선·막대 색을 그대로 글씨에 쓰면 흰 바탕에서 흐리다(대비 3:1) — 글씨는 같은 색의 진한 쪽을 쓴다(4.5:1 이상)
DEEP = {COL["li"]: "#1a7a4e", COL["na"]: "#a95608", COL["aq"]: "#1b7688", COL["lfp"]: "#8c5a14", COL["red"]: "#c2372d", COL["pink"]: "#b23f68", COL["mn"]: "#7d45b5", COL["e"]: "#8a6700"}


def t(x, y, s, a="start", c=INK, k=11.5, b=False, r=0, i=False) -> str:
    """글자 하나. 아래첨자는 H_2_O, 위첨자는 Li^+^ 로 쓴다."""
    out, on, c = "", None, DEEP.get(c, c)
    for part in __import__("re").split(r"(_[0-9A-Za-z.+−]+_|\^[0-9A-Za-z+−·]+\^)", s):
        if len(part) > 2 and part[0] in "_^" and part[-1] == part[0]:
            d = 3 if part[0] == "_" else -4; out += f'<tspan dy="{d}" font-size="{k * .74:.1f}">{html.escape(part[1:-1])}</tspan>'; on = -d
        elif part:
            out += (f'<tspan dy="{on}">{html.escape(part)}</tspan>' if on else html.escape(part)); on = None
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{k}" fill="{c}"' + (f' text-anchor="{a}"' if a != "start" else "") + (' font-weight="700"' if b else "") + (' font-style="italic"' if i else "")
            + (f' transform="rotate({r} {x:.1f} {y:.1f})"' if r else "") + f">{out}</text>")


def ln(x1, y1, x2, y2, c=INK, w=1.0, d="", cap="") -> str:
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{c}" stroke-width="{w}"' + (f' stroke-dasharray="{d}"' if d else "") + (f' stroke-linecap="{cap}"' if cap else "") + "/>"


def rect(x, y, w, h, c, o=1.0, r=0, s="") -> str:
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{c}"' + (f' fill-opacity="{o}"' if o != 1 else "") + (f' rx="{r}"' if r else "") + (f' stroke="{s}"' if s else "") + "/>"


def arrow(x1, y1, x2, y2, c=INK, w=1.2, h=6) -> str:
    a = math.atan2(y2 - y1, x2 - x1); p = " ".join(f"{x2 - h * math.cos(a + q):.1f},{y2 - h * math.sin(a + q):.1f}" for q in (.42, -.42))
    return ln(x1, y1, x2 - h * .8 * math.cos(a), y2 - h * .8 * math.sin(a), c, w) + f'<polygon points="{x2:.1f},{y2:.1f} {p}" fill="{c}"/>'


def svg(w, h, *body) -> str:
    return f'<svg viewBox="0 0 {w} {h}" aria-hidden="true">{"".join(body)}</svg>'


def both(wide: str, narrow: str) -> str:
    """가로로 긴 그래프는 휴대폰에서 글씨가 6px 로 줄어든다 — 좁은 화면용을 따로 그려 폭에 따라 하나만 보인다(glossary.css 의 .pl .w/.n)."""
    return wide.replace("<svg ", '<svg class="w" ', 1) + narrow.replace("<svg ", '<svg class="n" ', 1)


class Plot:
    """축이 있는 그래프. x, y = (처음, 끝, 눈금들[, 이름들]); logx/logy 면 10의 거듭제곱 축."""
    def __init__(s, w=360, h=270, x=(0, 1, []), y=(0, 1, []), xl="", yl="", l=48, r=12, t_=14, b=44, logx=False, logy=False, yax=True):
        s.w, s.h, s.x, s.y, s.l, s.r, s.t, s.b, s.lx, s.ly = w, h, x, y, l, r, t_, b, logx, logy; s.o = []
        bx, by = h - b, w - r; o = s.o
        o.append(ln(l, bx, by, bx)); yax and o.append(ln(l, t_, l, bx))
        for i, v in enumerate(x[2]): o += [ln(s.X(v), bx, s.X(v), bx + 4), t(s.X(v), bx + 16, x[3][i] if len(x) > 3 else f"{v:g}", "middle", k=11)]
        if yax:
            for i, v in enumerate(y[2]): o += [ln(l - 4, s.Y(v), l, s.Y(v)), t(l - 7, s.Y(v) + 4, y[3][i] if len(y) > 3 else f"{v:g}", "end", k=11)]
        if xl: o.append(t((l + by) / 2, h - 8, xl, "middle", k=12))
        if yl: o.append(t(13, (t_ + bx) / 2, yl, "middle", k=12, r=-90))

    def X(s, v): f = math.log10 if s.lx else float; return s.l + (f(v) - f(s.x[0])) / (f(s.x[1]) - f(s.x[0])) * (s.w - s.l - s.r)
    def Y(s, v): f = math.log10 if s.ly else float; return s.h - s.b - (f(v) - f(s.y[0])) / (f(s.y[1]) - f(s.y[0])) * (s.h - s.b - s.t)
    def line(s, pts, c=INK, w=2.2, d=""): s.o.append(f'<polyline points="{" ".join(f"{s.X(a):.1f},{s.Y(b):.1f}" for a, b in pts)}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"' + (f' stroke-dasharray="{d}"' if d else "") + "/>"); return s
    def fn(s, f, a, b, c=INK, w=2.2, d="", n=90): return s.line([(a + (b - a) * i / n, f(a + (b - a) * i / n)) for i in range(n + 1)], c, w, d)
    def fill(s, pts, c, o=.16): s.o.append(f'<polygon points="{" ".join(f"{s.X(a):.1f},{s.Y(b):.1f}" for a, b in pts)}" fill="{c}" fill-opacity="{o}"/>'); return s
    def text(s, x, y, m, a="start", c=INK, k=11.5, b=False, dx=0, dy=0): s.o.append(t(s.X(x) + dx, s.Y(y) + dy, m, a, c, k, b)); return s
    def dot(s, x, y, c=INK, r=4): s.o.append(f'<circle cx="{s.X(x):.1f}" cy="{s.Y(y):.1f}" r="{r}" fill="{c}"/>'); return s
    def seg(s, x1, y1, x2, y2, c=DIM, w=1, d=""): s.o.append(ln(s.X(x1), s.Y(y1), s.X(x2), s.Y(y2), c, w, d)); return s
    def arr(s, x1, y1, x2, y2, c=INK, w=1.2): s.o.append(arrow(s.X(x1), s.Y(y1), s.X(x2), s.Y(y2), c, w)); return s
    def box(s, x1, y1, x2, y2, c, o=.14): s.o.append(rect(min(s.X(x1), s.X(x2)), min(s.Y(y1), s.Y(y2)), abs(s.X(x2) - s.X(x1)), abs(s.Y(y2) - s.Y(y1)), c, o)); return s
    def raw(s, m): s.o.append(m); return s
    def out(s): return svg(s.w, s.h, *s.o)


# ── 2화 네 가지 소재 ──────────────────────────────────────────────
def cost():
    o, x = [], 12; S = 336 / 100
    for v, n, m, c, w in ((40, "양극재", "약 40%", COL["ncm"], "#fff"), (12.5, "음극재", "10~15%", COL["gr"], "#fff"), (10, "전해액", "약 10%", COL["aq"], "#fff"), (12.5, "분리막", "10~15%", COL["pink"], "#fff"), (25, "나머지", "박·케이스 등", COL["lit"], INK)):
        o += [rect(x, 40, v * S - 1.5, 44, c), t(x + v * S / 2, 30, n, "middle", k=11.5, b=True), t(x + v * S / 2, 101, m, "middle", DIM, 10.5)]; x += v * S
    return svg(360, 112, *o)


# ── 3화 양극재 ───────────────────────────────────────────────────
def life():
    """용량과 수명 — '양극재 종류 총정리' 표의 범위 그대로"""
    p = Plot(360, 300, (90, 235, [100, 140, 180, 220]), (300, 12000, [500, 1000, 3000, 10000], ["500", "1,000", "3,000", "10,000"]), "용량 (mAh/g)", "수명 (충·방전 횟수)", l=58, logy=True)
    for n, a, b, c, d, k, tx, ty, an in (("LCO", 140, 155, 500, 1000, COL["pink"], 147, 440, "middle"), ("523", 155, 165, 2000, 3000, COL["ncm"], 160, 1680, "middle"), ("622", 170, 180, 1500, 2500, COL["ncm"], 175, 1260, "middle"), ("811", 195, 205, 1000, 1800, COL["ncm"], 200, 840, "middle"), ("9½½", 210, 225, 800, 1500, COL["ncm"], 217, 690, "middle"),
                                        ("LMO", 100, 120, 500, 1000, COL["mn"], 110, 440, "middle"), ("LFP", 140, 160, 3000, 6000, COL["lfp"], 150, 6600, "middle"), ("NFPP(나트륨)", 110, 125, 4000, 10000, COL["na"], 127, 8600, "start")):
        x1, x2, y1, y2 = p.X(a), p.X(b), p.Y(d), p.Y(c); p.raw(rect(x1, y1, x2 - x1, y2 - y1, k, .82, 3)); p.text(tx, ty, n, an, k, 11.5, True, dy=4 if an == "start" else 0)
    p.raw(arrow(232, 92, 300, 142, DIM)); p.raw(t(226, 70, "NCM은 니켈을", "start", COL["ncm"], 11.5, True) + t(226, 86, "늘릴수록 이쪽으로", "start", DIM, 11)); return p.out()


def tons():
    """1톤이 담는 에너지 — 무엇의 1톤이냐"""
    o = []; rows = (("양극 가루만", 480, 740, "480", "740"), ("+ 음극 가루", 340, 470, "340", "470"), ("완성된 셀", 170, 270, "150~190", "250~290")); S = 236 / 800; y = 34
    o += [rect(96, 6, 11, 11, COL["lfp"]), t(111, 16, "LFP", k=11.5), rect(150, 6, 11, 11, COL["ncm"]), t(165, 16, "NCM811", k=11.5)]
    for n, a, b, la, lb in rows: o += [t(88, y + 24, n, "end", k=12), rect(96, y, a * S, 17, COL["lfp"]), t(96 + a * S + 5, y + 13, la, k=11.5), rect(96, y + 20, b * S, 17, COL["ncm"]), t(96 + b * S + 5, y + 33, lb, k=11.5)]; y += 56
    o += [ln(96, 28, 96, y - 12), t(214, y + 8, "담는 에너지 (kWh/톤)", "middle", k=12)]
    return svg(360, y + 18, *o)


# ── 4화 음극재 ───────────────────────────────────────────────────
def _hbar(rows, unit, mx, ticks, w=360, left=86, fmt="{:,}"):
    o, y, S = [], 12, (w - left - 58) / mx
    for n, v, c, lab in rows: o += [t(left - 8, y + 16, n, "end", k=12), rect(left, y, v * S, 23, c), t(left + v * S + 6, y + 16, lab or fmt.format(v), k=11.5, b=True)]; y += 34
    o += [ln(left, 4, left, y), ln(left, y, w - 20, y)] + [q for v in ticks for q in (ln(left + v * S, y, left + v * S, y + 4), t(left + v * S, y + 16, f"{v:,}", "middle", k=11))] + [t((left + w - 20) / 2, y + 36, unit, "middle", k=12)]
    return svg(w, y + 44, *o)


AN = (("LTO", COL["lit"]), ("흑연", COL["gr"]), ("SiOx", "#c9a06f"), ("Si-C", COL["si"]), ("리튬 금속", "#8d99a6"))
def anode_cap(): return _hbar([(n, v, c, "") for (n, c), v in zip(AN, (175, 357, 1450, 1750, 3860))], "음극 소재 용량 (mAh/g)", 3860, (0, 1000, 2000, 3000))
def anode_cell(): return _hbar([(n, v, c, "") for (n, c), v in zip(AN, (220, 470, 610, 620, 730))], "양극과 짝지었을 때 에너지 (kWh/톤)", 730, (0, 200, 400, 600))


def hc_curve():
    p = Plot(360, 290, (0, 330, [0, 100, 200, 300]), (0, 1.25, [0, .5, 1.0]), "담은 용량 (mAh/g)", "전압 (V, 나트륨 기준)")
    f = lambda x: .1 + .95 * math.exp(-x / 44) * (1 - x / 420) if x < 132 else max(.004, .1 + .95 * math.exp(-132 / 44) * (1 - 132 / 420) - (x - 132) * .00016 - (max(0, x - 300) / 30) ** 2 * .07)
    p.box(0, 0, 132, 1.25, COL["na"], .10).box(132, 0, 330, 1.25, COL["gr"], .08); p.fn(f, 1, 325, COL["na"], 2.8)
    p.seg(0, 0, 330, 0, COL["red"], 1.6); p.text(66, 1.12, "경사 구간", "middle", b=True).text(231, 1.12, "평탄 구간", "middle", b=True).text(66, .98, "가장자리에 붙음", "middle", DIM, 10.5).text(231, .98, "구멍 속에 모임", "middle", DIM, 10.5)
    p.text(231, .3, "0.1 V 아래, 실제로 쓰는 용량", "middle", k=11).text(262, .035, "0 V: 금속이 쌓이기 시작", "end", COL["red"], 10.5); return p.out()


# ── 5화 전해액·분리막 ─────────────────────────────────────────────
def salts():
    """버티는 온도(막대)와 항목별 비교(점)"""
    o = []; X = lambda v: 78 + (v - 20) / 200 * 262
    for y, n, a, b, c, m in ((18, "LiPF_6_", 60, 80, COL["na"], "60~80℃부터 분해"), (58, "LiFSI", 190, 208, COL["li"], "200℃ 안팎까지 버팀")):
        o += [t(70, y + 15, n, "end", k=12.5, b=True), rect(X(20), y, X(a) - X(20), 21, c, .9), f'<path d="M{X(a):.1f} {y} L{X(b):.1f} {y + 10.5} L{X(a):.1f} {y + 21} Z" fill="{c}" fill-opacity=".45"/>', t(X(b) + 6 if a < 100 else X(24), y + 15, m, k=11, c=INK if a < 100 else "#fff")]
    o += [ln(X(20), 92, X(220), 92)] + [q for v in (20, 60, 100, 140, 180, 220) for q in (ln(X(v), 92, X(v), 96), t(X(v), 108, f"{v}", "middle", k=11))] + [t(X(120), 126, "온도 (℃)", "middle", k=12)]
    cols = ("전도도", "추위", "산(HF) 발생", "집전체 보호", "값"); val = {"LiPF_6_": (1, 0, 0, 2, 2), "LiFSI": (2, 2, 2, 0, 0)}; y = 158
    for i, c in enumerate(cols): o.append(t(104 + i * 55, y, c, "middle", DIM, 10.2))
    for j, (n, vs) in enumerate(val.items()):
        yy = y + 24 + j * 28; o.append(t(70, yy + 4, n, "end", k=12.5, b=True))
        for i, v in enumerate(vs): x = 104 + i * 55; o.append(f'<circle cx="{x}" cy="{yy}" r="7.5" fill="{(COL["red"], COL["lit"], COL["li"])[v]}"/>'); o.append(t(x, yy + 20, ("약점", "보통", "강점")[v], "middle", DIM, 9.8) if j == 1 else "")
        if j == 0: o += [t(104 + i * 55 + 11, yy + 4, "", k=9.8) for i in range(0)]
    return svg(360, 236, *o)


def shutdown():
    p = Plot(720, 270, (60, 220, [80, 100, 120, 140, 160, 180, 200]), (0, 1.12, []), "온도 (℃)", "분리막의 저항", l=36, r=16, b=46)
    s = lambda x, c, w: 1 / (1 + math.exp(-(x - c) / w))
    p.box(130, 0, 158, 1.12, COL["li"], .11); p.fn(lambda x: .1 + .82 * s(x, 130, 1.7) - .84 * s(x, 160, 1.6), 62, 218, COL["na"], 2.6, n=220); p.fn(lambda x: .13 + .82 * s(x, 131, 1.8) - .1 * s(x, 206, 5), 62, 218, COL["aq"], 2.6, n=220)
    p.text(144, 1.035, "안전 여유", "middle", b=True); p.text(127.5, .46, "약 130℃: 구멍이 닫힘", "end", k=11.5).text(127.5, .36, "(셧다운)", "end", DIM, 11); p.text(164, .4, "막이 녹아 두 극이 닿음", k=11.5).text(164, .3, "(멜트다운)", c=DIM, k=11)
    p.text(172, .85, "세라믹 코팅 막", c=COL["aq"], b=True).text(178, .13, "코팅하지 않은 막", c=COL["na"], b=True)
    q = Plot(360, 300, (70, 212, [80, 120, 160, 200]), (0, 1.12, []), "온도 (℃)", "분리막의 저항", l=28, r=10, b=46); q.box(130, 0, 158, 1.12, COL["li"], .11); q.fn(lambda x: .1 + .82 * s(x, 130, 1.7) - .84 * s(x, 160, 1.6), 71, 211, COL["na"], 2.6, n=200); q.fn(lambda x: .13 + .82 * s(x, 131, 1.8) - .1 * s(x, 206, 5), 71, 211, COL["aq"], 2.6, n=200)
    q.text(144, 1.035, "안전 여유", "middle", b=True)
    for x, a, m in ((127, "end", ("약 130℃", "구멍이 닫힘", "(셧다운)")), (165, "start", ("막이 녹아", "두 극이 닿음", "(멜트다운)"))): [q.text(x, .62 - i * .075, l, a, DIM if i == 2 else INK) for i, l in enumerate(m)]
    q.text(168, .84, "세라믹 코팅 막", c=COL["aq"], b=True).text(211, .14, "코팅하지 않은 막", "end", COL["na"], b=True); return both(p.out(), q.out())


def solids():
    ax = ((4e-6, 4e-2, [1e-5, 1e-4, 1e-3, 1e-2], ["10^−5^", "10^−4^", "10^−3^", "10^−2^"]), (0, 4, []), "상온 이온 전도도 (S/cm)", ""); p, q = Plot(720, 250, *ax, l=70, r=16, b=48, logx=True, yax=False), Plot(360, 290, *ax, l=62, r=12, b=48, logx=True, yax=False)
    q.seg(1e-2, 0, 1e-2, 4, COL["aq"], 1.4, "4 3"); q.raw(t(q.X(1e-2) - 6, q.Y(.5) + 2, "액체 전해액", "end", COL["aq"], 11.5, True))
    for i, (n, a, b, c, m) in enumerate((("황화물", 1e-3, 1e-2, "#d9b514", "무르다. 물에 약하다"), ("할라이드", 7e-4, 1.6e-3, COL["mn"], "높은 전압에 강하다"), ("산화물", 1e-4, 1e-3, COL["ncm"], "안정하다. 돌처럼 단단하다"), ("폴리머", 1e-5, 1e-4, COL["li"], "잘 휜다. 데워야 빠르다"))):
        Y = q.Y(3.5 - i) - 7; q.raw(rect(q.X(a), Y - 11, q.X(b) - q.X(a), 20, c, .88, 3) + t(q.l - 8, Y + 4, n, "end", k=12, b=True) + t(q.X(1e-2) - 6 if i < 3 else q.X(a), Y + 24, m, "end" if i < 3 else "start", DIM, 11.5))
        y = 3.5 - i; p.raw(rect(p.X(a), p.Y(y) - 12, p.X(b) - p.X(a), 24, c, .88, 3)); p.raw(t(p.l - 8, p.Y(y) + 4, n, "end", k=12.5, b=True)); (p.raw(t(p.X(a) - 8, p.Y(y) + 4, m, "end", DIM, 11.5)) if i < 3 else p.raw(t(p.X(b) + 8, p.Y(y) + 4, m, k=11.5, c=DIM)))
    p.seg(1e-2, 0, 1e-2, 4, COL["aq"], 1.4, "4 3"); p.raw(t(p.X(1e-2) + 6, p.Y(.28), "액체 전해액", c=COL["aq"], k=11.5, b=True)); return both(p.out(), q.out())


# ── 8화 팩, 9화 쓰임새 ────────────────────────────────────────────
def share():
    return both(_share(720, 130, 470 / 40, 12.5, 560, 150), _share(360, 100, 195 / 40, 12, 284, 132))


def _share(W, l, S, k0, lx, ly):
    o, y = [], 8
    for n, v, c, a in (("CATL", 38.4, "cn", 0), ("BYD", 15.6, "cn", 0), ("LG에너지솔루션", 7.8, "kr", 0), ("궈쉬안", 5.4, "cn", 1), ("CALB", 5.1, "cn", 1), ("EVE", 3.8, "cn", 1), ("파나소닉", 3.5, "jp", 0), ("SK온", 2.7, "kr", 0), ("에스볼트", 2.6, "cn", 1), ("렙트", 2.6, "cn", 1)):
        k = {"cn": "#c9574b", "kr": COL["ncm"], "jp": "#8d99a6"}[c]; o += [t(l - 8, y + 14, n, "end", k=k0), rect(l, y, v * S, 19, k), t(l + 6 + v * S, y + 14, f"{v}%", k=12, b=True)]; y += 26
    o += [ln(l, 2, l, y)]
    for i, (k, n) in enumerate((("#c9574b", "중국"), (COL["ncm"], "한국"), ("#8d99a6", "일본"))): o += [rect(lx, ly + i * 24, 13, 13, k), t(lx + 20, ly + 11 + i * 24, n, k=12.5)]
    return svg(W, y + 6, *o)


def needs():
    cols = ("에너지", "가벼움", "순간 힘", "수명", "값", "부피"); rows = (("장거리 전기차", (3, 2, 1, 2, 1, 2)), ("보급형 전기차", (1, 1, 1, 2, 3, 2)), ("ESS", (1, 0, 0, 3, 3, 0)), ("드론", (2, 3, 3, 1, 0, 1)), ("휴대폰", (2, 2, 0, 1, 0, 3)), ("로봇", (2, 2, 2, 1, 1, 2)))
    o = []; X = lambda i: 128 + i * 41; 
    for i, c in enumerate(cols): o.append(t(X(i), 18, c, "middle", DIM, 11))
    for j, (n, v) in enumerate(rows):
        y = 48 + j * 38; o += [ln(8, y - 19, 354, y - 19, "#dfe4ea", .8), t(94, y + 4, n, "end", k=12)]
        for i, k in enumerate(v): o.append(f'<circle cx="{X(i)}" cy="{y}" r="{(2.2, 6, 10, 14.5)[k]}" fill="{COL["li"] if k == 3 else "#7fbfa0" if k == 2 else "#c3d3cb"}"/>')
    return svg(360, 268, *o)


# ── 10화 친척들, 11화 다른 저장장치 ───────────────────────────────────
def _range(rows, x, xl, logx=False, l=82, h=None):
    h = h or 60 + len(rows) * 34; p = Plot(360, h, x, (0, len(rows), []), xl, "", l=l, r=18, b=44, logx=logx, yax=False)
    for i, (n, a, b, c, m) in enumerate(rows):
        y = p.Y(len(rows) - .5 - i); p.raw(rect(p.X(a), y - 11, p.X(b) - p.X(a), 22, c, .9, 3)); p.raw(t(l - 8, y + 4, n, "end", k=12)); p.raw(t(p.X(b) + 6, y + 4, m, k=11) if p.X(b) < 250 else t(p.X(a) - 6, y + 4, m, "end", k=11))
    p.raw(ln(l, p.t, l, h - p.b)); return p.out()


def wh(): return _range((("바나듐 흐름", 15, 25, "#7a55c7", "15~25"), ("납축", 30, 50, "#8d99a6", "30~50"), ("니켈수소", 60, 120, "#4aa06f", "60~120"), ("나트륨이온", 100, 160, COL["na"], "100~160"), ("리튬이온", 150, 300, COL["ncm"], "150~300")), (0, 310, [0, 100, 200, 300]), "무게당 에너지 (Wh/kg)")
def cyc(): return _range((("납축", 200, 500, "#8d99a6", "200~500"), ("니켈수소", 500, 1500, "#4aa06f", "500~1,500"), ("리튬이온", 1000, 6000, COL["ncm"], "1,000~6,000"), ("나트륨이온", 3000, 6000, COL["na"], "3,000~6,000"), ("바나듐 흐름", 10000, 26000, "#7a55c7", "1만~2만+")), (100, 30000, [100, 1000, 10000], ["100", "1,000", "10,000"]), "수명 (충·방전 횟수)", True)


def ragone():
    p = Plot(360, 320, (1, 3000, [1, 10, 100, 1000], ["1", "10", "100", "1,000"]), (8, 30000, [10, 100, 1000, 10000], ["10", "100", "1,000", "10,000"]), "얼마나 많이 (Wh/kg)", "얼마나 빨리 (W/kg)", l=56, r=14, logx=True, logy=True)
    E = lambda x, y, rx, ry, c, r=0: p.raw(f'<ellipse cx="{p.X(x):.1f}" cy="{p.Y(y):.1f}" rx="{rx}" ry="{ry}" fill="{c}" fill-opacity=".82" transform="rotate({r} {p.X(x):.1f} {p.Y(y):.1f})"/>')
    E(5, 6500, 36, 24, "#7a5cff", 12); E(21, 1600, 24, 20, "#8d99a6"); E(38, 190, 23, 24, "#6d7784", 18); E(20, 45, 24, 15, "#b07be0"); E(205, 480, 33, 40, COL["ncm"], 24); E(900, 60, 36, 22, "#4fa8e0", 14)
    for x, y, m, a, c in ((5, 6500, "슈퍼커패시터", "middle", "#fff"), (21, 1600, "플라이휠", "middle", "#fff"), (38, 190, "납축", "middle", "#fff"), (20, 45, "흐름전지", "middle", "#fff"), (205, 480, "리튬이온", "middle", "#fff"), (900, 60, "수소", "middle", "#fff")): p.text(x, y, m, a, c, 10.6 if len(m) > 4 else 11.5, True, dy=4)
    return p.out()


def hours():
    o = []; X = lambda i: 14 + i * 84; T_ = (("초", "#7a5cff", ("슈퍼커패시터", "플라이휠")), ("분~몇 시간", COL["ncm"], ("리튬이온",)), ("하루", "#2f9fb3", ("LFP ESS", "흐름전지", "양수발전")), ("며칠~계절", "#c77d2e", ("수소", "열 저장", "대형 양수")))
    for i, (n, c, m) in enumerate(T_):
        w = 80; o += [f'<path d="M{X(i)} 40 H{X(i) + w - 8} L{X(i) + w} 60 L{X(i) + w - 8} 80 H{X(i)} L{X(i) + 8} 60 Z" fill="{c}"/>', t(X(i) + 41, 64, n, "middle", "#fff", 11.2, True)] + [t(X(i) + 41, 108 + k * 20, q, "middle", k=11.2) for k, q in enumerate(m)]
    U = ("회생제동, 순간 정전", "전기차, 가정용 ESS", "낮의 태양광을 밤에", "계절 편차 메우기")
    o += [t(180, 20, "필요한 시간", "middle", DIM, 11.5), ln(14, 178, 346, 178, "#dfe4ea", .8), t(14, 198, "쓰는 곳", c=DIM, k=11.5)] + [q for i, (u, (n, c, m)) in enumerate(zip(U, T_)) for q in (f'<circle cx="20" cy="{217 + i * 22}" r="4.5" fill="{c}"/>', t(32, 221 + i * 22, f"{n}: {u}", k=11.5))]
    return svg(360, 296, *o)


# ── 12화 검사 ────────────────────────────────────────────────────
def xrd():
    """층상 R-3m(a 2.87, c 14.22 Å), Cu Kα 1.5406 Å — 자리는 계산, 높이는 대표값"""
    a, c, lam = 2.87, 14.22, 1.5406
    pk = [((0, 0, 3), 100), ((1, 0, 1), 40), ((0, 0, 6), 9), ((0, 1, 2), 10), ((1, 0, 4), 82), ((0, 1, 5), 11), ((1, 0, 7), 14), ((0, 1, 8), 17), ((1, 1, 0), 18), ((1, 1, 3), 13)]
    P = []
    for (h, k, l), i in pk: d = 1 / math.sqrt(4 / 3 * (h * h + h * k + k * k) / a ** 2 + l * l / c ** 2); P.append((2 * math.degrees(math.asin(lam / 2 / d)), i, f"({h}{k}{l})"))
    p = Plot(360, 260, (15, 72, [20, 30, 40, 50, 60, 70]), (0, 118, []), "2θ (도)", "세기", l=30); f = lambda x: 2 + sum(i / (1 + ((x - q) / .22) ** 2) for q, i, _ in P); xs = sorted({15 + 57 * n / 400 for n in range(401)} | {q + e for q, _, _ in P for e in (-.4, -.2, -.1, 0, .1, .2, .4)}); p.line([(x, f(x)) for x in xs], COL["ncm"], 1.6)
    for q, i, n in P:
        if n in ("(003)", "(101)", "(104)", "(110)"): p.text(q, i + 5, n, "middle", k=11)
    return p.out()


def raman():
    p = Plot(360, 260, (1050, 1850, [1200, 1400, 1600, 1800]), (0, 2.35, []), "라만 이동 (cm^−1^)", "세기", l=30); L = lambda x, c, w, h: h / (1 + ((x - c) / w) ** 2)
    p.fn(lambda x: .1 + L(x, 1350, 24, .12) + L(x, 1580, 13, .95), 1050, 1850, COL["gr"], 2, n=240); p.fn(lambda x: 1.2 + L(x, 1350, 85, .82) + L(x, 1590, 48, .72) - .05, 1050, 1850, COL["na"], 2, n=200)
    p.text(1070, .32, "흑연", c=COL["gr"], b=True).text(1070, 1.5, "하드카본", c=COL["na"], b=True).text(1350, 2.12, "D", "middle", k=12, b=True).text(1592, 2.12, "G", "middle", k=12, b=True); return p.out()


def eis():
    p = Plot(360, 260, (0, 100, []), (0, 52, []), "저항 (실수부)", "저항 (허수부)", l=30)
    def arc(r0, r, tail, c): p.line([(r0 + r - r * math.cos(math.pi * i / 40), r * math.sin(math.pi * i / 40) * .86) for i in range(39)] + [(r0 + 2 * r + k * tail / 8 + 1, r * .12 + k * tail / 8) for k in range(9)], c, 2.4)
    arc(8, 12, 32, COL["li"]); arc(14, 27, 24, COL["red"]); p.text(20, 4.2, "새 셀", "middle", COL["li"], b=True).text(41, 27, "오래 쓴 셀", "middle", COL["red"], b=True); p.text(47, 41, "리튬이 스며드는 구간", "end", DIM, 10.8).arr(48.5, 41.5, 60, 33, DIM, 1); p.text(9, 1.8, "", k=10); return p.out()


def dqdv():
    p = Plot(360, 260, (3.3, 4.25, [3.4, 3.6, 3.8, 4.0, 4.2]), (0, 1.25, []), "전압 (V)", "dQ/dV", l=30); G = lambda x, c, w, h: h * math.exp(-((x - c) / w) ** 2)
    p.fn(lambda x: .03 + G(x, 3.56, .035, .52) + G(x, 3.69, .055, 1.0) + G(x, 3.95, .09, .42) + G(x, 4.14, .04, .3), 3.3, 4.25, COL["ncm"], 2.4, n=220); p.fn(lambda x: .03 + G(x, 3.61, .05, .26) + G(x, 3.75, .07, .66) + G(x, 3.99, .1, .33) + G(x, 4.17, .05, .18), 3.3, 4.25, COL["red"], 2.4, "5 4", n=220)
    p.text(3.68, 1.1, "새 셀", "middle", COL["ncm"], b=True).text(3.84, .68, "오래 쓴 셀", c=COL["red"], b=True); return p.out()


def gitt():
    p = Plot(360, 260, (0, 10, []), (3.5, 4.2, [3.6, 3.8, 4.0, 4.2]), "시간", "전압 (V)", l=44); pts, v = [], 3.56
    for k in range(6):
        x = .3 + k * 1.6; pts += [(x, v), (x + .02, v + .05)] + [(x + .02 + .4 * i / 10, v + .05 + .075 * math.sqrt(i / 10)) for i in range(11)]; top = v + .125; v += .095; pts += [(x + .44, top - .04)] + [(x + .44 + 1.12 * i / 14, v + (top - .04 - v) * math.exp(-i / 3)) for i in range(15)]
    p.line(pts, COL["ncm"], 2); p.text(1.75, 4.0, "전류를 흘린다", "middle", k=11).arr(1.8, 3.98, 2.06, 3.8, DIM, 1); p.text(7.2, 3.66, "쉬는 동안 제자리를 찾는다", "middle", k=11).arr(7.2, 3.695, 6.0, 3.86, DIM, 1); return p.out()


# ── 13화 체력장 ───────────────────────────────────────────────────
def whr():
    p = Plot(360, 262, (0, 232, []), (0, 4.4, [0, 1, 2, 3, 4]), "", "전압 (V)", l=46, b=34)
    for x, v, c, n, e in ((8, 3.2, COL["lfp"], "LFP", "320 Wh"), (124, 3.7, COL["ncm"], "NCM", "370 Wh")):
        p.box(x, 0, x + 100, v, c, .88); p.text(x + 50, v / 2 + .25, e, "middle", "#fff", 17, True).text(x + 50, v / 2 - .3, f"100 Ah × {v} V", "middle", "#fff", 11.5).text(x + 50, v + .13, n, "middle", c, 12.5, True); p.raw(t(p.X(x + 50), 246, "100 Ah", "middle", k=11.5))
    return p.out()


def crate():
    p = Plot(360, 262, (0, 125, [0, 20, 30, 60, 120]), (0, 108, [0, 50, 100]), "충전한 시간 (분)", "충전량 (%)", l=48)
    for m, c, n, x, y, a in ((20, COL["red"], "3C", 13.5, 78, "end"), (30, COL["na"], "2C", 26.5, 74, "start"), (60, COL["li"], "1C", 47, 70, "start"), (120, COL["ncm"], "0.5C", 90, 66, "start")): p.line([(0, 0), (m, 100)], c, 2.4).text(x, y, n, a, c, 12.5, True)
    return p.seg(0, 100, 125, 100, "#c5ccd5", .8, "3 3").out()


def ce():
    p = Plot(360, 262, (0, 1000, [0, 250, 500, 750, 1000]), (0, 106, [0, 50, 100]), "쓴 횟수", "남은 리튬 (%)", l=48, r=16)
    for q, c, n, x, y in ((.9995, COL["li"], "99.95%", 560, 80), (.999, COL["ncm"], "99.9%", 290, 59), (.99, COL["red"], "99%", 95, 45)): p.fn(lambda v, q=q: 100 * q ** v, 0, 1000, c, 2.4).text(x, y, n, "start", c, 12.5, True)
    return p.text(985, 64.5, "61", "end", COL["li"], 11.5, True).text(985, 41, "37", "end", COL["ncm"], 11.5, True).out()


def vsoc():
    p = Plot(360, 262, (0, 100, [0, 20, 50, 80, 100]), (2.6, 4.35, [2.8, 3.2, 3.6, 4.0]), "충전량 SOC (%)", "전압 (V)", l=48, r=16)
    p.box(20, 2.6, 80, 4.35, COL["lfp"], .08); p.fn(lambda x: 3.02 + .55 * (1 - math.exp(-x / 5)) + .0056 * x + .1 / (1 + math.exp(-(x - 62) / 8)) * .5 + .03 * math.exp((x - 100) / 5), 0, 100, COL["ncm"], 2.6); p.fn(lambda x: 2.72 + .5 * (1 - math.exp(-x / 3.2)) + .045 / (1 + math.exp(-(x - 35) / 5)) + .03 / (1 + math.exp(-(x - 70) / 5)) + .19 * math.exp((x - 100) / 2.2), 0, 100, COL["lfp"], 2.6)
    return p.text(22, 4.13, "NCM: 기울어져 있음", c=COL["ncm"], b=True).text(50, 3.05, "LFP: 가운데가 평평", "middle", COL["lfp"], b=True).out()


# ── 14화 노화와 화재 ───────────────────────────────────────────────
def runaway():
    p = Plot(720, 370, (0, 100, []), (0, 800, [0, 100, 200, 400, 600, 800]), "시간", "셀 온도 (℃)", l=56, r=18, b=36, t_=16)
    pts = [(0, 25), (10, 45), (20, 72), (28, 95), (38, 118), (46, 130), (54, 137), (62, 152), (69, 172), (75, 200), (79, 240), (81.5, 330), (83.5, 520), (85.5, 680), (87.5, 715), (91, 690), (100, 560)]
    f = lambda x: next(a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]) for a, b in zip(pts, pts[1:]) if a[0] <= x <= b[0])
    for a, b, c in ((24, 42, "#ffd34d"), (42, 57, "#7fcba4"), (57, 72, "#ffae5c"), (72, 81, "#f47f52"), (81, 100, "#d8453b")): p.box(a, 0, b, 800, c, .16)
    sm = [(x, sum(f(max(0, min(100, x + d))) * w for d, w in ((-1.6, .2), (-.8, .2), (0, .2), (.8, .2), (1.6, .2)))) for x in (i / 2 for i in range(201))]; p.line(sm, "#b3271f", 3)
    for x, y, n, l1, l2, a in ((33, 300, "1", "80~120℃", "보호막(SEI) 분해", "middle"), (49.5, 420, "2", "약 130℃", "구멍이 닫힘", "middle"), (64.5, 300, "3", "약 160℃", "분리막이 녹음", "middle"), (74.5, 540, "4", "200℃ 이상", "양극이 산소를 냄", "end"), (91.5, 430, "5", "500~700℃", "옆 셀로 번짐", "middle")):
        X, Y = p.X(x), p.Y(y); p.raw(f'<circle cx="{X:.1f}" cy="{Y - 34:.1f}" r="10" fill="{INK}"/>' + t(X, Y - 30, n, "middle", "#fff", 12, True)); p.raw(t(X, Y - 9, l1, "middle", k=12.5, b=True) + t(X, Y + 7, l2, "middle", k=11.5))
        if n != "5": p.raw(ln(X, Y + 12, X, p.Y(f(x)) - 5, DIM, .9))
    p.raw(t(p.X(49.5), p.Y(470) - 26, "여기서 멈추면 안전", "middle", "#23805a", 11.5, True))
    q = Plot(360, 400, (0, 100, []), (0, 800, [0, 100, 200, 400, 600, 800]), "", "셀 온도 (℃)", l=48, r=8, b=150, t_=10); q.raw(t((q.l + 352) / 2, 266, "시간", "middle", k=12))
    for a, b, c in ((24, 42, "#ffd34d"), (42, 57, "#7fcba4"), (57, 72, "#ffae5c"), (72, 81, "#f47f52"), (81, 100, "#d8453b")): q.box(a, 0, b, 800, c, .16)
    q.line(sm, "#b3271f", 3); q.raw(t(q.X(49.5), q.Y(330), "여기서", "middle", "#23805a", 11.5, True) + t(q.X(49.5), q.Y(330) + 15, "멈추면", "middle", "#23805a", 11.5, True) + t(q.X(49.5), q.Y(330) + 30, "안전", "middle", "#23805a", 11.5, True))
    num = lambda x, y, n: f'<circle cx="{x:.1f}" cy="{y:.1f}" r="9.5" fill="{INK}"/>' + t(x, y + 4, n, "middle", "#fff", 11.5, True)
    for i, (x, a, b) in enumerate(((33, "80~120℃", "보호막(SEI) 분해"), (49.5, "약 130℃", "분리막 구멍이 닫힘"), (64.5, "약 160℃", "분리막이 녹음"), (76.5, "200℃ 이상", "양극이 산소를 냄"), (90.5, "500~700℃", "옆 셀로 번짐"))): q.raw(num(q.X(x), q.t + 16, str(i + 1)) + num(18, 292 + i * 23, str(i + 1)) + t(36, 296 + i * 23, a, k=12, b=True) + t(124, 296 + i * 23, b, k=12))
    return both(p.out(), q.out())


def fade():
    p = Plot(360, 290, (0, 4100, [0, 1000, 2000, 3000, 4000], ["0", "1,000", "2,000", "3,000", "4,000"]), (62, 102, [70, 80, 90, 100]), "충·방전 횟수", "남은 용량 (%)", l=50, r=18)
    p.box(0, 62, 4100, 80, COL["red"], .07).seg(0, 80, 4100, 80, COL["red"], 1.1, "5 3"); p.fn(lambda x: 100 - 3 * (1 - math.exp(-x / 300)) - .0040 * x, 0, 4000, COL["li"], 2.8); p.fn(lambda x: 100 - 5 * (1 - math.exp(-x / 250)) - .0105 * x - (max(0, x - 1000) / 1000) ** 2.2 * 11, 0, 2010, COL["red"], 2.8)
    p.text(2150, 92.8, "상온, 천천히, 20~80%", c=COL["li"], b=True).text(80, 74, "더위, 잦은 급속,", c=COL["red"], b=True).text(80, 70.6, "100%로 방치", c=COL["red"], b=True).text(4080, 78, "수명 끝(80%)", "end", COL["red"], 11); return p.out()


def causes():
    o = []; S = (("리튬이 사라진다", COL["li"], ("보호막이 계속 두꺼워짐", "금속으로 쌓임(석출)", "첫 충전 때 막을 만듦"), "더위, 꽉 찬 채 방치, 급속충전"), ("자리가 사라진다", COL["ncm"], ("알갱이가 갈라짐", "실리콘이 부풀다 떨어짐", "망간·니켈이 녹아 나옴"), "깊은 충·방전, 큰 전류"))
    for i, (n, c, m, w) in enumerate(S):
        y = 8 + i * 142; o += [rect(8, y, 5, 124, c), t(24, y + 17, n, k=14.5, b=True, c=c)] + [q for k, x in enumerate(m) for q in (f'<circle cx="29" cy="{y + 37 + k * 21}" r="2.6" fill="{INK}"/>', t(39, y + 41 + k * 21, x, k=12.5))] + [t(24, y + 112, f"잘 생길 때: {w}", c=DIM, k=11.8)]
    return svg(360, 290, *o)


# ── 15화 다음 배터리 ───────────────────────────────────────────────
def aims():
    o, X = [], lambda v: 176 + v * 5.1; rows = (("전고체", "안전, 에너지", 44, 66, "#5fb4dd"), ("반고체", "안전", 70, 92, "#7fc6b2"), ("나트륨이온", "값, 추위", 68, 94, COL["na"]), ("리튬황", "무게", 22, 46, "#d9b514"), ("리튬공기", "무게(이론상 최고)", 2, 14, "#9aa7b5"), ("건식 전극", "공장 비용", 52, 80, "#8f6fd0"))
    for i, (n, w, a, b, c) in enumerate(rows): y = 40 + i * 36; o += [t(8, y + 5, n, k=13, b=True), t(76, y + 5, w, c=DIM, k=11.5), rect(X(a), y - 10, X(b) - X(a), 20, c, .92, 10)]
    for a, b, n in ((0, 34, "실험실 셀"), (34, 72, "시제품(파일럿)"), (72, 100, "양산")): o += [t((X(a) + X(b)) / 2, 16, n, "middle", k=12, b=True)] + ([ln(X(b), 6, X(b), 246, "#cfd6de", 1, "3 3")] if b < 100 else [])
    n_, Z = [], lambda v: 8 + v * 3.44
    for a, b, n in ((0, 34, "실험실 셀"), (34, 72, "시제품(파일럿)"), (72, 100, "양산")): n_ += [t((Z(a) + Z(b)) / 2, 14, n, "middle", k=12, b=True)] + ([ln(Z(b), 4, Z(b), 306, "#cfd6de", 1, "3 3")] if b < 100 else [])
    for i, (n, w, a, b, c) in enumerate(rows): y = 42 + i * 47; n_ += [rect(Z(a), y + 6, Z(b) - Z(a), 16, c, .92, 8), rect(6, y - 13, 7 + 12.6 * len(n) + 11 * len(w), 17, "#ffffff"), t(8, y, n, k=12.5, b=True), t(14 + 12.6 * len(n), y, w, c=DIM, k=11.5)]
    return both(svg(700, 256, *o), svg(360, 312, *n_))


# ── 부록 경제 말 ──────────────────────────────────────────────────
def _cols(rows, unit, mx, c, hot, w=360, h=250):
    """세로 막대 몇 개 — 값은 막대 위에, 견줄 막대(hot)만 진하게."""
    o, S, W = [], (h - 84) / mx, (w - 40) / len(rows)
    for i, (n, v, lab) in enumerate(rows):
        x = 30 + i * W + W / 2; y = h - 48 - v * S
        o += [f'<path d="M{x - 22:.1f} {h - 48} V{y + 4:.1f} q0 -4 4 -4 H{x + 18:.1f} q4 0 4 4 V{h - 48} Z" fill="{c}" fill-opacity="{1 if i in hot else .42}"/>', t(x, y - 7, lab, "middle", k=12.5, b=True), t(x, h - 31, n, "middle", k=12)]
    return svg(w, h, *o, ln(26, h - 48, w - 8, h - 48), t(w / 2, h - 8, unit, "middle", k=12))


def loan():
    """4,000만 원을 60개월로 나눠 갚을 때 다달이 내는 돈(원리금 균등)"""
    pay = lambda r: 4000 * (r / 1200) / (1 - (1 + r / 1200) ** -60)
    return _cols([(f"{r}%", pay(r), f"{pay(r):.1f}만 원") for r in (3, 5, 7, 9)], "할부 금리", 92, COL["na"], (1, 2))


def pv():
    """10년 뒤에 벌 100억 원의 지금 값 = 100 ÷ (1 + 금리)^10"""
    return _cols([(f"{r}%", 100 / (1 + r / 100) ** 10, f"{100 / (1 + r / 100) ** 10:.0f}억 원") for r in (3, 4, 5, 6)], "장기 금리(할인율)", 82, COL["ncm"], (1, 2))


# ── 부록 통상 말 ──────────────────────────────────────────────────
#   금액·연도·비율은 법에 적힌 값이다: 26 U.S.C. §45X(b)(1)(K)(L)·(b)(3), §7701(a)(52). 관세는 통상현황 4장과 같은 값(regression_services 가 견준다).
AMPC = dict(cell=35, module=10, car=60, phase=(("2026~2029", 1), ("2030", .75), ("2031", .5), ("2032", .25), ("2033~", 0)))
MACR = dict(part=(60, 65, 70, 80, 85, 85, 85, 85), ess=(55, 60, 65, 70, 75, 75, 75, 75), ore=(0, 0, 0, 0, 25, 30, 40, 50))
DUTY = (("중국산 셀", (("기본", 3.4, "#aab4c0"), ("기존 301조", 25, "#8f55c7"), ("강제노동 301조", 12.5, COL["red"]))), ("한국산 셀", (("기본", 3.4, "#aab4c0"), ("강제노동 301조", 9.1, COL["red"]))), ("미국에서 만든 셀", ()))


def ampc_car():
    """전기차 한 대(60kWh)분을 미국에서 만들면 받는 돈 — 해마다 얼마로 줄어드나"""
    o, y, S = [rect(86, 6, 11, 11, COL["ncm"], r=2), t(102, 16, "셀 1kWh에 35달러", k=12), rect(214, 6, 11, 11, COL["na"], r=2), t(230, 16, "모듈 1kWh에 10달러", k=12)], 32, 206 / (45 * 60)
    for n, k in AMPC["phase"]:
        a, b = AMPC["cell"] * AMPC["car"] * k, AMPC["module"] * AMPC["car"] * k; o += [t(78, y + 15, n, "end", k=12)]
        if k: o += [rect(86, y, a * S - 2, 22, COL["ncm"]), rect(86 + a * S, y, b * S, 22, COL["na"], r=2)]
        if k == 1: o += [t(86 + a * S / 2, y + 15, f"{a:,.0f}", "middle", "#ffffff", 12), t(86 + (a + b / 2) * S, y + 15, f"{b:,.0f}", "middle", INK, 12)]
        o += [t(92 + (a + b) * S, y + 15, f"{a + b:,.0f}달러" if k else "0", k=12.5, b=True)]; y += 34
    return svg(360, y + 26, *o, ln(86, 28, 86, y - 6), t(180, y + 16, "한 대분(60kWh)에 받는 돈", "middle", k=12))


def macr():
    """중국 쪽이 아닌 곳에서 산 재료비의 최소 비율"""
    p = Plot(360, 290, (2025.7, 2033.4, list(range(2026, 2034)), [f"'{y % 100}" for y in range(2026, 2034)]), (0, 100, [0, 25, 50, 75, 100]), "파는 해(ESS는 짓기 시작한 해)", "넘겨야 하는 비율 (%)", l=46, r=10)
    for k, c in (("ore", COL["na"]), ("ess", COL["li"]), ("part", COL["ncm"])):
        pts = list(zip(range(2026, 2034), MACR[k])); p.line(pts, c, 2.4)
        for a, b in pts: p.raw(f'<circle cx="{p.X(a):.1f}" cy="{p.Y(b):.1f}" r="4" fill="{c}" stroke="#fff" stroke-width="1.6"/>')
    p.text(2026, 60, "60", "middle", COL["ncm"], 12, True, dy=-9).text(2033, 85, "배터리 부품 85", "end", COL["ncm"], 12, True, dx=4, dy=-9).text(2026, 55, "55", "middle", COL["li"], 12, True, dy=17).text(2033, 75, "ESS 75", "end", COL["li"], 12, True, dx=4, dy=18)
    p.text(2033, 50, "핵심광물 50", "end", COL["na"], 12, True, dx=4, dy=-10).text(2026, 0, "광물은 2029년까지 없음", "start", DIM, 11, dx=-5, dy=-10); return p.out()


def macr_ex():
    """재료비 100달러를 어디에 썼나 — 60%를 넘으면 전액, 못 넘으면 0"""
    o, X = [t(12, 16, "재료비 100달러를 쓴 곳", c=DIM, k=12), rect(12, 28, 11, 11, COL["li"], r=2), t(28, 38, "그 밖의 나라", k=12), rect(116, 28, 11, 11, "#aab4c0", r=2), t(132, 38, "중국 쪽(우려기관)", k=12)], lambda v: 12 + v * 3.3
    for i, (n, v, r, c) in enumerate((("가 회사", 65, "AMPC 전액", COL["li"]), ("나 회사", 55, "AMPC 0원", COL["red"]))):
        y = 92 + i * 84; o += [t(12, y - 10, n, k=13, b=True), t(342, y - 10, r, "end", c, 13, True), rect(X(0), y, v * 3.3 - 2, 24, COL["li"], r=2), rect(X(v), y, (100 - v) * 3.3, 24, "#aab4c0", r=2), t(X(0) + 9, y + 17, f"{v}달러", c="#ffffff", k=12.5, b=True), t(X(100) - 8, y + 17, f"{100 - v}달러", "end", INK, 12.5)]
    x = X(60); o += [ln(x, 62, x, 216, INK, 1.5, "6 4"), t(x, 234, "2026년 기준선 60%", "middle", k=12, b=True)]
    return svg(360, 244, *o)


def duty():
    """미국에 들어갈 때 붙는 관세 합계"""
    o, S, y = [], 6.2, 40; seen = ((8, "기본", "#aab4c0"), (66, "기존 301조", "#8f55c7"), (156, "강제노동 301조", COL["red"]))
    for x, n, c in seen: o += [rect(x, 6, 11, 11, c, r=2), t(x + 16, 16, n, k=12)]
    for n, seg in DUTY:
        tot = sum(v for _, v, _ in seg); o += [t(8, y + 12, n, k=13, b=True)]; x = 8
        for i, (m, v, c) in enumerate(seg): o += [rect(x, y + 20, v * S - (2 if i < len(seg) - 1 else 0), 22, c, r=0 if i < len(seg) - 1 else 2)] + ([t(x + v * S / 2, y + 35, f"{v:g}", "middle", "#ffffff" if i else INK, 12)] if v > 5 else []); x += v * S
        o += [t(x + 8 if seg else 8, y + 36, f"{tot:.1f}%" if seg else "0% (국내 생산이라 관세가 없음)", k=13 if seg else 12.5, b=bool(seg))]; y += 66
    return svg(360, y - 8, *o)
