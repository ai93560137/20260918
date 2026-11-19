"""[IDEAS #1736] 觀察級紙上影子（唔落單）：黃金三條曆法腳前向。規格以 IDEAS #1736 預先登記為準（2026-11-17）。
(A4) 農曆新年前 15 個交易日做多（#11006）；(A5) 美國休市日做多（#11017）；(A6) 議息公佈前 24 小時做多（#11001）。
價格：券商 XAUUSD M1 存檔（GCS xau/sig/bars/，只讀）。美國休市日＝平日而 Yahoo 標普 500 冇日線；議息日＝聯儲局日曆頁（攞唔到就用 fomc_dates.csv）。
觀察級規定：無論結果點都唔可以直接提上真倉。
用法：python3 research/strategy_search/obs_shadow.py → OBS_SHADOW.md（每月月頭同 calflow_shadow.py 一齊跑）"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
sys.path.insert(0, os.path.join(HERE, "..", "longfei_rulesim"))
import calflow_shadow as CF   # noqa: E402  Yahoo 日線
import e6s4_forward as EF     # noqa: E402  券商 M1
import fixmin_1700 as FM      # noqa: E402  px_at

OUT = os.path.join(HERE, "OBS_SHADOW.md")
START = pd.Timestamp("2026-11-17")
END = pd.Timestamp("2027-11-17")
COST = 0.00025
NY = "America/New_York"
CNY_START = {2027: "2027-02-05"}   # 春節休市開始日（上交所公佈；2027 暫定＝除夕，公佈後核對）；之後每年加一行
N_PRE = 15
COINS = ["LTC-USD", "XRP-USD", "DOGE-USD", "BNB-USD", "ADA-USD", "SOL-USD"]   # [IDEAS #1737] B1：同 #1665 六隻
EU = ["^GDAXI", "^FTSE", "^STOXX50E"]                                           # [IDEAS #1737] B2：#1643 可交易三隻
C_COST, E_COST, THR = 0.0010, 0.0003, 0.01


def bars():
    b = EF.broker_bars(int((START - pd.Timedelta(days=5)).tz_localize("UTC").timestamp()))
    return np.asarray(b["t"], "int64"), np.asarray(b["c"], float)


def ny_ts(day, hh):
    return int(pd.Timestamp(day).replace(hour=hh).tz_localize(NY).timestamp())


def day_close(t, c):
    """每個紐約交易日（17:00 換日）嘅最後成交價：key＝紐約日期（17:00 後歸下一日）。"""
    loc = pd.to_datetime(t, unit="s", utc=True).tz_convert(NY) + pd.Timedelta(hours=7)
    s = pd.Series(c, index=loc.normalize().tz_localize(None)); s = s.groupby(level=0).last()
    return s[s.index.dayofweek < 5]


def fomc_days():
    try:
        import fomc_hsi_check as FC
        ds = [pd.Timestamp(d) for d in FC.fetch_fomc()]; src = "聯儲局日曆頁"
    except Exception:  # noqa: BLE001
        ds = list(pd.to_datetime(pd.read_csv(os.path.join(HERE, "..", "macro_data", "fomc_dates.csv")).date)); src = "fomc_dates.csv（日曆頁攞唔到；未來日期可能唔齊）"
    return sorted(d for d in ds if d >= START), src


def leg_ushol(dc):
    spx = CF.daily("^GSPC"); last = spx.index.max(); rows = []
    for k in range(1, len(dc)):
        d = dc.index[k]
        if START <= d <= last and d not in spx.index:
            rows.append((d, float(dc.iloc[k] / dc.iloc[k - 1] - 1 - COST)))
    return rows, last


def leg_fomc(t, c, days):
    rows, nxt = [], None
    for d in days:
        p = d - pd.tseries.offsets.BDay(1); a, b = ny_ts(p, 14), ny_ts(d, 14)
        if b > t[-1]:
            nxt = nxt or d; continue
        pa, pb = FM.px_at(t, c, np.array([a]))[0], FM.px_at(t, c, np.array([b]))[0]
        if np.isfinite(pa) and np.isfinite(pb):
            rows.append((d, float(pb / pa - 1 - COST)))
    return rows, nxt


def leg_cny(dc):
    rows, nxt = [], None
    for y, st in sorted(CNY_START.items()):
        st = pd.Timestamp(st); k = dc.index.searchsorted(st) - 1          # 休市開始前最後一個黃金交易日
        if st > dc.index.max() + pd.Timedelta(days=1) or k - N_PRE < 0:
            nxt = nxt or st; continue
        if dc.index[k - N_PRE] >= START:
            rows.append((st, float(dc.iloc[k] / dc.iloc[k - N_PRE] - 1 - COST)))
    return rows, nxt


def leg_crypto():
    """#1665：星期四＋五對數回報合計 |.| ≥ 1% → 星期六順方向持有一日；Yahoo 日線標籤日 D＝D 00:00 → D+1 00:00 UTC；最後一根（未收）唔用。"""
    X = {}
    for tk in COINS:
        try:
            s = CF.daily(tk).iloc[:-1]
        except Exception:  # noqa: BLE001
            continue
        r = np.log(s).diff().dropna(); full = r.reindex(pd.date_range(r.index[0], r.index[-1])); sig = full.shift(1) + full.shift(2)
        J = pd.DataFrame({"s": sig, "m": full}).dropna(); J = J[(J.index.dayofweek == 5) & (J.s.abs() >= THR) & (J.index >= START)]
        X[tk] = np.sign(J.s) * J.m - C_COST
    P = pd.DataFrame(X).mean(axis=1).dropna() if X else pd.Series(dtype=float)
    return [(d, float(v)) for d, v in P.items()], len(X)


