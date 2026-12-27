"""오늘의 한 종목 — 날마다 다른 회사 하나를 골라, 여러 해 숫자와 최근 기사를 놓고 거장들이 찬성·보류·반대로 맞붙는다.

왜 (2026-12-27 사용자: '같은 내용을 복붙하는 느낌이다')
  예전 '종목을 두고 벌이는 토론'은 13명이 저마다 자기 종목을 한 줄씩 말했다. 고르는 종목이 날마다 같으니 대사도 날마다 같았다
  ("내 기준으론 ○○가 …이니 …이하면 산다" × 13). 이제는 한 회사만 깊게 본다. 45일 안에 다시 다루지 않고, 의견이 가장 갈리는 회사를 먼저 고른다.

순서: choose(어느 회사) → stances(거장마다 찬성/보류/반대와 까닭 — 코드가 계산) → headlines(최근 기사 제목) → 모델이 토론을 쓴다 → validate
  모델이 쓸 수 있는 숫자는 코드가 계산해 넘긴 것과 기사 제목에 있는 것뿐이다. 모델을 못 쓰면 계산한 까닭만으로 토론을 만든다(fallback).
"""
from __future__ import annotations

import datetime as dt
import html
import json
import re
import sys
from typing import Any

import investor_rules as R
import lens_charts
import master_lens as L
from company_facts import implied_growth, known, ok, quarter_name, year_name

E = html.escape
REST_DAYS = 45                # 한 번 다룬 회사는 이만큼 쉰다
KEEP_LOG = 120
STANCE = {"pro": "찬성", "wait": "보류", "con": "반대"}
CSS = {"pro": "good", "wait": "mid", "con": "bad"}
_NUM = re.compile(r"\d[\d,]*\.?\d*")
_BAN = re.compile(r"목표\s?주가|목표가|(?:매수|매도)\s?(?:하세요|하십시오|추천|적기|타이밍)|사세요|파세요|사십시오|파십시오|사라[.!]|팔아라|무조건|확실히 오릅|반드시 오릅")
_STAGE = re.compile(r"허허|껄껄|\(웃음\)|하하")


# ── 1. 어느 회사를 볼까 ────────────────────────────────────────────────────
def stance(pid: str, r: dict, f: dict, lctx: dict, ctx: dict) -> dict[str, Any] | None:
    """거장 한 명의 태도와 까닭 — 1년 기준(investor_rules)과 여러 해 기준(master_lens)을 함께 본다."""
    raw = L.analyze(pid, f, lctx)
    if not raw or not raw["pool"]:
        return None
    first, why = R.verdict(pid, r, ctx)
    hard = max((x["sal"] for x in raw["pool"] if x["tone"] == "bad"), default=0)
    s = "pro" if first and raw["gate"] else "wait" if (first or raw["gate"]) and hard < 85 else "con"
    c = L.compose(raw, take=4, want="good" if s == "pro" else "bad")
    return {"pid": pid, "s": s, "head": c["head"], "facts": [x["t"] for x in c["read"]], "rule": "" if first else why, "chart": c["chart"]}


def stances(r: dict, f: dict, lctx: dict, ctx: dict) -> list[dict[str, Any]]:
    vctx = dict(ctx)
    out = [s for pid in L.LENS if (s := stance(pid, r, f, lctx, vctx))]
    order = {"pro": 0, "wait": 1, "con": 2}
    return sorted(out, key=lambda s: order[s["s"]])


def with_issues(ss: list[dict[str, Any]], issues: list[dict] | None) -> list[dict[str, Any]]:
    """숫자로는 찬성이어도 그 거장이 최근 이슈로 보류하는 회사면 보류로 — 거장별 카드와 같은 판단을 쓴다.
    2026-12-27: 카드에서는 버핏·피셔가 엔비디아를 이슈로 보류했는데 같은 날 '오늘의 한 종목'에서는 둘 다 찬성이었다."""
    out = []
    for s in ss:
        v = R.issue_view(s["pid"], issues) if issues and s["s"] == "pro" else None
        if v and v["act"] == "hold":
            what = str(v["top"].get("text") or v["top"].get("title") or "").rstrip(". ")
            s = {**s, "s": "wait", "head": f"숫자는 통과했지만 이슈로 보류 — {what}", "facts": s["facts"][:3] + [f"숫자는 통과했지만 최근 이슈 때문에 이번에는 보류합니다: {what}."]}
        out.append(s)
    order = {"pro": 0, "wait": 1, "con": 2}
    return sorted(out, key=lambda s: order[s["s"]])


