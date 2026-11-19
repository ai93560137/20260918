"""[IDEAS #2046] 分析專欄目標價當入市位：紙上前向測試（使用者 11-18 經總指揮：「將龍飛分析專欄的預測目標、反彈目標當作入市位，叫龍飛做前向測試」）。

只係紙上，唔落真單、唔改 env／部署。
資料：GCS ops/longfei/analyst/daily/<日>.json 嘅 calls（kind＝target／resistance／support 有 level；bias 唔計），
      價格：ops/longfei/analyst/data/<ES|NQ|HSI>.json 1 小時線（ES／NQ 美東時間、HSI 香港時間）同日線（ATR）。
對應：ES→MES、NQ→MNQ、HSI→MHI，各 1 張。

規則（11-18 預先寫死，唔准事後改）：
  入市：分析發佈時間（generated_hkt）掛紙上限價單喺 level。level 高過發佈時價格＝做淡（反彈到位沽）；低過＝做好（跌到位買）。
        |level − 價格| < 0.1×ATR14（日線，發佈前已收市）＝方向唔清，唔計（記原因）。
  成交：做好：1 小時 K 低位 ≤ level → 成交價＝min(開市價, level)；做淡鏡像。發佈之後第一支完整 1 小時 K 先開始計。
  有效期：5 個交易日（1 小時線出現嘅交易日數）未觸價＝冇成交。
  止蝕＝level 外 1×ATR14；止賺＝1.5R；最長持倉 5 個交易日（第 5 日最後一支 K 收市平）。同一支 K 同時掂止蝕同止賺當止蝕。
  成本（每次來回，點）：MES 0.94＋滑價 2×0.25＝1.44；MNQ 2.4＋0.5＝2.9；MHI 2.12＋2×1＝4.12。結果用淨點同淨 R（淨點 ÷ 止蝕點）。
  前向＝2026-11-19 或之後發佈嘅 calls；之前（10-23 → 11-18）只列「回溯」，唔計判準。
判準：前向滿 30 筆成交；扣成本後每筆平均淨 R > 0 而且 t ≥ 2.5 先報總指揮；同時列冇成交比例。未夠 30 筆只報進度。
輸出：GCS longfei/forward/analyst_targets.json；`--md` 印進度表。
用法：python3 research/longfei_forward/analyst_targets.py [--md]
"""
import argparse
import json
import statistics
from datetime import datetime
from zoneinfo import ZoneInfo

BUCKET = "zhuge-risk-manager-bucket"
FWD_START = "2026-11-19"
COST = {"ES": 1.44, "NQ": 2.9, "HSI": 4.12}
PROD = {"ES": "MES", "NQ": "MNQ", "HSI": "MHI"}
TZ = {"ES": ZoneInfo("America/New_York"), "NQ": ZoneInfo("America/New_York"), "HSI": ZoneInfo("Asia/Hong_Kong")}
HKT = ZoneInfo("Asia/Hong_Kong")
KINDS = ("target", "resistance", "support")
DAYS = 5


def atr14(d1, before_date):
    rows = [r for r in d1 if r[0] < before_date][-15:]
    trs = [max(r[2], p[4]) - min(r[3], p[4]) for p, r in zip(rows, rows[1:])]
    return sum(trs) / len(trs) if trs else None


def trade_day(mkt, t):
    """1 小時 K 開始時間（字串，交易所當地）→ 交易日字串。ES／NQ：18:00 之後屬下一日；HSI：17:00 之後同 0–3 時屬下一個交易日（用日期順序代替）。"""
    dt = datetime.strptime(t, "%Y-%m-%d %H:%M")
    if mkt in ("ES", "NQ"):
        return (dt.date().toordinal() + (1 if dt.hour >= 18 else 0))
    return dt.date().toordinal() + (1 if dt.hour >= 17 else 0)


