"""OpenAI — Gemini·GitHub Models 가 모두 막혔을 때 쓰는 마지막 예비 경로.

왜 마지막인가
  유일하게 <돈이 드는> 경로다. 앞의 둘은 무료 한도 안에서 도는데 여기는
  호출마다 과금되므로, 앞이 다 막혔을 때만 쓴다.

무엇을 못 하는가
  유튜브 영상을 <직접> 보지 못한다. 그건 구글 서버가 영상을 가져오는
  Gemini 고유 기능이라, 자막·설명이 없는 영상은 끝까지 Gemini 몫이다.
  여기서는 '자막·설명글이 있는 영상의 텍스트 처리'만 넘겨받는다.

등록 (저장소 Settings → Secrets and variables → Actions)
  KTH_01_OPENAI_API_KEY      ← 하나만 쓸 거면 이 이름 하나로 충분하다
  KTH_01_OPENAI_API_KEY_2    ← 둘 이상이면 뒤에 번호를 붙인다 (gemini_keys.py 와 같은 규칙)
  KTH_01_OPENAI_API_KEY_3
  ...
  ※ KEY1·KEY2 처럼 밑줄 없이 붙이면 인식되지 않는다 — 반드시 KEY_2 형태.

  한 키가 한도·잔액으로 막히면(401·429) 다음 키로 갈아탄다. 서로 다른
  조직/결제 계정에서 발급해야 한도가 따로 잡힌다 — 같은 계정의 키를
  여러 개 만들어 봐야 한도(잔액)는 하나다.

키가 없어도 파이프라인은 지금과 똑같이 돈다(예비 경로가 하나 적을 뿐이다).
"""
from __future__ import annotations

import json
import os
import sys

from key_ring import KeyRing

ENDPOINT = "https://api.openai.com/v1/chat/completions"

# 자막 요약·관련성 판정에는 작은 모델로 충분하다. 비용이 곧 이 경로의 제약이다.
# 2026-11-13 같은 실전 과제(방송 자막 요약)로 비교: gpt-4o-mini 3.7초·건당 약 $0.0007·핵심 수치 3/3·환각 0건,
# 기존 gpt-4.1-mini 는 약 $0.0019 에 수치 하나를 놓치고 하나를 지어냈다. gpt-6-luna 는 비용이 비슷한데
# 출력 토큰을 4배 쓰고 2배 느리다. 바꾸기 전에 scripts/model_benchmark.py 로 다시 재 보라.
DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
TIMEOUT_SEC = int(os.getenv("OPENAI_TIMEOUT_SEC", "180"))
MAX_KEYS = 10

# 연속 실패하면 접는다 — 키가 전부 틀렸거나 잔액이 없으면 매번 같은 이유로 실패한다.
FAIL_LIMIT = 3
_fails = 0

# 이번 실행에서 이 경로를 몇 번 썼는지. 과금되는 경로라 로그에 남긴다.
_used = 0

_ring = KeyRing("OPENAI_API_KEY", max_keys=MAX_KEYS)


class OpenAIUnavailable(Exception):
    """이 경로를 쓸 수 없다 — 호출자는 원래 오류를 그대로 올리면 된다."""


def key_count() -> int:
    return _ring.count()


def token() -> str:
    return _ring.current()


def _label() -> str:
    return _ring.label()


def summary() -> str:
    return _ring.summary()


def _rotate() -> bool:
    """지금 키를 막힌 것으로 표시하고 다음 키로 넘어간다. 더 없으면 False."""
    global _fails
    if _ring.rotate():
        _fails = 0
        return True
    return False


def available() -> bool:
    if _fails >= FAIL_LIMIT or not token():
        return False
    try:
        import requests  # noqa: F401
    except ImportError:
        return False
    return True


def usage() -> int:
    return _used


def generate(prompt: str) -> str:
    """프롬프트를 넘기고 JSON 문자열을 받는다.

    키가 여러 개면 401(키 오류)·429(한도·잔액)에서 다음 키로 갈아타며,
    전부 막혔을 때만 예외를 올린다.
    """
    global _fails, _used
    import requests

    while True:
        if not available():
            raise OpenAIUnavailable("키가 없거나 연속 실패로 접었습니다")
        try:
            res = requests.post(
                ENDPOINT,
                headers={"Authorization": f"Bearer {token()}",
                         "Content-Type": "application/json"},
                json={"model": DEFAULT_MODEL,
                      "messages": [{"role": "user", "content": prompt}],
                      "response_format": {"type": "json_object"},
                      "temperature": 0.4},
                timeout=TIMEOUT_SEC,
            )
        except Exception as exc:  # noqa: BLE001
            _fails += 1
            raise OpenAIUnavailable(f"요청 실패 — {exc.__class__.__name__}") from exc

        if res.status_code in (401, 429):
            # 이 키로는 더 못 간다 — 틀렸거나(401) 한도·잔액이 없다(429).
            # 다음 키가 있으면 갈아타고, 없으면 지금까지와 같이 예외를 올린다.
            if _rotate():
                print(f"  [예비] OpenAI HTTP {res.status_code} — {_label()} 로 갈아탑니다",
                      file=sys.stderr)
                continue
            # ※ 401 응답 본문에는 키 일부가 (가려진 채) 실린다 — 공개 저장소의 Actions 로그에 남기지 않는다
            #   (2026-12-07: 평가 워크플로 로그에 "Incorrect API key provided: sk-…" 가 그대로 찍혔다).
            detail = "" if res.status_code == 401 else res.text[:200].replace("\n", " ")
            hint = " — 키가 잘못됐습니다" if res.status_code == 401 else " — 한도 또는 잔액을 확인하세요"
            raise OpenAIUnavailable(f"HTTP {res.status_code}{hint} {detail}")

        if res.status_code != 200:
            _fails += 1
            # 401 이 아닌 오류 본문에는 키가 실리지 않는다(401 은 위에서 따로 처리).
            detail = res.text[:200].replace("\n", " ")
            raise OpenAIUnavailable(f"HTTP {res.status_code} {detail}")

        try:
            text = res.json()["choices"][0]["message"]["content"]
        except (KeyError, IndexError, ValueError, json.JSONDecodeError) as exc:
            _fails += 1
            raise OpenAIUnavailable("응답을 읽지 못했습니다") from exc

        _fails = 0
        _used += 1
        print(f"  [예비] OpenAI({DEFAULT_MODEL})로 처리했습니다 — {len(text):,}자",
              file=sys.stderr)
        return text

