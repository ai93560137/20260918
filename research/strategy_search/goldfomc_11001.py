"""[IDEAS #11001] 假設 R2：黃金 pre-FOMC 漂移（公佈前 24 小時）。規格同門檻以 IDEAS 預先登記為準（11-16 UTC），只測一次。
用法：
  python3 research/strategy_search/goldfomc_11001.py --fetch   # 由聯儲局網頁攞定期會議日期 → research/macro_data/fomc_dates.csv
  python3 research/strategy_search/goldfomc_11001.py           # → GOLDFOMC_11001.md
價格：2010–2025 Dukascopy H1（xau/sig/cache/h1_gold_<年>.npz，只讀）；2026 券商 M1（mt5x/XAUUSD_m1_2026p.npz）。"""
import argparse
import datetime as dt
import html
import os
import re
import sys
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import data_cache as DC   # noqa: E402
import fixmin_1700 as FM  # noqa: E402

OUT = os.path.join(HERE, "GOLDFOMC_11001.md")
END = os.environ.get("OBS_END", "2026-10-31")   # 預設＝原報告終點（可重現）；前向影子用環境變數 OBS_END 延長
DATES = os.path.join(HERE, "..", "macro_data", "fomc_dates.csv")
COST = 0.00025
NY = "America/New_York"
ABBR = {m[:3]: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"], 1)}
MON = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August",
                                   "September", "October", "November", "December"], 1)}


def _text(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 research"})
    raw = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw)))


def fetch():
    sys.path.insert(0, os.path.join(HERE, "..", "longfei_rulesim"))
    import fomc_hsi_check as FC  # 現行日曆頁（近幾年）
    cur = FC.fetch_fomc()
    hist = []
    for y in range(2010, 2021):
        t = _text(f"https://www.federalreserve.gov/monetarypolicy/fomchistorical{y}.htm")
        # 標題例如「January 26-27 Meeting - 2010」；臨時會議係「Conference Call」唔會配到
        # 跨月會議寫成「Jan/Feb 31-1」：取第二個月同最後一日
        for m in re.finditer(r"\b([A-Z][a-z]+)\s+(\d{1,2})(?:\s*-\s*(\d{1,2}))?\s+Meeting\s*-\s*(\d{4})", t):
            mon, d1, d2, yy = m.groups()
            mo = MON.get(mon) or ABBR.get(mon[:3])
            if int(yy) == y and mo:
                hist.append(dt.date(y, mo, int(d2 or d1)))
    ds = sorted(set(hist) | {d for d in cur if d.year >= 2010})
    ds = [d for d in ds if dt.date(2010, 1, 1) <= d <= dt.date.fromisoformat(END)]
    pd.DataFrame({"date": [d.isoformat() for d in ds]}).to_csv(DATES, index=False)
    print(f"{len(ds)} 個定期會議公佈日 → {DATES}；每年：", pd.Series([d.year for d in ds]).value_counts().sort_index().to_dict())


def price_series():
    """回傳 (t 秒陣列, 收市價陣列, 每根長度秒)：H1 2010–2025，M1 2026。"""
    h = DC.merge([DC.get(f"h1_gold_{y}.npz") for y in range(2009, 2026)])
    m = DC.get("mt5x/XAUUSD_m1_2026p.npz")
    return (h["t"], h["c"]), (m["t"], m["c"])


def px(H, M, ts_utc):
    """ts 嗰刻嘅價：2026 前用 H1（開始時間 == ts−3600 嗰根收市），2026 起用 M1 px_at。"""
    out = np.full(len(ts_utc), np.nan)
    ht, hc = H; k = np.searchsorted(ht, ts_utc - 3600); ok = (k < len(ht)) & (ht[np.clip(k, 0, len(ht) - 1)] == ts_utc - 3600)
    out[ok] = hc[k[ok]]
    late = ts_utc >= pd.Timestamp("2026-01-01", tz="UTC").timestamp()
    out[late] = FM.px_at(M[0], M[1], ts_utc[late])
    return out


