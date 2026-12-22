"""후보 모델에 같은 실전 과제(실제 방송 자막 요약)를 시켜 비용·속도·충실도를 비교한다(model-benchmark.yml 전용).

과제: 2026-11-12 삼프로TV 클로징벨 자막 앞부분만 근거로 JSON 요약. 정답 수치는 저점 5,293선·회복 5,300선·종가 근처 5,362선.
평가: ① JSON 이 맞는가 ② 핵심 수치(5,293·5,300·5,362)를 몇 개 살렸는가 ③ 자막에 없는 단위 수치를 지어냈는가(환각)
      ④ 소요 시간 ⑤ 토큰 수. 키 값은 출력하지 않는다(401·403 응답 본문도 — 가려진 키 일부가 들어 있다).
"""
from __future__ import annotations

import json
import os
import re
import sys
import time

import generate_report as g
import transcript_cache
from nvidia_models import PROBE_CANDIDATES

KEYS = ("5293", "5300", "5362")
# NVIDIA 후보는 nvidia_models.PROBE_CANDIDATES 와 같다(카탈로그에서 수시로 은퇴하므로 한 곳에서만 고친다).
NVIDIA = list(PROBE_CANDIDATES)
GEMINI = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash", "gemini-flash-lite-latest", "gemini-2.5-flash-lite"]


def prompt(text: str) -> str:
    return ("아래는 한국 증시 마감 방송의 자막 앞부분이다. 자막에 <실제로 나온> 내용만으로 JSON 한 개만 출력하라.\n"
            '{"title": "제목", "summary": "3문장 요약", "numbers": ["자막에 나온 수치 그대로"]}\n'
            "자막에 없는 수치·지수는 절대 만들지 마라.\n\n--- 자막 ---\n" + text)


def chat(url: str, key: str, model: str, p: str,
         extra: dict | None = None) -> tuple[str, int, int]:
    import requests
    body = {"model": model, "messages": [{"role": "user", "content": p}],
            "max_tokens": 2000, "temperature": 0.4}
    hdr = {"Authorization": f"Bearer {key}", "Content-Type": "application/json", **(extra or {})}
    r = requests.post(url, headers=hdr, json=body, timeout=90)
    if r.status_code != 200:
        body_txt = "" if r.status_code in (401, 403) else r.text[:120]
        raise RuntimeError(f"HTTP {r.status_code} {body_txt}".replace("\n", " "))
    try:
        j = r.json()
    except ValueError:
        raise RuntimeError(f"HTTP {r.status_code} JSON 아님 type={r.headers.get('content-type')} "
                           f"body={r.text[:100]!r}") from None
    u = j.get("usage", {})
    return j["choices"][0]["message"]["content"], u.get("prompt_tokens", 0), u.get("completion_tokens", 0)


def gemini_call(key: str, model: str, p: str) -> tuple[str, int, int]:
    from google import genai
    client = genai.Client(api_key=key)
    r = client.models.generate_content(model=model, contents=p)
    u = getattr(r, "usage_metadata", None)
    return r.text or "", getattr(u, "prompt_token_count", 0) or 0, getattr(u, "candidates_token_count", 0) or 0


def judge(raw: str, text: str) -> str:
    try:
        data = json.loads(g._strip_fences(raw))
    except ValueError:
        return "JSON✗"
    flat = json.dumps(data, ensure_ascii=False).replace(",", "")
    got = sum(1 for k in KEYS if k in flat)
    bad = g.unsupported_numbers(data, {"title": "", "description": ""}, text)
    return f"JSON✓ 핵심수치 {got}/3 환각 {len(bad)}건{bad[:4] if bad else ''}"


def run(label: str, fn, text: str, model: str) -> None:
    t = time.time()
    try:
        raw, tin, tout = fn()
    except Exception as exc:  # noqa: BLE001
        print(f"  {label:42} 실패 — {exc.__class__.__name__}: {str(exc)[:110]}")
        return
    print(f"  {label:42} {time.time() - t:5.1f}s in{tin:>5} out{tout:>5}  {judge(raw, text)}")


# ── 영상 입력 방식 비교(BENCH_ONLY=video) ─────────────────────────────────
# 같은 영상을 ① 지금 방식(화면+음성) ② 자막 레이어만 ③ 음성만 … 으로 넘겨 토큰·시간·결과를 견준다.
#   자막 레이어는 구글 서버가 유튜브에서 뽑아 주므로 러너 IP 차단과 무관하고, 텍스트 토큰으로만 계산된다.
VIDEO_CASES = [   # (영상 id, 채널, 제목, 방식들)
    ("uREkIhVVSZ4", "소수몽키", "산타랠리 대신 설날랠리? 반도체 전망", ("자막", "화면+음성", "음성", "자막+드문화면")),
    ("6SgzwJZfbMs", "삼프로TV", "반도체 다음 시장 전망", ("자막", "자막 0-15분", "화면+음성")),
    ("RRn7ow_21-0", "삼프로TV", "[12월 22일 마감시황] 외국인 수급에 휘둘리는 연말 증시", ("자막",)),
    ("jwArGSpUHZk", "Patrick Boyle", "China Makes Everything and Buys Nothing", ("자막",)),
]
VIDEO_MODES = {
    "화면+음성": {"fps": 0.2},
    "자막": {"content_layers": ["TRANSCRIPT"]},
    "자막 0-15분": {"content_layers": ["TRANSCRIPT"], "end_offset": "900s"},
    "음성": {"content_layers": ["AUDIO"]},
    "자막+드문화면": {"content_layers": ["TRANSCRIPT", "FRAMES"], "fps": 0.02},
}


def _safe(msg: str) -> str:
    return re.sub(r"AIza[\w-]+", "(키)", " ".join(str(msg).split()))


