"""[IDEAS #1718] 假設 H131：日經槓桿／雙倍反向 ETF 每日申購贖回（散戶淨押注）→ 翌日日經。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
數據：research/macro_data/toushin_nf_nikkei_{lev_1570,dinv_1357}.csv（日本投資信託協會基金資料庫）；日經用 1321.T（日經 225 ETF）真實開市／收市價（指數開市價唔可靠）。
用法：python3 research/strategy_search/levflow_1718.py → LEVFLOW_1718.md"""
import datetime as dt
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkreopen_1658 as HR   # noqa: E402

OUT = os.path.join(HERE, "LEVFLOW_1718.md"); COST = 0.0002


def fund(fn):
    rows = []
    for ln in open(os.path.join(HERE, "..", "macro_data", fn), "rb").read().decode("cp932", errors="ignore").split("\n")[1:]:
        m = re.match(r"(\d{4})年(\d{2})月(\d{2})日,(\d+),(\d+)", ln)
        if m:
            rows.append((pd.Timestamp(int(m.group(1)), int(m.group(2)), int(m.group(3))), float(m.group(4)), float(m.group(5))))
    d = pd.DataFrame(rows, columns=["d", "nav", "aum"]).set_index("d"); return d.aum - d.aum.shift(1) * d.nav / d.nav.shift(1), d.aum


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    fl, al = fund("toushin_nf_nikkei_lev_1570.csv"); fi, ai = fund("toushin_nf_nikkei_dinv_1357.csv")
    S = ((fl - fi) / (al + ai).shift(1)).dropna(); S = S[(S.index >= "2014-08-01")]; z = S / S.rolling(250).std().shift(1)
    px = HR.yahoo_ohlcv("1321.T"); px = px[(px.o > 0) & (px.c > 0)]; r_cc = px.c.pct_change(); r_oc = px.c / px.o - 1
    D = pd.DataFrame({"z": z, "r0": r_cc, "r5": px.c.pct_change(5), "y_oc": r_oc.shift(-1), "y_cc": r_cc.shift(-1)}).dropna(); D = D[(D.index >= "2015-01-01") & (D.index <= "2026-10-31")]; D = D[D.y_cc.abs() < 0.15]
    h1, h2 = D[D.index < "2021-01-01"], D[D.index >= "2021-01-01"]

    def reg(d, y):
        X = np.column_stack([np.ones(len(d)), d.z, d.r0, d.r5]); b = np.linalg.lstsq(X, d[y].values, rcond=None)[0]; e = d[y].values - X @ b
        XtXi = np.linalg.inv(X.T @ X); V = XtXi @ (X.T * e ** 2) @ X @ XtXi; return b[1], b[1] / np.sqrt(V[1, 1])
    out = ["# #1718：假設 H131 日經槓桿／雙倍反向 ETF 每日淨申購 → 翌日日經", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；訊號 S＝(1570 淨申購 − 1357 淨申購) ÷ 合計淨資產，250 日標準化；日經用 1321.T；只讀研究",
           f"- 訊號同當日回報相關 {D.z.corr(D.r0):+.2f}（負＝逆勢）；樣本 {len(D)} 日", "", "| 目標 | 前半 2015–2020 系數（White t） | 後半 2021–2026 系數（White t） |", "|---|---|---|"]; R = {}
    for y, lab in (("y_oc", "**翌日開市→收市（主）**"), ("y_cc", "翌日收市→收市（只報）")):
        R[y] = (reg(h1, y), reg(h2, y)); out.append(f"| {lab} | {pc(R[y][0][0])}（{R[y][0][1]:+.2f}） | {pc(R[y][1][0])}（{R[y][1][1]:+.2f}） |")
    (b1, t1), (b2, t2) = R["y_oc"]; sg = np.sign(b1); act = h2[h2.z.abs() > 1]; pnl = sg * np.sign(act.z) * act.y_oc - COST; full = pd.Series(0.0, index=h2.index); full[pnl.index] = pnl
    sh = full.mean() / full.std() * np.sqrt(250); l12 = pnl[pnl.index >= "2025-11-01"]; l3 = pnl[pnl.index >= "2023-11-01"]
    ok = abs(t1) >= 2 and np.sign(b2) == sg and abs(t2) >= 2.5 and sh >= 0.7 and l12.sum() > 0 and l3.sum() > 0
    out += ["", f"- 策略（後半，|S| > 1 先做，方向用前半嘅號＝{'順住散戶' if sg > 0 else '同散戶相反'}）：{len(pnl)} 日有倉，每次淨 {pc(pnl.mean())}（t {ts(pnl):+.2f}），年化 Sharpe {sh:.2f}，年化回報 {pc(full.mean() * 250)}",
            f"- 最近 3 年淨合計 {pc(l3.sum())}；最近 12 個月淨合計 {pc(l12.sum())}（{len(l12)} 日）", "- 按年淨合計：" + "、".join(f"{y} {pc(g.sum())}" for y, g in pnl.groupby(pnl.index.year)),
            f"- 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
