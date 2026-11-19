"""[IDEAS #1312／#11112，使用者 11-18「改942」] 942 加倉：觸發、只加一次、主倉止蝕後加倉一齊平、重啟唔重複加、舊倉唔追溯、EA 指令帶 add=1。
唔連網、唔掂 GCS（_decide 用假 main）。"""
import os
import sys
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "xau"))
import config            # noqa: E402
import executor          # noqa: E402
import trend_d1rules as D1R  # noqa: E402
import trend_live as T   # noqa: E402

DAY0 = 20700


def mkdays(n=40, start=4000.0, step=0.0, rng=20.0, last_close=None):
    out = []
    for k in range(n):
        c = start + step * k
        out.append((DAY0 + k, {"o": c, "h": c + rng / 2, "l": c - rng / 2, "c": c}))
    if last_close is not None:                     # 最後一根「已完成」日（倒數第二根）收市
        d, r = out[-2]
        out[-2] = (d, {**r, "c": last_close, "h": max(r["h"], last_close)})
    return out


class FakeM:
    def __init__(self):
        self.logs = []; self.notify = types.SimpleNamespace(tg_send=lambda *a, **k: None)

    def load_control(self):
        return {"mode": "RUN"}

    def log_event(self, msg, **k):
        self.logs.append(msg)


class Base(unittest.TestCase):
    def setUp(self):
        self.old = (config.TREND_MAGIC, config.TREND_RULES, config.TREND_BOOKS, getattr(config, "TREND_ADDON", {}), config.TREND_LIVE, config.PRICE_DIGITS)
        config.TREND_MAGIC, config.TREND_RULES, config.TREND_BOOKS, config.TREND_ADDON, config.TREND_LIVE, config.PRICE_DIGITS = 942, ("td",), (), {942: 1.0}, True, 2

    def tearDown(self):
        config.TREND_MAGIC, config.TREND_RULES, config.TREND_BOOKS, config.TREND_ADDON, config.TREND_LIVE, config.PRICE_DIGITS = self.old

    def pos_state(self, **kw):
        return {**T.empty_state(), "pos": {"rule": "td", "side": 1, "sl": 3940.0, "period": DAY0 + 30, "ts": 0, "atr": 20.0, "ticket": 111, **kw}}


class Config(unittest.TestCase):
    def test_parse_and_enqueue(self):
        st = {}
        txt = executor.enqueue(st, "OPEN_LONG", 3900.0, None, 1000.0, "wabc1234", lots=0.01, magic=942, add=True)
        self.assertIn("|add=1|id=", txt)
        self.assertNotIn("add=1", executor.enqueue({}, "OPEN_LONG", 3900.0, None, 1000.0, "wabc1235", lots=0.01, magic=942))


class Plan(Base):
    def test_trigger_and_sl(self):
        days = mkdays(last_close=4021.0)            # 入場 4000、ATR 20 → 收市 ≥ 4020 觸發
        sig, why = T.addon_plan(self.pos_state(), days, [{"ticket": 111, "entry": 4000.0, "lots": 0.02}], 4022.0, None, False)
        self.assertIsNotNone(sig, why)
        risk = max(3 * D1R.atr(days[:-1])[-1], D1R.floor(days[:-1], config.TREND_MIN_SL_ABS))
        self.assertEqual((sig["side"], sig["sl"], sig["addon"]), (1, round(4022.0 - risk, 2), True))

    def test_not_yet(self):
        sig, why = T.addon_plan(self.pos_state(), mkdays(last_close=4019.0), [{"ticket": 111, "entry": 4000.0, "lots": 0.01}], 4019.0, None, False)
        self.assertIsNone(sig); self.assertIn("未到加倉位", why)

    def test_short_side(self):
        st = self.pos_state(side=-1, sl=4060.0)
        days = mkdays(start=4000.0, last_close=3979.0)
        sig, _ = T.addon_plan(st, days, [{"ticket": 111, "entry": 4000.0, "lots": 0.01}], 3978.0, None, False)
        self.assertEqual(sig["side"], -1); self.assertGreater(sig["sl"], 3978.0)

    def test_guards(self):
        days = mkdays(last_close=4030.0); one = [{"ticket": 111, "entry": 4000.0, "lots": 0.01}]
        for st, ps, block, pend in ((self.pos_state(addon="sent"), one, None, False), (self.pos_state(addon="filled"), one, None, False),
                                    (self.pos_state(addon="rejected"), one, None, False), (self.pos_state(), one * 2, None, False),
                                    (self.pos_state(), one, "control＝PAUSE", False), (self.pos_state(), one, None, True)):
            self.assertIsNone(T.addon_plan(st, days, ps, 4030.0, block, pend)[0])
        old = self.pos_state(); old["pos"].pop("atr")                           # 部署前開嘅舊倉：唔追溯
        sig, why = T.addon_plan(old, days, one, 4030.0, None, False); self.assertIsNone(sig); self.assertIn("舊倉", why)
        config.TREND_ADDON = {}                                                 # 冇設 env：完全唔加
        self.assertEqual(T.addon_plan(self.pos_state(), days, one, 4030.0, None, False), (None, ""))

    def test_entry_day_must_complete(self):
        st = self.pos_state(period=DAY0 + 38)                                   # 訊號日＝最後一根已完成 → 未有入場後完成嘅日
        self.assertIsNone(T.addon_plan(st, mkdays(last_close=4030.0), [{"ticket": 111, "entry": 4000.0, "lots": 0.01}], 4030.0, None, False)[0])

    def test_orphan(self):
        st = self.pos_state(addon="filled", addon_ticket=222)
        self.assertEqual(T.addon_orphan(st, [{"ticket": 222}]), "主倉已平，加倉一齊平")
        self.assertIsNone(T.addon_orphan(st, [{"ticket": 111}]))
        self.assertIsNone(T.addon_orphan(st, [{"ticket": 111}, {"ticket": 222}]))
        self.assertIsNone(T.addon_orphan(self.pos_state(addon="sent"), [{"ticket": 222}]))


