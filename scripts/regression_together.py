"""지난 영상을 한 요청에 묶어 보는 일의 검사 — 내용이 섞이지 않고, 미심쩍은 글은 올리지 않고, 새 영상 몫을 건드리지 않는가.

2026-12-24 에 만들었다. 무료 한도는 요청 수로 세므로 한 요청에 두세 편을 담으면 그만큼 더 올릴 수 있다. 이미 한 편씩 보고
올린 영상 열여덟 편으로 다섯 번 견줘 보고 정했다(generate_report 의 '지난 영상 여러 편을 요청 하나로').
"""
from __future__ import annotations

import json
from collections import deque
from types import SimpleNamespace as NS


def _report(n: int, last: str, memo: str, body: str = "", **kw) -> dict:
    """모델이 돌려주는 영상 하나의 답."""
    text = body or f"{memo} 이야기입니다. " + "뒤이어 배경과 전망을 차근차근 풀어 설명하죠. " * 6
    return {"n": n, "notes": [f"00:10 {memo}"], "relevant": True, "category": "macro", "relation": "context",
            "meta_description": "한 줄", "title": f"제목 {n}",
            "overview": {"topic": "t", "channel": "c", "key_figures": memo, "impact": "i", "tickers": ""}, "summary": "요약입니다.",
            "sections": [{"heading": f"소제목 {i}", "body": text} for i in range(3)], "battery_implication": "시사점입니다.",
            "implication": {"chain": [], "segments": [], "direction": "중립", "counterpoint": "c", "watch": []},
            "glossary": [], "evidence": {"last_times": [last], "last_words": "끝"}, **kw}


def _video(vid: str, minutes: float, day: str = "2026-10-01", channel: str = "가", **kw) -> dict:
    return {"video_id": vid, "title": f"영상 {vid}", "channel": channel, "description": "", "duration": int(minutes * 60),
            "published": day, "late": True, **kw}


