"""[IDEAS #1593–#1594] 假設 H26：股票指數換月效應（月尾最後一日＋下月頭三日），2009 之後樣本外，14 個指數。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/tom_1593.py → TOM_1593.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "TOM_1593.md")
IDX = ["^GSPC", "^NDX", "^GDAXI", "^FTSE", "^FCHI", "^STOXX50E", "^N225", "^AXJO", "^GSPTSE", "^SSMI", "^HSI", "^AEX", "^IBEX", "^KS11"]
COST = 0.0005


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def welch(a, b):
    a, b = a.dropna(), b.dropna(); return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def one(tk):
    """回傳 (日回報, 係咪窗口日, 窗口所屬月份〔以月尾嗰個月計〕)。"""
    r = PM.series(tk).pct_change().dropna(); r = r[r.index <= "2026-10-31"]; m = r.index.to_period("M"); s = pd.Series(m, index=r.index)
    last = s != s.shift(-1); last.iloc[-1] = False; pos = s.groupby(s).cumcount()                       # pos 0,1,2 ＝ 月頭三日
    tom = last | (pos <= 2); key = pd.Series(np.where(last, m, m - 1), index=r.index)
    return r, tom, key


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    D, T, M = {}, {}, {}
    for tk in IDX:
        r, tom, key = one(tk); D[tk] = r; T[tk] = tom; M[tk] = r[tom].groupby(key[tom]).sum()
    R = pd.DataFrame(D); TM = pd.DataFrame(T)
    out = ["# #1593–#1594：假設 H26 股票指數換月效應（月尾最後一日＋下月頭三日）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 指數日線（價格指數）；14 個指數；只讀研究", "",
           "## #1593 驗證", "", "| 指數 | 1990–2008 窗口日 − 其他日 | 2009 之後 窗口日平均 | 其他日平均 | 差距（t） | 最近 10 年差距 |", "|---|---|---|---|---|---|"]
    npos = 0
    for tk in IDX:
        r, t = R[tk].dropna(), TM[tk].reindex(R[tk].dropna().index).astype(bool); o = r[(r.index >= "1990-01-01") & (r.index < "2009-01-01")]; n = r[r.index >= "2009-01-01"]; x = r[r.index >= "2016-11-01"]
        d = n[t[n.index]].mean() - n[~t[n.index]].mean(); npos += d > 0
        out.append(f"| {tk} | " + (pc(o[t[o.index]].mean() - o[~t[o.index]].mean()) if len(o) > 500 else "—") + f" | {pc(n[t[n.index]].mean())} | {pc(n[~t[n.index]].mean())} | {pc(d)}（t {welch(n[t[n.index]], n[~t[n.index]]):+.2f}） | {pc(x[t[x.index]].mean() - x[~t[x.index]].mean())} |")
    # 面板日序列：每日，屬窗口嘅指數平均 同 唔屬窗口嘅指數平均
    def panel(lo, hi="2026-10-31"):
        rr = R[(R.index >= lo) & (R.index <= hi)]; tt = TM.reindex(rr.index).fillna(False).astype(bool); a = rr.where(tt).mean(axis=1).dropna(); b = rr.where(~tt).mean(axis=1).dropna(); return a, b
    a, b = panel("2009-01-01"); a10, b10 = panel("2016-11-01"); ao, bo = panel("1990-01-01", "2008-12-31"); d = a.mean() - b.mean(); d10 = a10.mean() - b10.mean(); tw = welch(a, b)
    ok = d > 0 and tw >= 2.5 and d10 >= d / 2 and npos >= 11; v = "✅ 支持" if ok else ("❌ 證偽" if d <= 0 else "未能判斷")
    out += [f"| **面板（等權）** | {pc(ao.mean() - bo.mean())}（t {welch(ao, bo):+.2f}） | {pc(a.mean())} | {pc(b.mean())} | {pc(d)}（t {tw:+.2f}） | {pc(d10)}（t {welch(a10, b10):+.2f}） |", "", f"- 各自差距為正 {npos}／14；判決：**{v}**", ""]
    MM = pd.DataFrame(M); MM = MM[(MM.index >= "2009-01") & (MM.index <= "2026-09")]; P = MM.mean(axis=1).dropna(); Q = P - COST; Q5 = Q[Q.index >= "2021-11"]
    bh = R[R.index >= "2009-01-01"].mean(axis=1).dropna(); bhm = (1 + bh).groupby(bh.index.to_period("M")).prod() - 1; s_tom = Q.mean() / Q.std() * np.sqrt(12); s_bh = bhm.mean() / bhm.std() * np.sqrt(12)
    ok94 = v.startswith("✅") and Q.mean() > 0 and ts(Q) >= 2 and Q5.mean() > 0 and s_tom > s_bh
    out += ["## #1594 扣成本（面板，每月一次，持有 4 日）", "", "| | 每月平均（t） | 年化 Sharpe | 最近 5 年（t） | 每年合計 |", "|---|---|---|---|---|",
            f"| 未扣成本 | {pc(P.mean())}（t {ts(P):+.2f}） | {P.mean() / P.std() * np.sqrt(12):.2f} | {pc(P[P.index >= '2021-11'].mean())}（t {ts(P[P.index >= '2021-11']):+.2f}） | {100 * 12 * P.mean():+.2f}% |",
            f"| 扣 0.05% | {pc(Q.mean())}（t {ts(Q):+.2f}） | {s_tom:.2f} | {pc(Q5.mean())}（t {ts(Q5):+.2f}） | {100 * 12 * Q.mean():+.2f}% |", f"| 一直持有（對照） | {pc(bhm.mean())} | {s_bh:.2f} | | {100 * 12 * bhm.mean():+.2f}% |", "",
            f"- 判決：**{'✅ 合格' if ok94 else '❌ 唔合格'}**", "- 逐年（面板，扣成本，每月平均 %）：" + "、".join(f"{y} {100 * x.mean():+.2f}" for y, x in Q.groupby(Q.index.year)),
            "- 窗口四日逐日（2009 之後面板）：" + "、".join(f"{lab} {pc(x)}" for lab, x in zip(("月尾日", "第 1 日", "第 2 日", "第 3 日"), [pd.concat([R[tk][(TM[tk].reindex(R[tk].index).fillna(False)) & (one_pos[tk] == k)] for tk in IDX]).sort_index().loc["2009-01-01":].mean() for k in (-1, 0, 1, 2)])), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


one_pos = {}
for _tk in IDX:
    _r = PM.series(_tk).pct_change().dropna(); _m = pd.Series(_r.index.to_period("M"), index=_r.index); _last = _m != _m.shift(-1); _p = _m.groupby(_m).cumcount(); one_pos[_tk] = pd.Series(np.where(_last, -1, _p), index=_r.index).sort_index()

if __name__ == "__main__":
    main()
