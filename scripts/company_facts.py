"""한 회사의 여러 해 실적·주가를 한 번에 계산해 둔 '사실 묶음' — 거장별 분석(master_lens.py)이 여기서 꺼내 쓴다.

네트워크·모델을 쓰지 않는 순수 함수. 값이 없으면 None 이고, 읽는 쪽이 그 항목을 건너뛴다.
입력
  r   종목 한 줄(investors.build_row) — 지금 값·시가총액·PBR 등
  h   여러 해 실적(company_history) — 연간 4~5개, 최근 분기 5~6개
  px  달마다 종가 {"c": 분할만 반영한 종가, "a": 배당까지 반영한 종가} — ctx["months"] 와 같은 길이
"""
from __future__ import annotations

import datetime as dt
import math
import statistics
from typing import Any

FIN = "Financial Services"
TAX = 0.24                    # 영업이익 → 세후 이익 어림(한국 24% 안팎 · 미국 연방+주 24~25%)
# 경기에 따라 이익이 크게 출렁이는 업종(야후 industry 이름의 일부) — 이익이 좋을 때 싸 보이는 것을 조심할 곳
CYCLIC = ("Semiconductor", "Steel", "Chemical", "Oil & Gas", "Marine Shipping", "Auto ", "Aluminum", "Copper", "Mining", "Building",
          "Residential Construction", "Airlines", "Heavy Construction", "Paper", "Lumber", "Coal", "Electronic Components", "Computer Hardware",
          "Engineering & Construction", "Trucking", "Shipbuilding", "Aerospace & Defense")
CYCLIC_NAME = ("삼성전자",)     # 야후는 '가전'으로 두지만 이익의 큰 몫이 메모리다
LYNCH_CYC = ("Auto Manufacturers", "Airlines", "Steel", "Chemicals", "Aluminum", "Copper")     # 린치가 책에서 경기순환주의 보기로 든 업종
# 합친 장부를 그대로 읽으면 틀리는 회사 — fin: 고객 할부를 대 주는 금융 자회사의 빚과 대출이 섞인 제조사, hold: 지분이 절반 안팎인 상장 자회사들을 통째로 더한 지주회사
MIXED = {**dict.fromkeys(("F", "GM", "DE", "CAT", "PCAR", "005380.KS"), "fin"),
         **dict.fromkeys(("034730.KS", "001040.KS", "000880.KS", "000150.KS", "267250.KS", "004990.KS", "006260.KS", "086520.KQ", "078930.KS"), "hold")}


def ok(*v: Any) -> bool:
    return all(x is not None and not (isinstance(x, float) and math.isnan(x)) for x in v)


def div(a: float | None, b: float | None) -> float | None:
    return a / b if ok(a, b) and b else None


def known(xs: list | None) -> list[float]:
    return [x for x in (xs or []) if ok(x)]


def mean(xs: list | None) -> float | None:
    v = known(xs)
    return statistics.fmean(v) if v else None


def growth(a: float | None, b: float | None) -> float | None:
    """a → b 가 몇 % 늘었나. 앞이 적자거나 0 이면 비율이 뜻이 없어 None."""
    return (b / a - 1) * 100 if ok(a, b) and a > 0 else None


def cagr(a: float | None, b: float | None, years: float) -> float | None:
    return ((b / a) ** (1 / years) - 1) * 100 if ok(a, b) and a > 0 and b > 0 and years >= 1 else None


def _date(s: str) -> dt.date:
    return dt.date.fromisoformat(s)


def year_name(day: str) -> str:
    """결산일 → 글에 쓰는 이름. 12월 결산은 '2025년', 아니면 '2026년 8월 결산'."""
    y, m = int(day[:4]), int(day[5:7])
    return f"{y}년" if m == 12 else f"{y}년 {m}월 결산"


def year_tick(day: str) -> str:
    """결산일 → 그림 아래 붙이는 짧은 이름."""
    y, m = int(day[:4]), int(day[5:7])
    return str(y) if m == 12 else f"{y % 100}.{m}월"


