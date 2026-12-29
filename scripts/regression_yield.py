"""발행량 누수 방지 검사 — 멀쩡히 분석한 영상이 버려지거나, 볼 영상이 묻히는 일을 막는다.

2026-12-14~22 실행 로그를 집계해 찾은 것들이다. 영상 분석 116건 중 리포트가 된 것은 47건뿐이었다.
"""
from __future__ import annotations


def check_original_title_used() -> list[str]:
    """공식 API 의 원제목이 러너가 받아 온 번역 제목을 덮어써야 한다(44건이 이 때문에 버려졌다)."""
    import fetch_history
    import yt_meta
    out = []
    saved = (yt_meta.available, yt_meta.fetch, yt_meta.announce, set(fetch_history.SHORT_IDS))
    try:
        yt_meta.available = lambda: True
        yt_meta.announce = lambda: None
        asked: list[str] = []

        def fake(ids):
            asked.extend(ids)
            base = {"description": "설명", "published": "2026-12-20", "duration": 1200, "live": "none"}
            return {"KO": {**base, "title": "산타랠리 대신 설날랠리"}, "LIVE": {**base, "title": "라이브", "live": "live"},
                    "SHORT": {**base, "title": "짧은 것", "duration": 50}}
        yt_meta.fetch = fake
        cands = [{"video_id": "KO", "title": "New Year rally instead of Santa", "description": "x" * 400,
                  "published": "2026-12-20", "duration": 1200},
                 {"video_id": "LIVE", "title": "Live", "description": "", "published": ""},
                 {"video_id": "SHORT", "title": "s", "description": "", "published": ""},
                 {"video_id": "NOMETA", "title": "그대로", "description": "", "published": ""}]
        yt_meta.enrich(cands, 200)
        got = {c["video_id"]: c["title"] for c in cands}
        if "KO" not in asked:
            out.append("  [원제목] 설명글·길이가 다 있어도 제목 확인을 위해 조회해야 합니다")
        if got.get("KO") != "산타랠리 대신 설날랠리":
            out.append(f"  [원제목] 번역된 제목이 그대로 남았습니다: {got.get('KO')!r}")
        if "LIVE" in got:
            out.append("  [라이브] 방송 중인 영상은 열 수 없으므로 후보에서 빼야 합니다")
        if "SHORT" in got or "NOMETA" not in got:
            out.append(f"  [쇼츠·조회 실패] 쇼츠만 빠지고 나머지는 남아야 합니다: {sorted(got)}")
    finally:
        yt_meta.available, yt_meta.fetch, yt_meta.announce = saved[:3]
        fetch_history.SHORT_IDS.clear()
        fetch_history.SHORT_IDS.update(saved[3])
        yt_meta.LAST = "미실행"
    return out


def check_overlap_guard() -> list[str]:
    """겹침 검사 — 언어가 다르면 비교하지 않되, 같은 언어에서 엉뚱한 요약은 여전히 막는다."""
    import generate_report as g
    out = []

    def rejects(title, data, desc=""):
        try:
            g.verify_relevance(data, {"title": title, "description": desc}, "")
        except g.InsufficientContext:
            return True
        return False

    ko = {"title": "중국 공급과잉이 세계 무역을 흔드는 이유", "meta_description": "중국이 만들고 사지 않는 구조를 짚었습니다",
          "_transcript_source": "gemini-video"}
    if rejects("China Makes Everything and Buys Nothing", ko):
        out.append("  [영어 제목 → 한국어 요약] 겹치는 낱말이 없는 게 정상인데 버렸습니다")
    if not rejects("삼성전자 실적 발표와 반도체 업황 점검", {"title": "김치찌개 끓이는 법",
                   "meta_description": "묵은지로 맛을 냅니다", "_transcript_source": "video-description"}):
        out.append("  [한국어 제목과 무관한 요약] 막지 못했습니다")
    if rejects("삼성전자 실적 발표와 반도체 업황 점검", {"title": "메모리 가격이 되살아난 배경", "meta_description": "수요가 돌아왔습니다",
               "sections": [{"heading": "삼성전자 이익이 늘어난 까닭", "body": "…"}], "_transcript_source": "gemini-video"}):
        out.append("  [소제목에만 겹치는 말] 정상 요약을 버렸습니다")
    for src in ("", "gemini-transcript"):
        if not rejects("아무 제목", {"title": "", "meta_description": "", "_transcript_source": src}):
            out.append("  [빈 결과] 통과시키면 안 됩니다")
    if rejects('답답하던 삼전닉스 "연말에 강한 상승할 이유" | 문서진 시너지인사이트랩',
               {"title": "반도체 두 종목, 저평가를 벗어날까", "meta_description": "실적 전망에 비해 주가가 낮다는 분석입니다",
                "_transcript_source": "gemini-transcript"}):
        out.append("  [자막으로 확인된 글] 제목이 별명뿐이라 겹치는 말이 없을 수 있습니다 — 버리면 안 됩니다")
    return out


def check_index_guard_context() -> list[str]:
    """코스피 검사 — 과거 비교·전망치를 함께 말한 정상 리포트까지 버리지 않는다."""
    import generate_report as g
    ref = [{"title": f"코스피 {v}선", "summary": ""} for v in (4900, 5000, 5100)]
    base = {"_transcript_source": "gemini-video", "relation": "indirect"}

    def rejects(data, title="", description=""):
        try:
            g.verify_grounding({**base, **data}, {"title": title, "description": description}, "", reference=ref)
        except g.InsufficientContext:
            return True
        return False

    out = []
    if rejects({"title": "코스피 5,000선 공방", "sections": [{"body": "코스피 2,000 시절과 비교하면 두 배가 넘죠."}]}):
        out.append("  [과거 비교] 본문에서 현재 수준과 함께 언급한 옛 지수 때문에 버렸습니다")
    if not rejects({"title": "코스피 2,500선 위태", "sections": [{"body": "코스피 5,000선이 무너졌습니다."}]}):
        out.append("  [제목의 엉뚱한 지수] 막지 못했습니다")
    if rejects({"title": "2027년 유망 섹터 점검", "overview": {"key_figures": "코스피 사상 최고치 9,115포인트 기록 후 큰 변동성"}}):
        out.append("  [지난 고점] '사상 최고치'라고 밝힌 값 때문에 버렸습니다")
    if not rejects({"title": "증시 점검", "sections": [{"body": "코스피 2,500선에서 마감했습니다."}]}):
        out.append("  [본문에 엉뚱한 지수만 있음] 막지 못했습니다")
    # 영상이 제목·설명에서 말한 숫자는 지어낸 것이 아니다 — 같은 글이라도 영상이 말한 적 없으면 막고, 다른 숫자까지 봐주지 않는다
    ask, film = {"title": "코스피 9,300선을 되찾을 수 있을까", "summary": "코스피가 9,300을 다시 넘을지 짚었습니다."}, "코스피 다시 9,300 갈 수 있을까? 내년 1분기 ‘이 업종들’ 주목하세요"
    if rejects(ask, film) or rejects(ask, "연말 인터뷰", "코스피 9300 회복 조건") or rejects({"title": "증시 점검", "sections": [{"body": "코스피 9,300선 이야기입니다."}]}, film):
        out.append("  [영상이 말한 숫자] 제목·설명에 있는 지수 때문에 다 본 영상을 버렸습니다")
    if not rejects(ask, "내년 1분기 증시 이야기") or not rejects({"title": "코스피 2,500선 위태"}, film):
        out.append("  [영상이 말한 적 없는 숫자] 막지 못했습니다")
    return out


def check_json_salvage() -> list[str]:
    """영상을 다 보고 만든 JSON 을 군더더기 글자 하나 때문에 버리지 않는다."""
    import generate_report as g
    out = []
    for name, raw in (("뒤에 군말", '{"title": "가"}\n}'), ("코드펜스", '```json\n{"title": "가"}\n```'),
                      ("앞말", '결과입니다: {"title": "가"}'), ("남은 쉼표", '{"title": "가", "x": [1, 2,],}'),
                      ("목록으로 감쌈", '[{"title": "가"}]')):
        try:
            if g.parse_json(raw).get("title") != "가":
                out.append(f"  [{name}] 값을 잘못 읽었습니다")
        except Exception as exc:  # noqa: BLE001
            out.append(f"  [{name}] {exc.__class__.__name__} — 살릴 수 있는 응답을 버렸습니다")
    try:
        g.parse_json("죄송합니다")
        out.append("  [JSON 아님] 조용히 통과했습니다")
    except ValueError:
        pass
    return out


def check_judge_version() -> list[str]:
    """판정 규칙을 고치면 옛 규칙의 '재시도 가능' 기록은 기한을 기다리지 않고 풀리고, 영구 판정은 그대로다."""
    from datetime import date
    import seen_store as ss
    out = []
    today = date.today().isoformat()
    store = {"OLDWEAK": {"reason": ss.REASON_IRRELEVANT_WEAK, "date": today},
             "OLDCTX": {"reason": ss.REASON_NO_CONTEXT, "date": today},
             "PERM": {"reason": ss.REASON_IRRELEVANT, "date": "2026-08-01"},
             "SHORT": {"reason": ss.REASON_SHORTS, "date": "2026-08-01"}}
    ss.record(store, "NEW", ss.REASON_NO_CONTEXT, "t")
    if ss.blocked_ids(store) != {"PERM", "SHORT", "NEW"}:
        out.append(f"  [규칙 버전] 막힌 목록이 다릅니다: {sorted(ss.blocked_ids(store))}")
    # 같은 이유로 거듭 실패하면 빈 날 메우기에서도 그만 두드린다
    for _ in range(ss.MAX_EARLY_TRIES):
        ss.record(store, "NEW", ss.REASON_NO_CONTEXT, "t")
    came = dict.fromkeys(("NEW", "OFF"), today)
    if ss.thaw(store, {"NEW"}, 9, {today}, came):
        out.append("  [거듭 실패] 열리지 않는 영상을 매 실행 다시 두드립니다")
    ss.record(store, "OFF", ss.REASON_OFFTOPIC, "김치찌개")
    if ss.thaw(store, {"OFF"}, 9, {today}, came):
        out.append("  [제목 선별] 명백히 무관한 영상으로 빈 날을 메우려 합니다")
    return out


