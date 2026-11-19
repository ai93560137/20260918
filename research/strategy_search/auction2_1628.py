"""[IDEAS #1628] 假設 H43：美債拍賣前讓價仲喺度、冇減弱、而且隨發行金額加大。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/auction2_1628.py → AUCTION2_1628.md"""
import datetime as dt
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import auction_1610 as AU       # noqa: E402
import bondext_1598 as B0       # noqa: E402
import bondext_more_1600 as BM  # noqa: E402

OUT = os.path.join(HERE, "AUCTION2_1628.md")
TEN = {2: "DGS2", 3: "DGS3", 5: "DGS5", 7: "DGS7", 10: "DGS10", 20: "DGS20", 30: "DGS30"}


def tenor(term):
    """只收名義附息債嘅標準年期：N 年，或者（N−1）年 10／11 個月（增發）。其他（多數係抗通脹債增發、浮息債）唔收。"""
    m = re.fullmatch(r"(\d+)-Year(?: (\d+)-Month)?", str(term))
    if not m:
        return None
    y, mo = int(m.group(1)), int(m.group(2) or 0)
    if mo == 0 and y in TEN:
        return y
    if mo in (10, 11) and (y + 1) in TEN and (y + 1) >= 10:
        return y + 1
    return None


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    b = lambda x: f"{100 * x:+.2f}"  # noqa: E731
    A = AU.auctions(); A["ten"] = A.security_term.map(tenor); A = A.dropna(subset=["ten"]); A["amt"] = pd.to_numeric(A.offering_amt, errors="coerce"); rows = []
    for ten, sid in TEN.items():
        y = B0.fred(sid); y = y[y.index >= "2008-06-01"]; d3 = (y - y.shift(3)).dropna(); base = d3.groupby(d3.index.year).mean(); idx = y.index; a = A[A.ten == ten]
        for _, r in a.iterrows():
            k = idx.searchsorted(r.auction_date)
            if k >= len(idx) or idx[k] != r.auction_date or k < 4 or k + 3 >= len(idx):
                continue
            pre = y.iloc[k - 1] - y.iloc[k - 4]; post = y.iloc[k + 3] - y.iloc[k]; rows.append((r.auction_date, ten, pre - base[idx[k].year], post - base[idx[k].year], pre, r.amt))
    E = pd.DataFrame(rows, columns=["d", "ten", "xpre", "xpost", "pre", "amt"]); E = E[(E.d >= "2009-01-01") & (E.d <= "2026-10-20")]
    D = E.groupby("d")[["xpre", "xpost", "pre"]].mean(); old, new = D[D.index < "2021-01-01"], D[D.index >= "2021-01-01"]
    okA = D.xpre.mean() > 0 and ts(D.xpre) >= 3 and new.xpre.mean() >= 0.75 * old.xpre.mean()
    out = ["# #1628：假設 H43 美債拍賣前讓價——仲喺度？冇減弱？隨發行量加大？", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；財政部拍賣日曆（名義附息債標準年期 {len(E)} 次、{len(D)} 個拍賣日，2009-01–2026-10）；FRED 對應年期孳息；超額＝拍賣前 3 日變動 − 同年同年期所有 3 日變動平均；單位：基點；只讀研究", "",
           "## (a) 仲喺度而且冇減弱", "", "| 期間 | 拍賣日數 | 拍賣前超額（t） | 拍賣後超額（t） | 拍賣前原始 |", "|---|---|---|---|---|"]
    for lab, x in (("2009–2026", D), ("2009–2020", old), ("2021–2026", new), ("2009–2014", D[D.index < "2015-01-01"]), ("2015–2020", D[(D.index >= "2015-01-01") & (D.index < "2021-01-01")]), ("2023–2026", D[D.index >= "2023-01-01"])):
        out.append(f"| {lab} | {len(x)} | {b(x.xpre.mean())}（{ts(x.xpre):+.2f}） | {b(x.xpost.mean())}（{ts(x.xpost):+.2f}） | {b(x.pre.mean())} |")
    out += ["", f"- 2021 後 ÷ 2009–2020＝{new.xpre.mean() / old.xpre.mean():.2f}；判決：**{'✅ 仲喺度而且冇減弱' if okA else ('❌ 冇' if D.xpre.mean() <= 0 else '未能判斷')}**", "", "| 年期 | 次數 | 拍賣前超額（t） | 2021 之後（t） |", "|---|---|---|---|"]
    for ten in TEN:
        x = E[E.ten == ten]; n = x[x.d >= "2021-01-01"]; out.append(f"| {ten} 年 | {len(x)} | {b(x.xpre.mean())}（{ts(x.xpre):+.2f}） | {b(n.xpre.mean())}（{ts(n.xpre):+.2f}） |")
    E["big"] = E.groupby("ten").amt.transform(lambda s: s >= s.median()); big, small = E[E.big].xpre, E[~E.big].xpre; tw = welch(big, small)
    out += ["", "## (b) 隨發行金額加大", "", f"- 金額大嗰半（{len(big)} 次）{b(big.mean())}（t {ts(big):+.2f}）；金額細嗰半（{len(small)} 次）{b(small.mean())}（t {ts(small):+.2f}）；差 {b(big.mean() - small.mean())}（Welch t {tw:+.2f}） → **{'✅ 支持' if (big.mean() > small.mean() and tw >= 2) else '❌ 唔支持'}**", ""]
    out += ["## 賺錢（10 年同 30 年拍賣前 3 日做空，扣 0.06%／次）", ""]
    okM = True
    for tk, ten in (("IEF", 10), ("TLT", 30)):
        r = BM.rets(tk); idx = r.index; res = {}
        for d in sorted(set(E[E.ten == ten].d)):
            k = idx.searchsorted(d)
            if k < len(idx) and idx[k] == d and k >= 3:
                res[d] = -r.iloc[k - 3:k].sum() - 0.0006
        x = pd.Series(res); n = x[x.index >= "2021-01-01"]; okM &= x.mean() > 0 and ts(x) >= 2 and n.mean() > 0
        out.append(f"- 做空 {tk}（{ten} 年拍賣前 3 日，{len(x)} 次）：每次 {100 * x.mean():+.3f}%（t {ts(x):+.2f}）；2021 之後 {100 * n.mean():+.3f}%（t {ts(n):+.2f}）；2015–2020 {100 * x[(x.index >= '2015-01-01') & (x.index < '2021-01-01')].mean():+.3f}%")
    out += [f"- 判決：**{'✅ 合格' if (okA and okM) else '❌ 唔合格'}**（未扣走債市整體升跌：2021–2023 係債市熊市，做空本身就賺）", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
