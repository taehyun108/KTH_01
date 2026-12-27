"""투자 거장의 계기판 검사 — 거시 지표를 바르게 받아 바르게 셈하는지, 사람마다 다른 사실이 나오는지.

2026-12-27 사용자: '거장 내용을 조금 더 심도 있게 분석해 달라. 같은 내용을 복붙하는 느낌이다'. 뉴스 토론이 원칙 문장 대신
실제 숫자에서 시작하게 하면서 만들었다. 숫자가 틀리면 글 전체가 틀리므로, 셈과 말(올랐다/내렸다, 위/아래)을 함께 본다.
"""
from __future__ import annotations

import datetime as dt
import math

TODAY = dt.date(2026, 12, 27)


def _daily(fn, n: int = 2600) -> list[tuple[str, float]]:
    """평일마다 값 하나 — fn(차례) → 값. 마지막 날은 2026-12-24."""
    days, d = [], dt.date(2026, 12, 24)
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d.isoformat())
        d -= dt.timedelta(days=1)
    days.reverse()
    return [(d, fn(i)) for i, d in enumerate(days)]


def _monthly(fn, n: int = 118) -> list[tuple[str, float]]:
    out, y, m = [], 2026, 10
    for i in range(n):
        out.append((f"{y}-{m:02d}-28", fn(n - 1 - i)))
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return out[::-1]


def _data() -> dict:
    """모양이 있는 가짜 자료 — 오르내리는 물결에 자리마다 다른 폭과 때를 준다."""
    import econ_data as D
    g = {}
    for k, (key, (_, name, unit, nd)) in enumerate(D.YAHOO.items()):
        base = {"us10y": 4.0, "us3m": 3.5, "us30y": 4.5, "usdkrw": 1300, "vix": 18}.get(key, 100 + 37 * k)
        g[key] = D.S(_daily(lambda i, b=base, k=k: b * (1 + .18 * math.sin(i / (90 + 11 * k)) + .00005 * i)), name, unit, nd, "야후 파이낸스")
    for k, (t, name) in enumerate(D.COUNTRIES.items()):
        g[t] = D.S(_daily(lambda i, k=k: 40 * (1 + .3 * math.sin(i / (200 + 9 * k)) + .0001 * i)), name, "", 0, "야후 파이낸스")
    for k, (key, (_, name, unit, nd)) in enumerate(D.FRED.items()):
        g[key] = D.S(_daily(lambda i, k=k: 3 + 1.4 * math.sin(i / (150 + 20 * k))), name, unit, nd, "미국 연준(FRED)")
    big = {"kexp": 6e7, "km2": 4e6, "kmargin": 2e13, "kwait": 8e13, "kmort": 4, "kover": .4, "kcorp": .7}
    for k, (key, (_, _, name, unit, nd)) in enumerate(D.ECOS_M.items()):
        g[key] = D.S(_monthly(lambda i, k=k, b=big.get(key, 100): b * (1 + .12 * math.sin(i / (6 + k)) + .002 * i)), name, unit, nd, "한국은행")
    g["liquid"] = D.S([p for i, p in enumerate(_daily(lambda i: 5.5e12 + 2e11 * math.sin(i / 160))) if i % 5 == 0][-161:], "시중에 도는 연준 돈", "달러", 0, "뉴욕 연은 · 미국 재무부")
    key = lambda v, at="202610": {"v": v, "unit": "%", "at": at}                      # noqa: E731
    return {"g": g, "kr": {"예금은행 수신금리": key(3.62), "회사채수익률(3년,AA-)": key(4.14, "20261224"), "국고채수익률(3년)": key(3.46, "20261224"), "증권투자(부채)": key(-17396.9), "가계대출연체율": key(.45)},
            "us": {"at": "2026-11-30", "months": 2, "take": [740e9, 726e9], "interest": [178.7e9, 210.2e9], "duty": [62.1e9, 39.1e9]},
            "worth": {"US": [(str(2010 + i), 110 + 8 * i) for i in range(16)], "KR": [(str(2010 + i), 80 + 4 * i) for i in range(16)]}, "stat": {}}


