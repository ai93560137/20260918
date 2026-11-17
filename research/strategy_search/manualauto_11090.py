"""[IDEAS #11090] 人手倉 vs 自動簿同期比較。規格同判準以 IDEAS 預先登記為準（11-17 18:59 UTC），只計一次。
數據同私隱同 #11086：原始成交只放本機；repo 只寫比率。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/manualauto_11090.py → MANUALAUTO_11090.md"""
import datetime as dt
import json
import os
import re
import statistics as S
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import manualoos_11086 as MO   # noqa: E402

OUT = os.path.join(HERE, "MANUALAUTO_11090.md")
MO.MULT = MO.MULT + ((r"^HK\.MHI\d{4}$", 10, 1.0),)


def auto(code, side):
    return bool(re.match(r"^HK\.MHI\d{4}$", code)) or (bool(re.match(r"^US\.(MES|MNQ)\d{4}$", code)) and side > 0)


def trips(doc):
    ds = []
    for d in doc["deals"]:
        if MO.spec(str(d["code"])) is None:
            continue
        sign = 1 if str(d["side"]).upper() in ("BUY", "BUY_BACK") else -1
        ds.append((MO.t_hkt(d), str(d["code"]), sign, abs(float(d["qty"])), float(d["price"])))
    ds.sort(); book, out = {}, []
    for t, code, sign, q, px in ds:
        m, fx = MO.spec(code); b = book.setdefault(code, [])
        while q > 1e-9 and b and b[0]["s"] == -sign:
            lot = b[0]; k = min(q, lot["q"])
            out.append({"code": code, "side": lot["s"], "open": lot["t"], "hold_h": (t - lot["t"]).total_seconds() / 3600, "v": (px - lot["px"]) * lot["s"] * k * m * fx})
            lot["q"] -= k; q -= k
            if lot["q"] <= 1e-9:
                b.pop(0)
        if q > 1e-9:
            b.append({"s": sign, "q": q, "px": px, "t": t})
    return out


def main():
    T = trips(json.load(open(MO.SRC)))
    A = [x for x in T if auto(x["code"], x["side"])]; start = min(x["open"] for x in A)
    M = [x for x in T if MO.manual(x["code"], x["side"]) and x["open"] >= start]; A = [x for x in A if x["open"] >= start]
    rm, ra = MO.st([x["v"] for x in M])[3], MO.st([x["v"] for x in A])[3]
    if len(A) < 15:
        v = "樣本唔夠"
    else:
        v = "⚠ 支持（人手問題喺持倉管理）" if rm > 1.5 * ra else "✗ 唔支持"
    out = ["# #11090：人手倉 vs 自動簿同期比較", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；重疊期由 {start:%Y-%m-%d} 起；FIFO 平倉單、未扣費；只寫比率", "",
           "| 簿 | 筆數 | 勝率 | 獲利因子 | 平均輸 ÷ 平均贏 | t | 持倉中位（小時） |", "|---|---|---|---|---|---|---|"]
    for lab, X in (("人手（HSI、ES、NQ、MNQ／MES 淡倉）", M), ("自動（MHI、MNQ／MES 好倉）", A)):
        out.append(MO.row(lab, [x["v"] for x in X]) + f" {S.median([x['hold_h'] for x in X]):.1f} |")
    out += ["", f"## 判決：**{v}**（人手輸贏比 {rm:.2f} vs 自動 {ra:.2f}）", "",
            "- 自動簿入面 MHI 包括龍飛陣即月真倉同雲垂陣對沖倉（FUTU_TEAM_RULES）；雲垂陣對沖唔係為賺錢，會拉低自動簿數字。描述用途。", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