def check_triage() -> list[str]:
    """선별기 — 한 번에 묶어 묻고, 응답이 조금 어긋나도 건지며, 실패하면 점수 없이 진행한다."""
    import generate_report as g
    import triage as t
    out = []
    if t.parse('```json\n{"1": 2, "2": 0, 3: "3", "9": 1, "4": 7}\n```', 4) != {1: 2, 2: 0, 3: 3}:
        out.append(f"  [선별 응답] 잘못 읽었습니다: {t.parse('{}', 1)}")
    cands = [{"video_id": f"v{i}", "channel": "삼프로TV", "title": f"제목{i}",
              "description": "구독과 좋아요 부탁드립니다"} for i in range(t.CHUNK + 3)]
    saved = (g._generate, g._get_client, g._resolve_model, t.LAST)
    past, calls, asked = g.past_model, [], []
    try:
        g._get_client = lambda: None
        g._resolve_model = lambda c: "m"
        g._generate = lambda c, m, ty, p, max_retries=6: calls.append(p) or asked.append(m) or g._TextResp('{"1": 3, "2": 0}')
        g.past_model = lambda: ""
        got = t.rank(cands)
        if len(calls) != 2 or got.get("v0") != 3 or got.get("v1") != 0 or got.get(f"v{t.CHUNK}") != 3:
            out.append(f"  [선별] {t.CHUNK}건씩 묶어 불러야 합니다: 호출 {len(calls)}회 {got}")
        if "구독" in calls[0].split("--- 목록 ---")[1]:
            out.append("  [선별] 홍보 문구까지 보내 토큰을 씁니다")

        g.past_model = lambda: "따로"
        t.rank(cands[:2])
        if asked[0] != "m" or asked[-1] != "따로":
            out.append(f"  [선별 모델] 한도가 따로인 모델에게 먼저 묻고, 없으면 주력 모델이 받아야 합니다: {asked}")

        def boom(*a, **k):
            raise RuntimeError("x")
        g._generate = boom
        if t.rank(cands[:3]) != {}:
            out.append("  [선별 실패] 빈 결과를 돌려줘야 합니다")
    finally:
        g._generate, g._get_client, g._resolve_model, t.LAST = saved
        g.past_model = past
    return out


def check_candidate_selection() -> list[str]:
    """이미 본 영상이 '미매치 상한' 자리를 차지하지 않고, 점수가 높은 묶음부터 처리한다."""
    import run_pipeline as R
    out = []
    cap = R.NO_KEYWORD_PER_RUN
    many = [{"video_id": f"M{i:03}", "channel": "A", "title": f"잡담 {i}", "description": "",
             "published": f"2026-08-{28 - i // 10:02}"} for i in range(cap + 30)]
    seen = {f"M{i:03}" for i in range(cap)}          # 가장 최신 것들은 전부 이미 봤다
    got = R._regate(list(many), "2026-08-01", skip=seen)
    if len(got) != 30 or any(c["video_id"] in seen for c in got):
        out.append(f"  [미매치 상한] 처음 보는 30건이 나와야 하는데 {len(got)}건입니다")
    fresh = [{"video_id": v, "channel": "A", "description": "", "published": d}
             for v, d in (("unk", "2026-12-20"), ("eco", "2026-12-19"), ("bat", "2026-12-18"), ("gap", "2026-12-17"))]
    order = [c["video_id"] for c in R.order_candidates(
        fresh, float("inf"), lambda v: False, empty_dates={"2026-12-17"}, scores={"eco": 2, "bat": 3, "gap": 2})]
    if order != ["bat", "gap", "eco", "unk"]:
        out.append(f"  [점수 순서] 배터리 → 빈 날 경제 → 경제 → 모름 순이어야 합니다: {order}")
    capped, n = R.order_candidates(fresh, 2, lambda v: v == "eco", report=True, scores={"eco": 2, "bat": 3})
    if [c["video_id"] for c in capped] != ["bat", "eco"] or n[0] != 1:
        out.append(f"  [점수 순서·상한] {[c['video_id'] for c in capped]} {n}")
    return out


def check_open_ahead() -> list[str]:
    """여러 편을 함께 열기 — 동시 수를 지키고, 예외를 그 영상 자리로 돌려주고, 상한·시간에 멈춘다."""
    import threading
    import time
    from collections import deque
    import run_pipeline as R
    out = []
    lock, now, peak = threading.Lock(), [0], [0]

    def look(meta):
        with lock:
            now[0] += 1
            peak[0] = max(peak[0], now[0])
        time.sleep(0.01)
        with lock:
            now[0] -= 1
        if meta["video_id"] == "V3":
            raise ValueError("이 영상만 실패")
        return meta["video_id"]
    metas = [{"video_id": f"V{i}"} for i in range(9)]

    def run(**kw):
        stop: dict = {}
        args = dict(can_open=lambda: True, has_text=lambda v: v == "V5", time_left=lambda: True, workers=3)
        got = {}
        for meta, looked in R.open_ahead(deque(metas), look, stop=stop, **{**args, **kw}):
            try:
                got[meta["video_id"]] = looked() if looked else "자막"
            except ValueError:
                got[meta["video_id"]] = "실패"
        return got, stop.get("why")
    got, why = run()
    if got != {**{f"V{i}": f"V{i}" for i in range(9)}, "V3": "실패", "V5": "자막"} or why:
        out.append(f"  [함께 열기] 결과가 어긋났습니다: {got} {why}")
    if not 2 <= peak[0] <= 3:
        out.append(f"  [함께 열기] 동시에 3편까지여야 하는데 {peak[0]}편이었습니다")
    n = [0]

    def two():
        n[0] += 1
        return n[0] <= 2
    got, why = run(can_open=two)
    if why != "더 열 수 없음" or set(got) != {"V0", "V1", "V5"}:
        out.append(f"  [상한] 두 편만 열고 집 PC 자막은 이어 가야 합니다: {sorted(got)} {why}")
    # 과부하로 막혔다가 쉬고 나면 끝까지 간다
    busy, rests = [True], []

    def rest():
        rests.append(1)
        busy[0] = False
        return True
    got, why = run(can_open=lambda: not busy[0], rest=rest)
    if len(got) != 9 or why or len(rests) != 1:
        out.append(f"  [쉬었다 이어 가기] 한 번 쉬고 끝까지 가야 합니다: {len(got)}건 {why} 쉼 {len(rests)}번")
    got, why = run(time_left=lambda: False)
    if "시간 상한" not in str(why) or got:
        out.append(f"  [시간] 더 열지 않아야 합니다: {got} {why}")
    return out


def check_recent_first() -> list[str]:
    """요청 한도가 빠듯해도 오늘 방송이 지난주 영상에 밀리지 않는다 — 최신 날짜부터, 같은 날이면 배터리 → 경제."""
    import run_pipeline as R
    cand = [{"video_id": v, "channel": "C", "published": p, "description": "", "duration": 600}
            for v, p in (("지난주경제", "2026-12-15"), ("오늘경제", "2026-12-23T01:00:00Z"), ("오늘시황", "2026-12-23"), ("어제직접", "2026-12-22"), ("지난주시황", "2026-12-16"),
                         ("지난주직접", "2026-12-15"), ("여름직접", "2026-07-15"), ("빈날", "2026-12-19"), ("날짜모름", ""))]
    scores = {"오늘경제": 2, "오늘시황": 1, "어제직접": 3, "지난주직접": 3, "지난주경제": 2, "지난주시황": 1, "여름직접": 3, "빈날": 2, "날짜모름": 3}
    want = ["오늘경제", "오늘시황", "어제직접", "빈날", "지난주시황", "지난주직접", "지난주경제", "여름직접", "날짜모름"]
    got, n = R.order_candidates(cand, float("inf"), lambda v: False, scores=scores, since="2026-12-21", report=True, empty_dates={"2026-12-19"})
    if (order := [c["video_id"] for c in got]) != want or n != (0, 0, 8, 1):
        return [f"  [최신 먼저] 새 영상 → 빈 날 → 지난 영상, 셋 다 최신 날짜부터여야 합니다: {order} {n}"]
    if [c["video_id"] for c in R.order_candidates(cand, 2, lambda v: False, scores=scores, since="2026-12-21")] != want[:1] + ["오늘시황"]:
        return ["  [최신 먼저] 상한을 지켜야 합니다"]
    if R.NEW_DAYS != __import__("telegram_notify").ALERT_DAYS:
        return ["  [새 영상] 먼저 보는 날수와 텔레그램이 알리는 날수가 다릅니다"]
    return []


def check_alert_recency() -> list[str]:
    """밀린 영상을 정리한 글은 텔레그램에 '새 소식'으로 울리지 않는다."""
    from datetime import date
    import telegram_notify as tg
    rows = [{"id": "new", "date": "2026-12-21"}, {"id": "old", "date": "2026-11-30"}, {"id": "nodate"}]
    got = [r["id"] for r in tg.recent_only(rows, today=date(2026, 12, 22))]
    return [] if got == ["new", "nodate"] else [f"  [알림 기한] 오래된 영상이 알림에 섞였습니다: {got}"]


