"""
1단계: YouTube RSS 수집 + 1차 키워드 필터링(A/B/C).

동작:
  1. config.CHANNELS 의 각 채널 videos.xml(RSS) fetch
  2. 신규 영상 목록 확보 (published 최근순)
  3. 제목/설명에 A/B/C 키워드가 하나라도 걸리면 후보로 픽업

출력: 후보 영상 리스트(dict) — video_id, title, channel, published, matched_keywords

주의: 이 파일은 뼈대(skeleton)입니다. feedparser 미설치 환경에서도 import 가능하도록
      런타임 의존성은 함수 내부에서 로드합니다.
"""
from __future__ import annotations

import random
import re
import sys
import time
from datetime import date
from typing import Any

from config import CHANNELS, RSS_URL, ALL_KEYWORDS, SPECIFIC_KEYWORDS, MAX_AGE_DAYS

# 영문/숫자·공백·하이픈으로만 이루어진 키워드 판별 (단어 경계 매칭 대상)
_ASCII_KW = re.compile(r"^[a-z0-9][a-z0-9 \-]*$")


def _hits_in(text: str, keywords) -> list[str]:
    """주어진 키워드 집합 중 text 에 걸린 것들.

    영문 키워드는 단어 경계로 매칭해 짧은 약어(EV, ESS)가 development·business
    같은 일반 단어에 오검출되는 것을 막는다. 한글 키워드는 부분 문자열 매칭.
    """
    text_l = (text or "").lower()
    hits = []
    for kw in keywords:
        k = kw.lower()
        if _ASCII_KW.match(k):
            if re.search(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])", text_l):
                hits.append(kw)
        elif k in text_l:
            hits.append(kw)
    return hits


def match_keywords(text: str) -> list[str]:
    """단일 텍스트(주로 제목)에 대한 1차 키워드 필터."""
    return _hits_in(text, ALL_KEYWORDS)


def match_candidate(title: str, description: str = "") -> list[str]:
    """제목·설명을 구분해 매칭한다.

    설명글에는 채널 고정 상용구(해시태그·소개문)가 들어 있어, 거시 키워드
    (금리·관세·AI 등)로 매칭하면 배터리와 무관한 영상이 대량 유입된다.
    → 제목은 전체 키워드로, 설명은 배터리 직접·응용 키워드로만 매칭한다.
    """
    hits = _hits_in(title, ALL_KEYWORDS)
    if description:
        hits += [k for k in _hits_in(description, SPECIFIC_KEYWORDS) if k not in hits]
    return hits


# YouTube 가 datacenter IP / 기본 UA 요청을 간헐 차단(404/500/429)하므로
# 브라우저 헤더 + 재시도로 안정화한다.
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
RSS_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "application/atom+xml,application/xml,text/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ko,en-US;q=0.9,en;q=0.8",
    # 서버 요청 시 동의(consent) 리다이렉트/소프트 404 회피용 쿠키
    "Cookie": "CONSENT=YES+cb.20210328-17-p0.en+FX+000; SOCS=CAISEwgDEgk0ODE3Nzk3MjQaAmVuIAEaBgiA_LyaBg",
}
RSS_MAX_TRIES = 6
# 채널이 연달아 실패하면 채널 문제가 아니라 유튜브가 이 IP 를 통째로 막은 것이다.
# ※ 2026-11-15 03:03Z 실행: 15개 채널이 전부 404 였는데 채널마다 6회씩(약 57초) 재시도해
#   채널 점검 14분 + 수집 15분 = 29분을 날렸다(후보는 어차피 공식 API 열거로 채워졌다).
#   첫 채널은 끝까지 시도하고, 연속 실패가 쌓이면 2회 → 1회로 줄인다. 한 번 성공하면 원래대로 돌아온다.
_rss_fail_streak = 0
# 됐다 안 됐다 하면 연속 실패가 쌓이지 않아 채널마다 다시 여섯 번씩 두드린다. 2026-12-27 15:45 실행은 채널 점검에만 3분 8초를 썼다.
#   붐비는 때는 대개 낮이다. 기다린 시간이 이만큼 쌓이면 그 뒤로는 한 번씩만 — 후보는 공식 API 열거로도 채워진다.
RSS_PATIENCE_SEC = 60
_rss_waited = 0.0


def _tries_now() -> int:
    if _rss_waited > RSS_PATIENCE_SEC:
        return 1
    return RSS_MAX_TRIES if _rss_fail_streak == 0 else (2 if _rss_fail_streak == 1 else 1)