class Decide(Base):
    def acct(self, ps):
        return {"positions": ps, "trade_allowed": {"a": True}, "dry_run": False, "daily_pnl": 0.0, "equity": 30000.0}

    def run_decide(self, st, ps, price, now=10**9):
        days = mkdays(last_close=st.pop("_close", 4030.0))
        st["d1"] = {str(d): {**r, "t0": d * 86400, "t1": d * 86400 + 3600} for d, r in days}
        m = FakeM()
        with T.use(T.books()[0]):
            why = T._decide(m, st, self.acct(ps), (ps or [None])[0], price, now)
        return why, m

    def test_add_once_then_no_repeat_after_restart(self):
        st = self.pos_state(); ps = [{"ticket": 111, "entry": 4000.0, "lots": 0.02}]
        orig = T.plan
        T.plan = lambda *a, **k: (None, "有倉（SL 伺服器端；到期平）")         # 隔離：只測加倉分支
        try:
            why, m = self.run_decide(st, ps, 4031.0)
            self.assertIn("加倉 0.02 手", why)
            cmds = [c["text"] for c in st["pending_cmds"]]
            self.assertEqual(len(cmds), 1); self.assertIn("|add=1|", cmds[0]); self.assertIn("|0.02|", cmds[0]); self.assertIn("magic=942", cmds[0])
            self.assertEqual(st["pos"]["addon"], "sent"); self.assertEqual(st["orders"][-1]["kind"], "add")
            st["pending_cmds"] = []                                             # 重啟後（指令已送出）：state 有 addon＝sent → 唔再加
            why2, _ = self.run_decide(st, ps, 4035.0, now=10**9 + 60)
            self.assertNotIn("加倉 0", why2); self.assertEqual(st.get("pending_cmds"), [])
            st["pos"]["addon"] = "filled"; st["pos"]["addon_ticket"] = 222
            why3, _ = self.run_decide(st, ps + [{"ticket": 222, "entry": 4031.0, "lots": 0.02}], 4040.0, now=10**9 + 120)
            self.assertNotIn("加倉 0", why3); self.assertEqual(st.get("pending_cmds"), [])
        finally:
            T.plan = orig

    def test_orphan_close_and_addon_stopped(self):
        st = self.pos_state(addon="filled", addon_ticket=222)
        why, _ = self.run_decide(st, [{"ticket": 222, "entry": 4031.0, "lots": 0.02}], 4010.0)
        self.assertIn("主倉已平", why); self.assertIn("close|all|magic=942", st["pending_cmds"][-1]["text"])
        st2 = self.pos_state(addon="filled", addon_ticket=222)
        orig = T.plan
        T.plan = lambda *a, **k: (None, "有倉")
        try:
            self.run_decide(st2, [{"ticket": 111, "entry": 4000.0, "lots": 0.02}], 4010.0)
        finally:
            T.plan = orig
        self.assertEqual(st2["pos"]["addon"], "closed"); self.assertFalse(st2.get("pending_cmds"))

    def test_open_records_atr(self):
        st = T.empty_state()
        orig = T.plan
        T.plan = lambda *a, **k: (("open", {"rule": "td", "side": 1, "sl": 3940.0, "period": DAY0 + 38}), "td 訊號")
        try:
            self.run_decide(st, [], 4000.0)
        finally:
            T.plan = orig
        self.assertAlmostEqual(st["pos"]["atr"], round(D1R.atr(mkdays(last_close=4030.0)[:-1])[-1], 4), places=3)
        self.assertNotIn("add=1", st["pending_cmds"][-1]["text"])

    def test_exit_closes_all(self):
        st = self.pos_state(addon="filled", addon_ticket=222)
        orig = T.plan
        T.plan = lambda *a, **k: (("close", "收市穿 20 日相反極端／穿返 SMA200"), "x")
        try:
            why, _ = self.run_decide(st, [{"ticket": 111, "entry": 4000.0, "lots": 0.02}, {"ticket": 222, "entry": 4031.0, "lots": 0.02}], 3990.0)
        finally:
            T.plan = orig
        self.assertIn("平倉", why); self.assertIn("close|all|magic=942", st["pending_cmds"][-1]["text"])


if __name__ == "__main__":
    unittest.main()
