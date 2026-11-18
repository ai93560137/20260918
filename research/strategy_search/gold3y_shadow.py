"""[IDEAS #1745–#1748] 觀察級紙上影子（唔落單）：研究助手 #11108 近 3 年候選 #1214、#1215、#1192（黃金 D1，嚴格 M1 成交）、#1410（日線方向＋H4 RSI(2) 回調，TP 5R；h4wide_1402 引擎，同影子板 _h4）。
規則同成交照原腳本（tsmom_1213.r1214／r1215、pullback_1192.r1192；momo_strict_1157.trade_m1）；只係多咗分開「已平」同「未完（浮動）」。
數據：MT5 M1 存檔（2024-06 起，夠 252 日預熱）接券商 M1（GCS xau/sig/bars/，只讀）。
重疊：同 7 條黃金真倉規則等權組合嘅月度 R 相關（近 3 年回測）——`--corr` 計一次寫入 GOLD3Y_CORR.json；> 0.7 就算前向過關都唔建議另開真倉。
用法：python3 research/strategy_search/gold3y_shadow.py [--corr] → GOLD3Y_SHADOW.md（每日影子前向排程跑；--corr 只喺登記時同滿 12 個月時跑）"""
import datetime as dt
import json
import os
import sys
import warnings

warnings.filterwarnings("ignore")
ARGV = list(sys.argv); sys.argv = sys.argv[:1]
import numpy as np      # noqa: E402
import pandas as pd     # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
sys.path.insert(0, HERE)
import asia_sweep as A          # noqa: E402
import momo_strict_1157 as M    # noqa: E402
import pullback_1192 as PB      # noqa: E402
import tsmom_1213 as TS         # noqa: E402

OUT = os.path.join(HERE, "GOLD3Y_SHADOW.md")
CORR = os.path.join(HERE, "GOLD3Y_CORR.json")
START = "2026-11-19T00:00"
END = "2027-11-19T00:00"
CANDS = [("#1745", "#1214", "12 個月時間序列動量（每月）", TS.r1214, 12, 6),
         ("#1746", "#1215", "SMA20／SMA100 每週再平衡", TS.r1215, 30, 8),
         ("#1747", "#1192", "D1 兩日回調後恢復", PB.r1192, 15, 6),
         ("#1748", "#1410", "日線方向＋H4 RSI(2) 回調、TP 5R（⚠ 長歷史唔合格、輸隨機第 12 百分位、待隨機對照；冇得作真倉候選）", "h4dip", 30, 10)]


def h4dip(d):
    """#1410：h4wide_1402 kind DIP、EXITS X1（同 shadow_board._h4）。→ [(入場 ts, 方向, R, 未完?)]"""
    import h4wide_1402 as H4W
    st, fl, _ = H4W.I.daily(d); E = H4W.Eng(d, st, fl)
    tl = {sg: H4W.I.trig("DIP", q, E.a) for sg, q in ((1, E.b), (-1, H4W.I.neg(E.b)))}
    _, _, tp_r, mb, trail = H4W.EXITS[0]
    cand = np.flatnonzero(E.elig & (((E.st > 0) & tl[1]) | ((E.st < 0) & tl[-1])))
    last = int(E.b["t"][-1])
    return [(int(t0), sg, float(r), int(t1) >= last) for t0, t1, sg, r in E.go(cand, tp_r, mb, trail)]


def load_data():
    import e6s4_forward as ef
    import fit_rules as fr
    hist = A.load("mt5", "2024-06-01", "2026-10-30")
    br = ef.broker_bars(fr.ts_of("2026-10-31"))
    m = br["t"] > hist["t"][-1]
    return {k: np.r_[hist[k], br[k][m]] for k in ("t", "o", "h", "l", "c")}


