"""IDEAS #2049：HSI 穿位追（預先登記 11-18）。用 #2048 A 嘅擺動位，改做突破入市。
用法：python3 research/longfei_forward/hsi_breakout_2049.py"""
import hsi_levels_2048 as base


def run(bars):
    trades, i, n, D = [], 60, len(bars), base.DAYS
    while i < n - 1:
        sig = base.level_A(bars, i)
        if not sig:
            i += 1
            continue
        lv, fade_side = sig
        side = -fade_side                      # 擺動高位喺上 → 升穿就買；擺動低位喺下 → 跌穿就沽
        a = base.atr(bars, i)
        if abs(lv - bars[i][4]) < 0.1 * a:
            i += 1
            continue
        stop = lv - side * a
        fill = j = None
        for j in range(i + 1, min(i + 1 + D, n)):
            o, h, l = bars[j][1], bars[j][2], bars[j][3]
            if (side == 1 and h >= lv) or (side == -1 and l <= lv):
                fill = max(o, lv) if side == 1 else min(o, lv)
                break
        if fill is None:
            i = j if j else i + 1
            continue
        risk = abs(fill - stop)
        tp = fill + side * 1.5 * risk
        ex = None
        for k in range(j, min(j + D, n)):
            o, h, l, c = bars[k][1:]
            if (side == 1 and l <= stop) or (side == -1 and h >= stop):
                ex = o if k > j and ((side == 1 and o < stop) or (side == -1 and o > stop)) else stop
                why = "止蝕"
                break
            if k > j and ((side == 1 and h >= tp) or (side == -1 and l <= tp)):
                ex, why = tp, "止賺"
                break
        if ex is None:
            k = min(j + D, n) - 1
            if j + D > n:
                break
            ex, why = bars[k][4], "滿 5 日"
        pts = (ex - fill) * side - base.COST
        trades.append({"date": bars[j][0], "exit": bars[k][0], "side": side, "lv": round(lv), "pts": pts, "r": pts / risk, "why": why})
        i = k + 1
    return trades


def main():
    bars = base.load()
    last = bars[-1][0]
    y1 = f"{int(last[:4]) - 1}{last[4:]}"; y3 = f"{int(last[:4]) - 3}{last[4:]}"
    tr = run(bars); h = len(tr) // 2
    s, s1, s2 = base.stats(tr), base.stats(tr[:h]), base.stats(tr[h:])
    r12, r3 = base.stats([t for t in tr if t["date"] >= y1]), base.stats([t for t in tr if t["date"] >= y3])
    ok = (s.get("t", 0) >= 2.5 and s2.get("avg", 0) * s1.get("avg", 0) > 0 and abs(s2.get("avg", 0)) >= 0.5 * abs(s1.get("avg", 0))
          and r12.get("hkd", 0) > 0 and r3.get("hkd", 0) > 0)
    print(f"資料 {bars[0][0]} → {last}\n== #2049 穿位追  {'✅ 過關' if ok else '❌ 唔過'}")
    for nm, x in (("全部", s), ("前半", s1), ("後半", s2), ("近 3 年", r3), ("近 12 個月", r12),
                  ("做好", base.stats([t for t in tr if t["side"] == 1])), ("做淡", base.stats([t for t in tr if t["side"] == -1]))):
        print(f"{nm:8s}", base.fmt(x))
    print("出場", {w: sum(t["why"] == w for t in tr) for w in ("止賺", "止蝕", "滿 5 日")})


if __name__ == "__main__":
    main()
