"""[R84] `gunicorn main:app` 這條路也要能跑（buildpack 沒拿到 entry point 時的退路）。"""
import json, os, sys, types

os.environ.setdefault("WEBHOOK_SECRET_TOKEN", "tok")
sys.path.insert(0, "/home/user/20260918")

import functions_framework                      # noqa: E402  真的載入，別被假模組蓋掉
import google, google.cloud                      # noqa: E402
FAKE = {}
class _Blob:
    def __init__(self, name): self.name = name; self.generation = FAKE.get(name, (None, 0))[1]
    def exists(self): return self.name in FAKE
    def download_as_text(self, *a, **k):
        if self.name not in FAKE: raise KeyError(self.name)
        return FAKE[self.name][0]
    def download_as_bytes(self, *a, **k): return self.download_as_text().encode("utf-8")
    def upload_from_string(self, data, *a, **k):
        gen = FAKE.get(self.name, (None, 0))[1] + 1
        FAKE[self.name] = (data, gen); self.generation = gen
    def reload(self): self.generation = FAKE.get(self.name, (None, 0))[1]
class _Bucket:
    def blob(self, name): return _Blob(name)
    def get_blob(self, name): return _Blob(name) if name in FAKE else None
class _Client:
    def __init__(self, *a, **k): pass
    def bucket(self, name): return _Bucket()
storage_mod = types.ModuleType("google.cloud.storage"); storage_mod.Client = _Client
sys.modules["google.cloud.storage"] = storage_mod; google.cloud.storage = storage_mod
genai = types.ModuleType("google.genai"); genai.Client = lambda *a, **k: None
genai.types = types.SimpleNamespace(); sys.modules["google.genai"] = genai
exc_mod = types.ModuleType("google.api_core.exceptions")
class _PC(Exception): pass
exc_mod.PreconditionFailed = _PC; exc_mod.NotFound = KeyError
api_core = types.ModuleType("google.api_core"); api_core.exceptions = exc_mod
sys.modules["google.api_core"] = api_core; sys.modules["google.api_core.exceptions"] = exc_mod

import main


