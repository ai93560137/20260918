import sys, json, statistics, collections, inspect, re
sys.path.insert(0, "research/longfei_forward")
import analyst_targets as at
from datetime import datetime
from google.cloud import storage
b = storage.Client().bucket(at.BUCKET)
data = {m: json.loads(b.blob(f"ops/longfei/analyst/data/{m}.json").download_as_text()) for m in at.COST}
calls = []
for bl in sorted(b.list_blobs(prefix="ops/longfei/analyst/daily/"), key=lambda x: x.name):
    if not bl.name.endswith(".json"): continue
    doc = json.loads(bl.download_as_text()); gen = doc.get("generated_hkt")
    if not gen: continue
    pub = datetime.strptime(gen[:16], "%Y-%m-%d %H:%M").replace(tzinfo=at.HKT)
    for c in doc.get("calls", []):
        m = c.get("market")
        if m in at.COST and c.get("kind") in at.KINDS and c.get("level") is not None:
            calls.append((doc["date"], m, c, pub))
src = inspect.getsource(at.simulate)
def variant(stop_k, tp_k):
    s = src.replace("stop = lv - side * atr", f"stop = lv - side * {stop_k} * atr").replace("1.5 * (abs(fill - stop))", f"{tp_k} * (abs(fill - stop))")
    ns = dict(vars(at)); exec(s, ns); return ns["simulate"]
HKD = {"ES": 39, "NQ": 15.6, "HSI": 10}
def run(sim):
    rows = []
    for d, m, c, pub in calls:
        r = sim(m, c, pub, data[m]["h1"], data[m]["d1"]); r.update(date=d, mkt=m, kind=c["kind"]); rows.append(r)
    return rows
def st(rows, label):
    c = [r for r in rows if r["status"] == "closed"]; rs = [r["net_r"] for r in c]
    if len(rs) < 3: print(f"{label:28s} n={len(rs)}"); return
    t = statistics.mean(rs) / (statistics.stdev(rs) / len(rs) ** .5)
    hk = sum(r["net_pts"] * HKD[r["mkt"]] for r in c)
    print(f"{label:28s} n={len(rs):3d} 勝 {sum(x>0 for x in rs)/len(rs):4.0%} 平均 {statistics.mean(rs):+.2f}R t {t:+.2f}  HK${hk:+,.0f}")
base = run(at.simulate)
print("== 現行規則（止蝕 1 ATR、止賺 1.5R）")
st(base, "全部")
for m in at.COST: st([r for r in base if r["mkt"] == m], m)
for s, n in ((1, "做好（支持／跌到位買）"), (-1, "做淡（阻力／反彈到位沽）")): st([r for r in base if r.get("side") == s], n)
for k in at.KINDS: st([r for r in base if r["kind"] == k], k)
for half, rr in (("前半", base[:len(base)//2]), ("後半", base[len(base)//2:])): st(rr, half)
cnt = collections.Counter(r["status"] for r in base); print("狀態", dict(cnt))
# equity / maxDD in HKD by exit time
c = sorted([r for r in base if r["status"] == "closed"], key=lambda r: r["exit_t"]); eq = pk = dd = 0
for r in c:
    eq += r["net_pts"] * HKD[r["mkt"]]; pk = max(pk, eq); dd = min(dd, eq - pk)
print(f"最大回撤 HK${dd:,.0f}  最長連輸", max(len(x) for x in re.findall("L+", "".join("W" if r["net_r"] > 0 else "L" for r in c)) or [""]))
print("== 敏感度（探索，唔係預先登記）")
for sk in (0.5, 1, 1.5):
    for tk in (1, 1.5, 2, 3):
        st(run(variant(sk, tk)), f"止蝕 {sk} ATR 止賺 {tk}R")
