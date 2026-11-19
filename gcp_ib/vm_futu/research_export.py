"""[R379] 天覆陣研究數據匯出（只讀行情；唔涉交易、唔 unlock、唔寫 GCS）。

使用者喺 futu-data-tw 手動跑（唔係 systemd 服務）：
    ~/zhuge-venv/bin/python gcp_ib/vm_futu/research_export.py kline            # HK.800000、HK.02800 1 分鐘 K（2018-11 起）
    ~/zhuge-venv/bin/python gcp_ib/vm_futu/research_export.py dividends        # 恒指成分股除淨／派息（2015 起）
    ~/zhuge-venv/bin/python gcp_ib/vm_futu/research_export.py upload           # 經 Cloud Run 上載去 GCS futu/research/
輸出：~/zhuge/research_export/*.csv.gz（UTF-8，時間係 HKT）。upload 用 action=futu_research_upload（總指揮 PR #948），
權杖讀 ~/zhuge/env 嘅 WEBHOOK_SECRET_TOKEN（唔印），網址 ZHUGE_GCP_URL；> 7 百萬字元先按行分段，每段 3 百萬（.part000…，只有第一段有表頭）。
[R380] 使用者 11-17「每星期週末 UPLOAD 一次」：weekly＝更新今年（同未完整嘅上年）恒指／2800／HSImain 1 分鐘 K、
恒指成分股派息，再只上載有改動嘅檔（~/zhuge/research_export/.uploaded.json 記低）。
zhuge-research.timer 每星期六 11:00 HKT 跑（冇市、auto_risk 停）。11-17 一段 7 百萬字元令 Cloud Run 503，所以分段改 3 百萬。

- 11-16 探測：1 分鐘 K 最早 2018-11-12；歷史 K 線額度每隻股票 30 日內只扣一次（剩 973）。
- 南向資金、港股通個股持股：富途 API 冇（宏觀指標 HK 冇；持股變動只係季度機構持倉），唔喺呢度匯出。
- 限速：同部 OpenD 有龍飛陣用 request_history_kline，所以每 2 秒先拎一頁（富途上限約 30 秒 60 次）；
  港股交易時段（平日 09:00–16:15 HKT）唔跑，除非 --force。
- 可以中斷再跑：每隻代碼逐年一個檔，已有嘅年份跳過。
"""
import argparse
import gzip
import json
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HKT = timezone(timedelta(hours=8))
OUT = Path.home() / "zhuge" / "research_export"
PAUSE = 2.0
WEEKLY_CODES = ["HK.800000", "HK.02800", "HK.HSImain"]
SINGLE_MAX = 7_000_000


def trading_hours(now=None):
    t = now or datetime.now(HKT)
    return t.weekday() < 5 and (9, 0) <= (t.hour, t.minute) < (16, 15)


def complete(f, y):
    """[R380] 檔案喺 y 年完咗之後先寫 → 完整；年中寫嘅（例如上年 12 月週末）下次再拎過。"""
    return datetime.fromtimestamp(f.stat().st_mtime, HKT).date() > date(y, 12, 31)


