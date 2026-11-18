"""[EA v0.44，使用者 11-18「所有嘢都係 EA 裏面 set 好晒，人手乜嘢都唔使整」] EA 自動搵簿。
EA 開機同每分鐘向候選服務送 action=discover（帶 account、symbol）；服務回「呢個戶口喺我度有邊啲 magic」：
  ① 本服務趨勢簿（XAU_TREND_LIVE＋XAU_TREND_MAGIC／XAU_TREND_BOOKS）而且戶口＝XAU_TREND_ACCOUNT；
  ② 最近 SEEN_DAYS 日喺本服務、用同一個戶口送過心跳嘅 magic（舊圖：921 資料源、931–936 訊號書等）。
戶口號碼只喺服務 env 同私人 GCS（ea_seen.json），唔入 EA、唔入 repo。
另外：心跳帶 unclaimed（EA 見到冇圖負責嘅 magic）→ 每個 magic 每 30 分鐘記一次 WARNING，巡檢會見到（要使用者加一張圖）。"""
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


def magics_for(payload, trend_books=(), now=None):
    """→ 排好序嘅 magic 列表（int）。trend_books＝本服務趨勢簿 magic（由 main 傳入，方便測試）。"""
    now = time.time() if now is None else now
    acct = _acct(payload)
    if not acct:
        return []
    out = set()
    want = str(getattr(config, "TREND_ACCOUNT", "") or "")
    if getattr(config, "TREND_LIVE", False) and want and acct == want:
        out |= {int(m) for m in trend_books if m}
    try:
        row = (storage.read_json(SEEN_FILE, {}) or {}).get(acct) or {}
    except Exception:  # noqa: BLE001
        row = {}
    out |= {int(m) for m, t in row.items() if str(m).isdigit() and now - float(t) < SEEN_DAYS * 86400}
    return sorted(out)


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
