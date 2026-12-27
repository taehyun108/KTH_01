"""거시 지표 모으기 — 경제 뉴스 토론에서 거장마다 다른 숫자를 근거로 들 수 있게(2026-12-27).

왜 필요한가: 뉴스 토론이 날마다 '현금을 쥐고 기다린다', '10년 뒤를 본다' 같은 원칙 문장만 바꿔 적고 있었다. 사람마다 실제로
볼 만한 숫자(버핏은 석 달 국채 이자, 막스는 회사채 금리 차, 드러켄밀러는 연준이 푼 돈 …)를 받아 두고, 그 숫자에서 이야기를 시작하게 한다.

출처(모두 키 없이, 공식 기관이 자동 조회용으로 열어 둔 곳)
  야후 일봉 10년 · 미국 연준 FRED 의 CSV · 미국 재무부 FiscalData(이자·관세·정부 통장) · 뉴욕 연은(연준이 산 채권·맡긴 여윳돈)
  · 세계은행(회사들 몸값 ÷ 경제 규모) · 한국은행 ECOS(공개 데모 키 — 한 번에 10행)
  FRED 는 브라우저인 척하는 이름표(Mozilla/5.0 …)에는 답을 주지 않아 도구 이름을 그대로 쓴다(2026-12-27 확인).
한 곳이 막혀도 나머지로 이어진다 — 없는 지표에 기대는 문장은 만들지 않을 뿐이다.
한국은행의 달마다 값은 cache/ecos.json 에 쌓아 두고, 다음부터는 최근 열 달만 다시 받는다.
"""
from __future__ import annotations

import bisect
import datetime as dt
import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

YEARS = 10
CACHE = Path(__file__).resolve().parent.parent / "cache/ecos.json"

# 우리 이름 → (야후 기호, 화면에 적을 이름, 단위, 소수 자리)
YAHOO: dict[str, tuple[str, str, str, int]] = {
    "us10y": ("^TNX", "미국 10년 국채 금리", "%", 2), "us3m": ("^IRX", "미국 석 달 국채 금리", "%", 2), "us30y": ("^TYX", "미국 30년 국채 금리", "%", 2),
    "usdkrw": ("KRW=X", "원/달러 환율", "원", 0), "usdcny": ("CNY=X", "달러당 위안", "위안", 2), "usdjpy": ("JPY=X", "달러당 엔", "엔", 1),
    "wti": ("CL=F", "서부텍사스산 원유(WTI)", "달러", 1), "gas": ("NG=F", "미국 천연가스", "달러", 2), "copper": ("HG=F", "구리", "달러", 2), "gold": ("GC=F", "금", "달러", 0),
    "kospi": ("^KS11", "코스피", "", 0), "sp500": ("^GSPC", "S&P 500", "", 0), "sox": ("^SOX", "미국 반도체지수", "", 0), "vix": ("^VIX", "공포지수(VIX)", "", 1),
    "spy": ("SPY", "미국 큰 회사 500곳", "", 0), "tlt": ("TLT", "미국 장기 국채", "", 0), "dbc": ("DBC", "원자재", "", 0),
    "xhb": ("XHB", "미국 주택 건설사", "", 0), "xrt": ("XRT", "미국 소매점", "", 0), "iyt": ("IYT", "미국 운송 회사", "", 0), "kre": ("KRE", "미국 지방은행", "", 0),
}
# 나라마다 하나씩, 달러로 값이 매겨진 ETF — 템플턴의 '어느 나라가 가장 빠져 있나'
COUNTRIES = {"EWY": "한국", "SPY": "미국", "EWJ": "일본", "FXI": "중국", "INDA": "인도", "EWT": "대만", "EWG": "독일", "EWU": "영국", "EWQ": "프랑스", "EWZ": "브라질",
             "EWW": "멕시코", "EWA": "호주", "EWC": "캐나다", "EWH": "홍콩", "EZA": "남아프리카공화국", "TUR": "튀르키예"}
