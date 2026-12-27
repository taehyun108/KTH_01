"""낮에도 새 영상이 바로 올라오게, 낮 14시와 16시에 발행을 직접 부른다(.github/workflows/afternoon.yml).

왜 필요한가 (2026-12-27)
  새 영상 열에 셋은 낮 12시 40분에서 오후 5시 사이에 올라온다. 그런데 이때 도는 실행이 없었다. 깃허브가 낮 1시~5시 예약을 네다섯 시간씩
  늦게 시작하기 때문이다. 12월 24일에 낮 예약을 두 칸 더 걸었지만(13:13, 15:52) 둘 다 저녁에 몰려 돌았다.
  늦는 것은 예약뿐이다. 예약 실행이 끝났다는 신호(workflow_run)와 직접 부르기(workflow_dispatch)는 바로 듣는다.

하는 일
  예약 발행이 끝나면 깨어나, 다음 때까지 기다렸다가 발행을 부른다. 끝나는 것을 지켜보고 사이트 배포까지 부른 뒤 다음 때를 또 기다린다.
  ※ 끝까지 지켜보는 까닭: 자동 작업의 토큰으로 부른 실행은 끝나도 다른 작업을 깨우지 않는다. 처음에는 부르기만 했더니, 새 글 45편이
    저장만 되고 사이트에는 나오지 않았다(2026-12-27 15:59 시험).

언제 부르나
  하루 한도가 초기화되기 세 시간 전과 한 시간 전 — 겨울에는 14시와 16시, 미국 서머타임에는 13시와 15시(한국 시각).
  초기화되면 사라질 한도도 이때 마저 쓴다(video_budget.LAST_CALL_H).
  너무 오래 기다려야 하면 부르지 않는다. 그 전에 다음 예약이 온다. 방금 다른 발행이 있었을 때도 부르지 않는다.

실행: python scripts/next_run.py [시험용: 몇 분 뒤에 부를지]     환경변수 REPO(주인/저장소), GH_TOKEN
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

from video_budget import hours_to_reset

BEFORE_RESET = (3.0, 1.0)       # 초기화까지 남은 시간 — 이만큼 남았을 때 부른다
MAX_WAIT_MIN = 170              # 낮 실행은 이르면 11시 19분에 끝났다(12월 12~27일). 작업 하나는 여섯 시간을 넘길 수 없어 11시 10분부터만 기다린다
QUIET_MIN = 50                  # 이 안에 시작한 발행이 있으면 부르지 않는다
WATCH_MIN = 60                  # 부른 발행이 끝나기를 기다리는 상한. 보통 3~15분이다
POLL_SEC = 30


def wait_minutes(now: datetime | None = None) -> int | None:
    """다음 낮 실행까지 기다릴 분. 부를 때가 아니면 None."""
    left = hours_to_reset(now)
    waits = [round((left - h) * 60) for h in BEFORE_RESET if left > h]
    return min(waits) if waits and min(waits) <= MAX_WAIT_MIN else None


def _github(path: str, start: bool = False) -> dict:
    """깃허브 API. start 면 그 워크플로를 main 에서 시작한다."""
    cmd = ["gh", "api", f"repos/{os.environ['REPO']}/actions/workflows/{path}"] + (["-X", "POST", "-f", "ref=main"] if start else [])
    out = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=60).stdout
    return json.loads(out) if out.strip() else {}


def _runs(call) -> list[dict]:
    return call("archive.yml/runs?per_page=5").get("workflow_runs") or []


def publish(call=_github, sleep=time.sleep, now=lambda: datetime.now(timezone.utc)) -> bool:
    """발행을 부르고, 끝나면 사이트에 배포한다. 방금 다른 발행이 있었으면 부르지 않고 False."""
    known = _runs(call)
    since = (now().astimezone(timezone.utc) - timedelta(minutes=QUIET_MIN)).strftime("%Y-%m-%dT%H:%M:%SZ")
    if any(r["status"] != "completed" or r["created_at"] > since for r in known):
        print("방금 다른 발행이 있어 부르지 않습니다", flush=True)
        return False
    call("archive.yml/dispatches", start=True)
    print("발행을 불렀습니다", flush=True)
    old = {r["id"] for r in known}
    for _ in range(WATCH_MIN * 60 // POLL_SEC):
        sleep(POLL_SEC)
        try:
            mine = [r for r in _runs(call) if r["id"] not in old]
        except (subprocess.SubprocessError, ValueError):
            continue                # 잠깐 답이 없었다 — 다음 번에 다시 본다
        if mine and all(r["status"] == "completed" for r in mine):
            print(f"발행이 끝났습니다({mine[0].get('conclusion')})", flush=True)
            break
    call("pages.yml/dispatches", start=True)            # 끝을 못 봤어도 부른다 — 그때까지 저장된 글은 사이트에 나온다
    print("사이트 배포를 불렀습니다", flush=True)
    return True


def main(first: int | None = None, sleep=time.sleep, clock=lambda: None, go=publish) -> int:
    """부를 때가 남아 있는 동안 기다렸다 부른다. 한 번 실패해도 다음 때는 부르고, 끝에 실패로 알린다."""
    failed = 0
    wait = wait_minutes(clock()) if first is None else first
    while wait is not None:
        print(f"{wait}분 뒤에 발행을 부릅니다", flush=True)
        sleep(wait * 60)
        try:
            go()
        except (subprocess.SubprocessError, ValueError) as exc:
            failed = 1
            print(f"부르지 못했습니다 — {exc.__class__.__name__}: {(getattr(exc, 'stderr', '') or '')[:200]}", file=sys.stderr, flush=True)
        wait = wait_minutes(clock())
    print("오늘은 더 부를 때가 없습니다")
    return failed


if __name__ == "__main__":
    raise SystemExit(main(int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else None))