def _inside() -> dict:
    d = {"n": 148, "ey": 4.5, "per": 18.1, "book": [46, 148], "safe": [42, 125], "fallen": [134, 148], "near": [2, 148], "half": [27, 125], "cash": [59, 125], "nopay": [14, 125],
         "nopay_before": [[1, 22, 125], [2, 24, 124], [3, 25, 124]], "more": [36, 146], "less": [19, 146], "price": [73, 112], "shop": {"n": 14, "med": 9.0, "down": 3}, "stock": [30, 89],
         "chip_rd": [5.1, 6.9, 8], "chip_per": [28.5, 8], "chip_stock": [1, 8], "steady": [58, 123], "flow": [["IT 서비스", 37.5], ["전자 부품", -36.8]], "low": [17, 148], "low_ind": [["화학", 2, 5]]}
    us = {**d, "n": 503, "ey": 4.1, "per": 23.5, "book": [13, 472], "safe": [98, 429], "fallen": [185, 503], "near": [84, 503], "cash": [67, 431], "nopay": [12, 405], "more": [91, 502], "less": [233, 502], "price": [263, 411],
          "shop": {"n": 63, "med": 5.3, "down": 12}, "stock": [64, 328], "chip_stock": [5, 19], "steady": [233, 430], "rd_pay": [70.5, 73, 33.3, 82], "flow": [["외식", 24.4], ["반도체 장비·소재", -41.7]], "low": [30, 500], "low_ind": [["식품", 3, 5], ["주택 건설", 2, 4]]}
    return {"at": "2026-12-27", "KR": d, "US": us, "big5": [55.6, 41.4, 52.8, 73.2]}


ODDS = {"US": {"n": 491, "win": 175, "years": 5.0, "again": 38, "again_n": 900}}


def check_series_math() -> list[str]:
    """며칠 전 값·변화율·몇 % 자리 — 쉬는 날과 달마다 나오는 값에서도 맞아야 한다."""
    import econ_data as D
    out = []
    s = D.S([("2026-12-21", 10), ("2026-12-24", 12), ("2026-12-22", None), ("2026-12-23", 8), ("2025-12-24", 6)])
    if s.d != ["2025-12-24", "2026-12-21", "2026-12-23", "2026-12-24"] or s.now != 12 or s.ago(2) != 10 or s.ago(365) != 6 or s.pct(365) != 100 or s.ago(4000) is not None:
        out.append(f"  [며칠 전] 빈 값을 빼고 날짜 순으로, 그날이 없으면 바로 앞 값을 써야 합니다: {s.d} {s.ago(2)} {s.ago(365)} {s.ago(4000)}")
    m = D.S(_monthly(lambda i: 100 + i))
    if m.ago(365) != m.now - 12 or round(m.back(365, 365), 4) != round((205 / 193 - 1) * 100, 4) or m.years() != 10:
        out.append(f"  [달마다] 1년 전은 열두 달 앞이어야 합니다: {m.now} {m.ago(365)} {m.back(365, 365)} {m.years()}")
    up = D.S(_daily(lambda i: i))
    if up.rank() != 100 or D.S(_daily(lambda i: -i)).rank() != 0 or not 49 < D.S(_daily(lambda i: 1 if i == 2599 else 2 * (i % 2))).rank() < 51:
        out.append("  [자리] 가장 높으면 100, 가장 낮으면 0 이어야 합니다")
    if up.top()[1] != "2026-12-24" or up.low()[0] < 0 or len(up.months(36)) != 36 or up.months(2)[-1] != ("2026-12", 2599):
        out.append(f"  [꼭대기·달] {up.top()} {up.months(2)}")
    c = D.combine(D.S([("2026-01-01", 5), ("2026-01-08", 7), ("2026-01-15", 9)]), D.S([("2026-01-05", 1), ("2026-01-14", 2)]), lambda a, b: a - b)
    if list(zip(c.d, c.v)) != [("2026-01-08", 6.0), ("2026-01-15", 7.0)]:
        out.append(f"  [맞추기] 두 줄은 그날이나 바로 앞 값으로 맞추고, 짝이 없는 날은 빼야 합니다: {list(zip(c.d, c.v))}")
    if D.S([]) or not up:
        out.append("  [빈 줄] 값이 없으면 거짓으로 봐야 합니다")
    return out


