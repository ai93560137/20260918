"""[IDEAS #1735] 假設 H147：「內地休市港股升」嘅機制——內地資金節前減倉、休市期間回升？規格同門檻以 IDEAS 預先登記為準（11-16 UTC）。
用法：python3 research/strategy_search/prehol_1735.py → PREHOL_1735.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkreopen_1658 as HR   # noqa: E402

OUT = os.path.join(HERE, "PREHOL_1735.md")


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def welch(a, b):
    a, b = pd.Series(a).dropna(), pd.Series(b).dropna(); return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    hs = HR.yahoo_ohlcv("^HSI"); sh = HR.yahoo_ohlcv("000001.SS"); c = hs.c[(hs.index >= "2000-01-01") & (hs.index <= "2026-10-31")]; r = c.pct_change().dropna(); d = r.index
    hol = ~d.isin(sh.index); blk = (hol != np.roll(hol, 1)).cumsum(); B = []
    for b in np.unique(blk[hol]):
        k = np.where((blk == b) & hol)[0]
        if k[0] < 5:
            continue
        B.append({"start": d[k[0]], "ret": float((1 + r.iloc[k]).prod() - 1), "pre2": list(d[k[0] - 2:k[0]]), "pre5": list(d[k[0] - 5:k[0]])})
    pre2 = pd.DatetimeIndex([x for b in B for x in b["pre2"]]); pre5 = pd.DatetimeIndex([x for b in B for x in b["pre5"]]); normal = r[~hol]
    F = pd.read_csv(os.path.join(HERE, "..", "macro_data", "eastmoney_southbound_daily.csv"), parse_dates=["date"]).set_index("date"); net = F.sh_net_buy.fillna(0) + F.sz_net_buy.fillna(0)
    S = (net / net.abs().rolling(60, min_periods=30).mean().shift(1)).dropna(); S = S[(S.index >= "2015-01-01") & (S.index <= "2026-10-31")]; rows = []
    for b in B:
        if b["start"] < pd.Timestamp("2015-01-01"):
            continue
        prior = S[S.index < b["start"]]
        if len(prior) >= 2 and (b["start"] - prior.index[-1]).days <= 12:
            rows.append({"start": b["start"], "s2": float(prior.iloc[-2:].mean()), "s5": float(prior.iloc[-5:].mean()), "ret": b["ret"], "d2": list(prior.index[-2:])})
    J = pd.DataFrame(rows).set_index("start"); used = pd.DatetimeIndex([x for v in J.d2 for x in v]); s_pre, s_oth = S[S.index.isin(used)], S[~S.index.isin(used)]
    ta = welch(s_pre, s_oth); rp, ro = normal[normal.index.isin(pre2)], normal[~normal.index.isin(pre2)]; tb = welch(rp, ro); bc, tc, _ = HR.ols(J.s2, J.ret)
    ca, cb, cc = ta <= -2, tb <= -2, (bc < 0 and tc <= -2); ok = (ca + cb + cc) >= 2
    e, l = rp[rp.index < "2015-01-01"], rp[rp.index >= "2015-01-01"]; r5 = normal[normal.index.isin(pre5)]
    out = ["# #1735：假設 H147「內地休市港股升」嘅機制——節前減倉？", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；休市段 {len(B)} 個（2000 起），其中 2015 起有南向數據 {len(J)} 個；只讀研究", "",
           "| 檢驗 | 結果 | 成立？ |", "|---|---|---|",
           f"| (a) 港股通停開前最後兩日嘅南向訊號 S | 節前 {s_pre.mean():+.2f}（{len(s_pre)} 日） 對 其他日子 {s_oth.mean():+.2f}；差 t {ta:+.2f} | {'✓' if ca else '✗'} |",
           f"| (b) 休市前最後兩個港股交易日恒指每日回報 | 節前 {pc(rp.mean())}（{len(rp)} 日，t {ts(rp):+.2f}） 對 其他日子 {pc(ro.mean())}；差 t {tb:+.2f} | {'✓' if cb else '✗'} |",
           f"| (c) 休市期間回報對節前兩日 S 嘅斜率 | {pc(bc)}（White t {tc:+.2f}，{len(J)} 段） | {'✓' if cc else '✗'} |",
           "", f"- (b) 分段：2000–2014 {pc(e.mean())}（t {ts(e):+.2f}）；2015–2026 {pc(l.mean())}（t {ts(l):+.2f}）；節前五日 {pc(r5.mean())}（t {ts(r5):+.2f}）", f"- 節前五日南向 S 平均 {J.s5.mean():+.2f}；休市期間恒指每段平均（2015 起）{pc(J.ret.mean())}",
           f"- 判斷：**{'支持「節前減倉、休市回升」' if ok else '唔支持「節前減倉」——機制仍然未知'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
