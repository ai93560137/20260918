# 新 NISA 東京定盤（#1697）——**11-15 22:11 UTC 已上線**（`zhuge-usdjpy-00006-9r8`，…69，magic 947，1 手，`XAU_TREND_LIVE=1`）

> 11-15 22:11 UTC：使用者開咗未經驗證叫用、掛咗 EA；天覆陣核實心跳／品種／戶口／下一個交易日；總指揮通知使用者喺總指揮度親口講「開 947」後開真倉開關。關：`--profile usdjpy env set XAU_TREND_LIVE=0`（有倉先平）。未核實：EA `InpMaxLots=1.00`、槓桿（1:50 或以上先夠按金開 1 手）、東京 09:00 實際差價。第一次交易 2026-12-02 UTC 00:00。

> **11-15 21:29 UTC 手數改 1 手**（總指揮通知：使用者喺總指揮度親口揀「確認用 1 手」；總指揮已講明一次止蝕約 US$400）。修訂 00005-mb8：`XAU_TREND_LOTS=1`、`XAU_TREND_MAX_LOTS=1`，`XAU_TREND_LIVE=0`。下面寫 0.01 手嘅地方以呢段為準。
> - 單位：本文「點子」＝基點（bp，名義嘅 0.01%）；「點」＝pip（0.01 日圓）。1 手＝100,000 美元名義；1 點子（bp）＝US$10；1 點（pip）＝1,000 日圓≈US$6.45（以 155 計）；差價每闊 1 點（pip）每次少約 US$6.5。
> - 回測平均 +7.74 點子≈US$77／次（2026 年約 US$13／次）；回測最差一次 −14 點子≈−US$140；止蝕 −0.4%≈−US$400。
> - **EA `InpMaxLots` 預設 0.10 會拒絕 1 手，掛 EA 時要改 `1.00`。**
> - 停條件改（取代下面 −8R）：累計 ≤ −2R 即報總指揮；單次掂止蝕即報；滿 12 次平均 ≤ 0 建議返紙上。
> - 核實時要睇 …69 槓桿同可用按金夠唔夠開 1 手。

> 11-15 21:10 UTC 總指揮（使用者喺總指揮度親口批部署、揀 …69）：00001 建服務、00002 抄機密、00003 設 env（`XAU_TREND_LIVE=0`，另加 `XAU_TREND_LONG_ONLY=1`）。未做：步驟 4–7。

> 使用者 11-15：「新NISA 上真倉 幾時開始？」「自動落單，0.01 手」。之前已經話咗畀使用者知：呢個效應 2024、2025 年每次約 +10 點子，**2026 年接近零**（十次平均約 +1.3 點子），0.01 手一次平均賺蝕只係幾毫至一兩蚊美元——係用真錢做前向驗證，唔係賺錢倉。
> 部署同改環境變數由總指揮做 dry-run，使用者親口批准先做。第一次交易：**2026-12-02 東京 09:00（香港 08:00、UTC 00:00）**。

## 規則 `nisafix`（`xau/trend_nisafix.py`）

- 每月**第 2 個日本營業日**（東京交易所開市日），東京 09:00–09:10 內第一個心跳市價**做多 USDJPY**；過咗 09:10 就今個月唔做；一個月一次、只做多。
- 東京 **09:53** 之後第一個心跳平倉（EA 心跳 60 秒 → 最遲約 09:54 成交）。定盤 09:55 一過平均即刻回吐 1.7 點子（#1707），所以唔可以揸過 09:55；過咗交易日都未平就即平。
- 保險止蝕：入場價 −0.4%（約 62 點；伺服器端）。回測 34 次最差一次 −14 點子，冇掂過。冇止賺。
- 日本營業日曆用規則計（平日減國定假期、補假、夾心假、1 月 1–3 日、12 月 31 日）；同 2016–2026 日經實際開市日比，第 2 營業日唔一致只有 2019-05（天皇即位十連休）同 2020-10（東證系統故障），2022 年起冇。**政府臨時加假就要人手改。**
- 未來三次：2026-12-02、2027-01-05、2027-02-02。

## 回測（`research/strategy_search/NISA3_1697.md`、`NISA_PROPOSAL.md`；券商 M1，買賣差價 0.8 點）

| | 次數 | 每次淨（點子） | t |
|---|---|---|---|
| 2024-01 起全部 | 34 | +7.74 | 3.98 |
| 2024／2025／2026 | 12／12／10 | +10.4／+10.5／約 +1.3 | |

