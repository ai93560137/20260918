"""[IDEAS #11108] 近 3 年重跑（使用者 11-18）。規格同判準以 IDEAS #11108 預先登記為準（11-18 18:37 UTC）。
每條原規則原參數唔改，只係睇 2023-11-01–2026-10-31；成本換實際渠道。結果累積入 rerun_3y_results.json，報告 RERUN_3Y.md。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/rerun_3y.py <批次名>"""
import datetime as dt
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
WIN = int(os.environ.get("WIN", "3"))   # 3＝#11108；5／10＝#11111（11-18 預先登記）
_SUF = "" if WIN == 3 else f"_{WIN}y"
OUT = os.path.join(HERE, f"RERUN_{WIN}Y.md")
DB = os.path.join(HERE, f"rerun_3y_results{_SUF}.json")
W0 = {3: "2023-11-01", 5: "2021-11-01", 10: "2016-11-01"}[WIN]; W1, L12, L3 = "2026-11-01", "2025-11-01", "2023-11-01"
MID = {3: "2025-05-01", 5: "2024-05-01", 10: "2021-11-01"}[WIN]; NMIN = 20 if WIN == 3 else 30


def win(x):
    x = x.sort_index(); return x[(x.index >= W0) & (x.index < W1)]


# ---------- 第一批：研究助手自己嘅腳本（有函數可直接用） ----------
def a_11084():
    import asia_sweep as AS
    import snakegold_11084 as S
    ds = [AS.load("mt5", "2023-01-01", "2026-10-31")] if WIN == 3 else [AS.load("duka", "2015-01-01", "2022-12-31"), AS.load("mt5", "2023-01-01", "2026-10-31")]
    t, o, h, l, c = (np.concatenate([np.asarray(d[k]) for d in ds]) for k in ("t", "o", "h", "l", "c"))
    return S.sim(t.astype(np.int64), o, h, l, c, 3, 0.50), "R", "每次反手 0.50 美元（MT5 XAU spread 0.30＋滑價）"


def a_2():
    import snakegold_11084 as S
    import volspike_11094 as VS
    m = VS.load("m"); t = (m.index.values.astype("datetime64[s]").astype(np.int64)); x = S.sim(t, m.open.values, m.high.values, m.low.values, m.close.values, 3, 3.0)
    return x, "R", "恒指期貨每次反手 3 點（0.47／邊手續費＋1 tick 滑價×2）；富途 HSImain 1 分鐘；R＝點 ÷ 日線 ATR14（研究助手實作，唔係蛇蟠陣原 TradingView 引擎）"


def a_11096():
    import nq15rth_11098 as R8
    t, o, h, l, c = R8.load(); U, D = R8.bands(t, h, l); F = R8.sim(t, o, h, l, c, U, D, False)
    x = pd.Series((F.g - 2.3 - R8.rollovers(F, 4)).values, index=pd.to_datetime(F.xt, unit="s")); return x, "點", "spread 2.3＋swap 6 點／晚（三倍日星期五）"


def a_11098():
    import nq15rth_11098 as R8
    t, o, h, l, c = R8.load(); U, D = R8.bands(t, h, l); F = R8.sim(t, o, h, l, c, U, D, True)
    return pd.Series((F.g - 2.3).values, index=pd.to_datetime(F.xt, unit="s")), "點", "spread 2.3（唔過夜）"


def a_11094():
    import volspike_11094 as VS
    return VS.run(VS.load("m"), 5, lambda p: 3.0), "R", "恒指期貨來回 3 點"


def a_11095():
    import rvolorb_11095 as RV
    import volspike_11094 as VS
    return RV.sim(VS.load("m"), (9, 15), (16, 29), 2.0, lambda p: 3.0), "R", "恒指期貨來回 3 點"


def a_11102():
    import nqorb5_11102 as N
    return N.sim(N.load("NAS100"), "America/New_York", (9, 30), (15, 59), 2.3), "點", "spread 2.3（唔過夜）"


