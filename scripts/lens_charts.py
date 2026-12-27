"""거장마다 다른 작은 그림 — master_lens·market_base 가 만든 재료(dict)를 인라인 SVG 로 그린다.

원칙(2026-12-27): 한 그림에 색은 하나(그 거장의 학파 색 var(--c))와 회색뿐이고, 값은 모두 글자로도 적는다 — 색으로만 뜻을 전하지 않는다.
세로축 하나, 0 에서 시작하는 막대, 옅은 기준선. 좁은 휴대폰(본문 326px)에서도 글자가 겹치지 않게 칸 수에 맞춰 폭을 나눈다.
"""
from __future__ import annotations

import html
from typing import Any

E = html.escape
W = 320
MUTE, INK, REF = "#64748b", "#1a2230", "#94a3b8"
NEG = "#b45309"                 # 적자·마이너스 막대 — 이 페이지에서 빨강·파랑은 등락 색이라 쓰지 않는다


def short_amt(v: float) -> str:
    """막대 위에 붙이는 짧은 금액 — 5.1조 · 9,686억 · 0.8억."""
    s, a = "−" if v < 0 else "", abs(v)
    if a >= 1e14:
        return f"{s}{a / 1e12:,.0f}조"
    if a >= 1e12:
        return f"{s}{a / 1e12:.1f}조"
    if a >= 1e8:
        return f"{s}{a / 1e8:,.0f}억" if a >= 1e9 else f"{s}{a / 1e8:.1f}억"
    return f"{s}{a / 1e4:,.0f}만"


def _val(v: float, f: str) -> str:
    if f == "amt":
        return short_amt(v)
    if f == "x":
        return f"{v:,.0f}배" if v >= 100 else f"{v:.1f}배"
    return f"{v:,.0f}%".replace("-", "−") if abs(v) >= 10 or v == 0 else f"{v:.1f}%".replace("-", "−")


def _t(x: float, y: float, s: str, size: float = 10.5, fill: str = MUTE, anchor: str = "middle", bold: bool = False, halo: bool = False) -> str:
    """글자. halo 는 점선과 겹쳐도 읽히게 흰 테두리를 두른다."""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}"' + (' font-weight="700"' if bold else "")
            + (' stroke="#fff" stroke-width="3" paint-order="stroke"' if halo else "") + f'>{E(s)}</text>')


def _rbar(x: float, y: float, w: float, h: float, up: bool, cls: str) -> str:
    """데이터 끝만 둥근 세로 막대."""
    r = min(3.0, w / 2, h)
    if up:
        d = f"M{x:.1f} {y + h:.1f}V{y + r:.1f}q0 {-r:.1f} {r:.1f} {-r:.1f}h{w - 2 * r:.1f}q{r:.1f} 0 {r:.1f} {r:.1f}V{y + h:.1f}z"
    else:
        d = f"M{x:.1f} {y:.1f}V{y + h - r:.1f}q0 {r:.1f} {r:.1f} {r:.1f}h{w - 2 * r:.1f}q{r:.1f} 0 {r:.1f} {-r:.1f}V{y:.1f}z"
    return f'<path d="{d}" {cls}/>'


