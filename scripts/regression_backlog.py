"""지난 영상 채우기 검사 — 남는 한도만 쓰고, 새 영상이 늘 먼저이고, 지난 영상은 그때의 이야기로 쓰는가.

2026-12-23 에 만들었다. 7월 이후 3,926편 중 2,697편이 한 번도 제대로 보이지 않은 채 남아 있었다.
"""
from __future__ import annotations


def _fresh_state() -> dict:
    return {"since": "", "checked": "", "through": {}, "seen": {}, "order": {}, "left": {}, "not_past": [], "alone": [], "no_text": {},
            "stuck": {}, "lost": {}, "closed": {}, "items": {}}


def check_backlog_listing() -> list[str]:
    """업로드 목록 — 기준일까지 끝까지 받고, 다음부터는 이어서만 받고, 받다 만 채널은 다시 받는다."""
    import contextlib
    import io
    import backlog as B
    import yt_meta
    out = []
    saved, can = B.CHANNELS, yt_meta.available
    B.CHANNELS = [{"name": "가", "channel_id": "UCaaa"}, {"name": "나", "channel_id": "UCbbb"}]
    asked: list = []
    broken: set = set()

    def rows(*days, tag="", title="잡담"):
        return [{"snippet": {"title": title}, "contentDetails": {"videoId": f"{tag}{d}", "videoPublishedAt": d + "T01:00:00Z"}} for d in days]
    books = {"UULFaaa": [rows("2026-12-23", "2026-12-20", tag="a"), rows("2026-06-30", "2026-07-02", tag="a"),
                         rows("2026-05-01", tag="a"), rows("2026-04-01", tag="a")],
             "UUbbb": [rows("2026-12-22", tag="b", title="전고체 배터리")],        # 나 채널에는 본편 목록(UULF)이 없다
             "UUMObbb": [rows("2026-12-21", tag="m"), rows("2026-07-02", "2026-06-01", tag="m")]}      # 가 채널에는 회원제가 없다

    def page(playlist, token=""):
        i = int(token or 0)
        asked.append((playlist, i))
        if playlist in broken and i:
            return 503, {}
        if playlist not in books:
            return 404, {}
        book = books[playlist]
        return 200, {"items": book[i], **({"nextPageToken": str(i + 1)} if i + 1 < len(book) else {})}
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            st = _fresh_state()
            n = B.refresh(st, "2026-07-01", {"a2026-12-20"}, page=page, today="2026-12-23")
            if set(st["items"]) != {"a2026-12-23", "a2026-07-02", "b2026-12-22"} or n != 3:
                out.append(f"  [첫 목록] 기준일까지, 이미 본 것은 빼고 받아야 합니다: {sorted(st['items'])}")
            if ("UULFaaa", 2) not in asked or ("UULFaaa", 3) in asked:
                out.append(f"  [멈추는 곳] 한 쪽이 통째로 기준일보다 오래되면 멈춰야 합니다: {asked}")
            if {row[1] for row in st["items"].values()} != {B.UNSCORED}:       # b2026-12-22 의 제목은 '전고체 배터리'
                out.append(f"  [먼저 매길 영상] 제목에 배터리 낱말이 있다고 먼저 매기지 않습니다 — 순서는 날짜뿐입니다: {st['items']}")
            asked.clear()
            if B.refresh(st, "2026-07-01", set(), page=page, today="2026-12-23") or asked:
                out.append(f"  [하루 한 번] 같은 날에는 다시 받지 않아야 합니다: {asked}")
            B.refresh(st, "2026-07-01", set(), page=page, today="2026-12-24")
            if ("UULFaaa", 2) in asked:
                out.append(f"  [이어 받기] 지난번에 받은 곳까지만 받아야 합니다: {asked}")
            broken.add("UULFaaa")
            st = _fresh_state()
            B.refresh(st, "2026-07-01", set(), page=page, today="2026-12-23")
            broken.clear()
            B.refresh(st, "2026-07-01", set(), page=page, today="2026-12-24")
            if "a2026-07-02" not in st["items"]:
                out.append("  [받다 만 채널] 다음 날 끝까지 다시 받아야 합니다")
            asked.clear()
            B.refresh(st, "2026-04-15", set(), page=page, today="2026-12-24")
            if "a2026-05-01" not in st["items"]:
                out.append("  [더 거슬러 가기] 시작일을 앞당기면 같은 날이라도 그만큼 더 받아야 합니다")
            # 2026-12-28 '1~6월은 분석 안 해도 될 것 같아' — 그날 목록을 이미 받았으면 다음 날까지 6월 영상이 남아, 그 사이 실행이 그것을 볼 뻔했다
            asked.clear()
            B.refresh(st, "2026-07-01", set(), page=page, today="2026-12-24")
            if any(row[0] < "2026-07-01" for row in st["items"].values()) or "a2026-07-02" not in st["items"] or asked:
                out.append(f"  [그만 거슬러 가기] 시작일을 늦추면 그보다 앞선 영상은 바로 빠져야 합니다: {sorted(st['items'])}")
            B.refresh(st, "2026-04-15", set(), page=page, today="2026-12-24")
            if "a2026-05-01" not in st["items"]:
                out.append("  [다시 거슬러 가기] 늦췄다가 앞당기면 뺐던 영상을 다시 받아야 합니다")
            yt_meta.available = lambda: True
            if (got := B.members_only("2026-07-01", page=page)) != {f"m{d}": [d, "나", "잡담"] for d in ("2026-12-21", "2026-07-02")}:
                out.append(f"  [회원 전용 목록] 회원제가 있는 채널에서 기준일까지, 제목과 함께 받아야 합니다: {got}")
            if B.members_only("2026-07-01", page=lambda p, t="": (500, {})):
                out.append("  [회원 전용 목록] 받지 못하면 비워 두어야 합니다")
            yt_meta.available = lambda: False
            if B.members_only("2026-07-01", page=page):
                out.append("  [회원 전용 목록] 키가 없으면 부르지 않아야 합니다")
    finally:
        B.CHANNELS, yt_meta.available = saved, can
    return out


