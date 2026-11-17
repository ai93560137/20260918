"""[IDEAS #1638／#1738，使用者 11-17「用 CFD，4 手，自動落單，蝕 10% 就停」] 內地休市期間做多恒指 CFD（純計算，冇 I/O）。
規則 hkhol：內地（上交所）休市而香港開市嘅連續交易日＝一段；休市前最後一個香港交易日收市前 10 分鐘買，最後一個休市日收市前 10 分鐘平，
唔可以揸過內地重開日。一段一次、一次一張、只做多。回測（research/strategy_search/fund_1638.py、hkholcfd_1738.py）：122 段每段淨約 +0.66%（t 2.85，樣本內）。

日曆只用寫死喺呢度嘅官方表（港交所休市日、上交所休市日），**唔靠行情數據推**——數據遲到會當咗係休市（#1723／#11018 出過假休市日）。
嗰年未填表 → 嗰年唔做（phase 回 None）。每年官方公佈後（國務院放假安排＋上交所休市公告、香港政府公眾假期）加一年，PR 審過先部署。"""
import datetime as dt

NAMES = {"hkhol": "內地休市做多港股（#1638）"}
RULES = tuple(NAMES)
HKT = dt.timezone(dt.timedelta(hours=8))
CLOSE_MIN, HALF_CLOSE_MIN = 16 * 60, 12 * 60      # 香港全日市 16:00 收、半日市 12:00 收
LEAD = 10                                         # 收市前 10 分鐘入／出（15:50–16:00；半日市 11:50–12:00）


def _d(y, s):
    return {dt.date(y, int(x[:2]), int(x[3:])) for x in s.split()}


# 平日休市日（星期六日唔使寫）。2025、2026 用恒指／上證日線逐日對過（tests/test_xau_trend_hkhol.py）；2026 年 12 月按香港公眾假期表。
HK_CLOSED = {
    2025: _d(2025, "01-01 01-29 01-30 01-31 04-04 04-18 04-21 05-01 05-05 07-01 10-01 10-07 10-29 12-25 12-26"),
    2026: _d(2026, "01-01 02-17 02-18 02-19 04-03 04-06 04-07 05-01 05-25 06-19 07-01 10-01 10-19 12-25"),
    # [11-18] 2027 香港公眾假期（政府 2026-05-15 憲報；17 日）嘅平日：元旦、年初三 2-8、年初四補假 2-9、耶穌受難節 3-26、復活節星期一 3-29、
    # 清明 4-5、佛誕 5-13、端午 6-9、回歸 7-1、中秋翌日 9-16、國慶 10-1、重陽 10-8、聖誕後第一個平日 12-27（年初一 2-6、受難節翌日 3-27、勞動節 5-1、聖誕 12-25 係星期六）
    2027: _d(2027, "01-01 02-08 02-09 03-26 03-29 04-05 05-13 06-09 07-01 09-16 10-01 10-08 12-27"),
}
SSE_CLOSED = {
    2025: _d(2025, "01-01 01-28 01-29 01-30 01-31 02-03 02-04 04-04 05-01 05-02 05-05 06-02 10-01 10-02 10-03 10-06 10-07 10-08"),
    2026: _d(2026, "01-01 01-02 02-16 02-17 02-18 02-19 02-20 02-23 04-06 05-01 05-04 05-05 06-19 09-25 10-01 10-02 10-05 10-06 10-07"),
    # [11-18] 2027 按國務院辦公廳 2026-11-05《關於 2027 年部分節假日安排的通知》（國辦發明電〔2026〕10 號）嘅平日放假日：
    # 元旦 1-1；春節 2-5～2-13；清明 4-3～4-5；勞動節 5-1～5-5；端午 6-9；中秋 9-15；國慶 10-1～10-7（調休上班日係週末，交易所照休）
    2027: _d(2027, "01-01 02-05 02-08 02-09 02-10 02-11 02-12 04-05 05-03 05-04 05-05 06-09 09-15 10-01 10-04 10-05 10-06 10-07"),
}
HK_HALF = {                                       # 香港半日市（農曆年三十、聖誕前夕、除夕，如果係交易日）
    2025: _d(2025, "01-28 12-24 12-31"),
    2026: _d(2026, "02-16 12-24 12-31"),
    2027: _d(2027, "02-05 12-24 12-31"),             # 年三十 2-5（五）、聖誕前夕 12-24（五）、除夕 12-31（五）
}


