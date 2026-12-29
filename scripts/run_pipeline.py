"""
파이프라인 오케스트레이터 — GitHub Actions 에서 하루 4회 실행.

  RSS 수집 → 1차 키워드 필터 → 자막 추출 → Claude 2차 판단·구조화 → HTML 생성
  → reports.json 인덱스 갱신

무관/애매한 건은 /drafts 로 보내 수동 확인.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from collections import defaultdict, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import date, timedelta
from functools import partial
from itertools import islice

from fetch_rss import collect_candidates
import generate_report
import seen_store
from generate_report import (look_at_video, process_video, QuotaExhausted, InsufficientContext,
                             NotAttempted, TryAgain, Throttled, MIN_CONTEXT_CHARS,
                             VIDEO_ANALYSIS_MAX, video_left, video_usage, wait_out_overload, why_stopped)
from build_index import merge, load_existing
from config import MAX_CANDIDATES_PER_RUN, ROOT

# 실행 시간 상한(분). 이 시간을 넘기면 처리를 멈추고, 그때까지 만든 리포트를
# 정상적으로 저장한 뒤 종료한다.
#   ※ GitHub Actions 의 job 한도(6시간)에 걸려 '취소'되면 이후 커밋 단계가 통째로
#     건너뛰어져, 이미 만들어 둔 리포트까지 버려진다(2026-08-05 저녁 실행에서 발생).
#     한도에 닿기 한참 전에 우리 손으로 끝내는 것이 안전하다.
TIME_BUDGET_MIN = int(os.getenv("PIPELINE_BUDGET_MIN", "35"))

# 영상을 몇 편씩 함께 열지. 걸리는 시간의 대부분은 구글 응답과 과부하(503) 재시도를 <기다리는> 시간이라,
# 한 편씩 열면 35분에 33편이 고작이었다(2026-12-22). 분당 요청 간격은 generate_report._pace 가 따로 지킨다.
# 2026-12-24: 4 → 6. 지난 영상을 3.1 Lite 에게도 맡기면서 한 실행의 요청이 두 배가 됐고, 이 모델은 한 편에 20~30초를 생각한다.
WORKERS = max(1, int(os.getenv("PIPELINE_WORKERS", "6")))
# 시간 상한이 지났을 때 이미 열어 둔 영상을 기다려 줄 여유(초). 넘으면 접고 다음 실행에 넘긴다.
FINISH_SEC = 300
# 새 글이 이만큼 쌓일 때마다 목록에 넣는다. 끝에 한 번만 넣으면 실행이 중간에 끊겼을 때 다 잃는다.
SAVE_EVERY = 5
# 지난 영상을 한 요청에 묶을 때 함께 볼 영상을 줄 앞쪽 이만큼에서만 찾는다 — 뒤로 갈수록 덜 급한 영상이다.
TEAM_WITHIN = 40

# 오늘까지 이 날수 안에 올라온 것이 <새 영상>이다. 새 영상은 최신 날짜부터 먼저 보고, 지난 영상은 남는 요청으로만 본다.
#   2026-12-24: 2 → 3. 한도가 끝난 날 밀린 새 영상이 하루 반 만에 '지난 영상'이 되어 수천 편 뒤에 섰다. 텔레그램이 알리는 날수(ALERT_DAYS)와도 같다.
NEW_DAYS = 3

# 빈 날이 있으면 재시도 기한을 무시하고 이만큼 다시 집어 든다.
# 하루 한 건이라도 반드시 올라오게 하기 위한 바닥선이다.
DAILY_FLOOR_THAW = int(os.getenv("DAILY_FLOOR_THAW", "12"))
# 며칠치를 되돌아보며 빈 날을 찾을지. 후보 풀(MAX_AGE_DAYS)보다 짧아야 의미가 있다.
DAILY_FLOOR_WINDOW = int(os.getenv("DAILY_FLOOR_WINDOW", "5"))


# 1차 키워드 필터를 <통과 못 한> 영상도 후보로 둘지.
#   True 로 되돌리면 예전처럼 제목에 키워드가 없는 영상은 통째로 버린다.
KEYWORD_GATE_STRICT = os.getenv("KEYWORD_GATE_STRICT", "").lower() in ("1", "true")
# 키워드 미매치 후보를 한 실행에 몇 건까지 볼지. 쿼터 방파제다.
#   이 채널들은 전부 손으로 고른 경제 채널이라 '키워드가 없다'가 곧
#   '산업과 무관하다'는 뜻은 아니다. 최신 것부터 이만큼을 선별기(triage)에 넘긴다.
#   선별은 한 번의 호출로 수십 건을 보므로 넉넉히 잡아도 된다(예전 값 10 은 한 건마다 부르던 시절 값).
NO_KEYWORD_PER_RUN = int(os.getenv("NO_KEYWORD_PER_RUN", "60"))
# 마지막 재판정 결과 한 줄 — 실행 끝 요약에 실어 보낸다(로그 앞부분은 잘 안 읽힌다).
REGATE_LAST = "미실행"


def _regate(candidates: list[dict], cutoff: str, skip: set[str] | None = None) -> list[dict]:
    """설명글·게시일을 확보한 뒤 날짜 창과 키워드를 다시 적용한다.

    skip 은 이미 발행했거나 판정이 끝난 영상이다. 상한을 세기 <전에> 빼야 한다 —
    2026-12-22 까지는 나중에 빼서, 최신 10건이 전부 '이미 본 영상'이면 그 뒤의 389건은
    매 실행 "이번엔 못 봄"으로만 남고 영영 차례가 오지 않았다.

    열거 단계에서는 둘 다 없어서 제대로 판정할 수 없었다.
      · 게시일이 비어 있어 '최근 N일' 창이 동작하지 않았다
      · 설명글이 비어 있어 키워드를 <제목만> 보고 판정했다
    """
    from fetch_rss import match_candidate

    if skip:
        candidates = [c for c in candidates if c["video_id"] not in skip]
    n_in = len(candidates)
    # ① 날짜 창 — 게시일을 끝내 모르는 건 버리지 않는다(모르는 것과 오래된 것은 다르다).
    dated = [c for c in candidates
             if not (c.get("published") or "") or c["published"] >= cutoff]
    n_old = n_in - len(dated)

    # ② 키워드 재판정 — 이번엔 설명글까지 본다.
    revived = 0
    matched, unmatched = [], []
    for c in dated:
        hits = c.get("matched_keywords") or []
        if not hits:
            hits = match_candidate(c.get("title", ""), c.get("description", ""))
            if hits:
                revived += 1
                c["matched_keywords"] = hits
        (matched if hits else unmatched).append(c)

    # ③ 미매치는 최신순으로 상한만큼만 — 이 채널들은 손으로 고른 경제 채널이라
    #    키워드가 없다고 산업과 무관한 것은 아니다. 판단은 Gemini 가 한다.
    unmatched.sort(key=lambda c: c.get("published", ""), reverse=True)
    kept, dropped = unmatched[:NO_KEYWORD_PER_RUN], unmatched[NO_KEYWORD_PER_RUN:]

    global REGATE_LAST
    REGATE_LAST = (f"날짜 창 밖 {n_old}건 제외 · 키워드 통과 {len(matched)}건"
                   f"(설명글 덕에 되살림 {revived}건) · 미매치 {len(unmatched)}건 중 "
                   f"{len(kept)}건 확인")
    print(f"  재판정 — {REGATE_LAST}")
    # 떨어뜨린 것을 <반드시> 남긴다. 흔적이 없어서 며칠을 헤맸다(2026-08-18).
    for c in dropped[:5]:
        print(f"    · 이번엔 못 봄: {c.get('published','?')} "
              f"[{c.get('channel','?')}] {(c.get('title') or '')[:48]}")
    if len(dropped) > 5:
        print(f"    · 그 외 {len(dropped) - 5}건")
    return matched + kept


def _empty_dates(reports: list[dict], window: int = DAILY_FLOOR_WINDOW) -> set[str]:
    """최근 window 일 중 <리포트가 한 건도 없는> 날짜들.

    리포트 날짜는 영상 게시일 기준이므로(generate_report 참고), '오늘 실행했는가'가
    아니라 '그날 올라온 영상으로 만든 글이 있는가'를 본다 — 사용자가 목록에서
    보는 것이 바로 그것이다("16일자는 없고 17일자는 있네요").
    """
    have = {(r.get("date") or "")[:10] for r in reports}
    today = date.today()
    return {d for i in range(window)
            if (d := (today - timedelta(days=i)).isoformat()) not in have}


# 파이프라인이 '쿼터를 더 쓸 수 있었는가'를 다음 단계(재생성)에 넘겨 주는 쪽지.
#   두 단계는 같은 job 안에서 잇달아 돌므로 파일 하나면 충분하다.
#   커밋 대상이 아니다(.gitignore) — 실행마다 새로 쓰고 버린다.
STATE_FILE = ROOT / ".pipeline_state.json"


def write_state(*, left: int, new: int, quota_hit: bool,
                new_ids: list[str] | None = None) -> None:
    """이번 실행에서 신규 발행이 쿼터·시간에 막혔는지 기록한다.

    new_ids 는 커밋 뒤에 도는 텔레그램 알림 단계가 읽는다 — 실제로 사이트에 올라간
    리포트만 알리기 위해, 무엇이 새로 나왔는지를 여기서 넘겨 준다.
    """
    try:
        STATE_FILE.write_text(json.dumps(
            {"left": left, "new": new, "quota_hit": quota_hit,
             "new_ids": new_ids or []}, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass        # 쪽지를 못 남겨도 파이프라인 자체는 성공이다


def read_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _round_robin(items: list, cap: float) -> list:
    """채널을 번갈아 뽑아 특정 채널 독점을 막는다 (슈카월드 등 공정 포함)."""
    by_ch: dict[str, list] = defaultdict(list)
    for c in items:
        by_ch[c["channel"]].append(c)
    for lst in by_ch.values():
        lst.sort(key=lambda c: c.get("published", ""), reverse=True)
    out: list = []
    while len(out) < cap and any(by_ch.values()):
        for ch in list(by_ch):
            if by_ch[ch]:
                out.append(by_ch[ch].pop(0))
                if len(out) >= cap:
                    break
    return out


def _day(m: dict) -> str:
    return (m.get("published") or "")[:10]


def _team_up(queue: deque, meta: dict, held: bool, has_text) -> tuple[list[dict], str] | None:
    """영상 meta 를 맡길 모델과, 지난 영상이면 한 요청에 함께 담을 영상들. (영상들, 맡길 모델) — 주력 모델이 한 편씩 볼 것이면 ([meta], "").

    held: 주력 모델로는 더 열지 않는 때. 그때는 예비 모델에게 한 편만이라도 맡긴다. 예비 모델이 다른 영상을 보고 있으면 None —
    끝나기를 기다렸다 이어서 맡긴다. 지나치면 그보다 오래된 영상도 이번 실행에서는 열지 못한다(open_ahead 의 gate).
    함께 담을 영상은 줄에서 바로 이어지는 것만 고른다. 담지 못하는 영상을 건너뛰고 더 오래된 것을 끌어오면 그 영상을 앞지른다.
    """
    g = generate_report
    if g.spare_first(meta):                 # 아주 긴 방송과 주력 모델이 놓친 영상은 새 영상이든 지난 영상이든 예비 모델부터. 다른 영상을 보고 있으면 끝나기를 기다린다
        if (model := g.spare_model()):
            g.lend(model)
            return [meta], model
        if g.spare_soon():
            return None
    if not meta.get("late"):                # 새 영상 — 주력 모델이 볼 수 없는 때에만 부른다. 한 편씩, 지난 영상용 모델에게
        return [meta], g.PAST_MODEL if g.past_model() and g.fits_past(meta) else ""
    for model in g.together_models(held, bool(meta.get("prime"))):
        if model == g.PAST_MODEL:           # 한 편씩만 맡긴다 — 여러 편을 묶으면 본문이 절반으로 얇아졌다
            if g.fits_past(meta):
                return [meta], model
            continue
        team, at, stay = [meta], [], ""     # stay: 담지 못한 영상의 날짜 — 이보다 오래된 것은 끌어오지 않는다(같은 날은 괜찮다)
        for i, m in enumerate(islice(queue, TEAM_WITHIN)):
            if len(team) == g.TOGETHER or _day(m) < stay:
                break
            if not has_text(m["video_id"]) and g.goes_with(team, m, model):
                team.append(m)
                at.append(i)
            else:
                stay = max(stay, _day(m))
        if at or (held and g.fits_spare(meta)):
            for i in reversed(at):
                del queue[i]
            g.lend(model)
            return team, model
    return None if held and g.spare_soon() and g.fits_spare(meta) else ([meta], "")


def _one_of(done, i: int):
    """여러 편을 함께 연 결과에서 i 번째 — 그 편만 실패했으면 그 예외를 던진다."""
    got = done.result()[i]
    if isinstance(got, Exception):
        raise got
    return got


def open_ahead(queue: deque, look, *, can_open, has_text, time_left, stop: dict, workers: int = 0, rest=None,
               why=lambda: "더 열 수 없음", late_hold=lambda: "", team_up=None, together=None):
    """영상 여러 편을 함께 열고, 먼저 끝난 것부터 (meta, 결과를 꺼내는 함수)를 돌려준다.

    여는 것(네트워크)만 스레드에서 하고 검증·저장은 받는 쪽이 한 줄로 처리하므로, 발행 순서나 파일이 꼬이지 않는다.
    집 PC 자막이 있는 영상(has_text)은 열 필요가 없어 함수 자리에 None 을 준다.
    받는 쪽이 queue 뒤에 다시 넣으면 그것도 이어서 연다. rest 는 '쉬었더니 다시 열 수 있게 됐는가'를 답한다.
    더 열지 않게 된 까닭은 <그 순간의> why() 를 stop["why"] 에 남긴다 — 끝나고 물으면 상태가 바뀌어 엉뚱한 답이 나온다.
    late 표시가 있는 지난 영상은 late_hold() 가 비었을 때만 연다. 까닭이 있으면 지나치고, 뒤에 새 영상이 남아 있으면 그것은 이어서 본다.
    열지 못하고 지나친 영상이 있으면, 그보다 오래된 지난 영상은 다른 모델이 볼 수 있어도 열지 않는다(gate) — '최신 영상부터'에는 예외가 없다.
      2026-12-28: 줄은 12월부터 섰는데, 주력 모델이 붐벼 긴 방송 162편을 지나치는 사이 짧은 영상을 보는 모델이 8월·7월을 먼저 올렸다.
    team_up·together: 지난 영상을 다른 모델에게 맡기거나 한 요청에 묶는 함수와 그것을 여는 함수. 주력 모델이 쉬거나 하루 몫을 다 쓴
    뒤에도(stop["why"]) 다른 모델이 볼 수 있는 데까지는 이어서 본다. 새 영상은 그때와, 예비 모델이 먼저 볼 영상일 때(spare_first)만 다른 모델에게 맡긴다.
    """
    running: dict = {}
    gate = ""           # 열지 못하고 지나친 영상 가운데 가장 최근 날짜

    def leave(m: dict, reason: str) -> None:
        """영상 m 을 이번에는 지나친다. 그보다 오래된 지난 영상도 줄에서 뺀다 — 다음 실행이 m 부터 이어서 본다."""
        nonlocal gate
        stop.setdefault("late", reason)
        gate = max(gate, _day(m))
        keep = [x for x in queue if not x.get("late") or _day(x) >= gate]
        queue.clear()
        queue.extend(keep)
    with ThreadPoolExecutor(workers or WORKERS) as pool:
        while queue or running:
            while queue and len(running) < (workers or WORKERS):
                if not time_left():
                    stop["why"] = f"시간 상한({TIME_BUDGET_MIN}분)"
                    queue.clear()
                    break
                meta = queue.popleft()
                if meta.get("late") and _day(meta) < gate:      # 지나친 뒤에 다시 보려고 끼워 넣은 것
                    continue
                if has_text(meta["video_id"]):
                    yield meta, None
                    continue
                able = not stop.get("why") and can_open()       # 주력 모델이 볼 수 있는가
                if meta.get("late") or not able or generate_report.spare_first(meta):
                    hold = stop.get("why") or ("" if able else why()) or late_hold()
                    got = team_up(queue, meta, bool(hold), has_text) if team_up else ([meta], "")
                    if got is None and running:
                        queue.appendleft(meta)
                        break
                    team, model = got or ([meta], "")
                    if model:
                        running[pool.submit(together, team, model)] = team
                        continue
                    if meta.get("late") and (hold := late_hold()):
                        leave(meta, hold)
                        continue
                if able or (not stop.get("why") and rest and rest()):
                    running[pool.submit(look, meta)] = meta
                else:
                    stop.setdefault("why", why())       # 뒤에 집 PC 자막이 있는 새 영상과, 다른 모델이 볼 수 있는 것만 이어 간다
                    leave(meta, stop["why"])
            if running:
                done, _ = wait(running, return_when=FIRST_COMPLETED)
                for f in done:
                    seen = running.pop(f)
                    if isinstance(seen, dict):
                        yield seen, f.result
                    else:
                        for i, m in enumerate(seen):
                            yield m, partial(_one_of, f, i)


# 영상 직접 분석은 길이만큼 하루 예산(분)을 깎는다. 50분짜리 하나가 10분짜리 다섯 건 값이므로
# 영상으로 넘어갈 계층에서는 짧은 영상을 먼저 둔다. 길이를 모르면 가운데로 본다.
SHORT_MAX_SEC = 30 * 60
LONG_MIN_SEC = 60 * 60


def _length_bucket(c: dict) -> int:
    try:
        sec = float(c.get("duration"))
    except (TypeError, ValueError):
        return 1
    if sec <= 0:
        return 1
    return 0 if sec <= SHORT_MAX_SEC else (2 if sec > LONG_MIN_SEC else 1)


def _short_first(items: list, cap: float) -> list:
    """짧은 영상 → 보통 → 긴 영상 순. 각 구간 안에서는 채널을 번갈아 뽑는다."""
    out: list = []
    for b in (0, 1, 2):
        if len(out) >= cap:
            break
        out += _round_robin([c for c in items if _length_bucket(c) == b], cap - len(out))
    return out


def turn(c: dict, since: str, empty: set[str], scores: dict[str, int]) -> tuple:
    """볼 차례(큰 것부터) — 새 영상 → 빈 날을 메울 영상(최근 닷새 안) → 지난 영상. 셋 다 최신 날짜부터, 같은 날이면 점수가 높은 것부터.

    지난 영상끼리는 날짜보다 앞서는 기준이 없다(backlog.pick 의 설명).
    """
    day, s = (c.get("published") or "")[:10], max(1, scores.get(c["video_id"], 1))
    return day >= since, day in empty, day, s


def order_candidates(fresh: list, cap: float, has_cache, report: bool = False,
                     empty_dates: set[str] | None = None, scores: dict[str, int] | None = None, since: str = ""):
    """근거가 좋은 후보부터 오도록 정렬한다.

    since(날짜)가 있으면 <최신 날짜부터> 세운다(turn). 하루 요청 한도가 빠듯한 날에는 뒤쪽이 다음 날로 밀리는데,
    밀려도 되는 것은 지난주 영상이지 오늘 방송이 아니다(2026-12-24 사용자: '최신 영상부터 분석하고 지난 영상은 사용량이 남으면').

    scores(triage.rank)가 있으면 3점(배터리·전력·통상 직접) → 2점(경제 일반) → 1점(모름) 묶음 순으로 세우고,
    각 묶음 안에서 아래 순서를 따른다. since 와 함께 쓰면 같은 날 영상끼리만 이렇게 가른다.

    하루 쿼터가 빠듯해 뒤쪽 후보는 손도 못 대고 실행이 끝난다.
    즉 <어느 것을 먼저 두느냐>가 곧 그날의 발행량이다.

      1) 자막 캐시 있음 — 집 PC 가 받아 둔 전체 자막. 근거가 가장 확실해 리포트가
         실제로 나올 확률이 가장 높고, 쿼터도 텍스트 1회로 가장 싸다.
      2) 설명글 충분   — 텍스트 1회로 처리 가능. 다만 200자 설명만 보고
         '무관'으로 끝나는 일이 잦다(실측 21건).
      3) 나머지        — 영상 직접 분석으로 넘어간다. 영상 쿼터는 텍스트보다
         훨씬 빨리 바닥나므로 가장 뒤에 둔다.

    예전에는 1)에 별도 순위가 없어 3)에 섞여 맨 뒤로 밀렸다. 집 PC 로 자막을 모으는
    지금 구조에서는 가장 좋은 근거를 가장 늦게 쓰는 셈이라 순위를 앞으로 뺐다.

    각 계층 안에서는 채널을 번갈아 뽑아 한 채널이 독점하지 않게 한다.
    """
    def _has_desc(c) -> bool:
        return len((c.get("description") or "").strip()) >= MIN_CONTEXT_CHARS

    if since:
        groups: dict[tuple, list] = defaultdict(list)
        for c in fresh:
            groups[turn(c, since, empty_dates or set(), scores or {})].append(c)
        out, counts = [], [0, 0, 0, 0]
        for key in sorted(groups, reverse=True):
            got, n = order_candidates(groups[key], max(0, cap - len(out)), has_cache, report=True, empty_dates=empty_dates)
            out += got
            counts = [a + b for a, b in zip(counts, n)]
        return (out, tuple(counts)) if report else out

    if scores:
        out, counts = [], [0, 0, 0, 0]
        for k in (3, 2, 1):
            tier = [c for c in fresh if max(1, scores.get(c["video_id"], 1)) == k]
            got, n = order_candidates(tier, max(0, cap - len(out)), has_cache, report=True,
                                      empty_dates=empty_dates)
            out += got
            counts = [a + b for a, b in zip(counts, n)]
        return (out, tuple(counts)) if report else out

    # 통째로 빈 날이 있으면 <그날 올라온 영상>을 맨 앞에 세운다.
    #   리포트 날짜는 영상 게시일을 따르므로, 빈 칸을 실제로 채우는 것은 그날 영상뿐이다.
    #   근거가 좋은 순서(아래 계층)보다 이쪽이 먼저다 — 하루를 통째로 비우는 것보다
    #   얇은 글 한 건이 낫다는 것이 정해 둔 기준이다.
    gap: list = []
    if empty_dates:
        gap = [c for c in fresh if (c.get("published") or "")[:10] in empty_dates]
        picked = {id(c) for c in gap}
        fresh = [c for c in fresh if id(c) not in picked]

    cached = [c for c in fresh if has_cache(c["video_id"])]
    rest = [c for c in fresh if not has_cache(c["video_id"])]
    with_desc = [c for c in rest if _has_desc(c)]
    without = [c for c in rest if not _has_desc(c)]

    out: list = []
    for tier, pick in ((gap, _short_first), (cached, _round_robin),
                       (with_desc, _round_robin), (without, _short_first)):
        if len(out) >= cap:
            break
        out += pick(tier, cap - len(out))
    if report:
        return out, (len(cached), len(with_desc), len(without), len(gap))
    return out


def _extract_video_id(url: str) -> str | None:
    """watch?v=ID · shorts/ID · live/ID · youtu.be/ID · embed/ID · v/ID 에서 영상 id 추출.

    ※ 라이브 다시보기 링크(youtube.com/live/ID?si=...)에는 v= 파라미터가 없어
      예전 패턴으로는 id 를 못 뽑았다. 공유 버튼이 주는 형식이라 반드시 지원해야 한다.
    """
    for pat in (r"[?&]v=([\w-]{6,})", r"/shorts/([\w-]{6,})", r"/live/([\w-]{6,})",
                r"youtu\.be/([\w-]{6,})", r"/embed/([\w-]{6,})", r"/v/([\w-]{6,})"):
        m = re.search(pat, url or "")
        if m:
            return m.group(1)
    return None


def _seen_video_ids(reports: list[dict]) -> set[str]:
    """이미 리포트가 만들어진 영상 id (중복 생성 방지). video_id 필드 우선, 없으면 URL 파싱."""
    seen = set()
    for r in reports:
        vid = r.get("video_id") or _extract_video_id(r.get("video", ""))
        if vid:
            seen.add(vid)
    return seen


def main() -> int:
    if not os.getenv("GEMINI_API_KEY"):
        print("GEMINI_API_KEY 미설정 — 리포트 생성 단계를 건너뜁니다.", file=sys.stderr)
        return 0

    from config import BACKLOG_SINCE, MAX_AGE_DAYS, PAST_ON, SKIP_WORDS
    from site_settings import skipped
    import backlog
    import fetch_history
    from fetch_history import collect_history
    since = os.getenv("BACKLOG_SINCE", "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", since):
        since = BACKLOG_SINCE
    # RSS 는 채널당 최신 15개만 제공해 후보가 금방 고갈된다.
    # yt-dlp 채널 목록 조회는 (자막과 달리) Actions 에서도 막히지 않으므로,
    # 최근 MAX_AGE_DAYS 일 범위를 함께 열거해 후보 풀을 넓힌다.
    rss = collect_candidates()
    cutoff = (date.today() - timedelta(days=MAX_AGE_DAYS)).isoformat()
    # 키워드 미매치도 들고 나온다 — 설명글·게시일을 채운 뒤 아래에서 다시 본다.
    hist = collect_history(cutoff, keep_unmatched=not KEYWORD_GATE_STRICT)
    merged = {v["video_id"]: v for v in hist}
    merged.update({v["video_id"]: v for v in rss})   # 설명이 있는 RSS 쪽을 우선
    # ※ 위 update 가 <쇼츠를 되살린다>. RSS 에는 길이가 없어서 표식 없는 쇼츠를
    #   못 거르는데, 길이를 보고 뺀 hist 쪽 판단을 RSS 가 그대로 덮어쓰기 때문이다.
    #   2026-08-11 에 이 경로로 쇼츠 한 건이 실제로 발행됐다.
    #   길이를 아는 쪽의 판단이 이겨야 한다 — 병합 뒤에 한 번 더 걷어 낸다.
    shorts = fetch_history.short_ids()
    revived = [v for v in merged if v in shorts]
    for vid in revived:
        del merged[vid]
    candidates = sorted(merged.values(),
                        key=lambda v: v.get("published", ""), reverse=True)
    extra = f" · RSS 가 되살린 쇼츠 {len(revived)}건 제외" if revived else ""
    print(f"1차 후보 — RSS {len(rss)}건 + 최근 {MAX_AGE_DAYS}일 열거 {len(hist)}건 "
          f"→ 중복 제거 {len(candidates)}건{extra}")

    # 열거한 후보는 설명글이 0자다(extract_flat 이 설명을 안 준다).
    # 공식 API 로 설명글과 길이를 채운다 — 후보 200건이라도 4유닛이면 끝난다.
    # 키가 없으면 아무 일도 하지 않고 지금까지처럼 진행한다.
    import yt_meta
    yt_meta.enrich(candidates, MIN_CONTEXT_CHARS)
    # 그래도 게시일을 모르는 영상은 이번에 보지 않는다. 조회가 통째로 실패한 날(키 한도 등)에는 몇 해 전 영상까지 1,700편이
    # 날짜 없이 들어오는데, 그대로 두면 '오늘 글'로 올라간다. 날짜가 있는 RSS 후보만으로 이어 간다.
    if (undated := sum(1 for c in candidates if not (c.get("published") or ""))):
        print(f"  게시일을 모르는 {undated}건은 이번에 보지 않습니다" + ("" if yt_meta.available() else " — 공식 API 를 쓸 수 없습니다"))
        candidates = [c for c in candidates if c.get("published")]
    # 관리자 페이지에서 적어 둔 '건너뛸 낱말'. 판정으로 남기지 않는다 — 낱말을 지우면 다시 보게
    if (n_word := sum(1 for c in candidates if skipped(c.get("title") or "", SKIP_WORDS))):
        print(f"  건너뛸 낱말이 제목에 있는 {n_word}건을 뺍니다")
        candidates = [c for c in candidates if not skipped(c.get("title") or "", SKIP_WORDS)]
    # 회원 전용 영상은 열리지 않는다. 목록이 이상하게 길면(후보의 5분의 1 넘게) 믿지 않고 예전처럼 열어 본다.
    members = backlog.members_only(since)
    closed = set(members)
    if (n_closed := sum(1 for c in candidates if c["video_id"] in closed)) > max(20, len(candidates) // 5):
        print(f"  회원 전용 목록에 후보 {n_closed}건이 들어 있어 쓰지 않습니다 — 목록이 바뀌었는지 확인하세요", file=sys.stderr)
        members, closed = {}, set()
    elif n_closed:
        print(f"  회원 전용이라 열 수 없는 {n_closed}건을 뺍니다")
    candidates = [c for c in candidates if c["video_id"] not in closed]
    # 아카이브를 여기서 한 번만 읽는다 — _seen_video_ids·_empty_dates 둘 다 이
    # 리스트가 필요한데, 예전에는 각자 호출해 같은 reports.json
    # (지금 580KB대)을 실행마다 두 번 읽고 파싱했다.
    existing_reports = load_existing()
    seen = _seen_video_ids(existing_reports)
    # 발행된 것뿐 아니라 <이미 판정이 끝난> 것도 제외한다. 그러지 않으면 30일 후보 풀
    # 안의 '무관' 영상을 매 실행 다시 Gemini 에 물어보며 하루치 쿼터를 거기서 다 쓴다.
    skip_store = seen_store.load()
    blocked = seen_store.blocked_ids(skip_store)
    # 집 PC 가 자막을 올려 준 영상은 재시도 기한(7일)을 기다리지 않고 즉시 다시 본다.
    # 그러지 않으면 자막을 애써 올려 놓고도 일주일간 아무 일이 일어나지 않는다.
    #
    # '근거부족'뿐 아니라 '무관(설명글만 보고 판단)'도 함께 푼다.
    #   설명글 200자만 보고 내린 무관 판정이 바로, 자막이 생기면 뒤집힐 수 있는 판단이다
    #   (seen_store.RETRYABLE 이 그래서 둘을 함께 묶고 있다).
    #   여기서 '근거부족'만 풀면, 정작 되돌려야 할 쪽을 그대로 묶어 두게 된다.
    import transcript_cache
    freed = {v for v in blocked
             if skip_store.get(v, {}).get("reason") in seen_store.RETRYABLE
             and transcript_cache.has(v)}
    blocked -= freed

    # 최근에 <통째로 빈 날>이 있으면 재시도 기한을 기다리지 않고 다시 집어 든다.
    # (2026-08-16 이 이 경우였다 — seen_store.thaw 주석 참고)
    empty = _empty_dates(existing_reports)
    thawed: set[str] = set()
    if empty:
        thawed = set(seen_store.thaw(skip_store, blocked, DAILY_FLOOR_THAW, empty,
                                     {c["video_id"]: c.get("published") or "" for c in candidates}))
        blocked -= thawed
        print(f"  빈 날 {len(empty)}일({', '.join(sorted(empty))}) — 그날 영상이면 기한 전이라도 다시 봅니다")

    print(f"  {seen_store.summary(skip_store)} → 이번 실행 제외 {len(blocked)}건"
          + (f" · 자막이 새로 생겨 {len(freed)}건 해제" if freed else "")
          + (f" · 빈 날이 있어 기한 전 {len(thawed)}건 해제" if thawed else ""))
    # 이제야 설명글·원제목·게시일이 손에 있다. 열거 단계에서 <제목만> 보고 내린 판정을 여기서 다시 한다.
    #   이미 본 영상을 먼저 빼야 '미매치 상한'이 처음 보는 영상에 돌아간다(_regate 주석 참고).
    n_pool = len(candidates)
    candidates = _regate(candidates, cutoff, skip=seen | blocked)
    fresh = [c for c in candidates
             if c["video_id"] not in seen and c["video_id"] not in blocked]

    # 볼 순서를 한 번의 호출로 정한다. 명백히 무관한 것만 뒤로 미루고, 애매하면 영상을 열어 본다.
    #   지난 실행에서 이미 점수를 받은 영상은 다시 묻지 않는다 — 밀린 100여 편을 매 실행 두 번씩 다시 묻고 있었다.
    import triage
    past = backlog.load()
    for vid in closed & set(past["items"]):
        del past["items"][vid]
    if members:                 # 받지 못했으면 앞서 적어 둔 목록을 그대로 둔다
        past["closed"] = members
    given_up = generate_report.day_budget().setdefault("not_past", {})      # 지난 영상용 모델이 못 보는 영상 — 다시 묻지 않는다
    given_up.update(dict.fromkeys(past.get("not_past") or [], 1))
    blind = generate_report.day_budget().setdefault("no_text", {})          # 주력 모델도 자막을 확인하지 못한 지난 영상 — 날이 바뀌어도 이어서 센다
    # 며칠 쉬었다가 다시 볼 날이 된 영상은 새로 센다 — 그대로 이어 세면 자막을 묻지도 않고 '이번에도 안 됐다'고 적는다
    due = {v for v, e in skip_store.items() if e.get("reason") == seen_store.REASON_NO_CONTEXT and v not in blocked}
    blind.update({v: max(n, blind.get(v, 0)) for v, n in (past.get("no_text") or {}).items() if v not in due})
    scores = {c["video_id"]: past["items"][c["video_id"]][1] for c in fresh
              if past["items"].get(c["video_id"], ["", -1])[1] >= 0}
    if (ask := [c for c in fresh if c["video_id"] not in scores]):
        scores.update(triage.rank(ask))
    elif fresh:
        triage.LAST = f"{len(fresh)}건 모두 지난 실행에서 매긴 점수를 씀(호출 0회)"
    backlog.note(past, fresh, scores)
    off = [c for c in fresh if scores.get(c["video_id"]) == 0]
    for c in off:
        seen_store.record(skip_store, c["video_id"], seen_store.REASON_OFFTOPIC, c.get("title", ""))
        print(f"    · 제목으로 선별 제외: [{c.get('channel','')}] {(c.get('title') or '')[:50]}")
    fresh = [c for c in fresh if scores.get(c["video_id"]) != 0]
    # 신규 0건일 때 원인(수집 실패인지 / 이미 처리된 것인지)을 즉시 알 수 있게 남긴다
    if not fresh:
        if not n_pool:
            print("  [진단] 1차 후보 0건 — RSS 수집 실패 또는 키워드 미매치 (위 [rss] 줄 확인)",
                  file=sys.stderr)
        else:
            print(f"  [진단] 후보 {n_pool}건이 모두 처리 완료된 영상 — 신규 없음",
                  file=sys.stderr)

    # 지난 영상 — 최신 목록에서 밀려난 것과 30일보다 오래된 것. 앞으로 올라올 새 영상의 몫을 빼고 남은 요청으로만 본다.
    judged = {v for v, e in skip_store.items() if e.get("reason") not in seen_store.RETRYABLE}
    filling = PAST_ON and yt_meta.available()
    try:
        more = backlog.fill(past, since, seen | judged | closed, blocked | {c["video_id"] for c in candidates},
                            generate_report.past_capacity(), _round_robin) if PAST_ON else []
        if not PAST_ON:
            print("  [지난 영상] 관리자 페이지에서 꺼 두었습니다 — 새 영상만 봅니다")
    except Exception as exc:  # noqa: BLE001 — 지난 영상은 덤이다. 여기서 틀어져도 새 영상은 그대로 본다
        print(f"  [지난 영상] 고르지 못했습니다 — {exc.__class__.__name__}: {str(exc)[:80]}", file=sys.stderr)
        more = []
    scores.update({c["video_id"]: past["items"][c["video_id"]][1] for c in more})
    fresh += more
    backlog.save(past)          # 실행이 중간에 끊겨도 받아 둔 목록과 점수는 남긴다

    cap = float("inf") if MAX_CANDIDATES_PER_RUN is None else MAX_CANDIDATES_PER_RUN
    recent = (date.today() - timedelta(days=NEW_DAYS - 1)).isoformat()
    single = set(past.get("alone") or [])       # 앞 실행에서 묶어 보다 어긋난 영상 — 이번에도 한 편씩 본다
    for c in fresh:             # 최근 사흘 것(과 빈 날을 메울 것)만 새 영상이다. 나머지는 새 영상 몫을 남기고 본다
        day = (c.get("published") or "")[:10]
        c["late"] = day < recent and day not in empty
        c["prime"] = scores.get(c["video_id"]) == 3     # 배터리·전력·통상을 직접 다룬 것 — 지난 영상용 모델에게 맡기지 않는다
        c["alone"] = c["video_id"] in single
    fresh, tiers = order_candidates(fresh, cap, transcript_cache.has, report=True,
                                    empty_dates=empty, scores=scores, since=recent)
    line = [c for c in fresh if c["late"]]
    if (bad := backlog.misplaced(line)):        # 있어서는 안 되는 일 — 순서를 정하는 곳이 또 어긋나도 여기서 바로 세운다
        print(f"  ‼ 지난 영상 줄이 날짜순이 아닙니다({bad}곳) — 최신 날짜부터 다시 세웁니다", file=sys.stderr)
        line.sort(key=lambda c: (c.get("published") or "")[:10], reverse=True)
        fresh = [c for c in fresh if not c["late"]] + line
    # 몫이 모자라 줄에 담지 못한 영상이 있으면, 그보다 오래된 것은 이번에 보지 않는다 — 열면 그 영상을 말없이 앞지른다
    if filling and (edge := backlog.edge(past, {c["video_id"] for c in fresh}, seen | judged | closed | blocked)):
        if (n_cut := sum(1 for c in line if _day(c) < edge)):
            print(f"  [지난 영상] {edge} 영상을 줄에 다 담지 못해, 그보다 오래된 {n_cut}편은 다음 실행에서 봅니다")
            line = [c for c in line if _day(c) >= edge]
            fresh = [c for c in fresh if not c["late"]] + line
    n_new = sum(1 for c in fresh if (c.get("published") or "")[:10] >= recent)
    n3, n2 = (sum(1 for c in fresh if scores.get(c["video_id"]) == k) for k in (3, 2))
    print(f"  처리 순서: 최근 {NEW_DAYS}일 영상 {n_new}건 먼저 · 이어서 지난 영상 {len(fresh) - n_new}건을 최신 날짜부터"
          f" (배터리·전력·통상 직접 {n3} · 경제 일반 {n2} · 제목으로 모름 {len(fresh) - n3 - n2})"
          + (f" (빈 날 영상 {tiers[3]}건은 맨 앞)" if tiers[3] else "")
          + (f" · 집 PC 자막 {tiers[0]}건" if tiers[0] else ""))

    # 근거(자막·설명) 게이트에 전부 걸려 '신규 0건'이 나올 때 원인을 바로 알 수 있게,
    # 처리 전에 후보들이 들고 있는 설명글 길이 분포를 남긴다.
    n_none = sum(1 for c in fresh if not (c.get("description") or "").strip())
    n_thin = sum(1 for c in fresh
                 if 0 < len((c.get("description") or "").strip()) < MIN_CONTEXT_CHARS)
    n_ok = len(fresh) - n_none - n_thin
    print(f"  후보 설명글: 충분({MIN_CONTEXT_CHARS}자+) {n_ok}건 · 부족 {n_thin}건 · 없음 {n_none}건")
    if fresh and n_ok == 0:
        print("  [진단] 설명글이 충분한 후보가 0건 — 공식 API(YOUTUBE_API_KEY)와 "
              "위 [rss]/[hist] 줄이 정상인지 확인하세요.", file=sys.stderr)

    dist = ", ".join(f"{k} {sum(1 for c in fresh if c['channel'] == k)}"
                     for k in dict.fromkeys(c["channel"] for c in fresh))
    cap_label = "무제한" if MAX_CANDIDATES_PER_RUN is None else MAX_CANDIDATES_PER_RUN
    print(f"후보 풀 {n_pool}건 · 신규 {len(fresh)}건 처리 (상한 {cap_label})")
    print(f"  처리 분배: {dist or '없음'}")

    new_reports = []
    n_drafts = n_error = n_skip = n_defer = 0
    started = time.monotonic()
    budget = TIME_BUDGET_MIN * 60
    generate_report.DEADLINE = started + budget + FINISH_SEC
    quota_hit = False
    waiting = {c["video_id"]: c for c in fresh}         # 아직 손대지 못한 영상
    stop: dict = {}
    n_saved = 0

    def save_progress() -> None:
        nonlocal n_saved
        if len(new_reports) > n_saved:
            merge(new_reports[n_saved:])
            n_saved = len(new_reports)
        # 판정도 함께 남긴다 — 다음 실행이 같은 영상을 처음부터 다시 물어보지 않게 한다.
        seen_store.save(skip_store)

    queue, again, unread = deque(fresh), set(), set()       # again: 한 번 더 본 것 · unread: 열어 봤지만 끝내 못 본 것

    def put_back(meta: dict) -> None:
        """이번 실행에서 다시 볼 영상을 남은 새 영상 뒤, 지난 영상 몇 편 다음에 끼운다.

        2026-12-24 까지 지난 영상은 맨 끝으로 보냈다. 줄이 수백 편이라 그 실행에서는 다시 차례가 오지 않아, 최신 날짜인데도 뒤 날짜에 밀렸다.
        """
        first_late = next((i for i, m in enumerate(queue) if m.get("late")), len(queue))
        queue.insert(min(len(queue), first_late + WORKERS * 2), meta)

    opened = open_ahead(queue, look_at_video, can_open=video_left, has_text=transcript_cache.has,
                        time_left=lambda: time.monotonic() - started <= budget, stop=stop, rest=wait_out_overload, why=why_stopped,
                        late_hold=lambda: generate_report.past_hold(sum(1 for c in waiting.values() if c.get("late") and not generate_report.fits_past(c))),
                        team_up=_team_up, together=generate_report.look_together)
    for meta, looked in opened:
        waiting.pop(meta["video_id"], None)
        try:
            result = process_video(meta, looked=looked)
            if result:
                print(f"  ✔ 생성: {result['id']}")
                new_reports.append(result)
                if len(new_reports) - n_saved >= SAVE_EVERY:
                    save_progress()
            else:
                n_drafts += 1
                # 설명글만 보고 내린 '무관'은 근거가 약하다. 자막이 열리면 판단이
                # 달라질 수 있으므로 영구 배제하지 않고 나중에 다시 본다.
                reason = seen_store.irrelevant_reason(meta.get("_evidence", ""))
                seen_store.record(skip_store, meta["video_id"], reason,
                                  meta.get("title", ""))
                weak = "" if reason == seen_store.REASON_IRRELEVANT else " (나중에 재확인)"
                if weak:                # 영상을 열지 못해 설명글만 보고 판단했다 — 며칠 뒤에 다시 연다
                    backlog.stick(past, meta, "shut")
                print(f"  – drafts(무관 판정){weak}: {meta['title'][:40]}")
        except NotAttempted as exc:
            # 붐벼서 못 본 것은 이번 실행 안에서 한 번 더 본다 — 맨 뒤로 보낸다.
            if isinstance(exc, TryAgain) and meta["video_id"] not in again and not stop.get("why"):
                again.add(meta["video_id"])
                backlog.stick(past, meta, exc.kind)     # 다시 차례가 오지 않으면 이것이 남은 까닭이다
                put_back(meta)
                waiting[meta["video_id"]] = meta
                print(f"  – 뒤로 미룸(이번 실행에서 다시): {meta['title'][:38]} — {exc}", file=sys.stderr)
                continue
            # 오늘 못 본 것뿐이다 — 판정으로 남기지 않는다.
            # 남기면 7일짜리 차단이 걸려, 원인이 사라진 뒤에도 계속 묻힌다.
            n_defer += not meta.get("late")
            unread.add(meta["video_id"])
            backlog.stick(past, meta, exc.kind)
            print(f"  – 보류(판정 안 남김): {meta['title'][:38]} — {exc}", file=sys.stderr)
        except InsufficientContext as exc:
            n_skip += 1
            seen_store.record(skip_store, meta["video_id"],
                              seen_store.REASON_NO_CONTEXT, meta.get("title", ""))
            backlog.stick(past, meta, exc.kind)
            print(f"  – 건너뜀(근거부족): {meta['title'][:38]} — {exc}", file=sys.stderr)
        except Throttled:
            # 분당 제한 등 — 이 건만 건너뛰고 계속 간다(실행 전체를 접지 않는다)
            n_error += 1
            unread.add(meta["video_id"])
            backlog.stick(past, meta, "busy")
            print(f"  – 건너뜀(일시 제한): {meta['title'][:38]}", file=sys.stderr)
        except QuotaExhausted:
            quota_hit = True
            waiting[meta["video_id"]] = meta
            unread.add(meta["video_id"])
            print(f"  ! 일일 쿼터 소진 — 이번 실행 조기 종료 (성공 {len(new_reports)}건 저장)",
                  file=sys.stderr)
            opened.close()
            break
        except Exception as exc:  # noqa: BLE001
            n_error += 1
            unread.add(meta["video_id"])
            backlog.stick(past, meta, "error")
            print(f"  ! 실패 {meta.get('video_id')}: {' '.join(str(exc).split())[:120]}",
                  file=sys.stderr)

    # 새 영상과 지난 영상을 갈라 센다 — 지난 영상은 수천 편이라 섞어 세면 '새 영상이 밀렸다'로 읽힌다
    n_late = sum(1 for c in waiting.values() if c.get("late"))
    n_left = len(waiting) - n_late
    late_ids = {c["video_id"] for c in fresh if c.get("late")}
    n_past = sum(1 for r in new_reports if r.get("video_id") in late_ids)
    if n_left:
        print(f"  ! 여기서 마무리합니다 — 남은 후보 {n_left}건은 다음 실행이 이어서 봅니다", file=sys.stderr)

    save_progress()
    past["not_past"] = list(given_up)
    past["no_text"] = {v: n for v, n in blind.items() if v in late_ids or v in (past.get("no_text") or {})}
    past["alone"] = list(single | {c["video_id"] for c in fresh if c.get("alone")})
    backlog.label(past, fresh, given_up)
    past["left"] = generate_report.why_left([c for c in waiting.values() if c.get("late")])
    backlog.settle(past, seen | {r.get("video_id") for r in new_reports}, skip_store)
    held = (stop.get("late") or stop.get("why") or ("일일 쿼터 소진" if quota_hit else "")).split("(")[0]
    # 지난 영상 채우기를 꺼 두었으면 최근 30일 후보만 본다 — 목록에 남은 것은 순서를 따질 대상이 아니다
    aside = closed if filling else closed | (set(past["items"]) - {c["video_id"] for c in fresh})
    order_line = backlog.watch(past, line, {v for v, c in waiting.items() if c.get("late")} | unread, aside, held,
                               tried=again | unread | seen_store.blocked_ids(skip_store))
    backlog.save(past)
    # 한 줄 결산 — '왜 오늘 업데이트가 적은지'를 로그 한 줄로 알 수 있게 한다
    v_ok, v_fail = video_usage()
    print(f"완료 — 신규 {len(new_reports)}건(그중 지난 영상 {n_past}건) · 무관판정 {n_drafts}건 · 근거부족 건너뜀 {n_skip}건 · "
          f"오류 {n_error}건 · 보류 {n_defer}건 · 제목 선별 {len(off)}건 (후보 {n_pool} → 신규후보 {len(fresh)})")
    # <왜 멈췄는가>는 이 요약 안에 있어야 한다.
    #   예전에는 이 줄이 '완료' 위에 있었는데, 로그가 길어 도구가 끝에서부터만 읽히다
    #   보니 정작 원인 줄에 닿지 못하는 일이 반복됐다(2026-08-18, 여덟 번).
    #   결론은 전부 <끝 스무 줄> 안에 모여 있어야 한다.
    #   ※ 사유를 정확히 적는 것도 중요하다. 예전에는 쿼터로 멈춘 실행도 '시간 상한'
    #     이라고 찍어서, 76초 만에 끝난 실행이 '35분 상한에 걸렸다'고 말하고 있었다.
    if n_left:
        why = "일일 쿼터 소진" if quota_hit else stop.get("why", "알 수 없음")
        print(f"  멈춘 이유: {why} — {n_left}건 미처리 (다음 실행에서 이어서)")
    else:
        print("  멈춘 이유: 없음 — 새 영상을 끝까지 처리했습니다"
              + (f". {n_defer}건은 열어 봤지만 다 확인하지 못해 다음 실행이 다시 봅니다" if n_defer else ""))
    print(f"  지난 영상: {backlog.summary(past)}"
          + (f" · 이번에 고른 것 중 {n_late}편은 못 봄({held or '한도'})" if n_late else ""))
    print(f"  순서 점검: {order_line}")
    print(f"  영상 직접 분석: 성공 {v_ok}건 / 실패 {v_fail}건 (실행당 상한 {VIDEO_ANALYSIS_MAX}건)")
    # 하루치 영상 예산을 다음 실행에 넘긴다 — 컨테이너가 매번 새로 뜨므로 파일로만 이어진다.
    try:
        import video_budget
        from generate_report import day_budget
        video_budget.save(day_budget())
        print(f"  영상 예산: {video_budget.summary(day_budget())}")
        from generate_report import usage_line
        print(f"  토큰: {usage_line()}")
        import triage as _tr
        print(f"  선별: {_tr.LAST}")
    except Exception as exc:  # noqa: BLE001
        print(f"  영상 예산 저장 실패 — {exc.__class__.__name__}", file=sys.stderr)
    # 로그 앞부분까지 거슬러 올라가지 않고도 이번 실행의 상태를 알 수 있게,
    # 흩어져 있던 결론을 <끝에 한 줄로> 모아 둔다.
    try:
        import gh_models as _gh
        from generate_report import TEXT_BACKEND
        who = ("Gemini(주력)" if TEXT_BACKEND != "gh"
               else "GitHub Models(주력)" if _gh.ENABLED else "Gemini(주력) → 한도 소진 시 NVIDIA(GitHub Models 는 꺼 둠 · OpenAI 는 쓰지 않음)")
        print(f"  텍스트 처리: {who}"
              + (f" · 남은 한도 {_gh.LAST_QUOTA}" if _gh.LAST_QUOTA else ""))
    except Exception:
        pass
    print(f"  후보 재판정: {REGATE_LAST}")
    # 키를 여러 개 두는 이유가 바로 이 줄이다 — 몇 개를 썼는지 보여야 더 넣을지 안다.
    try:
        import gemini_keys
        import nvidia_models
        line = f"  Gemini 키: {gemini_keys.summary()}"
        if nvidia_models.key_count():
            line += f" · NVIDIA({nvidia_models.summary()}) 예비 {nvidia_models.usage()}건"
        print(line)
    except Exception:  # noqa: BLE001
        pass
    try:
        import yt_meta as _ym
        print(f"  공식 API: {_ym.LAST}")
    except Exception:  # noqa: BLE001
        pass
    write_state(left=n_left + n_defer, new=len(new_reports), quota_hit=quota_hit,
                new_ids=[r["id"] for r in new_reports])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