def a_11104():
    import eiaoil_11104 as E
    import nqorb5_11102 as N
    return E.run(N.load("CL-OIL"), [2], 0.05), "R", "來回 0.05 美元"


def a_11105():
    import btcofi_11105 as B
    return B.sim(B.windows(B.load("BTCUSDT")), 0.0005), "比例", "來回 0.05%"


def a_11107():
    import btclsr_11107 as B
    return B.run("BTCUSDT")[0], "比例", "來回 0.05%＋過夜 0.05%"


def a_11100():
    import nqeu_11100 as E
    return E.sim(E.h1("usatechidxusd")), "比例", "spread 0.0115%＋swap 0.03%／晚"


BATCHES = {"b1": [("#11084", "黃金 3 日通道反手（使用者豁免當過）", "✅（豁免）", a_11084), ("#2", "蛇蟠 HSI 3 日通道反手（研究助手實作）", "有希望未證實（t 1.58）", a_2),
                  ("#11096", "NQ 15 分鐘 K=8 只做多（全時段）", "🟡 觀察級", a_11096), ("#11098", "同上，只做美股時段", "❌", a_11098),
                  ("#11094", "恒指成交量急增延續", "❌", a_11094), ("#11095", "恒指開市成交量 ≥ 2 倍開市方向", "❌（觀察級）", a_11095),
                  ("#11102", "納指 5 分鐘開市區間", "❌", a_11102), ("#11104", "EIA 原油公布後延續", "❌", a_11104),
                  ("#11105", "比特幣主動買賣不平衡", "❌", a_11105), ("#11107", "比特幣多空帳戶比率反轉", "❌", a_11107),
                  ("#11100", "NAS100 歐洲時段 2 小時通道", "❌", a_11100)]}


# ---------- 第二批：天覆陣嚴格 M1 版黃金規則（同 obs_rerun_strict.py 同一批模組；只用券商 MT5 2023 起） ----------
B2_MODS = ("trend_strict_1128 fade_strict_1129 fade_strict_1136 fade_strict_1143 momo_strict_1150 momo_strict_1157 momo_strict_1164 "
           "momo_strict_1171 momo_strict_1178 pullback_1185 pullback_1192 session_1199 fakeout_1206 tsmom_1213 strict_b_1220 strict_b_1228").split()
_M23 = {}


def _m23():
    if "d" not in _M23:
        import asia_sweep as A
        _M23["d"] = A.load("mt5", "2023-01-01", "2026-10-30")
    return _M23["d"]


def _sets():
    """3 年：只用 MT5 2023 起；5／10 年：再加 Dukascopy（repo 慣例 ≤2022，分開跑再駁埋，同 obs_rerun_strict）。"""
    if WIN == 3:
        return [_m23()]
    if "duka" not in _M23:
        import asia_sweep as A
        _M23["duka"] = A.load("duka", "2015-01-01" if WIN == 10 else "2020-01-01", "2022-12-31")
    return [_M23["duka"], _m23()]


def _run_sets(fn):
    tr = []
    for d in _sets():
        tr += list(fn(d))
    return tr


def b2_entries():
    import importlib
    import warnings
    warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]; out = []
    for m in B2_MODS:
        M = importlib.import_module(m)
        for e in (M.RULES if hasattr(M, "RULES") else M.NEW):
            fn = [x for x in e if callable(x)][0]; key = str(e[0]); name = str(e[1]) if not callable(e[1]) else key

            def f(fn=fn):
                tr = _run_sets(fn); x = pd.Series([q[2] for q in tr], index=pd.to_datetime([q[0] for q in tr], unit="s"))
                return x, "R", "每張 0.5 美元（原腳本；MT5 XAU spread 0.30＋滑價）"
            out.append((f"#{key.lstrip('#')}（{m.split('_')[-1]}）", f"{m}：{name}"[:60], "見 IDEAS（嚴格版）", f))
    return out


