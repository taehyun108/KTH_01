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
     "voice": "원칙을 강조하는 노교수 말투(~하게나, ~일세)",
     "origin": "1929년 대폭락부터 1932년까지 그가 굴리던 계좌는 약 70%를 잃었습니다. 그 뒤 '다시는 크게 잃지 않겠다'며 가치보다 가격이 한참 쌀 때만 사는 안전마진 원칙을 세웠고, 1934년 『증권분석』에 정리했습니다."},
    {"id": "buffett", "name": "워런 버핏", "short": "버핏", "mark": "버", "camp": "value",
     "life": "1930년생", "known": "버크셔 해서웨이 · 오마하의 현인",
     "creed": "훌륭한 기업을 적정한 가격에 사서 오래 갖고 갑니다. 경쟁자가 넘보기 어려운 해자와 "
              "높은 자본수익률이 핵심이죠.",
     "looks": ["ROE 15% 이상", "영업이익률 15% 이상", "부채비율 80% 이하", "PER 25배 이하"],
     "voice": "유머러스하고 느긋한 할아버지(~라네, 허허)",
     "origin": "그레이엄의 제자로, 처음엔 '한 모금 남은 담배꽁초'처럼 아주 싸지만 질 낮은 회사를 샀습니다. 1972년 멍거의 권유로 장부가치의 약 세 배를 주고 산 시즈캔디가 해마다 돈을 벌어다 주는 것을 보고, '훌륭한 회사를 적정한 값에' 사는 쪽으로 바뀌었습니다."},
    {"id": "munger", "name": "찰리 멍거", "short": "멍거", "mark": "멍", "camp": "value",
     "life": "1924–2023", "known": "버크셔 해서웨이 부회장",
     "creed": "평범한 기업을 싸게 사느니 위대한 기업을 제값에 사겠습니다. 그리고 늘 뒤집어 "
              "생각합니다 — 어떻게 하면 망하는지부터.",
     "looks": ["ROE 20% 이상", "영업이익률 20% 이상", "부채비율 60% 이하", "매출 성장"],
     "voice": "짧고 직설적인 독설가(~야. 그건 어리석은 짓이지)",
     "origin": "변호사 출신으로 법·심리학·물리학 같은 여러 학문의 '생각 틀'로 세상을 봤습니다. 수학자 야코비의 '거꾸로 뒤집어 생각하라'는 말을 좋아해 성공 비결보다 실패하는 길을 먼저 피했고, 버핏에게 '싼 회사보다 좋은 회사'를 설득했습니다."},
    {"id": "lynch", "name": "피터 린치", "short": "린치", "mark": "린", "camp": "growth",
     "life": "1944년생", "known": "피델리티 마젤란 펀드",
     "creed": "아는 회사에 투자하세요. 이익이 꾸준히 크는데 주가는 그 성장률보다 싼 회사, "
              "곧 PEG 1 이하가 큰 수익의 씨앗입니다.",
     "looks": ["PEG 1 이하", "이익성장 10~100%", "PER 30배 이하", "부채비율 100% 이하"],
     "voice": "친근한 동네 형 같은 말투(~거든요!, ~잖아요)",
     "origin": "어린 시절 골프장 캐디로 일하며 손님이던 기업인들의 주식 이야기를 듣고 투자에 빠졌습니다. 마젤란 펀드를 맡은 뒤에는 아내가 사 온 스타킹처럼 일상에서 먼저 눈에 띈 회사로 큰 수익을 내며 '아는 것에 투자하라'를 신념으로 삼았습니다."},
    {"id": "fisher", "name": "필립 피셔", "short": "피셔", "mark": "피", "camp": "growth",
     "life": "1907–2004", "known": "『위대한 기업에 투자하라』",
     "creed": "탁월한 성장 기업 몇 곳을 깊이 알고 아주 오래 보유합니다. 매출이 계속 크고 "
              "이익률이 좋아지며, 연구개발로 내일을 준비하는 회사죠.",
     "looks": ["매출성장 15% 이상", "영업이익률 15% 이상", "ROE 12% 이상"],
     "voice": "차분하고 신중한 학자(~지요)",
     "origin": "스탠퍼드 경영대학원 시절 교수를 따라 매주 회사를 직접 방문하며 사업을 보는 눈을 길렀고, 대공황 한가운데인 1931년 자기 투자회사를 열었습니다. 고객·경쟁사에게 직접 묻는 '소문 수집' 방식으로 탁월한 회사를 골랐고, 1955년에 산 모토로라를 평생 들고 갔습니다."},
    {"id": "klarman", "name": "세스 클라만", "short": "클라만", "mark": "클", "camp": "value",
     "life": "1957년생", "known": "바우포스트 그룹 · 『안전마진』",
     "creed": "안전마진이 전부입니다. 남들이 외면한 자산을 내재가치보다 한참 싸게 사고, "
              "기회가 없을 땐 현금을 들고 기다립니다.",
     "looks": ["PBR 1배 이하", "순현금 또는 부채비율 50% 이하", "잉여현금흐름 플러스"],
     "voice": "조용하고 신중한 말투(~입니다만)",
     "origin": "대학을 마친 뒤 맥스 하이네·마이클 프라이스 밑에서 남들이 외면한 부실·특수 상황 주식을 싸게 사는 법을 배웠고, 하버드 MBA를 마친 1982년 바우포스트를 세웠습니다. 수익보다 '잃지 않기'를 먼저 두는 생각을 1991년 『안전마진』에 담았고, 살 게 없으면 현금을 많이 들고 기다리는 것으로 유명합니다."},
    {"id": "marks", "name": "하워드 막스", "short": "막스", "mark": "막", "camp": "value",
     "life": "1946년생", "known": "오크트리 캐피털 · 투자 메모",
     "creed": "지금 사이클의 어디쯤인지부터 봅니다. 남들이 두려워 팔 때, 망하지 않을 회사를 "
              "골라 위험을 통제하며 삽니다 — 한 번 더 생각하는 2차적 사고로요.",
     "looks": ["52주 고점 대비 25% 이상 하락", "부채비율 100% 이하", "ROE 5% 이상"],
     "voice": "메모를 읽듯 조곤조곤(2차적으로 생각해 보면~)",
     "origin": "1969년 첫 직장(시티은행)에서 '무조건 오른다'던 미국 최고 우량주들(니프티 피프티)이 몇 년 만에 폭락하는 것을 지켜봤습니다. 좋은 회사도 비싸게 사면 나쁜 투자라는 걸 배웠고, 남들이 꺼리던 하이일드 채권을 개척해 1995년 오크트리를 세웠습니다. 시장의 '온도'를 읽는 그의 메모는 버핏이 가장 먼저 열어 본다고 했을 만큼 유명합니다."},
    {"id": "templeton", "name": "존 템플턴", "short": "템플턴", "mark": "템", "camp": "value",
     "life": "1912–2008", "known": "템플턴 그로스 펀드 · 글로벌 투자",
     "creed": "비관이 극에 달했을 때가 가장 좋은 매수 시점입니다. 전 세계에서 가장 싸고 "
              "가장 외면받는 곳을 찾습니다.",
     "looks": ["PER이 시장 중앙값의 60% 이하", "52주 저점 대비 20% 이내", "흑자"],
     "voice": "온화하고 낙관적인 신사(~지요, 허허)",
     "origin": "1939년 2차 세계대전이 터져 모두가 겁먹었을 때, 1만 달러를 빌려 1달러도 안 되던 104개 회사 주식을 100주씩 샀습니다. 몇 년 뒤 큰돈을 벌며 '비관이 극에 달할 때가 최고의 매수 시점'이라는 원칙을 굳혔고, 남들이 안 보던 일본 같은 해외 시장에도 일찍 투자했습니다."},
    {"id": "dalio", "name": "레이 달리오", "short": "달리오", "mark": "달", "camp": "macro",
     "life": "1949년생", "known": "브리지워터 · 올웨더",
     "creed": "미래는 아무도 모릅니다. 성장과 물가가 어느 쪽으로 가도 버티도록 주식·채권·금·"
              "원자재에 위험을 나눠 담습니다.",
     "looks": ["주식 30 · 장기채 40 · 중기채 15 · 금 7.5 · 원자재 7.5"],
     "voice": "원칙을 차근차근 말하는 사람(원칙대로라면~)",
     "origin": "1982년 미국 경제가 공황에 빠진다고 공개적으로 장담했다가 크게 틀렸습니다. 회사가 거의 망해 직원을 내보내고 아버지에게 4천 달러를 빌려야 했죠. 그때 '나는 틀릴 수 있다'를 뼈저리게 배워, 어떤 경제 날씨에도 버티도록 자산을 나눠 담는 올웨더 방식을 만들었습니다."},
    {"id": "soros", "name": "조지 소로스", "short": "소로스", "mark": "소", "camp": "macro",
     "life": "1930년생", "known": "퀀텀 펀드 · 재귀성 이론",
     "creed": "시장은 늘 틀리고, 그 틀림이 다시 현실을 바꿉니다. 추세가 스스로를 강화할 때 "
              "올라타고, 깨질 때 재빨리 내립니다.",
     "looks": ["52주 수익률 30% 이상", "주가가 50일선·200일선 위", "52주 고점 대비 10% 이내"],
     "voice": "철학적이고 약간 냉소적(시장은 늘 틀리지~)",
     "origin": "1944년 열세 살 무렵 나치가 점령한 부다페스트에서 신분을 숨기고 살아남으며 세상이 생각보다 훨씬 불안정하다는 것을 배웠습니다. 런던정경대에서 철학자 칼 포퍼에게 '사람은 늘 틀릴 수 있다'는 생각을 익혀, '사람들의 믿음이 가격을 움직이고 가격이 다시 현실을 바꾼다'는 재귀성 이론을 세웠고, 1992년 영국 파운드화 하락에 크게 걸어 유명해졌습니다."},
    {"id": "druckenmiller", "name": "스탠리 드러켄밀러", "short": "드러켄밀러", "mark": "드",
     "camp": "macro", "life": "1953년생", "known": "듀케인 캐피털",
     "creed": "유동성과 이익의 흐름을 보고, 확신이 서면 크게 겁니다. 틀렸다 싶으면 미련 없이 접고요.",
     "looks": ["이익 또는 매출 성장 20% 이상", "주가가 200일선 위", "52주 상승"],
     "voice": "단호하고 공격적(크게 가야죠!)",
     "origin": "은행 애널리스트로 시작해 1981년 듀케인을 세웠고, 1992년 소로스와 함께 파운드화 베팅을 이끌었습니다. 기업 실적보다 중앙은행이 푸는 돈(유동성)이 시장 전체를 움직인다는 것을 경험으로 배웠고, 2000년 닷컴 꼭대기에서 기술주를 샀다가 6주 만에 30억 달러를 잃은 뒤 '확신이 서면 크게, 틀리면 빨리'를 더 굳게 지켰습니다."},
    {"id": "simons", "name": "짐 사이먼스", "short": "사이먼스", "mark": "사", "camp": "quant",
     "life": "1938–2024", "known": "르네상스 테크놀로지",
     "creed": "이야기는 필요 없습니다. 데이터에서 찾은 작은 우위를 수없이, 기계적으로 쌓을 뿐이죠.",
     "looks": ["모멘텀·추세·가치·수익성·저변동성 5개 요인 합산"],
     "voice": "숫자로만 말하는 수학자(데이터상으로는~)",
     "origin": "세계적인 수학자이자 냉전 시절 국방 연구소에서 암호를 풀던 사람이었습니다. 암호 속 숨은 패턴을 찾듯 시장 가격에도 반복되는 패턴이 있다고 보고 1982년 르네상스를 세웠고, 사람의 감 대신 수학자·과학자들이 만든 모델로만 매매해 가장 성공한 펀드로 꼽히는 메달리온을 키웠습니다."},
    {"id": "bogle", "name": "존 보글", "short": "보글", "mark": "보", "camp": "quant",
     "life": "1929–2019", "known": "뱅가드 창업자 · 인덱스 펀드",
     "creed": "건초더미에서 바늘을 찾지 말고 건초더미를 통째로 사세요. 비용이 수익을 갉아먹습니다.",
     "looks": ["시장 전체를 담는 저비용 ETF", "오래 보유"],
     "voice": "소탈하지만 고집 있는 할아버지(그냥 시장 전체를 사세요)",
     "origin": "1951년 대학 졸업 논문에서 '대부분의 펀드는 시장 평균을 이기지 못한다'는 것을 확인했습니다. 1974년 다니던 회사에서 합병 실패로 해고된 뒤 뱅가드를 세웠고, 1975년 시장 전체를 그대로 따라가는 첫 인덱스 펀드를 만들었습니다. '보글의 바보짓'이라는 조롱을 받았지만 낮은 비용이 결국 이긴다는 믿음을 지켰습니다."},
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
# 이 사이트 리포트에서 테마를 찾는 패턴 — 제목·요약에 나오면 '그 테마를 다룬 리포트'로 링크한다.
# 2026-12-08: 낱말 하나('금'·'은행'·'조선'·'게임')로 세다 '금리'·'한국은행'·'조선통신사'·'파워 게임'이
# 테마 리포트로 잡혔다 — 출처로 보여 주려면 정확해야 해서 테마마다 구체적인 표현으로 바꿨다.
THEME_PATTERNS: dict[str, str] = {
    "2차전지": r"2차전지|이차전지|배터리|양극재|음극재|전해질|분리막|리튬",
    "반도체": r"반도체|메모리|HBM|D램|디램|낸드|파운드리",
    "AI 전력기기": r"전력기기|변압기|전력망|전선주|전선|송전|배전",
    "조선": r"조선(?:업|주|사|소|업계|·)|·조선|선박|LNG선|해양플랜트",
    "방산": r"방산|방위산업|무기 수출",
    "원자력": r"원자력|원전|SMR|소형모듈원자로",
    "바이오": r"바이오|제약|신약|임상",
    "로봇": r"로봇|휴머노이드",
    "은행": r"은행주|시중은행|은행권|KB금융|신한지주|하나금융|우리금융|은행 실적",
    "증권": r"증권주|증권업|증권사 실적|키움증권|미래에셋증권|NH투자증권|삼성증권|한국투자증권",
    "자동차": r"자동차|완성차|현대차|기아|전기차",
    "건설": r"건설주|건설사|건설업|현대건설|GS건설|대우건설|DL이앤씨|부동산 ?PF",
    "철강": r"철강|포스코|POSCO|제철",
    "화장품": r"화장품|K-?뷰티|뷰티",
    "게임": r"게임주|게임사|게임 ?업계|넥슨|엔씨소프트|크래프톤|넷마블|신작 게임",
    "반도체·US": r"반도체|메모리|HBM|엔비디아|AMD|브로드컴|마이크론|TSMC",
    "소프트웨어": r"소프트웨어|SaaS|클라우드|마이크로소프트|오라클|세일즈포스",
    "AI·로봇": r"로봇|휴머노이드|자율주행|피지컬 ?AI",
    "2차전지·리튬": r"리튬|배터리|2차전지|이차전지",
    "청정에너지": r"태양광|풍력|청정에너지|재생에너지|신재생",
    "우라늄·원자력": r"우라늄|원전|원자력|SMR",
    "방산·항공": r"방산|방위산업|항공우주|보잉|록히드",
    "금융": r"금융주|은행주|월가 은행|JP모건|골드만삭스|뱅크오브아메리카|씨티그룹",
    "에너지": r"유가|원유|석유|정유|셰일|OPEC",
    "헬스케어": r"헬스케어|의료기기|제약|건강보험|비만 ?치료제",
    "경기소비재": r"소비재|소매판매|리테일|소비 심리|아마존|테슬라",
    "필수소비재": r"필수소비재|식품|음료|월마트|코스트코|생필품",
    "산업재": r"산업재|중장비|캐터필러|제조업 경기|ISM 제조업",
    "유틸리티": r"유틸리티|전력 ?회사|전기요금|발전소",
    "인프라": r"인프라 법안|(?<!AI )인프라 투자|인프라주|교량|도로 건설|사회기반시설",
    "금": r"금값|금 ?가격|금 ?시세|국제 금|금 ?현물|금현물|골드|금 ETF",
}
# 미국 테마 이름이 한국 테마와 같으면(반도체·바이오) 미국 쪽 패턴을 따로 둔다
US_PATTERN_KEY = {"반도체": "반도체·US"}
# 테마 뉴스 검색어(리포트가 없을 때 '뉴스 검색' 링크) — 한국은 '테마 주가', 미국은 ETF 이름
THEME_QUERY = {"AI 전력기기": "전력기기 주가", "2차전지": "2차전지 주가", "조선": "조선주", "은행": "은행주",
               "증권": "증권주", "건설": "건설주", "게임": "게임주", "로봇": "로봇주"}