def check_newest_first() -> list[str]:
    """[약속] 최신 영상부터. 지난 영상끼리는 날짜보다 앞서는 기준이 하나도 없다 — 무엇을 넣어도 날짜가 거꾸로 가지 않아야 한다.

    예외를 하나씩 적어 시험하면 새로 생긴 예외를 못 잡는다(2026-12-28: 검사가 '지난 시황은 맨 뒤'라는 예외까지 정답으로 지키고 있었다).
    그래서 점수·채널·날짜를 마구 섞은 목록 300벌로 <규칙 자체>를 시험한다.
    """
    import random
    import backlog as B
    import run_pipeline as R
    import seen_store as ss
    from datetime import date, timedelta
    out: list[str] = []
    saved = B.describe
    B.describe = lambda state, vids: [{"video_id": v, "published": state["items"][v][0], "channel": state["items"][v][2]} for v in vids]
    rnd = random.Random(1228)
    try:
        for turn in range(300):
            items = {f"v{i}": [(date(2026, 7, 1) + timedelta(days=rnd.randrange(170))).isoformat(), rnd.choice((0, 1, 1, 2, 3)), rnd.choice("가나다라")]
                     for i in range(rnd.randrange(2, 60))}
            state, n = _fresh_state() | {"items": items}, rnd.randrange(1, 70)
            got = B.pick(state, set(), n, R._round_robin)
            want = sorted((r[0] for r in items.values() if r[1]), reverse=True)[:n]
            if [c["published"] for c in got] != want:
                out.append(f"  [고르기] 최신 날짜부터 {n}편이어야 합니다: {[c['published'] for c in got][:6]} (기대 {want[:6]})")
                break
            cand = [{"video_id": v, "published": r[0], "channel": r[2], "description": "글" * rnd.choice((0, 300)), "duration": rnd.choice((300, 4000))} for v, r in items.items() if r[1]]
            line = R.order_candidates(cand, float("inf"), lambda v: v.endswith("3"), scores={v: r[1] for v, r in items.items()}, since="2026-12-26")
            if B.misplaced(line) or len(line) != len(cand):
                out.append(f"  [줄 세우기] 날짜가 거꾸로 간 곳이 {B.misplaced(line)}곳 있습니다: {[c['published'] for c in line][:8]}")
                break
        # 실제로 어긋났던 날의 모양 — 7월 배터리·경제 영상이 있어도 12월 시황이 먼저다
        real = {"7월배터리": ["2026-07-30", 3, "가"], "7월경제": ["2026-07-31", 2, "가"], "12월시황": ["2026-12-18", 1, "가"], "8월시황": ["2026-08-03", 1, "나"]}
        got = [c["video_id"] for c in B.pick(_fresh_state() | {"items": real}, set(), 9, R._round_robin)]
        if got != ["12월시황", "8월시황", "7월경제", "7월배터리"]:
            out.append(f"  [2026-12-28 의 실수] 12월 → 8월 → 7월이어야 합니다: {got}")
        # 실행이 끝날 때 스스로 점검해 적는다 — 더 최근인데 남긴 것이 있으면 숨기지 않는다. 줄에 세우지도 않은 것(e2)까지 센다
        line = [{"video_id": v, "published": d} for v, d in (("a", "2026-12-20"), ("b", "2026-12-18"), ("c", "2026-11-02"), ("d", "2026-08-13"))]
        left = {"b": ["2026-12-18", 1, "가"], "막힘": ["2026-12-25", 2, "가"], "무관": ["2026-12-26", 0, "가"], "e": ["2026-07-02", 2, "나"]}
        order = {"at": "2026-12-28T18:29", "n": 3, "from": "2026-12-20", "to": "2026-08-13", "again": 0, "passed": 1, "why": "구글이 붐벼 미룸", "next": ["2026-12-18|가", "2026-07-02|나"]}
        for what, more, tried, want, words in (
                ("앞지름", {}, set(), {}, ("여기서 멈춘 까닭: 구글이 붐벼 미룸", "‼ 더 최근인 1편")),
                # 열어 봤지만 못 본 것은 '미룬 것'이 아니다 — 까닭을 섞어 적지 않고, 다음 차례는 아직 안 연 것이다
                ("열어는 봄", {}, {"b"}, {"again": 1, "passed": 0, "why": "", "next": ["2026-07-02|나"]}, ("최근인 1편은 열어 봤지만 끝까지 보지 못해",)),
                ("다시 볼 날을 기다림", {"막힘2": ["2026-12-19", 2, "가"]}, {"b", "막힘2"}, {"again": 2, "passed": 0, "why": "", "next": ["2026-07-02|나"]}, ("최근인 2편은 열어 봤지만",)),
                ("줄에 없던 것", {"e2": ["2026-10-01", -1, "나"]}, {"b"}, {"again": 1, "why": "", "next": ["2026-10-01|나", "2026-07-02|나"]}, ("최근인 1편은 열어 봤지만", "‼ 더 최근인 1편"))):
            state = _fresh_state() | {"items": left | more}
            said = B.watch(state, line, {"b"}, {"막힘"}, "구글이 붐벼 미룸", "2026-12-28T18:29", tried)
            if state["order"] != order | want or any(w not in said for w in words) or ("‼" in said) != bool(state["order"]["passed"]) or "남김없이" in said:
                out.append(f"  [순서 점검 · {what}] 본 날짜·남긴 것·다음 차례를 사실대로 적어야 합니다: {state['order']} / {said}")
        state = _fresh_state() | {"items": {"d": ["2026-08-13", 2, "가"]}}
        for what, args, words in (("멈춤", (line, {"d"}, set(), "구글이 붐벼 미룸"), "남김없이 봄 · 여기서 멈춘 까닭: 구글이 붐벼 미룸"), ("다 봄", (line[:3], set(), {"d"}), "더 최근 것은 남김없이 봄"),
                                  ("하나도 못 봄", ([], set(), set()), "본 지난 영상 없음"), ("막혀서 못 봄", (line, {"a", "b", "c", "d"}, set(), "한도 소진"), "없음(한도 소진)")):
            if not (said := B.watch(state, *args)).endswith(words) or state["order"]["again"] or state["order"]["passed"]:
                out.append(f"  [순서 점검 · {what}] 로그 한 줄에 사실대로 적어야 합니다: {said}")
        if B.misplaced(line) != 0 or B.misplaced(line[::-1]) != 3:
            out.append("  [어긋난 곳 세기] 날짜가 거꾸로 간 곳을 세지 못합니다")
        # 제목만 보고 뺀 영상은 '아직 안 본 영상'이 아니다
        state = _fresh_state() | {"items": {"노래": ["2026-12-22", B.UNSCORED, "가"], "새것": ["2026-12-22", B.UNSCORED, "가"]}}
        B.settle(state, set(), {"노래": {"reason": ss.REASON_OFFTOPIC, "v": 2}}, "2026-12-28")
        if [r[1] for r in state["items"].values()] != [0, B.UNSCORED] or "남은 지난 영상 1편" not in B.summary(state):
            out.append(f"  [남은 편수] 제목만 보고 뺀 영상을 남은 것으로 셌습니다: {B.summary(state)}")
        # 자막이 아직 없어 못 본 최근 영상은 이틀 뒤에 다시 — 이레를 묶어 두면 더 오래된 영상보다 늦게 올라온다
        ago = lambda n: (date.today() - timedelta(days=n)).isoformat()  # noqa: E731
        store = {"이틀": {"reason": ss.REASON_NO_CONTEXT, "v": 2, "tries": 1, "date": ago(2)}, "하루": {"reason": ss.REASON_NO_CONTEXT, "v": 2, "tries": 1, "date": ago(1)},
                 "두번째": {"reason": ss.REASON_NO_CONTEXT, "v": 2, "tries": 2, "date": ago(6)}, "제목": {"reason": ss.REASON_OFFTOPIC, "v": 2, "tries": 1, "date": ago(6)}}
        if ss.blocked_ids(store) != {"하루", "두번째", "제목"}:
            out.append(f"  [다시 보기] 처음 못 본 것만 이틀 뒤에 풀어야 합니다: {ss.blocked_ids(store)}")
    finally:
        B.describe = saved
    src = (B.DATA_DIR.parent.parent / "scripts/run_pipeline.py").read_text(encoding="utf-8")
    if "backlog.misplaced(line)" not in src or "backlog.watch(past, line" not in src or "순서 점검:" not in src:
        out.append("  [파이프라인] 시작할 때 줄을 확인하고, 끝날 때 순서 점검을 적어야 합니다")
    return out


