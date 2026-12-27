"""투자 거장의 깊은 분석(2026-12-27) 검사 — 여러 해 실적 모으기·계산, 거장마다 다른 판단과 글, 다시 거르기, 오늘의 한 종목, 그림.

왜 만들었나: 거장마다 문장 틀이 하나뿐이라 종목이 바뀌어도 같은 문단이 되풀이됐고, 최근 1년 숫자만 봐서 넷이 14일 내내 같은 회사를
골랐다. 정점 이익·한 번뿐인 이익이 다시 '싼 회사'로 올라오거나, 한 카드 안에 같은 설명이 두 번 나오면 여기서 멈춘다.
"""
from __future__ import annotations

import datetime as dt
import random
import re

TODAY = dt.date(2026, 12, 27)
MONTHS = [f"{y}-{m:02d}" for y in range(2022, 2027) for m in range(1, 13)]
CTX = {"KR": {"median_per": 15.0, "y10": 3.6}, "US": {"median_per": 22.0, "y10": 5.0}}


def _hist(ni: list, rev: list | None = None, opm: float = .15, **kw) -> dict:
    """해마다 순이익(억 단위 아님, 그대로) → 여러 해 실적 한 벌. 나머지 줄은 흔한 회사처럼 채운다."""
    n = len(ni)
    ys = [f"{2026 - n + i}-12-31" for i in range(n)]
    rev = rev or [1e12 * (1.05 ** i) for i in range(n)]
    op = kw.pop("op", None) or [r * opm for r in rev]
    eq = kw.pop("eq", None) or [6e11 * (1.08 ** i) for i in range(n)]
    h = {"d": "2026-12-01", "y": ys, "rev": rev, "gp": [r * .4 for r in rev], "op": op, "ni": ni, "eps": [v / 1e7 for v in ni], "sh": [1e7] * n, "rd": [r * .05 for r in rev],
         "int": [1e9] * n, "ebit": op, "eq": eq, "liab": [3e11] * n, "debt": [1e11] * n, "cash": [2e11] * n, "inv": [5e10] * n, "rec": [6e10] * n, "ca": [5e11] * n, "cl": [2e11] * n,
         "assets": [e + 3e11 for e in eq], "ocf": [abs(v) * 1.2 + 2e10 for v in ni], "capex": [-3e10] * n, "da": [3e10] * n, "div": [-1e10] * n, "buy": [None] * n,
         "q": ["2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"], "qrev": [rev[-1] / 4 * (1 + .02 * i) for i in range(5)],
         "qop": [op[-1] / 4 * (1 + .03 * i) for i in range(5)], "qni": [ni[-1] / 4 * (1 + .03 * i) for i in range(5)], "qinv": [5e10] * 5}
    h.update(kw)
    return h


def _row(t: str = "A", mkt: str = "KR", mcap: float = 1e12, ni: float = 1e11, **kw) -> dict:
    r = {"t": t, "code": t, "name": t, "mkt": mkt, "sector": "Industrials", "industry": "Specialty Industrial Machinery", "price": mcap / 1e7, "px_date": "2026-12-24", "mcap": mcap,
         "per": mcap / ni if ni > 0 else None, "pbr": 1.0, "roe": 15.0, "debt": 40.0, "opm": 16.0, "rev": 1.2e12, "rev_g": 10.0, "eps_g": 15.0, "div": 1.0, "fcf_y": 8.0, "ev_ebitda": 5.0, "beta": 1.0,
         "chg52": 20.0, "vs50": 3.0, "vs200": 8.0, "off_hi": -12.0, "off_lo": 25.0, "net_cash": True, "cur_ok": True}
    r.update(kw)
    return r


def _facts(r: dict, h: dict, px: list | None = None, **ctx) -> dict:
    import company_facts as F
    c = {**CTX[r["mkt"]], "months": MONTHS, "today": TODAY.isoformat(), "cap": {"graham": 13.0}, **ctx}
    f = F.measure(r, h, {"c": px or [r["price"] * (.6 + .4 * i / 59) for i in range(60)]}, c)
    f.update(industry=r["industry"], off_hi=r["off_hi"], vs200=r["vs200"], z=None, bt=None)
    return f


def _lens(pid: str, f: dict, mkt: str = "KR", **ctx) -> dict | None:
    import master_lens as L
    return L.analyze(pid, f, {**CTX[mkt], "months": MONTHS, "cap": {"graham": 13.0}, "peers": {}, **ctx})


# ── 1. 여러 해 실적 ────────────────────────────────────────────────────────
def check_history_cache() -> list[str]:
    """야후 표 읽기, 옛 해·분기 이어 붙이기, 없는 것 먼저·오래된 순, 연달아 막히면 접기."""
    import company_history as H
    out = []
    try:
        import pandas as pd
    except ImportError:
        pd = None
    if pd is not None:
        import types
        cols = [pd.Timestamp("2025-12-31"), pd.Timestamp("2024-12-31"), pd.Timestamp("2021-12-31")]
        inc = pd.DataFrame([[200.0, 100.0, float("nan")], [20.0, 10.0, float("nan")]], index=["Total Revenue", "Net Income"], columns=cols)
        bal = pd.DataFrame([[50.0, 40.0]], index=["Common Stock Equity"], columns=cols[:2])
        q = pd.DataFrame([[60.0, 55.0]], index=["Operating Revenue"], columns=[pd.Timestamp("2026-09-30"), pd.Timestamp("2026-06-30")])
        tk = types.SimpleNamespace(income_stmt=inc, balance_sheet=bal, cashflow=pd.DataFrame(), quarterly_income_stmt=q, quarterly_balance_sheet=pd.DataFrame())
        got = H.fetch("X", TODAY, types.SimpleNamespace(Ticker=lambda t: tk))
        if got["y"] != ["2024-12-31", "2025-12-31"] or got["rev"] != [100.0, 200.0] or got["eq"] != [40.0, 50.0] or got["ocf"] != [None, None]:
            out.append(f"  [표 읽기] 빈 해를 빼고 오래된 순으로 읽지 못합니다: {got['y']} {got['rev']}")
        if got["q"] != ["2026-06-30", "2026-09-30"] or got["qrev"] != [55.0, 60.0]:
            out.append(f"  [표 읽기] 분기를 읽지 못합니다: {got['q']}")
    old = _hist([1.0, 2.0, 3.0], [10.0, 20.0, 30.0]) | {"d": "2026-01-01"}
    new = {k: (v[1:] if isinstance(v, list) and len(v) == 3 else v) for k, v in _hist([1.0, 2.0, 3.0], [10.0, 20.0, 33.0]).items()} | {"d": "2026-12-01"}
    new["ni"] = [None, 3.0]
    m = H.merge(old, new)
    if m["rev"] != [10.0, 20.0, 33.0] or m["ni"] != [1.0, 2.0, 3.0] or m["d"] != "2026-12-01" or len(m["y"]) != 3:
        out.append(f"  [이어 붙이기] 옛 해를 버리거나 새 값으로 바꾸지 않습니다: {m['rev']} {m['ni']}")
    calls = []

    def ok_(t, d):
        calls.append(t)
        return dict(new)
    cache = {"OLD": {**old, "d": "2026-01-01"}, "NEW": {**old, "d": TODAY.isoformat()}}
    st = H.refresh(cache, ["NEW", "OLD", "B", "A"], TODAY, fetch_fn=ok_)
    if calls != ["B", "A", "OLD"] or st["new"] != 3:
        out.append(f"  [새로 받기] 없는 것 먼저, 그다음 오래된 것 순이어야 합니다: {calls}")

    def boom(t, d):
        raise RuntimeError("429")
    st = H.refresh({}, [f"T{i}" for i in range(40)], TODAY, stop_after=5, fetch_fn=boom)
    if st["fail"] != 5 or not st.get("stopped"):
        out.append(f"  [새로 받기] 연달아 막히면 접어야 합니다: {st}")
    return out