# ── 표기 ────────────────────────────────────────────────────────────────
def fx(v: float | None, unit: str = "배", nd: int = 1) -> str:
    return "—" if v is None else f"{v:,.{nd}f}{unit}"


def fp(v: float | None, nd: int = 1, sign: bool = False) -> str:
    if v is None:
        return "—"
    return f"{v:+,.{nd}f}%" if sign else f"{v:,.{nd}f}%"


def ok(*vals: Any) -> bool:
    return all(v is not None and not (isinstance(v, float) and math.isnan(v)) for v in vals)


def peg(r: Row) -> float | None:
    """PEG = PER ÷ 이익성장률. 성장률은 50% 로 묶는다 — 한 분기 급증이 값을 왜곡하지 않게(린치 선별과 같은 식).
    적자·역성장이면 계산하지 않는다."""
    per, g = r.get("per"), r.get("eps_g")
    if not ok(per, g) or per <= 0 or g <= 0:
        return None
    return per / min(g, 50.0)


# 종목마다 같은 칸을 모두 보여 준다(2026-12-08 사용자 요청 — '어떤 건 PBR, 어떤 건 PEG' 가 아니라 전부).
# (키, 이름, 표기) — 표기: x=배, x2=배(소수 둘째), r=비율(소수 둘째), p=%, ps=부호 붙은 %, p0=정수 %
METRICS: list[tuple[str, str, str]] = [
    ("per", "PER", "x"), ("pbr", "PBR", "x2"), ("peg", "PEG", "r"), ("roe", "ROE", "p"),
    ("debt", "부채비율", "p0"), ("opm", "영업이익률", "p"), ("rev_g", "매출성장", "ps0"), ("eps_g", "이익성장", "ps0"),
    ("div", "배당수익률", "p"), ("fcf_y", "FCF 수익률", "p"), ("chg52", "52주 수익률", "ps0"),
    ("off_hi", "고점 대비", "ps0"), ("off_lo", "저점 대비", "ps0"), ("vs200", "200일선 대비", "ps0"),
]
# 거장이 실제로 보는 칸 — 카드에서 굵게 표시한다
KEY_METRICS: dict[str, set[str]] = {
    "graham": {"per", "pbr", "debt"}, "buffett": {"roe", "opm", "debt", "per"},
    "munger": {"roe", "opm", "debt", "rev_g", "per"}, "lynch": {"peg", "eps_g", "per", "debt"},
    "fisher": {"rev_g", "opm", "roe"}, "klarman": {"pbr", "fcf_y", "debt"},
    "marks": {"off_hi", "debt", "roe"}, "templeton": {"per", "off_lo", "roe"},
    "soros": {"chg52", "vs200", "off_hi"}, "druckenmiller": {"eps_g", "rev_g", "vs200"},
    "simons": {"chg52", "vs200", "per", "roe"},
}


def metric_text(v: float | None, kind: str) -> str:
    if not ok(v):
        return "—"
    if kind == "x":
        return fx(v)
    if kind == "x2":
        return fx(v, nd=2)
    if kind == "r":
        return f"{v:.2f}"
    if kind == "p0":
        return fp(v, 0)
    if kind == "ps0":
        return fp(v, 0, True)
    return fp(v)


def price_text(price: float | None, mkt: str) -> str:
    if not ok(price):
        return "—"
    return f"{price:,.0f}원" if mkt == "KR" else f"${price:,.2f}"


def graham_number(r: Row) -> float | None:
    """그레이엄 수 = √(22.5 × 주당순이익 × 주당순자산) = 주가 × √(22.5 ÷ (PER × PBR)).
    22.5 = PER 15배 × PBR 1.5배 — 그레이엄이 방어적 투자자에게 '이 이상은 주지 말라'고 한 두 상한의 곱."""
    per, pbr, price = r.get("per"), r.get("pbr"), r.get("price")
    if not ok(per, pbr, price) or per <= 0 or pbr <= 0 or price <= 0:
        return None
    return price * math.sqrt(22.5 / (per * pbr))


GRAHAM_NUMBER_ELI5 = ("그레이엄 수 = √(22.5 × 주당순이익 × 주당순자산). 그레이엄은 '이익의 15배(PER 15)'와 '회사 재산의 "
                      "1.5배(PBR 1.5)'를 넘는 값은 주지 말라고 했고, 15 × 1.5 = 22.5 가 여기서 나옵니다. 쉽게 말해 '이 가격까지는 "
                      "줘도 된다'는 상한선 — 지금 주가가 이보다 낮을수록 예상이 빗나가도 덜 잃는 안전마진이 큽니다.")


# 투자 방식을 뜻하는 작은 배지(얼굴 옆) — (그림, 뜻). 2026-12-08 캐리커처를 실물 사진으로 바꾸며 여기로 옮겼다
PROPS: dict[str, tuple[str, str]] = {
    "graham": ("📘", "『증권분석』"), "buffett": ("📰", "신문 읽기"), "munger": ("🔄", "뒤집어 생각하기"),
    "lynch": ("🛒", "아는 것에 투자"), "fisher": ("🔍", "소문 수집"), "klarman": ("🛡", "안전마진"),
    "marks": ("📝", "투자 메모"), "templeton": ("🌍", "세계 바겐 헌팅"), "dalio": ("☂️", "올웨더"),
    "soros": ("🌊", "추세의 파도"), "druckenmiller": ("🚀", "크게 건다"), "simons": ("∑", "수학 모델"),
    "bogle": ("🌾", "건초더미째"),
}


# 야후 업종이 반도체가 아닌 반도체 회사 — 삼성전자는 야후에서 'Consumer Electronics' 지만 이익의 큰 몫이 메모리다
# (2026-12-08: 기술 칸의 삼성전자에 '반도체 고평가·통상 부담' 메모가 빠졌다)
SEMIS_BY_NAME = ("삼성전자",)


def is_semis(r: Row) -> bool:
    """반도체 업종인가 — 야후 업종(Semiconductors·Semiconductor Equipment…) 또는 이름 목록."""
    return "Semiconductor" in str(r.get("industry") or "") or str(r.get("name") or "") in SEMIS_BY_NAME


def metrics_of(r: Row) -> dict[str, Any]:
    m = {k: (round(r[k], 4) if ok(r.get(k)) else None) for k, _, _ in METRICS if k != "peg"}
    p = peg(r)
    m["peg"] = round(p, 4) if p is not None else None
    m["price"] = r.get("price")
    gn = graham_number(r)
    m["gnum"] = round(gn, 2) if gn is not None else None
    m["px_date"] = r.get("px_date")
    m["px_hm"], m["px_live"] = r.get("px_hm"), bool(r.get("px_live"))
    m["mkt"] = r.get("mkt")
    return m


def _pick(r: Row, score: float, why: list[str], tag: str = "", reason: str = "", sell_text: str = "") -> dict[str, Any]:
    return {"t": r["t"], "code": r.get("code", r["t"]), "name": r["name"], "score": round(score, 3),
            "why": [w for w in why if w], "tag": tag, "reason": reason, "sell": sell_text, "m": metrics_of(r)}


def _top(cands: list[tuple], n: int, pid: str = "", ctx: dict | None = None) -> list[dict[str, Any]]:
    """점수 순 상위 n. pid 를 주면 그 거장의 말로 '왜 골랐나' 한두 문장을 붙인다(숫자는 지표 그대로)."""
    cands.sort(key=lambda x: x[0], reverse=True)
    out, seen = [], set()
    for score, r, why, tag in cands:
        if r["t"] in seen:
            continue
        seen.add(r["t"])
        out.append(_pick(r, score, why, tag, reason(pid, r, ctx or {}, score, tag) if pid else "",
                         sell(pid, r, ctx or {}, tag) if pid else ""))
        if len(out) >= n:
            break
    return out


