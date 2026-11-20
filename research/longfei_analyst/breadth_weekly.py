"""SPX vs 市場寬度（快）週報——近似 MMTW（使用者 11-17：「SPX 對市場寬度指標你每一個星期update俾我」，揀 MMTW；
數據來源先用做法 2：repo 自己嘅美股計近似值，等使用者由另一個 Claude 送真 MMTW 讀數）。

寬度＝收市高過 20 日簡單均線嘅股票百分比。成分：VCP 分支 data/equities/us 全部個股（約 740 隻，
以標普 500 現任＋歷史成分為主），排除指數（_ 開頭）同 ETF（SPY、RSP）。另計標普 500 當日成分（PIT 名單）做對照。
MMTW 係全美幾千隻股票，所以呢個只係近似值，數字會有差距（11/16：近似 55.9% vs 使用者 MMTW 39.01%）。

真 MMTW 讀數：TradingView 警報（action=breadth_push）存 GCS ops/longfei/analyst/breadth/mmtw/history.json；人手亦可寫 research/longfei_analyst/breadth/mmtw_manual.json（[{"date": "YYYY-MM-DD", "mmtw": 39.01, "source": "..."}]），
週報會優先用、並排列出同近似值嘅差距。

用法：
    python3 research/longfei_analyst/breadth_weekly.py --out research/longfei_analyst/breadth/<日期>
    （會 git fetch VCP 分支 claude/gifted-carson-v2tvhw 再 git archive 抽 2025-2026 價格）
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import tarfile
import tempfile
from pathlib import Path

VCP_BRANCH = "claude/gifted-carson-v2tvhw"
ROOT = Path(__file__).resolve().parents[2]
MANUAL = ROOT / "research/longfei_analyst/breadth/mmtw_manual.json"
LEVELS = [(85, "Euphoria"), (75, "Greed"), (25, "Fear"), (15, "Capitulation")]
EXCLUDE = {"SPY", "RSP"}


def load_mmtw():
    """真 MMTW：GCS ops/longfei/analyst/breadth/mmtw/history.json（TradingView 警報經 breadth_push 存）
    ＋ mmtw_manual.json（人手貼）；同日以人手檔為準（11-20 發現舊警報推送遲一日：
    11-18 收到嘅 29.55 其實係 11-17、11-19 收到嘅 30.88 其實係 11-18，人手檔係 TradingView 日線核對過嘅數）。"""
    rows, manual = {}, {}
    if MANUAL.exists():
        manual = {r["date"]: r for r in json.loads(MANUAL.read_text())}
    try:
        from google.cloud import storage
        b = storage.Client().bucket("zhuge-risk-manager-bucket").blob("ops/longfei/analyst/breadth/mmtw/history.json")
        if b.exists():
            for r in json.loads(b.download_as_bytes()):
                if isinstance(r, dict) and r.get("date") and r.get("mmtw") is not None:
                    rows[r["date"]] = r
    except Exception as exc:  # 冇憑證／網絡就只用人手檔
        print(f"（讀唔到 GCS MMTW：{exc}）")
    rows.update(manual)
    return [rows[d] for d in sorted(rows)]


def extract(work: Path) -> Path:
    subprocess.run(["git", "-C", str(ROOT), "fetch", "-q", "origin", VCP_BRANCH], check=True)
    names = subprocess.run(["git", "-C", str(ROOT), "ls-tree", "-r", "--name-only", "FETCH_HEAD", "data/equities/us"],
                           check=True, capture_output=True, text=True).stdout.split()
    want = [n for n in names if n.endswith(("prices_2025.csv", "prices_2026.csv"))]
    tar = work / "a.tar"
    with open(tar, "wb") as f:
        subprocess.run(["git", "-C", str(ROOT), "archive", "FETCH_HEAD", "universes/sp500", *want], check=True, stdout=f)
    with tarfile.open(tar) as t:
        t.extractall(work, filter="data")
    return work


def load(src: Path):
    px = {}
    base = src / "data/equities/us"
    for t in os.listdir(base):
        rows = []
        for y in (2025, 2026):
            p = base / t / f"prices_{y}.csv"
            if p.exists():
                rows += [(r["Date"], float(r["Close"])) for r in csv.DictReader(open(p)) if r.get("Close")]
        if rows:
            px[t] = rows
    mem = list(csv.DictReader(open(src / "universes/sp500/membership.csv")))
    return px, mem


def breadth(px, mem, n=20):
    """回傳 [(date, pct_all, n_all, pct_sp500, n_sp500)]。"""
    stocks = {t: r for t, r in px.items() if not t.startswith("_") and t not in EXCLUDE}
    days = sorted({d for d, _ in px["_GSPC"]})
    closes = {t: dict(r) for t, r in stocks.items()}
    order = {t: [d for d, _ in r] for t, r in stocks.items()}
    idx = {t: {d: i for i, d in enumerate(order[t])} for t in stocks}
    out = []
    for d in days:
        if d < "2025-03-01":
            continue
        sp = {r["ticker"] for r in mem if r["start"] <= d and (not r["end"] or r["end"] > d)}
        ua = ta = us = ts = 0
        for t, r in stocks.items():
            i = idx[t].get(d)
            if i is None or i < n - 1:
                continue
            win = [c for _, c in r[i - n + 1:i + 1]]
            above = r[i][1] > sum(win) / n
            ta += 1
            ua += above
            if t in sp:
                ts += 1
                us += above
        if ta:
            out.append((d, round(100 * ua / ta, 2), ta, round(100 * us / ts, 2) if ts else None, ts))
    return out


def chart(series, px, out: Path, manual):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    from matplotlib import font_manager
    from datetime import date
    for f in ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"):
        if os.path.exists(f):
            font_manager.fontManager.addfont(f)
            plt.rcParams["font.family"] = font_manager.FontProperties(fname=f).get_name()
            break
    dts = [date.fromisoformat(s[0]) for s in series]
    spx = dict(px["_GSPC"]); rsp = dict(px["RSP"])
    fig, ax = plt.subplots(figsize=(16, 8.4), dpi=125)
    fig.patch.set_facecolor("#131722"); ax.set_facecolor("#131722")
    ax.plot(dts, [s[1] for s in series], color="#2962ff", lw=1.3, label="寬度（近似 MMTW，收市高過 20 日線 %）")
    if manual:
        md = [date.fromisoformat(m["date"]) for m in manual if m["date"] >= series[0][0]]
        mv = [m["mmtw"] for m in manual if m["date"] >= series[0][0]]
        if len(md) > 3:
            ax.plot(md, mv, color="#ffeb3b", lw=1.6, label="MMTW（TradingView）")
        else:
            ax.scatter(md, mv, color="#ffeb3b", zorder=5, s=28, label="MMTW（TradingView）")
    for lv, name in LEVELS:
        ax.axhline(lv, color="#26a69a" if lv > 50 else "#ef5350", ls="--", lw=1)
        ax.text(dts[-1], lv + 1, f" {'>' if lv > 50 else '<'}{lv}% {name}", color="#d1d4dc", fontsize=10, ha="right")
    ax.set_ylim(0, 100)
    ax.tick_params(colors="#d1d4dc"); ax.yaxis.tick_right()
    a2 = ax.twinx(); a3 = ax.twinx()
    a2.plot(dts, [spx.get(s[0]) for s in series], color="#ff9800", lw=1.4, label="SPX")
    a3.plot(dts, [rsp.get(s[0]) for s in series], color="#ab47bc", lw=1.4, label="RSP")
    for a in (a2, a3):
        a.set_yticks([]); a.set_facecolor("none")
    a2.yaxis.tick_left(); a2.tick_params(colors="#ff9800")
    s_vals = [spx.get(s[0]) for s in series]; r_vals = [rsp.get(s[0]) for s in series]
    a2.set_ylim(min(s_vals) * 0.9, max(s_vals) * 1.02); a3.set_ylim(min(r_vals) * 0.9, max(r_vals) * 1.02)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    for sp in list(ax.spines.values()):
        sp.set_color("#2a2e39")
    h = [l for a in (ax, a2, a3) for l in a.get_legend_handles_labels()[0]]
    lab = [l for a in (ax, a2, a3) for l in a.get_legend_handles_labels()[1]]
    ax.legend(h, lab, loc="upper left", facecolor="#131722", labelcolor="#d1d4dc", fontsize=10)
    ax.set_title("SPX vs 市場寬度（快）近似值", color="#d1d4dc", fontsize=15)
    fig.text(0.01, 0.01, "分析專欄自算：數據包美股收市高過 20 日均線百分比，只係近似 MMTW", color="#787b86", fontsize=9)
    fig.tight_layout()
    fig.savefig(out, facecolor=fig.get_facecolor())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--src", help="已抽好嘅目錄（唔畀就自己 git archive）")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(a.src) if a.src else extract(Path(tmp))
        px, mem = load(src)
        series = breadth(px, mem)
        manual = load_mmtw()
        chart(series, px, out / "breadth.png", manual)
        spx = dict(px["_GSPC"]); rsp = dict(px["RSP"])
    last = series[-1]
    wk = [s for s in series if s[0] <= series[-6][0]][-1] if len(series) > 6 else series[0]
    lows = [s for s in series if s[1] < 25]
    summary = {
        "date": last[0], "breadth_approx": last[1], "n": last[2], "sp500_pct20": last[3],
        "week_ago": {"date": wk[0], "breadth_approx": wk[1]},
        "spx": spx.get(last[0]), "spx_week_ago": spx.get(wk[0]), "rsp": rsp.get(last[0]), "rsp_week_ago": rsp.get(wk[0]),
        "last_below_25": lows[-1][0] if lows else None,
        "min_52w": min(series[-252:], key=lambda s: s[1])[:2],
        "manual_mmtw": manual[-1] if manual else None,
        "last_10": series[-10:],
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    with open(out / "series.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date", "breadth_approx", "n", "sp500_pct20", "n_sp500"]); w.writerows(series)
    print(json.dumps({k: v for k, v in summary.items() if k != "last_10"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