def check_facts_math() -> list[str]:
    """한 번뿐인 이익, 우선주 몫, 최근 네 분기, 주식 분할, 경기 타는 회사 — 거장들의 판단이 갈리는 계산."""
    import company_facts as F
    out = []
    # 지분을 판 이익이 섞인 회사(FIS) — PER 5배로 보여도 본업으로는 두 배 넘게 비싸다
    h = _hist([8e10, 9e10, 1e11, 1.1e11], [8e11] * 4)
    f = _facts(_row(mcap=1.5e12, ni=3e11, rev=8e11, opm=15.0), h)
    if not f["oneoff"] or not f["core_per"] or f["core_per"] < 14 or f["core_per"] > 25:
        out.append(f"  [일회성 이익] 영업이익보다 훨씬 큰 순이익을 그대로 씁니다: PER {f['core_per']}")
    if _facts(_row(mcap=1.5e12, ni=1.2e11, rev=1.2e12), _hist([1e11] * 4))["oneoff"]:
        out.append("  [일회성 이익] 평소 비율의 순이익을 일회성으로 봅니다")
    # 지분 이익이 늘 큰 지주회사는 일회성이 아니다
    if _facts(_row(mcap=1.5e12, ni=2.6e11, rev=8e11, opm=15.0), _hist([2.4e11] * 4, [8e11] * 4))["oneoff"]:
        out.append("  [일회성 이익] 해마다 지분 이익이 큰 회사를 일회성으로 봅니다")
    # 우선주가 큰 회사 — 시가총액은 보통주만이라 순이익도 보통주 몫만 견준다
    pf = _hist([1e11] * 4, eps=[1e4 * .85] * 4)
    f = _facts(_row(mcap=1e12, ni=.85e11), pf)
    if abs(f["own"] - .85) > .01 or abs(f["avg_per"] - 1e12 / .85e11) > .1:
        out.append(f"  [우선주] 보통주 몫을 가르지 않습니다: {f['own']} · 평균 PER {f['avg_per']}")
    q = _hist([1e11] * 4)
    if abs((F.ttm(q, "qrev") or 0) - sum(q["qrev"][1:])) > 1 or F.ttm({**q, "q": ["2025-06-30", *q["q"][1:]], "qrev": [1, None, 1, 1, 1]}, "qrev") is not None:
        out.append("  [최근 1년] 이어진 분기 넷만 더해야 합니다")
    if F.ttm({**q, "q": ["2025-03-31", "2025-06-30", "2025-12-31", "2026-06-30", "2026-09-30"]}, "qrev") is not None:
        out.append("  [최근 1년] 빠진 분기가 있는데 더했습니다")
    # 막 발표한 분기는 매출만 먼저 들어온다 — 이익까지 찬 분기에서 끊는다
    part = {**q, "qop": q["qop"][:4] + [None], "qni": q["qni"][:4] + [None]}
    if F.last_quarter(part) != 3 or F.last_quarter(q) != 4:
        out.append("  [최근 1년] 일부만 채워진 분기를 다 찬 분기로 봅니다")
    if (_facts(_row(), _hist([1e11] * 4, sh=[2.5e6, 1e7, 1e7, 1.05e7]))["share_chg"] or 99) > 6:
        out.append("  [주식 수] 분할·무상증자를 희석으로 셉니다")
    cyc = _hist([1e11, -5e10, 1e11, 3e11], [1e12, 7e11, 1.2e12, 2e12], op=[1.5e11, -4e10, 1.4e11, 4e11])
    f = _facts(_row(mcap=2e12, ni=3e11, industry="Semiconductors"), cyc)
    if not f["cyclic"] or f["loss_days"] != ["2023-12-31"] or _facts(_row(industry="Semiconductors"), _hist([1e11, 1.2e11, 1.5e11, 2e11]))["cyclic"]:
        out.append("  [경기순환] 업종과 실제로 꺾인 적이 있는지를 함께 보지 않습니다")
    px = [100.0] * 47 + [100.0 + i for i in range(13)]
    f = _facts(_row(mcap=1.12e9, ni=2.2e8, price=112.0), _hist([1e8, 1e8, 1e8, 1e8], [1.4e9] * 4), px)
    s = f["split"]
    if not s or s["day"] != "2025-12-31" or abs((1 + s["price"] / 100) - (1 + s["earn"] / 100) * (1 + s["mult"] / 100)) > .02:
        out.append(f"  [값의 분해] 주가 = 이익 × 배수로 나눠지지 않습니다: {s}")
    if F.implied_growth(15.0) is None or abs(F.implied_growth(15.0) - 9.0) > .01 or F.implied_growth(-3) is not None:
        out.append("  [담긴 기대] PER 15배면 요구 수익률만큼 늘어야 합니다")
    return out


# ── 2. 거장마다 다른 판단 ──────────────────────────────────────────────────
def check_lens_gates() -> list[str]:
    """정점 이익·적자·일회성 이익이 다시 '싼 회사'로 올라오지 않아야 하고, 꾸준한 회사는 통과해야 한다."""
    out = []
    steady = _hist([9e10, 1e11, 1.1e11, 1.2e11], [8e11, 1e12, 1.25e12, 1.55e12], eq=[5e11, 5.5e11, 6e11, 6.5e11])
    good = _facts(_row(mcap=1.0e12, ni=1.2e11, roe=19.0, rev=1.6e12, pbr=1.5), steady)
    peak = _facts(_row("P", mcap=2e12, ni=4e11, industry="Semiconductors", roe=60.0, opm=30.0),
                  _hist([5e10, -8e10, 6e10, 1.5e11], [9e11, 6e11, 1e12, 1.3e12], op=[7e10, -9e10, 8e10, 2e11], eq=[6e11] * 4))
    for pid in ("graham", "buffett", "munger", "lynch", "fisher"):
        a, b = _lens(pid, good), _lens(pid, peak)
        if not a or not a["gate"]:
            out.append(f"  [{pid}] 꾸준히 버는 회사를 떨어뜨립니다: {a and a['no'] and a['no']['head']}")
        if b and b["gate"]:
            out.append(f"  [{pid}] 적자였다가 정점에 온 순환 회사를 통과시킵니다")
        if b and not b["gate"] and not (b["no"] or {}).get("text"):
            out.append(f"  [{pid}] 떨어진 까닭이 없습니다")
    # 템플턴 — 한 번뿐인 이익이 낀 PER 은 본업 기준으로 다시 본다(FIS)
    fis = _facts(_row(mcap=1.5e12, ni=3e11, rev=8e11, opm=15.0), _hist([8e10, 9e10, 1e11, 1.1e11], [8e11] * 4))
    t = _lens("templeton", fis)
    if not t or t["gate"] or "본업" not in t["no"]["head"]:
        out.append(f"  [템플턴] 일회성 이익으로 싸 보이는 회사를 거르지 못합니다: {t and t['no']}")
    # 소로스 — 이익은 줄고 값만 오른 회사는 '믿음이 올린 값'이라고 말한다
    s = _lens("soros", _facts(_row(mcap=3e12, ni=8e10, chg52=200.0, vs200=60.0, off_hi=-2.0), _hist([1e11] * 4), [1e5] * 48 + [1e5 * (1 + i / 6) for i in range(1, 13)]))
    if not s or not s["gate"] or not any("믿음" in x["head"] for x in s["pool"]):
        out.append("  [소로스] 이익 없이 오른 값을 알아보지 못합니다")
    # 드러켄밀러 — 200일선 아래거나 이익이 꺾이면 고르지 않는다
    if (_lens("druckenmiller", _facts(_row(vs200=-10.0), steady)) or {"gate": True})["gate"] or (_lens("druckenmiller", _facts(_row(), {**steady, "qop": [5e10, 5e10, 5e10, 4e10, 3e10]})) or {"gate": True})["gate"]:
        out.append("  [드러켄밀러] 추세가 꺾였거나 이익이 줄어드는 회사를 고릅니다")
    if _lens("munger", _facts(_row(sector="Financial Services"), steady)) or _lens("klarman", _facts(_row(sector="Financial Services"), steady)):
        out.append("  [금융업] 빚이 영업 재료인 회사를 빚 기준으로 재면 안 됩니다")
    if _lens("graham", _facts(_row(), _hist([1e11, 1e11]))) is not None:
        out.append("  [짧은 역사] 3년이 안 되는 회사는 여러 해 판단을 하지 않아야 합니다")
    return out


def _crowd(n: int = 160) -> list[tuple[dict, dict]]:
    """성격이 제각각인 가상의 회사들 — 씨앗을 고정해 늘 같은 회사가 나온다."""
    rnd, out = random.Random(7), []
    for i in range(n):
        m, k = ("KR", 1.0) if i % 2 else ("US", 1e-3)
        g, base = rnd.uniform(.75, 1.6), rnd.uniform(2e11, 4e13) * k
        rev = [base * g ** j * rnd.uniform(.9, 1.1) for j in range(4)]
        mar = [rnd.uniform(-.1, .4) if rnd.random() < .25 else rnd.uniform(.05, .25) for _ in range(4)]
        op = [r * x for r, x in zip(rev, mar)]
        ni = [o * rnd.uniform(.6, 1.0) for o in op]
        eq = [base * rnd.uniform(.4, 1.5)] * 4
        now = (ni[-1] if ni[-1] > 0 else rev[-1] * .05) * rnd.uniform(.5, 3)
        h = _hist(ni, rev, op=op, eq=eq, liab=[base * rnd.uniform(.1, 1.5)] * 4, debt=[base * rnd.uniform(0, .8)] * 4, cash=[base * rnd.uniform(.02, .9)] * 4, inv=[base * .1] * 4, rec=[base * .1] * 4,
                  ca=[base * rnd.uniform(.2, 1.2)] * 4, cl=[base * rnd.uniform(.1, .7)] * 4, assets=[eq[0] * 2] * 4, ocf=[abs(x) * rnd.uniform(.4, 2) for x in ni],
                  capex=[-base * rnd.uniform(.01, .2) for _ in range(4)], da=[base * .05] * 4, div=[-base * .01 if rnd.random() < .8 else None] * 4, buy=[None] * 4, sh=[1e7 * (1 + rnd.uniform(-.1, .15) * j) for j in range(4)],
                  rd=[r * rnd.uniform(0, .2) for r in rev] if rnd.random() < .6 else [None] * 4, int=[base * .01] * 4, qinv=[base * .1 * rnd.uniform(.7, 1.6) for _ in range(5)])
        if i % 5 == 0:
            h["y"] = [f"{y}-03-31" for y in (2023, 2024, 2025, 2026)]
        mcap = max(abs(now) * rnd.uniform(3, 60), base * .1)
        px = [mcap / 1e7 * rnd.uniform(.4, 1.9) for _ in range(59)] + [mcap / 1e7]
        r = _row(f"T{i}", m, mcap, now, pbr=mcap / eq[0], roe=rnd.uniform(-10, 60), opm=mar[-1] * 100, rev=rev[-1] * 1.05, chg52=rnd.uniform(-50, 300), vs200=rnd.uniform(-40, 90), off_hi=rnd.uniform(-70, 0),
                 industry=rnd.choice(["Semiconductors", "Banks - Regional", "Packaged Foods", "Biotechnology", "Oil & Gas E&P"]))
        f = _facts(r, h, px)
        f["z"] = {k2: rnd.uniform(-2.5, 2.5) for k2 in ("mom", "trend", "value", "quality", "lowvol")}
        f["bt"] = {"name": "12개월 상승률 가운데 · 출렁임 보통 · 열 달 평균선 위", "n": 300, "hit": rnd.uniform(40, 62), "ex": rnd.uniform(-3, 5)}
        out.append((r, f))
    return out


