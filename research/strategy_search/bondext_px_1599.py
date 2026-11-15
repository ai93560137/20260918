"""[IDEAS #1599] 月尾最後 3 個交易日債券偏強——用可買賣價格核對（國債期貨、債券 ETF）。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/bondext_px_1599.py → BONDEXT_PX_1599.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402
import yfix               # noqa: E402

OUT = os.path.join(HERE, "BONDEXT_PX_1599.md")
ROLL = (2, 5, 8, 11)


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def parts(tk):
    px = PM.series(tk); px = yfix.fix(px) if tk.endswith("=F") else px          # 期貨日期修正（見 yfix.py，11-15）
    r = px.pct_change().dropna(); r = r[(r.index <= "2026-10-31") & (r.abs() < 0.08)]; m = pd.Series(r.index.to_period("M"), index=r.index); rk = m.groupby(m).cumcount(ascending=False); inw = rk <= 2
    return r, inw, r[inw].groupby(m[inw]).sum()


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    out = ["# #1599：月尾最後 3 個交易日債券偏強——可買賣價格核對", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線；窗口＝倒數第 4 日收市 → 月尾日收市；只讀研究", "",
           "| 工具 | 月數 | 窗口 3 日回報（t） | 2009 之前 | 2009 之後（t） | 最近 10 年（t） | 窗口日均 − 其他日均（Welch t） |", "|---|---|---|---|---|---|---|"]
    res = {}
    for lab, tk, noroll in (("**ZN=F 10 年期貨，剔除換月月份（主檢驗）**", "ZN=F", True), ("ZN=F 全部月份", "ZN=F", False), ("ZN=F 只計換月月份", "ZN=F", None), ("ZF=F 5 年期貨，剔除換月月份", "ZF=F", True), ("ZB=F 30 年期貨，剔除換月月份", "ZB=F", True),
                            ("IEF（7–10 年 ETF）", "IEF", False), ("TLT（20 年以上 ETF）", "TLT", False), ("IGLT.L（英國國債 ETF，描述）", "IGLT.L", False), ("IBGL.L（歐元區長債 ETF，描述）", "IBGL.L", False)):
        r, inw, w = parts(tk)
        if noroll is True:
            keep = ~w.index.month.isin(ROLL); w = w[keep]; km = ~r.index.month.isin(ROLL); r, inw = r[km], inw[km]
        elif noroll is None:
            w = w[w.index.month.isin(ROLL)]; km = r.index.month.isin(ROLL); r, inw = r[km], inw[km]
        w1, w2, w10 = w[w.index < "2009-01"], w[w.index >= "2009-01"], w[w.index >= "2016-11"]; res[lab] = (w, w2, w10)
        out.append(f"| {lab} | {len(w)} | {pc(w.mean())}（t {ts(w):+.2f}） | " + (pc(w1.mean()) if len(w1) > 10 else "—") + f" | {pc(w2.mean())}（t {ts(w2):+.2f}） | {pc(w10.mean())}（t {ts(w10):+.2f}） | {pc(r[inw].mean() - r[~inw].mean())}（t {welch(r[inw], r[~inw]):+.2f}） |")
    k = list(res); w, w2, w10 = res[k[0]]; ief, tlt = res[k[5]][0], res[k[6]][0]
    ok = w.mean() > 0 and ts(w) >= 2.5 and w2.mean() > 0 and w10.mean() >= w.mean() / 2 and ief.mean() > 0 and ts(ief) >= 2 and tlt.mean() > 0 and ts(tlt) >= 2
    v = "✅ 確認" if ok else ("❌ 否定" if w.mean() <= 0 else "未能判斷"); n = w - 0.0002; n5 = n[n.index >= "2021-11"]; okm = n.mean() > 0 and ts(n) >= 2 and n5.mean() > 0
    r, inw, _ = parts("ZN=F"); bh = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    out += ["", f"- 判決：**{v}**", "", "## 賺錢（ZN=F，剔除換月月份，扣 0.02%／次）", "",
            f"- 每次 {pc(n.mean())}（t {ts(n):+.2f}）；按有做嘅月份年化 Sharpe {n.mean() / n.std() * np.sqrt(12):.2f}；2009 之後 {pc(n[n.index >= '2009-01'].mean())}；最近 5 年 {pc(n5.mean())}（t {ts(n5):+.2f}）；為正月份 {100 * (n > 0).mean():.0f}%",
            f"- 對照：ZN=F 一直持有每月 {pc(bh.mean())}、年化 Sharpe {bh.mean() / bh.std() * np.sqrt(12):.2f}（期貨價格回報，已包含持有收益）", f"- 判決：**{'✅ 合格' if (v.startswith('✅') and okm) else '❌ 唔合格'}**",
            "- 逐年（ZN=F 剔除換月月份，未扣成本，每次平均 %）：" + "、".join(f"{y} {100 * x.mean():+.2f}" for y, x in w.groupby(w.index.year)), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
