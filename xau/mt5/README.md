# 🌌 天覆陣執行器 TianfuExecutor — 安裝步驟（影子階段：只做資料源，唔落單）

線上 `RiskManager_HKD_Zhuge_V23` 照舊掛住、照舊指住 zhuge-risk-manager，**唔使改**。
TianfuExecutor 另開一個 XAUUSD 圖表掛上去，`InpDryRun=true`，每 60 秒把 K 線同戶口數據直接送去 zhuge-xau。

## 1. 編譯
1. MT5 → 工具 → MetaQuotes 語言編輯器（或按 F4）。
2. 檔案 → 開啟 → 把 `xau/mt5/TianfuExecutor.mq5` 複製到 `MQL5/Experts/`（MetaEditor 左邊「導航」對 Experts 右鍵 → 在資料夾中開啟）。
3. 開啟檔案，按 **F7** 編譯。工具列「錯誤」分頁要係 0 errors（warnings 可以）。編譯唔過請把錯誤行數同訊息貼畀總指揮。

## 2. 允許 WebRequest
MT5 → 工具 → 選項 → **EA 交易** → 勾「允許 WebRequest 至以下 URL」→ 加：
```
https://zhuge-xau-1056099871997.europe-west1.run.app
```
（唔好刪舊服務嗰條，V23 仲用緊。）

## 3. 掛圖
1. 開一個**新嘅 XAUUSD 圖表**（任何週期都得，建議 M1）。V23 嗰個圖表唔好動。
2. 導航 → EA 交易 → TianfuExecutor 拖入新圖表。
3. 參數：

| 參數 | 填 |
|---|---|
| `InpUrl` | **留空＝自動**（v0.43：按 magic 揀服務——921／926／944→zhuge-xau、931–942→zhuge-xau-sig、922→zhuge-eurusd、943→zhuge-xag、945→zhuge-sp500、946→zhuge-uk100、947→zhuge-usdjpy、948→zhuge-hk50；冇對照先按商品）；手填就用手填值（結尾有 `/`） |
| `InpToken` | zhuge-xau 嘅 `WEBHOOK_SECRET_TOKEN`（你喺控制台填嘅嗰個；唔好用舊服務嘅） |
| `InpMagic` | **0＝按圖表商品自動**（v0.43：XAGUSD 943、SP500 945、UK100 946、USDJPY 947、HK50 948、EURUSD 922；商品名有後綴，例如 `XAUUSD.r`、`HK50.cash` 都認得）。**XAUUSD 有幾本簿，真倉圖一定要手填**（…63：926、944；…69：933、937、939、940、942） |
| `InpIntervalSec` | `60` |
| `InpTimeoutMs` | `15000` |
| **`InpDryRun`** | **`true`**（影子階段一定要 true：OnTimer 收到指令都唔會入 Execute，0 落單路徑） |
| `InpMaxLots` | `0.10` |

4. 「一般」分頁：勾「允許算法交易」（EA 要跑 OnTimer；dry-run 唔會落單）。確定。
   **真倉／demo 落單仲要三個開關全開**：工具列「Algo Trading」綠色、EA 屬性「一般」分頁「允許算法交易」有勾、戶口准 EA 交易。任何一個關，落單回 `auto trading disabled by client`（10027）。v0.32 起心跳帶 `trade_allowed`，頁面「真倉狀態」會顯示邊個關住，EA 收到指令亦會先回報 `trade not allowed: …` 而唔送單。

## 3a0. v0.36 起：EA 參數跟圖表預設（使用者 10-21）
掛上圖表就自動按 `_Symbol` 揀 `InpUrl`／`InpMagic`（專家分頁印「🔧 參數：url=… magic=…（按圖表商品自動）」），使用者唔使逐個填；手填仍可覆蓋。`InpDryRun` 預設仍係 **true**，真落單嘅圖表要自己改 false。

## 3a. 多產品（v0.34 起）
每個產品一張圖表一個 EA、一個服務：EURUSD 圖表掛同一個 TianfuExecutor，`InpUrl` 改成 zhuge-eurusd 網址、`InpMagic=922`（XAUUSD 921）、`InpDryRun=true`（影子）。
v0.34 價格按 `_Digits` 送（EURUSD 5 位），舊版 v0.33 以下送 2 位會令外匯 K 線全部變 1.09，**外匯圖表一定要 v0.34**。

## 3a2. v0.35 起：戶口總階梯
心跳多送天覆陣全部產品嘅合計日蝕／浮動／累計，服務用佢計階梯。**v0.43 起內建完整清單**（921–927、931–948），`InpBotMagics` 留空即可、唔使逐次改；手填嘅值只會再加（舊圖保留舊值都冇問題）。加新簿要改 EA 入面 `BOT_MAGICS`。

