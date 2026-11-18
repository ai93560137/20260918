"""龍飛陣：每星期用 TSM（時間序列動能）預測長線升定跌（使用者 11-19）。
信號＝過去 12 個月（252 個交易日）報酬 > 0 → 長線向上；≤ 0 → 長線向下。另列 1／3／6 個月做參考。
同 #2018 TSM 真倉規則一樣用 12 個月，不過真倉只喺月尾決定；呢度每星期更新，只係預測，唔落單。
準唔準：2000 年起每星期五抽樣，睇 12 個月信號之後 4 星期同 13 星期升跌命中率（對照：同期升嘅比例）。
輸出 GCS longfei/tsm_weekly.json（?view=longfei 讀）；history 每星期加一行。
用法：python3 research/longfei_forward/tsm_weekly.py [--no-upload]"""
import argparse
import json
from datetime import datetime
from zoneinfo import ZoneInfo

HKT = ZoneInfo("Asia/Hong_Kong")
MKTS = {"ES": ("ES=F", "標普 500 期貨"), "NQ": ("NQ=F", "納指 100 期貨"), "HSI": ("^HSI", "恒生指數")}
LB = {"1m": 21, "3m": 63, "6m": 126, "12m": 252}
BUCKET = "zhuge-risk-manager-bucket"
OBJ = "longfei/tsm_weekly.json"


def load(sym):
    import yfinance as yf
    df = yf.download(sym, start="1999-01-01", progress=False, auto_adjust=False)
    if hasattr(df.columns, "levels"):
        df.columns = [c[0] for c in df.columns]
    c = df["Close"].dropna()
    return [(d.strftime("%Y-%m-%d"), float(v)) for d, v in c.items()]


def accuracy(px, start="2000-01-01"):
    """每星期五（或嗰星期最後一日）抽樣：12 個月信號 vs 之後 20／65 個交易日升跌。"""
    out = {}
    idx = [i for i in range(LB["12m"], len(px)) if px[i][0] >= start and
           (i + 1 == len(px) or datetime.fromisoformat(px[i + 1][0]).isocalendar()[1] != datetime.fromisoformat(px[i][0]).isocalendar()[1])]
    for h, nm in ((20, "4w"), (65, "13w")):
        hit = n = up = up_n = 0
        rets = {"up": [], "down": []}
        big = {"up": 0, "down": 0}
        for i in idx:
            if i + h >= len(px):
                continue
            sig = px[i][1] > px[i - LB["12m"]][1]
            fwd = px[i + h][1] / px[i][1] - 1
            hit += (fwd > 0) == sig
            n += 1
            up += fwd > 0
            rets["up" if sig else "down"].append(fwd)
            big["up" if sig else "down"] += fwd < -0.10
        mean = lambda xs: sum(xs) / len(xs) if xs else None  # noqa: E731
        out[nm] = {"n": n, "hit": hit / n if n else None, "base_up": up / n if n else None,
                   "fwd_when_up": mean(rets["up"]), "fwd_when_down": mean(rets["down"]),
                   "n_up": len(rets["up"]), "n_down": len(rets["down"]),
                   "crash_when_up": big["up"] / len(rets["up"]) if rets["up"] else None,
                   "crash_when_down": big["down"] / len(rets["down"]) if rets["down"] else None}
    return out


def week_ends(px):
    """每星期最後一個交易日嘅 index。"""
    out = []
    for i in range(len(px)):
        if i + 1 == len(px) or datetime.fromisoformat(px[i + 1][0]).isocalendar()[:2] != datetime.fromisoformat(px[i][0]).isocalendar()[:2]:
            out.append(i)
    return out


