"""투자 거장 캐리커처 — 손으로 그린 듯한 만화 얼굴(SVG). 사진처럼 닮게 그리려는 게 아니라,
널리 알려진 특징(흰 머리·굵은 안경·나비넥타이·흰 수염 …)과 투자 방식을 뜻하는 소품으로 알아보게 한다.

  · 머리를 크게, 몸을 작게(캐리커처 비율). 테두리 색 = 학파 색(investor_rules.CAMPS).
  · id 없는 SVG 라 한 페이지에 같은 얼굴이 여러 번 나와도 문제없다.
  · 소품(📘 책·🛒 장바구니·🌍 지구본 …)은 SVG 밖의 작은 배지로 붙인다 — 글꼴마다 이모지가 달라도 얼굴은 그대로.
"""
from __future__ import annotations

import html

INK = "#1a2230"

# skin 피부 · hair 머리색 · brow 눈썹색 · style 머리 모양 · glasses 안경 · brows 눈썹 모양 · mouth 입
# acc 넥타이 종류 · tie 넥타이 색 · suit 정장 색 · beard 수염 · prop 소품(배지) · prop_label 소품 뜻
SPECS: dict[str, dict] = {
    "graham": dict(skin="#f2d3b3", hair="#a3a9b3", brow="#6b7280", style="side", glasses="round", brows="thin",
                   mouth="smile", acc="bowtie", tie="#0f766e", suit="#334155", prop="📘", prop_label="『증권분석』"),
    "buffett": dict(skin="#f6d2b8", hair="#f8fafc", brow="#9ca3af", style="swept", glasses="big", brows="bushy",
                    mouth="grin", acc="tie", tie="#b91c1c", suit="#1f2937", prop="📰", prop_label="신문 읽기"),
    "munger": dict(skin="#efcfb0", hair="#d1d5db", brow="#4b5563", style="bald", glasses="thick", brows="stern",
                   mouth="flat", acc="tie", tie="#111827", suit="#374151", prop="🔄", prop_label="뒤집어 생각하기"),
    "lynch": dict(skin="#f7d6be", hair="#ffffff", brow="#9ca3af", style="full", glasses=None, brows="thin",
                  mouth="grin", acc="tie", tie="#7c3aed", suit="#1e3a8a", prop="🛒", prop_label="아는 것에 투자"),
    "fisher": dict(skin="#f0cfae", hair="#e5e7eb", brow="#6b7280", style="side", glasses="round", brows="thin",
                   mouth="smile", acc="bowtie", tie="#7c3aed", suit="#44403c", prop="🔍", prop_label="소문 수집"),
    "klarman": dict(skin="#f1d1b4", hair="#3f3f46", brow="#27272a", style="short", glasses="rect", brows="thin",
                    mouth="flat", acc="tie", tie="#0f766e", suit="#1f2937", prop="🛡", prop_label="안전마진"),
    "marks": dict(skin="#f2d2b6", hair="#9ca3af", brow="#4b5563", style="bald", glasses="rect", brows="thin",
                  mouth="smile", acc="tie", tie="#0369a1", suit="#334155", prop="📝", prop_label="투자 메모"),
    "templeton": dict(skin="#f3d6bd", hair="#e5e7eb", brow="#9ca3af", style="slick", glasses=None, brows="thin",
                      mouth="smile", acc="bowtie", tie="#0f766e", suit="#1e293b", prop="🌍", prop_label="세계 바겐 헌팅"),
    "dalio": dict(skin="#f1cfae", hair="#9ca3af", brow="#4b5563", style="short", glasses=None, brows="thin",
                  mouth="flat", acc="turtleneck", tie="#111827", suit="#111827", prop="☂️", prop_label="올웨더"),
    "soros": dict(skin="#efcdb0", hair="#d1d5db", brow="#6b7280", style="side", glasses="big", brows="bushy",
                  mouth="smirk", acc="tie", tie="#c2410c", suit="#292524", prop="🌊", prop_label="추세의 파도"),
    "druckenmiller": dict(skin="#f2d0b2", hair="#a8a29e", brow="#57534e", style="short", glasses=None, brows="bold",
                          mouth="grin", acc="tie", tie="#ea580c", suit="#1f2937", prop="🚀", prop_label="크게 건다"),
    "simons": dict(skin="#efcdb0", hair="#f1f5f9", brow="#9ca3af", style="bald", glasses=None, brows="thin",
                   mouth="smile", acc="open", tie="#475569", suit="#475569", beard=True, prop="∑", prop_label="수학 모델"),
    "bogle": dict(skin="#f2d3b6", hair="#e5e7eb", brow="#9ca3af", style="bald", glasses=None, brows="thin",
                  mouth="smile", acc="tie", tie="#475569", suit="#1e3a8a", prop="🌾", prop_label="건초더미째"),
}


