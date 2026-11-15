"""[IDEAS #1584–#1586] 假設 H23：EURUSD 倫敦中午前走弱跟美國鐘定歐洲鐘（夏令時間錯位週、美國假期），同埋歐元對所有貨幣。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/euroclock_1584.py → EUROCLOCK_1584.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402

OUT = os.path.join(HERE, "EUROCLOCK_1584.md")
# 歐元對各貨幣：EURxxx ＝ EURUSD ＋ sg × 美元貨幣對（sg=+1：USDxxx；−1：xxxUSD）
SYN = {"CHF": ("USDCHF", 1), "CAD": ("USDCAD", 1), "AUD": ("AUDUSD", -1), "NZD": ("NZDUSD", -1), "SEK": ("USDSEK", 1), "NOK": ("USDNOK", 1), "PLN": ("USDPLN", 1), "CZK": ("USDCZK", 1), "HUF": ("USDHUF", 1)}


def welch(a, b):
    a, b = a.dropna(), b.dropna(); return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    H = pd.DataFrame({h: -FX.window("EURUSD_ALL", (h,)) for h in range(8, 16)}).dropna()          # 做空 EURUSD，倫敦每個鐘
    noon = pd.DatetimeIndex(H.index).tz_localize("Europe/London") + pd.Timedelta(hours=12)
    off = pd.Series([(t.utcoffset() - t.tz_convert("America/New_York").utcoffset()).total_seconds() / 3600 for t in noon], index=H.index)
    mis = off == 4; A, B = H[mis], H[~mis]; d = H[10] - H[12]; D = d[mis].mean() - d[~mis].mean(); tD = welch(d[mis], d[~mis]); w = H[11] + H[12]
    v = "美國鐘" if (D > 0 and tD >= 2) else ("歐洲鐘" if (abs(tD) < 1 and w[mis].mean() > 0 and w[mis].mean() >= w[~mis].mean() / 2) else "未能判斷")
    out = ["# #1584–#1586：假設 H23 EURUSD 中午前走弱——美國鐘定歐洲鐘", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價，{H.index[0]:%Y-%m}–{H.index[-1]:%Y-%m}；方向一律做空 EURUSD；單位：點子（0.01%）；只讀研究", "",
           "## #1584 夏令時間錯位週", "", f"- 錯位日（紐約同倫敦差 4 個鐘）{int(mis.sum())} 日；正常日 {int((~mis).sum())} 日", "", "| 倫敦時間 | " + " | ".join(f"{h}–{h + 1} 點" for h in range(8, 16)) + " |", "|---|" + "---|" * 8,
           "| 正常日（t） | " + " | ".join(f"{bp(B[h].mean())}（{ts(B[h]):+.1f}）" for h in range(8, 16)) + " |", "| 錯位日（t） | " + " | ".join(f"{bp(A[h].mean())}（{ts(A[h]):+.1f}）" for h in range(8, 16)) + " |", "",
           f"- 11–13 點：正常日 {bp(w[~mis].mean())}（t {ts(w[~mis]):+.2f}）；錯位日 {bp(w[mis].mean())}（t {ts(w[mis]):+.2f}）；錯位日 10–12 點 {bp((H[10] + H[11])[mis].mean())}（t {ts((H[10] + H[11])[mis]):+.2f}）",
           f"- D＝（10 點鐘 − 12 點鐘）錯位日 − 正常日＝{bp(D)} 點子（Welch t {tD:+.2f}）；判決：**{v}**", ""]
    hol = USFederalHolidayCalendar().holidays(start="2003-01-01", end="2026-12-31"); ish = pd.Series(H.index.isin(hol), index=H.index); a, b = w[ish], w[~ish]; th = welch(a, b)
    v85 = "美國資金流" if (a.mean() <= b.mean() / 2 and th <= -2) else ("唔關美國事" if a.mean() >= b.mean() / 2 else "未能判斷")
    out += ["## #1585 美國假期", "", f"- 美國聯邦假期（平日）{len(a)} 日：11–13 點 {bp(a.mean())}（t {ts(a):+.2f}）；其他日子 {len(b)} 日：{bp(b.mean())}（t {ts(b):+.2f}）；差異 Welch t {th:+.2f}", f"- 判決：**{v85}**", "",
            "## #1586 歐元對所有貨幣（11–13 點，歐元回報；描述性）", "", "| 歐元對 | 日數 | 每日平均（t） | 最近 5 年（t） |", "|---|---|---|---|"]
    E = FX.window("EURUSD", (11, 12)); X = {"USD": E, "GBP": FX.window("EURGBP", (11, 12)), "JPY": FX.window("EURJPY", (11, 12))}
    for c, (s, sg) in SYN.items():
        X[c] = (E + sg * FX.window(s, (11, 12))).dropna()
    neg = 0
    for c, x in X.items():
        x5 = x[x.index >= "2021-11-01"]; neg += x.mean() < 0; out.append(f"| {c}{'（直接報價）' if c in ('USD', 'GBP', 'JPY') else '（合成）'} | {len(x)} | {bp(x.mean())}（t {ts(x):+.2f}） | {bp(x5.mean())}（t {ts(x5):+.2f}） |")
    out += ["", f"- 歐元為負：{neg}／{len(X)}", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
