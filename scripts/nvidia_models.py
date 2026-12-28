"""NVIDIA(NIM) — 텍스트 처리의 예비 경로. Gemini 한도가 바닥났을 때만 쓴다.

순서 (사용자 지정, 2026-11-15 · 2026-12-07 갱신)
  Gemini(주력) → 한도 소진 시 GitHub Models(기본 꺼 둠) → NVIDIA. OpenAI 는 쓰지 않는다.
  유튜브 영상을 <직접> 보는 것은 구글 서버가 영상을 가져오는 Gemini 고유
  기능이라, 자막·설명이 없는 영상은 끝까지 Gemini 몫이다. 이 경로는
  '자막·설명글이 있는 영상의 텍스트 처리'만 넘겨받는다.

등록 (저장소 Settings → Secrets and variables → Actions)
  KTH_01_NVIDIA_API_KEY      ← 하나만 쓸 거면 이 이름 하나로 충분하다
  KTH_01_NVIDIA_API_KEY_2    ← 둘 이상이면 뒤에 번호를 붙인다 (다른 키 모듈과 같은 규칙)
  KTH_01_NVIDIA_API_KEY_3
  ...
  ※ KEY1·KEY2 처럼 밑줄 없이 붙이면 인식되지 않는다 — 반드시 KEY_2 형태.

  한 키가 한도·잔액으로 막히면(401·429) 다음 키로 갈아탄다.

build.nvidia.com(NIM API 카탈로그) 키는 OpenAI 호환 형식(chat/completions)의
엔드포인트를 쓴다 — 형식만 같을 뿐 OpenAI 계정·키와는 무관하다.

키가 없어도 파이프라인은 지금과 똑같이 돈다(예비 경로가 하나 적을 뿐이다).
"""
from __future__ import annotations

import json
import re
import time
import os
import sys

from key_ring import KeyRing

ENDPOINT = "https://integrate.api.nvidia.com/v1/chat/completions"

# 물어볼 모델. 앞에서부터 묻고, 답이 없으면 다음으로 넘어간다. 이름 뒤 ~off 는 '생각하기'를 끄고 묻는다는 표시다.
# 무료 서버의 모델은 예고 없이 멈추거나 사라진다. 하나만 믿었다가 여러 번 당했다(10/28 단종, 12/7 시간 초과).
#   2026-12-28: bolt-e4b 가 한 줄짜리 요청에도 60초 동안 답이 없어, 주간 통상 점검의 요약이 12/21 부터 비어 있었다.
#   이 경로가 하는 일 두 가지로 14개를 재고, 나은 것은 여러 번 재서 골랐다(model-benchmark.yml 의 spare-watch · spare-long):
#     소식 30건 한 줄 요약 — super-vl-120b~off 12~20초·28~30건(여섯 번 모두 성공, 문장도 가장 낫다)
#                            inkling-2-mini 56~88초·27~29건 / nano-omni~off 8~12초·29건(대신 '규정 수정 발표'처럼 토막말)
#     자막 3만 자 리포트   — 아직 믿을 만하지 않다. super-vl 세 번 중 한 번, inkling 두 번 중 한 번만 온전했다(nano-omni 는 한 번 재서 온전)
#   나머지는 90초 안에 답이 없거나(bolt-e4b·minimax·kimi·step-5·laguna·inkling-2-small), 되다 말다 하거나(qwen4·glm-5.3), 제목을 그대로
#   되돌려주었다(lightning). 생각하기를 켜 두면 생각하는 데 글자를 다 써서 90초 안에 끝내지 못한다.
#   바꿀 때는 카탈로그 목록이 아니라 위 시험으로 고른다.
MODELS = ["nvidia/nemotron-3.5-super-vl-120b-a12b~off", "thinkingmachines/inkling-2-mini",
          "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning~off"]
DEFAULT_MODEL = os.getenv("NVIDIA_MODEL") or MODELS[0]
# 2026-11-13: 180초 기본값 때문에 응답 없는 요청 하나가 3분을 통째로 붙잡았다(ReadTimeout 뒤 Gemini 로 감).
# 90초로 줄인다. 너무 줄이면 긴 리포트 생성이 정상인데도 잘리므로 60초까지는 내리지 않는다.
# 2026-11-13 실행: 프롬프트 8천~1만 자에도 90초를 다 채우고 실패(2회) + 503(1회) — 한 번도 응답하지 못했다.
# 응답할 때는 수 초 안에 오므로 60초로 줄이고, 아래 FAIL_LIMIT 도 2회로 줄여 실행당 낭비를 최대 2분으로 묶는다.
TIMEOUT_SEC = int(os.getenv("NVIDIA_TIMEOUT_SEC", "60"))
# 2026-11-15: 타임아웃이 계속된 진짜 이유는 '응답 전체를 한 번에' 기다렸기 때문으로 보인다.
# 리포트 한 건은 출력이 수천 토큰이라 생성에만 1분이 넘는데, 그동안 한 글자도 안 오니 읽기 타임아웃에 걸렸다
# (벤치마크는 출력이 짧아 통과했다). 스트리밍으로 받으면 TIMEOUT_SEC 는 '조각 사이 간격'에만 적용되고,
# 전체 길이는 TOTAL_SEC 로 따로 묶는다.
# 한 모델에 쓰는 시간은 90초까지. 세 모델이 다 막히면 그 실행에서는 접는다(FAIL_LIMIT=1).
TOTAL_SEC = int(os.getenv("NVIDIA_TOTAL_SEC", "90"))
MAX_KEYS = 10

