"""[IDEAS #1653] 假設 H66：內地長假期，中國主導嘅商品點走。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/cncomm_1653.py → CNCOMM_1653.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "CNCOMM_1653.md")
A = {"銅": "HG=F", "大豆": "ZS=F", "原油": "CL=F", "白銀": "SI=F", "黃金": "GC=F", "澳元": "AUDUSD=X", "鉑金": "PL=F", "棉花": "CT=F"}
LO, HI, SPLIT = "2000-09-01", "2026-10-31", "2013-01-01"


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def welch(a, b):
    a, b = a.dropna(), b.dropna(); return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    sh = PM.series("000001.SS"); R = {}
    for n, tk in A.items():
        s = PM.series(tk); r = s.pct_change().dropna(); r = r[(r.index >= LO) & (r.index <= HI) & (r.index.dayofweek < 5) & (r.abs() < 0.15)]; R[n] = r
    R = pd.DataFrame(R); P = R.mean(axis=1)[R.count(axis=1) >= 5]; R["**等權組合**"] = P
    out = ["# #1653：假設 H66 內地長假期，中國主導嘅商品點走", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 期貨日線 {LO[:7]}–{HI[:7]}；休市日＝上證冇開市而該品種有成交嘅平日；只讀研究", "",
           "| 品種 | 休市日數 | 休市日平均（t） | 其他日子 | 差距（Welch t） | 2000–2012 差距（t） | 2013–2026 差距（t） | 重開第一日（t） | 過關 |", "|---|---|---|---|---|---|---|---|---|"]
    res = {}
    for n in R:
        r = R[n].dropna(); c = pd.Series(~r.index.isin(sh.index), index=r.index); a, b = r[c], r[~c]; w = welch(a, b); d = []
        for lo, hi in ((LO, SPLIT), (SPLIT, "2027-01-01")):
            m = (r.index >= lo) & (r.index < hi); d.append((r[m & c].mean() - r[m & ~c].mean(), welch(r[m & c], r[m & ~c])))
        ro = r[(~c) & c.shift(1, fill_value=False)]; thr = 3.0 if n.startswith("**") else 3.5; ok = abs(w) >= thr and d[0][0] * d[1][0] > 0; res[n] = (ok, d, w)
        out.append(f"| {n} | {len(a)} | {pc(a.mean())}（{ts(a):+.2f}） | {pc(b.mean())} | {pc(a.mean() - b.mean())}（{w:+.2f}） | {pc(d[0][0])}（{d[0][1]:+.2f}） | {pc(d[1][0])}（{d[1][1]:+.2f}） | {pc(ro.mean())}（{ts(ro):+.2f}） | {'✅' if ok else '❌'} |")
    ok, d, w = res["**等權組合**"]; ind = [n for n in A if res[n][0]]
    out += ["", f"- 主檢驗（等權組合）：{'✅ 過' if ok else '❌ 唔過'}（Welch t {w:+.2f}）；加強：{'✓' if abs(d[1][0]) >= abs(d[0][0]) and d[0][0] * d[1][0] > 0 else '✗'}；個別過關：{('、'.join(ind)) or '冇'}",
            f"- 判決：**{'✅ 有發現（再計賺錢門檻）' if (ok or ind) else '❌ 冇發現'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