def choose(rows: dict[str, list[dict]], facts: dict[str, dict], lctx: dict, ctx: dict, picks: dict, misses: dict, log: list[dict], today: dt.date) -> tuple[str, dict, list[dict]] | None:
    """의견이 가장 갈리는 회사 — 시가총액 상위와 오늘 거장들이 고르거나 떨어뜨린 회사 가운데서. 어제와 다른 나라를 먼저 본다."""
    base = lambda n: str(n).split(" (")[0]                                  # noqa: E731 — 알파벳 A·C 주는 같은 회사다
    rest = {x["t"] for x in log if (today - dt.date.fromisoformat(x["date"])).days < REST_DAYS}
    last = log[-1]["m"] if log else ""
    same = {base(r["name"]) for rs in rows.values() for r in rs if r["t"] in rest}
    best = None
    for m in ("KR", "US"):
        by = {r["t"]: r for r in rows[m]}
        big = sorted(rows[m], key=lambda r: -(r.get("mcap") or 0))
        near = {x["t"] for ps in picks[m].values() for x in ps} | {x["t"] for ps in misses[m].values() for x in ps}
        for t in dict.fromkeys([r["t"] for r in big[:15]] + sorted(near)):
            r, f = by.get(t), facts.get(t)
            if not r or not f or t in rest or base(r["name"]) in same or f.get("n", 0) < 3 or not f.get("px"):
                continue
            ss = stances(r, f, lctx[m], ctx[m])
            pro, con = sum(1 for s in ss if s["s"] == "pro"), sum(1 for s in ss if s["s"] == "con")
            if len(ss) < 7 or not con:
                continue
            rank = next(i for i, b in enumerate(big) if b["t"] == t)
            move = min(abs(f.get("m12") or 0), 120) / 12
            # 의견이 갈릴수록, 이름을 아는 큰 회사일수록, 주가가 크게 움직였을수록 먼저
            pts = min(pro, con, 3) * 10 + min(pro, 1) * 10 + (38 if rank < 5 else 28 if rank < 10 else 18 if rank < 20 else 8 if rank < 40 else 0) + move + (14 if m != last else 0)
            if best is None or pts > best[0]:
                best = (pts, m, r, ss)
    return best and (best[1], best[2], best[3])


# ── 2. 자료 ───────────────────────────────────────────────────────────────
def ko_name(t: str, name: str) -> str:
    """미국 회사는 한국어 이름을 앞에 — 엔비디아(Nvidia)."""
    from stock_issues import KO_ALIAS, clean_name
    ko = KO_ALIAS.get(t)
    return f"{ko}({clean_name(name)})" if ko and ko != name else name


def table(f: dict) -> list[dict[str, str]]:
    """해마다 한 줄 — 모델에 넘기는 표이자 화면의 표."""
    m, out = f["mkt"], []
    rows = [(year_name(d), f["rev"][i], f["op"][i], f["opm"][i], f["ni"][i], f["roe"][i], f["fcf"][i]) for i, d in enumerate(f["days"])]
    if f["t_end"] != f["days"][-1]:
        rows.append(("최근 1년", f["t_rev"], f["t_op"], f["t_opm"], f["t_ni"], f["t_roe"], None))
    for name, rev, op, opm, ni, roe, fcf in rows:
        out.append({"때": name, "매출": L.amt(rev, m), "영업이익": L.amt(op, m), "영업이익률": L.p_(opm), "순이익": L.amt(ni, m), "ROE": L.p_(roe), "남은 현금": L.amt(fcf, m)})
    return out


def quarters(f: dict) -> list[str]:
    use = f["qop"] if len(known(f["qop"])) >= 3 else f["qni"]
    return [f"{quarter_name(d)} {L.amt(v, f['mkt'])}" for d, v in zip(f["q"], use) if ok(v)]


def price_line(f: dict) -> str:
    hi, lo = f["hi5"], f["lo5"]
    part = [f"지금 {L.price(f['price'], f['mkt'])}", f"1년 {L.p_(f['m12'], 0, True)}" if ok(f.get("m12")) else "", f"최근 석 달 {L.p_(f['m3'], 0, True)}" if ok(f.get("m3")) else "",
            f"5년 고점({hi[1][:4]}년 {int(hi[1][5:])}월 {L.price(hi[0], f['mkt'])})보다 {L.p_(f['dd5'], 0, True)}", f"5년 저점 {L.price(lo[0], f['mkt'])}({lo[1][:4]}년 {int(lo[1][5:])}월)"]
    return " · ".join(p for p in part if p)


def headlines(t: str, name: str, m: str, today: dt.date, fetch=None, limit: int = 14) -> list[dict]:
    """최근 두 주 기사 제목 — 숫자가 왜 움직였는지 짚을 때 쓴다. 이 사이트 리포트도 함께 본다."""
    import stock_issues as S
    fetch = fetch or S._gnews
    jobs = [(f'"{name}" 실적', "ko"), (f'"{name}" 주가 전망', "ko")] if m == "KR" else (
        [(f'"{S.clean_name(name)}" earnings', "en"), (f'"{S.clean_name(name)}" stock analyst', "en")] + ([(f"{S.KO_ALIAS[t]} 실적", "ko")] if t in S.KO_ALIAS else []))
    got: list[dict] = []
    for q, lang in jobs:
        try:
            got += fetch(q, lang)
        except Exception as exc:  # noqa: BLE001 — 기사를 못 받아도 토론은 숫자로 한다
            print(f"  오늘의 한 종목 — 기사 검색 실패({type(exc).__name__})", file=sys.stderr)
    since = (today - dt.timedelta(days=S.DAYS)).isoformat()
    for rp in S._reports(today):
        if S.about(t, name, m, str(rp.get("title", ""))):
            got.append({"title": str(rp["title"]), "url": f"../news/{rp.get('url', '')}", "source": "이 사이트 리포트", "date": str(rp.get("date", "")), "kind": "report"})
    out, seen = [], set()
    for x in sorted(got, key=lambda x: (x.get("kind") == "report", x["date"]), reverse=True):
        key = re.sub(r"\W+", "", x["title"].lower())[:26]
        if key in seen or x["date"] < since or not S.about(t, name, m, x["title"]) or S.is_noise(x["title"]) or _BAN.search(x["title"]):
            continue
        seen.add(key)
        out.append(x)
    return out[:limit]


