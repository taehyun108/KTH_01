"""시점 바로잡기 — 모델은 '지금'을 2024년쯤으로 여긴다.

2026-12-28: 2026년 하반기 영상 글을 훑어보니 11월 중간선거를 '미국 대선'으로, 현직인 트럼프를 '트럼프 전 대통령'으로,
연준 의장을 '제롬 파월'로 적은 글이 백 편 넘게 있었다. 말하는 사람은 '선거'·'대통령'·'의장'이라고만 했는데, 모델이 제 기억으로 채운 것이다.

  note(day)   제작 지시문에 붙이는 한 덩이. 영상이 올라온 날에 누가 그 자리에 있었는지 알려 준다.
  fix(x, day) 그래도 잘못 적은 것을 문장마다 가려 고친다. 지난 일을 말하는 문장(해·당시·차기…)은 건드리지 않는다.

사람이 바뀌면 SEATS 에 한 줄을 더한다. 날짜는 취임한 날이고, 1차 출처나 여러 언론으로 확인한 뒤 적는다.
"""
from __future__ import annotations

import re
from datetime import date

# (자리, 취임한 날, 이름) — 같은 자리는 뒤의 것이 앞의 것을 잇는다
SEATS: tuple[tuple[str, str, str], ...] = (
    ("미국 대통령", "2025-01-20", "도널드 트럼프"),
    ("연준 의장", "2018-02-05", "제롬 파월"),
    ("연준 의장", "2026-05-22", "케빈 워시"),
    ("한국 대통령", "2025-06-04", "이재명"),
    ("한국은행 총재", "2022-04-21", "이창용"),
    ("한국은행 총재", "2026-04-21", "신현송"),
)
MIDTERM = date(2026, 11, 3)         # 미국 중간선거(상·하원). 대통령 선거는 2024년 11월에 있었고 다음은 2028년 11월이다

# 지난 일이나 다음 일, 다른 나라 일을 말하는 문장 — 그때는 '대선'도 '파월 의장'도 맞다
_YEAR = re.compile(r"(?:19\d\d|20(?:0\d|1\d|2[0-5]))년|2028|1기|당시|그때|전임|지난 (?:대선|선거)|역대")
_CYCLE = re.compile(r"차기|다음 대선|대선 (?:주자|후보)|계절성|주기|사이클|경선|브라질|프랑스|한국 대선|특정 법안 통과|있을 때마다|예측하고 돈을")
_ATTR = re.compile(r'(\b(?:content|title|alt|aria-label)=")([^"]*)(")')     # 검색 결과에 보이는 설명도 같은 말이다
_TAG = r"((?:</?[a-z][^>]*>)*)"
_BLOCK = re.compile(r"(</?(?:p|td|th|tr|li|ul|ol|h[1-6]|div|section|table|tbody|thead|title|dd|dt|dl|br|main|header|footer|figure|figcaption|summary|details|button|head|body|html|script|style|meta|link|nav|svg|text|tspan|g)\b[^>]*>)", re.I)
# '대선'(받침 있음) → '중간선거'(받침 없음)로 바뀌면 뒤따르는 조사도 바뀐다
_JOSA = {"이라는": "라는", "이라": "라", "이나": "나", "이란": "란", "이며": "며", "이고": "고", "이었": "였", "이다": "다", "으로": "로",
         "과": "와", "을": "를", "은": "는", "이": "가"}
_J = "|".join(sorted(_JOSA, key=len, reverse=True))


def holder(seat: str, day: date) -> str:
    """day 에 그 자리에 있던 사람. 모르면 빈 문자열."""
    return next((name for s, since, name in reversed(SEATS) if s == seat and date.fromisoformat(since) <= day), "")


def _day(day: date | str | None) -> date | None:
    try:
        return day if isinstance(day, date) else date.fromisoformat((day or "")[:10])
    except ValueError:
        return None


def note(day: date | str | None) -> str:
    """지시문에 붙이는 '그때 누가 있었나'. 날짜를 모르면 빈 문자열."""
    if not (d := _day(day)):
        return ""
    who = " · ".join(f"{s} {n}" for s in dict.fromkeys(x[0] for x in SEATS) if (n := holder(s, d)))
    vote = ("2026년 11월 3일 미국 선거는 대선이 아니라 <중간선거>다(대통령 선거는 2028년 11월). " if date(2026, 1, 1) <= d <= date(2027, 6, 30) else "")
    return (f"\n\n[시점] 이 영상은 {d.year}년 {d.month}월 {d.day}일에 올라왔다. 그때 자리에 있던 사람: {who}. {vote}"
            "자막에 이름 없이 '대통령·의장·총재·선거'라고만 나오면 위의 사람과 선거로 쓴다. 현직을 '전 대통령·후보·당선인'으로 쓰지 않는다.")


