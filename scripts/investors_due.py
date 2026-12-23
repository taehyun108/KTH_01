"""투자 거장 페이지를 지금 다시 만들어야 하나 — 표준 라이브러리만 쓴다(패키지 설치 전에 돈다).

왜 필요한가 (2026-12-14)
  GitHub 예약 실행이 이 저장소에서 8~17시간씩 늦게 돈다. 평일 16:40 KST(장 마감 뒤) 예약이
  다음 날 04:44~09:48 KST 에 돌았고(12-08~12-12), 한국 장중·주말에 돌면서 거래소 목록이 실패해
  한국 종목이 통째로 빠졌다. 그래서 장 마감 뒤에 다른 워크플로(리포트 아카이브)가 끝날 때마다 깨워 보고,
  '마지막 장 마감 뒤에 만든 페이지'가 이미 있으면 바로 끝낸다. 늦게 도착한 예약 실행이 저녁에 만든
  장 마감 페이지를 다음 날 아침 장중 값으로 덮어쓰지도 않는다.

규칙
  · 마지막 장 마감 = 가장 최근 평일 15:40 KST(종가가 정해진 뒤). 공휴일은 따로 세지 않는다
    (그날도 거래소 저장본에 직전 거래일 종가가 있어 페이지는 정상으로 나온다).
  · 저장된 페이지(site/data/investors.json)의 생성 시각이 그보다 앞이면 → 다시 만든다.
  · 한쪽 시장을 통째로 못 받은 페이지면 → 시각과 상관없이 다시 만든다(다음 깨움에서 재시도).
  · 전체를 다시 만들 때가 아니어도, 오늘 아침 6시(한국) 뒤에 만든 경제 뉴스가 없으면 → 경제 뉴스만 새로 만든다.
    주말·공휴일에도 매일 한 번이다(2026-12-23 사용자 요청: '매일 현재 경제 뉴스를 기반으로'). AI 를 못 써서 기본 문장이
    나간 날은 다음 깨움에서 다시 해 본다.

실행: python3 scripts/investors_due.py >> "$GITHUB_OUTPUT"   → 'run=true|false' 와 'mode=full|news'
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

KST = dt.timezone(dt.timedelta(hours=9))
CLOSE = dt.time(15, 40)
NEWS_FROM = dt.time(6, 0)
DATA = Path(__file__).resolve().parent.parent / "site/data/investors.json"


def last_close(now: dt.datetime) -> dt.datetime:
    """now 이전(같은 시각 포함) 가장 최근 평일 15:40 KST."""
    now = now.astimezone(KST)
    t = dt.datetime.combine(now.date(), CLOSE, KST)
    while t > now or t.weekday() >= 5:
        t = dt.datetime.combine(t.date() - dt.timedelta(days=1), CLOSE, KST)
    return t


def saved_state(path: Path = DATA) -> tuple[dt.datetime | None, bool]:
    """(마지막 생성 시각, 한쪽 시장을 통째로 못 받았나). 파일이 없거나 깨졌으면 (None, False)."""
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, False
    try:
        at = dt.datetime.strptime(str(d.get("generated_at", "")).replace("KST", "").strip(), "%Y-%m-%d %H:%M")
        at = at.replace(tzinfo=KST)
    except ValueError:
        at = None
    stats = d.get("stats") or {}
    missing = any(isinstance(stats.get(m), dict) and not stats[m].get("ok") for m in ("KR", "US"))
    return at, missing


def due(now: dt.datetime, last: dt.datetime | None, missing: bool = False) -> bool:
    return last is None or missing or last < last_close(now)


def saved_news(path: Path = DATA) -> dict:
    try:
        news = json.loads(path.read_text(encoding="utf-8")).get("news")
    except (OSError, ValueError, AttributeError):
        return {}
    return news if isinstance(news, dict) else {}


def news_due(now: dt.datetime, news: dict) -> bool:
    """오늘 아침 6시 뒤에 AI 가 정리한 경제 뉴스가 아직 없나."""
    now = now.astimezone(KST)
    start = dt.datetime.combine(now.date(), NEWS_FROM, KST)
    if now < start:
        return False
    try:
        at = dt.datetime.strptime(str(news.get("at", "")).replace("KST", "").strip(), "%Y-%m-%d %H:%M").replace(tzinfo=KST)
    except ValueError:
        return True
    return at < start or news.get("mode") != "ai"


def main() -> int:
    now = dt.datetime.now(KST)
    last, missing = saved_state()
    news = saved_news()
    mode = "full" if due(now, last, missing) else "news" if news_due(now, news) else ""
    print(f"run={'true' if mode else 'false'}")
    print(f"mode={mode}")
    print(f"마지막 생성 {last} · 마지막 장 마감 {last_close(now)} · 시장 누락 {missing} · 경제 뉴스 {news.get('at')}({news.get('mode')}) → "
          + {"full": "전체를 다시 만듭니다", "news": "경제 뉴스만 새로 만듭니다"}.get(mode, "이미 최신 — 건너뜁니다"), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
