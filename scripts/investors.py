"""투자 거장 토론 탭 — 거장 13명의 원칙으로 오늘의 한국·미국 증시를 보고, 만화처럼 토론하게 한다(매일).

흐름
  1. 종목 — 한국: 거래소 상장 목록(FinanceDataReader) 시가총액 상위 N(보통주만) /
           미국: S&P500. 지표는 야후 파이낸스(yfinance) info + 재무상태표(7일 캐시).
     · 한국 종목은 야후에 PER·PBR 이 비어 있어 직접 계산한다:
       PBR = 시가총액 ÷ 지배주주지분,  PER = PBR ÷ ROE(흑자일 때만)
     · 부채비율 = 총부채 ÷ 총자본(비지배지분 포함) — 한국에서 흔히 쓰는 정의. 두 시장 모두 같은 식.
  2. 선별 — 두 번 거른다. ① investor_rules 의 규칙(최근 1년 숫자)으로 거장마다 후보를 넉넉히 뽑고
     ② 지난 4년 실적(company_history → company_facts)과 5년 주가로 거장마다 다른 질문(master_lens)에 답해 남은 회사만 순위를 매긴다(deep_view).
     달리오는 위험의 몫, 보글은 시장을 이긴 종목 수(market_base)를 세어 ETF 와 함께 싣는다.
     사회적 이슈(stock_issues — 뉴스 제목·리포트)를 보고, 거장 원칙대로 보류·주의·참고를 붙인다.
     보류한 자리는 다음 후보가 채운다. 모든 픽에 현재가와 같은 지표 칸(R.METRICS)을 싣는다.
  3. 테마 — 국내 테마 ETF(이름으로 찾음)·미국 섹터/테마 ETF 의 1주·1개월·3개월 수익률 + 최근 7일 리포트 언급 수.
  4. 토론 — 두 부분이다. ① 경제 뉴스: 오늘의 경제 뉴스 네 가지를, 거장마다 자기가 볼 만한 실제 숫자(econ_data·econ_facts)로 읽는다(news_debate).
     ② 오늘의 한 종목: 날마다 다른 회사 하나를 두고 찬성·보류·반대 거장이 맞붙는다(deep_dive). 계산한 숫자와 기사 제목 밖의 숫자가 든
     대사는 버리고, 모델을 못 쓰면 계산한 까닭만으로 엮는다. '가상 대화·투자 권유 아님'을 페이지에 밝힌다.
  5. 결과 — site/data/investors.json, site/investors/index.html. 재무상태표 캐시는 cache/fundamentals.json.

실행: PYTHONPATH=scripts python scripts/investors.py          전체(평일 장 마감 뒤)
      PYTHONPATH=scripts python scripts/investors.py --news   경제 뉴스만 새로(매일 아침, 주말에도)
      환경변수 INV_KR_TOP, INV_US_MAX, INV_NO_LLM=1, INV_DIVE=종목(오늘의 한 종목을 정해 다시 만든다)
"""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any

import investor_rules as R

ROOT = Path(__file__).resolve().parent.parent
OUT_JSON = ROOT / "site/data/investors.json"
OUT_HTML = ROOT / "site/investors/index.html"
CACHE = ROOT / "cache/fundamentals.json"
REPORTS = ROOT / "site/data/reports.json"
KR_TOP = int(os.getenv("INV_KR_TOP", "150"))
US_MAX = int(os.getenv("INV_US_MAX", "520"))
BS_TTL_DAYS = 7
STOP_AFTER_FAILS = 15        # 연속 실패가 이만큼이면 야후가 막은 것으로 보고 그 시장은 접는다
# 시작하고 이만큼 지나면 모델에게 더 묻지 않는다. 페이지는 맨 끝에 한 번 저장하므로, 구글이 붐벼 다시 묻기를 되풀이하다
# 작업 제한(investors.yml 의 timeout-minutes)에 걸리면 받아 둔 지표까지 사라진다 — 못 물은 칸은 규칙으로 만든 문장이나 저장된 글로 나간다
TEXT_MIN = 24
INDICES = {"코스피": "^KS11", "코스닥": "^KQ11", "S&P500": "^GSPC", "나스닥": "^IXIC",
           "원/달러": "KRW=X", "VIX": "^VIX", "미 10년물": "^TNX"}


# ── 1. 종목 지표 ─────────────────────────────────────────────────────────
# FinanceDataReader 가 KRX 목록을 읽어 오는 캐시(같은 출처) — 장중에는 오늘 파일에 시가총액·종가가 비어 있다
KRX_CACHE = "https://raw.githubusercontent.com/FinanceData/fdr_krx_data_cache/refs/heads/master/data/listing/{kind}/{d}.csv"
_KRX: dict[str, Any] = {}       # 이번 실행에서 받은 KRX 목록(시총 채운 것) — 최근 상장 목록에도 다시 쓴다
_US: dict[str, Any] = {}        # 미국 종목 목록에 대해 화면에 알릴 말


def _prev_listing(today: dt.date, days: int = 10):
    """오늘 이전 가장 가까운 거래일의 KRX 목록(종가가 채워진 것). 없으면 None."""
    import pandas as pd
    for k in range(1, days + 1):
        d = today - dt.timedelta(days=k)
        if d.weekday() >= 5:
            continue
        try:
            prev = pd.read_csv(KRX_CACHE.format(kind="krx", d=d.isoformat()), index_col=0, dtype={"Code": str})
        except Exception:  # noqa: BLE001 — 휴장일·없는 날은 건너뛴다
            continue
        if "Close" not in prev or "Code" not in prev:
            continue
        close = pd.to_numeric(prev["Close"], errors="coerce")
        if close.notna().mean() > 0.5:
            return d, dict(zip(prev["Code"].astype(str), close))
    return None


def fill_marcap(df, today: dt.date, prev_reader=None):
    """시가총액이 빈 목록을 채운다 → (목록, 출처 설명).
    2026-12-08: 장중(11:51 KST) 실행에서 KRX 목록 2,879종목의 시가총액·종가가 모두 비었다(오늘 파일이 장 마감 전).
    시총 순위가 뒤엉켜 엉뚱한 150종목을 골랐고, 시총이 없으니 PBR·PER 이 전부 비어 가치파 6명의 한국 픽이 0개가 됐다.
    채우는 순서: 오늘 종가×상장주식수 → 직전 거래일 종가×오늘 상장주식수."""
    import pandas as pd
    df = df.copy()
    stocks = pd.to_numeric(df["Stocks"], errors="coerce") if "Stocks" in df else None
    df["Marcap"] = pd.to_numeric(df["Marcap"], errors="coerce") if "Marcap" in df else float("nan")
    df["Shares"] = stocks
    src = "KRX 목록"
    if df["Marcap"].isna().mean() > 0.5:
        close = pd.to_numeric(df["Close"], errors="coerce") if "Close" in df else None
        if stocks is None:
            src = "시가총액을 채우지 못해 목록 순서로 고름"
        elif close is not None and close.notna().mean() > 0.5:
            df["Marcap"] = df["Marcap"].fillna(close * stocks)
            src = "오늘 종가×상장주식수"
        else:
            got = (prev_reader or _prev_listing)(today)
            if got:
                d, closes = got
                df["Marcap"] = df["Marcap"].fillna(df["Code"].astype(str).map(closes) * stocks)
                src = f"{d.month}/{d.day} 종가×상장주식수(오늘 목록에 시가총액이 비어 있음)"
            else:   # 순위는 못 매기지만 종목별 시총은 가격×상장주식수로 따로 계산된다(build_row)
                src = "시가총액을 채우지 못해 목록 순서로 고름"
    df.loc[df["Marcap"] <= 0, "Marcap"] = float("nan")
    return df, src


# 코스닥 글로벌 세그먼트(알테오젠·에코프로·HPSP 등)도 코스닥이다 — 2026-12-08 까지 빠져 있었다(시총 상위 150 중 9곳)
KR_BOARDS = ("KOSPI", "KOSDAQ", "KOSDAQ GLOBAL")


def _cached_krx(today: dt.date, days: int = 10):
    """FinanceDataReader 가 읽는 것과 같은 KRX 목록 캐시를 직접 읽는다 → (날짜, 목록) 또는 None.
    오늘부터 하루씩 거슬러 처음 읽히는 파일(2,000종목 이상). 시가총액이 빈 파일(장중·주말)은 fill_marcap 이 채운다."""
    import pandas as pd
    for k in range(0, days + 1):
        d = today - dt.timedelta(days=k)
        try:
            df = pd.read_csv(KRX_CACHE.format(kind="krx", d=d.isoformat()), index_col=0,
                             dtype={"Code": str, "Dept": str, "ChangeCode": str, "MarketId": str})
        except Exception:  # noqa: BLE001 — 아직 안 만든 날·없는 날은 건너뛴다
            continue
        if {"Code", "Name", "Market"} <= set(df.columns) and len(df) >= 2000:
            return d, df.reset_index(drop=True)
    return None


def krx_listing(today: dt.date, reader=None, cached=None):
    """KRX 상장 목록 → (목록, 출처 설명).
    2026-12-11·12 실행: FinanceDataReader 는 거래소에 '최근 영업일'을 물은 뒤 그날 캐시 파일을 읽는데,
    장중에는 그날 파일이 아직 없어 404, 주말에는 거래소 응답이 깨져 ValueError 가 났다 — 한국 종목이 0개였고
    페이지는 '기준을 통과한 종목이 없다'고 잘못 적었다. 실패하면 같은 캐시를 날짜를 거슬러 직접 읽는다."""
    try:
        if reader is None:
            import FinanceDataReader as fdr
            reader = lambda: fdr.StockListing("KRX")  # noqa: E731
        return reader(), "KRX 목록"
    except Exception as exc:  # noqa: BLE001
        err = type(exc).__name__
    got = (cached or _cached_krx)(today)
    if not got:
        raise RuntimeError(f"KRX 목록 실패({err}) — 캐시 파일도 읽지 못했습니다")
    d, df = got
    return df, f"{d.month}/{d.day} 캐시 목록(거래소 목록 {err})"


def kr_universe(n: int, today: dt.date | None = None) -> list[dict]:
    today = today or dt.date.today()
    df, src0 = krx_listing(today)
    df, src = fill_marcap(df, today)
    _KRX["df"] = df
    _KRX["note"] = " · ".join(x for x in (src0, src) if x != "KRX 목록")
    if src0 != "KRX 목록":
        print(f"::warning::[KR] 종목 목록 — {src0}")
    if src != "KRX 목록":
        print(f"{'::warning::' if '못해' in src else ''}[KR] 시가총액 — {src}")
    df = df[df["Market"].isin(KR_BOARDS)]
    df = df[df["Code"].astype(str).str.endswith("0") & ~df["Name"].str.contains("스팩|리츠", regex=True)]
    df = df.sort_values("Marcap", ascending=False, na_position="last").head(n)
    return [{"t": f"{c}.{'KS' if m == 'KOSPI' else 'KQ'}", "code": c, "name": nm, "mkt": "KR",
             "board": m, "mcap": _num(mc), "shares": _num(sh)}
            for c, nm, m, mc, sh in zip(df["Code"], df["Name"], df["Market"], df["Marcap"], df["Shares"])]


# 목록은 점을 뺀 표기(BRKB)를 주는데 야후는 'BRK-B' 로 받는다(2026-12-07 첫 실행에서 두 종목이 빠졌다)
US_TICKER_FIX = {"BRKB": "BRK-B", "BFB": "BF-B", "BRK.B": "BRK-B", "BF.B": "BF-B"}


US_LIST = ROOT / "cache/us_list.json"   # S&P500 구성 종목 저장본
US_LIST_DAYS = 7                        # 구성 종목은 석 달에 한 번쯤 바뀐다 — 일주일에 한 번만 새로 받는다
WIKI_UA = {"User-Agent": "InvestorPageList/1.0 (non-commercial educational page; one request a week; python-requests)"}


def _wiki_sp500() -> list[dict]:
    """위키백과의 공식 API 로 S&P500 구성표를 받는다 → [{code, name, sector}].
    예전에는 FinanceDataReader 가 브라우저인 척 문서 전체를 받아 왔다 — 자동 요청은 이름을 밝히고 드물게 하라는 것이 위키백과의 규칙이다."""
    import io
    import pandas as pd
    import requests
    r = requests.get("https://en.wikipedia.org/w/api.php", headers=WIKI_UA, timeout=30,
                     params={"action": "parse", "page": "List of S&P 500 companies", "prop": "text", "section": 1, "format": "json", "formatversion": 2})
    r.raise_for_status()
    df = pd.read_html(io.StringIO(r.json()["parse"]["text"]), header=0)[0]
    return [{"code": str(c).strip(), "name": str(n).strip(), "sector": str(g).strip()} for c, n, g in zip(df["Symbol"], df["Security"], df["GICS Sector"])]


