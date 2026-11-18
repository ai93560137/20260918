"""[IDEAS #1740] 觀察級紙上影子（唔落單）：NAS100 15 分鐘 K=8 只做多通道突破（研究助手 #11096）。規格以 IDEAS #1740 預先登記為準。
規則照 nq15k8_11096.sim（觸價）：每根 15 分鐘 K（UTC 對齊）用前 8 根最高／最低做通道；冇倉時觸及通道頂 → max(開市, 通道頂) 買；有倉時觸及通道底 → min(開市, 通道底) 平；只做多。
數據替代：Yahoo 公開 NQ=F 15 分鐘 K（最近 60 日）；用 15 分鐘 K 近似 1 分鐘。每次跑將 START 之後已平嘅交易寫入 NQ15K8_LEDGER.json（舊入賬唔改），未平嗰張只報浮動。
用法：python3 research/strategy_search/nq15k8_shadow.py → NQ15K8_SHADOW.md"""
import datetime as dt
import json
import os
import subprocess

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "NQ15K8_SHADOW.md")
LEDGER = os.path.join(HERE, "NQ15K8_LEDGER.json")
START = pd.Timestamp("2026-11-18", tz="UTC")
K, TF, BASE_COST = 8, 900, 1.5        # 判準用 max(1.5 點, 實際差價＋過夜息)
# [11-18 使用者截圖，…69 NAS100 Cash] 1 手每點 US$1；swap long −5.9907 US$／手／晚 ≈ 6.0 點／晚；差價：亞洲時段 2.30 點（美股時段未有，暫用同一個）
SPREAD = {"asia": 2.30, "europe": 2.30, "us": 2.30}
SWAP_PTS, TRIPLE_WD = 5.9907, 4   # 三倍日按券商慣例未核（HK50 係星期五），暫用星期五（weekday 4）
ROLL_UTC_H = 22                   # 冬令伺服器 00:00＝UTC 22:00