def flip_study(px, start="2000-01-01", horizon=26):
    """由信號轉向嗰個星期起計：之後 1–26 星期平均累計報酬、低過起點比例、最低位喺第幾個星期（只計 26 星期內）。"""
    we = [i for i in week_ends(px) if i >= LB["12m"]]
    sig = {i: px[i][1] > px[i - LB["12m"]][1] for i in we}
    res = {}
    for kind, want in (("down", False), ("up", True)):
        paths, troughs, peaks = [], [], []
        for a, b in zip(we, we[1:]):
            if px[b][0] < start or not (sig[b] == want and sig[a] != want):
                continue
            k = we.index(b)
            fut = we[k + 1:k + 1 + horizon]
            if len(fut) < horizon:
                continue
            path = [px[j][1] / px[b][1] - 1 for j in fut]
            paths.append(path)
            troughs.append(1 + min(range(horizon), key=lambda w: path[w]))
            peaks.append(1 + max(range(horizon), key=lambda w: path[w]))
        if not paths:
            continue
        n = len(paths)
        st = sorted(troughs)
        res[kind] = {"n": n, "avg": [round(sum(p[w] for p in paths) / n, 4) for w in range(horizon)],
                     "below": [round(sum(p[w] < 0 for p in paths) / n, 3) for w in range(horizon)],
                     "trough_med": st[n // 2], "trough_q1": st[n // 4], "trough_q3": st[(3 * n) // 4],
                     "worst_avg": round(sum(min(p) for p in paths) / n, 4)}
    return res


def current_flip(px):
    """而家個信號由邊個星期開始、已經幾多個星期；之後 4 個星期嘅轉向價（一年前嗰日收市）。"""
    we = [i for i in week_ends(px) if i >= LB["12m"]]
    sig = [px[i][1] > px[i - LB["12m"]][1] for i in we]
    k = len(we) - 1
    while k > 0 and sig[k - 1] == sig[-1]:
        k -= 1
    last = len(px) - 1
    thr = [{"week": w, "price": round(px[last + 5 * w - LB["12m"]][1], 2)} for w in range(1, 5) if last + 5 * w - LB["12m"] < len(px)]
    return {"since": px[we[k]][0], "weeks": len(we) - 1 - k, "since_close": round(px[we[k]][1], 2),
            "move_since": round(px[last][1] / px[we[k]][1] - 1, 4), "flip_price_next": thr}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-upload", action="store_true")
    a = ap.parse_args()
    now = datetime.now(HKT)
    cur = {}
    for m, (sym, name) in MKTS.items():
        px = load(sym)
        last_d, last = px[-1]
        r = {k: last / px[-1 - n][1] - 1 for k, n in LB.items() if len(px) > n}
        sma200 = sum(v for _, v in px[-200:]) / 200
        cur[m] = {"name": name, "date": last_d, "close": round(last, 2), "ret": {k: round(v, 4) for k, v in r.items()},
                  "signal": "up" if r["12m"] > 0 else "down", "agree": sum(1 for v in r.values() if v > 0),
                  "above_200d": last > sma200, "acc": accuracy(px), "flip": flip_study(px), "now": current_flip(px)}
        print(f"{m} {last_d} 收 {last:,.2f}｜12m {r['12m']:+.1%} → {'⬆ 長線向上' if r['12m'] > 0 else '⬇ 長線向下'}｜"
              f"1m {r['1m']:+.1%} 3m {r['3m']:+.1%} 6m {r['6m']:+.1%}｜命中 4w {cur[m]['acc']['4w']['hit']:.0%}（基準 {cur[m]['acc']['4w']['base_up']:.0%}）"
              f" 13w {cur[m]['acc']['13w']['hit']:.0%}（基準 {cur[m]['acc']['13w']['base_up']:.0%}）")
        fd, nw = cur[m]["flip"].get("down"), cur[m]["now"]
        print(f"   而家信號由 {nw['since']} 開始（第 {nw['weeks']} 個星期，期間 {nw['move_since']:+.1%}）；下 4 星期轉向價 {[t['price'] for t in nw['flip_price_next']]}")
        if fd:
            print(f"   歷史向下信號 {fd['n']} 次：最低位中位數第 {fd['trough_med']} 星期（一半喺 {fd['trough_q1']}–{fd['trough_q3']}），26 星期內平均最差 {fd['worst_avg']:+.1%}；"
                  f"平均累計 w1 {fd['avg'][0]:+.1%} w4 {fd['avg'][3]:+.1%} w8 {fd['avg'][7]:+.1%} w13 {fd['avg'][12]:+.1%} w26 {fd['avg'][25]:+.1%}；低過起點 w4 {fd['below'][3]:.0%} w13 {fd['below'][12]:.0%}")
    if a.no_upload:
        return
    from google.cloud import storage
    b = storage.Client().bucket(BUCKET).blob(OBJ)
    try:
        old = json.loads(b.download_as_text())
    except Exception:  # noqa: BLE001
        old = {}
    hist = [h for h in old.get("history", []) if h.get("week") != now.strftime("%G-W%V")]
    hist.append({"week": now.strftime("%G-W%V"), "date": now.strftime("%Y-%m-%d"),
                 **{m: {"signal": v["signal"], "ret12": v["ret"]["12m"], "close": v["close"]} for m, v in cur.items()}})
    doc = {"updated_hkt": now.strftime("%Y-%m-%d %H:%M"), "current": cur, "history": hist[-104:]}
    b.upload_from_string(json.dumps(doc, ensure_ascii=False), content_type="application/json")
    print("已寫", OBJ)


if __name__ == "__main__":
    main()
