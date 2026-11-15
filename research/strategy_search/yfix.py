"""Yahoo 日線快取嘅期貨（=F）日期修正。
問題（11-15 發現）：`fetch_yahoo_daily.py` 用「時間戳＋而家嘅 gmtoffset」計交易所當地日期。期貨日線時間戳係紐約 00:00；冬令時間下載時 gmtoffset＝−5 小時，
但夏令時間嗰啲日子嘅時間戳係 04:00 UTC，減 5 小時就變咗前一日 23:00 → **夏令時間月份嘅期貨日線全部標早咗一日**（星期一嘅 K 線標成星期日）。
指數（^GSPC 等，時間戳係開市 09:30）同 ETF 唔受影響。修正：標籤日＋1 日如果落喺美東夏令時間，就用＋1 日。
核對：ZN=F 日回報同 FRED 10 年期孳息變動相關 0.38 → 修正後 0.92。"""
import numpy as np
import pandas as pd


def fix(s):
    """s：以標籤日做 index 嘅 Series／DataFrame（期貨 =F）。回傳修正日期後嘅版本。"""
    if not (pd.DatetimeIndex(s.index).dayofweek == 6).any():      # 冇星期日標籤＝呢個快取冇呢個問題（例如夏令時間下載），唔郁
        return s
    t = pd.DatetimeIndex(s.index).normalize() + pd.Timedelta(days=1)
    off = np.array([x.utcoffset().total_seconds() for x in t.tz_localize("America/New_York", ambiguous=True, nonexistent="shift_forward")])
    out = s.copy(); out.index = pd.DatetimeIndex(np.where(off == -14400, t, pd.DatetimeIndex(s.index).normalize()))
    return out[~out.index.duplicated(keep="last")].sort_index()
