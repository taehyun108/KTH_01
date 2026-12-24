"""만화로 보는 배터리 용어집을 짓는다.

  글감  content/glossary/NN-이름.txt     한 화 = 만화 컷 + 한 줄 정리 + 논문식 그림 + 낱말
        content/glossary/deep/이름.html  '더 깊이 보기'(예전 용어집의 설명과 표 전부)
  결과  site/glossary/index.html(차례·용어 찾기), site/glossary/이름.html, site/glossary/terms.json

  실행: python scripts/build_glossary.py          (짓는다)
        python scripts/build_glossary.py --check  (지은 것과 올라간 것이 같은지만 본다)

그림은 art/glossary/*.py(블렌더)로 그려 site/glossary/img/ 에 넣는다. 글감 쓰는 법은 content/glossary/README.md 에 있다.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "content" / "glossary", ROOT / "site" / "glossary"
CAST = {"lio": "리오", "jj": "찌릿", "poni": "폰이", "building": "양극이", "shelfy": "흑연 할머니", "drop": "방울이", "gate": "막이", "sodi": "소디", "sili": "실리", "ni": "니켈이", "co": "코발이", "mn": "망간이",
        "c": "탄소들", "all": "모두", "salt": "염이", "salt2": "선글라스 염이", "cell": "셀이", "bms": "BMS 선생님", "car": "자동차", "ess": "저장고", "drone": "드론", "lead": "납축 할아버지", "nimh": "니켈수소", "tank": "바나듐 쌍둥이", "cap": "캡이", "solid": "단단이"}
NAV = """<nav class="top-nav">
      <a class="home-btn" href="../investors/?v=1" title="투자 거장 13명의 관점으로 본 오늘의 증시">투자 거장</a>
      <a class="home-btn" href="../trade/?v=46" title="나라별 통상정책 현황">통상현황</a>
      <a class="home-btn" href="../news/" title="홈으로">홈</a>
      <a class="home-btn" href="https://t.me/+xHVz_9GJpXVhZGU1" target="_blank" rel="noopener" title="텔레그램 채널 참여">텔레그램</a>
    </nav>"""
VER = "4"


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def md(s: str) -> str:
    """글 속 **굵게** 와 아래첨자(H_2_O)·위첨자(Li^+^)만 바꾼다."""
    s = re.sub(r"(?<=[℃%Å])(?=[가-힣])", "\u2060", esc(s.strip()))          # '900℃' 와 '로' 사이에서 줄이 갈리지 않게
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"_([0-9A-Za-z.−+]+)_", r"<sub>\1</sub>", s)
    return re.sub(r"\^([0-9+−\-·]+)\^", r"<sup>\1</sup>", s)


def size(name: str) -> tuple[int, int]:
    """webp 의 가로·세로(자리를 미리 잡아 글이 밀리지 않게 한다)."""
    b = (OUT / "img" / f"{name}.webp").read_bytes()[:40]
    if b[12:16] == b"VP8X":
        return 1 + int.from_bytes(b[24:27], "little"), 1 + int.from_bytes(b[27:30], "little")
    if b[12:16] == b"VP8L":
        n = int.from_bytes(b[21:25], "little"); return (n & 0x3FFF) + 1, ((n >> 14) & 0x3FFF) + 1
    return int.from_bytes(b[26:28], "little") & 0x3FFF, int.from_bytes(b[28:30], "little") & 0x3FFF


def img(name: str, alt: str, lazy: bool = True, cls: str = "") -> str:
    w, h = size(name)
    return (f'<img src="img/{name}.webp?v={VER}" width="{w}" height="{h}" alt="{esc(alt)}"' + (f' class="{cls}"' if cls else "")
            + (' loading="lazy" decoding="async"' if lazy else ' fetchpriority="high"') + ">")


def marks(name: str) -> dict:
    p = SRC / "marks" / f"{name}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


# ── 글감 읽기 ─────────────────────────────────────────────────────
def parse(path: Path) -> dict:
    head, *blocks = re.split(r"^@@ ?", path.read_text(encoding="utf-8"), flags=re.M)
    ep = {k.strip(): v.strip() for k, v in (l.split(":", 1) for l in head.splitlines() if ":" in l and not l.startswith("#"))}
    ep["blocks"] = []
    for b in blocks:
        first, _, rest = b.partition("\n")
        kind, _, arg = first.strip().partition(" ")
        ep["blocks"].append((kind, arg.strip(), [l.rstrip() for l in rest.splitlines() if l.strip()]))
    return ep


def cut(arg: str, lines: list[str], first: bool) -> str:
    name, _, alt = (x.strip() for x in arg.partition("|"))
    up, dn = [], []
    for l in lines:
        if l.startswith("*"):
            (up if not up and not dn and l.startswith("**^") else dn).append(f'<p class="nar">{md(l.lstrip("*").lstrip("^"))}</p>'); continue
        who, _, text = l.partition("|")
        w, x, side = who.split()
        nm = CAST.get(w, w)
        (up if side == "up" else dn).append(f'<p class="say {side}" style="--x:{x}%"><span class="who">{esc(nm)}: </span>{md(text)}</p>')
    return f'<figure class="cut">{"".join(up)}{img(name, alt, not first)}{"".join(dn)}</figure>'


def under(note: list[tuple[str, str]]) -> str:
    return "".join(f'<p class="un"' + (f' data-on="{k}"' + (" hidden" if k != "0" else "") if k else "") + f">{n}</p>" for k, n in note)


DIR = {"r": "", "l": " l", "t": " t", "b": " b"}


def panel(letter: str, spec: str, lines: list[str], states: list[str]) -> str:
    what, _, alt = (x.strip() for x in spec.partition("|"))
    if what.startswith("plot="):
        import glossary_plots as gp
        body = f'<div class="im pl" role="img" aria-label="{esc(alt)}">{getattr(gp, what[5:])()}</div>'; note = [("", md(l.strip()[1:])) for l in lines if l.strip().startswith(">")]
        return f'<div class="pn" style="grid-area:{letter}"><b class="ltr">{letter}</b>{body}{under(note)}</div>'
    pics = dict((p.split("=", 1) + [""])[:2] if "=" in p else ("", p) for p in (q.strip() for q in what.split(",")))
    base = next(iter(pics.values())); at = marks(base); W, H = size(base)
    im = "".join(img(n, alt if i == 0 else "", True, f"st st-{states.index(s)}" + ("" if i == 0 else " off") if s else "") for i, (s, n) in enumerate(pics.items()))
    leads, labels, flows, note, over, under_ = [], [], [], [], {}, {}
    for l in lines:
        l = l.strip()
        if l.startswith(">"):                                      # 그림 밑 설명. >0 처럼 숫자를 붙이면 그 상태에서만 보인다
            note.append((l[1], md(l[2:])) if l[1:2].isdigit() else ("", md(l[1:]))); continue
        if l.startswith("flow "):
            kind, pts, *n = (x.strip() for x in l[5:].split("|")); P = [at[p] for p in pts.split()]
            d = " ".join(f"{'M' if i == 0 else 'L'}{p[0] * W / 100:.0f} {p[1] * H / 100:.0f}" for i, p in enumerate(P))
            flows.append(f'<path d="{d}" data-k="{kind}" data-n="{n[0] if n else 1}"/>'); continue
        key, text, pos, *opt = (x.strip() for x in l.split("|"))
        xy, side = pos.split(); x, y = map(float, xy.split(","))
        for k in key.split():
            if k == "-": continue
            ax, ay = map(float, k.split(",")) if "," in k else at[k]
            leads.append(f'<line x1="{x}" y1="{y}" x2="{ax}" y2="{ay}"' + ("" if text else ' class="sb"') + "/>")            # 글이 비면 축척 막대
        if text:                                                   # 그림 위아래로 삐져나온 이름표만큼 자리를 비운다(높이는 글줄 수로 안다)
            h = 17 * (text.count(" // ") + 1); up, dn = {"t": (h, 0), "b": (0, h)}.get(side, (h / 2 + 1, h / 2 + 1))
            over[up] = max(over.get(up, -999), -y * H / W); under_[dn] = max(under_.get(dn, -999), (y - 100) * H / W)
            on = opt.pop()[2:] if opt and re.fullmatch(r"on\d+", opt[-1]) else ""      # on12 = 1·2번 상태에서만 보이는 이름표
            on = f' data-on="{on}"' + ("" if "0" in on else " hidden") if on else ""
            labels.append(f'<span class="lb{DIR[side]}{" " + opt[0] if opt else ""}"{on} style="left:{x}%;top:{y}%">{md(text).replace(" // ", "<br>")}</span>')
    gap = lambda d, extra: [f"calc({v:.1f}% + {k + extra:.0f}px)" for k, v in sorted(d.items()) if v * 3 + k + extra > 0]      # 좁은 폭(300px)에서도 안 삐져나오면 뺀다
    room = "".join(f"margin-{w}:max(0px,{','.join(g)});" for w, g in (("top", gap(over, 2)), ("bottom", gap(under_, 4))) if g); room = f' style="{room}"' if room else ""
    svg = (f'<svg class="leads" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">{"".join(leads)}</svg>' if leads else "") + (
        f'<svg class="flow" viewBox="0 0 {W} {H}" aria-hidden="true">{"".join(flows)}</svg>' if flows else "")
    return f'<div class="pn" style="grid-area:{letter}"><b class="ltr">{letter}</b><div class="im"{room}>{im}{svg}{"".join(labels)}</div>{under(note)}</div>'


ITEM = re.compile(r"^([a-z]|\d{1,2})(–(?:[a-z]|\d{1,2}))? \| (.+)$")


def caption(no: str, title: str, cap: list[str]) -> str:
    """그림 설명. 'a | 이름 | 설명'(그림에 번호를 매겼으면 '1 | …') 줄은 하나씩 줄을 바꿔 목록으로, 나머지 줄은 문단으로 적는다."""
    out, items = [], []

    def flush():
        if items: out.append(f'<ol class="ci{" n" if items[0][0].isdigit() else ""}">{"".join(h for _, h in items)}</ol>'); items.clear()
    for l in cap:
        if m := ITEM.match(l):
            name, _, text = m[3].rpartition(" | "); k = m[1] + (m[2] or "")
            items.append((k, f"<li><i>{k}</i><span>" + (f"<b>{md(name)}</b> " if name else "") + f"{md(text)}</span></li>"))
        elif l: flush(); out.append(f"<p>{md(l)}</p>")
    flush(); head = f"<b>그림 {no} | {md(title)}.</b>"
    if out and out[0].startswith("<p>"): out[0] = f"<p>{head} {out[0][3:]}"
    else: out.insert(0, f"<p>{head}</p>")
    return f'<figcaption>{"".join(out)}</figcaption>'


def figure(no: str, arg: str, lines: list[str]) -> str:
    fid, _, title = (x.strip() for x in arg.partition("|"))
    grid, states, cap, panels, legend, cur = "", [], [], [], [], None
    for l in lines:
        if l.startswith("grid:"): grid = l[5:].strip()
        elif l.startswith("states:"): states = [s.strip() for s in l[7:].split(",")]
        elif l.startswith("legend:"): legend = [x.strip() for x in l[7:].split(",")]
        elif l.startswith("caption:"): cap = [l[8:].strip()]; cur = None
        elif m := re.match(r"\[(\w)\] (.*)", l): cur = (m[1], m[2], []); panels.append(cur)
        elif cur: cur[2].append(l)
        else: cap.append(l.strip())
    area = " ".join(f'"{r.strip()}"' for r in grid.split("/")) if grid else " ".join(f'"{p[0]}"' for p in panels)
    btn = f'<div class="sw" role="group" aria-label="상태 고르기">{"".join(f"<button type=button data-s={i}>{esc(s)}</button>" for i, s in enumerate(states))}</div>' if states else ""
    leg = f'<ul class="lg">{"".join(f"<li><i class=c-{x.split()[0]}></i>{md(x.split(None, 1)[1])}</li>" for x in legend)}</ul>' if legend else ""
    rows = [r.split() for r in grid.split("/")] if grid else []
    wide = {c for r in rows for c in set(r) if r.count(c) * 2 > len(r)}                                    # 넓은 화면에서 반보다 넓게 앉는 그림은 태블릿에서도 한 줄을 다 쓴다
    ps = "".join(panel(a, b, c, states).replace('<div class="pn"', '<div class="pn wd"' if a in wide else '<div class="pn"', 1) for a, b, c in panels)
    return (f'<figure class="nf" id="fig-{fid}">{btn}<div class="nf-g" style="--area:{esc(area)}">{ps}</div>{leg}'
            f'{caption(no, title, cap)}</figure>')


def steps(no: str, arg: str, lines: list[str]) -> str:
    """공정 순서 — '그림 | 이름 | 설명' 을 차례로 적는다. 'row: 제목' 이면 새 줄을 시작한다."""
    fid, _, title = (x.strip() for x in arg.partition("|"))
    out, cap, n, opened, rows = [], [], 0, False, [0]
    for l in lines:                                                # 줄마다 몇 단계인지 세어 넓은 화면의 칸 수를 정한다(다섯이면 다섯 칸, 여섯이면 세 칸씩)
        if l.startswith("caption:"): break
        if l.startswith("row:"): rows.append(0)
        else: rows[-1] += 1
    rows = [r for r in rows if r]; sp = "sp n5" if 5 in rows else "sp n3" if all(r % 3 == 0 for r in rows) else "sp"
    for l in lines:
        if l.startswith("caption:"): cap = [l[8:].strip()]
        elif cap: cap.append(l.strip())
        elif l.startswith("row:"):
            out.append(("</ol>" if opened else "") + f'<h3>{md(l[4:])}</h3><ol class="{sp}">'); n, opened = 0, True
        else:
            if not opened: out.append(f'<ol class="{sp}">'); opened = True
            pic, name, text = (x.strip() for x in l.split("|", 2)); n += 1
            out.append(f'<li>{img(pic, name)}<div><b>{n}. {md(name)}</b><span>{md(text)}</span></div></li>')
    return (f'<figure class="nf" id="fig-{fid}">{"".join(out)}</ol>{caption(no, title, cap)}</figure>')


def terms(lines: list[str], pid: str) -> tuple[str, list[dict]]:
    out, idx = [], []
    for i, l in enumerate(lines, 1):
        t, en, d = (x.strip() for x in l.split("|", 2)); a = f"w{i}"
        out.append(f'<div id="{a}"><dt>{md(t)}' + (f' <small>{md(en)}</small>' if en else "") + f"</dt><dd>{md(d)}</dd></div>")
        idx.append({"t": plain(md(t)), "e": plain(md(en)), "d": plain(md(d)), "u": f"{pid}.html#{a}", "k": 1})
    return f'<dl class="tm">{"".join(out)}</dl>', idx


def plain(s: str) -> str:
    s = s.replace("\u2060", "")
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<br\s*/?>", " ", s) and re.sub(r"<[^>]+>", " ", s))).strip()


def deep(pid: str, first: str = "", opened: bool = False) -> tuple[str, list[dict]]:
    """예전 설명과 표. h3 마다 한 칸으로 접고, 표의 첫 칸(용어)은 찾기에 넣는다."""
    p = SRC / "deep" / f"{pid}.html"
    if not p.exists(): return "", []
    out, idx, n = [], [], 0
    for i, part in enumerate(re.split(r"(?=<h3)", p.read_text(encoding="utf-8"))):
        if not part.strip(): continue
        m = re.match(r"<h3[^>]*>(.*?)</h3>", part, re.S); title = plain(m[1]) if m else first or "먼저 큰 그림"; body = part[m.end():] if m else part; did = f"d{i}"

        def row(r):
            nonlocal n
            c = re.findall(r"<td([^>]*)>(.*?)</td>", r[2], re.S)
            if len(c) < 2 or 'class="k"' not in c[0][0]: return r[0]
            n += 1; en = " ".join(plain(x) for x in re.findall(r'<span class="en">(.*?)</span>', c[0][1], re.S)); t = plain(re.sub(r'<span class="en">.*?</span>', " ", c[0][1], flags=re.S))
            if t and len(t) <= 34: idx.append({"t": t, "e": en[:60], "d": plain(c[1][1])[:150], "u": f"{pid}.html#r{n}"})
            return f'<tr id="r{n}"{r[1]}>{r[2]}</tr>'
        if not plain(body): continue                                # 예전에 그림만 있던 칸 — 새 논문 그림이 대신한다
        body = re.sub(r"<tr([^>]*)>(.*?)</tr>", row, body, flags=re.S)
        body = re.sub(r"<td>(?=(.*?)</td>)", lambda c: '<td class="nb">' if len(plain(c[1])) <= 14 else c[0], body, flags=re.S)      # '약 140~155' 가 두 줄로 갈리지 않게

        def wordy(t):                                               # 긴 글이 든 숫자표는 휴대폰에서 옆으로 밀지 않고 줄마다 쌓는다(.num 을 떼면 tables.js 가 쌓는다)
            return t[0].replace(" num", "", 1) if any(len(plain(c)) > 24 for c in re.findall(r"<td[^>]*>(.*?)</td>", t[0], re.S)) else t[0]
        body = re.sub(r'<table class="[^"]*\bnum\b[^"]*">.*?</table>', wordy, body, flags=re.S)
        body = re.sub(r'<br\s*/?>\s*(?=<span class="en">)', '<br /> ', body)      # 쌓인 표의 이름표가 '용량mAh/g' 로 붙지 않게
        k = body.count("<table"); out.append(f'<details class="dp" id="{did}"{" open" if opened else ""}><summary>{esc(title)}' + (f' <small>표 {k}</small>' if k else "") + f'</summary><div class="dp-b report">{body.strip()}</div></details>')
        idx.append({"t": title, "e": "", "d": "", "u": f"{pid}.html#{did}", "k": 2})
    return "".join(out), idx


HEAD = """<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title}</title>
  <meta name="description" content="{desc}" />
  <link rel="stylesheet" href="../assets/style.css?v=52" />
  <link rel="stylesheet" href="glossary.css?v={v}" />