## 3a4. v0.44 起：零設定（使用者 11-18「所有嘢都係 EA 裏面 set 好晒，人手乜嘢都唔使整」）
- **升版一行**：覆蓋 `MQL5/Experts/TianfuExecutor.mq5` → MetaEditor 編譯 → 完（已掛嘅圖自動用新版，唔使開輸入欄）。
- 每張圖開機向本商品候選服務送 `discover`（XAUUSD 問 zhuge-xau 同 zhuge-xau-sig；其他商品問自己服務），服務按 env 戶口回「呢個戶口有邊啲 magic」。
- 服務分兩類回：**live**（真倉趨勢簿＋任何有落單權嘅簿）同 **feed**（只送數據，例如 921、931）。單一服務一時失敗（例如 xau-sig 500／503）→ EA 沿用**嗰個服務**上次成功嘅清單，另一個服務照更新。
- 每張圖用終端全域變數鎖 `TIANFU_LOCK_<magic>` 搶一本（原子），一本只會有一張圖負責。搶簿次序：① 重新編譯前自己負責嗰本 → ② live 而本商品有自己倉、冇新鮮鎖 → ③ 其他 live → ④ 上次負責嘅 feed → ⑤ feed 有倉 → ⑥ 其他 feed。**一定先搶晒 live 先搶 feed**；負責緊 feed 而有 live 冇人負責 → 先搶到 live 先放低 feed。搶唔到就閒置（專家分頁印「💤 閒置」）。
- 冇圖負責（頭 3 分鐘唔報）→ EA 喺 discover 報 `unclaimed_live`／`unclaimed_feed`，服務只認自己清單：**live → 即刻 WARNING＋Telegram「真倉簿 xxx 冇圖負責，請加開一張 XAUUSD 圖」（持續就每 10 分鐘再提）**；feed → 30 分鐘一次 WARNING、唔發 Telegram。**唯一人手步驟：喺 MT5 開多一張同商品圖、拖 TianfuExecutor（唔使填任何嘢）**。
- **每個終端每個商品最少要幾多張圖**（…63、…69 兩個終端各自計；以服務 discover 回應為準。下表係 11-18 部署後線上 discover 核實嘅結果，feed 係最近 7 日有送心跳嘅舊圖）：

  | 終端 | 商品 | live（一定要有圖） | feed（有圖先送數據） | 最少圖數 | 全覆蓋圖數 |
  |---|---|---|---|---|---|
  | …63 | XAUUSD | 926、944、949（11-20 新，未部署） | 921、932、936 | 3 | 6 |
  | …63 | XAGUSD | 943 | — | 1 | 1 |
  | …63 | EURUSD | 922（zhuge-eurusd XAU_EXECUTE=1） | — | 1 | 1 |
  | …69 | XAUUSD | 933、937、939、940、942 | 931、934、935、938、941 | **5** | 10 |
  | …69 | SP500／UK100／USDJPY／HK50 | 945／946／947／948 | — | 各 1 | 各 1 |

  升 v0.44 **唔使減圖**：現有圖數不變，live 先搶保證真倉簿有圖；feed 冇圖只係 30 分鐘一次 WARNING（舊圖 7 日冇心跳就自動唔再列）。
  圖數 < live 數 → 會即刻收到 Telegram；圖數 > live＋feed → 多出嚟嘅圖閒置（無害）。
- 冇 dry-run：落唔落單由服務 env 控制（影子簿唔出指令）。EA 硬鎖：一定要 SL、按商品單張上限、每 magic 最多兩張（942 加倉）。
- **緊急掣**：MT5 撳 F3（全域變數）→ 加 `TIANFU_HALT`＝1 → 即刻唔開新倉（平倉照做、心跳報 dry_run=true），刪咗或者改 0 就恢復。
- 權杖內建（11-18 核對 8 個服務都係公開預設值），唔使輸入；輸入只剩 `InpTestUrl`（demo／排錯用，平時留空）。
- 自查同出事即退：`xau/mt5/V044_SELFCHECK.md`。
- WebRequest 白名單要有該商品嘅候選服務網址（XAUUSD 兩個都要加）。

## 3a3. v0.43 起：一般唔使郁任何欄位（使用者 11-18「EA 可以自動決定網址同埋最尾一行」）
- 新圖：只填 `InpToken`、`InpDryRun`（真倉 false）；黃金圖另外手填 `InpMagic`。其他（`InpUrl`、`InpBotMagics`、非黃金 `InpMagic`）留空／0。
- 舊圖：重新編譯後照用原本手填值（MT5 會保留圖表參數），唔使改；想清空都得。
- MT5「工具 → 選項 → EA 交易 → 允許 WebRequest」要有該服務網址（一次過）。
- 專家分頁會印「🔧 參數：url=… magic=…（按圖表商品自動）」，核對網址同 magic 啱唔啱。

## 3b. v0.33 起：回填歷史
EA 首個心跳會送最近 330 根 M1＋60 根 M15（「專家」分頁印「📚 回填歷史」），服務即刻夠 20 根 M15 決策；之後服務回 `need_history:true`（例如歷史被重置）EA 就再送一次。

## 4. 確認
- 圖表右上角 EA 名有笑臉；「專家」日誌每分鐘一行 `WebRequest` 冇錯誤（code 200 唔會印；錯誤會印 ⚠️）。
- 約 2 分鐘後打開 `https://zhuge-xau-1056099871997.europe-west1.run.app/`：M1 根數開始增加；30 根 M1＋20 根 M15 後 Claude 先開始決策（M15 要約 5 小時先夠 20 根）。
- 日誌出現 `⚠️ WebRequest 失敗 code=403` → InpToken 唔啱；`code=-1` → 網址未加入 WebRequest 白名單。

## 5. 安全
- `InpDryRun=true` 時：OnTimer 只送心跳；收到 `cmd_text` 會印「🧪 [dry-run] 收到指令但唔執行」然後 return，**唔會**入 `Execute()`，冇任何 `OrderSend`／`PositionClose` 路徑。而且 zhuge-xau `XAU_EXECUTE=0` 時 `cmd_text` 永遠空。
- 心跳只讀：`AccountInfo*`、`PositionGet*`（只數 magic 921）、`CopyRates`、`HistoryDeals`。
- 轉真倉（階段 C）前要：先喺 **demo 戶口** `InpDryRun=false` 測指令執行；使用者講先改。
