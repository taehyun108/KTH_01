"""관리자 페이지 검사 — 화면(site/admin/)이 보내는 일을 처리기(admin_apply.py)가 아는가, 틀린 요청을 걸러 내는가,
설정이 어떻게 바뀌어도 발행이 멈추지 않는가.

2026-12-28 에 만들었다. 브라우저에 GitHub 토큰을 넣어 두던 방식과, 코드에 적혀 있던 마스터 비밀번호를 없애면서.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def _code(js: str) -> str:
    """// 로 시작하는 주석 줄을 뺀다 — 주석 속 언급을 코드로 오인하지 않게."""
    return "\n".join(line for line in js.splitlines() if not line.strip().startswith("//"))


def check_promises() -> list[str]:
    """사용자가 정한 약속(CLAUDE.md 의 표)마다 지키는 검사가 실제로 있는가 — 검사 없는 약속은 조용히 깨진다(2026-12-28)."""
    import re
    doc = ROOT / "CLAUDE.md"
    if not doc.exists():
        return ["  [약속] CLAUDE.md 가 없습니다 — 사용자가 정한 약속을 적어 두는 곳입니다"]
    part = doc.read_text(encoding="utf-8").partition("## 사용자가 정한 약속")[2].partition("\n## ")[0]
    rows = [r.strip("| ").rsplit("|", 1) for r in part.splitlines() if r.startswith("| ") and not r.startswith("| 약속 |")]
    have = {n for f in [*(ROOT / "scripts").glob("regression_*.py"), ROOT / "scripts/test_keywords.py"] for n in re.findall(r"^def (check_\w+)", f.read_text(encoding="utf-8"), re.M)}
    out = [f"  [약속] 지키는 검사가 없습니다: {r[0].strip()[:50]}" for r in rows if len(r) < 2 or not re.findall(r"`check_\w+`", r[1])]
    out += [f"  [약속] 표에 적힌 검사가 없습니다: {n} ({r[0].strip()[:30]})" for r in rows if len(r) == 2 for n in re.findall(r"`(check_\w+)`", r[1]) if n not in have]
    if len(rows) < 12 or not any("최신 영상부터" in r[0] and "check_never_overtaken" in r[-1] and "check_newest_first" in r[-1] for r in rows):
        out.append(f"  [약속] 표를 읽지 못했거나 '최신 영상부터'가 빠졌습니다({len(rows)}줄)")
    # 검사 파일이 있어도 돌리지 않으면 소용없다
    runner = (ROOT / "scripts/test_keywords.py").read_text(encoding="utf-8")
    out += [f"  [약속] 만들어 놓고 돌리지 않는 검사 파일이 있습니다: {f.name}" for f in sorted((ROOT / "scripts").glob("regression_*.py")) if f'"{f.stem}"' not in runner]
    return out


def check_admin_page_wiring() -> list[str]:
    """토큰 버튼 자리에 관리자 탭이 있고, 비밀번호를 거쳐야 열리고, 비밀번호·열쇠가 코드에 남아 있지 않은가."""
    out = []
    page, app, master, admin = _read("site/news/index.html"), _code(_read("site/assets/app.js")), _code(_read("site/assets/master.js")), _code(_read("site/assets/admin.js"))
    nav = page[page.index('<nav class="top-nav">'):page.index("</nav>")]
    if "gh-token" in page + app or "토큰" in nav:
        out.append("  [토큰 버튼] 2026-12-28 에 없앤 것이 다시 들어왔습니다")
    if 'href="../admin/"' not in nav or nav.index('id="admin-btn"') < nav.index('id="master-btn"'):
        out.append("  [관리자 탭] 목록 화면 위쪽, 마스터 단추 다음에 있어야 합니다")
    for name, text in (("app.js", app), ("master.js", master), ("admin.js", admin)):
        if re.search(r"MASTER_PW|window\.prompt|Bearer|Authorization", text):
            out.append(f"  [{name}] 비밀번호나 GitHub 열쇠를 브라우저 코드에서 다루면 안 됩니다(사이트도 저장소도 공개입니다)")
    if "Master.ask(" not in app[app.index("async function openAdmin"):app.index("function requestSend")]:
        out.append("  [관리자 탭] 마스터 모드가 꺼져 있으면 비밀번호부터 물어야 합니다")
    if "Master.recheck().then((on) => (on ? open() : locked()))" not in admin:
        out.append("  [관리자 화면] 주소로 바로 들어와도 마스터 모드가 아니면 잠겨 있어야 합니다")
    for html in ("site/news/index.html", "site/admin/index.html"):
        order = re.findall(r'<script src="../assets/(\w+)\.js', _read(html))
        if len(order) != 2 or order[0] != "master":
            out.append(f"  [{html}] master.js 를 먼저 불러야 합니다: {order}")
    vers = {html: re.findall(r"assets/(style\.css|master\.js)\?v=(\d+)", _read(html)) for html in ("site/news/index.html", "site/admin/index.html")}
    if len({tuple(sorted(v)) for v in vers.values()}) != 1:
        out.append(f"  [버전] 두 화면이 같은 style.css·master.js 를 불러야 합니다: {vers}")
    # 카드의 단추 셋은 모두 GitHub 요청으로 나간다. 끝난 뒤에는 자료만 다시 받는다 — init() 을 다시 부르면 단추가 두 번씩 눌린다
    for fn in ("requestSend", "requestDelete", "requestSummary"):
        m = re.search(rf"function {fn}\([\s\S]*?\n\}}", app)
        if not m or "Master.request(" not in m[0]:
            out.append(f"  [{fn}] Master.request 로 보내야 합니다")
    if "async function reload()" not in app or "master:done" not in app:
        out.append("  [목록 화면] 요청이 끝나면 reload() 로 자료만 다시 받아야 합니다")
    if 'content="noindex"' not in _read("site/admin/index.html"):
        out.append("  [관리자 화면] 검색에 나오지 않게 noindex 가 있어야 합니다")
    return out


