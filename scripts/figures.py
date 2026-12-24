"""금액 환산이 앞뒤가 맞는지 본다 — '100억 달러(약 136조 원)' 처럼 달러와 원이 어긋나면 둘 중 하나는 틀렸다.

왜 필요한가 (2026-12-22)
  자막에 "1억 달러… 1천억 달러라 그러면 136조 원"이라고 고쳐 말한 대목을 모델이 '100억 달러(약 136조 원)'로 옮겼다.
  사람은 읽자마자 이상한 줄 알지만 다른 검사는 다 통과했다. 환율은 대략 알고 있으니 이런 짝은 기계로 가려낼 수 있다.
  영어 영상의 63 billion 을 '63억'으로 옮긴 것도 있었다. 발행된 글 1,325건을 훑어 다섯 편을 찾아 자막으로 확인해 고쳤다.
"""
from __future__ import annotations

import re
from typing import Any

# 1단위가 몇 원인가 — 여러 해를 덮도록 넉넉히. 열 배·백 배 어긋난 것만 잡으면 된다.
WON_PER = {"원": (1, 1), "달러": (900, 2200), "유로": (1000, 2600), "위안": (130, 300), "엔": (6, 15)}
_UNIT = r"(?:[십백천]?[만억조]|천|백)"
_AMOUNT = rf"\d[\d,.]*\s*{_UNIT}?(?:\s*\d[\d,.]*\s*{_UNIT})*"
_CUR = "달러|유로|위안|엔|원"
_TAIL = r"(?:\s*(?:규모|가량|정도|안팎|수준))?"
_LEAD = r"(?:(?:우리|한국)\s*돈(?:으로)?|한화(?:로)?|원화(?:로)?|엔화(?:로)?|달러화(?:로)?)"
# '…달러(약 …원)' · '…달러(5조 엔 규모)' 또는 '…달러, 약 …원'. 쉼표로 이은 것은 '약·우리 돈' 이 있어야 환산으로 본다
# (나란히 적은 다른 금액일 수 있다).
_PAIR = re.compile(
    rf"(?P<fx>{_AMOUNT})\s*(?:여\s*)?(?P<cur>{_CUR})"
    rf"(?:\s*\(\s*{_LEAD}?\s*(?:약\s*)?(?P<won>{_AMOUNT})(?:\s*[~∼-]\s*(?P<upto>{_AMOUNT}))?\s*(?:여\s*)?(?P<to>{_CUR}){_TAIL}\s*\)"
    rf"|\s*,\s*(?:{_LEAD}\s*(?:약\s*)?|약\s*)(?P<won2>{_AMOUNT})\s*(?:여\s*)?원)")
# 통화가 바로 붙을 때만 — '3빌리언'(쓰리빌리언)은 상장사 이름이다
_ENGLISH = re.compile(rf"(\d[\d,.]*)\s*(밀리언|빌리언|트릴리언)(?=\s*(?:{_CUR}))")
# '1억 원에서 1,500억 원으로' — 앞쪽에도 제 단위가 붙은 것만 본다('5~10조 원'의 5 는 5조다)
_JUMP = re.compile(rf"(?P<a>\d[\d,.]*\s*{_UNIT}(?:\s*\d[\d,.]*\s*{_UNIT})*)\s*(?P<ca>{_CUR})?{_TAIL}\s*에서\s*"
                   rf"(?:약\s*|최대\s*|무려\s*)?(?P<b>{_AMOUNT})\s*(?P<cb>{_CUR})")
_BIG = (("조", 1e12), ("억", 1e8), ("만", 1e4))


def amount(text: str) -> float:
    """'11조 5천억' · '1,330억' · '7,600만' 을 수로."""
    rest, total = re.sub(r"[,\s]", "", text), 0.0

    def small(s: str) -> float:
        out = 0.0
        for unit, size in (("천", 1000), ("백", 100), ("십", 10)):
            if unit in s:
                head, s = s.split(unit, 1)
                out += float(head or 1) * size
        return out + float(s or 0)
    for unit, size in _BIG:
        if unit in rest:
            head, rest = rest.split(unit, 1)
            total += (small(head) or 1) * size
    return total + small(rest)


