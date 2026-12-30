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
            "glossary": [], "evidence": {"last_lines": [f"{last} 네 고맙습니다"], "last_times": [last]}, **kw}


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
                              ("제목이(가) 한국어가 아님", _report(2, "19:40", "부채 414% 증가", title="Brazil-Argentina Diplomatic Rift")),
                              ("요약이(가) 한국어가 아님", _report(2, "19:40", "부채 414% 증가", summary="Ties are severely strained.")),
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
        order = [g.together_models(held, prime) for held, prime in ((False, False), (True, False), (False, True), (True, True))]
        if order != [[s1, g.PAST_MODEL, main], [s1, g.PAST_MODEL], [s1, main], [s1]]:
            out.append(f"  [맡길 순서] 예비 → 지난 영상용 → 주력. 붐비면 주력을 빼고, 배터리를 직접 다룬 영상은 지난 영상용에게 맡기지 않습니다: {order}")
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
        # 줄에서 꺼내기 — 지난 영상용 모델은 아래 check_past_model 에서 본다
        _limits(g)
        g._MODEL_SPENT.add(g.PAST_MODEL)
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


def check_past_model() -> list[str]:
    """지난 영상만 한 편씩 맡기는 모델 — 끝까지 본 것이 확인된 글만 쓰고, 어긋난 영상은 다른 모델에게 넘긴다."""
    import contextlib
    import io
    import generate_report as g
    import run_pipeline as R
    import video_budget as vb
    from regression_yield import _keep_limits, _limits
    out: list[str] = []
    back = _keep_limits(g)
    saved = {n: getattr(g, n) for n in ("_get_client", "MIN_CALL_GAP_SEC", "_retry_delay", "GEMINI_MODEL_PIN", "VIDEO_LAYER")}
    boxes = (g._resting, g._lent)
    held = [set(b) for b in boxes]
    past, sent = g.PAST_MODEL, []

    def run(answer, late=True, model=past):
        _limits(g)
        sent.clear()

        def call(model, contents, config):
            sent.append((model, config))
            if isinstance(answer, Exception):
                raise answer
            return NS(text=json.dumps({"videos": [answer]}, ensure_ascii=False), usage_metadata=None, model_version=model)
        g._get_client = lambda: NS(models=NS(generate_content=call))
        meta = {**_video("A", 40), "late": late}
        try:
            got = g.look_together([meta], model)[0]
        except g.InsufficientContext as exc:
            got = exc
        return meta, got
    try:
        g.MIN_CALL_GAP_SEC, g._retry_delay, g.GEMINI_MODEL_PIN, g.VIDEO_LAYER = 0, (lambda msg, default: 0), "", "transcript"
        for b in boxes:
            b.clear()
        g._MODEL_BLOCKED.clear()
        lines = ["엔비디아와 SK그룹이 5억 달러 규모로 손을 잡았습니다.", "뒤이어 배경을 차근차근 설명하죠.", "시장은 이 소식을 반겼는데요.", "다음 분기 실적까지 지켜볼 필요가 있습니다."] * 2
        good = {**_report(1, "39:30", "SK그룹 5억 달러(713조 원) 협력"), "sections": [{"heading": f"소제목 {i}", "body": lines} for i in range(3)],
                "amounts": [{"said": "5,억 달러 713조원", "means": "5억 달러(713조 원)"}]}
        with contextlib.redirect_stderr(io.StringIO()):
            meta, got = run(good)
            cfg = sent[0][1]
            level = str(getattr(cfg.thinking_config.thinking_level, "value", cfg.thinking_config.thinking_level)).lower() if cfg.thinking_config else ""
            item = cfg.response_schema.properties["videos"].items.properties
            if cfg.max_output_tokens < 65536:
                out.append(f"  [답의 길이] 생각한 몫도 여기서 빠진다 — 모자라면 긴 방송의 글이 쓰다 잘립니다: {cfg.max_output_tokens}")
            if list(item["evidence"].properties) != ["last_lines", "last_times"]:
                out.append(f"  [응답의 틀] 자막의 끝 줄을 통째로 받아야 합니다: {list(item['evidence'].properties)}")
            if sent[0][0] != past or level != "high" or "amounts" not in item or item["sections"].min_items != 4 or not item["sections"].items.properties["body"].min_items:
                out.append(f"  [묻는 방식] 깊이 생각하게 하고, 본문은 문장 목록·금액은 자막 그대로 받아야 합니다: {sent[0][0]} {level!r} {sorted(item)}")
            if not isinstance(got, dict) or got["sections"][0]["body"].count("5,000억 달러") != 2 or "amounts" in got or got.get("_with") or got["_by"] != past:
                out.append(f"  [자막이 빠뜨린 000] '5,억 달러'는 5,000억 달러로 올려야 합니다: {got if not isinstance(got, dict) else got['sections'][0]['body'][:60]}")
            # 구글이 붐벼 예비 모델이 한 편만 볼 때도 본문을 문장 목록으로 받는다 — 여러 편용 틀로 물으면 짧게 쓴다
            meta, got = run(good, model=g.SPARE_MODELS[0])
            item = sent[0][1].response_schema.properties["videos"].items.properties
            if sent[0][0] != g.SPARE_MODELS[0] or "amounts" not in item or item["sections"].min_items != 4 or not isinstance(got, dict) or got["_by"] != g.SPARE_MODELS[0]:
                out.append(f"  [예비 모델이 한 편만] 한 편용 틀로 물어야 합니다: {sent[0][0]} {sorted(item)}")
            # 이 모델에게는 시각 없는 음성 인식본이 갈 때가 있다 — 날짜·이름을 잘못 들은 곳이 섞여 쓰지 않는다
            for times in ([], ["04:18 네"], ["N/A"], ["네 감사합니다"]):
                meta, got = run({**good, "evidence": {"last_lines": times, "last_times": times}})
                if not isinstance(got, g.TryAgain) or meta.get("alone") or g.fits_past(meta) or not g.goes_with([], meta, g.SPARE_MODELS[0]):
                    out.append(f"  [시각이 맞지 않는 답 {times}] 버리고, 다른 모델에게 넘겨야 합니다: {got}")
            meta, got = run({**good, "amounts": [{"said": "100억 달러 136조원", "means": "100억 달러(136조 원)"}]})
            if not isinstance(got, g.TryAgain):
                out.append("  [맞지 않는 두 금액] 바로잡았다는 값끼리 어긋나면 올리지 않아야 합니다")
            meta, got = run(RuntimeError("503 UNAVAILABLE"))
            if not isinstance(got, g.TryAgain) or not g.fits_past(meta) or g._crowd or g._recent or len(g._past_tries) != len(sent):
                out.append(f"  [붐빔] 주력 모델이 쉴지 정하는 데 섞지 말고, 영상 탓으로 남기지도 않아야 합니다: {len(sent)}번 {list(g._crowd)}")
            meta, got = run(RuntimeError("400 not accessible"))
            if not isinstance(got, g.TryAgain) or g.fits_past(meta):
                out.append("  [열리지 않는 영상] 다른 모델에게 넘겨야 합니다")
            # 회원 전용 영상 — 2026-12-24 에는 다른 모델에게 또 물었고, 묶음에 섞여 다른 두 편까지 실행마다 헛돌게 했다
            meta, got = run(RuntimeError("403 PERMISSION_DENIED. The caller does not have permission"))
            if isinstance(got, g.NotAttempted) or not isinstance(got, g.InsufficientContext) or len(sent) != 1:
                out.append(f"  [회원 전용] 어느 모델로도 열리지 않으니 한 번 묻고 기록으로 남겨야 합니다: {got!r} 요청 {len(sent)}번")
            meta, got = run(RuntimeError("403 PERMISSION_DENIED. The caller does not have permission"), late=False)
            if not isinstance(got, g.TryAgain):
                out.append(f"  [회원 전용] 새 영상은 설명글로라도 볼 수 있게 주력 모델에게 넘겨야 합니다: {got!r}")
        # 맡겨도 되는 영상
        for what, m, want in (("지난 영상", _video("A", 40), True), ("70분대 마감시황", _video("A", 73), True), ("새 영상", {**_video("A", 40), "late": False}, True),
                              ("아주 긴 영상", _video("A", g.PAST_MAX_MIN + 1), False), ("길이를 모름", _video("A", 0), False)):
            _limits(g)
            if g.fits_past(m) is not want:
                out.append(f"  [{what}] 지난 영상용 모델에게 {'맡겨야' if want else '맡기지 말아야'} 합니다")
        _limits(g, missed=1)
        if g.fits_past(_video("V", 40)):
            out.append("  [자막이 확인되지 않던 영상] 다시 맡겨도 헛돕니다")
        # 줄에서 꺼내기: 한 편씩, 배터리를 직접 다룬 것은 빼고, 못 맡길 한 편 때문에 뒤가 서지 않게
        _limits(g)
        g._lent.update(g.SPARE_MODELS)
        a, line = _video("A", 25), deque([_video("B", 20, channel="나")])
        if R._team_up(line, a, True, lambda v: False) != ([a], past) or len(line) != 1:
            out.append("  [한 편씩] 주력 모델이 쉬는 때에도 지난 영상용 모델에게 한 편을 맡겨야 합니다")
        new = {**_video("새", 12), "late": False, "prime": True}
        if R._team_up(line, new, True, lambda v: False) != ([new], past) or len(line) != 1:
            out.append("  [새 영상] 주력 모델이 볼 수 없을 때는 배터리 영상이라도 지난 영상용 모델이 한 편씩 바로 보아야 합니다")
        # 지난 영상용 모델이 못 보는 영상 — 예비 모델이 곧 끝나면 기다렸다 맡긴다. 지나치면 그보다 오래된 영상까지 이번에 못 본다
        line = deque([_video("Z", 200, channel="나")])       # 함께 담을 수 없는 영상
        for what, m in (("배터리를 직접 다룬 것", {**a, "prime": True}), ("긴 방송", _video("김", g.PAST_MAX_MIN + 5))):
            g._lent.update(g.SPARE_MODELS)
            if R._team_up(line, m, True, lambda v: False) is not None:
                out.append(f"  [{what}] 일하고 있는 예비 모델이 끝나기를 기다려야 합니다")
            g._lent.clear()
            if R._team_up(line, m, True, lambda v: False) != ([m], g.SPARE_MODELS[0]) or len(line) != 1:
                out.append(f"  [{what}] 함께 담을 것이 없어도 한 편만 예비 모델에게 맡겨야 합니다")
            g._lent.clear()
            g._resting.update(g.SPARE_MODELS)
            if R._team_up(line, m, True, lambda v: False) != ([m], ""):
                out.append(f"  [{what}] 맡길 모델이 없으면 기다리지 말아야 합니다")
            g._resting.clear()
            if R._team_up(line, m, False, lambda v: False) != ([m], ""):
                out.append(f"  [{what}] 주력 모델이 볼 수 있으면 예비 모델의 몇 안 되는 몫을 한 편에 쓰지 않습니다")
        if R._team_up(line, {**_video("김", g.PAST_MAX_MIN + 5), "alone": True}, True, lambda v: False)[1]:
            out.append("  [한 번 어긋난 영상] 주력 모델이 봐야 합니다")
        # 언제까지 맡기나
        for what, setup in (("하루 한도 소진", lambda: g._MODEL_SPENT.add(past)), ("몫을 다 씀", lambda: _limits(g, {past: vb.DAILY_REQUESTS[past] - vb.reserved(past)})),
                            ("붐빔", lambda: g._past_tries.extend([True] * g.PAST_BAD + [False] * (g.PAST_OF - g.PAST_BAD))), ("화면·음성으로 볼 때", lambda: setattr(g, "VIDEO_LAYER", "av"))):
            _limits(g)
            setup()
            if g.past_model():
                out.append(f"  [{what}] 더 맡기지 않아야 합니다")
            g.VIDEO_LAYER = "transcript"
        _limits(g)
        g._past_tries.extend([True] * (g.PAST_BAD - 1) + [False] * (g.PAST_OF - g.PAST_BAD + 1))
        if g.past_model() != past or vb.RESERVED[past] < 20:
            out.append("  [평소] 몇 번 실패한 것으로는 멈추지 말고, 투자 거장·선별이 쓸 몫은 남겨야 합니다")
        # 어긋난 영상은 따로 기억한다(실행이 끝나면 backlog.json 에 남는다)
        vb.note_no_text(g.day_budget(), "A", "not_past")
        if vb.no_text(g.day_budget(), "A") or g.fits_past(_video("A", 40)) or not g.fits_past(_video("B", 40)):
            out.append("  [기억] 자막이 없다는 기록과 섞지 말아야 합니다 — 주력 모델은 그 영상을 볼 수 있습니다")
    finally:
        for n, v in saved.items():
            setattr(g, n, v)
        back()
        for b, old in zip(boxes, held):
            b.clear()
            b.update(old)
    return out


