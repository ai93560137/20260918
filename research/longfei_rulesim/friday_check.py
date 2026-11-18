"""[IDEAS #2047] 星期五開嘅 MHI 波段倉（要揸過週末）係咪明顯差？（每日網上研究 11-18）

文獻：Singal & Tayal 2020（J. Futures Markets）期貨週末效應同淡倉週末風險不對稱有關；Chia 等 2015 恒指有星期五效應。
做法：同 #2042／#2043 一樣入場出場（swing_check 順日線隨機入場 20 種子＋使用者入場 U；現行 165／165 移動止蝕、最多 3 日、每邊 2 點），
      按入場交易日（um.session_date）係唔係星期五分組：F＝入場交易日係星期五（session_date；凌晨 0–3 時夜市屬前一日），O＝其餘。
預先登記（11-18，跑之前寫，唔再改）：
  「星期五唔開新倉」有用＝ 20 種子平均每筆 F ≤ O − 10 點、≥ 15/20 種子 F < O、U 都係 F < O、而且 F 組平均每筆 < 0；另外按做好／做淡分開列（只作參考）。
  成立都只係提案（真倉改動要過 IDEAS 規則 8 關卡＋使用者批）；唔成立 → 記錄，唔改。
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
    by_day = {}
    for i, (t, *_r) in enumerate(bars):
        if t.minute % 5 == 4 and any(x <= t.time() < y for x, y in sc.WINDOWS):
            sd = um.session_date(t)
            x = ctx.get(sd)
            if x:
                by_day.setdefault(sd, []).append((i, 1 if x["pdc"] > x["sma"] else -1))
    seeds = {"F": [], "O": []}
    side_split = {"F_long": [], "F_short": [], "O_long": [], "O_short": []}
    nF = nO = 0
    for seed in range(20):
        rnd = random.Random(seed)
        g = {"F": [], "O": []}
        for sd in sorted(by_day):
            i, s = rnd.choice(by_day[sd])
            k = "F" if sd.weekday() == 4 else "O"
            v = tc.run_v(bars, keys, i, s, bars[i][4], "S165")
            g[k].append(v)
            side_split[f"{k}_{'long' if s > 0 else 'short'}"].append(v)
        for k in g:
            seeds[k].append(statistics.mean(g[k]))
        nF, nO = len(g["F"]), len(g["O"])
    from user_trades import round_trips
    idx = {bb[0]: i for i, bb in enumerate(bars)}
    seen, U = set(), {"F": [], "O": []}
    for tr in round_trips(pnl):
        if not re.match(r"^HK\.(HSI|MHI)\d{4}$", tr["code"]):
            continue
        t = tr["open_t"].replace(second=0, microsecond=0)
        if (t, tr["side"]) in seen or t not in idx:
            continue
        seen.add((t, tr["side"]))
        k = "F" if um.session_date(t).weekday() == 4 else "O"
        U[k].append(tc.run_v(bars, keys, idx[t], tr["side"], tr["open_px"], "S165"))
    F, O = statistics.mean(seeds["F"]), statistics.mean(seeds["O"])
    fw = sum(1 for f, o in zip(seeds["F"], seeds["O"]) if f < o)
    uF = statistics.mean(U["F"]) if U["F"] else None
    uO = statistics.mean(U["O"]) if U["O"] else None
    res = {"from": str(bars[0][0]), "to": str(bars[-1][0]), "days": {"F": nF, "O": nO},
           "T_avg_pts": {"F": round(F, 2), "O": round(O, 2)}, "T_seed_range": {k: [round(min(v), 1), round(max(v), 1)] for k, v in seeds.items()},
           "T_F_worse_seeds": fw, "U_n": {k: len(v) for k, v in U.items()}, "U_avg_pts": {"F": uF and round(uF, 2), "O": uO and round(uO, 2)},
           "side_split_avg": {k: round(statistics.mean(v), 2) for k, v in side_split.items() if v}}
    res["pass"] = bool(F <= O - 10 and fw >= 15 and uF is not None and uO is not None and uF < uO and F < 0)
    text = json.dumps(res, ensure_ascii=False, indent=1)
    print(text)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