def check_transcript_evidence() -> list[str]:
    """자막 레이어 — 마지막 시각이 영상 길이와 맞아야만 '봤다'고 친다(제목만 보고 지어낸 결과 차단)."""
    import re
    import generate_report as g
    out = []
    for ev, dur, want in (({"last_time": "0:58:12"}, 3500, True), ({"last_time": "58:12"}, 3500, True),
                          ({"last_time": "10:00"}, 3500, False), ({"last_time": ""}, 3500, False), (None, 3500, False),
                          ({"last_time": "1:23:10"}, 5000, True), ({"last_time": "02:10"}, None, True),
                          ({"last_time": "없음"}, None, False), ("17:01", 1034, True),
                          # 분 3자리 표기와, 그것을 시:분:초로 잘못 묶은 표기(2026-12-22 실측)
                          ({"last_time": "037:00"}, 2225, True), ({"last_time": "01:04:51"}, 651, True),
                          ({"last_time": "12:00"}, 300, False),
                          ({"last_times": ["05:49", "05:50", "015:51"]}, 955, True), ({"last_times": []}, 955, False),
                          ({"last_times": ["3:19", "3:20", "3:21"]}, 2080, False),
                          # 254:50 을 02:54:50 으로 묶어 적은 네 시간 방송, 자막이 83%까지만 실린 여섯 시간 방송
                          ({"last_times": ["02:54:31", "02:54:40", "02:54:50"]}, 15362, True),
                          ({"last_times": ["311:00", "311:11", "311:21"]}, 22351, True),
                          ({"last_times": ["1:12:30"]}, 22351, False), ({"last_times": ["55:00"]}, 4400, False),
                          # 끝 줄을 통째로 베낀 것(2026-12-29) — 72분 방송의 끝은 '71:51' 이다. 시·분으로 바꾸다 틀린 '1:21:51' 은 여전히 믿지 않는다
                          ({"last_lines": ["71:40 안전 뭐 이런 거 너무 신경 쓰지 마세요", "71:51 자 오늘 여기까지 듣겠습니다 코스피가 7,선으로"]}, 4339, True),
                          ({"last_lines": ["072:01.4 네 여기까지 듣도록 하겠습니다", "072:11.0"]}, 4328, True), ({"last_lines": ["[71:51] 고맙습니다"]}, 4339, True),
                          ({"last_lines": ["01:21:40 고맙습니다", "01:21:51 네"]}, 4339, False),
                          # 줄에서 시각을 빼먹었으면 따로 적은 시각을 본다
                          ({"last_lines": ["7,선으로 그래도 마무리가", "두 분 고맙습니다 감사합니다"], "last_times": ["71:51", "72:01"]}, 4339, True),
                          ({"last_lines": ["두 분 고맙습니다 감사합니다"], "last_times": ["01:21:51"]}, 4339, False), ({"last_lines": ["56:50 음."], "last_times": ["72:01"]}, 4335, False),
                          # 시각 없는 자막 — 말 속의 숫자나 시각을 끝 시각으로 읽지 않는다
                          ({"last_lines": ["네 감사합니다", "코스피는 7,220선에서 마쳤습니다", "내일 뵙겠습니다"]}, 4339, False), ({"last_lines": ["거래대금은 12,345.6억 원이었습니다"]}, 7425, False), ({"last_lines": []}, 4339, False),
                          ({"last_lines": ["확인 불가", "N/A"]}, 4339, False),
                          ({"last_lines": ["금방 돌아올게요 고맙습니다"], "last_times": ["987:00", "987:05", "987:10"]}, 4421, False)):
        if g.transcript_seen({"evidence": ev}, dur) is not want:
            out.append(f"  [자막 확인] {ev} · 길이 {dur} → {want} 여야 합니다")
    # 시각 없는 자막을 받은 모델은 지시문의 예시를 베낀다 — 예시의 시각이 진짜 영상 길이와 맞으면 안 본 글이 통과한다
    if (near := [t for x in re.findall(r"\d+:\d\d", g.TRANSCRIPT_RULES) for t in g._clocks(x) if t < 14 * 3600]):
        out.append(f"  [지시문의 예시] 어떤 영상과도 맞지 않는 시각이어야 합니다: {near}")
    if g.TRANSCRIPT_RULES.find('"last_lines"') not in range(g.TRANSCRIPT_RULES.find('"last_times"')) or not re.findall(r"'(\d+:\d\d [^']+)'", g.TRANSCRIPT_RULES):
        out.append("  [지시문] 끝 시각만 옮기게 하면 시·분으로 바꾸다 틀립니다 — 끝 줄을 통째로 베끼게 하고, 예시를 보여야 합니다")
    if "길이" in g.TRANSCRIPT_RULES:
        out.append("  [자막 확인] 프롬프트에 영상 길이를 적으면 확인이 무의미해집니다")
    return out


def _limits(g, requests: dict | None = None, minutes: float = 0.0, missed: int = 0) -> None:
    """요청 한도·과부하 상태를 새 실행처럼 비운다 — 저장소에 있는 오늘 사용량에 검사가 흔들리지 않게."""
    import video_budget as vb
    g._video_used = g._video_fails = g._pauses = 0
    g._window = 10
    for box in (g._sent, g._share, g._recent, g._crowd, g._past_tries, g._MODEL_SPENT):
        box.clear()
    g._day_budget = {"date": vb._today(), "minutes": minutes, "count": 0, "transcripts": 0, "requests": dict(requests or {}),
                     "no_text": {"V": missed} if missed else {}}


def _keep_limits(g):
    """지금 상태를 떠 두고, 되돌리는 함수를 준다."""
    names = ("_video_used", "_video_fails", "_pauses", "_window", "_day_budget", "DEADLINE", "PAUSE_SEC", "_usage", "_MODEL",
             "_CLIENT", "_last_call_at")
    kept = {n: getattr(g, n) for n in names}
    boxes = [(b, b.copy()) for b in (g._sent, g._share, g._recent, g._crowd, g._past_tries, g._MODEL_SPENT, g._MODEL_BLOCKED)]
    g._usage = dict(g._usage)

    def back() -> None:
        for n, v in kept.items():
            setattr(g, n, v)
        for box, old in boxes:
            box.clear()
            (box.extend if hasattr(box, "extend") else box.update)(old)
    return back


