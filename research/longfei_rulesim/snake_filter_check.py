"""[IDEAS #2045] 蛇蟠方向做龍飛 MHI 濾網（使用者 11-18 經總指揮批「蛇蟠方向做龍飛嘅濾網（只係研究）」）。

假說：龍飛 MHI 只開同蛇蟠 3 日通道（Donchian N=3 觸價反手，SNAKE_COIL_SPEC.md）同方向嘅單，扣費後每筆平均更好。
蛇蟠方向：用恒指期貨 1 分鐘（GCS archive/futu_k_1m/HK.HSI_FRONT，2025-10 起）自己重算——交易日＝前一晚夜市＋當日日市（swing_check.day_keys），
  上軌＝前 3 個完整交易日最高、下軌＝最低；逐分鐘觸價反手（同一分鐘兩邊都掂：開市價喺邊邊外面就先觸嗰邊，否則較近嗰邊先）。
  開倉時嘅方向＝開倉嗰分鐘（含）之前已處理嘅倉位，唔偷看。
資料組（分開判，唔合併）：
  A 龍飛 MHI 真倉逐筆（GCS longfei/real/MHI/latest.json，10-23 起已平倉；淨點＝扣費港幣 ÷ 10）
  B 龍飛 HSI 模擬簿（GCS longfei/HSI/latest.json 已平倉；淨點＝扣費港幣 ÷ 50，冇就點數 − 4）
  C 規則模擬：swing_check 順日線隨機入場 20 種子，現行波段出場（止蝕 120、1R 保本、165／165 移動、3 日，每邊 2 點）
  D 使用者人手 HSI／MHI 入場（futu/pnl），同一套波段出場重跑
預先登記（11-18，跑之前寫，唔再改）：
  濾網「有用」＝同向組每筆淨點 − 逆向組 > 0，Welch t ≥ 2.5，兩組各 ≥ 20 筆，按時間前後兩半差都同號。
  C 用 20 種子：每個種子各自計 t，種子中位數 t ≥ 2.5 而且 ≥ 15/20 種子差 > 0；兩組筆數用種子平均。
  A／B 唔夠 20 筆就判「證據不足」。只係研究：唔改 settings.env、env、部署、真倉；結果報總指揮，由使用者決定。
用法：python3 research/longfei_rulesim/snake_filter_check.py [--out 結果.json]
"""
import argparse
import json
import random
import re
import statistics
from datetime import datetime, timezone, timedelta
from pathlib import Path

import trail_check as tc

um, sc = tc.um, tc.sc
HKT = timezone(timedelta(hours=8))


def snake_positions(bars, keys):
    """→ pos[i]：處理完第 i 支 1 分鐘 K 之後嘅蛇蟠倉位（+1／−1／0）。"""
    hi, lo = {}, {}
    for (t, o, h, l, c), k in zip(bars, keys):
        hi[k] = max(hi.get(k, h), h)
        lo[k] = min(lo.get(k, l), l)
    ks = sorted(hi)
    chan = {}
    for j in range(3, len(ks)):
        prev = ks[j - 3:j]
        if prev[-1] == ks[j] - 1 and prev[0] == ks[j] - 3:
            chan[ks[j]] = (max(hi[x] for x in prev), min(lo[x] for x in prev))
    pos, out, done = 0, [], set()
    for (t, o, h, l, c), k in zip(bars, keys):
        ch = chan.get(k)
        if ch:
            up, dn = ch
            hit_up = h >= up and pos != 1 and (k, 1) not in done
            hit_dn = l <= dn and pos != -1 and (k, -1) not in done
            order = []
            if hit_up and hit_dn:
                order = [1, -1] if (o >= up or (o > dn and up - o <= o - dn)) else [-1, 1]
            elif hit_up:
                order = [1]
            elif hit_dn:
                order = [-1]
            for s in order:
                if s != pos:
                    pos = s
                    done.add((k, s))
        out.append(pos)
    return out


def welch(a, b):
    if len(a) < 2 or len(b) < 2:
        return 0.0, 0.0
    ma, mb = statistics.mean(a), statistics.mean(b)
    se = (statistics.variance(a) / len(a) + statistics.variance(b) / len(b)) ** 0.5
    return ma - mb, (ma - mb) / se if se else 0.0


def judge(rows):
    """rows：[(時間, 同向?, 淨點)]，按時間排。"""
    rows = sorted(rows)
    s = [x[2] for x in rows if x[1] is True]
    o = [x[2] for x in rows if x[1] is False]
    diff, t = welch(s, o)
    h = len(rows) // 2
    halves = []
    for part in (rows[:h], rows[h:]):
        ps = [x[2] for x in part if x[1] is True]
        po = [x[2] for x in part if x[1] is False]
        halves.append(round(statistics.mean(ps) - statistics.mean(po), 1) if ps and po else None)
    st = lambda xs: {"n": len(xs), "avg": round(statistics.mean(xs), 1) if xs else None,
                     "win": round(sum(1 for x in xs if x > 0) / len(xs), 2) if xs else None,
                     "pf": round(sum(x for x in xs if x > 0) / -sum(x for x in xs if x < 0), 2) if xs and any(x < 0 for x in xs) else None,
                     "maxdd": round(min(0, *_dd(xs)), 1) if xs else None}
    ok_n = len(s) >= 20 and len(o) >= 20
    passed = bool(ok_n and diff > 0 and t >= 2.5 and all(x is not None and x > 0 for x in halves))
    return {"same": st(s), "opp": st(o), "all": st(s + o), "diff": round(diff, 1), "t": round(t, 2), "halves": halves,
            "verdict": "有用" if passed else ("證據不足" if not ok_n else "唔過")}


