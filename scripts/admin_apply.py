"""관리자 페이지(site/admin/)의 요청을 확인하고 반영한다 — admin.yml 이 부른다.

  흐름   화면에서 [저장] → GitHub 새 이슈("[관리] …")가 열린다 → 저장소 주인이 초록 버튼을 누른다
         → admin.yml 이 <저장소 주인이 연 이슈만> 받아 여기로 넘긴다 → 확인·반영 → 결과를 이슈에 적고 닫는다

  실제 권한은 GitHub 로그인이 지킨다. 화면의 마스터 비밀번호는 실수를 막는 자물쇠일 뿐이다 — 사이트도 저장소도 공개라
  비밀번호만으로는 아무것도 바꿀 수 없고, 바꾸는 길은 이 스크립트 하나뿐이다. 그래서 여기서 정해 둔 일(OPS)만,
  값을 하나하나 확인하고 한다. 요청에 적힌 글을 명령으로 돌리는 일은 없다.

  python3 scripts/admin_apply.py apply     요청(REQUEST 또는 ISSUE_BODY)을 읽어 파일을 고친다
  python3 scripts/admin_apply.py finish    커밋이 올라간 뒤 다른 워크플로를 부르고, 결과를 이슈에 적고 닫는다

표준 라이브러리만 쓴다.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import site_settings as S

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "site/data/lock.json"
MAX_OPS, MAX_BODY, MAX_POSTS = 40, 20_000, 30
KST = timezone(timedelta(hours=9))

# 처음 비밀번호의 해시(예전에 화면에 적혀 있던 값 — 바꾸기 전까지만 쓴다). 비밀번호를 잊으면 'password.reset' 이 여기로 되돌린다
FIRST_LOCK = {"v": 1, "salt": "a979ac21bafb1a395f34d7d449733488", "iter": 600_000,
              "hash": "cf1ada5b60469ee1220ac40a0148f8c83d45e83db3c566e89721115819fdf64a", "first": True}

# 화면에서 부를 수 있는 실행 — 이름표 → (워크플로 파일, 넘길 값, 부르는 말)
RUNS: dict[str, tuple[str, dict[str, str], str]] = {
    "archive": ("archive.yml", {}, "새 글 발행"),
    "investors": ("investors.yml", {}, "투자 거장 전체 다시 만들기"),
    "news": ("investors.yml", {"news_only": "true"}, "경제 뉴스 토론만 다시 만들기"),
    "trade": ("trade-watch.yml", {}, "통상 소식 점검"),
    "deploy": ("pages.yml", {}, "사이트 다시 배포"),
}
YT_VIDEO = re.compile(r"(?:https?://)?(?:www\.|m\.)?(?:youtube\.com/(?:watch\?(?:[^#\s]*&)?v=|shorts/|embed/|live/)|youtu\.be/)([\w-]{11})(?:[?&#/]\S*)?")


class Refused(Exception):
    """요청을 들어줄 수 없다 — 까닭은 사용자에게 그대로 보여 준다."""


# ── 요청 읽기 ────────────────────────────────────────────────────────────
def parse(text: str) -> list[dict[str, Any]]:
    """이슈 본문(또는 JSON)에서 할 일 목록을 꺼낸다."""
    text = (text or "").strip()
    if text.lower() == "reset":                 # Actions 화면에서 비밀번호를 처음 값으로 되돌릴 때
        return [{"op": "password.reset"}]
    if len(text) > MAX_BODY:
        raise Refused("요청이 너무 깁니다")
    m = re.search(r"```json\s*(\{.*?\})\s*```", text, re.S)
    try:
        data = json.loads(m[1] if m else text)
    except ValueError:
        raise Refused("요청 내용을 읽지 못했습니다 — 관리자 페이지에서 다시 보내 주세요") from None
    ops = data.get("ops") if isinstance(data, dict) else None
    if not isinstance(ops, list) or not ops or not all(isinstance(o, dict) for o in ops):
        raise Refused("할 일이 들어 있지 않습니다")
    if len(ops) > MAX_OPS:
        raise Refused(f"한 번에 {MAX_OPS}가지까지만 바꿀 수 있습니다")
    return ops


# ── 유튜브 채널 찾기 ─────────────────────────────────────────────────────
def _youtube(path: str, **params: str) -> list[dict[str, Any]]:
    key = (os.getenv("YOUTUBE_API_KEY") or "").strip()
    if not key:
        raise Refused("유튜브 열쇠(YOUTUBE_API_KEY)가 없어 채널을 확인하지 못했습니다")
    url = f"https://www.googleapis.com/youtube/v3/{path}?" + urllib.parse.urlencode({**params, "key": key})
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            return json.load(r).get("items") or []
    except urllib.error.HTTPError as exc:          # 응답 본문에는 열쇠 조각이 섞일 수 있어 번호만 알린다(공개 로그)
        raise Refused(f"유튜브가 답하지 않았습니다(HTTP {exc.code})") from None
    except (OSError, ValueError):
        raise Refused("유튜브에 물어보지 못했습니다 — 잠시 뒤 다시 해 주세요") from None


def find_channel(text: str, ask: Callable[..., list[dict]] = _youtube) -> tuple[str, str, int]:
    """채널 주소·@이름·채널 번호·영상 주소 → (채널 번호, 채널 이름, 올린 영상 수)."""
    raw = urllib.parse.unquote(str(text or "")).strip()
    if not raw or len(raw) > 300:
        raise Refused("채널 주소가 비어 있거나 너무 깁니다")
    want: list[dict[str, str]] = []
    if (m := re.search(r"(?<![\w-])(UC[\w-]{22})(?![\w-])", raw)):
        want = [{"id": m[1]}]
    elif (m := YT_VIDEO.search(raw)):
        got = ask("videos", part="snippet", id=m[1])
        if not got:
            raise Refused("그 영상을 찾지 못했습니다")
        want = [{"id": got[0]["snippet"]["channelId"]}]
    elif (m := re.search(r"(?:^|/)@([^/?#\s]{2,60})", raw)):
        want = [{"forHandle": "@" + m[1]}]
    elif (m := re.search(r"youtube\.com/(?:user|c)/([^/?#\s]{2,60})", raw)):
        want = [{"forUsername": m[1]}, {"forHandle": "@" + m[1]}]
    elif re.fullmatch(r"[^\s/?#:]{2,60}", raw):
        want = [{"forHandle": "@" + raw}]
    for q in want:
        got = ask("channels", part="snippet,statistics", **q)
        if got:
            c = got[0]
            if not S.CHANNEL_ID.fullmatch(str(c.get("id"))):
                break
            return c["id"], str(c["snippet"]["title"]), int((c.get("statistics") or {}).get("videoCount") or 0)
    raise Refused(f"채널을 찾지 못했습니다: {raw[:60]}")


def clean_name(name: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[<>|\r\n]", " ", str(name or ""))).strip()[:S.MAX_NAME].strip()


# ── 할 일 ────────────────────────────────────────────────────────────────
class Desk:
    """요청 하나를 처리하는 동안의 상태 — 고친 설정, 부를 실행, 한 일과 못 한 일."""

    def __init__(self, settings: dict[str, Any], today: str = "") -> None:
        self.cfg, self.today = settings, today
        self.dirty = False
        self.runs: list[dict[str, Any]] = []
        self.done: list[str] = []
        self.failed: list[str] = []
        self.files = False                      # 저장소의 파일을 고쳤나(커밋이 있어야 하나)

    def channel(self, op: dict) -> dict[str, Any]:
        c = next((c for c in self.cfg["channels"] if c["id"] == op.get("id")), None)
        if not c:
            raise Refused("목록에 없는 채널입니다")
        return c

    def put(self, key: str, value: Any) -> None:
        if (why := S.wrong(key, value, self.today)):
            raise Refused(why)
        self.cfg[key] = value
        self.dirty = self.files = True


def channel_add(d: Desk, op: dict) -> str:
    cid, title, n = find_channel(op.get("url", ""))
    name = clean_name(op.get("name", "")) or clean_name(title)
    old = next((c for c in d.cfg["channels"] if c["id"] == cid), None)
    if old:
        if old["on"]:
            return f"채널 '{old['name']}' 은 이미 목록에 있습니다"
        d.put("channels", [{**c, "on": True} if c["id"] == cid else c for c in d.cfg["channels"]])
        return f"이미 있던 채널 '{old['name']}' 을 다시 켰습니다"
    if not n:
        raise Refused(f"'{title}' 은 올린 영상이 없는 채널입니다")
    d.put("channels", d.cfg["channels"] + [{"id": cid, "name": name, "on": True}])
    return f"채널 추가: {name} (영상 {n:,}편)"


def channel_switch(on: bool) -> Callable[[Desk, dict], str]:
    def run(d: Desk, op: dict) -> str:
        c = d.channel(op)
        d.put("channels", [{**x, "on": on} if x["id"] == c["id"] else x for x in d.cfg["channels"]])
        return f"채널 {'켜기' if on else '끄기'}: {c['name']}"
    return run


def channel_remove(d: Desk, op: dict) -> str:
    import backlog
    c = d.channel(op)
    d.put("channels", [x for x in d.cfg["channels"] if x["id"] != c["id"]])
    state = backlog.load()
    gone = [v for v, row in state["items"].items() if row[2] == c["name"]]
    for v in gone:
        del state["items"][v]
    state["through"].pop(c["id"], None)           # 나중에 다시 넣으면 처음부터 받는다
    if state["since"]:
        backlog.save(state)
    return f"채널 빼기: {c['name']}" + (f" (기다리던 지난 영상 {len(gone):,}편도 뺐습니다. 이미 올린 글은 남습니다)" if gone else " (이미 올린 글은 남습니다)")


def past(d: Desk, op: dict) -> str:
    v = {"on": op.get("on"), "since": str(op.get("since") or d.cfg["past"]["since"])}
    d.put("past", v)
    return f"지난 영상 채우기: {'켜짐' if v['on'] else '꺼짐'} · {v['since']} 까지"


def skip_words(d: Desk, op: dict) -> str:
    raw = op.get("words")
    words = list(dict.fromkeys(re.sub(r"\s+", " ", str(w)).strip() for w in raw)) if isinstance(raw, list) else raw
    d.put("skip_words", [w for w in words if w] if isinstance(words, list) else words)
    return "건너뛸 제목 낱말: " + (", ".join(d.cfg["skip_words"]) or "없음")


def telegram(d: Desk, op: dict) -> str:
    d.put("telegram", op.get("on"))
    return f"텔레그램 새 글 알림: {'켜짐' if d.cfg['telegram'] else '꺼짐'}"


def password(d: Desk, op: dict) -> str:
    salt, digest, n = str(op.get("salt") or ""), str(op.get("hash") or ""), op.get("iter")
    if not re.fullmatch(r"[0-9a-f]{32}", salt) or not re.fullmatch(r"[0-9a-f]{64}", digest) or not isinstance(n, int) or not 300_000 <= n <= 2_000_000:
        raise Refused("비밀번호 요청의 모양이 틀렸습니다 — 관리자 페이지에서 다시 바꿔 주세요")
    LOCK.write_text(json.dumps({"v": 1, "salt": salt, "iter": n, "hash": digest, "first": False}, indent=1) + "\n", encoding="utf-8")
    d.files = True
    return "마스터 비밀번호를 바꿨습니다"


def password_reset(d: Desk, op: dict) -> str:
    LOCK.write_text(json.dumps(FIRST_LOCK, indent=1) + "\n", encoding="utf-8")
    d.files = True
    return "마스터 비밀번호를 처음 값으로 되돌렸습니다 — 관리자 페이지에서 새로 정해 주세요"


def run_workflow(d: Desk, op: dict) -> str:
    what = RUNS.get(str(op.get("what")))
    if not what:
        raise Refused("모르는 실행입니다")
    d.runs.append({"file": what[0], "inputs": what[1], "say": what[2]})
    return ""


def post_delete(d: Desk, op: dict) -> str:
    """영상 번호로 지운다 — 글 번호는 한글이라 주소에 담으면 아홉 배로 길어진다(GitHub 는 8천 자가 넘는 주소를 받지 않는다)."""
    import report_archive
    import seen_store
    vids = op.get("videos")
    if not isinstance(vids, list) or not 1 <= len(vids) <= MAX_POSTS or not all(isinstance(v, str) and v for v in vids):
        raise Refused(f"글은 한 번에 {MAX_POSTS}편까지 지울 수 있습니다")
    gone = report_archive.remove_video_ids(vids)
    if not gone:
        raise Refused("지울 글을 찾지 못했습니다(이미 지워졌을 수 있습니다)")
    store = seen_store.load()                   # 적어 두지 않으면 다음 실행이 새 영상인 줄 알고 다시 만든다
    for r in gone:
        seen_store.record(store, r.get("video_id", ""), seen_store.REASON_DELETED, r.get("title", ""))
    seen_store.save(store)
    d.files = True
    return f"글 {len(gone)}편 지우기: " + " / ".join(str(r.get("title", ""))[:40] for r in gone[:5]) + (f" 외 {len(gone) - 5}편" if len(gone) > 5 else "")


def post_send(d: Desk, op: dict) -> str:
    import report_archive
    vid = str(op.get("video") or "")
    r = next((r for r in report_archive.load() if vid and r.get("video_id") == vid), None)
    if not r:
        raise Refused("보낼 글을 찾지 못했습니다(이미 지워졌을 수 있습니다)")
    d.runs.append({"file": "send-report.yml", "inputs": {"report_id": r["id"]}, "say": f"텔레그램으로 보내기: {str(r.get('title', ''))[:50]}"})
    return ""


def post_make(d: Desk, op: dict) -> str:
    m = YT_VIDEO.fullmatch(str(op.get("url") or "").strip())
    if not m:
        raise Refused("유튜브 영상 주소가 아닙니다")
    d.runs.append({"file": "summarize-url.yml", "inputs": {"video_url": f"https://www.youtube.com/watch?v={m[1]}"}, "say": f"유튜브 주소로 글 만들기: {m[1]}"})
    return ""


OPS: dict[str, Callable[[Desk, dict], str]] = {
    "channel.add": channel_add, "channel.on": channel_switch(True), "channel.off": channel_switch(False), "channel.remove": channel_remove,
    "past": past, "skip_words": skip_words, "telegram": telegram,
    "password": password, "password.reset": password_reset,
    "run": run_workflow, "post.delete": post_delete, "post.send": post_send, "post.make": post_make,
}


def carry_out(ops: list[dict[str, Any]], settings: dict[str, Any], today: str = "") -> Desk:
    """할 일을 차례로 한다. 하나가 안 되면 그것만 빼고 나머지는 한다."""
    d = Desk(settings, today)
    for op in ops:
        do = OPS.get(str(op.get("op")))
        try:
            if not do:
                raise Refused(f"모르는 일입니다: {str(op.get('op'))[:30]}")
            if (said := do(d, op)):
                d.done.append(said)
        except Refused as exc:
            d.failed.append(str(exc))
    return d


# ── 실행 ────────────────────────────────────────────────────────────────
def _note_path() -> Path:
    return Path(os.getenv("RUNNER_TEMP") or "/tmp") / "admin_request.json"


def apply() -> int:
    now = datetime.now(KST)
    try:
        d = carry_out(parse(os.getenv("REQUEST") or os.getenv("ISSUE_BODY") or ""), S.load(), now.date().isoformat())
    except Refused as exc:
        d = Desk({})
        d.failed.append(str(exc))
    if d.dirty:
        d.cfg["changed"] = now.isoformat(timespec="minutes")
        S.save(d.cfg)
    _note_path().write_text(json.dumps({"done": d.done, "failed": d.failed, "runs": d.runs, "files": d.files}, ensure_ascii=False), encoding="utf-8")
    for line in d.done + [r["say"] for r in d.runs]:
        print(f"  ○ {line}")
    for line in d.failed:
        print(f"  × {line}")
    return 0


def _github(method: str, path: str, body: dict[str, Any]) -> int:
    """상태 번호. 답을 못 받으면 0."""
    req = urllib.request.Request(f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/{path}", data=json.dumps(body).encode(), method=method,
                                 headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status
    except urllib.error.HTTPError as exc:
        return exc.code
    except OSError:
        return 0


def report_text(note: dict[str, Any], committed: bool, started: list[tuple[str, int]]) -> tuple[bool, str]:
    """(모두 잘됐나, 이슈에 적을 글). 고친 파일이 올라가지 않았으면 '했다'고 말하지 않는다. started: [(부른 일, 상태 번호 — 204 면 시작됨)]"""
    lost = note["files"] and not committed
    done = [] if lost else list(note["done"])
    failed = note["failed"] + ([f"저장소에 올리지 못했습니다: {x}" for x in note["done"]] if lost else [])
    done += [f"{say} — 시작했습니다" for say, code in started if code == 204]
    failed += [f"{say} — " + (f"시작하지 못했습니다({code})" if code >= 0 else "앞의 변경이 올라가지 않아 시작하지 않았습니다") for say, code in started if code != 204]
    head = "✅ 모두 반영했습니다" if not failed else "⚠️ 일부만 반영했습니다" if done else "⚠️ 반영하지 못했습니다"
    lines = [head + (" — 사이트에는 1~2분 뒤에 보입니다" if note["files"] and committed else "")]
    lines += [f"- {x}" for x in done] + ([""] + ["못 한 것"] + [f"- {x}" for x in failed] if failed else [])
    return not failed, "\n".join(lines)


def finish(send: Callable[[str, str, dict], int] = _github) -> int:
    try:
        note = json.loads(_note_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        note = {"done": [], "failed": ["요청을 처리하다 멈췄습니다 — Actions 로그를 확인해 주세요"], "runs": [], "files": False}
    committed = os.getenv("COMMITTED") == "true"
    stuck = note["files"] and not committed
    started = [(r["say"], -1 if stuck else send("POST", f"actions/workflows/{r['file']}/dispatches", {"ref": "main", "inputs": r["inputs"]})) for r in note["runs"]]
    ok, text = report_text(note, committed, started)
    print(text)
    if (n := (os.getenv("ISSUE_NUMBER") or "").strip()).isdigit():
        send("POST", f"issues/{n}/comments", {"body": text})
        send("PATCH", f"issues/{n}", {"state": "closed", "state_reason": "completed" if ok else "not_planned"})
    return 0


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what not in ("apply", "finish"):
        print(__doc__)
        raise SystemExit(2)
    raise SystemExit(apply() if what == "apply" else finish())
