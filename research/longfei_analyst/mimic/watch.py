"""龍飛陣 4 小時 K 提示（使用者 11-11：「4 小時 K 收返 7565 之下提我；有向下 4 小時 inside bar 提我；有以上情況你都可以試寫」）。

讀 GCS ops/longfei/analyst/data/<代號>.json（要先跑 longfei_analyst_data.yml 更新），用 TradingView／CME 嘅 4 小時切法（charts.h4_cme），
只睇**已經收咗**嘅 4 小時 K：
  below  ：最新收咗嗰根收市 < 關鍵位，而前一根收市 ≥ 關鍵位（由上面收返落去；之後一直喺下面唔重複提）
  inside_key：最新收咗嗰根係 inside bar（高 ≤ 前一根高、低 ≥ 前一根低），而且前一根 K 測試過關鍵位（watch.json 嘅 keys）
              之後收返（守得住／攻唔破）。使用者 11-13 確認只有呢種有用；其他 inside bar 唔提。向上向下都提。
每根 K 每個條件只提一次（狀態：GCS ops/longfei/analyst/watch_state.json）。只係提示同分析，唔落單。
[11-16] 覆核：Yahoo 最後一支 1 小時 K 喺收市後幾分鐘可能未定（11/13 14:00 嗰根提示時收 7561，最終 7583），
        所以每次都用最新數據重新計返之前提過嘅 K；條件唔再成立就出一次 retract（更正），由排程同使用者講。

用法：python3 research/longfei_analyst/mimic/watch.py [--dry-run] [--max-age-min 20]
設定：research/longfei_analyst/mimic/watch.json  {"ES": {"below": [7565]}, ...}
輸出一行 JSON：{"fresh": bool, "alerts": [...], "last_bar": [...], "prev_bar": [...], "sma": {...}}
"""
import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import pack  # noqa: E402
import charts  # noqa: E402

ET = ZoneInfo("America/New_York")
STATE = pack.OUT + "watch_state.json"


def bar_end(key):
    """4 小時 K 結束時間（美東）：14:00 嗰根 17:00 收市，其餘 +4 小時。"""
    t = datetime.strptime(key, "%Y-%m-%d %H:%M").replace(tzinfo=ET)
    return t + timedelta(hours=3 if t.hour == 14 else 4)


def closed_bars(bars, now_et):
    return [b for b in bars if bar_end(b[0]) <= now_et]


def key_tests(p, keys, tol=0.001):
    """前一根 K 對關鍵位做過乜（±0.1%）→ [(種類, 關鍵位, 描述)]。
    held  ：由上面落嚟測試、收返上面＝守得住（空方攻唔破）
    failed：由下面上嚟測試、收返下面＝攻唔破（多方攻唔破）
    broke ：測試之後收穿／收企另一邊＝關鍵位已經破，唔算。"""
    out = []
    o, h, lo, c = p[1], p[2], p[3], p[4]
    for k in keys:
        t = k * tol
        if o > k and lo <= k + t:
            out.append(("held" if c > k else "broke", k, f"前一根低位 {lo:,.2f} 測試 {k:,.2f}，{'收返上面（守得住）' if c > k else '收穿'}"))
        elif o < k and h >= k - t:
            out.append(("failed" if c < k else "broke", k, f"前一根高位 {h:,.2f} 測試 {k:,.2f}，{'收返下面（攻唔破）' if c < k else '收企上面'}"))
    return out


def near_key(p, keys, tol=0.001):
    ts = key_tests(p, keys, tol)
    return "喺關鍵位：" + "；".join(x[2] for x in ts) if ts else "唔喺關鍵位附近（前一根高低位冇掂到清單入面嘅位）"