def us_listing(today: dt.date, reader=None) -> tuple[list[dict], str]:
    """S&P500 구성 종목 → (목록, 알릴 말). 저장본이 일주일 안이면 그대로 쓰고, 새로 받지 못하면 저장본으로 이어 간다.
    2026-12-27: 날마다 새로 받다가 위키백과가 429 로 막은 실행에서 미국 기업이 0곳이 됐고, 화면의 미국 칸이 통째로 비었다."""
    try:
        old = json.loads(US_LIST.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = {}
    rows, day = old.get("rows") or [], str(old.get("date") or "")
    if rows and day > (today - dt.timedelta(days=US_LIST_DAYS)).isoformat():
        return rows, ""
    try:
        new = (reader or _wiki_sp500)()
        if len(new) < 480 or len({x["code"] for x in new}) < 480:
            raise ValueError(f"{len(new)}곳뿐")
    except Exception as exc:  # noqa: BLE001
        if not rows:
            raise
        print(f"::warning::[US] 종목 목록 — 새로 받지 못해 {day} 저장본을 씁니다({type(exc).__name__}: {str(exc)[:80]})")
        return rows, f"{int(day[5:7])}/{int(day[8:])} 저장본" if day <= (today - dt.timedelta(days=30)).isoformat() else ""
    US_LIST.write_text(json.dumps({"date": today.isoformat(), "rows": new}, ensure_ascii=False, indent=0), encoding="utf-8")
    return new, ""


def us_name(name: str) -> str:
    """위키백과 표의 이름 → 부르는 이름. 'Lilly (Eli)' → 'Eli Lilly', 'Home Depot (The)' → 'Home Depot'. '(Class A)' 는 그대로 둔다."""
    if (m := re.fullmatch(r"(.+?) \((The|Eli)\)", name.strip())):
        return m[1] if m[2] == "The" else f"{m[2]} {m[1]}"
    return name.strip()


def us_universe(n: int, today: dt.date | None = None, listing=None) -> list[dict]:
    rows, _US["note"] = (listing or us_listing)(today or dt.date.today())
    return [{"t": US_TICKER_FIX.get(x["code"], x["code"].replace(".", "-")), "code": x["code"], "name": us_name(x["name"]), "mkt": "US", "sector_hint": x["sector"]} for x in rows[:n]]


# ── 1-2. 최근 상장 기업(스타트업 칸) ─────────────────────────────────────
# 2026-12-08 사용자 요청: '독보적 기업은 지금 상장한 스타트업 중 저평가된 곳으로'
IPO_YEARS = 3               # 최근 3년 안에 상장
IPO_MIN_DAYS = 30           # 상장 한 달은 지나야 값이 자리 잡는다
KR_IPO_MIN_CAP = 1e11       # 1,000억 원 이상 — 거래가 너무 적은 곳은 뺀다
US_IPO_MIN_CAP = 1e9        # 시총 10억 달러 이상
STARTUP_TOP = 15            # 시장마다 기업 소개를 물어볼 후보 수(근거 많은 순) — AI 한도 보호
US_BOARDS = ("NMS", "NGM", "NCM", "NYQ", "ASE")     # 야후 거래소 기호 — 나스닥 셋 · 뉴욕 · 아메리칸
US_NEW = ROOT / "cache/us_new.json"     # 마지막으로 받은 미국 최근 상장 목록 — 목록을 못 받은 날 쓴다
# 기업이 아닌 상장(스팩·신탁·펀드)과 금융사
_NOT_STARTUP = re.compile(r"acquisition|blank check|\bspac\b|merger corp|\btrust\b|\bfund\b|bancorp|\bbank\b|"
                          r"financial|insurance|\breit\b|realty|royalt", re.I)


def _krx_desc(today: dt.date, days: int = 10):
    """KRX 상장일·업종 목록(FinanceDataReader 가 읽는 캐시) — 상장일이 채워진 가장 최근 파일. 없으면 None.
    장중에는 오늘 파일이 비어 있을 수 있다(시가총액과 같은 문제)."""
    import pandas as pd
    for k in range(0, days + 1):
        d = today - dt.timedelta(days=k)
        if d.weekday() >= 5:
            continue
        try:
            df = pd.read_csv(KRX_CACHE.format(kind="desc", d=d.isoformat()), dtype={"Code": str})
        except Exception:  # noqa: BLE001
            continue
        if "Code" not in df or "ListingDate" not in df:
            continue
        df["ListingDate"] = pd.to_datetime(df["ListingDate"], errors="coerce")
        if df["ListingDate"].notna().mean() > 0.5:
            return df
    return None


def kr_ipo_universe(today: dt.date, listing=None, desc=None) -> list[dict]:
    """최근 3년 안에 상장한 한국 기업(보통주, 시총 1,000억 원 이상). 스팩·리츠·지주사·금융업은 뺀다.
    이전 상장(코스닥 → 코스피)·분할 상장도 상장일이 새로 찍히니, 스타트업인지는 설립 연도·소속부로 다시 거른다."""
    import pandas as pd
    df = listing if listing is not None else _KRX.get("df")
    if df is None:
        df, _ = fill_marcap(krx_listing(today)[0], today)
    desc = desc if desc is not None else _krx_desc(today)
    if desc is None or df is None or not len(df):
        return []
    m = df.merge(desc[["Code", "ListingDate", "Industry"]], on="Code", how="inner")
    lo = pd.Timestamp(today - dt.timedelta(days=365 * IPO_YEARS))
    hi = pd.Timestamp(today - dt.timedelta(days=IPO_MIN_DAYS))
    m = m[m["Market"].isin(KR_BOARDS) & m["Code"].astype(str).str.endswith("0")
          & ~m["Name"].astype(str).str.contains("스팩|리츠|홀딩스|지주", regex=True)
          & ~m["Industry"].astype(str).str.contains("금융|보험|은행|신탁|집합투자", regex=True)
          & (m["ListingDate"] >= lo) & (m["ListingDate"] <= hi) & (m["Marcap"] >= KR_IPO_MIN_CAP)]
    m = m.sort_values("ListingDate", ascending=False)
    dept = m["Dept"] if "Dept" in m else [None] * len(m)
    return [{"t": f"{c}.{'KS' if mk == 'KOSPI' else 'KQ'}", "code": c, "name": nm, "mkt": "KR", "board": mk,
             "mcap": _num(mc), "shares": _num(sh), "listed": ld.date().isoformat(),
             "dept": None if pd.isna(dp) else str(dp)}
            for c, nm, mk, mc, sh, ld, dp in zip(m["Code"], m["Name"], m["Market"], m["Marcap"], m["Shares"],
                                                 m["ListingDate"], dept)]


def _clean_co(name: str) -> str:
    # 'Voyager Technologies, Inc./TX' → 'Voyager Technologies'(주 표시 /TX·/DE 도 뗀다)
    return re.sub(r",?\s+(?:inc|corp|corporation|co|ltd|limited|plc|n\.?v|s\.?a|ag|holdings?|group)\.?(?:/[A-Z]{2})?$",
                  "", str(name or "").strip(), flags=re.I).strip() or str(name or "")


def _us_quotes(min_cap: float) -> list[dict]:
    """시가총액 min_cap 이상인 미국 상장 종목(야후 종목 찾기) — 첫 거래일이 함께 온다. 한 번에 250곳씩 열댓 번.
    2026-12-18 부터 나스닥 IPO 달력이 GitHub 에서 응답하지 않아(37개월 모두 시간 초과) 바꿨다."""
    import yfinance as yf
    from yfinance import EquityQuery as Q
    q = Q("and", [Q("eq", ["region", "us"]), Q("is-in", ["exchange", *US_BOARDS]), Q("gte", ["intradaymarketcap", min_cap])])
    out: list[dict] = []
    for _ in range(40):
        got = yf.screen(q, offset=len(out), size=250, sortField="intradaymarketcap", sortAsc=False) or {}
        rows = got.get("quotes") or []
        out += rows
        if not rows or len(out) >= (got.get("total") or 0):
            break
    return out


def us_ipo_universe(today: dt.date, quotes=None) -> tuple[list[dict], dict]:
    """미국 거래소에서 최근 3년 안에 거래를 시작한 회사(시총 10억 달러 이상) — 스팩·펀드·금융사 제외, 최근 상장 순.
    목록을 못 받으면 마지막으로 받은 목록을 쓴다(stat["saved"] 에 받은 날)."""
    lo, hi = today - dt.timedelta(days=365 * IPO_YEARS), today - dt.timedelta(days=IPO_MIN_DAYS)
    stat: dict[str, Any] = {"seen": 0}
    out: dict[str, dict] = {}
    try:
        for x in (quotes or _us_quotes)(US_IPO_MIN_CAP):
            stat["seen"] += 1
            tk = str(x.get("symbol") or "").strip().upper()
            name = str(x.get("longName") or x.get("shortName") or "")
            if x.get("quoteType", "EQUITY") != "EQUITY" or not re.fullmatch(r"[A-Z]{1,5}", tk) or not name or _NOT_STARTUP.search(name):
                continue
            if len(tk) == 5 and tk[-1] in "UWR":     # 나스닥 다섯 글자의 끝 U·W·R = 유닛·워런트·권리(스팩)
                continue
            if not (ms := _num(x.get("firstTradeDateMilliseconds"))):
                continue
            when = dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).date()
            if lo <= when <= hi:
                out[tk] = {"t": tk, "code": tk, "name": _clean_co(name), "mkt": "US", "listed": when.isoformat()}
    except Exception as exc:  # noqa: BLE001 — 아래에서 마지막 목록으로
        print(f"::warning::[US 최근 상장] 목록 실패 — {type(exc).__name__}: {str(exc)[:120]}")
        out = {}
    rows = sorted(out.values(), key=lambda b: (b["listed"], b["t"]), reverse=True)
    if rows:
        US_NEW.write_text(json.dumps({"date": today.isoformat(), "rows": rows}, ensure_ascii=False, indent=0), encoding="utf-8")
        return rows, stat
    try:
        old = json.loads(US_NEW.read_text(encoding="utf-8"))
        rows = [b for b in old["rows"] if lo.isoformat() <= b["listed"] <= hi.isoformat()]
        stat["saved"] = old["date"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return rows, stat


def first_closes(rows: list[dict], hist=None) -> None:
    """상장 첫날 종가(분할 조정)와 지금 값의 차이(%) → r['first_close'], r['vs_first']. 실패한 종목은 비워 둔다."""
    if hist is None:
        import yfinance as yf

        def hist(t, start, end):
            return yf.Ticker(t).history(start=start, end=end, auto_adjust=True)
    for r in rows:
        d0 = r.get("listed") or r.get("ftd")
        if not d0 or not r.get("price"):
            continue
        try:
            start = dt.date.fromisoformat(str(d0)[:10])
            h = hist(r["t"], start.isoformat(), (start + dt.timedelta(days=12)).isoformat())
            close = float(h["Close"].dropna().iloc[0]) if len(h) else None
        except Exception:  # noqa: BLE001
            close = None
        if close and close > 0:
            r["first_close"] = close
            r["vs_first"] = (r["price"] / close - 1) * 100


def _num(v: Any) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f or f in (float("inf"), float("-inf")) else f


def _bs_values(bs) -> dict[str, float | None]:
    def first(*names):
        for nm in names:
            if nm in bs.index and len(bs.columns):
                v = _num(bs.loc[nm].iloc[0])
                if v is not None:
                    return v
        return None
    return {"equity": first("Stockholders Equity", "Common Stock Equity"),
            "total_equity": first("Total Equity Gross Minority Interest", "Stockholders Equity"),
            "liab": first("Total Liabilities Net Minority Interest", "Total Liabilities")}


def _exchange_tz(mkt: str):
    """거래소 시간대 — 미국은 서머타임까지(zoneinfo). 없으면 고정 시차로."""
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo("Asia/Seoul" if mkt == "KR" else "America/New_York")
    except Exception:  # noqa: BLE001
        return dt.timezone(dt.timedelta(hours=9 if mkt == "KR" else -5))


def build_row(base: dict, info: dict, bs: dict) -> dict[str, Any]:
    """야후 info·재무상태표 → investor_rules 가 기대하는 한 줄. 이상한 값은 None 으로 둔다."""
    g = lambda k: _num(info.get(k))  # noqa: E731
    pct = lambda k: (g(k) * 100) if g(k) is not None else None  # noqa: E731
    price = g("currentPrice") or g("regularMarketPrice")
    # 시가총액 = 지금 가격 × 상장주식수(한국). 목록의 시총은 순위용이라 어제 값일 수 있다. NaN 은 '없음'으로 본다
    shares = _num(base.get("shares"))
    mcap = (price * shares) if price and shares else (_num(base.get("mcap")) or g("marketCap"))
    eq, teq, liab = bs.get("equity"), bs.get("total_equity") or bs.get("equity"), bs.get("liab")
    pbr = (mcap / eq) if mcap and eq and eq > 0 else None
    roe = pct("returnOnEquity")
    per = g("trailingPE") if base["mkt"] == "US" else None
    # 한국은 야후가 PER 을 주지 않는다. 시가총액 ÷ 최근 4분기 순이익(지배주주)이 표준 정의이고,
    # PBR ÷ ROE 는 자본이 크게 변한 회사에서 어긋난다(2026-12-14: 인적분할로 자본이 줄어든 삼성바이오로직스가
    # 42배인데 59배로 나왔다 — ROE 는 평균 자본, PBR 은 지금 자본으로 계산되기 때문). 순이익을 못 받을 때만 그 방식을 쓴다.
    ni = g("netIncomeToCommon")
    fin_cur0, trade_cur0 = info.get("financialCurrency"), info.get("currency")
    same_cur = not (fin_cur0 and trade_cur0 and str(fin_cur0).upper() != str(trade_cur0).upper())
    if per is None and base["mkt"] == "KR" and ni and mcap and same_cur:
        per = (mcap / ni) if ni > 0 else None
    elif per is None and pbr and roe and roe > 0:
        per = pbr / (roe / 100)
    if per is not None and not (0 < per < 1000):
        per = None
    debt = (liab / teq * 100) if liab is not None and teq and teq > 0 else None
    rate = g("trailingAnnualDividendRate")
    div = (rate / price * 100) if rate and price else None
    if div is not None and div > 25:
        div = None
    fcf = g("freeCashflow")
    ev = g("enterpriseToEbitda")
    rel = lambda a, b: ((a / b - 1) * 100) if a and b else None  # noqa: E731
    # 가격의 실제 날짜 — 지수 시세가 하루 늦게 들어오는 날이 있어(2026-12-08: 코스피 12/4, 종목 12/7) 종목 것을 쓴다
    # 장 마감 전에 받은 값이면 '장중'으로 적는다(수동 실행은 장중에 돌 수 있다 — 2026-12-08 12:46 실행이 '종가'로 표시됐다)
    px_date, px_hm, px_live = None, None, False
    if g("regularMarketTime"):
        try:
            local = dt.datetime.fromtimestamp(g("regularMarketTime"), _exchange_tz(base["mkt"]))
            px_date, px_hm = local.date().isoformat(), local.strftime("%H:%M")
            px_live = (local.hour, local.minute) < ((15, 30) if base["mkt"] == "KR" else (16, 0))
        except (OverflowError, OSError, ValueError):
            px_date = None
    cash, tdebt = g("totalCash"), g("totalDebt")
    fcf_y = (fcf / mcap * 100) if fcf is not None and mcap else None
    rev_g, eps_g = pct("revenueGrowth"), pct("earningsGrowth")
    rev = g("totalRevenue")
    # 매출은 재무 통화(엔·위안), 시가총액은 거래 통화(달러)로 온다 — 다르면 PSR 을 계산하지 않는다
    fin_cur, trade_cur = info.get("financialCurrency"), info.get("currency")
    cur_ok = not (fin_cur and trade_cur and str(fin_cur).upper() != str(trade_cur).upper())
    # 2026-12-07 첫 실행: 전년 이익이 거의 0 이던 회사의 '+6,910%', 자본이 바닥난 회사의 'ROE 2,679%',
    # 보험사의 'FCF 수익률 279%' 가 선별 1위로 올라왔다. 기저효과·업종 특성이라 비교에 쓰지 않는다.
    keep = lambda v, lo, hi: v if v is not None and lo <= v <= hi else None  # noqa: E731
    roe, rev_g, eps_g, fcf_y = keep(roe, -100, 150), keep(rev_g, -95, 500), keep(eps_g, -95, 500), keep(fcf_y, -50, 50)
    sector = info.get("sector") or base.get("sector_hint")
    net_cash = bool(cash is not None and tdebt is not None and cash > tdebt)
    if sector == "Financial Services":
        # 은행·보험의 부채는 영업 재료라 부채비율·현금흐름을 다른 업종과 견줄 수 없다
        debt, fcf_y, net_cash = None, None, False
    return {
        "t": base["t"], "code": base["code"], "name": base["name"], "mkt": base["mkt"],
        "sector": sector, "industry": info.get("industry"), "price": price, "px_date": px_date, "px_hm": px_hm,
        "px_live": px_live, "mcap": mcap,
        "biz": str(info.get("longBusinessSummary") or "")[:1200],
        "per": per, "pbr": pbr, "roe": roe, "debt": debt, "opm": pct("operatingMargins"),
        "rev_g": rev_g, "eps_g": eps_g, "div": div, "fcf_y": fcf_y,
        "ev_ebitda": ev if ev is not None and 0 < ev < 200 else None, "beta": g("beta"),
        "chg52": pct("52WeekChange"), "vs50": rel(price, g("fiftyDayAverage")),
        "vs200": rel(price, g("twoHundredDayAverage")), "off_hi": rel(price, g("fiftyTwoWeekHigh")),
        "off_lo": rel(price, g("fiftyTwoWeekLow")), "net_cash": net_cash,
        # 최근 상장 스타트업 칸(2026-12-08)에 쓰는 값 — 매출·PSR·첫 거래일·설립 연도·직원 수
        "rev": rev, "ps": (mcap / rev) if mcap and rev and rev > 0 and cur_ok else None, "ftd": _first_trade(info),
        "cur_ok": cur_ok,
        "founded": founded_year(info.get("longBusinessSummary")), "emp": g("fullTimeEmployees"),
        **{k: base[k] for k in ("listed", "dept", "deal") if base.get(k) is not None},
    }


_FOUNDED = re.compile(r"(?:founded|incorporated|established) in (\d{4})", re.I)


def founded_year(summary: Any) -> int | None:
    """야후 기업 개요의 'was founded in 2015' → 2015. 여러 번 나오면 가장 이른 해(전신 회사가 있으면 그쪽)."""
    years = [int(y) for y in _FOUNDED.findall(str(summary or "")) if 1800 <= int(y) <= 2100]
    return min(years) if years else None


def _first_trade(info: dict) -> str | None:
    ms = _num(info.get("firstTradeDateMilliseconds")) or ((_num(info.get("firstTradeDateEpochUtc")) or 0) * 1000)
    if not ms:
        return None
    try:
        return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).date().isoformat()
    except (OverflowError, OSError, ValueError):
        return None


def load_cache() -> dict:
    try:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def fetch_rows(universe: list[dict], cache: dict, today: dt.date,
               stop_after: int = STOP_AFTER_FAILS) -> tuple[list[dict], dict]:
    import yfinance as yf
    rows, fails, stats = [], 0, {"ok": 0, "fail": 0, "bs_new": 0, "stopped": False}
    for base in universe:
        if fails >= stop_after:
            stats["stopped"] = True
            break
        try:
            tk = yf.Ticker(base["t"])
            info = tk.info or {}
            if not (info.get("currentPrice") or info.get("regularMarketPrice")):
                raise ValueError("가격 없음")
            c = cache.get(base["t"]) or {}
            fresh = c.get("date") and (today - dt.date.fromisoformat(c["date"])).days < BS_TTL_DAYS
            if not fresh:
                vals = _bs_values(tk.balance_sheet)
                if vals["equity"] is not None:
                    cache[base["t"]] = {"date": today.isoformat(), **vals}
                    c = cache[base["t"]]
                    stats["bs_new"] += 1
            rows.append(build_row(base, info, c))
            stats["ok"] += 1
            fails = 0
        except Exception as exc:  # noqa: BLE001 — 한 종목 실패가 전체를 막지 않는다
            fails += 1
            stats["fail"] += 1
            if stats["fail"] <= 5:
                print(f"  [{base['t']}] {type(exc).__name__}: {str(exc)[:80]}", file=sys.stderr)
    return rows, stats


# ── 2. 테마·지수·ETF ─────────────────────────────────────────────────────
def kr_etf_lookup() -> dict[str, tuple[str, float]]:
    import FinanceDataReader as fdr
    df = fdr.StockListing("ETF/KR")
    return {str(n): (str(s), float(m or 0)) for n, s, m in zip(df["Name"], df["Symbol"], df["MarCap"])}


def resolve_kr(names: list[str], lookup: dict[str, tuple[str, float]]) -> tuple[str, str] | None:
    """이름 후보 → (ETF 이름, 코드). 정확히 같은 이름을 먼저, 없으면 이름에 단서가 든 것 중 가장 큰 것."""
    exact = [(lookup[n][1], n) for n in names if n in lookup]
    if exact:
        n = max(exact)[1]
        return n, lookup[n][0]
    part = [(m, n) for n, (s, m) in lookup.items() if any(k in n for k in names)
            and "레버리지" not in n and "인버스" not in n and "선물" not in n]
    if part:
        n = max(part)[1]
        return n, lookup[n][0]
    return None


def returns(series) -> dict[str, float | None]:
    s = series.dropna()
    if len(s) < 2:
        return {}
    last = float(s.iloc[-1])

    def back(k):
        return round((last / float(s.iloc[-1 - k]) - 1) * 100, 1) if len(s) > k else None
    tail = [float(v) for v in list(s.iloc[-200:])] if len(s) >= 200 else []
    vs200 = round((last / (sum(tail) / len(tail)) - 1) * 100, 1) if tail else None
    return {"last": last, "d1": back(1), "w1": back(5), "m1": back(21), "m3": back(63),
            "y1": round((last / float(s.iloc[0]) - 1) * 100, 1), "vs200": vs200, "date": str(s.index[-1].date())}