def bars(c: dict[str, Any]) -> tuple[str, float, str]:
    v, x, f = c["v"], c["x"], c["f"]
    sub = c.get("sub")
    top, plot, foot = 16.0, 78.0, 15.0 + (13.0 if sub else 0)
    hi = max([a for a in v if a is not None] + [0, c.get("line") or 0])
    lo = min([a for a in v if a is not None] + [0])
    span = (hi - lo) or 1
    room = 12.0 if lo < 0 else 0.0                                         # 마이너스 막대 아래 숫자 자리
    zero = top + plot * hi / span
    wide = W - (56.0 if c.get("line") is not None else 0.0)               # 기준선 이름은 막대를 가리지 않게 오른쪽 빈자리에
    step = wide / len(v)
    bw = min(34.0, step * .56)
    out = []
    if c.get("line") is not None and hi > 0:
        y = zero - c["line"] / span * plot
        out.append(f'<path d="M0 {y:.1f}H{W}" stroke="{INK}" stroke-width="1" stroke-dasharray="3 3"/>')
        cap = c["line_t"].split(" ", 1)
        out.append(_t(W, y - 4, cap[0], 9.5, INK, "end") + _t(W, y + 11, _val(c["line"], f) if "기준" not in c["line_t"] else cap[-1], 9.5, INK, "end", True))
    marks = []
    n_real = len(v)
    for i, a in enumerate(v):
        cx = step * (i + .5)
        last = i == n_real - 1
        out.append(_t(cx, top + plot + room + 12, x[i], 10.5, INK if last else MUTE, bold=last))
        if sub and sub[i]:
            out.append(_t(cx, top + plot + room + 25, sub[i].replace("-", "−"), 10, MUTE))
        if a is None:
            out.append(_t(cx, zero - 4, "자료 없음", 9))
            continue
        h = max(abs(a) / span * plot, 1.2)
        low = c.get("low") and a == min(b for b in v if b is not None)     # 멍거 — 가장 나빴던 해를 짚는다
        fill = f'fill="{NEG}"' if a < 0 or low else 'fill="var(--c)"' + ("" if last or c.get("dim") else ' fill-opacity=".45"')
        if c.get("dim") and not last and a >= 0:
            fill = 'fill="var(--c)" fill-opacity=".45"'
        out.append(_rbar(cx - bw / 2, zero - h if a >= 0 else zero, bw, h, a >= 0, fill))
        marks.append(_t(cx, zero - h - 4 if a >= 0 else zero + h + 10.5, _val(a, f), 10.5, INK, bold=last or bool(low), halo=True))
    out.append(f'<path d="M0 {zero:.1f}H{W}" stroke="{REF}" stroke-width="1"/>')
    out += marks
    say = ", ".join(f"{a} {_val(b, f) if b is not None else '자료 없음'}" + (f"({c['sub_t']} {s})" if sub and s else "") for a, b, s in zip(x, v, sub or [""] * len(v)))
    return "".join(out), top + plot + room + foot + 2, say


