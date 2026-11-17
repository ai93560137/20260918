"""[R172] 每日成交紀錄：futu_deals_build（當日逐筆、彙總、FIFO 平倉）、handle_futu_pnl 寫 futu/deals/<日期>.json、
auto_risk.pnl_slot 匯出時段。"""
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

import main                                      # noqa: E402
from datetime import date, datetime, timedelta   # noqa: E402

OK = FAIL = 0
def check(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print(f"  ✅ {name}")
    else: FAIL += 1; print(f"  ❌ {name} {extra}")


def utc(hkt):      # [R256] 期貨戶口成交時間本身係香港時間（FUTU_DEAL_TZ_HOURS 預設 0）
    return (datetime.strptime(hkt, "%Y-%m-%d %H:%M:%S") - timedelta(hours=main.FUTU_DEAL_TZ_HOURS)).strftime("%Y-%m-%d %H:%M:%S")


def deal(hkt, code, side, qty, px, oid="o"):
    return {"time": utc(hkt), "code": code, "side": side, "qty": qty, "price": px, "order_id": oid}


print("\n=== futu_deals_build：FIFO 平倉（雲垂 self-test 同款）===")
D = date(2026, 10, 13)
doc = {"since": "2026-09-01", "fetched_hkt": "2026-10-13 16:36", "deals": [
    deal("2026-10-09 19:49:00", "HK.MHI2610", "SELL", 1, 24200.0, "a"),   # 開空
    deal("2026-10-13 12:00:00", "HK.MHI2610", "BUY", 1, 24168.0, "b"),    # 平空 +32 點
    deal("2026-10-13 15:07:00", "HK.MHI2610", "SELL", 1, 24305.0, "c"),   # 再開空
]}
r = main.futu_deals_build(doc, D)
check("date", r["date"] == "2026-10-13")
check("當日成交 2 筆、時間已換香港", [d["time_hkt"] for d in r["deals"]] == ["2026-10-13 12:00:00", "2026-10-13 15:07:00"], r["deals"])
check("買／賣標示", [d["side"] for d in r["deals"]] == ["買", "賣"])
check("只有一筆平倉", len(r["closed"]) == 1, r["closed"])
c = r["closed"][0]
check("平空 24,200→24,168 = +32 點", c["side"] == "平空" and c["open_price"] == 24200.0 and c["close_price"] == 24168.0 and c["realized_pts"] == 32)
check("MHI ×10 = +320 HKD", c["realized_ccy"] == 320 and c["ccy"] == "HKD", c)
check("彙總淨手數 0", r["summary"][0]["net_qty"] == 0 and r["summary"][0]["buy_avg"] == 24168.0 and r["summary"][0]["sell_avg"] == 24305.0, r["summary"])
check("前一日冇平倉", main.futu_deals_build(doc, date(2026, 10, 9))["closed"] == [])
check("前一日只有開倉一筆", len(main.futu_deals_build(doc, date(2026, 10, 9))["deals"]) == 1)

print("\n=== 多頭部分平倉、HSI ×50、美期權 USD ===")
doc2 = {"deals": [
    deal("2026-10-13 10:00:00", "HK.MHI2610", "BUY", 3, 100.0, "a"),
    deal("2026-10-13 11:00:00", "HK.MHI2610", "SELL", 2, 110.0, "b"),
    deal("2026-10-12 15:09:57", "HK.HSI2610", "BUY", 1, 24254.0, "c"),
    deal("2026-10-13 09:30:00", "HK.HSI2610", "SELL", 2, 24300.0, "d"),    # 平多 1（+46 點）＋ 開空 1
    deal("2026-10-13 21:40:00", "US.EX32610C7830x0", "SELL", 1, 88.75, "e"),
    deal("2026-10-13 22:10:00", "US.EX32610C7830x0", "BUY", 1, 60.25, "f"),   # 平空 +28.5 點 ×5 USD
]}
r2 = main.futu_deals_build(doc2, D)
cl = {(c["code"], c["side"]): c for c in r2["closed"]}
check("MHI 平多 2 手 +10 點 = +200 HKD", cl[("HK.MHI2610", "平多")]["qty"] == 2 and cl[("HK.MHI2610", "平多")]["realized_ccy"] == 200)
check("HSI 平多 1 手 +46 點 = +2,300 HKD", cl[("HK.HSI2610", "平多")]["qty"] == 1 and cl[("HK.HSI2610", "平多")]["realized_ccy"] == 2300)
check("HSI 剩 1 手新開空（彙總淨 −2）", [x for x in r2["summary"] if x["code"] == "HK.HSI2610"][0]["net_qty"] == -2)
check("MES 週權平空 +28.5 點 = +142.5 USD", cl[("US.EX32610C7830x0", "平空")]["realized_ccy"] == 142.5 and cl[("US.EX32610C7830x0", "平空")]["ccy"] == "USD")
check("壞資料被略過", main.futu_deals_build({"deals": [{"time": "x", "code": "HK.MHI2610"}, {"time": utc("2026-10-13 10:00:00"), "code": "HK.MHI2610", "side": "BUY", "qty": 0, "price": 1}]}, D)["deals"] == [])

print("\n=== handle_futu_pnl 寫 futu/deals/<今日>.json 同前一日 ===")
client = main.app.test_client()
today = datetime.now(main.HK_TZ).date()
body = {"action": "futu_pnl", "token": "tok", "since": "2026-09-01", "fetched_hkt": "now",
        "deals": [deal(f"{today - timedelta(days=1)} 19:49:00", "HK.MHI2610", "SELL", 1, 24200.0, "a"),
                  deal(f"{today} 12:00:00", "HK.MHI2610", "BUY", 1, 24168.0, "b")]}
res = client.post("/", data=json.dumps(body), content_type="application/json")
js = res.get_json()
check("futu_pnl 回 stored", res.status_code == 200 and js.get("status") == "stored", js)
check("回傳寫咗兩個日期", js.get("daily") == [today.isoformat(), (today - timedelta(days=1)).isoformat()], js)
check("futu/pnl/latest.json 照舊", main.FUTU_PNL_FILE in FAKE)
f_today = f"futu/deals/{today.isoformat()}.json"
check("今日檔存在", f_today in FAKE)
dd = json.loads(FAKE[f_today][0])
check("今日檔有平倉 +320 HKD", dd["closed"] and dd["closed"][0]["realized_ccy"] == 320, dd.get("closed"))
dy = json.loads(FAKE[f"futu/deals/{(today - timedelta(days=1)).isoformat()}.json"][0])
check("前一日檔只有開倉", len(dy["deals"]) == 1 and dy["closed"] == [])
check("冇成交照舊 422", client.post("/", data=json.dumps({"action": "futu_pnl", "token": "tok", "deals": []}),
                                 content_type="application/json").status_code == 422)

print("\n=== auto_risk.pnl_slot 匯出時段 ===")
sys.path.insert(0, "/home/user/20260918/gcp_ib")
import auto_risk                                 # noqa: E402
t = lambda h, m: datetime(2026, 10, 13, h, m, tzinfo=auto_risk.HKT)
check("03:04 未到任何時段", auto_risk.pnl_slot(t(3, 4)) is None)
check("03:05 → 03:05", auto_risk.pnl_slot(t(3, 5)) == "2026-10-13|03:05")
check("05:29 仍係 03:05", auto_risk.pnl_slot(t(5, 29)) == "2026-10-13|03:05")
check("05:30 → 05:30", auto_risk.pnl_slot(t(5, 30)) == "2026-10-13|05:30")
check("06:39 仍係 05:30", auto_risk.pnl_slot(t(6, 39)) == "2026-10-13|05:30")
check("[R374] 06:40 → 06:40（美期收市後、開市前）", auto_risk.pnl_slot(t(6, 40)) == "2026-10-13|06:40")
check("16:34 仍係 06:40", auto_risk.pnl_slot(t(16, 34)) == "2026-10-13|06:40")
check("16:35 → 16:35", auto_risk.pnl_slot(t(16, 35)) == "2026-10-13|16:35")
check("23:59 仍係 16:35", auto_risk.pnl_slot(t(23, 59)) == "2026-10-13|16:35")
check("SCRIPT_VERSION R381（R213 碎股規則之後 R260／R261／R266／R372／R373／R374／R377／R381 bump）", auto_risk.SCRIPT_VERSION == "R381" and callable(auto_risk.fetch_cme))

print("\n=== [R175] 保證金警報附補倉建議 ===")
W, C, F, CL = main.FUTU_MARGIN_WARN, main.FUTU_MARGIN_CRIT, main.FUTU_MARGIN_FLATTEN, main.FUTU_MARGIN_CLEAR
main.FUTU_MARGIN_WARN, main.FUTU_MARGIN_CRIT, main.FUTU_MARGIN_FLATTEN, main.FUTU_MARGIN_CLEAR = 150000, 100000, 60000, 180000
check("緩衝 140k warn → 入金 4 萬", "入金 HK$40,000" in main.futu_topup_line(140000, "warn"))
check("緩衝 95k critical → 30 分鐘內 9 萬代替減半", "30 分鐘內入金 HK$90,000" in main.futu_topup_line(95000, "critical"))
check("緩衝 55k → 唔接受補倉代替全平", "唔接受補倉代替全平" in main.futu_topup_line(55000, "critical"))
check("緩衝 160k → 冇補倉建議", main.futu_topup_line(160000, "warn") is None)
txt = main.futu_margin_text("start", "warn", "now", {"cushion": 140000})
check("警報文字有補倉一行", "💰 補倉" in txt and "唔會落單" in txt, txt)
check("解除訊息冇補倉", "💰" not in main.futu_margin_text("clear", None, "now", {"cushion": 190000}))
main.FUTU_MARGIN_WARN, main.FUTU_MARGIN_CRIT, main.FUTU_MARGIN_FLATTEN, main.FUTU_MARGIN_CLEAR = W, C, F, CL

print("\n=== [R257] 配對：MHI 即月 → 龍飛陣，非即月 → 雲垂陣（各 1 手，超出歸人手）===")
from datetime import date as _d
a = main.futu_team_assign([{"code": "HK.MHI2611", "qty": -10}, {"code": "HK.MHI2610", "qty": -1}], today=_d(2026, 10, 13))
check("10-13 MHI2611 −10 → 雲垂 1 手＋人手 9 手", sorted((x["team"], x["qty"]) for x in a if x["code"] == "HK.MHI2611") == sorted([("雲垂陣", -1), (main.FUTU_TEAM_MANUAL, -9)]), a)
check("10-13 MHI2610 −1 → 龍飛陣", [(x["team"], x["qty"]) for x in a if x["code"] == "HK.MHI2610"] == [("龍飛陣", -1)], a)
a10 = main.futu_team_assign([{"code": "HK.MHI2610", "qty": -12}], today=_d(2026, 10, 13))
check("[R300] 10-13 MHI2610 −12 → 龍飛陣 10 張＋人手 2 張", sorted((x["team"], x["qty"]) for x in a10) == sorted([("龍飛陣", -10), (main.FUTU_TEAM_MANUAL, -2)]), a10)
check("[R302] 最後一星期龍飛陣用下一月：10-21 仍係 2610、10-22 起 2611、10-29 起 2611、11-20 起 2612",
      main.longfei_mhi_month(_d(2026, 10, 21)) == (2026, 10) and main.longfei_mhi_month(_d(2026, 10, 22)) == (2026, 11)
      and main.longfei_mhi_month(_d(2026, 10, 29)) == (2026, 11) and main.longfei_mhi_month(_d(2026, 11, 19)) == (2026, 11)
      and main.longfei_mhi_month(_d(2026, 11, 20)) == (2026, 12))
a27 = main.futu_team_assign([{"code": "HK.MHI2611", "qty": -10}, {"code": "HK.MHI2610", "qty": -1}], today=_d(2026, 10, 27))
check("[R302] 10-27 MHI2611 −10 → 龍飛陣；MHI2610 → 雲垂", sorted((x["code"], x["team"], x["qty"]) for x in a27)
      == sorted([("HK.MHI2611", "龍飛陣", -10), ("HK.MHI2610", "雲垂陣", -1)]), a27)
check("10-28 即月仍係 2610", main.hk_front_month(_d(2026, 10, 28)) == (2026, 10))
check("10-29 最後交易日即月轉 2611", main.hk_front_month(_d(2026, 10, 29)) == (2026, 11))
check("12-30 最後交易日即月轉 2701", main.hk_front_month(_d(2026, 12, 30)) == (2027, 1))
check("11-27 最後交易日（11-30 週一）", main.hk_index_futures_ltd(2026, 11) == _d(2026, 11, 27))
check("MHI 期權仍歸雲垂", main.futu_mhi_team("HK.MHI2611", _d(2026, 10, 29))[0] == "龍飛陣"
      and [x["team"] for x in main.futu_team_assign([{"code": "HK.MHI261127C24000", "qty": -1}], today=_d(2026, 10, 23))] == ["雲垂陣"])

print("\n=== [R237] 龍飛陣美股真倉配對 ===")
a = main.futu_team_assign([{"code": "US.SPY", "qty": 15}, {"code": "US.QQQ", "qty": -10}, {"code": "US.DIA", "qty": 5}])
check("SPY／QQQ → 龍飛陣", {x["code"]: x["team"] for x in a if x["code"] in ("US.SPY", "US.QQQ")} == {"US.SPY": "龍飛陣", "US.QQQ": "龍飛陣"}, a)
check("[R238] DIA（候選）→ 龍飛陣", [x["team"] for x in a if x["code"] == "US.DIA"] == ["龍飛陣"], a)
b2 = main.futu_team_assign([{"code": "US.NVDA", "qty": 3}, {"code": "US.EWZ", "qty": -2}, {"code": "US.ARKK", "qty": 1}])
check("[R238] 七雄／ETF 候選歸龍飛陣、名單外 ARKK 仍未配對", [x["team"] for x in b2] == ["龍飛陣", "龍飛陣", main.FUTU_TEAM_UNMATCHED], b2)
check("龍飛陣喺 FUTU_TEAMS（策略總表有卡）", "龍飛陣" in main.FUTU_TEAMS)

a3 = main.futu_team_assign([{"code": "US.MNQ2612", "qty": 1}, {"code": "US.MES2612", "qty": 1}, {"code": "US.NQ2612", "qty": -1}])
check("[R264] MNQ／MES → 龍飛陣（12 個月動量）、NQ 仍歸使用者人手", [x["team"] for x in a3] == ["龍飛陣", "龍飛陣", main.FUTU_TEAM_MANUAL], a3)

print("\n=== [R364] 虎翼美股期權／NQ 配對 ===")
a4 = main.futu_team_assign([{"code": "US.RDDT261127P80000", "qty": -1}, {"code": "US.NVDA261218C210000", "qty": -1},
                            {"code": "US.EW2610P7750x0", "qty": -1}, {"code": "US.EX32611C7700x0", "qty": -1},
                            {"code": "US.NQ2612", "qty": 1}])
check("[R364] 美股個股期權 → 虎翼；期貨期權／NQ 唔撞", [x["team"] for x in a4] == ["虎翼", "虎翼", main.FUTU_TEAM_MANUAL, "雲垂陣", main.FUTU_TEAM_MANUAL], a4)
check("[R364] 虎翼喺 FUTU_TEAMS", "虎翼" in main.FUTU_TEAMS)

print("\n=== [R256] 富途成交時區 ===")
check("期貨戶口預設唔加鐘（本身係香港時間）", main.FUTU_DEAL_TZ_HOURS == 0)
check("期貨戶口 HSI 夜市 22:36 照當香港時間", main.futu_deal_hkt({"time": "2026-10-21 22:36:00.123", "code": "HK.HSI2612", "account": "期貨帳戶"}) == datetime(2026, 10, 21, 22, 36))
check("證券戶口美股：美東 09:50（夏令）→ 香港 21:50", main.futu_deal_hkt({"time": "2026-10-19 09:50:00", "code": "US.SPY", "account": "證券帳戶-HK"}) == datetime(2026, 10, 19, 21, 50))
check("證券戶口美股：美東 09:50（冬令）→ 香港 22:50", main.futu_deal_hkt({"time": "2026-12-01 09:50:00", "code": "US.SPY", "account": "證券帳戶-HK"}) == datetime(2026, 12, 1, 22, 50))

print("\n=== [R284] 人手守則①：蝕緊嘅方向加注 ===")
import tempfile                                     # noqa: E402
from pathlib import Path as _P                      # noqa: E402
_sf = _P(tempfile.mkdtemp()) / "manual_rules_state.json"
_r = lambda code, q, pl: {"source": "positions", "code": code, "qty": q, "futu_pl": pl}
check("第一次冇基準 → 冇警報", auto_risk.add_to_loser([_r("US.ES2612", -1, -500)], _sf) == {})
a = auto_risk.add_to_loser([_r("US.ES2612", -2, -900)], _sf)
check("淡倉蝕緊由 −1 加到 −2 → 警報", list(a) == ["rule1:US.ES2612"] and "−1" not in a["rule1:US.ES2612"] and "-1 → -2" in a["rule1:US.ES2612"], a)
check("照舊 −2 蝕緊 → 警報保持", list(auto_risk.add_to_loser([_r("US.ES2612", -2, -1200)], _sf)) == ["rule1:US.ES2612"])
check("減返 −1 → 解除", auto_risk.add_to_loser([_r("US.ES2612", -1, -600)], _sf) == {})
check("有浮賺時加注 → 冇警報", auto_risk.add_to_loser([_r("US.ES2612", -3, 400)], _sf) == {})
check("期權唔計", auto_risk.add_to_loser([_r("HK.HSI261023P23700000", -2, -9000)], _sf) == {}
      and auto_risk.add_to_loser([_r("HK.HSI261023P23700000", -3, -9000)], _sf) == {})
auto_risk.add_to_loser([_r("HK.HSI2610", 1, -100)], _sf)
check("HSI 期貨蝕緊加注 → 警報", "rule1:HK.HSI2610" in auto_risk.add_to_loser([_r("HK.HSI2610", 2, -800)], _sf))

print("\n=== [R366] 已到期期權殘留唔顯示 ===")
_t = _d(2026, 11, 7)
_rows = main.futu_team_assign([{"code": "HK.HSI261023P23700000", "qty": -1}, {"code": "HK.HSI261030C23750000", "qty": -1},
                               {"code": "HK.HSI261107P23000000", "qty": -1}, {"code": "HK.HSI261113C25350000", "qty": -1},
                               {"code": "HK.MHI261030C24000", "qty": -1}, {"code": "US.RDDT261106P80000", "qty": -1},
                               {"code": "US.EW2610P7750x0", "qty": -1}, {"code": "HK.HSI2611", "qty": -1}], today=_t)
check("10/23、10/30 週權、MHI、美股個股期權過期 → 唔顯示；當日、未到期、期貨期權、期貨照顯示",
      [r["code"] for r in _rows] == ["HK.HSI261107P23000000", "HK.HSI261113C25350000", "US.EW2610P7750x0", "HK.HSI2611"],
      [r["code"] for r in _rows])
check("futu_option_expired：壞日期當未過期", main.futu_option_expired("HK.HSI261399C1000", _t) is False)

print("\n=== [R258] 基金報告未實現盈虧唔計已到期期權 ===")
_u = main.fund_unrealized({"run_hkt": "2026-11-07 05:59", "positions": [
    {"code": "HK.HSI261030C23750000", "qty": -1, "futu_pl": -1000},
    {"code": "HK.HSI2611", "qty": -1, "futu_pl": 500}]})
check("fund_unrealized：已到期週權唔入「HSI 恒指期權」", "HSI 恒指期權" not in _u["by_product"] and _u["total"] == 500 and _u["positions"] == 1,
      _u)

print("\n=== [R259] 二次校對 ===")
_x = main.fund_crosscheck(
    {"run_hkt": "2026-11-07 05:59", "positions": [
        {"code": "HK.HSI2611", "qty": -1, "open_price": 24520, "bid": 24635, "ask": 24649, "futu_pl": -6100},
        {"code": "HK.MHI2611", "qty": 1, "open_price": 24000, "bid": 24100, "ask": 24100, "futu_pl": 0},
        {"code": "HK.HSI261030C23750000", "qty": -1, "open_price": 35, "last": 1, "futu_pl": None}]},
    {"daily_realized": {"2026-11-06 10:00": 1000.0, "2026-11-06 20:00": 500.0}, "daily_flows": {}},
    "date,run_hkt,futu_equity,unrealized_total\n2026-11-05,2026-11-05 17:20,100000,0\n"
    "2026-11-06,2026-11-06 17:20,101500,500\n2026-11-07,2026-11-07 17:20,102000,500\n")
check("二次校對：HSI2611 富途同自己計一致唔標", not _x["unreal"]["rows"][0]["flag"], _x["unreal"]["rows"][0])
check("二次校對：期貨（MHI）富途係結算後口徑，唔標 ⚠", not _x["unreal"]["rows"][1]["flag"] and _x["unreal"]["rows"][1]["futures"])
check("二次校對：已到期期權唔入", len(_x["unreal"]["rows"]) == 2)
check("權益恆等式：11-06 平衡（Δ權益 1,500 = Δ未實現 500 + 已實現 1,000）", _x["equity"][0]["residual"] == 0 and not _x["equity"][0]["flag"],
      _x["equity"])
check("權益恆等式：20:00 成交計入下一段", _x["equity"][1]["realized"] == 500 and _x["equity"][1]["residual"] == 0, _x["equity"])

_m = main._futu_risk_clean_metrics({"futu_acc_pl": {"期貨": {"currency": "HKD", "unrealized_pl": -4000, "realized_pl": 1200, "x": 1}}})
check("R373 futu_acc_pl 入白名單", _m.get("futu_acc_pl", {}).get("期貨", {}).get("realized_pl") == 1200, _m.get("futu_acc_pl"))
_x2 = main.fund_crosscheck({"run_hkt": "2026-11-07 05:59", "positions": [
    {"code": "HK.HSI2611", "qty": -1, "open_price": 24520, "bid": 24635, "ask": 24649, "nominal_price": 24600, "futu_pl": -4000}]}, {}, "")
check("R373 有 nominal_price 就用佢對（−4,000 一致）", _x2["unreal"]["rows"][0]["own"] == -4000 and not _x2["unreal"]["rows"][0]["flag"],
      _x2["unreal"]["rows"])

_u2 = main.fund_unrealized({"run_hkt": "2026-11-07 05:59", "positions": [{"code": "US.SPCX", "qty": -0.1649, "futu_pl": 2},
                                                                         {"code": "HK.HSI2611", "qty": -1, "futu_pl": -4000}]})
check("[R259] 券商贈送碎股 SPCX 唔入基金報告未實現", "美股" not in _u2["by_product"] and _u2["positions"] == 1, _u2)

_u3 = main.fund_unrealized({"run_hkt": "2026-11-07 05:59", "positions": [
    {"code": "HK.HSI2611", "qty": -1, "open_price": 24520, "bid": 24635, "ask": 24649, "last": 24647, "futu_pl": -4000}]})
check("[R260] 期貨未實現用開倉至今：HSI2611 −1 @24,520、最後 24,647 → −6,350（唔係富途結算後 −4,000）",
      _u3["total"] == -6350, _u3)

print("\n=== [R261] 到期期權用富途「现金交割」 ===")
from datetime import date as _date
_doc = {"deals": [{"code": "HK.HSI261023P23700000", "side": "SELL_SHORT", "qty": 1, "price": 59,
                   "time": "2026-10-16 14:19:37", "order_id": "a", "account": "期貨帳戶"}],
        "positions": [], "fees": {},
        "cash_flows": [{"account": "期貨帳戶", "date": "2026-10-23", "ccy": "HKD", "type": "现金交割", "dir": "OUT", "amount": -28950.0}]}
_r = main.futu_pnl_report(_doc, "2026-10-01", today=_date(2026, 11, 7))
_m = _r["periods"]["month"]["2026-10"]["合計"]
check("10-23 價內到期用现金交割 −28,950（唔再當歸零 +2,950）", _m["gross"] == -28950, _m)
check("有說明用咗现金交割", any("现金交割" in w for w in _r["warnings"]), _r["warnings"])

print("\n=== [R262] 複式記帳（開市前分界） ===")
check("美東 17:xx＝分界：冬令 06:10 HKT", main.futu_ledger_slot("2026-11-09 06:10") == "2026-11-09")
check("夏令 05:10 HKT 都係分界", main.futu_ledger_slot("2026-07-09 05:10") == "2026-07-09")
check("05:59 冬令（CME 未收）唔係分界", main.futu_ledger_slot("2026-11-07 05:59") is None)
_risk = {"run_hkt": "2026-11-09 06:10", "metrics": {"futu_equity": 800000, "sec": {"equity": 1000}}, "positions": [
    {"code": "HK.HSI2611", "qty": -1, "open_price": 24520, "last": 24647, "futu_pl": -4000},
    {"code": "HK.HSI261023P23700000", "qty": -1, "open_price": 59, "last": 625}]}
_mk = main.futu_ledger_mark(_risk)
check("分界快照：權益＝期貨＋證券、未實現剔走到期殘留", _mk["equity"] == 801000 and _mk["unrealized"] == -6350, _mk)
_cf = [{"account": "證券帳戶-HK", "date": "2026-11-09", "ccy": "HKD", "type": "其他", "dir": "IN", "amount": 100000.0, "remark": ""},
       {"account": "證券帳戶-HK", "date": "2026-11-09", "ccy": "HKD", "type": "资金调拨", "dir": "OUT", "amount": -100000.0, "remark": "internal transfer to account(1)"},
       {"account": "期貨帳戶", "date": "2026-11-09", "ccy": "HKD", "type": "资金调拨", "dir": "IN", "amount": 100000.0, "remark": "internal transfer from account(1)"},
       {"account": "期貨帳戶", "date": "2026-11-09", "ccy": "USD", "type": "其他", "dir": "OUT", "amount": -10.0, "remark": "Interest In Oct."},
       {"account": "期貨帳戶", "date": "2026-11-09", "ccy": "HKD", "type": "其他", "dir": "OUT", "amount": -2350.0, "remark": ""}]
_fl = main.fund_ledger_flows(_cf, "2026-11-01")
check("資金明細分類：外部入金、內部調撥兩腳、利息；期貨結算唔入", sorted(k for _, k, _ in _fl) == ["內部調撥（證券⇄期貨）", "內部調撥（證券⇄期貨）", "利息", "外部入金"], _fl)
_m0 = {"run_hkt": "2026-11-09 06:10", "equity": 801000, "unrealized": -6350, "gift": 0}
_m1 = {"run_hkt": "2026-11-10 06:10", "equity": 801000 + 100000 - 78 + 5000 - 300 + 1350, "unrealized": -5000, "gift": 0}
_rr = {"ledger_events": [("2026-11-09 10:00", "交易毛利：HSI 恒指期貨", 5000.0), ("2026-11-09 11:00", "交易毛利：MNQ 微型納指期貨", -300.0),
                         ("2026-11-10 07:00", "交易毛利：HSI 恒指期貨", 999.0)],
       "ledger_flows": _fl, "ledger_fetched_hkt": "2026-11-10 06:40"}
_L = main.fund_ledger([_m1, _m0], _rr)
_e = _L["entries"][0]
check("借貸平衡：暫記 0（入金＋已實現＋未實現變化＋利息）", _e["suspense"] == 0 and not _e["flag"] and not _e["pending"], _e)
check("分界之後嘅成交唔入呢張傳票", _e["lines"].get("交易毛利：HSI 恒指期貨") == 5000, _e["lines"])
check("外部入金入帳 100,000、內部調撥兩腳抵銷", _e["lines"].get("外部入金") == 100000 and "內部調撥（證券⇄期貨）" not in _e["lines"], _e["lines"])
_L2 = main.fund_ledger([_m0, _m1], dict(_rr, ledger_fetched_hkt="2026-11-10 05:42"))
check("成交數據早過分界＝待補數據，唔計暫記", _L2["entries"][0]["pending"] and _L2["total_suspense"] == 0, _L2)
_h = main.fund_ledger_html(_L, lambda v: f"{v:,.0f}")
_cf2 = _cf + [{"account": "證券帳戶-HK", "date": "2026-11-10", "ccy": "HKD", "type": "其他", "dir": "OUT", "amount": -30000.0, "remark": ""}]
_L3 = main.fund_ledger([_m0, _m1], dict(_rr, ledger_flows=main.fund_ledger_flows(_cf2, "2026-11-01")))
check("外部入金、出金分開逐筆紀錄", [(e["kind"], e["amount"]) for e in _L3["external"]] == [("外部入金", 100000.0), ("外部出金", -30000.0)], _L3["external"])
_h3 = main.fund_ledger_html(_L3, lambda v: f"{v:,.0f}")
check("網頁有入金／出金紀錄同合計", "外部入金／出金紀錄" in _h3 and "出金合計" in _h3 and "📤 出金" in _h3 and ">30,000<" in _h3 and "+30,000" not in _h3, _h3[-600:])
check("網頁有傳票、借貸合計", "📒 複式記帳" in _h and "暫記" in _h and "<th>借</th>" in _h, _h[:200])

print("\n=== [R262] 費用仔細分類 ===")
_fi = main.futu_fee_items([["佣金", 2.0], ["平台使用费", 15.0], ["证监会征费", 0.27]], 20.0, 1.0)
check("富途收費明細轉繁體、差額記未分類，總數等於 fee_amount",
      [k for k, _ in _fi] == ["佣金", "平台使用費", "證監會徵費", "手續費（未分類）"] and round(sum(v for _, v in _fi), 2) == 20.0, _fi)
check("冇明細（部機未升 R375）＝全部未分類", main.futu_fee_items(None, 10.0, 7.8) == [("手續費（未分類）", 78.0)])
_fdoc = {"deals": [{"code": "HK.HSI2611", "side": "SELL_SHORT", "qty": 1, "price": 24520, "time": "2026-11-09 10:00:00", "order_id": "o1", "account": "期貨帳戶"},
                   {"code": "HK.HSI2611", "side": "BUY_BACK", "qty": 1, "price": 24500, "time": "2026-11-09 11:00:00", "order_id": "o2", "account": "期貨帳戶"}],
         "positions": [], "fees": {"o1": 30.0, "o2": 30.0},
         "fee_details": {"o1": [["佣金", 10.0], ["交易所费", 20.0]], "o2": [["佣金", 10.0], ["交易所费", 20.0]]},
         "cash_flows": [{"account": "期貨帳戶", "date": "2026-11-02", "ccy": "USD", "type": "其他", "dir": "OUT", "amount": -10.0, "remark": "Interest In Oct."},
                        {"account": "證券帳戶-HK", "date": "2026-11-02", "ccy": "USD", "type": "其他", "dir": "OUT", "amount": -1.0, "remark": "Loan Fees In Oct."}]}
_fr = main.futu_pnl_report(_fdoc, "2026-11-01", today=_date(2026, 11, 10))
_ft = _fr["fee_table"]["month"]["2026-11"]
check("費用按項目分：佣金 20、交易所費 40、利息 78、借貸費 7.8", _ft == {"佣金": 20.0, "交易所費": 40.0, "利息": 78.0, "借貸費": 7.8}, _ft)
check("按產品費用", _fr["fee_table"]["product"] == {"HSI 恒指期貨": {"佣金": 20.0, "交易所費": 40.0}}, _fr["fee_table"]["product"])
_le = _fr["ledger_events"]
check("傳票：毛利 +1,000、手續費逐項（負數）", ("2026-11-09 11:00", "交易毛利：HSI 恒指期貨", 1000.0) in _le
      and round(sum(v for _, k, v in _le if k.startswith("手續費")), 2) == -60.0, _le)
_fh = main.fund_fee_html(_fr["fee_table"], lambda v: f"{v:,.2f}")
check("網頁有費用分類、小計", "💸 費用分類" in _fh and "交易費用小計" in _fh and "非交易費用小計" in _fh and "全部費用" in _fh and "+" not in _fh.split("<table>")[1], _fh[:300])

print("\n=== [R263] 策略總表期貨用開倉至今 ===")
_ta = main.futu_team_assign([{"code": "HK.HSI2611", "qty": -1, "open_price": 24520, "last": 24647, "futu_pl": -4000}], today=_date(2026, 11, 8))
check("策略總表 HSI2611 −1 @24,520、最後 24,647 → −6,350（唔係結算後 −4,000）", _ta and _ta[0]["futu_pl"] == -6350, _ta)

print("\n=== [R265] MNQ／MES 淡倉歸使用者人手 ===")
_a5 = main.futu_team_assign([{"code": "US.MNQ2612", "qty": -2}, {"code": "US.MES2612", "qty": 1}])
check("MNQ −2 → 使用者人手；MES +1 → 龍飛陣", [(x["team"], x["qty"]) for x in _a5] == [(main.FUTU_TEAM_MANUAL, -2.0), ("龍飛陣", 1.0)], _a5)

print(f"\n通過 {OK} / 失敗 {FAIL}")
sys.exit(1 if FAIL else 0)
