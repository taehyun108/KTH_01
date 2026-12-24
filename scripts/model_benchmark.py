"""후보 모델에 같은 실전 과제(실제 방송 자막 요약)를 시켜 비용·속도·충실도를 비교한다(model-benchmark.yml 전용).

과제: 2026-11-12 삼프로TV 클로징벨 자막 앞부분만 근거로 JSON 요약. 정답 수치는 저점 5,293선·회복 5,300선·종가 근처 5,362선.
평가: ① JSON 이 맞는가 ② 핵심 수치(5,293·5,300·5,362)를 몇 개 살렸는가 ③ 자막에 없는 단위 수치를 지어냈는가(환각)
      ④ 소요 시간 ⑤ 토큰 수. 키 값은 출력하지 않는다(401·403 응답 본문도 — 가려진 키 일부가 들어 있다).
"""
from __future__ import annotations

import json
import os
import re
import sys
import time

import generate_report as g
import transcript_cache
from nvidia_models import PROBE_CANDIDATES

KEYS = ("5293", "5300", "5362")
# NVIDIA 후보는 nvidia_models.PROBE_CANDIDATES 와 같다(카탈로그에서 수시로 은퇴하므로 한 곳에서만 고친다).
NVIDIA = list(PROBE_CANDIDATES)
GEMINI = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash", "gemini-flash-lite-latest", "gemini-2.5-flash-lite"]


def prompt(text: str) -> str:
    return ("아래는 한국 증시 마감 방송의 자막 앞부분이다. 자막에 <실제로 나온> 내용만으로 JSON 한 개만 출력하라.\n"
            '{"title": "제목", "summary": "3문장 요약", "numbers": ["자막에 나온 수치 그대로"]}\n'
            "자막에 없는 수치·지수는 절대 만들지 마라.\n\n--- 자막 ---\n" + text)


def chat(url: str, key: str, model: str, p: str,
         extra: dict | None = None) -> tuple[str, int, int]:
    import requests
    body = {"model": model, "messages": [{"role": "user", "content": p}],
            "max_tokens": 2000, "temperature": 0.4}
    hdr = {"Authorization": f"Bearer {key}", "Content-Type": "application/json", **(extra or {})}
    r = requests.post(url, headers=hdr, json=body, timeout=90)
    if r.status_code != 200:
        body_txt = "" if r.status_code in (401, 403) else r.text[:120]
        raise RuntimeError(f"HTTP {r.status_code} {body_txt}".replace("\n", " "))
    try:
        j = r.json()
    except ValueError:
        raise RuntimeError(f"HTTP {r.status_code} JSON 아님 type={r.headers.get('content-type')} "
                           f"body={r.text[:100]!r}") from None
    u = j.get("usage", {})
    return j["choices"][0]["message"]["content"], u.get("prompt_tokens", 0), u.get("completion_tokens", 0)


def gemini_call(key: str, model: str, p: str) -> tuple[str, int, int]:
    from google import genai
    client = genai.Client(api_key=key)
    r = client.models.generate_content(model=model, contents=p)
    u = getattr(r, "usage_metadata", None)
    return r.text or "", getattr(u, "prompt_token_count", 0) or 0, getattr(u, "candidates_token_count", 0) or 0


def judge(raw: str, text: str) -> str:
    try:
        data = json.loads(g._strip_fences(raw))
    except ValueError:
        return "JSON✗"
    flat = json.dumps(data, ensure_ascii=False).replace(",", "")
    got = sum(1 for k in KEYS if k in flat)
    bad = g.unsupported_numbers(data, {"title": "", "description": ""}, text)
    return f"JSON✓ 핵심수치 {got}/3 환각 {len(bad)}건{bad[:4] if bad else ''}"


