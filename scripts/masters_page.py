"""투자 거장 페이지의 거장 카드 — 거장마다 묻는 것, 종목마다 다른 분석과 그림, 떨어진 회사와 까닭, 어제와 달라진 것.

원칙은 카드 맨 위에 한 번만 적고(묻는 것 · 답을 구하는 법), 종목 칸에는 그 회사 이야기만 적는다(2026-12-27 '복붙하는 느낌' 지적).
휴대폰에서 길어지지 않게 종목은 접어 두고 나라마다 첫 종목만 펼친다 — 접힌 채로도 '한 줄 결론'은 종목마다 다르게 보인다.
"""
from __future__ import annotations

import html
import re
from typing import Any

import investor_rules as R
import lens_charts
import master_lens as L

E = html.escape
MARK = {True: ("y", "통과"), False: ("n", "미달"), None: ("m", "참고")}
MKT = (("KR", "한국"), ("US", "미국"))
NOTHING = re.compile(r"(?:평소대로|변화 없음|비율 그대로|시장 전체 그대로|금리와 관계없이)")


def _days(x: dict, today: str) -> str:
    """며칠째 고른 종목인가."""
    if not x.get("since"):
        return ""
    if x.get("days", 1) <= 1 and x["since"] == today:
        return '<span class="lp-d new">새로 들어옴</span>'
    return f'<span class="lp-d">{x["days"]}거래일째</span>' if x.get("days", 1) > 1 else ""


def _checks(rows: list) -> str:
    if not rows:
        return ""
    return '<ul class="lp-c" aria-label="점검표">' + "".join(
        f'<li class="{MARK[k][0]}"><i title="{MARK[k][1]}" aria-label="{MARK[k][1]}"></i><span>{E(a)}</span> <b>{E(b)}</b></li>' for a, b, k in rows) + "</ul>"


def _read(rows: list) -> str:
    """풀어 쓴 문장들 — 걸리는 점은 이름표를 붙여 가른다."""
    return '<ul class="lp-r">' + "".join(f'<li class="{E(x["s"])}">' + ("<b>걸리는 점</b> " if x["s"] == "bad" else "") + f'{E(x["t"])}</li>' for x in rows) + "</ul>"


def _lines(rows: list) -> str:
    return ('<dl class="lp-l">' + "".join(f"<div><dt>{E(a)}</dt><dd>{E(b)}</dd></div>" for a, b in rows) + "</dl>") if rows else ""


def view_body(v: dict) -> str:
    """분석 한 칸의 속 — 그림 · 읽기 · 점검표 · 기억할 값."""
    return lens_charts.svg(v.get("chart")) + _read(v.get("read") or []) + _checks(v.get("checks") or []) + _lines(v.get("lines") or [])


def pick_item(x: dict, pid: str, res: dict, parts: dict[str, Any], open_: bool) -> str:
    """종목 하나. parts: investors.py 가 넘기는 그리기 함수들(회사 소개·이슈·현재가·지표 칸·실행 계획)."""
    v = x.get("lens")
    issues, profs = res.get("issues", {}), res.get("profiles", {})
    head = v["head"] if v else " · ".join(w for w in x.get("why", [])[:3])
    tag = (v or {}).get("tag") or x.get("tag") or ""
    body = view_body(v) if v else (f'<p class="lp-1y">상장한 지 얼마 안 됐거나 공시가 모자라 여러 해 실적을 볼 수 없습니다. 최근 1년 숫자로만 봤습니다.</p><p class="reason buy">{E(x.get("reason", ""))}</p>')
    more = parts["grid"](x.get("m"), pid) + parts["plan"](x)
    return (f'<li class="lp"><details{" open" if open_ else ""}><summary><span class="lp-n"><b>{E(x["name"])}</b><span class="code">{E(x["code"])}</span>'
            + (f'<span class="tag">{E(tag)}</span>' if tag else "") + _days(x, res["date"]) + f'<span class="lp-px">{E(R.price_text((x.get("m") or {}).get("price"), (x.get("m") or {}).get("mkt") or ""))}</span></span><span class="lp-h">{E(head)}</span></summary>'
            f'<div class="lp-b">{parts["company"](profs.get(x["t"]))}{body}{parts["issue"](x.get("view"), pid, issues.get(x["t"], []))}'
            + (f'<p class="macro-note">🌐 {E(x["macro"])}</p>' if x.get("macro") else "")
            + (f'<details class="lp-more"><summary>모든 지표 · 실행 계획 · 기술 신호</summary>{more}</details>' if more else "") + "</div></details></li>")


def miss_box(rows: list[dict]) -> str:
    """1년 숫자로는 앞섰는데 여러 해로 보고 떨어진 회사 — 왜 안 골랐는지가 그 거장을 가장 잘 보여 준다."""
    if not rows:
        return ""
    near = rows[0].get("near")
    lis = "".join(f'<li><b>{E(x["name"])}</b> <span>{E(x["head"])}</span><p>{E(x["text"])}</p></li>' for x in rows)
    title = "기준에 가장 가까웠던 회사" if near else "숫자는 앞섰지만 고르지 않은 회사"
    return f'<div class="miss"><p class="miss-h">{title}</p><ul>{lis}</ul></div>'


