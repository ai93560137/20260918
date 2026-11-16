"""[IDEAS #11013] 假設 R14：整數關口（每 500 點）第一次觸及 → 反向，恒指期貨 1 分鐘（黃金 #1011 跨市場核對）。
規格同門檻以 IDEAS 預先登記為準（11-16 22:45 UTC），只測一次。
用法：HSIMAIN_DIR=<快取> python3 research/strategy_search/hkround_11013.py → HKROUND_11013.md"""
import datetime as dt
import glob
import io
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkclose_1727 as K  # noqa: E402  快取同下載

OUT = os.path.join(HERE, "HKROUND_11013.md")
STEP, ENTRY, STOP, COSTPT, WIN = 500, 40, 30, 4.0, 30
SPLIT = "2022-11-01"


def load_ohlc():
    K.fetch(); frames = []
    for y in range(2018, 2027):
        parts = sorted(glob.glob(os.path.join(K.CACHE, f"{y}.csv.part*")), key=lambda p: int(p.rsplit("part", 1)[1])) or glob.glob(os.path.join(K.CACHE, f"{y}.csv"))
        txt = "".join(open(p).read() for p in parts)
        lines = [ln for ln in txt.splitlines() if ln.strip() and not ln.startswith("code,")]
        frames.append(pd.read_csv(io.StringIO("\n".join(lines)), names=K.COLS, parse_dates=["time_hkt"]))
    d = pd.concat(frames).drop_duplicates("time_hkt").sort_values("time_hkt")
    d = d[(d.time_hkt >= K.START) & (d.time_hkt <= K.END + " 23:59")]
    hm = d.time_hkt.dt.strftime("%H:%M"); d = d[(hm >= "09:16") & (hm <= "16:30")]
    return d.reset_index(drop=True)


def sim_day(g, offset):
    """offset＝0：整數位（…000／…500）；250：安慰劑（…250／…750）。回傳 [(日期, 方向, R)]。"""
    o, h, l, c = g.open.values, g.high.values, g.low.values, g.close.values; hm = g.time_hkt.dt.strftime("%H:%M").values
    done, out = set(), []
    for i in range(1, len(g)):
        if not ("09:31" <= hm[i] <= "15:30"):
            continue
        up = np.floor((c[i - 1] - offset) / STEP) * STEP + STEP + offset      # 上面最近關口
        dn = np.ceil((c[i - 1] - offset) / STEP) * STEP - STEP + offset        # 下面最近關口
        for side, lv, hit in ((-1, up, h[i] >= up), (1, dn, l[i] <= dn)):
            if not hit or (lv, side) in done:
                continue
            done.add((lv, side))
            e = lv - side * ENTRY; sl = e - side * STOP; tp = e + side * STOP; f = None
            for j in range(i + 1, min(i + 1 + WIN, len(g))):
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
                if hm[j] >= "16:25":
                    r = side * (c[j] - e) / STOP; break
            if r is None:
                r = side * (c[-1] - e) / STOP
            out.append((g.time_hkt.iloc[i].normalize(), side, r - COSTPT / STOP))
    return out


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def run(D, offset):
    rows = []
    for _, g in D.groupby(D.time_hkt.dt.normalize()):
        rows += sim_day(g.reset_index(drop=True), offset)
    return pd.DataFrame(rows, columns=["d", "side", "R"]).set_index("d")


def main():
    D = load_ohlc(); T = run(D, 0); Pl = run(D, 250)
    R = T.R; a, b = R[R.index < SPLIT], R[R.index >= SPLIT]; l3, l12 = R[R.index >= "2023-11-01"], R[R.index >= "2025-11-01"]
    lo, sh = R[T.side > 0], R[T.side < 0]
    c1 = R.mean() >= 0.05 and ts(R) >= 2.5; c2 = a.mean() > 0 and b.mean() > 0 and b.mean() >= 0.8 * a.mean()
    c3 = lo.mean() > 0 and sh.mean() > 0; c4 = l3.sum() > 0 and l12.sum() > 0
    ok = c1 and c2 and c3 and c4
    f = lambda x: f"{len(x)} 張｜{x.mean():+.3f}R（t {ts(x):+.2f}）｜勝率 {100 * (x > 0).mean():.0f}%｜合計 {x.sum():+.1f}R"  # noqa: E731
    out = ["# #11013：假設 R14 整數關口第一次觸及 → 反向（恒指期貨，#1011 跨市場核對）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；富途 HK.HSImain 1 分鐘 K 日市 2018-11–2026-10；關口每 {STEP} 點；入場過關口 {ENTRY} 點、止蝕再過 {STOP} 點（R）、止賺 1R、30 分鐘有效；每張扣 {COSTPT:.0f} 點（{COSTPT / STOP:.3f}R）；同根 K 掂兩邊當止蝕；只讀研究，只測一次", "",
           "| 組 | 結果（已扣成本） |", "|---|---|",
           f"| 全部 | {f(R)} |", f"| 前半（–2022-10） | {f(a)} |", f"| 後半（2022-11 起） | {f(b)} |", f"| 做多 | {f(lo)} |", f"| 做空 | {f(sh)} |",
           f"| 最近 3 年 | {f(l3)} |", f"| 最近 12 個月 | {f(l12)} |", f"| 安慰劑 …250／…750（只報） | {f(Pl.R)} |", "",
           f"- (1) 平均 ≥ +0.05R、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半都正、後 ≥ 前 0.8：{'✓' if c2 else '✗'}；(3) 多空都正：{'✓' if c3 else '✗'}；(4) 最近 3 年／12 個月：{'✓' if c4 else '✗'}",
           "- 按年：" + "、".join(f"{y} {g.mean():+.3f}R（{len(g)}）" for y, g in R.groupby(R.index.year)), "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