def _hair(style: str, c: str) -> str:
    tuft = (f'<path d="M19.9 23.5q-1.6 5 .8 8.6q.5-4.6 2.5-7.2z" fill="{c}" stroke="{INK}" stroke-width=".8"/>'
            f'<path d="M44.1 23.5q1.6 5-.8 8.6q-.5-4.6-2.5-7.2z" fill="{c}" stroke="{INK}" stroke-width=".8"/>')
    if style == "bald":
        return tuft + f'<path d="M26 14.4q6-2.2 12 0" fill="none" stroke="#fff" stroke-width="1.2" opacity=".55"/>'
    if style == "side":
        return tuft + f'<path d="M23.4 16.8q8.6-6.2 17.2 0q-8.6-2.8-17.2 0z" fill="{c}" stroke="{INK}" stroke-width=".8"/>'
    if style == "swept":
        return (f'<path d="M19.6 24C18.8 13 27 9.2 33.2 9.8C40.4 10.4 46 14.2 44.6 23.4C42.4 17.6 37.4 15.4 31 16.3'
                f'C26.2 17 22 19.6 19.6 24z" fill="{c}" stroke="{INK}" stroke-width=".9"/>'
                f'<path d="M27 12.4q6-1.8 12 1.6" fill="none" stroke="{INK}" stroke-width=".6" opacity=".5"/>')
    if style == "full":
        return (f'<path d="M18.4 25C15.6 14 23.6 6.4 32 7.4C41 6.4 48.8 14 45.6 25C44 18.2 39 14.6 32 14.9'
                f'C25 14.6 20 18.2 18.4 25z" fill="{c}" stroke="{INK}" stroke-width=".9"/>'
                f'<path d="M22 13.6q4-3.4 8-1.6M30 11.2q5-2.4 10 .6M38 12.4q3.6 1 5 4" fill="none" stroke="{INK}"'
                f' stroke-width=".6" opacity=".45"/>')
    if style == "slick":
        return (f'<path d="M19.8 23C20 13.4 27 10.4 32.5 10.5C39 10.5 44.6 13.8 44.2 23C41 16.4 37.4 15 32 15.2'
                f'C26.6 15.4 22.6 17.4 19.8 23z" fill="{c}" stroke="{INK}" stroke-width=".9"/>'
                f'<path d="M24 15.6q8-4.4 16-.6M25.4 13.2q7-3 13.2-.4" fill="none" stroke="{INK}" stroke-width=".55"'
                f' opacity=".45"/>')
    # short
    return (f'<path d="M20 21.4C21 13 27 10.8 32 11C38 10.8 43.6 13 44 21.4C40.4 17 36 16 32 16C28 16 23.6 17 20 21.4z"'
            f' fill="{c}" stroke="{INK}" stroke-width=".9"/>')


def _brows(kind: str, c: str) -> str:
    if kind == "stern":
        return (f'<path d="M24.4 22.4L30.2 24.3M33.8 24.3L39.6 22.4" stroke="{c}" stroke-width="1.9"'
                f' stroke-linecap="round"/>')
    w = {"bushy": 2.6, "bold": 2.2}.get(kind, 1.3)
    return (f'<path d="M24.6 23.4q3-1.8 6 0M33.4 23.4q3-1.8 6 0" fill="none" stroke="{c}" stroke-width="{w}"'
            f' stroke-linecap="round"/>')


def _glasses(kind: str | None) -> str:
    if not kind:
        return ""
    if kind == "round":
        lens = ('<circle cx="27.5" cy="27" r="3.7"/><circle cx="36.5" cy="27" r="3.7"/>'
                '<path d="M31.2 27h1.6"/>')
        return f'<g fill="#fff" fill-opacity=".25" stroke="{INK}" stroke-width="1.2">{lens}</g>'
    if kind == "rect":
        lens = ('<rect x="23.4" y="24.6" width="8.2" height="5.2" rx="1"/><rect x="32.4" y="24.6" width="8.2"'
                ' height="5.2" rx="1"/><path d="M31.6 26.6h.8"/>')
        return f'<g fill="#fff" fill-opacity=".25" stroke="{INK}" stroke-width="1.1">{lens}</g>'
    sw = 2.3 if kind == "thick" else 1.3
    lens = ('<rect x="22.6" y="23.4" width="9.2" height="7.4" rx="2.6"/><rect x="32.2" y="23.4" width="9.2"'
            ' height="7.4" rx="2.6"/><path d="M31.8 26.4h.4"/>')
    return f'<g fill="#fff" fill-opacity=".25" stroke="{INK}" stroke-width="{sw}">{lens}</g>'


