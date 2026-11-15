"""[IDEAS #1697，使用者 11-15「新 NISA 上真倉」「自動落單，0.01 手」] 新 NISA 東京定盤前做多 USDJPY（純計算，冇 I/O）。
規則 nisafix：每月第 2 個日本營業日（東京交易所開市日）東京 09:00 之後入場做多，09:53 之後第一個心跳平倉（定盤 09:55 一過即回吐，唔可以揸過）。
一個月一次、一次一張、只做多。回測（research/strategy_search/nisa3_1697.py）：2024-01 起 34 次 +7.74 點子（t 3.98）；2026 年接近零——使用者知情。
營業日曆用規則計（平日減日本國定假期、1 月 1–3 日、12 月 31 日）；同日經實際開市日對拍見 tests/test_xau_trend_nisafix.py。"""
import datetime as dt

NAMES = {"nisafix": "新 NISA 東京定盤（#1697）"}
RULES = tuple(NAMES)
JST = dt.timezone(dt.timedelta(hours=9))
ENTER_MIN = 9 * 60          # 東京 09:00
ENTER_WINDOW = 10           # 09:00–09:10 內先入（回測 9:00–9:05 入場差唔多）；過咗就今個月唔做
EXIT_MIN = 9 * 60 + 53      # 東京 09:53 之後第一個心跳平（心跳 60 秒 → 最遲約 09:54 成交）
N_DAY = 2                   # 每月第 2 個營業日


def _nth(y, m, wd, n):
    d = dt.date(y, m, 1); d += dt.timedelta(days=(wd - d.weekday()) % 7); return d + dt.timedelta(days=7 * (n - 1))


def holidays(y):
    """日本嗰年東京交易所休市嘅平日（國定假期＋補假＋夾心假＋1 月 2–3 日、12 月 31 日）。"""
    k = y - 1980
    spring = dt.date(y, 3, int(20.8431 + 0.242194 * k - int(k / 4))); autumn = dt.date(y, 9, int(23.2488 + 0.242194 * k - int(k / 4)))
    base = {dt.date(y, 1, 1), _nth(y, 1, 0, 2), dt.date(y, 2, 11), spring, dt.date(y, 4, 29), dt.date(y, 5, 3), dt.date(y, 5, 4), dt.date(y, 5, 5),
            dt.date(y, 8, 11), _nth(y, 9, 0, 3), autumn, dt.date(y, 11, 3), dt.date(y, 11, 23)}
    if y >= 2020:
        base.add(dt.date(y, 2, 23))
    base |= {dt.date(2020, 7, 23), dt.date(2020, 7, 24), dt.date(2020, 8, 10)} if y == 2020 else {dt.date(2021, 7, 22), dt.date(2021, 7, 23), dt.date(2021, 8, 8)} if y == 2021 else {_nth(y, 7, 0, 3), _nth(y, 10, 0, 2)}
    if y in (2020, 2021):
        base.discard(dt.date(y, 8, 11))
    out = set(base)
    for d in sorted(base):                                   # 補假：假期喺星期日 → 之後第一個唔係假期嘅日子
        if d.weekday() == 6:
            x = d + dt.timedelta(days=1)
            while x in out:
                x += dt.timedelta(days=1)
            out.add(x)
    for d in sorted(base):                                   # 夾心假：前後都係假期嘅平日
        x = d + dt.timedelta(days=2); mid = d + dt.timedelta(days=1)
        if x in base and mid not in out and mid.weekday() < 6:
            out.add(mid)
    return out | {dt.date(y, 1, 2), dt.date(y, 1, 3), dt.date(y, 12, 31)}


def business_days(y, m):
    hol = holidays(y); d = dt.date(y, m, 1); out = []
    while d.month == m:
        if d.weekday() < 5 and d not in hol:
            out.append(d)
        d += dt.timedelta(days=1)
    return out


def trade_day(y, m, n=N_DAY):
    """嗰個月第 n 個日本營業日。"""
    return business_days(y, m)[n - 1]


def phase(now_ts, enter_min=ENTER_MIN, window=ENTER_WINDOW, exit_min=EXIT_MIN):
    """→ ("enter", 月 key) 喺交易日東京 enter_min 至 enter_min＋window 分鐘內；("exit", 月 key) 喺交易日東京 exit_min 之後或者交易日已過；否則 (None, 月 key)。
    月 key＝年×12＋月−1（按東京日期）。"""
    t = dt.datetime.fromtimestamp(int(now_ts), JST); d = t.date(); mk = d.year * 12 + d.month - 1; td = trade_day(d.year, d.month); mins = t.hour * 60 + t.minute
    if d == td and enter_min <= mins < enter_min + window:
        return "enter", mk
    if (d == td and mins >= exit_min) or d > td:
        return "exit", mk
    return None, mk


def next_trade_day(now_ts):
    """由而家起計下一個（或者今日未過 09:00 嘅）交易日（東京日期）。"""
    t = dt.datetime.fromtimestamp(int(now_ts), JST); y, m = t.year, t.month
    for _ in range(3):
        td = trade_day(y, m)
        if td > t.date() or (td == t.date() and t.hour * 60 + t.minute < ENTER_MIN + ENTER_WINDOW):
            return td
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return None