def check_admin_ops_agree() -> list[str]:
    """화면이 보내는 일·한도·주기가 처리기와 워크플로에 적힌 것과 같은가."""
    import admin_apply as A
    import site_settings as S
    import video_budget as V
    out = []
    js, flows = _read("site/assets/admin.js"), ROOT / ".github/workflows"
    sent = set(re.findall(r"op: '([\w.]+)'", js)) | set(re.findall(r"'(channel\.(?:on|off))'", js))
    if sent - set(A.OPS):
        out.append(f"  [모르는 일] 화면은 보내는데 admin_apply.OPS 에 없습니다: {sorted(sent - set(A.OPS))}")
    for word, f in (("[전송]", "send-report.yml"), ("[요약]", "summarize-url.yml")):       # 한 편씩 보내고 만드는 일은 목록 화면과 같은 이슈로
        if f"title: `{word} $" not in js or f"startsWith(github.event.issue.title, '{word}')" not in (flows / f).read_text(encoding="utf-8"):
            out.append(f"  [{word}] 화면이 보내는 제목과 {f} 가 받는 제목이 같아야 합니다")
    if (unused := set(A.OPS) - sent - {"password.reset"}):
        out.append(f"  [쓰지 않는 일] admin_apply.OPS 에만 있습니다: {sorted(unused)}")
    rows = re.findall(r"^    \['(\w+)', '[^']+', '[^']+', '[^']+', '([\w-]+\.yml)', '([^']+)'\],$", js, re.M)
    if {(k, f) for k, f, _ in rows} != {(k, v[0]) for k, v in A.RUNS.items()}:
        out.append(f"  [실행 목록] 화면 {[(k, f) for k, f, _ in rows]} 과 admin_apply.RUNS 가 다릅니다")
    uses = [(v[0], set(v[1])) for v in A.RUNS.values()] + [("admin.yml", {"request"})]
    for f, inputs in uses:
        text = (flows / f).read_text(encoding="utf-8") if (flows / f).exists() else ""
        block = text[text.find("workflow_dispatch:"):text.find("\npermissions:")] if "workflow_dispatch:" in text else ""
        if not block or any(f"      {i}:" not in block for i in inputs):
            out.append(f"  [{f}] workflow_dispatch 로 부를 수 있고 {sorted(inputs) or '빈'} 입력을 받아야 합니다")
    n = len(re.findall(r"^    - cron:", (flows / "archive.yml").read_text(encoding="utf-8"), re.M))
    if (said := next((a for k, _, a in rows if k == "archive"), "")) != f"하루 {n}번":
        out.append(f"  [새 글 발행] archive.yml 의 예약은 {n}번인데 화면에는 '{said}'")
    most = re.search(r"^const MOST = (\d+);", _read("site/admin/mail.gs"), re.M).group(1)
    want = f"const LIMIT = {{ channels: {S.MAX_CHANNELS}, words: {S.MAX_WORDS}, posts: {A.MAX_POSTS}, mails: {most}, since: '{S.EARLIEST}' }};"
    if want not in js:
        out.append(f"  [한도] 화면의 LIMIT 이 달라졌습니다. 이래야 합니다: {want}")
    quota = {m: int(q) for m, q in re.findall(r"\['(gemini-[\w.-]+)', (\d+), '", js)}
    if quota != {**V.DAILY_REQUESTS, **{m: V.OTHER_DAILY for m in V.RESERVED if m not in V.DAILY_REQUESTS}}:
        out.append(f"  [무료 한도] 화면의 QUOTA 가 video_budget 과 다릅니다: {quota}")
    if "Admin request" not in _read(".github/workflows/pages.yml"):
        out.append("  [배포] 관리자 요청이 끝나면 pages.yml 이 깨어나야 합니다(Actions 가 올린 커밋은 push 로 배포를 깨우지 못합니다)")
    return out