def check_backlog_choice() -> list[str]:
    """점수는 한 번만 매기고, 최신 날짜부터 고르고, 끝난 영상은 목록에서 뺀다."""
    import contextlib
    import io
    import json
    import tempfile
    from pathlib import Path
    import backlog as B
    import run_pipeline as R
    import seen_store as ss
    import triage
    import yt_meta
    out = []
    saved = (yt_meta.fetch, yt_meta.available, triage.rank, triage.LAST, B.refresh, B.BACKLOG_JSON, dict(B._meta))
    asked: list = []
    title = {"bat": "전고체 배터리", "eco": "금리 이야기", "eco2": "환율 이야기", "close": "[10월 6일 마감시황] 코스피", "cook": "요리", "short": "짧은 것"}

    def rank(cands):
        asked.append([c["video_id"] for c in cands])
        return {c["video_id"]: {"bat": 3, "cook": 0}.get(c["video_id"], 2) for c in cands}
    try:
        B._meta.clear()
        yt_meta.available = lambda: True
        yt_meta.fetch = lambda ids: {v: {"title": title[v], "description": "설명", "published": {"bat": "2026-08-02"}.get(v, ""), "live": "none",
                                         "duration": 50 if v == "short" else 900} for v in ids if v in title}
        triage.rank, triage.LAST = rank, "새 영상 줄"
        B.refresh = lambda *a, **k: 0
        st = _fresh_state()
        st["items"] = {"eco": ["2026-11-01", -1, "가"], "eco2": ["2026-10-30", -1, "가"], "close": ["2026-11-20", -1, "가"],
                       "bat": ["2026-08-01", -1, "나"], "cook": ["2026-11-21", -1, "가"], "short": ["2026-11-22", -1, "가"],
                       "gone": ["2026-11-23", -1, "가"], "wait": ["2026-11-24", 2, "가"]}
        with contextlib.redirect_stdout(io.StringIO()):
            got = [c["video_id"] for c in B.fill(st, "2026-07-01", set(), {"wait"}, 100, R._round_robin)]
            again = [c["video_id"] for c in B.fill(st, "2026-07-01", set(), {"wait"}, 100, R._round_robin)]
            none = B.fill(st, "2026-07-01", set(), {"wait"}, 0, R._round_robin)
            some = [[c["video_id"] for c in B.fill(st, "2026-07-01", set(), {"wait"}, n, R._round_robin)] for n in (1, 3)]
            # 선별이 실패한 날 — 점수가 없다고 빼면 더 오래된 영상이 먼저 간다
            triage.rank = lambda cands: {}
            blank = _fresh_state() | {"items": {"eco": ["2026-11-01", -1, "가"], "eco2": ["2026-10-30", 2, "가"]}}
            unknown = [c["video_id"] for c in B.fill(blank, "2026-07-01", set(), set(), 9, R._round_robin)]
        if got != ["close", "eco", "eco2", "bat"] or again != got:
            out.append(f"  [고르는 순서] 점수·시황과 상관없이 최신 날짜부터여야 합니다: {got} {again}")
        days = {"a3": ["2026-11-02", 3, "가"], "a2": ["2026-11-02", 2, "가"], "b2": ["2026-11-02", 2, "나"], "a2b": ["2026-11-02", 2, "가"],
                "old3": ["2026-07-05", 3, "다"], "mid": ["2026-10-01", 2, "가"], "brief": ["2026-11-03", 1, "가"]}
        with contextlib.redirect_stdout(io.StringIO()):
            title.update(dict.fromkeys(days, "금리 이야기"))
            line = [c["video_id"] for c in B.pick(_fresh_state() | {"items": days}, set(), 9, R._round_robin)]
            two = [c["video_id"] for c in B.pick(_fresh_state() | {"items": days}, {"a3"}, 2, R._round_robin)]
        if line[:2] != ["brief", "a3"] or set(line[2:4]) != {"a2", "b2"} or line[4:] != ["a2b", "mid", "old3"] or len(two) != 2 or "mid" in two:
            out.append(f"  [같은 날] 같은 날이면 점수가 높은 것부터 채널을 번갈아, 다음은 그 전날이어야 합니다: {line} {two}")
        # 파이프라인이 다시 세우는 순서도 같아야 한다
        queue = [c["video_id"] for c in R.order_candidates([{"video_id": v, "published": d, "channel": ch, "description": ""} for v, (d, _, ch) in days.items()],
                                                           float("inf"), lambda v: False, scores={v: r[1] for v, r in days.items()}, since="2026-12-01")]
        if queue[:2] != line[:2] or set(queue[2:4]) != {"a2", "b2"} or queue[4:] != line[4:]:
            out.append(f"  [같은 순서] 고른 순서와 줄 세운 순서가 다릅니다: {line} {queue}")
        if len(asked) != 1 or asked[0] != ["cook", "close", "eco", "eco2", "bat"]:
            out.append(f"  [점수] 배터리 낱말과 상관없이 최신 날짜부터, 한 번만 물어야 합니다: {asked}")
        if none:
            out.append(f"  [한도] 쓸 요청이 없으면 아무것도 고르지 않아야 합니다: {none}")
        if some != [["close"], ["close", "eco", "eco2"]] or unknown != ["eco", "eco2"]:
            out.append(f"  [줄 세울 편수] 최신 날짜부터 빈틈없이 그만큼만 담아야 합니다: {some} {unknown}")
        # 다 담지 못했으면 어디서 끊겼는지 안다 — 못 담은 것 가운데 가장 최근 날짜(예약 영상·이미 본 것·무관은 빼고)
        if [B.edge(st, have, {"wait"}) for have in (set(), {"close"}, {"close", "eco", "eco2", "bat"})] != ["2026-11-20", "2026-11-01", ""] or st["items"]["bat"][0] != "2026-08-02":
            out.append(f"  [끊긴 곳] 줄에 못 담은 영상의 날짜를 알아야 앞지르지 않습니다: {st['items']}")
        if {"short", "gone"} & set(st["items"]) or st["items"]["cook"][1] != 0:
            out.append(f"  [빼기] 쇼츠·지워진 영상은 빼고 무관한 것은 0점으로 남겨야 합니다: {st['items']}")
        if triage.LAST != "새 영상 줄":
            out.append("  [결산] 새 영상의 선별 결과를 덮어썼습니다")
        B.note(st, [{"video_id": "new", "published": "2026-12-22T09:00:00Z", "channel": "다"}, {"video_id": "nodate"}], {"new": 2, "nodate": 2})
        if st["items"].get("new") != ["2026-12-22", 2, "다"] or "nodate" in st["items"]:
            out.append(f"  [적어 두기] 후보로 온 영상의 점수를 남겨야 합니다: {st['items'].get('new')}")
        store = {"eco": {"reason": ss.REASON_IRRELEVANT, "v": 2}, "eco2": {"reason": ss.REASON_NO_CONTEXT, "v": 2, "tries": B.GIVE_UP},
                 "close": {"reason": ss.REASON_NO_CONTEXT, "v": 1, "tries": 9}, "new": {"reason": ss.REASON_NO_CONTEXT, "v": 2, "tries": 1}}
        B.settle(st, {"bat"}, store)
        if {"bat", "eco", "eco2"} & set(st["items"]) or not {"close", "new", "cook"} <= set(st["items"]):
            out.append(f"  [끝난 영상] 발행·무관·세 번 실패만 빼야 합니다: {sorted(st['items'])}")
        with tempfile.TemporaryDirectory() as tmp:
            B.BACKLOG_JSON = Path(tmp) / "b.json"
            st["not_past"] = ["new", "이미 올린 영상"]       # 지난 영상용 모델이 못 보는 영상 — 목록에 남은 것만 적어 둔다
            st["alone"] = ["이미 올린 영상", "close"]        # 묶어 보다 어긋난 영상도 같다
            st["no_text"] = {"이미 올린 영상": 1, "new": 2}
            B.save(st)
            st["not_past"], st["alone"], st["no_text"] = ["new"], ["close"], {"new": 2}
            if B.load() != st or json.loads(B.BACKLOG_JSON.read_text(encoding="utf-8"))["items"]["new"] != "2026-12-22|2|다":
                out.append(f"  [저장] 그대로 다시 읽혀야 합니다: {B.load()}")
            B.BACKLOG_JSON.write_text("{깨짐", encoding="utf-8")
            if B.load() != _fresh_state():
                out.append("  [깨진 파일] 빈 목록으로 시작해야 합니다")
    finally:
        (yt_meta.fetch, yt_meta.available, triage.rank, triage.LAST, B.refresh, B.BACKLOG_JSON) = saved[:6]
        B._meta.clear()
        B._meta.update(saved[6])
    return out


