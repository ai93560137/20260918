"""[IDEAS #1638／#1738，使用者 11-17「用 CFD，4 手，自動落單，蝕 10% 就停」] 內地休市做多恒指 CFD：日曆、分段、時段、停條件、trend_live 接駁（唔連網、唔掂 GCS）。"""
import datetime as dt
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "xau"))
import trend_hkhol as HH  # noqa: E402

D = dt.date


def hkt(y, m, d, hh=0, mm=0):
    return int(dt.datetime(y, m, d, hh, mm, tzinfo=HH.HKT).timestamp())


class Calendar(unittest.TestCase):
    def test_segments_2026(self):
        self.assertEqual(HH.segments(2026), [
            (D(2025, 12, 31), D(2026, 1, 2), 1),      # 元旦：內地 1-2 補假，香港開市；入場日喺上一年（半日市）
            (D(2026, 2, 13), D(2026, 2, 23), 3),      # 春節：2-16（半日）、2-20、2-23；香港 2-17～19 休市夾喺中間
            (D(2026, 4, 30), D(2026, 5, 5), 2),       # 勞動節：5-1 兩地都休；5-4、5-5
            (D(2026, 9, 24), D(2026, 9, 25), 1),      # 中秋
            (D(2026, 9, 30), D(2026, 10, 7), 4),      # 國慶：10-1 兩地都休；10-2、10-5、10-6、10-7
        ])

    def test_segments_2025(self):
        s = HH.segments(2025)
        self.assertIn((D(2025, 1, 27), D(2025, 2, 4), 3), s)      # 春節：1-28（半日）、2-3、2-4
        self.assertIn((D(2025, 9, 30), D(2025, 10, 8), 4), s)     # 國慶：10-2、10-3、10-6、10-8（10-7 香港重陽）
        self.assertTrue(all(e.year == 2025 for e, _, _ in s))     # 2024 冇表 → 冇跨年入場日嘅段

    def test_no_table_no_trade(self):
        self.assertFalse(HH.ready(2028)); self.assertEqual(HH.segments(2028), [])
        self.assertIsNone(HH.enter_key(hkt(2028, 1, 24, 15, 55)))                 # 2028 未填官方表 → 唔做
        self.assertIsNone(HH.next_segment(hkt(2027, 10, 8, 10, 0)))

    def test_segments_2027(self):
        self.assertEqual(HH.segments(2027), [
            (D(2027, 2, 4), D(2027, 2, 12), 4),       # 春節：2-5（年三十半日市）、2-10～12；香港 2-8、2-9 休市夾喺中間
            (D(2027, 4, 30), D(2027, 5, 5), 3),       # 勞動節：5-3～5-5（5-1 星期六）
            (D(2027, 9, 14), D(2027, 9, 15), 1),      # 中秋：內地 9-15 休、香港 9-16 休
            (D(2027, 9, 30), D(2027, 10, 7), 4),      # 國慶：10-1 兩地都休；10-4～10-7（10-8 香港重陽）
        ])
        self.assertEqual(HH.next_segment(hkt(2026, 12, 1, 10, 0)), (D(2027, 2, 4), D(2027, 2, 12), 4))
        self.assertEqual(HH.enter_key(hkt(2027, 2, 4, 15, 52)), D(2027, 2, 12).toordinal())
        self.assertIsNone(HH.exit_due(D(2027, 2, 12).toordinal(), hkt(2027, 2, 9, 15, 55)))      # 香港休市日唔平
        self.assertEqual(HH.exit_due(D(2027, 2, 12).toordinal(), hkt(2027, 2, 12, 15, 50)), "最後休市日收市前平")
        for d in HH.HK_CLOSED[2027] | HH.SSE_CLOSED[2027] | HH.HK_HALF[2027]:
            self.assertLess(d.weekday(), 5, d)

    def test_entry_days_are_open_on_both_sides(self):
        for y in (2025, 2026):
            for ent, ext, n in HH.segments(y):
                self.assertNotIn(ent, HH.SSE_CLOSED.get(ent.year, set())); self.assertIn(ext, HH.SSE_CLOSED[y]); self.assertGreaterEqual(n, 1)

    def test_windows(self):
        key = D(2026, 10, 7).toordinal()
        self.assertIsNone(HH.enter_key(hkt(2026, 9, 30, 15, 49)))
        self.assertEqual(HH.enter_key(hkt(2026, 9, 30, 15, 50)), key)
        self.assertEqual(HH.enter_key(hkt(2026, 9, 30, 15, 59)), key)
        self.assertIsNone(HH.enter_key(hkt(2026, 9, 30, 16, 0)))                  # 過咗收市唔追
        self.assertIsNone(HH.enter_key(hkt(2026, 9, 29, 15, 55)))                 # 早一日唔做
        self.assertEqual(HH.enter_key(hkt(2025, 12, 31, 11, 55)), D(2026, 1, 2).toordinal())   # 半日市 11:50–12:00
        self.assertIsNone(HH.enter_key(hkt(2025, 12, 31, 15, 55)))
        self.assertEqual(HH.enter_key(int(dt.datetime(2026, 9, 30, 7, 52, tzinfo=dt.timezone.utc).timestamp())), key)   # 香港 15:52＝UTC 07:52

    def test_exit(self):
        key = D(2026, 10, 7).toordinal()
        self.assertIsNone(HH.exit_due(key, hkt(2026, 10, 2, 15, 55)))
        self.assertIsNone(HH.exit_due(key, hkt(2026, 10, 7, 15, 49)))
        self.assertEqual(HH.exit_due(key, hkt(2026, 10, 7, 15, 50)), "最後休市日收市前平")
        self.assertEqual(HH.exit_due(key, hkt(2026, 10, 8, 9, 30)), "已過最後休市日，即平")
        self.assertEqual(HH.exit_due(D(2027, 2, 12).toordinal(), hkt(2027, 2, 15, 9, 30)), "已過最後休市日，即平")   # 冇表都平到

    def test_next_segment(self):
        self.assertEqual(HH.next_segment(hkt(2026, 9, 1, 10, 0)), (D(2026, 9, 24), D(2026, 9, 25), 1))
        self.assertEqual(HH.next_segment(hkt(2026, 9, 24, 16, 5)), (D(2026, 9, 30), D(2026, 10, 7), 4))

    def test_stop(self):
        bk = lambda *r: [{"entry": 20000.0, "exit_est": 20000.0 * (1 + x), "side": 1} for x in r]  # noqa: E731
        self.assertIsNone(HH.stopped(bk(-0.05, -0.04), 10.0, 8))
        self.assertIn("已停", HH.stopped(bk(-0.05, -0.05), 10.0, 8))
        self.assertIn("已停", HH.stopped(bk(-0.08, -0.03, 0.005), 10.0, 8))
        self.assertIsNone(HH.stopped(bk(*([0.001] * 8)), 10.0, 8))
        self.assertIn("做滿 8 段", HH.stopped(bk(*([-0.001] * 8)), 10.0, 8))
        self.assertIsNone(HH.stopped(bk(*([-0.001] * 7)), 10.0, 8))
        self.assertIsNone(HH.stopped([{"entry": None}], 10.0, 8))
        self.assertEqual(HH.stats(bk(0.01, -0.02))[0], 2)