def check_econ_sources() -> list[str]:
    """한국은행은 열 달씩 나눠 묻고 쌓아 둔다. 재무부는 걷은 돈의 합을 맞게, 연준 돈은 세 줄을 맞게 뺀다. 한 곳이 막혀도 이어진다."""
    import contextlib
    import io
    import tempfile
    from pathlib import Path
    import econ_data as D
    out, asked = [], []

    def ecos(path: str) -> dict:
        asked.append(path)
        a, b = path.split("/M/")[1].split("/")[:2]
        months = [f"{y}{m:02d}" for y in range(2016, 2027) for m in range(1, 13)]
        return {"StatisticSearch": {"row": [{"TIME": m, "DATA_VALUE": "1,234.5"} for m in months if a <= m <= b and "201906" <= m <= "202611"][:10]}}
    cache: dict = {}
    got = D.ecos_months(TODAY, cache, ecos)
    n = len(D.ECOS_M)
    if len(asked) != n * 12 or set(got) != set(D.ECOS_M) or got["kmort"].now != 1234.5 or got["kmort"].d[0] != "2019-06-28" or got["kmort"].d[-1] != "2026-11-28":
        out.append(f"  [한국은행] 처음에는 10년치를 열 달씩 나눠 받아야 합니다: 물음 {len(asked)}번 · {got['kmort'].d[0]}~{got['kmort'].d[-1]}")
    if any(len(c) > 10 for c in D._months(TODAY)) or sum(len(c) for c in D._months(TODAY)) != 120:
        out.append("  [한국은행] 데모 키는 한 번에 10행까지입니다")
    asked.clear()
    D.ecos_months(TODAY, cache, ecos)
    if len(asked) != n or any("/202603/202612/" not in p for p in asked):
        out.append(f"  [쌓아 두기] 받아 둔 달과 통계가 없던 달은 다시 묻지 않고, 최근 열 달만 새로 받아야 합니다: {len(asked)}번")

    def broken(_p):
        raise OSError("막힘")
    with contextlib.redirect_stderr(io.StringIO()):
        kept = D.ecos_months(TODAY, cache, broken)
    if set(kept) != set(D.ECOS_M):
        out.append("  [쌓아 두기] 막힌 날에는 쌓아 둔 값으로 이어 가야 합니다")
    saved = D.CACHE
    try:
        with tempfile.TemporaryDirectory() as tmp:
            D.CACHE = Path(tmp) / "c" / "ecos.json"
            if D.load_cache() != {}:
                out.append("  [파일] 없으면 빈 것으로 시작해야 합니다")
            D.save_cache(cache)
            if D.load_cache() != cache or len(D.CACHE.read_text(encoding="utf-8").splitlines()) != n + 2:
                out.append("  [파일] 지표마다 한 줄로 저장하고 그대로 읽혀야 합니다")
    finally:
        D.CACHE = saved
    row = lambda name, a, b, code="RSG", kind="D", day="2026-11-30": {"record_date": day, "classification_desc": name, "current_fytd_rcpt_outly_amt": a, "prior_fytd_rcpt_outly_amt": b, "record_type_cd": code, "data_type_cd": kind}      # noqa: E731
    page = {"data": [row("Individual Income Taxes", "300000000000", "310000000000"), row("Customs Duties", "39000000000", "62000000000"), row("Social Insurance and Retirement Receipts:", "null", "null", "RSG", "S"),
                     row("Net Interest", "210000000000", "178000000000", "F"), row("Total", "1312000000000", "1197000000000", "SL", "T"), row("Total", "339000000000", "372000000000", "SL", "T"), row("Customs Duties", "1", "1", day="2026-10-31")]}
    t = D.treasury(lambda *_a: page)
    if t != {"at": "2026-11-30", "months": 2, "take": [372e9, 339e9], "interest": [178e9, 210e9], "duty": [62e9, 39e9]}:
        out.append(f"  [재무부] 가장 새 달의 걷은 돈(세입 줄의 합)·이자·관세만 써야 합니다: {t}")
    if D.treasury(lambda *_a: {"data": []}) or D.treasury(lambda *_a: {"data": [row("Customs Duties", "1", "1")]}):
        out.append("  [재무부] 이자나 세입이 비면 쓰지 않아야 합니다")
    days = [d for d, _ in _daily(lambda i: i, 760)]

    def fed(url, params=None):
        if "soma" in url:
            return {"soma": {"summary": [{"asOfDate": d, "total": "6000"} for d in days[::5]] + [{"asOfDate": "2003-07-09", "total": "1"}]}}
        if "operating_cash" in url:
            return {"data": [{"record_date": d, "open_today_bal": "0.0009"} for d in days] + [{"record_date": "2026-12-25", "open_today_bal": "null"}]}
        return {"repo": {"operations": [{"operationDate": d, "totalAmtAccepted": 40} for d in days for _ in range(2)]}}
    s = D.liquidity(TODAY, fed)
    if not s or s.now != 6000 - 900 - 80 or s.d[0] < "2023-11-01":
        out.append(f"  [연준 돈] 산 채권 − 정부 통장(백만 달러 단위) − 맡긴 돈(하루에 여러 번이면 더함)이어야 합니다: {s and s.now}")
    if D.liquidity(TODAY, lambda *_a, **_k: {}) is not None:
        out.append("  [연준 돈] 세 줄 가운데 하나라도 비면 만들지 않아야 합니다")
    w = D.worth(TODAY, lambda *_a: [{}, [{"countryiso3code": c, "date": str(y), "value": v} for y in range(2018, 2026) for c, v in (("USA", 200.0 + y), ("KOR", None if y < 2022 else 90.0))]])
    if list(w) != ["US"] or w["US"][0] != ("2018", 2218.0):
        out.append(f"  [세계은행] 해 순서로, 다섯 해가 안 되는 나라는 빼야 합니다: {w}")
    real = {k: getattr(D, k) for k in ("yahoo", "fred", "ecos", "ecos_months", "treasury", "liquidity", "worth", "save_cache", "load_cache")}
    err = io.StringIO()
    try:
        for k in real:
            setattr(D, k, (lambda *_a, **_k: {}) if k in ("fred", "load_cache") else (lambda *_a, **_k: None) if k in ("save_cache", "liquidity") else broken)
        with contextlib.redirect_stderr(err):
            got = D.collect(TODAY)
    except Exception as exc:  # noqa: BLE001
        out.append(f"  [모으기] 여러 곳이 막히자 멈췄습니다 — {type(exc).__name__}: {exc}")
    else:
        if got["g"] or got["us"] or got["worth"] or err.getvalue().count("실패") != 5:
            out.append(f"  [모으기] 막힌 곳만 비우고 까닭을 남겨야 합니다: {got['stat']} · {err.getvalue().count('실패')}곳")
    finally:
        for k, v in real.items():
            setattr(D, k, v)
    return out