def simulate(mkt, call, pub_hkt, h1, d1):
    """→ dict（status：skip／nofill／closed／open）。"""
    pub_local = pub_hkt.astimezone(TZ[mkt]).replace(tzinfo=None)
    key = pub_local.strftime("%Y-%m-%d %H:%M")
    bars = [b for b in h1 if b[0] >= key]
    prior = [b for b in h1 if b[0] < key]
    if not prior:
        return {"status": "skip", "why": "發佈前冇價"}
    px = prior[-1][4]
    atr = atr14(d1, pub_local.date().isoformat())
    lv = float(call["level"])
    if not atr:
        return {"status": "skip", "why": "冇 ATR"}
    if abs(lv - px) < 0.1 * atr:
        return {"status": "skip", "why": f"離現價 {abs(lv - px):.1f} 點 < 0.1 ATR，方向唔清"}
    side = -1 if lv > px else 1
    if bars and bars[0][0] == key:
        pass
    days, fill, i_fill = [], None, None
    for i, b in enumerate(bars):
        td = trade_day(mkt, b[0])
        if td not in days:
            days.append(td)
        if len(days) > DAYS:
            break
        o, h, l = b[1], b[2], b[3]
        if (side == 1 and l <= lv) or (side == -1 and h >= lv):
            fill = min(o, lv) if side == 1 else max(o, lv)
            i_fill = i
            break
    base = {"side": side, "level": lv, "px_at_pub": px, "atr": round(atr, 2)}
    if fill is None:
        return {**base, "status": "nofill" if len(days) > DAYS else "pending"}
    risk = atr
    stop = lv - side * atr
    tp = fill + side * 1.5 * (abs(fill - stop))
    risk = abs(fill - stop)
    hold_days = []
    for b in bars[i_fill:]:
        td = trade_day(mkt, b[0])
        if td not in hold_days:
            hold_days.append(td)
        if len(hold_days) > DAYS:
            break
        o, h, l, c = b[1], b[2], b[3], b[4]
        hit_stop = (l <= stop) if side == 1 else (h >= stop)
        hit_tp = (h >= tp) if side == 1 else (l <= tp)
        if b is bars[i_fill]:      # 成交嗰支：成交前唔知先後，只計止蝕（保守），止賺要下一支先計
            hit_tp = False
        if hit_stop or hit_tp:
            ex = stop if hit_stop else tp
            if hit_stop and ((side == 1 and o < stop) or (side == -1 and o > stop)) and b is not bars[i_fill]:
                ex = o
            pts = (ex - fill) * side - COST[mkt]
            return {**base, "status": "closed", "fill": fill, "fill_t": bars[i_fill][0], "exit": ex, "exit_t": b[0],
                    "why_exit": "止蝕" if hit_stop else "止賺", "net_pts": round(pts, 2), "net_r": round(pts / risk, 3)}
        last = b
    if len(hold_days) > DAYS:
        prev = [b for b in bars[i_fill:] if trade_day(mkt, b[0]) in hold_days[:DAYS]][-1]
        pts = (prev[4] - fill) * side - COST[mkt]
        return {**base, "status": "closed", "fill": fill, "fill_t": bars[i_fill][0], "exit": prev[4], "exit_t": prev[0],
                "why_exit": "滿 5 日", "net_pts": round(pts, 2), "net_r": round(pts / risk, 3)}
    return {**base, "status": "open", "fill": fill, "fill_t": bars[i_fill][0], "stop": stop, "tp": tp}


def summarize(rows):
    closed = [r for r in rows if r["status"] == "closed"]
    rs = [r["net_r"] for r in closed]
    n_done = sum(1 for r in rows if r["status"] in ("closed", "nofill", "open"))
    t = None
    if len(rs) >= 3 and statistics.stdev(rs) > 0:
        t = statistics.mean(rs) / (statistics.stdev(rs) / len(rs) ** 0.5)
    return {"calls": len(rows), "skip": sum(1 for r in rows if r["status"] in ("skip", "cond_fail")),
            "pending": sum(1 for r in rows if r["status"] == "pending"), "open": sum(1 for r in rows if r["status"] == "open"),
            "nofill": sum(1 for r in rows if r["status"] == "nofill"), "closed": len(closed),
            "nofill_ratio": round(sum(1 for r in rows if r["status"] == "nofill") / n_done, 2) if n_done else None,
            "avg_r": round(statistics.mean(rs), 3) if rs else None, "t": round(t, 2) if t is not None else None,
            "win": round(sum(1 for x in rs if x > 0) / len(rs), 2) if rs else None,
            "sum_pts": {m: round(sum(r["net_pts"] for r in closed if r["mkt"] == m), 1) for m in AI_MKTS},
            "pass": bool(len(rs) >= 30 and statistics.mean(rs) > 0 and (t or 0) >= 2.5)}


