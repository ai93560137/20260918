"""[IDEAS #1610] 假設 H31：美債拍賣前孳息升、拍賣後跌。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/auction_1610.py → AUCTION_1610.md（拍賣日曆喺 GCS xau/research/ust_auctions.csv）"""
import datetime as dt
import io
import os
import subprocess
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bondext_1598 as B0  # noqa: E402
import premia_1453 as PM   # noqa: E402
import yfix                # noqa: E402

OUT = os.path.join(HERE, "AUCTION_1610.md")
CACHE = "/tmp/ust_auctions.csv"


def auctions():
    if not os.path.exists(CACHE):
        txt = subprocess.run([sys.executable, os.path.join(HERE, "..", "..", "scripts", "gcp_agent.py"), "cat", "--object", "xau/research/ust_auctions.csv"], capture_output=True, text=True, check=True).stdout
        open(CACHE, "w").write(txt[txt.index("auction_date"):])
    d = pd.read_csv(CACHE); d["auction_date"] = pd.to_datetime(d.auction_date, errors="coerce"); return d.dropna(subset=["auction_date"])


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 else float("nan")


def events(y, dates):
    idx = y.index; rows = {}
    for a in sorted(set(dates)):
        k = idx.searchsorted(a)
        if k >= len(idx) or idx[k] != a or k < 4 or k + 3 >= len(idx):
            continue
        rows[a] = (y.iloc[k - 1] - y.iloc[k - 4], y.iloc[k + 3] - y.iloc[k], y.iloc[k] - y.iloc[k - 1])
    return pd.DataFrame(rows, index=["pre", "post", "day"]).T


def main():
    b = lambda x: f"{100 * x:+.2f}"  # noqa: E731
    A = auctions(); out = ["# #1610：假設 H31 美債拍賣前孳息升、拍賣後跌", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；拍賣日曆：美國財政部公開 API（{len(A)} 筆 Note／Bond）；FRED 孳息；單位：基點；拍賣前＝A−4→A−1，拍賣後＝A→A+3；只讀研究", "",
                           "| 年期／期間 | 次數 | 拍賣前（t） | 拍賣日 | 拍賣後（t） | D＝前 − 後（t） |", "|---|---|---|---|---|---|"]
    R = {}
    for term, sid, pat in (("10-Year", "DGS10", r"^(10-Year|9-Year 1[01]-Month)"), ("30-Year", "DGS30", r"^(30-Year|29-Year 1[01]-Month)")):        # 增發（9 年 10／11 個月等）都計，照預先登記
        y = B0.fred(sid); ds = A[A.security_term.astype(str).str.match(pat)].auction_date; E = events(y, ds); E = E[(E.index >= "1990-01-01") & (E.index <= "2026-10-20")]
        for lab, e in ((f"{term[:2]} 年 1990–2008", E[E.index < "2009-01-01"]), (f"{term[:2]} 年 2009–2026", E[E.index >= "2009-01-01"]), (f"{term[:2]} 年 最近 5 年", E[E.index >= "2021-11-01"])):
            d = e.pre - e.post; R[lab] = e; out.append(f"| {lab} | {len(e)} | {b(e.pre.mean())}（{ts(e.pre):+.2f}） | {b(e.day.mean())} | {b(e.post.mean())}（{ts(e.post):+.2f}） | {b(d.mean())}（{ts(d):+.2f}） |")
    e = R["10 年 2009–2026"]; d = e.pre - e.post; ok = d.mean() > 0 and ts(d) >= 2.5 and e.pre.mean() > 0 and e.post.mean() < 0; v = "✅ 支持" if ok else ("❌ 證偽" if d.mean() <= 0 else "未能判斷")
    p = 8.5 * d / 100 - 0.0008; p5 = p[p.index >= "2021-11-01"]
    out += ["", f"- 判決（10 年期，2009–2026）：**{v}**", f"- 賺錢（描述性換算，拍賣前做空＋拍賣後做多，扣 0.08%）：每次 {100 * p.mean():+.3f}%（t {ts(p):+.2f}），最近 5 年 {100 * p5.mean():+.3f}%（t {ts(p5):+.2f}） → **{'✅ 合格' if (ok and p.mean() > 0 and ts(p) >= 2 and p5.mean() > 0) else '❌ 唔合格'}**"]
    zn = yfix.fix(PM.series("ZN=F")); zr = np.log(zn).diff().dropna(); idx = zr.index; pre, post = [], []
    for a in e.index:
        k = idx.searchsorted(a)
        if k < len(idx) and idx[k] == a and k >= 4 and k + 3 < len(idx):
            pre.append(zr.iloc[k - 3:k].sum()); post.append(zr.iloc[k + 1:k + 4].sum())
    pre, post = pd.Series(pre), pd.Series(post)
    out += [f"- ZN=F 核對（2009–2026，{len(pre)} 次）：拍賣前 3 日回報 {100 * pre.mean():+.3f}%（t {ts(pre):+.2f}）；拍賣後 3 日 {100 * post.mean():+.3f}%（t {ts(post):+.2f}）", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
