"""[IDEAS #11123] #11122 跌勢候選（#1113、#1174）對隨機同方向入場（隨機日子只喺跌勢日抽）。規格以 IDEAS #11123 預先登記為準，只測一次。
用法：python3 research/strategy_search/regime_rand_11123.py → REGIME_RAND_11123.md"""
import datetime as dt
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]; os.environ["WIN"] = "10"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h1_lab3 as L3            # noqa: E402
import h1_lab7 as H7            # noqa: E402
import momo_strict_1157 as M57  # noqa: E402
import momo_strict_1171 as M71  # noqa: E402
import rand_1113 as RB          # noqa: E402
import regime_11122 as RG       # noqa: E402

OUT = os.path.join(HERE, "REGIME_RAND_11123.md"); NDRAW, COST = 300, 0.5
REC74 = []
_orig = M57.trade_m1


def trade_rec(cx, i, sg, risk, tp_r, mb, ex=None):
    x = _orig(cx, i, sg, risk, tp_r, mb, ex)
    if x:
        b = cx.b; fl = cx.floor(b["t"][i]); e = i + 1; last = min(len(b["c"]) - 1, e + mb - 1)
        hor = int(b["t"][min(last + 1, len(b["t"]) - 1)] - b["t"][e]); REC74.append((x[0], sg, x[2], max(risk, fl), hor))
    return x


def collect(sets):
    out = {"#1113": [], "#1174": []}; L3.trade_break = RB.trade_break_rec; M57.trade_m1 = trade_rec
    for d in sets:
        t = np.asarray(d["t"]).astype(np.int64); h, l, c = (np.asarray(d[k], float) for k in "hlc")
        RB.REC.clear(); H7.r1113(d); out["#1113"] += [(q, t, h, l, c) for q in list(RB.REC)]
        REC74.clear(); M71.r1174(d); out["#1174"] += [(q, t, h, l, c) for q in list(REC74)]
    return out


def main():
    sets = RG.sets_2010(); dn = RG.regime(); res = collect(sets); rng = np.random.default_rng(11123)
    downdays = set(dn[dn].index.normalize())
    L = ["# #11123：跌勢候選對隨機同方向入場（隨機日子只喺跌勢日抽）", "",
         f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；跌勢＝入場前日 < 200 日線；2010-01 → 2026-10；每筆隨機 {NDRAW} 次：同方向、同風險距離、同最長持有、同成本 0.5 美元", "",
         "| 規則 | 組 | 跌勢筆數 | 實際每筆 R | 隨機每筆 R | 超額每筆 R | 超額 t | 判 |", "|---|---|---|---|---|---|---|---|"]
    for key, rows in res.items():
        out = []
        for (te, sg, r, risk, hor), t, h, l, c in rows:
            day = pd.Timestamp(te, unit="s").normalize()
            if day < RG.T0 or day >= RG.T1 or day not in downdays:
                continue
            days = pd.to_datetime(t // 86400 * 86400, unit="s"); ok = np.nonzero(days.isin(list(downdays)) & (t < t[-1] - hor) & (t >= RG.T0.timestamp()))[0]
            idx = rng.choice(ok, NDRAW)
            rr = np.mean([RB.rand_trade(t, h, l, c, int(i), sg, risk, hor) for i in idx]); out.append((sg, r, rr))
        D = pd.DataFrame(out, columns=["sg", "act", "rnd"]); D["exc"] = D.act - D.rnd
        for gl, m in (("合計", D.sg != 0), ("做多", D.sg > 0), ("做空", D.sg < 0)):
            x = D[m]; n = len(x); tx = float(x.exc.mean() / x.exc.std(ddof=1) * np.sqrt(n)) if n > 2 else float("nan"); good = n > 2 and x.exc.mean() > 0 and tx >= 2.5
            L.append(f"| {key} | {gl} | {n} | {x.act.mean():+.3f} | {x.rnd.mean():+.3f} | {x.exc.mean():+.3f} | {tx:+.2f} | {'🟢 跌勢有擇時技巧' if good else '冇證據'} |")
        print(key, len(D), flush=True)
    L += ["", "- 判準：合計超額每筆 > 0 而且超額 t ≥ 2.5（預先登記）；只報數字，揀唔揀由使用者決定", ""]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