_ODD = re.compile(r"nan|None|\binf\b|— 배|  |원(?:는|가|를|라|와|로)(?=[ ,.])|달러(?:은|을|이라|으로|과)(?=[ ,.])|배(?:은|을|이라|으로|과)(?=[ ,.])|%(?:은|을|이라|으로|과)(?=[ ,.])|-0%|\+0%|-\d[\d,.]*%씩")


def check_lens_language() -> list[str]:
    """160곳 × 11명이 만들 수 있는 모든 문장에서 조사·빈 값·마이너스 표기가 어긋난 것, 그림이 안 그려지는 것을 찾는다."""
    import lens_charts as G
    import master_lens as L
    out, n = [], 0
    peers = {"Packaged Foods": {"KR": {"n": 6, "med": 9.0, "pers": [5.0, 7.0, 9.0, 9.0, 11.0, 20.0]}, "US": {"n": 5, "med": 18.0, "pers": [12.0, 15.0, 18.0, 22.0, 30.0]}}}
    for r, f in _crowd():
        for pid in L.LENS:
            raw = _lens(pid, f, r["mkt"], peers=peers, median_vol=40.0, median_m12=10.0)
            if not raw:
                continue
            n += 1
            for x in raw["pool"]:
                for k in ("head", "text", "short"):
                    if (g := _ODD.search(x[k])) and len(out) < 8:
                        out.append(f"  [{pid}·{x['kind']}] 어색한 말: …{x[k][max(0, g.start() - 20):g.end() + 12]}…")
            if raw.get("chart") and (not (svg := G.svg(raw["chart"])) or "nan" in svg or "None" in svg):
                out.append(f"  [{pid}] 그림이 그려지지 않습니다: {str(raw['chart'])[:80]}")
    if n < 900:
        out.append(f"  [분석 수] {n}건뿐입니다 — 거장 대부분이 답하지 못합니다")
    for w, t, want in (("3조 원", "은", "3조 원은"), ("4.6배", "은", "4.6배는"), ("42%", "이", "42%가"), ("35억 달러", "으로", "35억 달러로"), ("서울", "으로", "서울로"), ("GS", "이", "GS가"), ("Netflix", "을", "Netflix를")):
        if L.J(w, t) != want:
            out.append(f"  [조사] J({w!r}, {t!r}) = {L.J(w, t)!r} (기대 {want!r})")
    for v, m, want in ((3.52e12, "KR", "3.5조 원"), (-5.98e11, "KR", "-5,980억 원"), (8.49e10, "US", "849억 달러"), (3.7e8, "US", "3.7억 달러"), (3.88e7, "US", "3,880만 달러"), (None, "KR", "—")):
        if L.amt(v, m) != want:
            out.append(f"  [금액] amt({v}) = {L.amt(v, m)!r} (기대 {want!r})")
    if L.years_text(["2023-03-31", "2024-03-31", "2025-03-31"]) != "2023~2025년 3월 결산" or L.years_text(["2022-12-31", "2023-12-31"]) != "2022년과 2023년":
        out.append("  [해 이름] 이어진 해를 줄여 쓰지 못합니다")
    if set(L.LENS) | {"dalio", "bogle"} != set(L.METHOD):
        out.append("  [묻는 것] 거장마다 묻는 것과 답을 구하는 법이 있어야 합니다")
    return out


def check_no_copy_paste() -> list[str]:
    """한 카드(거장 한 명, 두 나라 여섯 종목) 안에서 — 같은 문장이 두 번 나오지 않고, 같은 나라의 제목은 서로 다른 이야기로 시작한다."""
    import master_lens as L
    out = []
    crowd = _crowd()
    for pid in L.LENS:
        used, seen, heads = {}, [], {}
        for m in ("KR", "US"):
            raws = [raw for r, f in crowd if r["mkt"] == m and (raw := _lens(pid, f, m, median_vol=40.0, median_m12=10.0)) and raw["gate"]]
            for raw in sorted(raws, key=lambda x: -x["score"])[:3]:
                c = L.compose(raw, used, mkt=m)
                seen += [x["t"] for x in c["read"]]
                heads.setdefault(m, []).append(c["read"][0]["k"])
                if len(c["read"]) < 1 or not c["head"]:
                    out.append(f"  [{pid}] 빈 분석이 나옵니다")
        bone = [re.sub(r"[\d.,]+", "#", s) for s in seen]                  # 숫자만 다른 문장도 같은 문장으로 센다
        long_twins = {b for b in bone if bone.count(b) > 1 and len(b) > 75}
        if long_twins:
            out.append(f"  [{pid}] 뜻 풀이까지 붙은 같은 문장이 되풀이됩니다: {next(iter(long_twins))[:70]}…")
        for m, ks in heads.items():
            if len(ks) == 3 and len(set(ks)) == 1:
                out.append(f"  [{pid} {m}] 세 종목이 모두 같은 이야기({ks[0]})로 시작합니다")
    return out


# ── 3. 시장 전체 숫자 ──────────────────────────────────────────────────────
def check_two_countries_differ() -> list[str]:
    """달리오·보글 카드 — 두 번째 나라는 풀이를 되풀이하지 않고 앞 나라와 견준다."""
    import investors as I
    import master_lens as L
    out = []
    a = {"w": {"주식": 30, "장기채": 40, "금": 30}, "risk": {"주식": 84, "장기채": 10, "금": 6}, "months": 36, "corr": -.19, "dd": -12, "dd0": -41, "ret": 44, "ret0": 138, "y1": {"주식": 35, "장기채": -12, "금": -24}}
    b = {**a, "risk": {"주식": 35, "장기채": 49, "금": 16}, "months": 60, "corr": .54, "dd": -19, "dd0": -20, "ret": 11, "ret0": 76, "y1": {"주식": 8, "장기채": -4, "원자재": 27, "금": -16}}
    c = {"n": 140, "win": 63, "bench": 147, "median": 80, "mean": 160, "mean_wo_top": 90, "top": 14, "lost": 30, "years": 5.0, "again": 49, "again_n": 500, "bins": [1, 2, 3, 4, 5, 6, 7], "best": [["가", 900], ["나", 700]]}
    d = {**c, "n": 491, "win": 175, "bench": 76, "again": 38, "again_n": 1900, "median": 41, "mean": 88, "mean_wo_top": 47, "top": 49, "lost": 110, "best": [["A", 1500], ["B", 800]]}
    split = lambda v: {x.strip() for r in v["read"] for x in re.split(r"(?<=[.])\s+", r["t"]) if len(x) > 12}      # noqa: E731
    for what, one, two in (("달리오", L.dalio_view(a, "KR"), L.dalio_view(b, "US", a)), ("보글", L.bogle_view(c, "KR"), L.bogle_view(d, "US", c))):
        if (same := split(one) & split(two)):
            out.append(f"  [{what}] 두 나라 칸에 같은 문장: {same}")
        if "한국(" not in " ".join(r["t"] for r in two["read"]):
            out.append(f"  [{what}] 두 번째 나라는 앞 나라와 견줘야 합니다")
    text = L.dalio_view(b, "US", a)["read"][-1]["t"]
    if "원자재(+27%)가 끌고 금(-16%)이" not in text:
        out.append(f"  [조사] 괄호 앞 낱말에 맞춰야 합니다: {text}")
    if L.dalio_view(None, "US", a) or L.bogle_view(None, "KR") or len(L.dalio_view(b, "US")["read"]) != 4:
        out.append("  [빈 자료] 한 나라만 있어도 그대로 풀어 써야 합니다")
    rows = [{"role": "주식", "weight": 30, "name": "가", "m1": 1.0, "y1": 2.0}]
    if "경기가 좋아질 때" not in I._etf_list(rows, True) or "경기가 좋아질 때" in I._etf_list(rows, True, False):
        out.append("  [자산] 몫의 역할은 첫 나라에서 한 번만 적어야 합니다")
    return out