def run(label: str, fn, text: str, model: str) -> None:
    t = time.time()
    try:
        raw, tin, tout = fn()
    except Exception as exc:  # noqa: BLE001
        print(f"  {label:42} 실패 — {exc.__class__.__name__}: {str(exc)[:110]}")
        return
    print(f"  {label:42} {time.time() - t:5.1f}s in{tin:>5} out{tout:>5}  {judge(raw, text)}")


# ── 자막 레이어 검증(BENCH_ONLY=video) ────────────────────────────────────
# 제작 코드(analyze_video_direct·transcript_seen·triage)를 그대로 불러, 실제 영상에서
#   ① 자막을 끝까지 봤는지(마지막 시각 vs 영상 길이) ② 대사 없는 영상을 걸러 내는지 ③ 토큰·시간을 본다. 발행은 하지 않는다.
#   2026-12-22 비교: 58분 방송 화면+음성 132,035토큰 → 자막 레이어는 프롬프트 글자(4,511)만 집계. 첫 문장·수치가
#   음성을 직접 들은 결과와 일치했다. 자막은 집계에 안 잡히므로 토큰이 아니라 시각으로 확인한다.
VIDEO_IDS = ("uREkIhVVSZ4", "6SgzwJZfbMs", "RRn7ow_21-0", "2rocAWYXcWA", "6c8jHj2DKCM", "1LNMj18szMU",
             "B3AwHHuJQJU", "obBCXRlD8H8", "PXyGknur4tc", "lWMK10yBxRw",
             "jwArGSpUHZk", "WTF-5kgcHC4", "minKP7pAnW8", "iXBTmTh0kkM")
VIDEO_SILENT = ("aqz-KE-bpKQ", "LXb3EKWsInQ")      # 대사 없는 애니메이션·풍경 영상 — 자막이 없어야 정상


def _safe(msg: object) -> str:
    return re.sub(r"AIza[\w-]+", "(키)", " ".join(str(msg).split()))


def video_check() -> None:
    from concurrent.futures import ThreadPoolExecutor
    import triage
    import yt_meta
    # 'video:아이디,아이디' 로 골라 볼 수 있다. 비우면 위 목록 전부.
    picked = os.getenv("BENCH_ONLY", "").partition(":")[2]
    ids = [x for x in re.split(r"[,\s]+", picked) if x] or [*VIDEO_IDS, *VIDEO_SILENT]
    info = yt_meta.fetch(ids)
    metas = [{"video_id": v, "channel": "", **info.get(v, {})} for v in ids if v in info]
    print(f"[자막 레이어 검증] 메타 {len(metas)}/{len(ids)}건")
    scores = triage.rank(metas)

    def one(m: dict) -> str:
        t = time.time()
        head = f"■ {m['video_id']} {(m.get('duration') or 0) / 60:.0f}분 선별 {scores.get(m['video_id'], '-')}점 {m['title'][:46]}"
        try:
            d = g.analyze_video_direct(m, layer="transcript")
        except Exception as exc:  # noqa: BLE001
            return f"{head}\n    실패 {time.time() - t:.0f}s — {_safe(exc)[:260]}"
        ev = d.get("evidence") if isinstance(d.get("evidence"), dict) else {}
        ok = g.transcript_seen(d, m.get("duration"))
        flat = " ".join(g._all_strings({k: v for k, v in d.items() if k != "evidence"}))
        ends = re.findall(r"([가-힣]{2})[.?!]", flat)
        nida = sum(e == "니다" for e in ends) / max(1, len(ends))
        ov = d.get("overview") if isinstance(d.get("overview"), dict) else {}
        return (f"{head}\n    {'확인됨' if ok else '✗ 자막 흔적 없음'} {time.time() - t:.0f}s 마지막 시각 {g.evidence_times(d)}"
                f" 말 {str(ev.get('last_words'))[:30]!r} · relevant={d.get('relevant')} {d.get('category')}/{d.get('relation')}"
                f" · 본문 {len(flat):,}자 · 니다 {nida:.0%}\n    제목: {str(d.get('title'))[:70]}\n    수치: {_safe(ov.get('key_figures'))[:170]}")

    with ThreadPoolExecutor(3) as ex:
        for line in ex.map(one, metas):
            print(line, flush=True)
    print("토큰:", g.usage_line())