def spell(value: float) -> str:
    """6.3e10 → '630억' · 1.5e12 → '1조 5,000억'."""
    parts, rest = [], round(value)
    for unit, size in _BIG:
        n, rest = divmod(rest, int(size))
        if n:
            parts.append(f"{n:,}{unit}")
    return " ".join(parts) or f"{rest:,}"


def korean_units(obj: Any) -> Any:
    """영어 단위를 그대로 옮긴 금액을 우리 단위로: '63빌리언 달러' → '630억 달러'."""
    if isinstance(obj, str):
        size = {"밀리언": 1e6, "빌리언": 1e9, "트릴리언": 1e12}
        return _ENGLISH.sub(lambda m: spell(float(m[1].replace(",", "").rstrip(".")) * size[m[2]]), obj)
    if isinstance(obj, dict):
        return {k: korean_units(v) for k, v in obj.items()}
    return [korean_units(v) for v in obj] if isinstance(obj, list) else obj


def _strings(obj: Any) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    vals = obj.values() if isinstance(obj, dict) else obj if isinstance(obj, (list, tuple)) else ()
    return [s for v in vals for s in _strings(v)]


def mismatched(obj: Any) -> list[str]:
    """환산이 맞지 않는 표현들(글에 적힌 그대로)."""
    out: list[str] = []
    for text in _strings(obj):
        for m in _PAIR.finditer(text):
            try:
                a, b = amount(m["fx"]), amount(m["upto"] or m["won"] or m["won2"])     # '6~7조' 는 뒤쪽에 단위가 있다
            except ValueError:
                continue
            (lo_a, hi_a), (lo_b, hi_b) = WON_PER[m["cur"]], WON_PER[m["to"] or "원"]
            if m["cur"] == m["to"] or a <= 0 or b <= 0:
                continue
            if (a * hi_a < b * lo_b or b * hi_b < a * lo_a) and m.group(0) not in out:      # 원으로 고친 범위가 겹치지 않는다
                out.append(m.group(0))
    return out


def jumps(obj: Any, times: float = 100) -> list[str]:
    """같은 것이 백 배 넘게 뛰었다는 표현 — 자막이 000 을 빠뜨린 자리일 때가 많다('1,억' = 1,000억). 정말 그럴 수도 있다."""
    out: list[str] = []
    for text in _strings(obj):
        for m in _JUMP.finditer(text):
            try:
                a, b = amount(m["a"]), amount(m["b"])
            except ValueError:
                continue
            if a > 0 and b > 0 and m["ca"] in (None, m["cb"]) and max(a / b, b / a) >= times and m.group(0) not in out:
                out.append(m.group(0))
    return out


# '30곳을 포함해 총 9곳' — 일부가 전체보다 많을 수는 없다
_PART = re.compile(rf"(?P<a>\d[\d,.]*\s*{_UNIT}?)\s*(?P<u>곳|개국|개사|개|명|건|편|종목|가구|대|톤|%|{_CUR})(?:여)?(?:을|를)?\s*포함(?:해서|해|한|하여|하면)\s*"
                   rf"(?:총|모두|전체|합계|약|\s)*(?P<b>\d[\d,.]*\s*{_UNIT}?)\s*(?P=u)")


def part_over_whole(obj: Any) -> list[str]:
    """일부가 전체보다 큰 표현들(글에 적힌 그대로)."""
    out: list[str] = []
    for text in _strings(obj):
        for m in _PART.finditer(text):
            try:
                if amount(m["a"]) > amount(m["b"]) > 0:
                    out.append(m.group(0))
            except ValueError:
                continue
    return out


# '1,500달러 규모의 자사주 매입' — '규모'를 붙이거나 회사 살림을 말할 금액이 1억 원(7만 달러)도 안 되면 단위가 빠진 것이다
_SIZE = re.compile(rf"(?P<a>{_AMOUNT})\s*(?P<c>달러|유로|원)\s*(?:이상\s*)?(?:어치\s*)?(?:의\s*)?(?:규모|자사주|수주|차입|회사채|지급보증|시가총액|영업이익|순이익)")


def tiny(obj: Any) -> list[str]:
    """단위가 빠진 듯한 금액(글에 적힌 그대로)."""
    out: list[str] = []
    for text in _strings(obj):
        for m in _SIZE.finditer(text):
            try:
                if 0 < amount(m["a"]) * WON_PER[m["c"]][0] < 6e7:
                    out.append(m.group(0))
            except ValueError:
                continue
    return out