AI_MKTS = ("ES", "NQ")   # 使用者 11-18：HSI 價位係 AI 自己加（使用者冇寫 HSI），剔走；只留 ES、NQ
USER_CALLS = "research/longfei_analyst/user_calls.json"
TOM_START = "2026-12"
RVOL_START = "2026-11-19"  # IDEAS #2053（#11095）恒指開市成交量訊號 MHI 紙上前向
BRK_START = "2026-11-19"  # IDEAS #2051 SL 1.5／TP 0.5 ATR 紙上前向（使用者 11-18 豁免規則 8 第 4 步）


def hsi_rvol_rows(b):
    """#2053：開市 K（09:16–09:20 五支 1 分鐘）成交量 ≥ 之前 14 個交易日平均 2 倍 → 跟開市 K 方向，入場＝開市 K 收市，止蝕另一端，16:30 平。"""
    from datetime import date, timedelta
    pre = "archive/futu_k_1m/HK.HSI_FRONT/"
    since = (date.fromisoformat(RVOL_START) - timedelta(days=40)).isoformat()
    cache_blob = b.blob("longfei/forward/rvol_days.json")      # 每日開市 K 同日市 K 快取，唔使每次重新下載晒
    try:
        cache = json.loads(cache_blob.download_as_text())
    except Exception:  # noqa: BLE001
        cache = {}
    today = datetime.now(HKT).date().isoformat()
    blobs = [x for x in b.list_blobs(prefix=pre) if x.name.endswith(".json") and x.name[len(pre):-5] >= since]
    days = []
    for bl in sorted(blobs, key=lambda x: x.name):
        d = bl.name[len(pre):-5]
        if d in cache and d < today:
            orb, rest = cache[d]["orb"], cache[d]["rest"]
        else:
            try:
                k = [r for r in json.loads(bl.download_as_text()) if r.get("time_key", "")[:10] == d]
            except Exception as e:  # noqa: BLE001  檔案啱啱俾上載程式覆寫緊
                print("rvol 讀唔到", d, e)
                continue
            orb = [r for r in k if "09:16" <= r["time_key"][11:16] <= "09:20"]
            rest = [r for r in k if "09:21" <= r["time_key"][11:16] <= "16:30"]
            if rest and rest[-1]["time_key"][11:16] == "16:30":
                cache[d] = {"orb": orb, "rest": rest}
        if len(orb) >= 4:
            days.append((d, orb, rest))
    try:
        cache_blob.upload_from_string(json.dumps(cache), content_type="application/json")
    except Exception as e:  # noqa: BLE001
        print("rvol 快取寫唔到：", e)
    rows = []
    for i, (d, orb, rest) in enumerate(days):
        if i < 14 or d < RVOL_START:
            continue
        prev = [sum(r["volume"] for r in o) for _, o, _ in days[i - 14:i]]
        avg = sum(prev) / 14
        v = sum(r["volume"] for r in orb)
        rv = v / avg if avg else 0
        if rv < 2:
            continue
        o, c = orb[0]["open"], orb[-1]["close"]
        side = (c > o) - (c < o)
        if side == 0:
            continue
        stop = min(r["low"] for r in orb) if side > 0 else max(r["high"] for r in orb)
        row = {"date": d, "mkt": "HSI", "prod": "MHI", "src": "hsi_rvol", "phase": "forward", "kind": "rvol", "side": side,
               "level": c, "fill": c, "stop": stop, "rvol": round(rv, 2)}
        ex = why = None
        for r in rest:
            if (side > 0 and r["low"] <= stop) or (side < 0 and r["high"] >= stop):
                ex, why = stop, "止蝕"
                break
        done = rest and rest[-1]["time_key"][11:16] == "16:30"
        if ex is None and done:
            ex, why = rest[-1]["close"], "日市收市"
        if ex is None:
            row["status"] = "open"
        else:
            pts = (ex - c) * side - COST["HSI"]
            row.update({"status": "closed", "exit": ex, "why_exit": why, "net_pts": round(pts, 1), "net_r": round(pts / abs(c - stop), 3) if c != stop else None})
        rows.append(row)
    return rows


