"""시장 전체에서만 나오는 숫자 — 같은 업종 견주기(템플턴), 신호가 통했는지 세기(사이먼스), 종목 고르기의 승률(보글), 위험의 몫(달리오).

모두 이 페이지가 이미 받아 둔 종목들의 여러 해 주가·실적으로 계산한다. 네트워크·모델 없음.
지금 목록에 남아 있는 종목만 본 계산이라(사라진 회사는 빠져 있다) 실제보다 조금 좋게 나온다 — 화면에도 그렇게 적는다.
"""
from __future__ import annotations

import math
import statistics
from typing import Any

from company_facts import growth, known, ok

HOLD = 3                      # 신호가 나온 뒤 몇 달을 보나
MIN_N = 60                    # 같은 신호가 이보다 적게 나왔으면 말하지 않는다


def _ret(c: list, a: int, b: int) -> float | None:
    return c[b] / c[a] - 1 if 0 <= a < b < len(c) and ok(c[a], c[b]) and c[a] > 0 else None


def _ranks(vals: dict[str, float]) -> dict[str, float]:
    """값 → 그 시장에서 몇 % 자리(0 이 가장 낮음)."""
    order = sorted(vals, key=lambda t: vals[t])
    return {t: i / max(len(order) - 1, 1) for i, t in enumerate(order)}


def _signals(px: dict[str, list], t: int) -> dict[str, tuple[int, int, bool]]:
    """달 t 의 신호 — (12개월 상승률 다섯 등분, 출렁임 세 등분, 열 달 평균선 위인가)."""
    mom, vol, up = {}, {}, {}
    for k, c in px.items():
        m = _ret(c, t - 12, t - 1)
        r = [_ret(c, i - 1, i) for i in range(t - 11, t + 1)]
        w = c[t - 9:t + 1]
        if m is None or any(v is None for v in r) or not ok(*w):
            continue
        mom[k], vol[k], up[k] = m, statistics.pstdev(r), c[t] > statistics.fmean(w)
    rm, rv = _ranks(mom), _ranks(vol)
    return {k: (min(int(rm[k] * 5), 4), min(int(rv[k] * 3), 2), up[k]) for k in mom}


MOM = ("12개월 상승률 하위 20%", "12개월 상승률 중하위", "12개월 상승률 가운데", "12개월 상승률 중상위", "12개월 상승률 상위 20%")
VOL = ("출렁임 작은 편", "출렁임 보통", "출렁임 큰 편")


def signal_name(s: tuple[int, int, bool]) -> str:
    return f"{MOM[s[0]]} · {VOL[s[1]]} · 열 달 평균선 {'위' if s[2] else '아래'}"