def _dd(xs):
    eq = pk = 0.0
    out = []
    for x in xs:
        eq += x
        pk = max(pk, eq)
        out.append(eq - pk)
    return out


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
    bars = um.load(raw)
    keys = sc.day_keys(bars)
    pos = snake_positions(bars, keys)
    times = [bb[0] for bb in bars]
    from bisect import bisect_right

    def dir_at(dt):
        i = bisect_right(times, dt) - 1
        return pos[i] if i >= 0 else 0

    res = {"from": str(bars[0][0]), "to": str(bars[-1][0])}
    # A／B：龍飛真倉同模擬簿
    for name, obj, pv in (("A_real_MHI", "longfei/real/MHI/latest.json", 10), ("B_sim_HSI", "longfei/HSI/latest.json", 50)):
        d = json.loads(b.blob(obj).download_as_bytes())
        rows, listing = [], []
        for t in d.get("trades", []):
            if t.get("type") != "CLOSE" or not t.get("opened_at"):
                continue
            ot = datetime.fromisoformat(t["opened_at"]).astimezone(HKT).replace(tzinfo=None)
            sd = dir_at(ot - timedelta(minutes=1))
            if sd == 0:
                continue
            net = t["pnl_hkd_net"] / pv if t.get("pnl_hkd_net") is not None else t["points"] - 4
            same = (sd == t["side"])
            rows.append((ot, same, net))
            listing.append({"opened": str(ot)[:16], "side": t["side"], "snake": sd, "same": same, "net_pts": round(net, 1)})
        r = judge(rows)
        r["trades"] = listing
        res[name] = r
    # C：隨機入場 20 種子
    dkeys, ctx = um.daily(bars)
    by_day = {}
    for i, (t, *_r) in enumerate(bars):
        if t.minute % 5 == 4 and any(x <= t.time() < y for x, y in sc.WINDOWS):
            sd = um.session_date(t)
            x = ctx.get(sd)
            if x:
                by_day.setdefault(sd, []).append((i, 1 if x["pdc"] > x["sma"] else -1))
    seeds = []
    for seed in range(20):
        rnd = random.Random(seed)
        rows = []
        for d in sorted(by_day):
            i, s = rnd.choice(by_day[d])
            if pos[i] == 0:
                continue
            rows.append((bars[i][0], pos[i] == s, tc.run_v(bars, keys, i, s, bars[i][4], "S165")))
        seeds.append(judge(rows))
    ts = sorted(x["t"] for x in seeds)
    med_t = (ts[9] + ts[10]) / 2
    pos_seeds = sum(1 for x in seeds if x["diff"] > 0)
    res["C_random"] = {"seed_median_t": round(med_t, 2), "seeds_diff_pos": pos_seeds,
                       "avg_same": round(statistics.mean(x["same"]["avg"] for x in seeds), 1),
                       "avg_opp": round(statistics.mean(x["opp"]["avg"] for x in seeds), 1),
                       "avg_n_same": round(statistics.mean(x["same"]["n"] for x in seeds)), "avg_n_opp": round(statistics.mean(x["opp"]["n"] for x in seeds)),
                       "avg_all": round(statistics.mean(x["all"]["avg"] for x in seeds), 1),
                       "avg_maxdd_same": round(statistics.mean(x["same"]["maxdd"] for x in seeds), 1),
                       "avg_maxdd_all": round(statistics.mean(x["all"]["maxdd"] for x in seeds), 1),
                       "verdict": "有用" if (med_t >= 2.5 and pos_seeds >= 15) else "唔過"}
    # D：使用者人手入場
    pnl = json.loads(b.blob("futu/pnl/latest.json").download_as_bytes())
    from user_trades import round_trips
    idx = {bb[0]: i for i, bb in enumerate(bars)}
    seen, rows = set(), []
    for tr in round_trips(pnl):
        if not re.match(r"^HK\.(HSI|MHI)\d{4}$", tr["code"]):
            continue
        t = tr["open_t"].replace(second=0, microsecond=0)
        if (t, tr["side"]) in seen or t not in idx:
            continue
        seen.add((t, tr["side"]))
        i = idx[t]
        sd = pos[i - 1] if i else 0
        if sd == 0:
            continue
        rows.append((t, sd == tr["side"], tc.run_v(bars, keys, i, tr["side"], tr["open_px"], "S165")))
    res["D_user"] = judge(rows)
    text = json.dumps(res, ensure_ascii=False, indent=1, default=str)
    print(text)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