def card(p: dict, res: dict, parts: dict[str, Any], mac: dict | None) -> str:
    pid = p["id"]
    camp, color = R.CAMPS[p["camp"]]
    how = L.METHOD[pid]
    looks = "".join(f"<li>{E(x)}</li>" for x in p["looks"])
    gn = f'<p><b>그레이엄 수란?</b> {E(R.GRAHAM_NUMBER_ELI5)}</p>' if pid == "graham" else ""
    who = (f'<details class="who-more"><summary>어떤 사람인가 · 언제 파나</summary><p class="creed">{E(p["creed"])}</p>'
           f'<p><b>이렇게 생각하게 된 계기</b> {E(p["origin"])}</p><p><b>파는 때</b> {E(how["sell"])}</p>{gn}'
           f'<p><b>먼저 거르는 숫자</b></p><ul class="looks" aria-label="보는 기준">{looks}</ul></details>')
    # '평소대로'뿐인 날은 적지 않는다 — 읽을 것이 없는 줄이 카드마다 되풀이된다
    mline = f'<p class="mac-card"><b>🌐 오늘의 거시 반영</b> {E(mac["today"])}</p>' if mac and not NOTHING.match(mac["today"]) else ""
    body = ""
    for m, title in MKT:
        body += f'<h4>{title} <small>{E(parts["when"](m))}</small></h4>'
        if pid in ("dalio", "bogle"):
            v = ((res.get("views") or {}).get(pid) or {}).get(m)
            body += (f'<p class="lp-h solo">{E(v["head"])}</p>{view_body(v)}' if v else "") + parts["etf"](pid, m)
            continue
        ps = res["picks"][m].get(pid, [])
        body += (f'<ol class="lens">{"".join(pick_item(x, pid, res, parts, i == 0) for i, x in enumerate(ps))}</ol>' if ps else f'<p class="empty">{E(parts["empty"](m))}</p>')
        body += parts["held"](pid, m) + miss_box(((res.get("misses") or {}).get(m) or {}).get(pid) or [])
    return (f'<article class="inv" id="{pid}" style="--c:{color}"><header>{parts["avatar"](p)}<div><h3>{E(p["name"])}</h3>'
            f'<p class="meta">{E(p["life"])} · {E(p["known"])}</p></div></header>'
            f'<p class="style-pill"><span class="camp">{E(camp)}</span>{E(R.STYLES[pid].split(" · ", 1)[-1])}</p>'
            f'<p class="ask">{E(how["q"])}</p><p class="how">{E(how["how"])}</p>{who}{mline}{body}</article>')


def overview(res: dict, avatar) -> str:
    """13명이 저마다 무엇을 묻고 오늘 누구를 골랐나 — 카드로 가는 차례를 겸한다."""
    rows = ""
    for p in R.INVESTORS:
        pid = p["id"]
        if pid in ("dalio", "bogle"):
            v = (res.get("views") or {}).get(pid) or {}
            got = " · ".join(f"{title} {x['head']}" for m, title in MKT if (x := v.get(m))) or ("종목 대신 자산을 나눠 담습니다" if pid == "dalio" else "종목 대신 시장 전체를 삽니다")
        else:
            got = " · ".join(x["name"] for m, _ in MKT for x in res["picks"][m].get(pid, [])[:2]) or "오늘은 고른 종목이 없습니다"
        rows += (f'<li style="--c:{R.CAMPS[p["camp"]][1]}"><a href="#{pid}">{avatar(p, "sm")}<span class="ov-q"><b>{E(p["short"])}</b> {E(L.METHOD[pid]["q"])}</span>'
                 f'<span class="ov-p">{E(got)}</span></a></li>')
    return f'<ol class="ov">{rows}</ol>'


def changes_box(res: dict) -> str:
    """어제와 달라진 것 — 들어온 종목, 빠진 종목과 까닭."""
    ch = res.get("changes") or {}
    n_in = sum(len(c["in"]) for m in ch for c in ch[m])
    n_out = sum(len(c["out"]) for m in ch for c in ch[m])
    if not ch or not (n_in or n_out):
        return '<p class="chg-none">어제와 견줘 들어오거나 빠진 종목이 없습니다. 실적이 바뀌지 않는 날에 종목이 바뀌지 않는 것이 거장들의 방식입니다.</p>' if ch else ""
    lis = ""
    for m, title in MKT:
        for c in ch.get(m) or []:
            ins = "".join(f'<span class="in">+ {E(n)}</span>' for n in c["in"])
            outs = "".join(f'<span class="out">− {E(o["name"])} <small>{E(o["why"])}</small></span>' for o in c["out"])
            lis += f'<li style="--c:{R.CAMPS[R.BY_ID[c["pid"]]["camp"]][1]}"><b>{E(R.BY_ID[c["pid"]]["short"])} <small>{title}</small></b>{ins}{outs}</li>'
    note = f'<p class="chg-note">{E(res["change_note"])}</p>' if res.get("change_note") else ""
    small = n_in + n_out <= 8
    return f'<details class="chg-box"{" open" if small else ""}><summary>오늘 달라진 것 <small>들어온 종목 {n_in} · 빠진 종목 {n_out}</small></summary>{note}<ul>{lis}</ul></details>'


def section(res: dict, parts: dict[str, Any]) -> str:
    stances = (res.get("macro") or {}).get("stances") or {}
    cards = "".join(card(p, res, parts, stances.get(p["id"])) for p in R.INVESTORS)
    return ('<section aria-labelledby="inv-h"><h2 id="inv-h">거장별로 보면</h2>'
            '<p class="comic-note">13명은 같은 회사에 서로 다른 것을 묻습니다. 최근 1년 숫자로 후보를 추린 뒤, 지난 4년 실적과 5년 주가로 그 물음에 답해 보고 남은 회사만 싣습니다. '
            f'이름을 누르면 카드로 갑니다. {E(R.PLAN_NOTE)}</p>'
            f'{overview(res, parts["avatar"])}{changes_box(res)}<div class="inv-grid">{cards}</div></section>')
