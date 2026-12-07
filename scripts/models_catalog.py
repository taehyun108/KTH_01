"""등록한 키로 지금 실제로 쓸 수 있는 모델 목록을 공급자별로 찍는다(models-catalog.yml 전용).

키 값은 찍지 않는다. 모델을 바꾸기 전에 '추측'이 아니라 '지금 살아 있는 목록'에서 고르기 위한 도구다
(NVIDIA 에서 추측으로 모델을 골라 세 번 틀렸다 — nvidia_models.py 주석 참고).
"""
from __future__ import annotations

import os
import sys


def gemini() -> None:
    key = os.getenv("GEMINI_API_KEY", "")
    if not key:
        print("[Gemini] 키 없음"); return
    from google import genai
    print("[Gemini] generateContent 지원 모델")
    client = genai.Client(api_key=key)          # 참조를 잡아 둬야 요청 중 닫히지 않는다
    for m in client.models.list():
        acts = getattr(m, "supported_actions", None) or []
        if "generateContent" in acts:
            print("  ", m.name.split("/")[-1])


def nvidia() -> None:
    import nvidia_models
    print(f"[NVIDIA] 현재 기본 모델 {nvidia_models.DEFAULT_MODEL} / 키 {nvidia_models.key_count()}개")
    try:
        ids = nvidia_models.list_models()
        print("  ", len(ids), "개 중 일부:", ", ".join(i for i in ids if any(k in i for k in
              ("minimax", "llama-3.3", "llama-4", "gpt-oss", "qwen", "deepseek", "mistral-small", "gemma", "nemotron"))) [:600])
    except Exception as exc:  # noqa: BLE001
        print("   목록 조회 실패:", exc.__class__.__name__, str(exc)[:100])


if __name__ == "__main__":
    for fn in (gemini, nvidia):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            print(f"[{fn.__name__}] 실패: {exc.__class__.__name__} {str(exc)[:120]}", file=sys.stderr)
