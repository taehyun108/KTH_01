"""기술적 신호 — 거장 의견을 구체적인 숫자(진입·손절·목표)로 옮기는 데 쓴다(2026-12-08 사용자 요청).

설치한 스킬의 정의를 그대로 옮겨 야후 일봉으로 직접 계산한다.
  · trader-scanner(jakeschincariol/day-trader-skill): 일봉 패턴 — 20일 종가 고점 돌파, 깃발형, 20일선 회복,
    과매도(RSI 14 < 30), 과매도 반등. RSI 는 Wilder 방식.
  · tradingview-mcp(himself65/finance-skills): 지표 요약(RSI·MACD·이동평균) 등급 — TradingView 의 '기술 등급'과
    같은 방식(이동평균은 가격이 위면 매수·아래면 매도, RSI 는 30 아래에서 오르면 매수·70 위에서 내리면 매도,
    MACD 는 신호선 위면 매수). TradingView 데이터 자체는 재배포 제한이 있어 쓰지 않는다.
  · trader-exit: 손절 = 진입가 − K×ATR(14), 목표 = 진입가 + R×위험(기본 2R).
순수 함수만 둔다(네트워크 없음) — 받기는 investors.py 가 한다.
"""
from __future__ import annotations

from typing import Any, Sequence

SETUP_KO = {
    "breakout_20d": "20일 종가 고점 돌파",
    "bull_flag": "깃발형(급등 뒤 좁은 횡보)",
    "reclaim_ma20": "20일선 회복",
    "oversold": "과매도(RSI 30 미만)",
    "oversold_bounce": "과매도 반등",
}
RATING_KO = ((0.5, "강한 매수 신호"), (0.1, "매수 우위"), (-0.1, "중립"), (-0.5, "매도 우위"), (-2.0, "강한 매도 신호"))


def rsi(closes: Sequence[float], n: int = 14) -> float | None:
    """Wilder 의 RSI(trader-scanner 와 같은 계산)."""
    if len(closes) < n + 1:
        return None
    g = [max(0.0, closes[i] - closes[i - 1]) for i in range(1, len(closes))]
    lo = [max(0.0, closes[i - 1] - closes[i]) for i in range(1, len(closes))]
    ag, al = sum(g[:n]) / n, sum(lo[:n]) / n
    for i in range(n, len(g)):
        ag = (ag * (n - 1) + g[i]) / n
        al = (al * (n - 1) + lo[i]) / n
    return 100 - 100 / (1 + ag / al) if al else 100.0


def sma(values: Sequence[float], n: int) -> float | None:
    return sum(values[-n:]) / n if len(values) >= n else None


def ema_series(values: Sequence[float], n: int) -> list[float]:
    if not values:
        return []
    k, out = 2 / (n + 1), [values[0]]
    for v in values[1:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def macd(closes: Sequence[float]) -> dict[str, float] | None:
    """MACD(12, 26, 9) — 마지막 값과 하루 전 값(신호선을 넘었는지 보려고)."""
    if len(closes) < 35:
        return None
    line = [a - b for a, b in zip(ema_series(closes, 12), ema_series(closes, 26))]
    sig = ema_series(line, 9)
    return {"macd": line[-1], "signal": sig[-1], "prev_macd": line[-2], "prev_signal": sig[-2]}


def atr(highs: Sequence[float], lows: Sequence[float], closes: Sequence[float], n: int = 14) -> float | None:
    """평균 진폭(Wilder) — 하루에 보통 이만큼 움직인다는 크기. 손절 폭을 정하는 데 쓴다(trader-exit 의 atr:K)."""
    if len(closes) < n + 1 or len(highs) != len(closes) or len(lows) != len(closes):
        return None
    tr = [max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))
          for i in range(1, len(closes))]
    a = sum(tr[:n]) / n
    for v in tr[n:]:
        a = (a * (n - 1) + v) / n
    return a


def setups(closes: Sequence[float]) -> list[str]:
    """trader-scanner 의 일봉 패턴(find_setups 와 같은 규칙). 종가 30개 이상 필요."""
    c = list(closes)
    if len(c) < 30:
        return []
    last = c[-1]
    hi20 = max(c[-21:-1])
    ma20, ma20_prev = sum(c[-20:]) / 20.0, sum(c[-21:-1]) / 20.0
    run = c[-6] / c[-16] - 1
    rng5 = (max(c[-5:]) - min(c[-5:])) / last
    r, r_prev = rsi(c), rsi(c[:-1])
    tags = []
    if last > hi20:
        tags.append("breakout_20d")
    if run > 0.10 and rng5 < 0.05:
        tags.append("bull_flag")
    if c[-2] < ma20_prev and last > ma20:
        tags.append("reclaim_ma20")
    if r is not None and r < 30:
        tags.append("oversold")
    if r_prev is not None and r_prev < 30 and last > c[-2]:
        tags.append("oversold_bounce")
    return tags


