"""[IDEAS #1729] 10 條合格黃金框架策略＋基準 #1268 喺跌市嘅表現。跌市定義同判斷標準以 IDEAS 預先登記為準（11-16 UTC）。
用法：python3 research/strategy_search/bear_1729.py [--m1] → BEAR_1729.md（--m1 加跑新黃金 2010–2026 M1 嚴格版覆核）"""
import datetime as dt
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
M1 = "--m1" in sys.argv; sys.argv = sys.argv[:1]
import frame_1272 as FR   # noqa: E402

OUT = os.path.join(HERE, "BEAR_1729.md")
PASS = ["#1273", "#1285", "#1290", "#1299", "#1300", "#1304", "#1307", "#1310", "#1314", "#1320"]
LIVE = {"#1300": "真倉 926", "#1285": "真倉 940", "#1268e": "真倉 942"}
D3_OLD = [("1980-02-01", "1985-02-28"), ("1996-02-01", "2001-03-31")]; D3_NEW = [("2011-09-01", "2015-12-31"), ("2022-03-01", "2022-10-31")]
TOPS = ["1980-01-21", "2011-09-06", "2020-08-06", "2022-03-08"]
D = lambda s: int(dt.datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp())  # noqa: E731


def stat(tr):
    r = np.array([x[2] for x in tr], float)
    if not len(r):
        return "0 張"
    w, ls = r[r > 0].sum(), -r[r < 0].sum(); pf = w / ls if ls else 99.0; cum = np.cumsum(r); dd = float((np.maximum.accumulate(np.r_[0, cum]) - np.r_[0, cum]).max())
    run = best = 0
    for v in r:
        run = run + 1 if v < 0 else 0; best = max(best, run)
    return f"{len(r)} 張 {r.mean():+.2f}R PF {pf:.2f} 連蝕 {best} 回落 {dd:.1f}R"


def avg(tr):
    return float(np.mean([x[2] for x in tr])) if tr else float("nan")


def inp(tr, periods):
    return [x for x in tr if any(D(a) <= x[0] <= D(b) + 86399 for a, b in periods)]


