"""觀察級名單 B 節補數：#1665、#1643、#1619、#1660 嘅最近 3 年同最近 12 個月（扣成本）。
用原腳本嘅函數同定義，冇改規則；只係描述（事後加嘅窗口），唔改任何 IDEAS 判決。
用法：python3 research/strategy_search/obs_b_fill.py → OBS_B_FILL.md"""
import datetime as dt
import os
import sys
import warnings

warnings.filterwarnings("ignore")
import numpy as np   # noqa: E402
import pandas as pd  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkreopen_1658 as HR  # noqa: E402
import prehol_1619 as PH    # noqa: E402
import premia_1453 as PM    # noqa: E402
import satmom_1665 as SM    # noqa: E402
import ushol_1643 as UH     # noqa: E402

OUT = os.path.join(HERE, "OBS_B_FILL.md")
L3, L12 = "2023-11-01", "2025-11-01"


def row(lab, net, unit="次"):
    net = net.dropna().sort_index(); a, b = net[net.index >= L3], net[net.index >= L12]
    ok = net.mean() > 0 and a.sum() > 0 and b.sum() > 0
    return (f"| {lab} | {len(net)} | {100 * net.mean():+.3f}% | {len(a)} {unit}／{100 * a.sum():+.2f}% | {len(b)} {unit}／{100 * b.sum():+.2f}% | {net.index.max():%Y-%m-%d} | {'✓ 入觀察級' if ok else '✗'} |"), ok


def main():
    out = ["# 觀察級名單 B 節補數：最近 3 年同最近 12 個月（扣成本）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；用原腳本函數同定義；最近 3 年＝2023-11 起、最近 12 個月＝2025-11 起；只係描述，唔改 IDEAS 判決", "",
           "| IDEAS／規則 | 全期次數 | 每次淨平均 | 最近 3 年（次數／合計） | 最近 12 個月（次數／合計） | 數據最後一日 | 觀察級 |", "|---|---|---|---|---|---|---|"]
    # #1665 六隻幣等權，星期四五方向 → 星期六順勢，扣 0.10%
    X = {}
    for n, tk in SM.NEW.items():
        try:
            X[n] = SM.W.table(SM.W.daily(tk), 5).x
        except Exception:  # noqa: BLE001
            pass
    P = pd.DataFrame(X).mean(axis=1).dropna() - SM.COST
    r, _ = row(f"#1665 加密貨幣星期六順勢（{len(X)} 隻等權，扣 0.10%）", P); out.append(r)
    B = SM.W.table(SM.W.daily("BTC-USD"), 5).x - SM.COST
    r, _ = row("#1665 只比特幣（扣 0.10%）", B); out.append(r)
    # #1643 美國休市日做多 10 個歐美指數（等權，扣 0.03%）；另報三個可交易歐洲指數
    us = PM.series("^GSPC"); H = {}
    for tk, _ in UH.IDX:
        rr = PM.series(tk).pct_change().dropna(); rr = rr[(rr.index >= "1990-01-01") & (rr.index <= us.index.max()) & (rr.abs() < 0.2) & (rr.index.dayofweek < 5)]
        H[tk] = rr[~rr.index.isin(us.index)]
    HP = pd.DataFrame(H)
    r, _ = row("#1643 美國休市日做多歐美 10 指數（等權，扣 0.03%）", HP.mean(axis=1).dropna()[lambda s: s.index >= "2013-01-01"] - UH.COST, "日"); out.append(r)
    r, _ = row("#1643 只 DAX／富時／歐元區 50（扣 0.03%）", HP[["^GDAXI", "^FTSE", "^STOXX50E"]].mean(axis=1).dropna()[lambda s: s.index >= "2013-01-01"] - UH.COST, "日"); out.append(r)
    # #1619 假期前一日做多 8 個指數（等權，扣 0.02%）
    A = {}
    for tk in PH.IDX:
        rr, pre = PH.split(tk); x = rr[rr.index >= "1990-01-01"]; x = x.iloc[:-1]   # 最後一日睇唔到下一個交易日，唔計
        A[tk] = x[pre[x.index]]
    r, _ = row("#1619 假期前一日做多 8 指數（等權，扣 0.02%）", pd.DataFrame(A).mean(axis=1).dropna() - PH.COST, "日"); out.append(r)
    # #1660 內地休市日 FXI 美國時段（開市買、收市賣，扣 0.05%）
    sh = PM.series("000001.SS"); hk = PM.series("^HSI"); cut = min(sh.index.max(), hk.index.max())
    for tk in ("FXI", "KWEB"):
        E = HR.yahoo_ohlcv(tk); E["i"] = E.c / E.o - 1; E = E.dropna()
        E = E[(E.index >= "2004-10-01") & (E.index <= cut) & (E.index.dayofweek < 5) & (E.i.abs() < 0.15) & (E.o != E.c)]
        hol = ~E.index.isin(sh.index)
        r, _ = row(f"#1660 內地休市日 {tk} 美國時段（扣 0.05%）", E.i[hol] - 0.0005, "日"); out.append(r)
        r, _ = row(f"#1660 同上，只計香港有開市嗰類（{tk}）", E.i[hol & E.index.isin(hk.index)] - 0.0005, "日"); out.append(r)
    out += ["", "- #1704（日本財務省每週資金流）同 #1721（新基金設定日）冇補：前者要重新下載每週數據，後者天覆陣照原計劃前向滿 12 次再判。",
            "- 所有日期都截到相關指數數據嘅共同最後一日，避免「冇數據當休市」。", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
