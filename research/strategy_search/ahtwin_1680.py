"""[IDEAS #1680] 假設 H93：內地休市日，有 A 股孖生嘅 H 股對比冇 A 股嘅中資股。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/ahtwin_1680.py → AHTWIN_1680.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H     # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "AHTWIN_1680.md")
TW = ["0939", "1398", "3988", "1288", "3328", "0386", "0857", "2628", "2318", "3968", "0998", "1088", "2601", "6030", "1211", "2333", "0914", "2899", "1171", "0902"]
NT = ["0700", "1109", "0688", "2020", "2331", "2319", "0175", "1044", "0151", "0322", "0291", "0267", "0836", "1038", "0992", "0384", "0135", "2688"]
ts = H.ts


def grp(codes):
    R = {}
    for c in codes:
        try:
            px, dv = H.fetch(c + ".HK"); r = px.pct_change()
            for d, a in dv.items():        # 除淨日加返股息，免得除淨日偏低
                if d in r.index:
                    r[d] += a / px.shift(1).get(d, np.nan)
            R[c] = r[(r.abs() < 0.3)]
        except Exception as exc:  # noqa: BLE001
            print("冇數據", c, str(exc)[:40])
    D = pd.DataFrame(R); D = D[(D.index >= "2008-01-01") & (D.index <= "2026-10-31")]; return D.mean(axis=1)[D.count(axis=1) >= 8], D.shape[1]


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    T, nt_ = grp(TW); N, nn = grp(NT); J = pd.concat([T.rename("T"), N.rename("N")], axis=1).dropna(); J["D"] = J["T"] - J["N"]; sh = PM.series("000001.SS"); c = pd.Series(~J.index.isin(sh.index), index=J.index)
    out = ["# #1680：假設 H93 內地休市日，有 A 股孖生嘅 H 股對比冇 A 股嘅中資股", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線（除淨日加返股息）；孖生組 {nt_} 隻、冇孖生組 {nn} 隻；D＝孖生組 − 冇孖生組；只讀研究", "",
           "| 期間 | 休市日數 | 孖生組（t） | 冇孖生組（t） | 休市日 D（t） | 普通日 D | 休市 − 普通（Welch t） |", "|---|---|---|---|---|---|---|"]
    res = {}
    for lab, lo, hi in (("2008–2026", "2008", "2027"), ("2008–2016", "2008", "2017"), ("2017–2026", "2017", "2027")):
        m = (J.index >= lo) & (J.index < hi); a, b = J.D[m & c], J.D[m & ~c]; w = float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))); res[lab] = (a.mean(), ts(a), w)
        out.append(f"| {lab} | {len(a)} | {pc(J['T'][m & c].mean())}（{ts(J['T'][m & c]):+.2f}） | {pc(J['N'][m & c].mean())}（{ts(J['N'][m & c]):+.2f}） | {pc(a.mean())}（{ts(a):+.2f}） | {pc(b.mean())} | {pc(a.mean() - b.mean())}（{w:+.2f}） |")
    f = res["2008–2026"]; sup = f[0] > 0 and f[1] >= 2.5 and f[2] >= 2 and res["2008–2016"][0] > 0 and res["2017–2026"][0] > 0
    out += ["", f"- 判決：**{'✅ 支持獨市機制' if sup else ('❌ 相反（冇孖生嘅升得多）' if f[1] <= -2 else '❌ 唔支持——全港性現象，唔關有冇 A 股孖生事')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