def check_market_base() -> list[str]:
    """신호 성적(사이먼스)·승률(보글)·위험의 몫(달리오)·업종 견주기(템플턴)."""
    import lens_charts as G
    import market_base as B
    import master_lens as L
    out = []
    rnd = random.Random(3)
    # 오르던 것이 계속 오르는 가상의 시장 — '많이 오른 종목' 신호의 승률이 절반을 넘어야 한다
    px = {}
    for i in range(60):
        g, v, c = (i - 30) / 1000, 100.0, []
        for _ in range(60):
            v *= 1 + g + rnd.uniform(-.03, .03)
            c.append(v)
        px[f"T{i}"] = c
    bt = B.backtest(px)
    if not bt or bt["T59"]["hit"] < 60 or bt["T0"]["hit"] > 45 or "상위 20%" not in bt["T59"]["name"]:
        out.append(f"  [신호 성적] 추세가 이어지는 시장인데 성적이 틀립니다: {bt.get('T59')} / {bt.get('T0')}")
    if B.backtest({k: px[k] for k in list(px)[:10]}):
        out.append("  [신호 성적] 종목이 몇 안 되면 말하지 않아야 합니다")
    od = B.odds(px, px["T40"], {t: t for t in px})
    if not od or od["n"] != 60 or not 15 <= od["win"] <= 24 or sum(od["bins"]) != 60:
        out.append(f"  [승률] 시장을 이긴 종목 수가 틀립니다: {od}")
    v = L.bogle_view(od, "KR")
    if not v or not G.svg(v["chart"]) or f"{od['win']}곳" not in v["head"]:
        out.append("  [보글] 승률 카드를 만들지 못합니다")
    a = [100 * (1.01 ** i) * (1 + .08 * (-1) ** i) for i in range(60)]
    b = [100 * (1.002 ** i) * (1 + .01 * (-1) ** i) for i in range(60)]
    rk = B.risk_split({"주식": a, "장기채": b, "금": [100.0 + i for i in range(60)]}, {"주식": 30.0, "장기채": 60.0, "금": 10.0})
    if not rk or abs(sum(rk["risk"].values()) - 100) > .5 or rk["risk"]["주식"] < 70:
        out.append(f"  [위험의 몫] 크게 흔들리는 자산이 위험 대부분을 차지해야 합니다: {rk and rk['risk']}")
    v = L.dalio_view(rk, "US")
    if not v or not G.svg(v["chart"]) or "상관계수" not in v["read"][1]["t"]:
        out.append("  [달리오] 위험의 몫 카드를 만들지 못합니다")
    z = B.zscores([_row(f"T{i}", chg52=float(i), beta=1.0 + i / 50) for i in range(40)] + [_row("X", chg52=900.0)])
    if z["X"]["mom"] != 2.5 or z["T0"]["mom"] > -1:
        out.append(f"  [표준점수] 한 종목의 폭등이 점수를 독차지합니다: {z['X']}")
    pr = B.peers({"a": {"core_per": 5.0, "industry": "Steel", "mkt": "KR"}, "b": {"core_per": 15.0, "industry": "Steel", "mkt": "KR"}, "c": {"core_per": None, "industry": "Steel", "mkt": "US"}})
    if pr["Steel"]["KR"]["med"] != 10.0 or "US" in pr["Steel"]:
        out.append(f"  [업종 견주기] 나라별 가운데 PER 이 틀립니다: {pr}")
    return out


# ── 4. 다시 거르기 · 달라진 것 ───────────────────────────────────────────────
def _market() -> tuple[dict, dict, dict, dict]:
    """작은 시장 하나 — 꾸준한 회사 다섯(같은 업종 셋), 정점에 온 순환 회사 하나, 역사가 짧은 회사 하나."""
    import deep_view as D
    good = lambda k: _hist([v * k for v in (9e10, 1e11, 1.1e11, 1.2e11)], [8e11, 1e12, 1.25e12, 1.55e12], eq=[5e11, 5.5e11, 6e11, 6.5e11])      # noqa: E731
    rows = [_row(f"G{i}", mcap=9e11 + i * 1e10, ni=1.2e11, roe=19.0, rev=1.6e12, pbr=1.4, opm=16.0, debt=40.0, industry="Packaged Foods" if i < 3 else f"Ind{i}") for i in range(5)]
    rows += [_row("PEAK", mcap=2e12, ni=4e11, industry="Semiconductors", roe=60.0, opm=30.0, debt=30.0, pbr=1.4), _row("YOUNG", mcap=1e12, ni=1.2e11, roe=20.0, opm=20.0, debt=30.0)]
    hist = {f"G{i}": good(1 + i / 50) for i in range(5)} | {"PEAK": _hist([5e10, -8e10, 6e10, 1.5e11], [9e11, 6e11, 1e12, 1.3e12], op=[7e10, -9e10, 8e10, 2e11], eq=[6e11] * 4), "YOUNG": _hist([1e11, 1.2e11])}
    px = {r["t"]: {"c": [r["price"] * (.6 + .4 * i / 59) for i in range(60)], "a": [r["price"] * (.6 + .4 * i / 59) for i in range(60)]} for r in rows}
    ctx = {m: {"y10": 3.6, "median_per": 15.0, "count": 7} for m in ("KR", "US")}
    lctx = {m: D.lens_ctx(m, ctx[m], {}, MONTHS, TODAY) for m in ctx}
    facts = D.prepare({"KR": rows, "US": []}, hist, px, lctx)
    return {"KR": rows, "US": []}, facts, lctx, ctx


def check_quarters_read_with_season() -> list[str]:
    """분기 이익은 앞 분기가 아니라 1년 전 같은 분기와 함께 읽는다.
    2026-12-27: 애플(1년 전보다 +10%)을 '3분기 연속 줄었다'로 떨어뜨렸다. '연속 감소'로 적힌 48곳 가운데 20곳이 1년 전보다 늘어난 회사였다."""
    out = []
    base = _hist([9e10, 1e11, 1.1e11, 1.2e11])

    def dru(qop: list, **kw) -> dict:
        return _lens("druckenmiller", _facts(_row(**kw), {**base, "qop": qop})) or {}
    kinds = lambda raw: {x["kind"]: x["tone"] for x in raw["pool"]}                                # noqa: E731
    apple = dru([3.24e10, 5.09e10, 3.59e10, 3.57e10, 3.56e10])
    if kinds(apple).get("streak") or "철을 타는" not in next(x["text"] for x in apple["pool"] if x["kind"] == "yoy") or "연속 줄" in apple["no"]["head"]:
        out.append(f"  [철] 1년 전보다 는 회사를 '연속 감소'로 떨어뜨리면 안 됩니다: {kinds(apple)} · {apple['no']['head']}")
    toy = dru([3.0e10, 9.0e10, 5.0e10, 4.5e10, 4.2e10])                                                # 1년 전보다 +40%
    if not toy["gate"]:
        out.append("  [철] 1년 전보다 크게 늘었고 주가 흐름도 좋으면, 앞 분기보다 줄었다는 까닭만으로 떨어뜨리지 않아야 합니다")
    meta = dru([2.05e10, 2.47e10, 2.29e10, 1.88e10, 1.30e10])
    if kinds(meta).get("streak") != "bad" or meta["gate"] or "3분기 연속 줄어" not in meta["no"]["head"]:
        out.append(f"  [철] 1년 전보다도 줄었으면 나빠진 것입니다: {kinds(meta)} · {meta['no']['head']}")
    cruise = dru([7.5e10, 1.8e10, 2.3e10, 3.6e10, 6.2e10])
    if kinds(cruise).get("streak") != "bad" or "1년 전에는 못 미친다" not in cruise["no"]["head"] or "accel" in kinds(cruise) or cruise["gate"]:
        out.append(f"  [철] 내리 늘었어도 1년 전만 못하면 칭찬하지 않아야 합니다: {kinds(cruise)} · {cruise['no']['head']}")
    costco = dru([3.3e10, 2.46e10, 2.6e10, 2.81e10, 3.76e10])
    if "accel" in kinds(costco):
        out.append("  [철] 원래 대목인 분기에 뛴 것을 '속도가 빨라진다'고 하면 안 됩니다")
    fast = dru([1.0e10, 1.1e10, 1.3e10, 1.7e10, 2.6e10])
    if kinds(fast).get("accel") != "good" or kinds(fast).get("streak") != "good" or not fast["gate"]:
        out.append(f"  [철] 정말 빨라지는 회사는 그대로 알아봐야 합니다: {kinds(fast)}")
    return out


