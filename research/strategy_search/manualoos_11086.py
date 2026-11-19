"""[IDEAS #11086] 富途人手交易守則第一版（main.py MANUAL_RULES，10-22 寫）樣本外覆核。規格同判準以 IDEAS 預先登記為準（11-17 18:53 UTC），只計一次。
數據：GCS futu/pnl/latest.json（只讀；原始檔只放本機 LOCAL_DATA_DIR/futu/pnl.json，唔入 repo）。
repo 只寫筆數、勝率、獲利因子、比率、t——唔寫金額、價錢、戶口、成交編號。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/manualoos_11086.py → MANUAL_OOS_11086.md"""
import datetime as dt
import json
import math
import os
import re
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "MANUAL_OOS_11086.md")
SRC = os.path.join(os.environ.get("LOCAL_DATA_DIR", "/tmp/local_data"), "futu", "pnl.json")
ET, HKT = ZoneInfo("America/New_York"), ZoneInfo("Asia/Hong_Kong")
SPLIT = dt.datetime(2026, 10, 23)
MULT = ((r"^HK\.HSI\d{4}$", 50, 1.0), (r"^US\.ES\d{4}$", 50, 7.8), (r"^US\.NQ\d{4}$", 20, 7.8), (r"^US\.MES\d{4}$", 5, 7.8), (r"^US\.MNQ\d{4}$", 2, 7.8))


def spec(code):
    for rx, m, fx in MULT:
        if re.match(rx, code):
            return m, fx
    return None


def manual(code, side):
    if re.match(r"^(HK\.HSI|US\.ES|US\.NQ)\d{4}$", code):
        return True
    return bool(re.match(r"^US\.(MES|MNQ)\d{4}$", code)) and side < 0


def t_hkt(d):
    t = dt.datetime.strptime(str(d["time"])[:19], "%Y-%m-%d %H:%M:%S")
    if "證券" in str(d.get("account", "")) and str(d.get("code", "")).startswith("US."):
        return t.replace(tzinfo=ET).astimezone(HKT).replace(tzinfo=None)
    return t


def trips(doc):
    ds = []
    for d in doc["deals"]:
        sp = spec(str(d["code"]))
        if sp is None:
            continue
        sign = 1 if str(d["side"]).upper() in ("BUY", "BUY_BACK") else -1
        ds.append((t_hkt(d), str(d["code"]), sign, abs(float(d["qty"])), float(d["price"])))
    ds.sort(); book, out = {}, []
    for t, code, sign, q, px in ds:
        m, fx = spec(code); b = book.setdefault(code, [])
        while q > 1e-9 and b and b[0]["s"] == -sign:
            lot = b[0]; k = min(q, lot["q"])
            out.append({"code": code, "side": lot["s"], "tag": lot["tag"], "open": lot["t"], "hold_h": (t - lot["t"]).total_seconds() / 3600,
                        "v": (px - lot["px"]) * lot["s"] * k * m * fx})
            lot["q"] -= k; q -= k
            if lot["q"] <= 1e-9:
                b.pop(0)
        if q > 1e-9:
            if b:   # 同方向已有倉：加倉
                avg = sum(x["px"] * x["q"] for x in b) / sum(x["q"] for x in b)
                tag = "add_loser" if (px - avg) * sign < 0 else "add_other"
            else:
                tag = "fresh"
            b.append({"s": sign, "q": q, "px": px, "t": t, "tag": tag})
    return [x for x in out if manual(x["code"], x["side"])]


def st(v):
    n = len(v)
    if not n:
        return n, float("nan"), float("nan"), float("nan"), float("nan")
    w = [x for x in v if x > 0]; l_ = [x for x in v if x <= 0]; gp, gl = sum(w), -sum(l_)
    pf = gp / gl if gl > 0 else float("inf"); ratio = (gl / len(l_)) / (gp / len(w)) if w and l_ else float("nan")
    mu = sum(v) / n; sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (n - 1)) if n > 1 else 0
    return n, 100 * len(w) / n, pf, ratio, (mu / sd * math.sqrt(n) if sd > 0 else float("nan"))


def row(lab, v):
    n, wr, pf, ra, t = st(v)
    return f"| {lab} | {n} | {wr:.0f}% | {pf:.2f} | {ra:.2f} | {t:+.2f} |" if n else f"| {lab} | 0 | — | — | — | — |"


def main():
    T = trips(json.load(open(SRC)))
    IS = [x for x in T if x["open"] < SPLIT]; OOS = [x for x in T if x["open"] >= SPLIT]
    out = ["# #11086：人手交易守則第一版樣本外覆核（富途成交）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；使用者人手期貨（HSI、ES、NQ，加 MNQ／MES 淡倉），按合約 FIFO 配對；盈虧未扣費；只寫比率同統計，唔寫金額",
           f"- 樣本內＝開倉 < 2026-10-23（守則 10-22 寫）：{len(IS)} 筆；**樣本外＝10-23 起：{len(OOS)} 筆**（約 4 星期，統計力有限）", "",
           "| 組 | 筆數 | 勝率 | 獲利因子 | 平均輸 ÷ 平均贏 | t |", "|---|---|---|---|---|---|"]
    verdict = []
    for name, S in (("樣本內", IS), ("**樣本外**", OOS)):
        out.append(row(f"{name} 全部", [x["v"] for x in S]))
        out.append(row(f"{name} 持倉 < 4 小時", [x["v"] for x in S if x["hold_h"] < 4]))
        out.append(row(f"{name} 持倉 4 小時至 1 日", [x["v"] for x in S if 4 <= x["hold_h"] <= 24]))
        out.append(row(f"{name} 持倉 > 1 日", [x["v"] for x in S if x["hold_h"] > 24]))
        out.append(row(f"{name} 蝕緊加注嘅倉", [x["v"] for x in S if x["tag"] == "add_loser"]))
        out.append(row(f"{name} 其他（首倉＋順勢加倉）", [x["v"] for x in S if x["tag"] != "add_loser"]))
    a = [x["v"] for x in OOS if 4 <= x["hold_h"] <= 24]; b = [x["v"] for x in OOS if x["hold_h"] > 24]
    lo = [x["v"] for x in OOS if x["tag"] == "add_loser"]; ot = [x["v"] for x in OOS if x["tag"] != "add_loser"]
    def j(cond, ns):  # noqa: E301
        return "樣本唔夠" if min(ns) < 10 else ("✓ 支持" if cond else "✗ 唔支持")
    r3 = j(st(b)[2] < 1 and st(a)[2] > 1, [len(a), len(b)])
    r2 = j(st([x["v"] for x in OOS])[3] > 2, [len(OOS)])
    r1 = j(lo and sum(lo) / len(lo) < 0 and sum(lo) / len(lo) < sum(ot) / max(len(ot), 1), [len(lo)])
    verdict += [f"- 守則③（蝕倉唔好拖過 1 日）：{r3}", f"- 守則②（平均輸唔好大過平均贏太多；判準 > 2 倍即係問題仍在）：{r2}", f"- 守則①（蝕緊唔好加注）：{r1}"]
    out += ["", "## 判決（逐條，預先登記判準）", ""] + verdict + ["", "- ⑤⑥（逆當日／日線走勢）要 K 線，今輪冇做。樣本外只得約 4 星期，結論只係描述同警示。", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
