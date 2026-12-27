"""회귀 검사 — 자막·음성 인식·리포트 아카이브·환각 수치 방어.

실행은 test_keywords.py 가 이 파일의 check_* 함수를 자동으로 모아 돌린다(수동 목록 없음).
"""
from __future__ import annotations

import sys


# archive.yml 과 summarize-url.yml 은 <같은> KTH_01_GEMINI_API_KEY 하루 한도를
# 나눠 쓴다. archive.yml 이 하루 4회로 먼저 돌며 한도를 다 쓰면, 그 뒤에
# 즐겨찾기 탭에서 URL 을 제출한 사람은 예비 경로 하나 없이 바로 실패한다
# — 한쪽만 예비 경로(추가 키·GitHub Models·NVIDIA)를 갖고 있으면 이 일이
# 조용히 반복된다(2026-10-28 발견). 두 워크플로가 같은 것을 받는지 고정한다.
def check_transcripts_module() -> list[str]:
    """자막 확보 사다리의 단일 입구 — 순서·캐시 우회·약한 출처·음성 인식 호출 조건."""
    import transcripts as tr
    out = []
    orig = (tr._transcript_api, tr._ytdlp_transcript, tr.transcript_cache.get)
    long = "가" * 100
    import os
    os.environ.pop("GITHUB_ACTIONS", None)      # 러너에서도 '집 PC' 경로의 동작을 검사한다(끝나면 harness 가 되돌린다)
    try:
        tr.reset_state()
        order = []
        tr.transcript_cache.get = lambda v: (long, "local-cache") if v == "hit" else None
        def api(v):
            order.append("api")
            if v in ("fail", "none"): raise RuntimeError("blocked")
            return long
        def ytdlp(v):
            order.append("yt")
            return ("", "unavailable") if v == "none" else (long, "yt-dlp-captions")
        tr._transcript_api, tr._ytdlp_transcript = api, ytdlp

        if tr.acquire("hit") != (long, "local-cache") or order:
            out.append("  [캐시 적중] 캐시를 쓰고 네트워크는 건드리지 않아야 합니다")
        order.clear()
        if tr.acquire("hit", use_cache=False)[1] != "youtube-transcript-api":
            out.append("  [use_cache=False] 캐시를 건너뛰고 API 로 가야 합니다")
        order.clear()
        if tr.acquire("fail")[1] != "yt-dlp-captions" or order != ["api", "yt"]:
            out.append(f"  [API 실패] yt-dlp 로 넘어가야 하는데 {order}")
        calls = []
        r = tr.acquire("none", stt=lambda v: calls.append(v) or long, stt_source="stt-x")
        if r != (long, "stt-x") or calls != ["none"]:
            out.append(f"  [자막 없음 + stt] 음성 인식 결과를 써야 하는데 {r[1]}")
        calls.clear()
        tr.acquire("fail", stt=lambda v: calls.append(v) or long)
        if calls:
            out.append("  [자막 있음] 음성 인식을 부르면 안 됩니다(비용)")
        def boom(v): raise RuntimeError("quota")
        if tr.acquire("none", stt=boom) != ("", "unavailable"):
            out.append("  [stt 예외] ('', 'unavailable') 이어야 합니다")
        if tr.acquire("none", stt=lambda v: "짧음") != ("", "unavailable"):
            out.append("  [stt 결과가 너무 짧음] 근거로 쓰면 안 됩니다")
        order.clear()
        os.environ["GITHUB_ACTIONS"] = "true"
        if tr.acquire("fail") != ("", "unavailable") or order:
            out.append(f"  [Actions 러너] 항상 막히는 자막 네트워크 시도를 건너뛰어야 하는데 {order}")
        if tr.acquire("hit")[1] != "local-cache":
            out.append("  [Actions 러너] 캐시는 그대로 써야 합니다")
        os.environ["TRANSCRIPT_NETWORK"] = "1"
        if tr.acquire("fail")[1] != "yt-dlp-captions":
            out.append("  [TRANSCRIPT_NETWORK=1] 다시 켤 수 있어야 합니다")
        os.environ.pop("GITHUB_ACTIONS"); os.environ.pop("TRANSCRIPT_NETWORK")
        if "unavailable" not in tr.WEAK_SOURCES or "yt-dlp-captions" in tr.WEAK_SOURCES:
            out.append("  [WEAK_SOURCES] unavailable 만 약한 출처여야 합니다")
        import generate_report as g
        if g.WEAK_SOURCES is not tr.WEAK_SOURCES:
            out.append("  [generate_report] WEAK_SOURCES 가 단일 정의가 아닙니다")
    finally:
        tr._transcript_api, tr._ytdlp_transcript, tr.transcript_cache.get = orig
        tr.reset_state()
    return out


