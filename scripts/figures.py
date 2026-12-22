"""금액 환산이 앞뒤가 맞는지 본다 — '100억 달러(약 136조 원)' 처럼 달러와 원이 어긋나면 둘 중 하나는 틀렸다.

왜 필요한가 (2026-12-22)
  자막에 "1억 달러… 1천억 달러라 그러면 136조 원"이라고 고쳐 말한 대목을 모델이 '100억 달러(약 136조 원)'로 옮겼다.
  사람은 읽자마자 이상한 줄 알지만 다른 검사는 다 통과했다. 환율은 대략 알고 있으니 이런 짝은 기계로 가려낼 수 있다.
  예전 글 1,325건을 훑으니 환산 49쌍 가운데 5곳(글 4건)이 실제로 틀려 있었다.
"""
from __future__ import annotations

import re
from typing import Any

# 외화 1단위가 몇 원인가 — 여러 해를 덮도록 넉넉히. 열 배·백 배 어긋난 것만 잡으면 된다.
WON_PER = {"달러": (900, 2200), "유로": (1000, 2600), "위안": (130, 300), "엔": (6, 15)}
_UNIT = r"(?:[십백천]?[만억조]|천|백)"
_AMOUNT = rf"\d[\d,.]*\s*{_UNIT}?(?:\s*\d[\d,.]*\s*{_UNIT})*"
# '…달러(약 …원)' 또는 '…달러, 약 …원'. 쉼표로 이은 것은 '약·우리 돈' 이 있어야 환산으로 본다(나란히 적은 다른 금액일 수 있다).
_PAIR = re.compile(
    rf"(?P<fx>{_AMOUNT})\s*(?:여\s*)?(?P<cur>달러|유로|위안|엔)"
    rf"(?:\s*\(\s*(?:우리\s*돈(?:으로)?|한국\s*돈(?:으로)?|한화(?:로)?|원화(?:로)?)?\s*(?:약\s*)?(?P<won>{_AMOUNT})"
    rf"(?:\s*[~∼-]\s*(?P<upto>{_AMOUNT}))?\s*(?:여\s*)?원(?:\s*(?:규모|가량|정도|안팎|수준))?\s*\)"
    rf"|\s*,\s*(?:(?:우리\s*돈(?:으로)?|한화(?:로)?|원화(?:로)?)\s*(?:약\s*)?|약\s*)(?P<won2>{_AMOUNT})\s*(?:여\s*)?원)")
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
                fx, won = amount(m["fx"]), amount(m["upto"] or m["won"] or m["won2"])     # '6~7조' 는 뒤쪽에 단위가 있다
            except ValueError:
                continue
            lo, hi = WON_PER[m["cur"]]
            if fx > 0 and not lo <= won / fx <= hi and m.group(0) not in out:
                out.append(m.group(0))
    return out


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
