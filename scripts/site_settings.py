"""관리자 페이지(site/admin/)에서 고치는 설정 — 채널 목록 · 지난 영상 채우기 · 건너뛸 제목 낱말 · 텔레그램 알림 · 비밀번호 오류 알림 메일.

저장하는 곳은 site/data/settings.json 하나다. 화면은 그 파일을 읽어 보여 주고, 바꾸는 일은 저장소 주인이 연 GitHub 이슈를
admin.yml 이 받아 admin_apply.py 로 확인한 뒤에만 한다. 파이프라인은 config.py 를 거쳐 읽는다.

파일이 없거나 틀린 곳이 있으면 그 부분만 아래 기본값으로 돌아간다 — 설정 하나가 잘못돼 발행이 통째로 멈추지 않게.
표준 라이브러리만 쓴다(패키지를 설치하지 않는 워크플로에서도 읽는다).
"""
from __future__ import annotations

import copy
import json
import os
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

PATH = Path(__file__).resolve().parent.parent / "site/data/settings.json"
VERSION = 1
CHANNEL_ID = re.compile(r"UC[\w-]{22}")
EARLIEST = "2020-01-01"         # 지난 영상을 거슬러 올라갈 수 있는 가장 앞 날짜
MAX_CHANNELS, MAX_WORDS, MAX_NAME, MAX_ALERTS = 60, 50, 40, 5
# 알림 받을 메일은 주소를 적지 않는다 — 이 파일은 누구나 볼 수 있다. 가린 주소(보여 주기용)와, 메일을 대신 보내 주는 FormSubmit 이
#   주소 대신 쓰라고 준 문자열만 적는다. 그 문자열로는 메일을 보낼 수만 있고 주소는 알 수 없다.
ALERT_NAME = re.compile(r"[^\s@<>|•]{1,4}•••[^\s@<>|•]{0,2}@[\w.-]{3,60}")
ALERT_CODE = re.compile(r"(?:el/)?[A-Za-z0-9]{6,64}")

DEFAULT: dict[str, Any] = {
    "v": VERSION,
    "changed": "",
    "channels": [{"id": cid, "name": name, "on": True} for name, cid in (
        # 국내 경제·시사 채널
        ("삼프로TV", "UChlv4GSd7OQl3js-jkLOnFA"),
        ("슈카월드", "UCsJ6RuBiTVWRX156FVbeaGg"),
        ("언더스탠딩", "UCIUni4ScRp4mqPXsxy62L5w"),
        ("소수몽키", "UCC3yfxS5qC6PCwDzetUuEWg"),
        ("슈퍼개미 이세무사TV", "UCowHl0BGalL433P6bCBgeKA"),
        ("손석희의 12시", "UCSb2WFb8m73erqFmP04Mokw"),
        ("손에 잡히는 경제", "UCiYbaVEODktcsh09454Grow"),
        ("박종훈의 지식한방", "UCOB62fKRT7b73X7tRxMuN2g"),
        # 전인구경제연구소는 사용자 요청으로 뺐다(다시 넣지 않는다)
        # 해외 거시경제·시사 채널(영어)
        ("Patrick Boyle", "UCASM0cgfkJxQ1ICmRilfHLw"),
        ("Economics Explained", "UCZ4AMrDcNrfy3X6nsU8-rPg"),
        ("ColdFusion", "UC4QZ_LsYcvcq7qOsOhpAX4A"),
        ("Money & Macro", "UCCKpicnIwBP3VPxBAZWDeNA"),
        ("The Plain Bagel", "UCFCEuCsyWP0YkP3CZ3Mr01Q"),
        ("CNBC International", "UCo7a6riBFJ3tkeHjvkXPn1g"),
        ("The Wall Street Journal", "UCK7tptUDHh-RYDsdxO1-5QQ"),
    )],
    "past": {"on": True, "since": "2026-07-01"},      # 지난 영상을 채울지, 어디까지 거슬러 올라갈지(1~6월은 너무 오래된 이야기라 보지 않는다 — 2026-12-28 사용자)
    "skip_words": [],                                   # 제목에 이 낱말이 있으면 글을 만들지 않는다
    "telegram": True,                                   # 새 글 알림을 텔레그램으로 보낼지
    "alerts": [],                                       # 마스터 비밀번호를 잇달아 3번 틀리면 알릴 메일 [{"name": 가린 주소, "code": FormSubmit 문자열}]
}


