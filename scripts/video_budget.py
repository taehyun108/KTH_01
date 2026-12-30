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
  그날 500회 중 절반 넘게 재시도로 사라졌고, 밤 11시에 한도가 끝나 다음 날 오후 5시까지 새 글을 못 만들 뻔했다.
  그래서 모델마다 보낸 요청 수를 하루 단위로 이어 세고, 실행마다 남은 것의 3분의 1까지만 쓴다(share).

  한도가 끝난 뒤에도 실행마다 두세 번은 그냥 받아 준다 — <다시 채워진 것이 아니다>. 2026-12-23 에 밤새 보낸 선별 호출
  스무 번이 모두 응답한 것을 보고 '조금씩 채워진다'고 여겨 194회를 풀어 보았더니, 네 번째에 '하루 500회 끝'이 돌아왔다.
  그날 밤 실행들은 두세 번씩만 보냈기 때문에 막히지 않은 것처럼 보였을 뿐이다.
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
# 화면·음성으로 볼 가장 긴 영상(분). 2026-12-23 에는 여섯 시간짜리 '방송 전체보기' 하나(376분)와 두 시간짜리 하나가 하루치를 다 써서,
#   자막이 확인되지 않은 30분짜리 영상들이 하루 내내 갈 곳 없이 실행마다 자막만 다시 두드렸다(요청 396번 중 41번이 그렇게 버려졌다).
AV_MAX_MINUTES = 90
# 갓 올라온 영상은 자막이 아직 없어 화면·음성으로 보기도 한다(하루 두 편, 90~150분). 지난 영상은 앞으로 올라올 새 영상의 몫을 남기고 쓴다(av_room).
#   2026-12-25 새벽에는 지난 영상 일곱 편이 351분을 써서, 아침부터 오후 5시까지 새 영상이 쓸 분이 하나도 남지 않았다.
AV_FOR_NEW = 180
# 자막을 끝까지 봤는지 하루에 이만큼 확인하지 못한 영상은 그날 더 묻지 않는다. 한 번 더 기회를 주는 것은, 다음 실행에서 확인된 영상이 둘 있었기 때문이다.
#   지난 영상은 며칠이 지나도 자막이 새로 생기지 않는다 — 센 수를 backlog.json 에 이어 적어, 그 뒤로는 화면·음성으로만 본다.
NO_TEXT_MAX = 2

# 모델마다 하루에 보낼 수 있는 요청 수(무료 등급) — 한도에 걸렸을 때 구글이 알려 준 값.
#   3.1 Lite 는 아직 한도에 닿아 본 적이 없다(2026-12-24 에 하루 쉰 번까지 확인). 같은 Lite 계열로 보고 잡았다 — 실제로 더 적으면
#   구글이 알려 주는 그때부터 그날은 다 쓴 것으로 친다(mark_spent).
DAILY_REQUESTS = {"gemini-3.5-flash-lite": 500, "gemini-3.1-flash-lite": 500}
OTHER_DAILY = 20            # 그 밖의 flash 모델
# 남겨 두는 몫 — 사용자가 직접 넣은 URL 요약과 투자 거장이 같은 한도를 쓴다. 3.8 flash 는 투자 거장의 경제 뉴스 정리가 쓴다
# (하루 두 번, 한 번에 많아야 네 번. Lite 는 '한국 다시 앞선 일본'을 거꾸로 읽었다 — news_debate.MODELS). 남는 flash 는 지난 영상이 쓴다.
#   Lite 는 2026-12-24 에 60 → 35. 투자 거장이 하루에 쓰는 것은 과부하 재시도까지 스무 번 안팎이고, 직접 넣은 URL 은 한도가 끝난 모델을 건너뛰어 본다.
#   3.1 Lite 는 투자 거장·선별이 주력 모델 대신 물어볼 때 쓴다.
RESERVED = {"gemini-3.5-flash-lite": 35, "gemini-3.8-flash": 8, "gemini-3.6-flash": 4, "gemini-3.1-flash-lite": 40}
#   Lite 두 모델의 몫은 초기화 두 시간 전부터 조금씩 풀어 한 시간 전에는 열두 번만 남긴다(reserved). 2026-12-29 16시 실행은 새 영상 세 편을
#   '요청을 다 썼다'며 남겼는데, 떼어 둔 서른다섯 번은 한 시간 뒤 그대로 사라졌다. 투자 거장이 <하루>에 쓰는 것이 스무 번 안팎이라 막판 몫으로는 충분하다.
RESERVED_LAST = 12
# 새 영상(하루 서른 편 안팎)과 제목 선별이 하루에 쓰는 요청 수.
#   2026-12-29: 100 → 70, 여유(SLACK) 30 → 15. 12월 22~28일 엿새를 재니, 아침 7시부터 초기화까지 새 영상이 쓴 것은 가장 바쁜 날도 34번이었다.
#   그런데 96번을 떼어 두어, 한도가 남았는데도 지난 영상이 낮까지 멈춰 있었다. 이제 그 시각에 60번을 남긴다 — 가장 바쁜 날의 1.8배다.
#   지난 영상은 수천 편이라 그냥 두면 새벽에 하루치를 다 써 버리고, 아침 방송이 오후 5시까지 밀린다.
#   그래서 한도가 초기화될 때까지 올라올 새 영상의 몫은 항상 떼어 둔다(new_room · past_room).
NEW_PER_DAY = 70
# 새 영상이 언제 올라오는가 — (한국 시각, 17시부터 센 누적 비율). 자정을 넘긴 시각은 24를 더했다. 2026년 12월 2주치 실행 기록에서 쟀다.
#   저녁 27% · 밤 7% · 출근 시간 17% · 오전 20% · 오후 29%.
#   예전에는 남은 시간에 견줘 고르게 떼어 두었다. 그러면 오전 11시 반에는 스물세 번만 남는데, 새 영상 열에 넷이 그 뒤에 올라온다.
#   2026-12-24 낮에 지난 영상이 한도를 다 써 버려, 새 영상 다섯 편 가운데 넷이 오후 6시까지 밀렸다.
ARRIVE = ((17, 0.0), (21.7, 0.27), (31, 0.34), (33.7, 0.51), (36.7, 0.71), (41, 1.0))
SLACK = 15                  # 그 밖에 남겨 두는 요청 — 붐빌 때의 재시도와, 여기서 세지 못한 요청(그날 실제 사용량이 우리 계산보다 마흔 번 남짓 많았다)
SLACK_UNTIL_H = 4           # 초기화가 이만큼 가까워지면 조금씩 풀어 쓴다 — 남긴 한도는 사라진다
LAST_CALL_H = 3.5           # 초기화까지 이보다 덜 남았으면 실행마다 나누지 않고 남은 것을 다 쓴다(share)


