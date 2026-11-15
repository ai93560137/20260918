"""[IDEAS #1654] 假設 H67：印度每月定額供款（SIP）日子——月頭 1–10 號股市偏強而且愈來愈強。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/sip_1654.py → SIP_1654.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "SIP_1654.md")
SPLIT = "2017-01-01"


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def rets(tk):
    s = PM.series(tk); r = s.pct_change().dropna(); return r[(r.index <= "2026-10-31") & (r.abs() < 0.2)]


def dd(r, lo, hi, drop3=False):
    r = r[(r.index >= lo) & (r.index < hi)]; w = pd.Series(r.index.day <= 10, index=r.index)
    if drop3:
        k = r.groupby(r.index.to_period("M")).cumcount(); r, w = r[k >= 3], w[k >= 3]
    a, b = r[w], r[~w]; return a.mean() - b.mean(), welch(a, b), np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)), a.mean(), b.mean(), len(a)


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    out = ["# #1654：假設 H67 印度 SIP 日子（每月 1–10 號）股市偏強", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線；D＝1–10 號交易日平均 − 其他日子平均；只讀研究", "",
           "| 指數 | 期間 | 窗口日數 | 窗口日 | 其他日子 | D（Welch t） | 剔走頭 3 個交易日嘅 D（t） |", "|---|---|---|---|---|---|---|"]
    R = {}
    for n, tk in (("Sensex", "^BSESN"), ("Nifty 50", "^NSEI"), ("Nifty Next 50", "^NSMIDCP"), ("INDA（美元）", "INDA")):
        try:
            r = rets(tk)
        except Exception as exc:  # noqa: BLE001
            out.append(f"| {n} | 冇數據 {str(exc)[:40]} | | | | | |"); continue
        for lab, lo, hi in ((f"{r.index[0]:%Y}–2016", "1990-01-01", SPLIT), ("2017–2026", SPLIT, "2027-01-01"), ("2022–2026", "2022-01-01", "2027-01-01")):
            if (r.index < hi).sum() - (r.index < lo).sum() < 300:
                continue
            d, t, se, a, b, k = dd(r, lo, hi); d3, t3, *_ = dd(r, lo, hi, True); R[(n, lab[-9:])] = (d, t, se, d3, t3)
            out.append(f"| {n} | {lab} | {k} | {pc(a)} | {pc(b)} | {pc(d)}（{t:+.2f}） | {pc(d3)}（{t3:+.2f}） |")
    s1 = R[("Sensex", "2017–2026")]; s0 = [v for k, v in R.items() if k[0] == "Sensex" and k[1] != "2017–2026" and k[1] != "2022–2026"][0]; n1 = R[("Nifty 50", "2017–2026")]
    sup = s1[0] > 0 and s1[1] >= 3 and n1[0] > 0; tdd = (s1[0] - s0[0]) / np.sqrt(s1[2] ** 2 + s0[2] ** 2); strg = s1[0] > s0[0] and tdd >= 2; nt = s1[3] > 0 and s1[4] >= 2
    try:
        r = rets("INDA"); r = r[r.index >= SPLIT]; m = r[r.index.day <= 10].groupby(r[r.index.day <= 10].index.to_period("M")).sum() - 0.001; mon = m.mean() > 0 and ts(m) >= 2; mt = f"INDA 每月窗口淨 {pc(m.mean())}（t {ts(m):+.2f}，{len(m)} 個月）"
    except Exception as exc:  # noqa: BLE001
        mon, mt = False, f"INDA 冇數據 {str(exc)[:40]}"
    out += ["", f"- 支持 {'✓' if sup else '✗'}；加強 {'✓' if strg else '✗'}（差中之差 {pc(s1[0] - s0[0])}，t {tdd:+.2f}）；唔係舊月頭效應 {'✓' if nt else '✗'}；賺錢 {'✓' if mon else '✗'}（{mt}）",
            f"- 判決：**{'✅ 有發現（只出影子提案）' if (sup and strg and nt and mon) else ('部分支持' if sup else ('❌ 證偽' if s1[0] <= 0 else '❌ 冇發現'))}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
