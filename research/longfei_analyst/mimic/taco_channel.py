"""🔵 TACO 通道（SPX 現貨日線）——使用者 10-24／11-17 SPX 篇。

下緣：2025/4/7 低點 4,835.04 連 2026/3/30 低點 6,316.91（Yahoo ^GSPC 日線；使用者寫 3/31，4 小時圖低點落喺 3/30 美東時段），
再按使用者 11/17「通道下緣 7,289」對正（Yahoo 算出 7,280，差 9 點）。
上緣：平行，穿過 2025/10/29 高點 6,920.34（4/7 之後離下緣最遠嘅高點，寬度 1,225 點，同使用者圖量出嚟一致）。中線＝下緣＋612.5。

用法：python3 research/longfei_analyst/mimic/taco_channel.py --src <VCP 分支抽出目錄> --out <png> [--since 2025-03-01]
<src> 要有 data/equities/us/_GSPC/prices_2025.csv、prices_2026.csv（breadth_weekly.py 嘅 extract 會抽）。
"""
from __future__ import annotations

import argparse
import csv
import datetime as D
import os
from pathlib import Path

A_DATE, A_LOW = "2025-04-07", 4835.04
B_DATE, B_LOW = "2026-03-30", 6316.9102
ANCHOR_DATE, ANCHOR = "2026-11-17", 7289.0      # 使用者 11/17 數字
WIDTH = 1225.0                                   # 上緣穿 2025/10/29 高 6,920.34
GAP = (7314, 7370, "2026-07-30", "7/30 缺口 7,314-7,370")
SLOPE = (B_LOW - A_LOW) / (D.date.fromisoformat(B_DATE).toordinal() - D.date.fromisoformat(A_DATE).toordinal())


def lower(day: str) -> float:
    return ANCHOR + SLOPE * (D.date.fromisoformat(day).toordinal() - D.date.fromisoformat(ANCHOR_DATE).toordinal())


def ma4h_spx(es_path, spx_close):
    """SPX 4 小時近似均線：TradingView SPX 4 小時 K 每日兩支（09:30-13:30、13:30-16:00）。
    用 ES 1 小時線（美東時間）嘅 12:00 嗰支收市（≈13:00）同 15:00 嗰支收市（16:00）做兩支 K 嘅收市，
    再用當日基差（ES 16:00 − SPX 收市）換算成 SPX，然後計 50／100／200 SMA。
    核對：10/23 使用者 50/100/200＝7,729.31/7,700.64/7,605.83，近似＝7,729.49/7,701.45/7,605.79。
    回傳 {日期: {50: v, 100: v, 200: v}}（取當日 16:00 嗰支）。"""
    import json
    h1 = json.load(open(es_path))["h1"]
    by = {}
    for t_, o, h, l, c in h1:
        d, hh = t_.split(" ")
        by.setdefault(d, {})[hh] = c
    bars = []
    for d in sorted(by):
        if d not in spx_close or "15:00" not in by[d]:
            continue
        basis = by[d]["15:00"] - spx_close[d]
        for hh in ("12:00", "15:00"):
            if hh in by[d]:
                bars.append((d, hh, by[d][hh] - basis))
    out = {}
    for i, (d, hh, _) in enumerate(bars):
        if hh != "15:00":
            continue
        out[d] = {n: sum(b[2] for b in bars[i - n + 1:i + 1]) / n for n in (50, 100, 200) if i >= n - 1}
    return out


