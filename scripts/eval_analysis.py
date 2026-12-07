"""리포트 '07 시사점'의 분석 깊이를 잰다 — 기준선 측정과 프롬프트 A/B 비교.

두 가지 모드 (EVAL_MODE 또는 첫 인자)
  heuristic  (무료, 기본) 발행된 리포트 HTML 의 07 을 규칙으로 채점해 분석 버전(av)·월별로 모은다.
             항목: 경로(→ 또는 인과 연결어) · 위치(밸류체인 단어 2개 이상) · 방향 · 반대 여지 ·
             확인할 것 → 0~5점, 그리고 일반론 문장 수("차분히 지켜봐야" 류)와 길이.
             규칙 채점은 거칠다. 추세를 보는 용도이고, 품질 판단은 ab 모드의 심판에 맡긴다.
  ab         (Gemini 사용) 최근 리포트 N건의 01~06(사실 부분)을 '사실 메모'로 고정하고,
             07 만 A(2026-12-07 이전 지시) · B(현재 generate_report 의 분석 원칙·구조·제도 메모)로
             각각 생성한다. 더 강한 모델을 심판으로 쓰고, 위치 편향을 줄이려 순서를 바꿔 두 번
             비교한다(두 번 모두 이겨야 승, 갈리면 무승부). 메모에 없는 단위 수치도 센다.

실행: PYTHONPATH=scripts python scripts/eval_analysis.py heuristic
      EVAL_N=8 PYTHONPATH=scripts python scripts/eval_analysis.py ab   (GEMINI_API_KEY 필요)
워크플로: .github/workflows/analysis-eval.yml (수동 실행)
"""
from __future__ import annotations

import html
import json
import os
import re
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NEWS = ROOT / "site" / "news"
INDEX = ROOT / "site" / "data" / "reports.json"

# ── 규칙 채점 ──────────────────────────────────────────────────────────────
_CAUSAL = re.compile(r"(→|때문|이어지|이어집|이어져|로 인해|덕분|면\s|수록|늘면|줄면|오르면|내리면|낮아지면|높아지면)")
_SEGMENTS = ("리튬", "니켈", "코발트", "흑연", "광물", "양극재", "음극재", "분리막", "전해액", "전구체", "소재",
             "셀", "모듈", "팩", "장비", "전기차", "ESS", "에너지저장", "데이터센터", "AIDC", "재활용",
             "가동률", "수주", "판가", "원가", "마진", "AMPC", "45X", "FEOC", "관세", "보조금")
_DIRECTION = re.compile(r"(긍정|부정|유리|불리|개선|악화|확대|위축|부담|수혜|늘어|줄어|커지|작아지|오르|떨어지)")
_COUNTER = re.compile(r"(반대로|다만|변수|리스크|불확실|틀릴|조건이|조건에|아직은|확정 전|엇갈)")
_WATCH = re.compile(r"(다음에 확인할 것|확인할|지켜볼|주목할)[^.。]{0,40}"
                    r"(지표|발표|실적|가격|일정|결정|회의|수치|판매|수주|금리|정책|공청회|시행령|가동률)")
_GENERIC = ("차분히", "지켜봐야 할 때", "영향을 미칠 수", "영향을 줄 수", "주목할 필요", "중요합니다",
            "관심이 필요", "눈여겨볼 필요", "중요한 시점")


def section07(page: str) -> tuple[str, bool]:
    """리포트 HTML 에서 07 카드의 글자와, 구조 표(implication) 유무."""
    m = re.search(r'<span class="sec-num">07</span><h2>.*?</h2></div>(.*?)</section>', page, re.S)
    if not m:
        return "", False
    inner = m.group(1)
    txt = html.unescape(re.sub(r"<[^>]+>", " ", inner))
    return re.sub(r"\s+", " ", txt).strip(), 'class="glossary impl"' in inner


def score_text(text: str, has_table: bool = False) -> dict:
    segs = {s for s in _SEGMENTS if s in text}
    chain = 1 if ("→" in text or len(_CAUSAL.findall(text)) >= 2) else 0
    out = {
        "chain": chain,
        "where": 1 if len(segs) >= 2 else 0,
        "direction": 1 if _DIRECTION.search(text) else 0,
        "counter": 1 if _COUNTER.search(text) else 0,
        "watch": 1 if (_WATCH.search(text) or (has_table and "다음에 확인할 것" in text)) else 0,
        "generic": sum(text.count(g) for g in _GENERIC),
        "len": len(text),
    }
    out["depth"] = out["chain"] + out["where"] + out["direction"] + out["counter"] + out["watch"]
    return out


