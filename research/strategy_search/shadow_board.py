"""[IDEAS #1028／#1049] 影子總表：5 條合格規則＋#1049 價位回測合併（只前向）（933 rev15 E6S4、#1011 整數關口、#1017 rev60、#1022 D1 20 日突破、#1026 月尾做多）
同所有組合（2 條或以上，共 26 個）嘅影子前向，每張固定 1R、規則同各自回測完全一樣。只係紙上：唔落單。
數據：MT5 M1 存檔（2026-09-01→10-30，只作預熱）接券商 M1（xau/sig/bars/）；入場時間 ≥ START 先計。
各條自己嘅前向判決照各自 IDEAS（#1011／#1017／#1022／#1026；933 係實倉）；組合只作描述，唔另設判決（#1027 三條組合會標明）。
D1／月尾嘅單如果未完，用最新收市價計（標「未完」）。
用法：python3 research/strategy_search/shadow_board.py [--start 2026-11-08T23:00] [--write]
--write：寫 GCS xau/sig/shadow_board/latest.json（zhuge-xau 網頁「🔬 前向測試」讀）。"""
import datetime as dt
import itertools
import json
import os
import sys

import numpy as np
import pandas as pd

ARGV = list(sys.argv)            # rev15_session 匯入時會改 sys.argv，先保存
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
sys.path.insert(0, HERE)
import asia_sweep as A          # noqa: E402
import round_e6s4 as RD         # noqa: E402
import batch_1015 as B15        # noqa: E402
import batch_1019 as B19        # noqa: E402
import batch_1023 as B23        # noqa: E402
import combo_1027 as C          # noqa: E402
import level_pool as LP         # noqa: E402
import batch_1067 as B67        # noqa: E402
import batch_1083 as B83        # noqa: E402
import h1_lab3 as H3            # noqa: E402
import h1_lab4 as H4            # noqa: E402
import h1_lab5 as H5            # noqa: E402
import h1_lab6 as H6            # noqa: E402
import h1_lab7 as H7            # noqa: E402
import h1_lab8 as H8            # noqa: E402
import batch_1033 as B33        # noqa: E402
import batch_1045 as B45        # noqa: E402
import batch_1059 as B59        # noqa: E402
import batch_1079 as B79        # noqa: E402
import batch_1120 as B120       # noqa: E402
import momo_strict_1164 as MS3   # noqa: E402  [11-10] 急動順勢合格 #1165
import momo_strict_1171 as MS4   # noqa: E402  [11-10] #1174
import momo_strict_1178 as MS5   # noqa: E402  [11-10] #1178
import strict_b_1228 as SB2     # noqa: E402  [11-10] #1232／#1234（使用者揀 A：B2 門檻，放影子）
import oldgold2_1261 as O2      # noqa: E402  [11-11] #1263（舊黃金 1975–2004＋2010–26 方向一致，IDEAS #1267）
import topdown_1268 as TD       # noqa: E402  [11-11] #1268／#1269（由上而下：SMA200 方向＋入場；方向一致標準兩關都過）
import frame_1272 as FR         # noqa: E402  [11-12] 長線框架 5 類 × 10 條入面 5 條實質合格（#1273／#1285／#1290／#1300／#1314）
import momo_strict_1164 as _M3  # noqa: E402


import h4wide_1402 as H4W        # noqa: E402  [11-12] 日線方向＋H4 入場＋冇止賺（#1404／#1408／#1420／#1421 四關全過；同一批數據第二次用 → 只入影子）

_H4E = {}


def _h4(kind, xi):
    """#1402–1421：方向窗口＝#1268 狀態機；H4 入場；出場 EXITS[xi]。未完嘅單用最新收市價計。"""
    def fn(d):
        if id(d) not in _H4E:
            st, fl, _ = H4W.I.daily(d); E = H4W.Eng(d, st, fl)
            _H4E.clear(); _H4E[id(d)] = (E, {sg: {k: H4W.I.trig(k, q, E.a) for k in H4W.I.KINDS} for sg, q in ((1, E.b), (-1, H4W.I.neg(E.b)))})
        E, tl = _H4E[id(d)]; _, _, tp_r, mb, trail = H4W.EXITS[xi]
        cand = np.flatnonzero(E.elig & (((E.st > 0) & tl[1][kind]) | ((E.st < 0) & tl[-1][kind])))
        return [(t0, sg, r, t1) for t0, t1, sg, r in E.go(cand, tp_r, mb, trail)]   # [11-16] 連出場時間：t1＝最後一根 K 線即係未平（用最新收市價計）
    return fn


