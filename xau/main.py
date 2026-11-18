"""🌌 天覆陣：XAUUSD CFD（MT5）Claude 決策服務 — Cloud Run 入口。

流程（每個 EA 心跳）：
  1. 權杖檢查 → 2. 累積 M1／M15 → 3. 戶口快照 → 4. 新 M1 收盤：紙上止損／止賺／最長持倉 →
  5. 要問先問 Claude（空倉而電閘 LOCK 或休市就唔問；空倉先用 GATE_MODEL 篩）→ 6. 硬性規則 →
  7. 影子：紙上模擬；實倉（XAU_EXECUTE=1）：排指令，心跳回應 cmd_text 由 EA 執行 → 8. 寫決策紀錄。
狀態全部喺 GCS `xau/` 前綴。
"""
import json
import time
import uuid

import functions_framework
from flask import Flask, current_app, jsonify, request as flask_request

import brain
import config
import executor
import market
import notify
import page
import paper
import rules
import storage
import signals
import follower
import student_live
import ai_entry
import g7_live
import combo_live
import hold_rules
import lots_ladder
import live_book
import reverse_live
import trend_live
import ea_registry   # noqa: E402  [EA v0.44] 自動搵簿
import data_block
import prescreen
import student
import tgsignal
from storage import StorageError

M1_FILE = config.PREFIX + "m1.json"
M15_FILE = config.PREFIX + "m15.json"
ACCOUNT_FILE = config.PREFIX + "account.json"
STATE_FILE = config.PREFIX + "state.json"
LESSONS_FILE = config.PREFIX + "lessons.md"
DECISIONS_PREFIX = config.PREFIX + "decisions/"
BARS_PREFIX = config.PREFIX + "bars/"                 # [R345] 全日 M1 存檔（xau/EURUSD_SIM_PLAN.md A1）
CONTROL_FILE = config.PREFIX + "control.json"      # 緊急停機開關、暫停開倉、本金（私人）、淨值高水位
TEST_CMD_FILE = config.PREFIX + "test_cmd.json"    # 階段 B 測試指令檔（XAU_TEST_CMDS=1 先讀；用過寫回 consumed）
BUNDLED_LESSONS = __file__.rsplit("/", 1)[0] + "/LESSONS.md"


def now_ts():
    return time.time()


def log_event(message, severity="INFO", **fields):
    print(json.dumps({"severity": severity, "message": message, **fields}, ensure_ascii=False, default=str), flush=True)


def load_lessons():
    try:
        text = storage.read_text(LESSONS_FILE)
    except StorageError:
        text = None
    if text is None:
        try:
            with open(BUNDLED_LESSONS, encoding="utf-8") as fh:
                text = fh.read()
        except OSError:
            return ""
    body = text.split("## 教學", 1)[1] if "## 教學" in text else text
    body = body.strip()
    return "" if body in ("", "（未有）") else body


_brain = None


def get_brain():
    global _brain
    if _brain is None:
        _brain = brain.ClaudeBrain(lessons_loader=load_lessons)
    return _brain


# ---------------------------------------------------------------------------
# 狀態
# ---------------------------------------------------------------------------
def load_state():
    try:
        state = storage.read_json(STATE_FILE, None)
    except StorageError as exc:
        log_event(f"⚠️ 狀態讀取失敗：{exc}", severity="WARNING")
        state = None
    base = paper.empty_state()
    base.update({"pending_cmds": [], "decisions": [], "usage_today": {"date": "", "decide": 0, "screen": 0,
                                                                        "cost_usd": 0.0, "ms": []}})
    if isinstance(state, dict):
        base.update(state)
    return base


def save_state(state):
    storage.write_json(STATE_FILE, state)


MODES = ("RUN", "PAUSE", "STOP")


def load_control():
    """唯一開關 GCS xau/control.json（冇網頁按鈕）。mode：RUN／PAUSE／STOP；set_by：user／ladder；
    auto_reset_day：紐約交易日，到咗自動返 RUN（只對 set_by=ladder 生效）；principal_hkd 私人。讀唔到當 STOP（fail-closed）。"""
    base = {"mode": "RUN", "reason": "", "set_by": "user", "set_at_utc": "", "auto_reset_day": None,
            "principal_hkd": None, "equity_peak": 0.0, "principal_seen": None, "alerts_sent": {}, "cum_loss_above": False, "cum_loss_day": ""}
    try:
        doc = storage.read_json(CONTROL_FILE, None)
    except StorageError as exc:
        log_event(f"⚠️ control.json 讀取失敗（當 STOP）：{exc}", severity="WARNING")
        return {**base, "mode": "STOP", "reason": "control.json 讀取失敗", "set_by": "system"}
    if isinstance(doc, dict):
        base.update({k: doc[k] for k in base if k in doc})
    if base["mode"] not in MODES:
        base["mode"] = "RUN"
    return base


def save_control(control):
    storage.write_json(CONTROL_FILE, control)


def set_mode(control, mode, reason, set_by, now, auto_reset_day=None):
    control.update(mode=mode, reason=reason, set_by=set_by, set_at_utc=market.fmt_utc(now), auto_reset_day=auto_reset_day)
    log_event(f"🔀 [{config.TEAM_NAME}] 模式 → {mode}（{set_by}）：{reason}", severity="WARNING" if mode != "RUN" else "INFO", component="mode")


def rule_offset(now):
    """[R362] 券商時區規則：UTC+2，美國夏令時期間 UTC+3（XAU_SERVER_TZ_RULE=ny）；off 回 None。"""
    if (config.SERVER_TZ_RULE or "").lower() != "ny":
        return None
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo
    return (3 if datetime.fromtimestamp(now, timezone.utc).astimezone(ZoneInfo("America/New_York")).dst() else 2) * 3600


_OFFSET_WARN = {"ts": 0.0}


def measured_offset(payload, now):
    """心跳估出嚟嘅時差：有 server_time 就用（取整到分鐘），否則用剛收盤嗰根 M1 嘅時間（取整到 15 分鐘）。"""
    st = market.to_float(payload.get("server_time"))
    if st:
        return int(round((st - now) / 60.0) * 60)
    m1 = payload.get("m1_ohlc") if isinstance(payload.get("m1_ohlc"), dict) else {}
    t = market.to_float(m1.get("time"))
    if not t:
        return None
    return int(round((t - now) / 900.0) * 900)


def server_offset(payload, now):
    """EA 送嘅時間（MT5 伺服器時間）同真 UTC 嘅差（秒）。
    [R362] 有券商時區規則就用規則值：週末／休市時 EA 嘅 server_time 停喺星期五收市，用佢估會差成日（11-01 發現：
    星期五 K 線被錯時存去星期六／日）。心跳估出嚟同規則唔同就寫 WARNING（每小時最多一次），但照用規則值。冇規則先用心跳估。"""
    meas = measured_offset(payload, now)
    rule = rule_offset(now)
    if rule is None:
        return meas or 0
    if meas is not None and meas != rule and now - _OFFSET_WARN["ts"] > 3600:
        _OFFSET_WARN["ts"] = now
        log_event(f"⚠️ [{config.TEAM_NAME}] 伺服器時差：心跳估 {meas / 3600:+.2f} 小時，同券商規則 {rule / 3600:+.0f} 小時唔同（休市時 server_time 停住屬正常），用規則值",
                  severity="WARNING", component="ea")
    return rule


def own_positions(payload, offset=0):
    """EA 心跳 positions[]（EA 已只數自己 magic）→ 乾淨列表；open_time 係伺服器時間，減 offset 換成 UTC（最長持倉用）。"""
    out = []
    for p in (payload.get("positions") or []) if isinstance(payload.get("positions"), list) else []:
        if not isinstance(p, dict):
            continue
        side = 1 if str(p.get("side") or "").upper() == "BUY" else -1
        entry, lots = market.to_float(p.get("entry")), market.to_float(p.get("lots"))
        if entry is None or lots is None:
            continue
        out.append({"ticket": p.get("ticket"), "side": side, "entry": entry, "lots": lots,
                    "stop": (market.to_float(p.get("sl")) or None), "target": (market.to_float(p.get("tp")) or None),
                    "opened_ts": ((market.to_float(p.get("open_time")) or 0) - offset) if market.to_float(p.get("open_time")) else 0})
    return out


def _last_close(state):
    """[R355] 最後一張平倉：真倉用成交簿（pnl_hkd），紙上用 trades（pnl_usd）。"""
    if config.book_live():
        t = (state.get("book") or [None])[-1]
        return {"side": t.get("side"), "closed_ts": t.get("closed_ts"), "pnl": t.get("pnl_hkd")} if t else None
    t = (state.get("trades") or [None])[-1]
    return {"side": t.get("side"), "closed_ts": t.get("closed_ts"), "pnl": t.get("pnl_usd")} if t else None


def _open_meta(state, pos):
    """[R352] 開倉快照加 AI 決策價：開倉前 10 分鐘內最近一次 OPEN 決策。"""
    t = pos.get("opened_ts") or now_ts()
    d = next((x for x in reversed(state.get("decisions") or []) if str(x.get("final") or "").startswith("OPEN") and t - 600 <= (x.get("ts") or 0) <= t + 120), None)
    return {"decision_price": d.get("price")} if d else {}


def _h4_status():
    try:
        import h4_trend
        return h4_trend.status()
    except Exception:  # noqa: BLE001
        return None


def live_book_seed(prefix):
    """[R352] 部署前嘅真倉單（GCS <prefix>book_seed.json，只喺 GCS）；冇就 []。"""
    try:
        seed = storage.read_json(prefix + "book_seed.json", [])
    except StorageError:
        return []
    return seed if isinstance(seed, list) else []


def live_position(account):
    """實倉模式：持倉以 EA 心跳為準（最多 1 張；多過 1 張取最早嗰張，並記警告）。"""
    pos = (account or {}).get("positions") or []
    if not pos:
        return None
    if len(pos) > 1:
        log_event(f"⚠️ [{config.TEAM_NAME}] EA 回報 {len(pos)} 張自己 magic 嘅倉（應該最多 1 張）", severity="WARNING", component="ea")
    p = sorted(pos, key=lambda x: x.get("opened_ts") or 0)[0]
    return {**p, "decision_id": None, "source": "ea"}


def pending_has(state, op):
    now = now_ts()
    return any((not c.get("acked")) and c["text"].startswith(op + "|") and now - c["ts"] < executor.CMD_TTL_SEC
               for c in (state.get("pending_cmds") or []))


def _reverse_emit(kind, now, **kw):
    """[R369] 921 影子事件 → 921 反向真倉（只係事後寫事件，唔改 921 決策；出錯只記 WARNING）。"""
    if config.book_live() or not reverse_live.enabled():
        return
    try:
        reverse_live.emit(kind, now, **kw)
    except Exception as exc:  # noqa: BLE001
        log_event(f"⚠️ [{config.TEAM_NAME}] 921 反向事件寫入失敗（唔影響 921）：{type(exc).__name__}: {exc}", severity="WARNING", component="reverse")


