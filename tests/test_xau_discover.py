"""[EA v0.44] 服務 discover：趨勢簿按 XAU_TREND_ACCOUNT、舊圖按最近心跳（ea_seen）；unclaimed 記 WARNING；唔啱商品／戶口回空。GCS 用假 bucket。"""
import json, os, sys, types, unittest

os.environ.update(XAU_SERVER_TZ_RULE="off", WEBHOOK_SECRET_TOKEN="tok", XAU_EXECUTE="0", XAU_SYMBOL="XAUUSD",
                  ANTHROPIC_API_KEY="x", XAU_REVERSE_LIVE="0", XAU_TREND_LIVE="1", XAU_TREND_ADOPT="", XAU_ACCOUNT="12345", XAU_TREND_BOOKS="944:h4macd")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "xau"))
try:
    import anthropic                             # noqa: F401
except ImportError:
    _an = types.ModuleType("anthropic")
    class _E(Exception):
        pass
    _an.Anthropic = lambda *a, **k: None; _an.BadRequestError = _E; sys.modules["anthropic"] = _an
import google, google.cloud                      # noqa: E402
FAKE = {}
class _Blob:
    def __init__(self, name): self.name = name; self.generation = FAKE.get(name, (None, 0))[1]
    def download_as_bytes(self, *a, **k):
        if self.name not in FAKE: raise KeyError(self.name)
        return FAKE[self.name][0].encode("utf-8")
    def upload_from_string(self, data, *a, **k):
        gen = FAKE.get(self.name, (None, 0))[1] + 1
        FAKE[self.name] = (data, gen); self.generation = gen
class _Bucket:
    def blob(self, name): return _Blob(name)
    def get_blob(self, name): return _Blob(name) if name in FAKE else None
class _Client:
    def __init__(self, *a, **k): pass
    def bucket(self, name): return _Bucket()
if "google.cloud.storage" not in sys.modules or not hasattr(sys.modules["google.cloud.storage"], "Client"):
    pass
storage_mod = types.ModuleType("google.cloud.storage"); storage_mod.Client = _Client
sys.modules["google.cloud.storage"] = storage_mod; google.cloud.storage = storage_mod
exc_mod = types.ModuleType("google.api_core.exceptions")
class _PC(Exception): pass
exc_mod.PreconditionFailed = _PC; exc_mod.NotFound = KeyError
api_core = types.ModuleType("google.api_core"); api_core.exceptions = exc_mod
sys.modules["google.api_core"] = api_core; sys.modules["google.api_core.exceptions"] = exc_mod

_XAU = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "xau"))
for _k in [k for k, v in list(sys.modules.items()) if os.path.realpath(getattr(v, "__file__", None) or "/").startswith(_XAU + os.sep)]:
    del sys.modules[_k]                          # [11-10 事故] 同其他測試一齊跑時，舊 storage 綁咗真 GCS → 寫咗真 bucket；一律重新匯入
import main as xau, config, trend_live as TL, storage   # noqa: E402
assert storage.storage is storage_mod and isinstance(storage._bucket(), _Bucket), "測試必須用假 GCS"   # [11-10 事故] 防寫真 bucket

NOW = [20764 * 86400 + 3600.0]           # 2026-11-09 01:00 UTC
xau.now_ts = lambda: NOW[0]
client = xau.app.test_client()


def hb(magic, positions=None, **extra):
    body = {"token": "tok", "action": "heartbeat", "magic": magic, "account": "12345", "equity": 30000, "daily_pnl": 0,
            "positions": positions or [], "trade_allowed": {"account": True, "ea": True, "terminal": True},
            "m1_ohlc": {"close": 3950.0}, **extra}
    return client.post("/", data=json.dumps(body)).get_json()


def reset():
    FAKE.clear()
    storage.write_json(xau.CONTROL_FILE if hasattr(xau, "CONTROL_FILE") else config.PREFIX + "control.json", {"mode": "RUN"})



import ea_registry  # noqa: E402


def disc(account="12345", symbol="XAUUSD", **extra):
    return client.post("/", data=json.dumps({"token": "tok", "action": "discover", "account": account, "symbol": symbol, **extra})).get_json()


