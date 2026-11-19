"""fetch_yahoo_daily 嘅日期計法測試（11-15：期貨／外匯日線喺夏令時間月份標早一日嘅問題）。
用法：python3 research/strategy_search/test_fetch_yahoo_daily.py
第一組離線、一定跑；第二組讀研究快取同 FRED 檔（攞唔到就跳過），核對期貨日回報同孳息變動嘅相關、同埋冇週末標籤。"""
import datetime as dt
import os
import sys
import unittest
import zoneinfo

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import fetch_yahoo_daily as FY  # noqa: E402

NY = zoneinfo.ZoneInfo("America/New_York")
LON = zoneinfo.ZoneInfo("Europe/London")


def day(y, m, d):
    return dt.date(y, m, d).toordinal() - dt.date(1970, 1, 1).toordinal()


class LocalDay(unittest.TestCase):
    def test_futures_midnight_summer_and_winter(self):
        for y, m, d in ((2026, 7, 6), (2026, 1, 5), (2026, 3, 9), (2026, 11, 2)):      # 全部係星期一；包括夏令時間前後
            t = dt.datetime(y, m, d, 0, 0, tzinfo=NY).timestamp()
            self.assertEqual(FY.local_day(t, NY), day(y, m, d))
            self.assertEqual(dt.date.fromordinal(FY.local_day(t, NY) + dt.date(1970, 1, 1).toordinal()).weekday(), 0)

    def test_fx_midnight_london_summer(self):
        t = dt.datetime(2026, 6, 1, 0, 0, tzinfo=LON).timestamp()                       # 英國夏令時間：UTC 係前一日 23:00
        self.assertEqual(FY.local_day(t, LON), day(2026, 6, 1))

    def test_index_open_time(self):
        t = dt.datetime(2026, 7, 6, 9, 30, tzinfo=NY).timestamp()
        self.assertEqual(FY.local_day(t, NY), day(2026, 7, 6))

    def test_old_method_was_wrong(self):
        t = int(dt.datetime(2026, 7, 6, 0, 0, tzinfo=NY).timestamp()); old = (t - 18000) // 86400     # 舊做法：冬令時間下載（−5 小時）
        self.assertEqual(old, day(2026, 7, 5))                                           # 標成星期日＝錯
        self.assertNotEqual(old, FY.local_day(t, NY))


class CacheAgainstFred(unittest.TestCase):
    def test_zn_matches_fred_yield_changes(self):
        fred = os.path.join(HERE, "..", "macro_data", "fred_DGS10.csv")
        try:
            import data_cache as DC
            d = DC.get("yahood/x_ZN_F_d.npz")
        except Exception as exc:  # noqa: BLE001
            self.skipTest(f"快取攞唔到：{exc}")
        if d is None or not os.path.exists(fred):
            self.skipTest("冇快取或者冇 FRED 檔")
        zn = pd.Series(np.asarray(d["c"], float), index=pd.to_datetime(np.asarray(d["t"], "int64"), unit="s")); zn = zn[zn > 0]
        self.assertEqual(int((zn.index.dayofweek >= 5).sum()), 0, "期貨日線唔應該有週末標籤")
        f = pd.read_csv(fred); f.columns = ["d", "v"]; y = pd.to_numeric(f.v, errors="coerce"); y.index = pd.to_datetime(f.d); dy = -y.dropna().diff().dropna()
        r = zn.pct_change().dropna(); j = r.index.intersection(dy.index); j = j[j >= "2003-01-01"]
        self.assertGreater(len(j), 3000)
        self.assertGreater(float(np.corrcoef(r[j], dy[j])[0, 1]), 0.85, "ZN=F 日回報同 10 年期孳息變動（反號）相關應該好高；低＝日期錯位")


if __name__ == "__main__":
    unittest.main(verbosity=2)
