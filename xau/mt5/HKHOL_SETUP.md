# 內地休市做多恒指 CFD（#1638／#1738）——**未部署、未上線**（程式同測試已備；等總指揮 dry-run、使用者親口批）

> 使用者 11-17 喺總指揮度親口講：#1638 門檻「用 2.5」；「用 CFD，4 手，自動落單，蝕 10% 就停」；確認 **MT5 HK50 4 手**、戶口 **…69**。
> 部署同改環境變數一律由總指揮做 dry-run，使用者親口批准先做。**下一次交易最早係 2027 年春節**；上線前必須先填 2027 年官方日曆（見「日曆」）。

## 規則 `hkhol`（`xau/trend_hkhol.py`）

- 一段＝內地（上交所）休市而香港開市嘅連續香港交易日。
- **入場**：段前最後一個香港交易日，收市前 10 分鐘內（香港 15:50–16:00；半日市 11:50–12:00）第一個心跳市價**做多 HK50**。過咗就呢段唔做；一段一次、只做多。
- **出場**：段內最後一日收市前 10 分鐘起（15:50；半日市 11:50）第一個心跳平倉。過咗出場日未平 → 下一個心跳即平。**唔可以揸過內地重開日**（重開第一日平均 −0.31%）。
- **保險止蝕**：入場價 −8%（伺服器端）。歷史最差一段 −7.7%（2008-10）。冇止賺。
- **停條件（自動）**：成交簿累計淨回報 ≤ −10%（對名義值）→ 唔再開新倉；做滿 8 段而累計 ≤ 0 → 唔再開。停咗之後 status 嘅 `hkhol.stopped` 有原因，要使用者決定點做。單段掂止蝕即報。
- 持倉期間照計隔夜利息（HK50 買入庫存費 −3.7983 港元／手／晚，星期五三倍；每晚約 0.016%）。

## 日曆（唔靠行情數據）

- `trend_hkhol.py` 入面寫死三張表：`HK_CLOSED`（香港平日休市）、`SSE_CLOSED`（上交所平日休市）、`HK_HALF`（香港半日市）。**嗰年未填表 → 嗰年完全唔做**（`hkhol.next` 係 `null`）。
- 點解唔用數據推：上證日線遲到會當咗係休市（#1723／#11018 出過假休市日）。
- 2025、2026 已填（用恒指／上證日線逐日對過，做測試用）。**2027 未填**：等國務院放假安排、上交所休市公告、香港政府 2027 年公眾假期同港交所半日市安排公佈後，由天覆陣開 PR 加一年，審過先部署。
- 每年 11–12 月要加下一年；漏咗唔會亂落單，只會唔做。

## 回測（`research/strategy_search/FUND_1638.md`、`HKHOLCFD_1738.md`；樣本內）

| 口徑 | 每段淨（t） | 最差一段 |
|---|---|---|
| 恒指日線 2000–2026，122 段；CFD 成本：差價 0.04%＋券商實數利息 | +0.663%（2.85） | −7.76% |
| 差價 0.08% | +0.623%（2.68） | −7.80% |

- 每年約 4.6 段、合計約 +3%（對名義值）；64% 段數賺；每段平均 2.6 個交易日、5.4 個日曆晚。
- 弱點照講：事後放寬門檻先合格（原門檻 t ≥ 3）；樣本內；機制未知；最近 10 年 t 只有 1.6；CFD 報價同恒指現貨收市價有出入未驗；實際差價未有實數。

## 注碼同風險

- HK50 合約大小 1：1 手＝指數 × 1 港元名義；**4 手名義＝4 × 指數**（每點 4 港元）；最細 0.1 手。
- 保險止蝕 −8%、歷史最差一段約 −7.8%、累計停線 −10%，全部係對名義值計。
- **🔴 佔戶口幾多成要上線前由使用者確認**：戶口淨值唔寫入公開 repo，實數由天覆陣喺對話／send_message 報畀總指揮。計法：名義值 ÷ 戶口淨值＝槓桿倍數 L；最差一段佔戶口約 7.8% × L、累計停線約 10% × L。**L 大過約 3.8 倍，最差一段就超過戶口三成。**

