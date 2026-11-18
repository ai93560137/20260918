"""IDEAS #2051：HSI 穿位追細止賺、大止蝕（預先登記 11-18）。入市同 #2049；止蝕＝位另一邊 SL×ATR、止賺＝成交價順方向 TP×ATR。
用法：python3 research/longfei_forward/hsi_breakout_2051.py"""
import hsi_levels_2048 as base

GRID = [(1.5, 0.5), (1.5, 0.75), (2.0, 0.5), (2.0, 0.75)]


def run(bars, SL, TP, with_open=False, start=60):
    """with_open：最後未完嘅單都回傳（status pending／open），前向用。"""
    trades, i, n, D = [], start, len(bars), base.DAYS
    while i < n - 1:
        sig = base.level_A(bars, i)
        if not sig:
            i += 1
            continue
        lv, fade = sig
        side = -fade
        a = base.atr(bars, i)
        if abs(lv - bars[i][4]) < 0.1 * a:
            i += 1
            continue
        stop = lv - side * SL * a
        fill = j = None
        for j in range(i + 1, min(i + 1 + D, n)):
            o, h, l = bars[j][1], bars[j][2], bars[j][3]
            if (side == 1 and h >= lv) or (side == -1 and l <= lv):
                fill = max(o, lv) if side == 1 else min(o, lv)
                break
        if fill is None:
            if with_open and i + D >= n - 1:
                trades.append({"date": bars[i][0], "side": side, "lv": round(lv), "stop": round(stop), "status": "pending"})
                break
            i = j if j else i + 1
            continue
        risk = abs(fill - stop)
        tp = fill + side * TP * a
        ex = None
        for k in range(j, min(j + D, n)):
            o, h, l, c = bars[k][1:]
            if (side == 1 and l <= stop) or (side == -1 and h >= stop):
                ex = o if k > j and ((side == 1 and o < stop) or (side == -1 and o > stop)) else stop
                why = "止蝕"
                break
            if k > j and ((side == 1 and h >= tp) or (side == -1 and l <= tp)):
                ex = max(o, tp) if side == 1 else min(o, tp)
                why = "止賺"
                break
        if ex is None:
            k = min(j + D, n) - 1
            if j + D > n:
                if with_open:
                    trades.append({"date": bars[j][0], "side": side, "lv": round(lv), "fill": fill, "stop": round(stop), "tp": round(tp), "status": "open"})
                break
            ex, why = bars[k][4], "滿 5 日"
        pts = (ex - fill) * side - base.COST
        trades.append({"date": bars[j][0], "side": side, "lv": round(lv), "fill": fill, "exit": ex, "exit_d": bars[k][0],
                       "pts": pts, "r": pts / risk, "why": why, "status": "closed"})
        i = k + 1
    return trades


def main():
    bars = base.load()
    last = bars[-1][0]
    y1 = f"{int(last[:4]) - 1}{last[4:]}"; y3 = f"{int(last[:4]) - 3}{last[4:]}"
    print(f"資料 {bars[0][0]} → {last}")
    for SL, TP in GRID:
        tr = run(bars, SL, TP); h = len(tr) // 2
        s, s1, s2 = base.stats(tr), base.stats(tr[:h]), base.stats(tr[h:])
        r12, r3 = base.stats([t for t in tr if t["date"] >= y1]), base.stats([t for t in tr if t["date"] >= y3])
        ok = (s.get("t", 0) >= 2.5 and s2.get("avg", 0) * s1.get("avg", 0) > 0 and abs(s2.get("avg", 0)) >= 0.5 * abs(s1.get("avg", 0))
              and r12.get("hkd", 0) > 0 and r3.get("hkd", 0) > 0)
        print(f"\n== 止蝕 {SL} ATR／止賺 {TP} ATR  {'✅ 過關' if ok else '❌ 唔過'}")
        for nm, x in (("全部", s), ("前半", s1), ("後半", s2), ("近 3 年", r3), ("近 12 個月", r12),
                      ("做好", base.stats([t for t in tr if t["side"] == 1])), ("做淡", base.stats([t for t in tr if t["side"] == -1]))):
            print(f"{nm:8s}", base.fmt(x))
        print("出場", {w: sum(t["why"] == w for t in tr) for w in ("止賺", "止蝕", "滿 5 日")})


if __name__ == "__main__":
    main()