# 연속 실패하면 접는다 — 키가 전부 틀렸거나 잔액이 없으면 매번 같은 이유로 실패한다.
FAIL_LIMIT = 1
_fails = 0

# 이번 실행에서 이 경로를 몇 번 썼는지, 어느 모델이 답했는지(다음부터는 그 모델에게 먼저 묻는다).
_used = 0
_picked = ""

_ring = KeyRing("NVIDIA_API_KEY", max_keys=MAX_KEYS)


class NvidiaUnavailable(Exception):
    """이 경로를 쓸 수 없다 — 호출자는 원래 오류를 그대로 올리면 된다."""


class _KeyTrouble(NvidiaUnavailable):
    """키가 틀렸거나(401) 한도가 찼다(429)."""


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


def list_models() -> list[str]:
    """이 키로 지금 실제 쓸 수 있는 모델 id 목록.

    NIM 카탈로그는 모델을 수시로 은퇴시킨다 — DEFAULT_MODEL 을 문서·추측으로
    적어 두면 또 '모델이 사라진 줄 모르고 계속 틀리는' 일이 반복된다
    (2026-10-28 에 llama-3.2-90b-vision-instruct 는 타임아웃, 그다음 고른
    llama-3.1-8b-instruct 는 8월에 이미 단종돼 있었다). 실패했을 때 이 목록을
    찍어, 다음 모델은 추측이 아니라 지금 살아 있는 것 중에서 고르게 한다.
    """
    import requests
    res = requests.get("https://integrate.api.nvidia.com/v1/models",
                       headers={"Authorization": f"Bearer {token()}"}, timeout=30)
    res.raise_for_status()
    return sorted(m.get("id", "") for m in res.json().get("data", []))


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


def _read_body(res) -> str:
    """스트림(SSE)이면 조각을 이어 붙이고, 아니면 일반 JSON 응답으로 읽는다."""
    ctype = (getattr(res, "headers", None) or {}).get("content-type", "")
    if "event-stream" not in ctype.lower():
        return res.json()["choices"][0]["message"]["content"] or ""
    start, parts = time.time(), []
    for raw in res.iter_lines():
        if time.time() - start > TOTAL_SEC:
            raise NvidiaUnavailable(f"응답이 {TOTAL_SEC}초를 넘겼습니다")
        line = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else (raw or "")
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            break
        try:
            choice = (json.loads(data).get("choices") or [{}])[0]
        except json.JSONDecodeError:
            continue
        piece = (choice.get("delta") or {}).get("content")
        if piece:
            parts.append(piece)
    return "".join(parts)


def _order(model: str | None) -> list[str]:
    """물어볼 차례. 모델을 집어 주면 그것만, 아니면 이번 실행에서 답한 적 있는 모델부터."""
    if model:
        return [model]
    return list(dict.fromkeys(m for m in (_picked, DEFAULT_MODEL, *MODELS) if m))


def generate(prompt: str, model: str | None = None) -> str:
    """프롬프트를 넘기고 응답 문자열을 받는다. model 을 안 주면 MODELS 를 차례로 묻는다.

    전부 답이 없을 때만 예외를 올리고, 그 뒤로 이번 실행에서는 접는다(FAIL_LIMIT) — 최악이라도 한 번, 3분 남짓이다.
    """
    global _fails, _used, _picked
    if not available():
        raise NvidiaUnavailable("키가 없거나 연속 실패로 접었습니다")
    names = _order(model)
    for i, name in enumerate(names):
        try:
            text = _ask(prompt, name)
        except _KeyTrouble:
            raise                               # 키 문제는 모델을 바꿔도 같다
        except NvidiaUnavailable as exc:
            if i + 1 < len(names):
                print(f"  [예비] NVIDIA {name} — {exc} · 다음 모델에게 묻습니다", file=sys.stderr)
                continue
            _fails += 1
            raise
        _fails = 0
        _used += 1
        if not model:
            _picked = name
        print(f"  [예비] NVIDIA({name})로 처리했습니다 — {len(text):,}자", file=sys.stderr)
        return text
    raise NvidiaUnavailable("물어볼 모델이 없습니다")


