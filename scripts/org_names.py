"""기관·부처 명칭 레지스트리 — 바뀐 이름을 옛 이름으로 쓰는 사고를 막기 위한 기준표.

왜 필요한가
  2026-08-06, 리포트에 '기획재정부'라고 적었는데 이 부처는 2026-01-02 부로
  '재정경제부'로 바뀌어 있었다. 명칭 오류는 신뢰를 크게 깎으므로 별도 장치를 둔다.

원칙
  · 여기에는 <교차 확인된 것만> 넣는다. 확실하지 않으면 넣지 않는다.
    (넣지 않으면 검사기가 잡지 못할 뿐이지만, 잘못 넣으면 멀쩡한 이름을 틀렸다고 한다)
  · 각 항목에 확인 근거와 확인 날짜를 남긴다.
  · 새 개편이 있을 때마다 여기만 고치면 생성·검사 양쪽에 함께 반영된다.

사용처
  1) generate_report 의 프롬프트에 주입 — 생성 단계에서 예방
  2) check_names.py — 이미 만들어진 리포트를 전수 검사 (CI에서 실행)
"""
from __future__ import annotations

import re

# (옛 이름, 현재 이름, 시행일, 확인 근거)
# 시행일이 불확실하면 "" 로 두고 근거에 그 사실을 적는다.
RENAMED: list[tuple[str, str, str, str]] = [
    ("기획재정부", "재정경제부", "2026-01-02",
     "경향신문·나무위키(재정경제부) 교차 확인 / 2026-08-06 확인. "
     "동시에 기획예산처가 분리 신설됨"),
    ("산업통상자원부", "산업통상부", "2025-10-01",
     "뉴시스·기후에너지경제·나무위키(산업통상부) 교차 확인 / 2026-08-06 확인"),
    ("환경부", "기후에너지환경부", "2025-10-01",
     "위키백과·신&김 뉴스레터·뉴시스 교차 확인 / 2026-08-06 확인. "
     "산업부 산하 공공기관 21곳이 이관됨"),
    ("여성가족부", "성평등가족부", "",
     "행정안전부 보도자료 요약·더리포트 교차 확인 / 2026-08-06 확인. 시행일 미확인"),
    ("방송통신위원회", "방송미디어통신위원회", "",
     "행정안전부 보도자료 요약·더리포트 교차 확인 / 2026-08-06 확인. 시행일 미확인"),
    ("통계청", "국가데이터처", "",
     "행정안전부 보도자료 요약·더리포트 교차 확인 / 2026-08-06 확인. "
     "총리 소속 '처'로 승격. 시행일 미확인"),
    ("특허청", "지식재산처", "",
     "행정안전부 보도자료 요약·더리포트 교차 확인 / 2026-08-06 확인. "
     "총리 소속 '처'로 승격. 시행일 미확인"),
    # 배터리 업계 사명 변경
    ("포스코케미칼", "포스코퓨처엠", "2023-03",
     "사명 변경 공시 / 2026-08-06 확인"),
    ("한국아트라스비엑스", "한국앤컴퍼니", "2021-04-01",
     "한국앤컴퍼니 공식 보도자료·엠투데이·신아일보 교차 확인 / 2026-08-06 확인. "
     "지주사 한국앤컴퍼니가 흡수합병, 납축전지 사업은 ES사업본부로 편입"),
    ("한국아트라스BX", "한국앤컴퍼니", "2021-04-01",
     "위와 같은 건. 영문 약칭 표기도 함께 등록"),
    ("쇼와덴코", "레조낙", "2023-01-01",
     "MarkLines·Resonac 연혁 교차 확인 / 2026-08-07 확인. "
     "쇼와덴코 + 히타치화성(→쇼와덴코머티리얼즈)이 통합해 레조낙(Resonac) 출범. "
     "흑연 전극·음극재 등 배터리 소재 사업"),
    ("히타치화성", "레조낙", "2023-01-01",
     "위와 같은 건. 쇼와덴코가 2020년 인수 후 쇼와덴코머티리얼즈로 바꿨다가 레조낙으로 통합"),
]