def _election(s: str, plain: str, day: date) -> str:
    """2026년 중간선거를 '대선'으로 적은 것."""
    if not date(2026, 1, 1) <= day <= date(2027, 3, 31) or _YEAR.search(plain) or _CYCLE.search(plain):
        return s
    # 선거 전에 쓴 '대선 이후'는 2024년 대선 뒤를 뜻하기도 한다 — 앞날을 말하는 문장만 고친다
    if day < MIDTERM and re.search(r"대선 이후", plain) and not re.search(r"전망|가능성|되면|완만하게|할 것", plain):
        return s
    s = re.sub(r"(미국|미) 대선과 함께 치러진 의회 선거", r"\1 중간선거", s)
    s = re.sub(r"((?:미국|미) )?대선" + _TAG + r"(?:과|와| 및|·| 및 미국) ?(?:중간 ?선거|의회 선거)", r"\1중간선거\2", s)
    s = re.sub(r"중간 ?선거와 대선" + _TAG + r"(이라는|(?= 같은))", lambda m: "중간선거" + m.group(1) + ("라는" if m.group(2) else ""), s)
    swap = lambda m: f"{m.group(1)}중간선거{m.group(2)}{_JOSA.get(m.group(3) or '', m.group(3) or '')}"  # noqa: E731
    return re.sub(rf"((?:(?:미국|미)(?:의)? |11월 )(?:</?[a-z][^>]*>)*)대선{_TAG}({_J})?(?![가-힣]*(?:제|배))", swap, s)


def _people(s: str, plain: str, day: date) -> str:
    """현직을 예전 자리로, 물러난 사람을 현직으로 적은 것."""
    if _YEAR.search(plain):
        return s
    if holder("미국 대통령", day).endswith("트럼프"):
        s = re.sub(r"트럼프" + _TAG + r" 전 (미국 )?대통령", r"트럼프\1 \2대통령", s)
        s = re.sub(r"트럼프" + _TAG + r" (?:당선인|당선자|후보)(은|이|을|과)?(?![가-힣]*(?:들|군|자))",
                   lambda m: f"트럼프{m.group(1)} 대통령{m.group(2) or ''}", re.sub(r"(트럼프(?:</?[a-z][^>]*>)*) 후보(가|는|를|와)", lambda m: m.group(1) + " 대통령" + {"가": "이", "는": "은", "를": "을", "와": "과"}[m.group(2)], s))
        s = re.sub(r"(?<!전 )바이든 대통령", "바이든 전 대통령", s)
    if holder("연준 의장", day) == "케빈 워시":
        s = re.sub(r"(제롬 )?파월" + _TAG + r" ((?:미국 |미 )?(?:연준 |연방준비제도 )?)의장", lambda m: f"{'케빈 ' if m.group(1) else ''}워시{m.group(2)} {m.group(3)}의장", s)
    if holder("한국은행 총재", day) == "신현송":
        s = re.sub(r"이창용" + _TAG + r" ((?:한국은행 |한은 )?)총재", r"신현송\1 \2총재", s)
    return s


def fix(obj, day: date | str | None):
    """문자열·목록·사전 모두. HTML 도 된다(태그는 그대로 두고 글만). 날짜를 모르면 그대로 돌려준다."""
    if not (d := _day(day)):
        return obj
    if isinstance(obj, dict):
        return {k: fix(v, d) for k, v in obj.items()}
    if isinstance(obj, list):
        return [fix(v, d) for v in obj]
    if not isinstance(obj, str) or not re.search(r"대선|트럼프|바이든|파월|이창용", obj):
        return obj
    out = []
    for part in _BLOCK.split(obj):
        if _BLOCK.fullmatch(part):
            out.append(_ATTR.sub(lambda m: m.group(1) + fix(m.group(2), d) + m.group(3), part))
            continue
        for sent in re.split(r"((?<=[.!?…])\s+)", part):
            plain = re.sub(r"<[^>]+>", "", sent)
            out.append(_people(_election(sent, plain, d), plain, d) if plain.strip() else sent)
    return "".join(out)


def find(text: str, day: date | str | None) -> list[tuple[str, str]]:
    """잘못 적은 곳과 고친 모습 [(앞, 뒤)] — 발행물을 훑어 알려 줄 때 쓴다."""
    was, now = (re.split(r"(?<=[.!?…])\s+|<[^>]+>", t) for t in (text, fix(text, day)))
    return [(a.strip()[-90:], b.strip()[-90:]) for a, b in zip(was, now) if a != b] or ([("태그 속 설명", "")] if text != fix(text, day) else [])
