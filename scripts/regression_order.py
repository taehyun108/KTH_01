"""'최신 영상부터' 약속 검사 — 발행 코드를 통째로 돌리며, 영상을 여는 순간마다 규칙을 본다.

규칙은 하나다. <아직 열지 않은 더 최근 영상이 있으면, 그보다 오래된 지난 영상은 어떤 모델도 열지 않는다.>

왜 따로 두는가 (2026-12-28)
  줄 세우기만 시험하는 검사(check_newest_first)를 통과하고도 실제 글은 12월 2일 → 8월 27일 → 12월 1일 → 7월 순으로 올라왔다.
  줄은 맞았는데, 주력 모델이 붐벼 긴 방송을 지나치는 사이 다른 모델이 뒤에 선 영상을 먼저 열었다. 더 살펴보니 순서가 새는 곳이 네 군데 더 있었다
  (점수를 먼저 매기는 영상 · 줄에 담지 않은 긴 영상 · 줄 끝에 잘린 영상 · 함께 담으려고 끌어온 영상).
  한 곳씩 시험하면 다음에 생길 곳을 못 잡는다. 그래서 run_pipeline.main 을 진짜 그대로 돌린다. 가짜는 네트워크·모델의 답·파일뿐이다.
"""
from __future__ import annotations


def _play(films: list[dict], rnd, *, used=None, fail=None, hours: float = 20.0, room: int = 30, workers: int = 1, gap: int = 0,
          mute: float = 0.0, odd: float = 0.0, lost: float = 0.0, cap: int = 9999, on: bool = True) -> dict:
    """films 를 발행 코드에 넣어 한 번 돌린다. 연 차례와 규칙을 어긴 곳, 순서 점검이 적은 것을 돌려준다.

    film: id · day · minutes · score(실제 점수, 0 이면 무관) · ch · cand(최근 30일 후보로 들어옴) · known(점수를 이미 받음) · why(볼 수 없는 까닭) · flag(모델이 어긋났던 기록) · text(집 PC 자막)
    used: 오늘 이미 쓴 요청 수 · fail: 모델마다 과부하로 실패할 확률, 또는 되풀이할 무늬 "xx.x."(x 가 실패) · room: 새 영상 몫
    gap: 며칠 전이 빈 날인가 · mute: 제목 선별이 실패할 확률 · odd: 열어 본 뒤 어긋날 확률 · lost: 유튜브 조회가 실패할 확률 · cap: 많아야 몇 편을 줄 세우나
    on: 지난 영상 채우기를 켜 두었나(끄면 최근 30일 후보만 본다)
    """
    import contextlib
    import io
    import os
    from concurrent.futures import Future
    from datetime import date, timedelta
    from functools import partial
    import backlog as B
    import config
    import fetch_history
    import generate_report as g
    import run_pipeline as R
    import seen_store as ss
    import transcript_cache
    import triage
    import video_budget as vb
    import yt_meta
    from regression_yield import _keep_limits, _limits

    today, fail = date.today(), fail or {}
    ago = lambda n: (today - timedelta(days=n)).isoformat()  # noqa: E731
    recent, empty = ago(R.NEW_DAYS - 1), {ago(gap)} if gap else set()
    by = {f["id"]: f for f in films}
    hope = {f["id"]: f["day"] for f in films if f["score"] and not f.get("why") and (on or f.get("cand"))}      # 앞으로 글이 될 수 있는 영상 — 하나라도 안 열고 건너뛰면 안 된다
    opened: list[str] = []
    broken: list[str] = []
    missed: dict[str, int] = {}     # 열 때 그 영상의 자막을 몇 번 확인하지 못한 것으로 세고 있었나
    turned: set[str] = set()        # 이번 실행의 몫이 끝나 돌아선 영상 — 못 본 것이 아니라 차례가 끝난 것이다

    def opening(team: list[dict]) -> None:
        ids = {m["video_id"] for m in team}
        for v in ids:
            day = by[v]["day"]
            # 다시 볼 날을 기다리는 영상도 빈 날의 것이거나 집 PC 자막이 새로 생겼으면 바로 본다
            if (why := by[v].get("why")) and not (why == "다시 볼 날을 기다림" and (day in empty or by[v].get("text"))):
                broken.append(f"{v} 은(는) 열지 말아야 할 영상({why})")
            if day >= recent or day in empty:       # 새 영상과 최근 닷새 안의 빈 날은 앞서도 된다
                continue
            ahead = sorted((d, w) for w, d in hope.items() if d > day and w not in ids and w not in opened)
            if ahead:
                broken.append(f"{day} {v} 을(를) 열 때 {ahead[-1][0]} {ahead[-1][1]} 등 {len(ahead)}편이 남아 있었음")
        opened.extend(sorted(ids))

    class Pool:
        """스레드 없이 흉내 낸다 — 연 차례는 그대로 적고, 끝나는 차례는 마구 섞는다."""
        def __init__(self, n): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False

        def submit(self, fn, *args):
            opening(args[0] if isinstance(args[0], list) else [args[0]])
            job = Future()
            job.todo = partial(fn, *args)
            return job

    def finish(running, return_when=None):
        job = rnd.choice(list(running))
        try:
            job.set_result(job.todo())
        except Exception as exc:  # noqa: BLE001
            job.set_exception(exc)
        return {job}, set()

    def ask(model: str) -> bool:
        g.note_request(model)
        how = fail.get(model, 0)
        bad = how[g._sent[model] % len(how)] == "x" if isinstance(how, str) else rnd.random() < how
        g._note_result(bad, model)
        return not bad

    def look(meta):
        missed[meta["video_id"]] = vb.no_text(g.day_budget(), meta["video_id"])
        for _ in range(3):
            if not (model := g._transcript_model(None)):
                turned.add(meta["video_id"])
                raise g.NotAttempted("몫이 끝남")
            if ask(model):
                if rnd.random() < odd / 2:          # 자막을 끝까지 봤는지 확인되지 않음 — 예비 모델이 있으면 같은 실행에서 그 모델이 다시 본다
                    vb.note_no_text(g.day_budget(), meta["video_id"])
                    raise (g.TryAgain if not meta.get("alone") and (g.spare_model() or g.spare_soon()) else g.NotAttempted)("확인 안 됨", "unsure")
                return {}
        raise g.TryAgain("503")

    def together(team, model):
        try:
            if not ask(model):
                if model in g.SPARE_MODELS:
                    g._resting.add(model)
                raise g.TryAgain("503")
        finally:
            g._lent.discard(model)
        got = []
        for m in team:
            if (bad := rnd.random() < odd):
                if model == g.PAST_MODEL:
                    vb.note_no_text(g.day_budget(), m["video_id"], "not_past")
                else:
                    m["alone"] = True
            got.append(g.TryAgain("미심쩍음") if bad else {})
        return got

    def process(meta, looked=None):
        if looked is None:
            opening([meta])
        else:
            looked()
        x = rnd.random()
        if x < odd / 3:
            raise g.InsufficientContext("근거 없음")
        if x < odd / 2:
            raise ValueError("이상한 답")
        return None if x < odd else {"id": meta["video_id"], "video_id": meta["video_id"], "date": by[meta["video_id"]]["day"]}

    flags = lambda k: [f["id"] for f in films if f.get("flag") == k]  # noqa: E731
    state = {"since": "2026-07-01", "checked": "", "through": {}, "seen": {}, "order": {}, "not_past": flags("not_past"), "alone": flags("alone"),
             "no_text": dict.fromkeys(flags("no_text"), 2), "items": {f["id"]: [f["day"], f["score"] if f.get("known") else B.UNSCORED, f["ch"]]
                                                                     for f in films if not f.get("cand") or f.get("known")}}
    store = {f["id"]: {"reason": ss.REASON_NO_CONTEXT, "v": ss.JUDGE_VERSION, "tries": 1, "date": today.isoformat()} for f in films if f.get("why") == "다시 볼 날을 기다림"}
    store.update({f["id"]: {"reason": ss.REASON_NO_CONTEXT, "v": ss.JUDGE_VERSION, "tries": 1, "date": ago(30)} for f in films if f.get("due")})       # 며칠 쉬고 다시 볼 날이 된 것
    patches = {
        (R, "collect_candidates"): lambda: [{"video_id": f["id"], "title": f["id"], "channel": f["ch"], "description": "", "published": f["day"] + rnd.choice(("", "T03:00:00Z")),
                                             "duration": f["minutes"] * 60, "matched_keywords": []} for f in films if f.get("cand")],
        (fetch_history, "collect_history"): lambda *a, **k: [], (yt_meta, "enrich"): lambda *a, **k: (0, 0), (yt_meta, "available"): lambda: True,
        (yt_meta, "fetch"): lambda ids: {} if rnd.random() < lost else {v: {"title": v, "description": "", "published": by[v]["day"], "live": "upcoming" if by[v].get("why") == "예약" else "none",
                                             "duration": by[v]["minutes"] * 60} for v in ids if v in by},
        (R, "_regate"): lambda cands, *a, **k: cands, (transcript_cache, "has"): lambda v: bool(by.get(v, {}).get("text")),
        (R, "load_existing"): lambda: [{"id": f"x{i}", "video_id": f"x{i}", "date": ago(i)} for i in range(40) if i != gap or not gap],
        (ss, "load"): lambda: store, (ss, "save"): lambda s: None, (vb, "save"): lambda s: None,
        (B, "load"): lambda: state, (B, "save"): lambda s: None, (B, "refresh"): lambda *a, **k: 0,
        (B, "members_only"): lambda since: {f["id"]: [f["day"], f["ch"], f["id"]] for f in films if f.get("why") == "회원 전용"}, (B, "PAUSED"): {f["ch"] for f in films if f.get("why") == "꺼 둔 채널"},
        (B, "SKIP_WORDS"): [], (config, "SKIP_WORDS"): [], (config, "PAST_ON"): on,
        (triage, "rank"): lambda cands: {} if rnd.random() < mute else {c["video_id"]: by[c["video_id"]]["score"] for c in cands},
        (R, "process_video"): process, (R, "look_at_video"): look, (g, "look_together"): together, (R, "merge"): lambda rs: None, (R, "write_state"): lambda **k: None,
        (R, "WORKERS"): workers, (R, "ThreadPoolExecutor"): Pool, (R, "wait"): finish, (R, "wait_out_overload"): lambda: g._busy() and rnd.random() < 0.3 and not g._recent.clear(),
        (vb, "hours_to_reset"): lambda now=None: hours, (vb, "new_room"): lambda now=None: room,
        (g, "GEMINI_MODEL_PIN"): "", (g, "VIDEO_LAYER"): "transcript", (g, "past_capacity"): lambda real=g.past_capacity: min(cap, real()), (B, "PAGE"): 7,
    }
    back = _keep_limits(g)
    sets = [(b, set(b)) for b in (g._resting, g._lent, B._later)]
    met, saved, env = dict(B._meta), {k: getattr(*k) for k in patches}, os.environ.get("GEMINI_API_KEY")
    log = io.StringIO()
    try:
        for box, _ in sets:
            box.clear()
        B._meta.clear()
        g._MODEL_BLOCKED.clear()
        _limits(g, used)
        os.environ["GEMINI_API_KEY"] = "k"
        for (mod, name), new in patches.items():
            setattr(mod, name, new)
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            R.main()
    finally:
        for (mod, name), old in saved.items():
            setattr(mod, name, old)
        os.environ.pop("GEMINI_API_KEY", None)
        if env is not None:
            os.environ["GEMINI_API_KEY"] = env
        back()
        for box, old in sets:
            box.clear()
            box.update(old)
        B._meta.clear()
        B._meta.update(met)
    # 열어 봤지만 끝내지 못한 영상은 하나도 빠짐없이 제목과 까닭이 남는다. 열지도 않은 영상에 까닭을 지어 붙이지 않는다(보조 모델이 어긋났던 영상은 앞 실행에서 열어 본 것이다)
    stuck, still = state.get("stuck") or {}, {v for v, row in state["items"].items() if row[1]}
    mute_on = sorted(v for v in set(opened) & still - turned if v not in stuck or stuck[v][0] not in B.WHY or stuck[v][3] != v)
    made_up = sorted(v for v in stuck if v not in opened and by[v].get("flag") != "not_past")
    return {"opened": opened, "broken": broken, "order": state["order"], "log": log.getvalue(), "left": [v for v in hope if v not in opened],
            "missed": missed, "silent": mute_on, "made_up": made_up, "stuck": {v: row for v, row in stuck.items() if v in still}}


