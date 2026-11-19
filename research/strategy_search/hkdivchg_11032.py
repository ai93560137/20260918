"""[IDEAS #11032] 假設 R33：港股派息增減公佈之後嘅股價漂移（加息股之後 20 日跑贏、減息股跑輸）。
規格同門檻以 IDEAS 預先登記為準（11-17 11:51 UTC），只測一次。
用法：DIV_DIR=<快取> python3 research/strategy_search/hkdivchg_11032.py → HKDIVCHG_11032.md
富途派息公告 CSV 由 GCS 讀（只讀），唔入 repo。"""
import datetime as dt
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H        # noqa: E402  Yahoo 日線
import hkpaydate_11007 as P  # noqa: E402  ann()

OUT = os.path.join(HERE, "HKDIVCHG_11032.md")
COST, HOLD, SPLIT = 0.0035, 20, "2021-07-01"


def declared(s):
    """常規現金息（公佈貨幣）：逐段睇，跳過「相當於」同「特別息」同實物；回傳（類別, 貨幣, 金額）。"""
    tot, cur, lab = 0.0, None, None
    for seg in re.split(r"[;；]", str(s)):
        if not seg or seg.startswith("相") or "特别" in seg or "特別" in seg or "实物" in seg or "實物" in seg:
            continue
        m = re.match(r"\s*(.*?)息\s*(\d+\.?\d*)\s*(港元|人民币|人民幣|美元)", seg)
        if not m:
            continue
        c = m.group(3).replace("幣", "币")
        if cur is None:
            cur, lab = c, m.group(1)
        if c == cur:
            tot += float(m.group(2))
    return lab, cur, tot


def events():
    A = P.ann(); A = A[A.pub_date.astype(str).str.match(r"\d{4}/\d{2}/\d{2}")].copy(); A["pub"] = pd.to_datetime(A.pub_date)
    A[["lab", "cur", "amt"]] = A.statement.apply(lambda s: pd.Series(declared(s))); A = A[(A.amt > 0)].sort_values(["code", "pub"])
    rows = []
    for (code, lab), g in A.groupby(["code", "lab"]):
        g = g.drop_duplicates("pub")
        for i in range(1, len(g)):
            a, b = g.iloc[i - 1], g.iloc[i]
            if 300 <= (b.pub - a.pub).days <= 430 and a.cur == b.cur:
                rows.append((code[-4:], b.pub, b.amt / a.amt - 1))
    E = pd.DataFrame(rows, columns=["c4", "pub", "chg"]); return E[(E["pub"] >= "2016-01-01") & (E["pub"] <= "2026-09-30")]


def clus_t(x, key):
    g = x.groupby(key).mean(); return float(g.mean() / g.std(ddof=1) * np.sqrt(len(g))) if len(g) > 8 else float("nan")


def diff_t(E, col):
    """加息 − 減息，按公告月份聚合：每月（有兩組先計）差值嘅 t。"""
    E = E.dropna(subset=[col]); m = E["pub"].dt.to_period("M")
    u = E[E.grp == 1].groupby(m)[col].mean(); d = E[E.grp == -1].groupby(m)[col].mean(); x = (u - d).dropna()
    return float(E[E.grp == 1][col].mean() - E[E.grp == -1][col].mean()), float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 else float("nan"), len(x)


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    E = events(); hc, _ = H.fetch("^HSI"); out_rows = []
    for c4, g in E.groupby("c4"):
        try:
            c, dv = H.fetch(c4 + ".HK")
        except Exception as exc:  # noqa: BLE001
            print("冇數據", c4, str(exc)[:60]); continue
        idx = c.index
        for _, e in g.iterrows():
            r = {}
            for lag in (1, 2):
                k = idx.searchsorted(e["pub"], side="right") + lag - 1   # 公告日之後第 lag 個交易日
                if k + HOLD >= len(idx) or (idx[k] - e["pub"]).days > 7 + lag:
                    r[lag] = np.nan; continue
                d0, d1 = idx[k], idx[k + HOLD]; div = float(dv[(dv.index > d0) & (dv.index <= d1)].sum()) if len(dv) else 0.0
                h0, h1 = hc.asof(d0), hc.asof(d1); x = (c.iloc[k + HOLD] + div) / c.iloc[k] - 1 - (h1 / h0 - 1)
                r[lag] = x if abs(x) < 0.6 else np.nan
            out_rows.append((c4, e["pub"], e.chg, r[1], r[2]))
    E = pd.DataFrame(out_rows, columns=["c4", "pub", "chg", "x1", "x2"]).dropna(subset=["x1"]).sort_values("pub")
    E["grp"] = np.where(E.chg >= 0.05, 1, np.where(E.chg <= -0.05, -1, 0))
    A, B = E[E["pub"] < SPLIT], E[E["pub"] >= SPLIT]
    d, t, n = diff_t(E, "x1"); dA, tA, _ = diff_t(A, "x1"); dB, tB, _ = diff_t(B, "x1"); d2, t2, _ = diff_t(E, "x2")
    U = E[E.grp == 1].copy(); U["net"] = U.x1 - COST; mk = U["pub"].dt.to_period("M"); tU = clus_t(U.net, mk)
    l3, l12 = U[U["pub"] >= "2023-11-01"].net, U[U["pub"] >= "2025-11-01"].net
    c1 = d > 0 and t >= 2.5; c2 = dA > 0 and dB > 0 and dB >= 0.8 * dA; c3 = U.net.mean() > 0 and tU >= 2.5 and l3.sum() > 0 and l12.sum() > 0; c4_ = d2 > 0
    ok = c1 and c2 and c3 and c4_
    out = ["# #11032：假設 R33 港股派息增減公佈之後嘅股價漂移", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；富途派息公告（恒指成分股 {E.c4.nunique()} 隻、{len(E)} 次有上年同期可比嘅公告）；Δ＝常規現金息對上年同類；入場＝公告後第一個交易日收市，持 {HOLD} 日；超額＝股票總回報 − 恒指；只讀研究，只測一次；名單係而家嘅成分股（存活者偏差）", "",
           "| 組 | 次數 | 平均超額 | 中位 | 為正 |", "|---|---|---|---|---|"]
    for lab, g in (("加息（Δ ≥ +5%）", E[E.grp == 1]), ("持平", E[E.grp == 0]), ("減息（Δ ≤ −5%）", E[E.grp == -1])):
        out.append(f"| {lab} | {len(g)} | {pc(g.x1.mean())} | {pc(g.x1.median())} | {100 * (g.x1 > 0).mean():.0f}% |")
    out += ["", f"- 加息 − 減息：{pc(d)}（按月聚合 t {t:+.2f}，{n} 個月）；前半 {pc(dA)}（t {tA:+.2f}）、後半 {pc(dB)}（t {tB:+.2f}）；遲一日入場 {pc(d2)}（t {t2:+.2f}）",
            f"- 可交易口徑（買加息股、沽恒指，扣 {100 * COST:.2f}%）：每次淨 {pc(U.net.mean())}（按月聚合 t {tU:+.2f}）；最近 3 年合計 {pc(l3.sum())}（{len(l3)} 次）、最近 12 個月 {pc(l12.sum())}（{len(l12)} 次）",
            f"- (1) 差值 > 0、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 可交易口徑：{'✓' if c3 else '✗'}；(4) 遲一日同號：{'✓' if c4_ else '✗'}",
            "- 按年（加息組淨超額平均／次數）：" + "、".join(f"{y} {pc(g.mean())}（{len(g)}）" for y, g in U.net.groupby(U['pub'].dt.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