def quarter_name(day: str) -> str:
    """분기 말 → '2026년 3분기'(달력 분기로 끝날 때) 또는 '2026년 8월 분기'."""
    y, m = int(day[:4]), int(day[5:7])
    return f"{y}년 {m // 3}분기" if m % 3 == 0 else f"{y}년 {m}월 분기"


def quarter_tick(day: str) -> str:
    y, m = int(day[:4]), int(day[5:7])
    return f"{y % 100}.{m // 3}Q" if m % 3 == 0 else f"{y % 100}.{m}월"


def ttm(h: dict, key: str, back: int = 0) -> float | None:
    """최근 네 분기 합(back=1 이면 한 분기 앞). 분기가 이어지지 않거나 하나라도 비면 None."""
    q, v = h.get("q") or [], h.get(key) or []
    end = last_quarter(h) - back
    if end < 3 or len(v) != len(q):
        return None
    part, days = v[end - 3:end + 1], q[end - 3:end + 1]
    if not ok(*part) or any(not 75 <= (_date(b) - _date(a)).days <= 105 for a, b in zip(days, days[1:])):
        return None
    return sum(part)


def last_quarter(h: dict) -> int:
    """매출·영업이익·순이익이 모두 들어온 가장 최근 분기의 자리(없으면 -1). 막 발표한 분기는 일부만 먼저 채워진다."""
    q = h.get("q") or []
    cols = [h.get(k) or [] for k in ("qrev", "qop", "qni")]
    if any(len(c) != len(q) for c in cols):
        return -1
    # 금융사는 영업이익 줄이 아예 없다 — 있는 줄끼리만 본다
    use = [c for c in cols if known(c)]
    return max((i for i in range(len(q)) if use and all(ok(c[i]) for c in use)), default=-1)


def yoy(h: dict, key: str) -> float | None:
    """최근 분기의 전년 같은 분기 대비 %."""
    q, v = h.get("q") or [], h.get(key) or []
    i = last_quarter(h)
    if i < 4 or len(v) != len(q) or not ok(v[i], v[i - 4]) or not 350 <= (_date(q[i]) - _date(q[i - 4])).days <= 380:
        return None
    return growth(v[i - 4], v[i])


def month_at(months: list[str], day: str) -> int | None:
    """그 날짜가 든 달의 자리."""
    try:
        return months.index(day[:7])
    except ValueError:
        return None


def _share_steps(sh: list) -> list[float | None]:
    """해마다 주식 수가 몇 배가 됐나. 두 배 안팎으로 뛴 해는 분할·무상증자로 보고 None(희석이 아니다)."""
    out = []
    for a, b in zip(sh, sh[1:]):
        s = div(b, a)
        out.append(s if s and 0.6 < s < 1.6 else None)
    return out


