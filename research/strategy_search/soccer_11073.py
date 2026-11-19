"""[IDEAS #11073] 假設 R74：國家隊喺大賽輸波，翌日該國股市跑輸（Edmans–García–Norli 2007 發表後樣本外）。規格同門檻以 IDEAS 預先登記為準（11-17 13:10 UTC），只測一次。
數據：martj42/international_results 嘅 results.csv（只當數據讀，放本機 SOCCER_CSV，唔入 repo）；Yahoo 日線（premia_1453.series）。
用法：SOCCER_CSV=<本機 results.csv> python3 -I research/strategy_search/soccer_11073.py（-I 會令 sys.path 冇當前目錄，腳本自己加返 HERE）→ SOCCER_11073.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "SOCCER_11073.md")
CSV = os.environ.get("SOCCER_CSV", "/tmp/results.csv")
TEAMS = {"Germany": "^GDAXI", "England": "^FTSE", "France": "^FCHI", "Spain": "^IBEX", "Netherlands": "^AEX", "Brazil": "^BVSP", "Japan": "^N225", "South Korea": "^KS11",
         "Mexico": "^MXX", "Australia": "^AXJO", "Switzerland": "^SSMI", "Belgium": "^BFX"}
CUPS = {"FIFA World Cup", "UEFA Euro", "Copa América", "AFC Asian Cup"}
PUB, MID, END, COST = "2005-01-01", "2016-01-01", "2026-10-31", 0.0003


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    R = pd.DataFrame({k: PM.series(tk) for k, tk in TEAMS.items()}); R = R[(R.index >= "1989-01-01") & (R.index <= END)].pct_change(fill_method=None).where(lambda x: x.abs() < 0.25)
    m = pd.read_csv(CSV, dtype=str); m = m[m.tournament.isin(CUPS)].copy(); m["date"] = pd.to_datetime(m.date); m = m[(m.date >= "1990-01-01") & (m.date <= END)]
    m["hs"], m["as_"] = m.home_score.astype(float), m.away_score.astype(float); rows = []
    for _, x in m.iterrows():
        for team, opp_score, own_score in ((x.home_team, x.as_, x.hs), (x.away_team, x.hs, x.as_)):
            if team not in TEAMS or own_score == opp_score:
                continue
            k = R.index.searchsorted(x.date, side="right")   # 比賽日之後第一個交易日
            if k >= len(R) or (R.index[k] - x.date).days > 5:
                continue
            row = R.iloc[k]; own = row[team]; others = row.drop(team).mean()
            if np.isfinite(own) and np.isfinite(others):
                rows.append((x.date, team, x.tournament, "輸" if own_score < opp_score else "贏", own - others, own))
    E = pd.DataFrame(rows, columns=["d", "team", "cup", "res", "ex", "raw"]).sort_values("d")
    ts = lambda s: float(s.mean() / s.std(ddof=1) * np.sqrt(len(s))) if len(s) > 5 else float("nan")  # noqa: E731
    L = E[(E.res == "輸") & (E.d >= PUB)]; Wn = E[(E.res == "贏") & (E.d >= PUB)]; pre = E[(E.res == "輸") & (E.d < PUB)]
    a, b = L[L.d < MID], L[L.d >= MID]; l3 = L[L.d >= "2023-11-01"]; T = -L.raw - COST
    c1 = L.ex.mean() < 0 and ts(L.ex) <= -2.5; c2 = a.ex.mean() < 0 and b.ex.mean() < 0 and abs(b.ex.mean()) >= 0.8 * abs(a.ex.mean()); c3 = len(l3) > 0 and l3.ex.mean() < 0
    c4 = T.mean() > 0 and ts(T) >= 2.0; c5 = Wn.ex.mean() > L.ex.mean(); ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11073：假設 R74 國家隊大賽輸波 → 翌日股市跑輸", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；12 國；大賽決賽週（世界盃、歐國盃、美洲盃、亞洲盃），只用比分（十二碼當和）；超額＝該國指數翌日回報 − 其他 11 個平均；只讀研究，只測一次", "",
           "| 組 | 次數 | 平均超額 | t | 為負 |", "|---|---|---|---|---|"]
    for lab, s in (("**輸波（2005 起）**", L.ex), ("2005–2015", a.ex), ("2016–2026", b.ex), ("最近 3 年", l3.ex), ("贏波（2005 起，只報）", Wn.ex), ("只報：發表前輸波（1990–2004）", pre.ex)):
        out.append(f"| {lab} | {len(s)} | {pc(s.mean()) if len(s) else '—'} | {ts(s):+.2f} | {100 * (s < 0).mean() if len(s) else 0:.0f}% |")
    out += ["", f"- 交易口徑（輸波翌日沽該國指數，扣 0.03%）：每次淨 {pc(T.mean())}（t {ts(T):+.2f}）",
            "- 按比賽（2005 起輸波）：" + "、".join(f"{c} {len(g)} 次 {pc(g.ex.mean())}" for c, g in L.groupby("cup")),
            f"- (1) 平均 < 0、t ≤ −2.5：{'✓' if c1 else '✗'}；(2) 兩段：{'✓' if c2 else '✗'}；(3) 近 3 年：{'✓' if c3 else '✗'}；(4) 交易口徑：{'✓' if c4 else '✗'}；(5) 贏 > 輸：{'✓' if c5 else '✗'}", "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
