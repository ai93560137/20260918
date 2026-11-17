# 俾 Claude in Chrome：喺 TradingView 設定每日 MMTW 警報（推去 GCS）

（使用者 11-17：「Claude in Chrome 寫 pine script alert send 你需要嘅資料俾你，Upload 去 GCS」）
前提：TradingView 已登入；Webhook 警報要付費計劃同開咗雙重認證。服務要先部署 [R386] `breadth_push` 先收得到。

下面成段貼俾 Claude in Chrome：

```
請幫我喺 TradingView 設定一個每日警報。只做以下步驟，唔好改其他設定、唔好買訂閱、唔好下單。
權杖（token）唔使你處理：去到警報訊息嗰步就停低，等我自己貼權杖。

1. 開 https://www.tradingview.com/chart/ ，確認右上角已登入（冇登入就停，叫我登入）。
2. 商品揀 SP:SPX，時間框架 1D（日線）。
3. 打開底部「Pine 編輯器 / Pine Editor」，開一個新指標，將以下程式碼成段取代原本內容，按「儲存」（名：分析專欄 MMTW 寬度推送），再按「加到圖表 / Add to chart」：

<<<貼 research/longfei_analyst/breadth/tradingview_mmtw_alert.pine 全文>>>

4. 確認圖表下方出現新指標，藍線 MMTW 有數值（右上角數值約 0–100）。如果顯示錯誤或者 INDEX:MMTW 搵唔到，就停低話我知錯誤訊息。
5. 按「建立警報 / Create Alert」：
   - 條件（Condition）：揀「分析專欄 MMTW 寬度推送」→「每日寬度推送」
   - 觸發（Trigger）：Once Per Bar Close（每根 K 收市一次）
   - 到期（Expiration）：Open-ended（無限期），如冇得揀就揀最長
   - 通知（Notifications）：勾「Webhook URL」，填 https://zhuge-risk-manager-oxguinxzta-ew.a.run.app/
   - 警報名：分析專欄 MMTW
   - 訊息（Message）：保留預設 JSON（入面有 "token":"<填權杖>"）
6. 停低，同我講「請你自己將訊息入面 <填權杖> 換成權杖，然後按建立」。唔好幫我按建立。
7. 最後回報：指標有冇加到、MMTW 而家數值同日期、警報設定畫面截圖描述（條件、觸發、webhook 網址），有冇錯誤。
```

使用者自己做：將 `<填權杖>` 換成 webhook 權杖（同富途／龍飛推送用嗰個），按建立。之後每個美股交易日收市（約香港時間 05:00／06:00）會推一次，存 GCS `ops/longfei/analyst/breadth/mmtw/history.json`。

注意：
- 警報只會由建立之後開始推，舊數據唔會補；舊嘅可以用 `mmtw_manual.json` 人手補。
- 權杖喺 TradingView 警報訊息入面，係 TradingView 伺服器保存；唔好截圖分享警報訊息。