def leg_eu():
    """#1643：平日、美股休市（截到 ^GSPC 最後一日）而該指數有開市：前收 → 當日收，扣成本；三隻等權。"""
    spx = CF.daily("^GSPC"); last = spx.index.max(); H = {}
    for tk in EU:
        try:
            r = CF.daily(tk).pct_change().dropna()
        except Exception:  # noqa: BLE001
            continue
        r = r[(r.index >= START) & (r.index <= last) & (r.index.dayofweek < 5)]; H[tk] = r[~r.index.isin(spx.index)] - E_COST
    P = pd.DataFrame(H).mean(axis=1).dropna() if H else pd.Series(dtype=float)
    return [(d, float(v)) for d, v in P.items()], len(H)


def ts(x):
    x = np.asarray(x, float); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 2 and x.std(ddof=1) > 0 else float("nan")


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    t, c = bars(); dc = day_close(t, c); fd, src = fomc_days()
    A5, spx_last = leg_ushol(dc); A6, nf = leg_fomc(t, c, fd); A4, nc = leg_cny(dc)
    allr = [r for _, r in A4 + A5 + A6]; n = len(allr)
    out = ["# 觀察級紙上影子：黃金三條曆法腳（IDEAS #1736）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；前向由 {START.date()} 起；券商 XAUUSD M1 到 {pd.Timestamp(int(t[-1]), unit='s'):%Y-%m-%d %H:%M} UTC；每次扣成本 {100 * COST:.3f}%；**唔落單**",
           "- 觀察級（`research/OBSERVATION_TIER.md`）：三條喺 IDEAS 都判 ❌（統計唔顯著），只係全期、最近 3 年、最近 12 個月扣成本為正。**無論呢度結果點，都唔可以直接提上真倉。**", "",
           "| 腳 | 規則 | 次數 | 合計 | 平均 | 下一次 |", "|---|---|---|---|---|---|"]
    for name, rule, rows, nx in (("A4 #11006", f"春節休市前 {N_PRE} 個交易日做多", A4, f"{nc.date()} 前（暫定，等上交所公佈）" if nc is not None else "—"),
                                 ("A5 #11017", "美國休市日做多（前一日紐約 17:00 → 當日最後成交）", A5, f"美股日線到 {spx_last.date()}；下一個美國休市日"),
                                 ("A6 #11001", "議息公佈前 24 小時做多（美東 14:00 → 14:00）", A6, f"{nf.date()}" if nf is not None else "—")):
        r = [x for _, x in rows]
        out.append(f"| {name} | {rule} | {len(r)} | {pc(sum(r)) if r else '—'} | {pc(np.mean(r)) if r else '—'} | {nx} |")
    out += ["", f"## 合計：{n}／30 次；" + (f"合計 {pc(sum(allr))}、平均 {pc(np.mean(allr))}、t {ts(allr):+.2f}" if n else "未有交易"), ""]
    done = n >= 30 or pd.Timestamp.now(tz='UTC').tz_localize(None) >= END
    if done:
        ok = n > 0 and np.mean(allr) > 0 and ts(allr) >= 2
        out += [f"- **到期判**：{'有前向支持（交研究助手決定點跟；仍然唔可以直接上真倉）' if ok else '冇前向支持 → 停記'}", ""]
    else:
        out += [f"- 判：滿 30 次或者 {END.date()}（先到者）——合計扣成本平均 > 0 而且 t ≥ 2 先當有前向支持；否則停記。未到期。", ""]
    if A4 or A5 or A6:
        out += ["| 日期 | 腳 | 扣成本回報 |", "|---|---|---|"]
        out += [f"| {d.date()} | {nm} | {pc(r)} |" for d, nm, r in sorted([(d, "A4", r) for d, r in A4] + [(d, "A5", r) for d, r in A5] + [(d, "A6", r) for d, r in A6])]
        out += [""]
    out += [f"- 議息日來源：{src}；之後幾個：" + "、".join(str(d.date()) for d in fd[:6]), ""]
    B1, nc1 = leg_crypto(); B2, ne = leg_eu(); b1, b2 = [r for _, r in B1], [r for _, r in B2]
    out += ["## 第二批（IDEAS #1737；同上面黃金腳分開判）", "",
            "| 腳 | 規則 | 次數 | 合計 | 平均 | t |", "|---|---|---|---|---|---|",
            f"| B1 #1665 | 加密貨幣六隻等權：星期四五方向 → 星期六順勢（每隻扣 {100 * C_COST:.2f}%；有數據 {nc1}／{len(COINS)} 隻） | {len(b1)}／30 | {pc(sum(b1)) if b1 else '—'} | {pc(np.mean(b1)) if b1 else '—'} | {f'{ts(b1):+.2f}' if len(b1) > 2 else '—'} |",
            f"| B2 #1643 | 美國休市日做多 DAX／富時 100／歐元區 50 等權（扣 {100 * E_COST:.2f}%；有數據 {ne}／{len(EU)} 隻） | {len(b2)} | {pc(sum(b2)) if b2 else '—'} | {pc(np.mean(b2)) if b2 else '—'} | — |", "",
            f"- 判：B1 滿 30 次或者 {END.date()}——扣成本平均 > 0 而且 t ≥ 2 先當有前向支持，否則停記；B2 次數太少，{END.date()} 只報數。兩條都唔可以直接提上真倉。",
            "- 已知弱點：B1 扣走比特幣後唔顯著、逐年唔穩；B2 一年得 6–8 日。", ""]
    if B1 or B2:
        out += ["| 日期 | 腳 | 扣成本回報 |", "|---|---|---|"]
        out += [f"| {d.date()} | {nm} | {pc(r)} |" for d, nm, r in sorted([(d, "B1", r) for d, r in B1] + [(d, "B2", r) for d, r in B2])]
    open(OUT, "w", encoding="utf-8").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