def r11084(d, n=3, cost=0.5):
    """[IDEAS #1739] 黃金 3 日通道反手、永遠在場（研究助手 #11084；規則同 snakegold_11084.sim）。→ [(入場 ts, 方向, R, 出場 ts)]；最後一張未平用最新收市價計、出場 ts＝最後一根。"""
    t, o, h, l, c = (np.asarray(d[k]) for k in ("t", "o", "h", "l", "c"))
    day = t // 86400; u, idx = np.unique(day, return_index=True); ends = np.r_[idx[1:], len(t)]
    D = pd.DataFrame({"d": u, "h": [h[a:b].max() for a, b in zip(idx, ends)], "l": [l[a:b].min() for a, b in zip(idx, ends)], "c": [c[b - 1] for b in ends], "n": ends - idx})
    D = D[D.n >= 300].reset_index(drop=True); pc = D.c.shift(1)
    D["atr"] = pd.concat([D.h - D.l, (D.h - pc).abs(), (D.l - pc).abs()], axis=1).max(axis=1).rolling(14).mean().shift(1)
    D["hi"] = D.h.rolling(n).max().shift(1); D["lo"] = D.l.rolling(n).min().shift(1)
    info = {int(r.d): (r.hi, r.lo, r.atr) for r in D.itertuples() if np.isfinite(r.hi) and np.isfinite(r.atr)}
    pos, entry, eatr, etime, out = 0, 0.0, 0.0, 0, []
    for i in range(len(t)):
        x = info.get(int(day[i]))
        if x is None:
            continue
        hi, lo, atr = x; up = h[i] >= hi and pos != 1; dn = l[i] <= lo and pos != -1
        if up == dn:
            continue
        new = 1 if up else -1; px = max(o[i], hi) if up else min(o[i], lo)
        if pos:
            out.append((etime, pos, (px - entry) * pos / eatr - cost / eatr, int(t[i])))
        pos, entry, eatr, etime = new, px, atr, int(t[i])
    if pos:
        out.append((etime, pos, (c[-1] - entry) * pos / eatr - cost / eatr, int(t[-1])))
    return out


def _fr(idea):
    rule = next(r for r in FR.RULES if r[0] == idea)
    return lambda d: FR.simulate(_M3.d1ctx(d), rule)


