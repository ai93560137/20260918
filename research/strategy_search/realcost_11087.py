"""[IDEAS #11087] 真實交易成本實數：每產品每張每邊手續費（點數）＋龍飛陣 MHI 自動單滑價。規格以 IDEAS 預先登記為準（11-17 18:55 UTC），只計一次。
數據（只讀，原始檔只放本機 LOCAL_DATA_DIR/futu/）：pnl.json（富途 deals＋fee_details）、lf/latest.json（龍飛陣 MHI trades，price＝決策價）。
repo 只寫點數統計，唔寫金額、戶口、成交編號。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/realcost_11087.py → REALCOST_11087.md"""
import datetime as dt
import json
import os
import re
import statistics as S

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "REALCOST_11087.md")
BASE = os.path.join(os.environ.get("LOCAL_DATA_DIR", "/tmp/local_data"), "futu")
PROD = (("HSI", r"^HK\.HSI\d{4}$", 50), ("MHI", r"^HK\.MHI\d{4}$", 10), ("ES", r"^US\.ES\d{4}$", 50), ("MES", r"^US\.MES\d{4}$", 5),
        ("NQ", r"^US\.NQ\d{4}$", 20), ("MNQ", r"^US\.MNQ\d{4}$", 2))   # 每點價值（港元／美元，同費用貨幣一致）


def q(v, p):
    v = sorted(v); return v[min(len(v) - 1, int(p * len(v)))]


def main():
    doc = json.load(open(os.path.join(BASE, "pnl.json"))); fees = doc["fee_details"]
    byorder = {}
    for d in doc["deals"]:
        byorder.setdefault(str(d["order_id"]), []).append(d)
    out = ["# #11087：真實交易成本實數（富途）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；富途成交 {doc['since']} 起；只寫點數統計，唔寫金額；描述用途", "",
           "## (a) 手續費：每張每邊（點）", "", "| 產品 | 訂單數 | 中位數 | 平均 | 回測常用假設 |", "|---|---|---|---|---|"]
    fee_pts = {}
    for name, rx, mult in PROD:
        v = []
        for oid, ds in byorder.items():
            if not re.match(rx, str(ds[0]["code"])) or oid not in fees:
                continue
            qty = sum(abs(float(x["qty"])) for x in ds); tot = sum(float(a[1]) for a in fees[oid])
            if qty > 0:
                v.append(tot / qty / mult)
        fee_pts[name] = S.median(v) if v else float("nan")
        hint = "每邊 1 點" if name in ("HSI", "MHI") else "—"
        out.append(f"| {name} | {len(v)} | {S.median(v):.2f} | {sum(v) / len(v):.2f} | {hint} |" if v else f"| {name} | 0 | — | — | {hint} |")
    # (b) MHI 滑價
    lf = json.load(open(os.path.join(BASE, "lf", "latest.json")))["trades"]
    mhi = []
    for d in doc["deals"]:
        if re.match(r"^HK\.MHI\d{4}$", str(d["code"])):
            sg = 1 if str(d["side"]).upper() in ("BUY", "BUY_BACK") else -1
            mhi.append((dt.datetime.strptime(str(d["time"])[:19], "%Y-%m-%d %H:%M:%S"), sg, float(d["price"]), str(d["code"])))
    mhi.sort(); sl = {"OPEN": [], "CLOSE": []}; sl2 = []; used = set()
    for t in lf:
        ts = dt.datetime.fromisoformat(t["ts"]).replace(tzinfo=None); sg = int(t["side"]) * (1 if t["type"] == "OPEN" else -1)
        m = [k for k, x in enumerate(mhi) if k not in used and x[1] == sg and x[3] == t["code"] and ts <= x[0] <= ts + dt.timedelta(minutes=10)]
        if m:
            k = m[0]; used.add(k); sl[t["type"]].append((mhi[k][2] - float(t["price"])) * sg)
        else:
            m2 = [k for k, x in enumerate(mhi) if k not in used and x[1] == sg and x[3] == t["code"] and abs((x[0] - ts).total_seconds()) <= 600]
            if m2:
                sl2.append((t["type"], (mhi[m2[0]][2] - float(t["price"])) * sg))
    allv = sl["OPEN"] + sl["CLOSE"]
    out += ["", "## (b) 龍飛陣 MHI 自動單：成交價 − 決策價（點，正＝不利）", "",
            f"- 龍飛陣 trades {len(lf)} 筆（{lf[0]['ts'][:10]} 至 {lf[-1]['ts'][:10]}）；預先登記配法（之後 10 分鐘內第一張同方向成交）配到 {len(allv)} 筆", "",
            "| 組 | 筆數 | 平均 | 中位 | 九成位 |", "|---|---|---|---|---|"]
    for lab, v in (("全部", allv), ("開倉", sl["OPEN"]), ("平倉", sl["CLOSE"])):
        out.append(f"| {lab} | {len(v)} | {sum(v) / len(v):+.1f} | {S.median(v):+.1f} | {q(v, 0.9):+.1f} |" if v else f"| {lab} | 0 | — | — | — |")
    if sl2:
        v = [x[1] for x in sl2]; out.append(f"\n- 補充（唔係預先登記）：配唔到嘅單改用前後 10 分鐘配到 {len(v)} 筆（{', '.join(x[0] for x in sl2)}），平均 {sum(v) / len(v):+.1f} 點")
    mean_sl = sum(allv) / len(allv) if allv else float("nan"); tot = fee_pts["MHI"] + mean_sl
    flag = "⚠ 回測成本低估" if tot > 1 else "✓ 每邊 1 點假設夠"
    out += ["", "## 判決", "", f"- MHI 每邊：手續費 {fee_pts['MHI']:.2f} 點＋平均滑價 {mean_sl:+.1f} 點＝{tot:.2f} 點 → **{flag}**",
            f"- HSI 每邊手續費 {fee_pts['HSI']:.2f} 點（冇自動單，滑價未知）", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
