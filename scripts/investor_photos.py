"""투자 거장 13명의 실물 사진 — 위키미디어 공용(Commons)의 자유 이용 사진만 받아, 얼굴 부분을 정사각형으로 잘라 둔다.

2026-12-08 사용자 요청: '캐리커처 상태가 심각하다 — 실물 사진으로'.
  · 찾는 순서: 위키데이터 대표 사진(P18) → 위키백과 대표 사진 → 공용 검색(파일 이름에 그 사람 이름이 든 것).
  · 자유 이용(퍼블릭 도메인·CC0·CC BY·CC BY-SA)만 쓴다. 위키백과에만 있는 파일(대개 공정 이용)은 건너뛴다.
  · 저작자·라이선스·원본 링크를 credits.json 에 남기고 페이지 맨 아래 '사진 출처'에 적는다(잘라 줄였다는 것도).
  · 자유 이용 사진이 없는 사람은 페이지가 이니셜로 그린다(credits 에 없음).
  · 얼굴 위치(FOCUS)는 사람이 사진을 보고 정한 값 — 파일이 바뀌면 위쪽 가운데를 자른다.
실행: GitHub Actions 'Investor photos'(수동). 개발 환경은 위키미디어가 막혀 있다.
"""
from __future__ import annotations

import html
import io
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
UA = {"User-Agent": "InvestorPagePhotos/1.1 (non-commercial educational page; python-requests)"}
ENWIKI = "https://en.wikipedia.org/w/api.php"
WIKIDATA = "https://www.wikidata.org/w/api.php"
COMMONS = "https://commons.wikimedia.org/w/api.php"
SRC_WIDTH = 800             # 받는 원본 썸네일 폭 — 얼굴만 잘라도 선명하게
SIDE = 192                  # 저장하는 정사각형 크기(화면 최대 62px × 고해상도 3배)

PAGES = {
    "graham": "Benjamin Graham", "buffett": "Warren Buffett", "munger": "Charlie Munger",
    "lynch": "Peter Lynch", "fisher": "Philip Arthur Fisher", "klarman": "Seth Klarman",
    "marks": "Howard Marks (investor)", "templeton": "John Templeton", "dalio": "Ray Dalio",
    "soros": "George Soros", "druckenmiller": "Stanley Druckenmiller", "simons": "Jim Simons",
    "bogle": "John C. Bogle",
}
# 공용 검색에서 파일 이름에 꼭 들어 있어야 하는 말(다른 사람 사진을 고르지 않게)
NAME_KEYS = {
    "graham": ("Benjamin Graham",), "buffett": ("Buffett",), "munger": ("Munger",), "lynch": ("Peter Lynch",),
    "fisher": ("Philip Fisher", "Philip A. Fisher", "Philip Arthur Fisher"), "klarman": ("Klarman",),
    "marks": ("Howard Marks",), "templeton": ("John Templeton", "John Marks Templeton"), "dalio": ("Dalio",),
    "soros": ("Soros",), "druckenmiller": ("Druckenmiller",), "simons": ("Simons",), "bogle": ("Bogle",),
}
# 사람이 원본을 보고 그 인물이 맞다고 확인한 파일 — 자동 발견보다 먼저 쓴다(2026-12-08 확인)
# 공용 검색은 이름만 같은 다른 사람(남북전쟁 병적부 'Edward Bogle', 오페라 가수 John Templeton의 집)을 골랐다 →
# 검색 결과는 자동으로 쓰지 않고 '검토 후보'로만 남긴다(REVIEW 폴더 → Actions 결과물).
PREFER = {
    "graham": "Benjamin Graham (1894-1976) in 1950.jpg",
    "buffett": "Warren Buffett at the 2015 SelectUSA Investment Summit (cropped).jpg",
    "munger": "Charlie Munger (cropped).jpg",
    "klarman": "Seth Klarman at 147th Preakness Stakes.jpg",
    "marks": "Howard Marks 2.17.12 (cropped).jpg",
    "dalio": "Web Summit 2018 - Forum - Day 2, November 7 HM1 7481 (44858045925).jpg",
    "soros": "George Soros - Festival Economia 2018 1.jpg",
    "simons": "James Simons 2007.jpg",
    "bogle": "Photo of a John C. Bogle By Bill Cramer.jpg",
}
REVIEW = ROOT / "_photo_review"     # 커밋하지 않는다 — 워크플로가 결과물로 올린다
# 얼굴 위치 — (가운데 x, 가운데 y, 정사각형 한 변) 모두 원본 폭·높이에 대한 비율. 사진을 보고 정했다(2026-12-08)
FOCUS = {
    "Warren Buffett at the 2015 SelectUSA Investment Summit (cropped).jpg": (0.52, 0.36, 0.80),
    "Seth Klarman at 147th Preakness Stakes.jpg": (0.58, 0.22, 0.60),
    "Benjamin Graham (1894-1976) in 1950.jpg": (0.51, 0.40, 0.64),
    "Howard Marks 2.17.12 (cropped).jpg": (0.50, 0.31, 0.80),
    "Charlie Munger (cropped).jpg": (0.48, 0.35, 0.84),
    "James Simons 2007.jpg": (0.33, 0.39, 0.33),
    "Photo of a John C. Bogle By Bill Cramer.jpg": (0.54, 0.35, 0.40),
    # 얼굴을 가깝게 찍은 사진 — 폭 전체로 넓혀 이마·턱이 잘리지 않게(자른 결과를 보고 고쳤다)
    "George Soros - Festival Economia 2018 1.jpg": (0.50, 0.42, 1.00),
    "Web Summit 2018 - Forum - Day 2, November 7 HM1 7481 (44858045925).jpg": (0.50, 0.36, 0.90),
}
FREE = re.compile(r"^(?:public domain|pd[- ]|cc0|cc[- ]by(?:-sa)?(?:[- ]\d\.\d)?)", re.I)
NOT_FREE = re.compile(r"fair use|non-?free|all rights reserved", re.I)