def _pacific(now: datetime | None = None) -> datetime:
    now = now or datetime.now(timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        return now.astimezone(ZoneInfo("America/Los_Angeles"))
    except Exception:  # noqa: BLE001 — 시간대 자료가 없는 환경
        return now - timedelta(hours=8)


def _today(now: datetime | None = None) -> str:
    """한도가 매겨지는 날짜. 구글은 <태평양 시각 자정>(한국 시각 17시, 서머타임 16시)에 초기화한다.

    2026-12-22 까지는 UTC 로 셌다. 그래서 한국 시각 9시~17시 실행은 아직 어제 한도 안인데 새 날로 여겼다.
    """
    return _pacific(now).date().isoformat()


def hours_to_reset(now: datetime | None = None) -> float:
    """하루 한도가 초기화될 때까지 남은 시간."""
    t = _pacific(now)
    return 24 - (t.hour + t.minute / 60)


def _arrived(h: float) -> float:
    """한국 시각 h시까지 올라온 새 영상의 누적 비율 — 17시부터 세고, 하루가 지날 때마다 1씩 는다."""
    days, h = divmod(h - 17, 24)
    h += 17
    for (a, x), (b, y) in zip(ARRIVE, ARRIVE[1:]):
        if h <= b:
            return days + x + (y - x) * (h - a) / (b - a)
    return days + 1


def still_to_come(now: datetime | None = None) -> float:
    """하루에 올라오는 새 영상 가운데, 한도가 초기화되기 전에 앞으로 올라올 몫(0~1)."""
    now = now or datetime.now(timezone.utc)
    kst = now.astimezone(timezone(timedelta(hours=9)))
    h = kst.hour + kst.minute / 60
    return _arrived(h + hours_to_reset(now)) - _arrived(h)


def new_room(now: datetime | None = None) -> int:
    """초기화될 때까지 새 영상 몫으로 떼어 둘 요청 수. 지난 영상은 이만큼을 남기고만 쓴다."""
    return round(NEW_PER_DAY * still_to_come(now) + SLACK * min(1.0, hours_to_reset(now) / SLACK_UNTIL_H))


def load() -> dict:
    try:
        data = json.loads(BUDGET_JSON.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        data = {}
    fresh = {"date": _today(), "minutes": 0.0, "count": 0, "transcripts": 0, "requests": {}, "no_text": {}, "not_past": {}}
    if data.get("date") != fresh["date"]:
        return fresh
    return {"date": data["date"],
            "minutes": float(data.get("minutes") or 0.0),
            "count": int(data.get("count") or 0),
            "transcripts": int(data.get("transcripts") or 0),
            **{name: {str(k): int(v) for k, v in (data.get(name) or {}).items()} for name in ("requests", "no_text")}, "not_past": {}}


def save(state: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    BUDGET_JSON.write_text(
        json.dumps({"date": state["date"],
                    "minutes": round(state["minutes"], 1),
                    "count": state["count"],
                    "transcripts": state.get("transcripts", 0),
                    "requests": state.get("requests") or {},
                    "no_text": state.get("no_text") or {}}, ensure_ascii=False, indent=1),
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


def av_room(state: dict, now: datetime | None = None) -> float:
    """지난 영상이 화면·음성에 써도 되는 분 — 남은 것에서, 초기화될 때까지 올라올 새 영상의 몫을 뺀 나머지."""
    return max(0.0, left(state) - AV_FOR_NEW * still_to_come(now))


def no_text(state: dict, video_id: str, kind: str = "no_text") -> int:
    """오늘 자막을 끝까지 봤는지 확인하지 못한 실행 수.

    kind="not_past" 는 지난 영상용 모델이 어긋난 영상(generate_report.PAST_MODEL) — 하루가 지나도 같으므로 backlog.json 에 적어 두고 이어 쓴다.
    """
    return (state.get(kind) or {}).get(video_id, 0)


def note_no_text(state: dict, video_id: str, kind: str = "no_text") -> None:
    seen = state.setdefault(kind, {})
    seen[video_id] = seen.get(video_id, 0) + 1


def charge(state: dict, minutes: float, layer: str = "av") -> None:
    """성공한 분석을 센다. 자막 레이어는 건수만 세고 분 예산은 깎지 않는다."""
    if layer == "transcript":
        state["transcripts"] = state.get("transcripts", 0) + 1
        return
    state["minutes"] += minutes
    state["count"] += 1


def count_request(state: dict, model: str) -> None:
    """요청 하나를 보냈다 — 성공이든 과부하로 실패했든 하루 한도에서 빠진다."""
    sent = state.setdefault("requests", {})
    sent[model] = sent.get(model, 0) + 1


def reserved(model: str, now: datetime | None = None) -> int:
    """지금 투자 거장·주소로 만드는 글·예비로 떼어 둘 요청 수 — 초기화가 다가오면 줄어든다."""
    keep = RESERVED.get(model, 0)
    if keep <= RESERVED_LAST:           # 하루 20회짜리 모델의 몫은 그대로 둔다
        return keep
    return round(RESERVED_LAST + (keep - RESERVED_LAST) * min(1.0, max(0.0, hours_to_reset(now) - 1)))


def share(state: dict, model: str, now: datetime | None = None) -> int:
    """이번 실행이 이 모델로 보낼 수 있는 요청 수 — 오늘 남은 것의 3분의 1.

    밀린 영상이 많은 날에도 뒤따르는 실행(아침 방송)과 사용자 요청이 쓸 몫이 남는다. 너무 잘게 나뉘지 않게 바닥을 둔다.
    초기화가 코앞이면 남은 것을 다 쓴다 — 뒤따를 실행이 없으면 그냥 사라진다.
    """
    daily = DAILY_REQUESTS.get(model, OTHER_DAILY)
    left = daily - reserved(model, now) - (state.get("requests") or {}).get(model, 0)
    return max(0, left if hours_to_reset(now) < LAST_CALL_H else min(left, max(daily // 10, left // 3)))


def past_room(state: dict, model: str, now: datetime | None = None) -> int:
    """지난 영상에 써도 되는 요청 수 — 오늘 남은 것에서, 초기화될 때까지 올라올 새 영상의 몫을 뺀 나머지."""
    daily = DAILY_REQUESTS.get(model, OTHER_DAILY)
    left = daily - reserved(model, now) - (state.get("requests") or {}).get(model, 0)
    return max(0, left - new_room(now))


def mark_spent(state: dict, model: str) -> None:
    """구글이 '오늘 한도 끝'이라고 답했다 — 우리가 센 수가 적었더라도 다 쓴 것으로 맞춘다."""
    sent = state.setdefault("requests", {})
    sent[model] = max(sent.get(model, 0), DAILY_REQUESTS.get(model, OTHER_DAILY))


def summary(state: dict) -> str:
    sent = " · ".join(f"{m} {n}/{DAILY_REQUESTS.get(m, OTHER_DAILY)}회" for m, n in (state.get("requests") or {}).items())
    return (f"오늘(태평양 시각) 자막 레이어 {state.get('transcripts', 0)}건 · 화면·음성 {state['count']}건 "
            f"{state['minutes']:.0f}분 사용 / {DAILY_MINUTES}분 (남음 {left(state):.0f}분)" + (f" · 요청 {sent}" if sent else ""))