def check_unfinished_say_why() -> list[str]:
    """열어 봤지만 끝내지 못한 영상 — 제목과 까닭이 남고, 끝나면 지워지고, 그만 볼 때도 말없이 사라지지 않는다(2026-12-29 사용자: '분석이 안되는 영상 제목과 이유도 알려줘')."""
    import ast
    import inspect
    import json
    import re
    import tempfile
    from datetime import date, timedelta
    from pathlib import Path
    import backlog as B
    import generate_report as g
    import run_pipeline as R
    import seen_store as ss
    import video_budget as vb
    out: list[str] = []
    # 코드가 붙이는 까닭마다 사람이 읽을 말이 있어야 한다
    used = {c.kind for c in (g.InsufficientContext, g.NotAttempted, g.TryAgain, g.NoTranscript)}
    for mod in (g, R):
        for node in ast.walk(ast.parse(inspect.getsource(mod))):
            name = getattr(getattr(node, "func", None), "attr", "") or getattr(getattr(node, "func", None), "id", "")
            if isinstance(node, ast.Call) and name in ("InsufficientContext", "NotAttempted", "TryAgain", "NoTranscript", "stick"):
                rest = [*node.args[2 if name == "stick" else 1:], *(k.value for k in node.keywords)]
                used |= {x.value for a in rest for x in ast.walk(a) if isinstance(x, ast.Constant) and isinstance(x.value, str)}
    if (odd := used - set(B.WHY) - {""}) or not {"long", "shut", "av", "unsure", "doubt", "broken", "busy", "error", "main"} <= used:
        out.append(f"  [까닭의 이름] 코드가 쓰는 이름마다 backlog.WHY 에 말이 있어야 합니다: 없는 것 {sorted(odd)} · 쓰는 것 {sorted(used)}")
    for k, (head, text) in B.WHY.items():
        said = f"{head}. {text}"
        if not text.endswith("다.") or re.search(r"[A-Za-z_]{3,}", said):
            out.append(f"  [까닭의 말 · {k}] 코드 낱말 없이 쉬운 문장이어야 합니다: {said}")
    if f"{vb.AV_MAX_MINUTES}분" not in B.WHY["long"][1] or f"{B.GIVE_UP}번" not in B.WHY["long"][1] or f"하루 {vb.DAILY_MINUTES}분" not in B.WHY["av"][1]:
        out.append(f"  [까닭의 말] 화면에 적는 숫자는 실제로 쓰는 값이어야 합니다: {B.WHY['long']} {B.WHY['av']}")
    # 한 영상의 한살이
    ago = lambda n: (date.today() - timedelta(days=n)).isoformat()  # noqa: E731
    film = lambda v, mins=72, title="[마감 | 시황]  코스피\n반등": {"video_id": v, "title": title, "duration": mins * 60}  # noqa: E731
    st = _fresh_state() | {"items": {v: [ago(40), 2, "가"] for v in ("a", "b", "c", "d", "weak")} | {"zero": [ago(40), 0, "가"]}}
    for v in ("a", "b", "c", "d", "zero"):
        B.stick(st, film(v), "av")
    B.stick(st, film("a"), "")                  # 이번 실행의 몫이 끝난 것 — 앞서 적은 까닭을 지우지 않는다
    B.stick(st, film("b"), "broken")
    B.label(st, [film("a", 73, "새로 받은 제목"), film("weak", 30, "보조 모델이 어긋난 영상"), film("처음", 5)], {"weak": 1})
    if st["stuck"]["a"] != ["av", 73, "", "새로 받은 제목"] or st["stuck"]["b"] != ["broken", 72, "", "[마감 | 시황] 코스피 반등"] or st["stuck"].get("weak", [""])[0] != "main" or "처음" in st["stuck"]:
        out.append(f"  [까닭 적기] 마지막 까닭과 제목·길이가 남아야 합니다: {st['stuck']}")
    store = {"b": {"reason": ss.REASON_NO_CONTEXT, "v": ss.JUDGE_VERSION, "tries": 1, "date": ago(0)}, "d": {"reason": ss.REASON_NO_CONTEXT, "v": ss.JUDGE_VERSION, "tries": 2, "date": ago(1)},
             "a": {"reason": ss.REASON_IRRELEVANT_WEAK, "v": 1, "date": ago(0)}}
    B.settle(st, {"c"}, store)
    if [st["stuck"][v][2] for v in "abd"] != ["", ago(-ss.RETRY_SOON_DAYS), ago(1 - ss.RETRY_AFTER_DAYS)]:
        out.append(f"  [다시 볼 날] 며칠 뒤에 다시 볼 영상이면 그날을 적어야 합니다: {st['stuck']}")
    if any(bool(ss.retry_on(e)) != (v in ss.blocked_ids(store)) for v, e in store.items()):
        out.append("  [다시 볼 날] 적어 둔 날과 실제로 다시 여는 날이 다릅니다")
    for tries, wait in ((1, ss.RETRY_SOON_DAYS), (2, ss.RETRY_AFTER_DAYS)):         # 약속한 날이 되면 그날 바로 연다
        rows = {n: {"reason": ss.REASON_NO_CONTEXT, "v": ss.JUDGE_VERSION, "tries": tries, "date": ago(n)} for n in (wait - 1, wait)}
        if [ss.retry_on(rows[n]) for n in rows] != [ago(-1), ""] or ss.blocked_ids(rows) != {wait - 1}:
            out.append(f"  [다시 볼 날 · {tries}번째] {wait}일째 되는 날 열어야 합니다: {[ss.retry_on(e) for e in rows.values()]}")
    store["d"].update(tries=B.GIVE_UP)
    B.settle(st, set(), store)
    saved = B.BACKLOG_JSON, B.DATA_DIR
    try:
        with tempfile.TemporaryDirectory() as tmp:
            B.BACKLOG_JSON, B.DATA_DIR = Path(tmp) / "b.json", Path(tmp)
            st["closed"] = {f"m{i}": [ago(i), "나", "회원 | 전용"] for i in range(B.CLOSED_KEEP + 5)}
            B.save(st)
            raw, again = json.loads(B.BACKLOG_JSON.read_text(encoding="utf-8")), B.load()
            if set(raw["stuck"]) != {"a", "b", "weak"} or again["stuck"] != {v: st["stuck"][v] for v in ("a", "b", "weak")}:
                out.append(f"  [끝난 영상] 발행했거나 그만 보거나 상관없는 영상의 까닭은 지워야 합니다: {raw['stuck']}")
            if again["lost"] != {"d": [ago(40), "가", "av", 72, "[마감 | 시황] 코스피 반등"]}:
                out.append(f"  [그만 본 영상] 제목과 까닭을 남겨야 합니다 — 말없이 사라지면 안 됩니다: {again['lost']}")
            if raw["why"] != {k: list(v) for k, v in B.WHY.items()} or "why" in again:
                out.append("  [까닭의 말] 화면이 읽을 말을 함께 저장해야 합니다")
            if len(again["closed"]) != B.CLOSED_KEEP or again["closed"].get("m0") != [ago(0), "나", "회원 | 전용"] or f"m{B.CLOSED_KEEP + 1}" in again["closed"]:
                out.append(f"  [회원 전용 목록] 최신 것부터 {B.CLOSED_KEEP}편을 남겨야 합니다: {len(again['closed'])}")
            old = {k: v for k, v in raw.items() if k not in ("why", "stuck", "lost", "closed", "left")}       # 이 칸들이 생기기 전의 파일
            B.BACKLOG_JSON.write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
            if (got := B.load())["stuck"] or set(got["items"]) != set(st["items"]):
                out.append("  [예전 파일] 새 칸이 없어도 목록을 읽어야 합니다")
    finally:
        B.BACKLOG_JSON, B.DATA_DIR = saved
    return out


def check_why_left() -> list[str]:
    """무료 한도를 왜 남겼는지 적는 말 — 숫자는 실제로 나눠 둔 몫과 같아야 하고, 까닭은 그때의 상황과 맞아야 한다."""
    import re
    from datetime import datetime, timedelta, timezone
    import generate_report as g
    import video_budget as vb
    from regression_yield import _keep_limits, _limits
    out: list[str] = []
    back, clock = _keep_limits(g), (vb.new_room, vb.hours_to_reset)
    main, past, spare = g.TRANSCRIPT_MODELS[0], g.PAST_MODEL, g.SPARE_MODELS[0]
    film = lambda v, day, mins=40: {"video_id": v, "published": day, "duration": mins * 60, "late": True}  # noqa: E731
    try:
        vb.hours_to_reset = lambda now=None: 8.0 if now is None or now < datetime.now(timezone.utc) + timedelta(minutes=1) else 1.0
        vb.new_room = lambda now=None: 50 if vb.hours_to_reset(now) > 5 else 8

        def say(used: dict, late: list, weak=()) -> dict:
            _limits(g, used)
            g._day_budget["not_past"] = dict.fromkeys(weak, 1)
            got = g.why_left(late)
            if got["day"] != vb._today() or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d", got["at"]):
                out.append(f"  [언제 적은 것] 날짜와 때를 함께 적어야 화면이 지난 이야기를 하지 않습니다: {got}")
            for m, text in got["why"].items():          # 적어 둔 몫을 다 더하면 남은 수여야 한다
                left = vb.DAILY_REQUESTS.get(m, vb.OTHER_DAILY) - used.get(m, 0)
                parts = [int(n) for n in re.findall(r"(?:몫으로|나머지) (\d+)번", text)]
                if sum(parts) != left:
                    out.append(f"  [남은 수 · {m}] 나눈 몫의 합 {sum(parts)} ≠ 남은 {left}: {text}")
                if re.search(r"[A-Za-z_]{3,}", text) or not text.endswith("다."):
                    out.append(f"  [쉬운 말 · {m}] {text}")
            return got["why"]
        late = [film("a", "2026-08-10"), film("b", "2026-08-01"), film("c", "2026-07-20")]
        got = say({main: 400, past: 200, spare: 3}, late)
        if "새 영상 몫으로 50번" not in got[main] or f"글 몫으로 {vb.RESERVED[main]}번" not in got[main] or "한 시간 전에는 8번만" not in got[main] or "나머지 15번은 다음 실행이 지난 영상에" not in got[main]:
            out.append(f"  [주력 모델] 실제로 떼어 둔 몫을 적어야 합니다: {got[main]}")
        if "다음 실행이 지난 영상에 씁니다" not in got[past] or "다음 실행이 지난 영상에 씁니다" not in got[spare]:
            out.append(f"  [막히지 않음] 다음 실행이 쓴다고 적어야 합니다: {got}")
        if "한 시간 전" in say({main: 470, past: 500}, late)[main] or past in say({main: 470, past: 500}, late):
            out.append("  [거의 다 씀] 이미 그만큼 남지 않았으면 줄인다고 적지 말고, 다 쓴 모델은 빼야 합니다")
        got = say({past: 200}, late, weak=("a", "b", "c"))[past]
        if "쓸 데가 없습니다" not in got or "앞지르지" in got:
            out.append(f"  [보조 모델이 읽을 것이 없음] {got}")
        got = say({past: 200}, late, weak=("a",))[past]
        if "2편 있지만" not in got or "앞지르지 않고 기다립니다" not in got:
            out.append(f"  [순서 때문에 멈춤] 볼 수 있는 편수와 순서를 지키느라 멈춘 것을 적어야 합니다: {got}")
        if "앞지르지" in say({past: 200}, late, weak=("b",))[past]:       # 가장 최근 영상은 이 모델이 볼 수 있다 — 순서 탓이 아니다
            out.append("  [순서 탓이 아님] 맨 앞 영상을 볼 수 있으면 순서 때문이라고 적으면 안 됩니다")
        if any("볼 지난 영상이 없어" not in t for m, t in say({main: 400, past: 200, spare: 3}, []).items()):
            out.append("  [다 봄] 볼 지난 영상이 없다고 적어야 합니다")
        _limits(g, {})
        g._MODEL_SPENT.add(main)
        if main in g.why_left(late)["why"]:
            out.append("  [구글이 한도 끝이라고 함] 남았다고 적으면 안 됩니다")
    finally:
        vb.new_room, vb.hours_to_reset = clock
        back()
    return out


