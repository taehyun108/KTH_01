"""회사마다 여러 해 실적(연간 4~5개 · 최근 분기 5~6개)을 모아 둔다 — 투자 거장의 깊은 분석(master_lens.py)이 쓴다.

왜 필요한가 (2026-12-27 사용자: '거장 내용을 조금 더 심도 있게 분석해 달라. 같은 내용을 복붙하는 느낌이다')
  선별과 설명이 최근 1년 숫자 하나씩만 봤다. 그래서 메모리 호황의 정점 이익만 보고 버핏·멍거·피셔·막스가 모두 SK하이닉스를
  골랐고(14일 연속), 이유도 회사 이름과 숫자만 바뀐 같은 문장이었다. 몇 해를 이어 봐야 '이 이익이 보통 해의 이익인가', '번 돈을
  다시 넣어 더 벌었나', '재고가 매출보다 빨리 느나' 같은 거장마다 다른 질문에 답할 수 있다.

모양 (cache/history.json) — 값이 없으면 null, 금액은 유효숫자 네 자리(파일을 작게)
  {"005930.KS": {"d": 받은 날, "y": [결산일, 오래된 순], "rev": […], …, "q": [분기 말, 오래된 순], "qrev": […], …}}
비용: 회사마다 야후에 다섯 번, 0.7~1초. 새로 받은 지 TTL_DAYS(+회사마다 0~9일)가 안 된 것은 다시 묻지 않는다 — 하루 25곳 안팎.
야후는 연간 네다섯 해, 분기 대여섯 개만 준다. 다시 받을 때마다 옛 값을 버리지 않고 이어 붙여(merge) 해가 갈수록 긴 역사가 쌓인다.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
import zlib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache/history.json"
TTL_DAYS = 25
YEARS, QUARTERS = 5, 6             # 한 번에 받는 만큼
KEEP_YEARS, KEEP_QUARTERS = 10, 16  # 이어 붙여 간직하는 만큼

# 우리 이름 → 야후 재무제표의 줄 이름(앞에서부터 있는 것)
INCOME = {"rev": ("Total Revenue", "Operating Revenue"), "gp": ("Gross Profit",), "op": ("Operating Income", "Total Operating Income As Reported"),
          "ni": ("Net Income Common Stockholders", "Net Income"), "eps": ("Diluted EPS", "Basic EPS"), "sh": ("Diluted Average Shares", "Basic Average Shares"),
          "rd": ("Research And Development",), "int": ("Interest Expense", "Interest Expense Non Operating"), "ebit": ("EBIT",)}
BALANCE = {"eq": ("Stockholders Equity", "Common Stock Equity"), "liab": ("Total Liabilities Net Minority Interest",), "debt": ("Total Debt",),
           "cash": ("Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"), "inv": ("Inventory",),
           "rec": ("Accounts Receivable", "Receivables"), "ca": ("Current Assets",), "cl": ("Current Liabilities",), "assets": ("Total Assets",)}
CASH = {"ocf": ("Operating Cash Flow",), "capex": ("Capital Expenditure",), "da": ("Depreciation And Amortization", "Depreciation Amortization Depletion"),
        "div": ("Cash Dividends Paid", "Common Stock Dividend Paid"), "buy": ("Repurchase Of Capital Stock",)}
Q_INCOME = {"qrev": INCOME["rev"], "qop": INCOME["op"], "qni": INCOME["ni"]}
Q_BALANCE = {"qinv": BALANCE["inv"]}


def _num(v: Any) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f or f in (float("inf"), float("-inf")) else float(f"{f:.4g}")


def _table(df, names: dict[str, tuple[str, ...]], days: list[str]) -> dict[str, list[float | None]]:
    """재무제표 표 → {이름: 결산일 순 값들}. 줄 이름은 회사마다 있고 없고가 달라, 앞에서부터 값이 있는 것을 쓴다."""
    out: dict[str, list[float | None]] = {}
    cols = {str(c)[:10]: c for c in getattr(df, "columns", [])}
    for key, rows in names.items():
        vals = []
        for d in days:
            v = None
            for r in rows:
                if d in cols and r in df.index:
                    cell = df.loc[r, cols[d]]
                    v = _num(cell.iloc[0] if hasattr(cell, "iloc") else cell)
                if v is not None:
                    break
            vals.append(v)
        out[key] = vals
    return out


def _days(df, n: int) -> list[str]:
    return sorted({str(c)[:10] for c in getattr(df, "columns", [])})[-n:]


def fetch(ticker: str, today: dt.date, yf=None) -> dict[str, Any] | None:
    """야후에서 한 회사. 연간 매출이 하나도 없으면 None."""
    if yf is None:
        import yfinance as yf
    tk = yf.Ticker(ticker)
    inc = tk.income_stmt
    days = _days(inc, YEARS)
    if not days:
        return None
    out: dict[str, Any] = {"d": today.isoformat(), "y": days, **_table(inc, INCOME, days)}
    # 가장 오래된 해는 매출이 비어 올 때가 많다 — 앞쪽 빈 해는 뺀다
    while out["y"] and out["rev"][0] is None and out["ni"][0] is None:
        for k, v in out.items():
            if isinstance(v, list):
                v.pop(0)
    if not out["y"]:
        return None
    out |= _table(tk.balance_sheet, BALANCE, out["y"]) | _table(tk.cashflow, CASH, out["y"])
    qi = tk.quarterly_income_stmt
    out["q"] = _days(qi, QUARTERS)
    out |= _table(qi, Q_INCOME, out["q"]) | _table(tk.quarterly_balance_sheet, Q_BALANCE, out["q"])
    return out


def merge(old: dict | None, new: dict) -> dict:
    """새로 받은 실적에 예전에 받아 둔 더 오래된 해·분기를 이어 붙인다. 겹치는 때는 새 값, 새 값이 비었으면 옛 값."""
    if not old:
        return new
    out = {"d": new["d"]}
    for axis, keys, keep in (("y", [*INCOME, *BALANCE, *CASH], KEEP_YEARS), ("q", [*Q_INCOME, *Q_BALANCE], KEEP_QUARTERS)):
        a, b = old.get(axis) or [], new.get(axis) or []
        days = sorted(set(a) | set(b))[-keep:]
        out[axis] = days
        for k in keys:
            was, now = dict(zip(a, old.get(k) or [])), dict(zip(b, new.get(k) or []))
            out[k] = [now[d] if now.get(d) is not None else was.get(d) for d in days]
    return out


def load() -> dict[str, dict]:
    try:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(cache: dict[str, dict]) -> None:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text("{\n" + ",\n".join(f"{json.dumps(t)}: {json.dumps(v, ensure_ascii=False, separators=(',', ':'))}" for t, v in sorted(cache.items())) + "\n}\n",
                     encoding="utf-8")


def refresh(cache: dict[str, dict], tickers: list[str], today: dt.date, budget_sec: float = 300, stop_after: int = 12, fetch_fn=fetch) -> dict[str, int]:
    """없거나 오래된 것을 tickers 순서대로(없는 것 먼저) 새로 받는다. 시간이 다 되거나 연달아 실패하면(야후가 막음) 접고 있던 것을 쓴다."""
    def age(t: str) -> int:
        try:
            return (today - dt.date.fromisoformat(cache[t]["d"])).days
        except (KeyError, ValueError):
            return 9999
    tickers = list(dict.fromkeys(tickers))
    late = [t for t in tickers if age(t) >= TTL_DAYS + zlib.crc32(t.encode()) % 10]        # 한날에 몰리지 않게 회사마다 며칠씩 다르게
    need = [t for t in late if t not in cache] + sorted((t for t in late if t in cache), key=age, reverse=True)
    stat = {"have": sum(1 for t in tickers if t in cache), "need": len(need), "new": 0, "none": 0, "fail": 0}
    row, end = 0, time.time() + budget_sec
    for t in need:
        if row >= stop_after or time.time() > end:
            stat["stopped"] = 1
            break
        try:
            got = fetch_fn(t, today)
        except Exception as exc:  # noqa: BLE001 — 한 회사 실패가 전체를 막지 않는다
            row += 1
            stat["fail"] += 1
            if stat["fail"] <= 3:
                print(f"  [여러 해 실적 {t}] {type(exc).__name__}: {str(exc)[:80]}", file=sys.stderr)
            continue
        row = 0
        if got:
            cache[t] = merge(cache.get(t), got)
            stat["new"] += 1
        else:
            stat["none"] += 1
    return stat