START = "2026-11-08T23:00"
OUT = "xau/sig/shadow_board/latest.json"
STRATS = [("rev15", "933 rev15 E6S4（實倉同時有影子）（⚠ 同根止賺偏差，嚴格版唔合格）", "#1001／#160", C.rev15, 0),
          ("round", "50 美元整數關口 E6S4（⚠ 同根止賺偏差，嚴格版唔合格）", "#1011", RD.run, 0),
          ("rev60", "rev60 E6S4（⚠ 同根止賺偏差，嚴格版唔合格）", "#1017", B15.r1017, 0),
          ("d1brk", "D1 20 日突破", "#1022", B19.r1022, 7 * 86400),
          ("mend", "月尾做多", "#1026", B23.r1026, 5 * 86400),
          ("lvlpool", "價位回測合併（只前向，冇回測判）", "#1049", LP.r1049, 0),
          ("spike", "M1 單根急動反向 E6S4（⚠ 同根止賺偏差，嚴格版唔合格）", "#1067", B67.r1067, 0),
          ("ema60", "偏離 EMA60 ≥ 6 美元反向 E6S4（同急動家族重疊 87–94%，唔入組合）（⚠ 同根止賺偏差，嚴格版唔合格）", "#1083", B83.r1083, 0),
          ("wkbrk", "上週高／低突破（星期二至四；做多為主）（❌ #1128 嚴格版唔合格）", "#1096", H3.r1096, 0),
          ("d10brk", "10 日高／低突破（做多為主，同 #1096 同家族）（❌ #1128 嚴格版唔合格）", "#1102", H4.r1102, 0),
          ("w52brk", "52 週收市新高／低（持 20 日；做多為主）（✅ #1128 嚴格版合格）", "#1105", H5.r1105, 0),
          ("qbrk", "上季高／低突破（張數少）（✅ #1128 嚴格版合格）", "#1107", H6.r1107, 0),
          ("lvbrk", "低波幅 20 日突破（張數少）（✅ #1128 嚴格版合格）", "#1113", H7.r1113, 0),
          ("mobrk", "月初三日區間突破（✅ #1128 嚴格版合格）", "#1114", H8.r1114, 0),
          ("turtle2", "海龜系統 2（55 日突破、20 日出場；做多為主）（✅ #1128 嚴格版合格）", "#1116", H8.r1116, 0),
          ("rev15d1", "rev15 順 D1 趨勢（放寬＋2010–14 過；rev15 子集）（⚠ 同根止賺偏差，嚴格版唔合格）", "#1033", lambda d: B33.r1033(d)[0], 0),
          ("nyopen", "紐約開市價回測 E6S4（放寬＋2010–14 過）（⚠ 同根止賺偏差，嚴格版唔合格）", "#1047", B45.r1047, 0),
          ("asiamid", "亞洲區間中位回測（2010–14 過，只影子）（⚠ 同根止賺偏差，嚴格版唔合格）", "#1048", B45.r1048, 0),
          ("rev240", "rev240（放寬＋2010–14 過）（⚠ 同根止賺偏差，嚴格版唔合格）", "#1061", B59.r1061, 0),
          ("stair", "M1 樓梯反向（放寬＋2010–14 過）（⚠ 同根止賺偏差，嚴格版唔合格）", "#1080", B79.r1080, 0),
          ("m5spike", "M5 單根急動反向（三段過；同 #1067 重疊）（⚠ 同根止賺偏差，嚴格版唔合格）", "#1121", B120.r1121, 0),
          ("dopen15", "離當日開市價 ≥ 15 美元反向（三段過；每日一次）（⚠ 同根止賺偏差，嚴格版唔合格）", "#1122", B120.r1122, 0),
          ("spike2", "兩根 M1 急動反向（三段過；同 #1067 重疊）（⚠ 同根止賺偏差，嚴格版唔合格）", "#1123", B120.r1123, 0),
          ("mom1165", "D1 急動順勢＋SMA50 同向（✅ 嚴格 M1 版合格；11-10 起 …69 937 真倉）", "#1165", MS3.r1165, 10 * 86400),
          ("mom1174", "D1 寬幅日順勢（✅ 嚴格 M1 版合格；11-12 停 938 真倉；11-20 使用者「做影子」，轉真倉要滿 30 張＋IDEAS #1174 預先登記標準；隨機對照 t 1.96 未過）", "#1174", MS4.r1174, 5 * 86400),
          ("mom1178", "D1 Keltner 突破順勢（✅ 嚴格 M1 版合格；11-10 起 …69 939 真倉）", "#1178", MS5.r1178, 20 * 86400),
          ("snake11084", "黃金 3 日通道反手、永遠在場（#11084：使用者 11-17 豁免 t ≥ 2.5 同減弱兩關「當過」；t 2.47、2018–22 連蝕；同真倉 7 條月度相關 +0.38；成本敏感度未做）", "#11084／#1739", lambda d: [x for x in r11084(d) if x[0] >= 1794873600], 0),   # 前向由 2026-11-17 00:00 UTC 起（#1739 登記日；之前開嘅唔計）
          ("h4sar1232", "H4 拋物線 SAR＋D1 SMA100（B2 合格：剔最好 3 張三段都正；t 1.30）", "#1232", SB2.RULES[4][2], 10 * 86400),
          ("h1brk1234", "H1 100 根突破＋D1 SMA50（B2 合格：剔最好 3 張三段都正；t 1.05）", "#1234", SB2.RULES[6][2], 5 * 86400),
          ("macross1263", "均線交叉合成 10／50、20／100、50／200（#1267 方向一致合格；每筆＝一個子倉，R 已 ÷3）", "#1263", O2.r1263, 250 * 86400),
          ("td1268", "200 日線方向＋回調後重拾 20 日線（#1268 方向一致合格）", "#1268", TD.r1268, 250 * 86400),
          ("td1269", "200 日線方向＋20 日突破（#1269 方向一致合格）", "#1269", TD.r1269, 250 * 86400),
          ("fr1273", "框架＋RSI(14) 由下升穿 40 入場（#1273 合格）", "#1273", _fr("#1273"), 250 * 86400),
          ("fr1285", "框架＋單日升 ≥ 1.5×ATR 入場（#1285 合格）", "#1285", _fr("#1285"), 250 * 86400),
          ("fr1290", "框架＋收市升穿 SMA50 入場（#1290 合格）", "#1290", _fr("#1290"), 250 * 86400),
          ("fr1300", "框架＋#1268 入場、只用方向反轉出場（#1300 合格）", "#1300", _fr("#1300"), 250 * 86400),
          ("fr1314", "框架＋#1268、持倉中破 20 日新高加一張（#1314 合格；每張 1R）", "#1314", _fr("#1314"), 250 * 86400),
          ("fr1312", "框架＋#1268、賺 1×ATR 加一張（#1312；942 加倉研究 #11112 → IDEAS #1750；11-18 起 942 真倉用 #1312，呢行做真倉對照；呢度由影子板開始日計，判以 ADDON_SHADOW.md（11-19 起）為準；每張 1R）", "#1312／#1750", _fr("#1312"), 250 * 86400),
          ("fr1313", "框架＋#1268、賺 2×ATR 加一張（#1313；942 加倉研究 #11112 → IDEAS #1750；11-18 起 942 真倉用 #1312，呢行做對照；呢度由影子板開始日計，判以 ADDON_SHADOW.md（11-19 起）為準；每張 1R）", "#1313／#1750", _fr("#1313"), 250 * 86400),
          ("h4pb1404", "日線方向＋H4 重拾 SMA20 入、日線方向變先平（#1404 合格；利潤靠少數大單）", "#1404", _h4("PB", 2), 0),
          ("h4bo1408", "日線方向＋H4 破 20 根高位入、日線方向變先平（#1408 合格；利潤靠少數大單）", "#1408", _h4("BO", 2), 0),
          ("h4macd1420", "日線方向＋H4 MACD 柱轉正入、日線方向變先平（#1420 合格；利潤靠少數大單）", "#1420", _h4("MACD", 2), 0),
          ("h4macd1421", "日線方向＋H4 MACD 柱轉正入、穿 20 根低位或方向變就平（#1421 合格；四條入面最穩陣）", "#1421", _h4("MACD", 3), 0)]
