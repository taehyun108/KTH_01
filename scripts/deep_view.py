"""투자 거장 페이지의 두 번째 눈 — 1년 숫자로 뽑은 후보를 여러 해 실적으로 다시 걸러 순위를 매기고, 종목마다 거장의 분석을 붙인다.

순서(investors.main 이 부른다)
  monthly()   달마다 종가 5년(야후) — 저장하지 않는다
  prepare()   회사마다 사실 묶음(company_facts) + 시장 전체 숫자(market_base)
  rerank()    거장마다: 여러 해 기준을 통과한 후보만 점수 순으로, 한 업종이 몰리지 않게. 떨어진 회사와 까닭도 남긴다
  attach()    최종 픽에 분석 글(master_lens.compose)과 며칠째인지를 붙이고, 어제와 달라진 것을 모은다
2026-12-27: 1년 숫자만 보면 메모리 호황의 정점 이익이 가장 좋아 보여, 버핏·멍거·피셔·막스가 14일 내내 SK하이닉스를 골랐다.
템플턴의 미국 1위(FIS, PER 3.7배)는 지분을 판 한 번뿐인 이익 때문에 싸 보인 것이었다(본업으로는 10.8배).
"""
from __future__ import annotations

import datetime as dt
import statistics
import sys
from typing import Any

import company_facts as F
import investor_rules as R
import market_base as B
import master_lens as L

WIDE = 80                     # 1차에서 거장마다 넉넉히 뽑아 두는 후보 수
MISS_TOP = 5                  # 1차 순위가 이 안이었는데 떨어진 회사는 까닭을 보여 준다
SAME_IND = {"simons": 1}      # 한 거장·한 시장에서 같은 업종은 이만큼까지(기본 2)
KR_BENCH, US_BENCH = "069500.KS", "SPY"


def monthly(tickers: list[str], dl=None, chunk: int = 250) -> tuple[list[str], dict[str, dict[str, list]]]:
    """달마다 종가 5년 → (달 목록, {티커: {'c': 분할만 반영, 'a': 배당까지 반영}}). 한 묶음이 실패해도 나머지는 쓴다."""
    if dl is None:
        import yfinance as yf
        dl = lambda ts: yf.download(ts, period="5y", interval="1mo", auto_adjust=False, progress=False, threads=True)      # noqa: E731
    months: list[str] = []
    out: dict[str, dict[str, list]] = {}
    tickers = list(dict.fromkeys(tickers))
    for i in range(0, len(tickers), chunk):
        part = tickers[i:i + chunk]
        try:
            df = dl(part)
            idx = [str(d)[:7] for d in df.index]
        except Exception as exc:  # noqa: BLE001
            print(f"  달마다 주가 {i}~ 실패 — {type(exc).__name__}: {str(exc)[:80]}", file=sys.stderr)
            continue
        if len(idx) > len(months):
            months = idx
        for t in part:
            row = {}
            for key, col in (("c", "Close"), ("a", "Adj Close")):
                try:
                    s = df[col][t] if t in getattr(df[col], "columns", [t]) else None
                    by = {m: float(v) for m, v in zip(idx, s) if v == v} if s is not None else {}
                except (KeyError, TypeError, ValueError):
                    by = {}
                row[key] = by
            if row["c"]:
                out[t] = row
    fixed = {t: {k: [by.get(m) for m in months] for k, by in row.items()} for t, row in out.items()}
    return months, {t: {"c": v["c"], "a": v["a"] if any(x is not None for x in v["a"]) else v["c"]} for t, v in fixed.items()}


def lens_ctx(m: str, ctx: dict, rg: dict, months: list[str], today: dt.date) -> dict[str, Any]:
    """거장별 분석이 보는 시장 사정 — 선별 문맥에 금리 상한·달 목록을 더한다."""
    return {**ctx, "mkt": m, "months": months, "today": today.isoformat(), "cap": {p: R.per_cap(p, ctx) for p in ("graham", "buffett", "munger")},
            "rate_up": rg.get("rate_up"), "us10": rg.get("y10")}


