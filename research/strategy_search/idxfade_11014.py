"""[IDEAS #11014] 假設 R15：股指日內任意網格位第一次觸及、過位 0.16% 後反向（#11013 事後觀察嘅預先登記驗證）。
規格同門檻以 IDEAS 預先登記為準（11-16 23:00 UTC），只測一次。
用法：python3 research/strategy_search/idxfade_11014.py → IDXFADE_11014.md（讀 GCS xau/sig/cache/mt5x，只讀）"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import data_cache as DC  # noqa: E402

OUT = os.path.join(HERE, "IDXFADE_11014.md")
MK = {"NAS100": ("America/New_York", "09:31", "15:30", "15:55"), "GER40": ("Europe/Berlin", "09:01", "17:00", "17:25"),
      "UK100": ("Europe/London", "08:01", "16:00", "16:25")}
EP, SP, WIN, COSTR = 0.0016, 0.0012, 30, 0.00015 / 0.0012
SPLIT = "2024-09-01"


def load(sym):
    parts = [DC.get(f"mt5x/{sym}_m1_{y}.npz") for y in ("2022", "2023", "2024", "2025", "2026p")]
    d = DC.merge(parts)
    idx = pd.to_datetime(d["t"], unit="s", utc=True)
    return pd.DataFrame({"o": d["o"], "h": d["h"], "l": d["l"], "c": d["c"]}, index=idx)


def sim(df, tz, t0, t1, tx):
    loc = df.tz_convert(tz); loc = loc[(loc.index >= pd.Timestamp("2022-08-08", tz=tz)) & (loc.index <= pd.Timestamp("2026-10-31 23:59", tz=tz))]
    day = loc.index.normalize(); hm = loc.index.strftime("%H:%M")
    closes = loc.c.groupby(day).last(); prevc = closes.shift(1)
    out = []
    for d, g in loc.groupby(day):
        P = prevc.get(d)
        if P is None or np.isnan(P):
            continue
        S = 100 * round(0.02 * P / 100)
        if S <= 0:
            continue
        g = g[(g.index.strftime("%H:%M") >= "00:00")]
        h, l, c = g.h.values, g.l.values, g.c.values; m = g.index.strftime("%H:%M").values
        for off in (0.0, S / 2):
            done = set()
            for i in range(1, len(g)):
                if not (t0 <= m[i] <= t1):
                    continue
                up = np.floor((c[i - 1] - off) / S) * S + S + off; dn = np.ceil((c[i - 1] - off) / S) * S - S + off
                for side, lv, hit in ((-1, up, h[i] >= up), (1, dn, l[i] <= dn)):
                    if not hit or (lv, side) in done:
                        continue
                    done.add((lv, side)); e = lv * (1 - side * EP); rp = lv * SP; sl = e - side * rp; tp = e + side * rp; f = None
                    for j in range(i + 1, min(i + 1 + WIN, len(g))):
                        if m[j] >= tx:
                            break
                        if (side < 0 and h[j] >= e) or (side > 0 and l[j] <= e):
                            f = j; break
                    if f is None:
                        continue
                    r = None
                    for j in range(f, len(g)):
                        if (side < 0 and h[j] >= sl) or (side > 0 and l[j] <= sl):
                            r = -1.0; break
                        if (side < 0 and l[j] <= tp) or (side > 0 and h[j] >= tp):
                            r = 1.0; break
                        if m[j] >= tx:
                            r = side * (c[j] - e) / rp; break
                    if r is None:
                        r = side * (c[-1] - e) / rp
                    out.append((d.tz_localize(None), side, r - COSTR))
    return pd.DataFrame(out, columns=["d", "side", "R"]).set_index("d")


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def main():
    f = lambda x: f"{len(x)} 張｜{x.mean():+.3f}R（t {ts(x):+.2f}）｜勝率 {100 * (x > 0).mean():.0f}%｜合計 {x.sum():+.1f}R"  # noqa: E731
    res = {k: sim(load(k), *v) for k, v in MK.items()}
    A = pd.concat(res.values()).sort_index(); R = A.R
    a, b = R[R.index < SPLIT], R[R.index >= SPLIT]; l3, l12 = R[R.index >= "2023-11-01"], R[R.index >= "2025-11-01"]
    c1 = R.mean() >= 0.03 and ts(R) >= 2.5; c2 = sum(v.R.mean() > 0 for v in res.values()) >= 2
    c3 = a.mean() > 0 and b.mean() > 0 and b.mean() >= 0.8 * a.mean(); c4 = l3.sum() > 0 and l12.sum() > 0
    ok = c1 and c2 and c3 and c4
    out = ["# #11014：假設 R15 股指日內任意網格位過位後短線反向（三市場驗證）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；券商 M1（2022-08–2026-10）；網格步距＝前日收市 2%（取整到 100），兩組偏移；入場過位 0.16%、止蝕再過 0.12%（R）、止賺 1R；每張扣 0.125R；只讀研究，只測一次", "",
           "| 組 | 結果（已扣成本） |", "|---|---|"]
    for k, v in res.items():
        out.append(f"| {k} | {f(v.R)} |")
    out += [f"| **合併** | {f(R)} |", f"| 前半（–2024-08） | {f(a)} |", f"| 後半（2024-09 起） | {f(b)} |", f"| 最近 3 年 | {f(l3)} |", f"| 最近 12 個月 | {f(l12)} |", "",
            f"- (1) 合併 ≥ +0.03R、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) ≥ 2 個市場正：{'✓' if c2 else '✗'}；(3) 前後半：{'✓' if c3 else '✗'}；(4) 最近 3 年／12 個月：{'✓' if c4 else '✗'}", "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