def check_admin_reads_reasons() -> list[str]:
    """글이 되지 못한 영상의 까닭 — 발행 코드가 적는 칸의 차례와 화면이 읽는 차례가 같은가. 어긋나면 제목 자리에 날짜가 나온다."""
    import tempfile
    import backlog as B
    out, js = [], _read("site/assets/admin.js")
    body = js[js.index("function unfinished()"):js.index("const monthName")]
    reads = {k: [w.strip(" .") for w in m.group(1).split(",")] for k, m in (
        ("items", re.search(r"const \[(day, score, name)\] = row\.split\('\|'\)", body)),
        ("stuck", re.search(r"const \[(kind, min, again, \.\.\.title)\] = \(stuck", body)),
        ("closed", re.search(r"entries\(closed\)[^;]*?const \[(day, name, \.\.\.t)\] = row", body)),
        ("lost", re.search(r"entries\(lost\)[^;]*?const \[(day, name, kind, min, \.\.\.t)\] = row", body))) if m}
    saved = B.BACKLOG_JSON, B.DATA_DIR
    film = {"video_id": "V", "title": "제목 | 둘", "duration": 3600}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            B.BACKLOG_JSON, B.DATA_DIR = Path(tmp) / "b.json", Path(tmp)
            st = {**B.load(), "items": {"V": ["2026-08-01", 2, "채널"], "W": ["2026-08-02", 2, "채널"]}, "closed": {"M": ["2026-08-03", "채널", "제목 | 둘"]}}
            B.stick(st, film, "long")
            B.stick(st, film | {"video_id": "W"}, "long")
            B.settle(st, set(), {"W": {"reason": "근거부족", "v": 2, "tries": B.GIVE_UP, "date": "2026-01-01"}})
            B.save(st)
            raw = json.loads(B.BACKLOG_JSON.read_text(encoding="utf-8"))
    finally:
        B.BACKLOG_JSON, B.DATA_DIR = saved
    said = {"day": r"2026-08-0\d", "name": "채널", "kind": "long", "min": "60", "again": "", "score": "2", "title": "제목 | 둘", "t": "제목 | 둘"}
    for k in ("items", "stuck", "closed", "lost"):
        names, row = reads.get(k, []), next(iter(raw[k].values()), "")
        cells = row.split("|", len(names) - 1) if names else []
        if len(cells) != len(names) or not names or not all(re.fullmatch(re.escape(said[n]) if n in ("title", "t") else said[n], c.strip()) for n, c in zip(names, cells)):
            out.append(f"  [{k}] 화면이 읽는 차례 {names} 와 저장된 글 {row!r} 이 맞지 않습니다")
    if set(re.findall(r"S\.back\.(\w+)", js[js.index("function quota("):js.index("function unfinished()")])) != {"left"} or "left.day === quotaDay()" not in js or "esc(why[m])" not in js:
        out.append("  [무료 한도] 오늘 적은 까닭만, 글자 그대로 보여 주어야 합니다")
    return out


