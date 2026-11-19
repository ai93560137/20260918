"""IDEAS #2048：HSI 自己諗嘅入市位方法（預先登記 11-18）。
A 擺動位反手：最近確認擺動高位（左右各 2 日）喺現價上 → 掛沽；擺動低位喺現價下 → 掛買（揀離現價近嗰個）。
B 順勢回撤 0.618：收市 > 50 日線而 50 日線 10 日上升＝升勢，喺近 20 日 (高−低) 0.618 回調位掛買；相反跌勢掛沽。
出場同 #2046：止蝕入市位外 1×ATR14、止賺 1.5R、最長 5 日；掛 5 日；成本來回 4.12 點。
用法：python3 research/longfei_forward/hsi_levels_2048.py [--csv 檔]"""
import argparse, statistics
COST, HKD_PT, DAYS = 4.12, 10, 5


def load(csv=None):
    import yfinance as yf
    df = yf.download("^HSI", start="2004-06-01", progress=False, auto_adjust=False)
    if hasattr(df.columns, "levels"):
        df.columns = [c[0] for c in df.columns]
    df = df.dropna()
    return [(d.strftime("%Y-%m-%d"), float(r.Open), float(r.High), float(r.Low), float(r.Close)) for d, r in df.iterrows()]


def atr(bars, i, n=14):
    trs = [max(bars[k][2], bars[k - 1][4]) - min(bars[k][3], bars[k - 1][4]) for k in range(i - n + 1, i + 1)]
    return sum(trs) / n


def level_A(bars, i):
    c = bars[i][4]
    hi = lo = None
    for k in range(i - 2, 2, -1):        # 確認：k 右邊有 2 日（k+2 ≤ i）
        h, l = bars[k][2], bars[k][3]
        if hi is None and h > max(bars[k - 1][2], bars[k - 2][2], bars[k + 1][2], bars[k + 2][2]) and h > c:
            hi = h
        if lo is None and l < min(bars[k - 1][3], bars[k - 2][3], bars[k + 1][3], bars[k + 2][3]) and l < c:
            lo = l
        if hi and lo:
            break
    cands = [(hi - c, hi, -1)] if hi else []
    cands += [(c - lo, lo, 1)] if lo else []
    if not cands:
        return None
    _, lv, side = min(cands)
    return lv, side


def level_B(bars, i):
    if i < 60:
        return None
    sma = lambda j: sum(b[4] for b in bars[j - 49:j + 1]) / 50
    c, s0, s10 = bars[i][4], sma(i), sma(i - 10)
    w = bars[i - 19:i + 1]
    H, L = max(b[2] for b in w), min(b[3] for b in w)
    if c > s0 and s0 > s10:
        lv, side = H - 0.618 * (H - L), 1
        return (lv, side) if lv < c else None
    if c < s0 and s0 < s10:
        lv, side = L + 0.618 * (H - L), -1
        return (lv, side) if lv > c else None
    return None


def run(bars, fn):
    trades, i, n = [], 60, len(bars)
    while i < n - 1:
        sig = fn(bars, i)
        if not sig:
            i += 1
            continue
        lv, side = sig
        a = atr(bars, i)
        if abs(lv - bars[i][4]) < 0.1 * a:
            i += 1
            continue
        stop = lv - side * a
        fill = j = None
        for j in range(i + 1, min(i + 1 + DAYS, n)):
            o, h, l = bars[j][1], bars[j][2], bars[j][3]
            if (side == 1 and l <= lv) or (side == -1 and h >= lv):
                fill = min(o, lv) if side == 1 else max(o, lv)
                break
        if fill is None:
            i = j if j else i + 1          # 掛滿 5 日冇成交，第二日再計
            continue
        risk = abs(fill - stop)
        tp = fill + side * 1.5 * risk
        ex = why = None
        for k in range(j, min(j + DAYS, n)):
            o, h, l, c = bars[k][1:]
            if (side == 1 and l <= stop) or (side == -1 and h >= stop):
                ex = o if k > j and ((side == 1 and o < stop) or (side == -1 and o > stop)) else stop
                why = "止蝕"
                break
            if k > j and ((side == 1 and h >= tp) or (side == -1 and l <= tp)):
                ex, why = tp, "止賺"
                break
        if ex is None:
            k = min(j + DAYS, n) - 1
            if k == n - 1 and j + DAYS > n:
                break                       # 未完
            ex, why = bars[k][4], "滿 5 日"
        pts = (ex - fill) * side - COST
        trades.append({"date": bars[j][0], "exit": bars[k][0], "side": side, "lv": round(lv), "pts": pts, "r": pts / risk, "why": why})
        i = k + 1
    return trades


def stats(tr):
    rs = [t["r"] for t in tr]
    if len(rs) < 3:
        return {"n": len(rs)}
    t = statistics.mean(rs) / (statistics.stdev(rs) / len(rs) ** .5)
    return {"n": len(rs), "win": sum(x > 0 for x in rs) / len(rs), "avg": statistics.mean(rs), "t": t,
            "hkd": sum(x["pts"] for x in tr) * HKD_PT}


def fmt(s):
    if s["n"] < 3:
        return f"n={s['n']}"
    return f"n={s['n']:4d} 勝 {s['win']:4.0%} 平均 {s['avg']:+.3f}R t {s['t']:+.2f} HK${s['hkd']:+,.0f}"


def main():
    ap = argparse.ArgumentParser(); ap.parse_args()
    bars = load()
    last = bars[-1][0]
    y1 = f"{int(last[:4]) - 1}{last[4:]}"; y3 = f"{int(last[:4]) - 3}{last[4:]}"
    print(f"資料 {bars[0][0]} → {last}，{len(bars)} 日")
    for name, fn in (("A 擺動位反手", level_A), ("B 順勢回撤 0.618", level_B)):
        tr = run(bars, fn); h = len(tr) // 2
        s, s1, s2 = stats(tr), stats(tr[:h]), stats(tr[h:])
        r12, r3 = stats([t for t in tr if t["date"] >= y1]), stats([t for t in tr if t["date"] >= y3])
        ok = (s.get("t", 0) >= 2.5 and s2.get("avg", 0) * s1.get("avg", 0) > 0 and abs(s2.get("avg", 0)) >= 0.5 * abs(s1.get("avg", 0))
              and r12.get("hkd", 0) > 0 and r3.get("hkd", 0) > 0)
        print(f"\n== {name}  {'✅ 過關' if ok else '❌ 唔過'}")
        print("全部     ", fmt(s)); print("前半     ", fmt(s1)); print("後半     ", fmt(s2))
        print("近 3 年  ", fmt(r3)); print("近 12 個月", fmt(r12))
        for sd, nm in ((1, "做好"), (-1, "做淡")):
            print(f"{nm}     ", fmt(stats([t for t in tr if t["side"] == sd])))
        print("出場", {w: sum(t["why"] == w for t in tr) for w in ("止賺", "止蝕", "滿 5 日")}, "最近 3 筆", tr[-3:])


if __name__ == "__main__":
    main()
