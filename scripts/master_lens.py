"""거장마다 다른 질문으로 한 회사를 읽는다 — 회사의 여러 해 실적(company_facts)에서 그 거장이 볼 것만 골라 글과 그림 재료로 만든다.

왜 (2026-12-27 사용자: '거장 내용을 조금 더 심도 있게 분석해 달라. 지금은 같은 내용을 복붙하는 느낌이다')
  예전에는 거장마다 문장 틀이 하나뿐이라, 종목이 바뀌어도 이름과 숫자만 바뀐 같은 문단이 나왔다. 이제는
  ① 거장마다 묻는 것이 다르고(보통 해의 이익 · 남긴 이익 1원 · 망하는 길 · 여섯 부류 …) 계산도 그림도 다르다.
  ② 회사마다 '눈에 띄는 사실'이 다르다 — 거장마다 8~10가지 사실을 뽑아 놓고, 그 회사에서 두드러진 것부터 적는다.
  ③ 한 카드 안에서 앞 종목이 쓴 이야기는 뒤 종목에서 되도록 피한다(compose 의 used).
원칙 설명(그 거장이 왜 그렇게 보는지)은 카드 맨 위에 한 번만 적고, 종목마다 되풀이하지 않는다.

네트워크·모델을 쓰지 않는 순수 함수다. 여러 해 실적이 없는 회사는 None 을 돌려주고, 부르는 쪽이 예전 방식으로 보여 준다.
"""
from __future__ import annotations

import math
import re
from typing import Any, Callable

import company_facts as C
from company_facts import implied_growth, known, mean, ok, quarter_name, quarter_tick, year_name, year_tick

# 카드 맨 위에 한 번만 적는 것 — 이 거장이 회사에 던지는 질문과 그 답을 구하는 방법, 파는 규칙
METHOD: dict[str, dict[str, str]] = {
    "graham": {"q": "이익이 보통 해로 돌아가도 싼가?",
               "how": "가장 좋았던 한 해가 아니라 여러 해 평균 이익으로 PER을 다시 계산하고, 적자였던 해·당장 갚을 빚·배당 기록까지 여섯 가지 시험을 봅니다.",
               "sell": "50% 오르거나 2년이 지나면 정리합니다. 그 전이라도 평균 이익 기준 PER이 상한을 넘으면 팝니다."},
    "buffett": {"q": "번 돈을 다시 넣어 더 크게 벌어 왔나?",
                "how": "해마다의 ROE, 설비에 다시 넣고 남아 주인이 가져갈 수 있는 현금, 그리고 회사가 남겨 둔 이익 1원이 시가총액을 몇 원 늘렸는지를 봅니다.",
                "sell": "좋은 사업이면 팔지 않습니다. ROE가 15% 아래로 두 해 이어지거나 경영진을 믿을 수 없게 되면 다시 봅니다."},
    "munger": {"q": "이 회사는 어떻게 하면 망할까?",
               "how": "좋은 점보다 망하는 길을 먼저 찾습니다. 빚, 이익률 붕괴, 통장에 없는 이익, 주식 남발, 과속 투자 — 다섯 길이 닫혀 있는지 봅니다.",
               "sell": "닫혀 있던 길이 열리면 팝니다. 그 전에는 아무것도 하지 않는 것이 가장 어려운 일이라고 봅니다."},
    "lynch": {"q": "여섯 부류 가운데 어디에 속하고, 그 이야기가 숫자와 맞나?",
              "how": "빠른 성장주·대형 우량주·저성장주·경기순환주·회생주·자산주로 먼저 나눕니다. 부류마다 살 때와 팔 때가 다르기 때문입니다. 재고가 매출보다 빨리 느는지도 꼭 봅니다.",
              "sell": "산 이유가 된 이야기가 끝나면 팝니다. 성장주는 성장이 꺾일 때, 순환주는 이익이 가장 좋을 때입니다."},
    "fisher": {"q": "5년 뒤에도 매출이 계속 클 이유가 있나?",
               "how": "매출이 해마다 늘었는지, 커지면서 이익률도 좋아지는지, 연구개발에 쓴 돈이 매출로 돌아왔는지, 주식을 더 찍지 않고 컸는지를 봅니다.",
               "sell": "처음 판단이 틀렸거나 회사가 성장을 멈췄을 때만 팝니다. 값이 올랐다는 이유로는 팔지 않습니다."},
    "klarman": {"q": "지금 회사를 접어도 얼마를 건지나?",
                "how": "현금은 그대로, 받을 돈은 85%, 재고는 50%, 공장·땅·지분은 40%만 쳐서 빚을 모두 갚고 남는 돈을 셉니다. 잃을 폭부터 정하고 벌 폭을 봅니다.",
                "sell": "값이 가치에 가까워지면 팝니다. 더 싼 것이 없으면 현금으로 기다립니다."},
    "marks": {"q": "지금은 사이클의 어디이고, 값에는 무엇이 담겼나?",
              "how": "주가가 지난 5년 범위의 어디쯤인지, 이익률은 제 범위의 어디쯤인지 나란히 놓습니다. 둘이 어긋난 만큼이 시장의 걱정이나 기대입니다.",
              "sell": "모두가 낙관할 때 나눠 팝니다. 버틸 힘이 무너지면 값과 상관없이 정리합니다."},
    "templeton": {"q": "같은 일을 하는 회사를 세계에서 고른다면 여기가 가장 싼가?",
                  "how": "한국과 미국의 같은 업종 회사들과 PER을 견주고, 5년 뒤 이익으로 나눈 값을 봅니다. 얼마나 오래, 얼마나 깊이 외면받았는지도 셉니다.",
                  "sell": "지금 가진 것보다 50% 넘게 싼 것을 찾으면 갈아탑니다."},
    "soros": {"q": "오른 값은 실적인가, 믿음인가?",
              "how": "주가 상승을 '이익이 는 몫'과 '배수(PER)가 뛴 몫'으로 쪼갭니다. 믿음이 실적보다 앞서갈수록 눈덩이는 커지지만 꺾일 때도 그만큼 빠릅니다.",
              "sell": "오르던 고리가 끊기면 이유를 묻지 않고 내립니다 — 200일선 이탈이 첫 신호입니다."},
    "druckenmiller": {"q": "이익이 늘어나는 속도가 빨라지고 있나?",
                      "how": "지난해가 아니라 최근 분기들을 이어 봅니다. 좋은 회사보다 '좋아지는 속도가 빨라지는' 회사에 크게 걸고, 돈줄(금리)이 조여지면 줄입니다.",
                      "sell": "이익이 늘어나는 속도가 꺾이는 분기가 오면 값이 버티고 있어도 접습니다."},
    "simons": {"q": "같은 신호가 나왔을 때 실제로 통했나 — 몇 번 중 몇 번?",
               "how": "회사 이야기는 보지 않습니다. 지난 4년 이 시장의 모든 종목에서 지금과 같은 신호가 나온 때를 모두 찾아, 석 달 뒤 시장 중간보다 더 올랐는지 셉니다. "
                      "지금 남아 있는 종목만 센 것이라 실제보다 조금 좋게 나옵니다.",
               "sell": "정해진 날에 점수를 다시 매겨, 밀려나면 바꿉니다."},
    "dalio": {"q": "돈이 아니라 위험이 고르게 나뉘어 있나?",
              "how": "비중은 돈을 나눈 것이고, 흔들림이 어디서 오는지는 따로 계산해야 합니다. 자산마다 5년 동안의 출렁임과 서로 같이 움직인 정도로 위험의 몫을 셉니다.",
              "sell": "정해 둔 비율에서 벗어나면 넘친 만큼 팔고 모자란 쪽을 채웁니다."},
    "bogle": {"q": "종목을 골라 시장을 이긴 사람은 몇이나 되나?",
              "how": "이 페이지가 보는 종목 전부를 5년 전에 하나씩 샀다고 치고, 시장 전체를 담은 ETF를 이긴 것이 몇 개인지, 작년에 이긴 종목이 올해도 이겼는지를 셉니다.",
              "sell": "팔 때를 고르지 않습니다. 돈이 필요할 때만 조금씩 꺼냅니다."},
}


# ── 말 다듬기 ────────────────────────────────────────────────────────────
_DIGIT_BATCHIM = {"0": "ㅇ", "1": "ㄹ", "3": "ㅁ", "6": "ㄱ", "7": "ㄹ", "8": "ㄹ"}
_PAIRS = {"은": ("은", "는"), "이": ("이", "가"), "을": ("을", "를"), "과": ("과", "와"), "으로": ("으로", "로"), "이라": ("이라", "라"), "이었": ("이었", "였")}


def J(word: Any, tail: str) -> str:
    """말 끝소리에 맞는 조사를 붙인다 — J('4.6배', '은') → '4.6배는', J('3조 원', '으로') → '3조 원으로'."""
    w = str(word)
    ch = w.rstrip(")%”’\"' ")[-1:] if not w.endswith("%") else "트"          # % 는 '퍼센트'로 읽는다
    if "가" <= ch <= "힣":
        b = (ord(ch) - 0xAC00) % 28
        has, rieul = bool(b), b == 8
    elif ch in "0123456789":
        has, rieul = ch in _DIGIT_BATCHIM, _DIGIT_BATCHIM.get(ch) == "ㄹ"
    else:
        has, rieul = ch.lower() in "lmnr", ch.lower() in "lr"
    with_, without = _PAIRS[tail]
    if tail == "으로" and rieul:
        has = False
    return w + (with_ if has else without)


def amt(v: float | None, mkt: str | None) -> str:
    """큰돈을 읽기 쉽게 — 3.5조 원 · 5,988억 원 · 849억 달러."""
    if not ok(v):
        return "—"
    s, a = "-" if v < 0 else "", abs(v)
    unit = "원" if mkt == "KR" else "달러"
    if a >= 1e12:
        n = a / 1e12
        return f"{s}{n:,.0f}조 {unit}" if n >= 100 else f"{s}{n:,.1f}조 {unit}"
    if a >= 1e8:
        n = a / 1e8
        return f"{s}{n:,.1f}억 {unit}" if n < 10 else f"{s}{n:,.0f}억 {unit}"
    return f"{s}{a / 1e4:,.0f}만 {unit}"


def x_(v: float | None) -> str:
    """배수. 300배가 넘으면 '이익이 거의 없다'는 뜻일 뿐이라 자릿수를 늘어놓지 않는다(33,027배 → 300배 이상). 뒤에 붙는 조사는 fix 가 고친다."""
    return "—" if not ok(v) else "300배 이상" if v > 300 else f"{v:,.0f}배" if v >= 100 else f"{v:,.1f}배"


def up_(v: float) -> str:
    """제목에 쓰는 증감 — '+37%', 아주 크면 '18배'."""
    return f"{v / 100 + 1:.0f}배" if v >= 400 else p_(v, 0, True)


def p_(v: float | None, nd: int | None = None, sign: bool = False) -> str:
    if not ok(v):
        return "—"
    nd = (0 if abs(v) >= 10 else 1) if nd is None else nd
    if round(v, nd) == 0:
        return "0%"
    return f"{v:+,.{nd}f}%" if sign else f"{v:,.{nd}f}%"


def price(v: float | None, mkt: str | None) -> str:
    return "—" if not ok(v) else f"{v:,.0f}원" if mkt == "KR" else f"${v:,.2f}"


def years_text(days: list[str]) -> str:
    """'2023년' · '2023~2025년' · '2023년과 2025년'."""
    if not days:
        return ""
    if all(d[5:7] == "12" for d in days):
        ys = [int(d[:4]) for d in days]
        if len(ys) > 1 and ys[-1] - ys[0] == len(ys) - 1:
            return f"{ys[0]}~{ys[-1]}년" if len(ys) > 2 else f"{ys[0]}년과 {ys[1]}년"
        return "·".join(str(y) for y in ys) + "년"
    if len({d[5:7] for d in days}) == 1:                       # 3월 결산처럼 달이 같으면 해만 늘어놓는다
        ys = [int(d[:4]) for d in days]
        run = len(ys) > 2 and ys[-1] - ys[0] == len(ys) - 1
        return (f"{ys[0]}~{ys[-1]}년" if run else "·".join(str(y) for y in ys) + "년") + f" {int(days[0][5:7])}월 결산"
    return ", ".join(year_name(d) for d in days)


def grew(v: float) -> str:
    """성장률의 말 줄기 — '32% 늘' / '18% 줄' / 아주 크면 '4.8배로 늘'. 뒤에 '었습니다'·'었는데'·'어난'을 붙인다."""
    if v >= 150:
        return f"{v / 100 + 1:.1f}배로 늘"
    return f"{p_(v)} 늘" if v >= 0 else f"{p_(-v)} 줄"


def growing(v: float) -> str:
    """'32% 늘어나는' / '18% 줄어드는'."""
    return grew(v) + ("어나는" if v >= 0 else "어드는")


Finding = dict[str, Any]
# 금액 뒤 조사는 '원'에 맞춰 써 두고, '달러'가 오면 여기서 고친다(35억 달러은 → 35억 달러는)
_DOLLAR = re.compile(r"달러(으로|이라|이었|이며|은|을|과|이)(?=[ ,.]|$|서|고|습|던|지|다|는)")
_DOLLAR_TO = {"으로": "로", "이라": "라", "이었": "였", "이며": "며", "은": "는", "을": "를", "과": "와", "이": "가"}
_OVER = re.compile(r"(?<=배 이상)(지만|로|라|를|는|가|와|였)(?=[ ,.]|$|서|습|는데|고|다|지)")
_OVER_TO = {"지만": "이지만", "로": "으로", "라": "이라", "를": "을", "는": "은", "가": "이", "와": "과", "였": "이었"}


def fix(s: str) -> str:
    return _OVER.sub(lambda m_: _OVER_TO[m_[1]], _DOLLAR.sub(lambda m_: "달러" + _DOLLAR_TO[m_[1]], s))


# 합친 장부의 숫자를 읽을 때 덧붙이는 말(company_facts.MIXED)
DEBT_NOTE = {"fin": " 다만 고객의 할부를 대 주는 금융 자회사가 빌린 돈이 섞여 있어, 만들어 파는 일만 떼어 보면 빚은 이보다 적습니다.",
             "hold": " 다만 여러 상장 자회사의 빚을 통째로 더한 숫자라, 지주회사가 직접 진 빚은 이보다 적습니다."}
CASH_NOTE = {"hold": "여러 상장 자회사의 현금을 통째로 더한 숫자입니다. 이 회사 주주의 몫은 자회사 지분만큼이라 이보다 훨씬 적습니다."}


def F(kind: str, sal: float, tone: str, head: str, text: str, short: str = "") -> Finding:
    """사실 하나. sal: 이 회사에서 얼마나 두드러지나(클수록 먼저), tone: good|bad|flat, head: 제목으로 쓸 한 줄, text: 뜻까지 풀어 쓴 문장,
    short: 같은 카드의 앞 종목이 이미 이 이야기를 풀어 썼을 때 쓰는 짧은 문장(뜻 풀이를 되풀이하지 않는다). 비면 두 번째부터는 이 이야기를 쓰지 않는다."""
    return {"kind": kind, "sal": sal, "tone": tone, "head": fix(head), "text": fix(text).strip(), "short": fix(short).strip()}


def _say(pool: list[Finding], *kinds: str | bool | None) -> Finding | None:
    """떨어진 까닭 — 앞에서부터 이 회사에서 뽑힌 사실을 찾는다."""
    for k in kinds:
        x = next((x for x in pool if x["kind"] == k), None) if k else None
        if x:
            return x
    return None


def _bars(labels: list[str], vals: list, fmt: str, **kw: Any) -> dict[str, Any] | None:
    return {"t": "bars", "x": labels, "v": [None if not ok(v) else round(v, 4 if fmt != "amt" else 0) for v in vals], "f": fmt, **kw} if len(known(vals)) >= 2 else None


def _year_bars(f: dict, key: str, now: float | None, fmt: str, **kw: Any) -> dict[str, Any] | None:
    """해마다 막대 + 최근 1년. 최근 1년이 지난 결산과 같은 기간이면 덧붙이지 않는다."""
    labels, vals = [year_tick(d) for d in f["days"]], list(f[key])
    if ok(now) and f["t_end"] != f["days"][-1]:
        labels, vals = labels + ["최근 1년"], vals + [now]
    return _bars(labels, vals, fmt, mkt=f["mkt"], **kw)