def check_admin_gate() -> list[str]:
    """누구나 이슈를 열 수 있는 공개 저장소다 — 주인이 연 것만 받고, 요청에 적힌 글을 명령에 끼워 넣지 않는가."""
    import admin_apply as A
    out = []
    wf = _read(".github/workflows/admin.yml")
    cond = wf[wf.index("    if: >-"):wf.index("    runs-on:")]
    if not re.search(r"workflow_dispatch' \|\|\s*\(startsWith\(github\.event\.issue\.title, '\[관리\]'\) &&\s*github\.event\.issue\.user\.login == github\.repository_owner\)", cond):
        out.append("  [권한] 저장소 주인이 연 '[관리]' 이슈만 받아야 합니다")
    for step in re.findall(r"run: (?:\|\n((?:          .*\n|\n)+)|(.*))", wf):
        if "${{" in "".join(step):
            out.append(f"  [명령 끼워 넣기] run 안에 ${{{{ }}}} 를 쓰면 안 됩니다. 환경변수로 넘기세요: {''.join(step).strip()[:80]}")
    for f in sorted((ROOT / ".github/workflows").glob("*.yml")):
        block = -1                  # 여러 줄 글(run: | 같은 것) 안에서는 # 이 주석이 아니다
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            deep = len(line) - len(line.lstrip())
            if block >= 0 and line.strip() and deep <= block:
                block = -1
            if block < 0 and re.search(r"^[\s-]*[\w-]+: *\$\{\{(?:(?!\}\}).)* #", line):
                out.append(f"  [{f.name}:{i}] 따옴표 없는 값의 ' #' 부터는 주석이 되어 워크플로가 통째로 열리지 않습니다. 값을 큰따옴표로 감싸세요")
            if block < 0 and re.search(r": *[|>][+-]?\s*(?:#.*)?$", line):
                block = deep
    if "types: [opened]" not in wf or "edited" in wf:
        out.append("  [이슈] 처음 열릴 때 한 번만 받아야 합니다")
    lock = json.loads(_read("site/data/lock.json"))
    if set(lock) != {"v", "salt", "iter", "hash", "first"} or not re.fullmatch(r"[0-9a-f]{64}", lock["hash"]) or not re.fullmatch(r"[0-9a-f]{32}", lock["salt"]) or lock["iter"] < 300_000:
        out.append("  [lock.json] 모양이 틀렸습니다 — 아무도 관리자 화면을 열지 못합니다")
    js = _read("site/assets/master.js")
    if f"const ROUNDS = {A.FIRST_LOCK['iter']};" not in js or "name: 'PBKDF2', hash: 'SHA-256'" not in js or "}, key, 256)" not in js:
        out.append("  [비밀번호] 화면과 처리기가 해시를 만드는 법이 달라졌습니다")
    return out


def _ask(path: str, **q: str) -> list[dict]:
    """유튜브 대신 — '@없음' 은 없는 채널, '@빈곳' 은 영상이 없는 채널."""
    if path == "videos":
        return [{"snippet": {"channelId": "UC" + "v" * 22}}] if q["id"] == "dQw4w9WgXcQ" else []
    if q.get("forHandle") == "@없음":
        return []
    cid = q.get("id") or "UC" + ("e" if q.get("forHandle") == "@빈곳" else "n") * 22
    return [{"id": cid, "snippet": {"title": "새 <채널>\n이름"}, "statistics": {"videoCount": "0" if "e" * 22 in cid else "321"}}]


def check_wrong_password_alert() -> list[str]:
    """비밀번호를 3번 틀리면 맡겨 둔 지금 비밀번호를 메일로(사용자 2026-12-28) — 틀리게 적은 글자는 보내지 않고, 받을 주소와 맡긴 비밀번호는
    공개되는 곳에 남지 않고, 구글 계정에 붙여 넣을 코드가 실제로 도는가."""
    import site_settings as S
    out = []
    js, admin = _code(_read("site/assets/master.js")), _code(_read("site/assets/admin.js"))

    def part(text: str, head: str) -> str:
        text = text[text.index(head):]
        return text[:text.index("\n  }\n")]
    if "const ALERT_AT = 3;" not in js or "n >= ALERT_AT && id !== ''" not in js or "alarm(id, n, mark(lock))" not in js:
        out.append("  [3번] 잇달아 3번 틀리면 알려야 합니다(사용자 2026-12-28)")
    if re.search(r"\bpw\b", part(js, "async function alarm(")):
        out.append("  [적은 비밀번호] 메일에 담으면 안 됩니다 — 본인이 한 글자 틀린 것일 수 있습니다")
    if "[[{ op: 'password', ...lock }," not in admin or admin.count("do: 'keep', pw") != 2 or admin.count("do: 'next', old, pw") != 1:
        out.append("  [맡기는 비밀번호] 내 구글 스크립트에만 보내야 합니다 — GitHub 이슈는 누구나 볼 수 있어 해시만 담습니다")
    call = part(js, "async function mailer(")
    if "body: new URLSearchParams(fields)" not in call or "headers" in call or "keepalive: true" not in call:
        out.append("  [보내는 꼴] 구글 스크립트는 미리 묻기(OPTIONS)에 답하지 못합니다 — 폼 모양 그대로 보내야 하고, 창을 닫아도 가려면 keepalive 가 있어야 합니다")
    if not re.search(r"localStorage\.setItem\(MISS", js):
        out.append("  [횟수] 새로 고치면 처음부터 세게 되면 안 됩니다")
    if f"const MAILER = /^{S.ALERT_ID.pattern}$/;" not in js:
        out.append("  [스크립트 번호] 화면과 site_settings.ALERT_ID 가 받는 모양이 다릅니다")
    if "(gs) => gs.replace(SPOT, () => `const FIRST = ${JSON.stringify([addr])};`)" not in admin or f"SPOT = '{'const FIRST = [];'}'" not in admin:
        out.append("  [코드 복사] 적은 주소를 mail.gs 의 'const FIRST = [];' 자리에 넣어 복사해야 합니다")
    for path in ("site/admin/mail.gs", "site/admin/index.html", "site/data/settings.json", "site/data/lock.json", "site/assets/admin.js", "site/assets/master.js", "README.md"):
        if (got := set(re.findall(r"[\w.+-]+@(?:naver|gmail|daum|hanmail|nate|kakao)\.\w+", _read(path))) - {"name@naver.com"}):
            out.append(f"  [주소 새기] {path} 에 메일 주소가 그대로 있습니다({len(got)}개) — 이 저장소는 공개입니다")
    if (node := shutil.which("node")):              # mail.gs 를 가짜 구글 위에서 돌려 본다. node 가 없는 곳에서는 위의 것만 본다
        got = subprocess.run([node, str(ROOT / "scripts/regression_mail.js")], capture_output=True, text=True, encoding="utf-8", timeout=60)
        out += [f"  [mail.gs] {line}" for line in got.stdout.splitlines()]
        if got.returncode:
            out.append(f"  [mail.gs] 돌지 않습니다: {next((x for x in got.stderr.splitlines() if 'Error' in x), got.stderr[-200:])}")
    return out


