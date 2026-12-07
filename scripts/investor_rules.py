"""투자 거장 13명의 원칙을 숫자 기준으로 옮긴 선별 규칙(네트워크·모델 없이 돌아가는 순수 함수).

원칙은 각자의 책·공개 서한·인터뷰로 널리 알려진 내용을 '단순화'한 것이다. 실제 인물이 고른
종목이 아니며, 페이지에도 그렇게 적는다. 기준 숫자를 바꾸면 회귀 검사(check_investor_*)가 잡는다.

종목 한 줄(row)의 모양 — 값이 없으면 None
  t(야후 티커) code name mkt('KR'|'US') sector price mcap
  per pbr roe(%) debt(부채비율 = 총부채/총자본 %) opm(영업이익률 %) rev_g eps_g(전년 대비 %)
  div(배당수익률 %) fcf_y(잉여현금흐름/시가총액 %) ev_ebitda beta
  chg52(52주 수익률 %) vs50 vs200(이동평균 대비 %) off_hi(52주 고점 대비 %, 음수) off_lo(52주 저점 대비 %)
  net_cash(현금 > 차입금)
"""
from __future__ import annotations

import math
import statistics
from typing import Any, Callable

Row = dict[str, Any]

CAMPS = {
    "value": ("가치투자", "#0f766e"),
    "growth": ("성장주 투자", "#7c3aed"),
    "macro": ("매크로·추세", "#c2410c"),
    "quant": ("퀀트·인덱스", "#475569"),
}
# 학파 안에서도 결이 다르다 — 카드·말풍선에 '성향'으로 보여 준다(2026-12-08 사용자 요청)
STYLES = {
    "graham": "가치투자 · 안전마진(딥밸류)", "buffett": "가치투자 · 우량주 장기보유",
    "munger": "가치투자 · 위대한 기업(퀄리티)", "lynch": "성장주 · 성장 대비 싼 주식(GARP)",
    "fisher": "성장주 · 탁월한 기업 장기보유", "klarman": "가치투자 · 역발상 안전마진",
    "marks": "역발상 · 시장 사이클", "templeton": "역발상 · 글로벌 바겐 헌팅",
    "dalio": "매크로 · 자산배분(올웨더)", "soros": "매크로 · 추세 추종(재귀성)",
    "druckenmiller": "매크로 · 추세 집중투자", "simons": "퀀트 · 통계·알고리즘",
    "bogle": "인덱스 · 패시브 장기투자",
}

