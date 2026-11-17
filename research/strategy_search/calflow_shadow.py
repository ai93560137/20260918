"""日曆資金流影子前向（唔落單）：(1) 歐元中午前做空 EURUSD（倫敦 11:00 → 13:00，#1578／#1626／#1633／#1635）；(2) 內地休市期間做多港股（#1636–#1638）；
(3) 高息港股除淨前 10 日做多、沽恒指對沖（#1652／#1672）；
(4) 新 NISA：每月第 2 個日本營業日東京 9–10 點做多 USDJPY（#1693；未過門檻，只作觀察）。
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
EUR_COST, HK_COST, DIV_COST = 0.00008, 0.0012, 0.0050
DIV = ["0939", "1398", "3988", "1288", "3328", "0941", "0883", "0857", "0386", "1088", "0728", "0762", "2628", "2318", "3968", "0998", "0002", "0003", "0006", "0016", "0001", "0012", "0066", "0011", "0823",
       "0005", "2388", "0019", "0083", "0017", "0004", "0101", "1038", "1113", "0267", "0836", "0902", "0991", "1171", "1919", "0914", "2328", "1339", "1658", "1988", "6818", "3618", "0144", "0177", "0576", "0548", "0390", "1186", "1800", "0270"]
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
    h, sh = daily("^HSI"), daily("000001.SS"); r = h.pct_change().dropna(); r = r[r.index <= sh.index.max()]   # [11-16] 上證數據最後一日之後唔判「休市」（數據遲到會出假休市段；研究助手 #11018 發現）
    c = pd.Series(~r.index.isin(sh.index), index=r.index); g = (c != c.shift()).cumsum(); out = []
    for _, x in r.groupby(g):
        if c[x.index[0]] and x.index[-1] != r.index[-1]:            # 最後一段如果未完（今日仲休市）唔計
            k = r.index.get_loc(x.index[-1]); out.append((x.index[0], x.index[-1], len(x), float((1 + x).prod() - 1), float(r.iloc[k + 1])))
    return pd.DataFrame(out, columns=["由", "至", "日數", "回報", "重開第一日"])


def div_events():
    """每個事件：除淨前第 11 個交易日收市買、除淨前一日收市賣，沽等值恒指；回傳（買入日、除淨日、代號、超額回報）。"""
    import time
    hsi = daily("^HSI").pct_change(); rows = []
    for code in DIV:
        try:
            txt = subprocess.run(["curl", "-s", "-m", "60", "-A", "Mozilla/5.0", f"https://query1.finance.yahoo.com/v8/finance/chart/{code}.HK?interval=1d&range=2y&events=div"], capture_output=True, text=True, check=True).stdout; time.sleep(0.4)
            r = json.loads(txt)["chart"]["result"][0]; tz = r["meta"].get("exchangeTimezoneName", "Asia/Hong_Kong"); day = lambda t: pd.Timestamp(t, unit="s", tz="UTC").tz_convert(tz).normalize().tz_localize(None)  # noqa: E731
            c = pd.Series(r["indicators"]["quote"][0]["close"], index=[day(t) for t in r["timestamp"]]).dropna(); c = c[~c.index.duplicated()]
        except Exception:  # noqa: BLE001
            continue
        x = (c.pct_change() - hsi.reindex(c.index)).dropna(); idx = x.index
        for v in (r.get("events", {}).get("dividends", {}) or {}).values():
            d = day(v["date"]); k = idx.searchsorted(d)
            if k < len(idx) and idx[k] == d and k >= 11 and float(v["amount"]) / c.iloc[c.index.searchsorted(d) - 1] >= 0.01:
                rows.append((idx[k - 11], d, code, float(x.iloc[k - 10:k].sum())))
    return pd.DataFrame(rows, columns=["買入日", "除淨日", "代號", "超額"]).sort_values("除淨日")


def nisa():
    df, _ = chart("USDJPY=X", "1h", "730d"); t = df.index.tz_convert("Asia/Tokyo"); d = df[(t.hour == 9) & (t.minute == 0)]; w = pd.Series(np.log(d.c / d.o).values, index=d.index.tz_convert("Asia/Tokyo").normalize().tz_localize(None))
    nk = daily("^N225"); bd = nk.index; rank = pd.Series(bd, index=bd).groupby(bd.to_period("M")).cumcount() + 1; return w.reindex(rank[rank == 2].index).dropna()


def main():
    now = dt.datetime.now(dt.timezone.utc); w = eur(); m = (w - EUR_COST).groupby(w.index.to_period("M")).agg(["sum", "count"]); f = w[w.index >= START]; R = hk_runs(); RF = R[R["由"] >= START]
    L = ["# 日曆資金流：影子前向（唔落單）", "", f"- 更新 {now:%Y-%m-%d %H:%M} UTC；登記日 2026-11-15；前向由 {START:%Y-%m-%d} 起計", "",
         "## (1) 歐元中午前做空 EURUSD（倫敦 11:00 沽、13:00 平；每日扣 0.008%）", "", "- **11-17 降級做留底**：照觀察級尺度（`research/OBSERVATION_TIER.md`）最近 12 個月扣成本為負；照記，但唔再當候選、唔會提上真倉。", "- 回測期望：每日約 +1.8 點子（未扣成本）、扣成本約 +1.0；TARGET 假期（歐洲央行冇定盤）唔應該做——呢度照計全部日子，另外標示", "",
         "| 月份 | 日數 | 扣成本合計 | 屬於 |", "|---|---|---|---|"]
    for p, row in m.tail(14).iterrows():
        L.append(f"| {p} | {int(row['count'])} | {100 * row['sum']:+.3f}% | {'**前向**' if p.to_timestamp(how='start') >= START else ('登記前後混合' if p.to_timestamp(how='end') >= START else '登記前（回看）')} |")
    L += ["", (f"- 前向 {len(f)} 日：扣成本平均 {1e4 * (f - EUR_COST).mean():+.2f} 點子／日、合計 {100 * (f - EUR_COST).sum():+.3f}%、為正 {100 * (f > EUR_COST).mean():.0f}%" if len(f) else "- 前向：未有數據（下一個交易日 2026-11-16 開始）"), "",
          "## (2) 內地休市期間做多港股（休市前最後一個香港交易日收市買、最後一個休市日收市賣；每段扣 0.12%）", "", "- 回測期望：每段約 +0.79%（未扣成本）、扣成本 +0.67%；一年約 4–5 段；內地重開第一日平均 −0.31%（唔好揸過去）", "",
          "| 休市期（香港交易日） | 日數 | 恒指回報 | 扣成本 | 內地重開第一日 | 屬於 |", "|---|---|---|---|---|---|"]
    for _, x in R.tail(8).iterrows():
        L.append(f"| {x['由']:%Y-%m-%d} – {x['至']:%Y-%m-%d} | {x['日數']} | {100 * x['回報']:+.2f}% | {100 * (x['回報'] - HK_COST):+.2f}% | {100 * x['重開第一日']:+.2f}% | {'**前向**' if x['由'] >= START else '登記前（回看）'} |")
    L += ["", (f"- 前向 {len(RF)} 段：扣成本合計 {100 * (RF['回報'] - HK_COST).sum():+.2f}%" if len(RF) else "- 前向：未有完成嘅休市期（下一次要等 2027 年內地假期安排公佈；元旦香港都休市，預計最早係 2027 年春節前後）"), ""]
    try:
        E = div_events(); EF = E[E["買入日"] >= START]; g = E.groupby("除淨日")["超額"].agg(["mean", "count"]).tail(10)
        L += ["## (3) 高息港股除淨前 10 日做多、沽恒指對沖（55 隻；每個事件扣 0.50%）", "", "- **11-16 降級做「留底」**：研究助手 #11005 用富途除淨日同另外 54 隻未用過嘅成分股覆核（416 個除淨日）：2015–2020 超額 +0.92%（t 2.21），2021–2026 −0.09%，最近 3 年 −0.50%，扣成本為負——同 #1672「最近 5 年 t 0.67」一致，效應 2023 年起冇咗。呢條腳照記數但唔再當候選。", "- 回測期望（#1652 未睇過嘅 30 隻）：每個事件超額 +1.05%（2017 後 +0.75%），扣成本約 +0.3–0.6%；最近 5 年組合口徑偏弱（#1672：每月 +0.42%，t 0.67）", "",
              "| 除淨日 | 事件數 | 平均超額 | 扣成本 | 屬於 |", "|---|---|---|---|---|"]
        for d, row in g.iterrows():
            fw = bool((E[E["除淨日"] == d]["買入日"] >= START).all()); L.append(f"| {d:%Y-%m-%d} | {int(row['count'])} | {100 * row['mean']:+.2f}% | {100 * (row['mean'] - DIV_COST):+.2f}% | {'**前向**' if fw else '登記前（回看）'} |")
        L += ["", (f"- 前向 {len(EF)} 個事件：扣成本平均 {100 * (EF['超額'] - DIV_COST).mean():+.2f}%、為正 {100 * (EF['超額'] > DIV_COST).mean():.0f}%" if len(EF) else "- 前向：未有完成嘅事件（買入日要喺 2026-11-16 或之後）"), ""]
    except Exception as exc:  # noqa: BLE001
        L += ["## (3) 高息港股除淨前（攞唔到數據）", "", f"- {str(exc)[:120]}", ""]
    try:
        nz = nisa(); nf = nz[nz.index >= START]
        L += ["## (4) 新 NISA：每月第 2 個日本營業日東京 9–10 點做多 USDJPY（觀察用；#1693 未過門檻）", "", "- 回測：2024-01 起 +6.2 點子／次（t 2.94），2026 年轉弱（約 +1）；每年 12 次", "", "| 日期 | 回報（點子） | 屬於 |", "|---|---|---|"]
        for d, v in nz.tail(8).items():
            L.append(f"| {d:%Y-%m-%d} | {1e4 * v:+.1f} | {'**前向**' if d >= START else '登記前（回看）'} |")
        L += ["", (f"- 前向 {len(nf)} 次：平均 {1e4 * nf.mean():+.1f} 點子、為正 {100 * (nf > 0).mean():.0f}%" if len(nf) else "- 前向：未有數據（下一次係 2026 年 12 月第 2 個日本營業日）"), ""]
    except Exception as exc:  # noqa: BLE001
        L += ["## (4) 新 NISA（攞唔到數據）", "", f"- {str(exc)[:120]}", ""]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