def prepare(rows: dict[str, list[dict]], hist: dict[str, dict], px: dict[str, dict], ctx: dict[str, dict]) -> dict[str, dict]:
    """모든 종목의 사실 묶음. ctx[m] 에 업종 비교표와 출렁임 중앙값을 채워 넣는다."""
    from company_profiles import INDUSTRY_KO
    facts: dict[str, dict] = {}
    for m, rs in rows.items():
        z = B.zscores(rs)
        bt = B.backtest({r["t"]: px[r["t"]]["a"] for r in rs if r["t"] in px})
        for r in rs:
            f = F.measure(r, hist.get(r["t"]), px.get(r["t"]), ctx[m])
            f.update(t=r["t"], name=r["name"], industry=r.get("industry"), sector=r.get("sector"), off_hi=r.get("off_hi"), vs200=r.get("vs200"), z=z.get(r["t"]), bt=bt.get(r["t"]))
            facts[r["t"]] = f
        vols = [facts[r["t"]].get("vol") for r in rs if facts[r["t"]].get("vol")]
        ctx[m]["median_vol"] = statistics.median(vols) if vols else None
        ups = [facts[r["t"]]["m12"] for r in rs if facts[r["t"]].get("m12") is not None]
        ctx[m]["median_m12"] = statistics.median(ups) if ups else None
    peers = B.peers(facts)
    for c in ctx.values():
        c["peers"], c["ind_ko"] = peers, {k: f"{v} 업종" for k, v in INDUSTRY_KO.items()}
    return facts


def rerank(cands: dict[str, list[dict]], facts: dict[str, dict], ctx: dict, said: dict[str, dict[str, int]] | None = None) -> tuple[dict[str, list[dict]], dict[str, list[dict]]]:
    """한 시장의 1차 후보 → (다시 매긴 순서, 1차 상위였는데 떨어진 회사와 까닭). said: 거장마다 이미 든 까닭(두 나라 카드가 한 장이라 이어서 쓴다).
    여러 해 실적이 없는 회사(상장 3년 미만 등)는 맨 뒤에 둔다 — 자리가 남을 때만 1년 숫자로 보여 준다."""
    out, miss, said = {}, {}, {} if said is None else said
    for pid, cs in cands.items():
        good, unknown, bad = [], [], []
        told = said.setdefault(pid, {})
        for i, c in enumerate(cs):
            raw = L.analyze(pid, facts.get(c["t"]), ctx)
            if raw is None:
                unknown.append(c)
            elif raw["gate"]:
                good.append((raw["score"], -i, c))
            elif i < MISS_TOP and len(bad) < 2:
                head, text = L.why_not(raw, told)
                bad.append({"t": c["t"], "code": c["code"], "name": c["name"], "head": head, "text": text})
        good.sort(key=lambda g: g[:2], reverse=True)
        first, later, seen = [], [], {}
        for _, _, c in good:
            ind = facts[c["t"]].get("industry") or c["t"]
            seen[ind] = seen.get(ind, 0) + 1
            (first if seen[ind] <= SAME_IND.get(pid, 2) else later).append(c)
        out[pid], miss[pid] = first + later + unknown, bad
    return out, miss


def nearest(pid: str, rows: list[dict], facts: dict[str, dict], ctx: dict) -> dict[str, Any] | None:
    """기준을 통과한 회사가 한 곳도 없는 날 — 그 거장의 점수로 가장 가까웠던 회사와 걸린 점."""
    best = None
    for r in rows:
        raw = L.analyze(pid, facts.get(r["t"]), ctx)
        if raw and raw["gate"] and (best is None or raw["score"] > best[0]):
            best = (raw["score"], r, raw)
    if not best:
        return None
    _, r, raw = best
    return {"t": r["t"], "code": r.get("code", r["t"]), "name": r["name"], "head": L.compose(raw)["head"], "text": R.fail_reason(pid, r, ctx), "near": True}


def _day(x: dict) -> str:
    return str((x.get("m") or {}).get("px_date") or "")


def attach(picks: dict, facts: dict[str, dict], ctx: dict[str, dict], prev: dict, today: dt.date) -> None:
    """픽마다 분석 글과 '며칠째'를 붙인다. 카드 한 장(거장 한 명) 안에서 같은 설명이 되풀이되지 않게 이미 한 이야기를 넘겨준다."""
    for pid in L.LENS:
        used: dict[str, int] = {}
        for m in ("KR", "US"):
            was = {x["t"]: x for x in ((prev.get("picks") or {}).get(m) or {}).get(pid, [])}
            for x in picks[m].get(pid, []):
                raw = L.analyze(pid, facts.get(x["t"]), ctx[m])
                if raw:
                    x["lens"] = L.compose(raw, used, mkt=m)
                    x.pop("reason", None), x.pop("sell", None)          # 문장 틀 하나로 쓴 예전 설명은 쓰지 않는다
                o = was.get(x["t"])
                x["since"] = (o or {}).get("since") or (str((prev.get("date") if o else None) or today.isoformat()))
                x["days"] = (o.get("days") or 1) + (1 if _day(x) and _day(x) != _day(o) else 0) if o else 1


