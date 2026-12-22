"""새로 넣을 채널을 <실제 업로드>로 잰다 — 발행도, 모델 호출도 없다. 유튜브 공식 API 만 쓴다.

왜 필요한가 (2026-12-23)
  분석 한도가 넉넉해지자 다음 한계는 '볼 영상이 모자라는 것'이 됐다. 그런데 이름값이나 구독자 수로 채널을 고르면
  넣고 나서야 "배터리 얘기를 거의 안 한다", "쇼츠만 올린다", "하루 100편씩 쏟아져 다른 채널 몫을 다 먹는다"를 안다.
  그래서 넣기 전에 최근 업로드를 받아 수·길이·조회수·배터리 비율을 센다.

두 단계
  1) 찾기 — 검색어마다 최근 영상을 찾아 채널별로 모은다            (검색 한 번에 100유닛)
  2) 재기 — 채널마다 최근 업로드 50개를 받아 센다                  (채널당 2유닛)
  하루 무료 한도는 10,000유닛이고 아카이브 실행이 하루 300~600유닛을 쓴다. UNITS 를 넘기면 거기서 멈춘다.

실행 (Actions 의 'Scout channels' — 결과는 로그에만 남는다)
    SCOUT_NAMES="디일렉,티타임즈TV" SCOUT_HANDLES="@Asianometry" python scripts/scout_channels.py
    SCOUT_QUERIES="-"  검색 단계를 건너뛰고 적어 준 채널만 잰다
"""
from __future__ import annotations

import html
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from statistics import median

from config import (CHANNELS, KW_APPLICATION, KW_DIRECT, KW_EN_APPLICATION, KW_EN_DIRECT)
from fetch_rss import _hits_in, match_candidate
from yt_meta import _chunks, _iso8601_seconds, api_key

API = "https://www.googleapis.com/youtube/v3/"
DAYS = int(os.getenv("SCOUT_DAYS") or 45)
UNITS = int(os.getenv("SCOUT_UNITS") or 5000)
MIN_SEC = 240                       # 이보다 짧으면 쇼츠·예고로 본다
KEEP = {"ko": 40, "en": 30}         # 찾기에서 재기로 넘기는 채널 수

QUERIES = {
    "ko": ["이차전지 전망", "배터리 산업", "LG에너지솔루션 삼성SDI", "전고체 배터리", "ESS 에너지저장장치",
           "전기차 시장", "양극재 LFP", "중국 배터리 CATL BYD", "리튬 니켈 공급망", "전력망 데이터센터 전력"],
    "en": ["battery industry", "lithium ion battery market", "grid energy storage BESS", "EV market analysis",
           "solid state battery", "CATL BYD battery", "critical minerals lithium supply"],
}
# '셀'·'EV' 처럼 짧은 낱말은 여기서도 오검출되므로 뺀다(비율을 재는 용도라 놓치는 편이 낫다).
BATTERY = [k for k in KW_DIRECT + KW_EN_DIRECT if k not in ("셀",)]
# 종목 추천·선동성 제목 — 배터리 영상을 많이 올리는 국내 채널의 상당수가 이런 곳이었다(2026-12-23 첫 측정).
#   요약해 실으면 사이트가 '어느 종목을 사라'는 글을 퍼뜨리게 되므로, 찾기 단계에서 빼고 재기 결과에도 비율을 적는다.
HYPE = re.compile(r"긴급\s*속보|무조건\s*(?:사|모)|당장\s*(?:사|모으|매수)|지금\s*당장|1주라도|이\s*[‘’'\"“”]?\s*(?:주식|종목|기업)[‘’'\"“”]?\s*(?:하나|단|미친|벼락|사|모으|고민|1주)|"
                  r"미친\s*듯이|불기둥|텐베거|급등주|추천주|주식\s*추천|종목\s*추천|대장주|벼락\s*맞|초비상|마지막\s*기회|몰빵|떡상|🚨")
MAX_HYPE = 0.34
RELATED = BATTERY + [k for k in KW_APPLICATION + KW_EN_APPLICATION if k not in ("기아", "charging", "UPS", "PPA")]

_used = 0


def call(path: str, cost: int, **params) -> dict | None:
    """공식 API 한 번. 실패하면 None — 주소에 키가 들어 있으므로 오류 본문·주소는 찍지 않는다."""
    global _used
    import requests
    if _used + cost > UNITS:
        return None
    _used += cost
    try:
        r = requests.get(API + path, timeout=30, params={**params, "key": api_key()})
    except Exception as exc:  # noqa: BLE001
        print(f"  [scout] {path} 호출 실패 — {exc.__class__.__name__}", file=sys.stderr)
        return None
    if r.status_code != 200:
        print(f"  [scout] {path} HTTP {r.status_code}", file=sys.stderr)
        return None
    return r.json()


