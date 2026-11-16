"""[IDEAS #11007] 假設 R8：港股派息支付日價格壓力（Hartzmark–Solomon 香港版）。規格同門檻以 IDEAS 預先登記為準（11-16 21:35 UTC），只測一次。
用法：DIV_DIR=<快取> python3 research/strategy_search/hkpaydate_11007.py → HKPAYDATE_11007.md
派息公告 CSV 由 GCS futu/research/dividends/ 讀（只讀），唔入 repo。"""
import datetime as dt
import os
import re
import subprocess
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H    # noqa: E402  Yahoo 日線
import hkctrl_1661 as HC  # noqa: E402  Newey-West

OUT = os.path.join(HERE, "HKPAYDATE_11007.md")
CACHE = os.environ.get("DIV_DIR", "/tmp/futu_div")
FX = {"港元": 1.0, "人民币": 1.10, "人民幣": 1.10, "美元": 7.80}
COST = 0.0010
ts = H.ts


def parse_hkd(s):
    """每股現金息（港元）。11-16 修正：原本將「X 人民幣；相當於 Y 港元」兩個數都計，又將實物分派條款入面嘅數字當股息。
    而家：有「相當於 … 港元」就只計嗰啲；否則只計緊接「息」字後面嘅金額；含「实物」嘅條款只取第一個「息」金額。"""
    eq = re.findall(r"相[当當]于?\s*(\d+\.?\d*)\s*港元", s)
    if eq:
        return sum(float(v) for v in eq)
    m = re.findall(r"息\s*(\d+\.?\d*)\s*(港元|人民币|人民幣|美元)", s)
    if "实物" in s or "實物" in s:
        m = m[:1]
    return sum(float(v) * FX[c] for v, c in m)


def ann():
    os.makedirs(CACHE, exist_ok=True); fn = os.path.join(CACHE, "ann.csv")
    if not os.path.exists(fn) or os.path.getsize(fn) < 1000:
        open(fn, "wb").write(subprocess.run([sys.executable, os.path.join(HERE, "..", "..", "scripts", "gcp_agent.py"), "cat", "--object",
                                             "futu/research/dividends/announcements_hsi_constituents.csv", "--bytes", "99999999"], capture_output=True).stdout)
    a = pd.read_csv(fn)
    for c in ("ex_date", "dividend_payable_date"):
        a[c] = pd.to_datetime(a[c], format="%Y/%m/%d", errors="coerce")
    a["hkd"] = a.statement.fillna("").map(parse_hkd)
    return a.dropna(subset=["ex_date", "dividend_payable_date"])[lambda x: x.hkd > 0]


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    A = ann()
    hc, _ = H.fetch("^HSI"); hc = hc[(hc.index >= "2015-01-01") & (hc.index <= "2026-10-31")]; r = hc.pct_change().dropna(); days = r.index
    D = pd.Series(0.0, index=days); used = 0
    for code, g in A.groupby("code"):
        try:
            c, _ = H.fetch(code[-4:] + ".HK")
        except Exception:  # noqa: BLE001
            continue
        for _, e in g.iterrows():
            k = c.index.searchsorted(e.ex_date) - 1
            if k < 0 or e.dividend_payable_date < days[0] or e.dividend_payable_date > days[-1]:
                continue
            y = e.hkd / c.iloc[k]
            if not (0 < y < 0.3):
                continue
            j = days.searchsorted(e.dividend_payable_date)   # 落假期就順延
            if j < len(days):
                D.iloc[j] += y; used += 1
    m = days.to_period("M"); kk = pd.Series(range(len(days)), index=days).groupby(m).cumcount().values
    kr = pd.Series(range(len(days)), index=days)[::-1].groupby(m[::-1]).cumcount()[::-1].values
    tom = ((kk < 3) | (kr == 0)).astype(float); wk = days.dayofweek

    def reg(mask):
        X = np.column_stack([np.ones(mask.sum()), D.values[mask], tom[mask]] + [(wk[mask] == i).astype(float) for i in range(4)])
        b, t = HC.nw(X, r.values[mask]); return b[1], t[1]
    allm = np.ones(len(days), bool); b, t = reg(allm)
    ba, ta = reg(days < "2021-01-01"); bb, tb = reg(days >= "2021-01-01")
    big = D >= 0.02; rb, ro = r[big], r[~big]
    welch = (rb.mean() - ro.mean()) / np.sqrt(rb.var() / len(rb) + ro.var() / len(ro))
    e, _ = H.fetch("2800.HK"); e = e.reindex(days).ffill()
    tr = (e / e.shift(1) - 1)[big].dropna() - COST
    l3, l12 = tr[tr.index >= "2023-11-01"], tr[tr.index >= "2025-11-01"]
    c1 = b > 0 and t >= 2.5; c2 = welch >= 2.0; c3 = bb > 0 and bb >= 0.8 * ba; c4 = tr.mean() > 0 and l3.sum() > 0 and l12.sum() > 0
    ok = c1 and c2 and c3 and c4
    prev = r.shift(-1)[big].dropna(); nxt = r.shift(1)[big].dropna()
    out = ["# #11007：假設 R8 港股派息支付日價格壓力（Hartzmark–Solomon 香港版）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC（11-16 第一次跑發現派息金額解析重複計人民幣同港元等值、誤計實物分派，修正解析後重跑；門檻冇改）；恒指 Yahoo 日線 2015-01–2026-10；富途派息公告 {used} 筆入計（現時 86 隻成分股，有倖存者偏差）；D＝當日支付股息率合計；只讀研究，只測一次", "",
           "| 檢驗 | 數值 | t | 門檻 |", "|---|---|---|---|",
           f"| 恒指日回報對 D 斜率（全期） | {b:+.4f} | {t:+.2f} | t ≥ 2.5：{'✓' if c1 else '✗'} |",
           f"| 斜率 2015–2020 | {ba:+.4f} | {ta:+.2f} | |", f"| 斜率 2021–2026 | {bb:+.4f} | {tb:+.2f} | 後 ≥ 前 0.8：{'✓' if c3 else '✗'} |",
           f"| 大日（D ≥ 2%）{len(rb)} 日 平均 | {pc(rb.mean())} | Welch {welch:+.2f} | ≥ 2.0：{'✓' if c2 else '✗'} |",
           f"| 其他日 {len(ro)} 日 平均 | {pc(ro.mean())} | | |", "",
           f"- 交易版（盈富大日前一日收市買、大日收市賣，扣 0.10%）：{len(tr)} 次，每次淨 {pc(tr.mean())}（t {ts(tr):+.2f}）；最近 3 年合計 {pc(l3.sum())}（{len(l3)}）；最近 12 個月 {pc(l12.sum())}（{len(l12)}）：{'✓' if c4 else '✗'}",
           f"- 只報：大日前一日恒指 {pc(prev.mean())}（t {ts(prev):+.2f}）；大日後一日 {pc(nxt.mean())}（t {ts(nxt):+.2f}）",
           f"- D > 0 嘅日數 {int((D > 0).sum())}；D 分佈 90 百分位 {100 * D[D > 0].quantile(0.9):.2f}%；大日按月份：" + "、".join(f"{k}月 {v}" for k, v in rb.groupby(rb.index.month).size().items()), "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