- 0.01 手＝1,000 美元名義；1 點子約 0.10 美元。每月一次、持倉 53 分鐘，冇隔夜息。
- 差價敏感：3 點差價仲有 t 2.97；東京 09:00 實際差價未核實（等使用者影一張香港 08:00 嘅報價）。

## 部署（總指揮；全部先 dry-run，使用者親口批）

| 項目 | 值 |
|---|---|
| profile／服務 | `usdjpy`／`zhuge-usdjpy`（新服務） |
| profile 自動帶 | `XAU_SYMBOL=USDJPY`、`XAU_EXECUTE=0`、`XAU_TREND_RULES=nisafix` |
| `XAU_TREND_MAGIC` | `947` |
| `XAU_TREND_LOTS`／`XAU_TREND_MAX_LOTS` | `0.01`／`0.01`（唔開複利） |
| `XAU_QUOTE_PER_USD` | `155`（日圓報價；只影響港幣損益顯示） |
| GCS 前綴 | `fx/usdjpy/` |
| 戶口 | **…69**（使用者 11-15） |

1. `python3 scripts/gcp_agent.py --profile usdjpy deploy`（會建立新服務）。
2. 機密同戶口（唔好打明文）：…69 → `--profile usdjpy env copy --from-profile xausig WEBHOOK_SECRET_TOKEN TG_BOT_TOKEN TG_CHAT_ID XAU_ACCOUNT`；…63 → `--from-profile xau`。
3. `env set`：`XAU_TREND_MAGIC=947`、`XAU_TREND_LOTS=0.01`、`XAU_TREND_MAX_LOTS=0.01`、`XAU_ACTIVE_HOURS_UTC=00-00`、`XAU_ACK_REQUIRE_ACCOUNT=1`、`XAU_TEST_CMDS=0`、`XAU_QUOTE_PER_USD=155`、`XAU_TREND_LIVE=0`（先關）。
4. 使用者喺控制台開 `zhuge-usdjpy` 嘅「允許未經驗證的叫用」。
> **EA v0.44（11-18）起零設定**：升版＝覆蓋 `TianfuExecutor.mq5` → 編譯 → 完；新開圖只要拖 EA 上圖，唔使填任何嘢（自動搵簿、一圖一簿、先搶真倉簿）。**最少圖數**：…69 XAUUSD 5 張（933／937／939／940／942 真倉；全覆蓋 10 張連資料源）、…63 XAUUSD 2 張（926／944；全覆蓋 5 張）、…63 EURUSD 1 張（922）、其他商品各 1 張；升級唔使減圖；…63／…69 兩個終端各自計，表見 `xau/mt5/README.md` §3a4。

5. 使用者喺揀定嘅戶口開一張 **USDJPY** 圖掛 `TianfuExecutor`：`InpUrl` 手填服務網址、`InpMagic=947`、`InpDryRun=false`、`InpIntervalSec=60`；網址加入「允許 WebRequest」清單；MT5 要開住「自動交易」。
6. 天覆陣核實：心跳、symbol＝USDJPY、戶口尾號、status 嘅 `nisafix.next_trade_day_jst`＝`2026-12-02`。
7. 使用者再講一次先 `env set XAU_TREND_LIVE=1`（最遲 12-01 做好）。
- 退版／停：`env set XAU_TREND_LIVE=0`（有倉先平）。

## 停條件（預先登記）

- 累計 ≤ −8R 即報總指揮（1R＝0.4% 止蝕距離，0.01 手約 4 美元）。
- 行滿 12 次（一年）檢討：平均淨回報 ≤ 0 → 建議返紙上。

## 程式改動（其他服務行為唔變）

- 新：`xau/trend_nisafix.py`（日本營業日曆、時段，純計算）。
- `xau/trend_live.py`：`nisafix` 入場（`plan`）、出場（`exit_due`）、status 加 `nisafix`。簿冇 `nisafix` 規則時完全唔行。
- `xau/config.py`：`XAU_TREND_NISAFIX_*`。`scripts/gcp_agent.py`：profile `usdjpy`。`scripts/tianfu_patrol.py`：加一本簿（未部署時印「讀唔到」屬正常）。
- 測試：`tests/test_xau_trend_nisafix.py`（6 個）；其餘 `tests/test_xau_trend_*.py` 逐個檔跑。
