"""[IDEAS #11099] #11096 按開倉時段拆分＋「只亞洲時段開倉」版。規格以 IDEAS 預先登記為準（11-18 01:32 UTC），只測一次。
數據：GCS xau/sig/cache/mt5x/NAS100_m1（UTC，只讀）。成本：spread 2.3＋swap 6 點／晚（三倍日星期五）。
用法：python3 research/strategy_search/nq15sess_11099.py → NQ15SESS_11099.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nq15rth_11098 as R8   # noqa: E402  load()、bands()、sim()、rollovers()

OUT = os.path.join(HERE, "NQ15SESS_11099.md")
SPLIT, L3, L12 = "2024-07-01", "2023-11-01", "2025-11-01"


def sess(ts_):
    e = pd.Timestamp(ts_, unit="s", tz="UTC").tz_convert("America/New_York"); m = e.hour * 60 + e.minute
    if m >= 18 * 60 or m < 3 * 60:
        return "亞洲（美東 18:00–02:59）"
    if m < 9 * 60 + 30:
        return "歐洲（03:00–09:29）"
    if m < 16 * 60:
        return "美股（09:30–15:59）"
    return "收市後（16:00–17:59）"


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 else float("nan")


def main():
    t, o, h, l, c = R8.load(); U, D = R8.bands(t, h, l); F = R8.sim(t, o, h, l, c, U, D, False)
    F["net"] = F.g - 2.3 - R8.rollovers(F, 4); F["s"] = [sess(x) for x in F.et]; F.index = pd.to_datetime(F.xt, unit="s")
    out = ["# #11099：NQ 15 分鐘 K=8 只做多——按開倉時段拆分", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；券商 MT5 NAS100 1 分鐘（UTC）{F.index[0]:%Y-%m}–{F.index[-1]:%Y-%m}；全時段規則、平倉照通道；每筆扣 spread 2.3 點＋swap 6 點／晚（三倍日星期五）；只讀研究，只測一次", "",
           "| 開倉時段 | 筆數 | 毛利每筆 | 淨每筆 | t（淨） | 為正 | 淨合計 | 平均持倉（小時） |", "|---|---|---|---|---|---|---|---|"]
    for k in ("亞洲（美東 18:00–02:59）", "歐洲（03:00–09:29）", "美股（09:30–15:59）", "收市後（16:00–17:59）"):
        g = F[F.s == k]
        out.append(f"| {k} | {len(g)} | {g.g.mean():+.2f} | {g.net.mean():+.2f} | {ts(g.net):+.2f} | {100 * (g.net > 0).mean():.0f}% | {g.net.sum():+,.0f} | {((g.xt - g.et) / 3600).mean():.1f} |")
    A = F[F.s.str.startswith("亞洲")].net; a1, a2 = A[A.index < SPLIT], A[A.index >= SPLIT]; l3, l12 = A[A.index >= L3], A[A.index >= L12]
    ok = A.mean() > 0 and ts(A) >= 2.5 and l3.sum() > 0 and l12.sum() > 0 and a1.mean() > 0 and a2.mean() > 0
    out += ["", "**只亞洲開倉做策略**：", "", "| 組 | 筆數 | 淨每筆 | t | 合計 |", "|---|---|---|---|---|"]
    for lab, x in (("全期", A), ("前半（–2024-06）", a1), ("後半（2024-07 起）", a2), ("最近 3 年", l3), ("最近 12 個月", l12)):
        out.append(f"| {lab} | {len(x)} | {x.mean():+.2f} 點 | {ts(x):+.2f} | {x.sum():+,.0f} 點 |")
    out += ["", "- 按年（亞洲，淨）：" + "、".join(f"{y} {g.sum():+,.0f}（{len(g)}）" for y, g in A.groupby(A.index.year)), "",
            f"## 判決（只亞洲開倉）：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