def _ask(prompt: str, name: str) -> str:
    """모델 하나에 묻는다. 키가 여러 개면 401(키 오류)·429(한도·잔액)에서 다음 키로 갈아탄다.

    ※ response_format 을 강제하지 않는다. NIM 뒤에 서로 다른 모델이 있어
      json_object 모드 지원 여부가 모델마다 다르다 — 지원 안 하는 모델에
      보내면 그 요청 자체가 400 으로 거부된다. 우리 프롬프트(JSON_SPEC)가
      이미 JSON 만 출력하라고 지시하고, 호출부가 ```fence 를 벗겨 내며
      파싱하므로 강제하지 않아도 동작한다(gh_models.py 와 같은 방식).
    """
    import requests

    mdl, _, off = name.partition("~")
    body = {"model": mdl,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.4,
            "max_tokens": 8192,
            "stream": True}
    if off:
        body["chat_template_kwargs"] = {"enable_thinking": False}
    while True:
        try:
            res = requests.post(
                ENDPOINT,
                headers={"Authorization": f"Bearer {token()}",
                         "Content-Type": "application/json"},
                json=body, timeout=TIMEOUT_SEC, stream=True,
            )
        except Exception as exc:  # noqa: BLE001
            raise NvidiaUnavailable(f"요청 실패 — {exc.__class__.__name__}") from exc

        if res.status_code in (401, 429):
            # 이 키로는 더 못 간다 — 틀렸거나(401) 한도·잔액이 없다(429).
            # 다음 키가 있으면 갈아타고, 없으면 지금까지와 같이 예외를 올린다.
            if _rotate():
                print(f"  [예비] NVIDIA HTTP {res.status_code} — {_label()} 로 갈아탑니다",
                      file=sys.stderr)
                continue
            # ※ 401 응답 본문에는 키 일부가 (가려진 채) 실린다 — 공개 저장소의 Actions 로그에 남기지 않는다
            #   (2026-12-07: 평가 워크플로 로그에 "Incorrect API key provided: sk-…" 가 그대로 찍혔다).
            detail = "" if res.status_code == 401 else res.text[:200].replace("\n", " ")
            hint = " — 키가 잘못됐습니다" if res.status_code == 401 else " — 한도 또는 잔액을 확인하세요"
            raise _KeyTrouble(f"HTTP {res.status_code}{hint} {detail}")

        if res.status_code != 200:
            # 401 이 아닌 오류 본문에는 키가 실리지 않는다(401 은 위에서 따로 처리). 다만 404 에는 계정 식별자가 있다 — 공개 로그라 가린다
            detail = re.sub(r"account '[^']*'?", "account '…'", res.text.replace("\n", " "))[:200]
            raise NvidiaUnavailable(f"HTTP {res.status_code} {detail}")

        try:
            text = _read_body(res)
        except NvidiaUnavailable:
            raise
        except (KeyError, IndexError, ValueError, TypeError, json.JSONDecodeError) as exc:
            raise NvidiaUnavailable("응답을 읽지 못했습니다") from exc
        except Exception as exc:  # noqa: BLE001 — 스트림 도중 끊김·타임아웃
            raise NvidiaUnavailable(f"응답 도중 끊김 — {exc.__class__.__name__}") from exc
        if not text.strip():
            raise NvidiaUnavailable("빈 응답")
        return text


# list_models() 가 돌려주는 목록에는 이 계정에서 실제로 호출 가능한지가 없다 —
# 카탈로그엔 있어도 "Function ... Not found for account" 404 로만 드러난다
# (2026-10-28 에 mistral-7b-instruct-v0.3 가 이 경우였다). 모델 하나를 추측해
# 왕복하는 대신, 쓸 만한 순서로 여러 후보를 실제로 호출해 처음 성공하는 것을
# 찾는다. 임베딩(*-embed-*)·안전성 분류기(*nemoguard*)·코드 전용·초대형은
# 뺐다 — 우리가 필요한 건 JSON 을 돌려주는 범용 텍스트 응답이다.
# 앞의 셋이 다 멈췄을 때 살펴볼 후보(2026-12-28 카탈로그 33개 가운데 범용 글쓰기 모델). gemma-3 두 개와 ultra-550b 는 이 계정에 배포가 없다(404).
PROBE_CANDIDATES = [
    *MODELS,
    "qwen/qwen4-35b-a3b~off",
    "z-ai/glm-5.3-flash",
    "nvidia/nemotron-3.5-lightning-30b-a3b~off",
    "nvidia/nemotron-3.5-bolt-e4b",
    "thinkingmachines/inkling-2-small",
    "minimaxai/minimax-m3.1-flash",
]


def probe_working_model(candidates: list[str] | None = None,
                        prompt: str = '다음 JSON 만 그대로 출력하라: {"ok": 1}'
                        ) -> tuple[str | None, list[tuple[str, str]]]:
    """후보를 순서대로 실제 호출해, 처음 성공하는 모델 id 를 찾는다.

    (성공한 모델 id 또는 None, [(시도한 모델, 실패 사유) ...]) 를 돌려준다.
    한 후보의 실패가 다음 후보 시도를 막지 않도록 매번 _fails 를 0 으로 되돌린다
    — 안 그러면 FAIL_LIMIT 에 걸려 다음 후보부터는 시도조차 못 한다.
    """
    global _fails
    tried: list[tuple[str, str]] = []
    for m in (candidates or PROBE_CANDIDATES):
        _fails = 0
        try:
            generate(prompt, model=m)
            return m, tried
        except NvidiaUnavailable as exc:
            tried.append((m, str(exc)))
    return None, tried