def check_look_together() -> list[str]:
    """한 요청에 담은 영상들 — 편마다 제 결과를 받고, 미심쩍은 편만 따로 다시 본다."""
    import contextlib
    import io
    import generate_report as g
    from regression_yield import _keep_limits, _limits
    out: list[str] = []
    back = _keep_limits(g)
    saved = {n: getattr(g, n) for n in ("_get_client", "MIN_CALL_GAP_SEC", "_retry_delay", "GEMINI_MODEL_PIN", "VIDEO_LAYER")}
    boxes = (g._resting, g._lent)
    held = [set(b) for b in boxes]
    spare = g.SPARE_MODELS[0]
    sent: list = []

    def run(answer, *metas, model=spare):
        """answer: 모델의 답(글자·목록) 또는 예외. (편마다 '글'·까닭, 따로 볼 영상)"""
        for b in boxes:
            b.clear()
        _limits(g)
        sent.clear()

        def call(model, contents, config):
            sent.append((model, contents, config))
            if isinstance(answer, Exception):
                raise answer
            return NS(text=answer if isinstance(answer, str) else json.dumps({"videos": answer}, ensure_ascii=False),
                      usage_metadata=None, model_version=model)
        g._get_client = lambda: NS(models=NS(generate_content=call))
        g.lend(model)
        try:
            got = g.look_together(list(metas), model)
        except g.NotAttempted as exc:
            got = [exc] * len(metas)
        return ["글" if isinstance(x, dict) else str(x) for x in got], [m["video_id"] for m in metas if m.get("alone")], got

    pair = lambda: (_video("A", 40), _video("B", 20, "2026-11-01", "나"))      # noqa: E731
    a, b = _report(1, "39:30", "수출 32GW 돌파"), _report(2, "19:40", "부채 414% 증가")
    try:
        g.MIN_CALL_GAP_SEC, g._retry_delay, g.GEMINI_MODEL_PIN, g.VIDEO_LAYER = 0, (lambda msg, default: 0), "", "transcript"
        with contextlib.redirect_stderr(io.StringIO()):
            kinds, alone, got = run([b, a], *pair())        # 순서를 바꿔 답해도 번호로 찾는다
            if kinds != ["글", "글"] or alone or [d["title"] for d in got] != ["제목 1", "제목 2"]:
                out.append(f"  [둘 다 확인됨] 두 편 모두 제 글을 받아야 합니다: {kinds} {alone}")
            elif {"notes", "evidence", "n"} & set(got[0]) or got[0].get("_with") != ["B"] or got[1].get("_by") != spare:
                out.append(f"  [남기는 것] 메모와 확인용 칸은 지우고, 함께 본 영상과 쓴 모델을 적어야 합니다: {sorted(got[0])}")
            model, contents, config = sent[0]
            parts = contents[0].parts
            urls = [p.file_data.file_uri[-1] for p in parts if p.file_data]
            texts = [p.text for p in parts if p.text]
            if len(sent) != 1 or urls != ["A", "B"] or "영상 A" not in texts[1] or "영상 B" not in texts[2] or config.response_schema is None:
                out.append(f"  [요청] 한 번에 두 편을, 소개와 영상을 번갈아 넣고 응답 틀을 주어야 합니다: {urls} 요청 {len(sent)}번")
            if any(not p.video_metadata.content_layers for p in parts if p.file_data):
                out.append("  [요청] 자막 레이어로 봐야 합니다 — 화면·음성으로 보면 분 예산을 쓴다")
            if g.day_budget()["transcripts"] != 2 or g.day_budget()["requests"] != {spare: 1} or g._lent:
                out.append(f"  [집계] 요청 하나·영상 둘로 세고, 끝나면 모델을 풀어야 합니다: {g.day_budget()} {g._lent}")
            # 뒤 영상을 앞 영상의 시각으로 적어 온 답(2026-12-24 시험에서 두 번) — 그 편만 버린다
            kinds, alone, _ = run([a, _report(2, "39:40", "부채 414% 증가")], *pair())
            if kinds[0] != "글" or "확인되지 않음" not in kinds[1] or alone != ["B"]:
                out.append(f"  [끝까지 안 본 편] 그 편만 따로 다시 봐야 합니다: {kinds} {alone}")
            leak = _report(2, "19:40", "부채 414% 증가", body="부채가 414% 늘었고 수출은 32GW를 넘었습니다. " + "설명을 이어 가죠. " * 20)
            kinds, alone, _ = run([a, leak], *pair())
            if kinds[0] != "글" or "섞임(32G)" not in kinds[1] or alone != ["B"]:
                out.append(f"  [섞인 수치] 다른 영상 메모에만 있는 수치가 들어온 글은 버려야 합니다: {kinds} {alone}")
            same = [_report(1, "39:30", "금리 3.75% 동결"), _report(2, "19:40", "금리 3.75% 동결")]
            if run(same, *pair())[0] != ["글", "글"]:
                out.append("  [같은 수치] 두 영상이 각자 말한 수치는 섞인 것이 아닙니다")
            clock = _report(2, "19:40", "부채 414% 증가", body="모두 10, 12개 나라가 참여했습니다. " + "설명을 이어 가죠. " * 20)
            timed = {**a, "notes": ["10:12 수출 32GW 돌파", "12:10 마무리"]}
            if run([timed, clock], *pair())[0] != ["글", "글"]:
                out.append("  [메모의 시각] 줄머리의 시각을 다른 영상의 수치로 오해했습니다")
            for what, bad in (("답에 없음", None), ("관련 없다고 함", _report(2, "19:40", "부채 414% 증가", relevant=False)),
                              ("너무 짧음", _report(2, "19:40", "부채 414% 증가", body="짧습니다.")),
                              ("금액이 이상함", _report(2, "19:40", "100억 달러(약 136조 원) 투자"))):
                kinds, alone, _ = run([a] + ([bad] if bad else []), *pair())
                if kinds[0] != "글" or what not in kinds[1] or alone != ["B"]:
                    out.append(f"  [{what}] 그 편만 따로 다시 봐야 합니다: {kinds} {alone}")
            kinds, alone, _ = run('{"videos": [{"n": 1, "title": "깨진', *pair())
            if "함께 보지 못함" not in kinds[0] or alone != ["A", "B"] or g._resting:
                out.append(f"  [깨진 답] 한 편씩 다시 봐야 합니다: {kinds} {alone}")
            if run(RuntimeError("403 PERMISSION_DENIED"), *pair())[1] != ["A", "B"]:
                out.append("  [열리지 않는 영상] 어느 것인지 모르니 한 편씩 다시 봐야 합니다")
            kinds, alone, _ = run(RuntimeError("503 UNAVAILABLE"), *pair())
            if alone or g._resting != {spare} or len(sent) != 2 or g._crowd or g._lent:
                out.append(f"  [예비 모델이 붐빔] 두 번까지만 해 보고 이번 실행에서는 쉬게 해야 합니다: {len(sent)}번 {g._resting} {alone}")
            kinds, alone, _ = run(RuntimeError("503 UNAVAILABLE"), *pair(), model=g.TRANSCRIPT_MODELS[0])
            if g._resting or len(sent) != 3 or not g._crowd:
                out.append(f"  [주력 모델이 붐빔] 붐비는 정도에 넣어 세야 합니다: {len(sent)}번 {g._resting}")
    finally:
        for n, v in saved.items():
            setattr(g, n, v)
        back()
        for b, old in zip(boxes, held):
            b.clear()
            b.update(old)
    return out