def _years(per: float) -> str:
    n = max(1, round(per))
    return f"약 {n}년"


def _won(opm: float) -> str:
    return f"{opm * 100:,.0f}원"


def reason(pid: str, r: Row, ctx: dict, score: float = 0.0, tag: str = "") -> str:
    """왜 사나 — 그 거장의 원칙을 누구나 알아듣는 말로, 이 종목의 숫자를 곁들여 푼다(지어낸 숫자 없음).
    2026-12-08: 지표 위주 문장을 비유·쉬운 말로 바꿨다(사용자 요청 — '누구라도 이해하기 쉽게')."""
    g = r.get
    if pid == "graham":
        disc = (1 - math.sqrt(g("per") * g("pbr") / 22.5)) * 100
        pbr = g("pbr")
        book = (f"1만 원어치 재산을 {pbr * 10000:,.0f}원에 사는 셈입니다(PBR {fx(pbr, nd=2)})" if pbr < 1
                else f"회사 재산과 비슷한 값입니다(PBR {fx(pbr, nd=2)})")
        return (f"좋은 물건을 떨이 값에 사는 방식입니다. 지금 이익이 그대로면 {_years(g('per'))} 벌어 본전인 값"
                f"(PER {fx(g('per'))})이고, 회사가 가진 재산과 비교하면 {book}. 적정가 추정치(그레이엄 수)보다 "
                f"{fp(disc, 0)} 싸서, 예상이 조금 빗나가도 크게 잃지 않는다는 계산입니다.")
    if pid == "buffett":
        return (f"늘 손님이 줄 서는 맛집을 통째로 사는 느낌입니다. 주인 돈 100원으로 1년에 {g('roe'):.0f}원을 벌고"
                f"(ROE {fp(g('roe'))}), 1만 원어치 팔면 {_won(g('opm'))}이 남습니다(영업이익률 {fp(g('opm'))}). "
                f"빚은 내 돈의 {g('debt'):.0f}% 수준이라 흔들림이 적고, 값도 이익의 {fx(g('per'))}(PER)라 과하지 않습니다.")
    if pid == "munger":
        return (f"'아주 좋은 회사'를 '적당한 값'에 사는 방식입니다. 주인 돈 100원으로 1년에 {g('roe'):.0f}원을 벌고"
                f"(ROE {fp(g('roe'))}), 매출도 1년 새 {fp(g('rev_g'), 0)} 늘었습니다. 값은 이익의 {fx(g('per'))}(PER)로 "
                "싸지 않을 수 있지만, 이런 회사는 시간이 흐를수록 가치가 불어납니다.")
    if pid == "lynch":
        peg = g("per") / min(g("eps_g"), 50.0)
        capped = ", 성장률은 50%까지만 쳐서 계산" if g("eps_g") > 50 else ""
        return (f"빨리 크는 가게를 아직 덜 오른 값에 사는 방식입니다. 이익이 1년 새 {fp(g('eps_g'), 0)} 늘었는데 주가는 "
                f"이익의 {fx(g('per'))}(PER)에 머물러, 성장 속도에 비해 쌉니다(PEG {fx(peg, '', 2)} — 1보다 작을수록 쌈"
                f"{capped}). 무엇을 팔아 돈을 버는지 내가 설명할 수 있다면 담아 볼 만합니다.")
    if pid == "fisher":
        rd = (" 기술·헬스케어처럼 연구개발이 경쟁력인 업종이라 더 눈여겨봅니다."
              if g("sector") in ("Technology", "Healthcare") else "")
        return (f"쑥쑥 크는 나무를 심고 오래 기다리는 방식입니다. 매출이 1년 새 {fp(g('rev_g'), 0)} 늘었는데도 "
                f"1만 원어치 팔면 {_won(g('opm'))}이 남을 만큼 장사가 잘되고(영업이익률 {fp(g('opm'))}), "
                f"주인 돈 100원으로 1년에 {g('roe'):.0f}원을 법니다(ROE).{rd}")
    if pid == "klarman":
        cash = "쌓아 둔 현금이 빚보다 많고," if g("net_cash") else f"빚은 내 돈의 {g('debt'):.0f}% 수준이고,"
        wallet = (f"1만 원이 든 지갑을 {g('pbr') * 10000:,.0f}원에 사는 셈입니다" if g("pbr") < 1
                  else "지갑 속 돈과 거의 같은 값에 사는 셈입니다")
        return (f"{wallet}(PBR {fx(g('pbr'), nd=2)} — 회사 순재산 대비 주가). "
                f"{cash} 실제로 통장에 남는 돈도 회사 값의 {fp(g('fcf_y'))}나 돼서(잉여현금흐름 수익률), "
                "일이 꼬여도 잃을 게 적은 '안전마진' 종목입니다.")
    if pid == "marks":
        return (f"모두가 겁먹고 던진 물건을 줍는 방식입니다. 1년 중 가장 비쌀 때보다 {fp(-g('off_hi'), 0)} 싸졌지만, "
                f"주인 돈 100원으로 1년에 {g('roe'):.0f}원을 버는 회사이고 빚도 감당할 만합니다(부채비율 {fp(g('debt'), 0)}). "
                "'다들 싫어하지만 망하지는 않을 회사'가 막스가 찾는 곳입니다.")
    if pid == "templeton":
        return (f"세계에서 가장 비관적인 곳에서 바겐세일을 찾는 방식입니다. 주가가 이익의 {fx(g('per'))}(PER)로 시장 보통 "
                f"수준({fx(ctx.get('median_per'))})보다 훨씬 싸고, 1년 중 가장 쌀 때보다 {fp(g('off_lo'), 0)} 오르는 데 "
                f"그쳤습니다. 그래도 꾸준히 이익을 내고 있어(ROE {fp(g('roe'))}) 비관이 지나치다고 봅니다.")
    if pid == "soros":
        return (f"달리는 열차에 올라타는 방식입니다. 1년 새 {fp(g('chg52'), 0)} 올랐고, 최근 10개월 평균 가격(200일선)보다 "
                f"{fp(g('vs200'), 0)} 위에서 움직입니다. 오르니까 더 사고, 더 사니까 또 오르는 '눈덩이' 국면이라고 봅니다.")
    if pid == "druckenmiller":
        parts = [f"이익이 {fp(g('eps_g'), 0)}" if ok(g("eps_g")) and g("eps_g") > 0 else "",
                 f"매출이 {fp(g('rev_g'), 0)}" if ok(g("rev_g")) and g("rev_g") > 0 else ""]
        grow = "·".join(x for x in parts if x)
        return (f"돈이 몰리는 쪽에 크게 거는 방식입니다. 1년 새 {grow} 늘었고, 주가도 최근 10개월 평균(200일선)보다 "
                f"{fp(g('vs200'), 0)} 위에 있습니다. 실적과 가격이 같은 방향을 가리킬 때 확신을 갖고 크게 싣습니다.")
    if pid == "simons":
        return (f"회사 이야기는 보지 않고 숫자 점수만 봅니다. 오르는 흐름·평균선 위·이익 대비 싼 값·높은 수익성·작은 흔들림, "
                f"다섯 가지 점수를 합친 값({fx(score, '', 2)})이 상위권이라 고른 것뿐입니다. 하나하나는 작은 확률 우위지만 "
                "수없이 반복하면 쌓입니다.")
    return ""


def sell(pid: str, r: Row, ctx: dict, tag: str = "") -> str:
    """이럴 때 판다 — 그 거장의 원칙으로 본 매도 신호. 지금 값을 곁들여 얼마나 남았는지 보이게 한다."""
    g = r.get
    if pid == "graham":
        return (f"주가가 적정가 추정치(그레이엄 수)에 닿거나 PER이 15배를 넘으면(지금 {fx(g('per'))}) 더는 떨이가 아니라서 "
                "팝니다. 그레이엄은 '50% 오르거나 2년이 지나면 정리한다'는 단순한 규칙도 권했습니다.")
    if pid == "buffett":
        return ("'영원히 보유'가 기본이라 거의 팔지 않습니다. 다만 경쟁자가 따라붙어 자본수익률(ROE)이 15% 아래로 "
                f"내려가는 등 해자가 무너지거나(지금 {fp(g('roe'))}), 경영진을 믿을 수 없게 되면 팝니다.")
    if pid == "munger":
        return ("멍거도 거의 팔지 않습니다. 대신 '어떻게 하면 망할까'를 거꾸로 묻습니다 — 빚이 크게 늘거나"
                f"(지금 부채비율 {fp(g('debt'), 0)}) 이익률이 무너지면(지금 영업이익률 {fp(g('opm'))}) 미련 없이 정리합니다.")
    if pid == "lynch":
        peg = g("per") / min(g("eps_g"), 50.0)
        return (f"성장이 꺾이거나(이익 증가가 10% 아래로) PEG가 1을 넘으면(지금 {fx(peg, '', 2)}) 팝니다. "
                "린치는 '처음 산 이유가 사라지면 판다'는 원칙을 강조했습니다.")
    if pid == "fisher":
        return ("피셔는 '제대로 골랐다면 팔 때는 거의 없다'고 했습니다. 처음 판단이 틀렸거나, 매출 성장 15%·영업이익률 "
                "15% 기준을 더는 못 맞출 만큼 회사가 변했을 때만 팝니다.")
    if pid == "klarman":
        return (f"값이 내재가치에 가까워져 할인이 사라지면 팝니다(예: PBR이 1배를 넘으면, 지금 {fx(g('pbr'), nd=2)}). "
                "더 좋은 할인 매물이 없으면 현금으로 기다리는 것도 클라만의 방식입니다.")
    if pid == "marks":
        return ("시장 분위기가 '이건 무조건 오른다'로 바뀌어 모두가 낙관할 때 팝니다. 빚이 크게 늘거나 적자로 돌아서 "
                "'망하지는 않는다'는 전제가 깨지면 그 즉시 정리합니다.")
    if pid == "templeton":
        return ("낙관이 극에 달할 때 팝니다. 또 지금 가진 것보다 50% 이상 더 싼 매물을 찾으면 그쪽으로 갈아탔습니다.")
    if pid == "soros":
        bubble = " 지금은 이익 대비 값(PER)이 높아 거품을 특히 경계합니다." if tag else ""
        return (f"눈덩이가 멈추면 바로 내립니다 — 주가가 200일선 아래로 내려가거나 1년 고점에서 10% 넘게 밀리면"
                f"(지금 고점 대비 {fp(g('off_hi'), 0, True)}) 팝니다.{bubble}")
    if pid == "druckenmiller":
        return ("생각이 틀렸다는 신호 — 주가가 200일선 아래로 꺾이거나, 이익 증가가 눈에 띄게 둔화하거나, 금리·유동성이 "
                "조여질 때 — 가 오면 망설이지 않고 접습니다. 크게 거는 만큼 손실은 빨리 끊습니다.")
    if pid == "simons":
        return "점수가 떨어져 상위권에서 밀리면 기계적으로 팝니다. 이유는 묻지 않고, 정해진 날마다 다시 계산해 바꿉니다."
    return ""


DALIO_SELL = ("정해 둔 비율에서 벗어나면 넘친 만큼 팔고 모자란 쪽을 사서 다시 맞춥니다(리밸런싱). 예를 들어 주식이 "
              "많이 올라 30%를 넘으면 그만큼 덜어 냅니다.")
BOGLE_SELL = ("거의 팔지 않습니다. 돈이 필요할 때만 조금씩 꺼내 쓰고, 시장이 떨어질 때 겁먹고 파는 것을 가장 큰 실수로 "
              "봤습니다.")