def check_stt_fallback() -> list[str]:
    """자막 없는 영상의 음성 인식 폴백(Groq·NVIDIA) — 키 노출·분할·한도 대기·비용 상한."""
    import os, shutil, subprocess, tempfile
    from datetime import datetime, timedelta, timezone
    from pathlib import Path
    import stt_fallback as st
    import requests
    out = []
    keys = ("GROQ_API_KEY", "STT_PROVIDER", "NVIDIA_API_KEY", "NVIDIA_ASR_FUNCTION_ID")
    saved = {k: os.environ.pop(k, None) for k in keys}
    orig_post, orig_sleep, orig_split = requests.post, st.time.sleep, st.split_audio
    # ※ GitHub 러너에는 ffmpeg 이 없다. 2026-11-13 에 이 검사가 ffmpeg 을 직접 불러 러너에서 죽었고,
    #   그 바람에 뒤의 파이프라인 단계가 통째로 건너뛰어졌다. ffmpeg 이 없으면 분할만 흉내 낸다
    #   (음성 인식은 집 PC 전용 기능이라 러너에서 진짜 분할을 확인할 이유가 없다).
    has_ffmpeg = shutil.which("ffmpeg") is not None

    def make_audio(path):
        if has_ffmpeg:
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                            "sine=frequency=440:duration=20", str(path)], check=True)
        else:
            path.write_bytes(b"x")

    def fake_split(path, out_dir, chunk_sec=900, fmt="mp3"):
        parts = []
        for i in range(-(-20 // chunk_sec)):        # 20초짜리 가짜 음성
            f = out_dir / f"chunk_{i:03d}.{fmt}"
            f.write_bytes(b"x")
            parts.append(f)
        return parts

    try:
        if not has_ffmpeg:
            st.split_audio = fake_split
        if st.available():
            out.append("  [키 없음] available() 이 True 입니다")
        os.environ["NVIDIA_API_KEY"] = "nv-key-0"
        os.environ["GROQ_API_KEY"] = "gq-key-1"
        if st.provider() != "groq":
            out.append("  [키 둘 다] 무료 한도가 큰 groq 가 우선이어야 합니다")
        os.environ["STT_PROVIDER"] = "nvidia"
        if st.provider() != "nvidia":
            out.append("  [STT_PROVIDER] 지정한 공급자가 선택되지 않았습니다")
        os.environ.pop("STT_PROVIDER")
        os.environ.pop("NVIDIA_API_KEY")

        class R:
            def __init__(s, code, body, headers=None):
                s.status_code, s._b, s.text, s.headers = code, body, str(body), headers or {}
            def json(s): return s._b
        calls = []
        def ok(url, **kw):
            calls.append((url, kw)); return R(200, {"text": f" 조각{len(calls)} "})
        requests.post = ok

        with tempfile.TemporaryDirectory() as d:
            wav = Path(d) / "a.wav"
            make_audio(wav)
            text = st.transcribe_file(wav, chunk_sec=8)
        if len(calls) != 3:
            out.append(f"  [20초를 8초 단위로] 3조각이어야 하는데 {len(calls)}번 요청했습니다")
        if text != "조각1 조각2 조각3":
            out.append(f"  [조각 이어붙이기] 순서·공백이 잘못됐습니다: {text!r}")
        url, kw = calls[0]
        if "groq.com" not in url or kw["headers"].get("Authorization") != "Bearer gq-key-1":
            out.append("  [Groq] 주소 또는 Authorization 헤더가 잘못됐습니다")
        if kw["data"].get("language") != "ko" or kw["data"].get("model") != "whisper-large-v3":
            out.append("  [Groq] 언어(ko)·모델이 잘못됐습니다")

        seq = iter([R(429, "slow", {"retry-after": "7"}), R(200, {"text": "다시 성공"})])
        waits = []
        requests.post = lambda url, **kw: next(seq)
        st.time.sleep = lambda s: waits.append(s)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "c.mp3"; f.write_bytes(b"x")
            if st._post("groq", f) != "다시 성공":
                out.append("  [429 뒤 재시도] 결과를 받지 못했습니다")
        if waits != [7.0]:
            out.append(f"  [429 대기] retry-after 7초를 따라야 하는데 {waits}")

        # NVIDIA 공급자: 선택 순서·모델 우선순위·모델 실패 시 다음 모델·wav 분할
        os.environ.pop("GROQ_API_KEY")
        os.environ["NVIDIA_API_KEY"] = "nv-key-1"
        if st.provider() != "nvidia":
            out.append("  [NVIDIA 키만] provider() 가 nvidia 가 아닙니다")
        os.environ["GROQ_API_KEY"] = "gq-key-1"
        if st.provider() != "groq":
            out.append("  [Groq+NVIDIA] groq 가 먼저여야 합니다")
        os.environ.pop("GROQ_API_KEY")
        fl = {"functions": [
            {"name": "ai-parakeet-1_1b-rnnt-multilingual-asr", "id": "id-parakeet", "status": "ACTIVE"},
            {"name": "ai-canary-1b-asr", "id": "id-canary", "status": "ACTIVE"},
            {"name": "ai-whisper-large-v3", "id": "id-whisper", "status": "ACTIVE"},
            {"name": "ai-parakeet-ctc-0_6b-es", "id": "id-es", "status": "ACTIVE"}]}
        had_get = hasattr(requests, "get")
        orig_get = getattr(requests, "get", None)
        requests.get = lambda url, **kw: R(200, fl)
        st._nvidia_ids.clear()
        ids = [n for n, _ in st._nvidia_function_ids("nv-key-1")]
        if ids != ["ai-whisper-large-v3", "ai-canary-1b-asr", "ai-parakeet-1_1b-rnnt-multilingual-asr"]:
            out.append(f"  [NVIDIA 모델 우선순위] whisper→canary→parakeet 여야 하는데 {ids}")
        fl["functions"][2]["status"] = "INACTIVE"
        st._nvidia_ids.clear()
        if "ai-whisper-large-v3" in [n for n, _ in st._nvidia_function_ids("nv-key-1")]:
            out.append("  [비활성 모델] INACTIVE 인 whisper 가 후보에 들어갔습니다")
        fl["functions"][2]["status"] = "ACTIVE"
        st._nvidia_ids.clear()
        if had_get:
            requests.get = orig_get
        else:
            del requests.get
        tried = []
        orig_chunk = st._nvidia_chunk
        def fake_chunk(fid, key, wav):
            tried.append(fid)
            if fid == "id-whisper":
                raise RuntimeError("Unavailable model")
            return "안녕"
        st._nvidia_chunk = fake_chunk
        st._nvidia_ids.update({"ai-whisper-large-v3": "id-whisper", "ai-canary-1b-asr": "id-canary"})
        with tempfile.TemporaryDirectory() as d:
            wav = Path(d) / "a.wav"
            make_audio(wav)
            parts = st.split_audio(wav, Path(d), 8, fmt="wav")
            if len(parts) != 3 or parts[0].suffix != ".wav":
                out.append(f"  [wav 분할] 20초/8초 → 3조각 wav 여야 하는데 {len(parts)}조각")
            res = st._transcribe_nvidia(wav, "nv-key-1")
        st._nvidia_chunk = orig_chunk
        st._nvidia_ids.clear()
        if "id-canary" not in tried or tried[0] != "id-whisper":
            out.append(f"  [모델 실패 시 다음 모델] whisper 실패 뒤 canary 로 넘어가야 하는데 {tried}")

        requests.post = lambda url, **kw: R(401, {"detail": "bad"})
        try:
            with tempfile.TemporaryDirectory() as d:
                f = Path(d) / "c.mp3"; f.write_bytes(b"x")
                st._post("groq", f)
            out.append("  [HTTP 401] 예외가 나지 않았습니다")
        except RuntimeError as exc:
            if "gq-key-1" in str(exc):
                out.append("  [오류 메시지] API 키가 메시지에 노출됩니다")
    finally:
        requests.post, st.time.sleep, st.split_audio = orig_post, orig_sleep, orig_split
        for k, v in saved.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v

    now = datetime(2026, 11, 13, 12, tzinfo=timezone.utc)
    if st.old_enough((now - timedelta(hours=2)).isoformat(), 12, now):
        out.append("  [2시간 전 영상] 기다려야 하는데 통과했습니다")
    if not st.old_enough((now - timedelta(hours=30)).isoformat(), 12, now):
        out.append("  [30시간 전 영상] 통과해야 하는데 막혔습니다")
    if not st.old_enough("", 12, now):
        out.append("  [게시 시각 모름] 막으면 안 됩니다")
    src = (Path(__file__).resolve().parent / "fetch_transcripts_local.py").read_text(encoding="utf-8")
    if "stt_fallback.old_enough" not in src or "stt_used < args.stt_limit" not in src:
        out.append("  [fetch_transcripts_local] 대기 시간·건수 상한 배선이 없습니다")
    return out


def check_report_archive() -> list[str]:
    """reports.json 단일 입구 — 병합·삭제·원자적 기록·분류 보정."""
    import json, tempfile
    from pathlib import Path
    import report_archive as ra
    out = []
    saved = (ra.REPORTS_JSON, ra.DATA_DIR, ra.NEWS_DIR, ra.MAX_REPORTS)
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        ra.DATA_DIR, ra.NEWS_DIR = d / "data", d / "news"
        ra.REPORTS_JSON = ra.DATA_DIR / "reports.json"
        ra.NEWS_DIR.mkdir(parents=True)
        ra.MAX_REPORTS = None
        try:
            def rep(i, date, vid, cat="macro"):
                (ra.NEWS_DIR / f"{i}.html").write_text("x", encoding="utf-8")
                return {"id": i, "date": date, "url": f"{i}.html", "video_id": vid,
                        "category": cat, "relation": "direct", "title": i}
            ra.merge([rep("a", "2026-01-01", "va"), rep("b", "2026-01-03", "vb", cat="없는분류")])
            ra.merge([rep("a", "2026-01-01", "va")])          # 같은 id 는 갱신(중복 안 생김)
            got = ra.load()
            if [r["id"] for r in got] != ["b", "a"]:
                out.append(f"  [병합] 중복 없이 최신순이어야 하는데 {[r['id'] for r in got]}")
            if got[0]["category"] == "없는분류":
                out.append("  [분류 보정] 등록 안 된 카테고리가 그대로 남았습니다")
            raw = ra.REPORTS_JSON.read_text(encoding="utf-8")
            if '"generated_at"' not in raw or '"channels"' not in raw or raw.startswith('{"'):
                out.append("  [기록 형식] generated_at·channels·들여쓰기가 있어야 합니다")
            if list(ra.DATA_DIR.glob("*.tmp")):
                out.append("  [원자적 기록] 임시 파일이 남았습니다")
            gone = ra.remove_ids(["a"])
            if [r["id"] for r in gone] != ["a"] or (ra.NEWS_DIR / "a.html").exists():
                out.append("  [삭제] 인덱스와 HTML 이 함께 지워져야 합니다")
            if [r["id"] for r in ra.load()] != ["b"]:
                out.append("  [삭제 뒤 인덱스] b 만 남아야 합니다")
            if ra.remove_ids(["없음"]) != []:
                out.append("  [없는 id] 빈 목록이어야 합니다")
            gone = ra.remove_video_ids(["vb"])
            if len(gone) != 1 or ra.load() != []:
                out.append("  [video_id 로 삭제] 지워지지 않았습니다")
            ra.MAX_REPORTS = 1
            ra.merge([rep("c", "2026-02-01", "vc"), rep("d", "2026-02-02", "vd")])
            if [r["id"] for r in ra.load()] != ["d"] or (ra.NEWS_DIR / "c.html").exists():
                out.append("  [보관 상한] 초과분의 인덱스와 HTML 이 정리돼야 합니다")
        finally:
            ra.REPORTS_JSON, ra.DATA_DIR, ra.NEWS_DIR, ra.MAX_REPORTS = saved
    import build_index, delete_report, check_published, inspect
    if build_index.load_existing is not ra.load or build_index.merge is not ra.merge:
        out.append("  [build_index] 기존 이름이 report_archive 를 가리켜야 합니다")
    for mod in (delete_report, check_published):
        if "REPORTS_JSON.write_text" in inspect.getsource(mod):
            out.append(f"  [{mod.__name__}] reports.json 을 직접 쓰고 있습니다 — report_archive 를 쓰세요")
    return out


def check_hallucination_guards() -> list[str]:
    """2026-11-12: 자막 없이 입력에 없던 '코스피 2,500선'이 발행됐다."""
    import generate_report as g
    out = []
    meta = {"title": "코스피 흔들리는 이유", "description": ""}
    bad = {"title": "코스피 2,500선 위태", "meta_description": "코스피가 2,500선 아래로",
           "_transcript_source": "unavailable", "relation": "indirect"}

    def raises(data, tr="", ref=None, force=False):
        try:
            g.verify_grounding(data, meta, tr, reference=ref, force=force)
        except g.InsufficientContext:
            return True
        return False

    if not raises(bad):
        out.append("  [자막 없음 + 입력에 없는 '2,500선'] 기각되지 않았습니다")
    if raises(bad, tr="오늘 코스피는 2,500선에서 마감했다"):
        out.append("  [입력에 실제로 있는 수치] 잘못 기각됐습니다")
    if raises(dict(bad, _transcript_source="youtube-transcript-api")):
        out.append("  [정식 자막 출처] 약한 출처 규칙이 잘못 적용됐습니다")
    if not raises(dict(bad, title="반도체 약세", meta_description="약세", relation="context")):
        out.append("  [자막 없음 + context] 기각되지 않았습니다")
    ref = [{"title": f"코스피 {v}선 돌파", "summary": ""} for v in (6000, 6400, 7000)]
    gem = dict(bad, _transcript_source="gemini-video")
    if not raises(gem, ref=ref):
        out.append("  [코스피 2,500 vs 최근 중앙값 6,400] 기각되지 않았습니다")
    if raises(dict(gem, title="코스피 5,300선 하회", meta_description="5,300"), ref=ref):
        out.append("  [코스피 5,300 (중앙값 -17%)] 잘못 기각됐습니다")
    # 2026-12-24: 제목의 '코스피…2027년'을 지수 2,027 로 읽어 멀쩡한 영상을 버렸다. 시가총액·거래대금·계좌 수도 지수가 아니다.
    for title in ("포모 사이클의 끝자락에 놓인 코스피…2027년에도 이어질 AI 사이클", "코스피 시가총액 4,000조 원 시대", "코스피 거래대금 12,000억 원",
                  "코스피 투자자 1,400만 명의 선택", "코스피에서 뛴 1,200개 종목"):
        if (lv := g.kospi_levels(title)) or raises(dict(gem, title=title, meta_description=""), ref=ref):
            out.append(f"  [지수가 아닌 숫자] '{title}' 을 코스피 {lv} 로 읽었습니다")
    for title, want in (("코스피 5,000 개인이 떠받쳤다", 5000), ("코스피 2,027선", 2027), ("코스피 5,000 조정 국면", 5000), ("코스피가 5,000만 지키면", 5000),
                        ("코스피 7000을 향한 시장", 7000), ("코스피 5,000주변에서 멈춘 까닭", 5000)):
        if g.kospi_levels(title) != [want]:
            out.append(f"  [지수] '{title}' 에서 {want:,} 를 읽지 못했습니다({g.kospi_levels(title)})")
    src = open(g.__file__, encoding="utf-8").read()
    if 'transcript_source in WEAK_SOURCES' not in src:
        out.append("  [source_note] unavailable 이 약한 출처로 취급되지 않습니다")
    return out


def check_transcript_trim_limit() -> list[str]:
    """자막 상한 — 통상 방송(약 2.7만 자)은 통째로 들어가고, 더 길면 앞·뒤를 남긴다."""
    import generate_report as g
    out = []
    if g.MAX_TRANSCRIPT_CHARS != 30000:
        out.append(f"  [자막 상한] 기본값이 30,000자여야 하는데 {g.MAX_TRANSCRIPT_CHARS:,}자입니다")
    whole = "가" * 27000
    if g.trim_transcript(whole) != whole:
        out.append("  [2.7만 자 방송] 잘리면 안 됩니다(가운데 내용이 사라집니다)")
    long = "A" * 20000 + "B" * 20000 + "C" * 20000
    got = g.trim_transcript(long)
    if "생략" not in got or not got.startswith("A") or not got.rstrip().endswith("C") or len(got) > 30100:
        out.append("  [6만 자 방송] 앞·뒤를 남기고 상한 안으로 줄여야 합니다")
    return out


def check_normalize_fields() -> list[str]:
    """모델이 문자열 자리에 목록·숫자·None 을 보내도 렌더링이 죽지 않아야 한다(2026-11-13 에 6건 유실)."""
    import generate_report as g
    out = []
    data = {"title": "제목", "meta_description": ["한 줄", "요약"], "summary": None,
            "battery_implication": 7, "_transcript_source": "gemini-video", "relation": "indirect",
            "overview": {"topic": "주제", "channel": "채널", "key_figures": ["3조 원", "12%"],
                         "impact": {"a": "영향"}, "tickers": ["삼성전자", "SK하이닉스"]},
            "sections": [{"heading": ["소제목"], "body": ["문장 하나.", "문장 둘."]}, "잘못된 항목"],
            "glossary": [{"term": "HBM", "desc": ["설명"], "analogy": None}]}
    g.normalize_fields(data)
    if data["overview"]["tickers"] != "삼성전자, SK하이닉스":
        out.append(f"  [목록 → 문자열] tickers 가 {data['overview']['tickers']!r}")
    if data["summary"] != "" or data["battery_implication"] != "7":
        out.append("  [None·숫자] 문자열로 맞춰지지 않았습니다")
    if len(data["sections"]) != 1 or data["sections"][0]["body"] != "문장 하나., 문장 둘.":
        out.append("  [sections] 잘못된 항목 제거·본문 문자열화가 안 됐습니다")
    try:
        page = g.render_html(data, {"channel": "삼프로TV", "video_id": "abc"}, "2026-11-13")
        if "SK하이닉스" not in page:
            out.append("  [렌더링] 내용이 빠졌습니다")
    except Exception as exc:  # noqa: BLE001
        out.append(f"  [렌더링] 목록 필드에서 죽었습니다 — {exc.__class__.__name__}: {exc}")
    return out


def _filled(**kw) -> dict:
    """빈 곳이 없는 글 한 편."""
    return {"title": "금리와 배터리", "meta_description": "한 줄 요약입니다.", "summary": "전체 요지입니다.", "battery_implication": "시사점입니다.", "relation": "indirect",
            "_transcript_source": "gemini-transcript", "overview": {"topic": "금리", "channel": "삼프로TV", "key_figures": "3%", "impact": "영향", "tickers": ""},
            "sections": [{"heading": "소제목", "body": "금리가 내리면 할부 부담이 줄어 전기차 수요가 살아날 수 있다는 이야기입니다. " * 2}],
            "glossary": [{"term": "금리", "desc": "돈을 빌린 값", "analogy": ""}], **kw}


def check_blank_report_guard() -> list[str]:
    """빈 답이 글을 덮어쓰면 안 된다 — 2026-09-12 에 제목도 내용도 없는 글이 만들어져 석 달 넘게 목록에 있었다."""
    import inspect
    import json
    import types
    import generate_report as g
    out = []
    if g.foreign_part(_filled()) or g.foreign_part({**_filled(), "title": "OpenAI·Anthropic 경쟁"}):
        out.append("  [한국어] 한글이 섞인 제목을 영어로 오해했습니다")
    if g.foreign_part({**_filled(), "title": "Brazil-Argentina Diplomatic Rift"}) != "제목" or g.foreign_part({**_filled(), "meta_description": "What it means for Korea."}) != "한 줄 소개":
        out.append("  [한국어] 제목·소개가 통째로 영어인 글을 걸러야 합니다")
    if "foreign_part(data)" not in inspect.getsource(g.process_video):
        out.append("  [한국어] 올리기 직전에 확인해야 합니다")
    if g.blank_part(g.normalize_fields(_filled())):
        out.append("  [다 찬 글] 비었다고 보면 안 됩니다")
    for what, data in (("엉뚱한 모양", {"report": _filled()}), ("제목 없음", _filled(title=" ")), ("요약 없음", _filled(meta_description=None)), ("본문 없음", _filled(sections=[])),
                       ("본문이 한 줄", _filled(sections=[{"heading": "소제목", "body": "짧음"}]))):
        if not g.blank_part(g.normalize_fields(dict(data))):
            out.append(f"  [{what}] 빈 글로 알아봐야 합니다")
    saved = (g._get_client, g._resolve_model, g._generate)
    try:
        g._get_client, g._resolve_model = (lambda: None), (lambda c: "m")
        for answer, ok in (("{}", False), (json.dumps(_filled(), ensure_ascii=False), True)):
            g._generate = lambda *a, answer=answer, **k: types.SimpleNamespace(text=answer)
            try:
                g.rewrite_tone({"title": "t", "src": "gemini-video"}, "본문")
                done = True
            except ValueError:
                done = False
            if done != ok:
                out.append(f"  [말투 다시 쓰기] {'다 찬 답은 받아야' if ok else '빈 답으로 원래 글을 덮어쓰면 안'} 됩니다")
    finally:
        g._get_client, g._resolve_model, g._generate = saved
    page = g.render_html(g.normalize_fields(_filled()), {"channel": "삼프로TV", "video_id": "abcdefghijk"}, "2026-12-23")
    if "관련 종목·기업" in page or "<td></td>" in page or "비유·예시" in page or "핵심 수치·규모" not in page:
        out.append("  [빈 줄] 쓸 것이 없는 줄·칸은 빼고 나머지는 남겨야 합니다")
    return out


def check_adopt_unlisted_reports() -> list[str]:
    """실행이 끊겨 파일만 남은 글을 목록에 되찾아 넣는다 — 같은 영상의 글이 있거나 글이 아닌 파일은 건드리지 않는다."""
    import contextlib
    import io
    import tempfile
    from pathlib import Path
    import generate_report as g
    import report_archive as A
    out = []
    saved = (A.NEWS_DIR, A.DATA_DIR, A.REPORTS_JSON)
    page = lambda vid, title, scope="battery": g.render_html(g.normalize_fields(_filled(title=title, _scope=scope)), {"channel": "언더스탠딩 & 친구", "video_id": vid}, "2026-09-29")  # noqa: E731
    try:
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            A.NEWS_DIR, A.DATA_DIR = Path(tmp) / "news", Path(tmp) / "data"
            A.REPORTS_JSON = A.DATA_DIR / "reports.json"
            A.NEWS_DIR.mkdir()
            listed = {"id": "a", "url": "a.html", "video_id": "aaaaaaaaaaa", "title": "있는 글", "date": "2026-09-28", "category": "macro", "relation": "context"}
            A.save([listed])
            for name, text in (("a.html", page("aaaaaaaaaaa", "있는 글")), ("index.html", page("iiiiiiiiiii", "목록")), ("twin.html", page("aaaaaaaaaaa", "같은 영상")),
                               ("lost.html", page("bbbbbbbbbbb", "빠진 <글> & 이야기", "general")), ("blank.html", page("ccccccccccc", "")), ("x.html", "<html></html>")):
                (A.NEWS_DIR / name).write_text(text, encoding="utf-8")
            got = A.adopt()
            after = {r["url"]: r for r in A.load()}
            again = A.adopt()
        if [r["url"] for r in got] != ["lost.html"] or set(after) != {"a.html", "lost.html"} or after["a.html"] != listed or again:
            out.append(f"  [되찾기] 빠진 글만 한 번 넣어야 합니다: {[r['url'] for r in got]} · 다시 {len(again)}편")
        want = {"id": "lost", "date": "2026-09-29", "channel": "언더스탠딩 & 친구", "title": "빠진 <글> & 이야기", "summary": "한 줄 요약입니다.", "video_id": "bbbbbbbbbbb",
                "video": "https://www.youtube.com/watch?v=bbbbbbbbbbb", "src": "gemini-transcript", "scope": "general", "pv": g.PROMPT_VERSION}
        if (r := after.get("lost.html")) and (bad := {k: r.get(k) for k, v in want.items() if r.get(k) != v}):
            out.append(f"  [되찾기] 글에 적힌 그대로 되살려야 합니다: {bad}")
    finally:
        A.NEWS_DIR, A.DATA_DIR, A.REPORTS_JSON = saved
    return out


def check_channel_health_verdict() -> list[str]:
    """채널 점검 — 없는 채널(404)·0건은 실패, 유튜브가 붐빈 것(503·429·끊김)이나 전부 막힌 것은 채널 탓이 아니다."""
    import contextlib
    import io
    import check_channels as C
    out = []
    saved = (C._fetch_rss_bytes, C.CHANNELS, sys.argv)
    feed = b"<?xml version='1.0'?><feed xmlns='http://www.w3.org/2005/Atom'><title>a</title><entry><title>v</title></entry></feed>"
    try:
        sys.argv, C.CHANNELS = ["x"], [{"name": n, "channel_id": n} for n in "abc"]
        for what, answers, want in (("모두 정상", {}, 0), ("없는 채널", {"b": (None, 404)}, 1), ("0건", {"b": (b"<feed/>", 200)}, 1), ("잠깐 붐빔", {"b": (None, 503), "c": (None, 429)}, 0),
                                    ("연결 끊김", {"a": (None, "err:Timeout")}, 0), ("붐빔과 없는 채널", {"a": (None, 503), "b": (None, 404)}, 1), ("전부 막힘", {k: (None, 404) for k in "abc"}, 0)):
            C._fetch_rss_bytes = lambda url, answers=answers: answers.get(url[-1], (feed, 200))
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                got = C.main()
            if got != want:
                out.append(f"  [{what}] {'실패로 알려야' if want else '실패로 치지 않아야'} 합니다")
    finally:
        C._fetch_rss_bytes, C.CHANNELS, sys.argv = saved
    return out


def check_implication_structure() -> list[str]:
    """07 구조 필드(implication)가 어떤 모양으로 와도 렌더링이 죽지 않고, 있으면 표로 나온다(2026-12-07)."""
    import generate_report as g
    out = []
    n = g.normalize_implication({"chain": "금리 인하 → 할부 부담 감소 → 전기차 수요", "segments": ["EV", "ESS", "EV"],
                                 "direction": "부정적", "counterpoint": "보조금이 다시 생기면 달라집니다",
                                 "watch": ["12월 FOMC", {"what": "11월 전기차 판매", "why": "수요 회복 확인"}]})
    if n.get("chain") != ["금리 인하", "할부 부담 감소", "전기차 수요"]:
        out.append(f"  [연결 고리 문자열 → 목록] {n.get('chain')}")
    if n.get("segments") != ["전기차", "ESS"]:
        out.append(f"  [위치 별칭·중복] {n.get('segments')}")
    if n.get("direction") != "부정":
        out.append(f"  [방향 '부정적' → '부정'] {n.get('direction')!r}")
    if [w["what"] for w in n.get("watch", [])] != ["12월 FOMC", "11월 전기차 판매"]:
        out.append(f"  [확인할 것 정규화] {n.get('watch')}")
    for bad in (None, "문자열", ["목록"], {"chain": ["하나뿐"]}, {}):
        if g.normalize_implication(bad) != {}:
            out.append(f"  [쓸 게 없으면 빈 값] {bad!r} → {g.normalize_implication(bad)}")
    base = {"title": "제목", "meta_description": "요약", "summary": "요약", "relation": "indirect",
            "_transcript_source": "gemini-video", "overview": {}, "sections": [{"heading": "h", "body": "b"}],
            "glossary": [], "battery_implication": "본문"}
    meta = {"channel": "삼프로TV", "video_id": "abc"}
    try:
        old = g.render_html(g.normalize_fields(dict(base)), meta, "2026-12-07")
        if 'class="glossary impl"' in old:
            out.append("  [옛 리포트] implication 이 없는데 구조 표가 나왔습니다")
        new = g.render_html(g.normalize_fields(dict(base, implication={
            "chain": ["관세 15% 제안", "대미 수출 셀 가격 부담"], "segments": ["셀"], "direction": "부정",
            "watch": [{"what": "1월 25일 공청회", "why": "확정 세율"}]})), meta, "2026-12-07")
        for need in ('class="glossary impl"', "연결 고리", "관세 15% 제안 → 대미 수출 셀 가격 부담",
                     "부정 — 나빠지는 쪽", "1월 25일 공청회"):
            if need not in new:
                out.append(f"  [구조 표] '{need}' 가 렌더링되지 않았습니다")
        gen = dict(base)
        gen.pop("battery_implication")
        gen["industry_implication"] = "일반 범위 본문"
        page = g.render_html(g.normalize_fields(gen), meta, "2026-12-07")
        if "일반 범위 본문" not in page:
            out.append("  [키 보정] industry_implication 으로 온 본문이 07 에 실리지 않았습니다")
    except Exception as exc:  # noqa: BLE001
        out.append(f"  [렌더링] 예외 — {exc.__class__.__name__}: {exc}")
    return out


def check_policy_facts() -> list[str]:
    """현재 제도 메모는 시한이 지나면 빠지고, 메모 전체가 낡으면 프롬프트에 넣지 않는다."""
    from datetime import date, timedelta
    import policy_facts as pf
    out = []
    as_of = date.fromisoformat(pf.AS_OF)
    if not pf.active_facts(as_of):
        out.append("  [기준일 당일] 쓸 사실이 하나도 없습니다")
    for fact, until, _ in pf.FACTS:
        if until and fact in pf.active_facts(date.fromisoformat(until) + timedelta(days=1)):
            out.append(f"  [시한 만료] {until} 이 지났는데 남아 있습니다: {fact[:30]}")
    stale = as_of + timedelta(days=pf.MAX_AGE_DAYS + 1)
    if pf.active_facts(stale) or pf.background_block(stale):
        out.append("  [낡은 메모] 기준일이 오래됐는데 프롬프트에 들어갑니다")
    if "영상 밖 정보" not in pf.background_block(as_of):
        out.append("  [안내] '영상 밖 정보' 표시가 빠졌습니다")
    return out


def check_background_numbers_allowed() -> list[str]:
    """자막 없는 리포트의 환각 수치 검사가 '현재 제도 메모' 수치는 근거로 인정해야 한다
    (안 그러면 메모를 쓴 정상 리포트가 '입력에 없는 수치'로 기각된다)."""
    import generate_report as g
    import policy_facts as pf
    out = []
    saved = pf.active_facts
    try:
        pf.active_facts = lambda today=None, as_of=None: ["대미 관세는 합계 12.5%가 기준이다."]
        data = {"battery_implication": "현재 제도로는 합계 12.5% 관세가 붙습니다", "title": "t"}
        if g.unsupported_numbers(data, {"title": "x", "description": ""}, "자막 없음"):
            out.append("  [메모 수치] 현재 제도 메모의 12.5% 를 환각으로 잡았습니다")
        data["battery_implication"] = "관세가 37.5% 로 오릅니다"
        if "37.5" not in g.unsupported_numbers(data, {"title": "x", "description": ""}, "자막 없음"):
            out.append("  [진짜 환각] 메모에도 입력에도 없는 37.5% 를 놓쳤습니다")
    finally:
        pf.active_facts = saved
    return out


def check_analysis_prompt() -> list[str]:
    """분석 원칙·구조 스펙이 두 프롬프트(배터리·일반)와 영상 직접 분석 경로에 모두 실려야 한다."""
    import inspect
    import generate_report as g
    out = []
    if g.ANALYSIS_RULES not in g.SYSTEM_PROMPT or g.ANALYSIS_RULES not in g.SYSTEM_PROMPT_GENERAL:
        out.append("  [분석 원칙] 시스템 프롬프트에 빠졌습니다")
    for name, spec in (("배터리", g.JSON_SPEC), ("일반", g.JSON_SPEC_GENERAL)):
        for key in ('"implication"', '"chain"', '"counterpoint"', '"watch"', '"battery_implication"'):
            if key not in spec:
                out.append(f"  [{name} 스펙] {key} 가 없습니다")
    if "industry_implication 에는" in g.SYSTEM_PROMPT_GENERAL:
        out.append("  [일반 프롬프트] 없는 키 이름(industry_implication)을 지시하고 있습니다")
    for fn in (g.analyze, g.analyze_video_direct):
        if "_background(scope" not in inspect.getsource(fn):
            out.append(f"  [{fn.__name__}] 현재 제도 메모를 붙이지 않습니다")
    if '"av": ANALYSIS_VERSION' not in inspect.getsource(g.process_video):
        out.append("  [메타] 리포트에 분석 버전(av)을 남기지 않습니다")
    return out


def check_eval_heuristic() -> list[str]:
    """규칙 채점이 일반론과 구조 있는 분석을 실제로 가르는지(점수가 뒤집히면 지표가 무의미하다)."""
    import eval_analysis as ev
    out = []
    flat = ev.score_text("배터리 산업도 영향을 받을 수 있는데요. 차분히 지켜봐야 할 때입니다.")
    deep = ev.score_text("금리가 내리면 할부 부담이 줄어 전기차 수요가 늘고, 셀 가동률과 양극재 판매로 이어집니다. "
                         "다만 보조금이 끝난 미국은 예외일 수 있죠. 연결 고리 금리 인하 → 전기차 수요 → 셀 "
                         "다음에 확인할 것 12월 전기차 판매 실적", has_table=True)
    if not (deep["depth"] >= 4 > flat["depth"]):
        out.append(f"  [규칙 채점] 깊이 점수가 구분하지 못합니다 — 일반론 {flat['depth']} · 분석 {deep['depth']}")
    if flat["generic"] < 1:
        out.append("  [일반론 탐지] '차분히 지켜봐야' 를 세지 못했습니다")
    return out


def check_generic_tail_trim() -> list[str]:
    """'다음에 확인할 것' 표가 있을 때만, 본문 끝의 '지켜봐야' 일반론 한 문장을 뗀다(2026-12-07 A/B)."""
    import generate_report as g
    out = []
    body = ("금리가 내리면 할부 부담이 줄어 전기차 수요가 늘 수 있죠. 다만 연결은 약한 편입니다. "
            "결국 금리 인하 속도를 차분히 지켜봐야 합니다.")
    if g.trim_generic_tail(body, True).endswith("지켜봐야 합니다."):
        out.append("  [일반론 꼬리] 표가 있는데도 '지켜봐야' 문장이 남았습니다")
    if g.trim_generic_tail(body, False) != body:
        out.append("  [표 없음] 확인할 것 표가 없는데 문장을 뗐습니다(정보 손실)")
    short = "연결은 약합니다. 데이터센터 투자를 지켜볼 지점입니다."
    if g.trim_generic_tail(short, True) != short:
        out.append("  [짧은 본문] 두 문장짜리 본문에서 문장을 뗐습니다")
    keep = "금리가 내리면 전기차 수요가 늘 수 있죠. 다만 연결은 약합니다. 셀 업체 가동률이 먼저 오를 겁니다."
    if g.trim_generic_tail(keep, True) != keep:
        out.append("  [결론 문장] 일반론이 아닌 마지막 문장을 뗐습니다")
    # 2026-12-07 첫 운영분에서 빠져나간 변형들
    for tail in ("당장은 무리한 투자보다는 차분한 관찰이 필요한 시점이죠.",
                 "방향성이 뚜렷해질 때까지는 신중한 접근이 필요합니다."):
        b = "금리가 내리면 전기차 수요가 늘 수 있죠. 다만 연결은 약합니다. " + tail
        if g.trim_generic_tail(b, True) != b[: -len(tail) - 1]:
            out.append(f"  [일반론 꼬리 변형] '{tail[-14:]}' 이 남았습니다")
    return out


def check_chain_reaches_battery() -> list[str]:
    """배터리 리포트의 연결 고리에 배터리 낱말이 하나도 없으면 고리를 비운다(2026-12-07 첫 운영분).
    산업 전반 요약(scope=general)은 배터리에 닿을 필요가 없으니 건드리지 않는다."""
    import generate_report as g
    out = []
    off = {"chain": ["AI 발전", "보안 취약점 부각", "보안 장비 교체 수요"], "segments": ["장비"],
           "direction": "중립", "counterpoint": "규제가 완화되면 반대일 수 있습니다.",
           "watch": [{"what": "12월 FOMC", "why": "금리 경로"}]}
    on = dict(off, chain=["금리 인하", "할부 부담 감소", "전기차 수요 회복"])
    d = g.normalize_fields({"battery_implication": "", "implication": dict(off), "_scope": "battery"})
    if d["implication"].get("chain"):
        out.append("  [배터리에 닿지 않는 고리] 비우지 않고 표에 실었습니다")
    if not d["implication"].get("watch"):
        out.append("  [고리만 비워야 함] 확인할 것까지 지웠습니다")
    d = g.normalize_fields({"battery_implication": "", "implication": dict(on), "_scope": "battery"})
    if len(d["implication"].get("chain", [])) != 3:
        out.append("  [배터리에 닿는 고리] 멀쩡한 고리를 지웠습니다")
    d = g.normalize_fields({"battery_implication": "", "implication": dict(off), "_scope": "general"})
    if len(d["implication"].get("chain", [])) != 3:
        out.append("  [산업 전반 요약] 배터리 기준으로 고리를 지웠습니다")
    bare = dict(off, counterpoint="", watch=[])
    d = g.normalize_fields({"battery_implication": "", "implication": bare, "_scope": "battery"})
    if d["implication"]:
        out.append("  [고리를 비우면 남는 게 없음] 빈 표가 남습니다")
    return out


# ── 투자 거장 토론 탭(2026-12-07) ────────────────────────────────────────────
def _inv_row(t: str, **kw) -> dict:
    base = {"t": t, "code": t, "name": f"종목{t}", "mkt": "KR", "sector": "Industrials"}
    keys = ("per", "pbr", "roe", "debt", "opm", "rev_g", "eps_g", "div", "fcf_y", "ev_ebitda", "beta",
            "chg52", "vs50", "vs200", "off_hi", "off_lo")
    base.update({k: None for k in keys})
    base.update(kw)
    return base


def check_investor_screens() -> list[str]:
    """거장별 기준 숫자 — 경계값을 넘나드는 종목으로 통과·탈락을 고정한다."""
    import re
    import investor_rules as R
    out = []
    ctx = {"median_per": 20.0}
    g = [_inv_row("A", per=8, pbr=0.8, debt=50), _inv_row("B", per=20, pbr=0.8, debt=50),
         _inv_row("C", per=14, pbr=1.6, debt=50), _inv_row("D", per=12, pbr=1.4, debt=120)]
    if [p["t"] for p in R.s_graham(g, ctx)] != ["A"]:
        out.append(f"  [그레이엄] PER 15·PBR 1.5·부채 100% 기준이 틀립니다: {[p['t'] for p in R.s_graham(g, ctx)]}")
    ly = [_inv_row("L1", per=20, eps_g=80, debt=30), _inv_row("L2", per=20, eps_g=15, debt=30),
          _inv_row("L3", per=5, eps_g=400, debt=30)]
    got = R.s_lynch(ly, ctx)
    if [p["t"] for p in got] != ["L1"] or "PEG 0.40" not in got[0]["why"][0]:
        out.append(f"  [린치] 성장률 50% 상한 PEG·100% 넘는 급증주 제외가 틀립니다: {[p['t'] for p in got]}")
    elif "50%까지만" not in got[0]["reason"]:
        out.append("  [린치] 성장률을 50% 로 묶어 계산했다는 설명이 이유 문장에 없습니다(독자 계산과 어긋남)")
    kl = [_inv_row("K1", pbr=0.6, debt=80, fcf_y=8, net_cash=True), _inv_row("K2", pbr=0.6, debt=80, fcf_y=8),
          _inv_row("K3", pbr=0.6, debt=30, fcf_y=-1), _inv_row("K4", pbr=0.6, debt=30, fcf_y=5, ev_ebitda=12)]
    if [p["t"] for p in R.s_klarman(kl, ctx)] != ["K1"]:
        out.append(f"  [클라만] 순현금/부채·FCF·EV/EBITDA 기준이 틀립니다: {[p['t'] for p in R.s_klarman(kl, ctx)]}")
    tp = [_inv_row("T1", per=10, off_lo=5, roe=8), _inv_row("T2", per=13, off_lo=5, roe=8),
          _inv_row("T3", per=10, off_lo=40, roe=8)]
    if [p["t"] for p in R.s_templeton(tp, ctx)] != ["T1"]:
        out.append("  [템플턴] 시장 중앙값의 60%·52주 저점 20% 이내 기준이 틀립니다")
    so = [_inv_row("S1", chg52=80, vs50=5, vs200=20, off_hi=-3, per=90), _inv_row("S2", chg52=80, vs50=-1, vs200=20, off_hi=-3)]
    got = R.s_soros(so, ctx)
    if [p["t"] for p in got] != ["S1"] or got[0]["tag"] != "거품 경계":
        out.append("  [소로스] 추세 조건이나 '거품 경계' 표시가 틀립니다")
    if R.s_templeton(tp, {}) != []:
        out.append("  [템플턴] 시장 중앙값이 없으면 고르지 말아야 합니다")
    rows = [_inv_row(f"Q{i}", chg52=i * 10, vs200=i, per=10 + i, roe=5 + i, beta=1.0) for i in range(8)]
    sim = R.s_simons(rows, ctx)
    if not sim or sim[0]["t"] != "Q7":
        out.append(f"  [사이먼스] 요인 합산 1위가 틀립니다: {[p['t'] for p in sim]}")
    ids = [p["id"] for p in R.INVESTORS]
    if len(ids) != 13 or set(R.SCREENS) | {"dalio", "bogle"} != set(ids):
        out.append("  [명단] 거장 13명과 선별 규칙이 맞지 않습니다")
    # 성향 표시와 '왜 골랐나' — 거장마다 있어야 하고, 이유 문장은 그 종목의 숫자를 그대로 쓴다(2026-12-08)
    if set(R.STYLES) != set(ids):
        out.append("  [성향] 성향 문구가 없는 거장이 있습니다")
    gp = R.s_graham(g, ctx)
    if not gp or not all(k in gp[0]["reason"] for k in ("PER 8.0배", "PBR 0.80배", "약 8년", "떨이")):
        out.append(f"  [왜 사나] 그레이엄 이유가 쉬운 말·지표를 쓰지 않습니다: {gp[0]['reason'] if gp else ''}")
    if not gp or "15배" not in gp[0].get("sell", "") or "지금 8.0배" not in gp[0].get("sell", ""):
        out.append("  [이럴 때 판다] 그레이엄 매도 신호가 기준(15배)과 지금 값을 함께 보여 주지 않습니다")
    full = _inv_row("F", per=12.0, pbr=1.1, roe=22.0, debt=40.0, opm=25.0, rev_g=18.0, eps_g=30.0, fcf_y=6.0,
                    ev_ebitda=6.0, beta=0.9, chg52=40.0, vs50=4.0, vs200=12.0, off_hi=-30.0, off_lo=8.0, net_cash=True)
    for pid in R.SCREENS:
        for kind, text in (("왜 사나", R.reason(pid, full, {"median_per": 20.0}, 1.23, "")),
                           ("이럴 때 판다", R.sell(pid, full, {"median_per": 20.0}, ""))):
            # 줄표(' — ')는 문장 부호로 쓴다. 값이 빠지면 fp·fx 가 '—' 를 붙여 내놓는다(예: '(지금 —)')
            if len(text) < 30 or "None" in text or re.search(r"\S—|—\S", text):
                out.append(f"  [{kind}] {pid} 문장이 비었거나 값이 빠졌습니다: {text[:60]}")
    if set(R.ROLE_REASON) != {role for role, *_ in R.ALL_WEATHER} or not R.BOGLE_REASON:
        out.append("  [왜 사나] 달리오 배분 몫·보글 설명이 빠졌습니다")
    if not (R.DALIO_SELL and R.BOGLE_SELL):
        out.append("  [이럴 때 판다] 달리오·보글 매도 원칙이 빠졌습니다")
    # 그 가치관을 갖게 된 계기 · 성향 쉬운 설명 · 숫자 읽는 법(2026-12-08)
    for p in R.INVESTORS:
        if len(p.get("origin", "")) < 60:
            out.append(f"  [계기] {p['name']} 의 '이렇게 생각하게 된 계기'가 없습니다")
    covered = {w for st in R.STYLE_ELI5 for w in st["who"]}
    if covered != set(ids):
        out.append(f"  [성향 설명] 쉬운 설명에 없는 거장: {sorted(set(ids) - covered)}")
    if {"PER", "PBR", "ROE", "부채비율"} - {n for n, _ in R.METRIC_ELI5}:
        out.append("  [숫자 읽는 법] PER·PBR·ROE·부채비율 설명이 빠졌습니다")
    return out


def check_investor_rows() -> list[str]:
    """야후 값 → 지표: 한국은 PBR=시총/지배지분, PER=PBR/ROE, 부채비율=총부채/총자본. 이상값은 버린다."""
    import investors as I
    out = []
    info = {"currentPrice": 100.0, "returnOnEquity": 0.2, "operatingMargins": 0.3, "52WeekChange": 0.5,
            "twoHundredDayAverage": 80.0, "fiftyTwoWeekHigh": 125.0, "trailingAnnualDividendRate": 40.0,
            "enterpriseToEbitda": 500.0, "freeCashflow": 50.0, "totalCash": 10.0, "totalDebt": 5.0}
    bs = {"equity": 400.0, "total_equity": 500.0, "liab": 250.0}
    r = I.build_row({"t": "X.KS", "code": "X", "name": "x", "mkt": "KR", "mcap": 1000.0}, info, bs)
    checks = {"pbr": 2.5, "per": 12.5, "debt": 50.0, "roe": 20.0, "opm": 30.0, "chg52": 50.0,
              "vs200": 25.0, "off_hi": -20.0, "fcf_y": 5.0}
    for k, want in checks.items():
        if r.get(k) is None or abs(r[k] - want) > 1e-6:
            out.append(f"  [한국 {k}] {r.get(k)} (기대 {want})")
    if r["div"] is not None:
        out.append("  [배당] 40% 같은 비정상 배당수익률은 버려야 합니다")
    if r["ev_ebitda"] is not None:
        out.append("  [EV/EBITDA] 범위 밖(500배) 값은 버려야 합니다")
    if not r["net_cash"]:
        out.append("  [순현금] 현금 > 차입금인데 순현금으로 보지 않았습니다")
    us = I.build_row({"t": "Y", "code": "Y", "name": "y", "mkt": "US"},
                     dict(info, trailingPE=33.0, marketCap=1000.0), bs)
    if us["per"] != 33.0:
        out.append("  [미국 PER] 야후 trailingPE 를 써야 합니다")
    # 2026-12-07 15:30 KST(06:30 UTC) 시세 → 한국 날짜 12-07, 2026-12-07 16:00 EST(21:00 UTC) → 미국 날짜 12-07
    kr_t = I.build_row({"t": "X.KS", "code": "X", "name": "x", "mkt": "KR", "mcap": 1000.0},
                       dict(info, regularMarketTime=1796625000), bs)
    us_t = I.build_row({"t": "Y", "code": "Y", "name": "y", "mkt": "US"},
                       dict(info, trailingPE=33.0, marketCap=1000.0, regularMarketTime=1796680800), bs)
    if kr_t.get("px_date") != "2026-12-07" or us_t.get("px_date") != "2026-12-07":
        out.append(f"  [가격 날짜] 거래소 시간대로 날짜를 읽지 않습니다: {kr_t.get('px_date')} / {us_t.get('px_date')}")
    if kr_t.get("px_live") or us_t.get("px_live"):
        out.append("  [장중] 장 마감 뒤 시세를 '장중'으로 봤습니다")
    # 2026-12-08 03:46 UTC = 12:46 KST — 장중에 받은 값은 '장중'으로(종가가 아니다)
    live = I.build_row({"t": "X.KS", "code": "X", "name": "x", "mkt": "KR", "mcap": 1000.0},
                       dict(info, regularMarketTime=1796701560), bs)
    import investor_rules as _R
    lab = I._price(_R.metrics_of(live), "2026-12-08")
    if not live.get("px_live") or "12:46 장중" not in lab or "종가" in lab:
        out.append(f"  [장중] 장중 시세를 종가로 표시합니다: {lab}")
    loss = I.build_row({"t": "Z.KS", "code": "Z", "name": "z", "mkt": "KR", "mcap": 1000.0},
                       dict(info, returnOnEquity=-0.1), bs)
    if loss["per"] is not None:
        out.append("  [적자 기업] PER 을 비워 둬야 합니다")
    # 2026-12-07 첫 실행의 이상값 — 기저효과·자본 잠식·업종 특성
    odd = I.build_row({"t": "W", "code": "W", "name": "w", "mkt": "US"},
                      dict(info, trailingPE=10.0, marketCap=1000.0, returnOnEquity=26.8, earningsGrowth=69.1,
                           revenueGrowth=0.2, freeCashflow=2790.0), bs)
    for k in ("roe", "eps_g", "fcf_y"):
        if odd[k] is not None:
            out.append(f"  [이상값 {k}] {odd[k]:,.0f} 를 그대로 썼습니다 — 비교에서 빼야 합니다")
    if odd["rev_g"] is None:
        out.append("  [정상값] 매출성장 20% 까지 지웠습니다")
    fin = I.build_row({"t": "F", "code": "F", "name": "f", "mkt": "KR", "mcap": 1000.0},
                      dict(info, sector="Financial Services"), bs)
    if fin["debt"] is not None or fin["fcf_y"] is not None or fin["net_cash"]:
        out.append("  [금융사] 부채비율·현금흐름·순현금을 다른 업종과 같이 쓰면 안 됩니다")
    co = I.consensus({"KR": {"graham": [{"t": "A", "name": "가", "code": "1"}], "buffett": [{"t": "A", "name": "가", "code": "1"}],
                             "lynch": [{"t": "A", "name": "가", "code": "1"}, {"t": "B", "name": "나", "code": "2"}]}})
    if [x["name"] for x in co["KR"]] != ["가"] or co["KR"][0]["camps"] != 2:
        out.append(f"  [함께 고른 종목] 세 명 이상·학파 수 계산이 틀립니다: {co}")
    return out


def check_investor_page_wiring() -> list[str]:
    """페이지 면책 문구·카드·네비게이션, 매일 워크플로·배포 연결."""
    from pathlib import Path
    import investors as I
    import investor_rules as R
    root = Path(__file__).resolve().parent.parent
    out = []
    empty = {"KR": [], "US": []}
    res = {"date": "2026-12-07", "generated_at": "t", "market": {}, "themes": empty,
           "picks": {"KR": {}, "US": {}}, "ctx": {"KR": {}, "US": {}},
           "etf": {"dalio": empty, "bogle": empty},
           "dive": {"date": "2026-12-07", "m": "KR", "t": "A", "code": "1", "name": "가", "by": "ai", "title": "쟁점", "lead": "이야기", "stances": [], "table": [],
                    "rounds": [{"q": "물음", "lines": [{"who": "buffett", "to": None, "text": "말"}, {"who": "graham", "to": "buffett", "text": "답"}]}]}}
    page = I.render_page(res)
    for need in ("투자 권유가 아닙니다", "가상 대화", "실제 인물의 발언이 아닙니다", "investors.css", 'href="../news/"',
                 'class="camp-legend"', 'class="style-pill"', "투자 성향, 쉽게 말하면", "숫자 읽는 법",
                 "이렇게 생각하게 된 계기", 'href="#styles-h"', "오늘의 한 종목"):
        if need not in page:
            out.append(f"  [페이지] '{need}' 가 없습니다")
    # 2026-12-08: ETF 4칸 표가 휴대폰에서 카드 밖으로 넘쳤다 — 목록으로 바꿨다. 표가 되살아나면 실패
    etf_res = dict(res, etf={"dalio": {"KR": [{"role": "주식", "weight": 30.0, "name": "KODEX 200", "code": "069500",
                                               "m1": 1.0, "y1": 2.0}], "US": []}, "bogle": empty})
    etf_page = I.render_page(etf_res)
    if 'class="etf-list"' not in etf_page or "<table" in etf_page or "경기가 좋아질 때" not in etf_page:
        out.append("  [ETF] 줄바꿈되는 목록(etf-list)과 몫별 설명이 아닙니다")
    lens = {"head": "평소 이익으로도 싸다", "tone": "good", "read": [{"t": "읽은 까닭", "s": "good", "k": "avg"}, {"t": "빚이 많다", "s": "bad", "k": "cr"}],
            "checks": [["적자 없는 해", "4/4년", True], ["유동비율", "94%", False]], "lines": [["사는 값", "9,000원"]], "chart": None, "tag": ""}
    pick = {"t": "A", "name": "가", "code": "1", "why": ["PER 8.0배"], "tag": "", "lens": lens, "since": "2026-12-07", "days": 1}
    pick_page = I.render_page(dict(res, picks={"KR": {"graham": [pick], "buffett": [pick], "munger": [pick]}, "US": {}},
                                   consensus={"KR": [{"t": "A", "name": "가", "code": "1",
                                                      "who": ["graham", "buffett", "munger"], "camps": 1}], "US": []}))
    if pick_page.count("평소 이익으로도 싸다") < 4 or "왜 함께 골랐나" not in pick_page:
        out.append("  [한 줄 결론] 거장 카드·함께 고른 종목에 그 회사만의 결론이 나오지 않습니다")
    for need in ("읽은 까닭", "걸리는 점", "4/4년", "9,000원", "새로 들어옴", "파는 때"):
        if need not in pick_page:
            out.append(f"  [거장 카드] '{need}' 가 없습니다")
    # 상장한 지 얼마 안 돼 여러 해 실적이 없는 회사 — 1년 숫자로만 봤다고 밝히고 이유를 적는다
    young = {k: v for k, v in pick.items() if k != "lens"} | {"reason": "싸서 고릅니다"}
    if not all(w in I.render_page(dict(res, picks={"KR": {"graham": [young]}, "US": {}})) for w in ("최근 1년 숫자로만 봤습니다", "싸서 고릅니다")):
        out.append("  [거장 카드] 여러 해 실적이 없는 종목이 1년 숫자로 본 것임을 밝히지 않습니다")
    for p in R.INVESTORS:
        if f'id="{p["id"]}"' not in page:
            out.append(f"  [페이지] {p['name']} 카드가 없습니다")
    for nav in ("site/news/index.html", "site/trade/index.html", "site/glossary/index.html"):
        if "../investors/" not in (root / nav).read_text(encoding="utf-8"):
            out.append(f"  [네비게이션] {nav} 에 투자 거장 탭 링크가 없습니다")
    wf = (root / ".github/workflows/investors.yml").read_text(encoding="utf-8")
    for need in ("group: site-data-writer", "cron:", "contents: write", "cache/fundamentals.json", "cache/history.json",
                 "git rebase -X theirs origin/main", "ref: main", "TEXT_BACKEND: gemini"):
        if need not in wf:
            out.append(f"  [워크플로] {need} 가 없습니다")
    pages_wf = (root / ".github/workflows/pages.yml").read_text(encoding="utf-8")
    if '"Investor debate"' not in pages_wf:
        out.append("  [배포] pages.yml 이 Investor debate 실행 뒤에 다시 배포하지 않습니다")
    # 2026-12-14: 투자 거장이 아카이브마다 깨어나 건너뛰는데, 그 실행이 배포를 또 걸어 아카이브의 배포를 취소했다
    if "github.event.workflow_run.head_sha != github.sha" not in pages_wf:
        out.append("  [배포] 새 커밋 없이 끝난 투자 거장 실행으로도 배포합니다 — 아카이브 배포가 취소됩니다")
    if pages_wf.split("jobs:", 1)[0].count("concurrency:"):
        out.append("  [배포] 동시성 그룹이 워크플로 단위입니다 — 건너뛸 실행이 진행 중인 배포를 취소합니다")
    # 실제 reports.json 모양({"reports": [...]})으로 리포트 언급 수를 셀 수 있어야 한다(첫 실행이 여기서 멈췄다)
    import datetime as _dt
    try:
        buzz = I.report_buzz(_dt.date(2026, 12, 7), {"배터리": ["배터리", "이차전지"]})
        if not isinstance(buzz.get("배터리"), int):
            out.append(f"  [리포트 언급 수] 숫자가 아닙니다: {buzz}")
    except Exception as exc:  # noqa: BLE001
        out.append(f"  [리포트 언급 수] reports.json 을 읽다 죽습니다 — {type(exc).__name__}: {exc}")
    if I.US_TICKER_FIX.get("BRKB") != "BRK-B":
        out.append("  [미국 티커] 버크셔(BRKB)를 야후 표기 BRK-B 로 바꾸지 않습니다")
    return out


def check_investor_metrics() -> list[str]:
    """모든 픽에 같은 지표 칸 + 현재가(2026-12-08 사용자 요청 — '어떤 건 PBR, 어떤 건 PEG' 가 아니라 전부)."""
    import investors as I
    import investor_rules as R
    out = []
    full = _inv_row("A", per=20.0, pbr=1.2, roe=22.0, debt=40.0, opm=25.0, rev_g=18.0, eps_g=80.0, div=2.0,
                    fcf_y=6.0, ev_ebitda=6.0, beta=0.9, chg52=40.0, vs50=4.0, vs200=12.0, off_hi=-12.4, off_lo=8.0,
                    net_cash=True, price=98700.0)
    if R.peg(full) is None or abs(R.peg(full) - 0.4) > 1e-9:
        out.append(f"  [PEG] 성장률을 50% 로 묶어 계산해야 합니다(20 ÷ 50 = 0.40): {R.peg(full)}")
    if R.peg(dict(full, eps_g=-5.0)) is not None or R.peg(dict(full, per=None)) is not None:
        out.append("  [PEG] 역성장·PER 없음이면 비워야 합니다")
    pk = R.s_fisher([full], {})
    m = pk[0].get("m", {}) if pk else {}
    missing = [k for k, _, _ in R.METRICS if k not in m] + [k for k in ("price", "mkt") if k not in m]
    if not pk or missing:
        out.append(f"  [지표 칸] 픽에 빠진 지표: {missing}")
    cases = [(R.metric_text(0.8, "x2"), "0.80배"), (R.metric_text(-12.4, "ps0"), "-12%"), (R.metric_text(None, "p"), "—"),
             (R.metric_text(0.4, "r"), "0.40"), (R.price_text(98700.0, "KR"), "98,700원"),
             (R.price_text(181.234, "US"), "$181.23"), (R.price_text(None, "US"), "—")]
    for got, want in cases:
        if got != want:
            out.append(f"  [표기] {got!r} (기대 {want!r})")
    import masters_page as MP
    page = {"date": "2026-12-08", "market": {"코스피": {"date": "2026-12-08"}}, "picks": {"KR": {"fisher": pk}, "US": {}}, "etf": {"dalio": {"KR": [], "US": []}, "bogle": {"KR": [], "US": []}}}
    html = MP.pick_item(pk[0], "fisher", page, I._card_parts(page), True) if pk else ""
    for need in ("98,700원", "PEG", "0.40", "배당수익률", "FCF 수익률", "200일선 대비"):
        if need not in html:
            out.append(f"  [픽 칸] '{need}' 가 없습니다")
    for _, label, _ in R.METRICS:
        if f"<dt>{label}</dt>" not in html:
            out.append(f"  [픽 칸] 지표 '{label}' 칸이 없습니다")
    if html.count('class="mc key"') != len(R.KEY_METRICS["fisher"]):
        out.append("  [픽 칸] 그 거장이 보는 칸(굵게)이 맞지 않습니다")
    if set(R.KEY_METRICS) != set(R.SCREENS):
        out.append("  [굵은 칸] 선별 규칙이 있는 거장마다 '보는 칸'이 있어야 합니다")
    co = I.consensus({"US": {w: [dict(pk[0], t="A")] for w in ("buffett", "munger", "fisher")}})
    if not co["US"] or not co["US"][0].get("m"):
        out.append("  [함께 고른 종목] 지표(m)를 넘기지 않습니다")
    else:
        ch = I.render_consensus(co, {}, {"market": {"S&P500": {"date": "2026-12-07"}}})
        if "현재가" not in ch or "PEG 0.40" not in ch:
            out.append("  [함께 고른 종목] 현재가·PEG 가 나오지 않습니다")
    return out


def check_stock_issue_rules() -> list[str]:
    """사회적 이슈 — 낱말 판정, 회사 이름 알아보기, 모델 판정 거르기, 거장별 보류·주의(2026-12-08 사용자 요청)."""
    import stock_issues as S
    import investor_rules as R
    out = []
    want = {
        "Nvidia receives DOJ subpoena over chip exports": ("법률·규제", "high"),
        "Senators press Nvidia on China smuggling": ("지정학", "high"),
        "엔비디아 CEO 교체설": ("지배구조", "mid"),
        "삼성전자 노조 파업 돌입": ("안전·환경·노동", "mid"),
        "삼성전자 노조 출범": ("안전·환경·노동", "low"),
        "OO 회장 횡령 혐의 기소": ("지배구조", "high"),
        "EU antitrust probe into Microsoft": ("법률·규제", "mid"),
    }
    for title, exp in want.items():
        got = S.rule_issue(title)
        if not got or (got["cat"], got["sev"]) != exp:
            out.append(f"  [낱말 판정] {title!r} → {got} (기대 {exp})")
    for title in ("Nvidia strikes deal with OpenAI", "삼성전자 특허소송 승소", "Micron wins patent lawsuit appeal",
                  "Micron probe card supplier", "Apple hearing aid feature", "Nvidia shares fall as death cross forms",
                  "삼성전자 목표가 상향"):
        if S.rule_issue(title):
            out.append(f"  [낱말 판정] 이슈가 아닌데 잡았습니다: {title!r} → {S.rule_issue(title)}")
    for name, text, exp in (("GS", "GS건설 현장 사고", False), ("GS", "GS의 지배구조", True), ("SK", "SKT 해킹", False),
                            ("SK", "SK이노베이션 소송", False), ("효성", "효성이 소송 당해", True),
                            ("Nvidia", "Nvidia's DOJ subpoena", True)):
        if S.mentions(name, text) != exp:
            out.append(f"  [이름] {name!r} in {text!r} → {not exp} (기대 {exp})")
    if not S.about("NVDA", "Nvidia", "US", "Why $NVDA fell") or S.about("MU", "Micron Technology", "US", "MU stock"):
        out.append("  [이름] 미국 티커는 3글자 이상·대문자 그대로일 때만 알아봐야 합니다")
    cands = {"NVDA": [{"title": "Nvidia receives DOJ subpoena in 2026", "kind": "news", "source": "R", "date": "2026-12-02",
                       "url": "https://x"},
                      {"title": "Senators press Nvidia", "kind": "news", "source": "B", "date": "2026-12-01", "url": "https://y"}]}
    raw = {"NVDA": [{"i": 1, "cat": "법률·규제", "sev": "high", "text": "미 법무부 소환장(2026)"},
                    {"i": 1, "cat": "법률·규제", "sev": "high", "text": "중복 번호"},              # 같은 근거 두 번
                    {"i": 2, "cat": "법률·규제", "sev": "mid", "text": "상원 30명 압박"},          # 제목에 없는 숫자
                    {"i": 3, "cat": "법률·규제", "sev": "mid", "text": "없는 번호"},
                    {"i": 2, "cat": "기타", "sev": "mid", "text": "모르는 분야"}],
           "ZZZ": [{"i": 1, "cat": "회계", "sev": "high", "text": "모르는 티커"}]}
    got = S.validate(raw, cands)
    # 피해자·무관(그 회사가 발표·분석한 쪽)이면 그 회사의 이슈가 아니다 — 2026-12-08 첫 실행의 Okta 오판
    party = S.validate({"NVDA": [{"i": 2, "party": "무관", "cat": "법률·규제", "sev": "mid", "text": "상원 압박"}]}, cands)
    if party.get("NVDA"):
        out.append("  [당사자] 그 회사가 당사자가 아닌 판정을 남겼습니다")
    for t, exp in (("Robbins LLP Urges LEN Shareholders Who Lost Money Investing in Lennar to Contact the Firm", True),
                   ("ROSEN, A TOP RANKED LAW FIRM, Encourages Nvidia Investors to Secure Counsel", True),
                   ("Lennar sued by homeowners over defects", False), ("Nvidia receives DOJ subpoena", False)):
        if S.is_noise(t) != exp:
            out.append(f"  [로펌 광고] {t[:50]!r} → {not exp} (기대 {exp})")
    if [x["text"] for x in got.get("NVDA", [])] != ["미 법무부 소환장(2026)"] or "ZZZ" in got:
        out.append(f"  [모델 판정 거르기] {got}")
    elif got["NVDA"][0].get("url") != "https://x":
        out.append("  [모델 판정 거르기] 근거 제목의 출처·링크를 붙이지 않습니다")
    legal = [{"cat": "법률·규제", "sev": "high", "text": "소환장"}]
    acct = [{"cat": "회계", "sev": "high", "text": "회계 부정"}]
    gov_mid = [{"cat": "지배구조", "sev": "mid", "text": "경영진 논란"}]
    exp_act = [("buffett", legal, "hold"), ("munger", legal, "hold"), ("graham", legal, "hold"),
               ("simons", legal, "watch"), ("soros", legal, "watch"), ("klarman", legal, "watch"),
               ("klarman", acct, "hold"), ("fisher", gov_mid, "hold"), ("buffett", gov_mid, "watch"),
               ("simons", [{"cat": "제품·소비자", "sev": "low", "text": "장애"}], "note")]
    for pid, iss, act in exp_act:
        v = R.issue_view(pid, iss)
        if not v or v["act"] != act or not v["text"]:
            out.append(f"  [거장별 이슈] {pid} {iss[0]['cat']}·{iss[0]['sev']} → {v and v['act']} (기대 {act})")
    if set(R.ISSUE_RULES) != set(R.SCREENS):
        out.append("  [거장별 이슈] 선별 규칙이 있는 거장마다 이슈 원칙이 있어야 합니다")
    cs = {"buffett": [{"t": t, "name": t, "code": t} for t in ("A", "B", "C", "D", "E")]}
    picks, holds = R.apply_issues(cs, {"A": legal, "E": legal})
    if [x["t"] for x in picks["buffett"]] != ["B", "C", "D"] or [x["t"] for x in holds["buffett"]] != ["A"]:
        out.append(f"  [보류 채우기] 픽 {[x['t'] for x in picks['buffett']]} · 보류 {[x['t'] for x in holds['buffett']]} "
                   "(기대 B·C·D / A — 원래 뽑히지 않았을 E 는 보류 목록에 넣지 않는다)")
    need = R.pending({"US": cs}, {"A": legal})
    if set(need) != {"B", "C", "D"}:
        out.append(f"  [다시 점검] 보류로 빈 자리의 다음 후보를 점검하지 않습니다: {sorted(need)}")
    # 뉴스 요청이 모두 실패한 날은 '위험 기사 없음'이 아니라 '점검 못 함'이어야 한다
    import datetime as _dt
    import os as _os
    saved = (S._gnews, S.time.sleep, _os.environ.get("INV_NO_LLM"), _os.environ.get("INV_NO_NEWS"))

    def _boom(q, lang):
        raise RuntimeError("blocked")
    try:
        S._gnews, S.time.sleep = _boom, (lambda _s: None)
        _os.environ["INV_NO_LLM"] = "1"
        _os.environ.pop("INV_NO_NEWS", None)
        _, st = S.scan({"NVDA": ("Nvidia", "US")}, _dt.date(2026, 12, 8))
        if st.get("mode") != "error":
            out.append(f"  [뉴스 실패] 요청이 모두 실패했는데 점검 방식이 {st.get('mode')} 입니다(기대 error)")
    finally:
        S._gnews, S.time.sleep = saved[0], saved[1]
        for k, v in (("INV_NO_LLM", saved[2]), ("INV_NO_NEWS", saved[3])):
            if v is None:
                _os.environ.pop(k, None)
            else:
                _os.environ[k] = v
    import investors as I
    if "javascript:" in I._sources([{"url": "javascript:alert(1)", "text": "x", "sev": "high", "cat": "회계"}]):
        out.append("  [링크] 피드가 준 http(s)·내부 링크가 아닌 주소를 그대로 걸었습니다")
    return out


def check_investor_issue_page() -> list[str]:
    """이슈가 있으면 픽 아래 '사회적 이슈'·거장의 판단, 카드의 '이슈로 보류한 종목', 이슈 점검 칸이 나와야 한다."""
    import investors as I
    out = []
    empty = {"KR": [], "US": []}
    iss = [{"cat": "법률·규제", "sev": "high", "text": "미 법무부 소환장", "title": "Nvidia receives DOJ subpoena",
            "url": "https://example.com/a", "source": "Reuters", "date": "2026-12-02", "kind": "news"}]
    m = {"price": 181.23, "mkt": "US", "per": 40.0}
    keep = {"t": "NVDA", "name": "Nvidia", "code": "NVDA", "why": [], "tag": "", "reason": "", "sell": "", "m": m,
            "view": {"act": "watch", "text": "모델은 뉴스를 읽지 않습니다.", "top": iss[0]}}
    held = dict(keep, view={"act": "hold", "text": "신뢰가 먼저입니다.", "top": iss[0]})
    res = {"date": "2026-12-08", "generated_at": "t", "market": {"S&P500": {"date": "2026-12-07"}}, "themes": empty,
           "picks": {"KR": {}, "US": {"simons": [keep]}}, "holds": {"KR": {}, "US": {"buffett": [held]}},
           "issues": {"NVDA": iss}, "issue_stat": {"mode": "ai", "scanned": 40},
           "ctx": {"KR": {}, "US": {}}, "etf": {"dalio": empty, "bogle": empty},
           }
    page = I.render_page(res)
    for need in ("사회적 이슈 점검", "이슈로 보류한 종목", "신뢰가 먼저입니다.", "사이먼스의 판단 — 주의", "미 법무부 소환장",
                 "원문: Nvidia receives DOJ subpoena", 'rel="noopener"', "보류 — 버핏", "그대로 담음 — 사이먼스",
                 "$181.23", "12/7 종가", "AI가 제목을 읽고 판정"):
        if need not in page:
            out.append(f"  [이슈 페이지] '{need}' 가 없습니다")
    # 같은 종목을 보류해도 거장마다 자기 원칙에 걸린 이슈를 든다(버핏 지배구조 · 멍거 지정학 · 피셔 회계)
    import investor_rules as R
    nv = [{"cat": "지배구조", "sev": "high", "text": "g"}, {"cat": "지정학", "sev": "high", "text": "j"},
          {"cat": "회계", "sev": "high", "text": "a"}]
    tops = {p: R.issue_view(p, nv)["top"]["text"] for p in ("buffett", "munger", "fisher")}
    if tops != {"buffett": "g", "munger": "j", "fisher": "a"}:
        out.append(f"  [보류 이유] 거장마다 자기 원칙의 이슈를 들지 않습니다: {tops}")
    # 사업장 사고·리콜은 '주의' — 보류는 법·지배구조·회계·지정학만(2026-12-08: 사망 사고로 SK하이닉스 보류)
    for p in R.ISSUE_RULES:
        v = R.issue_view(p, [{"cat": "안전·환경·노동", "sev": "high", "text": "사고"}])
        if v and v["act"] == "hold":
            out.append(f"  [보류 범위] {p} 가 사업장 사고로 보류합니다 — 주의로 남겨야 합니다")
    import stock_issues as S
    if S.cap_sev("high", "Palo Alto Networks sued by VP who alleges firing over fraud complaints") != "mid":
        out.append("  [심각도] 직원 한 사람의 해고 소송을 '높음'으로 둡니다")
    # 주주 '사기 혐의' 소송은 법률·규제·중간 / 재무보고 결함(10-Q 연기)은 회계·높음 그대로
    pan = {"PANW": [{"title": "Palo Alto Networks (PANW) Hit With Fraud Lawsuit After $4.5 Billion AI Deal",
                     "kind": "news", "source": "Y", "date": "2026-11-26", "url": "https://p"}],
           "NVDA": [{"title": "엔비디아, 분기보고서 제출 연기…'재무보고에 중대한 결함'", "kind": "news", "source": "H",
                     "date": "2026-12-06", "url": "https://n"}]}
    got2 = S.validate({"PANW": [{"i": 1, "party": "당사자", "cat": "회계", "sev": "high", "text": "회계 부정 관련 소송 피소"}],
                       "NVDA": [{"i": 1, "party": "당사자", "cat": "회계", "sev": "high", "text": "분기보고서 제출 연기"}]}, pan)
    p0, n0 = got2["PANW"][0], got2["NVDA"][0]
    if (p0["cat"], p0["sev"], p0["text"]) != ("법률·규제", "mid", "사기 혐의 관련 소송 피소"):
        out.append(f"  [분야·심각도] 주주 사기 혐의 소송을 바로잡지 않았습니다: {p0['cat']}·{p0['sev']}·{p0['text']}")
    if (n0["cat"], n0["sev"]) != ("회계", "high"):
        out.append(f"  [분야·심각도] 재무보고 결함까지 낮췄습니다: {n0['cat']}·{n0['sev']}")
    if S.cap_sev("high", "SEC charges Acme with securities fraud in class action probe") != "high":
        out.append("  [심각도] 수사기관(SEC) 조치가 든 소송까지 낮췄습니다")
    for t in ("Palo Alto Networks Accused by Ex-Manager of Accounting Fraud",
              "Nvidia Board Sued by Investor for Rehiring Huang After Affairs"):
        if S.cap_sev("high", t) != "mid":
            out.append(f"  [심각도] 한 사람(전 직원·투자자)의 주장을 '높음'으로 둡니다: {t[:50]}")
    # 그 회사가 위협을 분석·발표한 쪽이면 이슈가 아니다(Okta) — 그 회사가 당한 일은 그대로 이슈
    if not S.reporter("OKTA", "Okta, Inc.", "US", "Okta Links ShinyHunters-Associated Vishing Group to New INCEPTION Data Leak Site"):
        out.append("  [당사자] 보안 회사의 위협 분석 발표를 이슈로 잡습니다")
    for t in ("Okta hit by data breach affecting customers", "Hackers breach Okta support system"):
        if S.reporter("OKTA", "Okta, Inc.", "US", t):
            out.append(f"  [당사자] 그 회사가 당한 일을 '발표한 쪽'으로 봤습니다: {t}")
    nm = S.validate({"NVDA": [{"i": 1, "party": "당사자", "cat": "회계", "sev": "high", "text": "황인훈 관련 보고서 연기"}]},
                    {"NVDA": [{"title": "엔비디아, 분기보고서 제출 연기", "kind": "news", "source": "H", "date": "2026-12-06"}]})
    if "젠슨 황" not in nm["NVDA"][0]["text"]:
        out.append("  [이름] 인물 이름을 한국 언론 표기로 바꾸지 않습니다(황인훈 → 젠슨 황)")
    if R.issue_view("fisher", [{"cat": "회계", "sev": "mid", "text": "전 직원 주장"}])["act"] != "watch":
        out.append("  [거장별 이슈] 피셔가 회계 '주장'(중간)만으로 보류합니다 — 중간 보류는 지배구조만")
    # 야후 코스피가 국내 ETF 보다 늦으면 KRX 지수로 바꾼다
    import datetime as _dt2

    class _Ser:
        def __init__(self, vals, days):
            self.iloc, self.index = vals, [_dt2.datetime(2026, 12, d) for d in days]

        def dropna(self):
            return self

        def __len__(self):
            return len(self.iloc)
    calls = []

    def _reader(code, start):
        calls.append(code)
        return {"Close": _Ser([100.0, 95.0, 96.9], [3, 4, 7])}
    mk = I.kr_index_fallback({"코스피": {"date": "2026-12-04", "d1": -5.0}, "S&P500": {"date": "2026-12-07"}},
                             {"069500.KS": {"date": "2026-12-07"}}, _dt2.date(2026, 12, 8), _reader)
    if mk["코스피"].get("date") != "2026-12-07" or mk["코스피"].get("d1") != 2.0 or "KS11" not in calls:
        out.append(f"  [국내 지수] 야후가 늦을 때 KRX 지수로 바꾸지 않습니다: {mk['코스피']}")
    calls.clear()
    I.kr_index_fallback({"코스피": {"date": "2026-12-07"}, "코스닥": {"date": "2026-12-07"}},
                        {"069500.KS": {"date": "2026-12-07"}}, _dt2.date(2026, 12, 8), _reader)
    if calls:
        out.append("  [국내 지수] 야후 시세가 최신인데도 다시 받습니다")
    # 지수 시세가 늦게 들어온 날 — 종목 가격 날짜는 종목 것을, 지수에는 날짜를 붙인다(2026-12-08: 코스피 12/4)
    late = dict(res, market={"코스피": {"date": "2026-12-04", "last": 5000.0, "d1": -5.0},
                             "S&P500": {"date": "2026-12-07", "last": 7000.0, "d1": -1.0}},
                picks={"KR": {"graham": [dict(keep, t="A", m={"price": 1000.0, "mkt": "KR", "px_date": "2026-12-07"}),
                                         dict(keep, t="B", m={"price": 900.0, "mkt": "KR", "px_date": "2026-12-03"})]},
                       "US": {}})
    lp = I.render_page(late)
    if "12/4 기준" not in lp or "12/7 종가" not in lp or "12/4 종가" in lp or "한국 2026-12-07" not in lp:
        out.append("  [날짜] 늦게 들어온 지수에 날짜를 붙이지 않았거나, 종목 가격에 지수 날짜를 붙였습니다")
    off = I.render_page(dict(res, issues={}, holds={"KR": {}, "US": {}}, issue_stat={"mode": "off"},
                             picks={"KR": {}, "US": {}}))
    if "숫자 기준만" not in off:
        out.append("  [이슈 페이지] 뉴스 점검을 못 한 날이라는 안내가 없습니다")
    return out


def check_investor_debate_comic() -> list[str]:
    """거장 얼굴 — 실물 사진(없으면 이름 첫 글자)·투자 방식 배지·출처.
    2026-12-08 사용자 요청: 캐리커처 대신 실물 사진(자유 이용 사진, 출처 표기)."""
    import investors as I
    import investor_rules as R
    out = []
    if set(R.PROPS) != {p["id"] for p in R.INVESTORS}:
        out.append("  [배지] 투자 방식 배지가 빠진 거장이 있습니다")
    # 확인하지 않은 사진(동명이인 위험)은 쓰지 않는다 — 실제 credits.json 을 읽어 PREFER 와 맞는 것만 남는지
    import investor_photos as IPH
    saved = dict(I._PHOTO_CACHE)
    I._PHOTO_CACHE.clear()
    loaded = I.photos()
    if any(v.get("file") != IPH.PREFER.get(k) for k, v in loaded.items()):
        out.append(f"  [사진] 확인 목록(PREFER)에 없는 사진을 썼습니다: {sorted(loaded)}")
    try:
        I._PHOTO_CACHE["v"] = {"buffett": {"ext": "jpg", "author": "USA International Trade Administration",
                                           "license": "Public domain", "license_url": "",
                                           "src": "https://commons.wikimedia.org/wiki/File:Buffett.jpg"},
                               "munger": {"ext": "jpg", "author": "<b>Nick</b>", "license": "CC BY 2.0",
                                          "license_url": "https://creativecommons.org/licenses/by/2.0",
                                          "src": "javascript:alert(1)"}}
        bf, ly = I._avatar(R.BY_ID["buffett"], "lg"), I._avatar(R.BY_ID["lynch"], "lg")
        if '<img src="../assets/investors/photos/buffett.jpg"' not in bf or 'alt="워런 버핏"' not in bf or "📰" not in bf:
            out.append(f"  [사진] 사진이 있는 거장을 사진·배지로 그리지 않습니다: {bf[:160]}")
        if "<img" in ly or 'class="ava letter lg"' not in ly or "린" not in ly:
            out.append(f"  [사진] 사진이 없는 거장은 이름 첫 글자여야 합니다: {ly[:160]}")
        cr = I.render_photo_credits()
        for need in ("사진 출처", "USA International Trade Administration", "Public domain",
                     'href="https://creativecommons.org/licenses/by/2.0"', "&lt;b&gt;Nick&lt;/b&gt;", "피터 린치"):
            if need not in cr:
                out.append(f"  [사진 출처] '{need}' 가 없습니다")
        if "javascript:" in cr:
            out.append("  [사진 출처] https 가 아닌 링크를 걸었습니다")
    finally:
        I._PHOTO_CACHE.clear()
        I._PHOTO_CACHE.update(saved)
    return out


def check_investor_photos_keep() -> list[str]:
    """거장 사진 — 요청 제한(429) 같은 일시적 실패에 이미 받은 확인된 사진을 지우지 않는다(2026-12-08 막스·보글).
    그리고 확인 목록(PREFER)에 없는 파일은 사진 출처에 오르지 않는다."""
    import json as _json
    import tempfile
    from pathlib import Path as _Path
    import investor_photos as IP
    out = []
    names = ("OUT", "CREDITS", "REVIEW", "PAGES", "candidates", "commons_info", "_download", "_pace")
    saved = {k: getattr(IP, k) for k in names}
    with tempfile.TemporaryDirectory() as tmp:
        try:
            IP.OUT = _Path(tmp) / "photos"
            IP.OUT.mkdir()
            IP.CREDITS, IP.REVIEW = IP.OUT / "credits.json", _Path(tmp) / "review"
            IP.PAGES = {"marks": "Howard Marks (investor)"}
            (IP.OUT / "marks.jpg").write_bytes(b"old")
            prev = {"marks": {"file": IP.PREFER["marks"], "ext": "jpg", "author": "kellywritershouse",
                              "license": "CC BY 2.0", "license_url": "", "src": "https://commons.wikimedia.org/x"}}
            IP.CREDITS.write_text(_json.dumps(prev), encoding="utf-8")
            IP.candidates = lambda pid, title: ([IP.PREFER[pid]], [])
            IP.commons_info = lambda f: ({"file": f, "thumb": "https://upload.example/t.jpg", "src": "https://x",
                                          "author": "a", "license": "CC BY 2.0", "license_url": ""}, "")

            def _boom(url):
                raise RuntimeError("429 — 요청 제한")
            IP._download = _boom
            IP._pace = lambda gap=1.5: None
            IP.main()
            cr = _json.loads(IP.CREDITS.read_text(encoding="utf-8"))
            if "marks" not in cr or not (IP.OUT / "marks.jpg").exists():
                out.append("  [사진 유지] 요청 제한으로 못 받았다고 이미 있던 확인된 사진을 지웠습니다")
        finally:
            for k, v in saved.items():
                setattr(IP, k, v)
    return out


def check_investor_concrete() -> list[str]:
    """거장 의견 구체화(2026-12-08, 설치한 스킬 반영) — 기술 신호(trader-scanner·TradingView 등급), 실행 계획
    (trader-exit: ATR 손절·2R), 반대 논리(TradingAgents 약세 연구원), 한국 금리(bok-ecos-stats)."""
    import inspect
    import masters_page
    import investors as I
    import investor_rules as R
    import macro as M
    import technicals as T
    out = []
    up = [100 + i for i in range(60)]
    if T.rsi(up) != 100.0 or T.rsi([1, 2]) is not None:
        out.append("  [RSI] 오르기만 하면 100, 데이터가 모자라면 없음이어야 합니다")
    base = [100.0] * 40
    if "breakout_20d" not in T.setups(base + [101.0]) or "breakout_20d" in T.setups(base + [99.0]):
        out.append("  [일봉 패턴] 20일 종가 고점 돌파 판정이 틀립니다")
    crash = [100 - i * 2 for i in range(40)]
    if "oversold" not in T.setups(crash) or "oversold_bounce" not in T.setups(crash + [crash[-1] + 1]):
        out.append("  [일봉 패턴] 과매도·과매도 반등 판정이 틀립니다")
    if (T.rating(up + [160 + i for i in range(150)]) or {}).get("label") != "강한 매수 신호" \
            or (T.rating(list(reversed(up + [160 + i for i in range(150)]))) or {}).get("label") != "강한 매도 신호":
        out.append("  [기술 등급] 꾸준히 오르면 '강한 매수 신호', 내리면 '강한 매도 신호'여야 합니다")
    if abs((T.atr([11.0] * 30, [9.0] * 30, [10.0] * 30) or 0) - 2.0) > 1e-9:
        out.append("  [ATR] 매일 고가-저가 2 면 ATR 2 여야 합니다")
    r = _inv_row("P", per=10.0, pbr=1.0, roe=20.0, opm=20.0, debt=40.0, eps_g=20.0, rev_g=20.0, price=100.0,
                 off_hi=-30.0, fcf_y=6.0)
    r["mkt"] = "US"
    ctx = {"median_per": 20.0, "y10": 5.0}
    g = R.trade_plan("graham", r, None, ctx)
    gn = R.graham_number(r)
    if not g or abs(g["levels"]["buy_below"] - gn * 2 / 3) > 1e-6 or "3분의 2" not in g["entry"]:
        out.append(f"  [계획·그레이엄] 그레이엄 수의 2/3 이하에서 산다가 아닙니다: {g}")
    b = R.trade_plan("buffett", r, None, ctx)
    if not b or abs(b["levels"]["buy_below"] - 100.0 * R.per_cap("buffett", ctx) / 10.0) > 1e-6 or "target" in b or "20.0%인 ROE" not in b["stop"]:
        out.append(f"  [계획·버핏] PER 상한 가격과 이 회사의 ROE·이익률로 적어야 합니다(목표가는 없음): {b}")
    ly = R.trade_plan("lynch", dict(r, eps_g=97.0), None, ctx)
    if not ly or "PEG 0.20" not in ly["entry"] or ly["levels"] or "지금의 10.0배" not in ly["target"]:
        out.append(f"  [계획·린치] PEG 조건(가격으로 바꾸지 않기)이 틀립니다: {ly}")
    tp = R.trade_plan("templeton", r, None, ctx)
    if not tp or "시장 보통(20.0배)에 다가가면(지금 10.0배)" not in tp.get("target", "") or "target" in tp["levels"]:
        out.append(f"  [계획·템플턴] 추정 가치를 수익률·가격으로 바꾸면 안 됩니다: {tp}")
    t = {"atr": 2.0, "high20": 105.0, "setups": []}
    so = R.trade_plan("soros", r, t, ctx)
    if not so or so["levels"] != {"entry": 105.0, "stop": 101.0, "target": 113.0} or so.get("rr") != "손익비 1:2":
        out.append(f"  [계획·소로스] 20일 고점 진입·2×ATR 손절·2R 목표가 틀립니다: {so and so.get('levels')}")
    br = R.trade_plan("soros", r, dict(t, setups=["breakout_20d"]), ctx)
    if not br or br["levels"]["entry"] != 100.0 or "넘었다" not in br["entry"]:
        out.append("  [계획·소로스] 오늘 돌파했으면 지금 값으로 진입해야 합니다")
    # 회사가 달라도 똑같은 줄은 계획이 아니라 구호다(2026-12-27: 한 페이지에 같은 문장이 여덟 번씩 나왔다)
    r2 = dict(r, per=13.0, pbr=1.3, roe=27.0, opm=31.0, debt=55.0, eps_g=33.0, rev_g=41.0, price=250.0, off_hi=-44.0, fcf_y=8.0, vs200=21.0)
    for p in R.SCREENS:
        a, z = (R.trade_plan(p, x, None, ctx) or {} for x in (dict(r, vs200=9.0), r2))
        if (same := [k for k in ("entry", "target", "stop") if a.get(k) and a.get(k) == z.get(k)]):
            out.append(f"  [계획·되풀이] {p}: 회사가 달라도 똑같은 줄 {[a[k] for k in same]}")
    if R.trade_plan("dalio", r, None, ctx) is not None or R.trade_plan("graham", dict(r, price=None), None, ctx):
        out.append("  [계획] ETF 거장·가격 없는 종목엔 계획을 만들지 않아야 합니다")
    bear = R.bear_case(dict(r, debt=200.0, eps_g=-30.0, per=50.0), {"rsi": 78.0, "vs_ma200": 50.0},
                       [{"sev": "high", "cat": "회계", "text": "감사의견 거절"}], ctx)
    if len(bear) != 3 or "감사의견 거절" not in bear[0] or "부채비율 200%" not in bear[1]:
        out.append(f"  [반대 논리] 이슈 → 빚 순으로 많아야 3개여야 합니다: {bear}")
    if R.bear_case(r, {"rsi": 50.0, "vs_ma200": 5.0}, [], ctx):
        out.append("  [반대 논리] 걸리는 숫자가 없는데 반대 논리를 만들었습니다")
    # 한국 금리(ECOS) — 데모 키 응답 모양, 실패하면 빈 값
    fake = {"722Y001": "3.25", "010200000": "3.693", "010210000": "3.86"}

    def ecos(url):
        item = url.rstrip("/").split("/")[-1]
        stat = url.split("/")[-5]
        return {"StatisticSearch": {"row": [{"TIME": "20261201", "DATA_VALUE": "1"},
                                            {"TIME": "20261207", "DATA_VALUE": fake.get(item) or fake.get(stat)}]}}
    import datetime as _dt
    kr = M.kr_rates(_dt.date(2026, 12, 8), ecos)
    if kr != {"base": 3.25, "y3": 3.693, "y10": 3.86, "date": "20261207"}:
        out.append(f"  [한국 금리] ECOS 응답을 읽지 못합니다: {kr}")

    def boom(url):
        raise OSError("blocked")
    if M.kr_rates(_dt.date(2026, 12, 8), boom) != {}:
        out.append("  [한국 금리] 실패하면 빈 값이어야 합니다(미 10년물로 대신)")
    rules = R.macro_rules({"y10": 5.0, "kr_y10": 3.86})
    kc = R.per_cap("graham", {"y10": 3.86})
    if f"한국(국고채 10년 3.86%) PER {kc:.1f}배 이하" not in rules["graham"]["today"] or "한국 3.86% 초과" not in rules["klarman"]["today"]:
        out.append(f"  [한국 금리] 한국 종목 기준이 거장별 대응에 나오지 않습니다: {rules['graham']['today']}")
    # 화면 — 접힌 상자에 계획·기술 신호·반대 논리·안내
    x = {"plan": so, "bear": bear, "tech": {"line": T.summary_text(T.analyze(crash, [c_ + 1 for c_ in crash],
                                                                            [c_ - 1 for c_ in crash]))}}
    box = I._plan_box(x)
    for need in ("이 회사에 대 본 계획", "가상 · 권유 아님", "사는 때", "손절·무효화", "손익비 1:2", "📈 기술 신호", "RSI", "⚖️ 반대 논리"):
        if need not in box:
            out.append(f"  [계획 화면] '{need}' 가 없습니다")
    if "투자 권유가 아니며" not in R.PLAN_NOTE or "PLAN_NOTE" not in inspect.getsource(masters_page.section):
        out.append("  [계획 화면] 가상의 계산이고 권유가 아니라는 설명은 카드 묶음 위에 한 번 적어야 합니다")
    if I._plan_box({}) or I._plan_box({"plan": None, "bear": [], "tech": None}):
        out.append("  [계획 화면] 내용이 없으면 상자를 만들지 않아야 합니다")
    try:
        import pandas as pd
    except ImportError:
        return out
    idx = pd.MultiIndex.from_product([["AAA", "BBB"], ["Close", "High", "Low"]])
    data = [[c_, c_ + 1, c_ - 1, 50.0, 51.0, 49.0] for c_ in crash]
    got = I.fetch_ohlc(["AAA", "BBB"], dl=lambda ts: pd.DataFrame(data, columns=idx))
    if set(got) != {"AAA", "BBB"} or "oversold" not in got["AAA"]["setups"] or abs(got["BBB"]["atr"] - 2.0) > 1e-9:
        out.append(f"  [일봉 받기] 여러 종목 일봉에서 기술 신호를 만들지 못합니다: {sorted(got)}")
    return out


def check_theme_sources() -> list[str]:
    """주목할 테마 — 테마 패턴이 엉뚱한 리포트를 잡지 않고, ETF 시세·리포트·뉴스 출처를 링크한다(2026-12-08 사용자 요청)."""
    import datetime as _dt_mod
    import re
    import investors as I
    import investor_rules as R
    out = []
    wrong = {"금": "지지부진한 증시 흐름과 내년도 금리 방향성 점검", "은행": "한국은행 기준금리 동결",
             "조선": "역사에 색을 입히다, 조선통신사의 눈으로 본 한일 관계", "게임": "미국 정치권의 파워 게임",
             "인프라": "AI 인프라 투자 확대와 빅테크 실적"}
    right = {"금": "국제 금값 사상 최고", "은행": "은행주 배당 확대", "조선": "K반도체 관세 압박과 조선·방산 수주",
             "게임": "넥슨 신작 흥행", "2차전지": "LG엔솔 배터리 수주"}
    for theme, title in wrong.items():
        if re.search(R.THEME_PATTERNS[theme], title):
            out.append(f"  [테마 패턴] '{theme}' 가 엉뚱한 제목을 잡습니다: {title}")
    for theme, title in right.items():
        if not re.search(R.THEME_PATTERNS[theme], title):
            out.append(f"  [테마 패턴] '{theme}' 가 맞는 제목을 놓칩니다: {title}")
    names = [n for n, _ in R.KR_THEMES] + [R.US_PATTERN_KEY.get(n, n) for n, _ in R.US_THEMES]
    if [n for n in names if n not in R.THEME_PATTERNS]:
        out.append(f"  [테마 패턴] 패턴이 없는 테마: {[n for n in names if n not in R.THEME_PATTERNS]}")
    if not I.etf_source("091160", "KR").startswith("https://finance.naver.com/") or \
            not I.etf_source("SMH", "US").startswith("https://finance.yahoo.com/quote/SMH"):
        out.append("  [테마 출처] ETF 시세 링크가 네이버(한국)·야후(미국)가 아닙니다")
    rows = {"KR": [{"name": "반도체", "etf": "KODEX 반도체", "code": "091160", "m1": 5.0, "w1": 1.0, "date": "2026-12-07",
                    "buzz": 1, "reports": [{"title": "HBM 수요 점검", "url": "2026-12-07-hbm.html", "date": "2026-12-07"}],
                    "src": I.etf_source("091160", "KR"), "news": I.news_search("반도체 주가", "KR")},
                   {"name": "게임", "etf": "KODEX 게임산업", "code": "300950", "m1": -3.0, "w1": -1.0, "date": "2026-12-07",
                    "buzz": 0, "reports": [], "src": I.etf_source("300950", "KR"), "news": I.news_search("게임주", "KR")}],
            "US": []}
    html = I.render_themes(rows)
    for need in ("https://finance.naver.com/item/main.naver?code=091160", 'href="../news/2026-12-07-hbm.html"',
                 "이 사이트 리포트 1건", "최근 7일 이 사이트 리포트 없음", "https://news.google.com/search?q=",
                 "12/7 종가", 'rel="noopener"'):
        if need not in html:
            out.append(f"  [테마 출처] '{need}' 가 없습니다")
    # 장중에 받은 마지막 일봉은 '종가'가 아니다 — 12:26 KST(03:26 UTC) 실행: 한국 12/8 은 장중, 미국 12/7 은 마감
    now = _dt_mod.datetime(2026, 12, 8, 3, 26, tzinfo=_dt_mod.timezone.utc)
    px = I.mark_live({"091160.KS": {"date": "2026-12-08"}, "SMH": {"date": "2026-12-07"}, "^KS11": {"date": "2026-12-08"},
                      "X.KS": {"date": "2026-12-05"}}, now)
    if not (px["091160.KS"]["live"] and px["^KS11"]["live"]) or px["SMH"]["live"] or px["X.KS"]["live"]:
        out.append(f"  [테마 장중] 장중·마감 판정이 틀립니다: {px}")
    after = I.mark_live({"091160.KS": {"date": "2026-12-08"}}, now.replace(hour=7, minute=40))   # 16:40 KST
    if after["091160.KS"]["live"]:
        out.append("  [테마 장중] 장 마감 뒤(16:40 KST) 값을 장중으로 봤습니다")
    live_rows = {"KR": [dict(rows["KR"][0], live=True, date="2026-12-08")], "US": []}
    lh = I.render_themes(live_rows)
    if "12/8 장중" not in lh or "12/8 종가" in lh:
        out.append("  [테마 장중] 장중 값을 '종가'로 표시합니다")
    return out


def check_us_bars_catch_up() -> list[str]:
    """미국 일봉이 하루 늦는 날(2026-12-16·23 저녁) — 개별 시세로 마지막 장까지 잇고, 기준일은 끝난 장으로만 적는다."""
    import datetime as D
    import investors as I
    try:
        import pandas as pd
    except ImportError:
        return []
    out, asked = [], []
    wed = D.datetime(2026, 12, 23, 8, 39, tzinfo=D.timezone.utc)        # 한국 17:39 · 뉴욕 03:39 — 마지막으로 끝난 장은 22일
    days = pd.bdate_range("2026-10-01", "2026-12-21")

    def quote(day, v=110.0, fail=False):
        def ask(t):
            asked.append(t)
            if fail:
                raise TimeoutError("응답 없음")
            return {"date": D.date.fromisoformat(day), "Close": v, "High": v + 1, "Low": v - 1}
        return ask

    def dl(idx):
        return lambda ts: pd.DataFrame({t: [100.0] * len(idx) for t in ts}, index=idx)
    names = ["SPY", "^GSPC", "069500.KS", "^KS11", "KRW=X"]
    got = I.fetch_prices(names, dl=dl(days), quote=quote("2026-12-22"), now=wed)
    if {t: (v["date"], v["d1"]) for t, v in got.items()} != {t: (("2026-12-22", 10.0) if t in ("SPY", "^GSPC") else ("2026-12-21", 0.0)) for t in names} or sorted(asked) != ["SPY", "^GSPC"]:
        out.append(f"  [일봉 잇기] 늦은 미국 종목만 22일 종가로 이어야 합니다: {[(t, v['date'], v['d1']) for t, v in got.items()]} · 물음 {asked}")
    sun = D.datetime(2026, 12, 27, 5, 0, tzinfo=D.timezone.utc)
    for what, idx, q, now, want, calls in (
            ("아직 안 끝난 장의 값", days, quote("2026-12-23"), wed, "2026-12-21", 1), ("시세를 못 받음", days, quote("2026-12-22", fail=True), wed, "2026-12-21", 1),
            ("이미 다 있음", pd.bdate_range("2026-10-01", "2026-12-22"), quote("2026-12-22"), wed, "2026-12-22", 0), ("성탄절 휴장 뒤 일요일", days, quote("2026-12-24"), sun, "2026-12-24", 1),
            ("미국 장이 끝난 직후", days, quote("2026-12-23"), wed.replace(hour=21, minute=5), "2026-12-23", 1)):
        asked.clear()
        res = I.fetch_prices(["SPY"], dl=dl(idx), quote=q, now=now)["SPY"]
        if res["date"] != want or len(asked) != calls:
            out.append(f"  [일봉 잇기] {what}: {res['date']} · 물음 {len(asked)}번 (기대 {want} · {calls}번)")
    bars = I.catch_up(pd.DataFrame({"High": [1.0], "Low": [1.0], "Close": [1.0]}, index=pd.to_datetime(["2026-12-21"])), "SMH", quote("2026-12-22"), wed)
    if list(bars.iloc[-1]) != [111.0, 109.0, 110.0] or len(bars) != 2:
        out.append(f"  [일봉 잇기] 고가·저가도 함께 이어야 합니다: {bars.iloc[-1].to_dict()}")
    # 기준일 — VIX 는 새벽부터 움직인다. 열리지도 않은 23일을 '장 마감 기준'이라고 적지 않는다
    res = {"date": "2026-12-23", "market": {"S&P500": {"date": "2026-12-21", "live": False}, "VIX": {"date": "2026-12-23", "live": True}, "코스피": {"date": "2026-12-23", "live": False}},
           "themes": {"US": [{"date": "2026-12-21"}]}, "picks": {"US": {"buffett": [{"m": {"px_date": "2026-12-22", "px_live": False}}, {"m": None}]}}}
    if (I._px_date(res, "US"), I._px_date(res, "KR")) != ("2026-12-22", "2026-12-23"):
        out.append(f"  [기준일] 미국은 마지막으로 끝난 22일, 한국은 23일이어야 합니다: {I._px_date(res, 'US')} · {I._px_date(res, 'KR')}")
    if I._px_date({"date": "2026-12-23", "market": {"VIX": {"date": "2026-12-23", "live": True}}}, "US") != "2026-12-23" or I._px_date({"date": "2026-12-23"}, "US") != "2026-12-23":
        out.append("  [기준일] 끝난 장의 값이 하나도 없으면 있는 날짜라도 적어야 합니다")
    return out


def check_company_profiles() -> list[str]:
    """기업 소개 — 모델 답 거르기(길이·권유·지어낸 순위 숫자), 대체 소개, 화면(2026-12-08 사용자 요청 3·4번)."""
    import datetime as _dt
    import company_profiles as P
    import investors as I
    out = []
    rows = {"000660.KS": {"t": "000660.KS", "name": "SK하이닉스", "mkt": "KR", "industry": "Semiconductors",
                          "biz": "SK hynix Inc. manufactures DRAM and NAND flash memory, including HBM, for 1983 customers."}}
    good = {"what": "D램·낸드 등 메모리 반도체 제조, HBM 공급", "position": "삼성전자·마이크론과 D램 3강 과점, HBM 선두권",
            "moat": "HBM 적층·패키징 기술 격차와 막대한 설비 규모가 진입장벽", "moat_level": "독보적", "origin": "기존 기업"}
    got = P.validate({"000660.KS": good}, rows)
    if got.get("000660.KS", {}).get("moat_level") != "독보적" or got.get("000660.KS", {}).get("origin") != "기존 기업":
        out.append(f"  [기업 소개] 올바른 답을 버렸습니다: {got}")
    wrapped = P.validate({"companies": {"000660.KS": good}}, rows).get("000660.KS", {})
    if wrapped.get("moat_level") != "독보적":
        out.append("  [기업 소개] {\"companies\": {...}} 처럼 한 겹 감싼 답을 읽지 못합니다")
    for og, want in (("분사", "분사·합작"), ("startup", "확인 필요"), ("창업", "창업"), (None, "확인 필요")):
        e_ = P.validate({"000660.KS": dict(good, origin=og)}, rows).get("000660.KS", {})
        if e_.get("origin") != want:
            out.append(f"  [기업 소개 출신] '{og}' → {e_.get('origin')} (기대 {want})")
    # 칸 단위로 거른다 — 지어낸 순위·권유 표현이 든 칸만 버리고, 등급은 모르면 '확인 필요', 긴 글은 구절에서 자른다
    checks = ((dict(good, position="HBM 점유율 53%로 세계 1위"), lambda e: "position" in e and e["position"] == ""),
              (dict(good, moat="지금 매수하세요"), lambda e: e.get("moat") == ""),
              (dict(good, moat_level="최고"), lambda e: e.get("moat_level") == "확인 필요"),
              (dict(good, moat_level="강함 (Strong)"), lambda e: e.get("moat_level") == "강함"),
              (dict(good, moat="가, " * 60), lambda e: len(e.get("moat", "")) <= P.LIMITS["moat"] and e["moat"].endswith("…")))
    for bad, okf in checks:
        e = P.validate({"000660.KS": bad}, rows).get("000660.KS", {})
        if not e or not okf(e):
            out.append(f"  [기업 소개] 칸 단위 거르기가 틀립니다: {bad} → {e}")
    if P.validate({"000660.KS": dict(good, what="")}, rows):
        out.append("  [기업 소개] '무슨 회사' 칸이 없는데 소개를 남겼습니다")
    alt = P.validate({"[000660.KS]": good, "SK하이닉스": good}, rows)
    if set(alt) != {"000660.KS"}:
        out.append(f"  [기업 소개] 대괄호·회사 이름으로 온 답을 티커로 맞추지 못합니다: {set(alt)}")
    if not P.validate({"000660.KS": dict(good, moat="50년 넘게 쌓은 공정 기술")}, rows):
        out.append("  [기업 소개] 햇수(50년)까지 지어낸 숫자로 봤습니다")
    if not P.validate({"000660.KS": dict(good, what="HBM3E·DDR5 메모리 제조")}, rows):
        out.append("  [기업 소개] 제품명 속 숫자(HBM3E·DDR5)까지 지어낸 숫자로 봤습니다")
    fb = P.fallback(dict(rows["000660.KS"]))
    if fb.get("src") != "rule" or "반도체" not in fb.get("what", "") or not fb.get("biz_en", "").startswith("SK hynix"):
        out.append(f"  [기업 소개] 모델 없는 날의 대체 소개가 틀립니다: {fb}")
    today = _dt.date(2026, 12, 8)
    v = P.VERSION
    if P.fresh({"src": "ai", "v": v, "date": "2026-11-01"}, today) \
            or not P.fresh({"src": "ai", "v": v, "date": "2026-11-20"}, today) \
            or P.fresh({"src": "rule", "v": v, "date": "2026-12-08"}, today) \
            or P.fresh({"src": "ai", "v": v - 1, "date": "2026-12-08"}, today) \
            or P.fresh({"src": "ai", "v": v, "date": "2026-11-28", "moat": "확인 필요"}, today):
        out.append("  [기업 소개] 캐시 판단이 틀립니다(30일·'확인 필요'는 7일·예전 지시문 버전은 다시 묻는다)")
    # 실제 캐시(cache/profiles.json)를 건드리지 않게 임시 파일로 바꿔 묻고 받는 흐름을 확인한다
    import os as _os
    import tempfile
    from pathlib import Path as _Path
    saved = (P.CACHE, _os.environ.get("INV_NO_LLM"))
    with tempfile.TemporaryDirectory() as tmp:
        try:
            P.CACHE = _Path(tmp) / "profiles.json"
            _os.environ.pop("INV_NO_LLM", None)
            asked = []
            prof, _st = P.profiles(list(rows.values()), today,
                                   ask=lambda chunk: asked.append(len(chunk)) or {"000660.KS": dict(good, what="D램·HBM을 생산함")})
            if prof["000660.KS"].get("what") != "D램·HBM을 생산합니다.":
                out.append(f"  [기업 소개 말투] 화면에 내보내는 소개에 말투 통일이 적용되지 않습니다: {prof['000660.KS'].get('what')}")
            again, st2 = P.profiles(list(rows.values()), today, ask=lambda chunk: asked.append(len(chunk)) or {})
            if prof["000660.KS"].get("moat_level") != "독보적" or again["000660.KS"].get("moat_level") != "독보적":
                out.append("  [기업 소개] 묻고 받은 답을 쓰지 않거나 캐시에서 다시 읽지 못합니다")
            if asked != [1] or st2.get("cached") != 1:
                out.append(f"  [기업 소개] 캐시가 있는데 또 물었습니다: {asked}")
        finally:
            P.CACHE = saved[0]
            if saved[1] is not None:
                _os.environ["INV_NO_LLM"] = saved[1]
    page = I._company(dict(good, src="ai"))
    for need in ("무슨 회사?", "경쟁 구도", "기술력·진입장벽", 'class="moat top"', "독보적"):
        if need not in page:
            out.append(f"  [기업 소개 화면] '{need}' 가 없습니다")
    if "<details" not in I._company(dict(good, src="ai"), compact=True):
        out.append("  [기업 소개 화면] 카드용(접는) 소개가 아닙니다")
    # 말투 통일 — '~함/~임/~이다' → '~합니다/~입니다'. 명사로 끝나면(게임·잠수함·결함) 그대로
    for src, want in (("서버·PC 제조사를 주요 고객으로 함", "서버·PC 제조사를 주요 고객으로 합니다."),
                      ("국내 1위 사업자임.", "국내 1위 사업자입니다."), ("선두 기업이다.", "선두 기업입니다."),
                      ("강력한 브랜드가 있음", "강력한 브랜드가 있습니다."), ("특허를 지님", "특허를 지닙니다."),
                      ("모바일·PC 게임", "모바일·PC 게임"), ("상선과 잠수함", "상선과 잠수함"), ("품질 결함", "품질 결함"),
                      ("소재를 포함", "소재를 포함"), ("반도체를 생산합니다.", "반도체를 생산합니다."), ("가, 가…", "가, 가…")):
        if P.polite(src) != want:
            out.append(f"  [기업 소개 말투] '{src}' → '{P.polite(src)}' (기대 '{want}')")
    return out


def check_latest_issues_and_graham() -> list[str]:
    """이슈는 최신순·해소된 것 제외, 그레이엄 수 공식과 설명(2026-12-08 사용자 요청 3·4번)."""
    import investors as I
    import investor_rules as R
    import stock_issues as S
    out = []
    if S.DAYS > 14:
        out.append(f"  [최신 이슈] 이슈 기사 범위가 {S.DAYS}일입니다 — 최신 기사만(14일)")
    c = {"NVDA": [{"title": "엔비디아, 분기보고서 제출 연기…재무보고에 중대한 결함", "kind": "news", "source": "H",
                   "date": "2026-12-06", "url": "https://a"},
                  {"title": "대만 엔비디아 직원, AI서버 中밀수출", "kind": "news", "source": "Y", "date": "2026-12-07",
                   "url": "https://b"},
                  {"title": "엔비디아, 지연된 분기보고서 제출 완료", "kind": "follow", "source": "R", "date": "2026-12-08",
                   "url": "https://c"}]}
    left = [x["cat"] for x in S.by_rules(c)["NVDA"]]
    if left != ["지정학"]:
        out.append(f"  [해소된 이슈] 후속 '제출 완료'가 있는데 보고서 지연 이슈를 남겼습니다: {left}")
    if S.validate({"NVDA": [{"i": 3, "party": "당사자", "cat": "회계", "sev": "high", "text": "보고서 제출"}]}, c).get("NVDA"):
        out.append("  [해소된 이슈] 후속 소식 자체를 이슈로 골랐습니다")
    # '지연 제출 통지'는 문제 그 자체 — 해소(후속)로 보면 안 된다. 제출을 마쳤다는 말만 해소
    for title, want in (("엔비디아, 분기보고서 지연 제출 통지…재무보고 중대한 결함", False),
                        ("엔비디아, 지연된 분기보고서 제출 완료", True), ("엔비디아, 분기보고서 지연 제출했다", True),
                        ("Nvidia files delayed 10-Q", True)):
        if bool(S._FOLLOW_UP.search(title)) != want:
            out.append(f"  [해소된 이슈] '{title}' 을 {'해소로 못 봤습니다' if want else '해소로 봤습니다'}")
    # 한 분야 기사가 쏟아져도(밀수출 9건) 다른 분야의 큰 이슈(회계)가 판정 목록에서 밀려나면 안 된다
    flood = [{"title": f"엔비디아 직원 AI 서버 중국 밀수출 적발 {i}", "date": f"2026-12-0{8 if i < 5 else 7}"} for i in range(9)]
    acct = {"title": "엔비디아, 분기보고서 제출 연기…재무보고에 중대한 결함", "date": "2026-12-06"}
    picked = S.spread(flood + [acct], S.PER_TICKER)
    if acct not in picked or len(picked) != S.PER_TICKER or picked != sorted(picked, key=lambda x: x["date"], reverse=True):
        out.append(f"  [이슈 수집] 한 분야 기사 폭주에 다른 분야 이슈가 밀려났습니다: {[x['title'][:12] for x in picked]}")
    if S.spread(flood[:3], 8) != flood[:3]:
        out.append("  [이슈 수집] 후보가 적으면 그대로(최신순) 넘겨야 합니다")
    html = I._latest_issues([dict(c["NVDA"][0], sev="high", cat="회계", text="보고서 지연"),
                             dict(c["NVDA"][1], sev="high", cat="지정학", text="밀수출")])
    if html.find("밀수출") > html.find("보고서 지연") or 'href="https://b"' not in html or "12/07" not in html:
        out.append("  [최신 이슈] 최신 기사가 먼저·링크·날짜와 함께 나오지 않습니다")
    gn = R.graham_number({"per": 10.0, "pbr": 1.0, "price": 10000.0})
    if gn is None or abs(gn - 10000 * (2.25 ** 0.5)) > 1e-6:
        out.append(f"  [그레이엄 수] 공식(√(22.5×EPS×BPS))이 틀립니다: {gn}")
    if R.graham_number({"per": -3.0, "pbr": 1.0, "price": 100.0}) is not None:
        out.append("  [그레이엄 수] 적자면 계산하지 않아야 합니다")
    if "그레이엄 수" not in [n for n, _ in R.METRIC_ELI5] or "22.5" not in R.GRAHAM_NUMBER_ELI5:
        out.append("  [그레이엄 수] 숫자 읽는 법·설명에 그레이엄 수가 없습니다")
    empty = {"KR": [], "US": []}
    res = {"date": "2026-12-08", "generated_at": "t", "market": {}, "themes": empty, "picks": {"KR": {}, "US": {}},
           "ctx": {"KR": {}, "US": {}}, "etf": {"dalio": empty, "bogle": empty},
           }
    if "그레이엄 수란?" not in I.render_page(res):
        out.append("  [그레이엄 수] 그레이엄 카드에 설명 상자가 없습니다")
    return out


def check_macro_regime() -> list[str]:
    """거시·통상 — 금리 %p, 뉴스 요약 거르기, 국면, 거장 기준 반영, 화면(2026-12-08 사용자 요청 5번)."""
    import datetime as _dt
    import investors as I
    import investor_rules as R
    import macro as M
    out = []
    if abs(M.pp_change(5.0, 0.4) - (5.0 - 5.0 / 1.004)) > 1e-9:
        out.append("  [금리] 상대 변화율을 %p 로 바꾸는 식이 틀립니다")
    items = [{"topic": "rates", "title": "연준 금리 인상 전망 확산", "url": "https://a", "source": "연합", "date": "2026-12-07"},
             {"topic": "ai", "title": "AI 기업 실적 예상 하회…반도체 고평가 우려", "url": "https://b", "source": "한경",
              "date": "2026-12-06"},
             {"topic": "trade", "title": "美 301조 관세, 韓 반도체·배터리 부담", "url": "https://c", "source": "매경",
              "date": "2026-12-05"}]
    raw = {"rates": {"view": "up", "text": "금리가 더 오를 것이라는 전망", "src": [1]},
           "ai": {"view": "overheated", "text": "AI 실적이 기대에 못 미쳐 반도체 고평가 우려 30%", "src": [2]},  # 지어낸 숫자
           "growth": {"view": "slowing", "text": "투자 감소 전망", "src": []},                                    # 근거 없음
           "trade": {"view": "tightening", "sectors": ["반도체", "이차전지", "우주"], "text": "관세 부담이 커진다는 전망",
                     "src": [3]}}
    sig = M.validate(raw, items)
    if set(sig) != {"rates", "trade"} or sig["trade"]["sectors"] != ["반도체", "이차전지"]:
        out.append(f"  [거시 요약] 근거 없는 방향·지어낸 숫자·모르는 업종을 거르지 못합니다: {sorted(sig)}")
    if sig.get("rates", {}).get("src", [{}])[0].get("url") != "https://a":
        out.append("  [거시 요약] 근거 기사 링크를 붙이지 않습니다")
    # 검색에 딸려 온 다른 분야 기사 — 모델에 보이지 않고, 근거로도 쓰지 않는다(2026-12-22: 생활용품 회사 목표가가 AI·반도체 근거로)
    found = {"AI 기업 실적 예상 하회 반도체 주가": ["한투증권, LG생활건강 목표가↓…4분기 실적 기대치 하회 전망", "삼성전자 4분기 영업익 전망 낮춰"],
             "tariffs Korea exports semiconductors autos batteries": ["Five Korean dramas to watch", "Korea braces for new US tariffs"]}
    got, _ = M.fetch_news(_dt.date(2026, 12, 22), lambda q, lang: [{"title": t, "url": "https://x", "source": "s", "date": "2026-12-21"} for t in found.get(q, [])])
    if [x["title"] for x in got] != ["삼성전자 4분기 영업익 전망 낮춰", "Korea braces for new US tariffs"]:
        out.append(f"  [거시 뉴스] 그 분야의 말이 없는 기사는 빼야 합니다: {[x['title'] for x in got]}")
    odd = [{"topic": "ai", "title": t, "url": "https://x", "source": "s", "date": "2026-12-21"} for t in found["AI 기업 실적 예상 하회 반도체 주가"]]
    pick = lambda src: M.validate({"ai": {"view": "cautious", "text": "반도체 실적을 조심스럽게 봅니다", "src": src}}, odd)  # noqa: E731
    if [x["title"] for x in pick([1, 2]).get("ai", {}).get("src", [])] != [odd[1]["title"]] or pick([1]):
        out.append("  [거시 요약] 다른 분야 기사는 근거에서 빼고, 남는 근거가 없으면 그 방향을 버려야 합니다")
    f = M.facts({"미 10년물": {"last": 5.0, "m1": 3.5, "d1": 0.4, "date": "2026-12-07"}, "VIX": {"last": 26.0}},
                {"SMH": {"m1": -8.0, "vs200": -2.0}, "091160.KS": {"m1": -5.0, "vs200": 3.0}}, "091160")
    rg = M.regime(f, sig)
    if not (rg["rate_up"] and rg["semis_broken"] == {"US": True, "KR": False} and rg["risk_off"]
            and rg["trade_sectors"] == ["반도체", "이차전지"]):
        out.append(f"  [국면] 금리 상승·반도체 추세·공포·통상 업종 판단이 틀립니다: {rg}")
    if M.regime({"y10_m1_pp": 0.05}, {})["rate_up"]:
        out.append("  [국면] 금리가 거의 안 움직였는데 상승으로 봤습니다")
    for row, want in (({"industry": "Semiconductors", "name": "Micron"}, "반도체"), ({"industry": "", "name": "LG에너지솔루션"}, "이차전지"),
                      ({"industry": "Auto Manufacturers", "name": "x"}, "자동차"), ({"industry": "Banks", "name": "y"}, None),
                      # 삼성전자는 야후 업종이 'Consumer Electronics' — 그래도 반도체(메모리) 회사로 본다
                      ({"industry": "Consumer Electronics", "name": "삼성전자"}, "반도체")):
        if M.sector_of(row) != want:
            out.append(f"  [업종] {row} → {M.sector_of(row)} (기대 {want})")
    ctx5 = {"median_per": 20.0, "y10": 5.0}
    g = [_inv_row("A", per=8, pbr=0.8, debt=50), _inv_row("B", per=12, pbr=0.8, debt=50)]
    if [p["t"] for p in R.s_graham(g, ctx5)] != ["A"] or [p["t"] for p in R.s_graham(g, {})] != ["A", "B"]:
        out.append("  [그레이엄·금리] 이익수익률 ≥ 국채 × 2 (금리 5% → PER 10배 이하)가 적용되지 않습니다")
    b = [_inv_row("C", roe=20, opm=20, debt=40, per=22, fcf_y=3)]
    if R.s_buffett(b, ctx5) or not R.s_buffett(b, {}):
        out.append("  [버핏·금리] 이익수익률 > 국채 (금리 5% → PER 20배 이하)가 적용되지 않습니다")
    k = [_inv_row("K", pbr=0.6, debt=30, fcf_y=4.0, net_cash=True)]
    if R.s_klarman(k, ctx5) or not R.s_klarman(k, {}):
        out.append("  [클라만·금리] FCF 수익률 > 국채 금리가 적용되지 않습니다")
    so = [_inv_row("S", chg52=80, vs50=5, vs200=20, off_hi=-3, industry="Semiconductors")]
    if R.s_soros(so, {"semis_broken": True}) or not R.s_soros(so, {}):
        out.append("  [소로스·추세] 반도체 추세가 꺾이면 반도체를 빼야 합니다")
    sam = [dict(_inv_row("SS", chg52=80, vs50=5, vs200=20, off_hi=-3, industry="Consumer Electronics"), name="삼성전자")]
    if R.s_soros(sam, {"semis_broken": True}):
        out.append("  [소로스·추세] 삼성전자도 반도체 추세가 꺾이면 빼야 합니다(야후 업종이 가전이어도)")
    if R.macro_n_map({"rate_up": True}) != {"druckenmiller": 1} or R.macro_n_map({}) != {}:
        out.append("  [드러켄밀러·금리] 금리 상승기 1종목 규칙이 틀립니다")
    rules = R.macro_rules({"y10": 5.0, "rate_up": True})
    if set(rules) != {p["id"] for p in R.INVESTORS} or "PER 10.0배 이하만" not in rules["graham"]["today"]:
        out.append("  [거장별 대응] 13명 모두의 원칙·오늘 적용 문구가 없거나 틀립니다")
    if "고평가" not in R.macro_note("marks", "반도체", {"semis_risk": True}) or R.macro_note("marks", "은행", {"semis_risk": True}):
        out.append("  [픽 거시 메모] 반도체 고평가 논란일 때만 반도체 픽에 붙어야 합니다")
    empty = {"KR": [], "US": []}
    res = {"date": "2026-12-08", "generated_at": "t", "themes": empty, "picks": {"KR": {}, "US": {}},
           "market": {"미 10년물": {"last": 5.0, "d1": 0.4, "date": "2026-12-07"}},
           "ctx": {"KR": {}, "US": {}}, "etf": {"dalio": empty, "bogle": empty},
           "dive": {},
           "macro": {"facts": f, "signals": sig, "regime": rg, "stat": {"mode": "ai"}, "stances": rules,
                     "signals_text": {"금리": "오를 것 — 금리가 더 오를 것이라는 전망"}}}
    page = I.render_page(res)
    for need in ("오늘의 경제·통상 환경", "미 10년물 금리", "5.00%", "▲ 0.02%p", 'href="https://a"', "오늘 기준이 달라진 거장",
                 "이익수익률 10.0% 이상", "💡 쉽게 말하면", "오늘의 거시 반영", "영향 업종: 반도체·이차전지"):
        if need not in page:
            out.append(f"  [거시 화면] '{need}' 가 없습니다")
    fetched = M.fetch_news(_dt.date(2026, 12, 8), fetch=lambda q, lang: [dict(items[0], title=items[0]["title"] + q)])[0]
    if len(fetched) != len(M.QUERIES) or any(x["date"] < "2026-12-01" for x in fetched):
        out.append("  [거시 뉴스] 질의마다 기사를 모으지 못합니다")
    return out


def check_kr_marcap() -> list[str]:
    """한국 시가총액 — 장중 KRX 목록에 시총·종가가 비면 직전 거래일 종가×상장주식수로 채우고,
    종목 시총은 지금 가격×상장주식수로 계산한다(2026-12-08 장중 실행에서 한국 PBR·PER 이 전부 비었다)."""
    import datetime as _dt
    import investors as I
    out = []
    # build_row — 목록 시총이 NaN 이어도 가격×상장주식수로 PBR·PER 이 나와야 한다(pandas 없이도 검사)
    base = {"t": "X.KS", "code": "X", "name": "x", "mkt": "KR", "mcap": float("nan"), "shares": 10.0}
    r = I.build_row(base, {"currentPrice": 100.0, "returnOnEquity": 0.2}, {"equity": 400.0})
    if r.get("mcap") != 1000.0 or r.get("pbr") != 2.5 or abs((r.get("per") or 0) - 12.5) > 1e-9:
        out.append(f"  [한국 시총] 가격×상장주식수로 계산하지 않습니다: mcap {r.get('mcap')} · PBR {r.get('pbr')}")
    r2 = I.build_row(dict(base, shares=None), {"currentPrice": 100.0, "returnOnEquity": 0.2, "marketCap": 800.0},
                     {"equity": 400.0})
    if r2.get("pbr") != 2.0:
        out.append(f"  [한국 시총] 목록 시총이 NaN 이면 야후 시총으로 넘어가야 합니다: PBR {r2.get('pbr')}")
    try:
        import pandas as pd
    except ImportError:          # 검사 환경에 pandas 가 없으면 목록 채우기는 건너뛴다(실행 환경엔 있다)
        return out
    today = _dt.date(2026, 12, 8)
    listing = pd.DataFrame({"Code": ["000010", "000020", "000030"], "Name": ["가", "나", "다"],
                            "Market": ["KOSPI"] * 3, "Close": ["-", "-", "-"], "Marcap": [None, None, None],
                            "Stocks": [100, 1000, 10]})
    prev = lambda d: (_dt.date(2026, 12, 7), {"000010": 50.0, "000020": 1.0, "000030": 900.0})  # noqa: E731
    df, src = I.fill_marcap(listing, today, prev)
    caps = dict(zip(df["Code"], df["Marcap"]))
    if caps != {"000010": 5000.0, "000020": 1000.0, "000030": 9000.0} or "12/7 종가" not in src:
        out.append(f"  [한국 시총] 장중 빈 목록을 직전 거래일 종가×상장주식수로 채우지 않습니다: {caps} · {src}")
    if list(df.sort_values("Marcap", ascending=False)["Code"]) != ["000030", "000010", "000020"]:
        out.append("  [한국 시총] 채운 시총으로 순위를 매기지 않습니다")
    full = listing.assign(Close=[10, 20, 30], Marcap=[1000, 20000, 300])
    df2, src2 = I.fill_marcap(full, today, lambda d: None)
    if src2 != "KRX 목록" or list(df2["Marcap"]) != [1000, 20000, 300] or list(df2["Shares"]) != [100, 1000, 10]:
        out.append(f"  [한국 시총] 정상 목록은 그대로 써야 합니다: {src2}")
    df3, src3 = I.fill_marcap(listing.assign(Close=[1, 2, 3]), today, lambda d: None)
    if src3 != "오늘 종가×상장주식수" or list(df3["Marcap"]) != [100, 2000, 30]:
        out.append(f"  [한국 시총] 종가만 있으면 종가×상장주식수로 채워야 합니다: {src3}")
    df4, src4 = I.fill_marcap(listing, today, lambda d: None)
    if len(df4) != 3 or "못해" not in src4:
        out.append(f"  [한국 시총] 채울 길이 없으면 종목을 버리지 말고 경고해야 합니다: {len(df4)}개 · {src4}")
    return out


def check_investor_coverage() -> list[str]:
    """2026-12-14 사용자 질문('삼성바이오로직스 같은 대형주가 왜 추천에 없나, 누락 아닌가')에서 찾은 것들.
    ① 12-11·12 실행: 거래소 목록이 404·오류로 실패해 한국 종목 0개 — 페이지는 '통과한 종목이 없다'고 잘못 적었다.
    ② 한국 PER 을 PBR÷ROE 로만 계산해 자본이 줄어든 회사(인적분할)가 실제보다 비싸게 나왔다.
    ③ 빠진 대형주의 이유를 페이지에서 볼 수 없었다. ④ 예약이 8~17시간 늦어 장중·주말에 돌았다."""
    import re
    import datetime as _dt
    import investor_rules as R
    import investors as I
    import investors_due as D
    out = []
    # ① 목록 실패 → 같은 출처 저장본으로
    def boom():
        raise ValueError("Failed to load data")
    df, src = I.krx_listing(_dt.date(2026, 12, 12), reader=boom,
                            cached=lambda d: (_dt.date(2026, 12, 11), ["저장본"]))
    if df != ["저장본"] or "12/11" not in src or "ValueError" not in src:
        out.append(f"  [한국 목록] 거래소 목록이 실패하면 저장본을 써야 합니다: {src}")
    try:
        I.krx_listing(_dt.date(2026, 12, 12), reader=boom, cached=lambda d: None)
        out.append("  [한국 목록] 저장본도 없는데 조용히 넘어갑니다 — 실패로 알려야 합니다")
    except RuntimeError:
        pass
    df2, src2 = I.krx_listing(_dt.date(2026, 12, 12), reader=lambda: ["정상"], cached=lambda d: None)
    if df2 != ["정상"] or src2 != "KRX 목록":
        out.append(f"  [한국 목록] 정상 목록을 그대로 쓰지 않습니다: {src2}")
    # ① 페이지 — 0종목인 날은 '데이터를 받지 못함'
    res = {"stats": {"KR": {"ok": 0, "error": "종목 목록 실패(HTTPError)"}, "US": {"ok": 503}}}
    if not I.market_failed(res, "KR") or I.market_failed(res, "US"):
        out.append("  [데이터 실패] 0종목 시장을 알아보지 못합니다")
    if "통과한 종목이 없다는 뜻이 아닙니다" not in I.failed_text(res, "KR") or "HTTPError" not in I.failed_text(res, "KR"):
        out.append("  [데이터 실패] 안내 문구에 원인·'통과 종목 없음이 아님'이 빠졌습니다")
    if "⚠️" not in I.render_data_alert(res) or I.render_data_alert({"stats": {"KR": {"ok": 150}, "US": {"ok": 503}}}):
        out.append("  [데이터 실패] 맨 위 경고가 실패한 날에만 나와야 합니다")
    # ② 한국 PER = 시가총액 ÷ 최근 4분기 순이익(지배주주)
    base = {"t": "X.KS", "code": "X", "name": "x", "mkt": "KR", "mcap": None, "shares": 10.0}
    info = {"currentPrice": 100.0, "returnOnEquity": 0.2, "netIncomeToCommon": 50.0,
            "financialCurrency": "KRW", "currency": "KRW"}
    r = I.build_row(base, info, {"equity": 400.0})
    if abs((r.get("per") or 0) - 20.0) > 1e-9:
        out.append(f"  [한국 PER] 시가총액÷순이익(20배)이어야 합니다: {r.get('per')}")
    r_loss = I.build_row(base, dict(info, netIncomeToCommon=-5.0, returnOnEquity=-0.01), {"equity": 400.0})
    if r_loss.get("per") is not None:
        out.append(f"  [한국 PER] 적자인데 PER 이 나옵니다: {r_loss.get('per')}")
    # ③ 대형주 판정 — 삼성바이오로직스(12-14 실제 값)처럼 비싸고 1년 하락한 대형주
    def row(t, name, mcap, **kw):
        base_r = {"t": t, "code": t, "name": name, "mkt": "KR", "mcap": mcap, "per": 12.0, "pbr": 1.2, "roe": 10.0,
                  "debt": 50.0, "opm": 10.0, "rev_g": 5.0, "eps_g": 5.0, "fcf_y": 3.0, "chg52": 5.0, "vs50": 1.0,
                  "vs200": 1.0, "off_hi": -5.0, "off_lo": 30.0, "beta": 1.0, "sector": "Industrials"}
        base_r.update(kw)
        return base_r
    bio = row("BIO", "바이오", 7e13, per=42.3, pbr=9.9, roe=16.7, opm=43.6, debt=48.0, rev_g=18.5, eps_g=-31.8,
              fcf_y=1.9, chg52=-18.3, vs50=10.7, vs200=4.7, off_hi=-23.5, off_lo=32.2, beta=0.17, sector="Healthcare")
    strong = [row(f"S{i}", f"성장{i}", 1e13, rev_g=60.0, opm=60.0, roe=30.0, sector="Technology") for i in range(3)]
    goog = [row("GOOGL", "Alphabet Inc. (Class A)", 9e13), row("GOOG", "Alphabet Inc. (Class C)", 9e13)]
    rows = [bio] + strong + goog + [row(f"Z{i}", f"보통{i}", 1e11) for i in range(10)]
    ctx = R.market_ctx(rows) | {"y10": 3.6}
    picks = {"fisher": [{"t": x["t"]} for x in strong]}
    got = R.bigcap_review(rows, picks, {}, ctx, n=4)
    names = [x["name"] for x in got]
    if sum(1 for n_ in names if n_.startswith("Alphabet")) != 1:
        out.append(f"  [대형주] 같은 회사의 두 주식(알파벳 A·C)을 한 번만 보여야 합니다: {names}")
    b = next((x for x in got if x["t"] == "BIO"), None)
    if not b:
        out.append(f"  [대형주] 시가총액 상위 종목이 빠졌습니다: {names}")
        return out
    v = {x["pid"]: x for x in b["verdicts"]}
    if v["fisher"]["state"] != "rank" or v["fisher"].get("rank") != 4 or "4위" not in v["fisher"]["why"]:
        out.append(f"  [대형주] 피셔 기준은 통과·4위로 밀린 것을 '순위 밖'으로 보여야 합니다: {v['fisher']}")
    if v["graham"]["state"] != "fail" or v["graham"].get("kind") != "비싸서":
        out.append(f"  [대형주] 그레이엄 탈락 이유가 '비싸서'가 아닙니다: {v['graham']}")
    if v["soros"]["state"] != "fail" or v["soros"].get("kind") != "주가 흐름":
        out.append(f"  [대형주] 소로스 탈락(1년 하락)이 '주가 흐름'이 아닙니다: {v['soros']}")
    if set(v) != set(R.SCREENS) or len(v) != 11:
        out.append("  [대형주] 종목을 고르는 11명만 모두 보여야 합니다(달리오·보글은 종목을 고르지 않는다)")
    for x in got:                       # '9위인데 15위 안만 고른다'며 떨어뜨리면 앞뒤가 맞지 않는다(2026-12-27 삼성전자)
        w = next(y for y in x["verdicts"] if y["pid"] == "simons")
        k = re.search(r"가운데 (\d+)위 — (\d+)위 안만", w["why"])
        if w["state"] == "fail" and (not k or int(k[1]) <= int(k[2])):
            out.append(f"  [대형주] 사이먼스는 점수가 몇 위라 떨어졌는지 맞게 적어야 합니다: {x['t']} {w}")
    s0 = next(x for x in R.bigcap_review(rows, picks, {}, ctx, n=10) if x["t"] == "S0")
    if {x["pid"]: x for x in s0["verdicts"]}["fisher"]["state"] != "pick":
        out.append("  [대형주] 그 거장이 고른 종목은 '골랐음'이어야 합니다")
    # 값이 빈 종목·금융업 — '부채비율 — — 80% 를 넘어요'처럼 넘었다고 적지 않는다(2026-12-14 SK스퀘어·삼성생명)
    blank = {"t": "E", "name": "빈", "mkt": "KR", "mcap": 1e12}
    # 앞 기준(PER·PEG·PBR·고점 대비)은 다 통과해 부채 단계에 닿는 금융사
    fin = row("F", "금융", 1e12, sector="Financial Services", debt=None, fcf_y=None, eps_g=15.0, pbr=0.8,
              off_hi=-30.0)
    for pid in R.SCREENS:
        w = R.fail_reason(pid, blank, ctx)
        if "— —" in w or "(—)" in w:
            out.append(f"  [빈 값] {pid}: 값이 없는데 기준을 넘었다고 적습니다 — '{w}'")
    for pid in ("graham", "lynch", "klarman", "marks"):
        w = R.fail_reason(pid, fin, ctx)
        if "금융업" not in w or R.why_kind(w) != "금융업이라 제외":
            out.append(f"  [금융업] {pid}: 부채비율을 일부러 비운 금융업을 그대로 설명하지 않습니다 — '{w}'")
    page = I.render_bigcaps({"bigcaps": {"KR": got, "US": []}, "stats": {"KR": {"ok": 16}, "US": {"ok": 0}}})
    if "순위 밖" not in page or "거장별 판정 보기" not in page or "통과한 종목이 없다는 뜻이 아닙니다" not in page:
        out.append("  [대형주] 판정 칸(순위 밖·거장별 판정·데이터 실패 안내)이 그려지지 않습니다")
    # ④ 장 마감 뒤 한 번 — 늦게 온 예약이 저녁 페이지를 아침 장중 값으로 덮지 않게
    K = D.KST
    if D.last_close(_dt.datetime(2026, 12, 12, 9, 48, tzinfo=K)) != _dt.datetime(2026, 12, 11, 15, 40, tzinfo=K):
        out.append("  [실행 시점] 토요일의 '마지막 장 마감'이 금요일 15:40 이 아닙니다")
    if D.due(_dt.datetime(2026, 12, 15, 9, 48, tzinfo=K), _dt.datetime(2026, 12, 14, 18, 30, tzinfo=K)):
        out.append("  [실행 시점] 전날 장 마감 뒤 페이지가 있는데 아침에 다시 만듭니다(장중 값으로 덮어씀)")
    if not D.due(_dt.datetime(2026, 12, 15, 16, 5, tzinfo=K), _dt.datetime(2026, 12, 14, 18, 30, tzinfo=K)):
        out.append("  [실행 시점] 오늘 장 마감 뒤인데 다시 만들지 않습니다")
    if not D.due(_dt.datetime(2026, 12, 15, 9, 48, tzinfo=K), _dt.datetime(2026, 12, 14, 18, 30, tzinfo=K), True):
        out.append("  [실행 시점] 한쪽 시장을 통째로 못 받은 페이지는 다시 만들어야 합니다")
    from pathlib import Path as _P
    wf = (_P(__file__).resolve().parent.parent / ".github/workflows/investors.yml").read_text(encoding="utf-8")
    for need in ("workflow_run:", '"Build report archive"', "investors_due.py", "needs: due",
                 "needs.due.outputs.run == 'true'", "steps.again.outputs.run == 'true'"):
        if need not in wf:
            out.append(f"  [워크플로] {need} 가 없습니다 — 예약이 늦으면 장중·주말에 돌아 한국 종목이 빠집니다")
    return out


def check_tech_section() -> list[str]:
    """마지막 칸 — 최근 상장 기술 스타트업 중 저평가 후보: 스타트업 판정·저평가 근거·해자 등급으로 고르기,
    거장별 판정과 이유, 화면(2026-12-08 사용자 요청: '지금 상장한 스타트업 중 저평가된 곳')."""
    import investors as I
    import investor_rules as R
    out = []
    st = dict(_inv_row("S1", rev_g=60.0, per=20.0, eps_g=40.0, sector="Technology"), founded=2015, ps=4.0, emp=800)
    old = dict(st, t="S2", founded=1972)                                   # 오래된 회사의 이전 상장
    dept = dict(st, t="S3", founded=None, dept="기술성장기업부")              # 설립 연도 모름 — 소속부로 인정
    big = dict(st, t="S4", emp=22000)                                      # 대기업에서 떼어 낸 회사
    slow = dict(st, t="S5", rev_g=8.0)                                     # 성장 부족
    fin = dict(st, t="S6", sector="Financial Services")
    got = [r["t"] for r in R.startup_candidates([st, old, dept, big, slow, fin], 2026)]
    if got != ["S1", "S3"]:
        out.append(f"  [스타트업 후보] 설립 연도·소속부·직원 수·성장·금융 제외가 틀립니다: {got}")
    sig = R.undervalue_signals(dict(st, vs_first=-35.0))
    if len(sig) != 3 or "PEG 0.50" not in sig[0] or "PSR 4.0배" not in sig[1] or "35% 낮아요" not in sig[2]:
        out.append(f"  [저평가 근거] PEG·PSR÷성장률·첫날 대비 근거가 틀립니다: {sig}")
    if R.undervalue_signals(dict(st, per=80.0, ps=12.0, vs_first=-5.0)):
        out.append("  [저평가 근거] 비싼데(PEG 2·PSR 12배·첫날 대비 -5%) 저평가 근거를 붙였습니다")
    # 성장률은 50%까지만 — '+260% 성장이니 PSR 9.9배도 싸다'가 되면 안 된다(2026-12-08 파이어플라이)
    hot = dict(st, per=None, ps=9.9, rev_g=260.0, vs_first=-65.0)
    if R.value_signal(hot) or any("매출 대비" in w for w in R.undervalue_signals(hot)):
        out.append("  [저평가 근거] 급성장(+260%)이라고 PSR 9.9배를 싸다고 봤습니다(성장률 50% 상한)")
    # 첫날보다 많이 내렸다만으로는 후보가 아니다 — 실적 대비 근거(PEG·PSR)가 꼭 있어야
    if R.value_signal(dict(st, per=None, ps=12.0, vs_first=-70.0)):
        out.append("  [저평가 근거] '상장 첫날보다 하락'만으로 저평가 후보로 봤습니다")
    if not R.value_signal(dict(st, per=None, ps=1.1, rev_g=88.0)):
        out.append("  [저평가 근거] 적자여도 매출 대비 싸면(PSR 1.1배·성장 +88%) 후보여야 합니다")
    a = dict(st, t="A", signals=["x"], rev_g=30.0)
    b = dict(st, t="B", signals=["x", "y"], rev_g=20.0)
    c = dict(st, t="C", signals=["x"], rev_g=90.0)
    d = dict(st, t="D", signals=[])                                        # 근거 없음
    e = dict(st, t="E", signals=["x", "y", "z"])                           # AI 평가 없음
    profs = {"A": {"moat_level": "독보적", "src": "ai", "origin": "창업"},
             "B": {"moat_level": "강함", "src": "ai", "origin": "창업"},
             "C": {"moat_level": "강함", "src": "ai", "origin": "창업"},
             "D": {"moat_level": "독보적", "src": "ai", "origin": "창업"},
             "E": {"moat_level": "독보적", "src": "rule", "origin": "창업"}}
    if [r["t"] for r in R.select_startups([a, b, c, d, e], profs)] != ["B", "A", "C"]:
        out.append("  [스타트업 선택] 근거 많은 순 → 해자(독보적>강함) → 성장 순, AI 평가·근거 없는 곳은 빼야 합니다")
    # 대기업 분사·합작·오래된 회사는 스타트업이 아니다(INNIO = GE 가스엔진 사업) — AI 소개의 '출신'으로 거른다
    profs2 = dict(profs, B=dict(profs["B"], origin="분사·합작"), C=dict(profs["C"], origin="확인 필요"))
    if [r["t"] for r in R.select_startups([a, b, c], profs2)] != ["A"]:
        out.append("  [스타트업 선택] 창업 출신으로 확인되지 않은 회사(분사·합작·확인 필요)를 골랐습니다")
    # 재무 통화(엔)와 거래 통화(달러)가 다르면 PSR 을 믿을 수 없다(PayPay PSR 0.02배)
    if R.startup_candidates([dict(st, t="JP", cur_ok=False)], 2026):
        out.append("  [스타트업 후보] 재무·거래 통화가 다른 회사를 후보로 넣었습니다")
    base_us = {"t": "PAYP", "code": "PAYP", "name": "PayPay", "mkt": "US"}
    jp = I.build_row(base_us, {"currentPrice": 20.0, "marketCap": 2e10, "totalRevenue": 4e11, "financialCurrency": "JPY",
                               "currency": "USD"}, {})
    usd = I.build_row(base_us, {"currentPrice": 20.0, "marketCap": 2e10, "totalRevenue": 4e9, "financialCurrency": "USD",
                                "currency": "USD"}, {})
    if jp.get("ps") is not None or jp.get("cur_ok") or usd.get("ps") != 5.0:
        out.append(f"  [PSR 통화] 통화가 다르면 PSR 을 비우고, 같으면 시총÷매출이어야 합니다: {jp.get('ps')} / {usd.get('ps')}")
    for summ, want in (("The company was founded in 2015 and is headquartered in Seoul.", 2015),
                       ("It was incorporated in 2017. Formerly founded in 2009 as X.", 2009), ("", None)):
        if I.founded_year(summ) != want:
            out.append(f"  [설립 연도] '{summ[:30]}' → {I.founded_year(summ)} (기대 {want})")
    today = __import__("datetime").date(2026, 12, 8)
    # 한국 최근 상장 — 3년 안·한 달 지난 보통주, 스팩·지주·금융업·소형주 제외, 코스닥 글로벌 포함, 최근 상장 순
    try:
        import pandas as pd
    except ImportError:
        pd = None
    if pd is not None:
        lst = pd.DataFrame({
            "Code": ["000010", "000020", "000030", "000040", "000050", "000060", "000070", "000071"],
            "Name": ["로봇스타트업", "옛날상장", "가나스팩1호", "다라홀딩스", "마바보험", "작은회사", "글로벌바이오", "우선주"],
            "Market": ["KOSDAQ", "KOSPI", "KOSDAQ", "KOSPI", "KOSPI", "KOSDAQ", "KOSDAQ GLOBAL", "KOSPI"],
            "Dept": ["기술성장기업부", None, "SPAC(소속부없음)", None, None, "벤처기업부", "우량기업부", None],
            "Marcap": [5e11, 9e11, 2e11, 3e12, 2e12, 5e10, 8e11, 9e11], "Shares": [1e7] * 8})
        desc = pd.DataFrame({
            "Code": list(lst["Code"]),
            "ListingDate": pd.to_datetime(["2025-05-02", "2019-01-01", "2025-01-01", "2025-11-24", "2025-03-14",
                                           "2025-06-01", "2024-02-01", "2025-01-01"]),
            "Industry": ["특수 목적용 기계 제조업", "전자부품", "기타 금융업", "기타 금융업", "보험업", "소프트웨어",
                         "의약품 제조업", "전자부품"]})
        kr = I.kr_ipo_universe(today, listing=lst, desc=desc)
        if [b_["t"] for b_ in kr] != ["000010.KQ", "000070.KQ"] or kr[0]["dept"] != "기술성장기업부" \
                or kr[0]["listed"] != "2025-05-02":
            out.append(f"  [한국 최근 상장] 거르기·순서·소속부가 틀립니다: {[(b_['t'], b_.get('dept')) for b_ in kr]}")
    # 미국 최근 상장 — 야후 종목 찾기의 첫 거래일로. 한 달 안·3년 넘은 상장, 스팩·유닛·펀드·금융사, 우선주(-P)는 뺀다
    import contextlib
    import io
    import tempfile
    from pathlib import Path

    def q(t, name, day, **kw):
        ms = __import__("datetime").datetime.fromisoformat(day + "T14:30+00:00").timestamp() * 1000
        return {"symbol": t, "longName": name, "quoteType": "EQUITY", "firstTradeDateMilliseconds": ms, **kw}
    quotes = [q("ANT", "Anthropic, PBC", "2026-11-19"), q("SIND", "Sindri, Inc./TX", "2026-06-26"), q("KPETU", "K Pet Corp", "2026-06-24"), q("ALPX", "Alpha X Acquisition Corp", "2026-06-25"),
              q("OLD", "Old Corp", "2023-06-01"), q("RDDT", "Reddit, Inc.", "2024-03-21"), q("BK-PA", "Some Preferred", "2025-01-02"), q("NBNK", "New Bancorp", "2025-01-02"),
              q("ETFX", "Some ETF", "2025-01-02", quoteType="ETF"), {"symbol": "NODT", "longName": "No Date Inc"}]
    saved, err = I.US_NEW, io.StringIO()

    def gone(_cap):
        raise TimeoutError("응답 없음")
    try:
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(err):
            I.US_NEW = Path(tmp) / "us_new.json"
            none, nst = I.us_ipo_universe(today, quotes=gone)
            us, ust = I.us_ipo_universe(today, quotes=lambda cap: quotes)
            again, ast = I.us_ipo_universe(today + __import__("datetime").timedelta(days=1), quotes=gone)
            empty, est = I.us_ipo_universe(today, quotes=lambda cap: [])
            late, _ = I.us_ipo_universe(__import__("datetime").date(2027, 4, 1), quotes=gone)
    finally:
        I.US_NEW = saved
    if [(b_["t"], b_["name"], b_["listed"]) for b_ in us] != [("SIND", "Sindri", "2026-06-26"), ("RDDT", "Reddit", "2024-03-21")] or ust != {"seen": 10}:
        out.append(f"  [미국 최근 상장] 거르기·이름·순서가 틀립니다: {us} · {ust}")
    if none or "saved" in nst or again != us or ast.get("saved") != "2026-12-08" or empty != us or est.get("saved") != "2026-12-08" or [b_["t"] for b_ in late] != ["SIND"]:
        out.append(f"  [미국 최근 상장] 목록을 못 받은 날은 마지막 목록(3년 지난 것은 빼고)을 써야 합니다: {[b_['t'] for b_ in again]} {ast} · {[b_['t'] for b_ in late]}")
    # 상장 첫날 종가(분할 조정) 대비
    rows_fc = [dict(st, t="F", price=60.0, listed="2025-03-28")]

    class _H:
        def __init__(self, v):
            self.v = v

        def __len__(self):
            return len(self.v)

        def __getitem__(self, k):
            import types
            return types.SimpleNamespace(dropna=lambda: types.SimpleNamespace(iloc=self.v))
    I.first_closes(rows_fc, hist=lambda t, a, b: _H([100.0, 98.0]))
    if abs(rows_fc[0].get("vs_first", 0) + 40.0) > 1e-9:
        out.append(f"  [첫날 대비] 상장 첫날 종가 대비 계산이 틀립니다: {rows_fc[0].get('vs_first')}")
    r = _inv_row("X", per=35.0, pbr=12.0, roe=45.0, opm=40.0, debt=30.0, rev_g=60.0, eps_g=80.0, fcf_y=2.0,
                 ev_ebitda=25.0, chg52=90.0, vs50=5.0, vs200=25.0, off_hi=-5.0, off_lo=120.0, net_cash=True, price=100.0)
    ctx = {"median_per": 20.0, "y10": 5.0, "simons_top": {"X"}}
    v = {p["id"]: R.verdict(p["id"], r, ctx) for p in R.INVESTORS}
    if v["graham"] != (False, "PER 35.0배 — 10배 상한보다 비싸요") or v["fisher"][0] is not True \
            or v["dalio"][0] is not None or v["simons"][0] is not True:
        out.append(f"  [거장 판정] 통과·탈락·해당 없음 판정이나 이유가 틀립니다: {v['graham']} / {v['fisher']}")
    if any(not why for _, why in v.values()):
        out.append("  [거장 판정] 이유가 빈 판정이 있습니다")
    # PER 이 비었을 때 — 흑자 회사를 '적자'라고 하지 않는다(2026-12-08 HD현대일렉트릭, ROE 41%·시총 결측)
    gap = dict(r, per=None, pbr=None, roe=41.0)
    loss = dict(r, per=None, pbr=0.8, roe=-5.0)
    for pid in ("graham", "buffett", "munger", "templeton"):
        w_gap, w_loss = R.fail_reason(pid, gap, ctx), R.fail_reason(pid, loss, ctx)
        if pid in ("graham", "templeton") and ("데이터 없음" not in w_gap or "적자" in w_gap):
            out.append(f"  [거장 판정] {pid}: PER 값이 없는 흑자 회사 이유가 틀립니다: {w_gap}")
        if "—  —" in w_gap or "— —" in w_gap or "— —" in w_loss:
            out.append(f"  [거장 판정] {pid}: 빈 값 '—' 을 숫자처럼 비교했습니다: {w_gap} / {w_loss}")
    if "적자" not in R.fail_reason("graham", loss, ctx):
        out.append(f"  [거장 판정] 적자 회사는 '적자라 PER 을 계산할 수 없어요'여야 합니다: {R.fail_reason('graham', loss, ctx)}")
    if "데이터 없음" not in R.fail_reason("klarman", dict(r, pbr=None), ctx):
        out.append("  [거장 판정] 클라만: PBR 이 없을 때 '비싸요'라고 하면 안 됩니다")
    res = {"tech": {"KR": [], "US": [{"t": "X", "name": "Xcorp", "code": "X",
                                      "m": dict(R.metrics_of(dict(r, mkt="US")), ps=3.2, vs_first=-35.0),
                                      "verdicts": [{"pid": p, "ok": ok_, "why": why} for p, (ok_, why) in v.items()],
                                      "macro": "AI·반도체 고평가 논란 중", "listed": "2025-03-28", "founded": 2017,
                                      "dept": None, "loss": False,
                                      "signals": ["매출 대비 싸요 — PSR 3.2배인데 매출은 1년 새 +60%"]}]},
           "profiles": {"X": {"what": "AI 반도체 설계", "position": "선두권", "moat": "생태계", "moat_level": "독보적",
                              "src": "ai"}},
           "issues": {}, "market": {"S&P500": {"date": "2026-12-07"}}}
    html = I.render_tech(res)
    if "종목을 고르지 않아요" in html:
        out.append("  [기술 화면] 종목을 고르지 않는 달리오·보글은 종목마다 되풀이해 적지 않아야 합니다")
    for need in ("최근 상장 기술 스타트업", "거장별로 보면 (통과 4 · 탈락 7)", "✅ 통과", "❌ 탈락",
                 "PER 35.0배 — 10배 상한보다 비싸요", "통과시킨 사람", "막아선 까닭", 'class="bg-faces"', "독보적", "투자 권유가 아니라", "🌐 AI·반도체",
                 "2025.03.28 상장", "2017년 설립", "왜 저평가 후보인가", "PSR 3.2배", "상장 첫날 대비 -35%", "조심할 점",
                 "보호예수"):
        if need not in html:
            out.append(f"  [기술 화면] '{need}' 가 없습니다")
    if I.render_tech({"tech": {"KR": [], "US": []}}):
        out.append("  [기술 화면] 고른 회사가 없으면 칸을 숨겨야 합니다")
    # 카드마다 늘 같은 사람(그레이엄·버핏)을 예로 들면 복붙처럼 읽힌다(2026-12-27) — 판정이 똑같은 네 회사라도 네 사람이 나와야 한다
    four = I.render_tech(dict(res, tech={"KR": [], "US": res["tech"]["US"] * 4}))
    who = __import__("re").findall(r"막아선 까닭</b> (\S+) —", four)
    if len(who) != 4 or len(set(who)) != 4:
        out.append(f"  [기술 화면] 막아선 사람을 돌아가며 들어야 합니다: {who}")
    # 빈 칸의 까닭을 사실대로 — 목록을 못 받은 날과 조건을 채운 곳이 없는 날은 다르다(2026-12-18~23 미국 칸이 '없습니다'로만 나왔다)
    for what, stat, need, never in (("목록 실패", {"US": {"listed": 200}}, "목록을 받지 못해", "모두 채운 회사가 없습니다"),
                                    ("해당 없음", {"KR": {"listed": 120}, "US": {"listed": 200}}, "모두 채운 회사가 없습니다", "목록을 받지 못해")):
        page = I.render_tech(dict(res, startup_stat=stat))
        if need not in page or never in page:
            out.append(f"  [기술 화면] {what}: '{need}' 라고 적어야 합니다")
    # 숫자는 통과해도 그 거장이 이슈로 보류하는 종목이면 '보류' — 거장별 카드의 보류와 같아야 한다(엔비디아 사례)
    acct = [{"cat": "회계", "sev": "high", "text": "분기보고서 제출을 연기하고 재무보고에 중대한 결함이 있다고 밝힘.",
             "date": "2026-12-06", "url": "https://example.com/a", "source": "한겨레", "kind": "news"}]
    tv = {p["id"]: R.tech_verdict(p["id"], r, ctx, acct) for p in R.INVESTORS}
    if not (tv["fisher"].get("hold") and tv["fisher"]["ok"] is False and "회계 이슈로 보류" in tv["fisher"]["why"]):
        out.append(f"  [기술 판정] 숫자는 통과해도 회계 이슈면 피셔는 보류여야 합니다: {tv['fisher']}")
    if tv["simons"]["ok"] is not True or tv["simons"].get("hold"):
        out.append("  [기술 판정] 시몬스는 뉴스를 읽지 않으니 이슈가 있어도 통과 그대로여야 합니다")
    if tv["graham"].get("hold") or tv["graham"]["why"] != v["graham"][1]:
        out.append("  [기술 판정] 숫자에서 이미 탈락한 거장은 이슈 보류로 바꾸면 안 됩니다")
    if R.tech_verdict("fisher", r, ctx, None) != {"pid": "fisher", "ok": True, "why": v["fisher"][1]}:
        out.append("  [기술 판정] 이슈가 없으면 숫자 판정 그대로여야 합니다")
    for pid in ("fisher", "simons"):     # 이슈 원칙이 apply_issues(거장별 카드)와 같은가
        _, holds = R.apply_issues({pid: [{"t": "X", "name": "X"}]}, {"X": acct}, {pid: 1})
        if bool(holds[pid]) != bool(tv[pid].get("hold")):
            out.append(f"  [기술 판정] {pid}: 기술 칸과 거장별 카드의 보류 판단이 다릅니다")
    res["tech"]["US"][0]["verdicts"] = list(tv.values())
    html = I.render_tech(res)
    held = [R.BY_ID[p]["short"] for p, x in tv.items() if x.get("hold")]
    for need in ("⛔ 이슈로 보류", f"이슈로 보류한 사람</b> {', '.join(held)}", f"보류 {len(held)}", "숫자는 통과했습니다"):
        if need not in html:
            out.append(f"  [기술 화면] 보류 표시 '{need}' 가 없습니다")
    if I._topic("버핏") != "은" or I._topic("피셔") != "는" or I._topic("") != "는":
        out.append("  [기술 화면] 주제 조사(은/는)가 받침을 따르지 않습니다")
    return out


def check_us_list_and_lost_market() -> list[str]:
    """2026-12-27: 위키백과가 미국 종목 목록을 한 번 막자 미국 기업이 0곳이 됐고, 한 시간 전까지 멀쩡하던 미국 추천이 화면에서 사라졌다.
    ① 목록은 저장본을 쓰고 일주일에 한 번만 새로 받는다 ② 한 시장을 통째로 못 받은 날에는 지난 화면의 그 시장을 이어 보여 준다."""
    import contextlib
    import copy
    import datetime as dt
    import io
    import json
    import tempfile
    from pathlib import Path
    import deep_dive as V
    import investors as I
    out: list[str] = []
    day, saved = dt.date(2026, 12, 27), I.US_LIST
    full = lambda n=503: [{"code": f"C{i}", "name": f"회사{i}", "sector": "s"} for i in range(n)]              # noqa: E731

    def blocked():
        raise OSError("429 Client Error")
    try:
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as said:
            I.US_LIST = Path(tmp) / "us_list.json"
            try:
                I.us_listing(day, blocked)
                out.append("  [미국 목록] 저장본도 없는데 조용히 넘어갑니다 — 실패로 알려야 합니다")
            except OSError:
                pass
            first = I.us_listing(day, full)
            asked: list[int] = []
            week = I.us_listing(day + dt.timedelta(days=6), lambda: asked.append(1) or full())
            old = I.us_listing(day + dt.timedelta(days=9), blocked)
            short = I.us_listing(day + dt.timedelta(days=9), lambda: full(120))
            stale = I.us_listing(day + dt.timedelta(days=45), blocked)
            fresh = I.us_listing(day + dt.timedelta(days=9), full)
            kept = json.loads(I.US_LIST.read_text(encoding="utf-8"))["date"]
        if len(first[0]) != 503 or asked or len(week[0]) != 503:
            out.append(f"  [미국 목록] 일주일 안에는 저장본만 써야 합니다(새로 물은 수 {len(asked)})")
        if len(old[0]) != 503 or old[1] or len(short[0]) != 503 or "12/27 저장본" not in stale[1] or "::warning::" not in said.getvalue():
            out.append(f"  [미국 목록] 막히거나 덜 받은 날은 저장본으로 이어 가고, 한 달 넘게 묵으면 화면에 알려야 합니다: {old[1]!r} {stale[1]!r}")
        if fresh[1] or kept != "2027-01-05":
            out.append(f"  [미국 목록] 새로 받으면 저장본을 바꿔야 합니다: {kept}")
    finally:
        I.US_LIST = saved
    real = json.loads(saved.read_text(encoding="utf-8"))["rows"]
    uni = {x["t"]: x for x in I.us_universe(600, day, lambda _d: (real, ""))}
    if len(uni) < 495 or "BRK-B" not in uni or any("." in t for t in uni) or uni["AAPL"]["mkt"] != "US" or "browser" in str(I.WIKI_UA).lower() or "Mozilla" in str(I.WIKI_UA):
        out.append(f"  [미국 목록] 저장본은 500곳 안팎, 야후 표기(BRK-B)여야 하고 요청은 제 이름을 밝혀야 합니다: {len(uni)}곳")

    pick = lambda t: {"t": t, "code": t, "name": t, "m": {}}                                                # noqa: E731
    good = {"date": "2026-12-27", "generated_at": "2026-12-27 19:30 KST", "stats": {"KR": {"ok": 150}, "US": {"ok": 503}}, "picks": {"KR": {"buffett": [pick("A.KS")]}, "US": {"buffett": [pick("AAPL")]}}, "holds": {"KR": {}, "US": {"munger": [pick("TSLA")]}},
            "misses": {"KR": {}, "US": {"graham": [1]}}, "ctx": {"KR": {"count": 150}, "US": {"count": 503}}, "consensus": {"KR": [], "US": [1]}, "bigcaps": {"KR": [], "US": [pick("MSFT")]}, "tech": {"KR": [], "US": [pick("NEW")]}, "changes": {"KR": [], "US": [2]},
            "views": {"odds": {"KR": {"n": 1}, "US": {"n": 491}}}, "inside": {"at": "2026-12-27", "KR": {"n": 1}, "US": {"n": 503}}, "profiles": {"AAPL": "사과", "MSFT": "창", "Z": "딴 회사"}, "issues": {"AAPL": ["i"]}}
    lost = {"date": "2026-12-27", "generated_at": "2026-12-27 20:06 KST", "stats": {"KR": {"ok": 150}, "US": {"ok": 0, "error": "종목 목록 실패(HTTPError)"}}, "picks": {"KR": {"buffett": [pick("B.KS")]}, "US": {"buffett": []}}, "holds": {"KR": {}, "US": {}},
            "misses": {"KR": {}, "US": {}}, "ctx": {"KR": {"count": 150}, "US": {"count": 0}}, "consensus": {"KR": [], "US": []}, "bigcaps": {"KR": [], "US": []}, "tech": {"KR": [], "US": []}, "changes": {"KR": [], "US": ["모두 빠짐"]}, "views": {"odds": {"KR": {"n": 1}, "US": {}}},
            "inside": {"at": "2026-12-27", "KR": {"n": 2}}, "profiles": {"B.KS": "비"}, "issues": {}}
    now = copy.deepcopy(lost)
    if not I.market_failed(now, "US") or not I.keep_market(now, good, "US") or I.market_failed(now, "US"):
        out.append("  [지난 결과] 지난 화면에 그 시장이 있으면 이어 붙여야 합니다")
    same = all(now[k]["US"] == good[k]["US"] for k in ("picks", "holds", "misses", "ctx", "consensus", "bigcaps", "tech", "changes"))
    if not same or now["views"]["odds"]["US"] != {"n": 491} or now["inside"]["US"] != {"n": 503} or now["picks"]["KR"] != lost["picks"]["KR"] or now["inside"]["KR"] != {"n": 2} or set(now["profiles"]) != {"AAPL", "MSFT", "B.KS"} or now["issues"] != {"AAPL": ["i"]}:
        out.append("  [지난 결과] 못 받은 시장의 칸만, 그 회사들의 소개와 함께 이어 붙여야 합니다")
    note = I.render_data_alert(now)
    if "12월 27일 19:30에 고른 결과" not in note or "⚠️" in note or "미국" not in note:
        out.append(f"  [지난 결과] 언제 고른 것인지 화면에 적어야 합니다: {note}")
    later = {**copy.deepcopy(lost), "date": "2026-12-29", "generated_at": "2026-12-29 18:50 KST"}
    if not I.keep_market(later, now, "US") or later["stats"]["US"]["kept"] != "2026-12-27 19:30 KST" or later["changes"]["US"]:
        out.append("  [지난 결과] 이틀째 이어 붙여도 처음 고른 때를 적고, '어제와 달라진 것'은 비워야 합니다")
    if I.keep_market({**copy.deepcopy(lost), "date": "2027-01-10"}, now, "US") or I.keep_market(copy.deepcopy(lost), lost, "US") or I.keep_market(copy.deepcopy(lost), {}, "US"):
        out.append("  [지난 결과] 일주일이 지났거나 이어 붙일 것이 없으면 못 받았다고 알려야 합니다")
    # ③ 고를 회사가 없는 날 '오늘의 한 종목' 기록이 지워지면 내일 같은 회사를 또 고른다
    prev = {"dive": {"date": "2026-12-27", "by": "ai", "t": "NVDA"}, "dive_log": [{"date": "2026-12-27", "m": "US", "t": "NVDA", "name": "엔비디아"}]}
    got = V.build({"KR": [], "US": []}, {}, {}, {}, {}, {}, {}, prev, day, only="NVDA")
    if got["dive_log"] != prev["dive_log"] or got["dive"] != prev["dive"]:
        out.append(f"  [한 종목 기록] 새로 만들지 못한 날에는 앞선 글과 기록을 함께 둬야 합니다: {got['dive_log']}")
    return out


def check_issue_is_about_the_company() -> list[str]:
    """2026-12-27: 학생 '릴리 보바(Lilly Bova)' 의 사망 사건 기사가 일라이 릴리의 '높음' 이슈로 붙어, 피셔가 그 종목을 보류했다.
    이름이 흔한 낱말·사람·지명·구장과 같은 회사는 회사를 가리키는 말이 함께 있을 때만 그 회사 이야기로 본다. 기사가 실제로 부르는 이름(구글·디즈니)은 놓치지 않는다."""
    import json
    from pathlib import Path
    import investors as I
    import stock_issues as S
    out: list[str] = []
    rows = json.loads((Path(__file__).resolve().parent.parent / "cache/us_list.json").read_text(encoding="utf-8"))["rows"]
    names = {x["code"].replace(".", "-"): I.us_name(x["name"]) for x in rows}
    if names.get("LLY") != "Eli Lilly" or I.us_name("Home Depot (The)") != "Home Depot" or I.us_name("Alphabet Inc. (Class A)") != "Alphabet Inc. (Class A)":
        out.append(f"  [이름] 표의 이름을 부르는 이름으로 고쳐야 합니다: {names.get('LLY')}")
    cases = [("LLY", "Mother of Glenbrook South student Lilly Bova, fatally shot in March, demands answers", 0), ("LLY", "Eli Lilly sued over insulin prices", 1), ("LLY", "Lilly's obesity pill hits FDA delay", 1), ("LLY", "Lilly shares fall after FTC probe", 1),
             ("ICE", "ICE raids Hyundai plant, hundreds arrested", 0), ("ICE", "Intercontinental Exchange fined by SEC", 1), ("ALL", "ALL eyes on court hearing", 0), ("ALL", "Allstate investigates AI-driven cyberattacks", 1), ("ALL", "Fatal shooting outside Allstate Arena", 0),
             ("TGT", "Police target gang in fraud probe", 0), ("TGT", "Target sued over data breach", 1), ("TGT", "Target stores hit by strike", 1), ("TGT", "Target Corporation settles lawsuit", 1), ("V", "H-1B visa lawsuit filed against rule", 0), ("V", "Visa, Mastercard settle swipe fee lawsuit", 1),
             ("NDAQ", "Nasdaq tumbles as fraud fears hit banks", 0), ("NDAQ", "Nasdaq Inc fined by SEC", 1), ("DOW", "Dow drops 400 points after court ruling", 0), ("DOW", "Explosion at Dow chemical plant", 1), ("NWSA", "Breaking News: court blocks tariff", 0), ("SO", "Southern states sue over rule", 0),
             ("SO", "Southern Company faces lawsuit over Vogtle", 1), ("NVDA", "Why $NVDA fell", 1), ("MU", "MU stock", 0), ("MU", "Micron sued", 1), ("T", "UVA files patent lawsuit against Broadcom, AT&T over Wi-Fi technology", 1), ("USB", "USB flaw lets hackers in", 0), ("AAPL", "Apple faces EU antitrust fine", 1),
             ("AAPL", "Apple orchard fire kills two", 0), ("WAT", "Maxine Waters calls for hearing", 0), ("TYL", "Tyler Robinson indicted", 0), ("FERG", "Ferguson sued over police conduct", 0), ("BKNG", "Booking.com fined in Spain", 1), ("GOOGL", "Google loses antitrust appeal", 1), ("GOOGL", "구글, EU 과징금 5조원", 1),
             ("UPS", "Ups and downs of the court case", 0), ("UPS", "UPS driver strike looms", 1), ("META", "A meta-analysis of fraud studies", 0), ("META", "Meta sued by states over teen harm", 1), ("DIS", "Disney settles lawsuit", 1), ("F", "Harrison Ford testifies in court", 0), ("F", "Ford recalls 1.4 million trucks", 1),
             ("PYPL", "Paypal fined", 1), ("NVDA", "NVIDIA faces probe", 1), ("HIG", "Fire in Hartford kills one", 0), ("HIG", "The Hartford sued", 1)]
    for t, title, want in cases:
        if S.about(t, names.get(t, t), "US", title) != bool(want):
            out.append(f"  [그 회사인가] {t}: '{title}' → {'그 회사입니다' if want else '다른 이야기입니다'}")
    if S.about("000270.KS", "기아", "KR", "기아 타이거즈 투수 음주운전 입건") or not S.about("000270.KS", "기아", "KR", "기아, 美서 엔진 결함 리콜"):
        out.append("  [그 회사인가] 야구단 소식은 회사 이슈가 아닙니다")
    for title in ("Palantir Technologies Insider Sold Shares Worth $1,684,080, According to a Recent SEC Filing", "XRP Accounts for 9% of T. Rowe Price's Crypto ETF: What SEC Filings Reveal", "Allstate late filing triggered Maryland MVA warning emails",
                  "비관론 꺾인 월가와 AI 인프라 수급이 견인하는 안도 랠리 엔비디아 청문회 통과와 AI 자금 조달 우려 완화로 연말 반등이 기대됩니다."):
        if S.rule_issue(title):
            out.append(f"  [낱말 규칙] 이슈가 아닌 글입니다: {title[:50]} → {S.rule_issue(title)}")
    if (S.rule_issue("SEC charges Acme with fraud") or {}).get("sev") != "high" or (S.rule_issue('신용등급 강등…"경영진 감독체계에 결함"') or {}).get("cat") != "지배구조" or (S.rule_issue("Acme files late filing notice for 10-K") or {}).get("cat") != "회계":
        out.append("  [낱말 규칙] 진짜 이슈는 분야까지 맞게 잡아야 합니다")
    return out