# FRED 번호 → (이름, 단위, 소수 자리)
FRED: dict[str, tuple[str, str, str, int]] = {
    "hy": ("BAMLH0A0HYM2", "신용 낮은 회사가 국채보다 더 무는 이자", "%p", 2), "real10": ("DFII10", "물가를 뺀 미국 10년 금리", "%", 2),
    "mort": ("MORTGAGE30US", "미국 30년 주택대출 금리", "%", 2), "sloos": ("DRTSCILM", "대출 심사를 조인 은행 비율", "%p", 1),
    "card": ("DRCCLACBS", "미국 카드빚 연체율", "%", 2), "permit": ("PERMIT", "미국 새 집 허가", "천 채", 0),
}
# 한국은행의 달마다 값 → (통계표, 항목(들), 이름, 단위, 소수 자리)
ECOS_M: dict[str, tuple[str, str, str, str, int]] = {
    "kmort": ("121Y006", "BECBLA0302", "한국 주택담보대출 금리", "%", 2), "kover": ("901Y054", "MO3AB/AB", "한국 가계대출 연체율", "%", 2), "kcorp": ("901Y054", "MO3AA/AB", "한국 기업대출 연체율", "%", 2),
    "kexp": ("901Y118", "T002", "한국 수출", "천 달러", 0), "km2": ("161Y006", "BBHA00", "한국에 풀린 돈(M2)", "십억 원", 0), "kapt": ("901Y062", "P63ACA", "서울 아파트값", "", 1),
    "kcsi": ("511Y002", "FME/99988", "소비자심리지수", "", 0), "keat": ("511Y002", "FMCCC/99988", "외식비를 늘리겠다는 마음", "", 0), "khouse": ("511Y002", "FMFB/99988", "집값이 오를 거라는 마음", "", 0),
    "kstock": ("511Y002", "FMDH/99988", "주식값이 오를 거라는 마음", "", 0), "klead": ("901Y067", "I16E", "한국 경기 선행지수", "", 1), "kmargin": ("901Y056", "S23E", "빚내서 산 주식", "", 0),
    "kwait": ("901Y056", "S23A", "주식 사려고 맡겨 둔 돈", "", 0), "ktrade": ("403Y005", "A", "수출품으로 살 수 있는 수입품의 양", "", 1),
}