def what_if(f: dict, ctx: dict) -> dict[str, Any] | None:
    """만약에 — 이익이 이렇게 되고 보통 값(PER)을 받으면 지금 주가에서 몇 % 인가. 예측이 아니라 산수다.
    의견이 갈리는 까닭은 대개 '지금 이익이 보통 해의 이익인가'라서, 이익만 바꿔 가며 같은 배수를 곱해 본다.
    보통 값은 시장의 가운데값. 은행·보험처럼 업종 전체가 낮게 거래되면 그 업종의 가운데값을 쓴다(더 낮은 쪽)."""
    per, m = f.get("core_per"), ctx.get("median_per")
    if not ok(per, m) or not 0 < per < 150:
        return None
    mine = ((ctx.get("peers") or {}).get(f.get("industry") or "") or {}).get(f.get("mkt")) or {}
    of = "시장"
    if mine.get("n", 0) >= 4 and mine["med"] < m:
        m, of = mine["med"], "같은 업종"
    m, n = min(max(m, 5.0), 30.0), len(f["days"])
    avg, low, peak = f.get("avg_per"), f.get("min_per"), f.get("peak") or 1
    rows: list[dict[str, Any]] = [{"k": "이익 그대로", "if": "지금 이익이 그대로 이어지면", "v": m / per}]
    g = f.get("ni_cagr")
    if ok(g) and 6 < g < 40 and f.get("span", 0) >= 2.5 and peak < 1.6:              # 한 해에 몇 배로 뛴 이익은 '속도'가 아니다
        rows.append({"k": f"해마다 {g / 2:.0f}%↑", "if": f"이익이 지난 {n}년의 절반 속도(해마다 {g / 2:.0f}%)로 3년 더 늘면", "v": m / per * (1 + g / 200) ** 3})
    if ok(avg) and avg > 0 and abs(avg / per - 1) > .15:
        rows.append({"k": f"{n}년 평균", "if": f"이익이 지난 {n}년 평균으로 돌아가면", "v": m / avg})
    if ok(low) and low > per * 1.15 and abs(low / (avg or 1) - 1) > .15:
        rows.append({"k": "나빴던 해", "if": f"가장 나빴던 {year_name(f['min_day'])}만큼만 벌면", "v": m / low})
    if len(rows) < 2:
        return None
    for x in rows:
        x["v"] = round((x["v"] - 1) * 100)
    share = per / m * 100                                             # 이 값이 맞으려면 앞으로 꾸준히 벌어야 하는 이익 ÷ 지금 이익
    mean = (f"지금 주가는 앞으로의 이익이 지금의 {share:.0f}%쯤으로 내려앉는다고 보는 값입니다." if share < 92 else f"지금 주가는 앞으로 이익이 지금의 {share / 100:.1f}배로 늘어난다고 보는 값입니다." if share >= 200 else f"지금 주가는 앞으로 이익이 지금보다 {share - 100:.0f}%쯤 더 늘어난다고 보는 값입니다." if share > 108 else
            "지금 주가는 지금 이익이 그대로 이어진다고 보는 값입니다.")
    need = implied_growth(per)
    nine = "" if not ok(need) else (f"이 값에 사서 해마다 9%를 벌려면 이익이 10년 동안 해마다 {need:.0f}%씩 늘어야 합니다." if need >= .5 else "이 값이면 이익이 10년 동안 제자리여도 해마다 9%를 버는 셈이 나옵니다.") + " 10년 뒤 이익의 15배에 판다고 놓은 계산입니다."
    return {"m": round(m, 1), "of": of, "rows": rows, "mean": mean, "need": nine}


def payload(m: str, r: dict, f: dict, ss: list[dict], prof: dict | None, news: list[dict], ctx: dict) -> dict[str, Any]:
    prof = prof or {}
    return {
        "회사": ko_name(r["t"], r["name"]), "나라": "한국" if m == "KR" else "미국", "하는 일": prof.get("what") or "", "시장에서의 자리": prof.get("position") or "", "강점": prof.get("moat") or "",
        "시가총액": L.amt(f["mcap"], m), "주가": price_line(f), "PER": L.x_(f.get("core_per")), "시장 보통 PER": L.x_(ctx.get("median_per")), "PBR": L.x_(f.get("pbr")),
        "해마다": table(f), "분기 영업이익": quarters(f), **({"최근 분기 영업이익, 1년 전 같은 분기보다": L.p_(f["qop_y"], 0, True)} if ok(f.get("qop_y")) and len(known(f["qop"])) >= 3 else {}),
        "만약에(예측이 아니라 산수)": [f"{x['if']} 지금 주가에서 {x['v']:+.0f}% — {w['of']} 보통 PER {w['m']:.1f}배를 받는다고 놓음" for x in w["rows"]] + [w["mean"], w["need"]] if (w := what_if(f, ctx)) else [],
        "거장": [{"id": s["pid"], "이름": R.BY_ID[s["pid"]]["short"], "묻는 것": L.METHOD[s["pid"]]["q"], "태도": STANCE[s["s"]], "계산한 사실": s["facts"] + ([f"1년 기준: {s['rule']}"] if s["rule"] else [])} for s in ss],
        "기사": [f"{i}. ({x['date'][5:].replace('-', '/')} {x['source']}) {x['title']}" for i, x in enumerate(news, 1)],
    }


