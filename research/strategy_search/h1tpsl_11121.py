"""[IDEAS #11121] H1 波幅壓縮突破換出場：TP＝a×ATR24、SL＝b×ATR24 網格。規格同門檻以 IDEAS #11121 預先登記為準，只測一次。
用法：python3 research/strategy_search/h1tpsl_11121.py → H1TPSL_11121.md"""
import datetime as dt
import itertools
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]; os.environ["WIN"] = "10"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h1sq_11119 as S      # noqa: E402
import rerun_3y as R        # noqa: E402

OUT = os.path.join(HERE, "H1TPSL_11121.md")
GRID = list(itertools.product((0.5, 1.0, 2.0), (2.0, 4.0, 8.0)))
NDRAW = 300


def exit_r(h, l, c, j0, je, sg, en, tp, sl, risk, cost):
    """由 j0 根起（包括入場根）睇 TP／SL；同根都掂當 SL。"""
    hh, ll = h[j0:je], l[j0:je]
    hs = (ll <= sl) if sg > 0 else (hh >= sl); ht = (hh >= tp) if sg > 0 else (ll <= tp)
    ks = np.argmax(hs) if hs.any() else 10 ** 9; kt = np.argmax(ht) if ht.any() else 10 ** 9
    ex = sl if ks <= kt and ks < 10 ** 9 else (tp if kt < 10 ** 9 else c[je - 1])
    return (sg * (ex - en) - cost) / risk, ex == tp


def entries(b):
    """同 #11119 入場（一次一張用 #11119 原出場決定下一個可入時間，令各格入場一致）。"""
    t, o, h, l, c = b["t"], b["o"], b["h"], b["l"], b["c"]; a = S.atr(b, S.N_ATR); n = len(t); out = []; i = S.LOOK + S.RNG
    qa = pd.Series(a).rolling(S.LOOK).quantile(S.Q).shift(1).values
    while i < n - 1:
        if not (np.isfinite(a[i]) and np.isfinite(qa[i]) and a[i] <= qa[i]):
            i += 1; continue
        hi, lo = h[i - S.RNG + 1:i + 1].max(), l[i - S.RNG + 1:i + 1].min(); e = min(n, i + 1 + S.HOLD); done = None
        for j in range(i + 1, e):
            up, dn = h[j] >= hi, l[j] <= lo
            if up or dn:
                sg = 1 if up else -1; en_ = max(hi, o[j]) if sg > 0 else min(lo, o[j]); out.append((j, sg, en_, a[i])); done = min(n - 1, j + S.HOLD); break
        i = (done + 1) if done is not None else e
    return out


def main():
    rng = np.random.default_rng(11121); rows = {g: [] for g in GRID}
    for d in R._sets():
        b = S.h1(d); t, h, l, c = b["t"], b["h"], b["l"], b["c"]; n = len(t); E = entries(b)
        lo_i = max(np.searchsorted(t, pd.Timestamp("2016-11-01").timestamp()), S.LOOK)
        for j, sg, en_, A in E:
            je = min(n, j + S.HOLD); ridx = rng.integers(lo_i, n - S.HOLD - 1, NDRAW)
            for a_, b_ in GRID:
                risk = b_ * A
                if risk < S.MINR:
                    continue
                tp, sl = en_ + sg * a_ * A, en_ - sg * risk
                r, win = exit_r(h, l, c, j, je, sg, en_, tp, sl, risk, S.COST); r0, _ = exit_r(h, l, c, j, je, sg, en_, tp, sl, risk, 0.0)
                rr = [exit_r(h, l, c, k + 1, min(n, k + 1 + S.HOLD), sg, c[k], c[k] + sg * a_ * A, c[k] - sg * risk, risk, S.COST)[0] for k in ridx]
                rows[(a_, b_)].append((int(t[j]), sg, r, r0, float(np.mean(rr)), win))
        print(len(E), flush=True)
    from scipy.stats import t as T
    L = ["# #11121：H1 波幅壓縮突破——止賺／止蝕組合網格", "",
         f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；入場同 #11119；TP＝a×ATR24、SL＝b×ATR24、24 根到期；主判成本 0.5 美元／張（MT5 實際點差）；0 成本只參考；隨機同方向對照每筆 {NDRAW} 次", "",
         "| TP×ATR | SL×ATR | 10 年筆數 | 勝率 | 每筆 R（0.5 美元） | t | 前半／後半 | 最近 12 個月 ΣR | 最近 3 年 ΣR | 每筆 R（0 成本，參考） | 超額每筆 | 超額 t |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    ver = {}
    for g in GRID:
        D = pd.DataFrame(rows[g], columns=["t", "sg", "act", "act0", "rnd", "win"]).sort_values("t"); D.index = pd.to_datetime(D.t, unit="s"); x = D[D.index >= "2016-11-01"]
        x = x.assign(exc=x.act - x.rnd); mid = x.index[len(x) // 2]; a, b_ = x.act[x.index < mid].mean(), x.act[x.index >= mid].mean()
        l12, l3 = x.act[x.index >= "2025-11-01"].sum(), x.act[x.index >= "2023-11-01"].sum(); t1, t2 = S.tt(x.act), S.tt(x.exc)
        L.append(f"| {g[0]} | {g[1]} | {len(x)} | {100 * x.win.mean():.0f}% | {x.act.mean():+.3f} | {t1:+.2f} | {a:+.3f}／{b_:+.3f} | {l12:+.1f} | {l3:+.1f} | {x.act0.mean():+.3f} | {x.exc.mean():+.3f} | {t2:+.2f} |")
        g1 = x.act.mean() > 0 and t1 >= 2.5 and np.sign(a) == np.sign(b_) and l12 > 0 and l3 > 0 and len(x) >= 300; g2 = x.exc.mean() > 0 and t2 >= 2.5
        ver[g] = (g1, g2, float(T.sf(t1, len(x) - 1)))
    ps = [v[2] for v in ver.values()]; names = list(ver); order = np.argsort(ps); holm = {}; stop = False
    for j, i in enumerate(order):
        holm[names[i]] = (not stop) and ps[i] <= 0.05 / (len(ps) - j); stop = stop or not holm[names[i]]
    L += ["", "## 判決（預先登記，10 年；只報數字，揀唔揀由使用者決定）", ""]
    for g in GRID:
        g1, g2, _ = ver[g]
        L.append(f"- TP {g[0]}×／SL {g[1]}×ATR：規則 8 數字 {'✓' if g1 else '✗'}；隨機對照 {'✓' if g2 else '✗'}；Holm（9 格）{'✓' if holm[g] else '✗'} → **{'🟢 候選' if g1 and g2 and holm[g] else '❌ 唔過'}**")
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
