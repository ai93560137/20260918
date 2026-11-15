"""[IDEAS #1684／#1685] 假設 H97：星期六順勢（20 隻未睇過嘅幣）；H98：美股假期。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/satmom2_1684.py → SATMOM2_1684.md"""
import datetime as dt
import os
import pickle
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402
import wkmom_1664 as W    # noqa: E402

OUT = os.path.join(HERE, "SATMOM2_1684.md")
NEW = ["AVAX", "DOT", "LINK", "TRX", "BCH", "XLM", "ETC", "ATOM", "UNI", "NEAR", "FIL", "HBAR", "XMR", "ALGO", "VET", "ICP", "MATIC", "SHIB", "EOS", "XTZ"]
OLD = ["BTC", "ETH", "LTC", "XRP", "DOGE", "BNB", "ADA", "SOL"]
COST, THR = 0.0015, 0.01
ts = W.ts
CACHE = "/tmp/crypto_daily.pkl"


def load():
    D = pickle.load(open(CACHE, "rb")) if os.path.exists(CACHE) else {}
    for c in NEW + OLD:
        if c not in D:
            try:
                D[c] = W.daily(c + "-USD"); time.sleep(0.4)
            except Exception as exc:  # noqa: BLE001
                print("冇數據", c, str(exc)[:40])
    pickle.dump(D, open(CACHE, "wb")); return D


def sat(r):
    full = r.reindex(pd.date_range(r.index[0], r.index[-1])); sig = full.shift(1) + full.shift(2); J = pd.DataFrame({"s": sig, "m": full}).dropna(); return J


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    D = load(); btc = D["BTC"]; X, E, RS = {}, {}, {}; rows = []
    for c in NEW:
        if c not in D or len(D[c]) < 700:
            continue
        J = sat(D[c]); S = J[J.index.dayofweek == 5]; mu = S.m.mean(); S = S[S.s.abs() >= THR]; x = np.sign(S.s) * S.m; X[c] = x; E[c] = np.sign(S.s) * (S.m - mu)
        k = pd.concat([D[c].rename("y"), btc.rename("b")], axis=1).dropna(); beta = np.cov(k.y, k.b)[0, 1] / k.b.var(); RS[c] = (np.sign(S.s) * (S.m - beta * btc.reindex(S.index))).dropna()
        rows.append(f"| {c} | {S.index[0]:%Y-%m} | {len(x)} | {pc(x.mean())}（{ts(x):+.2f}） | {pc(x[x.index >= '2022'].mean())} | {pc(x[x.index >= '2024-11'].mean())} |")
    P = pd.DataFrame(X); P = P.mean(axis=1)[P.count(axis=1) >= 5]; PE = pd.DataFrame(E).mean(axis=1).reindex(P.index); PR = pd.DataFrame(RS).mean(axis=1).reindex(P.index).dropna(); a, b, l2 = P[P.index < "2022"], P[P.index >= "2022"], P[P.index >= "2024-11"]; npos = sum(x.mean() > 0 for x in X.values())
    sup = P.mean() > 0 and ts(P) >= 3 and npos >= 15; exc = ts(PE) >= 2.5; keep = b.mean() >= 0.75 * a.mean() and l2.mean() > 0; mon = (P - COST).mean() > 0 and ts(P - COST) >= 2
    out = ["# #1684／#1685：加密貨幣星期六順勢（20 隻未睇過嘅幣）同美股假期", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線（UTC 日）；訊號＝前兩日回報合計正負號（|合計| ≥ 1%）；只讀研究", "", "## H97 星期六", "",
           "| 幣 | 起始 | 次數 | 順勢 X（t） | 2022 後 | 最近 2 年 |", "|---|---|---|---|---|---|"] + rows
    yrs = (P.index[-1] - P.index[0]).days / 365.25
    out += [f"| **等權（{len(X)} 隻）** | {P.index[0]:%Y-%m} | {len(P)} | {pc(P.mean())}（{ts(P):+.2f}） | {pc(b.mean())}（t {ts(b):+.2f}） | {pc(l2.mean())}（t {ts(l2):+.2f}） |", "",
            f"- 2022 前 {pc(a.mean())}（t {ts(a):+.2f}）；超額 {pc(PE.mean())}（t {ts(PE):+.2f}）；扣走比特幣 β 後殘差 {pc(PR.mean())}（t {ts(PR):+.2f}）；扣 0.15% 成本 {pc((P - COST).mean())}（t {ts(P - COST):+.2f}）；勝率 {100 * (P > 0).mean():.0f}%",
            f"- 年化（每個星期六做一次，冇槓桿，扣成本）約 {100 * (P - COST).sum() / yrs:+.1f}%；Sharpe {(P - COST).mean() / P.std() * np.sqrt(len(P) / yrs):.2f}；最差一個星期六 {pc(P.min())}",
            "- 逐年（扣成本合計 %）：" + "、".join(f"{y} {100 * v:+.0f}" for y, v in (P - COST).groupby(P.index.year).sum().items()),
            f"- 為正 {npos}／{len(X)}；支持 {'✓' if sup else '✗'}；超額 {'✓' if exc else '✗'}；冇減弱 {'✓' if keep else '✗'}；賺錢 {'✓' if mon else '✗'} → **{'✅ 有發現（只出影子提案）' if (sup and exc and keep and mon) else ('✅ 統計上支持' if sup else '❌ 未過')}**", "", "## H98 美股休市嘅平日", ""]
    sp = PM.series("^GSPC"); H, N, HB = {}, {}, None
    for c in NEW + OLD:
        if c not in D:
            continue
        J = sat(D[c]); J = J[(J.index.dayofweek < 5) & (J.s.abs() >= THR) & (J.index >= "2014-09-20") & (J.index <= "2026-10-31")]; hol = ~J.index.isin(sp.index); x = np.sign(J.s) * J.m; H[c] = x[hol]; N[c] = x[~hol]
    PH = pd.DataFrame(H).mean(axis=1).dropna(); PN = pd.DataFrame(N).mean(axis=1).dropna(); hb = H["BTC"]; ok = PH.mean() > 0 and ts(PH) >= 2.5 and hb.mean() > 0
    out += [f"- 全部幣等權：美股假期 {pc(PH.mean())}（t {ts(PH):+.2f}，{len(PH)} 日，勝率 {100 * (PH > 0).mean():.0f}%）；普通平日 {pc(PN.mean())}（t {ts(PN):+.2f}，{len(PN)} 日）", f"- 比特幣：美股假期 {pc(hb.mean())}（t {ts(hb):+.2f}，{len(hb)} 日）",
            f"- 判決：**{'✅ 支持（同星期六一樣）' if ok else '❌ 唔支持'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
