"""오늘의 경제 뉴스를 투자 거장의 눈으로 읽는다 — '오늘의 토론' 첫 부분(2026-12-23 사용자 요청:
'주식 말고도 매일 현재 경제 뉴스를 기반으로 투자 거장들의 생각도 정리해 달라').

흐름
  1. 모으기 — 구글 뉴스와 언론사 열 곳의 경제 피드(RSS)에서 최근 이틀의 기사를 받아, 같은 일을 다룬 기사를 묶고
     여러 매체가 다룬 순으로 고른다. 이 사이트의 최근 리포트 요약도 더한다. 몇 곳이 막혀도 나머지로 이어진다.
  2. 계기판 — 거장마다 이 뉴스에서 실제로 볼 만한 숫자를 코드가 계산해 둔다(econ_facts). 최근에 연 계기판은 덮어 둔다.
  3. 정리 — Gemini(한도 소진 시 NVIDIA)가 서로 다른 주제 네 개를 고르고, 뉴스마다 '번지는 길'(원인 → 결과)과
     결론이 갈리는 거장 두세 명이 자기 계기판의 숫자로 이 뉴스를 어떻게 읽을지를 쓴다.
  4. 거르기 — 근거 기사·계기판에 없는 숫자, 근거 기사와 겹치는 말이 없는 요약, 매매 지시, 정치인 평가, 따옴표 인용이 든 문장,
     그리고 그 사람이 최근에 이미 한 말은 버린다. 남은 글은 근거 기사·계기판과 한 문장씩 맞대어 보게 해, 방향·주어·까닭이 다른 것을 뺀다.
     모자란 뉴스는 한 번만 더 쓴다. 모델을 못 쓰는 날에는 거시 요약(macro.signals)에 계기판의 계산을 붙인다.

2026-12-27 사용자: '같은 내용을 복붙하는 느낌이야' — 열사흘 동안 13명이 날마다 '안전마진을 본다', '현금을 쥐고 기다린다', '통계 규칙만 센다'를
뉴스만 바꿔 되풀이했다. 13명을 다 세우는 규칙과 빈자리를 채우던 기본 문장을 없애고, 사람마다 다른 실제 숫자에서 글을 시작하게 했다.

실존 인물이다 — 실제 발언처럼 보이면 안 된다. 그래서 1인칭 대사가 아니라 '버핏이라면 …볼 겁니다'로 쓰고,
'실제 인물의 의견이 아닙니다'를 뉴스 칸에도 따로 적는다.

실행: python scripts/news_debate.py --probe    모델 없이 어떤 뉴스가 들어오는지만 본다
"""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from typing import Any

import econ_facts as F
import investor_rules as R

