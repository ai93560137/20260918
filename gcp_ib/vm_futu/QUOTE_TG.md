# 📟 即時報價 Telegram（俾 Siri 讀出）

> 只係報價資訊，唔係落單指令。程式唔會落單。

`futu-data-tw` 上面嘅 `zhuge-quote-tg.timer` 每分鐘叫一次 `quote_tg.py`，發一句純文字去你嘅**新**報價 bot：

> 恒指期貨 23,412，升 35。標普期貨 7,401，跌 12。納指期貨 27,335，跌 80。

- 恒指期貨：富途 OpenD 即時（`HK.HSImain`）。
- 標普／納指期貨：Yahoo `ES=F`、`NQ=F`，約 10 分鐘延遲（部機冇美期即時權限；使用者 11-20 要求訊息唔再寫「延遲」）。
- 升跌係對上一個收市價。

## 一、開新 bot（喺手機 Telegram）
1. 搜 `@BotFather` → 打 `/newbot` → 改個名（例如「我嘅報價」）→ 改個用戶名（要 `bot` 結尾）。
2. BotFather 會俾你一串 token。**唔好貼入任何對話**，下一步直接貼入 VM。
3. 打開你新 bot 嘅對話，撳「開始／Start」，再打隨便一句（例如「hi」）。
4. 拎 chat id：喺 VM（第二步）跑 `getUpdates` 嗰句。

## 二、寫入 VM（瀏覽器 SSH 入 `futu-data-tw`，提示符要係 `@futu-data-tw`）
```bash
nano ~/zhuge/env
```
喺最尾加兩行（token 貼你自己嘅；chat id 下面拎）：
```
QUOTE_TG_BOT_TOKEN=貼BotFather俾嘅token
QUOTE_TG_CHAT_ID=
```
`Ctrl+O` Enter 存，`Ctrl+X` 出。然後拎 chat id：
```bash
set -a; . ~/zhuge/env; set +a
curl -s "https://api.telegram.org/bot$QUOTE_TG_BOT_TOKEN/getUpdates" | grep -o '"chat":{"id":-\?[0-9]*' | head -1
```
見到 `"chat":{"id":123456789` → 將數字填入 `QUOTE_TG_CHAT_ID=`，再 `chmod 600 ~/zhuge/env`。

## 三、等部機更新
PR 合併後，喺總指揮工作階段講「更新部機」；10 分鐘內 `update.sh` 會裝好 timer。確認：
```bash
systemctl list-timers zhuge-quote-tg.timer --no-pager
journalctl -u zhuge-quote-tg --since "5 min ago" --no-pager | tail
```

## 四、喺 Telegram 開關、改時間（撳掣，唔使打字）
bot 底部有按鈕選單（第一次更新後會自動發出嚟；唔見咗就打 `/start`）：
| 掣 | 作用 |
|---|---|
| 報價 | 即刻發一次（唔理時段） |
| 狀態 | 睇而家設定 |
| 開／關 | 開始／停發 |
| 時段 | 揀：07:00至翌日06:00、日市 09:15-16:30、夜市 17:15-03:00、美股 21:30-04:00、全日 |
| 日子 | 揀：星期一至五、星期一至六、每日 |
| 間隔 | 揀：每 1／2／3／5／15／30 分鐘 |
| 變動 | 揀：每次都發、變動 10／20／50 點先發 |

撳掣幾秒內有回覆。自訂時段仍然可以打 `/時間 07:00-06:00`（香港時間，跨午夜得，跨午夜嗰段算開始嗰日）；`/重設` 返去預設。

預設：星期一至五，09:15–12:00、13:00–16:30、21:30–00:30，每分鐘發。

## 五、Siri 讀出（iPhone）
1. 設定 → 通知 → **讀出通知**（Announce Notifications）→ 開。
2. 同一頁開「耳機」；想用 CarPlay 就開「CarPlay」。
3. 同一頁落去揀 **Telegram** → 開「讀出通知」。
4. Telegram 入面，新報價 bot 對話唔好靜音；設定 → 通知 → Telegram 要容許通知、橫額。
5. 戴 AirPods（或者 Beats）或者連 CarPlay 先會讀；iOS 新版有「喇叭」選項，部機冇鎖都會讀（視乎版本）。
6. 想 Siri 只讀報價：Telegram 其他對話可以關「讀出通知」唔到，就將其他群組靜音。

## 停用
Telegram 撳「關」就得。想完全拆走：VM 上 `sudo systemctl disable --now zhuge-quote-tg.timer`。