_LAST = [0.0]


def _pace(gap: float = 1.5) -> None:
    """위키미디어 요청 간격 — 2026-12-08 두 번째 실행에서 429(요청 제한)로 대표 사진 조회가 빠졌다."""
    wait = _LAST[0] + gap - time.time()
    if wait > 0:
        time.sleep(wait)
    _LAST[0] = time.time()


def _get(url: str, params: dict) -> dict:
    last = ""
    for attempt in range(4):
        try:
            _pace()
            r = requests.get(url, params=dict(params, format="json", formatversion=2), headers=UA, timeout=30)
            if r.status_code == 429:
                last = "429"
                time.sleep(min(float(r.headers.get("Retry-After") or 0) or 15 * (attempt + 1), 60))
                continue
            r.raise_for_status()
            return r.json()
        except Exception as exc:  # noqa: BLE001
            last = type(exc).__name__
            time.sleep(2 * (attempt + 1))
    print(f"    요청 실패({last}) — {url.split('/')[2]} {params.get('titles') or params.get('srsearch') or ''}")
    return {}


def text(v: str) -> str:
    """위키 메타데이터의 HTML 조각 → 짧은 글자."""
    t = html.unescape(re.sub(r"<[^>]+>", " ", str(v or "")))
    return re.sub(r"\s+", " ", t).strip()[:120]


def _uniq(xs: list[str]) -> list[str]:
    seen, out = set(), []
    for x in xs:
        if x and x not in seen:
            seen.add(x)
            out.append(x)
    return out