def line(c: dict[str, Any]) -> tuple[str, float, str]:
    p, e = c["p"], c["e"]
    top, plot = 14.0, 92.0
    known = [a for a in p if a is not None]
    hi = max(known + [b for _, b in e]) or 1
    X = lambda i: 4 + i / max(len(p) - 1, 1) * (W - 62)                     # noqa: E731 — 오른쪽 58px 은 선 이름 자리
    Y = lambda v: top + plot - max(v, 0) / hi * plot                         # noqa: E731
    pts = [(X(i), Y(a)) for i, a in enumerate(p) if a is not None]
    out = [f'<path d="M0 {top + plot:.1f}H{W}" stroke="{REF}" stroke-width="1"/>']
    out.append(f'<polyline points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in ((X(i), Y(v)) for i, v in e))}" fill="none" stroke="{INK}" stroke-width="1.6" stroke-dasharray="4 3"/>')
    out += [f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="2.6" fill="{INK}"/>' for i, v in e]
    out.append(f'<polyline points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in pts)}" fill="none" stroke="var(--c)" stroke-width="2" stroke-linejoin="round"/>')
    y1, y2 = pts[-1][1], Y(e[-1][1])
    if abs(y1 - y2) < 13:                                                    # 이름이 겹치면 벌린다
        mid = (y1 + y2) / 2
        y1, y2 = (mid - 6.5, mid + 6.5) if y1 <= y2 else (mid + 6.5, mid - 6.5)
    lim = lambda y: min(max(y, top), top + plot - 2)                         # noqa: E731
    out.append(_t(W - 54, lim(y1) + 3.5, "주가", 10.5, "var(--c)", "start", True) + _t(W - 54, lim(y2) + 3.5, "이익×15", 10.5, INK, "start", True))
    out.append(_t(2, top + plot + 13, c["m0"].replace("-", "."), 10, MUTE, "start") + _t(X(len(p) - 1), top + plot + 13, c["m1"].replace("-", "."), 10, MUTE, "end"))
    now, fair = known[-1], e[-1][1]
    return "".join(out), top + plot + 18, f"주가는 지금 이익의 15배 선{'보다 ' + format(abs(now / fair - 1) * 100, '.0f') + '% ' + ('아래' if now < fair else '위') if fair > 0 else '을 그릴 수 없음'}"


def hbars(c: dict[str, Any]) -> tuple[str, float, str]:
    rows, f = c["rows"], c["f"]
    hi = max([r[1] for r in rows if r[1] and r[1] > 0] or [1])
    left, right, rh = 96.0, 62.0, 22.0
    out = []
    for i, (name, v, main) in enumerate(rows):
        y = 6 + i * rh
        out.append(_t(left - 8, y + 11, name, 10.5, INK if main else MUTE, "end", bool(main)))
        w = max((v or 0) / hi * (W - left - right), 1.5) if v and v > 0 else 1.5
        fill = 'fill="var(--c)"' if main else f'fill="{REF}"'
        out.append(f'<path d="M{left} {y + 2}h{w - 3 if w > 3 else w:.1f}q3 0 3 3v6q0 3 -3 3h-{w - 3 if w > 3 else w:.1f}z" {fill}/>' if w > 3 else f'<rect x="{left}" y="{y + 2}" width="1.5" height="12" fill="{NEG if (v or 0) < 0 else REF}"/>')
        out.append(_t(left + w + 5, y + 11.5, _val(v, f), 10.5, INK, "start", bool(main)))
    return "".join(out), 8 + len(rows) * rh, ", ".join(f"{n} {_val(v, f)}" for n, v, _ in rows)


def gauge(c: dict[str, Any]) -> tuple[str, float, str]:
    out, rh = [], 41.0
    for i, (name, pos, lo, hi) in enumerate(c["rows"]):
        y = 18 + i * rh
        x = 50 + min(max(pos, 0), 100) / 100 * (W - 62)
        out.append(_t(2, y + 4, name, 11, INK, "start", True))
        out.append(f'<rect x="50" y="{y - 2.5}" width="{W - 62}" height="5" rx="2.5" fill="#e2e8f0"/><rect x="50" y="{y - 2.5}" width="{max(x - 50, 2):.1f}" height="5" rx="2.5" fill="var(--c)" fill-opacity=".4"/>')
        out.append(f'<circle cx="{x:.1f}" cy="{y}" r="6" fill="var(--c)" stroke="#fff" stroke-width="2"/>')
        out.append(_t(min(max(x, 66), W - 26), y - 9, f"{pos:.0f}%", 10.5, INK, bold=True))
        out.append(_t(50, y + 17, f"최저 {lo}", 9.5, MUTE, "start") + _t(W - 12, y + 17, f"최고 {hi}", 9.5, MUTE, "end"))
    return "".join(out), 18 + len(c["rows"]) * rh - 14, ", ".join(f"{n}은 최저 {lo}와 최고 {hi} 사이의 {p}% 자리" for n, p, lo, hi in c["rows"])


def div(c: dict[str, Any]) -> tuple[str, float, str]:
    rows, z = c["rows"], c.get("u") == "z"
    show = lambda v: f"{v:+.1f}".replace("-", "−") if z else (f"{v:+,.0f}%".replace("-", "−"))      # noqa: E731
    left, rh = float(c.get("left") or (92 if z else 72)), 23.0
    lo, hi = min([r[1] for r in rows] + [0]), max([r[1] for r in rows] + [0])
    span = (hi - lo) or 1
    pad = 40.0 if lo < 0 else 6.0                                            # 왼쪽은 마이너스 값이 있을 때만 숫자 자리를 둔다
    room = W - left - pad - 52.0
    zero = left + pad + room * (-lo / span)
    out = [f'<path d="M{zero:.1f} 2V{4 + len(rows) * rh:.0f}" stroke="{REF}" stroke-width="1"/>']
    for i, (name, v, main) in enumerate(rows):
        y = 5 + i * rh
        w = max(abs(v) / span * room, 1.2)
        neg = v < 0
        fill = f'fill="{NEG}"' if neg else 'fill="var(--c)"' + ("" if main or z else ' fill-opacity=".55"')
        r = min(3.0, w)
        d = (f"M{zero:.1f} {y + 2}h{w - r:.1f}q{r:.1f} 0 {r:.1f} {r:.1f}v{12 - 2 * r:.1f}q0 {r:.1f} {-r:.1f} {r:.1f}h{-(w - r):.1f}z" if not neg else
             f"M{zero:.1f} {y + 2}h{-(w - r):.1f}q{-r:.1f} 0 {-r:.1f} {r:.1f}v{12 - 2 * r:.1f}q0 {r:.1f} {r:.1f} {r:.1f}h{w - r:.1f}z")
        out.append(f'<path d="{d}" {fill}/>')
        out.append(_t(left - 6, y + 12, name, 10.5, INK if main else MUTE, "end", bool(main)))
        out.append(_t(zero - w - 5 if neg else zero + w + 5, y + 12, show(v), 10.5, INK, "end" if neg else "start", bool(main)))
    return "".join(out), 6 + len(rows) * rh, ", ".join(f"{n} {show(v)}" for n, v, _ in rows)


def hist(c: dict[str, Any]) -> tuple[str, float, str]:
    """보글 — 종목들의 성적 분포. mark 는 시장 ETF 가 든 칸."""
    v, x, mark = c["v"], c["x"], c["mark"]
    top, plot = 30.0, 70.0
    hi, step = max(v) or 1, W / len(v)
    out = []
    for i, a in enumerate(v):
        h = max(a / hi * plot, 1.2)
        out.append(_rbar(step * i + 1, top + plot - h, step - 2, h, True, 'fill="var(--c)"' + (' fill-opacity=".4"' if i != mark else "")))
        out.append(_t(step * (i + .5), top + plot - h - 4, f"{a}곳", 10, INK, bold=i == mark))
        out.append(_t(step * (i + .5), top + plot + 12, x[i], 9, INK if i == mark else MUTE, bold=i == mark))
    out.append(f'<path d="M0 {top + plot:.1f}H{W}" stroke="{REF}" stroke-width="1"/>')
    out.append(_t(min(max(step * (mark + .5), 62), W - 62), 10, c["mark_t"], 10.5, INK, bold=True) + f'<path d="M{step * (mark + .5):.1f} 13v5" stroke="{INK}" stroke-width="1.2"/>')
    return "".join(out), top + plot + 17, ", ".join(f"{a} {b}곳" for a, b in zip(x, v)) + f". {c['mark_t']}"


def pairs(c: dict[str, Any]) -> tuple[str, float, str]:
    """달리오 — 자산마다 돈의 비중(회색)과 위험의 몫(색)."""
    out, rh = [], 34.0
    out.append(f'<rect x="70" y="3" width="10" height="7" rx="2" fill="{REF}"/>' + _t(84, 10, "돈의 비중", 10, MUTE, "start") + '<rect x="146" y="3" width="10" height="7" rx="2" fill="var(--c)"/>' + _t(160, 10, "흔들림의 몫", 10, MUTE, "start"))
    hi = max(max(a, b) for _, a, b in c["rows"]) or 1
    for i, (name, a, b) in enumerate(c["rows"]):
        y = 20 + i * rh
        out.append(_t(64, y + 14, name, 10.5, INK, "end", True))
        for k, (v, fill) in enumerate(((a, f'fill="{REF}"'), (b, 'fill="var(--c)"'))):
            w = max(max(v, 0) / hi * (W - 70 - 46), 1.5)
            out.append(f'<rect x="70" y="{y + k * 12:.1f}" width="{w:.1f}" height="10" rx="2" {fill}/>' + _t(70 + w + 5, y + k * 12 + 8.6, f"{v:.0f}%".replace("-", "−"), 10, INK, "start", k == 1))
    return "".join(out), 20 + len(c["rows"]) * rh - 6, ", ".join(f"{n}: 돈 {a:.0f}%, 흔들림 {b:.0f}%" for n, a, b in c["rows"])


KIND = {"bars": bars, "line": line, "hbars": hbars, "gauge": gauge, "div": div, "hist": hist, "pairs": pairs}


def svg(c: dict[str, Any] | None) -> str:
    """그림 재료 → <figure>. 재료가 없거나 그릴 수 없으면 빈 글."""
    if not c or c.get("t") not in KIND:
        return ""
    try:
        body, h, say = KIND[c["t"]](c)
    except (KeyError, ValueError, ZeroDivisionError, IndexError, TypeError):
        return ""
    unit = {"KR": "원", "US": "달러"}.get(c.get("mkt") or "", "") if c.get("f") == "amt" else ""
    title = c.get("title", "") + (f"({unit})" if unit and "(" not in c.get("title", "") else "")
    return (f'<figure class="lc"><figcaption>{E(title)}</figcaption>'
            f'<svg viewBox="0 0 {W} {h:.0f}" role="img" aria-label="{E(title)}: {E(say)}">{body}</svg></figure>')