def check_lens_reads_right() -> list[str]:
    """숫자를 거꾸로 읽지 않는가 — 2026-12-27 에 653개 회사의 글을 읽다가 찾은 어긋남을 그대로 다시 재 본다.
    순손실인 LG에너지솔루션을 '나쁜 해를 견디는 힘'이라 하고, 지금도 적자인 보잉에 '흑자가 적자로 바뀐다'고 하고, 값과 이익이 똑같이 오른 엑슨모빌을 '믿음이 실적을 못 따라왔다'고 했다."""
    out = []

    def pool(pid: str, r: dict, h: dict, px: list | None = None, **ctx) -> dict:
        raw = _lens(pid, _facts(r, h, px), r["mkt"], **ctx)
        return {x["kind"]: x for x in raw["pool"]} | {"_": raw} if raw else {}

    def need(what: str, x: dict | None, tone: str | None, *words: str, no: tuple = ()) -> None:
        t = f"{x['head']} {x['text']}" if x else ""
        if not x or tone and x["tone"] != tone or any(w not in t for w in words) or any(w in t for w in no):
            out.append(f"  [{what}] {x and x['tone']} · {t[:150] or '사실이 없습니다'}")
    # 순손실인데 영업은 흑자 — 칭찬하지 않는다
    thin = _hist([8e10, 1.2e11, -1e11, -1.1e11], opm=.03)
    need("순손실인데 칭찬", pool("munger", _row(ni=-2.4e11, opm=3.0, per=None), thin).get("stress"), "bad", "순손실", no=("견디는 힘",))
    # 지금이 지난 몇 해보다 나쁘다
    now_bad = _hist([1e11] * 4, opm=.10, qop=[2e10, 1e10, 1e10, 1e10, 1e10])
    need("지금이 가장 나쁨", pool("munger", _row(), now_bad).get("stress"), "bad", "가장 나쁜 해보다", no=("견디는 힘이",))
    # 지금도 적자인 회사
    rev = [1e12] * 4
    red = _hist([-5e10, -2e10, -1.2e11, -2e10], rev=rev, op=[-3e10, -1e10, -1.6e11, -1e10], qop=[-1e9] * 5, qni=[-1e9] * 5)
    r_red = _row(ni=-4e9, per=None, opm=-.4)
    need("지금도 적자", pool("munger", r_red, red).get("stress"), "bad", "지금도", "불어납니다", no=("흑자가",))
    need("이자도 못 번다", pool("marks", {**r_red, "net_cash": False}, {**red, "cash": [1e10] * 4, "debt": [5e11] * 4}).get("live"), "bad", "이자를 못 낸다")
    need("적자에서 덜 적자", pool("fisher", _row(ni=-4e9, per=None, opm=-1.0), _hist([-3e11, -2e11, -1e11, -5e10], rev=[5e11, 6e11, 8e11, 1e12], op=[-2e11, -1.5e11, -1e11, -3e10], qop=[-1e9] * 5)).get("margin"), "flat", "적자 폭", no=("더 남는다",))
    # 값과 이익이 나란히 오른 회사
    px = [73000.0] * 48 + [73000.0 + 27000.0 * i / 11 for i in range(12)]
    need("나란히 오름", pool("soros", _row(ni=1.37e11, opm=20.0), _hist([9e10, 9.5e10, 9.8e10, 1e11], opm=.18), px).get("split"), "good", "나란히", no=("못 따라왔다",))
    # 이익이 보통 해 수준인 경기순환주에 정점의 경고를 하지 않는다
    steel = {"industry": "Steel", "sector": "Basic Materials"}
    need("보통 해의 경기순환주", pool("lynch", _row(ni=1.1e11, **steel), _hist([1.8e11, 1.0e11, .6e11, 1.0e11])).get("type"), "flat", "정점과는 거리")
    need("정점의 경기순환주", pool("lynch", _row(ni=3e11, opm=30.0, **steel), _hist([1.8e11, 1.0e11, .6e11, 1.0e11], opm=.3)).get("type"), "bad", "정점이라는 신호")
    need("린치가 보기로 든 업종", pool("lynch", _row(ni=.78e11, industry="Auto Manufacturers"), _hist([.74e11, 1.2e11, 1.25e11, .94e11])).get("type"), None, "경기순환주", "보기로 든")
    # 적자를 오간 회사에 성장률(PEG)을 들이대지 않는다
    turn = pool("lynch", _row(ni=5e11, opm=50.0), _hist([5e10, -1e11, -5e10, 1e11], opm=.4))
    need("들쭉날쭉한 이익의 PEG", turn.get("peg"), "flat", "고르게", no=("해마다 78% 크는 회사",))
    # 재고는 물건을 파는 회사에서만 본다
    stock = dict(qinv=[5e10, 5e10, 5e10, 5e10, 9e10])
    if "inv" not in pool("lynch", _row(), _hist([1e11] * 4, **stock)) or "inv" in pool("lynch", _row(industry="Airlines"), _hist([1e11] * 4, **stock)):
        out.append("  [재고] 물건을 파는 회사의 재고는 보고, 항공사의 기름·부품 재고로는 말하지 않아야 합니다")
    # '이 속도가 이어지면' — 이익이 3% 늘었는데 PER 이 37배에서 23배로 내려간다고 하지 않는다
    q = [.9e11 / 4 * k for k in (1, 1, 1, 1, 1.03)]
    slow = pool("druckenmiller", _row(ni=4e10, per=25.0, opm=30.0), _hist([4e10] * 4, op=[.9e11] * 4, rev=[3e11] * 4, qop=q))
    if "run" in slow:
        out.append(f"  [이어지면] 3% 늘어난 회사에 할 말이 아닙니다: {slow['run']['head']}")
    # 뜻 없는 숫자를 늘어놓지 않는다
    far = _hist([-2.9e11, 1e11, 1e11, 1e11])                                                          # 평균 이익 25억 원 — 빚 갚는 데 400년
    r_far = _row(ni=1.2e11)
    need("300배", pool("graham", r_far, {**far, "debt": [1e12] * 4}).get("avg"), "bad", "모두 더해도")
    need("빚 400년", pool("buffett", r_far, {**far, "debt": [1e12] * 4}).get("debt"), "bad", "40년 넘게", no=("400년",))
    need("자본이 얇은 ROE", pool("buffett", _row(), _hist([1e11] * 4, eq=[2e10, 2e10, 2e10, 2e10])).get("roe"), "flat", "얇은 자본")
    need("현금이 이익의 열 배", pool("munger", _row(ni=1e10, per=100.0), _hist([1e10] * 4, ocf=[1e11] * 4)).get("cash"), "flat", "현금으로 값을", no=("1000원",))
    need("통장은 적자", pool("munger", _row(), _hist([1e11] * 4, ocf=[-5e10] * 4)).get("cash"), "bad", "장부는 흑자", no=("-50원",))
    need("쌓이는 현금이 너무 적다", pool("klarman", _row(mcap=2e13, ni=1e11, pbr=20.0), _hist([1e11] * 4, ocf=[1.5e11] * 4)).get("fcf"), "flat", "뿐", "국채")
    import master_lens as L
    if L.x_(33027) != "300배 이상" or L.fix("PER 300배 이상라 비싸고 300배 이상로 뛰었지만 300배 이상를 넘고 300배 이상지만") != "PER 300배 이상이라 비싸고 300배 이상으로 뛰었지만 300배 이상을 넘고 300배 이상이지만":
        out.append(f"  [조사] {L.x_(33027)} · {L.fix('PER 300배 이상라 비싸고 300배 이상로 뛰었지만 300배 이상를 넘고 300배 이상지만')}")
    # 합친 장부 — 할부금융을 가진 자동차 회사, 상장 자회사를 거느린 지주회사
    debt = {**_hist([1e11] * 4), "debt": [1.7e12] * 4, "ocf": [-1e10] * 4}
    car, hold = _row("005380.KS", industry="Auto Manufacturers"), _row("001040.KS", industry="Conglomerates")
    need("할부금융의 빚", pool("buffett", car, debt).get("debt"), "flat", "할부")
    need("지주회사의 빚", pool("graham", hold, debt).get("debt"), "flat", "자회사")
    if pool("klarman", car, debt) or "cash" in pool("munger", car, debt):
        out.append("  [할부금융] 고객에게 빌려준 돈이 섞인 현금흐름으로 '돈이 샌다'고 하면 안 됩니다")
    need("지주회사의 현금", pool("klarman", hold, {**_hist([1e11] * 4), "ocf": [6e11] * 4}).get("fcf"), "flat", "자회사 지분만큼")
    return out


def check_big_sides() -> list[str]:
    """대형주 카드 — 회사마다 '눈에 띄는 점'과 '걸리는 점'이 다르고, 고른 사람을 막아선 사람으로 세우지 않고, 가장 가까웠던 사람을 바르게 짚는다.
    2026-12-27: 스무 장이 모두 '11명 가운데 고른 사람 0 … 예: 버핏' 한 틀이라 복붙처럼 읽혔다."""
    import deep_view as D
    import investor_rules as R
    import investors as I
    out = []
    rows, facts, lctx, ctx = _market()
    cands, _ = R.run_screens(rows["KR"], extra=D.WIDE, macro={"y10": 3.6})
    new, _miss = D.rerank(cands, facts, lctx["KR"])
    picks = {p: [dict(c) for c in cs[:3]] for p, cs in new.items()}
    big = R.bigcap_review(rows["KR"], picks, {}, ctx["KR"], order={p: [c["t"] for c in cs] for p, cs in new.items()}, deep=D.gate(facts, lctx["KR"]))
    D.big_sides(big, facts, lctx["KR"])
    two = [x for x in big if x.get("good") and x.get("bad")]
    if len(two) < len(big) * .7:
        out.append(f"  [두 시선] 여러 해 실적이 있는 회사는 두 쪽이 모두 있어야 합니다: {len(two)}/{len(big)}")
    for x in two:
        st = {v["pid"]: v["state"] for v in x["verdicts"]}
        if x["good"]["pid"] == x["bad"]["pid"] or st[x["bad"]["pid"]] in ("pick", "rank"):
            out.append(f"  [두 시선] {x['name']}: 고른 사람이나 같은 사람을 막아선 사람으로 세웠습니다")
        if not x["good"]["head"] or len(x["bad"]["text"]) < 15:
            out.append(f"  [두 시선] {x['name']}: 까닭이 비었습니다")
    for tone in ("good", "bad"):
        who = [x[tone]["pid"] for x in two]
        if len(two) >= 6 and max(who.count(p) for p in who) > len(two) * .6:
            out.append(f"  [되풀이] {tone}: 한 사람이 너무 많이 나옵니다 {who}")
    raw = lambda gate, score=0: {"gate": gate, "score": score}                                      # noqa: E731
    cases = [(({"pid": "marks", "state": "rank", "rank": 7, "k": 3, "why": ""}, None), 7 / 3, "7위라, 3곳만"), (({"pid": "buffett", "state": "hold", "why": ""}, None), 1.0, "이슈 때문에"),
             (({"pid": "simons", "state": "fail", "kind": "종합 점수", "why": "다섯 숫자의 합이 143곳 가운데 17위 — 15위 안만 골라요"}, raw(True)), 17 / 15, "17위인데, 15위 안에서만"),
             (({"pid": "buffett", "state": "fail", "kind": "수익성·재무", "why": "부채비율 261% — 80% 를 넘어요"}, raw(True, 50)), 3.5, "부채비율 261%"),
             (({"pid": "simons", "state": "fail", "kind": "종합 점수", "why": "다섯 숫자의 합이 500곳 가운데 439위 — 50위 안만 골라요"}, raw(True)), None, ""),
             (({"pid": "lynch", "state": "fail", "kind": "비싸서", "why": "PER"}, raw(False)), None, ""), (({"pid": "marks", "state": "fail", "kind": "데이터 없음", "why": "x"}, raw(True)), None, ""), (({"pid": "marks", "state": "pick", "why": ""}, None), None, "")]
    for args, want, need in cases:
        got = D._miss(*args)
        if (got is None) != (want is None) or got and (abs(got[0] - want) > .01 or need not in got[1]):
            out.append(f"  [가까웠던 사람] {args[0]['pid']} {args[0]['state']}: {got} (기대 {want} · {need})")
    page = I.render_bigcaps({"bigcaps": {"KR": big, "US": []}, "stats": {"KR": {"ok": 150}, "US": {"ok": 503}}})
    if page.count("눈에 띄는 점") != len([x for x in big if x.get("good")]) or "고른 사람 <b>0</b>" in page or "번 가운데 고른 것은" not in page or page.count('class="bg-faces"') != len([x for x in big if x.get("good") or x.get("bad")]):
        out.append("  [화면] 두 시선·얼굴 줄·모두 세어 본 한 줄이 나와야 하고 '고른 사람 0'은 되풀이하지 않아야 합니다")
    # 같은 회사를 여럿이 고르면 소개는 처음 한 번만 자세히
    prof = {"what": "운동화를 만듭니다.", "position": "세계 셋째입니다.", "moat": "팬이 많습니다.", "moat_level": "강함", "src": "ai"}
    parts = I._card_parts({"stats": {}, "picks": {}, "etf": {"dalio": {"KR": [], "US": []}, "bogle": {"KR": [], "US": []}}, "market": {}, "themes": {}, "date": "2026-12-27"})
    first, second = parts["company"](prof), parts["company"](prof)
    if "세계 셋째" not in first or "세계 셋째" in second or "운동화를 만듭니다" not in second or "세계 둘째" not in parts["company"]({**prof, "what": "딴 회사", "position": "세계 둘째입니다."}):
        out.append("  [회사 소개] 두 번째부터는 무슨 회사인지 한 줄만 적어야 합니다")
    return out