# 투자 성향을 다섯 살도 알게 — 페이지의 '투자 성향, 쉽게 말하면' 칸(2026-12-08 사용자 요청)
STYLE_ELI5: list[dict[str, Any]] = [
    {"name": "가치투자", "camp": "value", "like": "세일하는 좋은 물건 사기",
     "text": "1만 원짜리 물건이 6천 원에 나와 있으면 사 둡니다. 시장이 잠깐 착각해 싸게 판 것이라 보고, 제값을 "
             "찾을 때까지 기다리죠. 무엇이 '제값'인지 계산하는 게 핵심입니다.",
     "risk": "싼 데는 이유가 있을 수도 있습니다(가치 함정).", "who": ["graham", "buffett", "munger", "klarman"]},
    {"name": "성장주 투자", "camp": "growth", "like": "쑥쑥 크는 묘목 미리 사기",
     "text": "지금은 작아도 해마다 크게 자랄 나무를 미리 사 둡니다. 지금 값이 조금 비싸 보여도, 몇 년 뒤 훨씬 "
             "커질 것이라 믿고 오래 기다립니다.",
     "risk": "성장이 멈추면 비싸게 산 값이 그대로 손실이 됩니다.", "who": ["lynch", "fisher"]},
    {"name": "역발상 투자", "camp": "value", "like": "모두가 우산을 버릴 때 우산 줍기",
     "text": "다들 겁나서 파는 물건을 삽니다. 사람들의 공포가 지나치면 가격이 실제 가치보다 더 떨어지기 "
             "때문입니다. 남들과 반대로 움직이되, 망하지 않을 곳만 고릅니다.",
     "risk": "떨어지는 칼날을 잡을 수 있습니다 — 버틸 회사인지가 먼저입니다.", "who": ["marks", "templeton", "klarman"]},
    {"name": "매크로 투자", "camp": "macro", "like": "날씨를 보고 옷 고르기",
     "text": "개별 회사보다 금리·환율·경기 같은 '경제 날씨'를 먼저 봅니다. 비가 오면 우산 회사, 더우면 선풍기 "
             "회사처럼, 큰 흐름에 맞는 곳으로 돈을 옮깁니다.",
     "risk": "날씨 예보는 자주 틀립니다.", "who": ["dalio", "soros", "druckenmiller"]},
    {"name": "추세 추종", "camp": "macro", "like": "파도 타기",
     "text": "오르는 것은 더 오르고 내리는 것은 더 내리는 경향을 이용합니다. 파도가 올 때 올라타고, 꺾이면 "
             "바로 내립니다.",
     "risk": "파도가 갑자기 꺾이면 크게 다칩니다 — 빨리 내리는 규칙이 꼭 필요합니다.", "who": ["soros", "druckenmiller"]},
    {"name": "퀀트 투자", "camp": "quant", "like": "레시피대로 요리하는 로봇 요리사",
     "text": "감 대신 숫자 규칙으로 고릅니다. 과거 데이터에서 잘 통한 규칙(예: 싸면서 오르는 주식)을 컴퓨터가 "
             "수많은 종목에 똑같이 적용합니다.",
     "risk": "과거에 통한 규칙이 앞으로도 통한다는 보장은 없습니다.", "who": ["simons"]},
    {"name": "인덱스 투자", "camp": "quant", "like": "과일 가게를 통째로 사기",
     "text": "어떤 사과가 맛있을지 고르는 대신 가게 전체를 삽니다. 시장 전체를 담는 ETF 하나로 평균 수익을 거의 "
             "그대로 가져가고, 수수료는 최소로 줄입니다.",
     "risk": "시장 전체가 떨어질 때는 함께 떨어집니다 — 오래 들고 가는 것이 전제입니다.", "who": ["bogle", "dalio"]},
]

# 숫자 읽는 법 — 카드와 '왜 사나'에 나오는 지표를 한 줄로
METRIC_ELI5: list[tuple[str, str]] = [
    ("PER", "이 값에 사면 지금 이익으로 몇 년 벌어야 본전인지. 10배면 약 10년. 낮을수록 싸다."),
    ("PBR", "회사 재산(빚을 뺀 것)에 비해 몇 배 값인지. 1배보다 낮으면 1만 원 지갑을 1만 원보다 싸게 사는 셈."),
    ("ROE", "주인 돈 100원으로 1년에 몇 원을 버는지. 15% 넘으면 장사를 잘하는 편."),
    ("부채비율", "내 돈 대비 빌린 돈. 100%면 빚과 내 돈이 같다. 낮을수록 튼튼하다."),
    ("영업이익률", "1만 원어치 팔면 본업으로 몇 원이 남는지."),
    ("그레이엄 수", "그레이엄이 정한 '이 가격까지는 줘도 된다'는 상한. √(22.5 × 주당순이익 × 주당순자산) — 주가가 "
                 "이보다 낮을수록 안전마진이 크다."),
    ("PEG", "PER을 이익 성장률로 나눈 값. 1보다 작으면 '크는 속도에 비해 싸다'. "
            "이 페이지는 성장률을 50%까지만 넣어 계산하고, 적자·역성장이면 비워 둡니다."),
    ("배당수익률", "주가 대비 1년 배당금. 3%면 100만 원어치 주식에서 1년에 3만 원을 받는 셈."),
    ("잉여현금흐름 수익률", "실제로 통장에 쌓이는 돈이 회사 값(시가총액)의 몇 %인지."),
    ("52주 고점 대비", "최근 1년 중 가장 비쌀 때보다 얼마나 싸졌는지."),
    ("52주 저점 대비", "최근 1년 중 가장 쌀 때보다 얼마나 올랐는지. 작을수록 바닥 근처."),
    ("52주 수익률", "1년 전 이맘때보다 주가가 얼마나 올랐는지."),
    ("200일선", "최근 약 10개월 평균 가격. 주가가 그 위면 오르는 흐름, 아래면 내리는 흐름."),
]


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
def per_cap(pid: str, ctx: dict) -> float:
    """금리를 반영한 PER 상한(2026-12-08 사용자 요청 5번). 금리를 모르면 원래 기준.
    그레이엄: 이익수익률(1/PER) ≥ 국채 금리 × 2 · 버핏: 이익수익률 > 국채 · 멍거: 국채의 2/3 이상."""
    base = {"graham": 15.0, "buffett": 25.0, "munger": 35.0}[pid]
    y = ctx.get("y10")
    if not y or y <= 0:
        return base
    return min(base, {"graham": 50.0, "buffett": 100.0, "munger": 150.0}[pid] / y)


def s_graham(rows: list[Row], ctx: dict, n: int = 3) -> list[dict]:
    c = []
    cap = per_cap("graham", ctx)
    for r in rows:
        per, pbr, debt = r.get("per"), r.get("pbr"), r.get("debt")
        if not ok(per, pbr, debt) or not (0 < per <= cap and 0 < pbr <= 1.5 and per * pbr <= 22.5 and debt <= 100):
            continue
        disc = (1 - math.sqrt(per * pbr / 22.5)) * 100          # 그레이엄 수 대비 할인율
        c.append((disc, r, [f"PER {fx(per)}", f"PBR {fx(pbr, nd=2)}",
                            f"그레이엄 수보다 {fp(disc, 0)} 쌈", f"부채비율 {fp(debt, 0)}"], ""))
    return _top(c, n, "graham", ctx)


def s_buffett(rows: list[Row], ctx: dict, n: int = 3) -> list[dict]:
    c = []
    for r in rows:
        roe, opm, debt, per = r.get("roe"), r.get("opm"), r.get("debt"), r.get("per")
        if not ok(roe, opm, debt, per) or not (roe >= 15 and opm >= 15 and debt <= 80 and 0 < per <= per_cap("buffett", ctx)):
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
                                                    and 0 < per <= per_cap("munger", ctx)):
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
        if not ok(fcf) or fcf <= (ctx.get("y10") or 0.0):     # 현금도 국채 금리만큼 번다 — 그보다 많이 벌어야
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
        if ctx.get("semis_broken") and is_semis(r):
            continue                # 업종 추세가 꺾였다(반도체 ETF 가 200일선 아래) — 눈덩이가 멈춘 곳은 타지 않는다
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


def s_simons(rows: list[Row], ctx: dict, n: int = 3) -> list[dict]:
    """다섯 신호(오르는 흐름·평균선 위·이익 대비 싼 값·돈 버는 힘·작은 흔들림)의 평균. 한 신호가 점수를 독차지하지 않게 ±2.5 에서 자른다
    (2026-12-27: 1년 +751% 인 적자 회사가 한 신호만으로 1위였다). 신호 계산은 market_base 한 곳에만 둔다."""
    from market_base import zscores
    z, c = zscores(rows), []
    for r in rows:
        v = z.get(r["t"]) or {}
        if len(v) < 4:
            continue
        score = statistics.fmean(v.values())
        c.append((score, r, [f"합산 점수 {fx(score, '', 2)}", f"52주 {fp(r.get('chg52'), 0, True)}",
                             f"ROE {fp(r.get('roe'))}", f"PER {fx(r.get('per'))}"], ""))
    return _top(c, n, "simons", ctx)


SCREENS: dict[str, Callable[..., list[dict]]] = {
    "graham": s_graham, "buffett": s_buffett, "munger": s_munger, "lynch": s_lynch, "fisher": s_fisher,
    "klarman": s_klarman, "marks": s_marks, "templeton": s_templeton, "soros": s_soros,
    "druckenmiller": s_druckenmiller, "simons": s_simons,
}


# ── 사회적 이슈 ─────────────────────────────────────────────────────────
# 2026-12-08 사용자 요청 — '엔비디아는 지금 이슈가 있는데 추천한다. 거장들의 의견에 사회적 이슈도 고려하게.'
# 이슈는 stock_issues 가 뉴스 제목·이 사이트 리포트에서 찾는다(분야·심각도). 여기서는 거장마다 그 이슈를
# 자기 원칙으로 어떻게 다루는지만 정한다 — 보류(hold: 이번 픽에서 뺀다) · 주의(watch) · 참고(note).
ISSUE_CATS = ("법률·규제", "지배구조", "회계", "지정학", "안전·환경·노동", "제품·소비자")
SEV_RANK = {"low": 1, "mid": 2, "high": 3}
SEV_KO = {"high": "높음", "mid": "중간", "low": "낮음"}
ACT_KO = {"hold": "보류", "watch": "주의", "note": "참고"}
_ALL = frozenset(ISSUE_CATS)
# 보류 대상 — 법·지배구조·회계·지정학. 사업장 사고·리콜·정보 유출은 '주의'로 남긴다(2026-12-08: 노동자 사망 사고
# 한 건으로 멍거가 SK하이닉스를 보류했다 — 안타까운 일이지만 회사의 존립·신뢰를 가르는 이슈와는 결이 다르다)
_TRUST = frozenset({"법률·규제", "지배구조", "회계", "지정학"})

