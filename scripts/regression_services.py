"""회귀 검사 — 외부 공급자·알림·워크플로 배선(텔레그램, GitHub Models, NVIDIA/Gemini 키, 워크플로 권한·재시도).

실행은 test_keywords.py 가 이 파일의 check_* 함수를 자동으로 모아 돌린다(수동 목록 없음).
"""
from __future__ import annotations

import re


# API 키 없는 예비 추론 경로(GitHub Models).
# 가장 중요한 성질은 '잘 되는 것'이 아니라 <없거나 실패해도 지금보다 나빠지지 않는 것>이다.
# Gemini 한도가 바닥나면 넘어가고, 예비도 막히면 예전처럼 QuotaExhausted 로 끝나야 한다.
def check_gh_fallback() -> list[str]:
    import json as _json
    import os
    import gh_models as G
    import generate_report as GR
    was_enabled = G.ENABLED
    G.ENABLED = True          # 기본값은 꺼짐이다 — 이 검사는 켜진 경로의 동작을 본다

    out = []
    saved = {k: os.environ.get(k) for k in ("GITHUB_TOKEN", "GH_TOKEN")}
    saved_gap = GR.MIN_CALL_GAP_SEC
    # import 가 finally 안쪽에서 쓰이는 이름을 만든다. 실패하면 finally 가
    # UnboundLocalError 를 내면서 <진짜 원인>을 덮어, 검사 전체가 정체불명의
    # 크래시로 끝난다(2026-10-28 에 requests 미설치로 실제로 그랬다).
    try:
        import requests
    except ModuleNotFoundError:
        return ["  [requests 미설치 — 이 검사를 건너뜁니다] pip install -r requirements.txt"]
    saved_post = requests.post
    try:
        GR.MIN_CALL_GAP_SEC = 0
        for k in ("GITHUB_TOKEN", "GH_TOKEN"):
            os.environ.pop(k, None)

        # 토큰이 없으면 조용히 비활성 — 호출자는 원래 오류를 그대로 받는다
        G._fails = 0
        if G.available():
            out.append("  [토큰 없으면 비활성이어야 함] available()=True")
        if GR._fallback("p", "테스트") is not None:
            out.append("  [토큰 없으면 None 이어야 함] _fallback 이 값을 돌려줬습니다")

        # 토큰이 있으면 응답을 정상 파싱한다
        os.environ["GITHUB_TOKEN"] = "ghs_dummy"
        G._fails = 0

        class _Ok:
            status_code = 200
            text = '{"choices":[{"message":{"content":"{\\"ok\\":1}"}}]}'

            def json(self):
                return _json.loads(self.text)

        requests.post = lambda *a, **k: _Ok()
        if G.generate("p") != '{"ok":1}':
            out.append("  [정상 응답을 그대로 돌려줘야 함] 파싱 결과가 다릅니다")

        # 403(워크플로 권한 누락)이면 조용히 물러나 원래 오류가 살아나야 한다
        class _Denied:
            status_code = 403
            text = '{"message":"Resource not accessible by integration"}'

            def json(self):
                return _json.loads(self.text)

        requests.post = lambda *a, **k: _Denied()
        G._fails = 0
        try:
            G.generate("p")
            out.append("  [403 이면 GHModelsUnavailable 이어야 함] 예외가 안 났습니다")
        except G.GHModelsUnavailable:
            pass

        # 연속 실패하면 스스로 접는다(같은 이유로 매번 시간 버리지 않도록)
        G._fails = G.FAIL_LIMIT
        if G.available():
            out.append("  [연속 실패 후에는 접어야 함] available()=True")
    finally:
        G.ENABLED = was_enabled
        requests.post = saved_post
        GR.MIN_CALL_GAP_SEC = saved_gap
        G._fails = 0
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return out