def check_rerank() -> list[str]:
    """1년 숫자 1위였던 정점 회사는 떨어지고 까닭이 남는다. 한 업종은 둘까지, 역사가 짧은 회사는 맨 뒤. 며칠째·달라진 것을 센다."""
    import deep_view as D
    import investor_rules as R
    import masters_page as MP
    out = []
    rows, facts, lctx, ctx = _market()
    cands, _ = R.run_screens(rows["KR"], extra=D.WIDE, macro={"y10": 3.6})
    if cands["buffett"][0]["t"] != "PEAK":
        out.append(f"  [준비] 1년 숫자로는 정점 회사가 1위여야 합니다: {[c['t'] for c in cands['buffett']]}")
    new, miss = D.rerank(cands, facts, lctx["KR"])
    got = [c["t"] for c in new["buffett"]]
    if "PEAK" in got or [x["t"] for x in miss["buffett"]] != ["PEAK"] or not miss["buffett"][0]["text"]:
        out.append(f"  [다시 거르기] 정점 이익 회사가 남거나 까닭이 없습니다: {got} / {miss['buffett']}")
    if got[-1] != "YOUNG" or sum(facts[t]["industry"] == "Packaged Foods" for t in got[:4]) != 2:
        out.append(f"  [다시 거르기] 같은 업종은 둘까지, 역사가 짧은 회사는 맨 뒤여야 합니다: {got}")
    picks = {"KR": {p: [dict(c) for c in cs[:3]] for p, cs in new.items()}, "US": {}}
    old = [dict(new["buffett"][0], since="2026-12-20", days=4, m={"px_date": "2026-12-23"}), {"t": "PEAK", "name": "PEAK", "m": {"px_date": "2026-12-23"}}]
    prev = {"date": "2026-12-24", "picks": {"KR": {"buffett": old}, "US": {}}}
    D.attach(picks, facts, lctx, prev, TODAY)
    a, b = picks["KR"]["buffett"][0], picks["KR"]["buffett"][1]
    if (a.get("since"), a.get("days")) != ("2026-12-20", 5) or (b.get("since"), b.get("days")) != (TODAY.isoformat(), 1):
        out.append(f"  [며칠째] 이어 고른 날수를 세지 못합니다: {a.get('since')} {a.get('days')} / {b.get('since')} {b.get('days')}")
    if not a.get("lens", {}).get("read") or "reason" in a:
        out.append("  [분석 글] 픽에 여러 해 분석을 붙이지 않거나 예전 문장 틀이 남았습니다")
    ch = D.changes(picks, {"KR": {}, "US": {}}, {"KR": new, "US": {}}, {"KR": miss, "US": {}}, prev, rows, facts, lctx)
    bf = next((c for c in ch["KR"] if c["pid"] == "buffett"), {})
    if [o["name"] for o in bf.get("out", [])] != ["PEAK"] or not bf["out"][0]["why"] or len(bf["in"]) != 2:
        out.append(f"  [달라진 것] 빠진 회사와 까닭이 틀립니다: {bf}")
    page = MP.changes_box({"changes": ch})
    if "PEAK" not in page or "빠진 종목" not in page or "들어오거나 빠진 종목이 없습니다" not in MP.changes_box({"changes": {"KR": [], "US": []}}):
        out.append("  [달라진 것] 화면에 나오지 않습니다")
    # 대형주 칸 — 1년 숫자는 통과했지만 여러 해로 떨어진 회사를 '순위 밖'이라고 하지 않는다
    rev = R.bigcap_review(rows["KR"], picks["KR"], {}, ctx["KR"], order={p: [c["t"] for c in cs] for p, cs in new.items()}, deep=D.gate(facts, lctx["KR"]))
    pk = next(x for x in rev if x["t"] == "PEAK")
    v = next(v for v in pk["verdicts"] if v["pid"] == "buffett")
    if v["state"] != "fail" or "1년 숫자는 통과" not in v["why"]:
        out.append(f"  [대형주] 여러 해로 떨어진 까닭을 말하지 않습니다: {v}")
    try:
        import pandas as pd
    except ImportError:
        return out
    idx = pd.to_datetime([f"{m}-01" for m in MONTHS])
    df = pd.concat({"Close": pd.DataFrame({"A": range(1, 61)}, index=idx, dtype=float), "Adj Close": pd.DataFrame({"A": range(1, 61)}, index=idx, dtype=float)}, axis=1)
    ms, got = D.monthly(["A", "B"], dl=lambda ts: df)
    if ms != MONTHS or set(got) != {"A"} or got["A"]["c"][-1] != 60.0:
        out.append(f"  [달마다 주가] 표를 읽지 못합니다: {len(ms)}달 {list(got)}")
    return out