def check_teams_in_queue() -> list[str]:
    """줄 세우기 — 새 영상은 늘 한 편씩 먼저, 지난 영상만 묶고, 한 편의 실패가 다른 편을 끌고 가지 않고, 지나친 영상보다 오래된 것은 열지 않는다."""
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
    metas = [{"video_id": "새1", "published": "2026-12-28"}, {"video_id": "새2", "published": "2026-12-27"},
             *({"video_id": f"옛{i}", "late": True, "published": f"2026-12-{20 - i}"} for i in range(1, 4))]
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
    line = [{"video_id": f"옛{i}", "late": True, "published": f"2026-12-{20 - i}"} for i in (1, 3, 4, 5)]
    got, why = drive(line, one_at_a_time, hold="붐빔", workers=3, after=lambda: (time.sleep(0.03), lent.__setitem__(0, False)))
    if set(got) != {"옛1", "옛3", "옛4", "옛5"}:
        out.append(f"  [기다렸다 잇기] 예비 모델이 하나 끝나면 다음 묶음을 맡겨야 합니다: {sorted(got)}")
    got, _ = drive(line, lambda *a: None, hold="붐빔")
    if got:
        out.append("  [기다렸다 잇기] 기다릴 것이 없으면 멈추지 말고 지나쳐야 합니다")
    # 주력 모델의 하루 몫이 끝나면 새 영상도 지난 영상도 다른 모델 몫으로 이어 간다. 한 번 접은 뒤에는 다시 열 수 있다고 나와도 돌아가지 않는다.
    # 다른 모델도 못 보는 영상(prime)을 지나치면 같은 날 영상까지만 본다 — 그보다 오래된 것을 열면 앞지르는 것이다(2026-12-28 까지는 이어 갔다)
    def after_quota(line, back=(), workers=1, can=lambda opened: False):
        """back: 한 번 어긋나 줄 끝에 다시 끼워 넣을 영상 · can: 주력 모델이 열 수 있다고 답하는 때"""
        opened, stop, queue, again = [], {}, deque(line), set(back)
        for meta, looked in R.open_ahead(queue, lambda m: opened.append("주력"), can_open=lambda: can(opened), has_text=lambda v: False,
                                         time_left=lambda: True, stop=stop, workers=workers, why=lambda: "한도 소진",
                                         team_up=lambda q, m, held, h: ([m], "" if m.get("prime") or not held else "다른"),
                                         together=lambda team, model: opened.append(team[0]["video_id"]) or [team[0]["video_id"]]):
            looked()
            if meta["video_id"] in again:
                again.discard(meta["video_id"])
                queue.append(meta)
        return opened, stop

    def m(vid, day, **k):
        return {"video_id": vid, "published": f"2026-12-{day}", "late": vid[0] == "옛", **k}
    opened, stop = after_quota([m("새1", 28), m("새2", 27), m("옛1", 20), m("옛2", 19, prime=True), m("옛3", 19), m("옛4", 18)])
    if opened != ["새1", "새2", "옛1", "옛3"] or stop != {"why": "한도 소진", "late": "한도 소진"}:
        out.append(f"  [주력 모델의 몫이 끝난 뒤] 다른 모델이 볼 수 있는 데까지, 지나친 영상과 같은 날까지만 봐야 합니다: {opened} {stop}")
    opened, stop = after_quota([m("새2", 28, prime=True), m("새1", 27), m("새0", 26, prime=True), m("옛1", 20)], can=bool)
    if opened != ["새1"]:
        out.append(f"  [새 영상을 지나친 뒤] 볼 수 있는 새 영상만 이어서 보고, 지난 영상은 열지 않아야 합니다: {opened}")
    opened, stop = after_quota([m("옛1", 20), m("옛0", 21, prime=True)], back=["옛1"], workers=2)
    if opened != ["옛1"]:
        out.append(f"  [다시 끼운 영상] 그 사이 더 최근 영상을 지나쳤으면 다시 열지 않아야 합니다: {opened}")
    # 함께 담을 영상은 줄에서 이어지는 것만 — 담지 못하는 영상을 건너뛰고 더 오래된 것을 끌어오지 않는다
    import generate_report as g
    from regression_yield import _keep_limits, _limits
    back, lent = _keep_limits(g), set(g._lent)
    try:
        _limits(g)
        g._lent.clear()
        film = lambda vid, day, minutes, ch: {**_video(vid, minutes, channel=ch), "published": f"2026-12-{day}", "late": True}  # noqa: E731
        for what, rest, want in (("바로 이어짐", [film("B", 18, 30, "나"), film("C", 11, 30, "다")], ["A", "B", "C"]), ("긴 방송이 가로막음", [film("X", 19, 200, "나"), film("C", 18, 30, "다")], ["A"]),
                                 ("같은 날의 긴 방송", [film("X", 19, 200, "나"), film("C", 19, 30, "다"), film("D", 18, 30, "라")], ["A", "C"])):
            queue = deque(rest)
            team, model = R._team_up(queue, film("A", 20, 30, "가"), False, lambda v: False)
            if [x["video_id"] for x in team] != want or len(queue) != len(rest) + 1 - len(want):
                out.append(f"  [함께 담기 · {what}] {want} 이어야 합니다: {[x['video_id'] for x in team]} {model}")
            g._lent.clear()
    finally:
        back()
        g._lent.clear()
        g._lent.update(lent)
    # 주력 모델이 열 수 있으면 새 영상은 다른 모델에게 묻지 않는다
    asked: list = []
    for meta, looked in R.open_ahead(deque([{"video_id": "새1"}, {"video_id": "옛1", "late": True}]), lambda m: None, can_open=lambda: True, has_text=lambda v: False,
                                     time_left=lambda: True, stop={}, workers=1, team_up=lambda q, m, held, h: asked.append(m["video_id"]) or ([m], ""),
                                     together=None):
        looked()
    if asked != ["옛1"]:
        out.append(f"  [평소의 새 영상] 주력 모델이 바로 보아야 합니다: {asked}")
    return out