# 워크플로에 권한 한 줄이 없으면 예비 경로는 403 으로 전부 실패한다.
# 코드만 있고 권한이 빠지는 조합이 가장 알아채기 어렵다.
# 텔레그램 알림이 <이차전지와 연결되는 글만> 보내는가, 그리고 <커밋 뒤>에 도는가.
#
# 두 번째가 특히 중요하다. 커밋 앞에서 보내면, 커밋이나 push 가 실패한 날
# 존재하지 않는 리포트 링크를 대화방에 뿌리게 된다.
# 시크릿이 없는 저장소에서도 파이프라인이 멀쩡히 끝나야 한다는 것도 함께 고정한다.
def check_telegram() -> list[str]:
    import os
    from pathlib import Path
    import telegram_notify as tg

    out = []
    rows = [
        {"id": "a", "relation": "direct", "title": "t", "summary": "s",
         "channel": "c", "date": "2026-09-01", "url": "a.html", "video": "v"},
        {"id": "b", "relation": "context", "title": "t", "summary": "s",
         "channel": "c", "date": "2026-09-02", "url": "b.html", "video": "v"},
        {"id": "c", "relation": "indirect", "title": "t", "summary": "s",
         "channel": "c", "date": "2026-09-03", "url": "c.html", "video": "v"},
    ]

    sent: list[str] = []
    orig_call, orig_sleep = tg._call, tg.time.sleep
    keep = {k: os.environ.get(k) for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")}
    try:
        tg.time.sleep = lambda _s: None

        # ① 시크릿이 없으면 아무것도 보내지 않고, 예외도 내지 않는다
        for k in keep:
            os.environ.pop(k, None)
        tg._call = lambda m, p: out.append("  [시크릿 없이 전송 시도함] 네트워크를 건드렸습니다")
        if tg.send_reports(rows) != 0:
            out.append("  [시크릿 없으면 0건] 0이 아닌 값을 돌려줬습니다")

        # ② 시크릿이 있으면 direct/indirect 만 나간다 (context 는 배터리 무관)
        os.environ["TELEGRAM_BOT_TOKEN"] = "t"
        os.environ["TELEGRAM_CHAT_ID"] = "1"
        tg._call = lambda m, p: sent.append(p["text"]) or {}
        tg.send_reports(rows)
        if len(sent) != 2:
            out.append(f"  [direct·indirect 2건만 발송] {len(sent)}건 나갔습니다")
        if any("b.html" in t for t in sent):
            out.append("  [context 는 제외] 배터리와 무관한 글이 나갔습니다")

        # ③ 상한을 넘으면 <최신> 것을 남긴다 (입력은 오래된 것부터)
        sent.clear()
        many = [dict(rows[0], id=str(i), url=f"{i}.html") for i in range(5)]
        tg.MAX_PER_RUN, cap = 2, tg.MAX_PER_RUN
        tg.send_reports(many)
        tg.MAX_PER_RUN = cap
        if not (len(sent) == 2 and "3.html" in sent[0] and "4.html" in sent[1]):
            out.append("  [상한 초과 시 최신 것을 남김] 오래된 쪽이 남았습니다")
    finally:
        tg._call, tg.time.sleep = orig_call, orig_sleep
        for k, v in keep.items():
            os.environ[k] = v if v is not None else os.environ.pop(k, "")
            if not v:
                os.environ.pop(k, None)

    # ④ 알림 단계는 커밋 <뒤>에 온다 — 사이트에 올라간 것만 알려야 한다
    wf = (Path(__file__).resolve().parent.parent
          / ".github/workflows/archive.yml").read_text(encoding="utf-8")
    commit_at, notify_at = wf.find("Commit new reports"), wf.find("Notify Telegram")
    if notify_at < 0:
        out.append("  [archive.yml 에 텔레그램 알림 단계] 사라졌습니다")
    elif notify_at < commit_at:
        out.append("  [알림은 커밋 뒤] 커밋 앞으로 옮겨져 죽은 링크가 나갈 수 있습니다")
    if "TELEGRAM_BOT_TOKEN" not in wf:
        out.append("  [알림 단계에 TELEGRAM_BOT_TOKEN 전달] 사라졌습니다")

    # ⑤ 무엇이 새로 나왔는지 파이프라인이 넘겨 주는가 (알림이 읽는 통로)
    rp = (Path(__file__).resolve().parent / "run_pipeline.py").read_text(encoding="utf-8")
    if "new_ids" not in rp:
        out.append("  [run_pipeline 이 new_ids 를 기록] 사라져 알림이 보낼 것을 못 찾습니다")
    return out


# 카드의 📨 버튼이 리포트 <전문>을 보내는가.
#
# 목록 알림은 제목·요약만 보내지만 이 경로는 01~08 을 통째로 옮긴다.
# 발행 HTML 을 정규식으로 읽는 구조라, 렌더러가 바뀌면 조용히 0섹션이 되어
# '보냈다'는 말만 남고 알맹이가 빈 메시지가 나간다. 실제 발행물로 고정한다.
def check_send_report() -> list[str]:
    from pathlib import Path
    import send_report as sr
    import telegram_notify as tg
    from build_index import load_existing
    from config import NEWS_DIR

    out = []
    # ① 실제 발행물에서 섹션이 실제로 뽑히는가 (최근 것 몇 건)
    checked = 0
    for r in load_existing()[:5]:
        f = NEWS_DIR / r.get("url", "")
        if not f.exists():
            continue
        checked += 1
        secs = sr.extract_sections(f.read_text(encoding="utf-8"))
        if len(secs) < 4:
            out.append(f"  [발행물에서 01~08 을 읽어야 함] {r['id']} → {len(secs)}섹션")
            continue
        nums = [n for n, _, _ in secs]
        if "01" not in nums or "08" not in nums:
            out.append(f"  [01 핵심 개요·08 용어 사전이 있어야 함] {r['id']} → {nums}")
        if any(not lines for _, _, lines in secs):
            out.append(f"  [본문이 빈 섹션이 있음] {r['id']}")
        # ② 유튜브 링크가 반드시 들어간다
        body = "\n".join(tg.split_message(sr.build_message(r, secs)))
        if r.get("video") and r["video"] not in body:
            out.append(f"  [유튜브 링크가 빠짐] {r['id']}")
        if "<b>01." not in body:
            out.append(f"  [섹션 번호·제목이 빠짐] {r['id']}")
    if not checked:
        out.append("  [검사할 발행물을 못 찾음]")

    # ③ 메시지 상한(4096자)을 넘는 조각이 나오면 전송이 통째로 거부된다
    long_parts = ["가" * 5000, "나" * 300, "다" * 4000]
    chunks = tg.split_message(long_parts)
    if any(len(c) > tg.MAX_CHARS for c in chunks):
        out.append(f"  [한 메시지가 {tg.MAX_CHARS}자를 넘으면 안 됨] "
                   f"→ {[len(c) for c in chunks]}")
    if "".join(chunks).count("가") != 5000:
        out.append("  [나눠 보내면서 글자가 사라짐]")

    # ④ 권한은 워크플로가 지킨다 — 소유자가 연 이슈만 처리
    wf = (Path(__file__).resolve().parent.parent
          / ".github/workflows/send-report.yml").read_text(encoding="utf-8")
    if "github.event.issue.user.login == github.repository_owner" not in wf:
        out.append("  [소유자가 연 이슈만 처리해야 함] 조건이 사라졌습니다")
    if "[전송]" not in wf:
        out.append("  [제목 '[전송]' 으로 거르는 조건] 사라졌습니다")

    # ⑤ 사이트 버튼이 즐겨찾기 <왼쪽>에 있는가 (요청한 자리다)
    js = (Path(__file__).resolve().parent.parent
          / "site/assets/app.js").read_text(encoding="utf-8")
    tg_at, fav_at = js.find('icon-btn tg'), js.find('icon-btn fav')
    if tg_at < 0:
        out.append("  [카드에 텔레그램 버튼] 사라졌습니다")
    elif tg_at > fav_at:
        out.append("  [텔레그램 버튼은 즐겨찾기 왼쪽] 순서가 바뀌었습니다")
    if "requestSend" not in js:
        out.append("  [버튼 동작(requestSend)] 사라졌습니다")
    return out


def check_summarize_url_has_fallbacks() -> list[str]:
    from pathlib import Path
    wf = (Path(__file__).resolve().parent.parent
          / ".github/workflows/summarize-url.yml").read_text(encoding="utf-8")
    out = []
    for name in ("GEMINI_API_KEY_2:", "GITHUB_TOKEN:", "NVIDIA_API_KEY:",
                 "NVIDIA_API_KEY_2:"):
        if name not in wf:
            out.append(f"  [URL 요약도 {name[:-1]} 를 받아야 함] archive.yml 에만 있습니다")
    if "models: read" not in wf:
        out.append("  [URL 요약도 models: read 권한이 있어야 함] "
                   "없으면 GITHUB_TOKEN 을 넘겨도 GitHub Models 가 거부합니다")
    return out


#
# 둘은 한 쌍이다. 끝까지 보기로 하면 하루 예산이 훨씬 빨리 닳으므로,
# 키를 더 넣어 벌충하지 못하면 발행이 오히려 줄어든다.
def check_multi_key_and_full_video() -> list[str]:
    import importlib
    import inspect
    import os
    from pathlib import Path
    import gemini_keys
    import video_budget as vb
    import generate_report as G

    out = []
    saved = {k: os.environ.get(k) for k in os.environ if "GEMINI" in k}
    try:
        for k in list(saved):
            os.environ.pop(k, None)
        os.environ["GEMINI_API_KEY"] = "k1"
        os.environ["GEMINI_API_KEY_2"] = "k2"
        os.environ["GEMINI_API_KEY_3"] = "k1"      # 같은 키 — 한도는 하나다
        gk = importlib.reload(gemini_keys)

        if gk.count() != 2:
            out.append(f"  [같은 키는 하나로 세야 함] {gk.count()}개로 셌습니다")
        if not gk.spend_and_rotate():
            out.append("  [첫 키가 바닥나면 다음 키로 가야 함] 더 못 간다고 했습니다")
        if gk.spend_and_rotate():
            out.append("  [키를 다 쓰면 False 여야 함] 아직 남았다고 했습니다")

        # 키가 하나도 없으면 0개 — 예전처럼 GEMINI_API_KEY 만 보던 경로도 살아야 한다
        for k in ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3"):
            os.environ.pop(k, None)
        gk = importlib.reload(gemini_keys)
        if gk.count() != 0 or gk.current() != "":
            out.append("  [키가 없으면 0개·빈 값] 그렇지 않습니다")
    finally:
        for k in ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3"):
            os.environ.pop(k, None)
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v
        importlib.reload(gemini_keys)

    # 영상 예산 — 상한 0 은 '끝까지'라는 뜻이고, 예산도 길이 전부를 잡아야 한다.
    # 여기서 0 을 '공짜'로 읽으면 하루 예산이 아무 일도 안 하게 된다.
    if vb.cost_minutes(7200, 0) != 120.0:
        out.append(f"  [상한 0 이면 길이 전부를 잡아야 함] {vb.cost_minutes(7200, 0)}")
    if vb.cost_minutes(7200, 40) != 40.0:
        out.append("  [상한이 있으면 그 값으로 잘라야 함]")
    if vb.cost_minutes(None, 0) <= 0:
        out.append("  [길이를 몰라도 0 분으로 잡으면 안 됨]")

    # 기본값이 '끝까지'인가 — 여기에 숫자가 다시 박히면 뒷부분을 또 잃는다
    if G.VIDEO_MAX_MINUTES != 0:
        out.append(f"  [영상은 기본이 끝까지여야 함] 지금 {G.VIDEO_MAX_MINUTES}분에서 끊깁니다")
    src = inspect.getsource(G._generate_from_video)
    if "end_offset" in src and "VIDEO_MAX_MINUTES > 0" not in src:
        out.append("  [상한이 없을 때는 end_offset 을 넣지 말아야 함]")

    # 쿼터로 접기 전에 키를 갈아타는가 (갈아타기가 빠지면 키를 넣어도 소용없다)
    gen = inspect.getsource(G._generate)
    if "rotate_key" not in gen:
        out.append("  [텍스트 한도 소진 시 키를 갈아타야 함] 갈아타기가 없습니다")
    vid = inspect.getsource(G._generate_from_video)
    if "rotate_key" not in vid:
        out.append("  [영상 한도 소진 시 키를 갈아타야 함] 갈아타기가 없습니다")

    # 전체 순서 — Gemini(텍스트 주경로) / Gemini 가 막히면 GitHub Models(꺼 둠) → NVIDIA.
    # 2026-11-15: NVIDIA 가 실전 크기에서 응답하지 못해 주경로에서 뺐다(사용자 지정).
    # 2026-12-07: OpenAI 는 쓰지 않는다(사용자 결정) — check_no_openai 가 고정한다.
    fb = inspect.getsource(G._fallback)
    if "nvidia_models" not in fb:
        out.append("  [NVIDIA 예비 경로] _fallback 에 연결이 없습니다")
    elif fb.find("gh_models.available") > fb.find("nvidia_models"):
        out.append("  [예비 경로 순서] GitHub Models → NVIDIA 순서가 아닙니다")
    if "nvidia_models" in gen:
        out.append("  [NVIDIA 는 주경로(_generate)에 있으면 안 됨] Gemini 보다 앞에서 시간을 씁니다 — _fallback 에서만 쓰세요")

    # 워크플로가 키들을 실제로 넘기는가
    wf = (Path(__file__).resolve().parent.parent
          / ".github/workflows/archive.yml").read_text(encoding="utf-8")
    for name in ("GEMINI_API_KEY_2:", "NVIDIA_API_KEY:", "NVIDIA_API_KEY_2:"):
        if name not in wf:
            out.append(f"  [워크플로가 {name[:-1]} 를 넘겨야 함] 사라졌습니다")
    return out


# OpenAI 는 2026-12-07 부터 쓰지 않는다(사용자 결정). 유일하게 과금되는 경로였고,
# 등록된 키는 인증에 실패하며 평가 실행을 40분 동안 붙잡기도 했다. 코드·워크플로
# 어디로도 다시 붙지 않게 고정한다 — 키를 넘기기만 해도 언젠가 실수로 쓰일 수 있다.
def check_no_openai() -> list[str]:
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    out = []
    if (root / "scripts/openai_models.py").exists():
        out.append("  [scripts/openai_models.py] 지운 모듈이 다시 생겼습니다")
    use = re.compile(r"^\s*(?:import|from)\s+openai(?:_models)?\b|api\.openai\.com", re.M)
    for py in sorted((root / "scripts").glob("*.py")):
        if py.name == Path(__file__).name:
            continue
        if use.search(py.read_text(encoding="utf-8")):
            out.append(f"  [{py.name}] OpenAI 를 부릅니다 — 쓰지 않기로 한 공급자입니다")
    for wf in sorted((root / ".github/workflows").glob("*.y*ml")):
        if "OPENAI_API_KEY" in wf.read_text(encoding="utf-8"):
            out.append(f"  [{wf.name}] OpenAI 키를 넘깁니다 — 쓰지 않기로 한 키입니다")
    return out


# NVIDIA 도 Gemini 와 같은 규칙(KEY, KEY_2 …)으로 여러 개를 돌려쓰는가.
#   밑줄 없는 KEY1·KEY2 로 등록하면 인식되지 않는다 — 사용자가 실제로 헷갈렸던
#   지점이라(2026-10-28), 이름 규칙·로테이션과 엔드포인트·모델 설정값을 함께 확인한다.
def check_nvidia_multi_key() -> list[str]:
    import importlib
    import os
    import types
    import nvidia_models as nvm

    out = []
    if "integrate.api.nvidia.com" not in nvm.ENDPOINT:
        out.append(f"  [NVIDIA 엔드포인트가 아님] {nvm.ENDPOINT}")
    saved = {k: os.environ.get(k) for k in os.environ if "NVIDIA" in k}
    try:
        for k in list(saved):
            os.environ.pop(k, None)

        # ① 밑줄 없는 이름은 인식되지 않아야 한다
        os.environ["NVIDIA_API_KEY1"] = "nvapi-wrong"
        nvm2 = importlib.reload(nvm)
        if nvm2.key_count() != 0:
            out.append("  [밑줄 없는 KEY1 은 인식되면 안 됨] 등록된 것으로 셌습니다")
        os.environ.pop("NVIDIA_API_KEY1", None)

        # ② KEY, KEY_2, KEY_3 — 중복은 하나로
        os.environ["NVIDIA_API_KEY"] = "nvapi-aaa"
        os.environ["NVIDIA_API_KEY_2"] = "nvapi-bbb"
        os.environ["NVIDIA_API_KEY_3"] = "nvapi-aaa"
        nvm2 = importlib.reload(nvm)
        if nvm2.key_count() != 2:
            out.append(f"  [같은 키는 하나로 세야 함] {nvm2.key_count()}개로 셌습니다")

        # ③ 429 를 받으면 다음 키로 갈아타고, response_format 을 강제하지 않는다
        #    (NIM 뒤 모델마다 json_object 지원 여부가 달라, 강제하면 400 이 날 수 있다)
        calls = []

        class _Resp:
            def __init__(self, status, body="{}"):
                self.status_code, self.text = status, body
            def json(self):
                import json as _j
                return _j.loads(self.text)

        seq = [_Resp(429), _Resp(200, '{"choices":[{"message":{"content":"{\\"ok\\":1}"}}]}')]

        def fake_post(*a, **k):
            calls.append((k["headers"]["Authorization"], "response_format" in k["json"]))
            return seq.pop(0)

        nvm2.requests = types.SimpleNamespace(post=fake_post)
        import sys
        sys.modules["requests"] = nvm2.requests
        result = nvm2.generate("p")
        if result != '{"ok":1}':
            out.append(f"  [성공 응답을 그대로 돌려줘야 함] {result!r}")
        if [c[0] for c in calls] != ["Bearer nvapi-aaa", "Bearer nvapi-bbb"]:
            out.append(f"  [429 면 다음 키로 갈아타야 함] 호출 순서 {calls}")
        if any(c[1] for c in calls):
            out.append("  [response_format 을 강제하면 안 됨] NIM 모델마다 지원이 달라 400 위험")

        # ④ 모든 키가 막히면 예외를 올린다
        seq2 = [_Resp(429), _Resp(429)]
        nvm2.requests.post = lambda *a, **k: seq2.pop(0)
        try:
            nvm2.generate("p")
            out.append("  [키를 다 쓰면 예외를 올려야 함] 조용히 통과했습니다")
        except nvm2.NvidiaUnavailable:
            pass
    finally:
        for k in list(os.environ):
            if "NVIDIA" in k:
                os.environ.pop(k, None)
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v
        importlib.reload(nvm)
    return out


def check_key_ring() -> list[str]:
    """공급자 공통 키 돌려쓰기 규칙 — 이름 규칙·중복·순서·소진·로그에 키 비노출."""
    import os
    from key_ring import KeyRing
    import gemini_keys, nvidia_models
    out = []
    names = ("KR_X", "KR_X_2", "KR_X_3", "KR_X3", "KR_X_CSV")
    saved = {k: os.environ.pop(k, None) for k in names}
    try:
        if KeyRing("KR_X").count() != 0 or KeyRing("KR_X").summary() != "등록된 키 없음":
            out.append("  [키 없음] 0개·'등록된 키 없음' 이어야 합니다")
        os.environ.update({"KR_X": "k1", "KR_X_2": "k2", "KR_X_3": "k1", "KR_X3": "bad", "KR_X_CSV": "c1, k2"})
        r = KeyRing("KR_X", csv_env="KR_X_CSV", noun="소진")
        if r.keys() != ["c1", "k2", "k1"]:
            out.append(f"  [수집 규칙] CSV→기본→번호 순, 중복 제거, 밑줄 없는 이름 무시여야 하는데 {r.keys()}")
        if r.current() != "c1" or not r.rotate() or r.current() != "k2":
            out.append("  [회전] 첫 키 소진 뒤 두 번째 키로 가야 합니다")
        if not r.rotate() or r.rotate():
            out.append("  [소진] 마지막 키까지 쓰면 False 여야 합니다")
        if r.spent() != 3 or "3개 소진" not in r.summary():
            out.append(f"  [요약] 소진 개수·단어가 틀립니다: {r.summary()}")
        if any(k in r.label() + r.summary() for k in ("c1", "k1", "k2")):
            out.append("  [로그] 키 값이 노출됩니다")
    finally:
        for k in names:
            os.environ.pop(k, None)
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v
    for mod, want in ((gemini_keys, "GEMINI_API_KEY"), (nvidia_models, "NVIDIA_API_KEY")):
        if mod._ring.base != want or mod._ring.max_keys != 10:
            out.append(f"  [{mod.__name__}] KeyRing 설정이 {want}·10 이 아닙니다")
    return out


def check_workflow_models_perm() -> list[str]:
    from pathlib import Path
    wf = Path(__file__).resolve().parent.parent / ".github/workflows/archive.yml"
    text = wf.read_text(encoding="utf-8")
    out = []
    if "models: read" not in text:
        out.append("  [워크플로에 'models: read' 권한이 있어야 함] 사라졌습니다")
    if "GITHUB_TOKEN" not in text:
        out.append("  [파이프라인 단계에 GITHUB_TOKEN 을 넘겨야 함] 사라졌습니다")
    return out


# 워크플로가 리포트를 push 하지 못해 통째로 잃는 일을 막는 장치.
# 2026-08-11 아침 실행이 실제로 이렇게 날아갔다 — 커밋까지 다 해 놓고
# 마지막 push 한 줄에서 'fetch first' 로 거부당해 그 실행의 결과물이 전부 버려졌다.
# 실행 도중 사람이 main 에 커밋하면 언제든 재현되는 상황이다.
def check_workflow_push_retry() -> list[str]:
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    wf = (root / ".github/workflows/archive.yml").read_text(encoding="utf-8")
    push = (root / "scripts/push_site.sh").read_text(encoding="utf-8")
    out = []
    for needle, why in (
        ("git fetch -q origin main", "push 거부 시 원격을 받아 와야 한다"),
        ("git rebase origin/main", "받아 온 것을 붙여야 한다"),
        ("rebase --abort", "충돌 시 깨끗이 되돌려야 한다"),
        ("merge_site_json.py %O %A %B %P", "글 단위로 합치는 병합기를 등록해야 한다"),
    ):
        if needle not in push:
            out.append(f"  [{why}] push_site.sh 에서 {needle!r} 가 사라졌습니다")
    # 저장하지 못한 실행이 없는 페이지의 링크를 보내면 안 된다
    notify = wf.split("- name: Notify Telegram", 1)[-1]
    if "steps.commit.outputs.committed == 'true'" not in notify.split("run:", 1)[0]:
        out.append("  [알림] 실제로 올라간 실행만 텔레그램을 보내야 합니다")
    # 예약이 걸러졌을 때를 대비해 하루 여러 번 돌아야 한다
    if wf.count("- cron:") < 10:
        out.append("  [예약을 넉넉히] GitHub 는 예약을 건너뛰거나 몇 시간씩 늦출 수 있어 하루 10회여야 합니다")
    return out


def check_afternoon_runs() -> list[str]:
    """낮에도 발행이 돌고 사이트까지 나온다 — 깃허브가 낮 예약을 네다섯 시간씩 늦춰, 12시 반에서 저녁 6시까지 새 영상이 기다렸다(2026-12-17~27)."""
    import contextlib
    import io
    import re
    import subprocess
    from datetime import datetime, timedelta, timezone
    from pathlib import Path
    import next_run as N
    out: list[str] = []

    def at(text: str):
        return datetime.fromisoformat(text + ":00+09:00")
    for when, want, why in (("2026-12-27T12:25", 95, "낮 실행이 끝나면 14시를 기다린다"), ("2026-12-22T11:22", 158, "일찍 끝난 날도 14시까지 이어진다"),
                            ("2026-12-27T14:06", 114, "14시 실행이 끝나면 16시를 기다린다"), ("2026-12-27T14:00", 120, "부른 바로 그 시각에 또 부르지 않는다"),
                            ("2026-12-27T16:04", None, "16시 뒤에는 초기화를 기다린다"), ("2026-12-27T18:10", None, "저녁에는 예약에 맡긴다"),
                            ("2026-12-27T09:40", None, "아침에는 다음 예약이 먼저 온다"), ("2026-07-10T11:20", 100, "서머타임에는 13시"),
                            ("2026-07-10T13:05", 115, "서머타임에는 15시")):
        if (got := N.wait_minutes(at(when))) != want:
            out.append(f"  [{why}] {when} → {want}분이어야 하는데 {got}")

    def world(start: str, runs=(), fail=()):
        """가짜 깃허브. (한 일들, 시계, 부르는 함수, 자는 함수) — 부른 발행은 6분 뒤에 끝난다."""
        t = [at(start)]
        did: list = []
        book = [dict(r) for r in runs]

        def call(path, start=False):
            if path in fail:
                raise subprocess.CalledProcessError(1, "gh", stderr="HTTP 403")
            if start:
                did.append((t[0].strftime("%H:%M"), path.split(".")[0]))
                if path.startswith("archive"):
                    book.insert(0, {"id": 1000 + len(did), "created_at": t[0].astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "_end": t[0] + timedelta(minutes=6)})
                return {}
            return {"workflow_runs": [{**r, "status": r.get("status") or ("completed" if t[0] >= r["_end"] else "in_progress")} for r in book]}

        def sleep(sec):
            t[0] += timedelta(seconds=sec)
        return did, (lambda: t[0]), call, sleep
    old = {"id": 1, "status": "completed", "created_at": "2026-12-27T03:21:00Z"}
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        # 하루를 흉내 낸다: 12시 21분 예약 실행이 12시 25분에 끝난 뒤
        did, clock, call, sleep = world("2026-12-27T12:25", [old])
        code = N.main(sleep=sleep, clock=clock, go=lambda: N.publish(call, clock))
        if did != [("14:00", "archive"), ("16:00", "archive")] or code:
            out.append(f"  [낮 하루] 14시와 16시에 불러야 합니다: {did}")
        for what, r in (("도는 중", {"id": 2, "status": "in_progress", "created_at": "2026-12-27T01:00:00Z"}), ("방금 끝남", {"id": 2, "status": "completed", "created_at": "2026-12-27T04:20:00Z"})):
            did, clock, call, sleep = world("2026-12-27T14:00", [r, old])
            if N.publish(call, clock) or did:
                out.append(f"  [다른 발행이 {what}] 겹쳐 부르지 않아야 합니다: {did}")
        did, clock, call, sleep = world("2026-12-27T12:25", [old], fail=("archive.yml/dispatches",))
        code = N.main(sleep=sleep, clock=clock, go=lambda: N.publish(call, clock))
        if did or not code or clock() < at("2026-12-27T16:00"):
            out.append(f"  [부르기 실패] 다음 때에 다시 해 보고, 끝에는 실패로 알려야 합니다: {did} {code} {clock():%H:%M}")
    flows = Path(__file__).resolve().parent.parent / ".github/workflows"
    # 자동 작업이 부른 실행은 끝나도 배포를 깨우지 못한다 — 사이트를 고치는 두 워크플로가 직접 불러야 한다(2026-12-27 시험에서는 45편이 저장만 됐다)
    for name in ("archive.yml", "investors.yml"):
        text = (flows / name).read_text(encoding="utf-8")
        step = text[text.find("- name: Deploy (자동 작업이 불렀을 때)"):].split("- name: Notify", 1)[0]
        if "github.event_name == 'workflow_dispatch' && github.actor == 'github-actions[bot]'" not in step or "pages.yml/dispatches" not in step or "  actions: write" not in text or text.find("- name: Deploy (자동") < text.find("- name: Commit"):
            out.append(f"  [{name}] 자동 작업이 부른 실행은 커밋한 뒤 배포를 직접 불러야 합니다")
    wf = (flows / "afternoon.yml").read_text(encoding="utf-8")
    for need, why in (('workflows: ["Build report archive"]', "예약 발행이 끝난 신호로 깨어나야 합니다"), ("actions: write", "발행을 부를 권한이 있어야 합니다"),
                      ("cancel-in-progress: true", "기다림은 늘 하나여야 합니다"), ('python3 scripts/next_run.py "$FIRST"', "언제, 무엇을 부를지는 next_run.py 가 정합니다")):
        if need not in wf:
            out.append(f"  [afternoon.yml] {why}: {need}")
    # 가장 이른 시작(14시에서 MAX_WAIT_MIN 전)부터 16시 발행을 부를 때까지가 작업 하나의 상한 여섯 시간 안이어야 한다
    limit = int((re.search(r"timeout-minutes: (\d+)", wf) or [0, 0])[1])
    if not N.MAX_WAIT_MIN + 120 + 10 <= limit <= 360:
        out.append(f"  [afternoon.yml] 작업 상한 {limit}분이 기다리는 시간보다 짧습니다")
    return out


# URL 직접 등록이 '성공했다'고 말해 놓고 실제로는 커밋되지 않던 사고를 막는다.
# 2026-09-17: 이슈 #10 에서 '명칭 검사' 가 (이 리포트와 무관한, 사이트 어딘가에
# 남아 있던 옛 이름 하나 때문에) 실패하자 'if 조건 없는' 커밋 단계가 통째로
# skip 됐다. 그런데 '결과 댓글' 단계는 그걸 모르고 summarize 단계의 출력만
# 보고 "✅ 요약 완료"에 리포트 링크까지 달아 이슈를 닫아 버렸다 — 그 링크는
# 존재하지 않는 페이지였다. archive.yml 의 '커밋은 always(), 명칭검사는 경고만'
# 원칙과 어긋난 상태였다.
def check_workflow_url_comment_honesty() -> list[str]:
    from pathlib import Path
    wf = (Path(__file__).resolve().parent.parent
          / ".github/workflows/summarize-url.yml").read_text(encoding="utf-8")
    out = []
    # 1) 커밋 단계가 archive.yml 과 같은 원칙(always)이어야, 이 리포트와 무관한
    #    옛 위반 하나가 새 등록을 영영 막는 일이 재발하지 않는다
    import re as _re
    m = _re.search(r"- name: Commit new report\n((?:.+\n)+?)\n", wf)
    commit_block = m.group(1) if m else ""
    if "if: always()" not in commit_block:
        out.append("  [Commit new report 단계에 if: always() 가 없습니다 — "
                    "무관한 옛 명칭 위반이 새 등록을 다시 막을 수 있습니다]")
    if 'id: commit' not in commit_block:
        out.append("  [Commit new report 단계에 id: commit 이 없습니다]")
    push = (Path(__file__).resolve().parent / "push_site.sh").read_text(encoding="utf-8")
    if "push_site.sh" not in commit_block or "committed=" not in push or "GITHUB_OUTPUT" not in push:
        out.append("  [커밋 단계가 실제로 커밋했는지를 출력으로 남기지 않습니다]")
    # 2) 결과 댓글이 그 출력을 실제로 확인해야 한다 — summarize 의 자기 신고만
    #    믿으면 커밋이 안 됐어도 성공했다고 말해 버린다
    if "steps.commit.outputs.committed" not in wf:
        out.append("  [결과 댓글이 steps.commit.outputs.committed 를 확인하지 않습니다]")
    return out


def check_writer_concurrency() -> list[str]:
    """reports.json 을 쓰는 워크플로 — 겹쳐 돌아도 글을 잃지 않고, 사용자 요청이 긴 아카이브 뒤에 줄 서지 않는다.

    2026-12-22 까지는 셋을 한 동시성 그룹에 세웠다. 아카이브가 35분으로 길어지자 요청이 40분을 기다리고,
    기다리던 아카이브는 옛 커밋을 받아 같은 영상을 다시 만들었다. 지금은 push_site.sh 가 글 단위로 합친다
    (합치기 자체는 regression_yield.check_push_merges 가 실제 git 으로 확인한다).
    """
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent / ".github/workflows"
    out = []
    try:
        import yaml
    except ImportError:
        yaml = None
    for name in ("archive", "summarize-url", "delete-report"):
        t = (root / f"{name}.yml").read_text(encoding="utf-8")
        if not re.search(r"actions/checkout@v\d+\n        with:\n          ref: main", t):
            out.append(f"  [{name}.yml] 차례가 온 시점의 main 을 받지 않습니다(ref: main) — 옛 커밋으로 시작합니다")
        if "bash scripts/push_site.sh" not in t:
            out.append(f"  [{name}.yml] push_site.sh 로 올리지 않습니다 — 겹치면 충돌로 글을 잃습니다")
        if ("group: archive" in t) != (name == "archive") or "group: site-data-writer" in t:
            out.append(f"  [{name}.yml] 아카이브만 자기 그룹(archive)을 갖고, 요청 처리는 줄을 서지 않아야 합니다")
    # 깃허브 부품은 Node.js 24 에 맞춘 버전부터 쓴다. 옛 버전(20)은 2026-09-23 에 없어져, 깃허브가 24 로 억지로 돌려 주고 있었다
    least = {"checkout": 5, "setup-python": 6, "configure-pages": 6, "upload-pages-artifact": 5, "deploy-pages": 5, "github-script": 8, "upload-artifact": 6}
    for f in sorted(root.glob("*.yml")):
        for part, ver in re.findall(r"uses: actions/([\w-]+)@v(\d+)", f.read_text(encoding="utf-8")):
            if int(ver) < least.get(part, 0):
                out.append(f"  [{f.name}] actions/{part}@v{ver} 는 없어진 Node.js 20 용입니다 — v{least[part]} 이상을 쓰세요")
    # 문법이 깨진 워크플로는 오류도 없이 예약이 멈춘다
    for f in sorted(root.glob("*.yml")) if yaml else ():
        try:
            if not yaml.safe_load(f.read_text(encoding="utf-8")).get("jobs"):
                out.append(f"  [{f.name}] jobs 가 없습니다")
        except yaml.YAMLError as exc:
            out.append(f"  [{f.name}] YAML 문법 오류: {' '.join(str(exc).split())[:120]}")
    return out


def check_nvidia_timeout() -> list[str]:
    """응답 없는 NVIDIA 요청이 3분을 붙잡지 않게 — 기본 상한은 60~120초 사이."""
    import importlib
    import os
    import nvidia_models
    out = []
    saved = os.environ.pop("NVIDIA_TIMEOUT_SEC", None)
    try:
        m = importlib.reload(nvidia_models)
        if not 60 <= m.TIMEOUT_SEC <= 120:
            out.append(f"  [NVIDIA 타임아웃] 기본값이 60~120초여야 하는데 {m.TIMEOUT_SEC}초입니다")
        os.environ["NVIDIA_TIMEOUT_SEC"] = "45"
        if importlib.reload(nvidia_models).TIMEOUT_SEC != 45:
            out.append("  [NVIDIA 타임아웃] 환경변수로 바꿀 수 있어야 합니다")
    finally:
        os.environ.pop("NVIDIA_TIMEOUT_SEC", None)
        if saved is not None:
            os.environ["NVIDIA_TIMEOUT_SEC"] = saved
        importlib.reload(nvidia_models)
    return out


def check_nvidia_spares() -> list[str]:
    """무료 모델 하나가 멈춰도 다음 모델이 이어받는다 — 기본 모델이 답하지 않아 주간 점검 요약이 비어 있었다(2026-12-28)."""
    import importlib
    import os
    import sys
    from types import SimpleNamespace as NS
    import nvidia_models
    out = []
    saved = {k: os.environ.pop(k) for k in list(os.environ) if "NVIDIA" in k}
    keep = sys.modules.get("requests")
    os.environ["NVIDIA_API_KEY"] = "nvapi-test"
    asked, dead = [], set()

    def post(url, **kw):
        asked.append(kw["json"])
        if kw["json"]["model"] in dead:
            raise TimeoutError("read timed out")
        return NS(status_code=200, text="", headers={}, json=lambda: {"choices": [{"message": {"content": "좋아요"}}]})
    try:
        m = importlib.reload(nvidia_models)
        sys.modules["requests"] = NS(post=post)
        names = [x.partition("~")[0] for x in m.MODELS]
        if len(set(names)) < 2 or m._order(None)[0] != m.DEFAULT_MODEL:
            out.append("  [이어받기] 서로 다른 모델이 둘 이상 있어야 하고 기본 모델부터 물어야 합니다")
        dead.add(names[0])
        if m.generate("p") != "좋아요" or [a["model"] for a in asked] != names[:2]:
            out.append(f"  [이어받기] 첫 모델이 답하지 않으면 다음 모델에게 물어야 합니다: {[a['model'] for a in asked]}")
        asked.clear()
        m.generate("p")
        if [a["model"] for a in asked] != [names[1]]:
            out.append("  [답한 모델부터] 같은 실행에서 멈춘 모델을 또 기다리면 안 됩니다")
        # ~off 는 모델 이름이 아니라 '생각하기 끄기' 표시다 — 켜 두면 90초 안에 끝내지 못한다
        asked.clear()
        m.generate("p", "maker/some-model~off")
        m.generate("p", "maker/some-model")
        if [(a["model"], a.get("chat_template_kwargs")) for a in asked] != [("maker/some-model", {"enable_thinking": False}), ("maker/some-model", None)]:
            out.append(f"  [생각하기 끄기] ~off 를 떼고 enable_thinking=False 로 물어야 합니다: {asked}")
        # 모델을 집어 물으면 그 모델만 — 견주기 시험에서 다른 모델이 대신 답하면 안 된다
        asked.clear()
        try:
            m.generate("p", names[0])
            out.append("  [집어 묻기] 멈춘 모델을 집어 물었는데 다른 모델이 대신 답했습니다")
        except m.NvidiaUnavailable:
            pass
        # 전부 멈췄으면 한 번만 돌고 이번 실행에서는 접는다
        m = importlib.reload(nvidia_models)
        dead.update(names)
        asked.clear()
        for _ in range(2):
            try:
                m.generate("p")
                out.append("  [모두 멈춤] 성공으로 처리했습니다")
            except m.NvidiaUnavailable:
                pass
        if len(asked) != len(names) or m.available():
            out.append(f"  [모두 멈춤] 모델마다 한 번씩만 묻고 접어야 하는데 {len(asked)}번 물었습니다")
        # 키가 틀렸으면 모델을 바꿔 가며 묻지 않는다
        m = importlib.reload(nvidia_models)
        asked.clear()
        sys.modules["requests"] = NS(post=lambda url, **kw: asked.append(1) or NS(status_code=401, text="", headers={}))
        try:
            m.generate("p")
        except m.NvidiaUnavailable:
            pass
        if len(asked) != 1:
            out.append(f"  [키 오류] 모델을 바꿔도 소용없는데 {len(asked)}번 물었습니다")
    finally:
        os.environ.pop("NVIDIA_API_KEY", None)
        os.environ.update(saved)
        if keep is None:
            sys.modules.pop("requests", None)
        else:
            sys.modules["requests"] = keep
        importlib.reload(nvidia_models)
    return out


def check_gh_models_default_off() -> list[str]:
    """GitHub Models 는 서비스 문제로 기본 꺼짐 — 토큰이 있어도 켜지 않으면 쓰지 않는다."""
    import importlib
    import os
    import gh_models
    out = []
    saved = (os.environ.get("GH_MODELS_ENABLED"), os.environ.get("GITHUB_TOKEN"))
    try:
        os.environ.pop("GH_MODELS_ENABLED", None)
        os.environ["GITHUB_TOKEN"] = "ghs_dummy"
        g = importlib.reload(gh_models)
        if g.available():
            out.append("  [기본값] 토큰이 있어도 GH_MODELS_ENABLED 가 없으면 꺼져 있어야 합니다")
        os.environ["GH_MODELS_ENABLED"] = "1"
        if not importlib.reload(gh_models).available():
            out.append("  [GH_MODELS_ENABLED=1] 켜면 쓸 수 있어야 합니다")
    finally:
        for k, v in zip(("GH_MODELS_ENABLED", "GITHUB_TOKEN"), saved):
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        importlib.reload(gh_models)
    return out


def check_nvidia_streaming() -> list[str]:
    """NVIDIA 는 스트리밍으로 받는다 — 긴 리포트 생성이 읽기 타임아웃에 걸리지 않게(2026-11-15)."""
    import importlib
    import os
    import sys
    import types
    import nvidia_models

    out = []
    saved = os.environ.get("NVIDIA_API_KEY")
    os.environ["NVIDIA_API_KEY"] = "nvapi-test"
    try:
        m = importlib.reload(nvidia_models)
        sent = {}

        class _Stream:
            status_code, text = 200, ""
            headers = {"content-type": "text/event-stream; charset=utf-8"}

            def __init__(self, lines):
                self._lines = lines

            def iter_lines(self):
                return iter(self._lines)

        lines = [b'data: {"choices":[{"delta":{"role":"assistant"}}]}', b"",
                 b'data: {"choices":[{"delta":{"content":"{\\"a\\":"}}]}',
                 b": keep-alive", b'data: {"choices":[{"delta":{"content":"1}"}}]}',
                 b'data: {"choices":[]}', b"data: [DONE]", b'data: {"choices":[{"delta":{"content":"X"}}]}']

        def fake_post(*a, **k):
            sent.update(k)
            return _Stream(lines)

        sys.modules["requests"] = types.SimpleNamespace(post=fake_post)
        got = m.generate("p")
        if got != '{"a":1}':
            out.append(f"  [스트림 조립] {got!r}")
        if not (sent.get("stream") and sent.get("json", {}).get("stream")):
            out.append("  [스트리밍 요청] stream=True 로 보내지 않았습니다")

        # 조각이 하나도 없으면 성공으로 치지 않는다
        lines[:] = [b"data: [DONE]"]
        try:
            m.generate("p")
            out.append("  [빈 스트림] 성공으로 처리했습니다")
        except m.NvidiaUnavailable:
            pass

        # 전체 시간 상한
        m._fails, m.TOTAL_SEC = 0, -1
        lines[:] = [b'data: {"choices":[{"delta":{"content":"a"}}]}'] * 3
        try:
            m.generate("p")
            out.append("  [전체 시간 상한] 넘겨도 계속 읽었습니다")
        except m.NvidiaUnavailable:
            pass
    finally:
        if saved is None:
            os.environ.pop("NVIDIA_API_KEY", None)
        else:
            os.environ["NVIDIA_API_KEY"] = saved
        importlib.reload(nvidia_models)
    return out


def check_rss_fail_streak() -> list[str]:
    """RSS 가 연달아 실패하면(IP 차단) 재시도를 줄인다 — 15개 채널 × 6회로 29분을 날린 일(2026-11-15)."""
    import sys
    import types
    import fetch_rss as fr

    out, calls = [], []
    ok = {"v": False}

    class _R:
        def __init__(self, good):
            self.status_code, self.content = (200, b"<feed/>") if good else (404, b"")

    def fake_get(url, **k):
        calls.append(url)
        return _R(ok["v"])

    sys.modules["requests"] = types.SimpleNamespace(get=fake_get)
    orig_sleep, fr.time.sleep = fr.time.sleep, lambda s: None
    waited, orig_clock = fr._rss_waited, fr.time.monotonic
    fr._rss_fail_streak, fr._rss_waited = 0, 0.0
    try:
        counts = []
        for i in range(4):
            calls.clear()
            fr._fetch_rss_bytes(f"u{i}")
            counts.append(len(calls))
        if counts != [fr.RSS_MAX_TRIES, 2, 1, 1]:
            out.append(f"  [연속 실패 시 재시도 축소] 시도 횟수가 {counts} 입니다")
        ok["v"] = True
        fr._fetch_rss_bytes("u-ok")
        if fr._rss_fail_streak != 0:
            out.append("  [성공하면 원래대로] 연속 실패 수가 지워지지 않았습니다")
        # 됐다 안 됐다 하는 날(2026-12-27) — 기다린 시간이 쌓이면 채널마다 여섯 번씩 두드리지 않는다
        clock = iter(range(0, 10**6, 25))           # 한 채널에 25초씩 흐른다
        fr.time.monotonic = lambda: next(clock)
        counts = []
        for i in range(5):
            ok["v"] = False
            calls.clear()
            fr._fetch_rss_bytes(f"v{i}")
            counts.append(len(calls))
            ok["v"] = True                          # 사이사이 다른 채널은 바로 된다
            fr._fetch_rss_bytes("u-ok")
        if counts != [fr.RSS_MAX_TRIES] * 3 + [1, 1]:
            out.append(f"  [기다리는 시간의 상한] {fr.RSS_PATIENCE_SEC}초 넘게 기다렸으면 한 번씩만 두드려야 합니다: {counts}")
    finally:
        fr.time.sleep, fr.time.monotonic = orig_sleep, orig_clock
        fr._rss_fail_streak, fr._rss_waited = 0, waited
    return out


def check_401_body_not_logged() -> list[str]:
    """키가 틀렸을 때(401) 응답 본문을 예외 메시지에 싣지 않는다 — 본문에 가려진 키 일부가 있고,
    공개 저장소의 Actions 로그는 누구나 본다(2026-12-07 평가 로그에서 실제로 찍혔다)."""
    import importlib
    import os
    import sys
    import types
    out = []
    body = '{"error":{"message":"Incorrect API key provided: sk-proj-AB12****WXYZ"}}'

    class _R:
        status_code, text = 401, body
        headers = {"content-type": "application/json"}

        def json(self):
            import json as _j
            return _j.loads(self.text)

    for mod_name, env, exc_name in (("nvidia_models", "NVIDIA_API_KEY", "NvidiaUnavailable"),):
        saved = {k: os.environ.get(k) for k in os.environ if k.startswith(env)}
        try:
            for k in saved:
                os.environ.pop(k, None)
            os.environ[env] = "test-key-1"
            m = importlib.import_module(mod_name)
            m = importlib.reload(m)
            sys.modules["requests"] = types.SimpleNamespace(post=lambda *a, **k: _R())
            try:
                m.generate("p")
                out.append(f"  [{mod_name}] 401 인데 예외가 나지 않았습니다")
            except getattr(m, exc_name) as exc:
                if "sk-" in str(exc) or "Incorrect API key" in str(exc):
                    out.append(f"  [{mod_name}] 401 응답 본문(가려진 키 일부)이 메시지에 실립니다: {str(exc)[:60]}")
            # 404 본문에는 계정 식별자가 있다(2026-12-23 시험 로그). 까닭은 남기고 식별자만 가린다
            _R.status_code, _R.text = 404, '{"detail":"Function \'f-1\': Not found for account \'ACCT-secret-1234\'"}'
            m._fails = 0
            try:
                m.generate("p")
            except getattr(m, exc_name) as exc:
                if "ACCT" in str(exc) or "Not found for account" not in str(exc):
                    out.append(f"  [{mod_name}] 404 메시지에서 계정 식별자를 가려야 합니다: {str(exc)[:120]}")
        finally:
            os.environ.pop(env, None)
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v
            importlib.reload(importlib.import_module(mod_name))
    return out


# 통상 주간 점검(2026-12-07) — 페이지를 고치지 않고 이슈로만 알린다. 분류·숫자 방어·날짜 점검을 고정한다.
def check_trade_watch() -> list[str]:
    import datetime as dt
    from pathlib import Path
    import policy_facts as pf
    import trade_watch as tw
    out = []
    cases = {"USTR Proposes Section 301 Tariffs on Korea": "미국 관세·통제",
             "중국 상무부, 흑연 수출통제 유예 연장": "중국",
             "EU Battery Regulation: battery passport delegated act": "유럽",
             "Treasury issues FEOC guidance for the 45X credit": "미국 보조금·세제",
             "국내생산세액공제 시행령 입법예고": "한국",
             "일본 배터리 공장 보조금 확대": "일본",
             "글로벌 ESS 수요 급증에 배터리 가격 반등": "기타",
             # 2026-12-07 첫 시험 실행에서 엇나갔던 것 — 정책을 내는 쪽이 먼저 나온다
             "'한국판 IRA' 국내생산세액공제 내년 도입…7개 전략산업": "한국",
             "자동차냐 배터리냐…유럽, '중국산' 규제 앞두고 갈등 고조": "유럽",
             # 2026-12-14 점검에서 중국 칸으로 갔던 것 — 미국이 주어인 관세·안보 조사 기사
             "美, 수입배터리 등 국가안보 조사 착수…對중국 추가관세 포석": "미국 관세·통제",
             "미국, 수입 배터리 국가안보 조사…중국산 추가관세 겨냥": "미국 관세·통제",
             "미국 IRA 세액공제 FEOC 지침 발표": "미국 보조금·세제",
             '트럼프 행정부 "한국이 중국산 부품 세탁...표적 관세 필요"': "미국 관세·통제",
             "그리어 미 무역대표 “한국이 중국산 부품 세탁해 미국에 해 끼쳐”": "미국 관세·통제",
             "US Trade Representative Targets South Korean Cars, Alleging Chinese Parts Laundering": "미국 관세·통제",
             "China tells us it will keep graphite export curbs": "중국",
             "재정경제부, 국내생산세액공제 시행준비 TF 첫 회의": "한국",
             # 2026-12-28 점검에서 중국·기타 칸으로 갔던 것 — 관세가 아니어도 미국이 막는 일이다
             "미국 '중국 전력기기' 본격 통제…군용 배터리 규제 시작": "미국 관세·통제",
             "Securing the United States Bulk-Power System": "미국 관세·통제",
             "Additions and Revisions to the Entity List": "미국 관세·통제"}
    for title, want in cases.items():
        got = tw.classify(title)
        if got != want:
            out.append(f"  [분류] '{title[:24]}' → {got} (기대 {want})")
    item = {"title": "USTR proposes up to 15% tariff on Korea", "desc": "Comments due January 5."}
    if tw.safe_summary("USTR, 한국산에 최대 25% 관세 제안", item):
        out.append("  [요약 숫자] 원문에 없는 25% 를 걸러 내지 못했습니다")
    if not tw.safe_summary("USTR, 한국산에 최대 15% 관세 제안 — 1월 5일까지 의견", item):
        out.append("  [요약 숫자] 원문에 있는 숫자('January 5' → 1월 5일)까지 버렸습니다")
    # 요약은 번호로 맞춘다 — 하나가 빠져도 다음 소식의 요약이 밀려 붙지 않게(2026-12-28)
    three = [{"title": "흑연 관세 인상"}, {"title": "리튬 규정"}, {"title": "코발트 조사 7건"}]
    n = tw.take_summaries(three, '```json\n{"1": "흑연 관세를 올렸다", "3": "코발트 조사 7건을 시작했다"}\n```')
    if (n, [x["summary"] for x in three]) != (2, ["흑연 관세를 올렸다", "", "코발트 조사 7건을 시작했다"]):
        out.append(f"  [번호로 맞추기] 빠진 둘째만 비어야 합니다: {[x['summary'] for x in three]}")
    if '"1"' not in tw.summary_prompt(three) or "3. 코발트 조사 7건" not in tw.summary_prompt(three):
        out.append("  [번호로 맞추기] 항목 번호를 열쇠로 달라고 해야 합니다")
    import nvidia_models
    keep = nvidia_models.available, nvidia_models.generate
    try:
        nvidia_models.available = lambda: True
        for raw, want in (('["차례로 준 요약"]', "번호가 달린 요약이 아닙니다"), (None, "ReadTimeout")):
            def fake(prompt, model=None, raw=raw):
                if raw is None:
                    raise nvidia_models.NvidiaUnavailable("요청 실패 — ReadTimeout")
                return raw
            nvidia_models.generate = fake
            n, why = tw.summarize([{"title": "t"}])
            if n or want not in why:
                out.append(f"  [요약 실패] 까닭을 남겨야 합니다: {n}, {why!r}")
        if "ReadTimeout" not in tw.build_body(dt.date(2027, 1, 12), three, [], [], 0, why):
            out.append("  [요약 실패] 이슈 끝에 까닭이 적혀야 합니다 — 이름만 찍은 로그 때문에 일주일을 몰랐습니다")
    finally:
        nvidia_models.available, nvidia_models.generate = keep
    html = ('<div class="callout-title">⚠ 기준일 — 2026년 12월 7일</div>'
            '<div class="callout-title">⏳ 다음 고비 — 2027년 1월 5일·10일·25일·27일</div>')
    base, nexts = tw.page_dates(html)
    want_n = [dt.date(2027, 1, d) for d in (5, 10, 25, 27)]
    if base != dt.date(2026, 12, 7) or nexts != want_n:
        out.append(f"  [날짜 읽기] 기준일 {base} · 고비 {nexts}")
    joined = "\n".join(tw.date_checks(dt.date(2027, 1, 12), html))
    if "'다음 고비' 2027-01-05 가 7일 지났습니다" not in joined:
        out.append("  [지난 고비] 1월 5일이 지났다는 경고가 없습니다")
    if "2027-01-25 (D-13)" not in joined:
        out.append("  [다가오는 고비] 1월 25일 D-13 표시가 없습니다")
    late = [d for d in range(15) if "수요일 최신화가 빠졌습니다" in "\n".join(tw.date_checks(base + dt.timedelta(days=d), html))]
    if late != list(range(9, 15)):
        out.append(f"  [수요일 최신화] 한 주를 거르면 월요일 점검(12일째)이 알려야 하고, 제때 했으면(5일째) 조용해야 합니다: {late}")
    drop = dt.date.fromisoformat(pf.AS_OF) + dt.timedelta(days=pf.MAX_AGE_DAYS)
    if f"(D-5)" not in "\n".join(tw.date_checks(drop - dt.timedelta(days=5), html)):
        out.append("  [제도 메모 만료] 빠지기 5일 전 경고가 없습니다")
    if "들어가지 않습니다" not in "\n".join(tw.date_checks(drop + dt.timedelta(days=1), html)):
        out.append("  [제도 메모 만료] 이미 빠졌다는 경고가 없습니다")
    # 표형 '다음 고비'(2026-12-14~) — <time datetime> 만 읽고, 상자 밖 날짜는 섞지 않는다
    html2 = ('<div class="callout-title">⏳ 다음 고비 — 연말연시에 몰려 있습니다</div>'
             '<table><tr><td><time datetime="2027-01-06">1월 6일</time></td></tr><tr><td>1월 중</td></tr>'
             '<tr><td><time datetime="2026-12-16">12월 16일</time></td></tr>'
             '<tr><td><time datetime="2027-01-06">1월 6일</time></td></tr></table>'
             '<div class="callout-title">다른 상자</div><time datetime="2030-01-01">x</time>')
    if tw.page_dates(html2)[1] != [dt.date(2026, 12, 16), dt.date(2027, 1, 6)]:
        out.append(f"  [날짜 읽기 · 표형] {tw.page_dates(html2)[1]} (기대 2026-12-16, 2027-01-06)")
    root = Path(__file__).resolve().parent.parent
    real_base, real_next = tw.page_dates((root / "site/trade/index.html").read_text(encoding="utf-8"))
    if real_base is None:
        out.append("  [실제 페이지] '⚠ 기준일 — YYYY년 M월 D일' 문구를 읽지 못합니다 — 점검이 기준일을 놓칩니다")
    if not real_next:
        out.append("  [실제 페이지] '다음 고비' 날짜를 하나도 읽지 못합니다 — 주간 점검이 고비를 놓칩니다")
    elif real_base and [d for d in real_next if d < real_base]:
        out.append("  [실제 페이지] '다음 고비'에 기준일보다 앞선 날짜가 남아 있습니다 — 지난 고비를 정리하세요")
    wf = (root / ".github/workflows/trade-watch.yml").read_text(encoding="utf-8")
    if "contents: write" in wf:
        out.append("  [워크플로] 페이지를 고칠 수 있는 권한(contents: write)이 있습니다 — 알림만 해야 합니다")
    for need in ("issues: write", "cron:", "NVIDIA_API_KEY:"):
        if need not in wf:
            out.append(f"  [워크플로] {need} 가 없습니다")
    # 예약이 빠지는 날을 대비한 예비 실행 + 같은 날 이슈 중복 방지(2026-12-14)
    if wf.count("- cron:") < 2:
        out.append("  [워크플로] 예비 예약(cron 두 줄)이 없습니다 — 예약이 한 번 빠지면 한 주를 통째로 놓칩니다")
    today_title = "[통상 점검] 2026-12-14 — 새 소식 30건 · 날짜 확인 5건"
    if not tw.already_posted(dt.date(2026, 12, 14), ["[전송] x", today_title]):
        out.append("  [중복 방지] 같은 날 만든 점검 이슈를 알아보지 못합니다 — 예비 실행이 이슈를 또 만듭니다")
    if tw.already_posted(dt.date(2026, 12, 14), ["[통상 점검] 2026-12-07 — 새 소식 30건",
                                                  "[전송] 2026-12-14-배터리-리포트"]):
        out.append("  [중복 방지] 다른 날·다른 종류 이슈를 오늘 점검 이슈로 착각합니다")
    body = tw.build_body(dt.date(2027, 1, 12), [{"title": "t [x]", "url": "u", "source": "s", "section": "중국"}],
                         ["c"], [], 0)
    if "페이지는 자동으로 고치지 않습니다" not in body or "### 중국 (1)" not in body:
        out.append("  [이슈 본문] 안내 문구나 칸 제목이 빠졌습니다")
    # 곧 실릴 관보(2026-12-28) — 배터리 232조 의견 마감 연장 공고가 23일에 공람됐는데 28일 점검이 몰랐다
    import requests
    import time
    from types import SimpleNamespace as NS
    bis, usda = [{"slug": "industry-and-security-bureau"}], [{"slug": "agriculture-department"}]
    ext = "Request for Comments: Section 232 National Security Investigation of Imports of Batteries and their Derivatives, Extension of Comment Period"
    docs = [{"title": ext, "agencies": bis, "filed_at": "2026-12-23T11:15:00.000-05:00", "publication_date": "2026-12-29", "html_url": "u1", "type": "Notice"},
            {"title": "Lithium battery recycling grants", "agencies": usda, "publication_date": "2026-12-29", "html_url": "u2"},
            {"title": "Export Administration Regulations: Combined Space Reform", "agencies": bis, "publication_date": "2026-12-29", "html_url": "u3"}]
    keep, asked = (requests.get, time.sleep), []
    try:
        requests.get = lambda url, **kw: NS(ok=True, json=lambda: {"results": docs}, raise_for_status=lambda: None)
        got = tw.fetch_inspection()
        if [(x["url"], x["date"]) for x in got] != [("u1", "2026-12-23")] or "2026-12-29 게재 예정" not in got[0]["source"]:
            out.append(f"  [게재 예정 관보] 상무부의 배터리 공고 하나만 공람일과 함께 나와야 합니다: {got}")
        if got and tw.dedupe(got)[0]["section"] != "미국 관세·통제":
            out.append(f"  [게재 예정 관보] 배터리 232조 공고가 '{got[0]['section']}' 칸으로 갔습니다")
        # 이미 실린 관보 — 에너지부 규정안과 국제무역위원회 결정은 남기고, 발전소 하나하나의 신고는 뺀다
        doe, ferc = {"slug": "energy-department"}, {"slug": "federal-energy-regulatory-commission"}
        rows = [{"title": "Securing the United States Bulk-Power System", "agencies": [doe], "html_url": "a"},
                {"title": "Sunny Battery Storage, LLC; Supplemental Notice", "agencies": [doe, ferc], "html_url": "b"},
                {"title": "Active Anode Material From China; Determinations", "agencies": [{"slug": "international-trade-commission"}], "html_url": "c"},
                {"title": "Energy Conservation Program: Test Procedures for Fans", "agencies": [doe], "html_url": "d"}]
        sent = {}
        requests.get = lambda url, **kw: sent.update(kw["params"]) or NS(json=lambda: {"results": rows}, raise_for_status=lambda: None)
        kept = [x["url"] for x in tw.fetch_fedreg(dt.date(2026, 12, 21))]
        if kept != ["a", "c"]:
            out.append(f"  [관보 거르기] 전력망 장비 규정안과 음극재 결정만 남아야 합니다: {kept}")
        if sent["per_page"] < 500 or "agencies" not in sent["fields[]"] or "energy-department" not in sent["conditions[agencies][]"]:
            out.append("  [관보 거르기] 에너지부까지 넉넉히(한 주 수백 건) 기관 이름과 함께 받아야 합니다")
        many = [{"title": f"배터리 관세 기사 {i}", "url": str(i), "date": "2026-12-28", "source": "뉴스", "kind": "news"} for i in range(tw.MAX_ITEMS + 5)]
        if not any(x["url"] == "u1" for x in tw.dedupe(many + got)):
            out.append("  [개수 제한] 기사가 많은 주에 정부 문서가 밀려났습니다")
        # 구글 뉴스가 한 번 거절하면 한 번만 더 묻는다
        time.sleep = lambda s: None

        def news(url, **kw):
            asked.append(url)
            return NS(ok=len(asked) > 1, content=b"<rss/>", raise_for_status=lambda: None)
        requests.get = news
        tw.fetch_gnews("商务部 出口管制", "zh")
        if len(asked) != 2 or "ceid=CN:zh-Hans" not in asked[0]:
            out.append(f"  [뉴스 다시 묻기] 거절되면 한 번 더 물어야 합니다: {len(asked)}번")
    finally:
        requests.get, time.sleep = keep
    if tw.classify("商务部 海关总署公告 暂停实施 出口管制") != "중국" or not tw.GNEWS_KEEP.search("商务部公布暂停稀土出口管制"):
        out.append("  [중국어 소식] 중국 상무부 공고 기사를 중국 칸으로 보내지 못합니다")
    if not {lang for _, lang in tw.GNEWS_QUERIES} <= set(tw.GNEWS_LANG):
        out.append("  [뉴스 검색어] 언어 설정이 없는 검색어가 있습니다")
    return out


# 새 채널을 넣기 전에 실제 업로드로 재는 도구(2026-12-23) — 세는 법·유닛 상한·키가 새지 않는지.
def check_channel_scout() -> list[str]:
    import contextlib
    import io
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace as NS
    import requests
    import scout_channels as sc
    out = []
    now = datetime(2026, 12, 23, tzinfo=timezone.utc)

    def v(day, title, sec=900, live="none", desc=""):
        return {"title": title, "description": desc, "published": now - timedelta(days=day), "duration": sec, "live": live, "views": 100 * (day + 1)}
    r = sc.summarize([v(0, "LG에너지솔루션 수주, 배터리 반등 신호"), v(1, "테슬라와 전기차 시장의 변화"), v(2, "오늘의 요리"), v(3, "리튬 가격 급등"),
                      v(4, "배터리 쇼츠", 40), v(5, "배터리 생방송", 0, "live"), v(10, "환율과 금리"), v(40, "지난달 배터리 이야기")], now)
    if r["count"] != 5 or abs(r["direct"] - 0.4) > 1e-6 or abs(r["related"] - 0.6) > 1e-6 or abs(r["shorts"] - 1 / 6) > 1e-6:
        out.append(f"  [세기] 30일 안의 4분 이상 영상 5편 중 배터리 2편·관련 3편이어야 합니다: {r}")
    if abs(r["per_day"] - 5 / 30) > 1e-6:
        out.append(f"  [하루 편수] {r['per_day']:.3f} (기대 {5 / 30:.3f}) — 목록이 걸친 기간으로 나눠야 합니다")
    busy = sc.summarize([v(i / 100, "증시 속보") for i in range(50)], now)
    if not 90 <= busy["per_day"] <= 101:
        out.append(f"  [하루 편수] 반나절에 50편 올리는 곳은 하루 약 100편으로 세야 합니다: {busy['per_day']:.0f}")
    tips = ["[긴급속보]🚨 9시에 총 맞아도 사라! 이 주식 모으세요", "2차전지 초비상 터졌다? 딱 1주라도 있으면", "[주식추천] 전고체 新대장주 미친 듯이 쓸어 담았다"]
    fine = ["GM이 먼저 찾았다...피엔티 나트륨 배터리, 내년 평가", "배터리 3사 조단위 수주, ESS 시장이 커지는 이유", "유틸리티 전력 인프라 2027 전망 리서치 포럼"]
    if sc.hype(tips) != 1 or sc.hype(fine) or sc.hype([]):
        out.append(f"  [추천성 제목] 종목 추천 제목만 가려내야 합니다: {[bool(sc.HYPE.search(t)) for t in tips + fine]}")
    if sc.summarize([], now)["count"] or sc.summarize([v(0, "쇼츠", 30)], now)["per_day"]:
        out.append("  [빈 채널] 볼 영상이 없는 곳에서 0 이 나오지 않습니다")
    keep, err = (requests.get, sc.api_key, sc.UNITS, sc._used), io.StringIO()
    asked = []
    try:
        sc.api_key, sc.UNITS, sc._used = (lambda: "KEY-123"), 250, 0

        def get(url, timeout, params):
            asked.append(url)
            if len(asked) == 1:
                raise requests.ConnectionError(f"{url}?key={params['key']}")
            return NS(status_code=403, text="bad key KEY-123", json=dict)
        requests.get = get
        with contextlib.redirect_stderr(err):
            got = [sc.call("search", 100, q="x") for _ in range(4)]
        if len(asked) != 2 or any(got):
            out.append(f"  [유닛 상한] 250유닛이면 100유닛짜리는 두 번까지만 불러야 합니다: {len(asked)}번")
        if "KEY-123" in err.getvalue():
            out.append("  [키 노출] 오류 메시지에 API 키가 찍힙니다")
    finally:
        requests.get, sc.api_key, sc.UNITS, sc._used = keep
    return out


# 통상현황 비교표의 숫자(2026-12-23) — 한국산은 '합계 12.5%', 중국산은 '기존 301조 몫 25%'만 적혀 있어
# 서로 다른 기준을 나란히 비교하고 있었다(중국산 셀의 실제 합계는 3.4 + 25 + 12.5 = 40.9%).
# 관세율을 고칠 때 금액·격차·그림이 따로 놀지 않게 표를 다시 계산해 본다.
def check_trade_page_numbers() -> list[str]:
    import re
    from pathlib import Path
    html = (Path(__file__).resolve().parent.parent / "site/trade/index.html").read_text(encoding="utf-8")
    out = []
    pack, credit = 6000, 2700                       # 60kWh × 100달러 가정 · 45X 셀 35 + 모듈 10달러/kWh
    for name, row in (("중국", "① 중국 → 미국"), ("한국", "② 한국 → 미국")):
        m = re.search(re.escape(f'<tr><td class="k">{row}</td>') + r"<td>−\$([\d,]+)<br>[^%]*?합계 ([\d.]+)%.*?"
                      r"<strong>\$([\d,]+)</strong> 불리", html, re.S)
        if not m:
            out.append(f"  [비교표] {row} 줄에서 금액·'합계 %'·격차를 읽지 못했습니다 — 관세는 합계로 적어야 비교가 됩니다")
            continue
        won, pct, gap = int(m[1].replace(",", "")), float(m[2]), int(m[3].replace(",", ""))
        if won != round(pack * pct / 100):
            out.append(f"  [비교표] {name}: 합계 {pct}% 면 {round(pack * pct / 100):,}달러인데 {won:,}달러로 적혀 있습니다")
        if gap != won + credit:
            out.append(f"  [비교표] {name}: 격차가 {won + credit:,}달러여야 하는데 {gap:,}달러입니다")
        if f">−${won:,}</text>" not in html or f"관세 합계 {m[2]}%</text>" not in html:
            out.append(f"  [그림] {name}: 막대 그림의 금액·관세율이 표와 다릅니다")
    parts = re.search(r"합계 ([\d.]+)%</strong><br><span class=\"en\">기본 ([\d.]+) \+ 기존 301조 ([\d.]+) \+ 강제노동 301조 ([\d.]+)", html)
    if not parts or abs(float(parts[1]) - sum(float(x) for x in parts.groups()[1:])) > 0.01:
        out.append("  [중국산 관세] 합계와 항목별 관세의 합이 맞지 않습니다")
    # 카드와 머리글의 '그림 n · 표 n' 은 실제 개수와 같아야 한다
    for m in re.finditer(r'<details class="sec-card[^"]*" id="([^"]+)">(.*?)</details>', html, re.S):
        figs, tabs = m[2].count("<svg"), m[2].count("<table")
        want = (f"그림 {figs} · " if figs else "") + f"표 {tabs}"
        card = re.search(rf'<a class="gcard" href="#{m[1]}">.*?class="gc-meta">([^<]*)<', html, re.S)
        head = re.search(r'class="sec-meta">([^<]*)<', m[2])
        if not card or not head or card[1] != want or head[1] != want:
            out.append(f"  [개수] {m[1]}: 실제는 '{want}' 인데 카드 '{card and card[1]}', 머리글 '{head and head[1]}' 입니다")
    return out


def check_trade_comic() -> list[str]:
    """통상현황 만화 — 글감과 페이지가 같고, 말풍선의 숫자·날짜가 모두 본문에 있다(본문만 고치고 만화를 잊으면 여기서 걸린다)."""
    import re
    from pathlib import Path
    import build_trade_comic as tc
    out, page, text = [], tc.PAGE.read_text(encoding="utf-8"), tc.SRC.read_text(encoding="utf-8")
    if tc.place(page, text) != page:
        out.append("  [통상 만화] 글감과 페이지가 다릅니다 — python scripts/build_trade_comic.py")
    body = re.sub(r"<!-- comic:.*?<!-- /comic -->", " ", page, flags=re.S)
    body = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"</?(?:strong|b|em)>", "", body)))
    body += " ".join(f"{y}년 {int(m)}월 {int(d)}일" for y, m, d in re.findall(r"(20\d\d)\.(\d+)\.(\d+)", body))
    secs = tc.read(text)
    ids = [s["id"] for s in secs]
    want = ["top"] + [i for i in re.findall(r'<details class="sec-card full" id="([^"]+)"', page) if i != "overview"]
    if ids != want or any(len(s["cuts"]) != 4 for s in secs):
        out.append(f"  [통상 만화] 첫머리와 장마다 네 컷이어야 합니다: {[(s['id'], len(s['cuts'])) for s in secs]}")
    chars = set((Path(tc.ROOT) / "art/trade/chars.txt").read_text(encoding="utf-8"))
    used = set()
    for s in secs:
        for name, alt, lines in s["cuts"]:
            used.add(name)
            say = " ".join(l if l.startswith("*") else l.partition("|")[2] for l in lines)
            for n in re.findall(r"\d{4}년(?: \d+월(?: \d+일)?)?|\d+월 \d+일|\d[\d,.]*\d%|\d%|\d[\d,]*달러|\d+년까지", say):
                bare = re.sub(r"(달러|까지)$", "", n)
                if not re.search(rf"(?<![\d,.]){re.escape(bare)}(?!\d)", body):
                    out.append(f"  [통상 만화 숫자] {name}: '{n}' 이 본문에 없습니다 — 본문이 바뀌었으면 content/trade/comic.txt 도 고쳐 주세요")
            if len(alt) < 8 or max((len(l.partition("|")[2]) for l in lines if not l.startswith("*")), default=0) > 64:
                out.append(f"  [통상 만화] {name}: 그림 설명이 없거나 말풍선이 너무 깁니다(64자)")
            if (new := {c for c in say if "가" <= c <= "힣"} - chars):
                out.append(f"  [통상 만화 글꼴] {name}: 글씨체에 없는 글자 {''.join(sorted(new))} — python art/trade/font.py")
    have = {p.stem for p in tc.IMG.glob("*.webp")}
    if have != used:
        out.append(f"  [통상 만화 그림] 빠짐 {sorted(used - have)} · 안 씀 {sorted(have - used)}")
    return out


