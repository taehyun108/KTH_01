"""목록 첫 화면을 HTML 에 미리 넣는다 — 배포할 때만(pages.yml). 저장소의 파일은 그대로다.

왜 필요한가 (2026-12-23)
  목록은 전체 자료(reports.json)를 다 받아야 첫 카드가 나왔다. 글 1,400편에 압축 180KB, 지난 영상으로 3,000편이 되면 400KB 다.
  느린 휴대폰에서 2.2초가 3.3초로 는다. 첫 쪽 15편과 편수만 HTML 에 넣어 두면 글이 몇 편이든 바로 나온다.
  전체 자료가 오면 app.js 가 그것으로 다시 그린다. 이 단계가 실패해도 화면은 예전처럼 전체 자료로 나온다.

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


def main(site: Path) -> int:
    page = site / "news/index.html"
    html = page.read_text(encoding="utf-8")
    per_page = int(re.search(r"const PER_PAGE = (\d+)", (site / "assets/app.js").read_text(encoding="utf-8"))[1])
    look = first_look(json.loads((site / "data/reports.json").read_text(encoding="utf-8")), per_page)
    if html.count(MARK) != 1 or not look["reports"]:
        print("::warning::목록 첫 화면을 미리 넣지 못했습니다 — 넣을 자리나 글이 없습니다")
        return 0
    body = json.dumps(look, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")      # 글 제목이 </script> 를 품어도 안전하게
    page.write_text(html.replace(MARK, f'<script type="application/json" id="first-look">{body}</script>'), encoding="utf-8")
    print(f"목록 첫 화면 — {len(look['reports'])}편 · 전체 {look['total']}편 · {len(body.encode()) // 1024}KB")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "site")))
