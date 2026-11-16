"""[IDEAS #1728] 假設 H141：內地休市做多港股——升幅係咪全部喺日內、幾點入場最好（盈富真實 1 分鐘價）。規格同門檻以 IDEAS 預先登記為準（11-16 UTC）。
用法：HK_K1M_DIR=<快取> python3 research/strategy_search/hkholmin_1728.py → HKHOLMIN_1728.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkreopen_1658 as HR   # noqa: E402
import hksolo_1723 as HS     # noqa: E402

OUT = os.path.join(HERE, "HKHOLMIN_1728.md"); COST = 0.0010


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    E = HS.load("2800"); E = E[(E.index >= "2018-11-12") & (E.index <= "2026-10-31")]; E["close"] = E["16:00"].fillna(E["12:00"]); sh = HR.yahoo_ohlcv("000001.SS"); E = E[E.index <= sh.index.max()]   # [11-16 更正] 上證數據只到某日：之後嘅日子唔可以當「內地休市」（研究助手 #11018 發現）
    hol = ~E.index.isin(sh.index)
    prev = E.close.shift(1); ov = (E["09:30"] / prev - 1)[hol]; intr = (E.close / E["09:30"] - 1)[hol]; ov_n = (E["09:30"] / prev - 1)[~hol]; in_n = (E.close / E["09:30"] - 1)[~hol]
    blk = (hol != np.roll(hol, 1)).cumsum(); rows = []
    for b in np.unique(blk[hol]):
        d = E.index[(blk == b) & hol]; k0 = E.index.get_loc(d[0])
        if k0 == 0:
            continue
        last = E.close[d[-1]]
        rows.append({"d": d[0], "n": len(d), "V0": last / E.close.iloc[k0 - 1] - 1 - COST, "V1": last / E["09:30"][d[0]] - 1 - COST, "V2": last / E["10:00"][d[0]] - 1 - COST, "V3": float(sum(E.close[x] / E["10:00"][x] - 1 - COST for x in d))})
    B = pd.DataFrame(rows).set_index("d").dropna()
    allin = intr.mean() > 0 and ts(intr) >= 2.5 and abs(ts(ov)) < 2
    out = ["# #1728：假設 H141 內地休市做多港股——日內分解同入場時間（盈富真實 1 分鐘價）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；2018-11-12–{E.index.max():%Y-%m-%d}（上證數據最後一日；11-16 更正：之前誤將 2026-10-27–30 當休市日）；內地休市而香港開市 {int(hol.sum())} 日、{len(B)} 段；成本來回 0.10%；只讀研究",
           "- 樣本細，而且 #1723 已經睇過呢批日子嘅平均日內路徑：入場時間比較只算樣本內", "", "## (a) 隔夜同日內分解（每日，未扣成本）", "", "| | 隔夜（上日收市→09:30） | 日內（09:30→收市） |", "|---|---|---|",
           f"| 內地休市日（{int(hol.sum())}） | {pc(ov.mean())}（t {ts(ov):+.2f}） | {pc(intr.mean())}（t {ts(intr):+.2f}） |", f"| 普通日（{int((~hol).sum())}） | {pc(ov_n.mean())}（t {ts(ov_n):+.2f}） | {pc(in_n.mean())}（t {ts(in_n):+.2f}） |",
           "", f"- 「升幅全部喺日內」：**{'✓ 成立' if allin else '✗ 唔成立（照登記門檻）'}**", "", "## (b) 四個做法（每段，已扣成本）", "", "| 做法 | 每段淨（t） | 為正 | 減 V0（t） | 最近 3 年淨合計 | 最近 12 個月淨合計 | 最差一段 |", "|---|---|---|---|---|---|---|"]
    lab = {"V0": "V0 原規則：休市前收市買", "V1": "V1 第一個休市日 09:30 買", "V2": "V2 第一個休市日 10:00 買", "V3": "V3 每個休市日 10:00 買、當日收市賣"}; best = "V0"
    for v in ("V0", "V1", "V2", "V3"):
        x = B[v]; d = x - B.V0; l3, l12 = x[x.index >= "2023-11-01"], x[x.index >= "2025-11-01"]
        if v != "V0" and ts(d) >= 2 and l3.sum() > 0 and l12.sum() > 0 and x.mean() > B[best].mean():
            best = v
        out.append(f"| {lab[v]} | {pc(x.mean())}（{ts(x):+.2f}） | {100 * (x > 0).mean():.0f}% | {'—' if v == 'V0' else f'{pc(d.mean())}（{ts(d):+.2f}）'} | {pc(l3.sum())}（{len(l3)} 段） | {pc(l12.sum())}（{len(l12)} 段） | {pc(x.min())} |")
    out += ["", "- 按年淨合計（V0／V2）：" + "、".join(f"{y} {pc(g.V0.sum())}／{pc(g.V2.sum())}" for y, g in B.groupby(B.index.year)), f"- 結論：**{'改用 ' + lab[best] if best != 'V0' else '維持 V0 原規則（冇做法顯著好過佢）'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
