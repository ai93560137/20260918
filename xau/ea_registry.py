"""[EA v0.44，使用者 11-18「所有嘢都係 EA 裏面 set 好晒，人手乜嘢都唔使整」] EA 自動搵簿。
EA 開機同每分鐘向候選服務送 action=discover（帶 account、symbol）；服務回「呢個戶口喺我度有邊啲 magic」：
  ① 本服務趨勢簿（XAU_TREND_LIVE＋XAU_TREND_MAGIC／XAU_TREND_BOOKS）而且戶口＝XAU_TREND_ACCOUNT；
  ② 最近 SEEN_DAYS 日喺本服務、用同一個戶口送過心跳嘅 magic（舊圖：921 資料源、931–936 訊號書等）。
戶口號碼只喺服務 env 同私人 GCS（ea_seen.json），唔入 EA、唔入 repo。
回應分 live（真倉／有落單權）同 feed（只送數據）；EA 先搶 live。discover 帶 unclaimed_live／unclaimed_feed：
  live 冇圖負責 → 即刻 WARNING＋Telegram；feed → 30 分鐘一次 WARNING。舊版心跳 unclaimed 照舊節流記低。"""
import time

import config
import storage

SEEN_FILE = config.PREFIX + "ea_seen.json"
SEEN_DAYS = 7
WRITE_EVERY = 600          # 同一個（戶口, magic）10 分鐘內唔重寫
WARN_EVERY = 1800
_LAST_WRITE = {}
_LAST_WARN = {}


def _acct(payload):
    return str(payload.get("account") or "").strip()[:24]


def note(payload, now=None):
    """心跳經過時記低（戶口, magic）最後見到時間。唔影響心跳：出錯就算。"""
    acct, magic = _acct(payload), str(payload.get("magic") or "").strip()
    if not acct or not magic.isdigit():
        return False
    now = time.time() if now is None else now
    key = (acct, magic)
    if key in _LAST_WRITE and now - _LAST_WRITE[key] < WRITE_EVERY:
        return False
    _LAST_WRITE[key] = now

    def mutate(data):
        data = dict(data or {})
        row = dict(data.get(acct) or {})
        row[magic] = now
        data[acct] = {m: t for m, t in row.items() if now - float(t) < SEEN_DAYS * 86400}
        return data, True
    try:
        storage.update(SEEN_FILE, mutate, default_factory=dict)
        return True
    except Exception:  # noqa: BLE001
        return False


class SeenUnavailable(Exception):
    """ea_seen.json 讀唔到：discover 要回 error，等 EA 沿用呢個服務上次成功嘅清單（唔好當 feed 簿消失）。"""


def _is_live(magic, trend_live):
    if magic in trend_live:
        return True
    try:                                   # 有落單權嘅簿（訊號書 BOOK_EXECUTE；非訊號書＝本服務 MAGIC 而 EXECUTE=1）
        if getattr(config, "SIGNAL_BOOK", False):
            return bool(config.book_live(magic))
        return magic == int(config.MAGIC) and bool(config.EXECUTE)
    except Exception:  # noqa: BLE001
        return False


def books_for(payload, trend_books=(), now=None):
    """→ (live, feed)：兩個排好序嘅 int 列表、冇交叉。
    live＝真倉趨勢簿（TREND_LIVE 而且戶口＝TREND_ACCOUNT）＋任何有落單權而最近見過嘅簿；feed＝其餘最近見過、只送數據嘅簿。
    EA 一定先搶晒 live 先搶 feed（總指揮 11-18 審 #1081 🔴1）。讀 ea_seen.json 失敗 → raise SeenUnavailable。"""
    now = time.time() if now is None else now
    acct = _acct(payload)
    if not acct:
        return [], []
    trend = set()
    want = str(getattr(config, "TREND_ACCOUNT", "") or "")
    if getattr(config, "TREND_LIVE", False) and want and acct == want:
        trend = {int(m) for m in trend_books if m}
    try:
        row = (storage.read_json(SEEN_FILE, {}) or {}).get(acct) or {}
    except Exception as e:  # noqa: BLE001
        raise SeenUnavailable(str(e)) from e
    seen = {int(m) for m, t in row.items() if str(m).isdigit() and now - float(t) < SEEN_DAYS * 86400}
    allm = trend | seen
    live = {m for m in allm if _is_live(m, trend)}
    return sorted(live), sorted(allm - live)


