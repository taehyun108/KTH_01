"""낮에도 새 영상이 바로 올라오게, 발행이 끝난 뒤 다음 낮 실행까지 몇 분 기다릴지 정한다(.github/workflows/afternoon.yml).

왜 필요한가 (2026-12-27)
  새 영상 열에 셋은 낮 12시 40분에서 오후 5시 사이에 올라온다. 그런데 이때 도는 실행이 없었다. 깃허브가 낮 1시~5시 예약을 네다섯 시간씩
  늦게 시작하기 때문이다. 12월 24일에 낮 예약을 두 칸 더 걸었지만(13:13, 15:52) 둘 다 저녁에 몰려 돌았다.
  늦는 것은 예약뿐이다. 앞 실행이 끝났다는 신호(workflow_run)와 직접 부르기(workflow_dispatch)는 바로 듣는다.

언제 부르나
  하루 한도가 초기화되기 세 시간 전과 한 시간 전 — 겨울에는 14시와 16시, 미국 서머타임에는 13시와 15시(한국 시각).
  초기화되면 사라질 한도도 이때 마저 쓴다(video_budget.LAST_CALL_H).
  다음 때까지 너무 오래 기다려야 하면 부르지 않는다. 그 전에 다음 예약이 온다.

실행: python scripts/next_run.py   → "wait=95" 처럼 기다릴 분을 찍는다. 부를 때가 아니면 "wait=" 만 찍는다.
"""
from __future__ import annotations

from datetime import datetime

from video_budget import hours_to_reset

BEFORE_RESET = (3.0, 1.0)       # 초기화까지 남은 시간 — 이만큼 남았을 때 부른다
MAX_WAIT_MIN = 200              # 낮 실행은 이르면 11시 19분에 끝났다(12월 12~27일). 14시까지 161분


def wait_minutes(now: datetime | None = None) -> int | None:
    """다음 낮 실행까지 기다릴 분. 부를 때가 아니면 None."""
    left = hours_to_reset(now)
    waits = [round((left - h) * 60) for h in BEFORE_RESET if left > h]
    return min(waits) if waits and min(waits) <= MAX_WAIT_MIN else None


if __name__ == "__main__":
    wait = wait_minutes()
    print(f"wait={'' if wait is None else wait}")
