"""📟 quote_tg.py：時段、指令、句子格式（唔連網、唔連 OpenD）。"""
import os, sys, tempfile, unittest
from datetime import datetime
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "gcp_ib", "vm_futu"))
import quote_tg as q  # noqa: E402

HKT = q.HKT


class T(unittest.TestCase):
    def test_windows_cross_midnight(self):
        w = q.parse_windows("09:15-12:00，21:30-00:30")
        days = q.parse_days("1-5")
        fri = datetime(2026, 11, 20, 23, 0, tzinfo=HKT)          # 星期五
        self.assertTrue(q.in_window(fri, w, days))
        sat_early = datetime(2026, 11, 21, 0, 10, tzinfo=HKT)   # 星期六凌晨＝星期五夜段
        self.assertTrue(q.in_window(sat_early, w, days))
        self.assertFalse(q.in_window(datetime(2026, 11, 21, 10, 0, tzinfo=HKT), w, days))
        self.assertFalse(q.in_window(datetime(2026, 11, 20, 12, 0, tzinfo=HKT), w, days))
        mon_early = datetime(2026, 11, 23, 0, 10, tzinfo=HKT)   # 星期一凌晨＝星期日夜段
        self.assertFalse(q.in_window(mon_early, w, days))

    def test_days(self):
        self.assertEqual(q.parse_days("6-1"), {6, 7, 1})
        self.assertEqual(q.parse_days("1-7"), set(range(1, 8)))
        with self.assertRaises(ValueError):
            q.parse_days("8")

    def test_commands(self):
        st = {}
        self.assertIn("已關", q.handle_command("/關", st))
        self.assertFalse(q.settings(st)["enabled"])
        self.assertIn("唔係落單", q.handle_command("/開", st))
        q.handle_command("/時間 21:30-23:00", st)
        self.assertEqual(q.settings(st)["windows"], "21:30-23:00")
        self.assertIn("格式唔啱", q.handle_command("/時間 25:00-26:00", st))
        q.handle_command("/間隔 5", st)
        self.assertEqual(q.settings(st)["every"], 5)
        self.assertIsNone(q.handle_command("/報價", st))
        self.assertTrue(st["force"])
        q.handle_command("/重設", st)
        self.assertEqual(q.settings(st)["every"], 1)
        self.assertIsNone(q.handle_command("隨便講嘢", st))

    def test_sentence(self):
        s = q.sentence(["HSI", "ES", "NQ"], {"HSI": (23412.0, 23377.0), "ES": (7401.25, 7413.5)})
        self.assertEqual(s, "恒指期貨 23,412，升 35。標普期貨 7,401，跌 12。納指期貨暫時冇報價。美期延遲約十分鐘。")
        self.assertNotIn("延遲", q.sentence(["HSI"], {"HSI": (100.0, 100.0)}))

    def test_moved_enough(self):
        self.assertTrue(q.moved_enough({"HSI": (100, 0)}, {}, 20))
        self.assertFalse(q.moved_enough({"HSI": (110, 0)}, {"HSI": 100}, 20))
        self.assertTrue(q.moved_enough({"HSI": (125, 0)}, {"HSI": 100}, 20))

    def test_main_sends_once_in_window(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(q, "STATE_PATH", os.path.join(d, "s.json")), \
                mock.patch.dict(os.environ, {"QUOTE_TG_BOT_TOKEN": "x", "QUOTE_TG_CHAT_ID": "42"}), \
                mock.patch.object(q, "tg", return_value={"result": []}), \
                mock.patch.object(q, "get_quotes", return_value={"HSI": (23412.0, 23377.0)}), \
                mock.patch.object(q, "send") as send:
            q.main(datetime(2026, 11, 20, 22, 0, tzinfo=HKT))
            self.assertIn("唔係落單", send.call_args[0][2])
            q.main(datetime(2026, 11, 20, 22, 1, tzinfo=HKT))
            self.assertNotIn("唔係落單", send.call_args[0][2])
            send.reset_mock()
            q.main(datetime(2026, 11, 20, 18, 0, tzinfo=HKT))   # 時段外
            send.assert_not_called()

    def test_force_no_quotes_replies(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(q, "STATE_PATH", os.path.join(d, "s.json")), \
                mock.patch.dict(os.environ, {"QUOTE_TG_BOT_TOKEN": "x", "QUOTE_TG_CHAT_ID": "42"}), \
                mock.patch.object(q, "tg", return_value={"result": [
                    {"update_id": 1, "message": {"chat": {"id": 42}, "text": "/報價"}}]}), \
                mock.patch.object(q, "get_quotes", return_value={}), \
                mock.patch.object(q, "send") as send:
            q.main(datetime(2026, 11, 20, 6, 0, tzinfo=HKT))
            self.assertIn("暫時攞唔到", send.call_args[0][2])

    def test_no_token_noop(self):
        with mock.patch.dict(os.environ, {"QUOTE_TG_BOT_TOKEN": "", "QUOTE_TG_CHAT_ID": ""}):
            self.assertEqual(q.main(), 0)


if __name__ == "__main__":
    unittest.main()