def heuristic(since: str = "2026-09-01") -> dict:
    reports = json.loads(INDEX.read_text(encoding="utf-8"))["reports"]
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in reports:
        if r.get("date", "") < since or r.get("scope") == "general":
            continue
        f = NEWS / os.path.basename(r.get("url", ""))
        if not f.exists():
            continue
        text, table = section07(f.read_text(encoding="utf-8"))
        if not text:
            continue
        sc = score_text(text, table)
        groups[f"av{int(r.get('av', 0) or 0)}"].append(sc)
        groups[f"월 {r['date'][:7]}"].append(sc)
        groups[f"연관 {r.get('relation', '?')}"].append(sc)
    keys = ("depth", "chain", "where", "direction", "counter", "watch", "generic", "len")
    summary = {}
    print(f"07 분석 깊이 — {since} 이후 발행분 (규칙 채점, 0~5)")
    print(f"  {'묶음':<14}{'건수':>5} " + " ".join(f"{k:>8}" for k in keys))
    for g in sorted(groups):
        rows = groups[g]
        avg = {k: statistics.mean(x[k] for x in rows) for k in keys}
        summary[g] = {"n": len(rows), **{k: round(v, 3) for k, v in avg.items()}}
        print(f"  {g:<14}{len(rows):>5} " + " ".join(
            f"{avg[k]:>8.0f}" if k == "len" else f"{avg[k]:>8.2f}" for k in keys))
    return summary


# ── A/B (Gemini) ─────────────────────────────────────────────────────────
# 2026-12-07 이전의 07 지시 — 기준선(A). 바꾸지 말 것: 비교의 기준이다.
BASELINE_RULE = ("07 battery_implication 은 필수 고정 섹션이다. [공급 측]/[ESS 수요]/[EV 수요]/[AIDC 수요] "
                 "축 중 최소 1개 이상을 짚되, \"이것이 배터리 산업에 어떤 의미인지\"를 평이하게 설명한다.")
BASELINE_SPEC = ('반드시 아래 구조의 JSON 하나만 출력하라.\n{\n  "battery_implication": "이차전지 산업 시사점 본문만 '
                 '(공급/ESS/EV/AIDC 축 최소 1개, 앵커 말투, \'07\' 같은 머리말 없이)"\n}')


def _spec_b() -> str:
    """현재 운영 스펙에서 07 관련 줄만 잘라 쓴다 — 실험이 운영과 같은 지시를 시험하도록."""
    import generate_report as g
    a = g.JSON_SPEC.index('  "battery_implication"')
    b = g.JSON_SPEC.index('  "glossary"')
    return "반드시 아래 구조의 JSON 하나만 출력하라.\n{\n" + g.JSON_SPEC[a:b].rstrip().rstrip(",") + "\n}"


def fact_memo(page: str) -> str:
    """01~06(사실 부분)만 뽑아 사실 메모로 만든다. 07·08 은 넣지 않는다."""
    title = re.search(r"<title>(.*?)</title>", page, re.S)
    parts = [f"제목: {html.unescape(title.group(1)).strip()}" if title else ""]
    for num, body in re.findall(r'<span class="sec-num">(0[1-6])</span><h2>(?:.*?)</h2></div>(.*?)</section>',
                                page, re.S):
        b = re.sub(r"</t[dh]>", " | ", body)
        b = re.sub(r"</tr>", "\n", b)
        t = html.unescape(re.sub(r"<[^>]+>", " ", b))
        parts.append(f"[{num}] " + re.sub(r"[ \t]+", " ", t).strip())
    return "\n".join(p for p in parts if p)[:7000]


def _gen(prompt: str) -> dict:
    import generate_report as g
    from google.genai import types
    client = g._get_client()
    model = g._resolve_model(client)
    resp = g._generate(client, model, types, prompt)
    return json.loads(g._strip_fences(resp.text))


def candidate_text(d: dict) -> str:
    """심판에게 보여 줄 07 — 본문 + (있으면) 구조 필드를 평문으로."""
    import generate_report as g
    lines = [g._as_text(d.get("battery_implication")).strip()]
    impl = g.normalize_implication(d.get("implication"))
    if impl.get("chain"):
        lines.append("연결 고리: " + " → ".join(impl["chain"]))
    if impl.get("segments") or impl.get("direction"):
        lines.append("어디에·어느 쪽: " + " · ".join(impl.get("segments") or []) +
                     (f" — {impl['direction']}" if impl.get("direction") else ""))
    if impl.get("counterpoint"):
        lines.append("반대로 보면: " + impl["counterpoint"])
    for w in impl.get("watch") or []:
        lines.append("다음에 확인할 것: " + w["what"] + (f" — {w['why']}" if w.get("why") else ""))
    return "\n".join(x for x in lines if x)