def main():
    restore = FR.OG.patch("gold"); gd = FR.RB.load(); cx = FR.M3.d1ctx(gd); b = cx.b; t = np.asarray(b["t"]); c = np.asarray(b["c"], float)
    hi = np.array([c[max(0, i - 755):i + 1].max() for i in range(len(c))]); dd20 = {int(tt) // 86400 for tt, cc, hh in zip(t, c, hi) if cc <= 0.8 * hh}
    k26 = [i for i in range(len(t)) if D("2026-01-01") <= t[i] <= D("2026-01-31") + 86399]; top26 = int(t[k26[int(np.argmax(c[k26]))]]) if k26 else None
    rules = [FR.BASE] + [r for r in FR.RULES if r[0] in PASS]; res = {}
    try:
        for rule in rules:
            res[rule[0]] = [x for x in FR.simulate(cx, rule) if FR.OG.year(x[0]) >= 1975]; print(rule[0], len(res[rule[0]]), flush=True)
    finally:
        restore()
    is_d2 = lambda x: (int(x[0]) // 86400) in dd20 or (int(x[0]) // 86400 - 1) in dd20 or (int(x[0]) // 86400 - 3) in dd20  # noqa: E731（入場喺訊號日之後一根）
    L = ["# #1729：10 條合格黃金框架策略＋基準 #1268 喺跌市嘅表現", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；日線引擎（同 #1272 一樣扣成本），1975–2026；按入場日分類；回落＝按入場次序累計 R 嘅最大回落；只讀研究",
         f"- 金價 2026 年 1 月最高收市日：{dt.datetime.fromtimestamp(top26, dt.timezone.utc):%Y-%m-%d}" if top26 else "", "- 對應真倉：926＝#1300、940＝#1285、942＝#1268 基準；937 spike、939 kelt、944 h4macd 未包", "",
         "## 1. 全期、做多腿、做空腿（D1＝收市低過 SMA200 先會做空）", "", "| 規則 | 全期 | 做多腿 | 做空腿（D1） |", "|---|---|---|---|"]
    nm = {r[0]: r[2] for r in rules}
    for k, tr in res.items():
        L.append(f"| {k} {nm[k]}{'（' + LIVE[k] + '）' if k in LIVE else ''} | {stat(tr)} | {stat([x for x in tr if x[1] > 0])} | {stat([x for x in tr if x[1] < 0])} |")
    L += ["", "## 2. D2：入場時金價已由三年高位回落 ≥ 20%", "", "| 規則 | D2 入面 | D2 以外 |", "|---|---|---|"]
    for k, tr in res.items():
        L.append(f"| {k} | {stat([x for x in tr if is_d2(x)])} | {stat([x for x in tr if not is_d2(x)])} |")
    L += ["", "## 3. D3：金價熊市期（寫死）", "", "| 規則 | 舊黃金熊市 1980-02–1985-02＋1996-02–2001-03 | 其中做空腿 | 新黃金熊市 2011-09–2015-12＋2022-03–2022-10 | 其中做空腿 | D3 以外 | 判斷 |", "|---|---|---|---|---|---|---|"]; verdict = {}
    for k, tr in res.items():
        o, n = inp(tr, D3_OLD), inp(tr, D3_NEW); os_, ns_ = [x for x in o if x[1] < 0], [x for x in n if x[1] < 0]; ids = {id(x) for x in o + n}; rest = [x for x in tr if id(x) not in ids]
        steady = avg(o) > 0 and avg(n) > 0 and avg(os_) > 0 and avg(ns_) > 0; bull = (avg(o) <= 0 or avg(n) <= 0) and avg(rest) > 0; verdict[k] = "跌市穩陣" if steady else ("靠升市" if bull else "中間")
        L.append(f"| {k} | {stat(o)} | {stat(os_)} | {stat(n)} | {stat(ns_)} | {stat(rest)} | **{verdict[k]}** |")
    L += ["", "## 4. 升轉跌：大頂之後 183 日內入場嘅單（合計 R／張數／最差累計回落）", "", "| 規則 | " + " | ".join(TOPS) + (" | 2026 年 1 月頂之後（參考） |" if top26 else " |"), "|---|" + "---|" * (len(TOPS) + (1 if top26 else 0))]
    for k, tr in res.items():
        cells = []
        for tp in [D(x) for x in TOPS] + ([top26] if top26 else []):
            w = [x for x in tr if tp < x[0] <= tp + 183 * 86400]; r = np.array([x[2] for x in w]); cum = np.cumsum(r) if len(r) else np.array([0.0])
            cells.append(f"{r.sum():+.1f}R／{len(r)} 張／回落 {float((np.maximum.accumulate(np.r_[0, cum]) - np.r_[0, cum]).max()):.1f}R（多 {sum(1 for x in w if x[1] > 0)}、空 {sum(1 for x in w if x[1] < 0)}）")
        L.append(f"| {k} | " + " | ".join(cells) + " |")
    L += ["", "## 5. 小結", "", "- 跌市穩陣：" + ("、".join(k for k, v in verdict.items() if v == "跌市穩陣") or "冇"), "- 靠升市：" + ("、".join(k for k, v in verdict.items() if v == "靠升市") or "冇"), "- 中間：" + ("、".join(k for k, v in verdict.items() if v == "中間") or "冇"), ""]
    if M1:
        data = [FR.A.load(src, a_, b_) for _, src, a_, b_ in FR.SEGS]; cxs = [FR.M3.d1ctx(d) for d in data]
        L += ["## 6. 新黃金 2010–2026 M1 嚴格版覆核", "", "| 規則 | 全部 | 做空腿 | 熊市期 2011-09–2015-12＋2022-03–2022-10 | 其中做空腿 |", "|---|---|---|---|---|"]
        for rule in rules:
            tr = sorted(x for cxn in cxs for x in FR.simulate(cxn, rule)); n = inp(tr, D3_NEW)
            L.append(f"| {rule[0]} | {stat(tr)} | {stat([x for x in tr if x[1] < 0])} | {stat(n)} | {stat([x for x in n if x[1] < 0])} |"); print("M1", rule[0], flush=True)
        L.append("")
    open(OUT, "w").write("\n".join(x for x in L if x is not None) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
