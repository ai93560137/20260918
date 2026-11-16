"""由 IDEAS.md 嘅 🌌 天覆陣各列產生研究索引 research/TIANFU_RESEARCH_INDEX.md（使用者 11-16 經總指揮：「將所有天覆之前研究結果分開 俾晒助手」）。
頭幾節（真倉／影子／線索／方法／數據）係人手寫；逐條清單係按關鍵字自動分類，以 IDEAS.md 原文為準。
用法：python3 research/strategy_search/build_tianfu_index.py"""
import collections
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", ".."); OUT = os.path.join(HERE, "..", "TIANFU_RESEARCH_INDEX.md")
MKT = [("日本 NISA／日本基金", ("NISA", "投信", "toushin", "日本基金", "定投")), ("恒指／盈富／南向", ("恒指", "恒生", "港股", "盈富", "南向", "HSI", "2800", "港元", "H 股", "澳門")),
       ("加密貨幣", ("BTC", "比特幣", "加密", "ETH")), ("白銀", ("白銀", "XAG")), ("利率／債券", ("美債", "國債", "利率", "債", "Treasury", "TLT", "ZN")), ("能源／商品", ("原油", "能源", "OIL", "銅", "商品", "布蘭特")),
       ("股指（美、歐、日）", ("標普", "納指", "SP500", "NAS100", "美股", "UK100", "DAX", "股指", "日經", "GER40", "富時", "指數")), ("外匯", ("USDJPY", "EURUSD", "外匯", "貨幣", "歐元", "日圓", "美元兌", "GBP", "AUD", "FX")),
       ("黃金", ("XAU", "黃金", "金價", "金"))]
ORDER = [m for m, _ in MKT] + ["其他"]
CAT = [("✅", "✅ 合格／支持（用冇用以第 1 節同 POSITIONS.md 為準）"), ("🟡", "🟡 接近合格／有線索／未能判斷"), ("🧪", "🧪 未完（待跑／待數據）"), ("❌", "❌ 唔合格／棄用"), ("📎", "📎 其他（描述性、批次總列、承上）")]


def classify(cells):
    tail = cells[-3:]; lead = [c.lstrip("*（( ") for c in tail]; txt = " ".join(tail)
    if any(c.startswith(("待跑", "待數據", "待 ")) or c in ("待跑", "待數據") for c in lead):
        return "🧪"
    bad = any(c.startswith(("❌", "棄用")) for c in lead); good = any(c.startswith("✅") for c in lead) or "**實倉" in txt
    near = any(k in txt for k in ("未能判斷", "接近", "線索", "差少少", "有苗頭", "部分支持", "部分新"))
    if good and not bad:
        return "✅"
    if good and bad:
        return "🟡"
    if bad:
        return "🟡" if ("未能判斷" in txt and not any(c.startswith("❌") for c in lead)) else "❌"
    if near:
        return "🟡"
    if any(k in txt for k in ("唔合格", "冇發現", "證偽", "未過")):
        return "❌"
    return "📎"


def market(cells):
    txt = cells[1] + " " + (cells[2] if len(cells) > 2 else "")
    for m, keys in MKT:
        if any(k in txt for k in keys):
            return m
    return "其他"


def verdict(cells):
    for c in reversed(cells[-3:]):
        s = c.lstrip("*（( ")
        if s.startswith(("❌", "✅", "待", "未能", "完成", "結果", "唔支持", "結論")) or len(c) > 60:
            return c
    return cells[-1]


def clean(s, n):
    s = re.sub(r"\s+", " ", s.replace("|", "／")).strip(); return s if len(s) <= n else s[:n] + "…"


HEAD = open(os.path.join(HERE, "tianfu_index_head.md"), encoding="utf-8").read()


def main():
    rows = [x for x in open(os.path.join(ROOT, "IDEAS.md"), encoding="utf-8").read().split("\n") if x.startswith("|") and "🌌" in x]
    G = collections.defaultdict(lambda: collections.defaultdict(list)); cnt = collections.Counter()
    for x in rows:
        cells = [c.strip() for c in x.strip().strip("|").split(" | ")]
        if len(cells) < 4:
            continue
        cat, mk = classify(cells), market(cells); cnt[cat] += 1
        m = re.search(r"`((?:research/[^`]*/)?[A-Za-z0-9_]+\.md)`", x); path = m.group(1) if m else "—"
        if path != "—" and "/" not in path:
            path = "research/strategy_search/" + path
        name = clean(re.sub(r"（[^（）]*`[^（）]*）", "", cells[1]).replace("🌌", "").strip(), 70)
        G[mk][cat].append(f"| #{cells[0]} | {name} | {clean(verdict(cells), 150)} | `{path}` |")
    L = [HEAD.rstrip(), "", "## 6. 逐條清單（按市場 → 結果；自動由 IDEAS.md 產生，原文同門檻以 IDEAS.md 為準）", "",
         f"- 共 {sum(cnt.values())} 列：" + "、".join(f"{lab.split(' ')[0]} {cnt[k]}" for k, lab in CAT), "- 分類係按狀態欄關鍵字自動判，個別會錯；「市場」按名稱同市場欄關鍵字分，一列只入一個市場", ""]
    for mk in ORDER:
        if mk not in G:
            continue
        L += [f"### {mk}（{sum(len(v) for v in G[mk].values())} 列）", ""]
        for k, lab in CAT:
            if G[mk][k]:
                L += [f"**{lab}（{len(G[mk][k])}）**", "", "| 編號 | 規則／題目 | 結果（節錄） | 報告 |", "|---|---|---|---|"] + G[mk][k] + [""]
    open(OUT, "w", encoding="utf-8").write("\n".join(L) + "\n"); print(OUT, sum(cnt.values()), dict(cnt), {m: sum(len(v) for v in G[m].values()) for m in G})


if __name__ == "__main__":
    main()
