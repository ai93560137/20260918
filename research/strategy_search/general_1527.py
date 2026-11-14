"""[IDEAS #1527–#1530] 假設 H6：天覆規則（黃金趨勢簿 5 條日線規則，一字不改）搬去 38 個非黃金市場、2006–2026，有冇一般性、好唔好過標準趨勢策略。
規格同門檻以 IDEAS 預先登記為準（11-14 UTC，跑之前 commit）。用法：python3 research/strategy_search/general_1527.py → research/strategy_search/GENERAL_1527.md"""
import datetime as dt
import multiprocessing as mp
import os
import pickle
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import data_cache as DC      # noqa: E402
import direction_1445 as DR  # noqa: E402
import fund_1464 as F        # noqa: E402
import multi_1422 as MU      # noqa: E402
import persist_1523 as PS    # noqa: E402
import premia_1453 as PM     # noqa: E402

OUT = os.path.join(HERE, "GENERAL_1527.md")
CACHE = "/tmp/general_1527_trades.pkl"
T0, T1 = "2006-01-01", "2026-10-31"
MK = [(c, n, t, k) for c, n, t, k in DR.MK] + [(c, n, t, 0.0002) for c, n, t in PS.FX]
BROKER = {"白銀", "標普 500", "納指 100", "德國 DAX", "英國富時", "恒指", "歐元區 50", "台灣", "巴西", "原油", "比特幣", "EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD", "EURJPY", "GBPJPY"}


def ohlc(tk):
    if tk.startswith("stooq:"):
        d = MU.stooq(tk[6:], "2004-01-01")
    else:
        DR.load(tk); d = DC.get("yahood/x_" + "".join(ch if ch.isalnum() else "_" for ch in tk) + "_d.npz")
    out = []
    for t, o, h, l, c in zip(d["t"], d["o"], d["h"], d["l"], d["c"]):
        day = int(t) // 86400
        if min(o, h, l, c) > 0 and dt.datetime.fromtimestamp(day * 86400, dt.timezone.utc).weekday() < 5 and t >= 1104537600:   # 2005-01-01 起（預熱）
            out.append((day, {"o": float(o), "h": float(max(o, h, l, c)), "l": float(min(o, h, l, c)), "c": float(c)}))
    return out


def work(arg):
    cat, name, tk, cf = arg
    try:
        days = ohlc(tk)
        if len(days) < 800:
            return name, None
        P, fl = F.precompute(days, [r for _, r in F.GOLD], 0.0); tr, _ = F.sim_daily(days, P, fl, list(F.GOLD), 1.0, 0.0); op = {k * 86400: r["o"] for k, r in days}; out = []
        for b, t0, t1, sg, pnl, risk in tr:
            if risk > 0 and t0 in op:
                out.append((b, t0, t1, sg, pnl / risk - cf * op[t0] / risk))
        return name, out
    except Exception as exc:  # noqa: BLE001
        return name, f"ERR {exc}"


def monthly(tr, idx):
    s = pd.Series(0.0, index=idx)
    for _, t0, t1, _, r in tr:
        if pd.Timestamp(T0) <= pd.Timestamp(t0, unit="s") <= pd.Timestamp(T1):
            m = pd.Timestamp(t1, unit="s").to_period("M")
            if m in s.index:
                s[m] += r
    return s


def sh(x):
    return float(x.mean() / x.std() * np.sqrt(12)) if x.std() > 0 else 0.0