def video_modes(key: str) -> None:
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=300_000))
    model = os.getenv("BENCH_MODEL") or "gemini-3.5-flash-lite"
    print(f"[영상 입력 방식 비교] {model}")
    for vid, ch, title, modes in VIDEO_CASES:
        print(f"■ {vid} [{ch}] {title}")
        for name in modes:
            text = (f"{g.SYSTEM_PROMPT}\n\n{g.JSON_SPEC}\n\n--- 분석 대상 ---\n채널: {ch}\n제목: {title}\n\n"
                    "위 유튜브 영상에서 실제로 말한 내용만을 근거로 작성하라. "
                    "내용을 파악할 수 없으면 relevant 를 false 로 두어라.")
            part = types.Part(file_data=types.FileData(file_uri=f"https://www.youtube.com/watch?v={vid}"),
                              video_metadata=types.VideoMetadata(**VIDEO_MODES[name]))
            cfg = types.GenerateContentConfig(response_mime_type="application/json", temperature=0.4,
                                              max_output_tokens=8192,
                                              media_resolution=types.MediaResolution.MEDIA_RESOLUTION_LOW)
            t = time.time()
            try:
                r = client.models.generate_content(
                    model=model, config=cfg,
                    contents=[types.Content(role="user", parts=[part, types.Part(text=text)])])
            except Exception as exc:  # noqa: BLE001
                print(f"  {name:12} {time.time() - t:5.1f}s 실패 — {_safe(exc)[:260]}")
                time.sleep(6)
                continue
            u = r.usage_metadata
            by = {str(getattr(d.modality, "value", d.modality)): d.token_count
                  for d in (getattr(u, "prompt_tokens_details", None) or [])}
            try:
                d = json.loads(g._strip_fences(r.text))
                flat = " ".join(g._all_strings(d))
                nums = g._NUM_UNIT.findall(flat)
                out = (f"relevant={d.get('relevant')} 섹션 {len(d.get('sections') or [])} · 단위 수치 {len(set(nums))}개 "
                       f"· 본문 {len(flat):,}자 · {str(d.get('title'))[:44]}")
            except Exception as exc:  # noqa: BLE001
                out = f"JSON✗ {exc.__class__.__name__} 앞 80자 {(r.text or '')[:80]!r}"
            print(f"  {name:12} {time.time() - t:5.1f}s 입력 {u.prompt_token_count:>7,}토큰 {by} "
                  f"출력 {u.candidates_token_count or 0:,} | {out}")
            time.sleep(6)


def main() -> None:
    if os.getenv("BENCH_ONLY", "").lower().startswith("video"):
        k = os.getenv("GEMINI_API_KEY", "")
        if not k:
            sys.exit("GEMINI_API_KEY 가 없습니다")
        video_modes(k)
        return
    cached = transcript_cache.get("fryDxgcKcxQ")
    if not cached:
        sys.exit("cache/transcripts/fryDxgcKcxQ.json 이 없습니다")
    text = g.trim_transcript(cached[0], 6000)
    p = prompt(text)
    print(f"과제 입력 {len(text):,}자 (자막 앞부분 + 뒷부분)")
    only = os.getenv("BENCH_ONLY", "").lower()      # 예: BENCH_ONLY=gemini
    want = lambda n: not only or only == n  # noqa: E731
    k = os.getenv("NVIDIA_API_KEY", "")
    if k and want("nvidia"):
        print("[NVIDIA — 무료 체험]")
        for m in NVIDIA:
            run(m, lambda m=m: chat("https://integrate.api.nvidia.com/v1/chat/completions", k, m, p), text, m)
    if os.getenv("NVIDIA_API_KEY", "") and only.startswith("nvidia-long"):
        # 실전 크기: 리포트 전체 형식(JSON_SPEC) + 자막 3만 자 — 출력이 길어 타임아웃이 나는지 본다.
        # 'nvidia-long:<모델 id>' 로 하나만 볼 수 있다(죽은 모델마다 90초씩 기다리지 않게).
        import nvidia_models
        models = [only.split(":", 1)[1]] if ":" in only else NVIDIA
        full = cached[0]
        long_p = g.JSON_SPEC + "\n\n--- 자막 ---\n" + g.trim_transcript(full, 30000)
        print(f"[NVIDIA 실전 크기] 프롬프트 {len(long_p):,}자 · 조각 간격 {nvidia_models.TIMEOUT_SEC}s · 전체 {nvidia_models.TOTAL_SEC}s")
        need = ("title", "summary", "sections", "battery_implication", "implication")
        for m in models:
            t = time.time()
            try:
                raw = nvidia_models.generate(long_p, m)
                try:
                    data = json.loads(g._strip_fences(raw))
                    miss = [k for k in need if not data.get(k)]
                    bad = g.unsupported_numbers(data, {"title": "", "description": ""}, full)
                    ok = (f"JSON✓ 빠진 칸 {miss or '없음'} · 섹션 {len(data.get('sections') or [])}개"
                          f" · 환각 {len(bad)}건{bad[:4] if bad else ''}")
                except ValueError:
                    ok = "JSON✗"
                print(f"  {m:42} {time.time() - t:5.1f}s 출력 {len(raw):,}자 {ok}")
            except Exception as exc:  # noqa: BLE001
                print(f"  {m:42} {time.time() - t:5.1f}s 실패 — {exc}")
            nvidia_models._fails = 0
    k = os.getenv("GEMINI_API_KEY", "")
    if k and want("gemini"):
        print("[Gemini]")
        for m in GEMINI:
            run(m, lambda m=m: gemini_call(k, m, p), text, m)


if __name__ == "__main__":
    main()
