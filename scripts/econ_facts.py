"""거장마다 여는 계기판 — 경제 뉴스를 읽을 때 그 사람이 실제로 볼 만한 숫자를, 실제 자료로 계산해 둔다(모델 없음).

왜 필요한가(2026-12-27 사용자: '같은 내용을 복붙하는 느낌이야'): 날마다 '안전마진을 본다', '현금을 쥐고 기다린다'처럼 원칙만 되뇌면
뉴스가 바뀌어도 글은 같다. 그래서 사람마다 볼 숫자를 여러 개 마련하고, 최근에 연 계기판은 며칠 덮어 둔다(menu). 글은 그 숫자에서 시작한다.

  inside()   우리가 모은 650여 회사의 장부·주가로 센 '시장 안쪽 숫자' — 저녁 전체 실행이 세어 저장하고, 아침 뉴스 갱신은 저장된 것을 쓴다
  build()    거시 지표(econ_data) + 시장 안쪽 숫자 → 거장마다 사실 몇 개씩. 한 사실의 모양은 fact() 에
  menu()     주제에 맞는 사실만, 최근에 쓴 것은 빼고

사실의 숫자·읽는 법·다시 볼 선은 모두 코드가 쓴다. 모델은 '이 뉴스와 이 숫자를 이으면 무엇이 보이나'만 쓴다.
"""
from __future__ import annotations

import datetime as dt
import statistics
from typing import Any

import econ_data as ED
import investor_rules as R
from company_facts import known, ok
from master_lens import J

RATE, FX, ECO, TRADE, ENERGY, AI, HOME, IND, GOV = (
    "금리·물가", "환율·금융", "경기·고용", "통상·관세", "에너지·원자재", "AI·반도체", "부동산·가계", "산업·기업", "정책·재정")

SIGNAL_ALL = (RATE, FX, ECO, TRADE, ENERGY, AI, HOME, IND, GOV)

# 손님을 직접 상대하는 업종(야후 업종 이름)
SHOPS = {"Grocery Stores", "Discount Stores", "Department Stores", "Restaurants", "Packaged Foods", "Confectioners", "Beverages - Non-Alcoholic", "Beverages - Brewers",
         "Beverages - Wineries & Distilleries", "Apparel Retail", "Apparel Manufacturing", "Footwear & Accessories", "Household & Personal Products", "Specialty Retail",
         "Internet Retail", "Home Improvement Retail", "Lodging", "Resorts & Casinos", "Travel Services", "Leisure", "Luxury Goods", "Tobacco", "Furnishings, Fixtures & Appliances"}
BIG5 = ("MSFT", "GOOGL", "AMZN", "META", "ORCL")


# ── 1. 시장 안쪽 숫자 ─────────────────────────────────────────────────────
def _med(xs: list) -> float | None:
    v = known(xs)
    return round(statistics.median(v), 2) if v else None


def _low_share(fs: list[dict], ind_ko: dict[str, str]) -> list[list]:
    """5년 바닥 근처(5년 범위의 아래 15%)에 몰린 업종 — [이름, 몇 곳, 모두 몇 곳]. 네 곳이 안 되는 업종은 빼고, 셋에 하나 이상일 때만."""
    by: dict[str, list[bool]] = {}
    for f in fs:
        if ok(f.get("pos5")) and f.get("industry"):
            by.setdefault(f["industry"], []).append(f["pos5"] <= 15)
    rows = [[ind_ko.get(k, k), sum(v), len(v)] for k, v in by.items() if len(v) >= 4 and sum(v) * 3 >= len(v)]
    return sorted(rows, key=lambda r: (r[1] / r[2], r[1]), reverse=True)[:3]


def inside(rows: dict[str, list[dict]], facts: dict[str, dict], ind_ko: dict[str, str], today: dt.date) -> dict[str, Any]:
    """시장마다 회사들을 하나하나 세어 얻는 숫자. JSON 에 그대로 담기는 값만 돌려준다."""
    out: dict[str, Any] = {"at": today.isoformat()}
    for m, rs in rows.items():
        fs = [f for r in rs if (f := facts.get(r["t"])) and f.get("n")]
        if len(fs) < 40:
            continue
        real = [f for f in fs if not f["fin"]]
        d: dict[str, Any] = {"n": len(fs)}
        d["ey"] = _med([f["core_ni"] * f["own"] / f["mcap"] * 100 for f in fs if ok(f.get("core_ni"), f.get("mcap"))])
        d["per"] = _med([f["core_per"] for f in fs if ok(f.get("core_per"))])
        pbr = known([f.get("pbr") for f in fs])
        d["book"] = [sum(p < 1 for p in pbr), len(pbr)]
        cr = known([f.get("cr") for f in real])
        d["safe"] = [sum(c >= 2 for c in cr), len(cr)]
        off = known([f.get("off_hi") for f in fs])
        d["fallen"], d["near"] = [sum(o <= -20 for o in off), len(off)], [sum(o >= -5 for o in off), len(off)]
        half = [f for f in real if ok(f.get("dd5"), f.get("avg_fcf"))]
        d["half"] = [sum(f["dd5"] <= -50 and f["avg_fcf"] > 0 for f in half), len(half)]
        cash = [f for f in real if ok(f.get("net_cash"))]
        d["cash"] = [sum(f["net_cash"] > 0 for f in cash), len(cash)]
        # 번 돈(영업이익)으로 이자를 못 내는 회사 — 지금과 앞선 결산들
        pay = [f for f in real if ok(f.get("t_op"), f.get("interest")) and f["interest"] > 0]
        d["nopay"] = [sum(f["t_op"] < f["interest"] for f in pay), len(pay)]
        back = []
        for k in range(1, 4):
            c = [f["cover"][-k] for f in real if len(f.get("cover") or []) >= k and ok(f["cover"][-k])]
            if len(c) >= len(pay) * .7:
                back.append([k, sum(x < 1 for x in c), len(c)])
        d["nopay_before"] = back
        sh = known([f.get("share_chg") for f in fs])
        d["more"], d["less"] = [sum(s > 3 for s in sh), len(sh)], [sum(s < -3 for s in sh), len(sh)]
        both = [f for f in real if ok(f.get("qop_y"), f.get("qrev_y"))]
        d["price"] = [sum(f["qop_y"] > f["qrev_y"] for f in both), len(both)]
        shop = [f for f in real if f.get("industry") in SHOPS and ok(f.get("qrev_y"))]
        if len(shop) >= 8:
            d["shop"] = {"n": len(shop), "med": _med([f["qrev_y"] for f in shop]), "down": sum(f["qrev_y"] < 0 for f in shop)}
        stock = [f for f in real if ok(f.get("qinv_y"), f.get("qrev_y"))]
        d["stock"] = [sum(f["qinv_y"] > f["qrev_y"] + 10 for f in stock), len(stock)]
        chips = [f for f in fs if R.is_semis(f)]
        rd = [(f["rd"][0], f["rd"][-1]) for f in chips if len(f.get("rd") or []) >= 3 and ok(f["rd"][0], f["rd"][-1])]
        if len(rd) >= 4:
            d["chip_rd"] = [_med([a for a, _ in rd]), _med([b for _, b in rd]), len(rd)]
        d["chip_per"] = [_med([f.get("core_per") for f in chips]), len(known([f.get("core_per") for f in chips]))]
        cs = [f for f in chips if ok(f.get("qinv_y"), f.get("qrev_y"))]
        d["chip_stock"] = [sum(f["qinv_y"] > f["qrev_y"] for f in cs), len(cs)]
        steady = [known(f["rev"]) for f in real]
        steady = [v for v in steady if len(v) >= 4]
        d["steady"] = [sum(all(b > a for a, b in zip(v, v[1:])) for v in steady), len(steady)]
        rich = [(f["rd"][-1], f["m36"]) for f in real if f.get("rd") and ok(f["rd"][-1], f.get("m36"))]
        hot, cold = [x for a, x in rich if a >= 10], [x for a, x in rich if a < 10]
        if len(hot) >= 10 and len(cold) >= 10:
            d["rd_pay"] = [_med(hot), len(hot), _med(cold), len(cold)]
        by: dict[str, list[float]] = {}
        for f in fs:
            if ok(f.get("m3")) and f.get("industry"):
                by.setdefault(f["industry"], []).append(f["m3"])
        move = sorted(((_med(v), ind_ko.get(k, k), len(v)) for k, v in by.items() if len(v) >= 4), reverse=True)
        if len(move) >= 4:
            d["flow"] = [[move[0][1], move[0][0]], [move[-1][1], move[-1][0]]]
        low = known([f.get("pos5") for f in fs])
        d["low"], d["low_ind"] = [sum(p <= 15 for p in low), len(low)], _low_share(fs, ind_ko)
        out[m] = d
    # 빅테크 다섯 곳이 번 현금(영업현금흐름)에서 설비에 쓴 몫 — 앞선 결산들과 견준다
    big = [facts[t] for t in BIG5 if (facts.get(t) or {}).get("n")]
    if len(big) == len(BIG5):
        spend = []
        for k in range(1, 5):
            c = [(f["capex"][-k], f["ocf"][-k]) for f in big if len(f.get("capex") or []) >= k and ok(f["capex"][-k], f["ocf"][-k])]
            if len(c) == len(big):
                spend.insert(0, round(-sum(a for a, _ in c) / sum(b for _, b in c) * 100, 1))
        if len(spend) >= 3:
            out["big5"] = spend
    return out


# ── 2. 사실 하나 ─────────────────────────────────────────────────────────
def fact(who: str, key: str, topics: tuple[str, ...], name: str, value: str, note: str, read: str, stance: str, say: str, again: str = "",
         line: list[float] | None = None, at: str = "", src: str = "", same: str = "") -> dict[str, Any]:
    """who 가 여는 계기판 하나.
    name 무엇을 재나 · value 큰 숫자 · note 견줄 숫자(언제보다, 몇 % 자리) · read 이 사람이 이 숫자를 읽는 법 · stance 숫자만 봤을 때의 태도
    say 모델을 못 쓰는 날 쓰는 문장 · again 어디까지 바뀌면 다시 보나 · line 작은 선 그림 · same 같은 자료를 쓰는 사실끼리 묶는 이름(한 날에 하나만)"""
    return {"id": f"{who}.{key}", "who": who, "topics": list(topics), "name": name, "value": value, "note": note, "read": read, "stance": stance, "say": say,
            "again": again, "line": [round(v, 4) for v in line] if line else [], "at": at, "src": src, "same": same or key}


def _d(day: str) -> str:
    """'2026-12-24' → '12/24'."""
    return f"{int(day[5:7])}/{int(day[8:10])}"


def _mon(s: ED.S) -> str:
    """달마다 나오는 값의 날짜 — '10월'."""
    return f"{int(s.day[5:7])}월"


def _key_mon(at: str) -> str:
    """한국은행 100대 지표의 때 — '202610' → '10월', '2026Q3' → '3분기'."""
    return f"{at[-1]}분기" if "Q" in at else f"{int(at[4:6])}월" if len(at) >= 6 else at


def _key_day(kr: dict, name: str) -> str:
    at = str((kr.get(name) or {}).get("at") or "")
    return f"{int(at[4:6])}/{int(at[6:8])}" if len(at) == 8 else ""


def _fy(u: dict) -> str:
    """미국 정부의 회계연도는 10월에 시작한다 — '두 달 동안(10~11월)'."""
    n, m = u["months"], int(u["at"][5:7])
    return "첫 달(10월)에" if n == 1 else f"{('두', '석', '넉', '다섯', '여섯', '일곱', '여덟', '아홉', '열', '열한', '열두')[n - 2]} 달 동안(10월부터 {m}월까지)"


