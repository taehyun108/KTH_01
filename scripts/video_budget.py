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
  대신 구글이 실제로 "오늘 한도 끝"이라고 답한 날은 exhausted 로 적어, 다음 실행들이 헛걸음을 줄인다.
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


def _today(now: datetime | None = None) -> str:
    """한도가 매겨지는 날짜. 구글은 <태평양 시각 자정>(한국 시각 17시, 서머타임 16시)에 초기화한다.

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
    fresh = {"date": _today(), "minutes": 0.0, "count": 0, "transcripts": 0, "exhausted": False}
    if data.get("date") != fresh["date"]:
        return fresh
    return {"date": data["date"],
            "minutes": float(data.get("minutes") or 0.0),
            "count": int(data.get("count") or 0),
            "transcripts": int(data.get("transcripts") or 0),
            "exhausted": bool(data.get("exhausted"))}


def save(state: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    BUDGET_JSON.write_text(
        json.dumps({"date": state["date"],
                    "minutes": round(state["minutes"], 1),
                    "count": state["count"],
                    "transcripts": state.get("transcripts", 0),
                    "exhausted": bool(state.get("exhausted"))}, ensure_ascii=False, indent=1),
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


def mark_exhausted(state: dict) -> None:
    state["exhausted"] = True


def exhausted(state: dict) -> bool:
    return bool(state.get("exhausted"))


def summary(state: dict) -> str:
    return (f"오늘(태평양 시각) 자막 레이어 {state.get('transcripts', 0)}건 · 화면·음성 {state['count']}건 "
            f"{state['minutes']:.0f}분 사용 / {DAILY_MINUTES}분 (남음 {left(state):.0f}분)"
            + (" · 구글 하루 한도에 닿음" if exhausted(state) else ""))
