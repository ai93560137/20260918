"""[IDEAS #11109] 近 3 年候選對隨機入場。規格同判準以 IDEAS #11109 預先登記為準（11-18 18:49 UTC），只測一次。
單位：每筆＝(出場價 − 入場價) × 方向 ÷ 入場前一日 D1 ATR14 − 0.5 美元 ÷ ATR；實際同隨機同一公式。
用法：python3 research/strategy_search/rerun_rand.py → RERUN_RAND.md"""
import datetime as dt
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import asia_sweep as A   # noqa: E402

OUT = os.path.join(HERE, "RERUN_RAND.md")
W0, W1 = pd.Timestamp("2023-11-01").timestamp(), pd.Timestamp("2026-11-01").timestamp()
NDRAW, COST = 300, 0.5


def trades():
    """回傳 {IDEAS: (名, [(入場 ts, 出場 ts 或 None, 方向)], 交易日持倉或 None)}。"""
    out = {}
    d = A.load("mt5", "2023-01-01", "2026-10-30")
    import pullback_1192 as P
    import tsmom_1213 as T
    for M, k, n, hd in ((P, "#1192", "D1 兩日回調後恢復", 10), (T, "#1214", "12 個月時間序列動量", 21), (T, "#1215", "SMA20／SMA100 每週再平衡", 5)):
        fn = [x for e in M.RULES if e[0] == k for x in e if callable(x)][0]
        out[k] = (n, [(int(q[0]), None, int(q[1])) for q in fn(d)], hd)
    import h4wide_1402 as H
    H.NRAND = 0; idea = 1402
    for kind in H.I.KINDS:
        for x in range(len(H.EXITS)):
            if idea == 1410:
                _, _, tr, _ = H.work((kind, x)); out["#1410"] = (f"H4 {kind} {H.EXITS[x][1]}", [(int(q[0]), int(q[1]), int(q[2])) for q in tr], None)
            idea += 1
    import intraday_1323 as I
    I.NRAND = 0; idea = 1323; want = {1325, 1328, 1343}
    for tf in I.TFS:
        res, _ = I.work(tf)
        for x in res:
            if idea in want:
                out[f"#{idea}"] = (f"{tf[0]} {x.get('kind', '')}", [(int(q[0]), int(q[1]), int(q[2])) for q in x["trades"]], None)
            idea += 1
    import entry_1362 as E
    E.NRAND = 0
    for k in range(len(E.RULES)):
        idea, cat, name, tr, _, _ = E.work(k)
        if idea in (1366, 1367, 1378, 1380):
            out[f"#{idea}"] = (f"{cat} {name}", [(int(q[0]), int(q[1]), int(q[2])) for q in tr], None)
    import dayfilter_1382 as DF
    E1 = DF.E1; E1.NRAND = 0; E1.RULES = DF.RULES
    for k in range(len(DF.RULES)):
        idea, cat, name, tr, _, _ = E1.work(k)
        if idea in (1390, 1392):
            out[f"#{idea}"] = (f"{cat} {name}", [(int(q[0]), int(q[1]), int(q[2])) for q in tr], None)
    return out


def main():
    d = A.load("mt5", "2023-01-01", "2026-10-30"); t = np.asarray(d["t"]).astype(np.int64); c = np.asarray(d["c"], float); h = np.asarray(d["h"], float); l = np.asarray(d["l"], float)
    k = np.argsort(t); t, c, h, l = t[k], c[k], h[k], l[k]
    day = t // 86400; ud, idx = np.unique(day, return_index=True); en = np.r_[idx[1:], len(t)]
    D = pd.DataFrame({"h": [h[a:b].max() for a, b in zip(idx, en)], "l": [l[a:b].min() for a, b in zip(idx, en)], "c": [c[b - 1] for b in en]}, index=ud)
    atr = pd.concat([D.h - D.l, (D.h - D.c.shift(1)).abs(), (D.l - D.c.shift(1)).abs()], axis=1).max(axis=1).rolling(14).mean().shift(1)
    days = np.asarray(ud)
    px = lambda ts: c[np.clip(np.searchsorted(t, ts, side="right") - 1, 0, len(c) - 1)]  # noqa: E731
    at = lambda ts: atr.reindex(np.asarray(ts) // 86400).values  # noqa: E731
    pool = t[(t >= W0) & (t < W1)]; rng = np.random.default_rng(11109); rows = []
    for iid, (name, tr, hd) in trades().items():
        tr = [q for q in tr if W0 <= q[0] < W1]
        if hd is not None:      # 冇出場時間：用規則持倉期（交易日）
            tr2 = []
            for e, _, s in tr:
                j = np.searchsorted(days, e // 86400)
                if j + hd < len(days):
                    tr2.append((e, int(days[j + hd]) * 86400 + 86399, s))
            tr = tr2
        tr = [q for q in tr if q[1] is not None and q[1] <= t[-1]]
        if len(tr) < 10:
            rows.append((iid, name, len(tr), None)); continue
        e = np.array([q[0] for q in tr]); x = np.array([q[1] for q in tr]); s = np.array([q[2] for q in tr]); hold = x - e
        a = at(e); ok = np.isfinite(a) & (a > 0); e, x, s, hold, a = e[ok], x[ok], s[ok], hold[ok], a[ok]
        act = ((px(x) - px(e)) * s - COST) / a
        R = np.empty((NDRAW, len(e)))
        for k_ in range(NDRAW):
            re = rng.choice(pool[pool < W1 - 0], size=len(e)); re = np.minimum(re, W1 - hold - 60).astype(np.int64); ra = at(re); ra = np.where(np.isfinite(ra) & (ra > 0), ra, a)
            R[k_] = ((px(re + hold) - px(re)) * s - COST) / ra
        rmean = R.mean(axis=0); exc = act - rmean
        pct = float((R.mean(axis=1) < act.mean()).mean() * 100)
        tx = float(exc.mean() / exc.std(ddof=1) * np.sqrt(len(exc))) if exc.std() > 0 else 0.0
        rows.append((iid, name, len(e), dict(act=float(act.mean()), rnd=float(R.mean()), pct=pct, exc=float(exc.mean()), tx=tx, long=float((s > 0).mean()))))
    out = ["# #11109：近 3 年候選對隨機入場", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；窗口 2023-11–2026-10；券商 MT5 XAUUSD 1 分鐘；每筆＝價格變動 × 方向 ÷ D1 ATR14 − 0.5 美元 ÷ ATR（實際同隨機同一公式）；隨機＝同方向、同持倉時間、窗口內隨機入場，重抽 {NDRAW} 次", "",
           "| IDEAS | 規則 | 筆數 | 做多比例 | 實際每筆 | 隨機每筆 | 跑贏隨機百分位 | 超額每筆 | 超額 t | 判 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for iid, name, n, r in rows:
        if r is None:
            out.append(f"| {iid} | {name} | {n} | — | — | — | — | — | — | 未能對照（筆數唔夠） |"); continue
        v = "🟢 有入場技巧" if r["exc"] > 0 and r["tx"] >= 2.5 else "主要係方向／升市"
        out.append(f"| {iid} | {name[:40]} | {n} | {100 * r['long']:.0f}% | {r['act']:+.3f} | {r['rnd']:+.3f} | {r['pct']:.0f} | {r['exc']:+.3f} | {r['tx']:+.2f} | {v} |")
    out += ["", "- 日線框架 #1312、#1313、#1314：原引擎只回傳入場時間同 R，冇出場時間 → 未能對照（要天覆陣框架引擎補出場時間先做得）。", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
