"""✍️ 分析專欄補數（總指揮 11-19 轉使用者要求：補 30 分 K 200 SMA、VIX、寬度三個缺口）。

用法：python3 research/longfei_analyst/gaps.py [--breadth]
輸出 JSON：
  sma30m：ES=F、NQ=F 30 分 K 最後 200 根收市平均（Yahoo chart API interval=30m range=60d）＋最新價
  vix：^VIX 最近兩日收市＋最新
  s5tw（--breadth）：S&P 500 現成份股（claude/gifted-carson-v2tvhw universes/sp500/membership.csv，end 空白）
        收市高過 20 日平均嘅比例（自算，代替 TradingView S5TW；MMTW 冇免費 API，以使用者截圖為準）
注意：ES=F 同 TradingView ES1! 連續合約／時段口徑唔同，30 分 200 SMA 會差十幾點；有使用者圖就以佢為準，寫「約 X–Y（數據源差）」。
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import subprocess
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

UA = {"User-Agent": "Mozilla/5.0"}


def chart(sym: str, interval: str, rng: str):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval={interval}&range={rng}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
        res = json.load(r)["chart"]["result"][0]
    ts = res.get("timestamp") or []
    cl = res["indicators"]["quote"][0]["close"]
    return [(t, c) for t, c in zip(ts, cl) if c is not None], res.get("meta", {})


def sma30m(sym: str):
    rows, meta = chart(sym, "30m", "60d")
    closes = [c for _, c in rows]
    last_t = datetime.fromtimestamp(rows[-1][0], timezone.utc).isoformat(timespec="minutes")
    return {"sma200": round(sum(closes[-200:]) / 200, 2), "sma100": round(sum(closes[-100:]) / 100, 2),
            "sma50": round(sum(closes[-50:]) / 50, 2), "last": round(closes[-1], 2), "last_bar_utc": last_t,
            "bars": len(closes)}


def vix():
    rows, meta = chart("^VIX", "1d", "10d")
    out = [{"date": datetime.fromtimestamp(t, timezone.utc).date().isoformat(), "close": round(c, 2)} for t, c in rows[-3:]]
    return {"recent": out, "live": meta.get("regularMarketPrice")}


def members():
    txt = subprocess.run(["git", "show", "origin/claude/gifted-carson-v2tvhw:universes/sp500/membership.csv"],
                         capture_output=True, text=True, check=True).stdout
    return sorted({r["ticker"].replace(".", "-") for r in csv.DictReader(io.StringIO(txt)) if not r.get("end")})


def s5tw():
    def one(t):
        try:
            rows, _ = chart(t, "1d", "3mo")
            return t, rows
        except Exception:
            return t, None
    with ThreadPoolExecutor(16) as ex:
        data = dict(ex.map(one, members()))
    days = {}
    for t, rows in data.items():
        if not rows or len(rows) < 21:
            continue
        closes = [c for _, c in rows]
        dates = [datetime.fromtimestamp(ts, timezone.utc).date().isoformat() for ts, _ in rows]
        for i in range(len(closes) - 5, len(closes)):
            if i < 19:
                continue
            above = closes[i] > sum(closes[i - 19:i + 1]) / 20
            d = days.setdefault(dates[i], [0, 0])
            d[0] += above
            d[1] += 1
    return {d: {"pct": round(a / n * 100, 2), "n": n} for d, (a, n) in sorted(days.items()) if n > 300}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--breadth", action="store_true")
    a = ap.parse_args()
    out = {"now_utc": datetime.now(timezone.utc).isoformat(timespec="minutes"),
           "sma30m": {s: sma30m(s) for s in ("ES=F", "NQ=F")}, "vix": vix()}
    if a.breadth:
        out["s5tw_self"] = s5tw()
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == "__main__":
    main()