# 손으로 쓴 페이지의 말투(2026-12-23) — 어미 검사는 CI 에서만 따로 돌아, 고친 글을 올린 뒤에야 실패를 알았다.
def check_handwritten_tone() -> list[str]:
    from pathlib import Path
    import check_tone as ct
    root = Path(__file__).resolve().parent.parent / "site"
    out = []
    for page in [*sorted((root / "glossary").glob("*.html")), root / "trade/index.html"]:
        for bad in ct.verdict(ct.measure(ct._prose(page))):
            out.append(f"  [말투] {page.parent.name}/{page.name}: {bad}")
    return out


# 용어집(2026-12-24 만화책으로 새로 만듦) — 글감(content/glossary)을 고치고 다시 짓지 않으면 사이트에는 옛 글이 남고,
# 그림 이름을 틀리면 그 자리가 빈 칸으로 나가며, 처음 쓰는 글자는 만화 글씨체에 없어 그 글자만 다른 모양이 된다.
def check_glossary_built() -> list[str]:
    import re
    from pathlib import Path
    import build_glossary as bg
    root = Path(__file__).resolve().parent.parent
    G, out = root / "site/glossary", []
    made = bg.build()
    for name, text in made.items():
        p = G / name
        if not p.exists() or p.read_text(encoding="utf-8") != text:
            out.append(f"  [용어집] {name} 이 글감과 다릅니다 — python scripts/build_glossary.py 로 다시 지어 주세요")
    pages = {n: t for n, t in made.items() if n.endswith(".html")}
    all_html = "".join(pages.values())
    used = set(re.findall(r"img/([\w-]+)\.webp", all_html)) | {"sp_li", "sp_e", "sp_na"}      # sp_* 는 glossary.js 가 부른다
    have = {p.stem for p in (G / "img").glob("*.webp")}
    out += [f"  [용어집 그림] {n}.webp 이 없습니다" for n in sorted(used - have)]
    out += [f"  [용어집 그림] {n}.webp 은 아무 데서도 쓰지 않습니다" for n in sorted(have - used)]
    chars = set((root / "art/glossary/jua/chars.txt").read_text(encoding="utf-8"))
    new = sorted({c for c in re.sub(r"<[^>]+>", "", all_html) if "가" <= c <= "힣"} - chars)
    if new:
        out.append(f"  [용어집 글꼴] 만화 글씨체에 없는 글자: {''.join(new)[:40]} — python art/glossary/font.py 를 돌려 주세요")
    for n, t in pages.items():
        for m in re.finditer(r'<svg viewBox="0 0 (\d+) \d+" aria-hidden="true">(?=<line|<rect|<text)', t):
            if int(m[1]) > 460:
                out.append(f"  [용어집 그래프] {n}: 폭 {m[1]} 그래프에 휴대폰용(both)이 없습니다 — 글씨가 6px 로 줄어듭니다")
        for d in re.findall(r'<details class="dp".*?</details>', t, re.S):              # 칸마다 태그 짝이 맞아야 옆 칸이 말려 들어가지 않는다
            for tag in ("div", "table", "ul", "ol", "li", "p"):
                if len(re.findall(rf"<{tag}[\s>]", d)) != d.count(f"</{tag}>"):
                    out.append(f"  [용어집 더 깊이] {n}: <{tag}> 짝이 안 맞는 칸이 있습니다 — {re.sub(r'<[^>]+>', '', d)[:30]}")
        # a·b·c, 1·2·3, ①②③ 처럼 순서가 있는 설명은 한 줄에 하나씩(2026-12-24 사용자: '순서로 되어 있는 건 줄을 바꿔서')
        for cap in re.findall(r"<figcaption>.*?</figcaption>", t, re.S):
            if len(re.findall(r"<b>(?:[a-z]|\d{1,2})</b>", cap)) > 1:
                out.append(f"  [용어집 그림 설명] {n}: 기호를 한 문단에 이어 적었습니다 — 'a | 이름 | 설명' 으로 줄을 나눠 주세요: {re.sub(r'<[^>]+>', '', cap)[:40]}")
        for para in re.findall(r"<p[^>]*>((?:(?!</p>).)*)</p>|<td[^>]*>((?:(?!</td>).)*)</td>", t, re.S):
            text = "".join(para)
            if len(re.findall("[①②③④⑤⑥⑦⑧⑨]", text)) > 2 and "<br" not in text and "<li" not in text:
                out.append(f"  [용어집 순서] {n}: ①②③ 을 한 문단에 이어 적었습니다 — <ol class=\"seq\"> 로 나눠 주세요: {re.sub(r'<[^>]+>', '', text)[:40]}")
        for href in re.findall(r'href="([\w-]+)\.html(?:#[\w-]*)?"', t):
            if href + ".html" not in pages:
                out.append(f"  [용어집 링크] {n} → {href}.html 이 없습니다")
        if 'class="cut"' in t and t.count('class="cut"') != len(re.findall(r'<figure class="cut">.*?alt="[^"]{8,}"', t)):
            out.append(f"  [용어집 만화] {n}: 그림 설명(alt)이 빠진 컷이 있습니다 — 화면을 읽어 주는 기기에서 내용을 알 수 없습니다")
    for need in ("jua-LICENSE.txt", "glossary.css", "glossary.js"):
        if not (G / need).exists():
            out.append(f"  [용어집] {need} 이 없습니다")
    js = (G / "glossary.js").read_text(encoding="utf-8")
    if "id + '.html'" not in js:
        out.append("  [용어집] 예전 주소(glossary/#cathode)를 새 쪽으로 보내는 길이 없습니다")
    return out