# hold: [(분야들, 이 심각도 이상이면 보류)] — 비어 있으면 이슈로는 빼지 않는다
ISSUE_RULES: dict[str, dict[str, Any]] = {
    "graham": {"hold": [({"회계", "법률·규제", "지배구조"}, "high")],
               "hold_text": "회계·법적 문제는 숫자로 값을 매길 수 없는 위험이라 안전마진을 계산할 수 없습니다. "
                            "숫자가 싸 보여도 이번에는 미뤄 둡니다.",
               "watch_text": "숫자 밖의 위험이 있으니, 그만큼 더 싸야 안전마진이 남는다고 봅니다."},
    "buffett": {"hold": [({"지배구조", "회계", "법률·규제", "지정학"}, "high")],
                "hold_text": "경영진과 회사를 믿을 수 있는지가 먼저입니다. 신뢰와 평판이 흔들리는 동안은 "
                             "숫자가 좋아도 사지 않습니다.",
                "watch_text": "해자를 갉아먹는 일인지, 지나가는 소음인지 지켜봅니다."},
    "munger": {"hold": [(_TRUST, "high")],
               "hold_text": "'어떻게 하면 망할까'부터 뒤집어 봅니다. 큰 법적·평판 위험은 피해야 할 길이라 비켜섭니다.",
               "watch_text": "작은 흠도 쌓이면 해자가 무너집니다. 경영진이 어떻게 대응하는지 봅니다."},
    "lynch": {"hold": [({"법률·규제", "회계", "지배구조", "지정학"}, "high")],
              "hold_text": "처음 사려던 이유, 곧 '이익이 크는 이야기'가 이 이슈로 흔들립니다. "
                           "이야기가 다시 설 때까지 보류합니다.",
              "watch_text": "이 이슈가 이익 성장 이야기를 바꾸는지 분기마다 확인합니다."},
    "fisher": {"hold": [({"지배구조"}, "mid"), ({"회계", "법률·규제", "지정학"}, "high")],
               "hold_text": "경영진의 정직성은 피셔가 꼽은 점검 항목 15가지의 마지막이자 가장 중요한 항목입니다. "
                            "여기에 물음표가 붙으면 다른 장점이 커도 사지 않습니다.",
               "watch_text": "고객·경쟁사·직원에게 직접 물어 확인하는 '소문 수집'을 더 해 봐야 할 대목입니다."},
    "klarman": {"hold": [({"회계"}, "high")],
                "hold_text": "숫자를 믿을 수 없으면 안전마진도 계산할 수 없습니다. 회계 문제는 할인 폭과 상관없이 피합니다.",
                "watch_text": "남들이 이 이슈로 피한 덕에 싸졌을 수 있습니다. 최악을 가정해도 잃을 게 적은 값인지 따집니다."},
    "marks": {"hold": [({"회계"}, "high")],
              "hold_text": "'망하지는 않을 회사'라는 전제를 확인할 수 없어 보류합니다.",
              "watch_text": "공포가 지나친 것인지, 정말 회사를 흔들 일인지 한 번 더 생각합니다(2차적 사고)."},
    "templeton": {"hold": [({"회계"}, "high")],
                  "hold_text": "비관 속 바겐세일을 찾지만, 회계를 믿을 수 없는 회사는 예외입니다.",
                  "watch_text": "나쁜 뉴스로 다들 외면할 때가 바겐세일일 수 있습니다. 견딜 체력이 있는지만 봅니다."},
    "soros": {"hold": [], "hold_text": "",
              "watch_text": "나쁜 소식이 '오르니 사고, 사니 오르는' 고리를 끊는지 지켜봅니다. "
                            "주가가 200일선 아래로 꺾이면 바로 내립니다."},
    "druckenmiller": {"hold": [(_TRUST, "high")],
                      "hold_text": "크게 걸려면 확신이 있어야 합니다. 큰 이슈가 풀릴 때까지 비켜서 있다가 방향이 보이면 다시 봅니다.",
                      "watch_text": "이슈가 실적·돈의 흐름을 바꾸는지 봅니다. 틀렸다 싶으면 빨리 접습니다."},
    "simons": {"hold": [], "hold_text": "",
               "watch_text": "모델은 뉴스를 읽지 않습니다. 이슈가 가격에 반영되면 그때 점수로 들어올 뿐입니다."},
}
# 보류 이유로 먼저 짚는 분야 — 같은 종목을 보류해도 거장마다 자기 원칙에 걸린 이슈를 말한다
# (버핏은 경영진·평판, 멍거는 망할 길(법·지정학), 피셔는 회계·정직성, 그레이엄은 숫자를 믿을 수 있는지)
ISSUE_FOCUS: dict[str, tuple[str, ...]] = {
    "graham": ("회계", "법률·규제", "지배구조"), "buffett": ("지배구조", "법률·규제", "회계", "지정학"),
    "munger": ("지정학", "법률·규제", "회계", "지배구조"), "lynch": ("법률·규제", "지정학", "회계", "지배구조"),
    "fisher": ("회계", "지배구조", "법률·규제", "지정학"), "druckenmiller": ("지정학", "법률·규제", "회계", "지배구조"),
}
# 선별 규칙마다 기본 픽 수 — 이슈로 빠진 자리는 다음 후보로 채운다
SCREEN_N = {pid: 3 for pid in ISSUE_RULES} | {"druckenmiller": 2}


def issue_view(pid: str, issues: list[dict] | None) -> dict[str, Any] | None:
    """그 거장이 이 종목의 이슈를 어떻게 보나 → {'act': hold|watch|note, 'text', 'top'(가장 무거운 이슈)} 또는 None."""
    rule = ISSUE_RULES.get(pid)
    if not issues or not rule:
        return None
    ranked = sorted(issues, key=lambda x: SEV_RANK.get(x.get("sev"), 0), reverse=True)
    focus = ISSUE_FOCUS.get(pid, ())
    hits = [x for x in ranked if any(x.get("cat") in cats and SEV_RANK.get(x.get("sev"), 0) >= SEV_RANK[min_sev]
                                     for cats, min_sev in rule["hold"])]
    if hits:
        # 더 무거운 이슈부터, 같은 무게면 그 거장의 원칙에 먼저 걸리는 분야
        hits.sort(key=lambda x: (-SEV_RANK.get(x.get("sev"), 0),
                                 focus.index(x["cat"]) if x.get("cat") in focus else len(focus)))
        return {"act": "hold", "text": rule["hold_text"], "top": hits[0]}
    top = ranked[0]
    return {"act": "watch" if SEV_RANK.get(top.get("sev"), 0) >= 2 else "note", "text": rule["watch_text"], "top": top}


def apply_issues(cands: dict[str, list[dict]], issues: dict[str, list[dict]],
                 n_map: dict[str, int] | None = None) -> tuple[dict, dict]:
    """넉넉히 뽑은 후보 → (최종 픽, 이슈로 보류한 종목). 보류한 자리는 점수 순 다음 후보가 채운다.
    보류 목록에는 '이슈가 없었다면 뽑혔을' 종목만 남긴다."""
    picks, holds = {}, {}
    for pid, cs in cands.items():
        n = (n_map or {}).get(pid, SCREEN_N.get(pid, 3))
        keep, held = [], []
        for c in cs:
            if len(keep) >= n:
                break
            v = issue_view(pid, issues.get(c["t"]))
            if v and v["act"] == "hold":
                held.append(dict(c, view=v))
                continue
            keep.append(dict(c, view=v) if v else dict(c))
        picks[pid], holds[pid] = keep, held
    return picks, holds


def pending(cands: dict[str, dict[str, list[dict]]], known: dict[str, list[dict]],
            n_map: dict[str, int] | None = None) -> dict[str, tuple[str, str]]:
    """아직 이슈를 안 본 후보 중, 지금 기준으로 픽 자리에 들어올 수 있는 것 → {티커: (이름, 시장)}."""
    need: dict[str, tuple[str, str]] = {}
    for m, by in cands.items():
        for pid, cs in by.items():
            n, kept = (n_map or {}).get(pid, SCREEN_N.get(pid, 3)), 0
            for c in cs:
                if kept >= n:
                    break
                if c["t"] not in known:
                    need.setdefault(c["t"], (c["name"], m))
                    kept += 1
                    continue
                v = issue_view(pid, known[c["t"]])
                kept += 0 if (v and v["act"] == "hold") else 1
    return need


# ── 거시·통상 반영 ──────────────────────────────────────────────────────
# (원칙 — 쉬운 말, 오늘 어떻게 적용했나) — 페이지의 '거장별 대응'과 토론 자료에 쓴다
def macro_rules(rg: dict | None) -> dict[str, dict[str, str]]:
    """거장마다 '원칙 → 오늘 적용'. 한국 종목은 한국 국고채 10년물(ECOS)로 따로 계산한다(rg['kr_y10'])."""
    rg = rg or {}
    y, ky = rg.get("y10"), rg.get("kr_y10")
    ctx = {"y10": y}

    def cap(pid):
        base = {"graham": 15.0, "buffett": 25.0, "munger": 35.0}[pid]
        c = per_cap(pid, ctx)
        us = f"PER {c:.1f}배 이하만 (평소 {base:.0f}배)" if y and c < base else f"PER {base:.0f}배 상한 그대로"
        if not ky:
            return us
        kc = per_cap(pid, {"y10": ky})
        return f"미국 {us} · 한국(국고채 10년 {ky:.2f}%) PER {kc:.1f}배 이하"
    semis_br = rg.get("semis_broken") or {}
    broken = [m for m, b in (("미국", semis_br.get("US")), ("한국", semis_br.get("KR"))) if b]
    out = {
        "graham": {"rule": "채권 금리가 높으면 주식은 더 싸야 한다 — 이익수익률(1÷PER)이 국채 금리의 2배는 돼야",
                   "today": (f"미 10년물 {y:.1f}% → 이익수익률 {2 * y:.1f}% 이상 · " if y else "") + cap("graham")},
        "buffett": {"rule": "금리는 자산 가격의 중력 — 회사가 버는 이익수익률이 국채 금리보다는 높아야",
                    "today": cap("buffett")},
        "munger": {"rule": "좋은 회사엔 값을 더 치르지만, 금리가 높으면 그 한도도 낮춘다", "today": cap("munger")},
        "klarman": {"rule": "현금도 국채 금리만큼 번다 — 회사가 버는 현금(FCF 수익률)이 그보다 많아야 산다",
                    "today": ((f"미국 FCF 수익률 {y:.1f}% 초과만" if y else "FCF 수익률 0% 초과")
                              + (f" · 한국 {ky:.2f}% 초과만" if ky else ""))},
        "marks": {"rule": "사이클의 위치를 본다 — 모두가 확신할 때 경계, 모두가 두려워할 때 기회",
                  "today": ("AI·반도체 고평가 논란 → 반도체 픽에 '사이클 경계' 표시" if rg.get("semis_risk")
                            else "공포 국면(VIX 높음) → 기회를 찾는 쪽" if rg.get("risk_off") else "평소대로")},
        "templeton": {"rule": "비관이 극에 달한 곳을 찾는다 — 거시 악재로 지나치게 빠진 종목",
                      "today": "평소대로(시장 PER 의 60% 이하 · 1년 저점 근처)"},
        "lynch": {"rule": "경제 예측에 시간을 쓰지 않는다 — 회사의 이익 성장만 본다", "today": "금리와 관계없이 PEG 1 이하"},
        "fisher": {"rule": "10년 성장을 본다 — 금리 전망으로 사고팔지 않는다", "today": "변화 없음"},
        "soros": {"rule": "추세가 꺾이면 바로 내린다(재귀성) — 업종 추세도 본다",
                  "today": (f"{'·'.join(broken)} 반도체 추세 붕괴(200일선 아래) → 반도체 종목 제외" if broken
                            else "반도체 추세 유지 → 평소대로")},
        "druckenmiller": {"rule": "돈(유동성)이 줄면 크게 걸지 않는다 — 금리 상승은 유동성 축소 신호",
                          "today": "금리 상승 압력 → 가장 확신하는 1종목만" if rg.get("rate_up") else "평소대로 2종목"},
        "simons": {"rule": "금리도 결국 가격·추세 숫자에 반영된다 — 모델을 따로 바꾸지 않는다", "today": "변화 없음"},
        "dalio": {"rule": "어느 경제 날씨에도 버티게 나눠 담는다 — 날씨 예측은 하지 않는다",
                  "today": ("금리 상승기엔 채권이 약하고 금·원자재가 버팀목 — 비율은 그대로" if rg.get("rate_up")
                            else "비율 그대로")},
        "bogle": {"rule": "시장 타이밍을 하지 않는다 — 비용을 낮추고 오래 보유", "today": "시장 전체 그대로"},
    }
    return out


def macro_n_map(rg: dict | None) -> dict[str, int]:
    """금리 상승 압력이면 드러켄밀러는 1종목만."""
    return {"druckenmiller": 1} if (rg or {}).get("rate_up") else {}


def macro_note(pid: str, sector: str | None, rg: dict | None) -> str:
    """픽 하나에 붙는 거시·통상 한 줄 — 반도체 고평가 논란·통상 부담 업종일 때만."""
    rg = rg or {}
    notes = []
    if sector == "반도체" and rg.get("semis_risk"):
        notes.append({"marks": "AI·반도체 고평가 논란 — 모두가 확신할 때가 가장 위험할 수 있어 사이클을 경계합니다",
                      "templeton": "AI·반도체 고평가 논란 — 비관이 아니라 낙관이 큰 곳이라 신중합니다",
                      "soros": "AI·반도체 고평가 논란 — 추세가 꺾이는 신호(200일선 이탈)가 나오면 바로 내립니다",
                      "druckenmiller": "AI·반도체 고평가 논란 — 실적이 꺾이면 빨리 접습니다",
                      "simons": "AI·반도체 고평가 논란 — 점수가 떨어지면 기계적으로 정리합니다"}.get(
            pid, "AI·반도체 고평가·실적 우려 뉴스가 많습니다 — 좋은 회사라도 비싸게 사면 나쁜 투자라 값을 다시 확인합니다"))
    if sector and sector in (rg.get("trade_sectors") or []):
        notes.append(f"통상 부담 업종({sector})")                    # 까닭은 '거시·통상' 칸에 한 번만 적는다
    return " · ".join(notes)