def changes(picks: dict, holds: dict, cands: dict, misses: dict, prev: dict, rows: dict[str, list[dict]], facts: dict, ctx: dict[str, dict]) -> dict[str, list[dict]]:
    """어제와 견줘 들어온 종목과 빠진 종목(왜 빠졌는지) — {시장: [{'pid', 'in': [이름], 'out': [{'name', 'why'}]}]}."""
    out: dict[str, list[dict]] = {}
    for m in ("KR", "US"):
        by = {r["t"]: r for r in rows[m]}
        old_all = (prev.get("picks") or {}).get(m) or {}
        out[m] = []
        for pid in L.LENS:
            old, new = {x["t"]: x["name"] for x in old_all.get(pid, [])}, {x["t"]: x["name"] for x in picks[m].get(pid, [])}
            if not old_all or old.keys() == new.keys():
                continue
            gone = []
            for t, name in old.items():
                if t in new:
                    continue
                if t not in by:
                    why = "종목 목록에서 빠졌습니다"
                elif any(h["t"] == t for h in holds[m].get(pid, [])):
                    why = "최근 이슈로 보류했습니다"
                elif any(x["t"] == t for x in cands[m].get(pid, [])):
                    why = f"기준은 통과했지만 순위가 {[x['t'] for x in cands[m][pid]].index(t) + 1}위로 밀렸습니다"
                else:
                    raw = L.analyze(pid, facts.get(t), ctx[m])
                    passed, first = R.verdict(pid, by[t], ctx[m]) if pid != "simons" else (True, "")
                    why = first if not passed else L.why_not(raw)[0] if raw and not raw["gate"] else "점수 순위에서 밀렸습니다"
                gone.append({"name": name, "why": why})
            out[m].append({"pid": pid, "in": [n for t, n in new.items() if t not in old], "out": gone})
    return out


def gate(facts: dict[str, dict], ctx: dict):
    """대형주 칸이 묻는 것 — (거장, 종목) → (여러 해 기준을 통과했나, 한 줄 까닭). 여러 해 실적이 없으면 None."""
    def ask(pid: str, t: str) -> tuple[bool, str] | None:
        raw = L.analyze(pid, facts.get(t), ctx)
        return raw and (bool(raw["gate"]), "" if raw["gate"] else L.why_not(raw)[0])
    return ask


# 주가 흐름·점수처럼 어느 회사에나 붙는 까닭 — 장부에서 나온 까닭이 있으면 그쪽을 먼저 든다
SHALLOW = {"stop": 15, "trend": 15, "stage": 10, "mix": 18, "bt": 12, "vol": 12, "line": 8, "split": 8, "type": 8, "spot": 6}


def big_sides(big: list[dict[str, Any]], facts: dict[str, dict], ctx: dict) -> None:
    """대형주마다 '눈에 띄는 점'과 '걸리는 점' 하나씩, 그리고 가장 가까웠던 사람 — 거장들이 여러 해 장부로 본 사실에서 고른다.
    2026-12-27: 스무 장이 모두 '11명 가운데 고른 사람 0 … 가장 많이 걸린 곳은 … 예: 버핏' 한 틀이라 복붙처럼 읽혔다.
    한 나라 목록 안에서 같은 이야기나 같은 사람이 되풀이되면 점수를 깎아, 회사마다 다른 이야기가 나오게 한다."""
    used: dict[Any, int] = {}
    for x in big:
        state = {v["pid"]: v for v in x["verdicts"]}
        raws = {pid: raw for pid in L.LENS if (raw := L.analyze(pid, facts.get(x["t"]), ctx))}
        for tone in ("bad", "good"):
            other = (x.get("bad") or {}).get("pid") if tone == "good" else ""

            def weight(a: tuple[str, dict]) -> float:
                pid, p = a
                s = (state.get(pid) or {}).get("state")
                side = {"pick": 14, "rank": 8, "hold": 6}.get(s, 0) if tone == "good" else {"pick": -60, "rank": -60, "hold": -20}.get(s, 0)      # 고른 사람을 막아선 사람으로 세우지 않는다
                return p["sal"] - SHALLOW.get(p["kind"], 0) - 16 * used.get((tone, p["kind"]), 0) - 9 * used.get((tone, pid), 0) + side
            pool = [(pid, p) for pid, raw in raws.items() if pid != other for p in raw["pool"] if p["tone"] == tone]
            if pool:
                pid, p = max(pool, key=weight)
                x[tone] = {"pid": pid, "head": p["head"], "text": p["text"]}
                for k in ((tone, p["kind"]), (tone, pid)):
                    used[k] = used.get(k, 0) + 1
        near = [(d, v["pid"], how) for v in x["verdicts"] if (got := _miss(v, raws.get(v["pid"]))) for d, how in [got]]
        if near:
            _, pid, how = min(near)
            x["near"] = {"pid": pid, "text": how}