</head>
<body class="gx">
  <header class="gx-top"><div class="gx-in">
    {brand}
    {nav}
  </div></header>
"""
FOOT = """
  <footer class="gx-foot"><div class="gx-in">
    <p>본 자료는 정보 제공 목적이며 투자 권유가 아닙니다. 수치는 대략적인 범위이며 제조사·조건에 따라 달라질 수 있습니다. 만화의 캐릭터와 그림은 이 사이트에서 직접 만들었습니다.</p>
  </div></footer>
  <script src="glossary.js?v={v}" defer></script>
  <script src="../assets/tables.js?v=1" defer></script>
</body>
</html>
"""


def episode(ep: dict, eps: list[dict]) -> tuple[str, list[dict]]:
    pid, comic, rest, idx, fig_n, seen = ep["id"], [], [], [], 0, False
    for kind, arg, lines in ep["blocks"]:
        if kind == "cut": comic.append(cut(arg, lines, not seen)); seen = True
        elif kind == "say": comic.append(f'<p class="mid">{md(" ".join(lines))}</p>')
        elif kind == "line": comic.append(f'<div class="one"><b>한 줄 정리</b><p>{md(" ".join(lines))}</p></div>')
        elif kind == "fig":
            fig_n += 1; rest.append(("fig", figure(f"{ep['no']}-{fig_n}" if ep.get("no") else str(fig_n), arg, lines)))
        elif kind == "steps":
            fig_n += 1; rest.append(("fig", steps(f"{ep['no']}-{fig_n}" if ep.get("no") else str(fig_n), arg, lines)))
        elif kind == "text": rest.append(("text", f'<div class="tx">{"".join(f"<p>{md(l)}</p>" for l in lines)}</div>'))
        elif kind == "terms": h, i = terms(lines, pid); rest.append(("terms", h)); idx += i
    dh, di = deep(pid, ep.get("deepfirst", ""), "deepopen" in ep); idx += di
    k = eps.index(ep); prev, nxt = eps[k - 1] if k else None, eps[k + 1] if k + 1 < len(eps) else None
    no = lambda e: f"{e['no']}화" if e.get("no") else "부록"
    figs = "".join(h for t, h in rest if t in ("fig", "text")); tm = "".join(h for t, h in rest if t == "terms")

    def go(e, cls, lab):
        return (f'<a class="{cls}" href="{e["id"]}.html">' + (img(e["thumb"], "", True) if e.get("thumb") else "") + f'<span><small>{lab} {no(e)}</small>{esc(e["title"])}</span></a>') if e else ""
    page = HEAD.format(title=f"{ep['title']} | 만화로 보는 배터리 용어집", desc=esc(ep["lead"]), v=VER, nav=NAV, brand='<a class="gx-brand" href="./">만화로 보는 배터리 용어집</a>')
    page += f"""  <main>
    <div class="{"col" if comic else "col2"} ep-h"><p class="ep-no">{no(ep)}</p><h1>{esc(ep['title'])}</h1><p class="ep-l">{md(ep['lead'])}</p></div>