def _mouth(kind: str) -> str:
    if kind == "grin":
        return (f'<path d="M27.4 33.4q4.6 5.4 9.2 0z" fill="#fff" stroke="{INK}" stroke-width="1.2"'
                f' stroke-linejoin="round"/>')
    if kind == "flat":
        return f'<path d="M29 35.2h6" stroke="{INK}" stroke-width="1.3" stroke-linecap="round"/>'
    if kind == "smirk":
        return f'<path d="M28.6 34.8q4 1.8 7.2-1.4" fill="none" stroke="{INK}" stroke-width="1.3" stroke-linecap="round"/>'
    return f'<path d="M28.6 34q3.4 3 6.8 0" fill="none" stroke="{INK}" stroke-width="1.3" stroke-linecap="round"/>'


def _neckwear(kind: str, tie: str) -> str:
    collar = '<path d="M27 45.2L32 51.6L37 45.2z" fill="#fff" stroke="#cbd5e1" stroke-width=".5"/>'
    if kind == "tie":
        return collar + f'<path d="M30.9 47.6h2.2l1 8.2l-2.1 2.6l-2.1-2.6z" fill="{tie}" stroke="{INK}" stroke-width=".5"/>'
    if kind == "bowtie":
        return collar + (f'<path d="M26.8 45.4L32 47.8L26.8 50.4zM37.2 45.4L32 47.8L37.2 50.4z" fill="{tie}"'
                         f' stroke="{INK}" stroke-width=".6"/><circle cx="32" cy="47.8" r="1.3" fill="{tie}"/>')
    if kind == "turtleneck":
        return f'<rect x="27.4" y="41.6" width="9.2" height="6" rx="2" fill="{tie}"/>'
    return collar   # open collar


def svg(pid: str, label: str = "", color: str = "#0284c7") -> str:
    """거장 한 명의 캐리커처 SVG(정사각, 크기는 CSS 가 정한다)."""
    s = SPECS.get(pid)
    if not s:
        return ""
    beard = (f'<path d="M20.4 30C21 40.4 27 44.8 32 44.8C37 44.8 43 40.4 43.6 30C41 36.2 37 38.6 32 38.7'
             f'C27 38.6 23 36.2 20.4 30z" fill="{s["hair"]}" stroke="{INK}" stroke-width=".8"/>') if s.get("beard") else ""
    body = (f'<path d="M13.2 56C16 47 24 45 32 45C40 45 48 47 50.8 56A30.5 30.5 0 0 1 13.2 56z" fill="{s["suit"]}"/>'
            + _neckwear(s["acc"], s["tie"]))
    head = (f'<rect x="28.5" y="38.6" width="7" height="7.4" fill="{s["skin"]}"/>'
            f'<ellipse cx="19.8" cy="28.4" rx="2.3" ry="3.3" fill="{s["skin"]}" stroke="{INK}" stroke-width="1"/>'
            f'<ellipse cx="44.2" cy="28.4" rx="2.3" ry="3.3" fill="{s["skin"]}" stroke="{INK}" stroke-width="1"/>'
            f'<ellipse cx="32" cy="27.2" rx="12.6" ry="14.2" fill="{s["skin"]}" stroke="{INK}" stroke-width="1.4"/>')
    face = (f'<circle cx="24.4" cy="31.6" r="1.9" fill="#fb7185" opacity=".28"/>'
            f'<circle cx="39.6" cy="31.6" r="1.9" fill="#fb7185" opacity=".28"/>'
            f'<circle cx="27.5" cy="27.1" r="1.35" fill="{INK}"/><circle cx="36.5" cy="27.1" r="1.35" fill="{INK}"/>'
            f'<path d="M32 28.6q-1.7 3.2.3 3.7" fill="none" stroke="{INK}" stroke-width="1" stroke-linecap="round"/>')
    title = html.escape(f"{label} 캐리커처" if label else "캐리커처")
    return (f'<svg viewBox="0 0 64 64" role="img" aria-label="{title}" xmlns="http://www.w3.org/2000/svg">'
            f'<circle cx="32" cy="32" r="30.5" fill="{color}" fill-opacity=".13" stroke="{color}" stroke-width="3"/>'
            f'{body}<g transform="translate(32 28) scale(1.1) translate(-32 -28)">'
            f'{head}{beard}{_hair(s["style"], s["hair"])}{face}{_brows(s["brows"], s["brow"])}'
            f'{_glasses(s.get("glasses"))}{_mouth(s["mouth"])}</g></svg>')
