"""[IDEAS #1651] 假設 H64：南向資金避股息稅——高息 H 股除淨前受壓、除淨後回升。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/hdiv_1651.py → HDIV_1651.md"""
import datetime as dt
import json
import os
import subprocess
import time
import zoneinfo

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "HDIV_1651.md")
TREAT = ["0939", "1398", "3988", "1288", "3328", "0941", "0883", "0857", "0386", "1088", "0728", "0762", "2628", "2318", "3968", "0998"]
CTRL = ["0002", "0003", "0006", "0016", "0001", "0012", "0066", "0011", "0823"]
HK = zoneinfo.ZoneInfo("Asia/Hong_Kong")


def fetch(tk):
    fn = f"/tmp/ydiv_{tk.replace('^', '_')}.json"
    if not os.path.exists(fn):
        subprocess.run(["curl", "-s", "-m", "60", "-A", "Mozilla/5.0", "-o", fn, f"https://query1.finance.yahoo.com/v8/finance/chart/{tk}?interval=1d&period1=1167609600&period2=9999999999&events=div"], check=True); time.sleep(0.6)
    r = json.load(open(fn))["chart"]["result"][0]; day = lambda t: pd.Timestamp(dt.datetime.fromtimestamp(int(t), HK).date())  # noqa: E731
    c = pd.Series(r["indicators"]["quote"][0]["close"], index=[day(t) for t in r["timestamp"]]).dropna(); c = c[~c.index.duplicated()]
    dv = {day(v["date"]): float(v["amount"]) for v in (r.get("events", {}).get("dividends", {}) or {}).values()}; return c, pd.Series(dv, dtype=float).sort_index()


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def events(codes, hsi):
    rows = []
    for code in codes:
        try:
            c, dv = fetch(code + ".HK")
        except Exception as exc:  # noqa: BLE001
            print("冇數據", code, str(exc)[:50]); continue
        x = (c.pct_change() - hsi.reindex(c.index)).dropna(); idx = x.index
        for d, amt in dv.items():
            k = idx.searchsorted(d)
            if k >= len(idx) or idx[k] != d or k < 11 or k + 10 >= len(idx) or d < pd.Timestamp("2008-01-01") or d > pd.Timestamp("2026-10-15"):
                continue
            if amt / c.iloc[c.index.searchsorted(d) - 1] < 0.01:
                continue
            pre = x.iloc[k - 10:k]; post = x.iloc[k + 1:k + 11]
            if pre.abs().max() > 0.3 or post.abs().max() > 0.3:
                continue
            rows.append((d, code, float(pre.sum()), float(post.sum()), float(x.iloc[k]), amt / c.iloc[c.index.searchsorted(d) - 1]))
    return pd.DataFrame(rows, columns=["d", "code", "pre", "post", "ex", "yld"])


def main():
    pc = lambda x: f"{100 * x:+.2f}%"  # noqa: E731
    hc, _ = fetch("^HSI"); hsi = hc.pct_change(); T, C = events(TREAT, hsi), events(CTRL, hsi)
    for E in (T, C):
        E["R"] = E.post - E.pre
    cl = lambda E, lo, hi, col: E[(E.d >= lo) & (E.d <= hi)].groupby("d")[col].mean()  # noqa: E731
    out = ["# #1651：假設 H64 南向資金避股息稅——高息 H 股除淨前受壓、除淨後回升", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線同派息記錄；超額＝個股 − 恒指；前窗＝除淨前 10 日，後窗＝除淨後 10 日；按除淨日聚類；處理組 {len(T)} 次、對照組 {len(C)} 次；只讀研究", "",
           "| 組別／期間 | 事件日數 | 前窗（t） | 除淨日當日（含除息） | 後窗（t） | R＝後 − 前（t） |", "|---|---|---|---|---|---|"]
    S = {}
    for lab, E in (("處理組（高息 H 股／紅籌）", T), ("對照組（本地高息）", C)):
        for nm, lo, hi in (("2008–2014", "2008-01-01", "2014-12-31"), ("2017–2026", "2017-01-01", "2026-10-31"), ("其中 2017–2021", "2017-01-01", "2021-12-31"), ("其中 2022–2026", "2022-01-01", "2026-10-31")):
            a, b, e, r = cl(E, lo, hi, "pre"), cl(E, lo, hi, "post"), cl(E, lo, hi, "ex"), cl(E, lo, hi, "R"); S[(lab, nm)] = r
            out.append(f"| {lab} {nm} | {len(r)} | {pc(a.mean())}（{ts(a):+.2f}） | {pc(e.mean())} | {pc(b.mean())}（{ts(b):+.2f}） | {pc(r.mean())}（{ts(r):+.2f}） |")
    tk, ck = "處理組（高息 H 股／紅籌）", "對照組（本地高息）"; r = S[(tk, "2017–2026")]; pre = cl(T, "2017-01-01", "2026-10-31", "pre"); post = cl(T, "2017-01-01", "2026-10-31", "post")
    sup = r.mean() > 0 and ts(r) >= 3 and pre.mean() < 0 and post.mean() > 0; t_c = welch(r, S[(ck, "2017–2026")]); t_o = welch(r, S[(tk, "2008–2014")]); sb = t_c >= 2 and t_o >= 2; keep = S[(tk, "其中 2022–2026")].mean() >= 0.75 * S[(tk, "其中 2017–2021")].mean()
    out += ["", f"- 支持 {'✓' if sup else '✗'}；係南向造成 {'✓' if sb else '✗'}（對對照組 Welch t {t_c:+.2f}；對 2008–2014 Welch t {t_o:+.2f}）；冇減弱 {'✓' if keep else '✗'}", f"- 判決：**{'✅ 有發現' if (sup and sb and keep) else ('部分支持' if sup else '❌ 冇發現')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