def risk_ladder(state, control, account, bar, now):
    """使用者 10-20：真倉同真倉戶口共用，日蝕只計天覆陣自己嘅單（模擬＝紙上；真倉＝EA 按 magic 回報）；
    「自己嘅權益」= 本金 + 累計已實現 + 浮動；保證金水平係戶口級。"""
    principal = market.to_float(control.get("principal_hkd"))
    scope = "paper"
    if config.EXECUTE:
        # 真倉：EA 回報（戶口貨幣 HKD）。v0.35 起優先用 bots_*（天覆陣全部產品合計：InpBotMagics，唔計手動單同其他 EA）——
        # 戶口總階梯（xau/ACCOUNT_LADDER.md 方案 A，使用者 10-21 批）；冇 bots_* 就退回自己 magic（daily_pnl／floating／realized_total）。
        if market.to_float(account.get("bots_daily_pnl")) is not None:
            scope = "account"
            floating = market.to_float(account.get("bots_floating"), 0.0) or 0.0
            daily_hkd = (market.to_float(account.get("bots_daily_pnl"), 0.0) or 0.0) + floating
            cum_hkd = (market.to_float(account.get("bots_realized_total"), 0.0) or 0.0) + floating
        else:
            scope = "own"
            floating = market.to_float(account.get("floating"), 0.0) or 0.0
            daily_hkd = (market.to_float(account.get("daily_pnl"), 0.0) or 0.0) + floating
            cum_hkd = (market.to_float(account.get("realized_total"), 0.0) or 0.0) + floating
        daily_usd, cum_usd = daily_hkd / config.HKD_PER_USD, cum_hkd / config.HKD_PER_USD
    else:
        daily_usd = paper.daily_pnl_usd(state, market.ny_day_start_ts(now), bar["close"])
        cum_usd = paper.cumulative_pnl_usd(state, bar["close"])
    own_equity = (principal + cum_usd * config.HKD_PER_USD) if principal else None
    if principal and control.get("principal_seen") != principal:      # 本金改咗（入金／出金／測試）：高水位重設為當時權益，免得回撤警報亂響
        control["principal_seen"] = principal
        control["equity_peak"] = round(own_equity, 2)
        log_event(f"ℹ️ [{config.TEAM_NAME}] 本金已更新，高水位重設", component="ladder")
    if config.HWM_START and own_equity is not None and control.get("hwm_start") != config.HWM_START:   # [11-07 HWM-C] 轉實倉日／觸發後重開
        control["hwm_start"] = config.HWM_START
        control["equity_peak"] = round(own_equity, 2)
        log_event(f"ℹ️ [{config.TEAM_NAME}] XAU_HWM_START={config.HWM_START}：高水位由當時權益重新起計", component="ladder")
    if own_equity is not None and own_equity > (control.get("equity_peak") or 0.0):
        control["equity_peak"] = round(own_equity, 2)
    lad = rules.ladder(principal_hkd=principal, own_equity=own_equity,
                       peak_equity=(control.get("equity_peak") if principal else None),
                       daily_pnl_hkd=daily_usd * config.HKD_PER_USD,
                       margin_level=market.to_float(account.get("margin_level")), night=market.is_night(now))
    own_daily = ((market.to_float(account.get("daily_pnl"), 0.0) or 0.0) + (market.to_float(account.get("floating"), 0.0) or 0.0)) if config.EXECUTE else None
    lad.update(own_equity_hkd=(round(own_equity, 2) if own_equity is not None else None),
               daily_pnl_hkd=round(daily_usd * config.HKD_PER_USD, 2), cum_pnl_usd=cum_usd, night=market.is_night(now),
               scope=scope, own_daily_pnl_hkd=(round(own_daily, 2) if own_daily is not None else None),
               level=("D" if lad["stop"] else ("B" if lad["pause"] else "A")))
    return lad


def apply_ladder(state, control, lad, bar, now, day, decision_id, rec):
    """模式轉換（只會自動改 set_by=ladder 嘅模式；使用者設嘅唔郁）同 Telegram 提示。回傳 True = 今根已經處理完（唔問 Claude）。"""
    mode, set_by = control["mode"], control.get("set_by")
    next_day = market.ny_date(now + 86400) if market.ny_date(now + 86400) != day else market.ny_date(now + 2 * 86400)
    # 自動重置：換日（日蝕）／保證金回升
    if set_by == "ladder" and mode != "RUN":
        if control.get("auto_reset_day") and day >= control["auto_reset_day"]:
            set_mode(control, "RUN", f"換日自動重開（{control.get('reason')}）", "ladder", now)
            notify.tg_send(f"▶ 換日自動重開（之前：{control.get('reason')}）")
        elif mode == "PAUSE" and not control.get("auto_reset_day") and not lad["pause"]:
            set_mode(control, "RUN", "保證金水平回升，自動解除停開新倉", "ladder", now)
            notify.tg_send("▶ 保證金水平回升，自動解除停開新倉")
        mode = control["mode"]
    # 累計虧損 ≥ 25%：當日事件（edge）——由未達升到達嗰下先觸發；daily 模式每日 ≥25% 都觸發
    above = bool(lad.get("cum_loss"))
    was_above = bool(control.get("cum_loss_above"))
    control["cum_loss_above"] = above
    cum_trip = above and (not was_above if config.CUM_LOSS_RETRIGGER == "edge" else control.get("cum_loss_day") != day)
    if cum_trip and mode == "RUN" and not lad["pause"]:
        control["cum_loss_day"] = day
        set_mode(control, "PAUSE", lad["cum_loss_text"], "ladder", now, auto_reset_day=next_day)
        notify.tg_send(f"⏸ {lad['cum_loss_text']}")
        mode = control["mode"]
    handled = False
    if lad["stop"] and mode != "STOP":
        why = "；".join(lad["reasons"])
        closed = None
        if config.book_live():
            rec["applied"] = (enqueue_cmd(state, "CLOSE", None, None, now, decision_id) if state.get("position") and not pending_has(state, "close") else "HOLD")
        else:
            closed = paper.force_close(state, bar, "日蝕 −" + f"{config.DAILY_LOSS_STOP_PCT:g}% 平倉停機", now)
            if closed:
                _reverse_emit("close", now, reason=closed["reason"])
        set_mode(control, "STOP", why, "ladder", now, auto_reset_day=next_day)
        rec.update(kind="ladder", action="CLOSE", final="CLOSE", reason=why,
                   paper_exit=({"reason": closed["reason"], "pnl_usd": closed["pnl_usd"]} if closed else rec.get("paper_exit")))
        notify.tg_send(f"🛑 {why}｜今日 {lad['daily_pnl_hkd']:+,.0f} 港幣｜紐約 17:00 換日自動重開")
        handled = True
    elif lad["pause"] and mode == "RUN":
        why = "；".join(lad["reasons"])
        set_mode(control, "PAUSE", why, "ladder", now, auto_reset_day=(next_day if lad["pause_kind"] == "daily" else None))
        notify.tg_send(f"⏸ {why}")
    # 只提示嘅警報：每個交易日每項一次（含 API key 到期前 KEY_WARN_DAYS 日）
    sent = control.setdefault("alerts_sent", {})
    if sent.get("day") != day:
        control["alerts_sent"] = sent = {"day": day}
    alerts = dict(lad.get("alerts") or {})
    _, days_left = market.key_expiry(now)
    if days_left is not None and days_left <= config.KEY_WARN_DAYS:
        alerts["api_key"] = (f"ANTHROPIC_API_KEY 仲有 {days_left:.0f} 日到期（{config.KEY_EXPIRES_UTC} UTC），請喺控制台換新 key"
                             if days_left > 0 else f"ANTHROPIC_API_KEY 已到期（{config.KEY_EXPIRES_UTC} UTC），決策會失敗")
    for key, text in alerts.items():
        if not sent.get(key):
            sent[key] = market.fmt_utc(now)
            notify.tg_send(f"⚠️ {text}（只提示，唔停唔鎖）")
            log_event(f"⚠️ [{config.TEAM_NAME}] {text}", severity="WARNING", component="ladder")
    return handled


# ---------------------------------------------------------------------------
# 決策
# ---------------------------------------------------------------------------
def compact(bars):
    return [[b["time"], b["open"], b["high"], b["low"], b["close"]] for b in bars]


