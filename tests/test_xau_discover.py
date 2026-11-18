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


def disc(account="12345", symbol="XAUUSD"):
    return client.post("/", data=json.dumps({"token": "tok", "action": "discover", "account": account, "symbol": symbol})).get_json()


class Discover(unittest.TestCase):
    def setUp(self):
        reset(); ea_registry._LAST_WRITE.clear(); ea_registry._LAST_WARN.clear()

    def test_trend_books_for_own_account(self):
        r = disc()
        self.assertEqual(r["status"], "ok")
        self.assertEqual(set(r["magics"].split(",")), {str(config.TREND_MAGIC), "944"})

    def test_other_account_and_symbol(self):
        self.assertEqual(disc(account="99999")["magics"], "")
        self.assertEqual(disc(symbol="XAGUSD")["magics"], "")
        self.assertEqual(client.post("/", data=json.dumps({"token": "bad", "action": "discover", "account": "12345", "symbol": "XAUUSD"})).status_code, 403)

    def test_seen_magic_added_and_expires(self):
        hb(931, symbol="XAUUSD")                                 # 舊圖（例如 931 資料源）送過心跳
        self.assertIn("931", disc()["magics"].split(","))
        self.assertNotIn("931", disc(account="99999")["magics"].split(","))
        NOW[0] += 8 * 86400
        self.assertNotIn("931", disc()["magics"].split(","))

    def test_unclaimed_warns_throttled(self):
        logs = []
        self.assertEqual(ea_registry.unclaimed_warn({"unclaimed": "944,948", "symbol": "XAUUSD"}, lambda m, **k: logs.append((m, k)), 1000.0), ["944", "948"])
        self.assertEqual(ea_registry.unclaimed_warn({"unclaimed": "944"}, lambda m, **k: logs.append(m), 1500.0), [])
        self.assertEqual(ea_registry.unclaimed_warn({"unclaimed": "944"}, lambda m, **k: logs.append(m), 1000.0 + 1801), ["944"])
        self.assertEqual(logs[0][1].get("severity"), "WARNING")


if __name__ == "__main__":
    unittest.main()