# ---------- 第三批：H4 入場＋放大止賺（#1402–#1421）、黃金日線框架（#1272–#1321＋基準） ----------
def b3_entries():
    import warnings
    warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]; out = []
    import h4wide_1402 as H
    H.NRAND = 0; idea = 1402
    for k in H.I.KINDS:
        for x in range(len(H.EXITS)):
            def f(k=k, x=x):
                _, _, tr, _ = H.work((k, x)); s = pd.Series([q[3] for q in tr], index=pd.to_datetime([q[0] for q in tr], unit="s"))
                return s, "R", "每張 0.5 美元（原腳本）"
            out.append((f"#{idea}", f"h4wide：{k} {H.EXITS[x][1]}"[:60], "見 IDEAS #1402–#1421", f)); idea += 1
    import frame_1272 as F
    def fr(rule):  # noqa: E306
        def f():
            if "cx" not in _M23:
                _M23["restore"] = F.OG.patch("gold"); _M23["cx"] = F.M3.d1ctx(F.RB.load())
            tr = F.simulate(_M23["cx"], rule)
            return pd.Series([q[2] for q in tr], index=pd.to_datetime([q[0] for q in tr], unit="s")), "R", "原日線引擎成本"
        return f
    for rule in [F.BASE] + F.RULES:
        out.append((f"#{str(rule[0]).lstrip('#')}（日線）", f"frame：{rule[1]} {rule[2]}"[:60], "見 IDEAS #1272–#1321", fr(rule)))
    return out


# ---------- 第四批：日線方向＋短週期入場（#1323–#1352）、極短止賺（#1353–#1361）、換入場點（#1362–#1381）、日線條件揀日子（#1382–#1401） ----------
def b4_entries():
    import warnings
    warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]; out = []
    def ser(tr, ri=3):  # noqa: E306
        return pd.Series([q[ri] for q in tr], index=pd.to_datetime([q[0] for q in tr], unit="s"))
    def add(iid, name, tr):  # noqa: E306
        x = ser(tr); out.append((f"#{iid}", name[:60], "見 IDEAS（嚴格 M1）", lambda x=x: (x, "R", "原腳本成本（每張 0.5 美元）")))
    import intraday_1323 as I
    I.NRAND = 0; idea = 1323
    for tf in I.TFS:
        res, _ = I.work(tf)
        for x in res:
            add(idea, f"intraday：{tf[0]} {x.get('kind', '')}", x["trades"]); idea += 1
    import scalp_1353 as SC
    d = I.load(); st, fl, _ = I.daily(d); idea = 1353
    for sl_k in SC.SLS:
        for tp_k in SC.TPS:
            add(idea, f"scalp：TP {tp_k} SL {sl_k}", SC.run(d, st, fl, tp_k, sl_k)); idea += 1
    import entry_1362 as E
    E.NRAND = 0
    for k in range(len(E.RULES)):
        idea, cat, name, tr, _, _ = E.work(k); add(idea, f"entry：{cat} {name}", tr)
    import dayfilter_1382 as DF
    E1 = DF.E1; E1.NRAND = 0; E1.RULES = DF.RULES
    for k in range(len(DF.RULES)):
        idea, cat, name, tr, _, _ = E1.work(k); add(idea, f"dayfilter：{cat} {name}", tr)
    return out


