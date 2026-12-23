"""git 이 사이트 데이터를 합칠 때 쓰는 병합기 — 줄이 아니라 <글·영상 하나하나> 단위로 합친다.

왜 필요한가
  아카이브·URL 요약·삭제가 모두 reports.json 을 고친다. 줄 단위로 합치면 서로 다른 글을 하나씩 더한 것뿐인데도
  충돌로 끝나, 그 실행이 만든 글을 통째로 잃는다. 예전에는 셋을 한 줄로 세워 피했는데, 아카이브 한 번이 5분에서
  35분으로 길어지자 URL 요약이 40분을 기다리거나 예약 실행에 밀려 취소될 수 있게 됐다(2026-12-22).

쓰는 법 (scripts/push_site.sh 가 부른다)
  python3 scripts/merge_site_json.py BASE UPSTREAM MINE PATH   결과를 UPSTREAM 자리에 쓴다(git merge driver 규약)
  python3 scripts/merge_site_json.py --tidy [REF]              이번에 더한 HTML 중 목록에 없는 것을 지운다

표준 라이브러리만 쓴다 — 의존성을 설치하지 않는 워크플로(삭제)에서도 돈다.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def merge_reports(base: dict, up: dict, mine: dict) -> dict:
    """먼저 올라간 쪽(up) 위에 내가 더하고·고치고·지운 것만 얹는다."""
    b, m = ({r["id"]: r for r in d.get("reports", [])} for d in (base, mine))
    out = {r["id"]: r for r in up.get("reports", [])}
    for rid in b.keys() - m.keys():         # 내가 지운 글(주소가 바뀌어 옛 항목이 빠진 것 포함)
        out.pop(rid, None)
    def videos(reports) -> set:
        return {r["video_id"] for r in reports if r.get("video_id")}
    # 새 글이라도 같은 영상의 글이 먼저 올라왔거나(중복), 그 사이 사용자가 지운 영상이면 넣지 않는다
    taken = videos(out.values()) | (videos(b.values()) - videos(up.get("reports", [])))
    for rid, r in m.items():
        if rid in b:
            if r != b[rid] and rid in out:  # 내가 고친 글. 그 사이 지워졌으면 지운 채로 둔다
                out[rid] = r
        elif rid not in out and r.get("video_id") not in taken:
            out[rid] = r
            taken |= videos([r])
    return {**up, "generated_at": max(up.get("generated_at") or "", mine.get("generated_at") or ""),
            "channels": mine.get("channels") if mine.get("channels") != base.get("channels") else up.get("channels"),
            "reports": sorted(out.values(), key=lambda r: r.get("date") or "", reverse=True)}


def merge_skipped(base: dict, up: dict, mine: dict) -> dict:
    b, m = base.get("skipped", {}), mine.get("skipped", {})
    out = {k: v for k, v in up.get("skipped", {}).items() if k in m or k not in b}
    out.update({k: v for k, v in m.items() if v != b.get(k)})
    return {"skipped": out}


def merge_budget(base: dict, up: dict, mine: dict) -> dict:
    """하루 사용량 — 같은 날이면 양쪽이 쓴 만큼을 더하고, 날이 다르면 새 날 것을 쓴다. 쓸 수 있는 요청 수는 날짜와 상관없이 합친다."""
    left = merge_tokens(*(d.get("tokens") or {} for d in (base, up, mine)))
    if up.get("date") != mine.get("date"):
        return {**max(up, mine, key=lambda d: d.get("date") or ""), **({"tokens": left} if left else {})}
    same = base if base.get("date") == mine.get("date") else {}
    out = dict(up)

    def both(a, b, o):
        return round((a or 0) + (b or 0) - (o or 0), 1)
    for k in ("minutes", "count", "transcripts"):
        out[k] = both(up.get(k), mine.get(k), same.get(k))
    a, b, o = (d.get("requests") or {} for d in (up, mine, same))
    out["requests"] = {m: both(a.get(m), b.get(m), o.get(m)) for m in {**a, **b}}
    return {**out, **({"tokens": left} if left else {})}


def merge_tokens(base: dict, up: dict, mine: dict) -> dict:
    """지금 쓸 수 있는 요청 수(video_budget.tokens) — 늦은 쪽 시각으로 맞춘 뒤, 양쪽이 쓴 것을 모두 뺀다(up + mine - base)."""
    from datetime import datetime
    out = {}
    for m in {**up, **mine}:
        recs = [d[m] for d in (up, mine) if m in d]
        try:
            at, cap = max(datetime.fromisoformat(r["at"]) for r in recs), float(recs[-1]["cap"])

            def now(r: dict) -> float:      # 하루에 cap 만큼, 시간이 지난 만큼 채워진다
                return min(cap, r["left"] + cap * (at - datetime.fromisoformat(r["at"])).total_seconds() / 86400)
            left = now(up[m]) + now(mine[m]) - (now(base[m]) if m in base else cap) if len(recs) == 2 else now(recs[0])
            out[m] = {"left": round(max(0.0, left), 2), "at": at.isoformat(timespec="seconds"), "cap": recs[-1]["cap"]}
        except (KeyError, TypeError, ValueError):
            out[m] = recs[-1]               # 형식이 어긋나도 합치기를 멈추지 않는다 — 틀린 수는 구글의 답이 바로잡는다
    return out


# 파일마다 (합치는 법, 저장 형식). 형식은 각 파일을 쓰는 코드(report_archive·seen_store·video_budget·backlog)와 같아야 한다.
#   backlog.json 은 아카이브만 쓰고, 틀려도 다음 실행이 다시 받는다 — 내 것을 그대로 둔다.
KINDS = {
    "backlog.json": (lambda base, up, mine: mine or up, {"indent": 1}),
    "reports.json": (merge_reports, {"indent": 2}),
    "skipped.json": (merge_skipped, {"indent": 1, "sort_keys": True}),
    "video_budget.json": (merge_budget, {"indent": 1}),
}


def dumps(name: str, data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, **KINDS[name][1])


def drive(base: str, up: str, mine: str, path: str) -> int:
    name = Path(path).name
    if name in KINDS:
        def read(p: str) -> dict:
            text = Path(p).read_text(encoding="utf-8")
            return json.loads(text) if text.strip() else {}
        merged = KINDS[name][0](read(base), read(up), read(mine))
        Path(up).write_text(dumps(name, merged), encoding="utf-8")
        print(f"  [합치기] {path}")
        return 0
    if not Path(base).read_bytes():
        return 0            # 양쪽이 같은 이름의 글을 새로 만들었다 — 먼저 올라간 것을 남긴다(위 merge_reports 와 같은 규칙)
    # 글 HTML 을 양쪽이 고쳤다 — 겹치지 않는 곳은 합치고, 겹치면 방금 만든 쪽을 쓴다
    return min(1, subprocess.run(["git", "merge-file", "--theirs", "-q", up, base, mine]).returncode)


def tidy(since: str = "") -> list[str]:
    """목록(reports.json)에 없는 <새> 글 HTML 을 지운다. 원래 있던 파일은 건드리지 않는다.

    since 가 없으면 아직 커밋하지 않은 새 파일, 있으면 그 커밋 뒤에 더한 파일을 본다.
    """
    def git(*args: str) -> list[str]:
        r = subprocess.run(["git", *args, "-z", "--", "site/news"], cwd=ROOT, capture_output=True, check=True)
        return [n for n in r.stdout.decode("utf-8").split("\0") if n]
    data = json.loads((ROOT / "site/data/reports.json").read_text(encoding="utf-8"))
    listed = {r.get("url") or f"{r['id']}.html" for r in data["reports"]} | {"index.html"}
    names = (git("diff", "--name-only", "--diff-filter=A", since, "HEAD") if since
             else git("ls-files", "--others", "--exclude-standard"))
    gone = [n for n in names if n.endswith(".html") and Path(n).name not in listed]
    for n in gone:
        (ROOT / n).unlink(missing_ok=True)
        print(f"  [정리] 목록에 없는 글을 지웁니다: {Path(n).name}")
    return gone


if __name__ == "__main__":
    if sys.argv[1:2] == ["--tidy"]:
        tidy(*sys.argv[2:3])
        raise SystemExit(0)
    raise SystemExit(drive(*sys.argv[1:5]))
