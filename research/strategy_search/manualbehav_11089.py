"""[IDEAS #11089] 人手交易：(i) 蝕完一筆之後下一筆質素；(ii) 夜市 vs 日市。規格同判準以 IDEAS 預先登記為準（11-17 18:58 UTC），只計一次。
數據同私隱同 #11086（manualoos_11086.py）：原始成交只放本機；repo 只寫筆數、勝率、獲利因子、t。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/manualbehav_11089.py → MANUALBEHAV_11089.md"""
import datetime as dt
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import manualoos_11086 as MO   # noqa: E402

OUT = os.path.join(HERE, "MANUALBEHAV_11089.md")


def trips(doc):
    ds = []
    for d in doc["deals"]:
        sp = MO.spec(str(d["code"]))
        if sp is None:
            continue
        sign = 1 if str(d["side"]).upper() in ("BUY", "BUY_BACK") else -1
        ds.append((MO.t_hkt(d), str(d["code"]), sign, abs(float(d["qty"])), float(d["price"])))
    ds.sort(); book, out = {}, []
    for t, code, sign, q, px in ds:
        m, fx = MO.spec(code); b = book.setdefault(code, [])
        while q > 1e-9 and b and b[0]["s"] == -sign:
            lot = b[0]; k = min(q, lot["q"])
            out.append({"code": code, "side": lot["s"], "open": lot["t"], "close": t, "v": (px - lot["px"]) * lot["s"] * k * m * fx})
            lot["q"] -= k; q -= k
            if lot["q"] <= 1e-9:
                b.pop(0)
        if q > 1e-9:
            b.append({"s": sign, "q": q, "px": px, "t": t})
    return [x for x in out if MO.manual(x["code"], x["side"])]


def flag(a, b, la):
    na, pa = MO.st(a)[0], MO.st(a)[2]; nb, pb = MO.st(b)[0], MO.st(b)[2]
    if min(na, nb) < 15:
        return "樣本唔夠"
    return f"⚠ 支持（{la}差）" if pa < 1 and pa < pb else "✗ 唔支持"


def night(x):
    h = x["open"].hour + x["open"].minute / 60
    if x["code"].startswith("HK."):
        return h >= 17.25 or h < 3
    return not (h >= 21.5 or h < 4)   # 美股期貨：香港 21:30–04:00 以外＝非正常時段


def main():
    T = sorted(trips(json.load(open(MO.SRC))), key=lambda x: x["close"])
    after_loss, after_win = [], []
    for x in T:
        prev = [y for y in T if y["close"] < x["open"]]
        if not prev:
            continue
        p = prev[-1]
        if p["v"] <= 0 and (x["open"] - p["close"]) <= dt.timedelta(hours=2):
            after_loss.append(x["v"])
        elif p["v"] > 0:
            after_win.append(x["v"])
    hk = [x for x in T if x["code"].startswith("HK.")]; us = [x for x in T if not x["code"].startswith("HK.")]
    hn, hd = [x["v"] for x in hk if night(x)], [x["v"] for x in hk if not night(x)]
    un, ud = [x["v"] for x in us if night(x)], [x["v"] for x in us if not night(x)]
    out = ["# #11089：人手交易——蝕完之後下一筆、夜市 vs 日市", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；使用者人手期貨平倉單 {len(T)} 筆（06-01 起，FIFO，未扣費）；只寫比率", "",
           "| 組 | 筆數 | 勝率 | 獲利因子 | 平均輸 ÷ 平均贏 | t |", "|---|---|---|---|---|---|",
           MO.row("前一筆蝕、2 小時內再開", after_loss), MO.row("前一筆賺", after_win),
           MO.row("HSI 夜市（17:15–03:00）", hn), MO.row("HSI 日市", hd),
           MO.row("美股期貨 非正常時段", un), MO.row("美股期貨 正常時段（香港 21:30–04:00）", ud), "",
           "## 判決（預先登記判準）", "",
           f"- (i) 報復性交易：{flag(after_loss, after_win, '蝕完再開')}",
           f"- (ii) HSI 夜市：{flag(hn, hd, '夜市')}；美股期貨非正常時段：{flag(un, ud, '非正常時段')}", "",
           "- 同一張單分批平會計多筆，唔獨立；t 偏高估。描述同警示用途。", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