def check_admin_channel_lookup() -> list[str]:
    """채널을 여러 모양으로 적어도 찾고, 엉뚱한 글은 거절하는가."""
    import admin_apply as A
    out = []
    for text, want in (("https://www.youtube.com/@%EC%8A%88%EC%B9%B4", "n"), ("@syuka", "n"), ("https://youtube.com/channel/UC" + "x" * 22 + "?x=1", "x"), ("UC" + "x" * 22, "x"),
                       ("https://youtu.be/dQw4w9WgXcQ?si=1", "v"), ("https://www.youtube.com/live/dQw4w9WgXcQ", "v"), ("youtube.com/c/abc", "n"), ("슈카월드", "n"),
                       ("@없음", ""), ("https://youtu.be/xxxxxxxxxxx", ""), ("", ""), ("javascript:alert(1)", ""), ("두 낱말", ""), ("a" * 400, "")):
        try:
            got = A.find_channel(text, _ask)[0][2:3]
        except A.Refused:
            got = ""
        if got != want:
            out.append(f"  [채널 찾기] {text[:50]!r} → {got!r} (바라던 것 {want!r})")
    return out


def check_admin_carry_out() -> list[str]:
    """일 하나하나를 확인하고 한다 — 틀린 것만 빼고 나머지는 하고, 한 일과 못 한 일을 사실대로 적는가."""
    import copy
    import tempfile
    import admin_apply as A
    import backlog
    import report_archive
    import seen_store
    import site_settings as S
    out: list[str] = []
    first, second = S.DEFAULT["channels"][0], S.DEFAULT["channels"][1]
    waiting = {"since": "2026-01-01", "checked": "", "through": {first["id"]: "2026-12-27", second["id"]: "2026-12-27"},
               "items": {"a": ["2026-05-01", 2, first["name"]], "b": ["2026-05-02", 2, second["name"]]}}
    kept: list = []
    posts = [{"id": f"글-{i}", "video_id": f"v{i}", "title": f"제목 {i}"} for i in range(4)]
    swap = {(A, "find_channel"): lambda t, ask=None, f=A.find_channel: f(t, _ask), (backlog, "load"): lambda: waiting, (backlog, "save"): kept.append,
            (report_archive, "remove_video_ids"): lambda v: [p for p in posts if p["video_id"] in v],
            (seen_store, "load"): dict, (seen_store, "save"): kept.append}
    old = {k: getattr(*k) for k in swap}
    with tempfile.TemporaryDirectory() as tmp:
        lock, A.LOCK = A.LOCK, Path(tmp) / "lock.json"
        try:
            for (mod, name), fn in swap.items():
                setattr(mod, name, fn)

            def do(*ops: dict) -> A.Desk:
                return A.carry_out(A.parse("사람이 읽는 글\n```json\n" + json.dumps({"v": 1, "ops": list(ops)}, ensure_ascii=False) + "\n```\n꼬리말"), copy.deepcopy(S.DEFAULT), "2026-12-28")
            d = do({"op": "channel.off", "id": first["id"]}, {"op": "channel.add", "url": "@new"}, {"op": "past", "on": True, "since": "2025-11-01"}, {"op": "past", "on": True, "since": "2031-01-01"},
                   {"op": "skip_words", "words": ["생중계", " 생중계 ", ""]}, {"op": "skip_words", "words": ["가"]}, {"op": "telegram", "on": "아니"}, {"op": "bogus"}, {"op": "channel.off", "id": "없는 채널"})
            if len(d.done) != 4 or len(d.failed) != 5 or d.cfg["channels"][0]["on"] or d.cfg["channels"][-1] != {"id": "UC" + "n" * 22, "name": "새 채널 이름", "on": True} or d.cfg["past"]["since"] != "2025-11-01" or d.cfg["skip_words"] != ["생중계"] or d.cfg["telegram"] is not True:
                out.append(f"  [설정 바꾸기] 되는 것만 해야 합니다: {d.done} / {d.failed}")
            d = do({"op": "channel.add", "url": first["id"]}, {"op": "channel.add", "url": "@빈곳"})
            if d.dirty or "이미" not in d.done[0] or "영상이 없는 채널" not in d.failed[0]:
                out.append(f"  [채널 추가] 이미 있거나 빈 채널은 넣지 않아야 합니다: {d.done} / {d.failed}")
            d = do({"op": "channel.remove", "id": first["id"]})
            if any(c["id"] == first["id"] for c in d.cfg["channels"]) or list(waiting["items"]) != ["b"] or list(waiting["through"]) != [second["id"]] or len(kept) != 1:
                out.append(f"  [채널 빼기] 기다리던 영상도 함께 빼야 합니다: {waiting}")
            code = "AKfycb" + "xY9_-" * 12
            d = do({"op": "alert", "id": code}, {"op": "alert", "id": "someone1234@naver.com"}, {"op": "alert", "id": f"https://script.google.com/macros/s/{code}/exec"}, {"op": "alert", "id": ["x"]})
            if d.cfg["alert"] != code or len(d.failed) != 3 or "켜짐" not in d.done[0] or "naver" in str(d.failed):
                out.append(f"  [알림 메일] 스크립트 번호만 받아야 합니다(주소가 공개 저장소에 적히면 안 됩니다): {d.cfg['alert']} / {d.failed}")
            if do({"op": "alert", "id": ""}).cfg["alert"] != "":
                out.append("  [알림 메일] 끌 수 있어야 합니다")
            d = do(*[{"op": "channel.off", "id": c["id"]} for c in S.DEFAULT["channels"]])
            if len(d.failed) != 1 or sum(c["on"] for c in d.cfg["channels"]) != 1:
                out.append("  [채널 끄기] 마지막 하나는 켜 둬야 합니다")
            d = do({"op": "run", "what": "news"}, {"op": "run", "what": "rm -rf /"}, {"op": "run"})
            if [(r["file"], r["inputs"]) for r in d.runs] != [("investors.yml", {"news_only": "true"})] or len(d.failed) != 2 or d.files:
                out.append(f"  [실행] 정해 둔 것만 불러야 합니다: {d.runs} / {d.failed}")
            d = do({"op": "post.delete", "videos": ["v0", "v2"]}, {"op": "post.delete", "videos": ["없음"]}, {"op": "post.delete", "videos": []}, {"op": "post.delete", "videos": ["v1"] * (A.MAX_POSTS + 1)})
            if len(d.done) != 1 or "2편" not in d.done[0] or len(d.failed) != 3 or {k: v["reason"] for k, v in kept[-1].items()} != {"v0": seen_store.REASON_DELETED, "v2": seen_store.REASON_DELETED}:
                out.append(f"  [글 지우기] 지운 영상을 적어 두고, 없는 글과 너무 많은 글은 거절해야 합니다: {d.done} / {d.failed}")
            good = {"op": "password", "salt": "ab" * 16, "hash": "cd" * 32, "iter": 600_000}
            d = do({**good, "hash": "1234"}, {**good, "iter": 1000}, {**good, "salt": "x"})
            if len(d.failed) != 3 or A.LOCK.exists():
                out.append("  [비밀번호] 모양이 틀린 해시를 적으면 아무도 들어가지 못합니다")
            do(good)
            now = json.loads(A.LOCK.read_text(encoding="utf-8"))
            if (now["hash"], now["first"]) != ("cd" * 32, False):
                out.append(f"  [비밀번호 바꾸기] {now}")
            A.carry_out(A.parse(" reset "), copy.deepcopy(S.DEFAULT))
            if json.loads(A.LOCK.read_text(encoding="utf-8")) != A.FIRST_LOCK:
                out.append("  [비밀번호를 잊었을 때] reset 으로 처음 값으로 돌아가야 합니다")
        finally:
            A.LOCK = lock
            for (mod, name), fn in old.items():
                setattr(mod, name, fn)
    for text in ("", "안녕하세요", "```json\n{깨짐}\n```", '{"ops": []}', '{"ops": ["글"]}', "x" * (A.MAX_BODY + 1), json.dumps({"ops": [{"op": "run"}] * (A.MAX_OPS + 1)})):
        try:
            A.parse(text)
            out.append(f"  [요청 읽기] 거절해야 합니다: {text[:30]!r}")
        except A.Refused:
            pass
    return out


