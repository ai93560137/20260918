"""日曆資金流影子前向（唔落單）：(1) 歐元中午前做空 EURUSD（倫敦 11:00 → 13:00，#1578／#1626／#1633／#1635）；(2) 內地休市期間做多港股（#1636–#1638）。
登記日 2026-11-15；前向由 2026-11-16 起計。每月月頭同月尾美債一齊跑：python3 research/strategy_search/calflow_shadow.py → CALFLOW_SHADOW.md
數據即時向 Yahoo 攞（EURUSD=X 每小時約 730 日；^HSI、000001.SS 日線）。"""
import datetime as dt
import json
import os
import subprocess

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "CALFLOW_SHADOW.md")
START = pd.Timestamp("2026-11-16")
EUR_COST, HK_COST = 0.00008, 0.0012
TARGET_FIXED = ((1, 1), (5, 1), (12, 25), (12, 26))


def chart(tk, interval, rng):
    txt = subprocess.run(["curl", "-s", "-m", "60", "-A", "Mozilla/5.0", f"https://query1.finance.yahoo.com/v8/finance/chart/{tk}?interval={interval}&range={rng}"], capture_output=True, text=True, check=True).stdout
    r = json.loads(txt)["chart"]["result"][0]; q = r["indicators"]["quote"][0]; return pd.DataFrame({"o": q["open"], "c": q["close"]}, index=pd.to_datetime(r["timestamp"], unit="s", utc=True)).dropna(), r["meta"].get("exchangeTimezoneName", "UTC")


def eur():
    df, _ = chart("EURUSD=X", "1h", "730d"); loc = df.index.tz_convert("Europe/London"); df = df[loc.minute == 0]; loc = df.index.tz_convert("Europe/London"); d = loc.normalize().tz_localize(None)
    a = pd.Series(df.o.values[loc.hour == 11], index=d[loc.hour == 11]); b = pd.Series(df.c.values[loc.hour == 12], index=d[loc.hour == 12]); w = (-np.log(b / a)).dropna(); return w[(w.index.dayofweek < 5) & (w.abs() < 0.03)]


def daily(tk):
    df, tz = chart(tk, "1d", "5y"); d = df.index.tz_convert(tz).normalize().tz_localize(None); s = pd.Series(df.c.values, index=d); return s[~s.index.duplicated()]


def hk_runs():
    h, sh = daily("^HSI"), daily("000001.SS"); r = h.pct_change().dropna(); c = pd.Series(~r.index.isin(sh.index), index=r.index); g = (c != c.shift()).cumsum(); out = []
    for _, x in r.groupby(g):
        if c[x.index[0]] and x.index[-1] != r.index[-1]:            # 最後一段如果未完（今日仲休市）唔計
            k = r.index.get_loc(x.index[-1]); out.append((x.index[0], x.index[-1], len(x), float((1 + x).prod() - 1), float(r.iloc[k + 1])))
    return pd.DataFrame(out, columns=["由", "至", "日數", "回報", "重開第一日"])


def main():
    now = dt.datetime.now(dt.timezone.utc); w = eur(); m = (w - EUR_COST).groupby(w.index.to_period("M")).agg(["sum", "count"]); f = w[w.index >= START]; R = hk_runs(); RF = R[R["由"] >= START]
    L = ["# 日曆資金流：影子前向（唔落單）", "", f"- 更新 {now:%Y-%m-%d %H:%M} UTC；登記日 2026-11-15；前向由 {START:%Y-%m-%d} 起計", "",
         "## (1) 歐元中午前做空 EURUSD（倫敦 11:00 沽、13:00 平；每日扣 0.008%）", "", "- 回測期望：每日約 +1.8 點子（未扣成本）、扣成本約 +1.0；TARGET 假期（歐洲央行冇定盤）唔應該做——呢度照計全部日子，另外標示", "",
         "| 月份 | 日數 | 扣成本合計 | 屬於 |", "|---|---|---|---|"]
    for p, row in m.tail(14).iterrows():
        L.append(f"| {p} | {int(row['count'])} | {100 * row['sum']:+.3f}% | {'**前向**' if p.to_timestamp(how='start') >= START else ('登記前後混合' if p.to_timestamp(how='end') >= START else '登記前（回看）')} |")
    L += ["", (f"- 前向 {len(f)} 日：扣成本平均 {1e4 * (f - EUR_COST).mean():+.2f} 點子／日、合計 {100 * (f - EUR_COST).sum():+.3f}%、為正 {100 * (f > EUR_COST).mean():.0f}%" if len(f) else "- 前向：未有數據（下一個交易日 2026-11-16 開始）"), "",
          "## (2) 內地休市期間做多港股（休市前最後一個香港交易日收市買、最後一個休市日收市賣；每段扣 0.12%）", "", "- 回測期望：每段約 +0.79%（未扣成本）、扣成本 +0.67%；一年約 4–5 段；內地重開第一日平均 −0.31%（唔好揸過去）", "",
          "| 休市期（香港交易日） | 日數 | 恒指回報 | 扣成本 | 內地重開第一日 | 屬於 |", "|---|---|---|---|---|---|"]
    for _, x in R.tail(8).iterrows():
        L.append(f"| {x['由']:%Y-%m-%d} – {x['至']:%Y-%m-%d} | {x['日數']} | {100 * x['回報']:+.2f}% | {100 * (x['回報'] - HK_COST):+.2f}% | {100 * x['重開第一日']:+.2f}% | {'**前向**' if x['由'] >= START else '登記前（回看）'} |")
    L += ["", (f"- 前向 {len(RF)} 段：扣成本合計 {100 * (RF['回報'] - HK_COST).sum():+.2f}%" if len(RF) else "- 前向：未有完成嘅休市期（下一次要等 2027 年內地假期安排公佈；元旦香港都休市，預計最早係 2027 年春節前後）"), ""]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