class S:
    """날짜 순서대로 적힌 값 하나 — 지금 값, 며칠 전 값, 지난 몇 해 가운데 몇 % 자리인지."""
    __slots__ = ("d", "v", "name", "unit", "nd", "src")

    def __init__(self, pairs: list[tuple[str, float]], name: str = "", unit: str = "", nd: int = 2, src: str = ""):
        pairs = sorted((str(d)[:10], float(v)) for d, v in pairs if v is not None and v == v)
        self.d, self.v = [p[0] for p in pairs], [p[1] for p in pairs]
        self.name, self.unit, self.nd, self.src = name, unit, nd, src

    def __bool__(self) -> bool:
        return len(self.v) > 1

    @property
    def now(self) -> float:
        return self.v[-1]

    @property
    def day(self) -> str:
        return self.d[-1]

    def _i(self, days: int) -> int:
        """지금부터 days 일 앞의 자리(그날 값이 없으면 바로 앞 값). 그만큼 거슬러 올라가지 못하면 -1."""
        target = (dt.date.fromisoformat(self.d[-1]) - dt.timedelta(days=days)).isoformat()
        i = bisect.bisect_right(self.d, target) - 1
        return i if i >= 0 and (dt.date.fromisoformat(target) - dt.date.fromisoformat(self.d[i])).days <= max(10, days // 4) else -1

    def ago(self, days: int) -> float | None:
        i = self._i(days)
        return self.v[i] if i >= 0 else None

    def diff(self, days: int) -> float | None:
        a = self.ago(days)
        return None if a is None else self.now - a

    def pct(self, days: int) -> float | None:
        a = self.ago(days)
        return (self.now / a - 1) * 100 if a else None

    def back(self, days: int, span: int) -> float | None:
        """days 일 앞에서 본 span 일 동안의 변화율(%) — '반년 전에는 1년 새 몇 % 였나'."""
        i, j = self._i(days), self._i(days + span)
        return (self.v[i] / self.v[j] - 1) * 100 if i >= 0 and j >= 0 and self.v[j] else None

    def window(self, years: float) -> list[float]:
        start = (dt.date.fromisoformat(self.d[-1]) - dt.timedelta(days=round(years * 365.25))).isoformat()
        return self.v[bisect.bisect_left(self.d, start):]

    def years(self, most: float = YEARS) -> int:
        """몇 해치를 가지고 있나(최대 most) — '지난 10년 가운데'를 말할 때 쓴다."""
        return min(round((dt.date.fromisoformat(self.d[-1]) - dt.date.fromisoformat(self.d[0])).days / 365.25), round(most))

    def rank(self, years: float = YEARS) -> float:
        """지금 값보다 낮았던 날의 비율(%). 0 이면 가장 낮고 100 이면 가장 높다."""
        w = self.window(years)
        return sum(1 for x in w if x < self.now) / max(len(w) - 1, 1) * 100

    def avg(self, days: int) -> float:
        return statistics.fmean(self.window(days / 365.25) or [self.now])

    def top(self, years: float = YEARS) -> tuple[float, str]:
        k = len(self.v) - len(self.window(years))
        i = max(range(k, len(self.v)), key=lambda j: self.v[j])
        return self.v[i], self.d[i]

    def low(self, years: float = YEARS) -> tuple[float, str]:
        k = len(self.v) - len(self.window(years))
        i = min(range(k, len(self.v)), key=lambda j: self.v[j])
        return self.v[i], self.d[i]

    def months(self, n: int = 36) -> list[tuple[str, float]]:
        """달마다 마지막 값 — 작은 선 그림에 쓴다."""
        by: dict[str, float] = {}
        for d, v in zip(self.d, self.v):
            by[d[:7]] = v
        return list(by.items())[-n:]


def combine(a: S, b: S, fn, name: str = "", unit: str = "", nd: int = 2) -> S:
    """두 줄을 날짜로 맞춰 하나로 — b 는 그날이나 바로 앞 값(주마다·달마다 나오는 것도 맞춰 쓴다)."""
    out = []
    for d, x in zip(a.d, a.v):
        j = bisect.bisect_right(b.d, d) - 1
        if j >= 0:
            y = fn(x, b.v[j])
            if y is not None:
                out.append((d, y))
    return S(out, name or a.name, unit, nd, " · ".join(dict.fromkeys((a.src, b.src))))


def yoy(s: S, name: str, nd: int = 1) -> S:
    """달마다 나오는 지수 → 한 해 전보다 몇 %."""
    by = {d[:7]: v for d, v in zip(s.d, s.v)}
    out = []
    for d, v in zip(s.d, s.v):
        a = by.get(f"{int(d[:4]) - 1}{d[4:7]}")
        if a:
            out.append((d, (v / a - 1) * 100))
    return S(out, name, "%", nd, s.src)


# ── 받기 ─────────────────────────────────────────────────────────────────
def fred(today: dt.date, get=None, budget: float = 60) -> dict[str, S]:
    """FRED 의 표를 CSV 로 — 하나가 막히거나 늦어도 나머지는 쓴다."""
    def http(sid: str) -> str:
        import requests
        r = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": sid, "cosd": f"{today.year - YEARS - 2}-01-01"}, timeout=20)
        r.raise_for_status()
        return r.text
    get, end = get or http, time.time() + budget

    def one(key: str):
        sid, name, unit, nd = FRED[key]
        if time.time() > end:
            return None
        rows = [ln.split(",") for ln in get(sid).strip().splitlines()[1:]]
        return S([(r[0], float(r[1])) for r in rows if len(r) == 2 and r[1] not in (".", "")], name, unit, nd, "미국 연준(FRED)")
    out: dict[str, S] = {}
    with ThreadPoolExecutor(max_workers=3) as ex:
        for key, fut in {k: ex.submit(one, k) for k in FRED}.items():
            try:
                s = fut.result()
                if s:
                    out[key] = s
            except Exception as exc:  # noqa: BLE001 — 한 지표가 없어도 이어 간다
                print(f"  거시 지표 — FRED {key} 를 받지 못했습니다: {type(exc).__name__}", file=sys.stderr)
    return out


ECOS = "https://ecos.bok.or.kr/api"


def ecos(today: dt.date, get=None) -> dict[str, dict[str, Any]]:
    """한국은행 '100대 통계지표'의 최신 값 — {지표 이름: {'v', 'unit', 'at'}}. 데모 키는 한 번에 10개씩이라 열 번쯤 나눠 묻는다."""
    def http(path: str) -> dict:
        import requests
        r = requests.get(f"{ECOS}/{path}", timeout=20)
        r.raise_for_status()
        return r.json()
    get = get or http

    def page(a: int) -> list[dict]:
        return ((get(f"KeyStatisticList/sample/json/kr/{a}/{a + 9}/") or {}).get("KeyStatisticList") or {}).get("row") or []
    out: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        for fut in [ex.submit(page, a) for a in range(1, 111, 10)]:
            try:
                rows = fut.result()
            except Exception as exc:  # noqa: BLE001
                print(f"  거시 지표 — 한국은행 한 쪽을 받지 못했습니다: {type(exc).__name__}", file=sys.stderr)
                continue
            for x in rows:
                try:
                    out[str(x["KEYSTAT_NAME"]).strip()] = {"v": float(str(x["DATA_VALUE"]).replace(",", "")), "unit": str(x.get("UNIT_NAME") or "").strip(), "at": str(x.get("TIME") or x.get("CYCLE") or "")}
                except (KeyError, TypeError, ValueError):
                    continue
    return out


def _months(today: dt.date, years: int = YEARS) -> list[list[str]]:
    """지난 10년의 달(YYYYMM)을 열 개씩 — 데모 키는 한 번에 10행까지만 준다. 맨 뒤 묶음이 이번 달로 끝난다."""
    y, m, out = today.year, today.month, []
    for _ in range(years * 12):
        out.append(f"{y}{m:02d}")
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    out.reverse()
    cut = len(out) % 10
    return ([out[:cut]] if cut else []) + [out[i:i + 10] for i in range(cut, len(out), 10)]


def ecos_months(today: dt.date, cache: dict[str, dict[str, float]], get=None, budget: float = 75) -> dict[str, S]:
    """달마다 값 10년치. cache 에 없는 묶음과 맨 뒤 묶음(고쳐 발표하는 일이 있다)만 묻고, 받은 값은 cache 에 더한다."""
    def http(path: str) -> dict:
        import requests
        r = requests.get(f"{ECOS}/{path}", timeout=20)
        r.raise_for_status()
        return r.json()
    get, end, jobs = get or http, time.time() + budget, []
    chunks = _months(today)
    old = (today - dt.timedelta(days=190)).strftime("%Y%m")
    for key, (stat, item, *_rest) in ECOS_M.items():
        have = cache.setdefault(key, {})
        for ms in chunks:
            if ms is chunks[-1] or any(m not in have and f"x{m}" not in have for m in ms):
                jobs.append((key, ms, f"StatisticSearch/sample/json/kr/1/10/{stat}/M/{ms[0]}/{ms[-1]}/{item}/"))

    def one(job):
        return None if time.time() > end else get(job[2])
    with ThreadPoolExecutor(max_workers=4) as ex:
        for (key, ms, _), fut in zip(jobs, [ex.submit(one, j) for j in jobs]):
            try:
                got = fut.result()
            except Exception as exc:  # noqa: BLE001
                print(f"  거시 지표 — 한국은행 {key} {ms[0]}~ 를 받지 못했습니다: {type(exc).__name__}", file=sys.stderr)
                continue
            if got is None:
                continue
            rows = ((got or {}).get("StatisticSearch") or {}).get("row") or []
            for x in rows:
                try:
                    cache[key][str(x["TIME"])] = float(str(x["DATA_VALUE"]).replace(",", ""))
                except (KeyError, TypeError, ValueError):
                    continue
            for m in ms:
                if m not in cache[key] and m < old:
                    cache[key][f"x{m}"] = 0.0                        # 그때는 없던 통계다 — 다시 묻지 않는다
    out = {}
    for key, (_, _, name, unit, nd) in ECOS_M.items():
        s = S([(f"{m[:4]}-{m[4:]}-28", v) for m, v in cache[key].items() if m.isdigit()], name, unit, nd, "한국은행")
        if len(s.v) >= 14:
            out[key] = s
    return out


def _json(url: str, params: dict | None = None) -> Any:
    import requests
    r = requests.get(url, params=params, timeout=20)
    r.raise_for_status()
    return r.json()


FISCAL = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/"


def treasury(get=_json) -> dict[str, Any]:
    """미국 정부의 살림(재무부 월간 보고서) — 이번 회계연도(10월 시작) 들어 걷은 돈·이자·관세와 1년 전 같은 기간."""
    rows = (get(FISCAL + "mts/mts_table_9", {"sort": "-record_date", "page[size]": "80"}) or {}).get("data") or []
    day = max((str(x.get("record_date")) for x in rows), default="")
    num = lambda x, k: float(x[k]) if str(x.get(k)) not in ("null", "None", "") else 0.0                       # noqa: E731
    now = [x for x in rows if x.get("record_date") == day and x.get("data_type_cd") == "D"]
    take = lambda k: sum(num(x, k) for x in now if x.get("record_type_cd") == "RSG")                          # noqa: E731
    line = lambda name, k: next((num(x, k) for x in now if x.get("classification_desc") == name), 0.0)        # noqa: E731
    a, b = "current_fytd_rcpt_outly_amt", "prior_fytd_rcpt_outly_amt"
    if not day or take(a) < 1e10 or take(b) < 1e10 or not line("Net Interest", a):
        return {}
    return {"at": day, "months": (int(day[5:7]) - 10) % 12 + 1, "take": [take(b), take(a)], "interest": [line("Net Interest", b), line("Net Interest", a)], "duty": [line("Customs Duties", b), line("Customs Duties", a)]}


def liquidity(today: dt.date, get=_json) -> S | None:
    """시중에 실제로 도는 연준 돈 — 연준이 산 채권 − 정부 통장 − 연준에 다시 맡긴 여윳돈(3년, 주마다)."""
    since = (today - dt.timedelta(days=1130)).isoformat()
    soma = [(x["asOfDate"], float(x["total"])) for x in ((get("https://markets.newyorkfed.org/api/soma/summary.json") or {}).get("soma") or {}).get("summary") or [] if str(x.get("asOfDate", "")) >= since and x.get("total")]
    cash = (get(FISCAL + "dts/operating_cash_balance", {"fields": "record_date,open_today_bal", "filter": f"record_date:gte:{since},account_type:eq:Treasury General Account (TGA) Opening Balance", "sort": "record_date", "page[size]": "1000"}) or {}).get("data") or []
    tga = S([(x["record_date"], float(x["open_today_bal"]) * 1e6) for x in cash if str(x.get("open_today_bal")) not in ("null", "None", "")])
    ops = ((get("https://markets.newyorkfed.org/api/rp/reverserepo/propositions/search.json", {"startDate": since, "endDate": today.isoformat()}) or {}).get("repo") or {}).get("operations") or []
    by: dict[str, float] = {}
    for x in ops:
        if x.get("operationDate") and x.get("totalAmtAccepted") is not None:
            by[x["operationDate"]] = by.get(x["operationDate"], 0.0) + float(x["totalAmtAccepted"])
    rrp = S(list(by.items()))
    if len(soma) < 60 or len(tga.v) < 200 or len(rrp.v) < 100:
        return None
    s = combine(combine(S(soma), tga, lambda a, b: a - b), rrp, lambda a, b: a - b, "시중에 도는 연준 돈", "달러", 0)
    s.src = "뉴욕 연은 · 미국 재무부"
    return s


def worth(today: dt.date, get=_json) -> dict[str, list[tuple[str, float]]]:
    """회사들의 몸값 ÷ 나라 경제 규모(%) — 세계은행, 해마다. {'US': [(해, 값) …], 'KR': …}."""
    rows = (get("https://api.worldbank.org/v2/country/USA;KOR/indicator/CM.MKT.LCAP.GD.ZS", {"format": "json", "per_page": "60", "date": f"{today.year - 16}:{today.year}"}) or [None, None])[1] or []
    out: dict[str, list[tuple[str, float]]] = {"US": [], "KR": []}
    for x in rows:
        m = {"USA": "US", "KOR": "KR"}.get(x.get("countryiso3code") or "")
        if m and x.get("value") is not None:
            out[m].append((str(x["date"]), float(x["value"])))
    return {m: sorted(v) for m, v in out.items() if len(v) >= 5}


def yahoo(dl=None) -> dict[str, S]:
    """야후 일봉 10년 → {우리 이름: S, 나라 ETF 기호: S}. 배당까지 넣은 값(지수·금리·환율은 그대로)."""
    if dl is None:
        import yfinance as yf
        dl = lambda ts: yf.download(ts, period="10y", interval="1d", auto_adjust=True, progress=False, threads=True)["Close"]      # noqa: E731
    want = {sym: (key, name, unit, nd) for key, (sym, name, unit, nd) in YAHOO.items()}
    df = dl(sorted(set(want) | set(COUNTRIES)))
    days = [str(d)[:10] for d in df.index]
    out: dict[str, S] = {}
    for sym in df.columns:
        pairs = [(d, float(v)) for d, v in zip(days, df[sym]) if v == v and v is not None]
        for key, name, unit, nd in ([want[sym]] if sym in want else []) + ([(sym, COUNTRIES[sym], "", 0)] if sym in COUNTRIES else []):
            s = S(pairs, name, unit, nd, "야후 파이낸스")
            if len(s.v) > 250:
                out[key] = s
    return out


def load_cache() -> dict[str, dict[str, float]]:
    try:
        d = json.loads(CACHE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_cache(cache: dict[str, dict[str, float]]) -> None:
    """한 지표에 한 줄."""
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text("{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(dict(sorted(v.items())), separators=(',', ':'))}" for k, v in sorted(cache.items())) + "\n}\n", encoding="utf-8")


def collect(today: dt.date) -> dict[str, Any]:
    """{'g': {이름: S}, 'kr': {한국은행 100대 지표}, 'us': 미국 정부 살림, 'worth': 몸값 ÷ 경제, 'stat': {...}} — 받지 못한 것은 비어 있다."""
    t0, cache = time.time(), load_cache()
    got: dict[str, Any] = {"g": {}, "kr": {}, "us": {}, "worth": {}}

    def put(name: str, v: Any) -> None:
        if name == "g":
            got["g"].update(v)
        elif name == "liquid":
            if v:
                got["g"]["liquid"] = v
        else:
            got[name] = v
    for label, name, fn in (("야후", "g", yahoo), ("FRED", "g", lambda: fred(today)), ("한국은행 100대 지표", "kr", lambda: ecos(today)), ("한국은행 달마다", "g", lambda: ecos_months(today, cache)),
                            ("미국 재무부", "us", treasury), ("뉴욕 연은", "liquid", lambda: liquidity(today)), ("세계은행", "worth", lambda: worth(today))):
        try:
            put(name, fn())
        except Exception as exc:  # noqa: BLE001
            print(f"  거시 지표 — {label} 실패: {type(exc).__name__}: {str(exc)[:80]}", file=sys.stderr)
    if any(cache.values()):
        save_cache(cache)
    got["stat"] = {"지표": len(got["g"]), "한국은행": len(got["kr"]), "재무부": bool(got["us"]), "세계은행": len(got["worth"]), "초": round(time.time() - t0)}
    return got
