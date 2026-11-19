"""✍️ 分析專欄每日九篇（ES／NQ／HSI × 盤前／盤中／盤後）→ PDF → GCS，網頁 ?view=posts 睇。

使用者 11-19：「每日恆指 ES NQ 寫盤前 盤中 盤後 俾我核對，即係每日你要寫九篇，每篇用 PDF 寫完之後 upload 喺網頁度，想睇就入去」。

用法：
    python3 scripts/analyst_post_pdf.py --md research/longfei_analyst/mimic/2026-11-19_HSI_premarket.md \
        --market HSI --kind premarket --date 2026-11-19 [--title "..."] [圖1.png 圖2.png ...] [--dry-run]

--date：文章講緊嗰個交易日（美股用美東日期，恒指用香港日期）。
輸出：GCS ops/longfei/analyst/posts/<date>_<market>_<kind>.pdf，index.json（新到舊；同一檔名覆蓋）。
calls 另外寫 GCS ops/longfei/analyst/posts/calls/<date>_<market>_<kind>.json（{date, market, kind, generated_hkt, title, calls}），🐉 #2046 讀。
md 入面 ```calls 區塊同開頭「數據：／消息：／圖：」等工作備註唔印入 PDF（calls 留畀網頁計分同龍飛陣）。
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import mimetypes
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from longfei_note_pdf import to_pdf  # noqa: E402  Chromium 無頭印 PDF

BUCKET = "zhuge-risk-manager-bucket"
PREFIX = "ops/longfei/analyst/posts/"
HKT = timezone(timedelta(hours=8))
MARKETS = ("ES", "NQ", "HSI")
KINDS = {"premarket": "盤前", "intraday": "盤中", "close": "盤後"}


def clean_md(text: str) -> str:
    text = re.sub(r"```calls.*?```", "", text, flags=re.S)
    out = []
    for line in text.splitlines():
        if re.match(r"^(數據|消息|圖|寬度|支撐帶數字|框架)：", line):
            continue
        if line.startswith("# 模仿使用者寫法"):
            continue
        out.append(line)
    # 使用者 11-19（經分析欄轉達）：網頁唔好用「使用者」字眼，一律改稱「龍飛」
    return "\n".join(out).strip().replace("使用者", "龍飛")


def extract_calls(text: str, market: str) -> list:
    """篇尾 ```calls 區塊（STYLE 49 calls 格式）；只留本篇市場。"""
    m = re.search(r"```calls\s*(.*?)```", text, flags=re.S)
    if not m:
        return []
    return [c for c in json.loads(m.group(1)) if c.get("market") == market]


def md_to_html(text: str) -> str:
    parts = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            parts.append("<br>")
        elif s.startswith("## "):
            parts.append(f"<h2>{html.escape(s[3:])}</h2>")
        elif s.startswith("# "):
            parts.append(f"<h2>{html.escape(s[2:])}</h2>")
        elif s in ("---", "⸻"):
            parts.append("<hr>")
        else:
            s = html.escape(s)
            s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
            parts.append(f"<p>{s}</p>")
    return "".join(parts)


def build(title: str, meta: str, body_md: str, images: list[str]) -> str:
    imgs = ""
    for p in images:
        mt = mimetypes.guess_type(p)[0] or "image/png"
        imgs += f"<img src='data:{mt};base64,{base64.b64encode(Path(p).read_bytes()).decode()}'>"
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
@page {{ size: A4; margin: 14mm 12mm; }}
body {{ font-family: 'Noto Sans CJK TC','Noto Sans CJK SC',sans-serif; font-size: 12.5pt; line-height: 1.6; color: #111; }}
h1 {{ font-size: 16pt; margin: 0 0 4px; }} h2 {{ font-size: 14pt; margin: 10px 0 4px; }}
.meta {{ color: #666; font-size: 10pt; margin-bottom: 10px; }} hr {{ border: 0; border-top: 1px solid #ccc; margin: 10px 0; }}
p {{ margin: 0 0 4px; white-space: pre-wrap; }} img {{ width: 100%; margin: 10px 0; page-break-inside: avoid; }}
</style></head><body><h1>{html.escape(title)}</h1><div class="meta">{html.escape(meta)}</div>
{md_to_html(body_md)}{imgs}</body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--md", required=True)
    ap.add_argument("--market", required=True, choices=MARKETS)
    ap.add_argument("--kind", required=True, choices=tuple(KINDS))
    ap.add_argument("--date", required=True, help="交易日 YYYY-MM-DD")
    ap.add_argument("--title")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("images", nargs="*")
    a = ap.parse_args()
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", a.date):
        sys.exit("--date 要 YYYY-MM-DD")
    raw = Path(a.md).read_text(encoding="utf-8")
    calls = extract_calls(raw, a.market)
    body = clean_md(raw)
    m = re.search(r"^## (.+)$", body, flags=re.M)
    title = a.title or (m.group(1).strip() if m else f"{a.market} {KINDS[a.kind]}（{a.date}）")
    now = datetime.now(HKT).strftime("%Y-%m-%d %H:%M")
    name = f"{a.date}_{a.market}_{a.kind}.pdf"
    out = Path("/tmp/analyst_post_pdf")
    out.mkdir(exist_ok=True)
    to_pdf(build(title, f"分析專欄　{a.market}・{KINDS[a.kind]}　寫於 {now} HKT　只是分析，不是落單指令", body, a.images),
           out / name)
    size = (out / name).stat().st_size
    print(f"{name}  {size // 1024} KB  {len(a.images)} 張圖  {len(calls)} 條 calls  {title}")
    if a.dry_run:
        return
    from google.cloud import storage
    bucket = storage.Client().bucket(BUCKET)
    bucket.blob(PREFIX + name).upload_from_filename(str(out / name), content_type="application/pdf")
    # 11-19 起 08:20 每日分析欄停咗：🐉 #2046 紙上前向改讀呢度（同 daily JSON 一樣有 date／generated_hkt／calls）
    cname = f"{PREFIX}calls/{name[:-4]}.json"
    bucket.blob(cname).upload_from_string(json.dumps(
        {"date": a.date, "market": a.market, "kind": a.kind, "generated_hkt": now, "title": title, "calls": calls},
        ensure_ascii=False), content_type="application/json")
    b = bucket.blob(PREFIX + "index.json")
    index = json.loads(b.download_as_bytes()) if b.exists() else []
    index = [it for it in index if it.get("file") != name]
    index.append({"file": name, "date": a.date, "market": a.market, "kind": a.kind, "title": title,
                  "posted_hkt": now, "images": len(a.images)})
    index.sort(key=lambda it: (it["date"], it["posted_hkt"]), reverse=True)
    b.upload_from_string(json.dumps(index, ensure_ascii=False), content_type="application/json")
    # 上載後覆核：PDF 同 index 都要讀得返，唔係就當失敗（排程會重試）
    if not bucket.blob(PREFIX + name).exists() or name not in {it.get("file") for it in json.loads(b.download_as_bytes())}:
        sys.exit(f"❌ 上載覆核失敗：{name}")
    print(f"✅ 已上載 {PREFIX}{name}；index.json：{len(index)} 篇")


if __name__ == "__main__":
    main()