def check_who_goes_together() -> list[str]:
    """무엇을 함께 담는가 — 예비 모델 몫이 먼저이고, 길거나 닮은 영상·한 번 어긋난 영상은 함께 담지 않는다."""
    import generate_report as g
    import run_pipeline as R
    import video_budget as vb
    from regression_yield import _keep_limits, _limits
    out: list[str] = []
    back = _keep_limits(g)
    pin, layer = g.GEMINI_MODEL_PIN, g.VIDEO_LAYER
    boxes = (g._resting, g._lent)
    held = [set(b) for b in boxes]
    main, (s1, s2) = g.TRANSCRIPT_MODELS[0], g.SPARE_MODELS
    try:
        g.GEMINI_MODEL_PIN, g.VIDEO_LAYER = "", "transcript"
        for b in boxes:
            b.clear()
        _limits(g)
        a = _video("A", 25)
        for what, m, model, want in (
                ("다른 채널", _video("B", 25, channel="나"), main, True), ("같은 채널 한 달 뒤", _video("B", 25, "2026-11-01"), main, True),
                ("같은 채널 이틀 뒤", _video("B", 25, "2026-10-03"), s1, False), ("날짜를 모름", _video("B", 25, ""), s1, False),
                ("주력 모델에게 긴 영상", _video("B", 34, channel="나"), main, False), ("예비 모델에게 긴 영상", _video("B", 80, channel="나"), s1, True),
                ("다 합쳐 너무 긺", _video("B", 90, channel="나"), s1, False), ("새 영상", {**_video("B", 9, channel="나"), "late": False}, s1, False),
                ("따로 볼 영상", _video("B", 9, channel="나", alone=True), s1, False), ("길이를 모름", _video("B", 0, channel="나"), s1, False)):
            if g.goes_with([a], m, model) is not want:
                out.append(f"  [{what}] {'함께 담아야' if want else '함께 담지 말아야'} 합니다")
        vb.note_no_text(g.day_budget(), "B")
        if g.goes_with([a], _video("B", 9, channel="나"), s1):
            out.append("  [자막이 확인되지 않던 영상] 함께 담으면 다른 편까지 헛돕니다")
        # 예비 모델은 하나에 묶음 하나씩, 새 영상·투자 거장 몫은 남긴다
        _limits(g)
        if g.together_models(False) != [s1, main] or g.together_models(True) != [s1]:
            out.append(f"  [맡길 순서] 예비 모델이 먼저고, 붐비는 때에는 주력 모델을 쓰지 않아야 합니다: {g.together_models(False)} {g.together_models(True)}")
        g.lend(s1)
        if g.spare_model() != s2 or not g.spare_soon():
            out.append("  [한 번에 하나씩] 일하는 모델에게 또 맡기면 붐빌 때 한꺼번에 잃습니다")
        g._resting.update((s1, s2))
        if g.spare_model() or g.spare_soon():
            out.append("  [쉬는 모델] 이번 실행에서 과부하였던 모델은 다시 쓰지 않아야 합니다")
        for b in boxes:
            b.clear()
        _limits(g, {m: vb.OTHER_DAILY - vb.RESERVED[m] for m in g.SPARE_MODELS})
        if g.spare_model() or min(vb.RESERVED[m] for m in g.SPARE_MODELS) < 4 or vb.RESERVED[s1] < 8:
            out.append("  [남기는 몫] 투자 거장의 경제 뉴스가 쓸 횟수는 남겨야 합니다")
        # 줄에서 꺼내기
        _limits(g)
        line = lambda: deque([_video("같은날", 20), _video("B", 20, channel="나"), _video("김", 95, channel="다"), _video("C", 20, channel="다"),      # noqa: E731
                              _video("D", 9, channel="라")])
        q = line()
        team, model = R._team_up(q, a, False, lambda v: False)
        if [m["video_id"] for m in team] != ["A", "B", "C"] or model != s1 or [m["video_id"] for m in q] != ["같은날", "김", "D"] or g._lent != {s1}:
            out.append(f"  [묶기] 앞에서부터 세 편까지, 나머지 줄은 그대로여야 합니다: {[m['video_id'] for m in team]} {model} {[m['video_id'] for m in q]}")
        g._lent.clear()
        team, _ = R._team_up(line(), a, False, lambda v: v == "B")
        if "B" in [m["video_id"] for m in team]:
            out.append("  [묶기] 집 PC 자막이 있는 영상은 열 필요가 없습니다")
        g._lent.update((s1, s2))
        if R._team_up(line(), a, True, lambda v: False) is not None:
            out.append("  [기다리기] 주력 모델이 쉬는 때 예비 모델이 일하고 있으면 끝나기를 기다려야 합니다")
        g._lent.clear()
        g._resting.update((s1, s2))
        if R._team_up(line(), a, True, lambda v: False) != ([a], ""):
            out.append("  [기다리기] 더 맡길 곳이 없으면 기다리지 말아야 합니다")
        team, model = R._team_up(line(), a, False, lambda v: False)
        if model != main or sum(m["duration"] for m in team) > g.SHORT_SUM_MIN * 60:
            out.append(f"  [짧은 영상 묶기] 주력 모델은 한 시간 안쪽으로만 묶어야 합니다: {model} {[m['video_id'] for m in team]}")
    finally:
        g.GEMINI_MODEL_PIN, g.VIDEO_LAYER = pin, layer
        back()
        for b, old in zip(boxes, held):
            b.clear()
            b.update(old)
    return out


