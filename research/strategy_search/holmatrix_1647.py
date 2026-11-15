"""[IDEAS #1647] 假設 H60：某個主要市場放假嗰日，黃金／白銀／外匯／比特幣／原油嘅表現——機械式前半搵、後半驗。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/holmatrix_1647.py → HOLMATRIX_1647.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import eurtarget_1633 as ET  # noqa: E402
import fixusd_1571 as FX     # noqa: E402
import premia_1453 as PM     # noqa: E402
import scan_1597 as SC       # noqa: E402

OUT = os.path.join(HERE, "HOLMATRIX_1647.md")
ASSET = {"黃金": ("XAUUSD", 0.0003), "白銀": ("XAGUSD", 0.0006), "EURUSD": ("EURUSD", 0.0001), "USDJPY": ("USDJPY", 0.0001), "GBPUSD": ("GBPUSD", 0.0001), "AUDUSD": ("AUDUSD", 0.0001), "比特幣": ("BTCUSD", 0.0010), "原油": ("LIGHTCMDUSD", 0.0006)}


def daily(sym):
    s = SC.load(sym) if sym == "XAUUSD" else FX.load(sym)[0]; ny = s.index.tz_convert("America/New_York"); d = (ny + pd.Timedelta(hours=7)).normalize().tz_localize(None)
    r = pd.Series(s.values, index=d).groupby(level=0).sum(); return r[(r.index.dayofweek < 5) & (r.index <= "2026-10-31") & (r.abs() < 0.3)]


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))) if len(a) > 10 else 0.0


def main():
    cal = {"美國": PM.series("^GSPC").index, "英國": PM.series("^FTSE").index, "日本": PM.series("^N225").index, "內地": PM.series("000001.SS").index}; T = ET.target_days(2003, 2026)
    out = ["# #1647：假設 H60 某個主要市場放假嗰日，各資產表現——機械式前半搵、後半驗", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy H1 合成日回報（紐約 17:00 分界）；假期＝該市場指數冇開市嘅平日（歐元區用 TARGET 曆法）；發現期 –2015-12（Welch |t| ≥ 3 入選），驗證期 2016–2026；單位 %", "",
           "| 資產 | 放假市場 | 方向 | 發現期：假期日平均／差距（Welch t，日數） | 驗證期：假期日平均／差距（Welch t，日數） | 驗證期扣成本（t） | 通過 | 賺錢 |", "|---|---|---|---|---|---|---|---|"]
    ncell = nsel = npass = 0; top = []
    for an, (sym, cost) in ASSET.items():
        r = daily(sym)
        for hn in ("美國", "英國", "歐元區", "日本", "內地"):
            hol = pd.Series(r.index.isin(T) if hn == "歐元區" else ~r.index.isin(cal[hn]), index=r.index); d, v = r[r.index < "2016-01-01"], r[r.index >= "2016-01-01"]; ncell += 1
            a, b = d[hol[d.index]], d[~hol[d.index]]; t = welch(a, b); top.append((abs(t), an, hn, t))
            if abs(t) < 3:
                continue
            sg = np.sign(a.mean() - b.mean()); a2, b2 = v[hol[v.index]], v[~hol[v.index]]; t2 = sg * welch(a2, b2); ps = t2 >= 2 and sg * (a2.mean() - b2.mean()) >= 0.75 * sg * (a.mean() - b.mean()); n = sg * a2 - cost; mn = ps and n.mean() > 0 and ts(n) >= 2; nsel += 1; npass += ps
            out.append(f"| {an} | {hn} | {'假期偏升' if sg > 0 else '假期偏跌'} | {100 * a.mean():+.3f}／{100 * (a.mean() - b.mean()):+.3f}（{t:+.2f}，{len(a)}） | {100 * a2.mean():+.3f}／{100 * (a2.mean() - b2.mean()):+.3f}（{welch(a2, b2):+.2f}，{len(a2)}） | {100 * n.mean():+.3f}（{ts(n):+.2f}） | {'✅' if ps else '❌'} | {'✅' if mn else '❌'} |")
    top.sort(reverse=True)
    out += ["", f"- 共 {ncell} 格；入選 {nsel} 格；通過 {npass} 格；發現期 |t| 最大五格：" + "、".join(f"{a}×{h}（t {t:+.2f}）" for _, a, h, t in top[:5]), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
