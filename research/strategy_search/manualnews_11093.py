"""[IDEAS #11093] 人手美股期貨喺數據公布時段（美東 08:00–09:30）開倉係咪特別差。規格同判準以 IDEAS 預先登記為準（11-18 00:39 UTC），只計一次。
數據同私隱同 #11086：原始成交只放本機；repo 只寫比率。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/manualnews_11093.py → MANUALNEWS_11093.md"""
import datetime as dt
import json
import os
import sys
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import manualbehav_11089 as MB   # noqa: E402
import manualoos_11086 as MO     # noqa: E402

OUT = os.path.join(HERE, "MANUALNEWS_11093.md")
ET, HKT = ZoneInfo("America/New_York"), ZoneInfo("Asia/Hong_Kong")


def slot(x):
    e = x["open"].replace(tzinfo=HKT).astimezone(ET); m = e.hour * 60 + e.minute
    return e.weekday() < 5 and 8 * 60 <= m < 9 * 60 + 30


def main():
    T = [x for x in MB.trips(json.load(open(MO.SRC))) if x["code"].startswith("US.")]
    a = [x["v"] for x in T if slot(x)]; b = [x["v"] for x in T if not slot(x)]
    if min(len(a), len(b)) < 15:
        v = "樣本唔夠"
    else:
        v = "⚠ 支持（數據時段差）" if MO.st(a)[2] < 1 and MO.st(a)[2] < MO.st(b)[2] else "✗ 唔支持"
    out = ["# #11093：人手美股期貨數據公布時段開倉", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；人手 ES、NQ、MNQ／MES 淡倉 FIFO 平倉單 {len(T)} 筆（06-01 起，未扣費）；數據時段＝美東星期一至五 08:00–09:30（冇日曆，用時段代替）；只寫比率", "",
           "| 組 | 筆數 | 勝率 | 獲利因子 | 平均輸 ÷ 平均贏 | t |", "|---|---|---|---|---|---|",
           MO.row("數據時段（美東 08:00–09:30）", a), MO.row("其他時段", b), "",
           f"## 判決：**{v}**", "", "- 同一張單分批平會計多筆；描述用途。", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