def check_teams_in_queue() -> list[str]:
    """줄 세우기 — 새 영상은 늘 한 편씩 먼저, 지난 영상만 묶고, 한 편의 실패가 다른 편을 끌고 가지 않는다."""
    import time
    import run_pipeline as R
    out: list[str] = []
    seen: list = []

    def drive(metas, team_up, hold="", workers=1, after=lambda: None):
        seen.clear()
        stop: dict = {}
        got = {}

        def together(team, model):
            seen.append((model, [m["video_id"] for m in team]))
            after()
            return [ValueError("이 편만") if m["video_id"] == "옛2" else m["video_id"] for m in team]

        def look(meta):
            seen.append(("", [meta["video_id"]]))
            return meta["video_id"]
        for meta, looked in R.open_ahead(deque(metas), look, can_open=lambda: True, has_text=lambda v: False, time_left=lambda: True, stop=stop,
                                         workers=workers, late_hold=lambda: hold, team_up=team_up, together=together):
            try:
                got[meta["video_id"]] = looked()
            except ValueError as exc:
                got[meta["video_id"]] = str(exc)
        return got, stop.get("late")

    def two(queue, meta, held, has_text):
        return ([meta, queue.popleft()], "예비") if queue and queue[0].get("late") else ([meta], "")
    metas = [{"video_id": "새1"}, {"video_id": "새2"}, *({"video_id": f"옛{i}", "late": True} for i in range(1, 4))]
    got, why = drive(metas, two)
    if seen != [("", ["새1"]), ("", ["새2"]), ("예비", ["옛1", "옛2"]), ("", ["옛3"])] or why:
        out.append(f"  [묶어 열기] 새 영상은 한 편씩, 지난 영상만 묶어야 합니다: {seen}")
    if got != {"새1": "새1", "새2": "새2", "옛1": "옛1", "옛2": "이 편만", "옛3": "옛3"}:
        out.append(f"  [편마다 결과] 한 편의 실패는 그 편에만 가야 합니다: {got}")
    got, why = drive(metas, two, hold="붐빔")
    if [m for m, _ in seen] != ["", "", "예비"] or why != "붐빔" or "옛3" in got:
        out.append(f"  [주력 모델이 쉬는 때] 예비 모델 묶음만 이어 가야 합니다: {seen} {why}")
    # 예비 모델이 일하는 동안에는 줄을 버리지 않고 기다렸다가 이어서 맡긴다
    lent = [False]

    def one_at_a_time(queue, meta, held, has_text):
        if lent[0]:
            return None
        if queue and queue[0].get("late"):
            lent[0] = True
            return [meta, queue.popleft()], "예비"
        return [meta], ""
    line = [{"video_id": f"옛{i}", "late": True} for i in (1, 3, 4, 5)]
    got, why = drive(line, one_at_a_time, hold="붐빔", workers=3, after=lambda: (time.sleep(0.03), lent.__setitem__(0, False)))
    if set(got) != {"옛1", "옛3", "옛4", "옛5"}:
        out.append(f"  [기다렸다 잇기] 예비 모델이 하나 끝나면 다음 묶음을 맡겨야 합니다: {sorted(got)}")
    got, _ = drive(line, lambda *a: None, hold="붐빔")
    if got:
        out.append("  [기다렸다 잇기] 기다릴 것이 없으면 멈추지 말고 지나쳐야 합니다")
    return out


