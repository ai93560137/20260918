"""IDEAS #2052：50 日線下阻力做淡 vs 支持做好（ES、NQ 2000 起；預先登記 11-18）。
用法：python3 research/longfei_forward/trend_side_2052.py"""
import statistics
COST = {"ES": 1.44, "NQ": 2.9}
DAYS = 5


def load(sym):
    import yfinance as yf
    df = yf.download(sym, start="2000-01-01", progress=False, auto_adjust=False)
    if hasattr(df.columns, "levels"):
        df.columns = [c[0] for c in df.columns]
    df = df.dropna()
    return [(d.strftime("%Y-%m-%d"), float(r.Open), float(r.High), float(r.Low), float(r.Close)) for d, r in df.iterrows()]


def atr(b, i, n=14):
    return sum(max(b[k][2], b[k - 1][4]) - min(b[k][3], b[k - 1][4]) for k in range(i - n + 1, i + 1)) / n


def swing(b, i, side):
    """side -1：最近確認擺動高位喺收市上；side 1：最近確認擺動低位喺收市下。"""
    c = b[i][4]
    for k in range(i - 2, 2, -1):
        if side == -1:
            h = b[k][2]
            if h > max(b[k - 1][2], b[k - 2][2], b[k + 1][2], b[k + 2][2]) and h > c:
                return h
        else:
            l = b[k][3]
            if l < min(b[k - 1][3], b[k - 2][3], b[k + 1][3], b[k + 2][3]) and l < c:
                return l
    return None


def run(b, side, cost):
    out, i, n = [], 60, len(b)
    while i < n - 1:
        lv = swing(b, i, side)
        a = atr(b, i)
        if lv is None or abs(lv - b[i][4]) < 0.1 * a:
            i += 1
            continue
        below = b[i][4] < sum(x[4] for x in b[i - 49:i + 1]) / 50
        stop = lv - side * a
        fill = j = None
        for j in range(i + 1, min(i + 1 + DAYS, n)):
            o, h, l = b[j][1:4]
            if (side == 1 and l <= lv) or (side == -1 and h >= lv):
                fill = min(o, lv) if side == 1 else max(o, lv)
                break
        if fill is None:
            i = j if j else i + 1
            continue
        risk = abs(fill - stop); tp = fill + side * 1.5 * risk
        ex = None
        for k in range(j, min(j + DAYS, n)):
            o, h, l, c = b[k][1:]
            if (side == 1 and l <= stop) or (side == -1 and h >= stop):
                ex = o if k > j and ((side == 1 and o < stop) or (side == -1 and o > stop)) else stop
                break
            if k > j and ((side == 1 and h >= tp) or (side == -1 and l <= tp)):
                ex = tp
                break
        if ex is None:
            k = min(j + DAYS, n) - 1
            if j + DAYS > n:
                break
            ex = b[k][4]
        pts = (ex - fill) * side - cost
        out.append({"date": b[j][0], "below": below, "r": pts / risk})
        i = k + 1
    return out


def welch(x, y):
    if len(x) < 3 or len(y) < 3:
        return None
    vx, vy = statistics.variance(x) / len(x), statistics.variance(y) / len(y)
    return (statistics.mean(x) - statistics.mean(y)) / (vx + vy) ** .5


def line(nm, xs):
    if not xs:
        return f"{nm} n=0"
    return f"{nm} n={len(xs):4d} 勝 {sum(v > 0 for v in xs) / len(xs):4.0%} 平均 {statistics.mean(xs):+.3f}R"


def main():
    allres = {}
    for m, sym in (("ES", "ES=F"), ("NQ", "NQ=F")):
        b = load(sym)
        sh, lg = run(b, -1, COST[m]), run(b, 1, COST[m])
        mid = b[len(b) // 2][0]
        print(f"\n===== {m} {b[0][0]} → {b[-1][0]}（前後半分界 {mid}）")
        res = {}
        for reg, nm in ((True, "50 日線下"), (False, "50 日線上")):
            for part, f in (("全部", lambda d: True), ("前半", lambda d: d < mid), ("後半", lambda d: d >= mid)):
                s = [t["r"] for t in sh if t["below"] == reg and f(t["date"])]
                l = [t["r"] for t in lg if t["below"] == reg and f(t["date"])]
                d = (statistics.mean(s) - statistics.mean(l)) if s and l else None
                w = welch(s, l)
                res[(reg, part)] = (d, w)
                print(f"{nm} {part}：{line('阻力做淡', s)}｜{line('支持做好', l)}｜差 {d:+.3f}R  t {w:+.2f}")
        allres[m] = res
    ok = all(allres[m][(True, "全部")][1] is not None and allres[m][(True, "全部")][1] >= 2.5 and allres[m][(True, "前半")][0] > 0
             and allres[m][(True, "後半")][0] > 0 for m in allres)
    print("\n判準（50 日線下：做淡−做好 > 0、t ≥ 2.5、ES NQ 各自同號、前後半同號）：", "✅ 過" if ok else "❌ 唔過")


if __name__ == "__main__":
    main()
