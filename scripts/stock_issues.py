"""종목별 사회적 이슈 점검 — 투자 거장 탭이 숫자만 보고 고르지 않게 한다(2026-12-08 사용자 요청:
'엔비디아는 지금 이슈가 있는데 추천한다 — 거장들의 의견에 사회적 이슈도 고려하게').

흐름
  1. 후보 종목마다 최근 30일 뉴스 제목을 받는다 — 구글 뉴스 RSS(한국 종목은 한국어, 미국 종목은 영어,
     한국어 이름을 아는 미국 종목은 한국어도). 이 사이트 리포트(reports.json)에서 회사 이름이 나온 것도 더한다.
  2. 위험 낱말(소송·수사·경영진·회계·수출통제·사고·리콜 …)이 든 제목만 남긴다. 주가 등락·실적 기사는 이슈가 아니다.
  3. Gemini(한도 소진 시 NVIDIA)가 한 번에 판정한다 — 그 회사 자체의 일인지, 분야, 심각도, 한 줄 요약.
     요약에 제목에 없는 숫자가 들어가거나 근거 번호가 틀리면 버린다. 모델을 못 쓰면 낱말 규칙으로 판정한다.
  4. 결과 {티커: [이슈]} — 이슈 = {cat, sev(high|mid|low), text, title, url, source, date, kind(news|report)}.
     거장별로 이 이슈를 어떻게 다룰지(보류·주의·참고)는 investor_rules.issue_view 가 정한다.

뉴스 제목만 보는 점검이라 사실관계는 원문에서 확인해야 한다 — 페이지에 그렇게 적는다.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "site/data/reports.json"
DAYS = 14                # 최신 이슈만(2026-12-08 사용자 요청 — '최신 기사로만, 해결된 건 없애고'). 전에는 30일
PER_TICKER = 8           # 종목당 판정에 넘기는 제목 수
FOLLOW_UPS = 4           # 종목당 함께 넘기는 '후속·해소' 제목 수 — 이미 풀린 이슈를 모델이 빼게
MAX_ISSUES = 3           # 종목당 남기는 이슈 수
UA = {"User-Agent": "Mozilla/5.0 (compatible; rss-reader/1.0)"}

CATS = ("법률·규제", "지배구조", "회계", "지정학", "안전·환경·노동", "제품·소비자")
SEVS = ("high", "mid", "low")

# 이 사이트 리포트·한국어 뉴스에서 미국 종목을 찾을 때 쓰는 한국어 이름(자주 나오는 회사만)
KO_ALIAS = {
    "NVDA": "엔비디아", "MU": "마이크론", "AAPL": "애플", "MSFT": "마이크로소프트", "GOOGL": "알파벳",
    "GOOG": "알파벳", "AMZN": "아마존", "META": "메타", "TSLA": "테슬라", "AVGO": "브로드컴", "AMD": "AMD",
    "INTC": "인텔", "SNDK": "샌디스크", "WDC": "웨스턴디지털", "AMAT": "어플라이드머티어리얼즈",
    "QCOM": "퀄컴", "ORCL": "오라클", "NFLX": "넷플릭스", "PLTR": "팔란티어", "LLY": "일라이릴리",
    "JPM": "JP모건", "BRK-B": "버크셔", "XOM": "엑슨모빌", "PANW": "팔로알토", "MRNA": "모더나",
}

# 분야 — 위에서부터 먼저 맞는 것(예: '사임설'은 지배구조, '소환장'은 법률·규제)
_CAT_RULES: list[tuple[str, re.Pattern]] = [
    ("회계", re.compile(r"분식|회계\s?부정|회계\s?위반|감사\s?의견|정정\s?공시|불성실\s?공시|상장\s?폐지|거래\s?정지"
                       r"|분기\s?보고서|사업\s?보고서|10-Q|10-K"
                       r"|restat|accounting (?:irregular|fraud|probe|scandal)|auditor|delist|short[- ]seller"
                       r"|late filing (?:of|notice|notif)|\bNT 10-[QK]|delay(?:s|ed|ing)? (?:its )?(?:annual|quarterly) report", re.I)),
    ("지정학", re.compile(r"수출\s?통제|우회\s?수출|밀수|밀반입|엔티티\s?리스트|제재\s?대상|블랙리스트"
                         r"|export control|export curbs?|smuggl|divert|entity list|sanction|blacklist", re.I)),
    ("지배구조", re.compile(r"감독\s?체계|내부\s?통제|횡령|배임|사임|사퇴|해임|퇴진|교체설|경영권\s?분쟁|오너\s?리스크|스캔들|갑질|내부자\s?거래"
                           r"|불공정\s?거래|resign|steps? down|stepped down|ousted?|\bfired\b|scandal|misconduct"
                           r"|whistleblow|insider trading", re.I)),
    ("법률·규제", re.compile(r"소송|피소|기소|고소|고발|수사|압수수색|검찰|공정위|과징금|벌금|소환|청문회|특검|영장|구속"
                            r"|재판|유죄|반독점|담합|조사\s?착수|세무\s?조사|lawsuit|\bsued\b|\bsues\b|indict"
                            r"|charged (?:with|over|in)|subpoena|\bDOJ\b|Justice Department|(?-i:\bSEC\b)(?!\s+filings?)|\bFTC\b"
                            r"|antitrust|\bfined\b|\bfines\b|penalt|hearing(?! aid)|senators?\b|probe(?! card)"
                            r"|investigat|class action|\bcourt\b|settle", re.I)),
    ("안전·환경·노동", re.compile(r"사망|중대재해|폭발|화재|누출|파업|노조|산재|환경\s?오염|\bfatal|\bon strike\b"
                                r"|workers? strike|walkout|explosion|\bblaze\b|chemical spill|oil spill|layoffs?", re.I)),
    ("제품·소비자", re.compile(r"리콜|결함|개인정보|정보\s?유출|해킹|먹통|\brecall|defect|data breach|\bhack|outage"
                              r"|cyberattack|data leak", re.I)),
]
_HIGH = re.compile(r"기소|구속|압수수색|횡령|배임|분식|회계\s?부정|상장\s?폐지|거래\s?정지|밀수|밀반입|우회\s?수출|소환장"
                   r"|영장|특검|중대재해|사망|indict|charged with|fraud|subpoena|smuggl|divert|restat|delist"
                   r"|criminal|\braid|arrest|\bfatal", re.I)
# 노조 소식·감원·서비스 장애는 낮게 — 다만 파업까지 갔으면 중간
_LOW = re.compile(r"^(?!.*(?:파업|strike|walkout)).*(?:노조|layoffs?|outage|먹통)", re.I | re.S)
# 이미 해소된 일 — 이슈로 세지 않는다
_RESOLVED = re.compile(r"청문회\s?통과|우려\s?(?:완화|해소|진정)|안도\s?랠리|승소|무혐의|무죄|불기소|기각|해소|철회|종결|일단락|acquit|cleared|dismiss|drops? (?:probe|case|charges)"
                       r"|ends? (?:probe|investigation)|\b(?:wins?|won)\b[^.]{0,30}?\b(?:case|lawsuit|suit|appeal|ruling)"
                       r"|resolved", re.I)


# 미국 로펌의 '주주 소송 참여 모집' 보도자료 — 종목마다 늘 깔려 있는 광고라 이슈로 세지 않는다
# (2026-12-08 첫 실행: 'Robbins LLP Urges LEN Shareholders Who Lost Money …' 이 소송 이슈로 잡혔다)
_NOISE = re.compile(r"shareholders? (?:who|alert)|investors? (?:who (?:lost|purchased|bought)|alert)|urges? .{0,60}"
                    r"(?:shareholders|investors)|lead plaintiff deadline|class action (?:lawsuit )?(?:filed )?"
                    r"(?:reminder|deadline)|Rosen Law|Pomerantz|Robbins LLP|Levi & Korsinsky|Bragar Eagel|Glancy"
                    r"|Bronstein,? Gewirtz|Faruqi|Kessler Topaz|Schall Law|Gross Law|Portnoy Law|Holzer & Holzer"
                    r"|Kirby McInerney|Johnson Fistel|Block & Leviton|Khang & Khang|Howard G\. Smith|Frank R\. Cruz"
                    r"|DJS Law|Halper Sadeh|Ademi|Bernstein Liebhard|Levi and Korsinsky|\blaw firm\b|secure counsel"
                    r"|on behalf of (?:investors|shareholders)", re.I)


# 직원·임원 한 사람이 낸 해고·보복 소송 — 주장일 뿐이라 '높음'까지는 올리지 않는다(2026-12-08: PANW)
_PERSONAL_SUIT = re.compile(r"(?:sued|accused) by (?:a |an |its |the )?(?:former |ex-|an? ex-)?(?:VP|vice president|employee"
                            r"|worker|executive|manager|engineer|staffer|investor|shareholder)|wrongful (?:termination|dismissal)"
                            r"|retaliation (?:suit|lawsuit|claim)|부당\s?해고", re.I)


# 주주·소비자가 낸 소송(사기 혐의 집단소송 포함)은 원고의 주장 단계 — 미국 종목엔 주가가 빠질 때마다 붙는다.
# 수사기관(SEC·DOJ) 조치가 아니면 '중간'까지만(2026-12-08: 'PANW Hit With Fraud Lawsuit …' 이 '회계 부정·높음'으로)
_PLAINTIFF_SUIT = re.compile(r"class action|fraud (?:suit|lawsuit)|securities (?:fraud )?(?:suit|lawsuit)"
                             r"|shareholders? (?:suit|lawsuit)|investors? (?:suit|lawsuit)|집단\s?소송|주주\s?소송", re.I)
_OFFICIAL = re.compile(r"\bSEC\b|\bDOJ\b|Justice Department|indict|charged with|검찰|기소|공정위|금감원|금융위", re.I)
# '회계' 분야는 회계 처리·감사·재무보고 자체가 문제일 때만 — 그냥 'fraud' 는 사기 혐의(법률·규제)다
_ACCT = re.compile(r"회계|감사\s?의견|감사인|재무\s?보고|분기\s?보고서|사업\s?보고서|공시|분식|상장\s?폐지|거래\s?정지"
                   r"|restat|accounting|auditor|10-Q|10-K|financial report|material weakness|delist|late filing (?:of|notice|notif)", re.I)


def cap_sev(sev: str, title: str) -> str:
    t = title or ""
    if sev == "high" and (_PERSONAL_SUIT.search(t) or (_PLAINTIFF_SUIT.search(t) and not _OFFICIAL.search(t))):
        return "mid"
    return sev


def fix_cat(cat: str, text: str, source: str) -> tuple[str, str]:
    """원문에 회계 낱말이 없는데 '회계'로 분류했으면 법률·규제로 바로잡고, 요약의 '회계 부정'도 '사기 혐의'로."""
    if cat == "회계" and not _ACCT.search(source or ""):
        return "법률·규제", text.replace("회계 부정", "사기 혐의").replace("회계부정", "사기 혐의")
    return cat, text


# 그 회사가 '조사·발표한 쪽'인 기사 — 'Okta Links … Vishing Group to … Data Leak Site'(보안 회사의 위협 분석)
_REPORT_VERB = re.compile(r"^\W*(?P<subj>.{2,40}?)\s+(?:links?|ties|identifies|tracks|warns?|reports?|discovers|uncovers"
                          r"|details|exposes|attributes|observes|spots|finds)\b", re.I)
_THREAT = re.compile(r"hackers?|\bgroup\b|\bgang\b|campaign|threat|attackers?|malware|ransomware|vishing|phishing|botnet"
                     r"|\bactors?\b", re.I)
# 인물 이름은 한국 언론 표기로(모델이 黃仁勳 을 '황인훈'으로 읽었다)
NAME_FIX = {"황인훈": "젠슨 황", "황런쉰": "젠슨 황"}


def reporter(t: str, name: str, mkt: str, title: str) -> bool:
    m = _REPORT_VERB.match(title or "")
    return bool(m and _THREAT.search(title) and any(mentions(a, m.group("subj")) for a in aliases(t, name, mkt)))


def is_noise(title: str) -> bool:
    return bool(_NOISE.search(title or ""))


# 앞선 이슈가 풀렸다는 후속 소식 — 판정 자료에 '[후속]'으로 함께 넘겨, 이미 해소된 이슈를 빼게 한다
# '지연 제출'만으로는 안 된다 — '보고서 지연 제출 통지'는 문제 그 자체다(2026-12-08 엔비디아). 제출을 마쳤다는 말만 해소로 본다
_FOLLOW_UP = re.compile(r"해소|해결|철회|종결|일단락|무혐의|무죄|불기소|기각|승소|재개|정상화|제출\s?완료|"
                        r"(?:지연|늑장)\s?제출(?:했|을\s?마|\s?완료|\s?마무리)|"
                        r"복귀|사과|합의|settle|resolv|dismiss|drop(?:s|ped)? (?:probe|case|charges|lawsuit)|cleared|acquit"
                        r"|resum|reinstat|lifted|ends? (?:probe|investigation)|files? (?:its |delayed )?(?:10-Q|10-K|quarterly)"
                        r"|completes? filing|back on track", re.I)


def category(title: str) -> str | None:
    for cat, rx in _CAT_RULES:
        if rx.search(title):
            return cat
    return None


def rule_issue(title: str) -> dict[str, str] | None:
    """모델 없이 판정 — 위험 낱말이 있으면 분야·심각도를 정한다(보수적으로: 강한 낱말만 high)."""
    if _RESOLVED.search(title):
        return None
    cat = category(title)
    if not cat:
        return None
    if _HIGH.search(title):
        sev = cap_sev("high", title)
    elif _LOW.search(title):
        sev = "low"
    else:
        sev = "mid"
    return {"cat": cat, "sev": sev}


_HANGUL = re.compile(r"[가-힣]")
_JOSA = set("은는가을를의에와과도로만")
_SUFFIX = re.compile(r"\s+(?:Technology|Technologies|Corporation|Company|Laboratories|Networks|Group|Systems"
                     r"|Communications|Incorporated|International|Holdings?|Industries|Enterprises|Companies)$", re.I)


def _blocked_prev(c: str) -> bool:
    return bool(c) and (c.isascii() and c.isalnum() or bool(_HANGUL.match(c)))


def mentions(name: str, text: str) -> bool:
    """회사 이름이 '그 회사'로 나오는가 — 'GS' 가 'GS건설' 에, 'SK' 가 'SKT' 에 걸리지 않게 앞뒤 글자를 본다.
    한글이 바로 붙으면 조사(은·는·이·가·의 …)일 때만 같은 회사로 본다."""
    if not name or not text:
        return False
    ascii_name = re.fullmatch(r"[A-Za-z0-9&.\- ]+", name) is not None
    hay, needle = (text.lower(), name.lower()) if ascii_name else (text, name)
    start = 0
    while (i := hay.find(needle, start)) >= 0:
        start = i + 1
        j = i + len(needle)
        prev = text[i - 1] if i > 0 else ""
        nxt = text[j] if j < len(text) else ""
        after = text[j + 1] if j + 1 < len(text) else ""
        if _blocked_prev(prev) or (nxt.isascii() and nxt.isalnum()):
            continue
        if not nxt or not _HANGUL.match(nxt):
            return True
        if nxt in _JOSA or (nxt == "이" and not _HANGUL.match(after or " ")):
            return True
    return False


def clean_name(name: str) -> str:
    """'Fox Corporation (Class B)' → 'Fox Corporation', 'Okta, Inc.' → 'Okta'."""
    n = re.sub(r"\s*\(.*?\)", "", name or "").strip()
    n = re.sub(r",?\s+(?:Inc\.?|Corp\.?|Co\.?|Ltd\.?|plc|N\.V\.|S\.A\.)$", "", n).strip()
    return n or (name or "")


# 기사가 실제로 부르는 이름 — 목록의 이름만으로는 'Alphabet' 의 구글 소송, 'Walt Disney Company' 의 디즈니 소식을 하나도 찾지 못했다(2026-12-27)
ALSO = {"LLY": ("Lilly",), "GOOGL": ("Google", "구글"), "GOOG": ("Google", "구글"), "META": ("Meta", "페이스북"), "DIS": ("Disney", "디즈니"), "JPM": ("JPMorgan",), "JNJ": ("J&J",), "PG": ("P&G",), "BAC": ("BofA",), "UPS": ("UPS",),
        "GM": ("GM",), "F": ("Ford",), "LMT": ("Lockheed",), "NOC": ("Northrop",), "SCHW": ("Schwab",), "AXP": ("Amex",), "COF": ("Capital One",), "CMG": ("Chipotle",), "LULU": ("Lululemon",), "DECK": ("Deckers",), "TMUS": ("T-Mobile",), "CVS": ("CVS",),
        "EL": ("Estee Lauder",), "ULTA": ("Ulta",), "RTX": ("Raytheon",), "BRK-B": ("Berkshire",), "HIG": ("The Hartford",), "MCD": ("맥도날드",), "SBUX": ("스타벅스",), "BA": ("보잉",), "KO": ("코카콜라",)}


def aliases(t: str, name: str, mkt: str) -> list[str]:
    """제목에서 이 회사를 알아보는 이름들. 미국은 'Micron Technology' 의 'Micron' 처럼 짧은 이름과 한국어 이름도."""
    if mkt == "KR":
        return [name]
    full = clean_name(name)
    out = [full]
    short = _SUFFIX.sub("", full).strip()
    if short != full and len(short) >= 4:
        out.append(short)
    return list(dict.fromkeys([*out, *ALSO.get(t, ()), *([KO_ALIAS[t]] if t in KO_ALIAS else [])]))


def _named(n: str, text: str) -> bool:
    """영어 이름은 첫 글자가 대문자일 때만 — 'ups and downs' 는 UPS 가, 'meta-analysis' 는 메타가 아니다. 모두 대문자인 이름은 그대로일 때만."""
    if not mentions(n, text):
        return False
    if not n.isascii():
        return True
    return any((m[0] == n if n.isupper() else m[0][0].isupper() or m[0][0] == n[0]) for m in re.finditer(rf"(?<![A-Za-z0-9]){re.escape(n)}(?![A-Za-z0-9])", text, re.I))


# 이름이 흔한 낱말·지명·사람 이름과 같은 회사 — 이름 뒤에 회사를 가리키는 말(_CO)이 붙거나, 여기 적은 말이 함께 나올 때만 그 회사로 본다.
# 2026-12-27: 학생 '릴리 보바(Lilly Bova)' 의 사망 사건 기사가 일라이 릴리의 '높음' 이슈로 붙어, 피셔가 그 종목을 보류했다.
AMBIG = {
    "LLY": r"Eli Lilly|Zepbound|Mounjaro|[Oo]rforglipron|Kisunla|Novo\b|Lilly(?:['’]s)? (?:drugs?|pill|obesity|weight|diabetes|insulin|Alzheimer)", "TGT": r"Target(?:['’]s)? (?:stores?|shoppers|customers|employees|workers|recalls?|retail)|Walmart|[Rr]etailer",
    "V": r"Mastercard|[Ss]wipe|[Ii]nterchange|Visa(?:['’]s)? (?:debit|cards?|network|merchants?|payments?|fees)", "XYZ": r"Cash App|Square|Dorsey", "NDAQ": r"Nasdaq (?:Nordic|Stockholm|Verafin)|[Ee]xchange operator",
    "DOW": r"Dow Chemical|[Cc]hemical", "NWSA": r"News Corp|Wall Street Journal", "NWS": r"News Corp|Wall Street Journal", "SO": r"Georgia Power|Vogtle|[Uu]tility", "PGR": r"[Ii]nsur", "CCL": r"[Cc]ruise", "CHTR": r"Charter Comm|Spectrum|[Cc]able|Cox\b",
    "HIG": r"The Hartford\b|[Ii]nsur", "EG": r"[Rr]einsur|Everest Re\b", "DOV": "", "FERG": r"Ferguson Enterprises|[Pp]lumbing", "ROL": r"Orkin", "ROP": "", "TYL": "", "WAT": "", "MCHP": "", "BKNG": r"Booking\.com|Priceline|Agoda", "EIX": r"Southern California Edison|SoCal Edison|Eaton [Ff]ire|[Uu]tility",
    "ALB": r"[Ll]ithium", "GLW": r"Gorilla Glass|[Oo]ptical|[Ff]iber", "HSY": r"[Cc]hocolate|[Cc]andy|[Cc]ocoa|Reese", "SYK": r"[Mm]edical|[Oo]rthop|[Ii]mplant|[Ss]urgical", "BALL": r"[Bb]everage can|[Aa]luminum", "FLEX": "", "COHR": "", "LIN": r"[Ii]ndustrial gas|[Hh]ydrogen",
    "TPR": r"\bCoach\b|Kate Spade", "TRMB": r"\bGPS\b", "LII": r"HVAC", "TT": r"HVAC", "MTCH": r"Tinder|Hinge", "META": r"Facebook|Instagram|WhatsApp|Zuckerberg|Llama|Threads|\bAI\b|[Aa]ntitrust|FTC|\bEU\b|[Ss]ocial media|[Tt]eens?\b", "F": r"[Rr]ecall|[Tt]ruck|\bEVs?\b|[Cc]ars?\b|[Aa]uto|[Pp]lant|F-150|Mustang|Bronco|UAW", "BRK-B": r"Buffett|Abel\b|Geico|GEICO|BNSF", "ORCL": r"Ellison|[Cc]loud|[Dd]ata center|OpenAI|TikTok|PeopleSoft|[Dd]atabase", "AAPL": r"iPhone|iPad|\biOS\b|\bMac|App Store|Siri|Tim Cook|\bEU\b|[Aa]ntitrust|DOJ|\bAI\b|[Tt]ariff|China|India",
}
_CO = (r"(?:,? (?:Inc|Corp|Co|Cos|Company|Companies|Group|Holdings?|Ltd|plc|PLC|Technolog(?:y|ies)|Industries|International|Communications|Financial)\b"
       r"|(?:['’]s)? (?:stock|shares?|CEO|CFO|chief|earnings|profits?|revenue|sales|investors?|shareholders?|guidance|dividend|buyback|results|outlook)\b)")
# 낱말은 흔해도 사람·지명은 아닌 회사 — 제목에서 바로 뒤에 이런 일이 오면 회사다('Target sued over …'). 'Ferguson sued' 는 도시일 수 있어 넣지 않는다
_WORDY = {"TGT", "V", "XYZ", "PGR", "CCL", "CHTR", "BKNG", "META", "F", "AAPL", "ORCL", "LLY", "SYK", "HSY"}
_DID = r"\s(?:sued|sues|settles|recalls|fined|agrees to|to pay|hacked|lays off|to cut|wins|loses)\b"
# '타깃 센터 앞 총격' 은 구장 이야기다
_VENUE = r"(?:Arena|Stadium|Park|Field|Center|Centre|Bowl|Classic|Open|Cup|Ballpark|Pavilion|Amphitheat(?:er|re))"
_SPORTS = re.compile(r"타이거즈|베어스|이글스|라이온즈|트윈스|위즈|랜더스|자이언츠|다이노스|히어로즈|프로야구|KBO|홈런|투수|타자|구단|배구단|농구단|프로축구|K리그")
_WORD_SYMS = {"FAST", "WELL", "COST", "KEYS", "POOL", "TECH", "FLEX", "ECHO", "DASH", "COIN", "BALL", "LITE", "NEWS", "OPEN", "TEAM", "TRUE"}


def _ticker(sym: str, text: str) -> bool:
    """미국 티커로 불렀나 — '$NVDA'·'(NVDA)'·'NYSE: T'·'NVDA stock'. 네 글자 이상은 대문자 그대로만 나와도 된다.
    세 글자는 흔한 낱말·기관 이름과 겹친다('ICE' 이민단속국, 'ALL', 'NOW', 'USB')."""
    s = re.escape(sym)
    if re.search(rf"\${s}(?![A-Za-z0-9])|\((?:(?:NYSE|NASDAQ|Nasdaq)\s?:\s?)?{s}\)|(?:NYSE|NASDAQ|Nasdaq)\s?:\s?{s}(?![A-Za-z0-9])", text):
        return True
    if len(sym) >= 3 and re.search(rf"(?<![A-Za-z0-9]){s}(?:['’]s)? (?:stock|shares|Stock|Shares)\b", text):
        return True
    return len(sym) >= 4 and sym not in _WORD_SYMS and re.search(rf"(?<![A-Za-z0-9]){s}(?![A-Za-z0-9])", text) is not None


def about(t: str, name: str, mkt: str, text: str) -> bool:
    """이 글이 그 회사 이야기인가."""
    if mkt != "US":
        return mentions(name, text) and not _SPORTS.search(text)
    names = aliases(t, name, mkt)
    if any(not n.isascii() and mentions(n, text) for n in names if _HANGUL.search(n)) or _ticker(t.split(".")[0], text):
        return True
    hit = [n for n in names if not _HANGUL.search(n) and _named(n, text)]
    if not hit or any(re.search(rf"(?<![A-Za-z]){re.escape(n)}(?:['’]s)?\s+{_VENUE}\b", text) for n in hit):
        return False
    if t not in AMBIG or any(" " in n for n in hit):                 # 'Target Corporation' 처럼 온 이름이 나오면 그 회사다
        return True
    tail = f"(?:{_CO}|{_DID})" if t in _WORDY else _CO
    return any(re.search(rf"(?<![A-Za-z]){re.escape(n)}{tail}", text) for n in hit) or bool(AMBIG[t] and re.search(AMBIG[t], text))


# ── 1. 모으기 ────────────────────────────────────────────────────────────
def _gnews(query: str, lang: str) -> list[dict]:
    import feedparser
    import requests
    hl = "hl=ko&gl=KR&ceid=KR:ko" if lang == "ko" else "hl=en-US&gl=US&ceid=US:en"
    q = urllib.parse.quote(f"{query} when:{DAYS}d")
    r = requests.get(f"https://news.google.com/rss/search?q={q}&{hl}", headers=UA, timeout=20)
    r.raise_for_status()
    out = []
    for e in feedparser.parse(r.content).entries[:40]:
        title = e.get("title", "")
        src = (e.get("source") or {}).get("title", "") if isinstance(e.get("source"), dict) else ""
        if src and title.endswith(f" - {src}"):
            title = title[: -len(src) - 3]
        pub = e.get("published_parsed")
        out.append({"title": title.strip(), "url": e.get("link", ""), "source": src or "뉴스",
                    "date": dt.date(*pub[:3]).isoformat() if pub else "", "kind": "news"})
    return out


def _reports(today: dt.date) -> list[dict]:
    try:
        d = json.loads(REPORTS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    items = d.get("reports", []) if isinstance(d, dict) else d
    since = (today - dt.timedelta(days=DAYS)).isoformat()
    return [x for x in items if isinstance(x, dict) and str(x.get("date", "")) >= since]


def collect(need: dict[str, tuple[str, str]], today: dt.date) -> tuple[dict[str, list[dict]], dict[str, Any]]:
    """{티커: (이름, 시장)} → {티커: 위험 낱말이 든 제목 목록(최신순, 최대 PER_TICKER)}."""
    reps = _reports(today)
    jobs: list[tuple[str, str, str]] = []
    for t, (name, mkt) in need.items():
        if mkt == "KR":
            jobs.append((t, f'"{name}"', "ko"))
        else:
            jobs.append((t, f'"{ALSO[t][0] if t in ALSO and ALSO[t][0].isascii() else clean_name(name)}"' + (" stock" if t in AMBIG else ""), "en"))      # 흔한 낱말이면 회사 기사가 먼저 나오게
            if t in KO_ALIAS:
                jobs.append((t, KO_ALIAS[t], "ko"))
    stat = {"queries": len(jobs), "fail": 0}
    got: dict[str, list[dict]] = {t: [] for t in need}

    def run(job):
        t, q, lang = job
        for attempt in range(2):
            try:
                return t, _gnews(q, lang)
            except Exception:  # noqa: BLE001 — 한 종목 실패가 전체를 막지 않는다
                time.sleep(1.5 * (attempt + 1))
        return t, None

    with ThreadPoolExecutor(max_workers=3) as ex:
        for t, items in ex.map(run, jobs):
            if items is None:
                stat["fail"] += 1
                continue
            got[t] += items
    since = (today - dt.timedelta(days=DAYS)).isoformat()
    out: dict[str, list[dict]] = {}
    for t, (name, mkt) in need.items():
        items = [x for x in got[t] if (not x["date"] or x["date"] >= since) and about(t, name, mkt, x["title"])]
        for rp in reps:
            text = f"{rp.get('title', '')} {rp.get('summary', '')}"
            if about(t, name, mkt, text):
                items.append({"title": str(rp.get("title", "")), "desc": str(rp.get("summary", ""))[:160],
                              "url": f"../news/{rp.get('url', '')}", "source": "이 사이트 리포트",
                              "date": str(rp.get("date", "")), "kind": "report"})
        risky, follow, seen = [], [], set()
        for x in sorted(items, key=lambda x: x["date"], reverse=True):
            key = re.sub(r"\W+", "", x["title"].lower())[:40]
            if key in seen:
                continue
            seen.add(key)
            if is_noise(x["title"]) or reporter(t, name, mkt, x["title"]):
                continue
            if _FOLLOW_UP.search(x["title"]):
                follow.append(dict(x, kind="follow"))       # 위험 낱말이 함께 있어도 '풀렸다'는 소식이면 후속으로
            elif rule_issue(f"{x['title']} {x.get('desc', '')}"):
                risky.append(x)
        # 판정할 이슈가 있을 때만 후속 소식을 붙인다(최신순, 이슈 뒤에)
        out[t] = (spread(risky, PER_TICKER) + follow[:FOLLOW_UPS]) if risky else []
    return out, stat


def spread(items: list[dict], n: int) -> list[dict]:
    """분야별로 고르게 n개(최신순 목록 → 최신순 목록). 한 분야 기사가 쏟아져도 다른 분야의 큰 이슈가 밀려나지 않게.
    2026-12-08: 엔비디아 밀수출(지정학) 기사가 몰린 날, 이틀 전의 '분기보고서 제출 연기·중대한 결함'(회계)이
    최신 8개 밖으로 밀려 판정에서 빠졌다 — 풀린 일이 아닌데 페이지에서 사라졌다."""
    by: dict[str, list[dict]] = {}
    for x in items:
        by.setdefault(category(f"{x['title']} {x.get('desc', '')}") or "기타", []).append(x)
    out: list[dict] = []
    while len(out) < n and any(by.values()):
        for q in by.values():           # 분야마다 가장 최신 것부터 한 개씩 돌아가며
            if q and len(out) < n:
                out.append(q.pop(0))
    return sorted(out, key=lambda x: str(x.get("date", "")), reverse=True)


# ── 2. 판정 ──────────────────────────────────────────────────────────────
_NUM = re.compile(r"\d[\d,]*\.?\d*")
_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug",
                                       "sep", "oct", "nov", "dec"), start=1)}


def _nums(s: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in _NUM.findall(s or "")} - {""}


def _source_nums(s: str) -> set[str]:
    got = _nums(s)
    for word in re.findall(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?", s or "", re.I):
        got.add(str(_MONTHS[word[:3].lower()]))
    return got


def prompt_for(cands: dict[str, list[dict]], names: dict[str, tuple[str, str]]) -> str:
    blocks = []
    for t, items in cands.items():
        name, mkt = names[t]
        lines = [f"[{t}] {name} ({'한국' if mkt == 'KR' else '미국'})"]
        for i, x in enumerate(items, 1):
            kind = "리포트" if x["kind"] == "report" else x["source"]
            extra = f" — {x['desc']}" if x.get("desc") else ""
            tag = "[후속] " if x["kind"] == "follow" else ""
            lines.append(f" {i}. {tag}({x['date']} · {kind}) {x['title']}{extra}")
        blocks.append("\n".join(lines))
    return (
        "너는 투자 리스크 분석가다. 아래는 종목별 최근 30일 뉴스 제목과 이 사이트 리포트 제목이다.\n"
        "종목마다 '그 회사 자체'가 당사자인 사회적·법적 이슈만 골라라.\n"
        "- 분야(cat): 법률·규제(소송·수사·규제 당국 조사·과징금·청문회), 지배구조(경영진 비리·스캔들·갑작스러운 퇴진·"
        "경영권 분쟁), 회계(회계 부정·감사 의견·공시 위반·상장 폐지 위험), 지정학(수출통제 위반 의혹·밀수·제재 대상 지정), "
        "안전·환경·노동(사고·파업·환경 오염), 제품·소비자(리콜·결함·정보 유출)\n"
        "- 빼라: 주가 등락·실적·목표가·투자의견, 업계 전체나 관세·금리 같은 시장 전반 이야기, 다른 회사 이야기, "
        "이미 해소된 일(승소·무혐의·기각·철회), 그 회사가 피해자인 일, 로펌의 주주 소송 참여 모집 광고, "
        "그 회사가 조사·발표한 쪽인 기사(예: 보안 회사가 해킹 조직을 분석해 발표).\n"
        "- party: 그 회사가 의혹·책임·사고의 당사자면 '당사자', 피해자면 '피해자', 그 회사와 무관하거나 "
        "그 회사가 발표·분석한 쪽이면 '무관'. 당사자인 것만 남는다.\n"
        "- 심각도(sev): high = 기소·수사기관 소환·압수수색·회계 부정·경영진 비리나 갑작스러운 퇴진·수출통제 위반 의혹처럼 "
        "회사의 신뢰나 사업 근간을 흔들 수 있는 일 / mid = 소송·규제 조사·청문회·과징금·파업·리콜처럼 비용이 들지만 "
        "근간은 아닌 일 / low = 그 밖에 지켜볼 일(개인 한 명이 낸 고용·해고 소송, 노조 소식 등). "
        "사업장 사고는 사망 사고라도 mid 다 — 회사의 존립을 흔드는 대형 참사·환경 재앙일 때만 high. "
        "주주·소비자가 낸 소송(fraud lawsuit·class action 포함)은 법률·규제 mid — '회계'는 회계 처리·감사·재무보고 "
        "자체가 문제일 때만 쓴다.\n"
        "- text: 한국어 40자 이내 요약. 제목에 있는 사실만 쓴다 — 제목에 없는 숫자·낱말(예: 제목에 없는 '회계 부정')을 "
        "보태지 말고, 누가 무엇을 주장했는지 그대로 쓴다. 의혹·주장은 '의혹'·'주장'이라고 써라. "
        "인물 이름은 한국 언론 표기로(예: Jensen Huang → 젠슨 황).\n"
        "- i: 근거 제목 번호(그 종목 안의 번호). 같은 일을 다룬 제목이 여럿이면 하나로 묶고 '가장 최근' 제목의 번호 하나만.\n"
        "- [후속] 표시 제목은 앞선 일의 후속 소식이다. 해소(합의·무혐의·기각·철회·보고서 제출·재개·정상화)가 확인되면 "
        "그 이슈는 빼라. [후속] 제목 자체를 이슈로 고르지 마라.\n"
        f"- 종목당 최대 {MAX_ISSUES}개. 이슈가 없으면 빈 배열.\n"
        '출력: {"티커": [{"i": 1, "party": "당사자", "cat": "법률·규제", "sev": "high", "text": "요약"}]} JSON 하나만.\n\n'
        + "\n\n".join(blocks))


def validate(raw: Any, cands: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """모델 판정을 거른다 — 모르는 티커·번호·분야·심각도, 제목에 없는 숫자, 너무 긴 요약은 버린다."""
    out: dict[str, list[dict]] = {}
    if not isinstance(raw, dict):
        return out
    for t, arr in raw.items():
        items = cands.get(t)
        if not items or not isinstance(arr, list):
            continue
        keep, used = [], set()
        for x in arr:
            if not isinstance(x, dict):
                continue
            try:
                i = int(x.get("i"))
            except (TypeError, ValueError):
                continue
            cat, sev, text = x.get("cat"), x.get("sev"), str(x.get("text") or "").strip()
            if not (1 <= i <= len(items)) or i in used or cat not in CATS or sev not in SEVS:
                continue
            if x.get("party") not in (None, "당사자"):      # 피해자·무관 — 그 회사의 이슈가 아니다
                continue
            if is_noise(items[i - 1]["title"]) or items[i - 1].get("kind") == "follow":
                continue
            src = items[i - 1]
            if not text or len(text) > 60 or _nums(text) - _source_nums(f"{src['title']} {src.get('desc', '')}"):
                continue
            used.add(i)
            cat, text = fix_cat(cat, text, f"{src['title']} {src.get('desc', '')}")
            for wrong, right in NAME_FIX.items():
                text = text.replace(wrong, right)
            keep.append(dict(src, cat=cat, sev=cap_sev(sev, src["title"]), text=text))
        out[t] = _newest_first(keep)[:MAX_ISSUES]
    return out


def _newest_first(items: list[dict]) -> list[dict]:
    """무거운 것 먼저, 같은 무게면 최신 기사 먼저."""
    return sorted(sorted(items, key=lambda x: str(x.get("date", "")), reverse=True), key=lambda x: SEVS.index(x["sev"]))


def by_rules(cands: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """모델 없이 판정 — 분야마다 가장 최근 제목 하나. 같은 분야의 더 새로운 '후속(해소)' 소식이 있으면 뺀다."""
    out = {}
    for t, items in cands.items():
        follow = [x for x in items if x.get("kind") == "follow"]
        keep, cats = [], set()
        for x in items:
            if x.get("kind") == "follow":
                continue
            j = rule_issue(f"{x['title']} {x.get('desc', '')}")
            if not j or j["cat"] in cats:          # 분야마다 가장 최근 것 하나
                continue
            cats.add(j["cat"])
            if any(category(f["title"]) == j["cat"] and str(f.get("date", "")) >= str(x.get("date", "")) for f in follow):
                continue                            # 같은 분야의 더 새로운 해소 소식 — 이미 풀린 일
            keep.append(dict(x, **j, text=x["title"]))
        out[t] = _newest_first(keep)[:MAX_ISSUES]
    return out


def judge(cands: dict[str, list[dict]], names: dict[str, tuple[str, str]]) -> tuple[dict[str, list[dict]], str]:
    todo = {t: v for t, v in cands.items() if v}
    if not todo:
        return {t: [] for t in cands}, "none"
    raw = None
    for turn in range(0 if os.getenv("INV_NO_LLM") == "1" else 2):      # 답이 깨져 오면 한 번만 더 묻는다(2026-12-27: 쉼표 하나가 빠져 온 날 후보 40곳이 낱말 규칙으로 넘어갔다)
        try:
            import generate_report as g
            from google.genai import types
            client = g._get_client()
            model = g._resolve_model(client)
            resp = g._generate(client, model, types, prompt_for(todo, names))
            raw = json.loads(g._strip_fences(resp.text))
            break
        except json.JSONDecodeError as exc:
            print(f"  이슈 판정(모델) — 응답 JSON 이 깨졌습니다({turn + 1}/2): {str(exc)[:80]}", file=sys.stderr)
        except (Exception, SystemExit) as exc:  # noqa: BLE001 — 모델이 없으면 낱말 규칙으로
            print(f"  이슈 판정(모델) 실패 — {type(exc).__name__}: {str(exc)[:120]}", file=sys.stderr)
            break
    if isinstance(raw, dict):
        got = validate(raw, todo)
        return {t: got.get(t, []) for t in cands}, "ai"
    got = by_rules(todo)
    return {t: got.get(t, []) for t in cands}, "rule"


def scan(need: dict[str, tuple[str, str]], today: dt.date) -> tuple[dict[str, list[dict]], dict[str, Any]]:
    """{티커: (이름, 시장)} → ({티커: [이슈]}, 통계). 뉴스를 못 받으면 빈 결과."""
    if not need or os.getenv("INV_NO_NEWS") == "1":
        return {t: [] for t in need}, {"queries": 0, "fail": 0, "mode": "off"}
    cands, stat = collect(need, today)
    if stat["queries"] and stat["fail"] >= stat["queries"]:
        # 요청이 모두 실패했다 — '위험 기사 없음'과 다르다. 페이지에 '뉴스 점검을 못 했다'고 적게 한다
        return {t: [] for t in need}, dict(stat, mode="error", risky=0, flagged=0)
    issues, mode = judge(cands, need)
    stat.update(mode=mode, risky=sum(1 for v in cands.values() if v), flagged=sum(1 for v in issues.values() if v))
    return issues, stat