class Live(unittest.TestCase):
    def setUp(self):
        import config
        import trend_live as T
        self.T, self.c = T, config
        self.old = (config.TREND_MAGIC, config.TREND_RULES, config.TREND_BOOKS, config.PRICE_DIGITS)
        config.TREND_MAGIC, config.TREND_RULES, config.TREND_BOOKS, config.PRICE_DIGITS = 948, ("hkhol",), (), 0

    def tearDown(self):
        c = self.c
        c.TREND_MAGIC, c.TREND_RULES, c.TREND_BOOKS, c.PRICE_DIGITS = self.old

    def _state(self, now):
        T = self.T; day = now // 86400
        return {**T.empty_state(), "d1": {str(day): {"o": 23500.0, "h": 23600.0, "l": 23400.0, "c": 23500.0, "t0": now - 30, "t1": now - 30}}}

    def test_enter_then_exit(self):
        T = self.T; now = hkt(2026, 9, 30, 15, 51); st = self._state(now); days = T.days_of(st["d1"]); key = D(2026, 10, 7).toordinal()
        act, why = T.plan(st, days, None, 23500.0, now, None, [])
        self.assertEqual(act[0], "open"); self.assertEqual((act[1]["rule"], act[1]["side"], act[1]["sl"], act[1]["period"]), ("hkhol", 1, 21620.0, key)); self.assertIn("2026-10-07", why)
        self.assertIsNone(T.plan(st, days, None, 23500.0, now, "EA dry_run", [])[0])
        self.assertIsNone(T.plan({**st, "used": {"hkhol": key}}, days, None, 23500.0, now, None, [])[0])               # 呢段已用
        self.assertIsNone(T.plan(st, days, None, 23500.0, now, None, [{"id": "x"}])[0])                                # 排緊指令
        early = hkt(2026, 9, 30, 15, 45); self.assertIsNone(T.plan(self._state(early), days, None, 23500.0, early, None, [])[0])
        late = hkt(2026, 9, 30, 16, 1); self.assertIsNone(T.plan(self._state(late), days, None, 23500.0, late, None, [])[0])
        other = hkt(2026, 9, 29, 15, 55); self.assertIsNone(T.plan(self._state(other), days, None, 23500.0, other, None, [])[0])
        pos = {"rule": "hkhol", "side": 1, "sl": 21620.0, "period": key}; live = {"side": 1, "lots": 4.0, "entry": 23500.0, "stop": 21620.0}
        self.assertIsNone(T.plan({**st, "pos": pos}, days, live, 23600.0, hkt(2026, 10, 6, 15, 55), None, [])[0])       # 段中間唔平
        self.assertIsNone(T.plan({**st, "pos": pos}, days, live, 23600.0, hkt(2026, 10, 7, 15, 49), None, [])[0])
        self.assertEqual(T.plan({**st, "pos": pos}, days, live, 23600.0, hkt(2026, 10, 7, 15, 50), None, [])[0], ("close", "最後休市日收市前平"))
        self.assertEqual(T.plan({**st, "pos": pos}, days, live, 23600.0, hkt(2026, 10, 8, 9, 20), None, [])[0], ("close", "已過最後休市日，即平"))
        self.assertIsNone(T.plan({**st, "pos": pos}, days, live, 23600.0, hkt(2026, 10, 7, 15, 55), None, [{"id": "x"}])[0])   # 平倉指令排緊唔重複

    def test_stopped_marks_used_and_never_opens(self):
        T = self.T; now = hkt(2026, 9, 30, 15, 51); st = self._state(now); days = T.days_of(st["d1"])
        st["book"] = [{"entry": 20000.0, "exit_est": 18400.0, "side": 1}, {"entry": 20000.0, "exit_est": 19500.0, "side": 1}]      # −8%、−2.5% → 累計 −10.5%
        act, why = T.plan(st, days, None, 23500.0, now, None, [])
        self.assertEqual(act[0], "used"); self.assertIn("已停", why)

    def test_stale_bars_block(self):
        T = self.T; now = hkt(2026, 9, 30, 15, 51); st = self._state(now); st["d1"][str(now // 86400)]["t1"] = now - 1000; days = T.days_of(st["d1"])
        act, why = T.plan(st, days, None, 23500.0, now, None, []); self.assertIsNone(act); self.assertIn("唔新鮮", why)
        self.assertIn("hkhol", T.NAMES)

    def test_product(self):
        p = self.c.PRODUCTS["HK50"]; self.assertEqual((p["contract"], p["digits"], p["quote"], p["kind"]), (1.0, 0, "HKD", "index"))


if __name__ == "__main__":
    unittest.main()