def check_axis_tags() -> list[str]:
    """지시문의 이름표('[공급 측]')가 글에 그대로 나오지 않는다."""
    import generate_report as g
    out = []
    for text, want in (("무엇보다 [공급 측]에서는 가동률이", "무엇보다 공급 측에서는 가동률이"), ("[EV 수요] 측면에서는", "전기차 수요 측면에서는"),
                       ("[AIDC 수요]와 직결되어", "AI 데이터센터 수요와 직결되어"), ("[공급 측] 국가가 전시 재정을", "공급 측을 보면 국가가 전시 재정을"),
                       ("[ESS 수요] 배터리가", "ESS 수요를 보면 배터리가"), ("[표] 그대로", "[표] 그대로"),
                       ("나아집니다. [공급 측] 가동률이", "나아집니다. 공급 측을 보면 가동률이"), ("이는 [공급 측] 부담을", "이는 공급 측 부담을"),
                       # 2026-12-24 첫 실제 실행의 글 두 편 — 문장 가운데의 이름표를 풀다가 말이 꼬였다
                       ("이번 소식은 [EV 수요] 축에서", "이번 소식은 전기차 수요 축에서"),
                       ("투자는 [AIDC 수요]와 [ESS 수요] 축에서", "투자는 AI 데이터센터 수요와 ESS 수요 축에서")):
        if g.untag(text) != want:
            out.append(f"  [이름표] {text!r} → {g.untag(text)!r} (기대 {want!r})")
    data = g.normalize_fields({"title": "t", "battery_implication": "[공급 측]에서는 여유롭죠.", "sections": [{"heading": "h", "body": "[EV 수요] 관점입니다."}]})
    if "[" in data["battery_implication"] + data["sections"][0]["body"]:
        out.append(f"  [이름표] 발행 직전에 풀어야 합니다: {data['battery_implication']} {data['sections'][0]['body']}")
    return out
