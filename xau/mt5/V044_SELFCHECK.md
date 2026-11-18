# TianfuExecutor v0.44 自查（冇 MT5 編譯；使用者 11-18「唔使模擬測試，小心啲再對一次」）

## A. 行為逐項對（`TianfuExecutor.mq5`）

| 項目 | 位置 | 對過嘅結果 |
|---|---|---|
| 搶鎖 | `TryClaim()` | `TIANFU_LOCK_<magic>` 唔存在先用 `GlobalVariableTemp` 建（值 0、終端關咗自動消失）；值＝自己 → 續；值≠0 而且 3 分鐘內有更新 → 唔搶；否則 `GlobalVariableSetOnCondition(名, 自己id, 讀到嘅舊值)` 原子換，失敗即係俾人搶先 |
| 續鎖 | `EnsureClaim()` → `Touch()` | 每分鐘（OnTimer）寫 `TIANFU_LOCKT_<magic>`＝`TimeLocal()` |
| 3 分鐘接手 | `Fresh()`、`TryClaim()` | 舊主 180 秒冇續 → 其他圖可以搶；舊主之後醒返，`Mine()` 唔成立 → 自動放低、唔會兩張同時做 |
| 鎖 id | `OnInit()` | `1 + ChartID() % 1e9`：同一終端每張圖唔同；重新編譯同一張圖 id 唔變 |
| 放鎖 | `OnDeinit()` → `Release()` | 只喺自己仲係主先設返 0 |
| 重新編譯唔換簿 | `EnsureClaim()` ① | `TIANFU_CHART_<chartid>` 記住嘅上次 magic，而鎖仲係自己（`Mine`）先即刻搶返 |
| 先 live 後 feed | `EnsureClaim()`、`PickFree()` | ② live＋本商品有自己倉＋冇新鮮鎖 → ③ 其他 live → ④ 上次嘅 feed → ⑤ feed 有倉 → ⑥ 其他 feed；負責緊 feed 而有 live 冇鎖 → 先 `TryClaim(live)` 成功先 `Release()` feed（唔會兩本都冇人） |
| 有持倉優先 | `HasOwnPos()` | 掃 `PositionsTotal()`：`_Symbol` 同 magic 都啱 |
| discover 解析 | `Discover()`、`ParseList()` | 回應要有 `"status":"ok"`＋`"live":"…"`＋`"feed":"…"`；舊版服務只有 `magics` → 全部當 live |
| 單服務失敗沿用舊清單 | `Discover()` | 每個候選服務各自判：失敗（連唔到、非 200、503 registry unavailable、缺欄）→ 抄返舊清單入面 `url`＝該服務嘅項目（連 live／feed 標記）；其他服務照用新清單 |
| 冇圖負責告警 | `UnclaimedOf()` → discover 嘅 `unclaimed_live`／`unclaimed_feed` | 頭 180 秒唔報；服務只認自己清單：live 即刻 WARNING＋Telegram（10 分鐘再提），feed 30 分鐘 WARNING。心跳唔再帶 unclaimed |
| 必有 SL | `Execute()` open | `sl <= 0` → 拒絕「no SL」 |
| 手數上限 | `MaxLots()` | XAU 0.10、XAG 0.05、SP500／UK100 0.5、USDJPY 1、HK50 4（同服務手數：942 0.01、945 0.2、946 0.1、947 1、948 4，全部喺上限內） |
| 每 magic ≤ 2 | `Execute()` open | 冇 add：已有自己倉就拒絕；add=1：要剛好 1 張、同方向，否則拒絕 |
| TIANFU_HALT | `Halted()` | open 一律拒絕「halted」；close／modify 照做；心跳 `dry_run:true`（服務 open_block 亦會擋） |
| 平倉唔受鎖影響 | `Execute()` close | 只要指令 magic＝呢張圖負責嘅 magic 就逐張平；鎖只決定邊張圖收指令。主圖斷咗 → 3 分鐘內另一張圖接手同一 magic，排緊嘅平倉指令照收（服務指令有效期內） |
| magic 唔啱 | `Execute()` | 指令 magic ≠ 自己 → 拒絕「magic mismatch」（記低 id 唔重做） |
| 權杖 | `EA_TOKEN` | 內建 123456；11-18 用「正確權杖回 200、錯權杖回 403」核對 8 個服務（冇印值） |

