"""[R352] 真倉成交簿（使用者 10-30「真倉績效／模擬倉績效分開」）：EA 心跳冇逐筆成交，只有 positions 同 realized_total（自 InpLedgerStart 累計，按 magic）。
每個心跳：見到新倉就記開倉快照（初始止損畀 R 用）；有倉 → 冇倉（或換咗 ticket）就用 realized_total 差額記一筆（HKD，含佣金／隔夜息）。
出場價由 HKD 盈虧反推（÷ HKD_PER_USD ÷ 手數 ÷ 合約），標「估」。純函數＋state dict，921（main）同 932（follower）共用。
部署前嘅單由 GCS <prefix>book_seed.json 補（list，欄位同下面 make 一樣；只喺 GCS，唔入 repo）。"""
import time

import config

MAX = 300
UNSEEN_MIN_HKD = 1.0      # [11-09] 心跳之間開完又平（冇見過倉位）但 realized_total 變咗 ≥ 呢個數 → 照記一筆
KEYS = ("ticket", "side", "lots", "entry", "stop", "target", "opened_ts")


def _f(v):
    try:
        return None if v in (None, "") else float(v)
    except (TypeError, ValueError):
        return None


def make(o, pnl_hkd, closed_ts, contract=None, hkd_per_usd=None):
    """一筆已平倉紀錄。o＝開倉快照（side／lots／entry／stop 初始止損／opened_ts／ticket，可加 ch 等）。"""
    contract = contract or config.CONTRACT_SIZE
    hkd_per_usd = hkd_per_usd or config.HKD_PER_USD
    side, lots, entry, stop0 = int(o.get("side") or 0), _f(o.get("lots")), _f(o.get("entry")), _f(o.get("stop"))
    exit_ = r = None
    if side and lots and entry is not None:
        move = pnl_hkd / hkd_per_usd * (config.QUOTE_PER_USD or 1.0) / (lots * contract)      # HKD → 美元 → 報價貨幣 → 每單位價差
        exit_ = round(entry + side * move, config.PRICE_DIGITS)
        base = _f(o.get("decision_price"))
        base = entry if base is None else base                       # R 分母同 TEST_RESULTS 一致：AI 決策價（跟單＝訊號價）到初始止損；冇就用成交價
        if stop0 is not None and abs(base - stop0) > 0:
            r = round(side * (exit_ - entry) / abs(base - stop0), 2)
    rec = {"ticket": o.get("ticket"), "side": side, "lots": lots, "entry": entry, "stop0": stop0, "exit_est": exit_,
           "opened_ts": o.get("opened_ts"), "closed_ts": closed_ts, "pnl_hkd": round(float(pnl_hkd), 2), "r": r}
    if lots and entry is not None and stop0 is not None:          # [R363] 每張開倉風險（HKD）：|入場−初始止損|×手數×合約×HKD
        rec["risk_hkd"] = round(abs(entry - stop0) * lots * contract * hkd_per_usd / (config.QUOTE_PER_USD or 1.0), 2)
    for k in ("ch", "id", "decision_price"):
        if o.get(k) is not None:
            rec[k] = o[k]
    return rec


def reprice(rec, exit_price, tag):
    """[11-16] 人手平倉（成交 magic＝0，EA 累計已實現唔計）：用估算出場價重算 exit_est／r／pnl_hkd，加 est=True 同 tag（manual／sl_est）。純函數，回傳新 dict。"""
    side, lots, entry, stop0 = int(rec.get("side") or 0), _f(rec.get("lots")), _f(rec.get("entry")), _f(rec.get("stop0"))
    if not side or not lots or entry is None or exit_price is None:
        return {**rec, "est": True, tag: True}
    out = {**rec, "exit_est": round(float(exit_price), config.PRICE_DIGITS), "est": True, tag: True}
    out["pnl_hkd"] = round(side * (float(exit_price) - entry) * lots * config.CONTRACT_SIZE * config.HKD_PER_USD / (config.QUOTE_PER_USD or 1.0), 2)
    base = _f(rec.get("decision_price")); base = entry if base is None else base
    if stop0 is not None and abs(base - stop0) > 0:
        out["r"] = round(side * (float(exit_price) - entry) / abs(base - stop0), 2)
    return out