# 순서 = 페이지 카드 순서. 말투(voice)는 토론 대사 생성에만 쓴다.
INVESTORS: list[dict[str, Any]] = [
    {"id": "graham", "name": "벤저민 그레이엄", "short": "그레이엄", "mark": "그", "camp": "value",
     "life": "1894–1976", "known": "『현명한 투자자』 · 가치투자의 아버지",
     "creed": "주식은 사업의 한 조각이고, 시장은 변덕스러운 동업자 '미스터 마켓'일 뿐입니다. "
              "내재가치보다 충분히 쌀 때, 곧 안전마진이 있을 때만 삽니다.",
     "looks": ["PER 15배 이하", "PBR 1.5배 이하", "PER×PBR 22.5 이하", "부채비율 100% 이하"],
     "voice": "원칙을 강조하는 노교수 말투(~하게나, ~일세)"},
    {"id": "buffett", "name": "워런 버핏", "short": "버핏", "mark": "버", "camp": "value",
     "life": "1930년생", "known": "버크셔 해서웨이 · 오마하의 현인",
     "creed": "훌륭한 기업을 적정한 가격에 사서 오래 갖고 갑니다. 경쟁자가 넘보기 어려운 해자와 "
              "높은 자본수익률이 핵심이죠.",
     "looks": ["ROE 15% 이상", "영업이익률 15% 이상", "부채비율 80% 이하", "PER 25배 이하"],
     "voice": "유머러스하고 느긋한 할아버지(~라네, 허허)"},
    {"id": "munger", "name": "찰리 멍거", "short": "멍거", "mark": "멍", "camp": "value",
     "life": "1924–2023", "known": "버크셔 해서웨이 부회장",
     "creed": "평범한 기업을 싸게 사느니 위대한 기업을 제값에 사겠습니다. 그리고 늘 뒤집어 "
              "생각합니다 — 어떻게 하면 망하는지부터.",
     "looks": ["ROE 20% 이상", "영업이익률 20% 이상", "부채비율 60% 이하", "매출 성장"],
     "voice": "짧고 직설적인 독설가(~야. 그건 어리석은 짓이지)"},
    {"id": "lynch", "name": "피터 린치", "short": "린치", "mark": "린", "camp": "growth",
     "life": "1944년생", "known": "피델리티 마젤란 펀드",
     "creed": "아는 회사에 투자하세요. 이익이 꾸준히 크는데 주가는 그 성장률보다 싼 회사, "
              "곧 PEG 1 이하가 큰 수익의 씨앗입니다.",
     "looks": ["PEG 1 이하", "이익성장 10~100%", "PER 30배 이하", "부채비율 100% 이하"],
     "voice": "친근한 동네 형 같은 말투(~거든요!, ~잖아요)"},
    {"id": "fisher", "name": "필립 피셔", "short": "피셔", "mark": "피", "camp": "growth",
     "life": "1907–2004", "known": "『위대한 기업에 투자하라』",
     "creed": "탁월한 성장 기업 몇 곳을 깊이 알고 아주 오래 보유합니다. 매출이 계속 크고 "
              "이익률이 좋아지며, 연구개발로 내일을 준비하는 회사죠.",
     "looks": ["매출성장 15% 이상", "영업이익률 15% 이상", "ROE 12% 이상"],
     "voice": "차분하고 신중한 학자(~지요)"},
    {"id": "klarman", "name": "세스 클라만", "short": "클라만", "mark": "클", "camp": "value",
     "life": "1957년생", "known": "바우포스트 그룹 · 『안전마진』",
     "creed": "안전마진이 전부입니다. 남들이 외면한 자산을 내재가치보다 한참 싸게 사고, "
              "기회가 없을 땐 현금을 들고 기다립니다.",
     "looks": ["PBR 1배 이하", "순현금 또는 부채비율 50% 이하", "잉여현금흐름 플러스"],
     "voice": "조용하고 신중한 말투(~입니다만)"},
    {"id": "marks", "name": "하워드 막스", "short": "막스", "mark": "막", "camp": "value",
     "life": "1946년생", "known": "오크트리 캐피털 · 투자 메모",
     "creed": "지금 사이클의 어디쯤인지부터 봅니다. 남들이 두려워 팔 때, 망하지 않을 회사를 "
              "골라 위험을 통제하며 삽니다 — 한 번 더 생각하는 2차적 사고로요.",
     "looks": ["52주 고점 대비 25% 이상 하락", "부채비율 100% 이하", "ROE 5% 이상"],
     "voice": "메모를 읽듯 조곤조곤(2차적으로 생각해 보면~)"},
    {"id": "templeton", "name": "존 템플턴", "short": "템플턴", "mark": "템", "camp": "value",
     "life": "1912–2008", "known": "템플턴 그로스 펀드 · 글로벌 투자",
     "creed": "비관이 극에 달했을 때가 가장 좋은 매수 시점입니다. 전 세계에서 가장 싸고 "
              "가장 외면받는 곳을 찾습니다.",
     "looks": ["PER이 시장 중앙값의 60% 이하", "52주 저점 대비 20% 이내", "흑자"],
     "voice": "온화하고 낙관적인 신사(~지요, 허허)"},
    {"id": "dalio", "name": "레이 달리오", "short": "달리오", "mark": "달", "camp": "macro",
     "life": "1949년생", "known": "브리지워터 · 올웨더",
     "creed": "미래는 아무도 모릅니다. 성장과 물가가 어느 쪽으로 가도 버티도록 주식·채권·금·"
              "원자재에 위험을 나눠 담습니다.",
     "looks": ["주식 30 · 장기채 40 · 중기채 15 · 금 7.5 · 원자재 7.5"],
     "voice": "원칙을 차근차근 말하는 사람(원칙대로라면~)"},
    {"id": "soros", "name": "조지 소로스", "short": "소로스", "mark": "소", "camp": "macro",
     "life": "1930년생", "known": "퀀텀 펀드 · 재귀성 이론",
     "creed": "시장은 늘 틀리고, 그 틀림이 다시 현실을 바꿉니다. 추세가 스스로를 강화할 때 "
              "올라타고, 깨질 때 재빨리 내립니다.",
     "looks": ["52주 수익률 30% 이상", "주가가 50일선·200일선 위", "52주 고점 대비 10% 이내"],
     "voice": "철학적이고 약간 냉소적(시장은 늘 틀리지~)"},
    {"id": "druckenmiller", "name": "스탠리 드러켄밀러", "short": "드러켄밀러", "mark": "드",
     "camp": "macro", "life": "1953년생", "known": "듀케인 캐피털",
     "creed": "유동성과 이익의 흐름을 보고, 확신이 서면 크게 겁니다. 틀렸다 싶으면 미련 없이 접고요.",
     "looks": ["이익 또는 매출 성장 20% 이상", "주가가 200일선 위", "52주 상승"],
     "voice": "단호하고 공격적(크게 가야죠!)"},
    {"id": "simons", "name": "짐 사이먼스", "short": "사이먼스", "mark": "사", "camp": "quant",
     "life": "1938–2024", "known": "르네상스 테크놀로지",
     "creed": "이야기는 필요 없습니다. 데이터에서 찾은 작은 우위를 수없이, 기계적으로 쌓을 뿐이죠.",
     "looks": ["모멘텀·추세·가치·수익성·저변동성 5개 요인 합산"],
     "voice": "숫자로만 말하는 수학자(데이터상으로는~)"},
    {"id": "bogle", "name": "존 보글", "short": "보글", "mark": "보", "camp": "quant",
     "life": "1929–2019", "known": "뱅가드 창업자 · 인덱스 펀드",
     "creed": "건초더미에서 바늘을 찾지 말고 건초더미를 통째로 사세요. 비용이 수익을 갉아먹습니다.",
     "looks": ["시장 전체를 담는 저비용 ETF", "오래 보유"],
     "voice": "소탈하지만 고집 있는 할아버지(그냥 시장 전체를 사세요)"},
]
BY_ID = {p["id"]: p for p in INVESTORS}