"""
    if comic: page += f'    <div class="col comic">{"".join(comic)}</div>\n'
    if figs: page += f'    <section class="sec{"" if any(t == "fig" for t, _ in rest) else " only-t"}"><h2 class="fh">{esc(ep.get("figs", "논문 그림으로 다시 보기"))}</h2>{figs}</section>\n'
    if tm: page += f'    <section class="sec col2"><h2>이번 화 낱말</h2>{tm}</section>\n'
    if dh: page += f'    <section class="sec col2"><h2>{esc(ep.get("deeptitle", "더 깊이 보기"))}</h2><p class="hint">{esc(ep.get("deephint", "숫자와 표가 필요할 때 펼쳐 보십시오."))}</p>{dh}</section>\n'
    page += f'    <nav class="col2 pn-nav" aria-label="다른 화">{go(nxt, "nx", "다음")}{go(prev, "pv", "이전")}</nav>\n  </main>'
    return page + FOOT.format(v=VER), idx


def hub(eps: list[dict], n_terms: int, h: dict) -> str:
    page = HEAD.format(title="만화로 보는 배터리 용어집", desc=esc(h["lead"]), v=VER, nav=NAV, brand='<span class="gx-brand">이차전지 리포트</span>')
    cast = "".join(f'<li>{img(a, "", True)}<b>{esc(b)}</b><small>{md(c)}</small><span>{md(d)}</span></li>' for a, b, c, d in ([x.strip() for x in l.split("|", 3)] for _, _, ls in [b for b in h["blocks"] if b[0] == "cast"] for l in ls))
    groups = []
    for g in dict.fromkeys(e["group"] for e in eps):
        li = "".join(f'<li><a href="{e["id"]}.html">' + (img(e["thumb"], "", True) if e.get("thumb") else "") + f'<span><small>{e["no"] + "화" if e.get("no") else "부록"}</small><b>{esc(e["title"])}</b><i>{md(e["short"])}</i></span></a></li>' for e in eps if e["group"] == g)
        groups.append(f'<section class="grp"><h2>{esc(g)}</h2><ol class="eps">{li}</ol></section>')
    page += f"""  <main class="hub">
    {img(h["hero"], h["heroalt"], False)}
    <div class="hub-r">
      <div class="hub-t"><h1>{esc(h["title"])}</h1><p>{md(h["lead"])}</p><a class="go1" href="{eps[0]["id"]}.html">1화부터 읽기</a></div>
      <form class="fd" role="search" onsubmit="return false"><label for="q">용어 찾기</label><input id="q" type="search" autocomplete="off" placeholder="예: 전구체, LFP, 열폭주, AMPC" /><p id="qn" aria-live="polite">낱말 {n_terms}개가 들어 있습니다.</p><ol id="qr"></ol></form>
    </div>
    <section class="grp"><h2>나오는 친구들</h2><ul class="cast">{cast}</ul></section>
    {"".join(groups)}
  </main>"""
    return page + FOOT.format(v=VER)


def build() -> dict[str, str]:
    eps = [parse(p) for p in sorted(SRC.glob("[0-9][0-9]-*.txt"))]
    out, idx = {}, []
    for e in eps:
        out[f"{e['id']}.html"], i = episode(e, eps); idx += [{**t, "n": f"{e['no']}화" if e.get("no") else "부록"} for t in i]      # 같은 낱말이 여러 화에 나온다 — 몇 화인지 함께 보인다
    seen, uniq = set(), []
    for t in sorted(idx, key=lambda t: {1: 0, None: 1, 2: 2}[t.get("k")]):
        key = (t["t"], t["u"].split("#")[0])
        if key not in seen: seen.add(key); uniq.append(t)
    out["terms.json"] = json.dumps(uniq, ensure_ascii=False, separators=(",", ":"))
    h = parse(SRC / "hub.txt")
    out["index.html"] = hub(eps, sum(t.get("k") != 2 for t in uniq), h)
    return out


def main() -> int:
    made, bad = build(), []
    for name, text in made.items():
        p = OUT / name
        if "--check" in sys.argv:
            if not p.exists() or p.read_text(encoding="utf-8") != text: bad.append(name)
        else:
            p.write_text(text, encoding="utf-8")
    if bad:
        print("용어집 글감과 올라간 페이지가 다릅니다:", ", ".join(bad), "\npython scripts/build_glossary.py 로 다시 지어 주세요."); return 1
    print(f"용어집 {len(made) - 2}화 — " + ("올라간 것과 같습니다" if "--check" in sys.argv else "지었습니다"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
