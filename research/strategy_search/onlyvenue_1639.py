"""[IDEAS #1639] 假設 H52：本國休市嗰日，美國上市嘅國家 ETF 偏升（「唯一開市場所」效應）。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/onlyvenue_1639.py → ONLYVENUE_1639.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "ONLYVENUE_1639.md")
PAIRS = [("EWJ", "^N225", "亞"), ("EWG", "^GDAXI", "歐"), ("EWU", "^FTSE", "歐"), ("EWQ", "^FCHI", "歐"), ("EWL", "^SSMI", "歐"), ("EWA", "^AXJO", "亞"), ("EWC", "^GSPTSE", "美"), ("EWT", "^TWII", "亞"), ("EWY", "^KS11", "亞"), ("EWZ", "^BVSP", "美"),
         ("EWW", "^MXX", "美"), ("INDA", "^NSEI", "亞"), ("EWS", "^STI", "亞"), ("EWP", "^IBEX", "歐"), ("EWN", "^AEX", "歐"), ("EWD", "^OMX", "歐"), ("EWK", "^BFX", "歐"), ("EWO", "^ATX", "歐"), ("EIDO", "^JKSE", "亞")]
COST = 0.0010


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 and x.std() > 0 else float("nan")


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    spx = PM.series("^GSPC").pct_change().dropna(); E, RO, rows, miss = {}, {}, [], []
    for etf, ix, reg in PAIRS:
        try:
            p = PM.series(etf); h = PM.series(ix)
            if p is None or h is None:
                raise ValueError("冇數據")
        except Exception as exc:  # noqa: BLE001
            miss.append(f"{etf}（{str(exc)[:30]}）"); continue
        r = p.pct_change().dropna(); r = r[(r.index >= max(h.index[0], pd.Timestamp("2000-01-01"))) & (r.index <= "2026-10-31") & (r.abs() < 0.3)]; x = (r - spx.reindex(r.index)).dropna()
        c = pd.Series(~x.index.isin(h.index), index=x.index); ro = c.shift(1).fillna(False) & ~c; a, b = x[c], x[~c]; raw = r.reindex(a.index)
        E[etf] = a; RO[etf] = x[ro]; rows.append((etf, ix, reg, len(a), a.mean(), ts(a), b.mean(), raw.mean(), x[ro].mean(), ts(x[ro])))
    A = pd.DataFrame(E); P = A.mean(axis=1).dropna().sort_index(); R = pd.DataFrame(RO).mean(axis=1).dropna().sort_index(); old, new = P[P.index < "2016-01-01"], P[P.index >= "2016-01-01"]; npos = sum(1 for r_ in rows if r_[4] > 0)
    sup = P.mean() > 0 and ts(P) >= 3 and npos >= 13 and new.mean() >= 0.75 * old.mean(); v = "✅ 支持" if sup else ("❌ 證偽" if P.mean() <= 0 else "未能判斷"); n = P - COST; mon = sup and n.mean() > 0 and ts(n) >= 2
    out = ["# #1639：假設 H52 本國休市嗰日，美國上市嘅國家 ETF 偏升（「唯一開市場所」效應）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線；超額＝ETF 當日回報 − 標普 500；本國休市日＝美股開市而本國指數冇開市嘅平日；按日期聚類；只讀研究" + (f"；攞唔到：{'、'.join(miss)}" if miss else ""), "",
           "| | 日期數 | 休市日超額（t） | 重開第一日超額（t） |", "|---|---|---|---|",
           f"| **全部（按日期聚類）** | {len(P)} | {pc(P.mean())}（{ts(P):+.2f}） | {pc(R.mean())}（{ts(R):+.2f}） |", f"| 2015 或之前 | {len(old)} | {pc(old.mean())}（{ts(old):+.2f}） | |", f"| 2016 之後 | {len(new)} | {pc(new.mean())}（{ts(new):+.2f}） | |"]
    for reg in ("歐", "亞", "美"):
        cols = [r_[0] for r_ in rows if r_[2] == reg]; q = A[cols].mean(axis=1).dropna(); out.append(f"| {reg}洲（描述） | {len(q)} | {pc(q.mean())}（{ts(q):+.2f}） | |")
    out += ["", f"- 各自為正 {npos}／{len(rows)}；判決：**{v}**；賺錢（休市日做多 ETF、做空等額 SPY，扣 0.10%）：{pc(n.mean())}（t {ts(n):+.2f}） → **{'✅ 合格' if mon else '❌ 唔合格'}**", "",
            "| ETF | 本國指數 | 休市日數 | 休市日超額（t） | 其他日子超額 | 休市日原始回報 | 重開第一日超額（t） |", "|---|---|---|---|---|---|---|"]
    for etf, ix, reg, k, m, t, b, raw, rm, rt in rows:
        out.append(f"| {etf} | {ix} | {k} | {pc(m)}（{t:+.2f}） | {pc(b)} | {pc(raw)} | {pc(rm)}（{rt:+.2f}） |")
    out += [""]; open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
