"""Gemini 영상 직접 분석 예산을 <하루 단위·분 기준>으로 관리한다.

왜 건수가 아니라 분인가
  무료 티어가 재는 것은 <처리한 영상 길이>다(대략 하루 8시간). 그런데 우리는
  '실행당 5건'이라는 건수로 막고 있었다. 이 숫자는 하루 2회 실행이던 시절에
  40분 × 5건 × 2회 ≈ 6.7시간으로 잡은 것인데, 지금은 하루 4회를 돈다.
  산식이 이미 맞지 않는다.

  건수로 재면 두 방향으로 다 틀린다.
    · 7분짜리 5건(35분)을 처리하고도 "다 썼다"며 멈춘다
    · 40분짜리 5건(200분)이면 생각보다 훨씬 많이 쓴다

  2026-08-18 실행이 정확히 앞엣것이었다. 상한 5건에 걸려 9건이 보류됐는데
  <실패는 0건>이었다. 진짜 쿼터가 아니라 우리가 건 숫자가 막은 것이다.

왜 파일로 남기는가
  실행마다 컨테이너가 새로 뜨므로 메모리로는 하루를 이어 셀 수 없다.
  site/data 에 두고 커밋한다 — skipped.json 과 같은 이유다.

날짜가 바뀌면 저절로 0 부터 시작한다.

자막 레이어는 이 예산을 쓰지 않는다 (2026-12-22)
  영상은 이제 자막 레이어로 먼저 본다(generate_report.VIDEO_LAYER). 화면·음성처럼 분당 토큰이 들지 않아
  분 예산으로 막을 이유가 없다. 여기 남은 분 예산은 <자막이 없는 영상>을 화면·음성으로 볼 때만 쓴다.

자막 레이어의 진짜 한도는 <요청 수>다 (2026-12-22 밤에 닿아 보고 알았다)
  무료 등급은 모델마다 하루 요청 수를 센다. 주력 모델은 500회다. 과부하(503)로 실패한 요청도 여기서 빠진다 —
  그날 500회 중 절반 넘게 재시도로 사라졌다.

그 500회는 하루에 한 번 초기화되는 것이 아니라 <조금씩 계속> 채워진다 (2026-12-23 실행 기록)
  처음에는 '오후 5시에 초기화'로 보고, 한도에 닿으면 다음 오후 5시까지 그 모델을 막아 두었다. 그런데 기록을 보니
    · 23:24(한국)에 '하루 500회 끝' → 15분 뒤 다섯 번쯤 다시 응답하고 또 막혔다. 그 사이 채워질 양은 500÷24시간 × 15분 = 5.2회다
    · 하루 20회짜리 3.6-flash 도 끝난 지 1시간 14분 뒤 한 번 응답했다(채워질 양 1.0회)
    · 그 뒤 새벽부터 아침까지 선별 호출 스무 번이 모두 응답했다 — 우리가 막아 둔 12시간 동안 200회 넘게 놀렸다
  그래서 모델마다 <지금 쓸 수 있는 양>을 이어 센다. 시간이 지난 만큼 채우고, 보낸 만큼 빼고, 구글이 '한도 끝'이라고 하면 0 으로 맞춘다.
  실제로는 하루 한 번 초기화되는 방식이라 해도 손해가 없다 — 어느 쪽이든 하루에 쓰는 양이 같고, 틀리면 구글의 답이 바로잡는다.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone

from config import DATA_DIR

BUDGET_JSON = DATA_DIR / "video_budget.json"

# 하루에 쓸 영상 분(minutes). 무료 티어 추정치(약 8시간=480분)에서 여유를 뒀다.
DAILY_MINUTES = int(os.getenv("VIDEO_MINUTES_PER_DAY", "420"))
# 길이를 끝내 모를 때 잡아 둘 값. 모르면 <크게> 잡는 편이 안전하다.
UNKNOWN_MINUTES = 40

# 모델마다 하루에 보낼 수 있는 요청 수(무료 등급) — 한도에 걸렸을 때 구글이 알려 준 값.
DAILY_REQUESTS = {"gemini-3.5-flash-lite": 500}
OTHER_DAILY = 20            # 그 밖의 flash 모델
# 하루치 가운데 남겨 두는 몫 — 사용자가 직접 넣은 URL 요약과 투자 거장이 같은 한도를 쓴다(거장이 쓴 수는 여기 기록되지 않는다).
RESERVED = {"gemini-3.5-flash-lite": 60}


def _today(now: datetime | None = None) -> str:
    """분 예산과 하루 집계를 세는 날짜 — 태평양 시각 자정(한국 시각 17시, 서머타임 16시)에 바뀐다.

    2026-12-22 까지는 UTC 로 셌다. 그래서 한국 시각 9시~17시 실행은 아직 어제 한도 안인데 새 날로 여겼다.
    """
    now = now or datetime.now(timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        return now.astimezone(ZoneInfo("America/Los_Angeles")).date().isoformat()
    except Exception:  # noqa: BLE001 — 시간대 자료가 없는 환경
        return (now - timedelta(hours=8)).date().isoformat()


def load() -> dict:
    try:
        data = json.loads(BUDGET_JSON.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        data = {}
    # 쓸 수 있는 요청 수(tokens)는 날짜가 바뀌어도 이어진다 — 나머지는 하루 집계라 새로 센다
    fresh = {"date": _today(), "minutes": 0.0, "count": 0, "transcripts": 0, "requests": {}, "tokens": data.get("tokens") or {}}
    if data.get("date") != fresh["date"]:
        return fresh
    return {"date": data["date"],
            "minutes": float(data.get("minutes") or 0.0),
            "count": int(data.get("count") or 0),
            "transcripts": int(data.get("transcripts") or 0),
            "requests": {str(k): int(v) for k, v in (data.get("requests") or {}).items()}, "tokens": fresh["tokens"]}


def save(state: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    BUDGET_JSON.write_text(
        json.dumps({"date": state["date"],
                    "minutes": round(state["minutes"], 1),
                    "count": state["count"],
                    "transcripts": state.get("transcripts", 0),
                    "requests": state.get("requests") or {},
                    "tokens": state.get("tokens") or {}}, ensure_ascii=False, indent=1),
        encoding="utf-8")


def cost_minutes(duration_sec, cap_minutes: int) -> float:
    """이 영상을 보는 데 잡아 둘 분. 길이를 모르면 넉넉히 잡는다.

    cap_minutes 가 0 이하이면 상한 없이 <영상 길이 전부>를 잡는다 —
    끝까지 보기로 했으면 예산도 그만큼 잡아야 하루치가 맞는다.
    """
    capped = cap_minutes > 0
    try:
        sec = float(duration_sec)
    except (TypeError, ValueError):
        return float(min(UNKNOWN_MINUTES, cap_minutes) if capped else UNKNOWN_MINUTES)
    if sec <= 0:
        return float(min(UNKNOWN_MINUTES, cap_minutes) if capped else UNKNOWN_MINUTES)
    return min(sec / 60.0, float(cap_minutes)) if capped else sec / 60.0


def left(state: dict) -> float:
    return max(0.0, DAILY_MINUTES - state["minutes"])


def can_afford(state: dict, minutes: float) -> bool:
    # 남은 예산이 조금이라도 있으면 한 건은 시도한다. 40분짜리 하나 때문에
    # 남은 30분을 통째로 버리는 것이 더 아깝다.
    return left(state) > 0


def charge(state: dict, minutes: float, layer: str = "av") -> None:
    """성공한 분석을 센다. 자막 레이어는 건수만 세고 분 예산은 깎지 않는다."""
    if layer == "transcript":
        state["transcripts"] = state.get("transcripts", 0) + 1
        return
    state["minutes"] += minutes
    state["count"] += 1


# ── 요청 수 ─────────────────────────────────────────────────────────────
def capacity(model: str) -> int:
    """하루에 쓰기로 한 요청 수(남겨 두는 몫을 뺀 것). 가득 찼을 때의 양이자, 24시간 동안 채워지는 양이다."""
    return DAILY_REQUESTS.get(model, OTHER_DAILY) - RESERVED.get(model, 0)


def tokens(state: dict, model: str, now: datetime | None = None) -> float:
    """지금 보낼 수 있다고 보는 요청 수 — 마지막으로 적은 양에, 그 뒤로 채워진 만큼을 더한다."""
    cap = capacity(model)
    rec = (state.get("tokens") or {}).get(model)
    if not rec:                         # 처음 보는 모델 — 가득 찬 데서 오늘 보낸 만큼을 뺀다
        return float(max(0, cap - (state.get("requests") or {}).get(model, 0)))
    hours = ((now or datetime.now(timezone.utc)) - datetime.fromisoformat(rec["at"])).total_seconds() / 3600
    return min(float(cap), max(0.0, float(rec["left"])) + cap * max(0.0, hours) / 24)


def _put(state: dict, model: str, left: float, now: datetime | None) -> None:
    at = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    # cap 은 합칠 때(merge_site_json) 이 파일을 불러오지 않고도 채워진 양을 셀 수 있게 함께 적는다
    state.setdefault("tokens", {})[model] = {"left": round(max(0.0, left), 2), "at": at, "cap": capacity(model)}


def count_request(state: dict, model: str, now: datetime | None = None) -> None:
    """요청 하나를 보냈다 — 성공이든 과부하로 실패했든 한도에서 빠진다."""
    _put(state, model, tokens(state, model, now) - 1, now)
    sent = state.setdefault("requests", {})
    sent[model] = sent.get(model, 0) + 1


def share(state: dict, model: str, now: datetime | None = None) -> int:
    """이번 실행이 이 모델로 보낼 수 있는 요청 수 — 지금 차 있는 만큼.

    세 시간마다 도는 실행 한 번에 주력 모델은 55회쯤 차 있다. 오래 쉬었으면 그만큼 많다. 새 영상을 먼저 보므로
    밀린 영상이 많아도 다음 실행이 새 영상을 볼 양은 그사이 다시 찬다.
    """
    return int(tokens(state, model, now))


def mark_spent(state: dict, model: str, now: datetime | None = None) -> None:
    """구글이 '한도 끝'이라고 답했다 — 우리가 더 있다고 셌더라도 0 으로 맞춘다. 여기서부터 다시 채워진다."""
    _put(state, model, 0, now)


def summary(state: dict) -> str:
    sent = " · ".join(f"{m} {n}회(지금 {share(state, m)}회 더 가능)" for m, n in (state.get("requests") or {}).items())
    return (f"오늘(태평양 시각) 자막 레이어 {state.get('transcripts', 0)}건 · 화면·음성 {state['count']}건 "
            f"{state['minutes']:.0f}분 사용 / {DAILY_MINUTES}분 (남음 {left(state):.0f}분)" + (f" · 오늘 요청 {sent}" if sent else ""))