def _miss(v: dict[str, Any], raw: dict | None) -> tuple[float, str] | None:
    """얼마나 가까웠나 — (작을수록 가깝다, 까닭). 기준을 통과하고 순위에서 밀린 사람, 이슈로 보류한 사람, 여러 해로는 통과인데 지금 숫자 하나에 막힌 사람."""
    import re
    if v["state"] == "hold":
        return 1.0, "숫자는 모두 통과했지만 최근 이슈 때문에 보류했습니다."
    if v["state"] == "rank" and v.get("rank"):
        k = v.get("k") or 3
        return v["rank"] / k, f"기준은 모두 통과했지만 점수가 {v['rank']}위라, {k}곳만 고르는 데 들지 못했습니다."
    if v["state"] != "fail":
        return None
    if v["pid"] == "simons" and (m := re.search(r"가운데 (\d+)위 — (\d+)위 안만", v["why"])):
        return (int(m[1]) / int(m[2]), f"다섯 숫자의 합이 {m[1]}위인데, {m[2]}위 안에서만 고릅니다.") if int(m[1]) <= int(m[2]) * 2 else None
    if raw and raw["gate"] and v.get("kind") not in ("데이터 없음", "금융업이라 제외", "여러 해로 보면", None):
        return 4.0 - min(max(raw["score"], 0), 100) / 100, f"여러 해로 보면 통과지만 지금 숫자에서 막혔습니다 — {v['why']}."
    return None


def _etf_t(x: dict, m: str) -> str:
    code = str(x.get("code") or "")
    return f"{code}.KS" if m == "KR" and len(code) == 6 and code[0].isdigit() else code


def etf_tickers(etf: dict) -> list[str]:
    """달마다 종가를 함께 받을 ETF — 달리오의 다섯 자산과 시장 ETF."""
    return [KR_BENCH, US_BENCH] + [t for m in ("KR", "US") for x in (etf.get("dalio") or {}).get(m, []) if (t := _etf_t(x, m))]


def market_views(px: dict[str, dict], rows: dict[str, list[dict]], etf: dict) -> dict[str, dict[str, Any]]:
    """달리오(위험의 몫)·보글(시장을 이긴 종목 수) — 종목이 아니라 시장 전체를 센 카드."""
    out: dict[str, dict[str, Any]] = {"dalio": {}, "bogle": {}, "odds": {}}
    split: dict[str, Any] = {}
    for m, bench in (("KR", KR_BENCH), ("US", US_BENCH)):
        ps = {r["t"]: px[r["t"]]["a"] for r in rows[m] if r["t"] in px}
        out["odds"][m] = B.odds(ps, (px.get(bench) or {}).get("a"), {r["t"]: r["name"] for r in rows[m]})      # 경제 뉴스의 계기판도 이 숫자를 쓴다
        out["bogle"][m] = L.bogle_view(out["odds"][m], m, out["odds"].get("KR") if m == "US" else None)
        parts = [(x["role"], _etf_t(x, m), x["weight"]) for x in (etf.get("dalio") or {}).get(m, [])]
        split[m] = B.risk_split({role: px[t]["a"] for role, t, _ in parts if t in px}, {role: w for role, t, w in parts if t in px})
        out["dalio"][m] = L.dalio_view(split[m], m, split.get("KR") if m == "US" else None)
    return out