def check_admin_report() -> list[str]:
    """이슈에 적는 결과 — 올라가지 않은 것을 '반영했다'고 하지 않는가."""
    import os
    import tempfile
    import admin_apply as A
    out: list[str] = []
    note = {"done": ["채널 끄기: 가"], "failed": [], "files": True, "runs": [{"file": "archive.yml", "inputs": {}, "say": "새 글 발행"}]}
    calls: list = []

    def send(method: str, path: str, body: dict) -> int:
        calls.append((method, path, body))
        return 204 if "dispatches" in path else 200
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(RUNNER_TEMP=tmp, ISSUE_NUMBER="7", COMMITTED="true")
        A._note_path().write_text(json.dumps(note), encoding="utf-8")
        A.finish(send)
        said = calls[1][2]["body"] if len(calls) > 1 else ""
        if [c[1] for c in calls] != ["actions/workflows/archive.yml/dispatches", "issues/7/comments", "issues/7"] or not said.startswith("✅") or "시작했습니다" not in said or calls[2][2]["state"] != "closed":
            out.append(f"  [결과] {calls}")
        calls.clear()
        os.environ["COMMITTED"] = "false"           # 올리지 못했다 — 이어서 부를 일도 부르지 않는다
        A.finish(send)
        said = calls[0][2].get("body", "")
        if [c[1] for c in calls] != ["issues/7/comments", "issues/7"] or not said.startswith("⚠️ 반영하지 못했습니다") or "올리지 못했습니다: 채널 끄기" not in said:
            out.append(f"  [올리지 못했을 때] {calls}")
        calls.clear()
        A._note_path().unlink()                      # 처리하다 멈췄다
        A.finish(send)
        if not calls or not calls[0][2].get("body", "").startswith("⚠️"):
            out.append(f"  [멈췄을 때] 이슈에 알리고 닫아야 합니다: {calls}")
    ok, text = A.report_text({**note, "failed": ["없는 채널"]}, True, [("새 글 발행", 204), ("배포", 403)])
    if ok or not text.startswith("⚠️ 일부만") or "배포 — 시작하지 못했습니다(403)" not in text:
        out.append(f"  [일부만 됐을 때] {text}")
    # 화면(master.js)은 첫 글자로 잘됐는지 가린다
    if "/^(⚠️|⏳)/" not in _read("site/assets/master.js"):
        out.append("  [화면] 결과의 첫 글자로 성공을 가리는 규칙이 바뀌었습니다")
    return out