def _films(rnd, n: int) -> list[dict]:
    """뒤섞은 영상 n편 — 길이·점수·채널·기록이 제각각이고, 볼 수 없는 것도 섞인다."""
    from datetime import date, timedelta
    span, out = rnd.choice((12, 60, 170)), []
    for i in range(n):
        off = rnd.randrange(3) if rnd.random() < 0.12 else rnd.randrange(3, span)
        ch = rnd.choice("가나다라마")
        out.append({"id": f"v{i:03}", "day": (date.today() - timedelta(days=off)).isoformat(), "minutes": rnd.choice((0, 8, 14, 25, 40, 59, 75, 120, 200)),
                    "score": rnd.choice((0, 1, 1, 2, 2, 2, 3)), "ch": ch, "cand": off < 30 and rnd.random() < 0.6, "known": rnd.random() < 0.6, "text": rnd.random() < 0.05,
                    "flag": rnd.choice(("", "", "", "", "not_past", "alone", "no_text")),
                    "why": "꺼 둔 채널" if ch == "마" else rnd.choice(("다시 볼 날을 기다림", "회원 전용", "예약")) if rnd.random() < 0.08 else ""})
        if out[-1]["why"] in ("꺼 둔 채널", "예약"):     # 꺼 둔 채널은 후보로 오지 않고, 예약 영상은 목록에만 있다
            out[-1]["cand"] = False
    return out