class Discover(unittest.TestCase):
    def setUp(self):
        reset(); ea_registry._LAST_WRITE.clear(); ea_registry._LAST_WARN.clear(); ea_registry._LAST_LIVE.clear()

    def test_trend_books_for_own_account(self):
        r = disc()
        self.assertEqual(r["status"], "ok")
        self.assertEqual(set(r["magics"].split(",")), {str(config.TREND_MAGIC), "944"})
        self.assertEqual(set(r["live"].split(",")), {str(config.TREND_MAGIC), "944"})     # 真倉趨勢簿＝live
        self.assertEqual(r["feed"], "")

    def test_other_account_and_symbol(self):
        self.assertEqual(disc(account="99999")["magics"], "")
        self.assertEqual(disc(symbol="XAGUSD")["magics"], "")
        self.assertEqual(client.post("/", data=json.dumps({"token": "bad", "action": "discover", "account": "12345", "symbol": "XAUUSD"})).status_code, 403)

    def test_seen_magic_added_and_expires(self):
        hb(931, symbol="XAUUSD")                                 # 舊圖（例如 931 資料源）送過心跳
        self.assertIn("931", disc()["magics"].split(","))
        self.assertIn("931", disc()["feed"].split(","))                 # 冇落單權（XAU_EXECUTE=0、唔係趨勢簿）→ feed
        self.assertNotIn("931", disc()["live"].split(","))
        self.assertNotIn("931", disc(account="99999")["magics"].split(","))
        NOW[0] += 8 * 86400
        self.assertNotIn("931", disc()["magics"].split(","))

    def test_unclaimed_warns_throttled(self):
        logs = []
        self.assertEqual(ea_registry.unclaimed_warn({"unclaimed": "944,948", "symbol": "XAUUSD"}, lambda m, **k: logs.append((m, k)), 1000.0), ["944", "948"])
        self.assertEqual(ea_registry.unclaimed_warn({"unclaimed": "944"}, lambda m, **k: logs.append(m), 1500.0), [])
        self.assertEqual(ea_registry.unclaimed_warn({"unclaimed": "944"}, lambda m, **k: logs.append(m), 1000.0 + 1801), ["944"])
        self.assertEqual(logs[0][1].get("severity"), "WARNING")

    def test_storage_error_returns_503(self):
        """總指揮 #1081 🟡6：讀唔到 ea_seen.json 唔可以回少咗 feed 嘅清單 → 503，EA 沿用呢個服務上次成功清單。"""
        old = storage.read_json
        def boom(*a, **k):
            raise RuntimeError("gcs down")
        storage.read_json = boom
        try:
            r = client.post("/", data=json.dumps({"token": "tok", "action": "discover", "account": "12345", "symbol": "XAUUSD"}))
        finally:
            storage.read_json = old
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.get_json()["status"], "error")

    def test_live_unclaimed_telegram_immediately(self):
        """總指揮 #1081 🔴2：live 冇圖負責 → 第一次 discover 即刻 WARNING＋Telegram；feed 30 分鐘節流、唔發 Telegram；唔係本服務嘅 magic 唔報。"""
        sent, logs = [], []
        old_tg, old_log = xau.notify.tg_send, xau.log_event
        xau.notify.tg_send = sent.append
        xau.log_event = lambda m, **k: logs.append((m, k))
        try:
            hb(931, symbol="XAUUSD")
            disc(unclaimed_live="944,942", unclaimed_feed="931")      # 942 唔係本服務（另一個黃金服務）→ 唔報
            self.assertEqual(len(sent), 1)
            self.assertIn("真倉簿 944 冇圖負責，請加開一張 XAUUSD 圖", sent[0])
            self.assertNotIn("942", sent[0])
            feed_logs = [m for m, k in logs if "資料源簿 931" in m]
            self.assertEqual(len(feed_logs), 1)
            NOW[0] += 60
            disc(unclaimed_live="944", unclaimed_feed="931")          # 一分鐘後：唔重複（10 分鐘再提）
            self.assertEqual(len(sent), 1)
            NOW[0] += 601
            disc(unclaimed_live="944", unclaimed_feed="931")
            self.assertEqual(len(sent), 2)
            self.assertEqual(len([m for m, k in logs if "資料源簿 931" in m]), 1)   # feed 未夠 30 分鐘
            self.assertTrue(all(k.get("severity") == "WARNING" for m, k in logs if "冇圖負責" in m))
        finally:
            xau.notify.tg_send, xau.log_event = old_tg, old_log


if __name__ == "__main__":
    unittest.main()
