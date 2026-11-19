"""[IDEAS #1686／#1687] 假設 H99：比特幣帶頭、細幣翌日跟；H100：橫截面一週動量／反轉。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/cryptoxs_1686.py → CRYPTOXS_1686.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import satmom2_1684 as S2  # noqa: E402

OUT = os.path.join(HERE, "CRYPTOXS_1686.md")
ts = S2.ts


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    D = S2.load(); R = pd.DataFrame({c: D[c] for c in D if len(D[c]) > 700}); R = R[(R.index >= "2018-01-01") & (R.index <= "2026-10-31")]; btc = R["BTC"]; alt = R.drop(columns=["BTC"]); A = alt.mean(axis=1)[alt.count(axis=1) >= 8]
    J = pd.DataFrame({"b": btc, "sp": (A - btc).shift(-1), "a1": A.shift(-1)}).dropna(); Q = J[J.b.abs() >= 0.02].copy(); Q["x"] = np.sign(Q.b) * Q.sp; Q["u"] = np.sign(Q.b) * Q.a1
    out = ["# #1686／#1687：加密貨幣跨幣領先滯後同橫截面", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線（UTC 日）；{R.shape[1]} 隻幣；只讀研究", "", "## H99 比特幣帶頭、細幣翌日跟", "",
           "| 期間 | 訊號日數 | X：細幣 − 比特幣（t） | 勝率 | 扣 0.20%（t） | 唔對沖：細幣翌日（t） | 比特幣升後／跌後嘅差價 |", "|---|---|---|---|---|---|---|"]
    for lab, lo, hi in (("2018–2026", "2018", "2027"), ("2018–2021", "2018", "2022"), ("2022–2026", "2022", "2027"), ("最近 2 年", "2024-11", "2027")):
        q = Q[(Q.index >= lo) & (Q.index < hi)]
        out.append(f"| {lab} | {len(q)} | {pc(q.x.mean())}（{ts(q.x):+.2f}） | {100 * (q.x > 0).mean():.0f}% | {pc(q.x.mean() - 0.002)}（{ts(q.x - 0.002):+.2f}） | {pc(q.u.mean())}（{ts(q.u):+.2f}） | {pc(q.sp[q.b > 0].mean())}／{pc(q.sp[q.b < 0].mean())} |")
    a, b, l2 = Q[Q.index < "2022"].x, Q[Q.index >= "2022"].x, Q[Q.index >= "2024-11"].x; sup = Q.x.mean() > 0 and ts(Q.x) >= 3 and a.mean() > 0 and b.mean() > 0; keep = b.mean() >= 0.75 * a.mean() and l2.mean() > 0; mon = sup and (Q.x - 0.002).mean() > 0 and ts(Q.x - 0.002) >= 2
    out += ["", f"- 支持 {'✓' if sup else '✗'}；冇減弱 {'✓' if keep else '✗'}；賺錢 {'✓' if mon else '✗'} → **{'✅ 有發現' if (mon and keep) else ('❌ 證偽' if Q.x.mean() <= 0 else '❌ 未過')}**", "", "## H100 橫截面：過去 7 日贏家 − 輸家，之後 7 日", "",
            "| 期間 | 週數 | 贏家 − 輸家（t） | 為正 | 扣 0.30%（按支持方向，t） |", "|---|---|---|---|---|"]
    P = (1 + R.fillna(0)).cumprod().where(R.notna()); mons = [d for d in R.index if d.dayofweek == 0]; rows = {}
    for d in mons:
        k = R.index.get_loc(d)
        if k < 7 or k + 7 >= len(R):
            continue
        past = (P.iloc[k - 1] / P.iloc[k - 8] - 1).dropna(); fut = (P.iloc[k + 6] / P.iloc[k - 1] - 1).reindex(past.index).dropna(); past = past.reindex(fut.index)
        if len(past) < 9:
            continue
        n = len(past) // 3; o = past.sort_values(); rows[d] = fut[o.index[-n:]].mean() - fut[o.index[:n]].mean()
    WML = pd.Series(rows); sg = np.sign(WML.mean())
    for lab, lo, hi in (("2018–2026", "2018", "2027"), ("2018–2021", "2018", "2022"), ("2022–2026", "2022", "2027"), ("最近 2 年", "2024-11", "2027")):
        q = WML[(WML.index >= lo) & (WML.index < hi)]; out.append(f"| {lab} | {len(q)} | {pc(q.mean())}（{ts(q):+.2f}） | {100 * (q > 0).mean():.0f}% | {pc(sg * q.mean() - 0.003)}（{ts(sg * q - 0.003):+.2f}） |")
    a, b, l2 = WML[WML.index < "2022"], WML[WML.index >= "2022"], WML[WML.index >= "2024-11"]; sup = abs(ts(WML)) >= 3 and a.mean() * b.mean() > 0; strg = abs(b.mean()) >= abs(a.mean()); mon = sup and (sg * WML - 0.003).mean() > 0 and ts(sg * WML - 0.003) >= 2 and (sg * l2 - 0.003).mean() > 0
    out += ["", f"- 方向：{'動量' if sg > 0 else '反轉'}；支持 {'✓' if sup else '✗'}；加強 {'✓' if strg else '✗'}；賺錢 {'✓' if mon else '✗'} → **{'✅ 有發現' if mon else '❌ 未過'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