def check_never_overtaken() -> list[str]:
    """[약속] 최신 영상부터. 아직 열지 않은 더 최근 영상이 있으면 그보다 오래된 지난 영상은 어떤 모델도 열지 않는다 — 발행 코드를 200번 돌려 본다."""
    import random
    import generate_report as g
    rnd, out, n_open, n_left, kinds = random.Random(20261228), [], 0, 0, set()
    main, past, spares = g.TRANSCRIPT_MODELS[0], g.PAST_MODEL, g.SPARE_MODELS
    for turn in range(200):
        films = _films(rnd, rnd.randrange(3, 70))
        how = {"used": {main: rnd.choice((0, 0, 200, 340, 420, 500)), past: rnd.choice((0, 0, 300, 445, 500)), **{m: rnd.choice((0, 8, 20)) for m in spares}},
               "fail": {main: rnd.choice((0, 0.2, 0.6, 0.8, 1)), past: rnd.choice((0, 0.2, 0.5, 0.9)), **{m: rnd.choice((0, 0.3, 1)) for m in spares}},
               "hours": rnd.choice((20, 9, 2)), "room": rnd.choice((0, 30, 130)), "workers": rnd.choice((1, 2, 3, 4)), "gap": rnd.choice((0, 0, 0, 2, 4)),
               "mute": rnd.choice((0, 0, 0.5)), "odd": rnd.choice((0, 0.15)), "lost": rnd.choice((0, 0, 0.2)), "cap": rnd.choice((9999, 9999, 6, 15)),
               "on": rnd.random() > 0.1}
        got = _play(films, rnd, **how)
        n_open += len(got["opened"])
        n_left += len(got["left"])
        if got["broken"]:
            return [f"  [{turn}번째 상황] 약속을 어긴 곳: {got['broken'][0]} · 모두 {len(got['broken'])}곳 · {how}"]
        if got["order"]["passed"] or "‼" in got["log"]:
            return [f"  [{turn}번째 상황] 앞지른 적이 없는데 순서 점검이 어긋났다고 적었습니다: {got['order']} · {how}"]
        if got["silent"] or got["made_up"]:
            return [f"  [{turn}번째 상황] 끝내지 못한 영상마다 제목과 까닭이 남아야 합니다: 까닭 없음 {got['silent'][:3]} · 열지도 않았는데 까닭이 적힘 {got['made_up'][:3]} · {how}"]
        kinds |= {row[0] for row in got["stuck"].values()}
    if not {"busy", "main", "doubt", "error", "unsure"} <= kinds:
        out.append(f"  [시험이 되는가] 까닭이 고루 나오지 않았습니다: {sorted(kinds)}")
    if not (n_open > 1200 and n_left > 1200):       # 아무것도 열지 않으면 규칙은 저절로 지켜진다 — 넉넉히 열면서도 남기는 상황이 고루 섞여야 시험이 된다
        out.append(f"  [시험이 되는가] 연 영상 {n_open}편 · 남긴 영상 {n_left}편 — 상황이 한쪽으로 치우쳤습니다")
    return out