# ── 그레이엄 ─────────────────────────────────────────────────────────────
def graham(f: dict, ctx: dict) -> dict[str, Any] | None:
    n, cap, m = f["n"], ctx.get("cap", {}).get("graham", 15.0), f["mkt"]
    if n < 3 or not ok(f["avg_ni"], f["core_per"], f["pbr"]):
        return None
    avg, now, peak, loss = f["avg_per"], f["core_per"], f["peak"], f["loss_days"]
    pool: list[Finding] = []
    if f["oneoff"]:
        pool.append(F("oneoff", 98, "bad", f"PER {x_(f['per'])}의 상당 부분은 한 번뿐인 이익 — 본업으로는 {x_(now)}",
                      f"최근 1년 순이익 {amt(f['t_ni'], m)}은 영업이익 {amt(f['t_op'], m)}보다도 많습니다. 자산을 판 돈처럼 되풀이되지 않는 이익이 섞였다는 뜻이라, "
                      f"본업에서 번 것만으로 다시 나누면 PER은 {x_(f['per'])}가 아니라 {x_(now)}입니다.",
                      f"여기도 한 번뿐인 이익이 섞였습니다. 본업만으로는 PER {x_(now)}입니다."))
    if loss:
        pool.append(F("loss", 90, "bad", f"{J(years_text(loss), '은')} 적자 — " + ("값은 싸도 안정성에서 걸린다" if now <= cap else "값도 안정성도 그의 기준 밖이다"),
                      f"{J(years_text(loss), '은')} 적자였습니다. 그레이엄은 적자가 없었던 회사만 방어적인 투자자에게 권했습니다.", f"{J(years_text(loss), '은')} 적자였습니다."))
    if ok(avg, peak):
        room = (1 - avg / cap) * 100
        if peak >= 1.6 and avg <= cap:
            pool.append(F("avg", 92, "good", f"이익이 평소로 돌아가도 PER {x_(avg)}",
                          f"지금 이익은 {n}년 평균의 {peak:.1f}배입니다. 그래서 PER {x_(now)}를 그대로 믿지 않고 평균 이익({amt(f['avg_ni'], m)})으로 다시 나누면 {x_(avg)}입니다. "
                          f"상한 {x_(cap)}까지 {p_(room, 0)}가 남아, 이익이 평소로 돌아가도 비싸게 산 값이 되지 않습니다.",
                          f"지금 이익이 평균의 {peak:.1f}배로 좋은 때라, 평균 이익({amt(f['avg_ni'], m)})으로 나눈 PER {x_(avg)}를 봐야 합니다. 그래도 상한 아래입니다."))
        elif peak >= 1.6:
            total, bad = sum(known(f["ni"])), J(years_text(loss), "은") if loss else ""
            if loss and peak >= 8:
                pool.append(F("avg", 96, "bad", f"{n}년 동안 번 돈을 모두 더해도 {amt(total, m)}", f"PER {x_(now)}는 가장 좋은 최근 1년 이익({amt(f['core_ni'], m)})으로 나눈 숫자입니다. {bad} 적자라, 지난 {n}번의 결산을 모두 더하면 {amt(total, m)}밖에 남지 않습니다. 그레이엄은 한 해의 좋은 이익이 아니라 여러 해의 평균에 값을 매겼습니다.", f"지난 {n}년 번 돈을 모두 더해도 {amt(total, m)}뿐입니다."))
            else:
                pool.append(F("avg", 96, "bad", f"싸 보이는 건 이익이 평소의 {peak:.1f}배라서 — 보통 해라면 PER {x_(avg)}" if now <= cap * 1.2 else f"이익이 좋은 해인데도 PER {x_(now)}, 보통 해라면 {x_(avg)}",
                          f"PER {x_(now)}는 이익이 {n}년 평균의 {peak:.1f}배일 때의 숫자입니다. 평균 이익({amt(f['avg_ni'], m)})으로 나누면 {x_(avg)}라, "
                          + (f"이익이 보통 해로 돌아가는 순간 상한 {x_(cap)}를 넘습니다." if now <= cap else f"가장 좋은 때의 숫자로도 넘던 상한 {x_(cap)}에서 더 멀어집니다."), f"평균 이익으로 나누면 PER {x_(avg)}라 상한을 넘습니다."))
        elif peak < .7:
            pool.append(F("avg", 88, "good" if avg <= cap else "flat", f"이익이 평소의 {p_(peak * 100, 0)}로 줄어든 때의 값",
                          f"지금 이익은 {n}년 평균의 {p_(peak * 100, 0)}까지 내려와 있습니다. 그래서 PER이 {x_(now)}로 보이지만, 평균 이익으로 돌아가면 {x_(avg)}입니다. "
                          + ("나쁜 해의 숫자로 봐도 상한 안입니다." if now <= cap else "회복이 온다는 전제가 있어야 싼값입니다."),
                          f"이익이 평균의 {p_(peak * 100, 0)}로 내려온 때의 PER이 {x_(now)}, 평균으로 돌아가면 {x_(avg)}입니다."))
        elif avg > cap:
            pool.append(F("avg", 86, "bad", f"평균 이익으로 재면 PER {x_(avg)} — 상한 {x_(cap)}를 넘는다", f"{n}년 평균 이익으로 나눈 PER은 {x_(avg)}입니다. 국채 금리를 감안한 그레이엄의 상한 {x_(cap)}를 넘어, 회사가 나빠서가 아니라 값이 비싸서 지나칩니다.",
                          f"평균 이익 기준 PER {x_(avg)}로 상한 {x_(cap)}를 넘습니다."))
        else:
            pool.append(F("avg", 72, "good", f"{n}년 평균 이익으로 다시 재도 PER {x_(avg)}",
                          f"지금 이익은 {n}년 평균과 비슷합니다({peak:.1f}배). 평균 이익으로 나눠도 PER {x_(avg)}라, 한 해 반짝 좋아서 싸 보이는 것이 아닙니다.",
                          f"평균 이익으로 나눈 PER도 {x_(avg)}로 지금({x_(now)})과 큰 차이가 없습니다."))
    if ok(f["min_per"]) and not loss:
        good = f["min_per"] <= cap
        pool.append(F("worst", 84 if good and (peak or 0) >= 1.3 else 60, "good" if good else "flat", f"가장 나빴던 해의 이익으로 쳐도 PER {x_(f['min_per'])}" if good
                      else f"가장 나빴던 해 이익이 되풀이되면 PER {x_(f['min_per'])}",
                      f"{n}년 가운데 가장 나빴던 {year_name(f['min_day'])}의 순이익은 {amt(f['min_ni'], m)}이었습니다. 앞으로 해마다 그만큼만 번다고 쳐도 PER {x_(f['min_per'])}"
                      + ("라 상한 안에 듭니다." if good else f"입니다. 상한 {x_(cap)}를 넘으니, 나쁜 해가 길어지면 싼값이 아니게 됩니다."),
                      f"가장 나빴던 {year_name(f['min_day'])} 이익({amt(f['min_ni'], m)})으로 치면 PER {x_(f['min_per'])}입니다."))
    nc = C.div(f["ncav"], f["mcap"])
    if ok(nc) and nc >= .25:
        pool.append(F("ncav", 93 if nc >= .67 else 70, "good", f"공장과 땅을 0원으로 쳐도 시가총액의 {p_(nc * 100, 0)}가 남는다",
                      f"1년 안에 현금이 될 자산에서 모든 빚을 빼도 {J(amt(f['ncav'], m), '이')} 남습니다. 시가총액의 {p_(nc * 100, 0)}입니다. "
                      + ("그레이엄이 가장 좋아한 '공장은 덤으로 얹어 주는 값'에 해당합니다." if nc >= .67 else "공장·땅·브랜드는 셈에 넣지도 않은 숫자입니다."),
                      f"유동자산에서 모든 빚을 뺀 돈이 {amt(f['ncav'], m)}, 시가총액의 {p_(nc * 100, 0)}입니다."))
    if ok(f["cr"]):
        c = f["cr"] * 100
        if c >= 200:
            pool.append(F("cr", 52, "good", f"당장 갚을 빚의 {f['cr']:.1f}배를 쥐고 있다",
                          f"1년 안에 갚을 빚 100원에 1년 안에 쓸 수 있는 자산이 {c:,.0f}원 있습니다. 그레이엄이 요구한 200원을 채웁니다.", f"유동비율은 {c:,.0f}%로 기준을 채웁니다."))
        elif c < 100:
            pool.append(F("cr", 74, "bad", f"급히 갚을 빚 100원에 쓸 수 있는 돈은 {c:,.0f}원",
                          f"1년 안에 갚을 빚 100원에 바로 쓸 수 있는 자산은 {c:,.0f}원뿐입니다. 그레이엄의 기준(200원)에 한참 모자라, 돈줄이 막히는 해에 가장 먼저 흔들릴 대목입니다.", f"유동비율이 {c:,.0f}%라 급한 빚을 덮지 못합니다."))
        else:
            pool.append(F("cr", 48, "flat", f"유동비율 {c:,.0f}% — 기준 200%에는 못 미친다",
                          f"1년 안에 갚을 빚 100원에 바로 쓸 수 있는 자산이 {c:,.0f}원입니다. 급한 빚은 덮지만 그레이엄이 요구한 200원에는 모자랍니다.", f"유동비율 {c:,.0f}%로 기준 200%에는 못 미칩니다."))
    ni = known(f["ni"])
    if len(ni) >= 3 and all(b < a for a, b in zip(ni, ni[1:])) and ni[0] > 0:
        back = ok(f["core_ni"]) and f["core_ni"] > ni[-1] * 1.15
        pool.append(F("decline", 78, "flat" if back else "bad", f"순이익이 {len(ni) - 1}년 내리 줄었다" + (" — 올해 처음 되돌아섰다" if back else ""),
                      f"순이익이 {year_name(f['days'][0])} {amt(ni[0], m)}에서 {year_name(f['days'][-1])} {amt(ni[-1], m)}까지 해마다 줄었습니다. "
                      + (f"최근 1년은 {amt(f['core_ni'], m)}으로 되돌아섰지만, 한 해로 추세가 바뀌었다고 보기는 이릅니다." if back else "싼 데는 이유가 있을 수 있다는 신호입니다."),
                      f"순이익이 {amt(ni[0], m)}에서 {amt(ni[-1], m)}까지 해마다 줄었" + (f"다가 최근 1년 {amt(f['core_ni'], m)}으로 되돌아섰습니다." if back else "습니다.")))
    if f["div_years"] == n and ok(f["payout"]):
        over = f["payout"] > 1
        share = p_(f["payout"] * 100, 0) if f["payout"] < 3 else f"{f['payout']:.0f}배"
        pool.append(F("div", 66 if over else 46, "bad" if over else "good", f"번 돈의 {share}를 배당했다" if over else f"{n}년 거르지 않은 배당, 번 돈의 {p_(f['payout'] * 100, 0)}",
                      f"{n}년 동안 한 해도 거르지 않고 배당했습니다. 합치면 번 돈의 {share}"
                      + ("라, 이대로면 배당을 이어 가기 어렵습니다." if over else "라 이익이 줄어도 이어 갈 여유가 있습니다." if f["payout"] < .5 else "입니다."),
                      f"배당은 {n}년 연속, 번 돈의 {share}입니다."))
    if ok(f["debt_years"]) and f["debt_years"] >= 6:
        long = f["debt_years"] > 40
        pool.append(F("debt", 56 if f["mixed"] else 68, "flat" if f["mixed"] else "bad", "빌린 돈은 40년 치 이익이 넘는다" if long else f"빌린 돈이 {f['debt_years']:.0f}년 치 이익",
                      f"빌린 돈 {amt(f['debt'], m)}은 평균 순이익으로 " + ("40년을 모아도 갚지 못합니다." if long else f"{f['debt_years']:.0f}년을 모아야 갚습니다.") + DEBT_NOTE.get(f["mixed"], " 싼 주가의 일부는 이 빚 때문입니다.")))
    grew = None
    if len(ni) == n and n >= 4:
        a, b = mean(ni[:2]), mean(ni[-2:])
        grew = C.growth(a, b)
    checks = [("적자 없는 해", f"{n - len(loss)}/{n}년", not loss),
              (f"평균 이익 PER {cap:.0f}배 이하", x_(avg) if avg else "계산 불가", bool(avg and avg <= cap)),
              ("PBR 1.5배 이하", f"{f['pbr']:.2f}배", f["pbr"] <= 1.5),
              ("유동비율 200%", p_(f["cr"] * 100, 0) if ok(f["cr"]) else "해당 없음", None if not ok(f["cr"]) else f["cr"] >= 2),
              ("해마다 배당", f"{f['div_years']}/{n}년", f["div_years"] == n),
              ("이익이 자랐나", p_(grew, 0, True) if ok(grew) else "비교 불가", None if not ok(grew) else grew > 0)]
    fair = f["price"] * math.sqrt(22.5 / (avg * f["pbr"])) if ok(avg) and f["pbr"] > 0 else None
    lines = [("평균 이익으로 구한 그레이엄 수", price(fair, m))] if fair else []
    lines += [("안전마진 1/3을 남긴 값", price(fair * 2 / 3, m))] if fair else []
    score = sum(12 if c[2] else 0 for c in checks) + (min((1 - avg / cap) * 60, 50) if ok(avg) and avg <= cap else -40) - 25 * len(loss)
    return {"pool": pool, "checks": checks, "lines": lines, "score": score, "gate": not loss and ok(avg) and avg <= cap, "no": _say(pool, "oneoff", "loss", "avg"),
            "chart": _year_bars(f, "ni", f["core_ni"], "amt", title="해마다 순이익" + ("(최근 1년은 본업 기준)" if f["oneoff"] else ""), line=f["avg_ni"], line_t=f"평균 {n}년")}


# ── 버핏 ────────────────────────────────────────────────────────────────
def one_dollar(f: dict) -> tuple[float, float] | None:
    """(남긴 이익, 1원이 시가총액 몇 원이 됐나) — 첫 결산일부터 지금까지."""
    if not f.get("px") or f["n"] < 3:
        return None
    k = C.month_at(f["months"], f["days"][0])
    if k is None or not ok(f["px"][k]):
        return None
    kept = sum(known(f["ni"][1:])) - (f["paid"] + f["bought"]) * (f["n"] - 1) / f["n"]
    then = f["mcap"] * f["px"][k] / f["price"]
    if ok(f["share_chg"]):
        then /= 1 + f["share_chg"] / 100
    return (kept, (f["mcap"] - then) / kept) if kept > then * .08 else None


def buffett(f: dict, ctx: dict) -> dict[str, Any] | None:
    n, m, y10 = f["n"], f["mkt"], ctx.get("y10")
    roe = known(f["roe"])
    if n < 3 or len(roe) < 3:
        return None
    lo, hi, lo_day = min(roe), max(roe), f["days"][f["roe"].index(min(roe))]
    over = sum(1 for v in roe if v >= 15)
    pool: list[Finding] = []
    thin = mean(known(f["roic"])) if known(f["roic"]) else None
    if lo > 60:
        pool.append(F("roe", 80, "flat", f"ROE {p_(lo)} — 실력보다 얇은 자본이 만든 숫자", f"ROE가 {n}년 내내 {p_(lo)}를 넘었지만, 자사주를 많이 사들이거나 배당을 넉넉히 해 주인 돈(자본)이 거의 남지 않은 회사에서 나오는 숫자입니다. "
                      + (f"빚까지 합친 돈 100원으로 재면 해마다 {thin:.0f}원이라, 그쪽이 이 회사의 진짜 실력입니다." if ok(thin) and thin < 200 else "버핏도 이런 회사는 ROE 말고 해마다 남는 현금으로 봅니다."), f"ROE {p_(lo)}는 자본이 얇아 부풀려진 숫자입니다."))
    elif lo >= 15:
        pool.append(F("roe", 88, "good", f"{n}년 내내 ROE 15% 위 — 가장 낮은 해가 {p_(lo)}",
                      f"주인 돈 100원으로 버는 돈이 가장 나빴던 {year_name(lo_day)}에도 {lo:.0f}원이었습니다. 한 해 잘한 것이 아니라 {n}년을 이어 온 실력입니다.", f"ROE는 가장 낮은 해({year_name(lo_day)})에도 {p_(lo)}였습니다."))
    elif lo < 8:
        pool.append(F("roe", 94, "bad", f"ROE가 {p_(lo)}에서 {p_(hi)}까지 — 해마다 다른 회사" if lo > -60 else f"{year_name(lo_day)}에는 손실이 주인 돈보다 컸다" if lo <= -100 else f"{year_name(lo_day)}에는 손실이 주인 돈을 거의 다 삼켰다",
                      (f"ROE가 {year_name(lo_day)}에는 {p_(lo)}였습니다. " if lo > -60 else f"{year_name(lo_day)}의 손실은 주인 돈(자본)의 " + (f"{-lo / 100:.1f}배였습니다. " if lo <= -100 else f"{p_(-lo, 0)}였습니다. ")) + (f"지금의 {p_(f['t_roe'])}만 보면 훌륭하지만" if (f["t_roe"] or 0) >= 15 else f"지금은 {p_(f['t_roe'])}이지만" if (f["t_roe"] or 0) >= 5 else f"지금은 {p_(f['t_roe'])}로 더 낮고" if ok(f["t_roe"]) and f["t_roe"] < lo else f"지금도 {p_(f['t_roe'])}이고" if ok(f["t_roe"]) else "지금도 숫자가 잡히지 않고") + f", 버핏이 찾는 것은 10년 뒤를 짐작할 수 있는 사업입니다. "
                      f"{n}년 가운데 15%를 넘긴 해는 {over}번입니다.", f"ROE가 {year_name(lo_day)}에는 {p_(lo)}까지 내려갔습니다."))
    else:
        pool.append(F("roe", 70, "flat", f"ROE {p_(lo)}~{p_(hi)} — 15%를 넘긴 해는 {over}번",
                      f"ROE는 {p_(lo)}~{p_(hi)} 사이였고 15%를 넘긴 해는 {n}년 가운데 {over}번입니다. 나쁜 회사는 아니지만 '늘 뛰어난 회사'라고 부르기에는 한두 해가 모자랍니다.", f"ROE는 {p_(lo)}~{p_(hi)} 사이, 15%를 넘긴 해가 {over}번입니다."))
    od = one_dollar(f)
    if od and od[1] > 30:                                       # 남긴 돈이 적은데 값만 크게 뛰었다 — 시험의 뜻이 없다
        pool.append(F("dollar", 72, "flat", f"몸값이 남긴 이익의 {od[1]:.0f}배로 뛰었다 — 실적보다 기대", f"{year_name(f['days'][0])} 뒤로 회사에 남긴 이익은 {amt(od[0], m)}뿐인데 시가총액은 그 {od[1]:.0f}배가 불었습니다. 남긴 돈의 성과가 아니라 시장의 기대가 만든 값입니다."))
    elif od:
        kept, k = od
        pool.append(F("dollar", 90 if k >= 3 or k < 0 else 78, "good" if k >= 1 else "bad",
                      f"남긴 이익 1원이 시가총액 {k:.1f}원이 됐다" if k > 0 else f"이익을 {amt(kept, m)} 남겼는데 시가총액은 줄었다",
                      f"{year_name(f['days'][0])} 뒤로 배당·자사주로 돌려주지 않고 회사에 남긴 이익이 {amt(kept, m)}입니다. "
                      + (f"그 사이 시가총액은 남긴 돈의 {k:.1f}배만큼 불었습니다. " + one_of(f, "남긴 돈이 제값을 했습니다.", "주주에게 돌려주지 않은 까닭이 숫자로 설명됩니다.", "회사가 그 돈을 주주보다 잘 굴렸다는 뜻입니다.") if k >= 1 else
                         f"그 사이 시가총액은 남긴 1원마다 {k:.1f}원 느는 데 그쳤습니다. 배당으로 돌려주는 편이 주주에게 나았다는 뜻입니다." if k > 0 else
                         "그런데 시가총액은 오히려 줄었습니다. 시장이 틀렸거나, 남긴 돈이 제값을 못 했거나 둘 중 하나입니다."),
                      f"남긴 이익 {amt(kept, m)}은 1원마다 시가총액 {k:.1f}원이 됐습니다." if k > 0 else f"남긴 이익 {amt(kept, m)}은 아직 시가총액으로 돌아오지 않았습니다."))
    own, last_own, oy = mean(f["owner"]), next((v for v in reversed(f["owner"]) if ok(v)), None), None
    if ok(own) and not f["fin"]:
        fast = ok(last_own) and own > 0 and last_own > own * 1.5      # 빨리 크는 회사는 여러 해 평균이 지금을 너무 낮게 말한다
        base, when = (last_own, "지난 결산 기준") if fast else (own, f"{n}년 평균")
        oy = base * f["own"] / f["mcap"] * 100
        if base <= 0:
            pool.append(F("owner", 91, "bad", f"주인에게 남는 현금이 {when} {amt(base, m)}", f"설비를 유지하는 데 드는 돈을 빼면 {when}으로 주인에게 남는 현금이 없습니다({amt(base, m)}). 장부의 이익과 통장의 돈이 다릅니다.", f"주인 몫 현금은 {when} {amt(base, m)}으로 마이너스입니다."))
        elif f["mixed"] == "hold":
            pool.append(F("owner", 60, "flat", f"합친 장부의 현금 {amt(base, m)}은 모두 이 회사 것이 아니다", f"설비를 유지하는 돈을 빼고 남는 현금이 {when} {amt(base, m)}입니다. " + CASH_NOTE["hold"]))
        elif ok(y10) and oy > y10 and ok(f["conv"]) and f["conv"] < .5 and f["mixed"] != "fin":
            pool.append(F("owner", 78, "flat", f"장부로는 값의 {p_(oy, 1)}가 남는데, 통장은 다르게 말한다", f"장부로 계산한 주인 몫 현금은 {when} {amt(base, m)}, 시가총액의 {p_(oy, 1)}입니다. 그런데 {n}년 동안 실제로 들어온 영업현금은 " + (f"장부 이익 100원마다 {f['conv'] * 100:.0f}원뿐이라" if f["conv"] > 0 else "오히려 마이너스라") + ", 이 숫자를 그대로 믿기 어렵습니다."))
        elif ok(y10):
            good = oy > y10
            pool.append(F("owner", 80 if good else 86, "good" if good else "bad",
                          f"주인 몫 현금이 값의 {p_(oy, 1)} — 국채 {p_(y10, 1)}보다 {'낫다' if good else '못하다'}",
                          f"설비를 유지하는 돈을 빼고 주인이 가져갈 수 있는 현금은 {when} {amt(base, m)}, 시가총액의 {p_(oy, 1)}입니다. "
                          + (f"가만히 있어도 받는 국채 이자({p_(y10, 1)})보다 많으니, 이익이 전혀 늘지 않아도 국채보다 낫습니다." if good else
                             f"국채 이자({p_(y10, 1)})에도 못 미쳐, 이익이 앞으로 크게 는다는 전제가 있어야 맞는 값입니다."),
                          f"주인 몫 현금은 {when} {amt(base, m)}, 시가총액의 {p_(oy, 1)}로 국채({p_(y10, 1)})보다 {'많습니다' if good else '적습니다'}."))
    if ok(f["reinvest"]) and not f["fin"]:
        c = f["reinvest"] * 100
        if c <= 25:
            pool.append(F("light", 74, "good", f"번 현금 100원에서 설비에 드는 돈은 {c:.0f}원", f"영업으로 들어온 현금 100원 가운데 설비에 다시 들어간 돈은 {c:.0f}원뿐입니다. 나머지를 배당·인수·자사주에 마음대로 쓸 수 있는 가벼운 사업입니다.", f"번 현금 가운데 설비로 다시 나간 몫은 {c:.0f}%뿐입니다."))
        elif c >= 100:
            pool.append(F("light", 84, "bad", f"설비에 넣은 돈이 번 현금의 {c / 100:.1f}배" if c < 1000 else "번 현금으로는 설비투자를 감당하지 못한다", f"{n}년 동안 영업으로 들어온 현금은 {amt(sum(known(f['ocf'])), m)}인데 설비에는 {amt(-sum(known(f['capex'])), m)}을 썼습니다. 모자란 돈은 빌리거나 주식을 찍어 메워야 하니, 주인 손에 쥐이는 돈은 아직 없습니다.", "설비에 쓴 돈이 번 현금보다 많습니다."))
        elif c >= 70:
            pool.append(F("light", 82, "bad", f"번 현금 100원 가운데 {c:.0f}원을 설비에 다시 넣는다", f"영업으로 들어온 현금 100원 가운데 {c:.0f}원이 설비로 다시 나갔습니다. 멈추면 뒤처지는 사업이라, 이익이 나도 주인 손에 쥐이는 돈은 적습니다.", f"번 현금의 {c:.0f}%가 설비로 다시 나갔습니다."))
    if ok(f["opm_min"], f["opm_max"]) and not f["fin"] and f["opm_max"] - f["opm_min"] <= max(3.5, f["opm_max"] * .15) and f["opm_min"] > 8:
        pool.append(F("margin", 79, "good", f"영업이익률이 {p_(f['opm_min'])}~{p_(f['opm_max'])} 안에서만 움직였다",
                      f"{n}년 동안 영업이익률이 {p_(f['opm_min'])}에서 {p_(f['opm_max'])} 사이에만 머물렀습니다. 원가가 올라도 값을 올려 받을 수 있는 회사에서 나오는 모습이라, 버핏이 말하는 해자의 흔적입니다.", f"영업이익률은 {p_(f['opm_min'])}~{p_(f['opm_max'])}로 거의 흔들리지 않았습니다."))
    if ok(f["share_chg"]) and f["share_chg"] <= -4:
        pool.append(F("buyback", 71, "good", f"주식 수를 {p_(-f['share_chg'])} 줄였다", f"{n - 1}년 사이 주식 수가 {p_(-f['share_chg'])} 줄었습니다. 가만히 들고만 있어도 내 몫이 그만큼 커졌습니다.", f"주식 수를 {n - 1}년 사이 {p_(-f['share_chg'])} 줄였습니다."))
    if ok(f["debt_years"]):
        d = f["debt_years"]
        if d >= 5:
            t = f"{d:.0f}년" if d <= 40 else "40년 넘게"
            pool.append(F("debt", 58 if f["mixed"] else 73, "flat" if f["mixed"] else "bad", f"빌린 돈을 갚는 데 {t}" + (" 걸린다" if d > 40 else ""), f"빌린 돈 {amt(f['debt'], m)}을 평균 순이익으로 모두 갚으려면 {t}{'' if d > 40 else '이'} 걸립니다. 버핏이 편하게 여긴 것은 서너 해입니다." + DEBT_NOTE.get(f["mixed"], ""), f"빚을 갚는 데 평균 이익으로 {t}{'' if d > 40 else '이'} 걸립니다."))
        elif ok(f["net_cash"]) and f["net_cash"] > 0:
            pool.append(F("debt", 55, "good", f"빚을 다 갚고도 현금 {amt(f['net_cash'], m)}", f"빌린 돈을 모두 갚아도 현금이 {amt(f['net_cash'], m)} 남습니다. 나쁜 해가 와도 남에게 손 벌릴 일이 없습니다.", f"빚을 갚고 남는 현금이 {amt(f['net_cash'], m)}입니다."))
    if ok(f["core_per"]) and f["core_per"] >= 22:
        g = implied_growth(f["core_per"])
        pool.append(F("price", 76, "flat", f"지금 값은 이익이 해마다 {p_(g, 0)}씩 느는 것을 전제한다",
                      f"PER {x_(f['core_per'])}에 사서 해마다 9%를 벌려면(10년 뒤 PER 15배에 판다고 치고) 이익이 해마다 {p_(g, 0)}씩 늘어야 합니다. "
                      + (f"지난 {f['span']:.0f}년의 성장률은 {p_(f['ni_cagr'], 0)}였습니다." if ok(f["ni_cagr"]) else ""),
                      f"PER {x_(f['core_per'])}는 이익이 10년 동안 해마다 {p_(g, 0)}씩 는다는 전제의 값입니다."))
    if lo >= 10 and mean(roe) < 15:
        pool.append(F("roeavg", 87, "bad", f"{n}년 평균 ROE {p_(mean(roe))} — 뛰어난 사업의 문턱을 못 넘는다", f"한 해 한 해는 나쁘지 않지만 {n}년 평균 ROE가 {p_(mean(roe))}로, 버핏이 뛰어난 사업의 문턱으로 본 15%에 못 미칩니다.", f"{n}년 평균 ROE가 {p_(mean(roe))}입니다."))
    checks = [("ROE 15% 넘긴 해", f"{over}/{len(roe)}년", over == len(roe) if lo < 15 else True),
              ("주인 몫 현금 > 국채", p_(oy, 1) if ok(oy) else "해당 없음", None if not ok(oy, y10) else oy > y10),
              ("남긴 1원의 성과", f"{od[1]:.1f}원" if od else "계산 불가", None if not od else od[1] >= 1),
              ("빚 갚는 햇수 4년 이하", "해당 없음" if f["fin"] else f"{f['debt_years']:.1f}년" if ok(f["debt_years"]) else "계산 불가", None if not ok(f["debt_years"]) else f["debt_years"] <= 4),
              ("설비에 드는 현금 50% 이하", "해당 없음" if not ok(f["reinvest"]) else p_(f["reinvest"] * 100, 0), None if not ok(f["reinvest"]) else f["reinvest"] <= .5)]
    score = min(mean(roe), 45) + min(lo, 30) + (min(oy, 12) * 2 if ok(oy) else 0) + (min(max(od[1], -1), 4) * 3 if od else 0) - max(0, (f["core_per"] or 40) - 18)
    lines = [("ROE가 이 선 아래로 두 해면 다시 본다", "15%")]
    if ok(own, oy, y10) and own > 0:
        fair = f["price"] * oy / y10
        lines.insert(0, ("주인 몫 현금이 국채와 같아지는 값", price(fair, m)))
    return {"pool": pool, "checks": checks, "lines": lines, "score": score, "gate": lo >= 10 and mean(roe) >= 15 and (own is None or own > 0), "no": _say(pool, lo < 10 and "roe", "roeavg", "owner", "roe"),
            "chart": _year_bars(f, "roe", f["t_roe"], "pct", title="해마다 ROE — 주인 돈 100원으로 번 돈", line=15, line_t="기준 15%")}