# 용어집 부록 '통상 말'의 숫자는 통상현황과 같아야 한다 — 관세가 바뀌면 통상현황만 고치고 용어집을 잊기 쉽다(2026-12-24)
def check_trade_words_match() -> list[str]:
    import re
    from pathlib import Path
    import glossary_plots as gp
    root = Path(__file__).resolve().parent.parent
    page = re.sub(r"\s+", " ", (root / "site/trade/index.html").read_text(encoding="utf-8"))
    words = re.sub(r"<[^>]+>", "", (root / "content/glossary/deep/trade.html").read_text(encoding="utf-8")) + (root / "content/glossary/18-trade.txt").read_text(encoding="utf-8")
    out = []
    for name, seg in gp.DUTY:
        if seg and (f"합계 {sum(v for _, v, _ in seg):g}%" not in re.sub(r"<[^>]+>", "", page) or f"{name} 합계 {sum(v for _, v, _ in seg):g}%" not in words):
            out.append(f"  [통상 말] {name} 관세 합계가 통상현황·용어집 글·그래프에서 서로 다릅니다 — glossary_plots.DUTY 와 content/glossary/deep/trade.html 을 함께 고쳐 주세요")
    if f"${gp.AMPC['cell']} / kWh" not in page or f"${gp.AMPC['module']} / kWh" not in page or f"1kWh에 {gp.AMPC['cell']}달러" not in words or f"1kWh에 {gp.AMPC['module']}달러" not in words:
        out.append("  [통상 말] AMPC 단가가 통상현황과 용어집에서 다릅니다")
    for year, k in gp.AMPC["phase"][1:4]:
        if f"{year}년 {k:.0%}" not in page or f"{year}년 {k:.0%}" not in re.sub(r"\*\*", "", words):
            out.append(f"  [통상 말] 45X 가 {year}년에 {k:.0%} 로 준다는 내용이 통상현황이나 용어집에 없습니다")
    rows = re.findall(r'<tr><td class="k">(20\d\d)(?: 이후)?</td> ?<td>(.*?)</td> ?<td>(.*?)</td>', page)
    num = lambda x: int(re.search(r"(\d+)%", re.sub(r"<[^>]+>", "", x))[1])
    macr = {int(y): (num(a), num(b)) for y, a, b in rows if "%" in a and "%" in b}
    if macr != {2026 + i: (gp.MACR["part"][i], gp.MACR["ore"][i]) for i in range(8)}:
        out.append(f"  [통상 말] 연도별 조달 비율(MACR)이 통상현황 표와 용어집 그래프에서 다릅니다: {macr}")
    return out


