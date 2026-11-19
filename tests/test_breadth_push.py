"""[R386] 分析專欄寬度警報：breadth_push（要權杖、按日去重存 GCS ops/longfei/analyst/breadth/mmtw/）。"""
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
import json
OK = FAIL = 0
OK = FAIL = 0
def check(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print(f"  ✅ {name}")
    else: FAIL += 1; print(f"  ❌ {name} {extra}")
client = main.app.test_client()

def post(body):
    r = client.post("/", data=json.dumps(body), content_type="application/json")
    return r.status_code, r.get_json()

H = "ops/longfei/analyst/breadth/mmtw/history.json"
L = "ops/longfei/analyst/breadth/mmtw/latest.json"
pkt = {"action": "breadth_push", "token": "tok", "time": "2026-11-17T14:30:00Z",
       "mmtw": 39.01, "s5tw": "45.2", "spx": 7336.64, "rsp": 218.93}
print("=== 權杖 ===")
code, _ = post({**pkt, "token": "wrong"})
check("錯權杖 403", code == 403, code)
check("錯權杖唔寫檔", H not in FAKE)
print("=== 存檔 ===")
code, body = post(pkt)
check("200 stored", code == 200 and body["status"] == "stored", (code, body))
hist = json.loads(FAKE[H][0])
check("一行", len(hist) == 1 and hist[0]["date"] == "2026-11-17" and hist[0]["mmtw"] == 39.01, hist)
check("字串數字轉 float", hist[0]["s5tw"] == 45.2, hist)
check("權杖唔入檔", "tok" not in FAKE[H][0] and "tok" not in FAKE[L][0])
check("latest", json.loads(FAKE[L][0])["mmtw"] == 39.01)
print("=== 去重同排序 ===")
post({**pkt, "mmtw": 41.5})
post({**pkt, "time": "2026-11-16T14:30:00Z", "mmtw": 39.0})
hist = json.loads(FAKE[H][0])
check("同日覆蓋、按日排", [r["date"] for r in hist] == ["2026-11-16", "2026-11-17"] and hist[1]["mmtw"] == 41.5, hist)
check("date 欄優先", post({**pkt, "date": "2026-11-18", "time": "x"})[0] == 200)
print("=== 拒收 ===")
check("冇 mmtw 422", post({k: v for k, v in pkt.items() if k != "mmtw"})[0] == 422)
check("NaN 422", post({**pkt, "mmtw": "NaN"})[0] == 422)
check("超 100 422", post({**pkt, "mmtw": 120})[0] == 422)
check("壞日期 422", post({**pkt, "time": "{{time}}"})[0] == 422)
print(f"\n{OK} 過 / {FAIL} 失敗")
sys.exit(1 if FAIL else 0)