# ── 멍거 ────────────────────────────────────────────────────────────────
def munger(f: dict, ctx: dict) -> dict[str, Any] | None:
    n, m = f["n"], f["mkt"]
    opm = known(f["opm"])
    if n < 3 or f["fin"] or len(opm) < 3 or not ok(f["t_op"], f["t_rev"]):
        return None
    lo = min(opm)
    lo_day = f["days"][f["opm"].index(lo)]
    now = f["t_opm"]
    pool: list[Finding] = []
    paths: list[tuple[str, str, bool | None]] = []                 # (길, 값, 닫혔나)
    # ① 빚
    stress = f["t_rev"] * min(lo, now) / 100                        # 가장 나빴던 이익률이 지금 매출에 되풀이되면
    if ok(f["net_cash"]) and f["net_cash"] >= 0:
        paths.append(("빚", "순현금", True))
        pool.append(F("debt", 56, "good", f"갚을 빚보다 현금이 {amt(f['net_cash'], m)} 많다", f"빚보다 현금이 {amt(f['net_cash'], m)} 많습니다. 아무리 나쁜 해가 와도 은행이 회사의 운명을 정하는 일은 없습니다.", f"빚보다 현금이 {amt(f['net_cash'], m)} 많습니다."))
    elif ok(f["t_cover"]):
        c = f["t_cover"]
        paths.append(("빚", f"이자의 {c:,.0f}배 번다" if c >= 1 else "이자도 못 번다", c >= 5))
        if c < 5:
            pool.append(F("debt", 90, "bad", f"번 돈이 이자의 {c:.1f}배뿐", f"영업이익이 내야 할 이자의 {c:.1f}배뿐입니다. 이익이 조금만 줄어도 은행이 회사의 주인이 됩니다.", f"번 돈이 이자의 {c:.1f}배뿐입니다."))
    else:
        paths.append(("빚", "자료 없음", None))
    # ② 이익률이 무너진다
    keep = lo / now if now else 0
    lossy = J(years_text(f["loss_days"]), "은") if f["loss_days"] else "최근 1년은" if ok(f["t_ni"]) and f["t_ni"] <= 0 else ""
    if min(lo, now) < -100:
        paths.append(("이익률", "매출보다 큰 손실", False))
        pool.append(F("stress", 95, "bad", "파는 것보다 쓰는 돈이 더 많았던 회사", "영업손실이 매출보다 컸던 해가 있습니다. 이익률로 견디는 힘을 잴 단계가 아니라, 제품이 팔리기 전에 돈이 먼저 떨어지지 않는지를 봐야 합니다.", "영업손실이 매출보다 컸던 해가 있습니다."))
    elif now <= min(lo, 0) or now <= 0 < lo:
        paths.append(("이익률", f"{p_(now)}까지 갔다", False))
        pool.append(F("stress", 95, "bad", f"지금이 가장 나쁜 때 — 영업이익률 {p_(now)}", (f"최근 1년 영업이익률은 {p_(now)}로, 지난 {n}번의 결산 가운데 가장 나빴던 {year_name(lo_day)}({p_(lo)})보다도 나쁩니다. " if lo - now > .1 else f"가장 최근 영업이익률 {p_(now)}가 지난 {n}번의 결산을 통틀어 가장 나쁩니다. ") + f"바닥이 어디인지 아직 숫자로 확인되지 않았습니다.", f"최근 1년 영업이익률({p_(now)})이 지난 {n}년의 가장 나쁜 해보다 낮습니다."))
    elif lo <= 0:
        paths.append(("이익률", f"{p_(lo)}까지 갔다", False))
        pool.append(F("stress", 95, "bad", f"{year_name(lo_day)} 이익률 {p_(lo)}가 되풀이되면 {amt(-stress, m)} 적자",
                      f"가장 나빴던 {year_name(lo_day)}의 영업이익률은 {p_(lo)}였습니다. " + (f"지금 매출에 그 이익률이 되풀이되면 {amt(f['t_op'], m)} 흑자가 {amt(-stress, m)} 적자로 바뀝니다. " if f["t_op"] > 0 else f"지금도 {amt(-f['t_op'], m)} 적자인데, 그 이익률이 되풀이되면 적자가 {J(amt(-stress, m), '으로')} 불어납니다. ")
                      + one_of(f, "'좋은 회사인가'보다 '지금이 좋은 때인가'를 먼저 물어야 하는 회사입니다.", "가장 좋은 해의 숫자로 값을 매기면 안 되는 까닭이 여기 있습니다.", "그 해가 다시 와도 버틸 돈이 있는지부터 봐야 합니다."), f"{year_name(lo_day)} 이익률({p_(lo)})이 되풀이되면 {amt(-stress, m)} 적자입니다."))
    elif keep < .6:
        paths.append(("이익률", f"{p_(lo)}까지 갔다", False))
        pool.append(F("stress", 88, "bad", f"나쁜 해에는 이익이 {p_((1 - keep) * 100, 0)} 줄었던 회사",
                      f"{year_name(lo_day)}의 영업이익률은 {p_(lo)}, 지금은 {p_(now)}입니다. 그때의 이익률로 돌아가면 영업이익이 {amt(f['t_op'], m)}에서 {amt(stress, m)}으로 {p_((1 - keep) * 100, 0)} 줄어듭니다.", f"{year_name(lo_day)} 이익률({p_(lo)})로 돌아가면 이익이 {p_((1 - keep) * 100, 0)} 줄어듭니다."))
    elif now < lo * .8:
        paths.append(("이익률", f"{p_(now)}까지 갔다", now >= 8))
        pool.append(F("stress", 88, "bad", f"지금 이익률 {p_(now)}, 지난 {n}년의 가장 나쁜 해보다 낮다", f"최근 1년 영업이익률 {p_(now)}는 지난 {n}번의 결산 가운데 가장 낮았던 {year_name(lo_day)}의 {p_(lo)}보다도 아래입니다. '나쁜 해를 견뎠다'가 아니라 나쁜 해가 지금 진행 중입니다.", f"최근 1년 이익률({p_(now)})이 지난 {n}년의 가장 나쁜 해({p_(lo)})보다 낮습니다."))
    elif lossy:
        paths.append(("이익률", f"바닥이 {p_(lo)}" if lo >= 8 else f"{p_(lo)}까지 갔다", lo >= 8))
        pool.append(F("stress", 84, "flat" if lo >= 8 else "bad", f"영업은 흑자인데 {lossy} 순손실", f"영업으로는 가장 나쁜 해에도 100원어치 팔아 {lo:.0f}원을 남겼지만 {lossy} 순손실이었습니다. " + ("인수한 회사의 값을 장부에서 깎았거나 한 번에 떨어낸 비용일 때가 많습니다. 되풀이될 일인지부터 확인할 대목입니다." if lo >= 8 else
                      "이자와 세금, 한 번에 떨어낸 비용까지 치르기에는 남기는 돈이 얇다는 뜻입니다."), f"영업은 흑자지만 {lossy} 순손실이었습니다."))
    elif lo < 4 and f["drop_now"] >= 25 or lo < 8 and f["drop_now"] >= 50:
        paths.append(("이익률", f"{p_(lo)}까지 갔다", False))
        pool.append(F("stress", 82, "flat", f"100원 팔아 {lo:.0f}원 남긴 해도 있었다", f"이익률이 가장 낮았던 {year_name(lo_day)}에는 100원어치 팔아 {lo:.0f}원을 남겼습니다. 이렇게 얇은 장사는 원가가 조금만 올라도 크게 흔들립니다. 순이익이 가장 좋았을 때보다 {p_(min(f['drop_now'], 100), 0)} 꺾인 적도 있습니다.", f"가장 낮았던 이익률은 {p_(lo)}({year_name(lo_day)})로 얇습니다."))
    else:
        paths.append(("이익률", f"바닥이 {p_(lo)}", True))
        pool.append(F("stress", 80, "good", f"가장 나쁜 해에도 100원 팔아 {lo:.0f}원을 남겼다",
                      f"이익률이 가장 낮았던 {year_name(lo_day)}에도 100원어치 팔아 {lo:.0f}원을 남겼습니다. 그때 이익률로 돌아가도 영업이익은 {amt(stress, m)}이라, 나쁜 해를 견디는 힘이 숫자로 확인됩니다.", f"가장 낮았던 이익률이 {p_(lo)}({year_name(lo_day)})로, 그때로 돌아가도 {amt(stress, m)}을 법니다."))
    # ③ 통장에 없는 이익
    if ok(f["conv"]) and f["mixed"]:
        paths.append(("통장에 없는 이익", "할부금융이 섞여 보류" if f["mixed"] == "fin" else "자회사 몫이 섞여 보류", None))
    elif ok(f["conv"]):
        c = f["conv"]
        paths.append(("통장에 없는 이익", "현금이 이익보다 훨씬 많다" if c > 4 else f"이익 100원에 현금 {c * 100:,.0f}원" if c >= 0 else "통장은 적자", c >= .8))
        if c > 4:
            pool.append(F("cash", 66, "flat", f"장부 이익은 {n}년 합쳐 {amt(sum(known(f['ni'])), m)}, 들어온 현금은 {amt(sum(known(f['ocf'])), m)}", f"{n}년 동안 장부 이익을 모두 더하면 {amt(sum(known(f['ni'])), m)}뿐인데 영업으로 들어온 현금은 {amt(sum(known(f['ocf'])), m)}입니다. 설비 값을 나눠 떨어내는 비용이나 한 번에 털어 낸 손실이 이익을 지운 회사라, 이익보다 현금으로 값을 매겨야 제 모습이 보입니다.", "장부 이익보다 들어온 현금이 훨씬 많습니다."))
        elif c < 0:
            pool.append(F("cash", 88, "bad", f"장부는 흑자, 통장은 {n}년 합쳐 {amt(-sum(known(f['ocf'])), m)} 적자", f"{n}년 동안 장부에는 이익 {J(amt(sum(known(f['ni'])), m), '이')} 적혔는데, 영업에서 통장으로 들어온 돈은 오히려 {amt(sum(known(f['ocf'])), m)}입니다. 받지 못한 외상값과 쌓인 재고, 짓고 있는 일감에 돈이 묶였다는 뜻입니다.", "장부는 흑자지만 영업현금은 마이너스였습니다."))
        elif c < .8:
            pool.append(F("cash", 87, "bad", f"이익 100원 가운데 통장에 들어온 돈은 {c * 100:.0f}원", f"{n}년 동안 장부에 적힌 이익 100원마다 실제로 들어온 현금은 {c * 100:.0f}원이었습니다. 나머지는 외상값과 재고에 묶여 있습니다.", f"이익 100원 가운데 현금으로 들어온 것은 {c * 100:.0f}원입니다."))
        elif c >= 1.8:
            pool.append(F("cash", 58, "good", f"이익 100원마다 현금은 {c * 100:.0f}원", f"{n}년 동안 장부의 이익 100원마다 현금 {c * 100:.0f}원이 들어왔습니다. 설비 값을 나눠 떨어내는 비용이나 주식으로 준 월급처럼 돈이 나가지 않는 비용이 많다는 뜻입니다. 적어도 이익을 부풀린 회사의 모습은 아닙니다.", f"이익 100원마다 현금 {c * 100:.0f}원이 들어왔습니다."))
        elif c >= 1.3:
            pool.append(F("cash", 58, "good", f"이익 100원마다 현금은 {c * 100:.0f}원", f"{n}년 동안 장부의 이익 100원마다 현금 {c * 100:.0f}원이 들어왔습니다. " + one_of(f, "꾸민 이익이 아니라는 가장 믿을 만한 증거입니다.", "장부와 통장이 같은 말을 하는 회사입니다.", "외상으로 부풀린 이익이라면 이 숫자가 먼저 무너집니다."), f"이익 100원마다 현금 {c * 100:.0f}원이 들어왔습니다."))
    else:
        paths.append(("통장에 없는 이익", "계산 불가", None))
    # ④ 주식 남발
    if ok(f["share_chg"]):
        s = f["share_chg"]
        paths.append(("주식 남발", f"주식 수 {p_(s, 1, True)}", s <= 4))
        if s >= 6:
            pool.append(F("dilute", 83, "bad", f"주식 수가 {n - 1}년 새 {p_(s)} 늘었다", f"주식 수가 {n - 1}년 사이 {p_(s)} 늘었습니다. 회사가 커져도 내 몫은 그만큼 묽어졌고, 직원에게 주식으로 준 월급은 이익에 잘 드러나지 않습니다.", f"주식 수가 {n - 1}년 사이 {p_(s)} 늘었습니다."))
        elif s <= -5:
            pool.append(F("dilute", 60, "good", f"주식 수를 {p_(-s)} 줄인 회사", f"주식을 찍기는커녕 {n - 1}년 사이 {p_(-s)}를 사서 없앴습니다.", f"주식 수는 {n - 1}년 사이 {p_(-s)} 줄었습니다."))
    else:
        paths.append(("주식 남발", "자료 없음", None))
    # ⑤ 과속 투자 — 매출보다 훨씬 빨리 느는 설비나 재고
    cp = known(f["capex"])
    fast = None
    if len(cp) >= 2 and cp[-2] < 0 and ok(f["rev_g"]):
        cg = C.growth(-cp[-2], -cp[-1])
        heavy = f["reinvest"] or 0
        fast = ok(cg) and cg > max(40, f["rev_g"] * 1.5) and heavy > .35
        paths.append(("과속 투자", f"설비 {p_(cg, 0, True)}", not fast))
        if fast:
            pool.append(F("over", 81, "bad", f"설비투자를 한 해에 {p_(cg)} 늘렸다", f"지난 결산에서 설비투자를 {amt(-cp[-2], m)}에서 {amt(-cp[-1], m)}으로 {p_(cg)} 늘렸습니다. 같은 해 매출은 {grew(f['rev_g'])}었습니다. 업황이 가장 좋을 때 몸집을 키운 회사가 다음 불황에 가장 크게 다칩니다.", f"설비투자를 한 해에 {p_(cg)} 늘렸습니다."))
    else:
        paths.append(("과속 투자", "자료 없음", None))
    if ok(f["qinv_y"], f["qrev_y"]) and f["qinv_y"] > f["qrev_y"] + 15 and f["qinv_y"] > 20:
        pool.append(F("stock", 77, "bad", f"재고가 {p_(f['qinv_y'])} 느는 동안 매출은 {p_(f['qrev_y'])}", f"최근 분기 재고는 1년 전보다 {p_(f['qinv_y'])} 늘었는데 매출은 {p_(f['qrev_y'], None, True)}입니다. 안 팔린 물건이 쌓이기 시작한 것인지 먼저 확인할 대목입니다.", f"재고는 {p_(f['qinv_y'], 0, True)}, 매출은 {p_(f['qrev_y'], 0, True)}로 재고가 앞서 늘었습니다."))
    roic = known(f["roic"])
    if len(roic) >= 3 and 0 < min(roic) and max(roic) < 200:
        r_ = mean(roic)
        if r_ >= 15 and roic[-1] < r_ * .6:
            pool.append(F("roic", 64, "flat", f"100원으로 {max(roic):.0f}원 벌던 회사가 지금은 {roic[-1]:.0f}원", f"주인 돈에 빚까지 합쳐 사업에 넣은 100원이 가장 좋은 해에는 {max(roic):.0f}원을 벌었는데 지난 결산에는 {roic[-1]:.0f}원입니다. 좋은 사업이었던 것은 맞지만, 지금도 그런지가 물음입니다.", f"빚까지 합친 돈 100원으로 버는 돈이 {max(roic):.0f}원에서 {roic[-1]:.0f}원으로 내려왔습니다."))
        else:
            pool.append(F("roic", 66 if r_ >= 15 else 50, "good" if r_ >= 15 else "flat", f"빚까지 합친 돈 100원으로 해마다 {r_:.0f}원",
                      f"주인 돈에 빚까지 합쳐 사업에 넣은 100원이 {n}년 평균 해마다 {r_:.0f}원(세금 뺀 뒤)을 벌었습니다. " + (one_of(f, "빚으로 부풀린 수익률이 아니라 사업 자체가 좋다는 뜻입니다.", "새 돈을 넣어도 이만큼 벌 수 있다면 크는 것이 주인에게 이득입니다.", "돈을 많이 쓰지 않고도 잘 버는 사업이라는 뜻입니다.") if r_ >= 15 else "평범한 수준이라, 위대한 회사라고 부르기는 어렵습니다."),
                      f"빚까지 합친 돈 100원으로 해마다 {r_:.0f}원을 벌었습니다."))
    shut, open_ = sum(1 for x in paths if x[2]), [x[0] for x in paths if x[2] is False]
    how = [x[1] if x[0] in ("통장에 없는 이익", "주식 남발", "과속 투자") or "매출보다" in x[1] else f"{x[0]} {x[1].removesuffix('까지 갔다')}" if x[0] != "빚" else "빚 이자도 못 번다" if "못" in x[1] else f"이익이 빚 {x[1].replace(' 번다', '뿐')}" for x in paths if x[2] is False]       # 열린 곳은 그 회사의 숫자로
    pool.append(F("paths", 86, ("good" if not ok(f["t_ni"]) or f["t_ni"] > 0 else "flat") if not open_ else "flat" if len(open_) == 1 else "bad",
                  f"망하는 길 다섯이 모두 닫혔다 — 가장 나쁜 해에도 이익률 {p_(lo)}" if not open_ and shut == 5 else f"망하는 길 하나가 열려 있다 — {how[0]}" if len(open_) == 1 else
                  f"망하는 길 {len(open_)}곳이 열려 있다 — {' · '.join(how[:2])}" if open_ else f"확인되는 {shut}개 길은 모두 닫혀 있다",
                  ("다섯 길이 모두 닫혀 있습니다. 남은 것은 값뿐입니다" if not open_ and shut == 5 else f"확인할 수 있는 {shut}개 길은 모두 닫혀 있습니다. 남은 것은 값뿐입니다" if not open_ else f"{shut}개는 닫혀 있고 {'·'.join(open_)} 쪽이 열려 있습니다. 거기서 무너지지 않는지가 이 회사의 물음입니다")
                  + (f" — PER {x_(f['core_per'])}." if ok(f["core_per"]) else ".") + (f" 다만 최근 1년 순이익은 적자({amt(f['t_ni'], m)})라, 영업 밖에서 무엇이 빠져나갔는지 먼저 봐야 합니다." if ok(f["t_ni"]) and f["t_ni"] <= 0 < f["t_op"] else "")))
    score = shut * 14 - len(open_) * 18 + min(mean(roic) or 0, 40) + min(max(lo, -20), 40) * .6 - max(0, (f["core_per"] or 45) - 25) * .5
    return {"pool": pool, "checks": paths, "lines": [("이 이익률 아래면 다시 본다", p_(max(lo, 0), 0))], "score": score, "gate": not open_ or (len(open_) == 1 and lo > 8), "no": _say(pool, "이익률" in open_ and "stress", "빚" in open_ and "debt", "paths"),
            "chart": _year_bars(f, "opm", now, "pct", title="해마다 영업이익률 — 갈색이 가장 나빴던 해", low=True)}


# ── 린치 ────────────────────────────────────────────────────────────────
LYNCH = {"fast": "빠른 성장주", "stalwart": "대형 우량주", "slow": "저성장주", "cyclical": "경기순환주", "turn": "회생주", "asset": "자산주"}


def lynch_type(f: dict) -> str:
    if f["cyclic"] or f["cyc_book"] and f["drop_now"] >= 20:
        return "cyclical"
    if any(d in f["loss_days"] for d in f["days"][-3:]) and ok(f["core_ni"]) and f["core_ni"] > 0:
        return "turn"
    if ok(f["net_cash"]) and f["net_cash"] > f["mcap"] * .5:
        return "asset"
    g = f["rev_cagr"]
    up = f["ni_cagr"] if ok(f["ni_cagr"]) else 99 if ok(f["core_ni"]) and f["core_ni"] > 0 else 0      # 첫해가 적자면 성장률을 못 낸다
    if ok(g) and g >= 17 and up >= 12:
        return "fast"
    if ok(g) and g >= 6:
        return "stalwart"
    return "slow"