MAIN_KEYS = ("macross1263", "td1268", "td1269", "fr1273", "fr1285", "fr1290", "fr1300", "fr1314", "fr1312", "fr1313",
             "h4pb1404", "h4bo1408", "h4macd1420", "h4macd1421")   # [11-12 使用者「影子板分開主力同留底兩個表」] 主力＝日線合格 8 條＋H4 合格 4 條；其餘留底照記前向
COMBO_KEYS = ("rev15", "round", "rev60", "d1brk", "mend", "spike")   # 6 條回測合格規則嘅 63 個組合（使用者 11-08「63 個組合回測同影子都做」）；#1049 唔入
OVERLAP = (("rev15", "rev60"), ("rev15", "spike"), ("rev60", "spike"))   # 高度重疊：rev15＋rev60 約 80%、rev15＋急動約 54–65%
COMBO_1027 = ("rev15", "round", "d1brk")


def load_data():
    import e6s4_forward as ef
    import fit_rules as fr
    hist = A.load("mt5", "2025-06-01", "2026-10-30")      # [11-11] 由 2026-09 提早到 2025-06：SMA100／SMA200 要夠日數預熱（之前 #1232 嘅 D1 SMA100 預熱唔夠）
    br = ef.broker_bars(fr.ts_of("2026-10-31"))
    m = br["t"] > hist["t"][-1]
    return {k: np.r_[hist[k], br[k][m]] for k in ("t", "o", "h", "l", "c")}


def stats(tr):
    r = np.array([x[2] for x in sorted(tr)], float)
    if not len(r):
        return {"n": 0, "sum": 0.0, "avg": None, "pf": None, "mdd": 0.0, "streak": 0}
    w, ls = r[r > 0].sum(), -r[r < 0].sum()
    eq = np.cumsum(r)
    s = mx = 0
    for x in r:
        s = s + 1 if x < 0 else 0; mx = max(mx, s)
    return {"n": int(len(r)), "sum": round(float(r.sum()), 2), "avg": round(float(r.mean()), 3),
            "pf": (round(float(w / ls), 2) if ls > 0 else None), "mdd": round(float((np.maximum.accumulate(np.r_[0, eq])[1:] - eq).max()), 2),
            "streak": mx}