def check_look_at_video_flow() -> list[str]:
    """영상을 여는 순서와, 못 본 것을 '무관'·'근거부족'으로 남기지 않는 것."""
    import tempfile
    from datetime import date
    from pathlib import Path
    import generate_report as g
    import video_budget as vb
    out: list[str] = []
    meta = {"video_id": "V", "title": "t", "channel": "c", "description": "", "duration": 1000}
    names = ("analyze_video_direct", "analyze", "VIDEO_LAYER", "_tail", "spare_model", "spare_soon")
    saved = {n: getattr(g, n) for n in names}
    back = _keep_limits(g)
    calls: list[str] = []
    notes: list = []
    kinds: list = []            # 못 보았다고 할 때 붙인 까닭의 이름
    tails: list = []            # 끝 줄만 따로 물었을 때의 답 — (자막이 끝까지 있는가, 앞서 쓴 글이 그 자막을 보고 쓴 것인가)

    def run(answers, **m):
        calls.clear()
        notes.clear()
        force = m.pop("force", False)
        tails[:] = m.pop("tail", [(False, False)])
        spare = m.pop("spare", "")              # 지금 맡길 예비 모델 — 비었으면 예비 모델의 몫이 끝난 날
        g.spare_model, g.spare_soon = (lambda: "" if spare == "일하는 중" else spare), (lambda: spare == "일하는 중")
        _limits(g, m.pop("requests", None), m.pop("minutes", 0.0), m.pop("missed", 0))

        def tail(meta_, copied, force):
            calls.append("tail")
            a = tails[min(calls.count("tail"), len(tails)) - 1]
            if isinstance(a, Exception):
                raise a
            return a
        g._tail = tail

        def fake(meta_, force=False, scope="battery", layer="av", note=""):
            calls.append(layer)
            notes.append(note)
            a = answers[layer]
            if isinstance(a, list):         # 물을 때마다 다른 답
                a = a[min(calls.count(layer), len(a)) - 1]
            if isinstance(a, Exception):
                raise a
            return dict(a, _transcript_source="gemini-transcript" if layer == "transcript" else "gemini-video")
        g.analyze_video_direct = fake
        try:
            return g.look_at_video({**meta, **m}, force=force)
        except g.NotAttempted as exc:
            kinds.append(exc.kind)
            return "이번에 다시" if m.get("again") and isinstance(exc, g.TryAgain) else "보류"
        except g.InsufficientContext as exc:
            kinds.append(exc.kind)
            return "근거부족"

    good = {"relevant": True, "evidence": {"last_times": ["16:30", "16:33", "16:35"]}}
    blind = {"relevant": True, "evidence": {"last_times": []}}
    wrong = {"relevant": True, "evidence": {"last_times": ["3:19", "3:20", "3:21"]}}
    try:
        g.VIDEO_LAYER = "transcript"
        g.analyze = lambda *a, **k: calls.append("desc") or {"relevant": False}
        r = run({"transcript": good, "av": good})
        if calls != ["transcript"] or not isinstance(r, dict) or "evidence" in r:
            out.append(f"  [자막 확인됨] 자막 한 번으로 끝나고 확인용 필드는 지워져야 합니다: {calls} {r}")
        r = run({"transcript": blind, "av": good})
        if calls != ["transcript", "tail", "av"] or r.get("_transcript_source") != "gemini-video":
            out.append(f"  [자막 없음] 지어낸 결과를 버리고 화면·음성으로 넘어가야 합니다: {calls}")
        r = run({"transcript": wrong, "av": good})
        if calls != ["transcript", "tail", "av"] or r.get("_transcript_source") != "gemini-video":
            out.append(f"  [시각이 어긋남] 끝 줄만 따로 묻고, 그래도 아니면 화면·음성으로 넘어가야 합니다: {calls}")
        # 2026-12-29: 자막을 끝까지 보고 쓴 글인데 끝 줄을 잘못 베꼈다고 버려 왔다(실행 76번에서 245번)
        r = run({"transcript": wrong, "av": good}, tail=[(True, True)])
        if calls != ["transcript", "tail"] or not isinstance(r, dict) or r.get("_transcript_source") != "gemini-transcript" or "evidence" in r or g._day_budget["no_text"]:
            out.append(f"  [끝 줄만 잘못 베낌] 자막을 보고 쓴 글이면 버리지 말아야 합니다: {calls} {r}")
        r = run({"transcript": [wrong, good], "av": good}, tail=[(True, False)])
        if calls != ["transcript", "tail", "transcript"] or not isinstance(r, dict):
            out.append(f"  [자막은 있는데 보고 썼는지 모름] 글을 한 번 더 받아야 합니다: {calls} {r}")
        r = run({"transcript": wrong, "av": good}, tail=[(True, False)])
        if calls != ["transcript", "tail", "transcript", "tail", "av"] or r.get("_transcript_source") != "gemini-video":
            out.append(f"  [두 번 다 보고 썼는지 모름] 그 글은 버려야 합니다: {calls}")
        # 지난 영상은 급하지 않다 — 자막이 있으면 화면·음성 분을 쓰지 않고 다음에 다시 묻는다. 두 번째에도 안 되면 그때 화면·음성으로
        if run({"transcript": wrong, "av": good}, tail=[(True, False)], late=True) != "보류" or "av" in calls or g._day_budget["no_text"] != {"V": 1}:
            out.append(f"  [지난 영상 · 자막은 있음] 화면·음성으로 가지 말고 다음에 다시 물어야 합니다: {calls}")
        r = run({"transcript": wrong, "av": good}, tail=[(True, False)], late=True, missed=vb.NO_TEXT_MAX - 1)
        if calls[-1] != "av" or not isinstance(r, dict):
            out.append(f"  [지난 영상 · 두 번째에도 안 됨] 화면·음성으로 봐야 합니다: {calls} {r}")
        r = run({"transcript": wrong, "av": good}, tail=[(False, False)], late=True)
        if calls != ["transcript", "tail", "av"] or not isinstance(r, dict):
            out.append(f"  [지난 영상 · 자막이 없음] 화면·음성으로 봐야 합니다: {calls} {r}")
        # 주력 모델이 놓친 영상은 화면·음성으로 가기 전에, 자막을 끝까지 읽어 내는 예비 모델이 같은 실행에서 다시 본다
        for what, how, want in (("예비 모델이 있음", {"spare": "예비"}, "이번에 다시"), ("예비 모델이 다른 영상을 보는 중", {"spare": "일하는 중"}, "이번에 다시"),
                                ("새 영상도 같음", {"spare": "예비", "late": False}, "이번에 다시"), ("긴 방송도 같음", {"spare": "예비", "duration": 18561, "published": "2026-10-01"}, "이번에 다시"),
                                ("예비 모델도 어긋났던 영상", {"spare": "예비", "alone": True}, "gemini-video")):
            kinds.clear()
            r = run({"transcript": wrong, "av": good}, again=True, **how)
            if (r.get("_transcript_source") if isinstance(r, dict) else r) != want or (want == "이번에 다시" and (kinds != ["unsure"] or "av" in calls)):
                out.append(f"  [주력 모델이 놓친 영상 · {what}] {want} 여야 합니다: {r} {kinds} {calls}")
        if run({"transcript": blind, "av": good}, spare="예비", again=True) == "이번에 다시" or calls[-1] != "av":
            out.append(f"  [자막이 정말 없는 영상] 예비 모델의 몫을 쓰지 말고 화면·음성으로 봐야 합니다: {calls}")
        far = {"relevant": False, "evidence": {"last_lines": [], "last_times": []}}
        r = run({"transcript": far, "av": good}, tail=[(True, False)])
        if calls != ["transcript", "tail", "transcript"] or not isinstance(r, dict) or r.get("relevant") is not False:
            out.append(f"  [관련 없는 영상] 자막이 끝까지 있고 두 번 다 관련 없다고 하면 받아들여야 합니다 — 끝 줄을 안 적었다고 화면·음성으로 다시 보지 않습니다: {calls} {r}")
        r = run({"transcript": far, "av": good})
        if calls != ["transcript", "tail", "av"]:
            out.append(f"  [자막 없이 '관련 없음'] 자막이 없으면 그 판정을 믿지 말아야 합니다: {calls}")
        r = run({"transcript": [far, good], "av": good}, tail=[(True, False)])
        if calls != ["transcript", "tail", "transcript"] or not isinstance(r, dict) or not r["relevant"]:
            out.append(f"  [처음에만 '관련 없음'] 다시 본 답을 따라야 합니다: {calls} {r}")
        if run({"transcript": [far, blind], "av": good}, tail=[(True, False)]) == "보류" or calls[-1] != "av":
            out.append(f"  [끝 줄 없이 쓴 글] 관련 있다고 쓴 글은 끝 줄 없이 받아들이면 안 됩니다: {calls}")
        if run({"transcript": wrong, "av": good}, tail=[RuntimeError("503 UNAVAILABLE")]) != "보류" or "av" in calls:
            out.append(f"  [끝 줄을 묻다 과부하] 판정 없이 보류여야 합니다: {calls}")
        r = run({"transcript": wrong, "av": good}, tail=[g.VideoQuotaExhausted("x")], force=True)
        if calls != ["transcript", "tail", "av"] or not isinstance(r, dict):
            out.append(f"  [직접 넣은 URL · 끝 줄을 묻다 한도 끝] 화면·음성으로라도 봐야 합니다: {calls}")
        if run({"transcript": blind, "av": good}, minutes=9999.0) != "보류" or calls != ["transcript", "tail"]:
            out.append(f"  [자막 없음 + 예산 없음] 판정을 남기지 말고 보류여야 합니다: {calls}")
        if run({"transcript": RuntimeError("503 UNAVAILABLE"), "av": good}) != "보류":
            out.append("  [서버 과부하] 근거부족으로 남기면 7일 동안 묻힙니다 — 보류여야 합니다")
        if run({"transcript": ValueError("Expecting ',' delimiter"), "av": good}) != "보류":
            out.append("  [응답 형식 깨짐] 영상 탓이 아닌데 근거부족으로 남겼습니다")
        if run({"transcript": g.VideoQuotaExhausted("x"), "av": good}) != "보류" or calls != ["transcript"]:
            out.append(f"  [하루 한도] 판정을 남기지 말고 보류여야 합니다: {calls}")
        r = run({"transcript": g.VideoQuotaExhausted("x"), "av": good}, force=True)
        if calls != ["transcript", "av"] or not isinstance(r, dict):
            out.append(f"  [직접 넣은 URL] 자막 한도가 끝나도 화면·음성으로라도 봐야 합니다: {calls}")
        spent = {m: 9999 for m in g.TRANSCRIPT_MODELS}
        if run({"transcript": good, "av": good}, requests=spent) != "보류" or calls:
            out.append(f"  [오늘 요청 소진] 열지 않고 다음 실행으로 넘겨야 합니다: {calls}")
        r = run({"transcript": RuntimeError("400 transcript not available"), "av": good})
        if calls != ["transcript", "av"] or not isinstance(r, dict):
            out.append(f"  [자막 레이어만 안 되는 영상] 화면·음성으로 봐야 합니다: {calls}")
        r = run({"transcript": RuntimeError("403 PERMISSION_DENIED. The caller does not have permission"), "av": good})
        if r != "근거부족" or "av" in calls:
            out.append(f"  [회원 전용 영상] 화면·음성으로도 안 열립니다 — 매 실행 두드리지 말고 근거부족이어야 합니다: {r} {calls}")
        # 방금 끝난 생방송은 몇 분 뒤에 열리기도 한다(2026-12-29 손경제 LIVE) — 이틀 뒤로 미루지 않는다
        shut = RuntimeError("403 PERMISSION_DENIED. The caller does not have permission")
        for day, want in ((date.today().isoformat(), "보류"), ("2026-10-01T00:00:00Z", "근거부족")):
            kinds.clear()
            if run({"transcript": shut, "av": good}, published=day) != want or kinds != ["shut"] or "av" in calls:
                out.append(f"  [열리지 않는 영상 · {day}] {want} 이어야 합니다: {kinds} {calls}")
        off = {**good, "summary": "삼성전자가 텍사스에 100억 달러(약 136조 원)를 투자합니다"}
        fixed = {**good, "summary": "삼성전자가 텍사스에 1,000억 달러(약 136조 원)를 투자합니다"}
        r = run({"transcript": [off, fixed], "av": good})
        if not isinstance(r, dict) or "1,000억" not in r["summary"] or notes[0] or "100억 달러(약 136조 원)" not in notes[-1]:
            out.append(f"  [환산이 안 맞는 금액] 무엇이 이상한지 알려 주고 다시 물어야 합니다: {r} {notes}")
        if run({"transcript": off, "av": good}) != "보류" or calls != ["transcript", "transcript"]:
            out.append(f"  [환산이 끝내 안 맞음] 틀린 수치를 올리면 안 됩니다: {calls}")
        leap = {**good, "summary": "매출액이 1억 원에서 1,500억 원으로 늘었습니다"}
        r = run({"transcript": [leap, {**good, "summary": "매출액이 1,000억 원에서 1,500억 원으로 늘었습니다"}], "av": good})
        if not isinstance(r, dict) or "1,000억 원에서" not in r["summary"] or "1억 원에서 1,500억 원" not in notes[-1]:
            out.append(f"  [백 배 뛴 금액] 000 이 빠진 것인지 다시 물어야 합니다: {r} {notes}")
        r = run({"transcript": leap, "av": good})
        if not isinstance(r, dict) or calls != ["transcript", "transcript"]:
            out.append(f"  [정말 백 배 뛴 금액] 다시 봐도 같으면 받아들여야 합니다: {r} {calls}")
        bad = RuntimeError("400 no supported video format")
        if run({"transcript": bad, "av": bad}) != "근거부족":
            out.append("  [열 수 없는 영상] 근거부족이어야 합니다")
        if "desc" in calls:
            out.append("  [열 수 없는 영상] 설명글이 빈약하면 글을 쓰게 하지 않아야 합니다")
        # 자막이 확인되지 않은 영상을 실행마다 다시 두드리지 않는다(2026-12-24: 같은 영상 하나가 요청 아홉 번을 버렸다)
        run({"transcript": blind, "av": good})
        if g._day_budget["no_text"] != {"V": 1}:
            out.append(f"  [자막 기록] 확인하지 못한 것을 적어 두어야 다음 실행이 압니다: {g._day_budget['no_text']}")
        r = run({"transcript": good, "av": good}, missed=vb.NO_TEXT_MAX)
        if calls != ["av"] or not isinstance(r, dict):
            out.append(f"  [오늘 여러 번 확인 못 함] 자막은 건너뛰고 화면·음성으로 봐야 합니다: {calls} {r}")
        if run({"transcript": good, "av": good}, missed=vb.NO_TEXT_MAX, minutes=9999.0) != "보류" or calls:
            out.append(f"  [오늘 여러 번 확인 못 함 + 예산 없음] 요청을 쓰지 말고 보류여야 합니다: {calls}")
        # 화면·음성 분도 새 영상이 먼저다(2026-12-25: 새벽에 지난 영상 일곱 편이 351분을 써서 낮의 새 영상 몫이 남지 않았다)
        come, last = vb.still_to_come, {"missed": vb.NO_TEXT_MAX, "minutes": vb.DAILY_MINUTES - 100}
        try:
            vb.still_to_come = lambda now=None: 0.5         # 새 영상 절반이 아직 안 올라온 새벽 — 남은 100분 중 90분은 새 영상 몫이다
            if run({"transcript": good, "av": good}, late=True, **last) != "보류" or calls:
                out.append(f"  [지난 영상의 화면·음성] 새 영상 몫을 남겨야 합니다: {calls}")
            if not isinstance(run({"transcript": good, "av": good}, late=False, **last), dict) or calls != ["av"]:
                out.append(f"  [새 영상의 화면·음성] 남은 분이 있으면 바로 봐야 합니다: {calls}")
            vb.still_to_come = lambda now=None: 0.0         # 초기화 직전 — 남긴 분은 사라진다
            if not isinstance(run({"transcript": good, "av": good}, late=True, **last), dict) or calls != ["av"]:
                out.append(f"  [남은 화면·음성] 새 영상이 더 오지 않으면 지난 영상이 써야 합니다: {calls}")
        finally:
            vb.still_to_come = come
        # 긴 방송 하나가 화면·음성 하루치를 다 쓰지 않는다
        tape = {"duration": 5 * 3600, "published": "2026-10-01"}
        if run({"transcript": blind, "av": good}, **tape) != "보류" or calls != ["transcript", "tail"]:
            out.append(f"  [긴 방송] 화면·음성으로 열지 말고 보류여야 합니다: {calls}")
        if run({"transcript": blind, "av": good}, missed=vb.NO_TEXT_MAX - 1, **tape) != "근거부족" or "av" in calls:
            out.append(f"  [긴 방송 + 끝내 확인 못 함] 근거부족으로 남겨 며칠 쉬어야 합니다: {calls}")
        # 까닭도 사실대로 — 자막이 읽히지 않는 것과, 자막은 있는데 확인만 안 된 것은 다르다. 이번에 묻지 않았으면 앞서 적은 까닭을 그대로 둔다
        for what, how, want in (("자막이 읽히지 않는 긴 방송", {"tail": [(False, False)], **tape}, "long"), ("자막은 있는 긴 방송", {"tail": [(True, False)], **tape}, "unsure"),
                                ("자막은 있는 긴 방송 · 거듭 안 됨", {"tail": [(True, False)], "missed": vb.NO_TEXT_MAX - 1, **tape}, "unsure"),
                                ("이번에 묻지 않은 긴 방송", {"missed": vb.NO_TEXT_MAX, **tape}, ""), ("자막은 있는 지난 영상", {"tail": [(True, False)], "late": True}, "unsure"),
                                ("자막이 없고 화면·음성 분도 끝남", {"minutes": 9999.0}, "av")):
            kinds.clear()
            run({"transcript": wrong, "av": good}, **how)
            if kinds != [want]:
                out.append(f"  [까닭 · {what}] '{want}' 여야 합니다: {kinds} {calls}")
        today = {**tape, "published": date.today().isoformat()}
        if run({"transcript": good, "av": good}, missed=vb.NO_TEXT_MAX, **today) != "보류" or calls:
            out.append(f"  [오늘 올라온 긴 방송] 자막이 늦게 열릴 수 있으니 판정 없이 보류여야 합니다: {calls}")
        if not isinstance(run({"transcript": blind, "av": good}, force=True, missed=9, **tape), dict) or calls != ["transcript", "tail", "av"]:
            out.append(f"  [직접 넣은 긴 영상] 사용자가 부탁한 것은 끝까지 봐야 합니다: {calls}")
        with tempfile.TemporaryDirectory() as tmp:
            kept = vb.BUDGET_JSON, vb.DATA_DIR
            vb.BUDGET_JSON, vb.DATA_DIR = Path(tmp) / "b.json", Path(tmp)
            try:
                vb.save({"date": vb._today(), "minutes": 1.0, "count": 1, "requests": {"m": 3}, "no_text": {"V": 2}})
                again = vb.load()
            finally:
                vb.BUDGET_JSON, vb.DATA_DIR = kept
        if vb.no_text(again, "V") != 2 or again["requests"] != {"m": 3}:
            out.append(f"  [자막 기록] 다음 실행으로 이어지지 않습니다: {again}")
        # 자막 레이어는 분 예산을 쓰지 않는다
        st = {"date": vb._today(), "minutes": 0.0, "count": 0}
        vb.charge(st, 58.0, layer="transcript")
        if st["minutes"] or st.get("transcripts") != 1:
            out.append(f"  [예산] 자막 레이어가 분 예산을 깎습니다: {st}")
    finally:
        for n, v in saved.items():
            setattr(g, n, v)
        back()
    return out


