"""[IDEAS #1520–#1522] 重現 Harvey、Mazzoleni、Melone（NBER WP 33554）嘅門檻訊號同日曆訊號；假設 H3（按月尾 → 按偏離即時調）；近年策略表現。
規格同門檻以 IDEAS 預先登記為準（11-14 UTC，跑之前 commit）。用法：python3 research/strategy_search/harvey_1520.py → research/strategy_search/HARVEY_1520.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import batch6_1462 as B6     # noqa: E402

OUT = os.path.join(HERE, "HARVEY_1520.md")
DELTAS = [k / 1000.0 for k in range(0, 26)]
A0, A1, B0, B1 = "2000-10-01", "2020-12-31", "2021-01-01", "2026-10-31"


def signals(rs, rb, last):
    """rs／rb＝每日股／債回報；last＝當日係咪當月最後一個交易日。回傳（門檻訊號，日曆訊號）：當日收市嘅權重偏離。"""
    n = len(rs); thr = np.zeros((len(DELTAS), n)); cal = np.zeros(n); w = np.full(len(DELTAS), 0.6); wc = 0.6
    for t in range(n):
        g = w * (1 + rs[t]); w = g / (g + (1 - w) * (1 + rb[t])); thr[:, t] = w - 0.6
        w = np.where(np.abs(w - 0.6) >= np.array(DELTAS), 0.6, w)           # 偏離 ≥ δ → 調返（δ＝0 即每日調）
        gc = wc * (1 + rs[t]); wc = gc / (gc + (1 - wc) * (1 + rb[t])); cal[t] = wc - 0.6
        if last[t]:
            wc = 0.6
    return thr.mean(axis=0), cal


def momentum(xa):
    c = np.log1p(xa).cumsum(); sg = lambda k: np.sign(c - c.shift(k))  # noqa: E731
    med = sum(sg(k) for k in range(11, 21)) / 10.0; slow = sum(sg(k) for k in (21, 42, 63, 126, 252)) / 5.0
    return (med + slow) / 2.0


def nw(X, y, lags=10):
    X = np.asarray(X, float); y = np.asarray(y, float); XtXi = np.linalg.inv(X.T @ X); b = XtXi @ X.T @ y; e = y - X @ b; Xe = X * e[:, None]; S = Xe.T @ Xe
    for L in range(1, lags + 1):
        G = Xe[L:].T @ Xe[:-L]; S += (1 - L / (lags + 1.0)) * (G + G.T)
    V = XtXi @ S @ XtXi; return b, b / np.sqrt(np.diag(V))


def frame():
    s = B6.ohlc("^GSPC").c; s = s[(s > 0) & (s.index.dayofweek < 5)]; zn = B6.ohlc("ZN=F").c; zn = zn[zn > 0]
    z = pd.DataFrame({"s": s, "b": zn}).dropna(); z = z[z.index >= "2000-09-20"]; z["rs"] = z.s.pct_change(); z["rb"] = z.b.pct_change(); z = z.dropna()
    per = z.index.to_period("M"); z["rev"] = z.groupby(per).cumcount(ascending=False); z["last"] = z.rev == 0; z["w4"] = (z.rev <= 4).astype(float)
    z["thr"], z["cal"] = signals(z.rs.to_numpy(), z.rb.to_numpy(), z["last"].to_numpy()); z["xa"] = z.rs - z.rb; z["mom"] = momentum(z.xa)
    z["y"] = z.xa.shift(-1); z["ys"] = z.rs.shift(-1); return z.dropna()


def reg(z):
    X = np.c_[np.ones(len(z)), z.thr, z.cal, z.w4, z.cal * z.w4, z.mom, z.xa]; b, t = nw(X, z.y); return {"thr": (b[1], t[1]), "cal": (b[2], t[2]), "calw4": (b[4], t[4]), "mom": (b[5], t[5]), "n": len(z)}


def sharpe(x):
    return float(x.mean() / x.std() * np.sqrt(252)) if x.std() > 0 else 0.0


def main():
    z = frame(); f = lambda v: f"{v[0]:+.3f}（t {v[1]:+.2f}）"  # noqa: E731
    W = {"A 2000-10–2020-12": z[(z.index >= A0) & (z.index <= A1)], "B 2021-01–2026-10": z[(z.index >= B0) & (z.index <= B1)], "原文窗口內 2000-10–2023-03": z[(z.index >= A0) & (z.index <= "2023-03-17")],
         "純樣本外 2023-04–2026-10": z[(z.index >= "2023-04-01") & (z.index <= B1)]}
    R = {k: reg(v) for k, v in W.items()}
    L = ["# #1520–#1522：重現 Harvey 等嘅再平衡訊號；假設 H3；近年策略表現", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；標普 ^GSPC、美債期貨 ZN=F 日線；{z.index[0]:%Y-%m-%d}–{z.index[-1]:%Y-%m-%d}；只讀研究",
         "- 原文（期貨，1997-09–2023-03）表 1 第 (1) 欄：門檻訊號 −0.414、日曆訊號×月尾 −0.303、日曆訊號 +0.055", "",
         "| 窗口 | 日數 | 門檻訊號 | 日曆訊號×月尾 5 日 | 日曆訊號（其他日子） | 動量 |", "|---|---|---|---|---|---|"]
    for k, r in R.items():
        L.append(f"| {k} | {r['n']:,} | {f(r['thr'])} | {f(r['calw4'])} | {f(r['cal'])} | {f(r['mom'])} |")
    ra, rb_ = R["A 2000-10–2020-12"], R["B 2021-01–2026-10"]; ok20 = ra["thr"][0] < 0 and ra["thr"][1] <= -2.0 and ra["calw4"][0] < 0 and ra["calw4"][1] <= -2.0
    L += ["", f"## #1520 重現：{'✅ 合格（兩個訊號喺 A 段都顯著為負，同原文一致）' if ok20 else '❌ 唔合格（A 段重現唔到原文結果；以下 #1521 唔作解讀）'}", ""]
    zz = z[(z.index >= A0) & (z.index <= B1)].copy(); d = (zz.index >= B0).astype(float)
    X = np.c_[np.ones(len(zz)), zz.thr, zz.cal, zz.w4, zz.cal * zz.w4, zz.mom, zz.xa, d, zz.thr * d, zz.cal * zz.w4 * d]; b, t = nw(X, zz.y)
    c1 = rb_["thr"][0] < 0 and rb_["thr"][1] <= -2.0; c2 = rb_["calw4"][1] > -2.0; c3 = b[9] > 0 and t[9] >= 2.0
    v21 = "（#1520 重現唔合格，唔作解讀）" if not ok20 else ("✅ 支持" if c1 and c2 and c3 else ("❌ 否定：門檻訊號近年都失效（兩樣都消退）" if not c1 else ("❌ 否定：日曆訊號喺原文口徑近年仍然有效" if not c2 else "未能判斷（門檻仍有效、日曆唔顯著，但日曆嘅變化本身未夠顯著）")))
    L += ["## #1521 假設 H3：按月尾 → 按偏離即時調", "", f"- (i) B 段門檻訊號 {f(rb_['thr'])} → {'✓' if c1 else '✗'}；(ii) B 段 日曆訊號×月尾 {f(rb_['calw4'])} → {'✓ 唔顯著' if c2 else '✗ 仍然顯著'}；(iii) 日曆訊號×月尾 喺 B 段嘅變化 {b[9]:+.3f}（t {t[9]:+.2f}）→ {'✓' if c3 else '✗'}",
          f"- 門檻訊號喺 B 段嘅變化 {b[8]:+.3f}（t {t[8]:+.2f}）", f"- 判決：**{v21}**", ""]
    # ---- 1522
    pos_t = -z.thr / 0.015; pos_c = np.where(z.w4 > 0, -np.sign(z.cal), 0.0); pos = (pos_t + pos_c) / 2.0
    xa = pos * z.y; eq = pos * z.ys; cost = pos.diff().abs().fillna(0) * 0.0002; eqn = eq - cost
    L += ["## #1522 描述性：近年賺唔賺（年化 Sharpe；倉位照原文第 4 節，唔做月頭回吐嗰日）", "", "| 版本 | 2000-10–2020 | 2021–26 | 2023-04–2026-10 | 2021 起逐年回報 |", "|---|---|---|---|---|"]
    for nm, x in (("(a) 標普 − 美債（原文口徑，未扣成本）", xa), ("(b) 只做標普（未扣成本）", eq), ("(c) 只做標普，扣成本 0.02% 單邊", eqn), ("　其中：只用門檻腳，扣成本", (pos_t / 2.0) * z.ys - (pos_t / 2.0).diff().abs().fillna(0) * 0.0002),
                  ("　其中：只用日曆腳，扣成本", pd.Series(pos_c / 2.0, index=z.index) * z.ys - pd.Series(pos_c / 2.0, index=z.index).diff().abs().fillna(0) * 0.0002)):
        yr = x[x.index >= B0].groupby(x[x.index >= B0].index.year).sum()
        L.append(f"| {nm} | {sharpe(x[(x.index >= A0) & (x.index <= A1)]):.2f} | {sharpe(x[x.index >= B0]):.2f} | {sharpe(x[x.index >= '2023-04-01']):.2f} | " + "、".join(f"{y} {100 * v:+.1f}%" for y, v in yr.items()) + " |")
    L += ["", f"- 平均持倉（絕對值）{pos.abs().mean():.2f} 倍、每日平均換手 {pos.diff().abs().mean():.3f}；回報係以 1 倍名義本金計，冇槓桿調整", ""]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