def measure(r: dict, h: dict | None, px: dict | None, ctx: dict) -> dict[str, Any]:
    """한 회사의 사실 묶음. 여러 해 실적이 없으면 {'n': 0}."""
    h = h or {}
    days = h.get("y") or []
    f: dict[str, Any] = {"n": len(days), "days": days, "mkt": r.get("mkt"), "fin": r.get("sector") == FIN, "mixed": MIXED.get(str(r.get("t"))),
                         "mcap": r.get("mcap"), "price": r.get("price"), "pbr": r.get("pbr"), "per": r.get("per"),
                         "cur_ok": r.get("cur_ok", True)}
    if not days or not f["mcap"] or not f["cur_ok"]:
        f["n"] = 0
        return f
    g = lambda k: h.get(k) or [None] * len(days)                    # noqa: E731
    ni, op, rev, eq, ocf, capex = g("ni"), g("op"), g("rev"), g("eq"), g("ocf"), g("capex")
    f.update(ni=ni, op=op, rev=rev, eq=eq, gp=g("gp"))
    mcap = f["mcap"]

    # ── 우선주가 큰 회사(삼성전자·현대차) — 시가총액은 보통주만인데 순이익은 우선주 몫까지라 PER 이 낮게 나온다 ──
    sh_now, eps = div(mcap, f["price"]), next((v for v in reversed(g("eps")) if ok(v)), None)
    own = div(eps * sh_now, ni[-1]) if ok(eps, sh_now, ni[-1]) and ni[-1] > 0 and eps > 0 else None
    f["own"] = own if r.get("mkt") == "KR" and ok(own) and 0.6 < own < 0.95 else 1.0     # 순이익 가운데 보통주 몫
    per = lambda n: mcap / (n * f["own"]) if ok(n) and n > 0 else None                   # noqa: E731

    # ── 최근 1년 — 막 발표한 분기는 야후 요약값에 먼저 들어간다. 분기표가 다 찼으면 분기 넷의 합을, 아니면 요약값을 쓴다 ──
    i, q, qr = last_quarter(h), h.get("q") or [], h.get("qrev") or []
    f["t_end"] = next((d for d, v in zip(reversed(q), reversed(qr)) if ok(v)), days[-1])
    full = i >= 0 and q[i] == f["t_end"]
    info_op = r["rev"] * r["opm"] / 100 if ok(r.get("rev"), r.get("opm")) and not f["fin"] else None
    info_ni = mcap / r["per"] / f["own"] if ok(r.get("per")) and r["per"] > 0 else None
    pick = lambda a_, b_: a_ if (full and ok(a_)) or not ok(b_) else b_                    # noqa: E731
    f["t_rev"], f["t_op"] = pick(ttm(h, "qrev"), r.get("rev")), pick(ttm(h, "qop"), info_op)
    f["t_ni"] = info_ni if ok(info_ni) else ttm(h, "qni")                                 # 카드에 보이는 PER 과 같은 순이익
    if f["t_ni"] is None and ok(ni[-1]) and i < 0:
        f["t_ni"] = ni[-1]                                              # 분기 자료가 없는 회사 — 지난 결산으로

    # ── 이익의 질: 순이익에 본업 밖 이익이 섞였나 ──
    ratios = [n / (o * (1 - TAX)) for n, o in zip(ni, op) if ok(n, o) and o > 0]
    f["ni_op"] = statistics.median(ratios) if ratios else None
    f["oneoff"], f["core_ni"] = False, f["t_ni"]
    if not f["fin"] and ok(f["t_ni"], f["t_op"]) and f["t_op"] > 0 and f["t_ni"] > 0:
        now = f["t_ni"] / (f["t_op"] * (1 - TAX))
        usual = max(f["ni_op"] or 1.0, 0.7)
        if now > 1.35 and now > usual * 1.35:
            f["oneoff"], f["core_ni"] = True, f["t_op"] * (1 - TAX) * min(usual, 1.0)
    f["core_per"] = per(f["core_ni"])

    # ── 여러 해 이익 ──
    f["avg_ni"], known_ni = mean(ni), [(n, d) for n, d in zip(ni, days) if ok(n)]
    f["loss_days"] = [d for n, d in known_ni if n < 0]
    f["min_ni"], f["min_day"] = min(known_ni) if known_ni else (None, None)
    f["max_ni"], f["max_day"] = max(known_ni) if known_ni else (None, None)
    f["avg_per"], f["min_per"] = per(f["avg_ni"]), per(f["min_ni"])
    f["peak"] = div(f["core_ni"], f["avg_ni"]) if ok(f["avg_ni"]) and f["avg_ni"] > 0 else None
    span = (_date(f["t_end"]) - _date(days[0])).days / 365.25
    f["span"] = span
    f["ni_cagr"], f["rev_cagr"] = cagr(ni[0], f["core_ni"], span), cagr(rev[0], f["t_rev"], span)
    f["rev_steps"] = [growth(a, b) for a, b in zip(rev, rev[1:])]
    f["ni_steps"] = [growth(a, b) for a, b in zip(ni, ni[1:])]

    # ── 이익률·자본수익률 ──
    f["opm"] = [None if v is None else v * 100 for v in (div(o, s) for o, s in zip(op, rev))]
    f["t_opm"] = None if not ok(f["t_op"], f["t_rev"]) else div(f["t_op"], f["t_rev"]) * 100
    f["gpm"] = [None if v is None else v * 100 for v in (div(a, s) for a, s in zip(g("gp"), rev))]
    roe, roic = [], []
    cash, debt = g("cash"), g("debt")
    for k in range(len(days)):
        base = mean([eq[k - 1], eq[k]]) if k and ok(eq[k - 1]) else eq[k]
        roe.append(ni[k] / base * 100 if ok(ni[k], base) and base > 0 else None)
        inv = eq[k] + (debt[k] or 0) - (cash[k] or 0) if ok(eq[k]) else None
        roic.append(op[k] * (1 - TAX) / inv * 100 if ok(op[k], inv) and inv > 0 and not f["fin"] else None)
    f["roe"], f["roic"] = roe, roic
    f["t_roe"] = r.get("roe")
    margins = known(f["opm"]) + known([f["t_opm"]])
    f["opm_min"], f["opm_max"] = (min(margins), max(margins)) if margins else (None, None)

    # ── 현금 ──
    f["fcf"] = [o + c if ok(o, c) else None for o, c in zip(ocf, capex)]
    f["avg_fcf"] = mean(f["fcf"])
    f["fcf_yield"] = None if f["avg_fcf"] is None or f["fin"] else f["avg_fcf"] / mcap * 100
    da = g("da")
    f["owner"] = [n + d - min(-c, d) if ok(n, d, c) else (o + c if ok(o, c) else None) for n, d, c, o in zip(ni, da, capex, ocf)]
    f["conv"] = None if f["fin"] else div(sum(known(ocf)), sum(known(ni))) if len(known(ocf)) == len(days) and sum(known(ni)) > 0 else None
    f["reinvest"] = None if f["fin"] else div(-sum(known(capex)), sum(known(ocf))) if known(capex) and sum(known(ocf)) > 0 else None
    f["ocf"], f["capex"] = ocf, capex

    # ── 재무 상태(가장 최근 결산) ──
    last = lambda k: next((v for v in reversed(g(k)) if ok(v)), None)      # noqa: E731
    f["cash"], f["debt"], f["l_eq"], f["liab"], f["inv"], f["rec"] = (last(k) for k in ("cash", "debt", "eq", "liab", "inv", "rec"))
    f["ca"], f["cl"], f["assets"] = last("ca"), last("cl"), last("assets")
    f["net_cash"] = f["cash"] - (f["debt"] or 0) if ok(f["cash"]) and not f["fin"] else None
    f["cr"] = None if f["fin"] else div(f["ca"], f["cl"])
    f["ncav"] = f["ca"] - f["liab"] if ok(f["ca"], f["liab"]) and not f["fin"] else None
    f["debt_years"] = div(f["debt"], f["avg_ni"]) if ok(f["debt"], f["avg_ni"]) and f["avg_ni"] > 0 and not f["fin"] else None
    cover = [e / i_ if ok(e, i_) and i_ > 0 else None for e, i_ in zip(g("ebit"), g("int"))]
    f["cover"], f["interest"] = cover, last("int")
    f["t_cover"] = div(f["t_op"], f["interest"]) if ok(f["t_op"], f["interest"]) and f["interest"] > 0 else None
    # 지금 회사를 접는다면 — 현금은 그대로, 받을 돈 85%, 재고 50%, 나머지 자산(공장·땅·지분)은 40%만 쳐서 빚을 갚고 남는 돈
    if ok(f["cash"], f["assets"], f["liab"]) and not f["fin"]:
        other = max(f["assets"] - f["cash"] - (f["rec"] or 0) - (f["inv"] or 0), 0)
        f["scrap_parts"] = {"cash": f["cash"], "rec": (f["rec"] or 0) * .85, "inv": (f["inv"] or 0) * .5, "other": other * .4}
        f["scrap"] = sum(f["scrap_parts"].values()) - f["liab"]

    # ── 주주에게 ──
    paid, buy = g("div"), g("buy")
    f["div_years"] = sum(1 for v in paid if ok(v) and v < 0)
    f["paid"], f["bought"] = -sum(known(paid)), -sum(known(buy))
    f["payout"] = div(f["paid"], sum(known(ni))) if sum(known(ni)) > 0 else None
    steps = _share_steps(g("sh"))
    f["share_chg"] = (math.prod(s for s in steps if s) - 1) * 100 if [s for s in steps if s] else None
    rd = g("rd")
    f["rd"] = [None if v is None else v * 100 for v in (div(a, s) for a, s in zip(rd, rev))]
    f["rd_sum"], f["rd_raw"] = sum(known(rd)) or None, rd
    f["inv_g"], f["rev_g"] = growth(g("inv")[-2] if len(days) > 1 else None, g("inv")[-1]), growth(rev[-2] if len(days) > 1 else None, rev[-1])
    f["rec_g"] = growth(g("rec")[-2] if len(days) > 1 else None, g("rec")[-1])

    # ── 분기 흐름(맨 앞의 빈 분기는 뺀다) ──
    from_ = next((k for k, v in enumerate(qr) if ok(v)), 0)
    f["q"], f["qrev"], f["qop"], f["qni"] = ([] if i < 0 else (h.get(k) or [])[from_:i + 1] for k in ("q", "qrev", "qop", "qni"))
    f["qrev_y"], f["qop_y"], f["qinv_y"] = yoy(h, "qrev"), yoy(h, "qop"), _inv_yoy(h) if _sells_goods(r, h) else None

    # ── 경기를 타는 회사인가 — 업종과, 실제로 이익이 크게 꺾인 적이 있는지를 함께 본다 ──
    ind, top, f["drop"] = str(r.get("industry") or ""), None, 0.0
    for n in known(ni):                                                 # 앞선 해의 가장 큰 이익에서 얼마나 줄었던가(%)
        top = n if top is None else max(top, n)
        if top > 0:
            f["drop"] = max(f["drop"], (1 - n / top) * 100)
    f["cyclic"] = not f["fin"] and (any(k in ind for k in CYCLIC) or r.get("name") in CYCLIC_NAME) and (
        f["drop"] >= 40 or bool(f["loss_days"]))
    f["drop_now"] = max(f["drop"], (1 - f["core_ni"] / top) * 100 if ok(f["core_ni"], top) and top > 0 else 0)      # 최근 1년까지 넣은 낙폭
    f["cyc_book"] = any(k in ind for k in LYNCH_CYC)
    _price_facts(f, r, h, px, ctx)
    return f