def candidates(pid: str, title: str) -> tuple[list[str], list[str]]:
    """(쓸 후보, 검토 후보). 쓸 후보 = 확인한 파일 → 위키데이터 대표 사진(P18) → 위키백과 대표 사진.
    검토 후보 = 공용 검색에서 파일 이름에 그 사람 이름이 든 것(사람이 보고 PREFER 에 넣기 전엔 쓰지 않는다)."""
    j = _get(ENWIKI, {"action": "query", "titles": title, "redirects": 1, "prop": "pageprops|pageimages",
                      "ppprop": "wikibase_item", "piprop": "name"})
    pages = (j.get("query") or {}).get("pages") or []
    page = pages[0] if pages else {}
    out: list[str] = [PREFER[pid]] if pid in PREFER else []
    qid = (page.get("pageprops") or {}).get("wikibase_item")
    if qid:
        w = _get(WIKIDATA, {"action": "wbgetclaims", "entity": qid, "property": "P18"})
        for c in (w.get("claims") or {}).get("P18", []):
            v = ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value")
            if v:
                out.append(str(v))
    if page.get("pageimage"):
        out.append(str(page["pageimage"]).replace("_", " "))
    review: list[str] = []
    if pid not in PREFER:
        s = _get(COMMONS, {"action": "query", "list": "search", "srnamespace": 6, "srlimit": 20,
                           "srsearch": f'"{NAME_KEYS[pid][0]}"'})
        keys = [k.lower() for k in NAME_KEYS[pid]]
        for hit in (s.get("query") or {}).get("search") or []:
            name = str(hit.get("title", "")).removeprefix("File:")
            if any(k in name.lower() for k in keys) and name.lower().endswith((".jpg", ".jpeg", ".png")):
                review.append(name)
    return _uniq(out), _uniq(review)


def commons_info(fname: str) -> tuple[dict | None, str]:
    """공용 파일 정보 → (정보, 거른 이유). 공용에 없거나(위키백과 로컬 = 대개 비자유) 자유 이용이 아니면 None."""
    j = _get(COMMONS, {"action": "query", "titles": f"File:{fname}", "prop": "imageinfo",
                       "iiprop": "url|extmetadata|mime|size", "iiurlwidth": SRC_WIDTH})
    pages = (j.get("query") or {}).get("pages") or []
    if not pages:
        return None, "조회 실패"
    if pages[0].get("missing") or not pages[0].get("imageinfo"):
        return None, "공용에 없음(위키백과 로컬 파일)"
    ii = pages[0]["imageinfo"][0]
    meta = ii.get("extmetadata") or {}
    lic = text((meta.get("LicenseShortName") or {}).get("value"))
    terms = " ".join(text((meta.get(k) or {}).get("value")) for k in ("UsageTerms", "Restrictions"))
    if not FREE.search(lic) or NOT_FREE.search(f"{lic} {terms}"):
        return None, f"라이선스 '{lic}'"
    if ii.get("mime") not in ("image/jpeg", "image/png"):
        return None, f"형식 {ii.get('mime')}"
    if min(ii.get("width") or 0, ii.get("height") or 0) < 160:
        return None, "너무 작음"
    return {"file": fname, "thumb": ii.get("thumburl") or ii.get("url"), "src": ii.get("descriptionurl"),
            "author": text((meta.get("Artist") or {}).get("value")) or text((meta.get("Credit") or {}).get("value"))
            or "작자 미상", "license": lic,
            "license_url": text((meta.get("LicenseUrl") or {}).get("value"))}, ""


def crop_face(data: bytes, fname: str) -> bytes:
    """얼굴 부분을 정사각형으로 잘라 SIDE×SIDE JPEG 로. 얼굴 위치를 모르면 위쪽 가운데."""
    from PIL import Image
    im = Image.open(io.BytesIO(data)).convert("RGB")
    w, h = im.size
    cx, cy, s = FOCUS.get(fname, (0.5, 0.32 if h > w else 0.42, 0.9 * min(w, h) / w))
    side = min(s * w, w, h)
    left = min(max(cx * w - side / 2, 0), w - side)
    top = min(max(cy * h - side / 2, 0), h - side)
    face = im.crop((round(left), round(top), round(left + side), round(top + side))).resize((SIDE, SIDE), Image.LANCZOS)
    buf = io.BytesIO()
    face.save(buf, "JPEG", quality=86, optimize=True, progressive=True)
    return buf.getvalue()


