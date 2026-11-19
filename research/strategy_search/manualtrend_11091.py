"""[IDEAS #11091] 人手守則⑤（逆當日走勢）⑥（逆日線方向）樣本外覆核，HSI 人手單。規格同判準以 IDEAS 預先登記為準（11-17 21:44 UTC），只計一次。
數據（只讀，原始檔只放本機 LOCAL_DATA_DIR/futu/）：pnl.json、k1m/hsi2026.csv（HSImain 1 分鐘）。repo 只寫比率。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/manualtrend_11091.py → MANUALTREND_11091.md"""
import datetime as dt
import json
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import manualbehav_11089 as MB   # noqa: E402  trips()（有開倉時間）
import manualoos_11086 as MO     # noqa: E402

OUT = os.path.join(HERE, "MANUALTREND_11091.md")
K1M = os.path.join(os.path.dirname(MO.SRC), "k1m", "hsi2026.csv")


def main():
    k = pd.read_csv(K1M, usecols=["time_hkt", "open", "close"]); k.index = pd.to_datetime(k.time_hkt); k = k.sort_index()
    tod = k.index.hour * 60 + k.index.minute; day = k[(tod >= 9 * 60 + 16) & (tod <= 16 * 60 + 30)]   # 09:15–16:30 嘅 1 分鐘 K（time_hkt 係完結時間）
    g = day.groupby(day.index.date); first_open = g.open.first(); last_close = g.close.last(); dates = list(first_open.index)
    T = [x for x in MB.trips(json.load(open(MO.SRC))) if x["code"].startswith("HK.HSI")]
    for x in T:
        x["intra"] = x["daily"] = None; d = x["open"].date()
        if d not in first_open.index or dates.index(d) < 20:
            continue
        bars = day[(day.index.date == d) & (day.index <= pd.Timestamp(x["open"]))]
        if not len(bars):
            continue
        x["intra"] = 1 if bars.close.iloc[-1] > first_open[d] else -1
        i = dates.index(d); cl = [last_close[dd] for dd in dates[i - 20:i]]
        x["daily"] = 1 if cl[-1] > sum(cl) / 20 else -1
    split = dt.datetime(2026, 10, 23)
    out = ["# #11091：人手守則⑤⑥樣本外覆核（HSI 人手單）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；HSI 人手 FIFO 平倉單 {len(T)} 筆，有當日走勢（日市開始後開倉、前面有 20 個交易日 K）{sum(x['intra'] is not None for x in T)} 筆；K 線 2026-01 起；只寫比率", "",
           "| 組 | 筆數 | 勝率 | 獲利因子 | 平均輸 ÷ 平均贏 | t |", "|---|---|---|---|---|---|"]
    res = {}
    for name, S in (("樣本內", [x for x in T if x["open"] < split]), ("**樣本外**", [x for x in T if x["open"] >= split])):
        C = [x for x in S if x["intra"] is not None]
        groups = (("順當日走勢", [x["v"] for x in C if x["side"] == x["intra"]]), ("逆當日走勢", [x["v"] for x in C if x["side"] != x["intra"]]),
                  ("順日線", [x["v"] for x in C if x["side"] == x["daily"]]), ("逆日線", [x["v"] for x in C if x["side"] != x["daily"]]))
        for lab, v in groups:
            out.append(MO.row(f"{name} {lab}", v)); res[(name, lab)] = v
    def j(bad, good):  # noqa: E301
        if min(len(bad), len(good)) < 10:
            return "樣本唔夠"
        return "✓ 支持" if MO.st(bad)[2] < 1 and MO.st(bad)[2] < MO.st(good)[2] else "✗ 唔支持"
    o = "**樣本外**"
    out += ["", "## 判決（樣本外，預先登記判準）", "",
            f"- 守則⑤ 唔好逆當日走勢：{j(res[(o, '逆當日走勢')], res[(o, '順當日走勢')])}",
            f"- 守則⑥ 唔好逆日線方向：{j(res[(o, '逆日線')], res[(o, '順日線')])}", "",
            "- 樣本內用 2026 年 K 線重算，數字會同原研究（K 線到 10-03、富途 15 分鐘 K）唔完全一樣。同一張單分批平會計多筆。描述用途。", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
