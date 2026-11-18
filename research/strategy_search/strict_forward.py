"""[IDEAS #1741] 嚴格成交口徑前向：#1017 rev60 E6S4、#1011 50 美元整數關口 E6S4（券商 M1，唔落單、唔寫 GCS）。
訊號同原規則一樣（batch_1015.r1017、round_e6s4.run），只改成交：成交嗰一分鐘只判止蝕，止賺由下一分鐘起先計；同一分鐘止蝕止賺都掂當止蝕。
用法：python3 research/strategy_search/strict_forward.py → STRICT_FORWARD.md（每日同影子前向一齊跑）"""
import datetime as dt
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
sys.path.insert(0, HERE)
import asia_sweep as A          # noqa: E402
import ai_entry_forward as af   # noqa: E402
import fit_rules as fr          # noqa: E402

OUT = os.path.join(HERE, "STRICT_FORWARD.md")
START = "2026-11-19T00:00"      # 前向（判）由呢度起
OLD = "2026-11-08T23:00"        # 舊前向開始：只參考，唔計入判


def sim_strict(d, ts, side, entry, sl, tp, lo=None, hi=None):
    """af.sim 嘅嚴格版（同 obs_rerun_e6s4.strict）。"""
    t, o, h, l = d["t"], d["o"], d["h"], d["l"]; sgn = 1 if side == "BUY" else -1
    lo = entry if lo is None else lo; hi = entry if hi is None else hi
    a = int(np.searchsorted(t, ts)); fi = None
    for j in range(a, len(t)):
        if t[j] - ts > af.TTL:
            break
        if l[j] <= hi + af.TOL and h[j] >= lo - af.TOL:
            near = hi if sgn > 0 else lo
            fill = min(o[j], max(near, l[j])) if sgn > 0 else max(o[j], min(near, h[j])); fi = j; break
    if fi is None:
        return None
    risk = abs(fill - sl) if lo == hi else abs((lo + hi) / 2 - sl)
    for j in range(fi, len(t)):
        if t[j] - t[fi] > af.HORIZON:
            return None
        if (l[j] <= sl) if sgn > 0 else (h[j] >= sl):
            return (sgn * (sl - fill) - af.COST) / risk
        if j > fi and ((h[j] >= tp) if sgn > 0 else (l[j] <= tp)):
            return (sgn * (tp - fill) - af.COST) / risk
    return None


def simulate_strict(mats, E, Z, S, RT):
    """fr.simulate 嘅嚴格版：止賺只計成交之後嗰啲分鐘。"""
    O, H, L, T = mats
    m = O.shape[0]
    if m == 0:
        return np.array([])
    mid = -E; lo, hi = mid - Z, mid + Z; sl = mid - S; tp = mid + RT * S
    fm = (L <= hi + fr.TOL) & (H >= lo - fr.TOL) & (T <= fr.TTL)
    has = fm.any(axis=1); f = fm.argmax(axis=1); rows = np.arange(m)
    fill = np.minimum(O[rows, f], np.maximum(hi, L[rows, f]))
    cols = np.arange(O.shape[1])[None, :]
    slh = (L <= sl) & (cols >= f[:, None]); tph = (H >= tp) & (cols > f[:, None])
    s_any, t_any = slh.any(axis=1), tph.any(axis=1)
    si = np.where(s_any, slh.argmax(axis=1), 10**9); ti = np.where(t_any, tph.argmax(axis=1), 10**9)
    done = has & (s_any | t_any); ex = np.where(si <= ti, sl, tp)
    return np.where(done, (ex - fill - fr.COST) / S, np.nan)


def trades(d):
    """→ {名: (嚴格成交, 舊口徑成交)}，每張 (ts, side, R)。"""
    import batch_1015 as B
    import round_e6s4 as RE
    out = {}
    for name, fn, attr, mod in (("#1017 rev60", B.r1017, "simulate", fr), ("#1011 整數關口", RE.run, "sim", af)):
        orig = getattr(mod, attr)
        old = fn(d)
        setattr(mod, attr, simulate_strict if attr == "simulate" else sim_strict)
        try:
            new = fn(d)
        finally:
            setattr(mod, attr, orig)
        out[name] = (new, old)
    return out


def judge(st):
    ok = {"①≥30張": st["n"] >= 30, "②平均≥+0.10R且PF≥1.3": st["n"] > 0 and (st["avg"] or 0) >= 0.10 and (st["pf"] or 0) >= 1.3,
          "③連敗≤6": st["n"] == 0 or st["streak"] <= 6}
    if not ok["①≥30張"]:
        v = "未夠張數"
    elif all(ok.values()):
        v = "前向冇反證（嚴格回測負，唔可以提上真倉）"
    elif st["avg"] is not None and st["avg"] <= 0:
        v = "平均 ≤ 0 → 停記、IDEAS 改 ☠️"
    else:
        v = "唔達標"
    return ok, v


def main():
    import e6s4_forward as ef
    t_old, t0 = fr.ts_of(OLD), fr.ts_of(START)
    d = ef.broker_bars(t_old)
    T = trades(d)
    out = ["# 嚴格成交口徑前向：#1017 rev60、#1011 整數關口（IDEAS #1741）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；券商 XAUUSD M1 到 {dt.datetime.fromtimestamp(int(d['t'][-1]), dt.timezone.utc):%m-%d %H:%M} UTC；**前向由 {START} UTC 起計判**；唔落單",
           "- 嚴格成交：成交嗰一分鐘只判止蝕，止賺由下一分鐘起；同一分鐘止蝕止賺都掂當止蝕。每張扣 0.5 美元",
           "- 觀察級：嚴格版回測為負（規則 8 第 4 關未過），**無論結果都唔可以提上真倉**。舊前向（`REV60_FORWARD.md`、`ROUND_FORWARD.md`）係偏差口徑，唔作判決", ""]
    for name, (new, old) in T.items():
        fw = [x for x in new if x[0] >= t0]; st = A.stats([x[2] for x in fw]); ok, v = judge(st)
        so = A.stats([x[2] for x in new if x[0] >= t_old]); oo = A.stats([x[2] for x in old if x[0] >= t_old])
        out += [f"## {name}", "", f"- **前向（{START[:10]} 起，嚴格）**：{A.fmt(st)}",
                *[f"  - {k}：{'✅' if b else '❌'}" for k, b in ok.items()], f"  - 判：{v}",
                f"- 參考（{OLD[:10]} 起同一段，唔計入判）：嚴格 {A.fmt(so)}；舊口徑 {A.fmt(oo)}", ""]
        if fw:
            out += ["| 時間 UTC | 方向 | R（嚴格） |", "|---|---|---|"]
            out += [f"| {dt.datetime.fromtimestamp(ts, dt.timezone.utc):%m-%d %H:%M} | {'BUY' if sg > 0 else 'SELL'} | {r:+.2f} |" for ts, sg, r in fw[-20:][::-1]]
            out += [""]
    md = "\n".join(out) + "\n"
    print(md)
    open(OUT, "w", encoding="utf-8").write(md)


if __name__ == "__main__":
    main()
