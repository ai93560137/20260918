"""[IDEAS #1655] 假設 H68：週末比特幣走勢 → 星期一美股指數 CFD。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/btcwk_1655.py → BTCWK_1655.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_1597 as SC  # noqa: E402

OUT = os.path.join(HERE, "BTCWK_1655.md")
COST = 0.0002


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    b = SC.load("BTCUSD"); sat = b[b.index.dayofweek == 5]; nsat = sat.groupby(sat.index.normalize()).count()
    wk = lambda idx: (idx - pd.Timedelta(hours=21)).tz_localize(None).to_period("W-THU")  # noqa: E731  星期五 21:00 起計新一週
    m = ((b.index.dayofweek == 4) & (b.index.hour >= 21)) | (b.index.dayofweek == 5) | ((b.index.dayofweek == 6) & (b.index.hour < 21)); g = b[m]; S = g.groupby(wk(g.index)).sum(); cnt = g.groupby(wk(g.index)).count(); S = S[cnt >= 40]
    out = ["# #1655：假設 H68 週末比特幣走勢 → 星期一美股指數 CFD", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時（買入價，棒內回報合計）；訊號＝星期五 21:00 至星期日 21:00 UTC 比特幣回報正負號（|回報| < 0.5% 唔做）；目標＝開市後第二個鐘起至星期一 20:00 UTC；有齊 ≥ 40 個鐘嘅週末 {len(S)} 個（星期六每日中位 {int(nsat.median())} 個鐘）；只讀研究", "",
           "| 目標 | 期間 | 週數 | 順方向回報（t） | 勝率 | 扣成本（t） | 訊號為正／為負時指數平均 |", "|---|---|---|---|---|---|---|"]
    V = {}
    for n, sym in (("納指 CFD", "USATECHIDXUSD"), ("標普 CFD", "USA500IDXUSD")):
        x = SC.load(sym); k = wk(x.index); df = pd.DataFrame({"r": x.values, "w": k, "dow": x.index.dayofweek, "h": x.index.hour}, index=x.index)
        df = df[(df.dow == 6) | ((df.dow == 0) & (df.h < 20))]; first = df.groupby("w").cumcount() == 0; T = df[~first].groupby("w").r.sum(); c = df.groupby("w").r.count(); T = T[c >= 15]
        J = pd.concat([S.rename("s"), T.rename("t")], axis=1).dropna(); J = J[J.s.abs() >= 0.005]; J["x"] = np.sign(J.s) * J.t; J.index = J.index.end_time; V[n] = J
        for lab, lo, hi in (("2017–2019（對照）", "2017", "2020"), ("2020–2026", "2020", "2027"), ("2020–2022", "2020", "2023"), ("2023–2026", "2023", "2027"), ("最近 2 年", "2024-11", "2027")):
            q = J[(J.index >= lo) & (J.index < hi)]
            if len(q) < 20:
                continue
            out.append(f"| {n} | {lab} | {len(q)} | {pc(q.x.mean())}（{ts(q.x):+.2f}） | {100 * (q.x > 0).mean():.0f}% | {pc(q.x.mean() - COST)}（{ts(q.x - COST):+.2f}） | {pc(q.t[q.s > 0].mean())}／{pc(q.t[q.s < 0].mean())} |")
    J = V["納指 CFD"]; a = J[(J.index >= "2020") & (J.index < "2023")].x; b2 = J[J.index >= "2023"].x; al = J[J.index >= "2020"].x; l2 = J[J.index >= "2024-11"].x
    sup = al.mean() > 0 and ts(al) >= 3 and a.mean() > 0 and b2.mean() > 0; strg = b2.mean() >= a.mean(); mon = sup and (al - COST).mean() > 0 and ts(al - COST) >= 2 and (l2 - COST).mean() > 0
    out += ["", f"- 支持 {'✓' if sup else '✗'}；加強 {'✓' if strg else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 有發現（只出影子提案）' if (sup and mon) else ('❌ 證偽' if al.mean() <= 0 else '❌ 冇發現')}**",
            "- 開市跳空同訊號嘅關係計唔到（每小時數據只有棒內回報，冇跨棒價格），所以冇報。", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
