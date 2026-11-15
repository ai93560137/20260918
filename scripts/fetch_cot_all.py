"""[IDEAS #1558] 下載 CFTC 傳統格式（Legacy，期貨）每週持倉，全部市場，揀出研究要用嘅市場，寫入 GCS xau/research/cot/。
公開數據（publicreporting.cftc.gov，Socrata API），唔使金鑰，請求唔帶任何個人資料。只讀研究用，唔落單。
用法（GitHub Actions）：python3 scripts/fetch_cot_all.py [--dry-run]"""
import argparse
import csv
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request

BUCKET = "zhuge-risk-manager-bucket"
PREFIX = "xau/research/cot/"
DATASETS = ["6dca-aqww", "jun7-fc8e"]     # Legacy Futures Only／Legacy Combined（第一個得就用）
WANT = r"GOLD|SILVER|COPPER|PLATINUM|PALLADIUM|CRUDE OIL|WTI|NATURAL GAS|NAT GAS|CORN|WHEAT|SOYBEANS|SUGAR|COFFEE|COTTON|COCOA|EURO FX|JAPANESE YEN|BRITISH POUND|SWISS FRANC|CANADIAN DOLLAR|AUSTRALIAN DOLLAR|NEW ZEALAND|NZ DOLLAR|MEXICAN PESO|S&P 500|NASDAQ|DOW JONES|DJIA|RUSSELL|NIKKEI|TREASURY|T-NOTE|T-BOND|U.S. DOLLAR INDEX|USD INDEX|BITCOIN|VIX|LIVE CATTLE|LEAN HOGS|HEATING OIL|GASOLINE"


def get(url):
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-fetch"}), timeout=120) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as exc:  # noqa: BLE001
            print("retry", k, str(exc)[:120], flush=True); time.sleep(5 * (k + 1))
    raise SystemExit(f"下載失敗：{url[:120]}")


def pick(cols, *pats):
    for p in pats:
        for c in cols:
            if re.fullmatch(p, c):
                return c
    return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    base = cols = None
    for ds in DATASETS:
        u = f"https://publicreporting.cftc.gov/resource/{ds}.json?$limit=1"
        try:
            row = json.loads(get(u))[0]
        except SystemExit:
            continue
        c = list(row); print(ds, "columns:", c, flush=True)
        if pick(c, r"noncomm_positions_long_all"):
            base, cols = ds, c; break
    if not base:
        raise SystemExit("搵唔到有 noncomm_positions_long_all 嘅數據集")
    F = {"name": pick(cols, r"market_and_exchange_names"), "date": pick(cols, r"report_date_as_yyyy_mm_dd"), "code": pick(cols, r"cftc_contract_market_code"), "oi": pick(cols, r"open_interest_all"),
         "nl": pick(cols, r"noncomm_positions_long_all"), "ns": pick(cols, r"noncomm_positions_short_all"), "cl": pick(cols, r"comm_positions_long_all"), "cs": pick(cols, r"comm_positions_short_all")}
    print("fields:", F, flush=True)
    if not all(F.values()):
        raise SystemExit("欄位唔齊")
    sel = ",".join(F.values()); rows = []; off = 0
    while True:
        q = urllib.parse.urlencode({"$select": sel, "$order": f"{F['date']},{F['code']}", "$limit": 50000, "$offset": off}); txt = get(f"https://publicreporting.cftc.gov/resource/{base}.csv?{q}")
        part = list(csv.DictReader(io.StringIO(txt)))
        if not part:
            break
        rows += part; off += len(part); print("rows", off, part[-1][F["date"]][:10], flush=True)
        if len(part) < 50000:
            break
    idx = {}
    for r in rows:
        k = (r[F["code"]], r[F["name"]]); d = r[F["date"]][:10]; v = idx.setdefault(k, [d, d, 0]); v[0] = min(v[0], d); v[1] = max(v[1], d); v[2] += 1
    names = io.StringIO(); w = csv.writer(names); w.writerow(["code", "name", "first", "last", "n"])
    for (c, n), v in sorted(idx.items(), key=lambda kv: -kv[1][2]):
        w.writerow([c, n, *v])
    rx = re.compile(WANT); out = io.StringIO(); w = csv.writer(out); w.writerow(["date", "code", "name", "oi", "nc_long", "nc_short", "c_long", "c_short"]); n = 0
    for r in rows:
        if rx.search(r[F["name"]].upper()):
            w.writerow([r[F["date"]][:10], r[F["code"]], r[F["name"]], r[F["oi"]], r[F["nl"]], r[F["ns"]], r[F["cl"]], r[F["cs"]]]); n += 1
    print(f"dataset {base}; all rows {len(rows)}; markets {len(idx)}; kept rows {n}; bytes {len(out.getvalue())}", flush=True)
    if a.dry_run:
        print(names.getvalue()[:3000]); return
    from google.cloud import storage
    b = storage.Client().bucket(BUCKET); b.blob(PREFIX + "legacy_names.csv").upload_from_string(names.getvalue(), content_type="text/plain; charset=utf-8"); b.blob(PREFIX + "legacy_fut.csv").upload_from_string(out.getvalue(), content_type="text/plain; charset=utf-8")
    print("uploaded", PREFIX, flush=True)


if __name__ == "__main__":
    sys.exit(main())