# 재고가 '팔 물건'이 아닌 곳 — 항공사·전력회사의 재고는 기름과 부품이고, 소프트웨어·은행은 재고랄 것이 없다
STOCKLESS = {"Utilities", "Financial Services", "Real Estate", "Communication Services"}
STOCKLESS_IND = ("Airlines", "Railroads", "Trucking", "Freight", "Marine Shipping", "Airports", "Software", "Information Technology Services", "Internet Content", "Restaurants", "Lodging", "Resorts", "Travel Services", "Education", "Medical Care", "Healthcare Plans",
                 "Consulting", "Staffing", "Waste", "Rental", "Security & Protection", "Personal Services", "Specialty Business Services", "Engineering & Construction")


def _sells_goods(r: dict, h: dict) -> bool:
    """재고 이야기를 해도 되는 회사인가 — 물건을 만들거나 사서 파는 곳이고, 재고가 한 해 매출의 3%는 된다(2026-12-27: 델타항공의 항공유를 '안 팔린 물건'으로 읽었다)."""
    inv, rev = known(h.get("qinv") or []), known(h.get("rev") or [])
    return r.get("sector") not in STOCKLESS and not any(k in str(r.get("industry") or "") for k in STOCKLESS_IND) and bool(inv and rev and rev[-1] > 0 and inv[-1] / rev[-1] >= .03)