def rating(closes: Sequence[float]) -> dict[str, Any] | None:
    """TradingView 식 기술 등급 — 이동평균 등급과 오실레이터(RSI·MACD) 등급의 평균(-1 ~ +1)."""
    c = list(closes)
    if len(c) < 35:
        return None
    last = c[-1]
    ma_votes = []
    for n in (10, 20, 50, 100, 200):
        m = sma(c, n)
        if m is not None:
            ma_votes.append(1 if last > m else -1 if last < m else 0)
    r, r_prev = rsi(c), rsi(c[:-1])
    osc_votes = []
    if r is not None and r_prev is not None:
        osc_votes.append(1 if r < 30 and r > r_prev else -1 if r > 70 and r < r_prev else 0)
    md = macd(c)
    if md:
        osc_votes.append(1 if md["macd"] > md["signal"] else -1 if md["macd"] < md["signal"] else 0)
    ma_r = sum(ma_votes) / len(ma_votes) if ma_votes else 0.0
    osc_r = sum(osc_votes) / len(osc_votes) if osc_votes else 0.0
    score = (ma_r + osc_r) / 2
    label = next(lb for cut, lb in RATING_KO if score > cut or cut == -2.0)
    return {"score": round(score, 3), "label": label, "buy": ma_votes.count(1) + osc_votes.count(1),
            "sell": ma_votes.count(-1) + osc_votes.count(-1),
            "neutral": ma_votes.count(0) + osc_votes.count(0)}


def analyze(closes: Sequence[float], highs: Sequence[float] | None = None,
            lows: Sequence[float] | None = None) -> dict[str, Any] | None:
    """일봉(오래된 것부터) → 화면·계획에 쓰는 기술 신호 묶음. 데이터가 모자라면 None."""
    c = [float(x) for x in closes if x is not None and x == x]
    if len(c) < 35:
        return None
    last = c[-1]
    out: dict[str, Any] = {"close": last, "rsi": rsi(c), "setups": setups(c), "rating": rating(c)}
    for n in (20, 50, 200):
        m = sma(c, n)
        out[f"ma{n}"] = m
        out[f"vs_ma{n}"] = (last / m - 1) * 100 if m else None
    md = macd(c)
    if md:
        crossed_up = md["prev_macd"] <= md["prev_signal"] and md["macd"] > md["signal"]
        crossed_dn = md["prev_macd"] >= md["prev_signal"] and md["macd"] < md["signal"]
        out["macd"] = ("상승 전환" if crossed_up else "하락 전환" if crossed_dn
                       else "상승 흐름" if md["macd"] > md["signal"] else "하락 흐름")
    out["high20"] = max(c[-21:-1])
    if highs is not None and lows is not None and len(highs) == len(closes) == len(lows):
        hs = [float(h) for h, x in zip(highs, closes) if x is not None and x == x]
        ls = [float(lo) for lo, x in zip(lows, closes) if x is not None and x == x]
        a = atr(hs, ls, c)
        out["atr"] = a
        out["atr_pct"] = a / last * 100 if a else None
    return out


def summary_text(t: dict[str, Any] | None) -> str:
    """한 줄 요약 — 'RSI 28(과매도) · MACD 상승 전환 · 200일선 아래 · 매도 우위'."""
    if not t:
        return ""
    parts = []
    r = t.get("rsi")
    if r is not None:
        parts.append(f"RSI {r:.0f}" + ("(과매도)" if r < 30 else "(과매수)" if r > 70 else ""))
    if t.get("macd"):
        parts.append(f"MACD {t['macd']}")
    v200 = t.get("vs_ma200")
    if v200 is not None:
        parts.append(f"200일선 {'위' if v200 >= 0 else '아래'}({v200:+.0f}%)")
    parts += [SETUP_KO[s] for s in t.get("setups") or [] if s in SETUP_KO]
    if t.get("rating"):
        parts.append(f"기술 등급 '{t['rating']['label']}'")
    return " · ".join(parts)