def hsi_brk_rows(d1):
    """#2051：HSI 穿位追，止蝕位另一邊 1.5 ATR、止賺 0.5 ATR，用 HSI 期貨日線（futu）；只計 11-19 起成交／掛單。"""
    import hsi_breakout_2051 as brk
    bars = [tuple(r[:5]) for r in d1]
    rows = []
    for t in brk.run(bars, 1.5, 0.5, with_open=True):
        if t["date"] < BRK_START and t["status"] != "pending":   # 掛緊嘅單（信號日可以早過 11-19）照列，成交日一定 ≥ 11-19
            continue
        rows.append({"date": t["date"], "mkt": "HSI", "prod": "MHI", "src": "hsi_brk", "phase": "forward", "kind": "breakout",
                     "side": t["side"], "level": t["lv"], "status": t["status"], "fill": t.get("fill"), "exit": t.get("exit"),
                     "why_exit": t.get("why"), "net_pts": round(t["pts"], 1) if "pts" in t else None,
                     "net_r": round(t["r"], 3) if "r" in t else None})
    return rows   # IDEAS #2050：HSI 月頭第 1 日日市做好，12 月起前向


def hsi_tom_rows(h1):
    """#2050：每月第 1 個交易日 09:00 嗰支 1 小時 K 開市買、16:00 嗰支收市平（日市 09:15→16:30），1 張 MHI，扣 4.12 點。"""
    days = {}
    for t, o, h, l, c in h1:
        d, hh = t[:10], int(t[11:13])
        if 9 <= hh <= 16:
            days.setdefault(d, []).append((hh, o, c))
    firsts = {}
    for d in sorted(days):
        if any(hh == 9 for hh, _, _ in days[d]):
            firsts.setdefault(d[:7], d)
    rows = []
    for mon, d in sorted(firsts.items()):
        if mon < TOM_START:
            continue
        bs = sorted(days[d])
        done = bs[-1][0] == 16 and any(t[:10] > d for t, *_ in h1)
        o = bs[0][1]
        r = {"date": d, "mkt": "HSI", "prod": "MHI", "src": "hsi_tom", "phase": "forward", "side": 1, "level": o, "kind": "tom"}
        if done:
            pts = bs[-1][2] - o - COST["HSI"]
            r.update({"status": "closed", "fill": o, "exit": bs[-1][2], "why_exit": "日市收市", "net_pts": round(pts, 1), "net_r": None})
        else:
            r.update({"status": "open", "fill": o})
        rows.append(r)
    return rows


