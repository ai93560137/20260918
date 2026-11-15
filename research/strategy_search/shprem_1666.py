"""[IDEAS #1666] 假設 H79：上海金溢價變動 → 之後 24 小時國際金價。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/shprem_1666.py → SHPREM_1666.md"""
import datetime as dt
import json
import os
import sys
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_1597 as SC  # noqa: E402

OUT = os.path.join(HERE, "SHPREM_1666.md")
COST, THR = 0.00025, 0.002


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def etf():
    u = "https://query1.finance.yahoo.com/v8/finance/chart/518880.SS?period1=1370000000&period2=1793000000&interval=1d"
    j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60))["chart"]["result"][0]
    s = pd.Series(j["indicators"]["quote"][0]["close"], index=(pd.to_datetime(j["timestamp"], unit="s") + pd.Timedelta(hours=8)).normalize()).dropna(); s = s[~s.index.duplicated()]; return s[s.index <= "2026-10-31"]


def cum(sym):
    s = SC.load(sym); c = s.cumsum(); c.index = c.index + pd.Timedelta(hours=1); return c   # 棒尾時間嘅累計對數回報


def at(c, t):
    k = c.index.searchsorted(t, side="right") - 1; return np.where(k >= 0, c.values[np.clip(k, 0, None)], np.nan)


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    e = etf(); t7 = pd.DatetimeIndex(e.index).tz_localize("UTC") + pd.Timedelta(hours=7); x, h = cum("XAUUSD"), cum("USDCNH"); gx = pd.Series(at(x, t7), index=e.index); gc = pd.Series(at(h, t7), index=e.index)
    J = pd.DataFrame({"E": np.log(e).diff(), "G": gx.diff(), "C": gc.diff()}); J["F"] = J.G.shift(-1); J["P"] = J.E - J.G - J.C; J = J.dropna(); J = J[(J.E.abs() < 0.08) & (J.P.abs() < 0.03)]
    rho = float(np.corrcoef(J.P, J.F)[0, 1]); rEG = float(np.corrcoef(J.E, J.G + J.C)[0, 1]); Q = J[J.P.abs() >= THR].copy(); Q["x"] = np.sign(Q.P) * Q.F
    out = ["# #1666：假設 H79 上海金溢價變動 → 之後 24 小時國際金價", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；518880.SS 日線＋Dukascopy XAUUSD、USDCNH 每小時；{J.index[0]:%Y-%m}–{J.index[-1]:%Y-%m}，{len(J)} 日；ETF 回報同（國際金＋匯率）相關 {rEG:.2f}（數據對得上嘅檢查）；P 標準差 {100 * J.P.std():.2f}%；只讀研究", "",
           "| 期間 | 次數（|P| ≥ 0.2%） | 順 P 方向嘅 F（t） | 勝率 | P 升後 F／P 跌後 F | P 同 F 相關（全部日子） |", "|---|---|---|---|---|---|"]
    for lab, lo, hi in (("全期", "2013", "2027"), ("2013–2019", "2013", "2020"), ("2020–2026", "2020", "2027"), ("2023–2026", "2023", "2027"), ("最近 3 年", "2023-11", "2027")):
        q = Q[(Q.index >= lo) & (Q.index < hi)]; a = J[(J.index >= lo) & (J.index < hi)]
        out.append(f"| {lab} | {len(q)} | {pc(q.x.mean())}（{ts(q.x):+.2f}） | {100 * (q.x > 0).mean():.0f}% | {pc(q.F[q.P > 0].mean())}／{pc(q.F[q.P < 0].mean())} | {np.corrcoef(a.P, a.F)[0, 1]:+.3f} |")
    q5 = pd.qcut(J.P, 5, labels=False); out += ["", "- 劑量（按 P 由細到大分五份，之後 F 平均）：" + "、".join(f"{pc(v.mean())}" for _, v in J.F.groupby(q5))]
    a, b, l3 = Q[Q.index < "2020"].x, Q[Q.index >= "2020"].x, Q[Q.index >= "2023-11"].x; t = ts(Q.x); sg = np.sign(Q.x.mean()); sup = abs(t) >= 3 and a.mean() * b.mean() > 0; strg = abs(b.mean()) >= abs(a.mean()); n = sg * Q.x - COST; mon = sup and n.mean() > 0 and ts(n) >= 2 and (sg * l3 - COST).mean() > 0
    out += [f"- 全期相關 {rho:+.3f}；支持 {'✓' if sup else '✗'}（t {t:+.2f}）；加強 {'✓' if strg else '✗'}；賺錢 {'✓' if mon else '✗'}（扣成本 {pc(n.mean())}，t {ts(n):+.2f}）", f"- 判決：**{'✅ 有發現（只出影子提案）' if mon else ('✅ 統計上支持' if sup else '❌ 冇發現')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
