"""[IDEAS #1644] 假設 H57：「主導市場放假 → 跟隨市場偏升」用未睇過嘅組合驗證。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/leaderhol_1644.py → LEADERHOL_1644.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "LEADERHOL_1644.md")
A = ["^TWII", "^KS11", "^STI", "^AXJO", "^N225"]
B = ["^N225", "^HSI", "^KS11", "^AXJO", "^TWII", "^STI"]


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def rets(tk):
    r = PM.series(tk).pct_change().dropna(); return r[(r.index >= "2000-01-01") & (r.index <= "2026-10-31") & (r.abs() < 0.2) & (r.index.dayofweek < 5)]


def fam(tks, flag):
    H, N, RO, rows = {}, {}, {}, []
    for tk in tks:
        r = rets(tk); c = flag(r); ro = c.shift(1).fillna(False) & ~c; H[tk] = r[c]; N[tk] = r[~c]; RO[tk] = r[ro]; rows.append((tk, int(c.sum()), r[c].mean(), ts(r[c]), r[c].mean() - r[~c].mean(), r[ro].mean()))
    h = pd.DataFrame(H).mean(axis=1).dropna().sort_index(); n = pd.DataFrame(N).mean(axis=1).dropna().sort_index(); ro = pd.DataFrame(RO).mean(axis=1).dropna().sort_index(); return h, n, ro, rows


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    sh = PM.series("000001.SS"); us = PM.series("^GSPC"); usd = set(us.index)

    def fa(r):
        return pd.Series(~r.index.isin(sh.index), index=r.index)

    def fb(r):
        prev = r.index - pd.Timedelta(days=1); wk = prev.dayofweek < 5; return pd.Series([bool(w and (p not in usd)) for p, w in zip(prev, wk)], index=r.index)
    out = ["# #1644：假設 H57「主導市場放假 → 跟隨市場偏升」用未睇過嘅組合驗證", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 指數日線 2000-01–2026-10；按日期聚類；只讀研究", ""]
    verdict = []
    for lab, tks, fl, need in (("(A) 內地休市 → 台灣、韓國、新加坡、澳洲、日本（同日）", A, fa, 4), ("(B) 美國休市（D 日）→ 亞洲 D+1 日", B, fb, 5)):
        h, n, ro, rows = fam(tks, fl); d = h.mean() - n.mean(); tw = welch(h, n); npos = sum(1 for r_ in rows if r_[4] > 0); ok = d > 0 and tw >= 2 and npos >= need; verdict.append(ok); h13 = h[h.index >= "2013-01-01"]
        out += [f"## {lab}", "", f"- 事件日 {len(h)} 個：平均 {pc(h.mean())}（t {ts(h):+.2f}）；其他日子 {pc(n.mean())}；差距 {pc(d)}（Welch t {tw:+.2f}）；2013 之後事件日 {pc(h13.mean())}（t {ts(h13):+.2f}）；重開／之後第一日 {pc(ro.mean())}（t {ts(ro):+.2f}）", f"- 各自為正 {npos}／{len(rows)} → **{'✅ 支持' if ok else '❌ 唔支持'}**", "",
                "| 指數 | 事件日數 | 事件日平均（t） | 差距 | 之後第一日 |", "|---|---|---|---|---|"] + [f"| {tk} | {k} | {pc(m)}（{t:+.2f}） | {pc(dd)} | {pc(rm)} |" for tk, k, m, t, dd, rm in rows] + [""]
    out += [f"- 總判決：**{'一般規律（兩組都支持）' if all(verdict) else ('部分（只有一組支持）' if any(verdict) else '只係個別現象（兩組都唔支持）')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
