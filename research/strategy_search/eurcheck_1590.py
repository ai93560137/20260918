"""[IDEAS #1590] EURUSD 倫敦 11–13 點走弱：用 Yahoo 現貨每小時同歐元期貨（成交價）核對，排除 Dukascopy 買入價假象。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/eurcheck_1590.py → EURCHECK_1590.md"""
import datetime as dt
import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402

OUT = os.path.join(HERE, "EURCHECK_1590.md")


def yahoo(tk):
    fn = f"/tmp/yh1_{''.join(ch if ch.isalnum() else '_' for ch in tk)}.json"
    if not os.path.exists(fn):
        subprocess.run(["curl", "-s", "-m", "60", "-A", "Mozilla/5.0", "-o", fn, f"https://query1.finance.yahoo.com/v8/finance/chart/{tk}?interval=1h&range=730d"], check=True)
    r = json.load(open(fn))["chart"]["result"][0]; q = r["indicators"]["quote"][0]
    df = pd.DataFrame({"o": q["open"], "c": q["close"]}, index=pd.to_datetime(r["timestamp"], unit="s", utc=True)).dropna(); return df[~df.index.duplicated()]


def window(df):
    """倫敦 11:00 開盤 → 13:00（12 點鐘嗰根收市）嘅對數回報；兩根都要有、而且係整點開始。"""
    loc = df.index.tz_convert("Europe/London"); d = df[(loc.minute == 0)]; loc = d.index.tz_convert("Europe/London"); day = loc.normalize().tz_localize(None)
    a = pd.Series(d.o.values[loc.hour == 11], index=day[loc.hour == 11]); b = pd.Series(d.c.values[loc.hour == 12], index=day[loc.hour == 12]); w = np.log(b / a).dropna()
    return w[(w.index.dayofweek < 5) & (w.abs() < 0.03)]


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x)))


def main():
    bp = lambda x: f"{1e4 * x:+.2f} 點子"  # noqa: E731
    duk = -FX.window("EURUSD", (11, 12)); out = ["# #1590：EURUSD 倫敦 11–13 點做空——另一個數據來源核對", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 每小時（最近約 730 日）；1 點子＝0.01%；只讀研究", "",
                                                 "| 來源 | 期間 | 日數 | 每日平均（t） | Dukascopy 同一批日子 | 同 Dukascopy 相關 |", "|---|---|---|---|---|---|"]
    res = []
    for lab, tk in (("Yahoo 現貨 EURUSD=X", "EURUSD=X"), ("歐元期貨 6E=F（成交價）", "6E=F")):
        w = -window(yahoo(tk)); j = w.index.intersection(duk.index); dj = duk[j]; res.append((w.mean(), ts(w), dj.mean()))
        out.append(f"| {lab} | {w.index[0]:%Y-%m-%d}–{w.index[-1]:%Y-%m-%d} | {len(w)} | {bp(w.mean())}（t {ts(w):+.2f}） | {bp(dj.mean())}（t {ts(dj):+.2f}，{len(j)} 日） | {np.corrcoef(w[j], dj)[0, 1]:.2f} |")
    good = all(m > 0 for m, _, _ in res) and any(t >= 2 for _, t, _ in res) and all(m >= d / 2 for m, _, d in res); bad = any(m <= 0 for m, _, _ in res)
    out += ["", f"- 判決：**{'唔係數據假象' if good else ('有可能係假象' if bad else '未能判斷')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
