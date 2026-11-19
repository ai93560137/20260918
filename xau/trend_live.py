"""[IDEAS #1125] 趨勢突破真倉簿（magic 927，…63 戶口）。預設關（XAU_TREND_LIVE=0）。只喺主服務（zhuge-xau，唔係訊號書）。
使用者 11-08：「兩個戶口一個做一類」→ 趨勢家族揀 #1107 上季突破＋#1113 低波幅 20 日突破；「跟 10 月尾 signal」→「補入 10-30 嗰張空單」（XAU_TREND_ADOPT=qbrk）。

規則（同 research/strategy_search/h1_lab6.r1107、h1_lab7.r1113 一樣，日線按 UTC 日由 M1 砌）：
  qbrk：今季第一次穿上季高（做多）／低（做空）→ SL 上季中位，季尾（最後一個平日 UTC 20:45 後）平；一季一次（穿咗就用咗，唔理有冇做到）。
  lvbrk：昨日 D1 ATR14 ≤ 過去 250 個 ATR 嘅 20% 分位 → 今日穿前 20 日高／低 → SL 20 日中位，第 10 個交易日 UTC 20:45 後平；只喺當日入。
  mobrk（#1114，11-10 使用者「選一條取代 933，開真倉」）：今個月頭 3 個交易日高／低 → 第 4 個交易日起第一次穿 → SL 另一端（做多 SL＝區間低），月尾（最後一個平日 UTC 20:45 後）平；一個月一次。
  入場用市價（回測用突破價），止蝕距離 ≤ 0.5 美元唔做。
訊號書服務（zhuge-xau-sig，…69）都可以開：XAU_TREND_LIVE=1＋XAU_TREND_MAGIC（例如 933）＋XAU_TREND_RULES=mobrk；狀態寫 xau/sig/trend/。
做法：EA 用 magic 927 掛一張 …63 XAUUSD 圖（或者 XAU_TREND_MAGIC=926 用返 926 圖：趨勢簿分流排喺 926 反向之前，921 影子照餵 K 線），心跳按 magic 分流到呢度；指令 id 前綴 w；一次一張（EA close 按 magic 全平）；SL 伺服器端即掛、冇 TP。
日線：狀態 d1 由心跳 M1 合併；冇或者唔夠就用部署模組 trend_d1_seed.py（MT5／券商 M1 砌嘅 UTC 日線）。
風控：control 非 RUN、EA 唔准交易／dry_run、927 當日蝕到 XAU_TREND_DAY_STOP_HKD、產品唔係 XAUUSD 都唔開；control＝STOP → 平。純計算函數冇 I/O。"""
import contextlib
import datetime as dt
import threading
import uuid

import config
import executor
import market
import storage
import trend_d1rules as D1R
import trend_h4rules as H4R
import trend_merebal as MR
import trend_nisafix as NX
import trend_hkhol as HH
import merebal_feed
from storage import StorageError

PREFIX = config.PREFIX + "trend/"
STATE_FILE = PREFIX + "state.json"
ACCOUNT_FILE = PREFIX + "account.json"
MAX_DAYS = 420
MAX_ORDERS = 200
NAMES = {"qbrk": "上季突破（#1107）", "lvbrk": "低波幅 20 日突破（#1113）", "mobrk": "月初三日區間突破（#1114）", **D1R.NAMES, **H4R.NAMES, **MR.NAMES, **NX.NAMES, **HH.NAMES}
BACKFILL_DAYS = 10       # [11-10] 每本簿每日一次：用本服務 M1 存檔（<PREFIX>bars/<UTC 日>.jsonl）補返最近 10 日日線


class Book:
    """[11-10 使用者「揾多 5 條行真倉 69 戶口」] 一個 magic 一本簿：主簿（XAU_TREND_MAGIC＋XAU_TREND_RULES，狀態 <PREFIX>trend/）＋
    額外簿（XAU_TREND_BOOKS＝「937:spike,938:wide,…」，狀態 <PREFIX>trend/<magic>/）。每本一次一張、各自日停。"""

    def __init__(self, magic, rules, adopt, prefix):
        self.magic, self.rules, self.adopt = int(magic or 0), tuple(rules), tuple(adopt)
        self.state_file, self.account_file = prefix + "state.json", prefix + "account.json"


def _books():
    out = [Book(config.TREND_MAGIC, config.TREND_RULES, config.TREND_ADOPT, PREFIX)] if config.TREND_MAGIC else []
    for item in getattr(config, "TREND_BOOKS", ()):
        mg, _, rules = item.partition(":")
        if mg.strip().isdigit() and rules.strip():
            out.append(Book(int(mg), [r.strip() for r in rules.split("+") if r.strip()], (), PREFIX + f"{int(mg)}/"))
    return out


def books():
    return _books()                                     # 每次按 config 即時計（測試會改 config）


_LOCAL = threading.local()                              # Cloud Run 多線程：每個請求自己嘅簿


def cur():
    b = getattr(_LOCAL, "book", None)
    return b or (books()[0] if books() else Book(config.TREND_MAGIC, config.TREND_RULES, config.TREND_ADOPT, PREFIX))


@contextlib.contextmanager
def use(book):
    prev = getattr(_LOCAL, "book", None)
    _LOCAL.book = book
    try:
        yield book
    finally:
        _LOCAL.book = prev


def book_for(magic):
    return next((b for b in books() if b.magic and str(b.magic) == str(magic or "")), None)


def _m():
    import main
    return main


def enabled():
    return config.TREND_LIVE and bool(cur().magic)                 # [11-10] 訊號書服務都可以開（要設 XAU_TREND_MAGIC）


def is_magic(payload):
    return book_for(payload.get("magic")) is not None


def is_cmd(cid):
    return str(cid or "").startswith("w")


def empty_state():
    return {"d1": {}, "pos": None, "used": {}, "adopted": [], "pending_cmds": [], "orders": [], "book": [], "last": None, "pos_seen": None, "busy": {}}


def load_state():
    base = empty_state()
    try:
        doc = storage.read_json(cur().state_file, None)
    except StorageError:
        doc = None
    if isinstance(doc, dict):
        base.update(doc)
    return base


def load_seed():
    """冷啟動日線種子：黃金 trend_d1_seed；其他產品 trend_d1_seed_<symbol 細楷>（冇就空，唔會攞錯產品嘅種子）。"""
    try:
        if config.SYMBOL == "XAUUSD":
            import trend_d1_seed as mod
        else:
            import importlib
            mod = importlib.import_module("trend_d1_seed_" + config.SYMBOL.lower())
        return dict(mod.SEED)
    except Exception:  # noqa: BLE001
        return {}


def load_h4_seed():
    """[IDEAS #1421] H4 冷啟動種子（只有黃金有：trend_h4_seed.py，券商 M1 砌）。冇就空。"""
    try:
        if config.SYMBOL != "XAUUSD":
            return {}
        import trend_h4_seed
        return dict(trend_h4_seed.SEED)
    except Exception:  # noqa: BLE001
        return {}


def has_h4():
    return any(r in H4R.RULES for r in cur().rules)


def h4_ctx(state, days, now):
    """→ (已完成 H4 清單, 今日適用日線狀態, 上日 D1 ATR, 而家嗰根 H4 key)。"""
    key = int(now) // H4R.H4
    done = [b for b in H4R.bars_of(state.get("h4")) if b[0] < key]
    st, fa = H4R.day_ctx(days[:-1])
    return done, st, fa, key