def check_new_videos_keep_room() -> list[str]:
    """지난 영상은 앞으로 올라올 새 영상의 몫을 남긴다 — 하루 종일 지난 영상으로 꽉 차도, 새 영상이 몰리는 낮에 한도가 남아 있다."""
    from datetime import datetime, timedelta, timezone
    import video_budget as vb
    out = []
    model = "gemini-3.5-flash-lite"
    most = vb.DAILY_REQUESTS[model] - vb.RESERVED[model]
    kst = timezone(timedelta(hours=9))
    start = datetime(2026, 12, 23, 17, 50, tzinfo=kst)                  # 초기화 50분 뒤 첫 실행
    st: dict = {"requests": {}}
    came = 0.0                      # 그때까지 올라온 새 영상의 몫
    for h in (0, 3.8, 6, 8.5, 11.5, 14, 16, 18.8, 20.5, 22.3):          # 12월 23~24일에 실제로 돈 시각 + 새로 건 낮 두 번
        now = start + timedelta(hours=h)
        fresh = round((1 - vb.still_to_come(now) - came) * 70)          # 새 영상과 선별이 실제로 쓰는 만큼(하루 일흔 번)
        came = 1 - vb.still_to_come(now)
        most = vb.DAILY_REQUESTS[model] - vb.reserved(model, now)
        left = most - st["requests"].get(model, 0)
        if left < fresh + vb.SLACK * min(1, vb.hours_to_reset(now) / 4) - 2:
            out.append(f"  [새 영상 몫] {now:%H:%M} 에 새 영상이 {fresh}회 필요한데 {left}회뿐입니다")
        st["requests"][model] = st["requests"].get(model, 0) + fresh
        st["requests"][model] += min(max(0, vb.share(st, model, now)), vb.past_room(st, model, now))
        if most - st["requests"][model] < vb.new_room(now) - 1 and vb.past_room(st, model, now) > 0:
            out.append(f"  [새 영상 몫] {now:%H:%M} 에 지난 영상이 새 영상 몫({vb.new_room(now)}회)까지 썼습니다")
    if not most - 25 <= st["requests"][model] <= most:
        out.append(f"  [알뜰하게] 하루가 끝날 때는 거의 다 써야 합니다: {st['requests'][model]}/{most}")
    # 새 영상의 절반은 아침 9시 반에서 오후 5시 사이에 올라온다 — 남은 시간에 견줘 고르게 떼어 두면 이때 모자란다(2026-12-24)
    # used: 그 시각부터 초기화까지 새 영상이 실제로 쓴 요청 — 2026-12-22~28 엿새 가운데 가장 많은 날. 그 1.5배는 남기고, 두 배 넘게 묶어 두지는 않는다
    #   (12-29 까지는 아침 7시에 96번을 남겨, 한도가 남았는데도 지난 영상이 낮까지 멈춰 있었다)
    noon = datetime(2026, 12, 24, 11, 26, tzinfo=kst)
    for h, used in ((23, 40), (25, 38), (28, 36), (31, 34), (33, 24), (35, 19)):
        now = datetime(2026, 12, 28, tzinfo=kst) + timedelta(hours=h)
        if not used * 1.5 <= vb.new_room(now) <= max(used * 2, 60):
            out.append(f"  [새 영상 몫] {now:%H}시부터 가장 바쁜 날도 {used}번을 썼는데 {vb.new_room(now)}번을 남깁니다")
    if vb.new_room(start) < vb.NEW_PER_DAY or vb.new_room(noon + timedelta(hours=5.4)) > 8:
        out.append(f"  [시간대] 초기화 직후에는 하루치를 남기고 초기화 직전에는 풀어야 합니다: {[vb.new_room(noon + timedelta(hours=x)) for x in (-17, 0, 5.4)]}")
    for day in ("2026-12-23T17:00:00+09:00", "2026-07-01T16:00:00+09:00"):          # 미국 서머타임이면 한국 시각 16시에 초기화한다
        t0 = datetime.fromisoformat(day)
        come = [vb.still_to_come(t0 + timedelta(minutes=30 * k)) for k in range(48)]
        if abs(come[0] - 1) > .01 or any(a < b - 1e-9 for a, b in zip(come, come[1:])) or not 0 <= come[-1] < .06:
            out.append(f"  [올라올 몫] 초기화 직후 1에서 0까지 줄어들어야 합니다({day[:10]}): {come[0]:.2f} … {come[-1]:.2f}")
    if not 15.9 < vb.hours_to_reset(datetime(2026, 12, 23, 16, 0, tzinfo=timezone.utc)) < 16.1:
        out.append("  [초기화 시각] 한국 시각 새벽 1시면 16시간 남았습니다")
    # 떼어 둔 몫도 쓰지 않으면 초기화 때 사라진다 — 두 시간 전까지는 그대로 두고, 한 시간 전부터는 막판 몫만 남긴다(2026-12-29: 새 영상 세 편을 두고 35번이 사라졌다)
    reset = datetime(2026, 12, 29, 17, 0, tzinfo=kst)
    for m, keep in vb.RESERVED.items():
        held = [vb.reserved(m, reset - timedelta(hours=x)) for x in (23.9, 12, 2, 1.5, 1, .1)]
        last = min(keep, vb.RESERVED_LAST)
        if held[:3] != [keep] * 3 or held[-2:] != [last] * 2 or held != sorted(held, reverse=True) or last < 4:
            out.append(f"  [떼어 둔 몫 · {m}] {keep}번을 두 시간 전까지 지키고 한 시간 전에는 {last}번으로 줄여야 합니다: {held}")
        used = vb.DAILY_REQUESTS.get(m, vb.OTHER_DAILY) - keep
        if (vb.share({"requests": {m: used}}, m, reset - timedelta(hours=3)), vb.share({"requests": {m: used}}, m, reset - timedelta(hours=1))) != (0, keep - last):
            out.append(f"  [떼어 둔 몫 · {m}] 풀린 만큼을 막판 실행이 쓸 수 있어야 합니다")
    most = vb.DAILY_REQUESTS[model] - vb.RESERVED[model]
    late, early = (vb.share({"requests": {model: most - 120}}, model, noon + timedelta(hours=x)) for x in (3, -4))
    if (late, early) != (120, 50):
        out.append(f"  [마지막 실행] 초기화가 코앞이면 남은 것을 다 쓰고, 그 전에는 나눠 써야 합니다: {late} {early}")
    return out