JUDGE_PROMPT = """너는 경제·산업 리포트를 감수하는 편집장이다. 아래 '사실 메모'(유튜브 경제 영상 요약)와
'현재 제도 메모'(영상 밖에서 확인된 사실)를 근거로, 두 후보의 '07 이차전지 산업 시사점'을 비교하라.

[평가 기준 — 각 1~5점]
1. 근거: 사실 메모·제도 메모에 없는 사실이나 수치를 <단정>하지 않았는가. 메모와 어긋나면 크게 감점. 가장 중요하다.
2. 경로: 영상 속 사실이 어떤 단계를 거쳐 배터리 산업에 닿는지 구체적으로 보이는가.
3. 위치·방향: 밸류체인의 어디(광물·소재·셀·장비·전기차·ESS 등)에 어느 방향(좋아짐/나빠짐)인지 분명한가.
4. 반대 여지: 이 해석이 틀릴 수 있는 조건이나 불확실성을 짚는가.
5. 확인할 것: 다음에 볼 지표·일정이 구체적이고 메모에 근거하는가.
6. 읽기 쉬움: 배경지식 없는 성인이 이해하기 쉬운가.
※ 길이나 형식이 아니라 <내용의 질>로 판단하라. 길기만 하고 근거 없는 쪽은 짧고 정확한 쪽보다 나쁘다.

반드시 JSON 하나만 출력하라:
{"scores": {"가": {"근거": n, "경로": n, "위치방향": n, "반대여지": n, "확인할것": n, "읽기쉬움": n},
            "나": {"근거": n, "경로": n, "위치방향": n, "반대여지": n, "확인할것": n, "읽기쉬움": n}},
 "issues": {"가": ["메모에 없는 주장 등 문제점"], "나": ["..."]},
 "winner": "가" 또는 "나" 또는 "무승부",
 "reason": "한두 문장"}

--- 사실 메모 ---
{memo}
{background}
--- 후보 가 ---
{first}

--- 후보 나 ---
{second}
"""

_JUDGE_CANDIDATES = ("gemini-3.5-pro", "gemini-3.1-pro", "gemini-3.5-flash", "gemini-3.1-flash",
                     "gemini-3.5-flash-lite")


def _judge(prompt: str, state: dict) -> dict:
    from google.genai import types
    import generate_report as g
    client = g._get_client()
    order = [m for m in [os.getenv("JUDGE_MODEL", "").strip(), state.get("model")] if m] + \
        [m for m in _JUDGE_CANDIDATES if m != state.get("model")]
    cfg = types.GenerateContentConfig(response_mime_type="application/json", temperature=0.0,
                                      max_output_tokens=2048)
    last = ""
    for model in order:
        for attempt in range(3):
            try:
                resp = client.models.generate_content(model=model, contents=prompt, config=cfg)
                state["model"] = model
                return json.loads(g._strip_fences(resp.text))
            except Exception as exc:  # noqa: BLE001
                last = f"{model}: {str(exc)[:120]}"
                msg = str(exc)
                if "404" in msg or "NOT_FOUND" in msg or "not found" in msg.lower():
                    break                      # 이 키로 못 쓰는 모델 → 다음 후보
                time.sleep(8 * (attempt + 1))  # 503·429 등 → 잠시 뒤 재시도
    raise RuntimeError(f"심판 호출 실패 — {last}")


_OPENAI_JUDGES = ("gpt-5.6-luna", "gpt-4.1-mini", "gpt-4o-mini")