def quote_figures(ids: list[str], model: str = "") -> None:
    """글의 수치가 틀렸을 때 원인을 가른다 — 자막에 그렇게 적혀 있었나, 모델이 잘못 옮겼나(BENCH_ONLY=quote:아이디,아이디@모델)."""
    from google.genai import types
    ask = ("위 영상은 시각이 붙은 자막으로 주어진다. 금액(달러·원)이나 지수·주가의 등락률을 말하는 줄만 골라, 시각과 함께 "
           "자막에 <적힌 그대로> 옮겨라. 고치거나 환산하거나 요약하지 마라. 금액이 큰 것부터 최대 14줄.\n"
           'JSON 하나만 출력: {"lines": [{"at": "시각", "text": "자막 그대로"}]}')
    client = g._get_client()
    for v in ids:
        print(f"■ {v}")
        try:
            resp = g._generate_from_video(client, model or g._transcript_model(client), types, ask,
                                          f"https://www.youtube.com/watch?v={v}", layer="transcript")
            for ln in g.parse_json(resp.text).get("lines", [])[:14]:
                print(f"    {ln.get('at')}  {_safe(ln.get('text'))[:110]}")
        except Exception as exc:  # noqa: BLE001
            print(f"    실패 — {_safe(exc)[:200]}")


def raw_lines(ids: list[str], model: str) -> None:
    """이 모델에게 자막이 어떤 모양으로 주어지는가(BENCH_ONLY=raw:아이디,아이디@모델) — 맨 앞·가운데·맨 끝 몇 줄을 적힌 그대로 옮기게 한다."""
    from google.genai import types
    import yt_meta
    ask = ("위 영상의 자막이 텍스트로 주어진다. 자막의 <맨 앞 4줄>, <한가운데 3줄>, <맨 끝 5줄>을 한 글자도 바꾸지 말고 그대로 옮겨라. "
           "줄마다 붙은 시각·기호·괄호가 있으면 그것까지 똑같이 적고, 시각이 없으면 없는 대로 적어라. 시각을 지어내지 마라.\n"
           'JSON 하나만 출력: {"has_time": 줄마다 시각이 붙어 있는가(true/false), "first": ["…"], "middle": ["…"], "last": ["…"]}')
    g._MODEL_BLOCKED |= {*g.TRANSCRIPT_MODELS, *g.LITE_MODELS} - {model}
    info, client = yt_meta.fetch(ids), g._get_client()
    for v in ids:
        print(f"■ {v} {info.get(v, {}).get('duration')}초 {model}")
        try:
            resp = g._generate_from_video(client, model, types, ask, f"https://www.youtube.com/watch?v={v}", layer="transcript")
            d = g.parse_json(resp.text)
            print("    시각이 붙어 있는가:", d.get("has_time"))
            for k in ("first", "middle", "last"):
                for ln in d.get(k) or []:
                    print(f"    {k:6s} {_safe(ln)[:130]}")
        except Exception as exc:  # noqa: BLE001
            print(f"    실패 — {_safe(exc)[:200]}")


CHECK_ASK = """아래는 위 영상(시각이 붙은 자막으로 주어진다)을 보고 쓴 글이다. 글에 나온 수치·단위·날짜·이름·인과를 자막과 하나씩 견주어 <틀린 곳만> 찾아라.
· 틀린 곳: 자막과 다른 값, 단위나 000 이 빠진 금액, 앞뒤가 맞지 않는 비교(절반이라면서 더 크다고 한 것 등), 다른 사람·회사의 말로 옮긴 것, 끝낸 일과 검토하는 일을 바꾼 것.
· 표현이 다르거나 줄여 쓴 것, 빠뜨린 내용은 틀린 것이 아니다. 자막에서 근거를 찾지 못하면 적지 않는다. 자동 자막이 소리를 잘못 적은 곳은 글이 맞을 수 있다.
JSON 하나만 출력: {"fixes": [{"wrong": "글에 적힌 문장 그대로", "at": "자막의 시각", "quote": "근거가 되는 자막 그대로", "right": "바로잡은 문장"}]}  틀린 곳이 없으면 {"fixes": []}

--- 글 ---
"""