# 달리오 올웨더 — (역할, 비중, 미국 ETF, 국내 ETF 이름 찾기 단서)
ALL_WEATHER = [
    ("주식", 30.0, "SPY", ["KODEX 200"]),
    ("장기채", 40.0, "TLT", ["국고채30년"]),
    ("중기채", 15.0, "IEF", ["국고채10년"]),
    ("금", 7.5, "GLD", ["KRX금현물", "금현물"]),
    ("원자재", 7.5, "DBC", []),
]
# 보글 — 시장 전체(한국: 코스피200 대표 ETF, 미국: S&P500)
BOGLE = {"KR": ["KODEX 200", "TIGER 200"], "US": ["VOO", "SPY"]}

# 테마 — 한국은 국내 ETF 이름으로 찾고(가장 큰 것), 미국은 대표 ETF 티커.
KR_THEMES: list[tuple[str, list[str]]] = [
    ("2차전지", ["KODEX 2차전지산업", "TIGER 2차전지TOP10"]),
    ("반도체", ["KODEX 반도체", "TIGER 반도체TOP10"]),
    ("AI 전력기기", ["KODEX AI전력핵심설비", "TIGER 코리아AI전력기기TOP3플러스"]),
    ("조선", ["SOL 조선TOP3플러스", "KODEX 조선TOP10", "TIGER 조선TOP10"]),
    ("방산", ["PLUS K방산", "KODEX 방산TOP10"]),
    ("원자력", ["TIGER 코리아원자력", "HANARO 원자력iSelect"]),
    ("바이오", ["TIGER 바이오TOP10", "KODEX 바이오"]),
    ("로봇", ["TIGER 코리아휴머노이드로봇산업", "KODEX 로봇액티브"]),
    ("은행", ["KODEX 은행"]),
    ("증권", ["KODEX 증권", "TIGER 증권"]),
    ("자동차", ["KODEX 자동차"]),
    ("건설", ["KODEX 건설"]),
    ("철강", ["KODEX 철강"]),
    ("화장품", ["TIGER 화장품"]),
    ("게임", ["KODEX 게임산업"]),
]
US_THEMES: list[tuple[str, str]] = [
    ("반도체", "SMH"), ("소프트웨어", "IGV"), ("AI·로봇", "BOTZ"), ("2차전지·리튬", "LIT"),
    ("청정에너지", "ICLN"), ("우라늄·원자력", "URA"), ("방산·항공", "ITA"), ("바이오", "XBI"),
    ("금융", "XLF"), ("에너지", "XLE"), ("헬스케어", "XLV"), ("경기소비재", "XLY"),
    ("필수소비재", "XLP"), ("산업재", "XLI"), ("유틸리티", "XLU"), ("인프라", "PAVE"), ("금", "GLD"),
]
# 리포트 언급을 셀 때 쓰는 낱말(테마 이름이 곧 낱말이 아닌 것만)
THEME_WORDS = {"2차전지": ["2차전지", "이차전지", "배터리"], "AI 전력기기": ["전력기기", "변압기", "전력망"],
               "원자력": ["원자력", "원전", "SMR"], "로봇": ["로봇", "휴머노이드"],
               "2차전지·리튬": ["리튬", "배터리"], "우라늄·원자력": ["우라늄", "원전"],
               "AI·로봇": ["로봇", "AI"], "방산·항공": ["방산", "항공"]}