def hype(titles) -> float:
    """종목 추천·선동성 제목의 비율."""
    titles = [t for t in titles if t]
    return sum(1 for t in titles if HYPE.search(t)) / (len(titles) or 1)


def split(name: str) -> list[str]:
    return [x.strip() for x in re.split(r"[,\n]", os.getenv(name) or "") if x.strip()]


def discover() -> dict[str, dict]:
    """검색어마다 최근 영상을 찾아 채널별로 모은다. {channel_id: {"lang", "name", "hits": {영상id: 제목}, "queries": {검색어}}}"""
    given = split("SCOUT_QUERIES")
    plan = QUERIES if not given else {} if given == ["-"] else {
        "ko": [q for q in given if re.search("[가-힣]", q)], "en": [q for q in given if not re.search("[가-힣]", q)]}
    since = (datetime.now(timezone.utc) - timedelta(days=DAYS)).strftime("%Y-%m-%dT00:00:00Z")
    found: dict[str, dict] = {}
    for lang, queries in plan.items():
        for q in queries:
            for length in ("medium", "long"):           # 4~20분 · 20분 이상
                d = call("search", 100, part="snippet", type="video", q=q, maxResults=50, order="relevance",
                         publishedAfter=since, videoDuration=length, relevanceLanguage=lang,
                         regionCode="KR" if lang == "ko" else "US",
                         fields="items(id(videoId),snippet(channelId,channelTitle,title))")
                for it in (d or {}).get("items") or []:
                    s = it["snippet"]
                    c = found.setdefault(s["channelId"], {"lang": lang, "name": s.get("channelTitle") or "", "hits": {}, "queries": set()})
                    c["hits"][it["id"].get("videoId")] = html.unescape(s.get("title") or "")
                    c["queries"].add(q)
    return found


def resolve(found: dict[str, dict]) -> None:
    """이름·핸들로 적어 준 채널을 더한다. 이름 검색은 100유닛이라 핸들을 아는 곳은 핸들로 적는 편이 낫다."""
    for h in split("SCOUT_HANDLES"):
        d = call("channels", 1, part="id", forHandle=h, fields="items(id)")
        ids = [x["id"] for x in (d or {}).get("items") or []]
        print(f"  [scout] 핸들 {h} → {ids[0] if ids else '없음'}")
        for i in ids:
            found.setdefault(i, {"lang": "", "name": "", "hits": {}, "queries": set()})["asked"] = h
    for n in split("SCOUT_NAMES"):
        d = call("search", 100, part="snippet", type="channel", q=n, maxResults=3,
                 fields="items(id(channelId),snippet(title))")
        got = [(x["id"]["channelId"], x["snippet"]["title"]) for x in (d or {}).get("items") or []]
        print(f"  [scout] 이름 '{n}' → {got}")
        for i, _ in got[:2]:
            found.setdefault(i, {"lang": "", "name": "", "hits": {}, "queries": set()})["asked"] = n


def summarize(videos: list[dict], now: datetime) -> dict:
    """최근 업로드 목록 → 하루 몇 편, 얼마나 길고, 얼마나 배터리 이야기인가. 네트워크 없음.

    videos: [{"title","description","published"(datetime),"duration"(초|None),"live","views"}]
    업로드가 잦은 곳은 50개가 하루치도 안 되므로 <목록이 걸친 기간>으로 나눈다(최대 30일).
    """
    v = [x for x in videos if x["live"] == "none" and x["duration"]]
    oldest = min((x["published"] for x in videos), default=now)
    span = min(30.0, max(0.5, (now - oldest).total_seconds() / 86400))
    recent = [x for x in v if (now - x["published"]).total_seconds() / 86400 <= 30]
    body = [x for x in recent if x["duration"] >= MIN_SEC]
    direct = [x for x in body if _hits_in(x["title"], BATTERY)]
    related = [x for x in body if _hits_in(x["title"], RELATED)]
    passed = [x for x in body if match_candidate(x["title"], x["description"])]
    n = len(body) or 1
    return {
        "per_day": len(body) / span, "shorts": 1 - len(body) / (len(recent) or 1),
        "direct": len(direct) / n, "related": len(related) / n, "passed": len(passed) / n,
        "battery_per_day": len(direct) / span, "related_per_day": len(related) / span, "passed_per_day": len(passed) / span,
        "minutes": median([x["duration"] / 60 for x in body]) if body else 0,
        "views": int(median([x["views"] for x in body])) if body else 0,
        "count": len(body), "span": span, "hype": hype(x["title"] for x in body),
        "titles": [x["title"] for x in (direct or related or body)[:4]],
    }


