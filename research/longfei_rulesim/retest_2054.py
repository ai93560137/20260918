"""IDEAS #2054：MHI 日市追穿昨日高低位，即刻入（A）vs 等返測（B）。預先登記 11-19。
用法：python3 research/longfei_rulesim/retest_2054.py"""
import concurrent.futures as cf
import json
import statistics
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "longfei_search"))
import mhi_intraday as mi  # noqa: E402

COST, STOP = 4.12, 120.0


def load():
    from google.cloud import storage
    cli = storage.Client()
    b = cli.bucket("zhuge-risk-manager-bucket")
    blobs = [x for x in cli.list_blobs(b, prefix="longfei/bars/HSI/") if x.name.endswith(".json")]

    def get(bl):
        d = json.loads(bl.download_as_text())
        return d["date"], [(r[0], r[1], r[2], r[3], r[4]) for r in d["bars"]]
    with cf.ThreadPoolExecutor(32) as ex:
        return dict(ex.map(get, blobs))


def exit_pts(bars, k, entry, side):
    """由第 k 支起（入場嗰支只計止蝕）到 16:30：止蝕 120 點，否則收市。"""
    stop = entry + side * -STOP
    for t, o, h, l, c in bars[k:]:
        if (side < 0 and h >= stop) or (side > 0 and l <= stop):
            return -STOP - COST
    return (bars[-1][4] - entry) * side - COST


def main():
    S = mi.sessions(load())
    ds = [d for d in sorted(S) if len(S[d]["day"]) >= 100]
    A, B, Bsig = [], [], []
    nb = 0
    for p, d in zip(ds, ds[1:]):
        prev, bars = S[p]["day"], S[d]["day"]
        PH, PL = max(x[2] for x in prev), min(x[3] for x in prev)
        o = bars[0][1]
        for i, (t, bo, h, l, c) in enumerate(bars):
            m = mi.tmin(t)
            if m < 9 * 60 + 20:
                continue
            if m > 10 * 60 + 15:
                break
            side = lv = None
            if o > PL and l < PL:
                side, lv = -1, PL
            elif o < PH and h > PH:
                side, lv = 1, PH
            if side is None:
                continue
            fa = min(bo, lv) if side < 0 else max(bo, lv)
            A.append((d, side, exit_pts(bars, i, fa, side)))
            got = None
            for k in range(i + 1, len(bars)):
                if mi.tmin(bars[k][0]) - m > 60:
                    break
                if (side < 0 and bars[k][2] >= lv) or (side > 0 and bars[k][3] <= lv):
                    got = k
                    break
            if got is None:
                nb += 1
                Bsig.append((d, side, 0.0))
            else:
                fb = max(bars[got][1], lv) if side < 0 else min(bars[got][1], lv)
                r = exit_pts(bars, got, fb, side)
                B.append((d, side, r))
                Bsig.append((d, side, r))
            break
    mid = A[len(A) // 2][0]

    def st(x):
        v = [r for _, _, r in x]
        return (len(v), statistics.mean(v), statistics.mean(v) / (statistics.stdev(v) / len(v) ** .5)) if len(v) > 2 else (len(v), 0, 0)

    def welch(x, y):
        x, y = [r for *_, r in x], [r for *_, r in y]
        return (statistics.mean(y) - statistics.mean(x)) / (statistics.variance(x) / len(x) + statistics.variance(y) / len(y)) ** .5
    print(f"資料 {ds[0]} → {ds[-1]}，訊號 {len(A)}（前後半分界 {mid}）；B 冇成交 {nb}（{nb / len(A):.0%}）")
    for nm, f in (("全部", lambda d: True), ("前半", lambda d: d < mid), ("後半", lambda d: d >= mid)):
        a, b, bs = [x for x in A if f(x[0])], [x for x in B if f(x[0])], [x for x in Bsig if f(x[0])]
        na, ma, ta = st(a); nb_, mb, tb = st(b); _, ms, _ = st(bs)
        print(f"{nm}：A 即刻入 {na} 筆 {ma:+.1f} 點 t {ta:+.2f}｜B 等返測 {nb_} 筆 {mb:+.1f} 點 t {tb:+.2f}｜B−A {mb - ma:+.1f}（Welch t {welch(a, b):+.2f}）｜B 按訊號 {ms:+.1f}")
    for sd, nm in ((-1, "做淡"), (1, "做好")):
        a, b = [x for x in A if x[1] == sd], [x for x in B if x[1] == sd]
        print(f"{nm}：A {st(a)[0]} 筆 {st(a)[1]:+.1f}｜B {st(b)[0]} 筆 {st(b)[1]:+.1f}")


if __name__ == "__main__":
    main()