# 물음에 보여 주는 좋은 줄 — 답이 이 문장을 베끼면 버린다
GOOD = "이익이 1년 새 두 배가 된 것은 맞지만, 늘어난 몫은 거의 값을 올려서 나왔습니다. 값은 옆 회사가 먼저 내리면 그날로 돌아갑니다. 내년에도 이 이익이 남으려면 팔린 개수가 늘어야 하는데 재고가 먼저 늘고 있으니, 저는 물러서 있겠습니다."


def prompt_for(p: dict[str, Any]) -> str:
    from news_debate import EASY_WORDS
    return (
        "너는 투자 토론을 글로 옮기는 편집자다. 아래 자료만 근거로, 투자 거장들이 한 회사를 두고 벌이는 가상 토론을 한국어로 써라. "
        "숫자를 늘어놓는 글이 아니라, 같은 숫자를 서로 다르게 읽는 까닭이 드러나는 글이다.\n\n"
        "[쓸 것]\n"
        "- title: 이 회사의 핵심 쟁점을 담은 제목 28자 이내(회사 이름은 빼고, 이 회사에만 맞는 말로)\n"
        "- lead: 이 회사에 무슨 일이 있었는지 2~3문장, 200자 이내. '해마다'와 '주가'의 흐름을 이야기로 잇는다. 까닭은 '기사'에 적힌 것만 쓴다(없으면 까닭을 말하지 않는다).\n"
        "- rounds: 쟁점 3개. 쟁점마다 q(물음 한 문장, 40자 이내)와 lines 2~3개. 쟁점끼리 겹치지 않는다. 예: 이 이익이 계속되나 / 값에 무엇이 담겼나 / 틀렸을 때 얼마나 다치나. 이 회사 사정에 맞는 물음으로 바꾼다. "
        "q 는 아래 줄들이 실제로 답하는 물음이어야 한다. '만약에'가 있으면 쟁점 하나는 그 숫자로, 생각이 틀렸을 때 얼마나 다치는지를 다룬다.\n"
        "- lines: who(거장 id), to(맞받아치는 상대 id, 첫 사람은 null), text(2~3문장, 70~190자)\n"
        "- crux: 의견이 갈리는 진짜 까닭 1~2문장, 120자 이내. 이 회사에만 맞는 말로 쓴다 — 어느 회사에나 붙는 '일시적 호황인가 구조적 성장인가'로 끝내지 않고, 무엇이 어떻게 될지를 다르게 보는지를 적는다\n"
        "- watch: 앞으로 답을 알려 줄 숫자 2~3개. what(무엇을 볼지 — 지금 값을 함께, 60자 이내), then(어떻게 되면 누구 말이 맞는지, 80자 이내)\n"
        "- easy: 이 토론을 처음 보는 사람에게 생활 속 비유로 한두 문장, 90자 이내\n\n"
        "[토론 쓰는 법]\n"
        "· 태도(찬성/보류/반대)를 바꾸지 않는다. 찬성과 반대가 쟁점마다 맞붙는다. 모두 6~9줄, 거장은 5명 이상 나온다. 한 사람이 세 번 넘게 말하지 않는다.\n"
        "· 줄마다 그 사람의 '계산한 사실'(또는 '만약에')에 있는 숫자를 하나나 둘 쓴다. 숫자만 읊고 끝내지 않는다 — 숫자 → 그 숫자가 뜻하는 것 → 그 생각이 맞으려면 앞으로 무엇이 참이어야 하는지 → 결론으로 잇는다. 남의 사실을 자기 계산처럼 말하지 않는다.\n"
        "· to 가 있으면 상대가 바로 앞에서 든 숫자나 전제를 콕 집어, 왜 그렇게 읽으면 안 되는지부터 말한다. 제 숫자만 따로 읊으면 맞받은 것이 아니다. '당신 말도 맞지만' 같은 빈말로 시작하지 않는다.\n"
        "· 원칙을 설명하지 말고 원칙으로 판단한다. '나는 안전마진을 중시한다'가 아니라 이 회사의 어떤 숫자 때문에 사거나 물러서는지 말한다.\n"
        "· title 을 뺀 모든 글은 존댓말('합니다'·'지요')로 쓴다. lead 도 '흔들렸다'가 아니라 '흔들렸습니다'다. 웃음소리, 감탄사, 유행어, 따옴표 인용은 쓰지 않는다. 처음 보는 사람도 알게, PEG·ROIC 같은 말은 '성장률에 견준 값'처럼 풀어 쓴다.\n"
        "· 계산한 사실의 문장을 그대로 베끼지 않는다. 같은 표현을 두 줄에서 되풀이하지 않는다.\n"
        f"· 좋은 줄(라면 회사를 두고 맞받을 때): '{GOOD}' "
        "— 상대의 숫자를 받아 까닭을 대고, 앞으로 무엇이 참이어야 하는지로 맺는다. 짜임만 배우고 이 문장은 쓰지 않는다.\n"
        "· '신중해야 합니다', '지켜볼 필요가 있습니다', '주목할 만합니다'처럼 무엇을 볼지 말하지 않는 말로 맺지 않는다.\n"
        + EASY_WORDS + "\n"
        "[지킬 것]\n"
        "· 숫자는 자료에 적힌 값만, 단위까지 그대로 쓴다. 새로 계산하거나 전망치를 만들지 않는다. 방향(늘었다/줄었다, 높다/낮다)을 바꾸지 않는다.\n"
        "· 분기 이익이 앞 분기보다 줄었다고 나빠졌다고 말하지 않는다. 연말이나 여름처럼 철을 타는 회사가 많으니 1년 전 같은 분기와 견준 값으로 말한다.\n"
        "· 기사 제목에 있는 일은 사실로만 짧게 쓰고 뜻을 부풀리지 않는다. 자료에 없는 제품·고객·사건을 지어내지 않는다.\n"
        "· '사라·팔아라' 같은 매매 지시, 목표주가, 정치인 이름은 쓰지 않는다. 실제 발언처럼 꾸미지 않는다.\n\n"
        '출력: {"title": "…", "lead": "…", "rounds": [{"q": "…", "lines": [{"who": "marks", "to": null, "text": "…"}]}], "crux": "…", '
        '"watch": [{"what": "…", "then": "…"}], "easy": "…"} JSON 하나만.\n\n자료:\n' + json.dumps(p, ensure_ascii=False, indent=1))


