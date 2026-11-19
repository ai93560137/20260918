"""[IDEAS #1632] 假設 H47：單一股票槓桿 ETF 收市前再平衡令正股最後半個鐘延續當日方向。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/letf_1632.py → LETF_1632.md"""
import datetime as dt
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import eurcheck_1590 as EC  # noqa: E402

OUT = os.path.join(HERE, "LETF_1632.md")
TREAT = ["TSLA", "NVDA", "MSTR", "COIN", "PLTR", "AMD", "SMCI"]
CTRL = ["JPM", "XOM", "JNJ", "PG", "WMT", "KO", "UNH", "HD"]
COST = 0.0010


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def one(tk):
    df = EC.yahoo(tk); time.sleep(0.5); ny = df.index.tz_convert("America/New_York"); d = ny.normalize().tz_localize(None); hm = ny.hour * 60 + ny.minute
    o = pd.Series(df.o.values[hm == 570], index=d[hm == 570]); lo = pd.Series(df.o.values[hm == 930], index=d[hm == 930]); lc = pd.Series(df.c.values[hm == 930], index=d[hm == 930])
    x = pd.DataFrame({"sig": np.log(lo / o), "tgt": np.log(lc / lo)}).dropna(); x = x[(x.sig.abs() < 0.5) & (x.tgt.abs() < 0.2)]; x["cont"] = np.sign(x.sig) * x.tgt; x["big"] = x.sig.abs() >= x.sig.abs().quantile(0.8); return x


def main():
    bp = lambda x: f"{1e4 * x:+.1f}"  # noqa: E731
    X = {tk: one(tk) for tk in TREAT + CTRL}

    def panel(tks, big=True):
        return pd.DataFrame({tk: (X[tk].cont[X[tk].big] if big else X[tk].cont) for tk in tks}).mean(axis=1).dropna().sort_index()
    T, C = panel(TREAT), panel(CTRL); h = len(T) // 2; t1, t2 = T.iloc[:h], T.iloc[h:]; tw = welch(T, C); n = T - COST
    sup = T.mean() > 0 and ts(T) >= 3 and tw >= 2; keep = t2.mean() >= 0.75 * t1.mean() and t2.mean() > 0; mon = n.mean() > 0 and ts(n) >= 2
    out = ["# #1632：假設 H47 單一股票槓桿 ETF 收市前再平衡——正股最後半個鐘延續當日方向", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 每小時 {T.index[0]:%Y-%m-%d}–{T.index[-1]:%Y-%m-%d}；訊號＝9:30→15:30，目標＝15:30→16:00；大波幅日＝各自 |訊號| 最高 20%；單位：點子（0.01%）；只讀研究", "",
           "| 組別 | 大波幅日：日數 | 延續回報（t） | 前半／後半 | 全部日子（t） |", "|---|---|---|---|---|"]
    for lab, tks, P in (("處理組（有大型單一股票槓桿 ETF）", TREAT, T), ("對照組", CTRL, C)):
        A = panel(tks, False); k = len(P) // 2; out.append(f"| {lab} | {len(P)} | {bp(P.mean())}（{ts(P):+.2f}） | {bp(P.iloc[:k].mean())}／{bp(P.iloc[k:].mean())} | {bp(A.mean())}（{ts(A):+.2f}） |")
    out += ["", f"- 處理組 − 對照組 Welch t {tw:+.2f}；支持 {'✓' if sup else '✗'}、冇減弱 {'✓' if keep else '✗'}、賺錢 {'✓' if mon else '✗'}（扣 0.10%：{bp(n.mean())} 點子，t {ts(n):+.2f}） → **{'✅ 有發現' if (sup and keep and mon) else ('部分支持（統計上有、未夠賺錢或者減弱）' if sup else '❌ 冇發現')}**", "",
            "| 股票 | 大波幅日數 | 延續回報（t） | 大波幅日平均 |訊號| |", "|---|---|---|---|"]
    for tk in TREAT + CTRL:
        x = X[tk][X[tk].big]; out.append(f"| {tk}{'' if tk in TREAT else '（對照）'} | {len(x)} | {bp(x.cont.mean())}（{ts(x.cont):+.2f}） | {100 * x.sig.abs().mean():.1f}% |")
    out += [""]; open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