def trades(fn, d):
    """→ [(入場 ts, 方向, R, 未完?)]：同 M.run_m1 一樣（一次一張），但記低係咪去到最後一根 D1（可能未收）先完。"""
    if fn == "h4dip":
        return h4dip(d)
    cap = {}
    orig = M.run_m1
    M.run_m1 = lambda cx, sigs: cap.update(cx=cx, sigs=sigs) or []
    try:
        fn(d)
    finally:
        M.run_m1 = orig
    cx, out, busy = cap["cx"], [], -1
    last = len(cx.b["c"]) - 1
    for i, sg, risk, tp_r, mb, ex in cap["sigs"]:
        if i <= busy:
            continue
        x = M.trade_m1(cx, i, sg, risk, tp_r, mb, ex)
        if x:
            out.append((x[0], x[1], float(x[2]), x[3] >= last)); busy = x[3]
    return out


def st(r):
    r = np.asarray(r, float)
    if not len(r):
        return {"n": 0}
    w, ls = r[r > 0].sum(), -r[r < 0].sum(); s = mx = 0
    for x in r:
        s = s + 1 if x < 0 else 0; mx = max(mx, s)
    return {"n": len(r), "avg": float(r.mean()), "sum": float(r.sum()), "pf": float(w / ls) if ls > 0 else float("inf"), "streak": mx}