def notes(ax, rows, keep, alld, lower_fn):
    """使用者 10/24、11/17 SPX 4 小時圖嘅標註同劇本箭咀（位置按日線重畫）。"""
    days = [rows[i][0] for i in keep]
    px = {rows[i][0]: rows[i] for i in keep}

    def xi(d):
        return next((k for k, x in enumerate(alld) if x >= d), len(alld) - 1)

    def lo_of(d):
        return px[days[xi(d)]][3] if xi(d) < len(days) else None

    def hi_of(d):
        return px[days[xi(d)]][2] if xi(d) < len(days) else None
    Y = "#ffeb3b"
    arrow = dict(arrowstyle="-|>", color=Y, lw=2.2)
    items = [  # (日期, 指向價, 文字, 文字相對位移)
        ("2026-02-25", hi_of("2026-02-25"), "2026年初\n橫盤後均線糾結\n往下跌破", +320),
        ("2026-03-09", lo_of("2026-03-09"), "2026年3-4月\n跌破4小時200MA\n出現較強空方趨勢", -330, -22),
        ("2026-09-16", lo_of("2026-09-16"), "9/16 低點 7,507\n今年反彈後第一次回測\n4小時200MA", -300),
        ("2026-10-14", hi_of("2026-10-14"), "橫盤後均線糾結", +260),
        ("2026-11-17", lo_of("2026-11-17"), "11/17 低點 7,288.34", -260),
    ]
    for it in items:
        d, y, txt, dy = it[:4]
        dx = it[4] if len(it) > 4 else 0
        if y is None:
            continue
        x = xi(d)
        ax.annotate(txt, (x, y), (x + dx, y + dy), color="#ffffff", ha="center", va="bottom" if dy > 0 else "top",
                    fontsize=10.5, arrowprops=arrow)
    # 10/23 收市劇本箭咀（使用者 10/24）
    x0 = xi("2026-10-23")
    y0 = px[days[x0]][4] if x0 < len(days) else None
    if y0:
        xu = x0 + 8
        yu = lower_fn(alld[xu]) + WIDTH / 2
        ax.annotate("", (xu, yu), (x0 + 1, y0 + 15), arrowprops=dict(arrowstyle="-|>", color="#26c6da", lw=2))
        ax.text(xu + 1, yu + 10, "如守住4小時200MA\n目標是回測通道中線", color="#26c6da", fontsize=10.5, va="bottom")
        xd = x0 + 20
        ax.annotate("", (xd, (GAP[0] + GAP[1]) / 2), (x0 + 1, y0 - 15), arrowprops=dict(arrowstyle="-|>", color="#ec407a", lw=2))
        ax.text(xd + 2, (GAP[0] + GAP[1]) / 2 + 160, "如跌破4小時200MA\n會出現較強空方趨勢", color="#ec407a", fontsize=10.5, va="bottom")
    xe = len(alld) - 12
    ax.text(xe, lower_fn(alld[xe]) - 620, "這條上升通道\n可稱為 TACO 通道", color="#ffffff", fontsize=15, ha="center",
            va="top", style="italic")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--since", default="2025-03-01")
    ap.add_argument("--ahead", type=int, default=60, help="右邊延伸幾多個交易日")
    ap.add_argument("--es", help="GCS ops/longfei/analyst/data/ES.json 本地副本：有就畫 SPX 4 小時近似均線（代替日線均線）")
    ap.add_argument("--no-notes", action="store_true", help="唔畫使用者 10/24 嗰套標註同劇本箭咀")
    a = ap.parse_args()
    rows = []
    for y in (2025, 2026):
        p = Path(a.src) / f"data/equities/us/_GSPC/prices_{y}.csv"
        if p.exists():
            rows += [(r["Date"], float(r["Open"]), float(r["High"]), float(r["Low"]), float(r["Close"]))
                     for r in csv.DictReader(open(p)) if r.get("Close")]
    closes = [r[4] for r in rows]
    sma = {n: [sum(closes[max(0, i - n + 1):i + 1]) / n if i >= n - 1 else None for i in range(len(rows))] for n in (50, 100, 200)}
    keep = [i for i, r in enumerate(rows) if r[0] >= a.since]

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    for f in ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"):
        if os.path.exists(f):
            font_manager.fontManager.addfont(f)
            plt.rcParams["font.family"] = font_manager.FontProperties(fname=f).get_name()
            break
    fig, ax = plt.subplots(figsize=(16, 8.8), dpi=125)
    fig.patch.set_facecolor("#131722"); ax.set_facecolor("#131722")
    xs = list(range(len(keep)))
    for x, i in zip(xs, keep):
        _, o, h, l, c = rows[i]
        col = "#26a69a" if c >= o else "#ef5350"
        ax.vlines(x, l, h, color=col, lw=0.8)
        ax.vlines(x, min(o, c), max(o, c), color=col, lw=2.6)
    ma4 = ma4h_spx(a.es, {r[0]: r[4] for r in rows}) if a.es else None
    for n, col in ((50, "#ff9800"), (100, "#4caf50"), (200, "#e53935")):
        if ma4:
            ys = [ma4.get(rows[i][0], {}).get(n) for i in keep]
            lastv = next((v for v in reversed(ys) if v), None)
            ax.plot(xs, ys, color=col, lw=1.4, label=f"4H MA {n}（ES 換算近似）  {lastv:,.2f}")
        else:
            ax.plot(xs, [sma[n][i] for i in keep], color=col, lw=1.2, label=f"SMA {n}  {sma[n][-1]:,.2f}")
    # 交易日 → 日曆日：已知部分用真日期，右邊延伸按 7/5 推
    days = [rows[i][0] for i in keep]
    last = D.date.fromisoformat(days[-1])
    ext = [(last + D.timedelta(days=round(k * 7 / 5))).isoformat() for k in range(1, a.ahead + 1)]
    allx = list(range(len(days) + len(ext))); alld = days + ext
    lo = [lower(d) for d in alld]
    ax.plot(allx, lo, color="#2962ff", lw=2, label="TACO 通道下緣")
    ax.plot(allx, [v + WIDTH for v in lo], color="#2962ff", lw=2, label="TACO 通道上緣")
    ax.plot(allx, [v + WIDTH / 2 for v in lo], color="#d1d4dc", lw=1.4, ls="--", label="通道中線")
    g0 = days.index(next(d for d in days if d >= GAP[2]))
    ax.add_patch(plt.Rectangle((g0, GAP[0]), len(days) + 25 - g0, GAP[1] - GAP[0], facecolor="#d1d4dc", alpha=0.18,
                               edgecolor="#ffffff", lw=1))
    ax.text(g0 + 3, (GAP[0] + GAP[1]) / 2, GAP[3], color="#ffeb3b", fontsize=12, va="center", style="italic")
    for d, txt, y in ((A_DATE, "2025/4/7 低點", A_LOW), (B_DATE, "2026/3/30-31 低點", B_LOW)):
        if d in days:
            x = days.index(d)
            ax.annotate(txt, (x, y), (x, y - 260), color="#ffffff", ha="center", fontsize=11,
                        arrowprops=dict(arrowstyle="-|>", color="#ffeb3b", lw=2))
    xl = len(days) - 1
    if not a.no_notes:
        notes(ax, rows, keep, alld, lower)
    ax.text(len(allx) - 2, lo[-1] - 420, f"TACO 通道（2025/4/7－2026/3/31 低點）\n11/17 下緣 {ANCHOR:,.0f}　中線 {ANCHOR + WIDTH / 2:,.0f}　上緣 {ANCHOR + WIDTH:,.0f}",
            color="#ffffff", fontsize=12, ha="right", va="top", style="italic")
    lo_all = min(rows[i][3] for i in keep); hi_all = max(rows[i][2] for i in keep)
    ax.set_ylim(lo_all - 300, max(hi_all, lower(alld[-1]) + WIDTH / 2) + 250)
    ax.set_xlim(-2, len(allx) + 2)
    ticks = [i for i, d in enumerate(alld) if i == 0 or d[:7] != alld[i - 1][:7]]
    ticks = ticks[::2] if len(ticks) > 16 else ticks
    ax.set_xticks(ticks); ax.set_xticklabels([alld[i][:7] for i in ticks], color="#d1d4dc", fontsize=9)
    ax.yaxis.tick_right(); ax.tick_params(colors="#d1d4dc")
    for s in ax.spines.values():
        s.set_color("#2a2e39")
    ax.grid(color="#2a2e39", lw=0.5)
    r = rows[-1]
    ax.set_title(f"S&P 500 Index（SPX）· 1D   O{r[1]:,.2f} H{r[2]:,.2f} L{r[3]:,.2f} C{r[4]:,.2f}  ({r[0]})",
                 color="#d1d4dc", loc="left", fontsize=12)
    ax.legend(loc="upper left", facecolor="#131722", labelcolor="#d1d4dc", fontsize=10)
    fig.text(0.01, 0.985, "分析專欄模仿使用者畫法：下緣按使用者 11/17 數字 7,289 對正；上緣平行穿 2025/10/29 高點", color="#787b86", fontsize=9, va="top")
    fig.tight_layout(rect=(0, 0, 1, 0.975))
    fig.savefig(a.out, facecolor=fig.get_facecolor())
    print(a.out, "11/17 下緣", ANCHOR, "斜率/日曆日", round(SLOPE, 3), "最新", r[0], r[4], "當日下緣", round(lower(r[0]), 1))


if __name__ == "__main__":
    main()