def _last_quote(t: str) -> dict[str, Any] | None:
    """야후 개별 시세 — 마지막 값과 그 거래일."""
    import yfinance as yf
    info = yf.Ticker(t).info or {}
    v, at = _num(info.get("regularMarketPrice")), _num(info.get("regularMarketTime"))
    if v is None or not at:
        return None
    return {"date": dt.datetime.fromtimestamp(at, _exchange_tz("US")).date(), "Close": v,
            "High": _num(info.get("regularMarketDayHigh")) or v, "Low": _num(info.get("regularMarketDayLow")) or v}


def catch_up(bars, t: str, quote=None, now: dt.datetime | None = None):
    """미국 일봉에 마지막으로 끝난 장이 아직 없으면 개별 시세로 하루를 잇는다. bars: 종가 Series 또는 고가·저가·종가 DataFrame.
    2026-12-16·23 저녁: 종목 시세는 전날 종가까지 왔는데 지수·테마 ETF 일봉은 그 전날에서 멈춰 있었다."""
    import pandas as pd
    if not len(bars) or t.endswith((".KS", ".KQ", "=X")) or t.startswith(("^KS", "^KQ")) or not hasattr(bars.index[-1], "date"):
        return bars
    ny = (now or dt.datetime.now(dt.timezone.utc)).astimezone(_exchange_tz("US"))
    done = ny.date() - dt.timedelta(days=0 if (ny.hour, ny.minute) >= (16, 0) else 1)
    while done.weekday() >= 5:
        done -= dt.timedelta(days=1)
    last = bars.index[-1].date()
    if last >= done:
        return bars
    try:
        q = (quote or _last_quote)(t)
    except Exception:  # noqa: BLE001 — 못 이으면 받은 데까지만
        q = None
    if not q or not last < q["date"] <= done:       # 휴장이었거나, 지금 열려 있는 장의 값
        return bars
    day = [pd.Timestamp(q["date"])]
    add = pd.Series([q["Close"]], index=day) if isinstance(bars, pd.Series) else pd.DataFrame([{c: q.get(c) for c in bars.columns}], index=day)
    return pd.concat([bars, add])


def fetch_prices(tickers: list[str], dl=None, quote=None, now: dt.datetime | None = None) -> dict[str, dict]:
    if dl is None:
        import yfinance as yf

        def dl(ts):
            return yf.download(ts, period="1y", progress=False, auto_adjust=True, threads=False)["Close"]
    df = dl(sorted(set(tickers)))
    return mark_live({t: returns(catch_up(df[t].dropna(), t, quote, now)) for t in df.columns}, now)


def fetch_ohlc(tickers: list[str], dl=None, quote=None) -> dict[str, dict]:
    """픽 종목의 1년 일봉(고가·저가·종가) → technicals.analyze() — 기술 신호·ATR 손절에 쓴다. 실패한 종목은 빠진다."""
    import technicals as T
    tickers = sorted(set(tickers))
    if not tickers:
        return {}
    if dl is None:
        import yfinance as yf

        def dl(ts):
            return yf.download(ts, period="1y", interval="1d", progress=False, auto_adjust=True, threads=False,
                               group_by="ticker")
    df = dl(tickers)
    out: dict[str, dict] = {}
    for t in tickers:
        try:
            sub = df[t] if t in getattr(df.columns, "levels", [[]])[0] else df
            sub = catch_up(sub.dropna(subset=["Close"]), t, quote)
            a = T.analyze(list(sub["Close"]), list(sub["High"]), list(sub["Low"]))
        except Exception:  # noqa: BLE001
            a = None
        if a:
            out[t] = a
    return out


def tech_brief(t: dict | None) -> dict[str, Any] | None:
    """페이지·JSON 에 남길 기술 신호 요약(전체 계산값은 계획에만 쓴다)."""
    import technicals as T
    if not t:
        return None
    rt = t.get("rating") or {}
    return {"line": T.summary_text(t), "rsi": round(t["rsi"], 1) if t.get("rsi") is not None else None,
            "rating": rt.get("label"), "setups": t.get("setups") or [],
            "atr_pct": round(t["atr_pct"], 2) if t.get("atr_pct") is not None else None}


def attach_plans(picks: dict, holds: dict, by_t: dict, ctx: dict, issues: dict, techs: dict, facts: dict | None = None) -> None:
    """픽마다 실행 계획·반대 논리·기술 신호를 붙인다(설치한 스킬의 방법을 거장 원칙대로 — 2026-12-08)."""
    for m in ("KR", "US"):
        for group in (picks.get(m, {}), holds.get(m, {})):
            for pid, ps in group.items():
                for x in ps:
                    r, t = by_t.get(x["t"], {}), techs.get(x["t"])
                    x["tech"] = tech_brief(t)
                    x["plan"] = R.trade_plan(pid, r, t, ctx.get(m, {}), (facts or {}).get(x["t"]))
                    x["bear"] = R.bear_case(r, t, issues.get(x["t"]), ctx.get(m, {}))