def corr():
    """近 3 年（MT5 2023-01→2026-10）月度 R：候選對 7 條真倉規則各自同等權組合。"""
    import frame_1272 as F
    import h4wide_1402 as H
    import momo_strict_1164 as M3
    import momo_strict_1178 as M5
    import trend_strict_1128 as T
    ms = lambda tr, ri=2: (lambda r: r.groupby(r.index.to_period("M")).sum())(pd.Series([q[ri] for q in tr], index=pd.to_datetime([q[0] for q in tr], unit="s")))  # noqa: E731
    restore = F.OG.patch("gold"); gd = F.RB.load(); cx = F.M3.d1ctx(gd)
    try:
        fr = {r[0]: r for r in [F.BASE] + F.RULES}
        legs = {"942 #1268": ms(F.simulate(cx, fr["#1268e"])), "926 #1300": ms(F.simulate(cx, fr["#1300"])), "940 #1285": ms(F.simulate(cx, fr["#1285"]))}
    finally:
        try:
            restore()
        except Exception:  # noqa: BLE001
            pass
    d = A.load("mt5", "2023-01-01", "2026-10-30")
    tr1114 = [e for e in T.RULES if e[0] == "#1114"][0][2]; H.NRAND = 0; _, _, tr1421, _ = H.work(("MACD", 3))
    legs.update({"933 #1114": ms(tr1114(d)), "937 #1165": ms(M3.r1165(d)), "939 #1178": ms(M5.r1178(d)), "944 #1421": ms(tr1421, 3)})
    _, _, tr1410, _ = H.work(("DIP", 0))
    restore = F.OG.patch("gold")
    try:
        extra = {"#1748": ms(tr1410, 3), "#1314（已喺影子板）": ms(F.simulate(cx, fr["#1314"]))}
    finally:
        try:
            restore()
        except Exception:  # noqa: BLE001
            pass
    P = pd.period_range("2023-01", "2026-10", freq="M")
    Z = pd.DataFrame({k: v.reindex(P).fillna(0.0) for k, v in legs.items()}); port = (Z / Z.std(ddof=1)).mean(axis=1)
    res = {"window": "2023-01→2026-10（MT5，近 3 年回測）", "computed": f"{dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC", "cands": {}}
    for key, idea, _, fn, _, _ in CANDS + [("#1314（已喺影子板）", "#1314", None, None, 0, 0)]:
        s = (extra[key] if key in extra else ms([(a, b, c) for a, b, c in fn(d)])).reindex(P).fillna(0.0)
        res["cands"][key] = {"7 本等權組合": round(float(np.corrcoef(s, port)[0, 1]), 2), **{k: round(float(np.corrcoef(s, Z[k])[0, 1]), 2) for k in Z}}
    json.dump(res, open(CORR, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return res


def main():
    import fit_rules as fr
    if "--corr" in ARGV:
        corr()
    C = json.load(open(CORR, encoding="utf-8")) if os.path.exists(CORR) else None
    d = load_data(); t0, t1 = fr.ts_of(START), fr.ts_of(END); now = dt.datetime.now(dt.timezone.utc)
    out = ["# 觀察級影子：黃金近 3 年候選 #1214／#1215／#1192／#1410（IDEAS #1745–#1748）", "",
           f"- 更新 {now:%Y-%m-%d %H:%M} UTC；M1 到 {dt.datetime.fromtimestamp(int(d['t'][-1]), dt.timezone.utc):%m-%d %H:%M} UTC；前向由 {START} UTC 起（入場時間計）；嚴格 M1 成交、每張扣 0.5 美元；**唔落單**",
           "- 觀察級（研究助手 #11108：Holm／BH 都唔過、似食 2023–26 牛市）：**無論結果都唔可以直接上真倉**；同真倉月度相關 > 0.7 就算過關都唔建議另開真倉", "",
           "| IDEAS | 規則 | 已平 | 平均 | ΣR | PF | 連敗 | 浮動 | 判（目標） | 同 7 本真倉組合相關（近 3 年） |", "|---|---|---|---|---|---|---|---|---|---|"]
    detail = []
    for key, idea, name, fn, need, mstreak in CANDS:
        tr = [x for x in trades(fn, d) if t0 <= x[0] < t1]
        done = [x for x in tr if not x[3]]; opn = [x for x in tr if x[3]]; s = st([x[2] for x in done])
        due = s["n"] >= need or now.timestamp() >= t1
        if not due:
            v = f"未到（{s['n']}／{need}）"
        else:
            v = "前向冇反證（仍係觀察級）" if s["n"] and s["avg"] > 0 and s["pf"] >= 1.2 and s["streak"] <= mstreak else "停記"
        c = C["cands"].get(key, {}) if C else {}
        cs = f"{c['7 本等權組合']:+.2f}（最高單本 {max((v2, k2) for k2, v2 in c.items() if k2 != '7 本等權組合')[1]} {max(v2 for k2, v2 in c.items() if k2 != '7 本等權組合'):+.2f}）" if c else "未計"
        fl = "、".join(f"{'BUY' if x[1] > 0 else 'SELL'} {x[2]:+.2f}R" for x in opn) or "—"
        out.append(f"| {key}（{idea}） | {name} | {s['n']} | {s.get('avg', 0):+.3f}R | {s.get('sum', 0):+.2f} | {s.get('pf', 0):.2f} | {s.get('streak', 0)} | {fl} | {v} | {cs} |" if s["n"] else
                   f"| {key}（{idea}） | {name} | 0 | — | — | — | — | {fl} | {v} | {cs} |")
        detail += [(x[0], key, x[1], x[2], x[3]) for x in tr]
    if C:
        out += ["", f"- 相關窗口：{C['window']}；計於 {C['computed']}（月度 R 按入場月份歸，同 #11085 一樣；長揸嘅單會集中喺入場月，日線框架 #1268／#1300 相關因此偏低）；> 0.7 嘅單本：" +
                ("、".join(f"{k} 對 {k2} {v2:+.2f}" for k, c in C["cands"].items() for k2, v2 in c.items() if v2 > 0.7) or "冇")]
    if detail:
        out += ["", "## 前向逐張", "", "| 入場 UTC | 影子 | 方向 | R | 狀態 |", "|---|---|---|---|---|"]
        out += [f"| {dt.datetime.fromtimestamp(ts, dt.timezone.utc):%m-%d %H:%M} | {k} | {'BUY' if sg > 0 else 'SELL'} | {r:+.2f} | {'未完（浮動）' if o else '已平'} |" for ts, k, sg, r, o in sorted(detail)]
    md = "\n".join(out) + "\n"; print(md); open(OUT, "w", encoding="utf-8").write(md)


if __name__ == "__main__":
    main()