# ── 3. 거르기 ─────────────────────────────────────────────────────────────
def _nums(s: str) -> set[str]:
    out = set()
    for n in _NUM.findall(s or ""):
        n = n.replace(",", "").rstrip(".")
        if n:
            out |= {n, n.rstrip("0").rstrip(".") if "." in n else str(int(n))}
    return out


def _bad(text: Any, limit: int, nums: set[str]) -> str:
    """쓰면 안 되는 까닭(괜찮으면 빈 글)."""
    t = str(text or "").strip()
    if not t:
        return "빈칸"
    if len(t) > limit:
        return f"너무 김({len(t)}자)"
    if _BAN.search(t):
        return "매매 지시"
    if _STAGE.search(t):
        return "웃음소리"
    if (x := _nums(t) - nums):
        return f"자료에 없는 숫자({', '.join(sorted(x)[:3])})"
    return ""


_FLIP = {"pro": re.compile(r"(?:저는|내 기준으로는?|제 기준으로는?)[^.]{0,24}(?:사지 않|지나치|물러섭|반대)"), "con": re.compile(r"(?:저는|제 기준으로는?)[^.]{0,24}(?:사겠|담겠|찬성)")}


def _polite(s: Any) -> str:
    """존댓말로, 딱딱한 말은 쉬운 말로."""
    from news_debate import _plain, _polite as polite
    return _plain(polite(s))


def validate(raw: Any, p: dict[str, Any], ss: list[dict]) -> tuple[dict[str, Any] | None, list[str]]:
    """모델이 쓴 토론에서 자료 밖 숫자·매매 지시·태도가 뒤집힌 줄을 버린다. 쟁점 둘·네 줄·네 명을 못 채우면 None."""
    drop: list[str] = []
    if not isinstance(raw, dict):
        return None, ["답이 JSON 객체가 아님"]
    nums = _nums(json.dumps(p, ensure_ascii=False)) | {"1", "2", "3"}
    who = {s["pid"]: s["s"] for s in ss}
    rounds, seen = [], []
    for rd in raw.get("rounds") if isinstance(raw.get("rounds"), list) else []:
        if not isinstance(rd, dict) or _bad(rd.get("q"), 60, nums):
            drop.append(f"쟁점: {str((rd or {}).get('q') if isinstance(rd, dict) else rd)[:40]}")
            continue
        lines = []
        for ln in rd.get("lines") if isinstance(rd.get("lines"), list) else []:
            if not isinstance(ln, dict) or ln.get("who") not in who:
                continue
            t = _polite(ln.get("text"))
            why = _bad(t, 240, nums) or ("너무 짧음" if len(t) < 40 else "") or ("태도가 뒤집힘" if (rx := _FLIP.get(who[ln["who"]])) and rx.search(t) else "")
            if not why and any(_same(t, o) for o in seen):
                why = "앞줄과 거의 같은 말"
            if not why and _same(t, GOOD, .4):
                why = "예문을 베낌"
            if why:
                drop.append(f"{ln['who']}: {why} — {t[:50]}")
                continue
            seen.append(t)
            to = ln.get("to")
            lines.append({"who": ln["who"], "to": to if to in who and to != ln["who"] and any(x["who"] == to for x in lines) else None, "text": t})
        if len(lines) >= 2:
            rounds.append({"q": str(rd["q"]).strip(), "lines": lines})
        elif lines:
            drop.append(f"맞붙을 상대가 없는 쟁점: {str(rd['q'])[:40]}")
    speakers = {ln["who"] for rd in rounds for ln in rd["lines"]}
    out: dict[str, Any] = {"rounds": rounds[:3]}
    for k, lim in (("title", 44), ("lead", 280), ("crux", 180), ("easy", 130)):
        t = str(raw.get(k) or "").strip() if k == "title" else _polite(raw.get(k))
        why = _bad(t, lim, nums)
        out[k] = "" if why else t
        if why:
            drop.append(f"{k}: {why}")
    out["watch"] = [{"what": str(w["what"]).strip(), "then": _polite(w["then"])} for w in (raw.get("watch") if isinstance(raw.get("watch"), list) else [])
                    if isinstance(w, dict) and not _bad(w.get("what"), 90, nums) and not _bad(w.get("then"), 130, nums)][:3]
    good = len(rounds) >= 2 and sum(len(r["lines"]) for r in rounds) >= 4 and len(speakers) >= 4 and out["title"] and out["lead"]
    return (out if good else None), drop


