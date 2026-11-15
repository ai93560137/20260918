"""[IDEAS #1610] 下載美國財政部國債拍賣記錄（公開數據 api.fiscaldata.treasury.gov，唔使金鑰，請求唔帶任何個人資料），寫入 GCS xau/research/ust_auctions.csv。
只讀研究用，唔落單。用法（GitHub Actions）：python3 scripts/fetch_ust_auctions.py [--dry-run]"""
import argparse
import csv
import io
import json
import sys
import time
import urllib.parse
import urllib.request

BUCKET = "zhuge-risk-manager-bucket"
OBJ = "xau/research/ust_auctions.csv"
BASE = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query"
FIELDS = ["auction_date", "issue_date", "security_type", "security_term", "reopening", "offering_amt", "cusip"]


def get(url):
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-fetch"}), timeout=120) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as exc:  # noqa: BLE001
            print("retry", k, str(exc)[:120], flush=True); time.sleep(5 * (k + 1))
    raise SystemExit(f"下載失敗：{url[:120]}")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args(); rows = []; page = 1
    while True:
        q = urllib.parse.urlencode({"fields": ",".join(FIELDS), "filter": "security_type:in:(Note,Bond)", "sort": "auction_date", "page[size]": 10000, "page[number]": page})
        d = json.loads(get(f"{BASE}?{q}")); part = d.get("data", []); rows += part; print("page", page, len(part), part[-1]["auction_date"] if part else "", flush=True)
        if len(part) < 10000:
            break
        page += 1
    out = io.StringIO(); w = csv.writer(out); w.writerow(FIELDS)
    for r in rows:
        w.writerow([r.get(f, "") for f in FIELDS])
    print(f"rows {len(rows)}; bytes {len(out.getvalue())}", flush=True)
    if a.dry_run:
        print(out.getvalue()[:1500]); return
    from google.cloud import storage
    storage.Client().bucket(BUCKET).blob(OBJ).upload_from_string(out.getvalue(), content_type="text/plain; charset=utf-8"); print("uploaded", OBJ, flush=True)


if __name__ == "__main__":
    sys.exit(main())