# 휴대폰 가독성(2026-12-08 사용자 제보: 그림 속 글씨가 겹치고, 표가 옆으로 넘쳐 깨져 보임)
def check_section_numbers() -> list[str]:
    """글의 번호가 건너뛰지 않는다 — 2026-12-27: 본문이 세 토막인 글 2,283편이 05 다음에 07 로 보였다.
    HTML 의 번호는 스크립트가 칸을 찾는 이름표(07 시사점 · 08 용어)라 그대로 두고, 화면과 텔레그램에서만 차례대로 센다."""
    from pathlib import Path
    import send_report as sr
    out = []
    css = (Path(__file__).resolve().parent.parent / "site/assets/style.css").read_text(encoding="utf-8")
    for need in ("main.report { counter-reset: sec; }", "main.report .sec-num { font-size: 0; }", "counter-increment: sec; content: counter(sec, decimal-leading-zero)"):
        if need not in css:
            out.append(f"  [번호] style.css 에 차례대로 세는 규칙이 없습니다: {need}")
    msg = "\n".join(sr.build_message({"title": "글", "channel": "채널", "date": "2026-12-27", "url": "a.html"}, [(n, f"칸{n}", ["글."]) for n in ("01", "02", "05", "07", "08")]))
    if not all(x in msg for x in ("01. 칸01", "03. 칸05", "04. 칸07", "05. 칸08")):
        out.append(f"  [번호] 텔레그램에서도 번호를 차례대로 세어야 합니다: {msg[:200]}")
    return out