def check_tail_question() -> list[str]:
    """끝 줄만 따로 묻기 — 자막을 정말 보고 쓴 글만 통과시키고, 보고 쓴 글은 버리지 않는다. 자막 없이 지어낸 줄이나 알려 준 첫머리를 되돌려 주는 답에 속지 않는다."""
    import json
    import re
    from types import SimpleNamespace
    import generate_report as g
    out: list[str] = []
    talk = ["네 여러분 안녕하세요 11월 10일 화요일입니다", "코스피는 지금 4.36% 오른 5,237선입니다", "오늘 고점이 5,300선을 딱 찍었었거든요", "에코프로비엠은 유럽 시장에서 뭔가가 좋아져야 되는데",
            "그런 걸 수도 있는데 어제 먹었던 거 한번 더 먹습니다", "기술적 반등으로 보이고요 내일 물가가 나옵니다", "두 분과는 여기서 인사 나눕니다 유니스토리", "김장열 센터장님과 이권희 대표님 두 분 고맙습니다"]
    clock = lambda sec: f"{sec // 60:02d}:{sec % 60:02d}"  # noqa: E731
    asked: list[str] = []

    def answer(subs, trick=""):
        """자막 subs 를 받은 모델 흉내. trick: echo(알려 준 첫머리만 되돌려 줌) · obey(없는 줄을 알려 준 대로 지어냄) · broken(JSON 이 깨짐)"""
        def fake(client, model, types, prompt, url, layer="av", force=False, **kw):
            asked.append(prompt)
            heads = re.findall(r"(?m)^· (.+)$", prompt)
            flat = lambda x: re.sub(r"\W", "", x)  # noqa: E731
            same = heads if trick == "echo" else [f"12:30 {h} 그렇게 말씀드릴 수 있겠습니다 여러분" for h in heads] if trick == "obey" else [x for x in subs for h in heads if flat(h) in flat(x)]
            text = json.dumps({"first": subs[:2], "last": subs[-5:], "same": same}, ensure_ascii=False)
            return SimpleNamespace(text=text[:-9] if trick == "broken" else text)
        return fake

    def subs(end: int) -> list[str]:
        return [f"{clock(round(end * i / (len(talk) - 1)))} {t}" for i, t in enumerate(talk)]
    wrong = {"evidence": {"last_lines": ["59:50 그런 걸 수도 있는데. 어제 먹었던 거 한번 더 먹습니다.", "60:00 기술적 반등으로 보이고요 내일 물가가 나옵니다"], "last_times": ["59:50", "60:00"]}}
    made = {"evidence": {"last_lines": ["59:50 네 오늘 준비한 내용은 여기까지입니다 시청해 주셔서 감사합니다", "60:00 다음 시간에도 유익한 정보로 찾아뵙겠습니다"], "last_times": []}}
    blank = {"evidence": {"last_lines": [], "last_times": []}}
    names = ("_generate_from_video", "_get_client", "_transcript_model")
    saved, back = {n: getattr(g, n) for n in names}, _keep_limits(g)
    try:
        g._get_client, g._transcript_model = (lambda: None), (lambda *a, **k: "m")
        for what, wrote, dur, model, want in (
                ("끝 줄만 잘못 베낀 글", wrong, 4335, answer(subs(4330)), (True, True)),
                ("예시의 시각을 붙인 진짜 줄", {"evidence": {"last_lines": ["987:06 김장열 센터장님과 이권희 대표님 두 분 고맙습니다"]}}, 4335, answer(subs(4330)), (True, True)),
                ("자막 없이 지어낸 줄", made, 4335, answer(subs(4330)), (True, False)),
                ("알려 준 첫머리만 되돌려 줌", made, 4335, answer(subs(4330), "echo"), (True, False)),
                ("없는 줄을 지어내 맞장구침", made, 4335, answer(subs(4330), "obey"), (True, False)),
                ("끝 줄을 적지 않은 글", blank, 4335, answer(subs(4330)), (True, False)),
                ("끝 줄은 짧은 인사말, 글의 근거가 된 줄은 진짜", {"evidence": {"used_lines": ["12:30 에코프로비엠은 유럽 시장에서 뭔가가 좋아져야 되는데", "네"], "last_lines": ["88:31 네 고맙습니다"]}}, 4335, answer(subs(4330)), (True, True)),
                ("근거가 된 줄까지 지어냄", {"evidence": {"used_lines": ["12:30 삼성전자가 오늘 신고가를 새로 썼다고 합니다"], "last_lines": ["72:10 네"]}}, 4335, answer(subs(4330), "obey"), (True, False)),
                ("베낀 줄이 너무 짧음", {"evidence": {"last_lines": ["72:10 네 감사합니다", "72:12 네"]}}, 4335, answer(subs(4330)), (True, False)),
                ("자막이 절반까지만 있음", wrong, 4335, answer(subs(2100)), (False, False)),
                ("영상보다 긴 시각", wrong, 4335, answer(subs(5971)), (False, False)),
                ("자막이 없음", wrong, 4335, answer([]), (False, False)),
                ("시각 없는 자막", wrong, 4335, answer([x.split(" ", 1)[1] for x in subs(4330)]), (False, False)),
                ("답이 깨짐", wrong, 4335, answer(subs(4330), "broken"), (False, False)),
                ("끝인사 뒤로 음악이 2분 가까이 이어지는 8분짜리", wrong, 482, answer(subs(370)), (True, True)),
                ("다섯 시간 방송", wrong, 18561, answer(subs(18520)), (True, True)),
                ("길이를 모르는 영상", wrong, None, answer(subs(4330)), (True, True))):
            g._generate_from_video = model
            if (got := g._tail({"video_id": "V", "duration": dur}, g._copied(wrote), False)) != want:
                out.append(f"  [끝 줄 · {what}] (자막이 끝까지 있나, 보고 쓴 글인가) = {want} 여야 하는데 {got}")
        # 물을 때 알려 주는 것은 첫머리뿐이어야 한다 — 줄을 통째로 알려 주면 자막 없이도 맞힌다
        asked.clear()
        g._generate_from_video = answer(subs(4330))
        g._tail({"video_id": "V", "duration": 4335}, g._copied(wrong), False)
        if "먹었던" in asked[0] or "그런 걸 수도 있는데" not in asked[0].split("\n· ")[1]:
            out.append(f"  [끝 줄 · 묻는 말] 앞서 베낀 줄은 첫머리만 알려 주어야 합니다: {asked[0][-160:]}")
        if "used_lines" not in g.USED_RULE or "길이" in g.USED_RULE or re.search(r"\d:\d\d", g.USED_RULE):
            out.append(f"  [근거가 된 줄] 글에 쓴 사실이 나온 줄을 함께 베끼게 해야 합니다 — 길이나 예시 시각은 적지 않습니다: {g.USED_RULE}")
        if "길이" in g.TAIL_ASK or re.search(r"\d:\d\d", g.TAIL_ASK):
            out.append("  [끝 줄 · 묻는 말] 영상 길이나 예시 시각을 적으면 확인이 무의미해집니다")
        # 한 편만 볼 때의 지시문에 실제로 들어가는가 — 화면·음성으로 볼 때는 자막이 없으므로 넣지 않는다
        sent: dict[str, str] = {}
        for layer in ("transcript", "av"):
            g._generate_from_video = lambda client, model, types, prompt, url, layer="av", **k: sent.__setitem__(layer, prompt) or SimpleNamespace(text='{"relevant": true}')
            g.analyze_video_direct({"video_id": "V", "title": "t", "channel": "c", "duration": 600}, layer=layer, model="m")
        if g.USED_RULE not in sent["transcript"] or "used_lines" in sent["av"]:
            out.append("  [근거가 된 줄] 자막으로 볼 때의 지시문에 들어가야 합니다")
        g._transcript_model = lambda *a, **k: ""
        try:
            g._tail({"video_id": "V", "duration": 4335}, [], False)
            out.append("  [끝 줄 · 몫이 끝남] 묻지 말고 다음 실행으로 넘겨야 합니다")
        except g.NotAttempted:
            pass
    finally:
        for n, v in saved.items():
            setattr(g, n, v)
        back()
    return out