# ── 표기 ────────────────────────────────────────────────────────────────
def fx(v: float | None, unit: str = "배", nd: int = 1) -> str:
    return "—" if v is None else f"{v:,.{nd}f}{unit}"


def fp(v: float | None, nd: int = 1, sign: bool = False) -> str:
    if v is None:
        return "—"
    return f"{v:+,.{nd}f}%" if sign else f"{v:,.{nd}f}%"


def ok(*vals: Any) -> bool:
    return all(v is not None and not (isinstance(v, float) and math.isnan(v)) for v in vals)


def _pick(r: Row, score: float, why: list[str], tag: str = "", reason: str = "") -> dict[str, Any]:
    return {"t": r["t"], "code": r.get("code", r["t"]), "name": r["name"], "score": round(score, 3),
            "why": [w for w in why if w], "tag": tag, "reason": reason}


def _top(cands: list[tuple], n: int, pid: str = "", ctx: dict | None = None) -> list[dict[str, Any]]:
    """점수 순 상위 n. pid 를 주면 그 거장의 말로 '왜 골랐나' 한두 문장을 붙인다(숫자는 지표 그대로)."""
    cands.sort(key=lambda x: x[0], reverse=True)
    out, seen = [], set()
    for score, r, why, tag in cands:
        if r["t"] in seen:
            continue
        seen.add(r["t"])
        out.append(_pick(r, score, why, tag, reason(pid, r, ctx or {}, score, tag) if pid else ""))
        if len(out) >= n:
            break
    return out


