"""목록 첫 화면을 HTML 에 미리 넣는다 — 배포할 때만(pages.yml). 저장소의 파일은 그대로다.

왜 필요한가 (2026-12-23)
  목록은 전체 자료(reports.json)를 다 받아야 첫 카드가 나왔다. 글 1,400편에 압축 180KB, 지난 영상으로 3,000편이 되면 400KB 다.
  느린 휴대폰에서 2.2초가 3.3초로 는다. 첫 쪽 15편과 편수만 HTML 에 넣어 두면 글이 몇 편이든 바로 나온다.
  전체 자료가 오면 app.js 가 그것으로 다시 그린다. 이 단계가 실패해도 화면은 예전처럼 전체 자료로 나온다.

전체 목록도 가볍게 따로 만든다(list.json, 2026-12-30)
  글이 4,089편이 되자 전체 자료가 압축 573KB 가 됐다. 목록 화면이 쓰지 않는 칸과, 제목·날짜로 되살릴 수 있는 주소를 빼고 칸별로 모으면 332KB 다.
  app.js 의 unpack 이 되살린다. 이 파일이 없으면 화면은 reports.json 을 그대로 받는다.

실행: python scripts/first_look.py [site 폴더]
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

MARK = "<!-- first-look -->"        # site/news/index.html 의 자리 — 배포할 때 이것을 자료로 바꾼다


def newest_first(rows: list[dict]) -> list[dict]:
    """app.js 의 newestFirst 와 같은 순서 — 영상 날짜순, 같은 날은 자료의 뒤쪽(나중에 올린 글)부터."""
    return [r for _, r in sorted(enumerate(rows), key=lambda p: (p[1]["date"], p[0]), reverse=True)]


def first_look(data: dict, per_page: int) -> dict:
    rows = data.get("reports") or []
    keep = ("id", "date", "channel", "title", "summary", "category", "relation", "url", "video", "at")
    return {"total": len(rows), "category": dict(Counter(r["category"] for r in rows)), "channel": dict(Counter(r["channel"] for r in rows)),
            "channels": data.get("channels") or [], "generated_at": data.get("generated_at", ""),
            "reports": [{k: r[k] for k in keep if k in r} for r in newest_first(rows)[:per_page]]}


WATCH = "https://www.youtube.com/watch?v="


def plain_id(day: str, title: str) -> str:
    """날짜와 제목으로 되살린 글 id. app.js 의 plainId 와 글자 하나까지 같아야 해서, 언어마다 다르게 다루는 글자는 쓰지 않는다."""
    low = "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in title)
    return f"{day}-{re.sub(r'[^0-9a-z가-힣]+', '-', low).strip('-')[:60]}"


def pack(data: dict) -> dict:
    """목록 화면이 쓰는 칸만 칸별로 모은 자료. 되살릴 수 있는 id 는 0, 영상은 유튜브 번호만(다른 주소면 통째로)."""
    rows = data.get("reports") or []
    keep = ("date", "channel", "title", "summary", "category", "relation", "at")
    return {"generated_at": data.get("generated_at", ""), "channels": data.get("channels") or [], "n": len(rows),
            **{k: [r.get(k) or 0 for r in rows] for k in keep},
            "id": [0 if r["id"] == plain_id(r["date"], r["title"]) else r["id"] for r in rows],
            "video": [(r.get("video") or "").removeprefix(WATCH) for r in rows]}


def main(site: Path) -> int:
    data = json.loads((site / "data/reports.json").read_text(encoding="utf-8"))
    if all(r["url"] == r["id"] + ".html" for r in data["reports"]):         # 화면은 글 주소를 id 로 만든다
        (site / "data/list.json").write_text(json.dumps(pack(data), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    else:
        print("::warning::글 주소가 id 와 다른 글이 있어 가벼운 목록을 만들지 않았습니다")
    page = site / "news/index.html"
    html = page.read_text(encoding="utf-8")
    per_page = int(re.search(r"const PER_PAGE = (\d+)", (site / "assets/app.js").read_text(encoding="utf-8"))[1])
    look = first_look(data, per_page)
    if html.count(MARK) != 1 or not look["reports"]:
        print("::warning::목록 첫 화면을 미리 넣지 못했습니다 — 넣을 자리나 글이 없습니다")
        return 0
    body = json.dumps(look, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")      # 글 제목이 </script> 를 품어도 안전하게
    page.write_text(html.replace(MARK, f'<script type="application/json" id="first-look">{body}</script>'), encoding="utf-8")
    print(f"목록 첫 화면 — {len(look['reports'])}편 · 전체 {look['total']}편 · {len(body.encode()) // 1024}KB")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "site")))
