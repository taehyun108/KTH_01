"""통상현황 만화를 페이지에 넣는다.

  글감  content/trade/comic.txt      장마다 네 컷(용어집 만화와 같은 문법)
  그림  site/trade/img/tcN_M.webp    art/trade/scenes.py(블렌더)로 그린다
  결과  site/trade/index.html 의 <!-- comic:이름 --> 와 <!-- /comic --> 사이

  실행: python scripts/build_trade_comic.py          (넣는다)
        python scripts/build_trade_comic.py --check  (글감과 페이지가 같은지만 본다)

본문은 손으로 쓴 그대로 두고 표시 사이만 갈아 끼운다. 매주 최신화할 때는 글감의 숫자·날짜만 고치면 된다.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import build_glossary as bg

ROOT = Path(__file__).resolve().parent.parent
SRC, PAGE, IMG = ROOT / "content/trade/comic.txt", ROOT / "site/trade/index.html", ROOT / "site/trade/img"
VER = "1"


def read(text: str) -> list[dict]:
    """[{id, tag, title, cuts: [(이름, 설명, 줄들)]}]"""
    out = []
    for part in re.split(r"^== ", re.sub(r"^#.*\n", "", text, flags=re.M), flags=re.M)[1:]:
        head, *cuts = re.split(r"^@@ cut ", part, flags=re.M)
        pid, tag, title = (x.strip() for x in head.split("|"))
        got = []
        for c in cuts:
            first, _, rest = c.partition("\n"); name, _, alt = (x.strip() for x in first.partition("|"))
            got.append((name, alt, [l.strip() for l in rest.splitlines() if l.strip()]))
        out.append({"id": pid, "tag": tag, "title": title, "cuts": got})
    return out


def size(name: str) -> tuple[int, int]:
    b = (IMG / f"{name}.webp").read_bytes()[:40]
    return int.from_bytes(b[26:28], "little") & 0x3FFF, int.from_bytes(b[28:30], "little") & 0x3FFF


def md(text: str) -> str:
    return re.sub(r"(\d월) (\d+일)", "\\1\u00a0\\2", bg.md(text))          # '1월'과 '10일' 사이에서 줄이 갈리지 않게


def cut(name: str, alt: str, lines: list[str]) -> str:
    up, dn = [], []
    for l in lines:
        if l.startswith("*"): dn.append(f'<p class="nar">{md(l[1:])}</p>'); continue
        who, _, text = l.partition("|"); w, x, side = who.split()
        (up if side == "up" else dn).append(f'<p class="say {side}" style="--x:{x}%"><span class="who">{bg.esc(bg.CAST[w])}: </span>{md(text)}</p>')
    w, h = size(name)
    return (f'<figure class="cut">{"".join(up)}<img src="img/{name}.webp?v={VER}" width="{w}" height="{h}" alt="{bg.esc(alt)}" loading="lazy" decoding="async"><div class="bt">{"".join(dn)}</div></figure>')


def block(s: dict) -> str:
    return (f'<section class="tc" aria-label="만화: {bg.esc(s["title"])}"><p class="tc-t"><span>{bg.esc(s["tag"])}</span> {bg.md(s["title"])}</p>\n'
            f'<div class="tc-g">\n' + "\n".join(cut(*c) for c in s["cuts"]) + "\n</div></section>")


def place(html: str, text: str) -> str:
    for s in read(text):
        pat = re.compile(rf"(<!-- comic:{re.escape(s['id'])} -->).*?(<!-- /comic -->)", re.S)
        if len(pat.findall(html)) != 1: raise SystemExit(f"페이지에 <!-- comic:{s['id']} --> 자리가 하나 있어야 합니다")
        html = pat.sub(lambda m: f"{m[1]}\n{block(s)}\n{m[2]}", html)
    return html


def main() -> int:
    now = PAGE.read_text(encoding="utf-8"); made = place(now, SRC.read_text(encoding="utf-8"))
    if "--check" in sys.argv:
        print("통상현황 만화 — " + ("글감과 같습니다" if made == now else "글감과 다릅니다. python scripts/build_trade_comic.py 로 다시 넣어 주세요")); return int(made != now)
    PAGE.write_text(made, encoding="utf-8"); print(f"통상현황 만화 — {sum(len(s['cuts']) for s in read(SRC.read_text(encoding='utf-8')))}컷을 넣었습니다"); return 0


if __name__ == "__main__":
    sys.exit(main())
