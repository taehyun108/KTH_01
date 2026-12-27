"""기업 소개 — '무슨 회사인가'를 투자자가 처음 봐도 알게(2026-12-08 사용자 요청: 'SK하이닉스는 HBM·메모리 등
반도체 사업을 하고, 글로벌 경쟁 구도와 독과점성, 초격차 기술력이 있는지 등').

흐름
  1. 근거: 야후 파이낸스 기업 개요(longBusinessSummary, 영문)·업종(industry). investors.build_row 가 모은다.
  2. Gemini(한도 소진 시 NVIDIA)가 한국어 세 줄로 정리 — 무슨 사업(what), 경쟁 구도(position), 기술력·진입장벽(moat)
     + 해자 등급(moat_level: 독보적·강함·보통·약함). 점유율·순위 같은 숫자는 개요에 있을 때만 허용(지어내지 않게).
  3. 30일 캐시(cache/profiles.json) — 회사 소개는 자주 바뀌지 않는다. 새 종목만 모델에 묻는다(한 번에 25곳씩).
  4. 모델을 못 쓰면 업종 이름(한국어)과 개요 첫 문장(영문)으로 대신한다(src='rule'). 해자 등급은 비운다.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache/profiles.json"
TTL_DAYS = 30
UNSURE_TTL_DAYS = 7         # '확인 필요'가 든 소개는 일주일 뒤 다시 묻는다
VERSION = 6                 # 지시문을 바꾸면 올린다 — 예전 지시문으로 만든 소개는 다시 묻는다
BATCH = 25
MAX_NEW = 75                # 한 번 실행에 새로 묻는 회사 수 상한(모델 한도 보호)
LEVELS = ("독보적", "강함", "보통", "약함", "확인 필요")
# 회사의 출신 — 최근 상장 스타트업 칸에서 분사·합작·오래된 회사를 거른다(2026-12-08: GE 가스엔진 사업을 떼어 낸 INNIO 가
# 설립 연도만 보고 스타트업으로 들어왔다)
ORIGINS = ("창업", "분사·합작", "기존 기업", "확인 필요")
LIMITS = {"what": 80, "position": 110, "moat": 110}

# 야후 업종 → 한국어(모델을 못 쓴 날의 대체 소개)
INDUSTRY_KO = {
    "Semiconductors": "반도체", "Semiconductor Equipment & Materials": "반도체 장비·소재",
    "Consumer Electronics": "가전·전자기기", "Electronic Components": "전자 부품",
    "Auto Manufacturers": "완성차", "Auto Parts": "자동차 부품", "Electrical Equipment & Parts": "전기 장비·부품",
    "Specialty Chemicals": "특수 화학", "Chemicals": "화학", "Steel": "철강", "Oil & Gas Integrated": "정유·석유",
    "Oil & Gas E&P": "석유·가스 개발", "Oil & Gas Refining & Marketing": "정유", "Banks - Regional": "은행",
    "Banks - Diversified": "은행", "Insurance - Life": "생명보험", "Insurance - Property & Casualty": "손해보험",
    "Capital Markets": "증권·자본시장", "Software - Application": "응용 소프트웨어",
    "Software - Infrastructure": "인프라 소프트웨어", "Internet Content & Information": "인터넷 서비스",
    "Biotechnology": "바이오", "Drug Manufacturers - General": "제약", "Medical Devices": "의료기기",
    "Aerospace & Defense": "항공·방산", "Marine Shipping": "해운", "Shipbuilding": "조선",
    "Engineering & Construction": "건설·엔지니어링", "Utilities - Regulated Electric": "전력",
    "Telecom Services": "통신", "Entertainment": "엔터테인먼트", "Electronic Gaming & Multimedia": "게임",
    "Household & Personal Products": "생활용품·화장품", "Specialty Industrial Machinery": "산업 기계",
    "REIT - Specialty": "리츠(특수)", "Computer Hardware": "컴퓨터 하드웨어", "Conglomerates": "지주·복합기업",
    "Information Technology Services": "IT 서비스", "Credit Services": "신용·결제 서비스",
    "Packaged Foods": "식품", "Beverages - Non-Alcoholic": "음료", "Restaurants": "외식",
    # 2026-12-27: 두 나라 650여 회사의 업종을 모두 한국어로 — 카드와 경제 뉴스 칸에 영어 업종 이름이 새어 나왔다
    "Asset Management": "자산운용", "Financial Data & Stock Exchanges": "거래소·금융정보", "Insurance Brokers": "보험중개", "Insurance - Diversified": "종합보험",
    "Insurance - Reinsurance": "재보험", "Insurance - Specialty": "특수보험", "Mortgage Finance": "주택대출", "Shell Companies": "껍데기 회사(SPAC)", "Financial Conglomerates": "금융지주",
    "Integrated Freight & Logistics": "택배·물류", "Airlines": "항공사", "Railroads": "철도", "Trucking": "트럭 운송", "Airports & Air Services": "공항·항공 서비스", "Infrastructure Operations": "기반시설 운영",
    "Real Estate Services": "부동산 서비스", "Real Estate - Development": "부동산 개발", "Real Estate - Diversified": "종합 부동산", "Residential Construction": "주택 건설", "Building Products & Equipment": "건축 자재·설비",
    "Building Materials": "시멘트·골재", "Furnishings, Fixtures & Appliances": "가구·가전", "Home Improvement Retail": "집수리 용품점",
    "REIT - Office": "사무실 리츠", "REIT - Residential": "임대주택 리츠", "REIT - Industrial": "창고·물류 리츠", "REIT - Retail": "상가 리츠", "REIT - Healthcare Facilities": "병원·요양 리츠",
    "REIT - Hotel & Motel": "호텔 리츠", "REIT - Diversified": "종합 리츠", "REIT - Mortgage": "주택대출 리츠",
    "Communication Equipment": "통신장비", "Scientific & Technical Instruments": "계측기기", "Electronics & Computer Distribution": "전자제품 유통", "Solar": "태양광",
    "Drug Manufacturers - Specialty & Generic": "전문·복제약", "Diagnostics & Research": "진단·연구 서비스", "Medical Instruments & Supplies": "의료 용품", "Medical Distribution": "의약품 유통",
    "Medical Care Facilities": "병원·요양시설", "Healthcare Plans": "건강보험", "Health Information Services": "의료 정보", "Pharmaceutical Retailers": "약국",
    "Farm & Heavy Construction Machinery": "건설·농기계", "Industrial Distribution": "산업용품 유통", "Tools & Accessories": "공구", "Metal Fabrication": "금속 가공", "Business Equipment & Supplies": "사무기기",
    "Security & Protection Services": "보안", "Specialty Business Services": "기업 지원 서비스", "Consulting Services": "컨설팅", "Staffing & Employment Services": "인력 파견", "Rental & Leasing Services": "장비 임대",
    "Waste Management": "폐기물 처리", "Pollution & Treatment Controls": "환경 설비", "Packaging & Containers": "포장재", "Paper & Paper Products": "종이", "Lumber & Wood Production": "목재",
    "Tobacco": "담배", "Confectioners": "과자", "Beverages - Brewers": "맥주", "Beverages - Wineries & Distilleries": "주류", "Farm Products": "농축산물", "Food Distribution": "식자재 유통", "Agricultural Inputs": "비료·종자",
    "Grocery Stores": "식료품점", "Discount Stores": "할인점", "Department Stores": "백화점", "Specialty Retail": "전문 소매점", "Internet Retail": "온라인 쇼핑", "Apparel Retail": "옷가게", "Apparel Manufacturing": "의류 제조",
    "Footwear & Accessories": "신발", "Luxury Goods": "명품", "Textile Manufacturing": "섬유", "Auto & Truck Dealerships": "자동차 판매", "Recreational Vehicles": "레저용 차량",
    "Leisure": "여가 용품", "Lodging": "호텔", "Resorts & Casinos": "리조트·카지노", "Gambling": "도박", "Travel Services": "여행", "Personal Services": "생활 서비스", "Education & Training Services": "교육",
    "Advertising Agencies": "광고", "Publishing": "출판", "Broadcasting": "방송",
    "Oil & Gas Midstream": "송유관·가스관", "Oil & Gas Equipment & Services": "유전 장비·서비스", "Oil & Gas Drilling": "시추", "Thermal Coal": "석탄", "Coking Coal": "제철용 석탄", "Uranium": "우라늄",
    "Copper": "구리", "Gold": "금광", "Silver": "은광", "Aluminum": "알루미늄", "Other Industrial Metals & Mining": "비철금속", "Other Precious Metals & Mining": "귀금속",
    "Utilities - Regulated Gas": "도시가스", "Utilities - Regulated Water": "수도", "Utilities - Independent Power Producers": "민간 발전", "Utilities - Diversified": "종합 유틸리티", "Utilities - Renewable": "재생에너지 발전",
}
_BANNED = re.compile(r"매수|매도|사야|팔아|추천합니다|목표\s?주가|목표가|확실히|무조건")
# 순위·점유율·금액처럼 '주장'이 되는 숫자 — 개요(영문)에 같은 숫자가 있을 때만 쓴다. 제품명 속 숫자(HBM3E)나
# '50년 역사' 같은 햇수는 괜찮다(2026-12-08 첫 실행: 27곳이 모두 걸러졌다 — 햇수까지 막고 있었다)
_CLAIM = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|퍼센트|위|조|억|만|개국|배)")


def load_cache() -> dict[str, dict]:
    try:
        d = json.loads(CACHE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_cache(cache: dict[str, dict]) -> None:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, sort_keys=True, indent=0), encoding="utf-8")


def fresh(entry: dict | None, today: dt.date) -> bool:
    if not entry or entry.get("src") != "ai" or entry.get("v") != VERSION:
        return False
    unsure = any("확인 필요" in str(entry.get(k) or "") for k in ("position", "moat", "moat_level"))
    try:
        age = (today - dt.date.fromisoformat(str(entry.get("date")))).days
    except ValueError:
        return False
    return age < (UNSURE_TTL_DAYS if unsure else TTL_DAYS)


def fallback(row: dict) -> dict[str, Any]:
    ind = str(row.get("industry") or "")
    first = re.split(r"(?<=[.])\s+", str(row.get("biz") or "").strip())[0][:180]
    what = INDUSTRY_KO.get(ind, ind) or str(row.get("sector") or "")
    return {"what": f"{what} 기업" if what else "", "position": "", "moat": "", "moat_level": "",
            "biz_en": first, "src": "rule"}


def prompt_for(rows: list[dict]) -> str:
    blocks = []
    for r in rows:
        blocks.append(f"[{r['t']}] {r['name']} ({'한국' if r.get('mkt') == 'KR' else '미국'}) · 업종 {r.get('industry') or '-'}\n"
                      f"개요: {str(r.get('biz') or '(없음)')[:900]}")
    return (
        "너는 산업 애널리스트다. 아래 기업마다 야후 파이낸스 기업 개요(영문)와 업종을 근거로, 주식을 처음 보는 사람도 "
        "알아듣게 한국어로 정리하라.\n"
        "- what: 무슨 사업을 하는 회사인지 — 그 회사를 대표하는 주력 제품·서비스를 구체적인 이름으로 먼저 쓰고(예: SK하이닉스는 "
        "HBM·DRAM·낸드, 엔비디아는 데이터센터 GPU), 주요 고객도. 50자 이내.\n"
        "- position: 글로벌·국내 경쟁 구도 — 선두권인지, 몇 개 회사가 나눠 갖는 과점 시장인지, 주요 경쟁사는 누구인지. 80자 이내.\n"
        "- moat: 기술력·진입장벽 — 남이 쉽게 따라오지 못하는 이유(기술 격차·특허·규모·전환 비용·네트워크·브랜드·인허가 등)가 "
        "있는지, 없으면 없다고. '초격차' 기술이 있다면 그 기술의 이름을 구체적으로(예: HBM 적층, 첨단 패키징). 80자 이내.\n"
        "- moat_level: 독보적(세계적으로 대체가 어려운 기술·지위) / 강함 / 보통 / 약함 / 확인 필요 중 하나.\n"
        "- origin_why: 회사 내력 한 줄 — 누가 언제 어떻게 세웠나(예: '2014년 창업자 OOO가 설립', "
        "'2018년 사모펀드가 대기업 사업부를 인수해 출범'). 개요의 설립 연도만 보지 말고 네가 아는 내력으로.\n"
        "- origin: origin_why 에 따라 창업(창업자가 처음부터 새로 세운 스타트업) / 분사·합작(대기업·기존 회사에서 떼어 냈거나 "
        "합작해 세움. 사모펀드가 기존 사업부를 사들이거나 여러 회사를 묶어 세운 회사도 여기) / 기존 기업(설립 20년이 넘은 회사) / "
        "확인 필요 중 하나. 창업자가 처음부터 세운 회사라는 걸 알 때만 창업이라고 쓰고, 모르면 확인 필요. "
        "사업·브랜드의 역사가 설립 연도보다 훨씬 오래됐으면(예: 100년 된 엔진 브랜드를 가진 2018년 설립 회사) 분사·합작이다.\n"
        "규칙: 점유율·순위·매출 같은 숫자는 개요에 있는 것만 쓰고, 없으면 '선두권', '3강 과점'처럼 말로. 회사 고유의 사실이 "
        "불확실하면 '확인 필요'라고 쓰되, 업종 전체의 널리 알려진 구조(예: 낸드 플래시는 소수 업체 과점, 하드디스크는 2~3개사 "
        "과점)는 써도 된다. 매수·매도 권유 표현 금지. 문장은 '~합니다/~입니다'로 끝낸다.\n"
        '출력: {"티커": {"what": "…", "position": "…", "moat": "…", "moat_level": "강함", "origin_why": "…", "origin": "창업"}} JSON 하나만. '
        "'티커' 자리에는 대괄호 안의 티커를 그대로(예: 000660.KS, MU) 쓴다.\n\n"
        + "\n\n".join(blocks))


# 문장 끝을 '~합니다/~입니다'로 — 모델이 '~함'·'~임'·'~이다'를 섞어 써서 카드마다 말투가 달랐다(2026-12-08)
_ENDINGS = ((re.compile(r"있(?:음|다)$"), "있습니다"), (re.compile(r"없(?:음|다)$"), "없습니다"),
            (re.compile(r"지(?:님|닌다)$"), "지닙니다"), (re.compile(r"갖춤$"), "갖췄습니다"),
            # '함'·'임'으로 끝나는 명사(군함·전함·잠수함·포함·결함 / 게임·타임·프라임·프레임)는 바꾸지 않는다
            (re.compile(r"(?:(?<![군전수포결])함|한다)$"), "합니다"), (re.compile(r"(?:됨|된다)$"), "됩니다"),
            (re.compile(r"(?:(?<![게타라레])임|이다)$"), "입니다"))


def polite(text: str) -> str:
    """'…생산함' → '…생산합니다.', '…선두권임' → '…선두권입니다.' 명사로 끝나거나 잘린(…) 글은 그대로."""
    t = str(text or "").strip()
    body = t.rstrip(". ")
    if not body or body.endswith("…"):
        return t
    for rx, rep in _ENDINGS:
        if rx.search(body):
            return rx.sub(rep, body) + "."
    return t


def _trim(text: str, lim: int) -> str:
    """너무 길면 한도 안의 마지막 구절 경계(, · 쉼표·마침표·공백)에서 자르고 '…'."""
    if len(text) <= lim:
        return text
    cut = max(text.rfind(ch, 0, lim - 1) for ch in (",", "·", ".", " ", "，"))
    return (text[:cut] if cut >= lim * 0.6 else text[:lim - 1]).rstrip(" ,·.") + "…"


def _level(v: Any) -> str:
    t = str(v or "").strip()
    if t in LEVELS:
        return t
    return next((lv for lv in LEVELS if lv in t), "")


def validate(raw: Any, rows: dict[str, dict], why: dict | None = None) -> dict[str, dict]:
    """모델 답을 거른다 — 모르는 티커, 권유 표현, 개요에 없는 순위·점유율 숫자는 그 칸을 버린다(나머지 칸은 쓴다).
    '무슨 회사' 칸이 없으면 그 회사는 버린다. why 에 거른 이유를 센다(로그로 원인을 보게)."""
    why = why if why is not None else {}
    out: dict[str, dict] = {}
    # {"companies": {...}} 처럼 한 겹 감싸 와도 받는다(2026-12-08: 66곳 중 두 묶음이 이 모양이라 25곳만 남았다)
    if isinstance(raw, dict) and len(raw) == 1:
        (k0, v0), = raw.items()
        if str(k0).strip().strip("[]").strip() not in rows and isinstance(v0, (dict, list)):
            raw = v0
    if isinstance(raw, list):            # [{"ticker": …, …}] 모양으로 와도 받는다
        raw = {str(x.get("ticker") or x.get("t") or ""): x for x in raw if isinstance(x, dict)}
    if not isinstance(raw, dict):
        why["shape"] = why.get("shape", 0) + 1
        return out
    by_name = {str(r.get("name") or ""): t for t, r in rows.items()}
    for key, v in raw.items():
        k = str(key).strip().strip("[]").strip()
        t = k if k in rows else by_name.get(k) or next((x for x in rows if x.split(".")[0] == k), None)
        if not t or not isinstance(v, dict):
            why["key"] = why.get("key", 0) + 1
            continue
        src_nums = {n.replace(",", "") for n in re.findall(r"\d[\d,]*\.?\d*", str(rows[t].get("biz") or ""))}
        e: dict[str, Any] = {}
        for f, lim in LIMITS.items():
            text = re.sub(r"\s+", " ", str(v.get(f) or "")).strip()
            if not text:
                why[f"empty_{f}"] = why.get(f"empty_{f}", 0) + 1
                continue
            if _BANNED.search(text):
                why["banned"] = why.get("banned", 0) + 1
                continue
            if {n for n in _CLAIM.findall(text)} - src_nums:
                why["claim"] = why.get("claim", 0) + 1       # 개요에 없는 순위·점유율·금액 — 그 칸만 버린다
                continue
            e[f] = _trim(text, lim)
        if "what" not in e:
            continue
        e.setdefault("position", "")
        e.setdefault("moat", "")
        e["moat_level"] = _level(v.get("moat_level")) or "확인 필요"
        og = str(v.get("origin") or "").strip()
        e["origin"] = og if og in ORIGINS else next((o for o in ORIGINS if o.split("·")[0] in og), "확인 필요")
        # 출신 판단 근거 — 화면에는 쓰지 않는다(검증되지 않은 내력). 캐시에서 판정을 다시 볼 수 있게만 남긴다
        e["origin_why"] = _trim(re.sub(r"\s+", " ", str(v.get("origin_why") or "")).strip(), 100)
        out[t] = e
    return out


def _ask(rows: list[dict]) -> dict:
    import generate_report as g
    from google.genai import types
    client = g._get_client()
    model = g._resolve_model(client)
    resp = g._generate(client, model, types, prompt_for(rows))
    return json.loads(g._strip_fences(resp.text))


def profiles(rows: list[dict], today: dt.date, ask=None) -> tuple[dict[str, dict], dict[str, Any]]:
    """rows: [{t, name, mkt, sector, industry, biz}] → ({티커: 소개}, 통계). 캐시는 이 함수가 읽고 쓴다."""
    cache = load_cache()
    by_t = {r["t"]: r for r in rows}
    todo = [r for r in rows if not fresh(cache.get(r["t"]), today)][:MAX_NEW]
    stat = {"asked": 0, "ok": 0, "cached": len(rows) - len(todo), "mode": "cache" if not todo else "ai"}
    if todo and os.getenv("INV_NO_LLM") != "1":
        ask = ask or _ask
        for i in range(0, len(todo), BATCH):
            chunk = todo[i:i + BATCH]
            stat["asked"] += len(chunk)
            try:
                why: dict = {}
                got = validate(ask(chunk), {r["t"]: r for r in chunk}, why)
                if why:
                    stat.setdefault("why", {})
                    for k2, n2 in why.items():
                        stat["why"][k2] = stat["why"].get(k2, 0) + n2
            except (Exception, SystemExit) as exc:  # noqa: BLE001 — 소개가 없어도 페이지는 나간다
                print(f"  기업 소개(모델) 실패 — {type(exc).__name__}: {str(exc)[:120]}", file=sys.stderr)
                stat["mode"] = "rule"
                break
            for t, e in got.items():
                cache[t] = dict(e, date=today.isoformat(), src="ai", v=VERSION)
                stat["ok"] += 1
    elif todo:
        stat["mode"] = "rule"
    out = {}
    for t, r in by_t.items():
        e = cache.get(t)
        out[t] = ({k: (polite(v) if k in LIMITS else v) for k, v in e.items() if k not in ("date", "v")}
                  if e and e.get("src") == "ai" else fallback(r))
    save_cache(cache)
    return out, stat