def check_mobile_readability() -> list[str]:
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent / "site"
    out = []
    css = (root / "assets/style.css").read_text(encoding="utf-8")
    m = re.search(r"\.diagram svg \{([^}]*)\}", css)
    if not m or "min-width: 680px" not in m.group(1):
        out.append("  [그림] 휴대폰에서도 680px 로 그려야 합니다 — 줄이면 9 단위 글씨가 7px 로 작아집니다")
    if '.diagram text[font-size="9.5"]' not in css:
        out.append("  [그림] 9~9.5 단위 글씨를 10.5 로 올리는 규칙이 없습니다")
    if "table.stack tbody tr { display: block" not in css or "@media (max-width: 640px)" not in css:
        out.append("  [표] 휴대폰에서 표를 줄마다 쌓는 규칙(table.stack)이 없습니다")
    # 리포트 글의 표(2026-12-23) — 긴 용어 하나가 칸을 밀어 1,336편 중 341편이 360px 화면 밖으로 넘쳤다
    for need in (".report section > table td, .report section > table th { overflow-wrap: anywhere",
                 ".report section > table.glossary:not(.impl) { table-layout: fixed",
                 ".report .section-grid > * { min-width: 0"):
        if need not in css:
            out.append(f"  [표] 리포트 표를 휴대폰 폭에 맞추는 규칙이 없습니다: {need[:60]}")
    js = (root / "assets/tables.js").read_text(encoding="utf-8")
    if "classList.contains('num')" not in js or "rowspan" not in js or "data-label" not in js:
        out.append("  [표] tables.js 가 숫자 비교표·합친 칸을 건너뛰고 머리글을 붙이지 않습니다")
    for page in ["trade/index.html", *(f"glossary/{p.name}" for p in sorted((root / "glossary").glob("*.html")))]:
        html = (root / page).read_text(encoding="utf-8")
        if "assets/tables.js" not in html:
            out.append(f"  [표] {page} 가 tables.js 를 불러오지 않습니다")
        # 그림 속 8.5 단위 이하 글씨는 작은 원 안의 원소·분자 기호(Li⁺·O₂·H₂O 등 세 글자 이하)만 허용한다
        for svg in re.findall(r"<svg.*?</svg>", html, re.S):
            for t in re.findall(r'<text[^>]*font-size="(\d+(?:\.\d+)?)"[^>]*>([^<]*)<', svg):
                if float(t[0]) < 9 and len(t[1].strip()) > 3:
                    out.append(f"  [그림 글씨] {page} '{t[1].strip()[:20]}' 이 {t[0]} 단위입니다 — 10 이상으로")
    inv = (Path(__file__).resolve().parent / "investors.py").read_text(encoding="utf-8")
    if '<table class="etf"' in inv:
        out.append("  [투자 거장] ETF 4칸 표가 되살아났습니다 — 휴대폰에서 카드 밖으로 넘칩니다")
    return out