# ---------- 第五批：龍飛陣 MHI 日內／夜市（#2032–#2038，mhi_intraday*.py；原成本每次來回 4 點≈富途 MHI 手續費 1.06 點／邊＋1 tick） ----------
def b5_entries():
    import importlib
    import json as _json
    sys.path.insert(0, os.path.join(HERE, "..", "longfei_search")); sys.argv = sys.argv[:1]
    mi = importlib.import_module("mhi_intraday"); days = mi.load_bars(); S = mi.sessions(days); out = []
    def add(tag, fam, p, tr):  # noqa: E306
        x = pd.Series([q["r"] for q in tr], index=pd.to_datetime([q["d"] for q in tr]))
        out.append((f"{tag} {fam} {_json.dumps(p, ensure_ascii=False)}"[:60], f"龍飛 {tag}：{fam}", "見 IDEAS #2032–#2038（原判：樣本外 2023 起）", lambda x=x: (x, "點", "MHI 每次來回 4 點（原腳本）")))
    for i, name in ((1, "mhi_intraday"), (2, "mhi_intraday2"), (3, "mhi_intraday3"), (4, "mhi_intraday4"), (5, "mhi_intraday5"), (6, "mhi_intraday6"), (7, "mhi_intraday7")):
        try:
            M = importlib.import_module(name); tag = f"MHI{i}"
            if i in (1, 3):
                ctx = (S,)
            elif i in (2, 4, 5):
                m2 = importlib.import_module("mhi_intraday2"); ctx = (S, m2.day_bars(S))
            elif i == 6:
                sret, cintra = M.a_share(); ctx = None
            else:
                b, mins = M.h4(days); ctx = (b, mins)
            for fam, p in M.grid():
                if i == 6:
                    tr = M.run(S, cintra if fam == "A3" else sret, fam, p)
                else:
                    tr = M.run(*ctx, fam, p)
                add(tag, fam, p, tr)
        except Exception as exc:  # noqa: BLE001
            out.append((f"MHI{i}", f"龍飛 {name}", "—", lambda e=exc: (_ for _ in ()).throw(e)))
    return out


# ---------- 第六批：天覆陣早期批次 #1015–#1078（obs_rerun_e6s4 嘅 e6s4o 39 條＋e6s4a 15 條，E6S4 一律換嚴格成交；fit_rules 嗰 15 條 e6s4f 唔可信，剔走） ----------
def b6_entries():
    import importlib
    import warnings
    warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]
    sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
    import ai_entry_forward as af

    def strict(d, ts, side, entry, sl, tp, lo=None, hi=None):
        t, o, h, l = d["t"], d["o"], d["h"], d["l"]; sgn = 1 if side == "BUY" else -1
        lo = entry if lo is None else lo; hi = entry if hi is None else hi
        a = int(np.searchsorted(t, ts)); fi = None
        for j in range(a, len(t)):
            if t[j] - ts > af.TTL:
                break
            if l[j] <= hi + af.TOL and h[j] >= lo - af.TOL:
                near = hi if sgn > 0 else lo
                fill = min(o[j], max(near, l[j])) if sgn > 0 else max(o[j], min(near, h[j])); fi = j; break
        if fi is None:
            return None
        risk = abs(fill - sl) if lo == hi else abs((lo + hi) / 2 - sl)
        for j in range(fi, len(t)):
            if t[j] - t[fi] > af.HORIZON:
                return None
            if (l[j] <= sl) if sgn > 0 else (h[j] >= sl):
                return (sgn * (sl - fill) - af.COST) / risk
            if j > fi and ((h[j] >= tp) if sgn > 0 else (l[j] <= tp)):
                return (sgn * (tp - fill) - af.COST) / risk
        return None
    af.sim = strict
    rows = json.load(open(os.path.join(HERE, "obs_rerun_results.json"))); out = []
    keep = sorted({(r["mod"], r["key"]) for r in rows if r.get("fam") in ("e6s4o", "e6s4a")})
    for mod, key in keep:
        M = importlib.import_module(mod); fn = getattr(M, "r" + key.lstrip("#"), None)
        if fn is None:
            continue

        def f(fn=fn):
            tr = _run_sets(fn); return pd.Series([q[2] for q in tr], index=pd.to_datetime([q[0] for q in tr], unit="s")), "R", "原腳本成本；E6S4 換嚴格成交"
        out.append((key, f"{mod}：{key}", "見 IDEAS（早期批次）", f))
    return out


