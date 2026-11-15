"""[IDEAS #1717] 假設 H130：日本散戶「趁低吸納」——美股大跌之後第二個東京早上定盤前做多 USDJPY。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/nisadip_1717.py → NISADIP_1717.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "..", "xau"))
import fixmin_1700 as FM    # noqa: E402
import nisaflow_1710 as NF  # noqa: E402
import premia_1453 as PM    # noqa: E402
import trend_nisafix as NX  # noqa: E402

OUT = os.path.join(HERE, "NISADIP_1717.md"); COST = 0.00008


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    jb = pd.DatetimeIndex(sorted(pd.Timestamp(d) for y in range(2022, 2027) for m in range(1, 13) for d in NX.business_days(y, m))); jb = jb[(jb >= "2022-09-01") & (jb <= "2026-10-31")]
    b2 = {pd.Timestamp(NX.trade_day(y, m)) for y in range(2022, 2027) for m in range(1, 13)}
    t, c = FM.load("USDJPY"); base = np.array([int(pd.Timestamp(d).tz_localize("Asia/Tokyo").timestamp()) for d in jb]); A = pd.Series(FM.px_at(t, c, base + 595 * 60) / FM.px_at(t, c, base + 540 * 60) - 1, index=jb).dropna()
    F = pd.DataFrame({n: NF.flow(fn) for n, fn in NF.FUNDS.items()}).dropna().sum(axis=1); Ft = F.shift(-1)                      # 入帳日 X 嘅申購＝成交日 X−1 → 對返成交日
    sp = PM.series("^GSPC").pct_change().dropna()

    def trade_days(th):
        out = []
        for d in sp.index[sp <= -th]:
            k = jb.searchsorted(d + pd.Timedelta(days=1))         # 東京 D+1 或之後第一個營業日（落單日）
            if k + 1 < len(jb):
                out.append(jb[k + 1])
        return pd.DatetimeIndex(sorted(set(out)))

    out = ["# #1717：假設 H130 日本散戶趁低吸納——美股大跌之後第二個東京早上定盤前 USDJPY", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；USDJPY 券商 M1；東京 9:00→9:55；已剔走每月第 2 個營業日；單位：點子；只讀研究", "",
           "| 標普單日跌幅門檻 | 2024 起（t，次數） | 2022-09–2023（t，次數） | 2024 起其他日子 | 申購額：事件日平均／其他日子中位數（億日圓） | 扣成本 2024 起／最近 12 個月 |", "|---|---|---|---|---|---|"]; res = {}
    for th in (0.01, 0.015, 0.02):
        td = trade_days(th); td = td[~td.isin(b2)]; ev = A[A.index.isin(td)]; new = ev.index >= "2024-01-01"; a, o = ev[new], ev[~new]
        rest = A[(A.index >= "2024-01-01") & ~A.index.isin(td) & ~A.index.isin(b2)]; fe = Ft[Ft.index.isin(a.index)].mean(); fo = Ft[(Ft.index >= "2024-01-01") & ~Ft.index.isin(td) & ~Ft.index.isin(b2)].median()
        net = a - COST; l12 = net[net.index >= "2025-11-01"]; res[th] = (a, o, fe, fo, net, l12)
        out.append(f"| {'**' if th == 0.015 else ''}≥ {100 * th:.1f}%{'（主）**' if th == 0.015 else ''} | {bp(a.mean())}（{ts(a):+.2f}，{len(a)}） | {bp(o.mean())}（{ts(o):+.2f}，{len(o)}） | {bp(rest.mean())} | {fe:,.0f}／{fo:,.0f}（{fe / fo:.1f} 倍） | {bp(net.mean())}／{bp(l12.mean()) if len(l12) else '—'}（{len(l12)} 次） |")
    a, o, fe, fo, net, l12 = res[0.015]; ok = a.mean() > 0 and ts(a) >= 3.0 and fe >= 1.5 * fo and abs(ts(o)) < 2 and net.mean() > 0 and len(l12) and l12.mean() > 0
    out += ["", "- 按年（主門檻）：" + "、".join(f"{y} {bp(g.mean())}（{len(g)}）" for y, g in a.groupby(a.index.year)), f"- 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
