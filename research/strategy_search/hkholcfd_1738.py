"""[IDEAS #1738] #1638 內地休市做多港股：改用 MT5 指數 CFD（HK50）嘅成本敏感度。規格以 IDEAS 預先登記為準（11-17 UTC）。
用法：python3 research/strategy_search/hkholcfd_1738.py → HKHOLCFD_1738.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "HKHOLCFD_1738.md")
MAIN = (0.0004, 0.0002)


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def runs():
    """每段：(出場日, 段內回報, 交易日數, 日曆晚數)；段定義同 fund_1638.runs。"""
    sh = PM.series("000001.SS"); h = PM.series("^HSI"); h = h[(h.index >= "2000-01-01") & (h.index <= "2026-10-31")]; r = h.pct_change().dropna()
    c = pd.Series(~r.index.isin(sh.index), index=r.index); g = (c != c.shift()).cumsum(); out = []
    for _, x in r.groupby(g):
        if c[x.index[0]]:
            k = r.index.get_loc(x.index[0]); entry = r.index[k - 1] if k > 0 else h.index[0]
            out.append((x.index[-1], float((1 + x).prod() - 1), len(x), (x.index[-1] - entry).days))
    return pd.DataFrame(out, columns=["end", "ret", "n", "nights"]).set_index("end")


def row(lab, n):
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    th = [n[n.index < "2009-01-01"], n[(n.index >= "2009-01-01") & (n.index < "2018-01-01")], n[n.index >= "2018-01-01"]]; n10 = n[n.index >= "2016-11-01"]
    return f"| {lab} | {pc(n.mean())}（{ts(n):+.2f}） | {'／'.join(pc(x.mean()) for x in th)} | {pc(n10.mean())}（{ts(n10):+.2f}） | {100 * (n > 0).mean():.0f}% | {pc(n.min())} |", (ts(n) >= 2.5 and all(x.mean() > 0 for x in th))


def main():
    R = runs(); yrs = (R.index[-1] - R.index[0]).days / 365.25
    L = ["# #1738：#1638 內地休市做多港股——改用 MT5 指數 CFD（HK50）嘅成本敏感度", "",
         f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；恒生指數日線 2000-01–2026-10，{len(R)} 段（同 #1638）；每段平均 {R.n.mean():.1f} 個交易日、**{R.nights.mean():.1f} 個日曆晚**（最多 {R.nights.max()} 晚）；每年約 {len(R) / yrs:.1f} 段",
         "- 成本＝來回差價 s＋日曆晚數 × 每晚利息 f；**s、f 係假設，未有券商 HK50 實數**；唔計股息調整（保守）；樣本內", "",
         "| 口徑 | 每段淨（t） | 2000–08／2009–17／2018–26 | 最近 10 年（t） | 為正 | 最差一段 |", "|---|---|---|---|---|---|"]
    a, _ = row("原本：盈富現貨，來回 0.12%（#1638）", R.ret - 0.0012); L.append(a)
    m, ok = row(f"**CFD 主口徑：s {100 * MAIN[0]:.2f}%、f {100 * MAIN[1]:.2f}%／晚**", R.ret - MAIN[0] - MAIN[1] * R.nights); L.append(m)
    L += ["", "## 敏感度（每段淨、t）", "", "| 差價 s ＼ 每晚利息 f | 0.01% | 0.02% | 0.03% |", "|---|---|---|---|"]
    for s in (0.0002, 0.0004, 0.0008):
        cells = []
        for f in (0.0001, 0.0002, 0.0003):
            n = R.ret - s - f * R.nights; cells.append(f"{100 * n.mean():+.3f}%（{ts(n):+.2f}）")
        L.append(f"| {100 * s:.2f}% | " + " | ".join(cells) + " |")
    cm = (MAIN[0] + MAIN[1] * R.nights).mean(); nm = R.ret - MAIN[0] - MAIN[1] * R.nights
    L += ["", f"- 主口徑每段成本平均 {100 * cm:.3f}%（原本 0.120%）；每年淨合計約 {100 * nm.sum() / yrs:+.2f}%（冇槓桿，對名義值）",
          f"- 打和成本：每段毛回報平均 {100 * R.ret.mean():+.3f}%；t 要 ≥ 2.5，每段成本最多約 {100 * max(c for c in np.arange(0, 0.006, 0.00005) if ts(R.ret - c) >= 2.5):.3f}%",
          "", f"## 判：主口徑 {'**照過使用者門檻（t ≥ 2.5、三段都正）**' if ok else '**過唔到 t ≥ 2.5 或者三段唔係全正**'}（只係成本換算；s、f 要用券商實數再核）", ""]
    open(OUT, "w", encoding="utf-8").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