def proofread(ids: list[str], spec: str) -> None:
    """올린 글을 같은 영상의 자막과 다시 견주게 하면 틀린 곳을 찾아내는가(BENCH_ONLY=check:아이디,아이디@모델~깊이). 글은 고치지 않는다."""
    import html
    from concurrent.futures import ThreadPoolExecutor
    from google.genai import types
    from build_index import load_existing
    from config import NEWS_DIR
    model, _, think = spec.partition("~")
    g._MODEL_BLOCKED |= {*g.TRANSCRIPT_MODELS, *g.LITE_MODELS} - {model}
    posts, client = {r["video_id"]: r for r in load_existing() if r.get("video_id")}, g._get_client()

    def one(v: str) -> str:
        page = (NEWS_DIR / posts[v]["url"]).read_text(encoding="utf-8")
        body = re.sub(r"<iframe.*?</iframe>|<(script|style).*?</\1>", " ", re.search(r"<main.*?</main>", page, re.S)[0], flags=re.S)
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body))).split("08 용어 사전")[0].strip()
        t = time.time()
        try:
            resp = g._generate_from_video(client, model, types, CHECK_ASK + text, f"https://www.youtube.com/watch?v={v}", layer="transcript", think=think)
            fixes = g.parse_json(resp.text).get("fixes") or []
        except Exception as exc:  # noqa: BLE001
            return f"■ {v} 실패 {time.time() - t:.0f}s — {_safe(exc)[:160]}"
        return "\n".join([f"■ {v} {posts[v].get('by', '주력')} {time.time() - t:.0f}s 고칠 곳 {len(fixes)}",
                          *(f"    글: {_safe(x.get('wrong'))[:150]}\n      자막 {x.get('at')}: {_safe(x.get('quote'))[:150]}\n      → {_safe(x.get('right'))[:150]}" for x in fixes if isinstance(x, dict))])
    with ThreadPoolExecutor(3) as ex:
        for block in ex.map(one, [v for v in ids if v in posts]):
            print(block, flush=True)
    print("토큰:", g.usage_line())