def check_retry_asks_again() -> list[str]:
    """며칠 쉬고 다시 볼 날이 된 영상은 자막부터 새로 묻는다 — 예전 횟수를 이어 세면 묻지도 않고 '이번에도 안 됐다'고 적고, 세 번이면 영영 빠진다(2026-12-29)."""
    import random
    from datetime import date, timedelta
    import generate_report as g
    day = lambda n: (date.today() - timedelta(days=n)).isoformat()  # noqa: E731
    film = lambda v, n, **k: {"id": v, "day": day(n), "minutes": 100, "score": 2, "ch": "가", "known": True, "flag": "no_text", **k}  # noqa: E731
    got = _play([film("쉬었다", 20, due=True), film("이어서", 25)], random.Random(1), used=dict.fromkeys(g.SPARE_MODELS, 20))["missed"]      # 예비 모델의 몫이 끝난 날
    return [] if got == {"쉬었다": 0, "이어서": 2} else [f"  [다시 볼 날이 된 영상] 자막을 새로 물어야 합니다(이어서 보는 영상은 세던 대로): {got}"]


def check_order_keeps_going() -> list[str]:
    """[약속] 글은 되도록 많이. 순서를 지키려고 멈추는 것은 <정말 열 수 없을 때>뿐이다."""
    import random
    from datetime import date, timedelta
    import generate_report as g
    out: list[str] = []
    main, past, spares = g.TRANSCRIPT_MODELS[0], g.PAST_MODEL, g.SPARE_MODELS
    ago = lambda n: (date.today() - timedelta(days=n)).isoformat()  # noqa: E731

    def film(i, off, minutes, **k):
        return {"id": f"v{i:02}", "day": ago(off), "minutes": minutes, "score": 2, "ch": "가나다라"[i % 4], "known": True, **k}

    def play(films, **how):
        return _play(films, random.Random(7), **how)
    # 볼 수 없는 영상(예약·회원 전용·꺼 둔 채널·다시 볼 날을 기다림)이 앞에 있다고 뒤가 막히면 안 된다
    never = [film(70, 6, 30, why="예약"), film(71, 6, 30, why="회원 전용"), film(72, 6, 30, why="다시 볼 날을 기다림"), {**film(73, 6, 30, why="꺼 둔 채널"), "ch": "마"}]
    mixed = [*never, *(film(i, 5 + i * 2, (40, 90, 20, 150)[i % 4]) for i in range(40))]
    got = play(mixed, workers=3)
    if got["left"] or got["order"]["again"] != 1 or got["order"]["why"] or got["order"]["next"]:      # 1 은 다시 볼 날을 기다리는 v72
        out.append(f"  [한산할 때] 한도가 넉넉하면 남기지 말아야 합니다: {len(got['left'])}편 남음 · {got['order']}")
    if (got := play([film(i, 5 + i, 30, known=False) for i in range(20)], mute=1.0))["left"]:
        out.append(f"  [선별이 실패한 날] 점수를 못 매긴 영상은 '모름'으로 열어 봐야 합니다: {len(got['left'])}편 남음")
    if (got := play(mixed, workers=3, odd=0.4))["left"]:
        out.append(f"  [어긋난 영상] 열어 봤지만 못 본 영상 때문에 뒤의 영상을 남겼습니다: {len(got['left'])}편 남음")
    # 주력 모델의 하루 몫이 끝났다 — 짧은 영상은 다른 모델이 이어 보되, 긴 방송 하나에 막히면 그보다 오래된 것은 열지 않는다
    spent = {main: 500, **dict.fromkeys(spares, 20)}
    short = [film(i, 5 + i, 30) for i in range(20)]
    if (got := play(short, used=spent, workers=3))["left"]:
        out.append(f"  [주력 모델의 몫이 끝남] 다른 모델이 볼 수 있는 영상은 이어서 봐야 합니다: {len(got['left'])}편 남음")
    line = [*short[:8], film(50, 12, 95), film(51, 13, 95), *short[9:]]       # v07 과 같은 날의 긴 방송(v50)
    got = play(line, used=spent, workers=3)
    if set(got["opened"]) != {f"v{i:02}" for i in range(8)} or got["order"]["again"] or not got["order"]["why"] or not got["order"]["next"][0].startswith(ago(12)):
        out.append(f"  [긴 방송에 막힘] 그날까지만 보고 멈추고, 까닭과 다음 차례를 적어야 합니다: {got['opened']} {got['order']}")
    # 새 영상을 열지 못했으면 지난 영상도 열지 않는다. 볼 수 있는 새 영상은 이어서 본다
    got = play([film(60, 0, 95, cand=True), film(61, 1, 30, cand=True), *short], used=spent)
    if got["opened"] != ["v61"]:
        out.append(f"  [새 영상이 먼저] 새 영상을 남기고 지난 영상을 열었습니다: {got['opened']}")
    # 구글이 붐빌 때 — 남은 한도로 다 볼 수 있으면 미루지 않는다. 모자라면 예비 모델이 볼 수 있는 데까지만 차례로 본다
    seven = {main: "xx.x.xx.x.x."}          # 열두 번 가운데 일곱 번 실패 — 세 번까지 시도하므로 한 편씩은 끝난다
    crowd = {"fail": seven, "used": {past: 500, **dict.fromkeys(spares, 20)}, "workers": 3}
    few = play([film(i, 5 + i, 95) for i in range(30)], **crowd)
    if few["left"]:
        out.append(f"  [붐비지만 조금 남음] 한도가 넉넉한데 미뤘습니다: 30편 중 {len(few['left'])}편 남음 · {few['order']['why']}")
    many = play([film(i, 5 + i // 2, 95) for i in range(200)], **crowd)
    if len(many["left"]) < 150 or "붐비는" not in many["log"]:
        out.append(f"  [붐비고 많이 남음] 한산할 때로 미뤄야 같은 한도로 더 많이 올립니다: 200편 중 {len(many['left'])}편 남음")
    lent = play([film(i, 5 + i // 2, 95) for i in range(200)], fail=seven, used={past: 500}, workers=3)
    if len(lent["opened"]) < len(many["opened"]) + 8:         # 두 모델의 이번 실행 몫(4번 + 5번)을 한 편씩 차례로 쓴다
        out.append(f"  [예비 모델] 주력 모델이 미루는 동안 맨 앞의 긴 영상은 예비 모델이 한 편씩 봐야 합니다: {len(lent['opened'])}편 / {len(many['opened'])}편")
    return out