def manual_fix(rec, price, ours_closed, tol=0.1):
    """[11-16 總指揮同意嘅 A 方案] 倉冇咗、累計已實現冇變（pnl_hkd≈0）、又唔係我哋發嘅平倉 → 當人手平倉，用心跳價估；
    如果心跳價已經去到初始止損附近（距離 ≤ tol×風險，或者已經穿過），當伺服器端止蝕、用止損價估（唔算人手）。其他情況原樣回傳。"""
    if ours_closed or rec.get("unseen") or abs(float(rec.get("pnl_hkd") or 0.0)) >= 0.01 or price is None:
        return rec
    side, entry, stop0 = int(rec.get("side") or 0), _f(rec.get("entry")), _f(rec.get("stop0"))
    if not side or entry is None:
        return rec
    if stop0 is not None and abs(entry - stop0) > 0 and side * (float(price) - stop0) <= tol * abs(entry - stop0):
        return reprice(rec, stop0, "sl_est")
    return reprice(rec, price, "manual")


def track(state, prev_pos, pos, realized, now=None, extra=None, unseen=None):
    """每個心跳叫一次（要喺 lots_ladder.live_close 之前，借佢嘅 lots_realized_ref 做後備參考點）。
    extra(pos) → dict：開倉快照額外欄位（例如跟單頻道）。回傳新記錄 list（通常 0 或 1 筆）。
    unseen() → dict 或 None：[11-09] 開倉同平倉喺兩個心跳之間完成（心跳從來冇見到倉位），用嚟補開倉資料（side／lots／entry／stop／ch…）；
    冇俾都照記（只有 HKD），標 unseen=True。之前呢種單會漏記，令策略停線少計。"""
    if state is None:
        return []
    now = time.time() if now is None else now
    out = []
    realized = _f(realized)
    prev_t, cur_t = (prev_pos or {}).get("ticket"), (pos or {}).get("ticket")
    closed = bool(prev_pos) and (not pos or (prev_t is not None and cur_t is not None and prev_t != cur_t))
    if closed and realized is not None:
        ref = state.get("book_ref")
        ref = state.get("lots_realized_ref") if ref is None else ref
        if ref is not None:
            o = state.get("book_open") or {}
            if o.get("ticket") != prev_t:
                o = {**{k: prev_pos.get(k) for k in KEYS}, **((extra(prev_pos) if extra else None) or {})}
            out.append(make(o, round(realized - float(ref), 2), now))
            state["book"] = [*(state.get("book") or []), *out][-MAX:]
        state.pop("book_open", None)
        state["book_ref"] = realized
    if pos:
        o = state.get("book_open")
        if not o or o.get("ticket") != cur_t:
            state["book_open"] = {**{k: pos.get(k) for k in KEYS}, **((extra(pos) if extra else None) or {})}
        elif extra and any(o.get(k) is None for k in ("ch", "decision_price")):      # 跟單 ack／決策可能遲過第一個有倉心跳：補返
            o.update({k: v for k, v in ((extra(pos) or {}).items()) if o.get(k) is None and v is not None})
    elif realized is not None:
        ref = state.get("book_ref")
        if ref is not None and not prev_pos and abs(realized - float(ref)) >= UNSEEN_MIN_HKD:
            o = (unseen() if unseen else None) or {}
            rec = {**make(o, round(realized - float(ref), 2), now), "unseen": True}
            out.append(rec)
            state["book"] = [*(state.get("book") or []), rec][-MAX:]
        state["book_ref"] = realized
    return out


def merged(book, seed):
    """seed（部署前）＋成交簿；成交簿只取 seed 最後一筆之後平倉嘅，按平倉時間排。"""
    seed = [x for x in (seed or []) if isinstance(x, dict) and x.get("closed_ts")]
    last = max((x["closed_ts"] for x in seed), default=0)
    rows = seed + [x for x in (book or []) if (x.get("closed_ts") or 0) > last]
    return sorted(rows, key=lambda x: x.get("closed_ts") or 0)


