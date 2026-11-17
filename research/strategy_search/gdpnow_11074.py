"""[IDEAS #11074] 假設 R75：GDPNow 兩週內向上修訂 → 下一週美債孳息升。規格同門檻以 IDEAS 預先登記為準（11-17 13:11 UTC），只測一次。
數據：亞特蘭大聯儲 GDPTrackingModelDataAndForecasts.xlsx（只放本機 GDPNOW_XLSX，唔入 repo）；Yahoo ZN=F、^SP500TR；FRED DGS10。
用法：GDPNOW_XLSX=<本機> python3 -I research/strategy_search/gdpnow_11074.py → GDPNOW_11074.md"""
import datetime as dt
import os
import sys

import numpy as np
import openpyxl
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkctrl_1661 as HC  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "GDPNOW_11074.md")
X = os.environ.get("GDPNOW_XLSX", "/tmp/gdpnow.xlsx")
START, END, TC, SPLIT = "2014-06-01", "2026-10-31", 0.0002, "2020-07-01"


def nowcast():
    ws = openpyxl.load_workbook(X, read_only=True, data_only=True)["TrackingArchives"]; rows = list(ws.iter_rows(values_only=True)); h = rows[0]; g = h.index("GDP Nowcast")
    d = pd.DataFrame([(r[0], r[1], r[g]) for r in rows[1:] if r[0] is not None], columns=["d", "q", "n"]); d["n"] = pd.to_numeric(d.n, errors="coerce"); return d.dropna()


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    D = nowcast(); zn = PM.series("ZN=F"); sp = PM.series("^SP500TR")
    y = pd.read_csv(os.path.join(HERE, "..", "macro_data", "fred_DGS10.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); y.index = pd.to_datetime(y.index); rows = []
    for f in pd.date_range(START, END, freq="W-FRI"):
        a = D[D.d <= f]; b = D[D.d <= f - pd.Timedelta(days=10)]
        if not len(a) or not len(b) or a.q.iloc[-1] != b.q.iloc[-1]:
            continue
        N = float(a.n.iloc[-1] - b.n.iloc[-1]); e = f + pd.Timedelta(days=7)
        if e > pd.Timestamp(END):
            continue
        rz = zn.asof(e) / zn.asof(f) - 1; dy = y.asof(e) - y.asof(f); rs = sp.asof(e) / sp.asof(f) - 1
        if np.isfinite(rz):
            rows.append((f, N, rz, dy, rs))
    W = pd.DataFrame(rows, columns=["d", "N", "rz", "dy", "rs"]).set_index("d")
    def sl(df, col):
        b, t = HC.nw(np.column_stack([np.ones(len(df)), df.N.values]), df[col].values, lag=4); return float(b[1]), float(t[1])
    b, t = sl(W, "rz"); ba, ta = sl(W[W.index < SPLIT], "rz"); bb, tb = sl(W[W.index >= SPLIT], "rz"); by, ty = sl(W, "dy"); bs, tS = sl(W, "rs")
    sg = -np.sign(W.N); T = (sg * W.rz - TC)[sg != 0]; tt = float(T.mean() / T.std(ddof=1) * np.sqrt(len(T))); l3 = T[T.index >= "2023-11-01"]
    c1 = b < 0 and t <= -2.5; c2 = T.mean() > 0 and tt >= 2.0; c3 = ba < 0 and bb < 0 and abs(bb) >= 0.8 * abs(ba); c4 = l3.sum() > 0; c5 = by > 0; ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11074：假設 R75 GDPNow 修訂 → 下一週美債", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；N＝GDPNow 10 日修訂（同一季度）；{len(W)} 週（{W.index[0]:%Y-%m}–{W.index[-1]:%Y-%m}）；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（N 每 1 個百分點） | NW t |", "|---|---|---|",
           f"| **ZN 全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2020-06） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2020-07 起） | {pc(bb)} | {tb:+.2f} |",
           f"| DGS10 變動（百分點） | {by:+.4f} | {ty:+.2f} |", f"| 只報：標普 | {pc(bs)} | {tS:+.2f} |", "",
           f"- 交易關：{len(T)} 次，每次淨 {pc(T.mean())}（t {tt:+.2f}）；最近 3 年 {pc(l3.sum())}",
           f"- (1) 斜率 t ≤ −2.5：{'✓' if c1 else '✗'}；(2) 交易關：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近 3 年：{'✓' if c4 else '✗'}；(5) DGS10：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