def lynch(f: dict, ctx: dict) -> dict[str, Any] | None:
    n, m, per = f["n"], f["mkt"], f["core_per"]
    if n < 3 or not ok(per):
        return None
    kind = lynch_type(f)
    name = LYNCH[kind]
    g, one = f["ni_cagr"], C.growth(f["ni"][-1], f["core_ni"])
    dy = (f["paid"] / n / f["mcap"] * 100) if f["paid"] else 0.0
    pool: list[Finding] = []
    span = f["span"]
    if kind == "fast":
        pool.append(F("type", 90, "good", f"빠른 성장주 — 매출이 해마다 {p_(f['rev_cagr'])}",
                      f"매출이 {span:.0f}년 동안 해마다 {p_(f['rev_cagr'])}씩" + (f", 이익은 {p_(g)}씩" if ok(g) else "") + " 늘었습니다. 린치가 열 배 주식을 찾던 자리입니다. 이 부류에서 물을 것은 하나, 아직 더 클 자리가 남았느냐입니다.", f"매출이 해마다 {p_(f['rev_cagr'])}씩 크는 빠른 성장주입니다."))
    elif kind == "stalwart":
        pool.append(F("type", 86, "good", f"대형 우량주 — 매출이 해마다 {p_(f['rev_cagr'])}씩 는다",
                      f"매출이 해마다 {p_(f['rev_cagr'])}씩 꾸준히 크는 '대형 우량주'입니다. 린치는 이런 주식에서 열 배를 기대하지 않고, 30~50% 오르면 덜 오른 다른 우량주로 갈아탔습니다.", f"매출이 해마다 {p_(f['rev_cagr'])}씩 크는 대형 우량주입니다."))
    elif kind == "slow":
        pool.append(F("type", 84, "flat", f"저성장주 — 매출이 해마다 {p_(f['rev_cagr'], None, True)}",
                      (f"매출이 {span:.0f}년 동안 거의 제자리입니다(해마다 {p_(f['rev_cagr'], None, True)}). " if abs(f["rev_cagr"] or 0) < 2.5 else f"매출이 {span:.0f}년 동안 해마다 {p_(f['rev_cagr'])}씩 느는 데 그쳤습니다. " if (f["rev_cagr"] or 0) > 0
                       else f"매출이 {span:.0f}년 동안 해마다 {p_(-f['rev_cagr'])}씩 줄었습니다. ") + f"이런 회사를 사는 이유는 배당뿐인데, {n}년 평균 배당은 지금 시가총액의 {p_(dy, 1)}입니다.", f"매출이 해마다 {p_(f['rev_cagr'], None, True)}인 저성장주이고, 평균 배당은 시가총액의 {p_(dy, 1)}입니다."))
    elif kind == "cyclical":
        calm = ok(f["peak"]) and not f["loss_days"] and f["peak"] < 1.2                     # 이익이 보통 해 수준이면 정점의 경고가 아니다
        pool.append(F("type", 84 if calm else 95, "flat" if calm else "bad", f"경기순환주 — 지금 이익은 보통 해의 {f['peak']:.1f}배" if ok(f["peak"]) and not f["loss_days"] else f"경기순환주 — {J(years_text(f['loss_days']), '은')} 적자였다",
                      f"이익이 가장 좋았을 때보다 {p_(min(f['drop_now'], 100), 0)} " + ("줄어 있는" if f["drop_now"] > f["drop"] else "넘게 줄어든 적이 있는") + " '경기순환주'입니다. " + ("린치가 책에서 직접 보기로 든 업종이기도 합니다. " if f["cyc_book"] else "")
                      + (f"다만 지금 이익은 {n}년 평균의 {f['peak']:.1f}배로 정점과는 거리가 있습니다. 린치는 이런 주식을 이익이 바닥이고 PER이 높아 보일 때 눈여겨봤습니다." if calm else
                         f"린치는 이런 주식의 낮은 PER은 이익이 정점이라는 신호일 때가 많다고 했습니다. 지금 이익은 {n}년 평균의 {f['peak']:.1f}배입니다.") if ok(f["peak"]) and not f["loss_days"] else
                      f"{J(years_text(f['loss_days']), '은')} 적자였던 '경기순환주'입니다. 린치는 이런 주식을 PER이 낮을 때 사면 돈을 잃는 지름길이라고 했습니다. 이익이 가장 좋을 때 PER이 가장 낮아지기 때문입니다."))
    elif kind == "turn":
        pool.append(F("type", 90, "flat", f"회생주 — {J(years_text(f['loss_days']), '은')} 적자였다",
                      f"{J(years_text(f['loss_days']), '이')} 적자였다가 최근 1년 {amt(f['core_ni'], m)}을 벌며 돌아선 '회생주'입니다. 이 부류에서는 성장률보다 버틸 현금을 봅니다. "
                      + (f"빚을 다 갚고도 {amt(f['net_cash'], m)}이 남아 시간을 벌 수 있습니다." if ok(f["net_cash"]) and f["net_cash"] > 0 else f"빚이 현금보다 {amt(-(f['net_cash'] or 0), m)} 많아, 다시 적자가 나면 버틸 시간이 짧습니다.")))
    else:
        pool.append(F("type", 90, "good", f"자산주 — 시가총액의 {p_(f['net_cash'] / f['mcap'] * 100, 0)}가 현금",
                      f"빚을 갚고 남는 현금만 {amt(f['net_cash'], m)}, 시가총액의 {p_(f['net_cash'] / f['mcap'] * 100, 0)}입니다. 사업은 나머지 값에 사는 셈이라, 린치가 말한 '자산주'에 해당합니다."))
    peg = None
    if ok(g) and g > 0 and (f["loss_days"] or f["drop"] >= 50):
        pool.append(F("peg", 79, "flat", f"{year_name(f['min_day'])} {amt(f['min_ni'], m)}, 지금 {amt(f['core_ni'], m)} — 고르게 큰 이익이 아니다", f"첫해와 지금만 이으면 해마다 {p_(g, 0)} 큰 셈이지만, 그 사이 " + (f"{J(years_text(f['loss_days']), '은')} 적자였습니다. " if f["loss_days"] else f"이익이 {p_(f['drop'], 0)} 꺾인 해가 있었습니다. ")
                      + "성장률로 나누는 PEG는 해마다 고르게 크는 회사에 쓰는 자라, 여기서 나온 낮은 숫자는 믿을 것이 못 됩니다.", "이익이 고르게 늘지 않아 PEG로 잴 회사가 아닙니다."))
    elif ok(g) and g > 0:
        peg = per / min(g, 50)
        near = per / min(one, 50) if ok(one) and one >= 4 else None
        if ok(one) and one < 4:
            pool.append(F("peg", 80, "good" if peg <= 1 and one > -5 else "bad", f"해마다 {p_(g)} 크던 이익이 최근 1년은 {p_(one, None, True)}",
                          f"이익이 {span:.0f}년 동안 해마다 {p_(g)}씩 늘었지만 최근 1년은 {p_(one, None, True)}입니다. 여러 해 속도로 계산한 PEG는 {peg:.2f}로 " + ("싸 보이는데, " if peg <= 1 else "싸지 않고, ") + "그 속도가 돌아오는지가 이 이야기의 전부입니다.",
                          f"여러 해 PEG는 {peg:.2f}지만 최근 1년 이익은 {p_(one, None, True)}로 쉬어 가고 있습니다."))
        elif near and (peg / near > 1.8 or near / peg > 1.8):
            pool.append(F("peg", 85, "good" if peg <= 1 else "bad", f"한 해로 보면 PEG {near:.2f}, {span:.0f}년으로 보면 {peg:.2f}",
                          f"최근 1년 성장률({p_(one, 0)})로 계산하면 PEG {near:.2f}지만, {span:.0f}년 평균 성장률({p_(g)})로는 {peg:.2f}입니다. 린치가 믿은 것은 여러 해 이어진 속도입니다."
                          + (" 두 숫자 모두 1 아래라 성장에 견줘 쌉니다." if max(peg, near) <= 1 else ""),
                          f"PEG는 최근 1년으로 {near:.2f}, {span:.0f}년으로 {peg:.2f}입니다."))
        else:
            pool.append(F("peg", 74, "good" if peg <= 1 else "flat", f"해마다 {p_(g)} 크는 회사를 PER {x_(per)}에", f"이익이 {span:.0f}년 동안 해마다 {p_(g)}씩 늘었는데 PER은 {x_(per)}입니다(PEG {peg:.2f}). " + ("성장률보다 낮은 값이라 린치의 기준에 듭니다." if peg <= 1 else "성장률보다 높은 값이라 이야기가 조금만 어긋나도 비싸집니다."),
                          f"이익은 해마다 {p_(g)}씩 늘었고 PEG는 {peg:.2f}입니다."))
    if ok(f["qinv_y"], f["qrev_y"]):
        a, b = f["qinv_y"], f["qrev_y"]
        if a > b + 10 and a > 10:
            pool.append(F("inv", 82, "bad", f"재고 {p_(a, 0, True)}, 매출 {p_(b, 0, True)} — 창고가 먼저 찬다", f"최근 분기 재고는 1년 전보다 {p_(a)} 늘었는데 매출은 {p_(b, None, True)}입니다. 린치는 재고가 매출보다 빨리 늘면 이야기가 끝나 간다는 신호로 봤습니다.", f"재고({p_(a, 0, True)})가 매출({p_(b, 0, True)})보다 빨리 늘었습니다."))
        elif b > 0 and a < b - 3:
            pool.append(F("inv", 57, "good", f"매출 {p_(b, 0, True)}, 재고 {p_(a, 0, True)} — 쌓이기보다 빨리 팔린다", f"매출이 1년 전보다 {p_(b)} 느는 동안 재고는 {p_(a, None, True)}였습니다. " + (one_of(f, "창고가 가벼워지는 동안 계산대는 더 바빠졌습니다.", "만들어 놓고 기다리는 물건이 줄고 있습니다.") if a < 0 else one_of(f, "물건이 쌓이지 않고 팔려 나간다는 뜻입니다.", "파는 속도가 쌓는 속도를 앞서고 있습니다.")), f"재고({p_(a, 0, True)})는 매출({p_(b, 0, True)})보다 천천히 늘었습니다."))
    if kind != "asset" and ok(f["net_cash"]) and f["net_cash"] > f["mcap"] * .15:
        per_share = f["price"] * f["net_cash"] / f["mcap"]
        pool.append(F("cash", 72, "good", f"주가 {price(f['price'], m)} 가운데 {price(per_share, m)}은 통장에 든 돈", f"한 주 값 {price(f['price'], m)} 가운데 {price(per_share, m)}은 빚을 갚고 남는 현금 몫입니다. 그만큼 사업은 더 싸게 사는 셈이라, 현금을 뺀 PER은 {x_(per * (1 - f['net_cash'] / f['mcap']))}입니다.", f"현금을 뺀 PER은 {x_(per * (1 - f['net_cash'] / f['mcap']))}입니다."))
    line = _earnings_line(f)
    if line and ok(line["gap"]):
        k = line["gap"]
        if k >= 200:
            pool.append(F("line", 68, "bad", f"주가가 이익의 15배 선보다 {k / 100 + 1:.0f}배 높은 곳에 있다" if k < 1900 else "이익의 15배 선이 바닥에 붙어 보이지 않는다", (f"주가가 주당 이익의 15배 선보다 {k / 100 + 1:.0f}배 높은 곳에 있습니다. " if k < 1900 else "이익이 거의 없어 주가와 견줄 선이 바닥에 붙어 있습니다. ") + one_of(f, "앞으로 여러 해 늘어날 이익을 미리 당겨 쓴 값입니다.", "이야기가 한 번만 어긋나도 내려올 길이 깁니다."), "주가가 이익의 15배 선보다 훨씬 위에 있습니다."))
        else:
            pool.append(F("line", 68, "flat" if kind == "cyclical" and k < 0 else "good" if k < -10 else "bad" if k > 25 else "flat", f"주가가 이익의 15배 선보다 {p_(abs(k), 0)} {'아래' if k < 0 else '위'}",
                          f"주가가 주당 이익의 15배 선보다 {p_(abs(k), 0)} {'아래에 있습니다. ' + one_of(f, '두 선은 여러 해를 놓고 보면 결국 만났다는 것이 그의 경험입니다.', '이익이 그대로여도 값이 이 선까지 올라올 자리가 남았습니다.', '값이 이익을 아직 따라잡지 못한 모습입니다.') if k < 0 else '위에 있습니다. ' + one_of(f, '이익이 따라오지 못하면 값이 내려와 만납니다.', '값이 먼저 달려갔으니 이제 이익이 뛰어야 할 차례입니다.', '이만큼 벌어진 거리는 앞으로 늘 이익을 미리 당겨 쓴 값입니다.')}",
                      f"주가는 이익의 15배 선보다 {p_(abs(k), 0)} {'아래' if k < 0 else '위'}입니다."))
    if dy >= 3 and kind in ("slow", "stalwart"):
        pool.append(F("div", 64, "good", f"해마다 시가총액의 {p_(dy, 1)}를 배당으로", f"{n}년 평균 배당이 지금 시가총액의 {p_(dy, 1)}입니다. 성장이 느린 만큼 기다리는 동안 받는 돈이 있습니다."))
    checks = [("부류", name, None), ("PEG(여러 해 성장률)", f"{peg:.2f}" if peg else "계산 불가", None if peg is None else peg <= 1),
              ("재고가 매출보다 천천히", "자료 없음" if not ok(f["qinv_y"], f["qrev_y"]) else f"{p_(f['qinv_y'], 0, True)} / {p_(f['qrev_y'], 0, True)}", None if not ok(f["qinv_y"], f["qrev_y"]) else True if f["qinv_y"] <= f["qrev_y"] + 1 else None if f["qinv_y"] <= f["qrev_y"] + 10 else False),
              ("빚보다 현금", "해당 없음" if f["net_cash"] is None else amt(f["net_cash"], m), None if f["net_cash"] is None else f["net_cash"] >= 0)]
    base = {"fast": 40, "stalwart": 30, "turn": 14, "asset": 26, "slow": 5, "cyclical": -30}[kind]
    score = base + (max(0, 1.4 - peg) * 30 if peg else 0) + min(g or 0, 40) * .5 - (15 if ok(f["qinv_y"], f["qrev_y"]) and f["qinv_y"] > f["qrev_y"] + 10 else 0)
    lines = []
    if kind == "stalwart":
        lines = [("린치식 정리 시점(+40%)", price(f["price"] * 1.4, m))]
    elif ok(f["core_per"]):
        lines = [("이익의 15배가 되는 값", price(f["price"] * 15 / f["core_per"], m))]
    return {"pool": pool, "checks": checks, "lines": lines, "score": score, "gate": kind in ("fast", "stalwart", "asset") and peg is not None and peg <= 1.2 or kind == "turn" and ok(f["net_cash"]) and f["net_cash"] > 0 and per <= 15, "no": _say(pool, kind in ("slow", "cyclical", "turn") and "type", "peg", "type"),
            "chart": line and {"t": "line", "title": "주가와 이익의 15배 선", **line["chart"]}, "tag": name}


def _earnings_line(f: dict) -> dict[str, Any] | None:
    """린치 그림 — 달마다 주가와, 결산일마다 주당이익 × 15."""
    if not f.get("px") or not f.get("eps"):
        return None
    pts = []
    for d, e in zip(f["days"], f["eps"]):
        k = C.month_at(f["months"], d)
        if k is not None and ok(e):
            pts.append([k, round(e * 15, 4)])
    now = f["price"] * 15 / f["core_per"] if ok(f["core_per"]) else None
    if ok(now):
        pts.append([len(f["px"]) - 1, round(now, 4)])
    if len(pts) < 3 or max(p[1] for p in pts) <= 0:
        return None
    return {"gap": (f["price"] / now - 1) * 100 if ok(now) and now > 0 else None,
            "chart": {"p": [None if not ok(v) else float(f"{v:.4g}") for v in f["px"]], "e": pts, "m0": f["months"][0], "m1": f["months"][-1]}}