def check_prompt(talk: dict[str, Any], p: dict[str, Any]) -> str:
    """쓴 토론을 자료와 한 줄씩 맞대어 보게 한다 — 숫자가 자료에 있어도 뜻을 거꾸로 읽거나 물음과 따로 노는 줄이 있다."""
    rows, n = [], 0
    for rd in talk["rounds"]:
        rows.append(f"쟁점: {rd['q']}")
        for ln in rd["lines"]:
            n += 1
            rows.append(f"[{n}] {R.BY_ID[ln['who']]['short']}" + (f" → {R.BY_ID[ln['to']]['short']}에게" if ln.get("to") else "") + f": {ln['text']}")
    return ("너는 토론 원고를 검토하는 편집자다. 아래 줄마다 자료와 맞대어 보고, 고쳐야 할 줄만 골라라.\n"
            "- 숫자를 거꾸로 읽었다(낮은 값을 비싸다고, 늘어난 것을 줄었다고 하는 식) 또는 다른 것의 숫자로 썼다\n"
            "- 쟁점의 물음에 답하지 않고 다른 이야기를 한다\n"
            "- 상대가 하지 않은 말을 한 것처럼 받았다\n"
            "- 자료의 태도(찬성/보류/반대)와 결론이 반대다\n"
            "표현이 서툴거나 짧은 것은 고칠 까닭이 아니다. 의견의 옳고 그름도 따지지 않는다.\n"
            "뜻은 맞는데 없는 말이나 엉뚱한 낱말, 틀린 글자가 든 줄은 bad 가 아니라 fix 에 바로잡은 줄 전체를 적는다('높은 번식력'→'높은 수익력'). 낱말만 바꾸고 숫자와 나머지는 그대로 둔다.\n"
            '출력: {"bad": [{"n": 3, "why": "한 문장"}], "fix": [{"n": 1, "text": "바로잡은 줄"}]} JSON 하나만. 없으면 {"bad": [], "fix": []}.\n\n토론:\n' + "\n".join(rows) + "\n\n자료:\n" + json.dumps(p, ensure_ascii=False))


def drop_lines(talk: dict[str, Any], raw: Any) -> tuple[dict[str, Any] | None, list[str]]:
    """검토에서 걸린 줄을 빼고, 낱말을 바로잡아 준 줄은 바꾼다. 검토를 못 했으면(답이 없거나 깨짐) 그대로 둔다 — 숫자는 앞에서 이미 확인했다."""
    from news_debate import _mended
    fix = {x["n"]: x.get("text") for x in (raw.get("fix") if isinstance(raw, dict) and isinstance(raw.get("fix"), list) else []) if isinstance(x, dict) and isinstance(x.get("n"), int)}
    marks = {x["n"]: str(x.get("why") or "")[:80] for x in (raw.get("bad") if isinstance(raw, dict) and isinstance(raw.get("bad"), list) else []) if isinstance(x, dict) and isinstance(x.get("n"), int)}
    if not marks and not fix:
        return talk, []
    n, rounds, drop = 0, [], []
    for rd in talk["rounds"]:
        keep = []
        for ln in rd["lines"]:
            n += 1
            if n in marks:
                drop.append(f"{ln['who']}: {marks[n]} — {ln['text'][:40]}")
            else:
                keep.append({**ln, "text": _mended(ln["text"], fix.get(n)), "to": ln["to"] if any(x["who"] == ln.get("to") for x in keep) else None})
        if len(keep) >= 2:
            rounds.append({**rd, "lines": keep})
    good = len(rounds) >= 2 and sum(len(r["lines"]) for r in rounds) >= 4
    return ({**talk, "rounds": rounds} if good else None), drop


def _same(a: str, b: str, share: float = .65) -> bool:
    """두 문장이 거의 같은가 — 세 글자 조각이 65%(share) 넘게 겹친다."""
    g = lambda s: {s[i:i + 3] for i in range(len(s) - 2)}                    # noqa: E731
    x, y = g(re.sub(r"\s+", "", a)), g(re.sub(r"\s+", "", b))
    return bool(x and y) and len(x & y) / min(len(x), len(y)) > share