def _download(url: str) -> bytes:
    for attempt in range(6):
        _pace(3.0)                      # 이미지 서버(upload.wikimedia.org)는 요청 제한이 더 빡빡하다
        r = requests.get(url, headers=UA, timeout=60)
        if r.status_code == 429:
            time.sleep(min(float(r.headers.get("Retry-After") or 0) or 15 * (attempt + 1), 60))
            continue
        r.raise_for_status()
        return r.content
    raise RuntimeError("429 — 요청 제한")


def _review(pid: str, files: list[str], note: dict) -> None:
    """검토 후보의 원본을 REVIEW 폴더에 둔다(사람이 보고 PREFER·FOCUS 를 정한다)."""
    for i, fname in enumerate(files[:2]):       # 요청 제한 속에서 시간이 오래 걸린다 — 사람마다 2장만
        info, reason = commons_info(fname)
        if not info:
            continue
        try:
            (REVIEW / f"{pid}-cand{i}.jpg").write_bytes(_download(info["thumb"]))
            note[f"{pid}-cand{i}"] = {k: info[k] for k in ("file", "license", "author", "src")}
        except Exception:  # noqa: BLE001
            continue


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    REVIEW.mkdir(parents=True, exist_ok=True)
    credits: dict[str, dict] = {}
    review_note: dict[str, dict] = {}
    try:
        old = json.loads(CREDITS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = {}

    def keep_old(pid: str) -> bool:
        """일시적인 실패(요청 제한·조회 실패)면 지난번에 받은, 확인된 같은 파일의 사진을 그대로 둔다.
        2026-12-08: 429 로 막스·보글 내려받기가 실패하자 정리 단계가 멀쩡한 사진까지 지웠다."""
        prev = old.get(pid)
        if prev and prev.get("file") == PREFER.get(pid) and (OUT / f"{pid}.jpg").exists():
            credits[pid] = prev
            print(f"  {pid}: 일시적 실패 — 지난번 사진을 그대로 둔다")
            return True
        return False

    for pid, title in PAGES.items():
        got, why = None, []
        use, review = candidates(pid, title)
        for fname in use[:6]:
            got, reason = commons_info(fname)
            if got:
                break
            why.append(f"{fname[:50]} → {reason}")
        if not got and any(w.endswith("조회 실패") for w in why) and keep_old(pid):
            continue
        if not got:
            print(f"  {pid}: 자유 이용 사진 없음 — 이니셜로 그린다 (검토 후보 {len(review)}개)")
            for w in why[:6]:
                print(f"      {w}")
            _review(pid, review, review_note)
            continue
        print(f"  {pid}: 고름 — {got['file']}")
        try:
            raw = _download(got["thumb"])
            (REVIEW / f"{pid}-orig.jpg").write_bytes(raw)
            img = crop_face(raw, got["file"])
        except Exception as exc:  # noqa: BLE001
            print(f"  {pid}: 내려받기·자르기 실패 — {type(exc).__name__}")
            keep_old(pid)
            continue
        (OUT / f"{pid}.jpg").write_bytes(img)
        credits[pid] = dict({k: got[k] for k in ("file", "src", "author", "license", "license_url")},
                            ext="jpg", focus=got["file"] in FOCUS)
        print(f"  {pid}: {got['file']} · {got['license']} · {got['author'][:40]} · {len(img) // 1024}KB"
              f"{'' if got['file'] in FOCUS else ' · 얼굴 위치 미지정(위쪽 가운데)'}")
    keep = {CREDITS.name} | {f"{pid}.jpg" for pid in credits}
    for f in OUT.glob("*.*"):           # 출처 표기 없이 남는 사진이 없게
        if f.name not in keep:
            f.unlink()
    CREDITS.write_text(json.dumps(credits, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    (REVIEW / "review.json").write_text(json.dumps(review_note, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"사진 {len(credits)}/{len(PAGES)}명")
    return 0 if credits else 1


if __name__ == "__main__":
    sys.exit(main())