def reason(pid: str, r: Row, ctx: dict, score: float = 0.0, tag: str = "") -> str:
    """그 거장이 이 종목을 왜 고르는지 — 원칙을 이 종목의 숫자로 풀어 쓴 문장. 지어낸 숫자는 없다."""
    g = r.get
    if pid == "graham":
        disc = (1 - math.sqrt(g("per") * g("pbr") / 22.5)) * 100
        return (f"PER {fx(g('per'))}·PBR {fx(g('pbr'), nd=2)}로 이익과 자산 모두에 비해 값이 쌉니다. "
                f"그레이엄 수(적정가 추정)보다 {fp(disc, 0)} 낮고 부채비율도 {fp(g('debt'), 0)}라, "
                "예상이 빗나가도 손실을 견딜 안전마진이 있다고 봅니다.")
    if pid == "buffett":
        return (f"ROE {fp(g('roe'))}·영업이익률 {fp(g('opm'))}는 경쟁자가 쉽게 따라오지 못하는 해자의 흔적입니다. "
                f"부채비율 {fp(g('debt'), 0)}로 빚에 기대지 않고 벌고, PER {fx(g('per'))}면 "
                "이런 사업을 사기에 지나친 값은 아니라고 봅니다.")
    if pid == "munger":
        return (f"투입한 자본 대비 {fp(g('roe'))}를 버는(ROE) 드문 사업이고 영업이익률도 {fp(g('opm'))}입니다. "
                f"매출까지 {fp(g('rev_g'), 0, True)} 늘고 있어, 평범한 회사를 싸게 사느니 "
                f"이런 위대한 기업을 제값(PER {fx(g('per'))})에 사겠다는 판단입니다.")
    if pid == "lynch":
        peg = g("per") / min(g("eps_g"), 50.0)
        capped = " (성장률은 50%까지만 쳐서 계산)" if g("eps_g") > 50 else ""
        return (f"이익이 {fp(g('eps_g'), 0, True)} 늘었는데 PER은 {fx(g('per'))}에 그쳐 PEG가 {fx(peg, '', 2)}{capped}입니다. "
                f"성장 속도에 비해 주가가 싸다는 뜻이고, 부채비율 {fp(g('debt'), 0)}로 버틸 체력도 있어 "
                "사업을 이해할 수 있다면 담아 볼 성장주로 봅니다.")
    if pid == "fisher":
        rd = " 연구개발이 경쟁력인 업종이라 가점을 줬습니다." if g("sector") in ("Technology", "Healthcare") else ""
        return (f"매출이 {fp(g('rev_g'), 0, True)} 늘면서도 영업이익률 {fp(g('opm'))}·ROE {fp(g('roe'))}를 지킵니다. "
                f"성장과 수익성을 함께 갖춘 회사를 깊이 알고 오래 갖고 가는 후보입니다.{rd}")
    if pid == "klarman":
        cash = "쌓인 현금이 빚보다 많고(순현금)" if g("net_cash") else f"부채비율 {fp(g('debt'), 0)}로 재무가 탄탄하고"
        return (f"PBR {fx(g('pbr'), nd=2)}로 장부상 순자산보다 싸게 거래되며, {cash} 잉여현금흐름 수익률도 "
                f"{fp(g('fcf_y'))}입니다. 최악을 가정해도 잃을 것이 적은, 남들이 외면한 안전마진 종목으로 봅니다.")
    if pid == "marks":
        return (f"52주 고점보다 {fp(-g('off_hi'), 0)} 떨어져 시장의 공포가 가격에 들어갔지만, "
                f"ROE {fp(g('roe'))}·부채비율 {fp(g('debt'), 0)}로 망할 회사는 아닙니다. "
                "모두가 팔 때 한 번 더 생각해 사는 역발상 후보입니다.")
    if pid == "templeton":
        return (f"PER {fx(g('per'))}로 시장 중앙값({fx(ctx.get('median_per'))})보다 훨씬 싸고, 주가도 "
                f"52주 저점에서 {fp(g('off_lo'), 0)}밖에 오르지 않았습니다. 비관이 깊은 곳에서 흑자(ROE "
                f"{fp(g('roe'))})를 내는 회사를 줍는 바겐 헌팅입니다.")
    if pid == "soros":
        tail = (" 다만 PER이 높아 거품을 경계합니다 — 추세가 꺾이면 바로 내립니다." if tag
                else " 추세가 꺾이는 신호가 나오면 바로 내립니다.")
        return (f"52주 동안 {fp(g('chg52'), 0, True)} 오르고 200일선보다 {fp(g('vs200'), 0)} 위에 있어, "
                f"상승이 기대를 키우고 기대가 다시 상승을 부르는 추세가 살아 있습니다.{tail}")
    if pid == "druckenmiller":
        parts = [f"이익 {fp(g('eps_g'), 0, True)}" if ok(g("eps_g")) else "", f"매출 {fp(g('rev_g'), 0, True)}" if ok(g("rev_g")) else ""]
        grow = "·".join(p for p in parts if p)
        return (f"{grow} 성장에 주가도 200일선보다 {fp(g('vs200'), 0)} 위입니다. 실적과 가격이 같은 방향일 때 "
                "크게 거는 집중 투자 후보이고, 틀리면 빨리 접습니다.")
    if pid == "simons":
        return (f"모멘텀·추세·가치·수익성·저변동성 5개 요인을 합친 점수가 {fx(score, '', 2)}로 상위입니다. "
                "회사의 이야기보다 과거 데이터에서 유리했던 특징을 기계적으로 따르는 방식입니다.")
    return ""