def bars():
    url = "https://query1.finance.yahoo.com/v8/finance/chart/NQ=F?interval=15m&range=60d"
    r = json.loads(subprocess.run(["curl", "-s", "-m", "60", "-A", "Mozilla/5.0", url], capture_output=True, text=True, check=True).stdout)["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    df = pd.DataFrame({"o": q["open"], "h": q["high"], "l": q["low"], "c": q["close"]}, index=pd.to_datetime(r["timestamp"], unit="s", utc=True)).dropna()
    df = df[(df.index.minute % 15 == 0) & (df.index.second == 0)]               # 只要完整 15 分鐘 K（最後一根未收嘅 Yahoo 會俾非對齊時間）
    return df[~df.index.duplicated()]


def sim(df):
    """→ (已平 [(入場 ts, 入場價, 出場 ts, 出場價)], 未平 (入場 ts, 入場價) 或 None)。"""
    up = df.h.rolling(K).max().shift(1).values; dn = df.l.rolling(K).min().shift(1).values
    o, h, l = df.o.values, df.h.values, df.l.values; ts_ = df.index
    pos, ent, et, out = 0, 0.0, None, []
    for i in range(len(df)):
        if not (np.isfinite(up[i]) and np.isfinite(dn[i])):
            continue
        hu = h[i] >= up[i] and pos == 0; hd = l[i] <= dn[i] and pos == 1
        if hu and hd:
            if abs(o[i] - up[i]) <= abs(o[i] - dn[i]):
                hd = False
            else:
                hu = False
        if hu:
            pos, ent, et = 1, float(max(o[i], up[i])), ts_[i]
        elif hd:
            out.append((et, ent, ts_[i], float(min(o[i], dn[i])))); pos = 0
    return out, ((et, ent) if pos else None)


def session(ts):
    m = ts.hour * 60 + ts.minute
    return "asia" if m < 7 * 60 else "europe" if m < 13 * 60 + 30 else "us" if m < 21 * 60 else "asia"


def rolls(et, xt):
    """持倉跨過幾多次伺服器換日（UTC 22:00），星期五嗰次計三晚。"""
    n, d = 0, (et - pd.Timedelta(hours=ROLL_UTC_H)).normalize() + pd.Timedelta(hours=ROLL_UTC_H)
    while True:
        d += pd.Timedelta(days=1)
        if d > xt:
            return n
        if d > et and d.weekday() < 5:
            n += 3 if d.weekday() == TRIPLE_WD else 1


def main():
    df = bars(); done, opn = sim(df)
    led = json.load(open(LEDGER)) if os.path.exists(LEDGER) else []
    seen = {r["entry_utc"] for r in led}
    for et, ep, xt, xp in done:
        if et >= START and et.strftime("%Y-%m-%d %H:%M") not in seen:
            led.append({"entry_utc": et.strftime("%Y-%m-%d %H:%M"), "entry": round(ep, 2), "exit_utc": xt.strftime("%Y-%m-%d %H:%M"), "exit": round(xp, 2),
                        "gross_pts": round(xp - ep, 2), "nights": (xt.normalize() - et.normalize()).days, "session": session(et), "swap_nights": rolls(et, xt)})
    led.sort(key=lambda r: r["entry_utc"]); json.dump(led, open(LEDGER, "w"), ensure_ascii=False, indent=1)
    for r in led:                                                     # 舊入賬補欄位（唔改價）
        r.setdefault("session", session(pd.Timestamp(r["entry_utc"], tz="UTC"))); r.setdefault("swap_nights", rolls(pd.Timestamp(r["entry_utc"], tz="UTC"), pd.Timestamp(r["exit_utc"], tz="UTC")))
    json.dump(led, open(LEDGER, "w"), ensure_ascii=False, indent=1)
    g = np.array([r["gross_pts"] for r in led], float); n = len(g)
    real = np.array([SPREAD[r["session"]] + SWAP_PTS * r["swap_nights"] for r in led], float)
    net = g - np.maximum(BASE_COST, real) if n else g
    s = c = 0
    for v in net:
        c = c + 1 if v < 0 else 0; s = max(s, c)
    L = ["# 觀察級紙上影子：NAS100 15 分鐘 K=8 只做多（IDEAS #1740／研究助手 #11096）", "",
         "- **11-18 擱置**：研究助手 #11098 用 MT5 實際成本重算冇優勢（全時段 t 0.8–1.6；美股時段唔過夜 t 0.68）。照記留底，唔再每日報；搵到來回 ≤ 1 點、冇 swap 嘅渠道先重開。",
         f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；前向由 {START.date()} 起；數據 Yahoo NQ=F 15 分鐘 K 到 {df.index[-1]:%Y-%m-%d %H:%M} UTC（**期貨替代券商 NAS100 CFD；15 分鐘近似 1 分鐘**）；**唔落單**",
         f"- 判準（預先登記）：滿 50 筆、扣 max({BASE_COST} 點, 實際差價＋過夜息) 後每筆平均 > 0、最長連蝕 ≤ 25 → 報總指揮；轉真倉要使用者親口批。",
         f"- 成本（11-18 使用者截圖）：差價 {SPREAD['asia']} 點（亞洲時段實數；歐洲、美股時段未有，暫用同一個）；好倉隔夜 {SWAP_PTS:.1f} 點／晚（星期五計三晚，三倍日未核）。", "",
         f"## 已平：{n}／50 筆" + (f"；毛 {g.sum():+.1f} 點、扣成本後每筆 {net.mean():+.2f} 點（合計 {net.sum():+.1f}；只扣 {BASE_COST} 點係 {(g - BASE_COST).mean():+.2f}）、勝率 {100 * (net > 0).mean():.0f}%、最長連蝕 {s}、過夜筆數 {sum(r['swap_nights'] > 0 for r in led)}" if n else "；未有交易"),
         "- 按開倉時段：" + ("、".join(f"{k} {sum(1 for r in led if r['session'] == k)} 筆 每筆淨 {np.mean([x for x, r in zip(net, led) if r['session'] == k]):+.2f}" for k in ("asia", "europe", "us") if any(r["session"] == k for r in led)) if n else "—"),
         "", "- 未平：" + (f"{opn[0]:%m-%d %H:%M} UTC 買 {opn[1]:.2f}，而家 {df.c.iloc[-1]:.2f}，浮動 {df.c.iloc[-1] - opn[1]:+.1f} 點（未扣成本）" if opn and opn[0] >= START else "冇"), ""]
    if led:
        L += ["| 入場 UTC | 時段 | 入場價 | 出場 UTC | 出場價 | 毛點數 | swap 晚數 |", "|---|---|---|---|---|---|---|"]
        L += [f"| {r['entry_utc']} | {r['session']} | {r['entry']} | {r['exit_utc']} | {r['exit']} | {r['gross_pts']:+.2f} | {r['swap_nights']} |" for r in led[-30:][::-1]]
    open(OUT, "w", encoding="utf-8").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
