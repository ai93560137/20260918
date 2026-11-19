"""[IDEAS #1749] 觀察級紙上影子（唔落單）：黃金 Larry Williams 波幅突破（#1037，batch_1037.r1037 原封不動）。
研究助手 #11110：近 3 年 640 筆 +0.217R（t 2.69），隨機對照超額 t 2.84；長歷史 2015–22 −0.030R（高波幅環境限定？）。
數據：MT5 M1 存檔接券商 M1（GCS xau/sig/bars/，只讀）。今日（UTC）未完嘅單列浮動，唔計入判。
用法：python3 research/strategy_search/wb1037_shadow.py [--corr] → WB1037_SHADOW.md（每日影子前向排程跑；--corr 只喺登記同到期時跑）"""
import datetime as dt
import json
import os
import sys

ARGV = list(sys.argv); sys.argv = sys.argv[:1]
import numpy as np      # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
sys.path.insert(0, HERE)
import batch_1037 as B          # noqa: E402
import gold3y_shadow as G       # noqa: E402

OUT = os.path.join(HERE, "WB1037_SHADOW.md")
CORR = os.path.join(HERE, "WB1037_CORR.json")
START, END, NEED = "2026-11-19T00:00", "2027-02-19T00:00", 30
REF_RANGE = "2023-11-01"      # 回測近 3 年日幅中位數由呢日起計（對比波幅有冇回落）


def day_ranges(d):
    t = d["t"]; day = t // 86400; u, idx = np.unique(day, return_index=True); ends = np.r_[idx[1:], len(t)]
    return u, np.array([d["h"][a:b].max() - d["l"][a:b].min() for a, b in zip(idx, ends)]), ends - idx


def main():
    import fit_rules as fr
    if "--corr" in ARGV:
        G.CANDS = [("#1749", "#1037", "波幅突破", B.r1037, NEED, 0)]; G.CORR = CORR; G.corr()
    C = json.load(open(CORR, encoding="utf-8"))["cands"]["#1749"] if os.path.exists(CORR) else None
    d = G.load_data(); t0, t1 = fr.ts_of(START), fr.ts_of(END); now = dt.datetime.now(dt.timezone.utc)
    last_day = int(d["t"][-1]) // 86400
    tr = [(ts, sg, r, ts // 86400 == last_day) for ts, sg, r in B.r1037(d) if t0 <= ts < t1]
    done = [x for x in tr if not x[3]]; opn = [x for x in tr if x[3]]
    s = G.st([x[2] for x in done]); L = [x[2] for x in done if x[1] > 0]; S = [x[2] for x in done if x[1] < 0]
    due = s["n"] >= NEED or now.timestamp() >= t1
    if not due:
        v = f"未到（{s['n']}／{NEED}，或 {END[:10]}）"
    else:
        v = "前向冇反證（仍係觀察級）" if s["n"] and s["avg"] > 0 and (not L or np.mean(L) >= 0) and (not S or np.mean(S) >= 0) else "停記"
    u, rg, n = day_ranges(d); full = n >= 300
    ref = np.median(rg[full & (u >= fr.ts_of(REF_RANGE) // 86400) & (u < t0 // 86400)])
    fw = rg[full & (u >= t0 // 86400) & (u < last_day)]
    pc = lambda x: f"{np.mean(x):+.3f}R（{len(x)}）" if len(x) else "—"  # noqa: E731
    out = ["# 觀察級影子：黃金 Larry Williams 波幅突破（IDEAS #1749，#1037）", "",
           f"- 更新 {now:%Y-%m-%d %H:%M} UTC；M1 到 {dt.datetime.fromtimestamp(int(d['t'][-1]), dt.timezone.utc):%m-%d %H:%M} UTC；前向由 {START} UTC 起；每張扣 0.5 美元；**唔落單**",
           "- 規則：每個 UTC 日開市價 ± 0.5×前一日高低幅，M1 先穿邊跟邊；SL＝當日開市價；當日最後一根收市平（冇止賺）",
           "- 觀察級：研究助手唔建議真倉；長歷史 2015–22 每張 −0.030R，好可能係高波幅環境限定。**無論結果都唔可以直接上真倉**", "",
           f"## 前向：已平 {s['n']} 筆" + (f"；平均 {s['avg']:+.3f}R、ΣR {s['sum']:+.2f}、PF {s['pf']:.2f}、連敗 {s['streak']}" if s["n"] else "") + f"；判：{v}", "",
           f"- 做多 {pc(L)}；做淡 {pc(S)}",
           "- 今日未完（浮動）：" + ("、".join(f"{'BUY' if x[1] > 0 else 'SELL'} {x[2]:+.2f}R" for x in opn) or "—"),
           f"- 日幅中位數：前向 {np.median(fw):.1f} 美元（{len(fw)} 日）對回測近 3 年 {ref:.1f} 美元" if len(fw) else f"- 日幅中位數：回測近 3 年 {ref:.1f} 美元；前向未有完整日",
           "- 同 7 本真倉等權組合月度相關（近 3 年回測）：" + (f"{C['7 本等權組合']:+.2f}（最高單本 {max((v2, k2) for k2, v2 in C.items() if k2 != '7 本等權組合')[1]} {max(v2 for k2, v2 in C.items() if k2 != '7 本等權組合'):+.2f}）" if C else "未計"), ""]
    if tr:
        out += ["| 入場 UTC | 方向 | R | 狀態 |", "|---|---|---|---|"]
        out += [f"| {dt.datetime.fromtimestamp(ts, dt.timezone.utc):%m-%d %H:%M} | {'BUY' if sg > 0 else 'SELL'} | {r:+.2f} | {'未完（浮動）' if o else '已平'} |" for ts, sg, r, o in tr[-30:][::-1]]
    md = "\n".join(out) + "\n"; print(md); open(OUT, "w", encoding="utf-8").write(md)


if __name__ == "__main__":
    main()