def check(bars, levels):
    """bars：已收市 4 小時 K（舊到新）。回傳 [(種類, 關鍵位或 None, 訊息)]。"""
    out = []
    if len(bars) < 2:
        return out
    p, b = bars[-2], bars[-1]
    for lv in levels.get("below", []):
        if b[4] < lv <= p[4]:
            out.append(("below", lv, f"4 小時 K（{b[0]} 美東）收 {b[4]:,.2f}，收返 {lv:,.2f} 之下（前一根收 {p[4]:,.2f}）"))
    if b[2] <= p[2] and b[3] >= p[3]:
        # [11-13] 使用者確認：「先有關鍵位攻唔破或者守得住，跟住先出 inside bar，呢種先有用。佢代表攻嗰一方冇力再試。」
        # 「攻」要係真係攻：前一根 K 創 N 根（預設 6，即一個交易日）新低／新高去測試關鍵位（±0.1% 或者插穿），而 inside bar 收返原本嗰邊。
        # （只用「前一根掂過關鍵位」唔得：關鍵位好密，最近 60 根 13 個 inside bar 有 12 個都中，篩唔到嘢。）
        n = int(levels.get("lookback", 6))          # 6 根 4 小時 K＝一個交易日（11/10 7500 嗰次用 10 根會漏：兩日前反彈起點更低）
        prior = bars[-2 - n:-2]
        tol = 0.001
        why = []
        if prior and p[3] < min(x[3] for x in prior):                    # 空方攻：創新低
            for k in levels.get("keys", []):
                if p[3] <= k * (1 + tol) and b[4] > k and max(x[4] for x in prior[-3:]) > k:
                    why.append(f"前一根創 {n} 根新低 {p[3]:,.2f} 測試 {k:,.2f}，冇收穿，inside bar 收喺上面 → 守得住，空方冇力再試")
        if prior and p[2] > max(x[2] for x in prior):                    # 多方攻：創新高
            for k in levels.get("keys", []):
                if p[2] >= k * (1 - tol) and b[4] < k and min(x[4] for x in prior[-3:]) < k:
                    why.append(f"前一根創 {n} 根新高 {p[2]:,.2f} 測試 {k:,.2f}，inside bar 收返下面 → 攻唔破，多方冇力再試")
        if why:
            up = b[4] >= b[1]
            out.append(("inside_key", None,
                        f"4 小時 K（{b[0]} 美東）係關鍵位之後嘅 inside bar（{'向上' if up else '向下'}）：開 {b[1]:,.2f} 高 {b[2]:,.2f} 低 {b[3]:,.2f} 收 {b[4]:,.2f}"
                        f"（前一根高 {p[2]:,.2f} 低 {p[3]:,.2f}）；" + "；".join(why)))
    return out


def revalidate(bars, cfg_levels, sent, retracted, name, max_back=12):
    """之前提過（sent）嘅 K 用最新數據再計；條件唔再成立 → [(key, 訊息)]（每個 key 只更正一次）。"""
    out = []
    idx = {b[0]: i for i, b in enumerate(bars)}
    for key in sent:
        parts = key.split(":", 3)
        if len(parts) != 4 or parts[0] != name or key in retracted or parts[1] not in ("below", "inside_key"):   # 舊版「inside」條件已廢，唔覆核
            continue
        kind, lv, bar = parts[1], parts[2], parts[3]
        i = idx.get(bar)
        if i is None or i < len(bars) - max_back or i < 1:
            continue
        still = [x for x in check(bars[:i + 1], cfg_levels) if x[0] == kind and str(x[1]) == lv]
        if not still:
            b = bars[i]
            out.append((key, f"更正：4 小時 K（{bar} 美東）最終數據係開 {b[1]:,.2f} 高 {b[2]:,.2f} 低 {b[3]:,.2f} 收 {b[4]:,.2f}，"
                             f"之前嘅「{kind}{'' if lv == 'None' else ' ' + lv}」提示唔再成立（Yahoo 最後一支 1 小時 K 當時未定）"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max-age-min", type=int, default=20)
    a = ap.parse_args()
    cfg = json.load(open(os.path.join(HERE, "watch.json"), encoding="utf-8"))
    state = json.loads(pack.gcs_cat(STATE) or "{}")
    now = datetime.now(timezone.utc)
    res = {"now_utc": now.isoformat(timespec="seconds"), "markets": {}}
    for name, levels in cfg.items():
        doc = json.loads(pack.gcs_cat(pack.DATA + f"{name}.json"))
        age = (now - datetime.fromisoformat(doc["fetched_utc"])).total_seconds() / 60
        bars = closed_bars(charts.h4_cme(charts.clean_h1(doc["h1"], doc["d1"])), now.astimezone(ET))
        c = [x[4] for x in bars]
        alerts = []
        for kind, lv, msg in check(bars, levels):
            key = f"{name}:{kind}:{lv}:{bars[-1][0]}"
            if key not in state.get("sent", []):
                alerts.append({"kind": kind, "level": lv, "msg": msg, "key": key})
        retracts = [{"kind": "retract", "key": k, "msg": m}
                    for k, m in revalidate(bars, levels, state.get("sent", []), state.get("retracted", []), name)]
        alerts = retracts + alerts
        res["markets"][name] = {"fresh": age <= a.max_age_min, "age_min": round(age, 1), "alerts": alerts,
                                "last_bar": bars[-1], "prev_bar": bars[-2],
                                "sma": {k: round(sum(c[-k:]) / k, 2) for k in (50, 100, 200)}}
        if alerts and age <= a.max_age_min and not a.dry_run:
            state.setdefault("sent", []).extend(x["key"] for x in alerts if x["kind"] != "retract")
            state["sent"] = state["sent"][-200:]
            state.setdefault("retracted", []).extend(x["key"] for x in alerts if x["kind"] == "retract")
            state["retracted"] = state["retracted"][-200:]
    if not a.dry_run:
        tmp = "/tmp/longfei_watch_state.json"
        json.dump(state, open(tmp, "w"))
        pack.gcs_put(STATE, tmp)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