def check_every_gauge() -> list[str]:
    """모든 계기판이 만들어지고, 짧고, 한국어이고, 풀이의 숫자가 계기판에 있는 숫자여야 한다. 자료가 비면 조용히 빠진다."""
    import contextlib
    import io
    import re
    import econ_facts as F
    import investor_rules as R
    import news_debate as N
    out = []
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        board = F.build(_data(), _inside(), ODDS, {"base": 3.25, "y10": 3.64})
    if err.getvalue():
        out.append(f"  [만들기] 오류: {err.getvalue()[:300]}")
    have = {p["id"]: sum(f["who"] == p["id"] for f in board) for p in R.INVESTORS}
    if min(have.values()) < 3 or len(board) < 60:
        out.append(f"  [만들기] 사람마다 셋 이상 있어야 며칠을 다르게 말합니다: {have}")
    short = {t: len({f["who"] for f in board if t in f["topics"]}) for t in N.TOPICS}
    if set(F.SIGNAL_ALL) != set(N.TOPICS) or min(short.values()) < 6:
        out.append(f"  [주제] 주제마다 여섯 사람은 있어야 골라 세울 수 있습니다: {short}")
    if len({f["id"] for f in board}) != len(board):
        out.append("  [이름] 같은 이름의 계기판이 있습니다")
    for f in board:
        text = " ".join((f["name"], f["value"], f["note"], f["read"], f["say"], f["again"]))
        bad = [k for k, lim in (("name", 34), ("value", 46), ("note", 190), ("read", 84), ("say", 110), ("again", 46)) if len(f[k]) > lim]
        if bad or not f["name"] or not f["value"] or not f["at"] or not f["src"] or not f["again"] or f["stance"] not in N.STANCES:
            out.append(f"  [모양] {f['id']}: 너무 길거나 빈 칸 {bad} at={f['at']!r} again={f['again']!r}")
        if (eng := [w for w in re.findall(r"[A-Za-z]{2,}", text) if w not in ("VIX", "PER", "WTI", "AA", "IT", "AI", "S&P")]):
            out.append(f"  [말] {f['id']}: 풀지 않은 영어 {eng}")
        if re.search(r"None|nan|inf|\{|\}|  |\.\.|을\(를\)|이\(가\)|때이라", text) or not f["say"].endswith("겁니다.") or not f["read"].endswith("다."):
            out.append(f"  [말] {f['id']}: {text[:120]}")
        if (odd := {n for n in N._nums(f["say"]) - N._nums(f"{f['name']} {f['value']} {f['note']}") - {"1", "2", "3", "10"} if not N._rounded(n, N._nums(f"{f['value']} {f['note']}"))}) and f["id"] not in ("graham.book", "graham.safe", "buffett.price", "marks.fallen", "graham.yieldKR", "graham.yieldUS", "graham.bank", "marks.hy", "lynch.shopKR", "lynch.shopUS"):
            out.append(f"  [숫자] {f['id']}: 풀이에만 있는 숫자 {odd}")
        if N.SIGNS.search(f["say"]):
            out.append(f"  [간판 문구] {f['id']}: {f['say']}")
    # 같은 사람의 계기판이 돌아가며 나온다 — 읽는 법이 같으면 며칠마다 같은 문장을 다시 읽게 된다(2026-12-27: 소로스 넷·사이먼스 여덟·보글 여덟이 같았다)
    for i, a in enumerate(board):
        for b in board[i + 1:]:
            if N.alike(a["read"], b["read"]) > (.72 if a["who"] == b["who"] == "simons" else .6):
                out.append(f"  [되풀이] {a['id']} 와 {b['id']} 의 읽는 법이 같습니다: {a['read']} / {b['read']}")
            if N.alike(a["say"], b["say"]) > (.8 if a["who"] in ("simons", "bogle") else .7):          # 자료만 바꾼 같은 말 — 세는 두 사람은 틀이 비슷할 수밖에 없다
                out.append(f"  [되풀이] {a['id']} 와 {b['id']} 의 풀이가 같습니다")
    with contextlib.redirect_stderr(err):
        for what, args in (("모두 빔", ({}, {}, None, None)), ("거시만", (_data(), {}, None, None)), ("회사만", ({}, _inside(), ODDS, None))):
            some = F.build(*args)
            if what == "모두 빔" and some or what != "모두 빔" and len(some) < 15:
                out.append(f"  [빈 자료] {what}: {len(some)}개")
    if err.getvalue():
        out.append(f"  [빈 자료] 오류: {err.getvalue()[:300]}")
    return out