KST = dt.timezone(dt.timedelta(hours=9))
E = html.escape
N_ITEMS = 4                 # 하루에 다룰 뉴스 수
VERSION = 4                 # 글의 짜임이나 쓰는 법이 바뀌면 올린다 — 옛 짜임의 글이 '오늘 이미 만든 더 나은 글'로 남지 않게
KEEP_LOG = 130              # 최근에 한 말을 남겨 두는 수(한 번에 열 줄쯤, 하루 두 번) — 되풀이를 막는 데 쓴다
ALIKE = .38                 # 같은 사람이 최근에 한 말과 세 글자 조각이 이만큼 겹치면 되풀이로 본다(지난 글 145문장: 보통 .14, 열에 아홉은 .32 아래)
CAPS = {"ko": 28, "en": 14}             # 모델에 넘길 국내·해외 기사 수
UA = {"User-Agent": "Mozilla/5.0 (compatible; rss-reader/1.0)"}
# (이름, 언어, 주소). 이름이 빈 것은 구글 뉴스 — 기사마다 매체가 다르고, 같은 일을 다룬 매체 수를 알려 주지만 서버에 따라 429 로 막힌다
# (2026-12-23 첫 실행: 8번 모두). 언론사 피드는 요약문까지 있어 사실을 더 정확히 적을 수 있다. 모두 Actions 에서 열리는 것을 확인한 곳이다.
SOURCES = (
    ("", "ko", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=ko&gl=KR&ceid=KR:ko"),
    ("", "en", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-US&gl=US&ceid=US:en"),
    ("연합뉴스", "ko", "https://www.yna.co.kr/rss/economy.xml"),
    ("매일경제", "ko", "https://www.mk.co.kr/rss/30100041/"),
    ("한국경제", "ko", "https://www.hankyung.com/feed/economy"),
    ("SBS", "ko", "https://news.sbs.co.kr/news/SectionRssFeed.do?sectionId=02&plink=RSSREADER"),
    ("경향신문", "ko", "https://www.khan.co.kr/rss/rssdata/economy_news.xml"),
    ("동아일보", "ko", "https://rss.donga.com/economy.xml"),
    ("조선일보", "ko", "https://www.chosun.com/arc/outboundfeeds/rss/category/economy/?outputType=xml"),
    ("BBC", "en", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ("CNBC", "en", "https://www.cnbc.com/id/20910258/device/rss/rss.html"),
    ("NYT", "en", "https://rss.nytimes.com/services/xml/rss/nyt/Economy.xml"),
)
# 제목의 낱말로 주제를 나눈다 — 한 주제가 목록을 다 차지하지 않게(위에서부터 먼저 맞는 것)
TOPIC_WORDS = tuple((name, re.compile(rx, re.I)) for name, rx in (
    ("부동산·가계", r"집값|전세|월세|부동산|아파트|분양|가계\s?대출|가계\s?부채|주택|housing|mortgage|home prices"),
    ("금리·물가", r"금리|물가|인플레|국채|국고채|채권|연준|통화정책|inflation|interest rate|\brates?\b|\bbonds?\b|yields?\b|\bFed\b|\bECB\b|central bank"),
    ("환율·금융", r"환율|달러|외환|엔화|위안화|코스피|증시|currency|\byen\b|\bdollar\b|\bstocks?\b|wall street"),
    ("에너지·원자재", r"유가|원유|전기\s?요금|전기료|원자재|가스전|천연가스|구리|\boil\b|electricity|energy prices|natural gas"),
    ("AI·반도체", r"반도체|엔비디아|인공지능|\bAI\b|\bA\.I\.|\bchips?\b|nvidia"),
    ("통상·관세", r"관세|통상|무역|수출|수입|제재|tariffs?|\btrade\b|exports?|sanctions?"),
    ("경기·고용", r"고용|실업|취업자|일자리|성장률|\bGDP\b|경기|자영업|내수|소비자?심리|혼인|출생|\bjobs?\b|hiring|unemployment|recession|consumer (?:confidence|spending|prices)|econom"),
    ("정책·재정", r"재정|예산|세금|세제|증세|감세|나랏빚|국가\s?채무|공공기관|지방\s?이전|한은.{0,6}이전|기금|budget|\bdebt\b|\btax|borrow"),
))
# 뉴스처럼 보여도 하루의 경제를 말해 주지 않는 것 — 홍보·행사·인사 기사, 정당끼리의 공방, 한 회사의 사고와 수사
_FILLER = re.compile(r"시상식|공모전|업무\s?협약|\bMOU\b|이벤트|할인|사은|기부|봉사|사회공헌|기념\s?행사|캠페인|출시|선보여|부고|\[인사\]|\[게시판\]|\[포토|\[경제스냅\]|"
                     r"국민의힘|민주당|혁신당|개혁신당|탄핵|대선|총선|지방선거|해킹|형사\s?고소|압수\s?수색|구속(?!력)|기소(?:됐|돼|했|유예)|오늘의\s?(?:운세|증시 일정)|모집|채용\s?설명회|잔여\s?용지|how to|quiz|\bdeals?\b.{0,12}\bchristmas\b", re.I)
MAX_REPORTS = 14
# 하루 몇 번뿐인 일이라 더 꼼꼼한 모델에게 먼저 맡긴다(하루 20회 — 영상 분석은 500회짜리 Lite 를 쓴다). 막히면 Lite → NVIDIA.
# 2026-12-23: Lite 가 '한국 다시 앞선 일본… 1인당 GDP 6달러 차로 역전'을 '한국이 일본을 앞섰다'로 거꾸로 옮겼다.
MODELS = ("gemini-3.8-flash", "gemini-3.6-flash")
# 답을 기다리는 시간(초). 한산할 때는 20초 안팎이면 온다. 붐빌 때 5분씩 기다리다 끝내 못 받느니 평소 모델에게 묻는다(2026-12-23 저녁)
PATIENCE = 100
TOPICS = ("금리·물가", "환율·금융", "경기·고용", "통상·관세", "에너지·원자재", "AI·반도체", "부동산·가계", "산업·기업", "정책·재정")
STANCES = {"기회": "good", "지켜봄": "mid", "경계": "bad"}

# 어느 뉴스에나 붙는 간판 문구 — 원칙은 화면의 다른 자리에 이미 있다. 한 페이지에 한 번, 같은 사람은 며칠에 한 번만 봐준다
SIGNS = re.compile(r"안전마진|재귀|2차적 사고|한 번 더 생각|소음|거꾸로 생각|바겐\s?헌팅|이번엔 다르다|10년 뒤|1년 반 뒤|현금을 (?:쥐|들)|통계적 (?:규칙|패턴)|이야기는 (?:빼|배제)|우량(?:한)? (?:사업|기업|자산)|해자|미스터 마켓|인덱스")
# 거시 요약(macro.signals)의 분야 → 뉴스 주제와, 모델을 못 쓴 날 붙이는 쉬운 말
SIGNAL_TOPIC = {"rates": (F.RATE, "예금 이자가 오르면 주식은 그보다 더 벌어야 살 만해진다는 이야기예요."), "ai": (F.AI, "기대가 크면 작은 실망에도 크게 흔들릴 수 있다는 이야기예요."),
                "growth": (F.ECO, "경기가 식을 때는 기다릴 여유가 있는 사람이 유리하다는 이야기예요."), "trade": (F.TRADE, "나라 사이에 담이 높아지면 물건값과 거래처가 함께 바뀐다는 이야기예요.")}

# 숫자 하나와 바로 붙은 단위 — '2천억'은 (2, 천, 억), '$8.7bn'은 (8.7, bn). '3년 만기'·'2 조건' 같은 말의 첫 글자는 단위가 아니다
_NUM = re.compile(r"(\d[\d,]*(?:\.\d+)?)(?:\s?(thousand|million|mn|m|billion|bn|trillion|tn)\b|\s?(?=[백천만억조])(백(?![신화악업])|천(?![안연문장]))?(만(?![기큼])|억(?!제)|조(?![사건각선정치직별례]))?)?", re.I)
_BIG = {"백": 2, "천": 3, "만": 4, "억": 8, "조": 12, "thousand": 3, "million": 6, "mn": 6, "m": 6, "billion": 9, "bn": 9, "trillion": 12, "tn": 12}
# 읽는 사람에게 하는 매매 지시·예언. '급하게 팔아야 하는 사람'처럼 상황을 말하는 것은 괜찮다
_TRADE = re.compile(r"목표\s?주가|목표가|(?:매수|매도)\s?(?:하세요|하십시오|해야|추천|적기|타이밍)|사세요|파세요|사십시오|파십시오|사라[.!]|팔아라|"
                    r"(?:사야|팔아야)\s?(?:합니다|한다|할 때입니다)|무조건|확실히\s?오|추천\s?종목|비중을?\s?(?:늘리|줄이)(?:세요|십시오)")
# 정책이 경제에 주는 영향은 말해도, 실존 인물이 특정 정치인·정당을 평가한 것처럼 보이면 안 된다
_POLITICS = re.compile(r"대통령|총리|장관|의원(?!급)|국회|정당(?![화한히성])|여당|야당|민주당|공화당|국민의힘|트럼프|바이든|밴스|해리스|시진핑|푸틴|김정은|이재명|탄핵|대선|총선|Trump|Biden")
_QUOTED = re.compile(r"[\"“”][^\"“”]{6,}[\"“”]|[‘'][^’']{12,}[’']")


def _nums(s: str) -> set[str]:
    """글에 나온 수를 값으로 — '6천690억'과 '6,690억', '24만3천'과 '24만 3000', '$8.7bn'과 '87억'이 같은 수가 되게 한다."""
    out: list[Decimal] = []
    quarters = {f"{m[1]}분기" for m in re.finditer(r"(\d)\s?분기", s or "")}         # '1분기'는 작은 수가 아니라 사실이라 따로 센다
    s = re.sub(r"\d\s?분기", " ", s or "")
    total = part = Decimal(0)
    end = -9                                    # 앞 토막이 단위로 끝난 자리 — 바로 이어지면('7조 2142억') 한 수다
    for m in _NUM.finditer(s):
        n, en, small, big = Decimal(m[1].replace(",", "")), (m[2] or "").lower(), m[3], m[4]
        if m.start() - end > 1 or s[end:m.start()].strip():
            total = part = Decimal(0)
        else:
            out.pop()
        n = n.scaleb(_BIG.get(small, 0))
        if big or en:
            total, part = total + (part + n).scaleb(_BIG[big or en]), Decimal(0)
        else:
            part += n
        out.append(total + part)
        end = m.end() if small or big else -9
    return {format(x.normalize(), "f") for x in out} | quarters


def _rounded(n: str, nums: set[str]) -> bool:
    """'7조 2142억'을 '7조 2천억'으로 줄여 적은 것 — 만이 넘는 수를 두 자리 이상 맞게 올리거나 버렸으면 같은 수로 본다."""
    if "분기" in n or (v := Decimal(n)) < 10_000:
        return False
    digits = max(2, len(v.normalize().as_tuple().digits))
    for e in (Decimal(x) for x in nums if "분기" not in x):
        if e >= 10_000 and e.adjusted() - v.adjusted() in (-1, 0):
            step = Decimal(1).scaleb(e.adjusted() - digits + 1)
            if v in (e.quantize(step, ROUND_HALF_UP), e.quantize(step, ROUND_DOWN)):
                return True
    return False


_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")


def _evidence(src: list[dict]) -> tuple[str, set[str]]:
    """근거 기사의 글과, 거기서 나올 수 있는 숫자 — 제목의 숫자, 영어 달·분기 이름(December → 12월, Q3 → 3분기), 기사 날짜."""
    text = " ".join(f"{x['title']} {x['text']}" for x in src)
    names = {str(_MONTHS.index(m[:3].lower()) + 1) for m in re.findall(r"\b(?:" + "|".join(_MONTHS) + r")[a-z]*\b", text, re.I)}
    names |= {f"{n}분기" for n in re.findall(r"\bQ([1-4])\b", text)}
    names |= {f"{n}분기" for n, w in enumerate(("first", "second", "third", "fourth"), 1) if re.search(rf"\b{w}[- ]quarter", text, re.I)}
    return text, _nums(text) | names | {n for x in src for n in _nums(str(x.get("date", "")).replace("-", " "))}


def _words(s: str) -> set[str]:
    """겹침 확인용 낱말 — 한글은 앞 두 글자만 본다('금리가'와 '금리는'을 같은 말로)."""
    return {w[:2] if re.match(r"[가-힣]", w) else w.lower() for w in re.findall(r"[가-힣]{2,}|[A-Za-z]{3,}", s or "")}


def _clean(s: Any) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()


def _polite(s: Any) -> str:
    """'하락했다. 커진다.' → '하락했습니다. 커집니다.' — 모델이 말투를 섞어 쓴다(2026-12-23 첫 정리에서 '무슨 일' 칸만 반말체였다)."""
    def end(m: re.Match) -> str:
        ch = m[1]
        tail = (ord(ch) - 0xAC00) % 28                  # 받침: 0 없음 · 4 ㄴ · 8 ㄹ
        if ch == "는":                                  # 받는다 → 받습니다
            return "습니다"
        return chr(ord(ch) - tail + 17) + "니다" if tail in (0, 4, 8) else ch + "습니다"
    return re.sub(r"(?!니다)([가-힣])다(?=[.!?]|$)", end, _clean(s).replace("아니다", "아닙니다"))


# 모델이 자주 쓰는 딱딱한 말 → 쉬운 말. 뒤에 붙은 조사도 맞춰 바꾼다
_PLAIN = (("한계 차주", "빚이 버거운 사람"), ("차주", "빚낸 사람"), ("채무 ?불이행 (?:위험|리스크)", "빚을 못 갚을 위험"), ("채무 ?불이행", "빚을 못 갚는 일"), ("펀더멘털", "기초 체력"), ("밸류에이션", "몸값"),
          ("하방 ?압력", "내려가는 힘"), ("상방 ?압력", "올라가는 힘"), ("변동성 (?:위험|리스크)", "출렁일 위험"), ("변동성", "출렁임"), ("리스크", "위험"))
_JOSA = {"은": "은", "는": "은", "이": "이", "가": "이", "을": "을", "를": "을", "과": "과", "와": "과", "으로": "으로", "로": "으로"}


def _plain(s: str) -> str:
    """'차주의' → '빚낸 사람의', '변동성이' → '출렁임이'. 한글이 바로 앞에 붙은 것(예: '기차주의')은 다른 말이니 두고, 뒤에 다른 말이 붙은 것도 둔다."""
    from master_lens import J
    for old, new in _PLAIN:
        s = re.sub(rf"(?<![가-힣]){old}(으로|은|는|이|가|을|를|과|와|로|의|에|도|만|부터|까지|에게|에서|보다|처럼|들은|들이|들의|들을|들)?(?![가-힣])", lambda m: J(new, _JOSA[m[1]]) if m[1] in _JOSA else new + (m[1] or ""), s)
    return s


# 무엇을 볼지 말하지 않는 맺음. 숫자나 '~하면·~까지' 같은 조건이 함께 있으면 뜻이 있으니 둔다
_HOLLOW = re.compile(r"면밀히|예의\s?주시|신중(?:을 기|한 (?:접근|태도|자세)|하게 (?:접근|지켜|살))|귀추|엄격하게 (?:확인|따져|살)|주의(?:가|를) (?:필요|기울)|지켜볼 필요|종합적으로|균형 (?:잡힌|있는) (?:시각|접근)")
_IF = re.compile(r"\d|까지|전에는|(?:으|하|되|지|오|나|르|리|기|서|우|치|내|이)면 |라면 |때까지|때는")


def _tight(s: str) -> str:
    """마지막 문장이 뜻 없는 맺음이면 떼어 낸다 — 남는 글이 두 문장, 60자는 되어야 한다."""
    parts = re.split(r"(?<=[다요죠]\.)\s+", s)
    if len(parts) >= 3 and _HOLLOW.search(parts[-1]) and not _IF.search(parts[-1]) and len(" ".join(parts[:-1])) >= 60:
        return " ".join(parts[:-1])
    return s


def _fix_name(s: str, near: str) -> str:
    """잘못 적은 지표 이름 고치기 — '가계 연무율' → '가계 연체율'(2026-12-27). 근거와 둘레 글에 없는 '~율·~률·~지수·~금리'가
    거기 있는 이름 하나와 한 글자만 다르면 그 이름으로 바꾼다. 비슷한 이름이 없거나 여럿이면 그대로 둔다."""
    rx = re.compile(r"[가-힣]{2,8}(?:율|률|지수|금리)(?=[은는이가을를의도과와에로,.\s·]|$)")
    names = set(rx.findall(near))

    def one(m: re.Match) -> str:
        w = m[0]
        like = [k for k in names if len(k) == len(w) and sum(a != b for a, b in zip(k, w)) == 1]
        return like[0] if w not in near and len(like) == 1 else w
    return rx.sub(one, s)


# ── 1. 모으기 ────────────────────────────────────────────────────────────
_UNTIL = re.compile(r"(\S+)\s([가-힣]+)\s?때까지")
_BOUND = re.compile(r"(\d[\d,.]*)(?:\s?(?:%p?|퍼센트|[가-힣]{1,3})){0,2}?\s?(이상|초과|이하|미만)")


def _keep_until(text: str, src: str) -> str:
    """'이하로 떨어질 때까지는 개입하지 않는다'를 '떨어질 때는 개입하지 않는다'로 줄여 반대말이 된 것을 되돌린다(2026-12-27 집값 정책 뉴스).
    기사에 '…까지'로 적힌 바로 그 두 낱말이 있을 때만 손댄다."""
    for a, b in set(_UNTIL.findall(src)):
        text = re.sub(rf"({re.escape(a)}\s{re.escape(b)}\s?때)(?!까지)(?:에는|에도|는|엔|에)?(?=\s)", r"\1까지는", text)
    return text


def _flipped(text: str, src: str) -> bool:
    """같은 수에 붙은 이상·이하가 기사와 거꾸로인가."""
    up = lambda w: w in ("이상", "초과")                                                             # noqa: E731
    seen: dict[str, set[bool]] = {}
    for n, w in _BOUND.findall(src):
        seen.setdefault(n.replace(",", ""), set()).add(up(w))
    return any(seen.get(n.replace(",", "")) == {not up(w)} for n, w in _BOUND.findall(text))


_STEP = "서명|발효|시행|확정|의결|통과|인상|인하|동결|승인|체결|타결|합의|도입|폐지|부과|철회|인수|합병|매각|상장|착공|가동"
_AHEAD = re.compile(rf"({_STEP})(?:안|법|을|를|에|이|가|할|하는)?\s?(?:뜻|주목|촉각|예고|예정|앞두|앞둔|임박|초읽기|시사|검토|추진|전망|가능성|여부|논의|계획|방침|움직임|준비|기대|것|듯|하나|할까|하겠|눈앞|목전|저울질|고심|관측|유력|압박|요구|촉구)")
_DONE = r"(?:을|를|에|이|가)?\s?(?:했|한 (?:뒤|후|데|가운데)|하며|하면서|하자|하고|해 |됐|돼|되며|되자|되면서|된 |마쳤|끝냈)"


def _done_early(text: str, src: str) -> bool:
    """기사에는 앞으로 할 일('서명 주목'·'인하 검토')인데 끝난 일('서명하며'·제목 끝의 '… 서명')로 적었나.
    2026-12-27: 대통령이 '서명하겠다'고만 한 반도체 수출통제 법안을 '서명하며 규제를 강화했다'고 실었다."""
    for n in set(_AHEAD.findall(src)):
        if not re.search(n + _DONE, src) and re.search(rf"{n}{_DONE}|{n}[\s\"'”’.]*$", text):
            return True
    return False


_BYLINE = re.compile(r"^[▲\s]*(?:\([^()]{2,24}=[^()]{2,14}\)\s*)?(?:[가-힣]{2,4}(?:\s[가-힣]{2,4})?\s?(?:기자|특파원|통신원)\s?=\s*)?")


def _summary(body: str, limit: int = 240) -> str:
    """피드의 요약문 → 읽을 수 있는 한 토막. 기자 이름을 떼고, 끝에서 잘린 낱말(숫자일 수 있다)은 버린다."""
    t = _BYLINE.sub("", _clean(html.unescape(html.unescape(re.sub(r"<[^>]+>", " ", body)))))
    if (m := re.search(r"\s?(?:\.{2,}|…|···)\s*$", t)) or len(t) > limit:
        t = (t[:m.start()] if m else t)[:limit].rsplit(" ", 1)[0]
    return t


def _parse(content: bytes, name: str, lang: str) -> list[dict]:
    """RSS → [{title, url, source, at, n, text, lang}]. at 은 한국 시각. 날짜가 없는 기사는 새 소식인지 알 수 없어 뺀다."""
    import feedparser
    out = []
    for e in feedparser.parse(content).entries:
        when = e.get("published_parsed") or e.get("updated_parsed")
        title, body, source = _clean(html.unescape(e.get("title", ""))), str(e.get("summary") or ""), name
        if not name:
            source = _clean((e.get("source") or {}).get("title")) or "뉴스"
            title, body = title.removesuffix(f" - {source}"), body if "<li>" in body else ""
        if when and title:
            at = dt.datetime(*when[:6], tzinfo=dt.timezone.utc).astimezone(KST)
            out.append({"title": title[:140], "url": _plain_url(e.get("link", "")), "source": source, "at": at.strftime("%Y-%m-%d %H:%M"), "lang": lang,
                        "n": max(1, body.count("<li>")) if not name else 1, "text": _summary(body) if name else ""})
    return out


def _plain_url(url: str) -> str:
    """방문 경로를 세는 꼬리표(utm_·at_·plink …)를 뗀 주소."""
    head, _, query = str(url or "").partition("?")
    keep = [q for q in query.split("&") if q and not re.match(r"utm_|at_|plink=|cooper=|mod=", q)]
    return head + ("?" + "&".join(keep) if keep else "")


def fetch(source: tuple[str, str, str]) -> list[dict]:
    """출처 하나. 구글의 429 는 몇 초 뒤 풀리기도 해서 한 번 더 해 본다."""
    import requests
    name, lang, url = source
    for wait in ((0,) if name else (0, 5)):
        time.sleep(wait)
        r = requests.get(url, headers=UA, timeout=15)
        if r.status_code == 200:
            return _parse(r.content, name, lang)
    raise OSError(f"HTTP {r.status_code}")


def same_story(items: list[dict]) -> list[dict]:
    """같은 일을 다룬 기사를 하나로 묶고, 다룬 매체 수(n)를 센다 — 제목의 낱말이 셋 이상, 짧은 쪽의 절반 넘게 겹치면 같은 일이다.
    대표는 요약문이 있는 것 가운데 나머지와 가장 많이 겹치는 기사, 같으면 새 기사(제목·주소·요약이 한 기사의 것이어야 근거 링크가 맞는다)."""
    groups: list[list[tuple[set[str], dict]]] = []
    for x in items:
        w = _words(x["title"]) | set(re.findall(r"\d[\d,.]*\d", x["title"]))
        for g in groups:
            both = len(w & g[0][0])
            if g[0][1]["lang"] == x["lang"] and both >= 3 and both * 2 >= min(len(w), len(g[0][0])):
                g.append((w, x))
                break
        else:
            groups.append([(w, x)])
    out = []
    for g in groups:
        best = max(g, key=lambda a: (len(a[1]["text"]) >= 40, sum(len(a[0] & b[0]) for b in g if b is not a), a[1]["at"]))[1]
        out.append(dict(best, n=max([x["n"] for _, x in g] + [len({x["source"] for _, x in g})])))
    return out


def _topic(title: str) -> str:
    return next((name for name, rx in TOPIC_WORDS if rx.search(title)), "")


def pick(items: list[dict], cap: int) -> list[dict]:
    """여러 매체가 다룬 것 먼저, 같으면 새것 먼저. 한 주제는 다섯까지, 주제를 모르는 것은 둘 이상이 다뤘을 때만 넷까지."""
    used: Counter = Counter()
    out = []
    for x in sorted(items, key=lambda x: (min(x["n"], 5), x["at"]), reverse=True):
        topic = _topic(x["title"])
        if len(out) < cap and not _FILLER.search(x["title"]) and (used[topic] < 5 if topic else x["n"] >= 2 and used[topic] < 4):
            used[topic] += 1
            out.append(x)
    return out


def collect(today: dt.date, reports: list[dict] | None = None, fetch_fn=fetch) -> tuple[list[dict], dict]:
    """[{kind, title, url, source, date, n, text}] 와 집계. 어제·오늘 것만 — 모자라면 사흘까지."""
    raw: list[dict] = []
    fail = 0

    def run(source):
        try:
            return fetch_fn(source)
        except Exception as exc:  # noqa: BLE001 — 한 곳이 막혀도 나머지로 이어 간다
            return exc
    with ThreadPoolExecutor(max_workers=6) as ex:
        for (name, lang, _), got in zip(SOURCES, ex.map(run, SOURCES)):
            if isinstance(got, Exception):
                fail += 1
                print(f"  경제 뉴스 — {name or '구글 뉴스'}({lang}) 를 받지 못했습니다: {type(got).__name__} {str(got)[:60]}", file=sys.stderr)
            else:
                raw += got
    raw = [x for x in raw if x["url"].startswith("https://")]
    for days in (1, 3):
        since = (today - dt.timedelta(days=days)).isoformat()
        fresh = same_story([x for x in raw if x["at"] >= since])
        news = [x for lang, cap in CAPS.items() for x in pick([x for x in fresh if x["lang"] == lang], cap)]
        if len(news) >= 12:
            break
    items = [{"kind": "news", "title": x["title"], "url": x["url"], "source": x["source"], "date": min(x["at"][:10], today.isoformat()), "n": x["n"], "text": x["text"]}
             for x in news]
    since = (today - dt.timedelta(days=2)).isoformat()
    for r in sorted((r for r in reports or [] if str(r.get("date", "")) >= since), key=lambda r: str(r.get("date")), reverse=True)[:MAX_REPORTS]:
        items.append({"kind": "report", "title": _clean(r.get("title")), "url": f"../news/{r.get('url', '')}", "source": "이 사이트 리포트",
                      "date": str(r.get("date")), "n": 1, "text": _clean(r.get("summary"))[:160]})
    return items, {"news": len(news), "reports": len(items) - len(news), "fail": fail}


# ── 2. 정리(모델 한 번) ──────────────────────────────────────────────────
def board_lines(deck: list[dict]) -> str:
    """계기판 목록 — 번호(K1…)는 이번 물음에서만 쓴다."""
    return "\n".join(f"[K{i}] {R.BY_ID[f['who']]['short']} · 주제 {'/'.join(f['topics'])} · {f['name']}: {f['value']} — {f['note']} (읽는 법: {f['read']} 숫자만 보면 '{f['stance']}' — 풀이: {f['say']})"
                     for i, f in enumerate(deck, 1))


def said_lines(log: list[dict]) -> str:
    """거장마다 최근에 한 말 두 줄 — 같은 뜻의 문장을 또 쓰지 않게."""
    by: dict[str, list[str]] = {}
    for x in reversed(log):
        by.setdefault(x["who"], []).append(str(x.get("text", ""))[:90])
    return "\n".join(f"- {R.BY_ID[w]['short']}: " + " / ".join(v[:2]) for w, v in by.items() if w in R.BY_ID)


# 물음에 보여 주는 좋은 글 — 답이 이 문장을 베끼면 버린다
GOOD = "창고에 싼 원두가 남은 동안에는 커피값이 조용합니다. 그런데 넉 달 치뿐이라 봄이면 비싼 원두를 써야 하고, 값을 못 올리는 동네 카페부터 남는 돈이 사라집니다. 봄에 값을 올리고도 손님이 그대로인 회사만 남겨 두고 볼 듯합니다."
EASY_WORDS = ("· 중학생도 읽는 말로 쓴다. 차주→빚낸 사람, 채무 불이행→빚을 못 갚는 일, 유동성→시중에 도는 돈, 변동성→출렁임, 리스크→위험, 펀더멘털→기초 체력, 밸류에이션→몸값, 하방 압력→내려가는 힘, 프리미엄→더 받는 몫. "
              "'국면·기조·심화·확대' 같은 딱딱한 한자말을 겹쳐 쓰지 않는다.\n")


def prompt_for(items: list[dict], facts: str = "", deck: list[dict] | None = None, log: list[dict] | None = None) -> str:
    rows = "\n".join(f"{i}. [{'리포트' if x['kind'] == 'report' else '뉴스'}] ({x['date'][5:]} · {x['source']}"
                     + (f" · 매체 {x['n']}곳" if x["n"] > 1 else "") + f") {x['title']}" + (f" — {x['text']}" if x["text"] else "")
                     for i, x in enumerate(items, 1))
    said = said_lines(log or [])
    return (
        "너는 경제를 쉽고 깊게 풀어 주는 해설가다. 아래 [목록](최근 이틀의 경제 뉴스 제목·요약과 이 사이트 리포트 요약)과 [계기판](투자 거장마다 볼 만한 실제 숫자, 코드가 계산했다)만 근거로, "
        "오늘의 경제 뉴스를 투자 거장의 눈으로 깊게 읽어라. 종목 이야기가 아니라 <경제를 보는 눈>을 비교하는 글이다. 날마다 읽는 사람이 본다 — 어느 뉴스에나 붙는 말이나 며칠 전에 한 말을 또 하면 실패한 글이다.\n\n"
        f"[뉴스 고르기] 서로 다른 주제 {N_ITEMS}개. 살림살이와 시장 전체에 영향이 큰 것을 고른다(금리·물가·환율·고용·성장·통상·에너지·AI 산업·부동산·재정). "
        "여러 매체가 함께 다룬 것을 먼저 고르고, 한국과 해외를 섞는다. 한 회사의 일(주가·실적·신용등급·인사), 행사·홍보, 사건·사고, 체납자 명단, 노사 갈등, 정치 공방, 연예 기사는 고르지 않는다.\n"
        "· 한 뉴스에는 한 가지 일만 다룬다. 따로 일어난 두 가지 일을 '~과'나 '한편'으로 한 뉴스에 묶지 않는다. 같은 일을 다룬 기사가 여럿이면 하나로 합친다.\n"
        "[뉴스마다 쓸 것]\n"
        f"- topic: {' / '.join(TOPICS)} 중 하나\n"
        "- title: 무슨 일인지 바로 알 수 있는 제목 30자 안팎(기사 제목을 그대로 베끼지 않는다)\n"
        "- what: 무슨 일인지 1~2문장, 120자 이내. 목록에 적힌 사실만 쓰되 기사 문장을 베끼지 않고 새로 쓴다. 이유·결과를 지어내지 않고, 누가 한 일인지(정부·의회·중앙은행·회사)와 방향(누가 앞섰는지, 올랐는지 내렸는지)을 바꾸지 않는다"
        "(제목의 'A 다시 앞선 B'는 B가 A를 앞섰다는 뜻이다). 조건('~할 때까지', '~하지 않는 한', 이상·이하)을 빠뜨리거나 바꾸지 않는다('이하로 떨어질 때까지는 하지 않는다'를 '떨어질 때는 하지 않는다'로 쓰면 반대말이 된다). 말의 세기도 그대로 둔다 — '당장 계획 없다'를 '연기'나 '철회'로, '검토'를 '결정'으로 바꾸지 않는다. 제목뿐이고 요약이 없는 기사는 제목에 없는 말을 보태지 않는다('무역장벽 발표 보류'를 '새로운 무역장벽'이라고 하지 않는다). 뜻이 둘로 읽히는 제목이면 그 뉴스는 고르지 않는다. 어디까지 온 일인지도 지킨다 — '서명 주목'·'서명 예고'는 아직 서명하지 않은 것이다('서명했습니다'가 아니라 '서명을 앞두고 있습니다'). 제목과 거장의 문장도 같다.\n"
        "- src: 근거가 된 번호 1~3개. 모두 바로 그 일을 다룬 기사여야 한다. 분위기만 비슷한 기사는 넣지 않는다.\n"
        "- chain: 이 일이 번지는 길 3~4칸, 칸마다 30자 이내의 짧은 문장. 첫 칸은 기사에 적힌 일이고, 그다음은 앞 칸이 부르는 결과를 한 칸씩 잇는다(원인 → 결과를 건너뛰지 않는다). "
        "마지막 칸은 읽는 사람의 살림이나 회사의 이익에 닿아야 한다. 아직 일어나지 않은 일은 '~하기 쉽습니다', '~할 수 있습니다'로 쓴다.\n"
        "- views: 서로 다른 거장 3명(셋이 모두 이 뉴스에 할 말이 없으면 2명). k(계기판 번호), stance(기회 / 지켜봄 / 경계), text\n"
        "- split: 이 뉴스에서 의견이 갈리는 지점 한 문장, 90자 이내 — 두 사람이 서로 다르게 놓은 전제가 무엇인지\n"
        "- easy: 쉽게 말하면 — 이 일이 무엇이고 보통 사람에게 무슨 뜻인지, 어려운 말 없이 한 문장으로 풀어 쓴다(70자 이내). 비유는 뜻이 딱 맞을 때만 쓰고 억지로 만들지 않는다"
        "('추워지니 두꺼운 옷을 파는 가게만 걱정합니다'처럼 앞뒤가 맞지 않는 비유는 없느니만 못하다).\n"
        "[views 고르는 법]\n"
        "· 계기판의 숫자가 이 뉴스를 읽는 데 정말 쓰이는 사람만 고른다. 계기판 하나는 모두 합쳐 한 번만, 한 사람은 모두 합쳐 두 번까지, 한 뉴스에는 한 번만 쓴다.\n"
        "· 나라를 맞춘다. 국내 살림·집값·소비 뉴스에 이름 끝이 (미국)인 계기판을 쓰지 않고, 미국 안의 일에 (한국) 계기판을 쓰지 않는다. 관세·환율·반도체처럼 두 나라가 얽힌 뉴스는 괜찮다.\n"
        "· 결론이 서로 다른 사람을 고른다(한 사람은 기회, 한 사람은 경계처럼). 같은 말을 할 사람 둘을 세우지 않는다. 13명을 다 쓰려고 애쓰지 않는다.\n"
        "[views.text 쓰는 법] 화면에는 'OO이라면'이라는 이름표, 계기판의 이름·숫자, 읽는 법이 이미 적혀 있다. 이름으로 시작하지 않고, 숫자의 뜻이나 그 사람의 원칙을 다시 설명하지 않는다. 2~3문장, 90~170자.\n"
        "· ① 이 뉴스와 그 숫자를 잇는다 — 이 뉴스가 그 숫자를 어느 쪽으로 밀지, 또는 그 숫자 때문에 이 뉴스가 왜 더(덜) 무서운지를 까닭과 함께. ② 그래서 누가 먼저 다치고 누가 버티는지(업종·살림·나라) 짚는다. ③ 그래서 이 사람이라면 무엇을 하거나 하지 않을지로 끝낸다.\n"
        f"· 좋은 글(원두값이 뛴 날, 계기판이 '커피 회사 창고에 남은 원두'일 때): '{GOOD}' "
        "— 시간의 순서, 먼저 다치는 사람, 할 일이 모두 보인다. 짜임만 배우고 이 문장은 쓰지 않는다.\n"
        "· 나쁜 글: '단기 소음보다 기업의 경쟁력을 볼 겁니다.' — 어느 뉴스에나 붙는다. 안전마진, 재귀성, 2차적 사고, 소음, 거꾸로 생각, 바겐헌팅, 10년 뒤, 1년 반 뒤, 현금을 쥐고, 통계적 규칙, 해자, 우량 기업 같은 간판 문구는 쓰지 않는다. 그 말 대신 숫자와 뉴스로 말한다.\n"
        "· 나쁜 글: '유불리를 엄격하게 확인할 듯합니다.', '접근에 신중을 기할 듯합니다.' — 무엇을 볼지 말하지 않아 아무 뜻이 없다. 신중·주목·면밀히·예의주시로 끝내지 말고, 무엇이 어느 만큼 되면 무엇을 할지를 적는다.\n"
        "· 첫 문장을 계기판 숫자 읊기로 시작하지 않는다 — 바로 위에 적혀 있다. 숫자는 까닭을 대는 자리에서 한 번만 쓴다.\n"
        + EASY_WORDS +
        "· stance 는 글의 결론과 맞아야 한다. 계기판 끝의 '숫자만 보면'은 참고일 뿐이고, 이 뉴스를 더하면 달라질 수 있다.\n"
        "· '풀이'는 그 숫자가 어느 쪽을 가리키는지 알려 주는 참고다. 문장을 옮기지 않고 이 뉴스에 맞춰 새로 쓰되, 숫자를 풀이와 거꾸로 읽거나 풀이에 없는 까닭을 숫자의 까닭이라고 지어내지 않는다"
        "(관세 수입이 준 것을 '무역이 줄었다는 증거'라고 하는 식 — 왜 줄었는지는 적혀 있지 않다).\n"
        "· 실제로 한 말이 아니다. '~볼 겁니다', '~따져 볼 듯합니다', '~쪽을 택할 만합니다'처럼 짐작으로 쓰고, 문장 끝을 골고루 섞는다. 따옴표로 인용하지 않는다.\n"
        "· 정치인·정당 이름과 평가는 쓰지 않는다. 정책은 경제에 주는 영향만 말한다.\n"
        "· '사라·팔아라' 같은 매매 지시, 종목 추천, 목표주가는 쓰지 않는다. 회사 이름은 근거 기사나 그 계기판에 있을 때만 쓴다.\n"
        "[wrap] one: 오늘의 뉴스들을 꿰는 한 가지 흐름 한 문장, 90자 이내 — 무엇 때문에 무엇이 어떻게 되는지가 보이게 쓴다('옥석을 가린다', '신중한 기류'처럼 뜻이 흐린 말은 쓰지 않는다). ask: 읽는 사람이 자기 살림이나 투자에 대고 던져 볼 질문 한 문장, 80자 이내(물음표로 끝낸다. '당신'이라고 부르지 않는다).\n"
        "[숫자] 고른 뉴스의 제목·요약, 고른 계기판, 아래 지표에 적힌 숫자만 단위까지 그대로 쓴다. 새 숫자·전망치를 만들거나 계산하지 않고, 달러 금액을 원화나 조·억 단위로 바꾸지 않는다.\n"
        "모두 '했습니다·입니다'로 끝나는 합니다체 한국어로 쓴다('했다·이다'로 쓰지 않는다).\n"
        '출력: {"items": [{"topic": "…", "title": "…", "what": "…", "src": [1, 5], "chain": ["…", "…", "…"], "views": [{"k": "K3", "stance": "지켜봄", "text": "…"}], '
        '"split": "…", "easy": "…"}], "wrap": {"one": "…", "ask": "…"}} JSON 하나만.\n\n'
        + "[계기판]\n" + board_lines(deck or []) + "\n\n" + (f"[지표] {facts}\n\n" if facts else "")
        + (f"[최근에 한 말 — 같은 뜻의 문장을 또 쓰지 않는다]\n{said}\n\n" if said else "") + "[목록]\n" + rows)


def careful_model(g, client) -> str:
    """오늘 한도가 남은 꼼꼼한 모델, 없으면 평소 쓰는 모델."""
    import video_budget as V
    sent = g.day_budget().get("requests") or {}
    free = (m for m in MODELS if m not in g._MODEL_BLOCKED and m not in g._MODEL_SPENT and sent.get(m, 0) < V.DAILY_REQUESTS.get(m, V.OTHER_DAILY))
    return (None if g.GEMINI_MODEL_PIN else next(free, None)) or g._resolve_model(client)


def ask_model(prompt: str, tries: int = 2) -> Any:
    if os.getenv("INV_NO_LLM") == "1":
        return None
    for n in range(tries):
        try:
            import generate_report as g
            from google.genai import types
            client = g._get_client()
            # 꼼꼼한 모델은 생각하는 데도 출력 한도를 쓴다 — 넉넉히 잡아 글이 잘리지 않게
            resp = g._generate(client, careful_model(g, client), types, prompt, max_tokens=24576, patience=PATIENCE, prefer=MODELS)
            raw = json.loads(g._strip_fences(resp.text))
            # 누가 썼는지 함께 넘긴다 — 붐벼서 평소 모델이 쓴 글로 꼼꼼한 모델이 쓴 오늘 글을 덮지 않게(build)
            return {**raw, "by": g.ANSWERED_BY} if isinstance(raw, dict) else raw
        except json.JSONDecodeError:
            print(f"  경제 뉴스 토론 — 응답 JSON 이 깨졌습니다({n + 1}/{tries})", file=sys.stderr)
        except (Exception, SystemExit) as exc:  # noqa: BLE001 — 뉴스 칸이 없어도 페이지는 나간다
            print(f"  경제 뉴스 토론 실패 — {type(exc).__name__}: {str(exc)[:120]}", file=sys.stderr)
            return None
    return None


def fact_prompt(news: list[dict], items: list[dict], facts: str = "") -> str:
    """정리한 글을 근거 기사·계기판과 한 문장씩 맞대어 보게 한다. facts: 글을 쓸 때 함께 준 지표 — 알려 주지 않으면 '근거에 없는 숫자'로 오해한다."""
    body = {x["url"]: x["text"] for x in items}
    rows = []
    for n, it in enumerate(news, 1):
        rows.append(f"[{n}]\n" + "\n".join(f"근거: {x['title']}" + (f" — {body[x['url']]}" if body.get(x["url"]) else "") for x in it["src"])
                    + f"\n제목: {it['title']}\n무슨 일: {it['what']}" + (f"\nchain: {' → '.join(it['chain'])}" if it.get("chain") else "") + "\n"
                    + "\n".join(f"{v['who']}: {v['text']}\n   (이 사람의 계기판 — {v['fact']['name']}: {v['fact']['value']}. {v['fact']['note']} {v['fact']['read']} 풀이: {v['fact'].get('say') or '없음'})" for v in it["views"])
                    + (f"\neasy: {it['easy']}" if it.get("easy") else ""))
    return ("너는 기사 대조를 맡은 편집자다. 뉴스 정리마다 '제목'과 '무슨 일'을 '근거'와 한 문장씩 맞대어 보고 어긋난 곳을 찾아라.\n"
            "- 방향: 누가 앞섰는지, 올랐는지 내렸는지, 늘었는지 줄었는지가 근거와 같은가. 제목의 말 순서에 속지 않는다('A 다시 앞선 B'는 B가 A를 앞섰다는 뜻이다).\n"
            "- 조건: '~할 때까지', '~하지 않는 한', '~이면', 이상·이하·미만·초과가 근거와 같은가('이하로 떨어질 때까지는 개입하지 않는다'를 '이하로 떨어질 때는 개입하지 않는다'로 쓰면 반대말이다). 한 글자까지 맞대어 본다.\n"
            "- 주어: 누가 한 일인지, 한 곳의 일인지 여러 곳의 일인지가 같은가.\n"
            "- 까닭: 근거에 없는 원인과 결과를 이어 붙이지 않았는가. 따로 일어난 두 가지 일을 하나로 묶지 않았는가.\n"
            "- 숫자: 무엇의 숫자인지가 같은가.\n"
            "- 세기: 근거보다 세게 말하지 않았는가('당장 계획 없다'를 '연기·철회'로, '검토'를 '결정'으로, '주장'을 '사실'로 바꾼 것).\n"
            "- 때: 그 일이 어디까지 왔는지를 근거와 정리 글에서 따로따로 읽어 when 에 적는다 — 끝남 / 예정 / 검토 / 말뿐. '서명 주목'·'인하 전망'은 끝난 일이 아니다.\n"
            "어긋난 뉴스는 ok 를 false 로 하고 why 에 무엇이 어떻게 다른지 한 문장으로 적는다. 줄여 쓴 것과 표현만 다른 것은 어긋난 것이 아니다.\n"
            "거장의 문장(id: 문장)은 의견이므로 옳고 그름을 따지지 않는다. 다만 뉴스의 사실을 거꾸로 말하거나 더 세게 바꿔 말하거나 근거에 없는 형편을 사실처럼 덧붙인 문장, "
            "바로 아래 적힌 계기판의 숫자를 거꾸로 읽은 문장(내린 것을 올랐다고, 낮은 자리를 높은 자리라고, 절반이나 되는 것을 '뿐'이라고 하는 식)이나 그 숫자의 까닭을 지어낸 문장('관세 수입이 줄었으니 무역이 준 것'처럼 계기판에 없는 까닭), "
            "이 뉴스가 아니라 어느 뉴스에 붙여도 말이 되는 뻔한 문장, 무엇을 볼지 말하지 않고 '신중'·'주목'·'확인' 같은 말로만 맺은 문장은 bad 에 그 id 를 적는다.\n"
            "chain 은 이 일이 번지는 길이다. 첫 칸이 근거에 없는 일이거나, 원인과 결과의 방향이 거꾸로면(금리가 올라 빚 부담이 준다고 하는 식) bad 에 chain 을 적는다.\n"
            "easy 는 쉽게 풀어 쓴 말이다. 앞뒤가 맞지 않는 비유이거나, 뉴스와 다른 일을 말하거나(이미 따낸 일을 '첫 관문을 통과했다'고 하는 식) 뉴스와 이어지지 않는 엉뚱한 비유면 bad 에 easy 를 적는다.\n"
            + (f"다음 지표는 확인된 값이라 거장의 문장에 나와도 된다: {facts}\n" if facts else "")
            + "뜻은 맞는데 없는 말이나 엉뚱한 낱말, 틀린 글자가 든 거장의 문장은 bad 가 아니라 fix 에 {id: 바로잡은 문장 전체} 로 적는다('높은 번식력'→'높은 수익력'). 낱말만 바꾸고 숫자와 나머지는 그대로 둔다.\n"
            + '출력: {"items": [{"n": 1, "when": {"src": "예정", "text": "예정"}, "ok": true, "why": "", "bad": [], "fix": {}}]} JSON 하나만.\n\n' + "\n\n".join(rows))


# ── 3. 거르기 ────────────────────────────────────────────────────────────
def _wrong(text: str, limit: int, nums: set[str], fact: bool = False) -> str:
    """쓰면 안 되는 까닭. 괜찮으면 빈 문자열. fact: 무슨 일인지 적는 칸 — 기사에 나온 정치인 이름과 발표문 인용은 그대로 둔다."""
    if not text:
        return "빈칸"
    if len(text) > limit:
        return "너무 긺"
    if (extra := {n for n in _nums(text) - nums if not _rounded(n, nums)}):
        return f"근거에 없는 숫자({', '.join(sorted(extra)[:3])})"
    if _TRADE.search(text):
        return "매매 지시"
    if not fact and _POLITICS.search(text):
        return "정치인·정당"
    if not fact and _QUOTED.search(text):
        return "따옴표 인용"
    return ""


def _firm_in(name: str, text: str) -> bool:
    """기사에 그 회사가 나오는가 — 줄여 쓴 이름(한국전력→한전, 현대자동차→현대차, SK하이닉스→하이닉스)도 같은 회사로 본다.
    '한국'·'현대'처럼 이름의 앞부분만 있는 것은 그 회사가 아니다."""
    if name in text:
        return True
    stems = {w[:k] for w in re.findall(r"[가-힣]{2,}", text) for k in (2, 3, 4) if len(w) >= k}
    return any(len(s) >= 3 and name.endswith(s) or not name.startswith(s) and re.match(".*".join(s), name) for s in stems)


def _can_compare(views: list[dict]) -> bool:
    """견줄 만한가 — 둘 이상이고, 결론이 갈리거나 학파가 다르다."""
    return len(views) >= 2 and (len({v["stance"] for v in views}) >= 2 or len({R.BY_ID[v["who"]]["camp"] for v in views}) >= 2)


def drop_wrong(got: dict[str, Any], raw: Any) -> dict[str, Any]:
    """대조에서 기사와 어긋난다고 한 뉴스와 문장을 뺀다. 대조를 못 했으면(답이 없거나 깨짐) 모두 뺀다 — 확인하지 못한 글은 싣지 않는다."""
    if not isinstance(raw, dict) or not isinstance(raw.get("items"), list):
        return {**got, "items": [], "half": [], "dropped": got["dropped"] + [f"기사와 맞대어 보지 못함: {it['title']}" for it in got["items"]]}
    marks = {x["n"]: x for x in raw["items"] if isinstance(x, dict) and isinstance(x.get("n"), int)}
    keep, half, drop = [], [], list(got["dropped"])
    for n, it in enumerate(got["items"] + (got.get("half") or []), 1):
        m = marks.get(n, {})
        when = m["when"] if isinstance(m.get("when"), dict) else {}
        if str(when.get("text")).strip() == "끝남" and str(when.get("src")).strip() in ("예정", "검토", "말뿐"):
            drop.append(f"앞으로 할 일을 끝난 일로 적음: {it['title']}")
            continue
        if m.get("ok") is False:
            drop.append(f"뉴스가 기사와 다름({_clean(m.get('why'))[:80]}): {it['title']}")
            continue
        bad = set(map(str, m["bad"])) if isinstance(m.get("bad"), list) else set()
        if "chain" in bad and it.get("chain"):
            drop.append(f"번지는 길이 어긋남: {it['chain'][0][:50]}")
            it = {**it, "chain": []}
        if "easy" in bad and it.get("easy"):
            drop.append(f"쉽게 풀어 쓴 말이 뉴스와 다름: {it['easy'][:50]}")
            it = {**it, "easy": ""}
        fix = m["fix"] if isinstance(m.get("fix"), dict) else {}
        views = [{**v, "text": _mended(v["text"], fix.get(v["who"]))} for v in it["views"] if v["who"] not in bad]
        drop += [f"대조에서 걸림(거꾸로 말했거나 뻔한 말): {v['who']} {v['text'][:50]}" for v in it["views"] if v["who"] in bad]
        if _can_compare(views):
            keep.append({**it, "views": views})
        else:
            if n <= len(got["items"]):
                drop.append(f"뉴스 견줄 사람 부족: {it['title']}")
            if views:
                half.append({**it, "views": views})
    return {**got, "items": keep, "half": half, "dropped": drop}


def _mended(old: str, new: Any) -> str:
    """검토에서 고쳐 준 문장 — 낱말만 바로잡은 것일 때만 받는다(거의 같은 글이고, 숫자가 그대로다)."""
    t = _plain(_polite(new)) if isinstance(new, str) else ""
    return t if t and alike(t, old) >= .7 and abs(len(t) - len(old)) <= 25 and _nums(t) == _nums(old) and not _wrong(t, 230, _nums(old)) else old


FACT_KEYS = ("id", "name", "value", "note", "read", "again", "line", "at", "src", "same", "say")       # 글과 함께 남기는 계기판 — say 는 다음 대조에 쓴다


def _by_code(f: dict) -> dict[str, Any]:
    """계기판에 코드가 적어 둔 풀이로 세운 사람 한 명."""
    return {"who": f["who"], "stance": f["stance"], "text": f["say"], "basic": True, "fact": {k: f[k] for k in FACT_KEYS}}


def lend(items: list[dict], half: list[dict], deck: list[dict]) -> list[dict]:
    """한 사람만 남은 뉴스 — 같은 주제의 아직 열지 않은 계기판에서, 결론이나 학파가 다른 사람을 한 명 더 세운다."""
    out = list(items)
    for it in half:
        prior = [v for x in out for v in x["views"]]
        used, opened, told = Counter(v["who"] for v in prior), {v["fact"]["same"] for v in prior if v.get("fact")}, {x["url"] for o in out for x in o["src"]}
        views = [v for v in it["views"] if v["fact"]["same"] not in opened and used[v["who"]] < 2]
        if len(out) >= N_ITEMS or not views or it["src"][0]["url"] in told:                 # 다시 쓴 같은 뉴스가 이미 있다
            continue
        here, shut = {v["who"] for v in views}, opened | {v["fact"]["same"] for v in views}
        more = [f for f in deck if it["topic"] in f["topics"] and not _elsewhere(f["name"], f"{it['title']} {it['what']}", it["topic"]) and f["same"] not in shut and f["who"] not in here and used[f["who"]] < 2 and _can_compare(views + [{"who": f["who"], "stance": f["stance"]}])]
        if more:
            f = min(more, key=lambda f: (f["stance"] in {v["stance"] for v in views}, used[f["who"]], f["topics"].index(it["topic"])))
            out.append({**it, "views": views + [_by_code(f)], "split": ""})                 # 갈리는 지점은 빠진 사람 이야기일 수 있다
    return out


def _ref(x: dict) -> dict:
    """페이지·자료에 남길 근거 — 기사 요약문은 남기지 않고 제목과 주소만."""
    return {"kind": x["kind"], "title": x.get("title", ""), "url": x.get("url", ""), "source": x.get("source") or "뉴스", "date": x.get("date", "")}


def alike(a: str, b: str) -> float:
    """두 글이 얼마나 같은가 — 짧은 쪽의 세 글자 조각 가운데 겹치는 비율."""
    g = lambda s: {t[i:i + 3] for t in [re.sub(r"[\s.,·]+", "", s)] for i in range(len(t) - 2)}            # noqa: E731
    x, y = g(a), g(b)
    return len(x & y) / min(len(x), len(y)) if x and y else 0.0


def _again(who: str, text: str, log: list[dict], here: list[str], signs: set[str]) -> str:
    """되풀이인가 — 그 사람이 최근에 한 말, 오늘 앞에서 누가 한 말, 간판 문구."""
    mine = [str(x.get("text", "")) for x in log if x.get("who") == who]
    if any(alike(text, o) > ALIKE for o in mine):
        return "며칠 전에 한 말과 같음"
    if any(alike(text, o) > ALIKE + .1 for o in here):
        return "앞에서 한 말과 같음"
    for m in SIGNS.findall(text):
        if m in signs or any(m in o for o in mine):
            return f"간판 문구('{m}')"
    return ""


def _unsign(who: str, text: str, log: list[dict], signs: set[str]) -> str:
    """또 쓴 간판 문구가 든 문장만 떼어 낸다 — 앞뒤의 멀쩡한 말까지 버리지 않게(2026-12-27: 여섯 뉴스 가운데 셋이 문장 하나 때문에 사라졌다).
    남는 글이 60자가 안 되면 그대로 두어 거르기에 맡긴다."""
    mine = [str(x.get("text", "")) for x in log if x.get("who") == who]
    parts = re.split(r"(?<=[다요죠]\.)\s+", text)
    keep = [p for p in parts if not any(m in signs or any(m in o for o in mine) for m in SIGNS.findall(p))]
    left = " ".join(keep)
    return left if len(keep) < len(parts) and len(left) >= 60 else text


_ABROAD = re.compile(r"미국|美|연준|뉴욕|월가|트럼프|나스닥|중국|中|일본|日|유럽|세계|글로벌|중동|이란|러시아|국제|해외|수출|수입(?!차)|관세|환율|달러|무역|통상|공급망|반도체|유가|원유|원자재|빅테크|\b(?:US|U\.S\.|Fed|EU|AI|S&P)\b|인공지능", re.I)
_LOCAL = re.compile(r"한국|국내|서울|수도권|한은|코스피|코스닥|원화|원/달러|우리나라|韓")


def _elsewhere(name: str, said: str, topic: str) -> bool:
    """다른 나라 계기판인가 — 국내 집값·소비 뉴스에 '대출 문턱을 높인 은행(미국)'을 대면 아무 말이나 붙인 글이 된다(2026-12-27).
    관세·환율·반도체처럼 두 나라가 얽힌 뉴스는 막지 않는다."""
    if "(미국)" in name:
        return not _ABROAD.search(said)
    return "(한국)" in name and topic in ("경기·고용", "부동산·가계", "정책·재정") and "미국" in said and not _LOCAL.search(said)


def _unrecite(line: str, f: dict, said: set[str]) -> str:
    """첫 문장이 바로 위에 적힌 계기판을 다시 읽은 것뿐이면 뗀다(said: 뉴스에 나온 낱말 — 그 숫자를 뉴스와 이은 문장은 그대로 둔다).
    남는 글이 두 문장 70자를 넘고, 앞 문장을 가리키는 말로 시작하지 않을 때만."""
    parts = re.split(r"(?<=[다요죠]\.)\s+", line)
    first, rest = parts[0], " ".join(parts[1:])
    if len(parts) < 3 or len(rest) < 70 or re.match(r"(?:이|그|이런|이러한|이처럼|그런|그래서|따라서|하지만|그런데|그러나|다만|반면|이에|여기에|또한?|게다가)[\s,]", rest):
        return line
    name, shown = _words(f["name"]), _nums(f["value"])
    same = sum(w[:2] in first for w in name) / max(len(name), 1)
    linked = {w for w in _words(first) & said if not any(w[:2] == n[:2] for n in name)}
    return rest if shown and shown <= _nums(first) and (same >= .6 or len(shown) >= 2) and not linked else line


def _only(line: str, value: str) -> bool:
    """셋에 하나가 넘는 것을 '뿐'이라고 했나 — '한국 125곳 가운데 59곳'을 '59곳뿐'으로 읽으면 뜻이 거꾸로 선다."""
    m = re.search(r"(\d+)곳 가운데 (\d+)곳", value)
    return bool(m) and int(m[2]) >= int(m[1]) * .35 and bool(re.search(rf"{m[2]}곳(?:뿐|밖에|에 불과)", line))


def _chain(raw: Any, nums: set[str], said: set[str]) -> list[str]:
    """번지는 길 — 세 칸이 안 되거나 첫 칸이 뉴스와 겹치지 않으면 싣지 않는다."""
    out = []
    for t in raw if isinstance(raw, list) else []:
        t = _plain(_polite(re.sub(r"^\s*(?:\d+[.)]|[①-⑥→·-])\s*", "", str(t or "")))).rstrip(".")
        if _wrong(t, 48, nums):
            break
        out.append(t)
    return out[:4] if len(out) >= 3 and said & _words(out[0]) else []


def validate(raw: Any, items: list[dict], facts: str = "", companies: set[str] | None = None, have: list[dict] | None = None,
             deck: list[dict] | None = None, log: list[dict] | None = None) -> dict[str, Any]:
    """근거가 확인되는 것만 남긴다. {"items": [...], "half": [한 사람만 남은 뉴스], "wrap": {...}, "dropped": ["까닭: 문장", …]}

    companies: 상장사 이름들. 근거 기사에 없는 회사를 예로 들면 종목 추천처럼 읽히고 지어낸 사례일 수 있어 버린다.
    have: 이미 쓴 뉴스 — 같은 기사를 또 쓰거나 한 사람이 세 번 나오지 않게 함께 센다.
    deck: 물음에 준 계기판(번호 순). log: 최근에 실은 거장의 말 — 되풀이하면 버린다.
    """
    out: list[dict] = []
    half: list[dict] = []
    drop: list[str] = []
    deck, log = deck or [], log or []
    base = _nums(facts) | {"1", "2", "3", "10"}         # 지표와, 원칙을 말할 때 쓰는 작은 수(두 배·10년)
    firms = {c for c in companies or () if len(c) >= 3}
    prior = [v for it in have or [] for v in it["views"]]
    used, opened, texts = Counter(v["who"] for v in prior), {v["fact"]["same"] for v in prior if v.get("fact")}, [v["text"] for v in prior]
    signs = {m for t in texts for m in SIGNS.findall(t)}
    cited, allnums = {x["url"] for it in have or [] for x in it["src"]}, set(base)

    def toss(why: str, text: str) -> None:
        drop.append(f"{why}: {text[:60]}")
    for it in (raw.get("items") if isinstance(raw, dict) else None) or []:
        if not isinstance(it, dict):
            continue
        try:
            src = list(dict.fromkeys(int(i) for i in it.get("src") or []))
        except (TypeError, ValueError):
            src = []
        title, what, topic = _clean(it.get("title")), _polite(it.get("what")), _clean(it.get("topic"))
        said = _words(f"{title} {what}")
        # 한국어 기사는 이 뉴스와 겹치는 말이 있을 때만 근거로 남긴다(영어 기사는 겹치는 말이 없는 것이 정상이다)
        cited_all = [items[i - 1] for i in src if 1 <= i <= len(items)][:4]
        src, lead = [], set()
        for x in cited_all:
            if re.search(r"[가-힣]", x["title"]):
                w = _words(x["title"])
                if not said & _words(f"{x['title']} {x['text']}") or lead and not lead & w:         # 제목끼리도 겹치는 말이 없으면 따로 일어난 일이다
                    continue
                lead |= w
            src.append(x)
        text, found = _evidence(src)
        nums = base | found
        title, what = _keep_until(title, text), _keep_until(what, text)
        why = ("근거 없음" if not src else "분류 밖" if topic not in TOPICS else "같은 기사를 또 씀" if src[0]["url"] in cited
               else _wrong(title, 60, nums, True) or _wrong(what, 170, nums, True))
        if why.startswith("근거에 없는 숫자") and not _wrong(f"{title} {what}", 999, base | _evidence(cited_all)[1], True):
            why = "따로 일어난 일을 한 뉴스로 묶음"
        # 영어 기사만 근거면 한국어 요약과 겹치는 낱말이 없는 것이 정상이다 — 숫자 검사만 한다
        if not why and re.search(r"[가-힣]", text):
            why = ("근거 기사와 겹치지 않음" if len(said & _words(text)) < 2
                   else "이상·이하가 기사와 거꾸로" if _flipped(f"{title} {what}", text)
                   else "앞으로 할 일을 끝난 일로 적음" if _done_early(title, text) or _done_early(what, text)
                   else "기사에 없는 회사" if any(c in f"{title} {what}" and not _firm_in(c, text) for c in firms) else "")
        if why:
            toss(f"뉴스 {why}", title)
            continue
        chain = [_keep_until(t, text) for t in _chain(it.get("chain"), nums, said | _words(text))]
        chain = [] if chain and _done_early(chain[0], text) else chain
        views, here = [], set()
        for v in it.get("views") or []:
            if not isinstance(v, dict):
                continue
            k = re.sub(r"\D", "", str(v.get("k") or ""))
            f = deck[int(k) - 1] if k and 1 <= int(k) <= len(deck) else None
            who, stance = f["who"] if f else "", _clean(v.get("stance"))
            line = _polite(v.get("text"))
            if who:          # 이름표 뒤에 붙으므로 이름으로 시작하면 떼어 낸다
                line = re.sub(rf"^(?:{re.escape(R.BY_ID[who]['short'])}(?:이라면|라면|은|는|이|가)?|이라면|라면)[,\s]+", "", line)
            card = f"{f['name']} {f['value']} {f['note']} {f['read']} {f['again']}" if f else ""
            line = _keep_until(_fix_name(_tight(_plain(line)), f"{text} {card}"), text)
            line = _unrecite(_unsign(who, line, log, signs), f, said) if who else line
            why = ("없는 계기판" if not f else "다른 나라 계기판" if _elsewhere(f["name"], f"{title} {what}", topic) else "같은 뉴스에 두 번" if who in here else "세 번 넘게 나옴" if used[who] + (who in here) >= 2
                   else "같은 계기판을 또 엶" if f["same"] in opened else "태도 표시" if stance not in STANCES else _wrong(line, 210, nums | _nums(card))
                   or ("너무 짧음" if len(line) < 45 else "계기판을 거꾸로 읽음" if _only(line, f["value"]) else "") or ("기사에 없는 회사" if any(c in line and not _firm_in(c, f"{text} {card}") for c in firms) else "")
                   or ("계기판 설명을 되풀이" if alike(line, card) > .6 else "예문을 베낌" if alike(line, GOOD) > .35 else "풀이를 베낌" if alike(line, f["say"]) > .6 else "")
                   or _again(who, line, log, texts, signs))
            if why:
                toss(why, f"{who} {line}")
            else:
                here.add(who)
                opened.add(f["same"])
                texts.append(line)
                signs |= set(SIGNS.findall(line))
                views.append({"who": who, "stance": stance, "text": line, "fact": {k: f[k] for k in FACT_KEYS}})
        views = views[:3]
        full = _can_compare(views)
        if not full:
            toss("뉴스 견줄 사람 부족", title)
            opened -= {v["fact"]["same"] for v in views}              # 아직 실은 것이 아니다 — 다른 뉴스에서 쓸 수 있게 돌려놓는다
            texts = [t for t in texts if t not in {v["text"] for v in views}]
            if not views:
                continue
        else:
            used.update(v["who"] for v in views)
            cited.add(src[0]["url"])
        allnums |= found | {n for v in views for n in _nums(f"{v['fact']['value']} {v['fact']['note']}")}
        near = " ".join([text, *(f"{v['fact']['name']} {v['fact']['note']} {v['text']}" for v in views)])
        split, easy = (_keep_until(_fix_name(_plain(t), near), text) for t in (_polite(it.get("split")), _clean(it.get("easy"))))
        (out if full else half).append({"topic": topic, "title": _plain(title), "what": _plain(what), "src": [_ref(x) for x in src], "chain": chain, "views": views,
                    "split": "" if _wrong(split, 130, allnums) else split, "easy": "" if _wrong(easy, 100, nums) else easy})
    wrap = raw.get("wrap") if isinstance(raw, dict) and isinstance(raw.get("wrap"), dict) else {}
    wrap = {k: t for k in ("one", "ask") if not _wrong(t := _plain(_polite(wrap.get(k))), 130, allnums) and (k != "ask" or t.endswith("?"))}
    return {"items": out[:N_ITEMS], "half": half, "wrap": wrap, "dropped": drop}


def more_note(got: dict[str, Any], deck: list[dict] | None = None) -> str:
    """뉴스가 모자랄 때 덧붙일 말 — 쓴 것은 두고 모자란 것만, 버린 까닭을 알려 준다."""
    opened = {v["fact"]["same"] for it in got["items"] for v in it["views"] if v.get("fact")}
    shut = ", ".join(f"K{i}" for i, f in enumerate(deck or [], 1) if f["same"] in opened)
    k = N_ITEMS - len(got["items"])
    return ("\n\n[이번에 쓸 것] " + (f"아래 뉴스는 이미 썼다. 이것들과 다른 일을 다룬 뉴스 {k}개만 더 쓴다.\n"
                              + "\n".join(f"- 이미 씀: {it['title']}" for it in got["items"]) if got["items"] else f"앞선 답은 쓸 수 없었다. 뉴스 {k}개를 다시 쓴다.")
            + (f"\n- 이미 연 계기판(또 쓰지 않는다): {shut}" if shut else "")
            + "".join(f"\n- 앞선 답에서 버린 까닭: {x}" for x in got["dropped"][:8])
            + ("\n- '견줄 사람 부족'으로 버린 뉴스는 서로 다른 세 사람을 새로 세워 다시 써도 된다." if any("견줄 사람 부족" in x for x in got["dropped"][:8]) else ""))


def by_board(signals: dict[str, dict], deck: list[dict]) -> list[dict]:
    """모델 없이 — 거시 요약의 분야마다, 그 주제의 계기판을 가진 거장 셋의 계산과 읽는 법을 붙인다. 태도와 학파가 다른 사람부터."""
    out: list[dict] = []
    opened: set[str] = set()
    used: Counter = Counter()
    for key, (topic, easy) in SIGNAL_TOPIC.items():
        s = signals.get(key)
        if not s or not s.get("src"):
            continue
        views: list[dict] = []
        for _ in range(3):
            left = [f for f in deck if topic in f["topics"] and f["same"] not in opened and used[f["who"]] < 1 and all(f["who"] != v["who"] for v in views)]
            if not left:
                break
            f = min(left, key=lambda f: (sum(f["stance"] == v["stance"] for v in views), sum(R.BY_ID[f["who"]]["camp"] == R.BY_ID[v["who"]]["camp"] for v in views), f["topics"].index(topic)))
            opened.add(f["same"])
            used[f["who"]] += 1
            views.append(_by_code(f))
        if len(views) >= 2:
            out.append({"topic": topic, "title": f"{topic} — 최근 뉴스 요약", "what": s["text"], "src": [_ref({"kind": "news", **x}) for x in s["src"]], "chain": [], "views": views, "split": "", "easy": easy})
    return out


def said_in(news: dict[str, Any] | None) -> list[dict]:
    """그 글에 실은 거장의 말 — 기록 한 줄씩."""
    return [{"at": news.get("at", ""), "who": v.get("who"), "topic": it.get("topic", ""), "fact": (v.get("fact") or {}).get("id", ""), "text": v.get("text", "")}
            for it in (news or {}).get("items") or [] if isinstance(it, dict) for v in it.get("views") or [] if isinstance(v, dict)]


def with_log(news: dict[str, Any], log: list[dict]) -> dict[str, Any]:
    """오늘 실은 말을 기록에 더한다 — 다음 실행이 같은 계기판과 같은 문장을 피한다."""
    return {**news, "log": (log + said_in(news))[-KEEP_LOG:]}


def build(today: dt.date, reports: list[dict] | None = None, macro: dict | None = None, prev: dict | None = None,
          companies: set[str] | None = None, now: dt.datetime | None = None, collect_fn=collect, ask=ask_model, board: list[dict] | None = None) -> dict[str, Any]:
    """오늘의 뉴스 칸. 새로 만들지 못하면 오늘 만든 것(prev)을 그대로 두고, 그것도 없으면 계기판의 계산만으로 만든다.
    board: 거장마다의 계기판(econ_facts.build) — 비어 있으면 모델에게 묻지 않는다."""
    macro = macro or {}
    items, stat = collect_fn(today, reports)
    f = macro.get("facts") or {}
    facts = " · ".join(t for t in (f"미 10년물 금리 {f['y10']:.2f}%" if f.get("y10") is not None else "",
                                   f"원/달러 {f['usdkrw']:,.0f}원" if f.get("usdkrw") is not None else "",
                                   f"한국 기준금리 {f['kr']['base']:.2f}%" if (f.get("kr") or {}).get("base") is not None else "") if t)
    if facts and f.get("date"):
        facts += f" ({f['date'][5:].replace('-', '/')} 기준)"
    log = [x for x in (prev or {}).get("log") or said_in(prev) if isinstance(x, dict) and x.get("who") in R.BY_ID]
    deck = F.menu(board or [], log)
    got: dict[str, Any] = {"items": [], "half": [], "wrap": {}, "dropped": []}
    careful = True                                  # 모두 꼼꼼한 모델이 썼는가
    prompt = prompt_for(items, facts, deck, log)
    for turn in range(2):                           # 모자라면 한 번만 더 — 쓴 것은 두고 모자란 뉴스만
        if stat["news"] < 5 or len(deck) < 8 or len(got["items"]) >= N_ITEMS or (raw := ask(prompt + (more_note(got, deck) if turn else ""))) is None:
            break
        careful = careful and isinstance(raw, dict) and raw.get("by", MODELS[0]) in MODELS
        new = validate(raw, items, facts, companies, got["items"], deck, log)
        if new["items"] or new["half"]:             # 쓴 글을 근거 기사와 한 번 더 맞대어 본다
            new = drop_wrong(new, ask(fact_prompt(new["items"] + new["half"], items, facts)))
        got = {"items": (got["items"] + new["items"])[:N_ITEMS], "half": got["half"] + new["half"], "wrap": got["wrap"] or new["wrap"], "dropped": got["dropped"] + new["dropped"]}
    n_ai, got["items"] = len(got["items"]), lend(got["items"], got["half"], deck)
    lent = f"({len(got['items']) - n_ai}개는 계기판으로 한 사람을 더 세움)" if len(got["items"]) > n_ai else ""
    stamp = (now or dt.datetime.now(KST)).astimezone(KST)
    out = {"v": VERSION, "date": stamp.date().isoformat(), "at": stamp.strftime("%Y-%m-%d %H:%M KST"), "stat": stat}
    print(f"  경제 뉴스 토론 — 기사 {stat['news']}건 · 리포트 {stat['reports']}건 · 계기판 {len(deck)}/{len(board or [])}개 → 뉴스 {len(got['items'])}개{lent} · "
          f"거장 {len({v['who'] for it in got['items'] for v in it['views']})}명 · 버린 문장 {len(got['dropped'])}개")
    for line in got["dropped"][:12]:
        print(f"    · {line}")
    today_has = prev if prev and prev.get("items") and prev.get("date") == out["date"] else None
    if len(got["items"]) >= 2:
        fresh = {**out, "mode": "ai", "careful": careful, "items": got["items"], "wrap": got["wrap"]}
        # 저녁에 구글이 붐벼 덜 채웠거나 평소 모델이 쓴 글이면, 오늘 이미 만든 더 나은 글을 덮지 않는다
        if today_has and today_has.get("mode") == "ai" and today_has.get("v") == VERSION and (len(got["items"]) < len(today_has["items"]) or today_has.get("careful", True) > careful):
            print(f"  경제 뉴스 토론 — 새 글(뉴스 {len(got['items'])}개{'' if careful else ' · 평소 모델'})이 {today_has.get('at')} 글보다 낫지 않아 그대로 둡니다")
            return today_has
        return with_log(fresh, log)
    if today_has:
        return today_has
    basic = by_board(macro.get("signals") or {}, deck)
    return with_log({**out, "mode": "rule", "items": basic, "wrap": {}}, log) if basic else {}


# ── 4. 화면 ──────────────────────────────────────────────────────────────
def _if(name: str) -> str:
    """'버핏이라면' · '소로스라면' — 받침이 있으면 '이라면'."""
    ch = (name or " ")[-1]
    return name + ("이라면" if "가" <= ch <= "힣" and (ord(ch) - 0xAC00) % 28 else "라면")


def _source(name: Any) -> str:
    """'ABC News - Breaking News, Latest News and Videos' → 'ABC News'."""
    name = re.split(r"\s[-–|]\s", _clean(name))[0]
    return name if len(name) <= 24 else name[:23] + "…"


def _when(at: str) -> str:
    """'2026-12-23 09:20 KST' → '12월 23일 09:20'."""
    m = re.match(r"\d{4}-(\d\d)-(\d\d) (\d\d:\d\d)", at or "")
    return f"{int(m[1])}월 {int(m[2])}일 {m[3]}" if m else _clean(at)


def _links(src: list[dict]) -> str:
    """근거 기사 — 읽는 사람이 바로 견주어 볼 수 있게 기사 제목을 그대로 보여 준다."""
    out = []
    for x in src:
        day, title = str(x.get("date", ""))[5:].replace("-", "/"), _clean(x.get("title"))
        title = E(title if len(title) <= 90 else title[:89] + "…")
        if x.get("kind") == "report" and re.fullmatch(r"\.\./news/[^\"'<>]+\.html", x.get("url", "")):
            out.append(f'<li><a class="own" href="{E(x["url"])}">{title}</a> <small>우리 리포트 {E(day)}</small></li>')
        elif str(x.get("url", "")).startswith("https://"):
            out.append(f'<li><a href="{E(x["url"])}" target="_blank" rel="noopener">{title}</a> <small>{E(_source(x["source"]))} {E(day)}</small></li>')
    return "".join(out)


def spark(v: list[float]) -> str:
    """계기판 옆의 작은 선 그림 — 최근 3년쯤의 흐름과 지금 자리(점). 값은 옆에 글자로 있으므로 그림은 읽어 주지 않는다."""
    if len(v) < 3:
        return ""
    lo, hi, w, h = min(v), max(v), 92, 30
    x = lambda i: 3 + i / (len(v) - 1) * (w - 8)                                       # noqa: E731
    y = lambda a: h / 2 if hi == lo else 4 + (hi - a) / (hi - lo) * (h - 8)            # noqa: E731
    path = "M" + "L".join(f"{x(i):.1f} {y(a):.1f}" for i, a in enumerate(v))
    return (f'<svg class="nt-spark" viewBox="0 0 {w} {h}" width="{w}" height="{h}" aria-hidden="true"><path d="{path}" fill="none" stroke="var(--c)" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"/>'
            f'<circle cx="{x(len(v) - 1):.1f}" cy="{y(v[-1]):.1f}" r="2.8" fill="var(--c)"/></svg>')


def _gauge(f: dict | None) -> str:
    """계기판 — 무엇을 재나, 지금 값, 견줄 숫자, 이 사람이 읽는 법."""
    if not f:
        return ""
    at = f' <small>{E(f["at"])}</small>' if f.get("at") else ""
    value = " · ".join(p.replace(" ", "\u00a0") if len(p) <= 16 else p for p in str(f["value"]).split(" · "))           # '금'과 '-15%' 가 줄 끝에서 갈라지지 않게
    return (f'<div class="nt-g"><p class="nt-gn">{E(f["name"])}</p><p class="nt-gv"><b>{E(value)}</b>{spark(f.get("line") or [])}</p>'
            f'<p class="nt-gt">{E(f["note"])}{at}</p><p class="nt-gr">{E(f["read"])}</p></div>')


def render(news: dict | None, avatar) -> str:
    """'오늘의 토론' 첫 부분. avatar(투자자, 크기) 는 investors._avatar."""
    if not news or not news.get("items"):
        return ""
    cards = []
    for it in news["items"]:
        rows = "".join(
            f'<li style="--c:{R.CAMPS[R.BY_ID[v["who"]]["camp"]][1]}">{avatar(R.BY_ID[v["who"]], "sm")}<div>'
            f'<p class="nt-who"><b>{E(_if(R.BY_ID[v["who"]]["short"]))}</b><span class="nt-st {STANCES[v["stance"]]}">{E(v["stance"])}</span></p>'
            f'{_gauge(v.get("fact"))}<p>{E(v["text"])}</p>'
            + (f'<p class="nt-again"><b>다시 볼 때</b> {E(v["fact"]["again"])}</p>' if (v.get("fact") or {}).get("again") else "") + "</div></li>" for v in it["views"])
        way = "".join(f"<li>{E(t)}</li>" for t in it.get("chain") or [])
        cards.append(
            f'<li class="nt-item"><p class="nt-topic">{E(it["topic"])}</p><h4>{E(it["title"])}</h4><p class="nt-what">{E(it["what"])}</p>'
            + (f'<div class="nt-way"><h5>이 일이 번지는 길 <small>첫 칸은 기사, 다음 칸부터는 풀이</small></h5><ol>{way}</ol></div>' if way else "")
            + f'<ul class="nt-views">{rows}</ul>'
            + (f'<p class="nt-split"><b>갈리는 지점</b> {E(it["split"])}</p>' if it.get("split") else "")
            + (f'<p class="nt-easy"><b>💡 쉽게 말하면</b> {E(it["easy"])}</p>' if it.get("easy") else "")
            + f'<div class="nt-src"><b>근거 기사</b><ul>{_links(it["src"])}</ul></div></li>')
    wrap = news.get("wrap") or {}
    sums = "".join(f"<li><b>{label}</b> {E(wrap[k])}</li>" for k, label in (("one", "오늘을 한 줄로"), ("ask", "스스로 물어볼 것")) if wrap.get(k))
    how = ("최근 이틀의 경제 뉴스에서 주제가 다른 소식을 골랐습니다. 거장마다 실제로 볼 만한 숫자는 공개 자료와 우리가 모은 회사 장부로 계산했고, 그 숫자로 뉴스를 어떻게 읽을지는 알려진 투자 원칙에 비추어 AI가 썼습니다."
           if news.get("mode") == "ai" else
           "오늘은 AI 정리를 쓰지 못해, 최근 뉴스 요약에 거장마다 볼 만한 숫자와 읽는 법을 붙였습니다.")
    return (f'<div class="nt" id="talk-news"><h3 class="talk-h">📰 오늘의 경제 뉴스, 거장이라면</h3>'
            f'<p class="comic-note">{how} <b>실제 인물의 의견이 아닙니다.</b> {E(_when(news["at"]))} 기준.</p>'
            f'<ol class="nt-list">{"".join(cards)}</ol>'
            + (f'<div class="nt-wrap"><ul class="nt-sum">{sums}</ul></div>' if sums else "") + "</div>")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--probe"]:
        got_items, got_stat = collect(dt.datetime.now(KST).date())
        print(got_stat)
        for i, x in enumerate(got_items, 1):
            print(f"{i:3}. {x['date'][5:]} 매체{x['n']} [{x['source']}] {x['title']}")
    else:
        print(__doc__)