# 달리오 배분의 각 몫이 맡는 일, 보글의 시장 전체 — ETF 아래에 붙이는 설명
ROLE_REASON = {
    "주식": "경기가 좋아질 때 수익을 내는 몫입니다.",
    "장기채": "경기가 식고 금리가 내릴 때 버팀목이 됩니다. 주식과 반대로 움직이는 때가 많아 비중이 가장 큽니다.",
    "중기채": "장기채보다 덜 흔들리며 전체 변동을 줄이는 완충입니다.",
    "금": "물가가 뛰거나 화폐 가치가 흔들릴 때를 대비합니다.",
    "원자재": "물가가 오르는 국면에서 강한 몫입니다.",
}
BOGLE_REASON = "시장 전체를 담아 한 종목이 무너져도 흔들리지 않고, 낮은 보수로 시장 수익률을 거의 그대로 가져갑니다."


# ── 투자자별 선별 ────────────────────────────────────────────────────────
def s_graham(rows: list[Row], ctx: dict, n: int = 3) -> list[dict]:
    c = []
    for r in rows:
        per, pbr, debt = r.get("per"), r.get("pbr"), r.get("debt")
        if not ok(per, pbr, debt) or not (0 < per <= 15 and 0 < pbr <= 1.5 and per * pbr <= 22.5 and debt <= 100):
            continue
        disc = (1 - math.sqrt(per * pbr / 22.5)) * 100          # 그레이엄 수 대비 할인율
        c.append((disc, r, [f"PER {fx(per)}", f"PBR {fx(pbr, nd=2)}",
                            f"그레이엄 수보다 {fp(disc, 0)} 쌈", f"부채비율 {fp(debt, 0)}"], ""))
    return _top(c, n, "graham", ctx)


def s_buffett(rows: list[Row], ctx: dict, n: int = 3) -> list[dict]:
    c = []
    for r in rows:
        roe, opm, debt, per = r.get("roe"), r.get("opm"), r.get("debt"), r.get("per")
        if not ok(roe, opm, debt, per) or not (roe >= 15 and opm >= 15 and debt <= 80 and 0 < per <= 25):
            continue
        if ok(r.get("fcf_y")) and r["fcf_y"] <= 0:
            continue
        score = min(roe, 60) + min(opm, 60) * 0.5 - max(0.0, per - 15) * 1.5
        c.append((score, r, [f"ROE {fp(roe)}", f"영업이익률 {fp(opm)}", f"부채비율 {fp(debt, 0)}",
                             f"PER {fx(per)}"], ""))
    return _top(c, n, "buffett", ctx)


def s_munger(rows: list[Row], ctx: dict, n: int = 3) -> list[dict]:
    c = []
    for r in rows:
        roe, opm, debt, rev, per = r.get("roe"), r.get("opm"), r.get("debt"), r.get("rev_g"), r.get("per")
        if not ok(roe, opm, debt, rev, per) or not (roe >= 20 and opm >= 20 and debt <= 60 and rev > 0
                                                    and 0 < per <= 35):
            continue
        c.append((min(roe, 80) + min(opm, 80), r, [f"ROE {fp(roe)}", f"영업이익률 {fp(opm)}",
                                                    f"매출성장 {fp(rev, sign=True)}", f"PER {fx(per)}"], ""))
    return _top(c, n, "munger", ctx)