def ts(x):
    x = pd.Series(x).dropna()
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def at(days, hh):
    return np.array([int(pd.Timestamp(d).replace(hour=hh).tz_localize(NY).timestamp()) for d in days])


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    F = pd.to_datetime(pd.read_csv(DATES).date)
    H, M = price_series()
    bd = pd.bdate_range("2010-01-04", END)
    r = pd.Series(px(H, M, at(bd, 14)), index=bd)
    win = (r / r.shift(1) - 1)                     # D−1 14:00 → D 14:00（D 嘅前一個平日）
    win = win[win.abs() < 0.08]
    isF = win.index.isin(F)
    pre, ctl = win[isF].dropna(), win[~isF].dropna()
    welch = (pre.mean() - ctl.mean()) / np.sqrt(pre.var() / len(pre) + ctl.var() / len(ctl))
    a, b = pre[pre.index < "2018-01-01"], pre[pre.index >= "2018-01-01"]
    net = pre - COST; l3, l12 = net[net.index >= "2023-11-01"], net[net.index >= "2025-11-01"]
    c1 = pre.mean() > 0 and ts(pre) >= 2.5; c2 = welch >= 2.0; c3 = a.mean() > 0 and b.mean() > 0 and b.mean() >= 0.5 * a.mean(); c4 = l3.sum() > 0 and l12.sum() > 0
    ok = c1 and c2 and c3 and c4
    # 副報：公佈後 14:00→16:00、翌日 14:00
    p16 = pd.Series(px(H, M, at(bd, 16)), index=bd)
    post2 = (p16 / r - 1)[bd.isin(F)].dropna()
    nxt = (r.shift(-1) / r - 1)[bd.isin(F)].dropna()
    out = ["# #11001：假設 R2 黃金 pre-FOMC 漂移（公佈前 24 小時）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；XAUUSD（2010–2025 Dukascopy H1 買入價；2026 券商 M1）；定期 FOMC 公佈日 {len(F)} 個、有價 {len(pre)} 個；視窗＝D−1 美東 14:00 → D 美東 14:00；只讀研究，只測一次", "",
           "| 組 | 次數 | 平均 | t | 為正 |", "|---|---|---|---|---|",
           f"| 公佈前 24 小時 | {len(pre)} | {pc(pre.mean())} | {ts(pre):+.2f} | {100 * (pre > 0).mean():.0f}% |",
           f"| 其他平日同視窗 | {len(ctl)} | {pc(ctl.mean())} | {ts(ctl):+.2f} | {100 * (ctl > 0).mean():.0f}% |",
           f"| 前半 2010–2017 | {len(a)} | {pc(a.mean())} | {ts(a):+.2f} | |", f"| 後半 2018–2026 | {len(b)} | {pc(b.mean())} | {ts(b):+.2f} | |",
           f"| 扣成本 0.025%：最近 3 年 | {len(l3)} | 合計 {pc(l3.sum())} | {ts(l3):+.2f} | |", f"| 扣成本：最近 12 個月 | {len(l12)} | 合計 {pc(l12.sum())} | | |", "",
           f"- (1) 平均 > 0、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 減對照 Welch t {welch:+.2f}（≥ 2.0）：{'✓' if c2 else '✗'}；(3) 前後半都正、後半 ≥ 前半一半：{'✓' if c3 else '✗'}；(4) 最近 3 年同 12 個月扣成本為正：{'✓' if c4 else '✗'}",
           "- 按年平均（次數）：" + "、".join(f"{y} {pc(g.mean())}（{len(g)}）" for y, g in pre.groupby(pre.index.year)), "",
           "## 副報（唔計判決）", "", f"- 公佈後 14:00→16:00：平均 {pc(post2.mean())}（t {ts(post2):+.2f}，{len(post2)}）", f"- 公佈日 14:00 → 翌日 14:00：平均 {pc(nxt.mean())}（t {ts(nxt):+.2f}）", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--fetch", action="store_true")
    (fetch if ap.parse_args().fetch else main)()