def write_gz(path, df):
    tmp = path.with_suffix(path.suffix + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8", newline="") as f:
        df.to_csv(f, index=False)
    tmp.replace(path)


def kline(q, codes, start_year):
    from futu import KLType, RET_OK, AuType
    import pandas as pd
    this_year = datetime.now(HKT).year
    yday = (datetime.now(HKT) - timedelta(days=1)).strftime("%Y-%m-%d")
    for code in codes:
        for y in range(start_year, this_year + 1):
            f = OUT / f"kline_1m_{code.replace('.', '_')}_{y}.csv.gz"
            if f.exists() and y < this_year and complete(f, y):
                print(f"跳過（已有）{f.name}")
                continue
            start, end = f"{y}-01-01", min(f"{y}-12-31", yday)
            frames, key, pages = [], None, 0
            while True:
                ret, df, key = q.request_history_kline(code, start=start, end=end, ktype=KLType.K_1M,
                                                       autype=AuType.NONE, max_count=1000, page_req_key=key)
                pages += 1
                if ret != RET_OK:
                    if "频率" in str(df) or "frequent" in str(df).lower():
                        print("  限速，等 30 秒"); time.sleep(30); continue
                    sys.exit(f"{code} {y} 失敗：{str(df)[:200]}")
                frames.append(df)
                time.sleep(PAUSE)
                if key is None:
                    break
            d = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
            if d.empty:
                print(f"{code} {y}：冇數據"); continue
            cols = [c for c in ("time_key", "open", "high", "low", "close", "volume", "turnover") if c in d.columns]
            d = d[cols].rename(columns={"time_key": "time_hkt"}).drop_duplicates("time_hkt")
            d.insert(0, "code", code)
            write_gz(f, d)
            print(f"{code} {y}：{len(d)} 行，{pages} 頁 → {f.name}")


def hsi_constituents(q):
    from futu import Market, Plate, RET_OK
    r0, st = q.get_plate_stock("HK.HSI Constituent Stocks")     # [R380] 11-17 實測板塊代碼（Plate.ALL 冇佢）
    time.sleep(PAUSE)
    if r0 == RET_OK and 50 <= len(st) <= 120:
        print(f"恒指成分股：{len(st)} 隻")
        return list(st["code"])
    ret, plates = q.get_plate_list(Market.HK, Plate.ALL)
    if ret == RET_OK:
        hit = plates[plates["plate_name"].str.contains("恒生指数成份|恒生指數成份|恒指成份", regex=True)]
        for pc in hit["code"]:
            r2, st = q.get_plate_stock(pc)
            time.sleep(PAUSE)
            if r2 == RET_OK and 50 <= len(st) <= 120:
                print(f"恒指成分股板塊 {pc}：{len(st)} 隻")
                return list(st["code"])
    return []


def dividends(q, codes, since):
    from futu import RET_OK
    import pandas as pd
    if not codes:
        codes = hsi_constituents(q)
    if not codes:
        sys.exit("搵唔到恒指成分股板塊；請用 --codes HK.00700,HK.03690,… 指定")
    rehab, divs = [], []
    for code in codes:
        ret, d = q.get_rehab(code)
        time.sleep(PAUSE)
        if ret == RET_OK and len(d):
            d = d[d["ex_div_date"] >= since].copy()
            d.insert(0, "code", code)
            rehab.append(d)
        else:
            print(f"  get_rehab {code} 失敗：{str(d)[:120]}")
        if hasattr(q, "get_corporate_actions_dividends"):
            ret, d = q.get_corporate_actions_dividends(code)
            time.sleep(PAUSE)
            if ret == RET_OK and isinstance(d, dict):
                for x in d.get("dividend_list") or []:
                    if (x.get("ex_date") or "").replace("/", "-") >= since:
                        divs.append({"code": code, **x})
    if rehab:
        r = pd.concat(rehab, ignore_index=True)
        write_gz(OUT / "rehab_hsi_constituents.csv.gz", r)
        print(f"get_rehab：{r['code'].nunique()} 隻，{len(r)} 行 → rehab_hsi_constituents.csv.gz")
    if divs:
        write_gz(OUT / "dividends_hsi_constituents.csv.gz", pd.DataFrame(divs))
        print(f"分紅公告：{len(divs)} 行 → dividends_hsi_constituents.csv.gz")


def _env():
    import os
    env = dict(os.environ)
    for f in (Path.home() / "zhuge" / "env", Path(__file__).resolve().parent / "settings.env"):
        try:
            for line in f.read_text(encoding="utf-8").splitlines():
                k, sep, v = line.strip().partition("=")
                if sep and k and not k.startswith("#") and k not in os.environ:
                    env[k.strip()] = v.strip().strip('"').strip("'")
        except OSError:
            pass
    return env


def target_name(fname):
    """kline_1m_HK_800000_2019.csv.gz → k1m/HSI/2019.csv；rehab／dividends → dividends/…"""
    import re
    m = re.match(r"kline_1m_HK_(\w+?)_(\d{4})\.csv\.gz$", fname)
    if m:
        sym = {"800000": "HSI", "02800": "2800"}.get(m.group(1), m.group(1))
        return f"k1m/{sym}/{m.group(2)}.csv"
    if fname == "rehab_hsi_constituents.csv.gz":
        return "dividends/rehab_hsi_constituents.csv"
    if fname == "dividends_hsi_constituents.csv.gz":
        return "dividends/announcements_hsi_constituents.csv"
    return None


def split_parts(text, limit):
    if len(text) <= limit:
        return [text]
    parts, cur, n = [], [], 0
    for line in text.splitlines(keepends=True):
        if n + len(line) > limit and cur:
            parts.append("".join(cur)); cur, n = [], 0
        cur.append(line); n += len(line)
    if cur:
        parts.append("".join(cur))
    return parts


STATE = OUT / ".uploaded.json"


def upload(only=None, limit=3_000_000, changed_only=False):
    import urllib.request
    env = _env()
    url, tok = env.get("ZHUGE_GCP_URL"), env.get("WEBHOOK_SECRET_TOKEN")
    if not url or not tok:
        sys.exit("~/zhuge/env 冇 ZHUGE_GCP_URL 或 WEBHOOK_SECRET_TOKEN")
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    done = []
    for f in sorted(OUT.glob("*.csv.gz")):
        name = target_name(f.name)
        if not name or (only and only not in name):
            continue
        sig = f"{f.stat().st_mtime_ns}:{f.stat().st_size}"
        if changed_only and state.get(f.name) == sig:
            continue
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            text = fh.read()
        # [R380] ≤ 7 百萬一段過（HSI／2800 每年約 680 萬，11-16 上載正常，保持單一物件唔會留低舊檔）；
        # 更大嘅（HSImain 每年約 1,600 萬）先按 limit 切細，因為 11-17 一段 7 百萬令 Cloud Run 503
        parts = [text] if len(text) <= SINGLE_MAX else split_parts(text, limit)
        for i, chunk in enumerate(parts):
            body = {"action": "futu_research_upload", "token": tok, "name": name, "content": chunk}
            if len(parts) > 1:
                body["part"] = i
            req = urllib.request.Request(url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
                                         headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    res = json.loads(r.read().decode("utf-8"))
            except Exception as e:                       # 唔印網址同權杖
                sys.exit(f"上載 {name} 失敗：{e.__class__.__name__} {getattr(e, 'code', '')}")
            print(f"✅ {res.get('object')}：{res.get('lines')} 行" + (f"（第 {i + 1}/{len(parts)} 段）" if len(parts) > 1 else ""))
            time.sleep(1)
        done.append(name)
        state[f.name] = sig
        STATE.write_text(json.dumps(state, indent=1), encoding="utf-8")
    print(f"上載完：{len(done)} 個檔")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["kline", "dividends", "upload", "weekly"])
    ap.add_argument("--changed", action="store_true", help="upload 只上載上次上載之後有改動嘅檔")
    ap.add_argument("--limit", type=int, default=3_000_000, help="upload 每段最多字元")
    ap.add_argument("--only", default="", help="upload 只上載名入面有呢段字嘅（例如 HSI、2800、dividends）")
    ap.add_argument("--codes", default="", help="逗號分隔；kline 預設 HK.800000,HK.02800；dividends 預設恒指成分股")
    ap.add_argument("--start-year", type=int, default=2018)
    ap.add_argument("--since", default="2015-01-01")
    ap.add_argument("--force", action="store_true", help="港股交易時段都照跑")
    a = ap.parse_args()
    if a.what == "upload":
        return upload(a.only or None, a.limit, a.changed)
    if trading_hours() and not a.force:
        sys.exit("而家係港股交易時段（平日 09:00–16:15 HKT），唔好同龍飛陣搶 API；收市後再跑，或者加 --force")
    OUT.mkdir(parents=True, exist_ok=True)
    from futu import OpenQuoteContext
    q = OpenQuoteContext(host="127.0.0.1", port=11111)
    try:
        codes = [c.strip() for c in a.codes.split(",") if c.strip()]
        if a.what == "kline":
            kline(q, codes or ["HK.800000", "HK.02800"], a.start_year)
        elif a.what == "dividends":
            dividends(q, codes, a.since)
        else:                                   # [R380] weekly：今年（同未完整嘅上年）＋派息
            kline(q, codes or WEEKLY_CODES, datetime.now(HKT).year - 1)
            dividends(q, [], a.since)
    finally:
        q.close()
    if a.what == "weekly":
        upload(None, a.limit, changed_only=True)
    print(f"完成，檔案喺 {OUT}")


if __name__ == "__main__":
    main()