def s_lynch(rows: list[Row], ctx: dict, n: int = 3) -> list[dict]:
    c = []
    for r in rows:
        per, g, debt = r.get("per"), r.get("eps_g"), r.get("debt")
        # 린치의 '고성장주'는 연 20~25% 안팎으로 꾸준히 크는 회사다. 수백 % 급증은 회복주·경기주라 따로 본다.
        if not ok(per, g, debt) or not (10 <= g <= 100 and 0 < per <= 30 and debt <= 100):
            continue
        peg = per / min(g, 50.0)          # 한 분기 급증(수백 %)이 PEG 를 왜곡하지 않게 성장률은 50% 로 묶는다
        if peg > 1.0:
            continue
        c.append((-peg, r, [f"PEG {fx(peg, '', 2)}", f"PER {fx(per)}", f"이익성장 {fp(g, 0, True)}",
                            f"부채비율 {fp(debt, 0)}"], ""))
    return _top(c, n, "lynch", ctx)


def s_fisher(rows: list[Row], ctx: dict, n: int = 3) -> list[dict]:
    c = []
    for r in rows:
        rev, opm, roe = r.get("rev_g"), r.get("opm"), r.get("roe")
        if not ok(rev, opm, roe) or not (rev >= 15 and opm >= 15 and roe >= 12):
            continue
        bonus = 10.0 if r.get("sector") in ("Technology", "Healthcare") else 0.0
        c.append((min(rev, 60) + min(opm, 60) + bonus, r,
                  [f"매출성장 {fp(rev, 0, True)}", f"영업이익률 {fp(opm)}", f"ROE {fp(roe)}"], ""))
    return _top(c, n, "fisher", ctx)


def s_klarman(rows: list[Row], ctx: dict, n: int = 3) -> list[dict]:
    c = []
    for r in rows:
        pbr, debt, fcf = r.get("pbr"), r.get("debt"), r.get("fcf_y")
        if not ok(pbr, debt) or not (0 < pbr <= 1.0):
            continue
        if not (r.get("net_cash") or debt <= 50):
            continue
        if not ok(fcf) or fcf <= 0:
            continue
        ev = r.get("ev_ebitda")
        if ok(ev) and ev > 8:
            continue
        cash = "순현금" if r.get("net_cash") else f"부채비율 {fp(debt, 0)}"
        c.append(((1 - pbr) * 100 + min(fcf, 30), r,
                  [f"PBR {fx(pbr, nd=2)}", f"FCF 수익률 {fp(fcf)}", cash,
                   f"EV/EBITDA {fx(ev)}" if ok(ev) else ""], ""))
    return _top(c, n, "klarman", ctx)


def s_marks(rows: list[Row], ctx: dict, n: int = 3) -> list[dict]:
    c = []
    for r in rows:
        off, debt, roe = r.get("off_hi"), r.get("debt"), r.get("roe")
        if not ok(off, debt, roe) or not (off <= -25 and debt <= 100 and roe >= 5):
            continue
        if ok(r.get("fcf_y")) and r["fcf_y"] <= 0:
            continue
        c.append((-off + min(roe, 40) * 0.5, r, [f"52주 고점 대비 {fp(off, 0, True)}", f"ROE {fp(roe)}",
                                                 f"부채비율 {fp(debt, 0)}"], ""))
    return _top(c, n, "marks", ctx)


def s_templeton(rows: list[Row], ctx: dict, n: int = 3) -> list[dict]:
    med = ctx.get("median_per")
    if not med:
        return []
    c = []
    for r in rows:
        per, lo, roe = r.get("per"), r.get("off_lo"), r.get("roe")
        if not ok(per, lo, roe) or not (0 < per <= med * 0.6 and lo <= 20 and roe > 0):
            continue
        c.append(((1 - per / med) * 100 + (20 - lo), r,
                  [f"PER {fx(per)} (시장 중앙값 {fx(med)})", f"52주 저점 대비 {fp(lo, 0, True)}",
                   f"ROE {fp(roe)}"], ""))
    return _top(c, n, "templeton", ctx)