# ── 독보적 기술·성장 기업(사용자 요청 6번) ─────────────────────────────
MOAT_RANK = {"독보적": 0, "강함": 1}

# ── 최근 상장한 기술 스타트업 — 저평가 후보(2026-12-08 사용자 요청: '지금 상장한 스타트업 중 저평가된 곳') ──
STARTUP_AGE = 20                        # 설립 20년 이내
STARTUP_DEPTS = ("기술성장기업부", "벤처기업부")    # 코스닥 기술특례·벤처 소속부 — 설립 연도를 모를 때의 근거
STARTUP_MIN_GROWTH = 15.0               # 매출 +15% 이상(성장 기대)
STARTUP_MAX_EMP = 10000                 # 직원 1만 명 넘으면 대기업에서 떼어 낸 회사로 본다
STARTUP_CAUTION = ("상장 3년 이내라 실적 이력이 짧고, 상장 전 투자자 물량(보호예수)이 풀리는 때에 주가가 크게 흔들릴 수 "
                   "있습니다. 신규 상장주는 하루 변동 폭도 큰 편입니다.")


def is_startup(r: Row, year: int) -> bool:
    """스타트업 출신인가 — 설립 20년 이내(야후 기업 개요), 모르면 코스닥 기술성장·벤처기업부 소속인지."""
    if ok(r.get("emp")) and r["emp"] > STARTUP_MAX_EMP:
        return False
    if r.get("founded"):
        return r["founded"] >= year - STARTUP_AGE
    return r.get("dept") in STARTUP_DEPTS


def startup_candidates(rows: list[Row], year: int) -> list[Row]:
    """최근 상장 목록 → 스타트업 출신이고 매출이 15% 넘게 크는 비금융 회사(매출이 있어 PSR 을 잴 수 있는 곳).
    재무 통화와 거래 통화가 다른 회사(미국 상장 일본·중국 기업)는 PSR·PER 을 믿을 수 없어 뺀다
    (2026-12-08: 엔화 매출 ÷ 달러 시총으로 PayPay PSR 이 0.02배로 나왔다)."""
    return [r for r in rows if is_startup(r, year) and r.get("sector") != "Financial Services"
            and r.get("cur_ok", True) and ok(r.get("rev_g")) and r["rev_g"] >= STARTUP_MIN_GROWTH
            and ok(r.get("ps")) and r["ps"] > 0]


PS_GROWTH_CAP = 50.0    # PSR 기준에 넣는 성장률 상한 — 한 해 +260% 같은 급증이 'PSR 26배도 싸다'가 되지 않게


def _peg_cheap(r: Row) -> float | None:
    p = peg(r)
    return p if ok(r.get("per")) and r["per"] > 0 and p is not None and p <= 1 else None


def _ps_cheap(r: Row) -> bool:
    ps, g = r.get("ps"), r.get("rev_g")
    return bool(ok(ps, g) and ps > 0 and g > 0 and ps <= min(g, PS_GROWTH_CAP) / 10)


def value_signal(r: Row) -> bool:
    """실적(이익·매출) 대비 싸다는 근거가 있는가 — 후보가 되려면 꼭 있어야 한다.
    '상장 첫날보다 많이 내렸다'만으로는 저평가가 아니다(신규 상장주는 대개 첫날 뒤 내려간다, 2026-12-08)."""
    return _peg_cheap(r) is not None or _ps_cheap(r)


def undervalue_signals(r: Row) -> list[str]:
    """저평가로 볼 근거 — 쉬운 말. ①·② 가운데 하나는 꼭 있어야 하고(value_signal), ③은 덧붙는 근거다.
    ① 이익 대비: PEG 1 미만 ② 매출 대비: PSR 이 매출성장률÷10 이하(성장률은 50%까지만 셈 → 많아야 PSR 5배)
    ③ 공모 열기가 식은 값: 상장 첫날 종가보다 20% 넘게 낮음."""
    out = []
    p = _peg_cheap(r)
    if p is not None:
        out.append(f"이익 대비 싸요 — PEG {p:.2f}(1 미만: 이익이 크는 속도에 비해 값이 낮음)")
    if _ps_cheap(r):
        ps, g = r["ps"], r["rev_g"]
        out.append(f"매출 대비 싸요 — PSR {ps:.1f}배인데 매출은 1년 새 {g:+.0f}%"
                   f"(성장률÷10 = {min(g, PS_GROWTH_CAP) / 10:.1f}배 이하, 성장률은 50%까지만 셈)")
    vf = r.get("vs_first")
    if ok(vf) and vf <= -20:
        out.append(f"공모 열기가 식은 값 — 상장 첫날 종가보다 {-vf:.0f}% 낮아요")
    return out


def select_startups(cands: list[Row], profiles: dict[str, dict], k: int = 3) -> list[Row]:
    """저평가 근거가 많은 순 → 기술 해자(독보적 > 강함) → 매출 성장 순. AI 평가가 없는 회사는 고르지 않는다."""
    graded = []
    for i, r in enumerate(cands):
        prof = profiles.get(r["t"]) or {}
        sig = r.get("signals") or []
        if prof.get("src") != "ai" or prof.get("moat_level") not in MOAT_RANK or not sig:
            continue
        if prof.get("origin") != "창업":    # 창업자가 세운 회사라고 확인된 곳만(분사·합작·기존 기업·확인 필요는 뺀다)
            continue
        graded.append((-len(sig), MOAT_RANK[prof["moat_level"]], -(r.get("rev_g") or 0), i, r))
    graded.sort(key=lambda x: x[:4])
    return [x[-1] for x in graded[:k]]


def _f(v: float | None, unit: str = "", nd: int = 1) -> str:
    return "—" if v is None else f"{v:,.{nd}f}{unit}"


FIN_SECTOR = "Financial Services"


def _nd(r: Row, name: str) -> str:
    """값이 빈 이유. 금융업은 부채·현금흐름을 일부러 비운다(빚이 영업 재료라 다른 업종과 견줄 수 없다).
    2026-12-14: 값이 비었는데도 '부채비율 — — 80% 를 넘어요'라고 적었다(SK스퀘어·삼성생명)."""
    if r.get("sector") == FIN_SECTOR and name in ("부채비율", "현금흐름 수익률"):
        return f"금융업(은행·보험·지주)이라 {name} 기준을 쓰지 않아 이 거장의 선별에서 빠져요"
    return f"{name} 값을 받지 못해 판단을 미뤄요(데이터 없음)"


def _no_per(r: Row) -> str | None:
    """PER 이 없을 때의 이유 — 적자인지, 값을 못 받았는지.
    2026-12-08: 시총을 못 받아 PER 이 빈 흑자 회사(HD현대일렉트릭, ROE 41%)에 '적자라'고 적었다."""
    per, roe = r.get("per"), r.get("roe")
    if ok(per) and per > 0:
        return None
    if (ok(per) and per <= 0) or (ok(roe) and roe <= 0):
        return "적자라 PER 을 계산할 수 없어요"
    return "PER 값을 받지 못해 판단을 미뤄요(데이터 없음)"


def fail_reason(pid: str, r: Row, ctx: dict) -> str:
    """그 거장의 기준 가운데 이 종목이 처음 걸리는 곳 — 쉬운 말로."""
    g = r.get
    per, pbr, roe, opm, debt = g("per"), g("pbr"), g("roe"), g("opm"), g("debt")
    if pid == "graham":
        cap = per_cap("graham", ctx)
        if (np_ := _no_per(r)):
            return np_
        if per > cap:
            return f"PER {per:.1f}배 — {cap:.0f}배 상한보다 비싸요"
        if not ok(pbr):
            return "PBR 값을 받지 못해 판단을 미뤄요(데이터 없음)"
        if pbr > 1.5:
            return f"PBR {_f(pbr, '배', 2)} — 회사 재산의 1.5배보다 비싸요"
        if per * pbr > 22.5:
            return f"PER×PBR {per * pbr:.1f} — 22.5 를 넘어요"
        if not ok(debt):
            return _nd(r, "부채비율")
        return f"부채비율 {_f(debt, '%', 0)} — 100% 를 넘어요"
    if pid == "buffett":
        cap = per_cap("buffett", ctx)
        for v, lim, name in ((roe, 15, "ROE"), (opm, 15, "영업이익률")):
            if not ok(v):
                return _nd(r, name)
            if v < lim:
                return f"{name} {_f(v, '%')} — {lim}% 에 못 미쳐요"
        if not ok(debt):
            return _nd(r, "부채비율")
        if debt > 80:
            return f"부채비율 {_f(debt, '%', 0)} — 80% 를 넘어요"
        if (np_ := _no_per(r)):
            return np_
        if per > cap:
            return f"PER {_f(per, '배')} — 금리를 반영한 {cap:.0f}배 상한을 넘어요"
        return "벌어들이는 현금(FCF)이 마이너스예요"
    if pid == "munger":
        cap = per_cap("munger", ctx)
        for k, lim, name in (("roe", 20, "ROE"), ("opm", 20, "영업이익률")):
            if not ok(g(k)):
                return _nd(r, name)
            if g(k) < lim:
                return f"{name} {_f(g(k), '%')} — {lim}% 에 못 미쳐요"
        if not ok(debt):
            return _nd(r, "부채비율")
        if debt > 60:
            return f"부채비율 {_f(debt, '%', 0)} — 60% 를 넘어요"
        if not ok(g("rev_g")):
            return _nd(r, "매출성장")
        if g("rev_g") <= 0:
            return f"매출성장 {_f(g('rev_g'), '%', 0)} — 매출이 늘어야 해요"
        return _no_per(r) or f"PER {_f(per, '배')} — {cap:.0f}배 상한을 넘어요"
    if pid == "lynch":
        eg = g("eps_g")
        if not ok(eg):
            return _nd(r, "이익성장")
        if eg < 10:
            # 소수 한 자리 — 9.6% 를 '10% — 10% 이상만 봐요'로 반올림해 적으면 모순처럼 읽힌다(2026-12-14 삼성생명)
            return f"이익성장 {_f(eg, '%', 1)} — 10% 이상 꾸준히 크는 회사만 봐요"
        if eg > 100:
            # 2026-12-08: 엔비디아(+108%)에 '급한 반등'이 맞지 않았다 — 린치가 100% 넘는 급증을 빼는 이유(오래 못 간다)로
            return f"이익성장 {eg:.0f}% — 100%를 넘는 급증은 오래 이어지기 어렵다고 봐요(꾸준한 20~25% 성장을 선호)"
        if (np_ := _no_per(r)):
            return np_
        if per > 30:
            return f"PER {_f(per, '배')} — 30배를 넘어요"
        p = peg(r)
        if p is not None and p > 1:
            return f"PEG {p:.2f} — 1 보다 커서 성장 대비 비싸요"
        if not ok(debt):
            return _nd(r, "부채비율")
        return f"부채비율 {_f(debt, '%', 0)} — 100% 를 넘어요"
    if pid == "fisher":
        for k, lim, name in (("rev_g", 15, "매출성장"), ("opm", 15, "영업이익률"), ("roe", 12, "ROE")):
            if not ok(g(k)):
                return _nd(r, name)
            if g(k) < lim:
                return f"{name} {_f(g(k), '%')} — {lim}% 에 못 미쳐요"
        return "기준은 넘지만 점수 순위에서 밀렸어요"
    if pid == "klarman":
        if not ok(pbr):
            return "PBR 값을 받지 못해 판단을 미뤄요(데이터 없음)"
        if pbr > 1.0:
            return f"PBR {_f(pbr, '배', 2)} — 회사 재산보다 비싸게(1배 초과) 사야 해요"
        if not g("net_cash") and not ok(debt):
            return _nd(r, "부채비율")
        if not (g("net_cash") or debt <= 50):
            return f"빚이 많아요(순현금도 아니고 부채비율 {_f(debt, '%', 0)} — 50% 초과)"
        y = ctx.get("y10") or 0.0
        if not ok(g("fcf_y")):
            return _nd(r, "현금흐름 수익률")
        if g("fcf_y") <= y:
            return f"현금흐름 수익률 {_f(g('fcf_y'), '%')} — 국채 금리 {y:.1f}% 보다 낮아요"
        return f"EV/EBITDA {_f(g('ev_ebitda'), '배')} — 8배를 넘어요"
    if pid == "marks":
        off = g("off_hi")
        if not ok(off):
            return _nd(r, "52주 고점 대비")
        if off > -25:
            return f"고점 대비 {_f(off, '%', 0)} — 25% 넘게 빠진 '외면받은' 종목만 봐요"
        if not ok(debt):
            return _nd(r, "부채비율")
        if debt > 100:
            return f"부채비율 {_f(debt, '%', 0)} — 100% 를 넘어요"
        if not ok(roe):
            return _nd(r, "ROE")
        if roe < 5:
            return f"ROE {_f(roe, '%')} — 5% 이상 버는 회사여야 해요"
        return "벌어들이는 현금(FCF)이 마이너스예요"
    if pid == "templeton":
        med = ctx.get("median_per")
        if (np_ := _no_per(r)):
            return np_
        if not med:
            return "시장 PER 중앙값을 받지 못해 비교할 수 없어요"
        if per > med * 0.6:
            return f"PER {_f(per, '배')} — 시장 보통({_f(med, '배')})의 60% 이하만 봐요"
        if not ok(g("off_lo")):
            return _nd(r, "52주 저점 대비")
        if g("off_lo") > 20:
            return f"1년 저점 대비 {_f(g('off_lo'), '%', 0)} — 바닥 근처(20% 이내)가 아니에요"
        if not ok(roe):
            return _nd(r, "ROE")
        return f"ROE {_f(roe, '%')} — 이익을 내는 회사여야 해요"
    if pid == "soros":
        ch, v200 = g("chg52"), g("vs200")
        if ctx.get("semis_broken") and is_semis(r):
            return "반도체 업종 추세가 꺾였어요(ETF 가 200일선 아래)"
        if not ok(ch):
            return _nd(r, "1년 수익률")
        if ch < 30:
            return f"1년 수익률 {_f(ch, '%', 0)} — 30% 넘게 달리는 추세만 타요"
        if not ok(v200) or v200 <= 0 or not ok(g("vs50")) or g("vs50") <= 0:
            return "주가가 평균선(50일·200일) 아래예요"
        return f"고점 대비 {_f(g('off_hi'), '%', 0)} — 고점에서 10% 넘게 밀렸어요"
    if pid == "druckenmiller":
        for k, name in (("vs200", "200일선 대비"), ("chg52", "1년 수익률")):
            if not ok(g(k)):
                return _nd(r, name)
        if g("vs200") <= 0:
            return f"주가가 200일 평균선 아래예요({_f(g('vs200'), '%', 0)}) — 오르는 흐름에만 집중해요"
        if g("chg52") <= 0:
            return f"1년 수익률 {_f(g('chg52'), '%', 0)} — 1년 동안 오른 종목에만 집중해요"
        return (f"이익성장 {_f(g('eps_g'), '%', 0)} · 매출성장 {_f(g('rev_g'), '%', 0)} — "
                "둘 중 하나는 20% 를 넘어야 해요")
    if pid == "simons":
        return "다섯 가지 숫자 점수의 합이 상위 10% 밖이에요"
    return ""


