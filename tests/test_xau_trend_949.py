"""[IDEAS #1113，使用者 11-20「直接用 0.01 手開真實倉」] 949 lvbrk 做 zhuge-xau 額外簿：設定解析、固定 0.01 手、冷啟動日線夠用。
純計算（唔掂 GCS）。線上 env 建議：XAU_TREND_BOOKS=944:h4macd,949:lvbrk、XAU_TREND_FIXED_MAGICS=944,949。"""
import datetime as dt
import os
import sys
import unittest

os.environ.update(WEBHOOK_SECRET_TOKEN="tok", XAU_EXECUTE="0")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "xau"))
import config          # noqa: E402
import trend_d1_seed   # noqa: E402
import trend_live as T  # noqa: E402

KEYS = ("TREND_MAGIC", "TREND_RULES", "TREND_BOOKS", "TREND_FIXED_MAGICS", "TREND_COMPOUND", "TREND_COMPOUND_UNIT_HKD",
        "TREND_COMPOUND_MAX_LOTS", "TREND_COMPOUND_MODE", "TREND_LOTS", "TREND_MAX_LOTS", "TREND_LOTS_BY_MAGIC")


class Book949(unittest.TestCase):
    def setUp(self):
        self.saved = {k: getattr(config, k) for k in KEYS}
        config.TREND_MAGIC, config.TREND_RULES = 926, ("tdflip",)               # 照 zhuge-xau 線上設定
        config.TREND_BOOKS = ("944:h4macd", "949:lvbrk")
        config.TREND_FIXED_MAGICS = (944, 949)
        config.TREND_COMPOUND, config.TREND_COMPOUND_MODE, config.TREND_COMPOUND_UNIT_HKD, config.TREND_COMPOUND_MAX_LOTS = True, "sym", 20600.0, 0.05
        config.TREND_LOTS, config.TREND_MAX_LOTS = 0.01, 0.01
        config.TREND_LOTS_BY_MAGIC = {}

    def tearDown(self):
        for k, v in self.saved.items():
            setattr(config, k, v)

    def test_books_parse(self):
        got = {b.magic: (b.rules, b.state_file) for b in T.books()}
        self.assertEqual(set(got), {926, 944, 949})
        self.assertEqual(got[949][0], ("lvbrk",))
        self.assertTrue(got[949][1].endswith("trend/949/state.json"))           # 獨立狀態，唔郁 926／944
        self.assertEqual(got[926][0], ("tdflip",))                              # 主簿規則唔變

    def test_fixed_lots_not_compound(self):
        rich = {"equity": 1_000_000.0}
        with T.use(T.book_for(949)):
            self.assertEqual(T.lots(rich), 0.01)
        with T.use(T.book_for(926)):
            self.assertEqual(T.lots(rich), 0.05)                                 # 926 照跟複利（對照）

    def test_lots_by_magic_only_949(self):
        """[11-20 使用者揀 0.05 手，只限 949] XAU_TREND_LOTS_BY_MAGIC=949:0.05：949 用 0.05；944 照 0.01；926 照跟複利。"""
        config.TREND_LOTS_BY_MAGIC = config._lots_by_magic("949:0.05")
        rich, poor = {"equity": 1_000_000.0}, {"equity": 100.0}
        with T.use(T.book_for(949)):
            self.assertEqual(T.lots(rich), 0.05)
            self.assertEqual(T.lots(poor), 0.05)                                 # 唔跟權益
            self.assertEqual(T.lots(), 0.05)
        with T.use(T.book_for(944)):
            self.assertEqual(T.lots(rich), 0.01)
        with T.use(T.book_for(926)):
            self.assertEqual(T.lots(rich), 0.05)                                 # 複利封頂 0.05（巧合同數）
            self.assertEqual(T.lots({"equity": 30000.0}), 0.01)                  # 複利照計：權益細就 0.01

    def test_lots_by_magic_parse(self):
        p = config._lots_by_magic
        self.assertEqual(p("949:0.05"), {949: 0.05})
        self.assertEqual(p(" 949:0.05 , 950:0.02 "), {949: 0.05, 950: 0.02})
        self.assertEqual(p(""), {})
        self.assertEqual(p("949:0.5,950:0,abc:0.01,951:x,952"), {})              # > 0.10、0、壞格式全部略過

    def test_cold_start_days_enough(self):
        """新簿冇自己日線：用種子＋最近 10 日 M1 補。lvbrk 要 ≥ 264 日；種子要去到上線前 10 日內，唔係就有窿。"""
        keys = sorted(int(k) for k in trend_d1_seed.SEED)
        self.assertGreaterEqual(len(keys), 264 + 20)
        last = dt.datetime.fromtimestamp(keys[-1] * 86400, dt.timezone.utc).date()
        self.assertGreaterEqual(last, dt.date(2026, 11, 18))
        gaps = [b - a for a, b in zip(keys[-60:], keys[-59:])]
        self.assertLessEqual(max(gaps), 3)                                      # 最近 60 日最多隔一個週末

    def test_signal_runs_on_seed(self):
        """用種子日線＋一根假「今日」K 線（穿 20 日高）：lvbrk 會判（ATR 唔低就 None，都唔可以因為日數唔夠出錯）。"""
        days = sorted(((int(k), v) for k, v in trend_d1_seed.SEED.items()), key=lambda x: x[0])
        days = [(k, {"o": v["o"], "h": v["h"], "l": v["l"], "c": v["c"]}) for k, v in days]
        today = days[-1][0] + 1
        hi = max(r["h"] for _, r in days[-20:])
        days.append((today, {"o": hi - 1, "h": hi + 5, "l": hi - 2, "c": hi + 4}))
        out = T.lvbrk_signal(days, today, {})
        self.assertTrue(out is None or (out["rule"] == "lvbrk" and out["side"] == 1 and out["sl"] < hi))

    def test_stop_rule_registered(self):
        import page
        self.assertEqual(page.TREND_STOP["lvbrk"], (-5.0, 12, 0.8, 6))


if __name__ == "__main__":
    unittest.main()