def compact_live(bars, hour0):
    """本小時 M1：時間欄改「本小時第幾分鐘」（0–59），慳 10 位 epoch（③）；只送最近 M1_LIVE_MAX 根（④）。"""
    if config.M1_LIVE_MAX > 0:
        bars = bars[-config.M1_LIVE_MAX:]
    return [[int((b["time"] - hour0) // 60), b["open"], b["high"], b["low"], b["close"]] for b in bars]


def short_reason(text):
    n = config.REASON_MAX_CHARS
    return str(text or "")[:n] if n > 0 else ""


def decision_line(rec, price):
    """日誌行由 Python 組（使用者 10-23：Opus 唔講話）：動作｜價｜SL／TP｜信心｜標籤｜擋｜ms。"""
    nd = config.PRICE_DIGITS
    action, why = rec.get("final"), rec.get("rejected")
    parts = [f"{action}{' ← AI ' + str(rec.get('action')) if why else ''} @ {price:.{nd}f}"]
    if rec.get("stop") is not None:
        parts.append(f"SL {rec['stop']:.{nd}f}")
    if rec.get("target") is not None:
        parts.append(f"TP {rec['target']:.{nd}f}")
    if rec.get("confidence") is not None:
        parts.append(f"信心 {rec['confidence']:.2f}")
    if rec.get("reason"):
        parts.append(str(rec["reason"])[:80])
    if why:
        parts.append("擋：" + str(why))
    if rec.get("ms") is not None:
        parts.append(f"{rec['ms']} ms")
    return f"🧠 [{config.TEAM_NAME}] " + "｜".join(parts)


def build_context(state, m1, m15, account, now, day, ladder=None, control=None):
    # Prompt caching（使用者 10-21）：按「整點」切——上一個整點之前嘅 K 線一個鐘先變一次（可快取前段），本小時嘅先係即時部分
    hour0 = int(m1[-1]["time"]) // 3600 * 3600
    older, recent = [b for b in m15 if b["time"] < hour0][-config.M15_OLDER_MAX:], [b for b in m15 if b["time"] >= hour0]   # 固定根數 → 同一個鐘內內容唔變（慳成本 G）
    m1_older, m1_live = [b for b in m1[-180:] if b["time"] < hour0][-60:], [b for b in m1 if b["time"] >= hour0]   # 整點前最多 60 根（10-21 由 120 減，慳 token）；本小時嘅見 compact_live
    pos = state.get("position")
    last = m1[-1]["close"]
    position = None
    if pos:
        position = {"side": "LONG" if pos["side"] > 0 else "SHORT", "lots": pos["lots"], "entry": pos["entry"],
                    "stop": pos.get("stop"), "target": pos.get("target"),
                    "age_min": int((now - pos["opened_ts"]) / 60),
                    "unrealized_usd": round((last - pos["entry"]) * pos["side"] * config.CONTRACT_SIZE * pos["lots"] / (config.QUOTE_PER_USD or 1.0), 2)}
    return {
        "product": {"symbol": config.SYMBOL, "contract_size": config.CONTRACT_SIZE, "pip": config.PIP, "price_digits": config.PRICE_DIGITS,
                    "quote_currency": config.QUOTE_CCY, "description": config.PRODUCT_DESC,
                    "long_only": config.LONG_ONLY, "mode": "live" if config.book_live() else "shadow",
                    # ① 風控常數（10-23）：一日唔變，放入 1h 快取段；每分鐘變嘅留喺 risk
                    "risk_limits": {"lots": rules.lots(), "min_sl_price": config.MIN_SL_USD, "max_sl_price": config.MAX_SL_USD,
                                    "min_sl_pips": config.MIN_SL_PIPS, "max_sl_pips": config.MAX_SL_PIPS, "spread_price": config.SPREAD_USD,
                                    "min_confidence": config.MIN_CONFIDENCE, "max_trades_per_day": config.MAX_TRADES_PER_DAY,
                                    "max_hold_min": config.MAX_HOLD_MIN}},
        "bars_m15_older": compact(older),
        "time": market.session_text(now),
        "bars_m15_recent": compact(recent),
        "bars_m1_older": compact(m1_older),
        "bars_m1": compact_live(m1_live, hour0),
        "bars_m1_hour_utc": time.strftime("%H:%M", time.gmtime(hour0)),
        "atr": {"m1_14": market.wilder_atr(m1), "m15_14": market.wilder_atr(m15),
                "ea_m1": account.get("atr_m1"), "ea_m5": account.get("atr_m5"), "ea_m15": account.get("atr_m15")},
        "last_price": last,
        "account": {"currency": account.get("currency"), "equity": account.get("equity"),
                    "balance": account.get("balance"), "daily_pnl": account.get("daily_pnl")},
        "position": position,
        "risk": {"trades_today": paper.trades_today(state, day),
                 "ladder": {"level": (ladder or {}).get("level", "A"), "reasons": (ladder or {}).get("reasons", []),
                            "daily_pnl_hkd": (ladder or {}).get("daily_pnl_hkd"), "alerts": list((ladder or {}).get("alerts", {}).values())},
                 "mode": (control or {}).get("mode", "RUN"), "mode_reason": (control or {}).get("reason")},
        "recent_trades": [{"side": "LONG" if t["side"] > 0 else "SHORT", "entry": t["entry"], "exit": t["exit"],
                           "pnl_usd": t["pnl_usd"], "reason": t["reason"], "hold_min": t["hold_min"]}
                          for t in (state.get("trades") or [])[-5:]],
        "recent_decisions": [{"hkt": market.fmt_hkt(d["ts"]), "action": d.get("final"), "reason": short_reason(d.get("reason")),
                              **({"sid": d["signal_id"]} if d.get("signal_id") else {})}
                             for d in (state.get("decisions") or [])[-config.RECENT_DECISIONS:]],   # ② 6 → 3（10-23）
    }


def _bump_usage(state, kind, usage, ms, day):
    u = state.get("usage_today") or {}
    if u.get("date") != day:
        u = {"date": day, "decide": 0, "screen": 0, "cost_usd": 0.0, "ms": []}
    u[kind] = u.get(kind, 0) + 1
    u["cost_usd"] = round(u.get("cost_usd", 0.0) + (brain.cost_usd(usage) or 0.0), 4)
    u["ms"] = ((u.get("ms") or []) + [ms])[-300:]
    state["usage_today"] = u


def _record(state, rec, day):
    state["decisions"] = ((state.get("decisions") or []) + [rec])[-config.DECISION_LOG_MAX:]
    state["last_decision"] = rec
    try:
        storage.append_jsonl(f"{DECISIONS_PREFIX}{day}.jsonl", rec)
    except StorageError as exc:
        log_event(f"⚠️ 決策紀錄寫入失敗：{exc}", severity="WARNING")


def enqueue_cmd(state, action, stop, target, now, decision_id, px=None, account=None):
    lots = None
    if action in ("OPEN_LONG", "OPEN_SHORT") and config.RISK_SIZING:          # [R363] 按風險計手數（921／931 S1）
        import risk_size
        lots, info = risk_size.size((account or {}).get("equity"), px, stop, config.MAX_LOTS)
        state["risk_last"] = {**info, "ts": now, "id": str(decision_id)[:8]}
        if info.get("mode") == "fallback":
            log_event(f"⚠️ [{config.TEAM_NAME}] 按風險計手數：{info['why']}（{lots:.2f} 手）", severity="WARNING", component="risk")
        if lots == 0.0:
            log_event(f"🧮 [{config.TEAM_NAME}] 按風險計手數唔開：{info.get('why')}", component="risk")
            return None
    k = rules.widen_k()
    if action in ("OPEN_LONG", "OPEN_SHORT") and lots is None and k > 1.0:     # [R367] 固定手數模式：手數 ÷k（最少 0.01）
        import math
        lots = max(0.01, math.floor(rules.lots(state) / k / 0.01 + 1e-9) * 0.01)
    return executor.enqueue(state, action, stop, target, now, decision_id, note="AI決策", lots=lots,
                            px=px, dev=(config.MAX_ENTRY_SLIP or None))   # [R355] #145 P3：開倉帶決策價，EA v0.41 偏離太多唔開   # [R350] MT5 註解「天覆陣 AI決策 <id>」（使用者 10-28）


def cmd_text(state, now):
    return executor.cmd_text(state, now)


def in_active_hours(now):
    """XAU_ACTIVE_HOURS_UTC="07-17" → 07:00–16:59 UTC 先問；空＝全日。"""
    spec = (config.ACTIVE_HOURS_UTC or "").strip()
    if not spec or "-" not in spec:
        return True
    try:
        a, b = (int(x) for x in spec.split("-", 1))
    except ValueError:
        return True
    h = int(now // 3600) % 24
    return a <= h < b if a <= b else (h >= a or h < b)


def reuse_hold(state, m1, m15, now):
    """慳成本 F：上次真正問 Claude 係 HOLD、仲未過 REUSE_MAX_MIN 分鐘、價格變動 < REUSE_ATR_MULT × M1 ATR、
    冇新 M15 收盤 → 回傳原因（可以沿用）；否則 None。"""
    anchor, last = state.get("reuse_anchor") or {}, state.get("last_decision") or {}
    if not anchor or last.get("final") != "HOLD" or last.get("kind") not in ("decide", "screen", "reuse"):
        return None
    if now - anchor.get("ts", 0) > config.REUSE_MAX_MIN * 60:
        return None
    if m15 and anchor.get("m15_time") != m15[-1]["time"]:
        return None
    atr = market.wilder_atr(m1) or 0
    move = abs(m1[-1]["close"] - (anchor.get("price") or 0))
    if not atr or move >= config.REUSE_ATR_MULT * atr:
        return None
    return f"價格變動 {move:.{config.PRICE_DIGITS}f} < {config.REUSE_ATR_MULT:g}×ATR {atr:.{config.PRICE_DIGITS}f}、冇新 M15"


def process_bar(state, bar, m1, m15, account, now):
    """新 M1 收盤。回傳 (決策紀錄或 None, 摘要)。"""
    day = market.ny_date(now)
    exit_rec = None
    if config.book_live():
        prev_pos = state.get("position")
        state["position"] = live_position(account)       # 真倉：持倉以 EA 為準；止損止賺由伺服器端 SL／TP 執行
        pos_live = state["position"]
        try:   # [R352b] 成交簿只係紀錄：出錯唔可以拖垮心跳（持倉同步、手數階梯、落單照行）
            for t in live_book.track(state, prev_pos, pos_live, market.to_float(account.get("realized_total")), now=now, extra=lambda p: _open_meta(state, p)):   # [R352] 真倉成交簿
                log_event(f"📗 [{config.TEAM_NAME}] 真倉平倉 {t['pnl_hkd']:+.2f} HKD（{'' if t['r'] is None else format(t['r'], '+.2f') + 'R'}）", component="ea")
        except Exception as exc:  # noqa: BLE001
            log_event(f"⚠️ [{config.TEAM_NAME}] 真倉成交簿記錄失敗（唔影響交易）：{type(exc).__name__}: {exc}", severity="WARNING", component="ea")
        moved = lots_ladder.live_close(state, prev_pos, pos_live, market.to_float(account.get("realized_total")), now=now, note="ea", **rules.lots_ladder_kw())   # [R346]
        if moved:
            log_event(f"🪜 [{config.TEAM_NAME}] 手數階梯 {moved[0]:.2f} → {moved[1]:.2f}（平倉 {state['lots_log'][-1]['pnl']:+.2f} HKD）", component="ea")
        if pos_live and rules.hold_expired(pos_live.get("opened_ts") or now, now) and not pending_has(state, "close"):
            enqueue_cmd(state, "CLOSE", None, None, now, uuid.uuid4().hex)
            log_event(f"⏱ [{config.TEAM_NAME}] 最長持倉 {config.MAX_HOLD_MIN} 分鐘到，排 close", severity="WARNING", component="ea")
    else:
        exit_rec = paper.on_bar(state, bar, now)
        if exit_rec:
            log_event(f"📕 [{config.TEAM_NAME}] 紙上平倉 {exit_rec['reason']} {exit_rec['pnl_usd']:+.2f} USD", component="paper")
            _reverse_emit("close", now, reason=exit_rec["reason"])
    market_open = market.is_market_open(now)        # 黃金／外匯時段（market.py）；R253 後舊電閘已刪，舊規則只留 reference/legacy_rules.md
    control = load_control()
    ladder = risk_ladder(state, control, account, bar, now)
    state["ladder"] = ladder
    pos = state.get("position")
    decision_id = uuid.uuid4().hex
    rec = {"id": decision_id, "ts": now, "bar_time": bar["time"], "price": bar["close"],
           "ladder": ladder["level"], "mode": control["mode"], "execute": config.book_live()}
    if exit_rec:
        rec["paper_exit"] = {"reason": exit_rec["reason"], "pnl_usd": exit_rec["pnl_usd"]}
    handled = apply_ladder(state, control, ladder, bar, now, day, decision_id, rec)
    state["mode"] = {k: control.get(k) for k in ("mode", "reason", "set_by", "set_at_utc", "auto_reset_day")}
    try:
        save_control(control)
    except StorageError as exc:
        log_event(f"🚨 control.json 寫入失敗：{exc}", severity="ERROR")
    if handled:
        _record(state, rec, day)
        return rec, rec["reason"]
    if control["mode"] == "STOP":
        if config.book_live() and state.get("position") and not pending_has(state, "close"):   # 使用者／日蝕 STOP：真倉即排 close
            enqueue_cmd(state, "CLOSE", None, None, now, uuid.uuid4().hex)
            log_event(f"🛑 [{config.TEAM_NAME}] STOP 而有倉，排 close", severity="WARNING", component="ea")
        return None, f"STOP（{control.get('set_by')}）：{control.get('reason') or ''}"
    if not market_open:
        return None, "休市"
    if len(m15) < config.M15_MIN_BARS or len(m1) < 30:
        return None, f"歷史不足（M15 {len(m15)}／M1 {len(m1)} 根），累積中"

    can_open = control["mode"] == "RUN"
    block = None if can_open else f"PAUSE（{control.get('set_by')}）：{control.get('reason') or ''}"
    data_ev, data_info = data_block.check(state, now, day, log=log_event, tg=notify.tg_send)   # [R348] 數據前 N 小時唔開新倉；日曆壞咗照常＋每日提醒一次
    state["data_block"] = {"blocked": data_ev, "calendar_ok": data_info["calendar_ok"], "calendar_updated_utc": data_info["calendar_updated_utc"]}
    if data_ev:
        rec["data_block"] = data_ev["title"]
        if pos is None:                                   # 空倉：唔叫 AI，記一條 DATA 決策
            rec.update(kind="data", action="HOLD", final="HOLD", reason=f"📅 數據前 {config.DATA_BLOCK_HOURS:g} 小時唔開新倉：{data_block.text(data_ev)}", cost_usd=0.0, model="rules")
            rec["applied"] = "HOLD"
            _record(state, rec, day)
            return rec, f"數據封鎖：{data_ev['title']}"
        can_open = False                                  # 有倉：照管倉（止蝕／移損／平倉），但唔准開新倉
        block = f"數據封鎖：{data_block.text(data_ev)}"
    if pos is None and not in_active_hours(now):          # 慳成本 D：時段外空倉唔問 Claude（有倉照管）
        return None, f"時段外（XAU_ACTIVE_HOURS_UTC={config.ACTIVE_HOURS_UTC}），空倉唔問 Claude"
    reuse = reuse_hold(state, m1, m15, now) if pos is None and not config.SIGNAL_BOOK and config.REUSE_HOLD in ("on", "shadow") else None
    if reuse and config.REUSE_HOLD == "on":               # 慳成本 F：市況冇變沿用上次 HOLD
        rec.update(kind="reuse", action="HOLD", final="HOLD", reason=f"沿用上次 HOLD（{reuse}）")
        _record(state, rec, day)
        return rec, "沿用 HOLD"
    if not reuse:
        state["reuse_anchor"] = {"ts": now, "price": bar["close"], "m15_time": m15[-1]["time"] if m15 else None}
    if reuse:
        rec["reuse_shadow"] = reuse                       # shadow：照問，但記低「會沿用」，驗證有冇擋走開倉
    ps = None
    if pos is None and not config.SIGNAL_BOOK and prescreen.mode() != "off":   # 慳成本 S：空倉規則前篩（shadow 只記錄；on 時唔問 Opus）
        try:
            ps = prescreen.evaluate(m1, m15, bar["close"], state.get("prescreen_anchor"), account.get("server_offset"), now)
        except Exception as exc:                           # 前篩出錯唔可以阻住決策：當「要問」（fail-open），記 WARNING
            log_event(f"⚠️ [{config.TEAM_NAME}] prescreen 例外，當要問：{exc!r}", severity="WARNING", component="prescreen")
            ps = {"ask": True, "reasons": [f"prescreen 例外：{type(exc).__name__}"], "near": None}
        rec["prescreen"] = {"mode": prescreen.mode(), "ask": ps["ask"], "reasons": ps["reasons"], "near": ps["near"]}
        if prescreen.mode() == "on" and not ps["ask"]:
            state["prescreen_stats"] = prescreen.bump(state.get("prescreen_stats"), False)
            rec.update(kind="prescreen", action="HOLD", final="HOLD", reason="規則前篩：冇新 M15／價格冇變／唔貼關鍵位／冇急走，唔問", cost_usd=0.0, model="rules")
            rec["applied"] = "HOLD"
            _record(state, rec, day)
            return rec, "規則前篩：唔問"
        if ps["ask"]:                                      # 錨點只喺「規則會問」嗰分鐘更新（shadow 先模擬到 on 嘅行為）
            state["prescreen_anchor"] = {"ts": now, "price": bar["close"], "m15_time": m15[-1]["time"] if m15 else None}
    hr = hr_rule = None
    if pos is not None and hold_rules.mode() != "off":   # 慳成本 H：有倉時規則止損（shadow 只記錄；on 時規則處理、Opus 只喺特定分鐘問）
        hr = hold_rules.track(state.get("hold_rules"), pos, now)
        atr15 = market.wilder_atr(m15)
        hr_rule = hold_rules.suggest(pos, m1, atr15, bar["close"], hr.get("initial_stop"))
        r_hit_first = hr_rule.get("r_mult") is not None and hr_rule["r_mult"] >= hold_rules.BE_R and hr.get("r_hit_ts") is None
        if r_hit_first:
            hr["r_hit_ts"] = now
        ask = hold_rules.should_ask(hr, pos, bar["close"], atr15, m15[-1]["time"], now, r_hit_first)
        hr["last_m15_time"] = m15[-1]["time"]
        if ask:
            hr["last_ask_ts"] = now
        st = hr.setdefault("stats", {}); st["minutes"] = st.get("minutes", 0) + 1
        if not ask:
            st["rule_minutes"] = st.get("rule_minutes", 0) + 1       # on 模式下唔問 Opus 嘅分鐘（shadow＝估計可以慳幾多）
        rec["hold_rules"] = {"mode": hold_rules.mode(), "sl": hr_rule.get("sl"), "stage": hr_rule.get("stage"),
                             "r_mult": hr_rule.get("r_mult"), "reason": hr_rule.get("reason"), "ask": ask}
        state["hold_rules"] = hr
        if hold_rules.mode() == "on" and not ask:
            action, stop, target, why = "HOLD", None, None, None
            if hr_rule.get("sl") is not None:
                action, stop, target, why = rules.validate_decision(
                    {"action": "UPDATE_STOP", "stop_price": hr_rule["sl"], "target_price": None, "confidence": 1.0, "reason": "規則"},
                    position=pos, last=bar["close"], can_open=False, block_reason="規則", trades_today=paper.trades_today(state, day))
                if action == "UPDATE_STOP" and config.book_live() and pending_has(state, "modify"):
                    action, why = "HOLD", "上一個 modify 未 ack"
            rec.update(kind="hold_rules", action=action, final=action, stop=stop, target=target, rejected=why,
                       reason=f"規則止損（{hr_rule.get('reason')}）", cost_usd=0.0, model="rules")
            rec["applied"] = (enqueue_cmd(state, action, stop, target, now, decision_id) or "HOLD") if config.book_live() \
                else paper.apply(state, action, stop, target, bar, now, day, decision_id)
            _record(state, rec, day)
            if action == "UPDATE_STOP":
                log_event(f"📏 [{config.TEAM_NAME}] 規則移止損 → {stop:.{config.PRICE_DIGITS}f}（{hr_rule.get('reason')}）@ {bar['close']:.{config.PRICE_DIGITS}f}",
                          component="rules", action=action)
            return rec, rec["applied"]
    if config.SIGNAL_BOOK and pos is None and not config.SIG_S1_OPEN:      # [R353] SIG_S1_OPEN=0：唔問 Opus、唔開倉（學生已喺心跳前面交卷）
        return None, "931 S1 停開新倉（SIG_S1_OPEN=0；規則學生照行）"
    if config.SIGNAL_BOOK and pos is None and student_live.busy(now):    # [R358] 同戶口 931＋933 合共上限
        return None, f"933 學生真倉有倉／排緊開倉（同戶口合共上限 {config.STUDENT_MAX_CONCURRENT} 張），931 唔開新倉"
    active = signals.active(now, price=bar["close"]) if config.SIGNAL_BOOK else None
    if config.SIGNAL_BOOK and pos is None and not active:
        return None, "冇有效訊號（訊號書唔問 Claude）"
    ctx = build_context(state, m1, m15, account, now, day, ladder, control)
    if config.SIGNAL_BOOK:
        ctx["signals"] = active
    b = get_brain()
    if pos is None and config.GATE_MODEL and not config.SIGNAL_BOOK:     # 訊號書：有效訊號本身就係「值得睇」，唔使 Haiku 篩
        strict = config.GATE_STRICT in ("on", "shadow")
        sc = b.screen(ctx, strict=True) if config.GATE_STRICT == "on" else b.screen(ctx)
        _bump_usage(state, "screen", sc.get("_usage"), sc.get("_ms", 0), day)
        if config.GATE_STRICT == "on":
            rec["gate_strict"] = {"look": bool(sc.get("look")), "reason": sc.get("reason"), "mode": "on"}
        elif strict and sc.get("look"):                              # [11-07] shadow：原篩選放行先問嚴格版（嚴格版只會擋多啲），只記錄
            ss = b.screen(ctx, strict=True)
            _bump_usage(state, "screen", ss.get("_usage"), ss.get("_ms", 0), day)
            rec["gate_strict"] = {"look": bool(ss.get("look")), "reason": ss.get("reason"), "mode": "shadow",
                                  "cost_usd": brain.cost_usd(ss.get("_usage"))}
        if not sc.get("look"):
            if ps is not None:
                state["prescreen_stats"] = prescreen.bump(state.get("prescreen_stats"), ps["ask"])
            rec.update(kind="screen", action="HOLD", final="HOLD", reason=f"篩選：{sc.get('reason')}",
                       ms=sc.get("_ms"), cost_usd=brain.cost_usd(sc.get("_usage")), model=config.GATE_MODEL)
            _record(state, rec, day)
            return rec, "篩選：唔值得睇"
        rec["screen"] = sc.get("reason")

    d = b.decide(ctx)
    _bump_usage(state, "decide", d.get("_usage"), d.get("_ms", 0), day)
    action, stop, target, why = rules.validate_decision(
        d, position=pos, last=bar["close"], can_open=can_open, block_reason=block,
        trades_today=paper.trades_today(state, day))
    cited = None
    if config.SIGNAL_BOOK and action in ("OPEN_LONG", "OPEN_SHORT"):
        cited = next((x for x in active or [] if x["sid"] == d.get("signal_id")), None)
        if cited is None:
            action, stop, target, why = "HOLD", None, None, f"訊號書開倉要引用有效訊號（signal_id={d.get('signal_id')!r}）"
    if action in ("OPEN_LONG", "OPEN_SHORT"):
        chase = rules.chase_block(m1, 1 if action == "OPEN_LONG" else -1, bar["close"])
        if chase:
            action, stop, target, why = "HOLD", None, None, chase
    if action in ("OPEN_LONG", "OPEN_SHORT"):                       # [R355] #145 P2 止損後冷靜期
        cool = rules.sl_cooldown(_last_close(state), 1 if action == "OPEN_LONG" else -1, now)
        if cool:
            action, stop, target, why = "HOLD", None, None, cool
    if action in ("OPEN_LONG", "OPEN_SHORT"):                       # [R368] 逆 H4 唔做多（XAU_H4_TREND_FILTER）
        try:
            import h4_trend
            h4b = h4_trend.block_reason(action, now)
        except Exception as exc:  # noqa: BLE001  斜率計唔到唔可以拖垮落單流程：唔擋
            h4b = None
            log_event(f"⚠️ [{config.TEAM_NAME}] H4 斜率計唔到（唔擋）：{type(exc).__name__}: {exc}", severity="WARNING", component="rules")
        if h4b:
            action, stop, target, why = "HOLD", None, None, h4b
    widen = None
    k = rules.widen_k()
    if action in ("OPEN_LONG", "OPEN_SHORT") and k > 1.0:              # [R367] #212 止蝕止賺放闊（手數由按風險計自動 ÷k）
        side = 1 if action == "OPEN_LONG" else -1
        s2, t2 = rules.widen_levels(bar["close"], side, stop, target, k, config.PRICE_DIGITS)
        widen = {"k": k, "stop": stop, "target": target}
        stop, target = s2, t2
    elif action == "UPDATE_STOP" and k > 1.0:
        blk = rules.widen_update_block(pos, bar["close"], (state.get("hold_rules") or {}).get("initial_stop"), k, config.PRICE_DIGITS)
        if blk:
            action, stop, target, why = "HOLD", None, None, blk
    rec.update(kind="decide", action=str(d.get("action")), final=action, stop=stop, target=target,
               confidence=d.get("confidence"), reason=str(d.get("reason") or "")[:400], rejected=why,
               ai_stop=d.get("stop_price"), ai_target=d.get("target_price"),
               ms=d.get("_ms"), usage=d.get("_usage"), cost_usd=brain.cost_usd(d.get("_usage")),
               model=(d.get("_usage") or {}).get("model") or config.MODEL, lessons=d.get("_lessons"),
               error=bool(d.get("_error")))
    if widen:
        rec["widen"] = widen                              # [R367] 放闊前（validate 後）嘅止蝕／止賺
    if ps is not None:                                    # S shadow／on：記規則會唔會問、開倉有冇落喺「唔問」分鐘
        state["prescreen_stats"] = prescreen.bump(state.get("prescreen_stats"), ps["ask"], opened=action in ("OPEN_LONG", "OPEN_SHORT"))
    if hr is not None:                                    # H shadow／on：Opus 實際移止損 vs 規則會移去邊
        hr["stats"] = hold_rules.compare(hr.get("stats"), hr_rule.get("sl"), action, stop, pos.get("stop"), config.HOLD_RULES_TOL)
        if action == "UPDATE_STOP":
            rec["hold_rules"]["ai_sl"] = stop
    if cited:
        rec["signal_id"] = cited["sid"]
        if cited["sid"] not in rec["reason"]:
            rec["reason"] = (rec["reason"] + signals.note(cited))[:480]
    if config.book_live():
        rec["applied"] = enqueue_cmd(state, action, stop, target, now, decision_id, px=bar["close"], account=account) or "HOLD"
        if action in ("OPEN_LONG", "OPEN_SHORT") and state.get("risk_last") and (state["risk_last"].get("id") == str(decision_id)[:8]):
            rec["risk"] = state["risk_last"]
        if action in ("OPEN_LONG", "OPEN_SHORT"):
            paper.count_trade(state, day)
    else:
        had_pos = state.get("position") is not None
        rec["applied"] = paper.apply(state, action, stop, target, bar, now, day, decision_id)
        if action in ("OPEN_LONG", "OPEN_SHORT"):                       # [R369] 921 影子開倉 → 反向
            _reverse_emit("open", now, side921=1 if action == "OPEN_LONG" else -1, stop921=stop, target921=target,
                          price=bar["close"], decision=decision_id[:8])
        elif action == "CLOSE" and had_pos and state.get("position") is None:
            _reverse_emit("close", now, reason="921 AI 平倉")
    _record(state, rec, day)
    log_event(decision_line(rec, bar["close"]), component="brain",
              action=action, rejected=why, ms=rec["ms"], cost_usd=rec["cost_usd"])
    return rec, rec["applied"]


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def _token_ok(payload):
    token = payload.get("token")
    return bool(config.TOKEN) and isinstance(token, str) and token.strip() == config.TOKEN


def handle_heartbeat(payload):
    now = now_ts()
    m1_raw = payload.get("m1_ohlc") if isinstance(payload.get("m1_ohlc"), dict) else {}
    m15_raw = payload.get("m15_ohlc") if isinstance(payload.get("m15_ohlc"), dict) else {}
    if config.ACCOUNT and str(payload.get("account") or "").strip() != config.ACCOUNT:   # 階段 B：只收指定登入號
        log_event(f"ℹ️ [{config.TEAM_NAME}] 非 XAU_ACCOUNT 嘅心跳，略過（account={str(payload.get('account') or '')[:12]}）", component="ea")
        return jsonify({"status": "ignored", "message": "account not allowed", "cmd_text": ""}), 200
    account = {k: market.to_float(payload.get(k)) for k in ("equity", "balance", "credit", "floating", "daily_pnl",
                                                             "buy_lots", "sell_lots", "net_lots", "margin_level", "realized_total",
                                                             "bots_daily_pnl", "bots_floating", "bots_realized_total")}   # bots_*：EA v0.35 戶口總階梯合計
    offset = server_offset(payload, now)
    account.update(account_id=str(payload.get("account") or "")[:24], server=str(payload.get("server") or "")[:40],
                   dry_run=bool(payload.get("dry_run")), positions=own_positions(payload, offset), server_offset=offset,
                   trade_allowed=(payload.get("trade_allowed") if isinstance(payload.get("trade_allowed"), dict) else None),
                   currency=str(payload.get("currency") or "HKD"), symbol=str(payload.get("symbol") or ""),
                   status=str(payload.get("status") or ""), received_utc=market.fmt_utc(now), received_ts=now,
                   atr_m1=market.to_float(m15_raw.get("atr_m1")), atr_m5=market.to_float(m15_raw.get("atr_m5")),
                   atr_m15=market.to_float(m15_raw.get("atr_m15")))
    try:
        storage.write_json(ACCOUNT_FILE, account)
    except StorageError as exc:
        log_event(f"⚠️ 戶口快照寫入失敗：{exc}", severity="WARNING")

    return jsonify(_feed_bars(payload, account, offset, now)), 200


def _feed_bars(payload, account, offset, now):
    """心跳嘅 K 線部分：回填歷史、M15／M1 入庫（按 bar 時間去重）、新 M1 收盤就行 process_bar。回傳回應 dict。
    [R370] 921 心跳同後備來源（926 心跳，shadow_feed）共用；同一根 M1 只會處理一次（market.ingest 去重）。"""
    m1_raw = payload.get("m1_ohlc") if isinstance(payload.get("m1_ohlc"), dict) else {}
    m15_raw = payload.get("m15_ohlc") if isinstance(payload.get("m15_ohlc"), dict) else {}
    # EA v0.33 回填：首個心跳（或服務回 need_history）帶 m1_hist／m15_hist，合併入歷史，唔使等 5 小時累積 M15
    hist1, hist15 = market.parse_hist(payload.get("m1_hist")), market.parse_hist(payload.get("m15_hist"))
    if hist1 or hist15:
        try:
            if hist1:
                storage.update(M1_FILE, lambda h: (lambda n: (n, n))(market.merge_bars(h, hist1, config.M1_MAX)), default_factory=list)
            if hist15:
                storage.update(M15_FILE, lambda h: (lambda n: (n, n))(market.merge_bars(h, hist15, config.M15_MAX)), default_factory=list)
            log_event(f"📚 [{config.TEAM_NAME}] EA 回填歷史：M1 {len(hist1)} 根、M15 {len(hist15)} 根", component="ea")
            archive_bars(hist1, offset)                                  # [R345]
        except StorageError as exc:
            log_event(f"⚠️ 回填寫入失敗：{exc}", severity="WARNING")

    m15_bar = market.parse_bar(m15_raw)
    m15 = None
    if m15_bar:
        def mut15(h):
            new, _ = market.ingest(h, m15_bar, config.M15_MAX, config.M1_GAP_RESET_SEC * 15)
            return new, new
        try:
            m15 = storage.update(M15_FILE, mut15, default_factory=list)
        except StorageError as exc:
            log_event(f"⚠️ M15 寫入失敗：{exc}", severity="WARNING")

    consume_test_file(now)                             # 階段 B：GCS xau/test_cmd.json 排測試指令（XAU_TEST_CMDS=1 先生效）
    state = load_state()
    if config.book_live() and state.get("position") is None:                 # [R346] 已存 state 有倉就留畀 process_bar 偵測平倉；冇倉先同步
        state["position"] = live_position(account)
    resp = {"status": "monitoring", "team": config.TEAM_NAME, "mode": "live" if config.book_live() else "shadow",
            "cmd_text": cmd_text(state, now), "need_history": need_history(m15), "lots": rules.lots(state),
            "data_block": ((state.get("data_block") or {}).get("blocked") or {}).get("title")}
    bar = market.parse_bar(m1_raw) if m1_raw.get("is_new_bar") else None
    if bar is None:
        return resp

    def mut1(h):
        new, is_new = market.ingest(h, bar, config.M1_MAX, config.M1_GAP_RESET_SEC)
        return (new if is_new else None), (new, is_new)
    try:
        m1, is_new = storage.update(M1_FILE, mut1, default_factory=list)
    except StorageError as exc:
        log_event(f"⚠️ M1 寫入失敗：{exc}", severity="WARNING")
        return {**resp, "message": "M1 storage error"}
    if not is_new:
        return {**resp, "message": "duplicate M1 bar"}
    archive_bars([bar], offset)                                       # [R345] 全日 M1 存檔
    if m15 is None:
        try:
            m15 = storage.read_json(M15_FILE, [])
        except StorageError:
            m15 = []
    if len(m15) < config.M15_MIN_BARS:                     # M15 唔夠：由已累積嘅 M1 砌完整嘅 15 分鐘 K 線補上（EA 送嘅優先）
        synth = market.m15_from_m1(m1)
        if synth:
            merged = market.merge_bars(synth, m15, config.M15_MAX)
            if len(merged) > len(m15):
                added = len(merged) - len(m15)
                try:
                    m15 = storage.update(M15_FILE, lambda h: (lambda n: (n, n))(market.merge_bars(merged, h, config.M15_MAX)), default_factory=list)
                    log_event(f"🧩 [{config.TEAM_NAME}] M15 唔夠，由 M1 砌咗 {added} 根（而家 {len(m15)} 根）", component="ea")
                except StorageError as exc:
                    log_event(f"⚠️ M15 合併寫入失敗：{exc}", severity="WARNING")
                    m15 = merged
    resp["need_history"] = need_history(m15)

    if config.SIGNAL_BOOK and student.enabled():                 # 學徒階段 1：影子學生先交卷（唔落單），再做 S1
        try:
            fired = student.rule_tick(m1, offset, now, m15 or [])
            if ai_entry.enabled():                                # [IDEAS #1003] 規則學生出區 → AI 揀入場（影子記錄；實倉喺 936 心跳）
                for p in fired or []:
                    ai_entry.ask(get_brain(), lambda: build_context(state, m1, m15 or [], account, now, market.ny_date(now)), p, now)
            student.claude_tick(get_brain(), lambda: build_context(state, m1, m15 or [], account, now, market.ny_date(now)), now)
        except Exception as exc:  # noqa: BLE001
            log_event(f"⚠️ 影子學生出錯：{type(exc).__name__}: {str(exc)[:80]}", severity="WARNING", component="student")
    rec, summary = process_bar(state, bar, m1, m15 or [], account, now)
    try:
        save_state(state)
    except StorageError as exc:
        log_event(f"⚠️ 狀態寫入失敗：{exc}", severity="ERROR")
    resp.update(cmd_text=cmd_text(state, now), message=summary, data_block=((state.get("data_block") or {}).get("blocked") or {}).get("title"),   # [R348]
                decision=({k: rec.get(k) for k in ("final", "action", "reason", "rejected", "stop", "target", "ms")} if rec else None))
    return resp


def product_ok(payload, tol=0.02, strict=False):
    """[R370] 心跳係咪本產品（11-03 發現 926 圖掛咗 XAGUSD，價 49.48）：有報 symbol 就要包含 config.SYMBOL；
    冇報就用 M1 收市價同已存 921 M1 最後收市比，差 ≥ tol（2%，總指揮 11-03 要求）當唔啱。冇得比（冇價／冇舊 K 線）：strict（餵 921 用）當唔啱，否則當啱。"""
    sym = str(payload.get("symbol") or "").strip().upper()
    if sym:
        return config.SYMBOL in sym
    m1 = payload.get("m1_ohlc") if isinstance(payload.get("m1_ohlc"), dict) else {}
    px = market.to_float(m1.get("close"))
    if not px:
        return not strict
    try:
        bars = storage.read_json(M1_FILE, []) or []
    except StorageError:
        return not strict
    ref = market.to_float(bars[-1].get("close")) if bars and isinstance(bars[-1], dict) else None
    return abs(px / ref - 1) < tol if ref else not strict


def shadow_feed(payload, now=None, stale_sec=180):
    """[R370] 921 影子後備 K 線來源（使用者 11-03 揀 B：一張 926 圖就夠）：XAU_EXECUTE=0 而 921 心跳（xau/account.json）超過 stale_sec 冇嚟，
    就用 926 心跳嘅 M1／M15 行 921 影子決策。921 決策邏輯唔改、唔寫 921 戶口快照（用最後一個 921 快照，冇就空 dict）；
    921 圖重開之後以 921 心跳為準（快照新鮮就唔用後備），同一根 M1 由 market.ingest 去重。XAU_EXECUTE=1 一律唔用。回傳 True＝用咗後備。"""
    now = now_ts() if now is None else now
    if config.book_live() or config.SIGNAL_BOOK:
        return False
    try:
        acct = storage.read_json(ACCOUNT_FILE, {}) or {}
    except StorageError:
        acct = {}
    if now - float(acct.get("received_ts") or 0) < stale_sec:
        return False
    if not product_ok(payload, strict=True):   # 926 圖掛錯產品（例如白銀）就唔好污染 921 K 線
        log_event(f"⚠️ [{config.TEAM_NAME}] 921 影子後備：926 心跳唔係 {config.SYMBOL}（symbol={payload.get('symbol')!r}），唔用", severity="WARNING", component="reverse")
        return False
    try:
        offset = server_offset(payload, now)
        _feed_bars(payload, acct, offset, now)
    except Exception as exc:  # noqa: BLE001  後備來源出錯唔可以拖垮 926 心跳
        log_event(f"⚠️ [{config.TEAM_NAME}] 921 影子後備 K 線（926 心跳）出錯：{type(exc).__name__}: {exc}", severity="WARNING", component="reverse")
        return False
    return True


def archive_bars(bars, offset):
    """[R345] 全日 M1 存檔：<PREFIX>bars/<UTC 日>.jsonl（JSON list，按 time 去重、排序；每根加 utc＝time−伺服器時差）。
    心跳每根新 M1 一次（同 decisions 日誌同頻率），EA 回填歷史時成批合併。EURUSD 即日回測（research/eurusd_rulesim）讀呢度。"""
    if not config.BARS_ARCHIVE or not bars:
        return
    by = {}
    for b in bars:
        if isinstance(b, dict) and b.get("time") is not None:
            by.setdefault(market.fmt_utc(b["time"] - offset, "%Y-%m-%d"), []).append(b)
    for day, rows in by.items():
        def mutate(cur, rows=rows):
            have = {x["time"]: x for x in (cur if isinstance(cur, list) else []) if isinstance(x, dict) and "time" in x}
            n0 = len(have)
            for b in rows:
                have[b["time"]] = {"time": b["time"], "utc": b["time"] - offset, "open": b["open"], "high": b["high"], "low": b["low"], "close": b["close"]}
            return ([have[k] for k in sorted(have)] if len(have) > n0 else None), None
        try:
            storage.update(f"{BARS_PREFIX}{day}.jsonl", mutate, default_factory=list)
        except Exception as exc:  # noqa: BLE001  [R345b] 存檔喺真倉心跳路徑：任何錯（缺欄位、儲存）都只記 WARNING，唔可以影響交易
            log_event(f"⚠️ M1 存檔寫入失敗 {day}：{type(exc).__name__}", severity="WARNING")


def need_history(m15):
    """M15 唔夠 20 根就叫 EA 下個心跳回填（EA v0.33 睇 need_history）。"""
    try:
        n = len(m15) if m15 is not None else len(storage.read_json(M15_FILE, []))
    except StorageError:
        return True
    return n < config.M15_MIN_BARS


def ack_account_ok(payload, want=None):
    """10-23 權杖公開（使用者決定 keep）：cmd_ack 帶 account（EA v0.38）就要同 XAU_ACCOUNT 一致；
    冇 account 時只有 XAU_ACK_REQUIRE_ACCOUNT=0 先接受（demo 舊 EA）。回傳 (ok, 原因)。[R357] want＝跟單用 FOLLOW_ACCOUNT。"""
    want = config.ACCOUNT if want is None else want
    if not want:
        return True, ""
    acct = str(payload.get("account") or "").strip()
    if acct:
        return (acct == want), ("" if acct == want else "account 唔係指定登入號")
    return (not config.ACK_REQUIRE_ACCOUNT), ("" if not config.ACK_REQUIRE_ACCOUNT else "cmd_ack 冇 account（XAU_ACK_REQUIRE_ACCOUNT=1）")


def _trend_route(payload, action):
    """[IDEAS #1125／#1114] 趨勢簿：回報按 id 前綴 w、心跳按 magic 分流；唔關事回傳 None。"""
    if action == "cmd_ack" and trend_live.is_cmd(payload.get("id")):
        ok_acct, why = ack_account_ok(payload, config.TREND_ACCOUNT)
        if not ok_acct:
            return jsonify({"status": "ignored", "message": why}), 200
        cid = str(payload.get("id") or "")[:8]
        found = trend_live.ack(cid, payload, now_ts())
        log_event(f"📨 [{config.TEAM_NAME}] 趨勢簿指令回報 {cid} ok={payload.get('ok')}"
                  + ("" if payload.get("ok") else f"｜EA：{str(payload.get('message') or '')[:160]}"),
                  severity="INFO" if payload.get("ok") else "WARNING", component="trend")
        return jsonify({"status": "acked" if found else "unknown", "id": cid}), 200
    if trend_live.is_magic(payload) and ("equity" in payload or action in ("check_gate", "heartbeat")):
        return trend_live.handle_heartbeat(payload)
    return None


def _sub_book_ack(payload):
    """[R359] cmd_ack 分流：id 前綴 s→933、f→932；931 嘅指令 id 係隨機 hex，1／16 會撞 f 開頭——所以子書戶口唔啱或者搵唔到呢個 id，
    就回 None 交返 931（handle_cmd_ack）。10-31 R357 後 931（…69）同 932（…63）唔同戶口，冇呢個後備 931 嗰啲回報會被當跟單略過。"""
    cid = str(payload.get("id") or "")[:8]
    books = []
    if config.STUDENT_LIVE and student_live.is_cmd(cid):
        books.append(("學生真倉", "studentlive", config.STUDENT_ACCOUNT, student_live.ack))
    if config.G7_LIVE and g7_live.is_cmd(cid):                        # [R361] 934 H1 回調（前綴 g）
        books.append(("H1 回調真倉", "g7live", config.G7_ACCOUNT, g7_live.ack))
    if config.COMBO_LIVE and combo_live.is_cmd(cid):                  # [R364] 935 組合 A（前綴 k）
        books.append(("組合 A 真倉", "combolive", config.COMBO_ACCOUNT, combo_live.ack))
    if ai_entry.is_cmd(cid):                                          # [IDEAS #1003] 936 AI 入場（前綴 i）
        books.append(("AI 入場真倉", "aientry", config.AIENTRY_ACCOUNT, ai_entry.ack))
    if follower.enabled() and follower.is_follow_cmd(cid):
        books.append(("跟單", "follow", config.FOLLOW_ACCOUNT, follower.ack))
    for name, comp, want, ack_fn in books:
        if not ack_account_ok(payload, want)[0]:
            continue
        if not ack_fn(cid, payload, now_ts()):
            continue
        log_event(f"📨 [{config.TEAM_NAME}] {name}指令回報 {cid} ok={payload.get('ok')}"
                  + ("" if payload.get("ok") else f"｜EA：{str(payload.get('message') or '')[:160]}"),
                  severity="INFO" if payload.get("ok") else "WARNING", component=comp)
        return jsonify({"status": "acked", "id": cid}), 200
    return None


def handle_cmd_ack(payload):
    """EA 執行完指令回報：{"action":"cmd_ack","id":...,"ok":true,"ticket":...,"message":...,"account":...}"""
    cid = str(payload.get("id") or "").strip()
    if not cid:
        return jsonify({"status": "error", "message": "missing id"}), 400
    ok_acct, why = ack_account_ok(payload)
    if not ok_acct:
        log_event(f"⚠️ [{config.TEAM_NAME}] 指令回報 {executor.mask_id(cid)} 略過：{why}", severity="WARNING", component="ea")
        return jsonify({"status": "ignored", "message": why, "id": executor.mask_id(cid)}), 200

    def mutate(state):
        found = executor.ack(state, cid, payload, now_ts())
        return (state if found else None), found
    try:
        found = storage.update(STATE_FILE, mutate, default_factory=paper.empty_state)
    except StorageError as exc:
        return jsonify({"status": "error", "message": str(exc)[:100]}), 500
    ok = bool(payload.get("ok"))
    log_event(f"📨 [{config.TEAM_NAME}] 指令回報 {cid} ok={payload.get('ok')} {'' if found else '（未知／已回報）'}"
              + ("" if ok else f"｜EA：{str(payload.get('message') or '')[:160]}"),            # 10-23：失敗原因（retcode 描述）要入日誌，之前只有 EA「專家」分頁先睇到
              severity="INFO" if ok else "WARNING", component="ea", cmd=cid, ok=ok)
    return jsonify({"status": "acked" if found else "unknown", "id": cid}), 200


def handle_test_cmd(payload):
    """HTTP 入口：排一條測試指令。要 XAU_TEST_CMDS=1 同權杖。"""
    body, code = queue_test_cmd(payload, now_ts())
    return jsonify(body), code


def consume_test_file(now):
    """階段 B 另一個入口（唔使權杖）：GCS `xau/test_cmd.json` 放 {"id":…,"op":"open|close|modify","side":…,"sl":…,"tp":…,"lots":…,"no_sl":…}，
    服務每個心跳讀一次，未用過就排指令，然後寫回 consumed＋result（同一個檔唔會排第二次）。只喺 XAU_TEST_CMDS=1 且 XAU_EXECUTE=1 生效。"""
    if not (config.TEST_CMDS and config.book_live()):
        return
    try:
        doc = storage.read_json(TEST_CMD_FILE, None)
    except StorageError as exc:
        log_event(f"⚠️ [{config.TEAM_NAME}] test_cmd.json 讀取失敗：{exc}", severity="WARNING", component="test")
        return
    if not isinstance(doc, dict) or not doc.get("op") or doc.get("consumed"):
        return
    ts = market.to_float(doc.get("ts"))
    if ts is None or abs(now - ts) > executor.CMD_TTL_SEC:        # 要帶 ts（UTC epoch 秒，`date +%s`）；放低超過 10 分鐘嘅檔唔排（部署後殘留檔唔會誤落單）
        body = {"status": "error", "message": f"ts missing or older than {executor.CMD_TTL_SEC}s (use date +%s)"}
    else:
        body, _ = queue_test_cmd(doc, now)
    try:
        storage.write_json(TEST_CMD_FILE, {**doc, "consumed": market.fmt_utc(now), "result": body})
    except StorageError as exc:
        log_event(f"🚨 [{config.TEAM_NAME}] test_cmd.json 寫回 consumed 失敗（可能重複排指令）：{exc}", severity="ERROR", component="test")


def test_text(state, payload, now, cid, magic=None):
    """[R359] 測試指令（open／close／modify）排入 state；回傳 (指令文字, 錯誤)。queue_test_cmd 同 933 共用。"""
    op = str(payload.get("op") or "").lower()
    side = str(payload.get("side") or "BUY").upper()
    action = {"open": ("OPEN_LONG" if side == "BUY" else "OPEN_SHORT"), "close": "CLOSE", "modify": "UPDATE_STOP"}.get(op)
    if not action:
        return None, "op must be open|close|modify"
    stop, target, lots = market.to_float(payload.get("sl")), market.to_float(payload.get("tp")), market.to_float(payload.get("lots"))
    if action != "CLOSE" and stop is None:
        return None, "sl required"
    return executor.enqueue(state, action, (stop if stop is not None else 0.0), target, now, cid, lots=(lots if lots else None), tag="test", magic=magic), None


def queue_test_cmd(payload, now):
    """排一條指令（open／close／modify）畀 EA，測試清單用。回傳 (回應 dict, HTTP 狀態碼)。"""
    if not config.TEST_CMDS:
        return {"status": "error", "message": "XAU_TEST_CMDS=0"}, 403
    op = str(payload.get("op") or "").lower()
    side = str(payload.get("side") or "BUY").upper()
    action = {"open": ("OPEN_LONG" if side == "BUY" else "OPEN_SHORT"), "close": "CLOSE", "modify": "UPDATE_STOP"}.get(op)
    if not action:
        return {"status": "error", "message": "op must be open|close|modify"}, 400
    stop, target = market.to_float(payload.get("sl")), market.to_float(payload.get("tp"))
    lots = market.to_float(payload.get("lots"))
    if action != "CLOSE" and stop is None and not payload.get("no_sl"):
        return {"status": "error", "message": "sl required (or no_sl=true to test EA rejection)"}, 400
    cid = uuid.uuid4().hex

    def mutate(state):
        text = executor.enqueue(state, action, (stop if stop is not None else 0.0), target, now, cid,
                                lots=(lots if lots else None), tag="test")
        if payload.get("no_sl") and text:
            state["pending_cmds"][-1]["text"] = text.replace(f"sl={0.0:.{config.PRICE_DIGITS}f}", "sl=0")
            text = state["pending_cmds"][-1]["text"]
        if payload.get("resend") and text:                 # 測試清單第 5 項：ack 咗之後仍重送同一 id 180 秒，證明 EA 去重（只執行一次）
            state["pending_cmds"][-1]["resend_until"] = now + 180
        return state, text
    try:
        text = storage.update(STATE_FILE, mutate, default_factory=paper.empty_state)
    except StorageError as exc:
        return {"status": "error", "message": str(exc)[:100]}, 500
    log_event(f"🧪 [{config.TEAM_NAME}] test_cmd 排指令：{text}", severity="WARNING", component="test")
    return {"status": "queued", "id": cid[:8], "text": text, "will_send": config.book_live()}, 200


def rulesim_summary():
    """[R345] research/eurusd_rulesim 每日寫 <PREFIX>rulesim/summary.json；頁面只讀。"""
    try:
        sm = storage.read_json(config.PREFIX + "rulesim/summary.json", None)
    except StorageError:
        return None
    return sm if isinstance(sm, dict) else None


def _safe_book(fn):
    """[R352b] 績效計算出錯 → None（頁面照開），記 WARNING。"""
    try:
        return fn()
    except Exception as exc:  # noqa: BLE001
        log_event(f"⚠️ [{config.TEAM_NAME}] 真倉績效計算失敗：{type(exc).__name__}: {exc}", severity="WARNING", component="page")
        return None


def follow_book_view(now):
    """[R352] 932 跟單成交簿：訊號書服務由 follower 寫；黃金主服務頁只讀同一個 GCS 位（MAIN_PREFIX + sig/follow/）。"""
    if config.SIGNAL_BOOK:
        pre = follower.PREFIX
    elif config.PRODUCT_KIND == "gold":
        pre = config.MAIN_PREFIX + "sig/follow/"
    else:
        return None
    try:
        st = storage.read_json(pre + "state.json", None) or {}
        acct = storage.read_json(pre + "account.json", None) or {}
    except StorageError:
        return None
    if not st and not acct:
        return None
    return live_book.view(st, live_book_seed(pre), acct, now)


def forward_view():
    """[R352c] 前向測試摘要（只讀）：GitHub Actions gb_forward 寫嘅 latest.json＋規則學生 scores.json；只黃金。"""
    if config.PRODUCT_KIND != "gold":
        return None
    base = config.MAIN_PREFIX + "sig/"
    try:
        gb = storage.read_json(base + "gb_forward/latest.json", None)
        stu = storage.read_json(base + "student/scores.json", None)
        g7 = storage.read_json(base + "g7_forward/latest.json", None)      # [R360] IDEAS #162／#163 H1 回調策略（研究腳本 wf_forward.py --write 寫）
        g7l = storage.read_json(base + "g7live/state.json", None)          # [R361] 934 真倉成交簿
        cbl = storage.read_json(base + "combolive/state.json", None)       # [R366] 935 A+ 真倉成交簿
        sb = storage.read_json(base + "shadow_board/latest.json", None)    # [IDEAS #1028] 5 條合格規則＋組合影子總表（research shadow_board.py --write 寫）
    except StorageError:
        return None
    combo = None
    if config.COMBO_LIVE or (isinstance(cbl, dict) and cbl):          # zhuge-xau 頁冇開 SIG_COMBO_LIVE 都照顯示（有狀態檔就顯示）
        cbl = cbl if isinstance(cbl, dict) else {}
        combo = {"book": (cbl.get("book") or [])[-50:], "orders": (cbl.get("orders") or [])[-10:], "last": cbl.get("last"),
                 "on": config.COMBO_LIVE, "components": [c[0] for c in combo_live.COMPONENTS]}
    if isinstance(g7l, dict) and (g7l.get("book") or g7l.get("orders")):
        g7 = dict(g7) if isinstance(g7, dict) else {}
        g7["live"] = {"book": (g7l.get("book") or [])[-50:], "orders": (g7l.get("orders") or [])[-10:], "last": g7l.get("last")}
    sb = sb if isinstance(sb, dict) and sb.get("singles") else None
    if not gb and not stu and not g7 and not combo and not sb:
        return None
    return {"gb": gb if isinstance(gb, dict) else None, "student": stu if isinstance(stu, dict) else None,
            "g7": g7 if isinstance(g7, dict) else None, "combo": combo, "shadow": sb}


def build_status():
    state = load_state()
    try:
        m1 = storage.read_json(M1_FILE, [])
        m15 = storage.read_json(M15_FILE, [])
        account = storage.read_json(ACCOUNT_FILE, {})
    except StorageError:
        m1, m15, account = [], [], {}
    now = now_ts()
    _, key_days = market.key_expiry(now)
    u = state.get("usage_today") or {}
    ms = sorted(u.get("ms") or [])
    p95 = ms[int(len(ms) * 0.95) - 1] if len(ms) >= 2 else (ms[0] if ms else None)
    control = load_control()
    return {
        "team": config.TEAM_NAME, "symbol": config.SYMBOL, "execute": config.book_live(), "xau_execute": config.EXECUTE,
        "book_execute": ({str(m): config.book_live(m) for m in config.BOOK_EXECUTE} if config.SIGNAL_BOOK else None), "model": config.MODEL,
        "ladder": state.get("ladder") or {"level": "A", "reasons": []},
        "api_key": {"expires_utc": config.KEY_EXPIRES_UTC or None, "days_left": (round(key_days, 1) if key_days is not None else None),
                    "warn": bool(key_days is not None and key_days <= config.KEY_WARN_DAYS)},
        "control": {"mode": control.get("mode"), "reason": control.get("reason"), "set_by": control.get("set_by"),
                    "set_at_utc": control.get("set_at_utc"), "auto_reset_day": control.get("auto_reset_day"),
                    "principal_set": bool(control.get("principal_hkd"))},
        "effort": config.EFFORT, "gate_model": config.GATE_MODEL, "updated_hkt": market.fmt_hkt(now, "%m-%d %H:%M:%S"),
        "market_open": market.is_market_open(now), "session": market.session_text(now),
        "last_price": (m1[-1]["close"] if m1 else None), "m1_bars": len(m1), "m15_bars": len(m15),
        "account_received_utc": account.get("received_utc"), "account_id": executor.mask_account(account.get("account_id")), "server": account.get("server"),
        "ea_dry_run": account.get("dry_run"), "xau_account": executor.mask_account(config.ACCOUNT), "follow_account": executor.mask_account(config.FOLLOW_ACCOUNT), "test_cmds": config.TEST_CMDS,
        "ack_require_account": config.ACK_REQUIRE_ACCOUNT,
        "trade_allowed": account.get("trade_allowed"), "server_offset": account.get("server_offset"),
        "sltp_widen": rules.widen_k(),
        "h4_trend": _h4_status(),   # [R368]   # [R367] #212 921 止蝕止賺放闊倍數（1.0＝冇放闊）
        "risk_sizing": {"on": config.RISK_SIZING, "pct": config.RISK_PCT, "fallback_lots": config.RISK_FALLBACK_LOTS, "last": state.get("risk_last")},
        "live_positions": account.get("positions") or [],
        "position": state.get("position"), "stats": state.get("stats"), "trades": (state.get("trades") or [])[-40:],
        "hold_rules": {"mode": hold_rules.mode(), "ask_min": config.HOLD_RULES_ASK_MIN, "tol": config.HOLD_RULES_TOL, **(state.get("hold_rules") or {})},
        "prescreen": {"mode": prescreen.mode(), "near": config.PRESCREEN_NEAR, "move15": config.PRESCREEN_MOVE15, "atr_mult": config.PRESCREEN_ATR_MULT, **(state.get("prescreen_stats") or {})},
        "metrics": paper.metrics(state.get("trades") or [], day_key=market.ny_date),
        "trades_today": paper.trades_today(state, market.ny_date(now)),
        "decisions": (state.get("decisions") or [])[-60:],
        "usage_today": {"decide": u.get("decide", 0), "screen": u.get("screen", 0), "cost_usd": u.get("cost_usd", 0.0), "p95_ms": p95},
        "live_book": _safe_book(lambda: live_book.view(state, live_book_seed(config.PREFIX), account, now)) if config.book_live() else None,   # [R352] 真倉績效（921／931）
        "reverse_live": _safe_book(reverse_live.status) if not config.SIGNAL_BOOK else None,   # [R369] 921 反向真倉
        "trend_live": _safe_book(trend_live.status) if (not config.SIGNAL_BOOK or config.TREND_MAGIC) else None,      # [IDEAS #1125] 趨勢簿（927）
        "trend_books": (_safe_book(trend_live.status_extra) or []) if config.TREND_BOOKS else [],                     # [11-10] 額外趨勢簿（XAU_TREND_BOOKS，937–941）
        "live_book_follow": _safe_book(lambda: follow_book_view(now)),
        "forward": _safe_book(forward_view),                           # [R352c] 前向測試（gb_forward、規則學生）                       # [R352] 932 跟單真倉績效（zhuge-xau 頁只讀 xau/sig/follow/）
        "rulesim": rulesim_summary(),                                 # [R345] 即日回測（規則版）摘要，冇就 None
        "data_block": data_block.check(state, now, market.ny_date(now))[1],   # [R348] 目前封鎖事件／日曆狀態（只讀，唔提醒）
        "pending_cmds": [executor.mask_cmd(c) for c in (state.get("pending_cmds") or []) if not c.get("acked")],   # 10-23：id 遮罩，免假 cmd_ack
        "product": {"symbol": config.SYMBOL, "kind": config.PRODUCT_KIND, "pip": config.PIP, "digits": config.PRICE_DIGITS, "contract": config.CONTRACT_SIZE},
        "lots": {"current": rules.lots(state), "ladder": config.LOTS_LADDER, "start": round(config.LOTS, 2), "min": round(config.LOTS_MIN, 2), "max": round(config.MAX_LOTS, 2),
                 "step": round(config.LOTS_STEP, 2), "milestone": config.LOTS_MILESTONE, "cap": rules.lots_cap(), "log": (state.get("lots_log") or [])[-10:]},            # [R346][R349]
        "risk": {"XAU_LOTS": rules.lots(state), "手數階梯": (f"開：{config.LOTS_MIN:.2f}–{rules.lots_cap():.2f}（已達里程碑 {config.LOTS_MILESTONE}／{len(config.LOTS_MILESTONE_CAPS)} → 上限 {rules.lots_cap():.2f}；硬上限 {config.MAX_LOTS:.2f}），每次全部平倉賺 +{config.LOTS_STEP:.2f} 唔超上限／蝕 −{config.LOTS_STEP:.2f}" if config.LOTS_LADDER else "關（固定手數）"),
                 "止損距離 pip（下限／上限）": f"{config.MIN_SL_PIPS:g}／{config.MAX_SL_PIPS:g}",
                 "XAU_MIN_SL_USD": config.MIN_SL_USD, "XAU_MAX_SL_USD": config.MAX_SL_USD,
                 "XAU_MIN_CONFIDENCE": config.MIN_CONFIDENCE, "XAU_MAX_TRADES_PER_DAY": config.MAX_TRADES_PER_DAY,
                 "XAU_MAX_HOLD_MIN": config.MAX_HOLD_MIN, "XAU_LONG_ONLY": config.LONG_ONLY, "XAU_MAGIC": config.MAGIC,
                 "XAU_EXECUTE": config.EXECUTE, "CLAUDE_PROVIDER": config.PROVIDER,
                 "日蝕 PAUSE／STOP %（換日自動重開）": f"{config.DAILY_LOSS_PAUSE_PCT:g}／{config.DAILY_LOSS_STOP_PCT:g}",
                 "保證金 PAUSE %（回升自動解）": config.MARGIN_PAUSE_PCT,
                 "累計虧損 PAUSE %（當日事件，換日自動重開）": f"{config.CUM_LOSS_PAUSE_PCT:g}（{config.CUM_LOSS_RETRIGGER}）",
                 "只提示：保證金 %／回撤 %": f"{'／'.join(f'{x:g}' for x in config.MARGIN_ALERT_PCTS)}；{'／'.join(f'{x:g}' for x in config.DD_ALERT_PCTS)}",
                 "夜盤倍數": config.NIGHT_MULT},
    }


def entry(req):
    if req.method == "OPTIONS":
        return "", 204
    if req.method == "GET":
        status = build_status()
        status["book"] = config.BOOK
        if config.SIGNAL_BOOK:
            status["signals"] = signals.recent()
            if follower.enabled():
                status["follow"] = follower.status()
            if config.STUDENT_LIVE:
                status["student_live"] = student_live.status()   # [R358]
            if config.AIENTRY or config.AIENTRY_EXECUTE:
                status["ai_entry"] = ai_entry.status()           # [IDEAS #1003]
            if config.G7_LIVE:
                status["g7_live"] = g7_live.status()             # [R361]
            if config.COMBO_LIVE:
                status["combo_live"] = combo_live.status()       # [R364]
            if student.enabled():
                status["student"] = student.status()
        if config.PRODUCT_KIND == "gold":
            try:
                import risk_size
                status["open_risk"] = risk_size.accounts_open_risk()     # [R363] 戶口合計開倉風險 %
            except Exception:  # noqa: BLE001
                status["open_risk"] = None
        if req.args.get("format") == "json":
            return jsonify(status), 200
        return page.render(status), 200, {"Content-Type": "text/html; charset=utf-8"}
    if config.SIGNAL_BOOK:                             # 訊號書 S0：只收 HMAC 簽名嘅訊號／監聽心跳；EA 心跳等一律 ignored，唔問 Opus、唔落單
        if req.method == "POST" and req.headers.get("X-Sig-Signature"):
            return signals.handle_ingest(req.headers, req.get_data())
        if not config.SIG_DECIDE and not follower.enabled() and not (config.TREND_LIVE and config.TREND_MAGIC):   # [11-10] 訊號書趨勢簿開咗就照收心跳
            return jsonify({"status": "ignored", "message": "signal book S0: ingest only"}), 200
    if req.args.get("tg") == "signal" and not config.SIGNAL_BOOK:   # [R290] 訊號確認 bot 嘅按鈕（訊號書唔用）
        return tgsignal.handle_callback(req)
    try:
        raw = req.get_data().decode("utf-8").replace("\x00", "").strip()     # MT5 char 陣列常以 \0 結尾
        payload = json.loads(raw) if raw else {}
    except (UnicodeDecodeError, ValueError):
        return jsonify({"status": "error", "message": "invalid JSON"}), 400
    if not isinstance(payload, dict):
        return jsonify({"status": "error", "message": "invalid payload"}), 400
    if not _token_ok(payload):
        return jsonify({"status": "error", "message": "Unauthorized token"}), 403
    action = payload.get("action")
    if action == "discover":                                          # [EA v0.44] EA 自動搵簿：回呢個戶口喺本服務有邊啲 magic（唔落單、唔寫狀態）
        if not product_ok(payload):
            return jsonify({"status": "ok", "live": "", "feed": "", "magics": "", "message": f"symbol 唔係 {config.SYMBOL}"}), 200
        tb = [b.magic for b in trend_live.books()] if config.TREND_MAGIC else []
        try:
            live, feed = ea_registry.books_for(payload, tb, now_ts())
        except ea_registry.SeenUnavailable:                           # 讀唔到 seen：回 error，EA 沿用呢個服務上次成功清單
            return jsonify({"status": "error", "message": "registry unavailable"}), 503
        try:
            ea_registry.unclaimed_alert(payload, live, feed, log_event, notify.tg_send, now_ts())
        except Exception:  # noqa: BLE001
            pass
        j = lambda xs: ",".join(str(m) for m in xs)   # noqa: E731
        return jsonify({"status": "ok", "live": j(live), "feed": j(feed), "magics": j(sorted(set(live) | set(feed)))}), 200
    if payload.get("magic") is not None and ("equity" in payload or action in ("check_gate", "heartbeat")):
        try:                                                          # [EA v0.44] 記低（戶口, magic）見過；EA 報冇圖負責嘅 magic 就記 WARNING
            ea_registry.note(payload, now_ts())
            ea_registry.unclaimed_warn(payload, log_event, now_ts())
        except Exception:  # noqa: BLE001
            pass
    if config.SIGNAL_BOOK and config.TREND_MAGIC and config.TREND_LIVE:   # [11-10 #1114] 訊號書趨勢簿（例如用 933 圖）：排喺其他子書之前
        hit = _trend_route(payload, action)
        if hit is not None:
            return hit
    if action == "cmd_ack" and config.SIGNAL_BOOK:                    # [R359] 子書（933 前綴 s／932 前綴 f）先試；戶口唔啱或者搵唔到就交返 931
        hit = _sub_book_ack(payload)
        if hit is not None:
            return hit
    if config.SIGNAL_BOOK and ai_entry.is_magic(payload) and ("equity" in payload or action in ("check_gate", "heartbeat")):   # [IDEAS #1003] 936
        return ai_entry.handle_heartbeat(payload)
    if config.SIGNAL_BOOK:                                            # [R364] 組合 A 真倉（magic 935）：心跳按 magic 分流
        if combo_live.is_magic(payload) and ("equity" in payload or action in ("check_gate", "heartbeat")):
            return combo_live.handle_heartbeat(payload)
    if config.SIGNAL_BOOK:                                            # [R361] H1 回調真倉（magic 934）：心跳按 magic 分流
        if g7_live.is_magic(payload) and ("equity" in payload or action in ("check_gate", "heartbeat")):
            return g7_live.handle_heartbeat(payload)
    if config.SIGNAL_BOOK:                                            # [R358] 規則學生真倉（magic 933）：心跳按 magic 分流
        if student_live.is_magic(payload) and ("equity" in payload or action in ("check_gate", "heartbeat")):
            return student_live.handle_heartbeat(payload)
    # [11-07] 933／934／935 心跳一律按 magic 分流（開關關咗都分流；handle_heartbeat 自己判 enabled()，關咗只寫快照唔決策）。
    #   之前 SIG_STUDENT_LIVE=0 時 933 圖心跳跌落 931，輪流覆寫 xau/sig/account.json（931 快照）。932 跟單關咗就直接 ignored，唔交 931。
    if config.SIGNAL_BOOK and not follower.enabled() and follower.is_follow_magic(payload) and ("equity" in payload or action in ("check_gate", "heartbeat")):
        return jsonify({"status": "ignored", "message": "follow book off (SIG_FOLLOW_CHANNELS empty)", "cmd_text": ""}), 200
    if config.SIGNAL_BOOK and follower.enabled():                      # 跟單（magic 932）：心跳按 magic 分流、回報按指令 id 前綴 f
        if follower.is_follow_magic(payload) and ("equity" in payload or action in ("check_gate", "heartbeat")):
            return follower.handle_heartbeat(payload)
        if not config.SIG_DECIDE and ("equity" in payload or action in ("check_gate", "heartbeat")):
            return jsonify({"status": "ignored", "message": "signal book S0: ingest only", "cmd_text": ""}), 200
    if not config.SIGNAL_BOOK and config.TREND_MAGIC:                # [IDEAS #1125] 趨勢簿（magic 927）：心跳按 magic、回報按 id 前綴 w 分流（開關關咗都分流）
        hit = _trend_route(payload, action)
        if hit is not None:
            return hit
    if not config.SIGNAL_BOOK and config.REVERSE_MAGIC:              # [R369] 921 反向（magic 926）：心跳按 magic、回報按 id 前綴 v 分流（開關關咗都分流，唔好污染 921 戶口快照）
        if action == "cmd_ack" and reverse_live.is_cmd(payload.get("id")):
            ok_acct, why = ack_account_ok(payload, config.REVERSE_ACCOUNT)
            if not ok_acct:
                return jsonify({"status": "ignored", "message": why}), 200
            cid = str(payload.get("id") or "")[:8]
            found = reverse_live.ack(cid, payload, now_ts())
            log_event(f"📨 [{config.TEAM_NAME}] 921 反向指令回報 {cid} ok={payload.get('ok')}"
                      + ("" if payload.get("ok") else f"｜EA：{str(payload.get('message') or '')[:160]}"),
                      severity="INFO" if payload.get("ok") else "WARNING", component="reverse")
            return jsonify({"status": "acked" if found else "unknown", "id": cid}), 200
        if reverse_live.is_magic(payload) and ("equity" in payload or action in ("check_gate", "heartbeat")):
            return reverse_live.handle_heartbeat(payload)
    if action == "cmd_ack":
        return handle_cmd_ack(payload)
    if action == "tg_signal" and not config.SIGNAL_BOOK:   # [R290] 舊入口（訊號書只收 HMAC 簽名入口）
        return tgsignal.handle_signal(payload)
    if action == "test_cmd" and not config.SIGNAL_BOOK:                           # 階段 B 測試清單：XAU_TEST_CMDS=1 先開放；真倉前要關
        return handle_test_cmd(payload)
    if "equity" in payload or action in ("check_gate", "heartbeat"):
        return handle_heartbeat(payload)
    return jsonify({"status": "ignored", "message": "No handler for this payload"}), 200


def _json_utf8(flask_app):
    """[R350b/c] JSON 回應唔做 ASCII 轉義：EA 用 UTF-8 解碼但只係字串搵 cmd_text，「跟單」轉義成 \\u8ddf\\u55ae 會原樣入
    MT5 註解，而且長咗令 31 字截斷切走 id（使用者 10-28 截圖）。Cloud Run 實際由 functions-framework 自己嘅 Flask app 行
    xau_entry（唔係下面 app），所以要喺請求時對 current_app 設定（R350c）。"""
    try:
        flask_app.json.ensure_ascii = False
    except AttributeError:                             # Flask < 2.3
        flask_app.config["JSON_AS_ASCII"] = False


@functions_framework.http
def xau_entry(request):
    _json_utf8(current_app)                            # [R350c] functions-framework 嘅 app
    return entry(request)


app = Flask(__name__)
_json_utf8(app)
app.add_url_rule("/", "root", lambda: entry(flask_request), methods=["GET", "POST", "OPTIONS"])
app.add_url_rule("/<path:_p>", "any", lambda _p: entry(flask_request), methods=["GET", "POST", "OPTIONS"])