## B. MQL5 語法自查

| 檢查 | 結果 |
|---|---|
| 函數原型 | `Post(string,string,string&)`、`JsonEsc(string)`、`LoadSeen()` 喺用之前有原型，簽名同定義一樣 |
| 全域變數先宣告後用 | `g_need_hist`、`g_seen_ids` 搬咗去 v0.44 區塊（第 94–95 行）；`g_last_m1`、`SEEN_GV`、`MAX_SEEN` 只喺後面用 |
| StringFormat 參數數目 | 心跳 26 個佔位符／26 個參數（刪咗 unclaimed，逐個數過）；discover 6／6（加 unclaimed_live／unclaimed_feed）；ack 6／6 |
| 型別 | `%I64d`＋`(long)`；`%I64u`＋`ulong`；`%d`＋`int`（ArraySize）；`datetime − datetime` 同 int 比較 OK |
| GlobalVariable* API | `GlobalVariableCheck(name)`、`GlobalVariableGet(name)`、`GlobalVariableSet(name, double)`、`GlobalVariableTemp(name)`、`GlobalVariableSetOnCondition(name, value, check_value)`——參數次序對過文件 |
| 動態陣列參數 | `Candidates(string &out[])`、`ParseList(string,string,long &out[])`、`AddDisc(long &[],string &[],bool &[],…)`，呼叫方都係動態陣列 |

**最有可能編譯出事嘅幾行**（如果 MetaEditor 報錯，先睇呢度）：
1. 第 112 行 `GlobalVariableTemp(nm);`（回傳值冇用：最多係 warning）。
2. 第 514 行 `(double)(ChartID() % 1000000000)`（long 取餘再轉 double；如果報 warning 可以改 `(double)(ChartID() % (long)1000000000)`）。
3. 第 105–107 行原型（如果話「function already defined」，即係簽名打錯）。
4. 心跳 StringFormat（參數多；已逐個數過係 26／26）。
5. `Discover()` 入面 `bool ok = Post(...) && StringFind(...) >= 0;`（`Post` 有 `string &reply` 參考參數；短路求值，Post 失敗唔會讀 reply）。

**搶簿邏輯另外用 Python 照抄一次跑過**（只係核對次序，唔係測 MQL）：…69 XAUUSD live 5 本＋feed 931，20 個隨機開機次序：5 張圖 → 一定係 933／937／939／940／942；6 張 → 6 本全有；兩張圖上次負責 931 → 升級後都轉去 live；4 張圖而 942 有倉 → 942 一定有圖、931 冇。

## C. 升級後第一個鐘要睇嘅三樣
1. 每張圖「專家」分頁：60 秒內印「🔧 v0.44 負責 magic=…」，每個 magic 只出現一次；多出嚟嘅圖印「💤 閒置」。
2. 巡檢（`tianfu_patrol.py`）：12 本心跳全部 < 2 分鐘；冇「真倉簿 … 冇圖負責」Telegram／WARNING；冇同一 magic 一分鐘兩次心跳。（…69 XAUUSD 只有 5 張圖 → 931 會報「資料源簿 931 冇圖負責」30 分鐘一次，屬預期；想停就加第 6 張圖）
3. 服務日誌冇 `magic mismatch`、冇開倉被拒（除非刻意測試）。

## D. 出事即退
- **即刻停開倉**：MT5 撳 F3 → 加 `TIANFU_HALT`＝1（平倉照做）。
- **換返 v0.43**：用 v0.43 嘅 `TianfuExecutor.mq5`（預設分支 commit d5e1924a0，即 PR #1080 合併嗰版：`git show d5e1924a0:xau/mt5/TianfuExecutor.mq5`）覆蓋 → 編譯。⚠ v0.44 用過之後，舊圖嘅 InpMagic 等輸入值**可能已經冇咗**：黃金圖要再手填 InpMagic（…63：926、944；…69：933、937、939、940、942），其他商品 v0.43 會自動。所以出事第一步先用 TIANFU_HALT。
- 服務 discover 唔影響舊 EA，唔使退服務。