# ── 피셔 ────────────────────────────────────────────────────────────────
def fisher(f: dict, ctx: dict) -> dict[str, Any] | None:
    n, m = f["n"], f["mkt"]
    rev = known(f["rev"])
    if n < 3 or len(rev) < n or not ok(f["t_rev"], f["rev_cagr"]) or f["fin"]:
        return None
    g, span = f["rev_cagr"], f["span"]
    steps = known(f["rev_steps"])
    up = sum(1 for s in steps if s > 0)
    pool: list[Finding] = []
    pool.append(F("cagr", 84 if g >= 15 else 60, "good" if g >= 12 else "flat" if g >= 5 else "bad", f"매출 {amt(rev[0], m)} → {amt(f['t_rev'], m)}, 해마다 {p_(g)}" if g > 0 else f"매출 {amt(rev[0], m)} → {amt(f['t_rev'], m)}, {span:.0f}년 동안 제자리" if g > -2 else f"매출이 해마다 {p_(-g)}씩 줄었다",
                  f"매출이 {year_name(f['days'][0])} {amt(rev[0], m)}에서 최근 1년 {amt(f['t_rev'], m)}으로 " + (f"해마다 {p_(g)}씩 늘었습니다. " if g > 2 else "거의 제자리입니다. " if g > -2 else f"해마다 {p_(-g)}씩 줄었습니다. ")
                  + (f"{len(steps)}번의 결산에서 한 번도 줄지 않았습니다." if up == len(steps) else f"다만 결산 때마다 줄다가 최근 1년에 한꺼번에 되살아난 숫자입니다." if up == 0 and g > 2 else f"{len(steps)}번의 결산 가운데 {len(steps) - up}번은 앞해보다 줄었습니다."),
                  f"매출은 {amt(rev[0], m)}에서 {amt(f['t_rev'], m)}으로 해마다 {p_(g, None, True)}입니다."))
    a, b = f["opm"][0], f["t_opm"]
    if ok(a, b) and min(a, b) < -100:
        pool.append(F("margin", 80, "bad", "파는 것보다 쓰는 돈이 더 많은 단계", f"최근 1년 매출은 {amt(f['t_rev'], m)}인데 영업손실은 {amt(-f['t_op'], m)}입니다. 이익률을 따질 단계가 아니라, 제품이 팔리기 시작할 때까지 버틸 돈이 있는지가 먼저입니다." if ok(f["t_op"]) and f["t_op"] < 0 else f"몇 해 전만 해도 파는 것보다 쓰는 돈이 많던 회사입니다. 지금 이익률({p_(b)})이 이어지는지부터 확인해야 합니다."))
    elif ok(a, b):
        d = b - a
        if a < 0 < b:
            pool.append(F("margin", 88, "good", f"적자({p_(a)})를 벗어나 이익률 {p_(b)}까지", f"매출이 커지면서 영업적자({p_(a)})가 이익률 {p_(b)}로 바뀌었습니다. 고정비를 넘어선 뒤로는 늘어난 매출이 거의 그대로 이익이 되는 구간에 들어섰습니다.", f"영업이익률이 {p_(a)}에서 {p_(b)}로 돌아섰습니다."))
        elif d >= 4 and b <= 0:
            pool.append(F("margin", 72, "flat", f"적자 폭은 줄었다 — 이익률 {p_(a)} → {p_(b)}", f"몸집이 커지는 동안 영업이익률이 {p_(a)}에서 {p_(b)}로 나아졌지만, 아직 남기는 단계는 아닙니다. 고정비를 넘어서는 해가 이 이야기의 시작입니다.", f"영업이익률은 {p_(a)}에서 {p_(b)}로 나아졌지만 아직 적자입니다."))
        elif d >= 4:
            pool.append(F("margin", 87 if d >= 8 else 78, "good", f"커질수록 더 남는다 — 이익률 {p_(a)} → {p_(b)}", f"몸집이 커지는 동안 영업이익률도 {p_(a)}에서 {p_(b)}로 올랐습니다. " + one_of(f, "규모가 커질수록 유리해지는 사업이라는 뜻입니다.", "더 팔수록 하나를 파는 데 드는 돈이 줄고 있습니다.", "덩치와 함께 값을 지키는 힘도 커졌습니다."), f"영업이익률도 {p_(a)}에서 {p_(b)}로 올랐습니다."))
        elif d <= -4:
            pool.append(F("margin", 85, "bad", f"매출은 늘어도 이익률은 {p_(a)} → {p_(b)}" if g > 2 else f"이익률이 {p_(a)}에서 {p_(b)}로 내려왔다", (f"매출이 느는 동안 영업이익률은 {p_(a)}에서 {p_(b)}로 내려왔습니다. 값을 깎아 판 성장인지, 앞날을 위해 돈을 더 쓴 것인지 갈라 봐야 합니다."
                                                                  if g > 2 else f"매출이 늘지 않는 사이 영업이익률도 {p_(a)}에서 {p_(b)}로 내려왔습니다. 피셔가 찾는 회사와는 반대 방향입니다."), f"영업이익률은 {p_(a)}에서 {p_(b)}로 낮아졌습니다."))
        else:
            pool.append(F("margin", 55, "flat", f"이익률은 {p_(a)} 안팎 그대로", f"영업이익률은 {p_(a)}에서 {p_(b)}로 큰 변화가 없습니다. 성장이 이익률을 깎지도 끌어올리지도 않았습니다.", f"영업이익률은 {p_(b)}로 그대로입니다."))
    rd = known(f["rd"])
    if f["rd_sum"] and len(rd) >= 2 and rd[-1] >= 1:
        made = f["t_rev"] - rev[0]
        per1 = made / f["rd_sum"]
        if 0 < per1 < .1:
            pool.append(F("rd", 78, "flat", f"연구개발에 {amt(f['rd_sum'], m)} — 아직 매출로 이어지지 않았다", f"{n}년 동안 연구개발에 {amt(f['rd_sum'], m)}을 썼는데 늘어난 매출은 {amt(made, m)}입니다. 씨를 뿌리는 단계라, 어느 제품이 언제 팔리기 시작하는지가 이 회사의 전부입니다.", f"연구개발에 {amt(f['rd_sum'], m)}을 썼지만 아직 매출로 이어지지 않았습니다."))
        elif per1 > 0:
            pool.append(F("rd", 86 if rd[-1] >= 8 else 70, "good" if per1 >= 1 else "flat", f"연구개발 1원이 매출 {per1:.1f}원을 더 만들었다",
                          (f"손익계산서에 따로 적은 연구개발비가 매출의 {p_(rd[-1])}입니다. " if m == "KR" else f"매출의 {p_(rd[-1])}를 연구개발에 씁니다. ") + f"{n}년 동안 쓴 돈 {amt(f['rd_sum'], m)}이 매출을 {amt(made, m)} 늘렸으니, 1원이 {per1:.1f}원을 더 만든 셈입니다. "
                          + ("쓴 돈이 제품으로 이어지고 있습니다." if per1 >= 1 else "아직 거둔 것보다 뿌린 것이 많습니다."),
                          f"매출의 {p_(rd[-1])}를 연구개발에 쓰고, 그 1원이 매출 {per1:.1f}원을 더 만들었습니다."))
        else:
            pool.append(F("rd", 80, "bad", f"연구개발에 {amt(f['rd_sum'], m)}을 썼는데 매출은 줄었다", f"{n}년 동안 연구개발에 {amt(f['rd_sum'], m)}을 썼지만 매출은 {amt(-made, m)} 줄었습니다. 새 제품이 옛 매출을 메우지 못하고 있습니다."))
        if rd[-1] < rd[0] * .7 and rd[0] >= 4:
            pool.append(F("rdcut", 69, "flat", f"연구개발 비중은 {p_(rd[0])} → {p_(rd[-1])}", f"매출이 빨리 느는 바람에 연구개발 비중은 {p_(rd[0])}에서 {p_(rd[-1])}로 낮아졌습니다. 다음 제품을 준비하는 속도가 매출을 따라가는지 지켜볼 대목입니다.", f"연구개발 비중은 {p_(rd[0])}에서 {p_(rd[-1])}로 낮아졌습니다."))
    s = f["share_chg"]
    if ok(s):
        if s >= 8:
            pool.append(F("self", 79, "bad", f"주식을 {p_(s)} 더 찍어 키운 성장", f"{n - 1}년 사이 주식 수가 {p_(s)} 늘었습니다. 피셔는 증자로 키운 성장은 기존 주주에게 돌아가는 몫이 적다고 봤습니다.", f"주식 수가 {n - 1}년 사이 {p_(s)} 늘었습니다."))
        elif g >= 12:
            pool.append(F("self", 62, "good", f"남의 돈을 빌리지 않고 해마다 {p_(g)} 컸다" if ok(f["net_cash"]) and f["net_cash"] > 0 else f"증자 없이 해마다 {p_(g)} 컸다", f"{n - 1}년 동안 주식 수는 {p_(s, 1, True)} 달라졌을 뿐입니다. 번 돈으로 스스로 자란 성장입니다.", f"그동안 주식 수는 {p_(s, 1, True)}로 증자 없이 컸습니다."))
    q = f["qrev_y"]
    if ok(q) and g > 3:
        if q < g * .5 and g >= 8:
            pool.append(F("pace", 83, "bad", f"속도가 줄었다 — 해마다 {p_(g)}에서 최근 분기 {p_(q, None, True)}", f"여러 해 평균은 {p_(g)}인데 최근 분기 매출은 1년 전보다 {p_(q, None, True)}입니다. 성장이 멈추는 것인지 숨을 고르는 것인지가 이 종목의 갈림길입니다.", f"최근 분기 매출은 {p_(q, None, True)}로 여러 해 평균({p_(g)})보다 느려졌습니다."))
        elif q > g * 1.6 and q >= 15:
            pool.append(F("pace", 77, "good", f"속도가 붙었다 — 최근 분기 {up_(q)}" + ("로" if q >= 400 else ""), f"최근 분기 매출은 1년 전보다 {grew(q)}어, 여러 해 평균({p_(g)})보다 빨라졌습니다. 이미 큰 회사가 더 빨라지는 것은 새 제품이나 새 시장이 열렸을 때 나오는 모습입니다.", f"최근 분기 매출은 {p_(q, 0, True)}로 여러 해 평균보다 빨라졌습니다."))
    if f["cyclic"]:
        worst = min(known(f["rev_steps"]) or [0])
        pool.append(F("cycle", 92, "bad", f"{J(years_text(f['loss_days']), '은')} 적자였다 — 5년 뒤를 짐작하기 어렵다" if f["loss_days"] else f"{n}년 안에 이익이 {p_(f['drop'], 0)} 꺾인 적이 있는 회사", f"좋은 해의 숫자는 눈부시지만 {n}년 안에 " + (f"{J(years_text(f['loss_days']), '은')} 적자였고" if f["loss_days"] else f"이익이 {p_(f['drop'], 0)} 꺾인 적이 있고")
                      + (f" 매출이 한 해에 {p_(-worst, 0)} 줄기도 했습니다." if worst < -3 else " 업황에 따라 이익이 크게 흔들립니다.") + " 피셔가 찾는 것은 5년 뒤 매출을 짐작할 수 있는 회사입니다.",
                      (f"{J(years_text(f['loss_days']), '은')} 적자였고 " if f["loss_days"] else f"이익이 {p_(f['drop'], 0)} 꺾인 적이 있고 ") + (f"매출이 한 해에 {p_(-worst, 0)} 줄기도 했습니다." if worst < -3 else "업황에 따라 이익이 크게 흔들립니다.")))
    checks = [("해마다 매출 증가", f"{up}/{len(steps)}번", up == len(steps)), ("매출 성장 15% 이상", p_(g), g >= 15),
              ("이익률이 올랐나", f"{p_(a)} → {p_(b)}" if ok(a, b) else "자료 없음", None if not ok(a, b) else b >= a - 1),
              ("연구개발", f"매출의 {p_(rd[-1])}" if rd else "공시 자료 없음", None if not rd else rd[-1] >= 3),
              ("증자 없이", p_(s, 1, True) if ok(s) else "자료 없음", None if not ok(s) else s <= 5)]
    score = min(g, 60) * .9 + (min(max((b or 0) - (a or 0), -15), 20)) + (6 if rd and rd[-1] >= 5 else 0) + (up / len(steps) * 20 if steps else 0) - (max(s, 0) * .6 if ok(s) else 0) - (30 if f["cyclic"] else 0)
    chart = _year_bars(f, "rev", f["t_rev"], "amt", title="해마다 매출과 영업이익률")
    if chart:
        om = [None if not ok(v) else round(v, 1) for v in f["opm"]] + ([round(b, 1)] if ok(b) and len(chart["x"]) > n else [])
        chart["sub"] = [("" if v is None else p_(v, 0)) for v in om]
        chart["sub_t"] = "영업이익률"
    return {"pool": pool, "checks": checks, "lines": [("매출 성장률이 이 아래로 두 분기면 다시 본다", p_(max(min(g / 2, 25), 5), 0))], "score": score,
            "gate": g >= 12 and bool(steps) and up >= len(steps) - 1 and (b or 0) >= 10 and not f["cyclic"], "no": _say(pool, "cycle", "cagr"), "chart": chart}


# ── 클라만 ───────────────────────────────────────────────────────────────
def klarman(f: dict, ctx: dict) -> dict[str, Any] | None:
    n, m, mc = f["n"], f["mkt"], f["mcap"]
    if n < 3 or f["fin"] or f["mixed"] == "fin" or not ok(f.get("scrap"), f["l_eq"]):
        return None
    sc, eq = f["scrap"], f["l_eq"]
    pool: list[Finding] = []
    k = sc / mc * 100
    down, up_v = max(min(sc / mc - 1, 0), -1) * 100, (eq / mc - 1) * 100
    if k >= 100:
        pool.append(F("scrap", 96, "good", f"문을 닫아도 시가총액보다 많이 남는다({p_(k, 0)})", f"자산을 헐값에 처분해 빚을 다 갚아도 {J(amt(sc, m), '이')} 남습니다. 시가총액 {amt(mc, m)}보다 많으니, 시장은 이 사업이 앞으로 돈을 까먹는다고 보는 셈입니다.", f"정리 가치가 {amt(sc, m)}으로 시가총액보다 많습니다."))
    elif k >= 40:
        pool.append(F("scrap", 88, "good", f"문을 닫아도 시가총액의 {p_(k, 0)}를 건진다", f"자산을 헐값에 처분해 빚을 다 갚으면 {J(amt(sc, m), '이')} 남습니다. 시가총액의 {p_(k, 0)}라, 최악에 잃는 폭이 {p_(-down, 0)} 안쪽이라는 계산입니다.", f"정리 가치는 시가총액의 {p_(k, 0)}입니다."))
    elif k > 0:
        pool.append(F("scrap", 76, "flat", f"정리 가치는 시가총액의 {p_(k, 0)}뿐", f"자산을 헐값에 처분해 빚을 갚으면 {amt(sc, m)}, 시가총액의 {p_(k, 0)}만 남습니다. 자산이 아니라 계속 벌어들이는 현금에 기대야 하는 종목입니다.", f"정리 가치는 시가총액의 {p_(k, 0)}뿐입니다."))
    else:
        pool.append(F("scrap", 86, "bad", f"정리하면 빚이 {amt(-sc, m)} 더 많다 — 기댈 것은 현금흐름뿐", f"자산을 헐값에 처분하면 빚 {amt(f['liab'], m)}을 갚기에도 {amt(-sc, m)}이 모자랍니다. " + ("PBR이 낮아도 바닥을 받쳐 주는 것은 자산이 아니라 해마다 들어오는 현금뿐입니다." if eq > 0 and mc / eq < 1.5 else "값이 내려갈 때 받쳐 줄 자산이 없으니, 기댈 것은 해마다 들어오는 현금뿐입니다."), "정리하면 남는 것이 없어 현금흐름에 기대야 합니다."))
    pos = sum(1 for v in known(f["fcf"]) if v > 0)
    tot = len(known(f["fcf"]))
    fy = f["fcf_yield"]
    if ok(fy) and tot and f["mixed"] == "hold":
        pool.append(F("fcf", 60, "flat", f"합친 장부의 현금은 해마다 {amt(f['avg_fcf'], m)}", f"설비투자를 하고 남는 현금이 {tot}년 평균 {amt(f['avg_fcf'], m)}입니다. " + CASH_NOTE["hold"]))
    elif ok(fy) and tot:
        y10 = ctx.get("y10")
        if 0 < fy < max(2, (y10 or 0) * .8):
            pool.append(F("fcf", 74, "flat", f"해마다 쌓이는 현금은 시가총액의 {p_(fy, 1)}뿐", f"설비투자를 하고도 남는 현금이 {tot}년 평균 {amt(f['avg_fcf'], m)}이지만 시가총액에 견주면 {p_(fy, 1)}입니다. " + (f"가만히 있어도 받는 국채 이자({p_(y10, 1)})보다 적습니다. " if ok(y10) else "") + f"장사가 나빠서가 아니라 값이 높아서, 기다리는 동안 손에 쥐는 것이 너무 적습니다.", f"남는 현금은 해마다 시가총액의 {p_(fy, 1)}뿐입니다."))
        elif fy > 0:
            pool.append(F("fcf", 84 if fy >= 8 else 66, "good", f"해마다 시가총액의 {p_(fy, 1)}가 현금으로 쌓인다", f"설비투자를 하고도 남는 현금이 {tot}년 평균 {amt(f['avg_fcf'], m)}, 시가총액의 {p_(fy, 1)}입니다. {tot}년 가운데 {pos}년이 플러스였습니다. "
                          + (f"이 속도라면 {100 / fy:.0f}년 만에 시가총액만큼 현금이 모입니다." if fy >= 6 else ""),
                          f"남는 현금은 해마다 평균 {amt(f['avg_fcf'], m)}, 시가총액의 {p_(fy, 1)}입니다."))
        else:
            dry = (mean(f["ocf"]) or 0) <= 0
            pool.append(F("fcf", 90, "bad", f"장사에서부터 해마다 현금이 {amt(-f['avg_fcf'], m)}씩 샌다" if dry else f"설비에 쓰고 나면 해마다 {amt(-f['avg_fcf'], m)}이 모자란다", (f"설비에 쓰기도 전에 영업에서 현금이 빠져나갑니다. {tot}년 평균 {amt(-f['avg_fcf'], m)}씩 모자랐습니다. " if dry else f"번 돈보다 설비에 쓰는 돈이 많아 {tot}년 평균 {amt(-f['avg_fcf'], m)}씩 모자랐습니다. ") + f"기다리는 동안 가치가 불어나는 것이 아니라 줄어듭니다.", f"설비에 쓰고 나면 해마다 {amt(-f['avg_fcf'], m)}이 모자랍니다."))
    op = known(f["op"])
    if len(op) >= 3 and op[0] > 0 and all(b < a for a, b in zip(op, op[1:])):
        fall = (1 - op[-1] / op[0]) * 100
        turn = ok(f["t_op"]) and f["t_op"] > op[-1] * 1.15
        pool.append(F("melt", 89 if not turn else 75, "bad", f"영업이익이 {len(op) - 1}년 내리 줄어 {p_(fall, 0)} 사라졌다", f"영업이익이 {year_name(f['days'][0])} {amt(op[0], m)}에서 {year_name(f['days'][-1])} {amt(op[-1], m)}까지 해마다 줄었습니다. 할인된 것이 아니라 가치가 녹고 있는 것일 수 있습니다."
                      + (f" 최근 1년은 {amt(f['t_op'], m)}으로 멈칫했습니다." if turn else ""), f"영업이익이 {len(op) - 1}년 사이 {p_(fall, 0)} 줄었습니다."))
    if ok(f["net_cash"]) and f["net_cash"] > 0:
        c = f["net_cash"] / mc * 100
        pool.append(F("net", 82 if c >= 30 else 58 if c >= 10 else 40, "good" if c >= 10 else "flat", f"시가총액의 {p_(c, 0)}가 빚 없는 현금", f"빚을 다 갚고도 {amt(f['net_cash'], m)}이 남습니다. 시가총액의 {p_(c, 0)}입니다."
                      + (" 살 만한 것이 나올 때까지 회사도 함께 기다릴 수 있습니다." if c >= 30 else ""), f"빚 없는 현금이 시가총액의 {p_(c, 0)}입니다."))
    if up_v > 15 and k > 0:
        ratio = up_v / max(-down, 1)
        if ratio < 30:
            pool.append(F("asym", 80, "good" if ratio >= 1.5 else "flat", f"잃을 폭 {p_(-down, 0)}, 벌 폭 {p_(up_v, 0)}", f"정리 가치까지 떨어지면 {p_(-down, 0)}를 잃고, 장부가치를 되찾으면 {p_(up_v, 0)}를 법니다. " + (f"벌 폭이 {ratio:.1f}배 큽니다." if ratio >= 1.5 else "벌 폭이 잃을 폭보다 크지 않아 서두를 까닭이 없습니다."), f"정리 가치까지 −{-down:.0f}%, 장부가치까지 +{up_v:.0f}%입니다."))
    back = f["paid"] + f["bought"]
    if back > 0:
        yb = back / n / mc * 100
        pool.append(F("cat", 63 if yb >= 4 else 44, "good" if yb >= 2 else "flat", f"해마다 시가총액의 {p_(yb, 1)}를 주주에게 돌려준다", f"배당과 자사주로 해마다 시가총액의 {p_(yb, 1)}를 돌려줬습니다. " + (one_of(f, "할인이 저절로 좁혀지기를 기다리는 동안 손에 쥐는 돈입니다.", "값이 오르지 않아도 해마다 이만큼은 돌아옵니다.", "기다림이 공짜가 아니게 해 주는 돈입니다.") if yb >= 2 else "기다리는 값으로는 너무 적습니다."), f"배당과 자사주로 해마다 시가총액의 {p_(yb, 1)}를 돌려줬습니다."))
    if f["loss_days"]:
        pool.append(F("loss", 70, "bad", f"{J(years_text(f['loss_days']), '은')} 적자", f"{J(years_text(f['loss_days']), '은')} 순손실이었습니다. 자산이 아무리 많아도 손실이 이어지면 해마다 깎여 나갑니다."))
    checks = [("정리 가치 ÷ 시가총액", p_(k, 0), k >= 50), ("PBR 1배 이하", f"{mc / eq:.2f}배" if eq > 0 else "자본잠식", eq > mc),
              ("현금흐름 플러스인 해", f"{pos}/{tot}년" if tot else "자료 없음", None if not tot else pos == tot), ("빚보다 현금", amt(f["net_cash"], m) if ok(f["net_cash"]) else "자료 없음", None if not ok(f["net_cash"]) else f["net_cash"] >= 0)]
    score = min(max(k, -80), 120) * .5 + (0 if f["mixed"] == "hold" else min(max(fy or 0, -10), 20) * 1.5) + pos * 5 - (25 if any(x["kind"] == "melt" for x in pool) else 0) - 8 * len(f["loss_days"])
    parts = f["scrap_parts"]
    return {"pool": pool, "checks": checks, "lines": [("정리 가치에 해당하는 값", price(f["price"] * max(sc, 0) / mc, m)), ("장부가치에 해당하는 값", price(f["price"] * eq / mc, m))] if sc > 0 else [("장부가치에 해당하는 값", price(f["price"] * eq / mc, m))],
            "score": score, "gate": ok(fy) and fy > 0 and pos >= max(tot - 1, 1) and eq > mc * .9, "no": _say(pool, not (ok(fy) and fy > 0) and "fcf", "scrap"),
            "chart": {"t": "hbars", "title": "시장이 매긴 값과 회사가 가진 것", "f": "amt", "mkt": m, "rows": [["시가총액", mc, 1], ["장부가치", eq, 0], ["정리 가치", sc, 0], ["그중 현금", parts["cash"], 0]]}}