def main():
    if os.path.exists(CACHE):
        res = pickle.load(open(CACHE, "rb"))
    else:
        with mp.Pool(4) as pool:
            res = dict(pool.map(work, MK, chunksize=1))
        pickle.dump(res, open(CACHE, "wb"))
    idx = pd.period_range("2006-01", "2026-10", freq="M"); cls = {n: c for c, n, _, _ in MK}; bad = [n for n, v in res.items() if not isinstance(v, list)]
    M = pd.DataFrame({n: monthly(v, idx) for n, v in res.items() if isinstance(v, list)}); S, _ = PS.strat(); S.index = S.index.to_period("M"); S = S.reindex(idx)
    ng = [n for n in M.columns if n != "黃金"]; f = lambda x: f"{x.mean():+.3f}R（t {PM.tstat(x):+.2f}）"  # noqa: E731
    L = ["# #1527–#1530：假設 H6 天覆規則嘅一般性（38 個非黃金市場，2006–2026）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；有結果嘅市場 {M.shape[1]} 個" + (f"；冇數據／出錯：{'、'.join(bad)}" if bad else "") + "；5 條日線規則（tdflip、td、tdsurge、spike、kelt）一字不改；單位 R（每張損益 ÷ 止蝕距離，已扣成本）；只讀研究", ""]
    # ---- 1527
    P = M[ng].mean(axis=1); a, b = PS.halves(P); tot = M[ng].sum(); npos = int((tot > 0).sum()); n = len(ng)
    ok = P.mean() > 0 and PM.tstat(P) >= 2.0 and a.mean() > 0 and b.mean() > 0 and npos >= round(0.6 * n); v27 = "✅ 支持" if ok else ("❌ 證偽" if (P.mean() <= 0 or npos < n / 2) else "未能判斷（方向啱但未過門檻）")
    L += ["## #1527 主測試：非黃金市場等權", "", f"- 每月平均 {f(P)}；前半 {f(a)}、後半 {f(b)}；全期 R 合計為正嘅市場 {npos}／{n}", f"- 參考：黃金自己每月 {f(M['黃金'])}、全期 {M['黃金'].sum():+.1f}R、Sharpe {sh(M['黃金']):.2f}", f"- 判決：**{v27}**", ""]
    # ---- 1528
    d = pd.Series({k: sh(M[k]) - sh(S[k].fillna(0.0)) for k in ng if k in S.columns}); nb = int((d > 0).sum()); v28 = "✅ 支持" if nb >= 25 and d.median() > 0 else ("❌ 證偽" if nb <= 19 else "未能判斷")
    L += ["## #1528 對標準趨勢策略（逐個市場比 Sharpe）", "", f"- 天覆規則 Sharpe 較高嘅市場 {nb}／{len(d)}；Sharpe 差中位數 {d.median():+.2f}、平均 {d.mean():+.2f}；黃金自己：天覆 {sh(M['黃金']):.2f} 對 標準 {sh(S['黃金'].fillna(0.0)):.2f}", f"- 判決：**{v28}**", ""]
    # ---- 1529
    L += ["## #1529 分資產類別同近年", "", "| 類別 | 市場數 | 每月平均（t） | Sharpe | 2021–26 Sharpe |", "|---|---|---|---|---|"]; cp = 0
    for c in ("貴金屬", "股指", "債", "能源＋商品", "外匯", "加密"):
        cols = [k for k in ng if PS.CLS5.get(cls[k], cls[k]) == c]; x = M[cols].mean(axis=1); L.append(f"| {c}{'（唔計黃金）' if c == '貴金屬' else ''} | {len(cols)} | {f(x)} | {sh(x):.2f} | {sh(x[x.index.year >= 2021]):.2f} |")
        if c != "加密":
            cp += int(x.mean() > 0)
    rec = P[P.index.year >= 2021]; ok29 = cp >= 4 and rec.mean() > 0
    L += ["", f"- (a) 為正 {cp}／5 類 → {'✓' if cp >= 4 else '✗'}；(b) 2021–26 每月 {f(rec)} → {'✓' if rec.mean() > 0 else '✗'} → **{'✅ 過' if ok29 else '❌ 未過'}**", ""]
    # ---- 1530
    bk = [k for k in ng if k in BROKER]; Pb = M[bk].mean(axis=1); ba, bb = PS.halves(Pb); ok30 = sh(P) >= 0.5 and sh(a) > 0.3 and sh(b) > 0.3 and sh(rec) > 0.5
    L += ["## #1530 賺唔賺錢", "", "| 組合 | 每月平均 | 年化 Sharpe | 前半／後半 Sharpe | 2021–26 Sharpe |", "|---|---|---|---|---|",
          f"| 38 個非黃金市場等權 | {f(P)} | {sh(P):.2f} | {sh(a):.2f}／{sh(b):.2f} | {sh(rec):.2f} |", f"| 券商有嘅 {len(bk)} 個 | {f(Pb)} | {sh(Pb):.2f} | {sh(ba):.2f}／{sh(bb):.2f} | {sh(Pb[Pb.index.year >= 2021]):.2f} |", "",
          f"- 判決：**{'✅ 合格' if ok30 else '❌ 唔合格'}**", "", "## 逐個市場", "", "| 市場 | 類別 | 張數 | R 合計 | 天覆 Sharpe | 標準趨勢 Sharpe | 2021–26 R 合計 |", "|---|---|---|---|---|---|---|"]
    for k in M.sum().sort_values(ascending=False).index:
        nt = sum(1 for q in res[k] if pd.Timestamp(T0) <= pd.Timestamp(q[1], unit="s") <= pd.Timestamp(T1))
        L.append(f"| {k} | {cls[k]} | {nt} | {M[k].sum():+.1f} | {sh(M[k]):.2f} | {sh(S[k].fillna(0.0)) if k in S.columns else float('nan'):.2f} | {M[k][M.index.year >= 2021].sum():+.1f} |")
    L.append("")
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