def magics_for(payload, trend_books=(), now=None):
    """→ live＋feed 合併（舊介面）。讀唔到 seen 時至少回趨勢簿。"""
    try:
        live, feed = books_for(payload, trend_books, now)
    except SeenUnavailable:
        acct = _acct(payload)
        want = str(getattr(config, "TREND_ACCOUNT", "") or "")
        return sorted({int(m) for m in trend_books if m}) if getattr(config, "TREND_LIVE", False) and want and acct == want else []
    return sorted(set(live) | set(feed))


LIVE_REPEAT = 600          # live 冇圖負責：第一次即刻 WARNING＋Telegram，之後持續就每 10 分鐘再提
_LAST_LIVE = {}


def _parse(raw):
    return [m for m in (x.strip() for x in str(raw or "").split(",")) if m.isdigit()]


def unclaimed_alert(payload, live, feed, log, tg, now=None):
    """discover 帶 unclaimed_live／unclaimed_feed（EA 見到冇新鮮鎖嘅簿）。只認本服務自己清單入面嘅 magic（兩個黃金服務唔會重複報）。
    live → 即刻 WARNING＋Telegram「真倉簿 xxx 冇圖負責，請加開一張 <商品> 圖」；feed → 30 分鐘節流 WARNING。回傳 (live 報咗, feed 報咗)。"""
    now = time.time() if now is None else now
    sym = str(payload.get("symbol") or "").strip()[:16] or config.SYMBOL
    live_s, feed_s = {str(m) for m in live}, {str(m) for m in feed}
    got_l = []
    for m in _parse(payload.get("unclaimed_live")):
        if m not in live_s or (m in _LAST_LIVE and now - _LAST_LIVE[m] < LIVE_REPEAT):
            continue
        _LAST_LIVE[m] = now
        got_l.append(m)
    if got_l:
        msg = f"🚨 [{config.TEAM_NAME}] 真倉簿 {'、'.join(got_l)} 冇圖負責，請加開一張 {sym} 圖（掛 TianfuExecutor 即可，唔使設定）"
        log(msg, severity="WARNING", component="ea")
        try:
            tg(msg)
        except Exception:  # noqa: BLE001
            pass
    got_f = []
    for m in _parse(payload.get("unclaimed_feed")):
        if m not in feed_s or (m in _LAST_WARN and now - _LAST_WARN[m] < WARN_EVERY):
            continue
        _LAST_WARN[m] = now
        got_f.append(m)
    if got_f:
        log(f"⚠️ [{config.TEAM_NAME}] 資料源簿 {'、'.join(got_f)} 冇圖負責（{sym}）：唔影響落單；有空加開一張同商品圖",
            severity="WARNING", component="ea")
    return got_l, got_f


def unclaimed_warn(payload, log, now=None):
    """心跳帶 unclaimed＝"944,948"：有 magic 冇圖負責 → 節流記 WARNING。回傳記咗嘅 magic。"""
    raw = str(payload.get("unclaimed") or "").strip()
    if not raw:
        return []
    now = time.time() if now is None else now
    got = []
    for m in (x.strip() for x in raw.split(",")):
        if not m.isdigit() or (m in _LAST_WARN and now - _LAST_WARN[m] < WARN_EVERY):
            continue
        _LAST_WARN[m] = now
        got.append(m)
    if got:
        log(f"⚠️ [{config.TEAM_NAME}] EA 報 magic {'、'.join(got)} 冇圖負責（{str(payload.get('symbol') or '')[:16]}）：要使用者喺 MT5 加開一張同商品圖（掛 TianfuExecutor 即可，唔使設定）",
            severity="WARNING", component="ea")
    return got