def several_check(groups: list[list[str]]) -> None:
    """여러 편을 요청 하나로 보면 내용이 섞이지 않는가(BENCH_ONLY=several:아이디+아이디,아이디+아이디@모델~생각하는 깊이).

    아이디 하나만 적고 모델 앞에 =를 붙이면(아이디@=모델~깊이) 새 영상을 볼 때처럼 한 편씩 보는 방식으로 묻는다.

    이미 한 편씩 보고 올린 영상으로 해 보고, 찍어 낸 글을 올린 글과 견준다. 발행은 하지 않는다.
    """
    from concurrent.futures import ThreadPoolExecutor
    import yt_meta
    ids = [v.partition("@")[0] for grp in groups for v in grp]
    if (odd := [v for v in ids if len(v) != 11]):       # 표기가 어긋나면 엉뚱한 모델의 몫을 쓴다(2026-12-24)
        print(f"영상 아이디가 아닙니다: {odd} — 아무것도 묻지 않았습니다")
        return
    info = yt_meta.fetch(ids)
    names = {}
    try:
        from build_index import load_existing
        names = {r["video_id"]: r["channel"] for r in load_existing() if r.get("video_id")}
    except Exception:  # noqa: BLE001 — 채널 이름은 없어도 된다
        pass

    named = {grp[-1].partition("@")[2].partition("~")[0].lstrip("=") for grp in groups} - {""}
    if named:                   # 적어 준 모델의 한도가 끝나면 거기서 멈춘다 — 말없이 주력 모델의 몫을 쓰지 않는다
        g._MODEL_BLOCKED |= {*g.TRANSCRIPT_MODELS, *g.LITE_MODELS} - named

    def one(grp: list[str]) -> str:
        model, _, think = grp[-1].partition("@")[2].partition("~")
        think, _, deep = think.partition(":")       # 깊이:deep — 본문을 문장 목록으로 받는 틀
        grp = [v.partition("@")[0] for v in grp]
        metas = [{"video_id": v, "channel": names.get(v, ""), **info.get(v, {})} for v in grp]
        t = time.time()
        head = f"■ {'+'.join(grp)} ({' + '.join(str(round((m.get('duration') or 0) / 60)) for m in metas)}분) {model} {think} {deep}"
        try:
            got = ([g.analyze_video_direct(metas[0], layer="transcript", model=model[1:], think=think)] if model.startswith("=")
                   else g.analyze_several(metas, model=model, think=think, deep=bool(deep)))
        except Exception as exc:  # noqa: BLE001
            return f"{head}\n    실패 {time.time() - t:.0f}s — {_safe(exc)[:260]}"
        lines = [f"{head} {time.time() - t:.0f}s"]
        for m, d in zip(metas, got):
            if d is None:
                lines.append(f"  · {m['video_id']} 답에 없음")
                continue
            ok = g.transcript_seen(d, m.get("duration"))
            lines.append(f"  · {m['video_id']} {'확인됨' if ok else '✗ 확인 안 됨'} 시각 {g.evidence_times(d)} 길이 {m.get('duration')}")
            if deep:            # 실제로 올릴 때처럼 금액을 바로잡고 미심쩍은 곳을 본다
                said = d.get("amounts") or []
                d = g._right_amounts(d)
                lines.append(f"    올려도 되는가: {g._doubt(d, m, []) or '예'}")
                lines += [f"    금액 {_safe(x.get('said'))[:60]!r} → {_safe(x.get('means'))[:50]!r} → {now[:50]!r}" for x, now in zip(said, d.get("amounts") or [])]
            lines.append("@@ " + json.dumps({"v": m["video_id"], "d": {k: x for k, x in d.items() if k != "evidence"}}, ensure_ascii=False))
        return "\n".join(lines)

    with ThreadPoolExecutor(3) as ex:
        for block in ex.map(one, groups):
            print(block, flush=True)
    print("토큰:", g.usage_line())


def triage_check(models: list[str]) -> None:
    """제목 선별을 다른 모델에 맡겨도 되는가(BENCH_ONLY=triage:모델,모델). 이미 점수가 있는 지난 영상 80편을 한 번씩만 다시 묻는다.

    실제로 묻는 모양 그대로(유튜브 제목·설명·채널)다. 주력 모델에게도 다시 물어, 같은 모델끼리도 얼마나 흔들리는지를 함께 본다.
    """
    import random
    from google.genai import types
    import backlog
    import triage
    rnd, state = random.Random(24), backlog.load()
    ids: list[str] = []
    for k, n in ((3, 15), (2, 35), (1, 10), (0, 20)):
        have = sorted(v for v, row in state["items"].items() if row[1] == k)
        ids += rnd.sample(have, min(n, len(have)))
    rnd.shuffle(ids)
    before = {v: state["items"][v][1] for v in ids}
    rows = backlog.describe(state, ids)[:triage.CHUNK]
    client, got = g._get_client(), {}
    for m in models:
        t = time.time()
        try:
            resp = g._generate(client, m, types, triage.build_prompt(rows), max_retries=3)
        except Exception as exc:  # noqa: BLE001
            print(f"■ {m} 실패 {time.time() - t:.0f}s — {_safe(exc)[:160]}")
            continue
        ans = triage.parse(resp.text or "", len(rows))
        got[m] = [1 if ans.get(i) == 2 and backlog.BRIEF.search(r["title"]) else ans.get(i) for i, r in enumerate(rows, 1)]
        was = [before[r["video_id"]] for r in rows]
        print(f"■ {m}(답한 모델 {g.ANSWERED_BY}) {time.time() - t:.0f}s · {len(ans)}/{len(rows)}건 답 · 저장된 점수와 같음 {sum(a == b for a, b in zip(got[m], was))}건")
        for k in (3, 2, 1, 0):
            print(f"    전에 {k}점 {was.count(k)}편 → 지금 3·2·1·0점", [sum(1 for a, b in zip(got[m], was) if b == k and a == j) for j in (3, 2, 1, 0)])
    for i, r in enumerate(rows):
        now = [got[m][i] for m in got]
        if len({before[r["video_id"]], *now}) > 1:
            print("   ", before[r["video_id"]], "→", *now, "|", r["channel"], "|", r["title"][:70])