# ── 막스 ────────────────────────────────────────────────────────────────
def marks(f: dict, ctx: dict) -> dict[str, Any] | None:
    n, m, med = f["n"], f["mkt"], ctx.get("median_per")
    if n < 3 or not f.get("px") or not ok(f["t_opm"], f["opm_min"], f["opm_max"], f["pos5"]) or f["fin"]:
        return None
    red = f["t_opm"] <= 0
    pp = f["pos5"]
    ep = (f["t_opm"] - f["opm_min"]) / (f["opm_max"] - f["opm_min"]) * 100 if f["opm_max"] - f["opm_min"] >= 1 else 50.0
    per, pool = f["core_per"], []
    cut = (1 - per / med) * 100 if ok(per, med) else None
    where = "5년 최저가 부근" if pp <= 3 else "5년 최고가 부근" if pp >= 97 else f"5년 최저가와 최고가 사이의 {p_(pp, 0)} 높이"
    spot = "5년 최저가 부근" if pp <= 3 else f"5년 범위의 {p_(pp, 0)}"
    lowp, highp, lowe, highe = pp <= 35, pp >= 70, ep <= 35, ep >= 70
    both = f"주가는 5년 범위의 {p_(pp, 0)}, 이익률은 {p_(ep, 0)}"
    if red:
        deep = f["t_opm"] < -100
        pool.append(F("quad", 88, "bad", f"주가는 5년 범위의 {p_(pp, 0)}, 본업은 아직 적자" + ("" if deep else f"({p_(f['t_opm'])})"), f"주가는 {where}인데 " + ("최근 1년 영업손실이 매출보다 큽니다. " if deep else f"최근 1년 영업이익률이 {p_(f['t_opm'])}입니다. ") + f"이익의 자리를 따질 단계가 아니라, 흑자로 돌아설 때까지 버틸 돈이 있는지가 먼저입니다.", "본업은 최근 1년 적자입니다."))
    elif lowp and highe:
        pool.append(F("quad", 95, "good", f"{both} — 시장은 이 이익을 믿지 않는다",
                      f"영업이익률({p_(f['t_opm'])})은 {n}년 범위의 위쪽인데 주가는 {where}입니다. 시장이 이 이익은 오래 못 간다고 값을 매긴 것입니다."
                      + (f" 이익이 {p_(cut, 0)} 줄어야 비로소 시장 보통 PER({x_(med)})이 되니, 어지간한 실망은 이미 값에 들어 있습니다." if ok(cut) and cut >= 15 else ""),
                      f"이익률은 {n}년 범위의 위쪽인데 주가는 {spot}입니다."))
    elif lowp and lowe:
        pool.append(F("quad", 90, "flat", f"{both} — 회복에 거는 자리", f"주가는 {where}, 영업이익률({p_(f['t_opm'])})도 {n}년 범위의 바닥 쪽입니다. 싸다는 것과 곧 좋아진다는 것은 다른 말이라, 회복이 늦어도 버틸 수 있는지가 먼저입니다.", f"주가({spot})와 이익률({p_(f['t_opm'])})이 모두 바닥 쪽입니다."))
    elif highp and highe:
        pool.append(F("quad", 88, "bad", f"{both} — 모두가 좋다고 할 때", f"주가는 {where}, 영업이익률({p_(f['t_opm'])})도 {n}년 범위의 위쪽입니다. 나쁜 소식이 하나도 값에 들어 있지 않은 때입니다.", "주가도 이익률도 제 범위의 위쪽입니다."))
    elif highp and lowe:
        pool.append(F("quad", 92, "bad", f"{both} — 기대가 앞섰다", f"영업이익률({p_(f['t_opm'])})은 {n}년 범위의 바닥 쪽인데 주가는 {where}입니다. 값이 맞으려면 이익이 크게 살아나야 합니다.", "이익률은 바닥 쪽인데 주가는 위쪽입니다."))
    else:
        side = f"{both} — " + ("주가가 뒤처졌다" if pp < ep - 15 else "주가가 앞섰다" if pp > ep + 15 else "둘이 나란하다")
        pool.append(F("quad", 74, "good" if pp < ep - 15 else "bad" if pp > ep + 15 else "flat", side, f"주가는 {where}, 영업이익률은 {n}년 범위의 {p_(ep, 0)} 자리입니다. "
                      + ("이익이 먼저 좋아지고 주가가 아직 따라오지 않은 모습입니다." if pp < ep - 15 else "이익이 좋아질 것이라는 기대가 먼저 값에 들어갔습니다." if pp > ep + 15 else "한쪽으로 크게 기울지 않아, 서둘러 살 까닭도 팔 까닭도 뚜렷하지 않습니다."),
                      f"주가는 {spot}, 이익률은 {n}년 범위의 {p_(ep, 0)} 자리입니다."))
    if pp > 45:
        pool.append(F("spot", 71, "bad", f"주가가 5년 범위의 {p_(pp, 0)} — 남들이 두려워하는 값은 아니다", f"주가는 {where}입니다. " + one_of(f, "고점에서 내려왔더라도 여러 해로 보면 바닥과는 거리가 멀어, 남들이 겁에 질려 던지는 값이라고 보기 어렵습니다.", "실망한 사람이 없지는 않지만, 모두가 포기한 자리는 아닙니다.", "나쁜 소식이 더 나왔을 때 내려갈 자리가 아직 남아 있습니다."), f"주가는 {spot}로 바닥과 거리가 있습니다."))
    h = [v for _, v in f["per_hist"]]
    if len(h) >= 2 and ok(per) and min(h) <= 150:                    # 결산마다 이익이 거의 없던 회사의 PER 은 견줄 거리가 못 된다
        lo, hi = min(h), max(h)
        band = f"{x_(lo)} 안팎" if hi < lo * 1.08 else f"{lo:.1f}~{x_(hi)}" if hi <= 300 else f"{x_(lo)}보다 높은 값"
        if per < lo * .9:
            pool.append(F("mult", 84, "good", f"결산 때마다 PER {x_(lo)} 이상을 받던 회사가 {x_(per)}", f"지난 {len(h)}번의 결산일에 시장은 이 회사에 PER {band}{'을' if not band.endswith('배') else '를'} 매겼습니다. 지금은 {x_(per)}입니다. " + ("이익이 뛴 만큼 값이 따라오지 않았습니다." if (f["peak"] or 0) >= 1.6 else "이익은 그대로인데 시장의 기대가 식었습니다."),
                          f"결산일마다 받던 PER이 {band}{'이었' if not band.endswith('배') else '였'}는데 지금은 {x_(per)}입니다."))
        elif per > hi * 1.1 and hi <= 300:
            pool.append(F("mult", 83, "bad", f"결산 때마다 PER {x_(hi)} 이하였는데 지금은 {x_(per)}", f"지난 {len(h)}번의 결산일에는 가장 비쌀 때가 PER {x_(hi)}였는데 지금은 {x_(per)}입니다. 전보다 비싼 값에 전보다 큰 기대를 사는 자리입니다.", f"결산일마다 받던 PER은 {x_(hi)} 아래였습니다."))
    cv, nc = f["t_cover"], f["net_cash"]
    if ok(nc) and nc > 0:
        pool.append(F("live", 64, "good", f"회복이 늦어도 버틸 현금 {amt(nc, m)}", f"빚을 다 갚고도 현금이 {amt(nc, m)} 남습니다. 막스가 말하는 '틀려도 살아남는 투자'의 첫 조건은 갖췄습니다.", f"빚을 갚고 남는 현금이 {amt(nc, m)}이라 버틸 힘은 있습니다."))
    elif ok(cv) and cv < 3:
        pool.append(F("live", 90, "bad", "본업에서 번 돈으로는 이자를 못 낸다" + (f" — 영업이익률 {p_(f['t_opm'])}" if red else ""), "영업으로는 남긴 것이 없어, 이자를 내려면 모아 둔 돈을 헐거나 더 빌려야 합니다. 사이클이 돌아오기 전에 회사가 먼저 지칠 수 있습니다.", "본업에서 번 돈으로는 이자를 내지 못합니다.") if cv <= 0 else
                    F("live", 87, "bad", f"번 돈이 이자의 {cv:.1f}배 — 버틸 힘이 얇다", f"영업이익이 이자의 {cv:.1f}배뿐입니다. 사이클이 돌아오기 전에 회사가 먼저 지칠 수 있습니다.", f"번 돈이 이자의 {cv:.1f}배뿐입니다."))
    elif ok(cv) and cv < 5:
        pool.append(F("live", 60, "flat", f"번 돈은 이자의 {cv:.1f}배 — 넉넉하지는 않다", f"영업이익이 이자의 {cv:.1f}배입니다. 당장 쫓기지는 않지만, 이익이 반으로 줄면 이자를 내고 남는 것이 얼마 없습니다.", f"영업이익은 이자의 {cv:.1f}배입니다."))
    elif ok(cv):
        pool.append(F("live", 56, "good", f"이자의 {cv:,.0f}배를 번다", f"영업이익이 이자의 {cv:,.0f}배입니다. " + one_of(f, "이익이 반으로 줄어도 빚 때문에 쫓길 일은 없습니다.", "회복이 늦어져도 은행이 먼저 문을 두드리지는 않습니다.", "나쁜 해를 견딜 시간을 스스로 벌어 둔 회사입니다."), f"영업이익은 이자의 {cv:,.0f}배입니다."))
    if ok(per) and per >= 25:
        g = implied_growth(per)
        pool.append(F("hope", 82, "bad", f"값에 담긴 기대: 이익이 10년 동안 해마다 {p_(g, 0)}", f"PER {x_(per)}에 사서 해마다 9%를 벌려면 이익이 10년 동안 해마다 {p_(g, 0)}씩 늘어야 합니다. " + one_of(f, "좋은 회사인지가 아니라, 그 기대보다 더 좋을 수 있는지를 물어야 합니다.", "기대만큼만 해내면 남는 것이 없고, 모자라면 값이 먼저 내려옵니다.", "이 숫자가 벅차 보인다면, 이미 좋은 소식까지 값을 치른 셈입니다."), f"PER {x_(per)}에는 이익이 10년 동안 해마다 {p_(g, 0)}씩 는다는 기대가 담겼습니다."))
    hi_m = f["hi5"][1]
    if f["dd5"] <= -35:
        pool.append(F("fall", 72, "flat", f"{hi_m[:4]}년 {int(hi_m[5:])}월 고점에서 {p_(-f['dd5'], 0)} 내려왔다", f"5년 가운데 가장 비쌌던 {hi_m[:4]}년 {int(hi_m[5:])}월보다 {p_(-f['dd5'], 0)} 낮습니다. 그때 산 사람들의 실망이 지금 값에 들어 있습니다.", f"5년 고점({hi_m[:4]}년 {int(hi_m[5:])}월)보다 {p_(-f['dd5'], 0)} 낮습니다."))
    checks = [("주가 자리(5년 범위)", p_(pp, 0), pp <= 40), ("이익률 자리", f"범위의 {p_(ep, 0)}", None), ("이자보다 5배 이상 번다", "순현금" if ok(nc) and nc > 0 else f"{cv:,.0f}배" if ok(cv) else "자료 없음", True if ok(nc) and nc > 0 else None if not ok(cv) else cv >= 5),
              ("PER, 시장 보통보다", x_(per) if ok(per) else "적자", None if not ok(per, med) else per <= med)]
    score = (60 - pp) * .6 + (min(cut, 80) * .5 if ok(cut) else -20) + (10 if ok(nc) and nc > 0 else min((cv or 0), 10)) - (20 * len(f["loss_days"][-2:])) - (12 if lowp and highe and f["cyclic"] else 0)
    mid = (f["hi5"][0] + f["lo5"][0]) / 2
    return {"pool": pool, "checks": checks, "lines": [("5년 범위의 한가운데 값", price(mid, m)), ("나눠 살 때 다음 값(−10%)", price(f["price"] * .9, m))], "score": score,
            "gate": pp <= 45 and ok(per) and (ok(nc) and nc > 0 or (cv or 0) >= 4), "no": _say(pool, pp > 45 and "spot", (cv or 9) < 3 and "live", "hope", "quad"),
            "chart": {"t": "gauge", "title": "지난 5년 범위에서 지금 자리", "rows": [["주가", round(pp), price(f["lo5"][0], m), price(f["hi5"][0], m)], ["이익률", round(ep), p_(f["opm_min"]), p_(f["opm_max"])]]}}


# ── 템플턴 ───────────────────────────────────────────────────────────────
def templeton(f: dict, ctx: dict) -> dict[str, Any] | None:
    n, m, per = f["n"], f["mkt"], f["core_per"]
    if n < 3 or not ok(per):
        return None
    peer = (ctx.get("peers") or {}).get(f.get("industry") or "") or {}
    kr, us = peer.get("KR") or {}, peer.get("US") or {}
    here, there = (kr, us) if m == "KR" else (us, kr)
    far = "미국" if m == "KR" else "한국"
    home = "한국" if m == "KR" else "미국"
    ind = ctx.get("ind_ko", {}).get(f.get("industry") or "", "같은 업종")
    pool: list[Finding] = []
    allp = sorted((here.get("pers") or []) + (there.get("pers") or []))
    if f["oneoff"]:
        pool.append(F("oneoff", 98, "bad", f"PER {x_(f['per'])}는 착시 — 본업 이익으로는 {x_(per)}", f"순이익 {amt(f['t_ni'], m)}이 영업이익 {amt(f['t_op'], m)}보다 많습니다. 자산을 판 것 같은 한 번뿐인 이익이 들어 있어, 본업만으로 계산하면 PER {x_(per)}입니다.", f"일회성 이익을 빼면 PER {x_(per)}입니다."))
    if len(allp) >= 5:
        rank = min(sum(1 for v in allp if v < per * .999) + 1, len(allp))
        gap = (per / there["med"] - 1) * 100 if there.get("med") and there["n"] >= 3 else None
        if ok(gap):
            pool.append(F("world", 90 if gap <= -30 else 78, "good" if gap < -10 else "flat" if gap < 10 else "bad", f"{far}의 같은 업종은 PER {x_(there['med'])}, 여기는 {x_(per)}",
                          f"{ind}의 가운데 값이 {home} PER {x_(here.get('med'))}, {far} {x_(there['med'])}입니다. 이 회사는 {x_(per)}로 두 나라 {len(allp)}곳 가운데 {'가장' if rank == 1 else f'{rank}번째로'} 쌉니다. "
                          + (f"같은 일을 하는 회사를 {far}에서 사면 {there['med'] / per:.1f}배를 줘야 합니다." if gap <= -30 else ""),
                          f"{ind}은 {home} PER {x_(here.get('med'))}, {far} {x_(there['med'])}이고 여기는 {x_(per)}입니다."))
        elif rank > len(allp) * .75:
            late = len(allp) - rank + 1
            pool.append(F("world", 76, "bad", f"{ind} {len(allp)}곳 가운데 {'가장' if late == 1 else f'{late}번째로'} 비싸다", f"{ind} {len(allp)}곳의 가운데 PER은 {x_(allp[len(allp) // 2])}인데 이 회사는 {x_(per)}입니다. 같은 일을 하는 회사를 더 싸게 살 자리가 {rank - 1}곳 있습니다.", f"{ind} {len(allp)}곳 가운데 비싼 쪽입니다."))
        else:
            pool.append(F("world", 76, "good" if rank <= len(allp) / 3 else "flat", f"{ind} {len(allp)}곳 가운데 {'가장' if rank == 1 else f'{rank}번째로'} 싸다", f"{ind} {len(allp)}곳의 가운데 PER은 {x_(allp[len(allp) // 2])}이고 이 회사는 {x_(per)}입니다. 싼 순서로 {rank}번째입니다.", f"{ind} {len(allp)}곳 가운데 {rank}번째로 쌉니다."))
    if f.get("px"):
        hi, hm = f["hi5"]
        gone = len(f["months"]) - 1 - f["months"].index(hm)
        if f["dd5"] <= -30 and gone >= 6:
            t = f"{gone // 12}년 {gone % 12}개월" if gone >= 12 and gone % 12 else f"{gone // 12}년" if gone >= 12 else f"{gone}개월"
            k = min(range(n), key=lambda i: abs((C.month_at(f["months"], f["days"][i]) or 0) - f["months"].index(hm)))      # 고점에 가장 가까운 결산
            was, now_ = f["ni"][k], f["core_ni"]
            tail = calc = ""
            if ok(was, now_) and was > 0 and f["days"][k] != f["t_end"]:
                e = C.growth(was, now_)
                calc = f"그 사이 이익은 {amt(was, m)}에서 {amt(now_, m)}으로 {grew(e)}었습니다."
                tail = (f"그 사이 이익은 {year_name(f['days'][k])} {amt(was, m)}에서 {amt(now_, m)}으로 {grew(e)}었습니다. "
                        + ("값만 떨어지고 이익은 남았습니다." if e >= -10 else "이익도 함께 줄었으니 비관에는 이유가 있습니다." if e < -30 else "이익이 준 것보다 값이 훨씬 더 빠졌습니다."))
            pool.append(F("gloom", 88 if gone >= 18 else 80, "good" if "이유가" not in tail else "flat", f"{t}째 외면받은 주식, 고점보다 {p_(-f['dd5'], 0)} 낮다", f"{hm[:4]}년 {int(hm[5:])}월을 꼭대기로 {t} 동안 {p_(-f['dd5'], 0)} 내려왔습니다. {tail}", f"{t}째 내려와 고점보다 {p_(-f['dd5'], 0)} 낮습니다. {calc}"))
    peaky = ok(f["peak"], f["avg_per"]) and f["peak"] >= 1.6 and (f["cyclic"] or f["drop"] >= 40)      # 경기 정점의 이익에 성장률까지 곱하면 안 된다
    g = 0 if peaky else min(max(min(known([f["rev_cagr"], f["ni_cagr"]]) or [0]), 0), 15)
    fwd = f["avg_per"] if peaky else per / (1 + g / 100) ** 5
    if peaky:
        pool.append(F("five", 87 if fwd > 9 else 80, "bad" if fwd > 9 else "good", f"보통 해의 이익으로 나누면 {x_(fwd)}",
                      f"지금 이익은 {n}년 평균의 {f['peak']:.1f}배입니다. 경기가 좋은 해의 이익을 5년 뒤까지 끌고 갈 수는 없어 평균 이익으로 나누면 {x_(fwd)}입니다. " + ("그래도 충분히 쌉니다." if fwd <= 7 else "생각만큼 싸지 않습니다." if fwd > 9 else ""), f"평소의 {f['peak']:.1f}배인 이익 대신 평균 이익으로 나누면 {x_(fwd)}입니다."))
    else:
        pool.append(F("five", 82 if fwd <= 5.5 else 60, "good" if fwd <= 7 else "flat", f"5년 뒤 이익으로 나누면 {x_(fwd)}",
                      (f"지난 성장세를 깎아 이익이 해마다 {p_(g, 0)}만 는다고 쳐도 지금 값은 5년 뒤 이익의 {x_(fwd)}입니다." if g >= 1 else f"이익이 5년 동안 전혀 늘지 않는다고 쳐도 {x_(fwd)}입니다.") + (" 그가 즐겨 찾던 5배 안팎입니다." if fwd <= 5.5 else ""), f"성장을 {p_(g, 0)}로 낮춰 잡은 5년 뒤 이익으로는 {x_(fwd)}입니다." if g >= 1 else ""))
    if not f["loss_days"]:
        low = f"가장 나쁜 해가 {year_name(f['min_day'])}의 {amt(f['min_ni'], m)}입니다."
        fell = bool(f.get("px")) and f["dd5"] <= -30
        pool.append(F("resil", 64 if fell else 52, "good", f"주가가 {p_(-f['dd5'], 0)} 빠지는 동안에도 적자는 없었다" if fell else f"가장 나빴던 해에도 {amt(f['min_ni'], m)}을 벌었다",
                      f"주가가 크게 밀리는 동안에도 {n}년 내내 흑자였습니다. {low}" if fell else f"{n}년 내내 흑자였습니다. {low}", low))
    else:
        pool.append(F("resil", 85, "bad", f"{J(years_text(f['loss_days']), '은')} 적자였다", f"{J(years_text(f['loss_days']), '은')} 적자였고, 그때 잃은 돈이 {amt(-sum(v for v in known(f['ni']) if v < 0), m)}입니다. " + ("낮은 PER은 좋은 해의 이익으로 나눈 값이라는 점을 잊지 말아야 합니다." if per <= (ctx.get("median_per") or 15) else "적자를 벗어난 지 얼마 되지 않은 회사에 시장 보통보다 비싼 값을 치르는 셈입니다."), f"{J(years_text(f['loss_days']), '은')} 적자였습니다."))
    if ok(f["qop_y"]) and f["qop_y"] <= -15:
        pool.append(F("falling", 91, "bad", f"최근 분기 영업이익은 1년 전보다 {p_(f['qop_y'], 0)}", f"가장 최근 분기 영업이익이 1년 전보다 {p_(-f['qop_y'], 0)} 줄었습니다. 지난 네 분기로 계산한 PER {x_(per)}는 이 속도가 이어지면 금세 옛 숫자가 됩니다.", f"최근 분기 영업이익이 1년 전보다 {p_(-f['qop_y'], 0)} 줄었습니다."))
    if ctx.get("median_per"):
        k = per / ctx["median_per"] * 100
        times = p_(k, 0) if k < 200 else f"{k / 100:.1f}배" if k < 1500 else "열 배가 넘는"
        pool.append(F("mkt", 57, "good" if k <= 60 else "flat" if k < 200 else "bad", f"시장 보통의 {times} 값", f"{home} 시장의 가운데 PER은 {x_(ctx['median_per'])}입니다. 이 회사는 {x_(per)}로, 같은 1원의 이익을 시장 보통의 {times} 값에 사는 셈입니다.", f"시장 보통 PER({x_(ctx['median_per'])})의 {times} 값입니다."))
    checks = [("같은 업종보다 싼가", f"{x_(per)} / {x_(there.get('med') or here.get('med'))}", None if not (there.get("med") or here.get("med")) else per < (there.get("med") or here.get("med"))),
              ("시장 보통의 60% 이하", f"{x_(per)} / {x_(ctx.get('median_per'))}", None if not ctx.get("median_per") else per <= ctx["median_per"] * .6),
              ("적자 없는 해", f"{n - len(f['loss_days'])}/{n}년", not f["loss_days"]), ("5년 뒤 이익의 7배 이하", x_(fwd), fwd <= 7)]
    med = ctx.get("median_per") or 15
    score = (1 - per / med) * 60 + (min(-f["dd5"], 70) * .4 if f.get("px") else 0) - 15 * len(f["loss_days"]) - (20 if ok(f["qop_y"]) and f["qop_y"] <= -30 else 0) + (15 if there.get("med") and per < there["med"] * .6 else 0)
    rows = [["이 회사", per, 1]] + ([[f"{home} 같은 업종", here["med"], 0]] if here.get("med") and here["n"] >= 3 else []) + ([[f"{far} 같은 업종", there["med"], 0]] if there.get("med") and there["n"] >= 3 else []) + ([[f"{home} 시장 보통", ctx["median_per"], 0]] if ctx.get("median_per") else [])
    return {"pool": pool, "checks": checks, "lines": [("시장 보통 PER의 60%가 되는 값", price(f["price"] * med * .6 / per, m))], "score": score, "gate": len(f["loss_days"]) <= 1 and per <= med * .7 and fwd <= 10, "no": _say(pool, "oneoff", len(f["loss_days"]) > 1 and "resil", per > med * .7 and "mkt", "five"),
            "chart": {"t": "hbars", "title": "같은 1원의 이익에 매긴 값(PER)", "f": "x", "rows": rows} if len(rows) >= 2 else None}


