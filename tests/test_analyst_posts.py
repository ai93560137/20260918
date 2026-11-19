"""[R389] 每日九篇 ?view=posts（清單、開 PDF、檔名檢查）＋分析頁計分卡喺最底。"""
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
    @property
    def size(self): return len(FAKE[self.name][0]) if self.name in FAKE else None
class _Bucket:
    def blob(self, name): return _Blob(name)
    def get_blob(self, name): return _Blob(name) if name in FAKE else None
    def list_blobs(self, prefix=''): return [_Blob(n) for n in sorted(FAKE) if n.startswith(prefix)]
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

P = "ops/longfei/analyst/posts/"
FAKE[P + "index.json"] = (json.dumps([
    {"file": "2026-11-19_HSI_premarket.pdf", "date": "2026-11-19", "market": "HSI", "kind": "premarket", "title": "恒指盤前", "posted_hkt": "2026-11-19 08:50"},
    {"file": "2026-11-18_ES_close.pdf", "date": "2026-11-18", "market": "ES", "kind": "close", "title": "ES 盤後", "posted_hkt": "2026-11-19 06:55"},
    {"file": "../evil.pdf", "date": "2026-11-18", "market": "ES", "kind": "close"}]), 1)
FAKE[P + "2026-11-18_ES_close.pdf"] = ("%PDF-1.4 fake", 1)
print("=== 清單 ===")
r = client.get("/?view=posts")
h = r.get_data(as_text=True)
check("200", r.status_code == 200, r.status_code)
check("有兩日", "2026-11-19" in h and "2026-11-18" in h)
check("有連結", "?view=post&f=2026-11-18_ES_close.pdf" in h)
check("壞檔名唔列", "evil" not in h)
check("冇 AI 字眼", "ai_post" not in h)
r = client.get("/?view=posts&format=json")
check("json", r.get_json()["status"] == "ok" and len(r.get_json()["posts"]) == 2)
print("=== 開 PDF ===")
r = client.get("/?view=post&f=2026-11-18_ES_close.pdf")
check("PDF 200", r.status_code == 200 and r.mimetype == "application/pdf")
check("壞檔名 400", client.get("/?view=post&f=../x.pdf").status_code == 400)
check("搵唔到 404", client.get("/?view=post&f=2026-11-17_NQ_close.pdf").status_code == 404)
print("=== 分析頁 計分卡喺最底 ===")
FAKE["ops/longfei/analyst/daily/2026-11-19.json"] = (json.dumps({"date": "2026-11-19", "title": "T", "markdown": "正文ABC", "calls": []}), 1)
FAKE["ops/longfei/analyst/scorecard.json"] = (json.dumps({"calls": []}), 1)
h = client.get("/?view=analyst").get_data(as_text=True)
check("分析頁 200", "正文ABC" in h, h[:200])
check("計分卡喺正文之後", h.find("學得點：計分卡") > h.find("正文ABC") > 0, (h.find("學得點：計分卡"), h.find("正文ABC")))
check("有九篇連結", "?view=posts" in h)
print(f"\n{OK} 過 / {FAIL} 失敗")
sys.exit(1 if FAIL else 0)
