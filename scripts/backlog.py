"""아직 보지 않은 지난 영상 목록 — 새 영상을 다 보고 남은 한도로 이어서 채운다.

왜 필요한가 (2026-12-23 사용자 요청: 새 채널을 늘리는 대신 지금 채널의 지난 영상으로 채운다)
  파이프라인이 보는 것은 채널마다 최신 120편, 그중 최근 30일이다. 그래서
    · 하루에 스무 편 넘게 올리는 채널은 120편이 일주일치도 안 돼, 그 뒤로 밀린 영상은 30일 안인데도 다시는 후보가 되지 않는다
    · 예전 규칙이 설명글만 보고 '무관'으로 버린 영상(되짚어 보니 57건 중 56건이 관련 영상)도 30일이 지나면 그대로 묻힌다
  여기서는 채널의 업로드 목록을 공식 API 로 끝까지 받아 두고, 아직 안 본 것만 남긴다.

남기는 것 (site/data/backlog.json)
  영상마다 [게시일, 채널, 점수] 셋뿐이다. 제목·설명은 볼 차례가 왔을 때 공식 API 로 다시 받는다(50편에 1유닛).
  점수는 triage 와 같다(3 배터리·전력·통상 직접 · 2 경제 일반 · 1 모름 · 0 무관). 한 번 매긴 점수는 다시 묻지 않는다.

비용
  목록 50편에 1유닛. 처음 한 번만 끝까지 받고, 그 뒤로는 하루 한 번 지난번에 받은 곳까지만 받는다.

실행
    python scripts/backlog.py --count [YYYY-MM-DD]    저장하지 않고 몇 편이 남았는지만 센다
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict

from config import CHANNELS

API_URL = "https://www.googleapis.com/youtube/v3/playlistItems"
PAGE = 50
MAX_PAGES = 200             # 채널 하나에 1만 편 — 멈추지 않는 목록을 막는 비상용
TIMEOUT_SEC = 30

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
    except Exception as exc:  # noqa: BLE001
        print(f"  [지난 영상] 목록 호출 실패 — {exc.__class__.__name__}", file=sys.stderr)
        return 0, {}
    return r.status_code, (r.json() if r.status_code == 200 else {})


def uploads(channel: dict[str, str], since: str, page=_page) -> tuple[list[tuple[str, str, str]], bool]:
    """since(날짜)까지 거슬러 올라간 본편 목록 [(id, 게시일, 제목)] 과, 끝까지 받았는가.

    UULF 로 시작하는 목록은 쇼츠와 라이브를 뺀 본편만 담는다. 없는 채널이면 전체 업로드(UU)로 받는다 — 쇼츠는 뒤에서 길이로 거른다.
    """
    tail = channel["channel_id"][2:]
    for prefix in ("UULF", "UU"):
        out: list[tuple[str, str, str]] = []
        token = ""
        for _ in range(MAX_PAGES):
            code, data = page(prefix + tail, token)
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
                return out, True
        if code == 404 and not out:
            continue                    # 이 채널에는 본편 목록이 없다 → 전체 업로드로
        print(f"  [지난 영상] {channel['name']}: 목록을 끝까지 받지 못했습니다(HTTP {code}) — {len(out)}편까지", file=sys.stderr)
        return out, False
    return [], False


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