def check_gauge_says_the_right_way() -> list[str]:
    """값이 오르면 오른다고, 낮으면 낮다고 — 방향과 문턱이 뒤집히지 않는다."""
    import econ_data as D
    import econ_facts as F
    out = []
    base = _data()

    def one(fid: str, ins=None, **g) -> dict:
        data = {**base, "g": {**base["g"], **{k: D.S(v, "", "", 2, "시험") for k, v in g.items()}}}
        return next((f for f in F.build(data, ins or _inside(), ODDS, {"y10": 3.64}) if f["id"] == fid), {})
    cases = [
        ("marks.vix", {"vix": _daily(lambda i: 40 - i * .01)}, "경계", "가장 낮은 자리"), ("marks.vix", {"vix": _daily(lambda i: 10 + i * .01)}, "기회", "가장 높은 자리"),
        ("klarman.hy", {"hy": _daily(lambda i: 3.0 if i < 2590 else 7.0)}, "기회", "오름"), ("klarman.hy", {"hy": _daily(lambda i: 7.0 if i < 2590 else 3.0)}, "지켜봄", "내림"),
        ("druckenmiller.curve", {"us10y": _daily(lambda i: 3), "us3m": _daily(lambda i: 4)}, "경계", "1년 전에는 -1.00%p"),
        ("druckenmiller.export", {"kexp": _monthly(lambda i: 100 * 1.01 ** i if i < 112 else 100 * 1.01 ** 111 * 1.2 ** (i - 111))}, "기회", "반년 전에는"),
        ("druckenmiller.lead", {"klead": _monthly(lambda i: 100 + (i if i < 112 else 111 - (i - 111)))}, "경계", "6달째 내리고"), ("druckenmiller.lead", {"klead": _monthly(lambda i: 100 + i)}, "기회", "오르고"),
        ("soros.usdkrw", {"usdkrw": _daily(lambda i: 1300 + 200 * math.sin(i / 80) if i < 2300 else 1500 - (i - 2300) * .1)}, "지켜봄", "원화가 강해지는 쪽"), ("lynch.eat", {"keat": _monthly(lambda i: 80 + i * .25)}, "기회", "가장 높은 자리"),
        ("soros.house", {"khouse": _monthly(lambda i: 130 if i < 112 else 100)}, "경계", "반년 새 30 내림"), ("dalio.trade", {"ktrade": _monthly(lambda i: 90 + i)}, "기회", "가장 높은 자리"),
    ]
    for fid, g, stance, need in cases:
        f = one(fid, **g)
        if f.get("stance") != stance or need not in f.get("note", ""):
            out.append(f"  [방향] {fid}: {f.get('stance')} · {f.get('note')} (기대 {stance} · {need})")
    rich, poor = _inside(), _inside()
    rich["KR"]["ey"], poor["KR"]["ey"] = 9.0, 3.0
    if one("graham.yieldKR", rich).get("stance") != "기회" or one("graham.yieldKR", poor).get("stance") != "경계" or one("graham.yieldKR", rich).get("again") != "국채 금리가 6.0%를 넘으면" or "1.5% 아래로" not in one("graham.yieldKR", poor)["again"]:
        out.append("  [그레이엄] 이익이 국채의 두 배면 기회, 국채보다 못하면 경계여야 합니다")
    # 고리는 지금 가는 쪽으로 돈다 — 원화가 강해지는데 '떠난다'고 하면 거꾸로다
    for fid, g, need in (("soros.usdkrw", {"usdkrw": _daily(lambda i: 1500 - i * .1)}, "외국인이 들어오고"), ("soros.usdkrw", {"usdkrw": _daily(lambda i: 1200 + i * .1)}, "외국인이 떠나고"),
                         ("soros.wti", {"wti": _daily(lambda i: 90 - i * .01)}, "더 퍼 올려 팔고"), ("soros.usdjpy", {"usdjpy": _daily(lambda i: 170 - i * .01)}, "해외 자산을 팔고")):
        if need not in one(fid, **g).get("read", ""):
            out.append(f"  [고리] {fid}: '{need}' 이어야 합니다 — {one(fid, **g).get('read')}")
    d = one("munger.duty")
    if d["value"] != "391억 달러" or "37% 줄었습니다" not in d["note"] or "두 달 동안(10월부터 11월까지)" not in d["note"] or "5%입니다" not in d["note"]:
        out.append(f"  [관세] {d['value']} {d['note']}")
    d = one("dalio.interest")
    if d["value"] != "29달러" or "24달러" not in d["note"] or d["stance"] != "경계":
        out.append(f"  [이자] {d['value']} {d['note']}")
    d = one("templeton.flow")
    if d["value"] != "174억 달러" or "판 " not in d["name"]:
        out.append(f"  [외국인] {d['name']} {d['value']}")
    for v, want in ((5.4664e12, "5조 4,700억 달러"), (3.91e10, "391억 달러"), (1e12, "1조 달러"), (1.99999e12, "2조 달러"), (-2.5e12, "−2조 5,000억 달러")):
        if F._usd(v) != want:
            out.append(f"  [큰돈] {v:g} → {F._usd(v)} (기대 {want})")
    return out