def backtest(px: dict[str, list]) -> dict[str, dict[str, Any]]:
    """한 시장의 달마다 종가(배당 반영) → {종목: 지금과 같은 신호가 나왔던 때의 성적}."""
    px = {k: c for k, c in px.items() if len(known(c)) >= 16}
    if len(px) < 30:
        return {}
    n = max(len(c) for c in px.values())
    px = {k: c for k, c in px.items() if len(c) == n}
    seen: dict[tuple, list[float]] = {}
    for t in range(12, n - 1 - HOLD):                            # 맨 끝 달은 아직 안 끝난 달이라 쓰지 않는다
        fut = {k: _ret(c, t, t + HOLD) for k, c in px.items()}
        fut = {k: v for k, v in fut.items() if v is not None}
        if len(fut) < 30:
            continue
        mid = statistics.median(fut.values())
        for k, s in _signals(px, t).items():
            if k in fut:
                seen.setdefault(s, []).append(fut[k] - mid)
    out = {}
    for k, s in _signals(px, n - 1).items():
        v = seen.get(s) or []
        if len(v) >= MIN_N:
            cut = sorted(v)
            trim = cut[len(v) // 50: len(v) - len(v) // 50] or cut          # 한두 종목의 폭등이 평균을 끌고 가지 않게 위아래 2%씩 뺀다
            out[k] = {"name": signal_name(s), "n": len(v), "hit": round(sum(1 for x in v if x > 0) / len(v) * 100, 1), "ex": round(statistics.fmean(trim) * 100, 1)}
    return out


def zscores(rows: list[dict]) -> dict[str, dict[str, float]]:
    """사이먼스의 다섯 신호 — 이 시장에서 평균보다 표준편차 몇 개만큼 앞섰나. 한 신호가 점수를 독차지하지 않게 ±2.5 에서 자른다."""
    get = {"mom": lambda r: r.get("chg52"), "trend": lambda r: r.get("vs200"), "value": lambda r: 100 / r["per"] if ok(r.get("per")) and r["per"] > 0 else None,
           "quality": lambda r: r.get("roe"), "lowvol": lambda r: -r["beta"] if ok(r.get("beta")) else None}
    out: dict[str, dict[str, float]] = {}
    for name, g in get.items():
        v = {r["t"]: g(r) for r in rows}
        v = {t: x for t, x in v.items() if ok(x)}
        if len(v) < 5:
            continue
        s = sorted(v.values())
        lo, hi = s[len(s) // 20], s[-1 - len(s) // 20]           # 위아래 5%는 그 자리 값으로 묶어 평균·표준편차를 잰다
        w = [min(max(x, lo), hi) for x in s]
        mu, sd = statistics.fmean(w), statistics.pstdev(w) or 1.0
        for t, x in v.items():
            out.setdefault(t, {})[name] = max(min((x - mu) / sd, 2.5), -2.5)
    return out


def peers(facts: dict[str, dict]) -> dict[str, dict[str, dict]]:
    """업종 → 시장 → {'n', 'med', 'pers'} — 일회성 이익을 뺀 PER 로 견준다."""
    out: dict[str, dict[str, dict]] = {}
    for f in facts.values():
        if ok(f.get("core_per")) and f["core_per"] < 200 and f.get("industry"):
            out.setdefault(f["industry"], {}).setdefault(f["mkt"], {"pers": []})["pers"].append(round(f["core_per"], 2))
    for by in out.values():
        for v in by.values():
            v["n"], v["med"] = len(v["pers"]), round(statistics.median(v["pers"]), 1)
    return out


def odds(px: dict[str, list], bench: list | None, names: dict[str, str] | None = None) -> dict[str, Any] | None:
    """보글 — 처음부터 있던 종목을 하나씩 샀다면 몇 개가 시장(ETF)을 이겼나, 지난해 이긴 종목이 올해도 이겼나."""
    if not bench or len(known(bench)) < 25:
        return None
    n = len(bench)
    start = next(i for i, v in enumerate(bench) if ok(v))
    base = growth(bench[start], bench[-1])
    got = {k: growth(c[start], c[-1]) for k, c in px.items() if len(c) == n and ok(c[start], c[-1])}
    if len(got) < 30 or base is None:
        return None
    vals = sorted(got.values(), reverse=True)
    win = sum(1 for v in vals if v > base)
    again = tot = 0
    for t in range(start + 12, n - 12, 12):                      # 해마다 이긴 종목 가운데 다음 해에도 이긴 비율
        b1, b2 = _ret(bench, t - 12, t), _ret(bench, t, t + 12)
        for c in px.values():
            r1, r2 = (_ret(c, t - 12, t), _ret(c, t, t + 12)) if len(c) == n else (None, None)
            if ok(b1, b2, r1, r2) and r1 > b1:
                tot += 1
                again += r2 > b2
    top = max(len(vals) // 10, 1)
    edges = [-1e9, -50, 0, 50, 100, 200, 400, 1e9]
    bins = [sum(1 for v in vals if a <= v < b) for a, b in zip(edges, edges[1:])]
    return {"n": len(vals), "win": win, "bench": round(base, 1), "median": round(statistics.median(vals), 1), "mean": round(statistics.fmean(vals), 1),
            "mean_wo_top": round(statistics.fmean(vals[top:]), 1), "top": top, "lost": sum(1 for v in vals if v < 0), "years": round((n - 1 - start) / 12, 1),
            "again": round(again / tot * 100) if tot >= 30 else None, "again_n": tot, "bins": bins,
            "best": [[names.get(k, k), round(got[k])] for k in sorted(got, key=lambda t: -got[t])[:3]] if names else []}


def risk_split(px: dict[str, list], weights: dict[str, float]) -> dict[str, Any] | None:
    """달리오 — 돈의 비중과 흔들림의 몫. px: {자산 이름: 달마다 종가(배당 반영)}. 한 자산이라도 24달이 안 되면 None."""
    use = {k: px[k] for k in weights if px.get(k)}
    if len(use) < 3 or len({len(c) for c in use.values()}) != 1:
        return None
    n = len(next(iter(use.values())))
    tot = sum(weights[k] for k in use)
    w = {k: weights[k] / tot for k in use}
    rows = [{k: _ret(c, i - 1, i) for k, c in use.items()} for i in range(1, n)]
    rows = [r for r in rows if all(v is not None for v in r.values())]
    if len(rows) < 24:
        return None
    ks = list(use)
    mu = {k: statistics.fmean(r[k] for r in rows) for k in ks}
    cov = {a: {b: statistics.fmean((r[a] - mu[a]) * (r[b] - mu[b]) for r in rows) for b in ks} for a in ks}
    var = sum(w[a] * w[b] * cov[a][b] for a in ks for b in ks)
    if var <= 0:
        return None
    part = {a: w[a] * sum(w[b] * cov[a][b] for b in ks) / var * 100 for a in ks}
    corr = lambda a, b: cov[a][b] / math.sqrt(cov[a][a] * cov[b][b]) if a in cov and b in cov else None      # noqa: E731

    def worst(series: list[float]) -> float:
        v = top = 1.0
        low = 0.0
        for x in series:
            v *= 1 + x
            top = max(top, v)
            low = min(low, v / top - 1)
        return low * 100
    mix = [sum(w[k] * r[k] for k in ks) for r in rows]
    grow = lambda s: (math.prod(1 + x for x in s) - 1) * 100                                               # noqa: E731
    first = ks[0]
    return {"w": {k: round(w[k] * 100, 1) for k in ks}, "risk": {k: round(v, 1) for k, v in part.items()}, "months": len(rows),
            "corr": round(corr(first, ks[1]), 2) if corr(first, ks[1]) is not None else None, "vol": round(math.sqrt(var * 12) * 100, 1),
            "vol0": round(math.sqrt(cov[first][first] * 12) * 100, 1), "dd": round(worst(mix), 1), "dd0": round(worst([r[first] for r in rows]), 1),
            "ret": round(grow(mix), 1), "ret0": round(grow([r[first] for r in rows]), 1),
            "y1": {k: round(grow([r[k] for r in rows[-12:]]), 1) for k in ks}, "mix1": round(grow(mix[-12:]), 1)}
