"""[IDEAS #11029] 假設 R30：內地休市日嘅恒指期貨夜盤（17:15→翌日 03:00）有冇同樣偏強。
規格同門檻以 IDEAS 預先登記為準（11-17 09:25 UTC），只測一次。
用法：HSIMAIN_DIR=<期貨快取> python3 research/strategy_search/hkholnight_11029.py → HKHOLNIGHT_11029.md"""
import datetime as dt
import glob
import io
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkclose_1727 as K    # noqa: E402
import hkreopen_1658 as HR  # noqa: E402

OUT = os.path.join(HERE, "HKHOLNIGHT_11029.md")
COST = 0.00015
SPLIT = "2022-11-01"


def load_all():
    K.fetch(); frames = []
    for y in range(2018, 2027):
        parts = sorted(glob.glob(os.path.join(K.CACHE, f"{y}.csv.part*")), key=lambda p: int(p.rsplit("part", 1)[1])) or glob.glob(os.path.join(K.CACHE, f"{y}.csv"))
        txt = "".join(open(p).read() for p in parts)
        lines = [ln for ln in txt.splitlines() if ln.strip() and not ln.startswith("code,")]
        frames.append(pd.read_csv(io.StringIO("\n".join(lines)), names=K.COLS, parse_dates=["time_hkt"]))
    d = pd.concat(frames).drop_duplicates("time_hkt").sort_values("time_hkt")
    return d[(d.time_hkt >= K.START) & (d.time_hkt <= K.END + " 23:59")].set_index("time_hkt").close


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    P = load_all(); hm = P.index.strftime("%H:%M")
    # 夜盤歸入開始嗰個交易日：17:16–23:59 屬當日；00:00–03:00 屬前一曆日
    sess = pd.Series(np.where(hm >= "17:00", P.index.normalize(), np.where(hm <= "03:00", P.index.normalize() - pd.Timedelta(days=1), pd.NaT)), index=P.index)
    N = pd.DataFrame({"p": P, "s": pd.to_datetime(sess)}).dropna()
    night = N.groupby("s").p.agg(["first", "last", "count"]); night = night[night["count"] >= 120]
    rn = (night["last"] / night["first"] - 1).where(lambda x: x.abs() < 0.1).dropna()
    day_px = pd.DataFrame({"d": P.index.normalize(), "hm": hm, "c": P.values})
    W = day_px[day_px.hm.isin(["10:00", "16:00"])].pivot_table(index="d", columns="hm", values="c", aggfunc="last")
    rd = (W["16:00"] / W["10:00"] - 1)
    sh = HR.yahoo_ohlcv("000001.SS"); days = W.index[(W.index.dayofweek < 5) & (W.index <= sh.index.max())]
    hol = pd.Series(~days.isin(sh.index), index=days)
    rn = rn.reindex(days).dropna(); H, O = rn[hol.reindex(rn.index)], rn[~hol.reindex(rn.index)]
    net = H - COST; a, b = net[net.index < SPLIT], net[net.index >= SPLIT]; l3, l12 = net[net.index >= "2023-11-01"], net[net.index >= "2025-11-01"]
    tw = welch(H, O)
    c1 = net.mean() > 0 and K.ts(net) >= 2.5; c2 = tw >= 2.0; c3 = a.mean() > 0 and b.mean() > 0 and b.mean() >= 0.8 * a.mean(); c4 = l3.sum() > 0 and l12.sum() > 0
    ok = c1 and c2 and c3 and c4
    nxt_open = pd.Series(~pd.DatetimeIndex([days[min(i + 1, len(days) - 1)] for i in range(len(days))]).isin(sh.index), index=days)   # 下一個港股交易日內地仲休唔休
    lastn = H[~nxt_open.reindex(H.index)]; midn = H[nxt_open.reindex(H.index)]
    corr = float(pd.concat([rd.reindex(H.index), H], axis=1).dropna().corr().iloc[0, 1])
    out = ["# #11029：假設 R30 內地休市日嘅恒指期貨夜盤（17:15→翌日 03:00）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；富途 HK.HSImain 1 分鐘 K（含夜盤）；{K.START[:7]}–{K.END[:7]}，截到上證數據最後一日；休市晚＝內地休市而香港有日市嗰日嘅當晚夜盤；扣 1.5 點子；只讀研究，只測一次", "",
           "| 組 | 晚數 | 每晚平均 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("休市晚（淨）", net), ("前半（–2022-10）", a), ("後半（2022-11 起）", b), ("最近 3 年", l3), ("最近 12 個月", l12), ("普通晚（未扣成本）", O)):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean())} | {K.ts(x):+.2f} | {100 * (x > 0).mean():.0f}% | {pc(x.sum())} |")
    out += ["", f"- 休市晚減普通晚 Welch t {tw:+.2f}",
            f"- 只報：同日日市 10:00→16:00 同夜盤相關 {corr:+.2f}；休市段最後一晚（翌日內地重開）{pc(lastn.mean())}（{len(lastn)} 晚，t {K.ts(lastn):+.2f}）；其餘休市晚 {pc(midn.mean())}（{len(midn)} 晚，t {K.ts(midn):+.2f}）",
            f"- (1) 淨 > 0、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) Welch ≥ 2.0：{'✓' if c2 else '✗'}；(3) 前後半：{'✓' if c3 else '✗'}；(4) 最近 3 年／12 個月：{'✓' if c4 else '✗'}",
            "- 按年淨合計：" + "、".join(f"{y} {pc(g.sum())}（{len(g)}）" for y, g in net.groupby(net.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