def summary(rows, now=None, day_key=None, week_key=None):
    """HKD 指標：筆數、勝負、勝率、獲利因子、最大回撤、平均 R、累計、今日、本週（按 day_key／week_key，預設 HKT）。"""
    import market
    now = time.time() if now is None else now
    day_key = day_key or (lambda ts: market.fmt_hkt(ts, "%Y-%m-%d"))
    week_key = week_key or (lambda ts: time.strftime("%G-W%V", time.gmtime(ts + 8 * 3600)))
    pnls = [float(x.get("pnl_hkd") or 0.0) for x in rows]
    wins, losses = [p for p in pnls if p > 0], [-p for p in pnls if p < 0]
    cum = peak = dd = 0.0
    for p in pnls:
        cum += p
        peak = max(peak, cum)
        dd = max(dd, peak - cum)
    rs = [x["r"] for x in rows if x.get("r") is not None]
    today, week = day_key(now), week_key(now)
    return {"n": len(pnls), "wins": len(wins), "losses": len(losses), "flat": len(pnls) - len(wins) - len(losses),
            "win_rate": (len(wins) / len(pnls)) if pnls else None,
            "pf": (round(sum(wins) / sum(losses), 2) if wins and losses else None),
            "max_dd": round(dd, 2) if pnls else None, "avg_r": (round(sum(rs) / len(rs), 2) if rs else None),
            "total": round(sum(pnls), 2),
            "today": round(sum(float(x.get("pnl_hkd") or 0) for x in rows if day_key(x["closed_ts"]) == today), 2),
            "today_n": sum(1 for x in rows if day_key(x["closed_ts"]) == today),
            "today_basis": "香港時間 00:00 起平倉（同 EA daily_pnl 嘅 MT5 伺服器日唔同）",   # 10-30 總指揮：today −678.37 vs EA −86.76，差喺 HKT 00:00–06:00 平倉嘅單
            "week": round(sum(float(x.get("pnl_hkd") or 0) for x in rows if week_key(x["closed_ts"]) == week), 2),
            "first_ts": rows[0]["closed_ts"] if rows else None}


CH_NAMES = {"5231": "…5231 CTC", "0342": "…0342 Gold Brother", "7713": "…7713 DAN", "5117": "…5117 黃金戰鬥機"}


def session_of(ts):
    """開倉時段（UTC）：亞洲 22:00–07:00、倫敦 07:00–13:00、紐約 13:00–22:00。"""
    if not ts:
        return "未知"
    h = time.gmtime(ts).tm_hour
    return "亞洲（22–07 UTC）" if (h >= 22 or h < 7) else ("倫敦（07–13 UTC）" if h < 13 else "紐約（13–22 UTC）")


def breakdown(rows, key):
    """[R352c] 按 key(row) 分組嘅 summary（使用者 10-30「921／932 再細分」）；回傳 [(組名, summary)]，按筆數多到少。"""
    groups = {}
    for x in rows:
        groups.setdefault(key(x), []).append(x)
    return sorted(((k, summary(v)) for k, v in groups.items()), key=lambda kv: -kv[1]["n"])


def view(state, seed, account=None, now=None, max_rows=200):
    """status／頁面用：逐筆（最新 max_rows，頁面用捲軸）＋指標＋分組＋EA 自己 magic 今日／累計（HKD）。"""
    rows = merged((state or {}).get("book"), seed)
    acct = account or {}
    groups = []
    if any(x.get("ch") for x in rows):
        groups.append(("頻道", breakdown(rows, lambda x: CH_NAMES.get(str(x.get("ch") or ""), "…" + str(x.get("ch") or "—")))))
    groups.append(("方向", breakdown(rows, lambda x: "好（BUY）" if (x.get("side") or 0) > 0 else "淡（SELL）")))
    if not any(x.get("ch") for x in rows):
        groups.append(("開倉時段", breakdown(rows, lambda x: session_of(x.get("opened_ts")))))
        groups.append(("手數", breakdown(rows, lambda x: "—" if x.get("lots") is None else f"{x['lots']:.2f} 手")))
    return {"rows": rows[-max_rows:][::-1], "summary": summary(rows, now), "seeded": len(seed or []), "groups": groups,
            "ea_daily_hkd": _f(acct.get("daily_pnl")), "ea_realized_hkd": _f(acct.get("realized_total")),
            "open": (state or {}).get("book_open")}