# ---------- 第七批：黃金日線框架搬去恒指／納指／標普（#1427–#1436；index_1427.sim，原成本：恒指 0.05%、NQ／ES 0.02%≈富途 MHI／MNQ／MES） ----------
def b7_entries():
    import warnings
    warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]
    import index_1427 as IX
    out = []
    for title, name, cost, counted in IX.MKTS:
        if not counted:
            continue
        d = IX.load(name)
        for k, cfg in enumerate(IX.CFG):
            for ver, lo, idea in (("雙向", False, 1427 + k), ("只做多", True, 1432 + k)):
                def f(d=d, cfg=cfg, cost=cost, lo=lo):
                    tr, _ = IX.sim(d, cfg, cost, long_only=lo)
                    return pd.Series([q[2] for q in tr], index=pd.to_datetime([q[0] for q in tr], unit="s")), "R", f"每張 {cost * 100:.2f}%"
                out.append((f"#{idea}（{name}）", f"{name} {cfg[0]} {ver}"[:60], "見 IDEAS #1427–#1436", f))
    return out


# ---------- 第八批：黃金日線框架搬去其他產品（#1437–#1442；multi2_1437，原成本按品種寫死；類別內品種合併計） ----------
def b8_entries():
    import warnings
    warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]
    import multi2_1437 as M2
    MU, IX = M2.MU, M2.IX
    out = []
    for cat, syms in M2.CATS:
        for (rid0, nm, _), rid in zip(MU.RULES, M2.IDS):
            def f(syms=syms, rid0=rid0):
                tr = [q for s, cost in syms for q in MU.run(M2.load(s), cost)[rid0]]
                return pd.Series([q[2] for q in tr], index=pd.to_datetime([q[0] for q in tr], unit="s")).sort_index(), "R", "每張按品種（外匯 0.015–0.02%、貴金屬 0.12–0.15%、利率 0.02%、能源 0.05–0.10%）"
            out.append((f"{rid}（{cat[:1]}）", f"{cat.split('（')[0][2:]} {nm}"[:60], "見 IDEAS #1437–#1441", f))
    for title, name in (("白銀 stooq", "stooq:xagusd"), ("白銀期貨 SI", "SI_F")):
        for k, cfg in enumerate(IX.CFG):
            def f(name=name, cfg=cfg):
                tr, _ = IX.sim(M2.load(name), cfg, 0.0012, long_only=True)
                return pd.Series([q[2] for q in tr], index=pd.to_datetime([q[0] for q in tr], unit="s")).sort_index(), "R", "每張 0.12%"
            out.append((f"#1442（{name.split(':')[-1]} {k}）", f"{title} {cfg[0]} 只做多"[:60], "見 IDEAS #1442", f))
    return out