# ------------------------------------------------------------------ 純計算：日線
def d1_merge(d1, bars):
    """bars：UTC K 線 [{"t","open","high","low","close"}] → 合併入 d1（key＝UTC 日數字串）。同一根重覆嚟冇影響。純函數。"""
    d1 = {k: dict(v) for k, v in (d1 or {}).items()}
    for b in bars:
        k = str(int(b["t"]) // 86400)
        r = d1.get(k)
        if r is None:
            d1[k] = {"o": b["open"], "h": b["high"], "l": b["low"], "c": b["close"], "t0": int(b["t"]), "t1": int(b["t"])}
            continue
        r["h"], r["l"] = max(r["h"], b["high"]), min(r["l"], b["low"])
        if b["t"] < r["t0"]:
            r["o"], r["t0"] = b["open"], int(b["t"])
        if b["t"] >= r["t1"]:
            r["c"], r["t1"] = b["close"], int(b["t"])
    if len(d1) > MAX_DAYS:
        for k in sorted(d1, key=int)[:-MAX_DAYS]:
            d1.pop(k)
    return d1


def days_of(d1):
    return [(int(k), d1[k]) for k in sorted(d1, key=int)]


def qkey(day):
    u = dt.datetime.fromtimestamp(int(day) * 86400, dt.timezone.utc)
    return u.year * 4 + (u.month - 1) // 3


def quarter_last_weekday(qk):
    y, q = divmod(qk, 4)
    nxt = dt.date(y + (q == 3), (q + 1) % 4 * 3 + 1, 1)
    d = nxt - dt.timedelta(days=1)
    while d.weekday() >= 5:
        d -= dt.timedelta(days=1)
    return (d - dt.date(1970, 1, 1)).days


def mkey(day):
    u = dt.datetime.fromtimestamp(int(day) * 86400, dt.timezone.utc)
    return u.year * 12 + u.month - 1


def month_last_weekday(mk):
    y, m0 = divmod(mk, 12)
    nxt = dt.date(y + (m0 == 11), (m0 + 1) % 12 + 1, 1)
    d = nxt - dt.timedelta(days=1)
    while d.weekday() >= 5:
        d -= dt.timedelta(days=1)
    return (d - dt.date(1970, 1, 1)).days


def mobrk_levels(days, today):
    """今個月頭 3 個交易日嘅高低；未夠 3 日或者今日仲係頭 3 日 → None。"""
    cur = [(d, r) for d, r in days if mkey(d) == mkey(today)]
    if len(cur) < 4 or today <= cur[2][0]:
        return None
    first = [r for _, r in cur[:3]]
    return max(r["h"] for r in first), min(r["l"] for r in first), cur[2][0]


def mobrk_signal(days, today, used):
    """[IDEAS #1114] 第 4 個交易日起第一次穿頭 3 日高（做多，SL 區間低）／低（做空，SL 區間高）；一個月一次。同 research h1_lab8.r1114。"""
    mk = mkey(today)
    if used.get("mobrk") == mk:
        return None
    lv = mobrk_levels(days, today)
    if lv is None:
        return None
    hi, lo, d3 = lv
    for d, r in days:
        if mkey(d) == mk and d3 < d < today and _break(r, hi, lo):
            return {"rule": "mobrk", "period": mk, "used_only": True}        # 今個月早過今日已經穿咗
    r = dict(days).get(today)
    if r is None:
        return None
    sg = _break(r, hi, lo)
    if not sg:
        return None
    return {"rule": "mobrk", "side": sg, "sl": round(lo if sg > 0 else hi, 2), "period": mk, "level": hi if sg > 0 else lo}


def atr_list(days, n=14):
    """同 batch_1019.atr：TR 用上日收市（第一日用自己收市），ATR[i]＝最近 n 個 TR 平均（i ≥ n 先有）。"""
    out, tr = [], []
    for i, (_, r) in enumerate(days):
        pc = days[i - 1][1]["c"] if i else r["c"]
        tr.append(max(r["h"] - r["l"], abs(r["h"] - pc), abs(r["l"] - pc)))
        out.append(sum(tr[i - n + 1:i + 1]) / n if i >= n else None)
    return out


def quantile(xs, q):
    """同 numpy.quantile 預設（linear）。"""
    s = sorted(xs)
    pos = (len(s) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def _break(r, hi, lo):
    up, dn = r["h"] >= hi, r["l"] <= lo
    if not (up or dn):
        return 0
    return 1 if up else -1                       # 同一日兩邊都穿：同回測一樣當做多


def qbrk_levels(days, today):
    prev = [r for d, r in days if qkey(d) == qkey(today) - 1]
    if not prev:
        return None
    hi, lo = max(r["h"] for r in prev), min(r["l"] for r in prev)
    return hi, lo, (hi + lo) / 2


def qbrk_signal(days, today, used):
    """今季第一次穿上季高低 → {"rule","side","sl","period"}；已用／未穿／冇上季數據 → None。days 包今日（今日 h／l 計到而家）。"""
    qk = qkey(today)
    if used.get("qbrk") == qk:
        return None
    lv = qbrk_levels(days, today)
    if lv is None:
        return None
    hi, lo, mid = lv
    for d, r in days:
        if qkey(d) == qk and d < today and _break(r, hi, lo):
            return {"rule": "qbrk", "period": qk, "used_only": True}          # 今季早過今日已經穿咗
    r = dict(days)[today] if today in dict(days) else None
    if r is None:
        return None
    sg = _break(r, hi, lo)
    if not sg:
        return None
    return {"rule": "qbrk", "side": sg, "sl": round(mid, 2), "period": qk, "level": hi if sg > 0 else lo}


def qbrk_adopt(days, today):
    """補入（使用者揀）：今季已經穿咗、仲未掂上季中位（未止蝕）→ {"rule","side","sl","period","since"}；否則 None。"""
    qk = qkey(today)
    lv = qbrk_levels(days, today)
    if lv is None:
        return None
    hi, lo, mid = lv
    cur = [(d, r) for d, r in days if qkey(d) == qk]
    for i, (d, r) in enumerate(cur):
        sg = _break(r, hi, lo)
        if not sg:
            continue
        stopped = any((x["l"] <= mid) if sg > 0 else (x["h"] >= mid) for _, x in cur[i:])
        return None if stopped else {"rule": "qbrk", "side": sg, "sl": round(mid, 2), "period": qk, "since": d, "adopt": True}
    return None


def lvbrk_signal(days, today, used):
    """昨日 ATR14 喺一年 20% 分位以下 → 今日穿前 20 日高低。days 最後一日要係今日。"""
    if used.get("lvbrk") == today or not days or days[-1][0] != today:
        return None
    prev = days[:-1]
    if len(prev) < 264:
        return None
    a = atr_list(prev)
    k = len(prev) - 1
    w = a[k - 249:k + 1]
    if any(x is None for x in w) or a[k] > quantile(w, 0.2):
        return None
    hi, lo = max(r["h"] for _, r in prev[-20:]), min(r["l"] for _, r in prev[-20:])
    sg = _break(days[-1][1], hi, lo)
    if not sg:
        return None
    return {"rule": "lvbrk", "side": sg, "sl": round((hi + lo) / 2, 2), "period": today, "level": hi if sg > 0 else lo}


def _nx_phase(now):
    return NX.phase(now, config.TREND_NISAFIX_ENTER_MIN, config.TREND_NISAFIX_WINDOW, config.TREND_NISAFIX_EXIT_MIN)


def exit_due(pos, days, now, h4=None):
    """到期平倉嘅原因或 None。qbrk：季尾最後一個平日 UTC ≥ 20:45，或者已經入咗下季；lvbrk：第 10 個交易日 UTC ≥ 20:45，或者第 11 日。"""
    if not pos or not days:
        return None
    if pos.get("rule") in D1R.RULES:                     # [11-10] D1 收市規則：用已完成日線判（新一日第一個心跳平）
        return D1R.plan_exit(pos, days[:-1])
    if pos.get("rule") in MR.RULES:                      # [IDEAS #1463] 月尾最後一個交易日指定時間之後平；過咗月都未平就即平
        ph, mk = MR.phase(config.TREND_MEREBAL_CAL, now, config.TREND_MEREBAL_UTC_MIN)
        if mk > int(pos.get("period") or 0):
            return "月尾已過，平"
        return "月尾收市平" if ph == "exit" else None
    if pos.get("rule") in NX.RULES:                      # [IDEAS #1697] 東京 09:53 之後平（定盤 09:55 一過即回吐）；過咗交易日／過咗月都即平
        ph, mk = _nx_phase(now)
        if mk > int(pos.get("period") or 0):
            return "交易日已過，平"
        return "東京定盤前平" if ph == "exit" else None
    if pos.get("rule") in HH.RULES:                      # [IDEAS #1638] 最後一個內地休市日香港收市前 10 分鐘平；過咗出場日即平（唔可以揸過內地重開日）
        return HH.exit_due(pos.get("period") or 0, now, config.TREND_HKHOL_LEAD_MIN)
    if pos.get("rule") in H4R.RULES:                     # [IDEAS #1421] H4 收市規則：已完成 H4 判追蹤出場；新一日判日線狀態
        if not days or h4 is None:
            return None
        done, st, _, _ = h4
        return H4R.plan_exit(pos, done, st, days[-1][0])
    today = days[-1][0]
    late = (int(now) % 86400) // 60 >= config.TREND_EXIT_UTC_MIN
    if pos.get("rule") == "qbrk":
        qk = int(pos.get("period") or 0)
        if qkey(today) > qk:
            return "季尾已過，平"
        if today >= quarter_last_weekday(qk) and late:
            return "季尾收市平"
        return None
    if pos.get("rule") == "mobrk":
        mk = int(pos.get("period") or 0)
        if mkey(today) > mk:
            return "月尾已過，平"
        if today >= month_last_weekday(mk) and late:
            return "月尾收市平"
        return None
    if pos.get("rule") == "lvbrk":
        idx = [d for d, _ in days]
        e0 = int(pos.get("period") or 0)
        n = sum(1 for d in idx if d >= e0)                # 入場日都計
        if n >= 11 or (n >= 10 and late):
            return "第 10 個交易日收市平"
    return None


def open_block(control_mode, account):
    if control_mode != "RUN":
        return f"control＝{control_mode}"
    if account.get("dry_run"):
        return "EA dry_run"
    ta = account.get("trade_allowed")
    if isinstance(ta, dict) and not all(bool(v) for v in ta.values()):
        return "EA 唔准交易"
    day = account.get("daily_pnl")
    if config.TREND_DAY_STOP_HKD and day is not None and day <= -abs(config.TREND_DAY_STOP_HKD):
        return f"{cur().magic} 今日 {day:+.0f} HKD ≤ −{config.TREND_DAY_STOP_HKD:g}"
    return None


COMPOUND_FILE = PREFIX + "compound.json"                # [11-12] 複利最高水位（成個服務＝一個戶口共用，所有簿同一個注碼）


def _num(x):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and 0 < x < float("inf") else None


def compound_base(account):
    """複利用嘅「本」：有結餘就用結餘（已平倉先算贏，浮動盈利唔算），冇就用權益。"""
    a = account or {}
    return _num(a.get("balance")) or _num(a.get("equity"))


def compound_peak(account, stored):
    """最高水位只升唔跌：max(已存, 而家嘅本)。純函數。"""
    cur_, old = compound_base(account), _num(stored)
    return max(x for x in (cur_, old) if x is not None) if (cur_ is not None or old is not None) else None


def track_compound(account):
    """心跳時更新最高水位（只喺創新高先寫）；回傳最高水位。複利冇開就唔讀唔寫。"""
    if not getattr(config, "TREND_COMPOUND", False):
        return None
    try:
        old = (storage.read_json(COMPOUND_FILE, {}) or {}).get("peak")
        peak = compound_peak(account, old)
        if peak is not None and (_num(old) is None or peak > _num(old)):
            storage.write_json(COMPOUND_FILE, {"peak": peak, "utc": market.fmt_utc(_m().now_ts())})
        return peak
    except StorageError:
        return None


def lots(account=None, peak=None):
    """固定手數；[11-12] 複利開咗（XAU_TREND_COMPOUND=1＋XAU_TREND_COMPOUND_UNIT_HKD > 0）就按「本」分級：
    floor(本 ÷ 每 0.01 手所需權益) × 0.01，夾喺 [固定手數, XAU_TREND_COMPOUND_MAX_LOTS]。只喺新開倉時用。
    ratchet（預設；使用者「贏加注、輸唔加、每次注碼一樣」）：本＝結餘最高水位（peak），只升唔跌；sym：本＝而家權益，跌會減。攞唔到數就用固定手數。"""
    per = getattr(config, "TREND_LOTS_BY_MAGIC", {}) or {}
    if cur().magic in per:                               # [11-20 949 0.05 手] 逐個 magic 固定手數，唔跟複利
        return per[cur().magic]
    base = max(0.01, min(float(config.TREND_LOTS), float(config.TREND_MAX_LOTS)))
    unit = float(getattr(config, "TREND_COMPOUND_UNIT_HKD", 0.0) or 0.0)
    if not getattr(config, "TREND_COMPOUND", False) or unit <= 0 or cur().magic in getattr(config, "TREND_FIXED_MAGICS", ()):
        return base
    if getattr(config, "TREND_COMPOUND_MODE", "ratchet") == "sym":
        eq = _num((account or {}).get("equity"))
    else:
        eq = compound_peak(account, peak)
    if eq is None:
        return base
    cap = max(base, float(getattr(config, "TREND_COMPOUND_MAX_LOTS", base) or base))
    return round(max(base, min(int(eq / unit + 1e-9) * 0.01, cap)), 2)


def plan(state, days, pos, price, now, block, pending):
    """→ (動作, 說明)。動作：None、("open", sig)、("close", reason)、("used", sig)。純函數（唔改 state）。"""
    if not days:
        return None, "冇日線"
    today = days[-1][0]
    h4 = h4_ctx(state, days, now) if (has_h4() or (state.get("pos") or {}).get("rule") in H4R.RULES) else None
    if pos or state.get("pos"):
        why = exit_due(state.get("pos") or {"rule": None}, days, now, h4)
        if pos and why and not pending:
            return ("close", why), why
        return None, "有倉（SL 伺服器端；到期平）" if pos else "等倉位回報"
    if pending:
        return None, "排緊指令"
    age = last_bar_age(state.get("d1"), now)
    if age is None or age > STALE_SEC:
        return None, "休市／K 線唔新鮮，唔開新倉"
    if recent_reject(state, now):
        return None, f"啱啱開倉被拒，{RETRY_SEC // 60} 分鐘後再試"
    used = state.get("used") or {}
    for rule in cur().rules:
        if rule in MR.RULES:                             # [IDEAS #1463] 訊號日指定時間之後、當日內入；一個月只試一次；數據由 _decide 預先攞好放 state["mr"]
            ph, mk = MR.phase(config.TREND_MEREBAL_CAL, now, config.TREND_MEREBAL_UTC_MIN)
            if ph != "enter" or used.get(rule) == mk or price is None:
                continue
            mr = state.get("mr") or {}
            if mr.get("mk") != mk or mr.get("idx") is None or mr.get("bond") is None:
                return None, f"{NAMES[rule]} 訊號日：未有股債數據（{mr.get('err') or '攞緊'}）"
            sg = MR.side(mr["idx"], mr["bond"])
            sig = {"rule": rule, "side": sg, "sl": round(price * (1 - sg * config.TREND_MEREBAL_SL_PCT / 100.0), config.PRICE_DIGITS), "period": mk}
            if sg < 0 and config.TREND_LONG_ONLY:        # 使用者 11-14「保留做多嗰邊，唔做淡」：跑贏月份唔開，當月記已用
                return ("used", sig), f"{NAMES[rule]}：指數當月 {mr['idx']:+.2%}、美債 {mr['bond']:+.2%} → 股票跑贏、只做多唔做淡，本月唔做"
            if block:
                return None, f"{NAMES[rule]} 有訊號但暫時唔開：{block}"
            return ("open", sig), f"{NAMES[rule]}：指數當月 {mr['idx']:+.2%}、美債 {mr['bond']:+.2%} → {'做多' if sg > 0 else '做空'}"
        if rule in NX.RULES:                             # [IDEAS #1697] 每月第 2 個日本營業日東京 09:00–09:10 入、只做多；一個月只試一次
            ph, mk = _nx_phase(now)
            if ph != "enter" or used.get(rule) == mk or price is None:
                continue
            sig = {"rule": rule, "side": 1, "sl": round(price * (1 - config.TREND_NISAFIX_SL_PCT / 100.0), config.PRICE_DIGITS), "period": mk}
            if block:
                return None, f"{NAMES[rule]} 有訊號但暫時唔開：{block}"
            return ("open", sig), f"{NAMES[rule]}：第 {NX.N_DAY} 個日本營業日東京 09:00 → 做多"
        if rule in HH.RULES:                             # [IDEAS #1638] 內地休市前最後一個香港交易日收市前 10 分鐘入、只做多；一段只試一次
            key = HH.enter_key(now, config.TREND_HKHOL_LEAD_MIN)
            if key is None or used.get(rule) == key or price is None:
                continue
            halt = HH.stopped(state.get("book"), config.TREND_HKHOL_STOP_PCT, config.TREND_HKHOL_MAX_SEG)
            sig = {"rule": rule, "side": 1, "sl": round(price * (1 - config.TREND_HKHOL_SL_PCT / 100.0), config.PRICE_DIGITS), "period": key}
            if halt:                                     # 使用者 11-17「蝕 10% 就停」：停咗就唔再開，呢段記已用
                return ("used", sig), f"{NAMES[rule]}：{halt}"
            if block:
                return None, f"{NAMES[rule]} 有訊號但暫時唔開：{block}"
            return ("open", sig), f"{NAMES[rule]}：內地休市前最後一個香港交易日收市前 → 做多，揸到 {dt.date.fromordinal(key).isoformat()} 收市前"
        if rule in H4R.RULES:                            # [IDEAS #1421] H4 收市規則：上一根 H4 啱啱完成、新一根開咗 15 分鐘內先入；一根只試一次
            done, st, fa, key = h4
            if not done or done[-1][0] != key - 1 or used.get(rule) == key or int(now) - key * H4R.H4 > H4R.LATE_SEC:
                continue
            sig = H4R.plan_open(rule, done, st, fa, price, digits=config.PRICE_DIGITS)
            if not sig:
                continue
            if block:
                return None, f"{NAMES[rule]} 有訊號但暫時唔開：{block}"
            return ("open", sig), f"{NAMES[rule]} 訊號"
        if rule in D1R.RULES:                            # [11-10] D1 收市規則：用已完成日線、新一日第一個心跳市價入
            done = days[:-1]
            if not done or used.get(rule) == done[-1][0] or done[-1][0] <= int((state.get("busy") or {}).get(rule, -1)):
                continue
            sig = D1R.plan_open(rule, done, price, long_only=config.TREND_LONG_ONLY, min_abs=config.TREND_MIN_SL_ABS, digits=config.PRICE_DIGITS)
            if not sig:
                continue
            if block:
                return None, f"{NAMES[rule]} 有訊號但暫時唔開：{block}"
            return ("open", sig), f"{NAMES[rule]} 訊號"
        if rule == "qbrk" and "qbrk" in cur().adopt and qkey(today) not in (state.get("adopted") or []):
            sig = qbrk_adopt(days, today)
            if sig and not exit_due({"rule": "qbrk", "period": sig["period"]}, days, now):
                return (None, f"補入 {NAMES['qbrk']} 等緊：{block}") if block else (("open", sig), "補入 10 月尾上季突破")
        sig = (qbrk_signal(days, today, used) if rule == "qbrk" else lvbrk_signal(days, today, used) if rule == "lvbrk"
               else mobrk_signal(days, today, used) if rule == "mobrk" else None)
        if not sig:
            continue
        if sig.get("used_only"):
            return ("used", sig), f"{NAMES[rule]} 今期已經用咗"
        risk = (price - sig["sl"]) * sig["side"] if price else 0
        if risk <= 0.5:
            return ("used", sig), f"{NAMES[rule]} 止蝕距離 {risk:.2f} ≤ 0.5，唔做"
        if block:
            return None, f"{NAMES[rule]} 有訊號但暫時唔開：{block}"
        return ("open", sig), f"{NAMES[rule]} 突破"
    curp = {"mobrk": mkey(today), "qbrk": qkey(today)}
    if cur().rules and all(r in curp and used.get(r) == curp[r] for r in cur().rules):
        return None, "冇倉；今期已用，等下一期"
    return None, (f"冇倉；{block}" if block else "冇倉，等突破")


def addon_mult():
    """[IDEAS #1312／#11112，使用者 11-18「改942」] 呢本簿加倉倍數（XAU_TREND_ADDON「magic:倍數」）；冇＝唔加倉。"""
    return getattr(config, "TREND_ADDON", {}).get(cur().magic)


def addon_plan(state, days, positions, price, block, pending):
    """主倉（D1 收市規則）持倉中：已完成 D1 收市 ≥ 入場價 ＋ 倍數 × 訊號日 ATR14（做空反轉）→ 加一張，只加一次。
    同 research/strategy_search/frame_1272.simulate（add_atr）：加倉喺觸發嗰根 D1 之後下一根開市入（真倉＝之後第一個心跳市價）；
    止蝕＝max(3×ATR14（觸發日）, 最低止蝕)，由加倉價計；手數＝主倉手數；出場同主倉一齊（規則出場／到期 CLOSE 全平；主倉止蝕咗就即平加倉）。
    只限部署後開嘅主倉（state pos 有 atr）；已經揸緊嘅舊倉唔追溯。→ (sig, 說明) 或 (None, 說明)。純函數。"""
    mult = addon_mult()
    sp = state.get("pos") or {}
    if not mult or sp.get("rule") not in D1R.RULES:
        return None, ""
    if sp.get("addon") is not None:
        return None, {"sent": "加倉指令排緊", "filled": "已加倉", "rejected": "加倉被拒（唔再試）", "closed": "加倉已平"}.get(sp.get("addon"), "")
    if sp.get("atr") is None:
        return None, "舊倉（冇記訊號日 ATR），唔加倉"
    if len(positions) != 1 or pending or price is None:
        return None, ""
    done = [x for x in days[:-1] if x[0] > int(sp.get("period") or 0)]          # 入場日起已完成嘅 D1
    side, entry = int(sp.get("side") or 0), float(positions[0].get("entry") or 0)
    if not done or not side or entry <= 0:
        return None, ""
    hit = next((d for d, r in done if side * (r["c"] - entry) >= mult * float(sp["atr"])), None)
    if hit is None:
        return None, f"未到加倉位（入場 {entry} {'+' if side > 0 else '−'} {mult:g}×ATR {float(sp['atr']):.2f}）"
    full = days[:-1]
    a = D1R.atr(full); fl = D1R.floor(full, config.TREND_MIN_SL_ABS)
    if a[-1] is None or fl is None:
        return None, ""
    risk = max(3 * a[-1], fl)
    if block:
        return None, f"夠加倉位但暫時唔加：{block}"
    sig = {"rule": sp["rule"], "side": side, "sl": round(price - side * risk, config.PRICE_DIGITS), "period": sp.get("period"), "addon": True}
    return sig, f"加倉：{dt.datetime.fromtimestamp(hit * 86400, dt.timezone.utc):%m-%d} 收市賺 ≥ {mult:g}×ATR（入場 {entry}）"


def addon_orphan(state, positions):
    """加倉後主倉已平（例如伺服器端止蝕）而加倉仲喺度 → 要即平（同回測：加倉最遲同主倉一齊完）。→ 原因或 None。"""
    sp = state.get("pos") or {}
    if sp.get("addon") != "filled" or len(positions) != 1:
        return None
    t = str(positions[0].get("ticket"))
    if sp.get("addon_ticket") is not None and t == str(sp["addon_ticket"]):
        return "主倉已平，加倉一齊平"
    return None


STALE_SEC = 300          # 最新 M1 收市超過 5 分鐘＝休市／冇數據：唔開新倉
RETRY_SEC = 600          # 開倉被 EA 拒絕之後 10 分鐘內唔再試


def revert_failed(state):
    """EA 拒絕嘅開倉（ok=False，例如休市 market closed）唔算用咗：撤返 used／adopted，等下次再試。改 state，回傳撤咗幾多張。"""
    n = 0
    for o in state.get("orders") or []:
        if o.get("kind") != "open" or not o.get("acked") or o.get("ok") or o.get("reverted"):
            continue
        rule = o.get("rule")
        period = o.get("period")
        if period is None:                               # 舊單冇記 period：qbrk 用季、lvbrk 用日
            day = int(float(o.get("ts") or 0)) // 86400
            period = qkey(day) if rule == "qbrk" else mkey(day) if rule == "mobrk" else day
        used = dict(state.get("used") or {})
        if used.get(rule) == period:
            used.pop(rule)
            state["used"] = used
        if rule == "qbrk":
            state["adopted"] = [x for x in (state.get("adopted") or []) if x != period]
        o["reverted"] = True
        n += 1
    return n


def last_bar_age(d1, now):
    days = days_of(d1 or {})
    return (now - (days[-1][1]["t1"] + 60)) if days else None


def recent_reject(state, now):
    return any(o.get("kind") == "open" and o.get("acked") and not o.get("ok") and now - float(o.get("ts") or 0) < RETRY_SEC
               for o in (state.get("orders") or []))


# ------------------------------------------------------------------ 回報／狀態
def cmd_text(state, now):
    if not config.TREND_LIVE:
        return ""
    return "\n".join(c["text"] for c in (state.get("pending_cmds") or [])
                     if (not c.get("acked") or now < (c.get("resend_until") or 0)) and now - c["ts"] < executor.CMD_TTL_SEC)


def _pending(state, now):
    return any((not c.get("acked")) and now - c["ts"] < executor.CMD_TTL_SEC for c in (state.get("pending_cmds") or []))


def ack(cid, payload, now):
    def mutate(state):
        found = executor.ack(state, cid, payload, now)
        for o in state.get("orders") or []:
            if o.get("id") == cid:
                o.update(acked=True, ok=bool(payload.get("ok")), ticket=payload.get("ticket"), message=str(payload.get("message") or "")[:120])
                if o.get("kind") == "open" and not payload.get("ok"):
                    state["pos"] = None                  # 開唔到：唔當有倉
                    revert_failed(state)                 # 唔當用咗訊號（例如休市被拒），開市再試
                if o.get("kind") == "add" and state.get("pos"):   # [#1312] 加倉：成功記 ticket；被拒唔再試（只試一次），主倉照揸
                    state["pos"] = {**state["pos"], "addon": "filled" if payload.get("ok") else "rejected", "addon_ticket": payload.get("ticket")}
        return (state if found else None), found
    for b in books() or [cur()]:                          # 指令 id 隨機，逐本簿搵
        with use(b):
            if storage.update(b.state_file, mutate, default_factory=empty_state):
                return True
    return False


def status(book=None):
    with use(book or cur()):
        return _status()


def status_extra():
    """[11-10] 額外簿（XAU_TREND_BOOKS）狀態；冇就 []。"""
    bs = books()
    return [status(b) for b in (bs[1:] if bs and bs[0].magic == config.TREND_MAGIC else bs)]


def _hkhol_status(st):
    now = dt.datetime.now(dt.timezone.utc).timestamp(); seg = HH.next_segment(now); n, tot = HH.stats(st.get("book"))
    return {"next": ({"enter": seg[0].isoformat(), "exit": seg[1].isoformat(), "days": seg[2]} if seg else None),      # None＝未有下一段嘅官方日曆表（唔會落單）
            "calendar_years": sorted(y for y in HH.HK_CLOSED if HH.ready(y)), "lead_min": config.TREND_HKHOL_LEAD_MIN, "sl_pct": config.TREND_HKHOL_SL_PCT,
            "stop_pct": config.TREND_HKHOL_STOP_PCT, "max_seg": config.TREND_HKHOL_MAX_SEG, "segments_done": n, "cum_pct": round(100 * tot, 3),
            "stopped": HH.stopped(st.get("book"), config.TREND_HKHOL_STOP_PCT, config.TREND_HKHOL_MAX_SEG)}


def _status():
    bk = cur(); st = load_state()
    try:
        acct = storage.read_json(bk.account_file, {}) or {}
    except StorageError:
        acct = {}
    days = days_of(st.get("d1") or {})
    levels = {}
    if days and "mobrk" in bk.rules:                              # [11-10] 網頁顯示今個月頭 3 日區間
        today = days[-1][0]; mk = mkey(today); lv = mobrk_levels(days, today)
        levels["mobrk"] = {"month": f"{mk // 12}-{mk % 12 + 1:02d}", "used": (st.get("used") or {}).get("mobrk") == mk,
                           "hi": lv[0] if lv else None, "lo": lv[1] if lv else None}
    return {"on": enabled(), "levels": levels, "names": {k: NAMES.get(k, k) for k in bk.rules}, "magic": bk.magic, "rules": list(bk.rules), "adopt": list(bk.adopt), "addon": addon_mult(), "lots": lots(acct, acct.get("compound_peak")),
            "compound": {"on": bool(getattr(config, "TREND_COMPOUND", False)), "unit_hkd": getattr(config, "TREND_COMPOUND_UNIT_HKD", 0.0), "max_lots": getattr(config, "TREND_COMPOUND_MAX_LOTS", None), "mode": getattr(config, "TREND_COMPOUND_MODE", "ratchet"), "peak_ok": acct.get("compound_peak") is not None},
            "d1_days": len(days), "d1_last": days[-1][0] if days else None, "h4_bars": len(st.get("h4") or {}),
            "merebal": ({"cal": config.TREND_MEREBAL_CAL, "idx": config.TREND_MEREBAL_IDX, "utc_min": config.TREND_MEREBAL_UTC_MIN, "sl_pct": config.TREND_MEREBAL_SL_PCT,
                         "key_days": [d.isoformat() for d in MR.key_days(config.TREND_MEREBAL_CAL, dt.datetime.now(dt.timezone.utc).year, dt.datetime.now(dt.timezone.utc).month)],
                         "data": st.get("mr"), "probe": st.get("mr_probe")} if "merebal" in bk.rules else None),
            "nisafix": ({"next_trade_day_jst": (lambda d: d.isoformat() if d else None)(NX.next_trade_day(dt.datetime.now(dt.timezone.utc).timestamp())),
                         "enter_min_jst": config.TREND_NISAFIX_ENTER_MIN, "window": config.TREND_NISAFIX_WINDOW, "exit_min_jst": config.TREND_NISAFIX_EXIT_MIN,
                         "sl_pct": config.TREND_NISAFIX_SL_PCT} if "nisafix" in bk.rules else None),
            "hkhol": (_hkhol_status(st) if "hkhol" in bk.rules else None), "pos": st.get("pos"), "used": st.get("used"),
            "account": {k: acct.get(k) for k in ("received_utc", "positions", "daily_pnl", "realized_total", "trade_allowed", "dry_run")},
            "orders": [{**o, "id": executor.mask_id(o.get("id"))} for o in (st.get("orders") or [])[-20:][::-1]],
            "book": (st.get("book") or [])[-50:][::-1], "last": st.get("last"),
            "pending": [executor.mask_cmd(c) for c in (st.get("pending_cmds") or []) if not c.get("acked")]}


def _unseen_meta(state):
    """[11-09] 心跳之間開完又平（冇見過倉位）：用最近一張成功、未入簿嘅開倉單補資料。"""
    last_close = max((b.get("closed_ts") or 0 for b in state.get("book") or []), default=0)
    o = next((x for x in reversed(state.get("orders") or []) if x.get("kind") == "open" and x.get("acked") and x.get("ok")
              and not x.get("booked") and (x.get("ts") or 0) > last_close), None)
    if not o:
        return None
    o["booked"] = True
    return {"ticket": o.get("ticket"), "side": o.get("side"), "lots": o.get("lots"), "entry": o.get("price"), "stop": o.get("sl"),
            "opened_ts": o.get("ts"), "ch": "趨勢" + str(o.get("rule") or ""), "decision_price": o.get("price"), "id": o.get("id")}


def _enqueue(m, state, kind, now, price, reason, sig=None, n_lots=None):
    cid = "w" + uuid.uuid4().hex[:7]
    if kind in ("open", "add"):
        text = executor.enqueue(state, "OPEN_LONG" if sig["side"] > 0 else "OPEN_SHORT", sig["sl"], None, now, cid, lots=n_lots,
                                magic=cur().magic, note=("加倉" if kind == "add" else "趨勢") + sig["rule"], add=(kind == "add"))
    else:
        text = executor.enqueue(state, "CLOSE", None, None, now, cid, magic=cur().magic)
    state["orders"] = [*state.get("orders", []), {"id": cid, "kind": kind, "ts": now, "utc": market.fmt_utc(now), "price": price,
                                                  "rule": (sig or {}).get("rule"), "side": (sig or {}).get("side"), "sl": (sig or {}).get("sl"),
                                                  "period": (sig or {}).get("period"), "adopt": bool((sig or {}).get("adopt")),
                                                  "lots": n_lots, "reason": reason, "applied": text, "acked": False}][-MAX_ORDERS:]
    m.log_event(f"📈 [{config.TEAM_NAME}] 趨勢簿 {cur().magic} {kind} {reason}｜{text}", component="trend", cmd=cid)
    return text


def handle_heartbeat(payload):
    with use(book_for(payload.get("magic")) or cur()):
        return _handle_heartbeat(payload)


def backfill_d1(state, now):
    """[11-10] 每本簿每 UTC 日一次：用本服務 M1 存檔補最近 BACKFILL_DAYS 日日線（新簿冇歷史、服務停過都補到）。"""
    today = int(now) // 86400
    if state.get("bf_day") == today:
        return 0
    rows = []
    for k in range(BACKFILL_DAYS, -1, -1):
        day = dt.datetime.fromtimestamp((today - k) * 86400, dt.timezone.utc).strftime("%Y-%m-%d")
        try:
            got = storage.read_json(f"{config.PREFIX}bars/{day}.jsonl", []) or []
        except StorageError:
            got = []
        rows += [{"t": int(x["utc"]), "open": x["open"], "high": x["high"], "low": x["low"], "close": x["close"]}
                 for x in got if isinstance(x, dict) and x.get("utc") is not None and not closed_window(int(x["utc"]))]
    d1 = state.get("d1") or {}
    if len(d1) < 270:
        d1 = {**load_seed(), **d1}
    bad = [k for k, r in d1.items() if int(k) < today and closed_window(int(r.get("t0") or 0))]   # [11-10] 之前混入休市時段假 K 線嘅日（唔掂今日）：重新計
    for k in bad:
        d1.pop(k)
        seed = load_seed().get(k)
        if seed and not closed_window(int(seed.get("t0") or 0)):
            d1[k] = dict(seed)
    if rows or bad:
        state["d1"] = d1_merge(d1, rows)
    if rows and has_h4():                                # [IDEAS #1421] 同一批 M1 存檔順手補 H4
        state["h4"] = H4R.h4_merge(state.get("h4") or {}, rows)
    state["bf_day"] = today
    return len(rows)


def closed_window(ts):
    """[11-10] 黃金休市：星期六全日、星期日 21:00 UTC 前。EA 喺夏令轉換補歷史會將星期五 K 線標錯時間（11-01 00:00 UTC 有 12 根），呢啲唔入日線。"""
    wd = (int(ts) // 86400 + 3) % 7                     # 0＝星期一
    if wd == 6 and config.TREND_DROP_SUNDAY:            # [IDEAS #1442] 白銀：星期日開市嗰一兩個鐘唔當一日（回測用交易日日線，冇星期日 K 線）；黃金唔變
        return True
    return wd == 5 or (wd == 6 and int(ts) % 86400 < 21 * 3600)


def _handle_heartbeat(payload):
    m = _m(); now = m.now_ts()
    if config.TREND_ACCOUNT and str(payload.get("account") or "").strip() != config.TREND_ACCOUNT:
        return m.jsonify({"status": "ignored", "message": "account not allowed", "cmd_text": ""}), 200
    m.shadow_feed(payload, now)                          # 用返 926 圖（XAU_TREND_MAGIC=926）時 921 影子照用呢張圖嘅 K 線（同 reverse_live 一樣；921 心跳新鮮就唔用）
    offset = m.server_offset(payload, now)
    account = {k: market.to_float(payload.get(k)) for k in ("equity", "balance", "floating", "daily_pnl", "realized_total", "margin_level")}
    account.update(account_id=str(payload.get("account") or "")[:24], dry_run=bool(payload.get("dry_run")), positions=m.own_positions(payload, offset),
                   trade_allowed=(payload.get("trade_allowed") if isinstance(payload.get("trade_allowed"), dict) else None),
                   received_utc=market.fmt_utc(now), received_ts=now, magic=cur().magic,
                   symbol=str(payload.get("symbol") or "")[:16], product_ok=m.product_ok(payload))
    account["compound_peak"] = track_compound(account)     # 喺寫戶口快照之前，等網頁 status 都睇到最高水位
    try:
        storage.write_json(cur().account_file, account)
    except StorageError as exc:
        m.log_event(f"⚠️ 趨勢簿戶口快照寫入失敗：{exc}", severity="WARNING")
    state = load_state()
    bars = market.parse_hist(payload.get("m1_hist"))
    b = market.parse_bar(payload.get("m1_ohlc"))
    if b:
        bars.append(b)
    price = b["close"] if b else None
    if account["product_ok"] and bars:
        d1 = state.get("d1") or {}
        if len(d1) < 270:
            d1 = {**load_seed(), **d1}
        state["d1"] = d1_merge(d1, [{"t": x["time"] - offset, **{k: x[k] for k in ("open", "high", "low", "close")}} for x in bars
                                    if not (config.TREND_DROP_SUNDAY and closed_window(x["time"] - offset))])
    if account["product_ok"] and has_h4():               # [IDEAS #1421] H4 K 線：冷啟動用種子，之後由心跳 M1 合併
        h4 = state.get("h4") or {}
        if len(h4) < 300:
            h4 = {**load_h4_seed(), **h4}
        state["h4"] = H4R.h4_merge(h4, [{"t": x["time"] - offset, **{k: x[k] for k in ("open", "high", "low", "close")}} for x in bars
                                        if not closed_window(x["time"] - offset)])
    if account["product_ok"]:
        try:
            backfill_d1(state, now)
        except Exception as exc:  # noqa: BLE001
            m.log_event(f"⚠️ 趨勢簿 {cur().magic} 日線補數失敗（唔影響交易）：{type(exc).__name__}: {exc}", severity="WARNING", component="trend")
    import live_book
    _ps = account.get("positions") or []
    _sp = state.get("pos") or {}
    if _sp and len(_ps) == 1 and _sp.get("ticket") is None and _sp.get("addon") is None:
        state["pos"] = _sp = {**_sp, "ticket": _ps[0].get("ticket")}          # [#1312] 記低主倉 ticket（加倉之前只得一張）
    pos = next((p for p in _ps if _sp.get("ticket") is not None and str(p.get("ticket")) == str(_sp["ticket"])), None) or (_ps or [None])[0]
    try:
        for t in live_book.track(state, state.get("pos_seen"), pos, account.get("realized_total"), now=now,
                                 extra=lambda p: {"ch": "趨勢" + str((state.get("pos") or {}).get("rule") or "")},
                                 unseen=lambda: _unseen_meta(state)):
            sp0 = state.get("pos") or {}
            ours = any(o.get("kind") == "close" and float(o.get("ts") or 0) >= float(sp0.get("ts") or 0) for o in state.get("orders") or [])
            f = live_book.manual_fix(t, price if price is not None else (state.get("last") or {}).get("price"), ours)   # [11-16] 人手平倉：EA 已實現唔計 magic 0 嘅成交
            if f is not t:
                bk = state.get("book") or []
                if bk and bk[-1] is t:
                    bk[-1] = f
                tag = "人手平倉" if f.get("manual") else "伺服器端止蝕"
                m.log_event(f"📗 [{config.TEAM_NAME}] 趨勢簿 {cur().magic} 平倉（估：{tag}，EA 冇回報損益）出場約 {f.get('exit_est')}｜約 {f['pnl_hkd']:+.2f} HKD｜約 {f.get('r')}R", component="trend")
                m.notify.tg_send(f"📗 趨勢簿（{cur().magic}）平倉（估：{tag}）｜出場約 {f.get('exit_est')}｜約 {f['pnl_hkd']:+.2f} HKD｜約 {f.get('r')}R｜EA 冇回報損益，數字係用心跳價估")
                continue
            m.log_event(f"📗 [{config.TEAM_NAME}] 趨勢簿平倉 {t['pnl_hkd']:+.2f} HKD", component="trend")
    except Exception as exc:  # noqa: BLE001
        m.log_event(f"⚠️ 趨勢簿成交簿記錄失敗（唔影響交易）：{type(exc).__name__}: {exc}", severity="WARNING", component="trend")
    if revert_failed(state):                               # 包括部署前已經被拒嘅舊單（11-08 21:08 休市補入）
        m.log_event(f"📈 [{config.TEAM_NAME}] 趨勢簿：之前被 EA 拒絕嘅開倉唔當用咗，開市再試", component="trend")
    sp = state.get("pos") or {}
    if sp and not pos and not _pending(state, now) and (state.get("pos_seen") or now - float(sp.get("ts") or 0) > 600):
        if sp.get("rule") in D1R.RULES and not any(o.get("kind") == "close" and float(o.get("ts") or 0) >= float(sp.get("ts") or 0)
                                                   for o in state.get("orders") or []):
            state["busy"] = {**(state.get("busy") or {}), sp["rule"]: int(now) // 86400}   # 止蝕嗰日嘅訊號唔入（同回測 busy）
        state["pos"] = None                                # 伺服器端止蝕／到期平咗
    state["pos_seen"] = pos
    if not enabled():
        why = "趨勢簿未開（XAU_TREND_LIVE=0）"
    elif not account["product_ok"]:
        why = f"⚠ {cur().magic} 圖唔係 {config.SYMBOL}（symbol={account['symbol'] or '冇報'}）：唔出指令"
    else:
        why = _decide(m, state, account, pos, price, now)
    state["last"] = {"ts": now, "utc": market.fmt_utc(now), "price": price, "note": why}
    try:
        storage.write_json(cur().state_file, state)
    except StorageError as exc:
        m.log_event(f"⚠️ 趨勢簿狀態寫入失敗：{exc}", severity="ERROR")
    return m.jsonify({"status": "monitoring", "team": config.TEAM_NAME, "book": "trend", "magic": cur().magic,
                      "mode": "live" if config.TREND_LIVE else "off", "cmd_text": cmd_text(state, now), "message": why}), 200


MR_RETRY_SEC = 600       # 訊號日攞唔到數據：10 分鐘後再試


def merebal_prefetch(m, state, pos, now, fetcher=None):
    """[IDEAS #1463] 訊號日（入場窗口）而本月未用：攞一次股債當月回報放 state["mr"]；失敗 10 分鐘後再試，記 WARNING。"""
    if "merebal" not in cur().rules:
        return
    day = int(now) // 86400
    if (state.get("mr_probe") or {}).get("day") != day:  # 每 UTC 日一次連線檢查（等訊號日之前已經知道攞唔攞到數據）
        pr = merebal_feed.probe(config.TREND_MEREBAL_IDX, **({"fetcher": fetcher} if fetcher else {}))
        state["mr_probe"] = {"day": day, "utc": market.fmt_utc(now), **pr}
        if pr.get("err"):
            m.log_event(f"⚠️ [{config.TEAM_NAME}] 趨勢簿 {cur().magic} 月尾股債再平衡：每日數據連線檢查失敗（{pr['err']}）", severity="WARNING", component="trend")
    if pos or state.get("pos"):
        return
    ph, mk = MR.phase(config.TREND_MEREBAL_CAL, now, config.TREND_MEREBAL_UTC_MIN)
    if ph != "enter" or (state.get("used") or {}).get("merebal") == mk:
        return
    mr = state.get("mr") or {}
    if mr.get("mk") == mk and (mr.get("idx") is not None or now - float(mr.get("ts") or 0) < MR_RETRY_SEC):
        return
    today = dt.datetime.fromtimestamp(int(now), dt.timezone.utc).date()
    snap = merebal_feed.snapshot(config.TREND_MEREBAL_IDX, today, **({"fetcher": fetcher} if fetcher else {}))
    state["mr"] = {"mk": mk, "ts": now, "utc": market.fmt_utc(now), **snap}
    if snap.get("err"):
        m.log_event(f"⚠️ [{config.TEAM_NAME}] 趨勢簿 {cur().magic} 月尾股債再平衡：訊號日攞唔到數據（{snap['err']}），10 分鐘後再試；今日攞唔到就今個月唔做", severity="WARNING", component="trend")
    else:
        m.log_event(f"📈 [{config.TEAM_NAME}] 趨勢簿 {cur().magic} 月尾股債再平衡數據：{config.TREND_MEREBAL_IDX} 當月 {snap['idx']:+.2%}、美債 {snap['bond']:+.2%}", component="trend")


def _decide(m, state, account, pos, price, now):
    control = m.load_control()
    try:
        merebal_prefetch(m, state, pos, now)
    except Exception as exc:  # noqa: BLE001
        m.log_event(f"⚠️ 趨勢簿 {cur().magic} 月尾股債再平衡攞數據出錯（唔影響其他）：{type(exc).__name__}: {exc}", severity="WARNING", component="trend")
    if control.get("mode") == "STOP" and pos and not _pending(state, now):
        _enqueue(m, state, "close", now, price, "control＝STOP")
        return "control＝STOP，排平倉"
    days = days_of(state.get("d1") or {})
    positions = account.get("positions") or []
    orphan = addon_orphan(state, positions)
    if orphan and not _pending(state, now):
        _enqueue(m, state, "close", now, price, orphan)
        return f"平倉（{orphan}）"
    sp = state.get("pos") or {}
    if sp.get("addon") == "filled" and len(positions) == 1 and str(positions[0].get("ticket")) == str(sp.get("ticket")):
        state["pos"] = {**sp, "addon": "closed"}                               # 加倉自己止蝕咗，主倉照揸
    elif sp.get("addon") == "sent" and len(positions) == 1 and now - float(sp.get("addon_ts") or 0) > executor.CMD_TTL_SEC + 120:
        state["pos"] = {**sp, "addon": "rejected"}                             # 加倉指令過期冇回報（EA 冇收到）：當冇加，唔再試
    block = open_block(control.get("mode"), account)
    act, why = plan(state, days, pos, price, now, block, _pending(state, now))
    if not act and pos:
        sig, why2 = addon_plan(state, days, positions, price, block, _pending(state, now))
        if sig:
            n = float(positions[0].get("lots") or 0) or lots(account, account.get("compound_peak"))
            _enqueue(m, state, "add", now, price, why2, sig=sig, n_lots=n)
            state["pos"] = {**(state.get("pos") or {}), "addon": "sent", "addon_ts": now}
            m.log_event(f"📈 [{config.TEAM_NAME}] 趨勢簿 {cur().magic} 加倉{'多' if sig['side'] > 0 else '空'} {n:.2f} 手 SL {sig['sl']}（{why2}）", component="trend")
            try:
                m.notify.tg_send(f"📈 趨勢簿（{cur().magic}）加倉{'多' if sig['side'] > 0 else '空'} {n:.2f} 手｜{why2}｜現價 {price}｜SL {sig['sl']}")
            except Exception:  # noqa: BLE001
                pass
            return f"加倉 {n:.2f} 手（SL {sig['sl']}）"
        if why2:
            why = f"{why}；{why2}"
    if not act:
        return why
    kind, arg = act
    if kind == "close":
        _enqueue(m, state, "close", now, price, arg)
        sp = state.get("pos") or {}
        if sp.get("rule") in D1R.RULES and len(days) >= 2:
            state["busy"] = {**(state.get("busy") or {}), sp["rule"]: days[-2][0]}       # 出場嗰根（已完成）嘅訊號唔入
        return f"平倉（{arg}）"
    sig = arg
    state["used"] = {**(state.get("used") or {}), sig["rule"]: sig["period"]}
    if sig.get("adopt"):
        state["adopted"] = [*(state.get("adopted") or []), sig["period"]][-8:]
    if kind == "used":
        m.log_event(f"📈 [{config.TEAM_NAME}] 趨勢簿：{why}", component="trend")
        return why
    n = lots(account, account.get("compound_peak"))
    _enqueue(m, state, "open", now, price, why, sig=sig, n_lots=n)
    state["pos"] = {"rule": sig["rule"], "side": sig["side"], "sl": sig["sl"], "period": sig["period"], "ts": now, "utc": market.fmt_utc(now),
                    "price": price, "adopt": bool(sig.get("adopt"))}
    if addon_mult() and sig["rule"] in D1R.RULES and len(days) >= 2:              # [#1312] 記低訊號日 ATR14（加倉門檻用）；冇呢個欄位嘅舊倉唔加倉
        a = D1R.atr(days[:-1])
        if a and a[-1] is not None:
            state["pos"]["atr"] = round(a[-1], 4)
    m.log_event(f"📈 [{config.TEAM_NAME}] 趨勢簿開{'多' if sig['side'] > 0 else '空'} {n:.2f} 手 SL {sig['sl']}（{why}）", component="trend")
    try:
        m.notify.tg_send(f"📈 趨勢簿（{cur().magic}）開{'多' if sig['side'] > 0 else '空'} {n:.2f} 手｜{why}｜現價 {price}｜SL {sig['sl']}")
    except Exception:  # noqa: BLE001
        pass
    return f"開{'多' if sig['side'] > 0 else '空'} {n:.2f} 手（SL {sig['sl']}）"
