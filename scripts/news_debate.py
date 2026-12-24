"""오늘의 경제 뉴스를 투자 거장 13명의 원칙으로 읽는다 — '오늘의 토론' 첫 부분(2026-12-23 사용자 요청:
'주식 말고도 매일 현재 경제 뉴스를 기반으로 투자 거장들의 생각도 정리해 달라').

흐름
  1. 모으기 — 구글 뉴스와 언론사 열 곳의 경제 피드(RSS)에서 최근 이틀의 기사를 받아, 같은 일을 다룬 기사를 묶고
     여러 매체가 다룬 순으로 고른다. 이 사이트의 최근 리포트 요약도 더한다. 몇 곳이 막혀도 나머지로 이어진다.
  2. 정리 — Gemini(한도 소진 시 NVIDIA)가 서로 다른 주제 네 개를 고르고, 뉴스마다 학파가 다른 거장 서너 명이
     '원칙대로라면' 어떻게 볼지를 쓴다. 13명이 모두 한 번은 나온다.
  3. 거르기 — 근거 기사에 없는 숫자, 근거 기사와 겹치는 말이 없는 요약, 매매 지시, 정치인 평가, 따옴표 인용이 든 문장은 버린다.
     남은 글은 근거 기사와 한 문장씩 맞대어 보게 해, 방향·주어·까닭이 다른 뉴스를 뺀다. 모자란 뉴스는 한 번만 더 쓴다.
     모델을 못 쓰거나 남는 것이 적으면 거시 요약(macro.signals)에 거장의 원칙을 적은 기본 문장으로 바꾼다.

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

import investor_rules as R

KST = dt.timezone(dt.timedelta(hours=9))
E = html.escape
N_ITEMS = 4                 # 하루에 다룰 뉴스 수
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
# 뉴스처럼 보여도 하루의 경제를 말해 주지 않는 것 — 홍보·행사·인사 기사와 정당끼리의 공방
_FILLER = re.compile(r"시상식|공모전|업무\s?협약|\bMOU\b|이벤트|할인|사은|기부|봉사|사회공헌|기념\s?행사|캠페인|출시|선보여|부고|\[인사\]|\[게시판\]|\[포토|\[경제스냅\]|"
                     r"국민의힘|민주당|혁신당|개혁신당|탄핵|대선|총선|지방선거|오늘의\s?(?:운세|증시 일정)|모집|채용\s?설명회|잔여\s?용지|how to|quiz|\bdeals?\b.{0,12}\bchristmas\b", re.I)
MAX_REPORTS = 14
# 하루 몇 번뿐인 일이라 더 꼼꼼한 모델에게 먼저 맡긴다(하루 20회 — 영상 분석은 500회짜리 Lite 를 쓴다). 막히면 Lite → NVIDIA.
# 2026-12-23: Lite 가 '한국 다시 앞선 일본… 1인당 GDP 6달러 차로 역전'을 '한국이 일본을 앞섰다'로 거꾸로 옮겼다.
MODELS = ("gemini-3.8-flash", "gemini-3.6-flash")
# 답을 기다리는 시간(초). 한산할 때는 20초 안팎이면 온다. 붐빌 때 5분씩 기다리다 끝내 못 받느니 평소 모델에게 묻는다(2026-12-23 저녁)
PATIENCE = 100
TOPICS = ("금리·물가", "환율·금융", "경기·고용", "통상·관세", "에너지·원자재", "AI·반도체", "부동산·가계", "산업·기업", "정책·재정")
STANCES = {"기회": "good", "지켜봄": "mid", "경계": "bad"}
STANCE_LABEL = {"기회": "기회로 볼 사람", "지켜봄": "지켜볼 사람", "경계": "조심할 사람"}

# 거장이 경제 뉴스를 읽는 눈 — 책·서한·인터뷰로 알려진 원칙을 한 줄로. (모델에 줄 설명, 자리가 비었을 때의 기본 문장)
LENS: dict[str, tuple[str, str]] = {
    "graham": ("시장은 변덕스러운 동업자(미스터 마켓)일 뿐. 채권 금리와 주식의 이익수익률을 견주고 안전마진부터 본다",
               "뉴스는 시장의 오늘 기분일 뿐이라며, 채권보다 더 벌어 줄 만큼 싼지부터 다시 계산할 겁니다."),
    "buffett": ("경기·금리 예측에 돈을 걸지 않는다. 물가가 올라도 값을 올려 받을 수 있는 사업인지, 남들이 겁낼 때 값이 싸졌는지 본다",
                "경기를 맞히려 하기보다, 어떤 뉴스가 나와도 손님이 계속 찾을 사업인지를 물을 겁니다."),
    "munger": ("거꾸로 생각한다. 유인(인센티브)이 누구에게 있는지, 어떻게 하면 망하는지부터 따진다",
               "거꾸로 생각해서, 이 뉴스에 흥분했다가 크게 잃는 길부터 피하려 할 겁니다."),
    "lynch": ("거시 전망에 시간을 쓰지 않는다. 가게에 손님이 느는지 같은 생활 속 변화와 회사의 이익을 본다",
              "경제 전망보다 동네 가게에 손님이 느는지, 회사 이익이 크는지를 먼저 살필 겁니다."),
    "fisher": ("한 분기 뉴스보다 10년 뒤를 본다. 연구개발과 경영진이 성장을 이어 갈지 본다",
               "당장의 뉴스보다 10년 뒤에도 성장할 준비를 하는 회사인지에 관심을 둘 겁니다."),
    "klarman": ("잃지 않는 것이 먼저. 급하게 팔리는 자산이 나올 때까지 현금을 들고 기다린다",
                "서두르지 않고 현금을 든 채, 누군가 급하게 팔아야 하는 순간을 기다릴 겁니다."),
    "marks": ("시장 심리의 온도와 사이클의 위치를 본다. 모두가 아는 이야기가 가격에 이미 담겼는지 한 번 더 생각한다(2차적 사고)",
              "한 번 더 생각해서, 이 소식이 가격에 이미 얼마나 담겼는지를 먼저 따질 겁니다."),
    "templeton": ("비관이 극에 달한 곳을 전 세계에서 찾는다. '이번엔 다르다'는 말을 경계한다",
                  "모두가 같은 걱정을 하는 곳에서, 지나치게 싸진 것이 있는지 찾아볼 겁니다."),
    "dalio": ("성장과 물가가 예상보다 오르고 내리는 네 가지 날씨로 본다. 빚의 순환과 나라 사이의 힘을 살피고 나눠 담는다",
              "성장과 물가가 어느 쪽으로 가도 버티도록 잘 나눠 담았는지부터 점검할 겁니다."),
    "soros": ("사람들의 믿음이 현실을 바꾸고, 바뀐 현실이 다시 믿음을 바꾼다(재귀성). 정책과 통화의 불균형을 본다",
              "사람들이 이 소식을 믿고 움직이면 그 움직임이 다시 현실을 바꾼다는 점에 주목할 겁니다."),
    "druckenmiller": ("중앙은행이 푸는 돈(유동성)이 늘어나는지 줄어드는지, 지금이 아니라 1년 반 뒤를 본다",
                      "돈이 풀리는 쪽인지 마르는 쪽인지, 그 방향이 바뀌는 순간을 찾으려 할 겁니다."),
    "simons": ("이야기는 쓰지 않는다. 뉴스가 나온 뒤 가격과 거래에 반복해서 나타나는 규칙만 센다",
               "제목은 읽지 않고, 비슷한 소식 뒤에 가격이 어떻게 움직였는지 숫자만 셀 겁니다."),
    "bogle": ("뉴스는 소음이다. 비용을 낮추고 시장 전체를 오래 들고 간다",
              "뉴스마다 사고팔면 비용만 는다며, 시장 전체를 산 채로 그대로 두자고 할 겁니다."),
}
# 모델을 못 쓴 날 — 거시 요약(macro.signals)의 네 분야마다 어울리는 거장의 기본 문장. 13명이 모두 한 번은 나온다
FALLBACK: dict[str, tuple[str, str, tuple[tuple[str, str, str], ...]]] = {
    "rates": ("금리·물가", "예금 이자가 오르면 주식은 그보다 더 벌어야 살 만해진다는 이야기예요.", (
        ("graham", "지켜봄", "국채 금리와 주식의 이익수익률을 견줄 겁니다. 금리가 높을수록 주식은 더 싸야 살 만하다고 봅니다."),
        ("druckenmiller", "경계", "중앙은행이 푸는 돈이 늘어나는지 줄어드는지부터 보고, 마르는 쪽이면 크게 걸지 않을 겁니다."),
        ("buffett", "지켜봄", "금리를 예측하는 대신, 물가가 올라도 값을 올려 받을 수 있는 사업인지 물을 겁니다."))),
    "ai": ("AI·반도체", "기대가 크면 작은 실망에도 크게 흔들릴 수 있다는 이야기예요.", (
        ("marks", "경계", "모두가 한쪽을 확신할 때 위험이 커진다고 보고, 기대가 가격에 얼마나 담겼는지 따질 겁니다."),
        ("soros", "지켜봄", "기대가 주가를 올리고 오른 주가가 다시 투자를 부르는 고리가 이어지는지 끊기는지를 볼 겁니다."),
        ("fisher", "기회", "분기 실적의 출렁임보다 연구개발이 10년 뒤 매출로 이어질 회사인지를 볼 겁니다."),
        ("simons", "지켜봄", "이야기는 빼고, 가격과 거래에 남은 규칙만 셀 겁니다."))),
    "growth": ("경기·고용", "경기가 식을 때는 기다릴 여유가 있는 사람이 유리하다는 이야기예요.", (
        ("templeton", "기회", "비관이 지나쳐 좋은 회사까지 헐값이 된 곳이 있는지 전 세계에서 찾아볼 겁니다."),
        ("lynch", "지켜봄", "경기 전망에 매달리기보다 가게에 손님이 느는지, 회사 이익이 크는지를 먼저 볼 겁니다."),
        ("klarman", "경계", "현금을 넉넉히 들고 기다리다가, 남들이 급하게 팔 때만 움직일 겁니다."),
        ("bogle", "지켜봄", "경기 뉴스마다 사고팔면 비용만 는다며, 시장 전체를 산 채로 그대로 둘 겁니다."))),
    "trade": ("통상·관세", "나라 사이에 담이 높아지면 물건값과 거래처가 함께 바뀐다는 이야기예요.", (
        ("munger", "경계", "거꾸로 생각해서, 관세가 더 올라도 망하지 않을 회사인지부터 물을 겁니다."),
        ("dalio", "지켜봄", "나라 사이의 갈등이 길어질 때를 대비해, 한 나라와 한 통화에 몰려 있지 않은지 볼 겁니다."),
        ("buffett", "지켜봄", "관세가 붙어도 손님이 계속 찾는 물건을 파는 회사인지 볼 겁니다."))),
}

# 숫자 하나와 바로 붙은 단위 — '2천억'은 (2, 천, 억), '$8.7bn'은 (8.7, bn). '3년 만기'·'2 조건' 같은 말의 첫 글자는 단위가 아니다
_NUM = re.compile(r"(\d[\d,]*(?:\.\d+)?)(?:\s?(thousand|million|mn|m|billion|bn|trillion|tn)\b|\s?(?=[백천만억조])(백(?![신화악업])|천(?![안연문장]))?(만(?![기큼])|억(?!제)|조(?![사건각선정치직별례]))?)?", re.I)
_BIG = {"백": 2, "천": 3, "만": 4, "억": 8, "조": 12, "thousand": 3, "million": 6, "mn": 6, "m": 6, "billion": 9, "bn": 9, "trillion": 12, "tn": 12}
# 읽는 사람에게 하는 매매 지시·예언. '급하게 팔아야 하는 사람'처럼 상황을 말하는 것은 괜찮다
_TRADE = re.compile(r"목표\s?주가|목표가|(?:매수|매도)\s?(?:하세요|하십시오|해야|추천|적기|타이밍)|사세요|파세요|사십시오|파십시오|사라[.!]|팔아라|"
                    r"(?:사야|팔아야)\s?(?:합니다|한다|할 때입니다)|무조건|확실히\s?오|추천\s?종목|비중을?\s?(?:늘리|줄이)(?:세요|십시오)")
# 정책이 경제에 주는 영향은 말해도, 실존 인물이 특정 정치인·정당을 평가한 것처럼 보이면 안 된다
_POLITICS = re.compile(r"대통령|총리|장관|의원|국회|정당|여당|야당|민주당|공화당|국민의힘|트럼프|바이든|밴스|해리스|시진핑|푸틴|김정은|이재명|탄핵|대선|총선|Trump|Biden")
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


# ── 1. 모으기 ────────────────────────────────────────────────────────────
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
def prompt_for(items: list[dict], facts: str = "") -> str:
    who = "\n".join(f"- {p['id']}({p['short']}, {R.STYLES[p['id']]}): {LENS[p['id']][0]}" for p in R.INVESTORS)
    rows = "\n".join(f"{i}. [{'리포트' if x['kind'] == 'report' else '뉴스'}] ({x['date'][5:]} · {x['source']}"
                     + (f" · 매체 {x['n']}곳" if x["n"] > 1 else "") + f") {x['title']}" + (f" — {x['text']}" if x["text"] else "")
                     for i, x in enumerate(items, 1))
    return (
        "너는 경제를 쉽게 풀어 주는 해설가다. 아래 목록(최근 이틀의 경제 뉴스 제목·요약과 이 사이트 리포트 요약)만 근거로, 투자 거장 13명이 "
        "알려진 원칙대로라면 오늘의 경제를 어떻게 볼지 정리해라. 종목 이야기가 아니라 <경제를 보는 눈>을 비교하는 글이다.\n\n"
        f"[뉴스 고르기] 서로 다른 주제 {N_ITEMS}개. 살림살이와 시장 전체에 영향이 큰 것을 고른다(금리·물가·환율·고용·성장·통상·에너지·AI 산업·부동산·재정). "
        "여러 매체가 함께 다룬 것을 먼저 고르고, 한국과 해외를 섞는다. 한 회사의 일(주가·실적·신용등급·인사), 행사·홍보, 사건·사고, 체납자 명단, 노사 갈등, 정치 공방, 연예 기사는 고르지 않는다.\n"
        "· 한 뉴스에는 한 가지 일만 다룬다. 따로 일어난 두 가지 일을 '~과'나 '한편'으로 한 뉴스에 묶지 않는다. 같은 일을 다룬 기사가 여럿이면 하나로 합친다.\n"
        "[뉴스마다 쓸 것]\n"
        f"- topic: {' / '.join(TOPICS)} 중 하나\n"
        "- title: 무슨 일인지 바로 알 수 있는 제목 30자 안팎(기사 제목을 그대로 베끼지 않는다)\n"
        "- what: 무슨 일인지 1~2문장, 120자 이내. 목록에 적힌 사실만 쓰되 기사 문장을 베끼지 않고 새로 쓴다. 이유·결과를 지어내지 않고, 누가 한 일인지(정부·의회·중앙은행·회사)와 방향(누가 앞섰는지, 올랐는지 내렸는지)을 바꾸지 않는다"
        "(제목의 'A 다시 앞선 B'는 B가 A를 앞섰다는 뜻이다). 말의 세기도 그대로 둔다 — '당장 계획 없다'를 '연기'나 '철회'로, '검토'를 '결정'으로 바꾸지 않는다. 제목과 거장의 문장도 같다.\n"
        "- src: 근거가 된 번호 1~3개. 모두 바로 그 일을 다룬 기사여야 한다. 분위기만 비슷한 기사는 넣지 않는다.\n"
        "- views: 학파가 다른 거장 3~4명. who(id), stance(기회 / 지켜봄 / 경계), text\n"
        "- split: 이 뉴스에서 의견이 갈리는 지점 한 문장, 80자 이내(누구와 누구가 왜 다른지)\n"
        "- easy: 쉽게 말하면 — 전문 용어 없이 생활 속 비유 한 문장, 60자 이내\n"
        "[views.text 쓰는 법] 화면에는 'OO이라면'이라는 이름표가 따로 붙는다. 이름이나 '이라면'으로 시작하지 않는다. 두 문장, 90자 이내.\n"
        "· 그 거장의 원칙 → 이 뉴스에 대 보면 → 그래서 무엇을 확인하거나 어떻게 움직일지, 셋이 드러나야 한다. 이 뉴스에만 있는 사정이나 숫자를 하나는 넣는다"
        "(어느 뉴스에나 붙일 수 있는 말은 쓰지 않는다). stance 는 글의 결론과 맞아야 한다.\n"
        "· 실제로 한 말이 아니다. '~볼 겁니다', '~부터 물을 겁니다', '~따져 볼 듯합니다', '~쪽을 택할 만합니다'처럼 짐작으로 쓰고, 문장 끝을 골고루 섞는다. 따옴표로 인용하지 않는다.\n"
        "· 정치인·정당 이름과 평가는 쓰지 않는다. 정책은 경제에 주는 영향만 말한다.\n"
        "· '사라·팔아라' 같은 매매 지시, 종목 추천, 목표주가는 쓰지 않는다.\n"
        f"[13명 배분] {N_ITEMS}개 뉴스에 걸쳐 13명이 모두 한 번 이상 나온다. 한 사람은 두 번까지.\n"
        "[wrap] same: 여러 거장의 생각이 모이는 점 한 문장. differ: 크게 갈리는 점 한 문장. ask: 읽는 사람이 자기 살림이나 투자에 대고 던져 볼 질문 한 문장(물음표로 끝낸다. '당신'이라고 부르지 않는다). 각 80자 이내.\n"
        "[숫자] 고른 뉴스의 제목·요약(과 아래 지표)에 적힌 숫자만 쓴다. 새 숫자·전망치를 만들지 않고, 달러 금액을 원화나 조·억 단위로 바꾸지 않는다.\n"
        "모두 '했습니다·입니다'로 끝나는 합니다체 한국어로 쓴다('했다·이다'로 쓰지 않는다).\n"
        '출력: {"items": [{"topic": "…", "title": "…", "what": "…", "src": [1, 5], "views": [{"who": "buffett", "stance": "지켜봄", "text": "…"}], '
        '"split": "…", "easy": "…"}], "wrap": {"same": "…", "differ": "…", "ask": "…"}} JSON 하나만.\n\n'
        f"거장이 경제 뉴스를 읽는 눈:\n{who}\n\n" + (f"지표: {facts}\n\n" if facts else "") + "목록:\n" + rows)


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
    """정리한 글을 근거 기사와 한 문장씩 맞대어 보게 한다. facts: 글을 쓸 때 함께 준 지표 — 알려 주지 않으면 '근거에 없는 숫자'로 오해한다."""
    body = {x["url"]: x["text"] for x in items}
    rows = []
    for n, it in enumerate(news, 1):
        rows.append(f"[{n}]\n" + "\n".join(f"근거: {x['title']}" + (f" — {body[x['url']]}" if body.get(x["url"]) else "") for x in it["src"])
                    + f"\n제목: {it['title']}\n무슨 일: {it['what']}\n" + "\n".join(f"{v['who']}: {v['text']}" for v in it["views"])
                    + (f"\neasy: {it['easy']}" if it.get("easy") else ""))
    return ("너는 기사 대조를 맡은 편집자다. 뉴스 정리마다 '제목'과 '무슨 일'을 '근거'와 한 문장씩 맞대어 보고 어긋난 곳을 찾아라.\n"
            "- 방향: 누가 앞섰는지, 올랐는지 내렸는지, 늘었는지 줄었는지가 근거와 같은가. 제목의 말 순서에 속지 않는다('A 다시 앞선 B'는 B가 A를 앞섰다는 뜻이다).\n"
            "- 주어: 누가 한 일인지, 한 곳의 일인지 여러 곳의 일인지가 같은가.\n"
            "- 까닭: 근거에 없는 원인과 결과를 이어 붙이지 않았는가. 따로 일어난 두 가지 일을 하나로 묶지 않았는가.\n"
            "- 숫자: 무엇의 숫자인지가 같은가.\n"
            "- 세기: 근거보다 세게 말하지 않았는가('당장 계획 없다'를 '연기·철회'로, '검토'를 '결정'으로, '주장'을 '사실'로 바꾼 것).\n"
            "어긋난 뉴스는 ok 를 false 로 하고 why 에 무엇이 어떻게 다른지 한 문장으로 적는다. 줄여 쓴 것과 표현만 다른 것은 어긋난 것이 아니다.\n"
            "거장의 문장(id: 문장)은 의견이므로 따지지 않는다. 다만 뉴스의 사실을 거꾸로 말하거나 더 세게 바꿔 말하거나 근거에 없는 형편을 사실처럼 덧붙인 문장은 bad 에 그 id 를 적는다.\n"
            "easy 는 쉽게 풀어 쓴 말이다. 뉴스와 다른 일을 말하거나(이미 따낸 일을 '첫 관문을 통과했다'고 하는 식) 뉴스와 이어지지 않는 엉뚱한 비유면 bad 에 easy 를 적는다.\n"
            + (f"다음 지표는 확인된 값이라 거장의 문장에 나와도 된다: {facts}\n" if facts else "")
            + '출력: {"items": [{"n": 1, "ok": true, "why": "", "bad": []}]} JSON 하나만.\n\n' + "\n\n".join(rows))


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
    """견줄 만한가 — 둘 이상, 학파도 둘 이상."""
    return len(views) >= 2 and len({R.BY_ID[v["who"]]["camp"] for v in views}) >= 2


def drop_wrong(got: dict[str, Any], raw: Any) -> dict[str, Any]:
    """대조에서 기사와 어긋난다고 한 뉴스와 문장을 뺀다. 대조를 못 했으면(답이 없거나 깨짐) 모두 뺀다 — 확인하지 못한 글은 싣지 않는다."""
    if not isinstance(raw, dict) or not isinstance(raw.get("items"), list):
        return {**got, "items": [], "dropped": got["dropped"] + [f"기사와 맞대어 보지 못함: {it['title']}" for it in got["items"]]}
    marks = {x["n"]: x for x in raw["items"] if isinstance(x, dict) and isinstance(x.get("n"), int)}
    keep, drop = [], list(got["dropped"])
    for n, it in enumerate(got["items"], 1):
        m = marks.get(n, {})
        if m.get("ok") is False:
            drop.append(f"뉴스가 기사와 다름({_clean(m.get('why'))[:80]}): {it['title']}")
            continue
        bad = set(map(str, m["bad"])) if isinstance(m.get("bad"), list) else set()
        if "easy" in bad and it.get("easy"):
            drop.append(f"쉽게 풀어 쓴 말이 뉴스와 다름: {it['easy'][:50]}")
            it = {**it, "easy": ""}
        views = [v for v in it["views"] if v["who"] not in bad]
        drop += [f"뉴스의 사실을 거꾸로 말함: {v['who']} {v['text'][:50]}" for v in it["views"] if v["who"] in bad]
        if _can_compare(views):
            keep.append({**it, "views": views})
        else:
            drop.append(f"뉴스 견줄 사람 부족: {it['title']}")
    return {**got, "items": keep, "dropped": drop}


def _ref(x: dict) -> dict:
    """페이지·자료에 남길 근거 — 기사 요약문은 남기지 않고 제목과 주소만."""
    return {"kind": x["kind"], "title": x.get("title", ""), "url": x.get("url", ""), "source": x.get("source") or "뉴스", "date": x.get("date", "")}


def validate(raw: Any, items: list[dict], facts: str = "", companies: set[str] | None = None, have: list[dict] | None = None) -> dict[str, Any]:
    """근거가 확인되는 것만 남긴다. {"items": [...], "wrap": {...}, "dropped": ["까닭: 문장", …]}

    companies: 상장사 이름들. 근거 기사에 없는 회사를 예로 들면 종목 추천처럼 읽히고 지어낸 사례일 수 있어 버린다.
    have: 이미 쓴 뉴스 — 같은 기사를 또 쓰거나 한 사람이 세 번 나오지 않게 함께 센다.
    """
    out: list[dict] = []
    drop: list[str] = []
    base = _nums(facts) | {"1", "2", "3", "10"}         # 지표와, 원칙을 말할 때 쓰는 작은 수(두 배·10년)
    firms = {c for c in companies or () if len(c) >= 3}
    used = Counter(v["who"] for it in have or [] for v in it["views"])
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
        why = ("근거 없음" if not src else "분류 밖" if topic not in TOPICS else "같은 기사를 또 씀" if src[0]["url"] in cited
               else _wrong(title, 60, nums, True) or _wrong(what, 170, nums, True))
        if why.startswith("근거에 없는 숫자") and not _wrong(f"{title} {what}", 999, base | _evidence(cited_all)[1], True):
            why = "따로 일어난 일을 한 뉴스로 묶음"
        # 영어 기사만 근거면 한국어 요약과 겹치는 낱말이 없는 것이 정상이다 — 숫자 검사만 한다
        if not why and re.search(r"[가-힣]", text):
            why = ("근거 기사와 겹치지 않음" if len(said & _words(text)) < 2
                   else "기사에 없는 회사" if any(c in f"{title} {what}" and not _firm_in(c, text) for c in firms) else "")
        if why:
            toss(f"뉴스 {why}", title)
            continue
        views, here = [], set()
        for v in it.get("views") or []:
            if not isinstance(v, dict):
                continue
            who, stance = v.get("who"), _clean(v.get("stance"))
            line = _polite(v.get("text"))
            if who in R.BY_ID:          # 이름표 뒤에 붙으므로 이름으로 시작하면 떼어 낸다
                line = re.sub(rf"^(?:{re.escape(R.BY_ID[who]['short'])}(?:이라면|라면|은|는|이|가)?|이라면|라면)[,\s]+", "", line)
            why = ("모르는 사람" if who not in R.BY_ID else "같은 뉴스에 두 번" if who in here else "세 번 넘게 나옴" if used[who] >= 2
                   else "태도 표시" if stance not in STANCES else _wrong(line, 150, nums | _nums(LENS[who][0]))
                   or ("기사에 없는 회사" if any(c in line and not _firm_in(c, text) for c in firms) else ""))
            if why:
                toss(why, f"{who} {line}")
            else:
                here.add(who)
                views.append({"who": who, "stance": stance, "text": line})
        views = views[:4]
        if not _can_compare(views):
            toss("뉴스 견줄 사람 부족", title)
            continue
        used.update(v["who"] for v in views)
        cited.add(src[0]["url"])
        allnums |= found
        split, easy = _polite(it.get("split")), _clean(it.get("easy"))
        out.append({"topic": topic, "title": title, "what": what, "src": [_ref(x) for x in src], "views": views,
                    "split": "" if _wrong(split, 120, nums) else split, "easy": "" if _wrong(easy, 100, nums) else easy})
    wrap = raw.get("wrap") if isinstance(raw, dict) and isinstance(raw.get("wrap"), dict) else {}
    wrap = {k: t for k in ("same", "differ", "ask") if not _wrong(t := _polite(wrap.get(k)), 120, allnums) and (k != "ask" or t.endswith("?"))}
    return {"items": out[:N_ITEMS], "wrap": wrap, "dropped": drop}


def more_note(got: dict[str, Any]) -> str:
    """뉴스가 모자랄 때 덧붙일 말 — 쓴 것은 두고 모자란 것만, 버린 까닭을 알려 준다."""
    seen = {v["who"] for it in got["items"] for v in it["views"]}
    left = ", ".join(p["id"] for p in R.INVESTORS if p["id"] not in seen)
    k = N_ITEMS - len(got["items"])
    return ("\n\n[이번에 쓸 것] " + (f"아래 뉴스는 이미 썼다. 이것들과 다른 일을 다룬 뉴스 {k}개만 더 쓴다('13명이 모두 한 번 이상'은 이번에는 지키지 않아도 된다).\n"
                              + "\n".join(f"- 이미 씀: {it['title']}" for it in got["items"]) if got["items"] else f"앞선 답은 쓸 수 없었다. 뉴스 {k}개를 다시 쓴다.")
            + (f"\n- 아직 나오지 않은 거장에게 먼저 맡긴다: {left}" if left and got["items"] else "")
            + "".join(f"\n- 앞선 답에서 버린 까닭: {x}" for x in got["dropped"][:8]))


# 기본 문장을 붙일 때 어울리는 주제 — 피셔의 '10년 뒤에도 성장할 회사'가 공공기관 이전 뉴스에 붙으면 뜬금없다(2026-12-23)
FIT = {"graham": ("금리·물가", "환율·금융"), "buffett": ("금리·물가", "산업·기업"), "munger": ("산업·기업", "통상·관세"), "lynch": ("경기·고용", "부동산·가계"),
       "fisher": ("AI·반도체", "산업·기업"), "klarman": ("부동산·가계", "환율·금융"), "marks": ("환율·금융", "AI·반도체"), "templeton": ("경기·고용", "통상·관세"),
       "dalio": ("에너지·원자재", "금리·물가"), "soros": ("환율·금융", "부동산·가계"), "druckenmiller": ("금리·물가", "정책·재정"), "simons": ("환율·금융", "에너지·원자재"),
       "bogle": ("환율·금융", "경기·고용")}


def fill_masters(items: list[dict]) -> list[dict]:
    """검사에서 빠졌거나 모델이 빠뜨린 거장은 기본 문장으로 — 13명이 모두 한 번은 나온다. 어울리는 주제에, 없으면 말한 사람이 적은 뉴스에 붙인다."""
    have = {v["who"] for it in items for v in it["views"]}
    for p in R.INVESTORS:
        if p["id"] not in have and items:
            fit = FIT[p["id"]]
            min(items, key=lambda it: (len(it["views"]) >= 5, fit.index(it["topic"]) if it["topic"] in fit else 9, len(it["views"])))["views"].append(
                {"who": p["id"], "stance": "지켜봄", "text": LENS[p["id"]][1], "basic": True})
    return items


def by_principles(signals: dict[str, dict]) -> list[dict]:
    """모델 없이 — 거시 요약의 분야마다 거장의 기본 문장."""
    out = []
    for key, (topic, easy, views) in FALLBACK.items():
        s = signals.get(key)
        if not s or not s.get("src"):
            continue
        out.append({"topic": topic, "title": f"{topic} — 최근 뉴스 요약", "what": s["text"],
                    "src": [_ref({"kind": "news", **x}) for x in s["src"]],
                    "views": [{"who": w, "stance": st, "text": t} for w, st, t in views], "split": "", "easy": easy})
    return out


def build(today: dt.date, reports: list[dict] | None = None, macro: dict | None = None, prev: dict | None = None,
          companies: set[str] | None = None, now: dt.datetime | None = None, collect_fn=collect, ask=ask_model) -> dict[str, Any]:
    """오늘의 뉴스 칸. 새로 만들지 못하면 오늘 만든 것(prev)을 그대로 두고, 그것도 없으면 원칙으로 만든 기본 문장."""
    macro = macro or {}
    items, stat = collect_fn(today, reports)
    f = macro.get("facts") or {}
    facts = " · ".join(t for t in (f"미 10년물 금리 {f['y10']:.2f}%" if f.get("y10") is not None else "",
                                   f"원/달러 {f['usdkrw']:,.0f}원" if f.get("usdkrw") is not None else "",
                                   f"한국 기준금리 {f['kr']['base']:.2f}%" if (f.get("kr") or {}).get("base") is not None else "") if t)
    if facts and f.get("date"):
        facts += f" ({f['date'][5:].replace('-', '/')} 기준)"
    got: dict[str, Any] = {"items": [], "wrap": {}, "dropped": []}
    careful = True                                  # 모두 꼼꼼한 모델이 썼는가
    prompt = prompt_for(items, facts)
    for turn in range(2):                           # 모자라면 한 번만 더 — 쓴 것은 두고 모자란 뉴스만
        if stat["news"] < 5 or len(got["items"]) >= N_ITEMS or (raw := ask(prompt + (more_note(got) if turn else ""))) is None:
            break
        careful = careful and isinstance(raw, dict) and raw.get("by", MODELS[0]) in MODELS
        new = validate(raw, items, facts, companies, got["items"])
        if new["items"]:                            # 쓴 글을 근거 기사와 한 번 더 맞대어 본다
            new = drop_wrong(new, ask(fact_prompt(new["items"], items, facts)))
        got = {"items": (got["items"] + new["items"])[:N_ITEMS], "wrap": got["wrap"] or new["wrap"], "dropped": got["dropped"] + new["dropped"]}
    stamp = (now or dt.datetime.now(KST)).astimezone(KST)
    out = {"date": stamp.date().isoformat(), "at": stamp.strftime("%Y-%m-%d %H:%M KST"), "stat": stat}
    print(f"  경제 뉴스 토론 — 기사 {stat['news']}건 · 리포트 {stat['reports']}건 → 뉴스 {len(got['items'])}개 · "
          f"거장 {len({v['who'] for it in got['items'] for v in it['views']})}명 · 버린 문장 {len(got['dropped'])}개")
    for line in got["dropped"][:8]:
        print(f"    · {line}")
    today_has = prev if prev and prev.get("items") and prev.get("date") == out["date"] else None
    if len(got["items"]) >= 2:
        fresh = {**out, "mode": "ai", "careful": careful, "items": fill_masters(got["items"]), "wrap": got["wrap"]}
        # 저녁에 구글이 붐벼 덜 채웠거나 평소 모델이 쓴 글이면, 오늘 이미 만든 더 나은 글을 덮지 않는다
        if today_has and today_has.get("mode") == "ai" and (len(got["items"]) < len(today_has["items"]) or today_has.get("careful", True) > careful):
            print(f"  경제 뉴스 토론 — 새 글(뉴스 {len(got['items'])}개{'' if careful else ' · 평소 모델'})이 {today_has.get('at')} 글보다 낫지 않아 그대로 둡니다")
            return today_has
        return fresh
    if today_has:
        return today_has
    basic = by_principles(macro.get("signals") or {})
    return {**out, "mode": "rule", "items": fill_masters(basic), "wrap": {}} if basic else {}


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


def render(news: dict | None, avatar) -> str:
    """'오늘의 토론' 첫 부분. avatar(투자자, 크기) 는 investors._avatar."""
    if not news or not news.get("items"):
        return ""
    cards = []
    for it in news["items"]:
        rows = "".join(
            f'<li style="--c:{R.CAMPS[R.BY_ID[v["who"]]["camp"]][1]}">{avatar(R.BY_ID[v["who"]], "sm")}<div>'
            f'<p class="nt-who"><b>{E(_if(R.BY_ID[v["who"]]["short"]))}</b><span class="nt-st {STANCES[v["stance"]]}">{E(v["stance"])}</span></p>'
            f'<p>{E(v["text"])}</p></div></li>' for v in it["views"])
        cards.append(
            f'<li class="nt-item"><p class="nt-topic">{E(it["topic"])}</p><h4>{E(it["title"])}</h4><p class="nt-what">{E(it["what"])}</p>'
            f'<ul class="nt-views">{rows}</ul>'
            + (f'<p class="nt-split"><b>갈리는 지점</b> {E(it["split"])}</p>' if it.get("split") else "")
            + (f'<p class="nt-easy"><b>💡 쉽게 말하면</b> {E(it["easy"])}</p>' if it.get("easy") else "")
            + f'<div class="nt-src"><b>근거 기사</b><ul>{_links(it["src"])}</ul></div></li>')
    board = []
    for stance, cls in STANCES.items():
        who = [f'<li>{E(R.BY_ID[v["who"]]["short"])} <small>{E(it["topic"])}</small></li>'
               for it in news["items"] for v in it["views"] if v["stance"] == stance]
        if who:
            board.append(f'<div class="{cls}"><h5>{E(STANCE_LABEL[stance])}</h5><ul>{"".join(who)}</ul></div>')
    wrap = news.get("wrap") or {}
    sums = "".join(f"<li><b>{label}</b> {E(wrap[k])}</li>" for k, label in
                   (("same", "생각이 모이는 점"), ("differ", "크게 갈리는 점"), ("ask", "스스로 물어볼 것")) if wrap.get(k))
    how = ("최근 이틀의 경제 뉴스에서 주제가 다른 소식을 골라, 거장마다 알려진 투자 원칙대로라면 어떻게 볼지 AI가 정리했습니다."
           if news.get("mode") == "ai" else
           "오늘은 AI 정리를 쓰지 못해, 최근 뉴스 요약에 각자의 원칙을 옮긴 기본 문장을 붙였습니다.")
    return (f'<div class="nt" id="talk-news"><h3 class="talk-h">📰 오늘의 경제 뉴스, 거장이라면</h3>'
            f'<p class="comic-note">{how} <b>실제 인물의 의견이 아닙니다.</b> {E(_when(news["at"]))} 기준.</p>'
            f'<ol class="nt-list">{"".join(cards)}</ol>'
            f'<div class="nt-wrap"><h4>한눈에 정리</h4><div class="nt-board">{"".join(board)}</div>'
            + (f'<ul class="nt-sum">{sums}</ul>' if sums else "") + "</div></div>")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--probe"]:
        got_items, got_stat = collect(dt.datetime.now(KST).date())
        print(got_stat)
        for i, x in enumerate(got_items, 1):
            print(f"{i:3}. {x['date'][5:]} 매체{x['n']} [{x['source']}] {x['title']}")
    else:
        print(__doc__)
