"""[IDEAS #11021／#11022] 股指 CFD 一長一短：做法 A 價差回歸（#11021）、做法 B 價差趨勢（#11022）；6 隻指數所有 2／3／4 隻組合。
規格同門檻以 IDEAS 預先登記為準（11-16 22:35 UTC），只測一次。
用法：python3 research/strategy_search/idxls_11021.py → IDXLS_11021.md"""
import datetime as dt
import itertools
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import direction_1445 as DR  # noqa: E402

OUT = os.path.join(HERE, "IDXLS_11021.md")
U = {"ES": "^GSPC", "NQ": "^NDX", "YM": "^DJI", "DAX": "^GDAXI", "FTSE": "^FTSE", "NKY": "^N225"}
TC, FIN = 0.0003, 0.025 / 52
START, END, SPLIT = "1994-01-01", "2026-10-31", "2010-01-01"


def weekly():
    cols = {}
    for k, tk in U.items():
        t, c = DR.load(tk)
        s = pd.Series(np.asarray(c, float), index=pd.to_datetime(np.asarray(t, "int64"), unit="s").normalize()); s = s[~s.index.duplicated()].sort_index()
        cols[k] = s.resample("W-FRI").last()
    return pd.DataFrame(cols)


def run(L, R, basket, method):
    l = L[list(basket)]; rel = l.sub(l.mean(axis=1), axis=0)
    if method == "A":
        z = (rel - rel.rolling(52).mean()) / rel.rolling(52).std(); s = -z
    else:
        s = np.sign(rel - rel.rolling(40).mean())
    sig = R[list(basket)].rolling(26).std()
    w = s.sub(s.mean(axis=1), axis=0) / sig
    w = w.sub(w.mean(axis=1), axis=0)
    w = w.div(w.abs().sum(axis=1).replace(0, np.nan), axis=0)
    gross = (w.shift(1) * R[list(basket)]).sum(axis=1, min_count=len(basket))
    turn = w.diff().abs().sum(axis=1)
    net = gross - TC * turn.shift(1).fillna(0) - FIN * w.shift(1).abs().sum(axis=1)
    net = net[(net.index >= START) & (net.index <= END)].dropna()
    return net


def stats(x):
    sh = lambda y: float(y.mean() / y.std(ddof=1) * np.sqrt(52)) if len(y) > 20 and y.std() > 0 else float("nan")  # noqa: E731
    a, b = x[x.index < SPLIT], x[x.index >= SPLIT]
    return {"n": len(x), "ann": x.mean() * 52, "sh": sh(x), "t": float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))), "sha": sh(a), "shb": sh(b),
            "l3": x[x.index >= "2023-11-01"].sum(), "l12": x[x.index >= "2025-11-01"].sum()}


def passes(st, tmin):
    return st["sh"] >= 0.5 and st["t"] >= tmin and st["sha"] > 0.3 and st["shb"] > 0.3 and st["shb"] >= 0.8 * st["sha"] and st["l3"] > 0 and st["l12"] > 0


def main():
    pc = lambda v: f"{100 * v:+.1f}%"  # noqa: E731
    W = weekly(); L = np.log(W); R = W.pct_change()
    res = {}
    for m in ("A", "B"):
        for k in (2, 3, 4):
            for b in itertools.combinations(U, k):
                st = stats(run(L, R, b, m)); primary = (m in "AB" and set(b) == {"NQ", "ES"})
                st["pass"] = passes(st, 2.5 if primary else 3.3); res[(m, b)] = st
    lab = {"A": "做法 A 價差回歸（#11021）", "B": "做法 B 價差趨勢（#11022）"}
    out = ["# #11021／#11022：股指 CFD 一長一短（2／3／4 隻組合）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 指數日線→每週五收市；1994-01–2026-10；淨持倉 0、總持倉 1、反波幅；成本：換手 0.03%＋融資 2.5%／年；冇計股息差；只讀研究，只測一次", "",
           "## 主假設：沽／買 NQ 對 ES（使用者原本問題）", "", "| 做法 | 年化（總持倉 1） | Sharpe | t | 前半 Sharpe | 後半 Sharpe | 最近 3 年 | 最近 12 個月 | 判決 |", "|---|---|---|---|---|---|---|---|---|"]
    for m in ("A", "B"):
        st = res[(m, ("ES", "NQ"))]
        out.append(f"| {lab[m]} | {pc(st['ann'])} | {st['sh']:+.2f} | {st['t']:+.2f} | {st['sha']:+.2f} | {st['shb']:+.2f} | {pc(st['l3'])} | {pc(st['l12'])} | {'✅' if st['pass'] else '❌'} |")
    out += ["", "## 族群概覽（只報）", "", "| 做法 | 組合大小 | 個數 | 平均 Sharpe | Sharpe > 0 | 後半平均 Sharpe | 合格 |", "|---|---|---|---|---|---|---|"]
    for m in ("A", "B"):
        for k in (2, 3, 4):
            g = [v for (mm, b), v in res.items() if mm == m and len(b) == k]
            out.append(f"| {lab[m]} | {k} 隻 | {len(g)} | {np.mean([x['sh'] for x in g]):+.2f} | {sum(x['sh'] > 0 for x in g)} | {np.mean([x['shb'] for x in g]):+.2f} | {sum(x['pass'] for x in g)} |")
    out += ["", "## 全部 100 個（按 Sharpe 排）", "", "| 做法 | 籃子 | 年化 | Sharpe | t | 前半 | 後半 | 最近 3 年 | 最近 12 個月 | 合格 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for (m, b), st in sorted(res.items(), key=lambda kv: -kv[1]["sh"]):
        out.append(f"| {m} | {'／'.join(b)} | {pc(st['ann'])} | {st['sh']:+.2f} | {st['t']:+.2f} | {st['sha']:+.2f} | {st['shb']:+.2f} | {pc(st['l3'])} | {pc(st['l12'])} | {'✅' if st['pass'] else ''} |")
    npass = sum(v["pass"] for v in res.values())
    out += ["", f"## 判決：**{'✅ 有 ' + str(npass) + ' 個合格' if npass else '❌ 冇一個合格'}**（主假設 NQ／ES t ≥ 2.5；其餘 t ≥ 3.3）", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out[:40]))


if __name__ == "__main__":
    main()