def check_settings_never_stop_publishing() -> list[str]:
    """설정 파일이 깨져도 그 부분만 기본값으로 — 발행이 통째로 멈추면 안 된다."""
    import contextlib
    import copy
    import io
    import tempfile
    import site_settings as S
    out: list[str] = []
    live = json.loads(_read("site/data/settings.json"))
    for key in S.KEYS:              # 새로 생긴 칸은 아직 없을 수 있다 — 그때는 기본값으로 읽는다
        if key in live and (why := S.wrong(key, live[key], "2099-12-31")):
            out.append(f"  [settings.json] '{key}' 가 틀렸습니다 — {why}")
    if any(S.wrong(k, S.DEFAULT[k]) for k in S.KEYS):
        out.append("  [기본 설정] 스스로의 규칙을 어깁니다")
    good = copy.deepcopy(S.DEFAULT) | {"telegram": False, "skip_words": ["생중계"], "past": {"on": False, "since": "2026-03-01"}}
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()):
        p = Path(tmp) / "s.json"

        def load(text: str) -> dict:
            p.write_text(text, encoding="utf-8")
            return S.load(p)
        for text in ("", "{깨짐", "[]", "null"):
            if load(text) != S.DEFAULT:
                out.append(f"  [깨진 파일] 기본 설정으로 가야 합니다: {text!r}")
        for key, bad in (("channels", []), ("channels", [{**c, "on": False} for c in S.DEFAULT["channels"]]), ("channels", [{"id": "UC1", "name": "가", "on": True}]), ("channels", [S.DEFAULT["channels"][0]] * 2),
                         ("past", {"on": True, "since": "어제"}), ("past", {"on": 1, "since": "2026-01-01"}), ("past", {"on": True, "since": "2999-01-01"}), ("skip_words", ["가"]), ("skip_words", "생중계"), ("telegram", "true"),
                         ("alert", "someone1234@naver.com"), ("alert", "AKfycb"), ("alert", None), ("alert", ["AKfycb" + "x" * 40])):
            got = load(json.dumps(good | {key: bad}, ensure_ascii=False))
            if got[key] != S.DEFAULT[key] or any(got[k] != good[k] for k in S.KEYS if k != key):
                out.append(f"  [{key}={str(bad)[:40]}] 그 부분만 기본값으로 가야 합니다")
            try:
                S.save(good | {key: bad}, p)
                out.append(f"  [{key}={str(bad)[:40]}] 틀린 값은 저장하지 않아야 합니다")
            except ValueError:
                pass
        S.save(good, p)
        if {k: S.load(p)[k] for k in S.KEYS} != {k: good[k] for k in S.KEYS}:
            out.append("  [저장과 읽기] 같은 값이 나와야 합니다")
    for title, words, want in (("[생 중계] 오늘의 증시", ["생중계"], "생중계"), ("Weekly LIVE show", ["live"], "live"), ("배터리 이야기", ["생중계"], ""), ("", ["생중계"], "")):
        if S.skipped(title, words) != want:
            out.append(f"  [건너뛸 낱말] {title!r} {words}")
    return out


