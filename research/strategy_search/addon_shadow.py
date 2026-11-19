"""[IDEAS #1750] 觀察級紙上影子（唔落單、唔郁 942）：942（#1268）加倉兩個做法 #1312（賺 1×ATR 加一張）、#1313（賺 2×ATR 加一張）。
規則同成交照 frame_1272.simulate（基準 #1268e；加倉 add_atr；嚴格 M1 trade_m1）。並排：基準單張、＋#1312、＋#1313，另列 942 真倉成交簿（只並排唔判）。
用法：python3 research/strategy_search/addon_shadow.py → ADDON_SHADOW.md（每日影子前向排程跑）"""
import datetime as dt
import json
import os
import sys
import urllib.request

sys.argv = sys.argv[:1]
import numpy as np      # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
sys.path.insert(0, HERE)
import frame_1272 as F          # noqa: E402
import gold3y_shadow as G       # noqa: E402

OUT = os.path.join(HERE, "ADDON_SHADOW.md")
START, END, NEED = "2026-11-19T00:00", "2027-05-19T00:00", 15
SIG_URL = "https://zhuge-xau-sig-1056099871997.europe-west1.run.app/?format=json"


OPEN = set()                    # 入場 ts：出場落喺最後一根 D1（可能未收）→ 未完


def run(d, idea):
    """→ frame_1272.simulate 結果；同時記低邊啲單嘅出場係最後一根 D1（未完）。"""
    rule = {r[0]: r for r in [F.BASE] + F.RULES}[idea]
    cx = F.M3.d1ctx(d); lastb = len(cx.b["c"]) - 1; orig = F.M.trade_m1

    def wrap(*a, **k):
        x = orig(*a, **k)
        if x and x[3] >= lastb:
            OPEN.add(x[0])
        return x
    F.M.trade_m1 = wrap
    try:
        return F.simulate(cx, rule)
    finally:
        F.M.trade_m1 = orig


def dd(r):
    eq = np.cumsum(r); return float((np.maximum.accumulate(np.r_[0, eq])[1:] - eq).max()) if len(r) else 0.0


def live_942():
    try:
        js = json.loads(urllib.request.urlopen(SIG_URL, timeout=30).read())
        for tb in js.get("trend_books") or []:
            if str(tb.get("magic")) == "942":
                return tb.get("book") or [], (tb.get("account") or {}).get("positions") or []
    except Exception as e:  # noqa: BLE001
        return None, str(e)
    return [], []


def main():
    import fit_rules as fr
    d = G.load_data(); t0, t1 = fr.ts_of(START), fr.ts_of(END); now = dt.datetime.now(dt.timezone.utc); last = int(d["t"][-1])
    base = [x for x in run(d, "#1268e") if x[0] >= t0]; bts = {x[0] for x in base}
    out = ["# 942 加倉影子：#1312／#1313 對 #1268 單張（IDEAS #1750）", "",
           f"- 更新 {now:%Y-%m-%d %H:%M} UTC；M1 到 {dt.datetime.fromtimestamp(last, dt.timezone.utc):%m-%d %H:%M} UTC；前向由 {START} UTC 起；frame_1272 日線引擎、嚴格 M1 成交、每張扣 0.5 美元；**唔落單、唔郁 942**",
           "- 未完（出場落喺最後一根 D1、可能未收）嘅單用最新收市價計，列浮動、唔計入判。樣本內改良提案（研究助手 #11112）；要改 942 一定要使用者喺總指揮度親口批", "",
           "| 做法 | 主倉已平 | 加倉觸發 | 加倉腿已平平均 | 組合已實現 ΣR | 組合最大回撤 | ΣR÷回撤 | 浮動（張，R） | 判（目標 15 次加倉） |", "|---|---|---|---|---|---|---|---|---|"]
    closed = lambda tr: [x for x in tr if x[0] not in OPEN]  # noqa: E731
    bc = closed(base); b_sum, b_dd = sum(x[2] for x in bc), dd([x[2] for x in bc])
    b_ratio = b_sum / b_dd if b_dd > 0 else (float("inf") if b_sum > 0 else 0.0)
    rows = {"基準 #1268 單張": (base, [])}
    for idea in ("#1312", "#1313"):
        tr = [x for x in run(d, idea) if x[0] >= t0]
        rows[f"＋{idea}"] = (tr, [x for x in tr if x[0] not in bts])
    detail = []
    for name, (tr, adds) in rows.items():
        c = closed(tr); o = [x for x in tr if x not in c]; ac = closed(adds)
        s_, m_ = sum(x[2] for x in c), dd([x[2] for x in c]); ratio = s_ / m_ if m_ > 0 else (float("inf") if s_ > 0 else 0.0)
        if name.startswith("基準"):
            v, addcell, avgcell = "—（基準）", "—", "—"
        else:
            due = len(adds) >= NEED or now.timestamp() >= t1; addcell = str(len(adds)); avgcell = f"{np.mean([x[2] for x in ac]):+.3f}R（{len(ac)}）" if ac else "—"
            v = f"未到（{len(adds)}／{NEED}）" if not due else ("前向冇反證" if ac and np.mean([x[2] for x in ac]) > 0 and ratio >= b_ratio else "停記")
        out.append(f"| {name} | {len([x for x in c if x[0] in bts])} | {addcell} | {avgcell} | {s_:+.2f} | {m_:.2f} | {ratio:.2f} | {len(o)}，{sum(x[2] for x in o):+.2f} | {v} |")
        detail += [(x[0], name, x[1], x[2], x in o, x[0] not in bts) for x in tr]
    book, pos = live_942()
    out += ["", "## 942 真倉（只並排，唔判；真倉引擎同 frame 唔同）", ""]
    if book is None:
        out.append(f"- 讀唔到 zhuge-xau-sig：{pos}")
    else:
        bk = [b for b in book if float(b.get("ts") or b.get("open_ts") or 0) >= t0] if book and isinstance(book[0], dict) else []
        out.append(f"- 成交簿（前向起）{len(bk)} 張；持倉 {len(pos)} 張" + ("；" + "、".join(f"{p.get('type') or p.get('side')} {p.get('volume') or p.get('lots')} 手" for p in pos) if pos else ""))
    if detail:
        out += ["", "## 前向逐筆", "", "| 入場 UTC | 做法 | 主倉／加倉 | 方向 | R | 狀態 |", "|---|---|---|---|---|---|"]
        out += [f"| {dt.datetime.fromtimestamp(ts, dt.timezone.utc):%m-%d %H:%M} | {n} | {'加倉' if ad else '主倉'} | {'BUY' if sg > 0 else 'SELL'} | {r:+.2f} | {'浮動' if o else '已平'} |" for ts, n, sg, r, o, ad in sorted(detail)]
    md = "\n".join(out) + "\n"; print(md); open(OUT, "w", encoding="utf-8").write(md)


if __name__ == "__main__":
    main()