# ── 4. 모델 없이 ──────────────────────────────────────────────────────────
def fallback(r: dict, f: dict, ss: list[dict]) -> dict[str, Any]:
    """계산한 까닭만으로 만든 토론 — 찬성(없으면 보류) 한 명과 반대 한 명이 쟁점마다 맞선다."""
    m = f["mkt"]
    plus = [s for s in ss if s["s"] == "pro"] or [s for s in ss if s["s"] == "wait"]
    minus = [s for s in ss if s["s"] == "con"]
    minus.sort(key=lambda s: ("munger", "graham", "buffett", "lynch", "marks", "klarman", "fisher", "templeton", "druckenmiller", "soros", "simons").index(s["pid"]))
    rounds = []
    for i, (a, b) in enumerate(zip(plus * 3, minus[:3])):
        if len(plus) <= i and i >= 2:
            break
        fa = a["facts"][min(i // max(len(plus), 1), len(a["facts"]) - 1)]
        rounds.append({"q": L.METHOD[b["pid"]]["q"], "lines": [{"who": a["pid"], "to": None, "text": fa}, {"who": b["pid"], "to": a["pid"], "text": b["facts"][0]}]})
    first, last = f["days"][0], f["t_end"]
    lead = (f"{year_name(first)}부터 지금까지 매출은 {L.amt(f['rev'][0], m)}에서 {L.amt(f['t_rev'], m)}으로, 순이익은 {L.amt(f['ni'][0], m)}에서 {L.amt(f['t_ni'], m)}으로 바뀌었습니다. "
            f"주가는 1년 전보다 {L.p_(f.get('m12'), 0, True)}, 5년 고점보다 {L.p_(f['dd5'], 0, True)}입니다.")
    n = {k: sum(1 for s in ss if s["s"] == k) for k in STANCE}
    return {"title": f"찬성 {n['pro']} · 보류 {n['wait']} · 반대 {n['con']}", "lead": L.fix(lead), "rounds": rounds, "crux": "", "watch": [], "easy": ""}


def ask(prompt: str) -> Any:
    from news_debate import ask_model
    return ask_model(prompt)


def build(rows: dict, facts: dict, lctx: dict, ctx: dict, picks: dict, misses: dict, profiles: dict, prev: dict, today: dt.date, ask_fn=ask, news_fn=headlines, only: str = "", issues: dict[str, list[dict]] | None = None) -> dict[str, Any]:
    """오늘의 한 종목. 새로 만들지 못하면 어제 것을 그대로 돌려준다."""
    log = [x for x in (prev.get("dive_log") or []) if isinstance(x, dict) and x.get("date") and x.get("t")]
    done = prev.get("dive") or {}
    if done.get("date") == today.isoformat() and done.get("by") == "ai" and not only:
        return {"dive": done, "dive_log": log}                    # 오늘 이미 만들었다(장 마감 뒤 다시 돌린 실행)
    kept, log = log, [x for x in log if x["date"] != today.isoformat()]
    if only:
        got = next(((m, r, stances(r, facts[r["t"]], lctx[m], ctx[m])) for m in rows for r in rows[m] if r["t"] == only), None)
    else:
        got = choose(rows, facts, lctx, ctx, picks, misses, log, today)
    if not got:                                                   # 고를 회사가 없으면(자료를 못 받은 날) 앞서 만든 것과 기록을 함께 둔다
        return {"dive": done, "dive_log": kept}
    m, r, ss = got
    ss = with_issues(ss, (issues or {}).get(r["t"]))
    f = facts[r["t"]]
    prof = profiles.get(r["t"])
    if not prof:
        try:
            import company_profiles
            prof = company_profiles.profiles([r], today)[0].get(r["t"])
        except Exception as exc:  # noqa: BLE001
            print(f"  오늘의 한 종목 — 회사 소개 실패({type(exc).__name__})", file=sys.stderr)
    news = news_fn(r["t"], r["name"], m, today)
    p = payload(m, r, f, ss, prof, news, lctx[m])
    talk, by, drop = None, "rule", []
    for _ in range(2):
        note = "\n\n앞선 원고에서 버린 까닭(되풀이하지 않는다):\n" + "\n".join(f"- {x}" for x in drop[:6]) if drop else ""
        talk, drop = validate(ask_fn(prompt_for(p) + note), p, ss)
        if talk:
            talk, bad = drop_lines(talk, ask_fn(check_prompt(talk, p)))
            drop += bad
        if talk:
            by = "ai"
            break
        print(f"  오늘의 한 종목 — 글을 쓰지 못함: {'; '.join(drop[:4])}", file=sys.stderr)
        if drop == ["답이 JSON 객체가 아님"]:
            break
    talk = talk or fallback(r, f, ss)
    if by == "ai" and drop:
        print(f"  오늘의 한 종목 — 버린 줄 {len(drop)}개: {'; '.join(drop[:4])}")
    charts = [c for c in (L.fisher(f, lctx[m]) or {}, L.druckenmiller(f, lctx[m]) or {}, L.lynch(f, lctx[m]) or {}, L.marks(f, lctx[m]) or {}) if c.get("chart")]
    dive = {"date": today.isoformat(), "m": m, "t": r["t"], "code": r.get("code", r["t"]), "name": ko_name(r["t"], r["name"]), "by": by, "px": R.metrics_of(r), "prof": prof or {},
            "stances": [{k: s[k] for k in ("pid", "s", "head")} | {"why": s["facts"][0]} for s in ss], "if": what_if(f, lctx[m]), "charts": [c["chart"] for c in charts][:4], "table": table(f),
            "news": [{k: x.get(k, "") for k in ("title", "url", "source", "date")} for x in news[:5]], **talk}
    print(f"오늘의 한 종목 — {r['name']}({'AI' if by == 'ai' else '계산한 까닭만'}) · 찬성 {sum(s['s'] == 'pro' for s in ss)} 보류 {sum(s['s'] == 'wait' for s in ss)} 반대 {sum(s['s'] == 'con' for s in ss)} · 기사 {len(news)}건")
    return {"dive": dive, "dive_log": (log + [{"date": today.isoformat(), "m": m, "t": r["t"], "name": ko_name(r["t"], r["name"])}])[-KEEP_LOG:]}


# ── 5. 화면 ───────────────────────────────────────────────────────────────
def render(d: dict | None, avatar, log: list[dict] | None = None) -> str:
    if not d or not d.get("rounds"):
        return ""
    mk = d["m"]
    px = d.get("px") or {}
    name = E(d["name"])
    prof = d.get("prof") or {}
    board = ""
    for k, label in STANCE.items():
        who = [s for s in d["stances"] if s["s"] == k]
        if not who:
            continue
        lis = "".join(f'<li style="--c:{R.CAMPS[R.BY_ID[s["pid"]]["camp"]][1]}">{avatar(R.BY_ID[s["pid"]], "sm")}<p><b>{E(R.BY_ID[s["pid"]]["short"])}</b> {E(s["head"])}</p></li>' for s in who)
        board += f'<details class="dv-col {CSS[k]}" open><summary>{label} {len(who)}명</summary><ul>{lis}</ul></details>'
    w, when = d.get("if") or {}, ""
    if w.get("rows"):
        bars = lens_charts.svg({"t": "div", "title": "만약에 — 지금 주가에서 몇 %", "left": 84, "rows": [[x["k"], x["v"], int(i == 0)] for i, x in enumerate(w["rows"])]})
        when = (f'<div class="dv-if" style="--c:#0369a1">{bars}<div><p class="dv-mean">{E(w["mean"])}</p><ul>'
                + "".join(f'<li><span>{E(x["if"])}</span> <b>{x["v"]:+.0f}%</b></li>'.replace("-", "−") for x in w["rows"])
                + f'</ul><p>예측이 아니라 산수입니다. {w["of"]} 보통 값(이익의 {w["m"]:.1f}배)을 받는다고 놓고 이익만 바꿔 봤습니다. {E(w.get("need") or "")}</p></div></div>')
    talk = ""
    for i, rd in enumerate(d["rounds"], 1):
        talk += f'<h4 class="round"><span>쟁점 {i}</span></h4><p class="dv-q">{E(rd["q"])}</p>'
        for j, ln in enumerate(rd["lines"]):
            q = R.BY_ID[ln["who"]]
            s = next((x["s"] for x in d["stances"] if x["pid"] == ln["who"]), "wait")
            to = f'<span class="to">→ {E(R.BY_ID[ln["to"]]["short"])}에게</span>' if ln.get("to") else ""
            talk += (f'<div class="say {"left" if j % 2 == 0 else "right"}" style="--c:{R.CAMPS[q["camp"]][1]}"><a class="ava-link" href="#{q["id"]}" aria-label="{E(q["name"])} 카드로">{avatar(q)}</a>'
                     f'<div class="bubble"><span class="who">{E(q["short"])}</span><span class="nt-st {CSS[s]}">{STANCE[s]}</span>{to}<p>{E(ln["text"])}</p></div></div>')
    watch = "".join(f'<li><b>{E(w["what"])}</b><span>{E(w["then"])}</span></li>' for w in d.get("watch") or [])
    news = "".join(f'<li><a href="{E(x["url"])}"{" target=_blank rel=noopener" if str(x["url"]).startswith("http") else ""}>{E(x["title"])}</a> <small>{E(x["source"])} {E(x["date"][5:].replace("-", "/"))}</small></li>'
                   for x in d.get("news") or [] if str(x.get("url", "")).startswith(("http", "../")))
    head = list((d.get("table") or [{}])[0])
    tab = ("<table><thead><tr>" + "".join(f"<th>{E(h)}</th>" for h in head) + "</tr></thead><tbody>"
           + "".join("<tr>" + "".join(f"<{'th' if i == 0 else 'td'}>{E(str(row.get(h, '')))}</{'th' if i == 0 else 'td'}>" for i, h in enumerate(head)) + "</tr>" for row in d["table"]) + "</tbody></table>") if d.get("table") else ""
    day = f"{int(d['date'][5:7])}월 {int(d['date'][8:])}일"
    past = [x for x in (log or []) if x["t"] != d["t"]][-6:]
    old = f'<p class="dv-past">지난 해부: {" · ".join(E(x["name"]) + " " + str(int(x["date"][5:7])) + "/" + str(int(x["date"][8:])) for x in reversed(past))}</p>' if past else ""
    return (
        f'<section class="dive" id="talk-stock" aria-labelledby="dive-h"><h3 class="talk-h" id="dive-h">🔬 오늘의 한 종목 — {name}</h3>'
        f'<p class="comic-note">{day} · 날마다 다른 회사 하나를 여러 해 숫자로 해부합니다. {"AI가 계산된 숫자와 기사 제목만으로 쓴 가상 토론입니다." if d.get("by") == "ai" else "오늘은 AI를 쓰지 못해 계산한 까닭만으로 엮었습니다."} <b>실제 인물의 발언이 아닙니다.</b></p>'
        f'<div class="dv-top"><p class="dv-id"><b>{name}</b> <span>{E(d["code"])}</span> <span class="px"><b>{E(R.price_text(px.get("price"), mk))}</b></span></p>'
        + (f'<p class="dv-what">{E(prof["what"])}</p>' if prof.get("what") else "")
        + f'<h4 class="dv-title">{E(d["title"])}</h4><p class="dv-lead">{E(d["lead"])}</p></div>'
        f'<div class="dv-charts" style="--c:#0369a1">{"".join(lens_charts.svg(c) for c in d.get("charts") or [])}</div>'
        + (f'<details class="dv-table"><summary>해마다 숫자 표로 보기</summary><div class="scroll">{tab}</div></details>' if tab else "")
        + f'{when}<div class="dv-board">{board}</div><div class="panel dv-panel">{talk}</div>'
        + (f'<p class="nt-split"><b>갈리는 진짜 까닭</b> {E(d["crux"])}</p>' if d.get("crux") else "")
        + (f'<div class="dv-watch"><h4>무엇을 보면 답이 나오나</h4><ul>{watch}</ul></div>' if watch else "")
        + (f'<p class="nt-easy"><b>💡 쉽게 말하면</b> {E(d["easy"])}</p>' if d.get("easy") else "")
        + (f'<div class="nt-src"><b>함께 본 기사</b><ul>{news}</ul></div>' if news else "") + old + "</section>")
