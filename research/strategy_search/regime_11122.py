"""[IDEAS #11122] 黃金跌勢（入場前日收市 < 200 日線）入面，黃金規則仲有冇優勢。規格同門檻以 IDEAS #11122 預先登記為準，只測一次。
用法：python3 research/strategy_search/regime_11122.py → REGIME_11122.md（原始每條統計 regime_11122.json）"""
import datetime as dt
import json
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]; os.environ["WIN"] = "10"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import direction_1445 as DR  # noqa: E402
import rerun_3y as R         # noqa: E402

OUT = os.path.join(HERE, "REGIME_11122.md"); DB = os.path.join(HERE, "regime_11122.json")
T0, T1 = pd.Timestamp("2010-01-01"), pd.Timestamp("2026-11-01")
BEAR = (pd.Timestamp("2011-09-01"), pd.Timestamp("2016-01-01"))


def sets_2010():
    import asia_sweep as A
    if "d10" not in R._M23:
        R._M23["d10"] = A.load("duka", "2010-01-01", "2022-12-31")
    return [R._M23["d10"], R._m23()]


def regime():
    t, c = DR.load("stooq:xauusd"); s = pd.Series(np.asarray(c, float), index=pd.to_datetime(np.asarray(t, "int64"), unit="s")).sort_index()
    s = s[~s.index.duplicated()]; s = s[s.index >= "1990-01-01"]
    down = (s < s.rolling(200).mean()).shift(1)        # 前一日收市已知
    return down.dropna().astype(bool)


def main():
    R._sets = sets_2010
    entries = [("#11084", "黃金 3 日通道反手", "✅（豁免）", R.a_11084)] + R.b2_entries() + R.b3_entries() + R.b4_entries() + R.b6_entries()
    dn = regime(); db = json.load(open(DB)) if os.path.exists(DB) else {}
    for iid, name, orig, fn in entries:
        if iid in db:
            continue
        try:
            x, unit, cost = fn(); x = x.sort_index(); x = x[(x.index >= T0) & (x.index < T1)]
            m = dn.reindex(x.index.normalize(), method="ffill").fillna(False).values; xd, xu = x[m], x[~m]
            n = len(xd); s = {}
            if n >= 3:
                tt = float(xd.mean() / xd.std(ddof=1) * np.sqrt(n)) if xd.std() > 0 else 0.0
                from scipy.stats import t as T
                mid = xd.index[n // 2]; a, b = xd[xd.index < mid].mean(), xd[xd.index >= mid].mean()
                be = xd[(xd.index >= BEAR[0]) & (xd.index < BEAR[1])]
                ok = n >= 30 and xd.mean() > 0 and tt >= 2.5 and np.sign(a) == np.sign(b) and len(be) > 0 and be.mean() > 0
                s = dict(n=n, mean=float(xd.mean()), t=tt, p=float(T.sf(tt, n - 1)), a=float(a), b=float(b), nbear=len(be), bear=float(be.mean()) if len(be) else None,
                         nup=len(xu), up=float(xu.mean()) if len(xu) else None, first=str(x.index[0].date()) if len(x) else "", ok=bool(ok))
            db[iid] = dict(id=iid, name=name, unit=unit, s=s)
        except Exception as exc:  # noqa: BLE001
            db[iid] = dict(id=iid, name=name, unit="—", s={}, err=f"{type(exc).__name__}: {str(exc)[:80]}")
        print(iid, db[iid].get("s", {}).get("t"), flush=True); json.dump(db, open(DB, "w"), ensure_ascii=False, indent=1)
    rows = [v for v in db.values() if "t" in v["s"]]; holm, bh = R.holm_bh([v["s"]["p"] for v in rows])
    rows_sorted = sorted(zip(rows, holm, bh), key=lambda z: -z[0]["s"]["t"]); N = len(rows); cand = [v for v in rows if v["s"]["ok"]]
    f = lambda z: "—" if z is None else f"{z:+.3f}"  # noqa: E731
    L = ["# #11122：黃金跌勢入面重新檢視黃金規則", "",
         f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；跌勢＝入場前一日黃金收市 < 200 日線；2010-01 → 2026-10；熊市一段 2011-09 → 2015-12；規則、成本照 rerun_3y 原樣",
         f"- **N = {N} 條；預期純靠運氣過 t ≥ 2.5 約 {N * 0.006:.1f} 條；跌勢候選 {len(cand)} 條**；使用者預測（黃金跌到 2027-12-31）係使用者判斷，研究唔評", "",
         "| IDEAS | 規則 | 跌勢筆數 | 跌勢每筆 | t | 前／後半 | 熊市 2011-09–2015-12（筆） | 升勢每筆（筆） | 判 | Holm | BH |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    show = [z for z in rows_sorted if z[0]["s"]["ok"] or z[0]["id"].startswith("#1113") or z[0]["s"]["t"] >= 2.0]
    for v, h, b in show:
        s = v["s"]
        L.append(f"| {v['id']} | {v['name'][:50]} | {s['n']} | {s['mean']:+.3f} | {s['t']:+.2f} | {f(s['a'])}／{f(s['b'])} | {f(s['bear'])}（{s['nbear']}） | {f(s['up'])}（{s['nup']}） | {'🟢 跌勢候選' if s['ok'] else '❌'} | {'✓' if h else '✗'} | {'✓' if b else '✗'} |")
    L += ["", f"（只列跌勢候選、t ≥ 2.0 同 #1113；全部 {N} 條原始數字喺 `regime_11122.json`）", ""]
    bad = [v for v in db.values() if "t" not in v["s"]]
    if bad:
        L += [f"- 未能計／跌勢筆數 < 3：{len(bad)} 條", ""]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