## 部署（總指揮；全部先 dry-run，使用者親口批）

| 項目 | 值 |
|---|---|
| profile／服務 | `hk50`／`zhuge-hk50`（新服務） |
| profile 自動帶 | `XAU_SYMBOL=HK50`、`XAU_EXECUTE=0`、`XAU_TREND_RULES=hkhol`、`XAU_TREND_LONG_ONLY=1` |
| `XAU_TREND_MAGIC` | `948` |
| `XAU_TREND_LOTS`／`XAU_TREND_MAX_LOTS` | `4`／`4`（唔開複利） |
| `XAU_QUOTE_PER_USD` | `7.8`（港元報價；同 `XAU_HKD_PER_USD` 一樣，港元損益先啱） |
| GCS 前綴 | `idx/hk50/` |
| 戶口 | **…69** |

1. `python3 scripts/gcp_agent.py --profile hk50 deploy`（會建立新服務）。
2. 機密同戶口（唔好打明文）：`--profile hk50 env copy --from-profile xausig WEBHOOK_SECRET_TOKEN TG_BOT_TOKEN TG_CHAT_ID XAU_ACCOUNT`。
3. `env set`：`XAU_TREND_MAGIC=948`、`XAU_TREND_LOTS=4`、`XAU_TREND_MAX_LOTS=4`、`XAU_ACTIVE_HOURS_UTC=00-00`、`XAU_ACK_REQUIRE_ACCOUNT=1`、`XAU_TEST_CMDS=0`、`XAU_QUOTE_PER_USD=7.8`、`XAU_TREND_LIVE=0`（先關）。
4. 使用者喺控制台開 `zhuge-hk50` 嘅「允許未經驗證的叫用」。
5. 使用者喺 …69 開一張 **HK50** 圖掛 `TianfuExecutor`：`InpUrl` 手填服務網址、`InpMagic=948`、`InpDryRun=false`、`InpIntervalSec=60`、**`InpMaxLots=4.00`**（預設 0.10 會拒絕 4 手）；網址加入「允許 WebRequest」清單；MT5 開住「自動交易」。
6. 天覆陣核實：心跳、symbol＝HK50、戶口尾號、報價小數位 0、`hkhol.next` 嘅入場／出場日同官方日曆一致、`hkhol.stopped` 係 `null`；試掛一張遠價單確認 4 手夠按金（之後刪）。
7. 落單前：`POSITIONS.md` 由「未上線」改做上線、通知總指揮加配對；使用者再講一次先 `env set XAU_TREND_LIVE=1`。
- 停：`env set XAU_TREND_LIVE=0`（有倉先平）。

## 同影子並行

- 紙上影子（`research/strategy_search/calflow_shadow.py` 第 (2) 節）照記原規則（盈富收市價口徑），另並列「10:00→16:00 期貨」一欄。
- 每段完咗對數：真倉回報（HK50 實際成交、連利息）對影子回報；差距 > 0.3% 要解釋。

## 程式改動（其他服務行為唔變）

- 新：`xau/trend_hkhol.py`（日曆表、分段、時段、停條件；純計算）。
- `xau/trend_live.py`：`hkhol` 入場（`plan`）、出場（`exit_due`）、status 加 `hkhol`。簿冇 `hkhol` 規則時完全唔行。
- `xau/config.py`：產品 `HK50`、`XAU_TREND_HKHOL_*`。`scripts/gcp_agent.py`：profile `hk50`。`scripts/tianfu_patrol.py` 同巡檢排程：**上線嗰陣先加**第 12 本簿（而家未加，費事每次巡檢印「讀唔到」）。
- 測試：`tests/test_xau_trend_hkhol.py`（12 個）；其餘 `tests/test_xau_trend_*.py` 逐個檔跑。