def mark_live(prices: dict, now: dt.datetime | None = None) -> dict:
    """장 마감 전에 받은 일봉의 마지막 값은 종가가 아니다 → 'live' 로 표시해 화면에 '장중'이라 적는다.
    2026-12-08: 12:26 KST 수동 실행에서 한국 테마 ETF 가 '12/8 종가'로 나왔다(종목 시세는 이미 '장중'으로 표시)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    for t, v in prices.items():
        if not isinstance(v, dict) or not v.get("date"):
            continue
        kr = str(t).endswith((".KS", ".KQ")) or str(t).startswith(("^KS", "^KQ"))
        local = now.astimezone(_exchange_tz("KR" if kr else "US"))
        v["live"] = (str(v["date"]) == local.date().isoformat()
                     and (local.hour, local.minute) < ((15, 30) if kr else (16, 0)))
    return prices


def kr_index_fallback(market: dict, prices: dict, today: dt.date, reader=None) -> dict:
    """야후의 코스피·코스닥 시세가 국내 ETF 시세보다 늦으면 FinanceDataReader(KRX) 지수로 바꾼다.
    2026-12-08: 야후 ^KS11 이 12/4 에 멈춰 12/4 의 -5% 를 '오늘'로 보여 줬다(국내 ETF 는 12/7 까지 있었다)."""
    kr_dates = [str(v.get("date")) for t, v in prices.items() if str(t).endswith(".KS") and v.get("date")]
    if not kr_dates:
        return market
    asof = max(kr_dates)
    if reader is None:
        import FinanceDataReader as fdr
        reader = fdr.DataReader
    out = dict(market)
    for name, code in (("코스피", "KS11"), ("코스닥", "KQ11")):
        have = str(out.get(name, {}).get("date") or "")
        if have >= asof:
            continue
        try:
            got = returns(reader(code, (today - dt.timedelta(days=370)).isoformat())["Close"])
        except Exception as exc:  # noqa: BLE001 — 못 받으면 야후 값을 그대로 두고 페이지에 날짜를 붙인다
            print(f"  {name} 지수 보완 실패 — {type(exc).__name__}: {str(exc)[:80]}", file=sys.stderr)
            continue
        if str(got.get("date") or "") > have:
            print(f"  {name}: 야후 {have or '없음'} → KRX {got['date']}")
            out[name] = got
    return out


def _recent_reports(today: dt.date, days: int = 7) -> list[dict]:
    try:
        d = json.loads(REPORTS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    # reports.json 은 {"reports": [...], ...} 모양이다. 다른 목록(문자열 목록 등)을 집지 않게 이름으로 찾고,
    # 그래도 사전이 아닌 항목은 건너뛴다(2026-12-07 첫 실행이 여기서 멈췄다).
    items = d if isinstance(d, list) else d.get("reports") or d.get("items") or []
    since = (today - dt.timedelta(days=days)).isoformat()
    return [x for x in items if isinstance(x, dict) and str(x.get("date", "")) >= since]


def report_buzz(today: dt.date, words: dict[str, list[str]]) -> dict[str, int]:
    recent = [f"{x.get('title', '')} {x.get('summary', '')}" for x in _recent_reports(today)]
    return {theme: sum(1 for t in recent if any(w in t for w in ws)) for theme, ws in words.items()}


def report_hits(today: dt.date, patterns: dict[str, str], limit: int = 5) -> dict[str, list[dict]]:
    """테마마다 그 테마를 다룬 최근 7일 리포트(제목에 나온 것 먼저, 최신순) — 페이지에 링크로 단다."""
    recent = _recent_reports(today)
    out: dict[str, list[dict]] = {}
    for theme, pat in patterns.items():
        rx = re.compile(pat)
        hits = []
        for x in recent:
            in_title = bool(rx.search(str(x.get("title", ""))))
            if in_title or rx.search(str(x.get("summary", ""))):
                hits.append((in_title, str(x.get("date", "")), {"title": str(x.get("title", "")),
                                                               "url": str(x.get("url", "")),
                                                               "date": str(x.get("date", ""))}))
        hits.sort(key=lambda h: (h[0], h[1]), reverse=True)
        out[theme] = [h[2] for h in hits[:limit]]
        out[theme + "#n"] = len(hits)          # 전체 건수(목록은 limit 개까지만)
    return out


def etf_source(code: str, mkt: str) -> str:
    """ETF 시세를 사람이 확인할 수 있는 페이지 — 한국은 네이버 금융, 미국은 야후 파이낸스."""
    if mkt == "KR":
        return f"https://finance.naver.com/item/main.naver?code={urllib.parse.quote(code)}"
    return f"https://finance.yahoo.com/quote/{urllib.parse.quote(code)}"


def news_search(query: str, mkt: str) -> str:
    hl = "hl=ko&gl=KR&ceid=KR:ko" if mkt == "KR" else "hl=en-US&gl=US&ceid=US:en"
    return f"https://news.google.com/search?q={urllib.parse.quote(query)}&{hl}"


def theme_rows(today: dt.date, prices: dict, kr_map: dict[str, tuple[str, str]]) -> dict[str, list[dict]]:
    pats = {name: R.THEME_PATTERNS[name] for name, _ in R.KR_THEMES}
    us_pats = {name: R.THEME_PATTERNS[R.US_PATTERN_KEY.get(name, name)] for name, _ in R.US_THEMES}
    kr_hits, us_hits = report_hits(today, pats), report_hits(today, us_pats)
    out: dict[str, list[dict]] = {"KR": [], "US": []}
    for name, _ in R.KR_THEMES:
        hit = kr_map.get(name)
        p = prices.get(f"{hit[1]}.KS", {}) if hit else {}
        if p.get("m1") is not None:
            out["KR"].append({"name": name, "etf": hit[0], "code": hit[1], **p, "buzz": kr_hits.get(name + "#n", 0),
                              "reports": kr_hits.get(name, []), "src": etf_source(hit[1], "KR"),
                              "news": news_search(R.THEME_QUERY.get(name, f"{name} 주가"), "KR")})
    for name, tk in R.US_THEMES:
        p = prices.get(tk, {})
        if p.get("m1") is not None:
            out["US"].append({"name": name, "etf": tk, "code": tk, **p, "buzz": us_hits.get(name + "#n", 0),
                              "reports": us_hits.get(name, []), "src": etf_source(tk, "US"),
                              "news": news_search(f"{tk} ETF", "US")})
    for k in out:
        out[k].sort(key=lambda x: x["m1"], reverse=True)
    return out


def etf_picks(prices: dict, kr_lookup: dict) -> dict[str, dict]:
    def kr(names):
        hit = resolve_kr(names, kr_lookup) if names else None
        return (hit[0], hit[1], prices.get(f"{hit[1]}.KS", {})) if hit else None
    dalio = {"KR": [], "US": []}
    for role, w, us, krn in R.ALL_WEATHER:
        dalio["US"].append({"role": role, "weight": w, "name": us, "code": us, **prices.get(us, {})})
        k = kr(krn)
        if k:
            dalio["KR"].append({"role": role, "weight": w, "name": k[0], "code": k[1], **k[2]})
        else:     # 국내 상장 대응 ETF 가 없으면 미국 ETF 로 채운다(원자재 등)
            dalio["KR"].append({"role": role, "weight": w, "name": us, "code": us, **prices.get(us, {})})
    bogle = {"KR": [], "US": []}
    k = kr(R.BOGLE["KR"])
    if k:
        bogle["KR"].append({"name": k[0], "code": k[1], **k[2]})
    for us in R.BOGLE["US"][:1]:
        bogle["US"].append({"name": us, "code": us, **prices.get(us, {})})
    return {"dalio": dalio, "bogle": bogle}


def consensus(picks: dict[str, dict[str, list[dict]]], min_n: int = 3, top: int = 6) -> dict[str, list[dict]]:
    """시장별로 거장 여럿이 함께 고른 종목 — 학파가 다른 거장이 겹칠수록 위로."""
    out: dict[str, list[dict]] = {}
    for m, by in picks.items():
        seen: dict[str, dict] = {}
        for pid, ps in by.items():
            for x in ps:
                e = seen.setdefault(x["t"], {"t": x["t"], "name": x["name"], "code": x["code"], "m": x.get("m"),
                                             "who": []})
                e["who"].append(pid)
        rows = [dict(e, camps=len({R.BY_ID[w]["camp"] for w in e["who"]})) for e in seen.values()
                if len(e["who"]) >= min_n]
        rows.sort(key=lambda e: (len(e["who"]), e["camps"]), reverse=True)
        out[m] = rows[:top]
    return out


# ── 4. 페이지 ────────────────────────────────────────────────────────────
E = html.escape


def _cls(v: float | None) -> str:
    return "" if v is None else ("up" if v > 0 else "down" if v < 0 else "")


def _chg(v: float | None, nd: int = 1) -> str:
    if v is None:
        return '<span class="chg">—</span>'
    arrow = "▲" if v > 0 else "▼" if v < 0 else "–"
    return f'<span class="chg {_cls(v)}">{arrow} {abs(v):,.{nd}f}%</span>'


PHOTO_DIR = ROOT / "site" / "assets" / "investors" / "photos"
_PHOTO_CACHE: dict[str, dict] = {}


def photos() -> dict[str, dict]:
    """거장 사진 출처(credits.json) — investor_photos.py 가 자유 이용 사진만 받아 적어 둔다. 없으면 빈 사전."""
    if "v" not in _PHOTO_CACHE:
        try:
            got = json.loads((PHOTO_DIR / "credits.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            got = {}
        # 사람이 그 인물이 맞다고 확인한 파일(investor_photos.PREFER)만 쓴다 — 자동으로 받은 사진이 동명이인일 수 있다
        # (2026-12-08: 요청 제한 때 공용 검색이 남북전쟁 병적부 'Edward Bogle' 문서를 골랐다)
        try:
            from investor_photos import PREFER
        except Exception:  # noqa: BLE001
            PREFER = {}
        _PHOTO_CACHE["v"] = {k: v for k, v in got.items() if v.get("file") and v.get("file") == PREFER.get(k)
                             and (PHOTO_DIR / f"{k}.{v.get('ext', 'jpg')}").exists()}
    return _PHOTO_CACHE["v"]


def _avatar(p: dict, size: str = "md") -> str:
    """실물 사진(위키미디어 공용 자유 이용 사진, 출처는 맨 아래) + 투자 방식 배지. 사진이 없으면 이름 첫 글자.
    2026-12-08 사용자 요청 — '캐리커처 상태가 심각하다, 실물 사진으로'. size: lg(토론) · md(카드) · sm(얼굴 줄)."""
    color = R.CAMPS.get(p.get("camp"), ("", "#0284c7"))[1]
    mark, label = R.PROPS.get(p["id"], ("", ""))
    prop = (f'<i class="prop" title="{E(label)}" aria-hidden="true">{E(mark)}</i>' if mark and size != "sm" else "")
    ph = photos().get(p["id"])
    if not ph:
        return (f'<span class="ava letter {size}" style="--c:{color}" role="img" aria-label="{E(p["name"])}">'
                f'{E(p["mark"])}{prop}</span>')
    px = {"lg": 62, "md": 46, "sm": 34}.get(size, 46)
    return (f'<span class="ava photo {size}" style="--c:{color}"><img src="../assets/investors/photos/{E(p["id"])}.'
            f'{E(ph.get("ext", "jpg"))}" alt="{E(p["name"])}" width="{px}" height="{px}" loading="lazy" '
            f'decoding="async">{prop}</span>')


def render_photo_credits() -> str:
    """사진 출처 — 자유 이용 라이선스의 조건(저작자·라이선스·원본 표기)을 지킨다."""
    ph = photos()
    if not ph:
        return ""
    lis = []
    for p in R.INVESTORS:
        c = ph.get(p["id"])
        if not c:
            continue
        lic = E(c.get("license", ""))
        lu = str(c.get("license_url") or "")
        lic_html = f'<a href="{E(lu)}" target="_blank" rel="noopener">{lic}</a>' if lu.startswith("https://") else lic
        src = str(c.get("src") or "")
        src_html = f' · <a href="{E(src)}" target="_blank" rel="noopener">원본</a>' if src.startswith("https://") else ""
        lis.append(f'<li><b>{E(p["name"])}</b> {E(c.get("author", ""))} · {lic_html}{src_html}</li>')
    missing = [p["name"] for p in R.INVESTORS if p["id"] not in ph]
    miss = (f'<p class="credit-miss">{E(", ".join(missing))}: 자유롭게 쓸 수 있는 사진을 찾지 못해 이름 첫 글자로 표시합니다.</p>'
            if missing else "")
    return (f'<details class="credits"><summary>사진 출처 (위키미디어 공용 · 자유 이용 라이선스)</summary>'
            f'<p>얼굴 부분만 정사각형으로 잘라 줄였습니다. 사진 속 인물은 이 페이지의 가상 대화와 무관합니다.</p>'
            f'<ul>{"".join(lis)}</ul>{miss}</details>')


def render_market(market: dict, asof: dict | None = None) -> str:
    """지수 띠. 지수 시세가 그 시장 기준일보다 늦게 들어왔으면 날짜를 붙인다(하루 전 등락을 오늘 것으로 읽지 않게)."""
    asof = asof or {}
    cells = []
    for name, v in market.items():
        if v.get("last") is None:
            continue
        nd = 2 if name in ("미 10년물", "VIX") else 1 if name == "원/달러" else 2
        mk = "KR" if name in KR_IDX else "US" if name in US_IDX else ""
        if name == "미 10년물":       # 금리는 '몇 % 변했나'가 아니라 '몇 %p 변했나'로(5.00%→5.02% 는 +0.02%p)
            import macro as M
            pp = M.pp_change(v["last"], v.get("d1"))
            chg = (f'<span class="chg {_cls(pp)}">{"▲" if pp > 0 else "▼" if pp < 0 else "–"} {abs(pp):.2f}%p</span>'
                   if pp is not None else '<span class="chg">—</span>')
            cells.append(f'<li><span class="mk-name">{E(name)}</span><span class="mk-val">{v["last"]:.2f}%</span>{chg}</li>')
            continue
        stale = bool(mk and v.get("date") and asof.get(mk) and str(v["date"]) < str(asof[mk]))
        tag = f'<small class="mk-date">{E(_close_label(v["date"]).replace(" 종가", ""))} 기준</small>' if stale else ""
        cells.append(f'<li><span class="mk-name">{E(name)}</span><span class="mk-val">{v["last"]:,.{nd}f}</span>'
                     f'{_chg(v.get("d1"), 2)}{tag}</li>')
    return f'<ul class="market-strip" aria-label="오늘의 지수">{"".join(cells)}</ul>'


def render_debate(res: dict) -> str:
    """① 경제 뉴스를 거장의 원칙으로 읽은 정리(news_debate) ② 오늘의 한 종목 — 한 회사를 두고 찬성·보류·반대가 맞붙는 토론(deep_dive)."""
    import deep_dive
    import news_debate as N
    news_html, dive_html = N.render(res.get("news"), _avatar), deep_dive.render(res.get("dive"), _avatar, res.get("dive_log"))
    if not (news_html or dive_html):
        return ""
    nav = ('<nav class="talk-nav" aria-label="토론 안에서 이동"><a href="#talk-news">📰 경제 뉴스</a>'
           '<a href="#talk-stock">🔬 오늘의 한 종목</a></nav>' if news_html and dive_html else "")
    return (f'<section class="comic" aria-labelledby="comic-h"><h2 id="comic-h">오늘의 토론</h2>'
            f'<p class="fiction" role="note">⚠️ 가상 대화 — 실제 인물의 발언이 아닙니다. 각 거장의 알려진 투자 원칙을 '
            f'오늘 {"뉴스와 " if news_html else ""}숫자에 대입해 AI가 쓴 글입니다.</p>'
            f'{nav}{render_legend()}{news_html}{dive_html}</section>')


def render_legend() -> str:
    """얼굴 테두리 색 = 투자 성향(학파). 누가 어느 쪽인지 이름까지 적는다."""
    items = []
    for key, (label, color) in R.CAMPS.items():
        names = " · ".join(p["short"] for p in R.INVESTORS if p["camp"] == key)
        items.append(f'<li style="--c:{color}"><i aria-hidden="true"></i><b>{E(label)}</b> {E(names)}</li>')
    items.append('<li class="legend-link"><a href="#styles-h">성향이 뭔지 쉽게 보기 ↓</a></li>')
    return '<ul class="camp-legend" aria-label="투자 성향 색 구분">' + "".join(items) + "</ul>"


def render_themes(themes: dict) -> str:
    """테마 = 대표 ETF 의 1개월 수익률. 출처를 확인할 수 있게 ETF 시세 페이지·이 사이트 리포트·뉴스 검색을 링크한다
    (2026-12-08 사용자 요청 — '리포트가 없는 것도 있고 출처가 확인이 안 된다')."""
    def col(m: str, title: str) -> str:
        rows = themes.get(m, [])
        if not rows:
            return f'<div class="theme-col"><h3>{title}</h3><p class="empty">테마 가격을 받지 못했습니다.</p></div>'
        span = max(abs(x["m1"]) for x in rows) or 1

        def li(x):
            w = min(abs(x["m1"]) / span * 100, 100)
            src = str(x.get("src") or "")
            etf = (f'<a href="{E(src)}" target="_blank" rel="noopener">{E(x["etf"])}</a>'
                   if src.startswith("https://") else E(x["etf"]))
            date = f" · {_close_label(x['date'])}" if x.get("date") else ""
            if x.get("live"):
                date = date.replace("종가", "장중")
            reps = x.get("reports") or []
            if reps:
                more = x.get("buzz", len(reps))
                lis = "".join(f'<li><a href="../news/{E(r["url"])}">{E(r["title"])}</a><span>{E(r["date"][5:].replace("-", "/"))}</span></li>'
                              for r in reps if r.get("url"))
                rep = (f'<details class="th-rep"><summary>이 사이트 리포트 {more}건</summary><ul>{lis}</ul>'
                       + (f'<p class="th-more">최근 {len(reps)}건만 보여 줍니다</p>' if more > len(reps) else "")
                       + '</details>')
            else:
                news = str(x.get("news") or "")
                link = (f' · <a href="{E(news)}" target="_blank" rel="noopener">관련 뉴스 검색</a>'
                        if news.startswith("https://") else "")
                rep = f'<p class="th-none">최근 7일 이 사이트 리포트 없음{link}</p>'
            return (f'<li><span class="th-name">{E(x["name"])}</span>'
                    f'<span class="bar {_cls(x["m1"])}"><i style="width:{w:.0f}%"></i></span>'
                    f'{_chg(x["m1"])}<span class="th-etf">{etf} · 1주 {R.fp(x.get("w1"), 1, True)}{E(date)}</span>'
                    f'<div class="th-src">{rep}</div></li>')
        hot, cold = rows[:5], rows[-3:] if len(rows) > 5 else []
        cold_html = (f'<p class="th-sub">식은 테마 — 역발상 투자자들이 보는 곳</p><ul class="themes">{"".join(map(li, cold))}</ul>'
                     if cold else "")
        return (f'<div class="theme-col"><h3>{title}</h3><p class="th-sub">달아오른 테마 (1개월 수익률)</p>'
                f'<ul class="themes">{"".join(map(li, hot))}</ul>{cold_html}</div>')
    return (f'<section class="theme-wrap" aria-labelledby="theme-h"><h2 id="theme-h">주목할 테마</h2>'
            f'<p class="comic-note">수익률은 테마를 대표하는 ETF 의 종가(야후 파이낸스, 장중에 만든 날은 장중 값)로 계산합니다 — ETF 이름을 누르면 시세 페이지'
            f'(한국은 네이버 금융, 미국은 야후 파이낸스)가 열립니다. 아래 리포트는 이 사이트가 최근 7일 정리한 영상 리포트 중 그 테마를 '
            f'다룬 것이고, 없으면 뉴스 검색으로 이어 둡니다.</p>'
            f'<div class="theme-grid">{col("KR", "한국")}{col("US", "미국")}</div></section>')


def _close_label(date: str) -> str:
    """'2026-12-07' → '12/7 종가'."""
    try:
        d = dt.date.fromisoformat(str(date)[:10])
    except ValueError:
        return "종가"
    return f"{d.month}/{d.day} 종가"


def _price(m: dict | None, date: str) -> str:
    m = m or {}
    when = _close_label(m.get("px_date") or date)
    if m.get("px_live") and m.get("px_hm"):
        when = when.replace("종가", f"{m['px_hm']} 장중")
    return (f'<span class="px"><span class="px-l">현재가</span><b>{E(R.price_text(m.get("price"), m.get("mkt") or ""))}</b>'
            f'<small>{E(when)}</small></span>')


def _metric_grid(m: dict | None, pid: str = "") -> str:
    """모든 픽에 같은 칸을 다 보여 준다. 그 거장이 실제로 보는 칸은 굵게(key)."""
    if not m:
        return ""
    keys = R.KEY_METRICS.get(pid, set())
    cells = "".join(f'<div class="mc{" key" if k in keys else ""}"><dt>{E(label)}</dt>'
                    f'<dd>{E(R.metric_text(m.get(k), kind))}</dd></div>' for k, label, kind in R.METRICS)
    return f'<dl class="mgrid" aria-label="지표">{cells}</dl>'


def _sources(issues: list[dict], limit: int = 3) -> str:
    lis = []
    for x in issues[:limit]:
        url = str(x.get("url") or "")
        if not url.startswith(("https://", "http://", "../news/")):     # 피드가 준 이상한 링크는 걸지 않는다
            url = ""
        tgt = ' target="_blank" rel="noopener"' if url.startswith("http") else ""
        label = E(x.get("text") or x.get("title", ""))
        link = f'<a href="{E(url)}"{tgt}>{label}</a>' if url else label
        orig = (f'<span class="orig">원문: {E(x["title"])}</span>'
                if x.get("text") and x.get("title") and x["text"] != x["title"] else "")
        lis.append(f'<li><span class="sev {E(x.get("sev", ""))}">{E(R.SEV_KO.get(x.get("sev"), ""))}</span>'
                   f'<span class="icat">{E(x.get("cat", ""))}</span>{link}'
                   f'<span class="isrc">{E(x.get("source", ""))} · {E(str(x.get("date", ""))[5:].replace("-", "/"))}</span>{orig}</li>')
    return f'<ul class="issue-src">{"".join(lis)}</ul>'


def _issue_box(view: dict | None, pid: str, issues: list[dict]) -> str:
    if not view:
        return ""
    who = R.BY_ID[pid]["short"]
    return (f'<div class="issue {E(view["act"])}"><p class="issue-h"><b>⚠ 사회적 이슈</b></p>{_sources(issues)}'
            f'<p class="issue-view"><b>{E(who)}의 판단 — {E(R.ACT_KO[view["act"]])}</b> {E(view["text"])}</p></div>')


def _tech_bear(x: dict) -> str:
    """스타트업 카드 — 기술 신호 한 줄과 반대 논리(TradingAgents 의 약세 연구원 자리)."""
    tech, bear = x.get("tech") or {}, x.get("bear") or []
    tl = f'<p class="pl-tech"><b>📈 기술 신호</b> {E(tech["line"])}</p>' if tech.get("line") else ""
    br = "".join(f"<li>{E(b)}</li>" for b in bear)
    return tl + (f'<div class="pl-bear"><b>⚖️ 반대 논리</b><ul>{br}</ul></div>' if br else "")


def _plan_box(x: dict) -> str:
    """실행 계획(사는 때·파는 때·손절·손익비) · 기술 신호 · 반대 논리 — 카드의 '모든 지표' 안에 접혀 있다."""
    plan = x.get("plan") or {}
    if not (plan or x.get("bear") or (x.get("tech") or {}).get("line")):
        return ""
    steps = "".join(f'<li><b>{label}</b> {E(plan[k])}</li>'
                    for label, k in (("사는 때", "entry"), ("파는 때", "target"), ("손절·무효화", "stop"), ("손익비", "rr"))
                    if plan.get(k))
    return ('<div class="plan">' + (f'<p class="plan-h">🧭 이 회사에 대 본 계획 <small>가상 · 권유 아님</small></p><ul class="pl-steps">{steps}</ul>' if steps else "")
            + f'{_tech_bear(x)}</div>')


def _held_list(held: list[dict], pid: str, date: str, issues: dict, profiles: dict | None = None) -> str:
    """숫자 기준은 통과했지만 사회적 이슈로 이번에 뺀 종목 — 왜 뺐는지와 출처를 함께."""
    if not held:
        return ""
    lis = "".join(
        f'<li><div class="pk-head"><b>{E(x["name"])}</b><span class="code">{E(x["code"])}</span>{_price(x.get("m"), date)}</div>'
        f'{_sources(issues.get(x["t"], []), 2)}</li>' for x in held)
    return (f'<div class="held"><p class="held-h">⛔ 이슈로 보류한 종목 <small>숫자 기준은 통과했지만 이번 픽에서 뺐습니다</small></p>'
            f'<ul>{lis}</ul><p class="issue-view">{E(held[0]["view"]["text"])}</p></div>')


def _etf_list(rows: list[dict], show_weight: bool, explain: bool = True) -> str:
    """ETF 목록. 2026-12-08: 4칸 표가 휴대폰에서 카드 밖으로 넘쳤다 — 줄바꿈되는 목록으로 바꾸고 각 몫의 역할을 붙였다.
    explain: 같은 카드의 두 번째 나라에서는 몫의 역할을 다시 적지 않는다."""
    if not rows:
        return '<p class="empty">ETF 가격을 받지 못했습니다.</p>'
    lis = []
    for r in rows:
        role = (f'<span class="etf-role">{E(r.get("role", ""))} {r["weight"]:g}%</span>' if show_weight else "")
        why = "" if not explain else R.ROLE_REASON.get(r.get("role", ""), "") if show_weight else R.BOGLE_REASON
        lis.append(f'<li>{role}<b class="etf-name">{E(r["name"])}</b>'
                   f'<span class="etf-ret">1개월 {_chg(r.get("m1"))} · 1년 {_chg(r.get("y1"))}</span>'
                   + (f'<p class="reason">{E(why)}</p>' if why else "") + "</li>")
    return '<ul class="etf-list">' + "".join(lis) + "</ul>"


MOAT_CLS = {"독보적": "top", "강함": "strong", "보통": "mid", "약함": "weak", "확인 필요": "unk"}


def _company(prof: dict | None, compact: bool = False) -> str:
    """무슨 회사인가 — 사업·경쟁 구도·기술력(해자 등급). compact 는 접어 두는 카드용."""
    if not prof or not prof.get("what"):
        return ""
    if prof.get("src") != "ai":     # 모델을 못 쓴 날 — 업종과 야후 개요 첫 문장
        en = f'<p class="cp-en">{E(prof["biz_en"])}</p>' if prof.get("biz_en") else ""
        return f'<div class="cp rule"><p><b>무슨 회사?</b> {E(prof["what"])}</p>{en}</div>'
    lv = prof.get("moat_level") or ""
    badge = f'<span class="moat {MOAT_CLS.get(lv, "unk")}">{E(lv)}</span>' if lv else ""
    rows = (f'<p><b>경쟁 구도</b> {E(prof["position"])}</p>' if prof.get("position") else "")
    rows += (f'<p><b>기술력·진입장벽</b> {badge}{E(prof["moat"])}</p>' if prof.get("moat")
             else f'<p><b>기술력·진입장벽</b> {badge}</p>' if badge else "")
    if compact:
        return (f'<details class="cp"><summary><b>무슨 회사?</b> {E(prof["what"])}{badge}</summary>{rows}</details>')
    return f'<div class="cp"><p><b>무슨 회사?</b> {E(prof["what"])}</p>{rows}</div>'


def _latest_issues(issues: list[dict], limit: int = 2) -> str:
    """최근 이슈 — 최신 기사 먼저, 링크·날짜와 함께(해소된 일은 판정 단계에서 이미 빠진다)."""
    if not issues:
        return ""
    newest = sorted(issues, key=lambda x: str(x.get("date", "")), reverse=True)
    return f'<div class="co-issue"><p class="co-issue-h">⚠ 최근 이슈 <small>최근 14일 기사</small></p>{_sources(newest, limit)}</div>'


def render_consensus(co: dict, picks: dict | None = None, res: dict | None = None) -> str:
    """여러 거장이 함께 고른 종목 — 현재가·핵심 지표·이슈 표시, 얼굴 줄 아래에 거장마다 '왜 골랐나'를 접어 둔다."""
    picks, res = picks or {}, res or {}
    issues = res.get("issues", {})
    profs = res.get("profiles", {})

    def reasons(m: str, x: dict) -> str:
        rows = []
        for w in x["who"]:
            hit = next((p for p in picks.get(m, {}).get(w, []) if p.get("t") == x.get("t")), None)
            why = (hit or {}).get("lens", {}).get("head") or (hit or {}).get("reason")
            if why:
                rows.append(f'<li style="--c:{R.CAMPS[R.BY_ID[w]["camp"]][1]}"><b>{E(R.BY_ID[w]["short"])}</b> {E(why)}</li>')
        return (f'<details class="co-why"><summary>왜 함께 골랐나 ({len(rows)}명)</summary><ul>{"".join(rows)}</ul></details>'
                if rows else "")

    def mini(x: dict) -> str:
        m = x.get("m") or {}
        parts = [f"{label} {R.metric_text(m.get(k), kind)}" for k, label, kind in R.METRICS
                 if k in ("per", "pbr", "peg", "roe", "debt")]
        return f'<p class="co-m">{E(" · ".join(parts))}</p>' if m else ""

    def col(m: str, title: str) -> str:
        rows = co.get(m, [])
        if not rows:
            msg = (failed_text(res, m) if market_failed(res, m)
                   else "오늘은 세 명 이상이 겹친 종목이 없습니다 — 거장들의 시각이 갈린 날입니다.")
            return f'<div class="co-col"><h3>{title}</h3><p class="empty">{E(msg)}</p></div>'
        date = _px_date(res, m)
        lis = "".join(
            f'<li><div class="co-name"><b>{E(x["name"])}</b><span class="code">{E(x["code"])}</span>'
            f'{_price(x.get("m"), date) if x.get("m") else ""}</div>{_company(profs.get(x["t"]))}{mini(x)}'
            f'{_latest_issues(issues.get(x["t"], []))}'
            f'<div class="co-who" aria-label="고른 거장">'
            + "".join(f'<a href="#{w}" title="{E(R.BY_ID[w]["name"])}">{_avatar(R.BY_ID[w], "sm")}</a>' for w in x["who"])
            + f'</div><span class="co-n">{len(x["who"])}명</span>{reasons(m, x)}</li>' for x in rows)
        return f'<div class="co-col"><h3>{title}</h3><ul class="consensus">{lis}</ul></div>'
    return (f'<section aria-labelledby="co-h"><h2 id="co-h">여러 거장이 함께 고른 종목</h2>'
            f'<p class="comic-note">학파가 다른 거장의 기준을 동시에 통과할수록 위에 둡니다. 얼굴을 누르면 그 거장의 카드로 갑니다. '
            f'회사 소개는 야후 파이낸스 기업 개요를 바탕으로 AI가 정리한 것이라 점유율·순위 숫자는 넣지 않았습니다 — '
            f'자세한 수치는 공시·리서치로 확인하세요. 이슈는 최근 14일 기사만, 이미 풀린 일은 뺍니다.</p>'
            f'<div class="theme-grid">{col("KR", "한국")}{col("US", "미국")}</div></section>')


def render_issues(res: dict) -> str:
    """오늘 거장들이 짚은 사회적 이슈 — 종목마다 누가 보류했고 누가 그대로 뒀는지 한눈에."""
    st = res.get("issue_stat") or {}
    mode = st.get("mode", "off")
    issues = res.get("issues", {})
    if mode in ("off", "error") and not issues:
        return ('<section aria-labelledby="iss-h"><h2 id="iss-h">사회적 이슈 점검</h2>'
                '<p class="comic-note">오늘은 뉴스 점검을 하지 못해 숫자 기준만 적용했습니다.</p></section>')
    rows: dict[str, dict] = {}
    for m in ("KR", "US"):
        for pid, ps in res.get("picks", {}).get(m, {}).items():
            for x in ps:
                if x.get("view") and x["t"] in issues:
                    rows.setdefault(x["t"], {"x": x, "m": m, "hold": [], "keep": []})["keep"].append(pid)
        for pid, hs in res.get("holds", {}).get(m, {}).items():
            for x in hs:
                rows.setdefault(x["t"], {"x": x, "m": m, "hold": [], "keep": []})["hold"].append(pid)

    def weight(r):
        its = issues.get(r["x"]["t"], [])
        return (max((R.SEV_RANK.get(i.get("sev"), 0) for i in its), default=0), len(r["hold"]), len(r["keep"]))
    lis = []
    for r in sorted(rows.values(), key=weight, reverse=True):
        x, its = r["x"], issues.get(r["x"]["t"], [])
        if not its or max(R.SEV_RANK.get(i.get("sev"), 0) for i in its) < 2:
            continue
        hold = " · ".join(R.BY_ID[p]["short"] for p in r["hold"])
        keep = " · ".join(R.BY_ID[p]["short"] for p in r["keep"])
        who = ((f'<span class="w-hold">보류 — {E(hold)}</span>' if hold else "")
               + (f'<span class="w-keep">그대로 담음 — {E(keep)}</span>' if keep else ""))
        lis.append(f'<li><div class="pk-head"><b>{E(x["name"])}</b><span class="code">{E(x["code"])}</span>'
                   f'{_price(x.get("m"), _px_date(res, r["m"]))}</div>{_sources(its)}<p class="iss-who">{who}</p></li>')
    how = {"ai": "AI가 제목을 읽고 판정", "rule": "낱말 규칙으로 판정(AI를 쓰지 못한 날)", "none": "위험 낱말이 든 기사 없음"}
    note = (f'후보 {st.get("scanned", 0)}종목의 최근 14일 뉴스 제목과 이 사이트 리포트를 봤습니다 · {how.get(mode, "")}. '
            '이미 풀렸다는 후속 기사(합의·무혐의·보고서 제출 등)가 있으면 그 이슈는 뺍니다. '
            '같은 이슈도 거장마다 다르게 다룹니다 — 가치파는 경영진 신뢰가 흔들리면 보류하고, 역발상파는 공포 속 기회일 수 있다고 보며, '
            '퀀트는 뉴스를 보지 않습니다. 제목만 본 점검이라 사실관계는 원문에서 확인하세요.'
            + (f' 뉴스 요청 {st["fail"]}건은 받지 못했습니다.' if st.get("fail") else ""))
    body = (f'<ul class="issue-list">{"".join(lis)}</ul>' if lis
            else '<p class="empty">오늘 픽 후보에는 중간 이상 심각도의 이슈가 없었습니다.</p>')
    return (f'<section aria-labelledby="iss-h"><h2 id="iss-h">사회적 이슈 점검</h2>'
            f'<p class="comic-note">{E(note)}</p>{body}</section>')


def render_macro(res: dict) -> str:
    """오늘의 경제·통상 환경 — 데이터·뉴스 요약(링크)·거장별 반영·쉬운 풀이(2026-12-08 사용자 요청 5번)."""
    mac = res.get("macro") or {}
    if not mac:
        return ""
    import macro as M
    from masters_page import NOTHING
    f, sig, rg = mac.get("facts", {}), mac.get("signals", {}), mac.get("regime", {})
    tiles = []
    if f.get("y10") is not None:
        ch = f"1개월 {f['y10_m1_pp']:+.2f}%p" if f.get("y10_m1_pp") is not None else ""
        tiles.append(("미 10년물 금리", f"{f['y10']:.2f}%", ch))
    kr = f.get("kr") or {}
    if kr.get("y10") is not None:      # 한국은행 ECOS — 한국 종목의 거장 기준에 쓰는 금리
        sub = " · ".join(t for t in (f"기준금리 {kr['base']:.2f}%" if kr.get("base") is not None else "",
                                     f"3년 {kr['y3']:.2f}%" if kr.get("y3") is not None else "",
                                     f"{kr['date'][4:6]}/{kr['date'][6:8]} 한국은행" if len(str(kr.get('date', ''))) == 8 else "")
                         if t)
        tiles.append(("한국 국고채 10년", f"{kr['y10']:.2f}%", sub))
    if f.get("vix") is not None:
        tiles.append(("VIX(겁 지수)", f"{f['vix']:.1f}", "25 넘으면 공포, 15 아래면 방심"))
    if f.get("usdkrw") is not None:
        tiles.append(("원/달러", f"{f['usdkrw']:,.1f}원", f"1개월 {R.fp(f.get('usdkrw_m1'), 1, True)}"))
    for key, label in (("smh", "미국 반도체(SMH)"), ("kr_semis", "한국 반도체 ETF")):
        if f.get(f"{key}_m1") is not None:
            tiles.append((label, f"1개월 {R.fp(f[f'{key}_m1'], 1, True)}",
                          f"200일선 대비 {R.fp(f.get(f'{key}_vs200'), 0, True)}"))
    tile_html = "".join(f'<li><b>{E(a)}</b><span class="v">{E(b)}</span><small>{E(c)}</small></li>' for a, b, c in tiles)
    sigs = []
    for k in M.TOPICS:
        v = sig.get(k)
        if not v:
            continue
        links = "".join(f'<a href="{E(x["url"])}" target="_blank" rel="noopener">{E(x["source"] or "기사")} '
                        f'{E(str(x.get("date", ""))[5:].replace("-", "/"))}</a>'
                        for x in v.get("src", []) if str(x.get("url", "")).startswith("https://"))
        sect = f' <span class="mac-sect">영향 업종: {E("·".join(v["sectors"]))}</span>' if v.get("sectors") else ""
        sigs.append(f'<li><span class="mac-topic">{E(M.TOPIC_KO[k])}</span><b class="mac-view {E(v["view"])}">'
                    f'{E(M.VIEW_KO[v["view"]])}</b> {E(v["text"])}{sect}<span class="mac-src">{links}</span></li>')
    sig_html = (f'<ul class="mac-sig">{"".join(sigs)}</ul>' if sigs
                else '<p class="empty">오늘은 거시·통상 뉴스를 요약하지 못했습니다 — 시세 데이터만 반영했습니다.</p>')
    rules = mac.get("stances") or R.macro_rules(rg)
    rows = "".join(f'<li style="--c:{R.CAMPS[p["camp"]][1]}">{_avatar(p, "sm")}<div><b>{E(p["short"])}</b> '
                   f'<span class="mac-rule">{E(rules[p["id"]]["rule"])}</span>'
                   f'<span class="mac-today">→ 오늘: {E(rules[p["id"]]["today"])}</span></div></li>'
                   for p in R.INVESTORS if p["id"] in rules and not NOTHING.match(rules[p["id"]]["today"]))
    # 오늘 바뀐 것이 없는 사람까지 한 줄씩 적으면 날마다 같은 글이 된다 — 한 줄로 모은다
    calm = "·".join(p["short"] for p in R.INVESTORS if p["id"] in rules and NOTHING.match(rules[p["id"]]["today"]))
    rest = f'<p class="comic-note">{E(calm)}{_topic(calm)} 오늘 환경으로 기준을 바꾸지 않습니다.</p>' if calm else ""
    easy = []
    easy.append("금리가 오를 거라는 신호가 있어요. 예금 이자가 높아지면 주식은 그보다 더 벌어야 살 만해져서, "
                "비싼 주식(PER 높은 주식)부터 부담이 커집니다." if rg.get("rate_up")
                else "금리가 크게 오르는 흐름은 아니에요. 그래도 예금 이자보다 더 버는 회사인지는 늘 따져 봅니다.")
    if rg.get("semis_risk"):
        easy.append("AI·반도체는 기대가 워낙 커서 실적이 조금만 못해도 크게 흔들릴 수 있다는 걱정이 많아요.")
    if rg.get("trade_sectors"):
        easy.append(f"관세 같은 통상 부담은 {'·'.join(rg['trade_sectors'])} 같은 수출 업종에 걸려 있어요.")
    if rg.get("risk_off"):
        easy.append("시장이 겁을 먹은 상태라, 좋은 회사가 싸게 나올 수도 있어요.")
    st = mac.get("stat") or {}
    how = {"ai": "AI가 최근 7일 뉴스 제목을 요약", "rule": "낱말 규칙으로 방향만(AI를 못 쓴 날)",
           "none": "뉴스를 받지 못함"}.get(st.get("mode"), "")
    return (f'<section aria-labelledby="mac-h"><h2 id="mac-h">오늘의 경제·통상 환경</h2>'
            f'<p class="comic-note">금리·반도체 추세는 시세 데이터({E(_close_label(f.get("date") or "").replace(" 종가", ""))} 기준), '
            f'전망은 {E(how)}한 것입니다(아래 기사 링크). 거장들은 이 환경을 자기 원칙대로 오늘의 종목 선택에 반영했습니다.</p>'
            f'<ul class="mac-tiles">{tile_html}</ul>{sig_html}'
            f'<p class="mac-eli5"><b>💡 쉽게 말하면</b> {E(" ".join(easy))}</p>'
            f'<h3 class="metric-h">오늘 기준이 달라진 거장</h3>' + (f'<ul class="mac-rules">{rows}</ul>' if rows else "") + rest + "</section>")


def _topic(word: str) -> str:
    """주제 조사 — 마지막 글자에 받침이 있으면 '은', 없으면 '는'(버핏은 · 피셔는)."""
    ch = (word or " ")[-1]
    return "은" if "가" <= ch <= "힣" and (ord(ch) - 0xAC00) % 28 else "는"


BIG_SHOW = 5                 # 대형주 칸에서 처음부터 펼쳐 두는 수(시장마다)
STATE_TXT = {"pick": ("pass", "✅ 골랐음"), "rank": ("rank", "🟡 통과 · 순위 밖"), "hold": ("hold", "⛔ 이슈로 보류"),
             "fail": ("fail", "❌ 기준 미달"), "skip": ("skip", "➖ 해당 없음")}


def render_bigcaps(res: dict) -> str:
    """대형주는 왜 없나 — 시가총액 상위 종목마다 거장 13명의 판정(2026-12-14 사용자 질문)."""
    big = res.get("bigcaps") or {}
    if not any(big.get(m) for m in ("KR", "US")) and not any(market_failed(res, m) for m in ("KR", "US")):
        return ""

    def card(m: str, x: dict) -> str:
        mm = x.get("m") or {}
        vs = [v for v in x["verdicts"] if v["state"] != "skip"]
        cnt = {k: sum(1 for v in vs if v["state"] == k) for k in STATE_TXT}
        chips = "".join(
            f'<li class="{STATE_TXT[v["state"]][0]}" style="--c:{R.CAMPS[R.BY_ID[v["pid"]]["camp"]][1]}">'
            f'{_avatar(R.BY_ID[v["pid"]], "sm")}<div><b>{E(R.BY_ID[v["pid"]]["short"])}</b> '
            f'<span>{STATE_TXT[v["state"]][1]}</span><p>{E(v["why"])}</p></div></li>' for v in vs)
        line = " · ".join(f"{label} {R.metric_text(mm.get(k), kind)}" for k, label, kind in (
            ("chg52", "1년", "ps0"), ("per", "PER", "x"), ("pbr", "PBR", "x"), ("roe", "ROE", "p"),
            ("opm", "영업이익률", "p"), ("eps_g", "이익성장", "ps0"), ("off_hi", "52주 고점 대비", "ps0")))
        who = lambda st: ", ".join(R.BY_ID[v["pid"]]["short"] for v in vs if v["state"] == st)  # noqa: E731
        # 얼굴 줄 — 누가 골랐고 누가 밀렸는지 글 대신 색으로(글로 적으면 스무 장이 '고른 사람 0'으로 똑같아진다)
        order = {"pick": 0, "rank": 1, "hold": 2, "fail": 3}
        faces = "".join(f'<li class="{v["state"]}" title="{E(R.BY_ID[v["pid"]]["short"])} — {E(STATE_TXT[v["state"]][1][2:])}">{_avatar(R.BY_ID[v["pid"]], "sm")}'
                        f'<span class="sr">{E(R.BY_ID[v["pid"]]["short"])} {E(STATE_TXT[v["state"]][1][2:])}</span></li>' for v in sorted(vs, key=lambda v: order[v["state"]]))
        head = (f'<article class="tech big"><div class="pk-head"><b>{E(x["name"])}</b><span class="code">{E(x["code"])}</span>'
                f'{_price(mm, _px_date(res, m))}</div><p class="co-m">{E(line)}</p>')
        tail = f'<details class="tech-v"><summary>거장별 판정 보기</summary><ul>{chips}</ul></details></article>'
        if x.get("bad") or x.get("good"):
            side = "".join(f'<div class="bg-side {cls}" style="--c:{R.CAMPS[R.BY_ID[d["pid"]]["camp"]][1]}"><p class="bg-l">{label}</p>{_avatar(R.BY_ID[d["pid"]], "sm")}'
                           f'<div><p class="bg-h"><b>{E(R.BY_ID[d["pid"]]["short"])}</b> {E(d["head"])}</p><p class="bg-t">{E(d["text"])}</p></div></div>'
                           for cls, label in (("good", "눈에 띄는 점"), ("bad", "걸리는 점")) if (d := x.get(cls)))
            near = x.get("near") or {}
            last = (f'<p class="bg-n"><b>오늘 고른 사람</b> {E(who("pick"))}</p>' if cnt["pick"] else
                    f'<p class="bg-n"><b>가장 가까웠던 사람</b> {E(R.BY_ID[near["pid"]]["short"])} — {E(near["text"])}</p>' if near else "")
            return f'{head}<ul class="bg-faces">{faces}</ul>{side}{last}{tail}'
        bits = []                                      # 여러 해 실적을 못 받은 날 — 1년 기준의 걸림돌만으로 적는다
        if cnt["pick"]:
            bits.append(f"{who('pick')}{_topic(who('pick'))} 오늘 골랐습니다.")
        if cnt["rank"]:
            bits.append(f"{who('rank')}{_topic(who('rank'))} 기준은 통과했지만 점수 순위에서 밀렸습니다.")
        if cnt["hold"]:
            bits.append(f"{who('hold')}{_topic(who('hold'))} 숫자로는 통과지만 이슈 때문에 보류했습니다.")
        if x.get("kinds"):
            top_k, top_n = x["kinds"][0]
            ex = next(v for v in vs if v.get("kind") == top_k)
            rest = ", ".join(f"{k} {n}명" for k, n in x["kinds"][1:3])
            bits.append(f"가장 많이 걸린 곳은 '{top_k}'({top_n}명) — 예: {R.BY_ID[ex['pid']]['short']} "
                        f"'{ex['why']}'." + (f" 그 밖에 {rest}." if rest else ""))
        score = (f'<p class="tech-score">{len(vs)}명 가운데 고른 사람 <b>{cnt["pick"]}</b> · 통과했지만 순위 밖 <b>{cnt["rank"]}</b>'
                 + (f' · <span class="w-hold">이슈 보류 {cnt["hold"]}</span>' if cnt["hold"] else "")
                 + f' · 기준 미달 {cnt["fail"]}</p>')
        return f'{head}{score}<p class="easy-line"><b>💡 쉽게 말하면</b> {E(" ".join(bits))}</p>{tail}'

    def total(xs: list[dict]) -> str:
        """그 시장 열 곳 × 열한 명을 모두 세면 — 어디에서 가장 많이 걸렸나."""
        vs = [v for x in xs for v in x["verdicts"] if v["state"] != "skip"]
        n = {k: sum(v["state"] == k for v in vs) for k in STATE_TXT}
        kinds: dict[str, int] = {}
        for x in xs:
            for k, c in x.get("kinds") or []:
                kinds[k] = kinds.get(k, 0) + c
        top = [f"{k} {c}번" for k, c in sorted(kinds.items(), key=lambda a: -a[1])[:3]]
        return (f'<p class="bg-sum">{len(xs)}곳을 열한 명의 기준에 모두 대 보면 {len(vs)}번 가운데 고른 것은 {n["pick"]}번, 통과했지만 순위에서 밀린 것이 {n["rank"]}번'
                + (f', 이슈로 보류한 것이 {n["hold"]}번' if n["hold"] else "") + "입니다." + (f' 걸린 까닭은 {E(", ".join(top))} 순으로 많습니다.' if top else "") + "</p>")

    def col(m: str, title: str) -> str:
        if market_failed(res, m):
            return f'<div class="tech-col"><h3>{title}</h3><p class="empty">{E(failed_text(res, m))}</p></div>'
        xs = big.get(m) or []
        if not xs:
            return f'<div class="tech-col"><h3>{title}</h3><p class="empty">오늘은 판정할 종목 지표가 없습니다.</p></div>'
        # 휴대폰에서 20장이 이어지면 7,800px 가 넘는다(2026-12-14) — 상위 5곳만 펼쳐 두고 나머지는 접는다
        head, rest = xs[:BIG_SHOW], xs[BIG_SHOW:]
        body = "".join(card(m, x) for x in head)
        if rest:
            names = "·".join(x["name"] for x in rest)
            body += (f'<details class="big-more"><summary>시가총액 {len(head) + 1}~{len(xs)}위 더 보기 — {E(names)}</summary>'
                     + "".join(card(m, x) for x in rest) + "</details>")
        return f'<div class="tech-col"><h3>{title}</h3>{total(xs)}{body}</div>'
    key = "".join(f'<span class="{k}"><i></i>{t}</span>' for k, t in (("pick", "골랐음"), ("rank", "통과했지만 순위 밖"), ("hold", "이슈로 보류"), ("fail", "기준 미달")))
    return (f'<section aria-labelledby="big-h"><h2 id="big-h">대형주는 왜 안 골랐나 — 시가총액 상위 {R.BIG_N}곳</h2>'
            f'<p class="comic-note">덩치가 크거나 많이 오른 종목이 거장 픽에 없다고 해서 빠뜨린 것은 아닙니다. '
            f'시장마다 시가총액 상위 {R.BIG_N}곳을, 종목을 고르는 거장 11명의 기준(오늘 금리 반영)에 하나씩 대입했습니다(달리오·보글은 시장 전체를 담아 빠집니다). '
            f'기준을 통과해도 <b>점수 순으로 2~3곳만</b> 고르기 때문에 순위에서 밀리기도 합니다. 투자 권유가 아니라 기준을 대입한 결과입니다.</p>'
            f'<p class="bg-key" aria-hidden="true">{key}</p>'
            f'<div class="theme-grid">{col("KR", "한국")}{col("US", "미국")}</div></section>')


def render_tech(res: dict) -> str:
    """마지막 칸 — 독보적 기술력·성장 기대 기업을 거장 13명의 기준으로(통과·탈락 이유와 함께)."""
    tech = res.get("tech") or {}
    if not any(tech.get(m) for m in ("KR", "US")):
        return ""
    profs, issues = res.get("profiles", {}), res.get("issues", {})
    said: dict[str, int] = {}                          # 앞 카드에서 예로 든 사람과 까닭 — 늘 같은 사람만 나오지 않게 덜 나온 쪽부터 든다

    def block(no_: list[dict]) -> dict:
        v = min(no_, key=lambda v: ("데이터 없음" in v["why"], 2 * said.get(v["pid"], 0) + said.get(R.why_kind(v["why"]), 0)))
        for k in (v["pid"], R.why_kind(v["why"])):
            said[k] = said.get(k, 0) + 1
        return v

    def card(m: str, x: dict) -> str:
        mm = x.get("m") or {}
        vs = [v for v in x["verdicts"] if v["ok"] is not None]      # 종목을 고르지 않는 달리오·보글은 뺀다
        ok_ = [v for v in vs if v["ok"] is True]
        hold = [v for v in vs if v.get("hold")]       # 숫자는 통과, 그 거장의 이슈 원칙으로 보류
        no_ = [v for v in vs if v["ok"] is False and not v.get("hold")]

        def state(v: dict) -> tuple[str, str]:
            if v.get("hold"):
                return "hold", "⛔ 이슈로 보류"
            return ("pass", "✅ 통과") if v["ok"] else ("fail", "❌ 탈락")
        chips = "".join(f'<li class="{state(v)[0]}" '
                        f'style="--c:{R.CAMPS[R.BY_ID[v["pid"]]["camp"]][1]}">{_avatar(R.BY_ID[v["pid"]], "sm")}'
                        f'<div><b>{E(R.BY_ID[v["pid"]]["short"])}</b> <span>{state(v)[1]}</span>'
                        f'<p>{E(v["why"])}</p></div></li>' for v in vs)
        per_txt = "적자" if x.get("loss") else R.metric_text(mm.get("per"), "x")
        grow = (f'매출성장 {R.metric_text(mm.get("rev_g"), "ps0")} · PSR {R.metric_text(mm.get("ps"), "x")} · '
                f'PER {per_txt} · PEG {R.metric_text(mm.get("peg"), "r")} · 영업이익률 {R.metric_text(mm.get("opm"), "p")} · '
                f'상장 첫날 대비 {R.metric_text(mm.get("vs_first"), "ps0")} · 52주 고점 대비 {R.metric_text(mm.get("off_hi"), "ps0")}')
        origin = (profs.get(x["t"]) or {}).get("origin")
        meta = " · ".join(t for t in (f"{x['listed'][:4]}.{x['listed'][5:7]}.{x['listed'][8:10]} 상장" if x.get("listed") else "",
                                      f"{x['founded']}년 설립" if x.get("founded") else "",
                                      "스타트업 출신" if origin == "창업" else "",
                                      x.get("dept") or "") if t)
        sig = "".join(f"<li>{E(w)}</li>" for w in x.get("signals") or [])
        cheap = f'<div class="st-cheap"><p class="st-h">왜 저평가 후보인가</p><ul>{sig}</ul></div>' if sig else ""
        warn = "아직 적자라 이익으로는 값을 매길 수 없습니다. 매출이 계속 크는지가 관건입니다." if x.get("loss") else ""
        held_names = ", ".join(R.BY_ID[v["pid"]]["short"] for v in hold)
        who = lambda v: E(R.BY_ID[v["pid"]]["short"])                                          # noqa: E731
        faces = "".join(f'<li class="{c}" title="{who(v)} — {t}">{_avatar(R.BY_ID[v["pid"]], "sm")}<span class="sr">{who(v)} {t}</span></li>'
                        for c, t, xs in (("pick", "통과", ok_), ("hold", "이슈로 보류", hold), ("fail", "탈락", no_)) for v in xs)
        lines = ((f'<p class="bg-n"><b>통과시킨 사람</b> {", ".join(who(v) for v in ok_)} — {E(ok_[0]["why"])}</p>' if ok_ else "")
                 + (f'<p class="bg-n"><b>이슈로 보류한 사람</b> {E(held_names)} — 숫자는 통과했습니다.</p>' if hold else "")
                 + (f'<p class="bg-n no"><b>막아선 까닭</b> {who(n1)} — {E(n1["why"])}</p>' if no_ and (n1 := block(no_)) else ""))
        mac = f'<p class="macro-note">🌐 {E(x["macro"])}</p>' if x.get("macro") else ""
        return (f'<article class="tech"><div class="pk-head"><b>{E(x["name"])}</b><span class="code">{E(x["code"])}</span>'
                f'{_price(mm, _px_date(res, m))}</div>'
                + (f'<p class="st-meta">{E(meta)}</p>' if meta else "")
                + f'{_company(profs.get(x["t"]))}<p class="co-m">{E(grow)}</p>{cheap}{_tech_bear(x)}'
                f'{_latest_issues(issues.get(x["t"], []))}{mac}'
                + (f'<p class="st-warn"><b>조심할 점</b> {E(warn)}</p>' if warn else "")
                + f'<ul class="bg-faces">{faces}</ul>{lines}'
                f'<details class="tech-v"><summary>거장별로 보면 (통과 {len(ok_)}'
                + (f' · 보류 {len(hold)}' if hold else "") + f' · 탈락 {len(no_)})</summary>'
                f'<ul>{chips}</ul></details></article>')

    stat = res.get("startup_stat") or {}

    def none_of(m: str) -> str:
        """빈 칸의 까닭 — 목록을 못 받은 날을 '조건을 채운 회사가 없다'고 적지 않는다(2026-12-18~23 미국 칸이 그랬다)."""
        if stat and not (stat.get(m) or {}).get("listed"):
            return "최근 상장 회사 목록을 받지 못해 오늘은 살펴보지 못했습니다."
        return "오늘은 조건(최근 상장 · 기술 해자 · 저평가 근거)을 모두 채운 회사가 없습니다."

    def col(m: str, title: str) -> str:
        body = "".join(card(m, x) for x in tech.get(m) or []) or f'<p class="empty">{none_of(m)}</p>'
        return f'<div class="tech-col"><h3>{title}</h3>{body}</div>'
    return (f'<section aria-labelledby="tech-h"><h2 id="tech-h">거장들의 눈으로 본 최근 상장 기술 스타트업 — 저평가 후보</h2>'
            f'<p class="comic-note">최근 {IPO_YEARS}년 안에 상장한 창업 기업(설립 {R.STARTUP_AGE}년 이내, 대기업 분사·합작은 제외. 한국은 코스닥 기술성장·'
            f'벤처기업부 소속도 포함) 가운데 아래 세 가지를 모두 채운 곳입니다.</p>'
            f'<ol class="rule-list"><li>매출이 1년 새 <b>{R.STARTUP_MIN_GROWTH:.0f}% 넘게</b> 늘었습니다</li>'
            f'<li>AI 기업 소개에서 기술 해자가 <b>독보적·강함</b>으로 평가됐습니다</li>'
            f'<li>실적 대비 싸다는 근거가 있습니다 — <b>PEG 1 미만</b>이거나 <b>PSR이 매출성장률÷10 이하</b>(성장률은 50%까지만 세어 많아야 5배)</li></ol>'
            f'<p class="comic-note">상장 첫날 종가보다 20% 넘게 내린 것은 덧붙는 근거로만 셉니다(신규 상장주는 대개 첫날 뒤 내려갑니다). '
            f'근거가 많은 곳이 먼저이고, 종목을 고르는 거장 11명이 각자의 기준(오늘 금리·이슈 반영)으로 보면 어떤지도 붙였습니다. '
            f'대부분의 가치파는 이익 이력이 짧은 신생 기업을 사지 않습니다. 투자 권유가 아니라 관찰입니다.</p>'
            f'<p class="st-warn"><b>조심할 점</b> {E(R.STARTUP_CAUTION)}</p>'
            f'<div class="theme-grid">{col("KR", "한국")}{col("US", "미국")}</div></section>')


def render_eli5() -> str:
    """투자 성향을 비유로 — 처음 보는 사람도 카드와 토론을 읽을 수 있게(2026-12-08 사용자 요청)."""
    cards = []
    for st in R.STYLE_ELI5:
        color = R.CAMPS[st["camp"]][1]
        who = "".join(f'<a href="#{w}" title="{E(R.BY_ID[w]["name"])}">{_avatar(R.BY_ID[w], "sm")}</a>' for w in st["who"])
        cards.append(f'<article class="eli5" style="--c:{color}"><h3>{E(st["name"])}</h3>'
                     f'<p class="like">{E(st["like"])}</p><p>{E(st["text"])}</p>'
                     f'<p class="risk"><b>조심할 점</b> {E(st["risk"])}</p><div class="eli5-who">{who}</div></article>')
    metrics = "".join(f'<li><b>{E(n)}</b><span>{E(t)}</span></li>' for n, t in R.METRIC_ELI5)
    return (f'<section aria-labelledby="styles-h"><h2 id="styles-h">투자 성향, 쉽게 말하면</h2>'
            f'<p class="comic-note">같은 시장을 보고도 거장마다 고르는 종목이 다른 건, 무엇을 \'좋은 투자\'로 보는지가 '
            f'다르기 때문입니다. 얼굴을 누르면 그 거장의 카드로 갑니다.</p>'
            f'<div class="eli5-grid">{"".join(cards)}</div>'
            f'<h3 class="metric-h">숫자 읽는 법</h3><ul class="metric-list">{metrics}</ul></section>')


KR_IDX, US_IDX = ("코스피", "코스닥"), ("S&P500", "나스닥", "VIX", "미 10년물")


def _px_date(res: dict, m: str) -> str:
    """그 시장의 '장 마감 기준일' — 지수·테마 ETF·종목 시세 가운데 가장 늦은 날(어느 하나가 늦게 들어와도 맞게).
    장중 값은 빼고 센다 — 새벽부터 움직이는 VIX 때문에 아직 열리지도 않은 날이 '장 마감 기준'으로 나왔다(2026-12-23)."""
    ds = [(v.get("date"), v.get("live")) for k in (KR_IDX if m == "KR" else US_IDX) if (v := res.get("market", {}).get(k))]
    ds += [(x.get("date"), x.get("live")) for x in res.get("themes", {}).get(m, [])]
    ds += [(v.get("px_date"), v.get("px_live")) for ps in res.get("picks", {}).get(m, {}).values() for x in ps if (v := x.get("m"))]
    ds = [(str(d), live) for d, live in ds if d]
    return max([d for d, live in ds if not live] or [d for d, _ in ds] or [str(res.get("date", ""))])


MKT_KO = {"KR": "한국", "US": "미국"}


def market_failed(res: dict, m: str) -> bool:
    """그 시장 종목 지표를 하나도 받지 못한 날(목록 실패·야후 차단). 0종목을 '통과한 종목이 없다'로 적으면 안 된다."""
    st = (res.get("stats") or {}).get(m)
    return isinstance(st, dict) and not st.get("ok") and not st.get("kept")


def failed_text(res: dict, m: str) -> str:
    why = ((res.get("stats") or {}).get(m) or {}).get("error") or "지표를 받지 못함"
    return (f"오늘은 {MKT_KO[m]} 종목 데이터를 받지 못해 고르지 못했습니다({why}) — "
            "기준을 통과한 종목이 없다는 뜻이 아닙니다.")


def render_data_alert(res: dict) -> str:
    """맨 위 경고 — 한쪽 시장을 통째로 못 본 날, 지난 결과를 이어 보여 주는 날, 또는 새 종목 목록 대신 저장본을 쓴 날."""
    bad = [m for m in ("KR", "US") if market_failed(res, m)]
    if bad:
        return (f'<p class="notice warn">⚠️ {E(" ".join(failed_text(res, m) for m in bad))} '
                f'다음 갱신 때 다시 받습니다.</p>')
    said = []
    for m in ("KR", "US"):
        st = (res.get("stats") or {}).get(m) or {}
        if (d := re.match(r"\d{4}-(\d\d)-(\d\d) (\d\d:\d\d)", st.get("kept") or "")):
            said.append(f"{MKT_KO[m]} 종목은 이번 갱신에서 자료를 받지 못해 {int(d[1])}월 {int(d[2])}일 {d[3]}에 고른 결과를 그대로 보여 드립니다.")
        elif st.get("note"):
            said.append(f"{MKT_KO[m]} 종목 목록: {st['note']} — 같은 출처의 저장본을 썼습니다.")
    return f'<p class="notice soft">ℹ️ {E(" ".join(said))}</p>' if said else ""


def _card_parts(res: dict) -> dict[str, Any]:
    """masters_page 가 카드를 그릴 때 쓰는 이 페이지의 조각들."""
    dates = {m: _px_date(res, m) for m in ("KR", "US")}
    empty = "오늘은 기준을 통과한 회사가 없습니다."

    told: set[str] = set()

    def company(prof: dict | None) -> str:
        """회사 소개 — 여러 거장이 같은 회사를 고르면 두 번째부터는 무슨 회사인지 한 줄만(같은 소개 세 줄이 여섯 번 나왔다)."""
        what = str((prof or {}).get("what") or "")
        if what and what in told:
            return f'<p class="cp-one"><b>무슨 회사?</b> {E(what)}</p>'
        told.add(what)
        return _company(prof, compact=True)

    def etf(pid: str, m: str) -> str:
        return _etf_list(res["etf"][pid][m], pid == "dalio", m == "KR" or not res["etf"][pid]["KR"])
    return {"avatar": _avatar, "grid": _metric_grid, "plan": _plan_box, "issue": _issue_box, "etf": etf,
            "company": company, "when": lambda m: _close_label(dates[m]) if dates[m] else "",
            "held": lambda pid, m: _held_list(res.get("holds", {}).get(m, {}).get(pid, []), pid, dates[m], res.get("issues", {}), res.get("profiles", {})),
            "empty": lambda m: failed_text(res, m) if market_failed(res, m) else empty}


def _news_stamp(res: dict) -> str:
    n = res.get("news") or {}
    return f' · 경제 뉴스 {E(n["at"])} {"AI 정리" if n.get("mode") == "ai" else "계산만"}' if n.get("items") else ""


def render_page(res: dict) -> str:
    import masters_page
    ctxk, ctxu = res["ctx"]["KR"], res["ctx"]["US"]
    kr_d, us_d = _px_date(res, "KR"), _px_date(res, "US")

    def med(c):
        return f'PER 중앙값 {R.fx(c.get("median_per"))} · PBR 중앙값 {R.fx(c.get("median_pbr"), nd=2)} · {c.get("count", 0)}종목'
    return f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>투자 거장 토론 — 이차전지 리포트 아카이브</title>
  <meta name="description" content="벤저민 그레이엄부터 존 보글까지, 투자 거장 13명의 원칙으로 오늘의 경제 뉴스를 읽고, 한국·미국 증시 테마와 종목을 현재가·PER·PBR·PEG·ROE·부채비율과 사회적 이슈까지 함께 짚어 봅니다." />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Gaegu:wght@400;700&display=swap" />
  <link rel="stylesheet" href="../assets/style.css?v=52" />
  <link rel="stylesheet" href="../assets/investors.css?v=23" />
</head>
<body class="investors">
  <header class="report-hero">
    <div class="wrap">
      <div class="hero-meta">
        <span class="hero-tag">투자 거장</span><span>·</span><span>경제 뉴스 매일 · 종목 장 마감 후 갱신</span>
        <nav class="top-nav">
          <a class="home-btn" href="../investors/?v=1" aria-current="page" title="지금 보고 있는 페이지">투자 거장</a>
          <a class="home-btn" href="../trade/?v=46" title="나라별 통상정책 현황">통상현황</a>
          <a class="home-btn" href="../glossary/?v=46" title="이차전지 용어집">용어집</a>
          <a class="home-btn" href="../news/" title="홈으로">홈</a>
        </nav>
      </div>
      <h1 class="inv-title">투자 거장 토론</h1>
      <p class="hero-sub">그레이엄의 안전마진부터 보글의 인덱스까지 — 거장 13명의 원칙을 숫자로 옮겨
        오늘의 경제 뉴스와 한국·미국 증시를 봅니다. 한국 {E(kr_d)} · 미국 {E(us_d)} 장 마감 기준.</p>
    </div>
  </header>
  <main class="wrap report">
    <p class="notice">투자 권유가 아닙니다. 공개된 투자 원칙을 단순화한 기준에 지표를 대입한 결과이고,
      토론은 가상 대화입니다. 실제 인물이 이 종목을 고른 것이 아닙니다.</p>
    {render_data_alert(res)}
    {render_market(res["market"], {"KR": kr_d, "US": us_d})}
    {render_debate(res)}
    {masters_page.section(res, _card_parts(res))}
    {render_consensus(res.get("consensus", {}), res["picks"], res)}
    {render_macro(res)}
    {render_themes(res["themes"])}
    {render_issues(res)}
    {render_bigcaps(res)}
    {render_tech(res)}
    {render_eli5()}
    <section class="method" aria-labelledby="m-h">
      <h2 id="m-h">이렇게 만들었습니다</h2>
      <ul>
        <li>한국: 거래소 상장 보통주(코스닥 글로벌 포함) 시가총액 상위 {KR_TOP}종목({E(med(ctxk))}). 미국: S&amp;P500({E(med(ctxu))}).</li>
        <li>지표는 야후 파이낸스 기준입니다. 한국 종목의 PBR 은 시가총액 ÷ 지배주주지분, PER 은 시가총액 ÷ 최근 4분기 순이익으로
          계산했고(순이익을 못 받으면 PBR ÷ ROE, 적자면 비움),
          부채비율은 총부채 ÷ 총자본입니다. 성장률은 최근 분기의 전년 대비라 들쭉날쭉할 수 있습니다.</li>
        <li><b>두 번 거릅니다.</b> 먼저 최근 1년 숫자로 거장마다 후보를 넉넉히 뽑고, 다음으로 지난 네 해 남짓의 결산과 5년 주가로
          거장마다 다른 질문에 답해 남은 회사만 순위를 매깁니다. 한 번뿐인 이익(지분 매각 등), 호황 꼭대기의 이익, 우선주 몫은
          빼고 셉니다. '아깝게 떨어진 회사'는 첫 번째 거름을 통과했다가 두 번째에서 걸린 곳입니다.</li>
        <li>사이먼스 칸의 '같은 신호가 나왔던 때'는 이 페이지가 보는 회사들의 지난 5년 주가로 센 값입니다. 그사이 사라진 회사는
          빠져 있어 실제보다 조금 좋게 나옵니다. 보글 칸의 '시장을 이긴 회사 수'도 같습니다.</li>
        <li><b>오늘의 한 종목:</b> 45일 안에 다룬 회사는 쉬고, 의견이 가장 갈리는 회사를 날마다 하나 고릅니다. 찬성·보류·반대와 숫자는
          모두 계산한 것이고, AI는 그 숫자와 최근 기사 제목만으로 토론을 쓴 뒤 자료와 한 줄씩 다시 맞대어 봅니다. '만약에'는 예측이 아니라
          이익만 바꿔 본 산수입니다.</li>
        <li>'대형주는 왜 안 골랐나'는 시장마다 시가총액 상위 종목을 거장마다 같은 기준에 대입한 결과입니다. '순위 밖'은 기준을
          통과한 종목 가운데 그 거장의 점수 순위가 고르는 수(2~3곳)보다 뒤라는 뜻입니다. 한국 종목 목록은 거래소 목록(FinanceDataReader)을
          쓰고, 그게 실패하면 같은 출처의 날짜별 저장본을 씁니다.</li>
        <li>테마는 대표 ETF 수익률이고, '리포트 N건'은 이 사이트의 최근 7일 리포트에서 그 테마가 언급된 횟수입니다.</li>
        <li>현재가는 장 마감 가격이고, 모든 종목에 PER·PBR·PEG·ROE·부채비율·영업이익률·성장률·배당·현금흐름·주가 위치를
          같은 칸으로 보여 줍니다(굵은 칸이 그 거장이 실제로 보는 숫자). PEG 는 성장률을 50%까지만 넣어 계산합니다.</li>
        <li>사회적 이슈: 후보 종목마다 최근 14일 뉴스 제목(구글 뉴스)과 이 사이트 리포트에서 소송·수사·경영진·회계·수출통제·사고
          이슈를 찾고, AI가 그 회사 자체의 일인지와 심각도를 판정합니다(AI를 못 쓰면 낱말 규칙). 거장마다 원칙에 따라
          보류·주의·참고로 다루고, 보류한 자리는 다음 후보가 채웁니다.</li>
        <li><b>경제 뉴스 토론:</b> 최근 이틀의 국내·해외 경제 기사와 이 사이트 리포트에서 주제가 다른 소식을 AI가 고릅니다. 거장마다 여는
          '계기판'은 한국은행·미국 재무부·연준(FRED)·뉴욕 연은·세계은행의 공개 통계, 야후 시세, 우리가 모은 {KR_TOP + 500}곳 남짓의 회사 장부로
          계산한 실제 숫자입니다. 어떤 숫자를 누구의 계기판으로 삼을지는 책·서한·인터뷰로 알려진 원칙에 맞춰 이 사이트가 정했습니다.
          근거 기사와 계기판에 없는 숫자·회사 이름, 매매 지시, 정치인에 대한 평가, 최근에 이미 한 말은 버리고, 남은 글을 기사와 다시 맞대어 봅니다.</li>
        <li>거시·통상: 미 10년물 금리·VIX·반도체 ETF 추세(시세)와 최근 7일 금리·AI 실적·경기·관세 뉴스(AI 요약)를 봅니다.
          그레이엄은 이익수익률이 국채 금리의 2배, 버핏은 국채 이상, 클라만은 현금흐름 수익률이 국채 이상이어야 하고,
          소로스는 반도체 추세가 꺾이면 반도체를, 드러켄밀러는 금리 상승기에 종목 수를 줄입니다.</li>
        <li>최근 상장 스타트업: 한국은 거래소 상장일·소속부(FinanceDataReader), 미국은 나스닥·뉴욕·아메리칸 거래소 상장사(시가총액 10억 달러 이상,
          스팩·펀드·금융사 제외)에서 최근 {IPO_YEARS}년 상장 회사를 받고, 설립 연도는 야후 기업 개요에서 읽습니다. PSR 은
          시가총액 ÷ 최근 1년 매출, '상장 첫날 대비'는 상장 첫 거래일 종가(분할 조정)와 지금 값의 차이입니다.</li>
        <li>전년 대비 500%를 넘는 성장률, 150%를 넘는 ROE, 50%를 넘는 현금흐름 수익률은 기저효과·자본 잠식으로 보고 쓰지 않습니다.
          은행·보험은 부채가 영업 재료라 부채비율 기준이 있는 거장의 선별에서 빠집니다.</li>
        <li>기준은 각 투자자의 책·서한·인터뷰로 알려진 원칙을 단순화한 것입니다. 실제 판단에는 사업의 질·경영진·가격 같은
          숫자 밖의 요소가 훨씬 큽니다.</li>
        <li>데이터는 늦거나 틀릴 수 있습니다. 중요한 숫자는 공시·증권사 자료로 다시 확인하세요.</li>
      </ul>
      {render_photo_credits()}
      <p class="stamp">생성 {E(res["generated_at"])} · 오늘의 한 종목 {"AI 토론" if (res.get("dive") or {}).get("by") == "ai" else "계산한 까닭"}{_news_stamp(res)}</p>
    </section>
  </main>
  <footer class="wrap site-foot"><p>이 페이지의 어떤 내용도 특정 종목의 매수·매도를 권하지 않습니다. 투자 판단과 책임은 본인에게 있습니다.</p></footer>
</body>
</html>
"""


