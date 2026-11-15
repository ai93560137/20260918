"""[IDEAS #1697，使用者 11-15「新 NISA 上真倉」「自動落單，0.01 手」] 新 NISA 東京定盤：日本營業日曆、時段、trend_live 接駁（唔連網、唔掂 GCS）。"""
import datetime as dt
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "xau"))
import trend_nisafix as NX  # noqa: E402

D = dt.date


def jst(y, m, d, hh=0, mm=0):
    return int(dt.datetime(y, m, d, hh, mm, tzinfo=NX.JST).timestamp())


class Calendar(unittest.TestCase):
    def test_trade_days(self):
        self.assertEqual(NX.trade_day(2026, 12), D(2026, 12, 2))
        self.assertEqual(NX.trade_day(2027, 1), D(2027, 1, 5))            # 1 月 1–3 日休市：第 1 個營業日 1-4
        self.assertEqual(NX.trade_day(2027, 5), D(2027, 5, 7))            # 黃金週 5-3～5-5
        self.assertEqual(NX.trade_day(2026, 5), D(2026, 5, 7))            # 5-6 補假
        self.assertEqual(NX.trade_day(2024, 1), D(2024, 1, 5))
        self.assertEqual(NX.trade_day(2025, 11), D(2025, 11, 5))          # 11-3 文化日（星期一）
        self.assertEqual(NX.trade_day(2026, 6), D(2026, 6, 2))
        self.assertEqual(NX.trade_day(2026, 8), D(2026, 8, 4))            # 8-1 星期六

    def test_holidays(self):
        h = NX.holidays(2026)
        for d in (D(2026, 1, 12), D(2026, 2, 11), D(2026, 2, 23), D(2026, 3, 20), D(2026, 4, 29), D(2026, 5, 6), D(2026, 7, 20), D(2026, 8, 11),
                  D(2026, 9, 21), D(2026, 9, 22), D(2026, 9, 23), D(2026, 10, 12), D(2026, 11, 3), D(2026, 11, 23), D(2026, 12, 31)):
            self.assertIn(d, h, d)                                        # 9-22 係夾心假
        self.assertIn(D(2025, 2, 24), NX.holidays(2025))                  # 天皇誕生日星期日 → 補假
        self.assertNotIn(D(2026, 12, 2), h)

    def test_phase(self):
        mk = 2026 * 12 + 11
        self.assertEqual(NX.phase(jst(2026, 12, 2, 8, 59)), (None, mk))
        self.assertEqual(NX.phase(jst(2026, 12, 2, 9, 0)), ("enter", mk))
        self.assertEqual(NX.phase(jst(2026, 12, 2, 9, 9)), ("enter", mk))
        self.assertEqual(NX.phase(jst(2026, 12, 2, 9, 10)), (None, mk))   # 過咗入場窗唔追
        self.assertEqual(NX.phase(jst(2026, 12, 2, 9, 52)), (None, mk))
        self.assertEqual(NX.phase(jst(2026, 12, 2, 9, 53)), ("exit", mk))
        self.assertEqual(NX.phase(jst(2026, 12, 3, 9, 0)), ("exit", mk))  # 交易日之後一律係出場
        self.assertEqual(NX.phase(jst(2026, 12, 1, 9, 0)), (None, mk))    # 第 1 個營業日唔做
        self.assertEqual(NX.phase(jst(2027, 1, 4, 9, 0)), (None, 2027 * 12))
        self.assertEqual(NX.phase(jst(2027, 1, 5, 9, 0)), ("enter", 2027 * 12))
        self.assertEqual(NX.phase(int(dt.datetime(2026, 12, 2, 0, 0, tzinfo=dt.timezone.utc).timestamp())), ("enter", mk))   # 東京 09:00＝UTC 00:00

    def test_next_trade_day(self):
        self.assertEqual(NX.next_trade_day(jst(2026, 11, 16, 12, 0)), D(2026, 12, 2))
        self.assertEqual(NX.next_trade_day(jst(2026, 12, 2, 8, 0)), D(2026, 12, 2))
        self.assertEqual(NX.next_trade_day(jst(2026, 12, 2, 9, 30)), D(2027, 1, 5))