def wrong(key: str, value: Any, today: str = "") -> str:
    """이 값이 왜 안 되는지. 괜찮으면 빈 문자열."""
    if key == "channels":
        if not isinstance(value, list) or not 1 <= len(value) <= MAX_CHANNELS:
            return f"채널은 1~{MAX_CHANNELS}개여야 합니다"
        ids, names = set(), set()
        for c in value:
            if not isinstance(c, dict) or not isinstance(c.get("on"), bool):
                return "채널 한 줄의 모양이 틀렸습니다"
            cid, name = str(c.get("id") or ""), str(c.get("name") or "").strip()
            if not CHANNEL_ID.fullmatch(cid):
                return f"채널 번호가 틀렸습니다: {cid[:30]}"
            if not 1 <= len(name) <= MAX_NAME or re.search(r"[<>\n\r|]", name):
                return f"채널 이름이 틀렸습니다: {name[:30]}"
            if cid in ids or name in names:
                return f"같은 채널이 두 번 들어 있습니다: {name}"
            ids.add(cid)
            names.add(name)
        return "" if any(c["on"] for c in value) else "켜 둔 채널이 하나는 있어야 합니다"
    if key == "past":
        if not isinstance(value, dict) or not isinstance(value.get("on"), bool):
            return "지난 영상 설정의 모양이 틀렸습니다"
        since = str(value.get("since") or "")
        try:
            date.fromisoformat(since)
        except ValueError:
            return f"날짜가 틀렸습니다: {since[:20]}"
        return "" if EARLIEST <= since <= (today or date.today().isoformat()) else f"날짜는 {EARLIEST} 부터 오늘까지여야 합니다: {since}"
    if key == "skip_words":
        if not isinstance(value, list) or len(value) > MAX_WORDS:
            return f"건너뛸 낱말은 {MAX_WORDS}개까지입니다"
        bad = next((w for w in value if not isinstance(w, str) or not 2 <= len(w.strip()) <= 30 or "\n" in w), None)
        return "" if bad is None else f"낱말은 두 글자에서 서른 글자까지입니다: {str(bad)[:20]}"
    if key == "telegram":
        return "" if isinstance(value, bool) else "켜짐·꺼짐이 아닙니다"
    if key == "alerts":
        if not isinstance(value, list) or len(value) > MAX_ALERTS:
            return f"알림 받을 메일은 {MAX_ALERTS}곳까지입니다"
        for a in value:
            if not isinstance(a, dict) or set(a) != {"name", "code"}:
                return "알림 메일 한 줄의 모양이 틀렸습니다"
            if not ALERT_NAME.fullmatch(str(a["name"])):        # 가리지 않은 주소가 공개 저장소에 올라가는 것을 막는다
                return "메일 주소는 가린 모양으로만 적을 수 있습니다"
            if not ALERT_CODE.fullmatch(str(a["code"])):
                return "메일 코드의 모양이 틀렸습니다"
        return "" if len({a["code"] for a in value}) == len(value) else "같은 메일이 두 번 들어 있습니다"
    return "모르는 설정입니다"


KEYS = ("channels", "past", "skip_words", "telegram", "alerts")


def load(path: Path = PATH) -> dict[str, Any]:
    """설정 한 벌. 틀린 부분만 기본값으로 바꾸고 무엇을 바꿨는지 알린다."""
    out = copy.deepcopy(DEFAULT)
    if path == PATH and os.getenv("KTH_SETTINGS") == "default":     # 검사용 — 발행 앞의 검사가 관리자가 바꾼 설정에 흔들려 멈추지 않게
        return out
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("모양이 틀림")
    except (OSError, ValueError) as exc:
        print(f"  [설정] {path.name} 을 읽지 못해 기본 설정으로 갑니다 — {type(exc).__name__}", file=sys.stderr)
        return out
    out["changed"] = str(data.get("changed") or "")
    for key in KEYS:
        if key not in data:
            continue
        if (why := wrong(key, data[key])):
            print(f"  [설정] '{key}' 는 기본값으로 갑니다 — {why}", file=sys.stderr)
        else:
            out[key] = data[key]
    return out


def save(data: dict[str, Any], path: Path = PATH) -> None:
    for key in KEYS:
        if (why := wrong(key, data.get(key))):
            raise ValueError(why)
    path.write_text(json.dumps({"v": VERSION, "changed": data.get("changed", ""), **{k: data[k] for k in KEYS}}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def skipped(title: str, words: list[str]) -> str:
    """제목에 든 '건너뛸 낱말'. 없으면 빈 문자열. 띄어쓰기와 대소문자는 보지 않는다."""
    flat = re.sub(r"\s+", "", title or "").lower()
    return next((w for w in words if re.sub(r"\s+", "", w).lower() in flat), "")
