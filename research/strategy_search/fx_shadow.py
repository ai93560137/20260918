"""[IDEAS #1742／#1743] 觀察級紙上影子（唔落單）：外匯三因子組合、套息腿（#11044）、外匯價值（#11043）月度前向。
規則同回測原封不動（fx3f_11044.weights／run、fxvalue_11043.strat）；每次跑由 FRED 攞最新匯價同拆息（唔寫入 macro_data，唔改回測檔）。
前向＝2026-11-30 月尾訊號之後嘅月份（2026-12 起）；只計完整月（FRED H.10 匯價大約遲一星期）。
MT5 …69 實際 swap：SWAP 未填（要使用者影 7 個貨幣對規格頁）之前，(b) 欄標「待核」。
用法：python3 research/strategy_search/fx_shadow.py → FX_SHADOW.md（每月月頭排程跑）"""
import datetime as dt
import io
import os
import sys
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fx3f_11044 as F3     # noqa: E402
import fxvalue_11043 as FV  # noqa: E402
import ratechg_11030 as RC  # noqa: E402

OUT = os.path.join(HERE, "FX_SHADOW.md")
FWD = pd.Timestamp("2026-12-31")          # 第一個前向月（11-30 訊號 → 12 月回報）
N_JUDGE = 12
REF = ("2023-11-01", "2026-10-31")         # 回測最近 3 年（對比用）
SWAP = {}                                  # 待使用者截圖：{"EURUSD": (long, short), ...}（點／手／晚）


def fred(sid):
    with urllib.request.urlopen(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", timeout=60) as r:
        d = pd.read_csv(io.StringIO(r.read().decode()), na_values=".")
    s = pd.Series(pd.to_numeric(d.iloc[:, 1], errors="coerce").to_numpy(), index=pd.to_datetime(d.iloc[:, 0])).dropna()
    return s


def complete_cut(last):
    """最後一個完整月嘅月尾：最新觀察日係該月最後一個平日先當完整。"""
    me = last + pd.offsets.MonthEnd(0); lbd = me - pd.offsets.BDay(0) if me.dayofweek < 5 else me - pd.offsets.BDay(1)
    return me if last >= lbd else last - pd.offsets.MonthEnd(1)


def panel():
    raw = {k: fred(v[0]) for k, v in RC.CCY.items()}
    cut = min(complete_cut(s.index.max()) for s in raw.values())
    idx = pd.date_range("1971-01-31", cut, freq="ME")
    V = pd.DataFrame({k: (1.0 / s if RC.CCY[k][1] else s).resample("ME").last().reindex(idx) for k, s in raw.items()})
    rt = {c: fred(f"IR3TIB01{c}M156N").resample("ME").last() for c in ["US"] + [v[2] for v in RC.CCY.values()]}
    us = rt["US"].reindex(idx).ffill(limit=2)
    D = pd.DataFrame({k: rt[v[2]].reindex(idx).ffill(limit=2) for k, v in RC.CCY.items()}).sub(us, axis=0)
    last_rate = {c: f"{s.index.max():%Y-%m}" for c, s in rt.items()}
    return V, D, cut, last_rate


def latest_w(W):
    w = W.dropna(how="all")
    return (w.index[-1], w.iloc[-1]) if len(w) else (None, None)


def fmt_w(w):
    if w is None:
        return "—"
    return "買 " + "、".join(w[w > 0].index) + "；沽 " + "、".join(w[w < 0].index)


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    F3.END = FV.END = "2100-12-31"
    V, D, cut, lr = panel()
    WV = F3.weights(V / V.shift(60) - 1, cheap=True); WM = F3.weights(V.shift(1) / V.shift(12) - 1); WC = F3.weights(D)
    S = {"#1742 三因子組合（#11044）": F3.run([WV, WM, WC], V, D), "#1742 套息腿（#11044）": F3.run([WC], V, D),
         "#1743 價值 5 年反向（#11043）": FV.strat(V, D)}
    out = ["# 觀察級外匯影子：三因子、套息、價值（IDEAS #1742／#1743）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；FRED 匯價完整月到 {cut:%Y-%m}；拆息最後月份：" + "、".join(f"{c} {m}" for c, m in lr.items()),
           f"- 前向由 {FWD:%Y-%m} 起（11-30 月尾訊號）；判：滿 {N_JUDGE} 個月；規則、成本同回測一樣（換手扣 0.03%，息差÷12）；**唔落單；觀察級，無論結果都唔可以直接上真倉**",
           "- (a) 模型息差（同回測）；(b) MT5 …69 實際 swap：" + ("已填" if SWAP else "**待核**（要使用者影 EURUSD、GBPUSD、USDJPY、USDCHF、USDCAD、AUDUSD、NZDUSD 規格頁嘅 swap；NOK、SEK MT5 冇，只紙上）"), "",
           "| 影子 | 前向月數 | 累計 (a) | 月平均 (a) | (b) | 回測最近 3 年月平均 ± 標準誤 | 判 |", "|---|---|---|---|---|---|---|"]
    rows = []
    for name, x in S.items():
        ref = x[(x.index >= REF[0]) & (x.index <= REF[1])]; m, se = ref.mean(), ref.std(ddof=1) / np.sqrt(len(ref))
        f = x[x.index >= FWD]; n = len(f)
        if n < N_JUDGE:
            v = f"未到（{n}／{N_JUDGE}）"
        else:
            f = f.iloc[:N_JUDGE]; v = "前向冇反證（仍係觀察級）" if f.sum() > 0 and f.mean() > 0 and f.mean() >= m - se else "停記"
        out.append(f"| {name} | {n} | {pc(f.sum()) if n else '—'} | {pc(f.mean()) if n else '—'} | {'—' if not SWAP else '見下'} | {pc(m)} ± {pc(se)} | {v} |")
        rows += [(d, name, r) for d, r in f.items()]
    out += ["", "## 而家持倉（最新月尾訊號，下個月持有）", ""]
    for lab, W in (("價值", WV), ("動量", WM), ("套息", WC)):
        t, w = latest_w(W)
        out.append(f"- {lab}（{t:%Y-%m} 尾）：{fmt_w(w)}" if t is not None else f"- {lab}：—")
    if rows:
        out += ["", "## 前向逐月", "", "| 月 | 影子 | (a) 淨回報 |", "|---|---|---|"]
        out += [f"| {d:%Y-%m} | {n} | {pc(r)} |" for d, n, r in sorted(rows)]
    out += ["", "- 已知缺口：歐元區、英國拆息 FRED 只更新到 2026-01，照回測 ffill 兩個月規則會缺，套息排序得 7 隻貨幣（同回測規則一致，唔改）。", ""]
    md = "\n".join(out) + "\n"; print(md); open(OUT, "w", encoding="utf-8").write(md)


if __name__ == "__main__":
    main()
