#!/usr/bin/env python3
"""📟 即時報價 Telegram（俾 Siri 讀出）——只係報價資訊，唔係落單指令，唔會落單。

[R-QTG] 使用者 11-20：「每分鐘將我想要嘅 ES、NQ、HSI 即時報價 send 去 Telegram，由 Siri 讀出嚟；
可以俾我 set 時間開關。」

由 systemd timer `zhuge-quote-tg.timer` 每分鐘叫一次（oneshot），每次：
  1. 讀 Telegram 新訊息（只接受 QUOTE_TG_CHAT_ID 嗰個對話），處理開關／時間指令；
  2. 如果開咗、喺時段內、到咗間隔 → 攞報價、發一句純文字（冇 emoji、冇表格）。

報價來源：
  恒指期貨：富途 OpenD 即時（HK.HSImain，本機 127.0.0.1:11111）
  標普／納指期貨：Yahoo ES=F、NQ=F（約 10 分鐘延遲；使用者 11-20 要求訊息唔再寫）

設定（唔係秘密嘅預設值喺 settings.env；權杖只放 ~/zhuge/env）：
  QUOTE_TG_BOT_TOKEN   新 bot 嘅 token（必填；唔好用 TG_BOT_TOKEN）
  QUOTE_TG_CHAT_ID     你嘅 chat id（必填）
  QUOTE_TG_WINDOWS     預設時段（香港時間），例如 09:15-12:00,13:00-16:30,21:30-00:30；跨午夜得
  QUOTE_TG_DAYS        邊幾日發，1=星期一 … 7=星期日，例如 1-5；跨午夜嗰段算開始嗰日
  QUOTE_TG_EVERY       每幾多分鐘發一次（1–60）
  QUOTE_TG_MIN_MOVE    0＝每次都發；>0＝任何一隻同上次發嘅相差超過咁多點先發
  QUOTE_TG_SYMBOLS     發邊幾隻，次序照寫：HSI,ES,NQ
用 Telegram 指令改嘅設定存喺 ~/zhuge/quote_tg_state.json，蓋過上面預設；/重設 返去預設。
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

HKT = ZoneInfo("Asia/Hong_Kong")
STATE_PATH = os.path.expanduser(os.environ.get("QUOTE_TG_STATE", "~/zhuge/quote_tg_state.json"))
UA = "Mozilla/5.0 (X11; Linux x86_64) quote-tg/1.0"

NAMES = {"HSI": "恒指期貨", "ES": "標普期貨", "NQ": "納指期貨"}
YAHOO = {"ES": "ES=F", "NQ": "NQ=F"}
DEFAULTS = {
    "enabled": True,
    "windows": "09:15-12:00,13:00-16:30,21:30-00:30",
    "days": "1-5",
    "every": 1,
    "min_move": 0,
    "symbols": "HSI,ES,NQ",
}
ENV_KEYS = {"windows": "QUOTE_TG_WINDOWS", "days": "QUOTE_TG_DAYS", "every": "QUOTE_TG_EVERY",
            "min_move": "QUOTE_TG_MIN_MOVE", "symbols": "QUOTE_TG_SYMBOLS"}

HELP = (
    "報價 bot（只係資訊，唔係落單指令）：撳下面嘅掣就得。\n"
    "報價：即刻發一次。狀態：睇設定。開／關：開始／停發。\n"
    "時段、日子、間隔、變動：撳入去揀。\n"
    "自訂時段可以打：/時間 07:00-06:00（香港時間，跨午夜得）"
)


# ── 設定 ─────────────────────────────────────────────
def load_state() -> dict:
    try:
        with open(STATE_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_state(st: dict) -> None:
    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STATE_PATH)


def settings(st: dict) -> dict:
    """預設 < settings.env／~/zhuge/env < Telegram 指令（state['cfg']）。"""
    cfg = dict(DEFAULTS)
    for k, env in ENV_KEYS.items():
        v = os.environ.get(env, "").strip()
        if v:
            cfg[k] = v
    cfg.update(st.get("cfg", {}))
    cfg["every"] = max(1, min(60, int(float(cfg["every"]))))
    cfg["min_move"] = max(0.0, float(cfg["min_move"]))
    return cfg


def parse_windows(text: str) -> list[tuple[int, int]]:
    """'09:15-12:00,21:30-00:30' → [(555, 720), (1290, 30)]（分鐘）；格式錯就 ValueError。"""
    out = []
    for part in text.replace("，", ",").replace("～", "-").replace("~", "-").split(","):
        part = part.strip()
        if not part:
            continue
        a, b = part.split("-")
        out.append((_hm(a), _hm(b)))
    if not out:
        raise ValueError("冇時段")
    return out


def _hm(s: str) -> int:
    s = s.strip().replace("：", ":")
    h, m = (s.split(":") + ["0"])[:2] if ":" in s else (s, "0")
    h, m = int(h), int(m)
    if not (0 <= h <= 24 and 0 <= m < 60) or (h == 24 and m):
        raise ValueError(s)
    return h * 60 + m


def parse_days(text: str) -> set[int]:
    """'1-5' / '1,3,5' / '6-1'（星期六至一）→ {1..7}。"""
    out: set[int] = set()
    for part in text.replace("，", ",").split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = (int(x) for x in part.split("-"))
            d = a
            while True:
                out.add(d)
                if d == b:
                    break
                d = d % 7 + 1
                if len(out) > 7:
                    break
        else:
            out.add(int(part))
    if not out or not out <= set(range(1, 8)):
        raise ValueError(text)
    return out


def in_window(now: datetime, windows: list[tuple[int, int]], days: set[int]) -> bool:
    t = now.hour * 60 + now.minute
    today = now.isoweekday()
    yday = (now - timedelta(days=1)).isoweekday()
    for s, e in windows:
        if s == e:
            continue
        if s < e:
            if s <= t < e and today in days:
                return True
        else:  # 跨午夜：開始嗰日算
            if t >= s and today in days:
                return True
            if t < e and yday in days:
                return True
    return False


# ── Telegram ─────────────────────────────────────────
def tg(token: str, method: str, timeout: int = 15, **params):
    data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}", data=data)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def send(token: str, chat: str, text: str, kb: list | None = None) -> None:
    params = {"chat_id": chat, "text": text, "disable_web_page_preview": "true"}
    if kb:
        params["reply_markup"] = json.dumps(
            {"keyboard": [[{"text": t} for t in row] for row in kb],
             "resize_keyboard": True, "is_persistent": True}, ensure_ascii=False)
    tg(token, "sendMessage", **params)


# [R-QTG] 使用者 11-20：「bot 用選單，唔駛我打字」→ Telegram 底部按鈕（reply keyboard）。
# 撳掣即係發嗰個字，所以每個掣嘅字都要喺下面對到指令；自訂時段仍然可以打 /時間 HH:MM-HH:MM。
MAIN_KB = [["報價", "狀態"], ["開", "關"], ["時段", "日子"], ["間隔", "變動"]]
BACK = "返回"
SUBMENUS = {
    "時段": ("揀時段（香港時間）：", [
        ("07:00至翌日06:00", "07:00-06:00"),
        ("日市 09:15-16:30", "09:15-12:00,13:00-16:30"),
        ("夜市 17:15-03:00", "17:15-03:00"),
        ("美股 21:30-04:00", "21:30-04:00"),
        ("全日", "00:00-24:00"),
    ]),
    "日子": ("揀日子：", [("星期一至五", "1-5"), ("星期一至六", "1-6"), ("每日", "1-7")]),
    "間隔": ("揀幾耐發一次：", [("每1分鐘", "1"), ("每2分鐘", "2"), ("每3分鐘", "3"), ("每5分鐘", "5"), ("每15分鐘", "15"), ("每30分鐘", "30")]),
    "變動": ("揀幾大變動先發：", [("每次都發", "0"), ("變動10點", "10"), ("變動20點", "20"), ("變動50點", "50")]),
}
SUB_CMD = {"時段": "時間", "日子": "日子", "間隔": "間隔", "變動": "變動"}
BUTTONS = {label: f"/{SUB_CMD[k]} {val}" for k, (_, opts) in SUBMENUS.items() for label, val in opts}
PLAIN = {"開": "/開", "關": "/關", "報價": "/報價", "狀態": "/狀態"}


def sub_kb(key: str) -> list:
    opts = [label for label, _ in SUBMENUS[key][1]]
    return [opts[i:i + 2] for i in range(0, len(opts), 2)] + [[BACK]]


def handle_input(text: str, st: dict) -> tuple[str, list] | None:
    """撳掣／打字 → (回覆, 之後顯示嘅選單)；None = 唔使回覆。"""
    text = (text or "").strip()
    if text in SUBMENUS:
        return SUBMENUS[text][0], sub_kb(text)
    if text == BACK:
        return "返回主選單。", MAIN_KB
    cmd = BUTTONS.get(text) or PLAIN.get(text) or text
    if cmd.split(" ")[0].split("@")[0].lower() in ("/start", "/menu", "/選單"):
        return "報價 bot 選單。只係報價資訊，唔係落單指令。撳下面嘅掣就得。", MAIN_KB
    reply = handle_command(cmd, st)
    return (reply, MAIN_KB) if reply else None


def handle_command(text: str, st: dict) -> str | None:
    """處理一句指令，改 st；返回要回覆嘅字（None = 唔關事）。"""
    text = text.strip()
    if not text.startswith("/"):
        return None
    cmd, _, arg = text.lstrip("/").partition(" ")
    cmd = cmd.split("@")[0].lower()
    arg = arg.strip()
    cfg = st.setdefault("cfg", {})
    try:
        if cmd in ("開", "on"):
            cfg["enabled"] = True
            return "已開。" + describe(settings(st))
        if cmd in ("關", "off", "stop"):
            cfg["enabled"] = False
            return "已關，唔會再發，撳「開」重新開始。"
        if cmd in ("時間", "time"):
            parse_windows(arg)
            cfg["windows"] = arg.replace("，", ",").replace(" ", "")
            return "時段已改。" + describe(settings(st))
        if cmd in ("日子", "days"):
            parse_days(arg)
            cfg["days"] = arg.replace(" ", "")
            return "日子已改。" + describe(settings(st))
        if cmd in ("間隔", "every"):
            n = int(arg)
            if not 1 <= n <= 60:
                raise ValueError(arg)
            cfg["every"] = n
            return f"改咗每 {n} 分鐘發一次。"
        if cmd in ("變動", "move"):
            v = float(arg)
            if v < 0:
                raise ValueError(arg)
            cfg["min_move"] = v
            return "改咗每次都發。" if v == 0 else f"改咗任何一隻變動超過 {v:g} 點先發。"
        if cmd in ("報價", "now", "quote"):
            st["force"] = True
            return None
        if cmd in ("狀態", "status"):
            return describe(settings(st))
        if cmd in ("重設", "reset"):
            st["cfg"] = {}
            return "已返去預設。" + describe(settings(st))
    except (ValueError, TypeError):
        return "格式唔啱。" + HELP
    return HELP


def describe(cfg: dict) -> str:
    on = "開緊" if cfg.get("enabled", True) else "關咗"
    mv = "每次都發" if not cfg["min_move"] else f"變動超過 {cfg['min_move']:g} 點先發"
    return (f"而家{on}。時段 {cfg['windows']}（香港時間），日子 {cfg['days']}，"
            f"每 {cfg['every']} 分鐘，{mv}，報 {cfg['symbols']}。")


def poll_commands(token: str, chat: str, st: dict, wait: int = 0) -> None:
    """讀新訊息（wait>0 = 長輪詢，有訊息即刻返）。"""
    try:
        r = _get_updates(token, int(st.get("offset", 0)), wait)
    except Exception as e:  # noqa: BLE001 網絡錯就下一輪再試
        print(f"getUpdates 失敗：{type(e).__name__}", file=sys.stderr)
        return
    for u in r.get("result", []):
        st["offset"] = u["update_id"] + 1
        m = u.get("message") or {}
        if str((m.get("chat") or {}).get("id")) != str(chat):
            continue  # 唔係你嘅對話：唔理
        out = handle_input(m.get("text") or "", st)
        if out:
            try:
                send(token, chat, out[0], out[1])
            except Exception as e:  # noqa: BLE001
                print(f"回覆失敗：{type(e).__name__}", file=sys.stderr)


def _get_updates(token: str, offset: int, wait: int) -> dict:
    data = urllib.parse.urlencode({"offset": offset, "timeout": wait,
                                   "allowed_updates": '["message"]'}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/getUpdates", data=data)
    with urllib.request.urlopen(req, timeout=wait + 10) as r:
        return json.load(r)


# ── 報價 ─────────────────────────────────────────────
def quote_hsi() -> tuple[float, float] | None:
    try:
        from futu import RET_OK, OpenQuoteContext
    except ImportError:
        return None
    q = OpenQuoteContext(host="127.0.0.1", port=11111)
    try:
        ret, snap = q.get_market_snapshot(["HK.HSImain"])
        if ret != RET_OK or not len(snap):
            return None
        s = snap.iloc[0]
        last, prev = float(s["last_price"]), float(s["prev_close_price"])
        return (last, prev) if last > 0 else None
    finally:
        q.close()


def quote_yahoo(sym: str) -> tuple[float, float] | None:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?interval=1m&range=1d"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=15) as r:
        meta = json.load(r)["chart"]["result"][0]["meta"]
    last = meta.get("regularMarketPrice")
    prev = meta.get("chartPreviousClose") or meta.get("previousClose")
    if not last or not prev:
        return None
    return float(last), float(prev)


def get_quotes(symbols: list[str]) -> dict[str, tuple[float, float]]:
    out = {}
    for s in symbols:
        try:
            q = quote_hsi() if s == "HSI" else quote_yahoo(YAHOO[s]) if s in YAHOO else None
        except Exception as e:  # noqa: BLE001 一隻攞唔到唔好連累其他
            print(f"{s} 報價失敗：{type(e).__name__}", file=sys.stderr)
            q = None
        if q:
            out[s] = q
    return out


def fmt_num(x: float) -> str:
    return f"{round(x):,}"


def sentence(symbols: list[str], qs: dict[str, tuple[float, float]]) -> str:
    """'恒指期貨 23,412，升 35。標普期貨 7,401，跌 12。…'
    使用者 11-20：唔要「美期延遲約十分鐘」嗰句（佢知 ES／NQ 係 Yahoo 延遲，見 QUOTE_TG.md）。"""
    parts = []
    for s in symbols:
        name = NAMES.get(s, s)
        if s not in qs:
            parts.append(f"{name}暫時冇報價。")
            continue
        last, prev = qs[s]
        d = round(last - prev)
        chg = "平" if d == 0 else f"升 {d:,}" if d > 0 else f"跌 {-d:,}"
        parts.append(f"{name} {fmt_num(last)}，{chg}。")
    return "".join(parts)


def moved_enough(qs: dict, last_sent: dict, min_move: float) -> bool:
    if min_move <= 0 or not last_sent:
        return True
    return any(abs(v[0] - float(last_sent.get(k, 0))) >= min_move for k, v in qs.items())


# ── 主程式 ───────────────────────────────────────────
def maybe_quote(token: str, chat: str, st: dict, now: datetime, check_due: bool) -> None:
    cfg = settings(st)
    force = st.pop("force", False)
    due = (check_due and cfg.get("enabled", True)
           and in_window(now, parse_windows(cfg["windows"]), parse_days(cfg["days"]))
           and (now.hour * 60 + now.minute) % cfg["every"] == 0)
    if not (force or due):
        return
    symbols = [s.strip().upper() for s in cfg["symbols"].split(",") if s.strip()]
    qs = get_quotes(symbols)
    text = None
    if qs and (force or moved_enough(qs, st.get("last_sent", {}), cfg["min_move"])):
        text = sentence(symbols, qs)
        if not st.get("intro_sent"):
            text = "報價 bot 開始。只係報價資訊，唔係落單指令。\n" + text
    elif force and not qs:  # 撳「報價」但一隻都攞唔到：講返聲，唔好靜雞雞
        text = "暫時攞唔到報價，等陣再試。"
    if not text:
        return
    try:
        send(token, chat, text)
        if qs:
            st["intro_sent"] = True
            st["last_sent"] = {k: v[0] for k, v in qs.items()}
    except Exception as e:  # noqa: BLE001
        print(f"發送失敗：{type(e).__name__}", file=sys.stderr)


def main(now: datetime | None = None, linger: float | None = None) -> int:
    """每分鐘由 timer 叫一次：先處理訊息、到鐘就發報價，然後長輪詢聽按鈕（linger 秒），
    令撳掣即刻有反應，唔使等下一分鐘。"""
    token = os.environ.get("QUOTE_TG_BOT_TOKEN", "").strip()
    chat = os.environ.get("QUOTE_TG_CHAT_ID", "").strip()
    if not token or not chat:
        print("未設定 QUOTE_TG_BOT_TOKEN／QUOTE_TG_CHAT_ID（~/zhuge/env），唔做嘢。")
        return 0
    if linger is None:
        linger = float(os.environ.get("QUOTE_TG_LINGER", "48"))
    t0 = time.monotonic()
    now = now or datetime.now(HKT)
    st = load_state()
    if not st.get("menu_sent"):  # 第一次有選單：主動發出嚟，唔使使用者打 /start
        try:
            send(token, chat, "報價 bot 而家有選單：撳下面嘅掣就得，唔使打字。只係報價資訊，唔係落單指令。", MAIN_KB)
            st["menu_sent"] = True
        except Exception as e:  # noqa: BLE001
            print(f"選單發送失敗：{type(e).__name__}", file=sys.stderr)
    poll_commands(token, chat, st)
    maybe_quote(token, chat, st, now, check_due=True)
    save_state(st)
    while (left := linger - (time.monotonic() - t0)) > 3:
        poll_commands(token, chat, st, wait=int(min(25, left - 2)))
        maybe_quote(token, chat, st, now, check_due=False)  # 只處理「報價」掣
        save_state(st)
    return 0


if __name__ == "__main__":
    sys.exit(main())
