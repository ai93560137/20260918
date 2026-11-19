"""[IDEAS #11023] 假設 R24：經濟相近貨幣交叉盤均值回歸（AUDNZD 主；EURGBP、NOKSEK 跨市場）。規格同門檻以 IDEAS 預先登記為準（11-16 23:25 UTC），只測一次。
用法：python3 research/strategy_search/fxcross_11023.py → FXCROSS_11023.md"""
import datetime as dt
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "FXCROSS_11023.md")
MD = os.path.join(HERE, "..", "macro_data")
TC, FIN = 0.0002, 0.01 / 52


def usd_value(code, per_usd):
    """外幣以美元計嘅價值（每 1 單位外幣幾多美元）。"""
    s = pd.read_csv(os.path.join(MD, f"fred_{code}.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna()
    s.index = pd.to_datetime(s.index); s = s[s.index <= "2026-10-31"]
    return (1.0 / s if per_usd else s).resample("W-FRI").last()


def cross(a, b):
    return np.log(a / b).dropna()


def run(lx, start):
    z = (lx - lx.rolling(52).mean()) / lx.rolling(52).std()
    pos = (-z / 2).clip(-1, 1)
    r = lx.diff()
    net = pos.shift(1) * r - TC * pos.diff().abs().shift(1).fillna(0) - FIN * pos.shift(1).abs()
    return net[net.index >= start].dropna()


def st(x, split):
    sh = lambda y: float(y.mean() / y.std(ddof=1) * np.sqrt(52)) if len(y) > 20 and y.std() > 0 else float("nan")  # noqa: E731
    a, b = x[x.index < split], x[x.index >= split]
    return {"n": len(x), "ann": x.mean() * 52, "sh": sh(x), "t": float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))), "sha": sh(a), "shb": sh(b),
            "l3": x[x.index >= "2023-11-01"].sum(), "l12": x[x.index >= "2025-11-01"].sum()}


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    AUD, NZD = usd_value("DEXUSAL", False), usd_value("DEXUSNZ", False)
    EUR, GBP = usd_value("DEXUSEU", False), usd_value("DEXUSUK", False)
    NOK, SEK = usd_value("DEXNOUS", True), usd_value("DEXSDUS", True)
    R = {"AUDNZD": st(run(cross(AUD, NZD), "1990-01-01"), "2008-01-01"),
         "EURGBP": st(run(cross(EUR, GBP), "2000-01-01"), "2013-01-01"),
         "NOKSEK": st(run(cross(NOK, SEK), "1990-01-01"), "2008-01-01")}
    m = R["AUDNZD"]
    c1 = m["sh"] >= 0.5 and m["t"] >= 2.5 and m["sha"] > 0.3 and m["shb"] > 0.3 and m["shb"] >= 0.8 * m["sha"] and m["l3"] > 0 and m["l12"] > 0
    c2 = R["EURGBP"]["sh"] > 0 and R["NOKSEK"]["sh"] > 0
    ok = c1 and c2
    out = ["# #11023：假設 R24 經濟相近貨幣交叉盤均值回歸", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；FRED 每日匯率→每週五；倉位＝−z/2（限 ±1），z＝52 週；扣換手 0.02%＋融資加價 1%／年；息差 carry 冇計；只讀研究，只測一次", "",
           "| 交叉盤 | 週數 | 年化 | Sharpe | t | 前半 Sharpe | 後半 Sharpe | 最近 3 年 | 最近 12 個月 |", "|---|---|---|---|---|---|---|---|---|"]
    for k, v in R.items():
        out.append(f"| {k} | {v['n']} | {pc(v['ann'])} | {v['sh']:+.2f} | {v['t']:+.2f} | {v['sha']:+.2f} | {v['shb']:+.2f} | {pc(v['l3'])} | {pc(v['l12'])} |")
    out += ["", f"- AUDNZD 主檢驗：{'✓' if c1 else '✗'}；跨市場（EURGBP、NOKSEK Sharpe > 0）：{'✓' if c2 else '✗'}", "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
