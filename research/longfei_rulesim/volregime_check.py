"""[IDEAS #2043] MHI 波段入場按波動市況分組：高波動日（14 日 ATR 高過前 60 日 ATR 中位數）vs 低波動日。

起因：#2042 結論「止蝕參數唔係優勢來源，要喺入場搵」。文獻線索：arXiv 2607.01550「Is Trend Still Your Friend?」
將短線趨勢跟隨按高／低波動日（滾動中位數，只用過去數據）拆開，結論係兩邊表現唔同；
Concretum／Zarattini 日內趨勢策略報 VIX 高時 Sharpe 較高（只係回測摘要，未核實）。
做法：同 #210／#2042 一樣嘅入場同出場（swing_check 順日線隨機入場 20 種子＋使用者入場 U；現行 165／165 移動止蝕），
唔改任何參數，只係按入場日嘅市況分組：
  H＝當日 ATR(14) > 前 60 個交易日 ATR(14) 嘅中位數；L＝其餘。（ATR 用 user_method.daily 嘅 14 日平均高低幅，只用入場日之前數據）
預先登記（11-15，跑之前寫，唔再改）：
  「高波動先做」成立＝ 20 種子平均每筆 H ≥ L + 10 點、≥ 15/20 種子 H > L、U 都係 H ≥ L，而且 H 組平均每筆 > 0。
  反方向（L ≥ H + 10、15/20、U 同向、L > 0）都記錄。成立都只係提案（過濾會減少開倉次數），真倉要使用者批；唔成立 → 記錄，唔改。
用法：python3 research/longfei_rulesim/volregime_check.py [--out 結果.json]
"""
import argparse
import json
import random
import re
import statistics
from pathlib import Path

import trail_check as tc

um, sc = tc.um, tc.sc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    from google.cloud import storage
    b = storage.Client().bucket(um.GCS_BUCKET)
    raw = {}
    for x in b.list_blobs(prefix=um.GCS_BARS):
        try:
            raw[x.name.rsplit("/", 1)[1][:10]] = json.loads(x.download_as_bytes())
        except Exception:  # noqa: BLE001
            continue
    pnl = json.loads(b.blob("futu/pnl/latest.json").download_as_bytes())
    bars = um.load(raw)
    dkeys, ctx = um.daily(bars)
    keys = sc.day_keys(bars)
    idx = {bb[0]: i for i, bb in enumerate(bars)}
    days = sorted(ctx)
    regime = {}
    for j, d in enumerate(days):
        past = [ctx[x]["atr"] for x in days[max(0, j - 60):j]]
        if len(past) >= 30:
            regime[d] = "H" if ctx[d]["atr"] > statistics.median(past) else "L"
    by_day = {}
    for i, (t, *_r) in enumerate(bars):
        if t.minute % 5 == 4 and any(x <= t.time() < y for x, y in sc.WINDOWS):
            sd = um.session_date(t)
            x = ctx.get(sd)
            if x and sd in regime:
                by_day.setdefault(sd, []).append((i, 1 if x["pdc"] > x["sma"] else -1))
    seeds = {"H": [], "L": []}
    n = {"H": 0, "L": 0}
    for seed in range(20):
        rnd = random.Random(seed)
        g = {"H": [], "L": []}
        for sd in sorted(by_day):
            i, s = rnd.choice(by_day[sd])
            g[regime[sd]].append(tc.run_v(bars, keys, i, s, bars[i][4], "S165"))
        for k in g:
            seeds[k].append(statistics.mean(g[k]))
            n[k] = len(g[k])
    from user_trades import round_trips
    seen, U = set(), {"H": [], "L": []}
    for tr in round_trips(pnl):
        if not re.match(r"^HK\.(HSI|MHI)\d{4}$", tr["code"]):
            continue
        t = tr["open_t"].replace(second=0, microsecond=0)
        sd = um.session_date(t)
        if (t, tr["side"]) in seen or t not in idx or sd not in regime:
            continue
        seen.add((t, tr["side"]))
        U[regime[sd]].append(tc.run_v(bars, keys, idx[t], tr["side"], tr["open_px"], "S165"))
    H, L = statistics.mean(seeds["H"]), statistics.mean(seeds["L"])
    hw = sum(1 for h, l in zip(seeds["H"], seeds["L"]) if h > l)
    uH = statistics.mean(U["H"]) if U["H"] else None
    uL = statistics.mean(U["L"]) if U["L"] else None
    res = {"from": str(bars[0][0]), "to": str(bars[-1][0]), "days": {"H": n["H"], "L": n["L"]},
           "T_avg_pts": {"H": round(H, 2), "L": round(L, 2)}, "T_seed_range": {k: [round(min(v), 1), round(max(v), 1)] for k, v in seeds.items()},
           "T_H_wins": hw, "U_n": {k: len(v) for k, v in U.items()}, "U_avg_pts": {"H": uH and round(uH, 2), "L": uL and round(uL, 2)}}
    res["high_vol_pass"] = bool(H >= L + 10 and hw >= 15 and uH is not None and uL is not None and uH >= uL and H > 0)
    res["low_vol_pass"] = bool(L >= H + 10 and (20 - hw) >= 15 and uH is not None and uL is not None and uL >= uH and L > 0)
    text = json.dumps(res, ensure_ascii=False, indent=1)
    print(text)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