def check_figures() -> list[str]:
    """환산이 맞지 않는 금액과 잘못 들은 이름 — 맞는 것은 건드리지 않고 틀린 것만 집어낸다."""
    import figures as F
    import org_names as O
    out = []
    for text, want in (("11조 5천억", 11.5e12), ("1,330억", 1.33e11), ("7,600만", 7.6e7), ("1천억", 1e11), ("2.5조", 2.5e12)):
        if abs(F.amount(text) - want) > 1:
            out.append(f"  [금액 읽기] {text} → {F.amount(text)}")
    fine = ("애플이 85억 달러(약 11조 5천억 원)를 쓴다", "1,330억 달러(약 180조5000억원)", "매출 168억 달러(약 2,800조 원 기업가치 기대)",
            "수출 100억 달러, 매출 5조 원", "5,000억 달러(약 600조~700조 원)", "45억 달러(약 6~7조 원)", "10조 엔(약 630억 달러)", "약 9억 원(1억 천만 엔)", "3,000억 엔(약 2조 8천억 원)", "10억 유로(약 1조 6천억 원)")
    for text in fine:
        if F.mismatched({"a": [text]}):
            out.append(f"  [맞는 환산] 틀렸다고 했습니다: {text}")
    for text, cut in (("투자 100억 달러(약 136조 원) 발표", "투자 100억 달러 발표"), ("500억 달러(약 600조~700조 원)", "500억 달러"),
                      ("약 63억 달러(5조 엔 규모)의 재정", "약 63억 달러의 재정"), ("3,500억 달러, 약 48조 원 규모", "3,500억 달러 규모"), ("500억 달러, 원화로 600조 원이 넘는", "500억 달러가 넘는")):
        bad = F.mismatched(text)
        if len(bad) != 1 or F.drop_conversion([text], bad) != [cut]:
            out.append(f"  [틀린 환산] {text} → {bad} → {F.drop_conversion([text], bad)}")
    import html
    import re
    from pathlib import Path
    news = Path(__file__).resolve().parent.parent / "site/news"
    for f in sorted(news.glob("20*.html")):
        body = re.sub(r"<(script|style)[\s\S]*?</\1>", "", f.read_text(encoding="utf-8"))
        for bad in F.mismatched(html.unescape(re.sub(r"<[^>]+>", "\n", body))):
            print(f"  [수치 확인 필요] {f.name}: {bad}")
    for text, want in (("매출액 1억 원에서 1,500억 원으로", 1), ("1,000억 원에서 1,500억 원으로", 0), ("과거 5~10조 원에서 현재 60조 원으로", 0),
                       ("300만 원에서 400만 원", 0), ("3억 달러에서 5,000억 달러로", 1)):
        if len(F.jumps([text])) != want:
            out.append(f"  [뛴 금액] {text} → {F.jumps([text])}")
    words = ["63빌리언 달러", "1.5 트릴리언 달러", "500밀리언 달러", "3빌리언은 신약 개발사다"]     # 끝은 회사 이름
    if F.korean_units(words) != ["630억 달러", "1조 5,000억 달러", "5억 달러", words[3]]:
        out.append(f"  [영어 단위] {F.korean_units(words)}")
    for text, want in (("텅스텐 가격은 그램당 40달러 대에서 400달러를 넘었다", "텅스텐 가격은 킬로그램당 40달러 대에서 400달러를 넘었다"), ("리튬은 그램당 약 10달러다. 금은 그램당 140달러다.", "리튬은 킬로그램당 약 10달러다. 금은 그램당 140달러다."),
                       ("금은 그램당 140달러다", None), ("텅스텐은 킬로그램당 40달러다", None), ("구리는 그램당 13,000달러라는 말이 나왔다", None), ("양극재 그램당 용량은 200mAh", None),
                       ("전력 소비량 1,000테라와트 이상 전망", "전력 소비량 1,000테라와트시 이상 전망"), ("발전 증가량 220TW, 수요 356TWh", "발전 증가량 220TWh, 수요 356TWh"),
                       ("태양광 설비가 1테라와트를 넘었다", None), ("연 500테라와트시·300 TWh", None)):
        if F.fix_units({"a": [text]}) != {"a": [want or text]}:
            out.append(f"  [단위] {text} → {F.fix_units(text)}")
    heard = {"t": "하나에어로스페이스와 엔캠, 엔트로픽 · 하나금융지주", "l": ["에스케이하이닉스"]}
    if O.fix_misheard(heard) != {"t": "한화에어로스페이스와 엔켐, 앤트로픽 · 하나금융지주", "l": ["SK하이닉스"]}:
        out.append(f"  [잘못 들은 이름] {O.fix_misheard(heard)}")
    for wrong, right in (("메모리 픽아웃 공포와 주주 서안", "메모리 피크아웃 공포와 주주서한"), ("밸류체인·벨류에이션", "밸류체인·밸류에이션"), ("물가 잡기에 안 힘을 쓰고", "물가 잡기에 안간힘을 쓰고"),
                         ("그 안 힘은 크다", "그 안 힘은 크다"), ("증시의 업박자", "증시의 엇박자")):
        if O.fix_misheard(wrong) != right:
            out.append(f"  [잘못 들은 말] {wrong} → {O.fix_misheard(wrong)}")
    return out


def check_quota_day_is_pacific() -> list[str]:
    """구글 하루 한도는 태평양 시각 자정(한국 17시)에 풀린다."""
    from datetime import datetime, timezone
    import video_budget as vb
    out = []
    for utc, want in ((datetime(2026, 12, 22, 7, 30, tzinfo=timezone.utc), "2026-12-21"),
                      (datetime(2026, 12, 22, 8, 30, tzinfo=timezone.utc), "2026-12-22")):
        if vb._today(utc) != want:
            out.append(f"  [한도 날짜] {utc:%H:%M}Z 는 {want} 여야 하는데 {vb._today(utc)}")
    return out


def check_model_fallback() -> list[str]:
    """한도는 모델마다 따로다 — 주력 Lite 가 끝나면 다음 Lite 로, 둘 다 끝나면 None."""
    import generate_report as g
    back = _keep_limits(g)
    out = []
    try:
        _limits(g)
        a, b = g.LITE_MODELS[:2]
        if g._other_lite(a) != b or g._spend_model(a, "시험") != b or g._MODEL != b or g._day_budget["requests"].get(a) != 500:
            out.append("  [모델 예비] 다음 Lite 모델로 넘어가지 않습니다")
        if g._spend_model(b, "시험") is not None:
            out.append("  [모델 예비] 둘 다 끝났는데 또 고릅니다")
    finally:
        back()
    return out


