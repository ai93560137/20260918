# TianfuExecutor v0.44（零設定）demo 測試清單

總指揮 11-18：**一定要先喺 demo 戶口跑一日，過咗先叫使用者換真戶口。** 每項記結果（✅／❌＋專家分頁截圖或者服務日誌）。

## 0. 準備
- 8 個服務已部署 `discover`（ea_registry）；舊 EA（v0.43 或以下）照常運作（discover 唔影響心跳）。
- demo 測試服務：用一個 **demo 專用服務**（例如由 zhuge-xau 複製、`XAU_ACCOUNT`＝demo 登入號、`XAU_TREND_LIVE=1`、`XAU_TREND_MAGIC`＋`XAU_TREND_BOOKS` 開 2–3 本黃金簿、`XAU_TEST_CMDS=1`），或者用現有 demo 設定；**唔好用真倉服務**。
- demo MT5：WebRequest 白名單加 demo 服務網址；EA 輸入 `InpTestUrl`＝demo 服務網址（只係 demo 用，真戶口留空）。

## 1. 搵簿同鎖
1. 開 **3 張 XAUUSD 圖**（demo 服務有 3 本簿，例如 926、944、942）全部拖 v0.44 → 專家分頁各印「🔧 v0.44 負責 magic=…」，三張各自一本、冇重複。
2. 開第 4 張 XAUUSD 圖 → 印「💤 閒置」，唔送心跳（服務日誌冇第 4 個 magic 心跳）。
3. 移除負責 942 嗰張圖 → 3 分鐘內第 4 張接手 942（印「負責 magic=942」）。
4. 只留 2 張圖（3 本都係 live）→ 3 分鐘後 Telegram 即刻收到「真倉簿 … 冇圖負責，請加開一張 XAUUSD 圖」（持續就 10 分鐘再提）。
4b. demo 服務加一本 feed（例如先用 demo 931 送過心跳）：圖數 = live 數 → 全部 live 有圖、feed 冇；有一張圖本來負責 feed，移除一張 live 圖 → 嗰張 feed 圖 3 分鐘內轉做 live（印「⬆️ 真倉簿 … 冇圖負責：放低資料源簿 …」）。
4c. 有倉嘅 magic：先喺某本開一張 demo 倉，關晒圖再開 → 頭一張起動嘅圖優先搶返有倉嗰本。
5. **重新編譯**（覆蓋 .mq5 → 編譯）→ 各圖優先搶返原本嗰本（magic 唔換）；冇兩張同時負責同一本（服務心跳每個 magic 每分鐘一次，唔會一分鐘兩次）。
6. 關 MT5 再開 → 鎖（臨時全域變數）清咗，各圖重新搶，冇重複。

## 2. 落單路徑（用 XAU_TEST_CMDS 測試指令）
7. open BUY 0.01（有 SL）→ 成交、cmd_ack ok、服務 state pos 啱。
8. open 冇 SL → 拒絕「no SL」。
9. open 手數 > 上限（XAUUSD 0.10）→ 拒絕「lots out of range」。
10. 已有倉再 open（冇 add）→ 拒絕「already in position」；帶 add=1 同方向 → 准第二張；第三張 → 拒絕。
11. close → 該 magic 全部平；其他 magic 嘅倉唔郁。
12. 三個自動交易開關關一個 → 拒絕「trade not allowed」。

## 3. 緊急掣
13. F3 加 `TIANFU_HALT`＝1 → open 被拒「halted」、close 照做、心跳 `dry_run:true`、服務唔再出開倉指令（open_block「EA dry_run」）。
14. 刪 `TIANFU_HALT` → 恢復。

## 4. 服務邊界
15. 用另一個戶口（或者改 `InpTestUrl` 指去真倉服務）discover → 回 `magics:""`（戶口唔啱），EA 閒置，**唔會送心跳去真倉服務**。
16. 錯商品（XAGUSD 圖指去黃金服務）→ 回空。
17. 服務停咗（網址錯）→ EA 保留**嗰個服務**嘅舊清單、唔放低負責緊嘅簿（XAUUSD 兩個服務其中一個失敗，另一個照更新）；網址錯到開機都攞唔到 → 閒置。

## 5. 一日觀察
18. 24 小時：每本心跳 < 3 分鐘、冇重複 magic、冇 WARNING（除咗第 4 步刻意嗰次）、成交簿冇漏。
19. 戶口總階梯合計（bots_daily_pnl）包晒所有 magic。

全部 ✅ → 報總指揮 → 使用者換真戶口（覆蓋＋編譯，一行步驟）；換完巡檢核實 12 本心跳、magic 唔重複、冇 unclaimed。
