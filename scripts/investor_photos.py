"""투자 거장 13명의 실물 사진 — 위키데이터 대표 사진(P18, 위키미디어 공용)과 위키백과 대표 사진 가운데
자유 이용(퍼블릭 도메인·CC0·CC BY·CC BY-SA) 사진만 받아 둔다.

2026-12-08 사용자 요청: '캐리커처 상태가 심각하다 — 실물 사진으로'.
  · 비자유(공정 이용) 사진은 쓰지 않는다 — 위키백과에만 올라 있는(local) 파일은 건너뛴다.
  · 저작자·라이선스·원본 링크를 credits.json 에 남기고, 페이지 맨 아래 '사진 출처'에 그대로 적는다.
  · 자유 이용 사진이 없는 사람은 페이지가 이니셜로 그린다(credits 에 없음).
  · 사진 파일은 원본 그대로(썸네일 크기만 줄임) — 동그랗게 보이는 건 CSS 가 자른다.
실행: GitHub Actions 'Investor photos'(수동). 개발 환경은 위키미디어가 막혀 있다.
"""
from __future__ import annotations

import html
import json
import re
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "site" / "assets" / "investors" / "photos"
CREDITS = OUT / "credits.json"
# 위키미디어 UA 정책 — 라이브러리 기본 UA 는 막힌다. 사이트·사용자 정보는 넣지 않는다
UA = {"User-Agent": "InvestorPagePhotos/1.0 (non-commercial educational page; python-requests)"}
ENWIKI = "https://en.wikipedia.org/w/api.php"
WIKIDATA = "https://www.wikidata.org/w/api.php"
COMMONS = "https://commons.wikimedia.org/w/api.php"
WIDTH = 240

PAGES = {
    "graham": "Benjamin Graham", "buffett": "Warren Buffett", "munger": "Charlie Munger",
    "lynch": "Peter Lynch", "fisher": "Philip Arthur Fisher", "klarman": "Seth Klarman",
    "marks": "Howard Marks (investor)", "templeton": "John Templeton", "dalio": "Ray Dalio",
    "soros": "George Soros", "druckenmiller": "Stanley Druckenmiller", "simons": "Jim Simons",
    "bogle": "John C. Bogle",
}
FREE = re.compile(r"^(?:public domain|pd[- ]|cc0|cc[- ]by(?:-sa)?(?:[- ]\d\.\d)?)", re.I)
NOT_FREE = re.compile(r"fair use|non-?free|all rights reserved", re.I)


def _get(url: str, params: dict) -> dict:
    for attempt in range(3):
        try:
            r = requests.get(url, params=dict(params, format="json", formatversion=2), headers=UA, timeout=30)
            r.raise_for_status()
            return r.json()
        except Exception:  # noqa: BLE001
            time.sleep(2 * (attempt + 1))
    return {}


def text(v: str) -> str:
    """위키 메타데이터의 HTML 조각 → 짧은 글자."""
    t = html.unescape(re.sub(r"<[^>]+>", " ", str(v or "")))
    return re.sub(r"\s+", " ", t).strip()[:120]


def candidates(title: str) -> list[str]:
    """위키데이터 대표 사진(P18) 먼저, 그다음 위키백과 대표 사진 — 파일 이름들."""
    j = _get(ENWIKI, {"action": "query", "titles": title, "redirects": 1, "prop": "pageprops|pageimages",
                      "ppprop": "wikibase_item", "piprop": "name"})
    pages = (j.get("query") or {}).get("pages") or []
    page = pages[0] if pages else {}
    out: list[str] = []
    qid = (page.get("pageprops") or {}).get("wikibase_item")
    if qid:
        w = _get(WIKIDATA, {"action": "wbgetclaims", "entity": qid, "property": "P18"})
        for c in (w.get("claims") or {}).get("P18", []):
            v = ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value")
            if v:
                out.append(str(v))
    if page.get("pageimage"):
        out.append(str(page["pageimage"]).replace("_", " "))
    seen, uniq = set(), []
    for f in out:
        if f not in seen:
            seen.add(f)
            uniq.append(f)
    return uniq


def commons_info(fname: str) -> dict | None:
    """위키미디어 공용 파일 정보 — 공용에 없거나(위키백과 로컬 = 대개 비자유) 자유 이용이 아니면 None."""
    j = _get(COMMONS, {"action": "query", "titles": f"File:{fname}", "prop": "imageinfo",
                       "iiprop": "url|extmetadata|mime", "iiurlwidth": WIDTH})
    pages = (j.get("query") or {}).get("pages") or []
    if not pages or pages[0].get("missing") or not pages[0].get("imageinfo"):
        return None
    ii = pages[0]["imageinfo"][0]
    meta = ii.get("extmetadata") or {}
    lic = text((meta.get("LicenseShortName") or {}).get("value"))
    terms = " ".join(text((meta.get(k) or {}).get("value")) for k in ("UsageTerms", "Restrictions"))
    if not FREE.search(lic) or NOT_FREE.search(f"{lic} {terms}"):
        return None
    if ii.get("mime") not in ("image/jpeg", "image/png"):
        return None
    return {"file": fname, "thumb": ii.get("thumburl") or ii.get("url"), "src": ii.get("descriptionurl"),
            "author": text((meta.get("Artist") or {}).get("value")) or text((meta.get("Credit") or {}).get("value"))
            or "작자 미상", "license": lic, "license_url": text((meta.get("LicenseUrl") or {}).get("value")),
            "ext": "png" if ii.get("mime") == "image/png" else "jpg"}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    credits: dict[str, dict] = {}
    for pid, title in PAGES.items():
        got = None
        for fname in candidates(title):
            got = commons_info(fname)
            if got:
                break
        if not got:
            print(f"  {pid}: 자유 이용 사진 없음 — 이니셜로 그린다")
            continue
        try:
            r = requests.get(got["thumb"], headers=UA, timeout=60)
            r.raise_for_status()
        except Exception as exc:  # noqa: BLE001
            print(f"  {pid}: 내려받기 실패 — {type(exc).__name__}")
            continue
        path = OUT / f"{pid}.{got['ext']}"
        path.write_bytes(r.content)
        credits[pid] = {k: got[k] for k in ("file", "src", "author", "license", "license_url", "ext")}
        print(f"  {pid}: {got['file']} · {got['license']} · {got['author'][:40]} · {len(r.content) // 1024}KB")
        time.sleep(1)
    # 이번에 못 받은 사람의 예전 사진은 지운다(출처 표기 없이 남지 않게)
    keep = {CREDITS.name} | {f"{pid}.{c['ext']}" for pid, c in credits.items()}
    for f in OUT.glob("*.*"):
        if f.name not in keep:
            f.unlink()
    CREDITS.write_text(json.dumps(credits, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    print(f"사진 {len(credits)}/{len(PAGES)}명")
    return 0 if credits else 1


if __name__ == "__main__":
    sys.exit(main())
