"""[IDEAS #11095] 假設 R87：開市成交量特別大（相對成交量 ≥ 2）日子做開市 5 分鐘方向。規格同門檻以 IDEAS 預先登記為準（11-18 00:45 UTC），只測一次。
數據：富途存檔 1 分鐘（本機 LOCAL_DATA_DIR/futu/k1m/m_<年>.csv＝HSImain、e_<年>.csv＝2800；GCS futu/research/k1m，只讀）。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/rvolorb_11095.py → RVOLORB_11095.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import volspike_11094 as VS   # noqa: E402  load()、daily_atr()

OUT = os.path.join(HERE, "RVOLORB_11095.md")
SPLIT, L3, L12 = "2022-07-01", "2023-11-01", "2025-11-01"


def days(m, open_hm, close_hm):
    """每日：開市 K（5 分鐘）同之後到收市嘅 1 分鐘。"""
    tod = m.index.hour * 60 + m.index.minute; o0 = open_hm[0] * 60 + open_hm[1]; c0 = close_hm[0] * 60 + close_hm[1]
    sel = m[(tod >= o0) & (tod <= c0)]; out = {}
    for d, g in sel.groupby(sel.index.date):
        t = g.index.hour * 60 + g.index.minute; orb = g[t < o0 + 5]; rest = g[t >= o0 + 5]
        if len(orb) >= 4 and len(rest) > 30:
            out[d] = (orb, rest)
    return out


def sim(m, open_hm, close_hm, thr, cost_fn):
    D = days(m, open_hm, close_hm); atr = VS.daily_atr(m); keys = sorted(D); vols = [float(D[d][0].volume.sum()) for d in keys]; tr = []
    for i, d in enumerate(keys):
        if i < 14:
            continue
        rv = vols[i] / np.mean(vols[i - 14:i]) if np.mean(vols[i - 14:i]) > 0 else np.nan
        if thr is not None and not (rv >= thr):
            continue
        orb, rest = D[d]; o, c, hi, lo = orb.open.iloc[0], orb.close.iloc[-1], orb.high.max(), orb.low.min(); s = np.sign(c - o); a = atr.get(d, np.nan)
        if s == 0 or not np.isfinite(a) or a <= 0:
            continue
        stop = lo if s > 0 else hi; px = rest.close.iloc[-1]
        hit = (rest.low <= stop) if s > 0 else (rest.high >= stop)
        if hit.any():
            px = stop
        tr.append((pd.Timestamp(d), ((px - c) * s - cost_fn(c)) / a))
    return pd.Series(dict(tr)).sort_index()


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 else float("nan")


def main():
    m = VS.load("m"); e = VS.load("e"); fut = ((9, 15), (16, 29)); etf = ((9, 30), (15, 59))
    X = sim(m, *fut, 2.0, lambda p: 2.0); A, B = X[X.index < SPLIT], X[X.index >= SPLIT]; l3, l12 = X[X.index >= L3], X[X.index >= L12]
    X15 = sim(m, *fut, 1.5, lambda p: 2.0); X3 = sim(m, *fut, 3.0, lambda p: 2.0); XA = sim(m, *fut, None, lambda p: 2.0); XE = sim(e, *etf, 2.0, lambda p: 0.0002 * p)
    c1 = X.mean() > 0 and ts(X) >= 2.5; c2 = A.mean() > 0 and B.mean() > 0 and B.mean() >= 0.8 * A.mean(); c3 = l3.sum() > 0 and l12.sum() > 0
    c4 = XE.mean() > 0; c5 = X15.mean() > 0 and X3.mean() > 0; ok = c1 and c2 and c3 and c4 and c5
    pc = lambda v: f"{v:+.3f}R"  # noqa: E731
    out = ["# #11095：假設 R87 開市成交量特別大日子做開市 5 分鐘方向", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；富途 HSImain 1 分鐘 {m.index[0]:%Y-%m}–{m.index[-1]:%Y-%m}；止蝕開市 K 另一端、日市收市平倉；每筆扣 2 點；R＝點 ÷ 日線 ATR14；只讀研究，只測一次", "",
           "| 組 | 筆數 | 每筆淨 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("**全期（相對成交量 ≥ 2）**", X), ("前半（–2022-06）", A), ("後半（2022-07 起）", B), ("最近 3 年", l3), ("最近 12 個月", l12),
                   ("門檻 1.5", X15), ("門檻 3", X3), ("對照：唔篩選、日日做", XA), ("2800 盈富（≥ 2，扣 0.02%）", XE)):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean()) if len(x) else '—'} | {ts(x):+.2f} | {100 * (x > 0).mean() if len(x) else 0:.0f}% | {x.sum():+.1f}R |")
    out += ["", f"- (1) t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) 2800：{'✓' if c4 else '✗'}；(5) 門檻 1.5／3：{'✓' if c5 else '✗'}",
            "- 按年：" + "、".join(f"{y} {g.sum():+.1f}R（{len(g)}）" for y, g in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
