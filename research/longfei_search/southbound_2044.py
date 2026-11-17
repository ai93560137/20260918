"""[IDEAS #2044] 南向資金（港股通滬＋深）淨買入 z 值 → 翌日恒指期貨日市方向（11-16 預先登記，11-17 搵到數據先跑）。

數據：東方財富數據中心 RPT_MUTUAL_DEAL_HISTORY（MUTUAL_TYPE 002＝港股通（滬）、004＝港股通（深）），NET_DEAL_AMT 單位百萬港元；
      抓落嚟存 GCS longfei/southbound/daily.json（原始數據唔入 repo）。恒指期貨 1 分鐘：mhi_intraday.load_bars／sessions。
訊號：D 日南向淨買入合計，對前 60 個南向交易日（唔包 D）計 z；z ≥ +1 → D 之後第一個期貨交易日日市（09:15 開→16:30 收）做好，
      z ≤ −1 → 做淡。成本每次 4 點（同 #2032）。
預先登記（11-16，IDEAS #2044，唔再改）：合格＝樣本外（2023-01 起）n ≥ 150、t ≥ 2、扣成本後每筆 > 0、樣本外前後兩半同號。
另外照列 #2032 嘅 ①–③ 數字（PF、樣本內、年份）作參考，唔改判決。
用法：python3 research/longfei_search/southbound_2044.py [--refetch]
"""
import argparse
import json
import statistics
import sys
import time
import urllib.request

import mhi_intraday as mi

API = ("https://datacenter-web.eastmoney.com/api/data/v1/get?reportName=RPT_MUTUAL_DEAL_HISTORY&columns=TRADE_DATE,NET_DEAL_AMT"
       "&filter=(MUTUAL_TYPE%3D%22{t}%22)&pageNumber={p}&pageSize=500&sortColumns=TRADE_DATE&sortTypes=-1&source=WEB&client=WEB")
GCS = "longfei/southbound/daily.json"


def fetch():
    tot = {}
    for t in ("002", "004"):
        p = 1
        while True:
            for k in range(5):                       # 代理偶然斷線：最多試 5 次
                try:
                    with urllib.request.urlopen(API.format(t=t, p=p), timeout=30) as r:
                        js = json.loads(r.read().decode("utf-8"))
                    break
                except OSError:
                    if k == 4:
                        raise
                    time.sleep(2 * (k + 1))
            rows = (js.get("result") or {}).get("data") or []
            for x in rows:
                d = str(x["TRADE_DATE"])[:10]
                v = x.get("NET_DEAL_AMT")
                if v is not None and d >= "2018-06-01":
                    tot.setdefault(d, {})[t] = float(v)
            if not rows or str(rows[-1]["TRADE_DATE"])[:10] < "2018-06-01" or p >= (js["result"].get("pages") or 1):
                break
            p += 1
    return {d: v.get("002", 0.0) + v.get("004", 0.0) for d, v in sorted(tot.items()) if "002" in v and "004" in v}


def tstat(xs):
    if len(xs) < 3:
        return 0.0
    s = statistics.stdev(xs)
    return statistics.mean(xs) / (s / len(xs) ** 0.5) if s else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refetch", action="store_true")
    a = ap.parse_args()
    from google.cloud import storage
    b = storage.Client().bucket("zhuge-risk-manager-bucket")
    bl = b.blob(GCS)
    if a.refetch or not bl.exists():
        flow = fetch()
        bl.upload_from_string(json.dumps({"source": "eastmoney RPT_MUTUAL_DEAL_HISTORY 002+004 NET_DEAL_AMT 百萬港元", "daily": flow}),
                              content_type="application/json")
    flow = json.loads(bl.download_as_text())["daily"]
    S = mi.sessions(mi.load_bars())
    fdays = sorted(d for d in S if len(S[d]["day"]) >= 100)
    sdays = sorted(flow)
    trades = []
    for j in range(60, len(sdays)):
        d = sdays[j]
        past = [flow[x] for x in sdays[j - 60:j]]
        sd = statistics.stdev(past)
        if not sd:
            continue
        z = (flow[d] - statistics.mean(past)) / sd
        side = 1 if z >= 1 else -1 if z <= -1 else 0
        if not side:
            continue
        nxt = next((x for x in fdays if x > d), None)
        if not nxt:
            continue
        seg = S[nxt]["day"]
        trades.append({"d": nxt, "sig": d, "z": round(z, 2), "side": side, "pts": (seg[-1][4] - seg[0][1]) * side - mi.COST})
    oos = [t for t in trades if t["d"] >= mi.OOS_START]
    ins = [t for t in trades if t["d"] <= mi.IS_END]
    h = len(oos) // 2
    o, i = [t["pts"] for t in oos], [t["pts"] for t in ins]
    pf = lambda xs: (sum(x for x in xs if x > 0) / -sum(x for x in xs if x < 0)) if any(x < 0 for x in xs) else None
    yrs = {}
    for t in oos:
        yrs[t["d"][:4]] = yrs.get(t["d"][:4], 0) + t["pts"]
    res = {"flow_days": len(sdays), "from": sdays[0], "to": sdays[-1], "n_all": len(trades),
           "oos": {"n": len(o), "avg": round(statistics.mean(o), 2), "t": round(tstat(o), 2), "pf": pf(o) and round(pf(o), 2),
                   "half1": round(statistics.mean(o[:h]), 2), "half2": round(statistics.mean(o[h:]), 2),
                   "long": round(statistics.mean([t["pts"] for t in oos if t["side"] > 0]), 2),
                   "short": round(statistics.mean([t["pts"] for t in oos if t["side"] < 0]), 2),
                   "years": {k: round(v, 1) for k, v in sorted(yrs.items())}},
           "is": {"n": len(i), "avg": round(statistics.mean(i), 2) if i else None, "t": round(tstat(i), 2)}}
    r = res["oos"]
    res["pass"] = bool(r["n"] >= 150 and r["t"] >= 2 and r["avg"] > 0 and r["half1"] > 0 and r["half2"] > 0)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    b.blob("longfei/strategy_search/southbound_2044.json").upload_from_string(json.dumps(res, ensure_ascii=False), content_type="application/json")


if __name__ == "__main__":
    sys.exit(main())
