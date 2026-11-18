"""[EA v0.44] discover 對照表：8 個服務 × 戶口（…63／…69／其他）× 有冇舊心跳，回嘅 magic 要「唔多唔少」。
服務 env 照 11-18 線上設定（趨勢簿 magic、戶口）；戶口用假號碼。純函數，唔連網、唔掂 GCS（read_json 用假）。
商品檢查（XAUUSD 圖唔會攞到白銀服務嘅 magic）喺 main.discover 做，見 tests/test_xau_discover.py。"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "xau"))
import config        # noqa: E402
import ea_registry as R  # noqa: E402

A63, A69, OTHER = "63000063", "69000069", "11111111"
NOW = 2_000_000_000.0
# 服務 → (趨勢簿 magic, 趨勢簿戶口, 呢個服務最近有心跳嘅（戶口, magic）)
SERVICES = {
    "zhuge-xau":     ([926, 944], A63, {A63: [921, 926, 944]}),
    "zhuge-xau-sig": ([933, 937, 939, 940, 942], A69, {A69: [931, 933, 937, 939, 940, 942]}),
    "zhuge-xag":     ([943], A63, {A63: [943]}),
    "zhuge-sp500":   ([945], A69, {A69: [945]}),
    "zhuge-uk100":   ([946], A69, {A69: [946]}),
    "zhuge-usdjpy":  ([947], A69, {A69: [947]}),
    "zhuge-hk50":    ([948], A69, {A69: [948]}),
    "zhuge-eurusd":  ([], A63, {A63: [922]}),
}


class Matrix(unittest.TestCase):
    def setUp(self):
        self.old = (config.TREND_LIVE, config.TREND_ACCOUNT, R.storage.read_json)

    def tearDown(self):
        config.TREND_LIVE, config.TREND_ACCOUNT, R.storage.read_json = self.old

    def run_svc(self, name, acct, with_seen=True):
        books, tacct, seen = SERVICES[name]
        config.TREND_LIVE, config.TREND_ACCOUNT = True, tacct
        data = {a: {str(m): NOW - 3600 for m in ms} for a, ms in seen.items()} if with_seen else {}
        R.storage.read_json = lambda f, d: data
        return R.magics_for({"account": acct}, books, NOW)

    def test_each_service_each_account(self):
        expect = {
            ("zhuge-xau", A63): [921, 926, 944], ("zhuge-xau-sig", A69): [931, 933, 937, 939, 940, 942],
            ("zhuge-xag", A63): [943], ("zhuge-sp500", A69): [945], ("zhuge-uk100", A69): [946],
            ("zhuge-usdjpy", A69): [947], ("zhuge-hk50", A69): [948], ("zhuge-eurusd", A63): [922]}
        for name in SERVICES:
            for acct in (A63, A69, OTHER):
                with self.subTest(service=name, account=acct):
                    self.assertEqual(self.run_svc(name, acct), expect.get((name, acct), []))

    def test_gold_per_account_union(self):
        """…63 XAUUSD 圖問兩個黃金服務：926、944（＋921 舊資料源）；…69 XAUUSD：933、937、939、940、942（＋931）。兩個戶口冇交叉。"""
        g63 = set(self.run_svc("zhuge-xau", A63)) | set(self.run_svc("zhuge-xau-sig", A63))
        g69 = set(self.run_svc("zhuge-xau", A69)) | set(self.run_svc("zhuge-xau-sig", A69))
        self.assertEqual(g63, {921, 926, 944}); self.assertEqual(g69, {931, 933, 937, 939, 940, 942}); self.assertFalse(g63 & g69)

    def test_new_book_without_heartbeat_comes_from_env(self):
        self.assertEqual(self.run_svc("zhuge-hk50", A69, with_seen=False), [948])           # 新簿未有圖：靠 env 都搵到 → 會報 unclaimed
        self.assertEqual(self.run_svc("zhuge-eurusd", A63, with_seen=False), [])           # 冇趨勢簿、冇心跳 → 空

    def test_trend_off_or_no_account(self):
        books, tacct, seen = SERVICES["zhuge-hk50"]
        R.storage.read_json = lambda f, d: {}
        config.TREND_LIVE, config.TREND_ACCOUNT = False, tacct
        self.assertEqual(R.magics_for({"account": A69}, books, NOW), [])
        config.TREND_LIVE, config.TREND_ACCOUNT = True, ""
        self.assertEqual(R.magics_for({"account": A69}, books, NOW), [])               # 冇設戶口：唔派趨勢簿（防 demo 搶真簿）
        self.assertEqual(R.magics_for({"account": ""}, books, NOW), [])

    def test_live_feed_split(self):
        """總指揮 #1081 🔴1：…69 XAUUSD → live＝933／937／939／940／942（xau-sig 趨勢簿），feed＝931；…63 → live 926／944，feed 921。"""
        old = config.EXECUTE
        try:
            config.EXECUTE = False
            for name, acct, live, feed in (("zhuge-xau-sig", A69, [933, 937, 939, 940, 942], [931]),
                                           ("zhuge-xau", A63, [926, 944], [921]), ("zhuge-hk50", A69, [948], [])):
                books, tacct, seen = SERVICES[name]
                config.TREND_LIVE, config.TREND_ACCOUNT = True, tacct
                data = {a: {str(m): NOW - 3600 for m in ms} for a, ms in seen.items()}
                R.storage.read_json = lambda f, d, data=data: data
                with self.subTest(service=name):
                    self.assertEqual(R.books_for({"account": acct}, books, NOW), (live, feed))
            config.TREND_LIVE = False                               # 趨勢簿關咗 → 全部降做 feed（唔會再派真倉）
            self.assertEqual(R.books_for({"account": A69}, [948], NOW), ([], [948]))
        finally:
            config.EXECUTE = old

    def test_books_for_storage_error_raises(self):
        def boom(f, d):
            raise RuntimeError("gcs down")
        R.storage.read_json = boom
        config.TREND_LIVE, config.TREND_ACCOUNT = True, A63
        with self.assertRaises(R.SeenUnavailable):
            R.books_for({"account": A63}, [926, 944], NOW)

    def test_seen_expiry_and_storage_error(self):
        config.TREND_LIVE, config.TREND_ACCOUNT = True, A63
        R.storage.read_json = lambda f, d: {A63: {"921": NOW - 8 * 86400, "926": NOW - 60}}
        self.assertEqual(R.magics_for({"account": A63}, [], NOW), [926])

        def boom(f, d):
            raise RuntimeError("gcs down")
        R.storage.read_json = boom
        self.assertEqual(R.magics_for({"account": A63}, [926, 944], NOW), [926, 944])      # GCS 讀唔到：至少趨勢簿照回


if __name__ == "__main__":
    unittest.main()