# ── 5. 오늘의 한 종목 ──────────────────────────────────────────────────────
def check_deep_dive() -> list[str]:
    """날마다 다른 회사, 자료 밖 숫자·매매 지시·뒤집힌 태도 거르기, 모델 없이도 나오는 토론, 화면의 가상 대화 표시."""
    import deep_dive as V
    import investors as I
    out = []
    rows, facts, lctx, ctx = _market()
    r = next(x for x in rows["KR"] if x["t"] == "PEAK")
    ss = V.stances(r, facts["PEAK"], lctx["KR"], ctx["KR"])
    by = {s["pid"]: s["s"] for s in ss}
    if by.get("munger") != "con" or by.get("graham") != "con" or not all(s["facts"] and s["head"] for s in ss):
        out.append(f"  [태도] 적자였던 순환 회사에 멍거·그레이엄이 반대하지 않습니다: {by}")
    log = [{"date": "2026-12-20", "m": "KR", "t": "PEAK", "name": "PEAK"}]
    pick = lambda lg, day: V.choose(rows, facts, lctx, ctx, {"KR": {}, "US": {}}, {"KR": {}, "US": {}}, lg, day)      # noqa: E731
    if not pick([], TODAY) or pick(log, TODAY)[1]["t"] == "PEAK" or pick(log, dt.date(2027, 3, 1)) is None:
        out.append("  [고르기] 다룬 지 얼마 안 된 회사를 다시 고르거나, 쉬고 나서도 못 고릅니다")
    news = [{"title": "PEAK 3분기 최대 실적", "url": "https://a", "source": "연합", "date": "2026-12-20", "kind": "news"}]
    p = V.payload("KR", r, facts["PEAK"], ss, {"what": "칩을 만든다"}, news, ctx["KR"])
    n = re.search(r"\d+", p["거장"][0]["계산한 사실"][0]).group()
    w = [s["pid"] for s in ss]
    con = [k for k in w if by[k] == "con"]
    says = (f"가장 나빴던 해에 {n}까지 밀렸던 회사입니다. 그 뒤로 달라진 것이 업황인지 회사인지부터 갈라 봐야 합니다.", f"저 숫자 {n}을 바닥으로 읽습니다. 바닥을 한 번 겪고도 공장을 줄이지 않았다는 점이 다음 상승을 준비했다는 신호입니다.",
            f"값에는 이미 실망이 들어 있습니다. {n}이라는 결과를 모두가 알고 있으니 새로 놀랄 일이 남아 있지 않습니다.", f"모두가 안다는 말이 싸다는 말은 아닙니다. {n}이 되풀이되면 지금 값도 비싸다는 계산이 나옵니다.",
            f"주주에게 돌아온 현금은 적었습니다. 이익이 {n}만큼 늘어도 설비로 다시 나가면 남는 것이 없습니다.", f"설비는 앞날의 매출입니다. {n}이라는 숫자는 아직 거두지 않은 씨앗으로 봐야 옳습니다.")
    good = lambda who, i: {"who": who, "to": None, "text": says[i]}      # noqa: E731
    raw = {"title": "정점인가 새 기준인가", "lead": "이익이 크게 늘었습니다.", "crux": "이익이 이어지는지입니다.", "easy": "성수기 가게 매출만 보고 값을 매기는 일과 같습니다.",
           "rounds": [{"q": "이 이익이 이어지나", "lines": [good(w[0], 0), {**good(w[1], 1), "to": w[0]}, {"who": w[2], "to": w[0], "text": "이익이 987654원 늘어난 것은 되풀이되기 어려운 일이라 저는 물러서겠습니다. 더 볼 것도 없는 숫자입니다."}]},
                      {"q": "값에 무엇이 담겼나", "lines": [good(w[2], 2), {**good(w[3], 3), "to": w[2]}, {"who": con[0], "to": None, "text": f"저는 이 회사를 담겠습니다. {n}이라는 숫자가 마음에 들어 오래 들고 가려고 합니다. 더 기다릴 까닭이 없습니다."}]},
                      {"q": "지금 사세요?", "lines": [good(w[0], 4), good(w[1], 5)]}],
           "watch": [{"what": "다음 분기 영업이익", "then": "늘면 찬성, 줄면 반대가 맞습니다"}, {"what": "목표주가 20만 원", "then": "넘으면 팝니다"}]}
    got, drop = V.validate(raw, p, ss)
    said = [ln["who"] for rd in (got or {}).get("rounds", []) for ln in rd["lines"]]
    if not got or len(got["rounds"]) != 2 or len(said) != 4 or len(got["watch"]) != 1:
        out.append(f"  [거르기] 지어낸 숫자·뒤집힌 태도·매매 지시를 거르지 못합니다: {said} · {drop}")
    if got and got["rounds"][0]["lines"][1]["to"] != w[0]:
        out.append("  [거르기] 맞받아치는 상대가 사라졌습니다")
    if V.validate({"rounds": "x"}, p, ss)[0] or V.validate(None, p, ss)[0]:
        out.append("  [거르기] 깨진 답을 토론으로 받아들입니다")
    asked = []

    def ask(prompt):
        asked.append(prompt)
        return raw if len(asked) > 1 else None
    b = V.build(rows, facts, lctx, ctx, {"KR": {}, "US": {}}, {"KR": {}, "US": {}}, {"PEAK": {"what": "칩을 만든다"}}, {}, TODAY, ask_fn=lambda q: None, news_fn=lambda *a: news, only="PEAK")
    if b["dive"]["by"] != "rule" or len(b["dive"]["rounds"]) < 2 or b["dive_log"][-1]["t"] != "PEAK":
        out.append(f"  [모델 없이] 계산한 까닭으로 토론을 만들지 못합니다: {b['dive'].get('rounds')}")
    page = V.render(b["dive"], I._avatar, b["dive_log"])
    for need in ("실제 인물의 발언이 아닙니다", "오늘의 한 종목", "PEAK", "반대", "<svg", "<table", 'href="https://a"'):
        if need not in page:
            out.append(f"  [화면] '{need}' 가 없습니다")
    if V.render({}, I._avatar) or V.render(None, I._avatar):
        out.append("  [화면] 만들지 못한 날에는 빈칸이어야 합니다")
    again = V.build(rows, facts, lctx, ctx, {"KR": {}, "US": {}}, {"KR": {}, "US": {}}, {}, {"dive": {"date": TODAY.isoformat(), "by": "ai", "t": "Z"}, "dive_log": log}, TODAY, ask_fn=ask, news_fn=lambda *a: [])
    if again["dive"]["t"] != "Z" or asked:
        out.append("  [하루 한 번] 오늘 이미 만든 토론을 다시 만들어 모델 요청을 씁니다")
    prompt = V.prompt_for(p)
    if "묻는 것" not in prompt or "PEAK 3분기 최대 실적" not in prompt or "태도(찬성/보류/반대)를 바꾸지 않는다" not in prompt:
        out.append("  [지시문] 계산한 사실·기사·태도를 넘기지 않습니다")
    return out


def check_dive_agrees_with_cards() -> list[str]:
    """거장별 카드에서 이슈로 보류한 회사를 '오늘의 한 종목'에서 찬성하지 않는다(2026-12-27 엔비디아 — 버핏·피셔)."""
    import deep_dive as V
    import investor_rules as R
    out = []
    ss = [{"pid": p, "s": s, "head": "h", "facts": ["a", "b", "c", "d"], "rule": "", "chart": None} for p, s in (("buffett", "pro"), ("fisher", "pro"), ("simons", "pro"), ("lynch", "wait"), ("graham", "con"))]
    bad = [{"cat": "지배구조", "sev": "high", "text": "신용등급 강등, 경영진 감독체계에 결함.", "title": "x", "date": "2026-12-23"}]
    got = {s["pid"]: s for s in V.with_issues(ss, bad)}
    for pid in ("buffett", "fisher", "simons", "graham", "lynch"):
        v = R.issue_view(pid, bad)
        want = "wait" if v and v["act"] == "hold" and next(s for s in ss if s["pid"] == pid)["s"] == "pro" else next(s for s in ss if s["pid"] == pid)["s"]
        if got[pid]["s"] != want:
            out.append(f"  [이슈] {pid}: 카드와 같은 판단이어야 합니다 — {got[pid]['s']} (기대 {want})")
    if got["buffett"]["s"] != "wait" or "감독체계에 결함" not in got["buffett"]["head"] or "보류합니다" not in got["buffett"]["facts"][-1] or got["simons"]["s"] != "pro":
        out.append(f"  [이슈] 버핏은 보류하고 까닭을 적고, 뉴스를 보지 않는 사이먼스는 그대로여야 합니다: {got['buffett']}")
    if V.with_issues(ss, None) != ss or [s["s"] for s in V.with_issues(ss, bad)] != sorted((s["s"] for s in V.with_issues(ss, bad)), key="pro wait con".split().index):
        out.append("  [이슈] 이슈가 없으면 그대로, 있으면 찬성·보류·반대 순서로 다시 세워야 합니다")
    return out


def check_what_if() -> list[str]:
    """만약에 — 이익만 바꿔 본 산수가 맞고, 한 해에 뛴 이익을 '속도'로 늘려 보지 않으며, 은행은 은행끼리 견준다."""
    import deep_dive as V
    out = []
    ctx = {"median_per": 20.0, "peers": {"Banks - Regional": {"KR": {"n": 5, "med": 8.0, "pers": []}}, "Semiconductors": {"KR": {"n": 9, "med": 40.0, "pers": []}}}}
    base = {"mkt": "KR", "industry": "Semiconductors", "days": ["2022-12-31", "2023-12-31", "2024-12-31", "2025-12-31"], "core_per": 10.0, "avg_per": 25.0, "min_per": 100.0, "min_day": "2023-12-31", "peak": 2.5, "ni_cagr": 30.0, "span": 3.9}
    w = V.what_if(base, ctx)
    if not w or [(x["k"], x["v"]) for x in w["rows"]] != [("이익 그대로", 100), ("4년 평균", -20), ("나빴던 해", -80)] or w["of"] != "시장" or "지금의 50%쯤으로 내려앉는다" not in w["mean"]:
        out.append(f"  [정점] 이익 그대로 ×2, 평균이면 −20%, 나빴던 해면 −80% 이고 성장 가정은 빼야 합니다: {w}")
    steady = V.what_if({**base, "peak": 1.2, "ni_cagr": 20.0, "core_per": 30.0, "avg_per": 36.0, "min_per": 45.0}, ctx)
    if [x["v"] for x in steady["rows"]] != [-33, -11, -44, -56] or "50%쯤 더 늘어난다" not in steady["mean"] or "해마다 17%씩" not in steady["need"]:
        out.append(f"  [꾸준함] 꾸준히 큰 회사는 절반 속도로 세 해 더 큰 경우도 보여야 합니다: {steady}")
    bank = V.what_if({**base, "industry": "Banks - Regional", "core_per": 8.0, "avg_per": 10.0, "min_per": 13.0, "peak": 1.2}, ctx)
    if bank["m"] != 8.0 or bank["of"] != "같은 업종" or "그대로 이어진다고" not in bank["mean"]:
        out.append(f"  [은행] 업종 전체가 낮게 거래되면 그 업종의 보통 값으로 재야 합니다: {bank}")
    far = V.what_if({**base, "core_per": 60.0}, ctx)
    if "지금의 3.0배로 늘어난다" not in far["mean"]:
        out.append(f"  [비싼 회사] {far['mean']}")
    for bad in ({"core_per": None}, {"core_per": 400.0}, {"core_per": -3.0}, {"avg_per": None, "min_per": None}):
        if V.what_if({**base, **bad}, ctx):
            out.append(f"  [모름] 이익이 없거나 견줄 해가 없으면 만들지 않아야 합니다: {bad}")
    return out