def _run(s: ED.S) -> int:
    """달마다 나오는 값이 몇 달째 오르거나(+) 내리고(−) 있나. 같은 값은 건너뛴다."""
    v, n = s.v, 0
    for a, b in zip(reversed(v[:-1]), reversed(v[1:])):
        if a == b:
            continue
        up = 1 if b > a else -1
        if n and (n > 0) != (up > 0):
            break
        n += up
    return n


def _ym(day: str) -> str:
    return f"{day[:4]}년 {int(day[5:7])}월"


def _seat(s: ED.S, years: int = ED.YEARS) -> str:
    """'지난 10년 가운데 아래에서 9% 자리' — 절반을 넘으면 위에서 센다."""
    r, n = s.rank(years), s.years(years)
    if r >= 99.5:
        return f"지난 {n}년 가운데 가장 높은 자리"
    if r <= 0.5:
        return f"지난 {n}년 가운데 가장 낮은 자리"
    return f"지난 {n}년 가운데 {'위에서 ' + str(max(round(100 - r), 1)) if r > 50 else '아래에서 ' + str(max(round(r), 1))}% 자리"


def _step(v: float | None, unit: str, nd: int, up: str = "오름", down: str = "내림") -> str:
    """'0.31%p 내림' · '그대로'."""
    if v is None:
        return ""
    if round(abs(v), nd) == 0:
        return "그대로"
    return f"{abs(v):,.{nd}f}{unit} {up if v > 0 else down}"


def _of(v: list[int]) -> str:
    return f"{v[1]}곳 가운데 {v[0]}곳"


def _pct(v: list[int]) -> float:
    return v[0] / v[1] * 100 if v[1] else 0.0


def _spark(s: ED.S, n: int = 36) -> list[float]:
    return [v for _, v in s.months(n)]


