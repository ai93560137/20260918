"""[11-15] 重建研究快取入面日期標錯嘅 Yahoo 日線（期貨 =F、外匯 =X；見 fetch_yahoo_daily.local_day 嘅說明）。
只動研究快取 GCS xau/sig/cache/yahood/；重建前將舊檔複製去 xau/sig/cache/yahood_bak_20261115/（唔刪任何嘢）。
用法：python3 research/strategy_search/rebuild_yahoo_cache_1625.py [--apply]（冇 --apply 只列清單）"""
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import data_cache as DC          # noqa: E402
import fetch_yahoo_daily as FY   # noqa: E402

BAK = "yahood_bak_20261115/"
NAMED = {name: tk for _, name, tk in FY.SYMS}


def ticker(key):
    base = key[len("yahood/"):-len("_d.npz")]
    if base in NAMED:
        return NAMED[base]
    if base.startswith("x_"):
        b = base[2:]
        if b.endswith("_F"):
            return b[:-2] + "=F"
        if b.endswith("_X"):
            return b[:-2] + "=X"
    return None


def main():
    apply = "--apply" in sys.argv; b = DC._bucket(); keys = sorted(x.name[len(DC.PREFIX):] for x in b.list_blobs(prefix=DC.PREFIX + "yahood/") if x.name.endswith("_d.npz")); todo = []
    for k in keys:
        loc = f"/tmp/datacache_{k.replace('/', '_')}"
        if os.path.exists(loc):
            os.remove(loc)                                    # 一律由 GCS 重新讀
        d = DC.get(k)
        if d is None:
            continue
        wk = int((pd.to_datetime(np.asarray(d["t"], "int64"), unit="s").dayofweek >= 5).sum()); tk = ticker(k)
        if wk > 0:
            todo.append((k, tk, wk, len(d["t"])))
    print(f"快取 {len(keys)} 個；有週末標籤（日期標錯）{len(todo)} 個")
    for k, tk, wk, n in todo:
        print(f"  {k}  代號 {tk}  週末標籤 {wk}／{n}", flush=True)
    if not apply:
        return
    for k, tk, wk, n in todo:
        if tk is None:
            print("  跳過（認唔到代號）", k); continue
        src = b.blob(DC.PREFIX + k); b.copy_blob(src, b, DC.PREFIX + BAK + k[len("yahood/"):])                    # 備份
        d = FY.fetch(tk); time.sleep(1.0)
        if d is None or len(d["t"]) < 0.9 * n:
            print("  重新下載失敗或者日數少咗，唔覆寫：", k, None if d is None else len(d["t"])); continue
        wk2 = int((pd.to_datetime(np.asarray(d["t"], "int64"), unit="s").dayofweek >= 5).sum())
        if wk2 > 0.01 * len(d["t"]):
            print("  新數據仲有週末標籤，唔覆寫：", k, wk2); continue
        DC.put(k, d); loc = f"/tmp/datacache_{k.replace('/', '_')}"
        if os.path.exists(loc):
            os.remove(loc)
        print(f"  已重建 {k}：{n} → {len(d['t'])} 日，週末標籤 {wk} → {wk2}", flush=True)


if __name__ == "__main__":
    main()
