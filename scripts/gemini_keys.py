"""Gemini 키 돌려쓰기 — 한 키의 하루 한도가 바닥나면 다음 키로 넘어간다.

왜 있는가
  <영상 직접 분석>은 Gemini 고유 기능이라 다른 경로로 대체할 수 없어서, 여기가 막히면 전체가 막힌다.
  등록한 키가 여러 개면 막힌 키를 버리고 다음 키로 이어 간다.

  ※ 구글은 한도를 키가 아니라 <프로젝트마다·모델마다> 센다. 같은 프로젝트에서 키를 더 만들어도 한도는 하나다.
    처리량이 정말 모자라면 유료 등급으로 올리는 것이 정식 방법이다(README '키·한도' 참고).

등록 방법 (저장소 Settings → Secrets and variables → Actions)
  KTH_01_GEMINI_API_KEY      ← 지금까지 쓰던 것. 그대로 두면 된다
  KTH_01_GEMINI_API_KEY_2    ← 두 번째부터는 뒤에 번호를 붙인다
  KTH_01_GEMINI_API_KEY_3
  ...

  한 줄에 쉼표로 여러 개를 넣어도 된다(GEMINI_API_KEYS).
"""
from __future__ import annotations

from key_ring import KeyRing

MAX_KEYS = 10
_ring = KeyRing("GEMINI_API_KEY", max_keys=MAX_KEYS, csv_env="GEMINI_API_KEYS", noun="소진")


def load() -> list[str]:
    return _ring.keys()


def count() -> int:
    return _ring.count()


def current() -> str:
    """지금 쓸 키. 하나도 없으면 빈 문자열."""
    return _ring.current()


def label() -> str:
    """로그용 표시 — 키 값은 절대 찍지 않는다."""
    return _ring.label()


def spend_and_rotate() -> bool:
    """지금 키를 '한도 소진'으로 표시하고 다음 키로 넘어간다.

    넘어갈 키가 있으면 True. 전부 바닥났으면 False — 호출자는 그때 접으면 된다.
    """
    return _ring.rotate()


def summary() -> str:
    return _ring.summary()