def check_late_videos_in_queue() -> list[str]:
    """줄 세우기 — 몫이 떨어지면 지난 영상은 지나치고 새 영상은 이어서 보고, 다시 볼 영상은 지난 영상 더미 뒤로 밀리지 않는다."""
    import contextlib
    import io
    import os
    from collections import deque
    import backlog
    import fetch_history
    import generate_report as g
    import run_pipeline as R
    import seen_store as ss
    import triage
    import video_budget as vb
    import yt_meta
    out = []
    stop: dict = {}
    metas = [{"video_id": "옛1", "late": True}, {"video_id": "새1"}, {"video_id": "옛2", "late": True}, {"video_id": "새2"}]
    got = [m["video_id"] for m, _ in R.open_ahead(deque(metas), lambda m: m, can_open=lambda: True, has_text=lambda v: False,
                                                  time_left=lambda: True, stop=stop, workers=1, late_hold=lambda: "붐빔")]
    if got != ["새1", "새2"] or stop.get("why") or stop.get("late") != "붐빔":
        out.append(f"  [지나치기] 새 영상만 이어서 봐야 합니다: {got} {stop}")

    today = __import__("datetime").date.today()
    day = today.isoformat()
    old = (today - __import__("datetime").timedelta(days=90)).isoformat()
    lates = [{"video_id": f"L{i:02}", "title": "t", "channel": f"C{i % 3}", "description": "", "published": old} for i in range(30)]
    opened: list = []
    noted: list = []
    settled: list = []
    state: dict = {}

    single: list = []
    kept: list = []

    def look(meta):
        opened.append(meta["video_id"])
        if meta.get("alone"):
            single.append(meta["video_id"])
        if meta["video_id"] in ("BUSY", "L03") and opened.count(meta["video_id"]) == 1:
            meta["alone"] = meta["video_id"] == "L03"       # 묶어 보다 어긋난 지난 영상
            raise R.TryAgain("503")
        if meta["video_id"] in ("L04", "NEW"):
            vb.note_no_text(g.day_budget(), meta["video_id"])       # 주력 모델이 자막을 확인하지 못했다
        return {}
    items = {c["video_id"]: [old, 2, c["channel"]] for c in lates} | {"KNOWN": [day, 3, "C"], "MEMBERS2": [old, 2, "C"]}
    patches = {
        (R, "collect_candidates"): lambda: [{"video_id": v, "title": f"관세 {v}", "channel": "C", "description": "", "published": day,
                                             "matched_keywords": ["관세"]} for v in ("BUSY", "KNOWN", "NEW", "MEMBERS")],
        (backlog, "members_only"): lambda since: {"MEMBERS", "MEMBERS2"},
        (fetch_history, "collect_history"): lambda *a, **k: [], (yt_meta, "enrich"): lambda *a, **k: (0, 0),
        (R, "load_existing"): lambda: [{"id": "x", "video_id": "x", "date": (today - __import__("datetime").timedelta(days=i)).isoformat()} for i in range(9)],
        (ss, "load"): lambda: {}, (ss, "save"): lambda s: None, (vb, "save"): lambda s: None,
        (backlog, "load"): lambda: {"since": "", "checked": "", "through": {}, "alone": ["L05", "L29"], "no_text": {"L29": 2}, "items": items},
        (backlog, "save"): lambda s: kept.append((sorted(s["alone"]), dict(s["no_text"]))),
        (backlog, "fill"): lambda *a: [dict(c) for c in lates], (backlog, "note"): lambda s, c, k: noted.append(dict(k)),
        (backlog, "settle"): lambda s, done, st: settled.append(done),
        (triage, "rank"): lambda c: {x["video_id"]: 2 for x in c if not asked.append(x["video_id"])},
        (R, "process_video"): lambda meta, looked=None: looked() or {"id": meta["video_id"], "video_id": meta["video_id"], "date": day},
        (R, "look_at_video"): look, (R, "merge"): lambda rs: None, (R, "WORKERS"): 1, (R, "wait_out_overload"): lambda: False,
        (R, "write_state"): lambda **k: state.update(k), (R, "video_left"): lambda: True,
        (g, "past_room"): lambda: 20 - sum(1 for v in opened if v.startswith("L")),
        (g, "requests_left"): lambda m: 50, (g, "past_model"): lambda: "", (g, "_day_budget"): {"requests": {}},      # 저장소에 있는 오늘 사용량에 흔들리지 않게
    }
    asked: list = []
    saved = {k: getattr(*k) for k in patches}
    env = os.environ.get("GEMINI_API_KEY")
    buf = io.StringIO()
    try:
        os.environ["GEMINI_API_KEY"] = "k"
        for (mod, name), fn in patches.items():
            setattr(mod, name, fn)
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            R.main()
    finally:
        for (mod, name), fn in saved.items():
            setattr(mod, name, fn)
        os.environ.pop("GEMINI_API_KEY", None)
        if env is not None:
            os.environ["GEMINI_API_KEY"] = env
    if sorted(opened[:3]) != ["BUSY", "KNOWN", "NEW"] or opened[0] != "KNOWN":
        out.append(f"  [순서] 새 영상 셋(배터리 먼저) 다음에 지난 영상이어야 합니다: {opened[:5]}")
    if opened.count("BUSY") != 2 or opened.index("BUSY", opened.index("BUSY") + 1) > 6:
        out.append(f"  [다시 보기] 붐벼서 못 본 새 영상은 지난 영상 몇 편 뒤에 바로 다시 봐야 합니다: {opened}")
    if opened.count("L03") != 2 or opened.index("L03", opened.index("L03") + 1) - opened.index("L03") > 4:
        out.append(f"  [다시 보기] 어긋난 지난 영상도 줄 맨 끝이 아니라 몇 편 뒤에 다시 봐야 최신 날짜부터 채워집니다: {opened}")
    if "MEMBERS" in opened or "MEMBERS2" in items or "회원 전용이라 열 수 없는 1건" not in buf.getvalue():
        out.append(f"  [회원 전용] 열리지 않는 영상은 열어 보기 전에 빼야 합니다: {opened[:6]}")
    if not kept or kept[-1][1] != {"L04": 1, "L29": 2}:
        out.append(f"  [자막 없는 지난 영상] 지난 영상만, 날이 바뀌어도 이어서 세야 합니다: {kept[-1:]}")
    if single != ["L05", "L03"] and single != ["L03", "L05"] or not kept or kept[-1][0] != ["L03", "L05", "L29"]:
        out.append(f"  [한 편씩] 묶어 보다 어긋난 영상은 다음 실행에서도 한 편씩 보게 적어 두어야 합니다: {single} {kept[-1:]}")
    if sum(v.startswith("L") for v in opened) != 20 or state.get("left") != 0:
        out.append(f"  [몫] 지난 영상은 스무 편에서 멈추고, 못 본 지난 영상을 '남은 새 영상'으로 세면 안 됩니다: {len(opened)}편 {state}")
    if sorted(asked) != ["BUSY", "NEW"] or not noted or noted[0].get("KNOWN") != 3:
        out.append(f"  [점수 재사용] 지난 실행에서 점수를 받은 영상을 다시 물었습니다: {asked} {noted}")
    if not settled or not {"BUSY", "L00"} <= settled[-1]:
        out.append(f"  [정리] 발행한 영상을 목록에서 빼야 합니다: {settled}")
    log = buf.getvalue()
    if "그중 지난 영상 19건" not in log or "새 영상 몫을 남김" not in log:
        out.append("  [결산] 지난 영상을 따로 세고, 못 본 까닭을 적어야 합니다: " + " / ".join(l for l in log.split("\n") if "지난 영상" in l or "완료" in l))
    return out


def check_undated_videos_wait() -> list[str]:
    """공식 API 조회가 통째로 실패한 날, 날짜 모르는 옛 영상이 '오늘 글'로 올라가지 않는다."""
    import contextlib
    import io
    import os
    import backlog
    import fetch_history
    import run_pipeline as R
    import seen_store as ss
    import triage
    import video_budget as vb
    import yt_meta
    opened: list = []
    day = __import__("datetime").date.today().isoformat()
    patches = {
        (R, "collect_candidates"): lambda: [{"video_id": "RSS", "title": "관세", "channel": "C", "description": "", "published": day, "matched_keywords": ["관세"]}],
        (fetch_history, "collect_history"): lambda *a, **k: [{"video_id": f"OLD{i}", "title": "tariff", "channel": "C", "description": "",
                                                              "published": "", "matched_keywords": ["tariff"]} for i in range(5)],
        (yt_meta, "enrich"): lambda *a, **k: (0, 0), (R, "load_existing"): lambda: [], (ss, "load"): lambda: {}, (ss, "save"): lambda s: None,
        (vb, "save"): lambda s: None, (backlog, "load"): _fresh_state, (backlog, "save"): lambda s: None, (backlog, "fill"): lambda *a: [],
        (triage, "rank"): lambda c: {x["video_id"]: 2 for x in c}, (R, "process_video"): lambda meta, looked=None: looked(),
        (R, "look_at_video"): lambda meta: opened.append(meta["video_id"]), (R, "merge"): lambda rs: None, (R, "video_left"): lambda: True,
        (R, "write_state"): lambda **k: None,
    }
    saved = {k: getattr(*k) for k in patches}
    env = os.environ.get("GEMINI_API_KEY")
    buf = io.StringIO()
    try:
        os.environ["GEMINI_API_KEY"] = "k"
        for (mod, name), fn in patches.items():
            setattr(mod, name, fn)
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            R.main()
    finally:
        for (mod, name), fn in saved.items():
            setattr(mod, name, fn)
        os.environ.pop("GEMINI_API_KEY", None)
        if env is not None:
            os.environ["GEMINI_API_KEY"] = env
    return [] if opened == ["RSS"] and "게시일을 모르는 5건" in buf.getvalue() else [f"  [날짜 모름] 날짜 있는 영상만 봐야 합니다: {opened}"]


