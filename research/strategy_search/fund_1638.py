"""[IDEAS #1638] 內地休市期間做多港股：交易口徑同基金關。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。樣本內評估（恒指 2000–2026 係發現用過嘅數據）。
用法：python3 research/strategy_search/fund_1638.py → FUND_1638.md（要先跑過 fund_1464.py）"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import fund_1464 as F     # noqa: E402
import fund_1467 as G     # noqa: E402
import fund_1470 as F3    # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "FUND_1638.md")
COST = 0.0012


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def runs(tk="^HSI", lo="2000-01-01"):
    """回傳每段：(最後一個休市日, 段內回報合計, 日數, 重開第一日回報)。"""
    sh = PM.series("000001.SS"); h = PM.series(tk); h = h[(h.index >= lo) & (h.index <= "2026-10-31")]; r = h.pct_change().dropna(); c = pd.Series(~r.index.isin(sh.index), index=r.index); g = (c != c.shift()).cumsum(); out = []
    for _, x in r.groupby(g):
        if c[x.index[0]]:
            k = r.index.get_loc(x.index[-1]); out.append((x.index[-1], float((1 + x).prod() - 1), len(x), float(r.iloc[k + 1]) if k + 1 < len(r) else np.nan))
    return pd.DataFrame(out, columns=["end", "ret", "n", "reopen"]).set_index("end")


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    R = runs(); n = R.ret - COST; third = [n[n.index < "2009-01-01"], n[(n.index >= "2009-01-01") & (n.index < "2018-01-01")], n[n.index >= "2018-01-01"]]; n10 = n[n.index >= "2016-11-01"]
    solo = n.mean() > 0 and ts(n) >= 3 and all(x.mean() > 0 for x in third) and n10.mean() > 0; yrs = (R.index[-1] - R.index[0]).days / 365.25
    L = ["# #1638：內地休市期間做多港股——交易口徑同基金關（樣本內評估）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；恒生指數 2000-01–2026-10；每段＝休市前最後一個香港交易日收市買、最後一個休市日收市賣；每段扣 {100 * COST:.2f}%；只讀研究", "",
         "## 單獨關", "", "| 期間 | 段數 | 每段淨回報（t） | 為正 | 最差一段 |", "|---|---|---|---|---|"]
    for lab, x in (("2000–2026", n), ("2000–2008", third[0]), ("2009–2017", third[1]), ("2018–2026", third[2]), ("最近 10 年", n10)):
        L.append(f"| {lab} | {len(x)} | {pc(x.mean())}（{ts(x):+.2f}） | {100 * (x > 0).mean():.0f}% | {pc(x.min())} |")
    L += ["", f"- 每年約 {len(R) / yrs:.1f} 段、每段平均 {R.n.mean():.1f} 個交易日；每年淨回報合計約 {100 * n.sum() / yrs:+.2f}%（冇槓桿）；單獨關 → **{'✓' if solo else '✗'}**",
          f"- 描述：加埋「重開第一日做空」（要期貨，另扣 0.05%）：每段 {pc((R.ret - R.reopen.fillna(0) - COST - 0.0005).mean())}（t {ts(R.ret - R.reopen.fillna(0) - COST - 0.0005):+.2f}）；重開第一日本身 {pc(R.reopen.mean())}（t {ts(R.reopen):+.2f}）", ""]
    m0, idx, target = G.base(); st = n.groupby(n.index.to_period("M")).sum().reindex(idx).fillna(0.0)
    ok = F3.judge(L, "基金關", st, m0, target, solo, f"每段淨 {pc(n.mean())}（t {ts(n):+.2f}）", pd.Period(f"{F.SPLIT}-01", "M"))
    L += ["- 按年淨回報合計（%）：" + "；".join(f"{y} {100 * v:+.1f}" for y, v in n.groupby(n.index.year).sum().items()), "", f"## 總結：{'✅ 合格（樣本內；只出影子提案，要前向驗證）' if ok else '❌ 唔合格'}", ""]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