# ── 소로스 ───────────────────────────────────────────────────────────────
def soros(f: dict, ctx: dict) -> dict[str, Any] | None:
    m, sp = f["mkt"], f.get("split")
    if not f.get("px") or not ok(f["m12"]):
        return None
    pool: list[Finding] = []
    since = None
    if sp:
        since = year_name(sp["day"]) + (" 말" if sp["day"][5:7] == "12" else "")
        p, e, k = sp["price"], sp["earn"], sp["mult"]
        if not ok(p, e):
            pass
        elif p > 10 and e <= 0:
            pool.append(F("split", 97, "flat", f"값은 {up_(p)}, 이익은 {up_(e)} — 전부 믿음이 끌어올렸다", f"{since} 뒤로 주가는 {f'{p / 100 + 1:.1f}배가 됐는데' if p >= 150 else f'{p_(p)} 올랐는데'} 이익은 {p_(-e, 0)} 줄었습니다. 그래서 PER이 {x_(sp['per0'])}에서 {x_(sp['per1'])}로 뛰었습니다. 실적 없이 오른 값은 오르는 동안만 옳습니다.", f"이익은 {p_(-e, 0)} 줄었는데 PER만 {x_(sp['per0'])}에서 {x_(sp['per1'])}로 뛰었습니다."))
        elif p > 10 and k > 0:
            sh = (1 - min(max(sp["share"], 0), 1)) * 100 if ok(sp["share"]) else None
            pool.append(F("split", 93, "flat", f"오른 값의 {p_(sh, 0)}는 실적이 아니라 기대" if sh else "이익과 기대가 함께 올렸다", f"{since} 뒤로 주가가 {p_(p, 0)} 오르는 동안 이익은 {grew(e)}었고, 나머지는 PER이 {x_(sp['per0'])}에서 {x_(sp['per1'])}로 높아진 몫입니다. " + ("실적이 믿음을 받쳐 주는 동안은 고리가 돕니다." if (sh or 0) < 50 else "믿음이 실적보다 앞서 달리고 있습니다."),
                          f"{since} 뒤 이익은 {p_(e, 0, True)}, PER은 {x_(sp['per0'])}에서 {x_(sp['per1'])}로 올랐습니다."))
        elif p > 10 and abs((1 + p / 100) / (1 + e / 100) - 1) < .05:
            pool.append(F("split", 84, "good", f"값 {p_(p, 0, True)}, 이익 {p_(e, 0, True)} — 나란히 올랐다", f"{since} 뒤로 주가가 {p_(p, 0)} 오르는 동안 이익도 {p_(e, 0)} 늘어, PER은 {x_(sp['per0'])}에서 {J(x_(sp['per1']), '으로')} 거의 그대로입니다. 오른 값이 실적으로 설명됩니다. " + ("다만 이미 비싼 값이라, 이익이 이 속도로 늘어 주어야 겨우 제자리입니다." if sp["per1"] > max(40, (ctx.get("median_per") or 15) * 2) else "기대가 부풀린 몫이 없으니 꺼질 거품도 적습니다."), f"값({p_(p, 0, True)})과 이익({p_(e, 0, True)})이 나란히 올랐습니다."))
        elif p > 10 and sp["per1"] > max(40, (ctx.get("median_per") or 15) * 2):
            pool.append(F("split", 88, "flat", f"값은 {up_(p)}, 이익은 {up_(e)} — 실적이 기대를 뒤쫓는 중", f"{since} 뒤로 주가가 {p_(p, 0)} 오르는 동안 이익은 {grew(e)}었습니다. PER은 {x_(sp['per0'])}에서 {x_(sp['per1'])}로 내려왔지만 여전히 시장 보통의 몇 배입니다. 먼저 부푼 기대를 이익이 메워 가는 중이라, 이익의 속도가 꺾이는 순간 고리가 거꾸로 돕니다.", f"이익이 빨리 늘어 PER은 {x_(sp['per0'])}에서 {x_(sp['per1'])}로 내려왔지만 아직 높습니다."))
        elif p > 10:
            pool.append(F("split", 90, "good", f"값은 {up_(p)}, 이익은 {up_(e)} — 믿음이 실적을 못 따라왔다", f"{since} 뒤로 주가가 {p_(p, 0)} 올랐지만 이익은 그보다 빨리 {grew(e)}었습니다. PER은 {x_(sp['per0'])}에서 {x_(sp['per1'])}로 오히려 낮아졌습니다. 거품이 아니라, 시장이 아직 믿지 않는 상승입니다.", f"이익이 값보다 빨리 늘어 PER은 {x_(sp['per0'])}에서 {x_(sp['per1'])}로 내려왔습니다."))
        else:
            pool.append(F("split", 80, "bad", f"{since} 뒤로 주가는 {p_(p, 0, True)}", f"{since} 뒤로 주가는 {up_(p)}, 이익은 {up_(e)}입니다. " + (one_of(f, "실적은 나아졌는데 값은 내렸으니, 사람들이 이 회사의 이야기를 믿지 않게 된 자리입니다.", "값과 실적이 서로를 밀어 주는 모습은 아닙니다.") if p < 0 < e else
                                                               one_of(f, "실적과 값이 서로를 끌어내리는 고리입니다.", "돌아서는 계기가 보이기 전까지는 물러서 있을 자리입니다.") if p < 0 else
                                                               one_of(f, "오르는 고리가 돌고 있다고 보기 어렵습니다.", "값이 제자리라, 어느 쪽으로도 고리가 시작되지 않았습니다."))))
    m3, m12 = f["m3"], f["m12"]
    if ok(m3, m12) and m12 > 0:
        pace = ((1 + m12 / 100) ** .25 - 1) * 100                  # 1년을 석 달로 나눈 평균 속도
        if m3 > pace * 1.6 and m3 > 12:
            pool.append(F("stage", 85, "flat", f"최근 석 달이 가장 가파르다({p_(m3, 0, True)})", f"1년 상승을 석 달 평균으로 나누면 {p_(pace, 0)}씩인데, 최근 석 달은 {p_(m3, 0)} 올랐습니다. 눈덩이가 스스로 커지는 가속 구간입니다. 가장 많이 벌지만 끝에 가까운 구간이기도 합니다.", f"최근 석 달 {p_(m3, 0, True)}로 1년 평균 속도({p_(pace, 0)})보다 가파릅니다."))
        elif m3 < pace * .3:
            pool.append(F("stage", 82, "bad", f"최근 석 달은 {p_(m3, 0, True)} — 시험대에 올랐다", f"1년 동안 {p_(m12, 0)} 올랐지만 최근 석 달은 {p_(m3, 0, True)}입니다. 소로스의 그림에서는 믿음이 한 번 시험받는 자리입니다. 여기서 다시 고점을 넘으면 더 멀리 가고, 못 넘으면 무너지기 시작합니다.", f"1년은 {p_(m12, 0, True)}인데 최근 석 달은 {p_(m3, 0, True)}로 시험대에 올랐습니다."))
        else:
            hot = m3 >= 25
            pool.append(F("stage", 60, "flat" if hot else "good", f"석 달에 {p_(m3, 0)} — 1년 내내 빠르게 올랐다" if hot else f"석 달에 {p_(m3, 0)} — 고르게 오르는 중",
                          f"최근 석 달 {p_(m3, 0)}로, 1년 평균 속도({p_(pace, 0)})와 비슷합니다. " + ("쉬지 않고 빠르게 올라, 조금만 멈춰도 놀라 파는 사람이 나오는 구간입니다." if hot else "아직 과열도 이탈도 아닙니다."),
                          f"석 달 {p_(m3, 0, True)}로 1년 평균과 비슷한 속도입니다."))
    s = f.get("share_chg")
    if ok(s) and s >= 5 and f["m36"] and f["m36"] > 50:
        pool.append(F("loop", 78, "flat", f"비싸진 주식으로 {p_(s)} 더 찍어 키웠다", f"주가가 오르는 동안 주식 수가 {p_(s)} 늘었습니다. 높은 주가로 돈과 사람을 끌어와 사업을 키우고, 커진 사업이 다시 주가를 올리는 고리 — 소로스가 말한 재귀성 그대로입니다. 주가가 꺾이면 이 고리는 거꾸로 돕니다.", f"그동안 주식 수도 {p_(s)} 늘었습니다."))
    cp = known(f.get("capex") or [])
    if len(cp) >= 2 and cp[-2] < 0:
        cg = C.growth(-cp[-2], -cp[-1])
        if ok(cg) and cg >= 40 and m12 > 20:
            pool.append(F("capex", 73, "flat", f"주가가 오르자 설비투자도 {p_(cg)} 늘렸다", f"설비투자가 한 해 사이 {p_(cg)} 늘었습니다. 높은 주가가 투자를 부르고 투자가 다음 기대를 만드는 고리가 돌고 있습니다.", f"설비투자도 한 해 사이 {p_(cg)} 늘렸습니다."))
    h = [v for _, v in f.get("per_hist") or []]
    if len(h) >= 2 and ok(f.get("core_per")) and f["core_per"] > max(h) * 1.2:
        pool.append(F("stretch", 79, "bad", f"PER {x_(f['core_per'])} — 지난 결산들보다 높다", f"결산일마다 매겨진 PER은 가장 높을 때가 {x_(max(h))}였는데 지금은 {x_(f['core_per'])}입니다. 전에 없던 기대가 붙었습니다.", f"PER {x_(f['core_per'])}는 지난 결산일들의 가장 높은 값({x_(max(h))})을 넘습니다."))
    off, v200, mm = f.get("off_hi"), f.get("vs200"), ctx.get("median_m12")
    if ok(off) and off >= -5 and m12 > 0:
        pool.append(F("high", 74, "good", f"1년 고점에서 {p_(-off, 1)} 아래 — 물린 사람이 거의 없다" if off < -.5 else "1년 고점을 새로 쓰는 중", f"주가가 1년 고점에서 {p_(-off, 1)} 아래입니다. 위에서 본전을 기다리며 팔 사람이 거의 없어, 새 소식 없이도 값이 가볍게 움직이는 자리입니다.",
                      f"1년 고점에서 {p_(-off, 1)} 아래입니다."))
    if ok(mm) and m12 - mm >= 30:
        pool.append(F("lead", 67, "good", f"시장 보통 종목보다 {m12 - mm:,.0f}%p 더 올랐다", f"1년 동안 이 시장의 보통 종목이 {p_(mm, 0, True)} 움직일 때 {p_(m12, 0, True)}였습니다. 시장 전체가 밀어 올린 것이 아니라 이 종목에만 돈이 몰린 상승입니다.",
                      f"1년 상승률이 시장 보통보다 {m12 - mm:,.0f}%p 높습니다."))
    ma = f["price"] / (1 + v200 / 100) if ok(v200) else None
    if ok(v200) and v200 <= 0:
        pool.append(F("stop", 91, "bad", f"이미 200일선보다 {p_(-v200, 0)} 아래에 있다", f"주가가 200일선({price(ma, m)})보다 {p_(-v200, 0)} 아래입니다. " + one_of(f, "오르던 고리가 한 번 끊긴 뒤라, 그의 규칙대로라면 벌써 내렸어야 할 자리입니다.", "믿음이 꺾인 뒤에는 좋은 소식에도 파는 사람이 먼저 나옵니다.", "다시 이 선을 넘어서기 전까지는 오르는 이야기가 살아났다고 보지 않습니다."), f"200일선보다 {p_(-v200, 0)} 아래입니다."))
    elif ok(v200):
        pool.append(F("stop", 66, "flat" if v200 < 40 else "bad", f"내릴 선까지 {p_((1 - 1 / (1 + v200 / 100)) * 100, 0)}", f"추세가 꺾였다고 볼 200일선은 {price(ma, m)}입니다. 지금 값에서 {p_((1 - 1 / (1 + v200 / 100)) * 100, 0)} 아래라, " + ("신호가 왔을 때는 이미 많이 내준 뒤입니다. 크게 싣기 어려운 자리입니다." if v200 >= 40 else "틀렸을 때 잃는 폭이 정해져 있습니다."), f"내릴 선(200일선 {price(ma, m)})까지 {p_((1 - 1 / (1 + v200 / 100)) * 100, 0)} 남았습니다."))
    checks = [("1년 수익률 30% 이상", p_(m12, 0, True), m12 >= 30), ("이익도 함께 늘었나", p_(sp["earn"], 0, True) if sp else "계산 불가", None if not sp else sp["earn"] > 0),
              ("고점에서 10% 안", p_(off, 0, True) if ok(off) else "자료 없음", None if not ok(off) else off >= -10), ("200일선 위", p_(v200, 0, True) if ok(v200) else "자료 없음", None if not ok(v200) else v200 > 0)]
    score = min(m12, 250) * .25 + (min(sp["earn"], 150) * .25 if sp else 0) + (min(v200, 60) * .3 if ok(v200) else 0) - (20 if sp and sp["earn"] <= 0 else 0)
    chart = None
    if sp:
        chart = {"t": "div", "title": f"{since} 뒤로 달라진 것", "rows": [["주가", round(sp["price"]), 1], ["이익", round(sp["earn"]), 0], ["배수(PER)", round(sp["mult"]), 0]]}
    return {"pool": pool, "checks": checks, "lines": [("추세가 꺾였다고 보는 값(200일선)", price(ma, m))] if ma else [], "score": score, "gate": m12 >= 30, "no": _say(pool, (v200 or 0) <= 0 and "stop", "split", "stage"), "chart": chart}


# ── 드러켄밀러 ────────────────────────────────────────────────────────────
def druckenmiller(f: dict, ctx: dict) -> dict[str, Any] | None:
    m, q, op, rev = f["mkt"], f["q"], f["qop"], f["qrev"]
    use, what = (op, "영업이익") if len(known(op)) >= 4 else (f["qni"], "순이익")
    if len(q) < 4 or len(known(use)) < 4:
        return None
    v = [(d, x) for d, x in zip(q, use)]
    last, prev = v[-1][1], v[-2][1]
    if not ok(last, prev):
        return None
    pool: list[Finding] = []
    k = C._streak([x for _, x in v])
    first = v[max(len(v) - 1 - abs(k), 0)] if k else v[0]
    y = C.growth(v[-5][1], last) if len(v) >= 5 and ok(v[-5][1]) else None
    # 철을 타는 회사는 앞 분기와 견주면 거꾸로 읽힌다 — 애플은 해마다 연말 뒤 세 분기 내리 줄지만 1년 전보다는 늘고 있었다(2026-12-27: '연속 감소' 48곳 가운데 20곳이 그랬다)
    season, short = k <= -2 and ok(y) and y > 0, k >= 3 and ok(y) and y <= 0
    if short:
        pool.append(F("streak", 86, "bad", f"{k}분기 내리 늘었어도 1년 전에는 못 미친다", f"{what}이 {quarter_name(first[0])}부터 {k}분기 내리 늘었지만, {amt(last, m)}은 1년 전 같은 분기({amt(v[-5][1], m)})보다 {p_(abs(y))} 적습니다. 바닥에서 되돌아오는 중이지, 전보다 더 버는 단계는 아닙니다.", f"{what}은 {k}분기 내리 늘었지만 1년 전보다 {p_(abs(y))} 적습니다."))
    elif k >= 3:
        pool.append(F("streak", 88, "good", f"{what}이 {k}분기 연속 늘어 {amt(last, m)}", f"{what}이 {quarter_name(first[0])} {amt(first[1], m)}에서 {quarter_name(v[-1][0])} {amt(last, m)}까지 {k}분기 내리 늘었습니다.", f"{what}이 {k}분기 연속 늘어 {amt(last, m)}이 됐습니다."))
    elif k <= -2 and not season:
        pool.append(F("streak", 92, "bad", f"{what}이 {-k}분기 연속 줄어 {amt(last, m)}", f"{what}이 {quarter_name(first[0])} {amt(first[1], m)}에서 {quarter_name(v[-1][0])} {amt(last, m)}까지 {-k}분기 내리 줄었습니다. 드러켄밀러라면 값이 싸 보여도 손대지 않을 흐름입니다.", f"{what}이 {-k}분기 연속 줄었습니다."))
    steps = [C.growth(a[1], b[1]) for a, b in zip(v, v[1:])]
    r3 = [s for s in steps[-3:]]
    if len(r3) == 3 and ok(*r3) and all(s > 0 for s in r3):
        t = " → ".join(p_(s, 0, True) for s in r3)
        if ok(y) and y <= 0:
            pass                                                       # 1년 전보다 못한 회사의 '속도'는 되돌아오는 속도일 뿐이다
        elif r3[2] < r3[1] < r3[0] and r3[2] < r3[0] * .7:
            pool.append(F("accel", 90, "bad", f"늘고는 있지만 속도는 준다: {t}", f"분기마다 {what}이 늘어난 폭이 {t}로 작아지고 있습니다. 이익은 아직 늘지만, 그가 가장 먼저 보는 것은 속도가 꺾이는 순간입니다.", f"분기 증가 폭은 {t}로 작아지고 있습니다."))
        elif r3[2] > r3[1] > r3[0] and r3[2] <= 300 and (not ok(y) or y > r3[2]):          # 1년 걸려 는 것보다 한 분기에 더 늘었다면 그 분기가 원래 대목이다(코스트코)
            pool.append(F("accel", 93, "good", f"늘어나는 속도가 빨라진다: {t}", f"분기마다 {what}이 늘어난 폭이 {t}로 커지고 있습니다. " + one_of(f, "좋은 정도가 아니라 '더 빨리 좋아지는' 구간이라, 그가 크게 거는 모습입니다.", "그가 찾는 것은 좋은 회사가 아니라 이렇게 속도가 붙는 순간입니다.", "이 속도가 다음 분기에도 이어지는지가 그에게는 값보다 먼저입니다."), f"분기 증가 폭은 {t}로 커지고 있습니다."))
    rest = [x for _, x in v[-5:] if ok(x)]
    low_base = ok(y) and y >= 100 and len(rest) == 5 and v[-5][1] < mean(rest[1:]) * .45
    if ok(y):
        pool.append(F("yoy", 78, "good" if y > 20 else "bad" if y < 0 else "flat", f"{quarter_name(v[-1][0])} {what}, 1년 전보다 {p_(y, 0, True)}" if y < 150 else f"{quarter_name(v[-1][0])} {what}이 1년 전의 {y / 100 + 1:.1f}배",
                      f"{quarter_name(v[-1][0])} {what}은 {amt(last, m)}으로 1년 전 같은 분기({amt(v[-5][1], m)})" + (f"의 {y / 100 + 1:.1f}배입니다." if y >= 150 else f"보다 {p_(abs(y))} {'늘었습니다' if y >= 0 else '줄었습니다'}.") + (f" 앞 분기보다는 줄었지만, 철을 타는 장사는 지난해 같은 분기와 견줘야 속도가 보입니다." if season else " 다만 1년 전 그 분기가 유난히 나빴던 덕이 커서, 다음 분기부터는 이만한 숫자가 나오기 어렵습니다." if low_base else ""),
                      f"최근 분기 {what}은 {amt(last, m)}으로 1년 전{f'의 {y / 100 + 1:.1f}배' if y >= 150 else f'보다 {p_(y, 0, True)}'}입니다."))
    if len(q) >= 5 and ok(rev[-1], rev[-5], op[-1] if op else None, op[-5] if op else None) and rev[-1] > rev[-5]:
        inc = (op[-1] - op[-5]) / (rev[-1] - rev[-5]) * 100
        nowm = op[-1] / rev[-1] * 100
        if inc > 100 and rev[-1] / rev[-5] > 1.05:
            pool.append(F("incr", 83, "good", f"매출이 {amt(rev[-1] - rev[-5], m)} 늘 때 영업이익은 {amt(op[-1] - op[-5], m)} 늘었다", f"1년 전보다 매출은 {amt(rev[-1] - rev[-5], m)}, 영업이익은 {amt(op[-1] - op[-5], m)} 늘었습니다. 더 판 데다 비용까지 줄었다는 뜻입니다. 이런 분기는 되풀이되기 어려워, 다음 분기에 절반만 이어져도 성공입니다.", "매출이 는 것보다 영업이익이 더 많이 늘었습니다."))
        elif inc > 0 and rev[-1] / rev[-5] > 1.08:
            pool.append(F("incr", 81 if inc > nowm * 1.2 else 58, "good" if inc >= nowm else "flat", f"더 판 100원에서 {inc:.0f}원이 이익으로 남았다", f"1년 전보다 매출이 {amt(rev[-1] - rev[-5], m)} 늘 때 영업이익은 {amt(op[-1] - op[-5], m)} 늘었습니다. 더 판 100원 가운데 {inc:.0f}원이 이익으로 떨어진 셈"
                          + (f"이라, 지금 이익률({p_(nowm)})은 더 오를 여지가 있습니다." if inc > nowm * 1.05 else "입니다."), f"1년 사이 더 판 100원에서 {inc:.0f}원이 이익으로 남았습니다."))
    fy = next((i for i, d in enumerate(f["days"]) if len(v) >= 5 and d >= v[-5][0]), None)                # 1년 전 같은 분기가 들어 있는 결산
    base = f["op"][fy] if fy is not None else None
    if last > 0 and not f["fin"] and what == "영업이익" and ok(y, base, f["core_per"], f["t_op"]) and base > 0 and f["t_op"] > 0 and f["core_per"] <= 300:
        run = f["core_per"] * f["t_op"] / (base * (1 + y / 100))                              # 지금 PER 을 영업이익이 달라지는 만큼만 옮긴다 — 순이익 PER 과 영업이익 PER 을 섞어 견주지 않는다
        pace = f"최근 분기 이익은 1년 전의 {y / 100 + 1:.1f}배" if y >= 150 else f"최근 분기 이익은 1년 전보다 {p_(y, 0, True)}"
        if ok(f["core_per"]) and run < f["core_per"] * .75 and y > 0:
            pool.append(F("run", 76, "good", f"이 속도가 이어지면 PER {x_(run)}", f"지난 1년 이익으로는 PER {x_(f['core_per'])}지만, {pace}입니다. 이 속도가 네 분기 이어진다고 치면 PER은 {x_(run)}입니다. 뒤를 보는 숫자와 앞을 보는 숫자가 이만큼 다릅니다.", f"이 속도가 이어진다고 치면 PER은 {x_(run)}입니다."))
        elif ok(f["core_per"]) and run > f["core_per"] * 1.35 and y < 0:
            pool.append(F("run", 84, "bad", f"이 속도가 이어지면 PER {x_(run)}로 비싸진다", f"지난 1년 이익으로는 PER {x_(f['core_per'])}지만, {pace}입니다. 이 속도가 네 분기 이어진다고 치면 PER은 {x_(run)}입니다. 좋은 시절의 숫자가 아직 PER에 남아 있습니다.", f"이 속도가 이어진다고 치면 PER은 {x_(run)}로 비싸집니다."))
    if ok(f["m6"]) and ok(y) and y > 30 and f["m6"] < 0:
        pool.append(F("lag", 80, "flat", f"이익은 뛰는데 주가는 반년째 {p_(f['m6'], 0, True)}", f"이익이 1년 새 {growing(y)} 동안 주가는 최근 반년 {p_(f['m6'], 0, True)}입니다. 시장이 다음 분기의 둔화를 먼저 보고 있거나, 아직 알아채지 못했거나입니다. 어느 쪽인지는 다음 실적이 가릅니다.", f"주가는 반년 동안 {p_(f['m6'], 0, True)}로 이익을 따라가지 않고 있습니다."))
    v2 = f.get("vs200")
    if ok(v2) and v2 <= 0:
        pool.append(F("trend", 87, "bad", f"주가가 200일선보다 {p_(-v2, 0)} 아래다", f"실적과 별개로 주가가 200일선보다 {p_(-v2, 0)} 아래에 있습니다. " + one_of(f, "그는 숫자가 좋아도 시장이 등을 돌린 종목에는 크게 걸지 않았습니다.", "시장이 먼저 아는 나쁜 소식이 있을지 모르니, 돌아서는 것을 보고 들어갑니다.", "좋은 회사와 지금 살 주식은 다르다는 것이 그의 생각입니다."), f"주가가 200일선보다 {p_(-v2, 0)} 아래입니다."))
    checks = [(f"{what} 연속 증가", f"{k}분기" if k > 0 else "철 따라 줄어듦" if season else f"{-k}분기 감소" if k < 0 else "제자리", None if season or short else k >= 2), ("1년 전보다", p_(y, 0, True) if ok(y) else "비교 불가", None if not ok(y) else y > 20),
              ("속도", "빨라짐" if any(x["kind"] == "accel" and x["tone"] == "good" for x in pool) else "느려짐" if any(x["kind"] == "accel" for x in pool) else "뚜렷하지 않음", None if not any(x["kind"] == "accel" for x in pool) else any(x["kind"] == "accel" and x["tone"] == "good" for x in pool)),
              ("200일선 위", p_(f.get("vs200"), 0, True) if ok(f.get("vs200")) else "자료 없음", None if not ok(f.get("vs200")) else f["vs200"] > 0)]
    score = (0 if season or short else min(k, 5)) * 8 + (min(y, 150) * .3 if ok(y) else 0) + (15 if any(x["kind"] == "accel" and x["tone"] == "good" for x in pool) else -8 if any(x["kind"] == "accel" for x in pool) else 0) + (min(f.get("vs200") or 0, 40) * .3)
    return {"pool": pool, "checks": checks, "lines": [(f"다음 분기 {what}이 이 아래면 접는다", amt(last, m))], "score": score, "gate": (k >= 1 or season) and (ok(y) and y > 15 or not ok(y)) and (f.get("vs200") or 0) > 0, "no": _say(pool, (k < 0 or short) and "streak", ok(y) and y <= 15 and "yoy", "trend", "accel", "yoy"),
            "chart": _bars([quarter_tick(d) for d, _ in v], [x for _, x in v], "amt", title=f"분기마다 {what}", mkt=m, dim=True)}


