"""통상현황 주간 점검 — 새 소식을 모아 GitHub 이슈 한 건으로 알린다(페이지는 고치지 않는다).

왜 이렇게 하나 (2026-12-07 검토)
  예전 주간 갱신은 Claude 예약 작업이 웹 검색으로 1차 출처를 확인하고 페이지를 직접 고쳤다.
  사용량 크레딧이 없으면 서지 못해 멈췄고, NVIDIA 무료 모델은 검색을 못 하며 16만 자 페이지를
  다룰 수 없다. 그래서 '찾아서 알려 주는 것'까지만 자동으로 하고, 반영은 사람이 확인한 뒤에 한다.

하는 일
  1. 최근 N일 새 소식 수집 — 미국 연방관보 API(USTR·ITA·BIS 공고, 곧 실릴 것 포함), USTR 보도자료 RSS,
     구글 뉴스 RSS(한국어·영어·중국어 검색어). 키가 필요 없다.
     (정책브리핑 RSS 는 Actions(해외)에서 접속 시간 초과라 뺐다 — 2026-12-07 출처 점검.
      한국 쪽 소식은 한국어 뉴스 검색어가 대신 받는다.)
  2. 페이지의 어느 칸과 관련되는지 규칙으로 분류한다(모델 없이).
  3. NVIDIA 로 항목마다 한 줄 한국어 요약을 붙인다. 원문에 없는 숫자가 들어간 요약은 버린다.
     NVIDIA 가 안 되면 제목·링크만 낸다 — 알림 자체는 멈추지 않는다.
  4. 날짜 점검 — 페이지 기준일 경과, '다음 고비' 날짜, 리포트 제도 메모(policy_facts)의
     기준일 만료(45일)와 항목별 유효기한.
  5. 이슈 한 건(제목 '[통상 점검] …')을 만든다. GITHUB_TOKEN 이 없으면 본문만 출력한다.

실행: PYTHONPATH=scripts python scripts/trade_watch.py [--dry-run]
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRADE_PAGE = ROOT / "site/trade/index.html"
DAYS = int(os.getenv("TRADE_WATCH_DAYS", "7"))
WEEKLY_MAX = 8              # 매주 수요일에 최신화한다(2026-12-31 사용자 요청). 월요일 점검 때 기준일이 이보다 오래됐으면 한 주를 거른 것이다
MAX_ITEMS = int(os.getenv("TRADE_WATCH_MAX_ITEMS", "30"))
UA = {"User-Agent": "Mozilla/5.0 (compatible; rss-reader/1.0)"}

# 페이지 칸 — 제목에서 <가장 먼저> 나온 낱말의 칸으로 분류한다(같은 자리면 위에 적힌 칸).
#   "유럽, '중국산' 규제…"는 유럽, "'한국판 IRA' 국내생산세액공제"는 한국 — 정책을 내는 쪽이 보통 먼저 나온다.
SECTIONS: list[tuple[str, str]] = [
    ("중국", r"중국|China|Chinese|MOFCOM|상무부|희토류|rare earth|흑연|graphite|갈륨|게르마늄|안티몬|商务部|出口管制"),
    ("유럽", r"\bEU\b|유럽|European|Europe|배터리 ?규정|Battery Regulation|배터리 ?여권|passport|탄소발자국"
             r"|carbon footprint|CBAM|CRMA|NZIA|Industrial Accelerator|산업가속화"),
    ("일본", r"일본|Japan|Japanese"),
    ("미국 보조금·세제", r"45X|30D|FEOC|foreign entity|금지 외국|\bIRA\b|Inflation Reduction"
                      r"|OBBBA|One Big Beautiful|IRS|Treasury|AMPC|advanced manufacturing"),
    # '美, 수입배터리 국가안보 조사…對중국 추가관세'처럼 미국이 주어인데 '중국'이 '관세'보다 먼저 나오는
    #   제목이 중국 칸으로 갔다(2026-12-14 점검: 중국 칸 11건 중 7건이 미국 관세 기사).
    #   미국을 가리키는 말(美·미국·트럼프 행정부·US·U.S.)은 뒤에 관세·안보 조사 낱말이 있을 때만 잡는다
    #   — '미국 IRA 세액공제'는 그대로 보조금 칸으로 간다. 'US'는 대문자일 때만(영어 'us' 오인 방지).
    ("미국 관세·통제", r"(?:美|미국|트럼프 행정부|(?-i:\bUS\b)|U\.S\.)(?=.*(?:관세|안보 ?조사|232|301|쿼터|통제|규제|tariff))"
                     r"|301|232|관세|tariff|USTR|무역대표|Trade Representative|CBP|customs|무역법|IEEPA|reciprocal"
                     r"|bulk-power|전력망 장비|Entity List|Export Administration|국방수권법|NDAA|Defense Federal Acquisition|Adjusting Imports"),
    ("한국", r"한국판 IRA|국내생산세액공제|산업통상|산업부|재정경제부|재경부|기획재정부|기재부|특별법|국회|K-배터리"
             r"|이차전지 지원"),
]
SECTION_ORDER = [s for s, _ in SECTIONS] + ["기타"]
_SEC_RE = [(name, re.compile(rx, re.I)) for name, rx in SECTIONS]

FEDREG_AGENCIES = ["trade-representative-office-of-united-states", "international-trade-administration",
                   "industry-and-security-bureau",
                   # 2026-12-28: 관세를 매기는 곳만 보다가 놓친 것들이 있는 곳 — 전력망 장비 규정안(에너지부), 음극재 반덤핑 부결
                   #   (국제무역위원회), 세액공제 규칙(국세청), 국방부 배터리 조달 제한(국방조달), 행정명령·포고문(대통령실)
                   "energy-department", "international-trade-commission", "internal-revenue-service",
                   "defense-acquisition-regulations-system", "executive-office-of-the-president"]
# 연방에너지규제위원회는 에너지부 밑이라 함께 오는데, 발전소 하나하나의 신고('○○ Battery Storage, LLC')가 하루 수십 건이다
FEDREG_SKIP = "federal-energy-regulatory-commission"
# 연방관보는 기관 공고가 많다(반덤핑 개별 건 등). 배터리·한국·핵심 조항이 걸린 것만 남긴다.
FEDREG_KEEP = re.compile(r"Korea|battery|batteries|lithium|graphite|critical mineral|section 301|section 232"
                         r"|foreign entity|rare earth|electric vehicle|cobalt|nickel|semiconductor"
                         r"|anode|cathode|energy storage|bulk-power|adjusting imports", re.I)
# 철강 반덤핑 연례 재심 같은 정례 공고는 '한국'이 들어 있어도 배터리와 무관하면 뺀다
FEDREG_ROUTINE = re.compile(r"Antidumping|Countervailing|Sunset Review|Scope Ruling", re.I)
FEDREG_BATTERY = re.compile(r"battery|batteries|lithium|graphite|critical mineral|cobalt|nickel|rare earth|anode|cathode", re.I)
# 뉴스 검색어에 걸려도 정책·통상 낱말이 하나도 없으면(시황·기술 기사) 뺀다
GNEWS_KEEP = re.compile(r"관세|규정|규제|수출통제|수출 통제|세액공제|보조금|301|232|공급망|광물|희토류|흑연|여권|탄소"
                        r"|tariff|regulation|export control|FEOC|45X|IRA|passport|CBAM|supply chain|critical mineral"
                        r"|rare earth|graphite|local[- ]content|Made in Europe|Accelerator|bulk-power|grid equipment|出口管制|稀土|石墨", re.I)
GNEWS_QUERIES = [
    ("배터리 관세", "ko"), ("301조 한국 관세", "ko"), ("중국 수출통제 배터리", "ko"),
    ("흑연 수출통제", "ko"), ("EU 배터리 규정", "ko"), ("국내생산세액공제", "ko"), ("45X 세액공제 FEOC", "ko"),
    ("배터리 232조", "ko"), ("미국 전력망 장비 규제 ESS", "ko"), ("USTR Section 301 Korea", "en"), ("Section 232 batteries investigation", "en"),
    ("EU Battery Regulation passport", "en"),
    ("China export controls battery graphite", "en"), ("Industrial Accelerator Act batteries", "en"),
    ("商务部 公告 出口管制 暂停实施 锂电池", "zh"),      # 유예를 늘리는 공고는 중국어로 먼저 나온다
]
GNEWS_LANG = {"ko": "hl=ko&gl=KR&ceid=KR:ko", "en": "hl=en-US&gl=US&ceid=US:en", "zh": "hl=zh-CN&gl=CN&ceid=CN:zh-Hans"}
USTR_RSS = "https://ustr.gov/rss.xml"
USTR_KEEP = re.compile(r"Korea|battery|batteries|critical mineral|section 301|section 232|tariff|China"
                       r"|overcapacity|export control|supply chain", re.I)


def classify(text: str) -> str:
    best = None
    for order, (name, rx) in enumerate(_SEC_RE):
        m = rx.search(text)
        if m and (best is None or (m.start(), order) < best[0]):
            best = ((m.start(), order), name)
    return best[1] if best else "기타"


def _norm_title(t: str) -> str:
    t = re.sub(r"\s+-\s+[^-]{1,30}$", "", t or "")      # 구글 뉴스 ' - 언론사' 꼬리
    return re.sub(r"[\W_]+", "", t).lower()[:60]


# ── 수집 ────────────────────────────────────────────────────────────────
def fetch_fedreg(since: dt.date) -> list[dict]:
    import requests
    params = {"per_page": 1000, "order": "newest",      # 기관이 늘어 한 주에 수백 건이다 — 앞에서 자르면 뒤엣것을 통째로 놓친다
              "conditions[publication_date][gte]": since.isoformat(),
              "conditions[agencies][]": FEDREG_AGENCIES,
              "fields[]": ["title", "abstract", "publication_date", "html_url", "type", "document_number", "agencies"]}
    r = requests.get("https://www.federalregister.gov/api/v1/documents.json", params=params,
                     headers=UA, timeout=30)
    r.raise_for_status()
    out = []
    for d in r.json().get("results", []):
        text = f"{d.get('title', '')} {d.get('abstract') or ''}"
        if FEDREG_SKIP in {a.get("slug") for a in d.get("agencies") or []} or not FEDREG_KEEP.search(text):
            continue
        if FEDREG_ROUTINE.search(d.get("title", "")) and not FEDREG_BATTERY.search(text):
            continue
        out.append({"title": d.get("title", ""), "desc": (d.get("abstract") or "")[:600],
                    "url": d.get("html_url", ""), "date": d.get("publication_date", ""),
                    "source": "미국 연방관보", "kind": d.get("type", "")})
    return out


def fetch_inspection() -> list[dict]:
    """곧 실릴 관보(공람 중인 문서). 실린 것만 보면 며칠 늦는다 — 배터리 232조 의견 마감이 1월 6일에서 15일로 바뀐
    공고는 2026-12-23 에 공람됐는데, 28일 점검 이슈에는 없었다(실리는 날은 29일, 국내 기사도 없었다)."""
    import requests
    r = requests.get("https://www.federalregister.gov/api/v1/public-inspection-documents/current.json",
                     headers=UA, timeout=30)
    r.raise_for_status()
    out = []
    for d in r.json().get("results", []):
        title, day = d.get("title") or "", d.get("publication_date") or ""
        who = {a.get("slug") for a in d.get("agencies") or []}
        if not who & set(FEDREG_AGENCIES) or FEDREG_SKIP in who or not FEDREG_KEEP.search(title):
            continue
        if FEDREG_ROUTINE.search(title) and not FEDREG_BATTERY.search(title):
            continue
        out.append({"title": title, "desc": f"{day} 게재 예정", "url": d.get("html_url") or "",
                    "date": (d.get("filed_at") or day)[:10], "source": f"미국 연방관보({day} 게재 예정)", "kind": d.get("type") or "notice"})
    return out


def fetch_gnews(query: str, lang: str) -> list[dict]:
    import time
    import feedparser
    import requests
    q = urllib.parse.quote(f"{query} when:{DAYS}d")
    for wait in (3, 0):                                 # 검색어 열몇 개를 잇달아 물으면 한둘은 거절된다 — 한 번만 더 묻는다
        r = requests.get(f"https://news.google.com/rss/search?q={q}&{GNEWS_LANG[lang]}", headers=UA, timeout=30)
        if r.ok or not wait:
            break
        time.sleep(wait)
    r.raise_for_status()
    out = []
    for e in feedparser.parse(r.content).entries[:8]:
        if not GNEWS_KEEP.search(e.get("title", "")):
            continue
        pub = e.get("published_parsed")
        src = (e.get("source") or {}).get("title", "") if isinstance(e.get("source"), dict) else ""
        out.append({"title": e.get("title", ""), "desc": re.sub(r"<[^>]+>", " ", e.get("summary", ""))[:300],
                    "url": e.get("link", ""), "date": dt.date(*pub[:3]).isoformat() if pub else "",
                    "source": src or "뉴스", "kind": "news"})
    return out


def fetch_ustr(since: dt.date) -> list[dict]:
    import feedparser
    import requests
    r = requests.get(USTR_RSS, headers=UA, timeout=20)
    r.raise_for_status()
    out = []
    for e in feedparser.parse(r.content).entries:
        pub = e.get("published_parsed") or e.get("updated_parsed")
        day = dt.date(*pub[:3]) if pub else None
        title = e.get("title", "")
        desc = re.sub(r"<[^>]+>", " ", e.get("summary", ""))[:400]
        if (day and day < since) or not USTR_KEEP.search(f"{title} {desc}"):
            continue
        out.append({"title": title, "desc": desc, "url": e.get("link", ""),
                    "date": day.isoformat() if day else "", "source": "USTR 보도자료", "kind": "press"})
    return out


def collect(today: dt.date) -> tuple[list[dict], list[str]]:
    since = today - dt.timedelta(days=DAYS)
    items: list[dict] = []
    errors: list[str] = []
    jobs = [("연방관보", lambda: fetch_fedreg(since)), ("연방관보 게재 예정", fetch_inspection),
            ("USTR", lambda: fetch_ustr(since))]
    jobs += [(f"뉴스 '{q}'", (lambda q=q, lang=lang: fetch_gnews(q, lang))) for q, lang in GNEWS_QUERIES]
    for name, fn in jobs:
        try:
            items += fn()
        except Exception as exc:  # noqa: BLE001 — 출처 하나가 막혀도 나머지는 낸다
            errors.append(f"{name}: {type(exc).__name__}")
    return dedupe(items), errors


def dedupe(items: list[dict]) -> list[dict]:
    seen, out = set(), []
    for it in sorted(items, key=lambda x: x.get("date", ""), reverse=True):
        key = _norm_title(it["title"])
        if not key or key in seen:
            continue
        seen.add(key)
        it["section"] = classify(f"{it['title']} {it.get('desc', '')}")
        out.append(it)
    out.sort(key=lambda x: x.get("kind") == "news")     # 정부 문서를 먼저 채운다 — 기사가 많은 주에도 밀려나지 않게
    return out[:MAX_ITEMS]


# ── 요약(NVIDIA, 선택) ───────────────────────────────────────────────────
_NUM = re.compile(r"\d[\d,.]*")


_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug",
                                       "sep", "oct", "nov", "dec"), start=1)}


def _nums(s: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in _NUM.findall(s or "")}


def _source_nums(s: str) -> set[str]:
    """원문 숫자 + 영어 달 이름의 숫자('January 5' 를 '1월 5일'로 옮겨도 지어낸 것이 아니다)."""
    got = _nums(s)
    for word in re.findall(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?", s or "", re.I):
        got.add(str(_MONTHS[word[:3].lower()]))
    return got


def safe_summary(summary: str, item: dict) -> str:
    """원문(제목·설명)에 없는 숫자가 들어간 요약은 버린다 — 관세율·날짜를 지어내면 안 된다."""
    s = (summary or "").strip().strip('"').strip()
    if not s or len(s) > 140:
        return ""
    if _nums(s) - _source_nums(f"{item['title']} {item.get('desc', '')}"):
        return ""
    return s


def summary_prompt(items: list[dict]) -> str:
    lines = "\n".join(f"{i + 1}. {it['title']} :: {it.get('desc', '')[:200]}" for i, it in enumerate(items))
    return ("아래는 배터리·통상 관련 새 소식 목록이다. 항목마다 한국어 한 문장(60자 안팎)으로 "
            "'무엇이 바뀌었거나 제안됐는지'만 요약하라. 원문에 없는 숫자·날짜·국가는 쓰지 마라. "
            f'반드시 항목 번호를 열쇠로 하는 JSON 하나만 출력하라(1~{len(items)}): {{"1": "요약", "2": "요약"}}\n\n{lines}')


def take_summaries(items: list[dict], raw: str) -> int:
    """받은 글에서 번호별 요약을 꺼내 항목에 붙이고, 붙은 개수를 돌려준다.
    차례가 아니라 번호로 맞춘다 — 하나를 빠뜨려도 나머지가 한 칸씩 밀려 엉뚱한 소식에 붙지 않는다."""
    m = re.search(r"\{.*\}", raw, re.S)
    got = json.loads(m.group(0)) if m else None
    if not isinstance(got, dict):
        raise ValueError(f"번호가 달린 요약이 아닙니다({len(raw)}자)")
    for i, it in enumerate(items, start=1):
        s = got.get(str(i))
        it["summary"] = safe_summary(s if isinstance(s, str) else "", it)
    return sum(bool(it["summary"]) for it in items)


def summarize(items: list[dict]) -> tuple[int, str]:
    """(요약이 붙은 개수, 못 했으면 그 까닭). 요약이 없어도 알림은 나간다."""
    try:
        import nvidia_models
        if not items or not nvidia_models.available():
            return 0, "" if not items else "키 없음"
        return take_summaries(items, nvidia_models.generate(summary_prompt(items))), ""
    except Exception as exc:  # noqa: BLE001
        # 까닭까지 남긴다 — 이름만 찍었더니 12/21 부터 모델이 답하지 않는 것을 일주일 동안 몰랐다
        why = " ".join(f"{type(exc).__name__}: {exc}".split())[:120]
        print(f"  요약 건너뜀 — {why}", file=sys.stderr)
        return 0, why


# ── 날짜 점검(모델 없이) ─────────────────────────────────────────────────
def _kdate(y: str, m: str, d: str) -> dt.date:
    return dt.date(int(y), int(m), int(d))


def page_dates(html: str) -> tuple[dt.date | None, list[dt.date]]:
    """통상 페이지의 기준일과 '다음 고비' 날짜들(빠른 날부터, 중복 없이).

    두 형식을 다 읽는다.
      · 제목형 — '다음 고비 — 2027년 1월 5일·10일·25일·27일'
      · 표형  — '다음 고비' 상자 안 표의 <time datetime="2027-01-05">
        (2026-12-14: 고비가 열 개를 넘어 제목에 다 넣을 수 없게 되자 상자를 날짜 표로 바꿨다.
         제목은 사람이 읽기 좋게 두고, 날짜는 기계가 읽는 칸에서 가져온다.
         상자 범위는 다음 상자 제목(callout-title) 전까지 — 본문 다른 표의 날짜를 섞지 않는다.)"""
    base = None
    m = re.search(r"기준일 — (\d{4})년 (\d{1,2})월 (\d{1,2})일", html)
    if m:
        base = _kdate(*m.groups())
    nexts: list[dt.date] = []
    m = re.search(r"다음 고비 — ([^<]+)<", html)
    if m:
        for y, mo, days in re.findall(r"(\d{4})년 (\d{1,2})월 ((?:\d{1,2}일·?)+)", m.group(1)):
            nexts += [_kdate(y, mo, d) for d in re.findall(r"(\d{1,2})일", days)]
        end = html.find('class="callout-title"', m.end())
        box = html[m.end(): end if end > 0 else len(html)]
        for iso in re.findall(r'<time datetime="(\d{4}-\d{2}-\d{2})"', box):
            try:
                nexts.append(dt.date.fromisoformat(iso))
            except ValueError:
                continue
    return base, sorted(set(nexts))


def date_checks(today: dt.date, html: str) -> list[str]:
    import policy_facts as pf
    out = []
    base, nexts = page_dates(html)
    if base:
        age = (today - base).days
        out.append(f"페이지 기준일 {base} — {age}일 지났습니다" + (" (수요일 최신화가 빠졌습니다 · Claude 에서 \"통상현황 갱신해줘\"라고 해 주세요)" if age > WEEKLY_MAX else ""))
    else:
        out.append("페이지 기준일을 찾지 못했습니다 — 상단 '⚠ 기준일 —' 문구가 바뀌었는지 확인하세요")
    for d in nexts:
        gap = (d - today).days
        if gap < 0:
            out.append(f"'다음 고비' {d} 가 {-gap}일 지났습니다 — 결과를 반영하고 문구를 바꿔야 합니다")
        elif gap <= 30:
            out.append(f"'다음 고비' {d} (D-{gap})")
    as_of = dt.date.fromisoformat(pf.AS_OF)
    drop = as_of + dt.timedelta(days=pf.MAX_AGE_DAYS)
    left = (drop - today).days
    if left < 0:
        out.append(f"리포트 제도 메모(policy_facts) 기준일 {as_of} 이 {pf.MAX_AGE_DAYS}일을 넘어 "
                   "지금 리포트에 들어가지 않습니다 — 갱신하고 AS_OF 를 올려 주세요")
    elif left <= 21:
        out.append(f"리포트 제도 메모 기준일 {as_of} — {drop} 이 지나면 리포트에서 빠집니다 (D-{left})")
    for fact, until, _ in pf.FACTS:
        if not until:
            continue
        gap = (dt.date.fromisoformat(until) - today).days
        if gap < 0:
            out.append(f"제도 메모 항목 유효기한 지남({until}): {fact[:40]}…")
        elif gap <= 21:
            out.append(f"제도 메모 항목 유효기한 임박({until}, D-{gap}): {fact[:40]}…")
    return out


# ── 이슈 본문·게시 ───────────────────────────────────────────────────────
def build_body(today: dt.date, items: list[dict], checks: list[str], errors: list[str],
               summarized: int, why: str = "") -> str:
    lines = [f"통상현황 주간 점검 — {today} 기준 최근 {DAYS}일", "",
             "> 자동 수집 결과입니다. **페이지는 자동으로 고치지 않습니다.** 반영할 것을 고른 뒤 "
             "세션에서 \"통상현황 갱신해줘\"라고 하시면 1차 출처를 확인해 고칩니다.", ""]
    lines += ["### ⏰ 날짜 점검"] + [f"- [ ] {c}" for c in checks] + [""]
    if not items:
        lines += ["### 새 소식", "이번 주에 걸린 항목이 없습니다.", ""]
    for sec in SECTION_ORDER:
        rows = [it for it in items if it.get("section") == sec]
        if not rows:
            continue
        lines.append(f"### {sec} ({len(rows)})")
        for it in rows:
            title = it["title"].replace("[", "(").replace("]", ")")
            extra = f" — {it['summary']}" if it.get("summary") else ""
            lines.append(f"- [ ] [{title}]({it['url']}){extra} · {it['source']} · {it.get('date', '')}")
        lines.append("")
    note = f"요약: NVIDIA {summarized}/{len(items)}건{f' (못 한 까닭 — {why})' if why else ''}" if items else "요약 없음"
    if errors:
        note += f" · 열지 못한 출처: {', '.join(errors)}"
    lines += ["---", f"<sub>{note} · 원문에 없는 숫자가 들어간 요약은 버렸습니다 · scripts/trade_watch.py</sub>"]
    return "\n".join(lines)


def post_issue(title: str, body: str) -> str:
    import requests
    repo, token = os.getenv("GITHUB_REPOSITORY", ""), os.getenv("GITHUB_TOKEN", "")
    if not (repo and token):
        return ""
    r = requests.post(f"https://api.github.com/repos/{repo}/issues",
                      headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
                      json={"title": title, "body": body}, timeout=30)
    r.raise_for_status()
    return r.json().get("html_url", "")


def already_posted(today: dt.date, titles: list[str]) -> bool:
    """같은 날 점검 이슈가 이미 있으면 True — 예비 예약 실행이 이슈를 두 번 만들지 않게."""
    return any(t.startswith(f"[통상 점검] {today} ") for t in titles)


def recent_issue_titles(since: dt.date) -> list[str]:
    """since 이후 갱신된 이슈 제목들(닫힌 것 포함). 토큰이 없으면 빈 목록."""
    import requests
    repo, token = os.getenv("GITHUB_REPOSITORY", ""), os.getenv("GITHUB_TOKEN", "")
    if not (repo and token):
        return []
    r = requests.get(f"https://api.github.com/repos/{repo}/issues",
                     params={"state": "all", "since": f"{since}T00:00:00Z", "per_page": 50},
                     headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
                     timeout=30)
    r.raise_for_status()
    return [i.get("title", "") for i in r.json()]


def main() -> int:
    today = dt.date.fromisoformat(os.getenv("TRADE_WATCH_TODAY", "") or dt.date.today().isoformat())
    # 예약 실행이 통째로 빠지는 날이 있다(2026-12-14 월요일 09:13 예약이 아예 돌지 않았다).
    #   그래서 같은 날 예비 시각에 한 번 더 예약해 두고, 이미 이슈가 있으면 예비 실행은 건너뛴다.
    #   손으로 돌린 실행(workflow_dispatch)과 --dry-run 은 막지 않는다.
    if os.getenv("GITHUB_EVENT_NAME") == "schedule" and "--dry-run" not in sys.argv:
        try:
            if already_posted(today, recent_issue_titles(today)):
                print(f"[통상 점검] {today} 이슈가 이미 있습니다 — 예비 실행을 건너뜁니다")
                return 0
        except Exception as exc:
            print(f"  (이슈 목록 확인 실패 — {exc.__class__.__name__}; 그대로 진행)")
    items, errors = collect(today)
    summarized, why = summarize(items)
    checks = date_checks(today, TRADE_PAGE.read_text(encoding="utf-8"))
    body = build_body(today, items, checks, errors, summarized, why)
    urgent = sum(1 for c in checks if "지났" in c or "D-" in c)
    title = f"[통상 점검] {today} — 새 소식 {len(items)}건 · 날짜 확인 {urgent}건"
    print(title)
    print(body)
    summary_path = os.getenv("GITHUB_STEP_SUMMARY")
    if summary_path:
        Path(summary_path).write_text(f"## {title}\n\n{body}\n", encoding="utf-8")
    if "--dry-run" in sys.argv:
        return 0
    url = post_issue(title, body)
    print(f"이슈: {url or '만들지 않음(토큰 없음)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