# ── 5. 실행 ──────────────────────────────────────────────────────────────
ISSUE_EXTRA = 4              # 이슈로 빠질 자리를 채울 여분 후보 수(거장마다)
ISSUE_ROUNDS = 4             # 보류로 빈 자리를 채운 다음 후보도 다시 점검한다 — 최대 이만큼 되풀이


def company_info(res: dict, rows: dict[str, list[dict]], today: dt.date) -> tuple[dict, dict]:
    """페이지에 나오는 종목(픽·보류·함께 고른 종목, 최근 상장 스타트업 후보)의 '무슨 회사인가' 소개.
    rows 에는 최근 상장 목록도 넣어 준다(본 목록 밖의 회사가 많다)."""
    import company_profiles
    want: dict[str, str] = {}
    # 스타트업 후보를 먼저 — 한 번에 묻는 수(MAX_NEW)에 걸려도 '출신'(창업/분사) 판정이 필요한 곳부터 받게
    for m in ("KR", "US"):
        for x in res.get("tech_cands", {}).get(m, []):
            want[x["t"]] = m
    for m in ("KR", "US"):
        for ps in list(res["picks"][m].values()) + list(res.get("holds", {}).get(m, {}).values()):
            for x in ps:
                want[x["t"]] = m
        for x in res.get("consensus", {}).get(m, []):
            want[x["t"]] = m
    by_t = {r["t"]: r for m in ("KR", "US") for r in rows.get(m, [])}
    need = [by_t[t] for t in want if t in by_t]
    return company_profiles.profiles(need, today)


