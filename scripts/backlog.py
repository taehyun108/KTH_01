"""아직 보지 않은 지난 영상 목록 — 새 영상을 다 보고 남은 한도로, 최신 날짜부터 이어서 채운다.

왜 필요한가 (2026-12-23 사용자 요청: 새 채널을 늘리는 대신 지금 채널의 지난 영상으로 채운다)
  파이프라인이 보는 것은 채널마다 최신 120편, 그중 최근 30일이다. 그래서
    · 하루에 스무 편 넘게 올리는 채널은 120편이 일주일치도 안 돼, 그 뒤로 밀린 영상은 30일 안인데도 다시는 후보가 되지 않는다
    · 예전 규칙이 설명글만 보고 '무관'으로 버린 영상(되짚어 보니 57건 중 56건이 관련 영상)도 30일이 지나면 그대로 묻힌다
  여기서는 채널의 업로드 목록을 공식 API 로 끝까지 받아 두고, 아직 안 본 것만 남긴다.

남기는 것 (site/data/backlog.json)
  not_past 는 지난 영상용 모델(generate_report.PAST_MODEL)이 끝까지 봤는지 확인되지 않은 영상들이다. 그 모델에게 시각 없는 자막이 가는 것은
  영상마다 정해져 있어 다시 물어도 같다 — 주력·예비 모델이 본다.
  no_text 는 주력 모델이 자막을 끝까지 봤는지 확인하지 못한 횟수다. 두 번이면 자막은 그만 묻고 남는 화면·음성 분으로만 본다.
  order 는 마지막 실행이 지난 영상을 어느 날짜부터 어디까지 보았고, 더 최근인데 남긴 것이 몇 편인지다(watch). 관리자 페이지가 그대로 보여 준다.
  alone 은 다른 영상과 묶어 보다 어긋난 영상들이다. 회원 전용 영상 하나가 섞이면 묶음이 통째로 열리지 않으므로 다음 실행에서도 한 편씩 본다.
  영상마다 [게시일, 채널, 점수] 셋뿐이다. 제목·설명은 볼 차례가 왔을 때 공식 API 로 다시 받는다(50편에 1유닛).
  점수는 triage 와 같다(3 배터리·전력·통상 직접 · 2 경제 일반 · 1 모름 · 0 무관). 한 번 매긴 점수는 다시 묻지 않는다.

비용
  유튜브 API  목록 50편에 1유닛. 처음 한 번만 끝까지 받고(1월부터 약 200유닛), 그 뒤로는 하루 한 번 지난번에 받은 곳까지만 받는다.
  Gemini      점수는 80편에 요청 한 번, 분석은 한 편에 한두 번. 앞으로 올라올 새 영상의 몫을 뺀 나머지만 쓴다(video_budget.past_room).

실행
    python scripts/backlog.py --count [YYYY-MM-DD]    저장하지 않고 몇 편이 남았는지만 센다
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone

from config import (CHANNELS, DATA_DIR, KW_APPLICATION, KW_DIRECT, KW_EN_APPLICATION, KW_EN_DIRECT, KW_EN_TRADE,
                    KW_TRADE, PAUSED, SKIP_WORDS)
from site_settings import skipped

BACKLOG_JSON = DATA_DIR / "backlog.json"
API_URL = "https://www.googleapis.com/youtube/v3/playlistItems"
PAGE = 50
MAX_PAGES = 200             # 채널 하나에 1만 편 — 멈추지 않는 목록을 막는 비상용
TIMEOUT_SEC = 30
OVERLAP_DAYS = 3            # 이어 받을 때 겹쳐 보는 날수(예약 공개로 순서가 어긋난 영상을 놓치지 않게)

UNSCORED, HINTED = -1, -2   # 아직 점수를 안 매긴 영상 · 그중 제목에 배터리·전력·통상 낱말이 있어 먼저 매길 영상
HINT = KW_DIRECT + KW_APPLICATION + KW_TRADE + KW_EN_DIRECT + KW_EN_APPLICATION + KW_EN_TRADE
SCORE_CALLS = 6             # 한 실행에서 점수를 매기는 데 쓸 호출 수(한 번에 80편)
GIVE_UP = 3                 # 이만큼 열어 봐도 근거를 못 찾은 영상은 그만 본다
PAST_AFTER = 3              # 올라온 지 이만큼(일) 넘은 것이 '지난 영상'이다 — 목록 화면의 '○○ 추가' 표시(app.js addedNote)와 같은 기준
SEEN_DAYS = 30              # 하루에 지난 영상을 몇 편 보았는지 이만큼(일) 적어 둔다
# 그날그날의 시황 — '전체보기'는 따로 올린 꼭지들과 내용이 겹친다. 그래서 <같은 날> 영상 가운데서만 뒤에 본다.
#   2026-12-28 까지는 날짜와 상관없이 맨 뒤였다. 사용자는 '최신 영상부터'라고만 했는데 여기서 예외를 둔 탓에, 7월 경제 영상이 12월 시황보다 먼저 올라왔다.
BRIEF = re.compile(r"시황|마켓\s*워치|모닝\s*브리핑|클로징벨|전체보기|오늘의 주식|오늘아침|Market Clos", re.I)

units = 0                   # 이번 실행에서 쓴 유튜브 API 유닛


def _page(playlist: str, token: str = "") -> tuple[int, dict]:
    """목록 한 쪽. (상태 코드, 내용). 주소에 키가 들어 있으므로 오류 본문은 찍지 않는다."""
    global units
    import requests
    from yt_meta import api_key

    units += 1
    params = {"part": "snippet,contentDetails", "playlistId": playlist, "maxResults": PAGE, "key": api_key(),
              "fields": "nextPageToken,items(snippet(title,publishedAt),contentDetails(videoId,videoPublishedAt))"}
    if token:
        params["pageToken"] = token
    try:
        r = requests.get(API_URL, timeout=TIMEOUT_SEC, params=params)
        return r.status_code, (r.json() if r.status_code == 200 else {})
    except Exception as exc:  # noqa: BLE001 — 예외 문구에는 키가 든 주소가 섞일 수 있어 종류만 남긴다
        print(f"  [지난 영상] 목록 호출 실패 — {exc.__class__.__name__}", file=sys.stderr)
        return 0, {}


def _walk(playlist: str, since: str, page) -> tuple[list[tuple[str, str, str]], bool, int]:
    """목록 하나를 since(날짜)까지 거슬러 올라간 [(id, 게시일, 제목)] · 끝까지 받았는가 · 마지막 상태 코드."""
    out: list[tuple[str, str, str]] = []
    token, code = "", 0
    for _ in range(MAX_PAGES):
        code, data = page(playlist, token)
        if code != 200:
            break
        rows = []
        for it in data.get("items") or []:
            d, s = it.get("contentDetails") or {}, it.get("snippet") or {}
            day = (d.get("videoPublishedAt") or s.get("publishedAt") or "")[:10]
            if d.get("videoId") and day:
                rows.append((d["videoId"], day, s.get("title") or ""))
        out += [r for r in rows if r[1] >= since]
        token = data.get("nextPageToken") or ""
        # 예약 공개한 영상은 순서가 며칠 어긋나기도 한다 — 한 쪽이 통째로 기준일보다 오래됐을 때 멈춘다
        if not token or (rows and all(r[1] < since for r in rows)):
            return out, True, code
    return out, False, code


def uploads(channel: dict[str, str], since: str, page=_page) -> tuple[list[tuple[str, str, str]], bool]:
    """since(날짜)까지 거슬러 올라간 본편 목록 [(id, 게시일, 제목)] 과, 끝까지 받았는가.

    UULF 로 시작하는 목록은 쇼츠와 라이브를 뺀 본편만 담는다. 없는 채널이면 전체 업로드(UU)로 받는다 — 쇼츠는 뒤에서 길이로 거른다.
    """
    for prefix in ("UULF", "UU"):
        out, ok, code = _walk(prefix + channel["channel_id"][2:], since, page)
        if ok:
            return out, True
        if code == 404 and not out:
            continue                    # 이 채널에는 본편 목록이 없다 → 전체 업로드로
        print(f"  [지난 영상] {channel['name']}: 목록을 끝까지 받지 못했습니다(HTTP {code}) — {len(out)}편까지", file=sys.stderr)
        return out, False
    return [], False


def members_only(since: str, page=_page) -> set[str]:
    """회원 전용 영상의 id. 구글도 열지 못하는데 채널 목록(yt-dlp)에는 섞여 나오므로 열어 보기 전에 뺀다.

    세 편 묶음에 하나만 섞여도 묶음이 통째로 실패한다 — 2026-12-25 새벽 실행에서 열세 번 가운데 네 번이 그랬다.
    UUMO 로 시작하는 목록이 채널의 회원 전용 영상만 담는다. 공식 문서에는 없지만, 그때까지 '권한 없음'으로 확인된 15편이 모두 들어 있었다.
    회원제가 없는 채널은 404 다. 받지 못하면 빈 채로 둔다 — 예전처럼 열어 보고 안다.
    """
    import yt_meta
    if not yt_meta.available():
        return set()
    return {row[0] for ch in CHANNELS for row in _walk("UUMO" + ch["channel_id"][2:], since, page)[0]}


# ── 목록 파일 ────────────────────────────────────────────────────────────
def load() -> dict:
    """{"since", "checked"(마지막으로 받은 날), "through"{채널: 어디까지 받았나}, "seen"{날: 그날 본 지난 영상 수}, "items"{영상: [게시일, 점수, 채널]}}"""
    empty = {"since": "", "checked": "", "through": {}, "seen": {}, "order": {}, "not_past": [], "alone": [], "no_text": {}, "items": {}}
    try:
        data = json.loads(BACKLOG_JSON.read_text(encoding="utf-8"))
        items = {}
        for vid, row in data["items"].items():
            day, score, name = row.split("|", 2)
            items[vid] = [day, int(score), name]
    except (OSError, ValueError, KeyError, AttributeError):
        return empty                    # 없거나 깨졌으면 처음부터 다시 받는다(100유닛 남짓)
    return {**empty, **data, "items": items}


def save(state: dict) -> None:
    rows = sorted(state["items"].items(), key=lambda kv: (kv[1][0], kv[0]), reverse=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    BACKLOG_JSON.write_text(json.dumps(
        {"since": state["since"], "checked": state["checked"], "through": state["through"],
         "seen": dict(sorted((state.get("seen") or {}).items())[-SEEN_DAYS:]), "order": state.get("order") or {},
         **{k: sorted(set(state.get(k) or []) & set(state["items"])) for k in ("not_past", "alone")},
         "no_text": {vid: n for vid, n in sorted((state.get("no_text") or {}).items()) if vid in state["items"]},
         "items": {vid: "|".join(map(str, row)) for vid, row in rows}}, ensure_ascii=False, indent=1), encoding="utf-8")


# ── 채우기 ──────────────────────────────────────────────────────────────
def refresh(state: dict, since: str, known: set[str], page=_page, today: str = "") -> int:
    """채널의 업로드 목록에서 처음 보는 영상을 더하고 그 수를 돌려준다. 하루 한 번, 지난번에 받은 곳까지만 받는다.

    known: 이미 발행했거나 판정이 끝난 영상. since 를 앞당기면 그 달까지 처음부터 다시 받고, 늦추면 그보다 앞선 영상은 그 자리에서 뺀다.
    """
    from fetch_rss import _hits_in
    from video_budget import _today
    today = today or _today()
    items, through = state["items"], state["through"]
    wider = not state["since"] or since < state["since"]
    if not wider:               # 오늘 목록을 이미 받았어도 바로 뺀다. 날짜를 적어 두어야 다시 앞당겼을 때 처음부터 받는다
        state["since"] = since
        for vid in [v for v, row in items.items() if row[0] < since]:
            del items[vid]
    if state["checked"] == today and not wider and all(c["channel_id"] in through for c in CHANNELS):
        return 0
    added = 0
    for ch in CHANNELS:
        cid = ch["channel_id"]
        done = "" if wider else through.get(cid) or ""
        start = max(since, (date.fromisoformat(done) - timedelta(days=OVERLAP_DAYS)).isoformat()) if done else since
        vids, ok = uploads(ch, start, page)
        for vid, day, title in vids:
            if vid not in items and vid not in known:
                items[vid] = [day, HINTED if _hits_in(title, HINT) else UNSCORED, ch["name"]]
                added += 1
        through[cid] = today if ok else done    # 받다 만 채널은 다음 날 그 자리부터 다시
    state.update(since=since, checked=today)
    return added


_meta: dict[str, dict] = {}         # 이번 실행에서 이미 받아 둔 제목·설명·길이


def describe(state: dict, vids: list[str]) -> list[dict]:
    """공식 API 로 제목·설명·길이를 받아 파이프라인이 쓰는 후보 모양으로. 지워졌거나 쇼츠인 영상은 목록에서 뺀다."""
    import yt_meta
    from fetch_history import is_short
    items = state["items"]
    ask = [v for v in vids if v not in _meta]
    for part in (ask[i:i + PAGE] for i in range(0, len(ask), PAGE)):
        got = yt_meta.fetch(part)
        if not got:
            break                       # 조회 실패 — 다음 실행에서 다시 한다
        for v in part:
            m = got.get(v)
            if not m or is_short(m["duration"], m["title"], m["description"]):
                items.pop(v, None)
            elif m["live"] == "none":   # 예약·방송 중인 것은 끝난 뒤에
                _meta[v] = {"video_id": v, "title": m["title"], "description": m["description"], "channel": items[v][2],
                            "published": m["published"] or items[v][0], "duration": m["duration"],
                            "link": f"https://www.youtube.com/watch?v={v}"}
    return [_meta[v] for v in vids if v in _meta]


def score(state: dict, skip: set[str], calls: int) -> int:
    """점수가 없는 영상에 점수를 매긴다(80편에 호출 한 번). 제목에 배터리·통상 낱말이 있는 것 → 최신 순."""
    import triage
    items = state["items"]
    wait = sorted((v for v, row in items.items() if row[1] < 0 and v not in skip and row[2] not in PAUSED), key=lambda v: items[v][0], reverse=True)
    wait.sort(key=lambda v: items[v][1])
    cands = describe(state, wait[:max(0, calls) * triage.CHUNK])
    if not cands:
        return 0
    keep = triage.LAST                  # 실행 끝 요약의 '선별' 줄은 새 영상 것이다
    got = triage.rank(cands)
    triage.LAST = keep
    for c in cands:
        if (s := got.get(c["video_id"])) is not None:
            items[c["video_id"]][1] = 1 if s == 2 and BRIEF.search(c["title"]) else s
    return len(got)


def pick(state: dict, skip: set[str], n: int, spread) -> list[dict]:
    """최신 날짜부터 n편(run_pipeline.turn 과 같은 순서). 같은 날이면 점수가 높은 것부터 채널을 번갈아(spread: run_pipeline._round_robin).

    날짜를 앞서는 기준은 없다 — 사용자: '최신 영상부터 분석하고 지난 영상은 사용량이 남으면'. 두 번 어겼다.
      2026-12-24 까지: 점수 → 채널 번갈아. 영상이 적은 채널이 7월까지 내려가는 동안 많은 채널의 지난주 영상이 기다렸다.
      2026-12-28 까지: 지난 시황은 맨 뒤. 7월 경제 영상이 8~12월 시황 189편보다 먼저 올라왔다.
    예외가 필요해 보이면 넣지 말고 사용자에게 먼저 묻는다(CLAUDE.md).
    """
    days: dict[tuple, list[dict]] = defaultdict(list)
    for v, (day, s, name) in state["items"].items():
        if s > 0 and v not in skip and name not in PAUSED:       # 꺼 둔 채널은 목록에만 남겨 둔다
            days[(day, s)].append({"video_id": v, "published": day, "channel": name})
    ids: list[str] = []
    for key in sorted(days, reverse=True):
        if len(ids) >= n:
            break
        ids += [r["video_id"] for r in spread(days[key], n - len(ids))]
    return describe(state, ids)


def fill(state: dict, since: str, known: set[str], skip: set[str], room: int, spread, most: int = 0,
         more: tuple[int, set[str], int] = (0, set(), 0)) -> list[dict]:
    """이번 실행에서 볼 지난 영상. room: 지난 영상에 쓸 수 있는 주력 모델 요청 수 · most: 많아야 몇 편까지 줄 세울지(예비 모델 몫까지, 비우면 room).

    more: 지난 영상용 모델이 더 볼 수 있는 편수 · 그 모델에게는 맡기지 않을 영상들 · 맡길 수 있는 길이(초). generate_report.past_share 가 정한다.
    주력 모델의 몫이 끝난 낮에도 이만큼은 이어서 채운다.
    known: 발행했거나 판정이 끝난 영상 · skip: 그 밖에 이번에 건너뛸 영상(재시도 대기 · 이미 후보인 것). 둘 다 0 이면 목록만 챙긴다.
    """
    import yt_meta
    if not yt_meta.available():
        return []
    if (added := refresh(state, since, known)):
        print(f"  [지난 영상] {since} 이후 올라온 영상 {added}편을 목록에 더했습니다 (유튜브 API {units}유닛)")
    skip = skip | known
    n = score(state, skip, min(SCORE_CALLS, max(room, more[0]) // 15))
    most = max(room, most)
    got = pick(state, skip, most, spread) if most > 0 else []
    if more[0] > 0:             # 너무 긴 영상을 걸러 낼 몫까지 넉넉히 고른다
        rest = pick(state, skip | more[1] | {c["video_id"] for c in got}, more[0] * 3 // 2, spread)
        got += [c for c in rest if 0 < (c.get("duration") or 0) <= more[2]][:more[0]]
    out = [c for c in got if skipped(c["title"], SKIP_WORDS)]
    for c in out:               # 관리자 페이지에서 적어 둔 '건너뛸 낱말' — 자리를 차지하지 않게 무관(0점)으로 적어 둔다
        state["items"][c["video_id"]][1] = 0
    if out:
        print(f"  [지난 영상] 건너뛸 낱말이 제목에 있는 {len(out)}편은 보지 않습니다")
        got = [c for c in got if not skipped(c["title"], SKIP_WORDS)]
    print(f"  [지난 영상] 점수 {n}편 새로 매김 · 이번 실행에서 최대 {len(got)}편까지 이어서 봅니다")
    return got


def misplaced(line: list[dict]) -> int:
    """줄 세운 지난 영상 가운데 바로 앞 영상보다 <더 최근>인 곳의 수. 0 이어야 최신 날짜부터다."""
    days = [(c.get("published") or "")[:10] for c in line]
    return sum(b > a for a, b in zip(days, days[1:]))


def watch(state: dict, line: list[dict], left: set[str], skip: set[str], why: str = "", now: str = "") -> str:
    """이번 실행이 지난 영상을 정말 최신 날짜부터 보았는지 스스로 점검한 한 줄. 관리자 페이지가 읽게 state["order"] 에도 적는다.

    line: 줄 세운 지난 영상 · left: 그중 손대지 못한 것 · skip: 다음 실행에서도 볼 수 없는 것 · why: 손대지 못한 까닭.
    왜 두는가 — 순서가 어긋나도 로그에는 '최신 날짜부터'라고만 찍혀, 사용자가 화면을 보고 알려 줄 때까지 몰랐다(2026-12-28).
    """
    day = lambda c: (c.get("published") or "")[:10]  # noqa: E731
    seen = [day(c) for c in line if c["video_id"] not in left]
    newer = sum(1 for c in line if c["video_id"] in left and day(c) > min(seen)) if seen else 0
    rows = sorted(((d, s, name) for v, (d, s, name) in state["items"].items() if s > 0 and v not in skip and name not in PAUSED), reverse=True)
    state["order"] = {"at": now or datetime.now(timezone(timedelta(hours=9))).isoformat(timespec="minutes")[:16], "n": len(seen),
                      "from": max(seen, default=""), "to": min(seen, default=""), "newer": newer, "why": why if newer else "",
                      "next": [f"{d}|{name}" for d, _, name in rows[:3]]}
    if not seen:
        return "이번 실행에서 본 지난 영상 없음"
    return (f"지난 영상 {len(seen)}편을 {max(seen)} → {min(seen)} 차례로 봄"
            + (f" · 그보다 최근인데 남은 {newer}편({why or '까닭 모름'})" if newer else " · 더 최근 것은 남김없이 봄"))


def note(state: dict, cands: list[dict], scores: dict[str, int]) -> None:
    """후보로 올라와 점수를 받은 영상을 적어 둔다 — 다음 실행이 같은 것을 다시 묻지 않고, 후보에서 밀려나도 잊지 않는다."""
    for c in cands:
        day, s = (c.get("published") or "")[:10], scores.get(c["video_id"])
        if day and s is not None:
            state["items"][c["video_id"]] = [day, s, c.get("channel", "")]


def settle(state: dict, done: set[str], store: dict[str, dict], today: str = "") -> None:
    """발행했거나 판정이 끝난 영상을 목록에서 뺀다. 여러 번 열어도 근거를 못 찾은 것도 그만 본다.

    뺀 것 가운데 지난 영상이 몇 편인지 날마다 적어 둔다 — 관리자 페이지가 '하루 몇 편씩, 언제 끝나나'를 여기서 읽는다.
    """
    import seen_store as ss
    today = today or datetime.now(timezone(timedelta(hours=9))).date().isoformat()
    past = (date.fromisoformat(today) - timedelta(days=PAST_AFTER)).isoformat()
    n = 0
    for vid in list(state["items"]):
        e = store.get(vid) or {}
        if e.get("reason") == ss.REASON_OFFTOPIC and state["items"][vid][1] < 0:
            state["items"][vid][1] = 0      # 제목만 보고 뺀 영상 — 점수가 없으면 '아직 안 본 영상'으로 세어 남은 편수가 부풀었다
        judged = e and e.get("reason") not in ss.RETRYABLE
        tired = e.get("v") == ss.JUDGE_VERSION and int(e.get("tries") or 1) >= GIVE_UP
        if vid in done or judged or tired:
            day, s, _ = state["items"].pop(vid)
            n += s != 0 and day < past
    if n:
        seen = state.setdefault("seen", {})
        seen[today] = seen.get(today, 0) + n


def summary(state: dict) -> str:
    rows = [row for row in state["items"].values() if row[2] not in PAUSED]
    n = Counter("wait" if row[1] < 0 else row[1] for row in rows)
    left = n[3] + n[2] + n[1] + n["wait"]
    days = [row[0] for row in rows if row[1]]
    return (f"남은 지난 영상 {left:,}편 (배터리·통상 {n[3]} · 경제 {n[2]} · 지난 시황 등 {n[1]} · 점수 전 {n['wait']})"
            + (f" · {min(days)} 부터" if days else " — 목록을 다 채웠습니다. 더 거슬러 가려면 관리자 페이지에서 날짜를 앞당기세요"))


def count(since: str) -> int:
    """채널·달마다 몇 편을 올렸고, 그중 몇 편이 아직 안 본 것인지 센다. 저장하지 않는다."""
    import seen_store
    import yt_meta
    from build_index import load_existing
    from fetch_rss import SPECIFIC_KEYWORDS, _hits_in, match_keywords
    from run_pipeline import _seen_video_ids

    if not yt_meta.available():
        print("YOUTUBE_API_KEY 가 없어 셀 수 없습니다.", file=sys.stderr)
        return 1
    seen, store = _seen_video_ids(load_existing()), seen_store.load()
    blocked = seen_store.blocked_ids(store)
    total: Counter = Counter()
    left: dict[str, Counter] = defaultdict(Counter)
    sample: dict[str, list] = defaultdict(list)
    for ch in CHANNELS:
        vids, ok = uploads(ch, since)
        rest = [v for v in vids if v[0] not in seen and v[0] not in blocked]
        direct = [v for v in rest if _hits_in(v[2], SPECIFIC_KEYWORDS)]
        econ = [v for v in rest if match_keywords(v[2])]
        total.update(all=len(vids), rest=len(rest), direct=len(direct), econ=len(econ),
                     old=sum(1 for v in rest if v[0] in store))
        for v in rest:
            left[v[1][:7]][ch["name"]] += 1
        sample[ch["name"]] = direct[:6] + rest[:4]
        days = sorted({v[1] for v in vids})
        print(f"COUNT|{ch['name']}|올림 {len(vids)}|안 봄 {len(rest)}|배터리·전력 낱말 {len(direct)}|키워드 {len(econ)}|"
              f"{days[0] if days else '-'}~{days[-1] if days else '-'}|{'끝까지' if ok else '중간까지'}")
    print(f"MEMBERS|회원 전용(열 수 없음) {len(members_only(since))}편")
    for month in sorted(left, reverse=True):
        print(f"MONTH|{month}|{sum(left[month].values())}|" + ", ".join(f"{k} {n}" for k, n in left[month].most_common()))
    for name, rows in sample.items():
        for vid, day, title in rows:
            print(f"SAMPLE|{name}|{day}|{vid}|{title[:80]}")
    print(f"TOTAL|{dict(total)}|유튜브 API {units}유닛")
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--count"]:
        raise SystemExit(count(sys.argv[2] if len(sys.argv) > 2 else "2026-07-01"))
    print(__doc__)