def check_similar_days() -> list[str]:
    """비슷한 때 세기 — 석 달씩 띄우고, 뒤가 아직 오지 않은 때는 세지 않고, 크게 움직인 날과 평소를 가른다."""
    import econ_data as D
    import econ_facts as F
    out = []
    jump = D.S(_daily(lambda i: 100 * (1.12 if i % 130 >= 110 else 1.0) * 1.0001 ** i))                     # 반년마다 한 번 크게 오른 때로 끝난다
    ev = F.events(jump, "pct")
    if not ev or "올랐습니다" not in ev["now"] or min(b - a for a, b in zip(ev["hits"], ev["hits"][1:])) < F.QUARTER or not 15 <= len(ev["hits"]) <= 20:
        out.append(f"  [크게 움직인 때] {ev and (ev['now'], len(ev['hits']))}")
    flat = D.S(_daily(lambda i: 100 + 5 * math.sin(i / 150)))
    ev = F.events(flat, "pct")
    if not ev or "200일 평균" not in ev["now"] or ("위" in ev["now"]) != (flat.now > sum(flat.v[-200:]) / 200):
        out.append(f"  [평소] 크게 움직이지 않은 날은 200일 평균의 위아래로 견줘야 합니다: {ev and ev['now']}")
    line = D.S(_daily(lambda i: 100 + i))
    got = F.after(line, [0, 2560, 2590], line, 91)
    if len(got) != 1 or not 60 < got[0] < 70:
        out.append(f"  [그 뒤] 석 달이 아직 지나지 않은 때는 빼야 합니다: {got}")
    if F.events(D.S(_daily(lambda i: i + 1, 500)), "pct"):
        out.append("  [짧은 자료] 다섯 해가 안 되면 세지 않아야 합니다")
    # 떠도는 말 세어 보기 — 코스피가 크게 오른 뒤에 늘 더 올랐다면 '많이 오른 뒤에는 쉬어 간다'는 거꾸로, 늘 내렸다면 맞는 말이다
    if set(F.TALE) != set(F.EVENTS) or set(F.WHOLE) != set(F.EVENTS) or set(F.STAY) != set(F.EVENTS):
        out.append("  [떠도는 말] 세는 값마다 말이 하나씩 있어야 합니다")

    def saw(after_up: float) -> dict:
        """한 해에 한 번 한 달에 12% 뛰고, 그 뒤 넉 달 동안 after_up 만큼 더 가고, 남은 때에 제자리로 돌아온다."""
        v, x = [], 100.0
        for i in range(2600):
            k = i % 260
            x *= 1.0055 if k >= 239 else 1 + after_up / 85 if k < 85 else 1 - (after_up + .12) / 154
            v.append(x)
        days = [d for d, _ in _daily(lambda i: i)]
        g = {"kospi": D.S(list(zip(days, v)), "", "", 0, "시험"), "spy": D.S(_daily(lambda i: 100 + i * .02), "", "", 0, "시험")}
        return next((f for f in F._count({"g": g}) if f["id"] == "simons.kospi"), {})
    more, less = saw(.15), saw(-.15)
    if "많이 오른 뒤에는 쉬어 간다는 말을 세어서" not in more.get("read", "") or "거꾸로, 크게 오른 다음 더 자주 올랐습니다" not in more["read"] or more["stance"] != "기회" or "정말 크게 오른 다음 더 자주 내렸습니다" not in less.get("read", "") or less["stance"] != "경계":
        out.append(f"  [떠도는 말] 더 오르면 거꾸로, 내리면 맞는 편이어야 합니다: {more.get('value')} {more.get('read')} / {less.get('value')} {less.get('read')}")
    return out