# 하루 한도가 따로 있는 다른 모델들 — 주력 모델의 하루 500회가 끝났을 때 이어받을 만한지 본다.
SPARES = ("gemini-3.5-flash", "gemini-3.6-flash", "gemini-3.7-flash", "gemini-3.8-flash", "gemini-4-hydrogen",
          "gemini-4-helium", "gemini-4-neon", "gemini-4-carbon", "gemini-4-argon", "gemini-2.5-flash")


def probe_spares(video: str, models: list[str]) -> None:
    """모델마다 같은 영상을 자막 레이어로 한 번씩 — 열리는가·하루 한도는 몇 회인가·자막을 끝까지 보는가(BENCH_ONLY=probe:영상아이디[:모델,모델])."""
    from concurrent.futures import ThreadPoolExecutor
    import yt_meta
    meta = {"video_id": video, "channel": "", **yt_meta.fetch([video]).get(video, {})}
    print(f"[예비 모델] {video} {(meta.get('duration') or 0) / 60:.0f}분 {meta.get('title', '')[:60]}")

    def one(m: str) -> str:
        t = time.time()
        try:
            d = g.analyze_video_direct(dict(meta), layer="transcript", model=m)
        except Exception as exc:  # noqa: BLE001
            msg = str(exc)
            why = g.quota_detail(msg) if "429" in msg else ""
            return f"■ {m:22} 실패 {time.time() - t:4.0f}s {why} | {_safe(msg)[:150]}"
        ov = d.get("overview") if isinstance(d.get("overview"), dict) else {}
        return (f"■ {m:22} {'확인됨' if g.transcript_seen(d, meta.get('duration')) else '✗ 확인 안 됨'} {time.time() - t:4.0f}s"
                f" 시각 {g.evidence_times(d)} | {str(d.get('title'))[:44]} | {_safe(ov.get('key_figures'))[:150]}")
    with ThreadPoolExecutor(3) as ex:
        for line in ex.map(one, models):
            print(line, flush=True)
    print("토큰:", g.usage_line())