def _usd(v: float) -> str:
    """달러 금액 — 5조 9,100억 달러."""
    s, a = "−" if v < 0 else "", abs(v)
    if a >= 1e12:
        jo, eok = int(a // 1e12), round(a % 1e12 / 1e8, -2)
        return f"{s}{jo}조 {eok:,.0f}억 달러" if 0 < eok < 10000 else f"{s}{jo + (eok >= 10000)}조 달러"
    return f"{s}{a / 1e8:,.0f}억 달러"


# ── 3. 거장마다 ──────────────────────────────────────────────────────────
def _graham(e: dict) -> list[dict]:
    out = []
    kr, us, y = e["in"].get("KR"), e["in"].get("US"), e["g"].get("us10y")
    for m, d, rate, where in (("US", us, y.now if y else None, "미국"), ("KR", kr, e.get("ky10"), "한국")):
        if not d or not ok(d.get("ey"), rate) or rate <= 0:
            continue
        x = d["ey"] / rate
        out.append(fact("graham", f"yield{m}", (RATE, GOV, FX, HOME) if m == "KR" else (RATE, GOV, FX, ECO),
                        f"주식이 벌어 주는 돈과 나라가 주는 이자({where})", f"{d['ey']:.1f}% 대 {rate:.2f}%",
                        f"{where} 큰 회사 {d['n']}곳을 100원어치 사면 한 해 이익이 가운데값 {d['ey']:.1f}원, 10년 국채는 이자가 {rate:.2f}원입니다.",
                        "주식이 국채의 두 배는 벌어야 싸다고 봤습니다." if m == "US" else "나라에 빌려주면 마음 편히 받는 이자의 두 배, 그쯤은 벌어야 주식을 살 만하다고 봤습니다.", "기회" if x >= 2 else "지켜봄" if x >= 1.2 else "경계",
                        f"주식이 국채의 {x:.1f}배를 버는 자리라, " + ("아직 싸게 살 회사가 많다고 볼 겁니다." if x >= 2 else "위험을 지는 값이 거의 붙지 않았다고 볼 겁니다." if x < 1.2 else "골라서만 살 만하다고 볼 겁니다."),
                        f"국채 금리가 {d['ey'] / 1.5:.1f}%를 넘으면" if x >= 2 else f"국채 금리가 {d['ey'] / 2:.1f}% 아래로 내려오거나, 주가가 그만큼 싸지면", src="우리가 모은 회사 장부 · 국채 금리", same=f"yield{m}"))
    dep = (e["kr"].get("예금은행 수신금리") or {}).get("v")
    if dep and kr and ok(kr.get("ey")):
        x = kr["ey"] / dep
        out.append(fact("graham", "bank", (HOME, RATE, ECO), "은행 예금과 한국 큰 회사, 어느 쪽이 더 버나", f"예금 {dep:.2f}% · 주식 {kr['ey']:.1f}%", f"예금은 새로 드는 사람이 받는 평균 이자({_key_mon(e['kr']['예금은행 수신금리']['at'])}), 주식은 큰 회사 {kr['n']}곳의 이익을 주가로 나눈 가운데값입니다.", "위험을 지는 만큼 더 버는지부터 따집니다.",
                        "기회" if x >= 2 else "지켜봄" if x >= 1.2 else "경계", f"예금의 {x:.1f}배를 버는 자리라, " + ("위험을 지는 값이 붙어 있다고 볼 겁니다." if x >= 2 else "가만히 예금에 둬도 크게 뒤지지 않는다고 볼 겁니다."), f"예금 이자가 {kr['ey'] / 2:.1f}% 아래로 내려오면" if x < 2 else f"예금 이자가 {kr['ey'] / 1.5:.1f}%를 넘으면", at=_key_mon(e["kr"]["예금은행 수신금리"]["at"]), src="한국은행 · 우리가 모은 회사 장부"))
    if kr and us and kr["book"][1] >= 50:
        a, b = _pct(kr["book"]), _pct(us["book"])
        out.append(fact("graham", "book", (IND, TRADE, ECO, HOME, AI), "장부에 적힌 재산보다 싸게 팔리는 회사", f"한국 {_of(kr['book'])}",
                        f"열에 {a / 10:.0f}곳꼴입니다. 미국은 {_of(us['book'])}뿐입니다.", "재산보다 싸게 사 두면 이익이 조금 어긋나도 덜 다친다고 봤습니다.",
                        "기회" if a >= 25 else "지켜봄", f"나쁜 소식이 이어져도 재산보다 싼 회사가 {kr['book'][0]}곳이나 있으니, 한국에서 먼저 찾을 겁니다." if a >= b + 10 else "재산보다 싼 회사가 드물어 서두르지 않을 겁니다.",
                        "이 수가 열에 한 곳 아래로 줄면" if a >= 10 else "이 수가 열에 두 곳을 넘으면", src="우리가 모은 회사 장부"))
    if kr and us and kr["safe"][1] >= 50:
        a, b = _pct(kr["safe"]), _pct(us["safe"])
        out.append(fact("graham", "safe", (RATE, ENERGY, GOV, ECO), "한 해 안에 갚을 빚의 두 배를 들고 있는 회사", f"한국 {_of(kr['safe'])}",
                        f"미국은 {_of(us['safe'])}입니다. 현금과 곧 현금이 될 재산이 갚을 빚의 두 배가 넘는 곳을 셌습니다.", "이자가 오르거나 장사가 막혀도 버티는지를 이 비율로 갈랐습니다.",
                        "지켜봄", f"한국 큰 회사 열에 {a / 10:.0f}곳, 미국은 {b / 10:.0f}곳만 이 문턱을 넘으니 그 안에서만 고를 겁니다.", "이 수가 넷에 한 곳 아래로 줄면" if a >= 30 else "이 수가 셋에 한 곳을 넘으면", src="우리가 모은 회사 장부"))
    return out


def _buffett(e: dict) -> list[dict]:
    out = []
    g, kr, us = e["g"], e["in"].get("KR"), e["in"].get("US")
    s = g.get("us3m")
    if s and us and ok(us.get("ey")):
        out.append(fact("buffett", "wait", (RATE, FX, GOV), "기다리는 동안 받는 이자", f"{s.now:.2f}%",
                        f"미국 석 달 국채 · {_seat(s)} · 1년 새 {_step(s.diff(365), '%p', 2)}. 미국 큰 회사의 이익은 주가의 {us['ey']:.1f}%입니다.", "살 것이 없을 때 회사 돈을 이 짧은 국채에 넣어 두는 사람입니다.",
                        "지켜봄" if s.now >= us["ey"] * .8 else "기회", ("가만히 기다려도 주식만큼 버니 서두를 까닭이 없다고 볼 겁니다." if s.now >= us["ey"] * .8 else "기다리는 값이 박해졌으니 좋은 사업을 찾아 나설 겁니다."),
                        f"이 이자가 {us['ey'] * .8:.1f}% 아래로 내려오면" if s.now >= us["ey"] * .8 else f"이 이자가 {us['ey'] * .8:.1f}%를 넘으면", _spark(s), _d(s.day), s.src))
    b = e["in"].get("big5")
    if b:
        out.append(fact("buffett", "capex", (AI, ENERGY, IND), "빅테크 다섯 곳이 번 현금에서 설비에 쓴 몫", f"{b[-1]:.0f}%",
                        f"{len(b) - 1}년 전 결산에서는 {b[0]:.0f}%였습니다. 마이크로소프트·알파벳·아마존·메타·오라클을 더한 값입니다.", "돈을 계속 부어야 크는 사업보다, 적게 넣고도 크는 사업을 좋아합니다.",
                        "경계" if b[-1] >= 60 else "지켜봄", f"번 돈의 {b[-1]:.0f}%를 다시 설비에 넣는 사업이 되었으니, 그 설비가 돈을 벌어 오는지부터 물을 겁니다.",
                        "설비에 쓰는 몫이 절반 아래로 돌아오면" if b[-1] >= 60 else "이 몫이 60%를 넘으면", b, src="회사 결산 자료"))
    w = e["worth"]
    for m, where, idx, other in (("US", "미국", "sp500", "KR"), ("KR", "한국", "kospi", "US")):
        v = w.get(m)
        if not v:
            continue
        (year, now), vals = v[-1], [x for _, x in v]
        since = g[idx].now / g[idx].ago((dt.date.fromisoformat(g[idx].day) - dt.date(int(year), 12, 31)).days) - 1 if g.get(idx) and g[idx].ago((dt.date.fromisoformat(g[idx].day) - dt.date(int(year), 12, 31)).days) else None
        high = sum(x < now for x in vals) / max(len(vals) - 1, 1) >= .8
        o = w.get(other)
        out.append(fact("buffett", f"gdp{m}", (FX, GOV, ECO) if m == "US" else (FX, HOME, ECO, IND), f"회사들의 몸값 ÷ 나라 경제 규모({where})", f"{now / 100:.1f}배",
                        f"지난 {len(vals)}년 가운데값은 {statistics.median(vals) / 100:.1f}배이고, " + (f"{year}년 말 뒤로 주가지수는 {since * 100:+.0f}% 움직였습니다." if since is not None else "해마다 한 번 나옵니다.") + (f" {'한국' if other == 'KR' else '미국'}은 {o[-1][1] / 100:.1f}배입니다." if o else ""),
                        "2001년 잡지 글에서 주식값이 비싼지 재는 좋은 잣대로 꼽은 비율입니다." if m == "US" else "나라가 버는 돈보다 회사 값이 훨씬 빨리 크면, 언젠가 둘은 다시 만난다고 봅니다.", "경계" if high else "지켜봄",
                        ("나라 경제가 버는 것보다 회사 값이 훨씬 앞서 있으니, 시장을 통째로 사기보다 기다릴 겁니다." if m == "US" else "한국도 제 덩치보다 비싸게 매겨진 때라, 지수를 담기보다 덜 오른 회사를 하나씩 고를 겁니다.") if high else
                        ("지나치게 앞서간 자리는 아니라, 시장보다 회사 하나하나를 볼 겁니다." if m == "US" else "나라 덩치에 견줘 아직 앞서가지 않았으니, 급하게 피할 까닭은 없다고 볼 겁니다."),
                        f"이 비율이 {statistics.median(vals) / 100:.1f}배 가까이 내려오면" if high else f"이 비율이 지난 꼭대기({max(vals) / 100:.1f}배)를 넘으면", [x for _, x in v], at=f"{year}년 말", src="세계은행", same=f"gdp{m}"))
    if kr and us and kr["price"][1] >= 40:
        a = _pct(kr["price"])
        out.append(fact("buffett", "price", (RATE, TRADE, ENERGY, ECO), "매출보다 이익이 더 빨리 는 회사", f"한국 {_of(kr['price'])}",
                        f"지난 분기를 1년 전과 견줬습니다. 미국은 {_of(us['price'])}입니다.", "원가가 올라도 값을 올려 받을 힘이 있으면 이익이 매출보다 빨리 늡니다.",
                        "기회" if a >= 60 else "지켜봄" if a >= 45 else "경계", f"비용이 올라도 한국 큰 회사 열에 {a / 10:.0f}곳은 이익이 매출보다 빨리 늘었으니, 그 안에서 고를 겁니다.",
                        "이 수가 절반 아래로 줄면" if a >= 50 else "이 수가 절반을 넘으면", src="우리가 모은 회사 분기 실적"))
    return out


def _munger(e: dict) -> list[dict]:
    out = []
    kr, us = e["in"].get("KR"), e["in"].get("US")
    if kr and us and kr["nopay"][1] >= 40:
        old = kr["nopay_before"][-1] if kr["nopay_before"] else None
        now, was = _pct(kr["nopay"]), _pct(old[1:]) if old else None
        note = f"{old[0] - 1}년 앞선 결산에서는 {_of(old[1:])}이었습니다. " if old and old[0] > 1 else ""
        out.append(fact("munger", "nopay", (RATE, ECO, HOME, GOV, FX), "번 돈으로 이자도 못 내는 회사", f"한국 {_of(kr['nopay'])}", note + f"미국은 {_of(us['nopay'])}입니다.",
                        "어떻게 하면 망하는지부터 따집니다. 이자를 못 내는 회사가 그 답의 첫 줄입니다.", "경계" if now >= 10 else "지켜봄",
                        f"금리가 더 오르면 가장 먼저 쓰러질 {kr['nopay'][0]}곳부터 목록에서 지울 겁니다.", f"이런 회사가 {round(kr['nopay'][1] * .05)}곳 아래로 줄면" if now >= 10 else f"이런 회사가 {round(kr['nopay'][1] * .15)}곳을 넘으면",
                        [_pct(x[1:]) for x in reversed(kr["nopay_before"])] + [now] if was is not None else None, src="우리가 모은 회사 장부"))
    if us and us["more"][1] >= 100:
        k = f" 한국은 {_of(kr['more'])}입니다." if kr else ""
        out.append(fact("munger", "more", (IND, AI, TRADE, FX), "주식을 더 찍어 낸 회사(미국)", _of(us["more"]), f"지난 3년 사이 주식 수가 3% 넘게 는 곳입니다. 거꾸로 3% 넘게 줄인 곳은 {us['less'][0]}곳입니다.{k}",
                        "경영진이 누구 편인지는 말보다 주식 수에 드러난다고 봅니다.", "지켜봄", f"좋은 소식에 주가가 뛰어도 주식을 찍어 내는 {us['more'][0]}곳은 주주 몫이 묽어지니 빼고 볼 겁니다.", "이런 회사가 넷에 한 곳을 넘으면" if _pct(us["more"]) < 25 else "이런 회사가 다섯에 한 곳 아래로 줄면", src="우리가 모은 회사 장부"))
    if kr and us and us["stock"][1] >= 60:
        a = _pct(kr["stock"])
        out.append(fact("munger", "stock", (TRADE, ENERGY, IND), "창고가 매출보다 빨리 차는 회사", f"한국 {_of(kr['stock'])}", f"재고가 매출보다 10%p 넘게 빨리 는 곳입니다(지난 분기, 1년 전과 견줘). 미국은 {_of(us['stock'])}입니다.",
                        "좋은 이야기를 뒤집어 볼 때 가장 먼저 여는 장부가 재고입니다.", "경계" if a >= 30 else "지켜봄", f"팔리지 않은 물건이 쌓인 {kr['stock'][0]}곳은 다음에 값을 깎아야 하니 거기서부터 지울 겁니다.",
                        "이 수가 다섯에 한 곳 아래로 줄면" if a >= 20 else "이 수가 셋에 한 곳을 넘으면", src="우리가 모은 회사 분기 실적", same="stock"))
    return out


def _munger2(e: dict) -> list[dict]:
    out = []
    u = e["us"]
    if u and u["duty"][0] > 0:
        was, now = u["duty"]
        c = (now / was - 1) * 100
        out.append(fact("munger", "duty", (TRADE, GOV), "미국 정부가 관세로 걷은 돈", _usd(now), f"이번 회계연도 {_fy(u)} 걷은 돈입니다. 1년 전 같은 기간({_usd(was)})보다 {abs(c):.0f}% {'늘었습니다' if c > 0 else '줄었습니다'}. 걷은 돈 전체의 {now / u['take'][1] * 100:.0f}%입니다.",
                        "누가 이 일로 버는지를 보면 얼마나 오래갈지 보인다고 봅니다.", "경계", "걷는 돈이 늘어난 정부는 관세를 쉽게 내려놓지 않으니, 풀린다는 소문에 기대지 않을 겁니다." if c > 0 else "걷는 돈이 줄어든 정부는 다른 이름의 관세를 찾기 쉬우니, 한숨 돌렸다는 말부터 의심할 겁니다.",
                        "걷는 돈이 1년 전보다 " + ("줄기 시작하면" if c > 0 else "다시 늘면"), at=f"{int(u['at'][5:7])}월까지", src="미국 재무부"))
    s = e["g"].get("kcorp")
    if s:
        d = s.diff(365)
        out.append(fact("munger", "corp", (ECO, IND, RATE), "은행 빚을 제때 못 갚는 회사(한국)", f"{s.now:.1f}%", f"기업대출 가운데 한 달 넘게 밀린 몫입니다. {_seat(s)}이고, 1년 새 {_step(d, '%p', 1)}.", "좋은 소식을 볼 때도 어디서 터질지부터 거꾸로 짚습니다.",
                        "경계" if s.rank() >= 60 or (d or 0) > .05 else "지켜봄", "밀리는 빚이 느는 동안에는 새 투자를 늘리는 회사보다 빚을 갚는 회사를 볼 겁니다." if (d or 0) > 0 else "밀리는 빚이 줄고 있으니 급한 불은 아니라고 볼 겁니다.", f"{s.now + .2:.1f}%를 넘으면", _spark(s), _mon(s), s.src))
    return out


def _lynch(e: dict) -> list[dict]:
    out = []
    s = e["g"].get("keat")
    if s:
        d = s.diff(182)
        out.append(fact("lynch", "eat", (ECO, HOME, RATE, GOV), "외식비를 늘리겠다는 사람(한국)", f"{s.now:.0f}", f"100보다 크면 늘리겠다는 사람이 더 많다는 뜻입니다. {_seat(s)}이고, 반년 새 {_step(d, '', 0)}.", "식당에 줄이 길어지는지 짧아지는지를 어떤 전망보다 먼저 봅니다.",
                        "기회" if s.now >= 100 and (d or 0) >= 0 else "경계" if (d or 0) <= -4 or s.rank() <= 25 else "지켜봄", "외식부터 줄이려는 마음이라, 값을 올리지 않고도 손님이 줄을 서는 가게만 볼 겁니다." if s.now < 100 else "외식을 늘리려는 사람이 아직 많으니, 어느 가게로 가는지 직접 가서 볼 겁니다.", "100을 넘어서면" if s.now < 100 else "100 아래로 내려가면", _spark(s), _mon(s), s.src))
    kr, us = e["in"].get("KR"), e["in"].get("US")
    for m, d, where in (("US", us, "미국"), ("KR", kr, "한국")):
        s = (d or {}).get("shop")
        if not s:
            continue
        a = s["down"] / s["n"] * 100
        out.append(fact("lynch", f"shop{m}", (ECO, HOME, RATE, GOV) if m == "KR" else (ECO, RATE, TRADE, HOME), f"손님을 직접 상대하는 회사의 매출({where})", f"{s['med']:+.1f}%",
                        f"옷·음식·여행처럼 가게에 손님이 와야 버는 {s['n']}곳의 지난 분기 매출 증가율 가운데값입니다. 1년 전보다 줄어든 곳은 {s['down']}곳입니다.",
                        "경제 통계보다 가게에 손님이 느는지를 먼저 봅니다." if m == "US" else "통계가 나오기 전에 동네 가게 앞의 줄이 먼저 말해 준다고 봅니다.", "경계" if s["med"] < 2 or a >= 35 else "기회" if s["med"] >= 5 and a <= 25 else "지켜봄",
                        (f"걱정하는 말이 많아도 {s['n'] - s['down']}곳은 매출이 늘었으니, 그 가게들부터 들여다볼 겁니다." if m == "US" else f"줄어든 곳이 {s['down']}곳뿐이니, 손님이 어느 가게로 옮겨 갔는지 직접 가서 볼 겁니다.") if a <= 35 else
                        (f"{s['n']}곳 가운데 {s['down']}곳이나 손님이 줄었으니 버티는 가게만 볼 겁니다." if m == "US" else f"{s['down']}곳에서 손님이 빠졌으니, 값을 내려도 줄이 없는 가게부터 지울 겁니다."),
                        "줄어든 곳이 셋에 하나를 넘으면" if a <= 33 else "줄어든 곳이 넷에 하나 아래로 돌아오면", src="우리가 모은 회사 분기 실적", same=f"shop{m}"))
    if us and us["chip_stock"][1] >= 8:
        a = _pct(us["chip_stock"])
        out.append(fact("lynch", "chip", (AI, TRADE), "재고가 매출보다 빨리 느는 반도체 회사(미국)", _of(us["chip_stock"]), "지난 분기를 1년 전과 견줬습니다.", "창고에 물건이 쌓이면 다음은 값을 깎아 파는 일이라고 했습니다.",
                        "경계" if a >= 40 else "기회" if a <= 20 else "지켜봄", "아직은 만드는 족족 팔리는 회사가 더 많으니 이야기가 끝났다고 보지는 않을 겁니다." if a < 40 else "만든 물건이 창고에 쌓이기 시작했으니 이야기가 바뀌었는지 물을 겁니다.",
                        "이 수가 절반을 넘으면" if a < 50 else "이 수가 셋에 하나 아래로 줄면", src="우리가 모은 회사 분기 실적", same="chip_stock"))
    if kr and us and kr["stock"][1] >= 40:
        a = _pct(us["stock"])
        out.append(fact("lynch", "stock", (IND, ENERGY, ECO), "재고가 매출보다 빨리 쌓이는 회사(미국)", _of(us["stock"]), f"재고가 매출보다 10%p 넘게 빨리 는 곳입니다. 한국은 {_of(kr['stock'])}입니다.", "가게 뒤편 창고를 보면 장사가 되는지 안다고 했습니다.",
                        "경계" if a >= 30 else "지켜봄", "창고가 가벼운 회사 가운데 손님이 느는 곳을 고를 겁니다.", "이 수가 셋에 한 곳을 넘으면", src="우리가 모은 회사 분기 실적", same="stock"))
    return out


def _fisher(e: dict) -> list[dict]:
    out = []
    kr, us = e["in"].get("KR"), e["in"].get("US")
    if us and us.get("chip_rd"):
        a, b, n = us["chip_rd"]
        k = f" 한국 반도체 회사는 {kr['chip_rd'][1]:.1f}%입니다." if kr and kr.get("chip_rd") else ""
        out.append(fact("fisher", "chip", (AI, TRADE, IND), "반도체 회사가 매출에서 연구에 쓰는 몫(미국)", f"{b:.1f}%", f"{n}곳의 가운데값이고, 3년 앞선 결산에서는 {a:.1f}%였습니다.{k}", "10년 뒤에 팔 물건은 오늘의 연구비에서 나온다고 봅니다.",
                        "기회" if b >= a else "경계", "소식이 흔들려도 연구비를 " + ("늘리고 있으니 긴 그림은 바뀌지 않았다고 볼 겁니다." if b >= a else "줄이고 있으니 10년 뒤 물건이 걱정된다고 볼 겁니다."),
                        "연구에 쓰는 몫이 줄기 시작하면" if b >= a else "연구에 쓰는 몫이 다시 늘면", src="회사 결산 자료"))
    if kr and us and us["steady"][1] >= 100:
        out.append(fact("fisher", "steady", (ECO, IND, RATE), "네 해 내리 매출을 늘린 회사", f"미국 {_of(us['steady'])}", f"한국은 {_of(kr['steady'])}입니다.", "경기가 나빠도 크는 회사는 따로 있다고 봅니다. 그 후보가 이 안에 있습니다.", "지켜봄",
                        f"경기 전망을 고민할 시간에 네 해를 내리 큰 {us['steady'][0]}곳의 경영진을 만나 볼 겁니다.", "이 수가 셋에 한 곳 아래로 줄면" if _pct(us["steady"]) >= 40 else "이 수가 절반을 넘으면", src="회사 결산 자료"))
    if us and us.get("rd_pay"):
        a, n, b, k = us["rd_pay"]
        out.append(fact("fisher", "rdpay", (IND, GOV, AI, ENERGY), "연구비를 많이 쓴 회사의 3년 주가(미국)", f"{a:+.0f}%", f"매출의 10% 넘게 연구에 쓰는 {n}곳의 가운데값입니다. 덜 쓰는 {k}곳은 {b:+.0f}%입니다.", "연구비는 비용이 아니라 씨앗이라고 봅니다.",
                        "기회" if a > b else "지켜봄", "지난 3년은 씨앗을 뿌린 쪽이 " + ("더 거뒀으니 연구비 줄을 먼저 볼 겁니다." if a > b else "덜 거뒀지만, 거두는 때는 더 뒤라고 볼 겁니다."), "연구비를 덜 쓰는 회사가 앞지르면" if a > b else "연구비를 많이 쓴 회사가 다시 앞지르면", src="우리가 모은 회사 장부와 주가"))
    return out


def _klarman(e: dict) -> list[dict]:
    out = []
    kr, us, hy = e["in"].get("KR"), e["in"].get("US"), e["g"].get("hy")
    if hy:
        top, when = hy.top()
        out.append(fact("klarman", "hy", (RATE, FX, HOME, ECO, GOV), "신용이 낮은 회사가 국채보다 더 무는 이자(미국)", f"{hy.now:.2f}%p", f"석 달 새 {_step(hy.diff(91), '%p', 2)}. 지난 {hy.years()}년에 가장 벌어졌던 때는 {_ym(when)} {top:.1f}%p이고, 더 길게 보면 5%p 안팎이 보통입니다.",
                        "급하게 팔리는 빚이 그의 사냥터입니다. 이 숫자가 낮으면 급한 사람이 없다는 뜻입니다.", "기회" if hy.now >= 6 else "지켜봄", "급하게 파는 사람이 아직 많지 않으니 살 목록만 만들어 둘 겁니다." if hy.now < 6 else "급하게 팔리는 빚이 나오기 시작했으니 만들어 둔 목록을 꺼낼 겁니다.",
                        "6%p 위로 벌어지면" if hy.now < 6 else "5%p 아래로 돌아오면", _spark(hy), _d(hy.day), hy.src, "hy"))
    if kr and us and kr["half"][1] >= 60:
        a = _pct(kr["half"])
        out.append(fact("klarman", "half", (IND, AI, TRADE, HOME, ECO), "반 토막 났지만 현금은 버는 회사", f"한국 {_of(kr['half'])}", f"5년 최고가의 절반 아래로 떨어졌는데 네 해 평균으로는 현금을 남긴 곳입니다. 미국은 {_of(us['half'])}입니다.",
                        "급히 팔린 물건 가운데 돈을 버는 것만 고릅니다.", "기회" if a >= 12 else "지켜봄", f"떨어진 까닭이 회사가 아니라 파는 쪽의 사정인 곳이 {kr['half'][0]}곳 안에 있는지 하나씩 볼 겁니다.", "이런 회사가 열에 한 곳 아래로 줄면" if a >= 12 else "이런 회사가 다섯에 한 곳을 넘으면", src="우리가 모은 회사 장부와 주가"))
    if kr and us and kr["cash"][1] >= 60:
        out.append(fact("klarman", "cash", (GOV, ENERGY, RATE), "빚을 다 갚고도 현금이 남는 회사", f"한국 {_of(kr['cash'])}", f"미국은 {_of(us['cash'])}입니다.", "먼저 잃지 않을 곳을 고릅니다. 갚을 빚이 없으면 기다릴 수 있습니다.", "지켜봄",
                        f"무슨 일이 나도 버틸 시간이 있는 {kr['cash'][0]}곳 안에서 값이 싸지기를 기다릴 겁니다.", "이 수가 셋에 한 곳 아래로 줄면" if _pct(kr["cash"]) >= 40 else "이 수가 절반을 넘으면", src="우리가 모은 회사 장부"))
    return out


def _klarman2(e: dict) -> list[dict]:
    out = []
    s, k = e["g"].get("kover"), e["kr"].get("가계대출연체율")
    if s:
        now, at, d = (k["v"], _key_mon(k["at"]), k["v"] - (s.ago(365) or k["v"])) if k else (s.now, _mon(s), s.diff(365) or 0)
        top = max(s.top()[0], now)
        out.append(fact("klarman", "over", (HOME, ECO, RATE), "가계 빚을 제때 못 갚는 몫(한국)", f"{now:.2f}%" if k else f"{now:.1f}%", f"은행 가계대출 가운데 한 달 넘게 밀린 몫입니다. 1년 전에는 {s.ago(365) or 0:.1f}%, 지난 {s.years()}년의 꼭대기는 {top:.1f}%입니다.", "급하게 팔아야 하는 사람이 늘어나는 때를 기다립니다.",
                        "경계" if s.rank() >= 70 or now >= top * .9 else "지켜봄", "밀리는 빚이 꼭대기 가까이 왔으니, 급한 매물이 나올 때까지 살 돈을 아껴 둘 겁니다." if now >= top * .85 else "밀리는 빚이 많지 않으니 급한 매물을 기다리기에는 이르다고 볼 겁니다.", f"{top + .1:.1f}%를 넘으면", _spark(s), at, s.src))
    return out


def _marks2(e: dict) -> list[dict]:
    out = []
    g = e["g"]
    s, wait = g.get("kmargin"), g.get("kwait")
    y1 = s.pct(365) if s else None
    if y1 is not None:
        r = s.rank()
        out.append(fact("marks", "margin", (FX, AI, IND, ECO), "빚내서 산 주식(한국)", f"{s.now / 1e12:.1f}조 원", f"증권사에서 빌려 산 주식의 잔고입니다. {_seat(s)}이고, 1년 새 {_step(y1, '%', 0, '늘었습니다', '줄었습니다')}." + (f" 사려고 맡겨 둔 돈은 {wait.now / 1e12:.0f}조 원입니다." if wait else ""), "빌린 돈으로 사는 사람이 많을 때 시장의 온도가 가장 높다고 봅니다.",
                        "경계" if r >= 70 else "기회" if r <= 20 else "지켜봄", "빌린 돈이 이만큼 쌓여 있으면 작은 실망에도 팔아야 하는 사람이 많다고 볼 겁니다." if r >= 70 else "빌린 돈이 많지 않아 떠밀려 파는 사람은 적다고 볼 겁니다.", f"{statistics.median(s.window(10)) / 1e12:.0f}조 원(지난 {s.years()}년의 가운데) 가까이 줄면" if r >= 60 else f"지난 꼭대기({s.top()[0] / 1e12:.0f}조 원)에 다가서면", _spark(s), _mon(s), s.src))
    k = e["kr"]
    a, b = (k.get("회사채수익률(3년,AA-)") or {}).get("v"), (k.get("국고채수익률(3년)") or {}).get("v")
    if a and b and 0 < a - b < 6:
        gap = a - b
        out.append(fact("marks", "kbond", (RATE, IND, GOV), "튼튼한 회사가 나라보다 더 무는 이자(한국)", f"{gap:.2f}%p", f"3년짜리 회사채(AA−) {a:.2f}%에서 국고채 {b:.2f}%를 뺀 값입니다. 보통 때는 0.5%p 안팎이고, 1%p를 넘으면 돈줄이 막힌 때로 봅니다.", "위험을 지는 값이 제대로 붙어 있는지부터 봅니다.",
                        "경계" if gap >= 1 else "지켜봄", "돈을 빌려주는 쪽이 겁을 먹기 시작한 자리라, 빚을 돌려막는 회사부터 볼 겁니다." if gap >= .8 else "빌려주는 쪽이 아직 겁먹지 않았으니, 금리가 올라도 당장 막히지는 않는다고 볼 겁니다.", "1%p를 넘으면" if gap < 1 else "0.8%p 아래로 내려오면", at=_key_day(k, "국고채수익률(3년)"), src="한국은행"))
    return out


def _marks(e: dict) -> list[dict]:
    out = []
    g, kr, us = e["g"], e["in"].get("KR"), e["in"].get("US")
    v, hy, sl = g.get("vix"), g.get("hy"), g.get("sloos")
    if v:
        r = v.rank()
        out.append(fact("marks", "vix", (FX, TRADE, ENERGY, AI, RATE), "시장의 두려움(VIX)", f"{v.now:.1f}", f"{_seat(v)} · 한 달 새 {_step(v.diff(30), '', 1)}. 20을 넘으면 불안, 30을 넘으면 겁에 질린 때로 봅니다.",
                        "모두가 마음을 놓은 때가 가장 조심할 때라고 봅니다.", "경계" if r < 35 else "기회" if r >= 85 else "지켜봄", "나쁜 소식에도 겁내는 사람이 적으니, 값에 위험이 덜 담겼다고 볼 겁니다." if r < 35 else "겁이 값에 꽤 담겼으니 한 걸음 다가설 만하다고 볼 겁니다." if r >= 85 else "겁도 욕심도 지나치지 않아 회사마다 따로 볼 겁니다.",
                        f"이 숫자가 {'25를 넘으면' if v.now < 25 else '20 아래로 내려오면'}", _spark(v), _d(v.day), v.src))
    if hy:
        r, d = hy.rank(), hy.diff(91) or 0
        out.append(fact("marks", "hy", (RATE, GOV, IND, HOME), "신용이 낮은 회사가 국채보다 더 무는 이자(미국)", f"{hy.now:.2f}%p", f"{_seat(hy)} · 석 달 새 {_step(d, '%p', 2)}. 더 길게 보면 5%p 안팎이 보통입니다.", "나쁜 대출은 좋은 시절에 나간다고 봅니다. 이 숫자가 낮으면 빌려주는 쪽이 느슨해진 때입니다.",
                        "기회" if hy.now >= 6 else "경계" if r < 35 or d >= .5 else "지켜봄", "빌려주는 쪽이 겁을 먹었으니 값을 다시 볼 겁니다." if hy.now >= 6 else f"석 달 만에 {d:.2f}%p나 벌어졌으니, 느슨하던 돈줄이 조여지기 시작했다고 볼 겁니다." if d >= .5 else "위험한 회사에도 싸게 빌려주는 때라, 사고의 씨앗이 뿌려지는 중이라고 볼 겁니다." if r < 35 else "빌려주는 쪽의 마음이 가운데쯤이라 어느 쪽으로도 크게 걸지 않을 겁니다.",
                        "6%p를 넘으면" if hy.now < 6 else "5%p 아래로 돌아오면", _spark(hy), _d(hy.day), hy.src, "hy"))
    if sl:
        out.append(fact("marks", "bank", (HOME, ECO, RATE), "대출 문턱을 높인 은행(미국)", f"{sl.now:+.1f}%p", f"높인 은행의 비율에서 낮춘 은행의 비율을 뺀 값입니다. 1년 전에는 {(sl.ago(365) or 0):+.1f}%p였습니다.", "주기가 어디쯤인지는 은행이 돈을 얼마나 쉽게 빌려주는지로 압니다.",
                        "경계" if sl.now >= 20 else "지켜봄", "은행이 문턱을 " + ("높이는 중이니 버티지 못하는 곳이 나올 때를 볼 겁니다." if sl.now > 5 else "낮추는 중이니 느슨해지는 대출을 조심할 겁니다." if sl.now < 0 else "크게 바꾸지 않았으니 아직 고비는 아니라고 볼 겁니다."), "이 값이 20%p를 넘으면" if sl.now < 20 else "이 값이 0 가까이 내려오면", _spark(sl, 24), f"{_mon(sl)} 조사", sl.src))
    if kr and us and kr["fallen"][1] >= 60:
        a, b = _pct(kr["fallen"]), _pct(us["fallen"])
        out.append(fact("marks", "fallen", (AI, IND, ECO, TRADE), "1년 최고가에서 20% 넘게 빠진 회사", f"한국 {_of(kr['fallen'])}", f"미국은 {_of(us['fallen'])}입니다. 최고가 근처(5% 안)에 있는 곳은 한국 {kr['near'][0]}곳, 미국 {us['near'][0]}곳입니다.",
                        "지수 하나보다, 몇 곳이나 버려졌는지를 보면 사람들의 마음이 보입니다.", "기회" if a >= 70 else "경계" if a <= 20 else "지켜봄",
                        f"한국은 열에 {a / 10:.0f}곳이 이미 크게 빠졌으니 나쁜 소식이 상당히 담겼다고 볼 겁니다." if a >= 60 else "아직 버려진 곳이 많지 않아 값이 싸졌다고 보기 이르다고 할 겁니다.", "빠진 회사가 열에 네 곳 아래로 줄면" if a >= 60 else "빠진 회사가 열에 일곱 곳을 넘으면", src="우리가 모은 회사 주가"))
    return out


def _templeton(e: dict) -> list[dict]:
    out = []
    g, kr, us = e["g"], e["in"].get("KR"), e["in"].get("US")
    land = {name: g[t] for t, name in ED.COUNTRIES.items() if g.get(t)}
    if len(land) >= 8 and "한국" in land and "미국" in land:
        far = sorted(((s.now / s.top()[0] - 1) * 100, n) for n, s in land.items())
        by = {n: v for v, n in far}
        rest = [n for v, n in far[1:3]]
        w = land[far[0][1]]
        side = " · ".join(f"{n} {by[n]:.0f}%" for n in ("한국", "미국") if n not in (far[0][1], *rest))
        out.append(fact("templeton", "land", (TRADE, ECO, FX, GOV), "가장 많이 버려진 나라", f"{far[0][1]} {far[0][0]:.0f}%", f"지난 {w.years()}년 최고에서 떨어진 폭입니다(달러로 본 주식시장). 다음은 {rest[0]} {by[rest[0]]:.0f}%, {rest[1]} {by[rest[1]]:.0f}%입니다." + (f" 견주면 {side}입니다." if side else ""),
                        "가장 비관이 깊은 나라부터 봅니다.", "기회" if far[0][0] <= -30 else "지켜봄", f"같은 걱정이라도 이미 크게 빠진 {far[0][1]}·{rest[0]}에서 먼저 싼 것을 찾을 겁니다.", f"떨어진 폭이 {abs(far[0][0]) / 2:.0f}% 안으로 줄면", _spark(w), _d(w.day), w.src))
        up = sorted(((s.pct(365), n) for n, s in land.items() if s.pct(365) is not None))
        if len(up) >= 8 and "한국" in [n for _, n in up]:
            seat, mine = [n for _, n in up].index("한국") + 1, dict((n, v) for v, n in up)["한국"]
            place = "한국이 바로 그 첫째입니다." if seat == len(up) else "한국이 바로 그 꼴찌입니다." if seat == 1 else f"한국은 {mine:+.0f}%로 {f'위에서 {len(up) - seat + 1}' if seat * 2 > len(up) else f'아래에서 {seat}'}번째입니다."
            out.append(fact("templeton", "year", (FX, IND, RATE), "지난 1년 주가, 꼴찌 나라와 첫째 나라", f"{up[0][1]} {up[0][0]:+.0f}% · {up[-1][1]} {up[-1][0]:+.0f}%", f"달러로 본 {len(up)}개 나라의 주식시장입니다. {place}",
                            "지난해 꼴찌가 다음 해의 사냥터일 때가 많다고 봅니다.", "기회" if seat <= 4 else "지켜봄", f"사람들이 첫째 {J(up[-1][1], '으로')} 몰릴 때 꼴찌 {up[0][1]}의 회사들을 들춰 볼 겁니다.", f"꼴찌가 {J(up[0][1], '이')} 아닌 다른 나라로 바뀌면", at=_d(land["한국"].day), src=land["한국"].src))
    for m, d, where in (("US", us, "미국"), ("KR", kr, "한국")):
        if d and d.get("low_ind"):
            n0, k0, t0 = d["low_ind"][0]
            more = " · ".join(f"{n} {t}곳 가운데 {k}곳" for n, k, t in d["low_ind"][1:])
            out.append(fact("templeton", f"low{m}", (HOME, IND, AI, ENERGY, ECO), f"5년 바닥에 몰린 업종({where})", f"{n0} {t0}곳 가운데 {k0}곳", f"{where} 큰 회사 전체로는 {_of(d['low'])}입니다." + (f" 다음은 {more}입니다." if more else ""), "비관이 한 업종에 몰리면 좋은 회사까지 함께 헐값이 된다고 봅니다." if m == "US" else "미움을 통째로 받는 업종 안에서 멀쩡한 회사를 고르는 편이 쉽다고 봅니다.", "기회",
                            f"뉴스가 가리키는 곳보다, 이미 모두가 떠난 {n0}에서 멀쩡한 회사를 찾을 겁니다." if m == "US" else f"{J(n0, '이')} 빠진 까닭이 값인지 장부인지부터 갈라, 장부가 성한 곳만 남길 겁니다.", "이 업종에서 바닥에 있는 곳이 셋에 하나 아래로 줄면", src="우리가 모은 회사 주가", same=f"low{m}"))
    if kr and us and ok(kr.get("per"), us.get("per")):
        out.append(fact("templeton", "per", (RATE, FX, GOV, TRADE), "같은 이익에 매기는 값(PER)", f"한국 {kr['per']:.1f}배 · 미국 {us['per']:.1f}배", f"큰 회사들의 가운데값입니다. 같은 이익이면 한국 주식이 {'%.0f' % ((1 - kr['per'] / us['per']) * 100)}% 쌉니다." if kr["per"] < us["per"] else "큰 회사들의 가운데값입니다.",
                        "나라를 가리지 않고 같은 이익을 더 싸게 파는 곳을 고릅니다.", "기회" if kr["per"] < us["per"] * .8 else "지켜봄", "같은 뉴스라면 이미 싼 값에 팔리는 쪽이 덜 다친다고 볼 겁니다.", "두 나라의 값 차이가 10% 안으로 좁혀지면" if kr["per"] < us["per"] * .9 else "한쪽이 다른 쪽보다 20% 넘게 싸지면", src="우리가 모은 회사 장부"))
    return out


def _dalio(e: dict) -> list[dict]:
    out = []
    g = e["g"]
    four = [(g.get("spy"), "주식"), (g.get("tlt"), "장기 국채"), (g.get("gold"), "금"), (g.get("dbc"), "원자재")]
    if all(s for s, _ in four):
        m3 = {n: s.pct(91) for s, n in four}
        if all(v is not None for v in m3.values()):
            grow, heat = m3["주식"] - m3["장기 국채"], (m3["금"] + m3["원자재"]) / 2 - m3["장기 국채"]
            season = ("성장도 물가도 예상보다 오르는" if grow > 0 and heat > 0 else "물가는 오르는데 성장은 식는" if heat > 0 else "성장은 오르고 물가는 잦아드는" if grow > 0 else "성장도 물가도 식는")
            best = max(m3, key=lambda k: m3[k])
            out.append(fact("dalio", "season", (RATE, ENERGY, ECO, FX), "석 달 동안 네 바구니의 성적", " · ".join(f"{n} {v:+.0f}%" for n, v in m3.items()), f"이 조합은 '{season} 날씨'에 가깝습니다.", "성장과 물가가 예상보다 오르고 내리는 네 가지 날씨로 읽습니다.", "지켜봄",
                            f"지금은 {season} 날씨에 가까우니, {best}만 좇기보다 네 바구니가 모두 있는지 볼 겁니다.", "네 바구니의 순서가 뒤집히면", src=four[0][0].src, at=_d(four[0][0].day)))
    u = e["us"]
    if u:
        was, now = (i / t * 100 for i, t in zip(u["interest"], u["take"]))
        out.append(fact("dalio", "interest", (GOV, RATE), "미국 정부가 걷은 100달러 가운데 이자로 나가는 돈", f"{now:.0f}달러", f"이번 회계연도 {_fy(u)} 걷은 돈과 견준 값입니다. 1년 전 같은 기간에는 {was:.0f}달러였습니다.", "이자가 새 빚을 부르는 고리에 들어섰는지를 봅니다.",
                        "경계" if now > was or now >= 20 else "지켜봄", "이자를 내려고 또 빌리는 구간이 가까워졌으니 한 나라 국채에 몰아 두지 않을 겁니다." if now > was else "이자 부담이 조금 덜어졌으니 급한 고비는 아니라고 볼 겁니다.", f"이 몫이 {was:.0f}달러 아래로 돌아오면" if now > was else f"이 몫이 {was:.0f}달러를 다시 넘으면", at=f"{int(u['at'][5:7])}월까지", src="미국 재무부"))
    y, au = g.get("usdcny"), g.get("gold")
    if y and au and au.pct(365) is not None and y.pct(365) is not None:
        a, c = au.pct(365), y.pct(365)
        out.append(fact("dalio", "gold", (TRADE, FX, ENERGY), "나라끼리 못 믿을 때 가는 곳, 금", f"1년 {a:+.0f}%", f"같은 동안 위안화 값은 달러에 견줘 {abs(c):.1f}% {'떨어졌고' if c > 0 else '올랐고'}, 금은 {_seat(au)}입니다.", "나라 사이의 다툼이 길어지면 돈은 누구의 빚도 아닌 금으로 간다고 봅니다.",
                        "경계" if a >= 15 else "지켜봄", "돈이 이미 금으로 많이 옮겨 갔으니 다툼이 길어질 것에 대비하는 쪽이라고 볼 겁니다." if a >= 15 else "금이 조용하니 시장은 아직 다툼을 크게 걱정하지 않는다고 볼 겁니다.", "금값이 1년 전보다 낮아지면" if a >= 15 else "금값이 1년 전보다 15% 넘게 오르면", _spark(au), _d(au.day), au.src))
    s = g.get("ktrade")
    if s:
        r, d = s.rank(), s.pct(365)
        out.append(fact("dalio", "trade", (ENERGY, TRADE, IND), "수출품 하나로 살 수 있는 수입품의 양(한국)", f"{s.now:.0f}", f"2020년을 100으로 놓은 값입니다. {_seat(s)}이고, 1년 새 {_step(d, '%', 0)}.", "나라도 집안 살림처럼, 파는 값이 사는 값보다 빨리 오를 때 빚이 준다고 봅니다.",
                        "기회" if r >= 70 else "경계" if r <= 30 else "지켜봄", "파는 값이 사는 값을 앞서는 동안에는 나라 살림에 여유가 생긴다고 볼 겁니다." if r >= 50 else "사는 값이 더 빨리 오르는 살림이라 버는 만큼 새어 나간다고 볼 겁니다.", "1년 전보다 낮아지면" if (d or 0) > 0 else "1년 전보다 높아지면", _spark(s), _mon(s), s.src))
    s = g.get("real10")
    if s:
        hi = s.rank()
        out.append(fact("dalio", "real", (RATE, HOME, AI, GOV), "물가를 빼고도 남는 이자(미국 10년)", f"{s.now:.2f}%", f"{_seat(s)} · 석 달 새 {_step(s.diff(91), '%p', 2)}.", "돈을 빌린 쪽과 빌려준 쪽 가운데 누가 유리한 날씨인지 가르는 숫자입니다.",
                        "경계" if hi >= 75 else "지켜봄", "빌린 쪽이 버거운 자리라, 빚으로 산 자산이 먼저 흔들린다고 볼 겁니다." if hi >= 75 else "아직 빌린 쪽이 견딜 만한 자리라고 볼 겁니다.", f"{s.now - .5:.1f}% 아래로 내려오면" if hi >= 75 else f"{s.now + .5:.1f}% 위로 올라서면", _spark(s), _d(s.day), s.src))
    return out


def _templeton2(e: dict) -> list[dict]:
    out = []
    v = e["kr"].get("증권투자(부채)")
    if v and abs(v["v"]) >= 500:
        a, sold = abs(v["v"]) * 1e6, v["v"] < 0
        out.append(fact("templeton", "flow", (FX, TRADE, IND, ECO), f"외국인이 한 달 동안 {'판' if sold else '산'} 한국 주식·채권", _usd(a), f"{_key_mon(v['at'])} 한 달, {'산 것보다 판 것이 이만큼 많았습니다' if sold else '판 것보다 산 것이 이만큼 많았습니다'}.", "모두가 떠나는 곳에 남은 물건을 봅니다.",
                        "기회" if sold else "지켜봄", "떠나는 까닭이 회사가 아니라 환율과 겁이라면, 남겨진 회사들부터 들춰 볼 겁니다." if sold else "모두 들어오는 때에는 새로 사기보다 덜 오른 다른 나라를 볼 겁니다.", "파는 달이 끊기면" if sold else "다시 파는 달로 돌아서면", at=_key_mon(v["at"]), src="한국은행"))
    return out


def _soros2(e: dict) -> list[dict]:
    out = []
    g = e["g"]
    s, p = g.get("khouse"), g.get("kapt")
    if s:
        r, d = s.rank(), s.diff(182)
        real = f" 서울 아파트값은 1년 새 {p.pct(365):+.0f}% 움직였습니다." if p and p.pct(365) is not None else ""
        out.append(fact("soros", "house", (HOME, RATE, GOV), "집값이 오를 거라고 믿는 사람(한국)", f"{s.now:.0f}", f"100보다 크면 오른다는 사람이 더 많다는 뜻입니다. {_seat(s)}이고, 반년 새 {_step(d, '', 0)}.{real}", "믿음이 값을 올리고 오른 값이 다시 믿음을 키우는 고리를 봅니다.",
                        "경계" if r >= 75 or (d or 0) <= -5 else "지켜봄", "믿음이 꺾이기 시작했는데 값은 아직 높으니, 고리가 끊기는 자리로 볼 겁니다." if (d or 0) < 0 else "믿음과 값이 서로를 밀어 올리는 중이라, 대출이 막히는 날을 지켜볼 겁니다.", "100 아래로 내려가면" if s.now >= 100 else "100을 다시 넘으면", _spark(s), _mon(s), s.src))
    return out


def _side(s: ED.S, days: int = 200) -> tuple[float, int]:
    """200일 평균에서 몇 % 떨어져 있나, 같은 쪽에 며칠째 있나(거래일)."""
    v, n = s.v, len(s.v)
    avg = lambda i: statistics.fmean(v[max(0, i - days + 1):i + 1])                # noqa: E731
    gap = (v[-1] / avg(n - 1) - 1) * 100
    k = 0
    while k < 750 and n - 1 - k > days and (v[n - 1 - k] > avg(n - 1 - k)) == (gap > 0):
        k += 1
    return gap, k


def _soros(e: dict) -> list[dict]:
    out = []
    g = e["g"]
    for key, topics, name, up, down, where, loop_up, loop_down in (
            ("usdkrw", (FX, TRADE, RATE, HOME), "원/달러가 걸어온 길", "원화가 약해지는", "원화가 강해지는", "수출 회사의 이익 전망이 뒤늦게 바뀌는 자리를",
             "원화가 약해지면 외국인이 떠나고, 떠난 만큼 원화가 더 약해지는 고리를 봅니다.", "원화가 강해지면 외국인이 들어오고, 들어온 만큼 원화가 더 강해지는 고리를 봅니다."),
            ("sox", (AI, IND), "미국 반도체 주가가 걸어온 길", "오르는", "내리는", "빌린 돈으로 반도체를 산 사람들이 언제 손을 떼는지를",
             "주가가 오르면 투자금이 쉽게 모이고, 그 돈이 다시 주문이 되어 주가를 미는 고리를 봅니다.", "주가가 내리면 빌린 돈부터 갚아야 하고, 갚으려고 팔아 더 내리는 고리를 봅니다."),
            ("wti", (ENERGY, ECO), "유가가 걸어온 길", "오르는", "내리는", "기름값에 기대 빚을 낸 나라와 회사가 어디인지를",
             "더 오르기 전에 사 두려는 사람이 늘어, 그 때문에 값이 또 오르는 고리를 봅니다.", "살림이 급한 산유국이 더 퍼 올려 팔고, 그 때문에 값이 또 내리는 고리를 봅니다."),
            ("usdjpy", (FX, GOV, RATE), "엔화가 걸어온 길", "엔화가 약해지는", "엔화가 강해지는", "싼 엔화를 빌려 다른 나라 자산을 산 돈이 언제 되돌아오는지를",
             "엔화가 싸질수록 빌려서 밖에 투자하는 돈이 늘고, 그 돈이 엔화를 더 싸게 하는 고리를 봅니다.", "엔화가 비싸지면 빌린 엔을 갚으려 해외 자산을 팔고, 그래서 엔이 더 비싸지는 고리를 봅니다.")):
        s = g.get(key)
        if not s or len(s.v) < 460:
            continue
        gap, k = _side(s)
        far = sum(1 for i in range(200, len(s.v), 5) if abs(s.v[i] / statistics.fmean(s.v[i - 199:i + 1]) - 1) * 100 >= abs(gap)) / max(len(range(200, len(s.v), 5)), 1) * 100
        way = up if gap > 0 else down
        tight = far <= 20
        out.append(fact("soros", key, topics, name, f"{s.now:,.{s.nd}f}{s.unit}", f"200일 평균보다 {abs(gap):.0f}% {'위' if gap > 0 else '아래'}이고, {way} 쪽에 {max(round(k / 21), 1)}달째 있습니다. 이만큼 벌어진 날은 지난 {s.years()}년에 {max(far, 1):.0f}%였습니다.",
                        loop_up if gap > 0 else loop_down, "경계" if tight else "지켜봄",
                        f"{way} 흐름이 {'드물게 멀리 왔으니 되돌아올 때를 노리면서' if tight else '이어지는 동안에는 따라가면서'}, {where} 먼저 볼 겁니다.",
                        f"200일 평균({statistics.fmean(s.v[-200:]):,.{s.nd}f}{s.unit})을 {'깨고 내려오면' if gap > 0 else '뚫고 올라서면'}", _spark(s), _d(s.day), s.src))
    y, ky = g.get("us10y"), e.get("ky10")
    fx = g.get("usdkrw")
    if y and ky and fx and fx.pct(365) is not None:
        gap, c = y.now - ky, fx.pct(365)
        odd = gap > 0 and c < 0
        out.append(fact("soros", "gap", (RATE, FX, GOV), "미국과 한국의 10년 금리 차", f"{gap:+.2f}%p", f"미국 {y.now:.2f}%, 한국 {ky:.2f}%입니다. 이자는 미국이 {'더' if gap > 0 else '덜'} 주는데 원화는 1년 새 {abs(c):.1f}% {'강해졌습니다' if c < 0 else '약해졌습니다'}.", "이자와 돈의 흐름이 어긋난 자리에서 기회를 찾습니다.",
                        "경계" if odd else "지켜봄", "이자가 가리키는 쪽과 환율이 거꾸로 가니, 어느 쪽 믿음이 먼저 깨질지 볼 겁니다." if odd else "이자와 환율이 같은 쪽을 가리키니 흐름을 거스르지 않을 겁니다.", "두 나라 금리 차가 1%p 안으로 좁혀지면" if gap > 1 else "두 나라 금리 차가 1%p 넘게 벌어지면", at=_d(y.day), src=f"{y.src} · 한국은행"))
    return out


def _druckenmiller(e: dict) -> list[dict]:
    out = []
    g, us = e["g"], e["in"].get("US")
    s = g.get("liquid")
    d3 = s.diff(91) if s else None
    if d3 is not None:
        out.append(fact("druckenmiller", "liquid", (RATE, GOV, FX, HOME, AI), "시중에 실제로 도는 연준 돈", _usd(s.now), f"연준이 산 채권에서 정부 통장과 다시 맡긴 여윳돈을 뺀 값입니다. 석 달 새 {_usd(abs(d3))} {'늘었습니다' if d3 > 0 else '줄었습니다'}. 1년 새로는 {_usd(abs(s.diff(364) or 0))} {'늘었습니다' if (s.diff(364) or 0) > 0 else '줄었습니다'}.",
                        "시장을 움직이는 것은 이익보다 중앙은행이 푸는 돈이라고 봅니다.", "기회" if d3 > 0 else "경계", "돈이 풀리는 쪽이니 나쁜 뉴스에도 버틸 힘이 있다고 볼 겁니다." if d3 > 0 else "돈이 마르는 쪽이니 좋은 뉴스에도 크게 걸지 않을 겁니다.", "석 달 변화가 " + ("줄어드는" if d3 > 0 else "늘어나는") + " 쪽으로 돌아서면", _spark(s), _d(s.day), s.src))
    s = g.get("km2")
    y1 = s.pct(365) if s else None
    if y1 is not None and (was := s.back(365, 365)) is not None:
        out.append(fact("druckenmiller", "km2", (RATE, HOME, GOV, FX), "한국에 풀린 돈(M2)이 느는 속도", f"1년 새 {y1:+.1f}%", f"1년 전에는 {was:+.1f}%였습니다. 현금과 예금처럼 금방 쓸 수 있는 돈을 모두 더한 값입니다.", "새로 풀린 돈은 가게보다 집과 주식으로 먼저 간다고 봅니다.",
                        "기회" if y1 > was else "경계", "금리를 올린다는 말과 달리 돈은 더 빨리 풀리고 있으니, 집과 주식이 쉽게 꺾이지 않는다고 볼 겁니다." if y1 > was else "풀리는 속도가 느려졌으니 집과 주식에 붙던 힘도 약해진다고 볼 겁니다.", f"느는 속도가 {was:.1f}% {'아래로 내려오면' if y1 > was else '위로 올라서면'}", _spark(s), _mon(s), s.src))
    s = g.get("klead")
    if s:
        n = _run(s)
        out.append(fact("druckenmiller", "lead", (ECO, IND, TRADE), "한국 경기 선행지수", f"{s.now:.1f}", f"100이 보통이고, 몇 달 뒤 경기를 미리 보여 주는 숫자입니다. {abs(n)}달째 {'오르고' if n > 0 else '내리고'} 있고 {_seat(s)}입니다." if n else f"100이 보통이고, 몇 달 뒤 경기를 미리 보여 주는 숫자입니다. {_seat(s)}입니다.", "지금 성적표가 아니라 반년 뒤를 가리키는 숫자부터 봅니다.",
                        "기회" if n > 1 else "경계" if n < -1 else "지켜봄", "방향이 위로 돌아섰으니 경기에 기대는 내기를 늘릴 때라고 볼 겁니다." if n > 1 else "꼭대기에서 꺾이는 모양이라, 좋은 실적이 나오는 지금이 줄일 때라고 볼 겁니다." if n < -1 else "방향이 뚜렷해질 때까지 크게 걸지 않을 겁니다.", "두 달 이어서 방향을 바꾸면", _spark(s), _mon(s), s.src))
    s = g.get("kexp")
    y1 = s.pct(365) if s else None
    if y1 is not None:
        was = s.back(182, 365)
        out.append(fact("druckenmiller", "export", (TRADE, AI, IND, FX), "한국 수출, 1년 전보다", f"{y1:+.0f}%", f"{_mon(s)} {s.now / 1e5:,.0f}억 달러입니다." + (f" 반년 전에는 {was:+.0f}%였습니다." if was is not None else ""), "한 나라의 성적보다, 느는 속도가 빨라지는지 느려지는지를 봅니다.",
                        "지켜봄" if was is None else "기회" if y1 > was else "경계", "아직 속도가 붙고 있으니 관세 소식 하나로 흐름이 꺾였다고 보지는 않을 겁니다." if was is not None and y1 > was else "늘기는 해도 속도가 떨어지고 있으니 좋은 소식의 끝물일 수 있다고 볼 겁니다.", "느는 속도가 " + (f"{was:.0f}% {'아래로 내려오면' if y1 > was else '위로 다시 올라서면'}" if was is not None else "꺾이면"), _spark(s), _mon(s), s.src))
    spy = g.get("spy")
    early = [(g.get("xhb"), "주택 건설"), (g.get("xrt"), "소매점"), (g.get("iyt"), "운송")]
    if spy and all(s for s, _ in early) and spy.pct(91) is not None:
        base, v = spy.pct(91), {n: s.pct(91) for s, n in early}
        win = sum(x > base for x in v.values())
        out.append(fact("druckenmiller", "early", (ECO, HOME, TRADE, RATE), "경기를 먼저 타는 세 업종의 석 달 주가(미국)", " · ".join(f"{n} {x:+.0f}%" for n, x in v.items()), f"같은 동안 시장 전체는 {base:+.0f}%입니다. 셋 가운데 {win}곳이 시장을 앞섰습니다.", "경제 통계보다 이런 회사의 주가가 몇 달 먼저 말한다고 봅니다.",
                        ("경계", "경계", "지켜봄", "기회")[win], ["셋 다 시장보다 뒤처지니 반년 뒤 경기가 식는 쪽에 무게를 둘 겁니다.", "셋 가운데 둘이 뒤처지니 경기에 기대는 내기는 줄일 겁니다.", "둘은 앞서고 하나는 처지니 아직 한쪽으로 기울지 않을 겁니다.", "셋 다 시장을 앞서니 통계가 나빠도 경기가 돌아서는 중이라고 볼 겁니다."][win],
                        "셋 가운데 둘 이상이 시장을 앞서면" if win < 2 else "셋 가운데 둘 이상이 시장보다 처지면", at=_d(spy.day), src=spy.src))
    if us and us.get("flow"):
        (a, x), (b, y_) = us["flow"]
        out.append(fact("druckenmiller", "flow", (AI, IND, ENERGY, TRADE), "석 달 동안 돈이 옮겨 간 길(미국)", f"{a} {x:+.0f}% · {b} {y_:+.0f}%", "업종마다 회사들의 가운데값을 견줘 가장 많이 오른 곳과 내린 곳입니다.", "맞았을 때 크게 거는 사람이라, 돈이 어디로 옮겨 가는지부터 봅니다.", "지켜봄",
                        f"{b}에서 빠진 돈이 {J(a, '으로')} 가고 있으니 그 까닭이 1년 뒤에도 맞을지 따질 겁니다.", "두 업종의 순서가 뒤집히면", src="우리가 모은 회사 주가"))
    a, b = g.get("us10y"), g.get("us3m")
    if a and b:
        s = ED.combine(a, b, lambda p, q: p - q, "", "%p", 2)
        if s:
            was = s.ago(365)
            out.append(fact("druckenmiller", "curve", (RATE, GOV, ECO), "긴 이자와 짧은 이자의 차이(미국 10년 − 석 달)", f"{s.now:+.2f}%p", f"1년 전에는 {was:+.2f}%p였습니다. 0 아래면 시장이 경기가 식을 것으로 본다는 뜻입니다." if was is not None else "0 아래면 시장이 경기가 식을 것으로 본다는 뜻입니다.", "지금이 아니라 1년 반 뒤를 그리려고 이 모양을 봅니다.",
                            "경계" if s.now < 0 else "지켜봄", "짧은 이자가 더 높은 모양이라 돈줄이 조여 있다고 볼 겁니다." if s.now < 0 else "긴 이자가 더 높으니, 경기를 믿어서인지 나랏빚이 걱정돼서인지를 가를 겁니다.", "이 차이가 0 아래로 내려가면" if s.now >= 0 else "이 차이가 0 위로 올라서면", _spark(s), _d(s.day), s.src))
    return out


# ── 4. 비슷한 때를 세기(사이먼스·보글) ───────────────────────────────────
EVENTS = {"us10y": ((RATE, GOV), "미국 10년 금리", "abs"), "usdkrw": ((FX, TRADE), "원/달러 환율", "pct"), "wti": ((ENERGY,), "유가", "pct"), "sox": ((AI, IND), "미국 반도체 주가", "pct"),
          "vix": ((ECO, FX), "공포지수", "pct"), "copper": ((TRADE, ECO, ENERGY), "구리값", "pct"), "xhb": ((HOME, ECO), "미국 주택 건설사 주가", "pct"), "kospi": ((ECO, IND, HOME), "코스피", "pct")}
# 보글이 손대지 않는 까닭 — 소식마다 다르다
STAY = {"us10y": "이 소식에 팔았다가 언제 다시 살지는 아무도 정해 주지 않으니,", "usdkrw": "여러 나라 회사를 나눠 들고 있으면 한 나라 돈값에는 덜 흔들리니,", "wti": "기름값은 다음 달이면 다른 이야기를 할 테니,", "sox": "한 업종이 뛰고 꺾이는 동안에도 나머지 수백 곳은 일하고 있으니,",
        "vix": "이런 날은 앞으로도 여러 번 올 테니,", "copper": "경기가 식는 해에도 장사하는 회사는 늘 있으니,", "xhb": "한 업종의 봄과 겨울은 시장 전체로 보면 작은 물결이니,", "kospi": "지난 몇 달의 승자가 다음 몇 달도 이긴다는 약속은 없으니,"}
# 보글이 이 소식을 읽는 법 — 통째로 들고 있으면 왜 견딜 만한가
WHOLE = {"us10y": "금리는 해마다 방향을 바꾸지만, 회사들이 버는 돈은 그사이에도 쌓인다고 봅니다.", "usdkrw": "환율을 맞히려고 사고팔면 드는 값은 꼭 나가지만, 맞힌 이익은 꼭 들어오지 않는다고 봅니다.",
         "wti": "기름값에 웃는 회사와 우는 회사를 모두 들고 있으면 저절로 섞인다고 봅니다.", "sox": "어느 반도체 회사가 이길지 몰라도, 모두 들고 있으면 이긴 회사도 그 안에 있다고 봅니다.",
         "vix": "마음 편한 날 늘리고 겁나는 날 줄이는 것이, 개인이 돈을 잃는 가장 흔한 길이라고 봅니다.", "copper": "경기를 앞서 안다는 신호를 좇다 보면 사고파는 값만 치르기 쉽다고 봅니다.",
         "xhb": "집 짓는 회사가 쉬는 해에는 다른 회사가 번다고 봅니다. 그래서 고르지 않고 통째로 듭니다.", "kospi": "한 나라가 크게 뛰면 그 나라만 담고 싶어지는데, 그때를 가장 조심할 때로 봅니다."}
# 사이먼스가 세어서 확인해 볼 만한, 시장에 떠도는 말 — 그 값이 올랐을 때와 내렸을 때 (말, 그 말대로면 코스피가 오르나 1 / 내리나 −1, 어떤 때)
TALE = {"us10y": (("금리가 오르면 주식은 내린다", -1, "금리가 오를 때"), ("금리가 내리면 주식은 오른다", 1, "금리가 내릴 때")),
        "usdkrw": (("환율이 오르면 외국인이 떠나 코스피가 내린다", -1, "원화가 약할 때"), ("환율이 내리면 외국인이 돌아와 코스피가 오른다", 1, "원화가 강할 때")),
        "wti": (("기름값이 오르면 한국 회사가 힘들어진다", -1, "기름값이 뛸 때"), ("기름값이 내리면 한국 회사가 편해진다", 1, "기름값이 쌀 때")),
        "sox": (("미국 반도체가 뛰면 한국도 따라 뛴다", 1, "미국 쪽이 뜨거울 때"), ("미국 반도체가 꺾이면 한국도 따라 꺾인다", -1, "미국 쪽이 식을 때")),
        "vix": (("겁이 커진 날이 살 때다", 1, "모두가 겁낼 때"), ("모두가 마음을 놓으면 곧 탈이 난다", -1, "조용할 때")),
        "copper": (("구리가 오르면 경기가 살아난다", 1, "구리가 비쌀 때"), ("구리가 내리면 경기가 식는다", -1, "구리가 쌀 때")),
        "xhb": (("집 짓는 회사가 먼저 오르면 경기가 뒤따른다", 1, "집 짓는 회사가 잘나갈 때"), ("집 짓는 회사가 먼저 꺾이면 경기가 따라 꺾인다", -1, "집 짓는 회사가 처질 때")),
        "kospi": (("많이 오른 뒤에는 쉬어 간다", -1, "크게 오른 다음"), ("많이 내린 뒤에는 튀어 오른다", 1, "크게 내린 다음"))}
QUARTER = 63                  # 석 달(거래일). 같은 사례를 여러 번 세지 않게 사례끼리 이만큼 띄운다


def events(s: ED.S, how: str, back: int = 21) -> dict[str, Any] | None:
    """지금과 비슷했던 때 — 한 달에 이만큼 움직였던 날들, 지금 움직임이 평소만 하면 200일 평균의 같은 쪽에 있던 날들.
    {'hits': 자리들, 'up': 오른(위에 있는) 쪽인가, 'now': 어떤 때인지, 'past': 센 조건}. 문턱은 지금 움직임의 80%."""
    v = s.v
    if len(v) < 1200:
        return None
    move = [None] * back + [(v[i] - v[i - back] if how == "abs" else (v[i] / v[i - back] - 1) * 100) if v[i - back] else None for i in range(back, len(v))]
    got = [m for m in move if m is not None]
    sd, now = statistics.pstdev(got), got[-1]
    say = lambda x: f"{abs(x):.2f}%p" if how == "abs" else f"{abs(x):.0f}%"                # noqa: E731

    def pick(good) -> list[int]:
        out, last = [], -10 ** 9
        for i in range(len(v) - back):
            if i - last >= QUARTER and good(i):
                out.append(i)
                last = i
        return out
    if sd and abs(now) >= sd * .8:
        cut = now * .8
        hits = pick(lambda i: move[i] is not None and (move[i] >= cut if now > 0 else move[i] <= cut))
        if len(hits) >= 6:
            return {"hits": hits, "up": now > 0, "now": f"한 달 새 {say(now)} {'올랐습니다' if now > 0 else '내렸습니다'}", "past": f"한 달에 {say(cut)} 넘게 {'오른' if now > 0 else '내린'} 때"}
    sums, total = [0.0], 0.0
    for x in v:
        total += x
        sums.append(total)
    up = lambda i: v[i] > (sums[i + 1] - sums[i - 199]) / 200                                # noqa: E731
    side = up(len(v) - 1)
    return {"hits": pick(lambda i: i >= 200 and up(i) == side), "up": side, "now": f"200일 평균 {'위' if side else '아래'}에 있습니다", "past": f"200일 평균 {'위' if side else '아래'}에 있던 때"}


def after(s: ED.S, hits: list[int], other: ED.S, ahead: int) -> list[float]:
    """그날들 뒤 ahead 일(달력) 동안 other 가 몇 % 움직였나."""
    import bisect
    out = []
    for i in hits:
        day = dt.date.fromisoformat(s.d[i])
        a = bisect.bisect_right(other.d, day.isoformat()) - 1
        end = (day + dt.timedelta(days=ahead)).isoformat()
        if a < 0 or end > other.d[-1]:
            continue
        b = bisect.bisect_right(other.d, end) - 1
        out.append((other.v[b] / other.v[a] - 1) * 100)
    return out


def _count(e: dict) -> list[dict]:
    """사이먼스 — 비슷한 때 뒤 석 달의 성적. 보글 — 같은 때 사서 1년 둔 사람의 성적."""
    out = []
    g = e["g"]
    ks, sp = g.get("kospi"), g.get("spy")
    if not ks or not sp:
        return out
    usual = after(ks, list(range(0, len(ks.v), QUARTER)), ks, 91)
    base = sum(x > 0 for x in usual) / len(usual) * 100 if usual else None
    for key, (topics, name, how) in EVENTS.items():
        s = g.get(key)
        ev = events(s, how) if s else None
        if not ev:
            continue
        r = after(s, ev["hits"], ks, 91)
        if len(r) >= 6 and base is not None:
            up, mid = sum(x > 0 for x in r), statistics.median(r)
            rate = up / len(r) * 100
            lean = "기회" if rate >= base + 12 and mid > 0 else "경계" if rate <= base - 12 or mid < -2 else "지켜봄"
            tale, sign, when = TALE[key][0 if ev["up"] else 1]
            near, true = abs(rate - base) < 8, (rate > base) == (sign > 0)
            told = (f"{when}{'이' if when.endswith('다음') else ''}라고 해서 코스피가 더 자주 {'오르' if sign > 0 else '내리'}지는 않았습니다" if near else ("조금 그런 편이지만 걸 만큼 뚜렷하지는 않았습니다" if true else "오히려 조금 거꾸로였습니다") if lean == "지켜봄" else
                    f"정말 {when} 더 자주 {'올랐습니다' if sign > 0 else '내렸습니다'}" if true else f"거꾸로, {when} 더 자주 {'내렸습니다' if sign > 0 else '올랐습니다'}")
            same = "아무 때나 산 것과 거기서 거기라" if near else f"아무 때나 산 것보다 조금 {'나은' if rate > base else '못한'} 정도라"
            out.append(fact("simons", key, topics, f"{J(name, '이')} 지금 같을 때, 석 달 뒤 코스피", f"{len(r)}번 가운데 {up}번 오름",
                            f"{J(name, '은')} {ev['now']}. 지난 {s.years()}년에 {ev['past']}를 석 달씩 띄워 셌습니다. 코스피의 가운데값은 {mid:+.1f}%, 아무 때나 세면 오른 비율이 {base:.0f}%입니다.",
                            f"{tale}는 말을 세어서 확인합니다. {told}.", lean, f"{len(r)}번에 {up}번은 {same}, {name} 소식만으로는 걸지 않을 겁니다." if lean == "지켜봄" else
                            f"{len(r)}번에 {up}번이면 아무 때나 산 것보다 {'나으니, ' + name + ' 신호에 작게 여러 번 걸어 볼 겁니다.' if lean == '기회' else '못하니, ' + J(name, '이') + ' 돌아설 때까지 몸집을 줄일 겁니다.'}",
                            f"사례가 {len(r)}번뿐이라, 스무 번 넘게 쌓이면" if len(r) < 20 else f"오른 비율이 {base + 12:.0f}%를 넘거나 {base - 12:.0f}% 아래로 내려가면" if lean == "지켜봄" else f"오른 비율이 아무 때의 {base:.0f}% 가까이로 돌아오면", at=_d(s.day), src=s.src))
        y1 = after(s, ev["hits"], sp, 365)
        if len(y1) >= 6:
            up = sum(x > 0 for x in y1)
            out.append(fact("bogle", key, topics, f"{J(name, '이')} 지금 같을 때, 1년 뒤 미국 시장", f"{len(y1)}번 가운데 {up}번 오름", f"{J(name, '은')} {ev['now']}. 지난 {s.years()}년에 {ev['past']} 미국 시장 전체를 사서 1년 두었다면 가운데값은 {statistics.median(y1):+.0f}%입니다.",
                            WHOLE[key], "지켜봄", f"{STAY[key]} {'통째로 든 채 그대로 둘 겁니다.' if up * 3 >= len(y1) * 2 else '견딜 만큼만 주식에 두라고 할 겁니다.'}", f"1년 뒤 내린 때가 절반을 넘으면(지금은 {len(y1)}번 가운데 {len(y1) - up}번)" if up * 2 >= len(y1) else "1년 뒤 오른 때가 다시 절반을 넘으면", at=_d(s.day), src=s.src, same=f"b_{key}"))
    return out


def _bogle(e: dict) -> list[dict]:
    out = []
    s = e["g"].get("spy")
    if s and s.years() >= 5:
        w = s.window(ED.YEARS)
        day = [b / a - 1 for a, b in zip(w, w[1:])]
        n, fall, best = s.years(), sum(x <= -.02 for x in day), sorted(day, reverse=True)[:10]
        total, miss = (w[-1] / w[0] - 1) * 100, w[-1] / w[0]
        for x in best:
            miss /= 1 + x
        out.append(fact("bogle", "hold", (ECO, TRADE, FX, IND, AI, HOME), f"{n}년 동안 그대로 둔 사람(미국 시장 전체)", f"{total:+.0f}%", f"그사이 하루에 2% 넘게 빠진 날이 {fall}번 있었습니다. 가장 많이 오른 열흘만 놓쳤다면 {(miss - 1) * 100:+.0f}%로 줄어듭니다.", "겁나는 날에 내리면 가장 좋은 날도 함께 놓친다고 봅니다.",
                        "지켜봄", f"무서운 날이 {fall}번이나 있었는데도 그대로 둔 사람이 이겼으니, 이번 뉴스에도 계획을 바꾸지 않을 겁니다.", "뉴스가 아니라 달력으로, 한 해에 한 번만", _spark(s), _d(s.day), s.src))
    o = (e.get("odds") or {}).get("US") or {}
    if ok(o.get("again")) and ok(o.get("win"), o.get("n")) and o["n"]:
        out.append(fact("bogle", "win", (IND, AI, GOV, ENERGY), "지난해 시장을 이긴 종목이 이듬해에도 이긴 비율", f"{o['again']}%", f"미국 큰 회사 {o['n']}곳을 {o['years']:.0f}년 동안 센 값입니다. 처음부터 지금까지 시장을 이긴 곳은 {o['win']}곳뿐입니다.", "동전 던지기와 다르지 않으면 고르는 품과 비용이 아깝다고 봅니다.", "지켜봄",
                        "뉴스에 나온 종목을 고르느니 통째로 사 두는 편이 낫다고 할 겁니다.", "이긴 종목의 절반 넘게 이듬해에도 이기면", src="우리가 모은 회사 주가"))
    return out


MAKERS = (_graham, _buffett, _munger, _munger2, _lynch, _fisher, _klarman, _klarman2, _marks, _marks2, _templeton, _templeton2, _dalio, _soros, _soros2, _druckenmiller, _count, _bogle)


def build(data: dict[str, Any], ins: dict[str, Any] | None, odds: dict | None = None, kr: dict | None = None) -> list[dict]:
    """거시 지표와 시장 안쪽 숫자 → 거장마다의 사실들. 한 사람의 계산이 깨져도 나머지는 나온다.
    odds: 시장을 이긴 종목 수(market_base.odds) · kr: 한국 기준금리·국고채(macro.kr_rates)."""
    import sys
    e = {"g": data.get("g") or {}, "kr": data.get("kr") or {}, "in": ins or {}, "odds": odds, "ky10": (kr or {}).get("y10"), "us": data.get("us") or {}, "worth": data.get("worth") or {}}
    out: list[dict] = []
    for fn in MAKERS:
        try:
            out += fn(e)
        except Exception as exc:  # noqa: BLE001
            print(f"  계기판 {fn.__name__} 를 만들지 못했습니다 — {type(exc).__name__}: {str(exc)[:80]}", file=sys.stderr)
    for f in out:                                       # 월·분기 자료처럼 날짜가 없는 것은 시장 안쪽 숫자를 센 날로
        if not f["at"] and (ins or {}).get("at") and f["src"].startswith(("우리가", "회사")):
            f["at"] = _d(ins["at"])
    return out


def menu(facts: list[dict], log: list[dict]) -> list[dict]:
    """오늘 열 수 있는 계기판 — 사람마다 최근에 연 것(가진 것의 절반까지)은 덮어 둔다. 그래서 같은 사람도 며칠 동안 다른 숫자에서 이야기를 시작한다.
    log 는 오래된 것부터. 하루에 두 번 만드는 날도 있어서 날짜가 아니라 나온 차례로 센다."""
    mine: dict[str, list[str]] = {}
    for f in facts:
        mine.setdefault(f["who"], []).append(f["id"])
    shut: set[str] = set()
    for who, ids in mine.items():
        seen = [x["fact"] for x in reversed(log) if x.get("who") == who and x.get("fact") in ids]
        shut |= set(list(dict.fromkeys(seen))[:len(ids) // 2])
    return [f for f in facts if f["id"] not in shut]
