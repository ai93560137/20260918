"""[R381] 龍飛陣真倉唔當人手：risk_report.longfei_real_qty／split_longfei、auto_risk.add_to_loser。"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tradingview"), str(ROOT / "gcp_ib")]
import risk_report as rr  # noqa: E402


def main():
    d = Path(tempfile.mkdtemp())
    (d / "ai_trader_real_MHI").mkdir()
    (d / "ai_trader_real_MHI" / "state.json").write_text(json.dumps({"pos": {"code": "HK.MHI2611", "side": -1, "qty": 1}}))
    (d / "ai_trader_real_X").mkdir()
    (d / "ai_trader_real_X" / "state.json").write_text("{壞檔")
    os.environ["LONGFEI_REAL_STATE_GLOB"] = str(d / "ai_trader_real_*" / "state.json")
    assert rr.longfei_real_qty() == {"HK.MHI2611": -1.0}
    assert rr.split_longfei("HK.MHI2611", -1, {"HK.MHI2611": -1}) == -1      # 11-17：全部係龍飛
    assert rr.split_longfei("HK.MHI2611", -2, {"HK.MHI2611": -1}) == -1      # 一張龍飛＋一張人手
    assert rr.split_longfei("HK.MHI2611", -1, {"HK.MHI2611": -3}) == -1      # 龍飛狀態舊咗都唔會多計
    assert rr.split_longfei("HK.MHI2611", 1, {"HK.MHI2611": -1}) == 0        # 方向唔同 → 唔認
    assert rr.split_longfei("HK.HSI2611", -1, {"HK.MHI2611": -1}) == 0
    import auto_risk
    st = d / "rule.json"
    rows = [{"source": "positions", "code": "HK.MHI2611", "qty": -1.0, "futu_pl": -100}]
    assert auto_risk.add_to_loser(rows, st) == {}
    rows[0]["qty"] = -2.0                                                    # 人手開第一張：唔係加注
    assert auto_risk.add_to_loser(rows, st) == {}
    rows[0]["qty"] = -3.0                                                    # 人手蝕緊再加 → 守則①
    assert "rule1:HK.MHI2611" in auto_risk.add_to_loser(rows, st)
    print("ok")


if __name__ == "__main__":
    main()