def main() -> None:
    if os.getenv("BENCH_ONLY", "").startswith("probe:"):
        _, video, *names = os.environ["BENCH_ONLY"].split(":")
        probe_spares(video, [x for x in ",".join(names).split(",") if x] or list(SPARES))
        return
    if os.getenv("BENCH_ONLY", "").startswith("check:"):
        ids, _, spec = os.environ["BENCH_ONLY"][6:].partition("@")
        proofread(ids.split(","), spec or f"{g.PAST_MODEL}~{g.PAST_THINK}")
        return
    if os.getenv("BENCH_ONLY", "").startswith("raw:"):
        ids, _, model = os.environ["BENCH_ONLY"][4:].partition("@")
        raw_lines([v for v in ids.split(",") if len(v) == 11], model or g.TRANSCRIPT_MODELS[0])
        return
    if os.getenv("BENCH_ONLY", "").startswith("triage:"):
        triage_check([x for x in os.environ["BENCH_ONLY"][7:].split(",") if x])
        return
    if os.getenv("BENCH_ONLY", "").startswith("several:"):
        several_check([grp.split("+") for grp in os.environ["BENCH_ONLY"][8:].split(",") if grp])
        return
    if os.getenv("BENCH_ONLY", "").startswith("quote:"):
        ids, _, model = os.environ["BENCH_ONLY"][6:].partition("@")
        quote_figures([x for x in re.split(r"[,\s]+", ids) if x], model)
        return
    if os.getenv("BENCH_ONLY", "").lower().startswith("video"):
        if not (os.getenv("GEMINI_API_KEY") and os.getenv("YOUTUBE_API_KEY")):
            sys.exit("GEMINI_API_KEY·YOUTUBE_API_KEY 가 필요합니다")
        video_check()
        return
    cached = transcript_cache.get("fryDxgcKcxQ")
    if not cached:
        sys.exit("cache/transcripts/fryDxgcKcxQ.json 이 없습니다")
    text = g.trim_transcript(cached[0], 6000)
    p = prompt(text)
    print(f"과제 입력 {len(text):,}자 (자막 앞부분 + 뒷부분)")
    only = os.getenv("BENCH_ONLY", "").lower()      # 예: BENCH_ONLY=gemini
    want = lambda n: not only or only == n  # noqa: E731
    k = os.getenv("NVIDIA_API_KEY", "")
    if k and want("nvidia"):
        print("[NVIDIA — 무료 체험]")
        for m in NVIDIA:
            run(m, lambda m=m: chat("https://integrate.api.nvidia.com/v1/chat/completions", k, m, p), text, m)
    if os.getenv("NVIDIA_API_KEY", "") and only.startswith("nvidia-long"):
        # 실전 크기: 리포트 전체 형식(JSON_SPEC) + 자막 3만 자 — 출력이 길어 타임아웃이 나는지 본다.
        # 'nvidia-long:<모델 id>' 로 하나만 볼 수 있다(죽은 모델마다 90초씩 기다리지 않게).
        import nvidia_models
        models = [only.split(":", 1)[1]] if ":" in only else NVIDIA
        full = cached[0]
        long_p = g.JSON_SPEC + "\n\n--- 자막 ---\n" + g.trim_transcript(full, 30000)
        print(f"[NVIDIA 실전 크기] 프롬프트 {len(long_p):,}자 · 조각 간격 {nvidia_models.TIMEOUT_SEC}s · 전체 {nvidia_models.TOTAL_SEC}s")
        need = ("title", "summary", "sections", "battery_implication", "implication")
        for m in models:
            t = time.time()
            try:
                raw = nvidia_models.generate(long_p, m)
                try:
                    data = json.loads(g._strip_fences(raw))
                    miss = [k for k in need if not data.get(k)]
                    bad = g.unsupported_numbers(data, {"title": "", "description": ""}, full)
                    ok = (f"JSON✓ 빠진 칸 {miss or '없음'} · 섹션 {len(data.get('sections') or [])}개"
                          f" · 환각 {len(bad)}건{bad[:4] if bad else ''}")
                except ValueError:
                    ok = "JSON✗"
                print(f"  {m:42} {time.time() - t:5.1f}s 출력 {len(raw):,}자 {ok}")
            except Exception as exc:  # noqa: BLE001
                print(f"  {m:42} {time.time() - t:5.1f}s 실패 — {exc}")
            nvidia_models._fails = 0
    k = os.getenv("GEMINI_API_KEY", "")
    if k and want("gemini"):
        print("[Gemini]")
        for m in GEMINI:
            run(m, lambda m=m: gemini_call(k, m, p), text, m)


if __name__ == "__main__":
    main()