# ---------- 第九批：基金層面可獨立交易嘅腿（#1473–#1481；原腳本函數同原成本；#1464–#1472 係組合／注碼層面，唔係獨立規則，唔重跑） ----------
def b9_entries():
    import warnings
    warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]
    import datetime as _dt
    out = []
    S = lambda x: x.sort_index()  # noqa: E731

    def f1473():
        import fund_1473 as Q
        parts = [Q.DC.get(f"mt5x/USDJPY_m1_{y}.npz") for y in ("2022", "2023", "2024", "2025", "2026p")]
        t = np.concatenate([p["t"] for p in parts if p is not None]); c = np.concatenate([p["c"] for p in parts if p is not None])
        d = _dt.datetime.fromtimestamp(int(t[0]), _dt.timezone.utc).date(); d1 = _dt.datetime.fromtimestamp(int(t[-1]), _dt.timezone.utc).date(); r = {}
        while d <= d1:
            if d.weekday() < 5 and d in Q.gotobi(d.year, d.month):
                t0 = int(_dt.datetime(d.year, d.month, d.day, tzinfo=_dt.timezone.utc).timestamp()) - 3600
                a, b = Q.F3.close_px(t, c, t0), Q.F3.close_px(t, c, t0 + 115 * 60)
                if a is not None and b is not None:
                    r[pd.Timestamp(d)] = b / a - 1 - Q.COST
            d += _dt.timedelta(days=1)
        return S(pd.Series(r)), "比例", "來回 0.015%（MT5 USDJPY）"
    out.append(("#1473", "日圓五十日 東京 08:00→09:55 買美元", "❌（基金層面第五批）", f1473))

    def f1474():
        import fund_1474 as Q
        return S(Q.dip(Q.px("^GSPC"), 0.078)), "比例", "來回 0.04%＋隔夜息 7.8%／年"
    out.append(("#1474", "標普短期回調買入（SMA200 上、RSI2 < 10）", "見 IDEAS #1474", f1474))

    def f1475():
        import fund_1474 as Q
        return S(pd.concat([Q.dip(Q.px("^GDAXI"), 0.056), Q.dip(Q.px("^FTSE"), 0.075)])), "比例", "來回 0.04%＋隔夜息"
    out.append(("#1475", "歐洲股指短期回調買入（GER40＋UK100 合併）", "見 IDEAS #1475", f1475))

    def f1476():
        import fund_1474 as Q
        return S(Q.opex(Q.px("^GSPC"), 0.078)[0]), "比例", "來回 0.04%＋7 晚隔夜息"
    out.append(("#1476", "期權結算週做多標普", "見 IDEAS #1476", f1476))

    def f1477():
        import fund_1477 as Q
        x, _ = Q.run("NAS100", Q.COST); return S(x[x != 0]), "比例", "每次開平 0.015%（只計有交易日）"
    out.append(("#1477", "納指日內噪音區突破順勢（NAS100 M1）", "見 IDEAS #1477", f1477))

    def f1478():
        import fund_1477 as Q
        x = pd.DataFrame({s: Q.run(s, Q.COST)[0] for s in ("GER40", "UK100")}).mean(axis=1); return S(x[x != 0]), "比例", "每次開平 0.015%（兩市等權，只計有交易日）"
    out.append(("#1478", "歐洲股指日內噪音區突破順勢（GER40＋UK100）", "見 IDEAS #1478", f1478))

    def f1479():
        import fund_1479 as Q
        px, _ = Q.duka_h1("USATECHIDXUSD"); xd, _ = Q.run(Q.grid_duka(px), Q.COST); xm, _ = Q.run(Q.grid_m1("NAS100"), Q.COST)
        x = pd.concat([xd[xd.index < Q.CUT], xm[xm.index >= Q.CUT]]); return S(x[x != 0]), "比例", "每次開平 0.015%（Duka ≤2022-07＋MT5 之後）"
    out.append(("#1479", "納指日內順勢每小時版", "見 IDEAS #1479", f1479))

    def f1480():
        import fund_1479 as Q
        px, _ = Q.duka_h1("USA500IDXUSD"); x, _ = Q.run(Q.grid_duka(px), Q.COST); return S(x[x != 0]), "比例", "每次開平 0.015%（Dukascopy）"
    out.append(("#1480", "標普日內順勢每小時版（Dukascopy）", "見 IDEAS #1480", f1480))

    def f1481():
        import fund_1481 as Q
        idx = pd.period_range("2010-07", "2026-10", freq="M"); zn = Q.B6.ohlc("ZN=F").c; zn = zn[zn > 0]
        x = pd.concat([Q.leg(tk, zn, True, idx)[1] for tk in ("^N225", "^AXJO")]); x.index = x.index.to_timestamp(how="end").normalize()
        return S(x), "比例", "來回 0.04%（每月一次，按月尾日計）"
    out.append(("#1481", "月尾股債再平衡（日經＋ASX200）", "見 IDEAS #1481", f1481))
    return out


