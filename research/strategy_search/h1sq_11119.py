"""[IDEAS #11119] H1 波幅壓縮突破（#1113 縮細到 H1）＋隨機同方向對照。規格同門檻以 IDEAS #11119 預先登記為準，只測一次。
用法：python3 research/strategy_search/h1sq_11119.py → H1SQ_11119.md"""
import datetime as dt
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]; os.environ["WIN"] = "10"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rerun_3y as R        # noqa: E402

OUT = os.path.join(HERE, "H1SQ_11119.md")
COST, MINR, N_ATR, LOOK, Q, RNG, HOLD, NDRAW = 0.5, 0.5, 24, 500, 0.2, 24, 24, 300


def h1(d):
    t = np.asarray(d["t"]).astype(np.int64); k = t // 3600; st = np.r_[0, np.nonzero(np.diff(k))[0] + 1]; en = np.r_[st[1:], len(k)]
    o, h, l, c = (np.asarray(d[x], float) for x in "ohlc")
    return {"t": k[st] * 3600, "o": o[st], "h": np.maximum.reduceat(h, st), "l": np.minimum.reduceat(l, st), "c": c[en - 1]}


def atr(b, n):
    pc = np.r_[b["c"][0], b["c"][:-1]]; tr = np.maximum(b["h"] - b["l"], np.maximum(abs(b["h"] - pc), abs(b["l"] - pc)))
    return pd.Series(tr).rolling(n).mean().values


def sim(b):
    t, o, h, l, c = b["t"], b["o"], b["h"], b["l"], b["c"]; a = atr(b, N_ATR); n = len(t); out = []; i = LOOK + RNG
    qa = pd.Series(a).rolling(LOOK).quantile(Q).shift(1).values
    while i < n - 1:
        if not (np.isfinite(a[i]) and np.isfinite(qa[i]) and a[i] <= qa[i]):
            i += 1; continue
        hi, lo = h[i - RNG + 1:i + 1].max(), l[i - RNG + 1:i + 1].min(); mid = (hi + lo) / 2; e = min(n, i + 1 + HOLD); done = None
        for j in range(i + 1, e):
            up, dn = h[j] >= hi, l[j] <= lo
            if not (up or dn):
                continue
            sg = 1 if up else -1; en_ = max(hi, o[j]) if sg > 0 else min(lo, o[j]); risk = (en_ - mid) * sg
            if risk < MINR:
                done = j; break
            je = min(n, j + HOLD); ex = None; xi = je - 1
            for k in range(j, je):
                if (l[k] <= mid) if sg > 0 else (h[k] >= mid):
                    ex = mid; xi = k; break
            if ex is None:
                ex = c[je - 1]
            out.append((int(t[j]), sg, (sg * (ex - en_) - COST) / risk, risk, j)); done = xi; break
        i = (done + 1) if done is not None else e
    return out


def rand_r(b, i, sg, risk):
    t, h, l, c = b["t"], b["h"], b["l"], b["c"]; en_ = c[i]; sl = en_ - sg * risk; je = min(len(t), i + 1 + HOLD)
    hit = np.nonzero(l[i + 1:je] <= sl)[0] if sg > 0 else np.nonzero(h[i + 1:je] >= sl)[0]
    ex = sl if len(hit) else c[je - 1]
    return (sg * (ex - en_) - COST) / risk


def tt(x):
    x = np.asarray(x); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 2 else float("nan")


def main():
    rng = np.random.default_rng(11119); rows = []
    for d in R._sets():
        b = h1(d); tr = sim(b); lo_i = np.searchsorted(b["t"], pd.Timestamp("2016-11-01").timestamp())
        for te, sg, r, risk, j in tr:
            idx = rng.integers(max(lo_i, LOOK), len(b["t"]) - HOLD - 1, NDRAW)
            rows.append((te, sg, r, float(np.mean([rand_r(b, int(k), sg, risk) for k in idx]))))
        print(len(tr), flush=True)
    D = pd.DataFrame(rows, columns=["t", "sg", "act", "rnd"]).sort_values("t"); D.index = pd.to_datetime(D.t, unit="s"); D["exc"] = D.act - D.rnd
    L = ["# #11119：H1 波幅壓縮突破（#1113 縮細到 H1）", "",
         f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；XAUUSD Dukascopy M1（2015–2022）＋MT5 M1（2023+）→ H1；ATR({N_ATR}) ≤ 之前 {LOOK} 根 {int(Q * 100)}% 分位；區間 {RNG} 根；SL 中線；{HOLD} 根到期；成本 0.5 美元；隨機對照每筆 {NDRAW} 次", "",
         "| 窗口 | 組 | 筆數 | 每筆 R | t | 前半／後半 | 最近 12 個月 ΣR | 隨機每筆 | 超額每筆 | 超額 t |", "|---|---|---|---|---|---|---|---|---|---|"]
    verdict = None
    for wl, w0 in (("全期（2015 起）", "2015-01-01"), ("10 年（主判）", "2016-11-01"), ("5 年", "2021-11-01"), ("3 年", "2023-11-01")):
        Dw = D[D.index >= w0]
        for gl, m in (("合計", Dw.sg != 0), ("做多", Dw.sg > 0), ("做空", Dw.sg < 0)):
            x = Dw[m]; mid = x.index[len(x) // 2]; a, b_ = x.act[x.index < mid].mean(), x.act[x.index >= mid].mean(); l12 = x.act[x.index >= "2025-11-01"].sum()
            L.append(f"| {wl} | {gl} | {len(x)} | {x.act.mean():+.3f} | {tt(x.act):+.2f} | {a:+.3f}／{b_:+.3f} | {l12:+.1f} | {x.rnd.mean():+.3f} | {x.exc.mean():+.3f} | {tt(x.exc):+.2f} |")
            if wl.startswith("10") and gl == "合計":
                l3 = x.act[x.index >= "2023-11-01"].sum()
                g1 = x.act.mean() > 0 and tt(x.act) >= 2.5 and np.sign(a) == np.sign(b_) and l12 > 0 and l3 > 0 and len(x) >= 300
                g2 = x.exc.mean() > 0 and tt(x.exc) >= 2.5; verdict = (g1, g2, l3)
    g1, g2, l3 = verdict
    L += ["", f"## 判決（預先登記，10 年）：規則 8 數字門檻 {'✓' if g1 else '✗'}（最近 3 年 ΣR {l3:+.1f}）；隨機對照 {'✓' if g2 else '✗'} → **{'🟢 候選（要紙上前向＋使用者批）' if g1 and g2 else '❌ 唔過'}**", ""]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