def check_push_merges() -> list[str]:
    """두 실행이 함께 올려도 어느 쪽 글도 잃지 않는가 — 실제 git 으로 겹치는 상황을 만들어 push_site.sh 를 돌린다."""
    import json
    import os
    import shutil
    import subprocess
    import tempfile
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    if not (shutil.which("git") and shutil.which("bash")):
        return []
    out: list[str] = []
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "PUSH_WAIT_SEC": "0",
           "PYTHONDONTWRITEBYTECODE": "1"}

    def sh(cwd, *cmd: str, ok: bool = True) -> str:
        r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
        if ok and r.returncode:
            raise RuntimeError(f"{' '.join(cmd)[:60]}: {(r.stdout + r.stderr)[-400:]}")
        return r.stdout + r.stderr

    def rep(rid: str, vid: str, day: str = "2026-12-22", **kw) -> dict:
        return {"id": rid, "date": day, "title": rid, "video_id": vid, "url": f"{rid}.html", **kw}

    def write(site: Path, reports: list, skipped: dict, budget: dict) -> None:
        (site / "data").mkdir(parents=True, exist_ok=True)
        (site / "news").mkdir(exist_ok=True)
        files = {"reports.json": ({"generated_at": budget["at"], "channels": ["C"], "reports": reports}, {"indent": 2}),
                 "skipped.json": ({"skipped": skipped}, {"indent": 1, "sort_keys": True}),
                 "video_budget.json": ({k: v for k, v in budget.items() if k != "at"}, {"indent": 1})}
        for name, (data, fmt) in files.items():
            (site / "data" / name).write_text(json.dumps(data, ensure_ascii=False, **fmt), encoding="utf-8")
        for r in reports:
            (site / "news" / r["url"]).write_text(f"<p>{r['title']} {r.get('pv', '')}</p>\n", encoding="utf-8")

    def push(work: Path) -> tuple[str, str]:
        note = work.parent / f"{work.name}.out"
        env["GITHUB_OUTPUT"] = str(note)
        log = sh(work, "bash", "scripts/push_site.sh", "chore: 시험", ok=False)
        return note.read_text(encoding="utf-8").strip(), log

    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        seed = t / "seed"
        (seed / "scripts").mkdir(parents=True)
        for f in ("scripts/merge_site_json.py", "scripts/push_site.sh", ".gitattributes"):
            shutil.copy(root / f, seed / f)
        old = [rep("옛글", "V0", "2026-12-20"), rep("지울글", "V9", "2026-12-20"), rep("고칠글", "V8", "2026-12-19")]
        day = {"date": "2026-12-22", "minutes": 10.0, "count": 1, "transcripts": 2, "requests": {"m": 5}}
        write(seed / "site", old, {"S0": {"reason": "무관"}}, {**day, "at": "1"})
        sh(seed, "git", "init", "-q", "-b", "main")
        sh(seed, "git", "add", "-A")
        sh(seed, "git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "seed")
        sh(t, "git", "clone", "-q", "--bare", "seed", "origin.git")
        arch, user = t / "arch", t / "user"
        for w in (arch, user):              # Actions 처럼 얕게 받는다
            sh(t, "git", "clone", "-q", "--depth", "1", f"file://{t / 'origin.git'}", w.name)
        # 사용자: 글 하나를 지우고, URL 두 개를 요약했다
        (user / "site/news/지울글.html").unlink()
        write(user / "site", [rep("사용자글", "V3"), rep("같은영상-먼저", "V2"), old[0], old[2]],
              {"S0": {"reason": "무관"}, "V9": {"reason": "삭제"}}, {**day, "count": 2, "minutes": 15.0, "requests": {"m": 6, "n": 1}, "at": "2"})
        # 아카이브: 새 글 셋(하나는 사용자와 같은 영상), 옛 글 재생성(주소가 바뀐다), 한 글 수정, 중간에 끊긴 찌꺼기
        (arch / "site/news/옛글.html").unlink()
        write(arch / "site", [rep("새글", "V1"), rep("같은영상-나중", "V2"), rep("옛글-새제목", "V0", "2026-12-20"), old[1],
                              {**old[2], "pv": 9}],
              {"S0": {"reason": "무관"}, "S1": {"reason": "근거부족"}}, {**day, "transcripts": 32, "count": 3, "minutes": 40.0, "requests": {"m": 45}, "at": "3"})
        (arch / "site/news/찌꺼기.html").write_text("x", encoding="utf-8")
        for who, work in (("사용자", user), ("아카이브", arch)):
            got, log = push(work)
            if got != "committed=true":
                out.append(f"  [{who} 저장] 올리지 못했습니다: {got}\n{log[-500:]}")
        got, _ = push(arch)
        if not got.endswith("committed=false"):
            out.append(f"  [바뀐 것 없음] committed=false 여야 합니다: {got}")
        end = t / "end"
        sh(t, "git", "clone", "-q", "origin.git", "end")
        reports = json.loads((end / "site/data/reports.json").read_text(encoding="utf-8"))["reports"]
        ids = [r["id"] for r in reports]
        if sorted(ids) != sorted(["사용자글", "같은영상-먼저", "새글", "옛글-새제목", "고칠글"]) or [r["date"] for r in reports] != \
                sorted((r["date"] for r in reports), reverse=True):
            out.append(f"  [합친 목록] {ids}")
        if {p.stem for p in (end / "site/news").glob("*.html")} != set(ids):
            out.append(f"  [글 파일] 목록과 다릅니다: {sorted(p.stem for p in (end / 'site/news').glob('*.html'))}")
        if "9" not in (end / "site/news/고칠글.html").read_text(encoding="utf-8"):
            out.append("  [고친 글] 아카이브가 고친 내용이 사라졌습니다")
        skipped = json.loads((end / "site/data/skipped.json").read_text(encoding="utf-8"))["skipped"]
        if set(skipped) != {"S0", "S1", "V9"}:
            out.append(f"  [판정 기록] {sorted(skipped)}")
        b = json.loads((end / "site/data/video_budget.json").read_text(encoding="utf-8"))
        if (b["minutes"], b["count"], b["transcripts"], b["requests"]) != (45.0, 4, 32, {"m": 46, "n": 1}):
            out.append(f"  [하루 사용량] 양쪽이 쓴 만큼 더해야 합니다: {b}")
    # 합친 파일의 형식이 원래 쓰는 쪽과 같아야 한다 — 다르면 커밋마다 파일 전체가 바뀐 것으로 잡힌다
    import merge_site_json as M
    for name in M.KINDS:
        text = (root / "site/data" / name).read_text(encoding="utf-8")
        if M.dumps(name, json.loads(text)) != text:
            out.append(f"  [저장 형식] {name} 이 원래 형식과 다릅니다")
    # 그 사이 사용자가 지운 글은 재생성이 새 제목으로 되살리지 않는다
    base = {"reports": [rep("가", "V1")]}
    if M.merge_reports(base, {"reports": []}, {"reports": [rep("가-새제목", "V1")]})["reports"]:
        out.append("  [지운 글] 재생성이 되살렸습니다")
    return out


def check_deleted_stays_deleted() -> list[str]:
    """사용자가 지운 글의 영상을 다음 실행이 새 영상으로 알고 다시 만들지 않는다."""
    import contextlib
    import io
    import os
    import delete_report as D
    import report_archive as A
    import seen_store as ss
    out = []
    store: dict = {}
    patches = {(A, "remove_ids"): lambda ids: [{"id": "가", "video_id": "V1", "title": "가", "url": "가.html"}],
               (A, "load"): lambda: [], (ss, "load"): lambda: store, (ss, "save"): lambda s: None}
    saved = {k: getattr(*k) for k in patches}
    env = {k: os.environ.pop(k, None) for k in ("REPORT_ID", "GITHUB_OUTPUT")}
    try:
        os.environ["REPORT_ID"] = "가"
        for (mod, name), fn in patches.items():
            setattr(mod, name, fn)
        with contextlib.redirect_stdout(io.StringIO()):
            D.main()
    finally:
        for (mod, name), fn in saved.items():
            setattr(mod, name, fn)
        os.environ.pop("REPORT_ID", None)
        os.environ.update({k: v for k, v in env.items() if v is not None})
    if store.get("V1", {}).get("reason") != ss.REASON_DELETED:
        out.append(f"  [삭제 기록] 지운 영상이 판정 기록에 남지 않았습니다: {store}")
    old = {"V1": {"reason": ss.REASON_DELETED, "date": "2020-01-01", "v": 1}}
    if "V1" not in ss.blocked_ids(old) or ss.thaw(old, {"V1"}, 5, {"2020-01-01"}, {"V1": "2020-01-01"}):
        out.append("  [삭제 기록] 시간이 지나거나 빈 날이 있어도 풀리면 안 됩니다")
    return out


def check_parallel_safety() -> list[str]:
    """여러 편을 함께 열 때 — 키를 두 번 버리지 않고, 자막은 주력 모델로만 보고, 마감이 지나면 새로 걸지 않는다."""
    import time
    from types import SimpleNamespace as NS
    import gemini_keys
    import generate_report as g
    out = []
    back = _keep_limits(g)
    retired, rotate, pin = list(g._RETIRED), gemini_keys.spend_and_rotate, g.GEMINI_MODEL_PIN
    turns: list = []
    try:
        _limits(g)
        g.GEMINI_MODEL_PIN = ""
        gemini_keys.spend_and_rotate = lambda: turns.append(1) or True
        old = object()
        if not (g.rotate_key("시험", old) and g.rotate_key("시험", old)) or len(turns) != 1:
            out.append(f"  [키 교체] 같은 키로 나간 요청 둘이 한도에 걸리면 한 번만 바꿔야 하는데 {len(turns)}번 바꿨습니다")
        _limits(g)                      # 키를 바꾸면 모델 상태도 새로 시작한다
        main, spare = g.TRANSCRIPT_MODELS[:2]
        g._MODEL_BLOCKED.discard(main)
        g._MODEL = g.LITE_MODELS[1]
        if g._transcript_model(None) != main or g.LITE_MODELS[1] in g.TRANSCRIPT_MODELS:
            out.append("  [자막 모델] 다른 단계가 예비 모델로 옮겨도 자막은 주력 모델이어야 합니다")
        g._share[main] = 0
        if g._transcript_model(None) != spare or g._transcript_model(None, force=True) != main:
            out.append("  [자막 모델] 이번 실행 몫을 다 쓰면 다음 모델로 — 직접 넣은 URL 은 몫을 따지지 않습니다")
        g._share.clear()
        g._MODEL_SPENT.add(main)
        if g._transcript_model(None, force=True) != spare:
            out.append("  [자막 모델] 하루 한도가 끝난 모델은 건너뛰어야 합니다")
        g._MODEL_SPENT.clear()

        def box(**k):
            return NS(**k)
        types = NS(VideoMetadata=box, FileData=box, Part=box, Content=box, GenerateContentConfig=box, HttpOptions=box,
                   MediaResolution=NS(MEDIA_RESOLUTION_LOW="low"))
        sent: list = []
        client = NS(models=NS(generate_content=lambda **k: sent.append(k["config"].http_options.timeout)
                              or NS(text="{}", usage_metadata=None)))
        g.DEADLINE = time.monotonic() + 40
        g._generate_from_video(client, main, types, "p", "u", layer="transcript")
        if len(sent) != 1 or not 15_000 <= sent[0] <= 40_000:
            out.append(f"  [마감] 남은 시간보다 오래 기다리면 안 됩니다: {sent}")
        g.DEADLINE = time.monotonic() - 1
        try:
            g._generate_from_video(client, main, types, "p", "u", layer="transcript")
            out.append("  [마감] 시간이 지났는데 새로 걸었습니다")
        except g.NotAttempted:
            pass
    finally:
        gemini_keys.spend_and_rotate = rotate
        back()
        g.GEMINI_MODEL_PIN = pin
        g._RETIRED[:] = retired
    return out


def check_pipeline_end_to_end() -> list[str]:
    """main() 을 가짜 입력으로 처음부터 끝까지 — 발행·선별 제외·보류·다시 보기·상한이 각각 제대로 기록되는가."""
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
    out: list[str] = []
    day = __import__("datetime").date.today().isoformat()

    def run(vids: list[str], limit: int):
        """limit 번까지만 열 수 있는 실행 한 번. (연 순서, 발행 묶음, 판정 기록, 다음 단계 쪽지, 멈춘 이유)"""
        opened: list = []
        batches: list = []
        store: dict = {}
        state: dict = {}

        def look(meta):             # 스레드에서 돈다 — 여기서 난 예외가 process_video 자리로 그대로 와야 한다
            v = meta["video_id"]
            opened.append(v)
            if v == "DEFER":
                raise R.NotAttempted("예산 없음")
            if v == "BUSY" and opened.count(v) == 1:
                raise R.TryAgain("503")
            return {"relevant": v != "NOPE"}

        def process(meta, looked=None):
            if not looked()["relevant"]:
                meta["_evidence"] = "gemini-transcript"
                return None
            return {"id": f"r-{meta['video_id']}", "video_id": meta["video_id"], "date": day}
        cand = [{"video_id": v, "title": f"관세 {v}", "channel": "C", "description": "", "published": day,
                 "matched_keywords": ["관세"]} for v in vids]
        patches = {
            (R, "collect_candidates"): lambda: [dict(c) for c in cand],
            (fetch_history, "collect_history"): lambda *a, **k: [],
            (yt_meta, "enrich"): lambda *a, **k: (0, 0),
            (R, "load_existing"): lambda: [{"id": "x", "video_id": "DONE", "date": day}],
            (ss, "load"): lambda: store, (ss, "save"): lambda s: None, (vb, "save"): lambda s: None,
            (backlog, "load"): lambda: {"since": "", "checked": "", "through": {}, "items": {}},
            (backlog, "save"): lambda s: None, (backlog, "fill"): lambda *a: [],
            (triage, "rank"): lambda c: {v: {"BAT": 3, "COOK": 0}.get(v, 2) for v in vids},
            (R, "process_video"): process, (R, "look_at_video"): look,
            (R, "merge"): lambda rs: batches.append(([r["video_id"] for r in rs], len(opened))),
            (R, "WORKERS"): 1, (R, "SAVE_EVERY"): 1, (R, "wait_out_overload"): lambda: False,
            (R, "why_stopped"): lambda: "실행당 영상 60편 상한",
            (R, "write_state"): lambda **k: state.update(k), (R, "video_left"): lambda: len(opened) < limit,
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
        why = buf.getvalue().split("멈춘 이유:")[-1].split("\n")[0]
        return opened, batches, {k: v["reason"] for k, v in store.items()}, state, why

    # 1) 네 편까지만 열 수 있는 실행 — 상한 밖(OVER)은 남기고, 판정은 본 것만 적는다
    opened, batches, store, state, why = run(["DONE", "BAT", "ECO", "DEFER", "COOK", "NOPE", "OVER"], 4)
    if opened != ["BAT", "ECO", "DEFER", "NOPE"]:
        out.append(f"  [처리 순서] 배터리 먼저, 발행된 것·무관한 것은 열지 않아야 합니다: {opened}")
    if [b for b, _ in batches] != [["BAT"], ["ECO"]] or batches[0][1] >= len(opened):
        out.append(f"  [발행] 끝까지 기다리지 않고 그때그때 목록에 넣어야 합니다: {batches}")
    if store != {"COOK": ss.REASON_OFFTOPIC, "NOPE": ss.REASON_IRRELEVANT}:
        out.append(f"  [판정 기록] 보류(DEFER)·상한 밖(OVER)은 기록하면 안 됩니다: {store}")
    if state.get("left") != 2 or state.get("new") != 2:
        out.append(f"  [다음 단계 쪽지] 남은 2건(보류 1 + 상한 밖 1)·신규 2건이어야 합니다: {state}")
    if "상한" not in why:
        out.append(f"  [멈춘 이유] 상한 때문에 멈췄다고 적어야 합니다: {why}")
    # 2) 붐벼서 못 본 영상은 맨 뒤로 보내 같은 실행에서 한 번 더 본다
    opened, batches, store, state, why = run(["BUSY", "ECO"], 9)
    if opened != ["BUSY", "ECO", "BUSY"] or [b for b, _ in batches] != [["ECO"], ["BUSY"]] or state.get("left") or store:
        out.append(f"  [다시 보기] 과부하로 못 본 영상을 같은 실행에서 다시 봐야 합니다: {opened} {batches} {state} {store}")
    if "없음" not in why:
        out.append(f"  [멈춘 이유] 끝까지 처리했습니다: {why}")
    return out


def check_url_request_retries() -> list[str]:
    """사용자가 직접 넣은 URL 은 서버가 잠깐 붐벼도 바로 포기하지 않는다."""
    import contextlib
    import io
    import summarize_url as U
    out = []
    saved = U.process_video
    n = [0]

    def flaky(meta, **kw):
        n[0] += 1
        if n[0] <= fail:
            raise U.TryAgain("503")
        return {"id": "x"}
    try:
        U.process_video = flaky
        with contextlib.redirect_stderr(io.StringIO()):
            fail = 2
            if U._make({}, rest=0) != {"id": "x"} or n[0] != 3:
                out.append(f"  [URL 요약] 두 번 막혀도 세 번째에 성공해야 합니다: {n[0]}번")
            n[0], fail = 0, 9
            try:
                U._make({}, rest=0)
                out.append("  [URL 요약] 계속 막히면 실패를 알려야 합니다")
            except U.TryAgain:
                if n[0] != 3:
                    out.append(f"  [URL 요약] 세 번까지만 해야 합니다: {n[0]}번")
    finally:
        U.process_video = saved
    return out


def check_request_budget() -> list[str]:
    """하루 요청 수 — 실패한 요청도 세고, 실행마다 나눠 쓰고, 한도가 끝나면 다음 모델로 넘어간다."""
    import contextlib
    import io
    import time
    from datetime import datetime, timezone
    from types import SimpleNamespace as NS
    import generate_report as g
    import video_budget as vb
    out = []
    main, spare = g.TRANSCRIPT_MODELS[:2]
    st: dict = {"requests": {}}
    shares = []
    dawn = datetime(2026, 12, 23, 18, 0, tzinfo=timezone.utc)           # 한국 시각 새벽 3시 — 초기화까지 열네 시간. 코앞일 때는 regression_backlog 가 본다
    for _ in range(12):                 # 밀린 영상이 많아 실행마다 몫을 다 쓰는 날
        n = vb.share(st, main, dawn)
        shares.append(n)
        st["requests"][main] = st["requests"].get(main, 0) + n
    keep = vb.RESERVED[main]
    if sum(shares) != vb.DAILY_REQUESTS[main] - keep or keep < 30 or shares[0] > 200 or min(shares[:5]) < 30:
        out.append(f"  [나눠 쓰기] 하루 500회 중 {keep}회(30회 이상)를 남기고 여러 실행이 나눠 써야 합니다: {shares}")
    # 건수 상한이 요청 몫보다 먼저 걸리면, 요청이 남아 있는데도 밀린 영상을 두고 끝난다(2026-12-22 밤 '60편 상한'으로 67건이 밀렸다)
    if g.VIDEO_ANALYSIS_MAX < vb.share({"requests": {}}, main, dawn):
        out.append(f"  [실행당 상한] {g.VIDEO_ANALYSIS_MAX}편이 첫 실행 몫 {vb.share({'requests': {}}, main, dawn)}회보다 작습니다 — 요청이 남아도 멈춥니다")
    if vb.share({"requests": {}}, spare, dawn) > 10:
        out.append("  [나눠 쓰기] 하루 20회짜리 모델을 한 실행이 다 쓰면 안 됩니다")
    back = _keep_limits(g)
    pace, gap = g._retry_delay, g.MIN_CALL_GAP_SEC

    def box(**k):
        return NS(**k)
    types = NS(VideoMetadata=box, FileData=box, Part=box, Content=box, GenerateContentConfig=box, HttpOptions=box,
               MediaResolution=NS(MEDIA_RESOLUTION_LOW="low"))
    sent: list = []

    def ask(answer, layer="transcript", force=False):
        sent.clear()

        def call(**k):
            sent.append(k["model"])
            a = answer(k["model"]) if callable(answer) else answer
            if isinstance(a, Exception):
                raise a
            return NS(text="{}", usage_metadata=None)
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                g._generate_from_video(NS(models=NS(generate_content=call)), g._transcript_model(None, force), types, "p", "u",
                                       layer=layer, force=force)
            return "성공"
        except Exception as exc:  # noqa: BLE001
            return type(exc).__name__
    try:
        g._retry_delay, g.MIN_CALL_GAP_SEC, g.DEADLINE = (lambda m, d: 0.0), 0.0, 0.0
        _limits(g)
        busy = RuntimeError("503 UNAVAILABLE")
        if ask(busy) != "RuntimeError" or len(sent) != 3 or g._day_budget["requests"] != {main: 3}:
            out.append(f"  [실패한 요청] 세 번까지만 하고, 실패도 하루 요청 수에 넣어야 합니다: {len(sent)}번 {g._day_budget['requests']}")
        _limits(g)
        g._MODEL_SPENT.add(main)
        if ask(busy) != "RuntimeError" or sent != [spare] * 2:
            out.append(f"  [예비 모델] 하루 20회뿐이라 두 번까지만 해야 합니다: {sent}")
        _limits(g)
        for _ in range(4):
            ask(busy)
        if not g._busy() or g.video_left() or g._day_budget["requests"][main] > 11:
            out.append(f"  [과부하] 열 번쯤 실패하면 멈춰야 하는데 {g._day_budget['requests']}번 두드렸습니다")
        _limits(g)
        over = RuntimeError("429 RESOURCE_EXHAUSTED quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier, limit: 500")
        if ask(lambda m: over if m == main else None) != "성공" or sent != [main, spare] or vb.share(g._day_budget, main):
            out.append(f"  [하루 한도] 다음 모델로 이어 가고, 이 모델은 다 쓴 것으로 적어야 합니다: {sent} {g._day_budget['requests']}")
        _limits(g)
        g._MODEL = main
        gone = RuntimeError("404 NOT_FOUND. This model is no longer available")
        resolve, g._resolve_model = g._resolve_model, lambda c: g.LITE_MODELS[1]
        try:
            if ask(lambda m: gone if m == main else None) != "성공" or sent != [main, spare]:
                out.append(f"  [없어진 모델] 자막을 읽을 줄 아는 다음 모델로 가야 합니다: {sent}")
        finally:
            g._resolve_model = resolve
            g._MODEL_BLOCKED.discard(main)
        _limits(g)
        if ask(lambda m: over) != "VideoQuotaExhausted" or sent != list(g.TRANSCRIPT_MODELS) or "한도" not in g.why_stopped():
            out.append(f"  [모두 소진] 모델을 한 번씩만 두드리고 멈춰야 합니다: {sent} · {g.why_stopped()}")
    finally:
        g._retry_delay, g.MIN_CALL_GAP_SEC = pace, gap
        back()
    return out


def check_overload_pause() -> list[str]:
    """요청 대부분이 과부하로 실패하면 쉬었다가 이어 간다 — 한도 소진·상한·시간 부족이면 쉬지 않는다."""
    import contextlib
    import io
    import time
    import generate_report as g
    out = []
    back = _keep_limits(g)
    try:
        def ask(fails: int, oks: int = 0, used: int = 0, spent: bool = False, pauses: int = 0, left: float = 0.0):
            _limits(g, {m: 9999 for m in g.TRANSCRIPT_MODELS} if spent else None)
            g._recent.extend([False] * oks + [True] * fails)
            g._video_used, g._pauses = used, pauses
            g.DEADLINE = time.monotonic() + left if left else 0.0
            with contextlib.redirect_stderr(io.StringIO()):
                return g.wait_out_overload()
        g.PAUSE_SEC = 0
        if not ask(9, 1) or not g.video_left():
            out.append("  [과부하] 쉰 뒤에는 다시 열 수 있어야 합니다")
        g._recent.extend([True] * 6)
        if not g._busy():
            out.append("  [쉰 뒤] 여섯 번만 두드려 보고 다시 판단해야 합니다")
        g.PAUSE_SEC = 0.01
        for what, kw in (("평소처럼 가끔 실패", {"fails": 3, "oks": 7}), ("반쯤 실패", {"fails": 6, "oks": 4}), ("아직 몇 번 안 보냄", {"fails": 5}),
                         ("하루 한도 소진", {"fails": 10, "spent": True}), ("실행당 상한", {"fails": 10, "used": g.VIDEO_ANALYSIS_MAX}),
                         ("쉴 만큼 쉼", {"fails": 10, "pauses": g.MAX_PAUSES}), ("시간 부족", {"fails": 10, "left": 0.001})):
            if ask(**kw):
                out.append(f"  [{what}] 쉬면 안 됩니다")
        ask(10, pauses=g.MAX_PAUSES)
        if "과부하" not in g.why_stopped():
            out.append(f"  [멈춘 까닭] 과부하라고 적어야 합니다: {g.why_stopped()}")
    finally:
        back()
    return out