# ---------- 第十批：研究助手早期有明確交易規則嘅研究（#11011–#11049；原腳本函數、原成本；回歸／斜率類同要外部 API 嘅唔重跑） ----------
def b10_entries():
    import warnings
    warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]
    import importlib
    out = []
    T = lambda x: (x[0] if isinstance(x, tuple) else x).dropna().sort_index()  # noqa: E731

    def f11044():
        Q = importlib.import_module("fx3f_11044"); V, D = Q.FV.panel()
        X = Q.run([Q.weights(V / V.shift(60) - 1, cheap=True), Q.weights(V.shift(1) / V.shift(12) - 1), Q.weights(D)], V, D); return T(X), "比例", "換手 0.03%（月度）"

    def f11044c():
        Q = importlib.import_module("fx3f_11044"); V, D = Q.FV.panel(); return T(Q.run([Q.weights(D)], V, D)), "比例", "換手 0.03%（月度）"

    def f11043():
        Q = importlib.import_module("fxvalue_11043"); V, D = Q.panel(); return T(Q.strat(V, D)), "比例", "換手 0.03%（月度）"

    def f11038():
        Q = importlib.import_module("cugold_11038"); return T(Q.strat(Q.monthly())), "比例", "0.02%（月度）"

    def f11049():
        Q = importlib.import_module("carryvix_11049"); V, D = Q.FV.panel(); vix = Q.fred("VIXCLS")
        on = (vix < vix.shift(1).rolling(12).mean()).astype(float).where(vix.shift(1).rolling(12).count() == 12); return T(Q.run(V, D, on)), "比例", "換手 0.03%（月度）"

    def f11011():
        Q = importlib.import_module("xsmom_11011"); res = {}
        for P in (pd.DataFrame({k: Q.monthly(k) for k in Q.EQ}), pd.DataFrame({k: Q.monthly(k) for k in Q.CM}), pd.DataFrame({k: Q.fx_monthly(*v) for k, v in Q.FX.items()})):
            P = P[(P.index >= "1999-01-01") & (P.index <= "2026-10-31")]; r, _ = Q.xs(P); res[len(res)] = r[r.index >= "2001-01-01"]
        return pd.DataFrame(res).dropna(how="all").mean(axis=1, skipna=True).sort_index(), "比例", "原腳本（月度）"

    def f11035():
        Q = importlib.import_module("vixcarry_11035"); return T(Q.strat(Q.data())), "比例", "原腳本（日度）"

    def f11033():
        Q = importlib.import_module("oilpair_11033"); return T(Q.trades(Q.data(), 2.0)), "比例", "來回 0.20%"

    def f11021():
        Q = importlib.import_module("idxls_11021"); W = Q.weekly(); x = Q.run(np.log(W), W.pct_change(), ("NQ", "ES"), "A"); return T(x), "比例", "原腳本（每週）"

    for iid, nm, fn in (("#11044", "外匯三因子（價值＋動量＋套息）", f11044), ("#11044c", "外匯套息腿（買 3 沽 3）", f11044c), ("#11043", "外匯價值（5 年反向）", f11043),
                        ("#11038", "銅金比 → 美債", f11038), ("#11049", "外匯套息＋VIX 開關", f11049), ("#11011", "跨資產橫截面動量", f11011),
                        ("#11035", "VIX 期貨升水沽 VIXY", f11035), ("#11033", "布蘭特／WTI 價差回歸", f11033), ("#11021", "NQ／ES 一長一短（做法 A）", f11021)):
        out.append((iid, nm, "見 IDEAS（研究助手早期）", fn))
    return out


def stats(x):
    x = win(x); n = len(x)
    if n < 2:
        return dict(n=n)
    a, b, l12 = x[x.index < MID], x[x.index >= MID], x[x.index >= L12]
    t = float(x.mean() / x.std(ddof=1) * np.sqrt(n)) if x.std() > 0 else 0.0
    from scipy.stats import t as T
    p = float(T.sf(t, n - 1))
    l3 = x[x.index >= L3]
    ok = x.mean() > 0 and t >= 2.5 and l12.sum() > 0 and len(a) and len(b) and np.sign(a.mean()) == np.sign(b.mean()) and n >= NMIN and (WIN == 3 or l3.sum() > 0)
    return dict(n=n, mean=float(x.mean()), t=t, p=p, l12=float(l12.sum()), n12=len(l12), l3=float(l3.sum()), first=str(x.index[0].date()),
                a=float(a.mean()) if len(a) else None, b=float(b.mean()) if len(b) else None, ok=bool(ok))