OK = FAIL = 0
def check(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print(f"  ✅ {name}")
    else: FAIL += 1; print(f"  ❌ {name} {extra}")

print("\n=== R84：main:app 這個 WSGI 入口 ===")

# gunicorn 只認這兩件事：模組裡有 app，而且它可以被 WSGI 呼叫。
check("main 模組有 app", hasattr(main, "app"))
check("app 可被 WSGI 呼叫", callable(main.app))
check("app 是 Flask 實例", main.app.__class__.__name__ == "Flask")

client = main.app.test_client()

# 1) GET / ——首頁。走 functions-framework 時是同一個函式，所以回應必須一致。
r = client.get("/")
direct_html = None
from flask import request as flask_request
with main.app.test_request_context("/", method="GET"):
    d = main.receive_tradingview_signal(flask_request)
    d = d[0] if isinstance(d, tuple) else d
    direct_html = d if isinstance(d, str) else d.get_data(as_text=True)
check("GET / 不是 404/500", r.status_code < 400, r.status_code)
check("GET / 和直接呼叫同一份內容", r.get_data(as_text=True) == direct_html)

# 2) OPTIONS —— CORS preflight 要照樣被接走，不能被 Flask 自動處理掉。
r = client.open("/", method="OPTIONS")
check("OPTIONS 有 CORS 標頭", "Access-Control-Allow-Origin" in r.headers, dict(r.headers))

# 3) POST —— 錯誤權杖要拿到 403，代表封包真的進了原本那條路，不是被 Flask 擋在外面。
r = client.post("/", json={"action": "update_levels", "token": "wrong-token"})
check("POST 壞權杖 → 403", r.status_code == 403, r.status_code)

# 4) 子路徑也要落到同一個函式（EA / TradingView 的 URL 可能帶路徑）。
r = client.post("/anything/deep", json={"action": "update_levels", "token": "wrong-token"})
check("子路徑 → 同樣 403（不是 404）", r.status_code == 403, r.status_code)

# 5) 正確權杖的 update_levels 要 200，確認不是每條都被擋。
r = client.post("/", json={"action": "update_levels", "token": os.environ["WEBHOOK_SECRET_TOKEN"]})
check("POST 正確權杖 → 200", r.status_code == 200, r.status_code)

# 5b) [R253] 舊 MT5 心跳（帶 equity）唔再信任，冇權杖 → 403；舊 XAUUSD 頁面 → 410 指去天覆陣
r = client.post("/", json={"equity": 1000, "action": "check_gate"})
check("R253：MT5 心跳冇權杖 → 403", r.status_code == 403, r.status_code)
for v in main.XAU_REMOVED_VIEWS:
    r = client.get(f"/?view={v}")
    check(f"R253：?view={v} → 410", r.status_code == 410 and "zhuge-xau" in r.get_data(as_text=True), r.status_code)

# 6) functions-framework 的註冊沒有被破壞（正常那條路仍然是主路）。
from functions_framework import _function_registry as _reg
reg = getattr(_reg, "REGISTRY_MAP", {})
check("receive_tradingview_signal 仍註冊為 http", reg.get("receive_tradingview_signal") == "http", reg)

# [R284] 📏 人手交易守則頁
r = client.get("/?view=rules")
html = r.get_data(as_text=True)
check("[R284] 人手交易守則頁 200", r.status_code == 200, r.status_code)
check("[R284] 守則頁有「蝕緊嘅方向唔好加注」同警報標記", "蝕緊嘅方向唔好加注" in html and "⏰ 會出警報" in html)
check("[R284] 導覽列有守則頁", "view=rules" in client.get("/?view=longfei").get_data(as_text=True))


# [R374] 🗂️ 富途數據 VM 研究數據上載：只准 futu/research/ 底下文字檔
T = os.environ["WEBHOOK_SECRET_TOKEN"]
r = client.post("/", json={"action": "futu_research_upload", "token": "wrong", "name": "a.csv", "content": "x"})
check("[R374] 壞權杖 → 403", r.status_code == 403, r.status_code)
r = client.post("/", json={"action": "futu_research_upload", "token": T, "name": "southbound/daily.csv", "content": "d,v\n1,2\n"})
check("[R374] 正常上載 → 200 存 futu/research/southbound/daily.csv",
      r.status_code == 200 and FAKE.get("futu/research/southbound/daily.csv", ("",))[0] == "d,v\n1,2\n", r.get_data(as_text=True))
r = client.post("/", json={"action": "futu_research_upload", "token": T, "name": "k1m/2800.csv", "part": 3, "content": "x"})
check("[R374] 分段 → .part003", r.status_code == 200 and "futu/research/k1m/2800.csv.part003" in FAKE, r.get_data(as_text=True))
for bad in ("../risk/latest.json", "a/../../x.csv", "x.exe", "", "/etc/passwd", "a b.csv"):
    r = client.post("/", json={"action": "futu_research_upload", "token": T, "name": bad, "content": "x"})
    check(f"[R374] 拒絕名 {bad!r} → 422", r.status_code == 422, r.status_code)
r = client.post("/", json={"action": "futu_research_upload", "token": T, "name": "futu/risk/latest.json", "content": "x"})
check("[R374] 名帶 futu/risk/ 都只會落 futu/research/ 底下", r.status_code == 200 and r.get_json()["object"] == "futu/research/futu/risk/latest.json", r.get_data(as_text=True))
check("[R374] futu/risk/ 冇被寫", not any(k.startswith("futu/risk/") for k in FAKE))
r = client.post("/", json={"action": "futu_research_upload", "token": T, "name": "a.csv", "content": ""})
check("[R374] 冇內容 → 422", r.status_code == 422, r.status_code)
r = client.post("/", json={"action": "futu_research_upload", "token": T, "name": "a.csv", "part": 1000, "content": "x"})
check("[R374] part 超範圍 → 422", r.status_code == 422, r.status_code)

print(f"\n通過 {OK} / 失敗 {FAIL}")
sys.exit(1 if FAIL else 0)
