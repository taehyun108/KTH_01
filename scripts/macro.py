"""거시·통상 환경 — 금리·변동성·반도체 추세(데이터)와 거시·통상 뉴스(AI 요약)를 거장의 원칙에 반영한다.
2026-12-08 사용자 요청: 'AI 업체 실적이 예상보다 낮아 반도체가 고평가, 미국 금리가 오를 것으로 예상돼 투자가 줄고
주가가 낮아질 것 같다는 예측 — 이런 통상·경제 분야도 반영해서 종목 추천'.

  1. 데이터(모델 없음): 미 10년물 금리 수준과 1개월 변화(%p), VIX, 원/달러, 미국·한국 반도체 ETF 의 200일선 대비.
  2. 뉴스: 구글 뉴스 RSS(최근 7일) — 금리 전망, AI 실적·반도체 밸류에이션, 경기, 관세·통상.
     Gemini(한도 소진 시 NVIDIA)가 분야마다 방향 하나와 한 문장으로 요약하고 근거 기사 번호를 단다.
     그 분야의 말이 없는 기사, 근거 없는 방향, 기사에 없는 숫자가 든 문장은 버린다. 모델을 못 쓰면 낱말 규칙으로 방향만 정한다.
  3. 국면(regime): rate_up(금리 상승 압력) · semis_risk(반도체 고평가·실적 우려) · semis_broken(반도체 추세 붕괴)
     · risk_off(공포) · trade_sectors(통상 부담 업종).
  4. 거장별 반영은 investor_rules.macro_rules — 그레이엄 이익수익률 ≥ 국채 × 2, 버핏 이익수익률 > 국채,
     클라만 FCF 수익률 > 국채, 소로스 반도체 추세 붕괴 시 제외, 드러켄밀러 금리 상승기 1종목만 …
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from typing import Any

QUERIES = [
    ("미국 금리 인상 전망 국채 금리", "ko", "rates"),
    ("Fed rate outlook Treasury yields", "en", "rates"),
    ("AI 기업 실적 예상 하회 반도체 주가", "ko", "ai"),
    ("AI earnings semiconductor stocks valuation", "en", "ai"),
    ("반도체 고평가 버블 우려", "ko", "ai"),
    ("미국 경기 둔화 투자 감소 전망", "ko", "growth"),
    ("관세 301조 한국 수출 반도체 배터리", "ko", "trade"),
    ("tariffs Korea exports semiconductors autos batteries", "en", "trade"),
]
DAYS = 7
PER_QUERY = 5
TOPICS = ("rates", "ai", "growth", "trade")
VIEWS = {"rates": ("up", "down", "flat"), "ai": ("overheated", "cautious", "neutral", "strong"),
         "growth": ("slowing", "stable", "strong"), "trade": ("tightening", "easing", "neutral")}
VIEW_KO = {"up": "오를 것", "down": "내릴 것", "flat": "보합", "overheated": "고평가 우려", "cautious": "실적 경계",
           "neutral": "중립", "strong": "강세", "slowing": "둔화", "stable": "안정", "tightening": "부담 커짐",
           "easing": "부담 줄어듦"}
TOPIC_KO = {"rates": "금리", "ai": "AI·반도체", "growth": "경기", "trade": "통상·관세"}
SECTORS = ("반도체", "이차전지", "자동차", "철강", "화학", "조선", "기타")
# 그 분야의 기사인가 — 검색은 낱말 몇 개만 맞아도 딸려 온다. 2026-12-22 에는 'LG생활건강 목표가↓… 실적 기대치 하회'가
# AI·반도체 요약의 근거로 실렸다. 제목에 분야의 말이 없으면 모델에 보이지 않고, 근거로도 쓰지 않는다.
ABOUT = {t: re.compile(p, re.I) for t, p in {
    "rates": r"금리|국채|연준|통화정책|긴축|FOMC|\bFed\b|Federal Reserve|Treasur|yields?\b|\brates?\b",
    "ai": r"인공지능|반도체|메모리|엔비디아|하이닉스|삼성전자|TSMC|마이크론|데이터센터|(?<![A-Za-z])(?:AI|HBM)(?![A-Za-z])|chips?\b|semiconductor|nvidia|micron|data cent",
    "growth": r"경기|성장|침체|둔화|고용|실업|소비|투자|생산|수요|긴축|(?<![A-Za-z])(?:GDP|PMI)(?![A-Za-z])|econom|growth|recession|\bjobs?\b|consumer|spending|slowdown",
    "trade": r"관세|통상|무역|수출|수입|제재|301조|232조|tariff|\btrade\b|exports?\b|dut(?:y|ies)\b|sanction"}.items()}

_NUM = re.compile(r"\d[\d,]*\.?\d*")


# ── 1. 데이터 ────────────────────────────────────────────────────────────
def pp_change(last: float | None, rel_pct: float | None) -> float | None:
    """상대 변화율(%) → 금리의 절대 변화(%p). 5.00% 가 0.4% 변하면 0.02%p."""
    if last is None or rel_pct is None or rel_pct <= -100:
        return None
    return last - last / (1 + rel_pct / 100)


def facts(market: dict, prices: dict, kr_semis: str | None = None) -> dict[str, Any]:
    y = market.get("미 10년물", {}) or {}
    smh = prices.get("SMH", {}) or {}
    ksm = prices.get(f"{kr_semis}.KS", {}) if kr_semis else {}
    vix = (market.get("VIX") or {}).get("last")
    fx = market.get("원/달러", {}) or {}
    return {
        "y10": round(y["last"], 2) if y.get("last") is not None else None,
        "y10_m1_pp": (round(pp_change(y.get("last"), y.get("m1")), 2)
                      if pp_change(y.get("last"), y.get("m1")) is not None else None),
        "y10_d1_pp": (round(pp_change(y.get("last"), y.get("d1")), 3)
                      if pp_change(y.get("last"), y.get("d1")) is not None else None),
        "vix": round(vix, 1) if vix is not None else None,
        "usdkrw": round(fx["last"], 1) if fx.get("last") is not None else None,
        "usdkrw_m1": fx.get("m1"),
        "smh_m1": smh.get("m1"), "smh_vs200": smh.get("vs200"),
        "kr_semis_m1": ksm.get("m1"), "kr_semis_vs200": ksm.get("vs200"),
        "date": y.get("date") or (market.get("S&P500") or {}).get("date"),
    }


# 한국 금리 — 한국은행 ECOS(설치한 bok-ecos-stats 스킬의 통계 코드). 공개 데모 키 sample(호출당 10행)로 충분하다
# 2026-12-08: 한국 종목의 거장 기준(이익수익률 대 국채 금리)에도 미 10년물을 쓰고 있었다 → 한국 국고채 10년물로
ECOS = "https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/1/10/{stat}/D/{start}/{end}/{item}"
KR_RATES = {"base": ("722Y001", "0101000"), "y3": ("817Y002", "010200000"), "y10": ("817Y002", "010210000")}


def kr_rates(today: dt.date, fetch=None) -> dict[str, Any]:
    """{'base': 기준금리, 'y3': 국고채 3년, 'y10': 국고채 10년, 'date': 마지막 날짜} — 실패한 칸은 없다.
    데모 키는 10행까지라 최근 9일만 묻는다(오래된 쪽부터 10행이 오므로 기간이 길면 최신 값이 잘린다)."""
    key = os.getenv("ECOS_API_KEY") or "sample"
    start, end = (today - dt.timedelta(days=9)).strftime("%Y%m%d"), today.strftime("%Y%m%d")

    def get(url):
        import requests
        r = requests.get(url, timeout=20)
        r.raise_for_status()
        return r.json()
    fetch = fetch or get
    out: dict[str, Any] = {}
    for k, (stat, item) in KR_RATES.items():
        try:
            rows = ((fetch(ECOS.format(key=key, stat=stat, start=start, end=end, item=item)) or {})
                    .get("StatisticSearch") or {}).get("row") or []
            last = rows[-1] if rows else None
            if last and last.get("DATA_VALUE") not in (None, ""):
                out[k] = round(float(last["DATA_VALUE"]), 3)
                out["date"] = max(out.get("date", ""), str(last.get("TIME", "")))
        except Exception:  # noqa: BLE001 — 없으면 미국 금리로 대신한다
            continue
    return out


# ── 2. 뉴스 ──────────────────────────────────────────────────────────────
def fetch_news(today: dt.date, fetch=None) -> tuple[list[dict], dict]:
    """[{topic, title, url, source, date}] 최신순. fetch(query, lang) 를 주면 그걸 쓴다(검사용)."""
    if fetch is None:
        import stock_issues
        fetch = stock_issues._gnews
    since = (today - dt.timedelta(days=DAYS)).isoformat()
    out, seen, fail = [], set(), 0
    for q, lang, topic in QUERIES:
        try:
            items = fetch(q, lang)
        except Exception:  # noqa: BLE001
            fail += 1
            continue
        n = 0
        for x in sorted(items, key=lambda x: x.get("date", ""), reverse=True):
            key = re.sub(r"\W+", "", str(x.get("title", "")).lower())[:40]
            if key in seen or (x.get("date") and x["date"] < since) or not ABOUT[topic].search(str(x.get("title", ""))):
                continue
            seen.add(key)
            out.append({"topic": topic, "title": x["title"], "url": x.get("url", ""), "source": x.get("source", ""),
                        "date": x.get("date", "")})
            n += 1
            if n >= PER_QUERY:
                break
    return out, {"queries": len(QUERIES), "fail": fail, "items": len(out)}


def prompt_for(items: list[dict]) -> str:
    lines = "\n".join(f"{i}. [{TOPIC_KO[x['topic']]}] ({x['date']} · {x['source']}) {x['title']}"
                      for i, x in enumerate(items, 1))
    return (
        "너는 거시경제 애널리스트다. 아래 최근 7일 뉴스 제목만 근거로 분야마다 '지금 시장이 보는 방향' 하나를 골라라.\n"
        "- rates(미국 금리 전망): up(오를 것) / down(내릴 것) / flat\n"
        "- ai(AI 기업 실적·반도체 주가): overheated(고평가·버블 우려) / cautious(실적 경계) / neutral / strong(실적·수요 강세)\n"
        "- growth(경기·투자): slowing(둔화·투자 감소) / stable / strong\n"
        "- trade(관세·통상): tightening(부담 커짐) / easing(완화) / neutral, sectors 는 부담이 걸린 업종 — "
        "반도체·이차전지·자동차·철강·화학·조선·기타 중에서만\n"
        "- text: 합니다체 한국어 한 문장(60자 이내). 제목에 없는 숫자는 쓰지 마라. 전망·예상은 전망임이 드러나게"
        "(예: '~할 거라는 예상이 많습니다') 쓰되, 문장마다 '~라는 전망이다'를 기계적으로 붙이지 마라.\n"
        "- src: 근거 기사 번호 1~3개. 근거가 약하면 neutral/flat/stable 로 두고 src 는 빈 배열.\n"
        '출력: {"rates": {"view": "up", "text": "…", "src": [1]}, "ai": {…}, "growth": {…}, '
        '"trade": {"view": "…", "sectors": ["반도체"], "text": "…", "src": [7]}} JSON 하나만.\n\n' + lines)


def _nums(s: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in _NUM.findall(s or "")} - {""}


def validate(raw: Any, items: list[dict]) -> dict[str, dict]:
    """방향은 정해진 값만, 근거 기사 번호가 맞아야, 기사에 없는 숫자가 든 문장은 버린다."""
    out: dict[str, dict] = {}
    if not isinstance(raw, dict):
        return out
    for topic in TOPICS:
        v = raw.get(topic)
        if not isinstance(v, dict) or v.get("view") not in VIEWS[topic]:
            continue
        try:
            src = [int(i) for i in (v.get("src") or [])][:3]
        except (TypeError, ValueError):
            continue
        src = [i for i in src if 1 <= i <= len(items) and ABOUT[topic].search(items[i - 1]["title"])]
        text = re.sub(r"\s+", " ", str(v.get("text") or "")).strip()
        neutral = v["view"] in ("flat", "neutral", "stable")
        if not neutral and not src:
            continue                        # 근거 없는 방향은 쓰지 않는다
        if not text or len(text) > 90 or _nums(text) - _nums(" ".join(items[i - 1]["title"] for i in src)):
            continue
        e = {"view": v["view"], "text": text, "src": [items[i - 1] for i in src]}
        if topic == "trade":
            e["sectors"] = [x for x in (v.get("sectors") or []) if x in SECTORS][:4]
        out[topic] = e
    return out


_RULES = {
    "rates": (("up", r"(금리|국채|yield|rate).{0,12}(인상|상승|오름|급등|hike|rise|higher|surge)"),
              ("down", r"(금리|yield|rate).{0,12}(인하|하락|cut|fall|lower)")),
    "ai": (("overheated", r"고평가|버블|거품|bubble|overvalu"),
           ("cautious", r"예상\s?하회|실적 우려|미달|miss|disappoint|slowdown")),
    "growth": (("slowing", r"둔화|감소|침체|slow|recession|cut back"),),
    "trade": (("tightening", r"관세|301|tariff|수출 규제|export control"),),
}


def by_rules(items: list[dict]) -> dict[str, dict]:
    """모델 없이 — 분야별 제목에서 방향 낱말을 세어 다수결. 문장은 대표 기사 제목 그대로."""
    out: dict[str, dict] = {}
    for topic, rules in _RULES.items():
        mine = [x for x in items if x["topic"] == topic]
        for view, pat in rules:
            hits = [x for x in mine if re.search(pat, x["title"], re.I)]
            if len(hits) >= 2:
                e = {"view": view, "text": hits[0]["title"][:90], "src": hits[:2]}
                if topic == "trade":
                    e["sectors"] = [s for s in SECTORS[:-1] if any(s in x["title"] for x in hits)]
                out[topic] = e
                break
    return out


def signals(items: list[dict]) -> tuple[dict[str, dict], str]:
    if not items:
        return {}, "none"
    raw = None
    if os.getenv("INV_NO_LLM") != "1":
        try:
            import generate_report as g
            import news_debate
            from google.genai import types
            client = g._get_client()
            # 이 방향 하나로 거장 여럿의 기준이 바뀐다 — 하루 한 번이라 꼼꼼한 모델에게 먼저 맡긴다
            raw = json.loads(g._strip_fences(g._generate(client, news_debate.careful_model(g, client), types, prompt_for(items), max_tokens=24576, patience=news_debate.PATIENCE, prefer=news_debate.MODELS).text))
        except (Exception, SystemExit) as exc:  # noqa: BLE001
            print(f"  거시 요약(모델) 실패 — {type(exc).__name__}: {str(exc)[:120]}", file=sys.stderr)
    if isinstance(raw, dict):
        return validate(raw, items), "ai"
    return by_rules(items), "rule"


# ── 3. 국면 ──────────────────────────────────────────────────────────────
def regime(f: dict, sig: dict) -> dict[str, Any]:
    rate_data = f.get("y10_m1_pp") is not None and f["y10_m1_pp"] >= 0.15
    rate_news = sig.get("rates", {}).get("view") == "up"
    smh_broken = f.get("smh_vs200") is not None and f["smh_vs200"] < 0
    kr_broken = f.get("kr_semis_vs200") is not None and f["kr_semis_vs200"] < 0
    return {
        "y10": f.get("y10"),
        "rate_up": bool(rate_data or rate_news),
        "rate_why": ("데이터" if rate_data else "") + ("·뉴스" if rate_data and rate_news else "뉴스" if rate_news else ""),
        "semis_risk": sig.get("ai", {}).get("view") in ("overheated", "cautious"),
        "semis_broken": {"US": smh_broken, "KR": kr_broken},
        "risk_off": f.get("vix") is not None and f["vix"] >= 25,
        "complacent": f.get("vix") is not None and f["vix"] < 15,
        "trade_sectors": sig.get("trade", {}).get("sectors", []) if sig.get("trade", {}).get("view") == "tightening" else [],
    }


def sector_of(row: dict) -> str | None:
    """종목 → 통상·거시 영향 업종(SECTORS). 야후 업종과 회사 이름으로."""
    from investor_rules import is_semis     # 반도체 판정은 한 곳에서(삼성전자는 야후 업종이 'Consumer Electronics')
    ind, name = str(row.get("industry") or ""), str(row.get("name") or "")
    if is_semis(row):
        return "반도체"
    if re.search(r"에너지솔루션|삼성SDI|에코프로|퓨처엠|엘앤에프|배터리|2차전지", name) or "Batter" in ind:
        return "이차전지"
    if ind.startswith("Auto") or re.search(r"현대차|기아|현대모비스", name):
        return "자동차"
    if ind == "Steel" or re.search(r"철강|제철|POSCO|포스코", name):
        return "철강"
    if "Chemical" in ind:
        return "화학"
    if re.search(r"조선|중공업|오션|미포", name):
        return "조선"
    return None


def build(market: dict, prices: dict, today: dt.date, kr_semis: str | None = None, fetch=None,
          kr_fetch=None) -> dict[str, Any]:
    """데이터·뉴스·국면을 한 번에. 뉴스가 실패해도 데이터 국면은 남는다."""
    f = facts(market, prices, kr_semis)
    try:
        f["kr"] = kr_rates(today, kr_fetch)
    except Exception:  # noqa: BLE001
        f["kr"] = {}
    try:
        items, st = fetch_news(today, fetch)
    except Exception as exc:  # noqa: BLE001
        print(f"  거시 뉴스 실패 — {type(exc).__name__}", file=sys.stderr)
        items, st = [], {"fail": len(QUERIES)}
    sig, mode = signals(items)
    st["mode"] = mode
    rg = regime(f, sig)
    rg["kr_y10"] = (f.get("kr") or {}).get("y10")       # 한국 종목 기준에 쓰는 금리(없으면 미 10년물)
    return {"facts": f, "signals": sig, "regime": rg, "stat": st,
            "signals_text": {TOPIC_KO[k]: f"{VIEW_KO[v['view']]} — {v['text']}" for k, v in sig.items()}}
