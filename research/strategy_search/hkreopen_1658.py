"""[IDEAS #1658] 假設 H71：內地休市期間港股升得愈多，重開第一日回吐愈多？規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/hkreopen_1658.py → HKREOPEN_1658.md"""
import datetime as dt
import json
import os
import sys
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fund_1638 as F     # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "HKREOPEN_1658.md")


def ols(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float); X = np.column_stack([np.ones(len(x)), x]); b = np.linalg.lstsq(X, y, rcond=None)[0]; e = y - X @ b
    V = np.linalg.inv(X.T @ X) @ (X.T * e ** 2) @ X @ np.linalg.inv(X.T @ X)   # White 穩健
    return b[1], b[1] / np.sqrt(V[1, 1]), b[0]


def yahoo_ohlcv(tk):
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{tk}?period1=915148800&period2=1793000000&interval=1d"
    j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60))["chart"]["result"][0]; q = j["indicators"]["quote"][0]
    df = pd.DataFrame({"o": q["open"], "c": q["close"], "v": q["volume"]}, index=(pd.to_datetime(j["timestamp"], unit="s") + pd.Timedelta(hours=8)).normalize()); return df.dropna()[lambda d: ~d.index.duplicated()]


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    R = F.runs().dropna(); out = ["# #1658：假設 H71 內地休市期間港股升得愈多，重開第一日回吐愈多？", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；恒生指數 2000-01–2026-10，{len(R)} 個休市段；迴歸 O（重開第一日）＝a＋b·R（休市段累計）；White 穩健 t；只讀研究", "",
                                  "| 期間 | 段數 | b（t） | a | R>0 嘅段：重開日（t，段數） | R≤0 嘅段：重開日（t，段數） |", "|---|---|---|---|---|---|"]
    B = {}
    for lab, lo, hi in (("2000–2026", "2000", "2027"), ("2000–2012", "2000", "2013"), ("2013–2026", "2013", "2027")):
        q = R[(R.index >= lo) & (R.index < hi)]; b, t, a = ols(q.ret, q.reopen); B[lab] = (b, t); up, dn = q.reopen[q.ret > 0], q.reopen[q.ret <= 0]
        out.append(f"| {lab} | {len(q)} | {b:+.3f}（{t:+.2f}） | {pc(a)} | {pc(up.mean())}（{F.ts(up):+.2f}，{len(up)}） | {pc(dn.mean())}（{F.ts(dn):+.2f}，{len(dn)}） |")
    sup = B["2000–2026"][0] < 0 and B["2000–2026"][1] <= -2.5 and B["2000–2012"][0] < 0 and B["2013–2026"][0] < 0; up = R.reopen[R.ret > 0]; cond = up.mean() < 0 and F.ts(up) <= -2.5
    out += ["", f"- 支持暫時壓力 {'✓' if sup else '✗'}；條件策略（R>0 先喺重開日做空）{'✓' if cond else '✗'}", f"- 判決：**{'✅ 支持暫時性價格壓力' if sup else ('❌ 唔支持（斜率唔係負）' if B['2000–2026'][0] >= 0 else '未能判斷')}**", ""]
    try:
        E = yahoo_ohlcv("2800.HK"); sh = PM.series("000001.SS"); E["on"] = E.o / E.c.shift(1) - 1; E["id"] = E.c / E.o - 1; E = E.dropna(); E = E[(E.index <= "2026-10-31") & (E.index.dayofweek < 5) & (E.on.abs() < 0.15)]; c = ~E.index.isin(sh.index)
        out += ["## 描述：盈富基金（2800.HK）隔夜同日內", "", "| | 日數 | 隔夜（收市→開市）（t） | 日內（開市→收市）（t） |", "|---|---|---|---|",
                f"| 內地休市日 | {int(c.sum())} | {pc(E.on[c].mean())}（{F.ts(E.on[c]):+.2f}） | {pc(E['id'][c].mean())}（{F.ts(E['id'][c]):+.2f}） |", f"| 其他日子 | {int((~c).sum())} | {pc(E.on[~c].mean())}（{F.ts(E.on[~c]):+.2f}） | {pc(E['id'][~c].mean())}（{F.ts(E['id'][~c]):+.2f}） |", ""]
        H = yahoo_ohlcv("%5EHSI"); H = H[(H.v > 0) & (H.index >= "2003-01-01") & (H.index <= "2026-10-31")]; rel = H.v / H.v.rolling(21, center=True, min_periods=10).median(); ch = ~H.index.isin(sh.index)
        out += [f"- 恒指成交量（相對前後 21 日中位數）：內地休市日中位 {rel[ch].median():.2f} 倍（{int(ch.sum())} 日），其他日子 {rel[~ch].median():.2f} 倍", ""]
    except Exception as exc:  # noqa: BLE001
        out += [f"- 描述部分攞唔到數據：{str(exc)[:80]}", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
