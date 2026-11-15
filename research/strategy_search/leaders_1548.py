"""[IDEAS #1548–#1550] 換帶頭者（銅、原油、美元指數；黃金做參考），兩段樣本，21 個月內取樣日取中位數。做法同 #1540／#1546。
用法：python3 research/strategy_search/leaders_1548.py → LEADERS_1548.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import direction_1445 as DR     # noqa: E402
import goldlead_oos_1543 as GO  # noqa: E402
import persist_1523 as PS       # noqa: E402
import premia_1453 as PM        # noqa: E402

OUT = os.path.join(HERE, "LEADERS_1548.md")
BLOC = {"黃金": 1, "白銀": 1, "鉑": 1, "鈀": 1, "銅": 1, "AUDUSD": 1, "NZDUSD": 1, "USDCAD": -1}


def run(D, leader, start, end, d):
    idx = pd.bdate_range(min(s.index[0] for s in D.values()), max(s.index[-1] for s in D.values()))
    Pd = pd.DataFrame({n: s.reindex(idx, method="ffill", limit=5) for n, s in D.items()}).shift(d); Vd = pd.DataFrame({n: (s.pct_change().rolling(60).std() * np.sqrt(252)).reindex(idx, method="ffill", limit=5) for n, s in D.items()}).shift(d)
    P = Pd.resample("ME").last(); V = Vd.resample("ME").last(); P = P[P.index <= end]; V = V.reindex(P.index); R = P.pct_change(fill_method=None); R = R.where(R.abs() < 1.0); own = np.sign(P / P.shift(12) - 1)
    if leader == "美元指數":
        g = -own["DXB"].where((own["DXB"].notna()) & (own.index >= "2007-01-01"), own["DXM"]) if "DXB" in own.columns else -own["DXM"]
    else:
        g = own[leader]
    grp = {n: s for n, s in BLOC.items() if n != leader and n in P.columns}; lead = pd.DataFrame({n: g * s for n, s in grp.items()})
    Lr, _ = GO.port(lead, grp, V, R, start); Or, _ = GO.port(own, grp, V, R, start); Or = Or.reindex(Lr.index); a, t, b = GO.ols(Lr, Or); sh = lambda x: float(x.mean() / x.std() * np.sqrt(12))  # noqa: E731
    return a, t, sh(Lr), sh(Or.dropna()), len(Lr)


def block(title, D, leaders, start, end):
    L = [f"## {title}", "", "| 帶頭者 | 月數 | alpha 為正 | alpha 中位數／月 | t 中位數（範圍） | 月尾版本 t | 帶頭 Sharpe 中位數 | 自己訊號 Sharpe 中位數 | 判決 |", "|---|---|---|---|---|---|---|---|---|"]; res = {}
    for ld in leaders:
        A = np.array([run(D, ld, start, end, d) for d in range(21)]); npos = int((A[:, 0] > 0).sum()); mt = float(np.median(A[:, 1])); ms = float(np.median(A[:, 2]))
        v = "成立" if npos >= 17 and mt >= 2.4 else ("唔成立" if (npos <= 13 or mt <= 0) else "弱"); money = v == "成立" and ms >= 0.5; res[ld] = (v, money, npos, mt, ms)
        L.append(f"| {ld}{'（參考）' if ld == '黃金' else ''} | {int(A[0, 4])} | {npos}／21 | {100 * np.median(A[:, 0]):+.3f}% | {mt:+.2f}（{A[:, 1].min():+.2f} 至 {A[:, 1].max():+.2f}） | {A[0, 1]:+.2f} | {ms:.2f} | {np.median(A[:, 3]):.2f} | {v}{'；賺錢合格' if money else ''} |")
    return L + [""], res


def main():
    tk = {n: t for _, n, t, _ in DR.MK}; new = GO.daily_new(); new["原油"] = PM.series(tk["原油"]); old = GO.daily_old(); w = GO.fred("DCOILWTICO"); old["原油"] = w[w > 0]
    new["DXM"] = old["DXM"] = GO.fred("DTWEXM"); new["DXB"] = GO.fred("DTWEXBGS")
    out = ["# #1548–#1550：換帶頭者（銅、原油、美元指數）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；跟隨市場＝商品圈｛黃金、白銀、鉑、鈀、銅、澳元、紐元、加元（反向）｝剔走帶頭者自己；美元指數方向反轉；統計量係 21 個月內取樣日嘅中位數；成立門檻：alpha 為正 ≥ 17／21 而且 t 中位數 ≥ 2.4；只讀研究", ""]
    L1, r1 = block("#1548：2006–2026", new, ["黃金", "銅", "原油", "美元指數"], PS.START, PS.END); L2, r2 = block("#1549：1986–2005", old, ["黃金", "原油", "美元指數"], "1986-01-31", "2005-12-31"); out += L1 + L2
    alive = [k for k, v in r1.items() if k != "黃金" and v[0] == "成立"]; oldok = [k for k, v in r2.items() if k != "黃金" and v[0] == "成立"]
    out += ["## 總結", "", f"- 2006–2026：{'、'.join(alive) + ' 成立' if alive else '三個新帶頭者冇一個成立'}；賺錢合格：{'、'.join(k for k, v in r1.items() if v[1]) or '冇'}", f"- 1986–2005：黃金（參考）{r2['黃金'][0]}；{'、'.join(oldok) + ' 都成立 → 帶頭唔係黃金獨有' if oldok else '原油同美元指數都唔成立 → 舊樣本入面只有黃金有帶頭作用'}", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