def measure(ids: list[str]) -> list[dict]:
    info: dict[str, dict] = {}
    for part in _chunks(ids, 50):
        d = call("channels", 1, part="snippet,statistics,contentDetails", id=",".join(part), maxResults=50)
        for it in (d or {}).get("items") or []:
            info[it["id"]] = it
    now, rows = datetime.now(timezone.utc), []
    for cid, it in info.items():
        up = (it.get("contentDetails") or {}).get("relatedPlaylists", {}).get("uploads")
        d = call("playlistItems", 1, part="contentDetails", playlistId=up, maxResults=50,
                 fields="items(contentDetails(videoId))") if up else None
        vids = [x["contentDetails"]["videoId"] for x in (d or {}).get("items") or []]
        d = call("videos", 1, part="snippet,contentDetails,statistics", id=",".join(vids),
                 fields=("items(id,snippet(title,description,publishedAt,liveBroadcastContent,defaultAudioLanguage),"
                         "contentDetails(duration),statistics(viewCount))")) if vids else None
        videos, langs = [], defaultdict(int)
        for x in (d or {}).get("items") or []:
            s = x["snippet"]
            langs[(s.get("defaultAudioLanguage") or "?")[:2]] += 1
            videos.append({"title": s.get("title") or "", "description": s.get("description") or "",
                           "published": datetime.fromisoformat(s["publishedAt"].replace("Z", "+00:00")),
                           "duration": _iso8601_seconds((x.get("contentDetails") or {}).get("duration", "")),
                           "live": s.get("liveBroadcastContent") or "none",
                           "views": int((x.get("statistics") or {}).get("viewCount") or 0)})
        if not videos:
            continue
        rows.append({"id": cid, "name": it["snippet"]["title"], "handle": it["snippet"].get("customUrl") or "",
                     "subs": int((it.get("statistics") or {}).get("subscriberCount") or 0),
                     "lang": max(langs, key=langs.get), **summarize(videos, now)})
    return rows


def main() -> int:
    if not api_key():
        print("YOUTUBE_API_KEY 가 없어 잴 수 없습니다.", file=sys.stderr)
        return 1
    have = {c["channel_id"] for c in CHANNELS}
    found = discover()
    print(f"찾기 — 채널 {len(found)}곳 (이미 넣은 곳 {len(have & set(found))}곳) · {_used}유닛")
    resolve(found)
    keep = [i for i, c in found.items() if c.get("asked")]
    tips = [i for i, c in found.items() if i not in keep and hype(c["hits"].values()) >= MAX_HYPE]
    print(f"  종목 추천성 제목이 많은 {len(tips)}곳은 뺍니다: " + ", ".join(found[i]["name"][:16] for i in tips[:40]))
    for lang, n in KEEP.items():
        pool = sorted((i for i, c in found.items() if c["lang"] == lang and i not in keep and i not in tips),
                      key=lambda i: (-len(found[i]["hits"]), -len(found[i]["queries"])))
        keep += pool[:n]
        print(f"  {lang} 못 잰 곳(걸린 수 2 이상): " + ", ".join(f"{found[i]['name'][:22]}({len(found[i]['hits'])})" for i in pool[n:n + 90]
                                                            if len(found[i]["hits"]) >= 2))
    rows = measure([i for i in dict.fromkeys(keep) if i not in have])
    rows.sort(key=lambda r: (-r["related_per_day"], -r["battery_per_day"]))
    print(f"재기 — 채널 {len(rows)}곳 · 모두 {_used}유닛\n")
    print("하루 편수(4분↑) | 배터리% | 관련% | 우리 키워드% | 추천성 제목% | 길이(분) | 조회 중앙값 | 구독 | 언어 | 검색에 걸린 수 | 이름 | 핸들 | id")
    for r in rows:
        f = found.get(r["id"], {})
        print(f"ROW|{r['per_day']:.2f}|{r['direct']:.0%}|{r['related']:.0%}|{r['passed']:.0%}|{r['hype']:.0%}|{r['minutes']:.0f}|{r['views']}|"
              f"{r['subs']}|{r['lang']}|{len(f.get('hits', ()))}|{r['name']}|{r['handle']}|{r['id']}|{f.get('asked', '')}")
        for t in r["titles"]:
            print(f"    · {t[:90]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