def _fetch_rss_bytes(url: str) -> tuple[bytes | None, Any]:
    """비-200 응답이면 백오프하며 재시도. (content, last_status)"""
    global _rss_fail_streak, _rss_waited
    import requests

    last = None
    tries = _tries_now()
    began = time.monotonic()
    for attempt in range(tries):
        try:
            r = requests.get(url, headers=RSS_HEADERS, timeout=10)
            last = r.status_code
            if r.status_code == 200 and r.content:
                _rss_fail_streak = 0
                if attempt:
                    _rss_waited += time.monotonic() - began
                return r.content, last
        except Exception as exc:  # noqa: BLE001
            last = f"err:{exc.__class__.__name__}"
        if attempt < tries - 1:
            time.sleep(2.5 * (attempt + 1) + random.random() * 1.5)
    _rss_fail_streak += 1
    _rss_waited += time.monotonic() - began
    return None, last


def fetch_channel(channel: dict[str, str]) -> list[dict[str, Any]]:
    """단일 채널 RSS 를 파싱해 영상 엔트리 리스트 반환."""
    import feedparser  # 런타임 의존성

    cid = channel["channel_id"]
    if not cid or cid.startswith("TODO"):
        print(f"  [skip] {channel['name']}: channel_id 미설정", file=sys.stderr)
        return []

    content, status = _fetch_rss_bytes(RSS_URL.format(channel_id=cid))
    if content is None:
        print(f"  [rss] {channel['name']}: 실패 status={status}"
              + (" (연속 실패 — 재시도를 줄였습니다)" if _rss_fail_streak > 1 else f" (재시도 {RSS_MAX_TRIES}회 소진)"),
              file=sys.stderr)
        return []

    from fetch_history import is_short

    feed = feedparser.parse(content)
    videos = []
    n_shorts = 0
    for e in feed.entries:
        title, desc = e.get("title", ""), (e.get("summary") or "")
        # RSS 는 영상 길이를 주지 않는다. 표식(#shorts)만으로 1차 제외하고,
        # 길이 기반 제외는 yt-dlp 열거(fetch_history) 쪽에서 처리한다.
        if is_short(None, title, desc):
            n_shorts += 1
            continue
        videos.append({
            "video_id": e.get("yt_videoid") or e.get("id", "").split(":")[-1],
            "title": title,
            "description": desc,
            "channel": channel["name"],
            "published": e.get("published", ""),
            "link": e.get("link", ""),
        })
    extra = f" · 쇼츠 제외 {n_shorts}개" if n_shorts else ""
    print(f"  [rss] {channel['name']}: entries={len(feed.entries)} status={status}{extra}")
    return videos


def _is_recent(published: str, max_age_days: int) -> bool:
    """published(예: '2026-07-28T10:00:00+00:00')가 최근 N일 이내인지. 날짜 불명이면 통과."""
    if not max_age_days:
        return True
    day = (published or "")[:10]
    try:
        pub = date(int(day[:4]), int(day[5:7]), int(day[8:10]))
    except (ValueError, IndexError):
        return True  # 날짜를 못 읽으면 굳이 버리지 않는다
    return (date.today() - pub).days <= max_age_days


def collect_candidates() -> list[dict[str, Any]]:
    """모든 채널을 돌며 1차 키워드 필터를 통과한 '최근' 후보를 모은다."""
    candidates = []
    stale = 0
    for i, ch in enumerate(CHANNELS):
        if i:
            time.sleep(1.0 + random.random())  # 채널 간 간격 (throttle 회피)
        try:
            for v in fetch_channel(ch):
                if not _is_recent(v.get("published", ""), MAX_AGE_DAYS):
                    stale += 1
                    continue  # 오래된 영상은 쿼터를 쓰지 않는다
                hits = match_candidate(v["title"], v["description"])
                if hits:
                    v["matched_keywords"] = hits
                    candidates.append(v)
        except Exception as exc:  # noqa: BLE001
            print(f"  [error] {ch['name']}: {exc}", file=sys.stderr)
    if stale:
        print(f"  [rss] 최근 {MAX_AGE_DAYS}일 초과로 제외: {stale}건")
    # 최신순 정렬 — 쿼터가 부족해도 가장 새로운 영상부터 처리되도록
    candidates.sort(key=lambda v: v.get("published", ""), reverse=True)
    return candidates


if __name__ == "__main__":
    found = collect_candidates()
    print(f"1차 키워드 필터 통과 후보: {len(found)}건")
    for v in found:
        print(f"  - [{v['channel']}] {v['title']}  ← {v['matched_keywords'][:3]}")