def check_long_talk_to_spare() -> list[str]:
    """두 시간이 넘는 방송과 주력 모델이 확인에 실패한 영상 — 새 영상이든 지난 영상이든 끝까지 읽어 내는 예비 모델이 먼저 본다. 예비 모델이 없거나 한 번 어긋났으면 주력 모델이 본다.

    2026-12-24 다섯 시간 방송은 주력 모델이 열세 번 보고도 끝을 짚지 못했는데 예비 모델은 한 번에 읽었다.
    """
    import generate_report as g
    import run_pipeline as R
    from regression_yield import _keep_limits, _limits
    out: list[str] = []
    back, lent, rest, spare = _keep_limits(g), set(g._lent), set(g._resting), g.SPARE_MODELS
    short = lambda v: {**_video(v, 40), "published": "2026-12-01", "late": True}  # noqa: E731
    try:
        for late, mins in ((True, 309), (False, 309), (True, 72), (False, 72)):
            who = ("지난 영상" if late else "새 영상") + (" · 주력 모델이 놓친 72분" if mins == 72 else " · 다섯 시간")
            long = {**_video("L", mins), "published": "2026-12-20", "late": late}
            missed = {"L": 1} if mins == 72 else {}

            def fresh(used=None):
                _limits(g, used)
                g._day_budget["no_text"] = dict(missed)
            fresh()
            g._lent.clear()
            g._resting.clear()
            line = deque([short("B")])
            if R._team_up(line, long, False, lambda v: False) != ([long], spare[0]) or len(line) != 1 or g._lent != {spare[0]}:
                out.append(f"  [{who} · 긴 방송] 주력 모델이 한가해도 예비 모델이 혼자 맡아야 합니다: {g._lent}")
            if R._team_up(line, long, False, lambda v: False) != ([long], spare[1]):
                out.append(f"  [{who} · 첫 예비 모델이 일하는 중] 다른 예비 모델에게 맡겨야 합니다")
            if R._team_up(line, long, False, lambda v: False) is not None:
                out.append(f"  [{who} · 예비 모델이 모두 일하는 중] 끝나기를 기다려야 합니다")
            g._lent.clear()
            if R._team_up(line, {**long, "alone": True}, False, lambda v: False) != ([{**long, "alone": True}], ""):
                out.append(f"  [{who} · 한 번 어긋난 긴 방송] 주력 모델이 봐야 합니다")
            fresh(dict.fromkeys(spare, 20))
            if R._team_up(line, long, False, lambda v: False) != ([long], ""):
                out.append(f"  [{who} · 예비 모델의 몫이 끝남] 주력 모델이 봐야 합니다")
            fresh()
            seen: list = []
            for meta, looked in R.open_ahead(deque([long]), lambda m: seen.append("주력"), can_open=lambda: True, has_text=lambda v: False, time_left=lambda: True, stop={},
                                             workers=1, late_hold=lambda: "", team_up=R._team_up, together=lambda team, model: seen.append(model) or [{}]):
                looked()
            if seen != [spare[0]]:
                out.append(f"  [{who} · 여는 곳] 긴 방송을 예비 모델에게 넘기지 않았습니다: {seen}")
            g._lent.clear()
        new = {**_video("N", g.LONG_TALK_MIN), "published": "2026-12-28", "late": False}
        _limits(g)
        if g.spare_first(new) or g.spare_first({"video_id": "모름"}):
            out.append("  [두 시간 안쪽 · 길이를 모름] 처음에는 주력 모델이 봐야 합니다 — 예비 모델은 하루 20회뿐입니다")
    finally:
        back()
        for box, old in ((g._lent, lent), (g._resting, rest)):
            box.clear()
            box.update(old)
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