def check_dive_review() -> list[str]:
    """쓴 토론을 자료와 한 번 더 맞대어 본다 — 걸린 줄은 빼고, 많이 걸리면 까닭을 적어 다시 쓰게 한다. 말투는 모두 존댓말."""
    import contextlib
    import io
    import deep_dive as V
    out = []
    rows, facts, lctx, ctx = _market()
    line = lambda who, k, to=None: {"who": who, "to": to, "text": f"{k} 이익이 되풀이되는지를 먼저 가려야 한다. 그 답에 따라 지금 값의 뜻이 달라진다."}      # noqa: E731
    talk = {"title": "쟁점", "rounds": [{"q": "물음 하나", "lines": [line("munger", "가나다"), line("lynch", "라마바", "munger"), line("graham", "사아자", "lynch")]}, {"q": "물음 둘", "lines": [line("marks", "차카타"), line("fisher", "파하거", "marks")]}]}
    one, drop = V.drop_lines(talk, {"bad": [{"n": 1, "why": "숫자를 거꾸로 읽음"}]})
    if not one or [ln["who"] for ln in one["rounds"][0]["lines"]] != ["lynch", "graham"] or one["rounds"][0]["lines"][0]["to"] is not None or one["rounds"][0]["lines"][1]["to"] != "lynch" or "거꾸로" not in drop[0]:
        out.append(f"  [빼기] 걸린 줄만 빼고, 없어진 상대에게 하던 말은 상대 표시를 지워야 합니다: {one}")
    if V.drop_lines(talk, {"bad": [{"n": 4, "why": "x"}, {"n": 1, "why": "y"}]})[0] is not None:
        out.append("  [빼기] 쟁점이 하나만 남으면 다시 써야 합니다")
    for junk in (None, [], {"bad": "x"}, {"bad": [1, {"n": "a"}]}, {"bad": [{"n": 99}]}):
        if (V.drop_lines(talk, junk)[0] or {}).get("rounds") != talk["rounds"]:
            out.append(f"  [빼기] 엉뚱한 검토 답에 멀쩡한 줄이 빠졌습니다: {junk}")
    if "[4] 막스" not in V.check_prompt(talk, {"자료": 1}) or "→ 멍거에게" not in V.check_prompt(talk, {}):
        out.append("  [검토] 줄마다 번호와 상대를 보여 줘야 합니다")
    r = next(x for x in rows["KR"] if x["t"] == "PEAK")
    ids = [s["pid"] for s in V.stances(r, facts["PEAK"], lctx["KR"], ctx["KR"])]
    words = ("공장과 설비를 줄이지 않은 까닭", "손님이 다시 주문할 날짜", "창고에 남은 물건의 나이", "빚을 갚고 남는 현금의 자리", "경쟁자가 값을 내린 지역", "주주에게 돌아온 몫의 크기")
    say = lambda i, to=None: {"who": ids[i % len(ids)], "to": to, "text": f"{words[i]}부터 물어야 한다. {words[i][::-1]} 다음에야 값을 말할 수 있다."}      # noqa: E731
    raw = {"title": "정점인가", "lead": "이익이 크게 늘었다. 주가는 흔들렸다.", "crux": "이익이 이어지는지다.", "easy": "성수기 매출과 같다.", "watch": [],
           "rounds": [{"q": "이어지나", "lines": [say(0), say(1, ids[0])]}, {"q": "담겼나", "lines": [say(2), say(3, ids[2])]}, {"q": "다치나", "lines": [say(4), say(5, ids[4])]}]}
    asked: list = []

    def ask(answers):
        left = list(answers)

        def fn(p):
            asked.append(p)
            return left.pop(0)
        return fn

    def build(answers):
        asked.clear()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return V.build(rows, facts, lctx, ctx, {"KR": {}, "US": {}}, {"KR": {}, "US": {}}, {"PEAK": {"what": "칩을 만든다"}}, {}, TODAY, ask_fn=ask(answers), news_fn=lambda *a: [], only="PEAK")["dive"]
    d = build([raw, {"bad": [{"n": 1, "why": "물음에 답하지 않음"}, {"n": 3, "why": "거꾸로"}]}, raw, {"bad": []}])
    if d["by"] != "ai" or len(asked) != 4 or "물음에 답하지 않음" not in asked[2] or len(d["rounds"]) != 3:
        out.append(f"  [다시 쓰기] 많이 걸리면 까닭을 적어 한 번 더 써야 합니다: {d['by']} · {len(asked)}번")
    d = build([raw, None])
    if d["by"] != "ai" or len(asked) != 2 or d["lead"] != "이익이 크게 늘었습니다. 주가는 흔들렸습니다." or not all("물어야 합니다" in ln["text"] for rd in d["rounds"] for ln in rd["lines"]) or d["title"] != "정점인가":
        out.append(f"  [말투] 도입 글과 대사를 존댓말로 맞춰야 합니다: {d['lead']} / {d['rounds'][0]['lines'][0]['text']}")
    if "만약에(예측이 아니라 산수)" not in asked[0] or not (d.get("if") or {}).get("rows"):
        out.append("  [만약에] 산수를 글쓰기 자료와 화면에 함께 넘겨야 합니다")
    import investors as I
    page = V.render(d, I._avatar)
    for need in ("예측이 아니라 산수입니다", "만약에", "지금 주가는", 'class="dv-col bad" open'):
        if need not in page:
            out.append(f"  [화면] '{need}' 가 없습니다")
    return out


def check_issue_judge_asks_twice() -> list[str]:
    """이슈 판정 답이 깨져 오면 한 번만 더 묻는다. 뒤따른 빈 바퀴가 앞선 판정 방식을 덮지 않는다(2026-12-27)."""
    import contextlib
    import io
    import sys
    import types
    import investor_rules as R
    import investors as I
    import stock_issues as S
    out, asked = [], []
    cands = {"NVDA": [{"title": "Nvidia receives DOJ subpoena", "url": "https://x", "source": "R", "date": "2026-12-20", "kind": "news"}]}
    real = {k: sys.modules.get(k) for k in ("generate_report", "google", "google.genai")}
    try:
        for texts, want in ((['{"a": [1,}', "{}"], "ai"), (['{"a"', "{broken"], "rule")):
            left = list(texts)
            asked.clear()
            fake = types.SimpleNamespace(_get_client=lambda: None, _resolve_model=lambda c: "m", _strip_fences=lambda t: t, _generate=lambda *a, **k: asked.append(1) or types.SimpleNamespace(text=left.pop(0)))
            sys.modules.update({"generate_report": fake, "google": types.SimpleNamespace(genai=types.SimpleNamespace(types=None)), "google.genai": types.SimpleNamespace(types=None)})
            with contextlib.redirect_stderr(io.StringIO()):
                mode = S.judge(cands, {"NVDA": ("Nvidia", "US")})[1]
            if mode != want or len(asked) != 2:
                out.append(f"  [깨진 답] {texts}: {mode} · {len(asked)}번 (기대 {want} · 2번)")
    finally:
        for k, v in real.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    saved = (S.scan, R.pending)
    try:
        for modes, want in ((("rule", "none"), "rule"), (("none", "ai"), "ai"), (("ai", "error"), "ai"), (("none",), "none"), (("error", "none"), "error")):
            left, turn = list(modes), list(range(len(modes)))
            R.pending = lambda *_a: {"A": ("가", "KR")} if turn and turn.pop(0) is not None else {}
            S.scan = lambda need, today: ({t: [] for t in need}, {"mode": left.pop(0)})
            got = I.scan_issues({}, TODAY)[1]["mode"]
            if got != want:
                out.append(f"  [방식] {modes} → {got} (기대 {want})")
    finally:
        S.scan, R.pending = saved
    return out


def check_lens_charts() -> list[str]:
    """그림 — 적자 막대·빈 해·아주 큰 값에서도 그려지고, 읽어 주는 글(aria-label)에 값이 들어 있다."""
    import lens_charts as G
    out = []
    cases = [({"t": "bars", "x": ["2023", "2024", "최근 1년"], "v": [-5e11, None, 3e12], "f": "amt", "line": 1e12, "line_t": "평균 3년", "mkt": "KR", "title": "순이익"}, ("−5,000억", "3.0조", "자료 없음", "(원)")),
             ({"t": "bars", "x": ["a", "b"], "v": [10.0, 20.0], "f": "pct", "low": True, "sub": ["1%", "-2%"], "sub_t": "이익률", "title": "이익률"}, ("10%", "−2%")),
             ({"t": "div", "rows": [["주가", 540, 1], ["이익", -18, 0]], "title": "달라진 것"}, ("+540%", "−18%")),
             ({"t": "gauge", "rows": [["주가", 0, "$9", "$99"], ["이익률", 100, "1%", "9%"]], "title": "자리"}, ("최저 $9", "100%")),
             ({"t": "hbars", "f": "amt", "mkt": "US", "rows": [["시가총액", 3e12, 1], ["정리 가치", -4e9, 0]], "title": "값"}, ("3.0조", "−40억")),
             ({"t": "line", "p": [None] * 10 + [float(i) for i in range(1, 51)], "e": [[11, 5.0], [35, 20.0], [59, 40.0]], "m0": "2022-01", "m1": "2026-12", "title": "선"}, ("이익×15", "위"))]
    for c, need in cases:
        s = G.svg(c)
        miss = [w for w in need if w not in s]
        if not s or miss or 'role="img"' not in s or "nan" in s:
            out.append(f"  [{c['t']}] 그림에 빠진 것: {miss or '그림 자체'}")
    if G.svg(None) or G.svg({"t": "모름"}) or G.svg({"t": "bars"}):
        out.append("  [그림] 재료가 없거나 모자라면 빈 글이어야 합니다")
    if "<b>" in G.svg({"t": "hbars", "f": "x", "rows": [["<b>", 3.0, 1]], "title": "t"}):
        out.append("  [그림] 글자를 그대로 끼워 넣으면 안 됩니다")
    return out