# ── 사이먼스 ──────────────────────────────────────────────────────────────
FACTOR = {"mom": ("오르는 흐름", "1년 수익률"), "trend": ("평균선 위", "200일선 대비"), "value": ("이익 대비 싼 값", "PER"), "quality": ("돈 버는 힘", "ROE"), "lowvol": ("작은 흔들림", "베타")}


def simons(f: dict, ctx: dict) -> dict[str, Any] | None:
    z = f.get("z")                                           # {'mom': 1.8, …} — 이 시장에서 표준편차 몇 개만큼 앞섰나
    if not z or len(z) < 4:
        return None
    pool: list[Finding] = []
    order = sorted(z.items(), key=lambda kv: -kv[1])
    tot = sum(z.values())
    top, low = order[0], order[-1]
    if tot <= 0:
        pool.append(F("mix", 85, "bad", f"다섯 신호의 평균이 시장 아래({tot / len(z):+.2f})", f"다섯 신호의 평균이 {J(f'{tot / len(z):+.2f}', '으로')} 시장 보통에 못 미칩니다. " + (f"'{FACTOR[top[0]][0]}'({top[1]:+.1f})은 앞서지만 '{FACTOR[low[0]][0]}'({low[1]:+.1f})이 더 크게 깎았습니다." if top[1] >= .15 else f"앞선 신호가 하나도 없고, '{FACTOR[low[0]][0]}'({low[1]:+.1f})이 가장 크게 깎았습니다."), f"신호 평균이 {J(f'{tot / len(z):+.2f}', '으로')} 시장 아래입니다."))
    elif top[1] > 0 and tot > 0 and top[1] / max(sum(v for v in z.values() if v > 0), .01) >= .55:
        pool.append(F("mix", 88, "flat", f"'{FACTOR[top[0]][0]}'({top[1]:+.1f}) 하나가 끌어올린 점수", f"다섯 신호의 평균은 {tot / len(z):+.2f}인데, '{FACTOR[top[0]][0]}' 하나가 {top[1]:+.1f}입니다. 한 신호에 기댄 점수는 그 신호가 꺾이면 함께 사라집니다."
                      + (f" '{FACTOR[low[0]][0]}'은 {low[1]:+.1f}로 시장보다 뒤집니다." if low[1] < -.3 else ""), f"평균 {tot / len(z):+.2f}점 가운데 대부분이 '{FACTOR[top[0]][0]}'({top[1]:+.1f})에서 나왔습니다."))
    elif all(v > 0 for v in z.values()):
        pool.append(F("mix", 90, "good", f"다섯 신호가 모두 앞선다 — 가장 약한 것도 {low[1]:+.1f}", f"다섯 신호가 모두 플러스입니다. 가장 약한 '{FACTOR[low[0]][0]}'도 {low[1]:+.1f}입니다. 서로 다른 신호가 한 방향을 가리킬 때 우연일 가능성이 줄어듭니다.", f"다섯 신호가 모두 플러스이고, 가장 센 것은 '{FACTOR[top[0]][0]}'({top[1]:+.1f})입니다."))
    else:
        plus = [FACTOR[k][0] for k, v in order if v > .3][:3]
        pool.append(F("mix", 78, "good", f"다섯 신호 평균 {tot / len(z):+.2f} — {'·'.join(plus)}에서 앞섰다" if plus else "뚜렷하게 앞선 신호가 없다", f"평균 점수는 {tot / len(z):+.2f}입니다. {J('·'.join(plus) or '없음', '이')} 앞서고 '{FACTOR[low[0]][0]}'({low[1]:+.1f})에서 깎였습니다.", f"{J('·'.join(plus) or '없음', '이')} 점수를 올렸고 '{FACTOR[low[0]][0]}'({low[1]:+.1f})이 깎았습니다."))
    b = f.get("bt")
    if b and b["n"] >= 60:
        hit, ex = b["hit"], b["ex"]
        edge = hit - 50
        if edge >= 3 and ex > 0:
            t = ("동전 던지기보다 조금 나은 정도입니다. 한 번은 뜻이 없고, 수백 번 되풀이해야 쌓이는 우위입니다." if edge < 8 else "이 시장에서는 드물게 뚜렷한 우위입니다. 다만 4년은 짧은 표본입니다.")
            pool.append(F("bt", 92, "good", f"같은 신호 {b['n']:,}번 가운데 {p_(hit, 0)}가 시장을 이겼다", f"지금과 같은 신호({b['name']})가 지난 4년 이 시장에서 {b['n']:,}번 나왔고, 석 달 뒤 시장 중간보다 더 오른 것은 {p_(hit, 0)}, 평균 차이는 {ex:+.1f}%p입니다. {t}", f"'{b['name']}' 신호는 {b['n']:,}번 가운데 {p_(hit, 0)}가 석 달 뒤 시장 중간을 이겼습니다."))
        elif edge <= -3 or ex < -.5:
            pool.append(F("bt", 94, "bad", f"같은 신호는 이 시장에서 통하지 않았다 — {b['n']:,}번 중 {p_(hit, 0)}", f"지금과 같은 신호({b['name']})가 지난 4년 이 시장에서 {b['n']:,}번 나왔지만, 석 달 뒤 시장 중간보다 더 오른 것은 {p_(hit, 0)}뿐이고 평균 차이는 {ex:+.1f}%p입니다. 점수는 높아도 이 신호만으로는 우위가 없습니다.", f"'{b['name']}' 신호는 {b['n']:,}번 가운데 {p_(hit, 0)}만 시장 중간을 이겼습니다."))
        else:
            pool.append(F("bt", 86, "flat", f"같은 신호 {b['n']:,}번 — 동전 던지기와 다르지 않았다({p_(hit, 0)})", f"지금과 같은 신호({b['name']})가 지난 4년 이 시장에서 {b['n']:,}번 나왔고, 석 달 뒤 시장 중간보다 더 오른 것은 {p_(hit, 0)}, 평균 차이는 {ex:+.1f}%p입니다. 우위라고 부를 만한 차이가 아닙니다.", f"'{b['name']}' 신호의 성적은 {p_(hit, 0)}로 동전 던지기와 다르지 않았습니다."))
    if ok(f.get("vol")):
        v, mv = f["vol"], ctx.get("median_vol")
        if ok(mv) and v > mv * 1.5:
            pool.append(F("vol", 74, "bad", f"출렁임이 시장 보통의 {v / mv:.1f}배", f"한 해 출렁임이 {p_(v, 0)}로 이 시장 보통({p_(mv, 0)})의 {v / mv:.1f}배입니다. 같은 우위라도 이런 종목은 작게 담아야 전체가 흔들리지 않습니다.", f"출렁임은 시장 보통의 {v / mv:.1f}배입니다."))
        elif ok(mv) and v < mv * .7:
            pool.append(F("vol", 62, "good", f"출렁임이 시장 보통의 {p_(v / mv * 100, 0)}", f"한 해 출렁임이 {p_(v, 0)}로 시장 보통({p_(mv, 0)})보다 작습니다. 같은 우위를 더 크게 담을 수 있습니다.", f"출렁임은 시장 보통의 {p_(v / mv * 100, 0)}입니다."))
    if f["loss_days"] and f.get("t_ni") is not None and f["t_ni"] < 0:
        pool.append(F("blind", 70, "flat", "모델은 적자인지 모른다", f"이 회사는 최근 1년 {amt(-f['t_ni'], f['mkt'])} 적자입니다. 숫자 모델은 그런 이야기를 묻지 않습니다. 그래서 한 종목이 아니라 수백 종목에 나눠 담는 것이 전제입니다."))
    rows = [[FACTOR[k][0], round(z[k], 2), 0] for k in ("mom", "trend", "value", "quality", "lowvol") if k in z]
    return {"pool": pool, "checks": [(FACTOR[k][0], f"{v:+.1f}", v > 0) for k, v in order], "lines": [], "score": tot / len(z), "gate": tot > 0 and (not b or b["n"] < 60 or (b["hit"] >= 50 and b["ex"] > 0)), "no": _say(pool, tot > 0 and "bt", "mix"),
            "chart": {"t": "div", "title": "다섯 신호 — 시장 평균이 0", "rows": rows, "u": "z"}}


# ── 달리오 · 보글 — 종목이 아니라 자산·시장 전체의 숫자 ────────────────────────────
def _with(word: str, note: str, tail: str) -> str:
    """'원자재(+27%)가' — 괄호 앞 낱말의 끝소리에 조사를 맞춘다."""
    return f"{word}({note}){J(word, tail)[len(word):]}"


def dalio_view(d: dict | None, mkt: str, other: dict | None = None) -> dict[str, Any] | None:
    """market_base.risk_split → 카드 한 칸. other: 같은 카드의 앞 나라 — 풀이를 되풀이하지 않고 그 나라와 견준다."""
    if not d:
        return None
    names = list(d["w"])
    top = max(d["risk"], key=lambda k: d["risk"][k])
    first, second = names[0], names[1]
    yrs = d["months"] / 12
    where, there = ("한국", "미국") if mkt == "KR" else ("미국", "한국")
    if other:
        read = [{"s": "flat", "k": "risk", "t": f"{where}에서는 {J(first, '이')} 만드는 흔들림이 {d['risk'][first]:.0f}%로 {there}({other['risk'].get(first, 0):.0f}%)과 다릅니다. " + (f"가장 큰 몫은 {top}({d['risk'][top]:.0f}%)입니다." if top != first else "그래도 가장 큰 몫입니다.")}]
    else:
        read = [{"s": "flat", "k": "risk", "t": f"돈은 {first}에 {d['w'][first]:.0f}%만 넣었는데 흔들림의 {d['risk'][first]:.0f}%가 {first}에서 나옵니다. "
                 + (f"가장 큰 몫은 {top}({d['risk'][top]:.0f}%)입니다. 비중이 고르다고 위험까지 고른 것은 아닙니다." if top != first else "비중만 보면 채권 중심 같지만 하루하루의 출렁임은 주식이 정합니다.")}]
    c = d.get("corr")
    if c is not None:
        umbrella = "함께 오르고 함께 빠진 때가 많아, 채권이 우산 노릇을 다하지 못했습니다." if c > .25 else "거의 따로 움직여 서로의 충격을 덜어 줬습니다." if c > -.1 else "반대로 움직여 우산 노릇을 했습니다."
        o = (other or {}).get("corr")
        lead = (f"{J(first, '과')} {second}의 상관계수는 {c:+.2f}로 {there}({o:+.2f})보다 {'높습니다' if c > o else '낮습니다'}. " if o is not None else
                f"나눠 담기가 통하려면 {J(first, '과')} {J(second, '이')} 따로 움직여야 합니다. 지난 {yrs:.0f}년의 상관계수는 {c:+.2f}입니다. ")
        read.append({"s": "bad" if c > .25 else "good", "k": "corr", "t": lead + umbrella})
    saved = d["dd"] - d["dd0"]
    if other:
        tail = "나눠 담아 덜어 낸 것이 거의 없었습니다." if saved < 5 else "나눠 담은 보람이 있었습니다."
    else:
        tail = "덜 다친 값을 수익으로 치른 셈입니다." if d["ret"] < d["ret0"] else "덜 다치고 더 벌었습니다."
    read.append({"s": "good" if saved > 0 else "bad", "k": "dd", "t": f"가장 크게 빠졌을 때 {first}만 들었다면 {p_(d['dd0'], 0)}, 나눠 담았다면 {p_(d['dd'], 0)}였습니다. "
                 + (f"{tail} {yrs:.0f}년 동안 번 돈은 {p_(d['ret0'], 0, True)}와 {p_(d['ret'], 0, True)}입니다." if other else f"대신 {yrs:.0f}년 동안 번 돈은 {p_(d['ret0'], 0, True)}와 {p_(d['ret'], 0, True)}입니다. {tail}")})
    best, worst = max(d["y1"], key=lambda k: d["y1"][k]), min(d["y1"], key=lambda k: d["y1"][k])
    read.append({"s": "flat", "k": "y1", "t": f"최근 1년은 {_with(best, p_(d['y1'][best], 0, True), '이')} 끌고 {_with(worst, p_(d['y1'][worst], 0, True), '이')} 끌어내렸습니다."
                 + ("" if other else " 무엇이 앞설지 맞히지 않는 대신, 앞선 것에서 덜어 뒤진 것을 채우는 때입니다.")})
    return {"head": f"돈은 {first}에 {d['w'][first]:.0f}%, 흔들림은 {d['risk'][first]:.0f}%", "tone": "flat", "read": read, "checks": [], "lines": [],
            "chart": {"t": "pairs", "title": f"돈의 비중과 흔들림의 몫(최근 {yrs:.0f}년)", "rows": [[k, d["w"][k], d["risk"][k]] for k in names]}}


ODDS_X = ("−50%↓", "−50~0", "0~50", "50~100", "~200", "~400", "400%↑")
_EDGE = (-50, 0, 50, 100, 200, 400)


def bogle_view(d: dict | None, mkt: str, other: dict | None = None) -> dict[str, Any] | None:
    """market_base.odds → 카드 한 칸. other: 같은 카드의 앞 나라 — 풀이를 되풀이하지 않고 그 나라와 견준다."""
    if not d:
        return None
    pct = d["win"] / d["n"] * 100
    etf = "코스피200 ETF" if mkt == "KR" else "S&P500 ETF"
    there = "미국" if mkt == "KR" else "한국"
    if other:
        o = other["win"] / other["n"] * 100
        read = [{"s": "flat", "k": "odds", "t": f"{etf}({p_(d['bench'], 0, True)})를 이긴 것은 {d['n']}곳 가운데 {d['win']}곳입니다. {p_(pct, 0)}로 {there}({p_(o, 0)})보다 {'조금 낫지만' if pct > o else '더 낮고'}, {d['lost']}곳은 원금을 잃었습니다."},
                {"s": "flat", "k": "few", "t": f"종목 평균은 {p_(d['mean'], 0, True)}, 가운데 종목은 {p_(d['median'], 0, True)}입니다. 가장 많이 오른 {d['top']}곳을 빼면 평균이 {p_(d['mean_wo_top'], 0, True)}로 내려갑니다."
                 + (f" 여기서는 {J('·'.join(b[0] for b in d['best'][:2]), '이')} 평균을 끌어올렸습니다." if d.get("best") else "")}]
    else:
        read = [{"s": "flat", "k": "odds", "t": f"지금 이 페이지가 보는 종목 {d['n']}곳을 {d['years']:.0f}년 전에 하나씩 샀다면, {etf}({p_(d['bench'], 0, True)})를 이긴 것은 {d['win']}곳({p_(pct, 0)})입니다. {d['lost']}곳은 원금도 잃었습니다. "
                 "망해서 사라진 회사는 아예 빠져 있으니 실제 승률은 이보다 낮습니다."},
                {"s": "flat", "k": "few", "t": f"종목 평균은 {p_(d['mean'], 0, True)}인데 가운데 종목은 {p_(d['median'], 0, True)}입니다. 가장 많이 오른 {d['top']}곳을 빼면 평균이 {p_(d['mean_wo_top'], 0, True)}로 내려갑니다. "
                 "수익은 몇 안 되는 종목이 만들고, 그 몇을 미리 알 수 없다면 다 갖고 있어야 합니다."
                 + (f" 이번에는 {J('·'.join(b[0] for b in d['best'][:2]), '이')} 그런 종목이었습니다." if d.get("best") else "")}]
    if d.get("again") is not None:
        n = d["again"]
        o = (other or {}).get("again")
        read.append({"s": "flat", "k": "again", "t": f"지난해 시장을 이긴 종목이 이듬해에도 이긴 것은 {p_(n, 0)}({d['again_n']:,}번 중)입니다. " if o is None else f"지난해의 승자가 이듬해에도 이긴 비율은 {p_(n, 0)}로 {there}({p_(o, 0)})보다 {'높습니다' if n > o else '낮습니다'}. "})
        read[-1]["t"] += ("동전 던지기와 다를 것이 없습니다." if 44 <= n <= 56 else "작년의 승자를 사는 것은 동전 던지기보다 못했습니다." if n < 44 else "승자가 이어지는 경향이 조금 있었습니다.")
    mark = sum(1 for e in _EDGE if d["bench"] >= e)
    return {"head": f"{d['n']}곳 가운데 시장을 이긴 것은 {d['win']}곳", "tone": "flat", "read": read, "checks": [], "lines": [],
            "chart": {"t": "hist", "title": f"{d['years']:.0f}년 동안 종목마다 얼마나 올랐나", "x": list(ODDS_X), "v": d["bins"], "mark": mark, "mark_t": f"{etf} {p_(d['bench'], 0, True)}"}}


LENS: dict[str, Callable[[dict, dict], dict[str, Any] | None]] = {
    "graham": graham, "buffett": buffett, "munger": munger, "lynch": lynch, "fisher": fisher, "klarman": klarman,
    "marks": marks, "templeton": templeton, "soros": soros, "druckenmiller": druckenmiller, "simons": simons,
}


def one_of(f: dict, *ways: str) -> str:
    """뜻이 같은 맺음말 가운데 하나 — 회사마다 정해진 것이 나온다. 같은 까닭이 여러 회사에 붙어도 문장까지 똑같지는 않게(2026-12-27)."""
    return ways[sum(map(ord, str(f.get("t") or f.get("name") or ""))) % len(ways)]


def analyze(pid: str, f: dict | None, ctx: dict) -> dict[str, Any] | None:
    """거장 한 명의 눈으로 본 한 회사 — 여러 해 실적이 없으면 None."""
    raw = LENS[pid](f, ctx) if f and f.get("n") and pid in LENS else None
    if raw and not raw["pool"]:
        return None
    if raw and not raw["gate"] and not raw.get("no"):
        raw["no"] = max(raw["pool"], key=lambda x: (x["tone"] == "bad", x["sal"]))
    return raw


def compose(raw: dict[str, Any], used: dict[str, int] | None = None, take: int = 3, want: str = "good", mkt: str = "") -> dict[str, Any]:
    """사실 묶음 → 카드 한 칸. used 는 같은 카드의 앞 종목들이 이미 한 이야기 — 뒤 종목은 되도록 다른 이야기로 시작하고,
    같은 이야기를 다시 할 때는 뜻 풀이를 뺀 짧은 문장을 쓴다. want='good' 이면 고른 까닭부터, 'bad' 면 떨어진 까닭부터 적는다.
    제목은 같은 나라 목록 안에서 겹치지 않게 하고(가장 큰 감점), 다른 나라 목록과 겹치는 것은 조금만 피한다."""
    used = used if used is not None else {}

    def weight(x: Finding, lead: bool = False) -> float:
        return x["sal"] - 13 * used.get(x["kind"], 0) - ((36 * used.get(f"*{mkt}{x['kind']}", 0) + 8 * used.get("*" + x["kind"], 0)) if lead else 0)
    pool = [x for x in raw["pool"] if x["short"] or not used.get(x["kind"])]
    if not pool:
        return {}
    side = [x for x in pool if x["tone"] == want] or [x for x in pool if x["tone"] == "flat"] or pool
    if want == "good":                                             # 밋밋한 사실이라도 훨씬 두드러지면 제목이 될 수 있다
        side += [x for x in pool if x["tone"] == "flat" and x["sal"] >= (88 if len(side) >= 3 else 60) and x not in side]
    lead = raw["no"] if want == "bad" and raw.get("no") and not raw["gate"] else max(side, key=lambda x: weight(x, True))
    rest = sorted((x for x in pool if x is not lead), key=lambda x: -weight(x))
    bad = next((x for x in rest if x["tone"] == "bad"), None)
    more = [x for x in rest if x["tone"] != "bad"][: take - 1 - bool(bad)]
    if want == "bad":
        more = rest[: take - 1]
        bad = None
    picked = [lead] + more + ([bad] if bad else [])
    if len(picked) < take:
        picked += [x for x in rest if x not in picked][: take - len(picked)]
    read = [{"t": x["short"] if used.get(x["kind"]) else x["text"], "s": x["tone"], "k": x["kind"]} for x in picked]
    for k in {"*" + lead["kind"], f"*{mkt}{lead['kind']}"}:
        used[k] = used.get(k, 0) + 1
    for x in picked:
        used[x["kind"]] = used.get(x["kind"], 0) + 1
    return {"head": lead["head"], "tone": lead["tone"], "read": read,
            "checks": [[a, b, c] for a, b, c in raw["checks"]], "lines": [[a, b] for a, b in raw["lines"]], "chart": raw.get("chart"),
            "tag": raw.get("tag", "")}


def why_not(raw: dict[str, Any], used: dict[str, int] | None = None) -> tuple[str, str]:
    """1년 숫자로는 통과했지만 여러 해로 보면 떨어진 회사 — (한 줄, 풀이). used: 같은 카드에서 이미 든 까닭. 두 회사가 같은 까닭이면
    다른 뚜렷한 흠을 먼저 들고, 그것도 없으면 짧게만 적는다."""
    bad = sorted((x for x in raw["pool"] if x["tone"] == "bad"), key=lambda x: -x["sal"])
    x = raw.get("no") or (bad[0] if bad else max(raw["pool"], key=lambda x: x["sal"]))
    if used is None:
        return x["head"], x["text"]
    if used.get(x["kind"]):
        x = next((b for b in bad if not used.get(b["kind"]) and b["sal"] >= 74), x)
    again = used.get(x["kind"], 0)
    used[x["kind"]] = again + 1
    return x["head"], (x["short"] or x["text"]) if again else x["text"]