def check_inside_counts() -> list[str]:
    """회사를 하나하나 센 숫자 — 문턱과 몫이 맞고, 회사가 너무 적은 시장은 뺀다."""
    import econ_facts as F
    out = []

    def firm(i: int, **kw) -> dict:
        return {"n": 4, "fin": False, "own": 1.0, "mcap": 1000.0, "core_ni": 50.0, "core_per": 20.0, "pbr": 2.0, "cr": 1.0, "off_hi": -10.0, "dd5": -10.0, "avg_fcf": 5.0, "net_cash": -1.0, "t_op": 10.0, "interest": 5.0,
                "cover": [2.0, 2.0, 2.0, 2.0], "share_chg": 0.0, "qop_y": 5.0, "qrev_y": 5.0, "qinv_y": 0.0, "industry": "Steel", "rev": [1.0, 2.0, 3.0, 4.0], "pos5": 50.0, "m3": 1.0, "m36": 10.0, "rd": [1.0, 1.0, 1.0, 1.0], "capex": [-30.0] * 4, "ocf": [100.0] * 4,
                "name": f"회사{i}", **kw}
    special = [dict(pbr=.5), dict(t_op=1.0, cover=[2.0, .5, .5, 2.0]), dict(share_chg=9.0), dict(share_chg=-9.0), dict(off_hi=-40.0, dd5=-60.0), dict(dd5=-60.0, avg_fcf=-1.0), dict(net_cash=5.0), dict(qop_y=9.0), dict(qinv_y=40.0), dict(cr=3.0),
               dict(fin=True, t_op=0.0, cr=None), dict(rev=[4.0, 3.0, 4.0, 5.0])] + [dict(industry="Packaged Foods", pos5=5.0, m3=-20.0, qrev_y=-1.0 if k < 3 else 4.0) for k in range(9)]
    facts = {f"T{i}": firm(i, **(special[i] if i < len(special) else {})) for i in range(60)}
    facts.update({t: firm(99, capex=[-30.0, -30.0, -30.0, -90.0]) for t in F.BIG5})
    rows = {"KR": [{"t": t, "name": f["name"], "industry": f["industry"], "mkt": "KR"} for t, f in facts.items() if t.startswith("T")], "US": [{"t": "T0", "name": "회사0"}]}
    got = F.inside(rows, facts, {"Packaged Foods": "식품", "Steel": "철강"}, TODAY)
    kr = got.get("KR") or {}
    want = {"n": 60, "ey": 5.0, "per": 20.0, "book": [1, 60], "safe": [1, 59], "fallen": [1, 60], "near": [0, 60], "half": [1, 59], "cash": [1, 59], "nopay": [1, 59], "nopay_before": [[1, 0, 59], [2, 1, 59], [3, 1, 59]], "more": [1, 60], "less": [1, 60],
            "price": [1 + 9, 59], "stock": [1, 59], "steady": [58, 59], "low": [9, 60], "low_ind": [["식품", 9, 9]]}
    for k, v in want.items():
        if kr.get(k) != v:
            out.append(f"  [세기] {k}: {kr.get(k)} (기대 {v})")
    if kr.get("shop") != {"n": 9, "med": 4.0, "down": 3} or "US" in got or got.get("big5") != [30.0, 30.0, 30.0, 90.0]:
        out.append(f"  [세기] 가게 {kr.get('shop')} · 회사가 적은 시장 {'US' in got} · 빅테크 {got.get('big5')}")
    return out