def check_long_body() -> list[str]:
    """긴 본문은 문장 끝에서 두 문단으로 나누고, 자막이 000 을 빠뜨린 금액은 채운다."""
    import figures
    import generate_report as g
    out = []
    long = " ".join(f"{i}번째로 기준금리는 연 3.75%에서 멈췄고 시장은 그 뒤를 차분히 지켜보고 있습니다." for i in range(1, 9))
    html = g._paras(long)
    if html.count("<p>") != 2 or html.replace("</p><p>", " ") != f"<p>{long}</p>":
        out.append(f"  [두 문단] 문장 끝에서 둘로 나누고 글자는 그대로여야 합니다: {html[:120]}")
    if g._paras("짧은 글입니다. 두 문장이죠.") != "<p>짧은 글입니다. 두 문장이죠.</p>" or "&lt;b&gt;" not in g._paras("<b>굵게</b>입니다."):
        out.append("  [두 문단] 짧은 글은 그대로 두고, 태그 글자는 풀어 적어야 합니다")
    for text, said, want in (
            ("협력은 5억 달러 규모입니다.", ["5,억 달러 713조원"], "협력은 5,000억 달러 규모입니다."),
            ("투자금은 1조 5억 원이죠.", ["1조 5,억 원"], "투자금은 1조 5,000억 원이죠."),
            ("35억 달러와 5억 달러", ["5,억 달러"], "35억 달러와 5,000억 달러"),
            ("5,000억 달러 규모입니다.", ["5,억 달러"], "5,000억 달러 규모입니다."),
            ("5억 달러를 들였습니다.", ["5,억 달러", "5억 달러"], "5억 달러를 들였습니다."),       # 온전한 '5억'도 따로 말했다
            ("10억 달러를 넣었습니다.", ["10억 달러"], "10억 달러를 넣었습니다.")):
        if figures.fill_zeros(text, said) != want:
            out.append(f"  [빠진 000] {text!r} + {said} → {figures.fill_zeros(text, said)!r} (기대 {want!r})")
    for text, odd in (("1,500달러 규모의 자사주 매입", True), ("1,500억 달러 규모의 자사주 매입", False), ("5만 달러 규모의 후원", True), ("40% 하향, 1,500달러 자사주 매입", True), ("3조 원 자사주 매입", False), ("300만 달러 규모의 투자", False),
                      ("2억 원 규모의 계약", False), ("100원어치를 팔면", False), ("비트코인 45,000달러를 지켰다", False)):
        if bool(figures.tiny(text)) is not odd:
            out.append(f"  [단위가 빠진 금액] {text!r} 를 {'이상하다고' if odd else '그대로'} 보아야 합니다")
    for text, odd in (("신규 30곳을 포함해 총 9곳이 대상입니다.", True), ("신규 30개와 기존 6개를 포함해 총 36개 기업이죠.", False),
                      ("5조 원을 포함해 모두 30조 원을 씁니다.", False), ("1,200억 원을 포함해 총 3조 원입니다.", False), ("2조 원을 포함한 총 3,000억 원", True)):
        if bool(figures.part_over_whole(text)) is not odd:
            out.append(f"  [일부와 전체] {text!r} 를 {'이상하다고' if odd else '그대로'} 보아야 합니다")
    return out