def s_soros(rows: list[Row], ctx: dict, n: int = 3) -> list[dict]:
    c = []
    for r in rows:
        ch, v50, v200, off = r.get("chg52"), r.get("vs50"), r.get("vs200"), r.get("off_hi")
        if not ok(ch, v50, v200, off) or not (ch >= 30 and v50 > 0 and v200 > 0 and off >= -10):
            continue
        tag = "거품 경계" if ok(r.get("per")) and r["per"] > 60 else ""
        c.append((min(ch, 300) + v200, r, [f"52주 {fp(ch, 0, True)}", f"200일선 대비 {fp(v200, 0, True)}",
                                           f"고점 대비 {fp(off, 0, True)}"], tag))
    return _top(c, n, "soros", ctx)


def s_druckenmiller(rows: list[Row], ctx: dict, n: int = 2) -> list[dict]:
    c = []
    for r in rows:
        eg, rg, v200, ch = r.get("eps_g"), r.get("rev_g"), r.get("vs200"), r.get("chg52")
        if not ok(v200, ch) or not (v200 > 0 and ch > 0):
            continue
        if not ((ok(eg) and eg >= 20) or (ok(rg) and rg >= 20)):
            continue
        score = min(eg or 0, 100) + min(rg or 0, 100) + min(v200, 50)
        c.append((score, r, [f"이익성장 {fp(eg, 0, True)}" if ok(eg) else "",
                             f"매출성장 {fp(rg, 0, True)}" if ok(rg) else "",
                             f"200일선 대비 {fp(v200, 0, True)}"], "집중"))
    return _top(c, n, "druckenmiller", ctx)


def _z(vals: list[float]) -> tuple[float, float]:
    if len(vals) < 3:
        return 0.0, 1.0
    return statistics.fmean(vals), (statistics.pstdev(vals) or 1.0)


def s_simons(rows: list[Row], ctx: dict, n: int = 3) -> list[dict]:
    factors = {
        "mom": lambda r: r.get("chg52"),
        "trend": lambda r: r.get("vs200"),
        "value": lambda r: (100.0 / r["per"]) if ok(r.get("per")) and r["per"] > 0 else None,
        "quality": lambda r: r.get("roe"),
        "lowvol": lambda r: -r["beta"] if ok(r.get("beta")) else None,
    }
    stats = {}
    for k, f in factors.items():
        vals = [min(max(v, -300), 300) for v in (f(r) for r in rows) if ok(v)]
        stats[k] = _z(vals)
    c = []
    for r in rows:
        zs = []
        for k, f in factors.items():
            v = f(r)
            if ok(v):
                mu, sd = stats[k]
                zs.append((min(max(v, -300), 300) - mu) / sd)
        if len(zs) < 4:
            continue
        score = statistics.fmean(zs)
        c.append((score, r, [f"합산 점수 {fx(score, '', 2)}", f"52주 {fp(r.get('chg52'), 0, True)}",
                             f"ROE {fp(r.get('roe'))}", f"PER {fx(r.get('per'))}"], ""))
    return _top(c, n, "simons", ctx)


SCREENS: dict[str, Callable[..., list[dict]]] = {
    "graham": s_graham, "buffett": s_buffett, "munger": s_munger, "lynch": s_lynch, "fisher": s_fisher,
    "klarman": s_klarman, "marks": s_marks, "templeton": s_templeton, "soros": s_soros,
    "druckenmiller": s_druckenmiller, "simons": s_simons,
}


def market_ctx(rows: list[Row]) -> dict[str, Any]:
    pers = [r["per"] for r in rows if ok(r.get("per")) and 0 < r["per"] < 200]
    pbrs = [r["pbr"] for r in rows if ok(r.get("pbr")) and 0 < r["pbr"] < 50]
    roes = [r["roe"] for r in rows if ok(r.get("roe"))]
    return {"median_per": round(statistics.median(pers), 1) if pers else None,
            "median_pbr": round(statistics.median(pbrs), 2) if pbrs else None,
            "median_roe": round(statistics.median(roes), 1) if roes else None,
            "count": len(rows)}


def run_screens(rows: list[Row]) -> tuple[dict[str, list[dict]], dict[str, Any]]:
    """한 시장의 종목들 → {투자자 id: 픽 목록}, 시장 요약. 달리오·보글은 ETF 라 여기서 빠진다."""
    ctx = market_ctx(rows)
    return {pid: fn(rows, ctx) for pid, fn in SCREENS.items()}, ctx