def _judge_openai(prompt: str, state: dict) -> dict:
    """다른 계열 심판 — 생성기와 같은 모델이 심판을 보면 자기 글을 편드는 경향이 있어 함께 본다."""
    import requests
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("OPENAI_API_KEY 없음")
    order = [m for m in [os.getenv("OPENAI_JUDGE_MODEL", "").strip(), state.get("model")] if m] + \
        [m for m in _OPENAI_JUDGES if m != state.get("model")]
    last = ""
    for model in order:
        for attempt in range(3):
            body = {"model": model, "messages": [{"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"}}
            if not model.startswith("gpt-5") and not model.startswith("gpt-6"):
                body["temperature"] = 0
            r = requests.post("https://api.openai.com/v1/chat/completions", json=body, timeout=120,
                              headers={"Authorization": f"Bearer {key}"})
            if r.status_code == 200:
                state["model"] = model
                return json.loads(r.json()["choices"][0]["message"]["content"])
            if r.status_code in (401, 403):
                # 키 자체가 틀렸다 — 재시도해 봐야 같다. 본문(가려진 키 일부 포함)은 로그에 남기지 않는다.
                state["disabled"] = f"HTTP {r.status_code} — 키 인증 실패"
                raise RuntimeError(f"OpenAI 심판 사용 불가 — {state['disabled']}")
            last = f"{model}: HTTP {r.status_code}"
            if r.status_code in (400, 404):
                break
            time.sleep(6 * (attempt + 1))
    raise RuntimeError(f"OpenAI 심판 실패 — {last}")


def _numbers_outside(text: str, memo: str) -> list[str]:
    import generate_report as g
    have = {g._norm_num(n) for n in g._NUM_ANY.findall(memo)}
    return sorted({m for m in map(g._norm_num, g._NUM_UNIT.findall(text)) if m not in have})


def ab(n: int = 8) -> dict:
    import generate_report as g
    import policy_facts
    reports = json.loads(INDEX.read_text(encoding="utf-8"))["reports"]
    def _pick(rel: tuple[str, ...], k: int) -> list[dict]:
        pool = [r for r in reports if r.get("relation") in rel and r.get("src") == "gemini-video"
                and not r.get("av") and r.get("scope") != "general"][:max(k * 6, 30)]
        step = max(1, len(pool) // max(k, 1))
        return pool[::step][:k]                     # 최근 순서에서 고르게 — 주제가 몰리지 않게
    # 운영 리포트의 절반이 context(배터리와 직접 잇기 어려움)라, 약한 연결을 어떻게 다루는지도 본다
    sample = _pick(("direct", "indirect"), n - n // 2) + _pick(("context",), n // 2)
    background = g._background("battery")
    rule_b = (g.ANALYSIS_RULES + "\n07 battery_implication 은 필수 고정 섹션이다. "
              "위 '분석 원칙'의 경로·위치·방향과 조건을 담고, 같은 내용을 implication 필드에 구조로도 적는다.")
    base = ("너는 경제·시사 유튜브 영상을 이차전지 산업 관점의 쉬운 브리핑으로 다시 써 주는 사람이다.\n\n"
            + g.TONE_RULES + "\n")
    task = "\n\n아래 '사실 메모'는 유튜브 경제 영상을 요약한 것이다. 이 메모만 근거로 07 시사점을 써라.\n"
    judges = [("gemini", _judge)]
    if os.getenv("OPENAI_API_KEY", "").strip():
        judges.append(("openai", _judge_openai))
    jstate: dict[str, dict] = {name: {} for name, _ in judges}
    rows = []
    print(f"A/B — 표본 {len(sample)}건 · 생성 모델은 운영과 동일 · 제도 메모 {len(background)}자")
    for i, r in enumerate(sample, 1):
        page = (NEWS / os.path.basename(r["url"])).read_text(encoding="utf-8")
        memo = fact_memo(page)
        rel = (f"\n이 영상의 배터리 연관도(relation)는 {r.get('relation')} 이다 "
               "(direct=배터리 직접 · indirect=전방·후방 산업 경유 · context=직접 잇기 어려움).\n")
        pa = f"{base}{BASELINE_RULE}\n\n{BASELINE_SPEC}{task}{rel}\n--- 사실 메모 ---\n{memo}"
        pb = f"{base}{rule_b}\n\n{_spec_b()}{task}{rel}\n--- 사실 메모 ---\n{memo}{background}"
        try:
            ta, tb = candidate_text(_gen(pa)), candidate_text(_gen(pb))
        except Exception as exc:  # noqa: BLE001
            print(f"  [{i}] 생성 실패 — {str(exc)[:120]}")
            continue
        verdicts_by: dict[str, list[dict]] = {}
        for jname, jfn in judges:
          if jstate[jname].get("disabled"):
              continue
          verdicts = verdicts_by.setdefault(jname, [])
          for first, second, label in ((ta, tb, "A가"), (tb, ta, "B가")):
            jp = (JUDGE_PROMPT.replace("{memo}", memo)
                  .replace("{background}", background or "\n(현재 제도 메모 없음)")
                  .replace("{first}", first).replace("{second}", second))
            try:
                v = jfn(jp, jstate[jname])
            except Exception as exc:  # noqa: BLE001
                print(f"  [{i}] {jname} 심판 실패 — {str(exc)[:160]}")
                v = {}
            w = v.get("winner", "")
            # '가' 자리에 누가 있었는지로 A/B 를 되돌린다
            who = {"가": "A" if label == "A가" else "B", "나": "B" if label == "A가" else "A"}.get(w, "tie")
            sc = v.get("scores", {})
            verdicts.append({"winner": who,
                             "A": sc.get("가" if label == "A가" else "나", {}),
                             "B": sc.get("나" if label == "A가" else "가", {}),
                             "issues_A": v.get("issues", {}).get("가" if label == "A가" else "나", []),
                             "issues_B": v.get("issues", {}).get("나" if label == "A가" else "가", [])})
        finals = {}
        for jname, vs in verdicts_by.items():
            ws = {x["winner"] for x in vs}
            finals[jname] = vs[0]["winner"] if len(vs) == 2 and len(ws) == 1 else "tie"
        allowed = memo + " " + " ".join(policy_facts.active_facts())
        row = {"title": r["title"][:40], "relation": r.get("relation"), "finals": finals,
               "verdicts_by": verdicts_by,
               "heur_A": score_text(ta), "heur_B": score_text(tb),
               "nums_A": _numbers_outside(ta, memo), "nums_B": _numbers_outside(tb, allowed),
               "text_A": ta, "text_B": tb}
        rows.append(row)
        out_dir = ROOT / "eval_out"
        out_dir.mkdir(exist_ok=True)
        (out_dir / "ab_results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1),
                                                encoding="utf-8")      # 중간에 끊겨도 남게
        print(f"  [{i}] {row['title']:<34} {r.get('relation'):<8} 판정 {finals} "
              f"규칙 A{row['heur_A']['depth']} B{row['heur_B']['depth']} "
              f"메모 밖 수치 A{len(row['nums_A'])} B{len(row['nums_B'])}")
        print("      B> " + row["text_B"].replace("\n", "\n      B> "))

    if not rows:
        print("결과 없음")
        return {}
    crit = ("근거", "경로", "위치방향", "반대여지", "확인할것", "읽기쉬움")
    for jname, _ in judges:
        vs_all = [v for row in rows for v in row["verdicts_by"].get(jname, [])]
        if not vs_all:
            print(f"\n[{jname} 심판] 판정 없음 — {jstate[jname].get('disabled', '호출 실패')}")
            continue
        def _mean(var: str, c: str) -> float:
            xs = [v[var].get(c) for v in vs_all if isinstance(v[var].get(c), (int, float))]
            return statistics.mean(xs) if xs else float("nan")
        wins = {k: sum(1 for r in rows if r["finals"].get(jname) == k) for k in ("A", "B", "tie")}
        print(f"\n[{jname} 심판 · {jstate[jname].get('model', '?')}] 두 순서 모두 이겨야 승: "
              f"B 승 {wins['B']} · A 승 {wins['A']} · 무승부 {wins['tie']} / {len(rows)}건")
        for rel in ("indirect/direct", "context"):
            sub = [r for r in rows if (r["relation"] == "context") == (rel == "context")]
            w = {k: sum(1 for r in sub if r["finals"].get(jname) == k) for k in ("A", "B", "tie")}
            print(f"    {rel:<16} B {w['B']} · A {w['A']} · 무 {w['tie']} / {len(sub)}")
        print("  기준별 평균(1~5):  " + "  ".join(f"{c} A{_mean('A', c):.2f}/B{_mean('B', c):.2f}" for c in crit))
        iss_b = [x for v in vs_all for x in v["issues_B"]]
        if iss_b:
            print("  B 에 대한 지적(최대 6개):")
            for x in iss_b[:6]:
                print(f"    - {str(x)[:170]}")
    print(f"  규칙 깊이 평균: A {statistics.mean(r['heur_A']['depth'] for r in rows):.2f} · "
          f"B {statistics.mean(r['heur_B']['depth'] for r in rows):.2f}  "
          f"일반론 문장: A {sum(r['heur_A']['generic'] for r in rows)} · B {sum(r['heur_B']['generic'] for r in rows)}")
    print(f"  메모 밖 단위 수치(환각 의심): A {sum(len(r['nums_A']) for r in rows)} · "
          f"B {sum(len(r['nums_B']) for r in rows)}")
    ctx = [r for r in rows if r["relation"] == "context"][:2]
    for r in (rows[:1] + ctx):
        print(f"\n── 예시({r['relation']}): {r['title']}\n[A]\n{r['text_A']}\n[B]\n{r['text_B']}")
    out = ROOT / "eval_out"
    out.mkdir(exist_ok=True)
    (out / "ab_results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"n": len(rows)}


if __name__ == "__main__":
    mode = (sys.argv[1] if len(sys.argv) > 1 else os.getenv("EVAL_MODE", "heuristic")).strip().lower()
    if mode == "ab":
        ab(int(os.getenv("EVAL_N", "8") or 8))
    else:
        heuristic(os.getenv("EVAL_SINCE", "2026-09-01"))