def holm_bh(ps):
    m = len(ps); order = sorted(range(m), key=lambda i: ps[i]); holm = [False] * m; bh = [False] * m
    for r, i in enumerate(order):
        if ps[i] <= 0.05 / (m - r):
            holm[i] = True
        else:
            break
    k = max([r + 1 for r, i in enumerate(order) if ps[i] <= 0.05 * (r + 1) / m], default=0)
    for r, i in enumerate(order):
        bh[i] = r < k
    return holm, bh


def report(db):
    rows = [v for v in db.values() if "t" in v["s"]]; ps = [v["s"]["p"] for v in rows]; holm, bh = holm_bh(ps) if ps else ([], [])
    N = len(rows); cand = [v for v in rows if v["s"]["ok"]]
    out = [f"# 近 {WIN} 年重跑（IDEAS {'#11108' if WIN == 3 else '#11111'}）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；窗口 {W0} – 2026-10-31；前半至 {MID}、後半由 {MID} 起；最近 12 個月 2025-11 起；最少 {NMIN} 筆；原規則原參數、實際渠道成本",
           f"- **已重跑 N = {N} 條；預期純靠運氣過 t ≥ 2.5 約 {N * 0.006:.2f} 條**；近 {WIN} 年候選 {len(cand)} 條（候選唔當合格，一律要紙上前向）", "",
           f"| IDEAS | 想法 | 原判 | 單位 | 近 {WIN} 年筆數（數據由） | 每筆淨 | t | 最近 12 個月 | 前／後半 | 近 {WIN} 年判 | Holm | BH | 成本口徑 |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for v, h, bb in zip(rows, holm, bh):
        s = v["s"]; f = (lambda z: "—" if z is None else f"{z:+.4f}")
        out.append(f"| {v['id']} | {v['name']} | {v['orig']} | {v['unit']} | {s['n']}（{s.get('first', '')}） | {s['mean']:+.4f} | {s['t']:+.2f} | {s['l12']:+.3f}（{s['n12']}） | {f(s['a'])}／{f(s['b'])} | {('🟢 近 %d 年候選' % WIN) if s['ok'] else '❌'} | {'✓' if h else '✗'} | {'✓' if bb else '✗'} | {v['cost']} |")
    bad = [v for v in db.values() if "t" not in v["s"]]
    if bad:
        out += ["", "## 未能重跑／樣本唔夠", ""] + [f"- {v['id']} {v['name']}：{v.get('err', f'近 {WIN} 年筆數唔夠')}" for v in bad]
    out += ["", "（單位：R＝÷ 入場 ATR；點＝指數點；比例＝回報（0.01＝1%）。逐批加入。）", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


def main():
    batch = sys.argv[1]; db = json.load(open(DB)) if os.path.exists(DB) else {}
    for iid, name, orig, fn in (b2_entries() if batch == "b2" else b3_entries() if batch == "b3" else b4_entries() if batch == "b4" else b5_entries() if batch == "b5" else b6_entries() if batch == "b6" else b7_entries() if batch == "b7" else b8_entries() if batch == "b8" else b9_entries() if batch == "b9" else b10_entries() if batch == "b10" else BATCHES[batch]):
        try:
            x, unit, cost = fn(); s = stats(x)
            db[iid] = dict(id=iid, name=name, orig=orig, unit=unit, cost=cost, s=s, batch=batch)
        except Exception as exc:  # noqa: BLE001
            db[iid] = dict(id=iid, name=name, orig=orig, unit="—", cost="—", s={}, batch=batch, err=f"{type(exc).__name__}: {str(exc)[:80]}")
        print(iid, db[iid]["s"], flush=True); json.dump(db, open(DB, "w"), ensure_ascii=False, indent=1)
    report(db)


if __name__ == "__main__":
    main()