class Live(unittest.TestCase):
    def setUp(self):
        import config
        import trend_live as T
        self.T, self.c = T, config
        self.old = (config.TREND_MAGIC, config.TREND_RULES, config.TREND_BOOKS, config.PRICE_DIGITS)
        config.TREND_MAGIC, config.TREND_RULES, config.TREND_BOOKS, config.PRICE_DIGITS = 947, ("nisafix",), (), 3

    def tearDown(self):
        c = self.c
        c.TREND_MAGIC, c.TREND_RULES, c.TREND_BOOKS, c.PRICE_DIGITS = self.old

    def _state(self, now):
        T = self.T; day = now // 86400
        return {**T.empty_state(), "d1": {str(day): {"o": 155.0, "h": 155.1, "l": 154.9, "c": 155.0, "t0": now - 30, "t1": now - 30}}}

    def test_enter_then_exit(self):
        T = self.T; now = jst(2026, 12, 2, 9, 1); st = self._state(now); days = T.days_of(st["d1"]); mk = 2026 * 12 + 11
        act, why = T.plan(st, days, None, 155.0, now, None, [])
        self.assertEqual(act[0], "open"); self.assertEqual((act[1]["rule"], act[1]["side"], act[1]["sl"], act[1]["period"]), ("nisafix", 1, 154.38, mk)); self.assertIn("做多", why)
        self.assertIsNone(T.plan(st, days, None, 155.0, now, "EA dry_run", [])[0])
        self.assertIsNone(T.plan({**st, "used": {"nisafix": mk}}, days, None, 155.0, now, None, [])[0])                 # 今個月已用
        self.assertIsNone(T.plan(st, days, None, 155.0, now, None, [{"id": "x"}])[0])                                   # 排緊指令
        early = jst(2026, 12, 2, 8, 58); self.assertIsNone(T.plan(self._state(early), days, None, 155.0, early, None, [])[0])
        late = jst(2026, 12, 2, 9, 11); self.assertIsNone(T.plan(self._state(late), days, None, 155.0, late, None, [])[0])
        d1 = jst(2026, 12, 1, 9, 1); self.assertIsNone(T.plan(self._state(d1), days, None, 155.0, d1, None, [])[0])       # 第 1 個營業日
        pos = {"rule": "nisafix", "side": 1, "sl": 154.38, "period": mk}; live = {"side": 1, "lots": 0.01, "entry": 155.0, "stop": 154.38}
        self.assertIsNone(T.plan({**st, "pos": pos}, days, live, 155.05, jst(2026, 12, 2, 9, 52), None, [])[0])
        self.assertEqual(T.plan({**st, "pos": pos}, days, live, 155.05, jst(2026, 12, 2, 9, 53), None, [])[0], ("close", "東京定盤前平"))
        self.assertEqual(T.plan({**st, "pos": pos}, days, live, 155.05, jst(2026, 12, 3, 0, 5), None, [])[0], ("close", "東京定盤前平"))
        self.assertEqual(T.plan({**st, "pos": pos}, days, live, 155.05, jst(2027, 1, 4, 9, 0), None, [])[0], ("close", "交易日已過，平"))
        self.assertIsNone(T.plan({**st, "pos": pos}, days, live, 155.05, jst(2026, 12, 2, 9, 54), None, [{"id": "x"}])[0])  # 平倉指令排緊唔重複

    def test_stale_bars_block(self):
        T = self.T; now = jst(2026, 12, 2, 9, 1); st = self._state(now); st["d1"][str(now // 86400)]["t1"] = now - 1000; days = T.days_of(st["d1"])
        act, why = T.plan(st, days, None, 155.0, now, None, []); self.assertIsNone(act); self.assertIn("唔新鮮", why)
        self.assertIn("nisafix", T.NAMES)


if __name__ == "__main__":
    unittest.main()
