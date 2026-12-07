"""07 시사점에 곁들이는 '현재 제도 메모' — 영상 밖 정보라서 날짜가 지나면 스스로 빠진다.

왜 필요한가
  모델의 지식은 학습 시점에 멈춰 있다. 2025년 9월에 끝난 미국 전기차 구매공제(30D)를
  아직 있는 것처럼 쓰거나, 2026년 7월에 바뀐 대미 관세를 모르는 채로 시사점을 쓰면
  분석이 틀린 전제 위에 선다. 그래서 통상현황 페이지(site/trade)에서 1차 출처로 확인한
  사실 몇 줄을 날짜와 함께 넘긴다.

안전장치
  · 항목마다 valid_until — 그날이 지나면 자동으로 빠진다(유예 만료일·공청회 같은 시한부 사실).
  · AS_OF 가 MAX_AGE_DAYS 보다 오래되면 블록 전체를 넣지 않는다 — 낡은 사실은 없느니만 못하다.
    (그때는 파이프라인 로그에 한 줄 경고가 남는다. 통상현황을 갱신하면서 함께 고치면 된다.)
  · 모델에게는 '영상과 직접 이어질 때만, 영상 밖 정보임을 밝히고 07 에서만' 쓰라고 지시한다.
  · 자막 없는 리포트의 환각 수치 검사(unsupported_numbers)는 이 메모에 적힌 수치를 근거로 인정한다.

갱신 방법
  통상현황 페이지를 고칠 때 같은 내용을 여기도 고치고, AS_OF 를 변경 이력과 같은 날짜로 올린다.
"""
from __future__ import annotations

from datetime import date

AS_OF = "2026-12-07"
MAX_AGE_DAYS = 45

# (사실, valid_until) — valid_until 이 None 이면 AS_OF 기준 나이 제한만 받는다.
FACTS: list[tuple[str, str | None]] = [
    ("미국 전기차 구매 세액공제(30D)는 2025년 9월 30일에 끝났다. 배터리 생산 세액공제(45X·AMPC)는 "
     "남아 있지만, 금지 외국 기관(FEOC)의 소재·부품 비중이 기준을 넘으면 받지 못한다.", None),
    ("한국산 제품의 대미 관세는 2026년 7월 24일부터 무역법 301조로 기본 관세를 포함해 합계 12.5%가 "
     "기준이다(배터리 셀·모듈 포함, 핵심광물 원료는 면제, 자동차·철강·반도체 같은 232조 품목은 별도).",
     None),
    ("2026년 11월 25일 미국 무역대표부가 과잉생산 301조로 한국산 전 품목에 기존 관세 포함 합계 최대 "
     "15%를 제안했다. 확정 전이며 2027년 1월 공청회를 거친다.", "2027-03-31"),
    ("중국의 2025년 10월 수출통제(리튬이온전지·인조흑연 음극재·희토류 역외적용 등)는 시행되지 않은 채 "
     "2027년 1월 10일까지 유예돼 있다. 2025년 4월의 중희토류 허가제는 계속 적용 중이다.",
     "2027-01-10"),
    ("한국 국내생산세액공제(이차전지·전기차·반도체 등 7개 분야)가 2026년 12월 2일 국회를 통과해 "
     "2027년부터 적용된다. 공제단가는 2027년 초 시행령으로 정하고, 직접환급은 빠졌다.", None),
    ("EU 배터리 여권은 2027년 2월 18일부터 의무다. 전기차 배터리 탄소발자국 신고는 계산법 "
     "위임법이 아직 채택되지 않아 시작 전이다.", None),
]


def _d(s: str) -> date:
    return date.fromisoformat(s)


def active_facts(today: date | None = None) -> list[str]:
    """오늘 쓸 수 있는 사실만. 메모 전체가 낡았으면 빈 목록."""
    today = today or date.today()
    if (today - _d(AS_OF)).days > MAX_AGE_DAYS:
        return []
    return [f for f, until in FACTS if until is None or today <= _d(until)]


def is_stale(today: date | None = None) -> bool:
    today = today or date.today()
    return (today - _d(AS_OF)).days > MAX_AGE_DAYS


def background_block(today: date | None = None) -> str:
    """프롬프트에 붙일 메모. 쓸 사실이 없으면 빈 문자열."""
    facts = active_facts(today)
    if not facts:
        return ""
    lines = "\n".join(f"· {f}" for f in facts)
    return (
        f"\n\n[현재 제도 메모 — 영상 밖 정보, {AS_OF} 확인]\n{lines}\n"
        "※ 이 메모는 07 시사점에서만, 영상 내용과 <직접 이어질 때만> 쓴다. 쓸 때는 "
        "'현재 제도로는'처럼 영상 밖 정보임을 드러낸다. 01~06 본문에는 넣지 않는다. "
        "영상 내용이 이 메모와 어긋나면 영상 내용은 그대로 전하고, 07 에서 짧게 짚기만 한다."
    )