def _inv_yoy(h: dict) -> float | None:
    """재고의 전년 같은 분기 대비 % — 재고는 매출보다 한 박자 먼저 채워지기도 해서 매출 분기에 맞춘다."""
    q, v, i = h.get("q") or [], h.get("qinv") or [], last_quarter(h)
    if i < 4 or len(v) != len(q) or not ok(v[i], v[i - 4]) or not 350 <= (_date(q[i]) - _date(q[i - 4])).days <= 380:
        return None
    return growth(v[i - 4], v[i])


def _streak(xs: list) -> int:
    """최근 분기까지 연달아 늘어난 횟수(줄었으면 음수)."""
    v, n = list(xs), 0
    for a, b in zip(reversed(v[:-1]), reversed(v[1:])):
        if not ok(a, b) or a == b:
            break
        s = 1 if b > a else -1
        if n and (n > 0) != (s > 0):
            break
        n += s
    return n


def _price_facts(f: dict, r: dict, h: dict, px: dict | None, ctx: dict) -> None:
    f.update(dict.fromkeys(("px", "split", "pos5", "rank5", "dd5", "hi5", "lo5", "vol", "m3", "m6", "m12", "m36", "m60")), per_hist=[], eps=[])
    months = ctx.get("months") or []
    c = (px or {}).get("c") or []
    if not months or len(c) != len(months) or len(known(c)) < 13:
        return
    price = f["price"]
    c = list(c)
    c[-1] = price or c[-1]                    # 이번 달은 지금 값으로
    f["px"], f["months"] = c, months
    v = [(x, m) for x, m in zip(c, months) if ok(x)]
    lo, hi = min(v), max(v)
    f["lo5"], f["hi5"] = lo, hi
    f["pos5"] = (price - lo[0]) / (hi[0] - lo[0]) * 100 if hi[0] > lo[0] else None
    f["rank5"] = sum(1 for x, _ in v if x <= price) / len(v) * 100
    f["dd5"] = (price / hi[0] - 1) * 100
    f["n_months"] = len(v)
    back = lambda k: growth(c[-1 - k], c[-1]) if len(c) > k and ok(c[-1 - k]) else None      # noqa: E731
    f["m3"], f["m6"], f["m12"], f["m36"], f["m60"] = back(3), back(6), back(12), back(36), back(len(c) - 1) if ok(c[0]) else None
    rets = [b / a - 1 for a, b in zip(c, c[1:]) if ok(a, b) and a > 0]
    f["vol"] = statistics.pstdev(rets[-36:]) * math.sqrt(12) * 100 if len(rets) >= 12 else None

    # ── 결산 때 시장이 매긴 배수(PER) — 주식 수가 크게 바뀐 해는 분할로 보고 지금 주식 수로 ──
    sh, sh_now = h.get("sh") or [], div(f["mcap"], price)
    f["per_hist"], f["eps"] = [], []
    for k, d in enumerate(f["days"]):
        n = f["ni"][k]
        shares = sh_now
        if ok(sh_now) and k < len(sh) and ok(sh[k]) and 0.6 < sh[k] / sh_now < 1.6:
            shares = sh[k]
        eps = div(n * f["own"] if ok(n) else None, shares)
        f["eps"].append(eps)
        m = month_at(months, d)
        if m is not None and ok(c[m], eps) and eps > 0:
            f["per_hist"].append((d, c[m] / eps))

    # ── 값이 움직인 까닭: 이익이 늘어서인가, 배수가 올라서인가(앞선 결산일 → 지금) ──
    f["split"] = None
    end = _date(str(r.get("px_date") or ctx.get("today") or f["t_end"]))
    for k in range(len(f["days"]) - 1, -1, -1):
        d = f["days"][k]
        gap = (end - _date(d)).days
        m = month_at(months, d)
        if gap < 240 or m is None:
            continue
        e0, e1 = f["ni"][k], f["core_ni"]
        if ok(c[m], e0, e1) and e0 > 0 and e1 > 0 and c[m] > 0:
            p, e = price / c[m], e1 / e0
            f["split"] = {"day": d, "price": (p - 1) * 100, "earn": (e - 1) * 100, "mult": (p / e - 1) * 100,
                          "per0": f["mcap"] / (e0 * f["own"]) / p, "per1": f["mcap"] / (e1 * f["own"]),
                          "share": math.log(e) / math.log(p) if abs(math.log(p)) > .05 else None}
        break


def implied_growth(per: float | None, need: float = 9.0, years: int = 10, end_per: float = 15.0) -> float | None:
    """지금 값이 맞으려면 이익이 해마다 몇 % 늘어야 하나 — years 뒤 PER end_per 에 판다고 보고 해마다 need % 를 버는 조건."""
    if not ok(per) or per <= 0:
        return None
    return ((per / end_per) ** (1 / years) * (1 + need / 100) - 1) * 100
