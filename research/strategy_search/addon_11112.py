"""[IDEAS #11112] 研究 #1268 真倉（942）嘅加倉規則：加倉係咪改善風險回報，定只係加大注碼。規格同判準以 IDEAS 預先登記為準（11-18 22:16 UTC），只測一次。
引擎：frame_1272.simulate（同 #1268 真倉同一套日線框架；加倉張數會當獨立交易回傳，每張 1R、原成本）。
用法：python3 research/strategy_search/addon_11112.py → ADDON_11112.md"""
import datetime as dt
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import frame_1272 as F   # noqa: E402

OUT = os.path.join(HERE, "ADDON_11112.md")


def monthly(tr, idx):
    s = pd.Series([q[2] for q in tr], index=pd.to_datetime([q[0] for q in tr], unit="s"))
    return s.groupby(s.index.to_period("M")).sum().reindex(idx).fillna(0.0)


def met(m):
    eq = m.cumsum(); dd = float((eq - eq.cummax()).min()); sh = float(m.mean() / m.std(ddof=1) * np.sqrt(12)) if m.std() > 0 else 0.0
    return dict(mean=float(m.mean()), sh=sh, dd=dd, tot=float(m.sum()), rd=float(m.sum() / -dd) if dd < 0 else float("inf"), worst=float(m.min()))


def main():
    restore = F.OG.patch("gold")
    try:
        cx = F.M3.d1ctx(F.RB.load()); rules = {r[0]: r for r in F.RULES}
        T = {"A": F.simulate(cx, F.BASE)}
        for k in ("#1312", "#1313", "#1314"):
            T[k] = F.simulate(cx, rules[k])
    finally:
        try:
            restore()
        except Exception:  # noqa: BLE001
            pass
    allts = [q[0] for v in T.values() for q in v]; idx = pd.period_range(pd.to_datetime(min(allts), unit="s").to_period("M"), "2026-10", freq="M")
    M = {k: monthly(v, idx) for k, v in T.items()}; M["C"] = 2 * M["A"]
    wins = {"全期": idx, "前半（–2000）": idx[idx <= pd.Period("2000-12", "M")], "後半（2001 起）": idx[idx >= pd.Period("2001-01", "M")],
            "最近 10 年（2016-11 起）": idx[idx >= pd.Period("2016-11", "M")], "最近 3 年（2023-11 起）": idx[idx >= pd.Period("2023-11", "M")]}
    names = {"A": "#1268 單張（真倉 942 口徑）", "#1312": "＋#1312 賺 1×ATR 加一張", "#1313": "＋#1313 賺 2×ATR 加一張", "#1314": "＋#1314 破 20 日新高加一張", "C": "對照：#1268 一開始兩張"}
    R = {w: {k: met(M[k].reindex(ix)) for k in M} for w, ix in wins.items()}
    out = ["# #11112：#1268 真倉加倉規則研究", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；frame_1272 日線引擎；月度 R（按入場月份）{idx[0]}–{idx[-1]}；每張 1R、原成本；只讀研究，只測一次", "",
           f"- 張數：A {len(T['A'])}、#1312 {len(T['#1312'])}、#1313 {len(T['#1313'])}、#1314 {len(T['#1314'])}（加倉版本＝基準張＋加倉張）", ""]
    for w in wins:
        out += [f"## {w}", "", "| 組 | 每月平均 R | 年化 Sharpe | 最大回撤 R | 總 R | 總 R ÷ 最大回撤 | 最差單月 |", "|---|---|---|---|---|---|---|"]
        for k in ("A", "#1312", "#1313", "#1314", "C"):
            r = R[w][k]; out.append(f"| {names[k]} | {r['mean']:+.3f} | {r['sh']:.2f} | {r['dd']:.1f} | {r['tot']:+.1f} | {r['rd']:.2f} | {r['worst']:+.1f} |")
        out.append("")
    out += ["## 判決（預先登記判準）", ""]
    for k in ("#1312", "#1313", "#1314"):
        f, a = R["全期"][k], R["全期"]["A"]; c = R["全期"]["C"]
        g1 = f["sh"] >= a["sh"]; g2 = f["rd"] >= 1.10 * a["rd"] and f["rd"] >= c["rd"]
        g3 = all(R[h][k]["sh"] >= R[h]["A"]["sh"] and R[h][k]["rd"] >= 1.10 * R[h]["A"]["rd"] and R[h][k]["rd"] >= R[h]["C"]["rd"] for h in ("前半（–2000）", "後半（2001 起）"))
        g4 = all(R[h][k]["rd"] >= R[h]["A"]["rd"] for h in ("最近 10 年（2016-11 起）", "最近 3 年（2023-11 起）"))
        ok = g1 and g2 and g3 and g4; rho = float(np.corrcoef(M[k], M["A"])[0, 1])
        out.append(f"- {names[k]}：(1) Sharpe {'✓' if g1 else '✗'}；(2) 總÷回撤 ≥ A×1.1 同 ≥ 兩張對照 {'✓' if g2 else '✗'}；(3) 前後半 {'✓' if g3 else '✗'}；(4) 近 10 年／3 年 {'✓' if g4 else '✗'} → **{'✅ 過（改良提案）' if ok else '❌ 唔過'}**；同 A 月度相關 {rho:+.2f}")
    out.append("")
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