def check_past_video_point_of_view() -> list[str]:
    """지난 영상은 올라온 날의 이야기로 — 그날의 제도 메모와 시점 안내를 붙이고, 그 무렵의 지수로 검사한다."""
    from datetime import date, timedelta
    import generate_report as g
    import policy_facts as pf
    out = []
    today = date.today()
    new, old = {"published": (today - timedelta(days=5)).isoformat()}, {"published": "2026-08-14T03:00:00Z"}
    if g._as_of(new) or "[지난 영상]" in g._past_note(new) or g._past_note({}) or g._as_of({"published": ""}) or g._as_of(old) != date(2026, 8, 14):
        out.append("  [지난 영상] 한 달 넘은 것만 지난 영상이고, 날짜를 모르면 아닙니다")
    if "2026년 8월 14일" not in g._past_note(old) or "덧붙이지 않는다" not in g._past_note(old):
        out.append(f"  [시점 안내] 올라온 날을 알려 줘야 합니다: {g._past_note(old)}")
    at = date.fromisoformat(pf.AS_OF)
    law = next((f for f, _, since in pf.FACTS if since > "2026-08-14"), "")
    block = pf.background_block(at, date(2026, 8, 14))
    if not law or law in block or "당시 제도로는" not in block or "12.5%" not in block:
        out.append("  [제도 메모] 8월 영상에는 8월에 이미 참이던 것만 '당시 제도'로 붙여야 합니다")
    if law not in pf.background_block(at) or "현재 제도로는" not in pf.background_block(at):
        out.append("  [제도 메모] 새 영상에는 지금 제도를 그대로 붙여야 합니다")
    for fact, until, since in pf.FACTS:
        if since > pf.AS_OF or (until and until <= since):
            out.append(f"  [제도 메모 날짜] since {since} · until {until}: {fact[:24]}")
    # 9월에는 7,000, 12월에는 5,300 — 최근 글과 비교하면 9월 영상이 전부 '지어낸 수치'로 버려진다
    reports = [{"date": f"2026-12-{d:02}", "title": "코스피 5,300", "summary": ""} for d in range(1, 21)] + \
              [{"date": f"2026-09-{d:02}", "title": "코스피 7,000", "summary": ""} for d in range(1, 21)]
    data = {"title": "코스피 7,100선", "meta_description": "코스피 7,100", "summary": "", "relation": "indirect", "_transcript_source": "gemini-transcript"}

    def ok(day: str) -> bool:
        try:
            g.verify_grounding(data, {}, "", reference=g.near_in_time(reports, day, 20))
            return True
        except g.InsufficientContext:
            return False
    if not ok("2026-09-10") or ok("2026-12-10"):
        out.append("  [지수 비교] 그 무렵 글의 지수와 비교해야 합니다")
    return out


def check_right_people_right_time() -> list[str]:
    """그때 그 자리에 있던 사람과 선거 — 모델이 지금을 2024년으로 여겨 '트럼프 전 대통령'·'파월 의장'·'미국 대선'으로 적은 글이 158편 있었다(2026-12-28)."""
    import era
    import generate_report as g
    out = []
    wrong = [   # (올라온 날, 모델이 적은 말, 고친 말)
        ("2026-11-05", "미국 대선 이후 시장은 흔들렸습니다.", "미국 중간선거 이후 시장은 흔들렸습니다."),
        ("2026-10-22", "3주 앞으로 다가온 미국 대선이라는 변수와 미 대선을 앞둔 관망세", "3주 앞으로 다가온 미국 중간선거라는 변수와 미 중간선거를 앞둔 관망세"),
        ("2026-11-04", "미국 대선 및 의회 선거 결과가 시장에 미친 영향", "미국 중간선거 결과가 시장에 미친 영향"),
        ("2026-11-04", "<p>미국 <strong>경제</strong>와 미국 <strong>대선</strong>은 다릅니다.</p>", "<p>미국 <strong>경제</strong>와 미국 <strong>중간선거</strong>는 다릅니다.</p>"),
        ("2026-11-19", '<meta name="description" content="미국 대선으로 바뀐 것"><h2>미국 대선과 물가</h2>', '<meta name="description" content="미국 중간선거로 바뀐 것"><h2>미국 중간선거와 물가</h2>'),
        ("2026-10-26", "미 대선 이후 리스크가 해소되면 수급이 나아집니다.", "미 중간선거 이후 리스크가 해소되면 수급이 나아집니다."),
        ("2026-09-17", "트럼프 전 대통령은 제롬 파월 연준 의장을 압박했습니다. 트럼프 후보가 말했죠.", "트럼프 대통령은 케빈 워시 연준 의장을 압박했습니다. 트럼프 대통령이 말했죠."),
        ("2026-11-04", "트럼프 전 대통령이나 바이든 대통령 모두", "트럼프 대통령이나 바이든 전 대통령 모두"),
        ("2026-10-14", "한국은행 이창용 총재도", "한국은행 신현송 총재도"),
    ]
    for day, was, want in wrong:
        if (got := era.fix(was, day)) != want:
            out.append(f"  [시점] {day} {got[:90]} (기대 {want[:60]})")
        if era.fix(got, day) != got:
            out.append(f"  [시점] 두 번 고치면 달라집니다: {got[:60]}")
    right = [   # 맞는 말은 건드리지 않는다
        ("2026-12-22", "루비오 장관은 차기 대선에 나설지 고민합니다. 2028년 대선이 승부처입니다."), ("2026-11-03", "2024년 대선 당시 트럼프 후보가 이겼습니다."),
        ("2026-10-26", "브라질 대선에서 룰라 대통령이 이겼습니다."), ("2026-09-24", "미국 대선 이후 꾸려진 트럼프 2기 참모진"), ("2026-11-17", "2018년에도 파월 연준 의장이 금리를 올렸습니다."),
        ("2026-09-28", "미국 대선 주기와 계절성 흐름"), ("2026-10-28", "미국 대선이나 특정 법안 통과 같은 사건에 돈을 겁니다."), ("2026-12-24", "2024년 미국 대선 직전 트럼프 전 대통령의 연설"),
        ("2024-10-30", "미국 대선을 앞두고 트럼프 전 대통령과 파월 의장이"), ("2026-11-04", "미국 중간선거에서 민주당이 이겼습니다. 트럼프 대통령은"),
    ]
    out += [f"  [맞는 말을 건드림] {day} {was[:40]} → {era.fix(was, day)[:60]}" for day, was in right if era.fix(was, day) != was]
    if era.fix({"a": ["트럼프 전 대통령"], "n": 3}, "2026-12-01") != {"a": ["트럼프 대통령"], "n": 3} or era.fix("트럼프 전 대통령", "") != "트럼프 전 대통령":
        out.append("  [모양] 목록·사전도 고치고, 날짜를 모르면 그대로 두어야 합니다")
    say = g._past_note({"published": "2026-12-27T01:00:00Z"})
    if not all(x in say for x in ("도널드 트럼프", "케빈 워시", "신현송", "이재명", "중간선거", "2026년 12월 27일")) or "제롬 파월" in say:
        out.append(f"  [시점 안내] 모든 영상에 그때 누가 있었는지 알려야 합니다: {say[:120]}")
    if era.holder("연준 의장", era._day("2026-05-21")) != "제롬 파월" or era.holder("연준 의장", era._day("2026-05-22")) != "케빈 워시" or era.holder("연준 의장", era._day("2010-01-01")):
        out.append("  [자리] 취임한 날을 기준으로 갈라야 합니다")
    return out


def check_same_title_same_day() -> list[str]:
    """같은 날 다른 영상이 같은 제목을 받으면 번호를 붙인다 — 덮어쓰면 앞 글이 사라지고, 그 영상은 매번 다시 만들어진다."""
    import tempfile
    from pathlib import Path
    import generate_report as g
    saved = g.NEWS_DIR
    try:
        with tempfile.TemporaryDirectory() as tmp:
            g.NEWS_DIR = Path(tmp)
            (g.NEWS_DIR / "글.html").write_text("watch?v=AAAAAAAAAAA", encoding="utf-8")
            got = (g.free_slug("글", "AAAAAAAAAAA"), g.free_slug("글", "BBBBBBBBBBB"), g.free_slug("새글", "BBBBBBBBBBB"))
    finally:
        g.NEWS_DIR = saved
    return [] if got == ("글", "글-2", "새글") else [f"  [같은 제목] {got}"]


