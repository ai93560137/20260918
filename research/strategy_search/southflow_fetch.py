"""[IDEAS #1732] 下載南向（港股通滬＋深）每日成交同淨買入（東方財富數據中心公開數據；只用 GET、每頁之間停 1.2 秒、請求唔帶任何個人資料）。
用法：python3 research/strategy_search/southflow_fetch.py → research/macro_data/eastmoney_southbound_daily.csv"""
import csv
import json
import os
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "..", "macro_data", "eastmoney_southbound_daily.csv")
BASE = "https://datacenter-web.eastmoney.com/api/data/v1/get"


def page(mt, n):
    q = {"reportName": "RPT_MUTUAL_DEAL_HISTORY", "columns": "ALL", "filter": f'(MUTUAL_TYPE="{mt}")', "sortColumns": "TRADE_DATE", "sortTypes": "-1", "pageSize": "500", "pageNumber": str(n), "source": "WEB", "client": "WEB"}
    rq = urllib.request.Request(BASE + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "Mozilla/5.0"})
    return json.load(urllib.request.urlopen(rq, timeout=60)).get("result") or {}


def main():
    rows = {}
    for mt, lab in (("002", "sh"), ("004", "sz")):
        n = 1
        while True:
            r = page(mt, n); data = r.get("data") or []
            for x in data:
                d = str(x.get("TRADE_DATE"))[:10]; rows.setdefault(d, {})[lab] = x
            print(lab, n, len(data), r.get("pages"), flush=True); time.sleep(1.2)
            if not data or n >= int(r.get("pages") or 1):
                break
            n += 1
    if rows:
        k = sorted(next(iter(rows.values())).get("sh", next(iter(rows.values())).get("sz")).keys()); print("欄位：", k)
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["date", "sh_net_buy", "sh_buy", "sh_sell", "sz_net_buy", "sz_buy", "sz_sell"])
        for d in sorted(rows):
            s, z = rows[d].get("sh") or {}, rows[d].get("sz") or {}
            w.writerow([d, s.get("NET_DEAL_AMT"), s.get("BUY_AMT"), s.get("SELL_AMT"), z.get("NET_DEAL_AMT"), z.get("BUY_AMT"), z.get("SELL_AMT")])
    print(len(rows), "日 →", OUT)


if __name__ == "__main__":
    main()