def verdict(pid: str, r: Row, ctx: dict) -> tuple[bool | None, str]:
    """거장 한 명이 이 종목을 자기 기준(금리 반영)으로 보면 — (통과?, 쉬운 이유). 달리오·보글은 종목을 고르지 않는다."""
    if pid == "dalio":
        return None, "종목을 고르지 않아요 — 주식은 전체의 30% 몫으로만 담아요"
    if pid == "bogle":
        return None, "개별 종목 대신 시장 전체를 사요"
    if pid == "simons":
        top = ctx.get("simons_top") or set()
        return (r["t"] in top), ("다섯 가지 숫자 점수의 합이 상위 10% 안이에요" if r["t"] in top else fail_reason(pid, r, ctx))
    got = SCREENS[pid]([r], ctx, n=1)
    if got:
        return True, " · ".join(w for w in got[0]["why"][:3] if not w.startswith("합산"))
    return False, fail_reason(pid, r, ctx)


def tech_verdict(pid: str, r: Row, ctx: dict, issues: list[dict] | None = None) -> dict[str, Any]:
    """기술 칸의 판정 — 숫자 기준(verdict)에 그 거장의 사회적 이슈 원칙(issue_view)을 더한다.
    2026-12-08: 엔비디아가 기술 칸에선 버핏·멍거·피셔 '통과', 거장별 카드에선 같은 세 명이 '이슈로 보류'로 엇갈렸다.
    숫자는 통과해도 그 거장이 이슈로 보류하는 종목이면 'hold' — 카드의 보류 목록과 같은 판단을 쓴다."""
    ok_, why = verdict(pid, r, ctx)
    out: dict[str, Any] = {"pid": pid, "ok": ok_, "why": why}
    v = issue_view(pid, issues) if ok_ else None
    if v and v["act"] == "hold":
        top = v["top"]
        out.update(ok=False, hold=True,
                   why=f"숫자 기준은 통과했지만 {top.get('cat') or '사회적'} 이슈로 보류해요 — "
                       f"{top.get('text') or top.get('title') or ''}".rstrip(" —"))
    return out


# ── 대형주는 왜 없나 ────────────────────────────────────────────────────
# 2026-12-14 사용자 질문 — '삼성바이오로직스 같이 대기업이지만 많이 오른 주식들은 있는데 거장들이 추천을 안 하네.
# 이유를 알려 주고 누락이 아닌지도 점검해 달라.' 거장 카드는 고른 종목만 보여 주니, 빠진 대형주는 이유를 알 길이 없었다.
# 시장마다 시가총액 상위 종목을 거장 기준에 하나씩 대입해 네 가지로 나눈다:
#   골랐음 · 이슈로 보류(숫자는 통과) · 통과했지만 순위 밖(거장마다 점수 순으로 2~3곳만 고른다) · 기준 미달(첫 걸림돌)
BIG_N = 10
WHY_KINDS = (("데이터 없음", ("데이터 없음",)), ("금융업이라 제외", ("금융업",)), ("적자", ("적자",)),
             ("비싸서", ("PER", "PBR", "PEG", "EV/EBITDA", "현금흐름 수익률", "비싸")),
             ("수익성·재무", ("ROE", "영업이익률", "FCF", "빚", "부채")),
             ("성장 부족", ("성장",)),
             ("주가 흐름", ("고점", "수익률", "평균선", "흐름", "추세", "저점", "반도체 업종")),
             ("종합 점수", ("점수",)))


def why_kind(why: str) -> str:
    """탈락 이유 문장 → 묶음 이름(요약 줄에 '비싸서 6명'처럼 세려고)."""
    for kind, keys in WHY_KINDS:
        if any(k in why for k in keys):
            return kind
    return "기타"


def _same_company(a: Row, b: Row) -> bool:
    """같은 회사의 다른 주식(알파벳 A·C 주) — 괄호 앞 이름이 같다(한국은 우선주를 목록에서 이미 뺀다)."""
    na, nb = str(a.get("name") or "").split(" (")[0], str(b.get("name") or "").split(" (")[0]
    return bool(na) and na == nb