def main():
    import fit_rules as fr
    start = ARGV[ARGV.index("--start") + 1] if "--start" in ARGV else START
    t0 = fr.ts_of(start)
    d = load_data()
    last = int(d["t"][-1])
    trades, singles = {}, []
    for key, name, idea, fn, hold in STRATS:
        # [11-16 總指揮批] 已實現同浮動分開：有出場時間嘅（H4 系列）t1 ≥ 最後一根 K 線＝未平；冇出場時間嘅用持倉期上限估（hold 內＝可能未平）
        raw = [x for x in fn(d) if x[0] >= t0]
        tr = [(int(x[0]), int(x[1]), float(x[2])) for x in raw]
        op = [bool(x[3] >= last) if len(x) > 3 else bool(hold and x[0] + hold > last) for x in raw]
        trades[key] = tr
        st = stats([x for x, o in zip(tr, op) if not o])
        fl = [x[2] for x, o in zip(tr, op) if o]
        recent = [{"utc": dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%M"), "side": "BUY" if sg > 0 else "SELL",
                   "r": round(r, 2), "open": o} for (ts, sg, r), o in list(zip(tr, op))[-5:][::-1]]
        singles.append({"key": key, "name": name, "idea": idea, "group": "main" if key in MAIN_KEYS else "archive", **st,
                        "open_n": len(fl), "open_r": round(float(sum(fl)), 2), "recent": recent})
    combos = []
    keys = list(COMBO_KEYS)
    for k in range(1, len(keys) + 1):
        for sub in itertools.combinations(keys, k):
            st = stats([x for s in sub for x in trades[s]])
            combos.append({"keys": list(sub), "name": "＋".join(sub), "is_1027": sub == COMBO_1027,
                           "overlap": any(a in sub and b in sub for a, b in OVERLAP), **st})
    meta = {"run_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"), "start": start,
            "bars_to": dt.datetime.fromtimestamp(last, dt.timezone.utc).strftime("%Y-%m-%d %H:%M")}
    res = {"meta": meta, "singles": singles, "combos": combos,
           "criteria": "⚠＝組合含 rev15／rev60／M1 急動任何兩條（高度重疊，等於同一訊號落多倍注）；各條 30 張判（#1011／#1017：平均 ≥ +0.10R、PF ≥ 1.3、連敗 ≤ 6；#1022：PF ≥ 1.2、連敗 ≤ 8；#1026：PF ≥ 1.2、連敗 ≤ 6；#1067：同 #1011）；組合只作描述；一次只上一條實倉；11-16 起單條嘅張數同 ΣR 只計已平倉，未平嘅單另記 open_n／open_r（浮動，未落袋）"}
    f = lambda x, p="{:+.2f}": "—" if x is None else p.format(x)  # noqa: E731
    out = ["# 影子總表：5 條規則同所有組合（IDEAS #1028）", "", f"- 更新 {meta['run_utc']} UTC；由 {start} UTC 起；K 線到 {meta['bars_to']} UTC；每張 1R；唔落單",
           "- **已實現同浮動分開（11-16 起）**：「已平張／已實現 ΣR／平均／PF／回撤／連敗」只計已平倉；「浮動中」＝未平嘅單，用最新收市價計，**未落袋、會變**。H4 系列有準確出場時間；其他規則用持倉期上限估（仲喺持倉期內就當浮動）。下面 63 個組合表照舊連浮動一齊計。", "",
           ]
    for g, title in (("main", "## 主力：日線合格 8 條＋H4 合格 4 條"), ("archive", "## 留底：證據弱，只照記前向（唔作決定依據）")):
        out += [title, "", "| 規則 | IDEAS | 已平張 | 已實現 ΣR | 平均 | PF | 最大回撤 | 連敗 | 浮動中（張） | 浮動 R |", "|---|---|---|---|---|---|---|---|---|---|"]
        out += [f"| {s['name']} | {s['idea']} | {s['n']} | {f(s['sum'])} | {f(s['avg'], '{:+.3f}')} | {f(s['pf'], '{:.2f}')} | {s['mdd']:.2f} | {s['streak']} | {s['open_n'] or '—'} | {f(s['open_r']) if s['open_n'] else '—'} |" for s in singles if s["group"] == g]
        out += [""]
    out += ["## 63 個組合（含單條；每張 1R 相加；⭐＝#1027 預先登記組合；⚠＝含高度重疊規則：rev15／rev60／M1 急動任何兩條）", "", "| 組合 | 張 | ΣR | 平均 | PF | 最大回撤 |", "|---|---|---|---|---|---|"]
    out += [f"| {'⭐ ' if c['is_1027'] else ''}{'⚠ ' if c['overlap'] else ''}{c['name']} | {c['n']} | {f(c['sum'])} | {f(c['avg'], '{:+.3f}')} | {f(c['pf'], '{:.2f}')} | {c['mdd']:.2f} |" for c in combos]
    md = "\n".join(out) + "\n"
    print(md)
    open(os.path.join(HERE, "SHADOW_BOARD.md"), "w", encoding="utf-8").write(md)
    if "--write" in ARGV:
        sys.path.insert(0, os.path.join(HERE, "..", "gb_rulesim"))
        import gb_rulesim as gb
        gb.Gcs().write(OUT, json.dumps(res, ensure_ascii=False), "application/json")
        print(f"已寫 GCS {OUT}")


if __name__ == "__main__":
    main()