def check_settings_reach_the_pipeline() -> list[str]:
    """꺼 둔 채널의 지난 영상은 고르지도 세지도 않고, 본 편수를 날마다 적고, 동시에 고쳐도 뺀 채널이 되살아나지 않는가."""
    import tempfile
    import backlog as B
    import merge_site_json as M
    from regression_backlog import _fresh_state
    out: list[str] = []
    state = _fresh_state() | {"items": {"a": ["2026-05-01", 2, "가"], "b": ["2026-05-02", 2, "나"], "c": ["2026-12-27", 3, "가"], "d": ["2026-05-03", 0, "가"], "e": ["2026-05-04", 2, "가"]}}
    saved = B.PAUSED, B.describe, B.BACKLOG_JSON
    try:
        B.PAUSED, B.describe = {"나"}, lambda s, vids: [{"video_id": v} for v in vids]
        if [c["video_id"] for c in B.pick(state, set(), 10, lambda rows, *a: rows)] != ["c", "e", "a"]:
            out.append("  [꺼 둔 채널] 지난 영상을 고르지 않아야 합니다")
        if "3편" not in B.summary(state).split("(")[0]:
            out.append(f"  [꺼 둔 채널] 남은 영상으로 세지 않아야 합니다: {B.summary(state)}")
        B.settle(state, {"a", "c", "d"}, {}, "2026-12-28")
        B.settle(state, {"e"}, {}, "2026-12-28")
        if state["seen"] != {"2026-12-28": 2} or list(state["items"]) != ["b"]:
            out.append(f"  [본 편수] 지난 영상만 날마다 세야 합니다(새 영상 c, 관계없는 d 는 빼고 두 편): {state['seen']}")
        with tempfile.TemporaryDirectory() as tmp:
            B.BACKLOG_JSON = Path(tmp) / "b.json"
            state["seen"] = {f"2026-{m:02d}-{d:02d}": 1 for m in (10, 11) for d in range(1, 29)}
            B.save(state)
            if len(B.load()["seen"]) != B.SEEN_DAYS or "2026-11-28" not in B.load()["seen"]:
                out.append("  [본 편수] 최근 것만 남겨야 합니다")
    finally:
        B.PAUSED, B.describe, B.BACKLOG_JSON = saved
    base = {"through": {"UCa": "1", "UCb": "1"}, "seen": {"27": 5}, "items": {"x": "2026-05-01|2|가", "y": "2026-05-02|2|나"}}
    up = {"through": {"UCa": "1"}, "seen": {"27": 5, "28": 1}, "items": {"x": "2026-05-01|2|가"}}               # 그 사이 관리자가 '나'를 뺐다
    mine = {"through": {"UCa": "2", "UCb": "2", "UCc": "2"}, "seen": {"27": 9}, "items": {"y": "2026-05-02|3|나", "z": "2026-05-03|2|다"}}
    got = M.merge_backlog(base, up, mine)
    if got["items"] != {"z": "2026-05-03|2|다"} or got["through"] != {"UCa": "2", "UCc": "2"} or got["seen"] != {"27": 9, "28": 1}:
        out.append(f"  [동시에 고칠 때] 뺀 채널이 되살아납니다: {got}")
    if M.merge_backlog(base, up, {}) != up or M.merge_backlog({}, {}, mine)["items"] != mine["items"]:
        out.append("  [동시에 고칠 때] 한쪽이 비었을 때")
    run = _read("scripts/run_pipeline.py")
    if "if PAST_ON else []" not in run or "SKIP_WORDS" not in run or "if not TELEGRAM_ON:" not in _read("scripts/telegram_notify.py"):
        out.append("  [파이프라인] 지난 영상·건너뛸 낱말·텔레그램 설정을 따라야 합니다")
    return out
