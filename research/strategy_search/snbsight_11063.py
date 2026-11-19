"""[IDEAS #11063] 假設 R64：瑞士央行活期存款一週增加 → 下一週瑞郎繼續弱。規格同門檻以 IDEAS 預先登記為準（11-17 12:54 UTC），只測一次。
數據：data.snb.ch cube snbgwdchfsgw（原始 CSV 只放本機 SNB_CSV，唔入 repo）；FRED DEXSZUS、DEXUSEU。
用法：SNB_CSV=<本機 snbgwdchfsgw.csv> python3 research/strategy_search/snbsight_11063.py → SNBSIGHT_11063.md"""
import datetime as dt
import io
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkctrl_1661 as HC  # noqa: E402

OUT = os.path.join(HERE, "SNBSIGHT_11063.md")
SNB = os.environ.get("SNB_CSV", "/tmp/snbgwdchfsgw.csv")
MD = os.path.join(HERE, "..", "macro_data")
START, END, TC, SPLIT = "2009-03-01", "2026-10-31", 0.0002, "2017-01-01"


def sight():
    txt = open(SNB, encoding="utf-8-sig").read().split("\n\n", 1)[1]
    d = pd.read_csv(io.StringIO(txt), sep=";"); d = d[d.D0 == "GI"].dropna(subset=["Value"]); s = pd.Series(d.Value.astype(float).values, index=pd.to_datetime(d.Date))
    return s[s.index.dayofweek == 4].sort_index()


def fred(n):
    y = pd.read_csv(os.path.join(MD, f"fred_{n}.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); y.index = pd.to_datetime(y.index); return y


def weekly(px, s):
    dl = s.diff(); z = (dl - dl.rolling(52).mean().shift(1)) / dl.rolling(52).std().shift(1); rows = []
    for f in s.index:
        if f < pd.Timestamp(START) or f > pd.Timestamp(END) or not np.isfinite(z.get(f, np.nan)):
            continue
        m0, m1 = f + pd.Timedelta(days=3), f + pd.Timedelta(days=10)   # 公佈嗰個星期一 → 下個星期一
        p0, p1 = px.asof(m0), px.asof(m1)
        if m1 > pd.Timestamp(END) or not (np.isfinite(p0) and np.isfinite(p1)):
            continue
        rows.append((f, float(dl[f]), float(z[f]), p1 / p0 - 1))
    return pd.DataFrame(rows, columns=["d", "dl", "z", "r"]).set_index("d")


def slope(W):
    b, t = HC.nw(np.column_stack([np.ones(len(W)), W.z.values]), W.r.values, lag=4); return float(b[1]), float(t[1])


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    s = sight(); usdchf = fred("DEXSZUS"); eurchf = (fred("DEXUSEU") * usdchf).dropna()
    W = weekly(usdchf, s); b, t = slope(W); A, B = W[W.index < SPLIT], W[W.index >= SPLIT]; ba, ta = slope(A); bb, tb = slope(B)
    sg = np.sign(W.dl); T = (sg * W.r - TC)[sg != 0]; tt = float(T.mean() / T.std(ddof=1) * np.sqrt(len(T))); l3, l12 = T[T.index >= "2023-11-01"], T[T.index >= "2025-11-01"]
    E = weekly(eurchf, s); be, te = slope(E)
    c1 = b > 0 and t >= 2.5; c2 = T.mean() > 0 and tt >= 2.0; c3 = ba > 0 and bb > 0 and bb >= 0.8 * ba; c4 = l3.sum() > 0 and l12.sum() > 0; c5 = be > 0
    ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11063：假設 R64 瑞士央行活期存款一週增加 → 下一週瑞郎繼續弱", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；data.snb.ch 本地銀行活期存款（本機，唔入 repo）；{len(W)} 週（{W.index[0]:%Y-%m}–{W.index[-1]:%Y-%m}）；星期一（FRED 中午價）入、下星期一出；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（z 每 1 單位） | NW t |", "|---|---|---|",
           f"| **USDCHF 全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2016） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2017 起） | {pc(bb)} | {tb:+.2f} |", f"| EURCHF（跨資產） | {pc(be)} | {te:+.2f} |", "",
           f"- 交易關（Δ 正負定方向，扣 0.02%）：{len(T)} 次，每次淨 {pc(T.mean())}（t {tt:+.2f}）；最近 3 年 {pc(l3.sum())}；最近 12 個月 {pc(l12.sum())}",
           f"- (1) 斜率 t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 交易關：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近年：{'✓' if c4 else '✗'}；(5) EURCHF：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