def _row(r, date, m, c, src, pub_date=None):
    # 登記：「前向＝11-19 起發佈」→ 有發佈時間就用發佈日（香港時間）判前向／回溯
    ph = pub_date or date
    r.update({"date": date, "mkt": m, "prod": PROD[m], "kind": c["kind"], "why_call": (c.get("why") or c.get("note") or "")[:60],
              "src": src, "phase": "forward" if ph >= FWD_START else "back"})
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--md", action="store_true")
    a = ap.parse_args()
    from google.cloud import storage
    b = storage.Client().bucket(BUCKET)
    data = {m: json.loads(b.blob(f"ops/longfei/analyst/data/{m}.json").download_as_text()) for m in AI_MKTS}
    rows = []
    # ① AI 分析專欄（每朝 08:20，學使用者寫法自動寫）
    for bl in sorted(b.list_blobs(prefix="ops/longfei/analyst/daily/"), key=lambda x: x.name):
        if not bl.name.endswith(".json"):
            continue
        doc = json.loads(bl.download_as_text())
        gen = doc.get("generated_hkt")
        if not gen:
            continue
        pub = datetime.strptime(gen[:16], "%Y-%m-%d %H:%M").replace(tzinfo=HKT)
        for c in doc.get("calls", []):
            m = c.get("market")
            if m not in AI_MKTS or c.get("kind") not in KINDS or c.get("level") is None:
                continue
            rows.append(_row(simulate(m, c, pub, data[m]["h1"], data[m]["d1"]), doc.get("date", ""), m, c, "ai"))
    # ①b 11-19 起：每日九篇（ES／NQ 盤前、盤中、盤後）ops/longfei/analyst/posts/calls/<日>_<市場>_<篇>.json，用 generated_hkt 掛單。
    #     去重（IDEAS #2046 11-19 登記）：同市場、同方向、價位差 < 0.05×ATR，而且距離上一個同樣價位發佈 < 7 日 → 當重複唔再掛
    seen = []
    for bl in sorted(b.list_blobs(prefix="ops/longfei/analyst/posts/calls/"), key=lambda x: x.name):
        if not bl.name.endswith(".json"):
            continue
        try:
            doc = json.loads(bl.download_as_text())
        except Exception as e:  # noqa: BLE001
            print("posts 讀唔到", bl.name, e)
            continue
        gen = doc.get("generated_hkt")
        if not gen:
            continue
        pub = datetime.strptime(gen[:16], "%Y-%m-%d %H:%M").replace(tzinfo=HKT)
        for c in doc.get("calls", []):
            m = c.get("market") or doc.get("market")
            if m not in AI_MKTS or c.get("kind") not in KINDS or c.get("level") is None:
                continue
            r = simulate(m, c, pub, data[m]["h1"], data[m]["d1"])
            lv, sd, atr = float(c["level"]), r.get("side"), r.get("atr")
            dup = atr and any(x[0] == m and x[2] == sd and abs(x[1] - lv) < 0.05 * atr and (pub - x[3]).days < 7 for x in seen)
            if dup:
                continue
            if sd:
                seen.append((m, lv, sd, pub))
            rows.append(_row(r, doc.get("date", ""), m, c, "ai"))
    # ② 使用者自己寫嘅價位（user_calls.json；冇發佈時間就當嗰日 23:59 香港時間先掛單，保守、唔偷睇）
    try:
        ucalls = json.load(open(USER_CALLS, encoding="utf-8")).get("calls", [])
    except OSError:
        ucalls = []
    for c in ucalls:
        m = c.get("market")
        if m not in AI_MKTS or c.get("kind") not in KINDS or c.get("level") is None or not c.get("date"):
            continue
        pub = datetime.strptime(c.get("pub_hkt") or f"{c['date']} 23:59", "%Y-%m-%d %H:%M").replace(tzinfo=HKT)
        if c.get("cond_type"):                      # 11-18 修訂：有條件嘅價位，cond_by 嗰日（美東）日線收市成立先掛單
            closes = {r[0]: r[4] for r in data[m]["d1"]}
            cb, cl = c.get("cond_by") or c["date"], float(c["cond_level"])
            if cb not in closes:
                rows.append(_row({"status": "pending", "why": "等條件日收市", "level": float(c["level"])}, c["date"], m, c, "user", (c.get("pub_hkt") or "")[:10] or None))
                continue
            ok = closes[cb] < cl if c["cond_type"] == "close_below" else closes[cb] > cl
            if not ok:
                rows.append(_row({"status": "cond_fail", "why": f"{cb} 收 {closes[cb]:g} 條件唔成立", "level": float(c["level"])}, c["date"], m, c, "user", (c.get("pub_hkt") or "")[:10] or None))
                continue
            act = datetime.strptime(f"{cb} 17:00", "%Y-%m-%d %H:%M").replace(tzinfo=TZ[m]).astimezone(HKT)
            pub = max(pub, act)
        rows.append(_row(simulate(m, c, pub, data[m]["h1"], data[m]["d1"]), c["date"], m, c, "user", (c.get("pub_hkt") or "")[:10] or None))
    # ③ #2050 HSI 月頭第 1 日日市（12 月起）
    try:
        hsi = json.loads(b.blob("ops/longfei/analyst/data/HSI.json").download_as_text())
        rows += hsi_tom_rows(hsi["h1"])
        rows += hsi_brk_rows(hsi["d1"])
        rows += hsi_rvol_rows(b)
    except Exception as e:  # noqa: BLE001
        print("HSI 月頭讀唔到：", e)
    pick = lambda src, ph: [r for r in rows if r["src"] == src and r["phase"] == ph]
    out = {"updated_hkt": datetime.now(HKT).strftime("%Y-%m-%d %H:%M"), "ideas": 2046, "forward_start": FWD_START,
           "forward": summarize(pick("ai", "forward")), "back": summarize(pick("ai", "back")),
           "user_forward": summarize(pick("user", "forward")), "user_back": summarize(pick("user", "back")), "rows": rows}
    b.blob("longfei/forward/analyst_targets.json").upload_from_string(json.dumps(out, ensure_ascii=False), content_type="application/json")
    if a.md:
        for ph in ("forward", "back", "user_forward", "user_back"):
            s = out[ph]
            print(f"{ph}: calls {s['calls']}、skip {s['skip']}、等緊 {s['pending']}、持倉 {s['open']}、冇成交 {s['nofill']}（{s['nofill_ratio']}）、"
                  f"已平 {s['closed']}、平均 {s['avg_r']}R、t {s['t']}、勝率 {s['win']}、淨點 {s['sum_pts']}、過 {s['pass']}")
    else:
        print(json.dumps({k: out[k] for k in ("forward", "back", "user_forward", "user_back")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
