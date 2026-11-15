"""[IDEAS #1598–#1603] 月尾美債效應影子前向（唔落單）：每月最後 3 個交易日（倒數第 4 日收市 → 月尾日收市）做多美債嘅紙上回報。
登記日 2026-11-15；前向由 2026-11 嗰個月開始計。每月月頭跑一次：python3 research/strategy_search/bondext_shadow.py → BONDEXT_SHADOW.md
數據即時向 Yahoo 攞（唔用快取）；日期用交易所時區逐日計（避開 yfix.py 講嘅期貨日期問題）。"""
import datetime as dt
import json
import os
import subprocess
import zoneinfo

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "BONDEXT_SHADOW.md")
START = "2026-11"
COST = 0.0004
TK = (("ZN=F", "10 年美債期貨"), ("IEF", "7–10 年美債 ETF"), ("TLT", "20 年以上美債 ETF"))


def daily(tk):
    txt = subprocess.run(["curl", "-s", "-m", "60", "-A", "Mozilla/5.0", f"https://query1.finance.yahoo.com/v8/finance/chart/{tk}?interval=1d&range=3y"], capture_output=True, text=True, check=True).stdout
    r = json.loads(txt)["chart"]["result"][0]; tz = zoneinfo.ZoneInfo(r["meta"]["exchangeTimezoneName"]); rows = {}
    for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]):
        if c:
            d = dt.datetime.fromtimestamp(int(t), tz); d = d + dt.timedelta(hours=6) if tk.endswith("=F") else d      # 期貨時間戳係當地 00:00 前後，加 6 個鐘確保落喺交易日
            rows[pd.Timestamp(d.date())] = float(c)
    s = pd.Series(rows).sort_index(); return s[s.index.dayofweek < 5]


def window(s):
    r = s.pct_change().dropna(); m = pd.Series(r.index.to_period("M"), index=r.index); rk = m.groupby(m).cumcount(ascending=False); i = rk <= 2
    w = r[i].groupby(m[i]).sum(); last = r.index[-1]; done = w[w.index < last.to_period("M")] if last.to_period("M") == pd.Timestamp(dt.date.today()).to_period("M") else w      # 未完嘅月份唔計
    return done


def main():
    now = dt.datetime.now(dt.timezone.utc); W = pd.DataFrame({tk: window(daily(tk)) for tk, _ in TK}); W = W[W.index >= pd.Period("2025-11", "M")]
    L = ["# 月尾美債效應：影子前向（唔落單）", "", f"- 更新 {now:%Y-%m-%d %H:%M} UTC；登記日 2026-11-15（#1598–#1603）；窗口＝每月最後 3 個交易日（倒數第 4 日收市 → 月尾日收市）做多；前向由 {START} 開始計；每次扣 {100 * COST:.2f}% 成本",
         "- ZN=F 喺 2、5、8、11 月尾換月，Yahoo 連續合約有跳價，嗰啲月份以 IEF 為準（ZN=F 加 * 號）", "", "| 月份 | " + " | ".join(f"{tk}（{nm}）" for tk, nm in TK) + " | 屬於 |", "|---|" + "---|" * (len(TK) + 1)]
    for m, row in W.iterrows():
        L.append(f"| {m} | " + " | ".join((f"{100 * row[tk]:+.3f}%" + ("*" if tk == "ZN=F" and m.month in (2, 5, 8, 11) else "")) if pd.notna(row[tk]) else "—" for tk, _ in TK) + f" | {'**前向**' if str(m) >= START else '登記前（回看）'} |")
    F = W[W.index >= pd.Period(START, "M")]
    if len(F):
        L += ["", f"- 前向 {len(F)} 個月：" + "；".join(f"{tk} 扣成本合計 {100 * (F[tk].dropna() - COST).sum():+.2f}%（為正 {(F[tk].dropna() > 0).sum()}／{F[tk].count()}）" for tk, _ in TK)]
    else:
        L += ["", "- 前向：未有完成嘅月份（第一個窗口係 2026-11 最後 3 個交易日）"]
    L += ["- 2026-11-15 使用者決定：IEF 同 TLT 兩個都做前向測試（紙上，唔落單）。當一個策略、兩個工具睇（兩者窗口回報相關約 0.9）；富途收費每單最低 1.99 美元，100 股來回約 0.05%\n- 回測期望（#1599，修正期貨日期後）：ZN=F 每次約 +0.14% 至 +0.17%、IEF +0.22%（含應計利息約 0.03%）、TLT +0.35%；2020 之後細咗（ZN=F 約 +0.09% 至 +0.13%）。單月標準差約 0.6%（ZN=F／IEF），所以起碼要兩三年先睇到分別", ""]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
