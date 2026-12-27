"""외부 데이터 출처가 GitHub Actions 에서 실제로 열리는지 한 번에 확인한다(수동 진단 전용).

왜 필요한가
  개발 샌드박스는 증권·정부 사이트 대부분이 막혀 있어, 출처를 고를 근거를 여기서만 얻을 수 있다.
  투자자 관점 탭(한국·미국 지표)과 통상 변경 감지(연방관보·뉴스 RSS)에 쓸 후보를 같은 조건에서 잰다.
  키는 쓰지 않는다. 각 출처는 실패해도 다음으로 넘어가며, 무엇이 왜 안 되는지만 짧게 찍는다.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import time
import traceback

UA = {"User-Agent": "Mozilla/5.0 (compatible; data-source-check/1.0)"}


def section(name: str):
    print(f"\n=== {name}", flush=True)


def attempt(label: str, fn) -> None:
    t = time.time()
    try:
        msg = fn()
        print(f"  ✓ {label} ({time.time() - t:.1f}s) {msg}", flush=True)
    except Exception as exc:  # noqa: BLE001
        last = traceback.format_exception_only(type(exc), exc)[-1].strip()
        print(f"  ✗ {label} ({time.time() - t:.1f}s) {last[:220]}", flush=True)


def krx() -> None:
    section("한국 — pykrx (KRX 정보데이터시스템)")
    from pykrx import stock
    day = {}

    def bday():
        day["d"] = stock.get_nearest_business_day_in_a_week()
        return day["d"]
    attempt("최근 영업일", bday)
    d = day.get("d") or dt.date.today().strftime("%Y%m%d")

    def fund():
        df = stock.get_market_fundamental(d, market="ALL")
        s = df.loc["005930"].to_dict() if "005930" in df.index else {}
        return f"{len(df)}종목 · 열 {list(df.columns)} · 삼성전자 {s}"
    attempt("PER·PBR·EPS·BPS·배당(전 종목)", fund)

    def cap():
        df = stock.get_market_cap(d, market="ALL")
        return f"{len(df)}종목 · 열 {list(df.columns)}"
    attempt("시가총액(전 종목)", cap)

    def k200():
        t = stock.get_index_portfolio_deposit_file("1028")
        return f"코스피200 구성 {len(t)}종목"
    attempt("코스피200 구성", k200)

    def etf():
        end = d
        start = (dt.datetime.strptime(d, "%Y%m%d") - dt.timedelta(days=40)).strftime("%Y%m%d")
        df = stock.get_etf_ohlcv_by_date(start, end, "305720")
        return f"KODEX 2차전지산업 {len(df)}일 · 마지막 종가 {df['종가'].iloc[-1] if len(df) else '-'}"
    attempt("테마 ETF 가격", etf)


def fdr() -> None:
    section("한국·미국 — FinanceDataReader")
    import FinanceDataReader as fdr_

    def listing():
        df = fdr_.StockListing("KRX")
        return f"{len(df)}종목 · 열 {list(df.columns)[:14]}"
    attempt("KRX 상장 목록", listing)

    def price():
        df = fdr_.DataReader("005930", (dt.date.today() - dt.timedelta(days=30)).isoformat())
        return f"삼성전자 {len(df)}일"
    attempt("삼성전자 가격", price)

    def sp500():
        df = fdr_.StockListing("S&P500")
        return f"{len(df)}종목 · 열 {list(df.columns)[:8]}"
    attempt("S&P500 목록", sp500)


def yahoo() -> None:
    section("미국·한국 — yfinance (Yahoo)")
    import yfinance as yf
    keys = ("trailingPE", "forwardPE", "priceToBook", "returnOnEquity", "debtToEquity",
            "currentRatio", "revenueGrowth", "earningsGrowth", "profitMargins", "dividendYield",
            "trailingPegRatio", "beta", "marketCap", "52WeekChange", "freeCashflow", "sector")
    for tk in ("AAPL", "BRK-B", "005930.KS", "373220.KS", "247540.KQ"):
        def info(tk=tk):
            i = yf.Ticker(tk).info
            have = {k: i.get(k) for k in keys if i.get(k) is not None}
            miss = [k for k in keys if i.get(k) is None]
            return f"있음 {len(have)}/{len(keys)} · 없음 {miss} · PER {have.get('trailingPE')} PBR {have.get('priceToBook')} ROE {have.get('returnOnEquity')} D/E {have.get('debtToEquity')}"
        attempt(f"info {tk}", info)
        time.sleep(1)

    def batch():
        df = yf.download(["AAPL", "MSFT", "NVDA", "SPY", "QQQ", "SOXX", "LIT", "005930.KS"],
                         period="3mo", progress=False, auto_adjust=True, threads=False)
        return f"모양 {df.shape}"
    attempt("가격 일괄(8종목·3개월)", batch)

    def bulk_info():
        tks = ["MSFT", "NVDA", "GOOGL", "AMZN", "META", "JPM", "XOM", "JNJ", "KO", "PG",
               "V", "MA", "HD", "COST", "PEP", "MRK", "ABBV", "AVGO", "ORCL", "CVX"]
        ok = 0
        for tk in tks:
            try:
                if yf.Ticker(tk).info.get("trailingPE") is not None:
                    ok += 1
            except Exception:  # noqa: BLE001
                pass
        return f"연속 20종목 info 중 PER 받은 것 {ok}/20 (속도 제한 확인)"
    attempt("연속 info 20건", bulk_info)

    def screen():
        r = yf.screen("undervalued_large_caps", count=25)
        q = r.get("quotes", [])
        return f"{len(q)}건 · 필드 예 {sorted(q[0].keys())[:20] if q else '-'}"
    attempt("야후 스크리너(predefined)", screen)


def sec() -> None:
    section("미국 — SEC EDGAR XBRL frames (전 기업 한 번에)")
    import requests
    hdr = {"User-Agent": "data-source-check/1.0"}

    def frames():
        r = requests.get("https://data.sec.gov/api/xbrl/frames/us-gaap/StockholdersEquity/USD/CY2025Q3I.json",
                         headers=hdr, timeout=30)
        n = len(r.json().get("data", [])) if r.status_code == 200 else 0
        return f"HTTP {r.status_code} · {n}개 기업"
    attempt("자본총계 frames", frames)


def trade_sources() -> None:
    section("통상 변경 감지 — 연방관보 API · 뉴스 RSS")
    import feedparser
    import requests
    since = (dt.date.today() - dt.timedelta(days=7)).isoformat()

    def fedreg():
        url = "https://www.federalregister.gov/api/v1/documents.json"
        params = {"per_page": 20, "order": "newest",
                  "conditions[publication_date][gte]": since,
                  "conditions[agencies][]": ["trade-representative-office-of-united-states",
                                             "international-trade-administration",
                                             "industry-and-security-bureau"],
                  "fields[]": ["title", "publication_date", "html_url", "agencies", "type"]}
        r = requests.get(url, params=params, headers=UA, timeout=30)
        j = r.json() if r.status_code == 200 else {}
        res = j.get("results", [])
        return f"HTTP {r.status_code} · 최근 7일 {j.get('count', 0)}건 · 예 {[x.get('title', '')[:60] for x in res[:3]]}"
    attempt("연방관보(USTR·ITA·BIS, 7일)", fedreg)

    def fedreg_term():
        url = "https://www.federalregister.gov/api/v1/documents.json"
        params = {"per_page": 10, "order": "newest", "conditions[term]": "Korea battery OR \"section 301\" Korea",
                  "conditions[publication_date][gte]": (dt.date.today() - dt.timedelta(days=60)).isoformat()}
        r = requests.get(url, params=params, headers=UA, timeout=30)
        j = r.json() if r.status_code == 200 else {}
        return f"HTTP {r.status_code} · 60일 {j.get('count', 0)}건 · 예 {[x.get('title', '')[:60] for x in j.get('results', [])[:3]]}"
    attempt("연방관보 검색어(한국·301조, 60일)", fedreg_term)

    for q in ("배터리 관세 when:7d", "중국 수출통제 배터리 when:7d", "EU battery regulation when:7d",
              "USTR Section 301 Korea when:7d"):
        def gnews(q=q):
            import urllib.parse
            hl = "hl=ko&gl=KR&ceid=KR:ko" if any("가" <= c <= "힣" for c in q) else "hl=en-US&gl=US&ceid=US:en"
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&{hl}"
            f = feedparser.parse(requests.get(url, headers=UA, timeout=30).content)
            return f"{len(f.entries)}건 · 예 {[e.get('title', '')[:50] for e in f.entries[:2]]}"
        attempt(f"구글 뉴스 RSS '{q}'", gnews)

    for url in ("https://www.korea.kr/rss/pressrelease.xml", "https://www.korea.kr/rss/policy.xml",
                "https://ustr.gov/rss.xml"):
        def rss(url=url):
            r = requests.get(url, headers=UA, timeout=30)
            f = feedparser.parse(r.content)
            return f"HTTP {r.status_code} · {len(f.entries)}건 · 예 {[e.get('title', '')[:40] for e in f.entries[:2]]}"
        attempt(f"RSS {url}", rss)


def invest() -> None:
    section("투자자 탭 — 세부 필드·속도")
    import FinanceDataReader as fdr_
    import yfinance as yf
    box = {}

    def listing():
        df = fdr_.StockListing("KRX")
        box["kr"] = df
        top = df.sort_values("Marcap", ascending=False).head(5) if "Marcap" in df.columns else df.head(5)
        return f"열 {list(df.columns)} · 상위 {list(zip(top['Code'], top['Name'], top['Market']))}"
    attempt("KRX 목록 전체 열", listing)

    def etfs():
        df = fdr_.StockListing("ETF/KR")
        box["etf"] = df
        pats = ["2차전지", "반도체", "조선", "방산", "원자력", "바이오", "은행", "자동차", "건설", "철강",
                "증권", "화장품", "게임", "로봇", "전력", "인터넷", "AI", "200", "국고채", "금현물", "S&P500"]
        hits = {p: [n for n in df["Name"].tolist() if p in n][:3] for p in pats}
        return f"{len(df)}개 · 열 {list(df.columns)} · 일치 {hits}"
    attempt("국내 ETF 목록", etfs)

    keys = ("currentPrice", "regularMarketPrice", "trailingEps", "bookValue", "sharesOutstanding",
            "financialCurrency", "currency", "operatingMargins", "fiftyDayAverage", "twoHundredDayAverage",
            "fiftyTwoWeekLow", "fiftyTwoWeekHigh", "enterpriseToEbitda", "totalCash", "totalDebt",
            "freeCashflow", "dividendYield", "payoutRatio", "revenueGrowth", "earningsGrowth", "sector")

    def kr_fields():
        i = yf.Ticker("005930.KS").info
        return {k: i.get(k) for k in keys}
    attempt("삼성전자 info 세부", kr_fields)

    def bs():
        out = {}
        for tk in ("005930.KS", "373220.KS", "AAPL"):
            b = yf.Ticker(tk).balance_sheet
            rows = [r for r in b.index if any(w in r for w in ("Total Liabilities", "Stockholders Equity",
                                                                "Total Equity", "Common Stock Equity"))]
            out[tk] = {r: (float(b.loc[r].iloc[0]) if len(b.columns) else None) for r in rows[:4]}
        return out
    attempt("재무상태표(부채총계·자본총계)", bs)

    def kr_speed():
        df = box.get("kr")
        if df is None:
            return "목록 없음"
        df = df[df["Market"].isin(["KOSPI", "KOSDAQ"])].sort_values("Marcap", ascending=False).head(100)
        t0, ok, eps, bv = time.time(), 0, 0, 0
        for code, mkt in zip(df["Code"], df["Market"]):
            try:
                i = yf.Ticker(f"{code}.{'KS' if mkt == 'KOSPI' else 'KQ'}").info
                ok += 1
                eps += i.get("trailingEps") is not None
                bv += i.get("bookValue") is not None
            except Exception:  # noqa: BLE001
                pass
        return f"한국 상위 100 info {ok}/100 · EPS {eps} · BPS {bv} · {time.time() - t0:.0f}s"
    attempt("한국 100종목 info 속도", kr_speed)

    def us_speed():
        sp = fdr_.StockListing("S&P500")["Symbol"].tolist()[:150]
        t0, ok, pe = time.time(), 0, 0
        for tk in sp:
            try:
                i = yf.Ticker(tk.replace(".", "-")).info
                ok += 1
                pe += i.get("trailingPE") is not None
            except Exception:  # noqa: BLE001
                pass
        return f"미국 150 info {ok}/150 · PER {pe} · {time.time() - t0:.0f}s"
    attempt("미국 150종목 info 속도", us_speed)

    def etf_prices():
        tks = ["XLK", "XLF", "XLE", "XLV", "SMH", "LIT", "ICLN", "URA", "ITA", "IGV", "XBI", "GLD", "TLT",
               "DBC", "TIP", "SPY", "QQQ", "069500.KS", "305720.KS", "091160.KS"]
        df = yf.download(tks, period="6mo", progress=False, auto_adjust=True, threads=False)["Close"]
        last = df.ffill().iloc[-1]
        return f"모양 {df.shape} · 비어 있는 열 {[c for c in df.columns if df[c].dropna().empty]}"
    attempt("ETF 가격(미국 17·한국 3)", etf_prices)


def ipo() -> None:
    """최근 상장 기업(스타트업) 목록 — 2026-12-08 사용자 요청('지금 상장한 스타트업 중 저평가')용 출처 후보."""
    section("최근 상장 — 야후 종목 찾기(미국) · SEC 전문 검색 · 야후 첫 거래일 · KRX 상장일")
    import requests
    today = dt.date.today()

    def us_new():
        import json
        import investors as I
        rows, stat = I.us_ipo_universe(today)
        # 예전 목록(나스닥 IPO 달력, 12-17 까지)에서 지표를 받아 둔 회사가 새 목록에도 있는가
        sp = {x["t"] for x in I.us_universe(600)}
        old = {t for t in json.loads(I.CACHE.read_text(encoding="utf-8")) if "." not in t} - sp
        new = {x["t"] for x in rows}
        years = {}
        for x in rows:
            years[x["listed"][:4]] = years.get(x["listed"][:4], 0) + 1
        return (f"{stat} · 최근 {I.IPO_YEARS}년 {len(rows)}곳 {years} · 예전 목록 {len(old)}곳 중 {len(old & new)}곳 포함\n      예전에만: {sorted(old - new)}"
                f"\n      새로 들어옴: {[(x['t'], x['name'][:24], x['listed']) for x in rows if x['t'] not in old]}")
    attempt("미국 최근 상장(investors.us_ipo_universe)", us_new)
    sec_hdr = {"User-Agent": "data-source-check/1.0"}

    def efts():
        r = requests.get("https://efts.sec.gov/LATEST/search-index", headers=sec_hdr, timeout=30,
                         params={"forms": "424B4", "dateRange": "custom",
                                 "startdt": (today - dt.timedelta(days=90)).isoformat(), "enddt": today.isoformat()})
        j = r.json() if r.status_code == 200 else {}
        hits = (j.get("hits") or {}).get("hits") or []
        tot = ((j.get("hits") or {}).get("total") or {}).get("value")
        ex = [(h.get("_source") or {}).get("display_names", [""])[:1] for h in hits[:3]]
        return f"HTTP {r.status_code} · 424B4 90일 {tot}건 · 예 {ex}"
    attempt("SEC 전문 검색(424B4 최종 투자설명서)", efts)

    def tickers():
        r = requests.get("https://www.sec.gov/files/company_tickers_exchange.json", headers=sec_hdr, timeout=30)
        j = r.json() if r.status_code == 200 else {}
        return f"HTTP {r.status_code} · 칸 {j.get('fields')} · {len(j.get('data') or [])}종목"
    attempt("SEC 티커·거래소 목록", tickers)
    import yfinance as yf
    for tk in ("RDDT", "ALAB", "CRWV", "CRCL", "FIG", "ARM"):
        def first(tk=tk):
            i = yf.Ticker(tk).info
            ftd = i.get("firstTradeDateMilliseconds") or (i.get("firstTradeDateEpochUtc") or 0) * 1000
            when = dt.datetime.utcfromtimestamp(ftd / 1000).date().isoformat() if ftd else None
            biz = str(i.get("longBusinessSummary") or "")
            import re
            fy = re.search(r"(?:founded|incorporated) in (\d{4})", biz)
            return (f"첫 거래 {when} · 시총 {i.get('marketCap')} · 매출 {i.get('totalRevenue')} · 매출성장 {i.get('revenueGrowth')} "
                    f"· 설립 {fy.group(1) if fy else '-'} · 거래소 {i.get('exchange')}")
        attempt(f"야후 {tk}", first)
        time.sleep(0.5)
    for tk in ("277810.KQ", "440110.KQ", "462870.KS"):
        def first_kr(tk=tk):
            i = yf.Ticker(tk).info
            ftd = i.get("firstTradeDateMilliseconds") or (i.get("firstTradeDateEpochUtc") or 0) * 1000
            biz = str(i.get("longBusinessSummary") or "")
            import re
            fy = re.search(r"(?:founded|incorporated|established) in (\d{4})", biz)
            return (f"첫 거래 {dt.datetime.utcfromtimestamp(ftd / 1000).date() if ftd else None} · 매출 {i.get('totalRevenue')} "
                    f"· 매출성장 {i.get('revenueGrowth')} · 설립 {fy.group(1) if fy else '-'}")
        attempt(f"야후 {tk}", first_kr)

    def krx_desc():
        import FinanceDataReader as fdr
        df = fdr.StockListing("KRX-DESC")
        rec = df[df["ListingDate"] >= str(today - dt.timedelta(days=3 * 365))]
        return f"{df.shape} · 3년 내 상장 {len(rec)} · 칸 {list(df.columns)}"
    attempt("KRX 상장일(FinanceDataReader KRX-DESC)", krx_desc)


def bars() -> None:
    """미국 일봉이 어디까지 와 있고, 개별 시세로 마지막 장까지 이어지는가(investors.catch_up)."""
    section("미국 일봉 — 마지막 날짜와 개별 시세로 이은 결과")
    import investors as I
    names = ["^GSPC", "^IXIC", "^TNX", "^VIX", "SPY", "SMH", "069500.KS", "^KS11", "KRW=X"]

    def raw():
        got = I.fetch_prices(names, quote=lambda _t: None)
        return " · ".join(f"{t} {v.get('date')} {v.get('last')}" for t, v in got.items())
    attempt("일봉만", raw)

    def joined():
        got = I.fetch_prices(names)
        return " · ".join(f"{t} {v.get('date')} {v.get('last')} ({v.get('d1')}%)" for t, v in got.items())
    attempt("개별 시세로 이음", joined)
    attempt("개별 시세", lambda: " · ".join(f"{t} {q['date']} {q['Close']}" for t in names[:6] if (q := I._last_quote(t))))


def captions() -> None:
    """유튜브가 이 서버에서 자막을 내주는가 — 내주면 Gemini 가 아닌 모델로도 영상을 정리할 수 있다. 모두 40초까지만 기다린다."""
    section("유튜브 자막 — 최근 글의 영상 여섯 편")
    import json
    import threading
    from pathlib import Path
    from transcripts import _transcript_api
    rows = json.loads((Path(__file__).resolve().parent.parent / "site/data/reports.json").read_text(encoding="utf-8"))["reports"]
    seen: dict = {}
    for r in sorted(rows, key=lambda r: r["date"], reverse=True):
        seen.setdefault(r["channel"], r)            # 채널마다 한 편씩
    got: dict = {}

    def read(vid: str) -> None:
        try:
            got[vid] = f"✓ {len(_transcript_api(vid)):,}자"
        except Exception as exc:  # noqa: BLE001
            got[vid] = f"✗ {type(exc).__name__}: {' '.join(str(exc).split())[:150]}"
    chosen = list(seen.values())[:6]
    jobs = [threading.Thread(target=read, args=(r["video_id"],), daemon=True) for r in chosen]     # 멈춘 요청이 프로그램을 붙잡지 않게
    for j in jobs:
        j.start()
    end = time.time() + 40
    for r, j in zip(chosen, jobs):
        j.join(max(0.1, end - time.time()))
        print(f"  {r['channel']} {r['video_id']}: {got.get(r['video_id'], '✗ 40초 안에 답이 없음')}", flush=True)


def ecos() -> None:
    """한국은행 ECOS(공개 데모 키 sample, 호출당 10행) — 한국 기준금리·국고채 금리를 거장 기준에 쓰려는 확인(2026-12-08)."""
    section("한국은행 ECOS — 기준금리·국고채")
    import requests
    base = "https://ecos.bok.or.kr/api"
    today = dt.date.today()
    start = (today - dt.timedelta(days=20)).strftime("%Y%m%d")
    end = today.strftime("%Y%m%d")

    def items():
        r = requests.get(f"{base}/StatisticItemList/sample/json/kr/1/10/817Y002", timeout=30)
        rows = ((r.json() or {}).get("StatisticItemList") or {}).get("row") or []
        return f"HTTP {r.status_code} · " + " / ".join(f"{x.get('ITEM_CODE')}={x.get('ITEM_NAME')}" for x in rows)
    attempt("시장금리(일별) 항목 목록 817Y002", items)
    for name, (stat, item) in {"기준금리": ("722Y001", "0101000"), "국고채3년": ("817Y002", "010200000"),
                               "국고채10년(추정)": ("817Y002", "010210000")}.items():
        def series(stat=stat, item=item):
            r = requests.get(f"{base}/StatisticSearch/sample/json/kr/1/10/{stat}/D/{start}/{end}/{item}", timeout=30)
            rows = ((r.json() or {}).get("StatisticSearch") or {}).get("row") or []
            last = rows[-1] if rows else {}
            return f"HTTP {r.status_code} · {len(rows)}행 · 마지막 {last.get('TIME')} {last.get('ITEM_NAME1')} {last.get('DATA_VALUE')}"
        attempt(f"{name} 일별", series)


def news() -> None:
    """투자 거장 '경제 뉴스' 칸에 들어갈 기사 — 어느 출처가 열리고, 무엇이 어떤 순서로 들어오는지 본다."""
    section("경제 뉴스 — 출처마다 열리는가")
    import news_debate as N
    raw = os.getenv("NEWS_RAW") == "1"          # 묶기·순위 규칙을 손볼 때 — 들어온 기사를 그대로 찍는다
    got: dict[str, list] = {}

    def one(src):
        got[src[2]] = xs = N.fetch(src)
        return f"{len(xs)}건 · 요약문 {sum(len(x['text']) >= 40 for x in xs)}건 · {xs[-1]['at'][5:] if xs else '-'} ~ {xs[0]['at'][5:] if xs else '-'}"
    for src in N.SOURCES:
        attempt(f"{src[0] or '구글 뉴스'}({src[1]})", lambda src=src: one(src))
        for x in got.get(src[2], []) if raw else []:
            print("RAW " + json.dumps(x, ensure_ascii=False))

    def saved(src):
        if src[2] not in got:
            raise OSError("위에서 받지 못함")
        return got[src[2]]
    section("고른 기사")
    items, stat = N.collect(dt.datetime.now(N.KST).date(), None, saved)
    print(f"  {stat}")
    for i, x in enumerate(items, 1):
        print(f"  {i:3}. {x['date'][5:]} 매체{x['n']} [{x['source']}] {x['title']} — {x['text'][:80]}")


def history() -> None:
    """투자 거장의 깊은 분석에 쓸 여러 해 실적 — 로그에 한 줄씩 찍는다(개발 환경에서는 야후가 막혀 있어, 규칙을 손볼 때 이 로그로 본다)."""
    section("회사마다 여러 해 실적 — 야후")
    import company_history as H
    import investors as I
    today = dt.date.today()
    only = [t for t in os.getenv("HIST_ONLY", "").split() if t]
    uni = {m: fn() for m, fn in (("KR", lambda: I.kr_universe(I.KR_TOP, today)), ("US", lambda: I.us_universe(I.US_MAX)))}
    if only:
        uni = {m: [b for b in rows if b["t"] in only] for m, rows in uni.items()}
    cache: dict = {}
    fund = I.load_cache()
    for m, base in uni.items():
        t0 = time.time()
        rows, st = I.fetch_rows(base, fund, today)
        print(f"  [{m}] 지표 {st} · {time.time() - t0:.0f}s", flush=True)
        for r in rows:
            print("DUMP|row|" + json.dumps({k: v for k, v in r.items() if k != "biz"}, ensure_ascii=False, separators=(",", ":")))
        t0 = time.time()
        st = H.refresh(cache, [b["t"] for b in base], today, budget_sec=2400)
        print(f"  [{m}] 여러 해 실적 {st} · {time.time() - t0:.0f}s", flush=True)
    for t, v in cache.items():
        print(f"DUMP|hist|{t}|" + json.dumps(v, ensure_ascii=False, separators=(",", ":")))
    import yfinance as yf
    ts = [b["t"] for rows in uni.values() for b in rows] + ["^KS11", "^GSPC", "069500.KS", "SPY", "^TNX", "KRW=X"]
    t0 = time.time()
    df = yf.download(ts, period="5y", interval="1mo", auto_adjust=True, progress=False, threads=True)["Close"]
    print(f"  달마다 종가 {df.shape} · {time.time() - t0:.0f}s", flush=True)
    print("DUMP|months|" + json.dumps([str(d)[:7] for d in df.index]))
    for t in df.columns:
        print(f"DUMP|px|{t}|" + json.dumps([None if v != v else float(f"{v:.5g}") for v in df[t]], separators=(",", ":")))


def econ() -> None:
    """경제 뉴스 토론의 '거장마다 여는 계기판'에 쓸 거시 지표 — 어디가 열리고, 통계 번호가 무엇인지.
    2026-12-27: 미 연준 FRED 의 CSV 는 Actions 에서 답이 오지 않는다(30개 모두 30초 대기 초과). 한국은행 ECOS·야후 일봉은 열린다."""
    section("거시 지표 — 미국 공식 자료")
    import requests
    today = dt.date.today()

    def js(url: str, **params):
        r = requests.get(url, params=params or None, timeout=20)
        if r.status_code != 200:
            raise OSError(f"HTTP {r.status_code} {r.text[:80]!r}")
        return r.json()
    fiscal = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"

    def interest() -> str:
        rows = js(fiscal + "v1/accounting/mts/mts_table_9", sort="-record_date", **{"page[size]": "80"}).get("data") or []
        for x in rows[:40]:
            print("DUMP|mts|" + json.dumps({k: x.get(k) for k in ("record_date", "classification_desc", "current_month_rcpt_outly_amt", "current_fytd_rcpt_outly_amt", "prior_fytd_rcpt_outly_amt", "record_type_cd", "data_type_cd")}))
        return f"{len(rows)}행 · {rows[0].get('record_date') if rows else '-'}"
    attempt("미 재무부 월간 재정(이자·세입)", interest)

    def cash() -> str:
        rows = js(fiscal + "v1/accounting/dts/operating_cash_balance", sort="-record_date", **{"page[size]": "8"}).get("data") or []
        return json.dumps(rows[:4], ensure_ascii=False)[:700]
    attempt("미 재무부 하루 현금(정부 통장)", cash)
    attempt("미 나랏빚(하루)", lambda: json.dumps((js(fiscal + "v2/accounting/od/debt_to_penny", sort="-record_date", **{"page[size]": "2"}).get("data") or [])[:2])[:300])

    def soma() -> str:
        rows = ((js("https://markets.newyorkfed.org/api/soma/summary.json").get("soma") or {}).get("summary")) or []
        print("DUMP|soma|" + json.dumps([[x.get("asOfDate"), x.get("total")] for x in rows[-560:]], separators=(",", ":")))
        return f"{len(rows)}행 {rows[-1] if rows else ''}"
    attempt("뉴욕 연은 — 연준이 가진 채권", soma)

    def rrp() -> str:
        rows = ((js("https://markets.newyorkfed.org/api/rp/reverserepo/propositions/search.json", startDate=(today - dt.timedelta(days=400)).isoformat(), endDate=today.isoformat()).get("repo") or {}).get("operations")) or []
        print("DUMP|rrp|" + json.dumps([[x.get("operationDate"), x.get("totalAmtAccepted")] for x in rows][:300], separators=(",", ":")))
        return f"{len(rows)}행 {json.dumps(rows[0])[:300] if rows else ''}"
    attempt("뉴욕 연은 — 맡긴 여윳돈(역레포)", rrp)

    def curve(kind: str) -> str:
        r = requests.get(f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{today.year}/all", params={"type": kind, "field_tdr_date_value": str(today.year), "page": "", "_format": "csv"}, headers=UA, timeout=20)
        ln = r.text.splitlines()
        return f"HTTP {r.status_code} · {len(ln)}행 · {ln[0][:160] if ln else ''} · {ln[1][:160] if len(ln) > 1 else ''}"
    for kind in ("daily_treasury_yield_curve", "daily_treasury_real_yield_curve"):
        attempt(f"미 재무부 금리표 {kind}", lambda kind=kind: curve(kind))
    for sid in ("CUUR0000SA0", "LNS14000000"):
        attempt(f"미 노동통계국 {sid}", lambda sid=sid: json.dumps(js(f"https://api.bls.gov/publicAPI/v1/timeseries/data/{sid}"))[:420])
    for ind in ("NY.GDP.MKTP.CD", "CM.MKT.LCAP.GD.ZS"):
        attempt(f"세계은행 {ind}", lambda ind=ind: json.dumps([[x["country"]["value"], x["date"], x["value"]] for x in js(f"https://api.worldbank.org/v2/country/USA;KOR/indicator/{ind}", format="json", per_page="40", date="2010:2026")[1]])[:900])
    attempt("FRED(기본 이름표로 한 번)", lambda: requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10&cosd=2026-12-01", timeout=15).text[:80])

    section("거시 지표 — 한국은행 통계 번호")

    def get(path: str) -> dict:
        r = requests.get(f"https://ecos.bok.or.kr/api/{path}", timeout=20)
        r.raise_for_status()
        return r.json()

    def items(code: str, a: int) -> str:
        rows = (get(f"StatisticItemList/sample/json/kr/{a}/{a + 9}/{code}/").get("StatisticItemList") or {}).get("row") or []
        got = {}
        for x in rows:
            got.setdefault((x.get("ITEM_CODE"), x.get("ITEM_NAME"), x.get("GRP_NAME")), []).append(f"{x.get('CYCLE')}~{x.get('END_TIME')}")
        return " / ".join(f"{c}={n}[{g}]({','.join(v)})" for (c, n, g), v in got.items())[:1500] or "없음"
    for code, pages in (("511Y002", 5), ("121Y006", 4), ("901Y054", 2), ("901Y056", 2), ("901Y055", 1), ("901Y032", 2), ("901Y033", 2), ("901Y034", 1), ("901Y035", 1), ("901Y026", 1), ("901Y037", 1), ("901Y020", 1),
                        ("901Y027", 5), ("817Y002", 5), ("402Y014", 1), ("401Y015", 1), ("403Y001", 1), ("403Y003", 1), ("403Y005", 1), ("301Y013", 2), ("301Y017", 2), ("901Y038", 1), ("901Y100", 1), ("901Y103", 1),
                        ("902Y001", 1), ("902Y006", 1), ("902Y015", 1), ("200Y113", 1), ("200Y105", 1), ("200Y109", 1), ("111Y002", 1), ("731Y004", 1), ("901Y117", 1), ("901Y064", 1), ("901Y074", 1), ("901Y077", 1)):
        for k in range(pages):
            attempt(f"ECOS {code} {k * 10 + 1}~", lambda code=code, k=k: items(code, k * 10 + 1))

    def series(code: str, cyc: str, a: str, b: str, item: str) -> str:
        rows = (get(f"StatisticSearch/sample/json/kr/1/10/{code}/{cyc}/{a}/{b}/{item}/").get("StatisticSearch") or {}).get("row") or []
        return f"{rows[0].get('ITEM_NAME1') if rows else ''} {rows[0].get('UNIT_NAME') if rows else ''} · " + " ".join(f"{x.get('TIME')}:{x.get('DATA_VALUE')}" for x in rows)
    for code, item in (("901Y054", "MO3AB"), ("901Y054", "MO3AA"), ("121Y006", "BECBLA0302"), ("901Y118", "T002"), ("161Y006", "BBHA00"), ("901Y062", "P63ACA"), ("901Y063", "P64ACA"), ("511Y002", "FME"), ("901Y067", "I16E"), ("901Y027", "I61BA")):
        attempt(f"ECOS {code}/{item} 해마다", lambda code=code, item=item: series(code, "A", str(today.year - 10), str(today.year), item))
        attempt(f"ECOS {code}/{item} 달마다", lambda code=code, item=item: series(code, "M", f"{today.year}03", f"{today.year}12", item))


def links() -> None:
    """통상현황·용어집에 적어 둔 바깥 주소가 아직 열리는지 — 기관이 홈페이지를 바꾸면 조용히 끊긴다."""
    section("바깥 링크")
    import html
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path
    import requests
    site = Path(__file__).resolve().parent.parent / "site"
    where: dict[str, list[str]] = {}
    for page in ("trade", "glossary"):
        for f in sorted((site / page).glob("*.html")):             # 용어집은 화마다 쪽이 나뉘어 있다(출처는 src.html)
            for u in re.findall(r'href="(https?://[^"]+)"', f.read_text(encoding="utf-8")):
                where.setdefault(html.unescape(u), []).append(page)

    def look(u: str) -> tuple[str, str]:
        for _ in range(2):
            try:
                r = requests.get(u, headers={**UA, "Accept": "text/html,*/*"}, timeout=20, stream=True)
                r.close()
                return str(r.status_code), r.url if r.url.rstrip("/") != u.rstrip("/") else ""
            except Exception as exc:  # noqa: BLE001
                last = type(exc).__name__
        return last, ""
    with ThreadPoolExecutor(max_workers=8) as ex:
        for (u, pages), (state, moved) in zip(where.items(), ex.map(look, where)):
            # 403·429 는 자동 접속을 막는 것이라 사람은 열 수 있다. 404·410 과 접속 실패만 손볼 것이다
            mark = "✓" if state.startswith("2") else "·" if state in ("401", "403", "405", "406", "429", "503") else "✗"
            print(f"  {mark} {state:<18} {'/'.join(dict.fromkeys(pages)):<14} {u[:120]}" + (f"  → {moved[:110]}" if moved else ""))


if __name__ == "__main__":
    which = sys.argv[1:] or ["krx", "fdr", "yahoo", "sec", "trade"]
    for name, fn in (("krx", krx), ("fdr", fdr), ("yahoo", yahoo), ("sec", sec), ("trade", trade_sources),
                     ("invest", invest), ("ipo", ipo), ("bars", bars), ("captions", captions), ("ecos", ecos), ("news", news), ("history", history), ("econ", econ), ("links", links)):
        if name in which:
            try:
                fn()
            except Exception as exc:  # noqa: BLE001
                print(f"  ✗ {name} 전체 실패 — {type(exc).__name__}: {str(exc)[:200]}")