def startup_rows(today: dt.date, cache: dict) -> tuple[dict[str, list[dict]], dict[str, Any]]:
    """최근 상장 목록(한국 KRX·미국 야후 종목 찾기) → 지표 줄 → 스타트업 후보 → 첫날 종가·저평가 근거.
    반환: ({시장: 저평가 근거가 있는 후보}, 통계). 무엇이 실패해도 빈 칸으로 넘어간다."""
    stat: dict[str, Any] = {}
    bases = {"KR": [], "US": []}
    try:
        bases["KR"] = kr_ipo_universe(today)
    except Exception as exc:  # noqa: BLE001
        print(f"[KR IPO] 목록 실패 — {type(exc).__name__}: {str(exc)[:120]}", file=sys.stderr)
    try:
        bases["US"], stat["US_cal"] = us_ipo_universe(today)
    except Exception as exc:  # noqa: BLE001
        print(f"[US IPO] 목록 실패 — {type(exc).__name__}: {str(exc)[:120]}", file=sys.stderr)
    out: dict[str, list[dict]] = {"KR": [], "US": []}
    for m in ("KR", "US"):
        if not bases[m]:
            continue
        rows, st = fetch_rows(bases[m], cache, today, stop_after=40)
        if m == "US":
            rows = [r for r in rows if (r.get("mcap") or 0) >= US_IPO_MIN_CAP]
        cands = R.startup_candidates(rows, today.year)
        first_closes(cands)
        for r in cands:
            r["signals"] = R.undervalue_signals(r)
        # 실적 대비 싸다는 근거가 있는 곳만, 근거 많은 순·성장 순으로 — 기업 소개(AI)는 앞쪽 STARTUP_TOP 곳만 묻는다
        cheap = sorted((r for r in cands if R.value_signal(r)),
                       key=lambda r: (-len(r["signals"]), -(r.get("rev_g") or 0)))
        out[m] = cheap[:STARTUP_TOP]
        stat[m] = {"listed": len(bases[m]), "rows": len(rows), "startups": len(cands), "cheap": len(cheap),
                   "fail": st.get("fail", 0)}
    print(f"최근 상장 스타트업 {stat}")
    return out, stat