# 옛 이름이 새 이름의 일부인 경우(예: '환경부' ⊂ '기후에너지환경부')
# 단순 문자열 검색으로는 새 이름을 쓴 문장까지 잡아 버린다.
# 검사할 때 이 목록의 표현이 앞뒤에 있으면 오탐으로 보고 넘긴다.
_SAFE_CONTEXT: dict[str, tuple[str, ...]] = {
    "환경부": ("기후에너지환경부",),
    "통계청": ("국가통계청",),
}


# 한 곳이 둘로 나뉜 경우 — 어느 쪽 일인지 기계로는 가릴 수 없으니, 옛 이름 옆에는 둘 다 적는다.
#   2026-12-24: 기획예산처가 맡은 기금 이야기에 '기획재정부'가 나왔다. '현 재정경제부'만 적으면 틀린 설명이 된다.
_SPLIT = {"기획재정부": "재정경제부·기획예산처"}


# 자동 자막이 소리대로 잘못 적는 이름 → 바른 표기. <뜻이 하나뿐인 것>만 넣는다.
#   2026-12-22: 자막으로 만든 글 72건의 회사 이름 121개 중 4개가 이랬고, 예전 글에도 '엔트로픽'이 35건 있었다.
MISHEARD: tuple[tuple[str, str], ...] = (
    (r"하나\s?(에어로스페이스|오션|솔루션|시스템|비전|엔진|모멘텀)", r"한화\1"),
    (r"엔트로픽|엔스로픽|앤스로픽|안트로픽|인트로픽", "앤트로픽"),
    (r"펩리스", "팹리스"),
    (r"평택\s?펩", "평택 팹"),
    (r"엔캠", "엔켐"),
    (r"에스케이\s?하이닉스", "SK하이닉스"),
    (r"오픈\s?에이아이", "오픈AI"),
    (r"삼성\s?에스디아이", "삼성SDI"),
    (r"엘지\s?(에너지\s?솔루션|화학|전자)", r"LG\1"),
    # 2026-12-23 지난 영상 첫 실행의 글 49편에서 찾은 것 — 소리대로 적힌 말과 외래어 표기
    (r"픽\s?아웃", "피크아웃"),
    (r"주주\s?서안", "주주서한"),
    (r"벨류", "밸류"),
    (r"업박자", "엇박자"),
    (r"안 힘을 (쓰|다하|쏟)", r"안간힘을 \1"),
    (r"수돗꼭지", "수도꼭지"),
    (r"뉴욕\s?타임즈", "뉴욕타임스"),
    (r"옥스포드", "옥스퍼드"),
    (r"캠브리지", "케임브리지"),
    # 2026-12-24: 같은 이름의 다른 사람이 있을 수 있어 직함이 붙을 때만
    (r"이영일(?=\s?(?:경제부총리|부총리|재정경제부|재경부))", "이형일"),
)


def fix_misheard(obj):
    """잘못 들은 이름을 바로잡은 새 값(문자열·목록·사전 모두)."""
    if isinstance(obj, str):
        for wrong, right in MISHEARD:
            obj = re.sub(wrong, right, obj)
        return obj
    if isinstance(obj, dict):
        return {k: fix_misheard(v) for k, v in obj.items()}
    return [fix_misheard(v) for v in obj] if isinstance(obj, list) else obj


def outdated_names() -> list[tuple[str, str]]:
    """(옛 이름, 현재 이름) 목록."""
    return [(old, new) for old, new, _, _ in RENAMED]


def _both_names_forms(old: str, new: str) -> tuple[str, ...]:
    """옛 이름과 새 이름을 나란히 적은 '병기' 표기들.

    원문이 옛 이름으로 말했을 때는 이렇게 병기하는 것이 옳다(프롬프트도 그렇게 지시하고,
    check_names.py --fix 도 이 형태로 고친다). 그러니 병기는 오류로 잡으면 안 된다.
    """
    return (
        f"{old}(현 {new})", f"{old}(현재 {new})", f"{old}(지금 {new})", f"{old}(현 {_SPLIT.get(old, new)})",
        f"{new}(옛 {old})", f"{new}(구 {old})", f"{new}(전 {old})",
    )