# 자막이 000 을 빠뜨린 금액 — '5,억 달러'는 5,000억 달러, '1조 5,억 원'은 1조 5,000억 원이다
_HOLLOW = re.compile(r"(?<![\d,.])(\d{1,3}),\s*(조|억|만)")


def fill_zeros(obj: Any, said: list[str]) -> Any:
    """자막에 '5,억'이라고 적힌 금액을 글이 '5억'으로 옮겼으면 '5,000억'으로 바로잡는다. said: 자막에 적힌 그대로 옮긴 금액들.

    2026-12-24 시험에서 '5,억 달러 713조원'이 '5억 달러'가 됐다. 자막 다른 곳에 온전한 '5억'이 따로 있으면 어느 쪽인지 알 수 없어 두고 본다.
    """
    for n, unit in {(m[1], m[2]) for s in said for m in _HOLLOW.finditer(s)}:
        bare = re.compile(rf"(?<![\d,.]){n}(\s*){unit}")
        if not any(bare.search(s) for s in said):
            obj = _each(obj, lambda t, bare=bare, n=n, unit=unit: bare.sub(rf"{n},000\1{unit}", t))
    return obj


def _each(obj: Any, fn) -> Any:
    """안에 든 문자열마다 fn 을 씌운 새 값."""
    if isinstance(obj, str):
        return fn(obj)
    if isinstance(obj, dict):
        return {k: _each(v, fn) for k, v in obj.items()}
    return [_each(v, fn) for v in obj] if isinstance(obj, list) else obj


# 킬로그램이나 톤으로 값을 매기는 광물(금·은·백금·게르마늄처럼 그램으로도 말하는 것은 뺀다)
_BULK = re.compile("텅스텐|구리|리튬|니켈|코발트|알루미늄|아연|주석|망간|몰리브덴|흑연|안티모니|안티몬")
_PER_GRAM = re.compile(r"(?<![가-힣])그램당(?=\s*(?:약\s*)?(\d[\d,.]*)\s*달러)")


# 온 세계 발전 설비가 10테라와트쯤이다 — '전력 소비량 1,000테라와트'는 테라와트시를 줄여 말한 것이다
_TERA = re.compile(r"(\d[\d,.]*)(\s*)(테라와트|TW)(?!\s*시|h|H|\s*아워)")


def fix_units(obj: Any) -> Any:
    """말이 안 되는 단위를 바로잡는다(2026-12-23). 자막의 '킬로그램당'을 '그램당'으로 옮긴 광물 값('텅스텐 그램당 40달러' — 은보다 비싼 값이 된다),
    '시'를 빠뜨린 전력량('소비량 1,000테라와트' → '1,000테라와트시')."""
    if isinstance(obj, str):
        obj = "".join(_PER_GRAM.sub(lambda m: "킬로그램당" if float(m[1].replace(",", "").rstrip(".") or 0) < 1000 else m[0], line) if _BULK.search(line) else line
                      for line in re.split(r"(?<=[.!?])(?=\s)", obj))
        return _TERA.sub(lambda m: m[0] + ("시" if m[3] == "테라와트" else "h") if float(m[1].replace(",", "").rstrip(".") or 0) >= 50 else m[0], obj)
    if isinstance(obj, dict):
        return {k: fix_units(v) for k, v in obj.items()}
    return [fix_units(v) for v in obj] if isinstance(obj, list) else obj


def drop_conversion(obj: Any, bad: list[str]) -> Any:
    """틀린 환산만 걷어 낸다: '100억 달러(약 136조 원)' → '100억 달러'. 새 값을 돌려준다."""
    if isinstance(obj, str):
        for b in bad:
            m = _PAIR.search(b)
            if not m:
                continue
            keep = b[:m.end("cur")]
            if m["cur"] in ("달러", "유로"):      # '…600조 원이 넘는' → '…달러가 넘는'
                obj = re.sub(re.escape(b) + r"(으로|이|을|은|과)(?=[\s,.]|$)",
                             lambda p: keep + {"으로": "로", "이": "가", "을": "를", "은": "는", "과": "와"}[p[1]], obj)
            obj = obj.replace(b, keep)
        return obj
    if isinstance(obj, dict):
        return {k: drop_conversion(v, bad) for k, v in obj.items()}
    return [drop_conversion(v, bad) for v in obj] if isinstance(obj, list) else obj