def check_first_look() -> list[str]:
    """목록 첫 쪽을 배포본 HTML 에 넣어 전체 목록보다 먼저 그린다 — 순서와 편수가 전체 목록과 같아야 하고, 실패해도 배포는 된다.
    주소의 ?p= 는 그리기 전에 정한다(2026-12-23: 그린 뒤에 정해서, 3쪽에서 글을 읽고 뒤로 가면 늘 1쪽이었다)."""
    import contextlib
    import io
    import json
    import re
    import shutil
    import subprocess
    import tempfile
    from pathlib import Path
    import first_look as F
    root = Path(__file__).resolve().parent.parent
    js, page = (root / "site/assets/app.js").read_text(encoding="utf-8"), (root / "site/news/index.html").read_text(encoding="utf-8")
    wf = (root / ".github/workflows/pages.yml").read_text(encoding="utf-8")
    out = []
    rows = [{"id": i, "date": d, "category": c, "channel": "ㄱ", "title": "글 </script><b>", "src": "비공개", "url": f"{i}.html"} for i, d, c in
            (("a", "2026-12-22", "macro"), ("b", "2026-12-23", "macro"), ("c", "2026-12-23", "korea-market"), ("d", "2026-12-21", "macro"))]
    look = F.first_look({"reports": rows, "channels": ["ㄱ", "ㄴ"], "generated_at": "t"}, 3)
    if [r["id"] for r in look["reports"]] != ["c", "b", "a"] or look["total"] != 4 or look["category"] != {"macro": 3, "korea-market": 1} or "src" in look["reports"][0]:
        out.append(f"  [첫 쪽 자료] 같은 날은 나중에 올린 글부터, 편수는 전체로 세야 합니다: {look}")
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as said:
        site = Path(tmp)
        for name, body in (("news/index.html", page), ("assets/app.js", js), ("data/reports.json", json.dumps({"reports": rows}))):
            (site / name).parent.mkdir(parents=True, exist_ok=True)
            (site / name).write_text(body, encoding="utf-8")
        F.main(site)
        if len(json.loads((site / "data/list.json").read_text(encoding="utf-8"))["title"]) != len(rows):
            out.append("  [가벼운 목록] 배포할 때 함께 만들어야 합니다")
        (site / "data/list.json").unlink()
        made = (site / "news/index.html").read_text(encoding="utf-8")
        got = re.findall(r'<script type="application/json" id="first-look">(.*?)</script>', made, re.S)
        if len(got) != 1 or json.loads(got[0])["reports"][0]["title"] != rows[0]["title"] or F.MARK in made:
            out.append("  [첫 쪽 자료] HTML 에 한 번만, 제목에 </script> 가 있어도 깨지지 않게 넣어야 합니다")
        F.main(site)                                   # 넣을 자리가 없으면 그대로 두고 경고만
        if (site / "news/index.html").read_text(encoding="utf-8") != made or "::warning::" not in said.getvalue():
            out.append("  [첫 쪽 자료] 넣을 자리가 없으면 화면을 건드리지 않고 경고만 해야 합니다")
    if page.count(F.MARK) != 1 or page.index(F.MARK) > page.index("assets/app.js"):
        out.append("  [첫 쪽 자료] 넣을 자리가 app.js 앞에 하나 있어야 합니다")
    if not re.search(r"run: python3 scripts/first_look\.py site \|\| echo", wf) or wf.index("first_look.py") > wf.index("upload-pages-artifact"):
        out.append("  [첫 쪽 자료] 올리기 전에 넣되, 실패해도 배포는 이어져야 합니다")
    # 가벼운 목록(list.json) — 실제 글 전부를 접었다가 app.js 의 함수로 펴서, 화면이 쓰는 칸이 하나도 달라지지 않는지 본다
    real = json.loads((root / "site/data/reports.json").read_text(encoding="utf-8"))
    odd = [{"id": "2026-12-30-ab-2", "date": "2026-12-30", "channel": "ㄱ", "title": "AB!", "summary": "", "category": "macro", "relation": "", "video": ""},
           {"id": "2026-12-30-é글", "date": "2026-12-30", "channel": "ㄱ", "title": "É글", "summary": "", "category": "macro", "relation": "", "video": "https://youtu.be/x"}]
    for r in odd:
        r["url"] = r["id"] + ".html"
    real["reports"] = real["reports"] + odd
    packed = F.pack(real)
    if packed["id"][-2:] != [r["id"] for r in odd] or packed["id"].count(0) < len(real["reports"]) * 0.8:
        out.append("  [가벼운 목록] 되살릴 수 없는 id 는 그대로 싣고, 나머지는 빼야 합니다")
    if (node := shutil.which("node")):
        with tempfile.TemporaryDirectory() as tmp:
            code = js[js.index("const plainId ="):js.index("async function getList()")].rsplit("/*", 1)[0]
            (Path(tmp) / "in.json").write_text(json.dumps(packed, ensure_ascii=False), encoding="utf-8")
            (Path(tmp) / "t.js").write_text(code + "\nconst fs = require('fs');\nconst d = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));\n"
                                            "process.stdout.write(JSON.stringify(unpack(d)));\nd.n++; try { unpack(d); process.exit(3); } catch (e) {}\n", encoding="utf-8")
            got = subprocess.run([node, str(Path(tmp) / "t.js"), str(Path(tmp) / "in.json")], capture_output=True, text=True, encoding="utf-8", timeout=30)
        back = json.loads(got.stdout or "{}")
        want = [{k: r.get(k) or "" for k in ("id", "title", "date", "channel", "summary", "category", "relation", "at", "url", "video")} for r in real["reports"]]
        if got.returncode or back.get("reports") != want or back.get("channels") != real["channels"] or back.get("generated_at") != real["generated_at"]:
            wrong = next((f"{a} ≠ {b}" for a, b in zip(back.get("reports") or [], want) if a != b), got.stderr[:200])
            out.append(f"  [가벼운 목록] 펴면 원래 자료와 같아야 하고, 잘린 자료는 거절해야 합니다: {wrong}")
    if not js.index("fetch('../data/list.json'") < js.index("fetch('../data/reports.json'") or "const data = await getList();" not in js:
        out.append("  [가벼운 목록] 먼저 받아 보고, 없으면 전체 자료를 받아야 합니다")
    if 'format(' in (root / ".github/workflows/diagnose.yml").read_text(encoding="utf-8"):
        out.append("  [진단 작업] 채널 이름을 따옴표 없이 명령에 끼우면 빈칸에서 쪼개집니다 — env 로 넘깁니다")
    init = js[js.index("async function init()"):]
    if not init.index("page = Number.isFinite(wanted)") < init.index("firstLook();") < init.index("reload();"):
        out.append("  [주소의 쪽 번호] 첫 화면을 그리기 전에 ?p= 를 읽어야 합니다")
    if "j - i : a.date < b.date ? 1 : -1" not in js:
        out.append("  [순서] 같은 날 글의 순서를 정해 둬야 합니다 — 브라우저마다 첫 쪽이 달라집니다")
    return out


def check_recently_added_sort() -> list[str]:
    """새로 채운 지난 영상 글을 목록 맨 앞에서 볼 수 있다 — 올린 때(at)를 남기고, 화면에서 그 순서로 정렬한다."""
    import inspect
    from pathlib import Path
    import generate_report as g
    root = Path(__file__).resolve().parent.parent / "site"
    js = (root / "assets/app.js").read_text(encoding="utf-8")
    out = []
    if '"at": datetime.now(' not in inspect.getsource(g.process_video):
        out.append("  [올린 때] 리포트에 at 을 남기지 않습니다")
    for need in ("const addedAt = (r) => r.at || r.date", "sortBy === 'added'", "class=\"sort-btn\""):
        if need not in js:
            out.append(f"  [목록 화면] '{need}' 가 없습니다")
    if ".sort-btn" not in (root / "assets/style.css").read_text(encoding="utf-8"):
        out.append("  [목록 화면] 정렬 단추 모양이 없습니다")
    return out


def check_past_waits_for_calm() -> list[str]:
    """지난 영상은 구글이 붐비면 한산할 때로 미룬다 — 초기화가 가까우면 붐벼도 쓴다(남긴 한도는 사라진다)."""
    import generate_report as g
    import video_budget as vb
    out = []
    main = g.TRANSCRIPT_MODELS[0]
    boxes = [(b, b.copy()) for b in (g._crowd, g._recent, g._MODEL_SPENT, g._MODEL_BLOCKED, g._share, g._sent)]
    saved = (vb.hours_to_reset, vb.past_room, g._day_budget)

    def case(fails: int, oks: int, hours: float = 20, left: int = 50, room: int = 80, spent=(), need: int = 10**6) -> str:
        for b, _ in boxes:
            b.clear()
        g._MODEL_SPENT.update(spent)
        g._share[main] = left
        vb.hours_to_reset, vb.past_room = (lambda now=None: hours), (lambda st, m, now=None: room)
        for k in range(fails + oks):
            g._note_result(k < fails)
        return g.past_hold(need)
    try:
        g._day_budget = {"date": vb._today(), "minutes": 0.0, "count": 0, "transcripts": 0, "requests": {}}
        for what, got, want in (("한산함", case(3, 9), ""), ("붐빔", case(7, 5), "붐비는"), ("아직 모름", case(6, 1), ""), ("초기화 직전", case(12, 0, hours=4), ""), ("예전 일", case(12, 12), ""),
                                ("실행 몫 끝", case(0, 12, left=0), "이번 실행 몫"), ("새 영상 몫만 남음", case(0, 12, room=0), "새 영상 몫"), ("한도 끝", case(0, 12, spent=[main]), "한도 소진"),
                                # 붐벼도 남은 한도로 다 볼 수 있으면 미루지 않는다 — 열둘 가운데 다섯 번 답하면 한 편에 1.3 × 12/5 = 3.1번
                                ("붐비지만 조금 남음", case(7, 5, need=20), ""), ("붐비고 한도가 모자람", case(7, 5, need=30), "붐비는"), ("한 번도 답이 없음", case(12, 0, need=10), "붐비는")):
            if bool(got) != bool(want) or want not in got:
                out.append(f"  [{what}] {got!r} (기대 {want!r})")
        case(12, 0)
        if g._busy() is not True or case(8, 4) and g._busy():
            out.append("  [쉬기와 구분] 열에 아홉이 실패할 때만 모두 쉬고, 그보다 덜하면 새 영상은 이어서 봐야 합니다")
    finally:
        vb.hours_to_reset, vb.past_room, g._day_budget = saved
        for b, old in boxes:
            b.clear()
            b.update(old) if isinstance(b, (set, dict)) else b.extend(old)
    return out
