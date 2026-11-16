"""[11-16] 人手平倉（成交 magic 0、EA 累計已實現冇變）→ 成交簿用心跳價估（總指揮同意嘅 A 方案）。唔連網、唔掂 GCS。"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "xau"))
import config      # noqa: E402
import live_book   # noqa: E402

POS = {"ticket": 523345424, "side": -1, "lots": 0.01, "entry": 3990.75, "stop": 4241.10, "target": None, "opened_ts": 1794444956.0}


class ManualClose(unittest.TestCase):
    def setUp(self):
        self.old = (config.CONTRACT_SIZE, config.HKD_PER_USD, config.QUOTE_PER_USD, config.PRICE_DIGITS)
        config.CONTRACT_SIZE, config.HKD_PER_USD, config.QUOTE_PER_USD, config.PRICE_DIGITS = 100.0, 7.8, 1.0, 2

    def tearDown(self):
        config.CONTRACT_SIZE, config.HKD_PER_USD, config.QUOTE_PER_USD, config.PRICE_DIGITS = self.old

    def _closed(self, realized_after):
        st = {"book_ref": -564.58, "book_open": dict(POS)}
        out = live_book.track(st, dict(POS), None, realized_after, now=1794834079.0)
        self.assertEqual(len(out), 1); return st, out[0]

    def test_manual_close_estimated(self):
        """11-16 真實個案：926 SELL 0.01 @3990.75、SL 4241.10，使用者人手平，EA 已實現冇變 → 用心跳價 3870.35 估 +0.48R。"""
        st, t = self._closed(-564.58)
        self.assertEqual((t["pnl_hkd"], t["exit_est"], t["r"]), (0.0, 3990.75, -0.0))            # 修之前嘅記法
        f = live_book.manual_fix(t, 3870.35, ours_closed=False)
        self.assertTrue(f["manual"] and f["est"]); self.assertNotIn("sl_est", f)
        self.assertEqual(f["exit_est"], 3870.35); self.assertAlmostEqual(f["pnl_hkd"], 939.12, places=2); self.assertEqual(f["r"], 0.48)
        self.assertEqual(f["ticket"], POS["ticket"]); self.assertIs(st["book"][-1], t)             # 呼叫方負責換入 book

    def test_server_stop_not_mistaken_for_manual(self):
        """伺服器端止蝕但 realized 未變：心跳價已到止損附近／穿過 → 用止損價估、唔標人手。"""
        _, t = self._closed(-564.58)
        for px in (4245.0, 4241.10, 4220.0):                                                      # 穿過、啱啱到、差 21 美元（< 0.1×250）
            f = live_book.manual_fix(t, px, ours_closed=False)
            self.assertTrue(f.get("sl_est") and f["est"]); self.assertNotIn("manual", f)
            self.assertEqual(f["exit_est"], 4241.10); self.assertEqual(f["r"], -1.0); self.assertAlmostEqual(f["pnl_hkd"], -1952.73, places=2)
        self.assertTrue(live_book.manual_fix(t, 4200.0, ours_closed=False).get("manual"))          # 離止損 41 美元（> 0.1×250）＝人手

    def test_our_close_and_normal_close_untouched(self):
        _, t = self._closed(-564.58)
        self.assertIs(live_book.manual_fix(t, 3870.35, ours_closed=True), t)                       # 我哋發嘅平倉指令：唔估
        _, t2 = self._closed(-564.58 + 939.12)                                                    # EA 有回報損益：照舊
        self.assertEqual(t2["pnl_hkd"], 939.12); self.assertIs(live_book.manual_fix(t2, 3900.0, ours_closed=False), t2)
        self.assertIs(live_book.manual_fix(t, None, ours_closed=False), t)                         # 冇心跳價：唔估
        u = {**t, "unseen": True}; self.assertIs(live_book.manual_fix(u, 3870.35, ours_closed=False), u)

    def test_long_side(self):
        rec = {"ticket": 1, "side": 1, "lots": 0.02, "entry": 4000.0, "stop0": 3900.0, "pnl_hkd": 0.0, "r": 0.0, "exit_est": 4000.0}
        f = live_book.manual_fix(rec, 4050.0, ours_closed=False)
        self.assertEqual((f["exit_est"], f["r"], f["pnl_hkd"], f.get("manual")), (4050.0, 0.5, 780.0, True))
        self.assertTrue(live_book.manual_fix(rec, 3905.0, ours_closed=False).get("sl_est"))


if __name__ == "__main__":
    unittest.main()