def bigcap_review(rows: list[Row], picks: dict[str, list[dict]], holds: dict[str, list[dict]], ctx: dict, n: int = BIG_N,
                  order: dict[str, list[str]] | None = None, deep: Callable[[str, str], tuple[bool, str] | None] | None = None) -> list[dict[str, Any]]:
    """시가총액 상위 n곳 × 종목을 고르는 거장 11명 판정(달리오·보글은 시장 전체를 담는다). rows 는 그 시장 전체(순위 계산에 쓴다).
    order: 여러 해 실적까지 보고 매긴 순서(deep_view.rerank), deep(거장, 종목) → (여러 해 기준을 통과했나, 한 줄 까닭)."""
    big: list[Row] = []
    for r in sorted((r for r in rows if ok(r.get("mcap"))), key=lambda r: r["mcap"], reverse=True):
        if any(_same_company(r, b) for b in big):
            continue
        big.append(r)
        if len(big) >= n:
            break
    if not big:
        return []
    vctx = dict(ctx)
    vctx["simons_top"] = {p["t"] for p in s_simons(rows, ctx, n=max(1, len(rows) // 10))}
    ranks = {pid: {t: i for i, t in enumerate((order or {}).get(pid) or [x["t"] for x in fn(rows, vctx, n=len(rows))], 1)} for pid, fn in SCREENS.items()}
    by_score = {x["t"]: i for i, x in enumerate(s_simons(rows, ctx, n=len(rows)), 1)}          # 사이먼스 — 여러 해로 다시 거르기 전의 점수 순위
    out = []
    for r in big:
        verdicts = []
        for p in INVESTORS:
            pid = p["id"]
            if pid not in SCREENS:
                continue
            got = [x["t"] for x in picks.get(pid, [])]
            held = [x["t"] for x in holds.get(pid, [])]
            rank = ranks[pid].get(r["t"])
            if r["t"] in got:
                verdicts.append({"pid": pid, "state": "pick", "why": "오늘 이 거장이 고른 종목이에요", "rank": rank})
            elif r["t"] in held:
                verdicts.append({"pid": pid, "state": "hold", "why": "숫자 기준은 통과했지만 최근 이슈로 보류했어요",
                                 "rank": rank})
            else:
                passed, why = verdict(pid, r, vctx)
                far = deep(pid, r["t"]) if passed and deep else None
                if far and not far[0]:
                    verdicts.append({"pid": pid, "state": "fail", "why": f"최근 1년 숫자는 통과 — 그러나 {far[1]}", "kind": "여러 해로 보면"})
                elif passed:
                    k = len(got) or SCREEN_N.get(pid, 3)
                    why = (f"기준은 통과했어요 — 다만 점수 {rank}위라, 점수 순으로 {k}곳만 고르는 데서 밀렸어요"
                           if rank else "기준은 통과했지만 다른 후보가 앞섰어요")
                    verdicts.append({"pid": pid, "state": "rank", "why": why, "rank": rank, "k": k})
                else:
                    kind = why_kind(why)
                    if pid == "simons" and r["t"] in by_score:
                        why = f"다섯 숫자의 합이 {len(by_score)}곳 가운데 {by_score[r['t']]}위 — {max(1, len(rows) // 10)}위 안만 골라요"
                    verdicts.append({"pid": pid, "state": "fail", "why": why, "kind": kind})
        kinds: dict[str, int] = {}
        for v in verdicts:
            if v["state"] == "fail":
                kinds[v["kind"]] = kinds.get(v["kind"], 0) + 1
        out.append({"t": r["t"], "code": r.get("code", r["t"]), "name": r["name"], "m": metrics_of(r),
                    "verdicts": verdicts, "kinds": sorted(kinds.items(), key=lambda kv: -kv[1])})
    return out


# ── 의견을 숫자로 — 실행 계획·반대 논리(2026-12-08 사용자 요청: 설치한 스킬로 거장 의견을 더 구체적으로) ──
# trader-exit(손절·목표를 먼저 정한다, 2R) · trader-scanner(일봉 패턴) · TradingAgents(강세·약세 논리 → 결정 → 위험 관리)
# 의 방법을 거장마다 자기 원칙대로 옮긴다. 가치파는 가격 손절 대신 '숫자가 바뀌면'(무효화 조건), 추세파는 ATR 손절·2R 목표.
PLAN_NOTE = ("종목마다 접힌 '계획'은 거장의 알려진 원칙을 그 회사의 숫자에 대 본 가상의 계산입니다. 투자 권유가 아니며, 실제 매매에는 "
             "세금·수수료·분할 매매와 본인의 위험 감수 수준이 먼저입니다.")


def trade_plan(pid: str, r: Row, t: dict | None, ctx: dict, f: dict | None = None) -> dict[str, Any] | None:
    """거장 한 명의 원칙으로 본 '언제 사고 언제 파나' — {'entry','target','stop','rr','levels'}. 숫자가 모자라면 그 줄은 뺀다.
    그 회사의 숫자가 들어간 줄만 만든다. '좋은 사업은 영원히'처럼 누구에게나 같은 규칙은 카드 위의 '파는 때'에 한 번만 적혀 있다
    (2026-12-27: 같은 문장이 종목마다 되풀이돼 한 페이지에 여덟 번씩 나왔다).
    t: technicals.analyze() 결과(없어도 된다 — 추세파의 ATR 손절만 빠진다). f: 여러 해 사실(company_facts) — 있으면 그레이엄 수와 PEG 를
    한 해가 아니라 여러 해 이익으로 계산해 카드의 글과 같은 숫자를 쓴다."""
    px, mkt = r.get("price"), r.get("mkt", "")
    if not ok(px) or px <= 0 or pid in ("dalio", "bogle"):
        return None
    t, long = t or {}, f or {}

    def f(v: float) -> str:
        return price_text(v, mkt)

    def chg(v: float) -> str:
        return f"{(v / px - 1) * 100:+.0f}%"
    per, pbr, roe, opm = r.get("per"), r.get("pbr"), r.get("roe"), r.get("opm")
    plan: dict[str, Any] = {"levels": {}}
    lv = plan["levels"]
    if pid == "graham":
        gn, avg = graham_number(r), long.get("avg_per")
        if ok(avg, pbr) and avg > 0 and pbr > 0:
            gn = px * math.sqrt(22.5 / (avg * pbr))
        if gn:
            buy = gn * 2 / 3
            lv.update(buy_below=buy, target=min(gn, px * 1.5))
            plan["entry"] = (f"{f(buy)} 이하에서 산다 — 그레이엄 수 {f(gn)}의 3분의 2(안전마진 1/3)"
                             + (" · 지금 값이 이미 그 안" if px <= buy else f" · 지금보다 {chg(buy)}"))
            plan["target"] = f"그레이엄 수 {f(gn)}({chg(gn)}) 또는 +50%({f(px * 1.5)}) 중 먼저 닿는 값"
        ends = [f"{name} {f(v)}" for name, v in (("PER 15배", px * 15 / per if ok(per) and per > 0 else None), ("PBR 1.5배", px * 1.5 / pbr if ok(pbr) and pbr > 0 else None)) if v and v > px]
        if ends:
            plan["stop"] = f"{'이나 '.join(ends)}를 넘으면 더는 싸지 않다고 보고 정리"
    elif pid in ("buffett", "munger"):
        cap = per_cap(pid, ctx)
        if ok(per) and per > 0:
            buy = px * cap / per
            lv["buy_below"] = buy
            plan["entry"] = (f"PER {cap:.0f}배 이하 = {f(buy)} 이하면 산다"
                             + (" · 지금 값은 그 안" if px <= buy else f" · 지금보다 {chg(buy)} 더 내려야"))
        line = 15 if pid == "buffett" else 20
        if ok(roe) and ok(opm):
            plan["stop"] = f"지금 {_f(roe, '%')}인 ROE가 {line}% 아래로 두 해 이어지거나, {_f(opm, '%')}인 영업이익률이 꺾이면 다시 본다"
    elif pid == "lynch":
        # 가격으로 바꾸지 않는다 — 한 해 이익 급증(+97%)을 성장률로 넣으면 'PEG 2 = +935%' 같은 숫자가 나왔다(2026-12-08)
        eg, pg = r.get("eps_g"), peg(r)
        if ok(long.get("ni_cagr"), long.get("core_per")) and long["ni_cagr"] > 0:
            eg, pg = long["ni_cagr"], long["core_per"] / min(long["ni_cagr"], 50.0)
        if pg is not None:
            plan["entry"] = (f"PEG 1 이하일 때 — 지금 PEG {pg:.2f}"
                             + (" (이익 크는 속도보다 값이 낮다)" if pg <= 1 else " (아직 비싸다)"))
            plan["target"] = f"PEG 이 2를 넘으면 나눠 판다 — 지금의 {2 / pg:.1f}배" if 0 < pg < 2 else "이미 PEG 2를 넘어 나눠 팔 자리"
        if ok(eg):
            plan["stop"] = f"이익 성장이 10% 아래로 꺾이면(이야기가 바뀌면) 정리 — {'여러 해 평균' if long.get('ni_cagr') == eg else '지금'} 이익성장 {eg:+.0f}%"
    elif pid == "fisher":
        lv["add_at"] = px * 0.9
        plan["entry"] = f"성장이 확인됐으니 지금 사고, 시장 조정 때({f(px * 0.9)}, -10%) 더 산다"
        plan["stop"] = f"매출 성장이 15% 아래로 두 분기 이어지거나 경영진 정직성에 물음표가 붙으면 정리 — 지금 매출 {_f(r.get('rev_g'), '%')}"
    elif pid == "klarman":
        if ok(pbr) and pbr > 0:
            bvps = px / pbr
            lv.update(buy_below=bvps, target=bvps)
            plan["entry"] = f"회사 재산(장부가치 {f(bvps)})보다 싸게 — 지금 PBR {pbr:.2f}배"
            plan["target"] = f"PBR 1배 = {f(bvps)}({chg(bvps)}) 근처에서 정리하고 더 싼 곳으로"
        y, fy = ctx.get("y10") or 0.0, r.get("fcf_y")
        if ok(fy):
            plan["stop"] = f"지금 {fy:.1f}%인 현금흐름 수익률이 국채 금리({y:.1f}%) 아래로 떨어지면 정리"
    elif pid == "marks":
        lv.update(buy1=px, buy2=px * 0.9, buy3=px * 0.8)
        plan["entry"] = f"한 번에 사지 않고 세 번에 — {f(px)} · {f(px * 0.9)} · {f(px * 0.8)}"
        off = r.get("off_hi")
        if ok(off) and off < 0:
            hi = px / (1 + off / 100)
            lv["target"] = hi * 0.95
            plan["target"] = f"1년 고점({f(hi)})의 95% = {f(hi * 0.95)}({chg(hi * 0.95)})까지 회복하면 — 다들 낙관할 때 줄인다"
        if ok(r.get("debt")):
            plan["stop"] = f"지금 {r['debt']:.0f}%인 부채비율이 {'100' if r['debt'] < 85 else format(r['debt'] * 1.25, '.0f')}%를 넘으면 버틸 힘이 줄었다고 보고 정리"
    elif pid == "templeton":
        med = ctx.get("median_per")
        if ok(r.get("off_hi")) and r["off_hi"] < 0:
            plan["entry"] = f"1년 고점보다 {-r['off_hi']:.0f}% 빠진 지금부터 나눠 담는다"
        if ok(per, med) and per > 0:      # 시장 PER 로 되돌아간다는 '추정 가치'라 가격으로 바꾸지 않는다
            plan["target"] = f"PER 이 시장 보통({med:.1f}배)에 다가가면(지금 {per:.1f}배) 더 싼 곳으로 갈아탄다"
        if ok(r.get("debt")):
            plan["stop"] = f"지금 {r['debt']:.0f}%인 부채비율이 두 배로 뛰거나 회계에 의심이 생기면 정리"
    elif pid in ("soros", "druckenmiller"):
        a, h20 = t.get("atr"), t.get("high20")
        if ok(a, h20) and a > 0:
            broke = "breakout_20d" in (t.get("setups") or [])
            entry = px if broke else max(h20, px)
            stop = entry - 2 * a
            target = entry + 2 * (entry - stop)
            lv.update(entry=entry, stop=stop, target=target)
            plan["entry"] = ("오늘 20일 종가 고점을 넘었다 — 추세 진입" if broke
                             else f"20일 종가 고점 {f(h20)}을 종가로 넘을 때 들어간다")
            plan["stop"] = f"손절 {f(stop)}(진입가 −2×ATR, {(stop / entry - 1) * 100:+.1f}%) — 틀렸으면 빨리 접는다"
            plan["target"] = f"목표 {f(target)}(위험의 2배, 2R) — 그 뒤엔 50일선을 따라 손절을 올리며 버틴다"
            plan["rr"] = "손익비 1:2"
        elif ok(r.get("vs200")) and r["vs200"] > -100:
            line = px / (1 + r["vs200"] / 100)
            plan["stop"] = f"200일 평균선 {f(line)}을 종가로 깨면 정리"
    return plan if any(k in plan for k in ("entry", "target", "stop")) else None


def bear_case(r: Row, t: dict | None, issues: list[dict] | None, ctx: dict) -> list[str]:
    """반대 논리(약세 근거) — TradingAgents 의 '약세 연구원' 자리. 숫자로 확인되는 것만, 무거운 것부터 많아야 3개."""
    t, out = t or {}, []
    for x in (issues or [])[:1]:
        out.append(f"최근 이슈({SEV_KO.get(x.get('sev'), '')}·{x.get('cat', '')}): {x.get('text') or x.get('title', '')}")
    debt, eg, rg, fcf = r.get("debt"), r.get("eps_g"), r.get("rev_g"), r.get("fcf_y")
    per, med = r.get("per"), ctx.get("median_per")
    if ok(debt) and debt > 150:
        out.append(f"부채비율 {debt:.0f}% — 빚이 자기자본의 1.5배를 넘는다")
    if ok(eg) and eg < 0:
        out.append(f"이익이 1년 새 {eg:.0f}% 줄었다")
    elif ok(rg) and rg < 0:
        out.append(f"매출이 1년 새 {rg:.0f}% 줄었다")
    if ok(fcf) and fcf < 0:
        out.append("벌어들이는 현금(FCF)이 마이너스")
    if ok(per, med) and per > 0 and per > med * 2:
        out.append(f"PER {per:.1f}배 — 시장 보통({med:.1f}배)의 두 배가 넘는다")
    rsi_v, v200 = t.get("rsi"), t.get("vs_ma200")
    if ok(rsi_v) and rsi_v > 70:
        out.append(f"RSI {rsi_v:.0f} — 단기 과열(과매수)")
    if ok(v200) and v200 > 40:
        out.append(f"200일선보다 {v200:.0f}% 위 — 추세가 많이 앞서 갔다")
    elif ok(v200) and v200 < -20:
        out.append(f"200일선보다 {-v200:.0f}% 아래 — 하락 추세가 이어지는 중")
    rt = t.get("rating") or {}
    if rt.get("score") is not None and rt["score"] <= -0.5:
        out.append(f"기술 등급 '{rt['label']}' — 차트는 아직 내리는 쪽")
    return out[:3]


def market_ctx(rows: list[Row]) -> dict[str, Any]:
    pers = [r["per"] for r in rows if ok(r.get("per")) and 0 < r["per"] < 200]
    pbrs = [r["pbr"] for r in rows if ok(r.get("pbr")) and 0 < r["pbr"] < 50]
    roes = [r["roe"] for r in rows if ok(r.get("roe"))]
    return {"median_per": round(statistics.median(pers), 1) if pers else None,
            "median_pbr": round(statistics.median(pbrs), 2) if pbrs else None,
            "median_roe": round(statistics.median(roes), 1) if roes else None,
            "count": len(rows)}


def run_screens(rows: list[Row], extra: int = 0, macro: dict | None = None) -> tuple[dict[str, list[dict]], dict[str, Any]]:
    """한 시장의 종목들 → {투자자 id: 픽 목록}, 시장 요약. 달리오·보글은 ETF 라 여기서 빠진다.
    extra 만큼 후보를 더 뽑아 두면 apply_issues 가 이슈로 빠진 자리를 채운다.
    macro: {'y10': 미 10년물 %, 'semis_broken': 이 시장 반도체 추세 붕괴} — 거장 기준에 금리·추세를 반영."""
    ctx = market_ctx(rows)
    ctx.update({k: v for k, v in (macro or {}).items() if v is not None})
    return {pid: fn(rows, ctx, n=SCREEN_N.get(pid, 3) + extra) for pid, fn in SCREENS.items()}, ctx
