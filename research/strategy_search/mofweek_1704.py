"""[IDEAS #1704] 假設 H117：日本財務省每週資金流公佈 → 之後一週日經／美元兌日圓。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/mofweek_1704.py → MOFWEEK_1704.md"""
import csv
import datetime as dt
import io
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "MOFWEEK_1704.md")
COST = 0.0003


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def weeks():
    txt = open(os.path.join(HERE, "..", "macro_data", "mof_week_securities.csv"), "rb").read().decode("cp932", errors="ignore"); rows = []; yr = None
    num = lambda s: float(s.replace(",", "").strip())  # noqa: E731
    for r in csv.reader(io.StringIO(txt)):
        if len(r) < 20:
            continue
        m = re.match(r"\s*(?:(\d{4})．)?\s*(\d+)．\s*(\d+)\s*[～~]\s*(?:(\d{4})．)?\s*(\d+)．\s*(\d+)", r[0].replace(" ", ""))
        if not m:
            continue
        if m.group(1):
            yr = int(m.group(1))
        y2 = int(m.group(4)) if m.group(4) else (yr + 1 if int(m.group(5)) < int(m.group(2)) else yr)
        try:
            end = pd.Timestamp(y2, int(m.group(5)), int(m.group(6))); rows.append((end, num(r[14]), num(r[6]) + num(r[3])))
        except Exception:  # noqa: BLE001
            continue
        if m.group(4):
            yr = y2
        elif int(m.group(5)) < int(m.group(2)):
            yr = y2
    return pd.DataFrame(rows, columns=["end", "fin", "jout"]).set_index("end")


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    W = weeks(); out = ["# #1704：假設 H117 日本財務省每週資金流公佈 → 之後一週", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；財務省每週 CSV {W.index[0]:%Y-%m-%d}–{W.index[-1]:%Y-%m-%d}（{len(W)} 週；週六為週結）；公佈＝之後嗰個星期四 8:50 東京；持有＝公佈日收市 → 下一個星期四收市；只讀研究", "",
                        "| 檢驗 | 期間 | 週數 | 順訊號超額（t） | 資金流為正之後 | 為負之後 | 扣成本（t） |", "|---|---|---|---|---|---|---|"]
    res = {}
    for lab, col, tk in (("(A) 外資淨買日股 → 日經", "fin", "^N225"), ("(B) 日本淨買外國證券 → USDJPY", "jout", "JPY=X")):
        s = PM.series(tk); rows = []
        for end, v in W[col].items():
            pub = end + pd.Timedelta(days=5); a = s.index.searchsorted(pub, side="left"); b = s.index.searchsorted(pub + pd.Timedelta(days=7), side="left")
            if a < len(s) and b < len(s) and (s.index[a] - pub).days <= 3 and b > a:
                rows.append((s.index[a], v, s.iloc[b] / s.iloc[a] - 1))
        J = pd.DataFrame(rows, columns=["d", "f", "r"]).set_index("d"); J = J[(J.f != 0) & (J.r.abs() < 0.25)]; mu = J.r.mean(); J["x"] = np.sign(J.f) * (J.r - mu); res[lab] = J
        for pl, lo, hi in (("全期", "2005", "2027"), ("2005–2015", "2005", "2016"), ("2016–2026", "2016", "2027"), ("最近 3 年", "2023-11", "2027")):
            q = J[(J.index >= lo) & (J.index < hi)]; sg = np.sign(J.x.mean())
            out.append(f"| {lab} | {pl} | {len(q)} | {pc(q.x.mean())}（{ts(q.x):+.2f}） | {pc(q.r[q.f > 0].mean())} | {pc(q.r[q.f < 0].mean())} | {pc(sg * q.x.mean() - COST)}（{ts(sg * q.x - COST):+.2f}） |")
        q3 = pd.qcut(J.f, 3, labels=["流出多", "中間", "流入多"]); out.append(f"| {lab} | 劑量 | | " + "、".join(f"{k} {pc(v.mean())}" for k, v in J.r.groupby(q3, observed=True)) + " | | | |")
    ok = []
    for lab, J in res.items():
        a, b = J[J.index < "2016"].x, J[J.index >= "2016"].x; ok.append(abs(ts(J.x)) >= 3 and a.mean() * b.mean() > 0)
    out += ["", f"- 支持：(A) {'✓' if ok[0] else '✗'}；(B) {'✓' if ok[1] else '✗'}", f"- 判決：**{'✅ 有線索（再算賺錢門檻）' if any(ok) else '❌ 冇發現'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