def tech_section(tech_c: dict, rows: dict, ctx: dict, res: dict, issues: dict, today: dt.date) -> dict[str, list[dict]]:
    """독보적 기술의 최근 상장 스타트업 — 저평가 근거가 있는 후보 중 해자 등급으로 고르고,
    거장 13명이 각자 기준(금리·이슈 반영)으로 본 판정을 붙인다(2026-12-08 사용자 요청)."""
    import macro as M
    import stock_issues
    profs = res.get("profiles", {})
    rg = (res.get("macro") or {}).get("regime") or {}
    out: dict[str, list[dict]] = {"KR": [], "US": []}
    need: dict[str, tuple[str, str]] = {}
    chosen = {m: R.select_startups(tech_c.get(m, []), profs) for m in ("KR", "US")}
    for m in ("KR", "US"):
        for r in chosen[m]:
            if r["t"] not in issues:
                need[r["t"]] = (r["name"], m)
    if need:      # 픽에 없던 회사는 이슈를 따로 본다(뉴스 몇 건 · 판정 한 번). 실패해도 칸은 나간다
        try:
            got, _ = stock_issues.scan(need, today)
        except Exception as exc:  # noqa: BLE001
            print(f"  스타트업 이슈 점검 실패 — {type(exc).__name__}", file=sys.stderr)
            got = {}
        issues.update(got)
        res["issues"].update({t: v for t, v in got.items() if v})
    try:                           # 기술 신호·반대 논리용 일봉(고른 회사만)
        techs = fetch_ohlc([r["t"] for m in ("KR", "US") for r in chosen[m]])
    except Exception as exc:  # noqa: BLE001
        print(f"  스타트업 기술 신호 실패 — {type(exc).__name__}", file=sys.stderr)
        techs = {}
    for m in ("KR", "US"):
        for r in chosen[m]:
            vctx = dict(ctx[m])        # 사이먼스 점수는 본 목록과 함께 매겨야 상위 10% 인지 안다
            pool = rows[m] + [r]
            vctx["simons_top"] = {p["t"] for p in R.s_simons(pool, ctx[m], n=max(1, len(pool) // 10))}
            verdicts = [R.tech_verdict(p["id"], r, vctx, issues.get(r["t"])) for p in R.INVESTORS]
            sector = M.sector_of(r)
            note = ""
            if sector == "반도체" and rg.get("semis_risk"):
                note = "AI·반도체 고평가 논란 중 — 기술력이 좋아도 값이 비쌀 수 있습니다"
            if sector and sector in (rg.get("trade_sectors") or []):
                note = (note + " · " if note else "") + f"통상 부담 업종({sector})"
            mm = R.metrics_of(r)
            mm.update({k: r.get(k) for k in ("ps", "vs_first", "first_close")})
            out[m].append({"t": r["t"], "name": r["name"], "code": r.get("code", r["t"]), "m": mm,
                           "verdicts": verdicts, "macro": note, "signals": r.get("signals", []),
                           "listed": r.get("listed"), "founded": r.get("founded"), "dept": r.get("dept"),
                           "loss": not (R.ok(r.get("per")) and r["per"] > 0),
                           "tech": tech_brief(techs.get(r["t"])),
                           "bear": R.bear_case(r, techs.get(r["t"]), issues.get(r["t"]), ctx[m])})
    return out


def scan_issues(cands: dict, today: dt.date, n_map: dict | None = None) -> tuple[dict[str, list[dict]], dict[str, Any]]:
    """픽 자리에 들어올 수 있는 후보의 사회적 이슈를 본다. 보류로 자리가 비면 다음 후보를 다시 본다.
    뉴스를 못 받거나 실패해도 페이지는 나간다 — 그때는 숫자 기준만 쓴다(페이지에 그렇게 적는다)."""
    import stock_issues
    known: dict[str, list[dict]] = {}
    stat: dict[str, Any] = {"mode": "off", "scanned": 0, "queries": 0, "fail": 0, "flagged": 0}
    for _ in range(ISSUE_ROUNDS):
        need = R.pending(cands, known, n_map)
        if not need:
            break
        try:
            got, st = stock_issues.scan(need, today)
        except Exception as exc:  # noqa: BLE001
            print(f"이슈 점검 실패 — {type(exc).__name__}: {str(exc)[:120]}", file=sys.stderr)
            got, st = {t: [] for t in need}, {"mode": "error"}
        for t in need:
            known[t] = got.get(t, [])
        stat["scanned"] += len(need)
        stat["queries"] += st.get("queries", 0)
        stat["fail"] += st.get("fail", 0)
        stat["flagged"] += st.get("flagged", 0)
        # 한 번이라도 모델 판정이면 ai, 규칙으로 판정했으면 rule — 다시 본 후보에 기사가 없던 바퀴(none)가 앞선 판정을 덮지 않게
        rank = ("ai", "rule", "error", "none", "off")
        stat["mode"] = min((stat["mode"], st.get("mode") or "off"), key=lambda x: rank.index(x) if x in rank else len(rank))
    return known, stat


def _saved() -> dict:
    try:
        return json.loads(OUT_JSON.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write(res: dict) -> None:
    OUT_JSON.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(render_page(res), encoding="utf-8")


def _company_names(res: dict) -> set[str]:
    """저장된 페이지에 나오는 상장사 이름 — 경제 뉴스 글이 기사에 없는 회사를 예로 드는지 볼 때 쓴다."""
    rows = [x for k in ("picks", "holds") for m in (res.get(k) or {}).values() for ps in m.values() for x in ps]
    rows += [x for k in ("bigcaps", "tech") for m in (res.get(k) or {}).values() for x in m]
    return {str(x.get("name")) for x in rows if isinstance(x, dict) and x.get("name")}


KEEP_DAYS = 7                   # 한 시장을 못 받았을 때 지난 결과를 이만큼까지 이어 보여 준다
_BY_MARKET = ("picks", "holds", "misses", "ctx", "consensus", "bigcaps", "tech")


def keep_market(res: dict, prev: dict, m: str) -> bool:
    """한 시장의 자료를 못 받은 날 — 지난 화면에서 그 시장 부분을 그대로 이어 붙인다(언제 고른 것인지 함께 적는다).
    2026-12-27: 미국 목록이 한 번 막히자 한 시간 전까지 멀쩡하던 미국 추천이 화면에서 모두 사라졌다."""
    old = (prev.get("stats") or {}).get(m) or {}
    since = old.get("kept") or prev.get("generated_at") or ""
    if not any(((prev.get("picks") or {}).get(m) or {}).values()) or market_failed(prev, m):
        return False
    try:
        if (dt.date.fromisoformat(res["date"]) - dt.date.fromisoformat(since[:10])).days > KEEP_DAYS:
            return False
    except ValueError:
        return False
    for k in _BY_MARKET:
        if m in (prev.get(k) or {}):
            res.setdefault(k, {})[m] = prev[k][m]
    res.setdefault("changes", {})[m] = ((prev.get("changes") or {}).get(m) or []) if prev.get("date") == res["date"] else []
    for k, v in (prev.get("views") or {}).items():
        if isinstance(v, dict) and v.get(m):
            res.setdefault("views", {}).setdefault(k, {})[m] = v[m]
    if (prev.get("inside") or {}).get(m):
        res["inside"] = {**(res.get("inside") or {}), m: prev["inside"][m]}
    ts = {x["t"] for k in ("picks", "holds") for ps in (prev.get(k) or {}).get(m, {}).values() for x in ps} | {x["t"] for k in ("bigcaps", "tech") for x in (prev.get(k) or {}).get(m) or [] if x.get("t")}
    for k in ("profiles", "issues"):
        res[k] = {**{t: v for t, v in (prev.get(k) or {}).items() if t in ts}, **(res.get(k) or {})}
    res.setdefault("stats", {})[m] = {**(res.get("stats") or {}).get(m, {}), "kept": since}
    return True


def news_board(res: dict, today: dt.date) -> list[dict]:
    """경제 뉴스에서 거장마다 열 계기판 — 거시 지표는 새로 받고, 회사들을 센 숫자는 저장된 것(저녁 전체 실행이 센 값)을 쓴다."""
    import econ_data
    import econ_facts
    data = econ_data.collect(today)
    board = econ_facts.build(data, res.get("inside"), (res.get("views") or {}).get("odds"), ((res.get("macro") or {}).get("facts") or {}).get("kr"))
    print(f"계기판 — 거시 {data['stat']} · 사실 {len(board)}개(거장 {len({f['who'] for f in board})}명)")
    return board


def refresh_news() -> int:
    """저장된 페이지에서 경제 뉴스 부분만 새로 만든다 — 지표·종목·토론은 그대로 둔다(아침과 주말)."""
    import news_debate as N
    res = _saved()
    if not res.get("picks"):
        print("::warning::저장된 페이지가 없어 경제 뉴스만 새로 만들 수 없습니다")
        return 0
    today = dt.datetime.now(N.KST).date()
    try:
        board = news_board(res, today)
    except Exception as exc:  # noqa: BLE001 — 계기판이 없으면 오늘 만든 글을 그대로 둔다
        print(f"계기판 실패 — {type(exc).__name__}: {str(exc)[:120]}", file=sys.stderr)
        board = []
    news = N.build(today, _recent_reports(today, 2), res.get("macro"), res.get("news"), _company_names(res), board=board)
    if not news or news == res.get("news"):
        print("경제 뉴스 — 새로 만들지 못해 그대로 둡니다")
        return 0
    res["news"] = news
    _write(res)
    print(f"완료 — 경제 뉴스 {len(news['items'])}개({news['mode']}) · 나머지는 {res.get('generated_at')} 그대로")
    return 0


def main() -> int:
    os.environ.setdefault("TEXT_UNTIL", str(time.time() + TEXT_MIN * 60))
    if "--news" in sys.argv[1:]:
        return refresh_news()
    today = dt.date.fromisoformat(os.getenv("INV_TODAY", "") or dt.date.today().isoformat())
    cache = load_cache()
    stats: dict[str, Any] = {}
    rows: dict[str, list[dict]] = {}
    names: set[str] = set()
    for m, uni in (("KR", lambda: kr_universe(KR_TOP, today)), ("US", lambda: us_universe(US_MAX, today))):
        err = ""
        try:
            base = uni()
        except Exception as exc:  # noqa: BLE001
            print(f"::warning::[{m}] 종목 목록 실패 — {type(exc).__name__}: {exc}")
            base, err = [], f"종목 목록 실패({type(exc).__name__})"
        names |= {b["name"] for b in base}
        t0 = time.time()
        rows[m], stats[m] = fetch_rows(base, cache, today) if base else ([], {"ok": 0})
        if err:
            stats[m]["error"] = err
        if (note := (_KRX if m == "KR" else _US).get("note")):
            stats[m]["note"] = note
        print(f"[{m}] 지표 {stats[m]} · {time.time() - t0:.0f}s")
    if not rows["KR"] and not rows["US"]:
        print("::error::두 시장 모두 지표를 받지 못했습니다 — 어제 페이지를 그대로 둡니다")
        return 1
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, sort_keys=True, indent=0), encoding="utf-8")

    def safe(label: str, fn, fallback):
        """지표를 다 받은 뒤의 곁가지(테마·ETF·거시)가 실패해도 페이지는 나가게 한다."""
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001
            print(f"{label} 실패 — {type(exc).__name__}: {str(exc)[:120]}", file=sys.stderr)
            return fallback

    # 가격(지수·테마·ETF)을 먼저 — 거시 국면(금리·반도체 추세)이 거장 기준에 들어가야 해서 선별보다 앞선다
    kr_lookup = {}
    try:
        kr_lookup = kr_etf_lookup()
    except Exception as exc:  # noqa: BLE001
        print(f"국내 ETF 목록 실패 — {type(exc).__name__}", file=sys.stderr)
    kr_map = {name: hit for name, cs in R.KR_THEMES if (hit := resolve_kr(cs, kr_lookup))}
    tickers = list(INDICES.values()) + [f"{c}.KS" for _, c in kr_map.values()] + [t for _, t in R.US_THEMES]
    tickers += [us for _, _, us, _ in R.ALL_WEATHER] + R.BOGLE["US"]
    for _, _, _, krn in R.ALL_WEATHER:
        if krn and (hit := resolve_kr(krn, kr_lookup)):
            tickers.append(f"{hit[1]}.KS")
    if (hit := resolve_kr(R.BOGLE["KR"], kr_lookup)):
        tickers.append(f"{hit[1]}.KS")
    try:
        prices = fetch_prices(tickers)
    except Exception as exc:  # noqa: BLE001
        print(f"가격 실패 — {type(exc).__name__}", file=sys.stderr)
        prices = {}
    market = safe("국내 지수 보완", lambda: kr_index_fallback({k: prices.get(t, {}) for k, t in INDICES.items()},
                                                              prices, today),
                  {k: prices.get(t, {}) for k, t in INDICES.items()})
    import macro as M
    kr_semis = (kr_map.get("반도체") or (None, None))[1]
    mac = safe("거시·통상", lambda: M.build(market, prices, today, kr_semis), {})
    rg = mac.get("regime", {})
    if mac:
        mac["stances"] = R.macro_rules(rg)
        print(f"거시 {mac.get('stat')} · 국면 {rg}")

    import company_history as H
    import deep_view as D
    prev, empty = _saved(), {"KR": [], "US": []}
    etf = safe("ETF", lambda: etf_picks(prices, kr_lookup), {"dalio": dict(empty), "bogle": dict(empty)})
    cands, ctx = {}, {}
    for m in ("KR", "US"):
        # 한국 종목은 한국 국고채 10년물(ECOS)로 — 없으면 미 10년물(2026-12-08 스킬 반영 전에는 둘 다 미국 금리였다)
        y_m = (rg.get("kr_y10") or rg.get("y10")) if m == "KR" else rg.get("y10")
        cands[m], ctx[m] = R.run_screens(rows[m], extra=D.WIDE,
                                         macro={"y10": y_m,
                                                "semis_broken": (rg.get("semis_broken") or {}).get(m)})
    # 1년 숫자로 뽑은 후보를 여러 해 실적·5년 주가로 다시 거른다(2026-12-27 — 정점 이익만 보고 넷이 14일 내내 같은 회사를 골랐다)
    t0 = time.time()
    months, px = safe("달마다 주가", lambda: D.monthly([r["t"] for m in ("KR", "US") for r in rows[m]] + D.etf_tickers(etf)), ([], {}))
    print(f"달마다 주가 {len(px)}종목 · {len(months)}달 · {time.time() - t0:.0f}s")
    t0, hist = time.time(), H.load()
    first = [c["t"] for i in range(D.WIDE) for m in ("KR", "US") for cs in cands[m].values() for c in cs[i:i + 1]]
    big = [r["t"] for m in ("KR", "US") for r in sorted(rows[m], key=lambda r: -(r.get("mcap") or 0))]
    hstat = safe("여러 해 실적", lambda: H.refresh(hist, first + big, today), {})
    if hstat.get("new"):
        H.save(hist)
    print(f"여러 해 실적 {hstat} · {time.time() - t0:.0f}s")
    lctx = {m: D.lens_ctx(m, ctx[m], rg, months, today) for m in ("KR", "US")}
    facts = safe("회사별 계산", lambda: D.prepare(rows, hist, px, lctx), {})
    misses: dict[str, dict] = {"KR": {}, "US": {}}
    if facts:
        said: dict[str, dict] = {}
        for m in ("KR", "US"):
            n1 = {pid: len(cs) for pid, cs in cands[m].items()}
            cands[m], misses[m] = D.rerank(cands[m], facts, lctx[m], said)
            print(f"[{m}] 여러 해로 거름 " + " · ".join(f"{pid} {n1[pid]}→{len(cs)}" for pid, cs in cands[m].items()))
    n_map = R.macro_n_map(rg)
    issues, istat = scan_issues(cands, today, n_map)
    picks, holds = {}, {}
    for m in ("KR", "US"):
        picks[m], holds[m] = R.apply_issues(cands[m], issues, n_map)
    n_hold = sum(len(v) for m in holds for v in holds[m].values())
    print(f"이슈 점검 {istat} · 보류 {n_hold}건")
    # 픽마다 거시·통상 한 줄(반도체 고평가 논란·통상 부담 업종일 때)
    by_t = {r["t"]: r for m in ("KR", "US") for r in rows[m]}
    for m in ("KR", "US"):
        for pid, ps in picks[m].items():
            for x in ps:
                note = R.macro_note(pid, M.sector_of(by_t.get(x["t"], {})), rg)
                if note:
                    x["macro"] = note

    pick_ts = [x["t"] for m in ("KR", "US") for g in (picks[m], holds[m]) for ps in g.values() for x in ps]
    techs = safe("기술 신호", lambda: fetch_ohlc(pick_ts), {})
    print(f"기술 신호 {len(techs)}/{len(set(pick_ts))}종목")
    attach_plans(picks, holds, by_t, ctx, issues, techs, facts)
    if facts:
        D.attach(picks, facts, lctx, prev, today)
        for m in ("KR", "US"):
            for pid in misses[m]:
                if not picks[m].get(pid) and not misses[m][pid] and not holds[m].get(pid) and (x := D.nearest(pid, rows[m], facts, lctx[m])):
                    misses[m][pid] = [x]

    res: dict[str, Any] = {
        "date": today.isoformat(),
        "generated_at": dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M KST"),
        "market": market,
        "themes": safe("테마", lambda: theme_rows(today, prices, kr_map), dict(empty)),
        "picks": picks, "holds": holds, "issues": {t: v for t, v in issues.items() if v}, "issue_stat": istat,
        "ctx": ctx, "stats": stats, "macro": mac,
        "etf": etf, "misses": misses,
        "changes": safe("달라진 것", lambda: D.changes(picks, holds, cands, misses, prev, rows, facts, lctx), {}) if facts else {},
        "views": safe("시장 전체 계산", lambda: D.market_views(px, rows, etf), {}),
    }
    if prev.get("picks") and "misses" not in prev:
        res["change_note"] = "오늘부터 최근 1년 숫자에 더해 지난 4년 실적과 5년 주가까지 보고 고릅니다. 거르는 법이 바뀐 첫날이라 많이 바뀌었습니다."
    res["consensus"] = consensus(picks)
    # 대형주는 왜 없나(2026-12-14 사용자 질문: '삼성바이오로직스 같은 대기업이 왜 추천에 없나, 누락 아닌가')
    #   — 시장마다 시가총액 상위 종목을 거장 기준에 하나씩 대입해 골랐음·이슈 보류·통과했지만 순위 밖·기준 미달을 보여 준다
    res["bigcaps"] = safe("대형주 판정", lambda: {m: R.bigcap_review(rows[m], picks[m], holds[m], ctx[m], order={p: [c["t"] for c in cs] for p, cs in cands[m].items()} if facts else None,
                                                                 deep=D.gate(facts, lctx[m]) if facts else None) for m in ("KR", "US")}, dict(empty))
    if facts:
        safe("대형주 두 시선", lambda: [D.big_sides(res["bigcaps"][m], facts, lctx[m]) for m in ("KR", "US")], None)
    tech_c, res["startup_stat"] = safe("최근 상장 스타트업", lambda: startup_rows(today, cache), (dict(empty), {}))
    res["tech_cands"] = {m: [{"t": r["t"], "name": r["name"]} for r in tech_c[m]] for m in ("KR", "US")}
    all_rows = {m: rows[m] + tech_c[m] for m in ("KR", "US")}
    # 최근 상장 기업의 재무상태표도 캐시에 남긴다(위에서 한 번 썼지만 그 뒤에 늘었다)
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, sort_keys=True, indent=0), encoding="utf-8")
    res["profiles"], res["profile_stat"] = safe("기업 소개", lambda: company_info(res, all_rows, today), ({}, {}))
    print(f"기업 소개 {res['profile_stat']}")
    res["tech"] = safe("기술 기업", lambda: tech_section(tech_c, rows, ctx, res, issues, today), {"KR": [], "US": []})
    import deep_dive
    import news_debate as N
    kst = dt.datetime.now(N.KST).date()
    kept = {"dive": prev.get("dive") or {}, "dive_log": prev.get("dive_log") or []}
    res.update(safe("오늘의 한 종목", lambda: deep_dive.build(rows, facts, lctx, ctx, picks, misses, res["profiles"], prev, kst, only=os.getenv("INV_DIVE", ""), issues=issues), kept) if facts else kept)
    from company_profiles import INDUSTRY_KO
    import econ_facts
    res["inside"] = (safe("시장 안쪽 숫자", lambda: econ_facts.inside(rows, facts, INDUSTRY_KO, today), {}) if facts else {}) or prev.get("inside") or {}
    for m in ("KR", "US"):
        if not rows[m] and safe("지난 결과 잇기", lambda: keep_market(res, prev, m), False):
            print(f"::warning::[{m}] 자료를 받지 못해 {res['stats'][m]['kept']} 결과를 이어 보여 줍니다")
    board = safe("계기판", lambda: news_board(res, today), [])
    res["news"] = safe("경제 뉴스 토론", lambda: N.build(kst, _recent_reports(kst, 2), mac, prev.get("news"), names, board=board), {}) or prev.get("news") or {}
    _write(res)
    n = sum(len(v) for m in ("KR", "US") for v in picks[m].values())
    print(f"완료 — 픽 {n}개 · 테마 KR {len(res['themes']['KR'])}/US {len(res['themes']['US'])} · "
          f"오늘의 한 종목 {(res['dive'] or {}).get('name', '없음')}({(res['dive'] or {}).get('by', '')}) · 경제 뉴스 {len((res['news'] or {}).get('items', []))}개")
    return 0


if __name__ == "__main__":
    sys.exit(main())