def is_still_outdated(text: str, old: str, new: str) -> bool:
    """(옛 이름, 현재 이름) 한 쌍에 대해, 병기·안전 문맥을 걷어내고도 옛 이름이
    맨살로 남아 있는지 판정한다. find_outdated() 와 check_names.py --fix 가
    반드시 이 함수 하나만 써야 한다.

    예전에는 --fix 가 '새 이름이 파일 어딘가에 있으면 이미 괜찮다'는 훨씬
    엉성한 조건(new in h)으로 지레 포기했다. 그런데 '재정경제부(기획재정부에서
    명칭 변경)'처럼 새 이름도 이미 섞여 있으면서 옛 이름은 정해진 병기 형식이
    아닌 경우가 실제로 있었다(2026-09) — find_outdated 는 정확히 위반으로
    잡는데 --fix 는 "0개 교정"으로 손을 놓아, 같은 문제가 CI 를 계속 막았다.
    """
    if old not in text:
        return False
    masked = text
    # 1) 병기 표기는 정상이므로 먼저 지운다
    for form in _both_names_forms(old, new):
        masked = masked.replace(form, "")
    # 2) 새 이름 안에 옛 이름이 통째로 들어 있는 경우(예: '환경부' ⊂ '기후에너지환경부')
    for safe in _SAFE_CONTEXT.get(old, ()) + (new,):
        if old in safe:
            masked = masked.replace(safe, "")
    return old in masked


def with_new_name(obj):
    """옛 이름만 적힌 곳을 '옛이름(현 새이름)'으로 바꾼 새 값(문자열·목록·사전 모두). 이미 함께 적었거나 새 이름의 일부면 그대로 둔다."""
    if isinstance(obj, str):
        for old, new, _, _ in RENAMED:
            if is_still_outdated(obj, old, new):
                keep = (*_both_names_forms(old, new), *(s for s in (*_SAFE_CONTEXT.get(old, ()), new) if old in s))
                either = re.compile("|".join(map(re.escape, sorted(keep, key=len, reverse=True))) + "|" + re.escape(old))
                obj = either.sub(lambda m, o=old, n=_SPLIT.get(old, new): f"{o}(현 {n})" if m[0] == o else m[0], obj)
        return obj
    if isinstance(obj, dict):
        return {k: with_new_name(v) for k, v in obj.items()}
    return [with_new_name(v) for v in obj] if isinstance(obj, list) else obj


def find_outdated(text: str) -> list[tuple[str, str]]:
    """본문에서 옛 명칭을 찾아 (옛 이름, 현재 이름) 목록으로 돌려준다."""
    return [(old, new) for old, new, _, _ in RENAMED if is_still_outdated(text, old, new)]


def prompt_block() -> str:
    """생성 프롬프트에 넣을 명칭 주의 문구."""
    lines = [f"  · {old} → {new}" + (f" ({when} 변경)" if when else "")
             for old, new, when, _ in RENAMED]
    return (
        "\n[기관·기업 명칭 — 반드시 지킬 것]\n"
        "· 아래는 이름이 바뀐 기관·기업이다. 현재 명칭으로 쓴다.\n"
        + "\n".join(lines) + "\n"
        "· 영상이 옛 명칭으로 말했다면 '옛이름(현 새이름)' 형태로 병기한다.\n"
        "· 기획재정부는 2026년 1월 둘로 나뉘었다. 경제정책·세금·국채·환율은 재정경제부, 예산·기금은 기획예산처다. 하는 일에 맞는 쪽을 쓴다.\n"
        "· 위 목록에 없는 기관·기업의 명칭은 <영상에서 언급된 그대로> 쓴다.\n"
        "  확실하지 않은 이름을 임의로 바꾸거나 새로 만들어 내지 않는다.\n"
    )


if __name__ == "__main__":
    print(prompt_block())
    print(f"등록된 명칭 변경: {len(RENAMED)}건")