def ready(y):
    return y in HK_CLOSED and y in SSE_CLOSED and y in HK_HALF


def hk_days(y):
    """嗰年香港交易日（要 ready）。"""
    d, out = dt.date(y, 1, 1), []
    while d.year == y:
        if d.weekday() < 5 and d not in HK_CLOSED[y]:
            out.append(d)
        d += dt.timedelta(days=1)
    return out


def segments(y):
    """→ [(入場日, 出場日, 段內日數)]：入場日＝段前最後一個香港交易日；出場日＝段內最後一日。跨年（入場日喺上一年）要上一年都有表。"""
    if not ready(y):
        return []
    days = (hk_days(y - 1) if ready(y - 1) else []) + hk_days(y)
    closed = SSE_CLOSED[y] | (SSE_CLOSED[y - 1] if ready(y - 1) else set())
    out, i = [], 0
    while i < len(days):
        if days[i] in closed:
            j = i
            while j + 1 < len(days) and days[j + 1] in closed:
                j += 1
            if i > 0 and days[j].year == y and j + 1 < len(days):      # 冇入場日（年頭第一日而上一年冇表）或者未見到重開日（年尾跨年）就唔做
                out.append((days[i - 1], days[j], j - i + 1))
            i = j + 1
        else:
            i += 1
    return out


def close_min(d):
    return HALF_CLOSE_MIN if d in HK_HALF.get(d.year, ()) else CLOSE_MIN


def _now(now_ts):
    t = dt.datetime.fromtimestamp(int(now_ts), HKT); return t.date(), t.hour * 60 + t.minute


def enter_key(now_ts, lead=LEAD):
    """而家係咪某一段嘅入場窗口（入場日收市前 lead 分鐘內）→ 段 key（出場日 ordinal）或 None。"""
    d, mins = _now(now_ts)
    for y in (d.year, d.year + 1):
        for ent, ext, _ in segments(y):
            if ent == d and close_min(d) - lead <= mins < close_min(d):
                return ext.toordinal()
    return None


def exit_due(period, now_ts, lead=LEAD):
    """持倉（period＝出場日 ordinal）應唔應該平：出場日收市前 lead 分鐘起、或者已過出場日。唔靠日曆表（表畀人刪咗都平到）。"""
    d, mins = _now(now_ts); ext = dt.date.fromordinal(int(period))
    if d > ext:
        return "已過最後休市日，即平"
    if d == ext and mins >= close_min(d) - lead:
        return "最後休市日收市前平"
    return None


def next_segment(now_ts):
    """下一段（入場日未過）→ (入場日, 出場日, 日數) 或 None（未有表）。"""
    d, mins = _now(now_ts)
    for y in (d.year, d.year + 1):
        for seg in segments(y):
            if seg[0] > d or (seg[0] == d and mins < close_min(d)):
                return seg
    return None


def stats(book):
    """成交簿 → (段數, 累計淨回報佔名義值比例)。每段回報＝方向 ×（出場 − 入場）÷ 入場。"""
    n, tot = 0, 0.0
    for b in book or []:
        try:
            e, x, s = float(b["entry"]), float(b["exit_est"]), int(b.get("side") or 1)
        except (KeyError, TypeError, ValueError):
            continue
        if e > 0:
            n += 1; tot += s * (x - e) / e
    return n, tot


def stopped(book, stop_pct, max_seg):
    """停條件（使用者 11-17「蝕 10% 就停」）：累計淨蝕 ≥ stop_pct% 名義值，或者做滿 max_seg 段而累計 ≤ 0 → 原因；否則 None。"""
    n, tot = stats(book)
    if tot <= -abs(stop_pct) / 100.0:
        return f"累計 {tot:+.2%} ≤ −{abs(stop_pct):g}%，已停（返影子；要使用者決定）"
    if max_seg and n >= max_seg and tot <= 0:
        return f"做滿 {n} 段累計 {tot:+.2%} ≤ 0，已停（返影子；要使用者決定）"
    return None
