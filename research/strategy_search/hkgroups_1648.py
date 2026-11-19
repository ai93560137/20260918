"""[IDEAS #1648] 假設 H61：內地休市日港股偏升——中資股定係全部股票。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/hkgroups_1648.py → HKGROUPS_1648.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "HKGROUPS_1648.md")
G = {"中資": ["0939", "1398", "3988", "0386", "0857", "0883", "0941", "2318", "2628", "0700", "3968", "1088", "0688", "1109", "2319", "0175"],
     "本地／國際": ["0005", "0011", "1299", "0002", "0003", "0006", "0016", "0001", "0012", "0066", "0388", "0101", "2388"], "澳門博彩": ["0027", "1928", "0880"]}


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def grp(codes):
    R, miss = {}, []
    for c in codes:
        try:
            s = PM.series(c + ".HK")
            if s is None:
                raise ValueError
            r = s.pct_change().dropna(); R[c] = r[(r.index >= "2003-01-01") & (r.index <= "2026-10-31") & (r.abs() < 0.3)]
        except Exception:  # noqa: BLE001
            miss.append(c)
    return pd.DataFrame(R).mean(axis=1).dropna(), miss


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    sh = PM.series("000001.SS"); S, M = {}, []
    for k, codes in G.items():
        S[k], m = grp(codes); M += m
    D = pd.DataFrame(S).dropna(subset=["中資", "本地／國際"]); c = pd.Series(~D.index.isin(sh.index), index=D.index); ro = c.shift(1).fillna(False) & ~c; d = D["中資"] - D["本地／國際"]
    td, tw = ts(d[c]), welch(d[c], d[~c]); ta, tb = ts(D["中資"][c]), ts(D["本地／國際"][c])
    v = "支持「唯一場所」（中資股明顯多）" if (d[c].mean() > 0 and td >= 2.5 and tw >= 2) else ("支持「普遍偏升」（兩組差唔多）" if (ta >= 2 and tb >= 2 and abs(td) < 1.5) else "未能判斷")
    out = ["# #1648：假設 H61 內地休市日港股偏升——中資股定係全部股票", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 個股日線，各組等權；{D.index[0]:%Y-%m}–{D.index[-1]:%Y-%m}；內地休市日 {int(c.sum())} 日" + (f"；攞唔到：{'、'.join(M)}" if M else ""), "",
           "| 組別 | 內地休市日平均（t） | 其他日子 | 差距（Welch t） | 重開第一日（t） |", "|---|---|---|---|---|"]
    for k in G:
        x = D[k].dropna(); cc = c.reindex(x.index); rr = ro.reindex(x.index); out.append(f"| {k} | {pc(x[cc].mean())}（{ts(x[cc]):+.2f}） | {pc(x[~cc].mean())} | {pc(x[cc].mean() - x[~cc].mean())}（{welch(x[cc], x[~cc]):+.2f}） | {pc(x[rr].mean())}（{ts(x[rr]):+.2f}） |")
    out += [f"| 中資 − 本地（同日配對） | {pc(d[c].mean())}（{td:+.2f}） | {pc(d[~c].mean())} | {pc(d[c].mean() - d[~c].mean())}（{tw:+.2f}） | {pc(d[ro].mean())}（{ts(d[ro]):+.2f}） |", "", f"- 判決：**{v}**",
            "- 中資組休市日平均按時期：" + "、".join(f"{lab} {pc(D['中資'][c & (D.index >= a) & (D.index <= b)].mean())}／本地 {pc(D['本地／國際'][c & (D.index >= a) & (D.index <= b)].mean())}" for lab, a, b in (("2003–2014", "2003-01-01", "2014-12-31"), ("2015–2019", "2015-01-01", "2019-12-31"), ("2020–2026", "2020-01-01", "2026-10-31"))), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
